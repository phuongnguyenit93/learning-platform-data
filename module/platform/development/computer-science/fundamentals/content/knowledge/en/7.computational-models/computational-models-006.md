# Algorithms, Programs, and Computing Devices Are Not the Same Concept

> **Chapter:** Models of Computation  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to programs running on operating systems, networks, databases, and real-world problems.

When using a phone for navigation, people often say "the device computes the route." Yet at least three different questions are involved here: **which method is used to find the route?**, **which software implements that method?**, and **which device executes the software?**. Answering each question requires a distinct concept.

An **algorithm** describes how to solve a problem through rule-governed steps; a **program** expresses instructions executable in a specific software environment; and a **computing device** is the physical system carrying out those information transformations according to its mechanisms. The three are closely related yet **not identical**. Distinguishing them helps learners grasp the true nature of algorithms, understand why the same source code can behave differently on different machines, and pinpoint causes when a system produces wrong outputs or runs slowly.

After this lesson, you can:

1. Distinguish **problem, specification, algorithm, program, execution, computing device**, and **model of computation**.
2. Use a concrete problem to separate algorithmic steps from source code, programming languages, and CPUs.
3. Explain the relationships "one problem – many algorithms," "one algorithm – many implementations," and "one program – many runs/environments."
4. Analyze three layers: **correctness of the method**, **correctness of implementation**, and **real operational conditions**.
5. Distinguish abstract step counts, execution time, memory, energy, and I/O costs.
6. Connect these ideas to operating systems, networks, databases, virtual machines, interpreters, and types of computing devices.

## 1. Starting from the Problem, Before Any Algorithm

Consider the requirement: "Find the **greatest common divisor** of two non-negative integers \(a,b\), not both zero."

That is a **problem**. To make it precise, we write a **specification**:

| Component | Requirement |
|---|---|
| Input | Two non-negative integers \(a,b\) |
| Precondition | \(a\ge0,\ b\ge0,\ a+b>0\) |
| Output | Positive integer \(d=\gcd(a,b)\) |
| Correctness | \(d\) divides both \(a\) and \(b\); every positive common divisor of \(a,b\) is at most \(d\) |
| Edge cases | \(\gcd(a,0)=a\) when \(a>0\), and \(\gcd(0,b)=b\) when \(b>0\) |
| Out of domain | Pair \((0,0)\) and negative integers are outside the scope of this specification |

A specification tells **what needs to be computed and what counts as right**. It does not dictate how to compute it. We could list all divisors of each number and find the largest common one, or use the faster, cleaner **Euclidean algorithm**. Both can satisfy the same specification.

This shows **a problem is not an algorithm**. Similarly, "sort a sequence of numbers in ascending order" is a problem; insertion sort, merge sort, and quicksort are different solution methods, each with its own requirements and costs.

## 2. Distinguishing Six Commonly Confused Concepts

| Concept | Main question | GCD example |
|---|---|---|
| **Problem** | What outcome do we want? | Find the GCD of \(a,b\) |
| **Specification** | What are valid inputs and correct outputs? | \(\gcd(a,b)\) per the conditions in Section 1 |
| **Algorithm** | Which abstract steps turn input into output? | Repeated remainder division per Euclid |
| **Program** | How are those steps expressed for a software environment to execute? | A Python function using `while` and `%` |
| **Execution** | With which concrete input/state did the instructions actually run? | Calling the function with `a=48, b=18` |
| **Computing device** | Which physical system performs the work? | Laptop, smartphone, microcontroller |

One more important concept:

A **model of computation** is a set of abstract assumptions and rules regarding **state**, **allowed operations**, **how state changes**, and sometimes **the cost of each operation**. Turing machines, register machines (RAM model), finite automata, and Boolean circuits are examples, each suited to different questions.

For example, with Euclid's algorithm:

- The algorithm says "replace pair \((a,b)\) with \((b,a\bmod b)\) until \(b=0\)."
- The Python program decides how to write the loop, check types, and return the result.
- The interpreter/runtime, OS, and hardware coordinate so operations actually happen.
- A cost model might count one modulo operation as **one step**, or measure cost by the bit length of the integers.

Changing the **cost model** can alter the time analysis; it does not mean the mathematical algorithm changed.

## 3. An Algorithm Is a Method, Not Yet a Source File

In an introductory sense, an algorithm is a **procedure with well-defined steps** taking data in an input domain and producing an output per specification. For algorithms solving a problem across all valid inputs, we also require **termination after finitely many steps**.

Properties to consider:

1. **Inputs, outputs:** what kind of information does each step process and return?
2. **Determinacy of rules:** from the current state, it is clear what valid next step applies.
3. **Finiteness of description:** rules must be described concisely and clearly enough to apply.
4. **Correctness:** outputs satisfy the specification across all valid inputs.
5. **Termination:** the procedure finishes, if the problem and specification require a final result.
6. **Cost:** how many operations, memory, or resources the procedure may consume.

**Note on termination:** a *program* may intentionally run forever, such as a server handling continuous requests. One must not conclude "a non-terminating program is not a program"; termination should be evaluated for **tasks specified to finish**, or per individual request.

An algorithm can be expressed in precise natural language, **pseudocode**, flowcharts, equations, or a formal language. Algorithms are not inherently tied to Python, Java, C++, or a specific CPU family.

### 3.1. Pseudocode of Euclid's Algorithm

~~~text
EUCLID(a, b)
  Condition: a >= 0, b >= 0, a + b > 0
  While b != 0:
      r <- a mod b
      a <- b
      b <- r
  Return a
~~~

This is an **algorithm description**, not yet a complete program in a specific language. It intentionally omits details like exception syntax, variable allocation, runtime integer types, and output printing.

### 3.2. Tracing on an Input

Find \(\gcd(48,18)\). Each iteration computes \(r=a\bmod b\), then updates \((a,b)\leftarrow(b,r)\):

| State before step | \(a\) | \(b\) | \(r=a\bmod b\) | State after step |
|---|---:|---:|---:|---|
| 1 | 48 | 18 | 12 | (18, 12) |
| 2 | 18 | 12 | 6 | (12, 6) |
| 3 | 12 | 6 | 0 | (6, 0) |

When \(b=0\), the result is **6**. Without running any code, we can verify by hand that 6 divides both 48 and 18, and no larger positive common divisor exists.

### 3.3. Why Is the Algorithm Correct?

For \(b>0\), Euclidean division gives:

\[
a=qb+r,\qquad 0\le r<b.
\]

A number \(d\) divides both \(a,b\) if and only if it divides both \(b\) and \(r=a-qb\). Therefore:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

This is the **crucial invariant**: replacing \((a,b)\) with \((b,a\bmod b)\) **does not change the GCD**.

Whenever \(b>0\), the new remainder \(r\) satisfies \(0\le r<b\). Because \(b\) is a non-negative integer strictly decreasing across successive remainder steps, it cannot decrease forever while staying positive. Eventually \(b=0\); at that point \(\gcd(a,0)=a\) with \(a>0\). The algorithm both **preserves correctness** and **has a reason to halt**.

This is an argument about the **abstract algorithm**; it does not yet state whether a concrete program has type bugs, overflow, bad data, or system failures.

## 4. A Program Is an Implementation of Rules So They Can Run

A program expresses instructions, data, and conventions using a **language/execution environment**. A program may implement one or more algorithms, while also containing:

- Input validation and conversion.
- User interface, file I/O, network service calls.
- Error handling, logging, configuration, and resource management.
- Packaging as a library, application, service, or embedded firmware.

These parts are essential in a product, yet not every step in them belongs to the **core algorithm** being analyzed.

### 4.1. A Python Implementation of Euclid's Algorithm

~~~python
def gcd_euclid(a: int, b: int) -> int:
    """GCD of two non-negative integers, not both zero."""
    if type(a) is not int or type(b) is not int:
        raise TypeError("a and b must be integers")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("expected nonnegative a, b, not both zero")

    while b != 0:
        a, b = b, a % b
    return a


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(18, 48) == 6
assert gcd_euclid(7, 0) == 7
assert gcd_euclid(0, 7) == 7
~~~

In Python, `a, b = b, a % b` evaluates the right-hand side expressions before assigning both variables; thus the remainder uses the `a,b` **from the current iteration**. Replacing this with two separate assignments in the wrong order can break the implementation of Euclid's algorithm.

Input checks and exception types in this example are **design decisions of this Python function**. The specification in Section 1 only defines the **valid domain**; when building a real API, a clear error contract consistent with callers is needed.

### 4.2. Same Algorithm, Different Implementation Form

~~~python
def gcd_euclid_recursive(a: int, b: int) -> int:
    """Accepts only non-negative integers a, b, not both zero."""
    if b == 0:
        return a
    return gcd_euclid_recursive(b, a % b)
~~~

Both snippets apply **the same Euclidean rule**. The difference is control flow:

- The **iterative** version uses `while` and updates variables.
- The **recursive** version calls itself and relies on the call stack.

On the same valid inputs, they aim to compute the same GCD, yet memory usage and handling of call-depth limits differ. The recursive version intentionally **does not repeat** the input validation layer; callers must satisfy the preconditions stated in the docstring.

**Two different programs are not necessarily two different algorithms.** By contrast, replacing Euclid with trial division over every divisor changes the **solution method**.

### 4.3. Program, Source File, and Process

We should also distinguish:

| Term | Role |
|---|---|
| **Source code** | Text and program structure written by developers |
| **Machine code / bytecode** | Representation suited for a CPU or a specific virtual machine/runtime |
| **Program** | Organized instructions and data built to perform tasks |
| **Process** | A running instance managed by the OS, with state and resources |
| **Thread** | Execution flow inside a process, potentially sharing process memory |

One program file can be run **multiple times** to create **multiple distinct processes**; those processes may receive different inputs, memory states, and environmental conditions. **A static program is not synonymous with a specific execution run.**

## 5. A Computing Device Is a Physical System Transforming Information

A **computing device** is a physical system capable of executing operations and changing states per its design. In a general-purpose computer, common components include:

| Component | Typical role |
|---|---|
| **CPU** | Executes machine instructions, computes, and controls flow |
| **RAM** | Stores data and program state needing fast access during execution |
| **Persistent storage** | Holds data, files, and programs long-term within device capacity |
| **I/O devices** | Receive inputs and emit outputs: keyboard, screen, sensors, network adapters... |
| **Buses, controllers, caches** | Support transfer, buffering, and coordination of information access |

A smartphone, server, and microcontroller are all computing devices, yet differ in instruction sets, memory capacity, power, peripherals, and OS/runtime. GPUs, FPGAs, and dedicated digital circuits also compute, even though **how they are programmed** and their flexibility differ from general-purpose CPUs.

A computing device **does not have to run stored programs like a laptop**. Fixed combinational logic circuits can compute outputs from input signals; a dedicated appliance can implement a function directly in hardware. Conversely, a single CPU can run many different programs on demand.

### 5.1. From Source Code to Physical State Transitions

A common conceptual flow for an application is:

~~~text
PROBLEM + SPECIFICATION
        │
        ▼
     ALGORITHM
        │   choose data structures, describe processing steps
        ▼
  PROGRAM / SOURCE CODE
        │   compile, interpret, JIT... depending on environment
        ▼
  EXECUTABLE INSTRUCTIONS
        │   runtime, OS, libraries, device
        ▼
  REAL MACHINE STATE
        │   registers, memory, I/O, time
        ▼
       OUTPUT
        │
        └── compare against SPECIFICATION
~~~

The diagram depicts **conceptual layers**, not a mandatory path with exact identical steps for every system. Some programs are ahead-of-time compiled, some interpreted, some run in virtual machines, some run on embedded systems without a general OS, and some specialized hardware executes parts of an algorithm directly.

### 5.2. One Line of Source Code Is Not One CPU Instruction

For example, `a % b` looks like a single operation in source code. At runtime, the environment may have to check data types, select an integer representation handler, execute multiple machine instructions, and check for exceptional cases.

Conversely, a single machine instruction might perform multiple bit-level operations. Hence **counting lines of source code is not a reliable way to infer CPU time or instruction count**.

At Euclid's algorithm abstraction level, we can count "one remainder division" as one step. At execution level, that operation's cost also depends on operand magnitude, instruction set, runtime, memory, and device conditions.

## 6. How Does a Model of Computation Differ from a Real Device?

A model of computation lets us **state explicit assumptions** to reason about what a procedure can do and how much it costs.

### 6.1. Representative Models

| Model | General traits | Suitable when studying |
|---|---|---|
| **Finite automaton** | Finite states; reads symbols and transitions | String recognizers, simple protocols, state machines |
| **Turing machine** | Finite control and idealized tape extendable without bound | Computability, decision problems, limits of what is computable |
| **RAM / abstract register machine** | Accesses addressed memory cells and performs model-defined basic operations | Algorithm and data structure analysis |
| **Boolean circuits** | Logic gates wired into bit-transforming circuits | Digital hardware, logic operations, circuit depth |

Models **differ by more than just names**; they differ in state structure, operations, and idealized resources. For example, a theoretical Turing machine has potential memory not capped by a fixed physical RAM size. Real devices always face physical limits on memory, time, and energy.

### 6.2. Two Different Questions: "Is It Computable?" vs. "How Much Does It Cost?"

**Computability** asks whether a procedure exists that computes the output under given rules in a model of computation. **Computational complexity** asks how many resources the procedure requires as input size grows.

Examples:

- The GCD problem for two non-negative integers in the stated domain is **computable** via Euclid.
- An algorithm can compute correctly yet be **very slow** on large inputs.
- There exist general questions about program behavior for which **no algorithm solves every program and every input**, notably the **halting problem** in the Turing machine model.

The existence of computability limits does not mean a specific machine is "broken." It is a theoretical limit for **a class of problems and a model**.

### 6.3. Unit-Cost vs. Bit-Cost Assumptions

In a simple analysis model, addition, comparison, or remainder may be treated as **one basic operation**. This is useful when values stay within fixed-width integer types and operations take constant time.

However, arbitrarily large integers can contain millions of bits. Adding or taking remainders on such numbers does not necessarily take the same time as 8-bit numbers. Under rigorous analysis, one may need to account for **operand bit length** and the arithmetic algorithm executing the operation.

Thus, for \(a,b>0\), we can state a bound of \(O(1+\log\min(a,b))\) for the **number of remainder steps** in Euclid; this expression remains well-defined when the smaller integer equals 1. That is a bound on **loop iterations**, not a runtime formula factoring in big-integer division cost. The case where one input is 0 must be handled separately; never write \(\log 0\).

## 7. One Problem Can Have Many Algorithms

Consider the problem of sorting \(n\) elements in ascending order.

| Algorithm | Core idea | Commonly stated time complexity |
|---|---|---|
| **Insertion sort** | Repeatedly insert each element into the sorted prefix | Worst-case \(\Theta(n^2)\); near-linear on suitably ordered data |
| **Merge sort** | Split in half, sort each half, and merge | \(\Theta(n\log n)\) with standard implementation |
| **Quicksort** | Choose pivot, partition, and recurse | Expected often \(O(n\log n)\) under suitable assumptions; worst-case \(\Theta(n^2)\) |

All three produce **the same sorted sequence** yet organize comparisons and element moves differently. They are **three distinct algorithms**, even when written in the same language and run on the same CPU.

A real sorting program may switch among **multiple sub-algorithms** depending on size, data shape, or memory availability. Hence there is no mandatory one-to-one mapping between "program" and "algorithm."

### 7.1. Same Algorithm, Many Programs

Binary search can be implemented in Python, Java, C++, or a specialized digital circuit. Even the following choices create different implementations:

- Iterative loop vs. recursion.
- Contiguous array vs. another data access interface.
- Indexing with 32-bit integers, 64-bit integers, or big integers.
- Returning the first matching index, any matching index, or an insertion index, **if the specification differs**.

The final point is crucial: changing the **output contract** can change the problem or requirements; do not claim two programs "implement the same algorithm" merely because both are named `binary_search`.

### 7.2. Same Program, Many Devices

A program can run on a laptop or server if the runtime, OS, architecture, and libraries are compatible. Across two environments:

- Logical results on valid inputs are expected to match.
- Runtime, energy consumption, and memory footprint may differ.
- Behavior depending on configuration, floating point, library versions, resources, or I/O devices can differ unless pinned down by contract.

Do not equate "runs in two places" with "identical performance, reliability, and every observable behavior."

## 8. Distinguishing Correctness Across Three Layers

When an output is wrong, identify **which layer failed** instead of broadly blaming "a broken algorithm."

| Layer | Check question | Example bug |
|---|---|---|
| **Specification / algorithm** | Does the method solve the stated problem for all valid inputs? | Using binary search on an unsorted sequence while ignoring preconditions |
| **Implementation / program** | Does code faithfully realize the method and handle types properly? | Assigning variables in wrong order in Euclid |
| **Execution / environment** | Does the system have enough resources, valid data, and stable operation? | Out of memory, lost DB connection, network drop |

In addition, **the specification itself may be wrong or incomplete**: the program faithfully meets an old requirement yet fails actual user needs. That is a requirements-definition issue, which cannot be fixed merely by speeding up the algorithm.

### 8.1. Example of an Implementation Bug in Euclid's Algorithm

~~~python
def wrong_gcd(a, b):
    while b != 0:
        a = b
        b = a % b    # Bug: a was already overwritten with b.
    return a
~~~

For `a=48, b=18`, after `a=b`, `a` is already 18, so `a % b` equals **0** and the function returns 18. **Euclid's rule is right**, yet **this program is wrong** because it breaks the requirement to compute the remainder from the old \((a,b)\) pair.

A correct version preserves an intermediate variable:

~~~python
def gcd_with_temp(a, b):
    while b != 0:
        remainder = a % b
        a = b
        b = remainder
    return a
~~~

This example shows why testing a program on concrete inputs and proving algorithm invariants **complement each other**: one catches implementation mistakes, while the other tells which rules must be preserved.

### 8.2. Testing Does Not Replace Proof; Proof Does Not Replace Testing

- **Algorithm proof** establishes that abstract rules hold across the defined domain, provided the proof is valid.
- **Program testing** uncovers implementation bugs, input-handling mistakes, and real interactions; a few test cases do not guarantee correctness for all inputs.
- **System evaluation** examines latency, load, resources, network faults, recovery, and consistency under operating conditions.

An algorithm proven correct can still be implemented wrongly. Conversely, a program passing 10 examples does not prove the solution method is right for all inputs.

## 9. What Does Running a Program Involve?

To understand a single call `gcd_euclid(48, 18)`, we must distinguish the layers:

1. **Source code:** the Python function stating rules and input contract.
2. **Execution environment:** the Python runtime evaluating statements, managing objects, and executing operations.
3. **Operating system:** typically creates/manages the process, grants resource access, and schedules CPU, memory, and I/O.
4. **Hardware:** CPU, RAM, and other components performing required physical operations.
5. **Observed output:** the value 6 returned to the caller; it may then be stored, displayed, or transmitted.

This is the usual picture for a Python application on a general-purpose machine. On a small embedded device, a program might run bare-metal on hardware without a mainstream OS; in a cloud service, it may run inside a virtual machine or container adding extra resource-management layers.

### 9.1. Compilation, Interpretation, Virtual Machines

| Mechanism | General meaning |
|---|---|
| **Ahead-of-time compilation** | Translates source code into a target-executable representation before running |
| **Interpretation** | Runtime reads and evaluates instructions during execution |
| **Bytecode + virtual machine** | Translates program to an intermediate instruction set executed by a runtime |
| **JIT** (*just-in-time compilation*) | Compiles portions of code while the program is running |

These are **implementation and execution strategies**, not a rigid partition into four mutually exclusive types of languages. One ecosystem may combine several mechanisms at once. For instance, knowing a program is compiled does not tell which sorting algorithm it uses; knowing a program is interpreted does not mean its algorithm is less accurate.

### 9.2. Processes and Threads Can Change Observed Results

If a program computes a pure function of fixed input, we expect identical inputs to produce identical outputs per contract. A real application, however, may read **clocks, network data, files changing over time, database state, or variables shared across threads**.

For example, two threads reading a counter and incrementing without synchronization can cause a **lost update**. That does not prove integer addition is broken; it shows **execution scheduling and shared state** belong to the systems problem, outside an isolated two-number addition model.

## 10. Algorithm Cost Is Not Wall-Clock Time

Saying an algorithm has \(O(n)\) or \(O(\log n)\) complexity describes **the growth rate of a defined cost metric** with respect to input size \(n\).

Examples:

| Evaluation target | Metric | What it does not imply automatically |
|---|---|---|
| Algorithmic steps | Comparisons, modulo ops, loop iterations | Milliseconds on a specific machine |
| Execution time | Measured latency or CPU time | Proof of algorithm correctness |
| Memory footprint | Additional cells/bytes used | Guaranteed faster runtime |
| I/O interactions | Disk reads, API calls, packets sent | Total time without knowing latency and payload sizes |
| Energy | Energy consumed by load and device | Better algorithmic order across all hardware |

**Growth classes** are powerful comparative tools because they separate constants and machine details from trends as input grows. Yet they do not replace empirical benchmarking when choosing production setups.

### 10.1. Example: Same Algorithm on Two Devices

Suppose phone A and server B both process an \(n\)-element sequence with the same linear scan algorithm, taking exactly **n checks** when the value is absent. Check counts are identical under the algorithm model. Yet wall-clock time can differ because:

- CPU speeds and microarchitectures differ.
- Data may reside in cache vs. needing retrieval from RAM/disk.
- OS scheduling, power management, and resource allocation differ.
- Programs may be compiled, optimized, or implemented differently.
- Measured tasks may or may not include data loading or network transfer.

Thus, "algorithm A takes fewer steps" is a statement requiring a clear **step model**, while "program X is faster on device Y" requires **controlled experiments and reliable measurements**.

### 10.2. Example: When Physical Limits Change Feasible Solutions

An algorithm generating a table of \(2^n\) elements can be described in very short code, yet storage for the output grows exponentially. For large \(n\), the device lacks enough memory to hold the table. We may need to switch algorithms to stream data, prune branches, or compute only needed parts.

**Being able to write a method down on paper does not guarantee it can run on all inputs on a finite device.**

## 11. Real-System Example: Pricing and Order Creation

Suppose an e-commerce service receives a request:

> "Given a cart of items and quantities, compute total price; apply valid discounts; save the order and send confirmation."

We can separate layers as follows:

| Layer | Questions / examples |
|---|---|
| **Specification** | Can quantities be negative? At which step is price rounded? What conditions govern promo codes? |
| **Algorithm** | Iterate line items, sum `price × quantity`, apply discount rules |
| **Program** | Pricing function; HTTP API; validation code; DB access code; error handling |
| **Execution** | Specific request at 10:00 with concrete cart, promo data, and inventory state |
| **Device** | Server CPU/RAM/disk running the service, user device, network infrastructure |
| **Model of computation** | Counting additions/multiplications, memory access model, or distributed transaction model |

Even when the summation algorithm is right, the order can still go wrong due to:

- **Specification bug:** requirements fail to specify currency rounding rules.
- **Implementation bug:** code adds wrong quantities or uses an unsuitable numeric type.
- **Data bug:** price tables are updated mid-step while the program lacks a consistent snapshot.
- **System bug:** DB drops connection, saving the order succeeds while the network response is lost.
- **Integration bug:** request is retried after timeout without an idempotency mechanism per contract.

Each bug class requires a different fix. Using a faster summation algorithm **will not fix duplicate-order transaction bugs**; upgrading the CPU **will not resolve ambiguous rounding rules**.

### 11.1. Database Connections

If a function scans \(n\) line items, simple summation counts \(O(n)\) row operations. Yet querying a database for prices and saving orders incurs I/O, index, locking, transaction, and network latency costs.

A DBMS can switch query execution plans **without altering the business specification**. When analyzing performance, distinguish **application-layer algorithmic cost** from **database-layer query cost**.

### 11.2. Network Connections

If results return over HTTP, response time includes both network transmission and server processing. Two programs running the same algorithm can produce **identical arithmetic outputs** yet different latencies due to server location, load, and connectivity.

For valid comparisons, fix inputs and state measurement boundaries: time inside the pricing function alone, full API handling, or round-trip time from client request to response receipt.

## 12. Can Algorithms Be Learned and Used Without a Computer?

**Yes.** A person using pencil and paper to carry out Euclid's algorithm is **executing the algorithm's steps**, even without an electronic CPU. The remainder-division procedure is mathematically independent of the medium executing it.

Conversely, a binary adder circuit performs addition via logic gates without a user seeing a Python program or an executable file. That shows **computation is not strictly synonymous with "running a program on a general-purpose computer."**

Still, two approaches yielding identical answers on a few examples **does not prove** they share the same algorithm or model of computation. One must inspect the steps, input domain, correctness, and required resources.

### 12.1. One Problem Across Multiple Abstraction Levels

For **adding two numbers**:

- At the mathematical level: addition is defined by arithmetic rules.
- At the algorithmic level: column-wise addition with carries can be used by hand.
- At the program level: expression `x + y` or a digit-array addition function.
- At the CPU level: instructions and digital circuits processing values.
- At the physical level: electrical state transitions in transistors and electronic components.

No single level replaces all others. Explaining addition at the transistor level is overly detailed if the question is simply **correctness of column addition**; relying solely on mathematical formulas is insufficient if the question is **overflow on an 8-bit microcontroller**.

## 13. Common Misconceptions

| Misconception | Correction |
|---|---|
| "An algorithm is source code." | An algorithm is an abstract rule; source code is one implementation of it |
| "Each problem has only one algorithm." | Multiple distinct algorithms can satisfy the same specification |
| "Two different programs are always two algorithms." | They can be written differently yet use the same method |
| "One program has only one algorithm." | Applications typically combine many algorithms and system handling |
| "A faster computer means a better algorithm." | Separate method complexity from device characteristics |
| "Passing a few tests proves the algorithm is correct." | Finite testing can miss other inputs |
| "Proving the algorithm correct guarantees a bug-free program." | Code can be misimplemented, or data/environment can misbehave |
| "Every line of code is one CPU instruction." | Multiple compilation, runtime, and execution layers sit in between |
| "Every program must terminate." | Services and interactive tasks may intentionally run long-term |
| "Running on a real machine means all input sizes are solvable." | Devices have finite memory, time, and energy |
| "Big-O notation itself is actual runtime." | Big-O bounds a cost function under a chosen model |
| "A Turing machine is an ordinary hardware device." | A Turing machine is an idealized mathematical model |

## 14. Process for Analyzing a System from Idea to Execution

When tasked with building a feature, follow this sequence:

1. **State the problem:** what need must be solved?
2. **Write a clear specification:** inputs/outputs, edge cases, error conditions, and required invariants.
3. **Choose an algorithm:** examine correctness, termination, data fit, complexity, and trade-offs.
4. **Design data structures:** how information is represented impacts access patterns and cost.
5. **Implement the program:** use a language, libraries, and environment suited to the target device.
6. **Test and verify:** compare results against the specification; test edge cases and implementation faults.
7. **Measure in the real environment:** time, RAM, I/O, energy, and fault tolerance as needed.
8. **Tune at the right layer:** swap algorithms if growth order is the bottleneck; optimize code or environment if implementation cost is the cause; fix the specification if requirements were off.

This workflow is not a rigid straight line: benchmark or test results may require revisiting the specification, algorithm, or data structure choice.

## 15. Practice Exercises

**Exercise 1 — Classification.** For finding the largest number in a list: what concepts do "find the maximum number," "scan while keeping the largest value seen so far," "a Python function using `for`," and "a laptop running the function" correspond to?

**Exercise 2 — Same Algorithm.** Two GCD functions—one iterative, one recursive—both repeat \((a,b)\mapsto(b,a\bmod b)\). Are they necessarily two different algorithms? Name two execution differences that can occur.

**Exercise 3 — Algorithm Bug or Implementation Bug?** In the `wrong_gcd` example, why does `wrong_gcd(48,18)` return 18? Which layer does this bug belong to? Fix it with a temporary variable.

**Exercise 4 — Missing Specification.** A search program returns index 3 when a value appears at indices 1, 3, and 5. Is the program wrong? What more must we learn from the specification?

**Exercise 5 — Step Counting vs. Timing.** An algorithm executes 100 comparisons on machine A and machine B; machine A finishes faster than B. Does that contradict "equal algorithmic step counts"? Name three factors that can influence execution time.

**Exercise 6 — Correctness and Resources.** A program enumerates all \(2^n\) subsets of an \(n\)-element set. It produces right answers for \(n=5\), yet runs out of memory at \(n=30\). What does this confirm or refute about the algorithm and the device?

**Exercise 7 — Model of Computation.** Explain why a theoretical Turing machine cannot be equated with your laptop, even though both express computational ideas.

**Exercise 8 — Databases and Networks.** An order-creation API computes total price accurately, yet times out and the user retries, creating two identical orders. Is this necessarily a bug in the price-summation algorithm? Which layers must you inspect?

**Exercise 9 — Multiple Algorithms for One Problem.** Name two sorting algorithms and briefly compare when complexity is \(n^2\) vs. typically \(n\log n\). What still needs checking before picking an algorithm in a real system?

**Exercise 10 — Writing an Analysis Model.** For code scanning an array to find the maximum value, state: input domain, precondition, an invariant usable to prove correctness, number of element inspections, and why milliseconds cannot be inferred solely from that count.

### Hints and Solutions

1. "Find the maximum number" is the **problem**; "scan while keeping the largest value" is the **algorithm**; the Python function is the **program**; the laptop is the **computing device**. A specific run also has concrete input and execution state.
2. Not necessarily: they can be **two implementations of the same algorithm**. The recursive version uses the call stack and is subject to runtime depth limits; the iterative version updates variables in a loop. Memory footprint and call overhead can differ.
3. After `a=b`, `a` becomes 18, then `b=a%b=18%18=0`. The function returns 18. This is an **implementation bug**. Fix with `r=a%b; a=b; b=r`.
4. Insufficient to call it wrong. If the specification asks for **any index** holding the value, 3 is valid; if it asks for the **first index**, it is wrong. Check the output contract.
5. No contradiction. Factors include CPU/instruction set, runtime, cache, OS load, data loading, and I/O. Comparison count is **an abstract metric**.
6. At \(n=5\), output is right on the tested case; \(2^{30}\) subsets is huge, so a finite device can run out of memory. Not enough evidence to call the mathematical algorithm wrong; review requirements, memory usage, and feasible designs.
7. A Turing machine is a **mathematical model** with an idealized tape extendable without bound as needed; a laptop has finite memory and hardware limits, executing via CPU, RAM, OS/runtime.
8. Not necessarily. Inspect the **order-creation specification**, retry/idempotency contract, **program and DB transactions**, timeout handling, and network delivery.
9. For instance, insertion sort has worst-case \(\Theta(n^2)\); standard merge sort has \(\Theta(n\log n)\). One must also check data shape, memory, stability if required, access costs, environment constraints, and implementation.
10. Example domain: **non-empty** list of comparable numbers; invariant: after scanning \(k\) elements, variable `best` holds the maximum among those \(k\) elements; \(n\) elements examined, and value comparisons can be \(n-1\) if initialized with the first element. Actual runtime also depends on comparison cost, memory, and device.

## 16. Self-Assessment Checklist

- [ ] I can separate **problem** from **specification** and **algorithm**.
- [ ] I understand a **program** is an implementation in an execution environment, while a **process** is a system-managed running instance.
- [ ] I can express the same algorithm in pseudocode and concrete source code.
- [ ] I distinguish **physical devices** from abstract **models of computation**.
- [ ] I know one problem can have many algorithms and one algorithm can have many implementations.
- [ ] I can explain Euclid's correctness via invariant and termination condition.
- [ ] I distinguish **requirement**, **algorithm**, **implementation**, **data**, and **operational** bugs.
- [ ] I do not use source-line counts to infer exact machine instructions or runtime.
- [ ] I know complexity notation depends on the **cost model**, while real performance requires measurement.
- [ ] I recognize finite-device limits and why memory, energy, and I/O must be accounted for.
- [ ] I can relate layers to applications involving operating systems, networks, and databases.

**Key takeaway:** an **algorithm** answers *how to solve*; a **program** answers *how to express those steps for an execution environment*; a **computing device** answers *which physical system performs the work*. We also need a **specification** to know what is right, a **model of computation** to reason about steps and resources, and **real-world evaluation** to know how the solution behaves in a finite world.
