# Setting Up Auditing and Alerting

**Setting up auditing and alerting** is a capstone practice turning authentication activities into structured evidence, reliable storage, and actionable alert signals. An authentication system may validate passwords, MFA, passkeys, tokens, and sessions properly, yet still struggle to detect account takeover if it fails to record who did what, when, on which account, by which method, and with what outcome. Conversely, recording excessive data can turn the audit store and SIEM into a repository of passwords, OTPs, session cookies, tokens, and personal data.

In this lesson, learners design and implement a complete workflow for StudyHub: identifying auditable events, standardizing event schemas, emitting events at the exact decision points, transporting and storing them with controls, building detection rules, routing alerts to the right owners, and testing detection and response capabilities. The result is not merely a dashboard full of charts; the system must preserve evidence, detect suspicious behavior, and guide operations teams to take the right actions.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module helps learners understand identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery—while modeling trust boundaries, preventing phishing, replay, and login abuse, and designing secure authentication flows. Within the **End-to-End Practice** chapter, this lesson connects those concepts into an operational auditing and alerting system.

## 1. Learning Outcomes

After this practice, learners can:

1. Identify assets, threat scenarios, and authentication flows requiring auditing.
2. Distinguish security audit events, application logs, metrics, traces, and alerts.
3. Build an event taxonomy for login, password, MFA, passkey, token, session, recovery, identity link, and admin actions.
4. Design schemas with actor, subject, action, outcome, timestamp, correlation, and policy context.
5. Prevent secrets and unnecessary personal data from entering logs, queues, SIEM, traces, or alerts.
6. Emit events at decision points and guarantee critical events are not lost when services crash.
7. Handle duplicates, out-of-order delivery, retries, schema evolution, and late-arriving events.
8. Protect the audit store via access control, encryption, integrity, retention, and backups.
9. Build detection rules with windows, grouping keys, thresholds, severity, confidence, and owners.
10. Design alert payloads, deduplication, suppression, triage, and incident runbooks.
11. Test end-to-end from producer to alert, including event loss, redaction, tampering, false positives, and recovery.
12. Measure effectiveness using coverage, detection latency, alert quality, and response times.

## 2. Practice Context: StudyHub

StudyHub has a web app and a mobile app. Users are learners, instructors, or tenant admins. Accounts can use passwords, passkeys, TOTP, or push MFA. Some sign-in flows authenticate via external identity providers using OAuth 2.0/OpenID Connect. The web app uses session cookies; the mobile app uses access tokens and refresh token rotation. Users can manage devices, link identities, change recovery contacts, and recover accounts.

### 2.1. Hypothetical Architecture

| Component | Responsibility | Events to Emit |
| --- | --- | --- |
| Web/Mobile Gateway | Receives requests and applies rate limits | Request accepted/limited, client context. |
| Identity Service | Coordinates login and policy | Login requested/success/failure, risk decisions. |
| Credential Store | Stores password verifiers and credential metadata | Credential changed/enrolled/revoked, never log secrets. |
| MFA Service | Generates and verifies challenges | Challenge issued/approved/denied/expired. |
| Passkey Service | Verifies WebAuthn registration/assertion | Registration/assertion success/failure. |
| Authorization Server | Issues and revokes tokens/grants | Token issued/rotated/revoked/reuse detected. |
| Session Service | Creates, rotates, expires, and revokes sessions | Session lifecycle events. |
| Recovery Service | Account recovery | Recovery requested/verified/completed/denied. |
| Identity Link Service | Links/unlinks external identities | Identity linked/unlinked/denied. |
| Risk Engine | Analyzes signals and decides step-up/deny | Risk evaluated, step-up required, policy deny. |
| Audit Outbox/Collector | Receives, validates, and transports events | Ingestion, schema rejection, queue health. |
| Audit Store | Persists traceable records | Durable audit records, integrity checkpoints. |
| Detection Engine/SIEM | Correlation and behavioral detection | Detection matches, alerts created/suppressed. |
| Notification/Case Service | Routes alerts and manages handling | Alert delivered/acknowledged/escalated/closed. |
| Course API | Enforces resource access permissions | Access allowed/denied for sensitive actions. |

### 2.2. Flows to Protect

- Password login: receive request, check account, verify password, apply risk policy, demand MFA if needed, create session/token.
- Passkey login: generate challenge, verify assertion, verify user verification, and create session.
- MFA: issue challenge, receive approval/OTP, verify matching transaction, and limit replay.
- Token refresh: validate refresh token, rotate token family, detect reuse.
- Session: create, rotate, expire, and revoke.
- Credential management: add/remove passkeys, TOTP, security keys, or push factors.
- Account recovery: demand proof, replace recovery factor, and conclude recovery.
- Identity linking: verify current identity and new provider prior to linking.
- Admin actions: alter authentication policy, reset factors, or assist recovery.

Not every request needs a verbose audit record. Select events carrying security significance, policy decisions, state changes, or investigative evidence. Metrics and traces complement operations yet never replace mandatory audit records.

## 3. Scope, Assets, and Threat Model

Before configuring tools, define what must be detected and the consequences of missing it.

### 3.1. Assets

| Asset | Impact if Abused | Auditing Needed |
| --- | --- | --- |
| Account and identity | Account takeover, impersonation | Login, recovery, identity link, and account state. |
| Password verifier | Offline cracking if database leaks | Credential changes and admin access to credential store, without logging verifiers. |
| MFA factor | MFA bypass, fatigue, factor takeover | Enrollment, challenge, approval, denial, removal, and recovery. |
| Passkey | Unauthorized sign-in if credential misbound | Registration, assertion, revocation, and credential reference. |
| Session | Persistent post-login access | Created, rotated, expired, revoked, and replay signals. |
| Token/grant | API access and persistence | Issued, rotated, revoked, reuse, and client/scope context. |
| Recovery channel | Account takeover via reset | Contact change, proof, recovery completion, and notifications. |
| Identity link | Sign-in through unintended provider | Issuer/subject reference, actor, subject, and link state. |
| Audit evidence | Loss of investigative capability or cover-ups | Event completeness, integrity, access, and retention. |

### 3.2. Threat Scenarios to Detect

1. Brute force: many passwords tried against one account.
2. Password spraying: a few passwords tried across many accounts.
3. Credential stuffing: leaked credential pairs tried across many accounts.
4. MFA fatigue: repeated challenges sent until one is approved.
5. Enrollment takeover: hijacked session used to enroll a new authenticator.
6. Recovery abuse: recovery contact or factor changed unauthorizedly.
7. Token replay: rotated refresh token reused.
8. Session abuse: session used from risky context or after revocation.
9. Identity-link abuse: external identity linked without proper proof.
10. Privileged misuse: admin alters policy or resets factors out of process.
11. Audit tampering/loss: events modified, deleted, dropped, or pipeline stops emitting.
12. Alert fatigue: excessive duplicate or low-context alerts causing analysts to ignore them.

### 3.3. Assumptions and Limits

IP, geolocation, user-agent, device fingerprint, and ASN are risk signals, not definitive proof of identity. One IP can represent many users behind NAT; one user can switch networks or use a VPN. Alerts should combine multiple signals, actual actions, account history, and policy outcomes. Never automatically lock accounts solely over an unfamiliar IP.

## 4. Distinguishing Audit, Log, Metric, Trace, and Alert

| Data Type | Question Answered | Example |
| --- | --- | --- |
| Audit event | Who did what, to which object, when, and with what result? | Admin reset MFA for an account. |
| Application log | What did code/service encounter at runtime? | Credential database query timeout. |
| Metric | How do frequency, rates, and latency change? | Login failure rate over 5 minutes. |
| Distributed trace | Which services did a request traverse and where was it slow? | Login from gateway to identity/MFA/session services. |
| Alert | Which signal requires human or automated action? | Refresh token reuse on a token family. |
| Incident/case | Who is investigating, what evidence was gathered, and what is the status? | Suspected account takeover case. |

An audit event has a stable schema and semantics. Application logs serve debugging and change with code. Metrics aggregate counts and cannot reconstruct specific actions. Traces may be sampled and must not be the sole audit source. Alerts are detection rule outputs; not every event should raise an alert.

## 5. Designing an Event Taxonomy

Event names must be stable, query-friendly, and free of dynamic data such as email, IP, or username. Adopt a consistent convention by category and action/outcome.

| Category | Event Type | When Emitted |
| --- | --- | --- |
| `authentication` | `login.requested` | Login request received. |
| `authentication` | `login.success` | Entire authentication policy completed. |
| `authentication` | `login.failure` | Flow ended in failure. |
| `authentication` | `password.verification.success` | Password factor valid, though login may not yet be complete. |
| `authentication` | `password.verification.failure` | Password factor invalid. |
| `authentication` | `step_up.required` | Policy demanded elevated authentication. |
| `mfa` | `challenge.issued` | Challenge generated/sent. |
| `mfa` | `challenge.approved` | Challenge verified successfully. |
| `mfa` | `challenge.denied` | User rejected or factor declined. |
| `mfa` | `challenge.expired` | Challenge expired. |
| `credential` | `passkey.enrolled` | Passkey verified and persisted. |
| `credential` | `passkey.revoked` | Passkey revoked. |
| `credential` | `totp.enrolled` | TOTP factor verified and activated. |
| `credential` | `factor.removed` | Factor removed. |
| `token` | `access_token.issued` | Access token issued. |
| `token` | `refresh_token.rotated` | Refresh token rotated. |
| `token` | `refresh_token.reuse_detected` | Already rotated token reused. |
| `token` | `grant.revoked` | Grant/token family revoked. |
| `session` | `session.created` | Session created. |
| `session` | `session.rotated` | Session identifier changed. |
| `session` | `session.revoked` | Session revoked. |
| `recovery` | `recovery.requested` | Recovery request received. |
| `recovery` | `recovery.completed` | Proof passed and recovery committed. |
| `recovery` | `recovery.denied` | Recovery denied. |
| `identity` | `identity.linked` | External identity linked. |
| `identity` | `identity.unlinked` | External identity unlinked. |
| `account` | `recovery_contact.changed` | Recovery contact updated. |
| `admin` | `authentication_policy.changed` | Admin changed authentication policy. |
| `authorization` | `resource.access.denied` | Resource access denied. |
| `audit` | `event.ingestion.failed` | Event failed contract ingestion. |
| `audit` | `pipeline.coverage_gap` | Time gap or missing event source detected. |

### 5.1. Semantic Rules

- Emit events where decisions occur, not merely in the UI.
- Distinguish attempts, factor results, and final login outcomes.
- Emit `login.success` only after authentication policy completes; if session issuance is required for success, wait until the session is created.
- Use distinct events for denied, failure, expired, cancelled, and error when their meanings differ.
- Never emit success events before state commits.
- Admin events must include separate actor and subject.
- Recovery events must separate request, proof verification, and completion.
- Record policy version to explain the decision at the time it occurred.
- Define owners and contracts for every event type.

### 5.2. Events That Must Not Be Conflated

Password verification success does not equal login success while MFA is still pending. MFA challenge issued does not guarantee the challenge reached the device. Token request received does not mean a token was issued. Recovery requested does not mean the account was recovered. Identity link started does not mean an identity was linked.

Collapsing these states into one generic event leads dashboards and alerts to wrong conclusions. Emit events reflecting actual state with explicit outcomes and reason codes.

## 6. Designing the Event Schema

A minimal event needs an identifier, event type, timestamp, actor, subject, outcome, emitting source, and correlation. Add context on a need-to-know basis.

| Field | Purpose | Rule |
| --- | --- | --- |
| `event_id` | Unique identifier | Generated at producer or outbox; stable across retries. |
| `schema_version` | Schema version | Consumers must handle supported versions. |
| `event_type` | Taxonomy event | Contains no PII/secrets. |
| `occurred_at` | Time producer recorded event | UTC, synchronized server clock. |
| `observed_at` | Time collector received event | Added by collector. |
| `actor` | Acting principal/service | Use internal reference. |
| `subject` | Affected account/identity | Use pseudonymous/internal reference. |
| `target` | Affected credential/session/token/resource | Non-usable reference for access. |
| `outcome` | `success`/`failure`/`denied`/`pending`/`expired`/`error` | Documented enum. |
| `reason_code` | Standardized reason | Contains no input or secret. |
| `auth_method` | `password`/`passkey`/`TOTP`/`certificate`/`SSO` | Record actual method. |
| `client_id` | Calling application | Registered client. |
| `source_service` | Producer | Service name and version. |
| `tenant_ref` | Relevant tenant | Include only when needed for investigative isolation. |
| `network_context` | Network context | Minimized, pseudonymized when fit. |
| `device_context` | Platform/browser/device class | Never treat fingerprint as proof. |
| `session_ref` | Session reference | Not raw cookie/session ID. |
| `credential_ref` | Credential reference | Not password, seed, or private key. |
| `token_family_ref` | Token family reference | Not token value. |
| `correlation_id` | Links steps within a flow | Not used as a secret. |
| `trace_id` | Links distributed trace | Auditing does not depend on trace sampling. |
| `policy_version` | Governing policy | Useful for investigation and reproducibility. |

### 6.1. Sample Event

~~~json
{
  "event_id": "evt_01JQ8Z6Q9K7M",
  "schema_version": "1.0",
  "event_type": "authentication.login.failure",
  "occurred_at": "2026-11-22T07:15:12.482Z",
  "observed_at": "2026-11-22T07:15:12.510Z",
  "actor": {
    "type": "user",
    "ref": "usr_7f3a91"
  },
  "subject": {
    "type": "account",
    "ref": "acct_2c9d11"
  },
  "target": {
    "type": "credential",
    "ref": "cred_81bd"
  },
  "outcome": "failure",
  "reason_code": "INVALID_CREDENTIAL",
  "auth_method": "password",
  "client_id": "studyhub-web",
  "tenant_ref": "tenant_04",
  "source_service": {
    "name": "identity-service",
    "version": "4.8.2"
  },
  "network_context": {
    "source_ref": "src_84ac",
    "country": "VN"
  },
  "correlation_id": "flow_19d2b6",
  "policy_version": "auth-policy-12"
}
~~~

This is hypothetical data. References are internal identifiers unusable for authentication. If investigations need raw IPs or direct identifiers, store them in a separate zone with tighter access and retention; do not include them in every event or alert by default.

### 6.2. Actor and Subject

Actor is the principal or service performing the action. Subject is the affected account/identity. For instance, an admin resetting MFA for a user: actor is the admin, subject is the user. If the risk engine automatically revokes a session, actor may be the `risk-engine` service and subject is the account. Do not attribute every event to the user merely because it was UI-triggered.

### 6.3. Outcome and Reason Code

Outcome should use a small, stable enum: `success`, `failure`, `denied`, `pending`, `expired`, `cancelled`, `error`. Reason codes like `INVALID_CREDENTIAL`, `MFA_CHALLENGE_EXPIRED`, `TOKEN_REUSE`, `ACCOUNT_DISABLED`, or `RISK_POLICY_DENY` aid querying and correlation.

Never put user-entered passwords, OTPs, stack traces, raw requests, or support ticket text into reason codes. UI may show generic notices to prevent account enumeration while audit events retain internal reason codes.

### 6.4. `occurred_at` and `observed_at`

`occurred_at` is when the producer recorded the action; `observed_at` is when the collector received the event. Having both timestamps measures queue lag, clock skew, and late arrivals. Use UTC, synchronize server clocks, and never trust client timestamps as authoritative. If client time is needed for investigation, store it separately marked untrusted.

## 7. Data Classification and Redaction

Audit events must suffice for security without becoming a credential vault.

### 7.1. Never Log Raw Secrets

Never log:
- Passwords or password reset secrets.
- OTP/TOTP codes, TOTP seeds, QR provisioning URIs.
- Unused recovery codes.
- Access tokens, refresh tokens, ID tokens, or authorization codes.
- Session cookies, raw session IDs, or CSRF secrets.
- API keys, client secrets, private keys, or signing keys.
- PKCE code verifiers, DPoP private keys, or biometric templates.
- Intact `Authorization`, `Cookie`, and `Set-Cookie` headers.
- Request/response bodies that may contain secrets.

Do not redact only in the dashboard. Secrets must be stripped at the producer, logging framework, gateway, APM agent, and collector before ingestion. Once a secret enters a queue or storage, hiding it in the UI does not resolve the incident.

### 7.2. PII and Network Context

Email, phone, IP, user-agent, location, and device identifiers may constitute personal data. Before logging, determine:
- Detection/investigative purpose.
- Minimal fields required.
- Who can view direct data.
- Whether internal references or pseudonymization can be used.
- Retention period.
- How to delete from replicas, indices, and exports.

Pseudonymization does not automatically make data anonymous. If references can link back to individuals, protect them as personal data.

### 7.3. Testing Redaction

Construct test payloads intentionally populated with synthetic markers in sensitive fields, e.g., `TEST_PASSWORD_MARKER`, `TEST_TOKEN_MARKER`, and `TEST_OTP_MARKER`. After passing through producer, collector, queue, storage, SIEM, and alerts, search everywhere for those markers. Expected result: zero markers found. Never use real secrets as test markers.

## 8. Reliably Emitting Events from Producers

Events should be emitted at decision or state-change points. Never rely on the frontend to declare login success.

### 8.1. Emission Points in the Login Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant W as Web App
    participant I as Identity Service
    participant M as MFA Service
    participant S as Session Service
    participant O as Audit Outbox
    U->>W: Submit credentials
    W->>I: Login request
    I->>O: login.requested
    I->>I: Verify password
    alt Password invalid
        I->>O: password.verification.failure
        I-->>W: Generic failure
    else Password valid
        I->>O: password.verification.success
        I->>M: Verify required factor
        M->>O: challenge.approved or denied
        alt Policy satisfied
            I->>S: Create session
            S->>O: session.created
            I->>O: login.success
            I-->>W: Authentication complete
        else Policy not satisfied
            I->>O: login.failure
            I-->>W: Authentication incomplete
        end
    end
~~~

If session creation fails after a valid factor, emit a dedicated provisioning/session error event. Do not log `login.success` before all success criteria commit per system semantics.

### 8.2. Transactional Outbox

A common failure occurs when the database updates successfully but the process crashes before emitting the event, or the event publishes before the database transaction rolls back. A transactional outbox narrows this gap:

1. In the same transaction as the state change, write the audit event/outbox row.
2. Commit state and outbox atomically.
3. A worker reads the outbox and sends events to a durable broker.
4. After broker acknowledgement, mark the outbox row published.
5. If the worker crashes, retry with the same `event_id`.
6. Consumers deduplicate by `event_id`.

~~~mermaid
flowchart LR
    A[Authentication action] --> T[Database transaction]
    T --> S[(Account/session state)]
    T --> O[(Audit outbox row)]
    O --> P[Outbox publisher]
    P --> Q[Durable broker]
    Q --> C[Validated consumer]
    C --> L[(Audit store)]
    C --> D[Detection engine]
~~~

An outbox does not automatically yield exactly-once across every system. The typical guarantee is at-least-once; consumers must be idempotent. Define outbox retention, handle poison messages, and alert when publish backlogs grow.

### 8.3. Event Producer Authentication

Collectors must not trust events solely because requests come from an internal network. Use service identity/mTLS or suitable workload identity; restrict which event types each producer may emit; validate schema, size, timestamp range, and source metadata. Never let client browsers submit `login.success` or `session.revoked` events as audit evidence.

## 9. Ingestion, Normalization, and Storage Pipeline

Reference pipeline:

~~~mermaid
flowchart TD
    P[Identity / MFA / Token / Session / Recovery producers] --> G[Authenticated ingestion gateway]
    G --> V[Schema validation + redaction]
    V --> Q[Durable queue]
    Q --> N[Normalize + deduplicate]
    N --> A[(Append-only audit store)]
    N --> S[SIEM / detection engine]
    S --> AL[Alert router]
    AL --> C[Case management / on-call]
    A --> I[Investigation and reporting]
~~~

### 9.1. Ingestion Gateway

The gateway should:
- Authenticate producers.
- Validate schema/version and event type allowlist.
- Enforce size, rate, and field cardinality limits.
- Reject or quarantine invalid events.
- Attach `observed_at` and ingestion metadata.
- Redact/drop disallowed fields.
- Return explicit statuses to producers and monitor rejections.

Never silently drop schema-invalid events. Quarantine needs narrow access and short retention; quarantined payloads must also be redacted.

### 9.2. Queue and Consumer

- Use durable queues for auditable events.
- Include retry/backoff and dead-letter queues.
- Monitor queue depth, oldest message age, and publish failures.
- Consumers deduplicate using `event_id`.
- Handle late and out-of-order events by `occurred_at`/correlation.
- Never assume arrival order matches business order.
- Maintain a replay procedure and test for duplicates post-replay.
- Cap retries so poison events do not block entire partitions.

### 9.3. Audit Store

The audit store needs:
- Encryption in transit and at rest.
- Append-only or immutable retention where appropriate.
- Separation of ingest, query, export, retention admin, and deletion permissions.
- Auditing of all reads/exports and policy changes.
- Indexing by event type, subject reference, time, correlation, and tenant.
- Independent backups and restore tests.
- Retention by purpose, risk, and legal obligations.
- Legal hold and policy-driven deletion processes.

Do not retain all events forever. Separate security audits, operational telemetry, and analytics to apply distinct retention/access policies.

## 10. Integrity and Traceability

Audits are valuable only when investigators have grounds to trust records have not been silently altered or deleted.

Controls:
- Append-only storage or WORM/retention locks per requirements.
- Separation of duties among producer, storage administrator, and investigator.
- TLS in transit and encryption at rest.
- Auditing of access, exports, deletes, retention changes, and permission changes.
- Synchronized clocks and drift monitoring.
- Hashes/checkpoints/signatures if the threat model demands tamper evidence.
- Backups in independent failure domains with restore drills.

### 10.1. Illustrative Hash Chain

~~~text
record_hash[i] =
    H(canonical_event[i] || record_hash[i-1])
~~~

A hash chain can detect tampering within the sequence, yet if an attacker controls the entire store and can rewrite the chain, a hash chain alone is insufficient. Independent checkpoints, protected signing keys, or immutable storage are needed. Do not claim logs are tamper-proof; accurately describe actual guarantees.

### 10.2. Chain of Custody

When opening an incident:
- Record incident ID and evidence collector.
- Keep original copies read-only.
- Record export timestamps, queries, and data scope.
- Hash evidence packages if required.
- Log every copy, transfer, and access.
- Never edit original events to add notes; create separate analyst notes.
- Separate facts, hypotheses, and conclusions.

## 11. Building Detection Rules

Detection rules turn event streams into signals requiring review. Each rule must specify input events, window, grouping key, threshold/baseline, exclusions, severity, confidence, owner, and runbook.

### 11.1. Login Failure Burst

Detects many failures against one account in a short period.

| Attribute | Illustrative Design |
| --- | --- |
| Input | `authentication.login.failure` |
| Window | 5 minutes |
| Grouping | `subject_ref` + `client_id` |
| Threshold | e.g., 10 failures within window |
| Severity | Medium, escalating with context |
| Follow-up | Check source diversity and whether success followed |

Do not treat 10 as a universal production threshold. Tune against baselines, tenants, clients, traffic, and existing rate limits.

### 11.2. Password Spraying / Credential Stuffing

Detects one source or source group probing many accounts in a short period.

- Group by source reference, client, and time window.
- Count distinct subjects rather than just total requests.
- Combine failure rates with successes following failure bursts.
- Compare by ASN/network reputation if policy allows.
- Reduce false positives from NAT, corporate proxies, test traffic, and shared devices.
- Do not rely solely on IP since botnets distribute sources.

### 11.3. MFA Fatigue

Detects repeated denied/timed-out challenges followed by an approval.

- Input: `mfa.challenge.issued`, `denied`, `expired`, `approved`.
- Group: `subject_ref`, `factor_ref`, and login correlation.
- Window: short period per policy.
- Signal: challenge count, deny/timeout count, approval after anomalous sequence.
- Response: cooldown, alternate step-up, or alert; do not lock accounts by default.
- Context: app/client, challenge age, device reference, and risk decision.

### 11.4. Security Changes After Risky Login

Correlate events:
- `login.success` from a new context or high risk score.
- `recovery_contact.changed`.
- `identity.linked`.
- Passkey/MFA factor enrolled.
- Session/token created.
- Sensitive API access immediately afterward.

A single change may be legitimate. A combination within the same flow/time window increases severity and warrants review.

### 11.5. Refresh Token Reuse

When a rotated refresh token is reused:
- Emit `refresh_token.reuse_detected`.
- Group by `token_family_ref`, `client_id`, and `subject_ref`.
- Revoke family/grant per token policy.
- Alert authorization server owner.
- Inspect related session/API activity.
- Never include token values in alerts.

### 11.6. Unusual Privileged Actions

Monitor:
- Admin resetting MFA or recovery factors.
- Authentication policy modifications.
- Creating/revoking API keys or grants.
- Identity link changes.
- Bulk account unlocks.
- Exporting audit data or altering retention/permissions.

Alerts need actor, subject, target reference, reason/approval reference, and policy version. Severity increases if executed outside change windows, lacking approval, or affecting multiple accounts.

### 11.7. Audit Pipeline Health

Missing events are also a security signal. Monitor:
- Unusual producer silence.
- Outbox backlog.
- Queue lag and dead-letter counts.
- Spikes in schema rejections.
- Collector authentication failures.
- Unusual event drops or duplicates.
- Detection engine falling behind.
- Alert router delivery failures.

You cannot trust “zero login failures” if producers stopped emitting events. Pipeline health must be monitored independently.

## 12. Detection Query Examples

The queries below are SQL pseudocode expressing logic; syntax and window functions must be adapted to the actual SIEM or database.

### 12.1. Login Failures by Account

~~~sql
SELECT
    subject_ref,
    client_id,
    COUNT(*) AS failures,
    MIN(occurred_at) AS first_seen,
    MAX(occurred_at) AS last_seen
FROM authentication_events
WHERE event_type = 'authentication.login.failure'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '5 minutes'
GROUP BY subject_ref, client_id
HAVING COUNT(*) >= 10;
~~~

### 12.2. Password Spraying by Source

~~~sql
SELECT
    source_ref,
    client_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT subject_ref) AS distinct_accounts
FROM authentication_events
WHERE event_type = 'authentication.login.failure'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY source_ref, client_id
HAVING COUNT(DISTINCT subject_ref) >= 20;
~~~

### 12.3. MFA Fatigue Signal

~~~sql
SELECT
    subject_ref,
    correlation_id,
    SUM(CASE WHEN event_type IN
        ('mfa.challenge.denied', 'mfa.challenge.expired')
        THEN 1 ELSE 0 END) AS rejected_challenges,
    SUM(CASE WHEN event_type = 'mfa.challenge.approved'
        THEN 1 ELSE 0 END) AS approvals
FROM authentication_events
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY subject_ref, correlation_id
HAVING SUM(CASE WHEN event_type IN
    ('mfa.challenge.denied', 'mfa.challenge.expired')
    THEN 1 ELSE 0 END) >= 5
   AND SUM(CASE WHEN event_type = 'mfa.challenge.approved'
    THEN 1 ELSE 0 END) >= 1;
~~~

### 12.4. Credential Change After Login

~~~sql
SELECT
    l.subject_ref,
    l.correlation_id,
    l.occurred_at AS login_time,
    c.event_type AS security_change,
    c.occurred_at AS change_time
FROM authentication_events l
JOIN authentication_events c
  ON c.subject_ref = l.subject_ref
 AND c.occurred_at BETWEEN l.occurred_at
                       AND l.occurred_at + INTERVAL '15 minutes'
WHERE l.event_type = 'authentication.login.success'
  AND l.risk_level IN ('high', 'critical')
  AND c.event_type IN (
      'recovery_contact.changed',
      'identity.linked',
      'credential.passkey.enrolled',
      'mfa.factor.enrolled'
  );
~~~

This query only illustrates correlation; production must handle duplicate events, parallel login flows, tenant boundaries, and late arrivals. If `correlation_id` is not preserved across services, use an appropriate transaction reference rather than blindly joining by account and time alone.

### 12.5. Refresh Token Reuse

~~~sql
SELECT
    subject_ref,
    token_family_ref,
    client_id,
    occurred_at
FROM authentication_events
WHERE event_type = 'token.refresh_token.reuse_detected'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '1 hour';
~~~

Reuse events should be emitted by the authorization server where token lineage is checked. The detection engine should not infer reuse by storing or comparing raw tokens.

## 13. Alert Design and Routing

An alert is a call to action. A good alert states clearly what happened, why it matters, what evidence supports it, who is responsible, and what next step to take.

### 13.1. Alert Payload

| Field | Content |
| --- | --- |
| `alert_id` | Unique ID for deduplication. |
| `rule_id`/`rule_version` | Rule generating the alert. |
| `created_at` | Alert creation timestamp. |
| `severity` | Informational/Low/Medium/High/Critical per internal taxonomy. |
| `confidence` | Confidence of the detection. |
| `subject_ref` | Affected account/tenant. |
| `actor_ref` | Actor if identified. |
| `event_refs` | Supporting event references. |
| `time_window` | Analyzed time interval. |
| `summary` | Brief description without secrets. |
| `reason` | Why the rule matched. |
| `recommended_action` | Triage/runbook step. |
| `owner`/`team` | Responsible team. |
| `case_ref` | Associated incident/case if opened. |

Never send raw tokens, cookies, OTPs, full emails, or sensitive payloads into notification channels. Alerts can link to access-controlled evidence queries.

### 13.2. Severity and Confidence

Severity reflects potential impact; confidence reflects strength of evidence. The two values are not identical.

| Severity | Example | Action |
| --- | --- | --- |
| Critical | Refresh token reuse with account takeover signs; unapproved privileged change | Page security on-call immediately, contain per runbook. |
| High | MFA fatigue followed by security factor change from risky context | Urgent triage, evaluate controlled step-up/revocation. |
| Medium | Login failure burst or multiple accounts probed | Monitor, review rate limits/risk rules. |
| Low/Info | New browser/device or single anomalous signal | Record and correlate further. |

A high-severity but low-confidence signal may need rapid triage to verify rather than automatic destructive action. A high-confidence but low-impact event may follow normal queue handling.

### 13.3. Deduplication and Suppression

- Group alerts sharing subject/rule/time window into one case.
- Retain event counts and first/last timestamps so analysts keep context.
- Suppress only with time bounds, owners, and rationale.
- Never suppress Critical alerts solely because a similar alert existed if new events expand scope.
- Provide mechanisms to reopen cases when fresh evidence arrives.
- Never allow suppression to mask pipeline outages or producer silence.

### 13.4. Routing

| Alert Type | Primary Owner | Escalation |
| --- | --- | --- |
| Login abuse | Identity Security Operations | Identity on-call if threshold exceeded. |
| MFA fatigue | Authentication team | Security incident commander if anomalous approval occurs. |
| Token reuse | Authorization Server team | Security on-call and API owner. |
| Recovery/identity link change | Account Security team | Support lead and incident commander upon ATO. |
| Admin policy change | IAM/platform security | Security lead and approver. |
| Audit pipeline health | Observability/platform team | Security on-call on coverage gaps. |

Do not send every alert to everyone. Owner-based routing cuts noise and speeds response.

## 14. Triage Runbook for Account Takeover Alerts

Upon receiving a potential ATO alert:

1. Confirm the alert is not a test, deployment, or duplicate.
2. Check rule version, severity, confidence, and time window.
3. Build a timeline of login, MFA, session, token, recovery, identity link, and credential events.
4. Separate verified facts from hypotheses.
5. Identify actor, subject, tenant, client, session reference, and credential reference.
6. Check security changes following risky logins.
7. Review API/resource activity after the suspected timestamp.
8. Assess active tokens/sessions and revocation propagation.
9. Verify the user through a previously known independent channel.
10. Execute containment scoped to evidence; preserve audit evidence.
11. Record action, approver, timestamp, and outcome.
12. Monitor post-containment recovery, notifications, and verification tests.

Never ask users for passwords, OTPs, recovery codes, private keys, or session cookies. Never rely solely on a recently changed recovery email for verification.

## 15. Alert Pipeline and Operational Reliability

Alerts can still drop after a detection matches if routers, email, paging, or case services fail. Monitor the entire alert path:

- Detection rule execution lag.
- Match counts and suppressed counts.
- Alert creation failures.
- Notification delivery failures.
- On-call acknowledgement latency.
- Escalation timeouts.
- Case creation/closure status.
- Dead-letter queues and retry counts.
- Alert deduplication ratios.
- Rule errors/compile failures.
- Event-to-alert latency.

For Critical alerts, require delivery acknowledgements or backup channels per policy. Never equate an API 200 from a notification service with an on-call responder actually seeing the alert. Alerts need explicit states: created, delivered, acknowledged, escalated, and resolved.

### 15.1. Monitoring the Audit System Itself

| Metric | Meaning | When to Alert |
| --- | --- | --- |
| Event production rate | Are producers still emitting events? | Unusual drop vs. baseline. |
| Outbox backlog | Events awaiting publish | Continuously growing or breaching SLA. |
| Queue lag | Consumers processing slowly | Events too old before becoming searchable. |
| Schema rejections | Invalid events | Spike or new producer failing. |
| Event drops | Lost evidence | Any critical event dropped. |
| Duplicate rate | Retries or producer behavior | Unusual spike skewing counts. |
| Clock drift | Are timestamps reliable? | Producer exceeds tolerance. |
| Redaction violations | Secrets/PII leaked past policy | Critical alert and incident response. |
| Detection lag | Rules falling behind events | Breaching detection SLO. |
| Alert delivery lag | Responders notified late | Breaching acknowledgement/escalation SLO. |

Do not let one aggregate dashboard mask a critical producer going silent. Monitor each critical service and event family individually.

## 16. Access Control, Retention, and Privacy

Audit data concentrates sensitive behavioral and account info. Design access by least privilege.

- Producers can write only permitted event types.
- Analysts read only data needed for their case/role.
- Exports require approval or auditing per policy.
- Storage administrators cannot implicitly modify events.
- Retention administrators and investigators should be separate roles where appropriate.
- Every query, export, deletion, and policy change is audited.
- Encrypt storage, transport, and backups.
- Pseudonymize subject/network references when direct identifiers are unnecessary.
- Set retention by event type, purpose, and legal obligations.
- Delete on schedule across primary stores, indices, replicas, exports, and analytical copies.
- Legal holds need owners, rationale, and end dates.

Never keep events indefinitely “just in case.” Involve privacy reviews when adding network, device, location, or user behavior fields.

## 17. Phased Implementation Plan

A sound rollout starts with high-security-value flows and expands once schemas/pipelines stabilize.

### Phase 1 — Inventory and Contracts

1. List authentication flows and owning services.
2. Select event taxonomy and semantics.
3. Finalize schema versions, enums, references, and privacy classifications.
4. Determine which events must be durable prior to commit.
5. Define producer authentication and consumer contracts.
6. Review threat model and data retention.

**Deliverable:** event catalog, schema contracts, data classification, and ownership map.

### Phase 2 — Instrument Producers

1. Emit events at login, MFA, passkey, token, session, recovery, and admin decision points.
2. Write events to transactional outboxes for critical state changes.
3. Generate stable `event_id` and `correlation_id`.
4. Redact secrets at the source.
5. Write contract tests and schema validation.
6. Verify actor/subject/target semantics.

**Deliverable:** producer event coverage and tests proving no secrets are logged.

### Phase 3 — Ingest and Store

1. Authenticate producers.
2. Validate schema/version and cap payloads.
3. Attach `observed_at`.
4. Push to durable queues.
5. Normalize and deduplicate.
6. Persist to audit store with encryption, access controls, and integrity.
7. Configure backups, restores, retention, and access auditing.

**Deliverable:** replayable pipeline measuring lag and detecting event loss.

### Phase 4 — Detection and Alerting

1. Prioritize rules from threat model.
2. Build queries/rules and test datasets.
3. Set thresholds/baselines, grouping, suppression, and severity.
4. Build alert payloads with evidence references.
5. Route to owners/on-call and case services.
6. Write runbooks, escalation, and acknowledgement workflows.
7. Measure false positives/negatives and tune under review.

**Deliverable:** rule catalog, alert routes, runbooks, and dashboards.

### Phase 5 — Tabletop and Production Readiness

1. Simulate credential stuffing, MFA fatigue, and token reuse.
2. Simulate queue, collector, and notification outages.
3. Test redaction, duplicates, out-of-order delivery, and tamper evidence.
4. Measure event-to-alert latency and response time.
5. Drill restores/replays.
6. Review privacy, access, and retention.
7. Finalize owners, SLOs, and release gates.

**Deliverable:** test evidence, incident exercise report, and go-live checklist.

## 18. Detailed Practice: Implementing for StudyHub

### 18.1. Input Requirements

The team handles these flows:
- Password login + optional MFA.
- Passkey assertion.
- TOTP enrollment/removal.
- Push challenge approve/deny.
- Refresh token rotation/reuse.
- Session create/revoke/logout.
- Recovery contact change/account recovery.
- Identity link/unlink.
- Admin MFA reset and authentication policy changes.
- Course API access to sensitive materials.

Create an event catalog for each flow. For each event, document producer, trigger, actor, subject, target, outcome, reason code, correlation strategy, required durability, and privacy classification.

### 18.2. Sample Event Catalog Design

| Event | Producer | Trigger | Durability | Alert Candidate |
| --- | --- | --- | --- | --- |
| `login.failure` | Identity Service | Password/MFA flow ends in failure | Durable queue | Yes, by correlation/window. |
| `login.success` | Identity Service | Authentication policy completes | Durable audit | No by default; used for correlation. |
| `mfa.challenge.issued` | MFA Service | Challenge generated/sent | Durable event | Yes on burst. |
| `mfa.challenge.denied` | MFA Service | User denies | Durable event | Yes on fatigue pattern. |
| `passkey.enrolled` | Passkey Service | Credential verified and persisted | Audit before/with commit | Yes on high-risk login. |
| `refresh_token.reuse_detected` | Authorization Server | Token lineage detects reuse | Critical durable | Yes, High/Critical. |
| `session.revoked` | Session Service | Session revoked | Critical durable | Yes on propagation breach. |
| `recovery_contact.changed` | Recovery Service | Contact change committed | Critical durable | Yes in risky context. |
| `identity.linked` | Identity Link Service | Link committed | Critical durable | Yes for new actor/session. |
| `admin.authentication_policy.changed` | Admin Service | Policy change committed | Critical durable | Yes, High/Critical. |

### 18.3. Defining Rules and Tests

For each rule, create a record containing:
- Rule ID and version.
- Detection objective.
- Event types and schema versions.
- Window, grouping key, and threshold.
- Exclusions/suppression.
- Severity and confidence.
- Automated actions if any, with safety guards.
- Owner, runbook, and escalation.
- Positive tests, negative tests, and expected alerts.

Example MFA fatigue rule:
- Positive: same subject sees multiple challenge denies/expirations followed by an approval inside the window.
- Negative: user experiences two network retries without anomalous approval.
- Expected: single grouped alert containing event references and no OTPs.
- Response: analyst verifies user and transaction; policy may enforce cooldown or demand a phishing-resistant factor.

### 18.4. Implementation Status Worksheet

| Item | Sample Status | Required Evidence |
| --- | --- | --- |
| Event catalog | Not run | Reviewed catalog with explicit owners. |
| Schema contracts | Not run | Schema versions and contract tests. |
| Producer coverage | Not run | Sample events from every service. |
| Secret redaction | Not run | Zero marker hits across pipeline. |
| Durable outbox | Not run | Crash/retry tests and backlog metrics. |
| Audit store integrity | Not run | Access controls, integrity checks, and restore tests. |
| Detection rules | Not run | Positive/negative tests per rule. |
| Alert routing | Not run | Delivery/acknowledgement tests. |
| Runbooks | Not run | Owner, triage, containment, and escalation. |
| Privacy/retention | Not run | Field reviews, retention, and deletion evidence. |
| Tabletop | Not run | Timeline, decisions, and action items. |

This worksheet is a template for learners to complete after execution. Never mark PASS without evidence.

## 19. End-to-End Acceptance Test Suite

| ID | Scenario | Expected Result |
| --- | --- | --- |
| AUD-01 | Password login succeeds | Factor success and login success events match semantics. |
| AUD-02 | Wrong password | Failure event has reason code; no password logged. |
| AUD-03 | MFA pending | No `login.success` emitted before policy completes. |
| AUD-04 | MFA deny/expire | Distinct events for denied/expired. |
| AUD-05 | Passkey enroll | Actor/subject/credential reference and outcome accurate; no private key. |
| AUD-06 | TOTP enrollment | Seed/QR/OTP absent from logs or queues. |
| AUD-07 | Refresh rotation | Token family reference logged; raw tokens omitted. |
| AUD-08 | Refresh token reuse | Durable critical event and alert created. |
| AUD-09 | Session revoke | Revoke event logged; replayed session rejected. |
| AUD-10 | Recovery contact change | Actor/subject and old/new contact handling obey privacy policy. |
| AUD-11 | Identity link | Issuer/subject reference logged; no raw ID token. |
| AUD-12 | Admin reset MFA | Admin actor, user subject, and approval reference present. |
| AUD-13 | Producer crashes after DB commit | Outbox emits event after restart; zero events lost. |
| AUD-14 | Publisher retry | Stable `event_id`; consumer deduplicates. |
| AUD-15 | Duplicate message | No duplicate logical audit records or alerts created. |
| AUD-16 | Out-of-order events | Timeline orders by `occurred_at`/correlation, not arrival order. |
| AUD-17 | Unknown schema version | Audited reject/quarantine; no silent drop. |
| AUD-18 | Raw secret marker | Marker absent from storage, SIEM, alerts, and artifacts. |
| AUD-19 | Collector auth fails | Producers cannot spoof; rejection recorded. |
| AUD-20 | Queue outage | Outbox backlog measured; critical events not silently dropped. |
| AUD-21 | Audit store tamper attempt | Integrity/immutable controls detect or block per guarantee. |
| AUD-22 | Unauthorized analyst | Query/export denied and audit access event created. |
| AUD-23 | Retention expiry | Events purged per policy across store/indices/replicas. |
| AUD-24 | Login failure burst | Rule matches and alerts deduplicate. |
| AUD-25 | Password spraying | Rule counts distinct accounts and does not rely solely on IP. |
| AUD-26 | MFA fatigue | Alert includes challenge references and no OTPs. |
| AUD-27 | Security change after risky login | Correlation alert includes event timeline. |
| AUD-28 | Token reuse | Alert routes to authorization owner and runbook. |
| AUD-29 | Privileged policy change | High/critical alert per policy with actor and approval. |
| AUD-30 | Silent producer | Pipeline health alert catches coverage gap. |
| AUD-31 | Detection engine lag | Detection SLO breach triggers alert. |
| AUD-32 | Notification delivery fails | Alert retried/escalated per delivery policy. |
| AUD-33 | Duplicate alerts | Suppression/dedup preserves evidence and keeps severity escalations. |
| AUD-34 | Alert acknowledged | Case transitions state and records actor/time. |
| AUD-35 | ATO tabletop | Analysts reconstruct timeline, contain, and recover per runbook. |
| AUD-36 | Backup restore | Integrity verified; revoked state is not resurrected. |

### 19.1. End-to-End PASS Criteria

Tests must verify more than an event appearing at the producer. Prove:
1. Event emitted with accurate semantics.
2. Event contains no out-of-policy secrets/PII.
3. Event reaches durable store within SLO.
4. Duplicates/retries do not skew outcomes.
5. Detection rules match accurately.
6. Alerts route and receive acknowledgement.
7. Analysts have sufficient evidence to triage.
8. Runbooks drive correct actions with auditing.
9. Revocation/containment takes effect across relevant services/regions.
10. Recovery does not reopen old access paths.

## 20. Measuring Effectiveness

Track audit and alert quality through metrics:

| Metric | Interpretation | Target |
| --- | --- | --- |
| Event coverage | Ratio of expected events actually received | Zero gaps on critical events. |
| Event durability | Ratio of critical events durably persisted | Meets defined SLO. |
| Event-to-search latency | Time from `occurred_at` to searchable | Fast enough for threat window. |
| Detection latency | Time from initial event to rule match | Within detection SLO. |
| Alert delivery latency | From alert creation to delivery/ack | Meets on-call policy. |
| False positive rate | Alerts needing no action post-triage | Reduce without missing threats. |
| False negative rate | Threat scenarios producing no alert | Measured via simulations/tabletops and incident reviews. |
| Duplicate alert rate | Redundant alerts for same pattern | Reduce noise while preserving fresh escalations. |
| Mean time to acknowledge | Time to claim alert | Per severity/on-call target. |
| Mean time to contain | Time to limit blast radius | Per incident class. |
| Redaction violations | Secrets/PII logged against policy | Target zero. |
| Audit query auditability | Queries/exports logged | 100% per policy. |

Never optimize by mechanically lowering alert volume. Fewer alerts might reflect sharper detection or silent event loss. Always evaluate alongside event coverage, simulation results, and pipeline health.

## 21. Common Implementation Mistakes

- **Logging only login success/failure:** misses factor changes, recovery, tokens, sessions, and admin actions.
- **Emitting events from frontend:** clients can spoof outcomes.
- **Conflating password success with login success:** wrong semantics while MFA is pending.
- **Missing actor/subject:** cannot tell who acted on whose behalf.
- **Missing `event_id`:** cannot deduplicate retries.
- **Single timestamp:** hard to separate transport lag from clock skew.
- **Logging raw tokens/OTPs/cookies:** turns the audit store into a credential vault.
- **Dashboard-only redaction:** secrets already landed in storage.
- **No outbox:** events lost when processes crash between state commit and publish.
- **Assuming exactly-once:** duplicates corrupt counts and flood alerts.
- **Ignoring out-of-order events:** distorted timelines.
- **Not monitoring producer silence:** assuming zero attacks while logs are missing.
- **Static thresholds:** trigger false positives or miss slow attacks.
- **Grouping solely by IP:** NAT/VPN/botnets degrade accuracy.
- **Alerts without owners/runbooks:** nobody takes responsibility.
- **Alerts containing PII/secrets:** notification channels become data leaks.
- **Indefinite suppression:** masks fresh signals.
- **Un-audited analyst access:** evidence can be abused.
- **Infinite retention:** increases privacy risk and cost.
- **Untested restores:** revocation state or evidence can be lost.
- **Not tracking alert acknowledgement:** alerts fire into a void.

## 22. References and Further Reading

- **OWASP Logging Cheat Sheet:** what to/not to log, log protection, and event design.
- **OWASP Authentication Cheat Sheet:** passwords, MFA, re-authentication, and account controls.
- **OWASP Multifactor Authentication Cheat Sheet:** enrollment, recovery, and factor management.
- **OWASP Session Management Cheat Sheet:** session lifecycle, rotation, and invalidation.
- **OWASP OAuth 2.0 Cheat Sheet:** token, redirect, and refresh-token protection.
- **NIST SP 800-92 — Guide to Computer Security Log Management:** collection, analysis, protection, and log operations.
- **NIST SP 800-53 — Security and Privacy Controls:** audit generation, review, protection, and accountability.
- **NIST SP 800-61 — Incident Response:** preparation, detection, containment, recovery, and lessons learned.
- **OpenTelemetry Logs Data Model:** timestamps, resources, trace correlation, and structured logs.
- **RFC 6749, RFC 7009, and RFC 7662:** OAuth token issuance, revocation, and introspection.
- **OpenID Connect Core:** issuer, subject, nonce, and identity validation.
- **WebAuthn specification:** passkey registration and assertion verification.
- **SIEM/detection engineering documentation:** correlation, rule testing, alert lifecycles, and case management.

In real implementations, verify standard versions and platform documentation. Event schemas, retention, thresholds, alert routes, and runbooks must be reviewed against organizational threat models, real data, and privacy policies. Thresholds in this lesson are educational examples, not default production settings.

**Conclusion:** Setting up auditing and alerting is an unbroken chain from event producer to response action. Events must emit at decision points with stable schemas and correlation, zero secrets, durable transport/storage, and traceability. Detection rules need multi-signal correlation, calibrated thresholds, explicit owners, and runbooks. Only by testing event coverage, redaction, integrity, detection, alert delivery, and containment can a system prove its ability to detect and handle authentication abuse.
