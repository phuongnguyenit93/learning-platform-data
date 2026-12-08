# Authenticated customer actor

## 1. Being authenticated only answers part of the security question

In the **Actor Model** chapter of the **Business Logic Security** module, an **actor** is a subject that performs or initiates an action affecting business operations. An actor has an identity, relationships with objects, an operating scope, and conditions governing its permissions.

An **authenticated customer actor** is a customer whose identity the system has verified through an accepted mechanism. For example, a valid login session mapped to an internal account and an active customer profile within a specific tenant.

That does not yet prove the customer is allowed to:

- Read or modify any order that has a valid ID.
- Choose the payment price, paid status, or refund amount.
- Move their order to an arbitrary shipping state.
- Use ownership to bypass checks or approvals.
- Re-create the same benefit using multiple requests or different keys.

The goal of this lesson is to model the authenticated customer as a subject whose permissions are **bounded by object, action, and context**, while recognizing they may intentionally abuse the features they are permitted to use. This is the foundation for applying business invariants, state machines, transactions, and idempotency at the right boundaries.

After this lesson, you should be able to:

- Distinguish login identity, account, customer profile, and tenant.
- Build an actor context from trusted sources instead of trusting client-declared fields.
- Check permissions by object along with the business conditions of the action.
- Identify scenarios where even the legitimate owning customer can commit abuse.
- Design and test a self-service operation that prevents unintended privilege expansion.

## 2. Distinguishing identifiers in the customer model

A single `userId` string is often overloaded for many different concepts. This easily causes permissions to be inferred incorrectly.

| Concept | Meaning | What must not be automatically inferred |
| --- | --- | --- |
| Authenticated identity | Subject recognized by the authentication mechanism | All profiles with the same email belong to that subject |
| Internal account | Application's account record | The account has permissions across all tenants |
| Customer profile | Object used to own orders, carts, or business relationships | Anyone knowing the customer ID has authority to represent them |
| Tenant | Organizational boundary or data scope by design | The client can choose any tenant it wants |
| Session or credential | Means of authenticating a single call or working session | All permissions at issuance time remain valid indefinitely |
| Representation relationship | Authority to act on behalf of another subject within a specific scope | Authority to represent for all actions and all assets |

If using an external identity provider, mapping must rely on a stable identifier within the right provider scope. Do not automatically link two accounts solely because their emails match, without a sufficiently trustworthy linking flow.

Emails and phone numbers can change, be reassigned, or exist in multiple relationships. They are contact facts, not immutable proof of ownership for all historical transactions.

### 2.1. One person can have multiple customer contexts

For example, subject U1 has:

~~~text
Internal account: A1
Tenant T1: individual customer C42
Tenant T2: authorized buyer for corporate customer C88
~~~

U1 may be allowed to purchase for C88, but not change the refund destination account or manage corporate representatives. Selecting C88 as the context does not make U1 a full-authority owner.

The design needs to determine in what capacity the actor is acting. If the API allows selecting a tenant or customer profile, that choice is only a proposed input; the server must verify the relationship and action scope before constructing the effective actor context.

### 2.2. Separating the initiator from the represented subject

In tasks performed on behalf of a customer, at least the following should be recorded:

- Who actually initiated it?
- Which customer profile is being acted for?
- Where does the representation authority come from and which actions does it cover?
- Which service executes the downstream work?

A service account processing a message must not treat itself as the customer and inherit all permissions. Conversely, a customer must not pass an arbitrary `onBehalfOf` to borrow someone else's permissions.

For direct customer self-service, the model can be simpler. When adding representation or customer support, policies must be explicitly extended rather than removing ownership conditions just to make the new flow work.

## 3. Building an actor context from a trusted authentication boundary

An illustrative actor context:

~~~text
ActorContext
  subjectId
  accountId
  activeTenantId
  effectiveCustomerId
  sessionReference
  authenticationContext
  relationshipReference
~~~

These exact fields are not mandatory. The goal is to distinguish verified facts from request data.

### 3.1. Context construction flow

1. Authenticate the session or credential per the application's mechanism.
2. Determine the mapped identity and internal account.
3. Check account status according to the action's policy.
4. Verify access to the selected tenant.
5. Verify the relationship with the effective customer profile.
6. Provide the context to the business layer across a controlled boundary.

The client can send `orderId`, desired quantity, or cancellation reason. The client must not decide `authenticated=true`, `isOwner=true`, `role=MANAGER`, or the actor's monetary limits.

A readable token structure does not mean it has been verified. Extracting a claim from a string and using it as an identity must occur after full verification under an accepted mechanism, not merely after decoding data.

### 3.2. A trusted context does not mean every attribute stays fresh

Membership, account status, or representation relationships can change after a session is created. The design must specify which conditions are locked in and which must be re-checked.

For example:

- A spending-restricted account may still view history or submit support requests.
- Revoked representation authority should not continue allowing new orders just because the token has not expired.
- Sensitive actions may require fresher authentication context or additional confirmation per policy.

Do not use a blanket "logged-in account allows everything" or "restricted forbids all operations" branch in place of action-specific policies.

If permissions are cached, you must know how stale the data can be and the invalidation mechanism. When a mandatory condition requires current validity, stale data does not automatically become sufficient proof merely because it resides in a token or local cache.

### 3.3. Do not let HTTP mechanisms replace business authorization

A request with a valid session can still be a forged request or sent from an unintended flow. Protection appropriate to how the credential is carried is needed, such as request forgery protection for operations using session cookies.

However, even for requests intentionally sent by the customer themselves, all object-level permissions and business conditions must still be enforced. Channel protection does not replace checking what the customer is trying to do.

## 4. Describing permissions by action and object

A generic role such as `CUSTOMER` is usually only enough to open the gate to a group of features. It does not fully express business permissions.

| Object | Actions a customer may be permitted | Illustrative conditions |
| --- | --- | --- |
| Cart | View, add, or change quantity | Correct customer, correct tenant, product still available, valid quantity limits |
| Order | View details | Permitted viewing relationship, filtered to appropriate display data |
| Shipping address | Propose change | Correct order and before allowed processing milestone; may require recalculating shipping conditions |
| Payment | Initiate or retry per workflow | Correct order, server-locked price, permitted state, no duplicate effects |
| Order cancellation | Submit cancellation request | Correct object, valid state, and policy conditions |
| Return | Submit request for eligible line items | Correct line item relationship, returnable quantity remaining, within applicable terms |
| Refund | Track or request per flow | Cannot self-determine amount or perform approval reserved for another party |

The phrase "mine" must be translated into a concrete data relationship. In a direct-ownership model, one can check:

~~~text
order.tenantId == actor.activeTenantId
order.customerId == actor.effectiveCustomerId
~~~

For corporate customers or representatives, relationships can be more complex: assigned members, branch permissions, transaction value, or operation type. Corresponding relationship policies are needed there; do not impose a simple ID comparison and then patch it with uncontrolled exceptions.

### 4.1. Checking relationships among IDs in the same request

Owning `orderId` does not prove that every accompanying `lineItemId`, `paymentId`, `addressId`, or `returnCaseId` belongs to that order.

The following must be checked simultaneously:

~~~text
correct tenant
correct customer or permitted relationship
correct parent-child relationship
correct action
correct state
~~~

A customer may own both orders and still not be allowed to pair a payment from the first order with a refund request for the second order. Ownership of individual objects does not prove a valid object combination.

### 4.2. Do not let generic update endpoints widen permissions

An endpoint accepting an entire entity for updates may accidentally allow modifying:

- `customerId`, `tenantId`, or ownership relationships.
- Locked prices, discount amounts, or refund amounts.
- `paid=true`, `approved=true`, or shipping status.
- Approvers, limits, or decision references.

Use action-specific commands or DTOs, accepting only fields the customer is allowed to propose changing. Having an allowlist of fields must still be paired with checking values, state, and business impact; not every value of an allowed field is valid.

## 5. Legitimate customers are still a source of logic risk

Customers can interact via the UI, mobile apps, or automated APIs. The server should not assume screen order is a security constraint.

Behaviors that must be modeled include:

- Calling functions not displayed in the current state.
- Swapping IDs to other objects, including objects owned by the same user.
- Sending tampered totals, discounts, or states.
- Splitting a large operation into multiple small operations to bypass an aggregate limit.
- Sending multiple requests in parallel that consume the same benefit.
- Using multiple idempotency keys for the same business intent.
- Combining purchases, promo claims, cancellations, and refunds to extract benefits beyond policy.
- Calling legacy endpoints or alternative processing paths with weaker checks.

These can be unintentional retry bugs or deliberate actions. Key invariants must hold in both cases; do not turn on checks only when the system flags a user as suspicious.

### 5.1. Legitimate ownership does not grant authority over prices or benefits

Customers may choose products and quantities per policy. The server decides applicable prices, discounts, fees, taxes per product rules, and the amount to pay.

Being allowed to request a return does not mean setting the refund amount. Refund entitlement must be computed from the finalized transaction, eligible quantity, and amounts already refunded or held.

Being allowed to use a promotion does not mean defining oneself as a "new customer" or increasing campaign limits. If policy uses a concept broader than an account, the model must express that; a new account does not automatically prove a new business subject.

### 5.2. Separating proposal commands from authoritative decisions

Actions can be distinguished:

~~~text
REQUEST_CANCELLATION
APPROVE_CANCELLATION
EXECUTE_REFUND
CONFIRM_REFUND_RESULT
~~~

A product may auto-approve cancellation when eligible, but the automatic decision must still be made by server-side policy. Do not let customers call an approval endpoint meant for staff merely because it is the next step in the workflow.

If the workflow requires the requester not to self-approve, the customer actor must not borrow another role or pass `approverId` to do so. Separation of duties must be checked against the identity and relationships specified by policy.

## 6. End-to-end scenario: customer requests order cancellation

Consider an illustrative policy:

- Subject U1 is acting directly for customer C42 in tenant T1.
- Order O810 belongs to C42 and is in state `CONFIRMED`.
- The server-locked payment total is 800,000 VND.
- Customers may request cancellation while the order has not transitioned to `FULFILLMENT_STARTED`.
- The server evaluates eligibility and the expected processing amount per policy.
- Accepting a cancellation request creates state `CANCELLATION_PENDING`, and does not prove a refund has completed.
- A specific cancellation decision must not create multiple business refund instructions.

The request may contain only:

~~~json
{
  "orderId": "O810",
  "expectedOrderRevision": 7,
  "reasonCode": "CUSTOMER_CHANGED_MIND",
  "idempotencyKey": "request-key-created-for-this-intent"
}
~~~

The effective actor and tenant are determined from the verified context. The API does not need to trust a `customerId` or `refundAmount` sent by the client.

### 6.1. Three different requests can all look valid

| Request | Why is it not immediately accepted? |
| --- | --- |
| U1 requests to cancel O999 of another customer | Authenticated, but lacks permission on the object |
| U1 requests to cancel O810 after fulfillment started | Has permission on the order, but state no longer permits it |
| U1 sends the cancellation request for O810 multiple times | Intent may be valid, but must not multiply decisions or effects |

A `CUSTOMER` role check does not solve these three cases. An ownership check also does not solve the latter two cases.

### 6.2. Invariants for the cancellation flow

~~~text
The actor must have permission to request cancellation for the exact order in the exact tenant.
The cancellation reason must belong to the policy-accepted set and conditions.
Locked order contents are not altered by the cancellation request itself.
Cancellation and starting fulfillment must not both win from a conflicting state.
One cancellation decision creates only the permitted number of financial effects.
Total succeeded and held refunds do not exceed related refund entitlement.
Returned result must accurately reflect the completed step.
~~~

If policy allows partial cancellation or canceling only certain line items, invariants per line item and quantity are needed. This lesson uses full-order cancellation to clarify actor boundaries.

### 6.3. A state machine that all actors must obey

~~~mermaid
stateDiagram-v2
    [*] --> CONFIRMED
    CONFIRMED --> CANCELLATION_PENDING: Customer requests and policy allows
    CONFIRMED --> FULFILLMENT_STARTED: Fulfillment flow claims execution
    CANCELLATION_PENDING --> CANCELLED: Cancellation workflow completes
    FULFILLMENT_STARTED --> FULFILLED: Fulfillment processing completes
~~~

In the illustrative policy, there is no direct transition from `FULFILLMENT_STARTED` to `CANCELLED` via this self-service command. If the product has a dedicated intervention workflow, separate actions, authorities, and conditions must be designed.

The fulfillment flow must check the same state and contention mechanism as the cancellation flow. Locking only on the customer side while the fulfillment worker bypasses the lock can still cause both to produce effects.

Order cancellation state and refund state can be managed separately. If a refund is pending, do not return `REFUNDED` merely because cancellation was accepted.

## 7. Java illustration at the business boundary

The following code is an **architectural skeleton**, not a standalone runnable application. The example applies only to directly owning customers; corporate representative permissions require extended relationship policies.

~~~java
record CancelOrderCommand(
        String orderId,
        long expectedOrderRevision,
        String reasonCode,
        String idempotencyKey) {}

record CancellationReceipt(
        String cancellationId,
        String status) {}

public CancellationReceipt requestCancellation(
        CustomerActor actor,
        CancelOrderCommand command) {

    validateCommand(command);

    return transactions.required(() -> {
        var order = orders.lockByTenantAndCustomer(
                actor.tenantId(),
                actor.customerId(),
                command.orderId());

        permissions.requireCurrentCancellationCapability(actor, order);

        var scope = new IdempotencyScope(
                actor.tenantId(),
                actor.subjectId(),
                actor.customerId(),
                "REQUEST_CANCELLATION");

        var fingerprint = fingerprints.forCancellation(command);
        var replay = idempotency.claimOrReplay(
                scope, command.idempotencyKey(), fingerprint);

        if (replay.isPresent()) {
            return replay.get();
        }

        order.requireRevision(command.expectedOrderRevision());

        var assessment = cancellationPolicy.assessCustomerRequest(
                actor,
                order,
                command.reasonCode(),
                serverClock.instant());

        assessment.requireAllowed();

        var cancellation = cancellations.createUniqueForDecision(
                order.id(),
                assessment.decisionSnapshot(),
                command.reasonCode());

        order.markCancellationPending(cancellation.id());
        orders.save(order);
        outbox.appendCancellationRequested(cancellation.id());

        var result = new CancellationReceipt(
                cancellation.id(), "CANCELLATION_PENDING");

        idempotency.complete(scope, command.idempotencyKey(), result);
        return result;
    });
}
~~~

Mandatory contracts:

1. `CustomerActor` is constructed from verified authentication context and customer relationship. Do not deserialize this type directly from a request and treat it as trustworthy.
2. `lockByTenantAndCustomer` loads only an order matching the tenant and customer under the direct-ownership model, while locking or guarding the version within the transaction. If not found, the API layer returns an error per convention without leaking unauthorized data.
3. `requireCurrentCancellationCapability` checks the current permission conditions required by policy. A role captured from an old session does not automatically satisfy all conditions.
4. `claimOrReplay` enforces uniqueness, matches the fingerprint, and handles concurrent requests. The fingerprint covers relevant business contents, excluding the idempotency key itself.
5. Reading back a replay result occurs after authorization checks. A request key does not become a secret allowing someone else to read out-of-scope results.
6. `requireRevision` prevents callers from acting on a changed version per the API contract. Replays of the same successful request are handled before this check so they do not fail merely because the initial processing incremented the version.
7. `assessCustomerRequest` checks state, reason, and policy; all monetary values in the decision come from trusted data. The client does not set amounts itself.
8. Creating the decision, transitioning state, storing the result, and writing the outbox commit or roll back together.
9. `createUniqueForDecision` along with state and database constraints prevent duplicating cancellation intent. Business decisions must not be arbitrarily re-created simply because a new request key is supplied.

The skeleton does not yet implement refund execution. Downstream workers must verify the cancellation decision, refund eligibility, budget, and uniqueness before creating financial effects.

A transactional Java method also only protects changes that genuinely participate in that transaction. If a repository uses an independent connection or a network call causes an external effect, a separate mechanism is required; do not assume the entire method is atomic.

## 8. How do concurrency and idempotency protect against legitimate actors?

### 8.1. Permission checks do not prevent race conditions

Two requests from the same customer may both be authorized and both read stale state. For example, a cancellation request competing with fulfillment start, or two return requests both consuming remaining returnable quantity.

That is why state checking and claiming mutation rights must occur in the same consistency mechanism: row locks, conditional updates, or appropriate optimistic locking. Calling `canCancel()` first and writing state afterward does not guarantee the condition still holds.

If using a single-JVM lock while the system has multiple instances, two requests can still run in different places. Protection must reside at the shared data boundary or an authoritative coordination mechanism.

### 8.2. Idempotency handles retries of the same intent

For the same key, scope, and content, the server returns the same recorded result or in-progress status per contract. Same key with a different order or business-significant reason must be treated as a conflict.

If unique key contention aborts the transaction, that transaction must end before re-reading or retrying per the application's mechanism. Do not continue operating inside a failed transaction.

### 8.3. New keys do not expand benefits

A customer can send two different keys for the same order. The state machine, active decisions, and business constraints must be checked so that two cancellation flows or two refund instructions are not created.

Similarly, two return requests with different keys must both deduct from the returnable quantity and refund budget of the transaction. Idempotency does not replace aggregate invariants.

If a decision has become invalid, expired, or its contents changed, a new key does not make it valid again. It must go through creating or approving a new decision when policy requires.

### 8.4. Asynchronous tasks retain origin, without carrying unlimited permissions

Messages should reference `cancellationId`, `orderId`, tenant, and necessary origin facts. Workers load the authoritative decision rather than trusting monetary or permission fields in the payload.

Do not place customer credentials into a queue as a way of holding long-lived permissions. Separate the initiator from the executing service actor, and define which decisions remain valid after the customer's session expires.

Depending on policy, a validly accepted request may continue to completion after the customer logs out. An unaccepted request does not gain permission merely because a message exists. The system must have clear decision boundaries, rather than arbitrarily checking whether a token is still unexpired when the worker runs.

## 9. The same policy must be applied across every access path

A finely checked detail endpoint can still be bypassed via list endpoints, file exports, or bulk updates.

### 9.1. Reads also need object and data scope checks

Commonly overlooked paths:

- Searching or paginating orders.
- APIs fetching payment status or refund history.
- Downloading invoices, documents, or attachments.
- Subscribing to notifications via real-time channels.
- Legacy endpoints, mobile versions, or integration APIs.
- Caches shared across customers or tenants.

List filtering must rely on the verified tenant and customer relationship. Do not protect only the single-order view endpoint while leaving the search endpoint returning all orders.

An unpredictable file download URL does not prove the downloader is authorized. If the design uses capability links for access, appropriate scope, expiration, and issuance rules are needed. Do not issue links based on an arbitrary `invoiceId` without verifying the relationship.

Error messages and responses should not leak data about unauthorized objects. A consistent response convention can be used for nonexistent or inaccessible objects while keeping detailed reasons in internal traces. Do not promise that merely changing an error code eliminates all inference channels; the core requirement remains not returning unauthorized data or causing unauthorized effects.

### 9.2. Batches must not extrapolate a single check

For a request canceling multiple orders, permission on the first order does not cover the remaining orders. Every object must be checked, along with aggregate limits if any.

The API contract must specify:

- Must the entire batch succeed together or allow partial results?
- If there is an order from another tenant or outside permissions, how is it handled without leaking data?
- Do batch retries identify each sub-intent?
- Are quotas counted per order, per batch, or over a time window?

An update statement over a list of IDs missing a tenant or subject predicate can nullify all prior checks.

### 9.3. Caches must not mix actor contexts

Cache keys must reflect the data scope and permission outcome they serve. Using `orderId` alone may be insufficient if identifiers are not globally unique or returned data depends on role.

Do not cache a response meant for staff and serve it verbatim to a customer. Do not carry a context from a previous request to a subsequent request via shared variables or process state.

If caching authorization results, expiration or invalidation aligned with current conditions is required. An unchanged identity does not prove relationships and permissions have not changed.

### 9.4. Separate replay viewing rights from new-effect creation conditions

In the illustrative Java code, the permission check before replay ensures the current actor can receive the result. It must not be mixed with the condition "order is still in pre-cancellation state," because the first processing validly transitioned the state.

Conditions for creating a new decision are evaluated when actually processing for the first time. Conditions for re-reading the result are evaluated every time data is returned. If access rights are revoked, the system may refuse to return the result per policy, without thereby re-creating or reversing the committed effect.

## 10. Quotas and risk signals do not replace invariants

A customer may legitimately own hundreds of carts or reservation orders. Every request is authorized, yet total resources or benefits may exceed product limits.

| Asset or benefit | Scope to consider | Illustrative control |
| --- | --- | --- |
| Held inventory | Customer, product, and total hold duration | Limits on active held quantity and consistent expiration |
| Promotion budget | Campaign and eligible subject | Benefit ledger and usage constraints |
| Returnable quantity | Line item and original transaction | Sum of returned, in-progress, and new requests within entitlement |
| Refundable amount | Payment and related allocations | Atomically guarded refunded and held budget |
| Data export tasks | Customer or tenant and shared resources | Concurrent task count, size, and processing time |
| Support or adjustment flows | Account, relationship, and business policy | Appropriate quotas, approval when needed, duplicate prevention |

Rate limiting by account or IP can reduce load and raise abuse cost, but does not verify correct price, correct permissions, or correct total benefits.

Signals such as account age, cancellation rate, or linked multiple accounts can assist risk evaluation. They do not by themselves prove someone committed fraud. Multiple people can share networks, addresses, or devices in legitimate contexts.

Do not use "strongly authenticated" as a reason to omit financial invariants. A well-authenticated customer can still deliberately send two competing requests or exploit poorly designed discount rules.

## 11. Testing the authenticated customer model

Each test should start from a concrete actor, relationship, object, and action. Testing only a valid user on a valid object misses most authorization and logic risks.

| Scenario | Test action | Outcome to prove |
| --- | --- | --- |
| Unauthenticated | Call customer operation with missing or invalid credential | No out-of-policy business effect created |
| Wrong customer | Actor C42 operates on C99's order in same tenant | Cannot read or modify unauthorized object |
| Wrong tenant | Same subject selects a tenant without a valid relationship | Context does not expand permissions |
| Spoofed context | Send `customerId`, role, or auth flags in body | Values do not replace authoritative context |
| Mismatched objects | Actor's order paired with payment or line item not belonging to order | Blocked before creating effects |
| Tamper server-managed fields | Send price, paid status, approver, or refund amount | Does not alter authoritative decision |
| Owned but wrong state | Order owner requests cancellation after policy cutoff | Does not create self-service cancellation decision |
| Revoked relationship | Keep old session after losing representation authority | Outcome follows currently effective policy |
| Cancellation vs fulfillment race | Run two flows concurrently from `CONFIRMED` | Does not simultaneously accept two conflicting transitions |
| Retry same intent | Send same key and content after lost response | Same result, no extra decision or money instruction |
| Same key, different content | Change order or relevant content within same key scope | Conflict handled, does not misuse result |
| Switch keys for same benefit | Send multiple keys when cancellation already accepted | Does not multiply business effects |
| Split return or refund entitlement | Send multiple individually valid requests | Total does not exceed quantity or budget |
| Secondary read paths | Probe lists, files, notifications, and legacy endpoints | Same appropriate permission scope enforced |
| Mixed batch | Mix authorized and unauthorized orders | Outcome matches contract, no out-of-scope operations |
| Worker reprocessing | Replay event or re-run after stop | Does not create additional financial effects |
| External timeout | Provider executed, but response lost | Does not create new instruction merely because outcome unknown |

Concurrency tests must synchronize threads at the point of contention. Sending requests sequentially does not verify race conditions. Run against a database with corresponding transaction semantics; mock repositories do not prove lock behavior or unique constraints.

After each scenario, inspect more than HTTP codes:

- Did the object change state or owner without authorization?
- How many decisions, outbox records, and financial instructions exist?
- Are holds, stock quantities, or refund budgets still accurate?
- Do actor and effective customer in audit trails match?
- Were out-of-scope files or data returned via secondary paths?

Sequence-generation tests can be added across objects of multiple customers: create, view, edit, pay, cancel, return, retry, and state transitions. After every commit, invariants on subject, state, and aggregate benefits must still hold.

## 12. Which actors must the audit trail capture?

A single `userId` field is insufficient when multiple roles and asynchronous tasks exist. Trails should allow identifying:

~~~text
initiator
authenticated account
effective tenant and customer
relationship or delegation used
requested action
object and version
decision and policy version if needed
executing service actor
outcome and downstream effects
~~~

A chain can be linked:

~~~text
requestId
  -> actor context reference
  -> orderId + orderRevision
  -> cancellationDecisionId
  -> executionId
  -> externalTransactionId
~~~

Do not log credentials, full tokens, or unnecessary personal data. References also require appropriate access controls when used to open detailed records.

Signals worth investigating include repeated attempts on unauthorized objects, multiple keys for the same benefit, unusual sequences of cancellations and returns, or workers creating effects without corresponding decisions. These are signals, not automatic conclusions of fraud.

Logging aids detection and explanation. It does not replace blocking unauthorized operations before writing data or creating effects.

## 13. Implementations that easily widen permissions unintentionally

| Implementation | What is missed | Improvement direction |
| --- | --- | --- |
| Checking only `CUSTOMER` role | Relationship with object and state | Check by action, object, and context |
| Trusting `customerId` in request | Caller can choose another subject | Derive or verify customer context on server |
| Unpredictable ID so skip permission checks | IDs can leak via many channels | Treat ID as identifier, still verify relationship |
| Order owner can edit any order field | Ownership turns into price and workflow authority | Action-specific commands and allowed fields |
| Checks only in controller | Jobs, other APIs, or internal write paths can bypass | Place invariants in business layer and authoritative write points |
| Transaction present but lacks contention control | Multiple requests share the same state or budget | Appropriate locks, versions, or conditional updates |
| Idempotency present so omit aggregate constraints | New keys can still reuse benefits | Business uniqueness and invariants |
| Worker trusts client-created payload | Customer can indirectly drive privileged instructions | Load trusted decision and check bindings |
| Support staff share customer context | Loses origin and representation scope | Separate initiator, represented subject, and service actor |

## 14. Self-check exercises

### Exercise 1: valid login but selecting someone else's order

An API verifies a valid token and the `CUSTOMER` role, then queries the repository by `orderId` from the URL. There is no customer predicate or relationship check.

**Answer hint:** the API only verifies identity and feature permission. It must verify the tenant along with the permitted relationship on that specific order. This cannot be substituted by hiding IDs or having the UI display only the user's orders.

### Exercise 2: order owner wants to set the refund amount

A customer owns an order and submits a return request with `refundAmount=800000`. The controller lets it through because the amount is non-negative and less than the order total.

**Answer hint:** a well-formatted amount is not refund entitlement. The server must calculate based on line items, allocated discounts, remaining returnable quantity, previously refunded amounts, and pending holds. Customers may propose actions within scope, not determine their own benefits.

### Exercise 3: two different cancellation keys

A customer sends two cancellation requests for the same order with two different idempotency keys. Both succeed at the key-storage layer.

**Answer hint:** storing keys only prevents replaying the same key. State and business constraints are needed to ensure only one cancellation intent is effective per policy, while creating only the permitted number of financial instructions. If two transactions compete, a database mechanism must enforce that condition.

### Exercise 4: does logging out stop all jobs?

A customer validly requests cancellation, the intake transaction commits, and then the customer logs out before the worker processes it.

**Answer hint:** do not infer the outcome solely from session status when the worker runs. The validity of an already accepted decision and conditions requiring re-checking must be defined. The worker executes under a service identity and clear decision provenance, without reusing the customer's credential as unlimited authority.

## 15. Key takeaways

An authenticated customer is an actor with a trusted identity within the authentication scope, yet business permissions still depend on relationships with the object, tenant, action, state, and current conditions.

Ownership does not include authority to set prices, self-approve, skip steps, or consume benefits multiple times. Scoped commands, relationship checks, state machines, transactions, concurrency controls, and idempotency must work together to preserve invariants.

The core question is: **In what capacity is this actor acting, on which object, what effect is it permitted to cause, and what mechanism enforces those bounds across every request, retry, and downstream worker?**
