# Interpreting Source Code or Intermediate Representations

> **Chapter:** Execution Models  
> **Scope:** Runtime of programs and software in general, independent of the syntax or ecosystem of a specific programming language. This lesson examines how a program is executed when **an interpreter reads and carries out the semantics of source code, a syntax tree, or an intermediate representation (IR)**.

## 1. The Problem: From a Representation to Runtime Behavior

To run a program, a system needs to know **which operation executes next**, **what data that operation uses**, **what state it modifies**, and **where results or errors are returned**. One approach is converting the program into machine code for a processor to execute. Another approach is using an **interpreter**: another program or execution component reads the representation of the target program, determines the meaning of each construct/instruction, and performs the corresponding behavior.

When encountering the addition of two values, an interpreter can retrieve the operands, apply the defined addition rule, and return the result without generating dedicated machine code for that addition. However, **the interpreter itself must still be executed** on an underlying mechanism, typically a CPU running the interpreter's machine code.

After this lesson, you should be able to:

1. Distinguish source-code interpretation, syntax-tree interpretation, and IR/bytecode interpretation.
2. Explain why **compilation** and **interpretation** can coexist in a single execution path.
3. Trace the state of an interpreting machine: instruction position, value stack, variables, and output.
4. Analyze trade-offs regarding startup cost, execution speed, portability, debugging, and resource protection.
5. Apply this same set of questions to examine different kinds of programs, applications, and runtimes.

## 2. Terms to Align On

| Term | Essence | Should Not Be Equated With |
|---|---|---|
| **Source code** | Input representation written in the syntax of a language or rule set | Machine instructions directly understood by a CPU |
| **Interpretation** | Executing the semantics of a representation via an evaluation or operation-dispatch mechanism | Reading raw text line by line sequentially |
| **Interpreter** | Component implementing the evaluation/execution rules for a program representation | The entire runtime system or operating system |
| **Parsing** | Converting input into a structure that can be understood and checked | Executing the behavior of the program |
| **AST (abstract syntax tree)** | Tree describing meaningful constructs such as operations, expressions, calls | A sequence of machine instructions |
| **IR (intermediate representation)** | Representation form serving further analysis, transformation, optimization, or execution | Every IR being directly runnable |
| **Bytecode** | Abstract instruction sequence for a predefined execution machine | Machine code of a physical CPU |
| **Execution virtual machine** | Abstract machine/environment with an instruction model, state, and execution rules | Always an OS VM or always sandboxed |
| **Runtime system** | Mechanisms supporting a running program, depending on platform | Mandatory bytecode, JIT, or garbage collection |

**Interpretation** describes *how a program is executed*. **IR** describes *how a program is represented for further processing*. They are related, but not the same concept.

In the **RUNTIME_FUNDAMENTALS** module, we study general software runtime mechanisms. Therefore examples use pseudocode and abstract execution machines; specific syntax names, APIs, and language-specific traits are implementation details, not universal laws.

## 3. Possible Paths From Source Code to Execution

~~~mermaid
flowchart TD
    SOURCE["Source code"] --> PARSE["Parsing"]
    SOURCE -. "Incremental parsing" .-> DIRECT["Direct interpretation"]
    PARSE --> AST["AST / program structure"]
    AST --> WALK["AST interpretation"]
    AST --> LOWER["Representation lowering"]
    LOWER --> IR["IR / bytecode"]
    IR --> IV["IR interpretation"]
    IR --> COMP["Compile to machine code"]
    COMP --> NATIVE["CPU executes machine code"]
    DIRECT --> BEHAVIOR["Program behavior"]
    WALK --> BEHAVIOR
    IV --> BEHAVIOR
    NATIVE --> BEHAVIOR
~~~

The diagram illustrates **possible paths**, not that every program must pass through every stage:

- **Source interpretation:** reads and parses source constructs on demand and then executes behavior. It can pre-parse partially, parse incrementally, or cache parsed results.
- **AST interpretation:** traverses the parsed tree structure, evaluates nodes according to semantics, updates state, and produces external effects.
- **IR/bytecode interpretation:** processes intermediate instructions or operators on an abstract machine, typically via a fetch–dispatch–execute loop.
- **Compilation to machine code:** translates the representation into instructions suitable for the target processor; this can occur before the program runs or during execution.

A system can **compile source code to bytecode, interpret bytecode, and dynamically compile certain frequently executed segments**. Therefore, one should not slap a "compiled-only" or "interpreted-only" label onto a language or product without examining the actual implementation.

## 4. Source and AST Interpretation

Consider a hypothetical program:

~~~text
assign total = 2 + 3
display total
~~~

This is pseudocode, not bound to the syntax of any specific language. After parsing, the program can be represented as follows:

~~~mermaid
flowchart TD
    P["Program"] --> ASSIGN["Assign: total"]
    P --> PRINT["Display"]
    ASSIGN --> ADD["Add"]
    ADD --> L["Constant 2"]
    ADD --> R["Constant 3"]
    PRINT --> READ["Read variable total"]
~~~

An **AST interpreter** can:

1. Read the assignment node and request evaluation of the right-hand expression.
2. Read the add node, evaluate the operands, and obtain the value 5.
3. Store the binding **total → 5** in the variable environment.
4. Read the display node and look up the value of **total**.
5. Request the output environment to display the value **5**.

Pseudocode interpreting expressions:

~~~text
EVALUATE(expression, environment):
    if kind is CONSTANT:
        return value

    if kind is READ_VAR:
        if variable is undefined:
            raise error
        return environment[var_name]

    if kind is ADD:
        left = EVALUATE(left_operand, environment)
        right = EVALUATE(right_operand, environment)
        return SEMANTIC_ADD(left, right)

    raise error "unsupported construct"
~~~

**SEMANTIC_ADD** is a rule defined for the program model, which may include type checks or overflow rules. One should not assume the addition semantics of one particular language apply to every runtime.

Similarly, evaluating the left operand before the right operand in pseudocode is an **example convention**. A real system must respect the evaluation order defined by the semantics of that language/model, especially when side effects exist.

### Does "Direct" Interpretation Really Read Line by Line?

Not necessarily. An interpreter can recognize tokens, expressions, or constructs on demand, or read the entire source to build a tree before executing. Source code may have multiple constructs on one line or a single expression spanning multiple lines. Line boundaries are syntactic details; **the actual unit of execution is a semantically meaningful construct** recognized by the interpreter.

## 5. Interpreting Intermediate Representations: Bytecode Machine Example

The same program above can be lowered into the instruction set of an **abstract stack-based VM**:

~~~text
0  PUSH_CONST 2
1  PUSH_CONST 3
2  ADD
3  STORE total
4  LOAD total
5  PRINT
6  HALT
~~~

This is a **custom instruction set for learning**, not standard bytecode of any ecosystem.

| Instruction | Execution Rule |
|---|---|
| **PUSH_CONST x** | Push value x onto the stack |
| **ADD** | Pop right operand first, left operand second, add per defined semantics, then push result onto stack |
| **STORE name** | Pop top of stack and write into variable name |
| **LOAD name** | Look up variable name and push its value onto stack |
| **PRINT** | Pop top of stack and request writing value to output |
| **HALT** | End program execution session |

The example machine maintains four components:

- **pc:** index of the bytecode instruction about to execute; this is the **abstract virtual machine's** program counter, not synonymous with the physical CPU's instruction pointer register.
- **stack:** stack storing intermediate values.
- **env:** mapping of variable names → values.
- **output:** collection of values requested for output.

The initial state is **pc = 0**, **stack = []**, **env = {}**, **output = []**.

### Step-by-Step Execution Trace Table

| pc before instruction | Instruction | stack after instruction | env after instruction | output |
|---:|---|---|---|---|
| 0 | PUSH_CONST 2 | [2] | {} | [] |
| 1 | PUSH_CONST 3 | [2, 3] | {} | [] |
| 2 | ADD | [5] | {} | [] |
| 3 | STORE total | [] | {total: 5} | [] |
| 4 | LOAD total | [5] | {total: 5} | [] |
| 5 | PRINT | [] | {total: 5} | [5] |
| 6 | HALT | [] | {total: 5} | [5] |

For ordinary instructions, pc increments by one. For branch instructions, pc can change to another position. When HALT is encountered, execution ends.

### Fetch and Execute Loop (Dispatch Loop)

~~~text
pc = 0
stack = []
env = {}

loop:
    if pc does not point to a valid instruction:
        raise error "invalid instruction position"

    instruction = program[pc]

    if instruction is PUSH_CONST(x):
        stack.push(x)
        pc = pc + 1

    if instruction is ADD:
        require_stack_at_least(2)
        right = stack.pop()
        left = stack.pop()
        stack.push(SEMANTIC_ADD(left, right))
        pc = pc + 1

    if instruction is STORE(name):
        require_stack_at_least(1)
        env[name] = stack.pop()
        pc = pc + 1

    if instruction is LOAD(name):
        require_variable_exists(name)
        stack.push(env[name])
        pc = pc + 1

    if instruction is PRINT:
        require_stack_at_least(1)
        write_output(stack.pop())
        pc = pc + 1

    if instruction is HALT:
        terminate()

    if instruction is invalid:
        raise error "unsupported opcode"
~~~

The pseudocode above describes the **general mechanism**. A real implementation also needs to precisely define data types, errors, I/O operations, cancellation policies, resource limits, and remaining state when an instruction fails.

### Extending to Branches, Loops, and Functions

- **JUMP k:** moves pc to instruction k; a backward jump can participate in forming a loop.
- **JUMP_IF_FALSE k:** pops or reads a condition value per convention, then chooses the next pc.
- **CALL:** sets up call context, potentially including parameters, local variables, and return address.
- **RETURN:** retrieves result if any, restores the caller's context, and continues.

A **stack-based** machine can store operands on an operand stack; a **virtual-register** machine can use instructions like **ADD r3, r1, r2**. Not every interpreter operates with push/pop. How call frames and values are stored also depends on the VM's semantics and implementation strategy.

## 6. Distinguishing Representation Forms

**Intermediate representation (IR)** is a broad concept. An AST can be considered an intermediate representation of source code, though it is usually distinguished from instruction-like IRs because their structures and intended uses differ.

| Aspect | Source / Incremental Interpretation | AST Interpretation | Instruction-Based Bytecode/IR Interpretation |
|---|---|---|---|
| Direct input | Text or incrementally recognized constructs | Program representation tree | Abstract instructions / IR graph |
| Preparation | Can be parsed incrementally | Parsed to build a tree | Parsed and lowered to IR |
| Execution unit | Recognized source construct | AST node | Opcode / operator / IR block |
| Typical state | Source position, variable environment | Tree, environment, and evaluation context | pc, stack or virtual registers, call frames |
| Potential advantages | Flexible for short inputs, small languages | Close to source structure, easy to explain | Compact, saves parsing work, easy to organize dispatch |
| Potential costs | Repeated parsing if results are not cached | Tree traversal and node-type dispatch | Generating IR, verifying IR, and mapping back to source |

No option is **inherently faster** across all workloads. Preparation cost, CPU load, cache, data structures, and workload determine the outcome.

Some IRs are designed primarily for **analysis and optimization**—such as three-address assignment forms or SSA—rather than directly serving as dispatchable bytecode. To interpret such an IR, one must still fully define **its semantics and execution mechanism**. Conversely, bytecode for a VM typically has an explicit instruction set and state-transition rules for execution.

## 7. Interpretation and Compilation Can Combine

**Compilation** is translating one program representation into another representation. **Interpretation** is executing the semantics of a representation via a running evaluator.

| Model | Typical Path | Key Insight |
|---|---|---|
| Direct interpretation | Source → parse/evaluate → behavior | Can partially pre-parse or parse incrementally |
| AST interpretation | Source → AST → tree evaluation | Has a parsing step without generating machine code per construct |
| Compile to bytecode then interpret | Source → bytecode → VM interprets | Involves both **compilation** and **interpretation** |
| Ahead-of-Time compilation (AOT) | Source/IR → machine code → CPU | Application may still need runtime and environment services |
| Just-in-Time compilation (JIT) | IR/bytecode → machine code at runtime | Can optimize frequently run paths, incurring compilation cost |
| Hybrid | Some segments interpreted, some compiled | Strategy can change by phase and load level |

~~~mermaid
flowchart LR
    A["Source"] --> B["Parse"]
    B --> C["Bytecode"]
    C --> D["Interpret"]
    D --> E["Track execution frequency"]
    E --> F["JIT certain segments"]
    F --> G["Optimized machine code"]
~~~

This is merely an **example of a hybrid model**; not every runtime has a JIT or tracks hot code paths. A runtime with dynamic optimization must also ensure state and behavior preservation when transitioning between execution paths.

**Two things to remember:** Having bytecode does not mean bytecode must be interpreted; interpreting does not mean no machine code is used, because the interpreter itself and the libraries it calls execute via the host environment's mechanisms.

## 8. State, Semantics, and Interaction With the Runtime

### 8.1. Values, Variable Names, and Side Effects

In the example, **env** stores names and values. A real interpreter must define:

1. **Name binding:** which names are valid, and which names are visible in the current scope?
2. **Value kinds:** numbers, strings, objects, references, or other data types.
3. **Operation rules:** addition, comparison, type conversion, overflow, errors, and evaluation order.
4. **Side effects:** writing files, producing output, mutating shared data, calling services.

AST and bytecode execution paths of the **same semantic model** must produce equivalent observable results and behavior per specification. If a computation has side effects or can raise errors, **execution order** is a critical part of correctness.

### 8.2. Stacks, Call Frames, and Memory

Distinguish among:

- **The interpreter's stack on the host:** where the running interpreter program itself keeps its internal calls and data.
- **The VM's value stack:** a data structure managed by the abstract machine to process operands.
- **Call frames of the interpreted program:** data describing parameters, local variables, return location; may be stored on a virtual stack or elsewhere.

There is no rule that one function call in the interpreted program always corresponds one-to-one with a host function call. An interpreter using a dispatch loop can maintain the entire call context in its own data structures.

ASTs, IRs, variable tables, stacks, objects, and caches all consume resources. Memory management can be manual reclamation, reference counting, garbage collection, or region-based allocation. **Interpretation does not require GC by default**; and GC can also appear in systems that execute machine code.

### 8.3. I/O, Waiting, and Concurrency

An opcode may invoke a host environment service, such as reading a file or sending a network request. The interpreter must define when the result is returned, whether the task blocks while waiting, or whether execution state is saved to resume later.

Interpretation and asynchrony are **two independent dimensions**: an interpreter can run one task, interleave multiple tasks, or schedule work across multiple threads. One cannot infer thread count merely from whether a program is interpreted or compiled.

### 8.4. Where Do Errors Originate?

| Stage | Situation | Information to Report |
|---|---|---|
| Source parsing | Expression has invalid syntax | Source location, expected structure |
| IR creation/verification | Invalid opcode, missing operands | Instruction position, violated rule |
| Semantic evaluation | Undefined variable, invalid operation | Context, useful state, error-triggering rule |
| Host interaction | Missing permission, network error, cannot read file | Operation, environment error, and propagation path |
| Resources | Exceeded step, memory, time, or call-depth limit | Which limit was exceeded and how the session stops |

When translating source code into bytecode, a system may need **metadata mapping instructions back to source positions** for error reporting and debugging. IR transformations or optimizations can make the relationship between instructions and source characters no longer one-to-one.

## 9. Performance: What Should Be Measured?

| Aspect | Potential Benefits of Interpretation | Costs or Risks to Verify |
|---|---|---|
| **Preparation/startup** | Can start quickly for short programs with minimal upfront optimization | Still needs loading, parsing, structure creation, and initialization |
| **Repeated execution** | Can cache AST/bytecode to avoid re-parsing | Opcode dispatch, structure access, and type checks incur cost |
| **Portability** | Same IR can run across environments having compatible execution engines | Depends on IR version, host capabilities, libraries, and semantic rules |
| **Observability** | Easy to trace individual AST nodes/opcodes and enforce step limits | Trace collection can slow down the program |
| **Debugging** | Can pause at individual abstract operations | Must accurately map source/IR positions and state |
| **Optimization** | Can gather live execution info to optimize hot segments | JIT, caches, and profiling add complexity and memory usage |

A time breakdown to locate bottlenecks:

~~~text
Total wall-clock time
  = load / parse / preparation time
  + evaluation / dispatch / operation time
  + I/O wait time and other delays
  + shutdown / cleanup time
~~~

This is an **analytical model**, not an equation whose terms always sum independently, because stages can overlap or multiple tasks can run concurrently.

### Example: Measuring a Rule Evaluator

Suppose a service must apply the same rule 10,000 times:

- If it re-parses the text every time, **parsing cost** can scale with the number of runs.
- If bytecode is cached, parsing cost is lower, but **dispatch and evaluation** may dominate.
- If every evaluation calls an external service, **I/O wait time** may dwarf interpretation overhead.

Looking only at total time makes it hard to distinguish these three cases. Measure **parse count, preparation time, number of opcodes or nodes processed, CPU time, wall-clock time, and I/O traces** separately. Do not draw optimization conclusions solely from instruction count: different opcodes can have vastly different costs.

## 10. Real-World Scenario: A Rule Interpretation Engine

A piece of software receives fee-calculation rules from administrative configuration. Instead of generating and deploying new machine code for every rule, the system can:

1. Accept rules written in an allowed syntax.
2. Parse and validate the structure, variable names, and operations.
3. Convert them into an AST or bytecode.
4. Cache the parsed representation for reuse.
5. For each request, supply input data and run the interpreter.
6. Return results along with success/error status and record required observability metrics.

Sample rule:

~~~text
IF order_total >= 100
    THEN shipping_fee = 0
    ELSE shipping_fee = 10
~~~

On a stack machine, the comparison expression can be evaluated and then use **JUMP_IF_FALSE** to select the branch. Comparison semantics, evaluation order, and assignment rules must be clearly defined.

~~~mermaid
sequenceDiagram
    participant U as Rule Source
    participant P as Parser and Validator
    participant I as Interpreter
    participant H as Host Service
    U->>P: Submit rule
    P->>P: Parse, validate, and generate IR
    P-->>I: Valid representation
    H->>I: Execute with order_total = 120
    I->>I: Evaluate condition and select branch
    I-->>H: shipping_fee = 0
~~~

**Benefits:** Rules can change within permitted bounds without replacing the entire host program. **Additional responsibilities:** Rule permissions must be defined and limits enforced. If input is untrusted, IR verification, step limits, time limits, memory limits, call depth limits, and host operation restrictions are required. **Having bytecode or a VM does not automatically create a secure sandbox.**

## 11. Common Misconceptions

| Misconception | Appropriate Understanding |
|---|---|
| "Interpretation means the CPU reads source code line by line." | The CPU runs the interpreter; the interpreter recognizes and executes constructs/instructions per semantics. |
| "Having bytecode definitely means it is being interpreted." | Bytecode can be interpreted or compiled further into machine code. |
| "Interpretation involves no compilation step at all." | Many execution paths include a compilation step from source to bytecode before interpretation. |
| "AST and bytecode are the same thing." | Both are program representations, but they have different structures and purposes. |
| "Any IR can be run directly." | There must be an execution engine that understands the rules and semantics of that specific IR. |
| "JIT is a fixed property of a language." | JIT is a runtime implementation strategy that may or may not be present. |
| "An interpreting VM is always slow, yet always safe." | Speed must be measured on specific workloads; safety requires dedicated design and verification. |
| "An interpreted program does not use machine code." | The interpreter and its libraries still run using the host environment's execution mechanisms. |
| "An interpreted runtime must have a GC or event loop." | Memory management, task scheduling, and execution mode are independent design choices. |

## 12. Practice Exercises

### Exercise 1 — Tracing State of a Bytecode Program

Using the instruction rules from Section 5, with **stack = []**, **env = {}**:

~~~text
0  PUSH_CONST 4
1  STORE x
2  LOAD x
3  PUSH_CONST 6
4  ADD
5  PRINT
6  HALT
~~~

Construct a table of pc, instruction, stack, env, and output after each step. The final result is **10**, while env contains **x = 4**. Explain why the STORE instruction leaves the stack empty yet the value of variable x is still preserved.

### Exercise 2 — One Expression, Two Representations

For the expression **a × (b + 2)**:

1. Draw an AST accurately representing the structure of the addition and multiplication.
2. Generate an instruction sequence for a stack machine using **LOAD, PUSH_CONST, ADD, MUL**.
3. Explain why evaluation order and operation grouping must respect semantics, especially when errors or side effects exist.

### Exercise 3 — Finding the Break-Even Threshold Between Preparation Cost and Execution Cost

Two execution approaches for the same task have **hypothetical** measurements in milliseconds:

| Measurement | Approach A | Approach B |
|---|---:|---:|
| One-time preparation | 2 | 25 |
| Single run after preparation | 9 | 4 |

Assume preparation cost is paid once, per-run time is constant, and there is no overlap. For N runs:

~~~text
T_A(N) = 2 + 9N
T_B(N) = 25 + 4N
~~~

Find the smallest positive integer number of runs where B is faster than A. Verification answer: **N = 5** because B being faster is equivalent to **N > 23/5**. Discuss why real-world data may deviate from the formula: machine load, cache, warm-up, I/O time, allocation variance, and measurement overhead.

### Exercise 4 — Protecting an Interpreter That Accepts Untrusted Input

Propose rules for host function call permissions, checking bytecode for missing operands, step limits, time limits, memory limits, call depth limits, and reporting errors without leaking sensitive data. Distinguish what is checked **before execution** versus what must be monitored **during execution**.

## 13. Checklist for Surveying a New Interpretation Model

1. **What input is being interpreted?** Source text, AST, bytecode, or another IR?
2. **Who parses and validates the input?** Before execution or incrementally during execution?
3. **Who executes the operations?** Tree-evaluation functions, a dispatch loop, machine code, or a combination?
4. **Where does state reside?** pc, stack, virtual registers, variables, call frames, and memory regions?
5. **What are the semantics of each operation?** Evaluation order, value types, side effects, and errors?
6. **What boundaries exist with the host environment?** Files, network, devices, libraries, access permissions?
7. **What control mechanisms are present?** IR verification, step/time/memory quotas, execution permissions?
8. **What can be observed?** Parse time, dispatch, CPU, memory, I/O, and source-location traces?
9. **Does the strategy change during runtime?** Caching, JIT, or transitioning from interpretation to machine code?

**Source or IR interpretation** is using an execution mechanism to read a program representation and carry out its semantics. Identifying the **input representation, abstract machine state, evaluation/dispatch rules, side effects, and host environment** helps you properly understand this model for any program or software runtime, independent of programming language.
