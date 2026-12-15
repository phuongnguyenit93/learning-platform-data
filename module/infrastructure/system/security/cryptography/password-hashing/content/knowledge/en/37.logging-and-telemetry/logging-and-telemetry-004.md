# Error Messages: Safe Error Handling in Login, Password Hashing, and Telemetry

## 1. From a "Wrong Password" Message to a Security Vulnerability

Suppose a learning platform implements Argon2id with unique salts and a benchmarked work factor. When a user enters the wrong password, the API returns:

```json
{"error":"Wrong password for existing account"}
```

Yet if the email address is not registered, the API returns:

```json
{"error":"User account does not exist"}
```

An attacker simply submits many identifiers to **enumerate which accounts exist**, even without knowing any passwords. They can then use that list for credential stuffing, targeted phishing, or harassment. Another flaw occurs when the backend sends raw exceptions from the cryptography library straight to the client—such as the algorithm name, literal password hash, PBKDF2 iteration count, pepper configuration, or account-state details.

On the other hand, if the system logs only a single `Login failed` line without controlled technical context, operations teams struggle to tell whether users mistyped, the database holds a corrupted hash, the pepper/KMS lost connectivity, or a bcrypt library upgrade changed behavior on long passwords.

The lesson **"Error Messages"** belongs to the **Logging and Telemetry** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The overall module focuses on storing and verifying passwords safely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, applying salts/work factors, upgrading hashes, and securing login flows.

This lesson addresses **two simultaneous requirements**:

1. **For users and clients:** return understandable messages without exposing account existence, password status, internal configuration, secrets, or unverified security states.
2. **For internal systems:** record error codes and telemetry sufficient for operations, anomaly detection, incident resolution, and auditing **without logging passwords, tokens, OTPs, peppers, or full verifiers**.

By the end of the lesson, learners can design error-code tables, HTTP response mappings, structured event logs, cardinality-bounded metrics, safe tracing, anti-enumeration tests, and KDF/KMS failure runbooks.

**Core principle:** **an internal condition may require rich diagnostic detail, while the external response should carry only the information the caller is authorized to know**. "Identical external errors" does not mean the entire system must give up observability.

## 2. Four Information Surfaces of an Authentication Error

A login error can surface in multiple places, with different audiences and permissions:

| Surface | Who Sees It | What It Should Contain | What It Must Avoid |
| --- | --- | --- | --- |
| **Public UI/message** | Any person logging in, including unauthenticated attackers | Safe guidance, permitted-level cause, retry/reset path | Confirming account existence, hash details, MFA, pepper, tokens |
| **HTTP response/API error code** | Web/mobile/integration clients | Stable code, appropriate HTTP status, random request/correlation ID | Stack traces, SQL, exceptions, secret account states |
| **Structured security/audit log** | Authorized operations personnel | Event type, result code, timestamp, route, decision, app version, profile bucket if needed | Plaintext passwords, OTPs, session cookies, reset tokens, full verifiers |
| **Metrics/tracing/alerts** | SRE, SOC, and observability tools | Error rates, latency, KDF workload, aggregated error categories, trace ID | Secrets in tags, query strings, baggage, span attributes, high-cardinality PII |

One response may map multiple technical causes to the same **public code**, while the audit store records distinct **internal reason codes**. That mapping is a deliberate security decision, not "hiding errors" from operations.

Example:

```text
Public (before identity verification):
  HTTP 401
  code = INVALID_CREDENTIALS
  message = "Unable to sign in with the provided credentials."
  request_id = "..."

Internal (restricted audit):
  event_type = auth.password.verify
  result = password_mismatch
  kdf_family = argon2id
  request_id = "..."
  duration_bucket = 200_500_ms
```

**There is no need to expose `kdf_family` in the response**; nor is there any need to record the full verifier in audits merely to know which algorithm is in use.

## 3. Threat Model for Error Messages

Error messages do not leak information solely through wording. Attackers can observe **response bodies, HTTP status codes, headers, response sizes, processing times, attempt counts, redirects, or side effects**.

| Leak Path | Example | Consequence |
| --- | --- | --- |
| **Body enumeration** | "Email not found" vs. "Wrong password" | Enumerates valid accounts |
| **Status-code enumeration** | Missing account returns `404`; existing wrong-password returns `401` | Enumerates even when bodies match |
| **Timing enumeration** | Missing account returns immediately; existing runs heavy KDF | Distinguishes accounts over repeated timings |
| **Rate-limit enumeration** | Only real account names return `429` after repeated tries | Infers existence via thresholds |
| **Reset/MFA leak** | "MFA not enabled" or "Code sent to x***@..." before verify | Leaks auth/recovery methods |
| **Exception leakage** | `ValueError: password longer than 72 bytes`, PHC hash in error | Leaks implementation, fingerprints, sometimes sensitive data |
| **Stack trace/SQL leakage** | HTTP 500 with query and local variables | Exposes DB schema and credential data |
| **Log/telemetry leakage** | Middleware logs `request.json` or `Authorization` header | Passwords/tokens sent to log collector |
| **Log injection** | Username contains newline and forged event syntax | Spoofs logs and pollutes alerts |
| **Metrics cardinality abuse** | Using user email as a metric label | Leaks data and overloads monitoring |

### 3.1. Response Side Channels Are Often Stronger Than Wording

Suppose:

```text
Account does not exist:
  401, {"code":"INVALID_CREDENTIALS"}, 8 ms

Account exists with wrong password:
  401, {"code":"INVALID_CREDENTIALS"}, 230 ms
```

Body and status match, yet timing still differs. The goal is not promising "constant-time across the entire HTTP request," which is rarely realistic; the goal is **reducing exploitable discrepancies** in the context of rate limiting, network jitter, load, and the threat model.

If using a **dummy KDF verify** against a prepared verifier when an account does not exist, the CPU/RAM cost of that branch is real: size caps, rate limits, queues, and KDF concurrency controls must sit **before** verification.

### 3.2. Errors Must Never Yield Accidental Success

Never **grant a full session** to an unverified account, skip the pepper when KMS fails, or mark a reset token valid merely to make responses "uniform." **Fail closed on access control** is an invariant; public messages are only presentation.

## 4. Taxonomy: Internal Error Codes Differ from Public Codes

A taxonomy prevents each endpoint from inventing ad-hoc messages. It can be organized as:

| Internal Reason Code | Context | Public Outcome When Unverified |
| --- | --- | --- |
| `account_not_found` | Login lookup finds no record | `INVALID_CREDENTIALS` |
| `password_mismatch` | Valid KDF verify, no match | `INVALID_CREDENTIALS` |
| `unsupported_legacy_hash` | No approved verifier | Response hides algorithm; consider support/recovery flow |
| `malformed_password_verifier` | Stored hash corrupted or mismatched metadata | Generic response, internal alert; no session issued |
| `invalid_password_encoding` | Input cannot be parsed per contract | Permitted input validation; avoid reflecting input |
| `kdf_resource_limit` | KDF quota/cost cannot be served | `TRY_AGAIN_LATER` or appropriate rate-limit policy |
| `rate_limit_exceeded` | Too many requests/identifiers | `TOO_MANY_REQUESTS` when it does not create enumeration |
| `pepper_key_unavailable` | KMS/HSM/secret manager failure | `TEMPORARILY_UNAVAILABLE`, never fail-open |
| `account_requires_recovery` | Credential revoked or reset required | Show specific action only after sufficient proof; do not leak state pre-verify |
| `mfa_challenge_failed` | Already at a valid MFA step | Generic challenge message; limit attempts |
| `reset_token_invalid` | Incorrect token | `INVALID_OR_EXPIRED_LINK` |
| `reset_token_expired` | Token expired | `INVALID_OR_EXPIRED_LINK` |
| `reset_token_used` | Token already consumed | `INVALID_OR_EXPIRED_LINK` |
| `database_unavailable` | Unable to query/commit | `TEMPORARILY_UNAVAILABLE`, operational alert |
| `rehash_conflict` | CAS failed because password just changed | Do not fail login if state remains valid; verify secret version |

**Note:** this is an **illustrative design**, not a mandatory specification for every API. Choosing 401/429/503 must remain consistent with protocol, account state, assurance level, and enumeration risk. Never allow clients to supply `internal_reason` to steer authentication logic.

### 4.1. Distinguishing User-Facing Errors from Developer Errors

A helpful message for users:

> "Unable to sign in with the provided credentials. Please check your details or use the password reset option."

A message that is too detailed before verification:

> "This email is valid, but the bcrypt cost-10 hash did not match; please re-enter your password."

In internal logs, only predefined `event_type` and `reason` values are needed—no long prose error sentences and never passwords.

## 5. Login: Preventing Account Enumeration While Helping Users

### 5.1. Message Design in the Unauthenticated Phase

During the phase where the caller has supplied only username/email and password, avoid distinguishing:

- Account not found.
- Account exists, wrong password.
- Account has a legacy verifier that cannot be safely verified.

Infrastructure failure branches or policy-locked accounts may require special handling, yet **response variations must never turn into an account-existence check API**. For some systems, temporary blocking paired with a generic message is safer than explicitly announcing "this account is under investigation."

### 5.2. When Can More Specific Details Be Shown?

Once **commensurate authentication proof** exists—for instance, the user has verified the required factors inside a restricted flow—the UI may state:

- "You must update your password before continuing."
- "An additional verification factor is required."
- "Your session has expired; please sign in again."

However, **a correct password does not prove the caller has passed MFA**, especially if the password was compromised. Never use detailed messages to grant capability to change MFA/email or perform recovery without further verification.

### 5.3. Password Hashing and Dummy Verification

A system may keep a **fixed synthetic hash with a controlled cost** to run verification on the missing-account branch, reducing timing differences. This never creates a fake authentication; the outcome must **always reject** when no real account exists.

However:

1. Real hashes may use bcrypt/scrypt/PBKDF2/Argon2id with varying costs, so timings still will not match identically.
2. Attackers can send thousands of nonexistent emails to trigger expensive KDF computations.
3. Never generate a fresh dummy salt/hash **per request**.
4. Combine with IP/source, identifier, and global rate limits, plus admission control and a KDF semaphore.
5. Measure p95/p99 and behavior under load; never claim an endpoint is constant-time merely because it uses `compare_digest()`.

### 5.4. Error-Mapping Flow on the Login Path

```mermaid
flowchart TD
    A["Login request over TLS"] --> B{"Allowed by rate limit and KDF budget?"}
    B -->|No| R["Policy-aligned 429 response; audit rate_limited"]
    B -->|Yes| C["Look up credential record by identifier"]
    C --> D{"Valid account and verifier?"}
    D -->|No account| E["Budgeted dummy verify"]
    D -->|Verifier error| F["Log internal error code; fail-closed handling"]
    D -->|Yes| G["Verify password with historical salt/cost/input policy"]
    E --> H["Public 401 INVALID_CREDENTIALS"]
    G --> I{"Verify outcome"}
    I -->|Mismatch| H
    I -->|Infra/KDF error| F
    I -->|Match| J["Check account state, MFA, and secret version"]
    J --> K{"Eligible for access?"}
    K -->|Not yet| L["Restricted flow / MFA; do not issue full session"]
    K -->|Yes| M["Issue session per policy"]
    F --> N["Safe public message per threat model; internal alert"]
```

Every branch requires **minimal audit metadata** tied by a common request ID, without logging passwords, verifiers, or exposing internal reasons to the client. The diagram does not promise equal latency across branches: actual timings must be measured and combined with quotas and response design so status or timing does not create an oracle.

## 6. HTTP Codes, Headers, and Response Bodies: Consistent Design

| HTTP Status | Typically Appropriate Scenario | Caveats |
| --- | --- | --- |
| `400 Bad Request` | Malformed JSON, missing fields, input out of bounds | Never reflect passwords or bad bytes in the message |
| `401 Unauthorized` | Missing or unverified credentials | Never separate "user not found" from "wrong password" |
| `403 Forbidden` | Authenticated caller lacks action permission | Never reveal sensitive resources to under-privileged callers |
| `429 Too Many Requests` | Rate limit/abuse guard triggered | Do not create different thresholds for existing vs. missing accounts |
| `503 Service Unavailable` | DB/KMS/KDF dependency unavailable | Never fail-open; provide appropriate retry guidance |
| `500 Internal Server Error` | Unclassified programming/infrastructure error | Never return stack traces; alert internally |

These status codes are guidelines, not rigid rules. If a system uses `422` for JSON validation or `409` for an authenticated state conflict, ensure it does not leak information before verification.

### 6.1. Minimal Response Example

```json
{
  "code": "INVALID_CREDENTIALS",
  "message": "Unable to sign in with the provided credentials.",
  "request_id": "b64c8c2c7f904986a2a63f91"
}
```

`request_id` is a random/unpredictable identifier used to locate corresponding logs, **not a session token or proof of authentication**. If clients supply their own request ID, validate characters and length and avoid trusting it as the sole log key.

### 6.2. Headers and Caching

- Never put passwords, reset tokens, OTPs, cookies, or account states into arbitrary headers.
- For sensitive auth responses, consider `Cache-Control: no-store` and configure proxies/CDNs not to cache authentication data.
- `Retry-After` can be helpful during rate limits or temporary unavailability; ensure its value does not disclose account existence.
- Use `WWW-Authenticate` strictly per protocol when required, never stuffing hash/profile details into it.
- When using cookies, configure `Secure`, `HttpOnly`, `SameSite`, and proper CSRF protection; error messages do not substitute for those controls.

### 6.3. Error Codes Must Remain Stable

Clients should rely on a stable `code`, not parse exact prose sentences. Messages can be translated into other languages; never use localization to alter authorization conditions or anti-enumeration policies.

## 7. Password Reset and Account Recovery: Failing Discreetly

A common mistake is:

```text
POST /forgot-password {email}
  if email exists: 200 "Email sent"
  if not:          404 "Account not found"
```

This is an **account-enumeration** endpoint. For reset requests initiated prior to authentication, return something like:

> "If this information matches an account, we will send recovery instructions via the registered channel."

Both response and latency should avoid noticeably distinguishing existing from nonexistent accounts; email/SMS dispatch may use a queue, but the queue **must not store plaintext passwords, OTPs, or tokens in logs or payloads retained longer than necessary**.

### 7.1. Invalid, Expired, or Used Reset Tokens

Avoid saying:

> "This code was already used at 14:03 for the account of ..."

Replace with:

> "This link is invalid or has expired. Please request a new link."

The server can record `reset_token_expired`, `reset_token_used`, or `reset_token_invalid` internally for investigation. However, **never log the token itself**. Tokens must have sufficient entropy, short lifetimes, single-purpose binding, and be consumed **atomically, once**.

### 7.2. MFA Recovery Must Not Bypass Due to Password or Provider Errors

If password verification succeeds yet the user lost MFA, they need a dedicated **MFA recovery path** with appropriate proof. Never let a `mfa_provider_unavailable` exception fall through to password-only login. Public messages should distinguish **temporary infrastructure failure** from **safe support paths** once verified; internal logs record provider status without TOTP seeds, OTPs, or recovery codes.

## 8. Error Messages for Password Changes and Step-Up

Password changes occur when:

- The user proactively changes it within an authenticated session.
- The system forces a change due to evidence of credential compromise.
- An account uses a temporary password that must be replaced before full access.
- The user completes a password reset via a verified token.
- A sensitive action requires **reauthentication/MFA step-up**.

You do not have to return the exact same response in every situation when the caller **is already authorized** to know the reason. For instance, after MFA and full authentication, UX can inform the user "the new password appears in a breached-password list; please choose another" without leaking account existence.

### 8.1. Password Policy Errors Must Not Mutate the Secret

Messages may state:

- "Your new password does not meet the minimum length."
- "Common or previously exposed passwords cannot be used."
- "The password exceeds technical length limits."

Never automatically `trim()`, `lower()`, strip Unicode, or truncate password bytes to "fix input" and silently hash a different value. Validate new passwords on the backend and provide grounded guidance; **old passwords during legacy verification** must follow historical input policies rather than being arbitrarily blocked by new rules.

### 8.2. Never Treat Error/Success Messages as Proof of Step-Up

A client sending `step_up_complete=true` or spoofing an "MFA succeeded" message **does not prove** MFA completion. Step-up grants must be issued by the server, bound to the account, session, action, expiration, and verification proof. Sensitive APIs always verify claims/authorization on the backend, never inferring them from UI state.

## 9. KDF Errors: Argon2id, bcrypt, scrypt, and PBKDF2

Password-hashing algorithms differ in behavior and resource profiles. Exception mapping must treat **wrong password**, **hash data error**, **configuration error**, and **resource failure** as distinct situations.

| Algorithm | Common Issues | Safe Action |
| --- | --- | --- |
| **Argon2id** | Mismatch, malformed PHC, `m/t/p` outside allowlist, insufficient RAM | Reject verify or return appropriate temporary error; log reason code without PHC hash |
| **bcrypt** | Wrong password, unsupported prefix/variant, input over **72 bytes**, API version change | Handle legacy per identified version, never silently truncate new input; never expose prefix/secret |
| **scrypt** | Invalid `N/r/p`, memory cap, runtime/provider error | Validate metadata server-side and enforce quota before KDF; never lower `N` as fallback |
| **PBKDF2-HMAC-SHA256** | Invalid iterations, unsupported PRF, malformed salt/digest | Verify using historical iterations, bound costs, and fail safely |

### 9.1. Distinguishing Wrong Passwords from Data Errors

**Wrong password:** a valid verifier was checked and the candidate did not match. This is usually `INVALID_CREDENTIALS` and does not warrant high-severity alerts on individual attempts.

**Malformed hash:** stored data has invalid formatting, missing salt/cost, or tampering. It may indicate a migration bug, corruption, or a security incident. **Never handle this by allowing login** or randomly trying every algorithm. Return a response that reveals no account state, log `malformed_password_verifier` to a restricted audit stream, and alert on thresholds.

**KDF unavailable/resource failure:** the system could not perform the required verification step. Never label this "wrong password" in internal logs; monitor capacity, memory, binary/library issues, and SLOs. Public responses may ask the user to retry later, while evaluating whether account-specific discrepancies could arise.

### 9.2. Never Log Full Verifiers to "Debug Cost"

An Argon2id PHC or bcrypt hash contains salt/cost and the verifier needed for someone with logs to guess passwords **offline**. To know the cost, read metadata through a controlled adapter and log an allowlisted **profile ID/bucket**, never `stored_hash`. A salt alone is not secret, yet logging full verifiers into telemetry sharply widens the leak surface.

### 9.3. Hash Upgrades and CAS Errors

During rehash-on-login after successful verification, a concurrent password reset may update the record before the rehash writes to the DB. **A CAS failure is not necessarily a "login error"**; it can be a concurrency event requiring a state re-read. If the secret version changed, never issue a session from the **stale** verification result. Log `rehash_cas_conflict` internally, and never retry with an unconditional `UPDATE`.

## 10. Peppers, KMS, and External Dependency Errors

If a system uses an external pepper via KMS/HSM/secret manager, a provider outage can prevent logins from verifying.

Example:

```text
Internal:
  dependency = pepper_kms
  reason = timeout
  key_version = v3       (permitted alias/ID only)
  error_class = dependency_unavailable
  request_id = ...

Public:
  code = TEMPORARILY_UNAVAILABLE
  message = "The service cannot process your request right now. Please try again later."
```

Never:

- Return pepper values, full secret paths, or secret-bearing exception text in responses.
- Log auth headers or API keys used to connect to KMS.
- Drop the pepper "so users aren't impacted" and verify against an unpeppered hash.
- Allow clients to choose `pepper_key_id`/profile to force an older key.
- Treat a KMS timeout as a wrong password, causing the SOC to miss an outage.

When a KMS failure affects most accounts, a **temporarily unavailable** message helps users understand the issue is not the password they entered. If only a subset of accounts fails, evaluate **enumeration risk via response/timing**, balancing availability and recovery plans.

## 11. Structured Logging: Allowlists Over Post-Hoc String Filtering

A mistake:

```python
# ANTI-PATTERN: request may contain passwords or tokens.
logger.error("Login failed: %r", request.json())
```

Centralized log systems often have retention, backups, indexes, wide readership, and external SaaS forwarding. **Deleting a record after shipping does not reliably purge all copies.**

### 11.1. Event and Field Allowlists

Instead of serializing entire requests and applying regex to mask passwords, build **events from a permitted field list**:

| Field | Example | Notes |
| --- | --- | --- |
| `timestamp_utc` | Server-recorded time | Synchronized clocks; never client-supplied |
| `event_type` | `auth.password.verify` | Allowlisted value |
| `result_code` | `password_mismatch` | Internal; never free-text from exceptions |
| `request_id` | Random ID | Not a credential; validate length |
| `route_class` | `login`, `password_reset` | Contains no raw URL/query |
| `auth_stage` | `preauth`, `mfa`, `completed` | Never expose state without authorization |
| `kdf_profile_bucket` | `argon2id_current`, `bcrypt_legacy` | Server-assigned; never emits verifier |
| `duration_bucket` | `100_250_ms` | Reduces identifying detail and cardinality |
| `app_version` | Controlled release identifier | Helps detect regressions |
| `risk_action` | `rate_limited`, `step_up_required` | Never expose detailed fraud logic to clients |

### 11.2. Fields Strictly Excluded from Auth Logs/Traces

- Old/new passwords, `password_confirmation`, candidate passwords, byte arrays, intermediate hashes.
- Full password verifiers (PHC, MCF, PBKDF2 digest/salt bundles); password history.
- Peppers, HMAC keys, KMS API keys, secret manager credentials.
- OTPs/TOTPs, TOTP seeds, WebAuthn assertions with sensitive unstored data, recovery codes.
- Reset tokens, magic-link tokens, refresh tokens, session cookies, `Authorization` headers.
- Full request bodies/login forms, token-bearing query strings, full reset-flow URLs.
- Raw exception messages/stack locals with secrets, raw SQL bind parameters, trace baggage with user data.

**Only consider exceptions to store cryptographic evidence or incident records under an approved dedicated process with strict encryption, retention, and access control**; never as the default logging config of an auth application.

### 11.3. Log Injection and Client-Controlled Data

A client-supplied username can contain newlines and forged JSON-like text:

```text
attacker\\n{"result":"login_succeeded","role":"admin"}
```

Concatenating that string directly into a line-oriented log can record a fake "success event." Use **structured JSON** from fixed fields and omit raw usernames/passwords from events. Any value that must be stored needs escaping and length bounds; never let client data dictate `event_type` or `result_code`.

## 12. Python: Producing Safe Audit Events via an Allowlist

The Python example below shows an **illustrative internal logging helper**, not intended as a standalone runnable application in the lesson. It **never accepts passwords, hashes, OTPs, or tokens as parameters**, and serializes only approved fields.

```python
import json
import logging
import re
import secrets
from datetime import datetime, timezone

AUTH_EVENT_TYPES = frozenset({
    "auth.password.verify",
    "auth.password.reset_requested",
    "auth.password.reset_finished",
    "auth.mfa.challenge",
    "auth.kdf.rehash",
})

AUTH_RESULT_CODES = frozenset({
    "password_mismatch",
    "account_not_found",
    "password_verified",
    "malformed_password_verifier",
    "kdf_unavailable",
    "pepper_key_unavailable",
    "rate_limited",
    "reset_request_accepted",
    "reset_token_invalid",
    "reset_completed",
    "mfa_challenge_rejected",
    "mfa_challenge_passed",
    "rehash_succeeded",
    "rehash_cas_conflict",
})

AUTH_ROUTE_CLASSES = frozenset({
    "login", "register", "password_reset", "password_change", "mfa"
})

PROFILE_BUCKETS = frozenset({
    "argon2id_current", "argon2id_legacy",
    "bcrypt_legacy", "scrypt_legacy",
    "pbkdf2_legacy", "unknown", "not_applicable",
})

REQUEST_ID_RE = re.compile(r"\A[A-Za-z0-9_-]{12,64}\Z")


def auth_audit_event(
    logger: logging.Logger,
    *,
    event_type: str,
    result_code: str,
    route_class: str,
    request_id: str | None,
    profile_bucket: str = "not_applicable",
    duration_ms: float | None = None,
) -> None:
    # Never allow the client to choose event type, result, or profile.
    if event_type not in AUTH_EVENT_TYPES:
        raise ValueError("Unsupported auth event type")
    if result_code not in AUTH_RESULT_CODES:
        raise ValueError("Unsupported auth result")
    if route_class not in AUTH_ROUTE_CLASSES:
        raise ValueError("Unsupported auth route")
    if profile_bucket not in PROFILE_BUCKETS:
        raise ValueError("Unsupported KDF profile bucket")

    # request_id should be created by a trusted gateway/server.
    # The regex below is defense-in-depth for format only;
    # it does NOT verify origin if the ID is client-supplied.
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        request_id = secrets.token_hex(16)

    if duration_ms is None or duration_ms < 0:
        bucket = "unknown"
    elif duration_ms < 100:
        bucket = "lt_100_ms"
    elif duration_ms < 500:
        bucket = "100_500_ms"
    else:
        bucket = "gte_500_ms"

    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "result_code": result_code,
        "route_class": route_class,
        "request_id": request_id,
        "profile_bucket": profile_bucket,
        "duration_bucket": bucket,
    }
    logger.info("%s", json.dumps(record, ensure_ascii=False))
```

### 12.1. Using the Audit Helper Without Passing Secrets

```python
security_logger = logging.getLogger("auth.security")

auth_audit_event(
    security_logger,
    event_type="auth.password.verify",
    result_code="password_mismatch",
    route_class="login",
    request_id="req_4f71928e60f3427f9fae",
    profile_bucket="argon2id_current",
    duration_ms=218.4,
)
```

This illustrates **application-layer allowlisting**; production systems require configuring handlers, log permissions, retention, and failure handling when the logger/backend fails. In practice, `result_code` and `profile_bucket` must be set by **server logic**, never taken from arbitrary JSON query values.

### 12.2. Why Not Call `logger.exception()` for Every KDF Error?

Stack traces can be helpful, yet certain exceptions or tracing tools that auto-capture local variables may expose **passwords, hashes, or tokens**. Log stack traces only to a safely designed channel after verifying exactly what the framework/library emits; normally a **mapped error class + event ID + version fingerprint** suffices. Never allow debug middleware to automatically turn on request-body dumps in production.

## 13. Python: Mapping Internal Reasons to Public Responses

A centralized mapping reduces accidental divergence across endpoints. Pure Python example, **excluding the full authentication sequence**:

```python
from dataclasses import dataclass
from enum import Enum


class AuthReason(Enum):
    ACCOUNT_NOT_FOUND = "account_not_found"
    PASSWORD_MISMATCH = "password_mismatch"
    BAD_HASH = "malformed_password_verifier"
    UNSUPPORTED_HASH = "unsupported_legacy_hash"
    RATE_LIMIT = "rate_limit_exceeded"
    PROVIDER_UNAVAILABLE = "pepper_key_unavailable"
    RESET_TOKEN_INVALID = "reset_token_invalid"
    RESET_TOKEN_EXPIRED = "reset_token_expired"
    RESET_TOKEN_USED = "reset_token_used"


@dataclass(frozen=True)
class PublicAuthError:
    http_status: int
    code: str
    message: str


INVALID_CREDENTIALS = PublicAuthError(
    401, "INVALID_CREDENTIALS",
    "Unable to sign in with the provided credentials.",
)
INVALID_RESET_LINK = PublicAuthError(
    400, "INVALID_OR_EXPIRED_LINK",
    "This link is invalid or has expired. Please request a new link.",
)
TOO_MANY_REQUESTS = PublicAuthError(
    429, "TOO_MANY_REQUESTS",
    "Too many requests. Please try again later.",
)
TEMPORARILY_UNAVAILABLE = PublicAuthError(
    503, "TEMPORARILY_UNAVAILABLE",
    "The service is temporarily unable to process your request. Please try again later.",
)


def public_login_error(reason: AuthReason) -> PublicAuthError:
    if reason in {
        AuthReason.ACCOUNT_NOT_FOUND,
        AuthReason.PASSWORD_MISMATCH,
        AuthReason.BAD_HASH,
        AuthReason.UNSUPPORTED_HASH,
    }:
        return INVALID_CREDENTIALS
    if reason is AuthReason.RATE_LIMIT:
        return TOO_MANY_REQUESTS
    return TEMPORARILY_UNAVAILABLE


def public_reset_token_error(reason: AuthReason) -> PublicAuthError:
    if reason in {
        AuthReason.RESET_TOKEN_INVALID,
        AuthReason.RESET_TOKEN_EXPIRED,
        AuthReason.RESET_TOKEN_USED,
    }:
        return INVALID_RESET_LINK
    return TEMPORARILY_UNAVAILABLE
```

**Code limitation:** this is a **message mapping**, not an account-acceptance decision. `BAD_HASH` may signal data corruption requiring alerting and recovery; returning the same response as a wrong password **does not** mean internal logs should call it a wrong password. Some systems may return 503 instead of 401 for widespread hash errors if helpful to users and safe against meaningful enumeration; decisions must follow the actual threat model.

### 13.1. FastAPI Response-Only Example

```python
from fastapi import HTTPException


def reject_login(reason: AuthReason, request_id: str) -> None:
    public = public_login_error(reason)
    raise HTTPException(
        status_code=public.http_status,
        detail={
            "code": public.code,
            "message": public.message,
            "request_id": request_id,
        },
        headers={"Cache-Control": "no-store"},
    )
```

In FastAPI, the payload above is wrapped inside the `detail` field by default `HTTPException` serialization. If the API expects top-level body fields, a **custom exception handler** is required; never document an API assuming a snippet automatically matches every schema.

At the same time, production requires a **global error handler** preventing stack traces, raw requests, SQL, and unexpected KMS errors from leaking externally. Clients should only see allowlisted public error codes.

## 14. Telemetry and Metrics: Measuring Problems Without Leaking Secrets

A secure system cannot operate on a few manual log lines alone. Metrics and tracing must reveal library bugs, regressions, brute force, and infrastructure outages.

### 14.1. Useful Metrics

| Metric | Recommended Low-Cardinality Labels | Interpretation |
| --- | --- | --- |
| `auth_login_attempts_total` | result bucket, route class, allowed region | Tracks login attempt volume |
| `auth_password_verify_duration_seconds` | algorithm/profile bucket, app version | p50/p95/p99 and cost shifts |
| `auth_kdf_jobs_in_flight` | worker pool, profile bucket | Concurrent CPU/RAM tasks |
| `auth_kdf_rejected_total` | rate_limit, resource_cap, invalid_input | DoS protection and quota tuning |
| `auth_verify_exception_total` | error class, library version | Spots malformed hashes or API regressions |
| `auth_rehash_total` | attempted, succeeded, CAS conflict, skipped | Evaluates migration |
| `auth_reset_flow_total` | requested, completed, invalid_token | Measures recovery availability |
| `auth_mfa_completion_total` | challenge type bucket, outcome | Separates password verified from login completed |
| `auth_kms_availability` | provider class, region | Detects pepper/KMS outages |

**Never put emails, usernames, account IDs, raw IPs, passwords, tokens, full URLs, or request IDs into Prometheus labels**: cardinality explodes, data can leak, and resource cost rises sharply. Account-level identifiers needed for investigation belong in a **permissioned audit store**, not general metric labels.

### 14.2. Why Can Metrics Also Leak Secrets?

Dangerous example:

```text
auth_failed_total{email="someone@example.com",password="secret"} 1
```

Even without the `password` field, per-login `email` gives metrics near-infinite cardinality and can expose user lists. Use discrete labels such as `reason_bucket="invalid_credentials"` and `route="login"` instead.

### 14.3. OpenTelemetry Tracing

Tracing pinpoints whether a request stalled in DB, KMS, bcrypt/Argon2id, or network. Attach only:

- Generic operation names such as `auth.login`, `auth.password.verify`.
- Duration, outcome bucket, and operational library version.
- Random trace ID and standardized error class.

Never attach `http.request.body`, `db.statement` with bind values, `url.full` with reset tokens, `Authorization`, cookies, `password_hash`, or secret-bearing exceptions. Check **auto-instrumentation**: an SDK capturing HTTP headers/queries/bodies automatically can violate policy without any change to app code.

## 15. Persisting Audit Events in a Database and Protecting Retention

If durable auditing is required for incident analysis, store **classified events** rather than raw exceptions. Example PostgreSQL schema:

```sql
-- Implementation pseudocode: permitted metadata only.
CREATE TABLE auth_security_events (
    event_id UUID PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    request_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    result_code TEXT NOT NULL,
    route_class TEXT NOT NULL,
    profile_bucket TEXT NULL,
    app_version TEXT NULL,
    actor_account_id UUID NULL,
    CONSTRAINT auth_event_request_id_len
        CHECK (length(request_id) BETWEEN 12 AND 64),
    CONSTRAINT auth_event_type_len
        CHECK (length(event_type) BETWEEN 3 AND 80),
    CONSTRAINT auth_event_result_len
        CHECK (length(result_code) BETWEEN 3 AND 80)
);

CREATE INDEX auth_security_events_time_idx
    ON auth_security_events (occurred_at);
```

**Never add `request_json`, `exception_message`, or `password_hash` columns for "debugging convenience."** If account linkage is needed for investigations, record `actor_account_id` only after system identification, under strict permissions and retention limits. For pre-auth events, use a time-bounded correlation/risk ID rather than logging every email callers probe.

### 15.1. Lost Logs Must Not Become an Auth Bypass

If the audit backend is unavailable, policy must define clearly which operations:

- May continue by writing to a bounded, safe buffer/outbox.
- Must pause due to mandatory audit requirements on sensitive actions.

**Never** allow login or MFA changes when verification fails simply because the logger threw an exception. Likewise, **never write passwords to fallback files** to "recover audit records."

### 15.2. Access Rights and Retention

Enforce least privilege across SOC, SRE, and support; encrypt log stores and backups; restrict queries; audit access; and set retention per legal and operational needs. For account-linked logs, evaluate privacy and small-count disclosure risks. Never guarantee "on paper" deletion if logs have been replicated into unmanaged systems.

## 16. User Experience, Accessibility, and Localization

Safe error messages still need to be **helpful**, avoiding locking users out or pushing them toward weak passwords.

### 16.1. Suggested Public Messages

| Context | Usable Public Message |
| --- | --- |
| Login failed | "Unable to sign in with the provided credentials. Please check your details or reset your password." |
| Reset requested | "If this information matches an account, we will send recovery instructions." |
| Invalid/expired reset link | "This link is invalid or has expired. Please request a new link." |
| Too many requests | "Too many requests. Please try again later." |
| Temporary system error | "The service is temporarily unable to process your request. Please try again later." |
| New password too short in verified step | "Your new password must be longer according to service policy." |
| New password on blocklist | "This password is too common or has appeared in exposed data. Please choose another password." |
| Session expired | "Your session has expired. Please sign in again." |
| Invalid MFA challenge | "Unable to verify the authentication code or method. Please try again." |

Key point: messages indicating a **new password fails policy** appear only within authorized create/change/reset flows, never to leak account info in an unauthenticated step.

### 16.2. Accessibility and UX

- Make the "Forgot password?" link clear without forcing users to guess whether an account exists.
- Place error messages in screen-reader-accessible live regions; avoid relying solely on red color.
- Never redisplay plaintext passwords, not even to "highlight which character was wrong."
- Never force periodic password rotation without cause; guide users toward password managers and passphrases.
- If displaying a `request_id` for support inquiries, show a harmless ID and never ask users to send passwords, OTPs, or tokens.
- During a KMS/DB outage, avoid repeatedly telling users "wrong password," which pushes them into unnecessary password resets.

### 16.3. Localization Must Not Alter Security Classification

`INVALID_CREDENTIALS` must map to equivalent messages in every language. Never let the English locale say "Account not found" while another locale says "Invalid credentials." Multilingual tests must confirm that no locale leaks sensitive information.

## 17. Testing Error Messages Against Contract and Threat Model

Do not check display text alone. Compare responses, timing, logs, metrics, and side effects across account states.

| ID | Scenario | Expected Behavior |
| --- | --- | --- |
| EM-01 | Nonexistent username, arbitrary password | Response does not confirm account absence |
| EM-02 | Existing username, wrong password | Status/body indistinguishable from EM-01 |
| EM-03 | Repeated tries on nonexistent account | Rate limit does not become an account-existence oracle |
| EM-04 | Account with malformed hash | No session issued; internal reason logged, response hides hash |
| EM-05 | Unsupported legacy scheme | No arbitrary algorithm guessing; safe recovery available |
| EM-06 | Argon2id memory/cost exceeds ceiling | Safely rejected before KDF, no OOM |
| EM-07 | Bcrypt input >72 bytes in newer version | Exception mapped cleanly, no input/hash leaked |
| EM-08 | Legacy bcrypt >72 bytes | Verified per controlled historical policy |
| EM-09 | Abnormal PBKDF2 iterations | Does not execute unbounded rounds |
| EM-10 | Abnormal scrypt N/r/p | Does not exhaust RAM/CPU |
| EM-11 | KMS pepper unavailable | No fail-open; internal error distinct from wrong password |
| EM-12 | Database timeout | Safe public error, valid audit/alert |
| EM-13 | Exception message containing password | Never reaches response, logs, tracing, or alerts |
| EM-14 | Middleware with HTTP body logging enabled | Passwords/reset tokens still excluded/redacted |
| EM-15 | `Authorization`/`Cookie`/`Set-Cookie` headers | Never appear in logs/traces |
| EM-16 | Username with newline/log injection | Does not forge events or break JSON structure |
| EM-17 | Request ID with newlines/abnormal length | Not logged verbatim; replaced with safe ID |
| EM-18 | Nonexistent reset email | Same neutral message as existing account |
| EM-19 | Used/expired/invalid reset token | Same public code per policy, single-use enforced |
| EM-20 | Password reset lacking sufficient proof | Access not granted due to recovery-provider error |
| EM-21 | Password correct, MFA wrong | No full session issued, TOTP/recovery code not leaked |
| EM-22 | MFA provider error | Does not drop MFA and let user through |
| EM-23 | Forced change due to compromise | Sensitive state not exposed before verification |
| EM-24 | New password on blocklist | Clear message in valid change flow, no password echoed |
| EM-25 | Password with Unicode/spaces/emoji | Never auto-trimmed or logged as hex on error |
| EM-26 | Rehash CAS conflict | Does not overwrite password reset; minimal event code logged |
| EM-27 | Secret version changes mid-login | Does not issue session from stale verify result |
| EM-28 | Login-failed metrics | No account/password/`request_id` in labels |
| EM-29 | Trace with HTTP URL holding reset token | Token does not enter span attributes |
| EM-30 | Audit backend failure | No auth bypass; fallback contains no secrets |
| EM-31 | Client selects different language locales | No locale leaks account existence |
| EM-32 | Response cache/CDN | Sensitive auth responses never cached |
| EM-33 | Log retention and support permissions | Support cannot access verifiers/peppers/tokens |
| EM-34 | Crypto library upgrade changes exceptions | Mapping never returns stack traces or turns failures into success |
| EM-35 | High-volume username probing under load | KDF bounded; no easily exploitable timing oracle |
| EM-36 | Frontend receives unknown public code | Never renders raw server error internals |

### 17.1. Python Test for Public Mapping

```python
def test_login_account_enumeration_contract():
    unknown = public_login_error(AuthReason.ACCOUNT_NOT_FOUND)
    wrong_password = public_login_error(AuthReason.PASSWORD_MISMATCH)
    assert unknown == wrong_password
    assert unknown.http_status == 401
    assert unknown.code == "INVALID_CREDENTIALS"


def test_reset_token_error_contract():
    outcomes = [
        public_reset_token_error(AuthReason.RESET_TOKEN_INVALID),
        public_reset_token_error(AuthReason.RESET_TOKEN_EXPIRED),
        public_reset_token_error(AuthReason.RESET_TOKEN_USED),
    ]
    assert outcomes[0] == outcomes[1] == outcomes[2]


def test_kms_outage_not_reported_as_password_mismatch():
    outcome = public_login_error(AuthReason.PROVIDER_UNAVAILABLE)
    assert outcome.code == "TEMPORARILY_UNAVAILABLE"
    assert outcome.http_status == 503
```

### 17.2. Testing That Logs Contain No Secrets

```python
import logging
from io import StringIO


def test_audit_allowlist_does_not_include_secrets():
    output = StringIO()
    test_logger = logging.getLogger("auth.audit.test")
    handler = logging.StreamHandler(output)
    test_logger.addHandler(handler)
    test_logger.setLevel(logging.INFO)
    test_logger.propagate = False
    try:
        auth_audit_event(
            test_logger,
            event_type="auth.password.verify",
            result_code="password_mismatch",
            route_class="login",
            request_id="req_ae81bdf6e3c84ad9",
            profile_bucket="argon2id_current",
            duration_ms=152.0,
        )
        logged = output.getvalue()
        assert "password_mismatch" in logged
        assert "argon2id_current" in logged
        assert "password_hash" not in logged
        assert "Authorization" not in logged
        assert "otp" not in logged.lower()
    finally:
        test_logger.removeHandler(handler)
        handler.close()
```

This test proves only that the **illustrative logging helper** adds no forbidden fields; it **does not** test middleware, exporters, exception auto-capture, or log collectors. End-to-end tests must inject **synthetic marked data** and confirm the marker never appears anywhere in the pipeline. Never use real user passwords for testing.

### 17.3. Bounded Timing Regression Testing

Latency distributions between existing-account/wrong-password and nonexistent-account can be measured over many trials, while accounting for network jitter, GC, KDF cost, and load. **Never conclude safety from a single measurement**, and never run unauthorized brute-force load tests against production. Set risk thresholds per threat model, pairing rate limits and quotas rather than promising an exact constant response time.

## 18. Case Study: Error Messages from a New Library Exposing Data

A system previously using bcrypt upgraded dependencies and rolled out Argon2id. To debug, the team wrote:

```python
# ANTI-PATTERN — never use for real login.
def login(request):
    email = request.json["email"]
    password = request.json["password"]
    account = find_account(email)

    if account is None:
        return {"error": "Email does not exist"}, 404

    try:
        ok = verify(account.password_hash, password)
    except Exception as error:
        logger.exception("Login error: %r; account=%r", request.json, account)
        return {"error": str(error)}, 500

    if not ok:
        return {"error": "Wrong password"}, 401
    return issue_session(account)
```

### 18.1. At Least Seven Flaws

1. **`404` vs `401`:** exposes account existence via HTTP status and body.
2. **`request.json` in logs:** exposes the password and any OTP/token fields.
3. **`account` in logs:** may expose password verifier, salt, pepper key ID, and unnecessary metadata.
4. **`str(error)` in response:** may leak stack context, hash, profile, bcrypt limits, and infrastructure details.
5. **Single catch-all exception:** merges wrong password, hash corruption, KMS timeout, and resource exhaustion; destroys reliable observability.
6. **No rate limiting/KDF budget:** bots can overload the service with password guesses or invalid accounts.
7. **`issue_session` immediately after password verify:** can bypass MFA, forced resets, and credential version checks.

Additionally, library upgrades can change exception behavior on bcrypt passwords over 72 bytes. Returning verbatim errors lets attackers fingerprint versions or legacy status per account.

### 18.2. Layer-by-Layer Remediation

**Public contract layer:** map `account_not_found` and `password_mismatch` to the same public code/body; return responses free of raw exceptions. On outages, temporary error messages and behavior must avoid exploitable enumeration.

**KDF layer:** a verifier registry selects the right algorithm/format with bounded cost profiles; classify mismatch, malformed hash, and dependency errors; never lower work factors or drop peppers on error.

**Audit layer:** log result code, validated request ID, app version, route class, and profile bucket; never serialize request or account objects.

**Resource layer:** enforce rate limits and KDF concurrency before verification; budget dummy verifies; monitor p95/p99 and RAM.

**Authentication layer:** issue sessions only after MFA, account state, and version remain valid. A correct password **never** by itself authorizes changing email, removing MFA, or executing recovery.

**Operations layer:** test against legacy bcrypt/Argon2id versions, monitor exceptions and error budgets, and verify log collectors retain no secrets. Fixing the HTTP body does not eliminate leaks if traces still record `Authorization` headers.

### Analysis Questions

1. Why can two responses returning the same `"Invalid credentials"` text still expose accounts via timing?
2. Why is returning `str(error)` to clients more dangerous than a stable error code?
3. When KMS fails, how should internal logs and public responses differ?
4. Why does storing full password hashes in logs create a new offline attack surface?
5. When a legacy bcrypt hash hits a 72-byte input error, should the API return `"Account uses legacy bcrypt"`?
6. How can a per-account `429` for real accounts become an enumeration oracle?
7. Why should email or account ID never be used as a Prometheus label?
8. Why should log injection be prevented using allowlists and JSON structured events?
9. Is a rehash CAS failure during a concurrent reset necessarily a wrong password?
10. If password verification succeeds yet MFA is incomplete, what must error handling protect?

## 19. Runbook and Release Checklist

### 19.1. When Login Errors or Verify Exceptions Spike

1. **Determine scope:** which app version, route, region, and algorithm/profile bucket spiked; never retrieve real user passwords to "test."
2. **Check dependencies:** Argon2id/bcrypt/scrypt/PBKDF2 updates, OpenSSL provider, KMS/pepper, DB, and rate-limit config.
3. **Check resources:** CPU, RSS, OOM, active KDF count, queues, timeouts, dummy verification, and rehashes.
4. **Reproduce with synthetic fixtures:** covering legacy hashes, Unicode, bcrypt >72 bytes, malformed records, and KMS failures.
5. **Protect users:** if infrastructure caused the error, show a temporary-error message instead of urging password resets; never bypass MFA/recovery.
6. **Verify telemetry:** did any log capture request bodies, `Authorization` headers, password hashes, or reset tokens? If so, handle as a **secret exposure incident** according to scope.
7. **Safe canary/rollback:** halt rollout if needed; confirm the rollback image can read all newly written hash formats without losing new versions/metadata.
8. **Post-incident:** add contract tests for status/body/timing, log redaction, error taxonomy, alerts, and runbooks.

### 19.2. Checklist

- [ ] Login does not distinguish nonexistent accounts from wrong passwords via obvious messages or status codes.
- [ ] Timing, redirects, `429`/retry thresholds, and side effects such as reset emails have been evaluated.
- [ ] An **internal reason code → public code/message** mapping has undergone security review.
- [ ] Responses contain no stack traces, SQL, raw exceptions, hashes, salt+digest bundles, peppers, or secrets.
- [ ] Messages help users without revealing account/MFA states before adequate verification.
- [ ] Password reset requests return neutral messages; invalid/expired/used tokens do not leak detailed state.
- [ ] Account recovery and MFA do not fail-open when services error.
- [ ] KDF verifiers use allowlisted historical algorithms, salts, costs, and input policies.
- [ ] Mismatch, malformed hash, KDF resource error, KMS/pepper outage, and CAS conflict are distinguished **in internal audits**.
- [ ] Argon2id/bcrypt/scrypt/PBKDF2 are never downgraded and peppers are never dropped merely to handle errors.
- [ ] Rate limits, KDF quotas, bounded queues, and concurrency caps run before expensive hashing.
- [ ] Logging uses field/event allowlists and never serializes request/account objects.
- [ ] Passwords, OTPs, reset tokens, session cookies, `Authorization` headers, full verifiers, and KMS secrets never enter logs/traces/metrics.
- [ ] Log injection from client usernames, request IDs, and free text is prevented.
- [ ] Metrics/traces have no high-cardinality labels or PII/secrets and do not auto-capture request bodies.
- [ ] A safe `request_id` helps support look up issues without asking users for secrets.
- [ ] Error handling never skips MFA, step-up, account state, or secret version checks before issuing sessions.
- [ ] Multilingual QA, accessibility, and appropriate `Cache-Control` headers are verified.
- [ ] Security tests, synthetic fixtures, log-leak scanning, load tests, and post-rollout monitoring are in place.
- [ ] Audit stores have access control, retention, encryption, and an incident response procedure if logs leak secrets.

**Key takeaway:** in the password hashing module, **error messages are part of the authentication system and logs/telemetry are part of the data-leak surface**. Provide sufficient guidance to users without **allowing errors to become an account-enumeration oracle, secret leak, or bypass**; concurrently record structured internal event codes separating wrong passwords from verifier, KDF, KMS, database, and rehash-contention failures. Even though strong Argon2id/scrypt/bcrypt/PBKDF2 with salts and work factors protect the database against offline guessing, logging a single plaintext password or token can defeat those defenses. Sound policy combines **safe messages, data minimization, rate limiting, MFA, and session handling**.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication responses, anti-enumeration, and reauthentication.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — event logging, avoiding sensitive data, log injection, and log protection.
- OWASP, [Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — generic error messages and safe exception management.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salts, costs, peppers, and hash upgrades.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — neutral reset responses, high-entropy tokens, expiration, and single-use.
- OWASP, [Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — MFA, step-up, and recovery.
- OWASP, [REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) — API error design, HTTP/TLS, and avoiding data exposure.
- OpenTelemetry, [Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — span/metric names, attributes, and telemetry data control.
- Python, [logging — Logging facility](https://docs.python.org/3/library/logging.html) — structured event handling via loggers/handlers.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — mismatch, invalid hash, and verify exceptions.
- IETF, [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — HTTP status codes, headers, and caching.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — protecting authentication flows and memorized secrets.
