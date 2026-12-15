# Reuse rules in password policy

## 1. What is reuse and why is a policy needed?

**Password reuse** is the practice of reusing a previously used password, or using the same password across multiple accounts/services. Within the **Password Policy** chapter of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, this lesson focuses on how to detect and handle reuse **without storing plaintext passwords** and without turning password history into an easily exploitable data store.

The overall goal of the module is to master storing and verifying passwords against **offline guessing**, distinguishing password hashing from general-purpose encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salts, computation cost, hash upgrades, and protecting sign-in flows. Reuse rules add a **password lifecycle policy** layer: even a securely stored password poses risk if it was previously exposed or shared across multiple sites.

Examples:

- A user had an old password `Demo-phrase-2025!`, changed to `Demo-phrase-2026!`, and later wants to revert to `Demo-phrase-2025!`. If the organization's policy disallows reusing the **last 5 passwords**, the system needs to determine whether the new password **matches a historical verifier**.
- A user picks the same password for personal email and a work account. If the email service suffers a breach, attackers can try that username/password pair against other apps (*credential stuffing*). **The work application's server has no right to read passwords at the email service**, so cross-service uniqueness cannot be proved from internal history alone.
- Hashing the same password twice with random salts produces **different verifier strings**. Therefore, checking `new_hash == old_hash` is not a reliable reuse check.

> **Core principle:** To check whether a new password matches an old password, use the **password KDF's verify API on stored historical hashes** with the candidate password, rather than storing plaintext, omitting salts, or hashing anew and comparing strings.

### Learning outcomes

After this lesson, you can:

1. Distinguish **same-account reuse**, **cross-account/cross-service reuse**, and **passwords present in breached corpora**.
2. Explain why salted password hashes cannot be compared directly to determine whether two passwords are equal.
3. Design a bounded **password history**, storing complete verifiers with algorithm/salt/cost and verifying with the appropriate KDF.
4. Integrate reuse rules into **password change**, **password reset**, **account creation**, and credential incident handling.
5. Identify trade-offs across history depth, data security, KDF latency, Unicode, legacy bcrypt, concurrent transactions, and locked accounts.
6. Implement and test a policy preventing reuse of old passwords while protecting error messages, auditing, and privacy.

## 2. Three concepts often conflated into one

| Concept | Example | What data can verify it? | Appropriate conclusion |
| --- | --- | --- | --- |
| **Current reuse** | User changes password to the **exact current password** | Account's current password verifier | Can reject and ask for a different choice |
| **Same-account historical reuse** | Candidate password matches a previously used password | Retained previous password verifiers per policy | Can reject within the scope of retained history |
| **Cross-service/account reuse** | Banking password matches email password | Cannot be universally checked using only one service's DB | Encourage using a password manager and a unique password per service |
| **Breached password** | Password appears in a public data leak | Breached-password corpus / blocklist via privacy-preserving lookup | Should block when choosing new passwords |
| **Pattern-similar passwords** | `P@ss-2025` then `P@ss-2026` | Requires additional info; cannot be reliably inferred from salted verifiers | Avoid solutions relying on plaintext storage or harmful heuristics |

**Password history** solves **one part of the reuse problem**: it can prove a candidate matches a password retained in history, but **cannot prove** a candidate was never used before if older records passed retention, or was never used at another service.

Similarly, checking whether a password appears in a breached list only shows **whether that password appeared in the queried dataset**. A password absent from the corpus may still have leaked elsewhere, been reused on another site, or be too guessable.

## 3. What goals should a good reuse rule achieve?

A useful policy must **reduce risk** without pushing users toward worse behavior—such as choosing short passwords, appending trailing digits, or writing passwords on paper due to constant forced changes.

### 3.1. Security objectives

- Prevent users from **changing back to the current or recently used passwords**, where required by policy/threat model.
- When a password is likely compromised, require a **genuinely different new password** that is not on the breached-password blocklist.
- Prevent bypassing policy through **rapid back-and-forth changes** in a short window, without building senseless forced-rotation schedules.
- Ensure historical data is **no easier to guess offline than current password hashes** due to storage design.
- Never expose old passwords, history positions, or account existence via public interfaces.

### 3.2. What should not be treated as a mandatory rule?

There is no single history count `N` or rotation period that fits every product. An example where an organization keeps **5 previous passwords** is an **illustrative policy parameter**; choosing 5, 10, another number, or no password history must be based on threat model, organizational requirements, data protection cost, and UX.

In particular, **do not force users to change passwords on a fixed schedule without evidence of compromise**, unless a specific binding constraint genuinely applies. Modern authentication guidance prioritizes sufficiently long passwords/passphrases, breached-password blocklists, login protections, and **changing passwords upon signs of compromise**, rather than scheduled rotation that drives predictable variations.

### 3.3. Password history does not mean password rotation

**History rule:** "When a user **already needs to change** a password, the new password must not match recent ones per policy."

**Periodic rotation:** "Passwords must be changed every 30/60/90 days regardless of risk."

These are **two independent decisions**. You can maintain password history to protect post-incident resets **without** forcing scheduled password changes. Never infer that having history requires periodic rotation.

## 4. Why must two password hashes not be compared as strings?

Suppose two hashes are generated from the same password `example-passphrase` using Argon2id:

```text
Password A: "example-passphrase"
salt_A:      random_bytes_A
hash_A:      Argon2id(password_A, salt_A, m/t/p)

Password B: "example-passphrase"
salt_B:      random_bytes_B
hash_B:      Argon2id(password_B, salt_B, m/t/p)

salt_A != salt_B  =>  hash_A normally != hash_B
```

This is a **desired** property of salting. If two accounts share a password or a user happens to set an identical password again, hashes generated with distinct salts will normally **have different strings**. Seeing two different `$argon2id$...` strings does not prove the passwords differ.

**The right way to check:**

1. Take the **candidate password entered by the user** during an authorized change/reset operation.
2. Read the current password verifier and retained historical verifiers (if policy keeps history).
3. For **each verifier**, invoke the matching password KDF library's `verify(stored_hash, candidate)`; the library parses the salt and parameters embedded in the verifier.
4. If **any** verification succeeds, the candidate **reuses a previously used password** within the checked history window.
5. If there is no match and other checks pass, generate a **new password hash with a fresh random salt**, and update the DB under a controlled transaction.

Never convert an old hash into a new hash simply by editing round counts, modifying `m/t/p`, swapping prefixes, or "re-hashing the hash". To create a new password's verifier, hash the **candidate password** under current policy. To check against an old password, use **verification with the old parameters**.

### 4.1. Examples of differing historical formats

| Stored verifier | Metadata to read | How to verify candidate | Notes |
| --- | --- | --- | --- |
| Argon2id PHC string | Version, `m` (KiB), `t`, `p`, salt, digest | Argon2id `verify` API | Do not apply new costs to old hashes |
| bcrypt `$2b$...` | Prefix, cost, salt, digest | `bcrypt.checkpw` with historically accurate input bytes | Legacy **72-byte** limit; requires testing |
| scrypt | `N`, `r`, `p`, salt, derived key, format encoding | Matching scrypt library verifier | `N` and `log2(N)` are two different representations |
| PBKDF2-HMAC-SHA-256 | PRF, iterations, salt, derived key | Derive with exact stored params and compare via constant-time primitive | Do not use new default iterations to verify old records |

For histories mixing multiple algorithms, maintain an **approved legacy verifier registry**; do not guess algorithms solely from string length or try fast hashes sequentially. When encountering corrupted or unsupported verifiers, do not silently treat them as "not reused" and bypass the rule; define fail-closed, support, or recovery handling.

## 5. What should be stored in password history?

If an organization chooses to retain history, **the storage unit is the securely hashed verifier**, never plaintext or Base64-encoded passwords. A straightforward design looks like:

```text
users
  id
  password_hash              <-- current verifier
  credential_version
  password_changed_at

password_history
  user_id
  sequence_no
  encoded_verifier           <-- previous verifier, including salt/cost/algorithm
  superseded_at
  policy_version
```

### 5.1. Illustrative SQL schema

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMP NOT NULL
);

CREATE TABLE password_history (
    user_id BIGINT NOT NULL,
    sequence_no BIGINT NOT NULL,
    encoded_verifier TEXT NOT NULL,
    superseded_at TIMESTAMP NOT NULL,
    policy_version VARCHAR(64) NOT NULL,
    PRIMARY KEY (user_id, sequence_no),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

This is a **reference schema**, not a ready-to-run migration. Timestamp types, foreign keys, indexes, transaction isolation, encryption at rest, and retention mechanisms vary across databases. An application may choose a separate history table or another structure, but must retain **algorithm, salt, cost, and digest** sufficient for verification.

### 5.2. History lifecycle management rules

- The **current record** is always checked alongside history; checking only 5 older records while skipping the current verifier lets a user submit their active password as the "new password".
- If `HISTORY_LIMIT = 5` is chosen, document clearly whether that means **5 old verifiers plus 1 current verifier** or 5 total, avoiding *off-by-one* bugs.
- Upon a successful change, move the old verifier into history, store the new verifier as current, and **prune excess history** under the same transactional rules.
- Do not retain all old passwords **indefinitely** when policy only requires a bounded count or retention window.
- Every historical verifier is sensitive data: it can be stolen and guessed offline. Even though retired on this system, the password may **still be reused elsewhere by the user**.
- Protect history with least-privilege read access, encryption at rest where appropriate, explicit backup/retention policies, access auditing, and never print verifiers in logs.
- Never provide an endpoint allowing users or admins to view **lists of old passwords**; only report that a candidate fails policy.

**Critical trade-off:** storing many historical verifiers increases the cryptographic material attackers gain if the DB leaks. **Anti-reuse policies must balance verification benefits against storage exposure and operational cost**, rather than assuming "keeping more hashes is always safer".

### 5.3. History may contain legacy KDFs/costs

An account may currently use strong Argon2id while its history still holds low-cost bcrypt or low-iteration PBKDF2. Even though no longer used for login, those records **remain an offline guessing surface** if the DB is copied.

When designing retention, assess the weakness of older verifiers. **Never edit costs in the hash string** to "upgrade" them; rehashing an old password requires knowing the old password, which the system should not retain. If safe upgrading is impossible, consider limiting retention duration or requiring recovery per policy instead of arbitrarily expanding history.

## 6. Password change workflow with reuse checks

The core rule is checking reuse when **the application receives a candidate new password** through an authenticated/authorized flow. Never design a public endpoint asking "has user X ever used this password?" as it leaks password history or turns into a candidate-testing oracle for attackers.

```mermaid
flowchart TD
    A["User requests password change"] --> B["Verify change authority: session/re-auth/MFA or reset token"]
    B --> C{"Authorized to change?"}
    C -- "No" --> D["Reject safely, audit without password"]
    C -- "Yes" --> E["Check length and breached-password blocklist"]
    E --> F{"Candidate passes general policy?"}
    F -- "No" --> G["Ask for another password; do not consume reset token yet"]
    F -- "Yes" --> H["Read current verifier + history + credential_version"]
    H --> I["Verify candidate against each stored verifier"]
    I --> J{"Candidate matches any verifier?"}
    J -- "Yes" --> K["Reject reuse with generic message"]
    J -- "No" --> L["Compute new hash: current KDF + fresh salt"]
    L --> M["Transaction/CAS: recheck version, update current/history, consume reset token, write outbox"]
    M --> N{"Commit succeeded?"}
    N -- "No" --> O["Reload and re-evaluate, never overwrite blindly"]
    N -- "Yes" --> P["Execute committed session/outbox intents"]
    P --> Q["Notify of change and audit post-commit state accurately"]
```

The diagram depicts logic; in production, **consuming the reset token, replacing current hash, updating history, and recording session revocation/notification intents** require clear transactional boundaries and recovery rules. Never treat sending an email as proof that the DB committed the password change.

### 6.1. Differences between password change and password reset

**Authenticated password change:** the user typically has an active session; depending on policy, they may need to enter the current password or complete reauthentication/MFA before changing. Check reuse on the **new password**, and never send the current password to external services for "checking".

**Forgot-password reset:** the user may not remember the old password; they prove authority via a **single-use, short-TTL reset token, recovery channel, and risk controls**. Once reset authority is verified, the new password must still pass general policy and password history. If rejected for reuse, the reset token **should not be consumed** before a successful change—while still enforcing expiration and attempt limits against abuse.

**Compromise incident:** when signs indicate password compromise, force a change to a different password and block breached-corpus passwords per policy. A matching historical hash does not prove the old password was absent from newer leaks; **do not weaken policy just because a user "cannot remember another password"**.

### 6.2. Preventing rapid cycling to "flush history"

If history retains only 5 entries, someone might change their password 6 times to cycle back to a very old password. Consider:

- Rate-limiting abnormal bursts of **credential changes** per flow/account to prevent abuse.
- Detecting rapid cycling and evaluating risk, without permanently locking victims due to third-party requests.
- Documenting retention policy and controlled overrides if special requirements exist.
- Most importantly: encouraging **unique, strong, manager-backed passwords** instead of building predictable forced-change cycles.

No algorithm can prove "this password was never used during the account's lifetime" if the system **does not retain full history**, and retaining unbounded history is rarely optimal.

## 7. Python practice: checking reuse with Argon2id verifiers

Illustrative example for accounts whose current/history records are all **Argon2id PHC strings**, using `argon2-cffi`. For legacy bcrypt/PBKDF2/scrypt records, use **dedicated tested verifiers**, never Argon2id's `PasswordHasher.verify`.

```bash
pip install argon2-cffi
```

```python
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# LEARNING configuration; benchmark to determine production costs.
NEW_HASHER = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)
HISTORY_LIMIT = 5  # Maximum 5 prior verifiers, excluding current.


class PasswordHistoryUnavailable(Exception):
    """Missing/corrupted/unsupported history: must not silently pass."""


@dataclass(frozen=True)
class PasswordState:
    current_hash: str
    previous_hashes: tuple[str, ...]
    credential_version: int


def candidate_matches_stored_argon2id(candidate: str, encoded: str) -> bool:
    # Assumes storage layer has bounded format, version, m/t/p, and
    # verifier length to prevent KDF DoS from malformed metadata.
    if not isinstance(encoded, str) or not encoded.startswith("$argon2id$"):
        raise PasswordHistoryUnavailable("unsupported_verifier")
    try:
        return bool(NEW_HASHER.verify(encoded, candidate))
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Never turn a corrupted hash into "no match" and allow through.
        # Never log raw verifiers or candidates.
        raise PasswordHistoryUnavailable("invalid_verifier") from None


def is_reused_password(candidate: str, state: PasswordState) -> bool:
    if not isinstance(candidate, str):
        raise TypeError("Candidate must be a string")
    if len(state.previous_hashes) > HISTORY_LIMIT:
        raise PasswordHistoryUnavailable("history_over_limit")

    # Include current first, then historical verifiers.
    all_hashes = (state.current_hash, *state.previous_hashes)
    for encoded in all_hashes:
        if candidate_matches_stored_argon2id(candidate, encoded):
            return True
    return False


def prepare_new_verifier(candidate: str, state: PasswordState) -> str:
    # Blocklist/length/other policy checks happen earlier.
    if is_reused_password(candidate, state):
        raise ValueError("password_reuse_denied")
    # Library generates a fresh salt; never reuse a historical verifier's salt.
    return NEW_HASHER.hash(candidate)
```

**What is demonstrated?** For an in-memory candidate, the library's `verify` API can check whether it matches **any** stored verifier, even when those verifiers have different salts and costs, provided they are supported Argon2id records.

**What is not yet implemented?** This example lacks a DB, transactions, change-authority checks, rate limiting, full metadata validation, breached-password policy, MFA/session management, and an audit pipeline. **Do not expose this snippet as a public API**, and do not treat it as proof of checking legacy bcrypt/PBKDF2/scrypt hashes.

### 7.1. Purely local testing with dummy passwords

```python
current = NEW_HASHER.hash("demo-current-only-not-real")
old1 = NEW_HASHER.hash("demo-history-one-not-real")
old2 = NEW_HASHER.hash("demo-history-two-not-real")

state = PasswordState(
    current_hash=current,
    previous_hashes=(old1, old2),
    credential_version=7,
)

assert is_reused_password("demo-current-only-not-real", state)
assert is_reused_password("demo-history-one-not-real", state)
assert is_reused_password("demo-history-two-not-real", state)
assert not is_reused_password("completely-new-demo-only", state)

prepared = prepare_new_verifier("completely-new-demo-only", state)
assert prepared.startswith("$argon2id$")
assert candidate_matches_stored_argon2id("completely-new-demo-only", prepared)
```

In practice, tests must use **dummy** passwords and never print real hashes or user passwords to consoles/logs. Generating multiple hashes intentionally consumes CPU/RAM—another reason to **cap how many verifiers are checked per request**.

### 7.2. Performance: checking multiple verifiers is resource-intensive

With 5 old entries plus the current one, a single password change request may run up to **6 KDF verifications**, plus 1 more KDF to compute the new hash. Assuming an **illustrative time** of 80 ms per verify in a test environment:

```text
1 current verifier + 5 historical verifiers = 6 verification calls
6 × 80 ms = 480 ms for verification alone, EXCLUDING new hash creation,
DB work, blocklist checks, session handling, and queueing.
```

This is an illustrative calculation, **not a universal benchmark**. With Argon2id, per-task memory matters as much as time; with varying bcrypt costs or PBKDF2 iterations, per-record verify latency also varies. Use **bounded concurrency, quotas, and metadata cost limits** so unauthenticated callers cannot turn the endpoint into a CPU/RAM burn vector.

Some libraries provide history-matching helpers; if used, verify their **security contract** and legacy compatibility rather than assuming every library implements them safely.

## 8. Concurrent transactions and history consistency

Suppose two password change requests run concurrently:

1. A reads the current password hash and history at `credential_version=7`.
2. B also reads `version=7`; B succeeds and writes `version=8`.
3. A checks reuse against the **stale snapshot**, then overwrites with a different password.

If A writes regardless of version, history may lose the record B just created and A may **bypass the reuse policy** with respect to B's newly set password.

### 8.1. Snapshot verification with conditional update

One way to structure this:

1. Verify change/reset authority **before** reading history.
2. Read `current_hash`, `previous_hashes`, `credential_version`, and required policy data at a consistent snapshot.
3. Run KDF verifications **outside long-lived DB lock transactions** if architecture permits, and compute the new hash.
4. Start the transaction; **lock the account row or use CAS** on `credential_version`; if the version changed, **roll back**, reload history, and re-run the reuse check from scratch.
5. In the **same transaction**, push the old hash into history, update current, increment version, prune excess history, mark the reset token consumed if applicable, and record any required outbox intent.
6. Commit; only after commit report "password changed successfully" and send notifications.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Auth service
    participant DB as Database
    U->>A: Change/reset password
    Note over A: Verify change authority first
    A->>DB: Read current, history, version = 7
    DB-->>A: Snapshot at version 7
    Note over A: Verify candidate against history; compute new hash
    A->>DB: Transaction: check version = 7
    alt Version unchanged
        DB-->>A: Version valid
        A->>DB: Save old hash to history + new hash + version 8
        A->>DB: Consume reset token/outbox per policy, commit
        DB-->>A: Commit OK
        A-->>U: Password changed successfully
    else Version changed
        DB-->>A: Conflict, no commit
        Note over A: Reload and re-check; never overwrite blindly
        A-->>U: Retry safely / new request
    end
```

### 8.2. Transaction pseudocode

```text
candidate_hash = prepare_new_verifier(new_password, snapshot)

BEGIN TRANSACTION
  SELECT credential_version, password_hash
  FROM users
  WHERE id = :user_id
  FOR UPDATE;

  if credential_version != snapshot.credential_version:
      ROLLBACK; reload_and_revalidate_history()

  INSERT INTO password_history(
      user_id, sequence_no, encoded_verifier, superseded_at, policy_version
  ) VALUES (
      :user_id, :next_seq, :old_current_hash, :now, :policy_version
  );

  UPDATE users
  SET password_hash = :candidate_hash,
      credential_version = credential_version + 1,
      password_changed_at = :now
  WHERE id = :user_id;

  DELETE old_history_rows_beyond_limit_for_user;
  CONSUME_RESET_TOKEN_IF_RESET_FLOW;
  ENQUEUE_SESSION_REVOCATION_AND_SECURITY_NOTIFICATION_IF_REQUIRED;
COMMIT
```

This is **pseudocode**, not runnable SQL: how atomic commits across history and tokens are guaranteed depends on the technology stack. If the session store is external to the DB, use an **outbox/reconciliation** mechanism and do not claim "all sessions revoked" until completion.

**Do not rely on an unlocked/unversioned `SELECT` followed by `UPDATE` for concurrency safety.** At the same time, avoid holding DB locks across multiple memory/time-heavy Argon2id verifications whenever possible; snapshot + optimistic concurrency provides a clean balance.

## 9. Cross-service reuse: boundaries that must not be crossed

### 9.1. Why cannot an application know passwords on other services?

In a proper design, each service holds only its own password verifiers generated with unique salts. Two services **have no legitimate reason to share customer plaintext passwords or password lists** to check reuse. A provider cannot "query a user's password at Gmail or their bank" without access rights and data agreements—attempting to do so would breach security.

More effective ways to reduce cross-service reuse:

- Encourage **password managers** to generate a unique random password for each service.
- Encourage **passkeys** or phishing-resistant authentication where feasible.
- Block **passwords present in breached corpora** via disclosure-minimizing lookups, without sending plaintext passwords to third parties.
- Support MFA, rate limiting, and credential-stuffing detection to limit impact when passwords leak elsewhere.

### 9.2. Do not build a "shared fast-hash index" to detect duplicates

A harmful idea is storing:

```text
account_A -> SHA256(password)
account_B -> SHA256(password)
```

or using a single static salt across all accounts and comparing hashes. That creates **linkable password fingerprints** across users and enables rapid offline candidate guessing if the data leaks. Direct SHA-1/SHA-256 **is not safe password storage**; **never create an unkeyed fast-fingerprint column to enforce reuse policy**.

#### Keyed HMAC fingerprints — an advanced trade-off, not a default

An organization might occasionally consider a **server-side secret-keyed** HMAC index for equality checks without repeating many KDF calls. This carries substantial risks and limits:

1. If **both the DB and HMAC key leak**, attackers can test candidate passwords **very rapidly**, negating KDF benefits if the fingerprint sits alongside verifiers.
2. Stable fingerprints can link identical passwords **across multiple accounts**, creating newly sensitive correlation data.
3. Key rotation, history pruning, data deletion, and access separation complicate operations.
4. Such fingerprints must **never replace a password KDF** for storing or verifying passwords.
5. Adoption is only appropriate after a **dedicated security review**, key management isolated from the DB, a clear threat model, and formal risk acceptance.

**Baseline recommendation for same-account history:** keep protected KDF verifiers, cap the retained count, and use the **verify API**. Never choose a fast HMAC shortcut just to save a few verifications while ignoring breach consequences.

### 9.3. Breached-password lookup vs. password history

**Breached-password lookup** queries a corpus of previously leaked password hashes. In a model like HIBP Pwned Passwords, the app computes SHA-1 **locally**, sends only the **first 5 hex characters**, and compares the **remaining 35 characters** locally against the returned list. This is **querying a public dataset**, not storing password verifiers.

- Password history: checks whether a **candidate matches a password previously used on the same account** within retained history.
- Breached-password lookup: checks whether a **candidate appears in a breached-password corpus**.
- Both outcomes differ; a password previously used on this account **might not be in the corpus**, and a password in the corpus **might never have been used on this account**.

Never send plaintext passwords, full SHA-1 digests, or historical verifiers to an external service for comparison.

## 10. Legacy scenarios, Unicode, and cross-library behavior differences

### 10.1. bcrypt and the 72-byte limit

Many historical bcrypt implementations process only the **first 72 bytes** of a password, while some newer libraries reject longer inputs. Consequently, two passphrases differing after byte 72 may have been treated as identical by legacy bcrypt.

Suppose two Unicode strings share their first 72 bytes but have different suffixes. If the old verifier was created under **72-byte truncation**, `checkpw` on older vs. newer library versions can produce different results. Reuse checks must follow the **actual legacy semantics used when the verifier was created**, without silently truncating bytes or altering strings in the new runtime to "patch" compatibility.

If migration risks unverifiable history due to input limits, prepare a controlled **support/testing/recovery plan**. For new apps, suitable Argon2id configurations generally handle long passphrases cleanly. Never "solve" this by truncating all new passwords to 72 bytes.

### 10.2. Unicode, whitespace, and byte representation

Examples:

```text
"mat khau"     differs from "mat khau "
"Password"     differs from "password"
two visually identical strings can have different Unicode bytes
```

Reuse rules generally check **the exact secret under the chosen input contract**. If the system stores/verifies raw UTF-8 bytes, do not implicitly call `trim()`, `lower()`, strip diacritics, or apply new normalization solely during history checks.

If the organization has a defined, tested Unicode normalization policy, apply it **consistently** across verifier creation, login verification, change/reset, and reuse checks. Changing rules mid-stream can lock users out or create ambiguity about what counts as "the same password".

### 10.3. Rejecting passwords "too similar" to an old password

Some policies want to forbid `MauKhau2025!` → `MauKhau2026!`. **Edit distance between two plaintexts cannot be computed** when the server stores only salted verifiers, unless the user supplies the old password in an appropriate verified flow.

Do not store plaintext passwords, recoverable passwords, or plaintext traces across history just to enforce "must differ by more than one character". Pattern-based alteration rules can also nudge users toward **predictable** passwords without adding real security. Prefer exact password history checks, breached blocklists, and guidance toward passphrases/password managers.

## 11. Interaction with account lockout, rate limiting, and reset tokens

Reuse policies can multiply KDF calls, so related endpoints require protection:

| Issue | Risk | Defense |
| --- | --- | --- |
| Automated password change bursts | Each request may verify 5–6 verifiers consuming CPU/RAM | Verify authorization first, rate limit, bound KDF concurrency |
| Many accounts with deep history | Higher latency, RAM, and SLO impact | Cap `HISTORY_LIMIT`, benchmark p95/p99 |
| History with abnormal cost | Corrupted/tampered metadata causes DoS | Parser and cost bounds before verifying |
| Attacker spamming reset requests | Spam, lockouts, or token exhaustion | Cooldowns, rate limits, single-use/TTL, auditing |
| Distinct "password already used" error on public forms | Leaks password history details | Check reuse only after change/reset authority is proven |
| DB/history read errors | Bypassing policy when data is unavailable | Fail closed or recover per policy; never treat failed history reads as empty |
| Two concurrent password changes | Lost history or bypassing newly set password | Transactions, version/CAS, and re-validation on conflict |

**Do not lock an account solely because of repeated failed password change attempts** if unauthenticated callers can trigger them. Instead, distinguish unauthenticated requests from authorized flows, apply reasonable quotas and risk signals, and prevent account enumeration.

### 11.1. How to respond when a password matches history?

A helpful user-facing message can say:

```text
Your new password does not meet policy because it was used recently.
Please choose a different, unique, and sufficiently long password.

You can use a password manager to generate and store a new password.
```

This message is only appropriate inside an **authorized change/reset flow**. Never reveal "matches password used 3 months ago" or display part of an old password. Never expose an API letting arbitrary callers probe whether a string was ever used on someone else's account.

### 11.2. Auditing and security notifications

Audit logs may contain:

```text
event_type   = auth.password.change_denied
reason_code  = reuse_policy
account_ref  = internal_authorized_reference
flow_id      = server_generated_flow_id
policy_ver   = password-policy-vN
```

**Never log:** candidate/old passwords, encoded verifiers, salts, peppers, HMAC fingerprints, full SHA-1 lookups, raw reset tokens, or cookies. Only when a password change actually commits should the system emit `auth.credentials.changed`, execute session revocation policy, and send a **post-commit alert**—never notify "password changed" when a request was only rejected for reuse.

## 12. End-to-end testing of reuse rules

### 12.1. Functional tests

| Scenario | Expected result | Critical invariant |
| --- | --- | --- |
| New password matches **current** | Rejected | Current hash/history unchanged |
| New password matches **most recent** old entry | Rejected | No history added/lost on rejected request |
| New password matches **oldest entry within limit** | Rejected | No off-by-one error on `HISTORY_LIMIT` |
| New password differs from current and all history | Proceeds to remaining policies, may commit | Fresh salt generated and history updated atomically |
| Password matches entry **past retention** | May not be detected via history | Do not claim "never used in account history" |
| New password in breached corpus | Rejected per blocklist policy | Absence from history is not sufficient |
| Mixed legacy bcrypt/Argon2id/PBKDF2 | Registry verifies each format properly | Do not rewrite costs or skip legacy records |
| Corrupted/unsupported historical verifier | Safe error handling, no silent pass | Do not treat corrupted hash as "no match" |
| Unicode or whitespace candidate | Matched per byte/normalization contract | No implicit trimming/casefolding |
| Legacy bcrypt with long password | Matches verified legacy behavior | No arbitrary new truncation or mass lockouts |
| Valid reset token, reused candidate | Prompt to re-enter, preserves TTL and quota | Token **not consumed** before commit |
| Two concurrent change requests | Only valid versioned change commits | No lost history, no bypassing newer version |
| DB failure before commit | Do not report change success | Current/history/token state stays consistent |
| Session/email service error after commit | Outbox/reconciliation per policy | Does not corrupt DB result or log passwords |
| Unauthenticated API probes reuse check | Rejected for lack of auth, no result leaked | Does not become an oracle for others' passwords |
| 100 concurrent password change requests | Bounded by quotas/concurrency | No RAM/CPU exhaustion or lost updates |

### 12.2. Testing ordered history

With `HISTORY_LIMIT=3` (illustrative assumption), set passwords sequentially:

```text
P1 -> P2 -> P3 -> P4

Current: P4
Retained history: P3, P2, P1
Disallowed choices: P4, P3, P2, P1
```

If successfully changed again to `P5`, history becomes `P4, P3, P2` and `P1` drops out of retention. The system **no longer has historical evidence** that P1 was used. If P1 is a breached password, the **breached-password blocklist** can still independently reject it.

This example checks for off-by-one bugs, not a policy prescribing "must retain exactly 3 entries".

### 12.3. Resource safety and privacy tests

- Simulate an abnormally deep history, huge Argon2id `m`, unapproved bcrypt cost, or absurd PBKDF2 iterations; must reject **before** running expensive KDFs.
- Test multiple pods/nodes changing the same account's password simultaneously; snapshot/version checks must yield **one consistent history**.
- Test breached-password provider outages: never treat service errors as "password absent from corpus".
- Inspect audit logs, access logs, APM, queues/DLQs, test fixtures, and notification emails; none may contain plaintext passwords, encoded historical verifiers, or reset tokens.
- Measure **p50/p95/p99**, CPU/RAM, and KDF verify counts per password change; set quotas and history bounds from real environment measurements.
- Test recovery for users who forgot old passwords, passkey/SSO users, and policy rollback compatibility.

## 13. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Two different hashes mean two different passwords." | Random salts produce distinct hashes even for identical passwords; call `verify` against old verifiers. |
| "Store plaintext copies of old passwords to check reuse." | Never store plaintext history; store bounded KDF verifiers if needed. |
| "Compute SHA-256 of every password and compare—it's fast and safe." | Fast hashes act as offline-guessable fingerprints and never replace password KDFs. |
| "Storing keyed `HMAC(password)` removes all risk." | Leaking DB + key allows rapid offline guessing; also introduces cross-account linkage risks. |
| "Password history automatically catches cross-service reuse." | No cross-service access or proof exists; use unique passwords/password managers. |
| "Having history means passwords must rotate every 90 days." | False; reuse rules are separate from unwarranted periodic rotation. |
| "Keeping all old verifiers forever is safer." | Expands the offline-guessable surface and storage/verification cost. |
| "Check only the 5 historical entries, skip current." | Must check **current too**, or users can submit their active password. |
| "Skip corrupted verifiers since the user probably didn't reuse them." | False; data errors are not mismatches. Fail closed or recover per policy. |
| "Upgrade historical cost by editing numbers in the hash string." | False; new hashes require the corresponding password and a fresh salt. |
| "bcrypt always compares every byte of long passphrases." | Legacy behavior caps at 72 bytes; verify per library version. |
| "Not matching history means the password is safe." | Still need breached blocklists, length controls, MFA, and anti-guessing. |
| "Rejected password changes should still burn the reset token." | Usually do not consume tokens before commit; still enforce TTL/quotas. |
| "Reading history once is enough—no CAS needed." | Concurrent operations can overwrite updates and bypass recent history. |
| "Showing which old password matched helps UX." | Leaks password history behavior; return generic messages in verified flows. |
| "CAPTCHA and rate limiting suffice against reuse." | They slow online bots; they do not replace history rules or MFA/passkeys. |

## 14. Case exercises and solutions

### Exercise 1 — Two distinct salted hashes

**Prompt:** The same password is hashed twice with Argon2id using different random salts, yielding two distinct PHC strings. Can we conclude the passwords differ?

**Solution:** **No.** Different salts produce different digests; you must verify the **user-supplied plaintext candidate** against the old PHC record. Never compare new and old hashes using `==`.

### Exercise 2 — Defining HISTORY_LIMIT

**Prompt:** Policy says "do not reuse the previous 5 passwords". The DB stores 5 old verifiers. The app checks only those 5 old entries and lets a user submit their active password. What is the bug?

**Solution:** Missing the **current verifier**. Check current **plus 5 historical entries**, or clarify policy if 5 total includes current. Test both the current password and the oldest in-scope entry.

### Exercise 3 — Cross-service reuse

**Prompt:** A product wants to check if a new password matches the customer's personal email password and plans to ask for their email password. Should it?

**Solution:** **No.** Applications must never collect passwords for external services. Encourage password managers for unique passwords, MFA/passkeys, and disclosure-minimizing breached-password blocklists.

### Exercise 4 — SHA-256 column for speed

**Prompt:** To avoid 6 Argon2id verifications, a team stores `sha256(candidate_password)` in a column for every user. What are the risks?

**Solution:** It creates a **fast, unsalted fingerprint** vulnerable to offline guessing and cross-account password correlation if the DB leaks. Never use it as a verifier or default reuse index; benchmark and bound history, quotas, and KDF concurrency instead of trading away security.

### Exercise 5 — Forced periodic rotation

**Prompt:** A team claims having password history requires forcing monthly password changes. Is that true?

**Solution:** No. **History** governs choices during a change; **rotation** is a separate decision. Do not force arbitrary periodic changes without evidence of compromise or specific mandates, as doing so encourages predictable patterns.

### Exercise 6 — Historical bcrypt hashes

**Prompt:** Current hashes are Argon2id, while history holds legacy bcrypt. Developers pass everything to `argon2.verify` and treat bcrypt errors as "no match". What happens?

**Solution:** It can **silently bypass reuse** for older passwords. Maintain a verifier registry matching each algorithm/format, check versions and 72-byte legacy behavior; handle unsupported records safely instead of treating errors as mismatches.

### Exercise 7 — Concurrent password changes

**Prompt:** Two password change requests read the same current hash and update current/history tables. One overwrites the other. How do you fix it?

**Solution:** Read a versioned snapshot, verify outside long transactions if appropriate, and update current/history/version **atomically** via locks or CAS. If version changed, roll back and re-evaluate fresh history rather than overwriting blindly.

### Exercise 8 — Reset rejected due to reuse

**Prompt:** A user opens a valid reset link and enters a password present in history. The system rejects it yet marks the token consumed. Is that right?

**Solution:** Unreasonable in most designs. Consume the reset token only when the **password change commits successfully** in the transaction; let the user retry within TTL and attempt quotas when a candidate fails policy. Protect tokens from intentional brute-forcing.

### Exercise 9 — History check latency

**Prompt:** With 1 current verifier and 5 old verifiers averaging 80 ms each in an illustrative measurement, roughly how long does sequential verification take?

**Solution:** `(1 + 5) × 80 ms = 480 ms`, **excluding** computing the new hash, blocklists, DB I/O, and MFA. This is an illustrative estimate only; benchmark p95/p99, CPU/RAM, and concurrency limits on real infrastructure.

### Exercise 10 — Scope of history evidence

**Prompt:** Policy keeps 3 prior hashes; after `P1→P2→P3→P4→P5`, `P1` is pruned from the DB. Can the system report "`P1` was never used"?

**Solution:** No. It can only state **not found within retained history**. That is not proof `P1` was never used or never breached. Breached-password blocklists, length policies, and MFA remain independent layers.

### Exercise 11 — Password history after a DB breach

**Prompt:** An account now uses high-cost Argon2id, while history holds low-iteration PBKDF2 and low-cost bcrypt. Since history is not used for login, can it stay untouched forever?

**Solution:** Not as a default. If stolen, old verifiers **can still be guessed offline** and those passwords may still be reused elsewhere. Enforce bounded retention, DB/backup protection, and policies to prune/migrate weak history; cost cannot be raised by editing metadata.

### Exercise 12 — Unicode and whitespace

**Prompt:** A new password has a trailing space; login stores/verifies raw bytes, but the history check calls `strip()`. What is wrong?

**Solution:** The two steps evaluate **two different strings**, skewing reuse checks and confusing users. Enforce one consistent password-handling contract; never implicitly trim, lowercase, or normalize unless policy specifies it across all flows.

## 15. Implementation checklist and completion criteria

- [ ] Clearly define reuse scope: **current**, number of prior verifiers, retention duration, and rationale.
- [ ] Do not confuse same-account reuse with cross-service reuse or breached-corpus checks.
- [ ] Never store plaintext, fast SHA-1/SHA-256, or Base64 passwords as history.
- [ ] History stores full **encoded verifiers** (algorithm, version, cost, salt, digest) with least-privilege access.
- [ ] Check candidates with **password KDF verify** per stored verifier, never by comparing old/new hash strings.
- [ ] Maintain a tested verifier registry for legacy Argon2id, bcrypt, scrypt, and PBKDF2; handle bcrypt's 72-byte limit properly.
- [ ] Missing/corrupted history or unsupported verifiers are **never treated as mismatches**.
- [ ] Bound history depth and KDF verification counts, validating `m/t/p`/iterations/cost, CPU/RAM, and concurrency.
- [ ] Balance historical storage exposure against anti-reuse value; enforce retention, deletion, and backup controls.
- [ ] Verify change/reset authority (session/re-auth/MFA/reset token), avoiding public endpoints that leak password history.
- [ ] On successful change/reset, update history/current/version/token/outbox transactionally or via approved recovery.
- [ ] Use **CAS/version rechecks** so concurrent password change requests cannot bypass recent history.
- [ ] Never consume reset tokens or report success when a candidate is rejected or a transaction fails.
- [ ] Run separate checks for breached passwords, length/guessability, password-manager support, and MFA/passkeys.
- [ ] Never enforce periodic rotation merely because password history exists, unless genuinely mandated.
- [ ] Handle Unicode/UTF-8 normalization consistently across login, history verification, change, and reset.
- [ ] Keep passwords, hashes, fingerprints, tokens, salts, and peppers out of logs, audits, metrics, exceptions, emails, and traces.
- [ ] Test reuse against current/oldest in-scope entries, legacy formats, history errors, concurrent updates, resets, provider outages, and high load.
- [ ] Measure p50/p95/p99 alongside CPU/RAM to avoid creating DoS vectors on password change/reset endpoints.

**Completion criteria:** You can explain why **reuse rules** are a password lifecycle policy rather than a hashing algorithm, use **salted verifiers to test candidates against historical passwords** without storing plaintext or fast fingerprints or forcing arbitrary rotation, and design current/history updates resilient to errors, online attacks, algorithm migrations, and concurrent transactions.

### References

- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): guidance on user-chosen passwords, blocklists, and changing upon signs of compromise.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): password changes, reauthentication, anti-enumeration, and session protection.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, bcrypt, scrypt, PBKDF2, salts, costs, peppers, and hash upgrades.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset tokens, single-use bounds, TTL, and safe password changes.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): defenses when passwords are reused or exposed at other services.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): `PasswordHasher.verify`, Argon2id configuration, salts, and costs.
- [Python bcrypt (pyca/bcrypt)](https://github.com/pyca/bcrypt): bcrypt version behavior and input limits.