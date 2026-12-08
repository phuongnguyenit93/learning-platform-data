# User Documentation, Design Documentation, and Verifiable Examples

A program may run properly on its author's machine yet still be very hard to use, hand over, and maintain. Users do not know which version to install, which commands to run, or how to recover from errors. Other developers do not know why the system chose a particular data structure, API, or transaction design. Testers cannot confirm whether an example in documentation actually executes. **Software documentation** closes those gaps when written for the right audience and anchored in verifiable evidence.

Consider a hypothetical application *TaskBox* for adding, viewing, and completing tasks. A newcomer asks: "How do I create my first task?" A maintainer asks: "Why must IDs be unique, how is data stored, and what happens if two processes write concurrently?" A tester asks: "Can the add-task example be executed and checked against expected outcomes?" All three are talking about TaskBox, yet they need **three distinct documentation artifacts**.

~~~text
                     Software System
                            |
           +----------------+----------------+
           |                |                |
           v                v                v
      User Docs        Design Docs    Verifiable Examples
      (How to?)        (Why this?)      (How proven?)
           |                |                |
         Steps         Architecture,     Input -> run
      and results     data, invariants,  -> assertion
                         trade-offs
           |                |                |
           +----------------+----------------+
                            |
               All must match version,
               environment, and code behavior
~~~

This lesson **"User Documentation, Design Documentation, and Verifiable Examples"** belongs to the **Software Development** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. It links specification thinking, logic, algorithms, data structures, complexity, operating systems, networking, and databases to real-world software development, testing, and operations. No additional notes outside the course scope are assumed.

The following examples use standard Python and illustrative commands. The lesson consistently distinguishes **runnable code from pseudocode or proposed formats**; illustrative examples must not be taken as proof that the hypothetical TaskBox app is already deployed in reality.

## 1. Learning objectives

After this lesson, learners can:

1. Explain documentation as **part of a software system's interface and contract**.
2. Distinguish the goals, audiences, and structures of **user docs, design docs, API references**, and verifiable examples.
3. Select **tutorial, how-to, reference, or explanation** formats matching the question being answered.
4. Write guides containing **preconditions, steps, outputs, success criteria, and common errors**.
5. Document CLI/API commands with parameters, units, validity rules, outputs, and error states.
6. Present architecture through components, interfaces, data flows, trust boundaries, and constraints.
7. Write an *Architecture Decision Record* (ADR) with context, alternatives, rationale, trade-offs, and consequences.
8. Distinguish **design assumptions, verified properties, requirements, and planned work**.
9. Create reproducible examples specifying **environment, inputs, execution commands, and expected output**.
10. Express preconditions, postconditions, and invariants using **assertions** or tests.
11. Apply **doctests, unit tests, integration tests, and contract tests** within appropriate scopes.
12. Distinguish **syntactically valid examples** from **semantically accurate, verified examples**.
13. Handle OS differences, runtime versions, initial data state, time, and networking to improve reproducibility.
14. Combine mocks/fakes, fixtures, seeds, and isolation when examples depend on external systems.
15. Integrate snippets/docs into appropriate **CI or docs-as-code** workflows.
16. Write security- and privacy-conscious content without embedding real secrets or uncontrolled destructive commands.
17. Organize documentation for searchability, readability, accessibility, and newcomer onboarding.
18. Govern **versioning, ownership, review, release, deprecation**, and maintenance lifecycles.
19. Evaluate documentation by accuracy, freshness, task coverage, usability, and verifiability.
20. Spot common pitfalls such as vague API promises, outdated diagrams, snippets missing imports, or fabricated outputs.
21. Design **documentation that enables others to make changes safely**, rather than merely describing the status quo.
22. Complete practice exercises building all three documentation types for one small product.

## 2. The role of documentation in software engineering

### 2.1. Turning tacit knowledge into shared knowledge

A program's author may implicitly know which directory a command must run from, how input data is formatted, which filesystem permissions are needed, or how the system behaves offline. Other readers lack that hidden context.

Useful documentation clarifies: **who needs to know what, to accomplish what, in which environment and version?** Quality is not measured by page count. A 20-line quick start with clear verification steps can outperform a hundred pages of vague prose.

### 2.2. Documentation is part of the interface contract

An API is more than endpoint names: it includes inputs, outputs, auth rules, error states, idempotency, versioning, limits, and completion semantics. If documentation claims a request timeout means nothing was processed, yet the server can commit before losing the response, the documentation **misrepresents the system**.

Similarly, CLI documentation claiming a flag is "dry-run only" when the command actually deletes real files is a severe user-interface defect.

### 2.3. Documentation does not replace code or tests

A page stating "this command always works" does not make the command correct. A polished architecture diagram does not prove data constraints are enforced. Documentation needs a **verification path via code, tests, models, or empirical observation**. When code and documentation conflict, investigate and fix the wrong source rather than assuming one side is always right.

### 2.4. Documentation serves both usage and change

User docs help complete tasks today. Design docs guide what can change tomorrow without breaking key invariants. Verified examples act as **re-runnable evidence** during refactoring, upgrades, or bug fixes.

### 2.5. Audience dictates requirements

| Audience | What they typically need | What not to force them to read |
|---|---|---|
| Newcomer | Install, run, and achieve first success | Full architectural history |
| Regular user | Standard workflows, error codes, practical tips | Unnecessary internal algorithm details |
| Integrator | API contracts, schemas, auth, request/response samples | Irrelevant UI walkthroughs |
| Maintainer developer | Modules, data models, invariants, ADRs, trade-offs | Step-by-step UI button clicks |
| Operator/SRE | Deployment, backup, rollback, monitoring, troubleshooting | Assumptions that dev always mirrors production |
| Reviewer/QA | Measurable requirements, acceptance criteria, tests | Claims of "tested" without methodology |

One document can link to others rather than duplicating every detail for every audience.

## 3. Distinguishing three types of content

### 3.1. User documentation

Answers: **How do I achieve my goal?**

TaskBox example: installing the tool, adding a task, listing tasks, completing a task, resolving "cannot write file" errors. Structure typically covers preconditions, steps, expected output, and troubleshooting.

User docs do not need to explain full index structures or algorithms unless doing so directly affects usage.

### 3.2. Design documentation

Answers: **How is the system structured, why was it chosen, and what invariants must hold when editing?**

TaskBox example: why was initial storage JSON instead of SQL? How are unique IDs guaranteed? Are two concurrent writer processes supported? When are migrations required? If the file format changes, how is backward compatibility handled?

This targets developers, reviewers, implementers, and operators. It should clearly mark **current implemented state, proposed design, or accepted decisions**.

### 3.3. Verifiable examples

Answers: **How can the described behavior be confirmed accurately?**

~~~text
Input: empty task list
Action: add task "Learn SQL"
Expected: list has one task, completed=False, unique ID
Verification: run test with assertions and verify exit code
~~~

A pretty code block is insufficient: it requires **environment, concrete inputs, execution method, and expected output/postconditions**. If a snippet is pseudocode, label it explicitly as such.

### 3.4. Four organizational modes: tutorial, how-to, reference, explanation

| Mode | Core question | Typical elements |
|---|---|---|
| **Tutorial** | Guide me through a small learning journey | Ordered steps, guaranteed first success |
| **How-to guide** | How do I accomplish specific task X? | Steps, prerequisites, error handling |
| **Reference** | What do exact fields/parameters/commands mean? | Symbol tables, values, errors, limits |
| **Explanation** | Why was this mechanism or decision chosen? | Principles, constraints, and trade-offs |

Practical guides and explanations complement each other; do not force newcomers to read every ADR before running their first command.

### 3.5. Comparison table

| Criterion | User documentation | Design documentation | Verifiable example |
|---|---|---|---|
| Audience | Users/integrators/operators | Developers/reviewers/maintainers | Learners/QA/CI |
| Purpose | Complete tasks | Protect architecture and decisions | Confirm behavior |
| Material | Commands, UI, config, errors | Diagrams, data flows, ADRs, invariants | Setup, inputs, outputs, assertions |
| Sign of success | Newcomer succeeds independently | Maintainer knows how to edit safely | Tests/observable checks pass |
| Risk | Missing steps or wrong-version flags | Missing context and rationale | Missing dependencies or fabricated output |

### 3.6. Never confuse intent with current state

A page with status *Proposed* is only an option under review; status *Implemented* describes a built and verified solution. Design docs lacking status or version can mislead operators into treating future diagrams as running production systems.

### 3.7. API reference is its own interface

API references demand high accuracy in signatures, types, units, errors, validation, and authentication. Parts can be generated from schemas/code, yet explanations of behavior and business limits still require human review.

## 4. Defining readers, tasks, and success criteria

### 4.1. What do readers already know?

Determine familiarity with terminals, Git, JSON, HTTP, operating systems, install permissions, and test data. Restarting a process on a personal laptop carries vastly different safety requirements than doing so in production.

### 4.2. Writing measurable goals

**Vague:** "Learn task management easily."

**Measurable:** "In the TaskBox demo environment, in three actions, the reader creates task 'Learn SQL', observes it in the list, and completes it without creating duplicates."

This goal defines what success looks like.

### 4.3. Distinguishing preconditions from actions

**Preconditions:** installed runtime version, current working directory, write permissions in demo folder, no production data, required dependencies ready.

**Action:** running a specific command or calling an API.

**Postconditions:** which output, exit code, or data state must change.

### 4.4. Specifying units and time

Is timeout `30` in seconds or milliseconds? Is size `5` in MB or MiB? If timestamps exist, are they UTC or offset-based? Ambiguous units cause failures when readers follow instructions literally yet miss the intended unit.

### 4.5. Every step should have a check

~~~text
Step: create task named "Learn SQL"
Expected: command outputs a non-empty ID
Check: list displays exactly one task carrying the created ID
On error: check data directory, write permissions, and command syntax
~~~

"Set up successfully" has no verification value if readers do not know what to observe.

### 4.6. Do not turn demo data into a hazard

Examples should use demo namespaces, temporary files, dummy IDs, and sandbox endpoints. Never include real tokens, real passwords, or unguarded data-deletion commands. When documenting dangerous commands, state effects, preconditions, and reversibility if any.

## 5. Structure of a good user guide

### 5.1. Content template

~~~markdown
# Completing your first task

**Applies to:** TaskBox v1.x, Python 3.11+.
**Audience:** CLI newcomers.
**Outcome:** Create, inspect, and complete one demo task.

## Before you begin
- Python installed, write permission to a demo directory.
- Do not use sensitive data.

## Steps
1. Verify version/installation.
2. Add a task with a sample title.
3. List tasks to get the ID and inspect status.
4. Mark completed.
5. List tasks again.

## Expected result
The task shows completed=true with no duplicate records.

## Troubleshooting
- Invalid ID: re-check the task list.
- Permission denied: choose a writable directory.

## Next steps
CLI reference and backup procedures.
~~~

This is a **layout template**, not evidence that real TaskBox commands exist. An actual guide replaces general steps with tested real commands.

### 5.2. Put the first win near the top

A quick start for newcomers should not demand reading full architecture or standing up a large cluster if a simple local trial exists. Prioritize a small yet **observable** result.

### 5.3. Express one purpose per step

"Configure everything and create a task" is not one step. Split it: check version, create data directory, run command, verify output. If environment variables are used, explain where they are set and when they take effect.

### 5.4. Commands and error codes

CLI docs should list required flags, defaults, quoting paths with spaces, exit codes, and error messages. HTTP/API docs need methods, endpoints, authentication, request bodies, response schemas, and status code semantics.

### 5.5. Environments can differ

POSIX shell commands do not necessarily run verbatim on PowerShell. Explicitly state the target shell or provide verified equivalents per environment. Inside containers, storage paths and volume permissions differ from host machines.

### 5.6. Error guidance must be actionable

**Weak:** "Command failed, try again."

**Better:** "Unable to write demo data: check directory permissions, free disk space, and config path; do not run existing-data deletion commands to fix an undiagnosed error."

### 5.7. Searchability and accessibility

Clear headings like "Exporting data" or "Write permission denied" aid search better than "Some issues." Use hierarchical headings, tables with headers, text captions for diagrams, and never rely solely on color as a signal.

### 5.8. Do not rely on screenshots alone

UI screenshots go stale and are hard to search. Describe button labels, functional regions, and result states in text. On narrow screens, UI layouts may reflow.

### 5.9. Make document version explicit

A flag that existed in v1 but changed in v2 needs deprecation status and a migration path. Undated pages lead search-engine visitors straight to obsolete commands.

## 6. Design documentation: explaining the system and defending decisions

Design docs are more than class lists or pretty diagrams. They clarify **problems, requirements, boundaries, alternatives, invariants, rejected options, and how suitability is proven**.

### 6.1. Start from problem and scope

TaskBox v1 example:

> The system allows one user to manage up to a few hundred tasks on a single machine, working offline. Multi-device sync and concurrent multi-process writes are not yet supported. Data must persist after program exit.

Such statements are valuable because they **bound scope**. When multi-user or cloud sync is later added, maintainers know which assumptions must be re-evaluated.

### 6.2. Functional and non-functional requirements

**Functional:**

- Add a task with non-empty content.
- List tasks by ID.
- Transition a task from incomplete to completed.
- Save and load data.

**Non-functional and constraints:**

- No network required for offline mode.
- A successful write must survive process restart per durability contract.
- Task IDs are unique within one data store.
- Enforce file/title size limits to prevent unbounded memory consumption.
- Return clear errors if files cannot be read or written.

Never write "high performance" as a verifiable requirement. If performance matters, state thresholds, workload, environment, and measurement method—e.g., "p95 latency listing 1,000 tasks on machine config X is under Y ms," with X/Y measured or approved rather than invented.

### 6.3. Structure of a design document

~~~markdown
# Design: TaskBox v1 data persistence

Status: Proposed / Accepted / Implemented
Owner: responsible team
Applies to: TaskBox v1.x

## Problem and goals
## Non-goals
## Assumptions and constraints
## Functional/non-functional requirements
## Component model and data flow
## Data model, API, and invariants
## Alternatives considered
## Chosen option and rationale
## Failure modes, security, operations
## Migration and compatibility
## Testing and acceptance criteria
## Remaining risks / open questions
~~~

Not every project requires every heading, yet every major design doc needs **context and pass/fail evaluation criteria**, not conclusions alone.

### 6.4. Components and responsibilities

~~~text
              +----------------------+
CLI / UI ---> | Task Application     |
              | - validate input     |
              | - orchestrate flow   |
              +----------+-----------+
                         |
                         v
              +----------------------+
              | Task Repository      |
              | - read/write         |
              | - validate schema    |
              +----------+-----------+
                         |
                         v
              +----------------------+
              | Storage Adapter      |
              | JSON file / DB       |
              +----------------------+
~~~

**This is a proposed architecture diagram**, not evidence that current code uses these exact classes. If marked `Implemented`, verify against actual implementation and interface names.

Layering is not meant to multiply classes for aesthetics; it isolates business rules from storage mechanics. Swapping JSON for a database does not force rewriting UI and validation entirely.

### 6.5. Data model and invariants

A task may be represented as:

~~~json
{
  "id": 7,
  "title": "Learn SQL",
  "completed": false
}
~~~

Example invariants:

1. `id` is a positive integer, unique within the store.
2. `title` after whitespace normalization is non-empty and under the agreed length limit.
3. `completed` is a boolean, never the string `"false"`.
4. Requesting completion of a non-existent task returns an error instead of silently creating one.
5. Failed writes must never leave the file unrecoverable under the durability policy.

These properties must be reflected in code, tests, and references. A sample JSON snippet alone does not specify an entire schema.

### 6.6. Data flow and failure modes

A save operation:

~~~text
User action
   ↓
Validate input
   ↓
Load current tasks
   ↓
Check business invariants
   ↓
Apply state transition
   ↓
Persist result
   ↓
Return confirmation / error
~~~

Potential failure points: missing file, invalid schema, permission denied, disk full, mid-write crash, concurrent external modification. For single-process systems, explicitly state **concurrent writes are out of scope** instead of promising lost-update protection without transactions or locks.

### 6.7. Storage decision: flat file or DB?

| Option | Strengths | Limitations and risks |
|---|---|---|
| JSON file | Readable, offline, no server | Large files, concurrent writes, crash consistency |
| SQLite | Transactions, constraints, queries | Schema migrations, locking, file operations |
| DB server | Multi-client, centralized ops | Network, credentials, server/cost, recovery |
| In-memory only | Simple for demos | Data lost on exit |

Base choices on **audience, size, concurrency, durability, and growth plans**, rather than concluding "a database is always better" or "JSON is always enough."

### 6.8. What remains unproven

Design docs should distinguish:

- **Measured:** benchmark results with stated conditions and environment.
- **Tested:** which tests verify which behaviors.
- **Assumed:** workload forecasts or unverified requirements.
- **Decided:** chosen option under trade-offs.
- **Proposed:** unimplemented changes.
- **Remaining risk:** unhandled scenarios.

A decision to "use JSON because there is one user" does not prove "one user will never launch two processes." Record explicit boundaries.

### 6.9. Designing at the right level of detail

Hard-to-change areas with broad dependencies deserve deep coverage: schema migrations, data ownership, consistency, security boundaries, and error policies. Simple internal helpers may need only names and signatures. The goal is **reducing future decision and change costs**, not copying every line of code into Markdown.

## 7. Architecture Decision Records (ADRs)

An **ADR** is a concise document recording **one significant architectural decision** with its context and trade-offs. When designs change, ADRs let future engineers understand why the old choice existed before altering it.

### 7.1. Fields to include

- Stable ID or title.
- Date/version context.
- Status: `Proposed`, `Accepted`, `Superseded`, `Rejected`, etc., per convention.
- Problem and constraints.
- Viable alternatives.
- Decision and rationale.
- Trade-offs/positive and negative consequences.
- Migration/compatibility impact.
- Verification method or revisit criteria.
- Link to the superseding ADR if replaced.

### 7.2. Example ADR for TaskBox

~~~markdown
# ADR-001: Store tasks in a JSON file for the prototype

Status: Accepted
Context: TaskBox v1 serves one user, offline, small data,
without multi-process concurrent write support.

Options:
A. JSON file in user directory
B. SQLite database
C. In-memory only

Decision:
Choose A for v1 to minimize setup requirements.

Consequences:
- Easy to back up and inspect.
- Must validate schema on load.
- Does not claim safety under concurrent writers.
- Must inspect write behavior during power loss/crash.
- Re-evaluate B when workload or concurrency increases.

Verification:
- Unit tests for serialize/deserialize.
- Tests for empty data, schema errors, and I/O failures.
- Integration test saving and reloading after restart.
~~~

This is a **sample ADR**, not evidence of a real deployed app. An ADR earns its keep when "why" and re-evaluation triggers are clear.

### 7.3. Do not record only the winning option

"Chose SQLite because it is better than JSON" offers no help to reviewers. Evaluate across criteria: transactions, schema integrity, scale, deployment complexity, concurrency, and backups. Acknowledging why JSON fits a narrow scope is perfectly valid.

### 7.4. Decisions are not permanent

When multi-user or multi-process updates arrive, old ADRs can become `Superseded`. Never erase rationale history; add a new ADR with links and migration notes. This builds a **traceable decision log** rather than conflicting conclusion files.

### 7.5. ADRs do not replace all detailed design

ADRs explain decisions. API references specify exact interfaces. Larger design docs detail flows, components, and test plans. One short ADR cannot replace a full threat model or data-migration runbook on complex systems.

## 8. Verifiable API, CLI, and contract documentation

### 8.1. CLI command documentation

A demo command can be specified as:

~~~text
taskbox add --title <string>
  Purpose: create a new task
  Required: --title non-empty
  Success: print new ID, exit code 0
  Failure: return non-zero exit code and secret-free error message
  Side effect: persist data to the selected TaskBox store
~~~

If the tool is unimplemented, this is a **proposed specification**, not a live run transcript. Once implemented, syntax can be verified via help output and contract tests.

### 8.2. Request and response contracts

Hypothetical API:

~~~http
POST /v1/tasks
Content-Type: application/json
Authorization: Bearer <demo-token>

{"title":"Learn SQL"}
~~~

Success response *per proposed design*:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":7,"title":"Learn SQL","completed":false}
~~~

State clearly that this is **illustrative syntax** and generated IDs may vary. Never embed real tokens in lessons; `<demo-token>` is a placeholder unusable for real auth.

### 8.3. Fields needed in API references

| Field | Question to answer |
|---|---|
| Method/path | Which endpoint and version? |
| Authentication | Who may call it, which token is required? |
| Request schema | Which fields are required/optional, types, units, max lengths? |
| Response schema | Which fields are always present, when do values change? |
| Error model | Error codes and distinct meanings? |
| Side effects | Which DBs, queues, or emails may be affected? |
| Retry/idempotency | Could a timeout have committed? Which key enables safe retries? |
| Pagination/ordering | Limits and ordering stability? |
| Version/deprecation | Which fields changed, until when are old ones supported? |
| Rate limits | Quotas, units, and behavior when exceeded? |

### 8.4. Accuracy of returned data

If creating a task returns a server-generated ID, avoid writing that expected responses always return `id=7` when environment data differs. Use placeholders like `<generated-id>` and verify **properties** (positive ID, task exists, unique) instead of brittle literal matching.

### 8.5. Document errors as part of behavior

Do not show only `201`. Document `400`/`422` for invalid titles, `401`/`403` for authentication and authorization, `404` for missing tasks, `409` for conflicts if applicable, `429` for rate limiting, and `5xx` for server errors per product contract. **Never assume every API uses identical status codes**; align with real code and published standards.

### 8.6. Retries and uncertain states

If a client sends `POST` and times out, the server may have committed the task. Documentation must not claim "just resend and it won't duplicate" if idempotency is absent. If supported, describe **idempotency key, uniqueness scope, lifetime, and behavior when resending a different payload**.

### 8.7. Schema contracts go beyond valid JSON syntax

A title string may be valid JSON yet violate max length. A numeric ID may be positive yet non-existent. A request may pass schema checks yet fail caller permissions. Distinguish **syntax validation, semantic validation, and authorization**.

### 8.8. Timing and consistency contracts

An API returning `202 Accepted` may merely queue asynchronous work; do not claim the work is finished. References must explain status polling, deadlines, or retries. If reads hit replicas with replication lag, readers must know immediate post-write reads might not reflect updates yet.

### 8.9. Code package documentation

For programming libraries, references should state: signatures, return types, exceptions, side effects, complexity where relevant, thread-safety, ownership, lifecycle, and examples. For instance, functions returning iterators must document **when iterators are invalidated** if container rules require it.

## 9. Design diagrams: using the right abstraction level

### 9.1. Diagrams do not prove the system works

Diagrams convey meaningful relationships, not tests. To count as implementation evidence, back them with verification paths: code modules, live config, traces, or integration tests.

### 9.2. Context diagrams

~~~text
User/CLI → TaskBox Application → Local Data Store
                         |
                         +→ Error/Diagnostics output
~~~

Helps readers locate system boundaries and data sources. When adding cloud sync later, update diagrams, ADRs, and threat models.

### 9.3. Sequence diagrams

~~~text
User           Application       Repository       Storage
 | add(task)       |                 |               |
 |---------------->| validate        |               |
 |                 |--save---------->|               |
 |                 |                 |--write------->|
 |                 |                 |<--result------|
 |                 |<--result--------|               |
 |<--new ID--------|                 |               |
~~~

Sequence diagrams describe operation ordering **per design intent**. Mark where real transactions/commits occur if durability is claimed. If file storage lacks `fsync` or atomic replacement, do not promise crash-safe persistence.

### 9.4. State diagrams

~~~text
      +--------+
      |  NEW   |
      +---+----+
          |
          v
      +--------+
      | ACTIVE |
      +---+----+
          |
          v
      +-----------+
      | COMPLETED |
      +-----------+
~~~

State diagrams must note **forbidden transitions** and transition effects. If TaskBox only stores a `completed` boolean, introducing `NEW`/`ACTIVE` is a **proposed model**, not a claim that current code implements all those states.

### 9.5. Data diagrams

If stored in a database:

~~~text
tasks(
  id          PRIMARY KEY
  title       NOT NULL
  completed   NOT NULL
  created_at  NOT NULL
)
~~~

This outlines intended schema. Once marked `Implemented`, verify actual migrations, timestamp types, uniqueness, constraints, and deletion policies.

### 9.6. Pair diagrams with prose to protect meaning

A diagram of arrows without stating "synchronous call vs. emitted event," "where records become durable," or "whose error occurs" invites misinterpretation. Record assumptions and failure modes directly below diagrams.

### 9.7. Architecture vs. present reality

Diagrams require **version, owner, and status** when systems evolve continuously. Outdated diagrams can stay useful as decision history if clearly labeled as no longer current architecture.

## 10. Turning requirements and invariants into acceptance criteria

### 10.1. From prose to verifiable specification

**Vague:** "The program never creates duplicate tasks."

Does "duplicate" mean identical title or identical ID? Are two tasks with the same title valid? Better specification:

> Within one data store, every task has a unique ID. Two tasks may share the same title if the product permits. When adding a task succeeds, the new ID does not collide with any existing ID.

This allows writing unambiguous tests.

### 10.2. Preconditions and postconditions

Example function `add_task(tasks, title)`:

- Preconditions: `tasks` conforms to valid schema; `title` after trimming is non-empty and within length limits.
- Success postconditions: task count increases by 1; new ID is unique; title is normalized; `completed=false`; existing tasks remain unmodified.
- Invalid-input postconditions: raises a defined error; original list remains unchanged.

These conditions specify **what to test**, rather than merely saying "a function that adds tasks."

### 10.3. Invariants and state

Invariants like "unique IDs" must hold after every valid operation. A single-threaded design picking `max+1` keeps the invariant in-process, yet two processes writing to a DB require **constraints/transactions** to enforce it. Docs must align invariants with actual concurrency models.

### 10.4. Complexity where meaningful

If finding a task by ID scans an \(n\)-element list, cost may be \(O(n)\) in the standard model. With a hash map and good hashing, average lookup approaches \(O(1)\), though memory cost and worst-case behavior still matter. Avoid claiming "every operation is O(1)" without distinguishing worst-case, average-case, storage, and workload.

### 10.5. Tests do not replace specs; specs do not replace tests

Specs state **what must hold**; tests check finite executions. A finite test suite cannot prove all inputs work, while a spec does not execute code. Combine contracts, proof reasoning where warranted, unit/integration tests, and operational observability.

### 10.6. Evidence must match the claim

If docs claim "retry-safe," calling once in a test is insufficient. If claiming "crash-safe," serialization unit tests are insufficient. Match **evidence rigor** to promises: concurrency tests, fault injection, durable writes, or provider integration tests.

### 10.7. Assumption boundaries

"Only one writer process runs at a time" belongs in **Assumptions/Non-goals**. If not permanent, attach a review trigger such as adding cloud sync or multi-client APIs.

### 10.8. Visual checks and automated checks

Not all docs can have automated tests. UI tasks may use diagrams and user checklists, yet still specify **objective observables**: displayed state, created file, persisted record, or API schema response. Automate assertions wherever feasible to curb drift.

## 11. What elements belong in a verifiable example?

A good verifiable example gives readers everything needed to **repeat the check and recognize failure**. Claiming "ran on the author's laptop" without inputs, environment, or expected results is not reproducible evidence.

### 11.1. Six core components

1. **Goal:** which behavior is checked? E.g., "adding a task preserves unique IDs."
2. **Environment:** Python/OS/dependency versions and setup steps.
3. **Input data:** fixtures, files, arguments, or initial state.
4. **Execution step:** command, endpoint, or function invoked.
5. **Expected outcome:** output, new state, exception, and exit code.
6. **Verification method:** assertions, test command, data comparisons, or observable signs.

Networked examples must also document sandbox permissions/APIs, dummy credentials, timeouts, and external service variability.

### 11.2. Runnable examples vs. pseudocode

**Pseudocode** helps convey algorithms:

~~~text
FUNCTION add_task(tasks, title):
    validate title
    choose unused identifier
    append task
    return new task list
~~~

It lacks concrete language syntax for direct execution. Label it **pseudocode** rather than telling readers "copy and run in Python."

**Runnable code** needs imports, scope, types, initial data, and consistent outputs/postconditions. If snippets depend on other files, name them and provide verified contents or setup instructions.

### 11.3. Stable outputs vs. varying outputs

Timestamps, generated UUIDs, temp paths, process IDs, ports, or concurrent ordering can vary between runs.

Do not write:

~~~text
Every run is guaranteed to return id = 5271
~~~

if IDs depend on existing database rows. Instead assert **properties**:

~~~python
assert isinstance(new_task["id"], int)
assert new_task["id"] > 0
assert new_task["completed"] is False
~~~

Or initialize a fresh fixture so IDs become deterministic under controlled data when appropriate.

### 11.4. Isolated environments

Examples should avoid touching real user data. Use:

- Pure functions or in-memory stores.
- Dedicated temporary directories.
- Ephemeral test databases created and torn down by policy.
- Properly configured Docker/container sandboxes.
- Mocks/fakes for external APIs when teaching local behavior.

Isolation makes examples repeatable and safe, though tests using fakes **do not prove** real external systems behave identically.

### 11.5. Examples must test error paths too

If a function requires non-empty titles, test both `"Learn SQL"` and whitespace-only titles. If marking tasks by ID, test existing and non-existent IDs. Happy-path-only examples hide vital **input contracts**.

### 11.6. Determinism vs. realism

To make outputs repeatable, seed randomness, inject fake clocks, specify timezones, and fix datasets. Yet when real software relies on networks or concurrency, explicitly note **which assumptions are substituted**, avoiding confusing unit tests with end-to-end guarantees.

### 11.7. Where does evidence come from?

At least three levels exist:

- **Inspectable by reading:** clear code/logic and expected outcomes; not yet machine-verified.
- **Executable:** full snippets, fixtures, and test commands provided for readers to run.
- **Pipeline-verified:** a CI job ran in a defined environment and recorded results tied to a commit/version.

A lesson can provide an example **designed to be runnable** without claiming CI has already executed it in the current context. That phrasing keeps documentation honest.

## 12. Building a self-contained Python example for TaskBox

We build an **in-memory processing core**, with no CLI, database, network, or filesystem. Separating this from durable persistence lets us focus on data contracts and deterministic testing.

### 12.1. Function specifications

Input data is an already valid list of tasks:

~~~text
Task:
  id         positive integer, unique
  title      non-empty string, max 120 characters after trim
  completed  boolean

add_task(tasks, title):
  -> a new list containing prior tasks plus the new task
  -> title is trimmed, ID = max(existing IDs) + 1
  -> blank/empty title or >120 characters: ValueError
  -> does not mutate the input list

complete_task(tasks, task_id):
  -> a new list with the matching task set to completed=True
  -> task_id not a positive int: ValueError
  -> ID does not exist: KeyError
  -> does not mutate the input list
~~~

This contract is **for single-threaded/in-memory environments only**, assuming the initial list already satisfies valid schema and IDs. `max+1` IDs are unsuitable for multi-process DB writes lacking storage-level transactions and uniqueness guarantees.

### 12.2. Complete source file: `task_core.py`

Learners can create a **separate demo file** named `task_core.py` with the following code:

~~~python
from typing import TypedDict


class Task(TypedDict):
    id: int
    title: str
    completed: bool


def add_task(tasks: list[Task], title: str) -> list[Task]:
    """
    Create a new list containing one incomplete task.

    >>> add_task([], "  Learn SQL  ")
    [{'id': 1, 'title': 'Learn SQL', 'completed': False}]
    >>> add_task([{'id': 4, 'title': 'A', 'completed': True}], 'B')
    [{'id': 4, 'title': 'A', 'completed': True}, {'id': 5, 'title': 'B', 'completed': False}]
    >>> add_task([], '  ')
    Traceback (most recent call last):
    ...
    ValueError: title must not be blank
    """
    if not isinstance(title, str):
        raise TypeError("title must be a string")

    clean_title = title.strip()
    if not clean_title:
        raise ValueError("title must not be blank")
    if len(clean_title) > 120:
        raise ValueError("title exceeds 120 characters")

    next_id = max((task["id"] for task in tasks), default=0) + 1

    # Copy so the caller does not see the input mutated.
    result = [dict(task) for task in tasks]
    result.append({
        "id": next_id,
        "title": clean_title,
        "completed": False,
    })
    return result


def complete_task(tasks: list[Task], task_id: int) -> list[Task]:
    """
    Mark a task completed without mutating the input.

    >>> complete_task([{'id': 1, 'title': 'Learn SQL', 'completed': False}], 1)
    [{'id': 1, 'title': 'Learn SQL', 'completed': True}]
    >>> complete_task([], 99)
    Traceback (most recent call last):
    ...
    KeyError: 99
    """
    if type(task_id) is not int or task_id <= 0:
        raise ValueError("task_id must be a positive integer")
    if not any(task["id"] == task_id for task in tasks):
        raise KeyError(task_id)

    return [
        {**task, "completed": True}
        if task["id"] == task_id
        else dict(task)
        for task in tasks
    ]
~~~

Typing syntax uses Python 3.9+ `list[Task]`; here **Python 3.11+** is chosen as the documentation baseline for consistency across examples. Because the code performs no file writes, "surviving restarts" durability promises **are outside the scope** of this example.

### 12.3. Deterministic input and expected output

~~~python
from task_core import add_task, complete_task

initial = []
after_add = add_task(initial, "  Learn SQL  ")
after_done = complete_task(after_add, 1)

assert initial == []
assert after_add == [
    {"id": 1, "title": "Learn SQL", "completed": False}
]
assert after_done == [
    {"id": 1, "title": "Learn SQL", "completed": True}
]

print(after_done)
~~~

Expected result:

~~~text
[{'id': 1, 'title': 'Learn SQL', 'completed': True}]
~~~

This example is self-contained at the logic level when `task_core.py` resides in the import directory. It requires no database or internet; if run from another directory, configure the import path accordingly.

### 12.4. What the code intentionally omits

- Input lists starting with invalid schemas or duplicate IDs.
- Integer overflow on storage engines with bounded ID types.
- Concurrency or multiple processes.
- Persistence and crash recovery.
- JSON on-disk formatting.
- User authorization.
- Performance on very large task lists.
- Unicode/locale normalization conventions for counting "120 characters."

State **Non-goals** clearly so readers do not mistake demo snippets for production designs.

### 12.5. Complexity of the example

`add_task` scans for the max ID and copies an \(n\)-element list, costing \(O(n)\) time and \(O(n)\) extra space under the standard model. `complete_task` checks existence and copies \(n\) elements, also \(O(n)\) time and space.

If a system holds millions of tasks with frequent ID lookups, maps/indexes or a database can satisfy the workload; **never write "fast" in a reference without defining domain size and measurement**.

### 12.6. Invariants and pure-function boundaries

These functions return a new list and **do not mutate input** under the assumed task structure. That simplifies before/after comparisons in tests. However, shallow-copying dicts stays safe only for the current primitive-valued fields; if nested mutable objects are added later, revisit copy semantics.

### 12.7. When requirements change

If the product adds multiple study attempts, UUID task IDs, soft deletes, or per-user ownership, code along with **specifications, examples, and tests** must update together. Good design docs trace where changes impact active contracts.

## 13. Doctest: executable function docs acting as checks

**Doctest** in the Python standard library parses interactive examples inside docstrings or text files and compares actual outputs against expected outputs.

### 13.1. Examples inside docstrings

In `add_task`, lines beginning with `>>>` mimic the Python interactive prompt:

~~~python
>>> add_task([], "  Learn SQL  ")
[{'id': 1, 'title': 'Learn SQL', 'completed': False}]
~~~

Doctest evaluates expressions and compares textual output per doctest rules. When expressions raise exceptions, doctest can check the exception type and matching message, handling `...` in tracebacks per its traceback matching rules.

### 13.2. Execution command

After saving the code from section 12 into `task_core.py`:

~~~bash
python -m doctest -v task_core.py
~~~

Expected when all examples match: doctest reports every tried example passed and the process exits with a zero status code. Exact test counts and formatting can vary across Python versions, so docs should verify **success status** rather than hardcoding full tool transcripts unnecessarily.

### 13.3. Why doctests prevent stale docs

When signatures or outputs change, old examples can fail in the pipeline. Rather than letting misleading docstrings sit stale for months, CI alerts on the exact commit that altered behavior.

### 13.4. Limitations of doctests

- Text matching is sensitive to whitespace, display ordering, and representations.
- Examples involving randomness/time/networking are hard to stabilize without pinning environments.
- Doctests exercise only the paths written into examples.
- Passing examples do not prove all inputs or concurrency work.
- Side effects can introduce order dependence unless state is reset.

For complex logic, rely on **unit/property/integration tests** and keep doctests for small, deterministic examples supporting learning and quick reference.

### 13.5. Never tweak output just to "turn tests green"

If implementation diverges from the contract, investigate whether **code is wrong or the spec changed**. Updating expected outputs to match arbitrary current behavior without semantic review legitimizes regressions.

### 13.6. Beware of incomplete-scope snippets

A doctest calling `add_task(...)` inside a docstring runs because the function exists in the module namespace as loaded by doctest. A Markdown snippet referencing unimported/undefined names fails if copied standalone; documentation must specify imports and setup.

### 13.7. What should not be a doctest?

Never embed production deploys, database drops, or live payment API calls in doctests merely because `>>>` prompts work. Those operations require dedicated environments and authorization controls via integration/system tests in proper sandboxes.

## 14. Unit tests and verifying invariants

Doctests suit brief illustrations; unit tests organize larger **case matrices and invariants** more cleanly.

### 14.1. Complete `test_task_core.py` file

After creating `task_core.py` from section 12, create a test file in the demo folder:

~~~python
import unittest

from task_core import add_task, complete_task


class TaskCoreTests(unittest.TestCase):
    def test_add_to_empty_list(self):
        original = []
        result = add_task(original, "  Learn SQL  ")
        self.assertEqual(original, [])
        self.assertEqual(result, [{
            "id": 1,
            "title": "Learn SQL",
            "completed": False,
        }])

    def test_id_uses_max_existing_id(self):
        original = [{
            "id": 9,
            "title": "Old",
            "completed": True,
        }]
        result = add_task(original, "New")
        self.assertEqual(result[-1]["id"], 10)
        self.assertEqual(len(result), 2)

    def test_blank_title_rejected_without_mutation(self):
        original = []
        with self.assertRaises(ValueError):
            add_task(original, "   ")
        self.assertEqual(original, [])

    def test_title_max_length(self):
        self.assertEqual(len(add_task([], "X" * 120)), 1)
        with self.assertRaises(ValueError):
            add_task([], "X" * 121)

    def test_complete_is_idempotent_for_same_id(self):
        tasks = add_task([], "Learn SQL")
        once = complete_task(tasks, 1)
        twice = complete_task(once, 1)
        self.assertEqual(once, twice)
        self.assertFalse(tasks[0]["completed"])

    def test_missing_id_raises_key_error(self):
        with self.assertRaises(KeyError):
            complete_task([], 99)

    def test_invalid_id_rejected(self):
        with self.assertRaises(ValueError):
            complete_task([], True)

    def test_unrelated_task_is_unchanged(self):
        tasks = add_task(add_task([], "A"), "B")
        result = complete_task(tasks, 2)
        self.assertFalse(result[0]["completed"])
        self.assertTrue(result[1]["completed"])


if __name__ == "__main__":
    unittest.main()
~~~

### 14.2. Verification command

~~~bash
python -m unittest -v test_task_core.py
~~~

Expected when code and tests match the provided snippets: all tests report pass and exit code is zero. **This lesson explains how to run them; no commands were executed on a user machine while authoring this text**, so no CI run is claimed.

### 14.3. Testing non-mutation of inputs

Checking `original == []` after addition explicitly verifies the "returns a new list" promise. Checking only `result` lets an implementation mutate inputs and still pass accidentally in many cases.

### 14.4. Testing repeated operations

Completing the same task twice is idempotent with respect to **completed status** here:

\[
complete(complete(tasks,id),id)=complete(tasks,id).
\]

Real problems with side effects like sending emails or deducting inventory require dedicated idempotency; never assume from a true boolean that **all related side effects** can rerun safely.

### 14.5. Testing error paths and type semantics

Python treats `bool` as a subclass of `int`; hence `isinstance(True, int)` is true. The function uses `type(task_id) is int` to reject `True` when the contract requires an integer ID rather than a boolean. This exemplifies **semantic type testing**, not just syntax checks.

### 14.6. Avoiding overclaiming coverage

Eight unit tests check only the eight written scenarios. They do not prove:

- Invalid initial input lists are handled safely.
- Uniqueness when two processes allocate IDs concurrently.
- Persistence across crashes.
- Correctness under out-of-memory conditions.
- Behavior for all Unicode strings.
- Access control and security.

Even high-coverage suites require reviewing **assertion quality** and uncovered scenarios.

### 14.7. Connecting code and documentation

Changing the title limit from 120 to 200 requires updating at least:

- User/reference specifications.
- Validation code.
- Unit tests at boundaries `200`/`201`.
- Sample inputs if relying on the old limit.
- Release/migration notes if contracts shift.

This is the role of verifiable examples: lowering the odds that **code evolves while users keep learning outdated behavior**.

## 15. Verification tiers: unit, integration, contract, and end-to-end

### 15.1. Unit tests

Verify small units in relative isolation: trimming titles, generating IDs, toggling `completed`. Fast execution, well-suited for explaining algorithms and invariants.

### 15.2. Integration tests

Verify connected real components: TaskBox with SQLite, filesystems, or controlled dependent services. Example: add task, commit DB, close connection, reopen, and read back the record. This provides evidence for **persistence at the tested tier**, unlike in-memory unit tests.

### 15.3. Contract tests

Verify producers/consumers or clients/servers agree on the **published interface**: schemas, required fields, response codes, versioning, and error semantics. Tests can derive from API schemas or representative expectations; business semantics still need verification.

### 15.4. End-to-end tests

Verify user journeys from UI/CLI across components to final outputs. Useful for critical flows, yet typically slow and sensitive to networks, timing, and shared data. Avoid cramming every minor edge case into E2E when unit/integration tests fit better.

### 15.5. Property-based tests

Rather than hand-picking a few inputs, generate many valid title strings and assert invariants: input stays unchanged, new ID exceeds previous max, output adds one incomplete task. Properties must reflect the contract; if input tasks are assumed valid, generators must respect that precondition.

### 15.6. Golden file and snapshot tests

Systems can store expected outputs in files and diff against new runs. Handy for CLI output, compiler diagnostics, or stable formats. The risk is reviewers **updating snapshots mechanically** and accepting regressions. Inspect semantic diffs and normalize permitted dynamic fields.

### 15.7. Manual verification

For UI accessibility, support workflows, or newcomer clarity, human checklist runs may be needed. This counts as valid verification when steps, environment, and observation criteria are documented; never mark "tested" when merely intended.

### 15.8. Match every claim to the right test tier

| Claim in documentation | More appropriate evidence |
|---|---|
| Function trims titles and preserves input | Unit tests/doctests |
| API returns valid schema | Contract/integration tests |
| Tasks survive restarts | Persistence integration tests |
| Concurrent writers never collide on IDs | Concurrency tests + DB unique constraints |
| Retried requests never duplicate tasks | Idempotency/integration tests |
| Newcomers can use the UI | Usability tests with real participants |
| Zero data loss on unexpected power off | Platform-specific durability/fault-injection tests |
| Release stays compatible with older builds | Migration/compatibility tests |

**Never use weaker evidence to back a stronger promise.**

## 16. Docs-as-code: bringing documentation into the development workflow

**Docs-as-code** manages documentation using many source-code practices: version control, pull request reviews, automated checks, and controlled publishing.

### 16.1. A reference structure

~~~text
project/
  src/
    task_core.py
  tests/
    test_task_core.py
  docs/
    index.md
    getting-started.md
    cli-reference.md
    architecture.md
    decisions/
      001-storage.md
  pyproject.toml / matching build config
~~~

This tree is an **illustrative layout**, not an instruction to create these files here. Filenames and locations vary by stack, provided readers can locate info and code/docs share aligned versions.

### 16.2. A code change pulls documentation updates along

Suppose a PR changes `add_task` to allow 200-character titles instead of 120:

~~~text
Change request
  |
  +-- update validation in code
  +-- update boundary unit tests 120/121 -> 200/201
  +-- update CLI/API reference
  +-- update tutorials mentioning the old limit
  +-- check compatibility with existing data
  +-- review by behavior owner
  |
  v
CI + review + merge + release docs with same version
~~~

Break one link in this chain and documentation drifts out of sync until users hit errors.

### 16.3. Common CI checks

| Check type | Catches | Limitations |
|---|---|---|
| Markdown lint | Heading structure, tables, code fences | Does not prove content accuracy |
| Spell/terminology check | Typos, inconsistent terms | False positives on proper nouns |
| Link check | Broken links, bad anchors | External sites may block or flake |
| Snippet execution | Marked code blocks actually run | Does not verify every assumption |
| Doctest | Docstring outputs match code | Sensitive to text formatting |
| Unit/integration tests | Specific behaviors and invariants | Covers only written cases |
| API/schema validation | Contract fields/methods | May miss business logic |
| Docs build | Site compiles, menus/internal links work | Does not prove readability |
| Accessibility checks | Automated accessibility issues | Needs supplemental manual checks |

### 16.4. Why linting alone is insufficient

Clean Markdown does not make code snippets valid. Runnable code snippets can still instruct users to run dangerous commands. **Structural checks, behavioral checks, and business checks are three distinct layers.**

### 16.5. Separate check commands from side-effect commands

Some docs show:

~~~bash
python -m doctest -v task_core.py
python -m unittest -v test_task_core.py
~~~

These are relatively safe for in-memory demos once readers create the files. Real docs, however, may include `rm -rf`, migrations, or production deploys; never extract and run every code block blindly in CI. **Tag runnable snippets explicitly**, execute in sandboxes, and enforce allowlists.

### 16.6. Single source of truth for snippets where practical

Code snippets can be:

1. **Written inline in Markdown** and synced by review/tests; simple yet prone to drift.
2. **Included from real test/source files** via doc tooling; cuts duplication while requiring preserved context.
3. **Generated for references from schemas/type signatures**; stays structurally current yet lacks "why" prose.
4. **Embedded via doctests** pairing explanations with runnable docstring checks.

No single method fits every case. The goal is clear **ownership and drift detection**.

### 16.7. Code fences do not execute themselves

A block like:

~~~~markdown
~~~python
print("hello")
~~~
~~~~

is source presentation, not an automated check merely because a Markdown renderer highlights syntax. Execution requires a controlled runner/extractor or links to test files. Illustrative commands are not proof they were run.

### 16.8. Do not turn every doc file into heavy checks

Quick starts primarily need command and output validation. Design docs need architectural/ADR review and integration evidence rather than executing every Markdown table as code. Automation should match **risk and verifiability**, not chase "100% executable docs."

### 16.9. Pipelines must account for environments

Testing Linux shell snippets does not prove Windows support without a matching runner. If examples require Docker/Postgres, manage image versions, seeds, cleanup, and runtime budgets; network checks must separate external outages from doc bugs.

### 16.10. Never mask CI failures

If an example breaks because an API changed, update code or docs under review. Suppressing failures permanently via "continue-on-error" turns CI green while docs stay wrong. Temporary **known issues** may carry owners and deadlines, never a passing label.

## 17. Reproducing examples across environments

### 17.1. Specify exact versions

"Install Python" is insufficient if code relies on version-specific syntax. State supported baselines (e.g., Python 3.11+) and declare external dependencies if any. For standard-library-only examples, state that explicitly so readers skip unnecessary installs.

### 17.2. Input size and initial state

Saying "a new task gets ID=1" holds only if the store **starts empty** and the ID algorithm is fixed. Against real databases, tests should create dedicated namespaces/tables and clean up per policy rather than assuming production DBs are empty.

### 17.3. Random seeds

For randomized examples:

~~~python
import random

generator = random.Random(12345)
values = [generator.randint(1, 10) for _ in range(4)]
assert len(values) == 4
assert all(1 <= x <= 10 for x in values)
~~~

Fixed seeds replay a pseudorandom sequence in compatible environments, yet **do not make `random` cryptographically secure** nor guarantee identical lists across all algorithms/libraries/versions. For property tests, prefer asserting value bounds rather than hardcoding an arbitrary literal list.

### 17.4. Fixed clocks

Code generating timestamps from the live system clock produces changing outputs on every run. **Inject a clock** into functions:

~~~python
from datetime import datetime, timezone


def create_timestamp(clock) -> str:
    return clock().isoformat()


def fixed_clock():
    return datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)


assert create_timestamp(fixed_clock) == "2026-01-01T00:00:00+00:00"
~~~

This yields deterministic expected outputs. Real systems still need explicit timezones, clock-skew policies, and business-valid recording instants.

### 17.5. Networks and external dependencies

Examples calling public APIs can fail due to DNS, auth, network policies, or upstream changes. When teaching request formats, mocks or sample responses **labeled illustrative** work well. To prove live integration, test against authorized sandboxes and record environment, timestamp, and versions.

### 17.6. Filesystems and paths

File-creating examples should use temp directories and avoid overwriting existing files:

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as directory:
    target = Path(directory) / "task_demo.txt"
    target.write_text("Learn SQL\n", encoding="utf-8")
    assert target.read_text(encoding="utf-8") == "Learn SQL\n"
~~~

This demonstrates filesystem I/O with automatic context cleanup. It does not prove crash/power-loss safety or multi-process concurrent writes.

### 17.7. Differing OSes and shells

In PowerShell, environment variable syntax and certain piping/quoting rules differ from POSIX shells. Cross-platform docs must **name the shell** or provide tested per-shell variants rather than mixing syntax and telling readers to "paste into any terminal."

### 17.8. Locale, encoding, and byte order

Outputs with Vietnamese diacritics require checking UTF-8 encoding. Decimal numbers, dates, and separators depend on locale when using system formatting. Binary examples must state endianness and byte units; never compare screenshots in a way that lets broken parsers "look similar."

### 17.9. Concurrency and non-deterministic data

When tasks run concurrently, output ordering can legitimately vary. Instead of asserting one accidental order, assert **result sets or true ordering contracts**. If FIFO is promised within a scope, design tests exercising that scope rather than running one worker.

### 17.10. Table of non-reproducibility sources

| Source | Issue | Mitigation |
|---|---|---|
| Runtime version | Syntax/API differences | State baseline and test matrix |
| Leftover data | Shifting IDs | Seeds/isolated databases |
| System clock | Changing timestamps | Inject/freeze clock |
| Randomness | Varying outputs | Fixed seed/property assertions |
| Network/API | Timeouts and versioning | Mocks or sandbox integration tests |
| Filesystem | Permissions/paths | `TemporaryDirectory`, explicit paths |
| Locale/encoding | Differing dates and text | UTF-8, explicit formats |
| Multiple threads | Non-deterministic ordering | Assertions on invariants |
| Secrets/permissions | Missing credentials | Sandbox credentials via secret management |
| Caches | Stale outputs | Reset or explicitly scope caches |

## 18. Security and privacy in documentation

### 18.1. Documentation can create real risks

A documented command may be pasted onto a production host; a sample token might accidentally be a live credential; a screenshot might expose customer emails. Thus **doc content is part of the operational and security surface**.

### 18.2. Never put real secrets in code blocks

Use clear placeholders:

~~~http
Authorization: Bearer <sandbox-token>
~~~

Never copy API keys from production logs into docs or issues. If setup requires a secret, instruct readers to retrieve it via authorized tools, environment variables, or secret managers, and warn against committing secrets to Git.

### 18.3. Destructive commands require explicit preconditions

Never write "clean up by deleting the whole directory" when readers might be in a directory holding real data. For migrations or deletions, state:

- Scope of impact.
- Preview/dry-run options where supported.
- Backup and restore steps.
- Required permissions.
- Appropriate timing, downtime, and risks.
- Result verification criteria.

If safety cannot be assured, keep commands inside approved runbooks rather than public tutorials.

### 18.4. Sample data must be synthetic

Use reserved example domains like `example.test`, non-real names/IDs, synthetic financial values, and sandbox accounts. When copying payloads from live systems for debugging, redact personal data and secrets beforehand.

### 18.5. Never infer permissions from a happy-path example

An API example returning `200` with an admin token does not prove ordinary users share that access. Docs must specify **roles/permissions** per operation and unauthorized responses, avoiding recommending overly broad privileges.

### 18.6. Accuracy limits of security diagrams

Network diagrams omitting trust boundaries, sensitive data flows, or encryption boundaries create a false sense of security. Design docs for critical features need **threat models, data classification, trust boundaries, and logging/retention** at fitting depth.

### 18.7. Code examples can also be insecure

Snippets saying "for simplicity, disable certificate validation" or logging tokens get pasted straight into production. Prefer **safe-by-default** samples, or clearly flag demo shortcuts prohibited in production. Never teach newcomers to bypass protections just to "make it run."

### 18.8. Testing does not authorize hitting live external systems

Integration tests belong in authorized test environments—never call third-party or customer systems without permission. CI should bound side effects, data scope, and test credential privileges.

## 19. Accessibility, language, and information design

### 19.1. Structural headings

Use one `H1` for the document title and hierarchical `H2`/`H3` headings. Screen readers and tables of contents depend on this structure. Never pick `#` counts just for font sizing; structure carries semantics.

### 19.2. Explain every diagram in text

System diagrams use arrows and colors; readers who cannot see images still need prose explaining key components and flows. Where diagrams govern decisions, pair them with state tables, preconditions, and failure modes.

### 19.3. Avoid vague links

"Click here" hides the destination. "See the TaskBox CLI reference" aids search and screen readers. When renaming headings, check internal anchor links to prevent broken links.

### 19.4. Consistent terminology

Choose terms consistently across prose (e.g., "task," "completed," "ID"). When helpful, note alternative/original terms on first mention to aid lookups.

### 19.5. Write scannable prose

Place conclusions or actions near the start of sections, use descriptive headings, tables for comparisons, code blocks for commands, and warning callouts only for genuine risks. Not every sentence needs a bullet; favor short paragraphs and orienting structure.

### 19.6. Multilingual documentation

When supporting multiple languages like Vietnamese and English, establish the **source of truth**, versioning, and sync owners. Never translate CLI flags or JSON field names arbitrarily; translate explanations while preserving API/CLI tokens verbatim.

### 19.7. Code block accessibility

Tag code languages for syntax highlighting, omit shell prompts when copying is expected, avoid overly long lines, and mark sample outputs clearly. Never convey errors solely with red text; include codes and clear text messages.

## 20. Document maintenance: ownership, versioning, review, and lifecycle

### 20.1. Documentation is part of the change

When code alters signatures, error messages, defaults, or permissions, update docs and tests within the same review flow. Avoid letting "will update docs later" linger indefinitely without an owner.

### 20.2. Clear ownership

Each page needs an owning team or role per project convention, without necessarily publishing personal details. Reviewers should know who signs off on API semantics, architecture, and operations.

### 20.3. Versioning

Two common strategies:

- **Versioned by release:** separate v1, v2 docs so older-version users are not misled.
- **Rolling current branch:** continuously updated for single-version live SaaS products.

Teams can combine them: archive supported releases while pointing the default URL to latest. Avoid redirecting legacy links silently to incompatible content.

### 20.4. Deprecation

When replacing a command/API, notices should state:

- Version where deprecation starts.
- Recommended replacement.
- How long legacy behavior remains supported (if decided).
- Migration path.
- Behavior/errors of the legacy command across affected versions.

Never invent end-of-support dates before a decision is made.

### 20.5. Two-sided review

**Technical review:** are behavior, syntax, schemas, architecture, and limits accurate?

**User review:** can target readers find, understand, and complete the steps independently?

Engineers deeply familiar with code often skip "obvious" prerequisites newcomers lack; usability reviews or newcomer trials catch those blind spots.

### 20.6. Tie verification records to commits

If CI ran doctests/unittests, store reports linked to commit hashes and environments. Never claim "verified" merely because code blocks exist; require **execution records or real testing processes**. Old reports do not prove newer releases match.

### 20.7. Handling outdated content

Outdated pages can be:

- Updated.
- Marked obsolete/superseded, linking to replacements.
- Archived with version warnings.
- Removed from primary navigation when retired.

Never silently delete important historical ADRs as systems evolve, since they preserve decision rationale.

### 20.8. Updating docs after incidents

Post-incident, update runbooks and troubleshooting with verified facts: symptoms, observable indicators, safe mitigations, and actions to avoid. Never write unverified guesses into runbooks without labeling them.

### 20.9. Measuring practical doc quality

Reference metrics:

- Newcomer quick-start completion rate and time.
- Failed snippet/link check rates.
- Support tickets caused by missing guidance.
- Time since last review on critical pages.
- Coverage of common errors in troubleshooting.
- API changes shipped without doc updates.
- Share of documented promises backed by tests/evidence.

Never judge accuracy by page length or raw page views alone. High views can mean **readers keep hitting the same failure**.

### 20.10. Suggested review workflow

~~~text
Identify need for change
     |
Define reader and goal
     |
Update code, specs, and related docs
     |
Create/update examples and tests
     |
Run scoped automated checks
     |
Technical + usability review
     |
Merge/release by version
     |
Measure errors/feedback and update
~~~

This is an evidence-driven development loop, not a one-off Markdown chore.

## 21. Case study: TaskBox documentation suite across three audiences

We combine these concepts into a **small documentation suite**. TaskBox remains a **hypothetical product**, while the Python core from section 12 can be copied into a demo file.

### 21.1. User story and acceptance criteria

**User story:** "As a new user, I want to add a task and mark it complete so I can track my daily study."

**Acceptance criteria:**

1. Entering a valid title creates a task with a positive ID and `completed=false`.
2. Titles are trimmed at both ends before storing.
3. Empty or whitespace-only titles are rejected.
4. Requesting completion of an existing ID returns the task with `completed=true`.
5. Non-existent IDs return an error without creating a new task.
6. Prior tasks remain unchanged beyond the requested update.

These criteria cover the **in-memory core**; surviving restarts requires separate persistence design and tests.

### 21.2. User guide page: quick start

~~~markdown
# Getting started with TaskBox core

Applies to the Python 3.11+ example in a dedicated demo directory.

## Preparation

Create task_core.py from the code provided in the guide.
Do not use real data or sensitive information.

## Execution

Launch Python in the same directory and run:

    from task_core import add_task, complete_task
    tasks = add_task([], "Learn SQL")
    print(tasks)
    done = complete_task(tasks, 1)
    print(done)

## Expected output

- tasks contains one task with id=1, completed=False.
- done contains the same task with completed=True.
- original tasks remains unmodified.

## Troubleshooting

- ModuleNotFoundError: verify the directory containing task_core.py.
- ValueError title: pass a string with non-whitespace characters.
- KeyError ID: check which IDs actually exist in the list.
~~~

This is **illustrative guide content** attachable to source/fixtures, not documentation of a deployed TaskBox CLI.

### 21.3. Design page: business logic and storage adapter

~~~markdown
# Design: TaskBox core and data persistence

Status: Proposed for full application.
Implemented in example: two pure in-memory functions.

Goals:
- Processing core takes a task list and returns a new list.
- Title and ID validation are decoupled from I/O.

Example non-goals:
- File/DB persistence, multi-user, concurrency, auth.

Invariants:
- New task ID exceeds existing IDs.
- completed is a boolean.
- Input stays unchanged for current primitive data.

Future storage options:
- JSON file: fits small offline demos.
- SQLite: fits when transactions/queries are needed.

Risks:
- max(ID)+1 is unsafe for concurrent writers.
- If nested mutable data is introduced, revisit shallow copying.
~~~

This prevents maintainers from inferring "persistence is verified" from in-memory unit tests.

### 21.4. Verifiable example page

~~~text
Preconditions:
  Python 3.11+; create task_core.py and test_task_core.py per lesson.

Action:
  python -m doctest -v task_core.py
  python -m unittest -v test_task_core.py

Expected:
  doctests and unit tests pass, exit code 0.

Notable assertions:
  add_task does not mutate input;
  new ID is max+1 within demo scope;
  blank titles are rejected;
  repeating complete_task on the same ID yields identical state;
  KeyError on missing ID.

Limits:
  does not verify persistence, API servers, multi-process writes, or security.
~~~

This explains **how to verify**, rather than reporting an already executed run from this authoring environment. Once a pipeline stores commit-linked test logs, execution evidence exists.

### 21.5. Requirement → design → evidence traceability table

| Requirement | User documentation | Design/decision | Evidence |
|---|---|---|---|
| Add task | Quick start shows calling `add_task` | Core API and title normalization | doctest + `test_add_to_empty_list` |
| Preserve input | Notes new list returned | Immutable-style transformation | test asserts `original` stays empty |
| Valid ID | Docs describe new task IDs | `max ID + 1` within demo scope | `test_id_uses_max_existing_id` |
| Reject blank title | Docs explain `ValueError` | `clean_title` non-empty check | `test_blank_title_rejected_without_mutation` |
| Complete task | Guide for `complete_task` | Set `completed` on copy | `test_complete_is_idempotent_for_same_id` |
| Survive restart | Not claimed in quick start | Storage adapter only proposed | No integration test yet; required before promising |

This table separates **supported, proposed, and unproven** items—defensible during reviews.

### 21.6. When the system grows to multi-user

Suppose TaskBox v2 adds a web API and database; docs must reflect:

- User docs: authentication, URLs, requests, retries, error handling, completion conditions.
- Design docs: multi-tenant model, transactions, ID generation, consistency, authorization.
- ADRs: why storage switched, v1 data migration, rollback risks.
- Examples: sandbox APIs and contract tests; never real tokens.
- CI: concurrency/DB/permission tests at fitting depth.
- Release notes: transition paths and breaking changes.

You cannot merely refresh UI screenshots while ignoring data models and API semantics.

### 21.7. When documentation and code disagree

If docs say `complete_task` mutates and returns the input list yet real code returns a **new list**, users might write:

~~~python
tasks = add_task([], "A")
complete_task(tasks, 1)  # Return value ignored.
assert tasks[0]["completed"] is False
~~~

That result matches the code's **non-mutating contract**; the old docs are wrong. Fix docs or change the contract under review—never delete assertions to hide discrepancies.

### 21.8. Updating an example without updating design docs can still leave errors

If code switches `add_task` to UUIDs and unit tests update, an ADR still claiming "ID=max+1" misleads maintainers. Code examples, references, design rationale, and release docs need **impact traceability**.

### 21.9. Documentation lifecycle aligned with feature lifecycle

~~~text
Requirement
    |
    +--> User task -> How-to / tutorial
    |
    +--> Design constraints -> ADR / architecture / API spec
    |
    +--> Acceptance criteria -> Tests / examples
    |
    v
Implement -> Review -> Verify -> Release -> Observe -> Change
    ^                                             |
    +---------------------------------------------+
~~~

Not every doc appears simultaneously, yet as features enter service, important promises need a clear home to be **stated, verified, and updated**.

## 22. Verification evidence: distinguishing levels of certainty

### 22.1. "Has an example" does not equal "tested"

A code block may fail for missing imports; printed output may be imagined by the author. Label clearly:

- **Illustrative example:** conveys usage/ideas, not verified by execution.
- **Runnable example:** provides full code, dependencies, run command, and expected behavior.
- **Executed and recorded example:** backed by execution logs tied to commit/version/environment.
- **Proven property by reasoning:** grounded in preconditions and logical derivation, distinct from empirical testing.

### 22.2. What evidence suits audits?

To prove a security setting is enabled, a config snippet is insufficient; inspect **actual deployed state**, version, logs, or suitable checks. To prove an API blocks cross-user reads, require **authorization tests and trust-boundary reviews**, not a single sample response.

### 22.3. Relationship between specs and test oracles

A **test oracle** determines expected outcomes—from specs, formulas, independent models, curated datasets, invariants, or human review.

Copying expected output directly from **current buggy behavior** risks cementing regressions. Keep sources of expected behavior independent of implementation where appropriate.

### 22.4. Variable expected outputs

For outputs with dynamic IDs/times/randomness, check invariants instead of brittle literals. Example:

~~~python
tasks = add_task([], "A")
assert len(tasks) == 1
assert tasks[0]["completed"] is False
assert tasks[0]["id"] > 0
~~~

Docs can note "the illustrative ID is `1` when starting from an empty list," without claiming every database and version emits `1`.

### 22.5. Promises exceeding test scope

An in-memory `add_task` unit test does not prove crash durability; one successful API call does not prove 99.99% availability; a diagram does not prove encryption is active. **Match evidence strength to the claim**, and state limits explicitly.

### 22.6. When tests fail

Failures can arise from:

- Buggy code.
- Wrong expected output in docs.
- Mismatched environment/version.
- Dirty fixtures or unisolated tests.
- Transient external dependency failures.
- Tests assuming unstable ordering or timing.

Diagnose root causes rather than editing expected outputs merely to get green builds.

### 22.7. Documentation examples as regression guards

When API task-creation examples execute in CI, breaking changes fail the build. Yet **a failing test alone does not decide** whether code must keep old behavior or docs should update; check versioning/compatibility policies and approved decisions.

### 22.8. When is proof reasoning needed?

Algorithms with tight invariants—binary search, length parsers, transactions, complexity bounds—benefit from **precondition → postcondition reasoning**. Tests find bugs; proofs explain why algorithms hold across assumed domains. Both forms of evidence reinforce one another.

## 23. Common misconceptions and mistakes

| Misconception | Correct understanding |
|---|---|
| "Good code needs no docs" | Users and maintainers still need contracts, setup, and design rationale |
| "Write docs only after the project finishes" | Decisions and examples must stay current alongside code |
| "Longer docs are better" | Value depends on audience fit and task clarity |
| "A README fits every reader" | User docs, architecture, reference, and ops serve distinct purposes |
| "Quick starts must explain full architecture" | Put first working results upfront |
| "Design docs only need nice diagrams" | Include context, invariants, options, and trade-offs |
| "ADRs only need the chosen option" | Without rejected options and reasons, revisiting decisions is hard |
| "Writing 'Implemented' means code was checked" | Verify against current source |
| "A code block proves the code runs" | Blocks often omit imports or fixtures |
| "Outputs in Markdown are real runs" | Provide test commands or label illustrative |
| "Passing doctests prove all inputs work" | Tests cover only written examples |
| "Unit tests prove zero data loss on crash" | Persistence/fault-injection tests are required |
| "Passing mocks prove external APIs work" | Mocks verify only assumed contracts, not live integration |
| "One 200 HTTP response proves the API" | Check errors, auth, retries, and contracts |
| "Every response ID matches the sample" | IDs vary with state; assert invariants |
| "Edit expected output to keep CI green" | Can hide regressions; review semantics |
| "'Verified' docs never go stale" | Evidence ties to specific commits and environments |
| "Auto-generated API refs are enough" | Semantics, side effects, and trade-offs need human prose |
| "A Proposed doc works as a production runbook" | Proposals are not deployed reality |
| "Diagrams always match current code" | Diagrams go stale; attach owners and versions |
| "Non-empty title means uniform length across Unicode" | Specify counting units and normalization |
| "ID=max+1 works for any multi-user system" | Concurrency requires DB constraints/transactions |
| "Idempotent boolean means all side effects are idempotent" | Each side effect needs its own contract |
| "Green Markdown lint proves doc accuracy" | Style checks do not verify behavior or business rules |
| "Running every Markdown block in CI is great" | Docs can contain destructive deletes, deploys, or live calls |
| "Linux commands work verbatim in PowerShell" | Shells and environments differ |
| "Random seeds make programs secure" | PRNG seeds only aid test repeatability, never crypto |
| "Timestamps in outputs stay constant" | Use fake clocks or property checks |
| "Network test failure always means doc bugs" | External dependencies or configs can fail |
| "Documenting the happy path suffices" | Error behavior is part of the contract |
| "On 500 errors, tell users to retry forever" | Need deadlines, idempotency, diagnostics |
| "Using admin tokens in examples is convenient" | Violates least privilege and gets pasted to production |
| "Placeholder tokens can be real secrets" | Use obvious fake values; never commit secrets |
| "Screenshots alone suffice as guides" | Provide text, versions, and accessibility |
| "A 'see here' link is clear enough" | Link text should name the destination |
| "Translations can rename API fields" | Preserve contract syntax verbatim |
| "Finished docs need no owner" | Maintain docs across versions |
| "Always update examples from latest snapshots" | Review expected outputs to catch regressions |
| "Deleting old ADRs tidies the repo" | Erases decision context; mark superseded instead |
| "Zero support tickets means great docs" | Users may simply give up; measure task completion |
| "Devs understand it, so newcomers will too" | Test with target readers |
| "Dangerous commands in docs have no real impact" | Readers copy commands onto live systems; warn and isolate |
| "Unrun examples still count as verified" | Separate illustrative, runnable, executed, and proven |

## 24. Practice exercises with guided solutions

Each exercise examines software communication or verification. Attempt your answer before checking the solution, prioritizing **audience, contracts, versions, preconditions, evidence, and unverified limits**.

### Exercise 1 — Pick the right doc type

A user asks "how do I export a CSV report?", while a maintainer asks "why are reports rendered asynchronously?"

**Question:** Which document type suits each reader?

**Solution:** The user needs a CSV export **how-to guide** covering steps, permissions, outputs, and errors. The maintainer needs **design/explanation/ADR** docs explaining queues, timing, states, and trade-offs. Link the pages without cramming everything into one confusing page.

### Exercise 2 — Quick start too long

A guide opens with 12 pages of architecture before the first runnable command.

**Question:** Improve the ordering.

**Solution:** Put **minimal prerequisites, the command producing an outcome, and verification checks** first; link architecture and ADRs afterward. Newcomers need a first win before grasping every component.

### Exercise 3 — Vague goal

A doc opens: "After this lesson, you will understand the tool very well."

**Question:** Write a measurable goal.

**Solution:** E.g., "In the demo environment, you create a task, list it, mark it complete, and observe status changing from `false` to `true`." This goal is verifiable by observation.

### Exercise 4 — Hidden precondition

A tutorial uses Python 3.11 syntax without stating the version, causing syntax errors on older Python installs.

**Question:** What is missing?

**Solution:** Supported **environment prerequisites**. State Python 3.11+ or the lowest tested version, how to check versions, and what to do if incompatible.

### Exercise 5 — Commands with side effects

A guide instructs deleting the entire data directory to "reset cleanly" before running.

**Question:** Why is this dangerous and how to fix it?

**Solution:** Readers might wipe real data irreversibly. Target **dedicated demo/temp folders**, explain scope and conditions, offer preview/backup steps, or avoid destructive commands unnecessarily.

### Exercise 6 — Unactionable CLI errors

Output says: "Failed (error 7)."

**Question:** Provide useful troubleshooting guidance.

**Solution:** Document error 7's true meaning per contract, how to check directory/permissions/inputs, secret-free logs, and safe next steps. Do not guess causes if error 7 is unconfirmed.

### Exercise 7 — User docs vs. design docs

A page details hash maps, indexes, and transactions yet omits how to create a task.

**Question:** Does it work as a newcomer user guide?

**Solution:** No. It may be fine design/explanation material, yet lacks **tasks, steps, outputs, and error handling**. Write a separate quick start and link internals for curious readers.

### Exercise 8 — ADR with only a conclusion

An ADR reads: "Chose SQLite because it is the optimal option."

**Question:** What is missing?

**Solution:** Context, user scope, alternatives, decision criteria, trade-offs (concurrency, deployment, backups), risks, verification methods, and review triggers. "Optimal" without measurable criteria is unconvincing.

### Exercise 9 — Proposed mistaken for Implemented

A future-state design page is linked from a production runbook without any status label.

**Question:** What is the risk and fix?

**Solution:** Operators may rely on nonexistent components. Label **Proposed** and versions clearly, link current `Implemented` docs separately, and keep runbooks verified against live systems.

### Exercise 10 — API reference missing error behavior

A `POST` endpoint shows only `201 Created`, omitting blank-title and unauthorized cases.

**Question:** Add key missing elements.

**Solution:** Request schema (required, types, min/max, normalization), auth/permissions, error codes/bodies, idempotency/retries, side effects, and versioning. Verify exact HTTP status codes against the real API rather than guessing.

### Exercise 11 — Non-deterministic ID in examples

Docs state every `POST` task creation returns `id: 7`.

**Question:** Keep this literal expectation?

**Solution:** Only when initial fixtures and ID generation are locked. For DB-generated IDs, use placeholders or assert **valid/unique ID** properties rather than hardcoding literals across environments.

### Exercise 12 — Timeout then retry

Clients send `POST`, the server may commit, yet the response drops. Docs claim "just resend, it will never duplicate."

**Question:** What remains unproven?

**Solution:** Missing **idempotency semantics**. Need stable keys, uniqueness/transactions, or post-timeout lookup contracts; without them, never promise retry deduplication.

### Exercise 13 — Reference missing units

An API field says `timeout=1200`.

**Question:** What is missing?

**Solution:** Units, defaults, limits, expiration behavior, and when the timer starts. `1,200` ms differs drastically from `1,200` seconds; ambiguity triggers operational failures.

### Exercise 14 — Unverifiable claim

A design doc states: "The app responds very fast under all conditions."

**Question:** Rewrite measurably.

**Solution:** Specify workload, environment, percentile, and approved threshold—e.g., "with 1,000 tasks on config X, list p95 is under Y ms." X and Y must derive from real requirements/benchmarks, not invention.

### Exercise 15 — Testing only the return value

`add_task` might mutate the input list while unit tests check only the returned list contains the new task.

**Question:** Which assertion is missing if the contract promises no mutation?

**Solution:** Save original input and assert post-call input **remains unchanged** alongside checking the result: e.g., `original=[]; result=add_task(original,"A"); assert original==[]`.

### Exercise 16 — Doctest missing imports

A Markdown snippet calls `complete_task(...)` without imports or module context.

**Question:** How to make the example reproducible?

**Solution:** Provide source file or exact imports, Python version, inputs, execution command, and expected outputs. Note module namespace for docstring doctests, or runners/fixtures for Markdown snippets.

### Exercise 17 — Dynamic timestamps in output

A test compares timestamps against a fixed value while code reads the live system clock.

**Question:** How to fix the test?

**Solution:** Inject/freeze the clock with explicit timezone; or assert format and valid time bounds if live clocks are required. Never hardcode today's date as a permanent literal.

### Exercise 18 — Random seeds

A guide generates 4 random numbers and asserts one exact literal list across all Python runtimes.

**Question:** When is this over-claiming?

**Solution:** Differing algorithms/implementations or unpinned seeds can alter outputs. For teaching contracts, assert count and value bounds; for strict deterministic tests, pin versions/seeds and state scope.

### Exercise 19 — Mocks vs. integration

Unit tests use a fake Email API returning success.

**Question:** Does this prove real emails were sent?

**Solution:** No. It checks only consumer handling under **fake assumptions**. Run authorized sandbox integration tests and verify status/idempotency contracts for external side effects.

### Exercise 20 — Durable persistence

In-memory code passes unit tests; docs claim tasks survive process restarts.

**Question:** What evidence is missing?

**Solution:** A real storage implementation, save–close–reopen–read integration tests, I/O error handling, and OS/DBMS fault injection if claiming crash durability. In-memory unit tests do not prove persistence.

### Exercise 21 — Concurrency and ID collisions

Two processes read `max ID=100` concurrently and both create task ID `101`.

**Question:** Why should design docs state concurrency scope?

**Solution:** `max+1` works in sequential demos yet fails under concurrent writers. Storage requires unique constraints, transactions, or ID allocators; design docs must capture **assumptions and revisit triggers**.

### Exercise 22 — Green Markdown lint

CI runs Markdown linting, and all headings and code fences pass.

**Question:** Can we claim snippets run properly?

**Solution:** No. Linting verifies formatting/syntax only. Run doctests, snippet runners, unit/integration tests, and semantic reviews.

### Exercise 23 — Passing doctests with wrong business behavior

Doctest expected output was updated to match new behavior even though that behavior breaks old requirements.

**Question:** Where is the issue?

**Solution:** Expected outputs were "adjusted to pass" without reviewing specs. Verify contracts/compatibility first; update tests only when **requirements or decisions validly changed**.

### Exercise 24 — Snippet containing deploy commands

Automation extracts every Markdown code block and runs them in CI, including demo DB drops and deploy scripts.

**Question:** Redesign this.

**Solution:** Execute only **explicitly tagged/allowlisted snippets** inside isolated sandboxes with no production credentials and strict quotas. Dangerous runbooks follow separate workflows, never mixed with safe snippet tests.

### Exercise 25 — Code changes causing doc drift

A PR raises the title limit from 120 to 200, updates unit tests, yet the reference still states 120 max.

**Question:** What process change is needed?

**Solution:** Couple doc reviews with code PRs; update validation, references, examples, and `200`/`201` boundary tests; add release notes for breaking changes or migrations. Owners sign off before merge.

### Exercise 26 — Translating API fields

A translation turns JSON field `completed` into `hoan_tat` to sound "more natural" in sample requests, while the server expects `completed`.

**Question:** How to fix?

**Solution:** Keep API field names and syntax exact; translate **explanations**, never contract tokens unless the server genuinely supports them. If aliases exist, document versions and contract-test them.

### Exercise 27 — Screenshots as single source

A guide relies solely on a screenshot showing a green button on the right; mobile layouts rearrange it.

**Question:** What should be added?

**Solution:** Text button labels, step order, expected states, accessible alt text/captions, UI version, and responsive handling. Never rely solely on color or absolute screen position.

### Exercise 28 — Superseded ADRs

TaskBox v2 moves from JSON files to SQLite, and the old ADR is deleted.

**Question:** Should history be deleted?

**Solution:** Keep the old ADR marked **Superseded** linking to the new ADR explaining why concurrency/transaction requirements changed. Deleting context obscures migration rationale for newcomers.

### Exercise 29 — Security in examples

A tutorial uses a real admin token and tells readers to disable TLS verification for convenience.

**Question:** Propose fixes.

**Solution:** Use fake sandbox tokens or secure credential instructions, least privilege, and keep TLS verification enabled. Explain certificate errors and proper trust config; never make demos "work" by lowering default security.

### Exercise 30 — Comprehensive documentation suite problem

A team builds web TaskBox with API, DB, and background worker. Newcomers fail the quick start; reviewers do not know why a queue was chosen; API snippets use old fields; CI only lints Markdown; support keeps fielding timeout/retry bugs.

**Question:** Propose an improvement plan with at least eight items and success metrics.

**Solution:** (1) Segment users/developers/operators and tasks; (2) quick start with environment, inputs, steps, and expected outputs; (3) API reference covering schemas/errors/auth/retries/idempotency; (4) ADR on queue vs. sync, ordering, and consistency scope; (5) design doc for data/transactions/failure modes; (6) runnable examples with fixtures, versions, sandboxes, and assertions; (7) CI running doctests/unit/contract/integration checks beyond linting; (8) PR checklist requiring doc updates on behavior changes; (9) doc versioning/deprecation and ownership; (10) accessibility/security review removing real secrets; (11) measure newcomer task completion, broken link/snippet rates, and support tickets; (12) verify API timeouts/retries with idempotency/reconciliation tests. Never call it **done** at the planning stage; require merged PRs, passing tests, and real reader trials.

## 25. Summary and checklist for verifiable documentation

### 25.1. Decision tree when starting to write

~~~text
                    Have a question about software?
                                |
                  +-------------+-------------+
                  |             |             |
                  v             v             v
            Do task X?     Why is it so?  Honors contract?
                  |             |             |
                  v             v             v
              User docs     Design docs   Verifiable example
                  |             |             |
         Preconditions,   Context, ADR,   Setup, inputs,
         commands, output, invariants,    expected result,
         errors and fixes  trade-offs     assertions/tests
                  |             |             |
                  +-------------+-------------+
                                |
                         Version, owner,
                         verify and maintain
~~~

Readers often span branches. A developer calling an API needs reference plus snippets; wondering why it returns `202` needs explanation/design; worrying about retry duplicates needs contract and integration evidence.

### 25.2. User documentation checklist

- [ ] Page has **clear audience and goal**, not generic intro prose?
- [ ] States product/runtime/OS versions or supported environments?
- [ ] Covers prerequisites, permissions, and demo data?
- [ ] Newcomers reach **first working result** without reading full architecture?
- [ ] Steps are ordered and commands safe to copy?
- [ ] Important steps state outputs or states to verify?
- [ ] Parameters, defaults, units, and data-altering flags explained?
- [ ] Guidance included for bad inputs, missing permissions, or common errors?
- [ ] Free of real secrets and unwarned destructive commands?
- [ ] Links to reference/troubleshooting and feedback channels?
- [ ] Shell/UI syntax tested on documented environments?
- [ ] Accessible heading hierarchy, links, tables, and diagrams?

### 25.3. Design documentation checklist

- [ ] Problem, goals, and **non-goals** stated?
- [ ] Status (`Proposed`/`Accepted`/`Implemented`/`Superseded`), owner, and version included?
- [ ] Components, boundaries, and responsibilities described?
- [ ] Data model, constraints, APIs, and state transitions explicit?
- [ ] Key invariants have enforcement/verification mechanisms?
- [ ] Failure modes, concurrency, security, privacy, and resource limits addressed per scope?
- [ ] Alternatives and selection criteria analyzed?
- [ ] ADRs explain **why chosen**, not merely the conclusion?
- [ ] Unverified assumptions explicitly labeled as assumptions?
- [ ] Migration, compatibility, and rollback plans included where needed?
- [ ] Acceptance criteria and test tiers matched to every promise?
- [ ] Diagrams match implementation or are clearly marked proposed?

### 25.4. Verifiable example checklist

- [ ] Explicitly labeled as **pseudocode, runnable example, or recorded run evidence**?
- [ ] Code includes required imports/declarations and target version?
- [ ] Inputs/fixtures and initial state defined?
- [ ] Execution command/test runner or observation method specified?
- [ ] Expected result or property clearly stated?
- [ ] Assertions verify postconditions rather than merely printing output?
- [ ] Tests cover key error and boundary paths?
- [ ] Examples avoid production data, secrets, or unauthorized external side effects?
- [ ] Randomness/clock/network/filesystem isolated or variation documented?
- [ ] Critical code snippets re-verified across version changes?
- [ ] Any CI evidence linked to commit, runtime, and environment?
- [ ] Unit tests never used to promise stronger guarantees like crash durability or external exactly-once?

### 25.5. Documentation operations checklist

- [ ] Clear owner accountable when docs drift from code?
- [ ] PRs changing API/CLI/schema check doc impacts?
- [ ] Appropriate linting, link checking, and build tests active?
- [ ] Snippet runners execute only **allowlisted** examples in sandboxes?
- [ ] Both technical reviews and target-reader trials performed?
- [ ] Docs versions align with releases, with deprecation/migration notes?
- [ ] Historical ADRs marked superseded rather than deleted when context matters?
- [ ] Outdated pages updated, flagged, or retired from navigation properly?
- [ ] Support tickets and feedback mined to spot doc gaps?
- [ ] Major promises traced to tests or suitable evidence?

### 25.6. Connecting all three documentation types

| When changing... | User docs to inspect | Design docs to inspect | Examples/tests to inspect |
|---|---|---|---|
| Command syntax | Quick start, reference | Contract/backward compatibility | CLI smoke tests |
| Data types | Inputs/outputs, validation errors | Schema, constraints, migrations | Unit/contract tests |
| Algorithms | Behavior and limits if user-facing | Complexity, invariants, trade-offs | Edge/property tests |
| Data persistence | Backups, restores, data paths | Storage ADR, concurrency, durability | Persistence/crash tests |
| Access control | Roles and forbidden actions | Trust boundaries, policies | Authorization tests |
| Timeouts/retries | When retrying is safe | Idempotency, consistency | Integration/fault tests |
| API versions | Migration/how-to | Schema evolution, deprecation | Compatibility tests |
| UI/layout | Steps and screenshots | Flows and semantics if altered | Usability/accessibility checks |
| Dependencies | Setup and install troubleshooting | Risk, versions, ABI | Reproducible build/integration |

### 25.7. Ten things to remember

1. **Documentation must answer the right reader's exact question**, not just recount what the author wants to say.
2. **User docs** guide achieving goals and fixing errors; **design docs** explain structure, rationale, invariants, and trade-offs.
3. **Verifiable examples** need inputs, environment, actions, expected results, and verification checks; a code block alone is not proof.
4. **Tutorials, how-tos, references, and explanations** serve distinct aims—organize and link them instead of stuffing everything onto one page.
5. **Specs, decisions, and current reality** must be separated by status/version so readers never mistake proposals for deployed features.
6. **Doctests, unit, integration, contract, and end-to-end tests** cover distinct scopes; never back strong claims with weak tests.
7. **Reproducibility** requires managing environments, fixtures, clocks, randomness, encoding, permissions, and dependencies.
8. **Docs-as-code and CI** detect drift, yet automated checks never replace semantic, usability, and security reviews.
9. **Documentation has a lifecycle**: ownership, versioning, reviews, deprecation, migrations, and feedback are part of quality.
10. **Trustworthy docs are honest about evidence limits**, never claiming verified status for unrun drafts or future plans.

**Conclusion:** Software development does not end when a program runs on its author's machine. A sustainable product must be **used properly, modified safely, and verified accurately** by others. User documentation turns needs into actionable steps; design documentation turns decisions into defensible context and invariants; verifiable examples turn explanations into observable conditions and checks. When all three align with code, versions, environments, and change workflows, documentation stops being a stale afterthought and becomes an **integral part of software quality and maintainability**.
