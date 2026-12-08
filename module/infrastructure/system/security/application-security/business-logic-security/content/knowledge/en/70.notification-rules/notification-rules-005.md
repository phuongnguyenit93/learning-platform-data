# Notification suppression — Controlling notification suppression

## 1. Objectives and scope

In the **Notification Rules** chapter, notification suppression is the intentional decision not to send a notification or a specific channel delivery when a permitted rule applies. For example: not sending a newsletter the user opted out of, not resending the same notification due to duplicate queue delivery, or not emailing an address blocked by provider feedback.

This is a business decision with security impact. If callers can set `silent=true`, change the notification category, or exhaust a shared quota, they can conceal payout-beneficiary changes, permission edits, or anomalous transactions.

After this lesson, you will be able to:

- Distinguish suppression, deferral, aggregation, throttling, and deduplication.
- Classify notifications, define what users may turn off, and protect critical events.
- Design suppression decisions with reasons, expirations, object-level authorization, and traceability.
- Combine outbox, state machines, transactions, and idempotency to avoid lost notifications or misdirected sends.
- Test scenarios that abuse configuration, retries, and races to make notifications disappear.

The notification groups, limits, and expirations in this lesson are **illustrative policies of one product**, not universal rules for every service. A "protected" label does not itself authorize sending over a forbidden channel, an invalid address, or outside permitted contact scopes.

## 2. Distinguishing decisions often lumped into "do not send"

| Concept | Meaning | Example | Data to retain |
| --- | --- | --- | --- |
| Suppression | Skip a delivery per a permitted rule | User opted out of optional newsletter | Intent and suppression reason |
| Deduplication | Do not create another delivery for the same intent | Outbox redelivers the same event | Original ID and prior processing outcome |
| Deferral | Postpone until conditions are met | Quiet hours for optional notifications | Next retry time and deadline |
| Aggregation | Combine multiple events into a digest | Daily product-update summary | Links from each source event to the digest |
| Throttling | Regulate rate or volume | SMS limit within a time window | Counters, quota scope, and overflow action |
| Inhibition | Pause secondary notices during an overarching alert | Avoid hundreds of component alerts in one outage | Dependency condition and correlation scope |
| Route blocking | A delivery route cannot be used | Email is suppressed/bounced or unverified | Block reason, alternate route, or action-needed state |

Prometheus Alertmanager is an example of a system separating grouping, inhibition, and time-bounded silences. Those concepts reduce noise but require proper scoping; they do not decide your application's business policies automatically. [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/).

Do not mark all of the above as `SENT`. The system must distinguish "decided not to send", "waiting to send", and "provider accepted the request". These states mean different things when investigating a missing notification.

At the same time, suppressing a delivery does not delete the business event or security log. The fact that a user did not receive an email must not erase evidence that a sensitive action occurred.

## 3. Notification classification and opt-out authority

An illustrative taxonomy:

| Category | Example | Opt-out capability in the illustrative product |
| --- | --- | --- |
| `MARKETING_OPTIONAL` | Newsletters, referral programs | Based on user preferences and contact-consent rules |
| `PRODUCT_OPTIONAL` | Activity summaries, usage tips | Can be muted, aggregated, or subject to quiet hours |
| `TRANSACTIONAL` | Receipts, progress updates | Governed by rules specific to each business flow |
| `SECURITY_PROTECTED` | Beneficiary account changes, security-factor updates | Cannot be turned off via optional-notification settings |
| `OPERATIONAL_PROTECTED` | Critical control alerts for operations teams | Adjusted only by authorized, time-bounded operational policy |

Evaluate each event type individually rather than inferring the entire policy from a category name. An action reminder and a permission-change alert may both be in-app notifications while requiring different protection levels.

Classification is determined server-side from the business event type and a managed registry. Clients must not send `category=MARKETING_OPTIONAL` to turn a security event into something mutable.

Options such as `muteAll` need clear definitions in both contract and UI. For instance, "mute optional notifications" does not affect the internal security inbox. If the product allows reducing certain alerts, specify which alerts, who has permission, for how long, and what compensating monitoring exists.

Even protected notifications must obey channel constraints: right recipient, right tenant, permitted route, appropriate data, and usable address. When delivery is impossible, retain a route-blocked state and trigger a defined handling path rather than silently dropping or sending to an unsafe address.

## 4. Running example and business invariants

Suppose a user changes a payout beneficiary account in a payout management platform. The operation passes object-level authorization, approval, and the business transaction. After the change commits, the system emits `PAYOUT_BENEFICIARY_CHANGED`.

Illustrative policy requires:

- An access-controlled record in the account's security area.
- An external notification plan over a valid route if available.
- If required routes are unavailable, an actionable status and internal escalation path.
- Opting out of newsletters or normal quiet hours must not erase processing of this event.

An attacker who hijacks a session may disable all permitted preferences before changing the beneficiary account, or flood harmless notifications to exhaust quotas. The design must uphold these invariants:

| Code | Invariant | Primary enforcement point |
| --- | --- | --- |
| NS-01 | Event category and protection floor are set by trusted server sources | Domain events and classification registry |
| NS-02 | A user only edits suppression rules within their granted scope | Authorization by tenant, recipient, and notification kind |
| NS-03 | Protected events do not vanish due to arbitrary preferences | Policy engine and independent event store |
| NS-04 | Every suppressed delivery has a reason, rule, and decision source | Decision record |
| NS-05 | Same event does not create extra logical deliveries on retry | Unique keys and atomic handling |
| NS-06 | Independent events or other recipients are not wrongly deduplicated | Deduplication key design |
| NS-07 | Do not send to unauthorized recipients/routes just because the alert is critical | Recipient resolver and route checks at dispatch |
| NS-08 | Deferrals or rate limits never leave critical events waiting forever | Deadlines, dedicated queues, escalation, and monitoring |

Notifications are awareness and response mechanisms. They do not replace approval: "email sent" does not prove user consent to change an account, and "email failed" must not open a path to bypass approval.

## 5. Produce trusted events before applying suppression

### 5.1. Events originate from committed changes

Do not accept an arbitrary body and treat `eventType`, `protected`, or `recipientId` as authoritative. The domain service generates events from verified state:

```json
{
  "eventId": "evt_beneficiary_change_821",
  "tenantId": "tenant_A",
  "eventType": "PAYOUT_BENEFICIARY_CHANGED",
  "aggregateId": "beneficiary_903",
  "aggregateVersion": 34,
  "affectedAccountId": "account_701",
  "actorId": "user_118",
  "occurredAt": "2026-11-22T03:00:00Z",
  "protectionFloor": "SECURITY_PROTECTED"
}
```

This payload is an example of internal data. Queue values are trusted only after validating the producer, schema, and write permissions for that stream. A field named `protectionFloor` provides no guarantee if an untrusted client or producer can set it.

`eventId` is stable for the same committed change. A new change event gets a new ID; never let callers pick IDs to overwrite prior events.

### 5.2. Write outbox within the business transaction

```text
Beneficiary change transaction:
  check permission + state + approval
  update exact object version
  write required events/audits
  write outbox event
Commit
  -> worker plans notifications
```

Do not send the email first and then commit the change assuming atomicity. The email might be sent while the transaction rolls back. Conversely, crashing after commit before creating notifications loses traces without an outbox or equivalent.

If writing the event/outbox is part of the required business invariant, write failures must obey that transaction's contract. External email-provider failures are separate: persist state durably to retry/escalate instead of pulling network calls into long-lived transactions.

## 6. Suppression rules need scope, authority, and expiration

A rule should not be just `enabled=false`. Represent at minimum:

```text
ruleId
tenantId
recipientId or authorized recipient scope
applicable notificationKinds
channel, if channel-scoped
reasonCode
createdBy, createdAt
startsAt, expiresAt if temporary
version
```

Internal reasons may include `USER_OPTIONAL_OPT_OUT`, `OPTIONAL_QUIET_HOURS`, `DUPLICATE_INTENT`, `AGGREGATED_IN_DIGEST`, `OPTIONAL_BUDGET_EXHAUSTED`, and `CHANNEL_BLOCKED`. Never let clients supply a reason code and trust that the rule was validated.

Example preference-update request allowing only a narrow set of fields:

```http
PATCH /me/notification-preferences
Content-Type: application/json
If-Match: "preference-version-12"

{
  "productDigestEnabled": false,
  "newsletterEnabled": false,
  "quietHours": {
    "timeZone": "Asia/Ho_Chi_Minh",
    "startLocalTime": "22:00",
    "endLocalTime": "07:00"
  }
}
```

The server obtains user/tenant from the authenticated context. The DTO lacks `disableSecurityEvents`, `disableAudit`, `tenantId`, or `recipientId` to edit others. Unknown fields must be handled explicitly per contract rather than bound directly onto configuration entities.

For administrators, verify both object-level permissions and notification-type scope. Permission to edit preferences for a user group does not implicitly include permission to disable tenant-wide security alerts.

Temporary rules need an absolute policy-bounded deadline. Do not extend `expiresAt` on each retry or rule match. Quiet hours must handle time zones, midnight wraparound, and offset changes if applicable; never rely on an arbitrary worker's local time.

Unsubscribe-link APIs must bind to the right recipient and permitted notification group. A newsletter-unsubscribe token must not disable all alerts or all users sharing an email domain. If tokens appear in URLs, ensure unpredictability, scoped lifetime, and avoid leaking tokens in routine logs.

## 7. Design structured decisions per event, recipient, and channel

Replace a boolean `shouldSend` with a structured outcome:

```text
disposition: READY | SUPPRESSED | DEFERRED | ROUTE_BLOCKED | HOLD
reasonCode
matchedRuleId
eventClassificationVersion
preferenceVersion
channelPolicyVersion
evaluatedAt
nextAttemptAt, if needed
deadlineAt, if applicable
escalationRequired
```

An illustrative evaluation order:

1. Authenticate the event and determine category/protection level from trusted sources.
2. Resolve authorized recipients within the right tenant and purpose.
3. Determine logical intent and prevent duplicate creation.
4. Verify the channel is permitted and content fits the channel.
5. For protected events, select an eligible route/plan or retain an actionable hold state.
6. For opt-out-eligible types, apply properly scoped preferences and suppression rules.
7. Apply quiet hours, aggregation, and budgets per corresponding policy.
8. Persist the decision; only `READY` deliveries proceed to dispatch.

"Protected" does not mean sending over any channel at any cost. It means the event must have a protected handling path and cannot be erased by lower-precedence preferences. A blocked email may result in `ROUTE_BLOCKED` alongside an in-app record and escalation rather than bypassing email blocks.

If the event type is unknown or policies fail to load, hold in `HOLD`/bounded retry and emit an internal signal. Neither blindly send everything for fear of missing one nor mark `SUPPRESSED` as success and lose the event.

## 8. Data model and deduplication keys

Separate the objects:

| Object | Role |
| --- | --- |
| Domain event | Business event that occurred and authoritative protection level |
| Notification intent | Intent to notify a subject about an event via a channel/purpose |
| Suppression decision | Decision and reason for an intent at a point in time |
| Delivery attempt | A specific submission attempt to a provider |
| Provider feedback | Acceptance, delivery, bounce, or complaint evidence per contract |
| Escalation record | Handling path when critical notification obligations are unmet |

Example unique constraint for intents:

```sql
ALTER TABLE notification_intent
ADD CONSTRAINT uq_notification_intent
UNIQUE (
    tenant_id,
    event_id,
    recipient_id,
    channel,
    notification_purpose,
    reminder_ordinal
);
```

Columns in the key should be `NOT NULL`. `reminder_ordinal = 0` represents the initial delivery; subsequent reminders are created only by authoritative reminder policies, never by callers incrementing ordinals to bypass deduplication.

Do not include `attemptNumber`, `preferenceVersion`, or template version in the intent key unless they create a new business intent. Retries or template edits during rendering could accidentally spawn extra notifications if those values sit in the deduplication key.

Conversely, a key containing only `recipientId + date` lets an earlier harmless notice suppress a later critical alert. A key containing only `eventType` can let one user or tenant block another's notifications.

A `DUPLICATE_INTENT` must reference the original existing intent with the same business payload. It does not prove the provider delivered successfully. If the original intent is pending or failed, continue recovering it per the state machine rather than creating a new one or concluding it was sent.

## 9. State machine and transaction boundaries

An illustrative state machine for an intent:

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> SUPPRESSED: Permitted rule with reason
    PLANNED --> DEFERRED: Policy-bounded deferral
    PLANNED --> ROUTE_BLOCKED: Route unusable
    PLANNED --> READY: Eligible
    PLANNED --> HOLD: Insufficient data to decide
    DEFERRED --> PLANNED: Re-evaluation time reached
    ROUTE_BLOCKED --> PLANNED: Verified route change
    HOLD --> PLANNED: Policy or data restored
    READY --> DISPATCH_AUTHORIZED: Worker claims send authority
    DISPATCH_AUTHORIZED --> SUBMITTED: Provider accepted per contract
    DISPATCH_AUTHORIZED --> DELIVERY_UNKNOWN: Lost outcome
    SUBMITTED --> DELIVERED: Valid feedback received
    SUBMITTED --> FAILED: Failure outcome received
```

`SUPPRESSED` is the terminal outcome for that optional delivery per policy, not the state of the underlying security event. If the user re-enables newsletters, catching up on past opted-out issues needs explicit rules; do not broadcast the entire opted-out backlog by default.

In the planning transaction, inbox ingestion, intent upsert, and decision persistence must be coordinated atomically. Never "check no intent exists, then insert" without uniqueness or synchronization, because multiple workers can pass the check together.

In the dispatch transaction, lock/claim the intent and record the attempt with a stable identifier. Do not hold database locks across provider network calls. Other workers must recognize in-progress intents and recover via proper leases/fencing without launching parallel sends on lease expiry before resolving unknown outcomes.

Notifications carrying action tokens must check action expiration when deferred. Do not send expired links as if usable. Informational notices about an event and action confirmation requests may need separate intents/purposes so token expiry does not erase the alert trail itself.

## 10. Java example: policy engine preventing preferences from lowering protection

The following is Java pseudocode illustrating evaluation order, not a standalone compilable program. `event`, `recipient`, and `route` have already been produced by authentication and scope-checking components.

```java
enum Disposition {
    READY, SUPPRESSED, DEFERRED, ROUTE_BLOCKED, HOLD
}

record SuppressionDecision(
    Disposition disposition,
    String reason,
    Instant nextAttemptAt,
    boolean escalationRequired
) {}

SuppressionDecision evaluate(
        TrustedEvent event,
        AuthorizedRecipient recipient,
        RouteEligibility route,
        NotificationPolicy policy,
        OptionalPreferences preferences,
        DispatchCapacity capacity,
        Instant now) {

    Classification classification = policy.classifyWithProtectionFloor(event);
    if (!classification.isKnown()) {
        return new SuppressionDecision(
            Disposition.HOLD, "UNKNOWN_EVENT_POLICY", null, true);
    }

    if (!recipient.isAllowedFor(event)) {
        return new SuppressionDecision(
            Disposition.HOLD, "RECIPIENT_SCOPE_INVALID", null, true);
    }

    boolean protectedEvent = classification.isProtected();
    if (!route.isEligible()) {
        return new SuppressionDecision(
            Disposition.ROUTE_BLOCKED, route.reason(), null, protectedEvent);
    }

    if (protectedEvent) {
        if (!capacity.protectedLaneAvailable()) {
            return new SuppressionDecision(
                Disposition.DEFERRED, "PROTECTED_CAPACITY_WAIT",
                policy.nextProtectedAttempt(now), true);
        }
        return new SuppressionDecision(
            Disposition.READY, "PROTECTED_EVENT_ROUTE_READY", null, false);
    }

    if (preferences.optedOutOf(classification.optionalKind())) {
        return new SuppressionDecision(
            Disposition.SUPPRESSED, "USER_OPTIONAL_OPT_OUT", null, false);
    }

    if (preferences.inQuietHours(now)) {
        return new SuppressionDecision(
            Disposition.DEFERRED, "OPTIONAL_QUIET_HOURS",
            policy.boundedResumeAt(preferences, now), false);
    }

    if (!capacity.optionalLaneAvailable()) {
        return new SuppressionDecision(
            Disposition.DEFERRED, "OPTIONAL_RATE_WAIT",
            policy.nextOptionalAttempt(now), false);
    }

    return new SuppressionDecision(
        Disposition.READY, "OPTIONAL_ROUTE_READY", null, false);
}
```

Requirements for this example:

- `classifyWithProtectionFloor` prevents preferences or low-privilege configs from downgrading protected events to optional.
- Every non-protected type in the example must have an explicit optional policy. If the product has more tiers, add separate branches; do not force unclassified transactional events into optional.
- `route.isEligible()` includes channel authority and destination state; it is evaluated before the `READY` branch of critical events.
- Capacity read in policy is only a signal; reserving quotas/claims at dispatch time must be atomic so multiple workers do not exceed limits together.
- `boundedResumeAt` and `nextProtectedAttempt` must coordinate deadlines, retry limits, and escalations without creating infinite deferral chains.
- Callers must persist the decision and act on `escalationRequired`; returning `true` in that field without an execution workflow provides no guarantee.
- Deduplication uses durable intents, not an in-memory map on a single instance.

A common ordering bug:

```java
// Buggy example: global preference overrides protected events.
if (preferences.muteAll()) {
    return SUPPRESSED;
}
if (event.isSecurityEvent()) {
    return READY;
}
```

Fixing the order alone is not enough if `isSecurityEvent()` still comes from a client-supplied field. Fix both the classification source and rule-editing permission scopes.

## 11. Preventing quota exhaustion and alert masking with harmless notices

A shared quota like "at most five notifications per account per hour" can be abused: trigger five harmless events first, then perform a sensitive change so the sixth alert gets dropped.

Separate at least meaningful dimensions:

- Tenant and recipient, so one party cannot exhaust a victim's quota.
- Category/protection floor, so newsletters cannot starve security-event processing capacity.
- Channel and provider, because SMS capacity differs from email or in-app notices.
- Incident/case when coalescing signals for one incident, rather than keying solely by recipient.

Protected events still need traffic shaping to avoid spam and system overload. Use dedicated queues, reserved capacity, controlled aggregation, and escalation on overload. You do not need to send thousands of identical SMS messages to prove every event was retained.

When coalescing alerts, summaries should link source events, time window, counts, and highest severity. A new change in object, severity, or risk type may require a fresh notification per policy rather than staying hidden inside an old aggregation window.

Do not use a `userId`-only grouping key across all event types. A login alert must not automatically mask a payout-beneficiary change alert. If using inhibition, the overarching condition must genuinely represent the same incident, same scope, and be time-bounded.

Critical events need durable handling paths, yet data still requires size limits and retention policies. Reducing notification noise does not mean retaining raw payloads indefinitely.

## 12. Recipient permissions, config changes, and dispatch races

### 12.1. The actor differs from the affected party

Do not default to notifying only `actorId`. The actor performing the change may be the one who needs scrutiny. The recipient resolver must identify affected parties, account owners, or oversight roles from authorized internal relationships.

Never accept `notifyEmail` from a sensitive-change request to decide the alert destination. A newly added unverified address must not replace established contact routes under policy.

For registered email changes, OWASP describes flows sending notices to the current address and confirmation to the new address, with appropriate identity checks. The takeaway is that contact-destination changes and change notifications must be designed together. [OWASP Authentication — Changing a User's Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

Do not mechanically send to historical addresses that were revoked or are no longer permitted. If storing pre-change routes for security flows, define explicit purpose, access controls, retention limits, and usage conditions. When no safe route exists, enter fallback handling rather than leaking data by forcing delivery.

### 12.2. Snapshots vs. current data

Persist event type, object, and critical business facts via a trusted snapshot so subsequent preference changes do not rewrite history. Simultaneously, check current destination state and channel permissions before dispatch to avoid sending to a newly revoked route.

For optional notifications, define when preference changes take effect. If opt-out commits before dispatch authorization, workers must observe the new version under the chosen synchronization mechanism. Never use unbounded preference caches and cite earlier queuing as a reason to keep sending.

A lock/version or fencing mechanism can order preference updates against dispatch authorization locally. It cannot recall an email already accepted by the provider. Product contracts must distinguish locally pending requests from externally transmitted ones; never promise that preference updates reverse in-flight tasks.

After crashes, timeouts, or lease expirations, do not re-evaluate by creating new intents. Recover the existing intent/attempt, query provider status if available, and keep a stable send identity per contract.

If the provider lacks idempotency or reliable status queries, strict exactly-once delivery cannot be guaranteed when responses are lost. Define a policy for `DELIVERY_UNKNOWN`, weighing missed-alert risk against duplicate risk and recording the recovery decision.

## 13. Provider suppression and external feedback

A provider may maintain blocklists by address, account, or tenant. For example, Amazon SES has an account-level suppression list tied to bounces and complaints; exact behavior depends on applied configuration. [Amazon SES — Account-level suppression list](https://docs.aws.amazon.com/ses/latest/dg/sending-email-suppression-list.html).

The application must distinguish:

- Recipient preferences inside the product.
- Routes blocked by verified internal state.
- Provider accepting the request but skipping delivery per its own policy.
- Provider attempting delivery and receiving a bounce/complaint.

Do not record `DELIVERED` merely because an API call succeeded. Provider acceptance also does not prove the user read the notification or agreed to the business action.

Provider feedback must be authenticated and bound to the right provider account, tenant, delivery attempt, and destination version if needed. A forged bounce callback must not disable all routes of an account. Never apply an address's status across all tenants unless the provider/application model shares that scope.

For critical events, email-block feedback can trigger `ROUTE_BLOCKED` and an approved alternate plan. Never swap providers or addresses arbitrarily to bypass blocks or contact conditions. Unblocking requires dedicated verification and authorization workflows.

Store provider suppression reasons in controlled metadata. Never turn `BOUNCE` into `USER_OPT_OUT` or vice versa, because the two have different effects on route recovery and send authority.

## 14. Audit trail and monitoring of suppressed deliveries

A suppression decision must retain enough data to answer: **which event, for whom, over which channel, was suppressed by which rule, created by whom, and when?**

Useful fields:

```text
tenantId, eventId, intentId
recipientId, channel, notificationPurpose
disposition, reasonCode, matchedRuleId
classificationVersion, preferenceVersion, policyVersion
evaluatedAt, nextAttemptAt, deadlineAt
deliveryAttemptId or originalIntentId if applicable
escalationId and handling state if needed
```

Do not grant preference-editing roles permission to delete decisions/audits of those very edits. Log rule changes: actor, scope, relevant before/after values, expiration, and reason. Broad operational rules may require approval and rollback capability based on risk.

OWASP Logging emphasizes risk-driven logging, recording suspicious business-logic activity, and protecting log data. Reducing notification noise must go hand in hand with investigability; never omit evidence because the caller appears familiar. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Monitor signals:

- `SUPPRESSED` rates by category, reason, and policy version.
- Protected events lacking intents, internal security records, or required handling paths.
- `DEFERRED/HOLD/ROUTE_BLOCKED` past deadlines without appropriate escalation.
- Spikes in preference changes preceding sensitive actions.
- A tenant/actor creating many broad or far-future-expiring rules.
- Optional quotas spiking right before protected events are delayed.
- Provider accepting high volume while lacking feedback or showing unusual suppression spikes.

Monitoring denominators must be explicit: one event can have multiple recipients and multiple channels. Never compare raw event count directly to email count and conclude alerts were lost or sufficient. Measure coverage against each event type's fan-out policy.

Logs need not contain OTPs, link tokens, full account numbers, or full notification bodies. Use internal IDs, masking, and appropriate access controls; avoid putting PII into high-cardinality metric labels.

## 15. Logic abuse test matrix

The scenarios below are test specifications for the illustrative design, not reports of an already-tested implementation.

| Scenario | Condition or request | Result to prove |
| --- | --- | --- |
| Downgrade event category | Client sends `category=MARKETING_OPTIONAL` for a sensitive change | Field does not dictate classification; server preserves protection level |
| Opt out of optional notices | Turn off newsletter then trigger newsletter | Not sent within scope, with reason and decision |
| Use mute to hide change | Mute optional then change beneficiary account | Protected event still gets processed per policy |
| Edit another user's rules | User A sends B's recipient/tenant | Rejected, out-of-scope rules unchanged |
| Out-of-scope opt-out token | Use newsletter-unsubscribe link to disable security alerts | Token scope cannot be expanded |
| Mass assignment | Include `disableAudit`, `disableSecurityEvents`, or `protected=false` | Higher-privilege internal fields are not updated |
| Quiet hours hide event | Protected event occurs at night | Optional quiet hours not misapplied against policy |
| Infinite snooze | Far-future expiry or continuous retries | Absolute bound enforced, never auto-extended |
| Quota exhaustion | Generate many optional events before protected event | Alerts not lost due to shared quota |
| Overly broad dedup | Two different events for the same user | Not treated as same intent merely for being close in time |
| Cross-tenant dedup | Identical event IDs across two tenants | No blocking or leaking notifications across tenants |
| Queue redelivery | Two workers receive same event concurrently | One logical intent, recovering the same processing state |
| Dedup on failed intent | Original intent unsent or failed | Not treated as sent merely because record exists |
| Preference changes while waiting | Opt-out commits before optional dispatch point | Worker applies effective version per contract |
| Destination revoked | Address blocked before dispatch | Not sent against route rules; protected events use fallback handling |
| Forged provider feedback | Bounce callback with invalid signature or wrong attempt | Does not disable victim's route |
| Lost provider response | Provider may have accepted request | Uses unknown state, does not spawn new intent |
| Provider suppression | API accepts request but route blocked by provider | Does not mark delivery successful |
| Action token expires during deferral | Intent delayed past link expiry | Link not sent as valid; event handling preserved per policy |
| Overly broad inhibition | An unrelated incident is open | Does not mask out-of-scope protected events |
| Policy service failure | Unable to read rules/classifications | Controlled HOLD/retry/escalation; neither drop event nor send blindly |
| Pre-commit failure | Error after data mutation but before outbox write | No business change remains missing transactionally required events |

For concurrency tests, use independent connections/transactions and synchronize timing across preference updates, intent claims, or event ingestion. Read back committed events, intents, decisions, attempts, and escalations; merely asserting mock method call counts does not prove invariants.

A core test case:

```text
Given the user has disabled all optional notifications
And a valid security route and protected dispatch capacity are available
When the beneficiary-account change is approved and committed
Then the event is classified SECURITY_PROTECTED by the server
And no USER_OPTIONAL_OPT_OUT decision exists for that security delivery
And the security area contains a record for the right account
And the valid delivery is planned once under the deduplication key
```

A companion test must make the route unavailable: the system must not send to the blocked address, while still ensuring the critical event does not lose its handling path or miss overdue alerting.

## 16. Vulnerability-prone choices and change management

| Choice | Consequence | Required design |
| --- | --- | --- |
| Single `muteAll` flag for all events | Can erase traces of sensitive changes | Clear scope, server-set protection, separate handling paths |
| `suppress=true` in business commands | Caller controls whether victim gets alerted | Domain events independent of arbitrary actor choices |
| Dedupe by recipient and date | Earlier event masks later critical event | Key by business intent and tenant |
| Treating existing record as sent | Failed intents never recover | Explicit state machine and attempts/results |
| All non-sends marked `SENT` | Monitoring shows full coverage while users receive nothing | Distinguish disposition, submitted, and delivered |
| Drop event on provider email block | Loss of response path when route fails | Route blocked, internal record, and policy escalation |
| Send at all costs because it is security | Data leak or violating channel rules | Check route/recipient before dispatch |
| Retries create new keys/intents | Duplicate sends or budget bypass | Stable identity and unknown-outcome handling |
| Temporary rules without deadlines | Silences become permanent blind spots | Absolute deadlines, owners, and expiration monitoring |

Changes to notification-type registries, precedence, quotas, or inhibition matchers should undergo impact review. A new rule can be evaluated in observation mode to see which intents it would affect, without suppressing deliveries before policy approval.

For broad configurations, prepare rollback capabilities and early-detection criteria: protected coverage drops, suppression spikes, or overdue backlogs. Distinguish rolling back a rule from replaying old notifications; replays must check recipient authority, freshness, and duplicate risk.

During suppression incidents, preserve events/decisions to scope impact, recover still-eligible intents, and handle expired actions separately. Never rewrite history to "sent" just to make dashboards look normal.

## 17. Design exercise

Design notification suppression for a product with newsletters, order updates, and beneficiary-account change alerts. Write:

1. A classification table, opt-out permissions, and channel conditions for each category.
2. Eight testable invariants, including object-level authorization and preventing loss of protected events.
3. A decision table for optional opt-out, quiet hours, duplicates, quotas, blocked routes, and unknown policies.
4. Deduplication keys and state machines for events, intents, attempts, and escalations.
5. A concurrency timeline between opt-out and dispatch, stating the effective cutoff point.
6. Three cases using a valid rule to attempt masking an out-of-scope event.
7. A detection, blast-radius containment, and recovery plan when a suppression rule is misconfigured.

Then answer: if zero emails were delivered, can you point to the exact internal record, pending route, blocked route, or escalation each critical event entered? If the answer is only "the worker ran", your decision model and evidence are still incomplete.

A safe suppression mechanism must explain every skipped send, uphold recipient permissions, and preserve handling paths for critical business events.
