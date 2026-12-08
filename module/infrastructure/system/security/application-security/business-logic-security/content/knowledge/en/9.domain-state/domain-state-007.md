# State Visibility

## 1. What Is State Visibility?

**State visibility** describes which business states can be observed, by which principals, through which representations, and at what points in time. It governs confidentiality, correctness, and workflow usability simultaneously.

Within the **Domain State** chapter, state is not just a `status` string on a screen. It includes decision data such as content revisions, effective permissions, reserved amounts, approval evidence, and external system outcomes.

Three questions must be kept separate:

| Visibility Axis | Question | Risk Example |
|---|---|---|
| Viewing scope | Who may know about which objects and attributes? | Customer sees internal investigation notes or another tenant's order state |
| Source and consistency | Which state does the view reflect, and is it a single snapshot? | Part of a response reflects pre-commit data while another part reflects post-commit |
| Freshness and lag | How up-to-date is the reflection, and after what delay? | Screen still shows "cancellable" after source already started execution |

After this lesson, you can:

- Distinguish authoritative state from read and display projections.
- Design read access by object, attribute, and workflow role.
- Expose truthful status without leaking internal data outside policy.
- Explain the impact of commits, snapshots, replicas, caches, and asynchronous processing.
- Keep state-changing commands safe even when what the user sees is stale.
- Design tests for state leakage, mixed-version responses, and display lag.

The main example is a hypothetical refund request. States and viewing rights are choices for this lesson, not mandatory models for every product.

## 2. Example: One Request with Multiple Perspectives

Suppose refund request `R-807` belongs to tenant `T-01`, customer `C-25`. The refund domain uses these internal states:

```text
SUBMITTED
REVIEW_REQUIRED
APPROVED
EXECUTING
OUTCOME_UNKNOWN
SUCCEEDED
REJECTED
CANCELLED
```

In this model, `SUCCEEDED` is recorded only after eligible refund completion is verified. `OUTCOME_UNKNOWN` means the system has not yet determined the outcome; it does not mean failed.

### 2.1. Internal State and Public State Can Differ

| Internal State | Customer View in Example | Public Meaning |
|---|---|---|
| `SUBMITTED`, `REVIEW_REQUIRED` | `IN_REVIEW` | Request is currently under review |
| `APPROVED`, `EXECUTING`, `OUTCOME_UNKNOWN` | `PROCESSING` | No final completion conclusion ready to announce yet |
| `SUCCEEDED` | `COMPLETED` | Verified successful result per contract |
| `REJECTED` | `NOT_APPROVED` | Request was not accepted |
| `CANCELLED` | `CANCELLED` | Request was validly cancelled |

Mapping multiple internal states to one public label provides purpose-fit information. It does not permit saying "completed" immediately upon issuing a command, or "failed" merely on timeout.

If a product wants to expose finer-grained states, redefine policy and consumer-facing semantics explicitly. Never assume every domain enum value belongs in the public API.

### 2.2. Different Actors Do Not Necessarily See the Same Data

| Actor | May Need to See | Does Not Automatically Gain Access To |
|---|---|---|
| Requesting customer | Public status, amount, and allowed progress info | Investigation notes, integration secrets, other customers' records |
| Support staff | Progress and redacted reasons for assigned cases | Full risk-control internals or all tenants |
| Assigned reviewer | Data needed to decide within granted scope | Unassigned records or permission to alter history |
| Executing service | Intent content, version, and execution conditions | Pulling unrelated customer data |
| Authorized operator | Diagnostics needed for reconciliation and recovery | Blanket access to sensitive data or control bypasses |

Read permissions and mutation permissions must stay distinct. Someone allowed to view `APPROVED` does not automatically gain authority to transition to `SUCCEEDED`.

### 2.3. Knowing State Can Have Offensive Value

Details such as block reasons, assigned reviewers, timing of control expiration, or configuration versions can help attackers infer how to bypass workflows. Conversely, hiding too much leaves users unsure whether to wait or retry.

Select exposed information based on purpose and concrete risk. Never assume a state is strictly secret merely because you renamed it; auxiliary attributes and API behavior can still reveal the same distinction.

## 3. Distinguish Source of Truth from State Projections

### 3.1. Where Data Is Displayed Is Not Necessarily Where Decisions Happen

```mermaid
flowchart LR
    CMD[Mutation command] --> DOMAIN[Authoritative domain]
    DOMAIN --> TX[Data transaction and outbox]
    TX --> EVENT[Committed events]
    EVENT --> PROJECTOR[Projector]
    PROJECTOR --> READ[Read model or cache]
    READ --> VIEW[Role-scoped view]
    DOMAIN --> DIRECT[Direct source read when contract requires]
    DIRECT --> VIEW
```

Read models can be query-optimized and reflect writes later than the write source. This is a standard trade-off when separating read and write models; neither dual databases nor Event Sourcing is required for two representations to diverge. [Source: Microsoft — CQRS Pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs).

In this example, the Refund Domain decides whether a request can still be cancelled. A progress-display copy has no authority to enable cancellation or replay refund commands.

### 3.2. Display Lag Is Not Permission to Mutate Using Stale Data

The UI may still show `IN_REVIEW` while the source already moved to `EXECUTING`. If the customer clicks cancel, the server must load authoritative state and verify current cancellation conditions.

Never trust `currentState`, `canCancel`, or `isApproved` sent back by the client. They are untrusted inputs, not proof the action remains valid.

Even a recent direct read from the source does not lock state for the next request. Checking and mutating still require consistency controls at the point of write.

### 3.3. Protection Goals Must Be Stated Separately

```text
Read scope:
  Only authorized principals receive matching objects and attributes.

Truthfulness:
  Representations never assert unsubstantiated outcomes.

Consistency:
  Data meant to be interpreted together reflects a contract-valid snapshot.

Write conditions:
  Mutation commands use authoritative data and concurrency protection,
  regardless of which view version the client holds.
```

A completely fresh read source can still leak unauthorized properties. A properly permission-filtered response can still falsely report payment as completed. Never substitute one goal's verification for another's.

## 4. Designing Views by Object and Property Permissions

### 4.1. Access to an Object Does Not Mean Access to All Fields

APIs must enforce both access to `R-807` and the subset of attributes exposed to the current actor. Never serialize an entire entity hoping the UI will hide internal fields.

OWASP API3 describes the risk when objects are exposed or modified via properties the caller is not authorized to access. Response structures should be purposefully shaped by function. [Source: OWASP Broken Object Property Level Authorization](https://github.com/OWASP/API-Security/blob/master/editions/2023/en/0xa3-broken-object-property-level-authorization.md).

In the example, only the customer owning the request reads the customer view. If supporting delegates or organization accounts, define explicit relationship policies rather than expanding access via a client-asserted flag.

### 4.2. Java Example: Mapping State to a Public DTO

This snippet illustrates only scope checking and view construction. `VerifiedCustomer` comes from authenticated context; required identifiers are assumed non-null. `RefundSnapshot` is the data slice needed for mapping, not a client-submitted request DTO.

```java
import java.util.UUID;

enum InternalRefundState {
    SUBMITTED, REVIEW_REQUIRED, APPROVED, EXECUTING,
    OUTCOME_UNKNOWN, SUCCEEDED, REJECTED, CANCELLED
}

enum CustomerRefundStatus {
    IN_REVIEW, PROCESSING, COMPLETED, NOT_APPROVED, CANCELLED
}

record VerifiedCustomer(UUID tenantId, UUID customerId) {}

record RefundSnapshot(
        UUID requestId, UUID tenantId, UUID customerId,
        InternalRefundState state, long publicRevision) {}

record CustomerRefundView(
        UUID requestId, CustomerRefundStatus status, long revision) {}

final class RefundViews {
    static CustomerRefundView forCustomer(
            VerifiedCustomer viewer, RefundSnapshot source) {

        if (!viewer.tenantId().equals(source.tenantId())
                || !viewer.customerId().equals(source.customerId())) {
            throw new SecurityException("FORBIDDEN");
        }

        CustomerRefundStatus status = switch (source.state()) {
            case SUBMITTED, REVIEW_REQUIRED ->
                    CustomerRefundStatus.IN_REVIEW;
            case APPROVED, EXECUTING, OUTCOME_UNKNOWN ->
                    CustomerRefundStatus.PROCESSING;
            case SUCCEEDED -> CustomerRefundStatus.COMPLETED;
            case REJECTED -> CustomerRefundStatus.NOT_APPROVED;
            case CANCELLED -> CustomerRefundStatus.CANCELLED;
        };

        return new CustomerRefundView(
                source.requestId(), status, source.publicRevision());
    }
}
```

This DTO excludes risk notes, raw provider responses, and internal reviewers. Adding a field to the domain entity will not automatically leak it into this response.

The query layer must still load the right object, enforce current permissions per policy, and control caching. The mapping helper alone neither creates a consistent snapshot nor guarantees the read model has caught up.

### 4.3. Versions, Timestamps, and Action Flags Also Reveal Information

If `SUBMITTED` and `REVIEW_REQUIRED` both display as `IN_REVIEW`, yet the API returns raw `aggregateVersion` or `updatedAt` on every internal transition, clients can still detect hidden activity.

In the example, `publicRevision` is the public representation's version, changing only when publicly observable data changes. `sourceVersion` for internal ordering stays separate. Design projectors and metadata around that convention; renaming a version field alone does not achieve separation.

`canCancel`, error codes, ETags, or event IDs can also leak differences. If exposed, evaluate them as business data. When using ETags, tie them to the authorized representation and never serve cached data before checking permissions.

Never use `publicRevision` instead of `rowVersion` to guard aggregate writes: internal state may change while the public view stays identical. Write commands must check state/version appropriate to the mutation itself.

## 5. Pre-Commit vs. Post-Commit State

### 5.1. Visible in Memory Does Not Mean Committed

A method may set `state = APPROVED` on an object and then fail writing to the database. Sending an external "approved" notification before commit lets readers observe a state that never became a successful decision.

In this model, published state is state durably accepted per contract. Events driving other parties to act must stem from committed changes or equivalent mechanisms, such as persisting data and outbox in the same transaction.

| Point | Business Source | Customer Read Model | What Can Be Published |
|---|---|---|---|
| T0 | Version 20, `SUBMITTED` | `IN_REVIEW`, public revision 5 | Under review |
| T1 | Transaction changing to `APPROVED`, uncommitted | Still revision 5 | Do not assert new decision succeeded |
| T2 | Committed version 21, `APPROVED` | May still be revision 5 | Direct source response can say `PROCESSING`; view may lag |
| T3 | Version 21 | Projector applies public revision 6 | `PROCESSING` |
| T4 | Version 22, verified `SUCCEEDED` | May not have received new event yet | Only a view reflecting that outcome announces `COMPLETED` |

Not every API needs to return the latest state synchronously. However, the contract must state clearly what it has accepted and what remains in progress.

### 5.2. Transactions Do Not Automatically Give Every Read the Same Snapshot

In PostgreSQL under Read Committed isolation, a normal `SELECT` observes committed data as of the statement's snapshot; two consecutive `SELECT` statements in one transaction can observe different states if another transaction commits in between. A transaction also sees its own prior updates. [Source: PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Suppose code reads refunded total as 0, another transaction finishes and commits the amount and status, and the code then reads `SUCCEEDED`. Combining those two reads can produce "completed with 0 refunded" even though no committed source state ever looked like that.

Choose queries, single-snapshot reads, or isolation levels appropriately when fields must be interpreted together. Wrapping multiple queries inside one `getStatus` method does not create snapshot consistency on its own.

### 5.3. Never Let Internal Errors Leak Temporary State

Error messages, logs returned to clients, debug traces, or event payloads can also carry mid-transaction data. Never return raw entities or raw exceptions merely because the happy path used a safe DTO.

Pre-commit failures must be reported accurately. Conversely, losing connection after commit leaves the client uncertain of the outcome; never claim the source rolled back simply because the client saw a network error.

## 6. Observed State Is Not a License to Execute Commands

### 6.1. Action Flags Are Point-in-Time Hints

An API can return `canCancel` to improve UX if public policy allows. Clients must still treat it as expected capability per that view, not a reserved right for future operations.

Scenarios to handle include multiple tabs, multiple devices, concurrent staff actions, background jobs advancing state, and revoked user permissions.

Cancellation commands must verify actor, tenant, object relationships, state, and related data server-side. A still-visible UI button must never cause these checks to be skipped.

### 6.2. Example Cancellation Conditions at Write Time

Suppose policy allows customers to cancel while source is `SUBMITTED` or `REVIEW_REQUIRED`; both map publicly to `IN_REVIEW`. No funds have been reserved for execution in these states in this model.

The illustrative SQL below runs inside an operation that already loaded the object and verified required permissions:

```sql
UPDATE refund_request
SET state = 'CANCELLED',
    row_version = row_version + 1,
    public_revision = public_revision + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :request_id
  AND customer_id = :authenticated_customer_id
  AND state IN ('SUBMITTED', 'REVIEW_REQUIRED')
  AND row_version = :loaded_row_version;
```

`loaded_row_version` is the version just loaded by the server under orchestration protocol, not necessarily exposed to the client. When using this approach, checks and writes must also coordinate with all other write paths.

Report cancellation success only when row count and commit satisfy the contract. If another step already moved source to `EXECUTING`, never use `force=true` or drop conditions to honor the stale screen.

Cancellation evidence and related outbox entries must persist consistently. If policy permits cancelling after funds are reserved, add safe budget release; the SQL above does not cover that case.

### 6.3. Content Version and Display Version Serve Different Purposes

When reviewers must confirm the exact amount or payee they viewed, commands can attach `expectedContentVersion` tied to permitted material content. The server compares it against the source before deciding.

Never silently swap an old version for the current version and retry the decision on the user's behalf. Likewise, never use a progress label's public revision to infer that amounts or internal conditions stayed unchanged.

Even a fresh view from the source does not eliminate the race window before writing. Preventing bad decisions still requires preconditions and atomic updates or equivalent synchronization.

## 7. Helping Users Observe Their Own Changes

### 7.1. Reading a Stale Copy After a Write Does Not Mean Failure

A customer who just submitted a request may be redirected to a list page showing stale data. If the UI interprets that as "not submitted" and submits again, read lag becomes a source of duplicate requests.

A receipt can express:

```json
{
  "operationId": "OP-321",
  "requestId": "R-807",
  "acceptance": "ACCEPTED",
  "status": "PROCESSING"
}
```

`ACCEPTED` refers to accepting the operation per contract. `PROCESSING` does not say funds reached the recipient. The operation identifier enables polling or retrying the same intent without spawning arbitrary duplicate jobs.

### 7.2. Options for Read-Your-Writes

| Approach | Value | What Must Be Preserved |
|---|---|---|
| Return allowed view from committed result | Caller immediately sees accepted change | Never expose entity or pre-commit state |
| Read authoritative source for selected window/flow | Reduces post-write gap | Still enforce permissions and manage query cost |
| Wait finitely for read model to reach required checkpoint | Keeps separate read model while supporting known progress | Checkpoint must be meaningful; timeouts must be honest |
| Display receipt and syncing state | User sees system accepted it while view catches up | Never turn receipt into final business outcome |

Not every option is needed everywhere. Choose based on freshness requirements, load, and architecture capabilities.

### 7.3. Tokens/Checkpoints Must Not Become Read Permissions

If returning a read-your-writes reference, bind it to the right source, object, and context per design. It never replaces authentication or authorization.

Never trust an arbitrary future version sent by clients and block indefinitely waiting to reach it. Bound scopes, wait durations, and resources so freshness guarantees cannot become a denial-of-service vector.

If exposing internal versions leaks disallowed activity, use server-managed opaque tokens. Tokens themselves still require access control on lookup and never act as implicit grants.

### 7.4. Serving Timestamps Do Not Prove Data Freshness

`servedAt` may only tell when the response left the server. `projectedAt` may only tell when a worker processed an old event. Neither proves the view caught up with the source.

If exposing freshness metadata, state what it measures: applied source version, data watermark, or observed lag. A timestamp named `updatedAt` without clear semantics can mislead users about true state.

## 8. Projectors Must Preserve Ordering and View Semantics

### 8.1. Separate Source Version from Public Version

A projection record may store internally:

```text
aggregateKey = (tenantId, requestId)
lastAppliedSourceVersion
customerPublicRevision
customerPublicPayload
```

`lastAppliedSourceVersion` serves event ordering per source guarantees. `customerPublicRevision` serves the authorized public representation. Never blindly ship all internal metadata to clients.

If the source issues per-aggregate monotonic versions, workers can use them to detect duplicates or stale events per protocol. Never rely on event receipt time or raw timestamps as total ordering.

### 8.2. Snapshots and Deltas Require Different Handling

Suppose full snapshot version 22 was applied and version 21 arrives later. Under a full-snapshot contract and source versioning, the stale snapshot can be ignored to avoid regressing the view.

With deltas, skipping an intermediate event can drop critical changes. Detect gaps, fetch missing events, or rebuild from appropriate snapshots/sources; never assume "just keep the highest version" always works.

Persisting projection payload and applied version must stay consistent. Updating the checkpoint first and crashing before saving the payload causes workers to skip work never reflected in the view.

### 8.3. States Do Not Always Follow a Monotonically Increasing Rank

A workflow may validly return to review or reopen after a new decision. If a projector always keeps the highest-ranked label, it may cling to `COMPLETED` or `NOT_APPROVED` even after the source made a valid new transition.

Authoritative source order and the state machine decide what is newest, not enum position. Corrections or external retractions must also be modeled in the domain before building views.

### 8.4. Projections Have No Authority to Trigger Business Steps

Receiving an event for display does not grant the projector authority to issue refunds, release budgets, or send external commands. Those belong to distinct decision flows with their own deduplication and guards.

Replaying events to rebuild views must never repeat business side effects. If a single consumer currently both updates screens and disburses money, separate or strictly guard those responsibilities before enabling replay.
