# Warehouse bottleneck simulation

Adding capacity at the longest queue helped the least. Changing how pallets are assigned to aisles cut the average dock-to-rack time by about 36% with no new equipment.

[Open the 3D viewer](https://damolathegreat.github.io/warehouse-bottleneck/)

![Queues building up over one simulated shift](warehouse.gif)

## The Question

A small warehouse receives about 74 pallets an hour. Normally every step can handle that. But where do pallets wait, and what is the best fix?

It has Trucks, 3 forklifts, Inspection, Conveyor, 4 cranes → Racks

## Results

![Average minutes from dock to rack for each scenario](results.png)

| Scenario | Wait for inspection (min) | Wait for crane (min) | Dock to rack (min) |
|---|---|---|---|
| Baseline | 52.6 | 33.2 | 90.2 ± 17.7 |
| 2nd inspection station | 0.0 | 68.4 | 73.2 ± 14.4 |
| Faster cranes (2.5 min) | 52.6 | 3.9 | 60.7 ± 13.8 |
| Smarter aisle choice | 52.6 | 0.0 | 57.3 ± 13.7 |

Averages of 30 runs of 200 hours each with 95% confidence intervals. Every scenario gets the same trucks for each run.

- **A second inspection station mostly moved the queue to the cranes.** The crane wait doubled.
- **Sending each pallet to the shortest crane queue removed the crane wait.** Faster cranes did about as well.
- **Throughput stayed near 73 pallets an hour in every scenario,** because it is limited by how many trucks arrive. The gain is in waiting time, not output.

## Assumptions

These are assumed values, not measured data.

| Input | Value |
|---|---|
| Truck arrivals | Random, averaging 74 pallets/hr |
| Pallets per truck | 24 |
| Dock doors | 4 |
| Forklifts | 3, one per truck, 2 min per pallet |
| Inspection | 1 station, 45 sec per pallet |
| Conveyor | 1 min |
| Cranes | 4, one per aisle, 3 min per pallet |

## Checks

Overloaded with trucks, unloading alone reached 89.9 pallets an hour against a hand-calculated limit of 90. The full model reached 78.8 against a limit of 80.

## Assumptions

- Floor space before inspection is unlimited. A real dock could run out of room.
- Smarter aisle choice assumes any pallet can go in any aisle. However, real sites often restrict this.
- There are no breakdowns, shift changes or outbound orders.
- The conclusions come from the 30 runs.
- This is a simulation not a digital twin 

## Run it

```
pip install -r requirements.txt
python simulation.py
```

It takes about a minute, prints the table, and rebuilds the chart, the GIF and the data inside the 3D viewer. Open `index.html` in a browser to see the viewer.

## Credits

Built with Python, SimPy, Matplotlib and Three.js. I used Claude to help write the simulation and 3D viewer. Inspired by [Sehoon Park's FlexSim warehouse demo](https://www.linkedin.com/posts/sehoon-park-93898859_flexsim-simulation-warehouseautomation-activity-7543306842274414593-b_dx).
