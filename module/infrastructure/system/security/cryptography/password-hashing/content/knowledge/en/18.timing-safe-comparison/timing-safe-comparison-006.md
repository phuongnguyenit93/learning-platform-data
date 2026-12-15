# Network timing: detecting and reducing timing leaks in login

## 1. What is network timing?

**Network timing** (*remote timing side-channel*) is the phenomenon where someone observing a system's response times remotely can infer partial information that the application did not intend to disclose. In a login application, signals can come from how secrets are compared, whether an account exists or not, the password verification algorithm, account lock status, or other execution branches.

For example, two login requests both receive the message **“Invalid login credentials”**, yet:

- For a **non-existent** account, the server replies after a lookup and skips hash verification.
- For an **existing** account, the server invokes Argon2id or bcrypt before replying.

If the time difference is systematic, an observer can attempt to infer **which accounts are registered**, even though the response content is identical. This is a form of *account enumeration* via timing.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, understanding timing is necessary to build a **secure password storage and verification** flow—not merely choosing Argon2id/bcrypt/scrypt/PBKDF2 with good salts and work factors. A strong KDF against offline guessing does not automatically guarantee that every branch of the login API avoids timing leaks.

> **Main point:** “Constant-time” is a desired property of a **specific secret-handling operation**, not a promise that **every HTTP request has identical latency**. Security requires designing secret comparisons, authentication execution paths, responses, abuse controls, and monitoring together.

## 2. Why can a remote observer perceive timing?

When a client sends a request to a server, the client can measure the elapsed time from sending until receiving the response. That duration comprises multiple components:

\[
T_{\text{response}} \approx
T_{\text{network}}+
T_{\text{gateway}}+
T_{\text{queue}}+
T_{\text{database}}+
T_{\text{KDF}}+
T_{\text{logic}}+
T_{\text{response-body}}.
\]

This is a **conceptual** breakdown, not quantities always separable by a client's clock. Some stages can overlap or be influenced by thread scheduling, caching, data transfer, and system load.

Sources of fluctuation include:

- Network distance, propagation delay, and route changes.
- TCP/TLS handshakes, connection reuse, and re-established connections.
- Reverse proxies, CDNs, API gateways, load balancers, and rate limits.
- Hot or cold DB/caches, contention, and worker queues.
- CPU scheduling, GC, memory, concurrent requests, and I/O operations.
- Differences in response body size, redirects, cookies, or headers.

**TLS encrypts the transmitted content**, but does not automatically make requests take the same duration. The client still knows when it sent the request and when the response arrived. Therefore, “we already use HTTPS” cannot be treated as a cure-all for timing side-channels.

~~~mermaid
flowchart LR
    A["Client sends HTTPS request"] --> B["Internet / proxy / gateway"]
    B --> C["Account lookup"]
    C --> D{"Authentication branch"}
    D -->|"Has hash to verify"| E["Argon2id / bcrypt / scrypt / PBKDF2"]
    D -->|"Skip verify"| F["Return immediately"]
    E --> G["HTTPS response"]
    F --> G
    G --> H["Client observes timing"]
~~~

The diagram shows that leaks can occur **even when the hash comparison itself uses a safe function**. The “skip verify” branch exposes a cost discrepancy far larger than a byte comparison.

## 3. Timing leaks in secret comparison

An ordinary comparison function may exit immediately upon finding a differing byte:

~~~python
def unsafe_equals(expected: bytes, supplied: bytes) -> bool:
    if len(expected) != len(supplied):
        return False
    for a, b in zip(expected, supplied):
        if a != b:  # Early exit at the first mismatch position.
            return False
    return True
~~~

If processing cost depends on how many leading bytes match, execution time can depend on secret information. Under favorable conditions, repeated measurements can help distinguish certain cases. **This is an example of code not to use for comparing secrets**.

In Python, use `hmac.compare_digest()` when comparing two secret values converted to the **same data type** and expected format:

~~~python
import hmac

def compare_fixed_size_tags(
    expected_tag: bytes, supplied_tag: bytes
) -> bool:
    # In a real protocol, format/length must be validated at the boundary.
    if len(expected_tag) != 32 or len(supplied_tag) != 32:
        return False
    return hmac.compare_digest(expected_tag, supplied_tag)
~~~

The function above is an example for a **32-byte tag/HMAC or digest**, not a replacement for a **password** verification function. For Argon2id/bcrypt/scrypt/PBKDF2, use the **password hashing library's verification API**. Do not extract digests manually and compare with `==` or invent a custom hashing formula.

### How precise is “Constant-time”?

In a comparison context, a *timing-safe* implementation generally avoids letting the **position of the first mismatched byte** determine the amount of work; however:

- Inputs of **different lengths or types** can still follow different paths. `compare_digest()` documentation does not promise to hide all length information.
- Character transcoding, JSON parsing, Base64 parsing, memory allocation, exceptions, and I/O outside the comparison function can still take varying amounts of time.
- High-level `==` operators in Python/JavaScript carry no *constant-time* contract for secret data.
- Even optimized cryptographic libraries must be kept updated and tested in the target runtime/hardware and threat model.

**Do not say:** “Using `compare_digest()` makes the login endpoint respond in constant time.” The accurate statement is that it limits a **specific class of leaks within the comparison**.

## 4. Larger leaks usually sit in authentication branches

Many remote timing flaws come not from small byte comparisons, but from business-logic branches:

| Scenario | Potentially faster branch | Potentially slower branch | Information at risk of exposure |
| --- | --- | --- | --- |
| Account does not exist | Skips password KDF | Account exists, runs bcrypt/Argon2id | Account existence |
| Wrong vs. correct password | Returns right after verify | Handles MFA, writes session, updates history | Auth status or next step |
| Locked/disabled account | Rejects before KDF | Active account, runs KDF | Account status |
| Old hash vs. new hash | Legacy SHA-256 is very fast | High-work-factor Argon2id | Credential type/age |
| Login needs rehash | Verify only | Verify and generate new hash | Hash upgrade state |
| DB/cache lookup | Cache hit | Cache miss or expensive DB query | Object existence or state |
| Invalid token | Early parse error | MAC or signature fully verified | Kind of token failure |

Not every timing difference is an exploitable vulnerability. A risk becomes significant when an attacker can **control inputs**, measure accurately enough, and infer protected information with meaningful confidence.

### Case study: account enumeration

Suppose an application returns HTTP 401 with the same message for every failed attempt. Logic:

~~~text
user = database.find(username)
if user is None:
    return generic_auth_failure()

valid = password_hasher.verify(user.password_hash, password)
if not valid:
    return generic_auth_failure()
~~~

In this case, the missing-account branch completely omits the KDF cost. Even though both return the same error, **service time can differ**. One way to narrow the difference is running a **dummy password hash verification** with controlled parameters when an account is not found, after applying rate limits and resource controls.

Adding a dummy hash **is not sufficient to guarantee** protection against every form of account enumeration. You must also inspect HTTP status codes, error bodies, response sizes, redirects, cookies, headers, and related processing steps.

## 5. Noise models: is network timing always exploitable?

**No.** Network latency contains substantial variance. A microsecond-level discrepancy in a single comparison can be very hard to observe over the Internet; a tens- or hundreds-of-milliseconds discrepancy from skipping Argon2id can stand out more clearly under certain conditions.

However, **noise is not a reliable security control**. If a difference is systematic and an observer can gather many samples, statistics can sometimes distinguish groups even when individual measurements are noisy.

Example **synthetic figures, not real measurement results**:

| Request type | p50 total response | p95 total response | Interpretation |
| --- | ---: | ---: | --- |
| Group A, skips KDF | 42 ms | 88 ms | Lower median |
| Group B, runs Argon2id | 168 ms | 230 ms | KDF cost can cause a notable gap |
| Group C, same KDF but different DB/cache | 166 ms | 305 ms | High tail latency does not prove a secret-comparison bug |

These numbers merely illustrate why you must inspect **timing distributions**, not a single request or mean value. A gap between two groups can stem from caches, the database, or proxies rather than password leakage; investigate using **server-side observability** and testing in an authorized environment.

### Interpretation mistakes

- “There is jitter, so timing attacks are definitely impossible”: **false**.
- “Two requests differ by 20 ms, proving a vulnerability”: **insufficient data**.
- “Nearly equal p50 means no leak”: **insufficient**; p95/p99 and other test groups also matter.
- “End-to-end latency equals the comparison function's time”: **false**; it comprises many components.
- “No difference on one test machine proves constant-time”: **false**; measurement sensitivity and threat models have limits.

## 6. Distinguishing password KDF duration from a timing leak

A password KDF is designed to be **deliberately resource-intensive**. This is part of defending against offline guessing.

| Algorithm | Prominent cost | Login timing considerations |
| --- | --- | --- |
| **Argon2id** | Memory `m`, passes `t`, parallelism `p` | Records with different costs can take different verify times; manage RAM load |
| **bcrypt** | Cost scales roughly exponentially (`2^cost`) | Two records with different costs can exhibit clearly different verify times |
| **scrypt** | Memory and CPU cost via `N, r, p` | Latency and peak memory also depend on load and implementation |
| **PBKDF2** | Iteration count with HMAC/PRF | Latency generally rises with iterations; less memory-hard than Argon2id/scrypt |

During verification, libraries typically use the **stored record's salt and cost**. Thus, during a system migration, users with legacy hashes and new hashes can exhibit different timing distributions.

Do not try to eliminate differences by **lowering the work factor** or dropping the KDF. Instead, prioritize:

1. Creating new hashes with an approved secure configuration.
2. Planning rehashing upon successful user verification with conditional record updates.
3. Setting retirement timelines for legacy algorithms or enforcing password resets where needed.
4. Monitoring timing and overall latency so discrepancies do not inadvertently expose unnecessary info via the API.

There is no rule requiring every record to **take the exact same number of milliseconds**. What is needed is reducing meaningful leaks in branches that must stay non-public, while preserving KDF security and availability.

## 7. Designing defenses for non-existent accounts

A helpful technique is using a **dummy hash** with a valid KDF configuration for the missing-account case. The server still pays a similar verification cost rather than returning immediately after lookup.

The Python example below illustrates verification logic with **argon2-cffi** on **in-memory** test data. It is not a full production API; for simplicity, real HTTP, repositories, MFA, and rate limiting are omitted.

~~~python
# Install: python -m pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; benchmark before production.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

TEST_USERS = {
    "demo@example.test": {
        "hash": hasher.hash("vi-du-passphrase-chi-dung-cho-test"),
        "enabled": True,
    }
}

# Pre-generated and kept stable; same cost policy as active records.
DUMMY_HASH = hasher.hash("dummy-credential-khong-dung-dang-nhap")


def check_credentials(identifier: str, supplied_password: str) -> bool:
    # Production must rate-limit and bound input size before calling this.
    record = TEST_USERS.get(identifier)
    stored_hash = record["hash"] if record is not None else DUMMY_HASH

    try:
        password_matches = hasher.verify(stored_hash, supplied_password)
    except (VerificationError, InvalidHashError):
        password_matches = False

    return bool(
        record is not None
        and record["enabled"]
        and password_matches
    )


assert check_credentials(
    "demo@example.test", "vi-du-passphrase-chi-dung-cho-test"
)
assert not check_credentials("nobody@example.test", "bat-ky")
assert not check_credentials("demo@example.test", "mat-khau-sai")
~~~

Key points in the code:

- Non-existent accounts also run `verify()` against a valid hash using the same algorithm family and configured cost.
- The outcome **can never be treated as a valid login** when no real record exists, even if verifying against the dummy hash somehow returned `True`.
- Never generate a new dummy hash **per request**, as that adds unnecessary KDF creation work and makes latency variation harder to control.
- Verify password hashes only with the **library API**. Never compare password bytes directly against hashes or put plaintext passwords in the database.

### Limits of this approach

**A dummy hash does not guarantee both request types take constant time:**

1. Account lookup can have different cache hits/misses and DB latencies.
2. Legacy hashes may use a different cost than the current dummy hash.
3. Locked, disabled, MFA-redirected, or rehash-needed accounts have distinct branches.
4. Concurrent KDF operations change CPU/RAM/queue behavior.
5. HTTP responses, cookies, redirects, logging, and exceptions can create differences.

On the other hand, a dummy hash increases cost for **all bogus usernames**. Without rate limits, bots can force the server to burn CPU/RAM simply by requesting non-existent accounts. Hence you must apply **rate limiting before the KDF**, cap concurrent KDF tasks, use bounded queues, and monitor capacity.

## 8. HTTP responses are also a disclosure channel

Even if total timing is close, a login endpoint can still accidentally leak information:

| Client observation | Bad example | Mitigation |
| --- | --- | --- |
| **Error content** | “Account does not exist” vs. “Wrong password” | Use a generic message for auth failures |
| **HTTP status** | 404 for missing username, 401 for wrong password | Design consistent status codes for the same failure class |
| **Response length** | One branch includes extra detail | Standardize error schemas/bodies for sensitive failures |
| **Redirect** | Real-account branch redirects elsewhere even before auth | Transition steps only per policy and appropriate auth level |
| **Set-Cookie / session** | Creating a special session on a failure branch | Never issue a login session before sufficient authentication |
| **Rate-limit behavior** | Differing throttle thresholds accidentally enumerate usernames | Evaluate differences as part of the threat model |
| **Timing** | Skipping KDF or calling DB differently | Test real branches and reduce meaningful gaps |

**Not every step after a correct password must masquerade as an error.** An application may prompt for MFA after verifying the first factor. The goal is not leaking **unnecessary information** prior to the appropriate verification level, not forcing every HTTP flow into an identical response regardless of state.

### What does TLS help with, and what does it not?

TLS protects password confidentiality and response content in transit, so it must be used for login. However, TLS **cannot hide request/response timing** from the client sending the request. Nor does it prevent caching, redirects, response size differences, or differing success/failure behaviors.

## 9. Should you add random delay to mask timing?

Adding `sleep(random_delay)` or enforcing a minimum response floor can **make measurements harder to separate** in some cases, yet it is not a core security control.

Example:

~~~python
# Do not treat this as sufficient protection against timing attacks.
import random
import time

def weak_timing_mask():
    time.sleep(random.uniform(0.05, 0.15))
~~~

Why should you not depend on this?

- If two branches have **systematically different latencies**, adding random jitter does not necessarily eliminate distinguishability given enough samples.
- Fixed sleeping increases queuing, consumes connections/workers, and lowers capacity.
- Random delay cannot hide **differing error payloads**, redirects, HTTP statuses, or response sizes.
- Checking “have we waited long enough?” is itself affected by scheduling, timeouts, and subsequent processing.

If a system uses protocol-layer timing padding for a specific threat, it must be designed and evaluated independently. **Prioritize fixing the source of the leak**: use proper comparisons, avoid skipping KDF on sensitive state, unify responses, enforce auth policy, and control load.

## 10. Evaluating timing in an authorized test environment

Timing side-channels require evaluation through **threat modeling**, testing, and measurement. Never guess from a gut feeling like “the endpoint feels slightly slow” or probe an external service without explicit testing authorization.

### 10.1. Building test cases

Create **synthetic accounts managed by the test team** and define scenarios:

1. **Non-existent** username + trial password.
2. **Existing** username + wrong password.
3. **Disabled** account, using test-team-controlled data.
4. Accounts with **legacy hashes** and **new hashes** at approved KDF parameters.
5. Accounts requiring MFA and accounts not requiring MFA at the appropriate verification stage.
6. Synthetic tokens with valid/invalid formats, if the same endpoint validates tokens.

Hold non-target variables steady: environment, configuration, proxy, CPU quota, request size, TLS connections, and DB/cache state where possible. Avoid sending traffic volumes that impact production.

### 10.2. Measuring both client and server sides

**Client-side** tracks total duration and observable HTTP states. **Server-side** should record internal per-stage metrics: lookup, KDF verify, queue wait, MFA handling, rehash, and session write.

Never log **passwords, hashes, tokens, sensitive salts, or peppers**. Even public salts should generally be omitted from logs unless required for investigation; metrics usually only need the algorithm, config cohort, and aggregate status.

### 10.3. Reading distributions instead of single samples

Use many samples from **each group**, interleaving test cases to avoid bias from time-varying load; record p50, p95, and p99 when sample counts are sufficient and observe spread.

| Metric | Meaning | Limitations |
| --- | --- | --- |
| **Median / p50** | Typical latency | Can hide slow tails and brief load spikes |
| **p95 / p99** | Tail latency percentiles | Needs enough samples; noisy if sample count is small |
| **Spread / dispersion** | Degree of variation, helps spot noise | Does not by itself prove presence/absence of a leak |
| **Timeout/throttle rate** | Behavior under overload/limits | Can skew measurements if two groups hit limits differently |
| **Server-side KDF duration** | Confirms hash ran at expected cost | Does not cover all HTTP and DB paths |

There is no **fixed millisecond threshold** proving safety. Consider what info leaks, sampling feasibility, assumed load, and response structure. Observing no difference in a test **is not mathematical proof of constant-time**.

## 11. Python example analyzing collected measurements

The example below uses **hard-coded synthetic data** and sends zero network requests. It demonstrates summarizing p50/p95 for two measurement groups already collected by a test team.

~~~python
import math
import statistics

# Synthetic durations in milliseconds, NOT real test results.
missing_user_ms = [82, 79, 101, 75, 89, 88, 93, 84, 110, 78]
wrong_password_ms = [156, 143, 151, 164, 147, 171, 160, 154, 182, 149]


def summary(samples_ms: list[float]) -> dict:
    ordered = sorted(samples_ms)
    p95_idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return {
        "count": len(ordered),
        "median_ms": statistics.median(ordered),
        "p95_ms": ordered[p95_idx],
        "min_ms": ordered[0],
        "max_ms": ordered[-1],
    }


print("No such user:", summary(missing_user_ms))
print("Wrong password:", summary(wrong_password_ms))
~~~

With only **10 samples** per group, p95 is highly unstable and must not be reported as proof of a vulnerability. These synthetic numbers only show **how to read summary statistics**. Real assessments need adequate sample counts, variance analysis, load profiles, confounding factors, and server instrumentation.

### What can a single network measurement prove?

Usually just **one observation of end-to-end latency** under specific conditions. Even 1,000 samples cannot distinguish causes properly if collection is biased (e.g., all group A runs hit cold caches while group B hits warm caches). Collection methodology matters as much as sample size.

If a notable discrepancy appears, inspect **redacted internal logs/metrics** first to pinpoint the diverging stage, then fix the design and re-test.

## 12. Connection to hash upgrades and multi-algorithm login

Systems often go through a transition from legacy SHA-256, bcrypt, or PBKDF2 to Argon2id. Depending on the record, verification time can vary widely.

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as API
    participant D as Database
    participant K as Password KDF
    U->>A: Login over TLS
    A->>A: Rate limit and input bounds
    A->>D: Fetch credential + status
    D-->>A: Scheme + hash + version
    A->>K: Verify per stored scheme
    K-->>A: Result
    alt Failure
        A-->>U: Uniform error response
    else Success
        A->>A: Risk policy / MFA
        opt Hash needs upgrade
            A->>K: Create new hash with new salt and cost
            A->>D: CAS by credential version
        end
        A-->>U: Issue session if eligible
    end
~~~

A safe workflow must guarantee:

- **No fallback to legacy algorithms** once a record has been upgraded to Argon2id.
- Never use raw SHA-256 to store new passwords; use a dedicated password KDF with proper salt and work factor.
- Upgrade hashes **after successful verification**; update conditionally to avoid overwriting concurrent password changes.
- If a password was compromised, **rehashing the same password does not invalidate it**; reset/revoke credentials and at-risk sessions.
- Assess timing discrepancies from historical costs, since certain account cohorts may be classifiable by timing. Leaking hash age does not immediately compromise passwords, yet it may be an unnecessary signal.
- Never sacrifice KDF strength or availability just to “flatten” every latency.

### Timing does not replace hash data protection

An API with safe comparison can still store raw SHA-256 and remain vulnerable to fast offline cracking if the DB leaks. Conversely, a DB using salted Argon2id properly can still leak account enumeration if the endpoint skips the KDF per username.

Both defense layers must be engineered separately: **password hashing against offline cracking** and **side-channel reduction on the online authentication path**.

## 13. Preventing abuse and DoS when applying dummy hashes

Because Argon2id/scrypt require RAM and bcrypt/PBKDF2 require substantial CPU, a policy where “every failed login runs verify” lets bots overload the server using arbitrary random usernames.

| Control | Purpose | Notes |
| --- | --- | --- |
| **Rate limit before KDF** | Reduce requests paying hash costs | Combine multiple signals; avoid locking out legitimate users too easily |
| **Concurrency limits** | Prevent unbounded parallel Argon2id/scrypt runs | Use bounded queues and overload rejection policies |
| **Input size limits** | Prevent massive requests from wasting resources | Do not silently truncate passwords; still support long passphrases |
| **Monitor CPU/RAM/queues** | Spot load pressure and branch discrepancies | Avoid logging user secrets |
| **Unify auth errors** | Reduce user enumeration via status/body | Still audit timing, redirects, cookies, and headers |
| **MFA where appropriate** | Reduce credential stuffing and takeover risk | Does not solve offline cracking if hash DB leaks |
| **Track rehashing** | Manage extra cost on valid logins | Do not pass plaintext passwords to background jobs or logs |

A dummy hash configuration can follow the **current cost policy**, yet if the database holds older lower-cost hashes, timing can still differ. Treat it as a **partial leak mitigation**, not “absolute anti-timing”.

## 14. Common mistakes

**“Just using HTTPS hides server timing.”** False. Clients themselves still measure request-response duration even though payloads are encrypted.

**“Network noise stops all timing attacks.”** False. Noise makes measurement harder, yet systematic gaps can still be observed with proper statistical methods.

**“Using `hmac.compare_digest()` makes every auth flow constant-time.”** False. It addresses suitable comparisons, not DB/KDF/MFA/HTTP branches.

**“You should compare Argon2id hashes manually with compare_digest instead of the library verify.”** False. Use the password KDF verification API to handle salts, costs, and storage formats.

**“If HTTP status and error message match, user enumeration is impossible.”** Not necessarily. Timing, redirects, cookies, body lengths, or rate-limiter responses can still differ.

**“To hide timing, adding a random sleep is enough.”** False. Random delays do not eliminate the root leak and can reduce service capacity.

**“Non-existent accounts should always return immediately to save CPU.”** Needs balance. Returning immediately can expose timing; dummy hashing is one mitigation option, requiring abuse controls because it uses resources.

**“Every request must take exactly 200 ms.”** Unrealistic and not what constant-time means. Networks, scheduling, and load vary; meaningful controls target the specific secrets needing protection.

**“Observing no timing leak in 10 samples means it is safe.”** False. Sample counts and test setup are insufficient for that conclusion.

**“Timing-safe login prevents cracking hashes if the database is stolen.”** No. Offline protection needs KDFs, salts, password policies, and incident response; timing-safety addresses a different class of endpoint risks.

## 15. Network timing defense checklist

- [ ] Identified what information can be inferred from the endpoint: account existence, status, hash scheme/cost, MFA, and sessions.
- [ ] Secret data comparisons use appropriate APIs, such as `hmac.compare_digest()` for tags/digests of valid types and lengths.
- [ ] Passwords use the `verify()` API of Argon2id/bcrypt/scrypt/PBKDF2; no custom hash comparison.
- [ ] Non-existent branches do not skip the entire KDF without evaluating account enumeration risk.
- [ ] If using a dummy hash, selected a sound configuration and protected resources with pre-KDF rate limits and concurrency caps.
- [ ] Audited status codes, bodies, redirects, cookies, headers, response sizes, and timing together.
- [ ] Tested with synthetic accounts in an authorized environment using representative sample sizes and server-side metrics.
- [ ] Monitored p50/p95/p99, queue wait, DB latency, KDF latency, timeout rates, and burst-load behavior.
- [ ] Did not treat random sleeps or timing padding as substitutes for fixing the design.
- [ ] Defined hash/cost upgrade policy, controlled legacy hash verification, and disallowed post-migration fallback.
- [ ] Never log passwords, tokens, peppers, or sensitive verifiers; protected DB credentials and backups.
- [ ] Deployed TLS, MFA where appropriate, rate limits, monitoring, and session management to defend online login.

## 16. Self-check questions

1. **What is network timing?** Observing response times remotely to infer internal information an application did not intend to expose.
2. **Why does TLS not eliminate timing side-channels?** TLS protects payload confidentiality, not when a client sends a request and receives its response.
3. **What risk does early-exit comparison carry?** Execution time can depend on the first differing position between secret bytes and supplied input.
4. **Does `hmac.compare_digest()` make an entire login endpoint constant-time?** No. It only helps curb leaks in an appropriate comparison, not DB/KDF/HTTP steps.
5. **Why can a non-existent username respond faster than a wrong-password username?** Because the server may skip the KDF when no account is found.
6. **What does a dummy hash solve, and what new risk does it create?** It narrows timing gaps between branches, yet consumes CPU/RAM and can be abused by bots to cause overload.
7. **Does network noise prove a timing leak cannot exist?** No; noise can mask a difference in a single probe while a systematic gap remains observable.
8. **How does the purpose of Argon2id/scrypt/bcrypt/PBKDF2 differ from timing-safe comparison?** KDFs raise offline password guessing cost; safe comparison reduces data-dependent leakage in verification or secret-checking steps.
9. **If new hashes have a higher cost than old hashes, what must be done?** Maintain controlled legacy verification, upgrade hashes upon valid login, test timing discrepancies, and protect capacity.

**Takeaway:** **Network timing** is an information-leak channel that can persist **even with HTTPS and generic error messages**. To reduce risk, use proper secret comparisons, review branches that skip the KDF, consider dummy hashing, measure behavior both remotely and server-side, and keep rate limits/MFA plus salted, well-costed password hashing in place. No single `sleep()` or `compare_digest()` call replaces secure authentication design.
