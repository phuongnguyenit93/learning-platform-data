# TOCTOU

## 1. What is TOCTOU?

**TOCTOU** stands for **Time of Check to Time of Use**: a state or object is checked at one moment, but is altered before the system uses the result of that check. An execution decision may therefore rely on a condition that no longer holds or apply to a different object than the one checked.

For example, a system checks that a promo code has not been used, and only afterward records its usage. Two concurrent requests can both pass the check before either updates the state. If the recording step does not check and transition state consistently, the same benefit may be granted twice.

Another example is checking a file by path and then reopening that path for processing. If the reference is replaced between the two steps, the processed data may not be the data that was inspected.

In the **Business logic security** chapter of the security requirements module, the goal of learning TOCTOU is to turn timing gaps into concrete requirements on invariants, object identity, versioning, action permissions, and commit boundaries. Requirements must link to risks, architecture, and test criteria throughout the development lifecycle.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify the check step, the use step, and states that can change between them.
2. Write invariants and define the point at which a decision takes effect.
3. Distinguish guarantees of conditional updates, locks, transactions, versioning, and immutable identifiers.
4. Specify behavior when permissions are revoked, jobs are delayed, or external outcomes are undetermined.
5. Build test cases with controlled interleavings to prove the system upholds requirements.

## 2. Identifying the Three Components of a Gap

A TOCTOU scenario typically has three components:

| Component | Question to Answer | Example |
|---|---|---|
| Check | What did the system verify? | Voucher is available and belongs to the right user |
| Window of change | Who or what can change the condition? | Another request uses the voucher, an admin revokes it, or a worker updates it |
| Use | What effect did the check result authorize? | Grant discount and record voucher as redeemed |

The gap does not need to span multiple seconds. It may be merely the interval between two statements, yet still be interleaved by another thread or transaction. Conversely, workflows spanning queues, approvals, and external services can create gaps lasting minutes or longer.

TOCTOU also does not require multi-threading within a single process. A sequential process can still read state and wait on network I/O while another process modifies shared data. Running a single worker at one point is insufficient if another write path exists.

### Example Interleaving Schedule

```text
T0: Request A reads voucher: AVAILABLE, version = 7.
T1: Request B reads same voucher: AVAILABLE, version = 7.
T2: A decides to grant benefit based on T0 result.
T3: B decides to grant benefit based on T1 result.
T4: Both A and B write state REDEEMED without constraining prior state.
```

The final `state` field holds only one value `REDEEMED`, yet two benefits may have been granted. Looking only at the final state of the record does not prove the invariant "a voucher grants a benefit at most once" was preserved.

### Distinguishing from Related Flaws

- **Race condition** is the broader concept of behavior depending on execution schedule. TOCTOU focuses on the relationship between a check result and its subsequent use.
- **Stale data** does not necessarily cause a security flaw if business rules permit using a snapshot within a defined scope. It becomes a problem when the system promises current state yet relies on an expired snapshot.
- **Lost update** is an overwrite update pattern that can appear alongside TOCTOU, though not every TOCTOU is a lost update.
- **Idempotency** controls retries of the same operation. Two distinct operations can still both consume a resource if shared constraints are missing.

## 3. From Threat Model to Security Invariants

Do not specify simply "avoid TOCTOU." State the asset, trusted conditions, and disallowed outcomes.

| Asset or Workflow | Condition That Can Change | Disallowed Outcome | Invariant or Requirement to Uphold |
|---|---|---|---|
| Single-use voucher | State and owner | Granting benefit twice or to wrong user | A voucher yields at most one valid benefit for the exact subject |
| Inventory | Available quantity | Committing sales beyond allowed quantity | Checking and reserving items never exceed stock budget |
| Approval workflow | Amount, destination, version | Executing unapproved content | Executed content matches exact approved revision |
| Authorization | Roles, tenant, ownership | Acting past revocation time per contract | Decisions obey published revocation semantics |
| Uploaded files or objects | Reference, content, version | Using data different from inspected data | Inspection results bind to exact version of used data |
| Background jobs | Object state while queued | Running a cancelled or ineligible request | Workers execute per state and permissions effective at defined point |

For each row, identify every party capable of mutating state: users, services, administrators, workers, callbacks, and maintenance tasks. A lock protecting only one write path while another path bypasses it provides no assurance for the asset.

A useful phrasing template:

> When performing action A on object O, the system must preserve condition P at decision point L or use an authority validly bound to O and version V per contract. Any change capable of falsifying P must be serialized or detected prior to committing effects. If a conflict is detected, the system produces no unauthorized effects and returns a deterministic state.

Symbols must be replaced with product-specific content. Do not let "P is valid" or "handle safely" remain undefined placeholders.

## 4. Determining When a Decision Takes Effect

### 4.1. Linearization Point

A **linearization point** is the logical moment when a concurrent operation is deemed to have taken effect, as if competing operations were arranged into one consistent order. In a concrete implementation, that point may tie to transaction commit or a conditional update guaranteed by the storage system.

This concept clarifies "who wins." For a single-use voucher, at most one transaction may commit benefit consumption. Losing requests must receive a conflict or already-used result per contract, and must not proceed to grant benefits merely because they once read `AVAILABLE`.

Not every step in a system shares one commit point. Writing internal data and calling an external service usually have distinct boundaries. State guarantees for each boundary rather than assuming the entire chain is atomic.

### 4.2. Validity of Permission Checks

Specifications must select appropriate semantics, for example:

| Model | When Are Permissions Valid? | What Must Be Specified |
|---|---|---|
| At job acceptance | Accepting work creates a bounded execution authority | Object, content, expiration, revocability, and granted scope |
| At execution start | Queued job must be re-checked before producing effects | How checks bind to execution step without opening a new gap |
| Per sensitive stage | Long workflow re-evaluates at defined milestones | Which stages stop when permissions change, and handling of completed parts |

No single model fits every product. An already-accepted job may be allowed to proceed under one contract, yet must stop before execution under another.

If the requirement is that permission revocation takes immediate effect for all uncommitted operations, the system must serialize revocation decisions with execution decisions within the commit scope. Merely "re-checking right before acting" still leaves a gap if the two steps lack consistent linkage.

Revoking permissions does not automatically reverse already-committed effects. Effects requiring compensation or cancellation need dedicated workflows and explicit execution authority.

### 4.3. Time Can Also Change Conditions

An entitlement or quote can expire even if nobody updates the record. Thus, version checks alone do not protect all time-dependent conditions.

Requirements must identify the authoritative clock, time zone, expiration boundary, and evaluation timestamp. If an entitlement was valid at intake but used only after a long queue wait, clarify whether it remains usable or must be re-verified.

Do not take an old timestamp from a request or snapshot and treat it as "current time." Likewise, check the semantics of time functions in the chosen data store; identical function names do not guarantee they reflect the exact instant required by the specification.

## 5. Business Example: Single-Use Voucher Redemption

### 5.1. An Approach with a Gap

```text
voucher = read(voucher_id)
require voucher belongs to authenticated user
require voucher.state == AVAILABLE

grant_benefit()
write(voucher.state = REDEEMED)
```

Two requests can both pass `require`, or ownership and state can change after being read. If `grant_benefit()` already caused hard-to-reverse effects, writing the state at the end cannot undo the damage.

### 5.2. Conditional Updates

Suppose a simplified example has vouchers owned by one user, without expiration or other campaign conditions. An illustrative SQL operation could be:

```sql
UPDATE voucher
SET state = 'REDEEMED',
    redeemed_by = :verified_subject,
    redeemed_operation = :operation_id,
    version = version + 1
WHERE voucher_id = :voucher_id
  AND tenant_id = :verified_tenant
  AND owner_id = :verified_subject
  AND state = 'AVAILABLE'
  AND version = :expected_version;
```

Parameters `verified_subject` and `verified_tenant` must originate from server-verified identity. Parameter syntax here is illustrative and assumes no specific data-access library.

With a conditional update mechanism providing appropriate consistency guarantees, only the transaction that actually transitions the qualifying record is deemed the winner. Check the update outcome; never assume executing the statement without error means a row changed.

- If exactly one row transitioned and the transaction commits, proceed per benefit-granting contract.
- If zero rows transitioned, classify the outcome per authoritative state: conflict, insufficient permission, stale version, or previously completed operation.
- Never grant benefits after a failed update merely because an earlier read was valid.

If voucher recording and benefit granting reside in the same data store, they must commit consistently per design. If benefit granting is an external effect, use a hold state or durable intent and corresponding integration flow; the statement above does not make external effects atomic.

### 5.3. Limits of the Example

In real products, eligibility may also depend on campaign, aggregate budget, expiration, policy version, and order type. Protecting only the voucher's `version` field does not automatically protect those other objects.

Every meaningful change relative to a version must update the version under the same contract. If an admin tool changes ownership without incrementing the version, version checks may miss that change. Required conditions should be checked directly or bound via a complete versioning mechanism.

Idempotency must be specified separately so retrying the same operation returns old results without granting benefits again. Two distinct `operation_id` values must still contend for the same voucher invariant.

## 6. Choosing Mechanisms by Invariant and Scope

### 6.1. Transactions Do Not Automatically Solve Every TOCTOU

Placing statements inside a transaction defines a commit boundary, but isolation levels and data-access patterns dictate how other transactions interleave.

For example, two transactions both reading "one seat remaining" and then inserting two distinct rows might not contend on the same row. Protecting only written rows may not preserve an aggregate invariant. Identify the data set, aggregate conditions, and mechanisms guarding mutations capable of falsifying those conditions.

For each storage engine, verify the actual behavior of the chosen isolation level and operations. Labels like "transaction," "snapshot," or "lock" are insufficient acceptance criteria.

If using serialization mechanisms that abort conflicting transactions, the application must handle those outcomes. Retries must re-read data and re-evaluate business conditions; never replay effects based on a stale snapshot.

### 6.2. Locks Must Have the Right Scope

A lock is useful only if every operation capable of falsifying the condition follows the same protection protocol within the required scope.

| Case | Common Misconception | Requirement to Add |
|---|---|---|
| In-process lock | Assumed to protect the whole cluster | Specify how other instances and write paths coordinate |
| Locking after reading | Data read prior to lock may already be stale | Re-check inside the appropriate protected region |
| Single-row lock | Invariant spans multiple rows or nonexistent records | Guard the full set of relevant objects and conditions |
| Multi-object lock | Mutual waiting or long hold times | Lock ordering, wait timeouts, and failure handling |
| Network calls while holding locks | Resources held long when dependencies slow down | Appropriate reservation flows and execution boundaries |

If a lock cannot be acquired or times out, never proceed as if resource usage rights were granted. Return state or transition work to a waiting step per contract.

### 6.3. Version Checks Must Cover Real Conditions

Optimistic concurrency control uses versions to detect whether an object changed since being read. This mechanism requires:

- Version checked within the mutating commit operation or equivalent mechanism.
- Every impactful update changes the version per contract.
- When conditions depend on multiple objects, protect all relevant versions or shared invariants.
- On conflict, never auto-increment `expected_version` and reuse the old decision.

For example, a request approved at version 12 must not auto-switch to version 13 to pass checks if version 13 has a different amount or recipient. Version conflicts must trigger re-evaluation and re-approval per policy.

### 6.4. Same Old Value Does Not Guarantee Same History

An object can move from state A to B and back to A. Comparing only state values may miss that permissions or conditions changed between reads. This is commonly called the ABA problem.

Versions or generation IDs help distinguish that history. If an object is deleted and recreated, do not assume the same name and a small version number refer to the same old object. Identifier contracts must distinguish existence instances or generations if requirements depend on it.

### 6.5. Data Constraints Support Invariant Enforcement

Unique constraints, check constraints, or conditional updates create an enforcement layer close to the data. For example, a benefit-grant event with a unique business key helps prevent duplicate posting within that scope.

However, a unique constraint on `operation_id` does not prevent two distinct operations from both using one voucher. Each constraint must be checked against the invariant actually needing protection. Never infer whole-workflow guarantees from a constraint protecting a narrower scope.

## 7. TOCTOU with Files and Uploaded Objects

### 7.1. Paths Are Not Immutable Identities

A path string can resolve to different objects at different times. Filenames can be renamed, references replaced, and intermediate directories altered depending on the environment.

The check-then-reopen pattern easily opens a gap:

```text
require path is allowed
require file_at(path) passed inspection

later:
    process(open(path))
```

Validating path strings or syntactic normalization does not prove the final target resides inside the permitted scope and is the exact object inspected. Blocking one reference type at the final component also fails to cover intermediate components or alternative platform identifiers.

Requirements should state that resources must be opened within permitted scope using platform mechanisms, verifying exact object type, and maintaining a trusted binding to that object. If the goal is exclusively creating a new file, use a creation operation guaranteed not to overwrite existing objects; checking "does not exist" before creating is another gap.

### 7.2. Same Handle Does Not Guarantee Same Content

Holding a handle to an object can avoid re-resolving names to different objects. However, object contents can still be modified if another party holds write access. Distinguish two requirements:

1. Use the exact object whose identity was verified.
2. Use the exact byte version that was inspected.

Depending on the case, require immutable content, snapshots, staging areas with controlled write access, or appropriate locking. Never conclude a file is safe merely because the application opened it once.

### 7.3. Example Upload Scanning and Processing Pipeline

An illustrative data contract might bind scan results to:

```text
tenant_id
artifact_id
artifact_generation_or_version
content_digest
content_size
inspection_policy_version
verdict
```

Workflow requirements:

1. Receive data into an object version immutable throughout the inspection and usage lifecycle.
2. Scanner reads that exact version and produces a source-verified verdict.
3. Inspection verdict binds to corresponding ID, version, and content.
4. Workers proceed to process only when state, permissions, and version meet published conditions.
5. Workers use the exact inspected version, rather than re-resolving a name that may point to a new version.

Digests aid content binding but do not replace protecting verdict source and identity. Never trust a client-declared digest as proof that the scanner read that data.

If an inspection policy expires or is revoked, define whether old verdicts remain usable or require re-scanning. If bytes change, verdicts for the old version must not transfer automatically to the new version.

## 8. Queues and External Effects

### 8.1. Being Queued Does Not Mean Conditions Still Hold

A job may be created while the object is valid, yet run only after permissions were revoked, the object was cancelled, or content changed. A payload in a queue is evidence that a request was created, not proof of current execution eligibility.

Job contracts must define:

- Requester identity and worker delegation permissions.
- Permitted object, tenant, version, and content.
- Conditions locked at intake versus conditions re-evaluated at execution time.
- Execution authority expiration, revocability, and status when no longer eligible.
- Behavior when work is redelivered, duplicated, or effects are uncertain.

A signature on a payload helps verify data per chosen mechanism, but does not prove permissions remain valid at execution time. If immediate revocation is required, provide appropriate checks or revocation serialization; merely holding a signed payload long-term does not meet that requirement.

### 8.2. Reservations Instead of Relying on a Stale Read

When moving from internal data to external effects, reservation states may be needed. For example, budget is reserved via a consistent internal decision, and then an identified job executes the corresponding effect.

Reservations must have an owner, scope, state, and release rules. If the external party has not returned an outcome, do not treat waiting past timeout as proof the effect did not occur. Early release can let another job reuse the budget while the prior job still finishes.

Persisting outbound intent alongside internal transactions prevents losing committed work. It does not solve content or permission changes occurring before the worker dispatches. Workflows must clearly choose which authorities are locked and which conditions require re-evaluation.

### 8.3. Leases and Fencing Have Scoped Guarantees

If a worker holds a lease to execute, lease expiration does not prove the worker stopped. The old worker may lose contact with the coordinator yet still call the target resource.

Fencing tokens can assist when the target resource checks owner sequence or generation and rejects operations from stale owners per contract. A token merely logged, rather than enforced where effects occur, creates no guarantee.

Even with fencing, specify how already-started effects are handled. A new token does not undo committed work or stop an effect lacking cancellation support. Where targets lack necessary mechanisms, document the limits and choose reconciliation, new-issuance limits, or appropriate reservations.

### 8.4. Conditions at Target Systems

If decisions depend on state in another service, checking at the source and calling a target API can create cross-service TOCTOU. The target API may need version preconditions, atomic state transitions, or bound execution tokens.

Specifications must identify where decisions are authoritative and where conditions are enforced. Do not assume locks in service A prevent mutations in service B when B does not participate in the same protocol.

## 9. Authorization Caching and Revocation Semantics

### 9.1. Cache Age Is Part of the Contract

If permissions or ownership are cached, define maximum staleness windows and acceptance scope. For example, a product may allow decisions using stale permissions for at most 5 seconds after revocation commits at the authoritative source. This is a different commitment from immediate revocation.

With a 5-second window example, define:

- Which timestamp at the authoritative source starts the clock.
- Which actions must not start or commit past the cutoff.
- Handling of already-accepted jobs and previously committed effects.
- How propagation budget, cache age, and clock skew are accounted for.
- Behavior when data cannot be verified within the allowed window.

The 5-second number is an illustrative example, not a general recommendation. Different operations may need different contracts depending on impact and architectural capabilities.

### 9.2. Cache Invalidation Also Has Races

A request can read stale data, then a revocation event deletes the cache, and then the first request populates the cache with the stale data. Thus, emitting a "clear cache" event alone does not prove stale permissions are never reused.

Mechanisms such as versions, policy epochs, age checks, or synchronization aligned with commitments are needed. Cached values must bind to exact tenant, subject, object, and permission scope; under-scoped cache keys can introduce additional data-isolation flaws.

If permissions cannot be verified at the required assurance level, define specific behavior such as rejecting sensitive operations or holding for verification. Never silently default to allow because the identity system is temporarily unreachable.

## 10. Specifying Conflict Handling, Errors, and Observability

### 10.1. Distinguishing Outcomes

Outcomes should be distinguished where meaningful to APIs or workflows:

| Outcome | Meaning | Behavior to Specify |
|---|---|---|
| Version conflict | Data changed since read | Re-read, re-evaluate, or require re-approval |
| Condition no longer met | Budget exhausted, cancelled, expired, or already used | Do not proceed with effect based on old decision |
| Insufficient permissions | Subject not permitted within current scope | Reject per policy, avoiding sensitive object disclosure |
| Undetermined outcome | External effect may have occurred | Retain state and reconcile; do not blindly retry |
| Same operation completed | Retried request under idempotency contract | Return or reference prior outcome per current permissions |
| Cannot verify condition | Authoritative source unavailable | Apply chosen bounded failure policy |

Retries must be bounded and re-evaluate all relevant conditions. Never loop indefinitely on conflict and never alter expected versions merely to make requests succeed.

### 10.2. Evidence to Retain

Audit or business trails must suffice to reconstruct decisions: identity and tenant, operation, object ID and generation, checked versions, decision conditions, committed versions, outcomes, correlation IDs, and timestamps per defined source.

For external effects, reference execution intent, dispatch attempts, responses, callbacks, and reconciliation results. For files, link inspection outcomes to exact content versions.

Do not log secrets, tokens, or full sensitive payloads as a substitute for audit design. Read, edit, export permissions, and retention durations for evidence must be specified per needs.

### 10.3. Metrics Do Not Replace Enforcement

Useful metrics include conditional-update conflicts, stale-version rejections, jobs aborted before execution, stale-permission detections, undetermined states, and reconciliation backlog age.

High conflict metrics do not automatically prove an attack; they can stem from legitimate load or contention-prone design. Conversely, zero conflict logs do not prove absence of TOCTOU if an entry path is unprotected.

Detecting after the fact that a benefit was granted twice is an observability and remediation mechanism. If the requirement is preventing duplicate issuance at execution time, post-event alerting alone fails that requirement.

## 11. Illustrative Security Requirements Set

The requirements below are templates for varying scopes. When applying them, select the right permission model and replace references with project assets, policies, commit points, and parameters.

| ID | Requirement | Acceptance Evidence |
|---|---|---|
| TC-01 | Every sensitive operation must identify decision conditions, authoritative source, object, scope, and effective point; every path mutating conditions must be included in design | Operation matrix, write paths, and commit points |
| TC-02 | Single-use vouchers produce at most one committed benefit; availability checks and consumption recording must have consistent guarantees within the commit scope | Two distinct operations competing for the same voucher |
| TC-03 | Version-based decisions commit only when exact object, generation, and related versions still hold; conflicts must not swap versions to reuse old decisions | Content modification, generation change, and multiple dependent objects |
| TC-04 | Approvals must bind to specific content and revision; modifying sensitive fields must invalidate or require re-approval per policy | Changing amount or recipient between approval and execution |
| TC-05 | For operations with immediate revocation contracts, revocation and execution must serialize within commit scope; uncommitted operations after revocation must not use old permissions | Interleaving schedule and commit-order evidence |
| TC-06 | Background jobs must carry references to object, version, and execution authority; workers must enforce the chosen permission model when state changes while queued | Cancel, edit object, and revoke permissions prior to run |
| TC-07 | Upload inspection verdicts apply only to exact tenant, object, content version, and policy; workers do not switch to new data via mutable names | Swap reference or content between inspection and processing |
| TC-08 | File open or create mechanisms must meet access scope and uniqueness requirements via platform guarantees; checking names before operating on names is insufficient | Swap target, alter path components, and race file creation |
| TC-09 | Timeouts or lease expirations do not prove external effects did not occur; reserved resources are released only per defined evidence and workflows | Worker loses connection while external party executes |
| TC-10 | Retries must be bounded, re-reading and re-evaluating conditions where needed; retrying the same operation creates no extra effects per idempotency contract | Conflicts, dropped responses, and duplicate job processing |
| TC-11 | Caches must have measurable validity and revocation semantics; loss of authoritative data must not fail open beyond chosen assurance | Stale cache, cache repopulation after invalidation, and disconnect |
| TC-12 | Audit must link check decisions to versions and committed effects while protecting sensitive data and access permissions | Trace one operation across components and verify audit permissions |

TC-05 is a template for an immediate-revocation model. If a product accepts a staleness window like the 5-second example, replace that requirement with an explicitly time-bounded commitment and test against that model. Never keep two semantically contradictory requirements simultaneously and leave developers to pick.

Requirements for deadlines, retry counts, reconciliation windows, and job continuation must have concrete values in the implementation specification. Values depend on risk and architecture, so never generalize an example value from a lesson into a universal standard.

## 12. Testing with Controlled Interleavings

### 12.1. Do Not Rely Only on Random Load Testing

Load testing can uncover races but does not guarantee a critical interleaving occurred. Use synchronization points, thread barriers, or test harnesses to actively pause operations after reading and before commit points.

Do not rely solely on a fixed `sleep`. Varying environment speeds can let operations run sequentially so tests pass without exercising the gap.

Evidence must cover operation outcomes, durable state, and business effects. For benefits or external calls, count actual effects rather than counting final status rows alone.

### 12.2. Two Operations Consuming One Voucher

```gherkin
Given a voucher belonging to tenant A and user U
And the voucher is in state AVAILABLE, version = 7
And no infrastructure faults occur in the test
When two distinct operations both read this state
And both proceed to compete for committing redemption
Then at most one transaction commits voucher redemption
And only one business benefit is granted
And the other operation receives an outcome per conflict contract
And audit links each operation to its respective outcome
```

Use two distinct operation IDs so the test does not merely test idempotency. Add a case resending the winning operation itself to prove prior outcomes grant no additional benefits.

### 12.3. Permission Revocation Between Check and Execution

For an immediate-revocation model, have operation A read valid permissions, then request B to revoke permissions. Observe actual commit order:

- If B commits before A's effective point, A must produce no effects using old permissions.
- If the protection mechanism serializes A to commit first and B completes afterward, A's outcome must match that ordering.

Test harnesses must observe B blocking due to serialization and properly release synchronization points. Do not build a test waiting forever for B to finish while the test itself holds A inside the lock B requires.

For bounded staleness window models, test before, at, and after the validity boundary under published timing rules. Measure outcomes at authoritative sources, not solely when an admin UI displays a message.

### 12.4. Modifying Content or Object Generation

Create an approved request at version 12, pause before execution, and edit a sensitive field to create version 13. The old operation must be rejected or routed to re-approval per contract, never auto-accepting the new version.

Add two variants:

1. State transitions from A to B and back to A while version incremented. Decisions bound to the old version must be detected as stale.
2. An object is deleted and a new generation is created under the same reusable name or code. References bound to the old generation must not automatically transfer to the new generation.

### 12.5. Modifying Data After Upload Inspection

```gherkin
Given content version V1 has a valid inspection verdict
And the worker has not started processing
When a reference name is changed to point to V2
And V2 has no corresponding inspection verdict
Then the worker may process only V1 if all other conditions remain valid
Or rejects and requires inspecting V2 per chosen policy
And the worker does not use V1's verdict to authorize processing V2
```

Specifically test in-place modification capabilities. If design relies on immutability, edits must be blocked or produce a new version with a distinct ID. A verdict valid only if nobody edits content is insufficient when actual write permissions still allow editing.

### 12.6. Undetermined State in External Systems

Have a worker dispatch an identified effect, let the external party execute it, and hold or drop the response. After worker timeout, resend the work or let the lease expire.

Verify the system does not release and re-allocate the same resource merely due to lost response; all retries obey idempotency and target contracts. When reconciliation arrives, internal state must accurately reflect the occurred effect without double-recording.

### 12.7. Multi-Object Conditions and Alternate Write Paths

Create two operations modifying different rows that jointly affect an aggregate invariant, such as campaign budget or remaining seats. Verify protection covers the aggregate rather than proving only that no two operations wrote the same row.

Repeat critical schedules across public APIs, admin tools, workers, and in-scope maintenance tasks. If an update path bypasses versioning or locking protocols, treat it as a requirement violation rather than an automatically permitted technical exception.

## 13. Tracing Requirements to Architecture and Development Lifecycle

| Risk | Related Requirements | Responsible Component | Key Verification |
|---|---|---|---|
| Duplicate benefit issuance | TC-02, TC-03, TC-10 | Business service, data store, and integration | Concurrent updates, ledger, and real effects |
| Post-revocation use contrary to contract | TC-05, TC-06, TC-11 | Permission source, cache, queue, and execution point | Revocation order, permission age, and commit point |
| Executing unapproved content | TC-03, TC-04 | Approval service and worker | Approved content revision vs. executed content |
| Processing object different from inspected one | TC-07, TC-08 | Storage, scanner, and processor | Identity, generation, and byte version |
| Old worker continues after disconnect | TC-09, TC-10 | Coordinator and target resource | Old effects, new execution authority, and reconciliation |
| Unable to explain decisions | TC-01, TC-12 | Requirement owner and audit system | Evidence chain from check to effect |

During analysis, describe valid use cases and variants where conditions change between steps. Finalize invariants and permission validity models with business owners; do not infer them solely from UI screen ordering.

During design, identify decision points, authoritative sources, contended object sets, and transaction boundaries. For external data or files, identify the inspected, retained, and used identifiers and versions.

During implementation and acceptance, link requirement IDs to conditional operations, permission configs, locking protocols, or reservation states. Tests must include interleavings, network faults, worker restarts, and alternative update paths.

During operations, monitor conflicts, stale permissions, jobs with undetermined outcomes, and reconciliation discrepancies. When adding instances, APIs, caches, background tasks, or data-repair tools, re-evaluate assurance scope. One new write path can break the assumption that all parties follow the old protocol.

## 14. Common Specification Pitfalls

| Error-Prone Specification | Remaining Gap | How to Clarify |
|---|---|---|
| "Re-check right before writing" | Changes can still occur between the two steps | Bind condition to commit operation or protect same scope |
| "Wrapped in a transaction so no race" | Isolation level and data set may not protect invariant | Specify contention requiring serialization or detection |
| "Have a lock so it's enough" | Local lock or another write path bypasses it | Define scope, all writers, and failure behavior on lock miss |
| "Main record has a version" | Conditions depend on other objects or time | Protect all conditions capable of falsifying the decision |
| "On conflict, fetch new version and continue" | Old decision or approval transferred to new content | Re-evaluate conditions and require re-approval when needed |
| "Path already checked so safe to reopen" | Name can point to a different object | Bind object and access scope using platform mechanisms |
| "Holding handle preserves bytes" | Contents can still be modified | Specify immutability or snapshot and write permissions |
| "Lease expired means worker is dead" | Old worker can still create effects | Enforce at target resource or retain reconciling state |
| "Token unexpired so permission unrevoked" | Token TTL and revocation policy may differ | Choose and enforce concrete validity semantics |
| "Final state is right so no bug" | Two effects occurred before writing same final state | Count real effects and reconstruct commit schedule |

## 15. Self-Check Exercise

A system checks that a user still holds report-export permission, writes a job containing a file path and approved amount, and returns an accepted response. Later, an administrator revokes the permission, staff edits the amount, and another process replaces contents under the same path. The worker checks only that the job has a valid signature, opens the path, and executes. When an external call times out, the worker releases the reservation and lets a new job run.

Perform the following:

1. Identify each check step, use step, and states that can change between them.
2. Select permission validity semantics and decision point for this job.
3. Write invariants binding executed content to exact approval and data version.
4. Specify mechanisms protecting internal data, files, and external effects at appropriate scope.
5. Point out what payload signatures prove and what they do not prove by themselves.
6. Write one interleaving test for permission revocation, one for content swap, and one for lost external response.
7. Identify evidence required before allowing reuse of reserved resources.

A complete solution must state which conditions are locked, which must be re-evaluated, and where decisions are actually enforced. Anti-TOCTOU requirements are verifiable when check results bind to exact objects, versions, and effective execution times, rather than merely requesting that check steps appear close together in code.
