# Logging review (Reviewing logging for authentication systems)

> **Chapter:** Security review  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — learn identity authentication principles from credentials, passwords, MFA, passkeys, and certificates through tokens, sessions, identity linking, and account recovery. Learners master modeling trust boundaries, preventing phishing, replay, and login abuse, and designing secure authentication flows.
>
> **Focus:** Evaluating logging design and operations in authentication systems; verifying log sources, coverage, semantics, identity context, correlation, secret/PII protection, integrity, pipelines, access control, and retention; ensuring logs support detection, investigation, and auditing without becoming a credential leak vector.

## Learning Objectives

After this lesson, learners can:

1. Explain the goals of logging review and distinguish application logs, security events, audit records, metrics, and traces.
2. Inventory log sources across password, MFA, passkey, federation, token, session, recovery, and workload authentication.
3. Evaluate log coverage and semantic quality for each authentication flow.
4. Verify whether actor, subject, tenant, client, source, outcome, and reason codes are trustworthy.
5. Detect passwords, OTPs, tokens, cookies, private keys, and PII written to logs.
6. Assess log injection, redaction, structured logging, timestamps, and correlation.
7. Review collection, transport, storage, integrity, access control, and retention pipelines.
8. Determine whether logs provide sufficient context to detect credential stuffing, MFA fatigue, session abuse, and account takeover.
9. Verify incident traceability across IdPs, RPs, gateways, session services, and downstream APIs.
10. Write review findings with evidence, risk, owners, and remediations; design post-fix verification tests.

## 1. What is a logging review?

**Logging review** is the systematic assessment of how applications and platforms generate, transmit, process, store, protect, and consume logs.

In authentication systems, logging review answers:

- Are critical authentication actions recorded?
- Do logs clearly state actor, subject, method, outcome, and reason?
- Are log sources authoritative components?
- Are credentials or personal data logged excessively?
- Can a login flow be correlated across multiple services?
- Can logs be altered, deleted, or accessed without authorization?
- Does the pipeline drop events when brokers or storage fail?
- Does the SOC have enough context to investigate and respond?
- Are logs retained for the proper duration and deleted per policy?

Logging review is not just checking a few log lines in source code. It evaluates the entire lifecycle from generation to consumers and how the organization relies on that data for security operations.

### Why Logging Matters for Authentication

A system may reject an incorrect password, yet without logging reason codes, rate-limit decisions, or source context, distinguishing user typos from brute force becomes difficult. A session may be revoked, yet without logging the outcome and API propagation, one cannot prove backends rejected the old session.

Good logging enables:

- Detecting credential attacks and anomalous behavior.
- Investigating account takeovers, session theft, and recovery abuse.
- Verifying policy enforcement.
- Measuring the health of IdPs, token services, and session stores.
- Spotting misconfigurations and operational errors.
- Scoping impact when credentials leak.
- Supporting audits and post-incident reviews.

Poor logging creates two opposite failures: missing data that blinds detection, or excessive logging that leaks credentials and PII.

## 2. Distinguishing Application Logs, Security Events, Audit Records, Metrics, and Traces

Different telemetry types may traverse the same platform, yet their purposes and requirements differ.

| Type | Purpose | Examples | Review Focus |
| --- | --- | --- | --- |
| **Application log** | Debugging and operating applications. | Database timeout, invalid configuration. | Log level, context, secret leakage. |
| **Security event** | Describing security-relevant actions/outcomes. | Login failed, MFA denied. | Schema, source, outcome, correlation. |
| **Audit record** | Evidence of actions/decisions requiring accountability. | Admin removed MFA from an account. | Provenance, integrity, retention, access. |
| **Metric** | Measuring counts/rates/trends. | Login failure rate. | Cardinality, aggregation, privacy. |
| **Trace/span** | Following a request across services. | Login flow across gateway and IdP. | Trace propagation, sampling, sensitive attributes. |

A security event may be emitted to an application log backend; an audit record may be exported as an event; metrics may be derived from logs. However, never assume debug logs satisfy audit requirements or that trace sampling preserves all required evidence.

### Example

When a user login fails:

- Application log records an authentication dependency timeout.
- Security event records a login failure with a reason code.
- Audit record captures the deny decision if policy requires.
- Metric increments the `login_failure` counter.
- Trace links the Gateway, Authentication API, and Credential Store.

Each artifact answers a different question. The review must identify the authoritative source for each piece of information.

## 3. Review Scope and Objectives

Before inspecting logs, clearly define the systems, flows, and risks to evaluate.

### Scope

- Environments: local, test, staging, production.
- Identity providers and relying parties.
- Web, mobile, API, and service-to-service authentication.
- Passwords, MFA, passkeys, certificates, API keys, and tokens.
- Session creation, refresh, logout, and revocation.
- Account linking, recovery, and lifecycle.
- Gateways, service meshes, message brokers, and downstream APIs.
- SIEM, log platforms, archives, and alerting.

### Review Objectives

- **Coverage:** are critical actions recorded?
- **Accuracy:** do logs reflect what actually occurred?
- **Context:** are actor, subject, tenant, method, and outcome clear?
- **Confidentiality:** are secrets and PII protected?
- **Integrity:** can logs be modified or deleted?
- **Availability:** are logs accessible when needed?
- **Correlation:** can hops be linked together?
- **Actionability:** can the SOC detect and respond using these logs?
- **Governance:** are access, retention, and ownership clear?

### Prioritization Criteria

Prioritize high-impact flows: admin authentication, recovery, MFA removal, token issuance, federation trust changes, session revocation, and workload credentials. Every debug statement does not need the same level of scrutiny.

## 4. Log Source Inventory and Data Flow

The first step is listing where logs originate and where they travel.

~~~mermaid
flowchart LR
    B["Browser / mobile"] --> G["Gateway / edge"]
    G --> RP["Web RP / API"]
    RP --> IDP["IdP / Authentication service"]
    IDP --> C["Credential / MFA provider"]
    RP --> S["Session / token service"]
    S --> API["Downstream API"]
    G --> P["Log pipeline"]
    RP --> P
    IDP --> P
    C --> P
    S --> P
    API --> P
    P --> SIEM["SIEM / log platform"]
    SIEM --> SOC["SOC / investigation"]
~~~

### Inventory Fields

| Component | Logs to Inspect | Owner |
| --- | --- | --- |
| Browser/mobile | Client errors and sanitized flow telemetry. | Client team. |
| Gateway | Request ID, route, auth result, upstream status. | Platform/edge. |
| IdP | Authentication, MFA, federation, policy decisions. | Identity team. |
| Credential store | Verification results, lock/rate-limit decisions; never log secrets. | Identity/data team. |
| Passkey/WebAuthn RP | Registration/authentication results and validation reasons. | Application/identity team. |
| Token service | Issue, refresh, revoke, introspection outcomes. | Authorization team. |
| Session service | Create, rotate, expire, revoke, and propagation. | Session/platform team. |
| API/resource server | Token validation and authorization outcomes. | Service owner. |
| Secret manager/CA | Secret access, certificate issue/renew/revoke. | Platform/security. |
| SIEM/log store | Ingestion, normalization, query, export, and retention. | Security operations. |

### Data Flow

For each source, determine whether logs are sent directly or via agents/collectors, whether queues exist, where redaction occurs, where enrichment happens, where logs are stored, and who can query them. Mark trust boundaries, credentials used across hops, and points where events may be dropped or duplicated.

Do not read configuration files or repositories outside the approved scope during a review; the inventory can be built from architectures and owner-provided artifacts.

## 5. Coverage Across the Authentication Lifecycle

The review must map business steps to corresponding events/logs.

| Flow | Actions Requiring Logs |
| --- | --- |
| Account lifecycle | Create, activate, suspend, restore, deprovision. |
| Password | Login attempts, verification results, change/reset, blocklist denials, locks/throttles. |
| MFA | Enrollment, challenge create/deliver/approve/deny/expire, removal/recovery. |
| Passkey | Registration, assertion validation, credential add/remove/revoke. |
| Certificate | Issue, renew, validation failures, revocation, trust updates. |
| Federation | Authorization requests, callback results, issuer/audience/signature/state validation. |
| Token | Issue, refresh, introspection, grant changes, revocation, reuse detection. |
| Session | Create, rotate, renew, timeout, logout, revocation, and downstream denies. |
| Recovery | Request, verification, approval, completion, channel changes. |
| Workload | Identity issuance, attestation, client authentication, rotation, deprovision. |
| Administration | Policy, role, issuer, key, and trust configuration changes. |

### Coverage Is More Than Event Presence

An event may exist yet lack enough detail to be actionable. For instance, a log stating “login failed” without method, reason category, or tenant reference may not help separate a password attack from an IdP outage.

Evaluate coverage on both event presence and context completeness.

## 6. Semantic Quality and Structured Logging

Logs need a consistent structure so machines can parse them and humans can understand them.

### Suggested Fields

- `timestamp` and timezone.
- Severity/log level.
- Service, environment, and version.
- `event_type` or action.
- `actor_ref` and `subject_ref`.
- `tenant_ref`.
- `auth_method`.
- `outcome` and `reason_code`.
- `request_id`/`correlation_id`/`trace_id`.
- Source reference per privacy policy.
- `policy_version`.
- Duration and dependency status when relevant.

### Structured Logging

Prefer JSON or equivalent schemas over string concatenation lacking field boundaries.

~~~json
{
  "timestamp": "2026-11-22T11:02:14.420Z",
  "level": "WARN",
  "service": "identity-api",
  "environment": "production",
  "event_type": "authentication.login.failed",
  "actor_ref": "subject-ref-42",
  "tenant_ref": "tenant-ref-8",
  "auth_method": "password",
  "outcome": "failure",
  "reason_code": "invalid_credential",
  "correlation_id": "corr-2a91",
  "policy_version": "login-policy-12"
}
~~~

This example omits raw passwords, tokens, cookies, or emails. Field names and vocabularies must be consistent between producers and consumers.

### Messages Do Not Replace Fields

A message like “Login failed for user” is insufficient if subject, reason, source, and outcome reside only inside free text. Keep messages concise for human readability; use dedicated fields for querying and detection.

## 7. Identity Context: Actor, Subject, Client, and Tenant

A logging review must verify that the system properly distinguishes principals.

- **Actor:** principal performing the action.
- **Subject:** account being authenticated or acted upon.
- **Client/workload:** application/service sending the request.
- **Issuer:** party issuing the identity assertion/token.
- **Tenant:** organizational scope.
- **Producer:** service emitting the log.
- **Source:** browser, device, or network context.

### Example

A helpdesk operator resets an authenticator for a learner:

- Actor is the operator.
- Subject is the learner.
- Client is the Staff Console.
- Producer is the Identity Administration API.
- Tenant is the school owning the account.
- Target is the authenticator reference.

If logs record only the learner's `user_id`, reviewers cannot tell who performed the change.

### Trust

Never take actor or tenant from client-sent request bodies or headers. Identity context must come from verified tokens/sessions/certificates or from a gateway with proper trust relationships and integrity.

## 8. Outcomes, Reason Codes, and Dependency Errors

Logs must distinguish authentication failures from infrastructure failures.

### Suggested Outcomes

- `success`
- `failure`
- `denied`
- `challenged`
- `expired`
- `cancelled`
- `unavailable`
- `pending`

### Suggested Reason Codes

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
- `dependency_timeout`
- `dependency_unavailable`
- `policy_denied`
- `internal_error`

### Why Distinguish Them?

If a database timeout is logged as `invalid_credential`, detection rules may fire false brute-force alerts and dashboards will misrepresent login health. If a policy denial is logged as an internal error, teams may miss legitimate policy blocks or misconfigurations.

Reason codes should be stable; never use raw exception messages or stack traces as primary classification values.

## 9. Log Levels and Severity

Log levels require consistent conventions.

| Level | Suggested Use | Example |
| --- | --- | --- |
| `TRACE` | Very low-level detail, enabled only temporarily. | Redacted internal flow diagnostics. |
| `DEBUG` | Controlled development/investigation debugging. | Policy branch or dependency timing. |
| `INFO` | Normal meaningful activity. | Session created, credential rotated. |
| `WARN` | Anomaly or condition needing attention. | Repeated MFA denial, fallback attempted. |
| `ERROR` | Component failed to complete processing. | Session store write failed. |
| `FATAL`/`CRITICAL` | Service cannot continue safely. | Key material unavailable for token signing. |

Do not use `ERROR` for every user-entered wrong password; that is a security event with outcome `failure`, not an application error. Conversely, an authentication bypass should not be logged at `DEBUG` merely because the request returned HTTP 200.

### Log Level Does Not Equal Incident Severity

A `WARN` event does not automatically equate to a Medium alert. Severity depends on assets, exploitability, confidence, and impact. Detection engines require dedicated logic.

## 10. Secret Leakage and Redaction

This is the most critical part of a logging review. Logs are often replicated to SIEMs, tickets, chats, emails, backups, and analyst workstations; a secret logged once can linger in many places.

### Never Log Directly

- Passwords or password reset tokens.
- OTPs, TOTP seeds, and recovery codes.
- Session cookies.
- Access tokens, refresh tokens, and bearer tokens.
- Authorization codes and PKCE verifiers.
- Private keys, client secrets, and API key values.
- Database passwords or secret manager responses.
- Full SAML assertions/OIDC tokens unless specifically required and protected accordingly.
- Raw `Authorization` headers.
- Request bodies containing credentials.

### Common Leak Sources

- Logging full HTTP requests/responses.
- Exceptions containing JDBC URLs or authentication headers.
- Debug dumps of security contexts.
- Auto-tracing capturing headers/query parameters.
- Reverse proxy access logs recording query strings.
- Browser analytics capturing form fields.
- Test failure reports containing cookies or OTPs.
- CI/CD debug logs printing entire environments.
- Heap dumps, crash dumps, and diagnostic bundles.

### Redaction Strategy

- Allowlist fields permitted in logs.
- Redact at the source before entering the pipeline.
- Block sensitive headers such as `Authorization`, `Cookie`, and `Set-Cookie`.
- Strip query parameters containing codes/tokens/reset secrets.
- Never serialize objects containing credentials.
- Write unit tests for loggers/serializers.
- Scan log pipelines and sample exports periodically.
- If a secret leaks, treat it as a credential compromise: revoke/rotate and locate copies.

Redaction at the end of the pipeline is a supplementary layer, not a replacement for preventing secrets from entering logs at the source.

## 11. PII Minimization and Privacy Review

Authentication logs may contain personal data and user behavioral patterns.

### Data to Consider

- Email, phone, username.
- IP address and geolocation.
- User agent and device fingerprint.
- Tenant, role, and group membership.
- Authentication history.
- Risk scores and behavioral signals.
- Support/admin activity.

### Review Questions

- What purpose does this field serve?
- Can it be replaced with a reference or network zone?
- Who has access?
- Must it be stored on every event?
- What is the retention period?
- Is pseudonymization required?
- Can logs be exported to lower environments?
- Can records be linked back to an individual?

### Pseudonymization

Using subject references or HMAC pseudonyms with separately managed keys reduces raw identifier exposure. Unkeyed hashes of emails are vulnerable to dictionary attacks due to small input spaces. Pseudonymization is not anonymization if the organization can still map back to individuals.

## 12. Log Injection and Untrusted Input

Attackers can inject newlines, delimiters, or control characters into usernames, URLs, user agents, or error fields to forge log lines or break parsers.

### Risks

- Forged log entries.
- JSON/log parser confusion.
- Terminal escape/control sequences.
- SIEM query injection if processed unsafely downstream.
- Misleading content injected into alert titles.

### Controls

- Use structured loggers with proper serializers.
- Escape control characters.
- Limit field lengths.
- Never concatenate untrusted input directly into log lines.
- Normalize Unicode per policy.
- Retain raw inputs only with justification and proper protection.
- Never interpolate log fields into dynamic query strings.
- Test CR/LF, delimiters, Unicode, and oversized strings.

For example, a test username containing newlines must serialize inside a single field without creating a second forged record.

## 13. Timestamps, Correlation, and Distributed Tracing

An authentication flow can cross Gateway, RP, IdP, MFA provider, Session Service, and APIs. Logging review must verify records can be linked without leaking credentials.

### Timestamps

- Use UTC and a standard format.
- Include explicit timezone indicators.
- Distinguish `occurred_at` and `recorded_at` in asynchronous pipelines.
- Synchronize clocks across services, brokers, and storage.
- Monitor clock skew and late-arriving events.

### Correlation

Use `request_id`, `interaction_id`, `correlation_id`, and `trace_id` per purpose. IDs should be generated/validated at trusted boundaries and propagated per policy.

Never use access tokens, session cookies, or authorization codes as correlation IDs. Avoid placing emails/usernames in trace baggage unless needed.

### Sampling

Trace sampling can drop requests. Never rely on sampled traces as the sole source for audit-critical actions. Security events and audit records require dedicated delivery policies; traces serve dependency and latency analysis.

## 14. Log Integrity and Provenance

Logs can be forged if producers are unauthenticated or tampered with in storage.

### Provenance

- Authenticate producers via workload identity/mTLS.
- Record service, environment, and build/version.
- Broker ACLs restrict publishing by topic.
- Collectors validate schemas and producers.
- Tenant context comes from trusted sources.
- Include event IDs and sequence/reference fields as needed.

### Integrity

- Separate append permissions from update/delete permissions.
- Use append-only or immutable storage for required audits.
- Hash/sign batches or checkpoints where warranted.
- Store backups independently.
- Audit changes to retention, keys, and access policies.
- Monitor for gaps, duplicates, and ingestion anomalies.

Hashes/signatures detect tampering when keys/anchors are protected; they do not by themselves prove source events are accurate or complete.

## 15. Pipeline Reliability and Log Loss

Logging review must check whether logs arrive at their destination on time.

### Failure Modes

- Agent/collector stops.
- Broker unavailable or queue full.
- Network partition.
- Storage quota exhausted.
- New schema rejected by consumers.
- Retries produce duplicates.
- Out-of-order delivery.
- Dead-letter queue lacks an owner.
- Sampling/drop rules misconfigured.
- Backpressure increases latency.

### Controls

- Durable buffers/outboxes for critical events.
- Bounded retries with backoff.
- Deduplication by event ID.
- Dead-letter queues with alerting and operational runbooks.
- Metrics for dropped events, queue lag, and ingestion delay.
- Schema compatibility tests.
- Controlled replay workflows.
- Capacity planning and retention budgets.

Do not let metrics/debug logging outages break login unless policy dictates. For audit-critical state changes, use durable writes or outboxes per policy; never silently drop them.

## 16. Access Control for Logs and Audits

Logs often hold sensitive information and allow reconstructing user activities.

### Separation of Duties

- Applications can publish only their own service logs.
- Analysts query within authorized scopes.
- Auditors receive read-only access with clear scope.
- Export operators require approvals/justifications.
- Storage administrators do not implicitly hold content read access.
- Retention administrators cannot modify business records.
- Break-glass access is audited and reviewed after use.

### Access Paths to Review

- Dashboards and SIEM searches.
- Query/export APIs.
- Object storage/archives.
- Dead-letter queues.
- Backups/replicas.
- Developer consoles and debug endpoints.
- Support tooling and incident tickets.
- Vendor/SaaS integrations.

Audit queries, exports, newly granted permissions, and retention changes. Tenant isolation must hold across ingestion, query, and export.

## 17. Retention and Lifecycle

Do not keep all logs forever. Retention must align with purpose, sensitivity, threat model, and legal/contractual obligations.

### Tiering

- Hot: near-real-time querying and detection.
- Warm: routine investigations.
- Archive: long-term storage, infrequent access.
- Expired: past retention and disposed per policy.

### Retention Review

- Which event families are retained?
- Duration and rationale?
- Do backups/replicas follow the same lifecycle?
- How are legal holds applied?
- Can subject/request deletions be performed when required?
- Does archive storage include integrity verification?
- Are temporary exports deleted after expiration?
- Who approves retention changes?

Never pick retention periods simply because storage is available. Retaining too long increases privacy risk; retaining too briefly blinds investigations.

## 18. Usability of Logs for Detection and Incident Response

Logs are useful only if they answer investigation questions and support detection rules.

### Detection Use Cases

| Use Case | Required Logs |
| --- | --- |
| Brute force | Account reference, source, auth method, outcome, reason, time. |
| Password spraying | Source, distinct account references, tenant, time window. |
| Credential stuffing | Failure/success sequences, device/network context, session events. |
| MFA fatigue | Challenge create/deny/expire/approve and interaction references. |
| Recovery abuse | Recovery requests, channel changes, approvals, completions. |
| Session theft | Session create/use/revoke, context changes, downstream requests. |
| Token misuse | Issuer, audience, client, scope summary, validation outcomes. |
| Federation attack | Issuer/key, state/nonce/PKCE or SAML validation results. |
| Workload compromise | Principal, certificate/attestation, target service, scope. |
| Privilege change | Actor, subject, before/after state, approval, and policy version. |

### Detection Quality

- Do events arrive at the right destination?
- Are fields present to group by account/source/tenant?
- Do reason codes distinguish credential failures from dependency outages?
- Can login successes be correlated with post-login actions?
- Do alerts link back to raw events/audit records?
- Does sampling drop events needed for detection?
- Do analysts hold permissions to query the right scope?

Logging review does not require writing every detection rule, yet it must verify logs have sufficient data and quality for detection to function.

## 19. Reviewing Log Configuration and Deployment

Logging policies can be correct in source code yet disabled by production configuration.

### Checks

- Log levels per environment.
- Sensitive header/body capture.
- Proxy access log formats.
- Trace auto-instrumentation and baggage.
- Sampling and drop filters.
- Redaction configurations.
- Retention/rotation.
- Disk/queue limits.
- TLS and certificates for log transport.
- Broker topic ACLs.
- SIEM parser/schema mappings.
- Debug endpoints and admin access.
- Feature flags altering logging behavior.

### Configuration Drift

Compare configurations across dev, staging, and production. Production must not casually enable debug body logging; staging must not hold production secrets or real user data solely for debugging convenience.

Every logging policy change should have an owner, review, and version. Emergency debug logging requires bounded duration, scope, access controls, and a shutdown plan.

## 20. Java: Safe Structured Logging

Java applications should log curated fields rather than serializing full requests or security contexts.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AuthenticationLog {

    private static final Logger log =
            LoggerFactory.getLogger(AuthenticationLog.class);

    private AuthenticationLog() {
    }

    public static void loginFailed(
            String subjectRef,
            String tenantRef,
            String correlationId,
            String reasonCode
    ) {
        log.warn(
                "event_type={} subject_ref={} tenant_ref={} correlation_id={} reason_code={}",
                "authentication.login.failed",
                safe(subjectRef),
                safe(tenantRef),
                safe(correlationId),
                safe(reasonCode)
        );
    }

    private static String safe(String value) {
        if (value == null) {
            return "unknown";
        }

        String normalized = value
                .replace("\r", "")
                .replace("\n", "");

        return normalized.length() > 120
                ? normalized.substring(0, 120)
                : normalized;
    }
}
~~~

This illustrative example needs a structured encoder/JSON layout in real applications. The `safe` helper is only a simple defense layer, not a substitute for schema validation, output encoding, and redaction. `subjectRef` must be obtained from an authenticated context, never taken directly from caller input.

### Do Not Log Request Objects

Never log entire requests, headers, cookies, `Authentication` objects, token claims, or DTOs containing passwords. Create dedicated log/event DTOs with allowlisted fields. Never emit exceptions that might contain JDBC URLs, authorization headers, or secrets into log messages.

## 21. Java: Testing Redaction and Log Injection

Logger tests should verify sensitive data does not appear in outputs and malicious inputs cannot forge extra records.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class AuthenticationLogTest {

    @Test
    void untrustedNewlinesAreNotWrittenAsExtraLogLines() {
        String input = "learner-42\r\nlevel=INFO event=admin_login";
        String output = sanitizeForLog(input);

        assertFalse(output.contains("\r"));
        assertFalse(output.contains("\n"));
        assertTrue(output.startsWith("learner-42"));
    }

    @Test
    void secretFieldsAreExcludedFromEventPayload() {
        var event = AuthenticationEventFactory.loginFailed(
                "subject-ref-42",
                "tenant-ref-8",
                "corr-2a91",
                "invalid_credential"
        );

        String serialized = serialize(event);

        assertFalse(serialized.contains("TEST_ONLY_PASSWORD"));
        assertFalse(serialized.contains("TEST_ONLY_TOKEN"));
        assertFalse(serialized.contains("TEST_ONLY_OTP"));
    }
}
~~~

`sanitizeForLog`, `serialize`, and `AuthenticationEventFactory` are illustrative abstractions. In real projects, tests should use the actual logger appender/encoder to check final output, including MDC, exceptions, and auto-instrumentation.

## 22. Logging Review Execution Methodology

A review can proceed in this sequence:

1. Define scope, owners, and security objectives.
2. Inventory producers, collectors, brokers, stores, and consumers.
3. Diagram data flows and trust boundaries.
4. List authentication flows and required event coverage.
5. Collect authorized, redacted log samples.
6. Evaluate schemas, semantics, actor/subject, reason codes, and correlation.
7. Scan for secret leakage, PII, and log injection.
8. Inspect transport, producer authentication, integrity, and access controls.
9. Inspect retention, backups, exports, and deletion.
10. Evaluate detection/incident use cases and query capabilities.
11. Test failure modes, event loss, duplicates, and clock skew.
12. Record findings, risk, owners, remediations, and verification criteria.

### Review Evidence

- Redacted log samples.
- Schema and mapping documentation.
- Configuration snapshots.
- Data-flow/trust-boundary diagrams.
- Access policies and retention policies.
- Pipeline health metrics.
- Test results and sample queries.
- Owners/approvals for exceptions.

Never copy raw credentials or PII into review reports. Use references and keep original evidence in access-controlled storage.

## 23. Logging Test Matrix

| Scenario | How to Test | Expected Outcome |
| --- | --- | --- |
| Login success | Log in with valid fixture. | Event records actor/subject, method, outcome, and correlation. |
| Login failure | Wrong test password. | Reason code recorded; no password logged. |
| MFA deny | Deny challenge. | Event bound to the right interaction. |
| Passkey registration | Enroll test credential. | Registration result logged; no private key logged. |
| OIDC callback | Complete or send invalid test callback. | Issuer/client/result recorded; no code/token logged. |
| Session revoke | Revoke test session. | Actual outcome and propagation reference logged. |
| Recovery | Reset with fixture token. | Lifecycle events logged; reset token omitted. |
| Admin change | Modify MFA/issuer policy. | Actor, target, before/after summary, and policy version logged. |
| Actor spoofing | Send fake actor in request body. | Log takes actor from trusted context. |
| Log injection | Send CR/LF and control characters. | No forged log lines or parser breakage. |
| Header redaction | Send `Authorization`/`Cookie` in test. | Headers absent from logs. |
| Query redaction | Send URL with fixture code/token. | Secret parameters stripped. |
| PII minimization | Inspect email/IP/device fields. | Only policy-permitted fields retained. |
| Structured schema | Parse JSON logs. | Field types/names match contract. |
| Reason classification | Simulate wrong password and DB timeout. | Two outcomes/reasons distinguished. |
| Correlation | Log in across multiple services. | Events correlate without using tokens as IDs. |
| Clock skew | Simulate skewed node clock. | Timestamps/lag distinguishable and alerted. |
| Duplicate event | Replay identical event ID. | Consumer deduplicates or is idempotent. |
| Broker outage | Disconnect broker in staging. | Durable events retried; lag measured. |
| Collector drop | Simulate dropped logs. | Drop metrics/alerts detect it. |
| Sampling | Inspect security events vs. trace sampling. | Critical audit/security events not dropped outside policy. |
| Producer spoofing | Publish from unauthorized identity. | Broker/collector rejects. |
| Tenant isolation | Query another tenant's logs. | Access denied. |
| Export access | Analyst exports logs. | Export has approval and audit log. |
| Retention | Inspect expired events. | Lifecycle policy enforced. |
| Integrity | Modify record in test store. | Integrity check detects tampering. |
| Log access audit | Query/export/modify retention. | Log access actions recorded. |
| Debug configuration | Enable debug in test environment. | Secrets remain redacted; production policy unchanged. |
| Exception leakage | Trigger JDBC/authentication errors. | Stack/messages contain no credentials. |
| Incident reconstruction | Simulate account takeover fixture. | Login, MFA, session, recovery, and API events correlate. |

## 24. Common Logging Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Logging entire requests | Passwords, tokens, cookies exposed. | Allowlist fields and redact at the source. |
| Logging only free-text messages | Difficult to query and detect. | Structured schemas and reason codes. |
| Omitting separate actor/subject | Cannot determine who did what. | Clear identity context. |
| Using IP as identity | NAT/VPN causes confusion. | Separate principal references and source context. |
| Leaving debug logs enabled long-term | Increases PII/secret exposure. | Time-bound debug and config reviews. |
| Trace sampling dropping audits | Unable to prove actions occurred. | Separate delivery policies for audit/security events. |
| Missing correlation | Cannot trace multi-hop flows. | Interaction/correlation/trace IDs. |
| Logging dependency failures as credential failures | False detections and slow triage. | Clear outcome/reason taxonomy. |
| Redacting only at pipeline end | Secrets already traversed brokers/collectors. | Block at source; layered redaction. |
| Unauthenticated producers | Forged logs can be injected. | Workload identity/mTLS and broker ACLs. |
| Not monitoring ingestion lag | SOC acts on stale data. | Lag/drop metrics and alerts. |
| Unclear retention | Over-retention or lost evidence. | Purpose- and owner-driven policies. |
| User IDs in metric labels | Cardinality explosion and privacy risk. | Aggregate, pseudonymize, and bound labels. |
| Connection strings in exceptions | DB credentials leaked. | Sanitize exceptions and secret-safe configs. |
| Unaudited log exports | Insiders exfiltrate data untraceably. | Audit queries/exports and enforce separation of duties. |

## 25. Real-World Example: Learning Platform

Learning Platform comprises the school IdP, Learning Portal, Staff Console, Session Service, Enrollment API, and Security Operations.

### Login Flow

1. Gateway receives the request and generates a correlation ID.
2. Portal initiates the OIDC flow.
3. IdP verifies password/passkey and MFA.
4. RP validates issuer, state, nonce, and token profile.
5. Session Service creates a session.
6. Enrollment API validates token/audience and processes the request.
7. Services emit security events using a shared schema.
8. Pipeline normalizes and forwards events to the SIEM.

### Logging Review Findings

The review discovers that gateway access logs record the full query string, which can include authorization codes on callbacks. Additionally, several APIs log full `Cookie` headers on failed requests.

### Remediation

- Configure proxies to strip sensitive query parameters from access logs.
- Redact `Authorization`, `Cookie`, and `Set-Cookie` in application loggers.
- Switch callback logging to a field allowlist: issuer, client reference, result, reason, and correlation ID.
- Add tests scanning logs after OIDC callbacks.
- Inspect log archives and prior exports per incident/retention policy.
- Rotate/revoke credentials if evidence shows live tokens/sessions were exposed.
- Assign owners and add regression tests for logging configurations.

### Verification

Run login success/failure, mismatched-state callbacks, and session revocation in staging. Parse log outputs from the gateway, Portal, IdP, and Session Service; confirm no authorization codes, cookies, or tokens appear, while correlation IDs still connect the full flow.

## 26. Reporting Logging Review Findings

Each finding must describe the issue, evidence, and assessable impact.

### Structure

- Finding ID and title.
- Affected service/environment.
- Log source/pipeline component.
- Policy/control expectation.
- Observed behavior.
- Redacted evidence reference.
- Affected sensitive data or event coverage.
- Exploitability and impact.
- Severity rationale.
- Recommendation.
- Owner and due date.
- Verification test and retest result.

### Reference Severity

| Level | Examples |
| --- | --- |
| Critical | Logs contain usable bearer tokens/private keys for privileged accounts, or spoofed producers can inject/delete audits broadly. |
| High | Passwords/OTPs/session cookies written to broadly accessible logs; missing logs prevent detecting or revoking severe compromises. |
| Medium | Missing correlation/reason codes or ingestion lag slows detection; PII retained beyond purpose. |
| Low | Inconsistent field naming or log levels complicate operations without breaking security controls. |
| Informational | Documentation, dashboard, or test coverage improvements. |

Severity depends on exploitability, log access scope, secret type, number of affected accounts/tenants, and compensating controls. If live bearer credentials were logged, treat it as a potential incident, not merely a log formatting bug.

## 27. Logging Review Checklist

- [ ] Scope, owners, and authentication flows are defined.
- [ ] Producers, collectors, brokers, stores, and consumers are inventoried.
- [ ] Data flows/trust boundaries are documented.
- [ ] Password, MFA, passkey, certificate, token, session, recovery, and workload events are covered.
- [ ] Structured schema includes timestamp, service, event type, actor/subject, tenant, outcome, and reason.
- [ ] Actor/tenant derive from trusted context, not caller self-assertion.
- [ ] Credential failures are distinguished from dependency/internal failures.
- [ ] Passwords, OTPs, recovery codes, tokens, cookies, authorization codes, private keys, and client secrets are never logged.
- [ ] `Authorization`/`Cookie` headers and query secrets are redacted at the source.
- [ ] PII is minimized with defined retention.
- [ ] Log injection/control characters are handled safely.
- [ ] UTC timestamps, correlation, and trace propagation work.
- [ ] Critical audit/security events are not dropped by trace sampling.
- [ ] Producers are authenticated; broker ACLs and tenant isolation are configured.
- [ ] Retries, duplicates, dead-letter queues, drops, and ingestion lag are monitored.
- [ ] Append-only/integrity controls and backups match audit requirements.
- [ ] Queries/exports/deletions/retention changes are controlled and audited.
- [ ] Logs provide sufficient context for detection and incident reconstruction.
- [ ] Debug logging has scope, time limits, and approvals.
- [ ] Tests exist for redaction, injection, outages, clock skew, and schema compatibility.
- [ ] Findings include severity, evidence, owner, remediation, and retest.

## 28. Self-Check

**Question 1.** How does logging review differ from audit review?

**Answer:** Logging review evaluates how all logs are generated, transmitted, processed, and consumed. Audit review focuses specifically on records required as evidence, provenance, integrity, retention, and accountability for actions. The scopes overlap but are not identical.

**Question 2.** Why shouldn't entire HTTP requests be logged on authentication endpoints?

**Answer:** Requests can contain passwords, OTPs, tokens, cookies, or authorization codes. Logging them replicates bearer secrets across multiple systems and elevates compromise risk.

**Question 3.** How do actor and subject differ?

**Answer:** The actor performs the action; the subject is the account authenticated or acted upon. For example, if an operator resets MFA for a learner, the operator is the actor and the learner is the subject.

**Question 4.** Why distinguish invalid credentials from dependency timeouts?

**Answer:** The two causes have different security and operational implications. Merging them produces false detections, slows triage, and distorts login health dashboards.

**Question 5.** Can trace sampling replace security events?

**Answer:** No. Sampling can drop requests; critical events/audits require dedicated delivery policies.

**Question 6.** Why must log injection be tested?

**Answer:** Inputs containing CR/LF or control characters can forge log lines, break parsers, and mislead analysts reviewing evidence.

**Question 7.** Do hashes/signatures alone prove source logs are accurate?

**Answer:** No. They verify integrity after a record is emitted; producer authentication, source authority, and schema validation are still required.

**Question 8.** Why monitor ingestion lag and dropped events?

**Answer:** The SOC could otherwise analyze stale or incomplete data. Pipeline health is a prerequisite for reliable detection and incident response.

**Question 9.** Should emails or session IDs be used as metric labels?

**Answer:** No. They cause high cardinality and can leak personal data or sensitive references; use bounded label sets and aggregated data.

**Question 10.** What must be done if tokens are discovered in logs?

**Answer:** Assess usability and copy spread; revoke/rotate affected credentials per incident policy, preserve evidence, inspect log archives/exports, fix the logging source, and add regression tests.

## Key Takeaways

**Logging review** evaluates log quality from generation through storage and consumption. For authentication, logs must cover passwords, MFA, passkeys, federation, tokens, sessions, recovery, and workload identities; use consistent schemas, clear actor/subject context, accurate reason codes, and cross-service correlation.

Never log passwords, OTPs, tokens, cookies, authorization codes, private keys, or secret manager responses. Protect logs via producer authentication, transport security, integrity, access controls, retention, and pipeline monitoring. Logs must provide enough context for detection and incident response while keeping only necessary data. **Good logging explains what happened without creating another easily exploited credential store.**
