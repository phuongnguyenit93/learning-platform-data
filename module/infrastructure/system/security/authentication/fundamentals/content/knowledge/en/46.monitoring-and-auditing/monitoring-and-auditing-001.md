# Authentication event

> **Chapter:** Monitoring and auditing  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners know how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Designing structured authentication events for observability, auditing, and abuse detection across the entire identity lifecycle; standardizing actor, subject, method, outcome, source, and context; protecting integrity, privacy, traceability, and reliability of events as they traverse multiple components.

## Learning Objectives

After this lesson, learners can:

1. Explain authentication events and distinguish between events, application logs, audit records, metrics, and traces.
2. Identify the events to record across login, MFA, passkeys, SSO, tokens, sessions, recovery, and service authentication.
3. Design a versioned event schema with event ID, actor, subject, outcome, timestamp, source, and correlation context.
4. Distinguish the actor performing an action, the subject being represented or acted upon, and the workload originating the request.
5. Ensure events are emitted from authoritative sources without relying on self-reported browser data.
6. Design a collection pipeline with authentication, retry, deduplication, ordering, and backpressure handling.
7. Protect events from unauthorized modification or deletion and minimize sensitive data in logs.
8. Build detection rules for brute force, credential stuffing, MFA fatigue, session abuse, recovery abuse, and privilege changes.
9. Organize alerting, SIEM correlation, incident response, and audit trails across multiple services.
10. Test event completeness, integrity, privacy, retention, clock skew, and failure scenarios.

## 1. What is an authentication event?

An **authentication event** is a structured record describing an action or outcome related to proving, maintaining, modifying, or revoking an identity and its authentication state.

Examples:

- A user submits a login request.
- Password verification succeeds or fails.
- An MFA challenge is created, approved, denied, or expires.
- A passkey is registered or removed.
- An OIDC callback is accepted or rejected.
- A session is created, renewed, rotated, or revoked.
- A password reset or account recovery completes.
- A service obtains an access token or certificate.
- An administrator modifies an MFA policy.
- An account is suspended or deprovisioned.

Events help answer: what happened, when it happened, to which principal, by which component, what the outcome was, and which policy the system applied.

### Why are authentication events needed?

A system may return a login error yet lack data to determine whether a user mistyped a password, a bot tried leaked credentials, an IdP encountered an error, or a database timed out. Conversely, a successful login does not mean behavior is normal: an attacker might log in with stolen credentials, add a new authenticator, or establish an unusual session.

Structured events enable:

- Incident investigation and reconstructing chains of actions.
- Detecting login abuse and account takeover.
- Proving that policies were enforced.
- Monitoring the health of the authentication service.
- Measuring success rates, error rates, and latency.
- Supporting internal audits and compliance requirements.
- Determining blast radius when credentials or signing keys are compromised.

Events are only valuable if the data is trustworthy, complete for its intended purpose, and protected from unauthorized access.

## 2. Distinguishing events, logs, audits, metrics, and traces

Observability data types are often stored in the same infrastructure but serve different purposes.

| Data Type | Purpose | Example | Key Requirements |
| --- | --- | --- | --- |
| **Authentication event** | Describes a schema-defined authentication action/outcome. | MFA denied, session revoked. | Stable semantics, clear actor/outcome. |
| Application log | Supports debugging and application operations. | DB connection timeout. | Technical context, avoiding secrets. |
| Audit record | Evidence of actions and decisions requiring accountability. | Admin changes MFA policy. | Authoritative source, integrity, and retention. |
| Metric | Measures counts, rates, or distributions. | Login failure rate. | Aggregated, bounded cardinality. |
| Trace/span | Follows a request across multiple components. | Login request through gateway and IdP. | Cross-service correlation and timing. |

An authentication event can serve as input for audits, metrics, or trace correlation, but not every debug log should be treated as audit evidence. Audit records require clearer provenance, access control, retention, and integrity.

### Example

- Event: a user with subject `U-42` failed to log in due to an invalid password.
- Metric: total login failures per minute and tenant.
- Trace: request traversing Gateway, Authentication API, and Credential Store.
- Audit: event where an admin disables MFA for a privileged account.

There is no need to store the entire request body or token just to produce an event. An event must carry the minimal data sufficient for its purpose.

## 3. Event scope in the authentication lifecycle

The event taxonomy should cover steps from credential enrollment through privilege revocation.

~~~mermaid
flowchart TD
    A["Identity / account lifecycle"] --> B["Credential enrollment"]
    B --> C["Authentication attempt"]
    C --> D["MFA / passkey / federation"]
    D --> E["Session and token issuance"]
    E --> F["Session use and step-up"]
    F --> G["Credential or recovery change"]
    G --> H["Logout / revoke / deprovision"]
    C --> I["Detection and response"]
    E --> I
    G --> I
    H --> I
~~~

### Common event groups

| Group | Typical Events |
| --- | --- |
| Account lifecycle | Account created, activated, suspended, restored, deprovisioned. |
| Credential lifecycle | Password changed, passkey enrolled/removed, certificate issued/revoked. |
| Primary authentication | Login initiated, succeeded, failed, blocked, throttled. |
| MFA | Challenge created, delivered, approved, denied, expired, locked. |
| Federation | OIDC/SAML request, callback accepted/rejected, identity linked/unlinked. |
| Token | Token issued, refreshed, introspection inactive, grant revoked. |
| Session | Session created, rotated, renewed, idle-expired, revoked, logout. |
| Recovery | Reset requested, verified, completed, denied, recovery method changed. |
| Risk and policy | Risk elevated, step-up required, policy deny, suspicious session. |
| Administrative | MFA policy changed, trusted issuer added, account unlocked. |
| Workload/service | Client authentication, certificate rotation, workload identity revoked. |

Not every system needs to emit every event at the same level of detail. Choose the taxonomy based on your threat model, audit requirements, and operational capabilities.

## 4. Event taxonomy and naming conventions

Event names should be stable, describing the action and outcome using a consistent convention.

Examples following the `domain.action.result` pattern:

- **authentication.login.succeeded**
- **authentication.login.failed**
- **authentication.mfa.challenge_created**
- **authentication.mfa.denied**
- **authentication.passkey.registered**
- **authentication.federation.callback_rejected**
- **authentication.session.revoked**
- **authentication.recovery.completed**
- **identity.account.suspended**
- **identity.link.created**
- **authorization.policy.denied**
- **workload.client_authentication.failed**

### Naming principles

- Use a controlled vocabulary; avoid having each service invent a different name for the same meaning.
- Event names describe what occurred, not judgements like “hacker_detected” before a conclusion is reached.
- Outcome and reason code should be separate fields for easy querying.
- Distinguish initiated, challenged, completed, and failed events.
- Version the schema independently of application versions.
- Do not embed usernames, emails, tenant names, or tokens in the event name.
- Do not use the event name as a container for dynamic data.

A login failure event can carry a reason code such as `invalid_credential`, `account_disabled`, `rate_limited`, or `dependency_unavailable`. Reason codes must be defined so they do not inadvertently leak account existence to unauthenticated callers.

## 5. Authentication event schema

A good schema must be sufficient for investigation and correlation, while avoiding storing unnecessary sensitive data.

### Core fields

| Field | Meaning | Notes |
| --- | --- | --- |
| event_id | Unique ID of the event. | Not a credential; used for deduplication. |
| event_type | Event type. | Controlled vocabulary. |
| event_version | Schema version. | Enables gradual consumer upgrades. |
| occurred_at | Time the action occurred according to the source. | UTC, standardized timestamp. |
| observed_at | Time the collector received the event. | Useful for measuring pipeline lag. |
| producer | Service emitting the event. | Verified via workload identity. |
| actor | Principal performing the action. | User, workload, client, or operator. |
| subject | Principal/account acted upon or represented. | May differ from actor. |
| tenant | Organization scope. | Derived from trusted context. |
| outcome | Result. | `success`, `failure`, `denied`, `challenged`, `expired`. |
| reason_code | Standardized reason. | Do not use raw exceptions as the reason. |
| auth_method | Authentication method. | Password, passkey, TOTP, mTLS, federation. |
| source | Source context. | IP/device/network per privacy policy. |
| session_ref | Protected session reference. | Do not store the session cookie. |
| correlation_id | Links events within an interaction. | Do not use tokens as the correlation ID. |
| trace_id | Links distributed trace. | Follows verified trace context. |
| policy_version | Policy that was applied. | Supports decision investigation. |

### Example JSON event

~~~json
{
  "event_id": "evt-01J8M7K4",
  "event_type": "authentication.login.failed",
  "event_version": 1,
  "occurred_at": "2026-11-22T09:15:31.240Z",
  "observed_at": "2026-11-22T09:15:31.288Z",
  "producer": {
    "service": "identity-api",
    "environment": "production"
  },
  "actor": {
    "type": "user",
    "issuer": "https://id.example.edu",
    "subject_ref": "usr-ref-7f21"
  },
  "tenant_ref": "tenant-ref-12",
  "outcome": "failure",
  "reason_code": "invalid_credential",
  "auth_method": "password",
  "source": {
    "network_zone": "external",
    "ip_ref": "ip-pseudonym-91"
  },
  "correlation_id": "corr-5e81",
  "policy_version": "login-policy-12"
}
~~~

This is an illustrative schema. Values such as `subject_ref`, `tenant_ref`, and `ip_ref` can be pseudonymized identifiers or internal references. Do not use placeholder identifiers in examples to infer the specific implementation of a product.

### Required and optional fields

Required fields should be clearly defined per event type. For example, a login failure requires event ID, producer, timestamp, outcome, and auth method; session revoked requires session reference, actor/reason, and revocation outcome. Do not force every event to carry the exact same set of fields if certain fields are meaningless for that event.

## 6. Actor, subject, producer, and source

A common mistake is recording every identity into a single `user_id` field. In distributed systems, the actor, subject, and producer can differ.

- **Actor:** the person or workload performing the action.
- **Subject:** the account or principal being acted upon or represented.
- **Producer:** the service creating the event.
- **Source:** the browser, device, network, or upstream system originating the request.
- **Approver:** the principal approving the action if the workflow includes an approval step.

For example, a helpdesk operator resets an authenticator for a learner:

- Actor: the operator authenticated via a privileged workflow.
- Subject: the learner whose authenticator is modified.
- Producer: the identity administration service.
- Approver: a supervisor if required by policy.
- Source: the admin console and managed device.

Events must reflect roles accurately. Do not record the operator as the subject or record the emitting service as the actor when a user or operator is the one performing the action.

### Do not trust client-asserted actors

A browser can send an `X-User` header or an `actor` field in JSON. These values do not prove identity on their own. The actor must be derived from a verified session/token/certificate or from a proxy/service with clear integrity and trust relationships.

## 7. Where are events emitted and which sources are authoritative?

An event should be generated at the component that knows for certain the action and outcome actually occurred.

| Event | Common Authoritative Source |
| --- | --- |
| Password verification success/failure | Authentication service performing verification. |
| MFA approval/denial | MFA verifier or trusted authenticator integration. |
| Passkey registration | WebAuthn RP after verifying the registration ceremony. |
| OIDC callback accepted | RP after validating state, nonce, token, and issuer. |
| Session revoked | Session service/store after committing the state change. |
| Token issued | Authorization Server after issuing the token. |
| DB credential read | Secret manager or provider recording access audit. |
| Admin policy changed | Administration service after committing the change. |
| Account deprovisioned | Identity lifecycle service after applying the state. |

Do not emit a “session revoked success” event immediately upon receiving a logout request if the backend has not confirmed revocation. You can separately record `logout requested` and `session revocation result`.

### Server-side events

Browser telemetry can supplement UX visibility, but it should not be the sole source for security audits. Client-side events can be forged, lost when a browser closes, or blocked by extensions/networks. Critical decisions must be recorded by a server-side authority.

## 8. Outcomes, reason codes, and dependency errors

Outcomes must describe results in business/domain semantics. Reason codes should be stable and independent of exception messages or display languages.

### Suggested outcomes

- `success`: action completed.
- `failure`: authentication did not succeed.
- `denied`: rejected by policy.
- `challenged`: additional proof required.
- `expired`: transaction or credential expired.
- `cancelled`: cancelled by user or operator.
- `unavailable`: dependency unavailable.
- `pending`: no final result yet.

### Distinguishing credential failure from dependency failure

An incorrect password is not a database timeout. Merging both into `invalid_credential` causes detection to misinterpret the signal and may lead operators to lock accounts by mistake.

Reason codes can include:

- `invalid_credential`
- `account_disabled`
- `account_suspended`
- `mfa_required`
- `mfa_denied`
- `challenge_expired`
- `rate_limited`
- `issuer_untrusted`
- `audience_mismatch`
- `signature_invalid`
- `session_revoked`
- `dependency_unavailable`
- `policy_denied`
- `internal_error`

Do not put exception stack traces, raw SQL errors, or token contents into reason codes. Technical details should be stored in redacted operational logs with appropriate access controls.

## 9. Time, ordering, and correlation

Investigating an authentication sequence requires knowing the relative order of events across multiple services.

### Timestamps

- Use UTC and a uniform timestamp format.
- Distinguish `occurred_at` from `observed_at`.
- Synchronize clocks using a trusted time synchronization source.
- Record clock skew if it exceeds thresholds.
- Do not infer absolute ordering solely from timestamps of machines with skewed clocks.

### Event ordering

An event emitted by service A, routed through a broker, may arrive at the SIEM after an event from service B. Arrival order is not necessarily occurrence order.

You can use:

- An event sequence per aggregate/session/account.
- Event version or state version.
- `occurred_at` and `observed_at`.
- A correlation/interaction ID.
- A causation ID to represent which event triggered which event.

Do not require global ordering if the system has no mechanism to guarantee it. Ordering within an account, session, or transaction scope is usually sufficient.

### Correlation

A single login flow can emit events at the Gateway, IdP, RP, and Session Service. A correlation ID links them without passing session cookies or tokens into logs.

- Generate the correlation ID at a trusted boundary.
- Preserve it across downstream hops according to propagation policy.
- Do not allow clients to arbitrarily choose values that could cause collisions or log injection.
- Parent/cause references may be stored when creating new events.
- Redact identifiers if they can directly link to individuals beyond the necessary scope.

## 10. Reliable event delivery and transactional outbox

If an application commits a session change to the database but event publishing fails, the audit trail may miss an event. If an event is published before commit and the transaction rolls back, logs record an action that never happened.

### Transactional outbox

The outbox stores the event in the same transaction as the business state change. A separate publisher reads the outbox, sends the event to the broker, and then marks it as published.

~~~mermaid
flowchart TD
    R["Authentication request"] --> T["Database transaction"]
    T --> S["Update session / account state"]
    T --> O["Insert outbox event"]
    S --> C["Commit transaction"]
    O --> C
    C --> P["Outbox publisher"]
    P --> B["Message broker"]
    B --> L["Log / audit pipeline"]
    L --> SIEM["SIEM / detection"]
~~~

### Why is it useful?

- State changes and event records are committed together.
- The publisher can retry when the broker is unavailable.
- Consumers can deduplicate by `event_id`.
- Events are not lost due to transient network failures after commit.

### At-least-once delivery and duplicates

The outbox publisher may resend an event if the broker received the message but the publisher did not record the acknowledgement. Therefore, consumers should be idempotent and deduplicate by `event_id`.

Do not assume end-to-end exactly-once delivery. Designs must tolerate duplicate delivery and ensure consumer side effects are not unintentionally repeated.

## 11. Protecting the event collection pipeline

Events may traverse collectors, queues, brokers, stream processors, data lakes, and SIEMs. Each hop is a trust boundary.

### Controls

- Producer authentication via workload identity or mTLS.
- Broker ACLs scoped by topic/tenant/event family.
- TLS for transport.
- Schema registry or schema validation.
- Size limits and rate limits to defend against event floods.
- Dead-letter queues for invalid messages.
- Retries with backoff and upper bounds.
- Dedicated consumer identities.
- Separation of publish, consume, query, and administer permissions.
- Monitoring queue lag, drop rate, and delivery delay.

### Do not trust a payload merely because the broker received it

A producer could be compromised or accidentally have permission to publish to the wrong topic. Consumers must validate producer identity, schema, tenant, and event type against policy. For critical audit events, an additional signature or integrity envelope may be required.

### Multi-tenant pipelines

Do not allow tenant A to read tenant B's events. Tenant context must be determined by a trusted producer and verified at ingestion. Do not rely on a `tenant_id` in the payload as the sole security boundary if the producer is unauthenticated.

## 12. Integrity and tamper resistance for audit events

Audit records are valuable only when those subject to audit cannot silently alter history.

### Protection layers

- Append-only write path for the audit store.
- Separation of delete/modify permissions from event write permissions.
- Immutable/WORM storage where retention requires it.
- Encryption at rest and key management.
- Hash chains or signed batches to detect tampering.
- Trusted timestamps or external anchoring when needed.
- Backups and restore verification.
- Auditing all access, export, retention, and policy change actions.

### Illustrative hash chain

~~~text
H0 = initial_anchor
H1 = HASH(H0 || canonical_event_1)
H2 = HASH(H1 || canonical_event_2)
H3 = HASH(H2 || canonical_event_3)
...
~~~

If an event mid-chain is modified, subsequent hashes no longer match. However, a standalone hash chain does not stop an attacker with full privileges over both the data and the anchor from recomputing the entire chain. Keys/anchors must be protected independently, privileges separated, and checkpoints stored in another trusted location.

### Do not conflate integrity with confidentiality

Signatures/hashes detect tampering but do not conceal data. The audit store still requires encryption, access control, minimization, and retention.

## 13. Protecting sensitive data and privacy

Authentication events often contain information linkable to individuals or credentials. Logging excessive data increases the impact of a log breach.

### Do not log directly

- Passwords, password reset tokens, or OTPs.
- TOTP seeds, recovery codes, and private keys.
- Intact session cookies, refresh tokens, or access tokens.
- Authorization codes and PKCE verifiers.
- Full SAML assertions/OIDC tokens unless specifically required and specially protected.
- Secret manager responses or JDBC passwords.
- Request body contents containing credentials.
- Screenshots containing secrets or recovery material.

### Data requiring consideration

- Email, username, and phone number.
- IP address and geolocation.
- User agent/device fingerprint.
- Tenant membership and roles.
- Authentication history.
- Risk scores and behavioral signals.

These fields may constitute personal data. They require clear processing purpose, access policies, retention, and appropriate pseudonymization.

### Pseudonymization

Instead of logging raw email addresses, you can use an internal subject reference or an HMAC-based pseudonym with a separately managed key. Unkeyed hashes of emails/phones are vulnerable to dictionary attacks due to their small value space.

Pseudonymization is not anonymization. If the organization can still link references back to users, the data must still be protected under policy.

### Multi-layer redaction

- Redact in the application logger.
- Redact at the gateway/proxy.
- Redact in tracing instrumentation.
- Redact in error reporters.
- Inspect message broker/dead-letter payloads.
- Redact during exports and ticket sharing.
- Scan logs periodically to detect secret leakage.

Do not rely on a single end-of-pipeline regex to catch every type of secret; it is best not to put secrets into events in the first place.

## 14. Retention, access control, and data lifecycle

Do not retain every event forever. Retention depends on purpose, risk level, legal requirements, and investigative needs.

### Storage tiers

- Hot storage: recent data for fast alerting and investigation.
- Warm storage: data requiring periodic querying.
- Archive: audit records needing longer retention with infrequent access.
- Expired/deleted: past retention or subject to policy-driven disposal.

### Access control

- SOC has query permissions for detection.
- Auditors have scoped read access.
- Application operators do not have blanket read access to all user events by default.
- Developers only access data with reduced sensitivity in required environments.
- Exports/downloads require auditing and approval per policy.
- Retention administration privileges are separated from investigation privileges.

### Retention policies should specify

- Event types and purpose.
- Retention duration in hot/warm/archive tiers.
- Who is authorized to read and export.
- Legal hold procedures where applicable.
- How secure deletion is performed upon expiry.
- Whether backups/replicas follow the same lifecycle schedule.
- How subject deletion and legal requests are handled.

Do not apply a single blanket retention period across all data when sensitivity and compliance obligations differ.

## 15. Detection: from events to anomaly signals

Events are raw inputs. Detection rules combine multiple events and context to spot potentially dangerous behavior.

### Selected detection use cases

| Signal | Events to Correlate | Suggested Action |
| --- | --- | --- |
| Brute force | Multiple login failures for a single account/source. | Throttle, challenge, alert. |
| Password spraying | One source trying a few passwords across many accounts. | Rate limit per source/tenant and investigate. |
| Credential stuffing | Multiple accounts showing failures then successes from the same automation pattern. | Risk step-up, block source, and check accounts. |
| MFA fatigue | Multiple push challenges denied or timed out. | Temporarily block push, warn user. |
| Impossible travel | Successful login from an unusually distant location within a short interval. | Risk evaluation; do not conclude from IP alone. |
| Session theft | Session used from a different context or after revocation. | Revoke session and investigate. |
| Recovery abuse | Unusual resets, recovery attempts, or email/phone changes. | Hold, step-up, and human review. |
| New authenticator | New passkey/MFA added after a risky login. | Notify, step-up, and review. |
| Privilege change | Admin modifies role/MFA/federation policy. | Audit alert and approval review. |
| Token misuse | Wrong audience, unusual client, token refresh anomaly. | Deny, revoke grant, or disable client. |
| Workload compromise | New service identity calling many APIs outside baseline. | Revoke workload identity and contain. |

### Detection is not a definitive conclusion

IPs can change due to VPNs, mobile networks, or NAT. Device fingerprints can be unstable. A login from a distant location does not by itself prove account takeover. Detection should combine multiple signals, confidence, asset criticality, and policy.

## 16. Correlation across IdP, RP, gateway, and session service

A single login flow can produce multiple events:

1. Gateway receives the request.
2. RP creates an OIDC authorization transaction.
3. IdP verifies the password/passkey.
4. MFA provider handles the challenge.
5. IdP issues the authorization response.
6. RP validates the callback.
7. Session service creates the session.
8. API receives the first request.

Without correlation, investigators see only disconnected fragments.

### Correlation strategy

- Use `interaction_id` for a single authentication flow.
- Use `trace_id` for distributed request tracing.
- Use a distinct `event_id` for each event.
- Use a pseudonymized `session_ref` for session-bound events.
- Use a stable account reference within an internal namespace.
- Use `causation_id` to link an event triggered by a prior event.
- Do not use tokens, cookies, or raw authorization codes as IDs.

### Example timeline

~~~text
09:15:00.010  login.initiated          interaction=I-91
09:15:00.120  password.verified        interaction=I-91 outcome=success
09:15:00.180  mfa.challenge_created    interaction=I-91
09:15:06.410  mfa.approved             interaction=I-91
09:15:06.600  oidc.callback_accepted   interaction=I-91
09:15:06.720  session.created          interaction=I-91
09:16:02.050  session.used             session_ref=S-21
~~~

This illustrative timeline shows ordering and intervals. Event collectors must still handle clock skew and late arrivals.

## 17. Alert design and SOC operations

Good alerts help recipients understand what happened and what action is appropriate.

### Alert components

- Alert ID and rule/version.
- Severity and confidence.
- Protected principal/tenant reference.
- Related event references.
- Time window.
- Detection rationale.
- Suggested triage steps.
- Owner/on-call and escalation path.
- Status: `new`, `acknowledged`, `investigating`, `contained`, `closed`.

### Avoiding alert fatigue

- Group events belonging to the same incident.
- Suppress duplicate alerts with a TTL.
- Distinguish single signals from multi-signal patterns.
- Use thresholds based on tenant/service baselines.
- Track false positives and false negatives.
- Assign rule owners and conduct periodic reviews.
- Do not send raw credentials or excessive PII to chat/notification channels.

### Severity

Severity depends on exploitability, account privileges, data sensitivity, and impact. Multiple login failures on a regular account may be Medium; an admin account with an unusual login accompanied by an MFA change may be High/Critical depending on context.

## 18. Metrics and SLOs for authentication

Metrics indicate whether the system is operating properly and reliably. They do not replace audit events.

### Suggested metrics

- Login success/failure rate.
- MFA challenge success/denial/expiry rate.
- Passkey authentication success rate.
- Token issuance and introspection latency.
- Session creation/revocation latency.
- Password reset/recovery completion rate.
- IdP dependency error rate.
- Event publish failure and outbox backlog.
- Event ingestion lag and dropped event count.
- Queue depth, consumer lag, and dead-letter count.
- Audit storage write latency.
- Detection-to-alert latency.

### Cardinality

Do not attach email, username, session ID, or token ID as metric labels. Unbounded label counts overload metrics systems and can leak personal data. Use low-cardinality labels such as `event_type`, `outcome`, `auth_method`, `environment`, and `service`.

### SLOs

SLOs can define latency for login, availability of the token endpoint, percentage of critical events recorded within a time bound, and time to generate alerts. Set SLOs based on product requirements and threat models; do not treat an arbitrary number as a universal standard.

## 19. Java: defining structured events

Java applications should use explicit schemas/types instead of free-form log string concatenation.

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.UUID;

public record AuthenticationEvent(
        String eventId,
        String eventType,
        int eventVersion,
        Instant occurredAt,
        String producer,
        String actorRef,
        String subjectRef,
        String tenantRef,
        String outcome,
        String reasonCode,
        String authMethod,
        String correlationId,
        String policyVersion,
        Map<String, String> safeAttributes
) {
    public static AuthenticationEvent loginFailure(
            String actorRef,
            String tenantRef,
            String correlationId,
            String reasonCode
    ) {
        return new AuthenticationEvent(
                UUID.randomUUID().toString(),
                "authentication.login.failed",
                1,
                Instant.now(),
                "identity-api",
                actorRef,
                actorRef,
                tenantRef,
                "failure",
                reasonCode,
                "password",
                correlationId,
                "login-policy-12",
                Map.of()
        );
    }
}
~~~

This is an illustrative record. Production requires schema validation, field constraints, event versioning, producer identity, redaction, and preventing callers from arbitrarily setting actor/subject. `Instant.now()` uses the system clock; environments require time synchronization and collectors can add `observed_at`.

### Do not serialize credentials into events

Do not pass `Authentication` objects, HTTP requests, headers, or DTOs containing passwords/tokens into serializers. Create a dedicated event DTO with an allowlist of fields. This reduces the risk of accidentally logging secrets as application models evolve.

## 20. Java: illustrative transactional outbox

When authentication state and events must remain consistent, events can be written to an outbox in the same transaction.

~~~sql
CREATE TABLE authentication_outbox (
    event_id VARCHAR(100) PRIMARY KEY,
    event_type VARCHAR(200) NOT NULL,
    event_version INTEGER NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    payload JSON NOT NULL,
    published_at TIMESTAMP NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
~~~

The SQL schema must be adapted to the DBMS; JSON types, indexes, locking, and cleanup strategies vary by engine.

### Processing flow

~~~java
@Transactional
public void revokeSession(String sessionRef, String actorRef) {
    sessionRepository.markRevoked(sessionRef);

    AuthenticationEvent event = eventFactory.sessionRevoked(
            sessionRef,
            actorRef
    );

    outboxRepository.insert(event);
}
~~~

A separate publisher reads unpublished events, sends them to the broker, and updates `published_at`. Crashes between publishing and updating must be handled: events may be re-sent, so consumers deduplicate by `event_id`.

Do not send an event to the broker before the transaction commits if the event asserts that a state change has completed.

## 21. Schema evolution and interoperability

Event schemas evolve over time as new authentication methods or fields are added. Without version management, older consumers may misparse or drop critical data.

### Principles

- Include `event_version` or schema version.
- Make changes backward-compatible when possible.
- New fields should be optional or have clear default semantics.
- Do not change the meaning of an existing field while keeping the same version.
- Do not reuse an old event type for a different action.
- Consumers ignore unknown fields safely according to policy.
- Breaking changes require a new version and a migration plan.
- Schema registries/contract tests keep producers and consumers aligned.

Schemas/standards such as Open Cybersecurity Schema Framework (OCSF), Elastic Common Schema (ECS), or OpenTelemetry Logs can be referenced for mapping and interoperability. It is not necessary to force every system to adopt an external schema verbatim; what matters is defining a canonical event model and documented mappings.

## 22. Failure modes and resilience

The event pipeline can fail independently of the authentication path. You must determine which events must be persisted synchronously and which can be sent asynchronously.

### Failure scenarios

- Broker unavailable.
- Outbox publisher stops.
- Collector loses connectivity.
- Queue full.
- Schema registry unavailable.
- Consumer fails to parse an event.
- Clock skew.
- Late or duplicate events.
- Storage out of space.
- Producer signing key or certificate revoked.

### Policies

- For audit-critical state changes, prefer a transactional outbox or durable local queue.
- For debug telemetry, controlled dropping is acceptable, but drop metrics must be emitted.
- Do not make the login path unavailable just because a metrics backend fails.
- Do not silently drop mandatory audit events.
- Implement backpressure, bounded retries, dead-letter queues, and controlled replay tools.
- When the audit store is unavailable, decide between fail-closed or local queuing based on risk level and compliance requirements.
- Monitor backlog and recovery time.

Event loss must be distinguished from authentication failure. Users should not receive login errors just because a metrics dashboard is unreachable; however, a privileged action may have to wait if mandatory auditing cannot be durably recorded.

## 23. Incident response based on authentication events

Events help reconstruct timelines and determine blast radius. Runbooks must turn detections into verifiable actions.

### Process

1. **Triage:** identify the alert, principal, tenant, event family, and time window.
2. **Correlate:** connect events from IdP, RP, gateway, session store, token service, and resource APIs.
3. **Validate:** verify event source, producer identity, integrity, and potential false positives.
4. **Scope:** identify affected accounts, sessions, tokens, authenticators, workloads, and data.
5. **Contain:** revoke sessions/tokens/grants, or suspend accounts or workload identities per policy.
6. **Preserve evidence:** preserve audit logs, event references, and chain of custody.
7. **Recover:** reset credentials, re-enroll authenticators, or recover accounts via trusted channels.
8. **Review:** look for changes to recovery, privileges, federation, API keys, and accessed data.
9. **Improve:** update detections, policies, tests, and runbooks.
10. **Close:** record decisions, owner, containment time, and residual risk.

### Priority events when investigating account takeover

- Login success after a series of failures.
- MFA denied/push fatigue prior to login success.
- New passkey or authenticator.
- Recovery email/phone changed.
- New session from an unusual context.
- Unusual token refresh or OAuth consent.
- Role/tenant membership changed.
- Session revoked yet requests continue to be accepted.
- Data export or API access after the suspected compromise time.

## 24. Practical example: Learning Platform

The Learning Platform uses a school IdP, Learning Portal, Enrollment API, Session Service, and Security Event Pipeline.

### Normal login flow

1. Portal initiates a login transaction and records `login.initiated`.
2. IdP verifies the password or passkey.
3. MFA service issues a challenge and records the outcome.
4. IdP returns the authentication result to Portal.
5. Portal verifies issuer, state, nonce, and token.
6. Session Service creates the session and records `session.created`.
7. Portal records login success with a shared interaction ID.
8. The event pipeline delivers events to the SIEM and dashboard.

### Detecting suspicious behavior

An account shows multiple password failures from multiple network sources, followed by a login success and adding a new passkey. Detection combines the failure pattern, success, source change, and authenticator enrollment. SOC receives an alert with event references, revokes sessions per policy, and contacts the user via a trusted channel.

### Investigation

Investigators query the interaction ID to connect IdP, MFA, Portal, and Session Service. Audits show login success followed an MFA approval; the subsequent event shows a passkey was added. The system checks the enrollment event's actor, source device, and whether the user completed step-up before modifying the authenticator.

### A lost event

If the broker goes down after the session is created, the outbox durably retains the event and the publisher retries when the broker recovers. The dashboard reflects ingestion lag; no event is lost merely because a consumer was temporarily offline.

## 25. Testing authentication events and the audit pipeline

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Login success | Log in with valid test fixtures. | Success event emitted with producer, actor, method, and correlation. |
| Login failure | Use invalid test credentials. | Failure event emitted; no password in payload. |
| Account disabled | Log in to a disabled account. | Outcome/reason matches policy, no session created. |
| MFA denied | Deny a test challenge. | Denied event linked to the right interaction. |
| MFA replay | Resend an already-used challenge/response in the lab. | Rejected; event reflects replay/invalid state. |
| Passkey enrollment | Register a test passkey. | Registration event with actor/subject and protected credential reference. |
| Passkey removal | Remove an authenticator. | Removal event with accurate actor. |
| OIDC callback | Complete a test flow. | Event reflects issuer/client and result; no token/code included. |
| SAML rejection | Send an assertion with wrong audience in the lab. | Rejection event with standardized reason code. |
| Session rotation | Log in and verify session ID changes. | `session.created`/`rotated` event emitted, cookie not logged. |
| Logout/revoke | Revoke a session. | Success event emitted only after state commit; old session rejected. |
| Recovery | Complete reset with a fixture token. | `requested`/`completed` events emitted; token absent. |
| Admin policy change | Change MFA policy using a test admin. | Audit records actor, target, policy version, and approval if required. |
| Actor spoofing | Send a forged actor header from the client. | Event derives actor from trusted context, not arbitrary headers. |
| Duplicate delivery | Send the same `event_id` twice. | Consumer deduplicates or processes idempotently. |
| Out-of-order | Send an older-version event after a newer event. | Consumer does not overwrite newer state. |
| Clock skew | Simulate a node with clock drift. | `occurred_at`/`observed_at` distinguished; skew alerted. |
| Broker outage | Disconnect broker after transaction. | Outbox retains event and retries; no audit-critical event lost. |
| Publisher crash | Crash after publishing before acknowledgement. | Duplicate is handled safely. |
| Schema mismatch | Send an unsupported event version. | Rejected/quarantined or handled compatibly per policy. |
| Secret redaction | Scan payloads/logs/traces. | No password, OTP, token, cookie, or private key present. |
| PII minimization | Inspect email/IP/device fields. | Only necessary fields stored, with pseudonymization/retention. |
| Tamper detection | Modify a copy of an audit record in a test store. | Integrity control detects the modification. |
| Access control | User without permission queries another tenant's audits. | Query/export denied and audited. |
| Retention | Run lifecycle policy on old fixtures. | Expired data handled per policy and across backups. |
| Event flood | Generate a burst within lab limits. | Rate limit/backpressure engages; drops/lag measured. |
| Detection rule | Emit a test failure-then-success sequence. | Alert generated with rationale and event references. |
| Alert deduplication | Replay the same pattern within the window. | Alert grouped/suppressed per rule. |
| Incident drill | Simulate session compromise. | SOC correlates, revokes, and preserves evidence per runbook. |
| Multi-tenant isolation | Query events of another tenant. | No unauthorized access outside permissions. |

## 26. Implementation checklist

- [ ] Taxonomy exists for login, MFA, passkey, federation, token, session, recovery, and admin events.
- [ ] Every event includes an event ID, type/version, timestamp, producer, actor/subject, and appropriate outcome.
- [ ] Actor, subject, producer, and source are distinguished.
- [ ] Events are emitted from authoritative components after the actual result is known.
- [ ] Identity is never taken from self-asserted client headers or payloads.
- [ ] Correlation IDs/trace IDs propagate across hops without using tokens/cookies as identifiers.
- [ ] UTC timestamps, `occurred_at`, and `observed_at` are distinguished.
- [ ] Ordering, duplicates, and late events are handled according to policy.
- [ ] Audit-critical events use an outbox/durable delivery or equivalent mechanism.
- [ ] Producers/consumers are authenticated; broker ACLs and tenant isolation are configured.
- [ ] Schema validation, versioning, and compatibility tests are maintained.
- [ ] Passwords, OTPs, recovery codes, tokens, cookies, authorization codes, and private keys are never logged.
- [ ] PII is minimized, pseudonymized, and governed by a retention policy.
- [ ] The audit store has append-only/integrity protections and backups.
- [ ] Audit query/export/delete permissions are separated and logged.
- [ ] Detections cover brute force, stuffing, MFA fatigue, recovery abuse, and session anomalies.
- [ ] Alerts include severity, confidence, event references, owner, and triage steps.
- [ ] Metrics avoid high-cardinality identifiers and contain no unnecessary PII.
- [ ] SLOs exist for event delivery/ingestion lag and alert latency.
- [ ] Runbooks exist for broker, collector, storage, or signing key failures.
- [ ] Tests cover outages, duplicates, out-of-order events, clock skew, tampering, and redaction.
- [ ] Periodic reviews exist for detection rules, false positives, and retention.

## 27. Self-check

**Question 1.** What is an authentication event?

**Answer:** It is a structured record describing an action or outcome related to authentication, credentials, MFA, sessions, recovery, or the identity lifecycle.

**Question 2.** How does an authentication event differ from a metric?

**Answer:** An event describes a specific occurrence with actor, outcome, and context; a metric aggregates counts/rates to track trends and SLOs.

**Question 3.** How do actor and subject differ?

**Answer:** The actor performs the action; the subject is the account/principal acted upon or represented. For example, an operator is the actor when resetting an authenticator for a learner, who is the subject.

**Question 4.** Why should access tokens or session cookies never be logged in events?

**Answer:** They are bearer credentials. Anyone obtaining the logs could use them to access the system; events only need protected references or minimal metadata.

**Question 5.** How does `occurred_at` differ from `observed_at`?

**Answer:** `occurred_at` is when the source reports the action happened; `observed_at` is when the collector receives the event. The difference helps measure pipeline lag and handle late-arriving events.

**Question 6.** What problem does the transactional outbox solve?

**Answer:** It records state changes and events in the same transaction, after which a publisher retries sending the event. This reduces the risk of committed state changes losing their audit events.

**Question 7.** Why must consumers handle duplicate events?

**Answer:** At-least-once delivery may re-send events when a publisher does not receive an acknowledgement. Consumers must deduplicate or remain idempotent by event ID.

**Question 8.** Does a hash chain by itself prevent all tampering with audit logs?

**Answer:** No. A hash chain detects tampering, but the anchor/key must be protected independently; an attacker controlling both the data and the anchor can recompute the chain.

**Question 9.** Why should email or session IDs not be used as metric labels?

**Answer:** They create high cardinality, increase costs, and can leak personal data or credential references. Use low-cardinality, aggregated labels.

**Question 10.** Does a sequence of login failures followed by a success prove account takeover?

**Answer:** No. It is a signal requiring correlation with source, MFA, session, authenticator changes, and post-login behavior. Detections generate alerts for investigation rather than concluding takeover from a single pattern alone.

## Key Takeaways

**Authentication events** provide a structured trail of how identities are verified, credentials modified, sessions created/revoked, and policies enforced. Events require stable taxonomies and schemas, clear actor/subject/producer roles, reliable timestamps/correlation, and emission from authoritative components.

A sound pipeline must authenticate producers, guarantee delivery and handle duplicates/out-of-order events, protect integrity, restrict access, and retain data under appropriate retention policies. Never log passwords, OTPs, tokens, cookies, recovery codes, or private keys; keep only minimal context for detection and investigation. Combine events with metrics, traces, detection rules, and incident runbooks to turn observability data into security action. **Auditing is valuable when events are accurate, complete, sourced reliably, protected, and traceable without exposing credentials.**
