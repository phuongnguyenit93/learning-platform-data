# Shared Foundations, Prerequisites, and Specialization Paths

> **Chapter:** Overview of the Discipline  
> **Scope:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs run on operating systems, networks, databases, and real-world problems.

Computer science studies how to **represent information, organize computation, find correct solutions, and understand solution limits**. Programming is the tool used to express, execute, and verify ideas, yet knowing a language's syntax does not equate to understanding why a program is correct, efficient, or reliable.

Consider a library management application: users search for books, the system filters results, displays loan availability, stores transactions, and responds. Behind the UI lie data encoded as bytes, algorithms, data structures, OS processes, database queries, and network communication. When two users try to borrow the same book simultaneously, concurrency and consistency must also be solved. This lesson connects those perspectives and helps identify next specialization paths.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the relationships among computational thinking, logic, data representation, algorithms, data structures, and computer systems.
2. Identify the foundational math, programming, and tooling knowledge needed before specializing.
3. Specify a problem using inputs, outputs, preconditions/postconditions, and invariants; preliminarily estimate time and memory.
4. Explain at an introductory level how a program uses CPU, RAM, operating system, network, and database.
5. Compare specialization paths by core questions, prerequisites, and starter projects.
6. Design a learning path grounded in practice, testing, and evaluation criteria.

## 2. Shared Knowledge Map

A computer system can be viewed through a chain of questions from problem to execution:

~~~mermaid
flowchart TD
    A["Needs and problem"] --> B["Modeling, logic, computational thinking"]
    B --> C["Data, algorithms, data structures"]
    C --> D["Programs, languages, testing"]
    D --> E["CPU, memory, operating system"]
    E --> F["Network, database, application"]
    F -. "Requests and responses" .-> A
~~~

This is a **relationship map**, not a mandatory linear sequence: a program might not use a network; a theoretical problem might not need a web application. While learning, we constantly move from concrete examples back to principles and from principles back into systems.

| Knowledge Area | Question to Answer | Example in Library App |
| --- | --- | --- |
| Computational thinking | How to decompose and simplify the problem? | Separate lookup, borrow/return, member management |
| Logic and discrete math | What are correctness conditions and relations? | Cannot borrow a book already loaned to someone else |
| Information representation | How does data become bits, bytes, and data types? | Book codes, Unicode strings, statuses |
| Algorithms | What are the concrete solution steps? | Searching, filtering, and sorting books |
| Data structures | How to store info for efficient operations? | Lists, code sets, lookup tables |
| Programming and testing | How to implement and verify the solution? | Handler functions, edge cases, error reporting |
| Systems | How does the program run, persist, and communicate? | Processes, HTTP, SQL, files |
| Specializations | What needs optimization or scaling? | Security, distributed systems, data, AI |

**Computer science** focuses on computational principles and models. **Software engineering** applies principles and practices to build, operate, and maintain software for real needs. **Programming** is the activity of expressing solutions in a concrete language; it is essential, yet does not span the entire discipline.

## 3. Computational Thinking: Starting from the Problem

### 3.1. Four Foundational Operations

- **Decomposition:** breaking a large problem into parts that can be understood and verified independently, such as authentication, lookup, status checking, and saving loans.
- **Pattern recognition:** spotting structurally similar problems; checking book availability and checking seat availability both involve resource allocation.
- **Abstraction:** keeping only details relevant to the current goal; searching by book code does not require cover images yet.
- **Algorithm design:** creating a finite, unambiguous procedure turning valid inputs into desired outputs.

If the model is wrong, a fast algorithm still solves the wrong problem. If the model is right yet cost is ignored, a solution may run fine on ten records and crawl on one million.

### 3.2. Writing an Input/Output Contract

Example: **deduplicate book codes while preserving first-appearance order**.

- **Input:** a list of book codes as strings, possibly empty or containing duplicates.
- **Output:** a list containing each code exactly once, in order of first appearance.
- **Precondition:** every element is a string usable in a set.
- **Postcondition:** no foreign codes, no duplicates; order of first appearance is preserved.

~~~python
def unique_in_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


assert unique_in_order(["CS01", "DB02", "CS01", "OS03"]) == [
    "CS01", "DB02", "OS03"
]
assert unique_in_order([]) == []
~~~

**Why is it correct?** After processing k elements, the loop invariant is: *result contains exactly the distinct codes from the first k elements in order of first appearance; seen contains that same set of codes*. Initially the invariant holds because both structures are empty. Each step adds only unseen codes to both, preserving the invariant. Upon termination, the postcondition holds.

**Cost:** if hash-table lookup/insertion takes constant average time, average time is **O(n)** for n codes; worst-case auxiliary memory is **O(n)**. Adversarial hash collisions can be slower, so O(n) here is an average-case conclusion under assumptions. Scanning the result list linearly instead of keeping `seen` would make worst-case cost **O(n²)**.

Test empty lists, single-element lists, all identical elements, all distinct elements, Unicode codes, and empty strings. Finite testing catches bugs; proving correctness for all inputs requires reasoning about invariants and preconditions.

### 3.3. From Requirements to a Trustworthy Solution

Before writing code, specify **what valid data is, what right output is, which assumptions apply, and which edge cases could break the solution**. After running tests, re-read the requirement: a deduplicating function that scrambles order can still "run cleanly" while failing the spec.

## 4. Information Representation: Bits, Bytes, and Data Types

Computers process physical states modeled as **bits** 0 and 1. A **byte** typically has 8 bits; n bits form **2^n** bit patterns. Bit sequences themselves carry no fixed meaning: the same 8 bits can represent an integer, part of text, a color, or status flags depending on interpretation.

### 4.1. Binary and Finite Ranges

Decimal 13 is **1101** in binary because 13 = 8 + 4 + 1. With 8 unsigned bits there are 256 values from 0 to 255. With 8-bit signed integers using **two's complement**, the range is −128 to 127; −3 is represented as **11111101**.

An addition exceeding a data type's range can cause **overflow**; languages and runtimes may raise errors, wrap modulo, or promote to wider types. Never assume all languages handle overflow identically. Standard Python integers grow with available memory, whereas fixed-width binary types, protocols, and databases have strict limits.

### 4.2. Unicode Text and UTF-8 Encoding

**Unicode** defines code points for characters. **UTF-8** encodes those code points into variable-length byte sequences. Consequently, stored byte count, code-point count, and human-perceived character count can differ. Two identical-looking strings can use precomposed Unicode or combining diacritic forms; text matching may need Unicode normalization and purpose-fit comparison rules.

Arbitrarily slicing inside the bytes of a multi-byte UTF-8 character produces an undecodable string. This is a clear consequence of confusing **storage units** with **semantic units**.

### 4.3. Floating-Point Numbers Are Approximate Representations

Many real-number types use binary floating point (commonly IEEE 754). Decimal 0.1 has no finite binary representation; hence:

~~~python
print(0.1 + 0.2 == 0.3)  # False with standard Python float
~~~

Comparing scientific calculations may require justified tolerances. For currency, consider storing integers in the smallest unit or decimal types with explicit rounding rules. An arbitrary epsilon never replaces business precision requirements.

### 4.4. Representing Structured Data

A book record can be a program object, a database row, or a JSON message:

~~~json
{
  "code": "CS01",
  "title": "Nhập môn khoa học máy tính",
  "available": true
}
~~~

JSON is an interchange format; it does not automatically guarantee valid data. Required fields, types, value domains, null semantics, versioning rules, and handling of untrusted input still must be defined. Data structures carry meaning only when we know **what each value represents and what rules must hold**.

## 5. Prerequisites: Math, Logic, and Programming

You do not need to master all advanced mathematics before starting computer science. **Discrete math, logic, functions, and proof skills** become useful very early. Probability, linear algebra, and calculus matter more when pursuing areas like machine learning, graphics, or numerical optimization.

| Foundation | Topics to Master | Applications |
| --- | --- | --- |
| Basic algebra | Variables, functions, exponents, logarithms, inequalities | Modeling size n, cost growth rates |
| Propositional logic | AND, OR, NOT, implication, truth tables | Writing conditions, analyzing correctness |
| Sets and relations | Elements, subsets, union/intersection, mappings | Data organization, keys, relationships |
| Counting techniques | Sum/product rules, combinations, permutations | Counting outcomes, estimating state spaces |
| Graphs | Vertices, edges, paths, cycles | Networks, routing, task dependencies |
| Proofs | Counterexamples, induction, loop invariants | Explaining why algorithms are correct |
| Probability and statistics | Events, expectation, distributions, sampling | Data analytics, ML, empirical testing |
| Linear algebra | Vectors, matrices, transformations | Graphics, ML, simulation |
| Calculus and optimization | Derivatives, gradients, extrema | Numerical optimization, deep learning, computational physics |

### 5.1. Logic, Quantifiers, and Counterexamples

Let P(x) mean "book x can be borrowed."

- **∀x, P(x)**: every book in the domain can be borrowed.
- **∃x, P(x)**: at least one book can be borrowed.
- **¬∀x, P(x)** is equivalent to **∃x, ¬P(x)**: at least one book cannot be borrowed.

Saying "not every book can be borrowed" is **not** equivalent to "no book can be borrowed." A single counterexample suffices to refute a universal claim.

De Morgan's two laws often help transform conditions:

- ¬(A ∧ B) = ¬A ∨ ¬B.
- ¬(A ∨ B) = ¬A ∧ ¬B.

Do not assume every system uses strictly two-valued true/false logic: in SQL, **NULL** participates in three-valued logic, so expressions involving NULL must be understood under SQL semantics.

### 5.2. Graphs Are the Language of Relationships

A graph G = (V, E) consists of vertex set V and edge set E. If each vertex is a course, a directed edge A → B can represent "should know A before studying B." The same structure can model computer networks, social networks, routes, or task ordering. Graphs can be directed/undirected and weighted/unweighted; therefore "best path" must be defined as fewest edges, least time, or lowest cost before choosing an algorithm.

### 5.3. Picking One Primary Language for Practice

Python, Java, JavaScript, C#, C++, or another general-purpose language can all serve to learn fundamentals. Early on, pick **one language** and learn it thoroughly enough:

1. Variables, data types, expressions, branching, and loops.
2. Functions, parameters, return values, variable scope, and error handling.
3. Lists, sets, key–value maps, and iteration.
4. File/data I/O, using libraries, modularizing code.
5. Writing tests, using a debugger, reading tracebacks, inspecting state.
6. Understanding data mutability, references/values, and memory model at the level of the chosen language.

Later, learning a second language should aim at comparing **type systems, execution models, memory management, and libraries**, rather than just collecting syntax.

## 6. Algorithms, Data Structures, and Complexity

An algorithm is a problem-solving procedure; a data structure organizes information to perform required operations. No single structure is optimal for every purpose. For instance, using a hash table to look up by code is usually faster than scanning a list, yet requires extra memory and update management.

### 6.1. Understanding Big-O in Context

Notation **O(f(n))** describes an *asymptotic upper bound* on a cost function. **Ω(f(n))** is a lower bound, and **Θ(f(n))** is a tight asymptotic bound. In introductory lessons, an "O(n) algorithm" usually refers to growth rate in n; however, a complete statement must specify **what n denotes, which operation is counted, and which case is analyzed** (worst, average, or best).

| Cost Form | Intuition | Common Examples |
| --- | --- | --- |
| O(1) | Does not grow with n in the model | Reading an array element by index |
| O(log n) | Each step shrinks remaining range significantly | Binary search |
| O(n) | Inspects n elements sequentially | Summing a list |
| O(n log n) | Splits problem across multiple levels | Merge sort |
| O(n²) | Inspects many pairs among n elements | Two nested loops |
| O(2^n) | Examines exponentially growing cases | Enumerating all subsets |

When n = 1,000,000, n² corresponds to roughly 10^12 pairs, showing a massive growth gap. This is purely **operation counting in a model**, not a prediction of real runtime. Actual time depends on hidden constants, language, CPU, cache, I/O, and data distribution. O(1) also does not mean "takes literally one machine instruction."

Beyond time, **memory cost** must be evaluated. A lookup method adding an index structure can reduce time while raising memory or update costs. When analyzing, clarify whether input/output space is included or only auxiliary space.

### 6.2. Core Data Structures

| Structure | Strengths | Limits, Trade-offs |
| --- | --- | --- |
| Array / array-backed list | Indexed access, sequential traversal | Inserting/deleting in the middle requires shifting elements |
| Hash set | Membership checking | Fast average lookup; worst case can degrade |
| Hash map / dictionary | Key-to-value mapping | Uses memory, requires hashable keys, collision handling |
| Stack | Last-in, first-out (LIFO) | Backtracking, recursion, expression parsing |
| Queue | First-in, first-out (FIFO) | Task processing, BFS traversal |
| Tree | Hierarchical, ordered search | Depends on tree shape and balancing |
| Graph | Many-to-many relationships | Algorithms depend on direction, weights, and cycles |

Exact complexity depends on implementation. For example, appending to a dynamic array takes **O(1) amortized** time, though an occasional reallocation costs O(n).

### 6.3. Binary Search and Preconditions

Suppose a list of integers is sorted in **non-decreasing** order. The function below returns an index holding `target`, or −1 if not found:

~~~python
def binary_search(values: list[int], target: int) -> int:
    left, right = 0, len(values)  # interval [left, right)

    while left < right:
        mid = left + (right - left) // 2
        if values[mid] < target:
            left = mid + 1
        elif values[mid] > target:
            right = mid
        else:
            return mid
    return -1


assert binary_search([2, 4, 4, 9, 12], 9) == 3
assert binary_search([2, 4, 4, 9, 12], 7) == -1
~~~

Each step eliminates roughly half the search space; time is **O(log n)**, auxiliary memory **O(1)**. With duplicates, the function returns *some* matching index, not necessarily the first.

**Invariant:** if `target` is in the sequence and has not yet been returned, a position containing `target` remains in the half-open interval `[left, right)`. If the data is not sorted under the comparison relation, the invariant has no basis. Thus, **preconditions are part of correctness**.

### 6.4. Common Problem-Solving Strategies

- **Iterate and accumulate:** filtering, summing, counting, grouping.
- **Divide and conquer:** split into subproblems and merge solutions, like merge sort.
- **Greedy:** pick locally best steps; globally optimal only with a valid proof.
- **Dynamic programming:** store overlapping subproblem results for reuse.
- **Graph traversal:** DFS/BFS; weighted shortest paths require algorithms matching edge constraints.
- **Randomization and approximation:** useful when balancing cost, probability, and error margins.

The first goal is explaining **why a data and algorithm choice fits the problem**, rather than memorizing algorithm names.

## 7. How Does a Program Actually Run on a Machine?

Source code is typically compiled, interpreted, executed on a virtual machine, or handled by a hybrid mechanism. The **CPU** executes instructions; **RAM** holds active data; the **operating system** provides processes, files, sockets, and device management.

~~~mermaid
flowchart LR
    A["Source code"] --> B["Compiler / runtime"]
    B --> C["Process"]
    C --> D["CPU and RAM"]
    C --> E["OS services"]
    E --> F["Files and storage"]
    E --> G["Network and devices"]
~~~

This diagram is an introductory model: optimizing compilers, virtual memory, caches, and VMs can add further layers.

### 7.1. CPU, RAM, Cache, and Storage

- **CPU** contains resources like registers, control units, and arithmetic logic units; multiple cores can execute in parallel when conditions permit.
- **RAM** holds code and data of running processes; caches and memory locality strongly impact performance.
- **Persistent storage** such as SSDs/HDDs retains data across normal reboots; safe writes still require accounting for buffers, power loss, and hardware faults.
- **Virtual memory** helps the OS manage and protect process address spaces; it does not mean memory is infinite.

Scanning an array whose elements sit contiguously in memory utilizes cache better than chasing scattered objects, even though both are O(n). This explains why **asymptotic analysis and real measurements complement each other**.

### 7.2. Process, Thread, Concurrency, and Parallelism

A **process** is an execution environment with managed resources and address space. A **thread** is an execution stream within a process; threads in the same process typically share memory. **Concurrency** means multiple tasks overlap in progress; **parallelism** means they physically execute simultaneously on separate processing resources.

When two threads mutate shared data without coordination, a **race condition** makes results depend on execution order. Locks, atomic operations, message queues, or immutable data can help coordinate; misused locks can also cause deadlocks. A task waiting on network I/O need not occupy the CPU continuously, because the OS and runtime can schedule other tasks.

## 8. From Programs to Networks and Databases

A library lookup request from a browser can follow this flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser
    participant S as Server
    participant D as Database
    U->>C: Enter keyword
    C->>S: HTTPS request
    S->>D: Parameterized query
    D-->>S: Matching records
    S-->>C: Result
    C-->>U: Display list
~~~

Real systems may add DNS, load balancers, caches, authentication, and encryption; the diagram intentionally simplifies to highlight each component's role.

### 8.1. Minimal Networking Concepts

- **IP** handles addressing and packet routing; **DNS** resolves domain names into connection information.
- **TCP** provides a reliable, ordered byte stream within a connection; **UDP** provides datagrams with a different guarantee model.
- **HTTP** describes application-layer requests and responses; **TLS** protects channel confidentiality/integrity and supports endpoint authentication.
- HTTP/1.1 and HTTP/2 typically run over TCP; **HTTP/3 runs over QUIC/UDP**.
- Latency, dropped connections, and **partial failures** directly impact applications. A server may process an action successfully while the response is lost before reaching the user.

Therefore, **sending a request once** does not guarantee the business action **executes exactly once**. For book borrowing, the design must account for duplicate requests, retries, data constraints, request IDs, and **idempotency** where appropriate.

### 8.2. Relational Databases and Transactions

Relational databases organize data using tables, rows, columns, keys, and constraints. SQLite-compatible SQL example:

~~~sql
CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('available', 'borrowed'))
);

SELECT code, title
FROM books
WHERE status = 'available'
ORDER BY title;
~~~

**UNIQUE** protects code uniqueness; **CHECK** restricts valid statuses. **Indexes** can speed up certain queries while adding storage and update overhead; query patterns, statistics, and execution plans should be examined.

**Transactions** group operations into units with ACID guarantees according to the DBMS and configuration. When borrowing, updating book status and creating a loan record must stay consistent; if an operation fails, rollback or corresponding handling is needed. Under concurrent access, isolation levels, update conditions, and constraints determine whether two requests can borrow the same book. Reading state and updating later in two separate steps is insufficient.

Never concatenate raw user input directly into SQL strings. **Parameterized queries** separate data from command syntax. Access permissions, backups, recovery, and monitoring are also required.

### 8.3. Information Security Is a Cross-Cutting Requirement

Data from forms, APIs, networks, and files can be malformed or deliberately crafted. Input must be validated against business rules, permissions enforced on the server, account privileges limited, secrets protected, and transport encrypted. Never store passwords in plaintext; use a dedicated password-hashing algorithm with proper configuration, such as Argon2id, rather than a general-purpose hash function.

Reliability and privacy must be considered across data models, APIs, operating systems, and business logic, not just in the UI.

## 9. Tools and Practice Habits

The goal is not learning every tool at once, but mastering the loop **write → run → test → observe → fix → explain**.

| Tool / Skill | What You Should Be Able to Do Yourself |
| --- | --- |
| Terminal, file system | Run programs, understand paths and error messages |
| IDE or editor | Set breakpoints, inspect variables, find call sites |
| Git | View diffs, create commits, read history, preserve changes |
| Technical documentation | Look up API specs, distinguish examples from official guarantees |
| Testing | Normal cases, edge cases, error cases; unit tests and integration tests |
| Debugging | Reproduce, isolate, inspect state, test hypotheses |
| Benchmarking | Design suitable test data, measure multiple runs, identify bottlenecks |
| Communication | Write a README covering requirements, how to run, limits, design decisions |

A useful debugging process: **(1)** reproduce the bug with minimal input; **(2)** write down expected vs. actual output; **(3)** inspect control flow and data to isolate the cause; **(4)** fix the root cause and rerun relevant tests. A "book not found" bug can stem from Unicode normalization, filter logic, missing data, SQL queries, or network services; check layer by layer.

## 10. Specialization Paths: Moving from Questions to Choices

The following fields **are not strictly isolated branches**. Someone building distributed systems still needs algorithms, databases, networks, and security; someone working in AI still needs programming, data processing, and testing. The guide focuses on core questions, complementary foundations, and an observable starter project.

| Path | Core Questions | Strengthen Further | Starter Project |
| --- | --- | --- | --- |
| Algorithms & theory of computation | Which problems are solvable, which solutions are right, and at what cost? | Discrete math, proofs, graphs, complexity | Compare pathfinding across graph types |
| Programming languages, compilers | How is source code parsed, checked, and turned into behavior? | Recursion, syntax trees, logic, type systems, machine architecture | Small expression parser and interpreter |
| Operating systems & systems | How are CPU, memory, I/O, processes, and faults managed? | C/C++, data structures, architecture, concurrency | Task scheduler simulation and I/O measurement |
| Networking & distributed systems | How do machines coordinate under latency, drops, and partial failures? | OS, HTTP, TCP/IP, consistency, basic probability | API with retries and duplicate-request control |
| Backend & databases | How is business logic stored, queried, and updated consistently? | SQL, transactions, data structures, HTTP, testing | Library management service backed by a database |
| Data engineering | How to ingest, transform, and ensure data quality at scale? | SQL, programming, statistics, systems | Data ingestion pipeline with validation |
| Information security | Where are trust boundaries, vulnerabilities, and defenses? | OS, networking, programming, basic cryptography | App with authorization and input validation |
| AI & machine learning | How to learn patterns from data and evaluate error and generalization? | Probability, statistics, linear algebra, calculus, Python | Classification model with separate evaluation set |
| Graphics, games & simulation | How are visuals and motion represented and transformed? | Geometry, matrices, vectors, algorithms, performance | 2D motion simulation |
| Human–computer interaction (HCI) | Is the interface usable, accessible, and effective? | UI programming, user research, statistics | Book search prototype with user evaluation |
| Embedded systems & robotics | How does software operate under time and resource constraints? | Machine architecture, C/C++, electronics, concurrency | Sensor reader with fault handling |

### 10.1. Choosing a Path by the Questions You Enjoy

- If you often ask **"why is this algorithm correct and can it be faster?"**, explore proofs, discrete math, algorithms, and theory of computation.
- If you enjoy **"why does a program slow down or break under heavy load?"**, study OS, memory, networking, performance, and distributed systems.
- If you like **"how do we store and process business state reliably?"**, build skills in backend, data modeling, and transactions.
- If you like **"what can data help predict?"**, study probability, statistics, linear algebra, model evaluation, and AI.
- If you like **"how do real users interact with a product?"**, try HCI, UI design, and accessibility.
- If you like **"how does software control physical devices?"**, pursue embedded systems, robotics, and simulation.

You do not need to pick one field for your entire career at the start. Try **a small project** and evaluate yourself: do you enjoy the problems, tools, evidence, and style of thinking characteristic of that field?

### 10.2. Preparing Knowledge by Dependency Relationships

A sensible approach is learning prerequisites **to the depth actually needed** before advancing. For example: before studying concurrent transaction processing, understand logical conditions, state, SQL, and processes; before distributed networking, understand HTTP, latency, and network errors; before evaluating AI models, understand data splitting and statistics.

A simplified prerequisite graph example:

~~~mermaid
flowchart LR
    A["Logic & programming"] --> B["Algorithms & data structures"]
    A --> C["OS & memory"]
    B --> D["Databases"]
    C --> E["Networking"]
    D --> F["Backend & transactions"]
    E --> F
    E --> G["Distributed systems"]
    F --> G
    B --> H["Statistics & data processing"]
    H --> I["AI / machine learning"]
~~~

The diagram does not replace formal curricula: many topics can be learned in parallel or through hands-on examples. What matters is **knowing what you are assuming you already understand** when moving to harder topics.

## 11. Competency-Based Practice Roadmap

The table below presents **six phases**, usable as a reference for roughly 12 weeks of steady study. This is only a sample schedule; actual pace depends on starting background, complexity, and practice hours. The gate to advance is **an artifact you can explain and test**, not the number of days spent studying.

| Phase | Focus | Evidence of Mastery |
| --- | --- | --- |
| 1. Weeks 1–2 | Computational thinking, variables, functions, loops, terminal, Git | CLI program with an input/output contract |
| 2. Weeks 3–4 | Bits, Unicode, data types, logic, sets, testing | Data processor with normal and boundary tests |
| 3. Weeks 5–6 | Data structures, search, sort, Big-O, invariants | Two solutions to the same problem with trade-off analysis |
| 4. Weeks 7–8 | Processes, memory, files, HTTP, basic SQL | Application using persistent storage |
| 5. Weeks 9–10 | Integration, APIs, errors, permissions, integration testing | Mini project with test suite and runbook docs |
| 6. Weeks 11–12 | Explore one specialization and strengthen prerequisites | Extension explaining design decisions |

### 11.1. Thread-Through Project: Mini Library

Keeping one problem across multiple stages lets learners see how layers of knowledge interact.

**Version 1 — in memory.** Manage a list of books, add books, look up codes, list borrowable books. Enforce unique codes. Write tests for empty lists, duplicate codes, missing codes, and accented titles.

**Version 2 — data structures and measurement.** Compare linear search in a list with dictionary lookup by code. Generate datasets of varying sizes, measure in the same environment, and explain differences between measurements and Big-O analysis.

**Version 3 — persistent storage.** Migrate to SQLite or a suitable relational DBMS. Use unique keys, a loans table, transactions, and business constraints. Analyze the scenario where two requests try to borrow the same book.

**Version 4 — network service.** Build APIs for search, borrow, and return. Handle invalid inputs, access permissions, HTTP status codes, database unavailability, and lost responses. Test retrying requests to understand idempotency.

**Version 5 — specialization exploration.** Pick one task: improve search, load test, analyze borrowing history, review a threat model, or prototype a more usable UI.

Example **acceptance criteria** for borrowing: if a book exists and is available, a valid request creates a loan and updates status; if already borrowed, the request must not create a new loan; if saving fails, the system must not report success while data is inconsistent. Upholding these conditions under concurrency requires transactions, constraints, and proper conditional updates, not just an `if` statement check.

### 11.2. Learning Loop That Turns Knowledge into Capability

1. **Ask a question:** is dictionary lookup faster than list lookup for book codes, and under what conditions?
2. **Predict:** state a hypothesis about time, memory, and data.
3. **Implement:** write both solutions on small data verifiable by hand.
4. **Verify:** test boundary cases, verify correctness, then run controlled benchmarks if needed.
5. **Explain:** document assumptions, results, limits, and when one approach wins.

This loop shifts you from **knowing terminology** to **explaining and defending engineering choices with reasons**.

## 12. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| “Knowing many languages means being good at CS.” | The core is modeling, logic, algorithms, data, and how systems operate. |
| “Lower Big-O always runs faster.” | Big-O describes asymptotic growth under assumptions; constants, n size, cache, and I/O still matter. |
| “Passing a few examples proves an algorithm right.” | Finite testing uncovers bugs; proof requires reasoning over all valid inputs. |
| “One character always takes one byte.” | UTF-8 uses variable lengths; display characters and code points also do not always map one-to-one. |
| “Floating-point math is always exact.” | Many decimal values are represented only approximately in binary floating point. |
| “Using a database automatically prevents race bugs.” | Proper transactions, isolation levels, and constraints must still be designed. |
| “Sending one network request means the action runs once.” | Networks can drop responses; apps must handle retries and duplicate requests. |
| “App developers don’t need OS or networking.” | Bugs, latency, security issues, and performance problems often arise at layer boundaries. |
| “You must finish all advanced math before coding.” | Learn foundational math serving the current problem, then deepen along your chosen track. |

## 13. Self-Check Questions and Guided Answers

**1. Why can’t the bit sequence 01000001 be declared the letter A unconditionally?**  
Because an interpretation convention is required: in ASCII/UTF-8 it maps to Latin letter A, yet it can also be the number 65 or part of other data.

**2. Where does binary search get its speed, and when does it fail?**  
It eliminates roughly half the range each step, yielding O(log n); it can fail if the data is unsorted or the comparison relation is inconsistent.

**3. Write an invariant for `unique_in_order`.**  
After k iterations, `result` contains the distinct codes in the first k elements in order of first appearance; `seen` holds that same set of codes.

**4. Why can O(n) still be slow when processing millions of records?**  
Actual bottlenecks must be checked: CPU, cache, memory allocation, I/O, queries, and networking. Big-O does not capture all constants and system characteristics.

**5. Two people borrow the same book: why can reading state then writing fail?**  
Both requests can read the old state before either updates; transactions, conditional updates, or proper coordination mechanisms are needed.

**6. To pursue AI, which foundations should you keep and what should you add?**  
Keep programming, data, algorithms, data structures, and testing; add probability, statistics, linear algebra, calculus, and model evaluation.

**7. What does it mean to be concurrent without necessarily being parallel?**  
An asynchronous program can interleave handling multiple requests while waiting on I/O; parallelism requires tasks to physically execute simultaneously on distinct processing resources.

**Integrative exercise:** Pick a familiar system such as course registration, ticket booking, or expense tracking. Trace one operation from input through algorithms to storage. Name one business invariant, two boundary cases, one data structure, one potential network failure point, and one specialization path that could improve the system. If you can explain those links, you have achieved the core goal of this lesson.

## 14. Connecting Foundations to Advanced Study

A strong computer science foundation is measured not by memorized terms, but by the ability to **formulate problems precisely, pick fitting representations, build correct algorithms, evaluate costs, and explain how solutions operate on real systems**. Computational thinking, logic, data, and complexity serve as a shared language across specializations; operating systems, networks, and databases reveal how those ideas confront finite memory, failures, and concurrent access.

When you can explain a problem from requirements down to program code and underlying runtime layers, you have a solid basis to pick a specialization according to **questions you want to answer** and **products you want to build**, while staying ready to learn new technologies as contexts evolve.
