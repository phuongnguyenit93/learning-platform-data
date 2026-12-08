# Combinational and Sequential Circuits: The Difference in State

A digital circuit receives binary signals at its inputs and produces binary signals at its outputs. Some circuits respond solely based on the input values currently present; other circuits must remember what happened previously to decide the next output. This difference creates the two fundamental categories of digital logic: **combinational circuits** and **sequential circuits**.

Combinational circuits form the foundation of computations and data selection such as binary addition, comparison, encoding, and multiplexing. Sequential circuits add the ability to store state, enabling the construction of registers, counters, controllers, and finite-state machines. Understanding the role of state helps learners connect logic gates to how a CPU stores data and controls execution.

## 1. Two Ways Digital Circuits Produce Outputs

### Combinational circuits: outputs depend on current inputs

In an ideal logic model, the output of a **combinational circuit** depends solely on the combination of input values at the moment under consideration. The circuit has no state-storage elements to remember previous input values.

If we denote the input vector at time t as X(t) and the output vector as Y(t), we describe a combinational circuit by a logic function:

    Y(t) = F(X(t))

When the same input combination is applied, the circuit produces the same logic result, regardless of what values the inputs passed through previously. For example, an AND gate has an output of 1 only when both inputs equal 1.

Common combinational circuit blocks:

- AND, OR, NOT, XOR, NAND, NOR logic gates.
- Adders, subtractors, and comparators.
- Multiplexers, decoders, and encoders.
- Parity-checking and check-code generation circuits.
- Circuits computing addresses or logical results in the datapath.

A combinational circuit may consist of multiple layers of logic gates connected in series. Signals need time to propagate through the gates before the output stabilizes. Therefore, "depends on current inputs" is a functional model after signals have settled; in real hardware, outputs can change after a delay and exhibit brief transient pulses.

### Sequential circuits: outputs also depend on stored state

A **sequential circuit** can store information about the past in the form of **state**. Its output can depend on both the current input and the stored state:

    Y(t) = G(X(t), S(t))

Where S(t) is the current state. The circuit also has a state-update rule:

    S(t+1) = H(X(t), S(t))

Thus, a sequential circuit both computes outputs and decides what state to store for the next step. Applying the same input to the circuit twice can yield different outputs if the prior state differs.

For example, a binary counter has a count-enable input. When counting is enabled, the output value increments by one; when disabled, the counter holds its value. The result depends on the previously stored value, so this is a sequential circuit.

Common sequential circuit blocks:

- Latches and flip-flops.
- Registers and shift registers.
- Counters.
- Finite-state machines (FSM).
- Sequential controllers and cycle-by-cycle interface circuits.

## 2. Direct Comparison

| Criterion | Combinational Circuit | Sequential Circuit |
|---|---|---|
| Basis for producing output | Current inputs | Current inputs and stored state |
| State memory | No state-storage elements in the functional model | Has state-storage elements |
| Input history | Not needed to determine the current result | Can affect the result via state |
| Model | Y = F(X) | Y = G(X, S), next S = H(X, S) |
| Common components | Logic gates, adders, MUX, decoder | Latch, flip-flop, register, counter |
| Typical role | Computing and transforming data | Storing data, counting events, step-by-step control |

A useful self-check is to ask: if the inputs are held constant, does the circuit need to remember a previously stored value to determine the output? If yes, the circuit has sequential behavior. If the output is determined solely by the current input combination once signals stabilize, that is combinational behavior.

## 3. How Do Combinational Circuits Work?

Combinational circuits are built from logic gates. Each gate implements a Boolean function; when gates are connected into a network, the network's output is a Boolean function of the initial inputs.

### Example 1: Half adder

A half adder adds two bits A and B, producing a sum bit S and a carry bit C:

    S = A XOR B
    C = A AND B

Truth table:

| A | B | S (sum) | C (carry) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

The outputs are completely determined by A and B. The half adder does not need to know what result the previous addition produced. Therefore, it is a combinational circuit.

To add multi-bit binary numbers, full adders can be chained so each position processes two input bits and the carry bit propagated from the lower position. A full adder is still a combinational circuit: the sum and carry-out outputs depend only on the three inputs A, B, and carry-in.

### Example 2: Multiplexer

A 2-to-1 multiplexer (MUX) has two data inputs D0, D1 and a select signal S. The output Y is determined as follows:

    Y = (NOT S AND D0) OR (S AND D1)

- When S = 0, Y = D0.
- When S = 1, Y = D1.

A MUX does not store the selected data. If D0, D1, or S changes, the output changes after the circuit's propagation delay. Therefore, a MUX is a combinational block, even though it is often used at the input of registers in sequential circuits.

### Propagation delay and transient states

Real logic gates do not change outputs instantaneously. After an input changes, time is required for the signal to propagate through transistors and logic stages. This duration is called **propagation delay**.

If a path passes through multiple gates in series, the total delay can exceed the delay of a single gate. The path with the largest delay usually limits the speed at which a combinational circuit can operate reliably.

While input signals change non-simultaneously, some intermediate outputs may temporarily produce unwanted values. Such brief pulses are commonly called *glitches* or hazards. Designs must account for this phenomenon if the output drives a sensitive signal, is sampled, or is used as a clock pulse.

## 4. Sequential Circuits Need State-Storage Elements

To remember one bit, a sequential circuit needs an element that can maintain a value after inputs change. The two fundamental components are the **latch** and the **flip-flop**.

### Latch: sensitive to the enable signal level

A latch is a one-bit storage element whose output can change during the time the enable signal is at its active level. For a D latch with an Enable signal:

- When Enable is at the active level, output Q follows input D after the element's delay.
- When Enable is no longer at the active level, the latch holds the last Q value.

Because a latch is level-sensitive, it is called a *level-sensitive* element. While the latch is open, changes on D can propagate to Q. When the latch closes, the data is retained.

### Flip-flop: sampling at a clock edge

A flip-flop typically stores one bit and updates its output at a specific edge of the clock signal. For a rising-edge-triggered D flip-flop:

- At the rising edge of the clock, the value of D is sampled and becomes the new value of Q.
- Between clock edges, Q remains unchanged, provided there is no effect from asynchronous control signals such as reset.

Update model:

    At active clock edge: new Q = sampled D
    Between clock edges: Q holds previous value

Conceptual diagram:

    D ─────────────┐
                   v
              ┌─────────┐
    Clock ───>│ D flip- │───> Q
              │  flop   │
              └─────────┘

Both latches and flip-flops store state, but how they allow data to enter differs. A latch is sensitive to the Enable level; a flip-flop typically samples at a clock edge. These two element types cannot be substituted arbitrarily for each other in every design because they have different timing characteristics and control behavior.

## 5. Clock and Synchronous Sequential Circuits

Many sequential circuits use a **clock** signal to determine when state is updated. Such a circuit is called a **synchronous sequential circuit**.

A clock is typically a periodic signal consisting of high and low levels. A clock edge is a transition instant, such as from 0 to 1 (rising edge) or from 1 to 0 (falling edge). Flip-flops in a clock domain typically sample data on the same edge, keeping state updates coordinated.

    Clock:  ___/‾‾‾\___/‾‾‾\___/‾‾‾\___
                ↑       ↑       ↑
           Rising edge Rising edge Rising edge

Suppose a D flip-flop receives D = 1 before the first rising edge, D = 0 before the second rising edge, and D = 1 before the third rising edge. Q will take 1, 0, and 1 respectively at the corresponding edges and hold its value between edges.

The clock provides coordination timing, but does not by itself make every circuit correct. Data must remain stable long enough around the sampling instant. The design must also satisfy timing constraints such as setup time and hold time.

### Setup time and hold time

- **Setup time** is the minimum duration that data at input D must be stable before the active clock edge.
- **Hold time** is the minimum duration that data must continue to remain stable after that clock edge.

If data changes too close to the sampling edge, the flip-flop can enter an indeterminate state for some period of time called **metastability**. The output may take longer than usual to settle to 0 or 1. Synchronous circuits typically use synchronizer stages to reduce the probability of a metastable state propagating into downstream logic when receiving signals from another clock domain or the external world.

### Asynchronous sequential circuits

Not all sequential circuits share a single clock. An **asynchronous sequential circuit** can update state when inputs or events change, without waiting for a global clock edge. These circuits can respond quickly, but are harder to design and analyze because they depend on path propagation delays, event ordering, and the risk of race conditions.

Additionally, even synchronous circuits can have asynchronous reset or set signals. Therefore, normal state updates should be distinguished from how special control signals affect storage elements.

## 6. Registers: Storing a Binary Word

A **register** is a group of bit-storage elements controlled together to store a binary word. For example, an 8-bit register is typically built from eight flip-flops, each storing one bit.

    D[7:0] ──> [ 8 flip-flops sharing a clock ] ──> Q[7:0]

When an active clock edge occurs, all eight bits can be updated simultaneously. Between edges, the register holds the stored data word. A register can have an enable signal to load data only when permitted, or a reset signal to bring it to a defined state.

Registers are crucial components in a CPU:

- Data registers hold operands and intermediate results.
- The instruction register holds information about the instruction currently being processed.
- The **program counter** holds the address of the next instruction.
- The status register stores flags or control information.

These registers help the CPU preserve state across execution cycles. Combinational circuits such as the ALU can compute results from values read out of registers; the results are then written back to registers at the appropriate clock edge.

## 7. Counters: A Classic Example of a Sequential Circuit

A binary counter stores a current value and updates that value on each event or clock edge. Consider a 2-bit up-counter starting from 00:

| Counted clock edges | Q1 Q0 |
|---:|:---:|
| 0 | 00 |
| 1 | 01 |
| 2 | 10 |
| 3 | 11 |
| 4 | 00 |
| 5 | 01 |

After state 11, the counter wraps back to 00 because there are only two bits. This is a modulo-4 counter.

The counter can be built using two D flip-flops. If the counter increments by one on each clock edge:

    D0 = NOT Q0
    D1 = Q1 XOR Q0

Where Q1, Q0 is the current state and D1, D0 is the data to be loaded at the next clock edge. These two equations form a combinational circuit generating the next state; the two flip-flops store the state. Combining combinational logic and storage elements forms a sequential circuit.

This shows that a sequential circuit does not consist solely of memory elements. It typically has two parts:

1. **Next-state logic:** computes the value to be stored from the current state and inputs.
2. **State-storage elements:** hold the value and update it at the specified time.

## 8. Finite-State Machines

A **finite-state machine (FSM)** models a system using a finite set of states, state-transition conditions, and outputs. FSMs are commonly used to build controllers, communication protocols, elevator controllers, or traffic-light cycles.

An FSM has:

- A set of possible states.
- A current state.
- Input signals.
- Rules for transitioning to the next state.
- Outputs corresponding to the state or to both the state and inputs.

For example, a simple traffic-light controller has three states:

    RED ──timeout──> GREEN
     ^                 |
     |                 | timeout
     |                 v
    YELLOW <───────────┘
             timeout

The controller uses the current state to know which light is on. When the timer signals timeout, transition logic decides the next state. Flip-flops store the state code; combinational logic decodes the state into light-control signals.

Two common ways to describe FSM outputs:

- **Moore:** outputs depend on the current state, Y = G(S).
- **Mealy:** outputs depend on the current state and inputs, Y = G(S, X).

Moore typically ensures outputs change only when the state changes; Mealy can respond to inputs immediately within the current state. The choice depends on timing requirements, output stability, and design complexity.

## 9. Combinational and Sequential Circuits Cooperate in a CPU

A CPU is neither made entirely of combinational circuits nor entirely of sequential circuits. Both circuit types work together to carry out the processing cycle:

    Source registers
          |
          v
    Combinational logic (ALU / control logic)
          |
          v
    Destination register
          |
          └── State used in the next cycle

For example, when executing an addition instruction:

1. Registers supply the two operands to the ALU.
2. Combinational circuits in the ALU compute the sum and status flags.
3. The result goes to the input of the destination register.
4. At the appropriate clock edge, the register captures the result.
5. In the next cycle, the stored value can be used as an input for the following computation.

Combinational logic performs the computation within the cycle; registers store results to maintain state across cycles. A sequential controller decides when data is loaded, which operation is selected, and which execution step happens next.

## 10. How to Identify a Circuit from a Schematic

When reading a logic schematic, you can ask these questions in order:

1. Can the output be expressed purely as a Boolean function of the current inputs?
2. Are there any latches, flip-flops, or storage elements?
3. Is there a feedback path from an output or stored state back into the input logic?
4. Are there clock, enable, reset signals, or state-update events?
5. Does the circuit need to know a value stored from a previous cycle to decide the result?

A feedback path is a clue worth inspecting, though not every feedback path automatically proves a circuit is a state-storing sequential system. One must check whether storage elements or history-dependent behavior are present. Conversely, a sequential schematic may draw next-state logic and flip-flops as separate blocks, so feedback might not be depicted in a visually obvious loop.

## 11. Common Misconceptions

- **Combinational circuits do not mean outputs change instantaneously.** Real gates have propagation delay; the combinational model only describes the logical relationship after signals stabilize.
- **Sequential circuits are not only clocked circuits.** There are asynchronous sequential circuits; latches are also level-sensitive state-storage elements.
- **Clock is not data.** The clock specifies when updates occur, while data is the value being sampled or stored.
- **A register is not a combinational circuit.** A register has bit-storage elements, so it retains state over time.
- **Next-state logic can be combinational.** Sequential circuits commonly combine combinational logic with storage elements.
- **The same input does not guarantee the same output for a sequential circuit.** The current state may differ due to different operating histories.
- **Reset is not always synchronous.** Reset can be designed to be synchronous with the clock or asynchronous depending on the element and system requirements.

## 12. Self-Check

1. If a circuit always produces the same output when given the same input combination after signals stabilize, which category does it belong to? Why?
2. Why is a half adder a combinational circuit even though it produces a carry bit?
3. How does a D flip-flop differ from a latch in how it updates its output?
4. What is the role of the clock in a synchronous sequential circuit?
5. Why does a 2-bit counter need to store state instead of just using a combinational gate network?
6. In a 2-bit counter, which part computes the next state and which part stores the state?
7. What do setup time and hold time help ensure when sampling data?
8. How does a CPU need both combinational and sequential circuits to perform a computation across multiple cycles?

Once able to answer these questions, learners can classify circuits based on whether they store state, describe the relationship between inputs, outputs, and state, and explain why latches, flip-flops, registers, and counters form the foundation of digital systems capable of memory and control.
