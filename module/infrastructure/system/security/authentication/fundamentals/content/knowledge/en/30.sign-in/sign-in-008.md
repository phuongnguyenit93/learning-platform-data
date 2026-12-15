# Login audit — Recording and monitoring sign-in events securely

> **Chapter:** Sign-in  
> **Topic:** Login audit  
> **Scope:** Security Authentication Fundamentals — recording authentication and sign-in session events, preserving audit trails, detecting credential abuse, supporting incident investigations, and protecting personal data.

## Learning objectives

After this lesson, you can:

1. Explain the purpose of login auditing and distinguish audit trails from debug logs, application telemetry, and business events.
2. Build an event taxonomy covering login success, failure, MFA, step-up, recovery, credential changes, and session lifecycle.
3. Design an event schema with timestamps, outcomes, reason codes, subject references, clients, devices, tenants, and correlation IDs.
4. Identify data to record, data to exclude, and ways to minimize personal data.
5. Protect the integrity, access controls, and retention lifecycle of audit logs.
6. Build detection rules for password spraying, credential stuffing, MFA fatigue, account takeover, and session anomalies.
7. Design investigation and response workflows backed by audit evidence.
8. Test completeness, accuracy, tamper resistance, and redaction in login audits.

## 1. What is login audit?

**Login audit** is the structured recording of events related to the authentication process and sign-in lifecycle so teams can answer: who or which principal attempted to sign in, when, through which application, using which method, what the outcome was, and what decision the system made.

Auditing does not record only successful logins. Failures, step-up checks, MFA challenges, credential changes, recovery, account locks, and session creations and revocations can all provide crucial investigative clues.

Example: An account records 80 failed logins from multiple sources followed by one successful login on a new device. If the system only logs login successes, security teams lose the evidence chain showing possible credential stuffing prior to attacker access.

Login audits serve:

- **Accountability:** identifying the actor, subject, and system that executed decisions;
- **Detection:** spotting anomalous login behavior or broad attacks;
- **Incident response:** reconstructing timelines, blast radius, and actions taken;
- **Compliance:** demonstrating access controls per policy or regulatory mandates;
- **Operations:** troubleshooting misconfigurations, IdP outages, MFA failures, session issues, and integrations;
- **Forensics:** preserving evidence for post-incident investigations.

Audits are valuable when events are emitted at authoritative enforcement points, carry consistent semantics, are protected from unauthorized modification/deletion, and correlate with related events.

## 2. Distinguishing audit trails, application logs, and telemetry

All data types may flow into a shared logging platform, yet their purposes and standards differ.

| Data type | Purpose | Example | Key requirement |
| --- | --- | --- | --- |
| **Security audit trail** | Evidence of security events and decisions | Login success, MFA failure, credential revoked | Accurate, authoritative source, integrity, and retention |
| **Application log** | Operations and debugging app errors | Timeout calling token endpoint | Error context, no secret leaks |
| **Telemetry/metrics** | Measuring trends and performance | Login latency, failure rate | Aggregatable, avoid excessive identifier collection |
| **Business event** | Recording business outcomes | User completes onboarding | Bound to business workflows and transactions |
| **Access log** | Recording HTTP/API gateway requests | Method, route, status code | Does not replace authentication audits |

An HTTP 200 on a callback endpoint does not prove sign-in succeeded. An application log reading “user logged in” is likewise insufficient if it cannot show which verified credential produced the decision and which subject it bound to.

### Record at authoritative server components

Critical audits must be emitted at the component making the actual decision: authentication service, OIDC/SAML callback verifier, MFA verifier, session service, or identity lifecycle service. Clients may send supporting telemetry, yet must never self-assert authentication results.

Never trust browser events like `authenticated=true`, `mfa_passed=true`, or `device_trusted=true` without server-verified proof. Client events can help measure UX, but must be tagged by source and excluded from security decision evidence.

## 3. Scope of events to record

A sound taxonomy covers both sign-in flows and changes affecting future sign-in capability.

| Category | Suggested events | Why needed |
| --- | --- | --- |
| **Authentication attempt** | `login.started`, `login.succeeded`, `login.failed` | Reconstruct sign-in attempt sequences and outcomes |
| **Password** | `password.verify.failed`, `password.changed`, `password.reset` | Detect credential stuffing and anomalous changes |
| **MFA** | `mfa.challenge.sent`, `mfa.challenge.succeeded`, `mfa.challenge.failed`, `mfa.factor.added/removed` | Detect push fatigue, OTP abuse, and factor tampering |
| **Passkey/WebAuthn** | `passkey.assertion.succeeded/failed`, `passkey.registered/removed` | Track phishing-resistant credentials |
| **Federation/SSO** | `oidc.callback.validated/rejected`, `saml.response.accepted/rejected` | Investigate issuer, signature, audience, and replay errors |
| **Step-up** | `step_up.requested/succeeded/failed` | Know which actions required fresh authentication |
| **Recovery** | `recovery.started/approved/denied/completed` | Detect takeovers via recovery workflows |
| **Account protection** | `account.locked/unlocked`, `risk.blocked` | See which protective measures fired |
| **Session** | `session.created/refreshed/revoked/expired` | Link logins to subsequent access |
| **Credential lifecycle** | `credential.added/removed/revoked`, `password_reset` | Track changes in authentication capability |
| **Administrative action** | `admin.login`, `admin.step_up`, `admin.factor.reset` | Track privileged operations |

Not every system needs every event name above. Define a fitting taxonomy and keep semantics stable across versions.

### Distinguish attempt, success, and session

- **login.started:** a login transaction was initialized;
- **login.failed:** a verification or policy evaluation failed;
- **login.succeeded:** identity was verified and sign-in accepted;
- **session.created:** an application session was actually issued;
- **session.revoked:** a session was invalidated.

Do not merge login success and session creation into one event if they can fail independently. For instance, succeeding at OIDC verification yet failing session creation must be diagnosable separately.

## 4. Designing the event schema

Audit events should follow a consistent, versioned, queryable schema. Avoid logging unstructured strings like “Login failed for user”.

### Core fields

| Field | Meaning |
| --- | --- |
| event_id | Unique ID of the event |
| event_name | Event name per taxonomy |
| event_version | Schema version |
| occurred_at | Timestamp when the event actually occurred |
| recorded_at | Timestamp when the audit collector recorded it |
| outcome | `success`, `failure`, `denied`, `challenged`, or `unknown` |
| reason_code | Stable internal reason code containing no secrets |
| source_service | Component that emitted the event |
| environment | `production`, `staging`, or named environment |
| tenant_id | Tenant resolved from trusted context |
| subject_ref | Reference/pseudonym of the account or principal |
| actor_ref | Actor executing the action if distinct from subject |
| client_id/app_id | Involved application or OAuth/OIDC client |
| interaction_id | ID linking steps in the same transaction |
| correlation_id/trace_id | Links events across services |
| session_ref | Session reference, never cookie/session secret |
| credential_ref | Credential reference ID, never credential value |
| device_ref | Device reference from registry |
| auth_context | Verified method and assurance |
| risk_decision | Policy/risk evaluation result and version |

### Example JSON event

`````````json
{
  "event_id": "evt-9f3c21",
  "event_name": "auth.login.failed",
  "event_version": 1,
  "occurred_at": "2026-11-22T06:30:12.481Z",
  "recorded_at": "2026-11-22T06:30:12.503Z",
  "outcome": "failure",
  "reason_code": "INVALID_CREDENTIAL",
  "source_service": "identity-auth",
  "environment": "production",
  "tenant_id": "tenant-42",
  "subject_ref": "usr-ref-7b2a",
  "actor_ref": "usr-ref-7b2a",
  "client_id": "staff-portal",
  "interaction_id": "login-flow-41d8",
  "correlation_id": "trace-a12f",
  "session_ref": null,
  "credential_ref": "cred-ref-91ac",
  "device_ref": "device-ref-82bc",
  "auth_context": {
    "method": "password",
    "factor_count": 1,
    "assurance_policy": "baseline-v3"
  },
  "risk_decision": {
    "result": "allow_retry",
    "policy_version": "login-risk-12"
  }
}
`````````

This example only illustrates the schema. References must be system-generated and avoid directly exposing identifying data unnecessarily. Failure events must never contain submitted wrong passwords, OTPs, tokens, or user-entered secrets.

### occurred_at vs. recorded_at

Two timestamps detect delayed or buffered events:

- `occurred_at` is when the source recorded the action;
- `recorded_at` is when the collector received or persisted the event.

Synchronize clocks across services via trusted time sources, store in UTC, and retain appropriate precision. Do not overwrite source timestamps silently without preserving discrepancy info; if clock drift is large, flag it for investigation.

## 5. What to record and what never to record?

Audits need enough context for investigation, yet over-collection increases exposure if logs are accessed without authorization.

### Typically useful data

- Pseudonymized subject/account reference;
- Tenant, application/client, and service;
- Event name, outcome, reason code;
- Occurrence and recording timestamps;
- Verified authentication method and assurance;
- Credential reference, device reference, session reference;
- IP or network context when justified and allowed by policy;
- Normalized user agent/platform at needed granularity;
- Correlation/interaction IDs;
- Risk decision, policy version, and denied action;
- Administrative actor and approval reference if applicable.

### Never log raw secrets or credentials

Do not log:

- Passwords, password hashes, or security answers;
- OTPs, TOTP seeds, recovery codes, or backup codes;
- Passkey private keys, WebAuthn authenticator secrets, or raw credential material;
- Authorization headers, bearer tokens, access tokens, refresh tokens, or ID tokens;
- Session cookies, secret session IDs, or CSRF tokens;
- Authorization codes, PKCE code verifiers;
- Raw SAML assertions/responses unless under approved investigative need with special safeguards;
- Private keys, client secrets, API keys, or certificate private material;
- Recovery form contents or sensitive identity-proofing documents.

To link events, use safely designed credential IDs, session references, or token fingerprints. Never roll your own hash of tokens/passwords for logs: weak or guessable hashes still risk probing and correlation exposure.

### IP, device, and personal data

IPs, user agents, locations, device serials, and hostnames can constitute personal or sensitive data depending on context. Collect only with clear security purpose, restricted access, and bounded retention. Use network prefixes, ASNs, coarse locations, or pseudonymous device references when sufficient for detection.

Never equate IP addresses with user identity. NATs, VPNs, proxies, mobile networks, and shared devices put many users behind one address or device.

## 6. Reason codes and user-facing messages

Reason codes should carry stable semantics for analysis and investigation:

| Reason code | Internal meaning |
| --- | --- |
| INVALID_CREDENTIAL | Invalid credential |
| ACCOUNT_DISABLED | Account is disabled |
| ACCOUNT_LOCKED | Account is locked |
| MFA_REQUIRED | Policy requires MFA |
| MFA_FAILED | MFA verification failed |
| STEP_UP_REQUIRED | Action requires elevated authentication |
| STEP_UP_STALE | Previous authentication too old |
| RISK_BLOCKED | Risk policy denied |
| ISSUER_MISMATCH | Issuer does not match trust configuration |
| AUDIENCE_MISMATCH | Token/assertion not intended for recipient |
| NONCE_MISMATCH | Nonce does not match transaction |
| REPLAY_DETECTED | Credential/challenge/response reused |
| DEVICE_NOT_COMPLIANT | Device fails policy requirements |
| RATE_LIMITED | Request exceeded limits |
| PROVIDER_UNAVAILABLE | IdP or dependent service unavailable |
| SESSION_REVOKED | Session was revoked |

Audit reason codes can be more specific than public messages. For example, the UI might say only “Unable to sign in with the provided credentials”, while internal audits distinguish invalid credentials, disabled accounts, or policy denials.

Never reveal to unauthenticated users whether an email exists, why an account is locked, or which factors are enrolled if doing so aids account enumeration. Still, internal audits require reason codes for investigation.

## 7. Correlating events via correlation and identity references

A single sign-in often traverses multiple services:

1. Browser initiates login;
2. Authentication service verifies password/passkey;
3. MFA service checks additional factor;
4. Risk engine evaluates context;
5. Session service creates session;
6. Gateway handles first post-login request.

If each service logs an unrelated local ID, investigators cannot reconstruct the chain.

### Interaction ID and correlation ID

- **interaction_id:** links steps belonging to the same login/step-up transaction;
- **correlation_id/trace_id:** links requests across services;
- **event_id:** uniquely identifies each audit event;
- **session_ref:** links login to the session and downstream activity;
- **subject_ref:** links events to the principal without recording raw identifiers.

Correlation IDs are not secrets and do not replace authentication. Never let a client supply an arbitrary ID and treat it as proof that two events belong to the same transaction; the server must generate or verify the context properly.

### Example event sequence

`````````mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as Auth service
    participant M as MFA service
    participant R as Risk engine
    participant S as Session service
    B->>A: Login request
    A-->>A: Audit login.started
    A->>A: Verify credential
    A-->>A: Audit credential verified
    A->>M: Verify MFA challenge
    M-->>A: MFA result
    M-->>M: Audit mfa.succeeded/failed
    A->>R: Evaluate context
    R-->>A: Policy decision
    R-->>R: Audit risk decision
    A->>S: Create session
    S-->>A: Session reference
    S-->>S: Audit session.created
    A-->>B: Login result
`````````

Events should share server-generated interaction IDs and correlation IDs to support timeline reconstruction.

## 8. Protecting audit log integrity

Audits hold value only if attackers or operators cannot silently alter or delete trails.

### Baseline controls

- Ship events to a centralized store over authenticated, encrypted channels;
- Enforce least privilege; services can write only to their designated streams;
- Separate permissions for log generation, querying, exporting, deletion, and retention administration;
- Use append-only or immutable/WORM storage where required;
- Monitor deletions, policy changes, and audit store access;
- Encrypt in transit and at rest;
- Maintain backups and test recovery;
- Synchronize clocks and monitor clock drift;
- Detect dropped events, collector outages, and queue backlogs;
- Audit administrative actions performed on the logging system itself.

### Hash chains or event signatures

For high-assurance requirements, use hash chains, signatures, or tamper-evident storage to detect alterations:

- Each batch carries a digest;
- Digests link to the preceding batch;
- Signing keys are isolated from the event-emitting services;
- Checkpoints are sent to an independent storage domain.

These mechanisms detect tampering, yet do not prove original events were truthful. If an event producer is compromised, an attacker can emit forged events before signing. Therefore, continue hardening sources, separating duties, and cross-checking independent systems.

### The log pipeline is also an attack surface

If collectors overload, disconnect, or misconfigure, audit gaps appear. Track metrics for:

- Events generated;
- Events accepted;
- Events rejected;
- Queue depth/lag;
- Dropped event count;
- Collector availability;
- Storage write failures;
- Schema validation failures.

Do not monitor only failed logins; also monitor whether the system is still successfully recording failed logins.

## 9. Access control and protecting audit data

Audits can reveal user behavior, IPs, devices, tenants, and account statuses. Access must be restricted.

### Suggested roles

| Role | Appropriate permissions |
| --- | --- |
| Authentication service | Write events for its own service |
| SOC/security analyst | Query events within granted scope |
| Incident responder | Access detailed events within approved incidents |
| Compliance auditor | Read reports and evidence within scope |
| Log platform operator | Operate pipeline without blanket access to read all data |
| Security administrator | Manage policy, retention, and access; all changes audited |

Never allow a single account to edit events, delete archives, alter retention, and erase audit trails of those exact actions. Separation of duties reduces insider misuse risk.

Every sensitive query, export, permission change, and retention update should be logged. Tenant reports must include only that tenant's data; prevent an analyst for Tenant A from querying subjects or IPs belonging to Tenant B outside granted permissions.

## 10. Retention, privacy, and data minimization

No single audit retention period suits every organization. Retention balances investigation needs, legal requirements, privacy, cost, and sensitivity.

### Designing a retention policy

Define per event category:

- Collection purpose;
- Data classification and sensitivity;
- Duration needed for detection and investigations;
- Legal/contractual obligations;
- Who holds read access;
- Whether pseudonymization or aggregation applies after a set period;
- Legal hold procedures during incidents;
- Secure deletion upon expiration.

### Data tiering

Separate into:

- **Hot data:** recent data supporting real-time alerting and rapid investigations;
- **Warm data:** historical data queryable at higher latency;
- **Archive:** long-term retention per policy or legal hold;
- **Aggregated metrics:** summary statistics without raw identifiers.

Do not keep raw events indefinitely just because storage is available. Conversely, never purge incident-related logs while evidence preservation holds apply.

### Pseudonymization

Subject references can be generated via a mapping service or private-keyed HMAC so analysts correlate events without seeing emails/usernames directly. Manage HMAC keys, rotation, and controlled re-identification. Unkeyed hashes of emails remain vulnerable to dictionary probing.

## 11. Detecting password spraying and credential stuffing

Login audits are primary telemetry for detecting credential attacks.

### Password spraying

Attackers try one or a few common passwords across many accounts to evade per-account lockouts.

Indicators:

- One IP/network/client attempting logins across many subjects;
- Few failures per individual subject;
- Failures clustered within a similar time window or pattern;
- Occasional login successes amid failure bursts.

### Credential stuffing

Attackers test username/password pairs leaked from other services.

Indicators:

- High volume of login failures across many accounts;
- Many changing IPs or proxies;
- Repeated user-agent/device patterns;
- Occasional successes interspersed with failures;
- Logins from unfamiliar sources after failure bursts.

### Illustrative detection rule

`````````sql
SELECT
    source_network,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT subject_ref) AS targeted_accounts
FROM auth_audit
WHERE event_name = 'auth.login.failed'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY source_network
HAVING COUNT(*) >= 40
   AND COUNT(DISTINCT subject_ref) >= 15;
`````````

This is illustrative SQL; interval syntax and column names depend on the system. Thresholds like 40/15 are not universal defaults. Tune according to traffic, NATs, corporate networks, public apps, and baseline behavior.

### Never lock accounts solely by IP

One IP address can represent hundreds of users behind corporate networks or carriers. Hard IP lockouts can cause denial of service. Combine rate limits, adaptive challenges, risk scoring, credential protections, and multi-dimensional monitoring.

## 12. Detecting MFA fatigue and step-up abuse

Attackers can pressure users by sending repeated push prompts until fatigue causes an accidental approval.

Events to correlate:

- `mfa.challenge.sent`;
- `mfa.challenge.denied`;
- `mfa.challenge.expired`;
- `mfa.challenge.approved`;
- `mfa.factor.added/removed`;
- `login.failed/succeeded`;
- `step_up.requested/succeeded/failed`.

Indicators:

- Many challenges sent to the same user within a short period;
- Multiple denials/expirations preceding an approval;
- Approval occurring immediately after repeated rejections;
- Challenges originating from unfamiliar sessions/devices/networks;
- New factor enrolled right after an anomalous login;
- High-value actions following approval.

Never log OTPs or push secrets. Record challenge references, delivery channels, outcomes, timestamps, request sources, and action scopes.

Mitigations include rate limits, number matching, displaying app/action context, invalidating prior challenges, requiring user-initiated login, and adopting phishing-resistant methods.

## 13. Detecting account takeover and credential lifecycle abuse

Account takeover rarely stops at one login. Attackers often modify credentials or recovery factors to maintain persistence.

### Notable event sequence

1. Anomalous spike in login failures;
2. Login success from a new device or network;
3. MFA factor added, removed, or reset;
4. Recovery email/phone modified;
5. New session created or refreshed;
6. Access to sensitive data or high-value actions;
7. Logout or revocation of old sessions.

### Correlation rules

- Login success immediately following many failures;
- Recovery completed followed by login from a new device;
- MFA factor reset and high-value action in a short window;
- Multiple new devices added to the same account;
- One device reference sequentially trying many subjects;
- Session created despite risk denial or policy override;
- Credential revoked while session stays active.

Rules should use time windows, subject references, device references, and transaction context. Never conclude takeover from a single signal; corroborate evidence and verify.

## 14. Detecting session and federation anomalies

Login audits must link to session lifecycle and federation events to track whether logins continue to be used.

### Sessions

- Session created without a corresponding login success;
- One session reference appearing across anomalous device contexts;
- Session refreshed after account/credential revocation;
- Session remaining active after deprovisioning;
- Login succeeded yet session creation failed;
- Session ID rotation missing after re-authentication per policy.

Never log session cookies or raw session IDs. Use a distinct non-bearer session reference.

### OIDC/SAML federation

- Issuer or audience mismatch;
- Sudden spike in signature validation failures;
- State/nonce mismatch;
- SAML response/assertion replay;
- Anomalous IdP key rotation;
- Federation connection modified right before login success;
- Login from an unexpected tenant/issuer for the connection.

Federation events should preserve issuer ID, provider ID, client/RP reference, transaction ID, and reason code; never log raw ID tokens or SAML assertions.

## 15. From alert to incident response

Useful alerts provide analysts enough context to assess severity and act next.

### Suggested investigation workflow

1. Identify subject, tenant, client, and timeframe.
2. Pull the timeline of `login.started`, `login.failed`, `login.succeeded`, and MFA/step-up events.
3. Correlate `session.created` with post-login requests.
4. Inspect device/network context and credential lifecycle events.
5. Determine whether sensitive actions occurred.
6. Confirm with the user/owner via pre-registered contact channels.
7. If compromise is indicated, revoke sessions/credentials, reset factors, or disable accounts per incident policy.
8. Preserve related audits and pivot to search other subjects/devices/sessions.
9. Document decisions, operators, timestamps, and rationales.
10. Post-remediation, monitor new logins and sessions to verify anomalous activity ceased.

### Example timeline

| Timestamp | Event | Interpretation |
| --- | --- | --- |
| 09:00 | 25 `login.failed` across 18 subjects from one network | Possible password spraying |
| 09:04 | `login.succeeded` for one targeted subject | Must verify credential compromise |
| 09:05 | Multiple `mfa.challenge.sent` | Possible MFA fatigue |
| 09:06 | `mfa.challenge.succeeded` | User may have approved a prompt |
| 09:07 | `session.created` on a new device | Inspect device and owner |
| 09:09 | `recovery.factor.changed` | Persistence/account takeover risk |
| 09:12 | `high_value_action.completed` | Assess damage and revoke immediately per policy |

This timeline illustrates a single scenario. Events must be corroborated with authoritative sources before drawing conclusions.

## 16. Alerting and avoiding false positives

Detection rules must be tuned against real behavior. Anomalous events are not always attacks:

- Multiple users behind NAT can produce failures from one IP;
- Users switching phones can trigger repeated MFA failures;
- VPNs can shift apparent locations;
- IdP outages can cause widespread failures;
- Bad deployments can cause state/nonce mismatches;
- Clock skew can make tokens expire early or challenges look stale.

### Alert design

- Assign separate severity and confidence levels;
- Include reason codes and supporting evidence;
- Apply suppression/deduplication to prevent alert storms;
- Assign owners and runbooks;
- Define triage SLAs and escalation paths;
- Avoid bulk auto-locking accounts from a single unverified rule;
- Track false positives and false negatives.

For automated actions such as revoking sessions or suspending accounts, define explicit triggers, scope, rollback capability, and auditing of automated decisions.

## 17. Example investigative queries

### Finding a subject's sign-in sequence

`````````sql
SELECT
    occurred_at,
    event_name,
    outcome,
    reason_code,
    client_id,
    device_ref,
    session_ref,
    interaction_id
FROM auth_audit
WHERE subject_ref = 'usr-ref-7b2a'
  AND occurred_at >= TIMESTAMP '2026-11-22 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-11-23 00:00:00'
ORDER BY occurred_at;
`````````

### Finding successes after repeated failures

`````````sql
WITH attempts AS (
    SELECT
        subject_ref,
        occurred_at,
        event_name,
        COUNT(*) FILTER (
            WHERE event_name = 'auth.login.failed'
        ) OVER (
            PARTITION BY subject_ref
            ORDER BY occurred_at
            RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                  AND CURRENT ROW
        ) AS recent_failures
    FROM auth_audit
    WHERE event_name IN ('auth.login.failed', 'auth.login.succeeded')
)
SELECT *
FROM attempts
WHERE event_name = 'auth.login.succeeded'
  AND recent_failures >= 8;
`````````

This is illustrative SQL; window frame and `FILTER` support vary by database engine. In production, account for duplicate events, late arrivals, timezones, and retry counting.

### Finding factor changes right after login from a new device

`````````sql
SELECT
    l.subject_ref,
    l.occurred_at AS login_time,
    l.device_ref,
    c.occurred_at AS factor_change_time,
    c.event_name AS factor_event
FROM auth_audit l
JOIN auth_audit c
  ON c.subject_ref = l.subject_ref
 AND c.occurred_at >= l.occurred_at
 AND c.occurred_at < l.occurred_at + INTERVAL '30 minutes'
WHERE l.event_name = 'auth.login.succeeded'
  AND c.event_name IN (
      'auth.mfa.factor.added',
      'auth.mfa.factor.removed',
      'auth.recovery.factor.changed'
  );
`````````

This query surfaces candidates for investigation; it does not prove unauthorized activity. Verify whether the device is new against the registry/history and cross-check policy.

## 18. Audit data quality and completeness

Missing or malformed audits can cause detections to miss attacks.

### Quality controls

- Event names belong to the registered taxonomy;
- `event_version` is declared;
- `event_id` values do not duplicate;
- `occurred_at` and `recorded_at` are valid;
- `outcome` and `reason_code` use standardized values;
- Subject/tenant/client references have clear namespaces;
- Correlation IDs propagate across participating services;
- Secret redaction executes before events leave services;
- Schema validation failures are measured and alerted;
- Dropped events, queue backlogs, and collector outages are monitored.

### Cross-reconciliation

Reconcile:

- Login successes with session creations;
- Session revocations with session store state;
- MFA successes with issued challenges;
- Added credentials with enrollment transactions;
- Completed recoveries with approval workflows;
- Admin actions with change records;
- Federation successes with issuer/connection configurations.

If login successes appear without corresponding `session.created` events, investigate whether session creation failed or events were dropped. Never assume a missing event means an action did not occur.

## 19. Operational metrics

Metrics should be segmented by tenant, client, method, outcome, and reason code within access-control boundaries.

| Metric | Meaning |
| --- | --- |
| Login success rate | Share of attempts succeeding |
| Login failure rate | Failure rate by method/client/reason |
| MFA challenge failure rate | Share of MFA prompts incomplete or denied |
| Step-up completion rate | Share of step-ups completed |
| New-device login rate | Share of logins from previously unseen devices |
| Account lockout rate | Share of accounts locked per policy |
| Recovery completion rate | Share of recoveries completed |
| Session revocation latency | Time from revocation until all enforcement points reject |
| Audit event delivery lag | Latency from `occurred_at` to `recorded_at` |
| Audit event loss rate | Share of events dropped or unrecorded |
| Schema rejection rate | Share of events failing schema validation |
| Detection precision | Share of alerts confirmed actionable |

Never judge authentication health solely by login success rate. A rising success rate could reflect improved UX, yet it could also indicate relaxed policies or verifiers accepting invalid tokens. Combine metrics with security outcomes and testing.

## 20. Login audit implementation checklist

- **Event taxonomy:** Are events defined for login success/failure, MFA, step-up, recovery, credentials, and session lifecycle?
- **Authoritative source:** Are events emitted at the server/service actually verifying and deciding?
- **Schema:** Does it include event ID, version, timestamps, outcome, reason code, tenant, subject/client reference, and correlation?
- **Time:** Are UTC, clock sync, and distinction between `occurred_at` and `recorded_at` enforced?
- **Secret redaction:** Are passwords, OTPs, tokens, cookies, private keys, authorization codes, and recovery codes excluded?
- **Privacy:** Do IPs, devices, and personal data have clear purpose, access controls, and retention?
- **Integrity:** Is transport protected, storage append-only/immutable where needed, and log administration audited?
- **Access control:** Are read/export/delete permissions separated under least privilege?
- **Retention:** Are hot/warm/archive tiers, legal holds, and secure deletion defined?
- **Correlation:** Can logins, MFA, sessions, recoveries, and API activity be linked?
- **Detection:** Are rules present for spraying, stuffing, MFA fatigue, takeover, and credential lifecycle abuse?
- **False positives:** Are deduplication, tuning, runbooks, and escalations configured?
- **Pipeline health:** Are dropped events, queue lag, collector outages, and schema failures monitored?
- **Incident response:** Can analysts reconstruct timelines and revoke sessions/credentials per procedure?
- **Testing:** Have event coverage, redaction, integrity, delivery failures, and detection logic been tested?

### Self-check questions

1. Why must login audits record failures as well as successes?
2. How do audit trails differ in purpose from application logs and access logs?
3. Why must passwords, OTPs, bearer tokens, and session cookies never be logged?
4. How does `occurred_at` differ from `recorded_at`?
5. What do `interaction_id` and `correlation_id` help investigate?
6. In what patterns does password spraying differ from credential stuffing?
7. Which events help detect MFA fatigue?
8. Why does a login success event not prove a session was created?
9. What does a hash chain protect in audit logs, and what does it fail to protect?
10. Which metrics indicate an audit pipeline is losing events?

## Conclusion

**Login auditing turns the sign-in process into a verifiable, investigable sequence of events.** Systems must record successes, failures, MFA, step-up, recovery, credential changes, and session lifecycle events at authoritative enforcement points. Every event requires a stable schema, clear timestamps, reason codes, subject/client/device references, and correlation IDs—while stripping passwords, OTPs, tokens, cookies, private keys, and secrets. Audit stores must be protected with access controls, encryption, integrity checks, retention policies, and pipeline monitoring. Linking events with detection rules, session history, and credential lifecycles helps security teams detect spraying, stuffing, MFA fatigue, and account takeover earlier while reconstructing reliable timelines during incidents.
