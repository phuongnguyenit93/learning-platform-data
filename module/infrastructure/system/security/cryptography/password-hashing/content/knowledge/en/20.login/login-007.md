# Login Auditing

## 1. Why does login need auditing?

**Login auditing** is creating and protecting structured event records to answer: *who or what entity attempted to log in, when, through which flow, at which stage, with what outcome, and which protective decisions did the system enforce?* Auditing supports incident investigation, detecting bulk password guessing, access governance, and proving operational controls ran as intended.

Within the **Login** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is mastering how to store and verify passwords securely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, using salts, tuning compute cost, upgrading hashes, and hardening the login flow. Auditing is that system's **observability and traceability layer**: it does not replace secure password hashing, MFA, or online guessing defenses, yet it shows whether those defenses actually worked.

For example, suppose a user reports "I didn't log in at 02:00." Investigators need to know whether a full login actually succeeded, whether **the password matched yet MFA failed**, or whether it was merely a burst of failed attempts. If the system emits `LOGIN OK` right after verifying the hash, the evidence is inaccurate and can mislead incident response.

### Learning Objectives

After this lesson, you will be able to:

1. Design a set of **event types**, **outcome codes**, and **correlation IDs** for multi-step login flows.
2. Distinguish *password verified*, *MFA verified*, *session issued*, and *login succeeded*.
3. Decide which data to record, which to **minimize/pseudonymize**, and which **must never be logged**.
4. Design reliability, storage, access control, and log tamper-detection mechanisms.
5. Build metrics/alerts for brute force and credential stuffing without confusing anomalies with confirmed compromise.
6. Test audit completeness, ordering, and privacy under errors, heavy load, or hash algorithm changes.

> **Principle:** Auditing records **security events and decisions**, not copies of login requests and responses. Plaintext passwords, verifiers, peppers, OTPs, session tokens, and cookies **are not audit data**.

## 2. Distinguishing audit logs, application logs, and metrics

| Data category | Goal | Examples | Usage |
| --- | --- | --- | --- |
| **Audit event** | Trace auth actions/conditions and system decisions | `auth.login.failed`, `auth.session.issued` | Investigations, policy compliance, alerting |
| **Application/diagnostic log** | Troubleshoot process faults | DB connection timeout, pool exhausted | Access-controlled debugging per policy |
| **Security metrics** | Count, measure latency, spot trends | Failed logins/min, throttle rate | Dashboards, SLOs, alerts |
| **Distributed trace** | Link steps across services | `trace_id`, DB or KDF spans | System profiling; **never attach secrets** |

An audit event should be structured enough for investigations **without** carrying full stack traces. Metrics are typically aggregated and less personally identifiable; audit events preserve scoped context under access control. Trace IDs aid correlation yet are incomplete as legal/security evidence when traces are sampled or short-lived.

Never rely solely on a generic debug logger without retention or access controls as your sole legal/security audit trail. Conversely, do not bloat audits by stuffing entire headers, request bodies, or password hashes "for easier debugging."

## 3. Defining the boundary: when is a "login successful"?

Login is not a single comparison. In a system with passwords, MFA, and sessions, the stages may look like:

```mermaid
flowchart TD
    A["Receive login request"] --> B["Normalize identifier and check load"]
    B --> C{"Rate limited?"}
    C -- "Yes" --> R["Audit auth.login.throttled"]
    C -- "No" --> D["Lookup account and verifier"]
    D --> E["Verify password with stored KDF + salt/cost"]
    E --> F{"Password valid and account allowed?"}
    F -- "No" --> G["Audit auth.login.failed"]
    F -- "Yes" --> H["Audit auth.factor.verified"]
    H --> I{"MFA or extra step needed?"}
    I -- "Yes" --> J["Issue MFA challenge"]
    J --> K{"MFA completed?"}
    K -- "No" --> L["Audit MFA failed/expired; no session issued"]
    K -- "Yes" --> M["Audit auth.mfa.verified"]
    I -- "No" --> N["Create and persist session"]
    M --> N
    N --> O{"Session issued validly?"}
    O -- "No" --> P["Audit auth.login.error; never report success"]
    O -- "Yes" --> Q["Audit auth.session.issued and auth.login.succeeded"]
```

This diagram is simplified for learning; real implementations also check account status, risk-based authentication, passkeys, session policies, and concurrent transaction states.

**Never log `auth.login.succeeded` right after a password matches** if MFA, policy gates, or session creation remain. Independent milestones let you distinguish:

- **Password factor verified:** password matches the stored verifier.
- **Additional factor verified:** an MFA factor passed; login requirements might still be incomplete.
- **Session issued:** the session was actually created/persisted by the application.
- **Login succeeded:** the entire authentication flow satisfied policy and access was granted.

Emitting `login.succeeded` should tie to an **actual access-granting event** (session/token accepted by the system), not merely `verify()` returning `True`. If session issuance fails after valid auth, audit a **session issuance error**, never a false success.

## 4. Taxonomy: recommended event types

Event names form an **internal API contract**. Specific strings can vary across organizations, yet must stay consistent across services and releases.

| Suggested event type | Timing | Data to include | Do not infer |
| --- | --- | --- | --- |
| `auth.login.started` | Valid request accepted at API layer | Flow ID, source, channel, timestamp | Does not mean the account exists |
| `auth.login.throttled` | Blocked by rate limit or anti-abuse | Triggered rule, bucket/decision | Does not imply password right or wrong |
| `auth.login.failed` | Flow denied due to credentials or policy | Generic outcome, **internal** reason code | Must not expose user existence to clients |
| `auth.login.error` | Flow could not complete due to infra error (e.g., session write failed) | Classified technical error code, flow ID | Never claim success without granting access |
| `auth.factor.verified` | One factor (e.g., password) verified | Factor type, completed step, scoped account ref | **Does not guarantee** login succeeded |
| `auth.mfa.challenge_issued` | Additional challenge generated | Non-OTP challenge ref, method | Must not contain OTP, seed, or recovery link |
| `auth.mfa.failed` | MFA step wrong/expired/locked | Outcome, MFA type, error code | Never log entered OTP value |
| `auth.mfa.verified` | MFA step verified | Method, policy version if needed | Does not guarantee session was issued |
| `auth.session.issued` | Session successfully created | Session **reference** (not token), session type | Never log cookie/access token |
| `auth.login.succeeded` | Authentication requirements met and access granted | Subject ref, assurance level, flow ID | Does not mean zero account risk |
| `auth.session.revoked` | Session revoked / security logout | Session reference, initiator, reason | Never log session secret |
| `auth.password.rehash_completed` | Hash upgraded in cost/algorithm after valid verify | Old/new algorithm group, policy version, outcome | Never log PHC/bcrypt hash, salt, or password |
| `auth.credentials.changed` | Auth factor changed or reset | Actor ref, target ref, auth source, outcome | Never log new/old passwords or reset token |
| `auth.audit.delivery_failed` | Audit pipeline failed / buffer full | Failure count, sink ID/queue depth | Never dump failed records into public logs |

**You do not need every event on every path.** Pick an event contract meeting investigation needs while capping verbosity to avoid overload. For instance, one login might emit `started`, `factor.verified`, `mfa.challenge_issued`, `mfa.verified`, `session.issued`, and `succeeded`. Use a **shared flow ID** to link steps so six events are not miscounted as six logins.

### 4.1. Reason codes: internal vs. public messages

The API can return one uniform message:

```text
Login failed. Please check your credentials and try again.
```

Inside **access-controlled** audits, reason codes can be specific: `invalid_credentials`, `policy_denied`, `mfa_failed`, `throttled`, `session_issue_error`. Evaluate carefully whether to separate `unknown_account` from `wrong_password`: the split helps defense, yet can expose user lists if audit logs or dashboards are shared too broadly.

**Never return sensitive internal reason codes in responses to unauthenticated callers.** Also avoid putting `reason=invalid_password` into a user-visible field if it leaks account existence.

## 5. Designing an audit event schema

A compact, versioned, server-enforced schema beats free-form prose logs. The JSON below is **synthetic data** simplified for study:

```json
{
  "schema_version": 1,
  "event_id": "c9e96ac1-63f5-4c14-b21c-4c9fed4a89da",
  "occurred_at": "2026-11-29T09:00:10.100Z",
  "event_type": "auth.login.failed",
  "flow_id": "d18a0dc3-52e7-405d-9b8d-6a6b884dd909",
  "service": "identity-api",
  "environment": "production",
  "actor_type": "unauthenticated_client",
  "account_ref": null,
  "identifier_ref": "hmac-v2:5f8d0f0b2a1c",
  "auth_method": "password",
  "auth_stage": "primary_factor",
  "outcome": "denied",
  "reason_code": "invalid_credentials",
  "network_region": "unknown",
  "risk_flags": ["rate_observed"],
  "policy_version": "login-policy-v4"
}
```

The `identifier_ref` string is **illustrative formatting only**, not a real computed HMAC; this field lets you correlate attempts against the same identifier without storing plaintext emails/usernames. In real systems, use **HMAC with a managed secret key**, never bare SHA-256 of emails since identifiers have small guessable spaces.

| Field | Purpose | Rules |
| --- | --- | --- |
| `schema_version` | Ensures consumers know event structure | Change under version control, maintain backward compatibility |
| `event_id` | Unique identifier for deduplication | Generated at source; never used as an auth token |
| `occurred_at` | When the event occurred | UTC ISO 8601/RFC 3339 with synchronized clocks |
| `received_at` (collector) | When the pipeline ingested the event | Reveals lag/delays and clock skew |
| `event_type` | Action classification | Accepted strictly from server-side allowlist |
| `flow_id` | Correlates steps within one login attempt | Generated via CSPRNG/UUID and propagated internally with controls |
| `account_ref` | Internal identifier once account is resolved | Treat as potentially identifying data; enforce access control |
| `identifier_ref` | Groups attempts before account resolution | Keyed HMAC with clear key versioning and retention |
| `auth_stage`/`outcome` | Shows which stage passed or failed | Never confuse `password_verified` with `login_success` |
| `reason_code` | Investigation / detection rules | Internal enum, never raw exception strings |
| `source network` | Detects bursts from origins | Take IP only from trusted proxies; minimize and protect per policy |
| `risk_flags` | Explains enforcement decisions | Use well-sourced signals within appropriate visibility scope |

### 5.1. Timestamps, flow IDs, and ordering

**Event time** (`occurred_at`) and **collector receipt time** (`received_at`) diverge under queue backpressure or offline buffers. Use UTC, synchronize clocks, monitor clock skew, and add internal IDs/sequences where ordering matters. Never assume message-queue arrival order equals true execution order across retries, partitions, or nodes.

`flow_id` correlates **one login flow**. A retried request may carry a new request ID, so policy must specify whether it shares a flow or starts a new attempt. Never use email addresses or session tokens as flow IDs. `trace_id` can accompany events, provided clients cannot spoof it if used as an investigation key.

### 5.2. Subject and actor are distinct roles

- **Actor:** who or what initiated the action—the user, support agent, automated job, or client.
- **Subject/target:** the account or session being acted upon.

During a failed login, the actor is **unauthenticated**, so the username supplied in the request is never proof that "this person performed the action." For password resets by support staff, separate the **internal actor** from the **affected account**; those fields are never interchangeable.

## 6. Data that must strictly never enter audits

Audit stores are often queried more broadly than authentication databases; the wider the audience, the heavier the impact of secret exposure. Never copy raw login payloads verbatim.

| Data | Why not log it | Appropriate alternative |
| --- | --- | --- |
| Entered, old, or new passwords | Direct secret exposure; violates password hashing principles | `auth_method=password`, outcome |
| Password hashes: bcrypt, PHC Argon2id, PBKDF2 verifiers | Exposure enables offline guessing | Algorithm name or policy version if needed |
| Salt/pepper bytes, HMAC keys, KMS secrets | Unnecessary for investigation, increases key leakage risk | Non-secret **key ID** if needed |
| OTP/TOTP, backup codes, recovery tokens, magic links | Reusable to hijack accounts | Factor type, harmless challenge ref |
| Cookies, secret session IDs, access/refresh tokens | Allows session hijacking | Separate non-privileged session **reference** |
| Full Authorization headers, full request bodies | Likely contain tokens/passwords and PII | Allowlisted fields only |
| Stack traces with raw arguments | Can capture secrets or PII | Error category, controlled internal error ID |
| Raw emails, phone numbers, raw IPs in every case | Personal data requiring purpose limitation | Internal ID, keyed pseudonym, network region/prefix where suitable |
| Unsanitized User-Agent, referrer, or raw identifier | May carry malicious payloads, CRLF, or PII | Normalized/length-bounded, enum, or controlled fingerprint |

**Not every IP or account ID is strictly banned in all audit systems.** Security investigations legitimately require source IPs, user-agents, or account IDs under strict access controls. Establish clear **purpose, retention, permissions, granularity, and query auditing**. An IP address can be personal data; hashing IPs or emails **does not automatically anonymize them**, especially if linkable or guessable.

### 6.1. Avoid naive `SHA-256(email)` pseudonymization

Email and username lists are guessable. Storing `SHA256(lowercase(email))` lets anyone with a candidate list precompute and match values. To link attempts without storing plaintext identifiers, use:

```text
identifier_ref = HMAC-SHA-256(
    key = audit_pseudonymization_key,
    message = canonical_login_identifier
)
```

Manage the key outside the audit store with least-privilege access and a rotation schedule. **HMAC is still pseudonymization, not true anonymization.** Under one long-lived key, events remain linkable; when rotating keys, define versioning/retention rules so active investigations do not break.

Normalizing `canonical_login_identifier` must **match the identity service's exact lookup rule**. Never independently lowercase, strip diacritics, drop Unicode characters, or truncate identifiers in the audit pipeline if doing so alters account identity. Never use audit HMACs to **verify passwords** instead of a password KDF.

### 6.2. IP addresses must come from trusted sources

Behind reverse proxies/CDNs, a client-supplied `X-Forwarded-For` header can be spoofed unless the trusted proxy chain is configured properly. For detection, extract the IP from **trusted network boundaries or proxies** with exact hop validation, then apply data minimization (such as prefixes or network segments). Never lock accounts based solely on one IP, since NATs, VPNs, mobile carriers, and corporate proxies multiplex many users.

## 7. Python example: structured audit events without secrets

This example shows **event normalization and construction**, not a complete audit service. It uses standard-library `uuid`, `datetime`, `hmac`, and `hashlib`; production collectors and storage require separate setup. Event construction is decoupled from KDF execution and session management.

```python
from datetime import datetime, timezone
import hashlib
import hmac
import uuid

# This key must be injected from a secret manager/KMS, never hardcoded.
# Placeholder value to illustrate the function contract, not a production key.
DEMO_KEY = b"replace-with-a-secret-managed-audit-key"

EVENT_TYPES = {
    "auth.login.started",
    "auth.login.failed",
    "auth.login.error",
    "auth.login.throttled",
    "auth.factor.verified",
    "auth.mfa.challenge_issued",
    "auth.mfa.failed",
    "auth.mfa.verified",
    "auth.session.issued",
    "auth.login.succeeded",
    "auth.session.revoked",
    "auth.password.rehash_completed",
    "auth.credentials.changed",
    "auth.audit.delivery_failed",
}

OUTCOMES = {"started", "denied", "allowed", "completed"}
REASON_CODES = {
    "none",
    "invalid_credentials",
    "policy_denied",
    "throttled",
    "mfa_failed",
    "session_issue_error",
}


def pseudonymize_identifier(canonical_id: str, secret_key: bytes) -> str:
    """canonical_id is already normalized identically to identity lookup."""
    tag = hmac.new(
        secret_key, canonical_id.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return "audit-key-v1:" + tag


def new_login_event(
    *,
    event_type: str,
    flow_id: str,
    outcome: str,
    reason_code: str,
    identifier_ref: str | None,
    account_ref: str | None,
) -> dict:
    if event_type not in EVENT_TYPES:
        raise ValueError("disallowed event type")
    if outcome not in OUTCOMES or reason_code not in REASON_CODES:
        raise ValueError("disallowed outcome/reason code")

    # flow_id/account_ref must come from trusted server control.
    # Never attach request bodies, passwords, hashes, cookies, or OTPs.
    return {
        "schema_version": 1,
        "event_id": str(uuid.uuid4()),
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "flow_id": flow_id,
        "service": "identity-api",
        "identifier_ref": identifier_ref,
        "account_ref": account_ref,
        "auth_method": "password",
        "outcome": outcome,
        "reason_code": reason_code,
    }


# Test with a synthetic identifier normalized by identity service rules.
flow = str(uuid.uuid4())
identifier_ref = pseudonymize_identifier(
    "demo@example.invalid", DEMO_KEY
)
event = new_login_event(
    event_type="auth.login.failed",
    flow_id=flow,
    outcome="denied",
    reason_code="invalid_credentials",
    identifier_ref=identifier_ref,
    account_ref=None,
)

assert event["event_type"] == "auth.login.failed"
assert event["identifier_ref"].startswith("audit-key-v1:")
assert "password" not in event
assert "password_hash" not in event
```

**Intentional limitations of this example:**

1. `DEMO_KEY` is a placeholder for documentation only. Production must load keys from a secret manager/KMS with key IDs/versions and rotation policies.
2. `str | None` requires Python 3.10+; adjust type annotations for older runtimes if needed.
3. The function illustrates **constructing event payloads**, without guaranteeing durable writes or collector delivery. Never call `print(event)` and treat stdout as a reliable audit store.
4. `flow_id`, `account_ref`, and `identifier_ref` are assumed validated from trusted sources. Real boundaries must cap lengths/characters and prevent control-character injection.
5. When adding network/device/risk metadata, allowlist **normalized fields only** rather than dumping arbitrary request headers.
6. Pseudonymized audit records do not grant unrestricted access; events can still correlate to individuals.

### 7.1. Auditing and session creation require transactional boundaries

**Pseudocode example**, not a complete login framework:

```text
flow_id = generate_server_flow_id()
emit(auth.login.started, flow_id)

if throttled_by_policy:
    emit(auth.login.throttled, flow_id, reason="throttled")
    deny_login()

record = lookup_account(canonical_identifier)
verifier = record.password_hash if record else DUMMY_VERIFIER
password_ok = verify_password_using_stored_kdf(verifier, candidate)

if not record or not password_ok or not account_allowed(record):
    emit(auth.login.failed, flow_id, reason="invalid_credentials")
    deny_login()

emit(auth.factor.verified, flow_id, method="password")
if additional_factor_required(record):
    challenge = issue_mfa_challenge_without_logging_code()
    emit(auth.mfa.challenge_issued, flow_id, ref=challenge.safe_ref)
    # Flow pauses across another request/callback until challenge verifies.
    mfa_ok = await_verified_mfa_completion(challenge, record, flow_id)
    if not mfa_ok:
        emit(auth.mfa.failed, flow_id, reason="mfa_failed")
        deny_login()
    emit(auth.mfa.verified, flow_id)

session_ref = create_and_commit_session(record)
if session_ref is None:
    emit(auth.login.error, flow_id, reason="session_issue_error")
    deny_login()
emit(auth.session.issued, flow_id, session_ref=session_ref)
emit(auth.login.succeeded, flow_id)
return_session_secret_to_client_without_logging_it()
```

The `DUMMY_VERIFIER` branch is an optional technique to reduce timing disparities between missing accounts and wrong passwords; it **does not replace rate limiting** and consumes CPU/RAM. Real MFA flows typically span multiple requests/callbacks, storing challenge state securely and correlating via server-controlled flow IDs. **Never use pseudocode directly as a production login path.**

When encountering legacy Argon2id, bcrypt, or PBKDF2, the verifier must read the **stored algorithm/salt/cost**. Auditing may emit hash-upgrade events **after successful verification**, yet must never store passwords, salts, or computed hashes inside events.

## 8. Ensuring audit events are reliable and never lost

In distributed systems, **calling `emit()` does not guarantee the event was persisted**. Collectors can fail, networks partition, services crash after issuing sessions, and queues can duplicate or reorder deliveries.

### 8.1. Event delivery pipeline and failure points

```mermaid
flowchart LR
    A["Identity service"] --> B["Durable outbox/buffer"]
    B --> C["Secure transport"]
    C --> D["Collector"]
    D --> E["Append-only / tamper-restricted audit store"]
    E --> F["Detection, forensic queries"]
    B --> G["Bounded retries + backlog monitoring"]
    G --> C
```

An architecture can use a **transactional outbox** when mandatory audit events tie directly to database state mutations in the same transaction (such as issuing a persisted session or updating credentials). State writes and outbox writes then commit **atomically**; separate workers forward events post-commit.

**An outbox is not exactly-once magic:** transports can redeliver and collectors can re-ingest. Require unique `event_id`s, **deduplication/idempotency**, backed-off retries, poison-message isolation, and backlog monitoring. For logins without shared DB state writes, select an appropriate durable event pipeline.

### 8.2. Should login fail if the audit sink goes down?

There is no single answer for every system. Classify events and business obligations:

| Policy | Advantages | Risks and conditions |
| --- | --- | --- |
| **Fail closed** on critical security actions | Prevents un-audited continuation when mandatory evidence is missing | Audit outage causes service unavailability; requires incident procedures |
| **Continue with durable local/outbox buffer** | Keeps logins running and ships audits once recovered | Must ensure durable buffering, monitor capacity, prevent crash loss |
| **Best-effort for auxiliary telemetry** | Keeps metrics/debug logs from blocking core flows | Unsuitable as **sole audit evidence** where reliability is mandated |

This decision must be **approved against threat model, criticality, legal/contractual obligations, and SLOs**. Never silently drop events while reporting the pipeline "healthy." Nor should you extend KDF exposure unboundedly by endlessly retrying audit calls inline inside login requests.

### 8.3. Integrity and tamper resistance

Combine complementary controls:

- **Authenticated, encrypted transport**, authorizing which services may publish to which topics/tables.
- **Append-only storage** permissions for application roles, separating write, read, and admin roles while restricting deletes/edits.
- **WORM/immutable retention** where supported by infrastructure and required by policy.
- Recording collector receipt timestamps, IDs/sequences, and tracking dropped or duplicate event counts.
- Storing **digests/signatures or integrity chains** when tamper evidence is needed; keep HMAC/signing keys in a trust domain separate from the log store with a rotation plan.
- Replicating copies/evidence to a centralized system where application accounts lack delete permissions.

**A hash chain alone does not guarantee immutable logs** if an attacker can modify records, recompute the chain, and access the same keys/store. Separate privileges and protect keys/evidence externally. Auditing can also miss events if the emitting host is compromised **prior to event creation**; reliability always has boundaries.

## 9. Using audits to detect login attacks

### 9.1. Anomaly patterns to monitor

| Signal | Hypothesis | Avoid jumping to conclusions |
| --- | --- | --- |
| Many failures on **one account ref** | Targeted password guessing | Forgetful users also trigger bursts of errors |
| One network origin probes **many identifiers** | Password spraying / username enumeration | Corporate NATs/proxies multiplex many users |
| Many origins probe the same identifier rapidly | Botnet or distributed credential stuffing | Correlate device, ASN, session, and other signals |
| Sudden spike in `throttled` rate | Guessing campaign or misconfigured rate limit | Policy updates can also spike throttling |
| `factor.verified` followed by repeated MFA failures | Password may be valid while second factor blocks access | Never assume compromise automatically |
| `login.succeeded` from unusual context | Potential account takeover | Geo/IP shifts can result from VPNs or travel |
| Many failed `rehash_completed` events | Upgrade bug or DB write conflicts | Do not confuse with wrong passwords |
| Audit volume drops to 0 while login traffic remains high | Broken audit pipeline | Could be deploy, routing, or load shifts; investigate promptly |

In credential stuffing, attackers already possess valid passwords leaked elsewhere. **High hash costs do not stop logins using valid passwords**; auditing helps detect abnormal patterns and measure the effectiveness of MFA, rate limiting, and user alerts.

### 9.2. Meaningful metrics and alerts

- `auth.login.failed` counts per time window, pseudonymized account, and **trusted network origin**.
- Failure-to-success **ratios** by app, region, and auth method against dynamic baselines.
- Flows blocked by `throttled` or escalated to extra MFA.
- `factor.verified` events that fail to reach `login.succeeded` within valid flow TTLs.
- Legacy hash rehash rate, format/cost verification errors, KDF p95/p99 latency, and login queue health.
- Audit ingest lag, backlog depth, duplicate rate, and divergence between **login traffic** and event counts.

Alert thresholds must be **measured and tuned** per product; rules like "10 failures per minute" are not universal. Separate investigative alerts from **automatic account lockouts**: attacker-triggered hard locks cause DoS against valid users. Combine risk signals, attempt limits, and strong authentication.

### 9.3. Distinguishing online password attacks from DB leaks

**Online attacks:** events show up at the API, rate limits curb attempts, and audits record the activity.

**Offline attacks:** if a hash DB is copied, attackers test candidates on their own machines; **zero login audit events appear per offline guess**. Login auditing must therefore pair with DB/backup access controls and monitoring, high-cost password KDFs, unique random salts, strong password policies, and breach response procedures.

## 10. Privacy, access control, and retention

Login audits carry sensitive behavioral data reflecting networks, schedules, devices, and identities. Apply **purpose-driven data minimization**:

1. Define *why* each field is collected and who may query it.
2. Prefer internal IDs or keyed pseudonyms when sufficient, instead of retaining unnecessary plaintext.
3. Enforce role-based access: ops teams need aggregates, investigators get scoped detailed access, and queries/exports themselves are audited.
4. Encrypt in transit and at rest as needed, isolating keys and secret managers from the audit DB.
5. Set retention aligned with contractual/legal/policy mandates and investigative needs; enforce controlled deletion/anonymization upon expiry.
6. Restrict exports and forbid sharing raw data to dev environments or under-protected analytics tools.
7. Maintain workflows for personal data rights requests where regulations apply, balanced against evidence preservation obligations.

**No single default retention window fits every jurisdiction and system.** Retention may differ from debug logs, and differ across successes, failures, and admin actions. Never keep data forever simply because storage is cheap.

### 10.1. Log injection and controlling client-supplied inputs

Usernames, user-agents, URLs, headers, and free-text fields can inject newlines, control characters, or multi-line spoofed entries into text logs. Use **structured logging**, vetted JSON serializers, length caps, input sanitization/allowlists, and never concatenate strings like:

```text
INSECURE:
log("login failed: " + raw_username + " " + raw_user_agent)
```

Never place raw exception messages or SQL errors into `reason_code`. Codes must come from a known enum; debug details belong in a separate channel without secrets.

## 11. End-to-end audit testing

Testing does not stop at "the event printed to console." Verify **semantics, privacy, and reliability** across scenarios:

| Scenario | Expected audit | What to verify |
| --- | --- | --- |
| Wrong password for existing user | `auth.login.failed` | No `login.succeeded`, no password/hash logged |
| Non-existent username | Failure event per policy | Response doesn't leak existence; identifier pseudonymized if needed |
| Right password, wrong MFA | `factor.verified`, `mfa.failed` | **No** `login.succeeded` or session issued |
| Right password and MFA, session created | Per-step events plus `login.succeeded` | Same flow ID across steps, no session secret logged |
| Right password, DB/session store error | `auth.login.error` or equivalent | No success emitted when session was not issued |
| Rate-limited before verify | `auth.login.throttled` | Skips KDF when blocked early; no account leak |
| Corrupt hash or cost over threshold | Appropriate internal error code | Fails closed, no excessive CPU/RAM, no PHC logged |
| Rehash bcrypt/PBKDF2 to Argon2id | `auth.password.rehash_completed` post-verify | Algorithm/policy names only; no hash or salt logged |
| Concurrent password change and rehash | Controlled conflict event | Newer password not overwritten; no false rehash success |
| Collector disconnected | Outbox/buffer/retry/alerts per policy | No silent drops; distinguishes pending vs. delivered |
| Duplicate or reordered queue delivery | Deduplicated by event ID | Timestamp/sequence ordering handles late arrivals |
| Distributed login burst | Metrics/alerts by source and subject ref | Bounded noise, no unintended mass lockouts |
| Header containing newlines/special chars | Structured event with sanitized fields | No fake log lines or broken parsers |
| Schema change v1 → v2 | Consumers read compatibly or migrate | Investigative fields preserved |

### 11.1. A useful invariant test

In integration tests, after a flow that **verifies the password yet fails MFA**, assert invariants:

```text
exists(auth.factor.verified, flow_id) == true
exists(auth.mfa.failed, flow_id) == true
exists(auth.session.issued, flow_id) == false
exists(auth.login.succeeded, flow_id) == false
```

When testing against async sinks, tests must **wait with a timeout for ingestion convergence**; never use short arbitrary sleeps to declare events missing. Also test a successful flow after session commit to verify `login.succeeded` is never emitted prematurely.

### 11.2. Coverage and consistency checks

Compare login request counts with event counts per service; check for missing flow IDs, duplicate event IDs, contradictory states, growing backlogs, and stale events. Do not expect a literal 1:1 ratio since one flow emits multiple events and some requests fail pre-auth—what matters is a **clearly specified event contract**.

## 12. Common design mistakes

| Mistake | Right practice |
| --- | --- |
| Logging "login success" as soon as `PasswordHasher.verify()` returns True | Emit success only after all mandatory factors, policies, and session creation finish |
| Storing raw request bodies for easier debugging | Use field allowlists; never store passwords/OTPs/tokens |
| Recording full bcrypt/PHC Argon2id hashes in audits | Store algorithm/policy info only when needed; never duplicate verifiers |
| Using `SHA256(email)` and calling it anonymous | Consider keyed HMAC, assess linkability and data policies |
| Treating client `X-Forwarded-For` as the true IP | Trust headers only from properly configured trusted proxy hops |
| Logging plain text lines `user login failed` | Enforce clear schema/version/event ID/flow ID/outcome |
| Assuming `emit()` means durable persistence | Implement outbox/queue/retry/dedup/metrics per reliability needs |
| Retrying infinitely inline during login requests | Bound load, use durable buffers, circuit breakers, and approved error policies |
| Assuming exposed hashes trigger login audits when cracked | Offline cracking bypasses login APIs; monitor DBs/backups |
| Treating all traffic from one IP as bots | NATs, proxies, mobile networks share IPs; combine multiple signals |
| Cranked rate limits locking every probed account | Abusable for account lockouts; design risk-proportionate defenses |
| Retaining audit logs forever "just in case" | Enforce purpose-bound retention and personal-data governance |
| Formatting error logs with user-controlled strings | Structured logging, enum reason codes, length/sanitization bounds |
| Relying on a hash chain alone for immutability | Separate access rights, keys, and storage; sources can still drop pre-emit |

## 13. Practical exercises and solutions

### Exercise 1 — When did login actually succeed?

**Prompt:** An API verifies a password, emits `auth.login.succeeded`, and then initiates MFA. The user enters the wrong OTP. What is wrong with the audit trail?

**Solution:** The success event fired **too early**. Emit `auth.factor.verified` after password match; emit `auth.mfa.failed` on wrong OTP; emit neither `auth.session.issued` nor `auth.login.succeeded`.

### Exercise 2 — Which fields must be stripped?

**Prompt:** A JSON log contains `email`, `password`, `argon2_phc`, `otp`, `ip`, `flow_id`, and `result`. Classify each field.

**Solution:** **Never log** `password`, `argon2_phc`, or `otp`; email/IP are identifying fields requiring purpose review, access controls, and minimization or pseudonymization; server-generated `flow_id` and enum `result` are proper audit fields. Never store raw request JSON.

### Exercise 3 — Why isn't `SHA256(email)` enough for privacy?

**Prompt:** A team replaces plaintext emails with SHA-256 of emails and publishes the audit table broadly. Can emails be considered fully anonymized?

**Solution:** No. Emails can be guessed and hashed in bulk for lookup matching. To link events without plaintext emails, consider **keyed HMAC**, manage key versions, retention, and access controls; outputs remain linkable data.

### Exercise 4 — Duplicate event delivery

**Prompt:** The service emits an event, the collector writes it, yet the ACK drops. The service retries and the collector receives the same event again. How should this be handled?

**Solution:** Keep a stable `event_id` across retries, implement sink-side deduplication/idempotent inserts, track duplicate metrics, and monitor retries. Never assume queues guarantee exactly-once delivery in all scenarios.

### Exercise 5 — Audit sink outage

**Prompt:** A login succeeds while the collector is temporarily unreachable. Should we immediately drop logs and return success normally?

**Solution:** There is no single rule for every system; **never silently drop events if auditing is mandatory**. Consider a transactional outbox/durable buffer, bounded retries, and alerts; critical actions may fail closed under approved policy. Balance availability against evidentiary obligations.

### Exercise 6 — Is it definitely a brute-force attack?

**Prompt:** Many failed logins arrive from one IP targeting many accounts. The system plans to lock every attempted account and mark them "compromised."

**Solution:** This is a **signal to investigate**, not proof of compromise. The IP could be a shared NAT/proxy, and attackers might be trying to cause lockouts. Combine velocity, identifier patterns, MFA, known devices, ASN, login outcomes, and risk policy; apply measured throttling.

### Exercise 7 — Why are there no events when DB hashes are cracked offline?

**Prompt:** A DB containing bcrypt hashes was copied, yet login audits show zero extra failures. Does that prove nobody is guessing passwords?

**Solution:** **No.** Attackers crack hashes offline outside the API. Enforce and audit DB/backup access controls, choose appropriate KDFs/costs with unique salts, and maintain breach response processes.

### Exercise 8 — What should rehashing log?

**Prompt:** After verifying legacy bcrypt, the service rehashes to Argon2id. A developer wants to log both the old bcrypt string and new PHC string to prove success.

**Solution:** Never log verifiers. Emit `auth.password.rehash_completed` with `from_algorithm=bcrypt`, `to_algorithm=argon2id`, `policy_version`, `flow_id`, outcome, and access-controlled account ref. Emit success only after the DB update succeeds without conflict.

### Exercise 9 — Misleading time and ordering

**Prompt:** An MFA event arrives before password-verified due to queue retries, yet `occurred_at` shows password preceded MFA. Is the audit trail broken?

**Solution:** Not necessarily. **Collector arrival order** differs from **event occurrence order**. Rely on `occurred_at`, `received_at`, flow IDs, sequences, or controlled causal references; watch for clock skew and late events. Never rely solely on queue arrival order.

### Exercise 10 — Testing for log leaks

**Prompt:** QA wants to prove the system never logs passwords/OTPs/tokens into audits. Is searching one application log file sufficient?

**Solution:** No. Inspect every relevant sink—collectors, queues, DLQs, traces, error trackers, backups, and test fixtures—using synthetic data across error/retry paths and all auth branches. Enforce field allowlists at emission and check access controls/retention.

## 14. Login auditing implementation checklist

- [ ] Event taxonomy and schema versions are consistent across services.
- [ ] `login.succeeded` is emitted only after **all mandatory factors and sessions** complete.
- [ ] Every flow carries a server-generated correlation ID; every event has a unique ID for deduplication.
- [ ] UTC timestamps, collector receipt times, and ordering/lateness rules are defined as needed.
- [ ] Zero logging of passwords, bcrypt/PHC/PBKDF2 verifiers, salts/peppers, OTPs, reset tokens, session cookies, or access tokens.
- [ ] Identifying fields (account ID, IP, email, user-agent) are minimized, access-controlled, and retention-bounded by purpose.
- [ ] Pseudonymous identifiers use keyed HMAC where appropriate, avoiding unkeyed hashes or false anonymization claims.
- [ ] Network addresses come exclusively from trusted proxy layers, never untrusted client headers.
- [ ] Event types/reasons/outcomes use allowlisted enums without raw request/exception dumps.
- [ ] Reliable event delivery with sink-outage detection and policy-driven retry/backpressure/dedup.
- [ ] Audit store separates read/write roles, protects transit and storage, and enforces tamper/deletion controls.
- [ ] Monitoring tracks audit event rates, backlogs, ingest lag, delivery failures, duplicates, and login anomalies.
- [ ] Legacy-to-new KDF rehash logs outcomes **without raw hashes** and never emits success if DB CAS fails.
- [ ] Rate limiting, MFA/passkeys, anti-credential-stuffing, and DB/backup monitoring operate alongside auditing.
- [ ] Integration tests cover failed logins, failed MFA, successes, session errors, throttling, collector outages, retries, and concurrent updates.
- [ ] Retention periods, export rights, and investigative procedures meet current policy/regulatory mandates.

**Completion criteria:** You can design **event-driven login auditing**, distinguish password/MFA/session states, record sufficient trace and alerting data **without leaking authentication secrets**, and understand audit limits against offline guessing, pipeline reliability guarantees, and how audit data hardens a secure login flow.

### References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security event fields, excluded sensitive data, integrity, log protection, and untrusted inputs.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): multi-step authentication, generic error responses, anti-enumeration, and login hardening.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, PBKDF2, salts, peppers, compute cost, and hash upgrades.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): identity verification principles, authenticators, and session lifecycles.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800-92/final): organizing collection, analysis, protection, and retention of security logs.
- [MITRE ATT&CK — Brute Force (T1110)](https://attack.mitre.org/techniques/T1110/): recognizing password guessing, password spraying, and credential stuffing behaviors.
