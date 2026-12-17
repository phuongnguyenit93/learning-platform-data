# Self-Assessing Foundational Knowledge and Choosing the Next Specialization Track

> **Chapter:** Integrated Exercises  
> **Module:** `DATABASE_FUNDAMENTALS`

Completing a database module does not mean every topic is mastered equally. You might write `JOIN` queries comfortably yet struggle with transaction isolation; know how to create an index yet struggle to read an execution plan; design tables yet not know how to verify a backup via restore. Your next step should rely on what you can explain, execute, and verify rather than a vague feeling of having studied it.

This lesson helps you self-assess your foundation across database management systems, data models, relational design, data types, SQL, integrity constraints, transactions, concurrent access, indexing, security, connectivity, data lifecycle, and solution selection. You will build a competency map, complete an integrated diagnostic exercise, prioritize key gaps, and select a specialization path aligned with your next goal.

**Good self-assessment must be evidence-based.** Being able to recite a definition does not equal solving real-world scenarios. For every topic, record an example, query, diagram, test case, or technical decision you completed independently. Wherever you lack evidence, treat that as a concrete learning objective.

## Learning Objectives

After this lesson, you will be able to:

1. Evaluate your level of understanding and hands-on capability across core `Database Fundamentals` competencies.
2. Distinguish recognition-level knowledge, guided execution, and independent mastery.
3. Gather concrete evidence confirming strengths and gaps.
4. Solve an integrated exercise spanning data design, SQL, transactions, concurrency, and operations.
5. Prioritize gaps by impact, usage frequency, and career goals.
6. Choose a specialization path such as data modeling, SQL/performance, transactions, operations, NoSQL, or analytics.
7. Build a follow-up study plan with clear deliverables, timelines, and completion criteria.
8. Create a competency portfolio to track progress and showcase projects.

## 1. Why Self-Assess?

### 1.1. Distinguishing "Studied" from "Capable of Doing"

A topic can be understood at several levels:

- You recognize the term when reading documentation.
- You can explain the concept in your own words.
- You can complete exercises by following an example or guide.
- You can solve a novel problem independently and verify the outcome.
- You can analyze trade-offs, diagnose root causes, and justify decisions.

For instance, knowing that indexes speed up queries is merely recognition level. Selecting index columns and column order from a workload, comparing `EXPLAIN` plans, and measuring write overhead provides far stronger practical evidence.

### 1.2. Self-Assessment Is Not a Memorization Exam

The goal is answering three questions:

1. What tasks can I execute independently without step-by-step guidance?
2. Which gaps could cause data corruption, security risks, or operational incidents?
3. Which subjects should I study deeply next to reach my target goal?

You do not need a maximum score on every topic. Application developers, database administrators, data engineers, and solution architects emphasize different competencies. A solid shared foundation is essential; deeper specialization should follow the role you aim for.

### 1.3. Using Evidence Instead of Gut Feeling

Examples of evidence include:

- An ERD with cardinality explanations.
- DDL with appropriate keys, data types, and constraints.
- A query suite with verified expected outputs.
- A transaction handling success and rolling back cleanly on failure.
- A test with two concurrent requests competing over the same data.
- Execution plans before and after adding an index.
- A backup restored into an isolated environment.
- A privilege matrix paired with access test results.
- A DBMS selection document stating criteria and trade-offs.
- A migration report reconciling row counts and data.

Mark a skill as "known" only when you can point to concrete evidence or articulate its limitations.

## 2. Competency Scale

Apply one uniform scale across all topics so results remain comparable.

| Level | Name | Description | Typical Evidence |
|---:|---|---|---|
| **0** | Unfamiliar | Cannot explain or frequently confuses concepts | No evidence yet |
| **1** | Aware | Explains main ideas, follows guided examples | Notes, exercises with reference solutions |
| **2** | Independent | Completes common tasks independently, verifies output, handles common errors | Self-written scripts, queries, diagrams, or tests |
| **3** | Analytical & Optimizing | Solves novel problems, explains trade-offs, diagnoses issues, and proposes improvements | Projects with tests, measurements, and documented decisions |

### 2.1. How to Score Yourself

For each competency:

1. Read the expected outcome description.
2. Complete a small task without looking at solutions.
3. Record the result and evidence.
4. Pick the highest level you can prove.
5. Track your confidence separately if unsure whether results are repeatable.

If you succeeded once by luck without knowing why it worked, mark level 1 or 2 and flag it for verification. Looking up documentation does not automatically lower your level; engineers consult docs constantly. What matters is knowing what to look up, evaluating answers critically, and verifying outcomes.

### 2.2. Separating Competency Level from Confidence

Competency is grounded in execution. Confidence reflects personal perception. The two can diverge:

- Competency 2, low confidence: able to do it, yet not practiced often enough.
- Competency 1, high confidence: potentially overestimating memorized trivia.
- Competency 3, moderate confidence: capable of solving problems while acutely aware of limits and risks.

Whenever competency and confidence diverge, design one more independent test.

## 3. `Database Fundamentals` Competency Map

The table below lists foundational competencies. Rate yourself 0–3 and record concrete evidence in the last column. You do not need to evaluate everything in one sitting; split it across sessions.

| Area | What Must You Prove? | Recommended Evidence |
|---|---|---|
| **A. DBMS & Architecture** | Distinguish database, DBMS, instance, schema, client/server; explain storage, query processor, and transaction manager basics | Architecture diagram and query lifecycle explanation |
| **B. Data Models** | Distinguish relational, document, key-value, and graph models; choose models per access pattern | Comparison table and justified decision |
| **C. Relational Design** | Identify entities, attributes, relationships, cardinality, PK, FK, and candidate keys | ERD and DDL |
| **D. Normalization** | Spot data duplication, functional dependencies, and anomalies; explain when denormalization makes sense | Table decomposition and anomaly examples |
| **E. Data Types & `NULL`** | Pick suitable types; understand precision, timezones, `NULL`, and three-valued logic | DDL and `NULL`-handling queries |
| **F. Integrity Constraints** | Use `NOT NULL`, `CHECK`, `UNIQUE`, `PK`, `FK`; distinguish single-row rules from multi-row invariants | Schema and invalid-data tests |
| **G. Core SQL** | Write `SELECT`, `JOIN`, `GROUP BY`, `HAVING`, subqueries, and scoped `INSERT`, `UPDATE`, `DELETE` | Query set with expected outputs |
| **H. Advanced SQL** | Apply CTEs, window functions, expressions, and analytical queries appropriately | Reports or tested queries |
| **I. Transactions** | Explain ACID, commit, rollback, and transaction boundaries | Multi-step scenario and rollback test |
| **J. Concurrency** | Identify lost updates, dirty/non-repeatable reads, deadlocks; pick isolation/locking | Reproducible concurrency test |
| **K. Indexes & Performance** | Select indexes by filter/join/order, read `EXPLAIN`, weigh write costs | Before/after plan comparison and measurements |
| **L. Security & Connectivity** | Use roles, least privilege, separate secrets, connection pools, and environment verification | Permission matrix, config, and access tests |
| **M. Backup & Data Lifecycle** | Distinguish backup/replication, retention, archiving, and restore; understand RPO/RTO | Restore evidence and runbook |
| **N. Operations & Integration** | Monitor logs/metrics, handle connection failures, migrations, and app flows | Runbooks and sanitized logs |
| **O. Selection & Migration** | Compare solutions by workload, cost, portability, and lock-in | Selection matrix and migration plan |
| **P. Data Warehousing & Analytics** | Distinguish OLTP/OLAP, fact/dimension, ETL/ELT, and analytical modeling | Star schema or small pipeline |

### 3.1. Personal Assessment Template

Copy this table into your study notes:

| Area | Level 0–3 | Existing Evidence | Next Action |
|---|---:|---|---|
| DBMS & Architecture | | | |
| Data Models | | | |
| Relational Design & Normalization | | | |
| Data Types & Integrity | | | |
| SQL | | | |
| Transactions & Concurrency | | | |
| Indexes & Performance | | | |
| Security & Connectivity | | | |
| Backup & Operations | | | |
| Selection, Migration & Analytics | | | |

Do not collapse all areas into a single average score too soon. A high average can mask a critical gap—for example, writing strong SQL while neglecting data protection or backup restoration.

## 4. Integrated Diagnostic Exercise

Complete this exercise in a dedicated learning database using synthetic data. The goal is observing how you handle a requirement end-to-end.

### 4.1. Scenario

A learning platform allows students to enroll in courses. Each course has a maximum capacity. Students can view course listings, enroll, cancel enrollments, and view their history. Multiple students can enroll concurrently; the system must never exceed capacity.

Assumptions:

- Each student holds at most one active enrollment per course.
- Course capacity is a positive integer.
- Cancelling an enrollment frees one seat exactly once.
- Requests may be retried after timeouts.
- This exercise omits payments, waitlists, and multiple campuses.

### 4.2. Task A — Requirements Analysis

Write at least five functional requirements and four non-functional requirements. Identify actors and use cases.

Example functional requirements:

- Students enroll in courses with remaining seats.
- Students view their own enrollments.
- Students cancel an active enrollment.
- System rejects duplicate enrollments.
- System never exceeds capacity.

Example non-functional requirements:

- Registration must remain safe under concurrent requests.
- Course listing queries must maintain acceptable response latency.
- Only authorized roles may modify course capacity.
- Data must be recoverable after failures.

### 4.3. Task B — Writing Invariants

Write concrete conditions, for example:

- Every enrollment references an existing student and an existing course.
- A student cannot hold two active enrollments for the same course.
- Active enrollment count never exceeds capacity.
- Repeated cancellation does not free multiple seats.
- Retried requests do not create duplicate enrollments.

Classify each invariant: constraint, transaction, conditional update, application rule, or reconciliation.

### 4.4. Task C — Schema Design

Create at least three tables:

- `students`: primary key and unique email.
- `courses`: primary key, course name, and capacity.
- `enrollments`: primary key, foreign keys, status, enrollment timestamp, and idempotency key.

Decide how to represent active enrollments. You may use a conditional `UNIQUE` constraint if the DBMS supports partial indexes, or design tables/keys tailored to your target DBMS.

### 4.5. Task D — Writing SQL

Independently write queries to:

1. List courses open for enrollment.
2. Count active enrollments per course.
3. Display courses alongside enrolled students.
4. Find courses that have reached capacity.
5. Look up a student's enrollment history.

Record expected outputs for each query on your test dataset.

### 4.6. Task E — Transactions and Concurrency

Design the enrollment operation so capacity checking and enrollment creation form one atomic unit. Never rely on a standalone `SELECT` count followed by a separate `INSERT` without locking or synchronization.

One implementation locks the course row inside the transaction, counts active enrollments, and inserts if seats remain. Another maintains an occupied-seat counter updated conditionally within the transaction. If using a counter, ensure it updates accurately across enrollments, cancellations, and manual edits.

Test two concurrent requests competing for the final seat. Only one request may succeed.

### 4.7. Task F — Indexes and Performance

Select indexes for at least two frequent queries. Explain:

- Filter columns and column order.
- Whether the index aids `JOIN` or `ORDER BY`.
- Added overhead on `INSERT`/`UPDATE`/`DELETE`.
- `EXPLAIN` output before and after adding the index.

Never declare an index beneficial simply because a single query seemed faster on a tiny table.

### 4.8. Task G — Security and Operations

- Create a role with only the privileges needed by the enrollment app.
- Separate schema admin rights from runtime privileges.
- Use a dedicated sandbox connection string.
- Create a backup.
- Restore to another database.
- Verify row counts and foreign keys post-restore.

### 4.9. Task H — Decision Summary

Write a short one-page note explaining:

- What is the most critical invariant?
- Which mechanism protects that invariant?
- What is the greatest concurrency risk?
- Which queries need indexes and why?
- What evidence proves the backup works?
- Which parts could you not complete independently yet?

## 5. Evaluating the Diagnostic Exercise

Apply the 0–3 scale from Section 2 to each category.

| Category | 0 — Unfamiliar | 1 — Guided | 2 — Independent | 3 — Analytical |
|---|---|---|---|---|
| Requirements Analysis | Cannot identify actors/rules | Lists following a template | Writes requirements and assumptions independently | Spots conflicting requirements and asks clarifying questions |
| Data Modeling | Cannot identify entities/relationships | Draws from examples | Designs ERD and keys independently | Explains cardinality and trade-offs |
| Integrity | Omits keys/constraints | Adds constraints with guidance | Selects appropriate constraints | Identifies limitations and adds transactions/reconciliation |
| SQL | Cannot complete basic queries | Adapts from examples | Writes and verifies results independently | Crafts clean queries handling edge cases |
| Transactions | Cannot define boundaries | Follows `BEGIN`/`COMMIT` templates | Ensures multi-step atomicity | Analyzes failures, retries, and external side effects |
| Concurrency | Misses race conditions | Understands after demonstration | Writes atomic updates or proper locks | Tests contention, deadlocks, and isolation |
| Indexing | Creates indexes arbitrarily | Follows hints | Picks indexes from workload and reads `EXPLAIN` | Measures read/write trade-offs and optimizes with evidence |
| Security/Operations | Uses improper accounts/rights | Configures with guidance | Separates roles and restores backups | Writes runbooks, audits rights, and rehearses recovery |
| Decision Rationale | States no reasoning | Repeats documentation | Explains choices with evidence | Compares alternatives and limitations |

### 5.1. Minimum Completion Threshold

This is a suggested learning benchmark, not a professional certification:

- Can explain the model and core invariants.
- Can create a schema with appropriate `PK`, `FK`, `UNIQUE`, and `CHECK`.
- Can write necessary `SELECT`/`JOIN`/`GROUP BY` queries.
- Executes enrollment inside a transaction or proper synchronization mechanism.
- Proves capacity cannot be exceeded via concurrency tests.
- Creates and restores a backup into an isolated environment.
- Explains runtime account privileges.

If data protection, transactions, concurrency, or backup restoration sit at level 0–1, prioritize strengthening them before taking responsibility for systems holding critical data.

## 6. Analyzing Competency Gaps

### 6.1. Not All Gaps Share the Same Priority

Evaluate each gap across four factors:

1. **Impact:** if this skill is missing, how severely can data or services be affected?
2. **Frequency:** does this skill appear routinely in daily work or projects?
3. **Dependency:** is this topic a prerequisite for other topics?
4. **Goal alignment:** does this skill connect directly to your next learning track?

For instance, unfamiliarity with a rarely used window function syntax is low priority. Not understanding transactions while building concurrent write systems is a high-impact gap.

### 6.2. Priority Matrix

| Impact if Missing | Goal Relevance | Priority |
|---|---|---|
| High | High | Study immediately |
| High | Low | Learn safely to baseline competence, then re-evaluate |
| Low | High | Add to specialization roadmap |
| Low | Low | Defer or study on demand |

### 6.3. Identifying Foundational Blind Spots

Gaps to address early:

- Confusing `PK` and `FK` or misunderstanding cardinality.
- Not knowing why `NOT NULL`, `UNIQUE`, and `CHECK` are needed.
- Running unscoped `UPDATE`/`DELETE` statements.
- Not understanding transactions and rollbacks.
- Using separate `SELECT` then `UPDATE` to reserve contended resources.
- Misunderstanding `NULL` and comparison semantics.
- Lacking backups or never having practiced restoring one.
- Sharing high-privilege accounts for application runtime.
- Failing to verify target databases before destructive commands.

These issues directly affect correctness, safety, and recoverability.

### 6.4. Distinguishing Knowledge Gaps from Missing Practice Environments

You may grasp a concept yet lack access or a DBMS to test it. Label accurately:

- **Knowledge gap:** do not understand or cannot explain yet.
- **Practice gap:** understand conceptually yet lack sandbox/hands-on evidence.
- **Experience gap:** practiced basic cases yet lack exposure to real edge cases.
- **Tooling gap:** unfamiliar with the appropriate tools.

Remediation differs for each. Practice gaps require sandboxes and drills; experience gaps require projects with edge cases; tooling gaps require practicing tools and reading docs; knowledge gaps require revisiting core concepts.

## 7. Choosing Your Next Specialization Track

Tracks below can be combined, though picking one primary focus for the next phase produces clearer deliverables.

### 7.1. Data Design and Relational Architecture

Fits if you enjoy business analysis, schema design, normalization, and integrity protection.

Topics to study deeply:

- Functional dependencies and higher normal forms.
- Data modeling for complex domains.
- Temporal data, auditing, and change history.
- Advanced constraints and schema migration strategies.
- Controlled denormalization.
- Data modeling across multi-domain systems.

Capstone deliverable: design a schema for a learning or commerce platform complete with ERD, data dictionary, migrations, constraints, and decision records.

### 7.2. Advanced SQL and Query Optimization

Fits if you frequently write queries, build reports, or need to reduce application latency.

Topics to study deeply:

- CTEs, recursive queries, and window functions.
- Join strategies and query planning.
- B-tree, hash, GIN/GiST, or engine-specific indexes.
- Statistics, cardinality estimation, and query plans.
- Partitioning and materialized views.
- Representative benchmarking and measuring p95/p99 latency.

Capstone deliverable: a reporting query suite over synthetic data with index design, before/after execution plans, and read/write cost analysis.

### 7.3. Transactions, Concurrency, and Distributed Systems

Fits if you build multi-user apps handling orders, bookings, payments, or concurrent data streams.

Topics to study deeply:

- Isolation levels and anomalies.
- Row/table locks, deadlocks, and retries.
- Optimistic and pessimistic concurrency.
- Idempotency, outbox, and inbox patterns.
- Replication, consistency, and failover.
- CDC, event ordering, and duplicate event handling.

Capstone deliverable: a booking or inventory reservation service tested against race conditions, retries, duplicate events, and recovery workflows.

### 7.4. Database Administration and Operational Platforms

Fits if you want ownership over reliability, security, backups, performance, and recoverability.

Topics to study deeply:

- DBMS installation, configuration, and upgrades.
- Roles, authentication, authorization, and auditing.
- Backups, point-in-time recovery, and restore rehearsals.
- Replication, high availability, and failover.
- Connection pooling, capacity planning, and resource management.
- Monitoring, alerting, incident response, and automation.

Capstone deliverable: a sandbox DBMS configured with least-privilege roles, dashboards, backup/restore runbooks, recovery drills, and operational guides.

### 7.5. NoSQL and Multi-Model Architecture

Fits when workloads center on document, key-value, graph structures, or specialized distribution needs.

Topics to study deeply:

- Document modeling and embedding vs. referencing.
- Key design, partition keys, and access patterns.
- Graph traversal and multi-hop relationships.
- Consistency, replication, and conflict resolution.
- TTL, indexing, and schema evolution.
- Polyglot persistence and operational costs of running multiple datastores.

Capstone deliverable: implement a concrete feature using a document or key-value store, compare it with a relational design, and justify why that choice fits.

### 7.6. Data Warehousing and Data Engineering

Fits if you want to build pipelines, analytical models, and reporting platforms.

Topics to study deeply:

- OLTP vs. OLAP.
- Star schemas, facts, and dimensions.
- Grain, surrogate keys, and slowly changing dimensions.
- ETL/ELT, CDC, and data quality checks.
- Partitioning, columnar formats, and Parquet.
- Lineage, orchestration, and pipeline testing.

Capstone deliverable: an end-to-end pipeline from synthetic transactional data to a star schema and dashboard with data quality checks.

### 7.7. Solution Selection and Data Architecture

Fits if you compare DBMSs, make technology choices, or plan migrations.

Topics to study deeply:

- Workload characterization.
- Consistency, availability, and scalability trade-offs.
- Total cost of ownership.
- Vendor lock-in and data portability.
- Migration strategies, CDC, and cutovers.
- Security, compliance, and data residency.

Capstone deliverable: an architecture decision record comparing at least two options across workload, criteria, trade-offs, cost, and exit plans.

## 8. Choosing Tracks by Role and Goal

| Near-Term Goal | Priority Competencies | Primary Track |
|---|---|---|
| Backend developer | SQL, schemas, transactions, concurrency, connection pools | Advanced SQL & Transactions |
| Data analyst | SQL, aggregations, data quality, analytical modeling | Advanced SQL & Data Warehousing |
| Data engineer | ETL/ELT, CDC, warehousing, partitioning, pipelines | Data Warehousing & Data Engineering |
| Database administrator | Security, backup/restore, HA, monitoring, tuning | Administration & Operations |
| Platform engineer | Automation, reliability, connectivity, observability, recovery | Administration & Operational Platforms |
| Solution architect | Workloads, data models, DBMS selection, portability | Solution Selection & Data Architecture |
| NoSQL/backend specialist | Access patterns, document/key-value/graph, consistency | NoSQL & Multi-Model |
| Application architect | Domain models, integrity, transaction boundaries, integration | Data Design & Distributed Systems |

This table is a guide only. A single role often spans multiple tracks; pick the focus matching your expected work over the next 3–6 months.

## 9. Building Your Next Study Roadmap

### 9.1. Pick an Output-Focused Goal

Good goals describe a concrete, verifiable artifact or capability. Examples:

- "Independently design schemas and migrations for a course registration app."
- "Optimize three slow queries and explain improvements using execution plans."
- "Build a reservation transaction that never exceeds capacity under concurrent requests."
- "Take a backup and prove it restores within target recovery time."
- "Compare PostgreSQL against a document database for a concrete workload."

Avoid vague goals like "learn advanced databases," which lack completion criteria.

### 9.2. Break It into Phases

A realistic roadmap includes:

1. **Shore up foundations:** address high-impact level 0–1 gaps.
2. **Focused study:** pick one primary topic and one trusted reference.
3. **Small drills:** build exercises with clear inputs, outputs, and tests.
4. **Integrated project:** apply concepts to a realistic problem.
5. **Measure and critique:** verify outputs, note trade-offs, and document limits.
6. **Review:** re-solve a portion without referencing solutions.

### 9.3. Sample Four-Week Schedule

| Week | Focus | Deliverable |
|---|---|---|
| 1 | Self-assess, pick track, fix one foundational gap | Competency table and concrete goal |
| 2 | Deep-dive into one topic and complete small drills | Scripts, diagrams, or test reports |
| 3 | Build an integrated project | Working implementation using synthetic data |
| 4 | Test, measure, document, and re-assess | Test results, README/runbook, updated scorecard |

If you only have a few hours weekly, stretch the schedule to six or eight weeks. Keep deliverables intact while reducing parallel tasks.

### 9.4. Time Allocation

A suggested breakdown:

- 20% reading and taking concept notes.
- 50% hands-on practice in a sandbox.
- 20% testing, measuring, and debugging.
- 10% writing down lessons learned and reflecting on outcomes.

Adjust ratios per topic. For backup operations, hands-on restore drills and recovery verification demand far more time than reading theory.

## 10. Learning Evidence Portfolio

A structured portfolio makes progress visible and prevents re-learning from scratch.

### 10.1. Suggested Portfolio Structure

```text
database-learning-portfolio/
  README.md
  requirements/
    problem-statement.md
    assumptions.md
  design/
    erd.md
    data-dictionary.md
    decisions.md
  schema/
    migrations/
    seed/
  sql/
    queries/
    reports/
  tests/
    integrity/
    concurrency/
    recovery/
  operations/
    backup-restore-runbook.md
    access-matrix.md
  results/
    query-plans/
    test-results/
    reflections.md
```

This layout is illustrative. Adapt it to your project while preserving a clear path from requirements to design, implementation, and verification.

### 10.2. What to Include

- Problem goals and assumptions.
- ERD and relationship explanations.
- DDL, migrations, and fixtures.
- Representative queries with expected results.
- Constraint and transaction tests.
- Concurrency or failure tests where applicable.
- Execution plans and timings if studying performance.
- Backup/restore evidence if studying operations.
- Technical decisions, alternatives, and trade-offs.
- Explicit notes on unsupported features or untested scope.

### 10.3. Protecting Data in Your Portfolio

Use strictly synthetic data. Never commit production dumps, credentials, private keys, tokens, personal data, or screenshots displaying real records. Scrub secrets from logs and test outputs before sharing.

## 11. Self-Testing After Completing a Track

After finishing a study phase, do not simply reread notes. Repeat a similar exercise while changing the data or requirements.

Examples:

- Expand a single-warehouse model to multiple warehouses.
- Add waitlists to course registration.
- Support cancellation and re-enrollment.
- Swap customer-filtered queries for status-and-time queries.
- Scale dataset size significantly.
- Introduce concurrent requests and retries.
- Restore onto a different DBMS version in a supported environment.

If you can succeed only when keeping the original example unchanged, the knowledge has not fully transferred into applied capability. Adapting models, writing new tests, and explaining changes proves genuine progress.

## 12. Common Mistakes in Self-Assessment and Track Selection

| Mistake | Consequence | Fix |
|---|---|---|
| Scoring based on having read material | High scores paired with low hands-on ability | Require concrete evidence per competency |
| Trying to hit level 3 everywhere | Scattered study, unfinished tracks | Build a firm baseline, pick one deep track |
| Studying only SQL syntax | Gaps in design, transactions, and operations | Use an end-to-end project from requirements to backup |
| Skipping constraints because app validates | Bad data written by concurrent/other writers | Enforce invariants in the database where appropriate |
| Testing only single requests | Misses race conditions | Test contention and retries |
| Creating indexes without measuring | Higher write cost and storage bloat | Benchmark workloads before/after |
| Creating backups without testing restores | Unknown whether backups actually work | Periodically restore into an isolated environment |
| Picking tracks by trendy tech names | Learning disconnected from goals | Start from workloads and target roles |
| Switching topics constantly | Zero completed projects | Commit to one deliverable over 3–6 weeks |
| Omitting limitations | Readers misjudge verified scope | State explicitly what was and wasn't tested |

## 13. Foundational Knowledge Self-Test

Answer before checking the suggested solutions. For practical questions, write examples or draw diagrams instead of reciting definitions.

**Question 1.** Distinguish between DBMS, database, schema, and database instance.

**Question 2.** Name one scenario where a relational model fits better than a document database and explain why.

**Question 3.** Distinguish between primary key, candidate key, and foreign key.

**Question 4.** Give an example of an update anomaly caused by redundant table design and explain how normalization mitigates it.

**Question 5.** Why is `NULL` not equivalent to `0` or an empty string?

**Question 6.** Choose data types for money, event timestamps, and identifiers; explain key precautions.

**Question 7.** Distinguish between `CHECK`, `UNIQUE`, and `FOREIGN KEY`.

**Question 8.** Write a query counting enrollments per course and displaying only courses with at least 20 students.

**Question 9.** Why shouldn't user input strings be concatenated directly into SQL statements?

**Question 10.** Explain the four ACID properties using a money transfer or course enrollment example.

**Question 11.** A transaction reads available seats and then inserts an enrollment. Why can overbooking occur?

**Question 12.** Distinguish between pessimistic locking and optimistic concurrency.

**Question 13.** What query patterns does a composite index on `(customer_id, created_at)` typically support?

**Question 14.** Why can indexes slow down `INSERT` and `UPDATE`?

**Question 15.** What does `EXPLAIN` show, and why must statistics be inspected?

**Question 16.** Distinguish between backups and replication. Why does replication not replace backups?

**Question 17.** Which two operational questions do RPO and RTO answer?

**Question 18.** Why should runtime accounts have least privilege and stay separate from migration roles?

**Question 19.** Name two risks when migrating data between two different DBMS engines.

**Question 20.** Pick one specialization track from this lesson. State an output goal, three target competencies, a project, and completion evidence.

### Suggested Answers

1. A DBMS is the data management software; a database is an organized collection of data; a schema defines structures/objects; an instance refers to the running DBMS process/environment depending on product terminology.
2. Example: course registration involving `student`, `course`, `enrollment`, and uniqueness/foreign-key constraints; relational fits when joins and cross-table referential integrity are central.
3. A primary key is the candidate key chosen as the main identifier; a candidate key is a minimal set of attributes uniquely identifying rows; a foreign key references a key in another table.
4. Repeating supplier addresses across order lines risks updating one line and missing others; extract suppliers into a separate table and link by key.
5. `NULL` represents missing/unknown/not-applicable; `0` and `''` are concrete values. Compare `NULL` using `IS NULL` or `IS NOT NULL`.
6. Money uses `DECIMAL`/`NUMERIC`; timestamps use appropriate timestamp types and timezone rules; identifiers use integer/`UUID` per requirements rather than display length.
7. `CHECK` validates row expressions; `UNIQUE` prevents duplicate values/combinations per DBMS semantics; `FOREIGN KEY` guarantees references point to valid rows.
8. Example: `SELECT course_id, COUNT(*) FROM enrollments WHERE status = 'ACTIVE' GROUP BY course_id HAVING COUNT(*) >= 20;`
9. Risks SQL injection, escaping bugs, and semantic errors; always use parameterized queries.
10. Atomicity: all steps succeed or fail together; Consistency: constraints remain satisfied; Isolation: concurrent transactions do not corrupt state; Durability: committed changes survive crashes per DBMS guarantees.
11. Two requests can both read the last seat before either writes; requires locking or conditional `UPDATE`/atomic counter inside a transaction.
12. Pessimistic locking locks resources prior to modification; optimistic concurrency verifies version/state at update time and handles conflicts if data changed.
13. Filtering by `customer_id` and sorting/filtering by `created_at`, depending on column order and exact query predicates.
14. Data writes must also maintain affected indexes, adding I/O, CPU, and storage overhead.
15. `EXPLAIN` reveals the planned query execution; statistics help the optimizer estimate rows and costs, and stale statistics lead to poor plans.
16. Backups capture recoverable copies at a point in time/scope; replication maintains near-real-time copies. Accidental deletes or bad writes replicate to replicas too.
17. RPO defines maximum tolerable data loss; RTO defines target service recovery time.
18. Reduces blast radius if an app or credential is compromised; migrations require broader DDL privileges than runtime needs.
19. Differences in data types/precision/timezones/collations/`NULL` semantics; differences in SQL dialects, constraints, transactions, and engine-specific features.
20. Answers depend on the chosen track. Include measurable goals, relevant skills, a runnable project, and test/documentation evidence.

## 14. Personal Study Plan Template

Fill in the fields below after finishing your self-assessment. Keep this template in your portfolio or study notebook.

| Field | What to Record |
|---|---|
| 3–6 month goal | Target role or outcome |
| Primary specialization | One track from Section 7, or a justified combination |
| Top three priority gaps | Name concrete skills, not generic chapter names |
| Current evidence | Links to diagrams, scripts, tests, reports, or runbooks |
| Practical project | Problem statement, scope, and synthetic dataset |
| Completion criteria | Verifiable behaviors, tests, or metrics |
| Weekly time budget | Realistic hours sustainable each week |
| Re-assessment date | Concrete date after one learning phase |
| Risks / limits | Untested areas or topics needing mentorship |

### 14.1. Sample Plan for SQL and Performance

- **Goal:** independently analyze and optimize reporting queries over synthetic datasets.
- **Gaps:** window functions, composite indexes, reading execution plans.
- **Project:** build a synthetic retail database with several hundred thousand rows.
- **Deliverables:** five reporting queries, before/after execution plans, timing measurements, and index cost notes.
- **Completion criteria:** accurate query outputs, boundary tests, and clear explanations of why plans changed.

### 14.2. Sample Plan for Operations

- **Goal:** operate a recoverable sandbox DBMS.
- **Gaps:** roles, backup/restore, monitoring, and connection pooling.
- **Project:** deploy a sandbox database with an isolated runtime account.
- **Deliverables:** permission matrix, backups, restore rehearsal, dashboards, and runbook.
- **Completion criteria:** restore into a fresh database, reconcile data, and meet self-defined recovery time target.

## 15. Lesson Completion Checklist

- [ ] I rated myself 0–3 for every competency group.
- [ ] Every major score has supporting evidence or explicitly notes missing evidence.
- [ ] I distinguished knowledge gaps, practice gaps, experience gaps, and tooling gaps.
- [ ] I completed the diagnostic exercise or noted unfinished tasks.
- [ ] I identified high-impact foundational blind spots.
- [ ] I chose one primary specialization track.
- [ ] I have a concrete 3–6 month deliverable goal.
- [ ] I broke my goal into achievable phases.
- [ ] I have a hands-on project using synthetic data.
- [ ] I know what evidence to gather for my next re-assessment.
- [ ] I excluded real data, secrets, and credentials from my portfolio.
- [ ] I clearly documented limits and untested areas.

## Key Takeaways

- Self-assess based on what you can explain, execute, and verify—not how many lessons you read.
- Apply a consistent 0–3 scale and record evidence per competency.
- Prioritize gaps affecting integrity, transactions, concurrency, security, and recoverability.
- Choose a specialization track grounded in career goals and workloads rather than chasing buzzwords.
- A single small project with tests, metrics, and docs provides stronger evidence than scattered exercises.
- Repeat self-assessment after each phase to adjust your roadmap based on real progress.
