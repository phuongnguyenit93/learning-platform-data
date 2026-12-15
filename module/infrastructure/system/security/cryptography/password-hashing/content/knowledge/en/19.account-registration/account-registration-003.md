# Compromised Password Screening During Account Registration

Users may choose a password that is long and looks complex yet has already appeared in data breaches. When that happens, adversaries can include that password in a pre-built guessing list. **Properly configured Argon2id, scrypt, bcrypt, or PBKDF2** makes each hash attempt resource-intensive, but it cannot turn a password already known to many attackers into an unpredictable secret. Therefore, **compromised-password screening** is an essential step during registration, password change, and password reset.

The purpose of screening is not to prove that a password is “guaranteed safe.” It rejects choices already known to be high risk so the user selects a unique password or random passphrase instead. After passing screening, the application must still **generate a unique random salt, hash with a dedicated password hashing algorithm, store the verifier rather than the plaintext password**, and protect the login flow with MFA, rate limiting, session management, and backup protections.

This lesson focuses on **how to build compromised-password screening without creating an additional leak path for the password being checked**: selecting data sources, local lookups or partial-hash sharing mechanisms, handling service errors, user experience, and integration with password hashing.

## 1. What Counts as a “Compromised” Password?

A password can be considered worthy of blocking when **the password value or a value derived from it** appears in a dataset of passwords collected from breaches. For example, a common password like `123456789` may be tried very early by adversaries, even if the current account has never been breached.

Distinguish the following situations:

| Situation | Reasonable Conclusion | What Must Not Be Concluded |
| --- | --- | --- |
| Chosen password appears in a trusted compromised-password list | High-risk choice; should reject and ask for another password | Do not claim this specific account has already been hacked |
| Password not found in the active list | No match within the **scope of the searched dataset** | Does not guarantee the password has never leaked elsewhere |
| User reuses a password from another service | Risk of **password reuse** and credential stuffing | Not necessarily evidenced in published breach lists |
| Short, guessable password not yet on the list | Can still be a weak choice requiring enforcement by password policy | Must not infer it is strong solely from a negative lookup |
| The application's own hash data is stolen | Risk of offline guessing by adversaries | Does not automatically mean all passwords have been recovered |

**A compromised password** is not synonymous with a **compromised password hash**. A database dump containing salted Argon2id hashes may be stolen, yet adversaries still have to guess to find original passwords. Conversely, a password appearing in a recovered or published password corpus can be tried immediately in an attack targeting your system.

### Why Is Slow Hashing Alone Not Enough?

Suppose someone picks a very common password. A unique salt prevents reusing identical hash computations across records; Argon2id makes a single attempt expensive in RAM and time. However, if an adversary tries that password first, they need **very few computations**. A long, randomly generated, unbreached, and non-reused password is far harder to guess, even under the same hashing algorithm.

Compromised-password screening is thus **a step in the secret-selection policy**, not a substitute for password hashing.

## 2. When Should Screening Occur?

The policy should apply whenever **a user sets or changes a password**, rather than checking only once at registration.

| Moment | Action Required | Notes |
| --- | --- | --- |
| New account registration | Check password against blocklist and input rules before saving verifier | Do not create an account with a blocked password and consider screening complete |
| Password change after login | Check the new password; keep the old password if the change fails | Re-authenticate the user when necessary and never log old/new passwords |
| Password reset via recovery flow | Check the new password before completing the reset | Reset tokens must be time-limited, single-use, and never leaked in logs |
| System-generated temporary password | Prefer generating strings with sufficient entropy via CSPRNG and short lifetimes | Do not rely on common-password lists as a substitute for randomness |
| High-risk account detected | Consider requiring a password change under incident response policy | Original passwords cannot be deduced from stored password hashes alone |

Forcing users to **change passwords periodically without cause** does not inherently outperform compromised-password screening. Prioritize changes upon signs of compromise, breached passwords, recovery requests, or specific risk events.

### Sequence in the Registration Flow

```mermaid
flowchart TD
    A[User enters password during registration] --> B[Validate input, Unicode, and byte limit]
    B --> C[Apply consistent normalization policy if any]
    C --> D[Check local blocklist / contextual data]
    D --> E{Matches blocklist?}
    E -->|Yes| F[Prompt to choose another password, do not save verifier]
    E -->|No| G[Check compromised passwords against selected source]
    G --> H{Result?}
    H -->|Compromised| F
    H -->|Not found| I[Hash with Argon2id using unique random salt]
    H -->|Indeterminate| J[Handle error per policy, do not treat as passed]
    I --> K[(Store hash, parameters, and metadata)]
    K --> L[Proceed to email verification / activation per design]
```

Do not send password lookup requests directly from the browser to an external provider without clearly evaluating **what data and metadata may be exposed**, as well as CORS controls, telemetry, IP addresses, and query timing. A dedicated backend service or local list helps centralize privacy controls, service authentication, and traffic limits.

## 3. Password Blocklists: Rejecting Known Weak Choices

A **blocklist** is a set of passwords an application forbids for registration or setting a new password. It can combine:

- Passwords that have appeared in reputable breach datasets.
- Overly common or easily guessable passwords.
- Variants clearly tied to user context, such as a password identical to the email or account identifier; when evaluating contextually, apply clear rules without collecting unnecessary personal data.
- Known default passwords for the application or related device types.

If a password matches the blocklist, **reject it immediately at password setup**, with a clear explanation and guidance on choosing another password.

### Do Not Treat “Uppercase, Lowercase, Digits, and Special Characters” as a Substitute

Transformations like `Password123!` can pass character-composition checks yet still sit among easily guessed candidates. Conversely, a long passphrase of **independently and randomly chosen** words can be convenient and hard to guess despite lacking multiple character classes.

Policy should prioritize:

1. Passwords or passphrases of sufficient length for the product and authentication assurance level.
2. Screening against a blocklist of common/compromised passwords.
3. Allowing password managers to generate random passwords, allowing paste, and not forcing calendar-based password rotation.
4. Never silently `trim`, strip diacritics, lowercase, or truncate passwords without a consistent verification policy.

### Blocklists Need to Be Practical, Not Infinite

Too small a list misses many common passwords. A huge list can increase storage, synchronization, and lookup costs. Balance appropriate size, legitimate data sources, regular updates, false-negative rates, and lookup efficiency. The goal is to **block values adversaries are highly likely to try**, not to prove every string absent from the list is safe.

## 4. Three Ways to Implement Lookups

| Deployment Approach | Data Leaving Registration Infrastructure | Advantages | Limitations to Control |
| --- | --- | --- | --- |
| **Local blocklist** | No password or lookup value sent externally | Full privacy control, low latency, no external API dependency | Requires data updates, storage, and reliable distribution |
| **Hash-prefix lookup (k-anonymity / range lookup)** | Sends only **a prefix** of the lookup hash, never the plaintext password | Avoids downloading the full dataset and reduces direct secret exposure | Provider still sees prefixes and IP/metadata if called directly; not absolute privacy |
| **Internal screening service via API** | Password or representative value enters internal service depending on design | Centralizes audits, updates, and policies | Must restrict logs, permissions, TLS, and avoid becoming a “password collection store” |

An application may combine a **local blocklist for common passwords** with a larger dataset for checking breached passwords. The combination depends on SLAs, data security, source terms of service, and operational budgets.

**Do not call external APIs with plaintext passwords**, pass passwords in query strings/URLs, log prepared lookup data, or transmit full unsalted hashes unless firmly justified by privacy protections and design requirements.

## 5. How Hash-Prefix Lookup Works

A common protocol for compromised-password screening is **k-anonymity-style range lookup**. Typical operation of the Pwned Passwords service is:

1. The application computes **SHA-1 over the bytes of the password under check** per the lookup protocol.
2. Represent the SHA-1 digest as **40 hexadecimal characters**.
3. Split into the **first 5 hex characters** (*prefix*) and the **remaining 35 characters** (*suffix*).
4. Send the **prefix** to the range lookup endpoint—never send the password and never send the full digest.
5. The service returns multiple lines formatted as `SUFFIX:COUNT` for digests sharing that prefix.
6. The application searches the response for its suffix. If a matching entry has a positive frequency, the password is treated as present in the blocked dataset.

```text
Password to check
      |
      v
SHA-1(password bytes) -> 40 hex chars
      |
      +-- first 5 chars (prefix) ---------> Range endpoint
      |
      +-- last 35 chars (suffix)          |
                                          v
                                     Suffix:Count
                                          |
                        Compare suffix on application side
                                          |
                               Compromised / Not found
```

Illustrative mock structure:

```text
SHA-1 HEX:  ABCDE01234567890123456789012345678901234
PREFIX:     ABCDE
SUFFIX:          01234567890123456789012345678901234

Mock response:
01234567890123456789012345678901234:42
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:5
```

The strings above illustrate only the **5/35-character split**, not actual breached password data. The number `42` is a synthetic example value and does not assert any real password appeared 42 times.

### SHA-1 Here Is Not a Password Storage Algorithm

In this lookup protocol, SHA-1 is used solely to **index into** a dataset already stored as SHA-1 digests. Using SHA-1 at that step **does not** permit an application to store `SHA1(password)` as its password verifier.

To store login accounts, you must still use a **dedicated password hashing algorithm with a unique random salt and appropriate work factor**, such as Argon2id. A fast hash is insufficient to slow down offline guessing if the DB is stolen. The two operations have completely different purposes:

| Purpose | Data / Model | Tool |
| --- | --- | --- |
| **Screening compromised passwords** | Digest representation defined by blocklist source protocol | SHA-1 solely to compute search prefix/suffix |
| **Storing account verifiers** | Random salt and work factor to resist offline guessing | Appropriate Argon2id/scrypt/bcrypt/PBKDF2 |
| **Verifying passwords on login** | Match candidate against stored verifier | Standard `verify` function or mechanism of password KDF |

### k-Anonymity Does Not Mean Absolute Privacy

Sending the first 5 hex characters does not reveal the full digest and does not transmit the plaintext password. However:

- The provider still learns the **queried prefix**, network origin, timing, and request frequency within the real protocol scope.
- Over a small set of candidate passwords, an adversary with additional context may infer groups of passwords likely being checked.
- If the client calls directly, IP addresses and session characteristics can be linked to requests.
- An intermediary service can cache by prefix and consider protocol padding options if supported by the source, while understanding privacy limits and testing behavior.

Therefore, k-anonymity **reduces** the secret information transmitted, but does not offer a cryptographic proof that the provider cannot infer anything. In high-privacy environments, a local list or controlled internal proxy/screening mechanism may be preferable.

## 6. Unicode Rules and Input Data

Users may choose Vietnamese passwords with diacritics, non-ASCII characters, or emoji. To avoid registering one value and verifying against another, the system must clearly define **how strings are converted to bytes**.

For example:

- If the policy is **raw UTF-8**, both the screening step and the password hashing step must use the exact same bytes of the accepted string.
- If the policy is **NFC normalization before UTF-8**, normalize before checking the blocklist **and** before creating the verifier, and apply the exact same rule at login.
- Do not add `lowercase`, `trim`, diacritic stripping, or homoglyph replacement solely to increase blocklist matches; arbitrary transformations alter the registered secret.
- Check input size in UTF-8 bytes to prevent oversized strings from being passed/converted, without silently truncating passwords.

Note that a compromised-password dataset may have been built from raw bytes or varying input conventions. **Not found** in one list does not guarantee a related variant has not been leaked. Conversely, trying hundreds of arbitrary mutations in the app can inflate lookup costs and confuse users. Screening policies must be clearly documented and tested uniformly.

### Never Pass Stored DB Password Hashes to a Lookup Service

A stored Argon2id hash contains a salt and cost parameters; it is **not the SHA-1 value of the original password** required by a prefix lookup source. The original password cannot be derived from an Argon2id string for screening.

This also explains why, when checking passwords of existing accounts, systems typically must wait for **the user to re-enter the password** during a valid verification step, or trigger an appropriate password reset workflow, rather than trying to extract passwords from a hash database.

## 7. Python Example: Checking Passwords with a Local List

The first example merely illustrates a tiny local blocklist. In production, the data source must have reliable update and review processes; **do not** treat three sample entries as an adequate list.

```python
import unicodedata

BLOCKED_EXAMPLES = frozenset({
    "password",
    "123456789",
    "qwerty123",
})

MAX_PASSWORD_BYTES = 1024


def prepare_password(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("Password must be a Unicode string")

    # Illustrative policy: NFC normalization, no trimming or casefolding.
    prepared = unicodedata.normalize("NFC", raw)
    encoded = prepared.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long")
    return prepared


def is_locally_blocked(prepared: str) -> bool:
    return prepared in BLOCKED_EXAMPLES


assert is_locally_blocked(prepare_password("password"))
assert not is_locally_blocked(
    prepare_password("Ví dụ mật khẩu chưa có trong tập mẫu")
)
```

**Key takeaway:** a membership check does not turn a password into an unpredictable value. A useful local list must be sufficiently representative and kept current; `prepare_password` must match the preprocessing policy of the actual password hashing flow.

A large blocklist can use efficient search structures, local storage mechanisms, indexes, or versioned datasets. If hashes are used for internal indexing, know the exact byte representation and never treat that index as a safe password verifier to store in the account database.

## 8. Python Example: Range Lookup Without Sending Plaintext Passwords

The next example illustrates the SHA-1 prefix lookup algorithm. To keep the code safely testable, the function fetching the range response is **injected** as a dependency. The snippet **makes no network calls**, prints neither passwords nor digests, and does not persist lookup hashes.

```python
import hashlib
import string
from typing import Callable


class ScreeningUnavailable(Exception):
    """The screening source could not provide a reliable result."""


HEX = set(string.hexdigits)
MAX_RANGE_RESPONSE_CHARS = 2_000_000


def sha1_prefix_and_suffix(prepared_password: str) -> tuple[str, str]:
    # Use SHA-1 ONLY for LOOKUP in a compatible digest dataset;
    # DO NOT use the SHA-1 result to store a password verifier.
    digest = hashlib.sha1(
        prepared_password.encode("utf-8")
    ).hexdigest().upper()
    return digest[:5], digest[5:]


def find_occurrence_count(response: str, wanted_suffix: str) -> int:
    if not isinstance(response, str):
        raise ScreeningUnavailable("Invalid range response")
    if len(response) > MAX_RANGE_RESPONSE_CHARS:
        raise ScreeningUnavailable("Range response is too large")

    matched_count = 0
    for line in response.splitlines():
        suffix, separator, count_text = line.partition(":")
        if (
            separator != ":"
            or len(suffix) != 35
            or any(ch not in HEX for ch in suffix)
            or not count_text.isdecimal()
        ):
            raise ScreeningUnavailable("Malformed range response")

        if suffix.upper() == wanted_suffix:
            matched_count = int(count_text)

    return matched_count


def is_compromised(
    prepared_password: str,
    fetch_range: Callable[[str], str],
) -> bool:
    prefix, suffix = sha1_prefix_and_suffix(prepared_password)
    # fetch_range is integrated on the backend and receives only the 5-char prefix.
    try:
        response = fetch_range(prefix)
    except Exception as exc:
        raise ScreeningUnavailable("Range lookup failed") from exc

    return find_occurrence_count(response, suffix) > 0


def fake_range_service_for_test(prefix: str) -> str:
    # Test fixture: pretends a specific password exists in the dataset.
    # NOT real data from any service.
    expected_prefix, expected_suffix = sha1_prefix_and_suffix(
        "password"
    )
    if prefix == expected_prefix:
        return f"{expected_suffix}:42"
    return "A" * 35 + ":0"


assert is_compromised("password", fake_range_service_for_test)
assert not is_compromised(
    "Một mật khẩu thử nghiệm khác",
    fake_range_service_for_test,
)
```

Explanation:

- Only `prefix` (5 hex characters) is passed to `fetch_range`. Neither the password value nor the 35-character suffix **is transmitted** in this illustrative lookup mechanism.
- The service returns the suffix list for a prefix; the application **compares locally**.
- `COUNT > 0` means there is a match in the returned data; that count **is not a measure of entropy** and does not confirm any specific account was breached.
- If the response is malformed, oversized, or the lookup fails, the function raises `ScreeningUnavailable` instead of returning `False` as if the password had passed screening.
- With real data, enforce TLS, timeouts, retry counts, response size limits, caching, privacy policies, and source terms of service. The fetcher layer must restrict endpoints, prevent unwanted SSRF/redirects, and avoid logging requests carrying secrets.

**Example limitations:** the parser uses a simple `SUFFIX:COUNT` rule and coarse limits for illustration. Providers may update protocols, return other headers/formats, or include padding data; production code must follow the current documentation of the chosen service. Do not use demo snippets as a complete production HTTP client.

## 9. Combining Screening with Argon2id Hash Storage

Only after a password passes screening should the application create and store a password verifier. **Never store the range-lookup SHA-1 digest in the accounts table**, and never store the normalized password in plaintext.

The snippet below connects the helper functions from Sections 7–8 with `argon2-cffi`. It focuses solely on processing order and omits database connections or complete identity registration.

```python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type


class PasswordNotAllowed(Exception):
    pass


@dataclass(frozen=True)
class RegistrationResult:
    password_hash: str
    input_policy: str


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB example, must benchmark
    time_cost=3,
    parallelism=1,
)


def create_password_verifier(password: str, fetch_range) -> RegistrationResult:
    prepared = prepare_password(password)

    if is_locally_blocked(prepared):
        raise PasswordNotAllowed("Choose another password")

    if is_compromised(prepared, fetch_range):
        raise PasswordNotAllowed("Choose another password")

    # Random salt generated by PasswordHasher; plaintext password is not stored.
    return RegistrationResult(
        password_hash=hasher.hash(prepared),
        input_policy="nfc-utf8-v1",
    )


# Runs against fake service without network access.
try:
    create_password_verifier("password", fake_range_service_for_test)
except PasswordNotAllowed:
    pass  # Expected: password was blocked
else:
    raise AssertionError("Compromised password must be rejected")
```

In a real environment:

1. **Validate password input before the KDF** with reasonable length limits and no silent truncation.
2. **Check the blocklist and compromised source** using the exact same Unicode normalization that the verifier will use.
3. **Only after a valid result**, generate the verifier with the configured and benchmarked password hashing algorithm.
4. **Persist in the DB using appropriate transactions** to avoid creating an account or changing a password in an unscreened state.
5. Enforce tokens/sessions, email verification, anti-abuse, and rate limiting per application requirements; compromised-password screening does not replace them.

### Distinguishing Three Data Types

| Type | Stored in Account DB? | Reason |
| --- | --- | --- |
| Plaintext or NFC-normalized password | **No** | Direct user secret |
| SHA-1 of password used for lookup | **No** | Fast lookup value, not a safe verifier against brute force |
| Argon2id verifier with salt, parameters, and hash | **Yes**, with restricted access | Used to verify passwords on subsequent logins |

## 10. Handling Screening Service Unavailability

Systems can fail during lookup due to network loss, slow providers, exceeded rate limits, or corrupted datasets. Do not automatically treat every failure as “no compromised password.”

Operational options to weigh by risk level:

| Policy | Behavior When Screening Fails | Trade-off |
| --- | --- | --- |
| **Do not complete password setup until screened** | Return a service-temporarily-unavailable message and allow retrying later | Protects screening requirement but impacts availability |
| **Use an approved internal cache or blocklist** | Look up against stored dataset with version and validity window | Increases availability, though data may lag slightly behind latest breaches |
| **Allow operation in pending-screening state** | Do not enable login with unverified password; complete after screening or require re-selection | More complex; requires state lifecycle design and session protection |
| **Ignore failed source and treat password as passed** | Proceed with registration/password change without noting missing data | May violate control policy; should not be treated as a successful check |

If organizational policy mandates screening at password setup time, the safe approach is **not confirming completion until screening succeeds**. If a product uses an approved fallback mechanism, document which dataset is used, its freshness timestamp, and how screening is reconciled later.

### UI on Service Errors

Helpful message:

> **Unable to verify this password right now. Please try again later.**

Do not say “Your password is safe” when the lookup did not finish. Also avoid returning library exceptions, raw SHA-1 digests, internal URLs, or secret-manager details to the frontend.

Retries must use bounded timeouts and backoff; do not let a single registration request trigger dozens of API calls and cause cascading overload. Monitor unavailability rate, latency, cache hit rate, and provider errors so operations can respond.

## 11. User Experience When a Password Is Blocked

A message should not shame, judge, or make users wonder “was my old account hacked?”.

Example:

> **This password has appeared in known data breaches or is too common. Please choose a different password that you have not used on another account.**

The message should help users **make a new choice**, rather than vaguely saying “Password is not strong enough.” Suggest using a password manager to generate a unique password or a long passphrase built from random choices.

Avoid:

- Naming a specific breach or associated email address if the dataset does not prove it or the user lacks authorization to know.
- Displaying occurrence counts as if they represent an exact probability of compromise.
- Simply asking to append `!` or swap `a` for `@`; simple variations often remain easily guessable.
- Enforcing arbitrary character-composition rules while still allowing compromised passwords.
- Automatically modifying or rewriting the password the user entered.
- Disabling paste in password fields, which hinders password managers.

If the user's identifier is not yet verified, the UI should avoid leaking information about **whether the identifier already has an account**. Password screening should be independent of whether an email exists, and the registration flow must have dedicated anti-enumeration controls.

## 12. Screening Existing Accounts and Future Breaches

A password might not be on a list at registration time yet be added after a later breach. That is why **data updates and response policies** are required.

### Can You Scan the Entire Hash DB to Find Who Uses a Compromised Password?

**You cannot perform standard lookups directly from stored password hashes.** Salted, work-factored Argon2id/scrypt/bcrypt/PBKDF2 hashes are not the digests used in blocklist sources. The system does not know original passwords, and should not try to decrypt or guess users' passwords to do so.

Viable options:

- Screen when users enter their passwords during legitimate **password change, reset, or login** flows per established policy and privacy rules, then require a password change if detected.
- Upon concrete indicators of compromise, require resets for affected account cohorts per incident response procedures.
- Use account- or service-level threat intelligence when justified, without inferring passwords from hashes.
- Strengthen MFA protections, anomalous login detection, and rate limiting.

In the login flow, when a candidate password is **verified correct yet compromised**, you can transition the user into a forced password-change state before granting full privileges. Protect the password-change flow with MFA or additional verification where appropriate, and avoid exposing account status to unauthenticated callers.

**Upgrading hash parameters** is distinct from compromised-password screening. Rehashing a compromised password with a higher Argon2id cost **does not make that password secret again**. The user must choose a new password if the secret is already known to multiple parties.

## 13. Protecting Privacy, Traffic, and Data Sources

A newly entered password is a sensitive secret. When checking external sources, evaluate:

- **Execution location:** browser, backend, internal proxy, or standalone service; what data crosses each boundary.
- **Transport security:** TLS, statically configured endpoints, redirect controls, timeouts, and outbound policies.
- **Logs and telemetry:** never store passwords, normalized forms, full SHA-1 digests, suffixes, tokens, or request bodies. Prefixes may be temporarily cached intentionally, while still assessing metadata correlation risks.
- **Caching:** if caching responses by prefix, define TTL/version, capacity, and refresh policy; never cache keyed by plaintext password.
- **Data source:** provenance, terms of use, update cadence, quality, and legal/privacy constraints of the password corpus.
- **Anti-abuse:** limit lookup counts and registration volume; do not expose an endpoint allowing outsiders to use your service as an unrestricted password-check oracle.
- **Operational safety:** handle source outages, malformed or oversized responses, concurrency limits, and latency monitoring.

If storing a local blocklist snapshot, protect download and update pipelines against malicious tampering, verify integrity with appropriate mechanisms, and keep the dataset out of public logging systems. The compromised-password list itself is not data an application should display or redistribute to users.

## 14. Common Implementation Mistakes

| Mistake | Why Dangerous or Inaccurate? | Fix |
| --- | --- | --- |
| Storing `SHA1(password)` in the DB because SHA-1 was already computed for lookup | SHA-1 is too fast and lacks salt/work factor for password storage | Use SHA-1 only per lookup protocol; store Argon2id/scrypt/bcrypt/PBKDF2 |
| Sending plaintext passwords or full SHA-1 digests to a range API unnecessarily | Increases shared secret surface and telemetry risk | Send only the protocol prefix, or use an internal blocklist |
| Assuming k-anonymity hides all information | Network metadata and prefixes remain observable | Assess privacy, proxy/caching, and trust boundaries |
| Treating API errors as `False` = “not compromised” | Bypasses screening silently without tracking | Distinguish **not found** from **unable to check** |
| Screening after saving and activating the new password | Leaves a window where the account uses a blocked password | Screen before confirming the operation; use proper transactions |
| Screening only at registration, skipping change/reset | New passwords set in other flows may be compromised | Apply the same policy whenever any new password is set |
| Logging passwords or full SHA-1 digests for debugging | Creates a secondary leak source | Log filtered metadata/status only; never store lookup secrets |
| Treating “not found” as proof of strength | Blocklists do not cover every leaked secret | Combine entropy, unique passwords, MFA, and password hashing |
| Lowercasing/stripping diacritics before lookup while hashing original string | Lookup and stored secret diverge in meaning | Use one versioned input policy applied uniformly |
| Only forcing a special character when a password is blocked | Can yield equally guessable variants | Encourage a completely new password or random passphrase |
| Trying to crack original passwords from an Argon2id DB | Plaintext is unavailable; guessing increases risk | Screen only on valid user password input or require resets |
| Returning raw breach-source data to users | Unnecessary exposure and potential policy violation | Display a concise notice that the password must be replaced |

## 15. Testing the Full Registration Workflow

| Test Case | Expected Outcome |
| --- | --- |
| Password in local blocklist | Rejected before generating hash/verifier |
| Password in range response with `COUNT > 0` | Rejected; password not written to logs |
| Not found in dataset | Proceeds if other policies pass; does not claim “guaranteed safe” |
| Range endpoint times out or returns malformed data | Distinct `UNAVAILABLE` state; not treated as a negative match |
| Matching prefix but different suffix | Not blocked merely because other passwords share the prefix |
| Precomposed vs. combining Unicode passwords under NFC policy | Lookup and verifier creation receive the exact same normalized string |
| Password with leading/trailing whitespace | Not silently trimmed unless policy allows |
| Password exceeding byte limit | Controlled input rejection; no silent truncation |
| Two verifiers created for the same unblocked password | Hashes differ due to unique random salts |
| Blocklist dataset updated | Service picks up the new version per update workflow |
| Rapid automated registration attempts | Rate limiting and concurrency caps hold; secrets not logged |
| Password change resulting in `COMPROMISED` | Old password not overwritten; user prompted for a new password |
| Password reset while screening source unavailable | Check not marked successful; handled per fallback policy |
| Logging into an existing account | Password verification uses stored Argon2id/legacy hash, never SHA-1 lookup |
| Telemetry and HTTP logs inspection | No passwords, full SHA-1 digests, suffixes, or unnecessary salts/hashes |

### Testing with Synthetic Data, Not Customer Passwords

Use a **fake range provider** with controlled prefixes, suffixes, fake counts, and deliberate faults. Do not use real passwords or production dumps in unit tests. For live integration tests, test in staging with access controls, verify protocol compatibility, and respect service terms.

To test error handling, simulate: HTTP timeouts, provider rate limits, empty responses, malformed lines, oversized bodies, and high concurrency. To verify zero leakage, inspect HTTP access logs, exception monitoring, frontend analytics, session replay, and request-body capture tools.

## 16. Case Studies

### Scenario A — Screening “Passed” Yet Password Is Still Weak

Someone registers with a very short, guessable password absent from the active breach list. The team displays “Your password is completely safe.”

**Question:** Should that conclusion be presented?

**Hint:** No. A negative lookup only indicates absence from the checked dataset. Evaluate length policies, guessability, password managers, and additional defense layers; avoid unfounded guarantees.

### Scenario B — Misusing SHA-1

An app computes SHA-1 for lookup and then saves that exact SHA-1 value in the users table because “it's already hashed.”

**Question:** What is wrong?

**Hint:** Lookup SHA-1 is a fast index, not a dedicated password hashing mechanism. If the DB leaks, attackers can test passwords rapidly. You must create an Argon2id/scrypt/bcrypt/PBKDF2 verifier with a unique salt and proper work factor.

### Scenario C — Range API Fails Yet Registration Completes

The network path to the screening source fails. The backend catches the exception, returns `is_compromised = False`, and lets the user finish setting the password.

**Question:** Why is this a policy error?

**Hint:** “Unable to check” differs from “no match found.” Record an unavailable state, use an approved fallback, or pause password setup completion rather than reporting that screening passed.

### Scenario D — Overestimating k-Anonymity

The team assumes that because only 5 hex characters of SHA-1 are sent, no provider can glean any user-related information.

**Question:** What else needs to be considered?

**Hint:** Prefixes, timing, and network origin remain observable. Assess metadata correlation, caching/proxying, privacy, and risks of calling directly from the client.

### Scenario E — Dataset Updated After Registration

A password was accepted yesterday, but today a new source lists it in a breach corpus. The DB stores only salted Argon2id hashes.

**Question:** Can you immediately identify every account using that password from stored hashes alone?

**Hint:** You cannot look them up directly with salted hashes as you could with raw password SHA-1. Rely on screening when users re-enter the secret during verification, password reset workflows, or appropriate incident intelligence; never store plaintext passwords to make scanning convenient.

### Scenario F — Prompt Accidentally Encourages Password Reuse

The UI rejects a compromised password and suggests “append 2026! to the end to continue.” The user does exactly that.

**Question:** Is that a good suggestion?

**Hint:** No. Simple variations on an old password are often easily guessed. Guide users to create **an entirely new, service-unique password**, preferring a password manager or randomly generated passphrase.

## 17. Production Rollout Checklist

1. **Define policy:** which password categories are rejected, which data sources are trusted, scope, and update cadence.
2. **Apply at every password-setting point:** registration, change, and reset; do not check only at login.
3. **Protect inputs:** handle Unicode passwords under a consistent policy; enforce byte limits without arbitrary truncation or trimming.
4. **Choose lookup architecture:** local list, controlled range lookup, or internal service; evaluate privacy and metadata.
5. **Keep secrets internal:** never transmit plaintext passwords or full digests when the protocol needs only a prefix.
6. **Distinguish states clearly:** `COMPROMISED`, `NOT_FOUND`, `UNAVAILABLE`; never turn timeouts into negative matches.
7. **Enforce execution order:** store the verifier only after screening completes per policy; never create a login-capable state with an unapproved password.
8. **Hash properly:** Argon2id or suitable password hashing algorithm with unique salt, benchmarked cost, and metadata for verify/rehash.
9. **Provide helpful messaging:** ask for a new password, encourage password managers, and never suggest predictable mutations.
10. **Protect the login flow:** TLS, rate limiting, MFA, sessions, and account recovery; never rely on a blocklist as the sole security layer.
11. **Avoid new secret stores:** strip passwords and full lookup digests from logs, telemetry, unauthorized caches, crash dumps, and debug tools.
12. **Operate within bounds:** timeouts, retry/backoff, appropriate caching, traffic limits, dataset updates, and screening health monitoring.
13. **Protect existing data:** screen legacy users only upon valid user-entered passwords or appropriate incident events; never attempt to reverse password hashes.
14. **Test multiple paths:** matched, unmatched, errors, Unicode, hash migration, metadata leakage, and peak load conditions.

**Compromised-password screening reduces the likelihood of users starting with a secret already known to adversaries or trivially guessable.** It must be integrated without exposing the checked password: use an internal blocklist or information-minimizing lookup mechanism, handle errors intentionally, and never store the lookup SHA-1 result as a password verifier. Beyond this step, systems still require unique random salts, a password hashing algorithm like Argon2id with appropriate cost, hash upgrade capability, and independent login protections.
