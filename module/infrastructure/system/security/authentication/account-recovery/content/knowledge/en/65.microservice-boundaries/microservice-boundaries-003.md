# Notification service responsibility

## 1. Where does the notification service's responsibility end?

In an account recovery system, the **Notification Service** is responsible for translating an established business decision into an appropriate message and delivering it to the right destination over a permitted channel. This service may manage templates, localization, provider integrations, delivery queues, retries, and delivery status.

Decisions to allow a password reset, remove MFA, enroll a new passkey, or restore access remain with the authoritative business domains. **Successfully sending a notification does not mean identity has been verified; a delivered notification does not mean the account is permitted to recover.**

Consider a scenario where a user loses a phone containing MFA:

1. The recovery service receives the request, evaluates risk, and verifies evidence per policy.
2. The request is placed into a waiting period or moved to the next verification step.
3. An event or notification command is created from the recorded state.
4. The Notification Service renders the message using an allowed template and sends it to the appropriate channel.
5. The delivery outcome is recorded for tracking, support, and providing signals back to the business domain when needed.

If at step 4 the email provider fails, the Notification Service may retry delivery. It must not, on that basis, skip a verification step, reset a waiting period, issue a new token, or create a fully logged-in session.

Proper boundaries keep notifications reliable while limiting the blast radius if a provider or delivery component is compromised. These boundaries rest on **decision authority and data mutation privileges**, not merely on separating Java classes or deploying into distinct processes.

## 2. Responsibility division matrix

The service names below illustrate logical roles. A small application may implement them within the same system while still maintaining clear privilege boundaries.

| Responsibility | Authoritative component | Role of Notification Service |
|---|---|---|
| Accept, reject, or hold recovery requests | Recovery Service coordinating with Risk/Identity per design | Receive publishable state and send the corresponding message |
| Verify identity evidence | Verification Service or Identity Service | Do not infer identity from email delivery or open events |
| Choose security waiting duration | Recovery policy and Risk Service | Display the decided timestamp; do not recalculate from send time |
| Issue, consume, revoke recovery tokens | Service owning recovery capabilities | Handle only the delegated content or reference for sending |
| Change password, remove MFA, add passkey | Credential management service | Send notifications accurately reflecting recorded changes |
| Revoke sessions or raise access restrictions | Session/Auth Service per business decision | Send alerts; do not revoke sessions based on delivery results |
| Establish trusted email or phone number | Identity/Contact Service per verification policy | Resolve or use provided bindings; never promote a new address to a trusted channel |
| Choose recipients required to receive security alerts | Business security policy | Enforce the policy selecting authorized recipients and channels |
| Render templates, language, channel formatting | Notification Service per content contract | Own rendering logic and template compatibility |
| Provider integration, timeouts, retries, deduplication | Notification Service | Own delivery operations |
| Acceptance and delivery status | Notification Service with provider signals | Record accurately according to each signal's trustworthiness |
| Recovery decision audit trail | Recovery Service and relevant decision services | Provide linkable delivery logs; do not replace decision records |

The notification service may own configuration for "which template goes over which channel," while the decision of "who must receive this alert" belongs to security policy. If policy is centralized in a separate service, the Notification Service receives and enforces the outcome; it does not invent exceptions to force delivery at all costs.

## 3. Separating business state from delivery state

A recovery request may carry states such as `WAITING`, `REVIEW_REQUIRED`, `READY_FOR_NEXT_STEP`, `CANCELED`, or `COMPLETED`. A delivery job has a different lifecycle, such as `ACCEPTED`, `QUEUED`, `PROVIDER_ACCEPTED`, `DELIVERED`, `FAILED`, or `EXPIRED`.

The two state machines should not share a single `status` field and infer one from the other.

| Delivery state | What can be concluded | What cannot be concluded |
|---|---|---|
| `ACCEPTED` | The Notification Service accepted a valid delivery contract | The message left the system or the recipient owns the account |
| `QUEUED` | The job is waiting for processing | The provider received it or will deliver on time |
| `PROVIDER_ACCEPTED` | The provider accepted the request per integration protocol | The destination mailbox or device received it |
| `DELIVERED` | A delivery success signal exists as defined by the channel | The account owner read, understood, or consented to recovery |
| `FAILED` | The delivery job failed at a specific step | The account does not exist or recovery must be denied |
| `EXPIRED` | The job is no longer allowed to send per its deadline | The business token definitely expired or recovery was canceled |

Not every channel provides all states. An email open event can also originate from automatic image preloading, scanners, or privacy protection tools; it is not evidence that the user authenticated.

If business rules require a certain delivery milestone before advancing, the Recovery Service must explicitly store and check that condition. The Notification Service provides signals with specific provenance, identifiers, and semantics. Recovery policy decides what requirement that signal satisfies; delivery workers never directly transition a request to `COMPLETED`.

## 4. Input contracts: bounded requests instead of arbitrary sending privileges

A shared API such as `sendEmail(to, html, actionUrl)` exposed to every component easily becomes an abuse vector. If callers can pick any address, body, and URL, sending privileges can be used to spoof security alerts or route tokens to an attacker's address.

An internal contract should clearly specify:

- **Authenticated origin:** which service is requesting delivery and whether it is authorized to emit this notification type.
- **Notification type:** for example, recovery started, delay started, additional evidence needed, or authentication factor changed.
- **Correlation identifiers:** event ID, request ID, and state version, sufficient for deduplication and tracing.
- **Recipient reference:** linked to a business-authorized channel rather than implicitly trusting an address typed into a public form.
- **Minimal presentation data:** timestamps, locale, or content filtered by viewing permissions.
- **Send deadline:** the cutoff after which the content is stale or no longer permitted to be delivered.
- **Action reference if needed:** a capability already created by the authoritative system with an explicit scope.

Example of an event carrying no recovery secrets:

```json
{
  "eventId": "7cc9b9ae-4a6b-4c40-8f79-5ba2c59d7e31",
  "eventType": "RecoveryDelayStarted",
  "schemaVersion": 1,
  "requestId": "6957188a-6877-4a80-95d1-b7b1f2f303d1",
  "stateVersion": 4,
  "recipientBindingRef": "25a4dba7-685a-4cf4-8d9e-40340e37690a",
  "recipientBindingVersion": 2,
  "occurredAt": "2026-12-10T07:30:00Z",
  "sendBefore": "2026-12-10T08:00:00Z",
  "presentation": {
    "eligibleAt": "2026-12-11T07:30:00Z",
    "locale": "vi-VN",
    "zoneId": "Asia/Ho_Chi_Minh"
  }
}
```

Timestamps in the example only illustrate the contract. `sendBefore` is the notification processing deadline, while `eligibleAt` is the earliest time business logic allows proceeding; they do not substitute for one another. `schemaVersion` represents the event structure, `stateVersion` represents the recovery state version, and template version is yet another distinct concept.

Event IDs and request IDs serve data correlation, not implicit capability secrets. Status read APIs must still authorize the caller. Knowing `requestId` must not suffice to read case details, cancel requests, or consume tokens.

A valid origin also does not make every field automatically safe. The Notification Service must validate schemas, sizes, event types, permitted template scopes, and destination configuration. Dynamic values must be escaped appropriately for the rendering context.

## 5. Who decides the channel and recipient address?

### 5.1. Separating "provided address" from "trusted channel"

In a lost-password flow, the requester may enter a new contact address. That address may be used for communication within policy limits, but does not become an alert channel for the account owner merely because it can receive email.

The Notification Service should receive a binding or recipient designation authorized by the service owning contact data. Two common implementation patterns exist:

1. The event carries a reference; at send time, an authorized resolver resolves it to the appropriate destination.
2. The event carries an approved destination snapshot with explicit data protection and validity bounds.

The first reduces personal data in queues while introducing a dependency on the resolver. The second can reduce send-time dependencies but requires protecting the data and handling contact changes. Both require rules on binding versions and recipient selection policy.

### 5.2. Do not always fetch the "latest address" for every event

Suppose an attacker changed a contact address and an alert about that exact change is queued for delivery. If the resolver always fetches the newest email, an alert meant for the old channel may be delivered to the attacker.

Conversely, an old destination revoked because it no longer belongs to the user should not keep receiving all future notifications. Therefore, it must be explicitly defined **which event should go to which binding and whether that binding remains valid for that purpose**. A blanket rule of "always use old snapshot" or "always use latest value" cannot solve both.

The Notification Service enforces the policy-determined choice and can re-check validity right before sending. If there is a conflict, it records undeliverable status or requests business re-evaluation; it does not switch to another address on its own to meet delivery metrics.

### 5.3. Fallbacks must preserve the same trust boundary

Email failure does not authorize switching to a new phone number typed into the request. A fallback channel may only be used if policy allows it for the exact notification type, recipient, and data sensitivity level.

Depending on event type, a user may opt out of marketing notifications yet still be required to receive security alerts under product policy. That rule must be explicitly defined; do not use a "mandatory" flag to send every message or ignore that a destination has been invalidated.

## 6. Coordination flow with Recovery Service

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery Service
    participant DB as Recovery DB and Outbox
    participant N as Notification Service
    participant I as Authorized Channel Resolver
    participant P as Provider

    U->>R: Submit recovery request
    R->>R: Check preconditions, evidence, and risk
    R->>DB: Write state and event in same transaction
    R-->>U: Public response matching viewing permissions
    DB-->>N: Deliver committed event, may deliver duplicates
    N->>N: Authenticate source, validate schema, and deduplicate
    N->>I: Resolve permitted binding for event
    I-->>N: Destination and usage bounds or rejection
    N->>N: Check send deadline, state relevance, and render
    N->>P: Request delivery
    P-->>N: Acceptance result or error
    N->>N: Save delivery state and retry plan
    N-->>R: Delivery signal if business domain subscribes
```

A business database transaction cannot automatically span an external email provider. Writing request state and an outbox record in the same transaction avoids changing state without a corresponding notification event. Outbox forwarding still needs recovery mechanisms and duplicate handling.

Public form responses must not vary based on whether an account was found or whether the provider accepted the email. HTTP status codes, response structures, response timing, and rate limits must be considered together to prevent account enumeration.

For events that may go stale, the Notification Service can re-check versions or accept job supersede/cancel commands. Pre-send checks reduce inaccurate messages but cannot eliminate races completely: state can still change after the provider accepts the message. Content should state the update timestamp and direct the user to view current status in an official channel.

## 7. Retries and deduplication: retry only the send operation

Queues can often redeliver the same event. A provider may process a request while the response is lost. A delivery process may crash after calling the provider and before recording the outcome. These scenarios must be designed for upfront.

An internal deduplication key can be based on:

```text
logicalDeliveryId = eventId + recipientBindingRef + channel
```

If a single event produces multiple distinct messages on the same channel, add a delivery purpose or a deterministically generated delivery ID per message. Retries reuse the same identifier; switching providers or deploying a new template version does not create a new business delivery.

The Notification Service should persist a delivery job with fields such as:

```text
logical_delivery_id
source_event_id
recipient_binding_ref
channel
pinned_template_version
state
attempt_count
next_attempt_at
send_before
provider_message_id
last_error_category
```

`pinned_template_version` ensures retries of the same job render consistent content per policy. When a severe template defect requires correction, replacing templates or sending corrections must follow an explicit process rather than silently producing a different message on each retry.

Operational considerations:

- Inbox records and unique constraints detect duplicate events internally; they do not make external sending an atomic transaction.
- Marking "sent" before calling the provider can drop notifications if the process crashes midway.
- Marking "sent" after calling can produce duplicates if the process crashes after sending but before saving the result.
- When a provider supports idempotency keys, use a stable key across retries of the same job. That mechanism still depends on the provider's scope and guarantee window.
- When the outcome is indeterminate, reconcile or retry according to duplicate-tolerant policy; do not assume a timeout means unsent.
- Use exponential backoff with jitter, attempt limits, and send deadlines. Invalid destination errors require different handling than transient network errors.
- Expired deadlines or permanent failures must produce an observable terminal state and route to appropriate handling; never retry indefinitely.

Retries must not issue new tokens, reset waiting period start times, swap recipient emails, remove MFA, or create sessions. Those actions belong to separate business transactions with their own authorization requirements.

If switching providers after an indeterminate result, the system may send duplicates even if each provider individually supports deduplication. Trade-offs between missed alerts and duplicate alerts must be weighed, especially for messages carrying capabilities or highly sensitive content.

## 8. Which boundary owns tokens and action links?

A "security update available" notification may simply instruct the user to open the official app without carrying a token. A password reset email may have to include a link containing a secret. Those two cases must not be conflated.

### 8.1. Business services own capability lifecycles

The service authoritative for issuing tokens must control at least usage purpose, associated account/request, expiration, and reusability. The token consumer must check current state and consume it in a way that prevents two concurrent requests from both succeeding unexpectedly.

The Notification Service does not extend token expiration because an email was delayed, and does not mark a token used merely because a provider reported `DELIVERED`. A URL opened by an email scanner also does not prove the user requested a security change. State-mutating actions need an appropriately protected step; never use a `GET` on an email link to automatically remove MFA or complete recovery.

### 8.2. Minimizing secret exposure

When architecture permits, events carry only references so an authorized component fetches the sendable content right before delivery. Exchanging a reference for a token must be treated as a sensitive privilege; replacing a token with an ID does not make a system secure if any worker can exchange that ID for the secret.

If the sender must handle plaintext tokens to render emails, treat it as part of the secret-handling trust zone:

- Restrict read permissions to the exact notification type, request, and purpose.
- Protect transport, storage, and retention; avoid storing plaintext longer than required for delivery.
- Strip tokens and secret URLs from logs, traces, error reports, analytics systems, and broadly accessible failure queues.
- Control providers and add-on features that can inspect message bodies.
- Never include tokens in deduplication keys or metric labels.

Do not enable click tracking, URL shorteners, or link rewriting on recovery links carrying secrets when doing so exposes capabilities to unauthorized components. If an action URL is needed, origin and target domains must come from trusted configuration or a verified contract; never take them directly from arbitrary requester-supplied headers or fields.

### 8.3. Notification expiration does not replace token revocation

A delivery job marked `EXPIRED` only means it will no longer be sent. If a token was already issued, whether that token remains valid is still decided by the token-owning service. Conversely, an expired token does not necessarily close the entire recovery case; business rules may offer a continuation step per policy.

Expired notifications should be skipped or routed to appropriate handling, never automatically generating replacement tokens. Content should direct the user to open the official flow to fetch current status and actions.

## 9. Java example: planning delivery from a bounded contract

The example below uses Java with `record` support and only illustrates template selection and delivery key construction. It contains no logic for recovery approval, password verification, MFA removal, or session issuance.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

public final class RecoveryNotificationPlanner {
    public enum Kind {
        RECOVERY_STARTED,
        RECOVERY_DELAY_STARTED,
        RECOVERY_COMPLETED
    }

    public enum Channel {
        EMAIL,
        PUSH
    }

    public enum Template {
        RECOVERY_STARTED_V1,
        RECOVERY_DELAY_V1,
        RECOVERY_COMPLETED_V1
    }

    public record AuthorizedEvent(
            UUID eventId,
            UUID requestId,
            long stateVersion,
            UUID recipientBindingRef,
            long recipientBindingVersion,
            Kind kind,
            Channel channel,
            Instant sendBefore) {
        public AuthorizedEvent {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(recipientBindingRef);
            Objects.requireNonNull(kind);
            Objects.requireNonNull(channel);
            Objects.requireNonNull(sendBefore);
            if (stateVersion < 1 || recipientBindingVersion < 1) {
                throw new IllegalArgumentException("Invalid version");
            }
        }
    }

    public record DeliveryKey(
            UUID eventId,
            UUID recipientBindingRef,
            Channel channel) {}

    public record DeliveryPlan(
            DeliveryKey key,
            Template template,
            AuthorizedEvent event) {}

    private final Clock clock;

    public RecoveryNotificationPlanner(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public Optional<DeliveryPlan> plan(AuthorizedEvent event) {
        Objects.requireNonNull(event);
        if (!clock.instant().isBefore(event.sendBefore())) {
            return Optional.empty();
        }

        Template template = switch (event.kind()) {
            case RECOVERY_STARTED -> Template.RECOVERY_STARTED_V1;
            case RECOVERY_DELAY_STARTED -> Template.RECOVERY_DELAY_V1;
            case RECOVERY_COMPLETED -> Template.RECOVERY_COMPLETED_V1;
        };

        DeliveryKey key = new DeliveryKey(
                event.eventId(),
                event.recipientBindingRef(),
                event.channel());

        return Optional.of(new DeliveryPlan(key, template, event));
    }
}
```

The name `AuthorizedEvent` is an input assumption of the example, not a security mechanism. Before instantiating this object from network data, the ingestion layer must authenticate the origin, check permission to emit the event type, and validate the schema. A caller-constructed record does not prove the event was authorized.

Steps outside this snippet's scope that are required during integration:

1. Persist and identify jobs by `DeliveryKey` with a unique constraint so duplicate events do not create new jobs.
2. Pin the template version upon job creation; if the job already exists, use the stored plan rather than overwriting it with a newer program version.
3. Resolve the recipient according to the event's binding and policy. In the example, the binding version is verification metadata, not a reason to silently redirect the same job to a different destination.
4. Check request state when the notification type requires it, and re-check the send deadline before each actual attempt.
5. Render content for the exact channel using minimal presentation data and proper escaping.
6. Invoke the provider adapter, record delivery outcomes, and handle indeterminate results.

`Optional.empty()` here only signals not planning an expired event. The orchestration layer must record an appropriate skipped outcome; do not replay the same event endlessly hoping it becomes valid again. `Clock` is injected so time logic does not depend directly on the global system clock during verification.

The example intentionally uses one message per event, binding, and channel. If business logic requires multiple distinct messages for that same triple, a purpose identifier must be added to the key. This key is also not the entirety of an external exactly-once delivery solution.

## 10. Limiting privileges of the Notification Service

A shared service serving multiple business domains risks becoming a hub with excessive privileges. For account recovery notifications, access must remain tightly scoped to delivery.

| Resource or operation | Appropriate privilege for the sending component |
|---|---|
| Recovery alert queue | Consume the exact event group and acknowledge processing per design |
| Notification templates | Read published templates; template updates go through a separate management process |
| Recipient destinations | Resolve only bindings authorized for the specific job |
| Tokens or secret-bearing content | Only when truly necessary to send, with narrow scope and short access window |
| Password DB, MFA seeds, passkey private keys | No read permission required to perform delivery |
| Password reset, MFA removal, session issuance APIs | Never granted to notification-only workers |
| Provider integration credentials | Only credentials for needed channels, with access control and rotation |
| Queue admin and resend APIs | Role-restricted, audited, preserving authorization checks and send deadlines |

The notification service does not need direct read access to the entire accounts table just to retrieve an email address. A narrowly scoped resolver or contract-filtered data limits the data exposed during an incident.

Inter-service authentication must be paired with operation-level authorization. Knowing the caller is an internal service does not mean the caller may send any security template to any address. When signatures are used on internal events or tokens, keys must still be managed and issuer permissions constrained.

## 11. Delivery outcomes and provider callbacks

Providers may call webhooks to report bounces, deliveries, or rejections. Callback endpoints receive external input and must be treated as untrusted data until provenance is verified.

Controls typically include signature verification per integration protocol, replay limits when supported, deduplication, and binding the provider ID to the exact dispatched job. A payload must not be allowed to specify an arbitrary `accountId` and ask the system to close a recovery case.

Callbacks may arrive duplicated, delayed, or out of order. The Notification Service needs a state-merging policy reflecting actual provider semantics. Do not simply let the last callback overwrite all prior state or assume all signals map onto a single linear success ladder.

If emitting a `NotificationDelivered` event, clearly state which channel, origin, and job it represents. Do not name it `IdentityVerified` or `RecoveryApproved`, as those names assert a decision a callback cannot prove.

## 12. When the Notification Service or provider goes down

The recovery service must know which business preconditions are impacted by delivery outages, while the Notification Service needs ways to report health and recover delivery.

| Incident | Notification Service behavior | Decisions remaining with business domain |
|---|---|---|
| Provider timeout | Record indeterminate outcome, reconcile, or bounded retry | Whether to keep the request in a waiting state |
| Queue backlog | Track job age, prioritize per policy, drop expired jobs | Whether to shift business deadlines or raise alternate alerts |
| Binding no longer permitted | Do not send to invalid destination; emit appropriate outcome | How to verify another channel or handle the case |
| Token expired before sending | Do not keep sending invalidated action content | Whether to issue a new verification step |
| Template rendering error | Isolate failure, log redacted error code, use approved fallback if any | Whether to hold recovery steps dependent on the alert |
| Primary channel outage | Switch channels if policy permits | Whether the new channel is allowed and what evidence is required |

If an account owner needs a practical window to receive an alert and contest recovery, delayed alerts may affect the next eligibility milestone. Recalculation rules must be designed in the business domain based on defined delivery signals; the Notification Service does not add time to cases on its own.

Infrastructure failures must be distinguished from security decisions. Delivery failure must not turn into silently dropping protective controls, nor cause delivery workers to loop forever or lock accounts without basis.

## 13. Logging, observability, and privacy

Useful fields for incident correlation include event ID, delivery ID, notification type, template version, channel, attempt count, error category, and timestamps. If request ID is used for correlation, it still requires protection per internal data policy even though it is not a capability.

Do not write full email bodies, tokens, secret-bearing URLs, OTPs, or identity evidence into standard logs. A dead-letter queue can contain sensitive data just like the source queue; it requires the same access controls and appropriate retention limits. Moving a job there does not make its payload harmless.

Useful operational metrics include:

- Latency from committed event to provider acceptance.
- Unprocessed job age and pre-send expiration rate.
- Error rates by channel, provider, and error category.
- Number of duplicate jobs detected and retry counts.
- Bounce or rate-limit rates at appropriate aggregation levels.

Avoid putting email addresses, phone numbers, or account IDs into high-cardinality metric labels. Operational dashboards do not need to expose personal data just to count failure rates.

Support tools must display results accurately: "sent request to provider" differs from "user received it." Resend actions from admin tools must check permissions, current validity, and send limits; never provide an unconditional resend button for expired tokens.

## 14. Learning scenarios to test boundaries

| Scenario | Expected behavior |
|---|---|
| Same event delivered twice by queue | Does not create two distinct business jobs; still handles provider duplicates |
| Timeout after provider may have accepted | Does not assert unsent; reconciles or retries per policy |
| An internal service without permission tries to send recovery alert | Rejected even though service identity is authenticated |
| Requester enters a new email | Not automatically used as the account owner's alert channel |
| Binding changes while job is queued | Applies policy for the exact event; does not silently switch to latest value |
| Request canceled before next-step alert is sent | Does not send content claiming request is still eligible; handles stale job |
| Provider reports email delivered | Updates delivery state only; does not verify identity or complete recovery |
| Forged or replayed callback | Does not alter out-of-scope jobs or affect account state |
| Email containing token enters dead-letter queue | Data remains protected; not exposed in plaintext in dashboards or logs |
| Email scanner opens link | Does not remove MFA, set a new password, or issue a session via GET |
| Notification send deadline passed | Does not send stale content and does not issue a new token |
| Primary channel goes down | Falls back only to permitted channel without lowering verification requirements |
| New template version deployed between retries | Existing job keeps pinned plan or is superseded via explicit process |
| Public form receives non-existent account | Response does not leak account existence via lookup or delivery status |

## 15. Signs that boundaries are breaking down

**Email worker calls the MFA removal API on send success.** Permission to alter authentication factors has leaked into the delivery component. The recovery domain should decide after checking full preconditions.

**Email retry creates a new token and extends the waiting period.** An operational action has silently turned into a business transaction, making state unpredictable and potentially abusable via repeated sends.

**Any service can pass arbitrary HTML, email, and URLs.** The Notification Service is being used as an unrestricted alert sender. Contracts for notification type, origin, and recipient are needed.

**A single `success` field is used for email sending, identity verification, and recovery.** Distinct forms of evidence have been collapsed into an ambiguous flag. States and inter-service transitions must be stored with specific semantics.

**Delivery info is treated as the sole decision record.** Delivery logs cannot explain who approved MFA removal, which evidence was accepted, or which sessions were revoked. Authoritative services must store their own decision records.

**Send errors are handled by switching to an arbitrary address or bypassing checks.** Deliverability has been prioritized over account trust boundaries. Fallbacks and failure behavior must belong to predefined policy.

A properly bounded Notification Service remains fully capable of rendering, delivering, and tracking critical alerts. Its value lies in delivering context-appropriate messages and providing verifiable results, while identity verification, credential mutation, and session control remain enforced by their authoritative services.
