# What Computer Science Studies: Information, Computation, and Systems

> **Chapter: Overview of the Discipline**  
> **Focus:** Understand the subject matter of computer science, how information is represented, how computation is designed and evaluated, and how hardware and software components coordinate to solve a real-world problem.

Suppose you open a library application, type book code `000127`, and press **Search**. In an instant, the application displays the book title, author, and number of copies still available to borrow. That seemingly simple task raises several questions:

- How are a book code, a line of Vietnamese text, or a count of books represented as data inside a machine?
- How does the program find the right book among millions of records? Is there a faster way to search?
- How does a request travel from a phone to a server, query data, and return to the screen safely and consistently?

These three groups of questions lead to the three pillars of computer science: **information**, **computation**, and **systems**. They are tightly interconnected: to compute, we must represent data; for a computation to be useful, we must organize it to run within a real system.

## 1. What Is Computer Science About?

**Computer science** studies what can be represented, processed, and automated through computation; it studies methods for constructing algorithms, their limits, as well as the principles for organizing execution systems. The subject of the discipline is not just the physical computer. An algorithm can be described in natural language, diagrams, mathematical formulas, or source code before it is ever run on a machine.

The journey from a need to a result can be envisioned as follows:

```mermaid
flowchart LR
    A["Real-world problem"] --> B["Model and data"]
    B --> C["Algorithm"]
    C --> D["Program"]
    D --> E["Execution system"]
    E --> F["Result and impact"]
    F -. "Evaluate, adjust" .-> A
```

At each stage, the question to answer is different:

| Perspective | Core Question | Example in the Library Application |
| --- | --- | --- |
| **Information** | How are objects and the meaning of data encoded? | Code `000127` must keep all six characters, including leading zeros. |
| **Computation** | Is there a clear procedure that turns input into the right output? | Find the record whose book code matches the request. |
| **System** | Where does the procedure run, what resources does it use, and how do components coordinate? | The browser sends a request to the server; the server queries the database. |
| **Evaluation** | Is the result correct, fast enough, secure, and fit for the need? | Accurate lookup, timely response, and no exposure of borrower information. |

Computer science connects with mathematics, computer engineering, software engineering, and information technology. The boundaries between these fields can overlap: computer science emphasizes principles, models, algorithms, and computability; software engineering focuses on processes for building and maintaining reliable products; computer engineering goes deep into hardware and the hardware–software interface; information technology typically focuses on deploying and operating technology to serve organizations. **Knowing how to use a computer or write a program is an important skill, but it does not encompass all of computer science.**

## 2. Information: From Real-World Meaning to Bits in a Machine

### 2.1. Distinguishing Things, Data, and Information

A book has many attributes: an identifier, title, author, publication year, and borrowing status. A program does not directly store "the real-world book"; it stores a **data model** of the book.

Example of a record:

```json
{
  "ma_sach": "000127",
  "tieu_de": "Nhập môn thuật toán",
  "tac_gia": "Nguyễn An",
  "so_ban_con": 2,
  "cho_muon": true
}
```

Here, the stored characters and numbers are **data**. When placed in the context that `so_ban_con = 2` denotes the number of copies currently available to borrow, that data provides **information**. Without clearly defining whether "remaining" means total copies in storage or unborrowed copies, two people could interpret the same value in two different ways.

A useful representation must specify both **value** and **semantics**: field name, unit, data type, value domain, and validity rules. For example:

| Field | Appropriate Data Type | Meaning and Constraints |
| --- | --- | --- |
| `ma_sach` | Character string (*string*) | Identifier; `"000127"` differs from `"127"` if the system specifies a fixed six-character code. |
| `tieu_de` | Unicode string | The book title may contain Vietnamese diacritics and multiple writing systems. |
| `so_ban_con` | Non-negative integer | Counts available copies; does not accept `-3` or `1.5`. |
| `cho_muon` | Logical value (*Boolean*) | `true` or `false` according to library policy. |

Choosing a data type is a choice about **meaning** before it is a technical choice. If the book code is changed to an integer, conversion can lose leading zeros; if a floating-point number is used for book count, the program could accept a meaningless state.

### 2.2. Why Can Everything Be Encoded with Bits?

Conventional digital computers store and process binary states. A **bit** has two values, `0` or `1`; a **byte** usually consists of 8 bits. With `n` bits, there are at most `2^n` distinct bit configurations. For example, 4 bits represent 16 patterns from `0000` to `1111`. These patterns **do not carry inherent meaning on their own**: designers must agree on how to interpret them.

The positive integer 13 can be written in binary as `1101` because:

```text
13 = 1×8 + 1×4 + 0×2 + 1×1
   = 1101 (base 2)
```

For text, a machine needs a **character encoding**. Unicode assigns code points to characters, while UTF-8 defines how to encode code points into byte sequences. Thanks to that, machines can store and transmit Vietnamese text such as “thuật toán”. One displayed character does not necessarily correspond to exactly one byte or one Unicode code point; therefore, counting bytes, counting code points, and counting user-perceived characters are three problems that can differ.

Images are described by pixel samples, colors, and possibly compression metadata; audio can be sampled into numeric values; timestamps, locations, and relationships between entities can also be encoded in defined structures. **Representation is the bridge between the real world and computational operations.**

### 2.3. Representation Always Entails Conventions and Limits

Not every data type can store every value accurately:

- **Integers:** if a finite number of bits is used, the representable value range is also finite; exceeding the range can cause integer overflow depending on the language and environment.
- **Floating-point numbers:** many decimal fractions, such as `0.1`, do not have an exact finite binary representation in common floating-point types. Consequently, comparing computational results sometimes requires a tolerance; financial calculations may use an exact decimal type as required.
- **Text:** two visually identical strings can have different sequences of Unicode code points. Searching or comparing Vietnamese names may require appropriate normalization and collation rules.
- **Dates and times:** a value like `09:00` lacks date and time-zone context; the same absolute point in time can display differently across time zones.
- **Missing values:** `null` or "unknown" differs from the number `0`; an unentered field does not mean a quantity of zero.

Every encoding has a cost. **Lossless** compression allows exact recovery of the original data; **lossy** compression trades away part of the information to reduce size according to the usage goal. Character encoding, compression, cryptographic encryption (*encryption*), and hashing (*hashing*) are different concepts serving different purposes; they should not be used as synonyms.

### 2.4. Good Data Must Be Paired with Validation Rules

Suppose a library enters the remaining copy count as `-1`. A machine can easily store `-1` if the data type permits, but that state violates business rules. Therefore, alongside data types, there must be **data invariants**, such as:

```text
so_ban_con >= 0
ma_sach is unique for each book title according to the identification rule
allow borrowing only when cho_muon = true and so_ban_con > 0
```

A computer does not inherently understand what is "reasonable" in a problem. Humans must express that as checkable conditions.

## 3. Computation: Precisely Describing How Input Turns into Output

### 3.1. Problem, Algorithm, and Program

A **computational problem** describes the set of inputs, the desired outputs, and the conditions that must be satisfied. An **algorithm** is a procedure of well-defined steps to solve a class of instances of the problem. A **program** is an implementation of that procedure in a specific programming language and execution environment.

For the problem of finding a book by code:

- **Input:** a list of records and the target code.
- **Output:** the matching record or a not-found notification.
- **Correctness condition:** return only a record whose code equals the exact input code; if no matching record exists, return the not-found status.
- **Assumptions:** book codes are unique and the input data conforms to the specified structure.

A simple algorithm is **linear search**: inspect each record in order until the target code is encountered or the end of the list is reached.

```text
ALGORITHM FIND_BOOK(list, target_code)
    FOR each book IN list
        IF book.code = target_code
            RETURN book
    RETURN not_found
```

Implemented in Python:

```python
def tim_sach_theo_ma(danh_sach, ma_can_tim):
    for sach in danh_sach:
        if sach["ma_sach"] == ma_can_tim:
            return sach
    return None


sach = [
    {"ma_sach": "000126", "tieu_de": "Nhập môn lập trình"},
    {"ma_sach": "000127", "tieu_de": "Nhập môn thuật toán"},
    {"ma_sach": "000128", "tieu_de": "Cơ sở dữ liệu"},
]

ket_qua = tim_sach_theo_ma(sach, "000127")
print(ket_qua["tieu_de"] if ket_qua is not None else "Không tìm thấy")
# Output: Nhập môn thuật toán
```

The code shows **how to do it**, but the reason it is correct still needs explanation. Before each iteration, every inspected record has a code different from the target code; if a matching record is found, we return the answer; if all records have been checked without a match, concluding "not found" is correct under the data assumptions. Reasoning based on a property preserved across every iteration is called a **loop invariant**.

Algorithms are usually expected to have clear execution steps and to terminate on valid inputs. In practice, there are also continuously running programs, such as a server waiting for requests; that does not take away the ability to specify and verify each task the program handles.

### 3.2. Logic Is the Foundation of Decisions

A machine does not "guess" whether a book can be borrowed. Rules are expressed through logical propositions:

```text
duoc_muon = cho_muon AND (so_ban_con > 0)
```

| `cho_muon` | `so_ban_con > 0` | `duoc_muon` |
| --- | --- | --- |
| `false` | `false` | `false` |
| `false` | `true` | `false` |
| `true` | `false` | `false` |
| `true` | `true` | `true` |

The operators `AND`, `OR`, `NOT`, comparisons, and conditional branches form the foundation for validation, authorization, and algorithms. When multiple conditions interact, truth tables, edge cases, and logical reasoning help avoid missing cases.

### 3.3. One Problem Can Have Many Algorithms

Linear search is easy to implement and works on unsorted lists. However, if there are one million records, the worst case requires checking up to one million elements. On a list **already sorted by code**, binary search can eliminate roughly half of the search space after each step.

| Method | Precondition | Steps in Terms of `n` in the Stated Case | Trade-offs |
| --- | --- | --- | --- |
| Linear search | Does not require sorted data | `O(n)` in the worst case | Simple, minimal auxiliary structure. |
| Binary search | Data is sorted and supports efficient middle-element access | `O(log n)` in the worst case | Must maintain order; not equally suited to all storage structures. |
| Hash table (*hash table*) lookup by code | Suitable hash table and hash function | `O(1)` average; can be `O(n)` in the worst case | Uses extra memory; must handle collisions and updates. |

**Big O** notation describes the growth rate of resource usage as input size increases, under the stated model and conditions. `O(n)` means cost grows no faster than linearly in `n` at large scale; `O(log n)` grows logarithmically; `O(1)` does not grow with input size in the model under consideration. Big O by itself does not tell you the runtime in seconds.

For example, `log₂(1,000,000)` is approximately `19.93`, so binary search on a sorted array of one million elements takes about 20 halving steps to narrow down the search range. However, **initial sorting also costs work**, updates can alter order, and database lookups also incur disk access, caching, and network costs. One cannot conclude which method is "best" from a single Big O notation alone.

To evaluate an algorithm, beyond time one must examine **auxiliary memory**, correctness, number of data reads/writes, preparation cost, and query frequency. An algorithm that scans every record once may suffice for a few hundred books but be inefficient when serving millions of lookups.

### 3.4. Data Structures Determine How Operations Work

A **data structure** is a way of organizing data so that required operations become clear and efficient. Choosing a data structure is part of algorithm design.

| Structure | Basic Characteristics | Example |
| --- | --- | --- |
| Array/list (*array/list*) | Stores a sequence of elements; efficient indexed access for arrays | List of currently displayed books. |
| Stack (*stack*) | Last-in, first-out (*LIFO*) | Managing function calls, undo operations. |
| Queue (*queue*) | First-in, first-out (*FIFO*) | Queuing requests to process sequentially. |
| Set (*set*) | Emphasizes non-duplicate values | Set of book codes marked as favorites. |
| Hash table/map (*map/dictionary*) | Associates keys with values for lookup | Mapping a book code to book information. |
| Tree (*tree*) | Hierarchical organization; many variants support ordered search | Directory tree, database indexes. |
| Graph (*graph*) | Describes vertices and relationships between vertices | Lesson link network, routes, user relationships. |

An **abstract data type** describes a set of operations and expected behavior, for example a "queue" supporting enqueue at the back and dequeue from the front. Whether to use an array, linked list, or another structure to implement the queue is an implementation decision. This separation lets us reason at the appropriate level before diving into details.

### 3.5. Not Every Problem Has a Perfect Computational Solution

Computer science also studies **computability**: which problems have an algorithm that solves them in a defined model? There are general problems proven impossible to solve with an algorithm that always terminates and always produces the right answer for every input. The classic example is the **halting problem**: there is no general algorithm that accurately determines for every program and every input whether that program will halt.

Even for problems that are solvable in theory, time or memory costs can still be prohibitively high. Designers may then use approximation algorithms, heuristic approaches (*heuristic*), or randomized algorithms, provided the conditions and guaranteed bounds are clearly stated. **"Computable" and "computable fast enough and accurately enough for the intended use" are two different questions.**

## 4. Computational Thinking: Turning Complex Problems into Tractable Ones

**Computational thinking** is a method of analyzing, modeling, and organizing solutions so they can be described, verified, and automated when appropriate. It is useful even before choosing a programming language.

A practical process typically includes:

1. **Define the problem and constraints.** Does "find a book" mean searching by unique code, by keyword in the title, or recommending related books? Each requirement leads to different results and evaluation criteria.
2. **Decomposition.** Split the feature into receiving input, validating data, searching, checking permissions, displaying results, and recording interactions.
3. **Pattern recognition.** "Find an object by key" appears in inventory management, accounts, orders, tickets, and libraries; we can reuse algorithmic principles.
4. **Abstraction.** In the code-lookup step, only `ma_sach` matters; size or cover color are not needed yet. Keep relevant characteristics and defer details that do not determine the solution.
5. **Design and verification.** Write the algorithm, specify input/output states, check normal cases and edge cases, and measure quality.

These steps are not always executed once in a straight line. When new requirements are discovered, we revisit the data model or algorithm. For example, if book search must tolerate missing Vietnamese diacritics, exact string matching is no longer sufficient; normalization, text indexing, or search result ranking may be needed.

### Correctness Requires a Verifiable Specification

For a book lookup function, scenarios to consider include: an empty list; a code at the first, middle, or last position; a nonexistent code; a code with leading zeros; duplicate codes in data even when rules forbid them. Tests can be written for predefined cases, but finite testing does not prove a program is completely bug-free. Reasoning about invariants and input preconditions increases confidence in the solution.

A specification should also distinguish:

- **Functional requirements:** the system returns the right book for the given code.
- **Non-functional requirements:** responses are fast enough, data is reliable, only authorized users see sensitive information, and the system remains stable as user count grows.

A feature that returns the right answer but takes several minutes under higher load may still fail to meet practical needs.

## 5. Systems: Where Computation Actually Takes Place

An algorithm describes processing logic; a **computer system** provides the environment for that logic to run. A system typically comprises hardware, an operating system, a runtime environment, application programs, data, communication protocols, and human operators.

### 5.1. From Source Code to Executed Instructions

Hardware components have distinct roles:

- **CPU** executes machine instructions, arithmetic/logic operations, and controls execution flow.
- **RAM** holds data and instructions needing fast access; typical RAM contents are not preserved when power is lost.
- **Persistent storage devices** such as SSDs retain files and data across reboots.
- **Network devices** support data exchange between machines.

Source code must be brought into a form the execution environment understands. Depending on the language and tools, there may be compilation to machine code, compilation to intermediate bytecode, interpretation, or a combination with just-in-time (*JIT*) compilation at runtime. Thus, one should not equate every language with a single execution mechanism.

When a program runs, the operating system manages processes, threads, memory, files, access permissions, and devices. For example, when an application requests to read a file, the operating system and file system coordinate with the storage device to serve the request. Programs generally do not control individual hardware circuits directly.

A program can have multiple execution **threads**, and an operating system can interleave multiple processes on finite resources. This introduces concurrency issues: two operations modifying the same data can conflict if not properly coordinated.

### 5.2. From One Click to a Network Request

Let us trace a user looking up code `000127` in a web application:

```mermaid
flowchart TD
    U["User"] --> UI["Browser / UI"]
    UI -->|"HTTPS request"| API["Application service"]
    API -->|"Look up book code"| DB[("Database")]
    DB -->|"Record or not found"| API
    API -->|"Response"| UI
    UI -->|"Display result"| U
```

1. **Interface** receives input and may perform basic format validation before sending the request.
2. **Network** forwards the request to the service. In a typical web connection, the system may resolve the domain name to an IP address, establish a connection, and use HTTPS to protect exchanged content. Transport details depend on the protocol: for instance, HTTP/1.1 and HTTP/2 usually run over TCP, whereas HTTP/3 uses QUIC over UDP.
3. **Server** receives the request through network components and the runtime; the application determines the required action, checks permissions, and prepares the query.
4. **Database** locates the record by code, possibly using an index to reduce the volume of data read.
5. **Server** builds a response in an agreed format, such as JSON, and sends it back to the client.
6. **Interface** parses the returned data and displays the information or a "not found" message.

Along this path, **protocols** define how parties exchange data; **APIs** define how software components request and receive functionality; **databases** manage storage, organization, and querying of data. These concepts solve different problems but must work together consistently.

The diagram above is a minimal model. Real systems may add load balancers, caches, task queues, multiple services, multiple database servers, and monitoring mechanisms. Each component improves the ability to meet certain requirements while adding cost and potential failure points.

### 5.3. Databases: Storing Data Is Not Enough—It Must Be Queried Correctly

In a relational database, a `books` table might have columns `book_id`, `title`, and `available_copies`. Records are identified by a **primary key**, and **constraints** help protect validity. A basic query:

```sql
SELECT book_id, title, available_copies
FROM books
WHERE book_id = '000127';
```

If the database engine maintains a suitable index on `book_id`, the query can avoid scanning the entire table. However, actual execution depends on index type, data statistics, table size, query conditions, and the execution plan chosen by the engine. **Indexes make some reads faster but usually add storage overhead and update cost.**

When a user **borrows** a book, the operation is not read-only. If two users simultaneously see one copy left and both click borrow, a pattern of "read count → subtract 1 in code → write back" can produce inconsistency if transactions are not coordinated. With an appropriate transactional database engine, a conditional update can be expressed as:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = '000127'
  AND available_copies > 0;
```

The application must check **the number of rows actually updated** to know whether borrowing succeeded or copies ran out. In a complete workflow, decrementing the copy count and creating a loan record must sit inside a **transaction** with appropriate consistency and atomicity; if one step fails, all related changes must be handled properly by rule. This illustrates that system correctness depends on both algorithms and mechanisms that coordinate multiple operations.

### 5.4. Actual Runtime Is the Sum of Many Costs

If an in-memory search algorithm performs few comparisons, yet the server must wait for data from storage or wait for a network response, the user-observed latency can still be large. A simple way to view it:

```text
Observed latency ≈ transmission time + wait time
                 + processing time + read/write time
                 + rendering time
```

This is a breakdown model of cost components, not an exact measurement formula for every architecture. Many activities can execute in parallel or overlap. When optimizing a system, you must **measure** to determine whether the bottleneck lies in the algorithm, database, network, memory, or resource contention.

Attributes to evaluate include:

| Attribute | Practical Question |
| --- | --- |
| **Correctness** | Does it return the right book? Can remaining copies go negative under concurrent borrows? |
| **Performance** | What are the response time and request throughput as load increases? |
| **Scalability** | If the library grows 100x, which algorithms, indexes, or infrastructure must change? |
| **Reliability** | If the network drops or a server fails, how does the app handle it and recover? |
| **Security** | Who may view borrowing history? How are requests and stored data protected? |
| **Maintainability** | When borrowing rules change, can code be updated and tested without breaking other features? |

Algorithmic complexity and system performance are related but not identical: a choice favorable in operation count may be unfavorable in disk I/O, RAM usage, or concurrency.

## 6. How Do the Three Pillars Connect?

Consider three versions of the same library feature:

**Version A — searching in a small list.** Data is stored in an array of records; the program performs linear search and displays the result. This approach is suited to learning how to represent data, write loops, check results, and understand `O(n)` cost.

**Version B — searching in a large catalog.** The system uses a database, primary keys, and indexes. Decisions must be made on storing book codes, normalizing text, writing queries, and evaluating access time. Here, data structures, algorithms, and storage organization interact.

**Version C — many users searching and borrowing concurrently.** Beyond search, the system must verify identity and permissions, maintain consistent transactions, handle network failures, log history, and monitor performance. The question shifts from "is one function correct?" to "do multiple coordinating components preserve the rules?"

| Change Scenario | Information Question | Computation Question | System Question |
| --- | --- | --- | --- |
| Add accent-insensitive Vietnamese search | How should strings be represented and normalized? | How are results matched and ranked? | What does the search index support, and when is it updated? |
| Book count grows sharply | Are the key and record model sound? | Is `O(n)` lookup still appropriate? | Do storage, indexes, and caches keep up? |
| Two users borrow the same copy | What does the "one copy left" state mean? | Which condition do borrowing rules enforce? | How do transactions and concurrency control prevent errors? |
| Unstable network | How is a failed operation represented? | Should we retry, and is retrying safe? | How are interruptions detected, duplicate requests handled, and recovery performed? |

The last example is particularly noteworthy: if a user clicks **Borrow** and loses network connectivity right after the server records success, the client may not know the transaction succeeded. Blindly resending the request risks creating a duplicate loan. The design can use a **request identifier** and deduplication rules so a business operation is recorded according to the intended action. This is a case where writing a correct copy-decrement function alone is not enough to build a reliable feature.

## 7. Foundational Questions to Carry With You as You Learn

When encountering a new system or problem, try analyzing it with this sequence of questions:

1. **What need are we solving?** What are the inputs, outputs, assumptions, constraints, and success criteria?
2. **How is information modeled?** What are the entities, data types, identifiers, relationships, units, and invariants?
3. **How will we compute?** What algorithms exist; why are they correct; how much time and memory do they consume?
4. **In what environment does the computation run?** To what extent are CPU, memory, storage, operating system, network, services, and databases involved?
5. **What happens outside the ideal case?** How are missing data, invalid inputs, concurrent users, machine failures, duplicate requests, and sensitive data handled?

This mindset applies across many domains: sorting grades, routing deliveries, detecting spam, building search engines, or managing bank accounts. While each problem differs in scale and requirements, all require turning real-world goals into a **clear model**, an **evaluable computational procedure**, and a **trustworthy execution system**.

### Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| “Computer science is learning how to use a computer.” | It is the study of information, algorithms, computation, structures, and systems; operating tools is only one part. |
| “Writing source code means the problem is solved.” | Code must match the specification, handle edge cases, meet performance targets, and run safely in a real environment. |
| “With the same data, all ways of storing it are equivalent.” | Data types, structures, constraints, and encodings determine meaning, accuracy, and processing cost. |
| “An algorithm with better Big O will always be faster.” | Constants, data scale, preparation costs, memory access, and hardware traits all affect actual performance. |
| “A program correct for one user will be correct for many users.” | Concurrency, transactions, network errors, and distributed state can introduce new failure modes. |
| “Computers can solve any problem accurately if powerful enough.” | There are limits to computability; many other solvable problems remain infeasible within resource bounds. |

## 8. Practicing Thinking on a Small Problem

**Scenario:** You need to design a feature to reserve a book. When a user requests a reservation, the system accepts it only if the book is currently borrowable and has at least one available copy.

Before writing code, perform four steps yourself:

1. **Specify the data.** State the types and meanings of `ma_sach`, `so_ban_con`, `cho_muon`, and `ma_nguoi_dung`. Which field is an identifier? Which field cannot be negative?
2. **Specify the rules.** Write the logical condition to accept a request, and define the outcome when the code does not exist or the user lacks permission.
3. **Choose the lookup method.** If there are only 20 books, is a complex index needed? If there are 2 million books and thousands of requests per second, what options are worth measuring?
4. **Consider concurrency.** If two people reserve when only one copy remains, which invariant must the system protect? Where are transactions and update-count checks needed?

An initial design might keep `ma_sach` as a string, `so_ban_con` as a non-negative integer, use the condition `cho_muon AND so_ban_con > 0`, look up by key, and decrement available copies inside a transaction. That is only the first model; a complete implementation still needs rules for user permissions, reservation expiration, cancellations, and handling duplicate requests.

## 9. Computer Science Also Raises Questions About Responsible Use

Systems affect people, so "working" is not enough. What data to collect, how long to keep it, who can access it, how data can be deleted, and whether automated decisions may cause unfairness are practical design questions. For example, a library may need data to manage loans, yet not every staff member or service should be able to view a user's entire reading history.

Principles such as **purpose-limited minimal data collection**, **access control**, **protecting information at rest and in transit**, **verifying correctness**, and **explainability of consequential decisions** connect technical knowledge with professional responsibility. These are not issues separate from algorithms: choices in data models, APIs, storage mechanisms, and processing workflows can all create or mitigate risk.

## 10. Summary and Next Steps

Computer science studies how to **represent information**, **perform and evaluate computation**, and **organize systems** so computation serves specific goals. The three pillars link together in a chain of reasoning:

> **Understand the problem → model the data → build a correct algorithm → choose an appropriate data structure → deploy in a system → measure, verify, and improve.**

From this foundation, learners can dive sequentially into computational thinking, logic and discrete mathematics, data representation, algorithms and complexity, and data structures, then connect them to computer architecture, operating systems, networks, and databases. Whenever you study any topic, always ask all three questions: **What does the data mean? What computation produces the result? How does the system execute and protect that result?**
