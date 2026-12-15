# Do not send plaintext passwords when checking for breached passwords

## 1. Lesson goal and scope

In the **Breached Passwords** chapter, the **“Do not send plaintext passwords”** lesson focuses on a critical design principle: **when checking whether a user-chosen password has appeared in leaked datasets, never transmit the verbatim password to a third-party lookup service**.

Breached-password checking (*breached-password screening*) is commonly added to registration, password change, or password reset flows. Its goal is to prevent users from reusing strings widely known from data breaches. When implemented carelessly, this defensive feature itself becomes a **password leak vector**: sending passwords to external APIs, writing passwords to logs, letting form-tracking SDKs read inputs, or putting passwords into URLs.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, learners need to understand how to store and verify passwords safely against offline guessing, distinguish password hashing from general encryption, compare **Argon2id, bcrypt, scrypt, and PBKDF2**, apply proper salts and work factors, upgrade hashes, and protect login flows. Breached-password checking is **an additional defense layer for password quality**, not a replacement for password KDFs or other authentication controls.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish **sending a password over TLS to the application's own authentication server** from **sending a password to a third-party lookup service**.
2. Identify password leakage paths through HTTP, URLs, logs, SDKs, telemetry, browsers, and external providers.
3. Compare two checking approaches: **locally stored breached-password lists** and **hash-prefix range lookups (*range/k-anonymity-style lookup*)**.
4. Explain why sending only a **SHA-1 prefix** differs from sending the full password or full hash, yet **is still not a zero-knowledge guarantee**.
5. Write suffix-matching logic **on the trusted side** without exporting passwords or full digests externally.
6. Define policies for handling positive, negative, stale-data, and lookup-service-error results.
7. Integrate screening results with **Argon2id, bcrypt, scrypt, or PBKDF2**, preserving random salt and hash management requirements.
8. Build a privacy and abuse-resistance testing checklist.

## 2. “Do not send plaintext passwords” does not mean “passwords never cross the network”

Trust boundaries must be placed accurately so a security slogan is not misunderstood.

In traditional password authentication, the user enters a password in the application and **sends it over HTTPS/TLS to a trusted authentication backend**. The backend needs the candidate password to:

- Compute or verify the password KDF.
- Check whether a new password satisfies policy.
- If designed to do so, check whether a new password appears in breached data.
- When creating a new credential, generate a fresh salt and store the password hash.

What this lesson prohibits is **sending the verbatim password outside the controlled authentication flow**, especially to public APIs, analytics providers, customer support tools, logging systems, or unauthorized endpoints.

| Data flow | Assessment | Rationale |
|---|---|---|
| Client → **Trusted auth backend** over HTTPS, in a protected request body | Appropriate in traditional password systems | Backend must check the candidate password; avoid logging and protect TLS |
| Auth backend → **external breach-lookup service**, sending verbatim password | **Unacceptable** | Third party could collect, store, suffer a breach, or misuse data |
| Client → third-party lookup API, sending password directly | **Unacceptable** | Exposes password and links it to IP/browser |
| Backend → lookup API, sending **full SHA-1/SHA-256(password)** | Should not be treated as safe anonymization | Unsalted fast digests of weak passwords can be dictionary-cracked offline |
| Backend → range lookup service, sending only a **short hash prefix** per evaluated protocol | Can be a disclosure-reducing option | Still leaks prefix and query metadata; requires privacy measures |
| Backend → breached list downloaded and stored inside controlled infra | Option reducing outbound candidate exposure | Must protect dataset, control updates, and manage operations |

**Do not** hash the password on the frontend, send **only a static hash** to the server, and claim “no plaintext password sent, so it is safe.” If the backend accepts that static hash as login proof, it becomes a **password-equivalent credential**: anyone holding the hash can replay it. Designing a protocol where the server never receives a traditional password requires a dedicated verified protocol (such as a proper PAKE) or moving to passkeys—never an improvised browser `hash(password)` flow.

## 3. Threat model: an anti-breach feature can create new leaks

### 3.1. Three classes of adversaries

**First adversary: external network observer.** TLS stops unauthorized parties on the wire from reading HTTP payloads, yet does not hide all connection metadata or protect data at the receiving endpoint.

**Second adversary: over-receiving party.** A password-checking vendor or third-party SDK sent a password can receive, log, correlate it with IP/time, and face breach risks. A vendor's privacy policy does not replace the principle of **not transmitting unnecessary secrets**.

**Third adversary: internal leakage sources.** Proxies, access logs, APM, error tracking, session replay, screenshots, crash dumps, or support tools can retain password copies if the application sends or logs carelessly.

```mermaid
flowchart TD
    A["User chooses password"]
    B["Trusted auth service"]
    C["Check password policy"]
    D["Check breached list"]
    E["Create password hash with KDF + fresh salt"]
    F["Credential store: store hash and metadata only"]
    G["Third-party API / SDK receives plaintext password"]
    H["Logs / telemetry contain password"]
    A --> B --> C --> D --> E --> F
    B -. "DO NOT send password" .-> G
    B -. "DO NOT log password" .-> H
```

The diagram shows the **correct design** flow, where dashed lines represent paths that **must never occur**. Beyond the backend, the password-entry page itself must control third-party scripts capable of reading inputs before TLS transmission.

### 3.2. Why doesn't TLS solve sending to the wrong destination?

HTTPS/TLS protects data **in transit** between two connected endpoints. If the application sends a password to an intended vendor that **does not need the verbatim password**, the data is still decrypted at that endpoint; it can enter the recipient's logs, memory, or processing pipelines.

Architecturally wrong example:

```text
# WRONG PSEUDOCODE — DO NOT IMPLEMENT
POST https://third-party.example/check-password
Content-Type: application/json

{"password": "<plaintext-password>"}
```

Using HTTPS instead of HTTP in the snippet above **does not make sending the verbatim password acceptable**. The secret still crossed a trust boundary unnecessarily.

### 3.3. Other data that must also be protected

Beyond the verbatim password:

- **Full unsalted fast digests of passwords** can be guessed easily when passwords are common.
- **Hash prefixes** can reveal partial information and be correlated with query metadata.
- **Access tokens, session cookies, reset tokens, OTPs, and recovery codes** are separate secrets needing dedicated controls.
- **Stored password hashes** using dedicated KDFs should not be exposed externally: a dump can be attacked offline.
- **User IDs, emails, and IPs** can heighten linkability between a lookup and an individual.

The principle is to **minimize both values and metadata sent externally**, not merely avoid a field named `password`.

## 4. Two approaches for checking breached passwords

Multiple architectures exist, but two widespread ones are **screening inside your own infrastructure** and **prefix-based range queries**.

| Criterion | Locally stored breached list | Prefix-only range lookup |
|---|---|---|
| Does password leave Auth service? | No need | No need |
| Information sent to provider per check? | None at lookup time | Hash prefix plus connection metadata |
| Runtime dependency on third party | Not required | Yes, unless using local cache/proxy |
| Data operations | Download, update, verify source, and store list | Manage HTTP client, TLS, timeouts, cache, and outages |
| Matching coverage | Entire local dataset within downloaded version | Depends on chosen source's data and responses |
| Privacy | Eliminates online query disclosure | Reduces disclosure vs verbatim, **not zero-knowledge** |
| Key limitations | Storage size, freshness, datastore access controls | Prefix leakage, rate limits, network outages, URL loggers |

For sensitive environments or strict rules barring any candidate-derived data from leaving externally, **local checking** generally meets privacy boundaries more easily. For small and medium services, range lookup can be convenient, provided disclosed data and provider terms are evaluated.

### 4.1. Local lookup

The Auth service or a trusted internal service can maintain the breached-password dataset and match **on-premises**. Storage can be a digest set, index, or probabilistic filter paired with a confirming check.

- If using a **Bloom filter**, a “possibly present” result can be a *false positive*; if the goal is strict blocking, confirm against an exact source or define a resolution policy.
- If using only a small common-password list, never claim all breached data has been checked.
- Datasets require authorized sources, update management, integrity checks, and access controls.
- Avoid downloading or storing **plaintext breached password lists** on developer machines or uncontrolled repositories. Use suitable digests/indexes and secure the ingestion pipeline.
- If datasets carry other user-identifying sensitive info, assess privacy and purpose limitations rather than blindly loading them into products.

**Advantage:** zero per-candidate network requests. **Limitation:** stale or incomplete lists can still miss passwords leaked elsewhere.

### 4.2. Prefix-based range lookup

A range lookup model typically works as follows:

1. Auth service receives the password **within its trust boundary**.
2. Computes SHA-1 of the password using a defined encoding, **in memory only** for lookup purposes.
3. Splits the hex digest into the **first 5 hex characters** and the **remaining 35 hex characters**.
4. Sends the **5-character prefix** to the range lookup API or checks an internal cache for that prefix.
5. Receives the list of **suffixes** sharing that prefix, usually with dataset observation counts.
6. Matches the **full suffix inside the Auth service**, never sending the password, full digest, or candidate suffix to the provider.
7. Returns a policy decision without logging the candidate password or digest.

This model is commonly called *k-anonymity-style* in the breached-password ecosystem. That label **does not mean queries are completely anonymous**; review the limits in later sections.

## 5. Prefix/suffix mechanics and illustrative example

### 5.1. What does the 5-hex-character prefix represent?

SHA-1 produces a **160-bit** digest, usually written as **40 hex digits**. In the illustrative range lookup model:

```text
SHA1(UTF8(password))  =>  40 hex characters

PREFIX:  first 5 hex chars    = 20 bits
SUFFIX:  remaining 35 chars   = 140 bits

lookup request:   /range/<PREFIX>
lookup response:  <SUFFIX_1>:<count_1>
                  <SUFFIX_2>:<count_2>
                  ...
local decision:   candidate SUFFIX appears with positive count?
```

Tokens inside `<...>` are **placeholders**, not real passwords. The lookup side only needs the prefix to return suffixes in a bucket; checking which suffix matches the candidate happens locally.

Suppose a candidate yields a hypothetical hex digest:

```text
ABCDE0123456789ABCDEF0123456789ABCDEF012
^^^^^-----------------------------------
PREFIX        SUFFIX (35 hex)
```

This is a **hypothetical string illustrating positional splitting**, not the hash of any specific password. Never put real user digests into documentation, logs, or screenshots.

### 5.2. Why is SHA-1 mentioned despite being unsuitable for password storage?

Here **SHA-1 is solely a lookup identifier for a range protocol whose dataset is indexed that way**. It is **not a password KDF**, lacks a unique salt and proper work factor, and **must never be used to store login password hashes**.

When storing passwords, continue using **Argon2id, scrypt, bcrypt, or PBKDF2** per policy with unique random salts, costs, and metadata. A lookup protocol's use of SHA-1 never makes `SHA1(password)` safe for password storage.

**Never reuse that same SHA-1 digest** as the credential stored in the DB. Lookup data and login verification data serve different purposes and carry different formats and security requirements.

### 5.3. Why not send the entire SHA-1?

For common or low-entropy passwords, an attacker receiving the **full SHA-1(password)** can run dictionary attacks at very high speed to recover the original string. Lack of salt and cost makes such fingerprints easy to reverse **via candidate guessing**, even though SHA-1 has no direct decryption function.

Sending only a short prefix **reduces how many digest bits are exposed**, though it does not eliminate risk entirely: an adversary with a small candidate set or side-channel context can hash candidates and compare prefixes against the observed prefix.

## 6. Workflow for integrating screening into new password creation

```mermaid
sequenceDiagram
    participant U as User
    participant A as Trusted auth service
    participant C as Cache / internal list
    participant P as Range provider
    participant K as Password KDF
    participant DB as Credential store
    U->>A: New password in HTTPS request
    A->>A: Enforce input bounds and baseline policy
    A->>A: Compute local SHA-1, split prefix/suffix
    A->>C: Check prefix or local list
    alt Cache/list has sufficient data
        C-->>A: Suffixes in range
    else Need to query external source
        A->>P: Send prefix only
        P-->>A: Suffix/count list
        A->>C: Optionally cache range list
    end
    A->>A: Match suffix on trusted side
    alt Password known to be breached
        A-->>U: Request choosing another password
    else Password absent from current data
        A->>K: Hash password with KDF + FRESH salt
        K-->>A: Self-describing password hash
        A->>DB: Controlled credential update
        A-->>U: Complete per account/session policy
    end
```

This diagram shows the **new-password setting** flow, not every login verification. The KDF stage still needs worker pools, CPU/RAM caps, and proper transactions/versioning; range lookups likewise need timeouts, caching, concurrency caps, and metadata hygiene.

### 6.1. Where should checks happen?

Priority locations typically include:

- **Account registration:** reject known-breached passwords before storing credentials.
- **Password change:** screen the new password; do not re-send the old password to lookup services.
- **Password reset after recovery:** screen the new password with the same policy without weakening recovery.
- **Password hash upgrades:** when merely rehashing **the same password after a valid verification**, dedicated screening/risk policies may apply, while avoiding stalling logins or leaking unnecessary data.

Do not call external services by default on **every failed login attempt**: adversaries can abuse login endpoints to trigger outbound query floods and DoS. If checking current passwords at login is needed, do so only after proper verification, under policy and resource budgets.

### 6.2. Ordering between screening and password hashing

For a new password, policy checks and breached-list lookups can run before the resource-intensive password KDF. If the password is already on the blocklist, the app avoids hashing it for storage.

However, registration/password-change endpoints still require anti-abuse controls: attackers could send diverse passwords to generate prefix queries and overwhelm provider APIs. **Do not treat screening as a “free” operation**.

## 7. Python code: splitting prefixes and matching suffixes locally

The following example shows **purely local data handling**. The functions make no HTTP requests, send nothing over the network, and store no passwords. A separate audited component takes `prefix`, fetches the suffix list from cache or the range API, and passes the body to the matching function.

```python
import hashlib
import hmac
import re

HEX35 = re.compile(r"[0-9A-F]{35}\Z")
MAX_PASSWORD_BYTES = 2048
MAX_RANGE_RESPONSE_CHARS = 1_000_000
MAX_RANGE_LINES = 20_000

def range_parts(password: str) -> tuple[str, str]:
    if not isinstance(password, str):
        raise TypeError("Password must be a Unicode string")
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds application byte limit")

    # SHA-1 is only for lookup indexing, NEVER for password storage.
    digest_hex = hashlib.sha1(raw).hexdigest().upper()
    return digest_hex[:5], digest_hex[5:]

def count_in_range(candidate_suffix: str, response_body: str) -> int:
    if not HEX35.fullmatch(candidate_suffix):
        raise ValueError("Malformed candidate suffix")
    if not isinstance(response_body, str):
        raise ValueError("Response body not properly decoded")
    if len(response_body) > MAX_RANGE_RESPONSE_CHARS:
        raise ValueError("Range response too large")

    found_count = 0
    for index, line in enumerate(response_body.splitlines()):
        if index >= MAX_RANGE_LINES:
            raise ValueError("Response has too many lines")

        parts = line.strip().upper().split(":", 1)
        if len(parts) != 2:
            continue
        suffix, count_text = parts
        if not HEX35.fullmatch(suffix):
            continue
        if not count_text.isdecimal() or len(count_text) > 12:
            continue

        count = int(count_text)
        # Compatible byte/string comparison. This check is only a small
        # part of screening and does not make the whole API constant-time.
        if hmac.compare_digest(candidate_suffix, suffix):
            found_count = count
            # No early return: illustrates keeping matching flow simple.
    return found_count

def check_password_against_loaded_range(
    password: str, response_for_prefix: str
) -> bool:
    prefix, suffix = range_parts(password)
    # Caller MUST ensure response_for_prefix matches the exact prefix.
    # Never send password or full SHA-1 externally.
    _ = prefix
    return count_in_range(suffix, response_for_prefix) > 0

# Simulated test suite: performs zero HTTP requests.
prefix, suffix = range_parts("demo-password-only-for-testing")
simulated_response = suffix + ":7\n" + ("A" * 35) + ":0\n"
assert count_in_range(suffix, simulated_response) == 7
assert check_password_against_loaded_range(
    "demo-password-only-for-testing", simulated_response
)

# Count=0 may be a padding line; not proof of breach.
assert count_in_range(suffix, suffix + ":0\n") == 0
```

**Notes to avoid misinterpreting the sample code:**

- `check_password_against_loaded_range` assumes the caller **fetched the exact response for the queried prefix**. When integrating, pass `prefix` to the cache/network layer and bind responses to their corresponding prefix.
- If a response is truncated, malformed, or from an untrusted provider, “suffix not seen” must not be treated as proof the password is unbreached. Distinguish **successful lookup with no match** from **unable to look up**.
- `hmac.compare_digest` reduces side-channel leakage during fixed-length digest comparison, but does not make every branch, network call, or response timing constant-time.
- `MAX_PASSWORD_BYTES` is an illustrative guard against abnormal inputs; products must define length limits matching their password/passphrase policies.
- Passwords are UTF-8 encoded **without silent trimming or lowercasing**. If a product has explicit Unicode rules, apply them consistently across create and verify.
- Never store full SHA-1 digests or candidate prefixes/suffixes in telemetry or message queues. Minimize sensitive data lifetime in memory after returning a verdict.
- If a provider uses a different response format, use an exact parser for that provider rather than guessing over untrusted content.

### 7.1. What must the network adapter do?

The network layer, if present, accepts **only a validated prefix** and returns a bounded response:

```text
fetch_range(prefix):
    require prefix matches exactly 5 uppercase hex characters
    if trusted_local_cache.contains(prefix):
        return cached_range_response

    request HTTPS GET /range/<prefix> to the approved provider
    enforce connection timeout, response timeout, size and retry budget
    do not attach password, full digest, account ID or email
    do not log request URL/prefix without a privacy review
    validate response and cache only according to policy
    return response
```

Never place passwords in headers, cookies, `User-Agent`, bodies, URLs, query parameters, or retry contexts. If an HTTP client automatically traces requests, **audit what URLs and headers are emitted**.

### 7.2. Why avoid writing code that sends passwords to external APIs?

The example deliberately **omits** any `request_breached_api(password)` function, as that is the exact mistake this topic addresses. Adapter interfaces should make misuse difficult: **accept only a validated prefix**, never raw passwords or user objects holding credentials.

The *privacy by construction* principle can be enforced at type/interface boundaries:

```text
Auth service:          password string --> range_parts()
Range client:          validated prefix --> list of suffixes/counts
Local matcher:         candidate suffix + response --> yes/no/unknown
Password hasher:       password string --> Argon2id/scrypt/etc. hash
Credential store:      stores only final password hash + metadata
```

Keeping these data paths separated makes it auditable what can leave the Auth service.

## 8. Privacy limits of prefix-based queries

### 8.1. A SHA-1 prefix is not complete anonymity

Five hex characters represent **20 bits of digest information**, meaning `16^5 = 1,048,576` possible prefix values. Sending only the prefix avoids giving the provider the full digest directly, yet still reveals **partial information about the candidate**.

If a user's password comes from a small, guessable set, an adversary observing the prefix can hash candidates in that set and find which ones **match the observed prefix**. Additional info about IP, account, time, and behavior makes inference even sharper.

Never claim:

- “Sending only 5 characters means the receiver **cannot** guess the password.”
- “This is a **zero-knowledge** protocol.”
- “Prefixes aren't sensitive, so they can be logged freely.”
- “Not sending verbatim passwords equals zero information disclosure.”

A more accurate statement is: **range queries reduce direct disclosure compared to sending passwords or full digests, yet still carry side-channel and linkability risks**.

### 8.2. Metadata that can be observed

A range lookup provider can observe:

- Calling IP address or organization.
- Timestamp, frequency, query patterns, and requested prefix.
- HTTP client characteristics, cache behavior, or retry patterns.
- Extra details if the app accidentally attaches account IDs, emails, or correlation IDs in headers/logs.

When called **directly from the browser**, the provider sees the end user's IP. When called from the **Auth backend**, the provider normally sees backend infrastructure IPs instead of client IPs, unless the app forwards identifying headers. Even then, the backend must still protect its own range-request logs.

### 8.3. How do caching and padding help?

**Caching by prefix** cuts outbound queries and reduces linkability between user actions and network requests. However, a cache is another data copy needing updates, TTLs, and size bounds.

Some range protocols support **padded responses** to reduce response-size leakage. Padding makes inferring bucket counts from line counts/length harder, yet **does not hide the transmitted prefix**. Parsers must ignore `count = 0` entries when the protocol defines them as padding.

**Never inject fake requests or random delays arbitrarily** and call it a complete fix: it adds load while still leaking patterns. Apply only privacy controls evaluated against your threat model.

## 9. Do not hand passwords to SDKs, scripts, or observability tools

A practical risk is that the app avoids sending passwords to external checking APIs, yet **other libraries** on the same page or backend still see them.

### 9.1. On the frontend

- Analytics/session-replay scripts can capture form inputs if sensitive fields are not masked.
- Third-party JavaScript running in the same origin or page can read password fields prior to HTTPS submission.
- Malicious browser extensions can observe forms; apps cannot treat all extensions as trusted.
- Frontend action/state-store logging can dump passwords into developer tools or telemetry.
- Crash reports can attach form state and request bodies.
- Cloud-backed “password strength” SDKs might transmit typed strings directly.

**Mitigations:** minimize third-party scripts on password pages, enforce CSP and dependency/supply-chain governance, ensure real masking on password fields, test session replay, and keep passwords out of unnecessary state/logs. Never fire breach-lookup API calls on every keystroke.

### 9.2. On the backend

Common pitfalls:

```text
# WRONG PSEUDOCODE — DO NOT USE
logger.info("new password: " + password)
metrics.tag("password", password)
error_report.attach("request.body.password", password)
message_queue.publish({"password": password, "lookup": "breached"})
cache.set("last_checked_password", password)
```

Maintain a **sensitive fields** scrubbing list:

- `password`, `new_password`, `current_password`, `confirm_password`.
- `password_hash`, if logging enables offline cracking.
- Reset tokens, recovery codes, OTPs, session IDs, and access/refresh tokens.
- URLs/queries/headers that might carry secrets.
- Fast fingerprints or user prefixes unless cleared by a privacy review.

Do not rely solely on developers remembering “never log this.” Apply redaction in HTTP middleware, tracing, APM, structured loggers, and API gateways, backed by tests asserting credentials never appear in logs.

### 9.3. End users and customer support

Never ask users to send passwords via email, chat, tickets, screenshots, or support calls to “check if it was breached.” Support staff never need original passwords.

If a user suspects they submitted a password somewhere untrusted, treat it as **potentially compromised**: rotate the password, check for reuse, revoke sessions per risk, and enable MFA/passkeys if appropriate.

## 10. Positive, negative, and unknown: interpreting results correctly

A system must distinguish three states rather than a plain `true/false`:

| Result | Exact meaning | Handling |
|---|---|---|
| **FOUND / positive** | Candidate password appears in the queried dataset version | Disallow as a new password; explain concisely and guide picking another string |
| **NOT_FOUND / negative** | Absent from **the currently queried dataset and scope** | Proceed if other policies pass; **does not prove password was never breached** |
| **UNKNOWN / lookup error** | No reliable verdict due to timeout, disconnect, corrupt data, or unavailable source | Apply an explicit fallback policy; log technical errors without secrets |

**Never treat “not found” as a safety certificate.** A password can still be weak, guessable, newly leaked before ingestion, or outside the dataset's coverage.

### 10.1. What does the count mean?

Some sources return how often a password appears in breached datasets. Counts can indicate prevalence, yet:

- Must not be interpreted as how many people currently use the password.
- Do not guarantee coverage of every breach or source freshness.
- Any positive count usually justifies rejecting a new password per policy.
- Count 0 may represent **padding**, not proof of “0 breaches.”

Do not expose raw counts or full suffixes to the browser when the product only needs a “this password is not permitted” message.

### 10.2. What if the lookup provider fails?

Avoid two policy mistakes:

- **Accidental fail open:** provider times out, code returns `not_breached=False`, and the system assumes screening succeeded.
- **Uncontrolled fail closed:** provider has a brief outage and all registrations/password changes lock indefinitely without support or degraded handling.

Solutions depend on product sensitivity:

1. Use an internal cache or regularly updated local snapshot where available.
2. Track **UNKNOWN** separately; never equate it with NOT_FOUND.
3. For privileged accounts or high-risk actions, temporarily block new password setup when screening fails, with clear explanations and recovery options.
4. For consumer products, an approved degraded policy may allow temporary limits with later checks, without claiming “password verified safe.”
5. Enforce short timeouts, circuit breakers, bounded retries, and monitoring so provider outages do not DoS the Auth service.
6. Never store raw passwords to re-check later in background jobs. If retroactive checks are needed, design a dedicated protected flow honoring data minimization.

## 11. Combining breached-password checks with password KDFs

### 11.1. Screening does not replace password hashing

Even when a password is **not seen** on a breached list, the server must still store it using a dedicated password KDF:

| System | Primary job | How are secrets stored/queried? |
|---|---|---|
| **Breach screening** | Check if candidate appears in known breached datasets | Match local list or prefix/suffix range; **never store raw password** |
| **Argon2id** | Derive memory-hard password hash resisting offline guessing | Fresh salt, memory/time/parallelism, digest and metadata |
| **scrypt** | Derive memory-hard password hash | Fresh salt, N/r/p, derived key and version |
| **bcrypt** | Password hashing with work factor | Embedded salt/cost; manage common 72-byte input limit |
| **PBKDF2** | Multi-round PRF/HMAC password KDF | Fresh salt, iterations, PRF, digest, version |

Never use range-lookup SHA-1 digests as `password_hash` in the DB. Never store plaintext “to re-check next time,” even with encryption at rest. And never replace screening with length-only checks: long strings widely known from leaks remain risky.

### 11.2. Password hashing and salting after screening

Credential creation flow:

```text
new password
    |
    v
input policy and breached-password screening
    |
    +-- FOUND --> ask user to pick another password
    |
    +-- NOT_FOUND + other checks pass
            |
            v
      approved password KDF
      + FRESH random salt
      + current cost
            |
            v
      store encoded hash/metadata only in credential store
```

When **verifying logins**, the server uses the **stored hash's salt/cost**. Fresh salts are generated only when creating new credentials (registration, password change/reset, or planned rehashing). Never mix range-lookup logic with credential-salt recomputation: one checks public breach prevalence, while the other verifies **a specific account's** password.

### 11.3. Distinguishing breached passwords from leaked hash databases

- **Breached password:** a string exposed in dumps, other services, or public releases. Anyone knowing it can try credential stuffing.
- **Breached password hashes:** adversaries can run offline guessing against DB hashes/salts/costs.
- **Guessable password:** may not appear in breached datasets yet still has low entropy.

A strong password KDF makes offline hash cracking more expensive; it **does not stop** someone who already knows the right password from signing in. Screening curbs **re-choosing** known breached passwords, yet also cannot replace MFA/passkeys, rate limiting, anomaly detection, or session protection.

## 12. Protecting login flows and events that require screening

### 12.1. Registration

Screening checks the password **before storage**. Never send verbatim passwords to lookup services, and avoid leaking unnecessary digest/dump details. If rejected, prompt choosing another password.

### 12.2. Password change

A logged-in user generally needs to re-verify their current password or complete appropriate step-up auth, with CSRF protection and attempt limits. **Only the new password** requires breach screening; the current password is verified against the **stored password KDF and salt/cost**.

On success, hash with a password KDF and fresh salt, conditionally update the credential, and **revoke old sessions/refresh tokens** per policy. Never put old or new passwords into emails or telemetry.

### 12.3. Forgot password and account recovery

Recovery needs high-entropy, short-lived, single-use tokens backed by sufficient proof of account control. Once the token validates and policy allows setting a new password, screening must enforce the exact same logic as password change.

Never leak email addresses, account IDs, reset token contents, or account existence to unauthenticated callers just because a password matched a list.

### 12.4. Logging in with a long-lived password

Do not block all logins by default merely because an external API suddenly flags a password as breached: prevent uncontrolled lockouts, ensure safe recovery paths, and avoid creating new leaks via unbounded lookups.

If policy finds a current password is breached, require a **password change only after reliably verifying the user**, paired with risk-based MFA/step-up. Never store plaintext passwords in background jobs “to check later.”

## 13. End-to-end integration pseudocode and security boundaries

The design sketch below isolates operations needing audit. No component sends raw passwords externally.

```text
set_new_password(account, new_password, authorized_change_context):
    assert authorized_change_context.is_verified()
    assert request_over_TLS()
    assert anti_abuse_and_rate_limits_pass()
    assert new_password_input_size_is_reasonable()

    validate_local_password_policy(new_password)

    # Three-state screening policy.
    result = breach_screening_service.check(new_password)
    # Inside check: local dataset or local SHA-1 prefix lookup.
    # Range client receives validated prefix ONLY, NEVER password.

    if result == FOUND:
        return choose_another_password()
    if result == UNKNOWN:
        return apply_explicit_outage_policy()
    assert result == NOT_FOUND

    # Policy-selected KDF library generates fresh salt.
    encoded_hash = approved_password_hasher.hash(new_password)

    update_credential_with_expected_version(account, encoded_hash)
    revoke_old_sessions_if_policy_requires()
    audit_without_password_or_raw_hash()

    return generic_success()
```

**This is pseudocode**, omitting full transaction/session/reauth details. Production must guarantee:

- Credential hash replacement and credential/session epoch increments remain consistent.
- Concurrent password-change requests cannot overwrite a newer password.
- Legacy hash upgrades do not weaken token revocation policies.
- Screening outcomes in state **UNKNOWN** are never silently treated as NOT_FOUND.
- No session-issuance path bypasses MFA, account status, or recovery policies.
- Passwords are never pushed into schedulers, webhooks, or retry messages.

### 13.1. Designing interfaces to prevent mistakes

Functions should have narrow, explicit responsibilities:

```text
check_breached_password(password)      # runs only inside Auth boundary
split_digest_for_range(password)       # returns transient prefix/suffix
range_client.fetch(prefix)             # accepts ONLY validated prefix
range_matcher.match(suffix, response)  # matches locally
password_hasher.hash(password)         # derives KDF hash with fresh salt
password_hasher.verify(hash, password) # verifies with stored salt/cost
credential_store.update(encoded_hash)  # stores properly formatted credentials only
```

Never build an HTTP client with a `send_password_to_provider(password)` method and hope developers never misuse it. Type boundaries, API contracts, secret redaction, and egress testing prevent mistakes by design.

## 14. Privacy testing: proving data never leaves the boundary

### 14.1. Testing matrix

| Scenario | What to verify |
|---|---|
| Registration with password in test dataset | Policy rejects; logs/network **contain no password** |
| Registration with unseen password | KDF creates hash + fresh salt; SHA-1 fingerprint not stored as credential |
| Valid password change | Verifies current password with stored salt/cost; screens new password; saves new hash only |
| Range lookup | Only 5-hex prefix transmitted; no password/full SHA-1/suffix/account ID |
| Range response with positive count | Suffix matched **inside Auth service**; new password rejected |
| Range response with count 0 or padding | Not treated as a breach hit |
| Range response malformed or oversized | UNKNOWN/error; never returns NOT_FOUND |
| Provider timeout/5xx | Explicit outage policy, bounded retry, no password logged |
| Non-existent account | No account existence leaked via messages or screening endpoints |
| Password with Unicode, spaces, emoji | Consistent encoding; no silent `trim`/lowercasing |
| Very long password or request flood | Blocked by size limits, rate limiting, and admission control |
| Session replay/analytics/error tracking enabled | Password fields masked/redacted; URLs/traces contain no secrets |
| Prefix cache | TTL, access controls, and refresh rules work as specified |
| Backend accidentally injects identifying headers | Contract tests block account email/ID in range requests |
| Stale offline breach dataset | Update dates, source status, and refresh workflow enforced |
| Password breached after registration | Warning and password-change paths exist, not just one-time signup checks |

### 14.2. Verifying network egress and logs with synthetic data

In an authorized test environment:

1. Use **unique synthetic test passwords**, never real users' passwords.
2. Attach a mock provider/test HTTP proxy to record **outbound request schemas**.
3. Assert requests carry only valid prefixes—no passwords, full digests, candidate suffixes, emails, or account IDs.
4. Inspect queries/bodies/headers/URLs across logs, traces, error reports, and session replay for sensitive data scrubbing.
5. Test provider errors, retries, timeouts, and cache misses.
6. Verify no third-party script reads password field values.
7. Whenever a leak vector is found, fix the boundary/API contract and assess whether real-data incident response is required.

**Never put real passwords into tests.** Even network captures holding test secrets should be stored with appropriate permissions; avoid test practices that normalize exporting secrets.

### 14.3. Questions a privacy review must answer

- Who can receive **any data derived** from a candidate password?
- Could prefixes be logged at proxies, APM, providers, or gateways?
- Do direct browser API calls expose user IPs and fingerprints?
- Can the provider correlate query timing with accounts via headers or request IDs?
- Are cache retention, deletion policies, and non-storage of plaintext commitments enforced?
- If the provider alters API formats, does the parser fail safely or falsely report NOT_FOUND?
- Is there a local/offline option for high-security environments?
- Are egress controls/audits blocking connections to unapproved external domains?

## 15. Real-world scenario: “Improving security” yet accidentally leaking passwords

A team adds a notification feature checking if a password is breached. The frontend integrates a third-party SDK, which executes:

```javascript
// WRONG PSEUDOCODE, DELIBERATELY SHOWING A DESIGN FLAW
async function checkPasswordWrong(password) {
  return fetch("https://outside.example/password-check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
}
```

The developer argues the URL uses HTTPS, so the password is “safe.” Later, auditors discover the SDK also attaches the user's email and device identifier in telemetry. A user merely trying to **sign up for a new account** just had their verbatim password handed to another organization.

### 15.1. Vulnerability analysis

1. **Broken trust boundary:** a third-party provider received an unnecessary plaintext password just to check breaches.
2. **Linkability risk:** email and device identifiers tie the password directly to an account.
3. **Storage risk:** no control over vendor request logging, retention, or internal access.
4. **Supply-chain risk:** a third-party SDK runs on a page with password inputs.
5. **Unsolved by TLS:** TLS secures transport to that vendor, without stopping the vendor from knowing the password.
6. **Hashing on the frontend and sending full SHA-1** still risks dictionary cracking on weak passwords and does not match local screening privacy.

### 15.2. Fixing the architecture

- Remove plaintext transmission to third parties and audit egress/logs over the exposure window.
- Move screening into the **trusted Auth backend** or use a local breached list.
- If using a range API, transmit only the prefix per an approved protocol; never send account IDs, emails, candidate suffixes, or full hashes.
- Remove SDKs with unnecessary password access, enforce CSP, and mask telemetry.
- Re-test with proxy/mocks to verify provider requests contain only permitted metadata.
- If evidence shows real passwords left the boundary, treat it as a **credential-exposure security incident**—assess scope, notify/rotate passwords/revoke sessions per policy and obligations.
- Never use user-submitted passwords for training, analytics, or testing beyond user consent and approved security rules.

**Lesson:** a feature intended to detect breached passwords can create a brand-new breach if it sends those passwords to an unauthorized recipient.

## 16. Pitfalls to avoid

| Pitfall | Accurate explanation |
|---|---|
| “Never send passwords over the network” | In traditional password auth, clients send passwords over **TLS to the trusted Auth backend**; what to avoid is sending them to third parties or insecure channels |
| “HTTPS makes sending passwords to any API safe” | TLS does not stop the receiving endpoint from reading or logging secrets |
| “Sending full SHA-1 is anonymous” | Unsalted SHA-1 of weak passwords lacks cost and can be dictionary-cracked |
| “A 5-hex prefix leaks nothing” | It reveals 20 digest bits and query metadata; it is not zero-knowledge |
| “Knowing the prefix means knowing the exact password” | A prefix does not uniquely identify a password; local suffix matching is needed, yet small candidate sets remain guessable |
| “If SHA-1 checks the list, use it to store passwords too” | Lookup fingerprints and credential password KDFs are two different problems |
| “Absent from the list means the password is completely safe” | Lists always have coverage, freshness, and source-quality limits |
| “If provider times out, treat as unbreached” | UNKNOWN differs from NOT_FOUND; define an explicit outage policy |
| “Breached password is still long, so it's fine” | Widely known passwords get replayed in credential stuffing |
| “Salting makes breached-list matching easier” | Unique salts make every account's digest different; range lookup typically uses local deterministic fingerprints against the corpus |
| “Browser `input type=password` prevents SDKs from reading it” | Scripts running on the page can still read input values if permitted |
| “Logging hashes instead of passwords is safe” | Unsalted full SHA-1 and raw account password hashes remain sensitive data |
| “Only check breached passwords at login” | Registration/change/reset are primary checkpoints; login checks must avoid abuse and lockouts |
| “Breach screening replaces Argon2id/bcrypt/scrypt/PBKDF2” | No; screening reduces choosing known passwords, while KDFs defend stored credentials against offline guessing |
| “MFA makes breached passwords harmless” | MFA adds defense, yet passwords may still be reused, phished, or create risk elsewhere |

## 17. “Do not send plaintext passwords” implementation checklist

- [ ] **Never send plaintext passwords** to breached-password lookup services or providers that do not need the password.
- [ ] Only the trusted Auth backend receives passwords in traditional auth over TLS; never place passwords in URLs/queries.
- [ ] Never send unsalted **full SHA-1/SHA-256(password)** in place of plaintext and assume it is safe anonymization.
- [ ] If using range lookup, transmit only the valid prefix; match suffixes inside the trusted boundary.
- [ ] Maintain a threat model covering prefix leakage, IP, timing, correlation IDs, and URL logs.
- [ ] Consider offline/local checking when privacy requirements are high.
- [ ] Never log passwords, full hashes, reset tokens, OTPs, bearer tokens, or sensitive derived data.
- [ ] Minimize frontend third-party scripts, enforce CSP/masking, and keep SDKs from reading password inputs needlessly.
- [ ] Enforce timeouts, response size caps, retry budgets, circuit breakers, rate limits, and cache policies on breach lookup APIs.
- [ ] Parse suffix/count syntax strictly and separate positive, negative, and UNKNOWN states.
- [ ] Never mistake `count=0`/padding rows for confirmed breached passwords.
- [ ] Screen appropriately at registration, password change, and reset; avoid unbounded external queries on every bad login.
- [ ] Reject discovered breached passwords when **creating new passwords**, with clear guidance.
- [ ] Never market `NOT_FOUND` as proof a password was never breached or is sufficiently strong.
- [ ] Post-screening, still hash accepted passwords with a **dedicated KDF + fresh salt**.
- [ ] Benchmark KDF costs and cap CPU/RAM and concurrent executions.
- [ ] Keep reauthentication/step-up, single-use recovery tokens, and session revocation in change/reset flows.
- [ ] Run mock/proxy tests proving outbound requests contain no passwords, full digests, candidate suffixes, or user identities.
- [ ] Maintain breached-source update plans, incident monitoring, and response procedures if credentials ever left the boundary.

## 18. Self-check questions

1. How does “do not send plaintext passwords” differ for **third-party lookup services** versus the **application's own Auth backend**?
2. Why doesn't HTTPS make sending plaintext passwords to an external provider necessary or privacy-safe?
3. If the frontend hashes with SHA-1 and sends the full digest to a provider, why can weak passwords still be guessed?
4. Roughly how many bits of information does a 5-hex-character SHA-1 prefix lookup reveal?
5. What kinds of metadata can a prefix recipient observe besides the prefix itself?
6. Why does the provider return a suffix list while candidate suffix matching stays internal?
7. Why can SHA-1 appear in a breached-password lookup protocol yet **must not be used to store passwords**?
8. What are the pros and cons of an offline list versus a range lookup?
9. If a Bloom filter returns “possibly present,” why may a confirmation step be needed?
10. Through what paths can passwords leak via frontend SDKs, session replay, APM, or access logs?
11. When a range API times out or returns malformed data, why must it never return NOT_FOUND?
12. Why doesn't a NOT_FOUND verdict mean a password is strong or has never been breached?
13. At which password-lifecycle points should screening run, and why avoid external queries on every failed login by default?
14. Should a password present in a breached corpus still be accepted when creating a new credential simply because it is long?
15. Beyond the password itself, what components are required when creating a new password hash after screening?
16. Why should revoking old sessions/refresh tokens be considered during a password change?
17. If a third-party SDK ever received real passwords, what needs checking during incident response?
18. How do you test with synthetic data that a system never leaks passwords or full digests outside the Auth service boundary?

**Key takeaway:** Breached-password checking truly raises security only when it **does not become a new password-leak channel itself**. Keep plaintext passwords strictly within the Auth service scope over TLS; **never send verbatim passwords or easily cracked full hashes to third-party APIs**. Pick local lists or privacy-reviewed prefix/suffix models, separate FOUND/NOT_FOUND/UNKNOWN, block SDK/log/telemetry leaks, and continue storing credentials with password KDFs like Argon2id, scrypt, bcrypt, or PBKDF2 using proper salts and costs.
