# Breached password

A **breached password** is a password that has appeared in leaked data, been publicly exposed, or been recorded in compromised password datasets. A password can be long, contain multiple character types, and still be **unsuitable for use** if an attacker already knows that exact string. In password management, evaluating a “strong password” therefore relies not only on length or formal complexity, but also on whether the password is present in a **known-breached list**.

The **“Breached password”** lesson belongs to the **Breached Passwords** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its goal is to distinguish breached passwords from stolen password hashes, understand the attack types that exploit breached passwords, perform safe **breached-password screening** during registration/password change/reset, and combine this check with **Argon2id, bcrypt, scrypt, PBKDF2**, salts, work factors, and login defenses.

> **Key takeaway:** A password appearing in leaked data should be treated as **no longer safe to choose as a new password**. Conversely, a “not found in list” result **does not prove** that the password has never been breached or is sufficiently hard to guess. Breached-password checking is **an additional layer of defense**, not a replacement for dedicated password hashing.

## 1. Understanding the term “breached password” accurately

There are at least three situations that are easily conflated:

1. **Exposed plaintext password:** a dataset contains the actual password string. An adversary can immediately use this string to attempt logins across multiple services.
2. **Stolen password hash:** an authentication database leaks hashes (usually accompanied by salts and parameters). The adversary does not necessarily know the original password; they can test candidates **offline** using the algorithm specified in the record.
3. **Account information leaked without a password:** an email, username, or identity attribute appears in an incident. This event warrants attention, but **does not by itself prove that the account's password was exposed**.

A password being on a breached list **does not necessarily prove that the current account has been compromised**. It proves that the secret string no longer has enough secrecy to be trusted as a new password. Notifications and incident handling must distinguish which evidence is actually present.

### 1.1. Why is a breached password dangerous even if it looks complex?

Suppose a user sets the string `R3d!Planet-2024` as their password. On the surface, the string has uppercase letters, lowercase letters, digits, and special characters. However, if it has appeared in a breached password dataset, an adversary can put **that exact string** into a prioritized candidate set and try it very early.

Memorable patterns like `Company@2026!` or replacing `a` with `@` do not inherently create sufficient entropy. Character-rule complexity and **actual guessability** are two different concepts.

### 1.2. Comparison table

| Scenario | What does the adversary know? | Primary risk | Typical response |
| --- | --- | --- | --- |
| Password appears in a breached list | At least one known password string | Using that string for guessing/credential stuffing | Reject this string as a new password; recommend changing if currently in use |
| Salted hash of a service is leaked | Hash, salt, metadata; not necessarily the password | Offline guessing using the corresponding KDF | Assess the incident, potentially force resets and strengthen hashing |
| Email appears in leaked data | Identifier or profile information | Phishing, targeting, credential stuffing | Appropriate warning, MFA, monitoring; do not infer password exposure without evidence |
| Anomalous successful login | Sign that the account may have been taken over | Unauthorized access even if the hash DB was not leaked | Investigate, revoke sessions/tokens, re-authenticate, and rotate secrets |

## 2. How do attackers use breached passwords?

Breached passwords create risk across **two distinct attack surfaces**.

### 2.1. Credential stuffing: reusing credential pairs

In **credential stuffing**, an adversary tries `email/username + password` pairs previously leaked at another service. If a user reuses the same password, an incident at service A can lead to unauthorized access at service B even if B's database was never stolen.

```mermaid
flowchart TD
    A[Credentials leaked at service A] --> B[Adversary obtains username + password pairs]
    B --> C[Attempts login on service B]
    C --> D{Did the user reuse the password?}
    D -->|Yes| E[Risk of unauthorized login]
    D -->|No| F[Secret pair does not match]
    E --> G[Requires MFA, monitoring, and login controls]
```

**Using a unique password per service** is the foundational defense against risk propagation. A password manager can generate and store random, independent passwords; passkeys and MFA also reduce reliance on a single password under appropriate designs.

### 2.2. Password spraying and prioritized guessing

In **password spraying**, an adversary tries a small set of common passwords across many accounts rather than trying many passwords consecutively against one account. Breached passwords are often attractive candidates because they reflect how real humans choose passwords.

**Defensive points:** multi-signal rate limiting, anomalous behavior detection, MFA, limiting enumeration, and a denylist for weak/breached passwords. Hard-locking an account after too few attempts can be abused by an adversary to cause denial of service, so a balanced policy is needed.

### 2.3. Offline cracking after a hash table leak

If an adversary obtains a copy of the database containing password hashes, they can test candidates without sending requests to the login API:

```text
A leaked record:
  scheme    = argon2id
  salt      = S
  params    = m, t, p
  digest    = H

For each password_candidate in the candidate list:
  compute Argon2id(password_candidate, S, m, t, p)
  compare result with H according to the corresponding algorithm/format
```

A unique random salt makes precomputed results for one record difficult to reuse for another. **Argon2id/scrypt** impose computational and memory requirements; **bcrypt/PBKDF2** also have cost parameters, though with different memory-hardness characteristics. However, if the password is already at the top of the candidate list, just a few attempts may suffice, regardless of how strong the algorithm is.

**Breached-password screening** aims to reduce the likelihood that users choose passwords adversaries already know or try early. **Password hashing** aims to make **each attempt** more resource-intensive. These are **two complementary layers of control**, not replacements for each other.

## 3. Do not conflate breached-password screening with password hashing

| Question | Breached-password checking | Storing and verifying password hashes |
| --- | --- | --- |
| Goal | Reject/evaluate password strings that have appeared in a breached corpus | Avoid storing plaintext; increase offline guessing cost |
| Typical timing | Registration, password change, reset; sometimes when a user enters a valid password at login | Every password hash creation and verification |
| Input data | The user's password **being processed** | Password + salt + cost parameters |
| Mechanism | Matching against an appropriate dataset or lookup service | Argon2id, scrypt, bcrypt, PBKDF2 |
| Salt | Not necessarily present in lookup fingerprints | **Requires a unique salt** in password storage design |
| Self-protecting if the hash DB leaks? | No | The KDF raises attack cost; weak passwords can still be guessed |
| Proves absolute password security? | No | No; also depends on entropy, work factor, and operations |

Do not treat a “not found in the breached corpus” result as justification for storing passwords with `SHA256(password)`. Plain SHA-256 is **far too fast** for human-chosen passwords. Conversely, a good salt and Argon2id will not make a widely known string secret again.

## 4. At which points should breached passwords be checked?

### 4.1. Account registration

Before storing a new password, check the necessary input conditions:

1. Validate the request, enforce size limits, and apply rate limiting.
2. Check reasonable password policies: length, validity, and consistent Unicode handling.
3. **Check whether the password appears in a breached list or banned common-password set**.
4. If the password is unsuitable, **reject account creation with that password**; provide clear guidance without exposing sensitive data.
5. If it passes policy, generate a hash using a **dedicated password KDF** with a fresh salt and current work factor, then store the **encoded hash**, never plaintext.

Screening can be performed **before the heavy Argon2id operation** to save RAM/CPU on rejected passwords; however, the endpoint must not become an unlimited free password-checking oracle API. Abuse controls must still apply, and checked values must not be logged.

### 4.2. Password change

After the user **verifies their current password** or completes reauthentication per policy, check the **new password** before hashing/storing. If the new password is rejected as breached, **the existing hash and credential version must remain unchanged**.

Do not use the screening result for the new password to infer whether the current password was right or wrong. The two checks serve two different purposes.

### 4.3. Password reset

A reset token must be unpredictable, unexpired, bound to the correct account/purpose, and **single-use**. The new password is screened before hashing and committing the reset. If the new password fails policy, **do not consume the token as a completed reset**.

Token consumption and writing the new credential must still be atomic to prevent replay/race conditions. Never send the new password via email or write it to reset logs.

### 4.4. When a user logs in

Some systems want to evaluate whether a currently active password has been breached. Only **when the user has just entered their password and verified it successfully** does the system briefly hold the plaintext in a short processing scope to perform an additional screening check. You cannot recover the original password from stored DB hashes to scan all accounts offline.

If the password in use is found in a breached corpus, you can prompt or require the user to update their password, enable MFA, or apply risk-based policies. You must clearly design access deferral/restriction, UX, and handling when the screening service is unavailable; **never overwrite the hash without a valid new password**.

### 4.5. What are the limitations of periodic bulk checks?

You **cannot** take stored Argon2id hashes and derive plaintext passwords to look them up in a list. That is why one-way password hashing is used. Some services can provide risk signals for **identifiers or account incidents**, but that differs from directly checking a specific password. You should not claim to have audited all existing passwords if the system only checked email addresses in leaked data.

## 5. Breached-password data sources and reliability

There are several ways to obtain the set of disallowed passwords: corpora from public incidents, common-password lists, data provided by specialized organizations, or lookup services. Each source has different coverage, freshness, and terms of use.

| Source/implementation approach | Advantages | Limitations and risks |
| --- | --- | --- |
| **Internal denylist** of common/breached passwords | Lookups do not send password values externally; controllable latency | Must maintain updates, storage capacity, and data sourcing |
| **Offline hash fingerprint set** of breached passwords | Can compare against lookup hashes, reducing plaintext corpus management | Fingerprints of weak passwords can still be guessed; must protect data and licensing |
| **Lookup service with disclosure-reduction mechanisms**, e.g., hash-prefix k-anonymity | Large corpus maintained by provider without sending plaintext passwords | Network and third-party dependency; the hash prefix is still transmitted |
| **Account/email incident signals** | Supports user warnings and investigation | Does not prove that a specific password currently in use was exposed |

**Absence from a corpus does not mean a password has never been breached.** A dataset may miss undisclosed incidents, uningested leaks, entries filtered for quality, or different normalization rules. A password may also remain unbreached yet still be very easy to guess.

### 5.1. What does “occurrence count” mean?

Some services return the number of times a string appears in the corpus. This figure helps gauge prevalence **within the data collected by the service**, not actual Internet-wide usage frequency, and does not prove the current account is compromised.

A policy can reject **any password with a credible match** rather than allowing passwords with low counts. Even `1` occurrence in a list is a signal that it is no longer secret. For datasets containing synthetic/padding rows, distinguish that **count = 0** is not an actual occurrence.

### 5.2. Do not collect leaked data illegally or without oversight

There is no need to build a massive plaintext password archive by hunting down stolen files of unknown provenance. Choose sources with proper usage rights, data security policies, provenance verification, and update processes. If storing an internal fingerprint/corpus, enforce least-privilege access, restrict it from other uses, and control copying.

## 6. Hash-prefix k-anonymity: concept and privacy boundaries

A common approach to avoid sending plaintext passwords to a checking service is a **range query** based on a fingerprint prefix. For example, a lookup mechanism using **SHA-1** works as follows:

1. The application computes the **SHA-1 of the password under check in memory**, using a defined byte encoding.
2. It formats the digest as **40 hex characters**.
3. It sends only the **first 5 hex characters** (`prefix`) to the lookup endpoint.
4. The service returns the set of **35-hex-character suffixes** matching that prefix, along with occurrence counts.
5. The application compares the **remaining 35 characters** of its SHA-1 locally; neither the password nor the full hash needs to be sent to the service.

```text
Password just entered by the user
           |
           v
In-memory SHA-1 fingerprint (40 hex characters)
  [ prefix: 5 ] [ suffix: 35 ]
        |
        | send ONLY prefix over HTTPS
        v
Lookup service returns:
  suffix_A : count_A
  suffix_B : count_B
  suffix_C : count_C
        |
        v
Client/server matches remaining suffix locally
        |
        +-- match, count > 0 -> BREACHED
        +-- no match         -> NOT_LISTED
```

With 5 hex characters, there are `16^5 = 1\,048\,576` possible prefixes. This mechanism reduces information exposure compared to sending the **full password** or the **full fingerprint**, yet **does not guarantee absolute privacy**: the service still sees a hash prefix and can observe IP addresses, timing, and request volume; certain password candidate sets may also have skewed distributions.

### 6.1. Why does SHA-1 appear here without violating password storage principles?

Using **SHA-1 to build a lookup key for a breached-password corpus** is not the same as **storing user passwords with SHA-1**. The two uses serve different functions:

- **Forbidden:** `stored_password_hash = SHA1(password)` as a user authentication method, because it is a fast hash lacking proper salt/work factor, and SHA-1 has known cryptographic weaknesses.
- **Applicable within a specific screening protocol:** computing a temporary in-memory SHA-1 fingerprint to look up a string in **a corpus indexed by that exact fingerprint**.
- **Still mandatory:** after a password is accepted, use **Argon2id/scrypt/bcrypt/PBKDF2** with a fresh salt and appropriate cost to create the stored hash.

Never store the new password's SHA-1 fingerprint in the DB or logs just because “the result is already computed.” For human-chosen passwords, an unsalted fingerprint is an easy target for offline guessing.

### 6.2. Anti-patterns to avoid

- Sending `password` directly to an unapproved checking API.
- Sending the **full SHA-1/SHA-256 of the password** to an external service when the protocol only requires a prefix.
- Putting the prefix or fingerprint into analytics URLs, application logs, or arbitrary traces.
- Changing the prefix length without updating the API/corpus contract, or treating an empty response due to a network error as “password is safe.”
- Ignoring padding rows with `count = 0` and treating them as breached passwords.
- Mixing lookup fingerprint formats with the **encoded Argon2id PHC string** used for verification.

## 7. Python practice: checking against an offline list

An offline solution fits when the application must not send password-derived signals to third parties. To illustrate, create a **synthetic** fingerprint set from test passwords containing no real user passwords:

```python
import hashlib
from enum import Enum, auto


class BreachCheck(Enum):
    BREACHED = auto()
    NOT_LISTED = auto()
    UNKNOWN = auto()


def lookup_fingerprint(password: str) -> str:
    # SHA-1 is ONLY for identifying entries in the screening corpus.
    # Never store this result as a password hash in the DB.
    return hashlib.sha1(password.encode("utf-8")).hexdigest().upper()


# Corpus for unit tests only, not real breach data.
demo_blocklist = {
    lookup_fingerprint("blocked-example-one"),
    lookup_fingerprint("blocked-example-two"),
}


def check_local(password: str, blocklist: set[str]) -> BreachCheck:
    fingerprint = lookup_fingerprint(password)
    if fingerprint in blocklist:
        return BreachCheck.BREACHED
    return BreachCheck.NOT_LISTED


assert check_local("blocked-example-one", demo_blocklist) is BreachCheck.BREACHED
assert check_local("not-on-demo-list", demo_blocklist) is BreachCheck.NOT_LISTED
```

**Important limitation:** `demo_blocklist` only illustrates the matching function; it is **not a security dataset with real-world coverage**. A real application needs an approved data source, a download/update mechanism with integrity verification, memory bounds, an initialization workflow, and a policy for when the corpus is missing or corrupted. Do not let list updates accidentally break all logins across the application.

### 7.1. Why not store the entire list in plaintext?

For fingerprints of common passwords, storing lookup hashes helps avoid managing a plaintext archive where unnecessary, though **it should not be mistaken for a strong secret**: weak candidates in the corpus can be recovered very quickly via dictionary attack. Access control, licensing, and data-usage governance are still required. Another option is a controlled membership structure like a Bloom filter, but **false positives** and dataset size/provenance must be evaluated before using it to reject users.

### 7.2. A tri-state model instead of a simple Boolean

A **`NOT_LISTED`** result is only meaningful when the lookup ran successfully against a valid corpus. If loading fails, the file is corrupted, or the service lacks data, return **`UNKNOWN`** instead of automatically labeling it “not breached.”

```text
BREACHED   -> credible match found in corpus
NOT_LISTED -> lookup succeeded, no match found
UNKNOWN    -> unable to verify reliably
```

Separating three states lets policy decide whether to temporarily defer setting a new password, fall back to a valid offline cache, or activate an evaluated fallback plan. It also provides clear telemetry when the checking service is disrupted.

## 8. Illustrative example of prefix range query

The following Python snippet demonstrates a SHA-1 prefix **range query**, compatible with common endpoints such as `https://api.pwnedpasswords.com/range/{prefix}`. This is an **educational example and makes no network calls in the lesson**; before production use, read the API documentation for the service version being integrated, assess third-party data transfer, and test rate/response limits.

```python
import hashlib
import urllib.error
import urllib.request


_HEX = set("0123456789ABCDEF")
_MAX_RESPONSE_BYTES = 1024 * 1024


def check_range_prefix(password: str) -> BreachCheck:
    # Reuses BreachCheck defined in the offline lookup section.
    # Never send password or full digest over HTTP or write them to logs.
    sha1_hex = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha1_hex[:5], sha1_hex[5:]

    url = "https://api.pwnedpasswords.com/range/" + prefix
    request = urllib.request.Request(
        url,
        headers={
            "Add-Padding": "true",
            "User-Agent": "password-screening-example",
        },
    )

    try:
        # Bound response size and timeout to avoid hanging requests.
        with urllib.request.urlopen(request, timeout=3) as response:
            payload = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(payload) > _MAX_RESPONSE_BYTES:
            return BreachCheck.UNKNOWN

        found = False
        for row in payload.decode("ascii").splitlines():
            parts = row.strip().upper().split(":", 1)
            if len(parts) != 2:
                return BreachCheck.UNKNOWN
            remote_suffix, count_text = parts
            if (
                len(remote_suffix) != 35
                or any(ch not in _HEX for ch in remote_suffix)
                or not count_text.isdecimal()
            ):
                return BreachCheck.UNKNOWN

            # Padding rows typically have count = 0; do not treat as breached.
            if remote_suffix == suffix and int(count_text) > 0:
                found = True

        return BreachCheck.BREACHED if found else BreachCheck.NOT_LISTED

    except (urllib.error.URLError, TimeoutError, UnicodeError, ValueError):
        # Never treat network/parsing errors as NOT_LISTED.
        return BreachCheck.UNKNOWN
```

**Privacy implications:** the request in the example **contains only the 5-character SHA-1 prefix**, not the password or suffix. However, the external server still receives the prefix, IP address, and timestamp; consider caching range query results, minimizing query metadata, governing egress, and choosing an offline option if privacy policy requires it.

**Robustness notes:** the example separates `UNKNOWN` to handle network and parsing errors; you still need to implement status/content-type checks, rate limiting, proper TLS certificate verification via an appropriate HTTP library, bounded retries, and error observability. Do not turn on verbose HTTP debugging automatically, as it can put hash prefixes and query metadata into logs.

### 8.1. Should queries be sent directly from the browser?

If the browser calls a third party directly, that service can observe the user's IP address and client metadata. If the backend makes the call, the provider may see only the server IP, but the organization must protect the data in transit and comply with policy. Neither option fits every organization; evaluate privacy, UX, availability, and provider trust. Never send the **plaintext password** in either design.

### 8.2. How do cached range responses help?

If multiple passwords to check happen to share the same prefix, caching suffix sets by prefix avoids repeatedly sending the same query. However, the cache must have bounded size/TTL, come from a trusted source, resist poisoning, and never contain plaintext passwords. Do not let cached “not found” results live forever when the underlying corpus is updated.

## 9. Policy when a password is breached

A system should distinguish **choosing a new password** from **already using an existing password**.

| Detection point | Action to consider | What not to do |
| --- | --- | --- |
| Registration | Reject a password already on the list; guide choosing a different, unique password | Create the account with a weak hash to “let it pass” |
| Password change | Keep the old hash when the new password is rejected; require a different new password | Clear the current password or overwrite the hash with a non-compliant value |
| Password reset | Do not complete/consume the reset token for an invalid new password; allow re-entry within TTL | Mark reset successful despite failing to save a valid hash |
| Just-verified login | Warn of risk, optionally force password change/step-up per policy | Disclose specific leak sources publicly, log plaintext, or expose the password |
| Hash DB breach incident | Assess scope, protect sessions, optionally force resets and communicate | Believe that rehashing the current DB revokes stolen old hashes |

### 9.1. Feedback to the user

A helpful message that does not over-expose information:

> “This password has appeared in lists of compromised passwords. Please choose a different password that you have not used on any other account. You can use a password manager to generate a random password.”

Do not claim “your account has been hacked” solely because password screening matched. Nor should you display a list of “similar” breached candidates or secret contents in logs/toasts. If checking uses a third party, disclose it clearly in the privacy policy.

### 9.2. Do not use “complexity” to bypass warnings

If a password is breached, appending an `!` or the current year in a predictable way can still be guessed. Encourage **unique, long, randomly generated** passwords, or passphrases built from randomly selected words via a trustworthy method. Avoid forcing arbitrary short-interval password rotations without cause, as that encourages predictable variations.

## 10. When the screening service is unavailable

A check failure is a distinct operational condition, **not** evidence that a password is safe or breached.

```text
New password passes basic policy
             |
             v
Breached-list lookup
       /      |       \
 BREACHED  NOT_LISTED  UNKNOWN
    |         |          |
  reject     may       apply approved
            proceed   degraded-mode policy
                     (cache/retry/defer...)
```

Two handling modes to consider:

- **Fail closed for setting new passwords:** if checking fails, temporarily disallow setting a new password or fall back to a sufficiently trusted offline corpus. The advantage is preserving the breached-password rejection policy; the disadvantage is potentially blocking registration/resets and affecting account recovery.
- **Controlled fail open when screening is unavailable:** only if risk policy allows it, still use a **strong password KDF** and other controls, emit the `SCREENING_UNAVAILABLE` metric, work on remediation, and optionally require re-evaluation when appropriate. Never describe the outcome as “checked and safe.”

**Especially for emergency resets:** absolute dependency on a single external API can lock users out of account recovery when that service fails. Design fallback paths, caching, or an internal corpus beforehand; the final decision depends on the product's security/availability requirements.

**Do not** use a screening failure to reject an already-verified login in a way that turns a third-party service into a single point of failure for all logins, unless the organization has an explicit risk policy and operational plan for it.

## 11. Combining screening with Argon2id on the password write path

The following pseudocode illustrates placing screening before hashing, without pretending that screening is a hashing library:

```python
from enum import Enum, auto
from argon2 import PasswordHasher
from argon2.low_level import Type


class PasswordPolicyResult(Enum):
    ACCEPTED = auto()
    KNOWN_BREACHED = auto()
    SCREENING_UNAVAILABLE = auto()
    REJECTED_BY_POLICY = auto()


# Illustrative parameters; must be benchmarked, do not copy defaults to production.
new_password_hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB = 64 MiB, example
    time_cost=3,
    parallelism=1,
    salt_len=16,
)


def evaluate_new_password(password: str, breach_checker) -> PasswordPolicyResult:
    # Size check for illustration only, not a complete policy.
    if not isinstance(password, str) or len(password) > 4096 or len(password) < 12:
        return PasswordPolicyResult.REJECTED_BY_POLICY

    result = breach_checker(password)
    if result is BreachCheck.BREACHED:
        return PasswordPolicyResult.KNOWN_BREACHED
    if result is BreachCheck.UNKNOWN:
        return PasswordPolicyResult.SCREENING_UNAVAILABLE
    return PasswordPolicyResult.ACCEPTED


def prepare_password_update(password: str, checker) -> tuple[
    PasswordPolicyResult, str | None
]:
    verdict = evaluate_new_password(password, checker)
    if verdict is not PasswordPolicyResult.ACCEPTED:
        return verdict, None
    # Fresh salt generated automatically by the library; return self-describing encoded hash only.
    return verdict, new_password_hasher.hash(password)
```

In production code, `len(password)` counts Python characters rather than bytes; Unicode handling and framework byte/request size limits must be defined consistently. The number 12 is strictly an **illustrative** condition, not a substitute for a full password policy. Do not let exceptions from `breach_checker` get misclassified as `NOT_LISTED`; map them to `UNKNOWN` and monitor safely. Likewise, any Argon2id hashing error must **fail closed**: never fall back to SHA-256/MD5.

### 11.1. What remains after preparing the hash?

For **registration**: enforce DB uniqueness constraints, write the account in the proper state, and prevent duplicate-account races. For **password change**: verify the current password or perform appropriate reauthentication, and update the hash with **compare-and-swap** to prevent concurrent modifications from overwriting each other. For **reset**: verify the **one-time** token, consume the token, and update the new hash within the **same transaction**.

Only after the DB confirms commit should you report success and execute revocation/notification policies. A network error around `COMMIT` can create an indeterminate state; neither assert that the password has changed nor blindly repeat side effects.

### 11.2. Should screening results be stored alongside the hash?

You may store **minimal risk metadata** such as `password_policy_version` or the check code performed, if needed for audit and designed for privacy. **Do not** store plaintext passwords, unsalted SHA-1 fingerprints of user passwords, partial passwords, or full range responses as part of the account record. Do not treat `NOT_LISTED` as a lifelong guarantee for the password.

## 12. Privacy protection and logging in screening systems

A system can implement logically sound screening yet still leak passwords through logging or improper API calls. Boundaries to verify:

| Surface | Risk | Control |
| --- | --- | --- |
| Form/HTTP request | New password resides in body | TLS; never log request bodies to logs/analytics |
| Browser | Third-party trackers reading inputs | Avoid unnecessary third-party scripts on password pages; prevent XSS |
| Backend tracing/APM | Automatic capture of variables and exceptions | Redaction at source; secret-exclusion configuration |
| Lookup API | Sending password or full hash externally | Send only protocol-permitted data; review egress policy |
| Cache | Storing fingerprints, account-bound prefixes, or retaining data too long | Cache by prefix without passwords; apply proper TTL and access control |
| Database | Storing unsalted SHA-1 fingerprints for “audit” | Do not store; store only Argon2id/scrypt/bcrypt/PBKDF2 encoded hashes and necessary metadata |
| Metrics | Labels using email, username, or partial password | Use only fixed labels such as `BREACHED`, `NOT_LISTED`, `UNKNOWN` |
| Exception/Debug | Stack traces printing request objects | Redaction and middleware/SDK auditing |

A safe telemetry event (synthetic data):

```json
{
  "event": "new_password_screening",
  "result": "KNOWN_BREACHED",
  "policy_version": "example-v1",
  "component": "password_policy",
  "correlation_id": "request-example-42",
  "lookup_latency_ms": 84
}
```

Never log passwords, fingerprints, salts, encoded hashes, reset tokens, emails, or full lookup service URLs. If tracking cases per account is necessary, use an identifier mechanism with restricted access and avoid unbounded metric cardinality.

## 13. Detecting breached passwords and responding to real incidents

If a product detects that an active password belongs to a breached corpus or suspects unauthorized access to **its own** hash table, distinguish **password policy** from **incident response**.

### 13.1. When a user just chose a breached password

This is usually a **policy decision**: reject the new password, explain how to pick another, and encourage a password manager. Do not automatically assume your own system was breached or the account was taken over.

### 13.2. When credential stuffing signals appear

You may observe many login attempts with credential pairs from external sources. Responses include multi-signal rate limiting, MFA enforcement, anomalous login analysis, and alerts for affected accounts. Do not let high request volumes cause the system to automatically lower hashing costs or trigger uncontrolled mass lockouts.

### 13.3. When the product's hash database is leaked

Adversaries can guess passwords **offline**, even when the login API blocks all requests. Assess:

1. Which data leaked: encoded hashes, salts, metadata, pepper, or other secrets?
2. Which algorithms and costs exist: Argon2id, bcrypt, scrypt, PBKDF2, or legacy hashes like MD5/SHA-1?
3. Is there evidence that passwords have been cracked or accounts accessed?
4. Do you need to **force resets**, revoke sessions/refresh tokens, enforce MFA, or notify users based on risk and obligations?
5. Which backups/logs/secret keys need protection, how was data exfiltrated, and what fixes the root cause?

**Rehashing the current database does not revoke stolen hashes.** If an adversary holds an old snapshot, they can continue cracking it in the future. Forcing password resets, enforcing login controls, and communicating appropriately can matter far more than merely raising `memory_cost` on new hashes.

### 13.4. Why can't you automatically “change the password” for users?

The application does not know plaintext passwords from stored hashes. There is no standard algorithm to reverse Argon2id or bcrypt and generate an equivalent new password. When migrating away from legacy hashes, you can **rehash after a successful login** using the password the user just entered, or route accounts through a **reset flow with independent authentication proof**.

## 14. Scenario exercises

### Scenario A: “complex” password that is in the corpus

A user creates a 16-character password with uppercase/lowercase letters, digits, and punctuation. The system finds the string in the breached password corpus.

**Analysis:** Do not accept it merely for passing character rules. Its prior appearance makes it an early guessing candidate. Guide the user to pick a new **unique** password, ideally using a password manager or randomly generated passphrase.

### Scenario B: Does SHA-1 for screening mean storing passwords with SHA-1?

A developer sees the screening code compute `SHA1(password)` and worries it violates the requirement to use Argon2id.

**Analysis:** SHA-1 in this protocol is a **temporary fingerprint for corpus lookup**, not a storage hash. After screening, the password must still be hashed with Argon2id/scrypt/bcrypt/PBKDF2 with an appropriate salt and cost. Do not keep the SHA-1 fingerprint in the DB or logs.

### Scenario C: External service times out

During registration, the breached-password lookup API returns a network error. Current code reads `except Exception: return False` and treats `False` as “not breached.”

**Analysis:** That is a **classification bug**. The result must be `UNKNOWN`, followed by degraded-mode/fail-closed handling or offline fallback per approved policy. Never mark `NOT_LISTED` when there is actually no evidence.

### Scenario D: Two users share the same password with different salts

Two users pick the same string found on a breached password list. Because the system uses unique salts, their Argon2id hashes differ. An engineer argues the breached-password checker should compare Argon2id hashes against the corpus.

**Analysis:** Argon2id hashes differ due to salts, so stored hashes cannot be compared directly against an unsalted fingerprint corpus. Screening must run on the password **being entered by the user** before creating a new hash, or via a purpose-built lookup protocol.

### Scenario E: A hash database leaks without plaintext

The system detects unauthorized download of a DB snapshot containing Argon2id hashes and salts. There is no evidence plaintext passwords appeared in public corpora.

**Analysis:** This remains a **serious incident requiring assessment** because adversaries can crack offline. “Not seeing passwords in the corpus” does not eliminate risk; investigate, protect sessions, evaluate forced resets, and remediate the leak vector.

### Scenario F: Sending the full password to an API

A team wants to simplify screening by sending `POST {"password": "..."}` directly to a vendor lacking an appropriate data-protection agreement.

**Analysis:** Do not do this. Plaintext passwords cross the trust boundary and can leak via the provider, logging, or telemetry. Choose an offline solution or a disclosure-reducing protocol such as prefix range queries after evaluating privacy and legal/organizational requirements.

### Scenario G: Reset token consumed before screening

A user opens a valid reset link and enters a new password on the breached list. The backend marks the token used, then returns “Insecure password.”

**Analysis:** Broken flow. Password policy must be checked before completing the reset; the token must only be consumed **in the same transaction that writes the new hash** when all checks pass. Never strip a user's recovery capability due to a policy-rejected password entry.

## 15. Testing matrix and invariants

| Test | Expected outcome |
| --- | --- |
| Password matches in blocklist | `BREACHED`; reject when creating a new hash |
| Password absent from valid corpus | `NOT_LISTED`; proceed with other policy checks |
| Offline corpus corrupted or unloaded | `UNKNOWN`; do not default to safe |
| Range API timeout/HTTP error | `UNKNOWN`; apply policy-defined fallback |
| Range response has matching suffix with count = 0 | **Must not** conclude `BREACHED` from padding rows |
| Range response malformed or oversized | Reject parse; do not treat as `NOT_LISTED` |
| Unicode/multi-byte password | Identical encoding policy across screening and hashing |
| New password rejected during change | Existing hash/version remains unchanged |
| New password rejected during reset | Token not consumed as a completed reset |
| Accepted password | Encoded hash via dedicated KDF, fresh salt, proper cost |
| Argon2id OOM error after screening | Do not fall back to SHA-256; do not write weak hash |
| Two concurrent password-change requests | CAS/version prevents overwriting the new password |
| Hash DB leaked | Trigger incident response workflow; do not treat negative screening as sufficient |
| Request/trace/metrics | No password, SHA-1 fingerprint, encoded hash, or token present |

These design invariants can be summarized concisely:

\[
\begin{aligned}
\text{Screening = BREACHED}&\Rightarrow\text{reject new password},\\
\text{Screening = UNKNOWN}&\not\Rightarrow\text{password is safe},\\
\text{Stored new password}&\Rightarrow\text{dedicated KDF + unique salt},\\
\text{Stored hash}&\not\Rightarrow\text{plaintext derivable for screening},\\
\text{Incomplete reset}&\Rightarrow\text{do not consume token as completed}.
\end{aligned}
\]

## 16. Breached-password screening implementation checklist

- [ ] Clearly distinguish **breached password**, **leaked hash DB**, and **account/email in an incident** as separate scenarios.
- [ ] Perform screening at **registration, password change, and reset** before storing new credentials.
- [ ] Maintain an approved corpus source, update/integrity-verification workflow, and data/licensing limits.
- [ ] **Never send plaintext passwords** or full fingerprints to external APIs when the protocol only needs a prefix.
- [ ] If using range queries, handle prefix/suffix, counts, padding, timeouts, and malformed responses properly; return `BREACHED`, `NOT_LISTED`, `UNKNOWN`.
- [ ] Never use screening SHA-1/SHA-256 fingerprints as **stored password hashes**.
- [ ] Always hash accepted passwords with Argon2id/scrypt/bcrypt/PBKDF2 using a fresh salt and benchmarked cost.
- [ ] Define clear policies for `UNKNOWN`, caching/fallback/offline handling, and impact on registration/account recovery.
- [ ] Protect screening paths with rate, input-size, and concurrency limits; avoid exposing an unlimited oracle or KDF DoS.
- [ ] Never log passwords, fingerprints, account-linked prefixes, hashes, tokens, or sensitive request bodies.
- [ ] User feedback explains why to choose a **unique** password without claiming the account was compromised without evidence.
- [ ] Enforce MFA/passkey policies, credential-stuffing detection, and username-enumeration defenses on login flows.
- [ ] Maintain an incident response, forced reset, session revocation, and communication plan for real DB/hash breaches.
- [ ] Never attempt to reverse old hashes for bulk screening; screen active passwords only when processed with valid justification.
- [ ] Test offline lists, range APIs, `count=0` padding, network failures, Unicode, concurrent change/reset, OOM, and log redaction.

**Conclusion:** A **breached password** is no longer a trustworthy secret, even if it looks complex or is stored with a strong password KDF. Screening breached passwords reduces selection of secrets adversaries already know or try first; **Argon2id/scrypt/bcrypt/PBKDF2 with proper salts and costs** raises the cost of guessing if hashes are stolen. A secure design combines both with **unique passwords, MFA, login controls, privacy-preserving screening, solid reset flows, and incident response**, remembering that “not found” is never a guarantee that a password has never been breached.
