# Notification history

A screen displaying "email sent" does not answer which recipient was selected, which version of content was used, whether the provider accepted or delivered it, or whether the user actually confirmed the business action.

**Notification history** is a structured record of creation, dispatch decisions, delivery attempts, feedback, and interactions with notifications. In business-logic security, this history helps detect misdirected sends, data leaks through history, duplicate deliveries, audit tampering, or using notification status to bypass approval steps.

This lesson belongs to the **Notification Rules** chapter in the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is on business invariants, state machines, object-level authorization, transactions, idempotency, and logic-attack testing.

After this lesson, learners will be able to:

- Distinguish business notifications, channel deliveries, send attempts, and feedback events.
- Design history that accurately reflects levels of evidence.
- Control permissions to view, mark as viewed, resend, and export history.
- Keep history consistent across retries, out-of-order webhooks, timeouts, and permission revocations.
- Prevent notification status from becoming a shortcut that mutates business state.

## 1. What must notification history prove?

Suppose a procurement system has request `REQ-42` requiring manager approval. When an employee submits the request, the system creates a notification for authorized approvers and may deliver it via in-app, email, or SMS.

A useful history must answer:

| Question group | Required information |
|---|---|
| Why does the notification exist? | Source event, notification rule, resource, and business version |
| Who is the recipient? | Subject within tenant, recipient selection basis, endpoint, and contact version |
| What content was used? | Template, locale, version, snapshot data, and content protection |
| Which steps occurred? | Intent created, scheduled, provider called, provider accepted, delivery feedback |
| Were there retries? | Attempts, unknown outcomes, causes, and resend links |
| Who interacted? | Open-reporting source, in-app viewing session, or separate business confirmation |
| Who may view history now? | Current permissions on the notification, resource, and individual fields |

A single generic `status = SENT` row for the whole process cannot answer these questions.

## 2. Separating data layers

In this lesson's examples, one logical notification belongs to **one recipient**. Bulk notifications may share a parent group, yet each recipient still requires a distinct data boundary.

| Layer | What does it represent? | Example |
|---|---|---|
| Logical notification | One notification intent about a business event for one subject | Notify manager M that REQ-42 needs approval |
| Delivery | One delivery of the notification over one channel | Email to the selected contact endpoint |
| Attempt | One attempt to communicate with a provider or delivery infrastructure | Second send API call |
| History event | One recorded event about the lifecycle | PLANNED, SUBMISSION_UNKNOWN, DELIVERED_REPORTED |
| Provider receipt | An observation reported by an external source | Delivery or bounce callback |
| View/interaction receipt | Trace of interaction with the notification | User opened details in an authenticated session |

One notification can have multiple deliveries by channel; one delivery can have multiple attempts. Callbacks for an old attempt must not automatically alter the state of a newer attempt.

History displayed to users is typically a **projection** built from these layers. Projections can be updated or rebuilt. Source events must be protected under defined retention and integrity policies.

Notification history also differs from business audit logs. That a request was approved must be proven in the approval domain; notification history only links to that outcome when permitted.

## 3. Establish business invariants before building status tables

| Code | Invariant |
|---|---|
| INV-01 | Notifications are created only from server-accepted events and rules |
| INV-02 | Notifications, deliveries, attempts, and callbacks must link within the right tenant and recipient |
| INV-03 | View permission does not implicitly grant resend, recipient-change, or full-history export rights |
| INV-04 | Reprocessing an event does not create extra logical notifications beyond intent |
| INV-05 | Never record provider acceptance or delivery without corresponding evidence |
| INV-06 | Send timeouts do not automatically mean the provider did not accept or deliver |
| INV-07 | Duplicate or out-of-order callbacks do not create new business actions or deliveries |
| INV-08 | Sent, delivered, or opened never creates permissions or completes approvals automatically |
| INV-09 | Resending must verify permissions, state, content, and endpoint are still eligible |
| INV-10 | History must never leak secrets or data exceeding current permissions |
| INV-11 | Critical changes to history and send intent must remain consistent with their transactions |

These invariants must continue holding across detail APIs, list APIs, search, exports, background jobs, and provider callbacks.

## 4. States must reflect exact levels of evidence

### 4.1. Never use one word "sent" for every step

A normalized event set may include:

| Event | What can be concluded |
|---|---|
| `REQUESTED` | Server recorded the notification intent |
| `SUPPRESSED` | Not sent per policy; includes reason code |
| `PLANNED` | Delivery durably created or scheduled |
| `ATTEMPT_STARTED` | A send attempt began; unknown yet whether provider accepted |
| `PROVIDER_ACCEPTED` | Provider confirmed acceptance of the request |
| `SUBMISSION_UNKNOWN` | Undetermined whether provider accepted |
| `DELIVERED_REPORTED` | Appropriate source reported reaching the channel's delivery milestone |
| `RETRY_SCHEDULED` | Retry planned under defined contract |
| `FAILED_PERMANENT` | Basis exists not to continue this delivery per policy |
| `CANCELLED_BEFORE_SUBMIT` | Cancelled prior to external transmission at established cutoff |
| `OPEN_REPORTED` or `CLICK_REPORTED` | Source reported interaction; does not prove a specific person understood content |
| `VIEWED_IN_APP` | Server recorded in-app viewing per product definition |

These are illustrative names, not a universal enum for all providers.

### 4.2. "Delivered" depends on the channel

For email, a provider may only confirm handing the message to the recipient's mail server. That does not prove the message landed in the inbox or was read by the recipient.

For example, Amazon SES defines delivery time as when the email is delivered to the recipient's mail server; its documentation also separates open, click, bounce, and delivery delay events. [Amazon SES — Contents of event data](https://docs.aws.amazon.com/ses/latest/dg/event-publishing-retrieving-sns-contents.html).

For push or SMS, read each channel's contract accurately. Never collapse every feedback signal into "user received it".

### 4.3. Interaction is not approval

An email can have images fetched or links scanned automatically. A link can also be forwarded. Therefore:

```text
OPEN_REPORTED ≠ authorized person read it
CLICK_REPORTED ≠ request approved
DELIVERED_REPORTED ≠ business workflow completed
```

Even `VIEWED_IN_APP` reflects only an action observed by the application, not that the user understood or approved the content.

If the business requires "acknowledgment of receipt", design a dedicated command with identity, object, and content version. If approval is required, it must go through an authorization- and state-checked approval workflow.

OWASP recommends enforcing transaction authorization steps server-side and verifying authorization at execution time to prevent step-skipping or tampering with confirmed content. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 5. Abuse example: using history to bypass approval

A flawed implementation might do:

```java
if (notificationHistory.hasDelivered(approvalRequestId)) {
    approvalRequest.markApproved();
}
```

An attacker needs no approval permission if they can spoof callbacks, exploit mismatched object links, or trigger a valid delivery event from the provider for another notice.

A sound design separates:

```text
Notification service:
    Records notification progress.

Approval service:
    Verifies actor, object, version, and state.
    Executes approval decision.
    Emits approved event.

Notification history:
    May display a reference to the approval event if the viewer has permission.
```

History endpoints have no authority to modify `approved_price`, `approval_status`, owner, or other business fields merely because a callback arrived.

Do not expose arbitrary update APIs such as:

```http
PATCH /notifications/{id}

{
  "status": "READ",
  "approvalStatus": "APPROVED"
}
```

A mark-as-viewed DTO serves only viewing traces and must independently verify the subject. Never bind request bodies directly onto entities shared with approval logic.

## 6. Data to retain for meaningful history

### 6.1. Link to business events and versions

Notifications should bind to:

```text
tenant_id
source_event_id
source_event_type
business_resource_type
business_resource_id
business_resource_version
notification_rule_key
notification_generation
recipient_subject_id
audience_policy_version
```

`notification_rule_key` identifies a stable business rule. Updating templates should not accidentally alter deduplication keys and replay all notifications.

`notification_generation` represents a new policy-governed notification intent, such as an authorized reminder. It is server-managed; clients must not increment it to bypass deduplication.

If the same event ID reappears with a different business payload, do not treat it as a normal update. Detect the conflict in the inbox or source-event verification step.

### 6.2. Do not re-render history from current data

If a purchase request changes from version 3 to 4, using current data to re-render the "sent email" can display content that was never sent.

You can retain:

- Template ID, version, and locale.
- Permitted data snapshot.
- Reference to protected rendered output, if needed.
- Content digest for comparison.
- Resource and policy versions at creation time.

A digest does not prove correctness and does not replace necessary evidence. It also does not encrypt data: guessable content can be brute-forced to match digests.

Do not store OTPs, bearer tokens, or secret-bearing action URLs in ordinary history views. Store descriptions like "confirmation link generated", token references, and expirations rather than raw token values.

### 6.3. Record exact recipient and endpoint used

A delivery record might look like:

```json
{
  "delivery_id": "delivery-9",
  "notification_id": "notification-42",
  "tenant_id": "TENANT_1",
  "recipient_subject_id": "manager-M",
  "channel": "EMAIL",
  "destination_reference": "contact-17",
  "contact_version": 4,
  "masked_destination": "m***@example.test",
  "resend_generation": 0,
  "eligibility_epoch": 8
}
```

`destination_reference` must point to protected data or an appropriate endpoint snapshot. If pointing to a mutable contact row, retain enough versioning to know which endpoint was actually used.

Matching email strings do not mean two subjects or two tenants share the same authorized recipient.

## 7. Condensed data model

The PostgreSQL example below illustrates boundaries across logical notifications, deliveries, attempts, and events. Tenant, subject, resource, contact, inbox, and outbox tables are omitted.

```sql
CREATE TABLE notification (
    id                       UUID PRIMARY KEY,
    tenant_id                UUID NOT NULL,
    source_event_id          UUID NOT NULL,
    rule_key                 VARCHAR(100) NOT NULL,
    recipient_subject_id     UUID NOT NULL,
    notification_generation  BIGINT NOT NULL DEFAULT 0,
    resource_type            VARCHAR(80) NOT NULL,
    resource_id              UUID NOT NULL,
    resource_version         BIGINT NOT NULL,
    template_version         VARCHAR(80) NOT NULL,
    content_snapshot_ref     UUID,
    created_at               TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, id),
    UNIQUE (
        tenant_id, source_event_id, rule_key,
        recipient_subject_id, notification_generation
    ),
    CHECK (notification_generation >= 0)
);

CREATE TABLE notification_delivery (
    id                     UUID PRIMARY KEY,
    tenant_id              UUID NOT NULL,
    notification_id        UUID NOT NULL,
    channel                VARCHAR(24) NOT NULL,
    destination_ref        UUID NOT NULL,
    contact_version        BIGINT NOT NULL,
    resend_generation      BIGINT NOT NULL DEFAULT 0,
    eligibility_epoch      BIGINT NOT NULL,
    state                  VARCHAR(40) NOT NULL,
    version                BIGINT NOT NULL DEFAULT 0,
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, notification_id, id),
    UNIQUE (
        tenant_id, notification_id, channel, resend_generation
    ),
    FOREIGN KEY (tenant_id, notification_id)
        REFERENCES notification (tenant_id, id),
    CHECK (resend_generation >= 0),
    CHECK (version >= 0)
);

CREATE TABLE notification_attempt (
    id                     UUID PRIMARY KEY,
    tenant_id              UUID NOT NULL,
    delivery_id            UUID NOT NULL,
    attempt_no             INTEGER NOT NULL,
    provider_account_ref   UUID NOT NULL,
    provider_message_id    VARCHAR(200),
    started_at             TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, delivery_id, id),
    UNIQUE (tenant_id, delivery_id, attempt_no),
    FOREIGN KEY (tenant_id, delivery_id)
        REFERENCES notification_delivery (tenant_id, id),
    CHECK (attempt_no > 0)
);

CREATE TABLE notification_history_event (
    id                     UUID PRIMARY KEY,
    tenant_id              UUID NOT NULL,
    notification_id        UUID NOT NULL,
    delivery_id            UUID,
    attempt_id             UUID,
    event_type             VARCHAR(60) NOT NULL,
    source_kind            VARCHAR(40) NOT NULL,
    occurred_at            TIMESTAMPTZ,
    recorded_at            TIMESTAMPTZ NOT NULL,
    reason_code            VARCHAR(80),
    evidence_ref           UUID,
    safe_details           JSONB NOT NULL,
    FOREIGN KEY (tenant_id, notification_id)
        REFERENCES notification (tenant_id, id),
    FOREIGN KEY (tenant_id, notification_id, delivery_id)
        REFERENCES notification_delivery (
            tenant_id, notification_id, id
        ),
    FOREIGN KEY (tenant_id, delivery_id, attempt_id)
        REFERENCES notification_attempt (
            tenant_id, delivery_id, id
        ),
    CHECK (attempt_id IS NULL OR delivery_id IS NOT NULL)
);
```

Composite foreign keys preserve lineage: events of notification A cannot reference delivery B merely because both belong to the same tenant.

This schema assumes at most one delivery per channel and generation per notification. If the product needs multiple endpoints on the same channel, include the appropriate endpoint binding in the model and unique key.

These tables do not yet show all event-type constraints, permission policies, contact encryption, partitioning, or callback deduplication mechanisms. Never treat JSONB columns as dumping grounds for unvalidated payloads.

## 8. Creating notifications and history transactionally

### 8.1. Never send before business commit

A flawed sequence:

```text
Send email "request created"
    → Request-creation transaction rolls back
    → Email and history make the recipient believe the request exists.
```

Within the same database, persist the business change, notification intent, initial history, and outbox in the same transaction.

With a separate notification service, the business service writes to its outbox alongside the business change. The notification service consumes the committed event, then persists inbox, notification, history, and outbound outbox within its own transaction. These are two transaction boundaries joined by durable messaging, not one distributed transaction spanning both services.

### 8.2. Java example creating a notification for one recipient

This illustrative code focuses on the planning transaction, not a standalone program:

```java
@Transactional
public UUID planNotification(
        VerifiedBusinessEvent event,
        UUID recipientSubjectId
) {
    // Event and payload are verified on the trusted ingress path.
    NotificationRule rule = rules.resolve(event.type());

    AudienceDecision audience = audiencePolicy.evaluate(
            event, rule, recipientSubjectId
    );

    NotificationKey key = new NotificationKey(
            event.tenantId(),
            event.id(),
            rule.stableKey(),
            recipientSubjectId,
            audience.notificationGeneration()
    );

    CreateResult created = notifications.createOrGet(
            key,
            event.resourceReference(),
            rule.templateVersion(),
            snapshots.captureAllowedContent(event, rule)
    );

    if (!created.isNew()) {
        return created.notificationId();
    }

    UUID notificationId = created.notificationId();
    history.appendRequested(notificationId, audience);

    if (!audience.allowedToDeliver()) {
        history.appendSuppressed(
                notificationId, audience.reasonCode()
        );
        return notificationId;
    }

    DeliveryPlan plan = deliveryPolicy.plan(
            notificationId, audience, rule
    );

    deliveries.insert(plan);
    history.appendPlanned(plan);
    outbox.appendDispatchRequested(plan);

    return notificationId;
}
```

Assumptions of the example:

- Events are never constructed directly from arbitrary user-supplied bodies.
- `audiencePolicy` determines valid tenant and recipient; suppression is recorded only for subjects the system is permitted to record.
- `createOrGet` uses unique constraints to arbitrate and handles concurrent conflicts per library semantics.
- Reused event IDs with differing payloads are detected at inbox or verification steps rather than silently returning an old notification.
- Snapshot, notification, history, and outbox share the same local transaction.
- History entries are built with an allowlist builder.

`PLANNED` proves only that the send intent was persisted. It does not prove a worker has called the provider.

## 9. Send state machine and external outcome gaps

An attempt can follow this model:

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> ACCEPTED: Provider confirms acceptance
    STARTED --> REJECTED: Evidence of rejection
    STARTED --> UNKNOWN: Timeout or lost outcome
    UNKNOWN --> ACCEPTED: Reconciliation confirms acceptance
    UNKNOWN --> REJECTED: Basis confirms unaccepted or rejected
    UNKNOWN --> REVIEW_REQUIRED: Insufficient basis within deadline
    ACCEPTED --> [*]
    REJECTED --> [*]
    REVIEW_REQUIRED --> [*]
```

This is the submission state machine. Delivery feedback and interaction are separate dimensions; never chain `OPEN` after `ACCEPTED` as if they were the same kind of evidence.

A worker flow may include:

1. Claim work via leases or controlled contention mechanisms.
2. Re-check send eligibility, recipient, contact, and permission generation.
3. Create an attempt and durably write `ATTEMPT_STARTED`.
4. Call the provider outside transactions holding business locks.
5. Persist known outcomes in a short transaction.
6. For unknown outcomes, reconcile or retry per contract.

If the process crashes between step 4 and step 5, the provider may already have accepted. Never mark the attempt failed and resend under a new intent.

If the provider supports idempotency, use a stable key within the provider's scope and retention window. If not supported, acknowledge potential duplicate delivery on retries after unknown outcomes and define policies accordingly. Local unique constraints do not guarantee external exactly-once delivery.

Lease fencing can block stale workers from updating the database, but cannot recall already-transmitted network calls. Avoiding duplicate external submissions requires idempotency contracts or receiver-side mechanisms.

## 10. Provider callbacks: record observations, never grant business authority

### 10.1. Correlate using known bindings

Callbacks must be verified via provider mechanisms and bound to server-managed accounts, environments, and message bindings.

Correlation keys may include:

```text
provider
provider_account_reference
provider_message_id
recipient_binding, if provider batches multiple recipients in one message
```

Never rely solely on an email address or self-declared `notificationId` in the body as proof.

If the provider supports correlation metadata, that metadata must be server-issued and matched against stored bindings. It does not replace callback authentication.

A callback can arrive before the app finishes persisting the provider message ID. Hold it in an inbox for bounded delayed correlation. Never auto-create notifications from unmatched callbacks.

### 10.2. Deduplicate strictly per contract

If the provider supplies stable event IDs, store deduplication keys in the proper source namespace. Otherwise, adapters must recognize duplicates per contract.

Do not default to:

```text
UNIQUE(provider_message_id, status)
```

One delivery may legitimately emit multiple delay notices of the same kind. An overly broad key drops evidence.

Also do not assume hashing the raw body always catches duplicates: providers may alter metadata or retry timestamps. Distinguish logical events from callback delivery attempts.

Inbox, history events, and projection updates should share the callback-application transaction. Re-receiving callbacks must not spawn new deliveries or attempts.

### 10.3. Never treat late-arriving events as current state

An old `DELAYED` callback can arrive after `DELIVERED_REPORTED`. Reducers must follow provider semantics and the exact attempt rather than mechanically setting `current_status = callback.status`.

Complaints or interactions can arrive after delivery and belong to distinct dimensions. Retain both facts instead of forcing every event onto a single linear ladder.

`occurred_at` is source-reported time; `recorded_at` is when the system recorded it. Display both clearly for investigations. Timestamps alone do not prove cross-system ordering.

Valid callbacks update only notification delivery scope. They must never approve requests, change prices, or alter recipient permissions.

## 11. Permission to view history and view content

### 11.1. Scope by subject and tenant

All of these endpoints require checks:

```http
GET /me/notifications
GET /me/notifications/{id}/history
GET /notifications/{id}/content
POST /notifications/history-exports
GET /notification-exports/{id}/download
```

OWASP recommends checking authorization on every request and applying deny by default. This includes secondary APIs, static resources, and related download paths. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Querying a recipient's own history can start with:

```sql
SELECT id, resource_type, resource_id, resource_version
FROM notification
WHERE tenant_id = :verifiedTenantId
  AND recipient_subject_id = :authenticatedSubjectId
  AND id = :notificationId;
```

Even then, policy must still decide whether the current recipient may view metadata, content, or resource references.

### 11.2. Having received it once does not mean viewing all data forever

Define history visibility policies clearly:

- Some personal notifications may remain viewable as appropriate snapshots.
- Content about shared resources may need to be hidden or redacted once permissions are lost.
- Transport metadata may be restricted to authorized operators.
- Internal forensic history may need longer retention than in-app views.

Do not pick a single blanket rule for all notifications. What is mandatory is never treating send-time permission as permanent authority to download current resources.

Subjects, resource names, snippets, result counts, and recipient addresses can all contain sensitive data. Do not protect only the body.

### 11.3. Java example reading a recipient's own history

```java
public NotificationHistoryView getMyHistory(
        UserPrincipal principal,
        UUID notificationId
) {
    Notification notification = notifications
            .findByTenantAndRecipient(
                    principal.verifiedTenantId(),
                    principal.subjectId(),
                    notificationId
            )
            .orElseThrow(ResourceNotFoundException::new);

    HistoryVisibility visibility =
            historyPolicy.evaluateCurrentVisibility(
                    principal, notification
            );

    if (!visibility.mayViewMetadata()) {
        throw new AccessDeniedException();
    }

    List<HistoryEvent> events = history.findVisibleEvents(
            notification.tenantId(),
            notification.id(),
            visibility.allowedEventClasses()
    );

    return historyViews.toAllowedView(
            notification, events, visibility
    );
}
```

Components in this example represent application code to implement. `toAllowedView` explicitly selects fields rather than serializing full entities or raw callbacks.

Operational support flows use separate policies rather than borrowing "my" endpoints and letting callers pass arbitrary `recipientId` values.

Exports and attachment downloads must verify permissions at execution and download times. Caches must respect view policies and permission changes; unguessable notification IDs do not replace authorization.

## 12. Resending is a controlled action

### 12.1. Distinguish retry, resend, and reissue

| Action | Meaning | History link |
|---|---|---|
| Retry | Continue the same delivery per contract | Same delivery, additional attempt when appropriate |
| Resend | User or policy requests a new delivery | New delivery or generation, linked to prior one |
| Reissue | Issue a new notification or challenge when content, permissions, or deadlines change | New notification per policy, with superseding relationship |
| Reminder | An authorized business reminder | Separate intent, with schedule and limits |

Never increment generation merely because a worker reran.

Resend requests must verify:

- Resend permission for the exact notification and tenant.
- Business state still permits sending that content.
- Recipient and contact remain eligible.
- Content, tokens, and action links remain valid.
- Cooldowns, quotas, reason, and idempotency.
- Whether an outcome-unknown delivery already exists.

Permission to read history does not imply permission to resend. Resending also must not allow arbitrarily altering destinations.

### 12.2. Never resend expired tokens or decisions

Cancelled or version-changed approval requests must not be resent using old action links.

If a new challenge must be issued, that is a reissue workflow: re-evaluate permissions, data, expiration, and prior-challenge invalidation per policy. History records only safe references.

History screens must not offer "view original email" in ways that expose still-valid tokens to support staff lacking action permissions.

### 12.3. Prevent bombing and cross-user sends

Resend can be abused for harassment, cost generation, or account enumeration. Enforce appropriate limits by actor, tenant, notification, recipient, and channel.

Concurrent requests must be arbitrated via transactions, unique constraints, or equivalent mechanisms. In-memory cooldowns on one instance do not block requests across multiple instances.

Resend endpoints are authenticated commands with appropriate request-forgery protection per client type and idempotency. GET history or preview requests must never automatically resend notifications.

## 13. Permissions, contacts, and preferences change while waiting

Scenario:

```text
t1: Notification scheduled for manager M.
t2: M loses approval authority or leaves the group.
t3: Contact changes or channel is disabled per policy.
t4: Worker picks up old job and prepares to send.
```

If trusting the `t1` snapshot completely, the worker can disclose data to someone no longer eligible.

Policy must define what is fixed at creation and what is re-checked at submission:

| Data | Decision to specify |
|---|---|
| Source event and original content version | Retain to accurately reflect intent |
| Recipient eligibility | Re-check if permission changes could cause unauthorized disclosure |
| Contact endpoint | Pin version and update rules; never swap silently |
| Preferences or suppression | Apply per notification type and policy |
| Action links | Verify state, scope, and expiry at redemption time |
| Schedule and deadline | Never deliver purpose-expired content indefinitely |

Some security notifications may intentionally notify an old contact or multiple contacts about account changes. That must be an explicit rule about purpose and permitted data, not an excuse to reuse every old endpoint.

Finalize the cutoff point for cancellation or revocation. Once accepted by a provider, the system may be unable to recall an email or SMS. State clearly "cancelled before submission" or "stopped retrying"; never promise that already-transmitted copies were recalled.

`eligibility_epoch` can detect jobs created under an outdated permission generation. It helps only when incremented at the right times and checked at the send decision point; it cannot recall already-dispatched network calls.

## 14. Interaction traces and confirmations

### 14.1. Mark-as-viewed binds to the right subject

In-app receipts may contain:

```text
tenant_id
notification_id
viewer_subject_id
receipt_type
content_or_resource_version
recorded_at
interaction_reference
```

Never let clients set `viewer_subject_id` to someone else or supply past timestamps to falsify history. The server records observation time; client timestamps, if kept, carry separate labels and limits.

Mark-as-viewed can be deduplicated per subject and notification. Allowing "mark unread" is a UI state; do not erase evidence that the system once observed a view.

### 14.2. Business confirmations require a dedicated command

If a manager must acknowledge receipt, the command checks:

- Authenticated session and object-level permissions.
- The notification or resource being acknowledged.
- Content version and current state.
- Valid challenge if applicable.
- Idempotency and outcome transaction.

Scanners opening links must never trigger the command automatically. Landing pages can show appropriate content and require explicit user action, backed by authentication or purpose-built capabilities.

Acknowledging receipt is also not approval. Each outcome needs distinct names and conditions.

## 15. Protecting history content and integrity

- Select fields to store and display via allowlists, never copying raw requests or callbacks verbatim.
- Protect endpoints, snapshots, exports, and attachments with appropriate authorization.
- Never log API keys, OTPs, bearer tokens, or secret-bearing URLs in ordinary history.
- Escape content on display; templates or callbacks may contain unsafe HTML.
- Bound sizes, lengths, and data types of event details.
- Separate permissions to write events, operate deliveries, read history, and manage retention.
- Audit resends, exports, and sensitive-content access where needed.
- Append corrective events or redact data via workflow; never silently rewrite old delivery outcomes.

Application-level append-only logic does not prevent privileged database accounts from altering rows. Where higher assurance is required, define appropriate storage controls, verification checkpoints, or independent copies.

Retention must distinguish metadata, content, contact info, and provider evidence. There is no single default retention period for every system.

When content is deleted or redacted per policy, views should state that status clearly rather than rendering fresh data that misleads viewers into thinking it was the original sent content.

## 16. Using history for investigation and operations

A useful timeline might show:

```text
09:00  Notification created for M on REQ-42 version 3.
09:00  Email delivery planned.
09:01  Attempt 1 started.
09:01  Submission outcome unknown; reconciling.
09:02  Provider confirmed acceptance for the same delivery.
09:03  Provider reported delivery to mail server.
09:05  Open interaction reported; no approval decision yet.
09:10  Approval service recorded M approved version 3.
```

The last milestone appears only when a genuine business event exists and the viewer has permission. It is never inferred from the email-open milestone.

Useful metrics and queries:

| Group | What to observe |
|---|---|
| Durability | Send intents missing history or outbox entries |
| Progress | Age of pending deliveries, UNKNOWN attempts, unmatched callbacks |
| Deduplication | Duplicate notifications blocked, duplicate callbacks, concurrent resends |
| Authorization | Cross-tenant access attempts, requests for tokens or redacted content |
| Abuse | Resend spikes, sending to many endpoints, cooldown breaches |
| Quality | Wrong templates, render errors, bounces, suppressions, expired content |
| Evidence | Gaps between acceptance, delivery, and in-app receipts |

Count notifications, deliveries, and attempts separately. Summing all attempts as "notifications sent" distorts delivery rates and costs.

Do not use notification IDs or email addresses as unbounded metric labels. Detailed values belong in access-controlled history stores.

## 17. Logic attack test matrix

These are specifications for test cases to build during implementation, not test results for a specific application.

| Scenario | Required outcome |
|---|---|
| Source business transaction rolls back | No sendable intent created for uncommitted change |
| Consumer receives same event again | No duplicate logical notification created outside policy |
| Same source event ID with different payload | Conflict detected; old content not overwritten |
| Two workers process same intent | No two equivalent deliveries created against rules |
| Provider times out after accepting | Not recorded as definitely unsent; UNKNOWN path handled |
| Process crashes between submit and outcome write | No false assertion; reconciled or retried per contract |
| Duplicate callback | No new attempt or business action created |
| Stale DELAYED callback arrives after delivery | Does not regress projection by arrival order |
| Valid callback from another account | Does not update current account's delivery |
| Provider message batches multiple recipients | Receipt applies only to the matching recipient binding |
| Callback arrives before binding is saved | Held for bounded correlation; does not auto-create notification |
| Tamper notification ID to another person's | Cannot view unauthorized content or metadata |
| Tenant T1 uses ID from T2 | Cannot read, export, or resend across tenants |
| Lose resource permission after receiving | View reflects current policy and snapshot |
| View permission without resend permission | Resend rejected |
| Concurrent resends across instances | Cooldowns, quotas, and idempotency remain effective |
| Client edits destination on resend | Content not diverted to arbitrary endpoint |
| Token or approval request expired | Old action link not resent; reissued properly per business rules |
| Contact or eligibility changes before submit | Re-evaluated per policy with accurate reason recorded |
| Scanner or provider reports open/click | Does not auto-approve, acknowledge, or grant authority |
| Mark as viewed for another subject | Rejected; self-declared viewer never trusted |
| Template changes after sending | New content never masquerades as what was sent |
| Support views render containing token | Secrets never exposed via previews or exports |
| HTML or control chars in callback | Content never executes or spoofs events |
| History insert fails in required transaction | Partial intent or state never committed |
| Content redacted per policy | View explicitly reflects redaction rather than substituting current data |

Concurrency tests need real transactions and controlled ordering. Mocking "called history write method" does not prove atomicity or crash recovery.

Use provider stubs or sandboxes to simulate duplicate callbacks, out-of-order callbacks, multi-recipient messages, timeouts, and early callbacks. Inspect notifications, deliveries, attempts, history, inbox, outbox, and source business state.

## 18. Decisions to finalize before implementation

1. By which intent, recipient, and generation is a logical notification identified?
2. What does each state prove, and what remains unknown?
3. Which content is snapshotted, and which must never be stored or displayed?
4. Who may view metadata, content, receipts, and transport evidence?
5. How do retry, resend, reminder, and reissue differ?
6. At what points are contacts, preferences, and permissions re-checked?
7. Under which contracts are callbacks verified, correlated, and deduplicated?
8. How are unknown submission outcomes handled without falsely claiming exactly-once?
9. Which interactions serve UI state, and which commands hold business confirmation authority?
10. After revocation, data correction, or retention expiry, how is history displayed and verified?

For REQ-42, history must show the exact version notified, to whom, via which delivery and attempt, along with actually observed outcomes. The approval decision still comes from the authorized and state-controlled approval service.
