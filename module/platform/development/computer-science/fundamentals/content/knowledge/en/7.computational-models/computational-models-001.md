# Models of Computation and Why Computation Must Be Separated from the Execution Device

A program can compute the sum of numbers on a laptop, a server, a phone, or an embedded device. These devices use different processors, operating systems, memory, and input/output mechanisms, yet we can still describe the process uniformly: **read the numbers one by one, add them to a sum variable, and return the result**. Describing computation independently of the device is an important step forward in computer science.

A **model of computation** is an abstract system that specifies how state is represented, which operations are permitted, and how a computational process transitions from one state to another. It lets us study *what a machine can do*, *how an algorithm works*, and *how many resources are needed* before worrying about a specific chip, operating system, or programming language.

Not every model has the same expressive power: **finite-state machines** handle rules with a fixed number of states well; **stack-based machines** suit nested structures; **Turing machines** are commonly used to study computability in general; and the **RAM model** is close to programming with variables and arrays, making it convenient for analyzing algorithms. This lesson builds the intuition to choose the right model and understand its limits.

## Learning Objectives

After this lesson, you can:

1. Distinguish between a **problem**, a **model of computation**, an **algorithm**, a **program**, and an **execution device**.
2. Identify the components of a model: state, input data, state transition rules, halting conditions, and output.
3. Describe a bit-string checking problem using a finite-state machine and implement the corresponding rules in Python.
4. Compare the expressive power of finite-state machines, stack-based machines, Turing machines, and the RAM model.
5. Explain the difference between **computability**, **correctness**, and **efficiency**; understand the role of complexity and physical limits.
6. State why separating computation from hardware helps with proving, testing, optimizing, porting across platforms, and designing real systems.

## 1. Three Different Questions About a Computation

Suppose we need to check whether a bit string has an **even or odd number of 1 bits**. We can ask three questions:

| Question | Subject of study | Example |
| --- | --- | --- |
| **What is the problem?** | Inputs, outputs, and correctness criteria | Receive a bit string; return `true` when the count of `1`s is even |
| **How to solve it?** | Rules and computational steps | Each time `1` is seen, switch between the two even/odd states |
| **Which device does it run on?** | Implementation and physical resources | Python running on a CPU; a digital circuit updating a one-bit state |

The problem statement does not force the use of Python, an electronic circuit, or a Turing machine. The algorithm does not have to depend on an operating system. Different devices can still implement the same computational rule.

### Layered Diagram

```mermaid
flowchart TD
    A["Problem / specification\nInput, Output, correctness requirements"] --> B["Choose model of computation\nStates and allowed operations"]
    B --> C["Design algorithm\nTransition rules and halting condition"]
    C --> D["Implement program / circuit\nData types, instructions, APIs"]
    D --> E["Real device and environment\nCPU, RAM, OS, network"]
    E --> F["Observed result"]
    F -. "Verify against specification" .-> A
```

The diagram shows a common design flow; in practice, the layers can be adjusted back and forth. For example, an algorithm well suited to a sequential processing model may need changes to take advantage of a parallel GPU; however, the **input/output requirements** of the problem can remain stable.

## 2. What Does a Model of Computation Need to Define?

At a high level, a model of computation specifies:

1. **Data and representation:** the symbols, values, or structures the system can read and store.
2. **State:** the information needed to describe the situation at a step, such as the reading position, a counter, or memory contents.
3. **Transitions:** from the current state and the data being examined, how the system can produce the next state.
4. **Initial condition:** how the program receives input and which state it is initialized in.
5. **Halting/accepting condition:** when computation finishes, and when input is accepted or rejected.
6. **Output determination:** how the final state or data is interpreted as a result.

We can visualize a single computational step as:

```text
(current state, data being processed)
                 |
          transition rule
                 v
(next state, updated data/output)
```

Not every model organizes each component the same way. For instance, a finite-state machine has only **a finite number of states**; a Turing machine can read/write on an idealized tape without a preset bound; a program on the RAM model uses operations on memory cells and registers. What they share is **rules clear enough to describe computation** without referring to a specific physical device.

### Determinism and Nondeterminism

If each state and input symbol allows only **one** next transition, we are talking about a **deterministic** process under the appropriate definition of the model. In a **nondeterministic** model, multiple valid transitions may exist from the same state.

Nondeterminism in computation theory is a mathematical tool for describing possible branches; it is **not synonymous** with a physical machine randomly "guessing" a successful branch. When implemented, a concrete search, simulation, or handling rule is required.

## 3. Running Example: A Two-State Machine Checking Even Parity of 1 Bits

**Problem:** receive a string consisting only of `0` and `1`; return `true` if the string contains an **even number of 1 bits**, otherwise return `false`. The empty string has 0 `1` bits, so it is considered even.

Examples:

| Input | Number of 1 bits | Result |
| --- | ---: | --- |
| `""` | 0 | `true` |
| `"0"` | 0 | `true` |
| `"1"` | 1 | `false` |
| `"11"` | 2 | `true` |
| `"101101"` | 4 | `true` |
| `"10110"` | 3 | `false` |

We **do not need to remember the entire string or the exact count of 1 bits**. To decide even/odd at any moment, we only need to know whether the number of `1` bits read so far is even or odd. This is an example of **state abstraction**: keeping just enough information to solve the problem.

### 3.1. Building a Finite-State Machine

Define two states:

- `E` (*even*): an even number of `1` bits has been read.
- `O` (*odd*): an odd number of `1` bits has been read.

The machine starts at `E` because no bits have been read yet, meaning 0 `1` bits have been seen. Each time `0` is read, parity stays the same; each time `1` is read, the state flips.

| Current state | Read `0` | Read `1` |
| --- | --- | --- |
| `E` | `E` | `O` |
| `O` | `O` | `E` |

```mermaid
stateDiagram-v2
    [*] --> E
    E --> E: 0
    E --> O: 1
    O --> O: 0
    O --> E: 1
```

When the entire string has been read, **accept** if in `E`; **reject** if in `O`. The diagram only describes the machine's rules; it does not require knowing processor specs, memory cell addresses, or physical time between transitions.

### 3.2. Formal Description as a 5-Tuple

A **deterministic finite automaton** (DFA) is commonly denoted:

$$
M=(Q,\Sigma,\delta,q_0,F),
$$

where:

| Component | Meaning | Parity-checking machine |
| --- | --- | --- |
| `Q` | Finite set of states | `{E,O}` |
| `Σ` | Input alphabet | `{0,1}` |
| `δ` | State transition function | Table in Section 3.1 |
| `q₀` | Start state | `E` |
| `F` | Set of accepting states | `{E}` |

The transition function has mathematical type `δ: Q × Σ → Q`. In this example, `δ(E,1)=O` and `δ(O,1)=E`. After reading an entire string, we look at the final state to decide whether the string is accepted.

The set of strings accepted by the machine is called the **language** of the machine:

$$
L=\{w\in\{0,1\}^{*}\mid \text{the number of 1 symbols in }w\text{ is even}\}.
$$

The notation `{0,1}*` here means all **finite** strings over the alphabet `{0,1}`, including the empty string. We are describing a **set of strings**, not just a single input example.

### 3.3. Tracing a Computation

Consider the string `"101101"`. The initial state is `E`:

| Step | Symbol just read | State after step | Number of 1 bits seen |
| ---: | --- | --- | ---: |
| 0 | None yet | `E` | 0 |
| 1 | `1` | `O` | 1 |
| 2 | `0` | `O` | 1 |
| 3 | `1` | `E` | 2 |
| 4 | `1` | `O` | 3 |
| 5 | `0` | `O` | 3 |
| 6 | `1` | `E` | 4 |

The machine ends at `E`, so it returns **even**. The column counting `1` bits is only for explanation and verification; **the DFA itself does not need to maintain an integer counter**.

### 3.4. Implementing the Same Rules in Python

```python
def so_bit_mot_chan(bits: str) -> bool:
    """Return True when a valid bit string contains an even number of '1's."""
    if not isinstance(bits, str):
        raise TypeError("Input must be a string")

    chan = True  # Initially there are 0 '1' bits.
    for vi_tri, ky_tu in enumerate(bits):
        if ky_tu == "1":
            chan = not chan
        elif ky_tu != "0":
            raise ValueError(
                f"Character at position {vi_tri} is not '0' or '1'"
            )
    return chan


print(so_bit_mot_chan("101101"))  # True
print(so_bit_mot_chan("10110"))   # False
print(so_bit_mot_chan(""))        # True
```

The Boolean variable `chan` represents `E` when `True` and `O` when `False`. The loop simulates reading the sequence of symbols. The input validation layer distinguishes a **valid bit string with an odd number of 1 bits** from an **invalid string**, such as `"10x1"`; in service design, these two cases should not be collapsed into the same `False` result.

The function does not read files, receive network packets, or update a database; it processes a string according to deterministic rules. A web application, command-line tool, or embedded program can invoke equivalent logic through an appropriate way of receiving and representing input.

### 3.5. Proving Correctness with an Invariant

**Loop invariant:** after reading a prefix of the string, the variable `chan` equals `True` **if and only if** the number of `1` symbols in that prefix is even.

1. **Initialization:** the empty prefix has 0 `1` symbols, so `chan=True` is correct.
2. **Maintenance:** reading `0` does not change the count of `1`s, and the code keeps `chan` unchanged. Reading `1` flips the parity, and the code negates `chan`.
3. **Termination:** after reading the entire valid string, the invariant guarantees `chan` is true precisely when the total number of `1` bits is even.

Therefore, the algorithm satisfies the specification. For a string of length `n`, it examines each character once, so the time is **`O(n)`**; storing only one state variable and a loop variable uses **`O(1)` auxiliary memory** in a model that treats per-character access as constant cost. The memory holding the input string is not counted in that auxiliary memory.

If we need to distinguish millions of possibilities for an **exact count**, two states are no longer enough; the model must add appropriate memory capacity. This shows the power and limit of abstraction: keeping minimal information is simple, but we must not discard information that determines the outcome.

## 4. When Is a Finite-State Machine Not Enough?

A DFA has only **a finite number of states**. It recognizes **regular languages**, but it cannot remember an amount of information that grows without bound as input length increases.

### 4.1. Nested Parentheses Example

Consider the problem: is a string consisting of `(` and `)` a valid balanced parentheses sequence?

```text
""       valid
"()"     valid
"(())"   valid
"()()"   valid
"(()"    invalid
")("     invalid
```

To know whether a `)` has a corresponding unclosed `(`, we must track the **nesting depth**. The depth can be arbitrarily large if no bound is placed on the input, so a machine with only a finite number of states **cannot recognize all balanced parentheses strings of unbounded depth**.

In the case of **only one kind of bracket**, a non-negative counter suffices when scanning: increment on `(`, decrement on `)`; never allow the depth to become negative, and at the end of the string the depth must be 0. However, that counter must be able to grow with input length. If there are multiple bracket types `()`, `[]`, `{}` and matching types at each nesting level is required, a **stack** helps remember the order of open brackets.

### 4.2. Pushdown Automaton

A **pushdown automaton** (PDA) extends a finite-state machine with a **stack**:

- Read an opening bracket: push the bracket type onto the stack (*push*).
- Read a closing bracket: check the top element of the stack; if it is the same type, remove it (*pop*); if it does not match, reject.
- Read to the end of the string: accept if there were no errors and the stack has returned to a valid accepting configuration.

For example, with `"([{}])"`, the opening brackets are pushed onto the stack in sequence; the closing brackets must be popped in **reverse order**. That is why a **LIFO** (last in, first out) structure is appropriate.

PDAs model nested structures, relating to **programming language syntax**, expression analysis, and parsers. However, handling all semantic properties of a modern programming language requires mechanisms beyond bracket recognition or context-free grammars.

## 5. Turing Machines: The Foundational Model for Asking What Is Computable

A **Turing machine** is a mathematical model consisting of:

- A **finite control unit** with states.
- An idealized **tape of cells** that can extend without a preset bound in the model, where each cell holds a symbol from a finite alphabet.
- A **read/write head** positioned at one cell on the tape.
- A **transition function** based on the current state and the symbol being read: write a symbol, change state, and move the read/write head as specified.

```mermaid
flowchart TD
    T["Tape: … | 0 | 1 | 1 | □ | □ | …"] --> H["Read/write head at one cell"]
    H --> Q["Finite state"]
    Q --> R["Look up transition rule:\nwrite, change state, move"]
    R --> T
```

In standard definitions, each computational step is a very simple operation. Yet because of its ability to store information on the idealized tape, the machine can simulate computations far more complex than a DFA.

A Turing machine is **not a hardware manufacturing blueprint** in the sense that a real machine needs an infinite tape. An unbounded tape is a mathematical assumption for studying computability **without tying it to a fixed RAM capacity**. A real device always has finite memory, time, energy, and precision.

### 5.1. Universal Turing Machine

A **universal Turing machine** can take the **description of another Turing machine** along with input data, and then simulate the computational steps of that machine.

This idea clarifies the difference between:

- **Program:** the description of the rules to be executed.
- **Data:** the input that the program processes.
- **General-purpose execution machine:** a single mechanism that can read a program description to solve many problems.

This is the conceptual foundation for using one general-purpose device to run many programs, even though real implementations of CPUs, compilers, and operating systems are much more complex.

### 5.2. Computability and the Church–Turing Thesis

Several formal models such as **Turing machines**, **lambda calculus**, and certain recursive function systems have been proven to compute the same class of computable functions under proper interpretation. The **Church–Turing thesis** states, informally, that whatever is considered *computable by an effective procedure/algorithm* can be computed by a Turing machine.

This thesis is **not a theorem derived solely from a single mathematical definition of "algorithm" in the real world**; it connects an intuitive concept with a formal model. By contrast, results stating that **specific formal models can simulate one another** are provable mathematical theorems.

Two models having **equivalent computational power** does not mean they always use the **same number of steps**, the same memory, or have the same performance on specific hardware.

## 6. The RAM Model: Closer to Algorithm Analysis in Programs

In everyday programming, we work with **variables, arrays, indices, arithmetic operations, and memory accesses**. The **RAM model** (*Random Access Machine*) abstracts this workflow using addressable memory cells and a set of basic operations.

In a simple RAM variant, we commonly **adopt the convention** that each basic operation—such as reading a memory cell, assigning, comparing, and adding two appropriately sized values—costs one unit. This lets us analyze algorithms without counting real CPU cycles for every instruction.

Example:

```python
def tong_day(so: list[int]) -> int:
    tong = 0
    for gia_tri in so:
        tong += gia_tri
    return tong
```

With `n` elements, the loop performs `n` additions, so it is evaluated as **`O(n)` time** in an appropriate cost model; auxiliary memory is `O(1)` if we exclude the memory holding the input list and treat the accumulator variable as a single word-sized memory cell.

### 6.1. Limits of the Unit-Cost Assumption

A **unit-cost** RAM model that allows each cell to hold arbitrarily large integers while still counting multiplication/addition as `O(1)` can give **overly optimistic estimates**. On a real machine, sufficiently large integers require multiple machine words to store; operations also take time depending on the number of bits.

Therefore, when using `O(1)` for RAM operations, one must state the **word-size bound** and the class of operations counted as basic. In modern algorithm analysis, a familiar choice is the **word-RAM**, where one machine word has enough bits to address the memory region under consideration (often expressed as `w = Θ(log n)` for input scale `n` in an appropriate context). For integers exceeding the word size, **bit-complexity analysis** or a more suitable cost model must be used.

### 6.2. One Algorithm, Many Implementations

To sum a sequence of numbers, we can:

- Use a sequential loop on a CPU.
- Use tree-based additions to add multiple elements in parallel when appropriate.
- Send the data to a GPU and perform a **reduction**.
- Partition the data across multiple machines and aggregate the results.

The goal "compute the sum" may stay the same, but **operation order, work partitioning, data movement cost, and error handling** will differ. Especially with **floating-point numbers**, changing the addition order can cause **different results due to rounding**; therefore, to claim "the same result," one must specify a contract for precision and comparison.

## 7. Other Models and How to Choose the Right Model

| Model | Characteristic memory and operations | Suitable for studying | Limits / caveats |
| --- | --- | --- | --- |
| **Finite-state machine (DFA)** | Finite number of states, read symbols and transition | Regular string rules, simple protocols, control state machines | Cannot remember unbounded nesting depth |
| **Pushdown automaton (PDA)** | Finite states plus a stack | Nested structures, context-free grammars | Cannot solve every problem computable by a Turing machine |
| **Turing machine** | Control unit, read/write head, idealized tape | Computability/uncomputability, algorithmic limits | Idealized model; step counts can differ from other models |
| **RAM / word-RAM** | Registers, directly addressable cells, basic operations | Array algorithms, data structures, practical complexity | Requires clear assumptions about operation costs and word size |
| **Lambda calculus** | Variables, function abstraction, and function application | Nature of functions and expression evaluation, foundations of functional programming | Does not directly model full CPU execution costs |
| **Boolean circuits** | Logic gates wired into circuits; size and depth | Digital hardware, parallel computation, circuit complexity | Cost tied to gate count, depth, and circuit family |
| **Distributed computing models** | Multiple nodes, messages, and coordination rules | Consensus, fault tolerance, consistency, network communication | Must state assumptions on timing, node failures, and network reliability |

**There is no single "best" model for every question.** To examine a short string validator, a DFA is usually simple and sufficient. To analyze nested syntax parsers, a PDA provides an intuitive structure. To ask "can every program be decided to halt or not?", a Turing machine or an equivalently powerful model is appropriate. To evaluate array algorithms, word-RAM is usually closest to the operation counts programmers care about.

### 7.1. Choosing the Appropriate Abstraction Level

If a model is too weak, we cannot fully represent the problem. If a model includes too many details, we easily get distracted by issues that do not affect the core requirement.

For instance, checking whether a bit string has an even number of `1` bits can use a single state variable; using a large data structure or simulating an entire Turing tape is unnecessary to explain **the idea**. But if the requirement changes to "return **the exact total number of 1 bits** for strings of arbitrary length," the state must be allowed to store an amount of information that grows with the input.

## 8. Computability Differs from Correctness and Speed

Three questions are often confused:

| Question | Meaning | Typical way to check |
| --- | --- | --- |
| **Is it computable?** | Does an algorithm exist that terminates and answers correctly on all inputs in scope? | Computability theory, constructing an algorithm or proving impossibility |
| **Is this algorithm correct?** | For all valid inputs, does the algorithm fulfill the specification? | Invariants, proofs, testing, and counterexamples |
| **Is it efficient enough?** | Do time, memory, communication, and cost fit the scale? | Complexity analysis, benchmarking, and resource limits |

A problem can be **theoretically computable** yet infeasible under practical limits. An algorithm that enumerates every subset of `n` elements may need to inspect `2^n` cases; at `n=60`, the number of subsets is about `1.15×10^18`, far too large for brute-force search in many practical settings.

Conversely, a program that runs fast on a few test inputs can still be **wrong** or never terminate on other inputs. Finite testing helps detect bugs, but it does not by itself prove correctness for **all** infinitely many inputs.

### 8.1. The Halting Problem

Suppose we want to write a general program `HALT(P, x)` that always terminates and accurately predicts whether **any program** `P` halts when given input `x`.

For a sufficiently powerful model like Turing machines, **no** general algorithm exists that solves every case correctly. Idea of the proof by contradiction:

1. Suppose there is a predictor `HALT(P, x)` that always answers correctly.
2. Construct a program `D(P)`: if `HALT(P, P)` says `P` will halt, then `D` loops forever; if it says `P` does not halt, then `D` terminates.
3. Consider `D(D)`: if the predictor says it halts, `D` does not halt; if it says it does not halt, `D` halts.
4. Both cases contradict the assumption that the predictor is always right.

The conclusion is that **there cannot be an exact halting decider for all programs and inputs** in that model. This **does not mean** we can never prove a specific program halts, or cannot detect certain infinite loops. It only states the limit of a **universal decision procedure**.

### 8.2. Computability, Feasibility, and Physical Machines

An idealized Turing machine can use arbitrarily many tape cells if a computation requires them, without a pre-imposed physical limit. A real machine has finite RAM, finite CPU, finite energy, and finite execution time.

Therefore:

- "An algorithm exists" **does not guarantee** current machines have enough resources to run it.
- "Unsolvable on a specific machine configuration" **does not prove** a problem is uncomputable.
- "Two languages/systems can both express general computation" **does not guarantee** the same performance or I/O behavior.
- To predict real cost, one must add data parameters, implementation details, resource limits, and the operating environment.

## 9. Why Separate Computation from the Execution Device?

### 9.1. Describing and Proving Algorithms Independently of Chip Vendors

We can prove the parity-checking algorithm correct using a **state invariant**, without knowing how many cores the CPU has or which operating system the machine runs. When the algorithm is implemented on a new platform, the proof of **the idea** remains useful, although the new implementation still needs to be checked to ensure it faithfully adheres to the model and contract.

### 9.2. Reusing the Same Logic Across Environments

A business rule like "an order receives a discount if it meets a threshold" may appear on the web, on mobile, and in a background service. If inputs, conditions, and outputs are defined independently of the interface, the engineering team can reuse the logic or test implementations against the same suite of examples.

This **does not require every platform to share the same source code**; the essence is that they implement the same **verifiable specification**.

### 9.3. Understanding Complexity Before Optimizing Hardware

If an algorithm requires `O(2^n)` cases, speeding up the CPU by a constant factor may help within a small range but does not eliminate exponential growth as `n` increases. Conversely, changing the algorithm to reduce the time growth rate can yield gains far larger than replacing hardware.

**Big-O** describes the growth trend of cost with input size in a **stated cost model**, not a promise of "how many seconds it runs" on a particular machine. An `O(n)` implementation can be slower than an `O(n log n)` implementation for small sizes due to constants, memory access patterns, or machine optimizations.

### 9.4. Isolating Faults Across Layers

If the result is wrong, we can ask questions in order:

1. **Specification:** do the inputs/outputs match business requirements?
2. **Algorithm:** are the conditions applied properly and are all edge cases covered?
3. **Implementation:** does the code accurately translate the algorithm into operations on real data types?
4. **Environment:** are there file read errors, network drops, stale writes, integer overflows, or concurrency races?

Layering helps localize root causes. A network error is not necessarily an algorithm bug, and a wrong algorithm cannot be fixed by adding RAM.

## 10. What Does a Real Device Change?

Separating the algorithm from the device is a way to **manage complexity**, not a claim that the device has no effect. When bringing a model into reality, we must check the assumptions used:

| Real-world issue | What a simple model often assumes | What must be added in deployment |
| --- | --- | --- |
| **Integers** | Exact integer arithmetic | Bit-width limits, overflow, big-integer cost |
| **Floating point** | Mathematical real arithmetic | Rounding, NaN, infinity, operation ordering |
| **Memory** | Accessing values per model rules | Cache, paging, disk access, RAM limits |
| **Concurrency** | A single sequence of steps | Scheduling, synchronization, data races |
| **Network** | Messages can be sent/received per stated rules | Latency, packet loss, retries, ordering, timeouts |
| **Database** | Idealized state reads/writes | Transactions, consistency, locks, query isolation |
| **Operating system** | Program has access to resources | Permissions, processes, I/O errors, resource quotas |

### 10.1. Overflow Example

Mathematically adding two integers gives:

$$
2147483647+1=2147483648.
$$

However, in a **32-bit signed integer** type—typically having range `−2^31` to `2^31−1`—the result above **cannot be represented**. Overflow behavior depends on the language, data type, and execution rules: some environments raise an error, some wrap around modulo `2^32`, and some treat signed overflow as undefined behavior.

For example, Python `int` supports integers of arbitrary magnitude within memory limits, whereas fixed-width integer types in other languages and systems have their own rules. Thus, for physical results to match mathematical specifications, **choosing data types and handling bounds** is part of a correct implementation.

### 10.2. Example of a Program Depending on the OS and Network

Consider a course enrollment eligibility service:

```mermaid
flowchart LR
    A["HTTP Request"] --> B["Decode and validate input"]
    B --> C["Read student/class state from DB"]
    C --> D["Apply business rules"]
    D --> E["Write enrollment using an appropriate transaction"]
    E --> F["HTTP Response"]
```

The logic "if seats remain and prerequisites are met, allow enrollment" can be described using Boolean operations and an eligibility algorithm. However, **two users enrolling for the last seat simultaneously** can break the rule if the system only reads the seat count and then writes independently without proper synchronization or transactions.

Here we need a **model of computation with state and concurrency**, not just a pure input-to-output function. The idealized model helps determine what must hold true; the operating system, database, and protocols provide the mechanisms to realize it in a world with failures and contention.

### 10.3. Do Not Confuse Theoretical Time with Measured Time

Theoretical cost counts operations under model rules; real time can be heavily influenced by:

- Whether data is already in cache or must be read from disk.
- Whether the CPU can utilize vectorization or multiple cores.
- Whether the program must wait on network or I/O devices.
- What optimizations the compiler/interpreter performs.
- Whether other workloads are competing for resources.

Thus, complexity analysis and **benchmarking** complement each other. Measuring on one machine does not replace an algorithm proof; a Big-O proof also does not tell you actual latency on the target device.

## 11. Modeling Mindset When Solving a New Problem

A practical workflow consists of five steps:

### Step 1 — Specify Inputs, Outputs, and Correctness Criteria

Example: given bit string `w`, return `true` when the count of `1`s is even. Specify that the empty string is valid and characters outside `{0,1}` must be rejected.

### Step 2 — Choose the Level of State to Retain

No need to store the entire count; only `E/O` is needed. For multi-type nested brackets, unclosed opening brackets must be remembered with a stack. For general programs, more read/write memory may be needed.

### Step 3 — Define Transition Rules and Halting Conditions

For example, `δ(E,0)=E`, `δ(E,1)=O`, `δ(O,0)=O`, `δ(O,1)=E`. Read until the end of the string, and accept if the final state is `E`.

### Step 4 — Prove or Verify Correctness

State the invariant: after each prefix, the state accurately reflects the parity of the `1` symbols read so far. Also test empty input, single character, long strings, and invalid data.

### Step 5 — Implement and Check Device Boundaries

Choose how data is read (string, file, network packet), character handling, resource bounds, and return values. Measure time and memory on the target environment if performance requirements exist. If implementing in parallel or on specialized hardware, re-check assumptions about ordering and precision.

### Short Model Specification Template

```text
Problem name:            Even number of 1 symbols check
Input domain:            Finite strings over {0,1}
Output domain:           Boolean
State to maintain:       E, O
Initial state:           E
Transition rule:         Read 0 -> stay; read 1 -> toggle
Halting condition:       End of string reached
Accepting condition:     State E
Assumptions:             Input is / has been validated to match the alphabet
Model complexity:        O(n) time, O(1) auxiliary space
Verification target:     Correct result on all valid strings
```

This template is clear enough for another person to implement in Python, JavaScript, or an embedded state machine, and then verify results against the same specification.

## 12. Common Misconceptions

| Misconception | Why it is inaccurate | Correct understanding |
| --- | --- | --- |
| "A model of computation is the name of a CPU type" | A CPU is a physical device; a model is an abstract system of rules | One model can be implemented on many devices |
| "An algorithm and a program are the same thing" | An algorithm is a computational method; a program is an implementation in a specific language and environment | The same algorithm can have many implementations |
| "A finite-state machine can handle any string" | A finite-state machine has a bounded number of states | It cannot recognize all structures with unbounded nesting depth |
| "A Turing machine must have a real infinite tape" | An unbounded tape is a mathematical idealization | Physical machines have finite resources |
| "Two models with the same computability run equally fast" | Representations and step costs differ | Distinguish computability from complexity and performance |
| "O(1) means it runs instantaneously" | O(1) only describes asymptotic growth with parameters in the model | Constants, memory, and device costs still exist |
| "Upgrading the CPU fixes every slow algorithm" | Speeding up by a constant factor does not change the growth rate | Re-examine the algorithm and input scale |
| "Passing a few examples proves correctness" | Edge cases or untested inputs may remain | Use invariants, proofs, and appropriate testing |
| "If logic is correct, a concurrent system is always correct" | State and read/write timing can interleave | Concurrency models and transactions are needed |
| "Every program can be checked in advance to see if it halts" | The general halting problem is undecidable in sufficiently powerful models | Only specific classes of cases can be decided |

## 13. Practice Exercises and Hints

### Exercise 1 — Designing a Finite-State Machine

Design a DFA over the alphabet `{0,1}` that accepts strings with an **odd number of 1 bits**. Clearly specify the states, transitions, start state, and accepting states.

**Hint:** reuse the exact two states `E/O` from Section 3; keep the transition rules unchanged, but change the accepting state set to `{O}`. The empty string must be rejected.

### Exercise 2 — Changing the Problem and Required Memory

A checker must return **the exact number of 1 bits** instead of just even/odd for strings of unbounded length. Are the two states `E/O` still sufficient? State the states or data structure needed as a replacement.

**Hint:** a counter must be stored that can grow with the number of bits seen, meaning the number of distinct states to distinguish is no longer bounded by a constant. With a maximum string length bound `n`, `n+1` separate counting states can be used, but such a fixed finite-state machine cannot handle arbitrary unbounded lengths.

### Exercise 3 — Choosing a Model

Choose the most appropriate model among **DFA, PDA, Turing, RAM** and explain why:

1. Determining whether a binary string has an even number of `1` bits.
2. Checking multiple types of nested brackets with unbounded depth.
3. Analyzing an array search algorithm by number of memory cell accesses.
4. Studying whether a general algorithm can decide the halting of all programs.

**Suggested answer:** respectively **DFA, PDA, RAM, Turing**. This is a choice of **convenient level of expression**, not a claim that stronger models strictly cannot simulate simpler problems.

### Exercise 4 — Complexity Analysis

An algorithm iterates over every subset of an `n`-element set. How many subsets are there? For `n=10` and `n=20`, by what factor does the number of cases differ?

**Answer:** `2^n`. For `n=10` there are `1024`; for `n=20` there are `1,048,576`, which is **1024 times** larger. A CPU twice as fast only scales time by a constant factor; it does not reduce the number of cases.

### Exercise 5 — Distinguishing Algorithm Errors from Implementation Errors

A formula using mathematical integers returns `2147483648`, but a program using 32-bit signed integers gets a wrong result or raises an error. Is the mathematical algorithm wrong? Which part should be checked?

**Hint:** the formula `2147483647+1` is correct over the integers. The issue lies in the **representation bounds and overflow rules** of the concrete data type; a sufficiently wide type or out-of-range handling is needed.

### Exercise 6 — Systems Thinking

A ticket booking service executes: "Read available seats; if positive, subtract one seat and return success." Two concurrent requests both see one seat remaining and both return success. Explain why a sequential computation model is insufficient and what element must be added.

**Hint:** **shared state and operation interleaving** between requests must be modeled. An atomic update mechanism, an appropriate transaction, or concurrency control prevents selling the same seat twice.

### Exercise 7 — Proving Loop Correctness

For the function `so_bit_mot_chan`, write out the three parts of the invariant proof: **initialization**, **maintenance**, and **termination**. Then explain why the input `"10x"` is treated as a contract error rather than "rejected for being odd."

**Hint:** the invariant applies to valid prefixes over `{0,1}`. The character `x` is not in the DFA's alphabet; the validation function should reject it to distinguish "outside the input domain" from "valid string not in the language."

## 14. Checklist When Applying Models of Computation

1. **Problem statement:** are inputs, outputs, accepting conditions, and input errors clearly defined?
2. **Abstraction level:** does the model store enough state to determine the result without carrying unnecessary detail?
3. **Rules:** are transitions, allowed operations, and halting conditions accurately described?
4. **Correctness:** is there an invariant, proof argument, or appropriate counterexample test case?
5. **Model limits:** does the problem require memory, a stack, states, or processing power that the current model lacks?
6. **Complexity:** under which cost assumptions are operations and resources being counted, and what is the input size?
7. **Implementation:** do data types, numeric precision, execution order, and I/O boundaries preserve the specification?
8. **Environment:** if concurrency, networking, or databases are involved, have faults and consistency been considered?
9. **Verification:** have results on real hardware been checked against the abstract specification?

**Remember:** a model of computation answers **under which rules computation can be represented and carried out**; an algorithm tells **how to solve** a problem within that model; and a program and hardware are **how it is implemented**. Separating these layers enables studying correctness, computability, and complexity independently of any single device, and then re-checking assumptions when deploying the solution onto real operating systems, networks, databases, and hardware.
