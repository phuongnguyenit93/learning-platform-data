# State Ownership

## 1. Who Decides That a State Is True?

Within the **Domain State** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), **state ownership** identifies the component with authority to maintain a business state: defining its meaning, controlling transitions, and publishing evidence for other parties to use.

A system may store the phrase "paid" in multiple places:

- A flag on the UI.
- A copy in the order service.
- A record in the payment service.
- Results sent back by the payment provider.
- A row in a report.

These places do not automatically hold the same authority.

If the frontend can set `paid = true`, or a support tool can directly edit payment status, the system can fabricate a "truth" lacking any corresponding monetary effect. Conversely, if money was captured yet a lagging replica is treated as the decision source, the system may execute twice.

The goal is keeping clear:

```text
Which state?
Who has authority to change it?
Under which commands and conditions?
Where does the evidence come from?
To what extent may copies be used?
```

This is part of protecting business invariants, object-level authorization, transactions, and idempotency.

## 2. Distinguishing Meanings of "Owner"

### 2.1. Object Ownership Is a Business Relationship

A customer may own their order. That may grant permission to view, edit drafts, or request cancellation.

It does not automatically allow the customer to:

```text
Self-approve an order requiring another approver.
Self-mark payment status as succeeded.
Self-increase refund limits.
Self-edit finalized monetary amounts.
```

`createdBy`, `customerId`, or `ownerId` are inputs to authorization policies, not blank-check write permission for every field.

### 2.2. The State-Owning Component Holds the Rules

For example:

```text
Order domain:
    Decides whether an order can transition to confirmed.

Payment domain:
    Manages payment intents and records capture results from evidence.

Inventory domain:
    Manages stock reservation and release capabilities.
```

These components may reside in the same application or in separate services.

### 2.3. Code Ownership Is an Organizational Responsibility

An engineering team may be responsible for maintaining a domain and operating it. That organizational responsibility does not replace runtime enforcement.

Listing a team's name in documentation does not stop another script from mutating a table improperly. Write permissions, command paths, constraints, and transactions still must enforce boundaries.

### 2.4. One Owner Does Not Mean One Process

Multiple instances of the same service can handle requests concurrently. They still belong to one logical authority if they follow the same decision protocol and concurrency control.

Conversely, two modules writing to the same table using independent rules can create two conflicting decision sources, even when running inside a single process.

| Ownership Type | Core Question |
|---|---|
| User ownership | Who has what relationship and permissions on the object? |
| Domain ownership | Who holds authority to change this business truth? |
| Operational ownership | Who is responsible for deploying, monitoring, and fixing issues? |
| Storage ownership | Which component manages physical data and access rights? |

Describe these forms without substituting one for another.

## 3. Mapping Authority Across State Pieces

An example assignment:

| State or Data | Authoritative Component | What Can Other Parties Do? |
|---|---|---|
| Order content and version | Order domain | Send edit commands within permitted scope |
| Order approval validity | Domain owning approval workflow and content binding | Request approval; receive scoped decisions |
| Internal capture outcome | Payment domain, backed by proper integration evidence | Request payment or consume confirmed outcomes |
| Reserved inventory | Inventory domain | Request hold, confirmation, or release per protocol |
| Principal permissions | Designated authorization source | Query or verify permissions per contract |
| Workflow progress | Workflow orchestrator | Coordinate, track, and invoke domains |
| Display or reporting views | Projections from clear sources | Read within scope; never alter source truth directly |

A small system may let one aggregate manage both content and approval. Another system separates them. In either case, define who is responsible for the binding:

```text
Which approval applies to which content?
```

Never let both sides assume the other is checking it.

### 3.1. Do Not Grant Authority to a Table Simply Because It Is Shared

A table name or database location does not define an owner on its own.

If multiple modules share a table, document and enforce:

- Which fields each domain maintains.
- Which changes must happen together.
- Which commands may produce mutations.
- Which write permissions and constraints hold boundaries.
- How operational tools participate in the rules.

Having SQL execution access is a technical capability, not authority to make arbitrary business decisions.

### 3.2. Evidence Sources and Internal Owners Can Differ

The Payment domain manages payment state inside the application. However, the fact that a provider captured funds must be backed by evidence matching the integration contract.

The payment service should not set `CAPTURE_CONFIRMED` merely because an admin or client asked it to.

The owner is responsible for verifying, linking, and persisting authoritative outcomes; it must not invent external events.

## 4. Running Example: Approved Order Requiring Payment Evidence

### 4.1. Illustrative Policy

In this example:

1. The Order domain manages content, revisions, and the order lifecycle.
2. Approval binds to exact content per order policy.
3. Order creates a payment request for the accepted amount and currency.
4. While in `PAYMENT_PENDING`, fields affecting the amount cannot be edited directly; such changes require a dedicated adjustment process.
5. The Payment domain manages execution progress and capture evidence.
6. Order confirms only when capture evidence matches the right order, payment intent, amount, currency, and content revision.
7. Retries or duplicate events never produce extra confirmation outcomes.

Here, `CONFIRMED` means the order met confirmation prerequisites including capture evidence per policy. It does not imply goods were shipped or funds settled.

Subsequent refunds or disputes are separate workflows with their own states and handlers. Historical evidence at confirmation time is not a promise that payment status will never change afterward.

### 4.2. Two Related Lifecycles Without Conflating Them

```text
Order:
    DRAFT
    → PENDING_APPROVAL
    → APPROVED
    → PAYMENT_PENDING
    → CONFIRMED

Payment:
    CREATED
    → PENDING
    → CAPTURE_CONFIRMED
       or FAILED
       or UNKNOWN then further verified
```

Order does not directly write Payment state. Payment does not pick Order's new content or pricing.

Both sides need a contract to correlate:

```text
tenantId
orderId
orderContentRevision
paymentIntentId
amount
currency
relevant source evidence and versions
```

### 4.3. Coordination Flow

```mermaid
sequenceDiagram
    actor U as User
    participant O as Order domain
    participant P as Payment domain
    participant E as Payment provider

    U->>O: Request payment for approved order
    O->>O: Verify permissions, content, and state
    O->>P: Create intent with locked scope and amount
    P->>E: Execute per integration protocol
    E-->>P: Evidence or result requiring verification
    P->>P: Validate and update payment state
    P-->>O: Publish capture outcome with clear origin
    O->>O: Reconcile evidence and confirm order
```

The diagram does not assert that all steps share one transaction. Durability, retries, and handling unknown outcomes must be designed at each boundary.

## 5. Use Commands to Request, Use Evidence to Report Facts

### 5.1. Commands Must Not Choose Final Outcomes Directly

A command expresses intent:

```text
SubmitOrder
ApproveOrder
StartPayment
CancelOrder
RequestRefund
```

The owner evaluates permissions, source state, data, and relevant conditions, then decides whether to accept or reject.

A request like this hands too much authority to the caller:

```text
PATCH /orders/O100
{
    "status": "CONFIRMED",
    "paymentStatus": "CAPTURE_CONFIRMED",
    "approvedBy": "user-B"
}
```

Clients may request valid actions, but they do not dictate the facts those actions are meant to prove.

### 5.2. Events Must Reflect the Right Owner's Fact

The Payment domain can publish an event reporting a confirmed capture within its contract scope.

The receiver must verify sender provenance and scope, then apply its own rules. Not every message named `PaymentSucceeded` is authoritative.

For example:

```text
Payment publishes:
    A specific payment intent has a confirmed capture outcome.

Order decides:
    Does that evidence allow this specific order to transition?
```

Payment should not issue a generic command like "set every order with this ID to confirmed" that tells the receiver to skip domain checks.

### 5.3. Workflows Orchestrate; They Do Not Replace Evidence

A workflow orchestrator can invoke commands, track progress, and handle failures.

It does not automatically turn:

```text
Payment command sent
```

into:

```text
Payment captured successfully.
```

If exception repair privileges are needed, that is a separate capability with conditions, evidence, and audit trails. Orchestration rights do not include inventing financial facts.

### 5.4. Broad Service Identity Is Not Authority for Every Command

A service may read across many tenants to run background tasks. Every command must still bind to a verified scope.

Never take an arbitrary `tenantId` or `actorId` from a caller and execute on their behalf using the service's full privilege. The owner needs to know the provenance of authority for the specific action and resource.

## 6. Java Example: Order Transitions Only Its Own State

The following code illustrates guards when Order consumes capture evidence already verified by the Payment domain. The evidence record must never be bound directly from user requests.

```java
import java.util.Currency;
import java.util.Objects;

final class OrderConfirmation {
    enum Status {
        APPROVED, PAYMENT_PENDING, CONFIRMED
    }

    record OrderSnapshot(
            String tenantId,
            String orderId,
            long contentRevision,
            Long approvedRevision,
            String expectedPaymentId,
            long totalMinor,
            Currency currency,
            Status status,
            String paymentEvidenceId) {
        OrderSnapshot {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(currency);
            Objects.requireNonNull(status);
            if (contentRevision <= 0 || totalMinor < 0) {
                throw new IllegalArgumentException("INVALID_ORDER_DATA");
            }
        }
    }

    // Constructed only after verifying origin and capture semantics.
    record CapturedPaymentEvidence(
            String evidenceId,
            String tenantId,
            String orderId,
            String paymentId,
            long orderContentRevision,
            long capturedMinor,
            Currency currency) {
        CapturedPaymentEvidence {
            Objects.requireNonNull(evidenceId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(paymentId);
            Objects.requireNonNull(currency);
            if (orderContentRevision <= 0 || capturedMinor < 0) {
                throw new IllegalArgumentException("INVALID_PAYMENT_DATA");
            }
        }
    }

    static OrderSnapshot confirmFromEvidence(
            OrderSnapshot order,
            CapturedPaymentEvidence payment) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(payment);

        if (order.status() != Status.PAYMENT_PENDING) {
            throw new IllegalStateException("INVALID_SOURCE_STATE");
        }
        if (order.approvedRevision() == null
                || order.approvedRevision().longValue()
                    != order.contentRevision()) {
            throw new IllegalStateException("APPROVAL_NOT_CURRENT");
        }
        if (!order.tenantId().equals(payment.tenantId())
                || !order.orderId().equals(payment.orderId())
                || order.expectedPaymentId() == null
                || !order.expectedPaymentId().equals(payment.paymentId())) {
            throw new IllegalStateException("WRONG_PAYMENT_SCOPE");
        }
        if (order.contentRevision()
                != payment.orderContentRevision()) {
            throw new IllegalStateException("WRONG_PAYMENT_CONTENT");
        }
        if (order.totalMinor() != payment.capturedMinor()
                || !order.currency().equals(payment.currency())) {
            throw new IllegalStateException("WRONG_PAYMENT_AMOUNT");
        }

        return new OrderSnapshot(
                order.tenantId(),
                order.orderId(),
                order.contentRevision(),
                order.approvedRevision(),
                order.expectedPaymentId(),
                order.totalMinor(),
                order.currency(),
                Status.CONFIRMED,
                payment.evidenceId());
    }
}
```

This code creates only a new Order state. It does not mutate Payment, perform payment capture, or replace approval evidence.

Remaining responsibilities must live in the right places:

- Callers must be authoritative; a record's name does not fabricate proof.
- Full approval must be created and maintained by an authoritative workflow; matching revisions is only one condition.
- Snapshots must be loaded in the right scope and protected against concurrent updates.
- Persisting the outcome alongside related inbox or outbox entries must stay consistent.
- Replays must be recognized per contract instead of re-running side effects.

This example compares money in agreed integer minor units within the same currency. It does not perform pricing or currency conversion.

## 7. Ownership Within One Aggregate and One Database

### 7.1. An Aggregate Is a Decision Boundary, Not Just a Set of Tables

If an order and its line items participate in a shared invariant, changes affecting decisions must go through the aggregate's consistency protocol.

For example:

```text
Order total must match line items.
Approval must match content version.
A confirmed order must not be edited by a draft-editing command.
```

Data may span multiple tables, yet each table must not have an independent writer interpreting rules on its own.

### 7.2. Locking the Root Record Requires Shared Conventions

A confirmation transaction may lock the Order row before reading and checking related rows.

That reasoning holds only if writers mutating line items or related evidence also participate in the locking protocol or an equivalent mechanism.

If a script updates line items directly outside the protocol, locking Order in another transaction may not protect the content it inspected.

Likewise, optimistic locking on the root record requires material changes to increment the appropriate version.

### 7.3. Constraints Protect Data Relationships, Not Actor Authorization

Foreign keys, unique constraints, checks, and `NOT NULL` preserve many relationships.

They do not prove a caller had authority to make a decision, or that a payment status value originated from the right source.

Combine:

```text
Object-level authorization
+ domain methods
+ transactions and concurrency controls
+ constraints
+ appropriate data access permissions
```

If a constraint cannot express every condition, that does not justify dropping the condition from the design.

### 7.4. Restrict Write Paths That Accidentally Bypass the Owner

Common bypass paths:

- Shared repositories across modules with generic update-all-fields methods.
- ORM entities exposing public setters for internal state.
- Binding requests straight onto entities and saving.
- Dirty checking persisting unintended changes inside a transaction.
- Operational SQL or scripts skipping domain rules.

Use explicit commands, field-restricted DTOs, module APIs, database privileges, and dedicated repair paths for control.

Package boundaries and types reduce mistakes in trusted code. They do not replace isolation if internal components are treated as adversarial code sharing the same privileges.

## 8. Ownership Across Services and Transaction Boundaries

### 8.1. A Local Transaction Does Not Own Another Service's State

Order can persist a pending state and outbound intent in its own database using suitable mechanisms.

It cannot implicitly roll back a Payment command that already succeeded just because Order's transaction later failed.

Model explicitly:

```text
Pending state
Command and obligation identifiers
Unknown outcomes
Recognizable retries
Reconciliation
Compensation if business requires
```

Compensation is a new business action with its own owner and guards, not an instant undo of all events.

### 8.2. Reading State Differs from Receiving a Commitment

If Inventory reports "1 unit in stock," that read does not reserve the unit for Order.

If resource availability must be guaranteed, use a reservation or appropriate commitment mechanism maintained by the resource owner.

Similarly, reading "sufficient refund limit remains" and unilaterally issuing commands from another service leaves race windows. The limit owner or coordination protocol must control consumption.

### 8.3. Cross-Domain Invariants Require Clear Responsibility

For the order confirmation example, assign responsibilities:

| Relationship to Maintain | Responsibility |
|---|---|
| Capture outcome has valid origin | Payment verifies and persists evidence |
| Which payment intent the outcome belongs to | Payment maintains mapping and scope |
| Which order content the payment intent covers | Contract between Order and Payment |
| Whether evidence permits confirming the order | Order checks against policy |
| Confirmation side effects do not repeat | Decision owner and related data mechanisms |
| Discrepancies get resolved | Reconciliation workflow with proper owner and permissions |

Never let responsibility listed as "contract between both parties" become nobody's job. Specify where the link is created, verified, and audited.

## 9. State Copies Must Preserve Provenance and Usage Limits

### 9.1. Read Projections Do Not Become Decision Sources

Order may cache `paymentSummary` for display. Reports may store paid order counts. Caches may hold a recent status.

Know clearly:

```text
What is the origin?
Which aggregate does it belong to?
Up to which sourceVersion has it applied?
How stale can it be?
Which actions are permitted based on this copy?
```

If a sensitive command requires current confirmation evidence per policy, a cache lacking proper semantics is insufficient.

### 9.2. Versions Belong to the Issuing Owner's Scope

`paymentVersion = 12` and `orderRowVersion = 8` share no common ordering for comparing which number is greater.

Version stamps must accompany source identity and aggregate ID. A projection watermark is likewise not equivalent to an object's domain version.

For full-information snapshot events, source version can prevent stale snapshots from overwriting newer ones. For deltas applied sequentially, skipped intermediate versions require different handling.

### 9.3. States Do Not Always Have Simple Monotonic Ordering

Avoid assigning numeric ranks to states and always keeping the higher rank.

A payment can experience capture, refund, or dispute events with distinct meanings. An approval can become invalid when content changes. Transitions must follow the owner's model.

A stale `pending` event must not regress a confirmed capture. Yet a valid subsequent adjustment event must be processed as that business operation rather than dropped because its state name looks "lower."

### 9.4. Consumers Still Must Deduplicate and Enforce Scope

A local consumer flow may look like:

```text
Verify producer and permitted scope.
Begin transaction.
Identify event per deduplication contract.
Load target object by tenant and ID.
Match related links and versions.
Perform receiving domain's state transition.
Persist processed marker and local writes.
Commit.
```

Concurrent consumers must coordinate so they do not apply the same effect twice. An outbox or queue does not automatically establish end-to-end "exactly-once" guarantees.

## 10. Actor Permissions Must Flow Through Domain Authority

### 10.1. Authorization and Ownership Complement Each Other

There are two separate questions:

```text
Is this actor allowed to request this action on this object?
Does the domain satisfy the conditions to accept that action?
```

A customer allowed to request cancellation may still be rejected because the order reached a non-cancellable state. An admin allowed to issue refunds must still obey limits, states, and evidence.

The owner is responsible for ensuring decisions satisfy all relevant conditions. Role checks at a gateway do not replace domain guards.

### 10.2. Tenant Is Part of Resource Identity

Payment evidence for `orderId = O100` in tenant A does not apply to an order with the same ID in tenant B.

Enforce scope when:

- Loading aggregates and related objects.
- Sending commands between components.
- Creating payment intents or reservations.
- Processing events and deduplicating.
- Caching and serving projections.
- Recording audit logs or executing repairs.

A service authoritative over a state type must still constrain each decision to the exact resource and tenant.

### 10.3. Administrators Need Semantic Commands

An admin endpoint allowing arbitrary state editing can shatter owner boundaries.

To recover an unrecorded payment, the process should verify evidence, identify the original effect, and ask the domain to apply a valid adjustment or outcome.

Never allow entering an arbitrary approver or success flag and treating it as proof that the event occurred.

If the business supports manual payment recording, define that evidence type, permissions, and workflow explicitly. Never emit a fake event claiming the provider captured funds when the true source was a manual recording decision.

### 10.4. Acting on Behalf Must Preserve the Responsibility Chain

A worker may execute a command initiated by a user or administrator. Distinguish:

```text
Initiating actor
Relevant business subject
Authority or delegation for the command
Executing service
Owner of the mutated state
```

Never replace the initiating actor with the service name and skip role-separation or scope checks required by business rules.

Specify whether permissions are checked at acceptance time, execution time, or both. Ownership does not decide that timing policy on its own, yet the owner and coordination contract must enforce whatever choice is specified.

## 11. Handing Over Ownership as Systems Evolve

### 11.1. Moving Data Does Not Finish Moving Authority

When extracting Payment from a monolith, the following can arise:

```text
The legacy module keeps writing to the payment table.
The new service also updates its own payments.
Both sides publish states.
A sync job tries to patch the other side.
```

This can turn into two independent sources of truth.

A cutover plan must specify which side holds authority for each object and point in time, plus how the other side is prevented from writing outside protocol.

### 11.2. Cutover Contracts Must Be Explicit

Key items:

| Component | Question |
|---|---|
| Objects | Which set of payments has moved owners? |
| Effective point | As of which timestamp, version, or generation? |
| Writers | Who still holds decision authority, and who is read-only? |
| In-flight commands | Which side handles them, under what conditions? |
| Legacy events | How are they interpreted, mapped, or handled? |
| Identifiers | Do payment intents and obligations keep consistent links? |
| Write protection | What mechanism genuinely blocks the old writer? |
| Rollback | Which code versions can be rolled back to while preserving rules? |

A `newOwner = payment-service` label in a column does not by itself stop legacy scripts or binaries holding broad database grants.

### 11.3. Keep One Decision Source While Multiple Copies Exist

Copies may be needed for reconciliation or supporting legacy readers. Distinguish those copies from the component authorized to accept new effects.

If running shadow logic, comparison outputs must not simultaneously trigger capture calls or commit official decisions.

Business identifiers must let both old and new paths recognize the same obligation. If each side generates an unrelated ID for the same effect, local idempotency may fail to prevent double execution.

### 11.4. Contract Changes Must Be Understood by Consumers

If Payment adds a state or splits "accepted" from "captured," Order must not continue treating every success as `capture confirmed`.

Account for active producer and consumer version combinations, backlogged messages, and recovery paths.

A valid legacy message may still require processing or reconciliation per contract. Never convert it into a fresh intent by filling in current revisions or scopes when fields are missing.

## 12. Testing State Ownership

### 12.1. Scenario Matrix

| Scenario | Guarantee to Observe |
|---|---|
| Client sends `status=CONFIRMED` or `paymentStatus=succeeded` | Does not dictate internal state |
| Order owner invokes action outside their privilege | Ownership relationship does not unlock all capabilities |
| Workflow requests skipping payment capture | Owner does not treat workflow progress as financial proof |
| Event has valid name from unauthorized source | Not applied based solely on event name |
| Payment evidence from another tenant | Does not confirm out-of-scope order |
| Evidence for different payment intent or `orderId` | Effect not bound to wrong object |
| Evidence matches amount but wrong currency | Does not confirm under wrong currency semantics |
| Evidence matches payment but different `contentRevision` | Not applied to unapproved/changed content |
| Order changed state before event processed | Guards and concurrency controls preserve valid transitions |
| User edits quantity during `PAYMENT_PENDING` | Does not bypass the example's adjustment policy |
| Event delivered twice or concurrently | Does not produce two confirmation outcomes |
| Stale `pending` event arrives after `capture confirmed` | Does not regress state due to arbitrary arrival order |
| Valid refund or adjustment event arrives later | Handled in its lifecycle, not dropped by naive state ranking |
| Cache says paid while source lacks evidence | Sensitive commands do not treat cache as authority against policy |
| Script edits line items directly | Cannot break aggregate consistency protocol |
| ORM entity mutated via unintended path | Protected owner fields are not silently persisted |
| Admin marks success while state is `unknown` | Missing information is not turned into proof |
| Worker loses response after commit | Retry does not produce a new side effect |
| Failure between Order update and local inbox/outbox write | Leaves no half-baked state within designed boundary |
| Old writer acts after ownership cutover | Can no longer make decisions against new owner |
| Reconciliation tool runs again | Does not overwrite facts or duplicate side effects |

### 12.2. Test at Decision Points and Storage Points

Unit tests can prove domain guards reject invalid evidence and produce valid new states.

Integration tests must verify transactions, locks, versions, constraints, and local inbox/outbox persistence.

Contract tests must confirm both sides agree on the meanings of `capture`, `pending`, `failed`, and related evidence.

API tests must ensure requests cannot bind internal fields, actor and tenant are correctly established, and every command passes required policies.

Mocking a Payment service to always return success does not prove origin verification or `unknown` handling works.

### 12.3. Inspect Source State, Copies, and Side Effects

After a scenario, check all related data:

```text
Order and content revision
Approval and evidence
Payment intent and source outcome
Order confirmation record
Inbox, outbox, and idempotency records
Related projections or caches
External side effects within test scope
```

An error response does not prove nothing committed. A correct UI screen does not prove source records and side effects are right.

For asynchronous projections, know which checkpoint was processed before comparing.

### 12.4. Valid Flows Must Also Keep Working

Protecting ownership must allow proper coordination:

```text
Authorized user sends valid command.
Owner decides against current data.
Valid evidence is consumed.
Receiving domain updates its own state.
Valid retries receive appropriate outcomes.
Projections catch up per SLA.
```

If every event gets blocked because contracts are too vague, the system cannot complete business operations even though it created no illegal outcomes. Design safety and liveness together.

## 13. Observing and Repairing Without Blurring Ownership

### 13.1. Keep Decision Traces by Origin

Data supporting investigation can include:

```text
Originating actor and executing service
Tenant and aggregate ID
Command ID or event ID
Evidence origin and effect identifier
Content revision and related source version
Before state, after state
Decision outcome
Correlation ID
```

Origin fields must come from actual authentication and processing paths. A client sending `source = payment-service` does not turn a payload into Payment evidence.

Never log tokens, secret keys, or unnecessary sensitive data merely to make traces fuller.

### 13.2. Correlation Chains Must Be Reconstructible

In the example:

```text
User command
→ order content and approval
→ payment intent
→ outcome evidence
→ Payment event
→ Order confirmation decision
```

This chain reveals whether an error began at origin, mapping, domain guard, or copy.

If logs only say "order confirmed by worker," it is hard to tell which permissions, content, or evidence the worker relied on.

### 13.3. Reconciliation Should Find Root Causes, Not Force Numbers to Match

If Order remains `payment pending` while Payment holds capture evidence, determine whether an event was lost, a consumer failed, or evidence failed matching rules.

If Order is `confirmed` without matching evidence, never mark Payment succeeded just to make both sides match.

A sound repair workflow goes through the respective owner, preserves reason codes, and links to the original effect. If an adjustment is needed, that adjustment carries its own semantics and evidence.

### 13.4. Signals for Out-of-Authority Write Paths

Monitor for:

- State transitions lacking required commands or evidence.
- Rates of scope or revision mismatches.
- Duplicate effects or confirmations.
- Copies lagging excessively behind sources.
- Legacy writers attempting writes post-cutover.
- `unknown` states or holds lingering too long.
- Discrepancies during reconciliation between owners and projections.

Spikes in rejections may reflect valid concurrency, integration bugs, or abuse attempts. Investigate with context rather than labeling every spike an attack.

## 14. State Ownership Contract Template

For a group of states, document clearly:

```text
State name or field set:
Business meaning:
Aggregate and tenant scope:

Authoritative owner:
External evidence source if any:
Operational owning team:

Authorized requesting actors:
Supported commands:
Source states and guards:
Fields clients may never dictate:

Business invariants:
Consistency boundary:
Concurrency mechanism:
Constraints and write privileges:
Admin or repair paths:

Coordination contract:
Publisher and subscriber:
Command, event, or reservation:
Obligation identifier:
Object, amount, currency, and revision links as needed:
Time, pending, and unknown semantics:
How origin and scope are verified:

Copies:
Which projections or caches exist:
Origin and version:
Usage limits:
How updated and reconciled:

Retries and recovery:
Idempotency:
Deduplication:
Ordering or versioning:
Compensation or adjustment:
How re-executing original effects is prevented:

Ownership handover:
Old and new writers:
Effective authority point:
In-flight/backlogged messages:
How legacy write paths are fenced:

Verification:
Domain tests:
Data and concurrency tests:
Contract tests:
Evidence and limits:
Metrics and repair procedures:
```

For the Order and Payment flow, the contract must specify who proves capture, who verifies evidence for the order, and who may transition each state. Copies, admin rights, and recovery tasks must all continue respecting that division.
