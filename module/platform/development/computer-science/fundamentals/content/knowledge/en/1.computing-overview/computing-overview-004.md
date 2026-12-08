# The Relationship Between Mathematics, Algorithms, Languages, and Computer Systems

An application can display a list of courses, search lectures, and record enrollments in just a few actions. Behind that experience lie multiple interconnected layers of knowledge: **mathematics** helps formulate the problem and prove correctness; **algorithms** define the solution procedure; **programming languages** express the solution for the machine to execute; and **computer systems** provide processors, memory, storage, networking, and coordination mechanisms so the program operates.

Seeing these connections is a foundational skill in computer science. When a program returns wrong results, runs slowly, or behaves unstably, we must know whether the issue stems from the model, the solution method, the program code, or the execution environment.

## 1. Four Perspectives on the Same Problem

Suppose a learning platform needs to let users look up lessons by code and enroll in a class with remaining seats. The same requirement can be viewed from four angles:

| Perspective | Core Question | Example on the Learning Platform |
| --- | --- | --- |
| Mathematics and logic | What conditions define a valid result? What properties must always hold? | The lesson code must match the search code; remaining seats must not be negative. |
| Algorithms and data structures | What steps must be performed? How much time and memory do they take? | Linear scan, binary search, or index-based lookup. |
| Languages and programs | How are those steps, data, and constraints expressed? | Writing Python functions, SQL queries, data types, and input validation. |
| Computer systems | Where does the program actually run, what does it access, and how does it interact? | CPU executes instructions, RAM holds data, OS manages processes, DB stores data, and network carries requests. |

The flow of transformation from requirement to result can be pictured as:

~~~text
Real-world requirements and business conditions
          |
          v
Mathematical model: data, relations, correctness conditions, invariants
          |
          v
Algorithm: steps, data structures, correctness, complexity
          |
          v
Program: syntax, types, operations, libraries, queries
          |
          v
System: runtime environment, CPU, RAM, storage, network, DBMS
          |
          v
Observed result: return values, latency, persisted data
~~~

This is a **mental map**, not a rigid sequence. Mathematics also appears in language design, network protocols, and databases; real systems impose limits that force adjustments to algorithms. Good programs are usually shaped through multiple iterations moving from model down to implementation and checking back with real data.

## 2. Mathematics Provides the Language for Description and Reasoning

Computers process finite representations of information. To solve a problem with a machine, we must first clearly state **inputs**, **outputs**, **constraints**, and the meaning of "correct."

### 2.1. Logic, Sets, and Relations

Logic turns natural-language requirements into checkable propositions. For instance, the condition *allowed to enroll in a class* can be preliminarily written:

~~~text
duoc_dang_ky = da_dang_nhap AND du_dieu_kien AND con_cho
~~~

The **AND** operator requires all three conditions to be true; **OR** needs only one true condition; **NOT** negates a proposition. These are basic Boolean logic operations used in conditional expressions, data filtering, access checks, and digital circuits.

Sets and relations describe how objects link together. For a learning system, we might view:

- `Users` as the set of learners, `Courses` as the set of courses.
- `Enrollments` as the relation consisting of enrolled `(learner, course)` pairs.
- A pair should appear at most once if the rule allows each user to enroll in a course at most once.

That last constraint can become a unique key across columns `user_id` and `course_id` in a database. Thus, a mathematical statement leads directly to a concrete data-control mechanism.

### 2.2. Functions, Arithmetic, Graphs, and Probability

Different branches of mathematics solve different groups of problems:

| Mathematical Tool | Main Idea | Typical Applications |
| --- | --- | --- |
| Functions and mappings | Map inputs to outputs by rule | Data transformation, scoring, building APIs. |
| Logic and proofs | Deduce conclusions from premises | Verifying conditions, invariants, and algorithms. |
| Combinatorics and counting | Analyze the number of possible outcomes | Schedule generation, enumerating configurations, evaluating search spaces. |
| Graphs | Describe vertices and connecting edges | Computer networks, shortest paths, dependencies between lessons. |
| Probability and statistics | Analyze uncertainty and observed data | Load simulation, randomized testing, product analytics. |
| Boolean algebra and binary arithmetic | Represent operations with bits and logical values | Logic circuits, bitwise operations, in-machine data representation. |

For example, a learning path with rules "must study A before B" can be represented as a **directed graph**. If the graph has no cycles, a topological sort algorithm can produce a study order satisfying all prerequisites. If A requires B, B requires C, and C requires A, the graph contains a cycle and no linear order satisfies the entire relation.

### 2.3. Specifications and Invariants

A **specification** answers what a program must do; an **invariant** is a property that must be maintained across valid states. These two concepts bridge mathematics and algorithm design.

Suppose a class has capacity `C`, enrolled learners `B`, and remaining seats `A`. Reasonable invariants are:

~~~text
C = A + B
C >= 0
0 <= A <= C
0 <= B <= C
~~~

If an enrollment succeeds, the state transitions from `(A, B)` to `(A - 1, B + 1)` and is allowed only when `A > 0`. If an implementation allows `A = -1`, violating the invariant shows the system is wrong even if every individual statement is syntactically valid.

Note: checking `A > 0` at a single instant is **not enough** to protect the invariant under concurrent requests. System transactions and synchronization mechanisms are needed, which we discuss later.

## 3. Algorithms Turn Specifications into Finite Steps

An algorithm describes a solution method consisting of well-defined steps. To evaluate an algorithm, at least four points must be examined:

1. **Input conditions (preconditions):** what is the algorithm allowed to assume?
2. **Required result (postconditions):** after termination, what must hold true?
3. **Termination:** do the steps progress toward stopping?
4. **Cost:** how much time and memory does the algorithm consume as data grows?

An algorithm can return the right answer yet not be fast enough for real-world scale. Conversely, running fast does not compensate for returning wrong answers.

### 3.1. Running Example: Finding a Code in a Sorted List

Consider a list of numeric lesson codes:

~~~text
[4, 7, 7, 12, 19]
~~~

Requirement: find the **first occurrence index** of code `x`, returning `-1` if it does not exist. Assume the list is sorted in non-decreasing order and supports constant-time indexed element access, like an array or Python `list`.

**Approach 1: sequential search.** Start at index 0 and check each element until found or the list ends. Does not require sorted data; in the worst case it checks `n` elements, corresponding to `O(n)` time complexity.

**Approach 2: binary search.** Because the list is sorted, comparing against the middle element eliminates roughly half of the candidate range on each iteration. In the example above, code 7 has first index 1; code 8 does not exist.

One implementation using the half-open interval `[lo, hi)` is:

~~~python
def find_first(sorted_ids, target):
    lo, hi = 0, len(sorted_ids)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if sorted_ids[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(sorted_ids) and sorted_ids[lo] == target:
        return lo
    return -1


assert find_first([4, 7, 7, 12, 19], 7) == 1
assert find_first([4, 7, 7, 12, 19], 8) == -1
assert find_first([], 7) == -1
~~~

This is the **lower bound** variant: after the loop, `lo` is the first position with a value greater than or equal to `target`, or the list length if no such element exists. The final equality check distinguishes "an element equal to target exists" from "only an insertion point for target exists."

### 3.2. Why Is Binary Search Correct?

It can be verified using a **loop invariant**:

- Every element before `lo` is strictly **less than** `target`.
- Every element from `hi` onward is **greater than or equal to** `target`.
- If a valid first matching position exists, it lies within `[lo, hi)`.

Initially `lo = 0` and `hi = n`, so both outer regions are empty: the invariant holds.

In each iteration, if `a[mid] < target`, because the list is sorted, all positions from `lo` to `mid` are also less than `target`. We can advance `lo` to `mid + 1` without losing the answer. Conversely, if `a[mid] >= target`, the first qualifying position cannot lie after `mid`, so we set `hi = mid`. The invariant is preserved.

Each iteration shrinks the search interval, and whenever `lo < hi` the interval length decreases by at least one, so the loop terminates. When `lo = hi`, the unclassified region is empty; by the invariant, that position is the first element greater than or equal to the target. The final equality check determines whether the code was found.

This is a familiar reasoning pattern: **precondition → invariant → termination → postcondition**. The argument lets us trust the algorithm on all inputs satisfying the assumptions, rather than just testing a few datasets.

### 3.3. Complexity and Data Structures

For `n` elements, sequential search has `O(n)` worst-case time complexity, while binary search has `O(log n)`. With about one million elements, binary search narrows the interval only about 20 times; this is an estimate of comparison steps, not a guarantee of actual execution time. Both iterative implementations require only `O(1)` auxiliary memory.

Notation `O(·)` describes how resource consumption grows with input size, usually an **asymptotic upper bound**. It does not directly state how many milliseconds a program runs on a specific machine. A comprehensive evaluation must also consider preprocessing, data storage layout, network transfer cost, and memory access behavior.

| Organization and Search | Conditions | Commonly Analyzed Lookup Cost | Notable Trade-offs |
| --- | --- | --- | --- |
| Sequential array scan | No sorting required | `O(n)` worst case | Simple; suits small sets or one-off queries. |
| Binary search on array | Sorted; efficient indexed access | `O(log n)` worst case | Must maintain order; array insertion can require shifting elements. |
| Hash table | Hash function and collision handling | Often `O(1)` average or expected for exact lookup | Does not automatically preserve order; worst case can be slower. |
| Balanced search tree | Preserves sorted and balanced invariants | `O(log n)` for lookup | Must maintain structure on insertions and deletions. |

Preconditions matter greatly: applying binary search directly to an unsorted list can return wrong results. If data resides in a **linked list**, fetching the middle element is no longer an `O(1)` operation as with an array, so the cost analysis changes as well. Algorithms and data structures must be chosen together.

## 4. Programming Languages Turn Algorithms into Executable Programs

Mathematics and pseudocode let us express ideas; programming languages establish concrete **syntax** and **semantics** to represent operations. For real programs, we must care about details that mathematical models often omit: value types, variable scope, exceptions, numeric limits, memory management, and side effects.

### 4.1. Same Idea, Multiple Levels of Expression

An abstract specification for the search problem can be written:

~~~text
Input: non-decreasing sorted sequence A, target x.
Output: smallest index i such that A[i] = x; if none, return -1.
~~~

The `find_first` function in the previous section is one Python **implementation** of that specification. In a relational database, the requirement "find the course whose code equals the supplied value" can be expressed **declaratively** in SQL:

~~~sql
SELECT id, title
FROM courses
WHERE code = :requested_code;
~~~

Here, `:requested_code` denotes a parameter under the convention of certain query libraries; actual parameter syntax depends on the DBMS and driver. SQL describes what data to retrieve, while the database query optimizer may choose a table scan or an index. Writing that SQL statement **does not mean** the application directly runs the Python binary search function.

Working across multiple levels of abstraction is a major strength of programming languages. Programmers do not need to manage individual CPU instructions to build an API, yet they must still understand when abstractions affect correctness and performance.

### 4.2. Valid Syntax Does Not Guarantee a Correct Algorithm

A program can have:

- **Syntax errors:** the parser does not understand the code.
- **Type or value-usage errors:** invalid operations for a data type; detection timing depends on the language and tooling.
- **Runtime errors:** out-of-bounds index access, division by zero, or inability to connect to a service.
- **Logic errors:** it runs but returns wrong results due to inappropriate conditions, assumptions, or operations.
- **System interaction errors:** two concurrent requests corrupt data even though each individual request appears right.

For example, using `sorted_ids[mid] <= target` instead of `sorted_ids[mid] < target` in the first branch of the first-occurrence search function is still valid Python, yet it shifts the search past elements equal to the target, violating the "first" specification.

Type checking, unit tests, property-based testing, and static analysis are helpful techniques. However, no single technique alone guarantees the correctness of the entire system.

### 4.3. How Does Source Code Reach the CPU?

Language environments use different execution strategies:

~~~text
Source code
   |
   +--> Ahead-of-time compilation --> machine code / executable
   |
   +--> Compile to intermediate code --> virtual machine or runtime executes
   |
   +--> Interpretation or hybrid just-in-time (JIT) compilation
                                      |
                                      v
                       Machine instructions run on CPU
~~~

For example, a C compiler typically generates machine code for a specific architecture; CPython typically compiles Python code to bytecode and runs it on the Python virtual machine; many JavaScript engines combine interpretation and JIT compilation. These strategies can vary across versions and environments, so one should not equate a language with only one execution mechanism.

Even when written in a high-level language, addition, array access, and function calls are ultimately carried out via machine instructions, memory, and operating system services.

### 4.4. Number Representation: When Math Meets Hardware Limits

In mathematics, integers and real numbers are treated as abstract entities. In computers, most values are encoded using a finite number of bits:

- Integers may be bounded by type width; some languages or integer types support arbitrary precision.
- Binary floating-point numbers represent only a subset of real numbers exactly. Familiar decimals like 0.1 usually lack a finite binary representation.
- A Unicode character is not synonymous with one byte; in UTF-8, one character may take multiple bytes, and one displayed character may comprise multiple Unicode code points.

Python example:

~~~python
total = 0.1 + 0.2
print(total)         # Typically: 0.30000000000000004
print(total == 0.3)  # False
~~~

This is not an algebraic addition bug. The cause is rounding when representing values in binary floating point. For currency or data needing decimal rounding rules, integers in the smallest unit or an appropriate decimal type can be used; for scientific computing, tolerances and numerical stability analysis are used instead of exact equality checks on floating-point results.

The key point is **choosing a data model suited to the specification**. Ignoring information representation can make an algorithm that is right on paper behave differently in a program.

## 5. Computer Systems Realize and Constrain Solutions

A program does not run in an infinite abstract space. It requires memory, processing time, and stateful services. In real applications, data is often distributed across browsers, servers, and databases.

### 5.1. From a Search Request to Displayed Results

Suppose a learner enters a course code in a web interface:

~~~text
Browser
   | 1. Send HTTPS request
   v
Application server
   | 2. Authenticate, validate, and normalize input data
   | 3. Run business logic, send parameterized query
   v
Database
   | 4. Choose query plan, read data pages / index
   | 5. Return matching records
   v
Application server
   | 6. Build response per API protocol
   v
Browser
      7. Receive response and render results
~~~

At each stage, multiple system components participate:

| Component | Relevant Role |
| --- | --- |
| CPU | Executes machine instructions from the program or runtime. |
| RAM and CPU cache | Holds active data; affects access latency and locality. |
| Operating system | Manages processes, threads, virtual memory, files, and I/O operations. |
| Persistent storage | Retains databases and files across reboots, with latency traits different from RAM. |
| Network and protocols | Transports messages between processes/machines; has latency, bandwidth limits, and failure modes. |
| Database management system | Plans queries, maintains indexes, controls concurrency, and supports transactions. |

The binary search analyzed in Section 3 describes only an operation on an array already in memory. An API search request also incurs request transmission, authentication, disk reads, database waiting, and UI rendering. Optimizing one loop therefore may not noticeably improve the time a user perceives.

### 5.2. How Do Database Indexes Relate to Data Structures?

On a table with millions of courses, scanning every row for each code lookup can be expensive. Database management systems commonly provide **indexes** to speed up appropriate query patterns.

Many engines use the **B-tree/B+tree** family for indexes. The tree is kept ordered and usually has high branching per node to reduce storage page accesses. For equality or range queries on a suitably indexed column, the engine can locate data without scanning every row. Actual cost still depends on selectivity, data size, caches, and the query plan.

This is how a mathematical notion of order and an algorithmic search idea are realized as a data structure optimized for storage systems. However, **having an index does not guarantee** every query uses it: for example, filter predicates may not match the index, or a table scan plan may have lower cost.

### 5.3. Concurrency: When an Invariant Needs System-Layer Protection

Returning to the class enrollment problem, suppose exactly **1 seat** remains. Two users send requests nearly simultaneously. If both processes do:

~~~text
1. Read seats_remaining = 1
2. Check 1 > 0
3. Compute and store seats_remaining = 0
4. Record successful enrollment
~~~

then both may believe they secured the last seat. This is a **race condition**: the outcome depends on how operations from different requests interleave.

One approach in a relational database is a conditional update inside a transaction:

~~~sql
BEGIN;

UPDATE course_sessions
SET seats_remaining = seats_remaining - 1
WHERE id = :session_id
  AND seats_remaining > 0;

-- Application checks the number of updated rows.
-- If exactly 1 row: insert enrollment record in the SAME transaction, then COMMIT.
-- If 0 rows or error: ROLLBACK.
~~~

This example is conceptual; parameter syntax, affected-row retrieval, and concurrency specifics depend on the DBMS and driver. In an engine supporting matching locks/transactions, a conditional update on the same record serializes seat contention and enforces `seats_remaining > 0` at update time. A unique constraint on `(learner, class)` further prevents a single user from recording duplicate enrollments.

If the seat decrement is saved without saving the enrollment record in the same transaction, the two parts of `A + B = C` can become inconsistent. Design must therefore consider the **atomicity** of the entire business change, not merely the atomicity of a single subtraction.

In networked systems, there is also the case where the server commits successfully but the response is lost and the caller retries the request. To prevent double enrollment, unique constraints, unique request IDs, and proper duplicate-safe handling (*idempotency*) can be combined. This clearly illustrates how a mathematical invariant requires support from algorithms, query languages, transactions, and protocols.

## 6. Computational Thinking Connects All Four Layers

When encountering a new problem, a consistent line of reasoning can be applied.

### Step 1. Decompose the Problem and State Correctness Conditions

Break the requirement into testable operations. For course search, distinguish "search by **exact code**" from "search **fuzzy text**." These two forms have different specifications and optimizations. Determine whether data can be empty, have duplicate codes, be case-sensitive, or contain Vietnamese diacritics.

### Step 2. Choose Data Models and Algorithms

If the list is small and changes constantly, sequential scan may suffice. If sorted data sits in an array, binary search is an option. If queries run against a database, consider indexes and query plans; if full-text Vietnamese search is needed, dedicated search mechanisms and normalization rules may be required.

### Step 3. Implement with Appropriate Languages and Interfaces

Choose data types, functions, API contracts, parameterized queries, and error-handling rules. Test both normal and boundary data: empty lists, first/last elements, duplicates, and nonexistent codes. Parameterized queries also separate input values from SQL command structure.

### Step 4. Verify Correctness and Invariants

For pure algorithms, rely on preconditions, invariants, proofs, and tests. For shared mutable data, also test transactions, concurrency, network failures, and retries. Do not only ask "is this function correct?", but also "can two users calling it simultaneously break the system?"

### Step 5. Measure Performance at Real Bottlenecks

Asymptotic complexity shows growth trends; measurement reveals actual costs. For a web request, an approximate model can be written:

~~~text
T_response ≈ T_request_transfer + T_app_processing
           + T_data_query + T_response_transfer
~~~

This model simplifies steps that may overlap and does not fully account for UI rendering time. It remains useful for deciding whether to optimize algorithms, indexes, repeated queries, payload sizes, or network latency first.

## 7. Connections Easily Overlooked

### 7.1. Complexity Is Not Absolute Speed

`O(log n)` grows slower than `O(n)` as `n` becomes large, yet an algorithm with high constant factors, poor memory locality, or multiple network round trips can still be slow on real data. Hence, both mathematical analysis and measurement in a representative environment are needed.

### 7.2. The Data Model Determines What Can Be Proven

If a rule states "each student enrolls at most once" but the system lacks stable student identifiers or fails to define what constitutes one enrollment, the problem remains ambiguous. Clear specifications, proper data keys, and consistent handling matter just as much as algorithm choice.

### 7.3. Languages Provide Abstractions, Not Freedom from Machine Limits

Writing one line of SQL or calling a library function can hide many operations. That boosts productivity, yet computational cost, bit representation, execution order, and I/O failures still exist. Understanding lower layers helps use abstractions wisely.

### 7.4. Being Correct at One Instant Is Not Enough for Stateful Systems

A search function reading an immutable array can be verified almost independently. By contrast, class enrollment, money transfer, or inventory updates demand correctness **across multiple steps and concurrent requests**. Transactions, isolation, retry mechanisms, and mid-operation crash handling must be analyzed.

## 8. Check Your Understanding Across Three Scenarios

**Scenario A — search.** A binary search function runs on `[12, 4, 7, 19]` and sometimes fails to find code 7. Where is the bug?

*Analysis:* the ordering precondition is unmet. You can sort data before searching, pick sequential search, or use another lookup structure. Sorting just for a single query also carries cost; consider lookup frequency.

**Scenario B — floating point.** A system calculates tuition using floating-point numbers and uses exact equality to verify total payment. Results occasionally mismatch.

*Analysis:* numeric representation in programs does not represent every decimal value exactly. For currency, define unit rules, rounding, and suitable numeric types, such as integers in the smallest currency unit or decimal types.

**Scenario C — class enrollment.** Software checks `seats_remaining > 0` before decrementing seats, yet classes still over-enroll under concurrent access.

*Analysis:* a condition true at read time is not guaranteed to remain true at write time. Place the check and update into an atomic mechanism, protect related records in the same transaction, and handle request retries when network errors happen.

## 9. Connecting the Concepts

| If you are studying… | Connect it to… | Questions to ask yourself |
| --- | --- | --- |
| Propositional logic and sets | Conditions in code, data constraints, access control | Are correctness conditions stated clearly and checked in the right place? |
| Induction proofs and invariants | Loops, recursion, transactions | What property holds initially, is preserved each step, and holds on completion? |
| Functions, graphs, and combinatorics | Traversal algorithms, scheduling, networks, dependencies | Which model represents the problem most naturally? |
| `O(n)` and `O(log n)` analysis | Arrays, hash tables, search trees, indexes | How does cost grow as data scales, and what system costs remain? |
| Types and data representation | Bits, floating point, Unicode, storage | Do machine values preserve the mathematical meaning I need? |
| Languages and runtimes | Compilers, virtual machines, CPU, OS | Who executes instructions, manages memory, and performs I/O? |
| Correctness with state | Databases, transactions, networks, concurrency | Under errors or concurrent requests, are invariants still preserved? |

The deepest link across these areas is **reasoning about correctness under constraints**. Mathematics states what must be true; algorithms build the path to the result; languages turn that path into programs; computer systems execute it with finite resources and under real-world conditions. Studying computer science means learning to translate and verify back and forth across those layers, from a comparison inside a loop to a service with many concurrent users.
