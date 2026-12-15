# K-anonymity lookup to detect breached passwords

## 1. The problem: a strongly stored password can still be breached

When building a login system, using **Argon2id**, **scrypt**, **bcrypt**, or **PBKDF2** with proper salts and costs slows down **offline guessing** if the password hash database is stolen. However, no password hashing algorithm can make a password **already exposed in another breach** secret again. Users may inadvertently pick a previously leaked password, even when our application stores hashes properly.

In the **Breached Passwords** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, we learn a technique for checking whether a new password appears in breached-password datasets: **k-anonymity lookup** (*k-anonymity range search*). Popularized through Have I Been Pwned (HIBP) **Pwned Passwords**, the client computes the password's SHA-1 **locally**, sends only the **first 5 hex characters** to the service, and matches the remainder locally against the returned list.

For example, a user proposes a password. Rather than sending that password or its full SHA-1 to a third-party server, the application sends a short **hash prefix**. The service returns all suffixes sharing that prefix; the application searches for the matching suffix in memory and makes a decision. This is a **breached-password dataset lookup mechanism**, not a password storage scheme and not proof that the password has never appeared anywhere.

### Learning objectives

After this lesson, you will be able to:

1. Explain why a **previously breached password** remains dangerous even if the system stores password hashes securely.
2. Accurately describe the flow: SHA-1 → **first 5 hex characters** → list of **35-hex-character** suffixes → local matching.
3. Distinguish the k-anonymity model from **absolute privacy** and recognize what information services or observers can still learn.
4. Implement an application-side lookup example in Python using HTTPS, timeouts, response validation, and explicit error handling.
5. Identify where to apply screening during **registration, password change, and reset**, and how to integrate it with KDFs, caching, rate limiting, and outage policies.
6. Test matches, non-matches, malformed/corrupted responses, padding data, and network failures while avoiding logging secrets.

> **Key message:** A breached-password lookup service **must never receive plaintext passwords or full SHA-1(password)**. SHA-1 in this workflow is **used solely to query public breach data**, **never as a password hash stored in the database**.

## 2. What does “breached password” mean?

A **breached password** in dataset-screening context is a password string observed in one or more leaked or aggregated data sources. That differs from having evidence that **a specific account on our service** has been compromised.

| Scenario | What can be concluded? | What must not be concluded? |
| --- | --- | --- |
| Password is in the breached corpus | It is **unsafe for continued or new use**; attackers may try it early | The user's own account has definitely been compromised |
| Password is absent from the queried dataset | Not found in the **queried corpus at the time of check** | The password was definitely never leaked or cannot be guessed |
| Same password used across multiple services | Risk of **credential stuffing** if another site leaks | The current app's KDF stops someone from logging in with the right password |
| Password hash database is stolen | Attackers can test candidates **offline** given cost/salt | Every guess will generate an event at the login API |

The **occurrence count** returned by a service is a statistic from that dataset, not the number of unique compromised accounts, not the exact probability of being guessed, and not proof of dataset freshness. Breach data can miss undisclosed leaks, uningested sources, or guessed passwords not yet recorded.

Thus, breached-password screening **complements** policies for long, unpredictable, unique passwords, password managers, MFA/passkeys, and database protection. It **does not replace** those mechanisms.

## 3. The k-anonymity concept in password lookups

In classical k-anonymity, a record is indistinguishable within a group of at least `k` records across public attributes. In the **hash-range lookup** model, the service does not receive enough of the hash to directly identify **which suffix** is targeted; it only sees a bucket of values sharing the **same prefix**.

The term *k-anonymity* here describes a **disclosure-limiting query model**, **not a formal guarantee that every request hides among a fixed minimum of `k` items**. Different prefixes have different bucket sizes, password distributions are highly skewed, and queries can still be correlated via IP, timing, or request history. Privacy must be evaluated against the **real threat model**, not just the technical label.

### 3.1. Compute SHA-1 locally; never send the password

The HIBP Pwned Passwords range API uses the **SHA-1 of the password's byte sequence**. SHA-1 yields 160 bits, represented as **40 hexadecimal characters**. Split the hex string into:

- `prefix`: the first **5 hex characters**, corresponding to **20 bits**.
- `suffix`: the remaining **35 hex characters**, corresponding to **140 bits**.

```text
password (in application memory)
     |
     v
UTF-8 bytes (following the app's password input rules)
     |
     v
SHA-1(password_bytes) -> 40 hex characters
     |
     +--> prefix = first 5 chars     ------> HTTPS GET /range/{prefix}
     |
     +--> suffix = remaining 35 chars --> kept locally for matching
```

Since each hex character has 16 possibilities, there are:

```text
16^5 = 2^20 = 1,048,576 possible prefixes
```

**Note:** That figure is the **prefix space**; it **does not state that each request hides among 1,048,576 passwords**, nor how many passwords share a given prefix. The service returns whatever suffixes exist in the corpus for that prefix.

### 3.2. Send the prefix, receive suffixes, and compare locally

An illustrative request (not a real password and not a sample hash to probe):

```http
GET /range/ABCDE HTTP/1.1
Host: api.pwnedpasswords.com
```

The response follows a `SUFFIX:COUNT` format, each line representing a corpus hash sharing the prefix:

```text
<35 hex chars of suffix A>:<recorded count>
<35 hex chars of suffix B>:<recorded count>
<35 hex chars of suffix C>:<recorded count>
...
```

This is an **illustrative schematic**, not a literal response to parse verbatim. The application receives `35_HEX:COUNT` lines and uses its local `suffix` to check for a match. If it matches and `COUNT > 0`, the password is in the queried dataset. If no match exists, it is **not found in that dataset**.

**Never send the suffix back to the service. Never send the full SHA-1. Never pass an email or account ID as a query parameter.** Doing so strips away most of the privacy benefit of range lookups.

### 3.3. Overall flow diagram

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant H as Range lookup service
    U->>A: Proposed password over HTTPS
    Note over A: Local SHA-1, split 5 hex + 35 hex
    A->>H: GET /range/{prefix_5_hex}
    H-->>A: List of suffix_35_hex:count
    Note over A: Compare suffix locally; never send password/full hash
    A-->>U: Accept or request a different password
```

In this diagram, the application already legitimately receives the password because the user is **registering/changing passwords**. To reduce the number of parties seeing info, you might consider looking up right in the client/browser, but that exposes the **client IP and browser metadata** directly to the third-party service; your threat model and data policy must determine where execution belongs.

## 4. SHA-1 here is NOT a password storage algorithm

SHA-1 is a **fast** hash function, unsuitable for storing user passwords because it lets attackers test candidates rapidly if leaked. Why does it appear in range lookups?

1. The API uses SHA-1 as a **lookup identifier** for a corpus already indexed by SHA-1.
2. The application **never sends the full digest over the network**, only the 20-bit prefix.
3. After checking, the application still **hashes the password for storage** using an approved slow/memory-hard KDF, such as Argon2id with a fresh salt and proper parameters.

| Purpose | Input | Correct handling | What to avoid |
| --- | --- | --- | --- |
| Breached-password corpus lookup | Proposed password | **Local** SHA-1, send only 5-hex prefix, match suffix locally | Sending password, full SHA-1, or account ID to API |
| Storing password verifier | Valid password post-policy check | Argon2id/bcrypt/scrypt/PBKDF2 with unique salt, approved cost | Storing raw SHA-1, MD5, SHA-256, or Base64 strings |
| Verifying existing password | Password entered at login | KDF verify using **stored** salt/params | Using the SHA-1 lookup hash as the login verifier |
| Mitigating online guessing | Requests to endpoint | Rate limiting, MFA, monitoring, credential-stuffing defenses | Relying on breached-password checks as the sole defense |

Passwords **should not be arbitrarily normalized** specifically during the lookup step. If hashing/verification expects verbatim UTF-8 bytes, hash those exact UTF-8 bytes when computing SHA-1 for lookup. Do not `strip()`, lowercase, strip accents, or truncate inside the lookup layer, or you may check one string while storing another. If the product has an explicit Unicode normalization rule, every step must be **consistent with the password contract**; avoid unintentionally collapsing distinct passwords into the same value.

## 5. Reading and interpreting range API responses

Typical public Pwned Passwords endpoint:

```text
https://api.pwnedpasswords.com/range/{FIRST_5_SHA1_HEX}
```

In a normal response, lines have the structure:

```text
SUFFIX:COUNT
```

Here `SUFFIX` is 35 hex characters representing the remaining 140 bits, and `COUNT` is how many times the corresponding password was recorded in the service's dataset (per its published counting method). Neither should you, nor is there any reason to, dump this entire list into application logs.

### 5.1. Local matching

Workflow:

1. Compute `digest = SHA1(password.encode("utf-8")).hexdigest().upper()`.
2. Extract `prefix = digest[:5]`, `suffix = digest[5:]`.
3. Call only `GET /range/{prefix}` over HTTPS.
4. Validate response status and size; read each `remote_suffix:count` line.
5. Compare `remote_suffix` against the in-memory password `suffix`.
6. If a match has `count > 0`, treat it as **breached/compromised** per the corpus.
7. If no suffix matches, return **not found in this corpus**, **not** `guaranteed_safe`.

### 5.2. Padding to reduce response-size leakage

Pwned Passwords supports an optional request header:

```http
Add-Padding: true
```

When enabled, the service may append **fake** suffix lines with `count=0` so response size/line count reveals less about the exact number of real passwords sharing that prefix. Therefore when matching, **zero counts must be ignored**, rather than merely checking whether the suffix appears.

Padding **reduces one side channel**, without erasing the IP, request timing, transmitted prefix, traffic patterns, or all linkability risks. Libraries and providers may change behavioral details; code should follow the **published contract** instead of assuming fixed line counts.

### 5.3. Returning counts is informative but does not prove account compromise

Example messages shown in the application:

- **Found / count > 0:** “This password has appeared in breached password datasets. Please choose another password you haven't used elsewhere.”
- **Not found:** “Not found in the checked dataset. Continue using a long, hard-to-guess, unique password.”
- **Lookup unavailable:** “Unable to complete the breached-password check right now. Please try again or follow service policy.”

Do not expose **full SHA-1 digests** or provider request/response payloads to users. Avoid statements like “Your account was hacked” solely because a password was found in the corpus; that is **an unsupported inference**.

## 6. Privacy limits and threat model

### 6.1. What can an observer learn?

| Observation point | Can see | Cannot see directly thanks to range lookup |
| --- | --- | --- |
| Range API service | 5-hex prefix, connection IP/metadata, query time and frequency | Target suffix unless the client transmits it |
| **Application** reverse proxy | Password change/set requests if misconfigured to log | Must not log raw password/body |
| Outbound proxy/TLS terminator | Prefix and headers if terminating TLS | No full SHA-1 if app queries by prefix only |
| Passive network eavesdropper (without TLS decryption) | Destination address, connection metadata, and sizes/timing | HTTPS request/response contents |
| Staff with audit access | Permitted audit fields | Must not log passwords, per-account prefixes, or full responses |

A 20-bit SHA-1 prefix is **not completely harmless data**. For a small set of common passwords, an observer can hash candidates to find those matching the prefix and estimate likelihoods. A prefix tied to an IP/account/device and timestamp can further increase behavioral linkability.

With **server-side lookup**, the third-party service typically sees the **application server's IP** rather than the end user's IP. That helps reduce direct identity exposure, though the server can still **correlate prefixes with accounts internally** if logging is misdesigned. With browser/client-side lookup, the third party receives requests **directly from the user's device**, gaining browser/network metadata.

### 6.2. “K-anonymity” does not hide everything

- There is no default guarantee that every prefix holds **at least k real passwords**; bucket counts depend on the corpus.
- Password distributions are **non-uniform**; common candidates have vastly higher priors than random strings.
- Observing multiple requests for the same user/account enables stronger inference than an isolated prefix.
- Padding obscures item counts in responses, but does not hide the transmitted prefix from the service.
- The lookup service remains a **dependency**; review its privacy, reliability, logging, and terms of service.

For stricter privacy requirements, you can check against a **licensed offline dataset** or an alternative evaluated solution, trading off storage, updates, and auditing cost. Never claim k-anonymity equals a zero-knowledge proof, homomorphic encryption, or full private information retrieval; those are distinct models.

### 6.3. Do not create side channels via logs and telemetry

Never write the following fields to application logs, traces, standard SIEMs, analytics, or internal query URLs:

- The proposed password, in plaintext or Base64.
- Full SHA-1(password), 35-hex suffix, or stored KDF password hash.
- A record joining `account_id + SHA1_prefix + timestamp` without legitimate need and dedicated controls.
- Raw provider response data; overly verbose and unnecessary for audit.
- Exception messages containing request bodies, token-bearing headers, passwords, or personal data.

Safe auditing can record **check name, enum outcome, policy version, timestamp, and error category**, without storing passwords or crackable fingerprints. For example, `password_policy.breach_check=matched|not_found|unavailable` under policy-governed access controls.

## 7. Python practice: prefix lookup and error handling

The following example uses Python 3 and the standard library. **Never run examples with real passwords in notebooks, logs, or shared systems; never call APIs from unapproved clients.** This illustrates client-side processing, not a complete registration framework.

```python
import hashlib
import re
from urllib import request
from urllib.error import HTTPError, URLError

RANGE_API = "https://api.pwnedpasswords.com/range/"
PREFIX_PATTERN = re.compile(r"[0-9A-F]{5}")
SUFFIX_PATTERN = re.compile(r"[0-9A-F]{35}")
MAX_RESPONSE_BYTES = 256 * 1024
TIMEOUT_SECONDS = 5


def split_sha1_for_lookup(password: str) -> tuple[str, str]:
    if not isinstance(password, str):
        raise TypeError("Password must be a string")
    # Never trim, lowercase, truncate, or log input.
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    return digest[:5], digest[5:]


def fetch_range_counts(prefix: str) -> dict[str, int]:
    if not PREFIX_PATTERN.fullmatch(prefix):
        raise ValueError("Prefix must be exactly 5 uppercase hex chars")

    req = request.Request(
        RANGE_API + prefix,  # Send only 5 chars, never suffix/password.
        headers={
            "User-Agent": "breached-password-policy-example/1.0",
            "Add-Padding": "true",
        },
        method="GET",
    )

    with request.urlopen(req, timeout=TIMEOUT_SECONDS) as response:
        if response.status != 200:
            raise ValueError("Lookup service returned invalid HTTP status")
        payload = response.read(MAX_RESPONSE_BYTES + 1)

    if len(payload) > MAX_RESPONSE_BYTES:
        raise ValueError("Response exceeded size limit")

    # Reject malformed data; do not parse on a best-effort basis.
    lines = payload.decode("ascii").splitlines()
    counts = {}
    for line in lines:
        parts = line.strip().upper().split(":")
        if len(parts) != 2:
            raise ValueError("Malformed response line")
        suffix, count_text = parts
        if not SUFFIX_PATTERN.fullmatch(suffix):
            raise ValueError("Suffix is not 35 hex chars")
        if not count_text.isascii() or not count_text.isdigit():
            raise ValueError("Invalid count")
        if len(count_text) > 12:
            raise ValueError("Abnormally long count")
        if suffix in counts:
            raise ValueError("Duplicate suffix in response")
        counts[suffix] = int(count_text)
    return counts


def check_breached_password(password: str) -> tuple[str, int | None]:
    """Returns (status, count): matched / not_found / unavailable."""
    prefix, suffix = split_sha1_for_lookup(password)
    try:
        counts = fetch_range_counts(prefix)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError,
            UnicodeError):
        # Never log password, digest, prefix/suffix, or raw response.
        return "unavailable", None

    count = counts.get(suffix, 0)
    if count > 0:
        return "matched", count
    return "not_found", 0
```

In this code:

1. `hashlib.sha1` is used **exclusively to build the lookup key**. **Never store this `digest` in the `password_hash` column**.
2. `RANGE_API + prefix` is the entire request; the remaining 35 characters **exist only within the application**.
3. `Add-Padding: true` can inject `count=0` lines; hence **matched** is concluded only when count is positive.
4. Length, type, and timeout checks prevent malformed responses from being mistaken for **not found**.
5. `unavailable` is a distinct state and must not silently collapse to `not_found`; whether to allow password creation depends on product policy.
6. The parser is intentionally strict, accepting only expected ASCII syntax. When upgrading API versions or switching providers, verify the contract and compatibility tests.
7. The environment's HTTP and TLS libraries must be properly configured and maintained. Never disable TLS certificate verification to “fix connection errors.”

### 7.1. Testing prefix/suffix splitting without network calls

```python
# Use only a synthetic string, never a real user password.
sample = "password-policy-demo-only!"
prefix, suffix = split_sha1_for_lookup(sample)

assert len(prefix) == 5
assert len(suffix) == 35
assert PREFIX_PATTERN.fullmatch(prefix)
assert SUFFIX_PATTERN.fullmatch(suffix)
assert len(prefix + suffix) == 40
```

**Never** screenshot or log `prefix`, `suffix`, or full SHA-1 values of real passwords in production. These variables belong strictly in the transient checking flow's memory and should stay out of telemetry.

### 7.2. Testing matches with synthetic data, independent of the provider

```python
# Demonstrates matching against a locally supplied suffix map.
candidate = "exercise-only-not-a-real-password"
prefix, suffix = split_sha1_for_lookup(candidate)

fake_range = {
    suffix: 7,  # Exercise assumes corpus recorded 7 occurrences.
    "0" * 35: 0,  # Padding row with count 0.
}

assert fake_range.get(suffix, 0) > 0
assert fake_range.get("0" * 35, 0) == 0
```

In real integration tests, **mock HTTP responses** or use approved test environments; do not blast public services with thousands of requests, and never put hashes of real user passwords into test fixtures.

### 7.3. Why not casually move all logic to the frontend?

Browser-side lookups prevent the backend from making per-user third-party calls, but the API provider sees **client IP and metadata**, and client-side JavaScript faces exposure to third-party scripts/XSS. If the backend already receives the password to compute the hash, server-side lookups under organizational control are usually easier to enforce and cache.

This **does not mean frontend checks are always wrong**. Choose placement based on **threat model**, HTTPS protection, CSP, XSS defenses, privacy, and data policy; crucially, **server-side enforcement or unbypassable checks** are required when rejecting new passwords.

## 8. Integrating into registration, password change, and reset

### 8.1. Account registration

For **user-chosen** passwords:

1. Receive the password over HTTPS; check size, encoding, and reasonable policies.
2. Query the breached-password corpus using an approved method.
3. If **matched**, reject the password and suggest a long, unique, hard-to-guess one; do not leak full SHA-1 or unnecessary counts.
4. If **not found**, continue remaining policies (internal blocklist, length rules, confirmation check, etc.).
5. Only after the password is accepted, hash with **Argon2id** (or approved KDF) using a **fresh salt** and proper cost, then store the verifier.
6. Record a safe audit result without logging the password.

Do not let a `not_found` result bypass all other checks or claim the password is unguessable.

### 8.2. Password change

When a logged-in user changes their password, authenticate the principal per policy (e.g., reauthentication or risk-based MFA), screen the new password **before modifying the verifier**, then commit the change and apply session policy. Never send the user's current password to the lookup service just to verify it: verifying the old password with the KDF and breach-screening the **new password** are separate steps.

If screening is disrupted, never skip it silently and report “password passed all checks.” Fail-open/fail-closed choices are detailed in the outage policy section.

### 8.3. Password reset

After validating the **reset token** and authorization to use it, screen the new password for breaches before committing the password hash. If the password is rejected, do not **consume the reset token** before the change succeeds; handle atomically so users aren't locked out by one policy-rejected attempt.

A successful reset must generate a **new hash with a unique salt**, mark the reset token used, apply session revocation, and send a **notification after commit**. Corpus checking does not replace protecting reset tokens with high entropy, TTLs, and single-use limits.

### 8.4. Is checking at every login always necessary?

Not necessarily. Calling an external service on every login will:

- Increase **latency and third-party dependency**, creating bottlenecks/DoS exposure.
- Potentially reveal the SHA-1 prefix of the active password according to login frequency.
- Raise privacy concerns because the valid password is queried repeatedly; observers can correlate queries.
- Create friction for legacy accounts whose passwords are already in the corpus but still need to sign in to change them.

Prioritize screening **when setting/choosing a new password**. Where systems need to evaluate legacy accounts per policy, consider **flagging a required password change after valid verification**, risk detection, or an approved step-up workflow. You do not need to check every login, nor mass-lock accounts solely from uncontextualized corpus hits.

## 9. Reliability, caching, and unavailability policies

### 9.1. Cache by prefix — never cache by password

Range API responses correspond to a **5-hex prefix**, so they can be cached server-side to cut latency and outbound traffic.

| Do | Avoid |
| --- | --- |
| Cache suffix/count lists by **prefix** with clear TTL | Caching raw passwords, full SHA-1, or **account → prefix** mappings |
| Secure the cache; restrict read/export permissions | Printing lists into logs, public dashboards, or traces |
| Bound capacity, timeouts, and concurrent requests | Firing fresh outbound requests without throttling/circuit breakers |
| Set corpus refresh policies to prevent stale data | Treating perpetual cache entries as proof of freshness |
| Measure hit/miss and error rates **without passwords** | Metric labels containing prefixes/suffixes or user identifiers |

**Note:** Prefix caches hold suffixes for many passwords; while corpus data itself may be public, linking it to users/accounts or keeping cache-access logs introduces new risks. Set retention and access controls based on a privacy review.

### 9.2. Timeouts, rate limiting, and circuit breakers

External service calls require **bounded timeouts**, concurrency limits, and budgeted retries with backoff; avoid unbounded retries inside registration/reset requests. Consider caching, queues, or offline fallbacks when verification demand is frequent and critical.

**Do not** let users pass arbitrary prefixes into an internal endpoint that turns the server into an unrestricted lookup proxy. Password-setting endpoints need rate limiting per actor/flow without logging password values or full SHA-1 digests.

### 9.3. Three states, not a boolean

A lookup call must distinguish:

```text
MATCHED      : Present in corpus with a positive recorded count.
NOT_FOUND    : Absent from the queried corpus.
UNAVAILABLE  : No reliable result due to timeout/HTTP error/malformed response.
```

| Status | Typical handling for new passwords | Rationale |
| --- | --- | --- |
| `MATCHED` | **Reject** and require a different password | Evidence shows password appeared in breached data |
| `NOT_FOUND` | Proceed with remaining checks | Not seen in dataset, **no absolute safety guarantee** |
| `UNAVAILABLE` | Report check incomplete or apply approved fallback | **Must never be conflated with NOT_FOUND** |

Policy for `UNAVAILABLE` depends on risk tolerance:

- **Fail closed** when breach checking is mandatory for new passwords: ask the user to retry later with clear limits and recovery paths.
- **Approved offline/secondary fallback** if the system maintains adequately fresh data, controls, and transparent outcome logging.
- **Controlled fail open** in risk-accepted contexts: mark the check incomplete, rely on remaining policies, and plan remediation; never claim “checked and safe.”

No single answer fits every system; decide upfront based on security obligations, availability targets, and UX rather than shifting behavior silently during API outages.

## 10. Combining with other defenses

| Measure | Primarily protects against | Why still needed after breach check? |
| --- | --- | --- |
| Password KDF + salt | **Offline** password guessing if hash DB is copied | Corpus checks do not make direct SHA-1/MD5 storage safe |
| Long, unique password / password manager | Habitual guessing and reuse | Absence from corpus does not mean a password is hard to guess |
| MFA/passkeys | Access even if password is leaked/stolen | Checking services do not block attackers holding valid passwords |
| Rate limiting and abuse detection | Online guessing, credential stuffing | KDF and corpus checks do not replace login API controls |
| Secure password reset | Recovering access when credentials are lost/changed | Breach checks do not protect exposed reset tokens |
| Auditing and alerting | Tracing logins/authentication changes | Offline guessing leaves no events in login logs |
| DB/backup protection | Reducing likelihood of verifier theft | Exfiltrated data can still be attacked offline regardless of cost |

For new systems, Argon2id is typically preferred when supported by infrastructure and requirements; if using bcrypt, scrypt, or PBKDF2, pick approved algorithms and costs. **Corpus occurrence counts** do not replace password-strength evaluation or sound password-hashing choices.

## 11. Operational scenarios and practical limits

### 11.1. User receives a “password appeared” warning

Messaging should be action-oriented: “This password has appeared in a leaked dataset; please choose a new, unique, hard-to-guess password.” Avoid calling users careless or claiming their account was hacked. During resets, do not consume the reset token or write a new hash until the user picks a compliant password.

### 11.2. A password has a very high count

A high `COUNT` shows frequent presence in the queried corpus, not an exact statistical probability of compromise. Under a **blocklist** policy, `count > 0` alone suffices to reject a password; there is no need to display raw counts or set arbitrary thresholds like `count > 1000` before treating it as risky.

### 11.3. Unicode and long passphrases

Compute SHA-1 over **input bytes consistent with the password rules**. A character string can have multiple Unicode representations; if a system normalizes when hashing but not when looking up, the two steps may check and store different strings. Never truncate passphrases to fit bcrypt's legacy limit, as that misses risk and alters the password's meaning. Set reasonable byte bounds to mitigate DoS while permitting sufficiently long passphrases.

### 11.4. A legacy account has a password in the corpus

That finding is not proof the account suffered unauthorized access. For existing accounts, you can deploy risk-based password-change prompts or forced resets per approved policy, paired with MFA/passkeys. **Never** record full SHA-1 digests of old passwords or password hashes into audit logs as evidence.

### 11.5. External service changes or goes down

Never fall back to sending plaintext passwords or full hashes to another API just to “get a quick answer.” Any fallback must uphold an equivalent privacy model, tested contract, and explicit policy decision. If offline operation is required, sync a lawfully sourced corpus with update pipelines and access/retention controls.

## 12. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| “k-anonymity means the provider learns nothing about the request.” | The provider still sees the prefix and connection metadata; requests can be correlated by timing/IP. |
| “First 5 characters means 5 bits.” | 5 **hex** characters = 20 bits; the remaining 35 hex = 140 bits. |
| “There are 2^20 prefixes, so every query hides among over a million passwords.” | 2^20 is the number of prefixes, not the number of passwords sharing one bucket. |
| “Sending full SHA-1 instead of the password is as safe as range lookup.” | Full SHA-1 can be matched directly against corpora/dictionaries; range lookup sends only the prefix. |
| “Since SHA-1 is used for lookup, use SHA-1 to store passwords too.” | Wrong. Password storage requires a suitable slow/memory-hard KDF with salt and cost. |
| “Not seen in the API means the password was never breached.” | Only absent from the current dataset; unrecorded leaks still exist. |
| “Higher count means my account was definitely hacked.” | Count reflects corpus occurrences of the password string, not proof of specific account compromise. |
| “Seeing the suffix in the response is a match, no need to check count.” | Padding can inject synthetic suffixes with **count=0**. |
| “HTTPS guarantees zero trace.” | The service still receives the prefix; misconfigured app logs/telemetry can leak data. |
| “We can cache `account_id → SHA1(password)` to avoid repeat calls.” | Builds a sensitive fingerprint store, defeating data minimization. |
| “HTTP errors should return not found.” | Errors must map to a separate **unavailable** state. |
| “Checking breached passwords on every login is always better.” | Increases privacy exposure, latency, and dependency; usually preferred at new-password selection. |
| “Blocklists replace MFA/rate limiters.” | No; credential stuffing and online attacks still need other layers. |
| “Frontend-only checks suffice to enforce policy.” | Clients can be bypassed; security decisions need reliable enforcement. |

## 13. Exercises with solutions

### Exercise 1 — Splitting SHA-1

**Question:** SHA-1 produces 160 bits, typically represented as 40 hex characters. Taking the first 5 characters as the prefix leaves how many characters/bits for the suffix?

**Solution:** `40-5=35` hex characters = **140 bits**. The 5-hex prefix = 20 bits. Send only the prefix when calling the range API.

### Exercise 2 — Prefix space

**Question:** How many distinct 5-character hexadecimal prefixes exist?

**Solution:** `16^5 = 2^20 = 1,048,576`. This is the number of **possible prefixes**, not the number of passwords grouped under one prefix.

### Exercise 3 — Matched vs padded

**Question:** A response contains a suffix matching the local suffix, but `count=0`. Should the application conclude the password is in the corpus?

**Solution:** **No.** With padded responses, a zero count indicates a synthetic entry or lack of positive occurrences. Conclude **matched** only when the suffix matches **and** the count is positive.

### Exercise 4 — Lookup times out

**Question:** The backend calls the range API and hits a timeout. A developer writes `except Exception: return False` and treats the password as unbreached. What is the flaw?

**Solution:** Timeout does not mean the password is absent from the data. Return **UNAVAILABLE** and follow the approved fail-closed/fallback/fail-open policy; never report `NOT_FOUND` or “safe.”

### Exercise 5 — Unlisted password

**Question:** A user enters a short, predictable password not found in the corpus. Should it bypass all remaining checks?

**Solution:** **No.** Breach checking does not replace length and reasonable password policies. `NOT_FOUND` proves neither sufficient entropy, uniqueness, nor absence of exposure.

### Exercise 6 — Client sends full digest

**Question:** An app sends the full 40-hex `SHA1(password)` to a third party thinking it hides the password. Why does this defeat range lookup?

**Solution:** The full hash can be directly compared against corpora/dictionaries, revealing the candidate's hash value. Range lookup sends only the **first 5 hex characters** and matches the final 35 characters **locally**.

### Exercise 7 — Repeated logins and privacy

**Question:** Should an API query send the valid password's prefix on every login, even if an account signs in dozens of times daily?

**Solution:** Not by default. It increases query volume, latency/dependency, and prefix linkability by IP/time. Typically screen when **setting/choosing a new password**; handle legacy accounts via an approved risk policy.

### Exercise 8 — Caching and sensitive data

**Question:** Which cache is more appropriate: `prefix → suffix/count list` or `account_id → full SHA-1(password)`?

**Solution:** Caching by **prefix** with proper TTL and permissions cuts request volume without building a per-account password fingerprint store. Never store passwords or full SHA-1 digests in caches/audits.

### Exercise 9 — Password reset rejected by corpus

**Question:** A user opens a valid reset link and enters a new password found in the breached corpus. The app rejects the password yet marks the reset token used. Is this good design?

**Solution:** **No.** Never consume the token before the reset succeeds. Allow re-entry within TTL/policy and consume the token **atomically with committing the new password hash**.

### Exercise 10 — Why doesn't k-anonymity equal absolute privacy?

**Question:** The service receives only a 5-hex prefix, so can we assert nobody can guess the password or link requests to a person?

**Solution:** No. The prefix still narrows the SHA-1 candidate space; the provider sees IP/timing and connection details. Padding obscures response-size signals without removing metadata. Limit logging, use TLS, enforce privacy policies, and consider an offline corpus when requirements are strict.

## 14. Implementation checklist and completion criteria

- [ ] Distinguish a password **appearing in the corpus** from proof of specific account compromise.
- [ ] Use SHA-1 strictly as a **local lookup fingerprint**, never as a stored password hash.
- [ ] Split correctly into **5-hex prefix / 35-hex suffix**, transmitting only the prefix.
- [ ] Call HTTPS and verify TLS; prevent providers from receiving passwords, full SHA-1, suffixes, emails, or account IDs.
- [ ] Parse `SUFFIX:COUNT` with format, size, timeout, provider-error, and positive-count checks.
- [ ] When using `Add-Padding: true`, exclude `count=0` entries from matched verdicts.
- [ ] Never equate `NOT_FOUND` with absolute safety or `UNAVAILABLE` with `NOT_FOUND`.
- [ ] Approve a `UNAVAILABLE` handling policy upfront without silent downgrades.
- [ ] Screen during **registration/password change/reset** per policy; avoid indiscriminate provider calls on every login.
- [ ] If using frontend lookups, ensure enforcement where clients cannot bypass policy.
- [ ] Cache by prefix with TTL, access control, and capacity limits; never cache or log `account → fingerprint` mappings.
- [ ] Keep input normalization/encoding **consistent with stored/verified passwords**, without arbitrary trimming/lowercasing/byte truncation.
- [ ] Store accepted passwords with Argon2id or an approved KDF, fresh salts, and suitable costs.
- [ ] Maintain rate limiting, credential-stuffing defenses, MFA/passkeys, and DB/backup protection.
- [ ] Record only safe outcomes/error codes in audits/metrics; omit passwords, digests/suffixes, and raw responses.
- [ ] Test `MATCHED`, `NOT_FOUND`, `UNAVAILABLE`, zero padding, malformed responses, timeouts, Unicode, and concurrent requests.
- [ ] Review corpus coverage, freshness, dependencies, and privacy policies relative to system needs.

**Completion criteria:** You can explain and implement **hash-range k-anonymity lookup**: computing SHA-1 of the password **locally**, sending the **first 5 hex characters** over HTTPS, matching the **last 35 hex characters** against `SUFFIX:COUNT` responses, handling padding and errors independently, and protecting privacy—while properly integrating outcomes with password policies, resets/changes, secure password KDFs, rate limiting, and MFA.

### References

- [Have I Been Pwned — API documentation, Pwned Passwords](https://haveibeenpwned.com/API/v3#PwnedPasswords): range search, suffix/count format, padding, and lookup details.
- [Pwned Passwords — service overview](https://haveibeenpwned.com/Passwords): purpose of checking passwords observed in breached datasets.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication policies, enumeration mitigation, and login protections.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDFs, salts, costs, and protecting stored credentials.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): principles for choosing and checking passwords against blocklists.
- [Python hashlib](https://docs.python.org/3/library/hashlib.html): SHA-1 API for lookup; never use fast hashes directly as verifiers.
