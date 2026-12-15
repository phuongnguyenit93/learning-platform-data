# Tenant notification routing

## 1. Recovery notification routing is a security decision

In a multi-tenant system, a recovery event may need to notify the requester, account owner, approver, or support team. Each party has different permissions regarding what information they may know; each organization may use different domains, delivery channels, and providers.

**Tenant notification routing** is the process of determining which notification is sent, to whom, via which address or endpoint, using which tenant configuration, and under which conditions.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, misrouting can reveal that a person belongs to an organization, deliver recovery links to outsiders, or make tenant A's notification appear under tenant B's identity. Hence, routing is not merely picking an SMTP server or an email template.

For example: a person belongs to both organization A and B, and requests an MFA replacement in B's local account. A's reviewers must not receive B's case; B's email template must not include A's name; an address the user just entered must not automatically become the destination for recovery-grant links.

A delivery plan must separately answer these questions:

```text
Which scope does the event belong to?
Who is permitted to know about or act on that event?
Which receiving endpoint is currently eligible for this purpose?
Which tenant governs the delivery route?
What content and links are permitted?
Is the notification still valid when the worker actually sends it?
```

## 2. Distinguishing tenant scope and global identity

If the platform uses a global principal across multiple memberships, not every security notification belongs to the tenant currently selected in the UI.

| Event scope | Example | Routing decision source |
|---|---|---|
| Tenant local account | MFA change applying only within organization B | B's delivery policy and config within platform baseline |
| Tenant membership | Reviewing restoration of access into B | B's route, content restricted to that membership |
| Global principal | Changing shared authentication method | Platform's global security policy |
| Internal decision | Support team needs to process case B | B's authorized reviewer route or permitted platform team |

Never choose a provider, recipient, or global template based solely on a client-sent `tenantId`. Scope must originate from the backend-established case, entity, and event.

Tenant B's administrator does not implicitly receive alerts about a user's activity in A. Even when the same principal appears in both places, membership in another organization may be information that must not be disclosed.

## 3. Classifying notifications before selecting recipients

Each notification type has its own purpose and sensitivity level:

| Type | Purpose | Typical recipient | Key constraints |
|---|---|---|---|
| Acknowledgment of receipt | Indicate the request was recorded | Contact via permitted channel | Do not confirm account existence before sufficient authority |
| Channel verification challenge | Check control over an endpoint | The exact endpoint being verified | Does not by itself prove account ownership |
| Security alert | Warn of a sensitive request or change | Pre-established trusted channel for the exact subject | Frequency limits; do not send details to arbitrary addresses |
| Review request | Route the case to an authorized party | Staff or reviewer defined by policy | Links do not replace authentication and authorization |
| Decision outcome | Notify of approval, denial, or expiration | Parties permitted to know the outcome | Distinguish case outcome from executed change |
| Recovery execution instructions | Enable the next step within granted scope | Endpoint eligible to receive that grant | Token limited in purpose, lifetime, and replay protection |

A single shared email list cannot be used for every row in the table. Someone authorized to receive review reminders should not necessarily receive the account owner's recovery execution token.

Notifications sent to a new endpoint must preserve exact semantics: verifying a new mailbox only proves the recipient controls that mailbox. It does not automatically turn the endpoint into a recovery channel already trusted by the old account.

## 4. Data sources used for routing

Routing should combine authoritative server sources:

1. Originating event and case: tenant, scope, subject, status, revision, and notification type.
2. Policy: permitted recipients, allowed channels, disclosed content, and send conditions.
3. Endpoint registry: address, verification state, permitted purposes, and version.
4. Reviewer registry: membership, roles, scope, and current permission status.
5. Tenant configuration: sender, provider, templates, supported locales, and operational limits.
6. Delivery state: attempts, prior outcomes, deduplication key, and payload expiration if applicable.

An `email` field in the request body cannot substitute for all the sources above. Likewise, `tenantId`, `providerId`, `templateId`, or `callbackUrl` sent by the requester do not grant authority to pick the delivery route.

For tenant-scoped data, all queries and references must preserve that scope. A valid endpoint reference in tenant A must not be looked up and used for B merely because the identifier exists in the database.

Caches must also distinguish tenant, scope, notification type, and necessary version. Caching solely by template name like `recovery-success` can return the wrong branding or content from another tenant.

## 5. Planning delivery with versioned references

A delivery plan should explicitly record established choices:

```json
{
  "notificationId": "nt_example_705",
  "eventRef": "event_example_281",
  "tenantRef": "tenant_example_42",
  "identityScope": "TENANT_LOCAL_ACCOUNT",
  "caseRef": "case_example_516",
  "noticeType": "RECOVERY_FACTOR_CHANGED",
  "recipientKind": "ACCOUNT_SUBJECT",
  "recipientRef": "account_example_63",
  "endpointRef": "endpoint_example_99",
  "endpointVersion": 4,
  "routingPolicyVersion": "routing-example-v8",
  "templateVersionRef": "template_example_14_v3",
  "providerRouteRef": "provider_route_example_7",
  "locale": "vi",
  "deliveryState": "QUEUED"
}
```

Identifiers are illustrative only. The plan does not need to carry full addresses or sensitive data if the worker can retrieve them with proper permissions right before sending.

Versioned endpoint references prevent a dangerous bug: a worker receives an instruction to send to "the current email," yet the email was changed after the event was created. Continuing to use the new address could deliver an old event's content to someone who never qualified to receive it.

Policy must specify which endpoint suits the event—such as the pre-change trusted channel or the currently eligible channel. Do not automatically substitute the latest address when the endpoint in the plan is no longer valid.

Freezing a plan also does not mean ignoring permission revocations. Before sending, the worker must re-check conditions that could invalidate delivery, then skip, cancel, or replan according to policy.

## 6. Choosing channels and fallbacks by purpose

A tenant may support email, SMS, in-app notifications, or internal integrations. Not every channel suits every notification type.

For example:

- A user who lost their only device may not be able to read push notifications on that device.
- An alert-only SMS is not implicitly permitted to carry MFA-replacement tokens.
- Reviewer emails might contain only a reference code and link to an internal tool, not full evidence.
- An in-app inbox is useful only if the recipient still holds a sufficiently privileged session to read it.

Fallbacks must be defined per notification type. A failing email provider can switch to another approved provider for the same channel and scope. Switching from a trusted email to a new phone number changes both recipient and assurance level, not just transport.

If no valid fallback exists, hold in an error state or await procedural handling. Never send to a "similar address," an arbitrary admin's email, or an endpoint the user just proposed merely to complete the job.

Locale may fall back to a supported language on the same route. Never fall back on templates by grabbing another tenant's template. Content must still preserve notification type, scope, and global safety limits.

## 7. Providers, senders, and domains

Delivery configuration typically includes:

```text
provider_route_reference
credential_reference
sender_identity_reference
verified_sender_domain
allowed_notice_types
allowed_channels
template_namespace
delivery_limits
```

Workers fetch provider credentials through an authorized secret-management mechanism, never receiving API keys inside event payloads. When switching between jobs, never keep the prior tenant's configuration in shared variables or uncleared thread context.

Senders and domains must come from established configuration. Do not let requesters set `From`, `Reply-To`, subject lines, or arbitrary headers to spoof the organization. All values placed into headers must be processed via safe libraries and validation bounds, avoiding header injection from input strings.

Domains in links must come from a trusted registry. Never build links from `Host`, `X-Forwarded-Host`, or unverified public callback URLs. An email sent to the right recipient can still be used for phishing if the link points to an attacker's server.

Backup providers must also be authorized for the tenant and data type. Do not automatically route payloads to another service merely because that service is up, when scope configuration or data-handling policy forbids it.

## 8. Java illustration of scope checking for a route

The following example is limited to notifications for a tenant-local account. It outputs an endpoint reference, accepts no arbitrary addresses from the client, and does not resolve global principal or reviewer routes.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class TenantNoticeRouter {
    public enum Channel { EMAIL, SMS, IN_APP }
    public enum NoticeType { RECOVERY_REQUESTED, RECOVERY_FACTOR_CHANGED }

    public record Notice(
        UUID eventId, UUID tenantId, UUID accountId, NoticeType type
    ) {}

    public record Endpoint(
        UUID tenantId, UUID accountId, UUID endpointId, long version,
        Channel channel, boolean active, boolean allowedForSecurityNotices
    ) {}

    public record RouteConfig(
        UUID tenantId, NoticeType type, Set<Channel> allowedChannels,
        String providerReference, String templateVersionReference
    ) {
        public RouteConfig {
            allowedChannels = Set.copyOf(allowedChannels);
        }
    }

    public record DeliveryPlan(
        UUID eventId, UUID tenantId, UUID endpointId, long endpointVersion,
        String providerReference, String templateVersionReference
    ) {}

    public DeliveryPlan resolve(Notice notice, Endpoint endpoint,
                                RouteConfig config) {
        Objects.requireNonNull(notice);
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(config);
        Objects.requireNonNull(notice.eventId());
        Objects.requireNonNull(notice.tenantId());
        Objects.requireNonNull(notice.accountId());
        Objects.requireNonNull(notice.type());
        Objects.requireNonNull(endpoint.endpointId());
        Objects.requireNonNull(endpoint.channel());

        if (!notice.tenantId().equals(endpoint.tenantId())
                || !notice.tenantId().equals(config.tenantId())
                || !notice.accountId().equals(endpoint.accountId())
                || notice.type() != config.type()) {
            throw new IllegalArgumentException("Routing scope mismatch");
        }

        if (!endpoint.active()
                || !endpoint.allowedForSecurityNotices()
                || endpoint.version() < 1
                || !config.allowedChannels().contains(endpoint.channel())) {
            throw new IllegalStateException("No eligible endpoint route");
        }

        requireText(config.providerReference());
        requireText(config.templateVersionReference());
        return new DeliveryPlan(
            notice.eventId(), notice.tenantId(), endpoint.endpointId(),
            endpoint.version(), config.providerReference(),
            config.templateVersionReference()
        );
    }

    private static void requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing route reference");
        }
    }
}
```

Input records must be constructed from authoritative server sources. The `allowedForSecurityNotices` flag must not be bound from requester-submitted JSON, and the type name `Endpoint` does not by itself guarantee verified data.

The example checks only part of the boundary. Endpoint selection must already account for timing, notification type, policy, and receiving eligibility. The sending worker must also re-verify the version and current conditions, then look up the real address within authorized scope.

A separate function for reviewers must check request-review permissions, tenant, and membership state. Never reuse the accountId comparison above to infer that a reviewer is authorized to receive case data.

## 9. Outbox and send timing

Notifications must tie to an effective business event. Sending an "MFA has been changed" email before a transaction commits, only for the transaction to fail, gives the user false information.

A flow can look like:

```mermaid
sequenceDiagram
    participant R as Recovery service
    participant D as Database
    participant W as Notification worker
    participant P as Authorized provider
    R->>D: Write business change and outbox in transaction
    D-->>R: Commit succeeds
    W->>D: Receive eventId and tenant scope
    W->>D: Check routing policy, endpoint, and related state
    W->>W: Build payload matching template and recipient kind
    W->>P: Send with deduplication key if provider supports it
    P-->>W: Acceptance result
    W->>D: Record delivery state by notificationId
```

Do not apply a blanket rule of "closed case drops all notifications." Old challenge links for a denied case may need cancellation, yet a denial outcome notice or completed-change notice may still need to be sent. Validity conditions depend on the notice type.

When policy mandates a notification or confirmation step before executing recovery, the workflow must model that wait condition. Placing an email into an outbox must not be treated as proof that the recipient was notified or confirmed.

## 10. Notifications containing tokens or sensitive links

Not every notification may carry permissions. Most alerts and review reminders only need a link to an interface that checks permissions separately.

If a recovery route truly requires sending a new token or challenge link:

- Tokens are generated randomly per secure design, with explicit purpose and expiration.
- Grants are bound to case, tenant, subject, and permitted action.
- Server-side verification values are not confused with the token handed to the recipient.
- Token delivery payloads are protected with restricted readers and lifecycle; never left in plaintext in logs, analytics, or ordinary outboxes.
- Used codes or tokens must not be resent as new grants.

In asynchronous flows, a secret reference can point to a short-lived, encrypted, access-controlled delivery payload. Only authorized workers can read the content to send. The design must handle retries, expiration, and cleanup explicitly; a reference alone does not solve the full secret lifecycle.

Retries for the same delivery must preserve the association with the same valid token and event. Do not generate a new token on every provider error, causing delayed emails to repeatedly invalidate one another. If reissuance is needed, that is a policy-governed operation handling the old token and appropriate notifications.

Links with tokens must avoid leaking via URL logs, third-party resources, and uncontrolled referrer paths. Landing pages must be designed for email-scanner link prefetch risks. GET requests should never directly change passwords, remove MFA, or make approval decisions.

Never send current passwords, MFA secrets, or existing recovery codes to staff for "confirmation." Delivering a new challenge per workflow does not mean support is authorized to collect all user secrets.

## 11. Retries, deduplication, and delivery states

States should distinguish:

```text
QUEUED -> DISPATCHING -> ACCEPTED_BY_PROVIDER
                     -> RETRY_SCHEDULED
                     -> FAILED_PERMANENTLY
QUEUED -> SUPPRESSED_BY_POLICY
QUEUED -> EXPIRED_BEFORE_SEND
```

`ACCEPTED_BY_PROVIDER` does not prove arrival in the inbox, reading, or completion of recovery. Those states, when reliable data exists, must be stored separately.

Deduplication keys can bind to the event, notice type, recipient, endpoint version, and logical delivery unit. Never use solely `caseId`, since one case can have multiple distinct valid notifications.

When a provider times out after receiving a request, the system may not know whether the email was sent. If the provider supports idempotency, reuse the same key. Otherwise, bounded retries must be designed accepting the possibility of duplicate delivery; do not promise exactly-once delivery across all channels.

Especially avoid switching providers immediately after an indeterminate outcome and firing off multiple duplicates. Fallbacks must examine prior outcomes, urgency, and delivery policy, not just which provider responds faster.

Delivery failures do not automatically reverse committed decisions. If delivery is a mandatory precondition before the next step, hold the workflow in a waiting state or reroute per policy, rather than dropping that requirement.

## 12. Endpoint, permission, and configuration changes while queued

A notification can sit in a queue while:

- The user changes email or revokes an endpoint.
- A staff member loses review permissions.
- The case expires, is denied, or is superseded by a new revision.
- The tenant changes templates or switches providers.
- Provider access keys are rotated.

Not all changes have the same impact. Rotating provider credentials may preserve the route's meaning. Changing a recipient address or altering content scope may require canceling and creating a new plan.

For a reviewer who lost permissions, do not continue sending sensitive evidence merely because they once appeared in the plan. For a revoked endpoint, do not automatically reroute grant-bearing notifications to a new endpoint without re-evaluation.

Checking immediately before sending reduces risk, yet once a provider has accepted the content, the system usually cannot guarantee recalling the delivered copy. Thus payloads must minimize data, links must check permissions, and tokens must expire independently of the email.

## 13. Webhooks and tenant internal integrations

A tenant may want to receive recovery events via webhooks or ticketing systems. This is a separate route with its own recipients and scope, not an automatic copy of every email.

Before enabling, verify:

- The tenant is authorized to register that endpoint and the configuration underwent proper verification.
- Permitted event types and data fields.
- Destination addresses are controlled to prevent reaching internal networks or unauthorized endpoints.
- Notification origin authentication and replay protection mechanisms.
- Retries, deduplication, resource limits, and handling of down endpoints.

Never accept a `callbackUrl` from a recovery request and have the backend call it directly. Destination controls must account for redirects, DNS resolution, and address changes; checking the URL string at a single point in time may not suffice to block out-of-scope access.

If webhooks are signed, signatures must bind to the payload and required metadata in a defined format. Receivers verify signature, expiration or anti-replay window, and eventId. One tenant's key must never authenticate on behalf of another tenant.

Webhooks should not contain recovery execution tokens or raw evidence unless a separate approved purpose and route exist. Creating a ticket does not mean the ticketing system becomes an authorized place to approve accounts.

## 14. Quotas, auditing, and protecting tenant information

Attackers can generate many requests to email-bomb victims or exhaust a tenant's budget. Quotas must combine multiple dimensions: caller origin, session, case, tenant, endpoint, and notification type, along with appropriate risk signals.

Do not lock solely by destination email, because outsiders could abuse that quota to block a victim's legitimate notifications. Also prevent one large tenant from monopolizing queues and delaying security alerts for other tenants.

Routing audits can record:

```text
notification_id / event_reference
tenant_reference / identity_scope
notice_type / recipient_kind
recipient_reference / endpoint_reference / endpoint_version
routing_policy_version / template_version_reference
provider_route_reference
attempt_reference / delivery_outcome
suppression_reason_code, if applicable
occurred_at
```

Do not log tokens, provider keys, full addresses, or sensitive content unnecessarily. Reference codes may still be data needing protection; audit viewing rights must be scoped.

Tenant administrators may view delivery outcomes within their tenant, yet should not implicitly read recovery tokens, anti-fraud notes, or principal details in other organizations. Support screens and report exports must maintain the same boundaries as sending workers.

## 15. End-to-end scenario

Phuong has a local account in tenant B and submits an MFA replacement request. The case is verified under B's policy and has a request requiring B's support team review.

1. The review event is recorded with tenant B, case, revision, and local account scope.
2. Routing policy determines the authorized group rather than taking an email list submitted by the requester.
3. Reviewers receive B's template with a reference ID and a link to a tool requiring sign-in. No recovery execution token appears in the reminder.
4. One reviewer loses permissions before the worker sends. That person's route is canceled or rerouted per policy, rather than continuing delivery merely because the old plan exists.
5. After the decision and MFA replacement complete, the system generates a separate outcome notice to Phuong's eligible trusted channel.
6. Email times out at the provider. The worker uses the same notificationId and supported deduplication mechanism without generating additional decisions or tokens.
7. If the endpoint changes while waiting, the worker does not automatically send old content to the new address; the system re-evaluates the route for that notification type.
8. No notification goes to tenant A's administrator, even if Phuong also participates in A under another identity or linked principal.

If a challenge is needed for a new email, that is a separate notification for endpoint verification. Completing the challenge does not automatically make the new email eligible to receive the active case's MFA-replacement grant.

## 16. Common routing mistakes

- **Selecting tenant from body instead of case:** sending under a caller-declared scope.
- **Using new email for all notifications:** sending information and grants to an ineligible endpoint.
- **One recipient list for all events:** reviewers receive execution tokens or account owners receive internal data.
- **Caching templates without tenant namespace:** sending wrong branding or another organization's content.
- **Using arbitrary Host or callback to build links:** turning official notifications into phishing tools.
- **Falling back to a weaker channel without checking policy:** changing assurance level merely because a provider failed.
- **Sending before transaction commits:** notifying an outcome that never actually occurred.
- **Treating provider acceptance as user read:** ignoring distinct delivery states.
- **Not checking endpoint and permissions at send time:** old plans keep delivering data after revocation.
- **Putting tokens in logs or generic webhooks:** creating additional places to harvest recovery grants.

Secure tenant notification routing preserves the link between event, tenant scope, authorized recipient, and purpose-appropriate endpoint. Versioned plans, pre-send checks, minimal payloads, and clear retry handling enable notifications to support recovery without becoming a data leak or transferring authority to the wrong party.
