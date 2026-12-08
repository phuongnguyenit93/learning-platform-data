# Partner integration actor

## 1. A partner integration is a business actor

In a system with external connections, a partner can initiate requests, report outcomes, or request data changes via APIs, webhooks, messages, or file imports. Those actions directly impact workflows such as order intake, delivery, billing, or refunds.

A **partner integration actor** is an actor representing an external partner when their software interacts with the system under a defined authority contract.

In this lesson, an actor is understood as a subject performing a business action. An actor can be a person or software; for partner integrations, the direct caller is usually software, yet the action must be attributed to the right partner organization and integration identity.

A partner connection must answer:

- Which organization is calling, through which technical identity?
- Are they acting for themselves or delegated by a tenant?
- Which objects may they read, propose, or modify?
- Which facts do they have authority to report?
- Which decisions still belong to the system or another subject?
- When messages are retried, arrive late, or credentials leak, which invariants must continue to hold?

An authenticated connection does not make the entire payload business truth. A valid partner can still send the wrong object, report an inaccurate state, attempt privilege escalation, or be hijacked.

After this lesson, you should be able to build a partner actor profile, define permission scopes, design command/event handling paths, and write corresponding logic-abuse tests.

## 2. Running example: delivery partner

A commerce platform engages partner **FulfillCo** to fulfill certain deliveries. The platform serves multiple tenants that are independent merchants.

The partner is permitted to:

- Read the necessary data subset of deliveries assigned to them.
- Accept assignments.
- Report pickup for transit.
- Submit delivery reports and proof per policy.
- Look up processing outcomes of that integration's own messages within permission scope.

The partner does not have authority to independently:

- Change item prices or the price the customer must pay.
- Approve discounts, refunds, or payouts to merchants.
- Reassign tasks to another partner.
- Read deliveries not assigned to them.
- Impersonate a tenant administrator.
- Set a final state if the workflow requires a separate verification step.

Tenant IDs, partner IDs, and assignment IDs in payloads are merely references to validate. True authority comes from the authenticated identity, delegation relationships, and server-side assignment records.

### 2.1. Sample actor profile

| Attribute | Illustrative content |
| --- | --- |
| Partner organization | FulfillCo |
| Integration identity | A stable integration principal for production connectivity |
| Legitimate objective | Receive and update progress on assigned deliveries |
| Channel | Partner API and outcome messages |
| Data scope | Assigned tasks, still under valid relationship, permitted data fields |
| Actions | Read assignment, accept, report in-transit, report delivery |
| Authority source | Integration configuration, tenant grants, and assignment relationships |
| Supplied facts | Operational reports and delivery proof belonging to the trip |
| Risks | Cross-tenant access, updating stale tasks, false delivery reporting, event replay |
| Upon revocation | Stop accepting new actions per policy and handle pending messages under defined rules |

Such a profile evaluates the integration in business terms rather than only knowing "an API key was issued."

## 3. Distinguishing organization, principal, and credential

### 3.1. Three identity layers

| Layer | Meaning | Example |
| --- | --- | --- |
| **Partner organization** | Organization holding business accountability. | FulfillCo |
| **Integration principal** | Software identity recognized and authorized by the system. | FulfillCo's production connection |
| **Credential** | Means of proving authority to use that identity. | Key, certificate, or protocol-appropriate authentication credential |

One principal can have multiple credentials during key rotation. One organization can have multiple principals for different environments or functions.

Do not use the current key as the partner's sole business identifier. During key rotation, assignment ownership, idempotency ledgers, and audit trails must still bind to the contractually stable identity.

Conversely, do not assume all principals of the same organization share the exact same permissions. Read-only connections, production connections, and support tools can have different scopes.

### 3.2. Partner software may carry an initiator

A request may originate from a partner employee operating their application:

```text
Partner employee
    -> partner application
    -> integration principal
    -> business platform
```

The system may store an `externalOperatorReference` for traceability. However, that value does not automatically become an authenticated internal user.

If business logic requires authority delegated from a specific user, a mechanism verifying that delegation relationship must exist. An `onBehalfOfUserId` field in the body is insufficient to impersonate a user.

Audit should distinguish:

- The direct principal authenticated by the system.
- The corresponding partner organization.
- The delegating subject if verified.
- The operator reference provided by the partner, with an appropriate trust level.

## 4. Permission scope: which partner, for which tenant, on which assignment?

The decision can be modeled as:

```text
allow(partnerPrincipal, action, assignment) =
    principal is currently valid
    AND integration is permitted to perform action
    AND tenant allows this integration relationship
    AND assignment is currently assigned to the right partner
    AND action is valid in the current state and version
    AND additional business conditions are satisfied
```

This is an analytical model; permission storage and implementation may vary.

### 4.1. Functional scope must pair with object scope

A scope such as `shipment.events.write` may allow calling the event submission feature. It does not prove the caller can update every shipment.

The system must still check the specific object:

```text
assignment.partnerOrganizationId == authenticatedPartnerOrganizationId

assignment.tenantId is within the applicable delegation scope

assignment.id and fulfillmentAttemptId match the current assignment relationship
```

If a partner swaps the assignment ID in the URL and modifies another party's task, that is missing object-level authorization. Using unpredictable UUIDs does not replace this check.

### 4.2. Client-selected tenant must be cross-checked

A partner may serve tenants A and B, yet not every credential is authorized for both. A tenant header or field only indicates the requested context.

The server must cross-check simultaneously:

- Does the principal have a grant for that tenant?
- Does the assignment actually belong to that tenant?
- Is the assignment assigned to this partner organization?
- Does the action type fall within the grant scope?

Checking only one of these relationships easily leaves gaps. For example, a partner permitted to connect to tenant A still cannot read every order unassigned to them within tenant A.

### 4.3. Partners calling on behalf of tenants and confused deputy risk

The platform usually has broader internal permissions than a partner. If an endpoint accepts `tenantId`, `orderId`, and an action and executes using a system account without checking the caller's scope, the platform can become a **confused deputy**: a privileged component tricked into performing work beyond the requester's authority.

An internal service permitted to update any order still needs to know which partner requested it and how far it is permitted to act. Passing a request through an extra service does not expand the caller's valid permissions.

## 5. How far can partner assertions be trusted?

| Fact/parameter | What the partner can supply | What the server must establish or verify |
| --- | --- | --- |
| Assignment ID | Assignment to act upon. | Assignment exists, belongs to in-scope tenant and partner. |
| Event type | Accept, pickup, delivery reports. | Event type is permitted and valid per workflow. |
| Occurrence time | Operational time recorded by partner. | Value domain, acceptable skew, how it is used in decisions. |
| Delivery proof | Reference or content per contract. | Proof binds to exact assignment, origin, and quality/acceptance criteria. |
| Proposed shipping fee | Quote or proposed charge if permitted. | Effective price and approval conditions per policy. |
| Tenant/partner ID | Reference data if in contract. | Identity and relationships from authenticated context. |
| Refund/payout outcome | Only when a corresponding reporting flow exists. | Do not automatically treat operational reports as financial approvals. |
| Final state | Intent or report per contract. | State transition decision executed by authoritative system. |

A partner may be the authoritative source for one kind of report under contract, yet not the source of truth for every downstream consequence.

For example, a delivery message with a valid signature proves the message came from the matching identity per configured mechanism. It does not prove the package reached the right person. The workflow still depends on proof, reconciliation, and the level of risk accepted by the business.

## 6. Invariants and state machine for partner integrations

### 6.1. Sample invariants

```text
I1. Partner only reads/writes objects within granted scope and valid assignment.

I2. Payload cannot change actor, owning tenant, assigned partner,
    price, or out-of-scope approval decisions.

I3. An update only produces a valid state transition
    on the exact assignment and execution version/cycle.

I4. Reprocessing the same message creates no additional business effects.

I5. Stale events must not overwrite newer decisions
    or mistakenly update a different fulfillment attempt.

I6. Partner reports only produce policy-permitted consequences;
    independent approval steps remain intact.

I7. Revoked permissions take effect per defined timing contract.

I8. Every effect can be traced back to principal, object, origin, and decision.
```

### 6.2. Separating delivery report from final confirmation

```mermaid
stateDiagram-v2
    [*] --> ASSIGNED
    ASSIGNED --> ACCEPTED: Partner accepts
    ACCEPTED --> IN_TRANSIT: Valid pickup reported
    IN_TRANSIT --> DELIVERY_REPORTED: Report and proof submitted
    DELIVERY_REPORTED --> DELIVERED: System verifies per policy
```

This is an illustrative workflow, excluding failed delivery, cancellation, partner reassignment, and re-delivery.

In this model, the partner is allowed to report `DELIVERY_REPORTED`; authority to establish `DELIVERED` belongs to the verification step. If a product trusts a partner enough to self-confirm delivery, that must be an explicitly granted permission with corresponding conditions, not an accidental side effect of binding a `status` field.

Each re-delivery needs an identifier or version sufficient to distinguish attempts. Events from an old delivery attempt must not apply to a new attempt merely because they share the same `orderId`.

## 7. Request intake: technical identity precedes business data

A processing path can be layered as:

1. Size limits and format handling per contract.
2. Verification of connection authentication credentials.
3. Mapping to principal, partner organization, and environment.
4. Checking action type and granted scope.
5. Loading the object and checking tenant, assignment, and version relationships.
6. Enforcing business rules alongside concurrency guarantees.
7. Storing results, audit, and event emission intents if any.

Authentication mechanisms may rely on tokens, certificates, or message signatures depending on the integration. Each must be verified strictly per the chosen protocol. Possessing a secret or arriving from a familiar network address is insufficient to establish all business permissions.

### 7.1. Which fields are allowed in the command?

Example delivery report command:

```http
POST /partner/v1/assignments/asg-731/events
Content-Type: application/json

{
  "eventId": "evt-fulfillco-5821",
  "eventType": "DELIVERY_REPORTED",
  "expectedAssignmentVersion": 8,
  "fulfillmentAttemptId": "attempt-02",
  "occurredAt": "2026-11-21T03:20:00Z",
  "proofReference": "proof-210"
}
```

The command expresses only facts the partner is permitted to propose. Integration identity comes from the authentication context. Owning tenant, assigned partner, and update authority come from server-verified data.

Do not bind payloads directly to entities containing fields such as:

```text
tenantId
assignedPartnerId
customerPrice
refundApproved
payoutApproved
internalRiskOverride
```

If the partner needs to propose a related value, provide a dedicated field and operation expressing "proposal," with corresponding validation or approval.

### 7.2. Replay protection at the protocol layer and business layer

A request-signing mechanism may use send timestamps or nonces to limit copied requests. That measure does not protect business effects if the partner sends a new, validly signed request for the same event.

Distinguish:

- Time the request was sent/signed.
- Time the business event was reported to have occurred.
- Time the server received and processed it.
- Time the accepted change takes effect.

An event that occurred yesterday may be delivered today under an offline contract. That does not mean the request is permitted to use expired authentication credentials or decide current permissions based on a past date.

On retry, the protocol envelope may change per authentication requirements, yet the business event identifier must remain stable.

## 8. Duplicate, replayed, and out-of-order events

### 8.1. Idempotency contract

In the example, the message key can be defined by:

```text
(stableIntegrationId, eventId)
```

The scope must be explicitly agreed upon. If the source guarantees event ID uniqueness only within each subsystem, add the subsystem identifier to the key. Do not assume all IDs are globally unique.

A processing record should link:

```text
principal/integration
eventId
assignmentId
fulfillmentAttemptId
businessPayloadFingerprint
processingState
resultReference
receivedAt
```

Same key and same business content must be treated as the same message. Same key with different content must be rejected or handled via a defined event-correction mechanism, not silently overwritten.

The fingerprint should include business-meaningful fields with clear normalization. Request signing timestamps, correlation IDs, or keys used for rotation should not accidentally turn a retry into new business work. Signature verification and fingerprinting serve two different purposes.

Before returning a stored result, authentication policies and read permissions for the result must still be enforced. Knowing an event ID does not grant access to view data.

### 8.2. Two different event IDs can still produce the same effect

A partner may emit two messages with different IDs both reporting a single delivery outcome. Deduplicating by message ID will not detect that they represent the same business consequence.

Therefore, domain-level guarantees are also needed, such as:

- One fulfillment attempt has only one active successful delivery confirmation in the model.
- Transitions to terminal states do not repeat.
- Events creating verification tasks or follow-on effects bind to a stable decision/cycle.
- External effects receive the same operation ID on retry.

Do not apply a blanket `(assignmentId, eventType)` key to every event type. A single journey may have multiple valid transit updates. Keys and conditions must reflect the effect whose repetition must be prevented, not merely the state name.

### 8.3. Late-arriving events must not regress state

Example:

```text
Server already accepted:
  IN_TRANSIT -> DELIVERY_REPORTED

Later receives:
  ACCEPTED for the same fulfillment attempt
```

Do not set the current state to `ACCEPTED` merely because that message arrived later.

Handling options may include:

- Recording as a historical event without regressing state.
- Rejecting a transition that is no longer valid.
- Waiting for supplemental info or reconciliation if a required step is missing.
- Using source-guaranteed sequence/revision numbers within the defined scope.

The `occurredAt` time sent by the partner does not by itself create a trustworthy ordering for all decisions. Nor should every old message be mechanically discarded if it carries historical truth that needs saving.

For canceled deliveries or deliveries reassigned to another partner, both the assignment/cycle and permission validity policy must be checked. Same order does not mean every event from every delivery attempt remains applicable.

## 9. Executing commands with transactions and concurrency control

Suppose two requests both read assignment version 8:

- One request reports delivery.
- The other request reports another state or the system is changing the assignment.

If state checking and writing changes are separated, both may act on the same stale data. The system needs locks, conditional updates, or an equivalent mechanism so valid decisions hold until commit.

### 9.1. Java sketch at the application layer

```java
// Architectural illustration code, independent of specific frameworks.
record PartnerEventCommand(
    String eventId,
    PartnerEventType eventType,
    long expectedAssignmentVersion,
    UUID fulfillmentAttemptId,
    Instant occurredAt,
    String proofReference
) {}

PartnerEventResult handle(
        PartnerPrincipal principal,
        UUID assignmentId,
        PartnerEventCommand command) {

    return transaction.required(() -> {
        Assignment assignment = assignments.loadForUpdate(assignmentId)
            .orElseThrow(NotFound::new);

        // In this example, current permissions are mandatory even when retrieving a past result.
        integrationPolicy.requireActive(principal);
        access.requireCanReport(principal, assignment);
        eventPolicy.requireAllowedType(principal, command.eventType());

        InboxClaim claim = inbox.claim(
            principal.stableIntegrationId(),
            command.eventId(),
            fingerprints.of(assignmentId, command)
        );

        if (claim.isAlreadyCompletedWithSamePayload()) {
            return claim.savedResult();
        }

        assignment.requireVersion(command.expectedAssignmentVersion());
        assignment.requireAttempt(command.fulfillmentAttemptId());

        Evidence evidence = evidencePolicy.validate(
            principal, assignment, command
        );
        DomainDecision decision = workflow.acceptPartnerReport(
            assignment, command, evidence, clock.instant()
        );

        assignments.save(assignment);
        domainEvents.append(decision);
        outbox.appendFor(decision);
        audit.appendPartnerDecision(principal, assignment, decision);

        PartnerEventResult result = PartnerEventResult.from(decision);
        inbox.complete(claim, result);
        return result;
    });
}
```

What method names do not guarantee by themselves:

- `Principal` must be constructed from verified authentication mechanisms.
- `requireCanReport` must verify tenant, grant, and assignment relationship.
- `inbox.claim` must enforce uniqueness, handle same-key contention, and reject differing fingerprints; do not let execution proceed without owning claim processing rights.
- `loadForUpdate` must genuinely lock within the running transaction and coordinate with other write paths.
- `workflow` allows only transitions the partner is authorized to request.
- Evidence must bind to the right assignment/cycle and appropriate data source.
- State, inbox, local audit, and outbox in the example must be written within the same transaction boundary.

Placing the idempotency check before the version check allows a successful retry to retrieve its result without being rejected merely because the previous processing incremented the version. Yet the read permission check for the result is still executed beforehand per the example's policy.

### 9.2. Locking an object does not lock the entire permission system

If the partner's grant resides in another table or another service, locking the assignment does not automatically prevent the grant from being revoked concurrently.

Must be defined:

- Are permissions evaluated at intake time or application time?
- Is a revocation delay acceptable?
- Does grant version need checking at commit or before sensitive effects?
- When the permission source is unavailable, which actions wait and which must reject?

If immediate revocation is required, the design must provide a checkpoint satisfying that requirement. A permission cache with unexpired TTL does not guarantee immediacy.

## 10. Asynchronous processing and downstream effects

An endpoint may store the message in an inbox and return "received." A worker applies it afterward.

Distinguish:

```text
RECEIVED: message was stored per intake contract.
APPLIED: business change was accepted and committed.
REJECTED: message was not applied, with reason.
PENDING_REVIEW: requires verification or additional decision.
```

Status names may differ, yet the partner needs to know whether the response confirms intake only or confirms application. Returning "delivered" when merely storing an unverified report distorts the contract's meaning.

### 10.1. Workers still need actor context

Messages handed to workers should link to the principal, partner organization, object, and intake basis. Workers must not turn every message into an internal superuser command.

If permissions are revoked or the task is reassigned before the worker runs, policy is needed:

- Are validly accepted commands completed?
- Which action types require checking current permissions?
- Are historical reports saved without altering current state?

Storing a permission snapshot helps explain the decision at intake. It does not automatically grant indefinite authority for all future processing.

### 10.2. Outbox does not guarantee external effects happen only once

When applying a report produces a downstream event, an outbox helps store business state and message emission intent in the same transaction.

Messages can still be delivered repeatedly. Consumers must handle duplicates and guard their own invariants.

If sensitive effects follow delivery verification, such as payouts, those effects require:

- Dedicated business conditions and approvals per policy.
- A stable operation ID.
- Guarantees against creating duplicate obligations for the same decision.
- Reconciliation when external outcomes are unknown.

A partner report must not travel through a chain of services and inadvertently gain higher privileges at each hop.

### 10.3. Timeout is an unknown outcome

A partner may retry because it does not know whether the previous request committed. The platform may also time out when calling back to the partner.

Retries must preserve the identifier of the same operation and obey the idempotency contract. Do not create new effects just to obtain an easier-to-handle response.

When unsure whether an external party executed, query/reconcile or apply appropriate exception handling. Local database rollback does not undo effects that already occurred in another system.

## 11. Granting, changing, and revoking integrations

### 11.1. Registered connection does not mean tenant delegated

Two separate decisions can exist:

1. The platform recognizes and permits the partner organization to integrate.
2. A tenant permits that integration to perform a scope of its work.

Platform-level registration does not automatically create grants for all tenants. Tenant linking must be performed by an authorized subject, with an explicit scope.

A partner must not self-create this relationship merely by sending a valid tenant ID. If a tenant self-connect flow exists for partners, verify the actor has authority to grant the relationship and the requested scope is allowed.

### 11.2. Credential rotation does not change business meaning

During key rotation, two credentials may simultaneously represent one integration principal. The system must:

- Distinguish the credential used for authentication from the principal used for authorization.
- Log credential IDs needed for traceability without logging secrets.
- Keep idempotency scope stable if both credentials belong to the same event source.
- Revoke old credentials without losing business history.
- Ensure test environment credentials do not apply to production.

If each new credential creates an independent dedup namespace, an old event can be replayed via the new key and create duplicate effects.

Conversely, if two connections are genuinely independent event sources, merging them must follow an identity contract; do not merge solely because they belong to the same organization.

### 11.3. Revoking a credential differs from revoking a grant

- Revoking a credential stops that specific means from continuing to authenticate.
- Revoking a principal stops the integration identity from continuing to operate per policy.
- Revoking a tenant's grant terminates the scope delegated by that tenant.
- Reassigning an assignment changes the relationship on a specific object.

These layers do not substitute for each other. Issuing a new credential must not automatically restore a revoked tenant grant. A partner still holding a tenant grant also lacks permission to update an assignment already reassigned to another party.

### 11.4. Historical events after reassignment

Suppose FulfillCo reports a milestone for an old trip after the assignment was reassigned. The system may need to store the report for reconciliation, yet must not therefore alter the state of the current delivery.

Separate:

```text
permission to receive/store historical report
permission to modify current state
permission to trigger downstream effects
```

A partner-declared timestamp claiming the event occurred before revocation does not prove they still hold authority to perform current state changes. If policy allows retroactive updates, specific grounds and scope must exist.

## 12. Data limits, rate limits, and alternative entry paths

### 12.1. Share only the data subset serving the task

Permission to read an assignment does not mean reading the entire order or customer profile.

For example, a delivery partner may need the recipient name, shipping address, and contact info per policy. They typically do not need cost price, internal risk notes, full payment methods, or other orders of the customer.

Must check all of:

- Detail APIs.
- List and search APIs.
- Data exports.
- Evidence download URLs.
- Message status lookup endpoints.
- Error messages and logs returned to the partner.

A protected detail API paired with a list API returning the entire tenant still leaks out-of-scope data.

If using expiring URLs to download data, specify the object, scope, and granted duration; URLs must not become permanent out-of-policy read paths.

### 12.2. Error messages must be consistent with permissions

APIs need to give partners enough processing status to fix errors and retry, without exposing data of out-of-scope assignments.

Error codes can distinguish invalid data, version conflicts, or duplicate keys with differing payloads within allowed scope. For objects unreadable to the caller, the contract should avoid disclosing unnecessary details.

Internal errors should not return raw tokens, SQL queries, other tenants' data, or integration authentication details.

### 12.3. Rate limit by the appropriate actor

IP-based rate limits can help protect infrastructure, yet one partner may use multiple IPs. Multiple partners may also traverse shared network infrastructure.

Limits may be needed per integration principal, partner organization, tenant, and task type. For background processing, prevent one integration sending a flood of messages from starving other integrations.

Technical limits do not replace business invariants. A single request updating the wrong order is still wrong, even if the partner has not hit a rate threshold.

### 12.4. Batches, imports, and support tools also carry an actor

An import file or event batch must retain partner provenance and check every object per contract. Do not elevate an entire batch to admin permissions merely because it is processed offline.

Determine whether the batch is all-or-nothing atomic or returns partial results. If partial success exists, retries must recognize already-processed items so effects are not multiplied.

Legacy endpoints, manual edits, and reconciliation jobs must also enforce the same invariants or hold explicitly recorded exception privileges.

## 13. Abuse sequences to recognize

| Action sequence | Exploited weakness | Rule to protect |
| --- | --- | --- |
| Swap assignment ID in URL. | Checking only API scope. | Authorization on exact assignment. |
| Send another customer's tenant. | Trusting tenant in body/header. | Principal–tenant–object relationship. |
| Send `status=DELIVERED` instead of report. | Direct entity binding. | Attribute-level permissions and state transitions. |
| Send new price along with progress update. | Not restricting editable partner fields. | Separate authoritative sources for price and approval. |
| Use admin's `onBehalfOfUserId`. | Trusting caller-declared reference as verified identity. | Separate principal and delegating subject. |
| Replay same event via new credential. | Dedup bound to key instead of stable identity. | Single message creates no duplicate effects. |
| Change event ID and resend same final outcome. | Deduplicating only at message layer. | Business invariants and business effect locks. |
| Send old milestone after reassignment. | Matching only order ID. | Exact assignment/cycle and permission validity. |
| Self-declare past timestamp. | Using client timestamp to decide current permissions. | Authoritative clock and retroactive policy. |
| Report delivered to trigger payout. | Equating partner report with consequence approval. | Verification and separation of duties. |
| Bypass API via import file. | Worker processes all items with broad system permissions. | Actor and scope preserved across all channels. |

These requests can be completely valid JSON and authenticated with real credentials. The logic attack lies in achieving an outcome not permitted by authorization or workflow.

## 14. Testing integrations as an adversarial partner

Each test must observe object state, inbox, outbox, downstream effects, and returned data. A rejection response is insufficient if the system already wrote state or emitted unauthorized messages beforehand.

| Scenario | How to execute | Evidence required |
| --- | --- | --- |
| Wrong partner | Principal A sends event for B's assignment. | Cannot read/modify data or create effects. |
| Wrong tenant | Principal delegated only by tenant A calls tenant B assignment. | Does not cross tenant scope. |
| Has grant but unassigned | Call another assignment in same tenant. | Tenant grant does not become authority over all objects. |
| Out-of-scope fields | Add price, owning tenant, or approval flags to body. | Does not alter server-managed facts. |
| Spoofed delegator | Send admin ID in `onBehalfOfUserId`. | Does not receive admin permissions from self-declared field. |
| Step skipping | Report delivery without required prior step. | Does not transition state outside rules. |
| Same key, same content | Resend after lost response. | One business outcome, no duplicate outbox/effects. |
| Same key, different assignment/content | Reuse event ID with another assignment. | Conflict rejected per contract. |
| Two keys, same final outcome | Emit two messages for an already completed attempt. | Does not repeat sensitive consequences. |
| Out-of-order messages | Send earlier milestone after later milestone arrived. | Does not regress state outside policy. |
| Wrong attempt | Event from old attempt applied to new attempt. | Does not misapply across cycles. |
| Version contention | Two commands both based on same version. | Only compatible updates accepted; no lost decisions. |
| Credential rotation | Resend old message using new credential of same principal. | Does not evade idempotency namespace. |
| Grant revocation | Principal still authenticates, yet tenant disconnected. | Does not continue executing new out-of-policy actions. |
| Revocation while message pending | Pause worker, revoke, then resume. | Behavior matches published intake/execution rules. |
| Test credentials | Use test environment credentials in production. | Not authenticated/authorized in wrong environment. |
| Partial batch processing | Some items committed then entire batch retried. | Does not multiply effects on completed items. |
| External effect timeout | Simulate partner executed, response lost. | Uses same operation and reconciles, does not create arbitrary new work. |
| Reading lists and outcomes | List, look up receipts, or download proofs. | Does not leak data outside granted scope. |

### 14.1. Contention must be induced intentionally

To test two requests both based on one version, use synchronization barriers in the test suite so they arrive at the contention point together. Check updated row counts, committed records, and final invariants.

Guarantees of unique constraints, locks, and isolation must be tested at the integration level with an appropriate database. Mock repositories do not prove them.

### 14.2. Testing failures between steps

Simulate failures:

- After claiming message but before updating assignment.
- After updating assignment but before writing outbox.
- After commit but before returning response.
- After sending external message but before recording local result.

The first two failures must be handled per the designed transaction boundary. Post-commit failures need retries returning the appropriate result. Failures involving external effects need idempotency or reconciliation; local rollback is insufficient.

## 15. Audit: explaining who did what and under what authority

A trail can include:

```text
partnerOrganizationId
stableIntegrationId
credentialReference
verifiedDelegationReference, if any
tenantId, assignmentId, fulfillmentAttemptId
externalEventId, operationId, correlationId
action, previousState, nextState
assignmentVersion, grantVersion / policyReference
decision, reasonCode
reportedOccurredAt, receivedAt, appliedAt
```

Timestamps serve different purposes so their meanings must remain clear. `reportedOccurredAt` is the partner-declared time; `receivedAt` and `appliedAt` are system-recorded milestones.

Do not log secrets, access tokens, or entire proofs containing sensitive information merely for lookup convenience. Store references and facts sufficient to explain decisions as needed.

Signals to monitor include:

- Repeated accesses to unauthorized assignments.
- Conflicts with same event ID yet different payload.
- Events for already finished or reassigned attempts.
- Rising rate of delivery reports lacking proof.
- Backlogged events after integration revocation.
- Business effects lacking corresponding event/decision provenance.

Audit aids detection and investigation. It does not replace authorization checks, state machines, or anti-duplication constraints.

## 16. Application exercise

A platform issues an API key to a shipping partner. The endpoint receives:

```json
{
  "tenantId": "tenant-a",
  "orderId": "order-731",
  "partnerId": "fulfillco",
  "status": "DELIVERED",
  "deliveryFee": "1",
  "eventId": "evt-17",
  "onBehalfOfUserId": "admin-01"
}
```

The handler only checks that the key exists, loads the order by ID, copies fields, and saves. Then the system emits an order-completion event. Dedup uses the pair of current key and event ID.

Redesign this:

1. Identify organization, principal, and credential in the example.
2. Point out fields that must be server-determined and fields that can be kept as proposed/reference data.
3. Write the authorization condition including tenant, assignment relationship, and action type.
4. Separate the partner's report from the final decision and consequences requiring approval.
5. Choose a dedup scope stable across key rotation and add protection for business effects.
6. Add assignment/cycle or version to prevent events from old delivery attempts.
7. Describe behavior when a grant is revoked while a message is waiting for a worker.
8. Write one cross-tenant access test and one post-credential-rotation replay test.

Self-assessment hints:

- Do not use `partnerId` or `onBehalfOfUserId` fields to self-grant identity.
- API scope pairs with object-specific checks.
- Partner cannot alter prices or approval decisions via progress-update payloads.
- Retries, new keys, and new event IDs do not create effects violating invariants.
- Permissions remain enforced across workers, batches, and lookup endpoints.
- Decisions can be explained using verified provenance, scope, and version.

## 17. Key takeaways

A partner integration actor has finite identity and authority. The design must properly link **organization, principal, grant, tenant, object, and action**, and then continue checking state, version, and business evidence.

Each message may only produce consequences the partner is authorized to request. State machines prevent step skipping; object-level authorization prevents out-of-scope operations; transactions and idempotency prevent concurrency/retries from multiplying effects; revocation policies govern how permissions change over time.

A well-protected integration preserves those bounds when valid credentials are abused, messages arrive late, or processing pipelines must re-run.
