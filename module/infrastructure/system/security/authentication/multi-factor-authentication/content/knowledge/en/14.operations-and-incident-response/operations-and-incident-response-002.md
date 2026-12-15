# Audit Logging and Protecting Authentication Data in Logs

## 1. The Real-World Problem: Too Little Logging Prevents Investigation, Too Much Exposes MFA

An employee reports an unauthorized account login at 02:15. Operations finds lines saying "`MFA success`" but cannot tell **which method was used, which session was issued, which device was added, or whether a recovery request preceded it**. The investigation stalls.

Another system logs "everything for debugging": full HTTP requests, `Authorization` headers, cookies, SMS OTPs, backup codes, and QR codes containing TOTP secrets. The logs help trace bugs, yet anyone with log read access can **hijack sessions or clone authentication factors**. The monitoring system itself becomes the leak point.

**Security audit logging** solves both problems: **recording sufficient events and accurate context to determine what happened**, while **not disclosing authentication secrets or excessive personal data**.

This lesson belongs to the **Operations and Incident Response** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aiming to **understand the fundamentals of multi-factor authentication and related factors**. This is **general security knowledge**, independent of programming language, framework, or IdP/SIEM vendor.

> **Guiding principle:** Logs must record **security events and decisions**, never **the secret evidence the event is verifying**. "Verified OTP for challenge R1" is audit information; "OTP = 482159" is secret disclosure.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **audit logs**, **debug/trace logs**, **access logs**, **security events**, and **alerts**.
2. Identify the events that must be logged across the lifecycle of **sign-in, MFA, sessions, factor enrollment, recovery, and revocation**.
3. Design log records containing **timestamp, actor, action, object, outcome, reason, system, and correlation ID**.
4. Identify data that **must never appear verbatim in logs**: passwords, OTPs, TOTP/HOTP secrets, private keys, recovery codes, tokens, cookies, and sensitive identity contents.
5. Distinguish **masking**, **redaction**, **pseudonymization**, **keyed hashing/HMAC**, and **encryption** in logging pipelines.
6. Specify protections for log **confidentiality, integrity, availability, retention, and access control**.
7. Correlate events across **IdP, RP, authenticator devices, push/SMS channels, and help desk systems** without storing secrets.
8. Design alerts to detect **MFA fatigue, brute force, unauthorized factor addition, anomalous recovery, and session hijacking**.
9. Apply an investigation, evidence-preservation, and log-leakage testing playbook.

## 3. Distinguishing Log Types and Telemetry Data

| Type | Primary Purpose | MFA Example | Risk If Misused |
|---|---|---|---|
| **Audit / security event** | Record security-relevant decisions and changes | `mfa.challenge.failed`, `factor.revoked` | Missing source, context, or actor information |
| **Application / diagnostic log** | Troubleshoot operational failures | "Push channel timed out" | Accidentally printing OTP bodies, tokens, or stack traces with secrets |
| **HTTP access log** | Observe network requests | Request to authentication endpoint | Storing tokens in query strings/headers/cookies |
| **Distributed trace** | Follow requests across services | RP -> IdP -> notification service flow | Span attributes containing challenge codes or personal data |
| **Metrics** | Count and measure trends | MFA failure rate by method | Overly granular labels leaking identity or exploding cardinality |
| **Alert / incident** | Signal need for investigation/response | Many unusual pushes for the same account | Treating a signal as confirmed compromise without verification |

**An audit log is not an HTTP dump.** Audit events should be generated at **the point where the system makes a decision**—for example, when the verifier rejects a challenge—rather than relying only on an access log showing status `200`. Many APIs return HTTP 200 even for "MFA pending"; HTTP status codes are insufficient to determine authentication outcomes.

**Alerts do not replace audit logs either:** an alert for "suspected MFA fatigue" must link back to source events for analysis, even when the final conclusion is user misclick or network error.

## 4. Data Model: Capturing "When, Where, Who, What, and Outcome"

The OWASP Logging Cheat Sheet recommends that logs supporting analysis answer **when, where, who, what**, while capturing **outcome/status and reason** as appropriate.

| Field Group | What to Record | Security Notes |
|---|---|---|
| **When** | `event_time` UTC, `recorded_at`, standard timezone | Occurrence time differs from log receipt time |
| **Where** | `service_id`, `environment`, `region`, `tenant_ref` | Do not expose full infrastructure topology to everyone |
| **Who** | `account_ref`, `actor_type`, `actor_ref` when verified | The request sender is not necessarily the account owner |
| **What** | `event_type`, `action`, `factor_type`, `object_ref` | Never include verbatim secrets or challenges |
| **Outcome** | `success`, `failure`, `pending`, `denied`, `throttled` | Distinguish security decisions from transport status |
| **Why** | Stable `reason_code`, `policy_id/version` | Do not leak anti-fraud logic or secret values |
| **Correlation** | `event_id`, `request_ref`, `trace_ref`, protected `session_ref` | Never use raw cookies, tokens, or credentials as log IDs |
| **Risk context** | Method, verified AAL/context, risk signals | Attach data source and confidence; avoid speculation |
| **Administrative** | `approver_ref`, `change_ticket_ref`, state-level before/after | Do not copy identity documents or recovery codes |

**Field names are design examples**, not mandatory NIST/OWASP schemas. Standardize data types, schema versions, event names, and compatibility with downstream receivers.

### A Safe Sample Event

~~~json
{
  "schema_version": "1",
  "event_id": "evt-demo-001",
  "event_time": "2026-12-01T03:12:40Z",
  "recorded_at": "2026-12-01T03:12:41Z",
  "service_id": "identity-verifier",
  "environment": "production",
  "tenant_ref": "tenant-demo",
  "event_type": "mfa.challenge.rejected",
  "account_ref": "account-pseudonym-17",
  "actor_type": "unverified_claimant",
  "request_ref": "authreq-demo-09",
  "session_ref": "opaque-safe-log-reference",
  "factor_ref": "factor-reference-02",
  "factor_type": "totp",
  "outcome": "failure",
  "reason_code": "invalid_or_expired_proof",
  "policy_version": "mfa-policy-v4",
  "correlation_id": "flow-demo-123"
}
~~~

The values above are **dummy data for illustration**. `session_ref` must be generated safely—**not a real session cookie or renamed token value**. Production records may need additional fields per policy and minimization principles.

## 5. Catalog of MFA Events to Record

### 5.1. Sign-In and Authentication Challenges

| Sample Event | What It Proves | Fields to Correlate |
|---|---|---|
| `authentication.started` | A sign-in request was created | account/tenant (if known), request, client, timestamp |
| `primary_factor.verified` | First factor was successfully verified | request, factor type, policy |
| `primary_factor.rejected` | First-factor proof was invalid | reason code, throttling scope |
| `mfa.challenge.issued` | An MFA challenge was issued | request, factor ref, channel type, expiry reference |
| `mfa.delivery.attempted` | System attempted to send OTP/push | channel ref, delivery status, request |
| `mfa.delivery.failed` | Provider reported transport failure | classified error, safe provider ref |
| `mfa.proof.verified` | Verifier successfully validated proof | request, authenticator, factor, outcome |
| `mfa.proof.rejected` | Proof failed validation | general reason, attempt limit |
| `mfa.challenge.expired` | Challenge expired | request, expiry, status |
| `mfa.challenge.replayed` | Already-used proof was resubmitted | request, replay type, rejection outcome |
| `mfa.challenge.throttled` | System rate-limited failed attempts | scope, policy, retry semantics |
| `authentication.completed` | Authentication finalized and appropriate result issued | session ref, assurance, `auth_time` |
| `authentication.denied` | Request ended without granting access | request, reason, risk decision |

**Distinguish:** `delivery.success` means the message was accepted or delivered to the channel, **not** `proof.verified`. Nor should a late push response or duplicate callback generate another `authentication.completed`.

### 5.2. Factor and Account Lifecycle

| Sample Event | Why It Matters |
|---|---|
| `factor.enrollment.requested` | See who initiated adding a new factor and in which session |
| `factor.enrollment.authorized` | Proof of reauthentication/step-up permitting account modification |
| `factor.control_verified` | New factor proved possession/control |
| `factor.bound` | Authenticator was actually bound to the account |
| `factor.suspended` / `factor.revoked` | Identify which factors are no longer allowed for sign-in |
| `factor.secret.rotated` | Know TOTP/HOTP secret changed, **without logging old/new secrets** |
| `factor.recovery_code.used` | Track one-time consumption of backup codes |
| `recovery.requested` / `recovery.completed` | Detect anomalous account recoveries |
| `recovery.manual_override` | Monitor helpdesk exceptions that risk bypassing MFA |
| `recovery.contact_changed` | Track changes to recovery email/phone |
| `policy.authentication.changed` | Who changed MFA requirements, attempt thresholds, or fallbacks |
| `admin.privilege.changed` | Privilege changes can elevate the risk of already-authenticated sessions |
| `account.locked` / `account.unlocked` | Investigate password spraying, DoS, and false lockouts |

**NIST SP 800-63B-4** requires CSPs to maintain records of authenticators bound to an account and specifies independent notification requirements for events such as authenticator binding and account recovery. **Those are lifecycle management/notification requirements; they do not mean every sample log field in this table is a mandatory NIST field.**

### 5.3. Sessions, Identity Federation, and Sensitive Actions

- `session.created`, `session.renewed`, `session.terminated`, `session.invalidated`.
- `federation.assertion.accepted`, `federation.assertion.rejected` with **normalized** issuer/audience and error type.
- `federation.reauthentication.requested`, `federation.step_up.completed`, `federation.freshness.rejected`.
- `token.revocation.requested`, `token.revocation.completed`; **do not store tokens**.
- `sensitive_action.step_up.required` and `sensitive_action.authorized` bound to the **exact transaction/request**.
- `anomaly.mfa_fatigue.suspected`, `anomaly.credential_stuffing.suspected`, `incident.reported_by_user`.

For OIDC, you may log **issuer, client ref, verified `auth_time`, and assurance level**; never log raw ID tokens or access tokens. For SAML, log a **safe assertion reference, `AuthnInstant`, and validation outcome**; never dump XML assertions containing personal claims.

## 6. Logging Failures Without Disclosing Information

Authentication errors must be logged to detect brute force, MFA fatigue, recovery-code guessing, and misconfigurations. However, public error messages and log contents **do not have to match**:

- **To unverified users:** return neutral messages without revealing whether an account exists, which factors are enrolled, or that an entered OTP was "close."
- **In access-controlled logs:** record an appropriately categorized `reason_code` such as `expired`, `rate_limited`, `invalid_proof`, or `authenticator_revoked`; consider reducing detail if attackers could read it via support tools.
- **In administrative consoles:** only authorized roles see detail commensurate with their duties.
- **During bulk invalid submissions:** store failure counts/sources per scope rather than repeating guessed codes verbatim.

**Do not rely on counting log events as your primary brute-force counter.** Rate limiting must be a **consistent control at the verifier**, independent of how quickly or slowly the SIEM ingests logs. Logs reflect decisions; they do not replace authentication state.

## 7. Data That Must Never Be Logged Verbatim

| Data | Examples of Where It Leaks Into Logs | Handling |
|---|---|---|
| **Password / PIN** | Request bodies, exceptions, debug parameters | Omit; redact at the source |
| **SMS / email / voice OTP** | Verification bodies, error responses, SMS payloads | Log only valid/invalid status and challenge reference |
| **TOTP / HOTP secret** | Provisioning QR, `otpauth://` URI, database debug logs | Never dump; protect in a dedicated secret store |
| **Recovery code** | Recovery forms, issuance notices, support tickets | Never log values; log consumption/revocation events |
| **WebAuthn private key / seed** | Device or key store, integration errors | Do not collect into logging systems |
| **Raw biometrics** | Face/fingerprint images, biometric templates | Do not dump into logs; if processed for business needs, apply commensurate protection |
| **Cookie / session ID** | `Cookie`, `Set-Cookie` headers, request traces | Never log raw; use a safe session reference |
| **Access / refresh / ID token** | `Authorization: Bearer ...` header, OIDC callbacks | Never log raw; log minimal validated issuer/client/claims |
| **SAML assertion** | POST body/`RelayState`, XML dumps | Never log verbatim; store outcome type and correlation |
| **API keys / client secrets** | Config/env dumps, OAuth client auth | Never log; revoke/rotate if exposed |
| **Reset links with tokens** | URL path/query, referer, access logs | Strip tokens from logs; avoid tokens in URLs when safer designs exist |
| **ID documents / PII** | Recovery tickets, photos/addresses/phone numbers | Minimize, mask/pseudonymize, enforce access control and purpose-bound retention |

**A JWT looks like three Base64URL segments, not a hidden secret**: its body can contain identifying claims and the token itself may be a **bearer credential**. Do not log entire JWTs thinking they are "encrypted." Most standard JWTs are **encoded for format, not encrypted for confidentiality**.

**Attachments** are another source of log leaks: trace files, screenshots, crash dumps, support bundles, or SIEM exports can accidentally contain QR codes, backup codes, and tokens even when standard logs are clean.

## 8. Omitting, Redacting, Masking, Pseudonymizing, Hashing, or Encrypting: Choosing the Right Tool

| Approach | When to Use | Limitations |
|---|---|---|
| **Omit (do not collect)** | Passwords, OTPs, private keys, bearer tokens | Safest for data not needed for auditing |
| **Redaction** | Pipeline might encounter sensitive values in known fields | Must run **before storing or shipping to untrusted locations** |
| **Masking** | Need to show a non-sensitive portion to staff | Remaining portions may still identify individuals |
| **Pseudonymization** | Need to correlate an account across events | Can be re-linked; still requires protection |
| **HMAC / keyed digest** | Need a stable reference without placing raw IDs in logs | Must protect and manage the HMAC key; key rotation may be needed |
| **Encryption** | Genuine justification to retain sensitive data | Data remains stored and decryptable; does not replace minimization |
| **Aggregation** | Only trend counts are needed | Insufficient for investigating a specific account |
| **Tokenization** | Use a surrogate ID resolved in a tightly restricted store | Mapping table and lookup permissions must be protected |

### Why Plain Hashing Everything Is Not Automatically Safe

- Emails and phone numbers have a **guessable value space**; unsalted/plain hashes are vulnerable to dictionary attacks.
- A six-digit OTP has only about one million possibilities; **hashing an OTP for logging does not make it safe to log**.
- Session IDs/tokens carry high security value; if exact correlation isn't needed, **omission** is better.

If cross-event correlation is required, generate an independent **`log_session_ref`**, not the authentication credential itself. When using keyed digests, design scope, key management, access control, and cross-rotation linking carefully; never let a hashed ID become an **access ticket**.

## 9. Preventing Secret Leakage Across the Log Collection Path

A "never log OTPs" policy in the application is not enough if the **reverse proxy, API gateway, APM, message broker, or crash reporter** still records raw payloads.

~~~mermaid
flowchart LR
    U["Application / IdP / RP"] --> F["Source filter<br/>field allowlist + redaction"]
    F --> Q["Protected log transport"]
    Q --> V["Ingestion schema check<br/>and secondary filter"]
    V --> S["Centralized audit store<br/>encrypted + access-controlled"]
    S --> D["Detection / investigation"]
    S --> R["Controlled retention<br/>and timely deletion"]
    X["Proxy, trace, crash, support"] --> F
~~~

**Defense-in-depth principles:**

1. **Never create sensitive fields at the source**; disable body/header dumping on authentication flows.
2. Use a **field allowlist** for audit events rather than logging entire objects and trying to scrub with regex.
3. Enforce **redaction at the source** before logs hit stdout, container logs, agents, or queues.
4. Add filtering at **ingestion** as a secondary layer, never as a substitute for pre-transmission filtering.
5. **Do not rely solely on regex** to catch every token; secret formats can change.
6. Test **error paths** too: exception handlers, retries, timeouts, debug modes, and 4xx/5xx responses.
7. Never send secrets to **third-party telemetry** without proper authorization, security boundaries, and valid purpose.
8. Separate access to operational/business logs from **security audit logs**, including for support teams.

A system may have spotless security audit logs yet leak data in **HTTP access logs** because a URL carries a recovery token. Protection must cover the **entire data path**, not just one logging library.

## 10. Correlating Events Across IdP, RP, and Auth Channels Without Using Tokens as Correlation IDs

A realistic flow may traverse:

~~~mermaid
sequenceDiagram
    participant U as User
    participant RP as RP Application
    participant I as IdP / Verifier
    participant D as Authenticator
    participant S as Audit System
    U->>RP: Initiate sign-in
    RP->>I: Auth request R1
    RP->>S: Log RP request ref R1
    I->>S: Log challenge issued for R1
    I->>D: Send challenge over protected channel
    D->>I: Submit authentication response R1
    I->>S: Log proof verified/rejected
    I->>RP: Return protocol federation result
    RP->>S: Log assertion validated + session ref
    RP-->>U: Grant session or deny
~~~

**Correlation keys with clear separation of roles:**

- `correlation_id` / `trace_id`: links spans/service hops in a journey; does not prove caller legitimacy.
- `authentication_request_ref`: references a specific authentication request, preventing collisions between two tabs or concurrent sessions.
- `factor_ref`: internal or pseudonymous identifier of a registered authenticator; contains no seed or private key.
- `session_log_ref`: audit reference, **not** a cookie usable for session hijacking.
- `federation_event_ref`: links IdP results to RP via a **safe event ID**, without logging raw assertions/tokens.

**Never use a secret token or nonce as `correlation_id`.** Tracing IDs propagate across many services and appear in dashboards, tickets, and exports; therefore they must carry **zero authentication authority** if exposed.

### Three-Source Reconciliation Example

| Emitter | Event | Correlation Ref | Outcome |
|---|---|---|---|
| RP | `authentication.started` | `R1` | pending |
| IdP | `mfa.challenge.issued` | `R1` | issued |
| Push gateway | `delivery.completed` | `R1` | delivered |
| IdP | `mfa.proof.rejected` | `R1` | invalid/expired |
| RP | `authentication.denied` | `R1` | no session |

Looking only at gateway logs, an investigator sees push "delivered" and could **wrongly conclude MFA succeeded**. The authoritative decision resides at the verifier and RP.

## 11. Time and Event Ordering: Why Sorting Only by Timestamp Fails

In distributed systems:

- Devices may go offline, so **event time** differs from **log receipt time**.
- Nodes can have clock skew, making a "verified" event look as if it happened before "challenge issued."
- Push callbacks can arrive **late, duplicated, or out of order**.
- Log queues can retry; **two identical records do not necessarily mean two authentications**.
- The SIEM may receive RP events before IdP events even though the IdP acted first.

How to handle this:

1. Store UTC **`event_time`** and **`ingest_time`** separately, noting source and skew if known.
2. Synchronize infrastructure clocks using an organization-approved mechanism.
3. Use a **unique `event_id`** to prevent double counting, and `request_ref`/state transitions to reconstruct causality.
4. Distinguish **authoritative verifier decisions** from client/device-reported timestamps.
5. Never use logs to **replace** the state machine and atomic consumption locking of OTP/push.
6. In investigations, distinguish **certain ordering** (from request/state) from **estimated ordering** (from timestamps).

**Do not assume** three identical `mfa.proof.verified` records mean the user logged in three times. Check `event_id`, `authentication_request_ref`, `session_ref`, and session issuance outcomes.

## 12. Protecting Log Confidentiality

Authentication logs reveal when users log in, which methods they use, from what sources, and when they lose devices. This affects privacy and organizational security.

**Protection layers:**

- **In transit:** authenticated, encrypted channels between agents, collectors, and log stores.
- **At rest:** appropriate disk/store encryption, dedicated key management, and tested recovery.
- **Access control:** role-based/attribute-based (RBAC/ABAC) per job function; support teams do not get blanket access to all IdP audits; prevent self-approval of log access.
- **Environment isolation:** production logs must not flow into sandbox/dev or personal accounts.
- **Data exports:** restrict download/share rights, limit exported fields, watermark/audit when needed.
- **Queries:** restrict queries returning bulk personal data.
- **Backups:** log backups require commensurate encryption, access control, and retention limits.
- **Operational vendors:** clearly define data processing rights, processing locations, and retention requirements in SIEM/APM platforms.

**Encryption does not legitimize logging passwords or OTPs.** If data **does not need to be retained**, the right measure is omission. Once a log containing secrets has been copied, turning on encryption tomorrow **does not remediate old copies**.

## 13. Protecting Log Integrity and Availability

Attackers may try to **erase tracks**, **forge events**, or **flood the log pipeline** during an account takeover.

| Risk | Control |
|---|---|
| Staff with privilege to delete logs of their own actions | Separation of duties, appropriate append-only/immutable storage |
| Attacker alters timestamps or reason codes | Integrity controls, trusted source timestamps, checksums/signatures per architecture |
| Log agent silently disabled | Health checks, heartbeats, and missing-source alerts |
| Queue full or SIEM stops ingesting | Bounded buffering, dropped-event monitoring, recovery plan |
| Overwhelmed by debug logs | Rate-limit noise, prioritize security events, storage quotas |
| Duplicate events on retry | Event IDs, idempotent ingestion, distinguish audit events from actions |
| Log injection via username/user-agent | Encode/sanitize, typed schemas, check control characters |
| Unauthorized dashboard access | Dedicated IAM for log readers, audit all sensitive queries |

NIST SP 800-53 includes the **AU** control family covering audit logging, protection of audit information, event review, and retention. **Applicability depends on organizational baselines and requirements**; do not infer a fixed number of retention days for every MFA system solely from a control identifier.

### Log Injection: A Notable Example

Suppose an attacker submits a username containing a newline and text resembling an event:

~~~text
Unsanitized input:
  user="unknown
  2026-12-01 admin_login_success account=root"

Unsafe string-concatenated logging can make a reader think
the second line is a genuine successful event.
~~~

**Defense:** use structured events, encode control characters in untrusted fields, validate length/data types, and **never treat user-supplied text as a server-generated audit record**.

## 14. Log Retention: Keep Long Enough to Investigate, Not Forever

Log retention cannot be chosen arbitrarily with a single universal number. Balance:

- **Investigative need:** how long after an incident might a user discover an unfamiliar sign-in or authenticator binding?
- **Applicable internal/standard/regulatory requirements:** which systems must retain logs for specific periods?
- **Sensitivity:** logs with account metadata and sign-in timestamps carry privacy risks.
- **Cost and volume:** retaining all debug logs forever can bury critical events.
- **Evidentiary integrity:** retain complete schema, source, and chain-of-custody metadata when needed.
- **Secure deletion:** enforce retention across primary stores, replicas, backups, analytics environments, and exports at expiration.

### Sample Tiered Strategy

| Data Type | Retention Goal | Method |
|---|---|---|
| High-detail debug/trace | Short-term operational troubleshooting | Short TTL, aggressive filtering, temporary controlled enablement |
| Normalized security events | Anomaly detection and incident investigation | Fast querying with tiered access control |
| Authenticator/recovery change audit | Reconstruct decision chains and approvals | Longer retention per specific policy |
| Active investigation evidence | Investigation and preservation obligations | Approved legal/case hold, restricted access |
| Exports / tickets | Discussing specific cases | Redacted excerpts with deletion deadlines |

**Do not assume "90 days / 1 year / 7 years" applies universally.** When specifying exact days, identify the applicable regulation and data owner. Legal holds also require their own justification and governance process—never an excuse to retain everyone's logs indefinitely.

## 15. Log Access Policy: Who Can See What?

A SIEM dashboard may hold employee MFA failures, recovery channel updates, and administrator login times. Not every engineer needs full visibility.

| Role | Needs to See | Should Not Have by Default |
|---|---|---|
| **Security analyst** | Security events, sources, correlation, appropriate risk signals | OTPs/tokens/secrets (never stored in the first place) |
| **Helpdesk** | Support status / notification sent, high-level outcomes | Detailed history of all accounts, raw log download |
| **Application operator** | Service health, timeouts, sanitized integration errors | PII and factor data unrelated to operations |
| **Identity administrator** | MFA changes, binding/revocation, policies, approvals | Ability to delete/modify audit history of their own actions |
| **Auditor** | Evidence within audit scope, change reconciliation | Unrestricted direct access to all production accounts |
| **Incident responder** | Expanded event set scoped to an active case | Unprotected permanent exports, sharing outside the case |

**Audit log access itself** for sensitive queries: who accessed logs, what they searched at an appropriate level, what data they exported, and under which ticket or justification. Prevent log administrators from **erasing their own access trails**.

## 16. Anomaly Detection from MFA Events: Signals, Not Conclusions

A trustworthy monitoring system combines multiple signals to score suspicion rather than treating a single failure as proof of account takeover.

| Event Pattern | Possible Meaning | Appropriate Action |
|---|---|---|
| Many `mfa.proof.rejected` across sources for one account | OTP guessing, distributed bots | Verifier-side rate limiting, risk-based alerting |
| Many push `challenge.issued` with few successes | MFA fatigue, spam, or user not receiving push | Throttle pushes, prompt "Not me," check channel outages |
| Many `factor.enrollment.requested` after anomalous login | Attacker preparing to bind a factor | Step-up/restrict binding, investigate session |
| `recovery.completed` then `factor.bound` and strange `session.created` | Potential takeover via recovery | Verify with account owner, revoke factor/session if needed |
| `factor.revoked` followed by `mfa.proof.verified` for that factor | State sync bug or ineffective revocation | Urgent investigation, inspect all verifiers |
| `federation.freshness.rejected` spikes | IdP omitting `auth_time` or mismatched new policy | Check configuration; do not disable freshness checks |
| Many `account.locked` for legitimate users | False lockouts / attacker-induced DoS | Tune anti-lockout controls, assist affected users |
| Log agent disappears right after admin action | Monitoring disabled or infrastructure failure | Protect log sources and audit logging controls |

**Avoid over-alerting:** many MFA failures stem from offline phones, TOTP clock drift, or user typos. Require thresholds, behavioral patterns, correlation, time windows, and human review. Do not auto-lock accounts en masse simply because a new telemetry feed broke.

**Metrics to track:** missing critical log rate, ingestion lag, schema errors, IdP/RP correlation success rate, secrets detected in logs, blocked replay events, and response time to unfamiliar-factor reports.

## 17. Playbook When Logs Are Suspected of Leaking Authentication Data

**Scenario:** the security team discovers an application logged raw `Authorization` headers and TOTP provisioning secrets into the log aggregator.

1. **Determine scope:** time range, services, secret types, affected accounts, where data was replicated, and who had read access.
2. **Stop the leak at the source:** remove sensitive fields at emission, disable payload dumps, check proxies/tracers/error handlers—do not merely edit dashboards.
3. **Restrict access:** isolate logs, exports, and tickets containing secrets; narrow read permissions; stop further sharing.
4. **Remediate exposed credentials by risk:** revoke active tokens/sessions, rotate TOTP/HOTP seeds, reissue recovery codes, and evaluate other keys/credentials if genuinely impacted.
5. **Assess prior use:** were there anomalous sessions, unfamiliar logins, new factors added, or token abuse after exposure?
6. **Preserve evidence under control:** retain necessary originals in a restricted store per response procedures; **never** paste secrets into reports or chat channels.
7. **Scrub copies:** apply deletion/revocation policies across log stores, backups, exports, and third parties without violating legal/investigative preservation.
8. **Notify per applicable process:** coordinate security, legal/privacy, account owners, and stakeholders based on impact.
9. **Test and close:** verify the source no longer logs secrets, old tokens are rejected, log paths are secured, and alerts work; record lessons learned.

**A password or bearer token appearing in logs must be treated as a potentially compromised secret**, not merely a "log formatting issue." However, a **FIDO2 public key** is not a private key: identify the exact material type before deciding rotation scope.

### Setting Priorities

| Exposed Data | Most Immediate Risk | Action |
|---|---|---|
| Short-lived OTP already expired, rejected, and non-reusable | Lower direct auth value; metadata still sensitive | Verify truly expired/consumed, restrict logs, check timing |
| **Active TOTP/HOTP seed** | Can generate future codes | Revoke/rotate seed and review sign-ins |
| **Unused recovery code** | Can open a recovery path | Revoke code set, reissue safely |
| **Active access/refresh token** | Can grant/access sessions without new MFA | Revoke, audit session/API access |
| **Signing secret / private key** | Can forge proofs or tokens within key scope | Emergency rotation per key scope and trust chain |
| **PII / address / phone number** | Privacy, phishing, social engineering | Restrict access, audit access, assess notification duties |
| **Credential ID / public key only** | Does not allow signing like a private key | Check privacy, record integrity, and unauthorized binding |

## 18. Three Real-World Scenarios to Analyze

### Scenario A — Logging OTPs to Debug Failures

**Context:** a team logs `otp_entered=123456` and `expected_otp=123456` to diagnose verification errors. Dozens of staff have read and CSV-export access to the log platform.

**Flaw:** logs expose live authentication codes that attackers could use within the validity window. Even for single-use OTPs, logs leak secrets, user behavior, and other elements.

**Fix:** log `request_ref`, authenticator type, `outcome`, `reason_code`, and timestamp; if debugging TOTP drift, log a **bucketed drift offset** or clock status, **never the code**. Assess revocation across the exposure window and remediate old logs.

### Scenario B — Attacker Adds a FIDO2 Key; Log Only Says "Success"

**Context:** an admin account suffers session hijacking, after which a new WebAuthn credential appears. The log shows only "`MFA setup success`" with no request, factor reference, actor, or reauthentication proof.

**Flaw:** it is impossible to tell **who authorized binding the key**, whether owner reauthentication was bypassed, or which credential to revoke.

**Fix:** emit separate `factor.enrollment.requested`, `factor.enrollment.authorized`, `factor.control_verified`, `factor.bound`, `notification.sent`, and `factor.revoked` events with correlation IDs and protected factor references; never log private keys, biometric images, or raw attestation objects.

### Scenario C — IdP Session Revoked While RP Remains Active

**Context:** support revokes the MFA factor and terminates the IdP session after a user reports a stolen phone. However, an RP application keeps its own cookie and continues processing sensitive requests.

**Flaw:** IdP logs show revocation, but there is no correlation with the **RP session lifecycle**; operations closes the incident prematurely.

**Fix:** correlate IdP `session.invalidated` with RP `session.terminated` or application denial decisions per logout/revocation policy; track tokens and sessions that cannot be revoked immediately; audit access after the incident timestamp.

## 19. Acceptance Testing: Accurate Auditing Without Secret Leakage

Test only in **authorized environments and accounts**. Use synthetic credentials/test tokens and protect test data too; never put real secrets into test pipelines.

| Test Case | Expected Result |
|---|---|
| Successful MFA login | Auth decision event and safe session reference present |
| Wrong OTP, expired OTP, reused OTP | Categorized error events present, **no OTP values** |
| TOTP QR provisioned | No `otpauth://` URI or TOTP secret logged |
| FIDO2 registration and revocation | Factor ref, state, and actor recorded; no private key/biometric logged |
| Recovery code used | Consumption state logged, code omitted |
| OIDC login | No ID/access/refresh token, authorization code, or cookie logged |
| Rejected SAML assertion | Reason code and safe issuer/audience logged; no XML dump |
| Debug mode temporarily enabled | Still no credentials leaked in requests/responses/stack traces |
| HTTP 400/500 at MFA endpoint | Error handler does not echo sensitive bodies/headers |
| Proxy / API gateway access logs | No recovery tokens in URLs or auth headers |
| Distributed trace spans | No OTP/secret/token in span attributes or events |
| SMS/push sent, user has not verified | Only delivery event exists; no fake `authentication.completed` |
| Two concurrent sessions R1/R2 | Separate correlations; approvals never cross-wired |
| Duplicate/retried callback | Idempotent auditing; never creates two success decisions |
| Agent/SIEM sends duplicate events | Deduplicated by event ID; incident counts not doubled |
| IdP/RP clock skew | Both `event_time` and `ingest_time` stored; order reconstructed via request/state |
| Username with newlines/control chars | Cannot inject fake audit records |
| Operator lacking privileges | Cannot view/export out-of-scope logs; access attempt audited |
| Privileged account edits MFA policy | Audited with actor, policy version, change reference, and approver |
| Audit store disconnected | Health alert fires, buffering/loss controls engage, response workflow runs |
| Retention expires | Policy-compliant deletion/retention executed across copies and exports |
| Secret scanner scans test logs | Zero tokens, private keys, recovery codes, or seeded test OTPs detected |
| Completed recovery case | Reconstructs request -> proof -> binding -> session review -> notification |

**Most important acceptance criterion:** you can answer "which accounts were affected, what events occurred, what decisions were made, and which sessions/factors were involved" **without reading a single verbatim OTP, secret, or bearer token**.

## 20. Applied Exercises

### Exercise 1 — Designing an MFA Schema

A system logs only `user=alice, MFA OK`. Propose an event schema with UTC timestamp, service, account ref, request ref, factor type/ref, outcome, reason, policy version, and correlation ID. Clearly list **fields that must be excluded**.

### Exercise 2 — Analyzing a Session Lifecycle

The IdP has `mfa.proof.verified` and `session.created`, yet an RP still processes transactions after the IdP revoked the session. What events and correlations must you add to verify real impact?

### Exercise 3 — Logs Containing Reset Links

A proxy records full `/reset?token=...` URLs. Why is encrypting the log store insufficient? Design source-level token stripping, copy inspection, and revocation of active tokens.

### Exercise 4 — Detecting MFA Fatigue

Within 10 minutes, an account has 25 `mfa.challenge.issued` events, 24 without proof, and 1 `mfa.proof.verified`. Propose alert criteria accounting for poor networks/device bugs; distinguish **delivery** from **verification** events.

### Exercise 5 — Investigating an Unauthorized Factor Binding

You observe `factor.bound` after an unfamiliar login without a preceding `factor.enrollment.authorized`. Identify hypotheses (missing logs, bypassed reauth, dropped pipeline events), verification steps, and response actions.

### Exercise 6 — Log Access Tiers

Helpdesk requests full IdP log access to assist users. Design an alternative dashboard showing only status, reference IDs, and next actions while protecting personal metadata and auditing lookups.

### Exercise 7 — Log Injection Attack

A user submits an input string containing a newline faking an `admin_login_success` event. Explain why string-concatenated logging is unsafe and how to build structured/encoded logs and verify server-generated fields.

### Exercise 8 — Remediating Logs That Leaked TOTP Seeds

A SIEM export contains TOTP secrets for active accounts. Outline the workflow for evidence preservation, access restriction, secret revocation, session review, conditional copy deletion, and appropriate notification.

## 21. Short Review Questions

1. How does an audit log differ from a debug log in purpose?
2. Why does `push.delivered` not mean MFA succeeded?
3. What core question groups should an MFA log answer at minimum?
4. Why should raw session IDs or access tokens not be logged?
5. Is a JWT in a log confidentially encrypted simply because it is Base64URL-encoded?
6. Is hashing a six-digit OTP before logging safe?
7. Does `correlation_id` grant authentication authority if someone learns it?
8. Why keep `event_time` and `ingest_time` separate?
9. Does a repeated callback necessarily mean two sessions were granted?
10. Should log line counts serve as the authentication rate-limit budget?
11. Why must access to SIEM exports be controlled?
12. Should an employee be able to delete audit logs of their own administrative actions?
13. How does log injection occur?
14. After revoking a factor, which additional session/token logs should you inspect?
15. How does a log containing a TOTP seed differ in risk from one containing a FIDO2 public key?
16. Why do logs still pose privacy risks even after stripping OTPs?
17. If `factor.bound` appears without `factor.enrollment.authorized`, can you immediately conclude an attack occurred?
18. Does every service share one mandatory log retention period?
19. If the log pipeline loses connectivity, how should this be detected and handled?
20. How must a bearer token leaked in logs be handled?

**Suggested answers:** (1) security decision evidence vs. troubleshooting; (2) delivery is not verification; (3) when/where/who/what/result/reason; (4) usable to hijack sessions/access; (5) no; (6) no; (7) must not be designed as a bearer secret; (8) logs arrive late/out of order; (9) no, check event ID and state; (10) no; (11) contain sensitive metadata; (12) no; (13) untrusted input mimics a server event line; (14) IdP, RP, refresh/API tokens; (15) seeds generate OTPs, public keys cannot sign like private keys; (16) account/location/behavioral metadata; (17) not yet, check pipeline completeness too; (18) no; (19) health monitoring, buffering, alerts, and response; (20) restrict access, revoke and audit usage, remediate copies.

## 22. Implementation and Operations Checklist

- [ ] Event taxonomy defined for login/MFA/session/enrollment/recovery/revocation.
- [ ] Includes schema version, UTC time, safe account/factor/request/session refs, outcome, and reason code.
- [ ] Never logs OTPs, TOTP/HOTP secrets, QR codes, recovery codes, passwords/PINs, private keys, or raw biometrics.
- [ ] Never logs raw cookies, access/refresh/ID tokens, authorization codes, or SAML assertions.
- [ ] Field allowlist and redaction enforced **at the source**, with secondary filtering at ingestion.
- [ ] Proxies, APM, traces, exceptions, crash dumps, and support exports tested.
- [ ] Correlation across IdP–RP–authenticator–notification without bearer secrets.
- [ ] `delivered`, `verified`, `session.created`, and `transaction.authorized` separated.
- [ ] Monitoring covers replay, brute force, MFA fatigue, unfamiliar factor addition, recovery, and false lockouts.
- [ ] Logs enforce least privilege, appropriate encryption, integrity protection, and reader auditing.
- [ ] Collector health/heartbeats, missing-event alerts, and pipeline outage handling in place.
- [ ] Retention and secure deletion match needs and regulations; backups and exports protected.
- [ ] Playbook exists for secrets/tokens written to logs, including rotation/revocation and investigation.
- [ ] Negative tests exist for log injection, data leakage, and concurrent MFA/session events.
- [ ] Incidents are never marked resolved solely because a log says "MFA success."

## 23. Summary

**Security audit logging** is the evidence layer for MFA operations and incident response—not a plaintext repository of authentication proofs. The system must record:

- **The right events:** authentication successes/failures, issued/verified challenges, throttling, factor changes, recoveries, policy updates, and session lifecycles.
- **Sufficient context:** timestamp, actor, request, method, outcome, reason, and IdP–RP–transaction linkage.
- **Zero secret leakage:** omit or scrub data at the source; never collect OTPs, seeds, tokens, cookies, recovery codes, private keys, or raw biometrics.
- **Protected evidence:** enforce access control, prevent log tampering/deletion/injection, monitor availability, and retain/delete per policy.
- **Actionable in incidents:** separate signals from conclusions, reconcile sources, support credential/session revocation, and assess real impact.

**A good logging system answers "what happened and what the system decided" without revealing "what secret someone needs to sign in as the user."**

## References

1. [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security events, when/where/who/what field groups, excluded data, log injection, and log source controls.
2. [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): logging and monitoring authentication successes/failures, account lockout.
3. [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, correlation, and avoiding verbatim session IDs.
4. [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA fatigue risks, authenticator changes, recovery, and alerting.
5. [NIST SP 800-63B-4 – Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): factor lifecycle management, binding/revocation, recovery events, and notifications.
6. [NIST SP 800-53 Rev. 5 – Audit and Accountability (AU)](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): control family covering audit content, protection, review, and retention.
7. [MITRE CWE-532 – Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html): weakness classification for placing sensitive data in log files.
