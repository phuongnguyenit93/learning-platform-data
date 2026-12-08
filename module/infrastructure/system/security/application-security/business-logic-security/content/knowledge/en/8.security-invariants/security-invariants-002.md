# Invariant enforcement point

A service may check that a refund amount does not exceed what was captured, yet two concurrent requests can both pass that check and produce a total refund exceeding the limit. An API may check permissions properly while a worker or admin tool updates the same data through another path.

The issue is not merely whether a condition has been written. You must determine where the condition is enforced, what data it relies on, which paths it covers, and whether it still holds when changes are committed or side effects are executed.

An **invariant enforcement point** is the point where a rule must hold before the system allows the corresponding modification or information disclosure. In the **Security Invariants** chapter, this lesson explains how to select and coordinate enforcement points across APIs, application services, domain models, repositories, databases, and asynchronous flows.

The focus is protecting business rules against approval bypass, price tampering, unauthorized actions, and duplicate processing. The running example is a refund limit with reservations, as it clearly illustrates the difference between checking a condition and preserving an invariant under contention.

## 1. A checked condition is not necessarily fully enforced

A **security invariant** is a security or business condition that must be maintained within a defined scope and at defined boundaries.

Examples:

- Users can only read data within their authorized scope.
- Only content with a valid approval decision may be issued a payment command.
- Confirmed plus committed refund amounts do not exceed the allowed refund limit.
- Retries do not produce additional side effects for the same obligation.
- Sensitive changes have corresponding standardized audit trails.

A function returning `true` only evaluates a condition on the data it receives. To enforce an invariant, the system must also ensure:

1. Data and identities come from appropriate authoritative sources.
2. Every path capable of causing the effect is controlled under the contract.
3. The condition is not invalidated by undetected concurrent modifications.
4. When unsatisfied, the effect is blocked or routed to a valid handling branch.
5. Failures, retries, and recovery do not open paths around the rule.

### 1.1. Three examples of poorly placed checks

| Approach | Why it is insufficient |
| --- | --- |
| UI hides the refund button when the limit is exhausted | Clients can call the API directly |
| Service reads balance then calls provider before reserving | Another request can consume the same balance slice |
| Main API checks permissions while a worker writes directly | The rule does not cover the alternate execution path |

A good enforcement point must lie on a path capable of controlling the effect, with data and coordination mechanisms sufficient to preserve the rule.

## 2. State the invariant before choosing layers

Do not start with "put all checks in controllers" or "every invariant must live in an entity." Different rules require different data and guarantees.

An enforceable statement must specify:

| Component | What to determine |
| --- | --- |
| Target object | Which order, payment, organization, or shared resource |
| Principal | Which user, service, or execution authority is evaluated |
| Condition | Relation, state, quantity, or data that must hold |
| Scope | One record, multiple records, one organization, or multiple systems |
| Timing | At decision time, at commit, at disclosure, or before external effect |
| Failure behavior | Reject, wait, hold unknown state, or execute an alternate branch |
| Evidence | Which data proves the condition and outcome |

Weak example:

> Do not issue invalid refunds.

More concrete example:

> For a payment under the chosen refund model, at each commit of the refund ledger, the sum of confirmed refunds and active reservations for unresolved refunds must not exceed the refund limit granted for that payment.

The second statement shows that a shared sum must be protected, reservations are needed before external effects, and unknown refund outcomes must be handled.

## 3. Running example: refund limit with reservations

Suppose the system has a captured payment of 1,000,000 VND. Under the example policy, the maximum refundable amount for this obligation is 1,000,000 VND.

This lesson does not model chargebacks or adjustments that later alter the limit. If the product supports such cases, transition rules and commitment coordination must be added accordingly.

Let:

- `P`: allowed refund limit.
- `F`: total confirmed successfully refunded.
- `R`: total currently reserved for unsettled refunds.
- `q`: amount of a new refund request.

Invariant:

```text
P >= 0
F >= 0
R >= 0
F + R <= P

Remaining allocatable amount = P - F - R.

Allocate q only when:
  q > 0
  and q <= P - F - R.
```

If `F = 300,000` and `R = 500,000`, only 200,000 VND remains available to allocate. A request must not compare `q` only against `P` or `P - F` while ignoring incomplete commitments.

### 3.1. Why can a check at the start of a service still fail?

```text
Initially: P = 1,000,000, F = 0, R = 0.

T1 reads 1,000,000 remaining; requests refund of 600,000.
T2 reads 1,000,000 remaining; requests refund of 600,000.

T1 passes check and dispatches refund.
T2 passes check and dispatches refund.

Total external effect can be 1,200,000.
```

Each individual comparison can be true on the data it read. What is missing is an atomic mechanism to claim the right to use the remaining capacity.

### 3.2. Reserving is a business state change

When admitting a new request, `R` increases before the external effect executes. Upon successful refund:

```text
R := R - q
F := F + q
```

The sum `F + R` stays constant during successful settlement. If it is established with certainty that no external effect occurred and none can occur, the reservation may be released per contract.

A timeout alone is not sufficient to release a reservation. If the provider processed the request but the response was lost, returning `R` early lets another request consume the same budget.

## 4. Choosing enforcement points by ownership and control

One way to choose enforcement points is to ask sequentially:

1. Which component holds the authoritative data to decide?
2. Which component has the authority to block or commit the effect?
3. Do all paths producing the effect actually go through that point?
4. What mechanism holds the condition from check time to use time?
5. If another component writes the same data, does the rule still hold?

For the refund limit, a place that only knows the incoming request without knowing active reservations cannot make a complete decision alone. A service reading a lagged replica also should not treat read values as final grounds to claim hard budget.

Conversely, a database can enforce arithmetic relations, but it cannot automatically know whether an external account has valid intent or permission under application policy unless that information is supplied and enforced at the proper boundary.

### 4.1. A responsibility map

| Place | Suitable role | Limitations |
| --- | --- | --- |
| UI | Guidance, preventing accidental actions, displaying status | Not a security boundary against controllable clients |
| API boundary | Authentication, structural validation, input bounds, building context | Does not solve concurrency or cover all write paths by itself |
| Application service | Object-level authorization, orchestrating decisions and transactions | Must ensure other paths cannot bypass it |
| Domain model or domain service | Expressing guards, state transitions, and business rules | Does not lock storage or block out-of-model SQL by itself |
| Repository or write commands | Conditional updates, versioning, and data scoping | Does not replace full principal policy |
| Database | Durable constraints and atomicity within supported scope | Does not automatically cover external effects or all dynamic policies |
| Workers and effect sinks | Verifying execution authority, deduplication, and outcomes | Must not treat every message as an already-authorized decision |

You do not need to duplicate every rule at every layer. You need clear division of responsibilities, a primary decision point, and appropriate supporting guarantees.

## 5. API boundary: build context, do not accept authority from payload

A refund request may contain payment ID, amount, currency, and operation key. Those values are proposals or identifiers sent by the client.

The server must:

- Derive identity from the authenticated context.
- Verify the active organization the account is permitted to represent.
- Normalize amounts and validate currency units.
- Restrict which fields clients are allowed to set.
- Never accept `approvedBy`, `role`, or `skipLimit` as proof of authority.
- Route the command through the execution path that preserves the relevant invariants.

Validating positive amounts here is useful. Yet a request having a properly typed amount proves neither remaining budget nor that the caller is authorized to refund that payment.

If the product supports administrative exceptions, exceptions must have their own authorization source and scope. A boolean field in the payload is not an exception decision.

### 5.1. Service identities also require scope

A worker may use its own credentials, yet it must still execute only commands granted for the corresponding organization and object.

Database or broker access belonging to a worker does not automatically become business authority to refund any payment. You must preserve the initiating principal or source, the executing service, and the authorization basis of the job.

## 6. Application service and domain: context-aware decisions

An application service is typically well suited to coordinate conditions:

```text
Principal is authorized to request a refund for this payment.
Payment belongs to the right organization and scope.
Obligation is in a state permitted by policy.
If refund approval is required, the decision still applies.
Amount and currency are semantically valid.
Operation has not yet executed or is recognized as a replay.
Budget is reserved via an atomic mechanism.
```

The domain model can express state transitions such as:

```text
REQUESTED → RESERVED → SUBMITTING → SUCCEEDED
                              ↘ UNKNOWN
                              ↘ FAILED_FINAL
```

State names need clear semantics. `FAILED_FINAL` in the example must have evidence that the corresponding execution can no longer produce an effect, per integration protocol and proof; a bare network error does not meet that requirement.

### 6.1. Domain guards do not automatically protect shared data

A method `payment.canRefund(q)` helps express the rule. If the entity is loaded from stale data without write coordination, two instances can both permit exceeding the total.

You must connect domain rules to a write point with suitable concurrency guarantees: locking the relevant records, optimistic locking, conditional updates, or an equivalent mechanism.

### 6.2. Permission checks also have an effective timing

If permissions or approvals can change concurrently, define up to what point the decision uses current permissions, or use an issued execution capability with its own scope.

If revocation must take effect before admitting new commitments, authorization data and commitment allocation must be coordinated under that contract. Reading permissions before the transaction and ignoring subsequent changes does not satisfy that requirement by itself.

## 7. Repository and database: enforcing limits at write time

For the refund example, you can maintain a balance record per payment and organization. Monetary values are stored in the smallest integer unit defined by the application for that currency.

Simplified schema example:

```sql
CREATE TABLE payment_refund_balance (
    tenant_id       VARCHAR(64) NOT NULL,
    payment_id      VARCHAR(64) NOT NULL,
    currency        VARCHAR(3)  NOT NULL,
    captured_minor  BIGINT      NOT NULL,
    refunded_minor  BIGINT      NOT NULL,
    reserved_minor  BIGINT      NOT NULL,

    PRIMARY KEY (tenant_id, payment_id),

    CHECK (captured_minor >= 0),
    CHECK (refunded_minor >= 0),
    CHECK (reserved_minor >= 0),
    CHECK (refunded_minor <= captured_minor),
    CHECK (reserved_minor <= captured_minor - refunded_minor)
);
```

In this simple model, `captured_minor` is the refund limit granted from confirmed capture. Currency conversion rules, balance initialization, and limit adjustments must be governed on authoritative paths.

Required columns have `NOT NULL` so missing values do not distort condition evaluation. Numeric types and input bounds must be large enough to avoid arithmetic overflow.

### 7.1. Conditional update as the budget allocation point

```sql
UPDATE payment_refund_balance
SET reserved_minor = reserved_minor + :amountMinor
WHERE tenant_id = :trustedTenantId
  AND payment_id = :paymentId
  AND currency = :validatedCurrency
  AND :amountMinor > 0
  AND :amountMinor <= captured_minor - refunded_minor - reserved_minor;
```

The application may consider the reservation acquired only when the affected row count matches the contract. Zero updated rows may mean insufficient balance, wrong scope, or currency mismatch; do not proceed to send the refund as if allocated.

This update aims to combine the allocation decision and reservation increment into a single conditional operation. Verify the concurrency semantics of the database engine and actual configuration used.

`CHECK` constraints are supporting guarantees on stored state, not a substitute for checking write results. Constraint violation errors must also be handled properly so transactions do not leave partial changes behind.

### 7.2. This SQL does not prove all business authorization

The statement knows the organization, payment, currency, and balance. It does not inherently know whether the caller has permission to refund, whether an approval decision is valid, or whether an exception applies.

Those conditions must be enforced where the relevant information exists. If refund eligibility state can change concurrently, include it in locking, write conditions, or an appropriate versioning protocol.

An invariant often requires coordination across multiple points, while keeping clear which part each point holds.

### 7.3. Referential integrity and uniqueness constraints

Beyond arithmetic relationships, you may also need:

- Unique keys for logical operations within a defined scope.
- Relationships linking reservations to the exact payment of the right organization.
- Ways to prevent a provider result from being applied twice.
- State or version constraints on related changes.

If object IDs are unique only within an organization, keys and foreign key relationships must preserve that scope. A foreign key pointing only to an unscoped ID may fail to express the business relationship you need to protect.

## 8. One transaction for a complete local commitment

Reserving successfully without creating a reservation record makes settlement hard. Creating a reservation without a durable message can leave the work stranded without execution.

An admission transaction can include:

```text
BEGIN
  Verify principal, target object, and business conditions.
  Detect duplicate operations within the proper scope.
  Reserve amount via conditional update.
  Create reservation bound to payment and operation.
  Store idempotency result per contract.
  Write outbox entry for work to execute.
  Write mandatory audit for the commitment.
COMMIT
```

### 8.1. Java service illustration

The snippet below illustrates coordination, not a complete refund integration. Repositories must participate in the same transaction; authenticated actor context and access scope must be verified server-side.

```java
@Transactional
public RefundAccepted reserveRefund(
        VerifiedActor actor,
        RefundCommand command) {

    RefundScope scope = policy.resolveRefundScope(
            actor, command.paymentId());

    PaymentView payment = payments.findInScope(
                    scope, command.paymentId())
            .orElseThrow(PaymentNotVisibleException::new);

    policy.requireRefundAllowed(actor, payment, command);

    var replay = idempotency.findAuthorizedReplay(
            actor, payment, command);
    if (replay.isPresent()) {
        return replay.get();
    }

    Money amount = moneyPolicy.validateFor(payment, command);

    int changed = balances.reserveIfAvailable(
            payment.tenantId(),
            payment.id(),
            amount.currency(),
            amount.minorUnits());

    if (changed != 1) {
        throw new RefundReservationRejectedException();
    }

    RefundReservation reservation = reservations.create(
            actor, payment, amount, command.operationKey());

    RefundAccepted result = RefundAccepted.from(reservation);
    idempotency.recordResult(actor, command, result);
    outbox.append(RefundRequested.from(reservation));
    audit.append(RefundReserved.from(actor, reservation));

    return result;
}
```

Contracts that must be implemented explicitly:

- Permissions and eligibility data are not used beyond their chosen validity boundary.
- Replay is bound to the exact principal or access scope, action, and payload.
- Two requests racing on the same key must be handled atomically, such as via unique constraints and proper conflict handling.
- If a duplicate key is detected after incrementing reserved amount, the losing transaction must roll back that increment.
- Any error requiring rollback must behave accordingly under the transaction configuration.
- The reserved amount is the exact amount of the reservation and permitted execution message.
- The reservation mechanism is not bypassed in a special branch within the same service.

Checking beforehand that a key does not exist before writing does not prevent race conditions on its own. Likewise, a transaction annotation does not by itself prove every repository shares the same data source and commit boundary.

### 8.2. Outbox protects dispatch, not external atomicity

The outbox stores the outbound message in the same transaction as the commitment. A publisher reads committed data and forwards it, retrying if the destination is temporarily down.

Messages can be redelivered. Workers and result recorders must still deduplicate using stable identifiers and appropriate state transitions.

A local transaction cannot roll back a refund already executed by the payment provider. That requires a separate model.

## 9. Effect execution point and result recording point

A valid reservation must translate into the exact authorized effect:

```text
Reservation for organization A, payment P, amount q, currency C
→ worker executes that exact obligation
→ provider confirms or outcome remains unknown
→ system settles that exact reservation.
```

The worker must not arbitrarily take a new amount from an externally influenced message, switch the payment, or treat every queued job as standing refund authority.

### 9.1. Enforcement point when calling the provider

Verify:

- The reservation exists and is in a state permitted to be claimed.
- Execution matches the exact obligation and parameters.
- Workload or command execution authority remains valid per policy.
- Claiming work and retries do not spawn an independent off-contract effect.
- Deduplication identifiers are used consistently with the provider where supported.

If provider credentials can be used by another path to refund without going through reservations, guarantees on the internal ledger do not cover that path. Credential scopes and effect-producing paths must be modeled completely.

### 9.2. Enforcement point at settlement

On confirmed success, transition the reservation to succeeded and update `R` and `F` consistently without reapplying on duplicate callbacks.

On final failure, release only the reservation slice allowed by contract. When outcome is unknown, keep representing the unknown state and reconcile rather than assuming failure.

Reservation status and balance updates must be coordinated atomically or via a protocol with equivalent guarantees. If two callbacks concurrently decrement `R`, counters can go negative or budget can be reallocated erroneously.

### 9.3. Do not release solely because a lease or timeout expired

An old worker may still be executing after losing connectivity. An expired lease signals processing ownership, not proof that the effect stopped.

You need work claiming, fencing out old owners, or verifying outcomes appropriately with the effect sink. Do not use a simple cleanup job to delete commitments before knowing whether money was refunded.

## 10. Covering every relevant mutation path

An enforcement point is undermined if another path creates the same effect without passing through it or maintaining equivalent conditions.

Paths to inventory:

| Path | Risk to examine |
| --- | --- |
| Public API | Bypassing UI, altering payload, calling directly |
| Staff interface | Higher privileges yet still bound by financial limits |
| Batch or import | Partial validation then bulk updating multiple objects |
| Internal consumer | Trusting messages without verifying source and scope |
| Retry tools | Creating a new operation instead of continuing the same obligation |
| Operational scripts | Direct writes corrupting the reservation ledger |
| Migrations or data repair tasks | Updating states without preserving arithmetic relations |
| Partner integrations | Using broad credentials to create effects outside standard flows |

A shared library helps reuse rules but does not force every writer to call it. A domain model with only private setters does not stop a SQL script with direct write privileges.

You can narrow write privileges, route sensitive operations through a data-owning service or controlled storage interface, and combine with proper data constraints. Choose according to architecture and real privileges.

Guarantees always depend on principals able to modify data or enforcement mechanisms. If an account can alter balances, reservations, and constraints alike, treat that privilege as a distinct administrative boundary.

## 11. Applying the principles to other invariants

| Invariant | Primary decision point to consider | Supporting guarantees |
| --- | --- | --- |
| Read only authorized objects | Query scoping and server-side authorization decision | Projections, caches, and scoped file download checks |
| Do not leak internal fields | Output construction for the specific principal | Explicit DTOs or field allowlists, export controls |
| No payment before approval | Point issuing authoritative intent or commitment | State guards, content snapshots, and outbox |
| Price not decided by client | Point locking authoritative terms | Price source, versioning, and checks on all edit paths |
| No duplicate obligation processing | Point acquiring execution right and business state | Unique constraints, idempotency, deduplicating consumers |
| Do not exceed quota | Point allocating budget slice or slot | Reservations, atomic counters, and release lifecycle |
| Changes leave an audit trail | Transaction or protocol coupling change to audit | Protected audit store and durable forwarding |

For confidentiality, the enforcement point is not only at database read time. If an authorized response is cached and served to someone else, data still leaks. Similarly, exports and file downloads are new disclosure points needing matching policies.

For approvals, checking `approvedRevision == currentRevision` is meaningful only if every material content change increments the revision per protocol and the decision record has a trusted source. The comparison cannot be considered sufficient if underlying data can be modified outside the model.

## 12. Choices that render enforcement points ineffective

### 12.1. Checking far from the effect without retaining evidence or version

Decisions based on a stale read may no longer hold at write time. Bind them to effective data or authority, detect changes, or coordinate access rights.

### 12.2. Relying solely on cache for hard limits

Caches can help display or reduce load. If instances allocate budget from stale data without coordination, total commitments can exceed the limit.

A design allowing bounded overrun can suit soft quotas. Do not describe it as a hard invariant if the contract does not provide that guarantee.

### 12.3. Duplicating the same check in multiple places

Three layers comparing a client-controlled field do not create three sources of authority. Multiple versions of logic also easily drift when policy changes.

Maintain a consistent way to define and test rules while using distinct layers for clear roles like input bounds, domain guards, and storage constraints.

### 12.4. Treating a transaction as the answer to every race

Transactions provide guarantees according to their scope and configuration. A read-then-write transaction can still fail to preserve a shared total without necessary coordination.

Identify contended resources, isolation level, update conditions, or lock scope; do not merely verify that a method has an annotation.

### 12.5. Letting exceptions bypass all rules

An administrator may be allowed to raise a limit through a workflow, yet should not accidentally write arbitrary states that break ledger consistency.

Exceptions must be modeled as actions with permissions, scope, rationale, and audit trail. If modifying a limit that already has commitments, handle already-allocated amounts per policy instead of wiping usage.

## 13. Testing right where rules can be broken

Test suites should prove guarantees at each point and across the whole chain.

| Scenario | Property to verify |
| --- | --- |
| Valid request | Exactly one reservation with matching amount and scope |
| Wrong organization or object | No out-of-scope data leaked or modified |
| Negative, missing, or wrong-unit amount | Does not increase budget or distort arithmetic |
| Two 600,000 requests on remaining limit 1,000,000 | Total reserved and refunded does not exceed limit |
| Multiple instances | Does not rely on single-process in-memory locks |
| Failure after incrementing reservation | Transaction rolls back increment if reservation is not committed |
| Two requests with same key | No two commitments for the same operation per contract |
| Changing keys | Does not exceed limit or create effects violating the obligation |
| Outbox not yet dispatched | Commitment is durable and can continue after recovery |
| Worker receives duplicate message | Does not execute an additional independent effect |
| Duplicate callback | Does not increment `F` or decrement `R` twice |
| Timeout after provider may have processed | Does not release reservation merely due to missing response |
| Concurrent permission or condition change | Behavior matches the specified decision boundary |
| Permitted batch, admin, and scripts | Paths preserve invariant or are bound by appropriate privilege controls |
| Direct violating write using restricted test account | Storage constraints block states they are responsible for protecting |

Unit tests fit guards, arithmetic, and state machines. Integration tests are needed for database constraints, transactions, contention, and repositories. Boundary tests at APIs or consumers must verify identity, field mapping, and actual paths.

Concurrency tests must coordinate threads to create contention, rather than calling twice sequentially. Mock repositories typically do not reproduce database locking or conditional update guarantees.

Do not inspect only error codes. Inspect committed state, balances, reservations, outbox, and effects at mocked components or provider test environments.

## 14. Maintaining enforcement points as the system evolves

An invariant enforced today can lose effectiveness when adding writers, splitting services, or changing policy.

Changes to review:

- A new API updating the same data.
- Moving logic into workers or batch jobs.
- Splitting a single database into multiple stores.
- Using caches or replicas for decisions previously made from the authoritative source.
- Adding partial refunds, multiple currencies, or multiple providers.
- Changing how permissions are revoked or approvals take effect.
- Running multiple application versions concurrently during deployment.

If the new version enforces the rule while an older version still has write access using the old behavior, gaps can appear. Transition plans must maintain compatibility and required guarantees across coexisting writers.

Reconciliation jobs may detect balance drift against the reservation ledger. Repairs must also coordinate with in-flight changes, use authoritative sources, and leave audit trails; do not recalculate and overwrite while new transactions are running.

Observing rejections, constraint failures, long-lived reservations, and ledger mismatches helps uncover issues. These signals aid operations; they do not replace proactive enforcement points.

## 15. Documenting the contract for each enforcement point

A concise profile can include:

| Field | Refund limit example |
| --- | --- |
| Invariant | `F + R <= P` per payment and organization |
| Authoritative source | Balances and reservations managed in the designated store |
| Commitment allocation point | Conditional reservation update in the admission transaction |
| Non-arithmetic conditions | Object authorization, state, currency, and approval if required |
| Supporting protection points | Data constraints, operation identity, consumer, and settlement |
| Required paths | API, staff tools, batch, workers, and authorized tools |
| When ineligible | Do not grant commitment; partial changes roll back per contract |
| When external outcome is unknown | Retain state and necessary reservation for reconciliation |
| Evidence | Contention, rollback, retry, and effect-verification tests |
| Trusted assumptions | Capture source, data write permissions, and effect execution sink |

For a new rule, you can follow this sequence:

1. State the condition, scope, and timing when it must hold.
2. Identify authoritative data and principals.
3. Inventory all paths that can cause relevant mutations or disclosures.
4. Choose where effects can be blocked or granted.
5. Coordinate checks and writes with appropriate mechanisms.
6. Add constraints and controls at necessary boundaries.
7. Model retries, failures, revocations, and unknown outcomes.
8. Test right where the guarantees can be broken.

An invariant is enforced when relevant paths cannot produce off-contract states or effects within the chosen assumption scope. Choosing the right enforcement points connects business rules to the permissions, data, and atomic mechanisms that genuinely protect them.
