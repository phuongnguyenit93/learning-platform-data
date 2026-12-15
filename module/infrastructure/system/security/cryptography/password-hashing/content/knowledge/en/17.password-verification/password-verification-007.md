# Password verification error messages: safe, clear, and without leaking accounts

A login screen must respond to users when authentication cannot continue. Yet **how an error is phrased** can inadvertently disclose information: whether an account exists, whether the password was right, whether the account is locked, or which password hash type the system uses. Those differences can be automatically exploited to **enumerate account lists** (*account enumeration*), pick password-guessing targets, or gather intelligence about the system.

The goal is not hiding every issue behind "An error occurred." The system must simultaneously **avoid leaking sensitive details** and **accurately separate credential mismatches from infrastructure outages** so users and operations teams know how to act.

In the password hashing module, password verification typically involves reading a record, identifying the algorithm and parameters, running Argon2id/bcrypt/scrypt/PBKDF2 with the matching salt, comparing the output, checking account status, and then handling MFA, login sessions, and hash upgrades if needed. This lesson focuses on the **error-reporting path** of that workflow—do not confuse error messaging with defenses against offline guessing.

## 1. Why are error messages also part of security?

Compare three common messages:

| Message on failed login | What does the user learn? | What can an attacker learn? |
| --- | --- | --- |
| "This email does not exist." | Entered identifier has no account | Can probe bulk email lists against the system |
| "The password for this account is incorrect." | Account exists and password is wrong | Confirms the account is a real target |
| **"Incorrect email or password."** | Credentials were not accepted | Does not confirm separately whether identifier or password is wrong |

For example, a bot holds a list of email addresses from public leaks. If the application returns "Email does not exist" for address A yet "Wrong password" for address B, the bot can harvest a list of valid accounts without knowing any passwords. That list can then fuel credential stuffing, targeted phishing, or attacks on account recovery flows.

**Principle:** For causes an unauthenticated caller has no right to distinguish, **return consistent external messages and behavior**. Specifically, do not let an unauthenticated caller know whether the **identifier does not exist** or the **password did not match**.

Consistency does not end at text, however. HTTP status codes, JSON structure, response timing, cookies, email notifications, CAPTCHA behavior, and password reset flows can also expose differences.

## 2. Classify errors before choosing a message

Internally, the system needs the exact failure reason for maintenance and investigation. Users should see only the **minimum information needed to act**.

| Internal case | Meaning | Appropriate external response |
| --- | --- | --- |
| Account does not exist | Identifier not found | **Generic login error**, without confirming account |
| Candidate password mismatches hash | Secret could not be verified | **Same generic login error** |
| Account disabled or disallowed from signing in | Account policy blocks access | When unauthenticated, typically use generic message; direct to support via independent channel |
| Temporarily throttled due to excessive requests | System is rate-limiting traffic | **Try again later message**; do not name which account is locked if that reveals existence |
| DB or secret manager unavailable | Cannot complete the check | **Temporary service error**, never say wrong password |
| Corrupted hash or unsupported format | Record or verification step failed | **Controlled service/recovery error**, logged internally; never expose algorithm/hash |
| Request missing field or exceeds allowed size | Invalid input under global protocol | **Input validation error**; may state public constraints without revealing account state |
| Password right, MFA incomplete | Authentication only partially done | Advance to appropriate extra verification step, **do not issue full login session** |
| MFA code wrong or expired | Secondary factor failed verification | Generic MFA-step message with safe retry guidance |

**Never equate system failures with wrong passwords.** If a pepper cannot be fetched from the secret manager, the verification library throws an unexpected fault, or the DB times out, the application has no proof the password is wrong. Returning "Wrong password" on every outage drives users to retry endlessly, adds load, and masks operational failures.

## 3. Sample credential-mismatch messages

A brief, clear English message:

> **Unable to sign in. Please check your email or password and try again.**

If the application accepts usernames, phone numbers, or another identifier type, match the UI wording:

> **Incorrect login credentials. Please check and try again.**

This generic phrasing applies when an account does not exist or the password is wrong. For certain sensitive account states that should not be exposed, the same message may also be used depending on policy and support workflows.

### Phrases to avoid prior to authentication

- "This email was not found in our system."
- "This account exists, but you entered the wrong password."
- "You entered the right password, but your account is suspended." (if status disclosure is disallowed).
- "Your hash is too old; the current algorithm is bcrypt cost 10."
- "Secret pepper-v3 could not be read from KMS."
- "Argon2 library reported an invalid PHC string for user 1582."

Those latter items are operational details or credential metadata. End users do not need them to fix an error, whereas attackers can use them to map system technology and structure.

### Keeping the user experience helpful

Provide a **"Forgot password?"** link, supported alternative authentication methods, or general support guidance. Never confirm automatically that an email address exists when a user clicks a recovery link.

A good login form can still communicate non-sensitive constraints, such as "Password cannot be empty" or "Input exceeds supported length limit." Yet those rules must **apply identically to every identifier**, never revealing whether an account sits in the DB.

## 4. Designing API error codes and HTTP status codes

APIs should return stable **machine-readable error codes** and controlled display messages. Never let a frontend rely on raw database or cryptographic library error strings.

| Scenario group | Typical sensible HTTP status | Example public error code | User message |
| --- | --- | --- | --- |
| Identifier/password failed authentication | **401 Unauthorized** | `AUTH_FAILED` | "Incorrect login credentials." |
| Structurally invalid request or exceeds public limits | **400 Bad Request** | `INVALID_REQUEST` | "Invalid login request data." |
| Too many requests, rate limited | **429 Too Many Requests** | `TRY_LATER` | "Too many attempts. Please try again later." |
| Verification service temporarily unavailable | **503 Service Unavailable** (when appropriate) | `AUTH_UNAVAILABLE` | "Temporarily unable to sign in. Please try again later." |
| MFA step required after password validated | Per system MFA protocol, no full session yet | `MFA_REQUIRED` or next-step state | "Please complete the additional verification step." |

These are **design suggestions**, not a mandate that every product must return the exact same status in every situation. Some platforms use distinct response conventions. What matters is that **sensitive causes like "account does not exist" and "wrong password" cannot be distinguished via the API**.

### Example JSON for invalid login

```json
{
  "code": "AUTH_FAILED",
  "message": "Incorrect login credentials.",
  "request_id": "req_7f82e"
}
```

In this scenario, **both non-existent identifiers and wrong passwords receive the exact same HTTP status, error code, JSON shape, and message**. `request_id` is a non-secret correlation ID containing no email, user ID, or password content; support teams can use it for troubleshooting without exposing internal logs to the client.

### Example for service outage

```json
{
  "code": "AUTH_UNAVAILABLE",
  "message": "Temporarily unable to sign in. Please try again later.",
  "request_id": "req_0da61"
}
```

This error may reflect a DB disconnect, library verification failure, or unreachable pepper. **Never return success, drop hash/pepper checks, or downgrade to a weaker algorithm** when encountering this fault.

### Rate limiting does not mean wrong password

When throttling attempts, `429` and a `Retry-After` header can be used if policy permits. Still, check **how rate limits are keyed and what they leak**: if only existing email addresses get throttled per account while non-existent emails can be probed endlessly, the discrepancy leaks account existence.

Throttling designs should apply consistent rules to normalized identifiers, combining source address, device, risk signals, and global thresholds. Avoid lockout policies that attackers can abuse to permanently block legitimate users.

## 5. What other channels can leak account enumeration?

Even with unified on-screen text, other signals can give away information.

| Observation channel | Example leak | Mitigation |
| --- | --- | --- |
| **HTTP status/JSON** | Non-existent → 404; wrong password → 401 | Use identical representation for causes that must stay hidden |
| **Response time** | User missing returns immediately; real user runs Argon2id | Run an equivalent path where appropriate, benchmark, and test discrepancies |
| **Response size, headers, cookies** | Only real users receive a special header or cookie | Inspect the entire response, not just message text |
| **CAPTCHA/account lockout** | CAPTCHA appears only when email has an account | Design risk-scoring policies that do not disclose account state |
| **Forgot password** | "Email sent" differs from "user not found" | Generic response: if a matching account exists, instructions will be sent |
| **Account registration** | "This email is already registered" | Weigh anti-enumeration policy against UX needs and product risk |
| **Confirmation email/SMS** | API returns fast only for real accounts; emails differ | Protect channel info cleanly, avoid sensitive API discrepancies |
| **MFA** | MFA prompt appears only after a valid password | Clearly treat MFA as a subsequent step without leaking info on wrong passwords |

**No single technique guarantees "completely indistinguishable timing"** across a distributed system with databases, queues, and multiple hash versions. The practical goal is eliminating glaringly distinct branches, reducing exploitable leaks, measuring latency, and pairing with rate limiting and monitoring.

### Dummy hashes for non-existent identifiers

With slow password hashing, one way to narrow timing gaps is **verifying against a pre-generated dummy password verifier** for non-existent identifiers. Both real and non-existent account requests then execute a KDF check.

- The dummy verifier must have a **valid format** and representative cost.
- Generate the dummy verifier **once at startup/provisioning**, never generating a fresh hash on every missing-account request.
- Never treat a dummy verification match as successful authentication for a non-existent account.
- Place rate limits and KDF concurrency caps before or around this path; otherwise attackers can send random names to force continuous KDF execution.
- When a DB holds multiple legacy parameters/algorithms, timing differences can still remain. A dummy verifier is **not absolute proof against timing attacks**.

Using a dummy hash also does not replace the library's **safe comparison**, account-status concealment policies, or attempt throttling.

## 6. Password hashing library errors must be handled separately

Libraries usually separate **password mismatch** from **invalid records** or **execution errors**.

Example with `argon2-cffi`:

- `VerifyMismatchError`: candidate failed to match the stored verifier when verification ran properly.
- `InvalidHashError`: hash string is invalid under the library's accepted format.
- `VerificationError`: another error occurred during verification; depending on cause, may need investigation.

**Never catch every exception and treat all of them as "wrong password."** A corrupted verifier, missing metadata, or native fault may require data repair, controlled recovery, or incident handling. Nor should raw exception text ever reach users.

| Internal outcome | Business decision | Operational action |
| --- | --- | --- |
| Verify succeeded; account allowed access | Proceed to MFA or issue session per policy | Optionally evaluate rehash after valid verify |
| `VerifyMismatchError` | Reject with generic invalid-credentials message | Record secret-scrubbed failed-login metric |
| Account not found | Reject with the **same** generic message | Optionally run dummy verifier per design |
| Hash malformed or unsupported | Cannot verify; do not assume password wrong | Log internal alert, check parser/migration; return generic service error |
| Cannot read pepper | Cannot verify; **never drop pepper** | Return service error, check secret manager, permissions, and valid cache |
| DB timeout or KDF infra fault | No conclusion about password | Return service error, watch SLOs, apply recovery mechanism |
| Account ineligible to log in | Deny per policy, avoid pre-auth status leakage | Point to support or separate handling workflow |

If your library version or language uses different exception names, consult the documentation for your **exact version**. Never assume identically named functions behave identically across Argon2id, bcrypt, scrypt, and PBKDF2.

## 7. Python example: classifying verification outcomes without leaking account state

The example below illustrates verification core logic with `argon2-cffi`. It returns an **internal business outcome**; the API layer maps outcomes to HTTP status codes and public messages. This example **does not** implement DB connections, rate limiting, MFA, or session issuance.

```python
import secrets
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class VerifyResult(Enum):
    PASSWORD_VALID = "password_valid"
    AUTH_FAILED = "auth_failed"
    AUTH_UNAVAILABLE = "auth_unavailable"


@dataclass(frozen=True)
class Account:
    password_hash: str
    login_allowed: bool


hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB example; needs benchmarking
    parallelism=1,
)

# Generate one valid verifier prior to serving requests.
# Never log dummy password or re-hash per missing account.
dummy_verifier = hasher.hash(secrets.token_urlsafe(32))


def check_password(
    account: Account | None,
    candidate: str,
) -> VerifyResult:
    # API layer must enforce input types/limits and rate limits first.
    # Even for disabled accounts, attempt a representative verification
    # path before returning a generic result.
    encoded_hash = (
        account.password_hash
        if account is not None
        else dummy_verifier
    )

    try:
        matched = hasher.verify(encoded_hash, candidate)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError):
        # Corrupted hash or library fault; DO NOT treat as wrong password.
        # Upper layer logs internal error by request_id without secrets.
        return VerifyResult.AUTH_UNAVAILABLE

    if account is None or not account.login_allowed or not matched:
        return VerifyResult.AUTH_FAILED

    # Valid only at the password verification step.
    # Must not be treated as a completed login session if MFA is required.
    return VerifyResult.PASSWORD_VALID


# Simulate a test account and a non-existent identifier.
stored = hasher.hash("Test passphrase with accents")
known = Account(password_hash=stored, login_allowed=True)

assert check_password(known, "Test passphrase with accents") == (
    VerifyResult.PASSWORD_VALID
)
assert check_password(known, "Wrong password") == VerifyResult.AUTH_FAILED
assert check_password(None, "Wrong password") == VerifyResult.AUTH_FAILED
```

**Why does the example use a dummy verifier?** When an account does not exist, the application still runs a comparable Argon2id operation instead of returning immediately. Afterwards, it **always** returns `AUTH_FAILED` because no valid account exists. This removes one timing disparity source, though it cannot eliminate all differences from DB lookups, caches, legacy hashes, or infrastructure.

**Never confuse corrupted hashes with wrong passwords.** If `encoded_hash` exists yet is malformed, the function returns `AUTH_UNAVAILABLE` so the API layer logs an alert and returns a service-unavailable message. In real systems, DB faults must be classified similarly at the storage layer. Operational faults must never auto-convert into successful logins or bypass KDF steps.

### Mapping outcomes to API responses

```python
def public_response(result: VerifyResult) -> tuple[int, dict]:
    if result == VerifyResult.AUTH_FAILED:
        return 401, {
            "code": "AUTH_FAILED",
            "message": "Incorrect login credentials.",
        }
    if result == VerifyResult.AUTH_UNAVAILABLE:
        return 503, {
            "code": "AUTH_UNAVAILABLE",
            "message": "Temporarily unable to sign in. Please try again later.",
        }

    # PASSWORD_VALID only permits proceeding to the next auth step.
    # If MFA is required, do not issue a full session/token yet.
    return 200, {"code": "PASSWORD_VERIFIED"}
```

This `public_response` snippet **illustrates classification**, not a full HTTP handler. In production, excess requests must be throttled via rate limits, oversized inputs rejected before KDF, and MFA requirements enforced via scoped challenge state/tokens bounded by permissions, lifetime, and attempts. Avoid publicly returning `PASSWORD_VERIFIED` if the design does not need to expose this step's status; typically the frontend transitions directly into a secure MFA challenge UI.

### Notes for Argon2id, bcrypt, scrypt, and PBKDF2

With Argon2id, libraries typically read parameters and salts from self-describing hash strings. With bcrypt, account for the common **72-byte input limit** across many implementations and never silently truncate passwords. With self-managed scrypt or PBKDF2 formats, verify `N/r/p` or iterations/PRF, salt, digest length, and policy version **before executing the KDF**.

A record tampered to `iterations=2_000_000_000` or massive `memory_cost` can overload verification. Validation and capacity caps must live inside authentication design; public error messages never substitute for resource controls.

## 8. Input errors: when is specific guidance safe?

**Syntax errors unrelated to account state** can offer clearer guidance so users can fix typos:

- Identifier or password field is empty.
- Request violates required JSON/schema shape.
- Data exceeds published maximum size.
- Password contains sequences unprocessable under the service's encoding policy, provided the check is **account-independent**.

For instance, "Password exceeds allowed length limit" is safe if the same limit applies before looking up any account. Conversely, never say "This account uses bcrypt so your password exceeds 72 bytes," as that message exposes a specific account's algorithm.

### Unicode and consistency

A password with diacritics can have multiple Unicode representations: precomposed characters and combining sequences. Applications must explicitly specify policies such as **raw UTF-8** or **NFC before UTF-8**, applying the exact same policy at registration and verification for each record.

If two devices submit different bytes, verification can mismatch. Even so, **never automatically lowercase, strip accents, trim spaces, or try a battery of transformations** to make passwords "easier to match." Those edits alter the secret's meaning and can allow distinct passwords to unlock one account.

Never silently truncate oversized passwords to fit library bounds. With bcrypt, 72 is **bytes**, not 72 Unicode characters; understand and control your library version's truncation/rejection behavior before deploying.

## 9. Error messages during MFA and account recovery

Password verification and completing login are not always a single step. Systems may require OTPs, passkeys, trusted devices, or extra approval.

### Advance to MFA only after the password step is valid

If the password step fails, return the same generic response as non-existent accounts. Once the password is verified and the user is eligible to continue, the service can issue an **MFA challenge** via the designed protocol.

- Never issue a full access token solely on password verify success when policy requires MFA.
- MFA tokens or state must be **strictly scoped**, short-lived, and attempt-limited.
- "Verification code invalid or expired" can be helpful without leaking overly granular sensitive states or valid code counts.
- When the MFA service is down, never automatically bypass the second factor; report a temporary outage and provide designed fallback methods.

### Forgot password without confirming email existence

An appropriate response for a recovery form:

> **If the information matches an account, we will send recovery instructions via your registered channel.**

Here the system does not confirm whether the entered address belongs to an account. Actual emails or instructions go out only when valid and via a secure workflow. Protect password reset tokens: sufficient entropy, sensible expiry, single use, guessing rate limits, and never put tokens into logs or insecure transports.

**Never use generic login errors to permanently mask severe recovery outages.** If email/OTP delivery fails system-wide, operations must detect and fix it; users can be told the service is temporarily unavailable without leaking account details.

## 10. Internal logging and external responses must stay separate

Users see generic messages, while the system still needs rich signals for incident triage, attack monitoring, and auth flow tuning. This demands **two distinct information layers**.

### External layer: minimal, stable, and support-friendly

Include public error codes, product-reviewed messages, and an optional non-sensitive `request_id`. Never include stack traces, SQL details, pepper IDs, hash strings, salts, or account-specific parameters.

### Internal layer: classified yet free of secrets

You may log:

| Internal field/event | Purpose | Notes |
| --- | --- | --- |
| `request_id` and timestamp | Correlate logs, traces, and support tickets | Keep email, password, and secrets out of IDs |
| `outcome`: invalid credentials, throttled, unavailable | Classify service quality / attacks | Restricted to authorized staff/systems |
| Technical `reason_code` | E.g., `DB_TIMEOUT`, `PEPPER_UNAVAILABLE`, `HASH_FORMAT_INVALID` | Never send raw reason codes to clients |
| DB lookup, KDF, and queue durations | Analyze SLOs and timing discrepancies | Never attach passwords |
| Policy risk/rate-limit signals | Spot brute force / credential stuffing | Protect personal data, access rights, and retention |
| Error counts by verifier or service version | Catch broken rollouts/migrations | Never log full hashes or salts |

**Never log** candidate passwords (even wrong ones), normalized passwords, intermediate HMAC peppers, secret manager keys, session tokens, reset tokens, full verifiers, or login request bodies. Logging raw bodies on HTTP 401 is a very common leak path when observability pipelines lack filtering.

### Example structured, secret-free log

```json
{
  "event": "auth.password_verify",
  "request_id": "req_7f82e",
  "outcome": "unavailable",
  "reason_code": "HASH_FORMAT_INVALID",
  "service": "authentication",
  "duration_ms": 182
}
```

This is purely mock data illustrating schema. Internal logs still require access controls, retention policies, and protection when exported to monitoring tools. To track attempts against an account, consider controlled internal identifiers rather than logging raw emails everywhere.

## 11. Ensuring error handling does not increase Denial-of-Service risk

With Argon2id or scrypt, one verify call can take tens of MiB of RAM. If an adversary sends floods of requests with random identifiers, a dummy-hash system runs the KDF repeatedly. The trade-off is clear:

**Uniform checking paths curb enumeration, yet without rate limiting and concurrency controls they become a DoS target.**

A foundational architecture:

```mermaid
flowchart TD
    A[Login request] --> B[Validate global schema and sizes]
    B --> C[Rate limiting and risk signals]
    C --> D{Allowed to proceed?}
    D -->|No| E[429: Try again later]
    D -->|Yes| F[Fetch record by identifier]
    F --> G{Record found?}
    G -->|Yes| H[Select account's verifier]
    G -->|No| I[Select pre-generated dummy verifier]
    H --> J[Cap concurrent KDF executions]
    I --> J
    J --> K[Verify with proper library]
    K --> L{Valid and account allowed?}
    L -->|No| M[401: Incorrect login credentials]
    L -->|Yes| N[MFA or complete authentication]
    O[DB, KDF, secret manager error] -.-> P[503: Service temporarily unavailable]
```

If concurrent KDF executions exceed RAM capacity, requests can enter a bounded queue or fail fast per design. **Never dynamically cut password hashing cost per request or drop peppers under overload.**

### Testing under realistic load

When evaluating failure paths, test both real-user and bot traffic:

- Hundreds of non-existent identifiers with random passwords.
- Repeated wrong passwords against real accounts.
- Valid passwords requiring MFA.
- Legacy hashes with different cost parameters from new hashes.
- DB, KMS/secret manager, and hashing library failures.
- Traffic bursts against container CPU/RAM limits.

Measure API-wide p95/p99, queue waits, active verifications, peak memory, CPU throttling, 429/503 counts, and anomaly detection rates. Without upfront capacity design, efforts to "equalize timing" can render the service too expensive to keep running.

## 12. Security test matrix for verification messaging

| Test case | Expected result |
| --- | --- |
| Unregistered email and arbitrary password | `401 AUTH_FAILED`, no confirmation of email existence |
| Existing email, wrong password | **Identical** status, code, message, and response shape as above |
| Case or Unicode differences in password | Password not altered outside policy; verifies accurately against record |
| Account disallowed from signing in | Sensitive status not leaked to unauthenticated caller |
| Corrupted Argon2id hash or parser error | Never returns "wrong password" as if verified; returns service error, logs internal reason |
| Pepper unreachable | Never skips pepper, never fails open; returns service error |
| Password request exceeding global byte limit | Controlled rejection without silent truncation; independent of email existence |
| Non-existent identifier with dummy verifier | Still executes representative KDF path; can never authenticate |
| Rate limit exceeded | Throttles consistently; does not reveal whether account exists in DB |
| Right password on MFA-enabled account | Full privileges granted only after MFA completes |
| Wrong/expired MFA code | Appropriate MFA error; challenge token strictly bounded |
| Forgot password with existing/non-existing email | Generic response without revealing account via API |
| Repeated probes across accounts and differing hash costs | Observe latency distributions; do not inspect text alone |
| Inspect logs across 401/429/503 responses | No passwords, tokens, salts, full hashes, or peppers present |
| After raising Argon2id parameters | Rehash runs only after valid verification, never on wrong password |

### Enumeration testing methodology

Build a test set containing both existing and non-existent accounts using a **fixed wrong password to compare execution paths**. Inspect status, body, headers, cookies, payload size, timing, and rate-limit behavior across many samples under identical conditions. Never evaluate a single request alone, since timings fluctuate with network, cache, DB, and shared resources.

If discrepancies appear, inspect layer by layer (lookup, KDF, policy, response, queue). Never mask leaks by adding random `sleep()` calls to every request: that ties up resources longer without reliably fixing the underlying leak.

## 13. Common design mistakes

| Mistake | Risk | Appropriate fix |
| --- | --- | --- |
| Returning "Account not found" vs "Wrong password" differently | Account list enumeration | Use the same generic error for sensitive causes |
| Sending Argon2id/bcrypt stack traces to clients | Leaks stack, metadata, and internal faults | Map library errors to generic service codes; log tech details restrictedly |
| Catching all exceptions into `AUTH_FAILED` | Hides DB/pepper/corrupt-hash outages, pushing users to retry | Separate valid mismatches from verification-unavailable errors |
| Skipping hash/pepper or accepting login on KDF failure | Fail-open leading to account takeover | Fail closed with temporary unavailability message |
| Returning immediately on missing users while running KDF on real ones | Leaks account existence via timing | Consider precomputed dummy verifier, benchmark, and cap load |
| Generating a fresh dummy hash per missing account | Amplifies cost and DoS exposure | Use a precomputed dummy verifier and bound KDF concurrency |
| Applying 429 only to existing accounts | Leaks account state via rate limits | Design throttling keys/policies avoiding account disclosure |
| Logging request bodies on failed logins | Leaks passwords and sensitive data | Scrub request bodies, tokens, and secrets across all outcomes |
| Reporting "Password correct" before MFA finishes | Leaks auth stage and causes confusion | Advance to bound MFA step without issuing full session |
| Auto-trimming/lowercasing/stripping accents on wrong passwords | Expands accepted strings and violates policy | Apply versioned Unicode handling, never mutate ad hoc |
| Silently truncating passwords past bcrypt limit | Distinct passwords can verify identically | Enforce clear input bounds and verify library behavior |
| Returning "Reset email sent" only when account exists | Enumeration via recovery flow | Use generic recovery messaging and protected channels |
| Updating error text without checking cookies/headers | Account existence leaks at other layers | Test the full response including timing and side effects |

## 14. Self-assessment scenarios

### Scenario A — Clean message yet email still leaks

Both failed login cases display "Incorrect login credentials." However, non-existent emails return HTTP 404 while real emails return HTTP 401.

**Question:** Is account enumeration prevented?

**Suggested answer:** No. Attackers read HTTP status codes without needing the UI. Unify status codes, error codes, and response shapes for hidden causes, and verify headers, cookies, and latency as well.

### Scenario B — Secret manager outage

The server cannot fetch the pepper during verification and returns "Wrong password" to everyone.

**Question:** Why is this message inaccurate?

**Suggested answer:** The system **could not verify**, so it cannot conclude passwords are wrong. Return a temporary service-unavailable error without dropping the pepper or swapping verifiers; log the internal incident and recover per plan.

### Scenario C — Dummy hash causes abnormal load

After adding a dummy verifier, bots send tens of thousands of random usernames per minute, spiking auth CPU/RAM.

**Question:** Should you remove the dummy verifier immediately?

**Suggested answer:** Solve capacity and rate limiting simultaneously. Architecture can be tuned per threat model, yet removing dummy work to return instantly on missing accounts opens timing leaks. Cap concurrent KDFs, queues, and inbound traffic, then re-benchmark under representative load.

### Scenario D — Corrupted legacy hash

A user's legacy bcrypt verifier was corrupted during a migration. The backend catches all library errors and responds "Incorrect password."

**Question:** Why can't support teams diagnose this?

**Suggested answer:** A corrupted record is a data or migration fault, distinct from a wrong password. The backend must classify and log a safe technical reason code without returning stack traces to clients, while offering a recovery/password-reset path when needed.

### Scenario E — Password valid yet MFA incomplete

The API sends an extra verification code and immediately issues a full access token before the user enters the OTP.

**Question:** Is the bug in messaging or logic?

**Suggested answer:** The core flaw is in **authentication logic**. "Additional verification required" must accompany tightly restricted state; issue full sessions only after MFA succeeds.

### Scenario F — Account recovery

`/forgot-password` returns "Email does not exist" in 50 ms, yet returns "Instructions sent" after 400 ms for real emails.

**Question:** Is changing only the text sufficient?

**Suggested answer:** No. Design generic responses and also inspect side effects/timing—using asynchronous email dispatch or suitable patterns—apply anti-abuse controls, and test across many samples. Never promise to erase all timing signals merely by adding a fixed delay.

## 15. Code review and operations checklist

1. **Generic messaging:** missing accounts and wrong passwords share identical external responses without leaking sensitive pre-auth states.
2. **Internal classification:** separate mismatches from DB, KMS/secret manager, corrupted hash, legacy format, and library faults.
3. **API contract:** stable error codes, appropriate HTTP statuses, clear user text, and non-sensitive request IDs.
4. **No fail-open:** when unable to verify, never accept login, never drop peppers, never downgrade to SHA-256/weak hashes.
5. **Protected verify path:** use dedicated Argon2id/scrypt/bcrypt/PBKDF2 libraries with exact parameters/salts; never compare cryptographic data ad hoc.
6. **Multi-channel anti-enumeration:** audit status codes, JSON, headers, cookies, timing, CAPTCHA, rate limits, and recovery flows.
7. **Load bounds:** global request validation, rate limiting, bounded queues, and resource-appropriate concurrent KDF caps.
8. **Consistent inputs:** handle Unicode per policy; never silently trim/casefold/truncate; bound bytes and validate record formats before KDF.
9. **MFA and sessions:** never treat password match as completed login if required factors remain.
10. **Selective logging:** record only investigation essentials; never log passwords, peppers, full hashes, tokens, request bodies, or other secrets.
11. **Automated testing:** cover wrong passwords, missing accounts, broken hashes, secret manager outages, rate limits, MFA, and account recovery.
12. **Rollout monitoring:** when changing algorithms/parameters, monitor verify errors, legacy hash ratios, p95/p99, memory, and per-replica differences.

**Good verification error messages tell users enough to know their next step without oversharing about accounts or infrastructure.** When an identifier does not exist or a password mismatches, return a generic error and inspect non-textual differences too. When KDF, hash data, or secret manager errors occur, fail closed, report temporary service unavailability, and log scrubbed internal events. Combining sound error reporting with salted, properly costed password hashing, rate limiting, MFA, backup protection, and end-to-end login testing reduces both information leakage and operational incidents.
