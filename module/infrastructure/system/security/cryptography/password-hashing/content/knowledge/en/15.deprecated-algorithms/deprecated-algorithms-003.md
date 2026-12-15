# Storing Passwords with SHA-256: Why Not to Do It and How to Upgrade Safely

## 1. The Problem: SHA-256 Is Good for Hashing, Not Sufficient for Password Hashing

**SHA-256** is a cryptographic hash function in the SHA-2 family that takes variable-length input and returns a **256-bit** output. It is widely used in protocols, data structures, and integrity checks. SHA-256 itself **is not a broken algorithm** nor banned for all uses.

However, storing passwords using the formula:

~~~text
password_hash = SHA256(password)
~~~

is a **deprecated password storage method, unsuitable for new systems**. The core weakness is not that "SHA-256 can be decrypted," but that **SHA-256 computes too quickly**: if hash data is copied, an attacker can test vast numbers of candidate passwords offline.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to store and verify passwords against offline guessing, distinguish **password hashing** from general cryptographic hashing and encryption, and know when to use Argon2id, bcrypt, scrypt, or PBKDF2.

> **Upfront takeaway:** Never use SHA-256 directly—even with a simple salt—as a password verifier. Use a **dedicated password KDF** with a random salt, benchmarked cost parameters, a password policy, and login protection mechanisms. If a legacy system already stores SHA-256, perform a **controlled compatibility verification and safe upgrade**, or require a password reset.

## 2. What Problem Does SHA-256 Solve vs. Password Hashing?

### General Cryptographic Hashing

SHA-256 features fast forward computation and targets security properties such as preimage resistance, second-preimage resistance, and collision resistance. A tiny change in input generally yields a substantially different digest.

Example:

~~~text
"hello" --> SHA-256 --> 256-bit digest
"Hello" --> SHA-256 --> different 256-bit digest
~~~

There is no "decrypt SHA-256" operation analogous to decrypting ciphertext with a key. Nevertheless, if someone **guesses the input message**, they can compute its SHA-256 digest and compare it against a known digest.

### Password Hashing

Passwords are usually chosen by humans. Many fall into a highly skewed candidate set: names, dates, keyboard walks, common words, or variations adding digits and punctuation. Password hashing must be designed assuming an attacker will **test high-probability candidates first**.

| Criterion | Standard SHA-256 | Password KDF like Argon2id |
| --- | --- | --- |
| Primary goal | Produce a fast, fixed-length cryptographic digest | Make each password guess resource-intensive |
| Typical input | Arbitrary messages or data | Passwords that may have low entropy |
| Speed | Designed to compute efficiently | Deliberately increases time and/or memory cost |
| Per-hash unique salt | Not built into a simple SHA-256 call | Password hashing libraries natively handle salts |
| Tunable cost | No dedicated work factor parameter | Tunable cost/memory/iteration parameters per algorithm |
| Suitable for direct password storage | **No** | **Yes**, when properly configured |

**A 256-bit output does not mean a password has 256 bits of entropy.** Password unpredictability comes from how the secret is chosen, not merely from a long hash output.

## 3. How Do Attackers Exploit SHA256(password)?

Consider an illustrative system with a `users` table containing:

~~~text
user_id  | password_hash
---------|----------------------------------------------------
an       | SHA256("123456")
binh     | SHA256("123456")
chi      | SHA256("mat-khau-pho-bien")
~~~

The cells above are **explanatory notation**, not actual digest values. If An and Binh use the same password and both records store unsalted `SHA256(password)`, their two hash values are **identical**.

In an incident, an attacker obtains a copy of the table. They can run this process:

1. Pick a common candidate password.
2. Compute SHA-256 of the candidate using the exact character encoding rule the system uses.
3. Compare the result against the stolen hashes.
4. If no match, try the next candidate; if matched, the password may have been found.

~~~mermaid
flowchart TD
    A["Copy of SHA256(password) table leaked"] --> B["Pick a candidate password"]
    B --> C["SHA-256(candidate)"]
    C --> D{"Does hash match a record?"}
    D -->|"No"| B
    D -->|"Yes"| E["Candidate may be the real password"]
~~~

The attacker **does not need to call the login API for each guess**, so system rate limits or CAPTCHAs do not restrict attempts against the copied hashes. That is **offline cracking**. With a precomputed candidate list, the same SHA-256 result can match across multiple accounts or multiple unsalted databases.

### Why Is There No Need to "Break SHA-256"?

Suppose a password is generated uniformly from a set of only one million candidates. Its theoretical unpredictability is:

\[
H=\log_2(10^6)\approx19{,}9\ \text{bits}.
\]

The attacker only needs to search this small set rather than a hypothetical \(2^{256}\) digest space. With human-chosen passwords, **non-uniform** selection makes popular candidates likely to be hit even sooner. SHA-256's preimage resistance for a random target value **cannot rescue weak input passwords**.

## 4. SHA-256 Variants That Create a False Sense of Security

Unsalted formulas are not the only problematic ones. Many legacy systems tried to "harden" SHA-256 in ad-hoc ways.

| Storage Formula | Main Issue | Assessment |
| --- | --- | --- |
| `SHA256(password)` | Very fast; users sharing passwords share hashes | **Unsuitable** |
| `SHA256(salt \|\| password)` | Salt prevents shared precomputed tables, but every guess is still fast | **Insufficient** |
| `SHA256(password \|\| salt)` | Salted, yet still a fast hash with arbitrary concatenation | **Insufficient** |
| `SHA256(SHA256(password))` | Two fast passes still fail to provide an adequate work factor | **Unsuitable** |
| Custom loop of SHA-256 iterations | Produces custom designs hard to audit, lacking standard format and upgrade rules | **Not a replacement for a password KDF** |
| Standalone `HMAC_SHA256(secret, password)` | Adds a secret key, yet guesses remain fast if the key leaks or verification service is abused | **Not a replacement for a cost-based KDF** |
| **PBKDF2-HMAC-SHA-256** with salt and approved iterations | Is a **dedicated KDF**, using HMAC-SHA-256 as an internal primitive | **Can be suitable** |

The notation `\|\|` denotes byte concatenation. These formulas operate on specific **bytes**; changing Unicode normalization or character encoding alters the output. That is why you should never guess a legacy algorithm solely from a column named `password_hash`.

### Why Is "Salted SHA-256" Still Not Enough?

A unique random salt per hash **is necessary**, but it does not add meaningful CPU or memory cost to a single SHA-256 computation. When an attacker possesses both the salt and hash record, they can still test matching candidates efficiently.

A salt mainly limits **reusing precomputed results across records**, including rainbow tables. A salt does not make a weak password harder to guess, is not a secret key, and does not replace a KDF's cost parameter.

### Can SHA-256 Still Be Used Inside a Secure Password System?

**Yes.** For instance, PBKDF2-HMAC-SHA-256 uses SHA-256 as a cryptographic building block inside a mechanism **with a salt and iteration count**. HMAC-SHA-256 may also appear in a vetted pepper design. What is rejected here is **directly storing a fast digest of the password** as a password verifier, not every appearance of SHA-256.

## 5. What Layers Are Needed for Proper Password Storage?

A modern password hash record typically follows this form:

\[
\text{verifier}=
\operatorname{PasswordKDF}(\text{password},\text{salt},\text{cost}).
\]

**Salt:** a unique random value per hash creation, usually generated by the library. Salts may be stored openly alongside the hash and parameters. Generate a new salt when changing/resetting passwords. When verifying, use the **stored salt**.

**Cost:** parameter(s) making each attempt consume CPU and/or memory; must be benchmarked on real login servers to balance offline guessing resistance and load capacity.

**Password policy:** encourage long passwords or hard-to-guess passphrases, block common/breached passwords, support password managers, and avoid unnecessary rigid character composition rules.

**Login protection:** TLS, online attempt limits, MFA where appropriate, error messages that avoid enumerating accounts, and session management/revocation when passwords change.

~~~mermaid
flowchart LR
    A["Policy-compliant password"] --> B["Password KDF"]
    S["Unique random salt + cost params"] --> B
    B --> C["Store hash + salt + algorithm + cost"]
    D["Login: user-submitted password"] --> E["Library verify"]
    C --> E
    E --> F["Match/no match; proceed to MFA and session checks"]
~~~

A dedicated password hash **is not an encrypted ciphertext** that can be decrypted with a key. Applications do not need to retrieve original passwords to check them; users who forget passwords must go through a **reset** flow, not "send back the current password."

## 6. Choosing Replacements for Direct SHA-256

| Algorithm | Key Characteristics | Selection Notes |
| --- | --- | --- |
| **Argon2id** | Memory- and time-intensive; tunable memory `m`, passes `t`, and parallelism `p` | Often preferred for new systems when trusted libraries and RAM budgets allow |
| **scrypt** | Memory-hard KDF with parameters `N, r, p` | Good option when Argon2id is unavailable or the system already standardizes on scrypt |
| **bcrypt** | Password hashing with `cost` parameter, time scaling roughly as powers of 2 | Suitable in many existing systems, but watch the ~**72-byte** limit in many implementations |
| **PBKDF2** | KDF running multiple HMAC rounds, e.g., HMAC-SHA-256 | Suitable when compliance/compatibility requires it; set iterations per current guidance |

**There is no direct cost conversion** across algorithms: `bcrypt cost=12` does not mean the same thing as `Argon2id t=3` or `scrypt N=32768`. Every configuration must be checked against current standards and measured for latency, memory, CPU, and concurrent load.

An important caveat when keeping bcrypt: **72 bytes differs from 72 characters**, especially with Unicode Vietnamese passwords. Migrating from SHA-256 to bcrypt without controlling this limit can silently equate different long inputs after truncation or lock out users when a library rejects oversized inputs. For new apps needing long passphrases, Argon2id is often more convenient.

## 7. Python Example: Creating and Verifying New Hashes with Argon2id

The example below uses `argon2-cffi`. `PasswordHasher` automatically generates a salt and embeds enough metadata in the hash string so subsequent verifications recover the algorithm and parameters.

~~~python
# Install: python -m pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()  # Benchmark and pin cost policy in production.


def hash_password_for_storage(password: str) -> str:
    # Application must check length and blocklist before calling this.
    return hasher.hash(password)


def verify_password(submitted_password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, submitted_password)
    except (VerificationError, InvalidHashError):
        return False


demo_hash = hash_password_for_storage("vi-du-mat-khau-khong-su-dung-thuc")
assert verify_password("vi-du-mat-khau-khong-su-dung-thuc", demo_hash)
assert not verify_password("mat-khau-sai", demo_hash)
~~~

In a real system:

1. Store only the hash string returned by the library; never store plaintext.
2. Do not generate a new salt when calling `verify()`.
3. Read algorithm/cost policy from server config; never trust excessive parameters or unsupported algorithms from tampered records.
4. Separate operational errors like corrupted hashes from user-facing authentication messages; public responses can stay generic, while internal logs must provide enough detail for investigation without containing secrets.
5. Never return hashes to the browser, send passwords to logs/analytics, or try to "decrypt" digests.

This code only illustrates **library usage**; it does not yet cover rate limiting, MFA, account status, concurrent updates, or password reset flows.

## 8. What If Millions of Accounts Already Store SHA-256?

A system cannot infer the original password from a stored SHA-256 digest. Therefore, **you cannot directly convert every record into a true `Argon2id(password)`** without the user supplying the password again.

Two common transition strategies:

### 8.1. Upgrade on Successful Login

Appropriate when no incident requires revoking old passwords immediately and the system can maintain a **time-limited legacy verification path**:

1. Receive the user's password over TLS and enforce rate limits.
2. Identify whether the record is **legacy SHA-256** or **Argon2id** from trusted metadata.
3. If legacy, compute SHA-256 using the **exact historical byte and salt rules**, and verify with a safe comparison.
4. If the password is **correct**, compute a new Argon2id hash **from the submitted password**, a fresh salt, and current configuration.
5. Update the record inside a transaction / compare-and-swap so it cannot overwrite a concurrent password change.
6. After a successful update, subsequent logins **only** verify Argon2id; never fall back to the SHA-256 path.

~~~mermaid
flowchart TD
    A["User enters password"] --> B{"Credential scheme?"}
    B -->|"argon2id"| C["Verify with Argon2id"]
    B -->|"legacy sha256"| D["Verify using exact legacy format"]
    D --> E{"Legacy password valid?"}
    E -->|"No"| F["Generic rejection"]
    E -->|"Yes"| G["Rehash submitted password with Argon2id + new salt"]
    G --> H["Conditional update; remove legacy scheme"]
    C --> I["Check status, MFA, issue session"]
    H --> I
~~~

**Never allow SHA-256 fallback once an account has been migrated to Argon2id.** If an old login endpoint or lagging DB replica still verifies deprecated digests, migration guarantees can be undermined.

### 8.2. Mandatory Password Reset

Consider this when there is evidence hashes were stolen, the old algorithm is particularly weak, many passwords are easy to guess, or policy requires immediate revocation of old credentials:

- Move credential status to **reset required** and reject logins with the old password.
- Verify account ownership via an independent, risk-appropriate recovery flow with single-use, time-limited, abuse-protected tokens.
- Require creating a **new** password, stored with Argon2id (or an approved KDF) and a fresh salt.
- Revoke at-risk sessions and tokens, and send security notifications per policy.

If an attacker already copied an old hash, deleting it from the DB or hashing the **same password** anew does not erase the copy the attacker holds. Changing the **underlying secret** is what invalidates an exposed password.

## 9. Python Example: Verifying Legacy SHA-256 and Preparing an Upgrade

The snippet below illustrates **one exact hypothetical legacy format**: SHA-256 of UTF-8 password bytes, stored in hex, **unsalted**. If the real system used `SHA256(salt || password)`, Base64 encoding, a different character encoding, or multiple hash rounds, determine the exact calculation before changing code; **do not use this example to guess legacy formats**.

~~~python
# Install: python -m pip install argon2-cffi
import hashlib
import hmac
from dataclasses import dataclass
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()


@dataclass(frozen=True)
class Credential:
    scheme: str
    verifier: str
    version: int


def verify_legacy_sha256(
    submitted_password: str, hex_digest: str
) -> bool:
    try:
        stored = bytes.fromhex(hex_digest)
    except ValueError:
        return False
    if len(stored) != hashlib.sha256().digest_size:
        return False

    # Use this path only for legacy records with a confirmed scheme.
    candidate = hashlib.sha256(
        submitted_password.encode("utf-8")
    ).digest()
    return hmac.compare_digest(candidate, stored)


def verify_and_prepare_upgrade(
    password: str, record: Credential
) -> tuple[bool, str | None]:
    if record.scheme == "legacy-sha256-hex-v0":
        if not verify_legacy_sha256(password, record.verifier):
            return False, None
        # Do not do this if the old password is marked for revocation.
        return True, hasher.hash(password)

    if record.scheme == "argon2id":
        try:
            hasher.verify(record.verifier, password)
        except (VerificationError, InvalidHashError):
            return False, None
        new_hash = (
            hasher.hash(password)
            if hasher.check_needs_rehash(record.verifier)
            else None
        )
        return True, new_hash

    return False, None  # Do not fall back for unknown schemes.
~~~

Return values:

- `(False, None)` if the credential fails verification.
- `(True, None)` if the password is valid and the Argon2id record does not need upgrading yet.
- `(True, new_hash)` if the password is valid and the application should replace the verifier.

**Important constraints:** This code **does not read/write the DB**, check `RESET_REQUIRED` status, replace MFA, or handle overload errors. Callers must invoke it only after verifying the account is allowed to log in and enforcing traffic limits. For accounts under mandatory reset, **do not** verify SHA-256 just to allow a normal login.

Do not enforce **new** password length minimums directly against legacy passwords during login verification: doing so can lock out legitimate users simply because their older password was shorter than the new policy. Instead, enforce policies when **setting a new password**, or prompt a change/reset flow. When applying Unicode normalization, preserve legacy rules so accepted secrets do not break; apply new rules only upon appropriate password transitions.

## 10. Atomic Updates and Preventing Legacy Verification Re-Activation

When a SHA-256 login succeeds, **do not** write the new hash with a blind update. A race condition can occur:

~~~text
T0: Login request X reads the legacy hash.
T1: Account owner resets password to a new Argon2id hash.
T2: Request X finishes computing Argon2id from the old password.
T3: With a blind write, X could overwrite the new hash with a hash of the old password.
~~~

Updates must be conditioned on **credential version** (or old hash value) combined with state checks at session issuance time.

Illustrative SQL example:

~~~sql
UPDATE user_password_credentials
SET scheme = 'argon2id',
    verifier = :new_argon2id_hash,
    credential_version = credential_version + 1
WHERE user_id = :user_id
  AND scheme = 'legacy-sha256-hex-v0'
  AND credential_version = :observed_version
  AND verifier = :observed_legacy_digest
  AND password_state = 'ACTIVE';
~~~

After executing the statement, the application must **check the updated row count**. If 0, the record may have changed or been revoked; reload fresh state and **never issue a session based on stale verification results**. Update conditions and session-issuance checks must remain consistent across multi-node, cached, and replicated setups.

In multi-replica systems:

- Do not allow old services to automatically "fall back to SHA-256 if Argon2id fails."
- Do not let lagging read replicas resurrect a replaced hash.
- Never alter schemas so records lacking metadata implicitly default to valid SHA-256.
- Set a deadline to retire the legacy verification path and track remaining records using it.
- Audit upgrades **without logging passwords, digests, or secret values**.

## 11. What If Legacy SHA-256 Used a Salt or Pepper?

You cannot deduce a verification formula from the phrase "SHA-256." A legacy system might have used:

~~~text
SHA256(password)
SHA256(salt || password)
SHA256(password || salt)
HMAC_SHA256(pepper, password)
SHA256(SHA256(password))
~~~

These formulas yield different outputs. You must confirm **storage format, byte encoding, salt placement, concatenation order, pepper retrieval, iteration count, hex/Base64 representation**, and Unicode behavior for each application version. Never tweak a formula and assume the upgrade worked, as legacy accounts could get locked out.

Handling principles:

1. Maintain an explicit **scheme identifier** per record type; avoid guessing algorithms by hash column length whenever possible.
2. Limit the legacy verification path strictly to **formats that actually exist**, restricted to accounts eligible to migrate.
3. For salted records, retrieve the **exact legacy salt** when verifying; for peppers, fetch the matching secret version from a protected store.
4. After valid verification, hash the **submitted password** with the new KDF, a **fresh salt**, and appropriate cost.
5. If a security breach occurred, prioritize revoking/resetting passwords per policy rather than continuing to accept old secrets.

**Do not confuse** `Argon2id(SHA256(password))` with `Argon2id(password)`. Wrapping legacy hashes may be studied as a temporary measure in specialized systems, but it does not produce a new password, introduces format/compatibility issues, and **does not replace proper migration or resets**. Do not stack arbitrary hashing layers without security analysis and a deprecation plan.

## 12. Benchmarking Costs When Leaving SHA-256

One reason developers chose SHA-256 was **speed**. Moving to Argon2id, scrypt, bcrypt, or PBKDF2 deliberately adds cost to the login path. Capacity planning is required rather than a one-line code swap.

| Operation | Cost to Measure |
| --- | --- |
| Registration / password reset | Creating one new hash at current cost |
| Legacy login, wrong password | Verifying legacy SHA-256; anti-enumeration and rate-limiting controls still required |
| Legacy login, right password with upgrade | Verifying legacy **and** computing a new KDF hash |
| Argon2id login, right/wrong | Typically one verify call at the stored cost |
| Argon2id login needing cost increase | Verifying old record then rehashing with new config |
| Concurrent login bursts | Aggregate CPU, RAM, queueing, and wait time increase |

Measure **KDF duration**, end-to-end **p50/p95/p99** latency, CPU, RAM, concurrent KDF operations, completion throughput, queue wait, errors, and login rehash rate. Benchmarks are only meaningful on target hardware under representative load; never treat developer laptop timings in milliseconds as production baselines.

Example: if Argon2id needs 64 MiB per operation, **20 concurrent calls** may require roughly **1,280 MiB for the KDF alone**, before runtime, worker, DB driver, and other memory. Therefore enforce rate limits **before** the KDF, cap concurrency, and bound queues so bots cannot exhaust RAM/CPU.

Do not optimize back toward "SHA-256 speed" by replacing a dedicated KDF with a direct digest. Instead, scale cluster capacity, tune verification limits, optimize unrelated overhead, and choose a work factor aligned with your risk model.

## 13. Incident Response If a SHA-256 Table Was Leaked

For direct SHA-256 password hashes, offline guessing risk can be vastly higher than with a properly costed KDF, particularly if unsalted or if users picked common passwords.

Response workflow should cover:

1. **Scope assessment:** algorithm, presence of salt/pepper, account count, timeframe, related backups, and logs.
2. **Containment:** close the leak vector, tighten DB permissions, secure backups, remove code creating direct SHA-256 hashes for new accounts.
3. **Credential triage:** consider transitioning to `RESET_REQUIRED`, forcing new passwords, and revoking at-risk sessions/refresh tokens per incident severity.
4. **Safe recovery:** random, single-use, time-limited reset tokens; verify account ownership per policy, never email "old passwords."
5. **User protection:** notify users and advise changing passwords anywhere they reused that secret, enable MFA, monitor anomalous logins.
6. **Upgrade and monitoring:** generate only Argon2id (or approved KDF) for new passwords, track remaining legacy accounts, and review auth events.

**Deleting old hashes from the database does not erase stolen copies.** If an attacker already cracked a password, merely raising the cost or creating a different hash for the **same password** will not make that secret safe again.

## 14. Common Mistakes

**"SHA-256 is broken so it shouldn't be used anywhere."** Inaccurate. SHA-256 remains a solid cryptographic hash for many uses; the mistake here is **using it directly to store passwords**.

**"A 256-bit hash means the password has 256-bit strength."** False. Password entropy depends on user selection, not solely on digest length.

**"Adding a salt to SHA-256 makes it modern password hashing."** False. Salt hinders shared precomputed tables, but still lacks a work factor designed against offline guessing.

**"Repeating SHA-256 two or ten times replaces Argon2id."** False. Ad-hoc formulas do not substitute for dedicated KDFs with researched security parameters and library support.

**"PBKDF2-HMAC-SHA-256 also uses SHA-256, so it's always wrong."** False. PBKDF2 is a dedicated password-based KDF with salt and iteration count; it is not a single `SHA256(password)`.

**"Renaming the password_hash column or editing the cost upgrades old hashes."** False. You must verify the user's password and generate a new verifier, or force a reset.

**"An Argon2id hash computed from an old SHA-256 digest is Argon2id of the password."** False. The KDF input changed; compatibility and protection levels must be evaluated separately.

**"MFA makes storing direct SHA-256 acceptable."** No. MFA reduces online account takeover risk, but does not fix password hashes being easy to crack if stolen.

**"After upgrading, fall back to SHA-256 if Argon2id verification fails."** Dangerous. It can allow old passwords or legacy digests to be accepted unintentionally.

**"Automatically enforcing new length policies on legacy logins is safer."** Not necessarily. It can lock out valid users without an upgrade path; separate **verifying old secrets** from **accepting new secrets**.

## 15. Legacy Upgrade Checklist

- [ ] Identify all direct SHA-256 creation/verification points, format versions, and affected record counts.
- [ ] Distinguish unsalted, salted, peppered, iterated, or historical Unicode normalization cases; never guess from column names.
- [ ] Block creation of new direct SHA-256 records and pick an appropriate password KDF, typically preferring Argon2id.
- [ ] Use a unique random salt per hash, storing algorithm/cost/version in new records.
- [ ] Benchmark CPU, RAM, p50/p95/p99, and concurrent load under target cost parameters.
- [ ] Isolate legacy paths with explicit scheme identifiers; never fall back from new hashes to legacy hashes.
- [ ] Upgrade to the new hash **only after successful verification** and when the credential is not marked for forced revocation.
- [ ] Use conditional updates and verify status/version before issuing sessions; prevent overwriting newer passwords.
- [ ] For leaked hash incidents, evaluate requiring password changes/resets and revoking sessions.
- [ ] Preserve byte encoding/Unicode compatibility for legacy verify, while enforcing consistent rules and policies for new passwords.
- [ ] Set a sunset date for legacy code, monitor remaining account share, and handle inactive accounts.
- [ ] Protect online logins with TLS, rate limits, MFA, and generic error messages.
- [ ] Never store plaintext, log passwords/hashes/tokens, or invent custom hashing formulas.

## 16. Self-Check Questions

1. **Why is SHA-256 unsuitable for direct password storage despite good preimage resistance?** Because computation is too fast when an attacker has a set of common candidate passwords and tests them offline.
2. **Do two accounts using the same password and `SHA256(password)` produce the same hash?** Yes, if input password bytes are identical and no salt is used.
3. **What does adding a salt help with, and what is still missing?** Salt prevents reusing precomputed tables across records; a properly costed KDF is still missing.
4. **Is PBKDF2-HMAC-SHA-256 the same as `SHA256(password)`?** No. PBKDF2 is a KDF with salt and multiple iterations designed for low-entropy secrets.
5. **Can millions of SHA-256 digests be converted into Argon2id(password) using only the database?** No. You need the user's password upon valid login or a password reset flow.
6. **Why use compare-and-swap when upgrading hashes?** To stop a request processing an old password from overwriting a concurrent password change.
7. **If SHA-256 hashes leaked and the real password was discovered, is rehashing enough?** No. The password must be changed or revoked, and at-risk sessions evaluated and revoked.
8. **Can SHA-256 still appear inside a proper password hashing system?** Yes, for example inside PBKDF2-HMAC-SHA-256; that does not mean storing a fast digest directly.

**Key takeaway:** **SHA-256 is not a password KDF.** The flaw in `SHA256(password)` is excessive verification speed relative to the predictability of human passwords, especially when hashes leak for offline guessing. Use **Argon2id, scrypt, bcrypt, or PBKDF2** properly with a unique salt and appropriate cost; for legacy data, **verify legacy records in a controlled manner and either upgrade or force password resets**.
