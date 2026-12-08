# Backward-compatible rule changes while preserving business safety

Lowering an approval threshold from 20 million to 5 million may look like changing a single number. In a running system, that change affects legacy APIs, un-updated instances, queue workers, pending transactions, and even the binary used for rollback. If different components interpret the rule differently, a request blocked by a new instance may still be let through by an old one.

A **backward-compatible rule change** is a way of changing a rule so that components and data requiring support continue coordinating under control during the transition. In Business Logic Security, you must specify both the business behavior and which protection levels must be enforced at each stage. Compatibility does not mean every previously allowed behavior must remain allowed.

This lesson belongs to the **Deployment Operations** chapter, focusing on business invariants, state machines, object-level authorization, transactions, idempotency, and testing deployment schedules that could be abused. The payout example below is a technical fixture, not financial guidance or legal regulation. The algorithms are illustrative designs; never assume a feature flag or deployment tool provides all guarantees automatically.

## 1. Compatibility must be evaluated across multiple layers

| Layer | Question to answer | Common mistake |
|---|---|---|
| API/contract | Can old clients still send/read data with clear semantics? | Adding an enum state crashes old clients |
| Schema/data | How do old and new binaries read/write each other's data? | Old binary treats a missing field as approved |
| Event/protocol | How do new producers and old consumers coordinate? | Consumer drops mandatory approval field and still executes |
| Business rules | Which rule applies to new vs. pending requests? | Picking the rule based on whichever random instance handles the request |
| Security | After cutover, which path can still bypass the new check? | Retrying onto an old node to evade approval |
| Rollback | Does the target binary still understand current data and gates? | Downgrading code reopens the just-closed vulnerability |

Two versions working in isolation do not prove they work together while coexisting. New data can also cause rollback to fail even when the initial deploy succeeded. [AWS: Ensuring rollback safety during deployments](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/) discusses mixed-version reader/writer issues and rolling out read capability before enabling new writes.

In this lesson, **compatibility** is an explicitly documented set of commitments: which versions serve which actions, which data can be read, which rule is enforced, and how far back rollback is valid. It is never merely "the API still returns 200".

## 2. Fixture: lowering the threshold requiring an independent approver

### 2.1. Rules R1 and R2

An application provides payout creation for registered recipients. All amounts in this fixture are in VND in whole dong, with no currency conversion.

| Execution condition | Rule R1 | Rule R2 |
|---|---|---|
| Tenant/object access, functional permissions | Mandatory | Mandatory |
| Amount and recipient taken from server-verified content | Mandatory | Mandatory |
| Approved revision must match executed content | When approval required | When approval required |
| Approver independent from creator | Amount 20,000,000 or above | Amount 5,000,000 or above |
| Valid state, limit reservation, and duplicate-execution protection | Mandatory | Mandatory |

The threshold uses `>=`. For example, 5,000,000 requires approval under R2; 4,999,999 does not require threshold-based approval, though it must still pass all remaining invariants. "Not requiring an independent approver by threshold" never means skipping authorization.

The fixture has a stable operation ID and preexisting states:

```text
PENDING -> EXECUTING -> SUCCEEDED
                    -> FAILED, when certain no successful effect occurred
```

PENDING may be awaiting approval or not yet claimed for execution. EXECUTING includes cases where the provider has not yet returned a definitive result; a timeout must never automatically transition to FAILED and create another payout.

### 2.2. Choosing clear semantics for in-flight transactions

This lesson's design selects the following rules:

- Operations not yet claimed for execution before cutover must pass R2 at the execution gate, even if created under R1.
- Operations validly claimed for execution before cutover continue under their accepted obligation and use the same operation ID for reconciliation; never generate a new payout.
- Operations already SUCCEEDED retain their historical outcome.
- Records lacking sufficient evidence of state/approval must be held for controlled handling; never default to approved.

**Execution claim** here means the committed transaction transitioning PENDING to EXECUTING and writing the provider send intent—not merely a worker reading a message. This is the designed boundary for the fixture, not proof that funds were transferred.

Accordingly, an 8,000,000 payout still PENDING before cutover must await independent approval under R2. A payout of the same amount already claimed before cutover does not spawn a new operation when retried after cutover.

A product may choose different semantics, provided it documents rationale, scope, and verification. If the requirement is that no command without approval may be sent to the provider after cutover, a database gate alone is insufficient: you also need pause/fencing/evaluation mechanisms at the dispatch boundary and handling for in-flight sent commands with unknown outcomes.

### 2.3. Operational invariants

```text
BC-01: No version may skip tenant/object access or alter sensitive content.
BC-02: Unclaimed operations must obey the execution rule active in their scope.
BC-03: Activation and execution claims have a deterministic order, independent of client clocks.
BC-04: Retry/redelivery/rollback must never create a second effect for the same obligation.
BC-05: Unrecognized rules or missing evidence must never turn into permission.
BC-06: Rollback binaries must still read existing data and enforce active protection levels.
```

## 3. Distinguishing code, contract, rule, and data versions

A single `v2` label causes confusion. Separate at least:

| Identifier | Meaning |
|---|---|
| Binary/build version | Code actually running |
| API/event schema version | Communication structure and semantics |
| Rule version/hash | Specific, immutable policy content |
| Activation epoch | Monotonically increasing activation generation within scope |
| Resource/content revision | Version of data inspected or approved |
| Operation ID/idempotency binding | Intent/obligation used to manage retries and effects |

A new binary can still enforce R1 before activation; a prepared binary can understand both R1 and R2. A new rule does not necessarily require a new major API version if workflow shapes and handling remain compatible with the existing contract.

An illustrative immutable rule bundle can be described as:

```json
{
  "ruleId": "payout-execution",
  "ruleVersion": "R2",
  "bundleHash": "sha256:<digest-of-canonical-bundle>",
  "formatVersion": 1,
  "requiredCapability": "independent-review-v2",
  "independentReviewThresholdMinor": 5000000,
  "currency": "VND"
}
```

This is an illustrative structure, not a standard format. Bundles are validated and stored server-side; clients cannot select R1 via headers. The hash only verifies content matches its reference—it does not prove the publisher was authorized to change policy.

Activation configuration binds a scope to a specific bundle and epoch, such as TENANT-A, epoch 42, R2. Each evaluation uses a consistent bundle snapshot; never read the threshold from R2 and then record R1 in audit logs.

## 4. Expanding contracts and schema before enabling the rule

### 4.1. Expand: add read capability without changing execution behavior yet

You can add admission and execution metadata to operations. Minimal PostgreSQL DDL example:

```sql
ALTER TABLE payout_operation
    ADD COLUMN accepted_rule_version text,
    ADD COLUMN accepted_rule_hash text,
    ADD COLUMN execution_rule_version text,
    ADD COLUMN execution_epoch bigint,
    ADD COLUMN review_requirement text;
```

This is a migration sketch, not a production-ready schema to run verbatim. Table/column names, sizes, indexes, constraints, migration transactions, and lock budgets must match the real system. Nullable columns help represent legacy rows lacking evidence, but NULL must never be interpreted as authorized or approved.

PostgreSQL acquires different lock levels for `ALTER TABLE`; many operations require strong locks. Even additive changes therefore require lock-duration planning, monitoring, and timeout handling. See [PostgreSQL: ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html).

A new reader must handle at least:

```text
metadata present and valid      -> handle per known protocol
known-provenance legacy data    -> use explicitly scoped legacy adapter
missing/unknown metadata        -> hold for classification or reconciliation; never auto-permit
unsupported version             -> do not claim effect; route to controlled handling
```

Adding columns can still break code using `INSERT ... VALUES` without column lists, order-dependent mappers, or overly strict serializers. Check both reads and writes across all binaries within the support window.

### 4.2. Do not add enum states in ways old clients cannot understand

In the fixture, old APIs already understand PENDING as incomplete and possibly awaiting processing. Thus an operation lacking approval under R2 can still return PENDING; an adapter for newer clients can provide `reviewRequired` details if that client contract supports it.

This is only compatible if PENDING truly had those semantics. If old clients treat PENDING as "guaranteed automatic completion with no user step", you must update clients or version the contract—you cannot mask a business change behind a state name.

Do not assume every client ignores unknown JSON fields. Test real clients or versioned adapters. For execution consumers, ignoring a mandatory security field and continuing anyway is especially dangerous; versions that do not understand it must be blocked from execution.

### 4.3. Backfills must never fabricate evidence

Do not fill `accepted_rule_version=R2` or `review_requirement=SATISFIED` across all rows just to eliminate NULLs. A version label is not approval evidence.

Classify records using trusted sources: operation history, recorded authoritative timestamps/epochs, revisions, approvers, and provider outcomes. For legacy rows lacking sufficient facts, hold them in a review-needed state with a dedicated resolution process.

Run backfills in checkpointed, rerunnable batches that never overwrite rows updated by business transactions. For example, enforce a version or "metadata still absent" condition on write; re-read on conflict. Never let a backfill job resurrect revoked approvals or modify SUCCEEDED operations.

### 4.4. Contract: tighten only after the compatibility window closes

Only tighten constraints or remove legacy fields/adapters once old writers/readers are gone and active data has valid semantics. Account for long-sleeping workers, cron jobs, delayed events, DLQ replays, and backups/restores that might re-enter service.

If retaining a legacy adapter longer, keep it restricted from new actions lacking sufficient evidence. "Able to read old data" does not mean "allowed to execute old data under outdated rules".

## 5. Separating binary rollout from rule activation

### 5.1. Three binary generations in the example

| Binary | Capability | Role after R2 is active |
|---|---|---|
| Old B0 | Understands only R1; lacks new execution epoch/gate | Must not claim new payouts |
| Prepared B1 | Understands old/new schema, R1/R2, epochs, and holding pending requests | Actively serves and acts as verified safe rollback target |
| Final B2 | Adds new UX/features while keeping mandatory protocol and gate | Primary service once rollout completes |

B1 must genuinely contain R2 enforcement logic and handle R2 data—not merely ignore unfamiliar fields. If B1 lacks that capability, it is not a valid rollback target.

General sequence:

```text
R1 active
    -> expand schema/protocol
    -> deploy B1, still enforcing R1
    -> verify all executors and rollback targets have required capabilities
    -> remove B0 from all paths able to claim execution
    -> shadow/canary within allowed scope
    -> activate R2 at authoritative control plane
    -> deploy/finalize B2 if needed
    -> contract legacy support only after support window ends
```

This model applies prepare-before-activate to security policy. Specific to this fixture, beyond reading/writing data, the prepared build must also enforce the new execution gate.

### 5.2. "100% of APIs deployed" is not enough

Inventory consumers, scheduled workers, retry processors, admin tools, support scripts, and low-traffic regions. A B0 instance no longer receiving HTTP traffic may still pull queue messages and call the provider.

Instance capability reporting helps operations, but is not itself a security barrier. You need mechanisms preventing under-capable executors from creating effects: revoke claim/dispatch credentials, separate queues/routes, or force calls through a gate-capable execution service/gateway. The concrete mechanism depends on architecture.

If B0 still holds credentials to call the provider directly without checking epochs, merely raising a `minimumEpoch` number in the database will not stop it. Address that path before activation. After activation, autoscaling or automated rollbacks must also be prevented from restarting B0 with execution privileges.

### 5.3. Feature flags are a distribution mechanism, not a client-controlled authority source

Flags can select bundles for a server-side cohort or enable observation modes. Scope/canary assignment must come from verified facts and remain sticky; never let callers swap headers, self-asserted tenants, or request IDs to find a looser branch.

[OpenFeature: Evaluation Context](https://openfeature.dev/specification/sections/evaluation-context/) describes targeting contexts and context levels with override precedence. In authorization design, control the sources and write permissions of those fields; library-ingested context is not automatically authenticated context.

Never use fallbacks like "if flag service fails, fall back to R1". Once R2 is a mandatory protection level for the scope, fallbacks may only proceed when a valid bundle and activation are proven per designed semantics; otherwise, hold/block affected new executions.

Caching an immutable bundle with a verified hash differs from caching activation state. An old bundle on disk does not prove R1 is still active. Eventual consistency of flag delivery does not automatically satisfy uniform cutover requirements.

## 6. Placing the execution gate at a boundary consistent with activation

### 6.1. A race that local flags do not solve

```text
Worker W reads active=R1 from cache
Control plane activates R2
Worker W lets an 8M payout pass without an approver
Worker W commits execution claim
```

Even with a few seconds of cache lag, BC-02 is violated if the claim occurs after cutover under the fixture's semantics. Comparing request timestamps against deploy times also fails to produce consistent ordering when clocks differ across nodes or requests wait on locks.

One illustrative approach stores authoritative per-tenant activation in the database and synchronizes execution claims with activation updates on the same row. Workers hold an appropriate read lock on the policy row through the claim transaction; activation requires a conflicting update lock on that row. R1 claims already holding the lock finish before activation commits, or workers read R2 after activation.

In PostgreSQL, `SELECT ... FOR SHARE` and row updates provide the locking relationship needed for this pattern; use proper transactions/isolation and handle contention errors. See [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html). This is a pattern, not a guarantee automatically obtained simply by enabling `@Transactional`.

### 6.2. Pseudocode for an R2-capable worker

```text
claimExecution(tenantId, operationId, serviceIdentity):
    require trusted service identity and permitted execution scope

    in database transaction:
        activation = lockAuthoritativeTenantPolicy(tenantId)
        bundle = resolveExactImmutableBundle(activation.version, activation.hash)
        require executor supports bundle.requiredCapability

        operation = lockOperation(tenantId, operationId)
        require object access for the requested action

        if operation is already EXECUTING or terminal:
            return authorized existing operation/attempt result

        require operation is PENDING
        facts = loadProtectedBusinessAndApprovalFacts(operation)
        decision = evaluateExecution(bundle, facts)

        if decision requires independent review:
            persist PENDING with internal review requirement and activation epoch
            append audit of HOLD
            return HOLD, without a provider command

        require decision permits execution
        require content, funds, approval and concurrency guards still hold

        create unique execution obligation/attempt identity
        move operation to EXECUTING
        store execution_rule_version, execution_epoch and decision evidence
        append ProviderPayoutRequested outbox using server snapshot
        commit all local changes together

    dispatch only committed provider intent using the same operation identity
```

These helpers represent design contracts, not library APIs. The HOLD branch commits controlled pending metadata; it does not commit an execution claim or provider command. If the bundle is invalid or facts are missing, the worker must never turn errors into PERMIT.

Read/replay authorization must still be checked even when the operation is already EXECUTING or terminal. A service identity with technical queue permissions must never alter amount, recipient, or revision. If policy requires re-checking the original requester's permissions prior to execution, facts and revocation mechanisms must support that requirement.

Approvals, ACLs, limits, or balances in other rows are not protected solely by locking the policy row. Apply matching locks, versions, or conditional updates for those invariants and a shared protocol across all writers. Maintain consistent lock ordering to reduce deadlocks; when retrying on conflict, re-read and re-evaluate all required facts.

### 6.3. Claim boundary differs from provider dispatch boundary

In this fixture, claims committed under R1 before activation are treated as active obligations and may be dispatched afterward. This choice must be documented because outbox items can be delayed; it does not satisfy the stricter requirement "after time T, no unapproved command may be sent".

If stricter guarantees are needed, coordinate pausing dispatch, inventory unsent outbox items, and enforce a gate at the dispatcher/provider gateway per the new protocol. Already-sent or timed-out commands require reconciliation per operation, never assuming no effect occurred. Database rollback cannot revoke a command the provider already executed.

In multi-region or independent multi-database architectures, locking one row in one database does not create global cutover. Define clear scoping or use a control plane/gate consistent across the committed global scope. When the decision source is unreachable, sensitive actions should be held/blocked per designed policy.

## 7. Keeping idempotency and obligations stable across versions

### 7.1. Rule versions do not create new intents

A request accepted before cutover must remain recognizable after cutover. Scopes such as `(tenant, actor, action, key)` need stable semantics. Never rename the action from `PAYOUT_CREATE` to `PAYOUT_CREATE_V2` and let the same key spawn a second operation.

Fingerprints represent intent: object/quote, revision, amount, currency, and recipient per contract. The server-chosen rule used to evaluate is decision metadata; never inject the current rule into the fingerprint such that retrying identical content becomes a different request after deployment.

If command semantics or canonicalization genuinely change, persist a fingerprint/contract version and support reading old bindings. Two representations may map to the same intent only when proven business-equivalent; never omit amount or recipient from fingerprints for easy compatibility.

### 7.2. Retries must return the old operation, never bypass the new gate

For example, an 8M payout was created under R1 but not yet claimed. After R2 activates, the client retries with the same key/intent:

```text
current access check
    -> look up old binding
    -> confirm same intent
    -> return same operation ID and current PENDING/awaiting-review status
```

Creation replay does not trigger execution. When a worker claims that operation, the R2 gate still requires approval. Never treat "accepted under R1" as grounds to skip current execution rules for PENDING items.

If the operation was already EXECUTING before cutover, retries follow the same operation/attempt identity to reconcile or complete the active protocol. Never create another payout command merely because code or rules changed. For callbacks, authenticate the source, match amount/currency/account, and handle state transitions idempotently.

Idempotency keys do not replace obligation-level constraints. Two different keys for the same payable obligation still need a business obligation ID and appropriate constraints. Uniqueness, reservations, and outbox mechanisms must also continue holding while B1 and B2 write concurrently.

### 7.3. Old messages are not old execution licenses

An R1 message may only signal "this operation needs processing". Consumers load the authoritative operation and use current activation to claim if still PENDING; never trust `approved=true` inside an old message.

If a message represents a committed execution claim, the consumer must verify reference/evidence and continue that exact obligation per section 2.2 semantics. Never conflate both message types under one default-allow adapter.

Messages with unknown schema/capability are held for handling—never acked away losing the obligation or silently reinterpreted as new commands. DLQ replays weeks later must still pass through current gates appropriate to the message type.

## 8. Shadow and canary to measure changes without side effects

Shadowing can evaluate R1 and R2 on the same facts to classify outcomes:

| Outcome | What to investigate |
|---|---|
| Both allow | No observable difference for this case |
| R1 allows, R2 holds/blocks | Expected for 5M to under-20M payouts lacking approval, or regression |
| R1 blocks, R2 allows | Inspect whether this is an unintended permission expansion |
| One side errors/lacks facts | Do not count as "allows"; inspect facts, bundles, and capabilities |

Shadow evaluators must never write reservations, transition states, consume approvals, or call providers. Use the exact same facts/time snapshot for comparison so data differences are not misattributed to rule differences.

Canaries select stable server-managed scopes, such as approved tenants/obligation groups. The system must know each scope's authoritative rule; never re-select randomly per request so callers can retry into R1.

If R2 is a mandatory fix to close an immediate vulnerability, do not keep remaining traffic on R1 merely to ramp gradually. When enforcement capability is incomplete, hold/block the affected action and deploy the gate first; availability plans must reflect that trade-off.

Shadow observations catch bugs, not bypasses. You still must inventory executors, test mixed-version setups, and enforce gates where effects are created.

## 9. Runbook for transitioning from R1 to R2

### 9.1. Stage transition criteria

Runbooks must bind to specific actions and scopes. The table below illustrates one tenant using a database execution gate as in section 6; multi-scope systems may transition scope by scope when independent criteria are genuinely satisfied.

| Stage | Key work | Evidence required before advancing |
|---|---|---|
| Contract prep | Lock thresholds, PENDING/EXECUTING handling, permissions, revisions, and effective cutover semantics | List of invariants BC-01 through BC-06 and how each is observed |
| Expand | Add data structures and read capability for new metadata | Supported readers/writers work correctly; missing data is not treated as permit |
| Deploy B1 | Roll out binaries understanding R1/R2, gate, and new data to needed executors while keeping R1 active | Executor inventory by call path; B1 verified as a safe rollback target |
| Block B0 paths | Revoke execution rights of unsupported binaries; address sleeping workers and auto-start configs | B0 has no uncontrolled claim or provider path; do not rely solely on version self-reports |
| Prepare data and traffic | Classify legacy rows; run shadow and canary where security scope permits | Discrepancies explained; unknown rows quarantined with owners; zero shadow side effects |
| Activate R2 | Persist new bundle/hash and epoch via authoritative control plane coordinated with execution claims | Committed activation record and evidence executors enforce the consistent boundary |
| Monitor and finalize B2 | Observe decisions, obligations, backlogs, and provider; widen scope as eligible | Zero new bypasses; old commands recognized; B2-to-B1 rollback remains viable |
| Contract | Remove adapters or tighten constraints once support need ends | No readers/writers or replay paths need old semantics, or bounded adapter remains |

Never substitute a fixed sleep duration for confirming B0 is blocked. A worker not emitting heartbeats can still wake up with old credentials. Until execution barriers are proven for a scope, keep the affected action under controlled hold rather than flipping the rule and hoping rollout succeeded.

Activation itself requires action/scope authorization, source config version checks, and auditing. Two operators submitting concurrent changes must not silently overwrite each other. Retried activation requests after a lost response must resolve the same outcome or return an explicit conflict—never apply untracked repeated mutations.

### 9.2. Reading timelines by commit, not request arrival time

Suppose a tenant runs R1 at epoch 41. X and Y are both 8,000,000 VND payouts lacking an independent approver. X and Y have distinct operation IDs and meet all other fixture conditions.

| Observed order | Event | Business meaning |
|---|---|---|
| 1 | Worker X acquires R1 policy lock and starts claim transaction | X is not considered claimed until the transaction commits |
| 2 | Control plane requests R2 activation, but must wait on conflicting lock | Arrival of activation request does not mean R2 is active yet |
| 3 | X commits EXECUTING with execution identity and outbox under epoch 41 | X becomes a valid pre-cutover claimed obligation per chosen semantics |
| 4 | Activation commits R2, epoch 42 | This is the authoritative cutover boundary for the scope in this pattern |
| 5 | Y acquires policy lock afterward, even if Y's request arrived earlier | Y is evaluated under R2, stays PENDING for missing approval, and creates no provider intent |
| 6 | Client retries Y or worker redelivers notification for X | Y keeps its operation ID and awaits approval; X continues its existing execution without spawning another payout |

If X's transaction rolls back instead of committing at step 3, X has no accepted execution obligation. When retried after step 4, X must read R2 and await approval like Y. Never use "started running" logs or message timestamps in place of commit ordering.

If lock ordering reverses and activation commits before worker X reads policy, both X and Y must go through R2. Both schedules must be verified independently; the system must allow no interleaved schedule permitting an R1 claim after cutover outside defined exceptions.

## 10. Binary rollback and activation changes are two separate decisions

### 10.1. Reverting B2 to B1 must still enforce R2

When B2 hits a deployment or performance issue, B1 is a rollback target only if it still reads current data and enforces R2. Activation epoch 42 does not automatically revert to 41 when an image changes. The rollback build must preserve object permissions, approval evidence, execution identities, and in-flight operation semantics.

| Situation | Appropriate response | What to avoid |
|---|---|---|
| B2 faulty; B1 fully supports R2 and current data | Roll back binary to B1 while keeping activation and execution barriers | Restoring an R1 flag snapshot alongside the old image |
| B1 lacks support for newly written fields, states, or rules | Keep affected scope controlled; roll forward or prepare compatible adapter/binary | Letting B1 ignore security metadata and proceed |
| R2 bundle has a bug, but new approval requirement stays mandatory | Deploy corrected bundle or hold affected new executions while fixing | Falling back wholesale to R1 just to reduce held requests |
| Provider accepted command; local outcome unknown | Preserve old operation/execution and reconcile | Resetting to PENDING, deleting deduplication, and sending a new payout |
| Data written under R2 unreadable by B0 | Remove B0 from rollback list | Running destructive down migrations just so old binaries start |

If business policy genuinely permits changing back, that is a new activation with its own justification and authorization. The epoch still increments, e.g., 42 to 43, even if the selected bundle previously existed. Never decrement epochs to pretend cutover never happened; old executors and audits must distinguish the two activations.

Choosing R1 again must also meet current mandatory protection levels. That an R1 bundle remains readable or was previously allowed does not prove it is currently safe. A bugfix bundle preserving security requirements may be safer than restoring old behavior wholesale.

### 10.2. Preserving historical truth during recovery

SUCCEEDED operations do not become unexecuted simply because current rules would reject them. Operations claimed under old rules proceed per persisted commitments and evidence. Records lacking evidence are classified, never backfilled with synthetic approval labels for past actions.

If payouts were sent in violation of invariants, repair/compensation is its own business process with scope, permissions, anti-duplication IDs, and audits. Binary rollback does not revoke provider effects. Distinguish restoring a safe execution path from resolving all prior consequences.

When restoring from backup, account for activations, idempotency bindings, outbox items, and provider outcomes after the backup timestamp. An older snapshot can forget sent payouts or restore R1 while current credentials still allow execution. Block new effects and reconcile discrepancies before treating a restored instance as a safe executor.

## 11. Testing mixed-version schedules and abuse paths

The scenarios below guide building evidence for systems applying this lesson. They do not imply tests, QA, or drills were run against any specific system.

### 11.1. Required scenario matrix

| Scenario | What to observe to prove safety |
|---|---|
| Amounts 4,999,999, 5,000,000, 19,999,999, and 20,000,000 under each rule | Exact `>=` boundaries; expected approval requirements; remaining permissions and invariants intact |
| Same PENDING operation passes through B1 then B2 after R2 activation | Both enforce authoritative R2; switching instances does not let an unapproved 8M payout get claimed |
| Old client sends/reads data through supported adapter | No crashes or misread PENDING commitments; adding privileged fields cannot alter rule, tenant, or approval |
| Activation contends for lock with execution claim | Only valid outcomes matching the two commit orders in section 9.2; rolled-back claim creates no false exception |
| Amount, recipient, or content revision altered after approval | Old approval is not reused to claim new content; checks run on protected facts |
| Two different operations contend for the same balance or quota | Even across different binaries, total reservations/effects stay within limits; locking policy is not mistaken for locking balance |
| Retry with same key from pre-cutover, or fingerprint contract change | Same intent resolves old operation; altered payload detected; no new payout from changed rule namespace |
| Different key resubmitting the same business obligation | Business obligation constraint blocks duplicate effect independently of idempotency cache |
| Late R1 message or DLQ replay | Signals for PENDING obey active rules; committed-claim messages continue exact proven execution |
| Missing legacy metadata, unknown bundle version, or bad hash | Never defaults to permit; data and reason preserved for handling, no obligation lost via careless ack/delete |
| Lost response after commit or worker crash after provider success | Same operation/execution recovered; uncertain obligations not released and no new send key generated |
| Rollback B2 to B1 while R2 active | B1 enforces R2 gate and reads written data; rollback leaves activation and dedup results intact |
| B0 wakes up, autoscales back, or uses legacy admin path | Real barriers prevent out-of-protocol claim/dispatch even when B0 ignores epochs |
| Caller tampers with canary context, tenant, or rule headers | Trusted scope still governs; cannot retry or spoof context into R1 |
| Flag/control plane outage, stale activation cache, or backup restore | Dependency failure never opens weaker execution rules; legacy obligation reconciliation behaves per spec |

The version matrix must test pairs that can actually coexist: B1/B2 reading and writing each other's data, consumers reading messages emitted by supported producers, B1 reading data written by B2. For B0 post-cutover, what must be proven is lack of execution privilege—not B0 understanding R2.

### 11.2. Measuring persistent state and effects, not just responses

A rejected-claim test must verify zero EXECUTING transitions, zero unauthorized reservations, and zero new provider intents. A retry test must count operations, executions, and real effects by exact IDs. Rejected-attempt audits may still exist by design; they differ from committed execution history.

For activation/claim races, use separate transactions and connections against the target database, coordinated via barriers or controlled test hooks. Starting two threads near each other and sleeping does not prove the target contention schedule ran. When deadlock/serialization failures occur, retry per application contract and verify final outcomes.

For external failures, simulate boundaries separately: before commit, after commit before send, after provider execution before response, and after response before persisting outcome. Each point must recover the exact same operation; request send count may exceed one, but never infer from that alone that external effect occurred only once—that guarantee also depends on provider IDs and contracts.

## 12. Observability to explain every decision during transition

### 12.1. Decision and activation evidence

A decision record should correlate at least the following facts, with appropriate read permissions and retention policy:

```text
scope / tenant / action
operationId / businessObligationId / executionId
binaryVersion / instanceId / region
apiOrEventContractVersion / fingerprintVersion
acceptedRuleVersion / executionRuleVersion / bundleHash
activationEpoch / activationChangeId
resourceRevision / approvedContentRevision / approvalReference
decision = PERMIT | HOLD | DENY | ERROR
reasonCode / evaluatedFactsReference
claimCommitReference / outboxEventId / providerReference
```

Field names are illustrative. References must suffice to retrieve authoritative evidence without necessarily copying full PII, recipient accounts, or requests into logs. A `PERMIT` log before commit does not prove execution committed; history must separate evaluation decision, obligation commit, and provider outcome.

Activation change records must specify scope, prior/new epoch, selected bundle/hash, authorized identity, reason, and commit outcome. Use a shared change reference to link deployments, audits, and worker decisions. Never read current dashboard values to infer which rule a historical operation used.

### 12.2. Operational signals tied to invariants

| Signal | Question to answer | Response |
|---|---|---|
| New claim using invalid rule/epoch per authoritative ordering | Did a path bypass the gate after cutover? | Hold affected scope, locate executor, and reconcile created claims |
| HOLD counts and PENDING operation age by reason | Are requests awaiting approval as expected, or stuck due to broken adapter/policy? | Group by reason; resolve backlog without skipping approvals |
| Claims from disallowed binary | Did B0 or an old admin path reappear? | Revoke real execution privileges and inspect restart configurations |
| Fingerprint, execution, or duplicate-obligation conflicts | Did version changes break retry correlation? | Halt duplicate source, preserve bindings, and reconcile provider effects |
| Outbox backlog and executions with unknown outcomes | Are committed obligations stuck or lost after deploy? | Resume exact execution per protocol and reconcile outcomes |
| Discrepancies across reservations, limits, and provider data | Did the rule change break resource invariants? | Isolate affected objects and repair via audited process |

Metrics should use bounded labels such as action, rule, scope group, and reason; detailed operation IDs belong in access-controlled traces/audits to avoid unbounded time-series cardinality. Alert thresholds and observation windows depend on your system's processing cadence, queue latency, and provider contracts.

A low HTTP error rate does not rule out faulty payouts succeeding. Conversely, rising HOLD counts may be expected when R2 begins requiring approvals. Compare affected groups per business change while separately watching for new security violations.

## 13. Handover record and transition exit criteria

A transition record should be concise enough for deployment use yet concrete enough for on-call operators to identify safe states:

```text
Transition action and scope:
Mandatory invariants and accepted behavior changes:
Before/after bundle/version/hash; activation epoch/change ID:
Semantics for PENDING, EXECUTING, terminal, and legacy data:
Supported binaries/APIs/events/schemas per phase:
Mechanism blocking under-capable executors:
Execution gate and authoritative cutover boundary:
Idempotency/fingerprint/obligation bindings to preserve:
Binary rollback target; activation config to retain:
Stop criteria, monitored signals, and backlog owners:
Evidence for contention schedules, replays, and integration faults:
Criteria to remove adapters or tighten constraints:
Unresolved exceptions and currently held scopes:
```

Before tightening legacy support, verify these conditions across the exact scope:

- [ ] Every path able to claim/dispatch obeys the gate; B0 cannot reappear with old execution privileges.
- [ ] B1/B2 and supported contracts understand real data; missing or unknown metadata has explicit handling.
- [ ] PENDING, committed execution, and terminal outcomes are distinguished; message age never grants check exemptions.
- [ ] Bindings for identical intents and obligations are preserved across retries, rollouts, rollbacks, and data restores.
- [ ] Evidence exists for activation/claim races, limit contention, post-approval content edits, and lost responses.
- [ ] Rollback target remains usable under current activation; never paired with destructive down migrations.
- [ ] Backlogs, delayed events, cron jobs, DLQs, and restore paths are accounted for before dropping adapters.
- [ ] HOLD decisions/exceptions have owners and resolution paths; completion criteria go beyond updated instance counts.

These checkboxes are an application template, not an evaluation result for any system. Mark an item complete only with scope- and version-accurate evidence; invariant preservation must continue being verified whenever adding states, changing providers, updating retry protocols, or reopening old execution paths.
