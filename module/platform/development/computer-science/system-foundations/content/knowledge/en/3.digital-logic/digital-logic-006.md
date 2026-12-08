# Clock, Propagation Delay, and Critical Path

Synchronous digital circuits use a **clock** to coordinate when registers capture data. Between two clock edges, signals travel through logic gates and wires to produce new results. Every gate and every wire segment needs time for the signal to stabilize. If the result does not reach the destination register before the next clock edge, the circuit can capture wrong data or violate timing requirements.

Three closely related concepts are:

- **Clock period:** the time interval between two consecutive corresponding clock edges; its reciprocal is the clock frequency.
- **Propagation delay:** the time from when an element's input changes until its output reflects that change.
- **Critical path:** the data path with the largest delay in the checked path set; it usually determines the shortest clock period the design can meet.

To understand the speed limits of CPUs and sequential circuits, one must look at data delay, setup time, hold time, clock skew, jitter, and physical circuit variations.

## 1. Combinational Circuits, Sequential Circuits, and the Role of the Clock

A **combinational circuit** produces outputs from current input values. Examples include AND, OR, XOR, MUX, adders, and the ALU. Combinational circuits do not store state between input changes on their own.

A **sequential circuit** contains storage elements such as latches or flip-flops. Outputs or the next state depend on both current inputs and previous state.

In common synchronous design, flip-flops share a clock system. A clock edge triggers latching data at the flip-flop inputs. Between edges, data propagates through combinational circuits to prepare for the next capture.

```mermaid
flowchart LR
    C[Clock] --> R1[Source register]
    R1 --> L[Combinational logic]
    L --> R2[Destination register]
    C --> R2
    R2 --> N[State in next cycle]
```

The path from a source register's output, through combinational logic, to a destination register's input is called a **register-to-register path**. This is the fundamental path type for analyzing timing in a synchronous datapath.

## 2. Clock Period and Clock Frequency

**Clock period**, denoted \(T_{clk}\), is the time interval between two consecutive active clock edges. **Clock frequency**, denoted \(f\), is the number of cycles per second:

\[
f = \frac{1}{T_{clk}}
\qquad\qquad
T_{clk} = \frac{1}{f}
\]

If the period is 1 nanosecond (ns), the corresponding frequency is 1 gigahertz (GHz). If the period drops to 0.5 ns, the frequency rises to 2 GHz.

| Clock Period | Clock Frequency |
| ---: | ---: |
| 10 ns | 100 MHz |
| 2 ns | 500 MHz |
| 1 ns | 1 GHz |
| 0.5 ns | 2 GHz |
| 0.25 ns | 4 GHz |

The clock period is not the high-level pulse width. For a clock with a 50% duty cycle, high and low phases each last roughly half a period. For a rising-edge-triggered register-to-register path, what matters is typically the spacing between consecutive rising edges.

Increasing frequency means reducing the time for data to traverse logic between two edges. Therefore, you cannot arbitrarily raise the clock unless the circuit meets timing.

## 3. What Is Propagation Delay?

**Propagation delay** is the time required for a change at an element's input to reach its output. For a logic gate, delay depends on gate type, capacitive load, input signal slew, voltage, temperature, and fabrication technology.

In datasheets or cell libraries, two parameters are commonly found:

- **\(t_{PLH}\):** delay when the output transitions from Low to High.
- **\(t_{PHL}\):** delay when the output transitions from High to Low.

The two transition directions may not have the same delay. For timing analysis, tools typically use min/max values appropriate to the conditions and transitions along the signal path.

### Delay of a logic path

If a signal passes through multiple elements in series, the path delay is approximately the sum of the delays of the elements and interconnects along that path:

\[
t_{path} \approx \sum_{i=1}^{k} t_{gate,i} +
\sum_{j=1}^{m} t_{wire,j}
\]

This is a simple additive delay model. In real circuits, timing also depends on load, slew, fanout, coupling, physical effects, and how the library characterizes cells.

For instance, a path through an AND gate, a MUX, and an XOR gate may have greater delay than a path through only a MUX. However, gate count is not the only factor: a long wire or a gate driving many loads can also slow a path down significantly.

### Contamination delay and minimum delay

Besides maximum delay, timing analysis also needs the earliest time a signal can begin changing at an output. **Contamination delay** typically represents the minimum delay from when an input changes to when the output may start changing.

- Maximum propagation delay is used to check whether data arrives early enough for setup.
- Minimum/contamination delay is used to check whether new data arrives too early and violates hold.

A logic path that is good for setup is not automatically good for hold. A very short path may help setup, yet require closer hold checking.

## 4. Register-to-Register Paths and Timing Components

Consider a source flip-flop sending data through combinational logic to a destination flip-flop:

```mermaid
flowchart LR
    C1[Clock edge] --> F1[Source flip-flop]
    F1 -->|Clock-to-Q delay| Q[Q output]
    Q --> G1[Logic gate 1]
    G1 --> G2[MUX / next logic gate]
    G2 --> D[D input]
    D --> F2[Destination flip-flop]
    C2[Next clock edge] --> F2
```

Key timing components:

- **Clock-to-Q delay (\(t_{CQ}\)):** time from the active clock edge at the source flip-flop until output Q stabilizes.
- **Combinational delay (\(t_{comb}\)):** time for data to propagate through logic gates and wires.
- **Setup time (\(t_{setup}\)):** duration data must remain stable before the capturing clock edge at the destination flip-flop.
- **Hold time (\(t_{hold}\)):** duration data must continue to remain stable after the capturing clock edge.
- **Clock skew:** difference in clock edge arrival times at different elements.
- **Clock uncertainty:** margin reserved for jitter and clock timing variations in the timing model.

For setup checks, the maximum data path delay is used. For hold checks, the minimum delay is used.

## 5. Setup Time and Setup Violation

The destination flip-flop needs its D input stable for an interval before the capturing clock edge. That interval is **setup time**. If data arrives too late, the flip-flop may fail to capture the right value or risk metastability.

In a same-clock register-to-register path model without skew and uncertainty, the basic setup condition is:

\[
t_{CQ,max} + t_{comb,max} + t_{setup} \leq T_{clk}
\]

Thus, the clock period must be long enough to cover clock-to-Q, maximum combinational delay, and the destination register's setup time.

### Simple setup example

Suppose:

- \(t_{CQ,max} = 0.12\,ns\).
- \(t_{comb,max} = 0.48\,ns\).
- \(t_{setup} = 0.10\,ns\).

Before accounting for skew and uncertainty:

\[
T_{clk,min} = 0.12 + 0.48 + 0.10 = 0.70\,ns
\]

The ideal maximum frequency for this path is approximately:

\[
f_{max} = \frac{1}{0.70\,ns} \approx 1.43\,GHz
\]

This is an ideal single-path limit based on assumed numbers, excluding other paths, clock uncertainty, skew, margin, and technology limits.

## 6. Hold Time and Hold Violation

Setup checks whether data arrives early enough before the next clock edge. **Hold** checks whether old data is kept stable long enough after the current clock edge.

After the capturing clock edge, the destination flip-flop still requires its input data to stay stable for \(t_{hold}\). If new data from the source flip-flop arrives too quickly and changes input D during this window, a **hold violation** can occur.

In a same-clock model without skew and uncertainty, the basic hold condition is:

\[
t_{CQ,min} + t_{comb,min} \geq t_{hold}
\]

Unlike setup, lowering the clock frequency does not directly fix a hold violation because the hold condition pertains to the same clock edge, not the interval to the next edge.

### Simple hold example

Suppose:

- \(t_{CQ,min} = 0.06\,ns\).
- \(t_{comb,min} = 0.04\,ns\).
- \(t_{hold} = 0.03\,ns\).

The earliest time new data arrives at input D is:

\[
0.06 + 0.04 = 0.10\,ns
\]

Since \(0.10\,ns \geq 0.03\,ns\), this path satisfies hold in the simple model. If a data path is short enough that total minimum delay is less than hold time, the design must fix the min-delay path.

### How to fix hold violations

Physical implementation tools can insert buffers or delay cells into the data path to increase minimum delay. Adding delay must be re-checked against setup because it also slows the data path down. Fixing hold therefore requires evaluating both timing types together.

## 7. Clock Skew and Clock Uncertainty

The clock does not necessarily reach all flip-flops at the exact same instant. **Clock skew** is the arrival time difference between the destination register's clock and the source register's clock.

Convention in this section:

\[
t_{skew} = t_{capture} - t_{launch}
\]

- **Positive skew:** the clock arrives at the destination register later than at the source register.
- **Negative skew:** the clock arrives at the destination register earlier than at the source register.

Positive skew generally gives extra time for setup because the capture edge arrives later, but makes the hold condition harder. Negative skew generally makes setup harder, though it can help hold.

**Clock uncertainty** is a margin for variations or inaccuracies in clock timing, such as jitter, modeling error, cycle-to-cycle variation, or design margin. STA tools can apply separate uncertainty values for setup and hold.

### Timing equations with skew

Under the skew convention above, the setup check for a same-clock path can be written as:

\[
t_{CQ,max} + t_{comb,max} + t_{setup} +
t_{uncertainty,setup} \leq T_{clk} + t_{skew}
\]

Or:

\[
T_{clk} \geq t_{CQ,max} + t_{comb,max} + t_{setup} +
t_{uncertainty,setup} - t_{skew}
\]

The corresponding hold check has the form:

\[
t_{CQ,min} + t_{comb,min} \geq t_{hold} +
t_{uncertainty,hold} + t_{skew}
\]

These formulas represent the basic model for a same-clock register-to-register path. Real designs may include clock latency, generated clocks, multicycle paths, input/output delays, clock domain crossings, and other constraints; always use the exact model of the STA tool.

### Example of skew's effect

If the clock reaches the destination register 0.05 ns later, the path gains about 0.05 ns for setup under the model above. However, hold must also preserve the old data 0.05 ns longer. Thus, one cannot simply delay the capture clock intentionally to improve setup while ignoring hold.

## 8. Jitter and Duty-Cycle Distortion

**Clock jitter** is variation in clock edge timing relative to its ideal position. Jitter can originate from the clock source, PLL, power supply noise, crosstalk, or clock distribution components. It reduces the usable timing budget and is typically factored into clock uncertainty.

**Duty-cycle distortion** is deviation in the ratio of clock high time to low time compared to the target. For paths triggered solely on the rising edge, duty cycle may have little effect on full-cycle setup, whereas for circuits using both rising and falling edges or level-sensitive circuits, high/low pulse widths are critical.

Clock jitter and clock skew are not the same:

- Skew is the difference in clock arrival time between different receiving points.
- Jitter is the variation of clock edge timing over time relative to an ideal reference.

In real systems, both can contribute to clock uncertainty.

## 9. What Is the Critical Path?

In a synchronous design, there are many data paths from source registers to destination registers. The **critical path** is the path with the tightest timing requirement, usually the path with the largest total data delay after accounting for clock, setup, and related constraints.

Example:

```mermaid
flowchart TD
    A[Register A] --> B[ALU: addition]
    B --> C[MUX]
    C --> D[Register B]
    E[Register C] --> F[Simple logic]
    F --> G[Register D]
    style A fill:#dbeafe,stroke:#2563eb
    style B fill:#fee2e2,stroke:#dc2626
    style C fill:#fee2e2,stroke:#dc2626
    style D fill:#dbeafe,stroke:#2563eb
```

The path through the ALU and MUX may be slower than the path through simple logic. If it has the smallest or negative slack, it may be the critical path requiring optimization.

The critical path is not necessarily the path with the most gates. A path with fewer gates but large fanout, high capacitive load, or long interconnects can be slower than a path with many small gates.

### The critical path sets the clock limit

In the simple model, the clock period must be long enough for the slowest path:

\[
T_{clk,min} \geq \max_{paths}(t_{CQ} + t_{comb} + t_{setup})
\]

In real designs, the expression must also include skew, uncertainty, clock latency, and relevant constraints. If one path requires 0.9 ns and another only requires 0.6 ns, the clock period must satisfy the 0.9 ns path. The slowest path limits the maximum frequency of that clock domain.

## 10. Slack: How Much Margin Remains or by How Much Timing Fails?

**Slack** is the difference between the required time and the actual arrival time of data. Positive slack means the path meets requirements with margin; zero slack is right on the limit; negative slack indicates a timing violation.

For setup:

\[
\text{Setup slack} = t_{required} - t_{arrival}
\]

For hold:

\[
\text{Hold slack} = t_{arrival,min} - t_{required,min}
\]

Detailed definitions of `arrival` and `required` are computed by the STA tool from clock paths, data paths, and constraints. The general idea remains that setup requires data not to arrive too late, and hold requires data not to arrive too early.

If setup slack is negative, you must reduce max data path delay, increase the clock period, or adjust the architecture/constraints when justified. If hold slack is negative, you must increase min delay or fix clock skew and path structure.

## 11. Factors That Slow Down a Data Path

### Number of logic levels

Each gate stage added to a data path typically increases total propagation delay. An expression with many chained operations can create a deep logic path.

### Fanout and capacitive load

**Fanout** is the number of inputs or loads a signal must drive. High fanout increases capacitive load and can slow signal transitions. Synthesis or physical implementation tools may insert buffers to distribute the signal.

### Wire length and physical placement

Two logic cells placed far apart require longer wiring. Wire resistance and capacitance create RC delay. In modern technologies, wire delay can account for a significant share—sometimes exceeding gate delay.

### Slew and transition time

Slew describes how fast a signal transitions from low to high or vice versa. A signal with a slow edge can increase the delay of the next cell and cause power or reliability issues.

### Voltage and temperature

Lower voltage generally makes transistors switch more slowly; temperature and manufacturing process variations also affect delay. Timing analysis must examine the appropriate PVT (Process, Voltage, Temperature) corners.

## 12. Static Timing Analysis (STA)

**Static Timing Analysis (STA)** is a method for analyzing timing without simulating every input vector sequence. The tool builds a timing graph from the netlist, cell libraries, interconnect models, and constraints to compute arrival time, required time, and slack for paths.

STA typically checks:

- Setup paths: whether data arrives before the deadline.
- Hold paths: whether data stays stable long enough after the capture edge.
- Recovery/removal for certain asynchronous control signals.
- Pulse width and other clock-related checks.
- Input-to-register, register-to-output, and register-to-register paths per constraints.

Key inputs to STA:

- **Netlist:** logic connectivity after synthesis or implementation.
- **Liberty timing library:** cell delays, setup/hold, transition, and cell characteristics under various conditions.
- **Parasitics:** estimated or extracted wire resistance/capacitance.
- **Clock constraints:** clock period, waveform, latency, uncertainty, and relationships between clocks.
- **I/O constraints:** timing of input/output data relative to external clocks.
- **Exceptions:** multicycle paths, false paths, and architecturally justified exceptions.

STA does not automatically know the functional intent of every path. If constraints are wrong or false paths are marked incorrectly, the report may look clean while the circuit fails in operation. Constraints must accurately reflect the protocol and design architecture.

## 13. Pipelining to Reduce Delay per Stage

If a logic path is too long, work can be split into multiple **pipeline stages** with registers placed between stages. Each stage only needs to finish part of the logic in one cycle.

```mermaid
flowchart LR
    I[Input] --> S1[Stage 1 logic]
    S1 --> R1[Pipeline register]
    R1 --> S2[Stage 2 logic]
    S2 --> R2[Pipeline register]
    R2 --> S3[Stage 3 logic]
    S3 --> O[Output]
    CLK[Clock] -.-> R1
    CLK -.-> R2
```

Pipelining can increase throughput because multiple data items in different stages are processed concurrently. However, it increases the number of cycles from input to output (cycle latency), adds register area, clock power, and control complexity. Branches, hazards, and forwarding in CPUs must also be handled.

### Example: splitting a long path into three stages

Suppose an unpipelined logic path has a total combinational delay of 1.2 ns. If divided evenly into three stages, each stage has roughly 0.4 ns of logic. The new clock period is not exactly 0.4 ns because of clock-to-Q, setup, skew, uncertainty, and register overhead. Nevertheless, the original long path is split into shorter paths, allowing a higher clock frequency if the stages are balanced.

The slowest stage determines the clock period. If stage delays are 0.3 ns, 0.4 ns, and 0.7 ns, the period must still accommodate the 0.7 ns stage plus overhead. Therefore, pipelines need relatively balanced work distribution.

## 14. Clock Domain Crossing (CDC)

Two logic blocks may use two clocks with different frequencies or no defined phase relationship. When a signal moves from one clock domain to another, that is a **Clock Domain Crossing (CDC)**.

If an asynchronous signal changes near the receiving domain's clock edge, the flip-flop can enter **metastability**: the output fails to settle quickly to 0 or 1 within the expected time. Metastability cannot be completely eliminated in digital hardware; designs can only reduce the probability of it propagating to downstream logic.

For a slowly changing single-bit control signal, a synchronizer consisting of two flip-flops in series in the receiving clock domain can be used. The first flip-flop may go metastable; the second flip-flop provides extra time for the signal to settle before logic uses it.

For multi-bit buses or continuously changing data, you cannot simply put two independent flip-flops on each bit and assume the whole bus synchronizes consistently. Handshakes, asynchronous FIFOs, or Gray coding can be used depending on the signal type.

CDC is a different problem from setup/hold on a same-clock synchronous path, though it also relates to signal timing and reliable data capture.

## 15. Distinguishing Delay, Latency, and Throughput

Three terms are often confused:

- **Propagation delay:** time for a signal to travel through an element or circuit path.
- **Latency:** time from when an operation/input starts until the corresponding result can be observed. In a pipeline, latency can span multiple cycles.
- **Throughput:** number of results or tasks completed per unit time.

A deep pipeline may have multi-cycle latency yet high throughput: once full, it can output a result every cycle. Conversely, an unpipelined execution unit has lower latency but accepts a new task only after the old task finishes.

Raising clock frequency reduces the duration of each cycle, but does not necessarily increase throughput if the pipeline stalls frequently or execution resources cannot accept data every cycle.

## 16. Workflow for Finding and Improving the Critical Path

When a timing report shows a path with low or negative slack, you can follow this workflow:

1. Identify the clock domain, clock period, and applied constraints.
2. Read the startpoint and endpoint of the timing path.
3. Inspect the cells and nets along the path, including max/min delay, slew, fanout, and load.
4. Check whether the path is misconstrained, missing a clock, or missing I/O delays.
5. Determine whether the bottleneck is logic depth, fanout, wire delay, placement, or clock skew.
6. Consider restructuring logic, reducing gate levels, pipelining, replicating logic, or improving placement/buffering.
7. Re-run setup and hold after changes; improving one timing type can worsen the other.
8. Re-verify power, area, functionality, and all supported PVT corners.

Do not fix timing by relaxing clock constraints or declaring false paths without architectural justification. That only hides the report without making the circuit run reliably.

## 17. Example: Computing Minimum Period with Skew and Uncertainty

Suppose a register-to-register path has:

- \(t_{CQ,max}=0.12\,ns\).
- \(t_{comb,max}=0.48\,ns\).
- \(t_{setup}=0.10\,ns\).
- Setup uncertainty \(=0.05\,ns\).
- Positive skew \(t_{skew}=0.02\,ns\) (clock reaches capture later than launch).

Setup condition:

\[
T_{clk} \geq 0.12 + 0.48 + 0.10 + 0.05 - 0.02
\]

\[
T_{clk,min} \geq 0.73\,ns
\]

The ideal maximum frequency for this path is:

\[
f_{max} \approx \frac{1}{0.73\,ns} \approx 1.37\,GHz
\]

This remains a simplified example. Real designs must examine all paths in the clock domain, the clock tree, PVT corners, clock uncertainty, margins, and valid exceptions.

For hold, suppose \(t_{CQ,min}=0.06\,ns\), \(t_{comb,min}=0.04\,ns\), \(t_{hold}=0.03\,ns\), hold uncertainty \(=0.01\,ns\), and skew \(=0.02\,ns\):

\[
0.06 + 0.04 = 0.10\,ns
\]

\[
0.03 + 0.01 + 0.02 = 0.06\,ns
\]

Hold slack in this model is \(0.10 - 0.06 = 0.04\,ns\), so the path meets hold. Positive skew increased the hold requirement by 0.02 ns.

## 18. Common Misconceptions

- **"A faster clock always makes the CPU run faster."** Raising frequency helps only if data paths meet timing and the architecture is not bottlenecked by memory, branches, I/O, or other factors.
- **"The critical path is the path with the most gates."** Delay also depends on cell types, fanout, wiring, load, and clock constraints.
- **"You only need to check setup."** Overly short paths can violate hold; both max-delay and min-delay must be checked.
- **"Lowering the clock frequency fixes every timing violation."** It can help setup, but does not directly fix single-cycle hold violations.
- **"Skew is always bad."** Skew can help setup or hold depending on its sign, though helping one side may make the other harder.
- **"Propagation delay comes only from logic gates."** Wiring, capacitive load, slew, placement, and PVT conditions also affect delay.
- **"Pipelining reduces latency."** Pipelining usually reduces logic per stage and increases throughput; latency measured across stages may increase.
- **"Two different clock domains just need wires connected."** CDC carries metastability risk and requires synchronizers or proper data transfer protocols.

## Key Takeaways

- Clock period is the time between two corresponding clock edges; clock frequency is the reciprocal of the period.
- Propagation delay is the time for a signal to travel through cells and wires; timing must consider both maximum delay and minimum delay.
- Setup requires data to arrive early enough before the capture edge; hold requires old data to stay stable long enough after the capture edge.
- Clock skew is the difference in clock arrival times at launch and capture; positive capture skew generally helps setup but makes hold harder.
- Jitter is variation in clock edge timing over time and is typically included in clock uncertainty.
- The critical path is the tightest-timing path and usually limits the clock period; negative slack indicates a timing violation.
- Fanout, wire delay, logic depth, slew, and PVT corners can all slow down a data path.
- STA uses the netlist, timing libraries, parasitics, and constraints to verify setup/hold and related paths.
- Pipelining divides logic into multiple stages to improve clock achievability and throughput; the slowest stage still determines the period.
- CDC requires handling metastability using synchronizers, handshakes, asynchronous FIFOs, or techniques suited to the data type.
