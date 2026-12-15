# Password denylist: blocking common, guessable, and breached passwords

## 1. What is a password denylist and why is it needed?

A **password denylist** (also known as a *password blocklist*) is a set of passwords or secret patterns **disallowed when setting a new password**, because they are too common, have appeared in data breaches, or are easily guessed from user/service context.

For example, an application may reject choices like `123456`, `password`, a password previously recorded in a breach dataset, or a string combining the service name with a predictable year. **These are illustrative examples**, not a complete list: a real-world denylist requires maintained data sources and testable rules.

A denylist serves a different goal from a password hashing algorithm:

- **Denylist:** evaluates whether the **secret a user intends to choose** should be accepted.
- **Password KDF:** after a secret is accepted, derives a *password verifier* resistant to offline guessing via Argon2id, bcrypt, scrypt, or PBKDF2 with an appropriate salt and work factor.
- **Rate limiting/MFA:** reduces the risk of online guessing and unauthorized account access after credentials exist.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, a denylist is a **pre-storage defense layer** aimed at stopping users from picking secrets that an attacker would try at the very top of a guessing list.

> **Core principle:** A password **present on the denylist** must be replaced during credential creation/change/reset per policy. A password **absent from the list** does not automatically become strong; it must still be stored using a salted, cost-configured password KDF, transmitted over TLS, and protected at login.

## 2. Threat model: why high cost alone is not enough

When a database containing password hashes leaks, attackers can test candidate passwords **offline**. They do not have to send each guess to the login API, so system rate limits or CAPTCHAs do not throttle work against the stolen copy.

Suppose an account uses a password sitting at the **first position** of a guessing list. Even though Argon2id forces an attacker to spend much more CPU/RAM per guess than SHA-256, they may only need **one attempt** against that account.

~~~mermaid
flowchart TD
    A["Attacker holds a copy of verifier and salt"] --> B["Tries common/breached passwords first"]
    B --> C["Computes exact KDF with record's salt and cost"]
    C --> D{"Match?"}
    D -->|"Yes"| E["Password may have been guessed"]
    D -->|"No"| F["Tries next candidate"]
    F --> C
~~~

| Defense layer | What risk does it reduce? | What it cannot solve alone |
| --- | --- | --- |
| **Denylist** | Prevents selecting known common/breached or overly predictable passwords | Does not prove unlisted passwords have high entropy |
| **Unique random salt** | Causes identical passwords to produce different hashes across records, thwarting shared precomputed tables | Does not prevent attackers from testing candidates against a leaked salt |
| **Argon2id/scrypt/bcrypt/PBKDF2** | Increases the cost of each offline password guess | Common passwords are still tried first |
| **MFA/passkey** | Reduces reliance on a single password if guessed or reused | Does not make weak password hashes strong |
| **Rate limiting, monitoring** | Mitigates online API guessing and endpoint abuse | Does not throttle attempts against a stolen database |

**Denylists and KDFs complement each other.** Running a denylist and then storing `SHA256(password)` is still wrong because an unlisted password can be cracked with high-speed tools. Increasing KDF cost while accepting every breached password also fails the prevention goal.

## 3. What should a denylist contain?

A sound policy includes more than a handful of strings like `123456`; it can combine multiple sources:

| Source | Example data types | Benefits | Notes |
| --- | --- | --- | --- |
| **Breached passwords** | Values observed in compromised credential datasets | Blocks secrets attackers have typically already added to guessing lists | Must come from lawful, trustworthy sources, stay updated, and protect downloaded data |
| **Common passwords** | Frequently chosen strings, keyboard walks, sequential digits | Blocks easily guessed choices even without breach evidence | Requires broad data, not just top 10 |
| **Service-context terms** | Product name, service domain, company name, and obvious variants | Blocks passwords tied directly to the login target | Avoid overly broad bans that hurt UX |
| **User-bound attributes** | Username, email local-part, display name if appropriate | Blocks passwords tied to easily known identifiers | Do not misuse sensitive info or log raw values |
| **Recognized predictable patterns** | Repeated characters, sequential keyboards, common mutations | Reduces some weak secrets absent from exact lists | Do not assume a few regexes can replace a breached-password corpus |

### Are previously breached passwords and weak passwords the same?

Not completely:

- A **breached password** may look long and complex, yet attackers already have it in their guessing sets. If reused across services, credential stuffing can succeed.
- A password **not in breached sources** can still be weak because it is simple or tied to the username.
- A long, randomly generated password may not match a denylist; that **does not by itself confirm** it has never been breached in an uncollected source.

Therefore, treat a denylist as **exclusion evidence against choices that should not be allowed**, not an omnipotent entropy grader.

## 4. When should the denylist be checked?

The most critical moment is **when a user creates a new password**:

1. Account registration with a password.
2. Password change within an authenticated session.
3. Password reset through an authorized recovery flow.
4. Creating or changing secondary credential passwords if supported by the product.
5. Migrating an account from another login mechanism to a local password per policy.

At these points, the application holds the **plaintext password just submitted by the user over TLS** to check before invoking the KDF. After processing, never store plaintext or pass the password into logs/background jobs.

~~~mermaid
flowchart TD
    A["User proposes new password over TLS"] --> B["Validate input bounds and length policy"]
    B --> C["Denylist: common, breached, context terms"]
    C --> D{"Accepted?"}
    D -->|"No"| E["Ask for a new password; do not create credential"]
    D -->|"Yes"| F["Password KDF with random salt and proper cost"]
    F --> G["Store verifier + algorithm/parameters"]
    G --> H["Conditionally update credential and handle sessions"]
~~~

**Never check the denylist only after saving the new password and then raise an error**, as the database could temporarily hold a disallowed credential. Define processing order and transaction conditions so no half-updated state occurs.

### Should the denylist be checked on every login?

Never replace **password verification** with a denylist check, nor run a denylist check before verification:

- At login, verify against the **account's password verifier** via the library API; entering a denylisted password **does not prove** the caller owns the account.
- For legacy systems, you may check a password immediately after it **verifies successfully** and require the user to **change their password** if it appears on an updated list, following a controlled flow.
- Never lock an account based on a **wrong password sent by a stranger**: an attacker could deliberately submit common passwords to trigger denial of service.
- If there is evidence that an account's password was compromised, policy may require a reset and session revocation independently of whether the user logs in.

**You cannot accurately check the original password against a denylist from a stored Argon2id/bcrypt/scrypt hash alone.** KDFs are designed so the application never needs the plaintext again after creating the verifier. Evaluating a stored secret requires the user to supply it again during valid authentication or via a change/reset flow.

## 5. New password evaluation workflow

A reasonable pipeline:

| Step | Goal | Notes |
| --- | --- | --- |
| 1. **Input validation** | Check data type, byte/character limits, and request format | Do not silently truncate passwords; support long passphrases |
| 2. **Baseline policy** | Check minimum length and product requirements | Do not over-rely on “upper/lower/digit/symbol” as the sole metric |
| 3. **Common/breached denylist** | Find exact matches or policy-defined variants | Specify normalization rules; version data sources |
| 4. **Contextual denylist** | Avoid passwords containing service names or easily known identifiers | Avoid overly broad rules causing false positives |
| 5. **Allow or reject** | If rejected, give a **helpful reason without leaking sensitive data** | Never include password samples in logs/analytics |
| 6. **Password KDF** | Argon2id/scrypt/bcrypt/PBKDF2 with proper salt and cost | Run only after the password passes policy; bound resources |
| 7. **Atomic save** | Store hash and metadata; update credential/version safely | Handle races when multiple password-change flows run |

Example notification:

> **This password is too common or has appeared in breached data.** Please choose another password that is long and hard to guess, ideally generated by a password manager.

Avoid vague messages like “Password is not complex enough” that give users no actionable guidance. Also avoid displaying the **breach occurrence count** or specific source unless necessary for UX and privacy.

## 6. Local list or lookup service?

Two common architectures exist:

| Approach | Advantages | Trade-offs and requirements |
| --- | --- | --- |
| **Local denylist (offline)** | No external queries when users enter passwords; predictable latency | Must download, verify, and update data; requires storage and access policies |
| **Range/k-anonymity lookup service** | Can query massive datasets without downloading everything; updated by provider | Requires external connectivity, privacy review, latency/rate-limit/availability handling, and fallback plan |
| **Probabilistic filter (Bloom filter)** | Reduces memory for membership checks over large sets | Can have **false positives**; decide whether to confirm with an exact lookup or accept false-rejection risk |
| **Hybrid** | Local list for common passwords + range lookup for large breach lists | More data sources and failure states to manage |

### When to prefer local?

Prefer local when privacy requirements are strict, you must avoid leaking **any information derived from a proposed password** externally, or the system needs resilience when the network to a lookup service is unavailable.

Local data needs:

- Lawful, trustworthy sources; never redistribute secret datasets containing user-identifying information.
- Versioning, update dates, and integrity/signature verification from a trusted source where available.
- Atomic update mechanisms, rollback to a verified version, and staleness monitoring.
- Least-privilege access; never expose source data in HTTP responses or user logs.
- Operational metrics such as size, aggregate match rate, load/update errors, and memory usage.

**A local denylist does not automatically guarantee perfect screening.** Data can still be incomplete, stale, or miss recently breached passwords.

## 7. Range lookup: reducing password exposure with external services

One pattern used in practice is **hash-prefix k-anonymity**, such as the Pwned Passwords service design. Instead of sending the raw password or its full hash, a server-side client can:

1. Compute the **SHA-1 digest** of the proposed password using a well-defined byte representation.
2. Format the digest as **40 uppercase hex characters**.
3. Send only the **first 5 hex characters** (20-bit prefix) to the range endpoint.
4. Receive the list of **hash suffixes** in that bucket, typically with recorded counts.
5. Compare the **last 35 hex characters** of its digest against the returned results to tell whether the password is listed.

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Application server
    participant R as Range service
    U->>A: Proposes password over HTTPS
    A->>A: SHA-1(password), take first 5 hex chars
    A->>R: Send digest prefix only
    R-->>A: Suffixes in bucket + occurrence counts
    A->>A: Match suffix locally; never send raw password
    A-->>U: Accept or ask to choose another password
~~~

### Why doesn't SHA-1 here contradict password hashing guidance?

SHA-1 is **not used to store password verifiers**. It only serves **membership lookup** in a breached-password dataset per the chosen protocol. Accepted passwords must still be stored using **Argon2id, scrypt, bcrypt, or PBKDF2** with appropriate salts and costs.

Do not arbitrarily replace `SHA-1` in a range protocol with SHA-256 if the provider expects SHA-1 input; queries must adhere to the API contract. Conversely, never use a single `SHA1(password)` or `SHA256(password)` as a password storage mechanism.

### Does k-anonymity hide everything completely?

**No.** A 5-hex-character prefix represents a bucket of hashes rather than a full value, reducing exposure compared to sending plaintext or the full digest. However, the provider/network path can still see the **prefix, network address, timestamp, and query frequency**; data can correlate under some threat models.

Be explicit about:

- Sending **only the prefix**; never send plaintext, full digest, email, username, or account data.
- Using HTTPS, timeouts, and trusted hosts; controlling proxies, retries, and logging.
- If the frontend calls an external service directly, the client IP address and browser info may leak further; consider querying via the backend or local data.
- You may cache results **by prefix**, not user passwords or full hashes paired with identities.
- Never infer that an absent password has definitely never been breached.

## 8. Python practice: local denylist before Argon2id hashing

The following code simulates a tiny denylist for **educational purposes**. Do not use this sample set as a production list: it lacks breadth and breached-data updates.

Here, the list is stored as **SHA-256 digests solely for pattern-match lookup**. This digest is **not a password verifier** and must not replace Argon2id. The demo checks context using a *casefold* copy **only for the denylist decision**; when generating the Argon2id hash, pass the **exact password proposed by the user**, without lowercasing it.

~~~python
# Install: python -m pip install argon2-cffi
import hashlib
from argon2 import PasswordHasher

EXAMPLE_BLOCKED = (
    "password",
    "123456",
    "qwerty",
    "matkhau123",
    "password1234",
    "password-password",
)

# Membership lookup example; NOT account storage hashes.
EXAMPLE_DIGESTS = {
    hashlib.sha256(word.casefold().encode("utf-8")).digest()
    for word in EXAMPLE_BLOCKED
}

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; must benchmark before production.
    parallelism=1,
)


def deny_reason(
    proposed: str, username: str, service_label: str
) -> str | None:
    if not isinstance(proposed, str):
        return "invalid_input"
    # Demo threshold; real products need an approved length policy.
    if len(proposed) < 15:
        return "too_short"
    if len(proposed.encode("utf-8")) > 1024:
        return "too_large"

    # Normalize only for denylist lookup, never for password KDF.
    lookup = proposed.casefold()
    digest = hashlib.sha256(lookup.encode("utf-8")).digest()
    if digest in EXAMPLE_DIGESTS:
        return "common_or_breached"

    # Illustrative context rule; enforce minimum length to curb false positives.
    context_terms = (username.casefold(), service_label.casefold())
    if any(len(term) >= 4 and term in lookup for term in context_terms):
        return "context_specific"
    return None


def hash_new_password(
    proposed: str, username: str, service_label: str
) -> str:
    reason = deny_reason(proposed, username, service_label)
    if reason is not None:
        # Never write proposed, digest, or match source to logs.
        raise ValueError("Please choose another longer, harder-to-guess password.")
    # Library generates salt; store full PHC string and metadata.
    return hasher.hash(proposed)


assert deny_reason(
    "password-password", "nguoidung", "hocvien"
) == "common_or_breached"
assert deny_reason(
    "password1234-longer", "nguoidung", "hocvien"
) is None  # Tiny sample does not catch every variant.
assert deny_reason(
    "hocvien-mat-khau-2026", "nguoidung", "hocvien"
) == "context_specific"

verifier = hash_new_password(
    "nhung-ngay-mua-ben-hang-cay", "nguoidung", "hocvien"
)
assert hasher.verify(verifier, "nhung-ngay-mua-ben-hang-cay")
~~~

**Notes on the example:**

- Rules can **miss variants**: `password1234-longer` does not match the exact denylist despite containing a common term. This demonstrates that a tiny list **cannot substitute for a real breached-password source**.
- Under exact matching alone, `password` differs from `password1`; close variants should be addressed with broad datasets or controlled supplemental policies, not arbitrary regexes blocking any string containing a common word.
- `casefold()` applies only to **lookup** in this demo. Transforming Unicode, stripping spaces, or changing case **before hashing/verifying passwords** makes distinct passwords equivalent and must be explicitly specified if a system chooses to do so.
- A SHA-256 hash of a small dictionary **does not secure the dictionary words**. Never put real user plaintext passwords in lists or logs; all examples are synthetic strings.
- The password hashing library must still verify via `verify()`; never compare passwords against hash strings using `==`.

## 9. Python practice: handling range responses without live network calls

The example below illustrates **prefix preparation** and **suffix matching** against a simulated range service. It **makes no network requests** and claims no results from a real breach database. A production network layer must enforce the API contract, TLS, timeouts, payload limits, and response format validation.

~~~python
import hashlib
import string

HEX = set(string.hexdigits.upper())


def range_query_parts(proposed: str) -> tuple[str, str]:
    digest_hex = hashlib.sha1(
        proposed.encode("utf-8")
    ).hexdigest().upper()
    return digest_hex[:5], digest_hex[5:]


def suffix_seen_in_range(
    response_text: str, expected_suffix: str
) -> bool:
    # Illustrative contract: each line is SUFFIX:COUNT.
    if len(expected_suffix) != 35:
        raise ValueError("Invalid suffix length")
    if not set(expected_suffix).issubset(HEX):
        raise ValueError("Invalid suffix encoding")

    for line in response_text.splitlines():
        suffix, separator, count_text = line.strip().partition(":")
        if separator != ":" or len(suffix) != 35:
            continue
        if not set(suffix.upper()).issubset(HEX):
            continue
        if not count_text.isdecimal():
            continue
        # API padding entries may have COUNT = 0.
        if suffix.upper() == expected_suffix and int(count_text) > 0:
            return True
    return False


test_password = "mat-khau-demo-khong-dung-that"
prefix, suffix = range_query_parts(test_password)
assert len(prefix) == 5
assert len(suffix) == 35

# Synthetic data to validate lookup logic, not a real leak.
fake_range_response = f"{suffix}:2\n" + ("A" * 35) + ":0"
assert suffix_seen_in_range(fake_range_response, suffix)
assert not suffix_seen_in_range(("B" * 35) + ":0", suffix)
~~~

When integrating a provider:

1. Query **only the prefix** using the approved endpoint/method.
2. Never send the password, **never send the full SHA-1 digest**, and never put account information in queries, headers, or telemetry.
3. Validate response size, format, suffix validity, and parsing limits to guard against malformed data.
4. Interpret **positive counts** as present in the provider's dataset; a 0 count in padding rows is **not** evidence of a breached password.
5. Handle timeouts or network failures per an explicit policy; never default to “password is safe.”

**Never use range-check results to verify login.** They only support **blocking new password proposals**; verifying an existing password at login must go through the stored password KDF.

## 10. Unicode, case sensitivity, and near variants

Normalization strongly affects both denylist matching and login behavior:

| Question | Recommended handling |
| --- | --- |
| How to match `Password` vs `password`? | Can be grouped when **blocking choices** if policy defines it, without altering password case before the KDF |
| Precomposed vs decomposed `é`? | Enforce a consistent Unicode policy; avoid changing rules after accounts already have hashes |
| Auto-trim leading/trailing whitespace? | Do not do so silently if spaces are valid password characters; doing so changes the secret |
| Block every string containing “password”? | Can spike false positives on valid long passphrases; evaluate context and dataset quality |
| Apply NFKC/casefold to all passwords before hashing? | Do not do so unless explicitly designed, tested, and covered by a compatibility plan |
| Unicode or variant usernames/emails? | Define contextual matching per policy; avoid sending PII to lookup services |

**Examples:**

- `Password123` can be blocked via common-password datasets or a case-insensitive denylist policy.
- `mat khau bi lo` is not inherently weak simply for containing spaces; evaluate length, predictability, and breach data together.
- A long user-chosen passphrase might contain a common word yet remain harder to guess than many short “complex” strings. Do not let a naive substring rule reject good choices en masse.

With **bcrypt**, many libraries have a historical **72-byte** input limit. That is another reason to favor Argon2id for new applications supporting long Unicode passphrases. Denylist checking **does not fix** bcrypt's byte limit or legacy records processed with different input rules.

## 11. False positives, false negatives, and user experience

An **incomplete** denylist can miss breached passwords (*false negatives relative to the real world*). Conversely, if a source breaks or a probabilistic filter reports membership erroneously, users can be wrongly rejected (*false positives*).

| Situation | Risk | Mitigation |
| --- | --- | --- |
| List too small | Misses most common/breached passwords | Use broad-coverage sources with an update schedule |
| Bloom filter false match | Rejects a password outside the denylist | Confirm with an exact lookup before blocking |
| Blocking any password containing a short common name | High false-rejection rate, poor UX | Set contextual thresholds and evaluate policy quality |
| Untrusted data in the list | Arbitrary rejections or malicious pipeline input | Verify sources, signatures/checksums, and format bounds |
| Range service failure | Unknown whether password appears in source | Transparent fail-safe policy; never claim “checked and safe” |
| Password does not match list | Users assume it is certified “unbreached” | Inform them only that it **passed current checks**, with no absolute guarantee |

### How should user feedback be phrased?

Good feedback is **specific** yet **reveals no secrets**:

> This password is too common or at risk of having been breached. Please choose another password you haven't used on any other service, or generate a new password with a password manager.

Avoid telling users to make tiny tweaks to a blocked password (e.g., “just add an !”)—such variants usually remain predictable. Also avoid forcing users to memorize random strings unaided; support **password managers** and long passphrases.

## 12. Privacy and safety when checking breached passwords

To check against a denylist, the application must briefly handle the **proposed plaintext password**. This is a sensitive data zone:

- Never send plaintext passwords to **third-party APIs**, logs, crash reporters, analytics, APM, or event buses.
- If using range lookup, send only the digest prefix per the verified protocol; never attach email, account ID, user IP, or user agent in custom fields.
- Use TLS for external services; verify certificates, hostnames, timeouts, and bounded retries.
- Never cache plaintext passwords or full password digests per user; cache **responses by prefix** with bounded TTL and size if policy allows.
- Avoid building denylists by harvesting real user passwords from login logs.
- Never let support/admin tools read user passwords solely because denylist checks exist; expose outcomes only at the necessary level.
- If storing source lists that may stem from incidents, comply with privacy, licensing, and data-governance requirements.

**A critical cryptographic distinction:**

| Data | Is SHA-1/SHA-256 suitable as a stored value? |
| --- | --- |
| **User passwords** (typically low entropy) | **No** — requires a salted password KDF with a work factor |
| **Breached-list lookup digests** | Acceptable under an evaluated index/range protocol, **not as a password verifier** |
| **High-entropy random tokens** | SHA-256 digests can be suitable for storing token verifiers, depending on design |

Do not confuse looking up breached passwords via SHA-1/SHA-256 with “hashing passwords with SHA-1/SHA-256 for database storage.”

## 13. Handling unavailable denylist sources

If the denylist is a mandatory control and the lookup service fails, the application must follow an **explicit policy**, not ad-hoc behavior.

Options include:

1. **Fallback local denylist:** block existing known common/breached entries, log the enhanced-source outage, and bound retries. Coverage may be lower than normal; document and monitor this clearly.
2. **Temporarily defer setting new passwords:** if policy mandates full screening and no trusted source is available, return a friendly technical error without modifying the existing credential.
3. **Allow under an approved degraded mode:** only if the organization's risk model permits it, with metrics/alerts and follow-up remediation; never assume it is “safe” by default.

Distinguish **no match** from **unable to check**. If an API times out, never treat that state as “password is definitely unbreached.” Never store plaintext to re-check in a background job; if re-checking is needed, design an authorized verification flow that retains user secrets no longer than necessary.

### Load resilience and DoS prevention

Registration/password-change endpoints can be abused by bots to trigger thousands of denylist and Argon2id operations:

- Enforce **rate limiting, size checks, and authorization** before CPU/RAM-heavy steps or external calls.
- Caching by prefix (not password) reduces range requests, but requires memory bounds and TTLs.
- Cap concurrency and timeouts on range APIs to avoid unbounded queues or exhausting connection pools.
- Run the KDF only after the new password **is accepted**, using benchmarked settings.
- Do not expose exploitable differences enabling account enumeration on public reset/change endpoints.

When raising Argon2id or scrypt work factors, test **peak RAM and concurrent KDF count**, not just single-hash latency under light load.

## 14. Updating denylists, handling old passwords, and breach incidents

Denylist sources change over time. A password accepted last year may appear in leaked data later.

**You cannot check whether all stored DB password hashes are “breached”** through a simple denylist lookup. Password KDFs do not allow recovering plaintext for every account.

Operational paths:

1. When users **change or reset passwords**, always check against the current denylist version.
2. After a **successful login** with an existing password, the application may check the validly entered secret if privacy and policy permit, then require a password change if blocked.
3. Upon receiving credential-exposure alerts with **evidence tied to specific accounts**, take appropriate action: notify, force rotation or disable the password, and review MFA/sessions.
4. With updated denylist sources, you can send **advisory password-change notices** per security strategy without claiming a specific account was compromised absent evidence.
5. Never use “rehash the same password with a higher cost” to remediate an exposed secret; **the secret must be changed** or the credential revoked.

### Upgrading hashes is not the same as checking the denylist

A bcrypt/PBKDF2/scrypt record can be migrated to Argon2id by **successfully verifying the user-entered password**, then creating a new hash with an Argon2id salt and parameters. However:

- If the input password **is on the denylist**, prioritize guiding the user to **choose a new password** instead of rehashing and continuing with the same secret.
- If a migration only raises cost, do not claim old passwords have passed quality screening.
- For compromised accounts, evaluate revoking sessions/refresh tokens and recovery channels, not just changing the storage algorithm.

## 15. Testing methodology for denylists

Implementation teams should test using **synthetic passwords and test data**, never real user passwords or leaked datasets containing identifying info.

| Test case | Expected result |
| --- | --- |
| Exact password in denylist | Rejected before storing verifier |
| Case variant covered by policy | Rejected; password is not altered before KDF |
| Password containing service name or obvious username | Rejected per configured contextual thresholds |
| Long passphrase not matching denylist | Accepted if all other requirements pass |
| UTF-8 password with diacritics/emoji | Consistent byte/character handling; no silent truncation |
| Password exceeding input limit | Controlled rejection before KDF and external lookup |
| Range API returns matching suffix with `count > 0` | Concludes present in provider set; reject per policy |
| Range API returns suffix only with `count = 0` | Padding entry not treated as breached password |
| Range API error or timeout | Follows degraded/deferral policy; never claims “safe” |
| Bloom filter reports false match | Confirmation or false-positive handling works per design |
| Denylist dataset updated | New version loaded atomically, with metadata and rollback |
| Password outside denylist | Still hashed with Argon2id/scrypt/bcrypt/PBKDF2 and fresh salt |
| High concurrent registration requests | Rate limits and KDF/lookup concurrency bounds hold within capacity |
| Failed login with a denylisted password | No account inference, no verification bypass, no victim lockout |
| Successful login with a now-blocked password | Password change occurs post-verification with session protection |
| Log/APM/analytics inspection | No plaintext, full lookup hashes, or sensitive query data present |

### Operational metrics to monitor

- New-password rejection rate **by aggregate reason group**; never log password values.
- Denylist source age and version, update failures, record count, and load success rate.
- Lookup p50/p95/p99 latency, prefix cache hit rate, and upstream timeouts/rate limits.
- Rate of degraded-path executions and create/change/reset failures due to denylist unavailability.
- CPU/RAM and concurrent KDF count on password-change paths.
- Multi-attempt metrics showing users struggling to pick passwords, to spot overly broad blocking rules.

Never turn metrics into **a database of passwords users tried**. Even a one-way digest/token of a proposed password can be dictionary-attacked if logged and linked to users.

## 16. Common misconceptions

**“A password that passes the denylist is definitely safe.”** No. Lists can have gaps; length, guessability, uniqueness, KDF strength, and login protections still matter.

**“Just enable Argon2id; no denylist needed.”** Wrong regarding common-password prevention. Cost increases the price per guess; breached passwords may be tried right at the start.

**“A denylist can replace salts.”** Wrong. Unique random salts per hash serve a separate role; the denylist only decides whether a new secret is accepted.

**“A few regexes requiring upper/lower/digits/symbols are enough.”** No. Breached passwords can satisfy formal character rules. Check common/breached sources and context.

**“Banning every string containing a denylist word is safest.”** No. Overly broad substring blocking breaks valid long passphrases and spikes false positives without catching other variants.

**“Sending plaintext passwords to a breach-checking service is mandatory.”** No. You can use local datasets or prefix-only range/k-anonymity protocols.

**“k-anonymity guarantees the provider can infer nothing.”** No. The provider still sees prefixes and network/timing metadata; assess privacy and threat models.

**“Using SHA-1 in range lookups means SHA-1 is safe for password storage.”** Wrong. Here SHA-1 is only an index lookup tool; verifiers must still use a password KDF.

**“No match from the range API means the password has definitely never been breached.”** No. Results reflect only the provider's dataset scope and point-in-time coverage.

**“If the denylist service times out, you can mark the password checked and safe.”** Wrong. That state is **unable to verify**, requiring separate policy handling.

**“A stranger entering a blocked password at login is grounds to lock the account.”** Wrong. Never let unauthenticated input trigger denial of service against the account owner.

**“Old hashed passwords can be reversed to check against updated denylists.”** Wrong. KDFs are designed not to be reversed; check on valid authentication or via reset workflows.

## 17. Password denylist implementation checklist

- [ ] Define scope: registration, password change, reset, and supported secondary credentials.
- [ ] Use reputable, updated common/breached sources with lawful usage rights and clear versioning.
- [ ] Add tested contextual rules (service name, username/email) without overly broad blocking.
- [ ] Support long passphrases and password managers; never silently truncate passwords.
- [ ] Explicitly define Unicode, casing, and byte handling at the **denylist check**, avoiding accidental password mutation before KDF.
- [ ] Check new passwords **before** creating/storing hashes; return helpful reasons without logging secrets.
- [ ] If using local sources, implement update verification, rollback, and staleness metrics.
- [ ] If using a Bloom filter, evaluate false positives and confirmation mechanisms.
- [ ] If using a range API, send only prefixes, use TLS, timeouts, bounded retries, and handle `count = 0` properly.
- [ ] Never send plaintext or account-linked full digests to providers; avoid logging prefixes alongside identities unless required.
- [ ] Define a degraded-mode policy when sources fail; never treat lookup errors as “not breached.”
- [ ] Enforce rate limiting and concurrency caps before heavy operations or network calls.
- [ ] Store accepted passwords only via Argon2id/scrypt/bcrypt/PBKDF2 with benchmarked salts and work factors.
- [ ] When upgrading legacy hashes, verify first; if the password is now blocked, guide changing to a **new secret**.
- [ ] Never lock accounts solely because an unauthenticated caller tried a denylisted password.
- [ ] Test account enumeration, concurrency, Unicode, upstream failures, false positives, and log redaction.
- [ ] When evidence of credential compromise exists, run incident response, force rotation/revocation of passwords and sessions if appropriate.

## 18. Self-check questions

1. **What is a password denylist for?** Blocking overly common, breached, or contextually guessable passwords before storing credentials.
2. **Why doesn't Argon2id automatically make `123456` strong?** Because that password may be the first candidate an attacker tries, even if each attempt is resource-intensive.
3. **Does a denylist replace salts?** No. Salts give each password hash an independent problem; a denylist filters out poor secret choices.
4. **When should denylist checks happen?** During password creation, change, or reset; for legacy credentials, they can be evaluated after successful verification to prompt rotation.
5. **Can you tell whether the original password inside an Argon2id hash is on a denylist just by reading the DB?** No. KDFs are designed so plaintext cannot be reversed.
6. **What does a range lookup typically transmit?** Under the described protocol, only the first 5 hex characters of the SHA-1 digest, not the password or full digest.
7. **Why doesn't SHA-1 in range lookups mean storing passwords with SHA-1?** Because one is a lookup index and the other is a password verifier defending against offline cracking.
8. **What does an entry with `count = 0` in a range response mean?** Likely padding; it must not be treated as evidence the password appeared in the source.
9. **When the upstream denylist is unreachable, can you report “password is safe”?** No. Follow the fallback/deferral policy and monitor errors.
10. **What is a weakness of a Bloom filter?** It can produce false matches, causing false rejections without an appropriate confirmation step.
11. **Why shouldn't you lowercase the real password before hashing just to check a denylist?** Because that alters the verified secret and can collapse distinct passwords into one.
12. **If a password is breached, is raising the work factor and rehashing the same password sufficient?** No. The breached secret must be changed or revoked; review session revocation and MFA as well.

**Key takeaway:** A **password denylist** prevents users from picking **common, breached, or guessable passwords**, which is especially critical against offline attackers prioritizing top candidates. Check the denylist **before creating a new hash**, protect plaintext during lookup, weigh local lists versus range lookups with privacy analysis, and handle unavailable sources per policy. Accepted passwords must still be stored with **Argon2id, scrypt, bcrypt, or PBKDF2** using proper salts and costs, alongside rate limiting, MFA, and session management.
