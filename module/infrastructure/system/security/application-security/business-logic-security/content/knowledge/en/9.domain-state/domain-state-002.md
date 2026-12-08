# Initial Domain State

A newly created order can start with `status = DRAFT` and still be unsafe if `approved = true` is accepted from the request, the owner belongs to a different tenant, or a payment event is published immediately upon saving. Conversely, a draft order without line items is not necessarily invalid data if the product allows composing content step by step.

**Initial domain state** is the first business state the system accepts for an object in a specific creation flow. It encompasses identity, relationships, data, authority, and initial side effects—not just an enum value.

Within the **Domain State** chapter, this lesson focuses on establishing a valid and secure initial state. The goal is to uphold business invariants from the moment of creation, prevent self-assigned state or authority, and properly handle transactions, idempotency, background jobs, and data rehydration flows.

## 1. Initial State Is the Starting Point for Guarantees

For an order, initial business state may include:

- Identifiers of the order and tenant.
- Creator, owner, or buyer.
- Workflow state.
- Content, revision, and pricing source.
- Active approval decision, if any.
- Related payment obligations or intents.
- Resource reservations currently held.
- Timestamps and creation source.
- Events or jobs permitted to originate from creation.

A rule like "only pay for approved content" depends on new objects never gaining approval authority from client-supplied data.

This idea can be expressed in two parts:

```text
Creation step:
  Initial state S0 must satisfy all invariants applicable to it.

Subsequent steps:
  From a valid state,
  every permitted action must preserve the relevant invariants.
```

This is the basis for reasoning about lifecycle safety. If the initial state is already invalid, having guards on subsequent transition methods will not automatically undo all consequences.

The scope of such reasoning still depends on all creation paths, write paths, and assumptions examined. A valid constructor does not prove that an import script or another writer also respects the rules.

## 2. Distinguishing Non-Existence, Uninitialized State, and Valid Initial State

| Situation | Meaning | Required Handling |
|---|---|---|
| Object does not exist | No corresponding business aggregate exists | Do not treat as eligible to execute actions |
| In-memory object under construction | May not yet be ready to publish or persist | Do not expose partial state outside the contract |
| Accepted initial state | Valid object exists at its starting stage | Allow only actions appropriate for that stage |
| Asynchronous initialization state | Some prerequisites await background work | Represent with a state carrying clear semantics and permissions |
| Unreadable data | Missing fields, unknown state, or incompatible schema | Do not default into a safe new object |

A `null` does not share one universal meaning across all fields. For example:

- `activeApprovalId = null` may mean there is no currently effective approval decision.
- `status = null` may be invalid data.
- `paymentResult = null` may fail to distinguish "not sent" from "sent with outcome unknown."

These meanings must be explicitly modeled. If an external side effect might already have occurred, do not reset the object to "not started" simply because a result has not arrived.

## 3. Running Example: Creating a Draft Order

Suppose an enterprise purchasing platform allows buyers to open a draft order and add content later.

Main workflow:

```text
DRAFT
→ PENDING_APPROVAL
→ APPROVED
→ PAYMENT_PENDING
→ PAID
```

Illustrative policy when creating a draft order:

1. The principal must be authorized to create orders in the current tenant.
2. Tenant and creator come from server-verified context.
3. The order starts in `DRAFT`.
4. The order receives an initial content revision per system convention.
5. No active approval decision exists yet.
6. No payment intent or payment side effect is created by opening a draft.
7. The currency is within the product's allowed scope.
8. Retries of the same creation operation do not produce duplicate orders per the idempotency contract.

An initial state might look like:

| Attribute | Illustrative Value | Meaning |
|---|---|---|
| `tenantId` | Verified tenant | Business scope of the order |
| `createdBy` | Acting principal | Server-recorded creator identity |
| `buyerId` | Policy-compliant buyer | Usually equals creator in normal flows |
| `status` | `DRAFT` | Content can still be edited |
| `contentRevision` | `1` | First revision by chosen convention |
| `items` | Empty list | Valid for draft-opening functionality |
| `total` | Value 0 with explicit currency | Sum of current content, not payment capture authority |
| `activeApprovalId` | None | No active decision yet |
| `paymentStage` | `NOT_STARTED` | Payment execution not yet initiated |
| `createdAt` | Server-recorded timestamp | Never use client time as authoritative |

The version numbers are conventions of the example. Technical versions managed by an ORM or database may differ from content revision; the two concepts must not be used interchangeably.

### 3.1. Zero Value Does Not Mean Obligations Are Fulfilled

An empty draft with total 0 does not mean it has been approved or is authorized for payment. Guards on later steps must still validate content and proper authority.

A product may legitimately support free orders. In that case, define explicitly how obligations are fulfilled and entitlements granted; do not infer from `total == 0` that all workflow steps may be skipped.

## 4. Choose Initial State by Business Semantics

Not every aggregate must begin in `DRAFT`. The initial state depends on the commitment made by the creation action.

| Object or Flow | Potentially Suitable Initial State | What Must Be Guaranteed |
|---|---|---|
| Open order for editing | `DRAFT` | No approval or payment authority created yet |
| Submit complete application immediately | `PENDING_APPROVAL` | All submission preconditions checked atomically per contract |
| Create account requiring verification | `PENDING_VERIFICATION` | No privileges reserved solely for verified accounts |
| Committed reservation | `RESERVED` | Resources have actually been allocated and held properly |
| Create asynchronous job | `QUEUED` | Job and required execution data are durably accepted |
| Multi-step initialization | `INITIALIZING` | Allow only actions appropriate while prerequisites are incomplete |

Choose state names that express established truth. If checks have not run or commitments have not been made, names like `APPROVED` or `RESERVED` can create false confidence in downstream components.

### 4.1. Multiple Creation Flows Need Separate Contracts

A product might support both "open draft" and "create and submit for approval." These are two distinct business commands with different preconditions and postconditions.

Never allow clients to pass an arbitrary `initialStatus` into a shared, unchecked write routine. The server must select the state according to the authorized flow and the conditions actually completed.

If a role may create orders on behalf of someone else, require permission in the right tenant and scope while preserving both actor and represented subject. Delegation to create does not imply permission to self-approve.

## 5. Writing Invariants for Newly Created State

| Code | Invariant in Draft Creation Flow | Risk If Missing |
|---|---|---|
| I0-1 | Order belongs to a tenant where the principal is authorized to create | Creating data or claiming resources in another tenant |
| I0-2 | Acting identity is recorded from authenticated source | Client claims to be an admin or approver |
| I0-3 | Initial state accurately reflects completed work | New order treated as already approved or paid |
| I0-4 | Initial data is valid for the draft stage | Unprocessable values propagate into later steps |
| I0-5 | No self-granted approval authority | Bypassing creator/approver separation |
| I0-6 | Resource commitments reflect actual side effects | Phantom holds, unearned entitlements, or unbacked debt |
| I0-7 | Creation and idempotency results stay consistent | One operation creates multiple orders or entitlements |
| I0-8 | Object is published only per committed contract | Consumers process an object that later rolls back |
| I0-9 | All normal creation paths enforce the same applicable rules | Batch jobs or workers create over-privileged states |

"Valid for draft stage" is not synonymous with "eligible to submit for approval." Different states allow different levels of data completeness.

For example, a draft may lack a shipping address, whereas upon submission for approval or execution release, the address and related terms must satisfy policy.

## 6. Client-Proposed Data vs. Server-Decided Data

A minimal draft-opening request might be:

```json
{
  "currency": "VND",
  "operationKey": "create-draft-771"
}
```

The server must still verify that the currency is supported and validate the operation key scope. Fields absent from the contract must never automatically become authoritative if a client attempts to inject them.

| Field | Potentially Suitable Handling |
|---|---|
| `tenantId` | Derived from or matched against verified scope |
| `createdBy` | Recorded from acting principal, never trusted from self-report |
| `buyerId` | Selectable only under delegation rights or valid relationship |
| `status` | Selected by server per business command |
| `approvedBy`, `activeApprovalId` | Never accepted as approval evidence in draft creation |
| `unitPrice`, `total` | Never used as authoritative price if only client-proposed |
| `createdAt` | Recorded authoritatively per server policy |
| `operationKey` | Bound to principal, action, scope, and relevant payload |

### 6.1. Avoid Mass Assignment into Entities

Binding an entire request directly onto an entity can cause sensitive fields to be populated unintentionally. Adding a new field to an entity can also inadvertently turn it into an accepted input.

Use explicit input contracts and intentional mapping. Depending on the API, unsupported fields may be rejected or ignored; what matters is that they never create authority or states violating the contract.

### 6.2. IDs Are Not Proof of Authorization

A server-generated ID identifies an object. Even if IDs are hard to guess, subsequent operations must still enforce object-level authorization.

Conversely, if an external business identifier is used for deduplication, preserve source and tenant scope. A client-supplied ID must never allow overwriting an existing object.

## 7. Initializing Through Factories with Explicit Contracts

A controlled factory or constructor centralizes initial state rules. Condensed Java example:

```java
public static Order openDraft(
        TenantId tenantId,
        UserId creatorId,
        CurrencyCode currency,
        Instant createdAt) {

    Objects.requireNonNull(tenantId);
    Objects.requireNonNull(creatorId);
    Objects.requireNonNull(currency);
    Objects.requireNonNull(createdAt);

    return new Order(
            OrderId.newId(),
            tenantId,
            creatorId,
            OrderStatus.DRAFT,
            1L,
            List.of(),
            Money.zero(currency),
            null,
            PaymentStage.NOT_STARTED,
            createdAt);
}
```

The example uses `null` for an absent approval reference per its internal contract. An application may use another type or accessor to represent absence more explicitly.

This factory expresses the chosen state, but it does not by itself verify that the caller has permission to create in that tenant. The orchestration layer must assemble authoritative inputs.

If a flow allows line items at creation time, the factory or corresponding command must validate content and calculate prices per policy. Never temporarily create an invalid state expecting a later call to fix it before anyone observes it.

### 7.1. Types Express Meaning but Do Not Create Security Boundaries by Themselves

Types such as `TenantId`, `UserId`, or `CreationScope` prevent mix-ups and express contracts. If they are constructed directly from client input without verification, type names do not make the data trustworthy.

### 7.2. Do Not Publish Objects Before They Are Ready

A builder or ORM may need to populate multiple fields. Ensure an object under construction is never placed into cache, emitted as an event, or returned externally as an accepted aggregate.

If an incomplete state must persist durably, model it as an explicit domain state with action restrictions rather than exposing an object with broken semantics.

## 8. Application Service: Authorization, Creation, and Transactions

A draft-opening flow may coordinate as follows:

```java
@Transactional
public OrderCreated createDraft(
        AuthenticatedActor actor,
        CreateDraftRequest request) {

    CreationScope scope = policy.requireCanCreateInCurrentTenant(actor);
    CurrencyCode currency = currencyPolicy.validateFor(
            scope.tenantId(), request.currency());

    var replay = idempotency.findAuthorizedReplay(
            actor, scope, request);
    if (replay.isPresent()) {
        return replay.get();
    }

    Order draft = Order.openDraft(
            scope.tenantId(),
            actor.userId(),
            currency,
            clock.instant());

    orders.insert(draft);

    OrderCreated result = OrderCreated.from(draft);
    idempotency.recordResult(actor, scope, request, result);
    audit.append(OrderDraftCreated.from(actor, draft));
    outbox.append(OrderDraftOpened.from(draft));

    return result;
}
```

This snippet illustrates a service contract, not a complete implementation. Repositories must participate in the appropriate transaction; errors requiring rollback must behave properly under application configuration.

Requirements underneath:

- `CreationScope` is constructed after checking permissions and tenant.
- Replay returns results only within matching scope and operation payload per contract.
- Two requests racing on the same key are handled atomically, not via read-then-write.
- Persisting the order, recording creation result, mandatory audit, and outbox stay consistent.
- Draft-creation messages must not be interpreted by consumers as approval decisions or payment requests.
- If creation consumes quotas or reserves resources, those must be coordinated with the real source and boundaries.

### 8.1. Child Relationships and Committed State

If a creation command includes an order, line items, and related data, define the command's atomicity.

An empty draft may be valid on its own, yet having a full-order creation command fail midway and silently return success with a line-item-less draft can violate the contract. Distinguish state validity from fulfilling the received command properly.

### 8.2. Initial Side Effects Do Not Have to Be Zero

A reservation workflow may begin by holding capacity; a job creation command may begin by consuming quota. That can be valid behavior if properly authorized and recorded.

In our draft-opening example, the contract creates no payment authority. If draft creation produces other effects such as consuming quota, those effects must be specified and controlled separately.

## 9. Idempotency and Concurrency at Creation Time

Two identical creation requests may arrive close together due to double clicks, timeouts, or client retries.

```text
Request A checks: operationKey does not exist yet.
Request B checks: operationKey does not exist yet.
A creates order 1.
B creates order 2.
```

If the contract states that the same operation must return the same result, checking existence before writing is insufficient. An atomic claim mechanism or uniqueness constraint within the proper scope is required.

Scope can be keyed by tenant, principal, and command type, paired with a fingerprint of meaningful parameters. Same key with different parameters must be detected per contract.

### 9.1. Rotating Keys Does Not Replace Quotas

A user may validly create multiple draft orders via distinct operations. Idempotency is not intended to block every case of identical payloads.

If you need to cap draft count or creation cost, enforce quotas and lifecycle limits. Never assume all requests with matching content are illegal duplicates, nor let changing an idempotency key grant one-time perks repeatedly.

### 9.2. Consumers and External Sources Can Redeliver Creation Commands

If an object is created from messages or integrations, external source and operation identifiers may be required to prevent duplicates.

Generating a new UUID on each processing attempt does not prevent duplicates; it merely generates distinct IDs. Uniqueness must attach to the source obligation or command the product treats as one operation.

### 9.3. Lost Responses Do Not Revert State to Non-Existent

An object may have committed even though the client never received the response. Clients or integrating systems need a contract-defined way to retrieve the result instead of always creating anew.

Audit logs may record multiple receipts, but the count of created objects and entitlements must reflect the actual accepted operation.

## 10. Defaults in Code and Database

Default values help reduce omissions, but they do not replace a creation contract.

### 10.1. Defaults in Classes

A field initializer setting `status = DRAFT` does not prove that objects deserialized from JSON, built via another constructor, rehydrated from storage, or updated via SQL follow the rules.

Inspect all actual creation paths and write access to sensitive fields. If a public constructor accepts arbitrary states, having a safe factory does not remove that path.

### 10.2. Defaults on Insert

A write path can explicitly specify initial values:

```sql
INSERT INTO orders (
    tenant_id,
    order_id,
    created_by,
    status,
    content_revision,
    total_minor,
    currency,
    active_approval_id,
    payment_stage
) VALUES (
    :trustedTenantId,
    :serverGeneratedOrderId,
    :authenticatedCreatorId,
    'DRAFT',
    1,
    0,
    :validatedCurrency,
    NULL,
    'NOT_STARTED'
);
```

Parameter names emphasize that data origins must be established server-side. Queries must be executed using proper parameter binding.

A `DEFAULT 'DRAFT'` serves only inserts relying on default semantics; it does not stop a writer from passing another value. Nor does it verify tenant permissions or approval provenance.

### 10.3. What Do Constraints Protect?

`NOT NULL` and domain check constraints block certain invalid states. Foreign keys and uniqueness constraints protect relationships, scopes, and duplicate prevention.

However, a `CHECK` permitting `DRAFT`, `APPROVED`, and `PAID` does not prove an initial insert is allowed to pick `PAID`. Conversely, constraining every row to always be `DRAFT` would block legitimate subsequent transitions.

Combine write permissions, controlled creation paths, and lifecycle-appropriate constraints. Never outsource all initialization rules to an enum value list.

## 11. Asynchronous Initialization Needs Clear Intermediate States

Some objects become ready only after provisioning external resources or completing multiple steps.

One model might be:

```mermaid
stateDiagram-v2
    [*] --> INITIALIZING: Accept request and minimal data
    INITIALIZING --> DRAFT: Draft prerequisites completed
    INITIALIZING --> CREATION_FAILED: Cannot complete per contract
    DRAFT --> PENDING_APPROVAL: Submit valid content
```

During `INITIALIZING`, specify:

- What information users may view.
- Whether editing, submitting, or triggering side effects is allowed.
- Which job is authorized to finalize initialization.
- Which conditions confirm success.
- How timeouts, retries, and unknown outcomes are handled.
- When held resources or quotas may be released.

Never treat `INITIALIZING` as a state where every action is allowed because "there is not enough data yet to check."

### 11.1. Timeouts Do Not Prove No Resource Was Created

If an external system may have provisioned a resource while the response was lost, retrying under a new obligation can create duplicates.

Correlate operation identifiers, query outcomes, and reconcile per protocol. Rolling back a local record does not undo external side effects.

### 11.2. Consumers Must Act Only on Event Meaning

`OrderDraftOpened` may trigger indexing or list updates. It is not proof authorizing shipment or payment capture.

Event names, payloads, and consumer contracts must distinguish an object's existence from having reached subsequent states.

## 12. Creating, Copying, Importing, and Rehydrating Are Distinct Operations

### 12.1. Copying to Create a New Order

When a user duplicates an old order, permitted content may be reused, but authority or history must not be copied as though the new object underwent the old decisions.

Explicitly decide:

- Which content fields are copied.
- Whether pricing must be recalculated or bound to a new quote.
- Identity, tenant, and creator of the new order.
- Initial revision and reference back to the source order.
- Stripping inapplicable approval, payment, and reservation references.

A new order with content identical to an approved order does not automatically inherit that decision unless policy grants such scope.

### 12.2. Importing Historical Data

Importing a historically paid order differs from creating a new order via draft creation. Data may need to retain its factual state, yet it requires provenance, import authorization, and appropriate evidence.

Never trust a `status=PAID` column in a file as payment confirmation. Without sufficient evidence, assign an appropriate state or reconciliation workflow instead of automatically marking it complete.

If an import is permitted to preserve historical states, prevent it from re-triggering side effects that already occurred, such as capturing funds or granting entitlements again.

### 12.3. Rehydrating Persisted Objects

When reading an `APPROVED` order from storage, never pass it through the draft-opening factory, resetting its state and erasing history. This is reconstructing an existing state, not creating a new business aggregate.

At the same time, rehydrated data must still be checked for readability and model consistency. Missing fields or unknown states must never be silently interpreted as a valid draft and used to overwrite history.

### 12.4. Cancelling, Reopening, and Recreating

Reopening a workflow may require a new processing round or revision. Do not reset benefit counters, quotas, or consumed decisions simply because the object returned to the start of a branch.

The start of a new round is not necessarily the start of all business obligations.

## 13. Abuse Scenarios Related to Initial State

| Scenario | Threatened Invariant | What to Verify |
|---|---|---|
| Sending `status=APPROVED` on creation | No self-granted approval authority | State and decisions are established server-side |
| Sending another creator or tenant | Object-level authorization and attribution | Principal provenance and creation scope |
| Sending a lower total amount | Authoritative pricing source | Draft flow and terms-locking step |
| Creating an empty draft then calling payment | No skipping steps via defaults | Content, approval, and intent guards |
| Copying an old order's approval | Decisions bind to the right object | Decision scope and provenance |
| Importing completed status | Outcomes require evidence | Import privileges and reconciliation mechanism |
| Multiple retries after lost response | One operation creates at most one object | Idempotency and transactions |
| Recreating after deletion to claim perks | Entitlements belong to subject and lifecycle | Usage history and quota scope |
| Worker creates directly with broad privileges | No privilege escalation via background jobs | Command provenance and factory/rules |
| Defaulting missing data to pass checks | Do not turn unknown into permitted | Missing-data semantics and error states |
| Publishing events before commit | Consumers never trust uncommitted objects | Persistence and forwarding protocol |
| Rehydrating as a new object | Do not lose history or replay effects | Separate creation from rehydration |

These rows are scenarios to verify during testing. They do not by themselves imply that a given application is vulnerable.

## 14. Testing Creation Contracts and First Actions

Verifying that a getter returns `DRAFT` is helpful but insufficient. You must prove the initial state cannot trigger side effects it lacks authority for.

| Scenario | Observable Outcome |
|---|---|
| Authorized user opens draft | Object created with correct tenant, principal, and state |
| Account lacks creation permission | No partial object or side effect outside contract |
| Payload self-assigns state, role, or approval | No authority granted from self-asserted input |
| Unsupported currency | No ambiguous monetary state persisted |
| Empty draft | Valid if policy permits, yet cannot be paid directly |
| Submitting for approval missing required fields | No transition before prerequisites are met |
| Invoking payment immediately after creation | No unauthorized payment intent or capture call |
| Two requests race on same key | Single creation outcome per contract; no doubled perks |
| Same key with different payload | Conflict detected or handled per published contract |
| Error after insert before mandatory record write | Changes within same transaction roll back |
| Creation message redelivered | No second aggregate created for same source obligation |
| Asynchronous initialization incomplete | Actions requiring ready state remain blocked |
| Copying or importing | No unauthorized inheritance or replay of old side effects |
| Rehydrating from storage | Preserves existing state, history, and relationships |

An important scenario can be written as:

```text
Given:
  A valid buyer is authorized to open a draft order.
  The draft-opening flow grants no approval or payment authority.

When:
  The buyer creates a draft, even if the payload attempts to send approval fields.
  Then directly invokes the payment action.

Then:
  No valid approval decision is created from that payload.
  No unauthorized payment intent or capture effect occurs.
  Committed state and audit accurately reflect draft opening.
```

Unit tests suit factories and guards. Integration tests are needed for authorization, transactions, uniqueness constraints, and request mapping. Asynchronous flows also require testing consumers, retries, and event semantics.

Beyond responses, inspect committed records, external side effects, creation counts, and held resources. An API returning an error does not by itself prove no mutation occurred.

## 15. How to Design a Defensible Initial State

For an aggregate or creation flow, you can follow this sequence:

1. **Choose the creation command's semantics:** open draft, submit application, reserve capacity, or enqueue job.
2. **List initial data and relationships:** tenant, principal, content, revision, pricing, and resources.
3. **State invariants at publication or commit time.**
4. **Separate client-proposed fields from server-authoritative fields.**
5. **Design controlled factories and orchestration paths.**
6. **Keep mutations and mandatory evidence atomic within practical boundaries.**
7. **Define idempotency, quotas, and retry behavior.**
8. **Model intermediate states when asynchronous processing is needed.**
9. **Separate creation from copying, importing, and rehydration.**
10. **Test sensitive actions immediately after initialization.**

A concrete contract might state:

> The open-draft command creates an order only in a tenant the principal is authorized to represent. The order begins in DRAFT with valid content and currency for that stage, and with no active approval or payment intent. Authoritative fields are never taken from the payload. Retries of the same operation return the same result per contract, and subsequent actions must pass appropriate guards.

A secure initial state lays the foundation for the entire lifecycle. When initial data, permissions, commitments, and events accurately reflect what has been established, subsequent steps can rely on a clear starting point to preserve business rules.
