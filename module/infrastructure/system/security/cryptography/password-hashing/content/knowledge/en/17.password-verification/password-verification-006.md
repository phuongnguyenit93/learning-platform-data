# Handling invalid hashes

During password verification, not every failed outcome means **"the user entered the wrong password."** Sometimes the password is right, yet the *password verifier* in the database was truncated, uses an unsupported legacy algorithm, or carries parameters beyond safe bounds. Other times the system fails to read the record or hits a library error. If an application lumps these cases together carelessly, it can lock out legitimate users, open a downgrade path to weak hashing, or exhaust CPU/RAM trying to process corrupted data.

**Core principle:** distinguish causes **inside the system**, without revealing via API which accounts exist, which passwords are close, or which algorithm is stored. When a verifier is malformed or untrusted, **deny authentication safely (*fail closed*)**, log the incident with sanitized data, and route the user to an authorized recovery flow when needed.

The lesson **"Handling invalid hashes"** belongs to the **Password Verification** chapter, module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. The module focuses on storing/verifying passwords against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, salt usage, cost tuning, hash upgrades, and securing login flows. This lesson centers on **classifying verifier errors, safety checks before running KDFs, responses and recovery, and avoiding turning data errors into authentication vulnerabilities**.

## 1. What is an invalid hash?

At login, the system typically retrieves a *password verifier* record that may hold the algorithm, version, cost parameters, salt, and hash output, for example:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

The `<...>` fields are **illustrative placeholders**, not a real verifiable PHC string. A well-formed verifier lets the library reproduce the computation using the salt and cost originally used; the application **neither needs nor can reverse-decrypt** it to recover the original password.

In this lesson, **invalid hash** is a practical label for the state where a *verifier cannot be safely interpreted or used under authentication policy*. It is not synonymous with "the user entered a wrong password."

| State | What happens | Is it an invalid hash? | Primary handling |
| --- | --- | --- | --- |
| **Wrong password** | Verifier complete, algorithm supported, verify ran cleanly but did not match | **No** | Deny login; apply guessing controls |
| **Right password** | Valid verifier and check matched | No | Proceed to MFA/session checks; evaluate rehash |
| **Empty, truncated, or syntax-broken record** | Structure unparseable, missing salt/hash, or broken encoding | **Yes** | Do not guess structure, do not authenticate; log internal error |
| **Unsupported algorithm/version** | Parser reads the name, yet system lacks an allowed verifier | Unusable per policy | Fail closed; legacy/recovery workflow |
| **Abnormal parameters** | Cost, memory, iterations, or field lengths exceed limits | Disallowed to process | Reject **before calling** expensive KDF |
| **Missing pepper or secret manager error** | Record itself may be intact, yet server secret is unavailable | **Not necessarily**; dependency failure | Never skip pepper; treat as infrastructure error |
| **Database, HSM, or library failure** | Unable to complete reliable verification | Do not conclude hash is bad | Never issue session; monitor and handle system error |

One critical distinction: **a valid verifier with a wrong password is not a "corrupt hash."** Conversely, a library raising a parse error or unsupported-algorithm error **does not prove the user's password is wrong**.

## 2. Why must you never guess or auto-repair corrupted hashes?

Suppose a system stores Argon2id hashes, yet a database column size limit truncates the trailing end:

```text
Well-formed shape:
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>

Truncated / corrupted:
$argon2id$v=19$m=65536,t=3,p=1$<salt>$
```

If an application hits an error and **tries generating a new salt**, switching to `SHA-256(password)`, guessing missing salt characters, or shortening the hash, it cannot reconstruct the original verifier. Worse, a weak fallback branch can turn a formatting bug into an authentication bypass vulnerability.

Invariant principles:

1. **Never edit metadata to make a password "match."** Changing `argon2id` to `bcrypt` or altering `m,t,p` in a stored string does not produce a valid new hash.
2. **Never create a new verifier from an unverified password.** Rehash only after the password verifies accurately against the existing record, or after an owner-verified password reset flow.
3. **Never try random algorithms until one matches.** Use only **approved algorithm identifiers and legacy formats with clear provenance**.
4. **Never turn a library error into "login succeeded."** Exceptions must lead to denial or controlled failure, never reaching session issuance.
5. **Never overwrite a corrupted verifier with guessed data.** Preserve evidence for internal inspection per policy, restrict access, and recover properly.

## 3. Password verification chain with error checks

An authentication design should use explicit steps rather than calling one hash function and catching a single blanket exception.

```mermaid
flowchart TD
    A[Receive login request over TLS] --> B[Input controls, rate limit]
    B --> C[Read server-side credential]
    C --> D{Valid password verifier to process?}
    D -->|No, missing or corrupted| X[Fail closed, classify internal error]
    D -->|Yes| E[Parse and validate algorithm/version/cost]
    E --> F{Within allowlist and resource bounds?}
    F -->|No| X
    F -->|Yes| G[Verify with proper library and stored params]
    G --> H{Outcome?}
    H -->|Mismatch| J[Deny login, guessing controls]
    H -->|System error| X
    H -->|Match| K[Evaluate rehash if needed]
    K --> L[MFA, policy checks, and create session]
```

**Parsing and validating before calling the KDF** is vital: a verifier containing enormous costs can make a library call consume huge RAM/CPU. In multi-algorithm applications, dispatch to the right verification API per type rather than letting clients pass arbitrary `algorithm=...` flags.

### Data to validate

| Check category | Examples | Purpose |
| --- | --- | --- |
| Type and total size | ASCII/UTF-8 string matching schema, not abnormally long | Prevent parser from accepting huge or wrong-typed inputs |
| Algorithm identifier | `argon2id`, bcrypt variants, `pbkdf2-hmac-sha256` | Reject unapproved algorithms or downgrades |
| Version | `v=19` for Argon2id; library-supported bcrypt variants | Verify exact historical computation |
| Cost and resources | Argon2id `m,t,p`; bcrypt cost; scrypt `N,r,p`; PBKDF2 iterations | Block excessive CPU/RAM values |
| Salt and hash | Valid encoding syntax, length, and character set | Keep broken/missing bytes out of verification |
| Legacy data | Formats genuinely produced by the system previously | Maintain controlled compatibility |
| Password-to-bytes rules | UTF-8, normalization if applied under legacy policy | Avoid mutating input data and breaking verification |

**Never set new limits and silently lock out every legacy record outside them.** Inventory previously issued legacy configs, permit verifying valid ones that need upgrading, and plan recovery for configurations no longer safe or supportable. Even so, never execute unbounded costs just to "preserve compatibility."

## 4. Internal error classification, discreet external responses

A login API must not return messages like "this account stores broken bcrypt," "email exists but hash is invalid," or "algorithm too old." Such details let outsiders infer authentication records or account status.

| Illustrative internal code | Cause | Server behavior | User-facing response |
| --- | --- | --- | --- |
| `CREDENTIAL_MISMATCH` | Valid verifier, password does not match | Reject, record failed attempt per policy | Generic failed login message |
| `CREDENTIAL_RECORD_MISSING` | No password credential; account may use another method | Do not auto-create a password; handle per account model | Do not directly reveal account existence |
| `VERIFIER_MALFORMED` | Truncated string, bad encoding, or missing fields | Reject, alert on data issue, support recovery | Indicate authentication unavailable, point to recovery channel |
| `VERIFIER_UNSUPPORTED` | Algorithm or version disallowed | Reject, trigger legacy/recovery process | Do not disclose algorithm |
| `VERIFIER_COST_REJECTED` | Cost exceeds approved bounds | Reject **before KDF**, alert | Indicate authentication unavailable |
| `DEPENDENCY_UNAVAILABLE` | DB, pepper service, or HSM outage | Never bypass; raise operational error | Generic message suggesting retry later |
| `VERIFY_INTERNAL_ERROR` | Library fault or unexpected logic bug | Reject, measure blast radius, investigate | Generic message, never show stack trace |

These codes are **internal design examples**, not mandatory standards for every product. In a real system, response policies may use unified HTTP status codes or appropriate groupings, while preventing exploitable differences across body, headers, timing, and error messages.

Key point: **record distinctions server-side** so operations spot corrupted data, while **never falsely telling users their password is definitely wrong** if the system could not actually verify it.

## 5. Argon2id example: distinguishing mismatch from invalid verifier

The `argon2-cffi` library provides `PasswordHasher` and exception classes separating password mismatches from malformed or unverifiable verifier strings. This is safer than recomputing hashes and comparing strings manually.

### Illustrative Python code

```python
import re
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class VerifyStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    INVALID_VERIFIER = "invalid_verifier"


@dataclass(frozen=True)
class VerifyResult:
    status: VerifyStatus
    needs_rehash: bool = False


# Policy illustrates only a specific supported legacy set.
# In production: use standard format/parser and tested policy.
ARGON2ID_FORMAT = re.compile(
    r"\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,2}),p=([0-9]{1,2})"
    r"\$[A-Za-z0-9+/]{16,64}\$[A-Za-z0-9+/]{16,128}"
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB (64 MiB): example, not universal policy.
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def preflight_argon2id(saved: object) -> bool:
    if not isinstance(saved, str) or len(saved) > 512:
        return False
    match = ARGON2ID_FORMAT.fullmatch(saved)
    if match is None:
        return False

    m, t, p = map(int, match.groups())
    # Illustrative resource bounds; MUST be tuned for valid legacy data.
    return (
        16384 <= m <= 262144
        and 1 <= t <= 10
        and 1 <= p <= 4
        and m >= 8 * p
    )


def verify_password(password: str, saved: object) -> VerifyResult:
    if not preflight_argon2id(saved):
        return VerifyResult(VerifyStatus.INVALID_VERIFIER)

    try:
        hasher.verify(saved, password)
        return VerifyResult(
            VerifyStatus.MATCH,
            needs_rehash=hasher.check_needs_rehash(saved),
        )
    except VerifyMismatchError:
        # Verifier is structurally valid to check, yet password did not match.
        return VerifyResult(VerifyStatus.MISMATCH)
    except (InvalidHashError, VerificationError):
        # Covers format errors or library verification failures.
        return VerifyResult(VerifyStatus.INVALID_VERIFIER)


# Application-layer flow sketch:
# saved = credentials_repo.find_password_verifier(user_id)
# result = verify_password(password_input, saved)
# if result.status is VerifyStatus.MATCH:
#     if result.needs_rehash:
#         new_value = hasher.hash(password_input)  # fresh salt
#         credentials_repo.replace_if_unchanged(user_id, saved, new_value)
#     continue_with_mfa_and_session()
# else:
#     respond_with_generic_authentication_failure()
```

**Limitations to read carefully before applying:**

- The regex is an **experimental filter** for one assumed Argon2id shape, not a complete standard PHC parser. Do not copy it as a universal validator for all valid Argon2 verifiers. Prefer reputable library APIs/parsers plus **pre-computation resource checks**.
- The `m,t,p` bounds are **overload-protection examples**, not minimum or optimal production settings. Real policy must consider legacy data and per-instance resource limits.
- `VerifyMismatchError` must be caught **before** `VerificationError` because it is a specific verification-error subclass. Wrong passwords must be classified separately from corrupted records.
- `VerificationError` can reflect deeper causes a short snippet cannot diagnose alone; record sanitized internal library error codes and monitor rates. Never assume every exception of this class proves DB corruption.
- Unexpected errors like memory faults, dependency outages, or programming bugs must not be silently counted as wrong passwords. At the orchestration layer, catch/log the true error class, **never create a session**, and alert operations.
- This snippet does not handle missing accounts, passwordless accounts, rate limiting, lockouts, anti-enumeration dummy checks, or recovery policy; it illustrates only the **parse → verify → classify error** boundary.

For bcrypt, scrypt, or PBKDF2, the principles match while **exceptions, formats, and API names differ**. Bcrypt uses modular crypt strings and cost; scrypt uses `N,r,p`; PBKDF2 uses PRF and iterations. Never apply an Argon2id regex to other formats.

## 6. Malformed verifiers, wrong passwords, and missing accounts

These three states are easily conflated in code:

```text
A. user does not exist / has no password credential
B. user exists, verifier well-formed, but password is wrong
C. user exists, verifier broken or algorithm no longer supported
```

Applications must **keep these three cases distinct in internal monitoring**. Outwardly, however, responses must restrict **user enumeration**: never build an API letting outsiders distinguish existing accounts from non-existent ones via messages or obvious timing gaps.

### Do you need a dummy password hash?

One defensive technique uses a **precomputed, valid dummy verifier** with safe parameters to run a dummy verification on certain credential-less paths. The goal is narrowing large timing gaps between an account with a hash (running KDF) and a missing account (immediate return).

Understand the limits of this technique:

- The dummy verifier must be **pre-generated**, configured, and stored in a controlled environment; never compute an expensive new hash on every missing-account request just to simulate work.
- Apply **rate limiting and concurrency limits**; dummy verification also burns CPU/RAM and can be abused for Denial of Service.
- A dummy run does not guarantee **constant-time for the entire API**. Latency distributions still depend on DB, queues, caches, app code, network, and per-account algorithms/costs.
- When a verifier is malformed or dependencies are down, evaluate whether to run dummy work based on resources and threat model; never use a dummy check as grounds to issue a session.

Passkey-only or federated accounts may **legitimately have no password verifier by design**. Never treat every empty field as corrupted data or auto-generate a password to "fix" the state. Distinguish account types and supported authentication flows.

## 7. Protecting resources against verifiers with huge costs

A dangerous variant of an "invalid" hash is a syntactically plausible string requesting **excessive resources**. For example:

```text
$argon2id$v=19$m=999999999,t=99,p=32$<salt>$<hash>

pbkdf2-hmac-sha256:
  iterations = 10^12

scrypt:
  N = 2^30, r = 8, p = 16
```

These are **illustrative attack payloads**, not valid parameters an app should attempt to run. An abnormal record may come from a bad import, storage bug, or an attacker with write access. If the server runs the KDF before bounding cost, a login attempt can trigger **CPU/RAM exhaustion**.

Required controls:

1. **Restrict record format and length** before parsing, including string size and binary fields.
2. **Allowlist algorithms, versions, and PRFs** actually supported by the system, with explicit legacy policies.
3. **Validate integers and ranges** before multiplying or allocating: bound Argon2id `m,t,p`; bcrypt `cost`; scrypt `N,r,p`; PBKDF2 `iterations`; salt/hash lengths.
4. **Block values exceeding the resource budget** before calling the library; check for integer overflow when multiplying or sizing buffers.
5. **Limit concurrent verifications**, queues, timeouts, and rate limits for login/signup/reset; measure RAM, CPU, and error counts.
6. **Log anomalous data events** without exposing the verifier; when needed, verify which policy created the record and recover through authorized channels.

```mermaid
flowchart LR
    A[Verifier input from DB] --> B[Bound size/format]
    B --> C[Allowlist algorithm + version]
    C --> D[Bound cost and resources]
    D --> E{Valid?}
    E -->|No| F[Fail closed + log event]
    E -->|Yes| G[Call KDF/verify within budget]
```

Never treat a verifier sitting in the DB as proof it is **always trustworthy**. Even internal databases can contain corrupted rows, incompatible legacy records, or data produced by a privileged but buggy process.

## 8. Logging and monitoring: visibility without leaking secrets

Verifier errors are typically rarer than ordinary wrong passwords, so **never lump them into a "wrong password" counter and ignore them**. If a rollout leaves thousands of verifiers unparseable, operations must detect it quickly to prevent mass lockouts.

A safe security log entry might look like:

```json
{
  "event": "password_verify_failure",
  "reason": "verifier_malformed",
  "credential_record_id": "internal-id-with-access-control",
  "request_correlation_id": "opaque-correlation-id",
  "verifier_format_family": "argon2id",
  "service_version": "deployed-version",
  "outcome": "denied"
}
```

The strings above are **illustrative values**, not a mandatory log schema. Recording account/record IDs in telemetry must follow the system's access-control and personal-data policies.

**Never log** submitted passwords, intact salts and hashes, peppers, derived key bytes, password reset tokens, or full credential record dumps. Although salts and algorithm identifiers are not secrets, putting **raw verifiers** into telemetry expands the surface area for offline guessing if telemetry leaks.

| Metric/signal to observe | Purpose |
| --- | --- |
| Rate of `verifier_malformed` by deployment version | Detect parser bugs or truncated data |
| Rates of `unsupported_algorithm` and `cost_rejected` | Spot legacy records and abnormal data |
| Dependency/KMS/HSM errors | Separate infrastructure outages from corrupted data |
| Password mismatch, lockout, and reset rates | Track failed logins without mixing in data corruption |
| p50/p95/p99, CPU/RAM, concurrent verifications | Track load capacity and DoS risk |
| Credentials rehashed after successful verify | Monitor algorithm upgrade progress |

When errors spike, **investigate before bulk-"fixing"**: did one app version fail to understand a new format, did an import mis-encode data, or is storage genuinely corrupted? Finding the root cause dictates the right recovery path.

## 9. Recovering once a verifier is confirmed unusable

No magic algorithm can reconstruct a valid password hash from a string that lost its salt/hash or uses a scheme no longer verifiable. Safe options depend on the cause:

| Cause | Preferred remediation |
| --- | --- |
| **Rollout bug**, old node cannot parse new format | Restore compatibility: deploy read/verify support for the approved format across all nodes |
| **Backup/restore truncated data** | Evaluate restoring intact verifiers from a **trusted backup**, checking history and consistency before replacing data |
| **Legacy data whose algorithm can still verify safely** | Permit controlled legacy reads, verify cleanly, then rehash to current algorithm |
| **Irrecoverably corrupted verifier** | Require owner authentication via a **valid password reset flow**, creating a fresh verifier from a new password |
| **Pepper unreachable** | Restore secret manager/HSM or follow key-loss plan; **never drop the pepper** to force verification |
| **Suspected malicious tampering** | Isolate incident, audit DB permissions, audit logs, active sessions, and impact on accounts |

### Password reset differs from verification

An unverifiable verifier **does not grant password-reset authority** to whoever sent the login request. Reset workflows must prove ownership via an independent channel/factor and enforce:

- Sufficiently random, short-lived, single-use reset tokens or recovery proofs; verify ownership before replacing credentials.
- Never disclose whether an account exists solely via the reset-request endpoint's response.
- Upon reset completion, generate a **fresh salt** and password verifier using the current algorithm/cost.
- Apply appropriate session/token invalidation after password change, log security events, and notify the account owner per product policy.
- Never allow someone who merely triggers a broken verifier or knows a request ID to reset an account.

If restoring from backups, account for **credential rollback risk**: an old backup may hold the hash of a previously changed or compromised password. Never overwrite a record with an old backup copy without checking password-change events and account state. In many cases, requiring a password reset is safer than restoring historical hashes.

## 10. Upgrade hashes only after successful verification

A **valid hash with legacy cost** differs from an **invalid hash**. For instance, an account using old bcrypt cost or low-iteration PBKDF2 still has a complete, well-formed verifier permitted for migration verification. This is where **lazy rehashing** applies:

```text
saved = database.get_password_verifier(user_id)
result = verify_by_supported_legacy_or_current_algorithm(
    saved, password_input
)

if result == INVALID_OR_UNSUPPORTED:
    record_internal_error_without_secrets()
    return generic_auth_failure()

if result == PASSWORD_MISMATCH:
    record_rate_limit_event()
    return generic_auth_failure()

# Reach here only after the password has been verified correct.
if needs_rehash(saved):
    fresh = password_hasher.hash(password_input)  # new algorithm and salt
    database.update_if_unchanged(user_id, old=saved, new=fresh)

continue_mfa_and_establish_session()
```

This is **pseudocode**, not a complete API. Classification functions and libraries must be implemented appropriately for each algorithm. Conditional updating (*compare-and-swap*) prevents a stale request's rehash from overwriting a concurrent password change. If the conditional update fails due to contention, never unconditionally overwrite the credential; handle per session policy and re-verify if needed.

For truncated records or unsupported formats, there is no basis to confirm the password is right. **Never automatically rehash from the entered password just to "heal" corrupted data.**

### Multiple algorithms and identifier errors

| Verifier type | Strategy |
| --- | --- |
| Current Argon2id, valid format | Verify; if legacy cost, rehash on match |
| **Approved** legacy bcrypt/scrypt/PBKDF2 | Verify with exact stored algorithm and parameters, then migrate |
| Unknown identifier or disallowed algorithm | Fail closed, handle via legacy/recovery process |
| `"algorithm=none"` string or client forcing algorithm | Reject; never allow verification bypass |

Multi-instance systems should **deploy support for reading new formats before enabling writing new hashes**. An older node failing to parse a new verifier does not mean the hash is corrupted; it may simply reflect a software version mismatch.

## 11. Common misconceptions and implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching all exceptions and logging "wrong password" internally | Masks data corruption and infrastructure outages | Classify mismatch, malformed, unsupported, dependency |
| Falling back to `password == stored_hash` on verifier errors | Completely bypasses password hashing | **Fail closed**; never compare plaintext to hash |
| Trying single-round SHA-256 when parser fails | Security downgrade path | Allow only policy-approved algorithms |
| Generating a fresh salt and hash from entered password on every hash error | Unauthenticated callers can effectively reset passwords | Rehash only after successful verify or verified reset |
| Calling KDF before validating cost | Forced excessive RAM/CPU consumption | Bound `m,t,p`, `N,r,p`, bcrypt cost, iterations |
| Logging full verifiers, passwords, or peppers for debugging | Leaks data enabling offline attacks or server secrets | Log minimal error codes/metadata with access controls |
| Returning "email exists but hash is broken" | Account state leakage | Keep public responses generic; put details in telemetry |
| Blocking all legacy hashes outside current cost | Locks out valid users | Allow vetted legacy reads, rehash on match |
| Rewriting `$2a$` to `$2b$` or editing Argon2 versions | Breaks compatibility or produces wrong calculations | Verify with vetted libraries; never edit labels ad hoc |
| Treating a pepper service outage as "corrupted hashes" | Misdiagnoses outage and risks bypassing protection | Handle dependency outage while enforcing pepper usage |
| Restoring from backup without checking password-change history | Rolls back rotated/revoked credentials | Check audit history; prefer reset over blind restore |
| Benchmarking only a single verify call | Misses DoS, queuing, and concurrency issues | Test concurrency, SLOs, workers, and memory limits |

## 12. Real-world scenarios

### Scenario A — Truncated database column

After a migration, the column storing Argon2id PHC strings is too narrow. Several records lose their trailing hash bytes. Logins fail even with the right password.

**Handling:** do not guess salts and do not rehash directly from submitted passwords. Fix the schema truncation bug, evaluate trusted backups and credential history, and provide a verified reset flow for unrecoverable records.

### Scenario B — Legacy record outside current allowlist

A new system writes only Argon2id, yet some accounts still hold legacy bcrypt. A developer suggests swapping the bcrypt prefix to Argon2id so the new parser accepts it.

**Handling:** never rewrite prefixes. If old bcrypt remains permitted under migration policy, verify using the bcrypt library and rehash once the password matches. If the old variant is unsafe or unverifiable, route to valid account recovery.

### Scenario C — Enormous cost in a record

A record specifies Argon2id with abnormal `m` or PBKDF2 with massive iterations. Verification could demand resources far above limits.

**Handling:** the parser checks types, cost bounds, and sizes **before** allocating or invoking the KDF. Fail closed, investigate the data origin, and look for signs of unauthorized modification.

### Scenario D — Passkey-only account

A valid user record has no password verifier. The password login API treats the empty field as a "corrupted hash."

**Handling:** separate **having no password login method** from **corrupted credential data**. Do not assign a password; guide users toward supported authentication methods while limiting account-state disclosure.

### Scenario E — Pepper becomes unreachable

The application uses a server-side pepper, and the secret manager goes down. Someone proposes temporarily skipping the pepper to restore logins.

**Handling:** never skip a secret used to create the verifier—the computation changes and weakens the design. Resolve the outage, rely on proper key redundancy/recovery plans, and do not assume all hashes are corrupted.

### Scenario F — Information leaked through error messages

An endpoint returns "wrong password" for existing accounts and "invalid hash" for accounts with corrupted records, including the algorithm identifier in the response.

**Handling:** unify public error verbosity so responses never reveal credential structure. Log specific error codes in access-controlled monitoring, watch timing risks, and protect the endpoint with rate limiting.

### Scenario G — Error appears on only one node

Node A updated to support a new Argon2id verifier format while Node B still runs an older library version. Logins succeed intermittently.

**Handling:** inspect software compatibility and rollout state rather than editing the database. Ensure all nodes can parse/verify the new format before turning on creation of new verifiers, and correlate errors by service version.

## 13. Implementation and testing checklist

| Question | Expected result |
| --- | --- |
| Does the system distinguish password mismatch from invalid verifier? | Dedicated internal codes and test cases exist |
| Are empty/null verifiers interpreted by account auth methods? | Yes; passkey-only accounts not confused with corrupt data |
| Does the parser bound size and enforce an approved algorithm allowlist? | Yes, checked prior to calling KDF |
| Are version, cost, salt/hash encoding, and lengths validated? | Yes; overload-inducing values rejected |
| When a verifier has syntax errors, does the system fail closed? | No bypass, no fast-hash fallback, no session created |
| Is the client prevented from specifying algorithm or cost? | Verification relies strictly on server-managed data |
| Are system faults separated from data faults? | DB, KMS/HSM, and library errors monitored separately |
| Does the API avoid leaking accounts/algorithms via errors or obvious timing? | Generic responses, enumeration tests, and online limits exist |
| Do logs scrub passwords, verifiers, salts/hashes, and peppers? | Only minimal needed metadata logged; telemetry access controlled |
| Is there a recovery process when a hash truly cannot verify? | Authenticated reset, backup checks, and credential history |
| Does rehashing run only after successful verification? | Yes; fresh salt/cost, conditional update |
| Is multi-node compatibility verified before rollout? | All nodes verify new formats before creating new hashes |
| Are hashing loads measured and bounded? | Track CPU/RAM, worker pools, rate limits, p95/p99, OOMs |

### Suggested functional test suite

```text
1. Valid Argon2id verifier + right password   -> MATCH
2. Valid Argon2id verifier + wrong password   -> MISMATCH
3. Truncated verifier / missing salt          -> INVALID_VERIFIER
4. Unsupported identifier                     -> DENIED; no fallback
5. Cost exceeding policy                      -> DENIED before KDF
6. Library/DB unavailable                     -> DENIED; distinct internal error
7. Valid legacy verifier + right password     -> MATCH; schedule rehash
8. Corrupted verifier + any password          -> DO NOT rehash
9. Rehash racing with password change         -> DO NOT overwrite new password
10. Non-existent / passkey-only user          -> DO NOT create credential from request
```

## 14. Key takeaways

- **Wrong password differs from invalid hash.** Mismatch is a normal outcome of valid verification; malformed, unsupported, over-cost, and dependency failures must be classified separately.
- **Corrupted hashes must fail closed.** Never guess salts, change algorithm identifiers, edit costs, fall back to weak hashes, or permit login when parsing fails.
- **Validate structure and resource limits before calling KDFs.** Argon2id, scrypt, bcrypt, and PBKDF2 all have parameters that can be misconfigured or abused.
- **Keep external responses discreet; keep internal errors observable.** Prevent user enumeration, log safe error codes, and never log passwords or full verifiers.
- **Rehash only after successful verification.** Truly unusable verifiers require fixing compatibility or an authorized recovery/password-reset flow.
- **Protect availability and credential lifecycle.** Limit concurrent verifications, handle KMS/DB outages, test multi-node rollouts, and prevent credential rollbacks from stale backups.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): storing password verifiers, salts, work factors, rehashing, and migration.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): generic login responses, error handling, preventing user enumeration, and securing auth flows.
- [argon2-cffi — PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html): `verify`, `check_needs_rehash`, and verification exceptions.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 versions, parameter layout, and memory requirements.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt `N, r, p` parameters and memory cost.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2, PRFs, iterations, and salt.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): authentication requirements, verifier management, and login lifecycle.
