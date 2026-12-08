# Finite State Machines and Controlling Circuit Operation

A digital circuit can perform addition, comparison, or bit shifting with combinational logic gates. Yet many devices must remember which step of a procedure they are in: a traffic controller must know the current light phase, a communication controller must know which bit it is waiting for, and a datapath must know when to load operands, when to execute an operation, and when to write back the result. These circuits need **state**.

A **Finite State Machine (FSM)** is a model describing a sequential circuit with a finite set of states, state-transition conditions, and corresponding outputs. Each state represents a meaningful operating mode. At a clock edge, the circuit updates its state based on inputs and the current state; control logic uses the state to assert signals enabling or disabling registers, counters, the ALU, memory, or interfaces.

An FSM is typically implemented in three parts: a **state register** storing the current state, **next-state logic** computing the next state, and **output logic** generating control signals. This organization keeps designs structured, makes every transition testable, and reduces the risk of circuits unintentionally retaining stale values or issuing conflicting signals.

This lesson covers synchronous FSMs, state diagrams and state tables, Moore/Mealy models, state encoding, reset and timing, synthesizable RTL coding, a datapath controller example, and a bit-sequence detector. It also addresses practical pitfalls such as unintended latches, glitches, metastability on asynchronous signals, illegal states, and unsafe transitions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish combinational and sequential circuits, and explain why an FSM needs memory elements.
2. Identify states, inputs, outputs, transition conditions, and the initial state of a control problem.
3. Represent an FSM using a state diagram and state transition table.
4. Distinguish Moore and Mealy machines, and recognize the trade-offs of each model.
5. Explain the roles of flip-flops, clock, reset, and next-state logic.
6. Compare binary, one-hot, and Gray state encodings.
7. Write an FSM in SystemVerilog structured into state register, next-state logic, and output logic.
8. Analyze how an FSM drives datapath control signals on each cycle.
9. Identify inferred latches, glitches, metastability, and clock-domain crossing issues.
10. Design reset, default states, and recovery mechanisms for illegal states.
11. Verify an FSM using testbenches, waveforms, assertions, and boundary cases.
12. Read a state diagram to reason about behavior and check design completeness.

## 1. Combinational and Sequential Circuits

### 1.1. Combinational circuits

In a combinational circuit, the output at the current instant depends solely on the current inputs. The circuit does not store operating history.

Examples:

- AND gate: output equals 1 when both inputs equal 1.
- Adder: output is the sum of two operands.
- Multiplexer: selects one of several inputs based on a select signal.
- Decoder: converts a binary code into a set of output signals.

A combinational circuit can be described by a function:

\[
Y = F(X)
\]

Where X is the input vector and Y is the output vector.

### 1.2. Sequential circuits

A sequential circuit has memory elements. Outputs or next behavior depend on both current inputs and stored state:

\[
S_{next} = F(S_{current}, X)
\]

\[
Y = G(S_{current}, X)
\]

S is the state; X is the input; Y is the output. If outputs depend only on state, this is the Moore form; if they depend on both state and inputs, this is the Mealy form.

For example, an elevator controller must remember the current floor and direction of travel. Looking only at the currently pressed button is insufficient to decide what the motor should do; the decision also depends on the prior state.

### 1.3. Memory elements and feedback

A synchronous FSM typically uses flip-flops to store the state code. Combinational logic reads the current state code and inputs to compute the next state code. This code is loaded into the flip-flops at the selected clock edge.

~~~text
                 ┌──────────────────────┐
Inputs X ───────>│ Next-state logic     │──────┐
                 │ F(state, inputs)     │      │
                 └──────────────────────┘      ▼
                                         ┌─────────────┐
Clock ──────────────────────────────────>│ State       │
Reset ──────────────────────────────────>│ register    │
                                         └──────┬──────┘
                                                │ state
                         ┌──────────────────────┴────────┐
                         ▼                               ▼
                Next-state logic                  Output logic
                                                   G(state, X)
                                                        │
                                                        ▼
                                                Control outputs
~~~

Feedback from the state register enables the circuit to remember state. Without memory elements, a circuit cannot distinguish two different histories if current inputs are identical.

### 1.4. Why is it called finite?

An FSM has a finite set of states S. With N states, binary encoding requires at least:

\[
\lceil \log_2(N) \rceil
\]

bits to represent the state. A one-hot circuit typically uses N flip-flops, giving each state its own bit.

Finiteness makes it possible to enumerate and verify every state and every transition. Even when the overall system contains large counters or data, the control portion can still be modeled as an FSM paired with a datapath.

## 2. Components of an FSM

### 2.1. State set

The state set enumerates the operating modes the circuit can occupy. For example, a simple controller has:

- IDLE: waiting for a request.
- LOAD: loading data.
- EXECUTE: executing the operation.
- WRITEBACK: writing back the result.
- DONE: signaling completion.

State names should reflect behavior or phase; avoid naming states solely after binary codes like STATE_01 without good reason.

### 2.2. Inputs

Inputs determine state transitions. Examples:

- start: start an operation.
- ready: data or resource is ready.
- valid: input carries valid data.
- timeout: timer has expired.
- error: an error condition is detected.
- reset: return the FSM to the initial state.

For synchronous FSMs, inputs used in transition logic must be stable around the sampling clock edge. Signals from push buttons, sensors, or other clock domains must be synchronized and handled appropriately before use.

### 2.3. Outputs and control signals

Outputs can be:

- Register enable signals.
- Multiplexer select signals.
- Memory read/write commands.
- ALU start signals.
- Motor or light control signals.
- Busy, done, or error flags.
- Valid/ready handshake signals.

Outputs must have clear meaning in every state. If multiple signals can be asserted simultaneously, determine whether that is valid or causes conflicting operations.

### 2.4. State transition function

The state transition function specifies the next state from the current state and inputs:

\[
S_{next} = F(S, X)
\]

Examples:

- IDLE and start = 0: stay in IDLE.
- IDLE and start = 1: transition to LOAD.
- LOAD and data_valid = 0: stay in LOAD.
- LOAD and data_valid = 1: transition to EXECUTE.

Every possible input combination should have defined behavior. If a condition is unlisted, specify clearly whether the circuit holds state or moves to a safe state.

### 2.5. Initial state

An FSM needs a starting state after reset, such as IDLE. Reset must set the state register to a defined code so control logic does not start from a random state.

The reset state is part of the specification. If the system must wait for a device to stabilize after power-up, an extra INIT or WAIT_READY state can be included before accepting commands.

## 3. State Diagrams and State Transition Tables

### 3.1. State diagrams

A state diagram depicts:

- Each node as a state.
- Each arrow as a state transition.
- Labels on arrows as input conditions.
- The initial state typically having an incoming arrow originating from nowhere.
- In Moore machines, outputs can be written inside the node; in Mealy machines, outputs are usually written alongside the condition on the arrow.

Example FSM controlling an operation:

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CAPTURE: start
    CAPTURE --> CAPTURE: not data_valid
    CAPTURE --> EXECUTE: data_valid
    EXECUTE --> WRITEBACK
    WRITEBACK --> DONE
    DONE --> DONE: start
    DONE --> IDLE: not start
~~~

The diagram assumes reset returns the FSM to IDLE. While start is held at 1, the FSM stays in DONE until start drops to 0; this prevents repeatedly restarting while a single request remains asserted.

### 3.2. State transition table

A state transition table lists the current state, input condition, and next state.

| Current State | Condition | Next State |
| --- | --- | --- |
| IDLE | start = 0 | IDLE |
| IDLE | start = 1 | CAPTURE |
| CAPTURE | data_valid = 0 | CAPTURE |
| CAPTURE | data_valid = 1 | EXECUTE |
| EXECUTE | any input | WRITEBACK |
| WRITEBACK | any input | DONE |
| DONE | start = 1 | DONE |
| DONE | start = 0 | IDLE |

Tables help uncover missing conditions. If two conditions overlap without an explicit priority order, behavior can become unpredictable.

### 3.3. Condition priority

If a state has multiple transition conditions, priority must be specified. For example, in state RUN:

- If reset is asserted, reset always has highest priority.
- If error = 1, transition to ERROR.
- If stop = 1, transition to STOP.
- If no special condition holds, stay in RUN.

Priority in RTL must match system requirements. Do not rely on accidental ordering of assignments across multiple always blocks.

### 3.4. Self-loop

A self-loop is a transition from a state back to itself. For example, CAPTURE stays in CAPTURE when data_valid is not asserted. A self-loop expresses waiting for a condition without creating a separate WAIT state.

However, if a state handles multiple independent tasks or requires a timeout, splitting into separate states can make the diagram and control signals clearer.

## 4. Moore and Mealy Machines

### 4.1. Moore machine

In a Moore machine, outputs depend only on the current state:

\[
Y = G(S)
\]

For example, state WRITEBACK asserts write_enable; state DONE asserts done. When the state register changes on a clock edge, the corresponding Moore outputs change with the new state.

Advantages:

- Outputs depend less directly on instantaneous input changes.
- Easy to reason about outputs per state.
- Often convenient for generating cycle-stable control signals.

Limitations:

- May require extra states to represent an output pulse.
- Response can be delayed by one cycle compared to a Mealy machine in some designs.
- State count can grow if many output combinations must be encoded by phase.

### 4.2. Mealy machine

In a Mealy machine, outputs depend on both the current state and inputs:

\[
Y = G(S, X)
\]

For example, in state WAIT, if input valid turns on, output accept can assert immediately in the same cycle without waiting for the FSM to transition to another state.

Advantages:

- Can respond to inputs within the same cycle.
- May use fewer states for some protocols.
- Control signals can directly combine with transition conditions.

Limitations:

- Outputs can change when inputs change between clock edges.
- Glitches can appear if combinational paths have unequal delays.
- Requires timing discipline and avoiding driving sensitive signals directly from unsynchronized Mealy outputs.

### 4.3. Comparing Moore and Mealy

| Criterion | Moore | Mealy |
| --- | --- | --- |
| Output function | Depends only on state | Depends on state and input |
| Response timing | Typically follows state after clock edge | Can respond within the cycle when input changes |
| State count | May be larger | May be smaller |
| Input-induced glitch risk | Lower for pure Moore-decoded outputs | Higher if inputs change asynchronously or logic paths skew |
| Analysis | Outputs tied to each state | Outputs tied to state and transition conditions |
| Use cases | Control signals needing stability | Handshakes or pattern detection needing fast response |

Moore does not automatically eliminate every glitch if outputs are decoded from multiple state-register bits that do not ideally switch simultaneously. Nor is Mealy always wrong or unsafe; proper timing design and output registering should be applied when needed.

### 4.4. Example: Mealy 101 sequence detector

Suppose a serial input receives one bit per clock cycle and the circuit must detect the sequence 101, allowing overlapping detections.

State definitions:

- S0: no useful suffix matched yet.
- S1: current suffix is 1.
- S10: current suffix is 10.

Transition table:

| State | Input bit | Next state | detect |
| --- | --- | --- | --- |
| S0 | 0 | S0 | 0 |
| S0 | 1 | S1 | 0 |
| S1 | 0 | S10 | 0 |
| S1 | 1 | S1 | 0 |
| S10 | 0 | S0 | 0 |
| S10 | 1 | S1 | 1 |

When in S10 and receiving bit 1, the sequence 101 completes, so detect = 1. The next state is S1 because the final bit just received is 1 and can serve as the first character of the next sequence. This supports overlap.

~~~mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S0: 0 / detect=0
    S0 --> S1: 1 / detect=0
    S1 --> S10: 0 / detect=0
    S1 --> S1: 1 / detect=0
    S10 --> S0: 0 / detect=0
    S10 --> S1: 1 / detect=1
~~~

This is a Mealy machine because detect depends on both state S10 and the current input bit.

## 5. Synchronous FSM Design

### 5.1. Clock and sampling edge

In a synchronous FSM, the state register typically uses flip-flops triggered on the rising or falling clock edge. Next-state logic must stabilize long enough before the sampling edge to satisfy setup time and remain stable afterward to satisfy hold time.

An overview of one cycle:

~~~text
        rising edge          rising edge
           ▲                    ▲
CLK  ______|‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾|____
           │                    │
STATE  ----[   state S0   ]----[ S1 ]----
             combinational logic
             computes S1 from S0 and input
~~~

The state register does not change continuously with every input fluctuation; it updates on the clock edge. This makes FSM behavior easy to synchronize with other datapath registers.

### 5.2. State register

The state register usually consists of one or more flip-flops. The current state code is held steady between clock edges, aside from asynchronous reset if the design uses that reset type.

### 5.3. Next-state logic

Next-state logic is a combinational circuit computing the upcoming state. It reads the current state and synchronized inputs, then produces next_state. The result is latched into the state register at the clock edge.

### 5.4. Output logic

Output logic decodes the state and may include inputs depending on Moore/Mealy style. Outputs can drive the datapath directly or be registered to reduce glitches and clarify timing.

### 5.5. Why separate the three blocks?

Separating state register, next-state logic, and output logic helps:

- Distinguish storage from combinational logic clearly.
- Ensure state changes only at clock edges.
- Verify every transition easily.
- Avoid assigning the same register in multiple blocks.
- Write testbenches and assertions cleanly.
- Reduce the risk of inferred latches in combinational logic.

## 6. State Encoding

### 6.1. Binary encoding

With N states, binary encoding uses the minimum number of bits:

\[
B = \lceil \log_2(N) \rceil
\]

For example, 5 states require 3 bits, since 2 bits represent only 4 codes.

Advantages:

- Fewer flip-flops.
- Can reduce state register area.
- Useful when the number of states is large.

Limitations:

- State decoding logic may be more complex.
- Some next-state paths may have deeper logic.
- State codes change multiple bits on certain transitions, requiring attention to glitches in combinational decode logic.

### 6.2. One-hot encoding

With one-hot, each state has its own dedicated bit; only one bit is high at any valid instant.

Example with 5 states:

~~~text
IDLE       = 00001
CAPTURE    = 00010
EXECUTE    = 00100
WRITEBACK  = 01000
DONE       = 10000
~~~

Advantages:

- State recognition conditions are usually simple.
- Transition logic can be shallow and fast.
- Can be advantageous on FPGAs rich in flip-flops.

Limitations:

- Requires more flip-flops.
- Must handle cases where zero or multiple bits are set.
- Can increase clock/reset distribution and power consumption due to more state bits.

### 6.3. Gray encoding

Gray encoding assigns codes so adjacent states in a transition sequence differ by one bit. Example:

~~~text
00 → 01 → 11 → 10
~~~

Each transition in the sequence above flips only one bit. This can reduce bit transitions and switching activity in certain circuits. Gray code is especially useful in counters and clock-domain crossings, though not every FSM has a simple linear cycle to exploit Gray encoding.

### 6.4. Comparing encodings

| Encoding | Flip-flop Count | Logic Characteristics | When to Consider |
| --- | --- | --- | --- |
| Binary | About log2(N) | More decoding depending on the FSM | Saving registers, ASICs, or FSMs with many states |
| One-hot | N | Simple decoding, potentially fast | FPGAs or FSMs needing tight timing |
| Gray | Usually near binary | Adjacent transitions flip one bit | Reducing switching in structured transition chains |

Synthesis tools may automatically recode FSMs based on timing/area goals and target technology. Optimal encoding depends on FPGA/ASIC, cell library, fan-out, clock frequency, and transition structure.

## 7. Reset and Safe States

### 7.1. Synchronous reset

A synchronous reset is sampled only at the clock edge. Example:

~~~systemverilog
always_ff @(posedge clk) begin
    if (rst) begin
        state <= IDLE;
    end else begin
        state <= next_state;
    end
end
~~~

Its advantage is that reset belongs to the clock domain and is easy to analyze for timing. If reset pulses high and low between two clock edges, the state register may miss that reset pulse.

### 7.2. Asynchronous reset

An asynchronous reset forces flip-flops into the reset state without waiting for a clock edge. It is useful when hardware must enter a defined state even before the clock stabilizes.

However, releasing an asynchronous reset near a clock edge can violate recovery/removal timing and cause metastability. A design can often assert reset asynchronously while deasserting synchronously per clock domain via a reset synchronizer. Implementation must follow cell libraries and FPGA/ASIC guidelines.

### 7.3. Choosing the reset state

The reset state should put the system into a safe mode, for example:

- Motors off.
- Memory write signals inactive.
- Chip selects deselected.
- Output valid equal to 0.
- Controller waiting for a new request.

IDLE is not always the safe state. For physical control systems, the reset state must be determined based on hazards and equipment safety requirements.

### 7.4. Illegal states

Binary encoding can have unused codes; one-hot can encounter zero-hot or multi-hot codes due to faults or improper initialization. FSM logic must define behavior for illegal states.

For instance, the default branch of next-state logic sends state to IDLE or SAFE. In some safety-critical systems, it must raise an error flag, log the cause, and transition to a dedicated SAFE state rather than silently returning to IDLE.

### 7.5. Recovery and fault tolerance

An FSM can be designed to detect illegal states:

- Binary: check whether the code belongs to the valid code set.
- One-hot: check the one-hot property, i.e., exactly one bit is set.
- Parity or redundant codes can be used to detect bit errors.
- A watchdog or timeout can drive the FSM to a recovery state.

Self-recovery must be weighed against safety. If an error state could cause hazardous outputs, outputs must be driven to safe values immediately upon fault detection.

## 8. Writing FSMs in SystemVerilog

### 8.1. Three-block template

A common template:

~~~systemverilog
typedef enum logic [2:0] {
    IDLE,
    CAPTURE,
    EXECUTE,
    WRITEBACK,
    DONE
} state_t;

state_t state, next_state;

// 1. State register
always_ff @(posedge clk) begin
    if (rst) begin
        state <= IDLE;
    end else begin
        state <= next_state;
    end
end

// 2. Next-state logic
always_comb begin
    next_state = state;

    case (state)
        IDLE: begin
            if (start)
                next_state = CAPTURE;
        end

        CAPTURE: begin
            if (data_valid)
                next_state = EXECUTE;
        end

        EXECUTE: begin
            next_state = WRITEBACK;
        end

        WRITEBACK: begin
            next_state = DONE;
        end

        DONE: begin
            if (!start)
                next_state = IDLE;
        end

        default: begin
            next_state = IDLE;
        end
    endcase
end

// 3. Output logic: mostly Moore, with a Mealy handshake output
always_comb begin
    load_en  = 1'b0;
    alu_en   = 1'b0;
    write_en = 1'b0;
    busy     = 1'b0;
    done     = 1'b0;

    case (state)
        CAPTURE: begin
            load_en = data_valid;
            busy    = 1'b1;
        end

        EXECUTE: begin
            alu_en = 1'b1;
            busy   = 1'b1;
        end

        WRITEBACK: begin
            write_en = 1'b1;
            busy     = 1'b1;
        end

        DONE: begin
            done = 1'b1;
        end

        default: begin
            // IDLE or illegal code: outputs keep safe defaults
        end
    endcase
end
~~~

This is a synthesizable SystemVerilog RTL example in tools supporting enum, always_ff, and always_comb. Signals start and data_valid must be synchronized to clk before entering the FSM if they come from asynchronous sources.

In this example, alu_en, write_en, busy, and done depend solely on state and are thus Moore outputs. load_en also depends on data_valid so data is latched only when valid; this signal alone has Mealy character. If purely Moore outputs are required everywhere, CAPTURE can be split into WAIT_DATA and LOAD: WAIT_DATA waits for data_valid, then the FSM moves to LOAD for one cycle to assert load_en purely from state.

### 8.2. Why are default values needed?

In always_comb, assigning default values to next_state and every output before case ensures every execution path has an assignment. If an output goes unassigned in one branch, the tool may infer a latch to retain the previous value.

Latches are not always wrong, but in synchronous FSMs of this style, unintended latches are usually bugs. Setting explicit defaults prevents combinational logic from needing to remember old values.

### 8.3. Blocking and nonblocking assignments

In SystemVerilog:

- Use nonblocking assignment <= for the state register and sequential registers inside always_ff.
- Use blocking assignment = for combinational calculations inside always_comb.
- Do not assign the same state register from multiple always_ff/always blocks.
- Avoid using blocking assignments to update state registers in ordinary synchronous designs.

Nonblocking assignment models register updates in the NBA simulation region, allowing registers clocked on the same edge to read old values and update concurrently per hardware semantics.

### 8.4. Combinational outputs vs. registered outputs

Moore outputs decoded from the current state can exhibit brief glitches when multiple state bits change and decode paths have unequal delays. If control signals feed sensitive circuits or off-chip pins, outputs can be registered or suitable encoding/decoding used to meet timing.

Registering outputs adds flip-flops and can add one cycle of latency, so protocol effects must be checked. Another option is designing state encoding so key control signals are directly state bits, as in some one-hot FSMs.

### 8.5. Avoiding unintended latch inference

Bad example:

~~~systemverilog
always_comb begin
    case (state)
        IDLE:  load_en = 1'b0;
        CAPTURE: load_en = data_valid;
        // Missing assignments in other states
    endcase
end
~~~

load_en is not assigned in all branches. Simulation may retain the old value and synthesis may create a latch.

Good approach:

~~~systemverilog
always_comb begin
    load_en = 1'b0;

    case (state)
        CAPTURE: load_en = data_valid;
        default: ;
    endcase
end
~~~

### 8.6. Two-block and one-block FSMs

FSMs can also be written in two blocks (state register + combined next-state/output combinational block) or a single sequential block. The three-block style is usually easy to read and separates responsibilities cleanly. A one-block style can be shorter for small FSMs, though it requires care with nonblocking assignments, output latency, and testbench style.

There is no single mandatory template for all projects; follow your team's coding standard and verify that the RTL synthesizes as intended.

## 9. Controlling a Datapath with an FSM

### 9.1. Datapath and control unit

A datapath contains data-processing elements such as:

- Register file or data registers.
- ALU.
- Multiplexers.
- Counters or address registers.
- Memory read/write interfaces.

The control unit uses an FSM to coordinate when these elements act. For example:

- CAPTURE: enable loading operands into registers.
- EXECUTE: enable ALU operation and select operands.
- WRITEBACK: write result to the destination register.
- DONE: assert completion signal.

~~~text
                 ┌───────────────────────┐
Inputs/handshake ─> FSM control unit     │
                 │ state + transition    │
                 └───────────┬───────────┘
                             │ control signals
           ┌─────────────────┼──────────────────┐
           ▼                 ▼                  ▼
      Register enable     ALU select       Memory control
           │                 │                  │
           └─────────────────┴──────────────────┘
                             ▼
                         Datapath
                             │ status/ready
                             └──────────────> FSM
~~~

Status/ready paths from the datapath back to the FSM create control feedback. For example, the FSM transitions from CAPTURE to EXECUTE only when data is valid.

### 9.2. Control cycle example

With the FSM from Section 8:

| Cycle | State | Condition / Action | Key Signals |
| --- | --- | --- | --- |
| C0 | IDLE | Waiting for start | busy=0 |
| C1 | CAPTURE | Waiting for data_valid | busy=1 |
| C2 | EXECUTE | ALU executes | alu_en=1 |
| C3 | WRITEBACK | Writing result | write_en=1 |
| C4 | DONE | Signaling done, waiting for start low | done=1 |
| C5 | IDLE | Ready for next request | busy=0 |

If data_valid is not asserted in C1, the FSM stays in CAPTURE and does not assert load_en. Once data_valid is sampled at the clock edge, state transitions to EXECUTE; the datapath can latch data on that edge per the defined protocol.

### 9.3. Valid/ready handshake

In streaming interfaces, valid/ready typically represents a transfer when both equal 1 at a clock edge:

\[
transfer = valid \land ready
\]

The FSM can wait for valid, assert ready when space is available, and transition once a transfer occurs. Valid alone must not be treated as a transfer if the protocol requires ready to be high as well.

If ready is generated by the FSM and valid comes from another module, define timing clearly and avoid long combinational paths across modules. Some protocols forbid combinational loops between valid and ready.

### 9.4. Timeout and error states

If the datapath never asserts data_valid or done, the FSM can wait indefinitely. A timeout counter can be added:

- WAIT: wait for ready.
- If ready: transition to EXECUTE.
- If timeout: transition to ERROR.
- ERROR: signal fault, hold outputs safe, and wait for reset/acknowledge.

The counter usually resides in the datapath or a timer block; the FSM controls enable/reset and checks the timeout flag.

## 10. Bit-Sequence Detector Example Using an FSM

### 10.1. Specification

Input serial_in receives one bit per clock cycle. The circuit asserts detect when the most recent three bits are 101. Overlap is allowed, meaning the last bit of one detection can be the first bit of the next sequence.

### 10.2. States

- S0: no matching suffix yet.
- S1: suffix 1 seen.
- S10: suffix 10 seen.

Each state represents the longest suffix of received data that can be a prefix of the target pattern.

### 10.3. Illustrative RTL

~~~systemverilog
typedef enum logic [1:0] {
    S0,
    S1,
    S10
} detector_state_t;

detector_state_t state, next_state;
logic detect;

always_ff @(posedge clk) begin
    if (rst) begin
        state <= S0;
    end else begin
        state <= next_state;
    end
end

always_comb begin
    next_state = state;
    detect = 1'b0;

    case (state)
        S0: begin
            if (serial_in)
                next_state = S1;
            else
                next_state = S0;
        end

        S1: begin
            if (serial_in)
                next_state = S1;
            else
                next_state = S10;
        end

        S10: begin
            if (serial_in) begin
                detect = 1'b1;
                next_state = S1;
            end else begin
                next_state = S0;
            end
        end

        default: begin
            next_state = S0;
            detect = 1'b0;
        end
    endcase
end
~~~

This is a Mealy detector: detect depends on state S10 and serial_in. If detect must drive an off-chip output or requires a clean synchronous pulse, detect can be registered at the clock edge while adjusting protocol latency accordingly.

### 10.4. Checking overlap

Input stream 10101 has two occurrences of 101:

- First three bits: 101.
- Last three bits: 101.

After the first detection, the FSM moves to S1 because the last bit of the pattern is 1. The next two bits are 0 and then 1, so the FSM detects the second occurrence. Moving back to S0 after the first detection would miss this overlapping pattern.

## 11. Timing, Glitches, and Metastability

### 11.1. Setup time and hold time

Flip-flops require data stability for a window before the clock edge (setup time) and after the clock edge (hold time). If next-state logic is too deep, signals can arrive late and violate setup. If a data path changes too early or has too short a delay, it can violate hold.

Timing closure must examine:

- Clock period and clock uncertainty.
- Flip-flop clock-to-Q delay.
- Combinational logic delay.
- Routing/interconnect delay.
- Flip-flop setup/hold requirements.
- Clock skew and clock domains.

### 11.2. Glitches in combinational logic

When multiple inputs change close together while logic paths have different delays, combinational outputs can exhibit brief unwanted pulses. With Mealy outputs, an input changing mid-cycle can immediately change the output.

Mitigations:

- Register critical outputs.
- Use synchronous control signals.
- Design state encoding and decode logic carefully.
- Never use glitchy outputs as clocks or asynchronous controls.
- Check timing and waveforms.

Not every glitch causes failure; the question is whether the glitch enters a sampling element or sensitive device.

### 11.3. Metastability

If an asynchronous signal changes near a clock edge, the sampling flip-flop can enter a metastable state: its output fails to settle to 0 or 1 within normal time. Metastability probability decreases with settling time and synchronizer quality, but cannot be reduced to absolute zero.

A single-bit signal entering a clock domain usually uses two series synchronizer flip-flops:

~~~text
Async input
     │
     ▼
┌──────────┐   ┌──────────┐
│ Sync FF1 │──>│ Sync FF2 │──> Synchronized signal
└──────────┘   └──────────┘
       same clock domain
~~~

Two flip-flops lower the probability of metastability propagating to downstream logic. The synchronizer must be placed close to the input with no combinational logic inserted between the two stages.

### 11.4. Clock-domain crossing

If signals arrive from another clock domain, synchronizing a single bit is not enough. On multi-bit buses, bits can be sampled at different instants, creating inconsistent values.

Common techniques:

- Synchronized request/acknowledge handshake.
- Asynchronous FIFO with Gray-coded pointers.
- Toggle synchronizer for events.
- Pulse stretching or event counters when appropriate.
- CDC constraints and static analysis.

Do not feed an asynchronous multi-bit bus directly into an FSM merely because each bit passed through its own flip-flop. A protocol is needed to ensure data stability when sampled.

### 11.5. Button debouncing

Mechanical push buttons can bounce and produce multiple transitions in a short interval as contacts vibrate. Connected directly to an FSM, a single press could be interpreted as multiple events.

Typically needed:

1. Synchronize the button signal into the clock domain.
2. Use a counter or digital filter requiring a stable level long enough.
3. Generate a single event pulse upon detecting a valid edge.
4. Feed the synchronized event into the FSM.

Debouncing handles contact bounce; synchronizers handle clock-domain crossing and metastability. The two solve related problems and do not replace each other.

## 12. Testing and Verifying FSMs

### 12.1. Checking every state transition

For each state, list all relevant input combinations and verify next_state/outputs. Ensure no missing branches, no unintended overlapping conditions, and clear reset behavior.

### 12.2. Testbenches

A testbench must drive clock/reset and stimulate inputs across cycles. For the controller example, test:

- Reset while the FSM is in each state.
- start never asserted.
- start asserted for one cycle.
- start held at 1 for multiple cycles.
- data_valid arriving immediately or delayed many cycles.
- data_valid changing near clock edges.
- Illegal states if simulation allows forcing state.
- Error/timeout if supported by the specification.

### 12.3. Assertions and invariants

Assertions can check properties such as:

- Never assert two conflicting write commands simultaneously.
- busy and done are never both high if specification requires mutual exclusion.
- When state = IDLE, datapath control outputs hold safe values.
- After reset, state must be IDLE.
- While data_valid is low, the FSM remains in CAPTURE.
- Every valid state has defined transitions or self-loops.

SystemVerilog assertion example:

~~~systemverilog
assert property (@(posedge clk) disable iff (rst)
    !(busy && done)
);

assert property (@(posedge clk) disable iff (rst)
    state == IDLE |-> !(load_en || alu_en || write_en)
);
~~~

Assertion syntax and support depend on the simulator/synthesis flow. Some assertions are for verification only and are not synthesized into hardware.

### 12.4. Waveforms

Waveforms help inspect:

- clk and rst.
- state/next_state.
- Handshake inputs.
- Output enables.
- Datapath counters and status.

When waveforms differ from expectations, check sampling edges, reset polarity, nonblocking assignment order, and whether inputs are synchronized.

### 12.5. Coverage

State coverage confirms every state was visited. Transition coverage confirms every arrow was exercised. Condition coverage checks true/false conditions. For critical FSMs, add sequence coverage for event sequences and corner cases.

Reaching 100% state coverage alone is insufficient: a state may have been visited while an important transition branch remained untested.

## 13. Common FSM Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Undefined reset state | Starts in an unknown state | Define reset and safe initial state |
| Missing defaults in always_comb | Infers latches or holds unintended values | Assign defaults to next_state and all outputs |
| Driving the same state register in multiple always blocks | Multiple drivers, confusing simulation | One sequential block owns state |
| Unsynchronized asynchronous inputs | Metastability or wrong transitions | Synchronizer / CDC protocol |
| Using Mealy outputs directly as clocks | Clock glitches, hard-to-control timing | Use real clocks and synchronous enables |
| Forgetting self-loops while waiting | FSM leaves state prematurely | Specify behavior while condition is unmet |
| Unhandled illegal state codes | Circuit hangs or drives hazardous outputs | Default recovery and safe outputs |
| Unhandled held-high start | Unintended repeated restarts | Handshake, edge detect, or wait for start low |
| Missing timeout checks | FSM waits forever | Timeout counter and ERROR state |
| Overlapping transition conditions | Ambiguous transition priority | Define explicit priority |
| Assuming Moore outputs never glitch | Multi-bit decode can still glitch | Register outputs or check timing |
| Checking only state coverage | Untested transition branches | Transition/condition/sequence coverage |

## 14. Process for Designing an FSM from Requirements

An applicable workflow:

1. **Describe behavior:** write the procedure in plain language, stating start and end conditions.
2. **List states:** each state represents a clear control mode.
3. **List inputs/outputs:** identify source, clock domain, polarity, and meaning of each signal.
4. **Draw the state diagram:** show all transitions and conditions.
5. **Build the state table:** check completeness and priority.
6. **Choose Moore/Mealy:** decide whether outputs depend on state alone or state + inputs.
7. **Choose encoding:** binary, one-hot, or Gray per technology targets.
8. **Define reset and safe state:** specify safe outputs on reset/fault.
9. **Write RTL:** separate state register, next-state logic, and output logic.
10. **Simulate:** test reset, normal flow, boundary, and error cases.
11. **Check synthesis/timing:** inspect latches, state recoding, setup/hold, and critical paths.
12. **Verify on hardware:** observe signals, clock-domain crossings, and real behavior.

## 15. Self-Check Exercises

### Exercise 1: Combinational or sequential?

One circuit's output always equals the XOR of its two current inputs. Another circuit asserts done three cycles after receiving start. Which circuit needs state?

**Hint:** The XOR circuit is combinational; the controller asserting done after three cycles needs a counter or FSM to track progress.

### Exercise 2: Identify FSM components

A controller has IDLE, WAIT, RUN, DONE; inputs start and ready; outputs busy and done. Identify the states, inputs, and outputs.

**Hint:** The first four names are states; start/ready are inputs; busy/done are outputs. Transition conditions between states must be defined.

### Exercise 3: Moore or Mealy?

A detector turns on its output during the very cycle it receives the final bit of a pattern, based on current state and the new bit. Which type is this?

**Hint:** Mealy, because the output depends on both state and current input.

### Exercise 4: Binary encoding

An FSM has 9 states. What is the minimum number of flip-flops required for binary encoding?

**Hint:** ceil(log2(9)) = 4 bits.

### Exercise 5: One-hot encoding

An FSM has 6 states. How many state flip-flops does one-hot need, and what characterizes valid codes?

**Hint:** 6 flip-flops; exactly one bit is high at a time.

### Exercise 6: Unintended latches

In always_comb, write_en is assigned only in state WRITEBACK. Why should write_en = 0 be assigned before the case statement?

**Hint:** So that other states also have a defined value; without an assignment, the tool may infer a latch holding the old value.

### Exercise 7: Handshake

A transfer occurs only when valid and ready are both 1 at the clock edge. If valid=1 and ready=0, should the FSM consider the data received?

**Hint:** No. The producer must hold valid/data per the protocol until the handshake completes.

### Exercise 8: Metastability

A push button connects directly to the input of an FSM running on a 100 MHz clock. Why should there be a synchronizer?

**Hint:** The button is asynchronous to the clock; transitions near the sampling edge can make the flip-flop metastable. A synchronizer reduces the probability of that state propagating into logic.

### Exercise 9: Overlap detector

For the 101 detector, why does it transition to S1 rather than S0 after detecting the pattern?

**Hint:** The last bit of the pattern just received is 1, which can simultaneously be the first bit of the next pattern; S1 preserves suffix information to detect overlap.

### Exercise 10: State recovery

A one-hot FSM ends up with code 00000 after a fault. Why must the default branch specify a safe state and safe outputs?

**Hint:** A zero-hot code is not a valid state; if unhandled, the FSM may hang or drive wrong control signals.

## 16. Core Terminology

| Term | Meaning |
| --- | --- |
| **Finite State Machine (FSM)** | Sequential model with a finite set of states and transition rules |
| **State** | Current operating mode of the circuit |
| **State register** | Flip-flops storing the current state code |
| **Next-state logic** | Combinational logic computing the next state |
| **Output logic** | Logic generating outputs from state and possibly inputs |
| **State diagram** | Graph of nodes/states and arrows/transitions |
| **State transition table** | Table of current state, inputs, and next state |
| **Moore machine** | FSM whose outputs depend only on state |
| **Mealy machine** | FSM whose outputs depend on state and inputs |
| **Binary encoding** | State encoding using the minimum number of binary bits |
| **One-hot encoding** | Each state has its own bit, one bit active at a time |
| **Gray encoding** | Encoding where adjacent states in a designed sequence flip one bit |
| **Flip-flop** | Storage element sampling data on a clock edge |
| **Clock** | Timing signal coordinating sequential updates |
| **Reset** | Signal forcing the state register to a defined state |
| **Setup time / hold time** | Data stability intervals before/after the sampling edge |
| **Latch** | Level-sensitive storage element; can be unintentionally inferred in RTL |
| **Glitch** | Brief unwanted pulse due to unequal logic path delays |
| **Metastability** | Unsettled state of a storage element upon violating sampling timing |
| **Synchronizer** | Circuit synchronizing an asynchronous signal into a clock domain |
| **Clock-domain crossing (CDC)** | Exchanging signals/data across different clock domains |
| **Handshake** | Producer/consumer coordination mechanism, e.g., valid/ready |
| **Datapath** | Data storage and processing elements of a circuit |
| **Control unit** | Block generating signals that control the datapath |
| **State recovery** | Mechanism returning an FSM to a valid/safe state after an error |
| **Coverage** | Extent to which states, transitions, and conditions have been tested |

An FSM turns control requirements into a finite model that can be drawn, tabulated, written in RTL, and verified. The state register remembers which step the circuit is on; next-state logic decides the next step; output logic controls the datapath or devices. Moore ties outputs to states, while Mealy enables same-cycle response to inputs; binary, one-hot, and Gray offer different trade-offs in flip-flop count, logic depth, and switching. **Specify every state and transition condition, define reset/safe states, synchronize inputs, and verify timing**; a correct FSM not only follows the happy path, but also behaves deterministically when waiting indefinitely, receiving error signals, or encountering illegal state codes.
