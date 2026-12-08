# Choosing the Right Level of Abstraction for the Question at Hand

An online learning system can be viewed as a learner's journey, a set of business rules, a data-processing program, database queries, or processes exchanging packets over a network. All of these describe **the same system**, yet each perspective answers a different kind of question.

Suppose the screen shows: “You have completed 50% of the course.” When asking *“By what rule is 50% calculated?”*, we need to understand required lessons and completion criteria. When asking *“Why did the screen take three seconds to open?”*, we need to inspect queries, the amount of data read, and the number of service calls. Analyzing individual bits stored in memory may be technically accurate, but it usually does not help answer the first question.

That is the essence of **choosing the level of abstraction**: keeping the characteristics capable of changing the answer, temporarily ignoring irrelevant details, and knowing when to switch perspectives.

## 1. What Is Abstraction?

**Abstraction** is building a simpler model of an object or process by highlighting certain attributes, relationships, and behaviors while hiding other details. A model does not have to be a diagram; it can be a rule statement, formula, data type, function interface, flowchart, or table structure.

For example, to solve route finding between locations, we typically represent a map as a **graph**: locations are vertices, connecting roads are edges, and length or travel time are weights. We do not yet need to know the paint color of buildings, but we may need to know one-way streets, restricted segments, or congestion times. Omitting an attribute is justified only when that attribute **does not affect the question being solved**.

A good model has three parts:

1. **Boundary:** which objects and processes lie within the scope under consideration?
2. **Preserved relationships or rules:** which states are valid, which data is relevant, and what makes results change?
3. **Assumptions and hidden details:** what is treated as constant, negligible, or belonging to another layer's responsibility?

Two models of the same system can both be right within their respective scopes. However, a model that is **too high-level** can obscure the cause of bugs or execution costs; a model that is **too low-level** can bog us down in details before we even define the right problem.

> **Working principle:** Start at the highest level of abstraction that still retains the factors capable of changing the decision or result. Go down into details only when the question, assumptions, or evidence show the current level is insufficient.

### How does abstraction differ from decomposition and generalization?

| Concept | Main Question | Example |
| --- | --- | --- |
| **Abstraction** | What needs to be visible and what can be hidden? | View learning progress as the set of completed required lessons, without yet considering how data is stored. |
| **Decomposition** | What smaller subproblems make up the big problem? | Split progress tracking into identifying required lessons, recording completion, calculating percentage, and displaying. |
| **Generalization** | What common rule applies across multiple cases? | The same percentage calculation works for many courses if passed the corresponding lesson sets. |
| **Information hiding** | Which component exposes a public contract and may change internally? | Function `getProgress(userId, courseId)` does not require the screen to know whether data sits in a table or a cache. |

These techniques often work together, but they do not replace each other. Breaking a system into many small functions alone does not guarantee we are viewing the system at the right level of abstraction.

## 2. A System Has Multiple Perspectives

The levels below are **commonly used perspectives**, not rigid layers that every system is forced to have.

| Perspective | Suitable Questions | What Is Usually Hidden Temporarily |
| --- | --- | --- |
| **Goals and business rules** | What result does the user need? What is the correctness rule? | Function details, database tables, network packets. |
| **Conceptual model** | What entities, states, relationships, and invariants exist? | Language syntax, indexes, and physical deployment. |
| **Algorithms and data structures** | How is the result computed? Do we need sets, queues, graphs, hash maps? | How the CPU executes instructions, specific server placement. |
| **Software components and interfaces** | Through which APIs, services, and processes does data flow? Who owns what? | Internal details of each component while the contract holds. |
| **Execution and infrastructure** | Why is it slow, losing data, duplicating operations, running out of memory, or failing on the network? | Business meanings unrelated to the specific incident. |
| **Low-level representation** | Are there integer overflows, floating-point discrepancies, character encoding issues, alignment bugs, or memory usage problems? | High-level concepts that are already clearly specified. |

For instance, the question “Does a course count as completed if elective lessons are skipped?” must start from **business rules**. Conversely, the question “Why did sending two completion requests create two records?” leads us to **interfaces, storage state, and duplicate-request handling**. Trying to answer both with one high-level overview diagram will miss decisive details in the second question.

We often have to move in both directions:

```mermaid
flowchart TD
    A[State the question and decision to be made] --> B[Pick the simplest model with enough information]
    B --> C{Does the model explain the result and key cases?}
    C -- Yes --> D[Check assumptions, draw conclusions]
    C -- No --> E[Identify hidden information or constraints]
    E --> F[Change model or go down to needed detail level]
    F --> C
    D --> G{Does new evidence change assumptions?}
    G -- Yes --> E
    G -- No --> H[Stop at the sufficient level]
```

**Going down** helps uncover the mechanism causing a phenomenon; **going up** synthesizes specific findings into conclusions useful for users or design. Going down does not always mean understanding the *problem* deeper: sometimes you need to move back up to discover that you are optimizing a calculation whose meaning is wrong.

## 3. Choosing the Abstraction Level Using the Question Itself

Before modeling, clarify five points.

**1. What result needs to be decided?** “What percentage should be shown?” is a correctness calculation. “Should we use a cache?” is an architectural decision involving read frequency, latency, and data freshness. “Why do the numbers disagree?” is an evidence-based investigation.

**2. What is the correctness criterion?** Identify **invariants**: rules that must always hold regardless of implementation. For example, the number of completed required lessons cannot exceed the total number of required lessons in the same course version.

**3. Which factors can change the conclusion?** These may include duplicate data, access permissions, event ordering, null values, input size, concurrent access, or network transit time. Keep only factors capable of distinguishing the right answer from a wrong one.

**4. How much precision is needed?** During sketching, “ratio = lessons studied / total lessons” might suffice. When writing product requirements, you must define whether “studied” means opening the lesson, finishing the video, passing a quiz, or having the system record completion. During implementation, you also need to define rounding, electives, and courses with zero required lessons.

**5. Is there evidence that the current model is insufficient?** If the system is slow, measure API and query durations before assuming the algorithm is at fault. If progress jumps backward, check update timestamps and synchronization rules before suspecting division.

A short process you can apply to any new problem:

1. Write the question as a verifiable outcome, e.g.: “Accurately calculate the percentage of required lessons completed by learner A in course K.”
2. Select the necessary concepts: learner, course, required lesson, completion.
3. Write rules, assumptions, and at least one edge case before choosing technologies.
4. Test the model on small data; look for counterexamples that can make the result wrong.
5. Add data layers, algorithms, APIs, or infrastructure only when they affect correctness, performance, or operability.
6. Recheck whether the newly added detail actually serves the original question.

## 4. Running Example: Calculating Learning Progress

Suppose the platform has a course consisting of **required** and **elective** lessons. A learner completes a lesson when the system records a completion status for that lesson. The requirement is to calculate the percentage of required lessons the learner has completed.

### 4.1. Business level: defining what is being calculated

Let:

- \(R(K)\): the set of **required** lesson IDs belonging to course \(K\).
- \(C(U)\): the set of lesson IDs recorded as **completed** by learner \(U\).

When \(|R(K)| > 0\), progress is:

\[
P(U,K) = \frac{|R(K) \cap C(U)|}{|R(K)|} \times 100\%.
\]

The model uses **sets** rather than lists of completion records because at the business level a lesson is counted only once. Set intersection excludes both electives and lessons from other courses. With this definition, \(0 \le P(U,K) \le 100\).

If a course has **no required lessons**, the denominator is 0. This case requires a product decision—for example, displaying “No required lessons yet”—rather than arbitrarily dividing or defaulting to 100%. We also need to define which version of a course is used when a course has multiple versions.

At this level, there is no need to decide between SQL, Redis, or any in-memory data structure. The question being solved is **what constitutes a valid percentage**.

### 4.2. Counterexample: choosing too high a level causes error

Course K has two required lessons `L1`, `L2` and one elective `L3`. Learner U's completion records contain three entries: `L1`, `L1`, `L3`.

| Lesson | Required? | Completion Records | Contributes to Numerator? |
| --- | --- | ---: | --- |
| `L1` | Yes | 2 | Yes, **one** lesson |
| `L2` | Yes | 0 | No |
| `L3` | No | 1 | No |

If we count every completion record and divide by two required lessons, the result is \(3/2 = 150\%\), which makes no sense as progress. The set model gives \(|\{L1,L2\} \cap \{L1,L3\}| = 1\), so the correct result is **50%**.

The counterexample exposes two details that cannot be hidden: **a lesson can be recorded multiple times** and **not every lesson is required**. We bring only these two details into the model; we do not yet need to describe storage file formats or network links.

### 4.3. Algorithm level: expressing the rule in operations

One conceptual implementation uses two sets:

```text
function calculateProgress(userId, courseId):
    required = Set(getRequiredLessonIds(courseId))
    if required.isEmpty():
        return NotApplicable   // According to the chosen product rule

    completed = Set(getCompletedLessonIds(userId))
    completedRequired = required INTERSECTION completed

    return 100 * completedRequired.size / required.size
```

Assuming sets are built with hash tables and lookups cost constant average time, constructing the sets and computing their intersection takes expected time \(O(r+c)\), where \(r\) and \(c\) are the numbers of lesson IDs passed in the two lists. It requires extra memory proportional to the number of distinct elements. This is an algorithmic **cost model**; actual runtime also depends on how data is loaded, concrete data structures, and the storage system.

If the data already resides in a database, it is not necessary to pull entire lists into the application. We can push filtering and counting down to the query layer.

### 4.4. Data level: mapping concepts to storage

Suppose there are two illustrative tables:

- `lessons(id, course_id, is_required)` stores lessons and whether they are required.
- `completions(user_id, lesson_id, completed_at)` stores completion records; it may contain multiple rows for the same learner and lesson pair.

An illustrative SQL query:

```sql
WITH required_lessons AS (
    SELECT id
    FROM lessons
    WHERE course_id = :course_id
      AND is_required = TRUE
)
SELECT
    (
        SELECT COUNT(DISTINCT c.lesson_id)
        FROM completions AS c
        JOIN required_lessons AS r ON r.id = c.lesson_id
        WHERE c.user_id = :user_id
    ) AS completed_required_count,
    (
        SELECT COUNT(*)
        FROM required_lessons
    ) AS total_required_count;
```

The application uses the two counts to compute the percentage and handles `total_required_count = 0` separately. The `JOIN` retains only lessons in the required set; `COUNT(DISTINCT ...)` ensures each lesson ID contributes at most one unit to the numerator, even when duplicate records exist. The example assumes `lessons.id` uniquely identifies a lesson; with a different schema, keys and queries must be adjusted accordingly.

This query fits the **data correctness question**. However, if the question becomes “Why is computing progress slow when there are millions of completion records?”, we must move to the execution level: inspect the query plan, rows scanned, indexes, data distribution, concurrent load, and access latency. Indexes like `completions(user_id, lesson_id)` or `lessons(course_id, is_required, id)` *might* help depending on the database engine and actual execution plan; you cannot conclude that solely from the set formula.

### 4.5. System level: when do networks, concurrency, and consistency matter?

Suppose the app sends a “Mark L1 completed” request. The server writes the data successfully, but the response is lost in transit. The app does not know the request succeeded, so it resends it. Looking only at the UI level, one could misinterpret this as “the learner completed it twice.” When investigating duplicate data, the model needs to include **network requests can be retried** and **writes can execute multiple times**.

Mechanisms commonly considered include a unique constraint on `(user_id, lesson_id)` when business rules allow only a single completion state, making operations **idempotent** (repeating them does not alter the final outcome), or using a request identifier if event history must be preserved. Which mechanism is chosen depends on whether the system stores **current state** or an **event log**; it cannot be replaced by `COUNT(DISTINCT)` on the display screen if the requirement also includes avoiding side effects from repeated actions.

Conversely, if a learner asks why **the screen did not update immediately**, the model may need caches, event queues, and synchronization lag. That is a question about **data freshness**. It differs from computing the right percentage from a given data snapshot.

If a program loads millions of records into memory and the operating system terminates the process for exceeding RAM limits, we must consider **actual process memory, allocation behavior, and resource quotas**. Algorithmic space complexity is a starting point, but it does not by itself tell us whether the application will exceed runtime environment limits. One option is computing the result directly in the database to avoid loading all data into the application process, after measuring and verifying the query approach.

The questions therefore must be distinguished:

| Question | Level to Inspect First | Evidence to Look For |
| --- | --- | --- |
| “What does 50% mean?” | Business rules and invariants | Required-lesson rules, completion criteria, course version. |
| “Why did it return 150%?” | Data model and algorithm | Duplicate records, elective lessons, counting method. |
| “Why did it take three seconds?” | Queries and execution | Query duration, execution plan, number of API calls, data size. |
| “Why did clicking again create more data?” | Service interface, network, and concurrent writes | Retries, unique constraints, idempotency, request logs. |
| “Why do two screens show two different numbers?” | Data flow and consistency | Data sources, caches, update timing, sync lag. |

The key point is that **for the same feature, changing the question requires changing the level of abstraction**. A right answer about the arithmetic does not necessarily explain system behavior when message transmission fails.

## 5. Second Example: Choosing an Algorithmic Model for Route Finding

Suppose we need to choose a path between buildings on a campus:

- If the question is “Is there a path from A to B?”, a graph recording only **whether an edge exists** can suffice; DFS or BFS checks reachability.
- If the question is “Which path has **the fewest segments**?”, BFS fits when every edge counts equally as one segment.
- If the question is “Which path has **the minimum total time**?”, we need time weights on edges. With non-negative weights that do not vary over time, Dijkstra can be used.
- If there are **one-way paths**, an undirected graph models the problem incorrectly; direction must be represented.
- If there are **passages open only during certain hours**, a fixed weight may not suffice; departure times, opening schedules, and waiting times may need to be modeled.

The representation decides which algorithm makes sense. Using BFS when edges have different weights optimizes **edge count**, not necessarily **time**.

For example, suppose there are two routes from A to C:

| Route | Segments | Total Time |
| --- | ---: | ---: |
| A → C | 1 | 12 minutes |
| A → B → C | 2 | 4 minutes |

Edge-counting BFS can choose A → C; time-weighted shortest path must choose A → B → C. We did not pick a “bad algorithm” in the abstract; we **chose a modeling level that threw away the information deciding the answer**.

At the same time, if we are only planning paths between campus buildings, we do not yet need a program memory model. Only when issues of huge datasets, out-of-memory errors, or processing time arise do those details become relevant.

## 6. Signs That You Need to Switch Abstraction Levels

**Go down a level or change the model when:**

- Two situations look identical in the current model yet require different outputs. Example: electives and required lessons are both “studied lessons,” yet only one kind counts toward progress.
- Results violate invariants or small counterexamples, such as progress over 100% or the “fastest” route taking more time.
- An assumption breaks in the real environment: data arrives late, requests are retried, two users update concurrently, or input size grows huge.
- Decisions depend on execution costs not captured by the model: memory usage, complexity, query count, network latency, or storage cost.
- Error causes cannot be explained using the variables and relationships available in the current model.

**Go up a level or simplify the model when:**

- Discussions bog down in table names, API syntax, or technology choices before agreeing on correctness criteria.
- Added details do not change any decision, test, or outcome.
- Participants lose sight of how components relate to user goals.
- Multiple specific bugs stem from a single general rule that has not yet been stated clearly.

There is no mandatory fixed order like “business → code → network → CPU.” Choosing a level is an **intentional and iterative** process. For a currency rounding bug, we may start right at number representation; for a new feature request, we should usually start from product rules.

### Two common extremes

| Choice | Symptoms | Consequences | Adjustment |
| --- | --- | --- | --- |
| **Too abstract** | “System syncs automatically,” “count studied lessons” without defining sync or “studied.” | Cannot verify correctness, easy to miss edge cases. | Add states, timestamps, identities, conditions, or limits that affect outcomes. |
| **Too detailed** | Drawing every table, process, and byte before knowing the goal. | Wasted effort, hard to see core rules, easy to optimize the wrong problem. | Return to the decision to be made and strip details that do not affect it. |

## 7. Abstraction and Contracts Between Components

In programming, an **interface/API** is often an abstraction boundary: the caller knows what it may request and what it will receive; the implementer may change internals as long as the contract holds.

Example:

```text
getProgress(userId, courseId) ->
    { completedRequiredCount, totalRequiredCount, progressPercent }
```

This interface is incomplete unless it defines what `progressPercent` equals when total required lessons is 0, which course version the data belongs to, and how completion status is determined. **A good contract describes observable behavior and edge cases**, not merely function names or data types.

On the implementation side, one version may compute using in-memory sets; another may compute via SQL or read from a summary table. Replacing one with the other is safe only if results and other published guarantees—such as data freshness if specified—are preserved.

Hiding details reduces coupling, but it does not mean hiding **all** execution properties. For example, an API might trigger hundreds of queries or a remote call might fail; those characteristics must appear in the model when designing timeouts, retries, or system load limits. Good abstraction **reduces cognitive load while preserving essential constraints**.

## 8. Practice Choosing the Level of Abstraction

Answer on your own before reading the hints. In each scenario, identify **the level to start at**, **one detail to keep**, and **one detail that can be temporarily hidden**.

**Scenario A.** A learner completes every lesson, yet the system still shows 90%. A manager asks “When is a course considered complete?”

**Scenario B.** A search feature returns accurate results for one thousand lessons, but is very slow for one million lessons. The team asks “Should we change the algorithm or add an index?”

**Scenario C.** A user clicks “Pay” once, the app reports a timeout, and later two orders are discovered. The engineering team asks “How do we prevent creating duplicate orders when a request is retried?”

**Scenario D.** A billing calculation is off by a few small units after many additions. The owner asks “Are binary floating-point numbers causing rounding errors?”

**Self-check hints:**

- **A — Business rules and state model:** Keep the definition of “complete” (required lessons, minimum score, confirmation time). Temporarily hide how the CPU stores data.
- **B — Algorithms, data structures, and queries:** Keep input size, search pattern, execution plan, and measurements. Temporarily hide UI color styling rules.
- **C — Network, transactions, and API design:** Keep the distinction between a lost response and an unexecuted action, along with order/request identifiers. Temporarily hide button layout on screen.
- **D — Number representation:** Keep number types, rounding rules, currency units, and operation order. Temporarily hide UI details or pagination mechanisms.

## 9. Self-Check Questions Before Finalizing a Model

Before moving from analysis to design or coding, ask yourself:

1. **What exact question am I answering?** Can it be written as a verifiable sentence?
2. **What must always hold?** Have I stated invariants, edge cases, and exception rules?
3. **Which details would change the answer?** Does the current model keep them?
4. **What am I assuming?** No duplicate data, reliable network, static time, single writer, or small volume?
5. **Do I need to care about execution costs and failures?** If so, have they been measured or modeled at the right level?
6. **If the implementation changes, what must the result preserve?** Have those commitments become a clear contract?
7. **Is any detail distracting attention without serving a decision?** If so, temporarily hide it and note it only as an assumption.

The right level of abstraction is not the one with the most details or the prettiest diagram. It is **the level simple enough to reason accurately, catch counterexamples, and make verifiable decisions**, while allowing expansion down to data, algorithms, operating systems, networks, or information representation when the problem genuinely requires it.
