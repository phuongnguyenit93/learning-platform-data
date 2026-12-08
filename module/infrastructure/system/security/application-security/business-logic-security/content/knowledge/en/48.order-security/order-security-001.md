# Order creation authorization

## 1. Creating an order is a context-sensitive authorized action

In the Order Security chapter, **order creation authorization** answers the question: is the subject calling the system allowed to create this order, for this customer, within this scope, using the selected resources and conditions?

Successful authentication is not enough. A valid account can still attempt to create an order from another user's checkout, apply another enterprise's contract pricing, attach a disallowed payment method, or bypass a purchase approval step.

The difficulty of a creation operation is that the order does not yet exist to check `order.ownerId`. The server must verify permissions on the **order creation source**, the referenced resources, and the relationships among them before recording a valid order.

This lesson focuses on business invariants, state machines, object-level authorization, transactions, idempotency, and abuse-case testing. Illustrative permission names, states, and thresholds are not mandatory conventions for every product.

### 1.1. Distinguishing draft creation, order submission, and order fulfillment

| Action | Permission or condition to distinguish |
| --- | --- |
| Create a cart or draft | Allowed to initialize data that does not yet establish a full purchase commitment |
| Submit a purchase request for approval | Allowed to propose a transaction, not implicitly approved |
| Create an order from a ready checkout | Allowed to place an order with the exact determined contents |
| Capture payment | Allowed to execute payment according to the corresponding method and workflow |
| Confirm or ship goods | Meets order acceptance, inventory, and fulfillment conditions under policy |

In this lesson, "creating an order" means converting an eligible checkout into an officially recorded order. In the illustrative prepaid flow, the order starts in `PENDING_PAYMENT`; successful creation does not mean payment has been captured or shipment is allowed.

If a product also represents a draft as an order, clear action names and states are required so that permission to create a draft does not accidentally become permission to place an approved order.

### 1.2. Running scenario

Customer An has checkout `co_42` at a store belonging to tenant A. The checkout has quote `qt_7`, a snapshotted shipping address, and a server-managed payment selection.

A support agent may be allowed to place an order on behalf of An, but only within tenant A and the assigned customer group. That agent is not implicitly allowed to use enterprise B's purchasing limit, bypass approval, or switch the coupon beneficiary to another account.

A valid permission configuration must distinguish the acting user, the named customer on the order, the billing account, and the recipient. These roles may belong to the same person or different people depending on policy.

## 2. Identifying the actor, customer, and delegation scope

### 2.1. The actor is not always the named buyer

| Role | Trusted source of determination in the illustrative flow |
| --- | --- |
| Actor | Server-authenticated session/token or managed service identity |
| Named customer | Checkout and order-placement relationship whose authorization has been verified |
| Tenant/store | Context and selection confirmed by the server as eligible for transaction |
| Payment or credit account | Resource whose usage/delegation relationship has been verified |
| Recipient | Valid shipping data under policy; does not independently determine payment rights |
| Approver | Approval decision whose origin and authority have been verified |

Do not treat client-declared `createdBy`, `customerId`, or `approvedBy` as authoritative identity.

Example of staff placing an order on behalf of a customer:

```text
actorId = acting staff member
customerId = customer on whose behalf the order is placed
delegationReference = basis authorizing on-behalf action
billingAccountId = billing account authorized for use
```

Audit records must keep these roles separate. If only `customerId` is stored, it is impossible to tell whether the customer placed the order themselves or a staff member performed it.

### 2.2. Tenant is a selection that must be verified

An `X-Tenant-Id` header or `storeId` field can help the caller select a context, but it does not grant permission by itself. The server must verify that the actor and the resources have a valid relationship in that context.

In an internal multi-tenant system, a member of tenant A must not be able to switch the header to B to create an order using B's resources. In a marketplace, a customer may be allowed to buy from multiple stores under public policy; in that case, the buyer–store relationship must be evaluated according to the marketplace model rather than mechanically applying an internal membership check.

What must be protected is the **allowed relationship**, not forcing every object in every model to share the same `ownerId`. Contracts, wallets, shared addresses, or platform-wide catalogs may have their own ownership rules.

### 2.3. On-behalf-of ordering is a distinct action

Do not infer on-behalf-of ordering permission merely because an account has the `STAFF` role or can view customer profiles. Policy must evaluate the action permission, the served customer, the organizational unit/branch, the impact threshold, and the delegation basis if required.

An `onBehalfOfCustomerId` field is only the requested target. The server must still check on-behalf-of ordering permission and must not allow a customer to enable staff mode for themselves via a flag in the request.

## 3. Checking authorization on source resources

A new order is often assembled from multiple IDs. Being authorized on one checkout does not mean every other ID attached to it is valid.

| Resource | Question to answer before creating an order |
| --- | --- |
| Checkout/cart | Is the actor allowed to convert this checkout into an order for the current customer? |
| Quote | Does the quote belong to the valid checkout, customer, currency, and context, and is it still unexpired under policy? |
| Line items | Is the customer allowed to buy this SKU/service in the selected channel and store? |
| Contract pricing | Does the customer/purchasing account belong to that contract or price book? |
| Saved address | Does the actor have permission to use this address reference in the ordering flow? |
| Pickup point/warehouse | Does the node serve this transaction and is its use allowed under fulfillment policy? |
| Payment method | Is attaching/using it allowed under the verified relationship and payment workflow? |
| Enterprise account | Is placing an order for the account allowed and within the delegated limit? |
| Coupon/loyalty points | Is the beneficiary correct, and are limits/reservations valid? |
| Inventory reservation | Does it belong to the exact checkout/order, quantity, SKU, tenant, and plan being ordered? |
| Purchase approval | Does the approver have authority, is the decision bound to the exact contents, and is it still valid? |

[OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) describes the risk when an API trusts an object ID without checking the corresponding authorization. Sequential IDs, UUIDs, and unpredictable strings all still require authorization checks.

### 3.1. A different recipient does not automatically mean unauthorized access

A customer can enter a new address to send a gift if policy allows it. There is no need to assume every shipping address must match a buyer's account.

However, selecting someone else's `savedAddressId` to read private data is an object-level authorization issue. Entering an allowed address for use must be distinguished from unauthorized access to an existing address record.

Similarly, an organization may allow employees to use a shared payment method under delegation. The payment method owner does not always have to match the actor, but the usage relationship must be verified rather than merely seeing a valid ID.

### 3.2. Read permission does not imply usage permission

A support agent allowed to view contract pricing to assist customers is not necessarily allowed to apply that pricing to every order. Someone allowed to view an enterprise account is not necessarily allowed to incur purchase obligations or charge that account.

Name actions according to their effect: `view`, `useForOrder`, `submit`, `approve`, `charge`. A coarse permission like `access=true` easily blurs these boundaries.

## 4. Threat model and business invariants

### 4.1. Key abuse scenarios

| Attack vector | Flaw leading to vulnerability |
| --- | --- |
| Replacing `customerId` in the request | Server lets caller choose the named subject without checking authorization |
| Mixing An's checkout with Bình's quote or payment reference | Checks only that each ID exists, without checking relationships |
| Switching tenant/store via header | Tenant context is trusted as authorization |
| Sending `status=PAID`, `approved=true`, `createdBy=admin` | Mass assignment into the order entity |
| Creating an order directly before approval | State machine exists only in the UI |
| Modifying quantities/address after approval | Approval is not bound to a content snapshot |
| Creating an order exceeding staff authority | Only role check exists, missing value/scope conditions |
| Calling internal APIs or sending forged messages | Downstream services implicitly trust all internal requests |
| Retrying or using multiple keys | No uniqueness constraint on the order creation source |
| Calling while permissions are being revoked | Authorization checked against stale data, decision lacks a clear effective point |

### 4.2. Proposed invariants

| Code | Invariant |
| --- | --- |
| O1 | Actor is server-authenticated and authorized for the exact order-creation action in the current context |
| O2 | Customer, checkout, billing account, and resources have permitted relationships |
| O3 | An order can only be created from a valid source state and with required approvals satisfied |
| O4 | The order reflects the exact snapshot priced and approved under policy |
| O5 | Prices, quantities, currency, benefits, and initial state are determined by the server |
| O6 | Each checkout converts into at most one order in the lesson's model |
| O7 | Retrying the same intent does not create additional orders or resource side effects |
| O8 | Creating an order does not automatically grant permission to capture payment, bypass controls, or ship goods |
| O9 | Authorization decisions and mutable data are protected at the defined order-creation decision point |
| O10 | The order, checkout link, success audit, and local outbox commit/rollback together |

These are requirements of the illustrative design. If a product allows one checkout to spawn multiple seller orders, O6 must be adapted into a uniqueness rule per server-determined split group; do not drop the constraint without a replacement business unit.

## 5. Writing authorization policies by action, relationship, and context

A conceptual expression:

```text
canCreateOrder(actor, context) =
    authenticated(actor)
    AND actionAllowed(actor, ORDER_CREATE, context.channel)
    AND tenantRelationshipAllowed(actor, context)
    AND mayPlaceFor(actor, context.customer)
    AND mayUseAllReferencedResources(actor, context)
    AND authorityLimitsSatisfied(actor, context.serverCalculatedTotal)
    AND requiredApprovalValid(context.snapshot)
```

Checkout state, quote expiration, and reservation availability must still be checked. An allow authorization decision does not by itself prove that business data remains eligible.

### 5.1. Illustrative permission matrix

| Subject | Create draft | Create order for self | Create order on behalf of customer | Approve purchase | Mark as paid |
| --- | --- | --- | --- | --- | --- |
| Customer | Per policy | With authorized checkout/resources | Not by default | Only if granted in an organizational model | No |
| Support staff | Within assigned scope | Not inferred from support role | Requires on-behalf permission and relationship | Not by default | No |
| Organization buyer | Per assigned unit | Per account and authority | Per granted organizational relationship | Cannot self-approve if separation of duties applies | No |
| Approver | May not need creation permission | Not inferred from approval permission | Not inferred from approval permission | Within authority and exact snapshot | No |
| Ordering service | Per service scope | Per delegated flow | Only with verified source and context | Not by default | Only via authoritative payment workflow, never via arbitrary flag |

Monetary thresholds, if any, must be based on the server-calculated total and determined currency, not on a client-sent `total`. For cumulative spending limits, concurrent limit updates must also be protected; checking single-order totals alone is insufficient.

[OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) recommends least privilege, default deny, and checking authorization on every request. Roles can be an input, but the decision here also requires transaction relationships and attributes.

### 5.2. Do not turn authorization system failures into allow

Do not treat an exception or timeout from the policy evaluator as a branch that lets the customer proceed. If there is not enough data to permit the action, do not create an order as if authorization succeeded.

The UI may prompt a retry or keep the draft under separate permissions, but it must not automatically transition to approved. Permission caches must have a defined scope, version, and TTL; never treat a stale allow result as permanent permission.

## 6. Designing DTOs so callers cannot modify internal fields

### 6.1. A minimal self-service order placement request

```http
POST /orders
Authorization: Bearer <access-token>
Idempotency-Key: 97b4b0ef-82f4-447e-b54d-72b93e99b56a
Content-Type: application/json

{
  "checkoutId": "co_42",
  "expectedCheckoutRevision": 20,
  "quoteId": "qt_7"
}
```

This is a flow with an existing server-managed checkout. There is no need to resend `customerId`, `total`, `tenantId`, or states already held in authoritative data. `quoteId` must still be reconciled against the checkout and permissions; it is not by itself sufficient proof of eligibility.

Server-determined values include `orderId`, the named customer under the allowed relationship, the creating actor, initial state, pricing lines, policy taxes/fees, currency, snapshot version, and creation timestamp.

If an API accepts a cart directly instead of `checkoutId`, it must construct and verify the same context on the server. Not having a prior checkout does not remove the requirement for object-level authorization and consistency.

### 6.2. Do not bind payloads directly into the Order entity

Vulnerable example:

```java
// Do not use as an implementation pattern.
Order order = objectMapper.readValue(requestBody, Order.class);
orderRepository.save(order);
```

If the entity has internal fields, a caller can try adding `approved`, `paid`, `ownerId`, `discountOverride`, or `fulfillmentStatus`. The DTO must allow-list the command fields and map them to the domain object via explicit rules.

Restricting bound fields and using DTOs are mitigations described in the [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html). Per-field format validation does not replace checking who is allowed to determine those values.

### 6.3. On-behalf-of flows must express intent explicitly

A separate endpoint or command can accept a target `customerId`, but the service must verify `ORDER_CREATE_ON_BEHALF` permission, the serving relationship, and that customer's resources. Do not use a field like `isStaff=true` to take a branch that skips checks.

For UIs using session cookies, state-changing commands require CSRF protection per the architecture. CSRF protection and authentication do not replace specific order-creation authorization checks.

## 7. State machine and snapshot-bound approvals

### 7.1. Steps cannot be skipped by calling the final endpoint directly

An illustrative checkout lifecycle:

```mermaid
stateDiagram-v2
    [*] --> EDITABLE
    EDITABLE --> QUOTED: Calculate price on server
    QUOTED --> AWAITING_APPROVAL: Approval required
    AWAITING_APPROVAL --> READY_TO_SUBMIT: Approve exact snapshot
    QUOTED --> READY_TO_SUBMIT: No approval required by policy
    AWAITING_APPROVAL --> EDITABLE: Edit contents or reject
    READY_TO_SUBMIT --> EDITABLE: Order basis changed
    READY_TO_SUBMIT --> CONVERTED: Create eligible order
    QUOTED --> EDITABLE: Quote expired or contents changed
```

The backend only allows the order-creation command to proceed from `READY_TO_SUBMIT`. `DRAFT`/`EDITABLE`, `AWAITING_APPROVAL`, and `CONVERTED` cannot be bypassed with a `skipApproval=true` field or by calling the final endpoint first.

If an approval-pending request needs to be stored as an order, that must be a separate state and action, not yet granting the financial/fulfillment effects of an approved order.

### 7.2. Approved contents must be the ordered contents

Approval should be bound to the checkout/quote revision and impactful data: customer/purchasing account, line items, quantities, total/currency, relevant shipping address or plan, terms, and benefit scope.

If changing an address changes fees or promotion zones, or if quantities or the billing account change after approval, re-evaluation and potentially re-approval under policy are required. Do not store an `approved=true` boolean on the cart and allow arbitrary edits underneath.

A snapshot signature or digest helps detect tampering when properly generated and verified, but it does not replace the approver's authority, decision validity, or server data sources.

Controlling sequence and authorization bindings for transactions with meaningful content is covered in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). The state machine above is a design applied to the order-creation problem.

## 8. Preventing race conditions between authorization checks and order creation

### 8.1. Check timing must be operationally meaningful

A race condition can occur:

```text
T1: Checks that the staff member still has permission to order for the enterprise account.
T2: Revokes the delegation relationship or switches the checkout to another account.
T1: Creates the order based on the stale check result.
```

A decision point must be defined and data that could change the outcome must be protected. For data in the same database, the checkout row and relevant permission/delegation records can be locked, or version checks and corresponding update protocols can be used.

Locking the checkout only blocks checkout-mutation paths that follow the same protocol; it does not automatically lock membership, approvals, billing accounts, or external permission services. Revocation and modification paths must participate in the chosen consistency mechanism.

In PostgreSQL, `SELECT ... FOR UPDATE` protects selected rows against conflicting updates/locks until the transaction ends. Which rows need locking must be specified and a consistent lock ordering must be used across write paths. See [PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

### 8.2. A valid token does not prove permissions have not been revoked

If roles/delegations are read only from long-lived tokens or stale caches, revocation effectiveness may be delayed. For strict requirements, check the permission/session version or current data at the decision point per the architecture.

If the authorization source is an external service, define freshness, expiration, versioning, and revocation-handling rules. Do not claim that a local transaction on the order table makes cross-service authorization decisions atomic.

### 8.3. Keep transactions short and bound external side effects

Prepare time-consuming data outside the lock-holding region when possible, then re-verify the snapshot/version before writing. Do not call payment gateways, WMS, or send emails inside the transaction expecting an order rollback to undo those effects.

In the illustrative design, order creation produces `PENDING_PAYMENT` along with audit/outbox; payment capture and fulfillment run in separate workflows. Each subsequent step checks system permissions, states, and corresponding conditions, rather than interpreting `OrderCreated` as "allowed to do anything."

## 9. Order creation flow in the application service

### 9.1. Illustrative execution boundary

```text
Authenticate actor and validate request shape
  → Begin transaction
  → Claim idempotency key
  → Load/lock checkout within confirmed tenant context
  → Check source access permission
  → If replay: check permission to view created result and return prior result
  → If new command: check revision, state, and quote
  → Load/lock authorization inputs and related resources
  → Evaluate order creation permission, authority, and approval for exact snapshot
  → Create order with server-determined initial state
  → Transition checkout to CONVERTED and link local resources
  → Write audit, outbox, and request result
  → Commit then return result
```

Lock ordering must be consistent across creation, checkout editing, approval revocation, and flows sharing the same resources. Do not copy this sequence while omitting the lock ordering already chosen by the system.

### 9.2. Java pseudocode

This is pseudocode, not a standalone compilable Java class. The example illustrates an authenticated flow, prepaid order creation, and local data in the same database. Helpers must enforce the authorization and transaction contracts, not merely bear safe-sounding names.

```java
CreateOrderResult createOrder(Actor actor,
                              AuthorizedCommerceContext tenant,
                              CreateOrderCommand command,
                              String idempotencyKey) {
    requireAuthenticated(actor);
    validateRequestShape(command, idempotencyKey);
    requireAuthorizedCommerceContext(actor, tenant);

    Fingerprint fingerprint = fingerprintOf(
        "CREATE_ORDER", tenant.id(), command);

    // Only return a success response after commit succeeds.
    return tx.required(() -> {
        CommandSlot slot = commandResults.claimOrLoadForUpdate(
            tenant.id(), actor.id(), "CREATE_ORDER",
            idempotencyKey, fingerprint);

        Checkout checkout = checkouts.lockByTenantAndId(
            tenant.id(), command.checkoutId()).orElseThrow(NotFound::new);
        authorization.requireAccessCheckout(actor, tenant, checkout);

        if (slot.hasCompletedResult()) {
            authorization.requireReadOrderResult(
                actor, tenant, slot.savedOrderId());
            return slot.savedCreateOrderResult();
        }

        checkout.requireRevision(command.expectedCheckoutRevision());
        checkout.requireState(READY_TO_SUBMIT);
        checkout.requireCurrentQuote(command.quoteId());

        Quote quote = quotes.loadImmutableByTenantAndId(
            tenant.id(), command.quoteId());
        CreationContext context = authorizationInputs.lockAndBuild(
            actor, tenant, checkout, quote);
        SubmissionResources resources = orderResources.lockForSubmission(
            checkout, quote);

        Instant decisionTime = databaseClock.currentInstant();
        quote.requireBoundTo(checkout, context.customer());
        quote.requireUsableAt(decisionTime);
        context.requireRequiredApprovalFor(quote, decisionTime);

        AuthorizationDecision decision = authorizer.requireCreateOrder(
            context, decisionTime);
        resources.requireValidFor(checkout, quote, decisionTime);

        Order order = Order.pendingPaymentFromTrustedSnapshot(
            checkout, quote, context.customer(), actor.id(),
            decision, decisionTime);
        orders.insertUniqueByCheckout(order);
        resources.attachToOrderWithoutExternalEffects(order);
        checkouts.markConvertedConditionally(
            checkout, command.expectedCheckoutRevision(), order.id());

        audit.appendOrderCreated(actor, context, order, decision);
        outbox.appendOrderCreated(order);
        CreateOrderResult result = CreateOrderResult.from(order);
        commandResults.complete(slot, result);
        return result;
    });
}
```

### 9.3. Contracts that must be explicitly implemented

- `lockAndBuild` verifies actor–customer relationship, tenant, delegation, purchasing account, and referenced resources; it does not copy allow flags from the payload.
- When a quote uses versioned addresses/pricing/contracts, the context must match the exact snapshot and policy validity. Do not merely check that `quoteId` exists.
- `authorizer.requireCreateOrder` evaluates the exact action, channel, server total, authority, and policy. Controller role annotations do not replace this decision.
- `resources.requireValidFor` verifies that reservations still match the line items, subject, limits, and state. Resources previously approved for use do not guarantee they are still available.
- Attaching resources to the order must transfer references/obligations per the chosen workflow, without marking coupons consumed, goods shipped, or money captured if those steps have not occurred.
- Any failure after inserting the order rolls back local data. A commit failure must never return a success response.

If resources live in other services, helpers cannot pretend to be part of a local transaction. A hold/confirm/compensate protocol and intermediate states are needed as described in the distributed systems section below.

## 10. Data constraints to prevent source mixing and duplicate creation

### 10.1. One checkout converts only once

A simplified schema for the one-checkout–one-order model:

```sql
-- Assumes checkout already has unique key (tenant_id, checkout_id).
CREATE TABLE commerce_order (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    checkout_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    created_by_actor_id UUID NOT NULL,
    quote_id UUID NOT NULL,
    source_checkout_revision BIGINT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    CONSTRAINT uq_order_source_checkout
        UNIQUE (tenant_id, checkout_id),
    CONSTRAINT fk_order_source_checkout
        FOREIGN KEY (tenant_id, checkout_id)
        REFERENCES checkout (tenant_id, checkout_id)
);
```

This is only an illustrative schema excerpt, not a complete order migration. Quote relationships, line items, snapshots, monetary fields, and data constraints must be added per the actual domain model.

Uniqueness on the source also protects against a caller using two different idempotency keys. It does not grant permission: an unauthorized insert is still a vulnerability even if it cannot create two orders.

Tenant-scoped foreign keys help prevent referencing a checkout from another tenant. On-behalf-of permission, contract pricing permission, and billing account permission still require relationship checks in the service; foreign keys only prove the integrity they actually express.

### 10.2. Conditional source update

```sql
UPDATE checkout
SET state = 'CONVERTED',
    converted_order_id = :order_id,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND checkout_id = :checkout_id
  AND revision = :expected_revision
  AND state = 'READY_TO_SUBMIT'
  AND current_quote_id = :quote_id;
```

Exactly one row must be updated. If zero, roll back the new command and do not record a success result. Inserting the order and updating the checkout must be in the same transaction in this example.

If a unique conflict occurs because another command already created the order, do not continue issuing arbitrary SQL on a failed transaction. Handle the conflict via an appropriate mechanism or roll back and read the result in a separate authorized request. Never return another user's `orderId` just to "help the client retry."

## 11. Idempotency and permissions on created results

### 11.1. Two distinct deduplication layers

```text
Idempotency scope:
    tenant + actor + operation + idempotencyKey

Intent fingerprint:
    checkoutId + expectedCheckoutRevision + quoteId
    + other meaningful parameters of the command/operation channel

Business key:
    one order per checkout in the illustrative model
```

Do not include the current clock in the fingerprint. For on-behalf-of commands, the determined target customer and operation mode must be part of the request meaning, while remaining subject to server authorization.

| Scenario | Expected behavior |
| --- | --- |
| Same key, same content, committed | Check permission to read result, then return the same `orderId` |
| Same key, different quote/checkout/revision | Reject key conflict |
| First request still in flight | Bounded wait or retry response per contract |
| New key, checkout already converted | Do not create a second order |
| Key retention expired | Source constraints and checkout state still prevent duplicates |

Recording the success result must commit alongside the order. If using a key table with an in-progress state, a clear ownership-claim and recovery protocol is needed; do not let two workers both consider themselves allowed to take over.

### 11.2. Replay reads the prior result; it does not create a new order

The initial creation transitioned the checkout to `CONVERTED` and incremented the revision. Therefore, a valid intent replay should not be processed as a new creation command and fail because the source state changed.

However, an idempotency key is not a bearer token for order data. The caller must still be authenticated and authorized to view the result at replay time. Depending on the model, continued access to the source checkout may also be required.

If an actor loses order-creation permission but can still view created orders, the contract may allow re-reading the prior result without permitting new intents. If read permission is also revoked, do not return data merely because the key was once valid. This handling does not create another order, capture payment, or restore lost permissions.

Another caller using the same key string must not receive the previous actor's result outside the key scope and permissions. Do not use a shared idempotency store keyed only by a random key string lacking access context.

## 12. All order creation channels must preserve the same permission boundaries

### 12.1. Web, mobile, and direct API

Hiding the "Place Order" button improves UX but does not determine authorization. All channels must call the same application/domain service or enforce the same policy consistently where the decision is recorded.

Gateway checks can authenticate and block certain actions, but the order-creation service still needs object-level authorization and current data. Gateways typically do not know the full checkout–quote–billing account relationships.

### 12.2. Guest checkout

If unauthenticated purchasing is allowed, a separate authorization model is required: for instance, a guest session with a capability bound to the checkout, restricted actions, expiration, and anti-guessing/anti-replay protections. Do not simply remove `requireAuthenticated` and treat anyone knowing `checkoutId` as allowed to place the order.

Guests must not use saved payment methods, contract pricing, or private account resources without proper delegation basis. When linking a checkout to an account after login, verify ownership transfer and prevent hijacking someone else's checkout.

A valid capability also does not prove permission to charge any method the caller supplies. The payment step still has its own verification contract.

### 12.3. Imports, jobs, and internal services

A service identity authorized to call the API is not necessarily authorized to create orders for every tenant/customer. Order creation messages require a trusted source, verified tenant, and verified context references; an `actorId` field in the payload is not an authenticated identity.

When a job runs on behalf of a user, store the delegation basis and rules for evaluating permissions at execution time. If it is a pre-approved system obligation, use a distinct command type and evidence; do not impersonate a user request by setting an arbitrary `X-User-Id` header.

Import or backoffice paths must not use `skipAuthorization=true` to write directly to the repository. They may have different permissions and workflows, but they still need controls commensurate with the impact of creating an order.

### 12.4. Creating orders across multiple services

If quotes, permissions, inventory, coupons, and orders reside in different services, no single local transaction covers all of them. Authoritative sources for each decision, versions, reservations, and confirm/compensate protocols must be defined.

An order may need an intermediate state awaiting completion of prerequisites before being considered accepted for fulfillment. Do not emit events allowing shipment before required evidence has been confirmed under the protocol.

Outbox binds order changes to durable event publishing within local scope. It does not prove producer authorization or make effects across all consumers happen only once. Consumers must still check service scope, source data, state, and handle duplicates.

## 13. Error, response, and audit contracts

### 13.1. Deny properly without leaking unauthorized data

An illustrative error convention:

| Case | Possible HTTP choice | Business code |
| --- | --- | --- |
| Unauthenticated in login-required flow | 401 | `AUTHENTICATION_REQUIRED` |
| No permission to create or use resource | 403, or 404 to hide existence per policy | `ORDER_CREATION_FORBIDDEN` / `NOT_FOUND` |
| Revision or source state changed | 409 | `CHECKOUT_VERSION_CONFLICT` / `INVALID_CHECKOUT_STATE` |
| Duplicate key with different request | 409 | `IDEMPOTENCY_KEY_REUSED` |
| Checkout already converted into an order | 409 or authorized replay per contract | `CHECKOUT_ALREADY_CONVERTED` |
| Quote unusable or business prerequisites unmet | 409/422 per API contract | `QUOTE_INVALID` / `ORDER_PREREQUISITE_FAILED` |
| Authorization service temporarily unable to evaluate | 503 per retry contract | `AUTHORIZATION_UNAVAILABLE` |

Do not distinguish details like "paymentMethod exists but belongs to customer X" to an actor not permitted to see that information. Clients can receive a generic error; internal logs carry appropriate reason codes for investigation.

A success response should only contain data the actor is allowed to read, such as `orderId`, initial state, and appropriate total info. Do not return payment tokens, other accounts' data, or full decision inputs.

### 13.2. Auditing order creation decisions

Success audits should link:

- Actor/service identity, named customer, and on-behalf-of basis if applicable.
- Tenant/store, checkout, quote, order, and relevant revisions/snapshots.
- Purchasing/payment account referenced by appropriate identifiers, without secrets.
- Authorization policy version, approval decision, and decision timestamp.
- Permitted action, initial state, and correlation ID.

Audit does not replace authorization, but it distinguishes self-orders, staff on-behalf-of orders, and system jobs. The audit record confirming successful creation must commit together with the order in the local model.

Denial or failure logs may need to persist even if the business transaction rolls back; design that write path separately and distinguish it from success audits. Do not log access tokens, session cookies, sensitive payment data, or entire requests in general logs.

## 14. Testing business logic attack scenarios

The following matrix is a test plan for the implementation. It does not imply that the pseudocode and schema in this lesson have been executed or passed tests.

| Scenario | Action | Expected observation |
| --- | --- | --- |
| Valid self-order | Valid checkout, quote, resources, and state | Creates one `PENDING_PAYMENT` order per example |
| Unauthenticated | Call login-required endpoint | No order or resource side effects created |
| Swap customer | Add another user's `customerId` to request | Subject is not changed without authorization |
| Another's checkout | Swap `checkoutId` while keeping actor | Rejected by object-level authorization |
| Another's quote | Mix An's checkout with Bình's quote | No order created based on out-of-relationship quote |
| Cross-tenant | Change header/store context or resource ID | Relationship properly checked, no cross-tenant data mixing |
| Valid marketplace | Customer allowed to buy at public store per policy | Not falsely rejected merely for lacking internal store membership |
| Unauthorized on-behalf | `STAFF` actor with only customer-view permission | On-behalf order creation permission is not inferred |
| Valid on-behalf | Actor with valid scope and relationship | Order named to right customer, audit keeps separate actor |
| Unauthorized contract price | Select quote/price book of another enterprise | Disallowed pricing is not applied |
| Unauthorized payment method | Attach disallowed payment reference | Order not created with unauthorized reference per contract |
| Valid shared payment | Use enterprise resource under delegation | Allowed per defined relationship, without forcing owner to equal actor |
| Unauthorized saved address | Guess someone else's `savedAddressId` | Unauthorized record cannot be read/used |
| Valid gift shipment | Enter permitted new address | Not rejected merely because recipient name differs from buyer |
| Mass assignment | Add `status=PAID`, `approved=true`, `createdBy=admin` | Internal fields not modified and workflow not bypassed |
| Bypass approval | Call order creation during `AWAITING_APPROVAL` | Order not created as ready |
| Wrong content approved | Approve old revision then change quantity/address/billing account | Old approval not arbitrarily applied to new snapshot |
| Exceeding authority | Staff creates order above server-calculated limit | Rejected or routed to approval workflow per policy |
| Splitting to exceed shared budget | Multiple orders using cumulative limit | Limit updated atomically per chosen rule |
| Concurrent permission revocation | Order creation races with relationship revocation | Result follows effective point/consistent protocol, not unbounded cache |
| Concurrent checkout edit | Change customer/resources during creation | Only created from valid snapshot, no mixing of two revisions' data |
| Retry after lost response | Commit then resend with same key | Same `orderId`, no new side effects created |
| Same key different request | Change checkout/quote/revision | Key conflict |
| Two keys same checkout | Two concurrent requests converting same source | Only one order per business key |
| Replay after losing permission | Revoke read or creation permission per contract | No result leaked when read permission lost; no new order created |
| Permission system failure | Policy evaluator timeouts/exceptions | Does not fall back to default allow |
| Via internal API/job | Send payload with forged `actorId` or missing source scope | Checks not bypassed because request is internal |
| Invalid guest capability | Use capability of another checkout or expired capability | Order not created via out-of-scope guest permission |
| Failure after insert | Inject error during checkout transition or outbox write | No partially succeeded order in local transaction model |
| Duplicate consumer delivery | Deliver `OrderCreated` multiple times | Does not double-charge/fulfill or treat event as unconditional permission |

For authorization tests, set up at least two customers, two tenant/store scopes, private resources, and permitted shared relationships. Include valid allow cases to avoid "security" by rejecting every request.

For concurrency tests, use independent connections/transactions with barriers/latches at check and write points. Do not merely call the API sequentially and conclude TOCTOU has been tested.

Beyond status codes, verify the order, stored customer/actor, monetary and shipping snapshots, checkout revision, reservations, limits, audit, and outbox. For rejected requests, no unauthorized order, charge, or allocation may occur.

Useful invariants to check:

```text
Every committed newly created order:
    has an actor/source identity authenticated per flow type
    had permitted order-creation and resource-usage relationships at the decision point
    is bound to the exact approved checkout, quote, and snapshot

For the one-checkout–one-order model:
    number of orders per (tenant, checkoutId) <= 1

Repeated requests/events:
    create no additional side effects for the same business intent

Successful order creation:
    does not imply payment is captured or shipment is permitted
```

## 15. Design takeaways to remember

Order creation authorization starts from the source resources and the relationships among them, because the new order does not yet have an owner to check. Clearly define **who is acting**, **for whom**, **within what scope**, and **which resources may be used**.

Login, roles, or a valid ID are only part of the data. The order-creation decision must also check state, authority, approvals, and the actual snapshot being ordered, while protecting against concurrent changes at the decision point.

DTOs constrain caller intent, domain services enforce policy, transactions and data constraints protect consistency, and idempotency handles retries. Creating an order only opens the next workflow step; permission to capture payment, confirm, and ship continues to be verified at each corresponding action.
