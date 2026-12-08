# Notification recipient authority

## 1. Objectives and scope

In the **Notification Rules** chapter, notification recipient authority is the set of rules that determines who may select recipients, who may receive which information, through which address/channel, and under what conditions. This is part of business authorization, not merely filling in the `To` field for an email service.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is on preventing abuses such as forwarding invoices to unauthorized parties, replacing the approver with one's own address, sending data across tenants, using retries to broadcast notifications, or changing the recipient address after a request has been approved.

After this lesson, you should be able to:

- Separate notification trigger authority, recipient data authority, endpoint/channel authority, and action authority.
- Design a recipient resolver based on object relationships and server-side policies.
- Protect rules, recipient endpoints, templates, and forwarding configurations from being used for privilege escalation.
- Keep recipient decisions consistent across transactions, outbox, workers, and retries.
- Test scenarios involving recipient substitution, revocation of permissions, address changes, and duplicate delivery.

The event names, IDs, and code snippets below are illustrative designs for a multi-tenant sales platform, not mandatory APIs of any framework or mail provider.

## 2. Why the recipient is a security decision

Suppose employee `USER-A` of `SHOP-A` creates discount request `DISCOUNT-101`. The workflow requires the assigned manager `MANAGER-A` to approve the current price version.

An abusable API allows:

```http
POST /discount-requests/DISCOUNT-101/notify-approver
Authorization: Bearer <USER-A-token>
Content-Type: application/json

{
  "recipientEmail": "attacker@example.invalid",
  "template": "discount-approval",
  "includeApprovalLink": true
}
```

If the backend only checks whether `USER-A` has permission to view the request and then sends the email to the address in the body, the initiator has unilaterally changed the recipient of the approval step. If the link in the email further allows approval merely by possessing the URL, a flaw in notification handling can become a way to bypass separation of duties.

Another scenario: an employee who has permission to view `SHOP-A` invoices uses the resend feature but replaces `recipientUserId` with someone belonging to `SHOP-B`. Having view permission in the UI does not implicitly grant permission to use the system to send data to arbitrary parties.

Sending sensitive data to an unauthorized actor is a class of weakness described in CWE-201. Therefore, controlling outbound content is also data access control. [Source: MITRE CWE-201](https://cwe.mitre.org/data/definitions/201.html).

In a sound design, the request may ask to send a reminder for an existing discount request. The server independently determines the assigned person according to the workflow and current policy. If the product allows a user to propose a contact to receive an invoice, that contact must still pass object relationship, sharing permission, and delivery purpose checks.

## 3. Four authority layers to separate

| Layer | Question | Example |
| --- | --- | --- |
| Trigger authority | Who may create, remind, or resend a notification? | An employee may send a reminder but may not change the approver |
| Recipient data authority | Who may know the specific data inside the notification? | Accounting receives the amount; the shipping carrier receives only delivery data |
| Endpoint/channel authority | Which address or device may be used for that person and this purpose? | A verified email, an authorized contact, or a device still bound to the account |
| Action authority | Who may perform the action from the notification? | An approver within the right scope who is not the request creator |

There is also **preference**: which notifications a user wants to receive, over which channel, and during which hours. Preferences filter within what is already permitted; enabling a subscription does not itself grant permission to read data or perform business approvals.

A verified email address only proves control over that address at the time of verification. It does not prove that the address owner has permissions on every order or belongs to every tenant. Conversely, someone with permission to read an invoice who lacks an eligible delivery channel should not be sent data via an arbitrary address just to complete the task.

OWASP recommends deny by default and consistent authorization checks, including object-level authorization. This rule must apply both at the trigger endpoint and in background processing paths that produce side effects. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 4. Business invariants for recipients

| Code | Invariant | Scenario to block |
| --- | --- | --- |
| N1 | Tenant and resource are taken from authenticated context and internal data | Body self-declares another tenant |
| N2 | Every recipient has a basis to receive the right kind of information on the right object | Accounting role in another shop receives the invoice |
| N3 | Recipient endpoint is bound to the right subject/contact and permitted purpose | Changing the email between planning and dispatch |
| N4 | The initiator cannot alter the approver set via notification parameters | Replacing the approver with their own account |
| N5 | Content does not exceed the data scope of each recipient and delivery channel | Shipping template includes cost price |
| N6 | Configuration rules do not grant permissions exceeding base policy | Custom rule sends every order to an external email |
| N7 | Business notifications originate only from valid events or commands | Sending a refund-completed email before the refund is accepted |
| N8 | Retries do not silently change the recipient or create duplicate sends outside the contract | Retry worker uses a newly changed address |
| N9 | Actions via links still enforce authorization and the state machine | Forwarded email lets someone else self-approve |
| N10 | Acceptance, suppression, and delivery outcomes are auditable | Storing only an email string without knowing why it was chosen |

A decision formula for an ordinary invoice notification could be:

```text
allowDelivery = validCommittedBusinessEvent
    AND sameTenantAndResourceScope
    AND recipientMayReceiveThisDataForThisPurpose
    AND endpointBindingIsAcceptable
    AND channelAllowsThisDataClass
    AND ruleIsAuthorized
    AND deliveryPolicyAllowsCurrentAttempt
```

If there is a user-initiated command, an additional trigger authority check is required. Security or contact verification notifications have their own purpose and authority source; do not force every notification type into a single `canReadOrder` check.

## 5. Determining the authority source by event type

| Illustrative event | Recipient selection source | Content scope | What must not be inferred |
| --- | --- | --- | --- |
| `DISCOUNT_APPROVAL_REQUIRED` | Workflow assignment/grant matching tenant, branch, and value threshold | Summary of the request that person is authorized to approve | Every user with role name `MANAGER` may receive it |
| `INVOICE_ISSUED` | Invoice subject and billing contacts authorized under contract | Permitted financial content | An email entered on a checkout form may receive all historical invoices |
| `SHIPMENT_UPDATED` | Buyer or validly attached shipping contact | Required shipping information | The carrier may receive approval data or cost price |
| `ACCOUNT_EMAIL_CHANGE_REQUESTED` | Old binding and pending new contact, per security workflow | Alert to old and verification to new with different content | The new address immediately receives all account data |
| `PARTNER_ACCESS_REVOKED` | Registered administrative contact and appropriately scoped managers | Minimal revocation notice | The revoked partner account still receives all operational details |

The recipient selection source must be determined before running the resolver. There is no universal rule that the object creator, the last modifier, anyone CC'd, or every tenant member is valid for all event types.

### 5.1. Object relationships matter more than role names

A `MANAGER` in branch A is not implicitly allowed to approve requests for branch B. The recipient resolver must consider assignment, tenant, organizational unit, limits, grant expiration, conflict of duties, and object state.

Illustrative query for an approval request:

```sql
SELECT a.approver_subject_id
FROM approval_assignment a
JOIN tenant_membership m
  ON m.tenant_id = a.tenant_id
 AND m.subject_id = a.approver_subject_id
WHERE a.request_id = :requestIdFromTrustedEvent
  AND a.tenant_id = :tenantIdFromTrustedEvent
  AND a.status = 'ACTIVE'
  AND m.status = 'ACTIVE';
```

The query only finds assigned candidates. The service must still check the request version, current authority, limits, and non-self-approval rules. If the workflow supports delegation on behalf of someone, an explicit grant must be used; do not substitute the person holding the closest matching role.

### 5.2. When no valid recipient exists, use an explicit handling policy

Do not fall back from a revoked approver to all staff, all admins, or a default system address. You may transition to a state requiring reassignment, create a minimal operational alert, or use a configured and authorization-checked escalation tier.

Do not mark a request as approved just because the notification failed to send or no recipient was found. Workflow state and delivery state are two separate state machines.

## 6. Protecting rules and data used to select recipients

### 6.1. Rules are privileged data

The `notification:manage` permission needs a clear scope. Editing templates or delivery schedules should not equate to permission to add arbitrary emails as recipients of financial data. Operations that expand the recipient set, change audience sources, add forwarding, or enable sensitive attachments may require separate permissions and business approval.

A rule may only select from permitted sources, such as `ASSIGNED_APPROVERS` or `AUTHORIZED_BILLING_CONTACTS`. Do not accept arbitrary expressions or SQL that would let a tenant administrator read data from another tenant. Even a rule administrator must not bypass baseline policies on recipients and data classes.

In this example, the rule narrows who in the valid set will receive the notification; it does not create new read authority:

```text
candidateSubjects = resolveAllowedRecipientSource(event, rule)
authorizedSubjects = filterByPurposeAndResourceAuthority(candidateSubjects)
channelEligible = filterByEndpointAndDataClass(authorizedSubjects)
finalRecipients = applyPreferencesAndDeliveryRules(channelEligible)
```

This is the model for ordinary business notifications. Special purposes such as email verification have their own condition sets, still selected from a trusted server-side workflow.

### 6.2. Preferences are not sharing permissions

Allowing a user to follow orders does not mean allowing them to follow a guessable ID outside their scope. Check authorization when creating the subscription and re-check against policy before sending. Subscriber imports, internal webhooks, and batch subscriptions must pass through the same constraints.

Classify which notification types can be muted and which security types use separate policies. Do not apply an arbitrary `unsubscribeAll` flag that allows a session hijacker to disable all alerts; nor use a `SECURITY` label to force marketing or sensitive documents outside authorization.

### 6.3. Control every field that can change the destination

Beyond `To`, check `CC`, `BCC`, forwarding, distribution groups, reply-to addresses, and callbacks embedded in rules. Do not return the recipient list or per-recipient status to an actor who lacks permission to view that list.

A group address can dynamically expand to members outside the system. If membership cannot be controlled, do not implicitly treat a group as equivalent to individually approved recipients. The design should record the representative subject, manager, data scope, and group review process, or send only a minimal summary with a link requiring authentication.

## 7. At what point in time is the recipient decided?

### 7.1. Snapshots and current checks serve different purposes

There are two distinct questions: who was associated with the event when it occurred, and who is still permitted to receive the data when the system prepares to send. You cannot pick a single approach and apply it to every notification.

| Timing policy | Usage | What must be protected |
| --- | --- | --- |
| Event-time | Record role/relationship at occurrence time for historical basis | Snapshot must come from a trusted workflow; does not itself grant future permission to receive all data |
| Dispatch-time | Check current membership, assignment, endpoint, and scope | Decision point and cache window must be defined |
| Combined | Store planned recipient, re-check still-valid conditions before dispatch | When no longer valid, suppress or replan per policy; do not guess a replacement |

For approval requests, the old approver's notification can be cancelled when assignment changes and a new intent created for the new approver. The notification must bind to the request version being approved so old emails do not continue soliciting action on a changed price.

For historical invoices, an external buyer may have the right to receive based on the invoice relationship even without being a tenant employee. What must be checked is the authority basis for that purpose, rather than requiring every recipient to hold internal tenant membership.

For an email-change alert, the old address may receive a minimal security notice based on the pre-change snapshot. This is a purpose-specific authority designed intentionally, not an arbitrary exception to keep sending invoices or OTPs to a replaced address.

### 7.2. Pin the destination binding

Store the subject/contact identifier and the selected endpoint binding, including a version or an immutable binding ID. Do not store only `userId` and on every retry call `user.getCurrentEmail()` and send old content to a new address.

One design pattern is keeping the address inside an immutable binding; changing an email creates a new binding and transitions the old binding's state. Ordinary intents pin the approved binding. If the binding is no longer suitable, the worker suppresses the intent; creating an intent to the new binding must go through the resolver and an explicit replan policy.

Push notification tokens also need appropriate user/device/session binding. When a shared device logs out or changes principal, do not retain the old registration and continue pushing content from the previous account. Phone numbers can also change hands; a single past verification does not guarantee permanent ownership.

### 7.3. Define the dispatch boundary and revocation semantics

Re-checking right before calling the provider narrows the window of stale authority, but does not by itself create atomicity with external email/SMS systems. Define a boundary: for example, a dispatch is authorized at the moment a permit is issued after checking the permission, assignment, endpoint, and content versions.

If strict ordering between revocation and permit issuance is needed within the same database, both paths can lock the same row or check versions via conditional updates using a consistent lock order. Permits have a short lifetime and must not be retried indefinitely; each new attempt must follow re-check rules.

Revocation after the authorization boundary can still encounter a message already in flight or accepted by the provider. Sent emails generally cannot be recalled. Document that limitation, minimize sensitive data in the content, and re-check authorization when links are opened. If the registry is distributed or cached, publish the corresponding staleness bound; do not call it instant revocation.

## 8. Transactions, outbox, and the intent model

### 8.1. Create notifications only from accepted business decisions

Within the transaction that creates the discount request, write the `PENDING_APPROVAL` state, request version, assignment, and outbox event together. On rollback, the event must not be emitted as if the request existed.

```mermaid
flowchart TD
    A[Valid business command] --> B[Transaction: state, assignment, outbox]
    B --> C[Commit]
    C --> D[Consumer verifies event and rule]
    D --> E[Resolve recipients with authority]
    E --> F[Persist separate intent per recipient and channel]
    F --> G[Dispatch gate: re-check authority and binding]
    G -->|Allowed| H[Send scoped content]
    G -->|No longer eligible| I[Controlled suppress or replan]
    H --> J[Persist provider result and reconcile]
```

A transactional outbox bridges the gap between database writes and event emission; consumers must still handle duplicates because messages can be delivered more than once. An outbox does not itself determine the right recipients. [Source: AWS Prescriptive Guidance — Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

Do not let a browser publish an arbitrary `APPROVAL_REQUIRED` event onto a queue that workers blindly trust. Producers must be authenticated and authorized to emit the corresponding event type; workers verify tenant, resource, and event origin. A service account with broad read privileges must not become a vehicle for sending data according to user-supplied payloads.

### 8.2. Required records

| Record | Key data |
| --- | --- |
| Business event | Event ID, tenant, resource ID/version, event type, and trusted source |
| Rule | Tenant, purpose, allowed audience sources, channel, template version, status, and policy version |
| Authority basis | Assignment/grant/contact relation, data scope, validity period, and version |
| Endpoint binding | Subject/contact, channel, protected destination, verification state, purpose scope, and version |
| Notification intent | Event, purpose, recipient identity, endpoint binding, data scope, template version, generation, state |
| Delivery attempt | Intent, dispatch permit/decision, provider request ID, outcome, and timestamp |

Relations that store redundant tenant/resource identifiers need composite foreign keys or equivalent checks to prevent cross-tenant references. A `tenant_id` column on an intent protects nothing if `recipient_id` or `resource_id` can point to an out-of-scope row.

There is no need to put entire invoice payloads into the outbox. You can store the event and a controlled snapshot reference; if rendering current data, re-check version and data scope so new information beyond the original decision is not pulled in.

### 8.3. Business-meaningful idempotency

An illustrative unique key for an intent:

```text
(tenant_id, event_id, purpose,
 recipient_subject_id, channel, delivery_generation)
```

Here, each event creates at most one notification per purpose, person, and channel within a generation. If two rules both select the same person for the same purpose, do not send two identical copies merely because the rule IDs differ. If the business truly has two distinct notifications, use distinct, meaningful purposes or events.

Do not put retry count, template version, or policy version into the key so that an update accidentally triggers a new send. An address change also must not automatically grant a new generation. Valid reminders/resends create a new event or generation server-side after authorization and rate-limit checks; clients must not increment generation to bypass deduplication.

An illustrative delivery state machine:

```text
PENDING -> DISPATCHING -> ACCEPTED -> DELIVERED
   |            |
   |            +----> UNKNOWN -> reconcile or retry per contract
   +----> SUPPRESSED
   +----> CANCELLED
```

`ACCEPTED` only means the provider accepted the command under contract; it does not prove the intended person read it. `DELIVERED` is likewise not a business approval state. A timeout can leave the outcome unknown; do not immediately mark it failed and resend under a new ID.

If the provider supports idempotency, use a stable key per intent/send command matching the contract. If the provider does not guarantee deduplication, explicitly document the potential duplicate window after provider acceptance but before the application persists the outcome. Do not claim exactly-once delivery solely because an outbox exists.

## 9. Recipient resolver and dispatch in Java

### 9.1. DTOs contain only user-proposable intent

```java
public record RemindApproverCommand(
    UUID discountRequestId,
    String idempotencyKey
) {}
```

Actor and tenant are derived from the authenticated principal. The endpoint checks reminder authority for the specific request; it does not accept an email, `approverId`, `tenantId`, privileged template name, or permission-bypass flag from the body. If there is a feature to choose a billing contact, the DTO may accept a contact ID as an untrusted proposal, and the service must verify the grant.

The resolver's internal outcome can be represented as follows:

```java
public record RecipientDecision(
    UUID tenantId,
    UUID recipientSubjectId,
    UUID authorityBasisId,
    long authorityVersion,
    UUID endpointBindingId,
    long endpointBindingVersion,
    String purpose,
    String channel,
    Set<String> allowedFields,
    long policyVersion
) {
    public RecipientDecision {
        allowedFields = Set.copyOf(allowedFields);
    }
}
```

A record does not protect data provenance on its own. Only policy/resolver logic on the trusted path may construct decisions; do not bind unverified request JSON or queue payloads into this type and treat them as valid.

### 9.2. Resolver for approval reminders

```java
// Pseudocode: services express responsibilities, not ready-made APIs.
List<RecipientDecision> resolveApprovalRecipients(TrustedEvent event) {
    var request = requests.requireVersionInTenant(
        event.tenantId(), event.resourceId(), event.resourceVersion()
    );
    workflow.requireAwaitingApproval(request);
    var assignments = approvals.activeAssignmentsFor(request);
    var result = new ArrayList<RecipientDecision>();

    for (var assignment : assignments) {
        var subject = subjects.requireActive(assignment.approverId());
        var grant = policy.authorizeApprovalNotice(
            subject, request, assignment
        );
        if (!grant.allowed()) {
            audit.recipientSuppressed(event, subject.id(), grant.reason());
            continue;
        }
        var endpoint = endpoints.selectAllowedBinding(
            subject, request.tenantId(),
            "APPROVAL_NOTICE", grant.dataClass()
        );
        if (endpoint.isEmpty()) {
            audit.noEligibleEndpoint(event, subject.id());
            continue;
        }
        result.add(decisions.fromTrustedData(
            event, subject, grant, endpoint.get()
        ));
    }
    return List.copyOf(result);
}
```

`authorizeApprovalNotice` must verify assignment to the exact request, tenant/unit, limit, version, and separation-of-duties rules. `selectAllowedBinding` must not fall back to an arbitrary email when an eligible endpoint is missing. How preferences apply depends on the defined purpose; preferences must never add people outside `result`.

If no valid recipients exist, invoke the workflow's missing-recipient handling flow; do not turn an empty `result` into the set of all tenant users.

### 9.3. Worker uses re-checkable decisions

```java
DispatchPermit prepareDispatch(UUID intentId) {
    return transactions.required(() -> {
        var intent = intents.lockPending(intentId);
        var context = policy.loadCurrentAuthorityContext(intent);
        var decision = policy.reauthorizeDelivery(intent, context);

        if (!decision.allowed()) {
            intents.suppress(intent, decision.reason());
            audit.recordSuppression(intent, decision);
            return DispatchPermit.denied();
        }
        var endpoint = endpoints.requirePinnedBinding(
            intent.endpointBindingId(),
            intent.endpointBindingVersion()
        );
        var payload = renderer.renderAllowedView(intent, decision);
        return dispatches.claimPermit(
            intent, endpoint, payload, decision
        );
    });
}
```

`loadCurrentAuthorityContext`, `reauthorizeDelivery`, and `claimPermit` must check/lock dependencies or versions according to the chosen concurrency model, covering permissions, assignments, endpoints, and content. Helper methods do not make race conditions disappear on their own. Special endpoint policies for old-contact alerts must be checked per purpose rather than applying a single `ACTIVE` condition to all message types.

After commit, the sender uses only a valid permit, the pinned destination, and the payload bound to the decision. The worker does not re-read the current email and swap the destination. If the permit expires or a new attempt is needed, go back through the dispatch gate according to policy. Provider results are stored separately for retry and reconciliation.

Making a network call after commit carries the gap described in Section 7; this code does not promise to recall an in-flight message. If delivery permissions are managed in another service, versions or caches must have clear enough semantics to meet the product's guarantees.

## 10. Contact lifecycle and security notifications

### 10.1. A new address is not yet a destination for all data

An illustrative contact state machine:

```text
PROPOSED -> VERIFICATION_PENDING -> VERIFIED -> ACTIVE
                                         |
                                         +----> REVOKED
```

Verification and activation may be one or multiple steps depending on the product. Crucially, do not treat a verification-pending address as an authorized billing contact; nor use it to receive sensitive OTPs merely because it was just entered into a profile.

Changing an address requires update authorization, appropriate re-authentication, and protection against modifying another user's account. If the address is a financial approval channel or sensitive-data contact point, the workflow may also require independent approval per business policy.

OWASP describes an email-change flow with the new address in a pending state and distinct messages sent to the current and proposed addresses depending on the verification mechanism. You should not overwrite the email first and notify only the new email. [Source: OWASP Authentication Cheat Sheet — Changing A User's Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

### 10.2. Distinguish alerts to the old address from verification to the new address

An alert to the old address can state that a contact-change request was created and explain how to report suspicious activity. The message to the new address only proves control of that address within the verification scope, without attaching full transaction history or tokens usable for other operations.

Each challenge must be bound to the subject, contact change request, purpose, version, expiration, and usage state. Successfully verifying an address does not itself approve changing a payout account or replacing an approver.

If the old account loses permission to read tenant data, do not use sending a security alert as an excuse to attach invoices or customer lists. Alert content and business content must have separate data scopes.

### 10.3. External contacts and delegated receipt

A customer may designate an external accountant to receive invoices. This requires a contact/grant relationship with a valid creation source, invoice or account scope, purpose, expiration, and revocation mechanism. You do not necessarily have to force this person to become a tenant employee, nor skip authority checks.

If the principal loses permissions or the grant is revoked, related subscriptions and pending intents must follow the defined policy. Do not allow entering an external address in `CC` to bypass the controlled contact model.

## 11. Content, attachments, and links require the same authority

### 11.1. Render per recipient and data scope

Do not render a full invoice first and send the same payload to every recipient in the list. Buyers, accountants, warehouse staff, and shipping carriers may be permitted to know different fields.

| Surface | Risk | Illustrative rule |
| --- | --- | --- |
| Email subject | Exposing transaction value, customer name, or private status | Use a minimal subject matching the purpose |
| Body | Template includes fields outside permission | Render from a view model filtered by the recipient decision |
| Attachment | PDF contains multi-tenant data or fields hidden in body | Check the same resource/version and recipient authority |
| Push/SMS | Exposing data on lock screens or shared devices | Minimize data; use authorization-checked links when appropriate |
| To/CC | Recipients see others' identities or addresses | Split messages per recipient by default when privacy is needed |
| In-app inbox | Others read via notification ID or list API | Check authorization on listing, opening, and downloading attachments |

BCC only hides the address list from some recipients; it does not make an unauthorized person allowed to read the content. Deduplicating by the same email string also does not mean two subjects share the same authority. If two contacts share one mailbox, define a policy for that mailbox; do not merge permissions into the union and render maximum data.

Addresses, tokens, and sensitive data should not sit in broadly readable queues or logs solely for debugging convenience. Stored rendered outputs must have appropriate access controls, retention limits, and deletion mechanisms; workers must not reuse them to send to another recipient.

### 11.2. Notifications do not replace approval authority

An ordinary link opens a page requiring login and checks whether the current user has permission on the resource. A former assignee who lost the assignment must not approve via an already-received email. Anyone forwarded the email must not inherit the original recipient's authority.

If the product supports capability action links, design explicitly for who may use them, purpose, request ID/version, expiry, single-use semantics, and state/authority checks at execution time. Simply signing a URL does not prove the clicker is the assigned person. Sensitive operations may still require login or step-up verification per the risk model.

Changing price or critical data must invalidate prior approvals per the workflow. OWASP emphasizes protecting transaction data from tampering and performing a final check before execution to prevent step-skipping or data alteration between approval and execution. [Source: OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Do not allow a GET request automatically triggered by an email scanner or link previewer to perform approval, refund, or recipient-change actions. Use a confirmation screen and an appropriate command that checks authorization, state, and request protection under the active session mechanism.

### 11.3. Recovery or verification links have dedicated purposes

Password-reset and contact-verification links require tokens bound to the right subject and purpose, with expiration and proper reuse handling. URLs must use a trusted configured origin; do not take an arbitrary host from the request and send token-bearing links to a caller-controlled domain. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

For signed bearer-style attachment URLs, anyone holding the URL can access it within its validity window. Do not describe such a URL as guaranteeing only the recipient can read it if the backend does not verify identity at download time. Choose the distribution mechanism based on content sensitivity and revocation commitments.

## 12. Preview, test-send, resend, and fan-out

### 12.1. Secondary paths must enforce the same controls

Preview must not use the renderer's administrative privileges to display real data outside the actor's authority. Test-send should use synthetic data; if real data is used, both the recipient and requester must still pass full policy checks. Do not let a test-send feature become an avenue for sending customer files to external emails.

Resend selects an in-scope intent/business event and checks current permissions. Do not accept a full client-supplied payload and label it `RESEND`. Changing recipients, data templates, or attachments is a different command with corresponding checks, not a technical retry.

Delivery administration screens can also expose subjects, addresses, bodies, or action links. Permission to view delivery status does not implicitly include permission to view the entire message or use tokens inside it.

### 12.2. Limit fan-out by actor and scope

Apply reasonable limits by actor, tenant, purpose, and recipient to curb approval-reminder spam or sending costs. A single global limit is insufficient if one tenant can starve another tenant of alerts.

Quotas do not replace authorization: an unauthorized send request must still be blocked even when quota remains. When rate-limited, do not switch to a broader recipient list or an unauthorized channel. For critical notifications, use monitored retry/escalation flows with explicit states per policy.

Large fan-outs should be processed in pages or batches with per-recipient tenant and decision checks. Do not cache recipient lists solely by `eventType`, as objects of the same type can belong to different tenants and assignments.

## 13. Auditing recipient decisions

The goal is to answer who requested the send, why a person was selected, which data was permitted, and which destination was used at the decision point.

```json
{
  "tenantId": "SHOP-A",
  "eventId": "EVENT-101",
  "resourceType": "DISCOUNT_REQUEST",
  "resourceId": "DISCOUNT-101",
  "resourceVersion": 3,
  "purpose": "APPROVAL_NOTICE",
  "recipientSubjectId": "MANAGER-A",
  "authorityBasisId": "ASSIGNMENT-7",
  "authorityVersion": 2,
  "endpointBindingId": "CONTACT-22",
  "endpointBindingVersion": 4,
  "channel": "EMAIL",
  "decision": "ALLOW",
  "reasonCode": "ACTIVE_ASSIGNED_APPROVER",
  "policyVersion": 8,
  "deliveryGeneration": 0,
  "correlationId": "request-reference-opaque"
}
```

Also record the trigger actor/job, dispatch boundary, template/data scope, and provider request ID where appropriate. The IDs above are illustrative labels and do not contain real addresses or tokens. Routine logs can use binding IDs and masked addresses; detailed forensic data needs access-restricted storage.

Distinguish decisions such as `SUPPRESSED_PERMISSION_REVOKED`, `NO_ELIGIBLE_ENDPOINT`, `STALE_RESOURCE_VERSION`, `PREFERENCE_DISABLED`, `PROVIDER_REJECTED`, and `UNKNOWN_PROVIDER_RESULT`. Do not lump all of them into technical errors and retry indefinitely, because resending will not fix a recipient who no longer has authority.

Success audits must stay consistent with intents/transactions; provider outcomes must reflect the actual confirmation level received. Do not log `APPROVED` merely because an email was delivered. Monitor rule changes, newly added addresses appearing across many events, test-sends with real data, or unusual spikes in resends to detect notification abuse.

## 14. Logic attack test matrix

Check the response, intent, recipient envelope, rendered payload, link-open authorization, and provider send count. An HTTP 403 is insufficient if the email was already dispatched beforehand.

| Scenario | Expected outcome | Evidence to verify |
| --- | --- | --- |
| Request creator adds their own `recipientEmail` | Reject out-of-contract field or disallow overriding approver by design | Actual recipient comes from assignment |
| Tamper recipient ID to another tenant's user | Blocked | No cross-tenant intent/envelope |
| Matching role name but wrong branch/limit | Does not receive out-of-scope request | Resolver checks relationship and scope |
| User has view permission but lacks resend permission | Reject trigger | No new generation created |
| Verified contact without invoice-receive grant | Financial data is not sent | Verification does not replace authority |
| Self-subscribe to follow an out-of-scope resource | Block subscription or delivery per policy | Preferences do not grant authority |
| Rule adds CC outside permitted set | Blocked or requires appropriate grant workflow | Do not check only the To field |
| Approver changes while notification is pending | Old intent handled per policy, new intent goes through resolver | Do not silently redirect by swapping user/email |
| Permission revoked before dispatch boundary | Suppressed per commitment | Current decision and intent state are accurate |
| Revoked after provider accepts message | Do not claim sent content was recalled | Links still check current authorization |
| Contact changes after intent creation | Do not implicitly send old payload to new destination | Binding/version are pinned |
| New address is still pending | Receives only permitted verification message | No invoices or out-of-purpose OTPs |
| Business event rolls back | No spurious success notification emitted | Outbox and state are consistent |
| Event delivered twice or worker restarts | One intent/effect per contract | Unique key does not depend on retry count |
| Two rules select the same person for the same purpose | No unintended duplicate copies | Deduplication by business meaning |
| Template version increments during retry | Does not automatically grant a new send | Generation is not arbitrarily changed |
| Provider accepts command but response times out | Reconcile/retry per contract | Do not arbitrarily change recipient or provider key |
| Preview/test-send specifies external email and real data | Blocked without full authorization | Secondary paths do not bypass recipient policy |
| Another person receives forwarded email and clicks approve | Cannot execute outside authorization | Action authority and state machine still check |
| Request changes price after approval email was created | Old email/link cannot approve new version | Resource version and challenge are bound |
| Attachment contains fields beyond body permission | Blocked or re-rendered per scope | PDF/link does not exceed recipient decision |
| Read notification using another person's ID | Block both content and sensitive metadata | Inbox/download APIs check object authorization |
| Push token still bound to logged-out account | Does not leak previous account's data | Device binding revoked or replaced properly |

Concurrency tests must coordinate two genuinely overlapping tasks at the assignment/contact change step and the dispatch permit step. Add fault injection for failures after commit before provider call, and after provider acceptance before saving the result. For systems with permission caches, also test the committed staleness bounds.

You can write property-based tests asserting that every recipient in the envelope has a valid authority basis for the corresponding tenant, resource, purpose, data scope, and dispatch boundary. Inspect the actual envelope received by the provider, not only the candidate list in the resolver.

## 15. Applied exercises

### Exercise 1: Fix an approval-reminder send API

An API currently accepts `requestId`, `recipientEmail`, `templateId`, and `skipPermissionCheck`. Redesign the DTO, trigger permission, resolver, idempotency, and audit. Explain what the system should do if the workflow has no valid approver.

Hint: the command expresses only the permitted intent; recipient configuration and policy live on the server. Do not use the creator's address as a fallback.

### Exercise 2: Changing contact while a notification is pending

An invoice has created an intent to the old email; before dispatch, the user changes to a new email and completes verification. Choose a pin/suppress/replan policy, specify when a new generation is created, and identify which audit records explain the final address.

Then examine the security alert sent to the old address separately. Explain why this purpose can have a different authority basis without opening permission to receive invoices.

### Exercise 3: Separating data across multiple roles

The same shipment event must notify the buyer, warehouse staff, and shipping carrier. Design the field set for each recipient/channel, attachment handling, and how links are opened. Explain why rendering a single full payload and using BCC does not solve data authorization.

### Exercise 4: Defining revocation boundaries

Draw a timeline comprising intent creation, assignment change, dispatch permit issuance, provider acceptance, and link opening. For each point of permission revocation, state the system's committed behavior and what cannot be recalled from an already-sent email.

## 16. Key takeaways

A notification recipient is an authorized subject for a specific purpose and object. Trigger authority, data receipt authority, endpoint authority, and action authority must be checked separately; preferences or a verified address do not replace them.

Resolvers, templates, attachments, outbox, workers, and resends must enforce the same constraints. Pinning bindings, checking versions, defining dispatch boundaries, handling duplicates, and auditing help protect decisions when permissions or addresses change. Sent notifications cannot be recalled automatically, so content should be minimal and actions through links must still obey the workflow.
