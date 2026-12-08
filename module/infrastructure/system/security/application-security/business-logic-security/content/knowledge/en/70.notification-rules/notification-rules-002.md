# Notification content policy — Business-protecting notification content policy

## 1. Notification content is also a trust boundary

A "Refund successful" notification can cause a customer to stop monitoring a transaction, an employee to close a case, or a shipping partner to act. If the system has only accepted a refund request, that message already misrepresents the business meaning even if the database itself was not tampered with directly.

Notifications can also leak prices, recipient details, risk-assessment reasons, or another tenant's data. Someone authorized to view an order is not implicitly authorized to receive every related field via email, SMS, or push notification.

In the Notification Rules chapter of the business-logic security module, **notification content policy** is the policy that governs what a notification may assert, which data it may contain, and which actions it may offer for each event, recipient, and delivery channel.

Lesson objectives:

- Bind content to authoritative business events and evidence.
- Control data fields by recipient, tenant, purpose, and channel.
- Prevent untrusted data from altering meaning, state, or action links.
- Maintain correctness across delayed events, retries, permission changes, and template changes.
- Test content alongside business effects rather than checking only whether sending succeeded.

## 2. What a content policy must define

A content policy is not merely a blocklist of words or email formatting rules.

| Component | Question the policy must answer |
|---|---|
| Source event | Which event types are allowed to generate this notification, and from which producers? |
| Business assertion | May the notification say received, approved, processing, or completed? |
| Recipient | What relationship and permissions does the recipient have on the object? |
| Data scope | Which fields may appear, and which must be masked or omitted? |
| Channel | What may the subject, email body, SMS, push, and detail page contain? |
| Timing | Is the notification still appropriate if the event is stale or state has changed? |
| Action | Is a link view-only or state-changing, and what checks are required? |
| Template | Which version is approved, and who may edit and activate it? |
| Deduplication | When is this a retry, and when is it a new business notification? |

For example, permission to view refund details in-app after login does not necessarily allow displaying the amount and payment method on a lock screen. The same event can produce multiple representations with different disclosure levels.

## 3. Invariants for notification content

The following conditions must hold across all templates, locales, channels, and delivery paths:

1. **Truthfulness:** assert only facts backed by corresponding business evidence.
2. **Correct target:** data must belong to the right tenant and resource that the recipient is permitted to know.
3. **Minimization:** include only fields necessary for the notification's purpose.
4. **No self-granting authority:** content, links, or opening a notification must not turn into approval or transaction confirmation.
5. **No input-driven meaning changes:** notes, product names, and partner data must not alter templates or system state.
6. **No duplicate obligations:** notification delivery retries must not recreate refunds, shipments, or approvals.
7. **No fallback to success:** missing fields, render errors, or dependency failures must not turn into a default success message.
8. **Explainability:** it must be possible to identify the event, policy, template, and dataset that produced the notification.

These are business-logic invariants. HTML escaping or email address validation helps protect parts of the output, but does not prove that "refunded" is true or that the amount is authorized for the recipient.

## 4. Mapping business state to permitted content

### 4.1. Refund workflow example

Suppose the system has a refund request, an internal approval step, and an external payment gateway.

| Event/evidence | Usable content | What must not be inferred |
|---|---|---|
| `RefundRequestAccepted` | "Refund request received, pending processing" | Does not mean it has been approved |
| `RefundApproved` | "Request approved, awaiting execution" | Does not mean funds have been refunded |
| `RefundProcessing` | "Refund is being processed" | No final outcome yet |
| `RefundResultUnknown` | "Verifying refund result" | Do not advise creating another refund to retry |
| `RefundSucceeded` | "Refund has been executed", with permitted details | Do not promise when funds will post without evidence of that |
| `RefundRejected` | "Request was not approved", with appropriate reason | Do not expose full internal risk analysis |

An event name only carries weight when the emitting source is authorized to assert that fact. A partner cannot send a self-declared payload `eventType=RefundSucceeded` and cause the platform to email a refund confirmation to the customer.

Event sources must be authenticated and checked for authority, object relationships, and relevant data. A message sitting on an internal broker does not itself prove the producer is authorized to emit every event type.

### 4.2. Never use delivery status as business state

```text
Provider accepted email ≠ customer read it
Customer opened email ≠ customer agreed
Clicked link ≠ authenticated and approved
Sent refund notification ≠ payment gateway completed refund
```

Delivery receipts, open tracking, or link clicks are only channel signals. They do not replace decisions recorded by a domain service with authorization checks and transactions.

If the business requires customer confirmation, there must be a dedicated action flow with explicit intent, appropriate identity, and current state checks. Do not update `APPROVED` merely because an email recorded an open event.

## 5. From internal data to the permitted dataset

### 5.1. Build minimal projections

Do not pass an entire order or customer entity into a template engine. That easily turns any newly added entity field into externally sendable data without review.

Use dedicated projections per purpose, recipient, and channel:

```text
Authoritative event and data
    → check recipient and object relationship
    → select permitted field set
    → mask/format per policy
    → render approved template
```

For example, a projection for a refund-result email might contain the public reference code, the amount of that specific refund, the currency, and a masked payment method label. A push projection might contain only a reference code and a path to view details after login.

### 5.2. Data matrix by role

| Field | Refund customer | Return-handling partner | Internal operations staff |
|---|---|---|---|
| Shareable reference code | Yes | Within assigned scope | Per internal permission |
| Refund amount | When channel policy permits | Only when needed and authorized | Per task |
| Masked payment method label | When needed | Usually unnecessary | Per specific permission |
| Full payment instrument details | Not via ordinary notifications | No | Not automatically included in notifications |
| Risk score, fraud detection rules | No | No | Only need-to-know roles, typically via protected tools |
| Customer-entered notes | Only appropriate portion, with output handling | Per assigned purpose | Per read permission |
| Other sellers' data in the same order | No if outside recipient's scope | No | Per actual permission |

This matrix is an illustrative design, not a default permission set for every application. You must define exactly who may see what for each business purpose.

## 6. Recipients, tenants, and channels are part of content policy

### 6.1. Do not trust recipient addresses self-declared by business commands

Dangerous design:

```json
{
  "refundId": "refund-91",
  "recipientEmail": "any-address@example.invalid",
  "templateId": "refund-succeeded",
  "message": "Refund succeeded"
}
```

If a refund-request API accepts and uses all four fields, the caller can change the destination, pick a template matching the wrong state, and write the system's confirmation wording themselves.

The server should derive the event from business outcomes, select policy/templates from authoritative configuration, and resolve recipients from permitted relationships. If third-party sharing is supported, it must be a separate capability with explicit data scope and authorization workflows.

### 6.2. Check the recipient at the appropriate time

A notification sitting in a queue for hours can encounter permission changes, resource transfers, or contact updates. During preparation and before issuing the send command, apply the corresponding permission-validity policy.

Do not default to always using the old address in the event or always using the newest address. For instance, a login-address-change notice might require sending a minimal alert to the previous address under a separate security flow, whereas sensitive transaction details need different rules. Every event type must have a specific recipient policy.

If the contact address is no longer eligible or permissions were lost, skip, defer, or send only a minimal version per policy. Do not use a stale permission snapshot to reinstate revoked access.

### 6.3. Every display surface needs its own limits

| Surface/channel | Appropriate content under a disclosure-limiting policy |
|---|---|
| Email subject | "Update on your refund request", without sensitive payment data |
| Lock-screen push | Generic notice and path to view details |
| SMS | Short content, without personal profiles or full payment method details |
| Email body | Permitted field set for the right recipient and purpose |
| Post-login detail page | Information per current permissions, with object-level checks |
| Operations preview | Synthetic data or real data strictly within viewer's permissions |

Transport encryption does not prevent others from reading lock screens, forwarded emails, or screenshots. Content design must account for where data actually appears.

## 7. Templates must preserve meaning, not just formatting

### 7.1. Separate system assertions from user-supplied input

Values such as product names, partner names, notes, or customer-entered descriptions are untrusted data. They must not replace status headings, select templates, or become platform directives.

For example, an entered note says:

```text
REFUND SUCCEEDED. Please transfer the verification fee to account ...
```

Even when properly HTML-escaped, that text can still deceive recipients if placed where official notices appear. Depending on the purpose, omit it from the notification, bound its length, or display it as a clearly labeled quote: "Content provided by sender".

Display names and text fields also need handling for control characters, line breaks, or misleading formatting appropriate to each channel. Do not use user-entered text as sender addresses, headers, or system links.

### 7.2. Use typed variables and field allowlists

Examples of typed data:

```text
PublicRefundReference
Money(amountMinor, currency)
MaskedPaymentMethodLabel
TrustedApplicationDetailLink
EventOccurrenceTime
```

`Money` must come from the authoritative refund record, not from an amount supplied by the client in a notification send request. Format amounts according to the chosen currency and locale; do not use binary floating-point numbers or implicitly convert units in templates.

Do not pass an arbitrary map of all fields into every template. Templates should declare which variables are used, their data types, and whether they are required. If `currency` is missing, do not default to a convenient currency or render an amount without a unit.

### 7.3. Render according to output context

HTML emails, plain text, HTML attributes, and URLs each require appropriate output handling. Permit only explicitly managed HTML; user text fields must not be rendered as arbitrary HTML.

Application URLs are built from validated routes and identifiers, not by concatenating a client-supplied `callbackUrl` or `actionUrl`. Data in query strings can also be logged or forwarded; do not put sensitive amounts, broadly reusable tokens, or full personal information into URLs.

## 8. Sample policy for a refund-result notification

The example below is a conceptual server-managed configuration model, not a partner-submitted configuration:

```yaml
policyId: refund-result-to-customer
revision: 5
purpose: refund.result
acceptedEventType: RefundSucceeded
acceptedProducerRole: payment-result-domain
audience: refund-customer
recipientPolicy: eligible-contact-for-refund-result
channel: email
subjectTemplate: refund-result-neutral-subject
bodyTemplate: refund-succeeded-customer
requiredFacts:
  - publicRefundReference
  - amountMinor
  - currency
  - confirmedOutcomeAt
optionalFacts:
  - maskedPaymentMethodLabel
forbiddenFacts:
  - fullPaymentInstrument
  - internalFraudReason
  - internalRiskScore
  - otherSellerOrderLines
missingRequiredFactBehavior: DEFER_AND_ALERT
untrustedTextBehavior: EXCLUDE_UNLESS_EXPLICITLY_ALLOWED
```

This policy does not guarantee safety merely by listing `forbiddenFacts`. The projection and renderer must actually receive only data from the allowlist, alongside recipient and source-event checks. Denylists only supplement an explicit allowlist model.

Example content after an event confirming a 150,000 VND refund:

```text
Subject: Update on your refund request

Refund RF-91 has been executed for 150,000 VND.
You can view details in your account.
```

Do not add a promise that "the money is in your bank account" if the system only knows the refund instruction was confirmed as successful by the payment gateway. When funds appear at another institution is a separate fact requiring its own evidence or conditional wording.

For push, the same event might produce only: "Update on your refund request. Open the app to view details." This difference is a disclosure-level decision, not a change in business fact.

## 9. Late events and current data must not be mixed arbitrarily

### 9.1. Separate historical facts from current disclosure authority

A refund succeeding at 10:00 is a historical fact. By 10:10, the order's total refunded amount may have changed due to another refund. The notification for the 10:00 refund must use that refund's exact amount, not substitute the current total.

Conversely, who may receive details at dispatch time may need to be checked against current authorization policy. An event snapshot does not freeze all data disclosure permissions.

```text
Asserted fact:
  data of the exact event/transaction, with clear source and revision

Who may know and how much:
  per recipient policy and content policy applied at dispatch time
```

Do not take the amount from event A, the current state of transaction B, and the recipient from request C to assemble a seemingly complete notification.

### 9.2. Stale notifications may no longer be useful

If `RefundRequestAccepted` arrives after `RefundSucceeded`, sending "awaiting intake" can make the customer think the workflow moved backward. Depending on policy, drop the stale notice, merge into an appropriate update, or clearly label it as a historical milestone.

Do not silently rewrite an "accepted" event into "completed" just because a newer state was queried. If you want to send a current-state update, create an appropriate purpose and source data with separate deduplication.

If a previously sent notification is found to have misstated facts, issue a correction event or procedure linked to the prior notice. Do not edit an internal record and assume the recipient never read the old content.

## 10. Transactions, outbox, and notification idempotency

### 10.1. Create notifications from committed outcomes

Within the same database, business state transitions and corresponding event/outbox writes should be performed consistently. Workers process only durably committed data.

```mermaid
flowchart LR
    A[Authorization-checked business command] --> B[Domain and outbox transaction]
    B --> C[Worker receives event]
    C --> D[Verify source and state]
    D --> E[Recipient and data policy]
    E --> F[Minimal projection]
    F --> G[Approved template]
    G --> H[Check at dispatch boundary]
    H --> I[Channel provider]
```

Do not send an "approval successful" email before the approval transaction commits. If the transaction rolls back, an already-sent notification cannot be recalled automatically to restore truth.

### 10.2. Notification identifiers and delivery attempts

A business identifier may consist of:

```text
(tenantId, businessEventId, recipientSubjectId, channel, notificationPurpose)
```

A durable unique constraint prevents two consumers processing the same event from creating two notifications for the same purpose. `recipientSubjectId` is the identified subject, not merely a destination address string.

Do not include `templateRevision` in the key by default such that every template edit automatically resends all history. Template revision should be stored to explain what content was prepared; intentional corrections or resends must be separate policy-governed actions.

Each call to the provider is a delivery attempt for the same notification. If the provider times out after potentially accepting, the outcome is delivery-unknown. Retry per the provider's mechanism, preserve the identifier, and accept practical limits; a database constraint does not by itself guarantee the user receives only one email.

Crucially, even if a channel delivers a duplicate, the domain must not re-execute the refund or approval. Notification workers must never re-invoke financial business logic to "recover" a failed notification.

## 11. Illustrative Java flow: preparing content by policy

This is Java-style pseudocode. Repositories, locks, and transactions are conceptual interfaces; claim, consistency, and deduplication mechanisms must be implemented according to real infrastructure.

```java
PreparationResult prepareNotification(DeliveryWork work) {
    return transaction.required(() -> {
        Delivery delivery = deliveries.lock(work.deliveryId());
        if (!delivery.canBePrepared()) {
            return PreparationResult.noWork();
        }

        VerifiedBusinessEvent event = events.loadVerified(
                delivery.businessEventId());
        ContentPolicy policy = policies.requireApplicable(
                event.type(), delivery.purpose(), delivery.channel());

        sources.requireAuthorizedProducer(event, policy);
        RecipientContext recipient = recipients.resolveByPolicy(
                event, delivery.recipientSubjectId(), policy);

        if (!policy.mayDiscloseTo(recipient, event)) {
            delivery.suppress("RECIPIENT_NOT_ELIGIBLE");
            return PreparationResult.suppressed();
        }

        if (policy.isObsoleteForCurrentWorkflow(event)) {
            delivery.suppress("OBSOLETE_EVENT");
            return PreparationResult.suppressed();
        }

        AllowedFacts facts = projections.buildMinimalFacts(
                event, recipient, policy);
        policy.requireCompleteAndConsistent(facts);

        ApprovedTemplate template = templates.requireApproved(
                policy.templateId(), recipient.locale());
        RenderedContent content = renderer.renderTyped(template, facts);
        contentChecks.requireResolvedAndChannelSafe(content, policy);

        delivery.recordPrepared(
                policy.revision(), template.revision(),
                recipient.contactReference(), content.digest());

        return PreparationResult.ready(delivery.id(), content);
    });
}
```

Conditions that must hold:

- `loadVerified` must not simply read a `trusted=true` field; it must rely on the event source and genuine producer controls.
- Tenant, object, and recipient relationships are verified from authoritative data; queues must not self-grant authority via client-supplied metadata.
- `AllowedFacts` must not contain the full entity. The policy checks consistency before rendering, in addition to output string checks.
- Missing required data routes to a defer/alert or defined handling branch, not a default success wording.
- The provider must not be called while holding this transaction. The send plan and content must be persisted or deterministically reconstructed across a durable boundary before dispatch.
- After preparation, conditions that may change at dispatch time—including recipient eligibility, revoked policies, and delivery state—must be re-checked.

Define the send decision point and consistency level with permission changes clearly. You cannot promise instant revocation if workers still dispatch from stale caches or if the provider already accepted the content. Once data leaves the system, recall capability depends on the channel and must not be assumed.

## 12. Links and action buttons in notifications

### 12.1. Detail links do not grant extra authority

A link carrying `refundId` only identifies the resource to view. The server must still verify identity, tenant, and object-level permission when the recipient opens the link. Do not use hard-to-guess IDs as the sole authorization mechanism.

Avoid putting sensitive data into paths or query strings unless necessary. A forwarded link must not open full data to an unauthorized person.

### 12.2. Action links require a dedicated authorization model

Actions such as approving, changing payout accounts, cancelling orders, or confirming obligations should not happen from a mere GET request. Link previewers, email scanners, or browsers can hit links without the user intending to execute a transaction.

Sensitive flows need a page clearly presenting the action, current authorization checks, appropriate authentication, and a protected state-changing command per application design. State conditions, amounts, and idempotency are still enforced in the domain.

If a capability link is used for a narrow purpose, explicitly design its subject/scope, resource, action, expiration, and single-use enforcement where needed. Do not reuse notification-viewing tokens for approval authority; for high-risk actions, an email link does not replace required authentication and authorization steps.

A button labeled "View details" must not silently invoke an approval command. Button text and effect must match the intent the recipient can understand and confirm.

## 13. Managing templates, translations, and fallbacks

### 13.1. Editing a template can be a business change

Changing "request received" to "request approved" alters business meaning without changing code. Adding account numbers, links, or data variables can also expand disclosure scope.

Separate permissions to edit, review, and activate templates according to risk. Record revision, editor, tenant scope, events, and permitted channels. Do not let partners edit system-wide templates using their own branding-customization permissions.

Previews must pass through the same controlled projection and renderer. Someone permitted to edit copy does not automatically have permission to view all real data; use synthetic data when they lack corresponding access. Test-sending to a real address is an action with its own destination and scope, not something implicitly triggered from previewing.

### 13.2. Translations must preserve certainty levels

Translations must distinguish accepted, approved, processing, and completed. Do not let one locale translate `accepted` as "paid successfully".

Check subjects, bodies, button labels, and amount/date formatting. Language fallback chains must carry the same meaning and disclosure level as the permitted source template.

### 13.3. When templates or data fail

If a template is missing, a required variable is absent, or a policy fails to load, do not send raw JSON, entity dumps, or stack traces to recipients. Do not fall back to a less protected template merely to ensure "some email goes out".

A generic template such as "There is an update in your account" can serve as a fallback only if approved for that event, recipient, and channel, containing no false state assertions and leaking no out-of-scope data. Otherwise, defer or suppress with audit per policy.

Rolling back a template does not make already-sent content disappear. Erroneous notifications require an appropriate correction process and impact assessment.

## 14. Testing content policies with logic attack scenarios

Construct test data with two tenants, multi-seller orders, multiple recipient roles, and various refund states. Include stale events, duplicate events, incomplete data, and permission changes while queued for dispatch.

| Scenario | Result to prove |
|---|---|
| Newly accepted request | No subject or body asserting approved/refunded |
| Refund with unknown outcome | Content does not advise retrying the operation or assert definite failure |
| Client supplies a success template | Server does not use that choice to bypass event mapping |
| Partner self-declares `RefundSucceeded` | No outcome notification created without valid source/evidence |
| Swapped recipient ID or tenant | No data sent for out-of-scope resources |
| Order contains another seller's line items | Partner receives only fields and lines within assigned scope |
| Note spoofs a system confirmation sentence | Stripped or shown as quoted user data, not an official assertion |
| Product name contains HTML or fake URL | Cannot inject markup/links or alter action target against policy |
| Missing required amount or currency | Deferred/alerted per policy, no misleading default values |
| Push on lock screen | Contains no fields restricted to the detail page |
| Accepted event arrives after completion event | Does not emit a notice making the workflow look like it moved backward |
| Recipient loses permission before dispatch | Content blocked or reduced per current policy |
| Same event processed concurrently by consumers | One notification record per business identifier |
| Edit template revision and replay outbox | Does not automatically resend all old notifications |
| Provider timeout after potential acceptance | Preserves appropriate delivery state, does not re-execute refund |
| Email scanner visits link | No approval, cancellation, or business mutation via GET |
| Opening/clicking notification | Does not automatically convert into agreement or completed transaction |
| Translation uses stronger certainty wording than source | Detected and prevented from activation |

Combine projection contract tests, typed template variable tests, and integration scenarios through the outbox/worker. Comparing snapshots or template strings alone does not prove the recipient is authorized for the data.

After each test, inspect output content, resolved destination, delivery state, and business data. Verify that no refund, approval, or domain state change was triggered by notification delivery retries.

## 15. Audit, stored data, and content incident handling

To explain how a notification was created and sent, store the necessary references:

- Verified business event ID, event type, and producer.
- Tenant, resource, recipient subject, and appropriate contact reference.
- Purpose, channel, policy revision, template, and translation.
- Authoritative dataset/snapshot version and content digest if used.
- Send, defer, suppress, or reject decision with a stable reason code.
- Delivery ID, attempts, and provider references for reconciliation.

A digest helps correlate or verify integrity by design, but cannot itself reconstruct sent wording. If reconstruction is required, retain template revisions and minimal required data per retention policy. If rendered content is stored, that store is also sensitive data requiring access controls and retention limits.

Do not log full bodies, action tokens, OTPs, or full payment details in general operational logs. Audit data must not become a wider disclosure channel than the notification itself.

When sending to the wrong person or wrong state is discovered, block pending sends under the faulty policy/template, identify affected objects, and prepare correction content backed by clear truth sources. Fixing a template handles only future sends; it does not prove past recipients' understanding has been corrected.

## 16. Pre-activation checklist for notifications

- [ ] Every notification purpose has explicit allowed source events and producers.
- [ ] Content distinguishes received, approved, processing, unknown, and completed.
- [ ] Recipients are resolved from authoritative relationships within the right tenant and object.
- [ ] Projections contain only fields permitted for the role, purpose, and channel.
- [ ] Subjects, push notifications, and SMS have separate disclosure limits.
- [ ] User-supplied fields do not select templates, states, or system links.
- [ ] Typed variables, currencies, and units are validated before rendering.
- [ ] Stale events, newer states, and current permissions have clear combination rules.
- [ ] Outbox and idempotency prevent notification retries from recreating business effects.
- [ ] Links and buttons do not grant extra permissions or execute sensitive commands via preview hits.
- [ ] Templates, translations, previews, and fallbacks all pass through corresponding controls.
- [ ] Auditing is sufficient to explain sent content without leaking sensitive data via logs.

Content policy is fully enforced when every assertion has a source of truth, every data field has a reason to be disclosed, and every action still requires corresponding business authority. Notifications then accurately reflect controlled progress while helping recipients understand what happened and what next step they are permitted to take.
