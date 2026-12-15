# Never Log Password Hashes: Monitoring Authentication Systems Without Exposing Verifiers

**Chapter:** Logging and Telemetry  
**Topic:** Never Log Password Hashes  
**Module Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords safely against offline guessing threats; distinguishing password hashing from two-way encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning work factors, upgrading verifiers, and securing login flows.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a **password verifier** remains sensitive data even when produced by a one-way password KDF.
2. Distinguish **plaintext passwords, encoded hashes, salts, peppers, OTPs, tokens**, and metadata that may appear in logs.
3. Identify leak paths across **loggers, request middleware, ORM/SQL binds, APMs, trace spans, exceptions, queues, crash dumps, and CI artifacts**.
4. Design **structured logging using an allowlist of fields** instead of logging raw credential objects and trying to mask them with regex.
5. Collect metrics, security audits, and distributed traces sufficient to detect brute force, KDF DoS, rehash failures, and migration progress **without exposing verifiers**.
6. Write Python/Node.js example code that emits auth events safely, test it with fixtures, and analyze residual risks.
7. Respond when logs have already exposed credential material, and define retention, access control, incident response, and complementary defense layers.

## 1. Why Must Password Hashes Be Kept Out of Logs?

A password record may contain an encoded verifier such as:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
$2b$12$<bcrypt-encoded-salt-and-digest>
~~~

These are **structural placeholders for illustration**, not real hashes. Argon2id, bcrypt, scrypt, or PBKDF2-HMAC hashes cannot be "decrypted" back into passwords via a standard decryption operation. However, the fact that a verifier is **one-way** does not make it public data.

If someone obtains the **salt + scheme/parameters + password hash**, they generally have everything needed to guess the password offline:

~~~text
Stolen verifier
  ├─ scheme / variant / cost
  ├─ salt
  └─ derived digest

Attacker picks a candidate
  → runs the same password KDF on their own machine
  → compares output against the captured digest
  → repeats with another candidate
~~~

These attempts **do not pass through the login API**. As a result, server-side rate limits, temporary lockouts, and CAPTCHAs cannot stop an attacker from testing millions of candidates on their own hardware. KDF work factors raise the cost of attack, yet common passwords or passwords leaked elsewhere can still be guessed.

> **Never write full password verifiers into logs, traces, metrics, audit events, or exception messages.** A hash is sensitive data that requires protection even though it is not plaintext.

### Data Classification Table

| Data | Role | May It Be Logged Raw? |
| --- | --- | --- |
| **Plaintext password** | User-supplied secret | **No** |
| **Argon2id PHC / bcrypt string / scrypt/PBKDF2 verifier** | Data enabling offline guessing | **No** |
| **Salt** | Typically public value, unique per verifier | Unnecessary in routine logs; avoid creating a complete copy alongside the digest |
| **Pepper / HMAC key** | Additional secret kept separate from DB | **Absolutely not** |
| **OTP / MFA recovery code** | Short-lived or single-use authenticator | **No** |
| **Session/refresh token / API key** | Bearer credential capable of granting access | **No** |
| **Password scheme** | argon2id/bcrypt/scrypt/pbkdf2 | Can be logged via allowlist |
| **KDF policy version** | Application security policy | Can be logged if server-managed |
| **Cost bucket** | Validated cost tier | Can be logged when needed to evaluate migration |
| **Error code/outcome** | mismatch, throttled, backend_failure | Can be logged via enum |

**Salt differs from pepper:** salt is not a secret, yet a password hash paired with its salt forms the material an attacker needs to guess candidates. A pepper is an actual secret managed outside the database and must never enter logs. Per-record salts and strong KDFs do not mean you can ignore the security of verifier copies.

## 2. Threat Model: Log Storage Creates a Shadow Database

Credential records usually reside in a tightly permissioned table. Yet a single debug statement can send them to centralized logging:

~~~mermaid
flowchart LR
    U["User password"] --> A["Auth application"]
    A --> V["KDF verify"]
    V --> D[("Credential DB")]
    A --> L["App logger / stdout"]
    L --> C["Collector"]
    C --> S[("Central log storage")]
    S --> E["Search / dashboard / export"]
    A --> T["APM / tracing SDK"]
    T --> TS[("Trace storage")]
    A --> X["Exception reporter"]
    X --> XS[("Error reports")]
~~~

Log storage may:

- Allow far more personnel to access it than the credential database.
- Retain data for weeks or months, create backups, and build search indexes.
- Forward events to SIEMs, analytics platforms, vendors, or ticketing systems.
- Permit CSV exports, dashboard sharing, or incident attachments.
- Aggregate logs across different tenants, regions, and services.
- Have retention, encryption, secret scanning, and ACL configurations that do not match the DB.

An attacker who compromises only a log viewer, a support account, or an integration token can obtain verifiers without ever having `SELECT` permission on the credentials table.

### Potential Impacts

1. **Offline guessing:** logged hashes support testing password candidates on an attacker's machine.
2. **Expanded exposure surface:** logs, archives, traces, and vendor exports become stores of credential material.
3. **Privacy/correlation:** logs can link accounts, algorithms, reset timestamps, and session events.
4. **Exposure of stronger material:** if passwords, peppers, reset tokens, or bearer tokens are also logged, severity increases further.

Actual risk depends on password entropy, work factors, peppers, and the scope of exposed data. Do not claim an exposed hash automatically equals a compromised account; equally, do not treat it as "just harmless technical data."

## 3. Telemetry Channels Do Not Serve the Same Purpose

| Channel | Purpose | Potentially Useful Fields | Must Not Contain |
| --- | --- | --- | --- |
| **Application log** | Debugging and incident troubleshooting | request_id, route, outcome, error_code | Passwords/hashes/tokens, raw bodies |
| **Security audit** | Tracking security events | access-restricted account_id, event, version, timestamp | Raw verifiers, OTPs, peppers |
| **Metrics** | Counts, latency, alerting | outcome, scheme, cost bucket, p95 | Secrets, account_id as a label |
| **Distributed trace** | Finding latency across services | span name, duration, bounded attributes | Passwords, verifiers, Authorization/Cookie |
| **APM/error report** | Error visibility and stack traces | error code, release, correlation ID | Locals containing secrets, request dumps |
| **DB/ORM logs** | Query analysis | SQL template, duration, affected rows | Bind values for `password_hash` |
| **Crash/heap dump** | Deep failure investigation | Only under strict restricted-access mechanisms | Never auto-shipped to general log stores |

Disabling application logs **does not automatically disable** body capture at the reverse proxy or SQL parameter logging in the ORM. To be sure, you must understand the data path **from request ingress to every observability storage system**.

### What Do We Need to Know When Login Fails?

Usually it is enough to know:

~~~text
event = AUTH_PASSWORD_VERIFY
outcome = mismatch
scheme = argon2id
policy_version = kdf-policy-v4
duration_bucket = 100-250ms
request_id = server-generated-ID
~~~

There is no need to know the candidate password entered or the stored digest. If an encoded verifier is malformed, **`error_code=INVALID_VERIFIER_FORMAT`** and a correlation ID pointing to a restricted-access store for investigation are sufficient.

## 4. Direct and Indirect Leak Paths

A direct data-exposure call:

~~~python
# WRONG — never use in production.
# logger.info("stored password hash: %s", stored_hash)
~~~

Harder-to-spot bugs, however, often do not mention `password_hash` by name.

| Leak Point | Illustration | Why It Is Easy to Miss |
| --- | --- | --- |
| Full object serialization | `logger.debug(account)` | ORM/dataclass `repr` includes every field |
| JSON dump | `json.dumps(account.__dict__)` | No allowlist applied |
| Exception text | `Error("bad hash: " + verifier)` | Auto-reported to APM |
| SQL bind logging | `UPDATE password_hash = ?; params=[hash]` | Enabled in ORM/driver rather than auth handler |
| HTTP request capture | `POST /login` body containing password | Captured by proxy/APM |
| Response capture | API/GraphQL returning excess credential fields | Not inside logging code |
| Trace attribute | `span.set_attribute("auth.hash", hash)` | Sent to trace backend |
| MDC/log context | `context["account"] = full_object` | Auto-attached to all subsequent logs |
| Event bus/outbox | `PASSWORD_CHANGED` event containing `new_hash` | Queues and DLQs retain copies |
| Crash dump | Heap contains password, hash, pepper | Snapshot saved as artifact |
| CI test failure | Assertion prints entire object with hash | Build logs are shared |
| Support ticket | Dashboard screenshot showing verifier | Leaves DB security boundary |

**Do not look only for strings containing the word `password` in your threat model.** Fields named `verifier`, `digest`, `credential`, `encodedPassword`, `pwd_hash`, or `hash_value` must also be treated as credential material in context.

## 5. Never Log Full Models or Request DTOs

Python example:

~~~python
from dataclasses import dataclass

@dataclass
class AccountRecord:
    account_id: str
    email: str
    active: bool
    password_hash: str

account = AccountRecord(
    account_id="fixture-user-42",
    email="fixture@example.invalid",
    active=True,
    password_hash="[fake-verifier-fixture]",
)

# WRONG: dataclass repr can expose password_hash.
# logger.debug("account=%r", account)

def safe_account_view(record: AccountRecord) -> dict:
    return {
        "record_type": "account",
        "active": bool(record.active),
    }
~~~

Renaming `password_hash` to `digest` or `credential` does not make it safe. Another serializer can still pull in all fields.

### Do Not Rely Solely on `__repr__`/`toString` Field Hiding

A model can mark a secret field as "exclude from repr." That helps, but **is not enough**:

- A JSON serializer may still include the field in output.
- An ORM parameter logger does not use the object's `repr`.
- An APM agent may inspect request DTOs or local variables directly.
- Another code path may clone the object into an event payload.

**Default approach:** build log views strictly from **allowlisted fields**, and never pass raw credential objects into logger APIs.

## 6. Avoiding Data Exposure in Exception and Error Reporting

An anti-pattern:

~~~python
# WRONG:
try:
    result = hasher.verify(stored_hash, candidate)
except Exception as exc:
    logger.exception(
        "Verify failed: hash=%s candidate=%s error=%s",
        stored_hash,
        candidate,
        exc,
    )
~~~

In this case the log can contain **both the password and the hash**, while the exception formatter may append additional context.

### Proper Handling

- Distinguish **`PASSWORD_MISMATCH`** from **`INVALID_VERIFIER_FORMAT`**, **`UNSUPPORTED_SCHEME`**, **`KDF_COST_OUT_OF_BOUNDS`**, **`KDF_BACKEND_ERROR`**, and **`PEPPER_UNAVAILABLE`**.
- Log allowlisted error codes; do not log raw `exception.message` if the library can embed the verifier.
- Configure error reporters to avoid capturing request bodies, local variables, and auth headers.
- Never construct exception messages containing encoded hashes.
- Route client responses through generic errors to reduce account enumeration while keeping internal telemetry aware of the exact failure category.
- On infrastructure failures, **fail closed**; never fall back to SHA-256 or omit the pepper.

**Do not assume every stack trace captures locals by default.** Depending on runtime and SDK, this feature may be toggled on or off. Always review the actual configuration rather than guessing.

## 7. Allowlist-Based Structured Logging Instead of Post-Hoc Redaction

A well-designed event has a finite schema:

~~~json
{
  "event": "AUTH_PASSWORD_VERIFY",
  "outcome": "mismatch",
  "scheme": "argon2id",
  "policy_version": "kdf-policy-v4",
  "duration_bucket": "100-250ms",
  "error_code": "PASSWORD_MISMATCH",
  "request_id": "server-generated-ID"
}
~~~

These fields answer "why did login fail and do we need to inspect the KDF service?" without storing passwords or verifiers.

| Field | Allowed? | Notes |
| --- | --- | --- |
| event, outcome, error_code | Yes | Finite enums defined by the server |
| scheme | Yes | argon2id/bcrypt/scrypt/pbkdf2/unknown |
| policy_version | Yes | Server-managed policy ID |
| duration_bucket | Yes | Not tied to account or password |
| request_id | Yes | Server-generated random ID; never used as an auth token |
| account_id | Conditional | Only in restricted-access audit stores with appropriate retention |
| email / raw IP | Conditional | PII; requires clear purpose, access controls, and retention |
| password / password_hash | **No** | Credential material |
| salt / pepper / OTP / reset_token | **No** | Unnecessary for telemetry; several are secrets |
| headers.authorization/cookie | **No** | Contains bearer credentials |
| raw_exception / request_body | No in auth logs | Can indirectly contain all of the above |

**Never allow clients to inject custom fields** into log events or accept arbitrary dictionaries from requests for serialization. If a new event type is needed, update the schema and tests.

## 8. Python: A Safe Emitter for Login Logs

The snippet below uses standard Python logging and an explicit allowlist. It does not invoke a KDF—its sole purpose is demonstrating **minimal-data telemetry**.

~~~python
import json
import logging
import secrets

logger = logging.getLogger("auth.security")

EVENTS = {
    "AUTH_PASSWORD_VERIFY",
    "PASSWORD_CHANGED",
    "PASSWORD_RESET_COMPLETED",
    "PASSWORD_VERIFIER_REHASHED",
}
OUTCOMES = {"success", "mismatch", "failed", "throttled"}
SCHEMES = {"argon2id", "bcrypt", "scrypt", "pbkdf2", "unknown"}
ERROR_CODES = {
    "NONE",
    "PASSWORD_MISMATCH",
    "THROTTLED",
    "INVALID_VERIFIER_FORMAT",
    "UNSUPPORTED_SCHEME",
    "KDF_COST_OUT_OF_BOUNDS",
    "KDF_BACKEND_ERROR",
    "PEPPER_UNAVAILABLE",
    "MFA_REQUIRED",
}

def new_request_id() -> str:
    # For log correlation only; never use as a session token.
    return secrets.token_hex(12)

def emit_auth_event(
    *, event: str, outcome: str, scheme: str,
    error_code: str, request_id: str,
) -> None:
    if event not in EVENTS:
        raise ValueError("Invalid event type")
    if outcome not in OUTCOMES:
        raise ValueError("Invalid outcome")
    if scheme not in SCHEMES:
        raise ValueError("Invalid scheme")
    if error_code not in ERROR_CODES:
        raise ValueError("Invalid error code")
    if not isinstance(request_id, str) or len(request_id) != 24:
        raise ValueError("Invalid correlation ID")
    if any(c not in "0123456789abcdef" for c in request_id):
        raise ValueError("Invalid correlation ID")

    payload = {
        "event": event,
        "outcome": outcome,
        "scheme": scheme,
        "error_code": error_code,
        "request_id": request_id,
    }
    logger.info("%s", json.dumps(payload, separators=(",", ":")))

emit_auth_event(
    event="AUTH_PASSWORD_VERIFY",
    outcome="mismatch",
    scheme="argon2id",
    error_code="PASSWORD_MISMATCH",
    request_id=new_request_id(),
)
~~~

### Strengths and Limitations

**Strengths:** the function accepts no password or hash, and every field value belongs to an enum or is server-generated. No account object or request body is passed.

**Limitations:** other code can still call the logger with a hash; reverse proxies and APMs can still capture secrets on their own. This example must be paired with testing across **every sink**. If a service receives `request_id` from a client header, it should not use it directly as a trusted correlation ID without sanitization, length bounds, and log-injection prevention.

A KDF library may produce a verifier containing algorithm/parameters/salt. **Do not log the full encoded verifier** simply because the API returns a convenient string.

## 9. Node.js: Logging Only Vetted Fields

~~~javascript
// Pseudocode using a logger that supports structured objects.
// Exact API varies by package.
const schemeAllowlist = new Set([
  "argon2id", "bcrypt", "scrypt", "pbkdf2", "unknown"
]);

function emitAuthEvent(logger, outcome, scheme, requestId) {
  const validOutcomes = new Set([
    "success", "mismatch", "failed", "throttled"
  ]);
  if (!validOutcomes.has(outcome)) {
    throw new Error("Invalid telemetry outcome");
  }
  if (!/^[0-9a-f]{24}$/.test(requestId)) {
    throw new Error("Invalid correlation ID");
  }
  logger.info({
    event: "AUTH_PASSWORD_VERIFY",
    outcome,
    scheme: schemeAllowlist.has(scheme) ? scheme : "unknown",
    request_id: requestId
  }, "auth event");
}

// WRONG:
// logger.error({ account, request: req, error: err }, "login failure");
// If account contains passwordHash or request contains password,
// the serializer may write that data into logs.
~~~

**No logger library by itself proves the entire system is safe.** You must understand how the logger handles objects, redaction paths, error serialization, and HTTP middleware.

## 10. Redaction Is Only Defense-in-Depth

Many frameworks include features to strip or replace sensitive fields before emitting logs:

~~~text
req.body.password
account.passwordHash
credential.encodedVerifier
headers.authorization
headers.cookie
reset.token
mfa.otp
~~~

Yet name- or regex-based redaction easily misses cases:

- Aliases: `pwd_hash`, `digest`, `secret_blob`, `tokenValue`.
- Objects serialized into strings before the filter runs.
- Nested properties or values inside arrays.
- SQL bind values or exception text that bypasses the filter.
- PHC/bcrypt hashes in alternate formats or base64-encoded.
- Data already sent to APM before the redactor executes.
- Overly long error/malicious payloads that overwhelm regex processing.

Therefore, the defense priority should be:

1. **Do not collect secrets at the source.**
2. **Allowlist required fields** and constrain values via enums/bounds.
3. Apply **fallback redaction/filtering** at the logger and collector.
4. Enforce **ACLs, encryption, and retention** at every sink.
5. Test with fixtures and inventory export capabilities from dashboards and vendors.

A regex masking strings starting with `argon2id` is insufficient because systems may use bcrypt, scrypt, custom PBKDF2 formats, raw digests, or renamed credential fields.

## 11. SQL/ORM Logs Can Expose Password Hashes on UPDATE

Using prepared statements is the right defense against SQL injection:

~~~sql
UPDATE account_credentials
SET password_verifier = :new_encoded_hash,
    password_scheme = 'argon2id'
WHERE account_id = :account_id;
~~~

However, some ORMs or drivers may log bind values such as:

~~~text
SQL: UPDATE ... password_verifier = ?
params: ["$argon2id$v=19$...", "user-42"]
~~~

If debug SQL bind logging is enabled, credential material can appear even when the auth handler does not log directly.

### Required Controls

- Continue using **parameterized queries**.
- Never log bind values for password, verifier, pepper, or token fields.
- Audit loggers for ORMs, JDBC/drivers, DB proxies, and SQL slow-query tracers.
- Log **query template, duration, result count, lock wait, and error code** without binding secrets.
- Never dump DB rows containing hashes when debugging metadata or corruption.
- Check migrations, admin consoles, and scripts to ensure they do not print rows.
- Restrict observability collector permissions on query parameters and result sets.

**You do not necessarily have to disable all SQL logging.** Separating operational metadata from raw parameter values still lets you debug performance and CAS conflicts.

## 12. Distributed Tracing and APM Are Also Logs

A login trace may include:

~~~text
HTTP /login
  → DB account lookup
  → Argon2id verify
  → MFA provider call
  → session issuance
~~~

Use traces to see where bottlenecks occur; **there is no need to record hash values**.

### Span Attributes to Avoid Collecting

~~~text
auth.password
auth.password_hash
auth.verifier
db.bind.password_verifier
http.request.body
http.request.header.authorization
http.request.header.cookie
reset.token
mfa.otp
~~~

### Span Attributes That Can Be Used

~~~text
auth.operation = login
auth.kdf.scheme = argon2id
auth.kdf.policy_version = kdf-policy-v4
auth.kdf.duration_bucket = 100-250ms
auth.result = mismatch
auth.error_code = PASSWORD_MISMATCH
~~~

These are **illustrative custom attribute names**, not claims that all of them are official OpenTelemetry semantic conventions.

**Sampling does not protect secrets.** Even at 1% trace sampling, captured traces can still contain user verifiers. Sampling cannot replace avoiding secret capture in the first place.

## 13. Metrics: Measuring Security and Performance Without Putting Hashes in Labels

| Metric | Meaning |
| --- | --- |
| `auth_login_attempts_total{outcome,route}` | Detects brute force and login failures |
| `auth_kdf_verify_duration_seconds{scheme,policy}` | p50/p95/p99 KDF performance |
| `auth_kdf_inflight{region}` | Monitors concurrency and RAM budget |
| `auth_kdf_queue_depth{region}` | Detects backpressure |
| `auth_kdf_resource_denied_total{scheme}` | Records with excessive cost |
| `auth_password_rehash_total{outcome,scheme}` | Tracks migration progress and CAS conflicts |
| `auth_password_policy_drift_total{region}` | Nodes running different policies |
| `auth_mfa_challenge_total{outcome,method}` | Tracks MFA and providers |
| `auth_password_reset_total{outcome}` | Detects reset abuse |

Metric names are illustrative; follow your project's naming conventions and privacy requirements.

### Do Not Use Hashes or Account IDs as Labels

~~~text
WRONG:
password_verify_total{
  password_hash="$argon2id$...",
  account_id="user-42",
  email="user@example.test"
}

Consequences:
  - Verifiers sit in the time-series store.
  - Label cardinality explodes across accounts/hashes.
  - Dashboards/exports can leak data.
  - Violates data minimization.
~~~

For cost, if needed you can record an **approved cost bucket** rather than the full encoded string. Labels should be finite server-defined values, never arbitrary user input.

## 14. Security Audits Need Events and Versions, Not Hashes

An audit event might look like:

~~~json
{
  "event_id": "evt-fixture-123",
  "event_type": "PASSWORD_VERIFIER_REHASHED",
  "account_id": "internal-user-id",
  "old_scheme": "bcrypt",
  "new_scheme": "argon2id",
  "policy_version": "kdf-policy-v4",
  "credential_revision": 19,
  "outcome": "committed"
}
~~~

`account_id` here is appropriate only in a **restricted-access audit store**; it does not mean it should be used as a metric label or exposed publicly. There is no need to log `old_hash`/`new_hash`, candidate passwords, peppers, OTPs, or reset tokens.

Distinguish clearly between:

- **PASSWORD_CHANGED:** the user chose a new secret.
- **PASSWORD_RESET_COMPLETED:** the secret was replaced via a recovery flow.
- **PASSWORD_VERIFIER_REHASHED:** salt/cost/scheme changed while keeping the verified secret.
- **PASSWORD_VERIFY_FAILED:** verification mismatch.
- **AUTHENTICATION_COMPLETED:** all authentication/MFA policy requirements passed.

A rehash should not automatically send a "your password was changed" email, and you should not emit semantically wrong events just to feed metrics.

### Transactional Outboxes Must Not Carry Verifiers Either

Outbox events can carry an event ID, a protected account ID, event type, version, and timestamp. Never place a hash onto a message queue hoping consumers won't log it. Queues, DLQs, and event-bus backups are **additional copies of the data**.

## 15. Account Lifecycle Points Where Password Hashes Commonly Leak

Password hashing happens outside login as well. It occurs across several flows involving different secret-bearing objects.

### Registration

~~~text
POST /signup → validate input → fresh salt → password KDF
→ encoded verifier → database commit → account created event
~~~

Do not log the request body, password, salt, derived key, or encoded verifier. You may record the account-created outcome, scheme, policy version, and transaction status subject to privacy controls.

### Login

~~~text
POST /login → source/account rate limit → DB verifier lookup
→ KDF verify → MFA/risk checks → session issuance
~~~

Log enum outcomes such as `password_mismatch`, `backend_error`, `mfa_required`, and `throttled`. Do not log candidate passwords, credential records, or session tokens.

### Password Change

~~~text
POST /password/change → fresh auth/step-up → new password
→ new salt + KDF → CAS transaction → session revocation
→ security audit/notification
~~~

If a CAS conflict occurs due to a concurrent reset or change, log `error_code=CAS_CONFLICT` and the permitted credential revision. **Never dump `old_hash`/`new_hash`** to "compare what changed."

### Password Reset and Account Recovery

Reset/recovery may rely on high-entropy, single-use tokens or codes. Do not log reset tokens, recovery codes, URLs containing secrets, or the newly set password. After commit, emit `PASSWORD_RESET_COMPLETED` with metadata only—do not send the verifier over the event bus.

### Rehash to Upgrade Work Factors

~~~text
Old verifier verified → needs-upgrade policy → fresh salt/target KDF
→ CAS update → PASSWORD_VERIFIER_REHASHED audit
~~~

Log `old_scheme`/`new_scheme`, target policy, CAS outcome, and duration bucket. Do not log original or new encoded hashes.

**Note:** rehashing the verifier of the same password is not the user choosing a new password; audits and notifications must not conflate the two events.

## 16. Useful Metadata Without Logging the Full PHC String

An encoded verifier may contain:

| Scheme | Metadata Needed for Verify | What Should Be Logged |
| --- | --- | --- |
| Argon2id | Variant, version, m/t/p, salt, digest | scheme, policy ID, cost bucket |
| bcrypt | Prefix, cost, salt/hash | scheme, legacy/current classification |
| scrypt | N/r/p, salt, dkLen, digest | scheme, cost policy status |
| PBKDF2-HMAC | PRF, iterations, salt, dkLen, digest | scheme, legacy/current classification |

Do not slice a portion of the PHC string to log:

~~~text
WRONG:
  hash_prefix = verifier[:20]
  hash_suffix = verifier[-8:]

INSTEAD:
  scheme = argon2id
  policy_version = kdf-policy-v4
  verifier_status = current
  credential_revision = 19
~~~

Hash prefixes/suffixes are derived from the verifier and are unnecessary for most workflows. To identify a record, use a record ID or revision inside a restricted audit store.

### Avoid Logging Arbitrary Metadata from Corrupted Records

If a record has abnormal cost metadata, do not log that raw string as a metric label or event attribute. An attacker who can tamper with data or trigger errors could inject control characters and excessively long strings into logs. Use `error_code=KDF_COST_OUT_OF_BOUNDS` and a validated **cost bucket**.

## 17. Do Not Replace Real Passwords with a Fast Hash Fingerprint

An unsafe idea:

~~~python
# WRONG:
# logger.info("password_fingerprint=%s", hashlib.sha256(password).hexdigest())
~~~

Because human passwords often have low entropy, a single round of `SHA-256(password)` is **much easier to guess offline** than a high-cost Argon2id verifier. It also creates a deterministic value enabling correlation of password reuse.

Even a keyed `HMAC(password)` introduces extra key dependencies and unnecessary secret tracking; **never use passwords or verifiers as correlation IDs**.

Use a random server-generated `request_id`. If linking events by account is needed for investigation, use an internal account ID in a security audit store with ACLs, retention, and privacy controls.

### Why Not Log Part of a Password Hash?

Part of an encoded verifier can contain scheme, salt, or digest fragments. It is neither a stable account identifier nor necessary. An opaque record ID, credential revision, or event ID is enough for most debugging.

## 18. Troubleshooting KDF Migration Without Viewing Encoded Verifiers

When migrating from legacy bcrypt/PBKDF2/scrypt to Argon2id, common issues include:

- Library verify API changes across versions.
- Argon2id `m/t/p` inconsistent across nodes.
- Input profiles differing between raw UTF-8 and NFC.
- Pepper key version unavailable.
- Malformed or unsupported verifier format.
- CAS rehash always failing or racing.
- Nodes running different target policies causing a rehash loop.

Information that can be used for debugging:

~~~text
service_version = release-...
region = region-...
scheme = bcrypt
input_profile = utf8-raw-v0
kdf_policy = target-v4
verifier_status = legacy_allowed
outcome = backend_failure
error_code = KDF_BACKEND_ERROR
cas_outcome = conflict
~~~

There is no need to log stored verifiers, candidate passwords, peppers, or reset tokens. For corrupted records, investigate **within a restricted-access data source**, never by pasting hashes into tickets, chat, or email.

### Do Not Let Library Errors Open a Weaker Path

If Argon2id verification fails due to a backend issue or abnormal metadata, the application must **fail closed**. Do not fall back to single-round SHA-256, do not drop the pepper, and do not arbitrarily try every Unicode normalization profile. Logging an enum error code is enough to identify the incident.

## 19. Latency and KDF DoS: Observing Without Logging Secrets

Argon2id/scrypt are memory-hard, while bcrypt/PBKDF2 are CPU-intensive. To maintain availability, the application should monitor:

~~~text
auth_kdf_inflight
auth_kdf_queue_depth
auth_kdf_verify_duration_seconds
auth_kdf_resource_denied_total
auth_login_throttled_total
auth_kdf_backend_failure_total
auth_policy_drift_total
~~~

Labels can include scheme, region, policy version, and outcome—**finite values**, with no hashes, accounts, or emails.

For records with excessive or abnormal `m/t/p` metadata, **enforce bounds before the KDF** and record an `error_code` rather than formatting raw data. Never use overload incidents to automatically lower work factors during an attack.

**Cost metadata is not secret like a password, yet using unvalidated raw values as metric labels can cause cardinality explosion, log injection, or privacy leaks.**

## 20. Privacy and Retention Still Apply to Account IDs, IPs, and Emails

Removing password hashes alone does not make all logs safe. Some data used to prevent brute force and account takeover can still be PII:

- Account ID, username, email/phone.
- IP address, user-agent, device identifiers.
- Login timestamps and reset history.
- MFA status, risk signals, or access geography.

Security audits may need account IDs for approved purposes, whereas metrics should use non-identifying labels. Application logs usually need only a random correlation ID, event type, and outcome.

### Access Controls and Retention

- Separate permissions across developer, support, security, operations, and vendor access.
- Encrypt log data in transit and at rest per policy.
- Restrict retention, exports, downloads, and dashboard sharing.
- Verify whether collectors spool to disk during network failures.
- Control archives, backups, and copies inside SIEMs.
- Never transfer credential material into support tickets or chat.
- Maintain an incident response procedure for when logs contain secrets.

**1% sampling or 24-hour retention still does not make logging a password hash acceptable.** A copy within that window can still be accessed.

## 21. CI/CD and Staging Must Also Enforce No-Hash Logging Policies

Tests may use synthetic fixtures, yet build/CI output is sometimes broadly viewable or retained long-term.

Rules:

1. Use **synthetic** passwords and verifiers; never import production credential dumps.
2. Never pass production peppers/keys into CI.
3. Never print full credential models on assertion failures.
4. Never enable verbose SQL bind logging on auth data.
5. Block HTTP body capture on signup/login/reset/change endpoints.
6. Test APM/error reporters in a deployed environment, not just logger unit tests.
7. Never allow screenshots or debug sessions containing real hashes into tickets.
8. When using synthetic fixtures, keep markers clear enough for downstream verification.
9. Never automatically upload heap dumps to shared artifacts.
10. Re-test whenever upgrading loggers, ORMs, drivers, KDF libraries, or telemetry collectors.

### Crash Dumps Are a Special Case

Heap/core dumps can contain plaintext passwords, verifiers, peppers, and tokens at the moment of capture. While not a routine log line, they still require strong ACLs, encryption, short retention, and restricted investigation workflows.

Do not claim that clearing a password variable or calling the garbage collector removes all secrets from crash dumps; immutable strings and runtime copies can still remain.

## 22. Sentinel Tests: Detecting Captured Data Before Deployment

A useful strategy is to create **fixture accounts and credentials** with a distinct marker in an authorized environment, then inspect every sink.

### Procedure

1. Create a synthetic account and a test-only password marker.
2. Hash it with Argon2id/bcrypt fixtures in the test environment; record the hash **only inside the protected runner**, never pushing it to logs.
3. Exercise signup, successful login, failed login, change, reset, and recovery.
4. Trigger malformed verifiers, out-of-bounds KDF cost, and unavailable KMS in the test environment.
5. Inspect app logs, ORM binds, API gateway, APM, tracing, error reports, metrics, queues/DLQs, and CI artifacts.
6. Search for the password marker, encoded fixture verifier, and test bearer tokens.
7. If a leak is detected, fix source capture and add a regression test.
8. Re-run after any change to serializers, SDKs, ORMs, auth libraries, or debug configs.

Never use real user passwords or raw production DB dumps for testing. A test finding no marker **does not prove the entire pipeline can never leak**, but it prevents regressions on tested paths.

### Limitations of Redaction Tests

A string encoded in base64 or serialized as bytes may not match the plaintext marker. Therefore, you must inspect data flows, capture settings, and what each sink actually stores—not rely on a single grep check.

## 23. Python Unit Test for the Event Emitter

The example below references **`emit_auth_event`** and **`new_request_id`** from Section 8:

~~~python
import io
import logging

capture = io.StringIO()
handler = logging.StreamHandler(capture)
logger = logging.getLogger("auth.security")
old_level = logger.level
old_propagate = logger.propagate

logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False

fixture_password = "TEST-ONLY-password-never-use"
fixture_hash = "$argon2id$v=19$m=65536,t=3,p=1$FAKE-SALT$FAKE-DIGEST"

try:
    emit_auth_event(
        event="AUTH_PASSWORD_VERIFY",
        outcome="mismatch",
        scheme="argon2id",
        error_code="PASSWORD_MISMATCH",
        request_id=new_request_id(),
    )
finally:
    logger.removeHandler(handler)
    logger.setLevel(old_level)
    logger.propagate = old_propagate

output = capture.getvalue()

assert fixture_password not in output
assert fixture_hash not in output
assert "password_hash" not in output
assert "PASSWORD_MISMATCH" in output
~~~

**Permitted conclusion:** the example emitter function does not log fixture secrets in this case.

**Disallowed conclusion:** "there are no passwords in any production logs." This unit test does not check middleware, SQL drivers, APMs, or dumps. Integration tests and security configurations for every sink are required.

## 24. Password-Hash Leak Prevention Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Argon2id signup success | No password, salt, or PHC string logged |
| Argon2id login mismatch | Mismatch enum logged; no candidate/hash printed |
| Legacy bcrypt login | No bcrypt string/prefix with digest logged |
| Legacy scrypt/PBKDF2 login | No derived key or salt logged |
| Malformed Argon2id encoded record | Fail closed, controlled error code |
| Excessive Argon2id memory cost | Rejected before KDF, no full record dump |
| Disallowed bcrypt cost/prefix | Internal error, no verifier logged |
| Invalid PBKDF2 PRF/iterations | Unvalidated metadata not logged in full |
| Rehash after successful login | Rehash audit event, no old/new hash |
| Rehash CAS conflict | Only `CAS_CONFLICT` and valid revision logged |
| Password change | No old/new password or verifier logged |
| Password reset | No reset token or new password logged |
| Single-use MFA recovery code | No recovery code or OTP logged |
| WebAuthn/MFA provider failure | No sensitive secret/assertion logged |
| Pepper key or KMS unavailable | No pepper/key logged; fail closed |
| Rate limiter rejection | Outcome throttled, no request body |
| MFA incomplete | No full session issued, no token logged |
| ORM dataclass repr | Encoded password hash not exposed |
| SQL UPDATE `password_verifier` | Bind values not logged |
| HTTP gateway logging | Auth request/response bodies not captured |
| APM locals capture | No password, verifier, or pepper |
| Distributed trace | No Authorization/Cookie/hash |
| Metrics labels | No password/hash/account PII |
| Transactional outbox | Payload contains no verifier or token |
| CI failure | Assertions do not print credential objects |
| Crash dump policy | Appropriate ACLs, retention, and access audit |
| Logger DEBUG temporarily enabled | Creates no password/hash copies |
| SDK/ORM/driver upgraded | Allowlist and redaction remain effective |
| Multi-region auth | All instances enforce the same policy |
| Composed/decomposed Unicode | No password text/bytes logged |
| Breached-password checking | Input password/verifier not logged to telemetry |
| Online guessing simulation | Useful counters, no secrets |
| Log export/archive | Access-controlled, retention-bounded, free of credential material |

### Questions When Reviewing Tests

- Did the tests cover **exception paths**, or only successful logins?
- Could a data model serialize additional fields after a version upgrade?
- Could SQL bind logging be enabled by a global debug flag?
- Are there admin or legacy endpoints that bypass standard logger configuration?
- Does the APM/collector capture data at the proxy before the app scrubs it?
- Can logs/traces be exported to vendors or support tickets?
- Is account-level auditing kept in security audits without putting account IDs in metric labels?
- Is there evidence that "request bodies are not collected," rather than just "sample logs show no passwords"?

## 25. When Password Hashes Are Discovered in Logs: Incident Response

Never just delete the logger statement in source code and consider the incident resolved. A log record may already have been shipped to multiple places, indexed, archived, or backed up.

### Recommended Steps

1. **Containment:** turn off new capture sources, restrict unnecessary log reads/exports, and avoid destroying evidence.
2. **Determine scope:** identify the timeframe, auth endpoints, tenants, services, regions, log sinks, exports, and vendors involved.
3. **Classify material:** plaintext passwords, encoded verifiers, salts, peppers, reset tokens, or session tokens? Was there combined exposure?
4. **Assess access exposure:** who had view rights, were there anomalous queries/exports, or was log storage publicly accessible?
5. **Preserve minimal evidence:** follow incident response, legal hold, and privacy rules; do not blindly wipe evidence needed for investigation.
6. **Mitigate harm:** if session/reset tokens leaked, revoke by type; if verifiers leaked, evaluate forced resets, MFA, and weak passwords based on the threat model.
7. **Handle exposed peppers:** rotate and migrate by scheme/version, keeping in mind peppers provide extra protection when only DB hashes leak.
8. **Clean up copies:** coordinate with log providers, collectors, backups/archives, retention schedules, and controlled deletion procedures.
9. **Continuous monitoring:** watch for credential stuffing, login anomalies, unexpected resets, and account takeovers.
10. **Root cause:** identify the capture source, schema, serializer/SDK/ORM config, and why tests missed it.
11. **Regression:** build sentinel tests across every sink and add review gates for auth telemetry.
12. **Notify per policy and applicable regulations:** do not declare obligations without verifying scope and requirements.

### Not All Hash Leaks Carry Equal Severity

An Argon2id verifier with an appropriate cost, a hard-to-guess password, and an uncompromised pepper carries different risk than a weak legacy hash or plaintext password. However, that difference affects only **impact assessment**, not the principle that "verifiers must not be logged."

### Do Not Copy Hashes into Tickets During Investigation

Use an incident ID, correlation ID, scheme/cost bucket, and a path to evidence in a restricted store. Never paste PHC strings into chat, email, or dashboard screenshots to prove a leak—doing so creates yet more copies.

## 26. Implementation Checklist

### In Code

- [ ] Never call loggers with passwords, `password_hash`, encoded verifiers, salts, peppers, or tokens.
- [ ] Auth events use allowlisted fields and enum values.
- [ ] Never pass full credential, account, or request objects to loggers.
- [ ] Never put raw `exception.message` into auth logs.
- [ ] Never log full KDF parameters or digests merely to track migration progress.
- [ ] Never use `SHA-256(password)` or `substring(hash)` as a fingerprint.
- [ ] Never store passwords or hashes in event, outbox, or notification payloads.

### In Infrastructure

- [ ] Proxies/gateways do not log bodies on auth routes.
- [ ] ORM/SQL drivers do not log bind values for credential fields.
- [ ] APM/tracing does not capture `Authorization`/`Cookie`/bodies/local secrets.
- [ ] Error reporting/stack traces enforce a sensitive-data policy.
- [ ] Log collectors/spools/caches are encrypted and access-restricted.
- [ ] Metrics do not use account IDs, emails, or hashes as labels.
- [ ] Auditing has appropriate purpose, retention, and permissions.
- [ ] Log exports, archives, and vendor access are controlled.
- [ ] Debug flags cannot override the never-log-secrets guarantee.

### In Testing and Operations

- [ ] Test with synthetic fixtures for signup, login, change, reset, rehash, and recovery.
- [ ] Verify exception paths and malformed verifier records.
- [ ] Inspect SQL binds, proxies, traces, APM, event queues, and CI output.
- [ ] Re-test after upgrading libraries, loggers, ORMs, or runtimes.
- [ ] Maintain a runbook for password verifier leakage.
- [ ] Maintain KDF cost bounds, rate limits, MFA, and session revocation.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Hashes are one-way so they can be public" | Enables offline guessing | Never log verifiers |
| Printing the PHC string on verify failure | Salt/cost/digest easily pulled from SIEM | Log outcome and `error_code` |
| Printing the salt alongside the verifier | Completes material for guessing passwords | Store only in the credential store |
| Logging pepper/key on KMS failure | Loses the extra defense layer | Fail closed, log KMS status |
| Logging raw request bodies for debugging | Exposes passwords, OTPs, and tokens | Disable capture on auth paths |
| Dumping ORM account objects | Encoded verifier leaks via `repr`/JSON | Explicit safe projection |
| Relying on regex masking `argon2id` | Misses bcrypt/scrypt/PBKDF2 and aliases | Allowlist, keep scrubbing as backup |
| Scrubbing only at the log collector | Data may already have been captured upstream | Block at the source |
| Sampling APM at 1% while capturing secrets | A single trace still exposes hashes | Disable sensitive attributes |
| Logging `SHA-256(password)` | Rapidly guessable offline | Random correlation ID |
| Putting hashes/account IDs in metric labels | Data leakage, high cardinality | Finite labels |
| Using prepared statements while printing SQL binds | Exposes `new_hash` on `UPDATE` | Disable sensitive bind logging |
| Pushing hashes into `PASSWORD_CHANGED` outbox | Queues/DLQs retain credentials | Metadata-only events |
| Conflating rehash and password-change audits | Incorrect notifications and forensics | Distinguish event semantics |
| Testing only the emitter in unit tests | APM/ORM/gateway remain untested | End-to-end sentinel checks |
| Letting support view full auth logs | Expands credential exposure surface | Role-based access and retention |
| Deleting all logs upon detecting a leak | Destroys forensic evidence | Controlled containment |
| Assuming log encryption permits logging hashes | Authorized readers can still read them | Data minimization |
| Ignoring leaked hashes because Argon2id is strong | Weak or reused passwords may still exist | Incident risk assessment |
| Dropping the pepper for login when KMS fails | Authentication downgrade | Fail closed |

## 28. Scenario Exercises

An application uses Argon2id for new accounts and bcrypt/PBKDF2 for legacy ones. The system includes an ORM, API gateway, APM, SIEM, and security audit. After `DEBUG` was turned on once, operations discovered encoded password verifiers in several logs.

Proposals raised:

- **A:** Leave it as-is since verifiers are not plaintext.
- **B:** Remove the verifier field at the log source, keeping only outcome, scheme, policy, `error_code`, and `request_id`.
- **C:** Disable sensitive SQL bind logging and API gateway body capture for auth routes.
- **D:** Use a regex to strip strings starting with `argon2id` without changing the logger.
- **E:** Log `SHA-256(password)` to spot users re-entering the same password.
- **F:** Audit APM, error reports, and exports, and run incident response for existing copies.
- **G:** Emit an audit event with a restricted account ID, event type, and credential version—no hash.

### Question 1. Which proposals are soundest?

**Hint:** B, C, F, and G. They stop new capture, retain needed metadata, manage the incident, and audit appropriately for the purpose.

### Question 2. Why is A wrong?

**Hint:** A verifier with salt/parameters allows offline guessing, even without direct decryption.

### Question 3. Why is D usable as a secondary layer, yet insufficient?

**Hint:** It misses other formats, serialized values, SQL binds, and APM capture prior to filtering; blocking at the source and allowlisting are required.

### Question 4. How would E make the situation worse?

**Hint:** `SHA-256(password)` is very fast to dictionary-attack; it also tracks secret reuse across events.

### Question 5. If only 1% of traces are sampled, do we still need to fix APM?

**Hint:** Yes. Every captured trace containing a secret is still a leak; sampling is not data protection.

### Question 6. Why do prepared statements not solve ORM logging of encoded hashes?

**Hint:** Parameterization prevents SQL injection; it does not automatically disable logging of bind values.

### Question 7. If logs also contained the real pepper, what should the security team focus on?

**Hint:** A pepper is a secret providing extra defense when DB hashes leak. When a pepper leaks, key rotation, migration, and account impact must be assessed.

### Question 8. Why does the `PASSWORD_VERIFIER_REHASHED` audit not contain old/new hashes?

**Hint:** The audit only needs to know that scheme/policy/revision was upgraded and committed—not replicate credential material into another system.

### Question 9. Can we simply grep application logs for hashes with regex and declare no leak?

**Hint:** No. You must inspect gateways, ORMs, traces, error reports, queues, CI, exports, and formats that do not match the regex.

### Question 10. If a user has a strong password, can we allow logging that specific user's verifier?

**Hint:** No. You cannot guarantee the entropy of every password; data minimization and telemetry policies must apply uniformly, not depend on guessing strength.

## 29. Self-Check Questions

**1. Why does an encoded Argon2id hash still need protection?**  
Because anyone with the hash, salt, and parameters can test password candidates offline.

**2. Does online rate limiting stop offline cracking from a log dump?**  
No. Attackers test on their own machines; sufficiently costly KDFs and hard-to-guess passwords are required.

**3. Is a salt a secret like a pepper?**  
No. Salts are generally public, whereas peppers are secrets. Still, there is no need to replicate salts or verifiers into logs.

**4. Should verifiers be logged during KDF errors to help debugging?**  
No. Use error codes, scheme, policy/version, and restricted-access investigation.

**5. Why is allowlist logging better than dumping an object and redacting it?**  
Because disallowed fields are never present in the object from the start, reducing risk across field and serializer variations.

**6. Does using prepared SQL stop an ORM from logging `password_hash`?**  
No. The ORM can still print bind values and must be configured separately.

**7. Does trace sampling replace redaction?**  
No. Even a single trace containing a secret is still a leak.

**8. Should we log a fast hash of the password to detect repeated attempts?**  
No. It creates an easily guessable value and correlates secrets.

**9. Should metrics attach password hashes or `account_id` as labels?**  
No. Use finite enums/labels and a separate permissioned audit store.

**10. Is a rehash the same as `password_changed`?**  
No. A rehash updates the verifier for the same verified password and needs distinct event semantics.

**11. When does a test finding no marker in logs prove the whole system is safe?**  
No single test provides absolute proof; every sink must be tested and data flows controlled.

**12. If hashes leaked into SIEM, is fixing the code enough?**  
No. You must contain, handle stored copies, assess the incident, and prevent recurrence.

**13. If the pepper/KMS is unavailable, may we verify without the pepper?**  
No. Fail closed.

**14. Can we log the scheme and cost bucket?**  
Yes if needed, using bounded values without verifiers or unnecessary PII.

**15. Why must exception reporters be audited?**  
They can automatically capture `error.message`, request bodies, local variables, or sensitive context.

**16. Do logging policies replace Argon2id, salts, and work factors?**  
No. Log minimization reduces sensitive copies; the KDF makes offline guessing expensive if verifiers are still exposed.

## Key Takeaways

**Password hashes are sensitive data even though password KDFs are one-way.** An encoded Argon2id, bcrypt, scrypt, or PBKDF2 verifier together with salt and parameters enables an attacker to guess passwords offline. Therefore, **never log passwords, verifiers, salts, peppers, OTPs, recovery/reset tokens, or session tokens**. Maintain observability with **allowlist-based structured events**: outcome, `error_code`, scheme, policy version, duration bucket, `request_id`, and permissioned audit revisions. Stop capture at the source across **application loggers, SQL/ORM binds, proxies, APM/traces, exception reports, queues, and CI**; redaction is only a backup layer. Test with synthetic fixtures across every sink, restrict read/retention permissions, and maintain an incident runbook for exposed logs. Continue enforcing **strong KDFs, unique salts, proper work factors, MFA, rate limiting, and session management**: log protection and password-verifier protection are complementary layers, not substitutes for one another.

## References

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — sensitive data not to log, protecting log storage, and security events.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper, and cost.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — rate limiting, MFA, anti-enumeration, and authentication flows.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret management, permissions, and rotation.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — error handling and avoiding data exposure.
- [MITRE CWE-532 — Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — risk of secrets in logs.
- [MITRE CWE-209 — Generation of Error Message Containing Sensitive Information](https://cwe.mitre.org/data/definitions/209.html) — disclosure via error messages.
- [Python logging documentation](https://docs.python.org/3/library/logging.html) — loggers, handlers, and formatters.
- [Python Logging Cookbook](https://docs.python.org/3/howto/logging-cookbook.html) — context, structured logs, and patterns.
- [OpenTelemetry — Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/) — protecting sensitive data in telemetry pipelines.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — metadata and attributes in traces.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id design and parameters.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets and protecting authenticators.
