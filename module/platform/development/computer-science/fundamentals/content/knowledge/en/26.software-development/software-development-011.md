# Maintenance, Backward Compatibility, Technical Debt, and Incremental Improvement

A program that runs properly upon initial release is not guaranteed to keep running properly a year later. Data grows, product requirements change, operating systems and libraries are updated, customers continue using older app versions, while the original developers may no longer work on the project. Therefore, **software development includes preserving the ability to change safely over time**.

Within computer science fundamentals, thinking about algorithms, data structures, information representation, databases, networking, and operating systems helps explain why a small change in source code can sometimes heavily impact overall system behavior. This lesson presents deliberate maintenance, preserving compatibility contracts, managing technical debt, and evolving designs through verifiable steps.

## 1. Learning objectives

After studying, you can:

1. Distinguish the types of software maintenance and identify causes that raise the cost of change.
2. Identify **compatibility contracts** across APIs, data, events, configuration, and observable behavior.
3. Explain **backward compatibility** in concrete contexts and spot changes prone to breaking consumers even when syntax remains valid.
4. Distinguish technical debt from merely imperfect code, evaluate accumulated cost, and prioritize remediation based on impact.
5. Execute incremental improvements using behavior-protecting tests, additive changes, data transitions, and post-verification cleanup of old components.
6. Plan releases, monitoring, and recovery when multiple versions coexist.

## 2. Software maintenance: work happening after and between every release

**Software maintenance** encompasses changes aimed at fixing defects, adapting to environments, improving quality, or preventing risks throughout the software lifecycle. Maintenance is not synonymous with bug fixing alone and does not begin after "development is finished"; it happens continuously between releases.

| Maintenance type | Purpose | Example in a learning platform |
| --- | --- | --- |
| **Corrective** | Fix observed incorrect behavior. | Fixing completion-rate calculation when a course has hidden lessons. |
| **Adaptive** | Keep the system working when environments or dependencies change. | Updating code when an auth library changes its API or the database platform is upgraded. |
| **Perfective** | Improve performance, experience, or scalability to meet needs. | Optimizing lesson-list queries as learner count grows. |
| **Preventive** | Reduce future failure risk or future modification cost. | Extracting grading logic out of HTTP controllers and adding tests. |

A single change can span multiple categories: upgrading a library to patch a vulnerability is both adaptive and preventive. Classification helps explain intent, though final effectiveness must be evaluated through real behavior and risk.

### 2.1. Why is maintenance often harder than building anew?

- **Tacit knowledge:** reasons behind choosing an algorithm, data meanings, or edge cases were never documented.
- **Dependencies:** a seemingly local function is called by many modules; changing a data format may touch APIs, reports, and storage alike.
- **Existing state:** legacy data, active user sessions, cached records, and servers running multiple versions.
- **Real-world conditions:** production load and data distributions differ from test data; downtime windows may or may not be allowed.
- **Regression risk:** fixing one behavior may accidentally break another behavior users depend on.

The cost of a change across components can be pictured as:

```text
Total cost of change
  = time to understand the system
  + time to edit code and data
  + time to verify
  + time to release, monitor, and handle incidents
```

This is a mental model, not a rigid financial formula. Maintainable designs reduce understanding and verification costs; automated tests make changes less risky; operational observability catches flaws before they spread.

### 2.2. Attributes supporting safe maintenance

**Modularity:** components have clear responsibilities, explicit dependencies, and minimal cascading effects. **Understandability:** names, data types, invariants, and design rationale accurately reflect behavior. **Testability:** computational parts can be tested independently, while network and database boundaries are controllable in tests. **Observability:** suitable logs, metrics, and tracing exist without exposing sensitive data. **Deployability:** small changes can be shipped with clear paths to roll back or roll forward fixes.

These attributes connect to computer science fundamentals: algorithmic complexity affects speed as data grows; invariants and type contracts enable behavioral reasoning; database transactions govern durable persistence; network latency and failures explain why coexisting versions need compatible protocols.

## 3. Backward compatibility means keeping promises to older consumers

In a defined context, **backward compatibility** means a new component or version still supports the behaviors and formats that consumers on older versions are entitled to expect under the published contract.

Examples: a new API server continues accepting requests from older mobile apps; a new database schema still lets older services query during a transition window; a new data format can still decode previously stored records.

To avoid terminological confusion, always specify **who is the provider, who is the consumer, which versions, and which operations**. "Compatible" does not mean every version combination works in every direction. *Forward compatibility* usually refers to an older component handling data or protocols from a newer version within designed bounds—such as ignoring unrecognized extension fields. That is a different capability requiring separate testing.

### 3.1. Contract layers to examine

| Contract layer | What consumers rely on | Example of a potentially breaking change |
| --- | --- | --- |
| **API syntax** | URLs, methods, field names, data types, HTTP status codes. | Renaming `full_name` to `display_name` and dropping the old field immediately. |
| **API semantics** | Meaning of actions, values, and timing of success confirmation. | Returning `200` "saved" when the write was merely queued. |
| **Stored data** | Table structure, constraints, file formats, readability of legacy data. | Dropping a column still queried by older programs. |
| **Events/messages** | Schema, identity keys, ordering, duplicate handling rules. | Changing `lessonId` from integer to string when old consumers cannot parse it. |
| **Config/protocol** | Config variable names, defaults, authentication methods, session lifetimes. | Changing authorization defaults or requiring auth methods unsupported by older clients. |
| **Observable behavior** | Result ordering, rounding rules, error handling, pagination, timing. | Changing result ordering without deterministic tie-breaking, causing duplicates or skipped items across pages. |

A change can preserve data types yet **still break the semantic contract**. For instance, if `status = "completed"` previously meant scores were calculated and saved, and later the same string means only "submission received," older screens and integrations will misinterpret it even though the API still returns a string.

### 3.2. Additive changes vs. breaking changes

| Change | Initial assessment | What to check |
| --- | --- | --- |
| Add an *optional* response field | Usually compatible with clients ignoring unknown fields. | Do old clients use strict decoders? |
| Add a request parameter with a default preserving old behavior | Usually compatible. | Does the default genuinely preserve semantics? |
| Rename or remove an existing field | Usually breaking. | Are any clients sending or reading that field? |
| Add a **required** field in requests | Usually breaks old clients. | Can old clients send the new field? |
| Change integer to string | Can break parsers and comparison rules. | How do schema contracts and client languages handle it? |
| Add a new enum value | Can break clients using exhaustive `switch` statements. | Do clients have fallback handling for unrecognized values? |
| Internal optimization preserving committed outputs and errors | Likely compatible. | Do tests cover edge cases and real data? |
| Change calculation rule even when URL stays identical | Can break semantics. | Do users and other systems depend on the old calculation? |

There is no list of "universally safe changes": assessment depends on the actual contract, how clients are written, and support policies. **A field that is optional on the server** can still fail if an old client rejects any unknown JSON fields by default.

### 3.3. Extensible data formats

When designing APIs or messages, it is often helpful to specify how unknown fields and unknown enum values are handled, avoid repurposing a field with a different meaning, and use stable names and formats. However, an "ignore unknown fields" rule makes sense only when those fields do not affect safety or correctness. Never silently ignore fields required for authentication, authorization, or transaction protection.

Example old response:

```json
{
  "lesson_id": 42,
  "completed": true
}
```

An extended response could be:

```json
{
  "lesson_id": 42,
  "completed": true,
  "completed_at": "2026-11-29T10:00:00Z"
}
```

If the old contract permits ignoring unknown fields, clients reading only `lesson_id` and `completed` can keep working. Conversely, replacing `completed` with `progress_state` and dropping the old field may cause earlier clients to read the lesson as incomplete. If a new meaning is needed, adding fields, using a transition phase, or creating a new API version should be considered.

### 3.4. Versioning and deprecation policy

Version numbering communicates change expectations. For products publishing **Semantic Versioning** and following it strictly, `MAJOR.MINOR.PATCH` normally indicates incompatible public API changes, compatible new features, and compatible bug fixes. Yet looking at version numbers alone **does not prove** compatibility: one must know what constitutes the "public API," which versions remain supported, deployment procedures, and actual runtime behavior.

A sound policy should specify:

- Which client/API versions are supported, for how long, and how active clients are detected.
- Which changes require advance notice; transition windows; communication channels and upgrade guides.
- When something is marked `deprecated` (advised against) versus actually `removed`.
- Migration sequences, metrics tracking old usage, and how unsupported clients are handled.

Mobile apps may operate offline or not be updated promptly by users. Thus, **finishing a server deployment** does not prove **every client has migrated**.

## 4. Technical debt: short-term benefit vs. future repayment cost

**Technical debt** refers to design or implementation choices that create extra cost during later development, testing, or operations—often because the team accepted a quick or simple shortcut in the immediate context. The "debt" metaphor helps distinguish:

- **Principal:** the effort required to change the design or eliminate the source of friction.
- **Interest:** the ongoing extra time, risk, and effort incurred whenever working on top of that design.

Technical debt can be **deliberate**: a team chooses a direct integration during a trial to validate demand before investing in flexible architecture. It can also be **inadvertent**: incomplete understanding, shifting requirements, or data growth rendering a once-reasonable approach unsuitable.

**Not every imperfect piece of code is debt that needs immediate repayment.** A short, rarely changed, easily tested function may be acceptable despite stylistic flaws. Conversely, a database table lacking a critical constraint can be a major risk even if the code looks tidy.

### 4.1. Common manifestations

| Manifestation | Common "interest" | Repayment option to consider |
| --- | --- | --- |
| Business logic duplicated across multiple places | Every fix must update and test multiple copies. | Consolidate rules after verifying they share identical semantics. |
| Cross-dependent modules | One change ripples across folders, hard to test independently. | Define clear boundaries, invert dependencies where appropriate. |
| Missing tests on critical paths | Every edit needs heavy manual testing and risks regressions. | Add characterization tests before refactoring. |
| Missing indexes for frequent queries | Processing slows with data size, reducing stability. | Inspect execution plans, add proper indexes, weigh write overhead. |
| Outdated unsupported libraries | Hard to patch, incompatible with new OS or runtimes. | Plan version-by-version upgrades and verify compatibility. |
| Unclear API contracts | Teams interpret differently, frequent integration bugs. | Document schemas, examples, contract tests, and change policies. |

The more often a component is modified, the more "interest" from confusing design accumulates. When evaluating debt, ask: **which parts change frequently, how many people are affected, what consequences do bugs cause, and what small steps can improve it?**

### 4.2. Prioritizing with data

Not every risk needs converting into currency. Still, track indicators such as: hours spent fixing/testing a change; regression counts; incident frequency; recovery times; latency and error rates; percentage of changes touching multiple components; and time required to upgrade dependencies.

Illustrative example: because progress-calculation logic is duplicated, the team spends roughly **4 extra hours per month** fixing and testing across places. If consolidating logic takes **12 hours** and truly eliminates the duplicated work, the simple payback period is:

```text
12 hours / (4 hours per month) = 3 months
```

This is solely a **decision-making estimate**, assuming change frequency stays constant, the new solution adds no new overhead, and no deployment risks intervene. Never treat the arithmetic as certainty; for data-loss risks or security vulnerabilities, severity can outweigh payback calculations.

A technical debt register should capture: location, symptom, impact, evidence, repayment plan, estimated cost, owner, priority criteria, and review date. Avoid vague entries like "need to refactor the whole system"; replace them with concrete items like "extract progress-calculation rules and add 6 tests covering currently failing edge cases."

### 4.3. When should debt be repaid?

Prioritize when debt causes bugs or high risks, sits on a path slated for frequent changes, blocks a high-value requirement, or has a low-cost fix. Deliberate deferral is reasonable when code is stable, impact is low, changing carries more risk than keeping, or the system is nearing retirement. **Decisions to defer** should also record reasons and revisit dates.

## 5. Incremental improvement: small steps to manage uncertainty

**Incremental improvement** divides a large change goal into small steps, each with clear scope, deployability, and verification. The goal is not just smaller commits; it is reducing how many assumptions and failure causes must be handled simultaneously.

In *refactoring*, internal structure changes **while preserving observable behavior under the current contract**. Adding features, changing business rules, and migrating data can accompany improvements, yet must be identified separately since they are no longer pure refactoring.

### 5.1. A small improvement cycle

1. **Pick a pain point with evidence:** bugs, latency, poor testability, or slow changes.
2. **Document behavior to preserve:** inputs, outputs, errors, states, and security constraints.
3. **Add a safety net:** unit tests for logic, integration tests for data, contract tests for APIs.
4. **Make one small change:** extract a function, add an optional field, switch one read/write path, or gate a feature behind a flag.
5. **Verify:** run relevant tests, compare outputs, and observe operational signals.
6. **Release with control:** expand scope gradually as evidence accumulates; roll back or disable flags if failure signals appear.
7. **Clean up old parts safely:** once confirmed no dependents remain and legacy data handling is planned.

Not every change is easily reversible. Toggling a feature flag can revert execution paths; deleting data or destructive structural changes may be impossible to "roll back" without backups and recovery plans.

### 5.2. Example: refactoring a calculation rule

Suppose an HTTP controller handles both authentication and score summation. We want to extract the scoring formula into a pure function for easier testing **without changing the rule**: each correct answer earns 10 points, capped at 100.

Before:

```javascript
function submitQuiz(req, res) {
  // Authentication and authorization already performed in middleware.
  let score = 0;
  for (const answer of req.body.answers) {
    if (answer.correct === true) score += 10;
  }
  if (score > 100) score = 100;
  res.json({ score });
}
```

After a small extraction step:

```javascript
function calculateQuizScore(answers) {
  let score = 0;
  for (const answer of answers) {
    if (answer.correct === true) score += 10;
  }
  return Math.min(score, 100);
}

function submitQuiz(req, res) {
  // Authentication and authorization remain part of the HTTP flow.
  res.json({ score: calculateQuizScore(req.body.answers) });
}
```

Characterization tests before and after can include: no answers → `0`; two correct answers → `20`; fifteen correct answers → `100`; `correct` values other than boolean `true` are ignored. The example assumes input data was validated at the request boundary; if schema validation is missing, that is a separate task requiring compatibility assessment when altering error behavior.

This small change creates a **boundary** so future optimizations or rule additions happen deliberately. It does not automatically prove the function matches every product rule; cross-check actual requirements.

## 6. Major example: renaming a data field while multiple versions run

Suppose a system has a `learners` table containing a `full_name` column. A new requirement wants to rename it to `display_name` to reflect the name learners choose to show. Older apps, reporting services, and servers mid-deployment still read and write `full_name`.

Renaming directly:

```sql
-- DO NOT do this immediately if older versions still depend on full_name.
ALTER TABLE learners RENAME COLUMN full_name TO display_name;
```

can immediately break queries from older versions. A safer approach is **expand → migrate → contract**.

### 6.1. Phase 1 — Expand the schema

Add the new column without removing the old one. PostgreSQL example:

```sql
ALTER TABLE learners
ADD COLUMN display_name TEXT;
```

In this phase, `full_name` remains the **authoritative source of truth**. Older versions still know only the old field; newer versions, when writing names, write `full_name` and simultaneously update `display_name`. Any read path deciding the official name continues reading `full_name` while older servers can still write to it.

A newer API version can return **both fields**, holding the same value from the active source of truth:

```json
{
  "learner_id": 42,
  "full_name": "An Nguyen",
  "display_name": "An Nguyen"
}
```

At this point, the new name is merely an **alias** for the same content. If `display_name` is later allowed to differ from a legal or full name, that is a **separate semantic change** requiring requirements, privacy review, and migration planning beforehand.

> **Critical pitfall:** You cannot simply "write both fields in the new version and prefer reading the new field" and assume safety. An older server or process still writes only `full_name`, leaving `display_name` stale. Keep one authoritative source while two versions coexist, or design synchronized updates where all write paths pass through (e.g., carefully tested database-level sync).

### 6.2. Phase 2 — Transition write paths and verify data

Proceed sequentially:

1. Deploy new code capable of reading the expanded schema; verify the old system keeps working.
2. Migrate remaining services, scheduled jobs, and integrations writing `full_name` to the new version.
3. Confirm **no old write paths remain** using version logs, telemetry, and component audits—not just by seeing the main app deployed.
4. Synchronize historical data from `full_name` to `display_name`, batching with transactions and limits suited to data volume, then check for discrepancies.
5. Once data is synced and no old writers remain, switch new code to read `display_name` as the source of truth; continue emitting `full_name` for supported old clients.

Illustrative sync statement for a **small test table**:

```sql
UPDATE learners
SET display_name = full_name
WHERE display_name IS DISTINCT FROM full_name;
```

In large systems, never run an unthrottled full-table update casually: batch by primary key, monitor locks/I/O/WAL, support resuming after interruptions, and verify outcomes. This sync must also avoid overwriting a `display_name` legitimately diverged from `full_name` under newer rules; in this example, both fields **retain identical semantics** until transition finishes.

### 6.3. Phase 3 — Contract once dependencies are gone

Consider removing `full_name` only when:

- Servers, jobs, and integrations no longer read/write the old column.
- Client versions using the old API field have passed their support window per policy, or are served through an appropriate translation layer.
- Data, backups, recovery plans, and reporting impacts have been checked.
- Metrics confirm the new processing path operates stably.

Only then can the team drop old write paths, retire the old API response field as scheduled, and finally drop the column after the transition. **Dropping a column is a potentially data-destructive change** needing its own decision; rolling back app code will not recreate deleted data.

### 6.4. Why deployment order matters

| Combination during rollout | Expectation | How to guarantee |
| --- | --- | --- |
| Old app + new schema with both columns | Works | Preserve `full_name`, constraints, and old semantics. |
| New app + expanded schema | Works | New code understands both columns and keeps using the source of truth during transition. |
| New app + old schema lacking new column | Likely fails | Deploy schema expansion before releasing code requiring the new column. |
| Old app + schema with `full_name` dropped | Fails if still querying that column | Contract only after proving old versions are out of the serving path. |

The sequence **expand first, compatible code next, migrate data, drop old last** lowers risk in systems using **rolling deployments**. Exact steps depend on database engine, locking behavior, schema versions, network, and deployment setup; test in a representative environment first.

## 7. Mechanisms supporting incremental improvement

### 7.1. Feature flags and percentage rollouts

**Feature flags** toggle a new code path by environment, user group, or traffic percentage. A common sequence is internal testing → small cohort → wider cohorts → everyone. At each step, inspect error rates, latency, data anomalies, and user feedback.

Yet flags do not replace tests. Long-lived branches can diverge; disabling a flag does not undo data already written in a new format. Establish owners, review dates, and flag removal schedules once transition finishes.

### 7.2. Strangler pattern: replacing incrementally around boundaries

For large systems, place a routing boundary or stable interface and migrate one capability at a time from the old component to the new one. For example, a new service handles lesson-recommendation queries while login and progress writes remain in the legacy system. Each migration step must identify data ownership, access permissions, shared logic, and network failure handling.

This is **one option** when boundaries are clear and traffic can shift incrementally; it is not a default reason to split a system into microservices. If two components must write shared data under tight constraints, premature splitting can sharply raise transactional complexity.

### 7.3. Contract testing

Systems with multiple consumers should specify what each consumer genuinely relies upon from a provider: field names, types, error values, versions, auth requirements, and semantics. Contract tests verify whether a new provider still honors commitments agreed with older consumers.

For example, an old consumer needs only:

```json
{
  "lesson_id": 42,
  "completed": true
}
```

The contract must define what `completed` means and when its value changes; testing merely that the field exists is insufficient. Contract tests complement, rather than replace, integration and end-to-end tests for data and failure cases.

### 7.4. Observation, control, and recovery

Before switching paths, establish a **baseline**. During release, track metrics segmented by version/cohort: HTTP error rate, p95/p99, queue depth if applicable, data-write errors, legacy API usage rate, and result discrepancies between computation paths.

Predefine **halt or reversal thresholds**: for example, error rate rising above an agreed limit over a window with sufficient sample size. Concrete numbers must come from real baselines and service objectives, not illustrative examples treated as universal standards.

Recovery can involve disabling flags, routing traffic back to the old path, restoring a code version, or shipping a fix. When data has been transformed, verified recovery or reverse-migration plans are needed; rolling back code alone may leave older versions unable to read new data.

## 8. Testing and conditions proving compatibility

A sound test plan covers multiple perspectives:

| Test | Question to answer |
| --- | --- |
| **Unit** | Do calculation rules hold across boundaries and edge cases? |
| **Characterization** | What does legacy code currently return, including behaviors consumers rely on? |
| **Data integration** | Can both old and new app versions read/write against the transitional schema? |
| **API/event contract** | Do old consumers still understand responses, error codes, and semantics? |
| **End-to-end** | Can users complete the workflow from action to persisted data and response? |
| **Performance** | Under representative load, do p95/p99, throughput, and error rates meet targets? |
| **Recovery** | When a process or transition step fails, does the system recover as expected? |
| **Security** | Do changes preserve permission checks, authentication, and data exposure limits? |

Characterization tests require careful review: not every legacy bug is worth keeping. If the current system returns wrong results, the team must distinguish **behavior to preserve** from **bugs to fix intentionally**, communicating changes if consumers have come to rely on that quirk.

### 8.1. Version and data matrix

Build a minimal matrix:

1. **Old client → new API:** do supported operations still work?
2. **New client → new API:** do new features work without losing old behavior?
3. **Old app → transitional schema:** are current queries/writes still accepted?
4. **New app → transitional schema:** are there no misreads when both versions coexist?
5. **Historical records → new reader:** are old data records decoded, converted, and integrity-checked?
6. **Mid-process failure:** if deployment stops halfway, how can it resume or recover?

Pay attention to **retries**, duplicates, out-of-order requests, and slow responses. In distributed systems, messages can be redelivered; processing logic needs idempotency or proper data constraints rather than assuming every request runs once.

## 9. Deciding between patching now, paying debt, and replacing systems

When facing a hard-to-maintain component, four paths typically exist: (1) leave as-is and monitor, (2) fix small-scope bugs, (3) refactor incrementally, (4) replace the component. Weigh:

- **Impact:** how many users does it serve; can mistakes cause data loss or unauthorized access?
- **Change frequency:** how often per quarter must the team edit this area and how long does it take?
- **Known correctness:** are tests, contract descriptions, and characterization data available for comparison?
- **Dependency scope:** changing one function, one API, one table, or multiple services at once?
- **Transitionability:** can both run side-by-side, shift traffic gradually, preserve legacy data, and measure results?
- **Lifecycle cost:** include development, testing, operations, and supporting old clients.

Replacing software wholesale is sometimes justified—for example, when an old platform is end-of-life and cannot meet necessary security requirements. Yet when a system runs stably, a complete rewrite risks reintroducing solved bugs while causing data drift and protracted migrations. Compare using concrete evidence and deployment plans.

### 9.1. Recording revisitable decisions

A brief record in ADR (*Architecture Decision Record*) format might contain:

```markdown
# ADR-012: Transition learner names via additive schema

## Context
Old clients read full_name; application versions roll out via rolling deployment.

## Decision
Add optional display_name, keeping full_name as the source of truth
while old write paths exist. Migrate each consumer, verify data,
then drop the old column after the support window.

## Trade-off
Temporarily maintain two columns and forwarding code, in exchange for
keeping older versions operational during deployment.

## Verification
Monitor old write paths, audit name discrepancies, track API errors,
and test recovery before any destructive change.
```

ADRs help successors understand why seemingly "redundant" code still needs to exist. When conditions change, create a new decision or update per project history conventions; avoid erasing rationale behind past decisions.

## 10. Practice exercise

**Context:** An API returns a list of courses using `page` and `size` parameters. The new system wants to switch to `cursor` pagination because data is growing quickly, yet older apps still use page-number pagination.

1. List at least three parts of the **old contract** beyond the two parameter names: e.g., result ordering, error codes, and page semantics.
2. Design a compatibility plan: support `page/size` during transition, add `cursor` with clear rules; how should requests sending both parameter styles be handled?
3. State one benefit and two limitations of offset pagination when data mutates while a user flips pages.
4. Design tests for old clients, new clients, newly inserted data, and deleted data between two requests.
5. Define two metrics proving legacy support can be retired and write a short ADR for the decision.

**Hint:** If a query uses only `ORDER BY created_at` when multiple courses share creation timestamps, ordering can be unstable. A stronger cursor pagination uses a total ordering like `(created_at, id)` with a cursor encoding both values; during design, clarify sort direction, filters, and data-mutation behavior. Moving to cursors **does not solve all consistency issues automatically**: updated or deleted records can still shift result sets over time.

## 11. Checklist before maintenance or migration

- [ ] Identified maintenance type, real problem, and measurable goal.
- [ ] Distinguished bugs needing fixes from legacy behaviors that must stay supported.
- [ ] Listed relevant consumers, versions, data formats, and contracts.
- [ ] Added characterization tests, contract tests, and key failure-case tests.
- [ ] Quantified or described technical debt impact before prioritizing.
- [ ] Split large changes into verifiable phases.
- [ ] Ordered schema expansion, code deployment, data migration, and contraction properly.
- [ ] Established detection of active old versions and a deprecation policy.
- [ ] Defined monitoring metrics, halt thresholds, recovery methods, and owners.
- [ ] Recorded decisions, trade-offs, and triggers for re-evaluation.

**Takeaway:** Maintainability is not merely readable source code. It is the ability to **change software while preserving necessary commitments to users and other components**. Backward compatibility helps systems survive across versions; managing technical debt prevents change costs from rising silently; incremental improvement helps teams learn from evidence and lower risk with every release.
