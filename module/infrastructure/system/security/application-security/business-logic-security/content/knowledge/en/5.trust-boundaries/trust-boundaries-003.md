# Service to service boundary

## 1. An internal request still needs a business basis

A multi-service system often uses secure connections, workload identities, or tokens to verify the caller. Those mechanisms tell you which service is calling. They do not fully answer whether that service is allowed to request this action on this order.

For example, `order-service` may be permitted to request payment creation. That does not mean it can arbitrarily choose any tenant, amount, or approval outcome and demand that `payment-service` accept it.

The service–service boundary is where one component receives a request or assertion from another component and decides whether to treat it as authoritative basis.

> Permission to call an API and authority to assert a business fact are two things that must be determined separately.

This lesson belongs to the **Trust Boundaries** chapter and focuses on preserving business invariants when data and authority cross synchronous calls, messages, retries, and services with distinct roles.

Learning objectives:

- Distinguish service identity from initiator identity.
- Identify which service has authority over which facts.
- Bind permissions, approvals, and quotes to the exact object/version.
- Design checks at the service that owns the effect.
- Preserve invariants under timeouts, duplicate messages, and concurrent changes.

## 2. Running example: order requiring approval before payment

An enterprise purchasing platform has:

| Service | Authoritative facts or state |
| --- | --- |
| `order-service` | Order, owning tenant, content, and business version. |
| `pricing-service` | Accepted quote and quote validity conditions. |
| `approval-service` | Approval decision for specific content, approver, and policy. |
| `payment-service` | Payment operation, external interaction ID, and reconciled outcome. |
| Permission/org service | Memberships, grants, or organizational facts within assigned scope. |

A user-facing API may orchestrate calls, but does not thereby become the authoritative source for every type of fact.

```mermaid
flowchart LR
    U[User] --> A[API / order-service]
    A --> P[pricing-service]
    A --> V[approval-service]
    A --> M[payment-service]
    M --> X[Payment provider]
    P --> Q[(Quotes)]
    V --> G[(Approval decisions)]
    M --> O[(Payment operation)]
```

An illustrative policy:

1. Payment amount must belong to an accepted quote for the exact content.
2. Order must have an active accepted approval for the exact version.
3. Actor must have permission to request payment in the corresponding tenant.
4. Each payment obligation creates only one active operation per the model.
5. Payment confirmation events must come from the appropriate source and transaction.
6. Retries must not create additional collection obligations.

Services may be organized differently in a real product. What must be preserved is clear responsibility and authority contracts.

## 3. Four verification layers on a call

| Layer | Question | Example |
| --- | --- | --- |
| Channel protection | How is exchanged data protected? | Connection meets infrastructure security mechanisms. |
| Caller authentication | Which service is calling, in which environment? | Production principal of `order-service`. |
| Authorization | Which actions may the caller perform, for which object/tenant? | Allowed to request payment for orders in valid scope. |
| Business validity | Does the request match state, version, evidence, and limits? | Quote and approval match the order version. |

One layer does not replace the others:

- A secure channel does not decide permissions on an order.
- A valid token does not make every field in the body authoritative.
- A `payment.initiate` scope does not prove approval was granted.
- Content approval does not replace the requester's permission.

"Internal network" is also not a business role. A bug in a service, a leaked credential, or an overly broad call path can still produce an internal request that is valid at the transport layer yet violates business rules.

## 4. Who is calling and on whose behalf are they acting?

### 4.1. Service principal

A service principal is the technical identity of the calling component. It must be identified through a verified authentication mechanism, not from a header like `X-Service-Name` that any caller can set.

Typically relevant details:

```text
callerServiceIdentity
environment / trust domain
allowedAudience
allowedActions
credentialReference
```

Credentials can be rotated while the service's business identity remains unchanged. Do not use raw secrets or tokens as identifiers in audits or idempotency keys.

### 4.2. Initiator and delegated authority

A call may signify:

- The service performing an assigned duty itself, such as a policy-based renewal job.
- The service acting on behalf of an authenticated user.
- The service continuing to process a previously accepted command.
- The service receiving and forwarding a report from a partner.

Identify which model applies. If a request originates from a user, `order-service` must not turn its own privileges into administrative privileges for that user.

```text
User U
    → order-service
    → payment-service

Must preserve:
  calling service = order-service
  initiator = U, if verified
  tenant and delegated scope
  permitted action
```

A self-declared `userId` or `onBehalfOf` field in the body is insufficient to prove delegation authority. An appropriate context propagation/verification mechanism or authorization decision from an accepted source is required.

### 4.3. Restricting authority along the call path

When acting based on user delegation, effective authority should remain within the scope allowed by both the caller and the delegation, and then remain subject to the receiving service's policy.

A service with broad technical calling privileges must not use those privileges to exceed the initiator's limits.

For automated tasks not tied to a user, use the service privilege dedicated to that task and the corresponding business basis. Do not impersonate an admin user to let every job pass the same check.

### 4.4. Headers and tokens must match the right context

If the system uses identity headers from a gateway or proxy, untrusted ingress paths must be handled so callers cannot forge those headers. The receiving service must know which source is authorized to establish context, even if direct call paths exist.

If using tokens, verify attributes per the chosen mechanism, such as issuer, audience, validity, and scope. A token issued for service A is not automatically valid for service B simply because they belong to the same system.

Correlation IDs aid tracing, not identity or authorization evidence.

## 5. Authoritative sources and authority to assert facts

A trust contract should specify each fact clearly:

| Assertion received | Acceptable basis | What is insufficient |
| --- | --- | --- |
| Order belongs to tenant T | Snapshot/record from the order-owning service, matching ID and version. | `tenantId` in the body from any caller. |
| Total is X, currency C | Quote or calculation accepted by policy. | Total computed by client or non-authoritative service. |
| Order is approved | Decision matching object, content, and policy from approval source. | `approved=true` sent by orchestrating service. |
| Caller may act for U | Verified context/delegation within the right scope. | A user ID forwarded verbatim. |
| Payment succeeded | Outcome from payment-owning service, transaction reconciled. | Same-named event emitted by an unauthorized producer. |

There are multiple ways to pass basis:

- The receiving service reads directly from the authoritative source API.
- The caller passes a reference for the receiving service to verify.
- The caller passes a snapshot or evidence protected by an appropriate source.
- The receiving service maintains a projection from a controlled event stream.

Each approach has limitations regarding freshness, validity, and revocation. Whichever approach is chosen, that contract must be explicitly stated.

### 5.1. Signed evidence still needs content verification

Integrity-protected evidence must still match:

```text
accepted issuer
permitted audience/action
tenant
orderId and businessVersion
quoteId / approvalId
amount and currency, if within decision scope
validity period
revocation status per policy
```

A signature does not prove a value reflects reality if the authoritative source itself was abused or supplied wrong data. Designs must state trust assumptions and use separation of duties/reconciliation where the business requires.

### 5.2. Right source but wrong version is still dangerous

Suppose:

1. Quote Q is for order version 7.
2. Approval decision A is also for version 7.
3. The order is edited to version 8.
4. The caller sends Q, A, and the current order ID for payment.

All references may exist and come from the right sources, yet the combination is invalid.

The service creating the effect must verify linkages:

```text
quote.orderId == order.id
approval.orderId == order.id

quote.businessVersion == order.businessVersion
approval.businessVersion == order.businessVersion

quote.tenantId == order.tenantId
approval.tenantId == order.tenantId
```

Validity and policy conditions are also required. Comparing IDs/versions alone does not prove the approval has not been revoked.

### 5.3. Right source does not always mean fetching the latest price

A locked quote may be the valid basis for an order even if the current catalog has changed. Automatically pulling the latest price in the payment service could charge the customer an amount they never agreed to.

Define the quote's "price-lock" authority, expiration, and re-approval rules. Correctness depends on the agreed version, not merely the freshness of a record.

## 6. Service call contracts must carry scoped intent

A command might contain only references and the caller's expected version:

```java
record InitiatePaymentCommand(
    UUID orderId,
    long expectedBusinessVersion,
    UUID quoteId,
    UUID approvalId,
    String businessOperationId
) {}
```

Caller context is constructed separately from authentication/authorization mechanisms. The command must not self-declare service identity or paid status.

Illustrative HTTP example:

```http
POST /internal/payment-operations
Content-Type: application/json

{
  "orderId": "order-821",
  "expectedBusinessVersion": 7,
  "quoteId": "quote-116",
  "approvalId": "approval-390",
  "businessOperationId": "pay-order-821-v7"
}
```

In this example, the payment service establishes the amount from accepted basis. If the API allows the caller to send an amount for reconciliation, that value must still be checked against the authoritative source.

Each reference must be checked for permissions and linkage. Switching from sending a boolean to sending an ID does not automatically create a guarantee.

A complete contract also specifies:

- Permitted source states for calling.
- Version policy and evidence validity.
- Operation ID / idempotency key scope.
- Whether the response means "accepted" or "completed."
- Which errors are retryable and which identifier retries must preserve.
- Behavior when outcomes are uncertain or verification sources are unavailable.

## 7. Verification at the service owning the effect

A gateway or orchestrating service may check early to improve user experience. The service creating the effect still needs to enforce its authorization and business contract.

For instance, `payment-service` should not accept every request merely because it comes from `order-service`. It must determine:

1. The caller is allowed to request this type of payment.
2. Initiator context or service authority is appropriate.
3. Order and tenant are within permitted scope.
4. Version, quote, and approval match one another.
5. Valid basis exists for the effect about to be created.
6. No existing operation violates the invariant.
7. Resulting state is persisted and emitted consistently.

Repeating every calculation in every service is not strictly required. A decision from an authorized source can be accepted, provided the receiving service verifies the source, scope, and linkage of that decision.

### 7.1. Do not pass an "already checked" flag down the entire chain

A payload such as:

```json
{
  "orderId": "order-821",
  "validated": true,
  "approved": true,
  "tenantId": "tenant-a",
  "amountMinor": 1000000
}
```

does not say who checked, what was checked, based on which version, or whether it is still valid.

If every service trusts this flag, a bug at the start of the chain can become authority to create effects at the end of the chain. Instead, use references/evidence with explicit source and scope, or re-verify at the appropriate source.

### 7.2. The receiving service's privileges must not be hijacked by the caller

A service may hold broad credentials to databases, data stores, or payment providers. When receiving a request, it must restrict the effect according to the caller and command.

This prevents confused deputy attacks: a privileged component being used as an instrument to execute out-of-scope requests for a caller.

Do not let callers arbitrarily choose target accounts, tenants, actions, or data sources simply because the receiving service has access to them.

## 8. Cross-service TOCTOU: reading validly can still be used invalidly

A remote check may be true when the response is returned, yet state changes before another service creates the effect.

```text
T1: payment-service reads active approval.
T2: approval-service revokes approval.
T3: payment-service initiates payment using T1 data.
```

A database transaction inside `payment-service` cannot prevent T2 in another database.

### 8.1. Decision semantics must be chosen

Designs may choose different contracts:

| Contract | Meaning | What must be protected |
| --- | --- | --- |
| Valid snapshot for an accepted operation | After a commitment milestone, the decision may complete under locked terms. | Commitment milestone, version, and scope cannot be altered arbitrarily. |
| Time-bounded authority | Decision is usable within a defined window and conditions. | Expiration, object binding, replay, and revocation policy. |
| Confirm/consume authority at source | Authoritative source records that the authority is used for a specific operation. | Atomic grant/consumption and stable link to operation. |
| Single owner of the final invariant | Authoritative component decides and holds state to prevent conflicts. | Every effect-creating path must go through that guarantee. |

Options do not share the same revocation guarantees. One cannot promise "revocation takes effect everywhere immediately" while relying solely on an unexpired snapshot or cache.

### 8.2. Single-use authority requires state or appropriate consumption mechanism

Signed evidence tied to an operation does not by itself guarantee single use. The receiver or issuer must record usage, using a business key or equivalent mechanism.

If a decision only allows collecting an amount for order version 7, keep that binding across operation creation, retries, and result handling. Do not allow reuse to collect for version 8 or another tenant.

### 8.3. Expiration can occur while a request is in flight

Define when validity is evaluated: upon request receipt, upon operation acceptance, or when creating the final effect. A request arriving before the deadline that waits in queue is not necessarily permitted to execute after the deadline.

Policy must distinguish authority locked for an accepted operation from requirements that must remain valid at time of use. Avoid letting this behavior depend randomly on thread wait or transaction times.

## 9. Retries, timeouts, and a stable business operation

### 9.1. A call may have succeeded before timing out

```text
order-service sends request.
payment-service creates operation and commits.
Response is lost.
order-service retries.
```

If a retry creates a new operation, the customer may be charged twice.

Idempotency scope must be defined, for example:

```text
(callerIntegration, tenantId, action, idempotencyKey)
```

Same key and same business content must map to the same operation per contract. Same key with different content must be detected.

In addition, a business key is needed—such as the payment obligation for the exact order/version—because the caller can change the key. The key must accommodate installment payments or multiple payment attempts if supported by the product.

### 9.2. Distinguish operation from attempt

- **Business operation:** stable business obligation or operation.
- **Attempt:** a single send/communication try to execute or query the outcome of that operation.
- **Correlation ID:** aids tracing the processing chain.
- **Message ID:** identifies a message per the messaging contract.

Retries may have different attempt/correlation IDs while still belonging to the same operation. Changing every identifier on every retry destroys the ability to recognize duplicate effects.

### 9.3. Deduplication and operation creation must be coordinated

Inside the service owning the effect:

```text
Begin local transaction.
Check/claim request identifier with corresponding content.
Find or create operation by business key.
Record accepted state and used basis.
Write outbox if downstream calls are needed.
Save idempotency result.
Commit.
```

If marking "processed" before saving the operation in an unprotected step, a failure between steps can drop valid work. If recording deduplication only after calling an external party, a mid-flight failure can create duplicate effects.

Before returning a stored result, check appropriate permissions. Knowing an operation ID or idempotency key does not grant permission to read another tenant's transaction.

### 9.4. Do not use retries to bypass business failures

Timeouts or transient errors may warrant retries per policy. Lack of permission, version mismatch, or approval mismatch must be handled according to business semantics, not retried endlessly in hopes of slipping through.

Retry limits and rate limits help protect capacity. They do not replace permissions, state, and deduplication keys.

## 10. Boundaries across message brokers and events

A message broker introduces another intermediary. Authenticating a connection to the broker does not prove a producer is authorized to emit every type of business event.

For example, only an accepted approval source has authority to assert an `OrderApproved` decision. An email-sending service must not emit that event to unlock payment.

Define:

- Which producer may send which commands/events.
- Which consumer may read that data.
- How source and identity in the envelope are verified.
- Message schema, tenant, aggregate, version, and scope.
- Behavior on duplicates, delays, out-of-order delivery, or missing steps.

A field `source="approval-service"` editable by any producer is insufficient proof of origin. Transport mechanisms, publish permissions, or message protection must substantiate source assertions.

### 10.1. Commands differ from events

A **Command** requests performing an action and can be rejected.

An **Event** describes what has occurred under the authority of the emitting source.

Renaming a command into an event that sounds already completed does not permit skipping checks. Consumers must know whether that source has authority to assert a fact or is merely reporting a request.

### 10.2. Outbox does not create system-wide exactly-once delivery

An outbox ensures message publication intent is written in the same transaction as local data. Messages can still be redelivered. Consumers need their own idempotency and invariants.

A unique event ID also does not prevent two different events from requesting the same non-repeatable effect. Guarantees must reach the business identifier where the effect is created.

### 10.3. Stale events and newer state

A payment-succeeded message may arrive after another message due to delay. State should not be assigned solely by arrival order.

Reconcile against operation, version/cycle, and state model. Historical facts can be recorded without rolling back current state or reactivating a finished operation.

Producer timestamps do not establish total ordering across services. Use guaranteed scoped versions/sequences or query authoritative sources when needed.

## 11. Background jobs and permissions changing over time

A job may be accepted while the user still holds permission yet execute after membership or subscription has changed.

The system must decide:

- Does permission at acceptance time allow completion?
- Must permissions be re-checked before sensitive effects?
- Who is allowed to retrieve results after job completion?
- How does permission revocation affect retries?

Storing initiator context and acceptance basis aids tracing. Retaining the original user token indefinitely is not strictly necessary; continuation context must have explicit scope and policy.

A worker still has its own service identity. It must not turn every queued job into a superuser command.

If permission expires while queued, the system may reject, route for review, or complete per locked authority depending on business rules. The behavior must be an intentional decision.

## 12. Distributed failures, compensation, and reconciliation

A workflow may succeed in service A yet remain incomplete in service B.

For example:

```text
Budget reserved.
Payment requested.
Unknown whether payment provider collected funds.
Orchestrator process stopped.
```

One must not assume all resources can be released and recreated from scratch if an external effect may already have occurred.

### 12.1. Rollback does not automatically span across services

Rolling back one service's database does not cancel a committed transaction in another service or funds already collected externally.

Compensation is a new business action, such as releasing a reservation or requesting a refund. It has its own preconditions, permissions, and failure modes.

A multi-step workflow may need to coordinate local transactions and compensations via a saga model. That model does not automatically make all steps globally atomic.

### 12.2. Reconciliation by operation and authoritative source

Reconciliation should help determine:

- Which operations were accepted.
- Which effects actually occurred.
- Which events or projections are missing.
- Whether duplicate or ungrounded effects exist.
- Which recovery action is safe given current state.

Do not create a new operation merely because an old operation is uncertain. Keep the reference to query outcomes and handle discrepancies.

### 12.3. Missing basis is not a license to grant access

If the authorization service or verification source is unavailable, do not default to `approved=true` to keep the flow running.

Within policy scope, the system may use still-valid verified basis, queue the request, or reject actions lacking sufficient basis. The choice depends on risk level and the designed validity contract.

Distinguish "not yet permitted to start a new effect" from "outcome of an already-sent effect is unknown." The two situations require different handling.

## 13. Auditing and data crossing the boundary

An effect-creating decision should connect:

```text
callerServiceIdentity
verifiedInitiator / delegationReference, if any
tenantId, orderId, businessVersion
quoteId, approvalId, policyVersion
businessOperationId, attemptId, messageId
decision, reasonCode, serverTimestamp, correlationId
```

Not every request needs to log every field. Choose sufficient facts to explain decisions and reconcile according to sensitivity.

Distinguish verified fields from caller-declared fields. If storing a user ID solely to trace a report source, do not present it as an authenticated identity.

Avoid logging tokens, secrets, or unnecessary sensitive payloads. A correlation ID can link logs without duplicating entire requests across services.

Read scopes must also be protected. A service allowed to create operations does not automatically have permission to read all invoices, user data, or results of other tenants.

Listing, search, export, and result-download APIs must be subject to appropriate data policies. Protecting creation endpoints while leaving lookup endpoints open still exposes business assets.

## 14. Service–service boundary test matrix

| Scenario | Outcome to prove |
| --- | --- |
| Caller unauthorized for function | No operation created or downstream command emitted. |
| Token for different service/environment | Rejected outside issued context. |
| Spoof service or user via header/body | Does not become an authorized identity. |
| Service authorized but initiating user lacks permission | Service privileges are not used to exceed delegation scope. |
| Automated job with dedicated scope | Performs only granted task, does not impersonate admin. |
| Tenant A order paired with tenant B approval | Rejected, no effect created. |
| Version 8 order uses version 7 quote/approval | Does not use basis for wrong content. |
| Evidence from right source but wrong audience/expired | Rejected even though source verified. |
| Current price differs from locked quote | Follows pricing policy and approval requirements. |
| Revoked between read and effect creation | Behavior matches published lock/revocation contract. |
| Two requests with same key run concurrently | Same operation per contract, no duplicate effects. |
| Same key, different payload | Conflict detected, old semantics not overwritten. |
| Different key but same non-repeatable obligation | Business key and state still prevent duplicate effects. |
| Commit succeeds but response lost | Retry retrieves the same operation. |
| Unauthorized producer emits approval event | Does not create out-of-scope business truth. |
| Duplicate or out-of-order message | Does not multiply effects or erroneously roll back state. |
| Worker runs after membership/grant change | Follows authorization evaluation-time policy. |
| External effect succeeds but response lost | Keeps same operation with reconciliation path. |
| Verification source temporarily fails | Does not self-elevate or skip mandatory evidence. |
| Look up operation of another tenant | Does not expose results even if caller knows ID. |

### 14.1. Testing both contracts and invariants

Contract tests help detect schema changes, required fields, and response semantics. They do not prove authorization or correctness under concurrency.

Integration tests should observe operations, outbox, inbox, and simulated external effects. A `403` or `409` response is insufficient if a payment message was already sent before the error was returned.

### 14.2. Injecting faults at meaningful points

Simulate:

1. Approval source returns result then permission is revoked.
2. Service creates operation and commits, then response is lost.
3. Producer crashes after commit before sending outbox.
4. Consumer crashes after applying before acknowledging message.
5. External provider succeeds but response times out.
6. Old worker continues running after config/permission changes.

Each case needs an expected outcome per contract. "Eventually retries" is insufficient if retries can create additional business obligations.

### 14.3. Do not test only services in isolation

Unit tests can verify a policy function returns the right result. Boundary bugs often lie in service A interpreting a field differently from service B, or a validity assumption failing to hold across the next step.

Representative end-to-end flows across critical boundaries must be tested, including rejection and recovery cases. Local invariants involving the database still need testing of locks, constraints, and transactions at the appropriate level.

## 15. Applied exercise

A system has the flow:

```text
User API
    → order-service
    → payment-service
    → payment provider
```

`payment-service` accepts requests from the internal network and receives `userId`, `tenantId`, `amount`, and `approved=true` in the body. On timeout, `order-service` generates a new request ID and retries. Payment-succeeded messages can be published by any internal producer onto the same topic.

Redesign it:

1. Identify calling service identity, initiator, and each party's source of authority.
2. List which service has authority over orders, quotes, approvals, and payment outcomes.
3. Replace self-declared flags with clearly scoped references/evidence.
4. Bind tenant, version, amount, and currency into a single accepted decision.
5. Define a stable operation across retries and a business key against duplicate effects.
6. Choose a contract for when approval is revoked before payment is accepted.
7. Restrict producer authority and verify messages at the consumer.
8. Write one wrong-tenant test, one wrong-version test, and one post-commit lost-response test.

Self-assessment hints:

- No step treats "internal" as full authority.
- Service identity and user/delegation context have distinct verification sources.
- The service owning the effect knows why the request is permitted.
- Valid source but wrong object/version is still rejected.
- Retries and duplicate messages do not create extra effects.
- Uncertain outcomes have a query/reconciliation path rather than being masked by a new operation.
- Freshness and revocation requirements have concrete enforcement mechanisms.

## 16. Key takeaways

The service–service boundary requires a contract covering **identity, permissions, data authority, objects, versions, and expiration**. A receiving service should rely only on assertions that the sending source is permitted to provide within that scope.

Channel protection and service authentication are foundational. Object-level authorization, content-bound evidence, state machines, stable operations, and local transactions prevent business meaning from being lost across multiple steps.

In distributed processing, accurately express what is known: received, accepted, or externally effected. Retry, revocation, compensation, and reconciliation contracts must preserve invariants even when individual calls do not complete in the expected order.
