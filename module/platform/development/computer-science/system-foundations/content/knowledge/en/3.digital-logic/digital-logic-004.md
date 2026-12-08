# Latches, Flip-Flops, Registers, and How One Bit Is Stored

A digital circuit does not only compute results from current inputs. Many circuits must also remember a value for use at a later time. For example, a counter needs to remember how many times it has counted, a CPU needs to hold operands and instruction addresses, and a controller needs to remember which step of a process it is in. That ability to remember begins with a tiny element: a circuit that can store **one bit**.

The two basic categories of storage elements are **latches** and **flip-flops**. Both can hold a binary state, but they differ in when they allow data to enter. A latch is sensitive to the control signal level; a flip-flop typically samples data at a clock edge. Grouping multiple one-bit elements together forms a **register** to store a binary word.

This lesson moves from the principle of storing one bit, types of latches and flip-flops, operating tables, and timing requirements to building registers and their applications in a CPU.

## 1. What Does Storing One Bit Mean?

A bit has only two logic values: 0 or 1. To store a bit, a circuit must maintain one of the two states even after input signals change or stop asserting.

A combinational circuit like AND or XOR does not remember old inputs on its own. When an input changes, the output changes according to the Boolean function of the current inputs. To store state, a circuit needs a feedback mechanism and an element with two stable states.

### A circuit with two stable states

One way to visualize this is cross-coupling two inverters so that each inverter's output feeds back into the other's input. This positive feedback structure can maintain either of two states:

- Q = 1 and Q̅ = 0.
- Q = 0 and Q̅ = 1.

Once the circuit has stabilized, Q and Q̅ are complementary values. Appropriate control actions can switch the circuit from one state to the other. After the control action ends, feedback holds the new state.

This is the fundamental principle of **bistable circuits**. Latches and flip-flops are storage elements built from such structures combined with control logic.

### Why does a circuit need feedback?

Without state-holding feedback, the output only reflects current inputs. Feedback allows the prior result to continue influencing the output after control inputs have changed. This property is what creates memory.

In integrated circuits, storage elements are built from transistors. For example, a 6-transistor SRAM cell uses two cross-coupled inverters along with access transistors to store one bit while powered. This is an application of the bistable principle, though the structure of an SRAM cell and a logic latch are not identical.

## 2. SR Latch: The Basic Storage Element

An **SR latch** has two control inputs:

- **S (Set):** requests setting state Q to 1.
- **R (Reset):** requests resetting state Q to 0.

Outputs typically include Q and Q̅. An SR latch can be built using two cross-coupled NOR gates or two NAND gates with active-low control inputs.

### 2.1. SR latch using NOR gates

With the NOR structure, S and R are active-high. Truth/operation table:

| S | R | Next Q | Meaning |
|---:|---:|---|---|
| 0 | 0 | Hold previous Q | Hold |
| 1 | 0 | 1 | Set |
| 0 | 1 | 0 | Reset |
| 1 | 1 | Invalid | Both outputs are forced to 0 while asserted |

When S = 0 and R = 0, the two NOR gates maintain the state through feedback. When S = 1, the latch is set; when R = 1, the latch is cleared.

The S = R = 1 case is invalid because Q and Q̅ are both forced to 0, no longer complementary. When both inputs return to 0, the final state may depend on the actual delays of the two gates. Therefore, a design must not deliberately use this input combination.

### 2.2. SR latch using NAND gates

Another SR latch uses two NAND gates. In this structure, the inputs are commonly denoted S̅ and R̅ to emphasize that they are **active-low**:

| S̅ | R̅ | Next Q | Meaning |
|---:|---:|---|---|
| 0 | 0 | Invalid | Both outputs are forced to 1 while asserted |
| 0 | 1 | 1 | Set |
| 1 | 0 | 0 | Reset |
| 1 | 1 | Hold previous Q | Hold |

The NOR and NAND versions have different input tables because their active levels differ. When reading a schematic or datasheet, check whether the inputs are active-high or active-low; do not assume the same convention just from seeing the names S and R.

### 2.3. Advantages and limitations of the SR latch

The SR latch has a simple structure and clearly illustrates how a feedback circuit stores state. However:

- Two inputs can create an invalid combination.
- There is no clock signal to coordinate update timing with other elements.
- If inputs change in an improper sequence, the final state can be unpredictable.

Therefore, synchronous digital designs typically use gated latches or flip-flops to manage when data is accepted.

## 3. D Latch: Storing Data by Enable Level

A **D latch** has a data input D and an enable signal E (Enable). It eliminates the invalid Set/Reset combination of the SR latch by using a single data input together with control logic.

For an active-high D latch:

- When E = 1, the latch is **transparent** (open): Q follows D after propagation delay.
- When E = 0, the latch is **closed**: Q holds the value it had right before the latch closed.

Operation table:

| E | D | Next Q | Meaning |
|---:|---:|---|---|
| 0 | X | Hold previous Q | Closed, does not accept data |
| 1 | 0 | 0 | Follows data |
| 1 | 1 | 1 | Follows data |

The symbol X means the value of D does not affect Q in that row.

### Timing illustration

    Enable:  ____/‾‾‾‾‾‾‾\________
    D:       __0___1___0___1______
    Q:       __0___1___0___1______
                      holds last value

While Enable is at level 1, any valid change on D can propagate to Q. When Enable returns to 0, Q holds the last value. Thus, a latch is sensitive to the **level** of Enable, not just a transition edge.

### When is a D latch used?

D latches suit circuits that need to store data during a controlled interval. Some designs use two-phase latches or pulsed latches to organize a datapath. However, opening and closing times and the possibility of data racing through multiple latch stages must be analyzed carefully.

If a design accidentally leaves Enable permanently asserted, the latch no longer holds data as intended and Q continues to follow D. This is a common bug when control signals or Enable-generation logic are misconfigured.

## 4. Flip-Flop: Sampling at a Clock Edge

A **flip-flop** is a state-storage element that typically updates its output at a specific edge of a clock signal. For a rising-edge-triggered D flip-flop:

- At the rising edge of the clock, the element samples D.
- After the clock-to-Q delay, output Q transitions to the sampled value.
- Between two rising edges, Q stays constant, unless an asynchronous control signal acts.

Operating model:

    At active clock edge: new Q = sampled D
    Between clock edges:  Q holds previous value

### 4.1. D flip-flop

The D flip-flop is widely used because of its simple behavior: the value of D at the active clock edge becomes the next state Q.

| D at clock edge | Q after clock edge |
|---:|---:|
| 0 | 0 |
| 1 | 1 |

Unlike a D latch, a D flip-flop does not let D pass continuously to Q throughout the entire interval when the clock is at one level. It samples only at the designated edge.

### 4.2. Rising edge and falling edge

Flip-flops can be triggered by:

- **Rising edge (positive edge):** clock transitions from 0 to 1.
- **Falling edge (negative edge):** clock transitions from 1 to 0.

The edge-trigger symbol is usually shown as a triangle on the flip-flop's clock pin; a small circle (bubble) may indicate inverted polarity or falling-edge triggering depending on the symbol standard used.

### 4.3. Building a flip-flop from latches

One conceptual implementation chains two latches sensitive to opposite clock phases, called a **master-slave** structure. The master accepts data during one phase, and the slave receives the state from the master during the other phase. Consequently, the output changes only at one designed clock edge.

This is a conceptual model explaining the principle. Flip-flops in actual integrated circuits may use various transistor topologies and are not necessarily implemented as two discrete latch blocks as drawn conceptually.

## 5. Common Types of Flip-Flops

Besides the D flip-flop, digital logic courses typically introduce SR, JK, and T flip-flops. They differ in how inputs control the next state.

### 5.1. SR flip-flop

An SR flip-flop samples inputs S and R at the active clock edge. Under the active-high S and R convention:

| S | R | Next Q | Meaning |
|---:|---:|---|---|
| 0 | 0 | Q | Hold |
| 0 | 1 | 0 | Reset |
| 1 | 0 | 1 | Set |
| 1 | 1 | Invalid | Forbidden state in the basic SR type |

The S = R = 1 combination remains invalid for a basic SR flip-flop.

### 5.2. JK flip-flop

A JK flip-flop improves on the SR flip-flop by defining the case where both inputs equal 1 as toggling the state:

| J | K | Next Q | Meaning |
|---:|---:|---|---|
| 0 | 0 | Q | Hold |
| 0 | 1 | 0 | Reset |
| 1 | 0 | 1 | Set |
| 1 | 1 | Q̅ | Toggle |

When J = K = 1, each active clock edge flips Q from 0 to 1 or from 1 to 0. JK flip-flops can be used in counter designs and control circuits.

### 5.3. T flip-flop

A T flip-flop has a single input T:

| T | Next Q | Meaning |
|---:|---|---|
| 0 | Q | Hold |
| 1 | Q̅ | Toggle state |

T flip-flops are commonly used to build counters. If T is held at 1, Q changes state after every active clock edge.

### 5.4. Characteristic equations

The following equations describe the next state of the basic flip-flops:

| Type | Characteristic Equation |
|---|---|
| D | Q(next) = D |
| T | Q(next) = Q XOR T |
| JK | Q(next) = (J AND NOT Q) OR (NOT K AND Q) |
| SR | Q(next) = S OR ((NOT R) AND Q), with S = R = 1 forbidden |

The SR equation applies only to valid combinations under the active-high S/R convention. Active-low variants require adjusting the equation or input table accordingly.

## 6. Where Do Latches and Flip-Flops Differ?

| Criterion | Latch | Flip-Flop |
|---|---|---|
| Control mechanism | Sensitive to Enable level | Typically sensitive to clock edge |
| While control signal is active | Data can pass through the latch | Output typically does not follow D continuously |
| Update instant | While the latch is open | At the selected clock edge |
| Timing complexity | Must manage transparency window and open/close timing | Must satisfy setup/hold around the clock edge |
| Applications | Data latching circuits, latch-based designs, and some interfaces | Synchronous registers, counters, pipelines, and controllers |

One should not say a latch never has a clock in all cases. A latch can be driven by a clock phase or a clock-derived Enable signal; the distinguishing feature is level sensitivity during the active window. A flip-flop is typically regarded as an edge-sensitive element.

## 7. Flip-Flop Timing Requirements

A flip-flop can sample data reliably only if data is stable around the clock edge. Two basic requirements are **setup time** and **hold time**.

- **Setup time (t_setup):** the minimum time data D must remain stable before the active clock edge.
- **Hold time (t_hold):** the minimum time data D must continue to remain stable after the active clock edge.
- **Clock-to-Q delay (t_cq):** the time from the clock edge until Q reflects the new value.

    Clock:  ______/‾‾‾‾‾‾‾
                  ↑ sampling edge
    D:      ======== stable ========
             <setup>  ^  <hold>
                      |
                 clock edge

If D changes too close to the sampling edge, the flip-flop may fail to immediately resolve to 0 or 1. It can enter **metastability**: the output temporarily sits outside valid logic levels and needs time to settle.

Metastability cannot be completely eliminated by increasing setup/hold on paper or simply picking a timeout value. In synchronous design, data and clock paths must be analyzed. When bringing an asynchronous signal into a clock domain, a synchronizer circuit—such as two D flip-flops in series—is typically used to reduce the probability of a metastable state propagating into downstream logic.

### Synchronizing asynchronous signals

A push button, signal from an external device, or signal from another clock domain may change independently of the receiving circuit's clock edges. A two-stage synchronizer typically takes the form:

    External signal
         |
         v
    [D flip-flop 1] ---> [D flip-flop 2] ---> Downstream logic
          ^                    ^
          |                    |
        Shared clock of receiving domain

The first stage may experience metastability while sampling. The second stage samples later, providing additional time for the first stage's output to stabilize. This reduces the probability of error propagation to a very low level under proper design conditions, though it does not give a zero-probability guarantee.

## 8. Reset and Enable

Many latches and flip-flops include additional control inputs to force the state to a known value or decide whether to load new data.

### Synchronous reset

A synchronous reset is sampled only at the active clock edge. When reset is asserted at that edge, the flip-flop moves to the reset state. If reset changes between two edges, state Q typically does not change until the next clock edge.

### Asynchronous reset

An asynchronous reset can force the state without waiting for a clock edge. This is useful when the circuit must be placed in a safe state even before the clock is running. However, releasing an asynchronous reset must be designed carefully to avoid timing violations or causing flip-flops to exit reset out of sync with one another.

### Enable

Enable allows a register or flip-flop to accept new data when asserted. When Enable is inactive, the element holds its old state.

For a D flip-flop with synchronous enable:

| Enable | D | Next Q |
|---:|---:|---|
| 0 | X | Q |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

Enable avoids rewriting data unnecessarily and can help reduce switching activity in the circuit. It is not the same as reset: Enable decides whether to load new data or hold the value, whereas reset forces the state to a predefined value.

## 9. Registers: Combining Multiple One-Bit Storage Elements

A **register** is a group of storage elements used to hold a binary word. An 8-bit register can be built from eight D flip-flops, and a 32-bit register from 32 D flip-flops.

Flip-flops in a register typically share a common clock and may share enable or reset signals. Each flip-flop stores a separate bit.

    D[7:0] ──> ┌──────────────────────────────┐ ──> Q[7:0]
               │ 8 D flip-flops sharing       │
    Clock ───> │ clock and control signals    │
    Reset ───> │                              │
               └──────────────────────────────┘

When the active clock edge arrives and Enable = 1, all eight bits are sampled and stored simultaneously. When Enable = 0, the entire register holds the old data word.

### 9.1. Parallel registers

A parallel register loads all bits at the same time. For example, a 4-bit register can load 1011 on one clock edge. After that edge, output Q[3:0] holds 1011 until the next load or reset.

Parallel registers are commonly used to hold:

- ALU operands.
- Intermediate results.
- Memory addresses.
- The currently executing instruction.
- Control state.

### 9.2. Shift registers

A **shift register** moves data between bit positions on each clock edge. Data can shift left or right while accepting a new bit at one end.

Common interface types:

| Type | Meaning |
|---|---|
| SISO | Serial-In, Serial-Out |
| SIPO | Serial-In, Parallel-Out |
| PISO | Parallel-In, Serial-Out |
| PIPO | Parallel-In, Parallel-Out |

Shift registers can be used for serial/parallel conversion, creating cycle delays, or shifting bits in algorithms. Shift direction and new bit placement depend on the circuit schematic and bit-numbering convention.

## 10. Registers in a CPU

A CPU uses many registers to hold the data and state needed for execution. Some examples:

- **General-purpose registers:** hold operands and intermediate results.
- **Program Counter (PC):** holds the address of the next instruction or current instruction per the architecture's convention.
- **Instruction Register:** in some CPU models, holds the instruction being decoded or executed.
- **Status/Flag Register:** stores flags such as zero, carry, sign, or control status.
- **Control registers:** store settings for managing the CPU, memory, or privilege levels.

In a simple execution cycle:

1. The CPU reads values from source registers.
2. Combinational circuits such as the ALU perform the computation.
3. The result is routed to the destination register's input.
4. At the appropriate clock edge, the register captures the new value.
5. The new state is used in the next cycle.

Thus, latches and flip-flops are bit-storage elements at the circuit level; registers are groups of bit-storage elements; and the CPU architecture defines the roles and how programs use the registers.

## 11. HDL Example: Describing a D Flip-Flop and Register

Hardware description languages such as SystemVerilog allow describing storage element behavior. Example of a D flip-flop with active-low synchronous reset:

    module dff_sync_reset (
        input  logic clk,
        input  logic rst_n,
        input  logic d,
        output logic q
    );
        always_ff @(posedge clk) begin
            if (!rst_n)
                q <= 1'b0;
            else
                q <= d;
        end
    endmodule

Reset in this example is checked only at the rising clock edge, so this is a synchronous reset. The nonblocking assignment operator <= is typically used in SystemVerilog sequential blocks to describe state updates.

Example of an 8-bit register with enable and synchronous reset:

    module register8 (
        input  logic       clk,
        input  logic       rst_n,
        input  logic       en,
        input  logic [7:0] d,
        output logic [7:0] q
    );
        always_ff @(posedge clk) begin
            if (!rst_n)
                q <= 8'b0;
            else if (en)
                q <= d;
        end
    endmodule

When reset is asserted at the clock edge, the register clears to 0. If reset is inactive and en = 1, the register loads d. If en = 0, no new assignment occurs, so q holds its previous value.

An asynchronous reset would require adding the reset signal to the event list, for example always_ff @(posedge clk or negedge rst_n). When describing real hardware, follow the synthesis rules and cell library of the target technology.

## 12. Latches in Design and Latch Inference Bugs

In HDL, a logic block described with missing assignments in some branches can cause the synthesis tool to infer a latch to preserve the old value. For example:

    always_comb begin
        if (enable)
            q = d;
    end

When enable = 0, q is not assigned a new value. To preserve the described behavior, the tool may infer a storage element instead of pure combinational logic. This is usually a bug if the author intended to create combinational logic.

For combinational logic, assign outputs in all branches, typically by setting default values before conditional statements. For sequential logic, explicitly describe latches or flip-flops according to HDL constructs and conventions.

Not all latches are bad. Latches can be used intentionally in latch-based designs, low-power circuits, or level-sensitive interfaces. What must be avoided are unintended inferred latches that alter when data gets updated.

## 13. Common Misconceptions

- **Latches and flip-flops both store state, but they do not update the same way.** Latches are sensitive to the Enable level; flip-flops are typically sensitive to a clock edge.
- **A D latch is not a D flip-flop.** When Enable is open, a D latch can pass data to Q; a D flip-flop samples only at the active edge.
- **Q̅ is not always guaranteed to be NOT Q in invalid states.** In an SR latch when both inputs are asserted together, the complementary relationship can be broken.
- **NAND SR latches and NOR SR latches have different input polarities.** Always check the overbar notation on inputs or the truth table.
- **A clock is not a data signal.** The clock specifies when state updates occur; D is the value being sampled.
- **Metastability cannot be completely eliminated.** Synchronizer circuits only reduce the probability of an unstable state propagating to downstream logic.
- **Enable differs from reset.** Enable decides whether to load data or hold a value; reset drives the element to a defined state.
- **A register is not a single memory cell.** It is typically a collection of multiple bit-storage elements with shared control.
- **Not every latch is a design bug.** Latches can be used intentionally, whereas unintentionally inferred latches must be examined.

## 14. Self-Check

1. Why can a cross-coupled feedback circuit maintain one bit after control inputs change?
2. Which input combination is invalid in a NOR SR latch? Why?
3. How does a NAND SR latch differ from a NOR SR latch in input polarity?
4. How does a D latch behave when Enable = 1 and when Enable = 0?
5. At what moment does a D flip-flop sample data?
6. How does a JK flip-flop handle the J = K = 1 case?
7. What time intervals do setup time, hold time, and clock-to-Q delay describe?
8. Why are two flip-flops in series commonly used to synchronize an asynchronous signal?
9. At minimum, how many one-bit storage elements does a 32-bit register need if built from D flip-flops?
10. Why can an always_comb block missing an assignment in one branch cause the synthesis tool to infer a latch?

Once able to answer these questions, learners can explain the principle of storing one bit, distinguish latches from flip-flops, read operating tables for storage elements, understand timing constraints, and describe how multiple bits are combined into registers used in digital circuits and CPUs.
