# Exception Handling When Implementing Password Hashing and Authentication

## 1. Why Is Exception Handling Part of Password Security?

A login flow looks simple: look up the account, read the password hash, call the verify function, and return the result. Yet real software must also handle **password mismatches**, **corrupted verifiers**, **disallowed KDF parameters**, **database outages**, **resource exhaustion**, **hash upgrade failures**, **update conflicts**, and **session revocation errors**.

If an application catches everything with `except Exception: return True` or falls back to `SHA256(password)` when Argon2id fails, a technical fault becomes an **authentication bypass vulnerability**. Conversely, if the API returns "This account's hash is invalid" only for existing emails, it creates an **account enumeration channel**. And if both the exception and request body are logged, plaintext passwords leak into monitoring systems.

**Exception handling** in this context is the discipline of classifying, isolating, and responding to **errors arising during creation, storage, verification, and upgrading of password verifiers** so the system stays secure, observable, and recoverable.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, we distinguish password hashing from reversible encryption; protect hashes against offline guessing using Argon2id, bcrypt, scrypt, or PBKDF2 with salts and work factors; and protect login flows. Exception handling connects those measures to **correct behavior under failure**, not just on the happy path.

> **Three core principles:** **A wrong password is not an infrastructure failure**; **an infrastructure failure must never become a successful login**; **public responses and logs must never expose credentials or unauthorized account state**.

## 2. Distinguishing "Mismatch Result" from "Unable to Verify"

The most important rule is separating **authentication outcomes** from **operational failures**:

| Scenario | Nature | Issue session? | Handling direction |
| --- | --- | --- | --- |
| Password does not match valid verifier | **Normal** authentication outcome | **No** | Return generic login error; emit appropriate failure metric |
| Account not found | Identifier lookup result | **No** | Do not disclose existence; consider dummy verifier to reduce timing gap |
| Account disabled/locked | Access status check | **No** | Enforce status; avoid disclosing on public endpoints |
| Corrupted/unrecognized verifier | **Data integrity or compatibility error** | **No** | Alert operations; never try arbitrary weak schemes |
| KDF missing library, out of memory, or error | **Authentication processing failure** | **No** | Fail closed, monitor; handle service health |
| DB/secret manager unresponsive | **Infrastructure dependency failure** | **No** | Do not verify on guesswork; controlled retry where appropriate |
| Verified OK, but rehash save failed | **Data upgrade error** | Depends on policy and latest auth state | Do not overwrite credential; do not hide the incident |
| New password fails policy | **User-side validation error** | Do not create new credential | Return policy guidance without leaking the password |
| Reset token expired/used/invalid | **Unauthorized to perform reset** | Do not change password | Return generic token error with a path to request again |
| Conflict from two concurrent change/reset flows | **State already changed** | Do not use stale auth to write or issue sessions | CAS/transaction; require re-running as needed |

### A Wrong Password Is Not a Programmer-Triggered System Exception

Many libraries represent a *verification mismatch* using an exception, such as `VerifyMismatchError` in `argon2-cffi`. Even though the syntax is an exception, **the business meaning is still a normal user mismatch**. It must be classified separately from library or I/O errors.

Conversely, a password hash record with abnormal parameters or a `VerificationError` indicating the library could not complete verification **must never be silently treated as proof that the password was correct**.

## 3. Layered Model of Where Exceptions Can Occur

~~~mermaid
flowchart TD
    A["Client submits password over HTTPS"] --> B["Gateway: size, TLS, rate limit"]
    B --> C["Application: parsing, Unicode, validation"]
    C --> D["Credential lookup: DB/cache/state"]
    D --> E["Scheme parser: allowlist + cost bounds"]
    E --> F["Password KDF verify"]
    F --> G{"Result / error?"}
    G -->|"Password mismatch"| H["Public authentication rejection"]
    G -->|"Corrupted verifier / KDF error"| I["Fail closed + internal alert"]
    G -->|"Match"| J["Re-check account/version + MFA"]
    J --> K{"Fully authorized?"}
    K -->|"No"| H
    K -->|"Yes"| L["Controlled session issuance"]
    I --> M["No session issued; never log secrets"]
~~~

Errors must be handled at the **right layer**:

| Layer | Example errors | Who decides? |
| --- | --- | --- |
| Transport/API | Malformed JSON, oversized body, TLS/proxy failure | API boundary and gateway |
| Password policy | New password too short, denylist match, invalid Unicode | Shared policy validator |
| Credential repository | DB timeout, record not found, version conflict | Repository and transaction |
| Verifier parser | Unknown prefix, missing salt, cost outside allowlist | Credential codec / crypto adapter |
| KDF library | Mismatch, corrupted encoded hash, out of resources | Crypto adapter classifying library errors |
| Session/MFA | Missing MFA step, revoked token, state changed | Authentication orchestrator |
| HTTP response | 400/401/429/503 and safe messages | Public error mapper |
| Observability | Metrics, audit events, alerts, traces | Redacted logging/monitoring |

**Never let HTTP controllers catch raw library exceptions and directly assume "wrong password."** Use an adapter layer to map library exceptions into explicit internal error categories, and let the API layer expose only necessary information.

## 4. Classifying KDF Errors by Algorithm

Password hashing algorithms differ in exception names, input types, and library versions.

| Illustrative algorithm/library | Proper verify path | What can fail | How to interpret |
| --- | --- | --- | --- |
| **Argon2id – `argon2-cffi`** | `PasswordHasher.verify(encoded, password)` | `VerifyMismatchError`, `InvalidHashError`, `VerificationError` | Separate mismatch from corrupted hash or incomplete verify |
| **bcrypt – Python library** | `bcrypt.checkpw(password_bytes, stored_bytes)` | `ValueError`, `TypeError`, and version differences | Validate salt/hash format and byte limits; do not treat every `ValueError` as wrong password |
| **scrypt – `hashlib.scrypt`** | Derive key from input and stored params/salt, then compare | Invalid parameters, memory-limit errors, resource failure | Validate `N/r/p` before allocating RAM |
| **PBKDF2-HMAC – `hashlib.pbkdf2_hmac`** | Compute from stored PRF/iterations/salt and compare safely | Unsupported PRF, invalid iterations, corrupted input | Never drop to lower iteration counts |

**Note:** exception names and inheritance hierarchies can change across library/runtime versions. **Pin and verify the actual versions used** in your codebase; the illustrative snippets below use common `argon2-cffi` exceptions.

### Should You Catch `Exception`?

You can place an **outermost error boundary** to ensure "no authorization is granted on unexpected failures," but avoid `except Exception: pass` across every layer:

- In the **crypto adapter**, catch documented error types to preserve exact classification.
- At the **authentication boundary**, catch unexpected exceptions to return a safe response, **emit operational signals**, and issue no session.
- Never catch `BaseException` indiscriminately in Python, as it intercepts process shutdown signals like `KeyboardInterrupt` and `SystemExit`.
- Never log full input parameters or exception objects of unknown sensitivity.

An unexpected failure must leave behind internal evidence **sufficient for investigation without containing passwords**, rather than being silently swallowed.

## 5. Password Hash Format Is Also Input That Must Be Validated

A password verifier such as an Argon2id PHC string normally carries:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
~~~

It describes the algorithm, version, work factor, salt, and hash output. This is **not a plaintext password**. The library uses the stored parameters to verify older credentials.

However, if stored data is tampered with or the application reads a format from an untrusted source, extreme parameters like massive `m` can cause **RAM exhaustion**. Unusually long strings, bad characters, or unknown prefixes can also raise exceptions.

Enforce checks **before invoking the library**:

1. Enforce **size limits** on encoded hashes and salt/hash payloads.
2. Accept only **schemes/versions** on an explicit allowlist.
3. Validate cost ranges, including **upper bounds against DoS**, not just lower bounds.
4. Maintain separate policies for **legacy verification** and **new creation**.
5. Never "rescue" an unfamiliar hash by trying a battery of algorithms until one succeeds.
6. Never let client-supplied cost values in requests directly drive RAM/CPU allocation.

**Example:** Argon2id takes memory cost in KiB; scrypt uses `N/r/p`; bcrypt cost scales exponentially in time; PBKDF2 uses iteration counts. An out-of-bounds configuration requires **alerting and a controlled migration path**, never lowering cost and verifying under a different formula.

### Distinguish Verification Cost from Writer Cost

If current policy creates Argon2id hashes with `m=65536`, that **does not mean** verification may accept only `m=65536`. Older accounts may have been created with costs valid at that time. Still, accepting historical costs must remain inside a **governed allowlist**, with load caps and a migration deadline.

Never use **new** parameters directly to verify old hashes at login. The library must use the stored verifier's metadata, and cost increases happen **only after verification succeeds**.

## 6. Common Anti-Patterns: Fallbacks and Fail-Open

The following "solutions" are dangerous:

~~~python
# ANTI-PATTERN - DO NOT USE
try:
    password_ok = verify_argon2id(stored_hash, supplied)
except Exception:
    password_ok = True  # Verification failure turned into successful login!

# ANTI-PATTERN - DO NOT USE
try:
    password_ok = verify_argon2id(stored_hash, supplied)
except Exception:
    password_ok = sha256(supplied) == stored_hash  # Arbitrary fallback.
~~~

### Why Are Fallbacks Especially Dangerous?

- They can **open a downgrade path** from a strong scheme to a fast hash when data is malformed.
- Attackers may exploit an unusual hash format or parser error.
- They hide corrupted records, letting defects linger indefinitely.
- They change credential semantics: `SHA256(password)` is not the Argon2id verifier for that record.

A system with multiple legacy algorithms **can still be sound**, provided it uses **explicit scheme identifiers, an approved allowlist, per-format parsers, and a deprecation roadmap**. Never guess schemes by "trying every function" sequentially.

### What Does Fail Closed Mean?

When password verification cannot complete reliably:

1. **Issue no session, access token, or refresh token**.
2. Do not mark MFA complete or skip account-state checks.
3. Do not update `last_login_success`.
4. Emit a secret-free internal event so operators know an error occurred.
5. Return a public response that **does not leak account state**.

Failing closed **does not necessarily mean returning 401 for every fault**. A **system-wide** infrastructure outage can return 503 for controlled client retries; what must be avoided is returning **503 exclusively for real accounts with corrupted hashes** while non-existent accounts return 401, which creates an enumeration oracle.

## 7. Designing Internal Results vs. HTTP Responses

An internal layer can classify failures precisely without exposing all of those details in the public API.

| Internal result | Handling behavior | Suggested public response |
| --- | --- | --- |
| `INVALID_CREDENTIALS` | No session, wrong-login metric | **401** with the same generic login message |
| `UNKNOWN_IDENTIFIER` | No session, anti-enumeration | **401** identical to wrong password |
| `ACCOUNT_NOT_ALLOWED` | Enforce account state | Generic 401/challenge on public endpoints per policy |
| `INVALID_STORED_VERIFIER` | Deny access, high-priority alert; assist recovery | Never disclose hash/algorithm; consider matching public 401 login failure |
| `KDF_UNAVAILABLE` | Deny access, ops alert | **503** if global outage, with proper backoff/retry |
| `DB_UNAVAILABLE` | Cannot verify / issue session | **503** when independent of account |
| `RATE_LIMITED` | Do not run KDF, protect capacity | **429** where appropriate; ensure 429 behavior never confirms existence |
| `INVALID_REQUEST` | Unparseable/invalid structure | **400** with generic input message |
| `PASSWORD_POLICY_REJECTED` | Do not create new hash | **422/400** with approved policy codes |
| `CONCURRENT_CREDENTIAL_CHANGE` | Do not overwrite credential | For authenticated sessions, **409** or prompt to retry |

HTTP status codes are **illustrative design choices**, not rigid rules. Specifically, when a data error affects only **an existing account**, returning a distinct 500/503 leaks existence. Design response contracts alongside your threat model and customer support policies.

### Example Login Response

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"message":"Unable to sign in with the provided credentials."}
~~~

Never return:

~~~text
Email user@example.test exists, but its Argon2 hash is malformed.
Password is correct, but MFA is not configured on this account.
Account uses bcrypt cost 10; please contact an administrator.
~~~

Internal details may help operations, but **do not belong in responses to unauthenticated callers**.

## 8. Python Example: Classifying Argon2id Errors Without Failing Open

This example uses `argon2-cffi` and **in-memory** test data without network or real database calls. Config/cost thresholds are **illustrative only** and must be benchmarked and updated per current policies/standards.

Objectives demonstrated:

- `VerifyMismatchError` → **mismatch**.
- `InvalidHashError` or verifier outside allowlist → **record integrity error**.
- Non-mismatch `VerificationError` → **unable to complete verification**.
- Outer flow **never returns success** on errors.
- Never logs inputs, verifiers, or unvetted exception text.

~~~python
# Install: python -m pip install argon2-cffi
from dataclasses import dataclass
from enum import Enum
import re

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class AuthenticationError(Exception):
    """Internal error: not equivalent to password mismatch."""


class CredentialIntegrityError(AuthenticationError):
    """Stored verifier is corrupted or outside policy."""


class PasswordKdfUnavailable(AuthenticationError):
    """Password verification could not complete reliably."""


class LoginOutcome(Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    # UI must never infer account state directly from this enum.


@dataclass(frozen=True)
class Account:
    encoded_hash: str
    active: bool
    credential_version: int


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; benchmark before production.
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# Computed once at startup; never generate dummy hashes per request.
# All clients remain subject to rate limits and KDF concurrency caps.
DUMMY_PHC = hasher.hash("dummy-password-not-a-real-account")

PHC_PATTERN = re.compile(
    r"\$argon2id\$v=(\d+)\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)"
)


def check_stored_argon2id(phc: str) -> None:
    """Educational parser: intentionally accepts only one controlled PHC format."""
    if not isinstance(phc, str) or len(phc) > 512:
        raise CredentialIntegrityError("invalid-verifier-size")

    match = PHC_PATTERN.fullmatch(phc)
    if match is None:
        raise CredentialIntegrityError("invalid-verifier-format")

    version, memory, iterations, lanes = (
        int(item) for item in match.groups()[:4]
    )
    # Example allowlist, NOT a universal required parameter set.
    if (
        version != 19
        or not 8192 <= memory <= 262144
        or not 1 <= iterations <= 8
        or not 1 <= lanes <= 4
        or memory < 8 * lanes
    ):
        raise CredentialIntegrityError("verifier-cost-not-allowed")


def verify_for_login(
    account: Account | None,
    submitted_password: str,
) -> LoginOutcome:
    # Demo uses library default Unicode handling;
    # production must apply identical Unicode policy at creation and verify.
    if not isinstance(submitted_password, str):
        return LoginOutcome.REJECT
    try:
        if len(submitted_password.encode("utf-8")) > 4096:
            return LoginOutcome.REJECT
    except UnicodeError:
        return LoginOutcome.REJECT

    phc = DUMMY_PHC if account is None else account.encoded_hash
    check_stored_argon2id(phc)

    try:
        password_matches = bool(hasher.verify(phc, submitted_password))
    except VerifyMismatchError:
        password_matches = False
    except InvalidHashError as exc:
        raise CredentialIntegrityError(
            "library-rejected-verifier"
        ) from exc
    except VerificationError as exc:
        raise PasswordKdfUnavailable(
            "argon2-verification-failed"
        ) from exc

    if (
        account is None
        or not account.active
        or not password_matches
    ):
        return LoginOutcome.REJECT

    # No session yet: still re-check state/version, MFA,
    # and auth conditions before issuing tokens.
    return LoginOutcome.ACCEPT


def public_login_decision(
    account: Account | None, submitted_password: str
) -> LoginOutcome:
    try:
        return verify_for_login(account, submitted_password)
    except AuthenticationError:
        # Production: increment metric/alert by INTERNAL error class.
        # NEVER log password, phc, raw exception, or request body.
        # For per-account faults, response still hides existence.
        return LoginOutcome.REJECT


test_account = Account(
    encoded_hash=hasher.hash("demo-passphrase-rieng-biet"),
    active=True,
    credential_version=1,
)
assert public_login_decision(
    test_account, "demo-passphrase-rieng-biet"
) == LoginOutcome.ACCEPT
assert public_login_decision(
    test_account, "sai-mat-khau"
) == LoginOutcome.REJECT
assert public_login_decision(
    None, "demo-passphrase-rieng-biet"
) == LoginOutcome.REJECT
assert public_login_decision(
    Account("not-an-argon2id-hash", True, 1),
    "demo-passphrase-rieng-biet",
) == LoginOutcome.REJECT
~~~

### Mandatory Limitations to Understand in This Example

1. **No real rate limiter, DB, MFA, or session layer**; callers must enforce them before/after as appropriate.
2. `DUMMY_PHC` helps reduce certain timing gaps, but does not make the whole endpoint constant-time and still consumes CPU/RAM.
3. The PHC parser is intentionally narrow; production needs a **vetted codec** supporting all active versions, bounding decoded salt/hash byte lengths, and handling controlled transitions.
4. `LoginOutcome.ACCEPT` only means **the password factor matched** in this demo model. Never create a session before verifying account state/version and MFA.
5. `public_login_decision()` collapses internal errors into **public rejection**; production must emit secret-free metrics/alerts. System-wide KDF failures may warrant a **generic 503**, without turning single-account faults into an enumeration oracle.
6. Different libraries/versions can raise additional error types; at the outermost boundary, still **catch unexpected errors, fail closed, record, and investigate** so unhandled exceptions never become 200/sessions.

**Do not rely solely on a regex as your production password hash parser**; it illustrates **pre-allocation allowlisting** and does not guarantee handling every valid PHC string or edge-case byte layout.

## 9. Errors When Creating New Passwords

Registration, password change, and password reset differ from login because the server must **create a new verifier**. Typical steps:

~~~mermaid
flowchart TD
    A["New password input"] --> B["Validate type, byte size, Unicode policy"]
    B --> C["Check length and password denylist"]
    C --> D{"Meets policy?"}
    D -->|"No"| E["Reject: write no credential"]
    D -->|"Yes"| F["Argon2id/scrypt/bcrypt/PBKDF2 hash + fresh salt"]
    F --> G{"KDF succeeded?"}
    G -->|"No"| H["Processing error: write no partial data"]
    G -->|"Yes"| I["Transaction / CAS writes verifier and version"]
    I --> J{"Commit succeeded?"}
    J -->|"No"| K["Rollback/evaluate conflict; issue no new token"]
    J -->|"Yes"| L["Revoke sessions per policy / notify"]
~~~

Common failure categories:

| Where it occurs | Example error | Handling |
| --- | --- | --- |
| Request parsing | Non-string input, malformed JSON, oversized body | Appropriate 400/413, skip KDF |
| Unicode policy | Invalid surrogates, inconsistent normalization | Explicit validation, no silent byte mutation |
| Password denylist | Common or breached password | Reject per policy, store no verifier |
| Breached-password lookup service | Timeout, upstream error | Approved fail-safe policy; **never treat errors as "unbreached"** |
| `PasswordHasher.hash()` | `HashingError` or resource failure | Never store plaintext or empty hash; alert |
| Database insert/update | Unique constraint, deadlock, timeout | Separate conflicts from infra errors; transaction/rollback |
| Session/revocation update | Session store/cache error | Never claim all sessions were revoked when unconfirmed |

### Adapter Example for Hash Creation

~~~python
from argon2.exceptions import HashingError


class PasswordHashCreationError(Exception):
    pass


def create_argon2id_verifier(prepared_password: str, hasher) -> str:
    # Caller already validated policy/denylist and input bounds.
    try:
        return hasher.hash(prepared_password)
    except HashingError as exc:
        # Never expose password or str(exc) publicly or in logs.
        raise PasswordHashCreationError(
            "password-hash-operation-failed"
        ) from exc
~~~

This is only the **adapter**: the outer application must still catch unexpected resource or programming bugs, fail closed, and alert. There is no need to wrap every single line in `try/except` and swallow root causes.

## 10. Bcrypt, scrypt, and PBKDF2: Exceptions to Distinguish

### bcrypt

A common Python API is `bcrypt.checkpw(password_bytes, stored_hash_bytes)`. Depending on library version, invalid hashes or oversized passwords can make the library **raise `ValueError`**. Never infer that every `ValueError` means "wrong password":

~~~python
# Illustrative bcrypt adapter pseudocode; does not run without bcrypt installed.
def verify_bcrypt(password_bytes, encoded_hash, bcrypt_lib):
    if not valid_bcrypt_format_and_cost(encoded_hash):
        raise CredentialIntegrityError("invalid-bcrypt-format")
    try:
        return bool(bcrypt_lib.checkpw(password_bytes, encoded_hash))
    except (ValueError, TypeError) as exc:
        raise CredentialIntegrityError(
            "bcrypt-verifier-or-input-rejected"
        ) from exc
~~~

**Verify the byte limit of your specific library.** Many historical bcrypt implementations process only roughly the first **72 bytes**; newer releases **reject long inputs**. For legacy bcrypt, never "fix" exceptions by silently truncating or falling back to a fast hash. Apply deliberate Unicode/encoding policies and credential migration.

### scrypt

Python's `hashlib.scrypt()` and other libraries may reject invalid parameters or memory requests exceeding limits. `N`, `r`, and `p` must come from a **controlled verifier**, not unauthenticated client JSON. Enforce upper bounds prior to calling and bound KDF concurrency.

### PBKDF2

`hashlib.pbkdf2_hmac()` requires a PRF name, iteration count, salt, and output length. An unsupported PRF or invalid iteration count is a **configuration/data error**, not a password mismatch. Use `hmac.compare_digest()` to compare derived keys of validated length/format; never substitute single-pass SHA-256 for PBKDF2.

### Three General Conclusions

1. **Format/configuration errors** must be classified and monitored, never treated as "password matched."
2. **Never lower work factors** or switch algorithms when libraries are overloaded.
3. **Never log plaintext, full salt/hashes, or unvetted exception text**.

## 11. Exceptions from Unicode, Byte Encoding, and Input Validation

Unicode passwords may be NFC/NFD, contain Vietnamese diacritics, emojis, or multi-byte sequences. JavaScript clients, Python backends, and KDF libraries can measure length in different units:

| Unit | Example | Risk |
| --- | --- | --- |
| JavaScript `string.length` | Counts UTF-16 code units | Differs from Unicode code-point count for many emojis |
| Python `len(str)` | Counts code points | Differs from UTF-8 byte length or grapheme count |
| `len(password.encode("utf-8"))` | Counts UTF-8 bytes | Critical for resource caps and legacy bcrypt |
| Grapheme cluster | User-perceived character | One cluster can span multiple code points |

When handling exceptions:

- **Reject invalid input** per published policy; never use `errors="ignore"` or `errors="replace"` to "clean" passwords.
- Never silently `trim()`, `lower()`, strip accents, or apply NFKC unless explicitly specified by policy.
- If using NFC for new passwords, **creation and verification** must apply the same policy; legacy records may need separate versioning.
- Bound **sizes before and after** normalization; never silently truncate passwords before creating/verifying.
- Do not confuse **malformed input exceptions** with exceptions from stored hashes; they need different alerts and responses.

**Example:** `UnicodeEncodeError` from badly encoded client password input belongs to input validation. `InvalidHashError` on a stored Argon2id verifier belongs to **credential data integrity**, not something the user can fix by typing a shorter password.

## 12. DB and Repository: Distinguish "Record Absent" from "Unreadable"

An extremely dangerous mistake is:

~~~python
# ANTI-PATTERN - DO NOT USE
try:
    account = db.find_by_email(email)
except Exception:
    account = None  # DB timeout treated as non-existent account.
~~~

If subsequent code auto-creates an account, skips lock checks, or branches on "missing data," severe security flaws result.

Use explicit repository results:

| Repository status | Meaning | Handling |
| --- | --- | --- |
| `FOUND(record)` | Lookup succeeded, record present | Verify using stored scheme/policy |
| `NOT_FOUND` | Lookup succeeded, no record | Reject login per generic contract |
| `UNAVAILABLE` | Query error/timeout/exhausted pool | Deny access, generic 503 or safe failure policy |
| `INTEGRITY_ERROR` | Credential data missing/inconsistent | Deny access; alert, investigate, and recover |

**Never rely on stale caches to verify passwords** if credentials might have changed or accounts might have been disabled. If caching is used, enforce versioning/invalidation and consistency rules during dependency outages.

### Should DB Operations Retry Automatically?

Only for operations that are **safe or controlled-idempotent**, with timeouts, finite retry counts, and appropriate exponential backoff/jitter:

- **Read-only lookups** may do bounded retries provided they do not amplify load storms.
- **Password change/reset writes** must be protected by transactions, version predicates, or idempotency; never retry blindly after a timeout when commit status is unknown.
- **Reset emails** need an outbox/idempotency design to avoid sending multiple valid tokens unintentionally.

Never use retries to mask schema bugs or corrupted hashes: retrying an invalid verifier will not make its contents valid.

## 13. Post-Login Hash Upgrade Failures: Never Overwrite Newer Credentials

An application may verify an old bcrypt/PBKDF2/scrypt record, and after matching, **rehash with Argon2id** using current salt and cost.

Risk arises under concurrent flows:

~~~text
T0: Login reads verifier version 7 and verifies the old password.
T1: User resets password in another session, writing version 8.
T2: Login computes Argon2id from old password and overwrites blindly.
T3: The newly reset password is overwritten by the old credential.
~~~

**Solution:** use *compare-and-swap (CAS)* or transactions checking the observed credential version.

~~~sql
UPDATE accounts
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1
WHERE id = :user_id
  AND credential_version = :observed_version
  AND account_state = 'ACTIVE';
~~~

The application checks the **updated row count**:

- **1 row:** upgrade succeeded if transaction commits.
- **0 rows:** data changed or account no longer eligible; do not retry with stale data and **do not issue a session based solely on the earlier verification**.
- **DB error/timeout:** do not assume commit succeeded or failed; check authoritative state before proceeding.

### If Rehash Fails, Can Login Proceed?

This is a **conditional policy decision**:

- If the password verified and **credential state/version is confirmed unchanged**, some systems permit login, log the upgrade failure, and retry on a future login. One failed rehash write does not have to lock out users when policy allows.
- If policy **mandates** upgrading or the record is no longer on the allowlist, block login and direct to appropriate password reset.
- If the update failed due to a **concurrent change/reset**, never issue a session from the superseded old password.

**Distinguish convenience-upgrade errors from primary verification errors:** never allow login when KDF verification itself fails to complete. And never push plaintext passwords into background jobs just to rehash later.

## 14. Password Change/Reset: Transaction Boundaries and Session Revocation

Once the new password is accepted:

1. **Create a new verifier** via KDF with a fresh salt; check denylists beforehand.
2. Inside a transaction, update the hash and increment `credential_version` / `auth_version` per policy.
3. For resets, **consume the token matching purpose, TTL, and single-use**; never reset on invalid tokens.
4. Revoke old sessions/refresh tokens per policy. If the session store is separate from the DB, define transaction boundaries, revocation events, and validity windows explicitly.
5. Report success only once **mandatory** conditions finish, not merely upon scheduling a background job that could be dropped.

| Error | Safe action |
| --- | --- |
| Invalid/expired/consumed reset token | Do not alter hash, issue no session, notify token is unusable |
| New password fails policy/denylist | Leave credential unchanged, explain general rules |
| KDF hash creation fails | Store neither plaintext nor empty hash; return processing error |
| CAS no longer matches | Do not overwrite; require restarting from current state |
| DB commit uncertain after timeout | Do not retry non-idempotent mutations; reconcile state |
| Token/session revocation fails after change | Trigger designed compensation; never claim "logged out everywhere" if unconfirmed |
| Notification email fails after commit | Do not roll back the changed password over email failure; retry via safe outbox |

**Sending notification emails is a side effect**, distinct from mandatory authentication state transitions. Design controlled email retries that cannot **reuse reset tokens** or **restore old passwords**.

## 15. Rate Limiting and Resource Exhaustion: HTTP 429 Is Not Password Mismatch

Password KDFs are intentionally expensive to resist offline guessing; yet concurrent login bursts can overload servers.

Suppose Argon2id uses **64 MiB** of nominal memory per verification. With **20 concurrent verifications**, that portion alone is roughly:

\[
20 \times 64\ \text{MiB} = 1280\ \text{MiB}.
\]

That excludes runtime RAM, web workers, request bodies, and DB drivers. Therefore, enforce:

- **Pre-KDF rate limiting** by trusted IP, identifier, IP+identifier pair, and global service budget.
- **Bounded semaphore/worker pool** capping active KDFs.
- **Request size limits**, timeouts, and bounded queues.
- **Allowed cost ranges** for old and new hashes; reject extreme parameters.
- **Backpressure**: when over budget, return 429/503 per policy rather than running every request.

### Do Not Create Enumeration Channels via Throttling

If rate-limit counters are tracked only for existing identifiers, attackers can probe until they see which email triggers **429**. Build rate-limit keys from canonicalized identifiers **before DB lookup**, for both existing and non-existent accounts, using HMAC/cardinality caps as needed.

Never trust client-supplied `X-Forwarded-For` headers directly. Use gateways/proxies verifying trusted forwarded chains.

**429** reflects **too many requests**, not an incorrect password. Never count pre-KDF rate-limited requests as failed credential verifications or use them to lock victims out permanently.

## 16. Timing, Dummy Hashes, and Consistent Error Messages

Accounts without records may fail faster than real accounts running Argon2id. Even when UI messages match, **timing differences** can become an account enumeration vector.

One option is running a **dummy password verifier** so the non-existent-account branch still performs a KDF with matching cost:

~~~text
Existing account:
  lookup -> verify stored hash -> check status -> outcome

Non-existent account:
  lookup -> verify dummy hash -> generic rejection
~~~

However, dummy verifiers **do not guarantee whole-endpoint constant time**:

- Legacy hashes may have different costs than current Argon2id.
- DB/caches and account states follow different code paths.
- Corrupted-hash error paths may reject early in the parser.
- MFA and account-lock policies change timings or statuses.
- Every dummy verification still consumes RAM/CPU, creating a DoS surface without rate limits.

**Do not use `sleep(random_delay)` to hide everything.** Random jitter does not eliminate systematic differences when adversaries take many samples. Measure with authorized test accounts across status codes, bodies, headers, cookies, redirects, and server resources.

**Anti-enumeration is a security goal of error mapping**, not merely translating every exception into the same sentence.

## 17. Logging and Telemetry Must Never Leak Credentials

Depending on libraries and code, exceptions can carry messages, stack traces, or arguments containing sensitive inputs. Never write `logger.exception("login failed: %s", request.json)`.

| Appropriate to log | Never log |
| --- | --- |
| Event codes such as `AUTH_KDF_VERIFY_ERROR` | Plaintext or post-normalization passwords |
| Internal error class: mismatch, data integrity, KDF unavailable | Full request bodies, password bytes |
| Random request ID / correlation ID | Session cookies, access/refresh tokens |
| Policy version and **aggregate** algorithm/cost | Peppers, HMAC/KDF keys, raw reset tokens |
| DB/timeout errors and retry counts without payload | Full encoded verifiers or unvetted `str(exception)` |
| p50/p95/p99 KDF latency and queue wait | Email + password or user-linked password digests |
| Conflict/rehash failure/session revoke failure counts | URLs with reset tokens or Authorization headers |

### Safe Event Example

~~~json
{
  "event": "AUTH_CREDENTIAL_INTEGRITY_ERROR",
  "request_id": "demo-request-42",
  "component": "password_verifier",
  "failure_category": "unsupported_or_malformed_format",
  "policy_revision": "example-r3"
}
~~~

**Never log raw exception messages** unless certain they contain no verifiers, paths, SQL parameters, or plaintext. Redacted internal traces may be retained for investigation with appropriate access controls, retention limits, and scrubbing.

### Every Error Needs Two Observability Faces

- **For users:** safe messages revealing no account or credential details.
- **For operations:** error classes distinguishing "wrong password" from "corrupted hash" or "KDF/DB unavailable."

Never trade security for easier debugging by printing passwords; and never swallow exceptions so production failures go undetected.

## 18. HTTP APIs and UX During Exceptions

| Endpoint | Error to report | Appropriate experience |
| --- | --- | --- |
| **Login** | Wrong password or account disallowed | Unsuccessful login message, never confirm email existence |
| **Login** | General authentication service failure | Temporary unavailability message, retry/backoff |
| **Login** | Rate limited | Wait per guidance, no automated rapid retries |
| **Registration** | New password denylisted / violates policy | Explain password rules, never echo plaintext |
| **Password change** | Current password mismatch | Leave credential unchanged; may prompt re-verification |
| **Password change** | Credential version changed | Prompt to reload state/re-authenticate; do not overwrite |
| **Forgot password request** | Unknown/ineligible email | **Identical message** stating request was processed per policy |
| **Reset completion** | Invalid/expired/reused token | Leave password unchanged; invite requesting a new link |
| **Reset completion** | DB commit / session revocation failure | Never show false success; provide support/recovery path |

### Client-Side Retries

Never let a client auto-retry 10 times on a password-change request that may have committed before timing out. On login, aggressive retries also trigger rate limits and Argon2id load. Do:

- Show clear messages containing no sensitive data.
- Cap retries and apply backoff.
- Use idempotency keys **on side-effecting APIs** where appropriate by design, rather than treating keys as a universal fix for every operation.
- After timeouts on reset/change, verify state via a safe flow rather than reusing consumed tokens blindly.

## 19. Exception Testing Matrix

Tests must use only **synthetic accounts, passwords, and tokens** in authorized test environments. Never print real passwords into logs to inspect errors.

| Test case | How to trigger failure | Expected outcome |
| --- | --- | --- |
| Wrong password against valid verifier | Submit different test password | Rejected; no 500; no session issued |
| Non-existent account | Unused test username | Response hides existence; obeys rate limit |
| Truncated Argon2id PHC | Synthetic record missing salt/hash | Internal integrity error; rejected, no downgrade |
| Excessive KDF cost | Test record with `m` above allowlist | Parser blocks prior to excessive memory allocation |
| Unknown hash scheme | Unsupported prefix | Never guesses random other schemes |
| Argon2id library throws verify error | Mock/fault dependency error | No session; metric/alert emitted |
| New hash creation fails | Mock `HashingError` | Stores neither plaintext nor empty hash |
| Invalid UTF-8 password | Invalid test input | Safe validation, no silent repair |
| Password fails denylist | Common test password | Credential not updated |
| Denylist upstream timeout | Mock network timeout | Approved fail-safe policy, never treated as "no match" |
| DB read timeout | Mock repository unavailable | Never treated as `NOT_FOUND`, no session |
| Two concurrent password changes | Both read same version | At most one CAS wins; no blind overwrite |
| Login verifies during concurrent reset | Reset changes credential before session | No session issued from stale verification |
| Opportunistic rehash fails | Mock DB write error | Follows policy, checks latest version; no overwrite |
| Reset token replay | Resubmit used challenge | Password not changed a second time |
| Session store revoke fails | Mock cache/event failure | Never reports "logged out everywhere" prematurely |
| Rate-limit store disconnects | Mock Redis timeout | Degraded mode still protects KDF resources |
| Many concurrent requests | Bounded load test | Stays within KDF concurrency/memory budgets |
| Fault restricted to real account | Corrupted test hash record | Response never becomes an existence oracle |
| Exception carries canary secret string | Instrument mock exception | Logs/APM/responses leak no secret markers |

### Why Fault Injection Matters

Normal test paths rarely reproduce scenarios like "DB commit succeeded but HTTP timed out," "Redis disconnected mid-burst," or "rehash collided with reset." **Mock/fault-injection** tests should prove security invariants: **no access granted without complete verification, no plaintext persisted, no resurrection of superseded credentials**.

## 20. Unit Testing with `pytest`: Checking Mapping Against Fail-Open

The snippet below illustrates **test structure** for the adapter in Section 8; in a real repository, import modules, split fixtures, and configure tests appropriately. Not executed while authoring this document.

~~~python
# Illustrative; run in a pytest environment with dependencies installed.
def test_incorrect_password_does_not_authenticate():
    account = Account(
        encoded_hash=hasher.hash("demo-correct-password"),
        active=True,
        credential_version=1,
    )
    result = public_login_decision(account, "wrong-password")
    assert result is LoginOutcome.REJECT


def test_invalid_stored_hash_does_not_authenticate():
    account = Account(
        encoded_hash="invalid-hash",
        active=True,
        credential_version=1,
    )
    result = public_login_decision(account, "anything")
    assert result is LoginOutcome.REJECT


def test_missing_account_does_not_authenticate():
    result = public_login_decision(None, "anything")
    assert result is LoginOutcome.REJECT


def test_disabled_account_does_not_authenticate():
    account = Account(
        encoded_hash=hasher.hash("demo-correct-password"),
        active=False,
        credential_version=1,
    )
    assert public_login_decision(
        account, "demo-correct-password"
    ) is LoginOutcome.REJECT
~~~

These tests **do not yet prove endpoint timing safety or production readiness**. Also test real HTTP layers, fault injection across KDF/DB/session stores, rate limits, log redaction, concurrency, and multi-node behavior.

**Never log test passwords in CI just because they are synthetic**: logging request bodies in tests easily carries over into production. Use dedicated canary markers when verifying redaction inside controlled test environments.

## 21. Monitoring, On-Call, and Playbooks for Real Failures

Operations teams need to know **what kind of abnormal error is happening**:

| Signal | Possible interpretation | Action |
| --- | --- | --- |
| Mismatches rise, KDF healthy | Credential stuffing / mass mistyping | Check rate limits, bot/risk telemetry; never log passwords |
| `INVALID_STORED_VERIFIER` rises | Data corruption, migration/schema bug, or storage anomaly | Audit rollouts, datastore, and backups; protect affected accounts |
| KDF memory allocation errors rise | Work factor/concurrency exceeds budget, DoS, or misconfig | Lower concurrency, enable backpressure, inspect infrastructure |
| KDF unavailable across all accounts | Library/host/runtime failure | Fail closed, high-severity alert, safe rollback if applicable |
| Hash creation fails | Salt RNG, library, memory, config, or I/O error | Create no partial credentials; investigate failing component |
| CAS conflicts rise | Races among login rehash, change, reset, or retries | Check transactions, idempotency, and event ordering |
| Reset replays/expirations rise | Stale links, email scanners, bots, or UX issue | Check GET/POST behavior, TTL, rate limits, and replay handling |
| Session revocation failures | Cache/refresh store/outbox error | Remediate and assess stale-token validity window |
| 429 spikes | Distributed bots, overly tight rules, or outage | Analyze false positives and KDF capacity |

### When Corrupted Hashes Are Discovered

1. **Never overwrite or repair hash strings with guessed values**.
2. Scope impact by scheme, deployment time, data shard, and library version.
3. Inspect protected logs/audits and metrics; never ask users to send passwords to support.
4. If verification is impossible, route affected users to a **secure token-based password reset** and appropriate support workflow.
5. If tampering or exposure is suspected, trigger incident response, revoke sessions/tokens, and assess notification obligations.
6. Resume rollout only after creation/verification/rehash and rollback compatibility tests pass.

**Never return details like "your password hash is corrupted" to an unauthenticated caller.** Authenticated support workflows can guide recovery with role-appropriate details.

## 22. Checklist for Exception Handling in Password Hashing Applications

- [ ] Distinguish **verify mismatch**, **missing account**, **corrupted record**, **KDF/DB unavailable**, and **validation errors**.
- [ ] Ensure no path turns an exception into **login success** or session issuance.
- [ ] Never fall back arbitrarily from Argon2id/bcrypt/scrypt/PBKDF2 to raw SHA-256.
- [ ] Define a **scheme allowlist**, parser, and lower/upper KDF parameter bounds before allocating RAM/CPU.
- [ ] Every new password hash uses a unique salt, benchmarked work factor, and self-describing encoded format.
- [ ] Verify using trusted libraries; never compare passwords to hash strings with `==`.
- [ ] Enforce consistent Unicode/byte policies; check size before KDF and never truncate passwords.
- [ ] Catch specific exceptions in the crypto adapter; outer boundaries fail closed and alert on unexpected errors.
- [ ] Never treat DB timeouts as `NOT_FOUND`; never use stale cached account state to bypass lockouts.
- [ ] Return public responses that hide account state; evaluate HTTP status, body, headers, timing, and 429s.
- [ ] Rate limit **before KDF**, bound concurrent Argon2id/scrypt jobs, and apply backpressure under load.
- [ ] During password creation, upstream denylist failures must not implicitly mean "password is safe."
- [ ] Failed hash creation never persists plaintext or empty verifiers.
- [ ] Upgrade legacy hashes **after successful verification**, using CAS to avoid overwriting concurrent changes/resets.
- [ ] Login must re-verify credential version/account state before issuing a session.
- [ ] Reset tokens have TTL, single-use, and purpose; credential update and token consumption are atomic.
- [ ] Password change/reset revokes sessions/refresh tokens per policy; never claim full revocation if unconfirmed.
- [ ] Bound retries with backoff/idempotency for side effects; never blindly retry ambiguous commits.
- [ ] Never log plaintext, password bytes, encoded verifiers, peppers, reset/session tokens, or unvetted exceptions.
- [ ] Maintain metrics and alerts separating mismatches from integrity/infrastructure failures without leaking secrets.
- [ ] Test fail-open prevention, bad verifiers, malicious costs, KDF OOM, DB timeouts, concurrency, session revocation, log redaction, and multi-node behavior.
- [ ] Maintain playbooks for corrupted verifiers, migration errors, data breaches, auth outages, and account recovery.

## 23. Self-Check Questions

1. **Why isn't Argon2id `VerifyMismatchError` a system failure?** Because it represents a password verification mismatch, an expected authentication result.
2. **What must happen if the KDF library cannot complete verification?** Issue no session, fail closed, and emit safe operational signals.
3. **Why is `except Exception: return True` especially severe?** A technical fault allows requests to bypass authentication.
4. **Can you try SHA-256 to "salvage" a broken Argon2id verifier?** No. That is a weak fallback, changes scheme semantics, and opens a downgrade vector.
5. **Why validate `m/t/p` before verifying an Argon2id hash?** To cap RAM/CPU and prevent abnormal hash records from causing DoS.
6. **What is the difference between `NOT_FOUND` and `UNAVAILABLE`?** One succeeded in finding no record; the other could not query reliably.
7. **Why avoid returning 503 exclusively when one account's verifier is corrupted?** It can disclose account existence; public error contracts must avoid creating an oracle.
8. **Does getting rate-limited before the KDF mean the password verified wrong?** No. The password was not checked; 429 reflects quota exhaustion.
9. **If rehash fails after the password matches, must login always be blocked?** Policy-dependent; login may proceed if state/version are confirmed intact, but never issue a session from a superseded credential.
10. **Why is CAS necessary during rehash or password change?** So slow requests never overwrite credentials updated by concurrent resets or changes.
11. **If a reset DB commit may have succeeded when the client timed out, should the client blindly resend the exact request?** No; reconcile ambiguous commit states using idempotency and single-use tokens.
12. **Should full password hashes or exception messages be logged for debugging?** Not by default; classify via codes, request IDs, metrics, and sanitized data.
13. **Can a failing password KDF automatically lower cost so the server runs faster?** No. Use capacity planning, rate limiting, and concurrency limits instead of weakening verification.
14. **Do session store errors after reset relate to password hashing?** Yes, in the overall security flow: changing a hash does not automatically revoke old sessions; policy and revocation confirmation are required.

**Key takeaway:** safe **exception handling** in password hashing means **separating password mismatches from data/infrastructure errors**, **denying access whenever verification cannot complete**, avoiding weak-algorithm fallbacks, validating format/cost prior to KDF execution, using transactions/CAS for credential upgrades, preventing account-state leaks in responses, and keeping passwords/tokens out of logs. Argon2id, bcrypt, scrypt, and PBKDF2 deliver full value only when failure branches are designed, tested, and operated just as carefully.
