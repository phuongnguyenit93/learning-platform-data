# State Machine Pattern

## 1. Why Does a Workflow Need an Explicit State Model?

The state machine pattern models a workflow using finite states and allowed transitions triggered by specific commands or events. Within the **Implementation Patterns** chapter of business logic security, this pattern helps the server answer: **what step is the object currently in, who may execute the next step, and what conditions must still hold when updating?**

For instance, a refund API exposes three endpoints to create, approve, and execute a refund. If the execution endpoint only checks that the caller is logged in, an abuser can invoke that endpoint directly without approval. Hiding UI buttons or checking step order in JavaScript cannot protect direct API calls.

A `status` column alone is also not enough. If the server accepts `{"status":"APPROVED"}` and writes the client's value directly, the application is storing status labels rather than enforcing a workflow. [OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) requires server-side state-transition control, preventing step skipping and checking authorization bound to transaction execution.

A transition can be described as:

```text
transition(currentState, command, trustedContext)
    -> nextState or an explicit denial result

Accepted only when:
    edge (currentState, command) exists
    AND actor holds permission on the exact object
    AND business guards are satisfied
    AND update concurrency conditions still hold at write time
```

This pattern protects workflow order and preconditions. To protect funds, limits, and retries, it must be combined with object-level authorization, transactions, data constraints, idempotency, and protocols for external side effects.

**Example scope:** Java 17 and illustrative SQL targeting PostgreSQL 18. States, table names, and refund policies in this lesson are example designs, not mandatory rules for every system. The snippets do not form a complete application; sections marked pseudocode rely on application-defined contracts.

## 2. Components of a State Machine

| Component | Meaning | Example in the Refund Workflow |
|---|---|---|
| State | Business condition currently recognized by the server | `SUBMITTED`: request submitted and awaiting decision |
| Command | Intent requesting a change, which may still be rejected | `APPROVE`: request for approval |
| Event | A confirmed occurrence or notification needing verification | Provider reports refund succeeded |
| Transition | Valid edge between source and target state | `SUBMITTED + APPROVE -> APPROVED` |
| Guard | Condition that must hold to traverse the edge | Approver differs from creator; sufficient refund budget |
| Action | Work attached to the transition | Reserve amount and record history |
| Context | Data used for evaluation, with clear sources and trust | Identity, tenant, version, original payment |

Guards should focus on evaluating conditions, avoiding payment-gateway calls or hard-to-retry side effects. Actions may mutate data within the transaction or record follow-up processing intent. When adopting library terminology, check the specific library's semantics; a callback action does not automatically share database atomicity.

An `APPROVE` command does not equate to an “approved” event. Emit success events only from a committed change or from an outbox committed alongside that change. Receiving a request or having a guard return `true` does not prove the transaction succeeded.

## 3. Designing a Sample Refund Workflow

### 3.1. Meaning of Each State

| State | Meaning in This Model |
|---|---|
| `DRAFT` | Draft, not yet submitted for approval |
| `SUBMITTED` | Key content finalized for reviewer inspection |
| `APPROVED` | Approved and refund budget reserved |
| `PROCESSING` | Intent to execute at provider saved; final outcome may not yet exist |
| `RECONCILING` | External outcome uncertain; reconciliation required |
| `SUCCEEDED` | Appropriate evidence confirms refund succeeded |
| `FAILED` | Evidence confirms this refund failed with no possibility of late success per provider protocol |
| `REJECTED` | Authorized reviewer rejected approval |
| `CANCELLED` | Request was cancelled at a step still permitting cancellation |

Here `PROCESSING` can begin before the actual network call: the transaction commits an execution intent, and a worker dispatches it. This definition keeps the model sound even if the process crashes right after commit.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: SUBMIT
    DRAFT --> CANCELLED: CANCEL
    SUBMITTED --> APPROVED: APPROVE
    SUBMITTED --> REJECTED: REJECT
    SUBMITTED --> CANCELLED: CANCEL
    APPROVED --> PROCESSING: START_PROCESSING
    PROCESSING --> SUCCEEDED: CONFIRM_SUCCESS
    PROCESSING --> FAILED: CONFIRM_FAILURE
    PROCESSING --> RECONCILING: MARK_UNCERTAIN
    RECONCILING --> SUCCEEDED: CONFIRM_SUCCESS
    RECONCILING --> FAILED: CONFIRM_FAILURE
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

Arrows pointing to `[*]` indicate the end of the business lifecycle in the diagram, not an endpoint to delete data. Terminal states remain persisted for history inspection, retry responses, and anomaly detection.

### 3.2. Transition Table With Actors and Conditions

| Source | Command | Target | Primary Actor and Guards |
|---|---|---|---|
| `DRAFT` | `SUBMIT` | `SUBMITTED` | Actor permitted to edit/submit the exact request; valid amount, currency, and original payment |
| `DRAFT` or `SUBMITTED` | `CANCEL` | `CANCELLED` | Actor permitted to cancel on the object; not yet moved to approval |
| `SUBMITTED` | `APPROVE` | `APPROVED` | Approver with permission, same tenant, distinct from creator; sufficient budget to reserve |
| `SUBMITTED` | `REJECT` | `REJECTED` | Authorized decision-maker for the request; controlled rejection reason |
| `APPROVED` | `START_PROCESSING` | `PROCESSING` | Authorized worker with valid approval and matching reservation |
| `PROCESSING` | `MARK_UNCERTAIN` | `RECONCILING` | Worker detects outcome cannot yet be concluded; does not release budget |
| `PROCESSING` or `RECONCILING` | `CONFIRM_SUCCESS` | `SUCCEEDED` | Verified notification or reconciliation; matches payment, amount, and provider account |
| `PROCESSING` or `RECONCILING` | `CONFIRM_FAILURE` | `FAILED` | Final failure evidence per protocol; atomically handles reservation release |

Missing edges are denied by default. In this model, you cannot transition `DRAFT -> PROCESSING`, `REJECTED -> APPROVED`, or `SUCCEEDED -> CANCELLED` by renaming commands. If business needs reopening or correction, design dedicated commands, permissions, evidence, and accounting impacts.

`CONFIRM_*` commands are not open to end users merely because they know a request ID. Authenticating a callback is the first step; the server must also match the callback against the right payment, amount, and current state.

## 4. Write Invariants Before Writing Handlers

For the model above, a minimal set of invariants includes:

1. Every operation accesses only resources belonging to the authenticated tenant and allowed by policy.
2. Creators cannot self-approve; administrative roles must also obey this policy unless an explicitly designed exception workflow exists.
3. Refund amount is positive, uses the right currency, and matches the server-managed original payment.
4. Content approved by the reviewer cannot be silently altered after submission.
5. For every original payment: `refundedMinor + reservedMinor <= paidMinor`.
6. Each approval reserves budget exactly once; on success, moves reserved to refunded; on confirmed failure, releases exactly once.
7. State changes occur only via defined edges using the current version.
8. Retries, duplicate callbacks, and worker re-runs create no additional financial impact for the same refund.

Amounts in this lesson use the smallest currency unit, such as dong for VND; do not assume all currencies use two decimal places. Even with integer types, validate value ranges and overflow. When using decimals, specify scale and business rounding rules.

A valid state graph can still have flawed guards. For example, checking only `state == SUBMITTED` does not stop a cross-tenant user from approving. Conversely, someone holding approval authority still must not bypass the state machine. Permissions, state, and data invariants must all hold simultaneously.

### 4.1. Binding Approvals to Approved Content

If amounts or beneficiaries may be edited after approval, the `APPROVED` state no longer accurately represents what was approved. A simple design locks key fields upon entering `SUBMITTED`; to edit, create a revision and route back through the approval workflow along an explicitly defined edge.

You can store `contentRevision` or a canonical fingerprint of critical content and bind the approval to that version. Before execution, confirm the current version still matches the approved version. Fingerprints do not replace authorization or storage integrity; if clients supply both content and hash unchecked by the server, the control is still bypassed.

Never place current time into a guard that is checked only in the UI. If approvals expire, check expiration on the server at execution time; also define how expired commands and reservations are handled. [OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html) emphasizes server-side state, validating security-relevant values, and atomic check-then-update operations.

## 5. Designing APIs Around Business Commands

Instead of an endpoint accepting arbitrary state values:

```http
PATCH /refunds/{refundId}
Content-Type: application/json

{"state":"APPROVED","approvedBy":"another-user","amountMinor":100}
```

use a narrowly scoped command contract, for example:

```http
POST /refunds/{refundId}/approve
Idempotency-Key: a-random-command-key
Content-Type: application/json

{"expectedVersion":7}
```

This URL path is an API design choice, not the sole requirement of the pattern. The server derives actor and tenant from the verified authentication context; looks up the amount from business data; and computes the target state from the command and source state. Never accept `approvedBy`, permissions, refund amount, or arbitrary target states directly onto the entity.

`expectedVersion` detects callers acting on stale copies; it neither proves authorization nor replaces database update conditions. An attacker may know the latest version and still lack approval permission.

Non-HTTP write paths must also be controlled: background jobs, callbacks, admin tools, and message consumers. All must pass through transition boundaries enforcing matching policies. SQL privileges of operational and application accounts should also be restricted so general write access does not become a workflow bypass.

## 6. Implementing the Transition Core in Java

For small graphs, enums and an edge table work cleanly without adding a library. The example below centralizes topology and exposes only a guarded approval operation. This is snapshot evaluation; safe persistence is covered in the next section.

```java
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import static java.util.Map.entry;

public final class RefundStateMachine {

    public enum State {
        DRAFT, SUBMITTED, APPROVED, PROCESSING, RECONCILING,
        SUCCEEDED, FAILED, REJECTED, CANCELLED
    }

    public enum Command {
        SUBMIT, APPROVE, REJECT, CANCEL, START_PROCESSING,
        CONFIRM_SUCCESS, CONFIRM_FAILURE, MARK_UNCERTAIN
    }

    private record Edge(State source, Command command) {}

    private static final Map<Edge, State> TRANSITIONS = Map.ofEntries(
            entry(new Edge(State.DRAFT, Command.SUBMIT), State.SUBMITTED),
            entry(new Edge(State.DRAFT, Command.CANCEL), State.CANCELLED),
            entry(new Edge(State.SUBMITTED, Command.APPROVE), State.APPROVED),
            entry(new Edge(State.SUBMITTED, Command.REJECT), State.REJECTED),
            entry(new Edge(State.SUBMITTED, Command.CANCEL), State.CANCELLED),
            entry(new Edge(State.APPROVED, Command.START_PROCESSING), State.PROCESSING),
            entry(new Edge(State.PROCESSING, Command.CONFIRM_SUCCESS), State.SUCCEEDED),
            entry(new Edge(State.PROCESSING, Command.CONFIRM_FAILURE), State.FAILED),
            entry(new Edge(State.PROCESSING, Command.MARK_UNCERTAIN), State.RECONCILING),
            entry(new Edge(State.RECONCILING, Command.CONFIRM_SUCCESS), State.SUCCEEDED),
            entry(new Edge(State.RECONCILING, Command.CONFIRM_FAILURE), State.FAILED)
    );

    public record Actor(UUID id, UUID tenantId, Set<String> permissions) {
        public Actor {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            permissions = Set.copyOf(permissions);
        }
    }

    public record RefundSnapshot(
            UUID id, UUID tenantId, UUID createdBy, State state,
            long version, long amountMinor, String currency) {
        public RefundSnapshot {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(createdBy);
            Objects.requireNonNull(state);
            Objects.requireNonNull(currency);
        }
    }

    public static State approve(
            Actor actor, RefundSnapshot refund, long expectedVersion) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(refund);

        if (!actor.tenantId().equals(refund.tenantId())
                || !actor.permissions().contains("refund:approve")
                || actor.id().equals(refund.createdBy())) {
            throw new SecurityException("NOT_AUTHORIZED");
        }
        if (refund.version() != expectedVersion) {
            throw new IllegalStateException("VERSION_CONFLICT");
        }
        if (refund.amountMinor() <= 0) {
            throw new IllegalStateException("INVALID_AMOUNT");
        }
        return next(refund.state(), Command.APPROVE);
    }

    private static State next(State current, Command command) {
        State target = TRANSITIONS.get(new Edge(current, command));
        if (target == null) {
            throw new IllegalStateException("TRANSITION_NOT_ALLOWED");
        }
        return target;
    }

    private RefundStateMachine() {}
}
```

There are several intentional limitations in this snippet:

- `Actor` must be constructed from authenticated identity and server policy; records do not make data trustworthy on their own.
- Authorization checks here cover only matching tenant, permission, and no self-approval. Systems with approver limits, assigned teams, or ownership rules must add corresponding policies.
- Only the `approve` handler is illustrated at the snapshot level; other commands need their own handlers and guards. Never expose the topology helper so arbitrary controllers can choose commands and skip guards.
- It lacks original-payment limit checks, fund reservation, idempotency, and durable persistence. Those belong inside the transaction flow and cannot be inferred merely from the method returning `APPROVED`.
- Exception error codes are intended for the example's error-mapping layer. Never return raw stack traces or internal resource details to clients.

Separating pure evaluation from I/O improves testability, yet you must never evaluate against stale data and then write unconditionally. A decision is valid only when relevant conditions remain protected through commit.

## 7. Moving Transitions Into Transactions and the Database

### 7.1. A Schema That Enforces Core Constraints

The illustrative schema below uses composite keys of tenant and ID to reduce cross-tenant linking mistakes. Actor IDs are assumed to be UUIDs; real systems need identity relationships and appropriate indexes.

```sql
CREATE TABLE payment (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    currency varchar(3) NOT NULL,
    paid_minor bigint NOT NULL CHECK (paid_minor >= 0),
    refunded_minor bigint NOT NULL DEFAULT 0 CHECK (refunded_minor >= 0),
    reserved_minor bigint NOT NULL DEFAULT 0 CHECK (reserved_minor >= 0),
    PRIMARY KEY (tenant_id, id),
    CHECK (reserved_minor <= paid_minor - refunded_minor)
);

CREATE TABLE refund_request (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    payment_id uuid NOT NULL,
    created_by uuid NOT NULL,
    approved_by uuid,
    currency varchar(3) NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    state varchar(20) NOT NULL CHECK (state IN (
        'DRAFT', 'SUBMITTED', 'APPROVED', 'PROCESSING', 'RECONCILING',
        'SUCCEEDED', 'FAILED', 'REJECTED', 'CANCELLED'
    )),
    version bigint NOT NULL DEFAULT 0 CHECK (version >= 0),
    content_revision bigint NOT NULL DEFAULT 0 CHECK (content_revision >= 0),
    approved_revision bigint,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, payment_id) REFERENCES payment (tenant_id, id),
    CHECK (approved_by IS NULL OR approved_by <> created_by),
    CHECK (
        state NOT IN ('APPROVED', 'PROCESSING', 'RECONCILING', 'SUCCEEDED', 'FAILED')
        OR (approved_by IS NOT NULL
            AND approved_revision IS NOT NULL
            AND approved_revision = content_revision)
    )
);
```

A `state IN (...)` constraint only verifies that the target value is in the allowed list; it has no knowledge of the prior state. It would still allow an arbitrary SQL statement to jump a draft directly into processing if other row constraints happen to hold. Edges must be protected by conditional updates and controlled write boundaries; when multiple systems write directly, properly designed procedures or triggers may be required.

`CHECK` constraints are also not a general mechanism for summing amounts across other rows. PostgreSQL does not support using `CHECK` to enforce conditions depending on data in other rows; see [PostgreSQL Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html). In this model, counters on `payment` must be updated synchronously alongside each relevant refund-request change.

### 7.2. What Should an Approval Transaction Do?

A pessimistic-locking approach can be structured using the following **pseudocode**:

```text
authenticate command caller
derive trusted actor and tenant

begin transaction
    load payment of the scoped refund, lock payment row
    load scoped refund, lock refund row
    check object access and access to any stored idempotent result
    claim or inspect idempotency record
    if same command already committed:
        return stored result according to current access policy

    check current version, source state and approval policy
    validate amount, currency and unchanged submitted content
    reserve payment budget with a conditional update
    update refund to APPROVED with source state and version conditions
    write transition history
    write any domain notification to outbox
    store idempotent result
commit
return committed result
```

Every related processing path must acquire locks in the same convention, such as `payment` before `refund_request`. To locate the payment, you can join by tenant and refund ID and lock `payment` with `FOR UPDATE OF p`, then load and lock the refund. In this model, the relationship to the original payment must be immutable; never allow another command to silently change `payment_id` mid-flight.

`FOR UPDATE` blocks conflicting writes on locked rows until the transaction ends; lock ordering and deadlock handling are still required. See [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html). Adding a locking clause in one repository while other write paths ignore the protocol does not protect the workflow.

The core SQL statements might look like below. `:name` denotes driver-bound parameters, not standalone SQL script syntax. Amount and currency must come from the loaded and validated refund, never directly from the approval request body.

```sql
UPDATE payment
SET reserved_minor = reserved_minor + :amount_minor
WHERE tenant_id = :tenant_id
  AND id = :payment_id
  AND currency = :currency
  AND :amount_minor > 0
  AND :amount_minor <= paid_minor - refunded_minor - reserved_minor;

UPDATE refund_request
SET state = 'APPROVED',
    approved_by = :actor_id,
    approved_revision = content_revision,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :refund_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND created_by <> :actor_id;
```

The application must verify each update affected exactly one row. If either fails, roll back the entire transaction, including the just-updated reservation. Never proceed to commit merely because the preceding statement succeeded. The new state, reserved funds, history, outbox, and idempotency result must either all commit or none exist.

The SQL above does not verify whether the caller holds approval permission; that remains the job of service policies and write-path controls. When authorization attributes can change concurrently, define revocation effective-time requirements and protect or re-validate policy data at the appropriate boundary.

### 7.3. What Does Optimistic Locking Protect?

The condition `WHERE state = 'SUBMITTED' AND version = :expected_version` acts as compare-and-set: only records still in the right state and version transition. In PostgreSQL under `READ COMMITTED`, when facing a concurrent update on the target row, the `UPDATE` search condition is re-evaluated against the newly updated row version after waiting as appropriate. See [Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

For instance, if `APPROVE` and `CANCEL` both observe version 7: the one committing first transitions state and increments version; the other must not overwrite that outcome with stale data. For the conflicting command, return a reload-required or conflict response per contract; never auto-advance state just to make the request “succeed”.

The version on a single refund does not protect the combined total across multiple distinct refunds on the same payment. If the original payment was 1,000,000 VND and two separate refunds each request 700,000 VND, both can have valid versions while violating the aggregate limit. The shared limit row or an equivalent mechanism must be protected. Never simply read `SUM(...)` and update independent rows under default isolation.

`@Transactional` does not make concurrency disappear. You must prove proper transactions, update conditions, locked resources, and retry paths. If using serializable isolation, the application must still handle serialization failures and retry the entire transaction safely.

## 8. Combining State Machines With Idempotency

A state machine blocks a second approval command because the object is no longer `SUBMITTED`. However, if the first request committed and its response was lost, the caller needs the outcome of that exact command rather than just an “invalid state” error. Idempotency adds a contract to recognize duplicate commands and return the stored result without repeating effects.

One possible key scope is:

```text
(tenantId, actorId, resourceId, command, idempotencyKey)
```

This is an example choice. Systems may choose other scopes, provided one user's key never returns results for another user or another resource. A database unique constraint is required; an unprotected two-step “check if absent then insert” can still race.

The command record should include a canonical fingerprint of the meaningful payload, a contract-defined processing status, and the committed result. For an approval command, the fingerprint might cover operation, refund ID, and expected version; actor and tenant come from trusted context. The same key with a different fingerprint must be rejected, never treated as an equivalent retry.

Processing order matters:

1. Authenticate the caller, resolve tenant, and check access permissions to the object as well as any stored command result.
2. Atomically look up or claim key ownership within the defined scope.
3. If the exact command already committed, return the permitted result without re-running the transition or reserving funds again.
4. If it is a new command, verify source state, version, and all guards before updating inside the transaction.
5. Persist the idempotency result in the same transaction as the business change.

Do not check source state first and reject all retries just because the object already moved to `APPROVED`; distinguish a new command from querying the outcome of an already-executed command. Conversely, never return sensitive results merely because the client knows a key. Permissions may have been revoked since the first call.

A client changing the key still cannot approve the same refund twice or exceed limits. The state machine and data invariants continue to enforce those rules. Key retention periods must also never be the sole safeguard against duplicate refunds; after a key expires, durable state and business identifiers must still prevent re-execution.

When calling external APIs, idempotency contracts depend on the provider and API version. For instance, [Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests) describes identifying retries via keys and validating parameters per its contract. Never assume an arbitrary API shares the same retention window, error semantics, or key scope.

## 9. State Transitions Involving External Side Effects

### 9.1. Avoid Treating Database Writes and Network Calls as Atomically Linked

An error-prone flow looks like:

```text
call refund provider
set state = SUCCEEDED
commit database
```

If the network call created a refund but the process crashes before commit, the server still sees the old state. Retrying with a new identifier could issue a second refund. Reversing the two steps does not fix it either: the database could report success when the command was never sent.

One approach is the transactional outbox: when transitioning `APPROVED -> PROCESSING`, write an `ExecuteRefund` intent into the outbox in the same transaction. A worker forwards the committed intent using a stable execution identifier with the provider. An outbox eliminates drift between persisting data and recording send intent, yet duplicate deliveries can still occur; consumers must handle duplicates. See [AWS Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

```mermaid
sequenceDiagram
    participant S as Refund Service
    participant D as Database
    participant W as Worker
    participant P as Provider
    S->>D: Transaction: APPROVED to PROCESSING and write outbox
    D-->>S: Commit
    W->>D: Claim committed intent
    W->>P: ExecuteRefund with stable executionKey
    alt Confirmed valid success
        P-->>W: Success result
        W->>D: Transaction: SUCCEEDED, convert reserved to refunded
    else Uncertain outcome
        P-->>W: Connection lost or inconclusive
        W->>D: Transaction: RECONCILING, keep reserved amount
    end
```

The external execution identifier—for instance bound to tenant, refund ID, and a durably recorded execution attempt—must remain identical across retries of that attempt. Never derive new keys from retry counts or timestamps. If a provider lacks reliable idempotency or lookup mechanisms, never claim exactly-once effects solely from a state machine or outbox.

### 9.2. Timeouts Do Not Mean Business Failure

When a response is lost, at least two possibilities exist: the provider never executed it, or it executed and the response was lost. Immediately moving to `FAILED`, releasing the budget, and allowing a new refund can refund the same amount twice.

In this model, transition to `RECONCILING`, keep the reservation, and query using the saved identifier. Only conclude `FAILED` when evidence satisfies the provider's definition of terminal failure; if the protocol can still yield late success, keep treating the outcome as uncertain. Reconciliation schedules, alerts, and authorized manual-resolution procedures are needed so requests do not remain stuck indefinitely.

Never use an internal timeout or TTL as proof that money was not refunded. If automatic reservation release is needed, prove its safety from the external protocol and capture that condition explicitly in the model.

### 9.3. Duplicate, Out-of-Order, or Mismatched Callbacks

For provider callbacks:

- Verify sender authenticity per protocol, including signatures and timestamp tolerances when required; never trust a `providerStatus` field sent by an end user.
- Reconcile provider account, original transaction ID, external refund ID, amount, and currency against server data.
- Record event IDs scoped per provider/account using a unique constraint or inbox; keep inbox processing and business updates consistent.
- For valid new events, lock or conditionally update the object and execute the allowed transition; shift amounts between `reserved` and `refunded` in the same transaction.
- If the exact same occurrence has already been applied, acknowledge per protocol without repeating effects. If a new notification contradicts a terminal outcome, log an anomaly and reconcile; never silently reverse financial outcomes or treat contradictory notifications as identical.

Deduplicating by event ID only handles redelivery of the exact same event. Two distinct event IDs can still describe the same outcome, so state and business identifiers must continue preventing duplicate effects. [Stripe Webhooks](https://docs.stripe.com/webhooks) is one official example documenting signature verification, duplicate events, and lack of delivery-order guarantees; each provider must be verified individually.

## 10. Choosing an Appropriate Implementation Form

| Approach | When Useful | What You Must Still Enforce Yourself |
|---|---|---|
| Enum and edge table | Small graphs, easy to enumerate and test | Guards, permissions, transactions, versions, history, and external effects |
| State-specific behavior classes | Behavior per state is large and substantially different | Prevent classes from mutating state outside contract or scattering policies |
| State machine library | Nested states, timers, parallel regions, or complex configuration | Persistence consistency, instance lifecycle, context, and distributed guarantees |
| Workflow engine | Long-running processes, multiple parties, coordination and recovery | Task authorization, activity idempotency, workflow versioning, and service invariants |

A state machine is a workflow model; the GoF State pattern (one class per state) is a code-organization choice. Using multiple classes does not make a graph safe, and using an enum does not make a design unsafe. What must be proven is that every write path enforces the same contract.

If adopting Spring Statemachine, understand guards, actions, persistence, and interceptors in the version you use. [Spring Statemachine — Persisting a State Machine](https://docs.spring.io/spring-statemachine/docs/current/reference/index.html#sm-persist) points out the risk of persisting state via listeners after in-memory state has already changed: external save failure can leave the two out of sync. This is why persistence must be tied directly to transitions rather than logged after callbacks.

An in-memory state machine inside a single JVM cannot coordinate multiple service instances. Never store a shared “current state” inside a singleton across all refunds. Distinguish shareable graph definitions from per-object state data; object data requires identifiers and proper storage/locking.

Do not inflate graph complexity merely to turn every technical glitch into a business state. For instance, a post-commit email failure can be a separate retry task rather than pulling a refund back from `APPROVED` to `SUBMITTED`. Conversely, an uncertain monetary outcome is critical business information and should be modeled explicitly.

## 11. Testing the Workflow From an Abuse Perspective

Testing a single happy path is insufficient for a state machine acting as a security control. You must also test nonexistent edges, failing guards, stale data, concurrent calls, and failures between I/O steps.

### 11.1. Three Complementary Testing Layers

| Layer | What Must Be Proven | Limitation If Tested Alone |
|---|---|---|
| Decision core | State/command pairs, guards, and policies produce expected outcomes | Does not prove SQL, locks, or rollbacks work |
| Persistence integration | Update conditions, constraints, shared limits, idempotency, and transactions work on target DB | Does not prove callbacks or app entry points are authenticated |
| Application flow and recovery | All entry points enforce the same rules; retries, workers, callbacks, and network errors produce no duplicates | Hard to cover full graph without core tests |

For the graph in this lesson, test every state/command pair: undeclared edges must be rejected. For declared edges, toggle each guard individually to prove traversal fails when conditions fail. “Edge exists” is only a necessary condition; not every actor may traverse that edge.

Properties that should hold after any sequence of accepted commands:

```text
refundedMinor >= 0
reservedMinor >= 0
refundedMinor + reservedMinor <= paidMinor

approvedBy != createdBy for approved requests
approvedRevision == contentRevision across the approved lifecycle phase

every committed transition increments version per contract
rejected transitions cause no financial impact
retries of the same execution attempt create no new external refund
```

Generated command sequences can uncover paths missed by isolated examples. Test oracles should be derived independently from invariants rather than copying the implementation table and proving the code matches itself.

### 11.2. Minimum Scenario Matrix

| Attack or Failure Scenario | Outcome to Verify |
|---|---|
| Call execute refund while still `DRAFT` | Blocked; no execution intent written and no provider call made |
| Holds permission but belongs to different tenant | No unauthorized read/edit; no data leaked via idempotency results |
| Creator attempts self-approval | No state change, no budget reservation |
| Modify amount or critical content after submission | Blocked or routed through defined revision and re-approval flow |
| Supply stale `expectedVersion` | Does not overwrite newer state; creates no success history/outbox |
| Two users approve the same refund concurrently | Only one transition and one reservation take effect |
| Concurrent approve and cancel | Only one edge wins from the source version; never enters cancelled while still sending refund |
| Two distinct refunds jointly exceed payment limit | Total reserved and refunded never exceeds original payment |
| Response lost after commit; client retries same key | Returns result per current permissions; does not reserve twice |
| Same key with different payload | Rejected as conflict; old result not used to mask new payload |
| Worker stops after provider executed | Re-run uses same identifier; recovers via idempotency/reconciliation |
| Timeout when provider may have refunded | Moves to/stays in uncertain state with reservation retained; no fresh refund allowed |
| Duplicate callback or two events describing same success | Never increments `refundedMinor` or decrements `reservedMinor` a second time |
| Forged callback or mismatched amount/currency/account | No state change; appropriate anomaly evidence recorded |
| Outbox write fails before commit | Corresponding change rolls back; no external effect emitted from uncommitted transaction |
| New notification contradicts terminal state | Never silently flips outcome; routed to investigation/reconciliation |

### 11.3. A Concrete Concurrent Schedule

Suppose a payment has `paidMinor = 1,000,000`, `refundedMinor = 0`, `reservedMinor = 0`. Two refunds A and B are both `SUBMITTED`, each requesting 700,000 VND.

```text
T1: locks payment to approve A
T2: requests lock on same payment to approve B, must wait
T1: reserves 700,000, approves A, commits
T2: reads data after acquiring lock, only 300,000 available
T2: reservation fails condition, rolls back

Result: A is approved, B remains unapproved, reservedMinor = 700,000
```

Concurrency tests require two real transactions/connections synchronized with latches, barriers, or equivalent tools. Two sequential calls or two threads sharing one transaction cannot prove the schedule above. When errors trigger retries, verify retries also preserve invariants and avoid duplicate external effects.

Do not assert only that the response is an error. Re-read state, version, amounts, history, outbox, idempotency records, and external execution counts per scenario. For rejected operations, the crucial proof is that the prohibited effect did not occur.

## 12. Audit, Model Evolution, and Safe Recovery

### 12.1. Recording Sufficient History to Explain a Transition

A transition history record can capture tenant, resource ID, actor or worker identity, command, before/after state, before/after version, content revision, policy code, timestamp, and correlation ID. Add appropriate constraints so one committed transition cannot be recorded as multiple divergent transitions from the same source version.

Success history should commit alongside business data. Denial traces may need an independent channel to survive transaction rollbacks; explicitly define durability and failure policies for the audit channel. Never log tokens, cookies, full payloads, or unnecessary personal data.

Useful alerts include spikes in invalid-edge calls, repeated self-approval attempts, cross-tenant access attempts, durations in `PROCESSING`/`RECONCILING` exceeding expectations, reservation total mismatches, and conflicting provider events. Alerts are investigation signals; they neither prove fraud automatically nor justify bypassing reconciliation procedures.

### 12.2. Deploying a New Version of the Graph

When adding states or changing guards, clarify which workflow version in-flight requests follow. You can store `workflowVersion` or policy revision to interpret historical decisions. Avoid retroactively applying a new rule to already-approved requests without assessing impacts on authorization, amounts, and executability.

During rolling deployments where multiple service versions coexist, older instances may not recognize states written by newer instances. Plan reader/writer compatibility and data migrations; route unrecognized states into controlled safe handling rather than defaulting to `DRAFT` or letting execution proceed.

Graph changes also require updating command handlers, guards, schema state enums/checks if present, callback mappings, workers, and relevant tests. Updating a diagram in documentation while write paths still run old rules provides no new protection.

### 12.3. Recovery Is Not Cosmetic Label Editing

If a request gets stuck, never directly patch `state='SUCCEEDED'` or `state='SUBMITTED'` just to clear a dashboard error. First verify external effects, reservations, history, and versions. Recovery commands must have dedicated permissions, explicit preconditions, evidence, and audits; avoid a “force state” button capable of jumping to any state.

Rolling back an uncommitted transaction differs from compensating an effect that already happened externally. Once money has been refunded, reverting state does not pull money back. If business requires compensation, model it as a new operation with its own permissions and controls linked to the original transaction.

A state machine protects business logic when every transition reflects valid permissions, preconditions, and workflow evidence, and is persisted atomically alongside related invariants. The graph defines valid paths; transactions, idempotency, and reconciliation ensure those paths remain intact under concurrency, retries, and external failures.
