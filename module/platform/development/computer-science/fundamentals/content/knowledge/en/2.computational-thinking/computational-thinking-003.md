# Abstraction: Keeping Essential Information and Omitting Irrelevant Details

In *computational thinking*, **abstraction** is the process of constructing a simpler representation of an object, situation, or system such that the representation retains enough information to solve **a well-defined problem**. We deliberately omit details that do not affect the answer we are looking for.

This is a foundational capability in computer science: turning a map into a graph, an order into data fields, a storage device into file read/write operations, or a complex computer network into an HTTP request. Through abstraction, we can focus on rules, data structures, and algorithms without having to handle every physical detail at once.

## Learning Objectives

After this lesson, you can:

1. Explain why a detail is considered “irrelevant” only after the problem's goal and constraints are known.
2. Turn a real-world situation into a model consisting of data, relationships, operations, and explicit assumptions.
3. Apply a graph model to find a path with the fewest hops, while recognizing when that model is no longer appropriate.
4. Distinguish abstraction from problem decomposition, pattern recognition, generalization, and hiding implementation details.
5. Test a model with counterexamples, edge cases, and changing requirements before using it in a real program.

## 1. “Essential” Depends on the Question Being Solved

Look at a subway map. A map designed for route planning usually shows **stations**, **connected stations**, and **transfer points**. It can omit the exact curvature of the tracks, the shapes of buildings, and the exact sizes of parks. Those details exist, yet they are unnecessary for answering “which stations do I pass through?”

However, the same city will require different models:

| Question to Answer | Information to Keep | Can Be Omitted Within the Scope of the Question |
| --- | --- | --- |
| Travel from station A to B with **the fewest stops**? | List of stations and connections between them | Station paint color, weather, physical distance if each leg counts equally |
| Travel from A to B **the fastest**? | Connections, travel time per leg, waiting/transfer time where relevant | Seat color, station decoration style |
| Is there a **wheelchair-accessible** route? | Connections, elevators/ramps, restrictions at each station or leg | Advertisements inside trains |
| Simulate train **energy consumption**? | Distance, gradient, mass, speed, motor characteristics | Station sequence numbers on signs if they do not affect simulation |

Key point: **there is no single abstract model that is best for all purposes**. Information omitted when solving one question can be the deciding factor when solving another.

### The nature of a model

The process can be pictured as follows:

```mermaid
flowchart TD
    A["Real-world situation with many details"] --> B["Define question and constraints"]
    B --> C["Select data, relationships, and rules to keep"]
    C --> D["Create abstract model"]
    D --> E["Run algorithm or reasoning"]
    E --> F{"Does result meet requirements?"}
    F -- "Yes" --> G["Use and state assumptions clearly"]
    F -- "No" --> B
```

A good model balances two requirements:

- **Simple to use:** removes distracting details, reducing data volume and solution complexity.
- **Accurate enough for the goal:** preserves factors that can change the correct answer.

Do not confuse *abstraction* with *being sloppy*. Dropping a condition that makes the result wrong produces an under-specified model, no matter how compact it looks.

## 2. Process of Abstracting a Problem

### Step 1: Write down inputs, outputs, and conditions clearly

Before thinking about classes, database tables, or algorithms, answer:

- **Inputs:** what does the program receive?
- **Outputs:** what must the program decide, compute, or return?
- **Constraints:** what conditions make a result valid?
- **Scope:** which assumptions hold, and which cases are not yet supported?

Example: “Given two stations A and F and a list of directly connected stations, find a path with the fewest hops. Each connection counts as one hop and all provided connections are usable.” This is more concrete than “find the best route,” because “best” has no measurable criterion.

### Step 2: Classify information

List the elements of the real-world situation, then evaluate them against the goal:

- **Required:** removing it makes the program unable to distinguish cases that require different answers.
- **Conditional:** needed only when an assumption changes, such as optimizing time instead of number of hops.
- **Not currently relevant:** does not affect the output within the defined scope.

You must consider **relationships** and **rules**, not only attribute names. For example, knowing station names without knowing which stations connect to which is still not enough to find a route.

### Step 3: Choose a representation

The same problem can be described using:

| Representation | When Useful | Example |
| --- | --- | --- |
| Attributes / records | An object has defined properties | An order has an ID, status, total amount |
| Set | Care whether an element belongs to a group | Set of enrolled student IDs |
| Table / relation | Need to filter, join, update many records | Tables for students, classes, enrollments |
| Graph | Care about connections and paths | Station network, computer network, dependency relations |
| State machine | Care about valid states and transitions | Order: new → confirmed → shipped → completed |
| Interface / function | Care about operations and results, temporarily hiding implementation | `lay_so_du(tai_khoan)` returns balance |

There is no need for a model more complex than required. Conversely, a flat list is too poor when relationships between elements are what actually needs solving.

### Step 4: Document assumptions and test with counterexamples

Ask: “Are there two real-world situations that look identical in this model yet require two different answers?” If yes, you have omitted at least one necessary piece of information.

For route finding, two routes both have three hops, yet one takes 12 minutes and the other takes 45 minutes. A model storing only connections suffices for optimizing **hop count**, but not for optimizing **time**. When requirements change, you must add travel time and possibly waiting time.

## 3. Running Example: From a Station Network to a Graph and Algorithm

### 3.1. Drop physical details, keep connectivity

Suppose a network has six stations A, B, C, D, E, F with bidirectional connections:

```text
A ── B ── D ── F
│         │    │
└── C ── E ────┘
```

For the **fewest hops** problem, we represent:

- Each station as a **vertex**.
- Each direct connection as an **edge**.
- Every edge has equal cost of one hop; time weights are not needed yet.
- A path is a sequence of stations where every consecutive pair has a valid connection.

This model is an **undirected, unweighted graph**. If there are one-way routes, we need a directed graph. If costs differ, we need a weighted graph. All of these are modeling decisions driven by real requirements.

### 3.2. Represent as data a program can process

An *adjacency list* stores, for each station, the stations directly connected to it:

```python
mang_ga = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "E"],
    "D": ["B", "E", "F"],
    "E": ["C", "D", "F"],
    "F": ["D", "E"],
}
```

There are no geographic coordinates or station images in this structure: they are unnecessary for finding the fewest hops under the stated assumptions. Each station appears as a key and every station listed in an adjacency list has a corresponding key.

### 3.3. Solve the problem with breadth-first search

Because all legs have equal cost, **BFS** (*breadth-first search*) finds a path with the fewest edges if one exists.

```python
from collections import deque


def duong_it_chang(
    mang: dict[str, list[str]], bat_dau: str, dich: str
) -> list[str] | None:
    """Return a path with the fewest hops, or None if no path exists."""
    if bat_dau not in mang or dich not in mang:
        return None

    hang_doi = deque([bat_dau])
    truoc: dict[str, str | None] = {bat_dau: None}

    while hang_doi:
        hien_tai = hang_doi.popleft()

        if hien_tai == dich:
            ket_qua = []
            while hien_tai is not None:
                ket_qua.append(hien_tai)
                hien_tai = truoc[hien_tai]
            return ket_qua[::-1]

        for ga_ke in mang[hien_tai]:
            if ga_ke not in truoc:
                truoc[ga_ke] = hien_tai
                hang_doi.append(ga_ke)

    return None


print(duong_it_chang(mang_ga, "A", "F"))
# ['A', 'B', 'D', 'F']

print(duong_it_chang(mang_ga, "A", "A"))
# ['A']
```

**Why is BFS correct for this model?** The queue processes stations in increasing order of hops from the start station: first stations one hop away, then two hops, then three. The first time the destination is reached, no unexplored path can have fewer hops. The `truoc` map records the preceding station to reconstruct the route.

With `V` vertices and `E` edges, BFS on an adjacency list runs in **`O(V + E)` time** and uses **`O(V)` auxiliary memory** for the queue and visited/parent map; the adjacency list itself takes `O(V + E)` memory. This is the benefit of keeping the right structural relationships: we can apply a known graph algorithm instead of programming against visual map details.

### 3.4. When does this abstraction stop fitting?

| Changed Requirement | Why the Old Model Falls Short | What Needs Adding or Changing |
| --- | --- | --- |
| Travel fastest | One leg may take much longer than another | Travel time, transfer/waiting time; an appropriate weighted shortest-path algorithm, such as Dijkstra for non-negative weights |
| Avoid closed stations | Model treats every station as available | Open/closed status of stations or edges at query time |
| Wheelchair support | Not all transfers are accessible | Accessibility data at stations and connections; filter out invalid segments |
| Respect one-way routes | Model assumes all connections are bidirectional | Directed edges |
| Limit transfers | Connections between stations do not indicate which train line is used | Line labels and current line state during pathfinding |

Adding more data does not automatically make a model better. Only add data that helps satisfy requirements or fix wrong assumptions. A minimum-path model does not necessarily need to know each train's serial number.

## 4. Abstraction Appears at Many Layers of Computer Science

Abstraction does not only happen during problem analysis. It builds working layers from logic down to hardware:

| Layer | What We Work With Directly | Details Temporarily Hidden | When to Look Down to a Lower Layer |
| --- | --- | --- | --- |
| Problem and algorithm | Graph, vertices, edges, BFS | Physical location of each station and how the computer stores data | When route criteria change or inputs do not match reality |
| Data structures | Sets, queues, adjacency lists | Exact memory addresses of each element | When speed, memory, or complexity becomes an issue |
| Program and API | Function `duong_it_chang(mang, A, F)`, input/output types | Internal queue traversal instructions | When debugging, optimizing, or changing the function contract |
| Operating system | Opening, reading, and writing a file | How the filesystem maps content onto storage devices | When handling permissions, I/O errors, or ensuring durable writes |
| Network | Sending an HTTP request to a service | Most packet forwarding and routing details | When handling timeouts, dropped connections, authentication, or retries |
| Database | SQL queries over tables and relations | How the database engine picks indexes and reads data pages | When optimizing queries, transaction consistency, or access control |

For example, when writing `SELECT * FROM hoc_vien WHERE ma = 'HV42'`, the programmer describes **what data to fetch**, while the database management system decides many of the physical access steps. Still, the programmer must care about query correctness, permissions, and transactions when they affect results.

### Abstract data types and hiding implementation

An **abstract data type** (*ADT*) specifies **operations and behavior** rather than forcing a single implementation. For example, a queue supports:

- `enqueue(x)`: add an element to the back.
- `dequeue()`: retrieve and remove the element at the front.
- `is_empty()`: check whether the queue is empty.

Users of a queue rely on the **first-in, first-out** (*FIFO*) rule. Internally, it may use a linked list, a circular array, or `collections.deque`. This is an example of **abstraction via interface**: a stable behavioral contract prevents other parts of the program from depending too deeply on storage details.

Hiding implementation details (*information hiding/encapsulation*) is a **technique that supports** abstraction, but is not identical to it. A graph model is still an abstraction even when every adjacency list is publicly visible.

### Abstraction and complexity

The model dictates the data structures and impacts computational cost. For a network with `V` stations and `E` edges:

- **Adjacency list:** typically uses `O(V + E)` memory; convenient for iterating over actual neighbors, especially in sparse graphs.
- **Adjacency matrix:** uses `O(V²)` memory; checks directly whether an edge exists between two vertices in `O(1)` time with direct array indexing, but wastes memory when the network is sparse.

Choosing a representation depends on the questions asked most often, data scale, and supported operations. The same idea of “connected stations” can be implemented with multiple structures at different costs.

## 5. How to Know Whether a Model Keeps **Enough** Information

### 5.1. Checking result preservation

Let `x` be the real-world situation, `A(x)` be the abstract model, and `f(x)` be the true answer we want to compute. A suitable model must allow computing the answer from the information inside the model—that is, there exists a procedure `g` such that:

**`f(x) = g(A(x))`** for all cases within the defined scope.

Practical consequence: if two situations `x₁` and `x₂` collapse into the same representation in the model, `A(x₁) = A(x₂)`, yet their true answers differ, `f(x₁) ≠ f(x₂)`, then the model **lacks sufficient information**.

Example:

- Two station networks have identical connections.
- First network: A → B → F takes 10 minutes; A → C → F takes 30 minutes.
- Second network: the travel times on the two routes are swapped.
- An **unweighted** model treats both networks as identical, even though their **fastest** routes differ.

Therefore, to optimize time, edge travel times must be kept in the model. This is a much more precise test for missing information than simply asking “is there enough data yet?”

### 5.2. Checking edge cases and invariants

A model should clarify:

1. **Invalid inputs:** non-existent station, missing order ID, wrong data type.
2. **Empty cases:** network has no path to destination; empty enrollment list.
3. **Special cases:** start station equals end station; an already completed order cannot be completed again.
4. **Limits:** large data, many connections, continuous updates.
5. **Invariants:** things that must always hold, e.g., `0 ≤ so_cho_da_dang_ky ≤ suc_chua`.

In the BFS example, the function returns `None` if no path exists or if the start/end station is missing from the data; it returns a single-element list containing the start station when start and end are identical. These behaviors are part of the function's **contract** and must be defined rather than guessed from the function name.

### 5.3. Do not overlook business rules, security, and timing

When bringing a model into a real application, details that seemed “secondary” can determine correctness:

- **Access permissions:** merely having a student ID does not mean the caller is allowed to view that student's profile.
- **Timing:** available seats a minute ago do not guarantee seats remain available at registration time.
- **Units:** an amount of 100 could be 100 VND, 100 thousand VND, or 100 of another currency; a field without a defined unit easily leads to discrepancies.
- **Data states:** “not yet set,” “equal to 0,” and “not applicable” are not automatically synonymous.

Good abstraction states **assumptions and applicability limits** clearly. If a system must handle concurrent requests, the class registration model must be paired with proper atomic/transactional update rules so capacity is never exceeded.

## 6. Distinguishing from Related Thinking Operations

Computational thinking often uses several operations together:

| Concept | Core Question | Station Network Example |
| --- | --- | --- |
| **Decomposition** | What smaller sub-tasks make up the large problem? | Split into reading station data, finding route, displaying route |
| **Pattern recognition** | Which cases share a similar structure? | Many station networks consist of points and connections |
| **Abstraction** | What must be kept to solve this specific question? | Keep only vertices and edges when finding fewest stops |
| **Generalization** | What family of problems can one solution handle? | Write BFS to work on any valid adjacency list |
| **Algorithm design** | What processing steps compute the result? | Breadth-first traversal and path reconstruction |

They are related but do not replace one another. You can abstract a problem into a graph and apply BFS; then generalize the function to handle any valid adjacency list.

Similarly, **data compression** aims to reduce storage or transmission size and can be lossless; abstraction aims to keep problem-relevant characteristics and may deliberately discard out-of-scope details. The two activities have different goals.

## 7. Application: Modeling Course Enrollment Rules

A learning platform needs to answer: **“Is this student eligible to enroll in this class right now?”**. Suppose the current rules are: enrollment is open for the class, the student is not already enrolled, the student has completed prerequisites, and the class still has open seats.

The input model can include:

| Attribute | Role in the Decision |
| --- | --- |
| `ma_hoc_vien`, `ma_lop` | Identify the exact student and class under consideration |
| `dang_mo_dang_ky` | Check the enrollment window |
| `da_dang_ky` | Prevent duplicate enrollment |
| `dat_tien_quyet` | Check academic prerequisites |
| `so_cho_da_dang_ky`, `suc_chua` | Check remaining capacity |

Under these assumptions, the eligibility condition is:

```text
du_dieu_kien =
    dang_mo_dang_ky
    AND NOT da_dang_ky
    AND dat_tien_quyet
    AND so_cho_da_dang_ky < suc_chua
```

The color of the student's avatar, the font on the “Enroll” button, or the wallpaper name do not affect this decision and do not belong in the eligibility model. However, if the rule “must not have schedule conflicts” is added, we must add **schedules** and an overlap-checking rule. If deployed for concurrent enrollments, checking and reserving a seat must ensure consistency; evaluating a boolean expression on stale data is not enough.

This example shows that abstraction is the bridge between **real-world rules** and **data representation, logic, algorithms, and databases** in a program.

## 8. Self-Practice

**Exercise 1 — Classify details.** A library management app needs to answer “Is there a copy of this book available to borrow?” Among the following factors, which should be kept: book title ID, number of copies currently available to borrow, cover color, search button position, reservation rules, status of each physical copy?

**Hint:** book title ID and number of available copies are necessary for the simple question. Reservation rules and copy status are also needed if they affect actual borrowing rights. Cover color and button position usually do not affect availability for borrowing.

**Exercise 2 — Find missing information.** A program stores only `{ma_don_hang, tong_tien}` to compute the amount a customer must pay. Real-world rules also include discount codes, shipping fees, and taxes. Is the model sufficient?

**Hint:** not necessarily. If `tong_tien` is already the final total computed according to all rules, it may suffice for displaying the payable amount. If `tong_tien` is the merchandise subtotal before discounts, shipping, and tax, the model lacks data or intermediate calculation results. You must define the **meaning of the field** before concluding.

**Exercise 3 — Change the requirement.** Starting from the fewest-hops program in Section 3, state the data and algorithmic changes needed to find the path with **minimum total travel time**, assuming each edge's time is non-negative, fixed, and already includes all relevant costs.

**Hint:** attach travel times as edge weights and use a weighted shortest-path algorithm, such as Dijkstra. BFS no longer guarantees optimality when edges have different costs. If travel time depends on departure time, the “fixed weights” model must be reconsidered as well.

**Exercise 4 — Counterexample.** Give two cases of your own that have the same representation in your model yet require two different answers. Identify one piece of information that must be brought back into the model to distinguish them.

## 9. Checklist Before Finalizing a Model

When turning a situation into data and a program, ask yourself:

1. Does the problem statement specify **by what criterion the output must be correct**?
2. Which **attributes, relationships, and rules** can change the answer?
3. Which details are being omitted, and **which assumptions** justify omitting them?
4. Is there a **counterexample** that the model treats as identical but reality requires handling differently?
5. Have edge cases, invalid data, and performance limits been considered?
6. If requirements change, which part of the model, data structure, or algorithm must change?

**Takeaway:** effective abstraction does not mean keeping the bare minimum of information at all costs. It means **keeping just what suffices to solve the problem**, stating assumptions explicitly, and being ready to adjust the model when goals or reality change.
