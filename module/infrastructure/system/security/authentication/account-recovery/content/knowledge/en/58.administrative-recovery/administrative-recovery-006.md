# Administrator notification in account recovery

## 1. Purpose of administrator notifications

In account recovery workflows, a small change can alter who controls access: issuing password reset tokens, removing MFA, revoking passkeys, changing recovery channels, or allowing new device enrollment. These actions need to be visible to those responsible for protecting accounts and operating the service.

**Administrator notification** is the mechanism for delivering recovery events to the right administrators, in the right scope, and with sufficient context so they can act. Notifications may serve approval requests, abuse detection, execution tracking, or alerting on failing workflows.

Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, notifications support safe recovery when users lose passwords, MFA, passkeys, or authentication devices. They connect risk assessment, identity verification, single-use tokens, abuse prevention, and session controls into an observable and responsive workflow.

Notifications do not by themselves verify identity, grant recovery authority, or replace approvals. An email accepted by a provider also does not prove that the on-duty operator read or handled the event.

Three questions must be answered for each notification type:

1. Who needs to know about this event, and why are they authorized to know?
2. What action does the recipient need to perform in the official system?
3. If the notification does not arrive or is not handled, how will the workflow proceed?

## 2. Distinguishing recipients and purposes

All recovery notifications should not be lumped into one email sent to all administrators. Each group has different responsibilities and different data access rights.

| Recipient group | Purpose | Example |
| --- | --- | --- |
| Recovery operations team | Track cases and handle pending tasks | Additional evidence needed, request nearing expiration |
| Assigned approvers | Make decisions within granted scope | MFA removal proposal awaiting independent approval |
| Security team | Detect and investigate signs of abuse | Repeated privileged account recoveries from unusual sources |
| Tenant administrators | Monitor changes within their tenant | Tenant administrator account was just recovered |
| System operations team | Resolve technical failures | Notification queue backlog or delivery channel outage |

Notifications to the **account owner** are a separate flow. Users may need to know someone requested recovery of their account or an authentication factor was just changed. Content for the account owner should not implicitly match investigative content meant for the security team.

If the target account belongs to an administrator, do not notify only that person and consider independent oversight achieved. Under policy, route to the security team or an independently accountable party. This is a scenario where a privileged account may be compromised, so the owner's sessions and communication channels also require risk evaluation.

## 3. Which events should emit notifications?

Events should describe what happened or what needs handling, rather than a vague status like `RECOVERY_UPDATE` for every situation.

| Event | Operational meaning | Action that may be needed |
| --- | --- | --- |
| Recovery request intaken | A new intake-valid case exists | Triage if subject to manual handling |
| Risk exceeds policy threshold | Automated flow cannot proceed normally | Investigate or route to higher-control workflow |
| Proposal awaiting approval | A decision is needed for a specific snapshot | Review evidence and approve or reject |
| Proposal changed or approval invalidated | Previous decision is no longer eligible | Review the current proposal |
| Recovery capability issued | A sensitive capability was just granted | Monitor for accounts or scenarios needing oversight |
| Recovery applied | Authentication state actually changed | Check post-processing per policy |
| Session revocation failed or incomplete | Part of old access may still be active | Handle incident and limit impact |
| Signs of privilege bypass or skipped approval | Administrative path showed notable denied behavior | Security investigation |
| Mandatory notification delivery failing persistently | Observability or coordination layer is impaired | Switch to backup channel or handle incident |

Not every routine password reset request needs to page an on-call operator. Emitting too many alerts degrades the ability to recognize critical events. Policy must classify severity and purpose: informational for lookup, actionable task, or alert requiring immediate response.

Classification factors may include account privilege level, number of lost factors, signs of account takeover, contact channel change requests, recent attempt counts, urgency level, and identity verification outcomes. Do not let the client send `severity=LOW` and decide the alert level of its own request.

For sensitive events, notifications must clearly state the **actual state**. “Approved” does not mean “executed”; “session revocation request sent” does not mean “all sessions are invalidated.” Separating states keeps operators from closing incidents prematurely.

## 4. Resolving recipients from authoritative sources

A dangerous mistake is taking the administrator address from the recovery form:

```text
Requester enters adminEmail
        ↓
System sends details or handling links to that adminEmail
```

The requester can enter an address they control, turning notifications into a data exfiltration tool or an impersonation vector for an authorized person.

Recipients must be resolved from authoritative authorization and configuration sources, such as a tenant administrator directory, managed on-call roster, or approved security group. Consider at least:

- Target tenant and account of the case.
- Current role and permission scope of the recipient.
- Event type and handling responsibility.
- Active status of the identity and receiving channel.
- Independence conditions, such as excluding the requester from the approver group per policy.

A company-domain address is not enough to prove authorization to receive. Someone with an administrative role in tenant A must also not receive recovery data for tenant B. For distribution lists or chat channels, manage membership, history access rights, and channel forwarding capabilities.

If changing recipients or delivery channels is sensitive, that operation itself requires control and traceability. Do not allow one person to redirect all alert destinations to their own address and perform recovery without an appropriate independent oversight layer.

### Recipients changing while a notification is pending

An administrator may have permissions revoked after an event is created but before an email is resent. Therefore, before each transmission of sensitive data, re-check that the recipient remains eligible under policy. Do not resend indefinitely to an address removed from scope.

If using minimal notifications that only direct recipients to the console, the server must still check current permissions each time the case is opened. An old email does not preserve read access after a role has been revoked.

Changing recipients should not erase history. Record the target group or routing decision at event creation, subsequent resolutions, actual recipients, and reasons for changes. If no valid recipient is found for a mandatory notification, log the error clearly and route via the configured fallback path.

## 5. Sufficient content to respond, carrying no secrets

A good notification helps recipients recognize the event type, scope, severity, and handling steps. It should not become a copy of the identity verification dossier.

Minimal content example:

```text
Subject: [Recovery][Review Required] Case AR-2481

An MFA recovery proposal is pending in a tenant you manage.
Severity: requires independent approval per policy.
Proposed scope: re-enroll lost authentication factor.
Case ID: AR-2481
Event time: 09:10, 24/11/2026, Asia/Saigon.

Open the official security console to inspect evidence and decide.
This notification does not contain recovery tokens and does not perform approval.
```

The timestamp above only illustrates clear timezone display. In implementations, store timestamps in a consistent standard and convert to the appropriate timezone on presentation. Distinguish event occurrence time from notification send time, especially when queues are delayed.

Content may include a non-privileged case ID, action type, severity, status, and path to the console. If account identification is needed, display only minimal data suitable for the channel and recipient permissions. A phone lock screen or email subject line may be visible to bystanders.

Do not include the following data in standard operational notifications:

- Current passwords or new passwords.
- OTPs, backup codes, MFA secret keys, or full recovery tokens.
- Links carrying login authority or authority to change authentication factors without re-authenticating.
- Document scans, raw identity data, or full verification records.
- Cookies, refresh tokens, authentication headers, or administrative session contents.

Evidence details and investigative signals should be viewed inside a system with authorization and access logging. An administrator having permission to handle a task does not automatically permit exporting all evidence over email.

### Protecting templates and links

Data such as display names, request reasons, and notes may be supplied by untrusted parties. When rendering into HTML, escape contextually. For plain-text emails, still prevent unauthorized header line breaks, injected fake links, and content misleading recipients.

Build links from a configured and verified console origin. Do not construct origins from `Host`, `X-Forwarded-Host` headers, or an unvalidated `returnUrl` parameter. Proxy infrastructure may supply valid headers in a configured architecture, but one should not assume every received value is trustworthy.

Case links are merely locators. Anyone opening them must still sign in, hold permissions on the tenant, and satisfy step-up authentication requirements if performing sensitive actions. Guessing a case ID must not grant read or recovery permissions.

## 6. Notifying, acknowledging receipt, and approving are three different things

A system can record three separate types of actions:

| Action | What does it prove? | What does it not prove? |
| --- | --- | --- |
| Provider accepted delivery | The message was accepted by the delivery service | The intended handler read it |
| Administrator acknowledged receipt | An authenticated person accepted handling responsibility per contract | The proposal was approved |
| Administrator approved | An authorized person agreed with a specific snapshot | The task executed successfully |

Tracking email opens or link clicks is not reliable proof that an administrator read it. Security scanners can automatically open links; someone can also open an email without inspecting the evidence.

If acknowledgement is required, perform it in the console or via an authenticated integration, verifying permissions and recording the identity of the person taking ownership. Do not treat a loaded tracking pixel as a task completion event.

If approval is required, the decision must bind to an immutable request snapshot, with permission checks and independence conditions. Do not accept replying “OK” to an email or clicking a public link in place of the entire approval gate. State-changing actions should not occur simply because a scanner visits a link via HTTP GET.

Stale notifications must also be handled properly: when a proposal has been cancelled, expired, or superseded by a new version, opening the link must show the current status. Do not let buttons in old emails execute decisions against a new proposal.

## 7. Durable delivery via events and outbox

Do not send emails directly and then update recovery state, or update state and send emails without leaving a trace. The first approach can send notifications about a change that was never committed. The second can drop notifications if the process crashes right after recovery data was written.

If state and outbox reside in the same transactional database, they can be written in a single transaction:

```text
Business transaction:
  check conditions and transition request state
  write business event with stable event_id
  write an outbox row for that event
  commit

Notification sender:
  receive committed event
  resolve still-eligible recipients and channels
  build minimal notice from managed template
  deliver via corresponding adapter
  store each attempt, response, and delivery status
```

If a distributed system uses an event log or another event-delivery mechanism, ensure equivalent guarantees per architectural contract. Merely calling a message broker inside transaction-annotated code does not automatically create an atomic transaction between the broker and the database.

An illustrative event structure:

```yaml
eventId: 972f25d1-8e34-49d5-a116-7b9a08d8a082
eventType: RECOVERY_APPROVAL_REQUIRED
schemaVersion: 1
tenantId: 3372ca68-c75c-4aba-b675-b2e1e268e3e0
requestId: d1aca98c-0620-43c2-bde6-c634858505d7
proposalVersion: 2
occurredAt: '2026-11-24T02:10:00Z'
severity: ACTION_REQUIRED
routingPolicyId: ADMINISTRATIVE_RECOVERY_REVIEW
```

Events contain no tokens, passwords, or verification documents. Senders load permitted data from the business service; do not trust the entire payload submitted by the recovery requester. Event-publishing permissions and queue access must also be restricted so attackers cannot inject fake alerts.

### Retries and deduplication

Network errors, rate limits, or timeouts may require resending. The sender needs to cap retry attempts, use suitable backoff with jitter, and distinguish transient errors from non-retryable failures.

A deduplication key may consist of:

```text
event_id + recipient_identity + channel + notification_purpose
```

Store the template version used and keep retries of the same notification consistent. If content must change because the business event changed, emit an updated notification explicitly linked to the prior event rather than silently altering the content of a previously sent decision.

Database deduplication keys prevent multiple workers from creating the same send task. However, if a provider accepted the message and the response dropped, a retry can still produce a second email unless the receiving side supports corresponding idempotency. Design must tolerate at-least-once delivery and ensure duplicates cause no extra security side effects.

Do not let resending a notification generate new recovery tokens, change case deadlines, add approval votes, or re-execute actions. Notification lifecycle and recovery authority lifecycle must remain clearly separated.

### Ordering and late-arriving events

An “awaiting approval” notice might arrive after a “cancelled” notice if channels have different latencies. Attach request ID, proposal version, and event timestamp to data for reconciliation. The console always displays current state and history rather than inferring state solely from the latest-arriving email.

Before sending a long-delayed task, check whether it is still useful. If the request has closed, mark the notification task as no longer applicable and log the reason per policy. Do not silently drop security alerts merely because the case closed; signs of abuse may still require investigation.

## 8. Handling notifications when they are a workflow condition

Not all notifications have the same impact on permission to continue recovery. Policy should explicitly define required delivery assurances.

| Requirement type | Example condition | When unmet |
| --- | --- | --- |
| Post-processing info | Event and send task durably stored | Retry, monitor backlog, and escalate when thresholds are exceeded |
| Task needing handler | Authorized on-duty person acknowledges receipt | Escalate to another person or on-call group per workflow |
| Action needing approval | Valid decision exists for current snapshot | Keep pending, expire, or deny per policy |
| Action requiring prior notice | Meets policy-accepted delivery criteria before taking effect | Do not apply action yet; use pre-approved backup channel if available |

“Delivered successfully” must have a concrete definition: task created, provider accepted, mailbox delivery report, or authorized person acknowledged receipt. These levels are not equivalent and all have limits. An email delivery report does not prove a human read it; acknowledgement also does not replace an approval decision.

If notification is required before an action, the workflow must have a dedicated waiting state. Once the notification condition is met, the server still re-checks request validity, evidence, approval, and risk before consuming execution authority. An old callback must not revive an expired proposal.

An already-effective change cannot be reliably undone simply by discovering a failed email afterward. For instance, the user already completed changing an authentication factor; a post-processing email error should not automatically restore a factor reported lost. Record the actual state and handle the incident per policy rather than performing an arbitrary security rollback.

If all mandatory channels fail, use a pre-configured and pre-verified fallback route. Do not send case details to a new phone number or email supplied by the caller to bypass channel failures. If no valid route exists, move the workflow into a pending state or incident handling matching the action's conditions.

### Callbacks from providers

Webhooks reporting delivery, bounce, or failure must be authenticated per the provider's mechanism. Verify signatures over the exact raw payload, enforce time bounds, and protect against replay per the contract in use; correlate callbacks to known send attempts.

Callbacks must not alter target accounts, recipients, or approval states. A `DELIVERED` event only updates delivery data within its scope. It is not a command to “authorize account recovery.”

## 9. Java example: composing a notice carrying no recovery authority

The example below illustrates a plain-text notification. Dynamic fields consist of typed identifiers, timestamps, and server-determined event types. Free-form reasons, display names, and tokens are omitted from the content.

```java
import java.net.URI;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum RecoveryEventType {
    APPROVAL_REQUIRED,
    RECOVERY_APPLIED,
    SESSION_REVOCATION_INCOMPLETE
}

record RecoveryNoticeEvent(
        UUID eventId,
        UUID tenantId,
        UUID requestId,
        Instant occurredAt,
        RecoveryEventType type) {
}

record PlainTextNotice(String subject, String body) {
}

final class RecoveryNoticeComposer {
    // Illustrative address; deployments use a managed and verified origin.
    private static final URI CONSOLE_ORIGIN =
            URI.create("https://security.example.org");

    static PlainTextNotice compose(RecoveryNoticeEvent event) {
        Objects.requireNonNull(event);
        Objects.requireNonNull(event.eventId());
        Objects.requireNonNull(event.tenantId());
        Objects.requireNonNull(event.requestId());
        Objects.requireNonNull(event.occurredAt());
        Objects.requireNonNull(event.type());

        String title = switch (event.type()) {
            case APPROVAL_REQUIRED -> "Proposal awaiting approval";
            case RECOVERY_APPLIED -> "Recovery has been applied";
            case SESSION_REVOCATION_INCOMPLETE ->
                    "Session revocation incomplete";
        };

        URI requestPage = CONSOLE_ORIGIN.resolve(
                "/admin/recovery/requests/" + event.requestId());

        String body = """
                Event: %s
                Event ID: %s
                Case ID: %s
                Event time (UTC): %s

                Open official console: %s
                Sign in to view current scope and status.
                This notice contains no recovery tokens.
                """.formatted(
                title,
                event.eventId(),
                event.requestId(),
                event.occurredAt(),
                requestPage);

        return new PlainTextNotice("[Recovery] " + title, body);
    }
}
```

The example uses modern Java syntax to illustrate content composition without sending emails or making authorization decisions. Not passing recipient addresses into the composer avoids mixing content generation with deciding who is permitted to receive data.

In an actual flow, another component must resolve recipients from `tenantId`, check current permissions, apply channel policy, save deduplicated tasks, and invoke the delivery adapter. The console API must verify that the request belongs to the exact tenant and the signed-in user is allowed to read it. Do not trust tenants declared in URLs or by clients without cross-checking server-side records.

If switching to HTML, proper template escaping is required; the `UUID` type in the example does not mean arbitrary strings are safe to interpolate directly into HTML. If free-form fields are added later, re-evaluate how those fields are included and limit transmitted data.

## 10. Preventing notification abuse and alert fatigue

Attackers may submit massive numbers of recovery requests to harass users, cause on-duty staff to ignore alerts, or hide a dangerous request inside many routine notices. Notification pipelines therefore also need abuse prevention.

Measures that can be combined include:

- Rate-limiting request intake across suitable dimensions: account, tenant, source, and risk characteristics.
- Preventing duplicate task creation for the same business event.
- Aggregating repeated events with the same meaning into one case or summary with explicit counts.
- Reserving dedicated resources and handling lanes for high-priority alerts.
- Escalating an anomalous burst of requests into an aggregate abuse alert.
- Tracking counts of aggregated, delayed, or blocked events so operators still see true scale.

Do not use a single shared quota that attackers can exhaust with low-level events and cause privileged-account alerts to drop. Also do not aggregate everything solely by user email if doing so could mix tenants or different action types.

Notifications sent to email or chat can be forwarded outside the system. Minimal content limits exposure but does not replace channel membership and configuration controls. Channels containing sensitive details must be managed as part of the administrative surface.

Recovery intake APIs should not disclose administrator lists, on-call schedules, or notification addresses. Public responses should avoid becoming a tool for account enumeration or discovering administrative structure. Coordination details are visible only to appropriately authorized personnel.

## 11. Logging, monitoring, and escalation

Every notification must be traceable to its business event without exposing secrets. Fields to store may include:

```text
notification_id, event_id, request_id, tenant_id
purpose, template_version, routing_policy_version
recipient_reference, channel, attempt_number
created_at, attempted_at, provider_reference
delivery_state, error_category, next_attempt_at
acknowledged_by, acknowledged_at, escalation_reference
```

Record acknowledgement fields only when a valid corresponding action occurred. Do not auto-populate `acknowledged_by` with the intended recipient just because the provider returned success.

Recipient addresses can also be sensitive data. Depending on operational needs, use directory references or masked values in general logs; restrict permissions to view full values. Do not log adapter access tokens, full provider requests, or identity evidence solely for debugging convenience.

Useful operational metrics include age of the oldest unsent notification, latency by severity, failure rate by channel, count of recipients no longer eligible, unacknowledged tasks, and escalation time. Mere “sent” email counts do not describe whether recovery workflows are being monitored.

When delivery fails after retry limits, retain the task in a controlled dead-letter/error-handling area instead of silently deleting it. Any task re-queued for sending must still verify deadlines, case status, and recipient permissions. Do not replay an old batch blindly while skipping those conditions.

Escalation rules must define the next receiving group, trigger conditions, and how responsibility closes. Once one person acknowledges handling, others must see that status to avoid duplicate work; acknowledgement does not block other authorized personnel from executing necessary incident response procedures.

If delivery-failure alerts are sent over the exact broken channel, monitoring may go silent at the same time. A pre-configured independent monitoring channel can be used alongside a dashboard accessible to on-duty staff. Do not let every backup mechanism depend on a single secret, mailbox, or administrative permission.

## 12. End-to-end scenario: MFA recovery for a tenant administrator

Administrator An reports losing their MFA phone and cannot use backup authentication methods. The request enters the manual recovery flow because the account holds tenant administrator privileges.

The system creates a case and sends a minimal notification to the Recovery Operations group resolved for An's tenant. The security team receives an event with appropriate severity due to the privileged account. No recovery tokens are sent to these groups, and an email reply from An is not treated as sufficient evidence to remove MFA.

After identity verification and risk assessment, an agent creates a versioned proposal. Independent approvers receive task notifications. One clicks the link from email, signs into the console, and views the current evidence and scope. Opening the link logs access only; it does not cast an approval vote.

While waiting for the second person, the case creator edits the proposal to add a recovery channel change. The old snapshot is superseded per policy, and prior approvals can no longer be used. The old email still links to the case, but the console explains that the previous proposal is no longer valid.

When the final proposal becomes eligible, the service applies the action and writes the event alongside the outbox. The security team receives a “recovery applied” notification; the account owner receives a separate notification via a permitted channel. Incomplete revocation of one session group emits a separate event rather than being masked by the prior step's success notice.

Suppose the email provider times out after accepting a message. Retries may cause the on-duty operator to receive two identical copies. Both carry the same event ID and lead to the same case state; they create no extra tokens, approvals, or recovery actions.

If the primary on-duty channel continues failing, the task escalates via the approved backup route and appears on the operations dashboard. A late delivery callback arriving after case closure updates delivery history only. It does not reopen the case or alter the recovery outcome.

## 13. Design principles to preserve

Administrative notifications should serve a specific responsibility, with recipients authorized for the exact tenant and event type. Content should be enough to guide response, while secrets and detailed evidence remain in the authoritative system.

Events must reflect states that actually occurred or tasks genuinely pending. Delivery pipelines must tolerate retries, duplicates, and delays without recreating recovery authority. States such as sent, acknowledged, approved, and executed must be recorded separately.

When notification is a precondition for an action, policy must clearly specify delivery thresholds and fallback handling when unmet. When notification serves post-processing only, delivery failures must still be monitored and escalated without arbitrarily reversing applied security state.

An administrator notification mechanism is valuable when it helps authorized personnel detect and handle anomalous recoveries without opening new paths to obtain tokens, escalate privileges, or leak cases. Observability is complete only when events, notifications, human responses, and execution outcomes are linked into one traceable chain.
