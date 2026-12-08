# Design Trade-offs, Assumptions, and Recording Key Decisions

In software development, there is rarely a design that is best in every dimension. A system that responds faster may require more memory; an asynchronous processing mechanism may increase throughput capacity but cause data updates to become visible later; an architecture split into multiple services may enable independent deployments while increasing operational complexity. An essential design skill is **knowing what you are trading off, which assumptions you are relying on, and why the current option was chosen**.

This topic connects algorithmic thinking, complexity, databases, operating systems, networking, and distributed systems to the decision-making process when building software. A technical choice only makes sense when placed in the context of specific requirements, actual load, resources, and risks.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **requirements**, **constraints**, **assumptions**, **decisions**, **trade-offs**, and **risks**.
- Compare design options using verifiable criteria rather than technology preferences.
- Identify unvalidated assumptions and design ways to measure or test them.
- Record important decisions with an *Architecture Decision Record* (ADR) so future engineers understand the context and consequences.
- Recognize when to revisit a decision as data or conditions change.

## 2. What is a design trade-off?

A **design trade-off** is accepting a cost or limitation in some attributes to improve other attributes, within the bounds allowed by requirements.

For example, a data-search program might scan `O(n)` elements sequentially, using minimal auxiliary structures; adding a tree-based index lets many queries search in roughly `O(log n)` steps, at the cost of storage space, index updates, and data maintenance. Complexity notation describes growth trends as input increases; actual speed still depends on data size, hardware, I/O operations, and implementation details.

Not every attribute can be arbitrarily sacrificed. **Correctness, access control, and data protection obligations are mandatory conditions once defined as requirements**. If an option fails a mandatory constraint, it is disqualified before comparing performance or cost.

| Dimension | Design question | Example of potential cost incurred |
| --- | --- | --- |
| Performance | How long does a request take, especially at high percentiles like p95? | Caches reduce disk reads but require managing stale data. |
| Throughput and scaling | How many requests/sec does the system handle as load rises? | Parallel processing requires state synchronization and contention control. |
| Consistency | When do users read the latest data? | Immediate synchronization can increase latency or reduce availability during network errors. |
| Resilience | When one component fails, how are data and services affected? | Retries and queues require handling duplicates, ordering, and monitoring. |
| Maintainability | How many components must be understood to fix a bug or add a feature? | Layer separation isolates changes but introduces extra interfaces and glue code. |
| Operability | Can the system be observed, deployed, backed up, and restored? | Multiple services require synchronized logs, metrics, tracing, and configuration management. |
| Cost | How much development effort, resource usage, and operational overhead does it take? | Resource redundancy raises availability but increases bills and administrative work. |

The key point is that **there is no fixed ranking** like "microservices are always better than a monolith" or "NoSQL is always faster than SQL." Choices are only good or suboptimal **for a specific set of requirements**. A small application may benefit from a simple architecture; as the team and load grow, that same choice may need adjustment.

## 3. Distinguishing facts, assumptions, constraints, and decisions

Confusing these concepts leads teams to build designs on top of things that were never verified.

| Concept | Meaning | Example in a learning platform |
| --- | --- | --- |
| Requirement | What the system must do or the quality it must achieve. | Learners mark a lesson complete; reloading the page must show the saved status. |
| Constraint | A limit that must not be violated when choosing an option. | Only authorized accounts may modify their own progress. |
| Fact | Something backed by reliable evidence within a defined measurement scope. | 7 days of observation show peak load is 60 writes/second. |
| Assumption | Something provisionally believed true without sufficient evidence yet. | Over the next six months load may reach 200 writes/second. |
| Decision | The chosen option along with context and execution ownership. | Record lesson completion using a synchronous database transaction. |
| Trade-off | Benefits gained and downsides accepted. | Simple and immediately readable, at the cost of the write path depending on database availability. |
| Risk | An unwanted event that may occur, along with its impact. | When the database is overloaded, progress-write response times increase. |

A **good assumption must be falsifiable**. Saying "the system will be fast enough" is too vague; saying "at 200 writes/second, the progress-write API p95 is under 300 ms on the defined test configuration" can be load-tested and confirmed or refuted. The numbers in this example **are illustrative assumptions**, not measurements from a running system.

Further distinguish three types of information often lumped together:

- **Measured facts:** accompanied by timestamp, environment, collection method, and applicability scope. Measurements on a personal laptop do not automatically represent production environments.
- **Forecasts:** accompanied by forecast source, confidence level, and thresholds requiring re-verification.
- **Product mandates:** confirmed by accountable decision-makers; cannot be replaced by technical forecasts. For instance, "progress must appear immediately" is a user-behavior decision, not an attribute freely dropped in exchange for throughput.

## 4. A verifiable decision-making process

### Step 1: State the problem and success criteria

Write a concrete statement: **"For which task, under which conditions, must the system satisfy what?"** Example: "After the API confirms a successful save, a learner re-reading progress must see the lesson marked complete." Define scope: write tasks, summary screens, primary databases, or analytical reports may have different requirements.

Separate mandatory criteria (access control, never confirming success before persisting, required consistency) from optimization goals (lowering p95, reducing cost, easing deployment). Without this separation, teams easily optimize a metric that matters little to users.

### Step 2: List sufficiently distinct options

Usually at least two viable alternatives are needed, plus keeping the current design when appropriate. For each option, describe the data path, new components, failure modes, and required changes. Avoid comparing one thoroughly detailed option against another merely labeled "complex."

### Step 3: Compare against the same set of criteria

Evaluate each option with the same questions: which requirements it meets, implementation and operational costs, behavior on failure, measurability, and difficulty of reversal. For quantitative criteria, record **units and measurement conditions**: requests/second, data volume, p95 measured at the API, recovery time, monthly cost. A 50 ms average does not imply p95 is also 50 ms.

Weighted scoring can assist discussion, though weights and scores reflect team judgment. **Do not use a high total score to legitimize an option that violates a mandatory criterion.** When data is scarce, a table of rationale and confidence levels is often more useful than fabricated precision.

### Step 4: Assess risks and modifiability

Ask: If an assumption is wrong, where does the system break? At what cost can we revert to the old option? Is the change contained within one module or does it spread to APIs, stored data, and user experience? An easily reversible choice makes sense when uncertainty is high; choices altering data or API contracts generally warrant deeper evaluation.

### Step 5: Select an option, record consequences and verification

A decision should answer three questions: **Why choose it? What is accepted? What will trigger a review?** Link the decision to an accountable owner, existing evidence, assumptions needing testing, and monitoring signals. Then record it in an ADR.

### Step 6: Monitor in practice

A design decision is a conclusion valid for a **point in time and context**, not an eternal truth. Track metrics, incidents, requirement changes, or costs; when defined thresholds are crossed, reopen the evaluation and create a new decision if needed.

```mermaid
flowchart TD
    A[State problem and requirements] --> B[Classify facts and assumptions]
    B --> C[Propose options]
    C --> D[Compare benefits, costs, failure cases]
    D --> E{Meets mandatory constraints?}
    E -- No --> C
    E -- Yes --> F[Make decision and write ADR]
    F --> G[Measure and monitor signals]
    G --> H{Context or evidence changed?}
    H -- Not yet --> G
    H -- Yes --> B
```

## 5. Running example: persisting lesson completion progress

Suppose a learning platform has a feature where learners click **"Complete."** The API updates lesson status, and the learner then reopens the lesson list to view progress. The team must choose how to handle the write operation.

### 5.1. State the context without treating assumed numbers as measurements

Hypothetical requirements and goals *for the exercise*:

1. The server returns **completed** only after the status is durably saved according to the chosen storage mechanism. After a successful response, the next read via the progress API must reflect the update.
2. Account A must not write or view private data of account B without appropriate authorization.
3. Initial target: write API p95 response time under **300 ms** at peak load of **200 writes/second**; testing is needed to learn whether current infrastructure meets this.
4. Repeated submissions from multiple clicks or retries must not create duplicate completion records for the same learner–lesson pair.

Unverified assumptions: peak load of 200 writes/second; existing relational database has sufficient capacity; the team has operational capacity for the RDBMS but does not yet need to operate an extra message queue. Each assumption must be verified independently before being treated as fact.

### 5.2. Two options and their semantic differences

**Option A — synchronous write to the relational database.** The API authenticates and authorizes, writes within a database transaction, waits for a successful commit, and returns the result. Subsequent reads query a data source capable of showing the just-committed transaction.

```mermaid
sequenceDiagram
    participant U as Learner
    participant API as API
    participant DB as Primary DB
    U->>API: POST complete lesson
    API->>API: Authenticate and authorize
    API->>DB: Write progress
    DB-->>API: Commit succeeded
    API-->>U: 200 Completed
    U->>API: GET progress
    API->>DB: Read latest state
    DB-->>API: Completed
    API-->>U: Display latest state
```

**Option B — enqueue an event into a durable queue for a worker to write later.** The API can respond quickly once the queue acknowledges receipt of the event, while a worker updates the database afterward. This absorbs traffic spikes and decouples part of the work from the user request; however, **the queue accepting an event does not mean the progress record has committed**. Returning "completed" immediately could violate the read-your-writes requirement. To use B, the API contract must change to "accepted, processing" with a pending UI state, or an appropriate consistency mechanism must be added.

| Criterion | A: Synchronous write | B: Queue then asynchronous write |
| --- | --- | --- |
| User sees update immediately after success response | Can be guaranteed when reading from an appropriate data source | Not automatically guaranteed if responding before worker commit |
| Processing path | API → DB → response | API → queue → worker → DB |
| Response latency | Depends on DB write/commit duration | Can respond once queued; actual write completes later |
| Burst absorption | Directly bounded by write-path capacity | Queue can buffer spikes; backlog still must be drained |
| When DB fails | Write cannot complete; API must return an appropriate error | Event may wait if queue remains available; data not yet updated |
| New complexity | Managing transactions, locks, indexes, retries | Adds queue, worker, retries, deduplication, ordering, backlog, and monitoring |

Note: Option B **does not automatically have higher reliability**. It requires durable queue design, acknowledgments, failure retries, duplicate-write prevention, and handling events delivered multiple times. If a request must write to both the DB and send an event to a queue, "dual writing" can also produce inconsistent states when one step succeeds and the other fails; the *transactional outbox* pattern is commonly considered when reliable event publishing is truly needed.

### 5.3. Decision for the current context

**Choose A in the initial phase**, subject to testing confirming target load and latency. The main reasons are the immediate read-after-write requirement and the lack of evidence yet that queue buffering is needed. The design uses transactions and unique constraints to protect correctness on request retries.

The example below uses PostgreSQL syntax to illustrate *idempotency*: each `(learner_id, lesson_id)` pair has at most one completion record.

```sql
CREATE TABLE lesson_completion (
    learner_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (learner_id, lesson_id)
);

-- Execute only after the API has authenticated and checked permissions.
INSERT INTO lesson_completion (learner_id, lesson_id)
VALUES (:learner_id, :lesson_id)
ON CONFLICT (learner_id, lesson_id) DO NOTHING;
```

This is an example of **storing a "completed" state once**; if the product needs to record multiple study attempts, scores, or undo actions, the data model and idempotency must be redesigned for those semantics. For a real API, transaction errors, timeouts, and server-side authorization must be handled. If a timeout leaves the client unsure whether the transaction committed, repeating the operation still does not create duplicate records.

Accepted consequences: if the primary DB is unavailable, update requests cannot be confirmed as successful; heavy load may increase p95. The team must measure throughput, latency, error rates, active connections, and DB bottlenecks. Do not apply caching to a read path requiring "immediate visibility" without a mechanism guaranteeing fresh data is shown; an inappropriate cache can break the very criterion used to select A.

### 5.4. Assumption register and review triggers

| ID | Assumption or condition | How to verify | When action is required |
| --- | --- | --- | --- |
| A1 | Peak load around 200 writes/second | Measure actual write counts and load-test with representative data | Observed traffic exceeds tested range or forecasts grow significantly |
| A2 | Synchronous writes achieve p95 under 300 ms at target load | Measure API end-to-end; monitor p95 and error rate in testing and operations | Sustained target violation over a team-defined observation window |
| A3 | Users must see the result immediately after success confirmation | Confirm with product owner, write API behavior tests | Product requirements change to allow a pending state |
| A4 | No need yet to maintain queue infrastructure for this operation | Estimate deployment, operational, and incident costs with responsible team | Asynchronous demand grows enough to justify operational cost |

If A1 or A2 proves false, **do not default straight to adding a queue**. First identify the bottleneck: indexes, transactions, lock contention, connections, I/O, read queries, or configuration. You can optimize the write path, offload reads, scale resources, or switch models when data warrants it. Only if the product accepts deferred processing and load spikes sharply does the team have grounds to consider Option B alongside API and UI changes.

## 6. Recording decisions with an ADR

An **Architecture Decision Record (ADR)** is a short document capturing an architectural or design decision with significant impact. ADRs supply the rationale and consequences that source code typically cannot convey. A commit tells *what changed*; an ADR explains *why it changed in that context*.

Not every variable or helper function name needs an ADR. Write one when a choice affects multiple components, data, or API contracts; incurs substantial cost to reverse; carries easily misunderstood trade-offs; or will be relied upon by many people.

### 6.1. Minimal ADR structure

```markdown
# ADR-NNN: <Decision title, phrased as an action>

- Date: <YYYY-MM-DD>
- Status: Proposed | Accepted | Superseded
- Owner: <Team or role>

## Context and problem
Requirements, constraints, measured facts, and unverified assumptions.

## Options considered
Option A, B, ...; benefits, costs, and how they handle failures.

## Decision and rationale
What was chosen and why it best fits current priorities.

## Consequences
What improves, costs incurred, remaining risks.

## Verification and review triggers
Metrics, tests, owners, signals requiring a new ADR.
```

Naming and statuses follow team convention. A common lifecycle is `Proposed` (under discussion) → `Accepted` (approved) → `Superseded` (replaced by a newer decision). Teams may also use `Deprecated` when a decision no longer applies without a direct replacement. Statuses should be clearly defined in the project.

### 6.2. Concise example ADR for the scenario above

> **ADR-004 — Synchronously write lesson completion to the database**  
> **Status:** Accepted (illustrative example)  
> **Context:** The API must confirm after persisting successfully; the subsequent read must reflect the update. Load of 200 writes/sec and p95 under 300 ms are test targets, not yet proven.  
> **Options:** (A) synchronous write via transaction; (B) accept event via queue and write asynchronously.  
> **Decision:** Choose A; primary key constraint `(learner_id, lesson_id)` ensures retries do not create duplicate records.  
> **Consequences:** Simpler and matches read-your-writes semantics; responses depend on DB availability and performance must be measured under high load.  
> **Review when:** Tests miss targets, error rates rise, load exceeds forecasts, or product owner changes consistency requirements. Identify the actual root cause before changing architecture.

A useful ADR must state **options not chosen and why**. Saying "chose PostgreSQL because it is familiar" lacks criteria and bounds; saying "chose a relational database because unique constraints and transactions are needed on the write path and the team can operate it; will re-measure as load grows" enables readers to evaluate under new conditions.

When a decision changes, keep the old ADR as history and create a new ADR referencing the old one, explaining **what evidence or requirement changed**. Silently editing old rationale erases the decision trail. Storing ADRs in version control alongside source code (such as a `docs/adr/` directory) allows history to be reviewed and searched; exact placement follows project conventions.

## 7. Common mistakes and how to avoid them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Choosing technology by popularity | Adds complexity that does not serve requirements | Start from required behavior, load, and operational skills. |
| Treating assumptions as facts | Over-engineered or under-provisioned design | Record source, confidence level, and verification plan. |
| Comparing speed only on the happy path | Misses data loss, retries, and recovery | Describe failure paths and success confirmation semantics. |
| Measuring only average latency | Hides very slow responses experienced by users | Track p95/p99 alongside error rates and corresponding load. |
| Scoring options while ignoring mandatory constraints | "Highest-scoring" option violates requirements | Disqualify non-compliant options before optimizing. |
| Not recording reasons for rejecting alternatives | Future engineers repeat debates or change without context | Document alternatives and consequences in the ADR. |
| Writing an ADR without monitoring triggers | Outdated decisions persist after assumptions stop holding | Attach metrics, owners, and review triggers. |

## 8. Practice exercise

A ticketing system needs to update remaining seat counts. The team proposes two options: (A) update directly inside a database transaction with double-booking protection; (B) push booking commands onto a queue for later processing. Answer the following:

1. What must be confirmed with the product owner before comparing A and B? Clearly distinguish "booking succeeded" from "booking request received."
2. List at least three testable assumptions (e.g., booking load at sale opening, acceptable wait time, retry rate).
3. For each option, describe what happens when the database fails or a user sends the same request twice.
4. Write a short ADR: context, options, decision, consequences, and one trigger forcing re-evaluation.

**Self-check hint:** If the API returns "booking succeeded," you must define exactly when the seat is reserved or confirmed; simply putting a message into a queue does not guarantee a seat is secured. If deferred processing is used, the UI and API contract must reflect a pending state and how results are returned. Whichever option is chosen, mechanisms are needed to protect the invariant "one seat cannot be confirmed sold to two people" along with safe retry handling.

## 9. Checklist before finalizing a design

- [ ] Clearly described the problem, affected users, and mandatory behavior.
- [ ] Distinguished measured facts, assumptions, and non-negotiable constraints.
- [ ] Compared at least two options against the same criteria and failure cases.
- [ ] Assessed operational costs, scalability, and difficulty of future changes.
- [ ] Selected an option suited to the current context, explicitly stating accepted consequences.
- [ ] Recorded an ADR, assumptions to verify, accountable owners, and review triggers.

**Takeaway:** Good design does not mean eliminating all trade-offs. Good design means making trade-offs **explicit, reasoned, backed by evidence where possible, and adjustable when context changes**.
