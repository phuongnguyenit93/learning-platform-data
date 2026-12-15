# Preventing Credential Stuffing with Rate Limiting and Defense in Depth

## 1. What Is Credential Stuffing?

**Credential stuffing** is the practice of testing **identifier-and-password pairs leaked or harvested from external sources** against a login service, hoping users **reused the same password** across systems. Attackers usually do not need to guess passwords from scratch: the test list already contains likely-valid combinations.

Hypothetical example: a user sets the same password on forum A and application B. Forum A's credential database leaks. An attacker tests that email–password pair on B; if B relies solely on passwords with no additional defenses, the account on B can be taken over even though B's password hashes **were never leaked**.

This is one reason why using Argon2id, bcrypt, scrypt, or PBKDF2 **is not enough to protect the entire login flow**. A password KDF with proper salts and work factors raises the cost of **offline hash cracking**, yet when the attacker **already knows the exact reused password**, they only need one online request to verify it.

Within the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, defending against credential stuffing is an essential part of **login flow protection**, alongside secure password storage, breached-password screening, verification, hash upgrades, and session management.

> **Principle:** Never rely on a single IP limit as your sole shield. Defense requires combining **multi-dimensional rate limiting**, risk detection, MFA/passkeys, non-reuse password policies, account-state privacy, and load controls ahead of the password KDF.

## 2. Distinguishing Credential Stuffing, Brute Force, Password Spraying, and Offline Cracking

| Behavior | Primary Input | Goal | Key Defenses |
| --- | --- | --- | --- |
| **Credential stuffing** | Many leaked username/email and password pairs | Find accounts reusing known secrets | Multi-dimensional rate limits, anomaly detection, MFA/passkeys, denylists |
| **Password spraying** | One or a few common passwords tested across many accounts | Evade per-account lockout thresholds across wide targets | Global limits, IP/source-group limits, distributed pattern detection |
| **Online brute force** | Many guessed passwords against one account | Find a password via the auth API | Identifier and identifier–source pair rate limits, MFA |
| **Offline password cracking** | Copy of hash and salt database | Crack passwords without calling the API | Argon2id/scrypt/bcrypt/PBKDF2, unique salts, proper cost, password denylists |
| **Session/token theft** | Stolen cookies, access tokens, or refresh tokens | Access accounts without guessing passwords | Token protection, session management, detection, and revocation |

Credential stuffing **does not necessarily generate many failures on a single account**. Bots may test just one or two pairs per account while spreading across thousands of accounts and IP addresses. Consequently:

- Limiting solely **by account** can miss distributed traffic.
- Limiting solely **by IP** can miss botnets or disrupt many users behind one NAT.
- Locking accounts solely on repeated failures can be turned into a **mass account-lockout tool** (*denial of service*).

**Do not treat HTTP 401 as definitive proof of an attack.** Legitimate users mistype passwords, devices cache stale credentials, and automated clients sometimes mis-retry. Risk detection must combine multiple signals and include mitigations to protect real users.

## 3. Threat Model and Consequences

Suppose a service exposes a login API backed by properly stored password hashes. The attacker does not know the application's salts, peppers, or hashes, yet holds username–password pairs leaked elsewhere.

~~~mermaid
flowchart TD
    A["Identifier & password pairs leaked elsewhere"] --> B["Bot tests pairs against login endpoint"]
    B --> C{"Rate limit + risk controls"}
    C -->|"Over limit"| D["Slow down, reject, or challenge"]
    C -->|"Admitted"| E["Load credential and call password KDF verify"]
    E --> F{"Password matches?"}
    F -->|"No"| G["Generic error; emit safe telemetry"]
    F -->|"Yes"| H["MFA/passkey/risk checks and account state"]
    H --> I{"Eligible for session?"}
    I -->|"No"| J["Block or require additional verification"]
    I -->|"Yes"| K["Issue controlled session; monitor anomalies"]
~~~

Impacts of a single successful takeover can include reading personal data, abusing promotions, placing unauthorized orders, transferring funds, changing recovery emails, enrolling attacker-controlled MFA, or minting API keys. **Stuffing defenses must extend into post-login actions**, not stop at the password match.

### Three Axes Attackers Can Manipulate

1. **Frequency:** Request volume by IP, network range, device, identifier, or global service.
2. **Content:** Identifiers, passwords, input variations, and client metadata that can be forged.
3. **Distribution:** Multiple IPs/ASNs, bots, proxies, or access origins that keep local counters blind to the big picture.

Never assume one IP maps to one user, or one `User-Agent` maps to one genuine device. These signals can be shared, dynamic, or client-controlled.

## 4. Rate Limiting Must Protect Two Distinct Goals

**Online guessing prevention:** Reduce how many credential guesses can complete in a given timeframe and create room for detection, step-up verification, or revoking exposed secrets.

**Resource protection:** Prevent high request volumes from forcing the server to run CPU/RAM-heavy password KDFs and degrading availability for legitimate users.

| What to Limit | Why It Matters |
| --- | --- |
| **Inbound requests admitted** | Keeps queues, DBs, and verifiers from flooding before pass/fail is known |
| **Concurrent KDF executions** | Argon2id/scrypt can consume heavy RAM; bcrypt/PBKDF2 consume heavy CPU |
| **Failed authentication attempts** | Provides signals for password-guessing detection and risk controls |
| **MFA/challenge attempts** | Stops attackers from pivoting from password stuffing to OTP/push spam |
| **Issued sessions / tokens** | Curbs abuse of valid logins, untrusted devices, or long-lived tokens |
| **Global / tenant-wide rate** | Stops multi-IP campaigns testing many accounts at low per-pair frequency |

A good limiter is not "count wrong passwords and lock the user." It must balance **request volume**, **successful-hit risk**, and **fairness** across users.

## 5. Rate-Limit Dimensions to Combine

These dimensions address different forms of attack distribution:

| Limiting Dimension | Illustrative Logical Key | What It Detects or Curbs | Drawback If Used Alone |
| --- | --- | --- | --- |
| **Source IP** | `login:ip:<trusted-ip>` | Bursts from a single origin | NAT/VPN affects multiple users; bots rotate IPs |
| **Network range / ASN** | `login:net:<network>` | Related pools of IPs | Can collaterally block legitimate ISPs or cloud ranges |
| **Submitted identifier** | `login:id:<hmac-id>` | Many attempts targeting one login name | Attackers can throttle real victims |
| **IP + identifier pair** | `login:pair:<ip>:<hmac-id>` | Concentrated guesses from one source on one account | Botnets can split pairs across distinct IPs |
| **Device / session / risk context** | `login:device:<risk-key>` | Suspicious device behavior | Clients clear cookies, spoof `User-Agent`, or evade fingerprints |
| **Global endpoint / tenant** | `login:global` or `login:tenant:<id>` | Wide campaigns hitting many accounts | Risk of degrading the whole service when exceeded |
| **Post-password-match** | Auth-event risk score | Anomalous hits from new origins, impossible travel, MFA failures | Cannot replace limits enforced before the password KDF |

### Identifiers May Not Exist Yet

**Before verification**, do not assume a submitted identifier maps to a real account. If `login:id` counters are created only for **existing** names, an observer can use 429 or timing differences to enumerate accounts.

Build **rate-limit keys from policy-normalized identifiers before DB lookup** for both existing and non-existent cases. Validate identifier length and data type before touching the counter store to prevent attackers from creating unbounded keys.

For email, **do not blindly lowercase or strip dots or `+` tags across all providers** unless your product defines that rule. Canonicalization must match account lookup exactly; otherwise attackers craft variants to evade limits or collide with real users.

### Never Blindly Trust Client-Sent IP Headers

Behind a reverse proxy, the client IP may sit in `X-Forwarded-For` or a trusted infrastructure header. Use it only after the gateway **validates the proxy chain and strips untrusted headers**—never grab the first segment of an arbitrary Internet header. Otherwise, attackers rotate displayed addresses to evade limits.

## 6. Limiting Algorithms: Fixed Window, Sliding Window, and Token Bucket

| Technique | Principle | Pros | Limitations |
| --- | --- | --- | --- |
| **Fixed window counter** | Allows up to `q` requests per fixed time window | Simple to implement, small memory footprint | Can burst across the boundary of two windows |
| **Sliding window log** | Stores timestamps of requests in the trailing interval | Accurate count within the rolling window | High memory/write cost under heavy traffic |
| **Sliding window counter** | Estimates rolling window counts from adjacent counters | Lighter than logs | Interpolation introduces estimation error |
| **Token bucket** | Bucket holds up to `B` tokens; refills at rate `r` | Permits small bursts while bounding long-term rate | Requires atomic updates across multiple nodes |
| **Leaky bucket / queue shaping** | Processes requests at a steady controlled pace | Smooths load | Long queues raise latency and consume resources |

In a **token bucket**, if `b(t)` is available tokens, `B` is capacity, and `r` is tokens added per second:

\[
b_{\mathrm{new}}=
\min\left(B,\;b_{\mathrm{old}}+r\Delta t\right).
\]

Each admitted request consumes one token when at least one is available. A rejected request **need not push the bucket negative**; the system can return an estimated retry interval or enforce another policy.

**Illustrative mental model only:** a bucket of capacity 10 refilling 1 token every 6 seconds allows short bursts while averaging ~10 requests/minute long-term. This is **not a recommended production threshold**; user density, mobile networks, password-manager login patterns, MFA setup, and service risk all differ.

### Why Measure Thresholds in Real Environments?

- Too low locks out real users after a couple of typos.
- Too high lets bots test too many leaked password pairs.
- IP-only rules penalize corporate/campus NAT networks.
- Identifier-only rules let attackers **throttle victims**.
- When a KDF takes 100–300 ms or heavy RAM, hardware capacity caps request throughput even before an attack is detected.

**Rate limits are risk- and load-adaptive controls**, not magic numbers copied from tutorials.

## 7. Python Practice: In-Memory Multi-Dimensional Token Bucket

The snippet below illustrates a **single-process** limiter. Every request must obtain tokens from **all dimensions** (IP, identifier, pair, and global). If any dimension is empty, the request is rejected **before the password KDF**.

The goal is conceptual understanding; **do not deploy verbatim into distributed production** because state is process-local, keys can grow unbounded, restarts wipe counts, and multiple instances are unprotected. Quotas and numbers are **synthetic study values**.

~~~python
import hashlib
import hmac
import secrets
import threading
import time


class LayeredTokenBuckets:
    """Illustrative token bucket, atomic within a single process."""

    def __init__(self):
        self._lock = threading.Lock()
        # key -> (tokens, last_refill_monotonic)
        self._state = {}

    def allow(self, specs: list[tuple[str, float, float]]):
        # Each spec is (key, capacity, refill_tokens_per_second).
        now = time.monotonic()
        candidate = {}
        longest_retry = 0.0

        with self._lock:
            for key, capacity, rate in specs:
                if capacity <= 0 or rate <= 0:
                    raise ValueError("Invalid limiter policy")
                previous_tokens, previous_time = self._state.get(
                    key, (capacity, now)
                )
                elapsed = max(0.0, now - previous_time)
                tokens = min(
                    capacity, previous_tokens + rate * elapsed
                )
                candidate[key] = (tokens, now)

                if tokens < 1.0:
                    longest_retry = max(
                        longest_retry, (1.0 - tokens) / rate
                    )

            # Refill state only; deduct nothing if ANY dimension
            # lacks tokens to avoid partial deductions.
            if longest_retry > 0:
                self._state.update(candidate)
                return False, longest_retry

            for key, (tokens, refreshed_at) in candidate.items():
                self._state[key] = (tokens - 1.0, refreshed_at)
            return True, 0.0


limiter = LayeredTokenBuckets()

# Ephemeral secret for demo. Production: load from secret manager,
# keep stable across deployments, and follow a rotation policy.
HMAC_KEY = secrets.token_bytes(32)


def identifier_counter_key(canonical_identifier: str) -> str:
    digest = hmac.new(
        HMAC_KEY, canonical_identifier.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return "id:" + digest


def before_password_verify(
    verified_client_ip: str,
    canonical_identifier: str
) -> tuple[bool, float]:
    # verified_client_ip must come from a trusted proxy/gateway.
    # canonical_identifier must follow account lookup rules,
    # validated for length and format before calling this function.
    user_key = identifier_counter_key(canonical_identifier)

    policies = [
        (f"ip:{verified_client_ip}", 30.0, 30.0 / 60),
        (user_key, 8.0, 8.0 / (15 * 60)),
        (f"pair:{verified_client_ip}:{user_key}", 4.0, 4.0 / (10 * 60)),
        ("login:global", 600.0, 600.0 / 60),
    ]
    return limiter.allow(policies)


ip = "198.51.100.10"  # Documentation-reserved IP range.
identifier = "demo@example.test"
for _ in range(4):
    allowed, _ = before_password_verify(ip, identifier)
    assert allowed

allowed, retry_after = before_password_verify(ip, identifier)
assert not allowed and retry_after > 0
~~~

### Reading the Code Correctly

1. **All dimensions are checked before the KDF**, not updated only when passwords fail. Limiting only after Argon2id still lets attackers bottleneck the server prior to blocking.
2. **Identifiers are HMAC-hashed** so plaintext emails do not appear in counter keys. Here HMAC protects **Redis/log key privacy**, not password hashing.
3. Checking and deducting tokens is guarded by a `threading.Lock`, making it consistent **within one process**, yet non-atomic across multiple service instances.
4. If any dimension lacks quota, the code **does not deduct tokens** from the remaining dimensions for that request. This is a design choice; spam-monitoring limiters might still record **all rejected requests** in a separate counter/metric to detect floods.
5. Quotas, refill rates, and retry intervals in the example **are not standard safe defaults**. Tune against SLOs and fairness tests.
6. `_state` can grow unbounded if attackers submit many fake identifiers. Production stores require **TTLs, key eviction, cardinality caps, sharding, and resource quotas**.

**Important:** `canonical_identifier` must be computed **before DB lookup** under uniform rules for both existing and non-existent accounts; never allow clients to pick counter keys arbitrarily. The limiter also needs global/IP caps so surges of brand-new identifiers cannot exhaust key storage.

## 8. Distributed Deployment: Atomicity and Uniform Policy Across Nodes

In production, requests cross multiple API nodes:

~~~mermaid
flowchart LR
    A["Users / bots"] --> B["Gateway / WAF"]
    B --> C["Login API node A"]
    B --> D["Login API node B"]
    C --> E["Shared rate-limit store"]
    D --> E
    E --> F{"Quota + KDF slot available?"}
    F -->|"No"| G["Throttled / challenge"]
    F -->|"Yes"| H["Verify password + MFA"]
~~~

If each node tracks counters locally, attackers gain extra quota as load balancers spread requests. You therefore typically need:

- A **shared state store** or a gateway tier enforcing consistent policy.
- **Atomic operations** so two concurrent requests never both see "one token left" and both proceed.
- **TTLs** on counter keys, caps on active key counts, and memory controls.
- **Store failure handling rules:** full fail-open risks KDF overload; full fail-closed disrupts login. Define a risk-based degradation policy protecting resources.
- **Idempotency** for related flows when clients retry on timeouts, preventing unintended double-counting.
- **Reliable clocks** for window math: use monotonic clocks in-process and the store's native timing mechanism when distributed.

### Redis Lua Example: An Atomic Fixed-Window Counter

This snippet illustrates **one limiting dimension** with a window starting at the first request. Redis executes the script atomically on a suitable instance, avoiding separate `GET` and `SET` races:

~~~lua
-- KEYS[1] = server-generated key, never raw email or password
-- ARGV[1] = maximum requests in window
-- ARGV[2] = window TTL (milliseconds)
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("PEXPIRE", KEYS[1], tonumber(ARGV[2]))
end
local ttl = redis.call("PTTL", KEYS[1])
local allowed = 0
if current <= tonumber(ARGV[1]) then
    allowed = 1
end
return {allowed, current, ttl}
~~~

**This is not a full multi-dimensional limiter**: running separate scripts per dimension increments other counters even when one dimension already denied the request. If *all-or-nothing* across buckets is required, build an **explicitly evaluated multi-key atomic operation** or tiered enforcement. In Redis Cluster, multi-key scripts must also satisfy **hash slot** rules; never assume atomic Lua execution across nodes or partitions.

Even when requests are repeatedly blocked, this script keeps incrementing `current` until TTL expires. That counts incoming request volume rather than acting as a token bucket; monitor counter overflow, TTLs, and capacity caps. Use counters within a **resource-bounded architecture**, never as automatic proof that an account is compromised.

## 9. Where to Place Limiters in the Login Flow

A sensible conceptual order:

1. **Edge/gateway:** Block clearly abusive traffic, cap HTTP body size, connections, and request rates; resolve true client IP from trusted sources.
2. **Application:** Validate/canonicalize the identifier, then enforce **multi-dimensional rate limits** before DB/KDF calls.
3. **Credential lookup:** Fetch record and account state without exposing existence in error messages.
4. **Password verification:** Call the `verify()` API for Argon2id/bcrypt/scrypt/PBKDF2 using the record's stored salt and cost.
5. **Post-password-match risk:** Decide MFA, step-up, device checks, and session issuance.
6. **Event recording:** Emit safe metrics and anomaly signals aiding investigations without logging secrets.

~~~text
HTTPS request
  -> gateway validation, edge limit
  -> parse + validate identifier, password size
  -> per-IP + per-identifier + per-pair + global limit
  -> bounded KDF concurrency
  -> database credential lookup / account-state check
  -> password KDF verify
  -> MFA/risk/state/credential-version check
  -> issue rotated session token when fully authenticated
~~~

DB lookup and KDF slot acquisition can be ordered to fit the architecture (e.g., acquiring the KDF slot right before verification), provided **heavy cryptographic work never runs ahead of all limits**.

### Login Flow Pseudocode

~~~python
def login_flow(request):
    # Pseudocode: functions below represent components to implement,
    # not standalone runnable code.
    ensure_https_and_csrf_policy(request)
    validate_request_size_and_format(request)

    identifier = canonicalize_identifier(request.identifier)
    source_ip = trusted_client_ip(request)

    if not layered_limiter_allow(identifier, source_ip):
        return generic_throttled_response()

    # Some systems mitigate enumeration using a dummy verifier;
    # that technique never replaces rate limits or KDF concurrency budgets.
    record = lookup_account(identifier)
    encoded_hash = record.hash if record else DUMMY_HASH

    with bounded_password_kdf_slot():
        password_ok = password_hasher.verify(
            encoded_hash, request.password
        )

    if not record or not password_ok or not record.is_allowed:
        record_safe_failed_login_event(identifier, source_ip)
        return generic_auth_failure()

    # Do not issue a session on password alone when MFA is still pending.
    require_mfa_or_step_up_when_needed(record, request)
    return issue_session_after_rechecking_auth_state(record)
~~~

In real systems, `password_hasher.verify()` can throw invalid-format or cost errors; handle them via the library and **restrict permitted algorithms and costs**. Never wrap everything in a `try/except` that swallows infrastructure outages and reports a wrong password without internal alerting.

**Never scope limiters exclusively to existing accounts** or let throttled responses turn into a username-probing oracle. When using a dummy hash to narrow timing differences between existing and non-existent accounts, place rate limits and KDF concurrency caps **before** dummy computation.

## 10. Preventing Account Enumeration via HTTP, Timing, and 429s

An API can return "Invalid email or password" for every failed login yet still leak accounts via:

- Different HTTP status codes: 404 for unknown emails, 401 for wrong passwords.
- 429s appearing only when the username matches a real record.
- Redirects, cookies, headers, or body lengths varying with account state.
- Response times differing sharply when missing usernames skip the KDF altogether.
- Account lockout or CAPTCHA branches displaying differently.

**For authentication failures**, use a sufficiently generic message, such as:

> Unable to sign in with the credentials provided. Please check your details or use the account recovery process.

When rate-limited, `429 Too Many Requests` (optionally with `Retry-After`) may be appropriate, provided **when** 429 triggers and wait durations do not depend directly on whether an account exists. Build identifier counters for submitted identifiers **regardless of whether the account is stored**, and evaluate the impact of per-IP and per-tenant rules.

### Does a Dummy Hash Solve Everything?

**No.** For missing accounts, verifying a dummy hash at policy cost narrows timing gaps. However:

1. DB/cache lookups can still differ.
2. Legacy hashes may have differing costs.
3. MFA, locked, or disabled branches take different paths.
4. Dummy verification **consumes RAM/CPU**, enabling DoS if limits do not sit ahead of the KDF.

**You do not need every request to take the exact same number of milliseconds.** The aim is removing meaningful leaks within your threat model—not adding random sleeps or burning infinite resources chasing strict "constant-time" execution.

## 11. Why Hard Account Lockouts Can Backfire

A rule like "five wrong attempts locks the account for 24 hours" stops password guessing on an account, yet outsiders **can deliberately type five wrong passwords for every email they know**, locking owners out (DoS).

Mitigation options:

- **Time-bounded throttling** rather than prolonged hard lockouts on a single threshold.
- **Adaptive step-up:** Require MFA or trusted factors on high-risk activity after verifying prerequisites.
- **Combine IP/identifier/pair/global limits** so consequences do not fall solely on the account owner.
- **Offer protected recovery** and security alerts on anomalous activity without creating new enumeration channels.
- **Testable, explainable risk rules:** Avoid blocking users who travel, switch mobile networks, or share IPs.
- **Rate-limit MFA attempts separately** so attacks do not pivot into OTP or push spam.

An overly rigid policy forcing real users to reset passwords daily drives them toward simpler passwords or disabling security features. Measure **false positives**, recovery time, and support burden.

## 12. Distributed Credential Stuffing: Why IP Limits Fall Short

In a distributed attack, bots may send only a few requests per IP and one guess per identifier across many network regions. No single bucket crosses its threshold, yet **aggregate behavior** is clearly anomalous.

Additional signals to track:

| Signal | Useful Insight | Limitations / Privacy |
| --- | --- | --- |
| Rising service-wide login error rate | Possible bulk credential testing | Can also reflect client bugs or outages |
| Many distinct identifiers from one source cluster | Password spraying / stuffing pattern | Corporate VPN/NAT gateways look like clusters |
| Low hit rate combined with high request volume | Bulk credential lists being tested | Does not prove every request is a bot |
| Valid logins from unfamiliar devices or locations | Account takeover risk | Geolocation can be imprecise |
| One account accessed from many sources quickly | Probing from distributed networks | Legitimate users roam networks and use multiple devices |
| Burst of new sessions, refresh replay, or sudden email/MFA edits | Post-compromise activity | Must be weighed against normal user workflows |

### Risk-Based Defenses

When anomalous event clusters appear, escalate defenses selectively:

1. Tightly throttle or challenge **sources showing suspicious patterns** without punishing the whole system.
2. Require **risk-based step-up verification** after a password match instead of granting full-privilege sessions automatically.
3. When password compromise is confirmed, force a **password change**, revoke active sessions/refresh tokens, and encourage MFA/passkeys.
4. Send security notifications without embedding tokens, passwords, or sensitive data.
5. Audit false positives before widening blocks to whole ASNs, countries, or IP ranges.

**Never block entire countries or ASNs by default** over a handful of bad requests; coarse blocks severely harm legitimate customers and accessibility. Base broad blocks on threat models, permitted telemetry, and privacy policies.

## 13. MFA, Passkeys, and Non-Reused Passwords

Rate limiting slows guessing, yet **a leaked credential pair can succeed on the very first try**. Post-password-match defenses are therefore indispensable.

### MFA

MFA requires proving an additional factor. When implementing:

- Prefer **phishing-resistant methods** where possible, such as WebAuthn/FIDO2/passkeys or security keys.
- For OTP/TOTP, limit verification attempts and code-send rates so attackers cannot brute-force the second factor.
- Never treat unlimited **push approvals** as safe due to *MFA fatigue*. Rate-limit challenges and alert users.
- Never skip MFA automatically simply because the password matched; verify session/risk state and MFA recovery paths.

### Passkeys

Signing in with passkeys/WebAuthn eliminates **password reuse** risks and adds phishing resistance through key-based authentication. Where password fallback remains enabled, **that fallback path still needs full stuffing protection**, even when passkeys are the default.

### Password Denylist

During **registration, password change, or password reset**, check new passwords against known breached/common password lists before hashing. Use local lists or privacy-preserving range lookups; **never send plaintext passwords to external services**. Avoiding listed passwords does not make a password unguessable, yet rejecting common choices cuts reuse and offline-guessing risk.

**Never use a denylist at the login endpoint to infer whether someone guessed a real password**; only the password KDF against the account's current credential decides password validity.

## 14. Costs of Argon2id, bcrypt, scrypt, PBKDF2, and DoS Resistance

Rate limiting acts as a shield ahead of resource-intensive password KDFs.

| KDF | Costs to Account for Against Stuffing | Key Notes |
| --- | --- | --- |
| **Argon2id** | Memory `m`, iterations `t`, parallelism `p`; total RAM under concurrent calls | Generally preferred for new systems when library/infra support fits |
| **scrypt** | Memory driven by `N, r` and work driven by `p` | Cap simultaneous KDFs and peak memory |
| **bcrypt** | CPU time scales roughly as `2^cost` | Watch legacy ~72-byte input limits in many libraries |
| **PBKDF2** | CPU cost scales with PRF/HMAC iterations | Parameters must meet current guidance and compatibility needs |

Illustrative estimate: if one Argon2id call uses **64 MiB** primary memory and **24 verifications** run concurrently, that portion alone takes roughly:

\[
24\times64\ \text{MiB}=1536\ \text{MiB}=1.5\ \text{GiB}.
\]

This is theoretical and **excludes** overhead, threads, runtime, database clients, and other workers. Therefore:

- **Cap concurrent KDFs** using a properly sized semaphore or worker pool.
- **Enforce bounded queues and backpressure** when over capacity—never hold tens of thousands of waiting requests in RAM.
- **Cap password input length** generously enough for long passphrases without silently truncating passwords.
- Keep work factors strong against offline cracking and size capacity via benchmarks—never swap a password KDF for raw SHA-256 just to "handle more logins."
- Measure p95/p99 latency, CPU/RAM, active KDFs, queue wait times, throttle/timeout rates, and stability of unrelated APIs.

A good limiter keeps the server from **running the KDF on every bot request**. Overly tight limits, however, block real users—so maintain fairness and recovery paths.

## 15. Telemetry and Privacy Protection

Detecting stuffing requires observability across events, yet **never requires—and must never record—user passwords**.

| Safe to Measure / Record Appropriately | Never Record in Logs / Analytics |
| --- | --- |
| Request counts, 401/429 counts, failed MFA challenges | Plaintext passwords or candidate password guesses |
| IPs/networks governed by retention policies | Password hashes, unnecessary salts, peppers, reset tokens |
| HMAC identifier keys, bucket versions, source status | Raw emails paired with guessed passwords or crackable hashes |
| KDF algorithm, cost tier, aggregate latency | Session cookies, access/refresh tokens, `Authorization` headers |
| Distinct accounts targeted within a window | Excessive device data lacking privacy justification |
| Login success/failure ratios and anomalous sources | Full traces capturing sensitive request bodies |

**HMAC-hashing identifiers** in counter keys avoids storing plaintext emails in certain data stores, yet still links events per user and requires access controls and retention limits. Keep HMAC secrets in a **secret manager**, never hardcoded in production source code.

### Minimum Operational Dashboard

- Login requests/second and 401, 429, 5xx rates globally and per tenant.
- Targeted identifier counts, distinct source IPs/networks, burst profiles, and success-after-many-failures ratios.
- End-to-end p50/p95/p99, KDF duration, queue wait, CPU/RAM, saturation, and timeouts.
- Failed MFA challenge rates, push spam, refresh replay, and suspicious session mutations.
- False positives: fraction of legitimate users throttled, recovery time, and support contacts.
- Rate-limit store health: latency, errors, TTL/evictions, and active key count.

Configure alerts around **trends and context**, not isolated error ratios. An identity-provider outage can also spike login failures with zero credential stuffing occurring.

## 16. Testing the Defense Strategy

Testing must use only **synthetic accounts and passwords controlled by the test team** in authorized environments. Never test leaked credential lists against third-party services.

| Case | Expected Outcome |
| --- | --- |
| One IP sends burst over quota | Rejected before KDF with appropriate metrics and response |
| One identifier targeted by many IPs | Identifier/risk rules restrict attempts without relying solely on IP |
| Many identifiers from one IP | IP/tenant/global rules curb frequency |
| Distributed bot sending few requests per IP | Telemetry catches service-wide trend and triggers risk step-up |
| Non-existent account hit at same pace as real account | 429/status/body behavior does not accidentally confirm existence |
| Forged `X-Forwarded-For` values | Gateway trusts only verified IP/forwarded chains; bucket evasion fails |
| 100 legitimate users behind shared NAT | Fair rate limits prevent mass false lockouts |
| Attacker spams wrong passwords at victim | Unauthenticated requests never cause indefinite hard lockout |
| Password matches on high-risk device | MFA/step-up and session checks enforced per policy |
| MFA OTP/push spammed | MFA endpoint enforces dedicated limits and monitoring |
| Limiter store fails | Approved degraded behavior activates, protecting KDF capacity and alerting |
| Two nodes process near-limit requests concurrently | Atomic counters/buckets prevent race overruns |
| Redis keys grow from fake identifiers | TTLs, cardinality caps, and memory limits hold |
| High load with Argon2id/scrypt | RAM/CPU/queues stay bounded; backpressure works |
| Legacy low-cost hashes vs. higher-cost hashes | Does not excessively leak schemes or bypass limiters |
| Valid login concurrent with password change | Does not mint sessions from superseded credentials |
| Many failures followed by anomalous success | Emits risk event, enforces MFA/alerts, avoids over-privileged session |
| Password reset or signup also abused | Dedicated limits apply rather than blindly reusing login quotas |

### Performance Testing

Measure both **individual KDF executions** and the **end-to-end login path** under normal, peak, and burst traffic. Rising concurrency can spike CPU/RAM/queues and degrade p95/p99 even at modest requests/second.

Distinguish **incoming requests**, **throttled requests**, **requests admitted to the KDF**, and **completed authentications**. Measuring API throughput alone without tracking concurrent KDFs misrepresents DoS resilience.

## 17. Phased Rollout and Failure Handling

Because rate limiting directly affects user logins, roll out with close observability:

1. **Measure baseline:** Legitimate traffic, typo rates, NAT/VPN profiles, users/tenants, SLOs, and KDF capacity.
2. **Run shadow mode** where architecture permits: compute which requests would be throttled without blocking yet; inspect false positives.
3. **Enable progressively by cohort or tenant** using approved quotas and fast rollback.
4. **Combine multi-dimensional policies:** Ensure no single rule locks out real accounts permanently.
5. **Set clear alerts:** Saturation metrics, 429 spikes, cache/Redis outages, bot trends, and MFA failures.
6. **Test infrastructure failures:** Redis outages, gateway bypasses, clock skew, multi-region failover, reconnects, and post-outage bursts.
7. **Tune with real data:** Provide support workflows for affected users and enforce data retention caps.

### When the Rate-Limit Store Is Unavailable

No single fail-open or fail-closed rule fits every endpoint. Services may:

- Enforce **stricter local emergency limits at the gateway/process** rather than sending every request straight to the KDF.
- Lower KDF concurrency and bound queues, shedding excess load when verification capacity is unprotected.
- Prioritize pre-authenticated flows or trusted origins while avoiding spoofable backdoors.
- For high-risk actions, **reject controllably** until safe state resumes, per SLOs and incident playbooks.

Never interpret a Redis error as "every login is safe, verify without limits." At the same time, avoid leaving legitimate users stranded without recovery paths. Test these architectural trade-offs beforehand.

## 18. Common Misconceptions

**"Strong Argon2id eliminates the need for rate limiting."** False. Argon2id resists offline hash cracking; stuffing tests leaked credential pairs online through the API and still imposes CPU/RAM load.

**"Per-IP rate limiting stops every botnet."** False. Bots distribute across many IPs and send few pairs per source.

**"Locking accounts after 5 wrong tries is safest."** Not necessarily. Attackers can intentionally lock out legitimate users' accounts.

**"Return 429 only for real accounts."** Dangerous. Differing throttling leaks which usernames exist.

**"Trust `X-Forwarded-For` because it holds the real IP."** False unless validated by a trusted gateway; clients can spoof headers.

**"MFA isn't needed if login is rate-limited."** False. A reused leaked credential pair can match on the very first attempt.

**"MFA completely solves credential stuffing."** Not absolutely. Phishing, session hijacking, MFA fatigue, and weak recovery paths remain risks; prefer phishing-resistant factors.

**"Downgrading password KDF to SHA-256 for load is reasonable."** No. That severely weakens offline hash defense; solve capacity with rate limiting, sizing, and proper KDFs.

**"In-memory counters per node work for a 20-node cluster."** False. Each node gets a separate quota unless coordinated via shared state or gateway policies.

**"Token buckets have one universal recommended threshold."** False. Quotas depend on SLOs, UX, user behavior, load, and risk; example numbers are not standards.

**"Generic error text prevents account enumeration."** Insufficient. Timing, status codes, rate limits, and differing branches still leak state.

**"Lots of failed logins guarantee an attack is underway."** No. Product bugs, SSO outages, stale credentials, or forgetful users also cause failure spikes.

**"Blocking an entire country or ASN always beats risk analysis."** No. Broad blocks heavily disrupt real users; act on evidence, testing, and policy.

**"Password denylists replace rate limiting."** No. Denylists prevent weak secrets at creation time, whereas rate limits constrain online credential testing.

## 19. Credential Stuffing Defense Checklist

- [ ] Distinguish stuffing, spraying, online brute force, and offline cracking in the threat model.
- [ ] Enforce rate limits **before the password KDF**, protecting both DB/gateway and compute capacity.
- [ ] Combine IP, identifier, pair, and tenant/global quotas rather than relying on one IP or account alone.
- [ ] Generate identifier keys **before DB lookup** for both existing and missing accounts; avoid turning 429s into enumeration signals.
- [ ] Canonicalize identifiers consistently; bound input length and limiter key count.
- [ ] Trust client IPs only from verified gateways/proxies; ignore self-asserted forwarded headers.
- [ ] Use bucket/window algorithms and counter stores with **atomic** updates, TTLs, and memory caps.
- [ ] Handle limiter-store failures, load-balancer bypasses, multi-node/multi-region setups, and sync windows.
- [ ] Avoid indefinite hard lockouts from unauthenticated wrong guesses; provide fair recovery.
- [ ] Enforce MFA—preferring passkeys/phishing-resistant factors—and rate-limit MFA endpoints.
- [ ] Check password denylists on creation/change/reset; never use lists for login verification.
- [ ] Store passwords properly using Argon2id/scrypt/bcrypt/PBKDF2, unique salts, and benchmarked costs.
- [ ] Cap concurrent KDF executions and queue depth, monitoring RAM/CPU/p95/p99 under peak load.
- [ ] Return failure messages that hide account state; audit timing, HTTP statuses, headers, and redirects.
- [ ] Monitor anomalous successes, MFA failures, token/refresh replays, and post-login activity.
- [ ] Exclude plaintext passwords, tokens, hashes, and excessive device data from logs; secure metrics and retention.
- [ ] Load-test multi-IP traffic, shared NAT, multi-account sprays, missing identifiers, Redis failures, and races.
- [ ] Prepare rollout plans, shadow mode/rollback, and credential-stuffing incident playbooks.

## 20. Self-Check Questions

1. **How does credential stuffing differ from online brute force?** Stuffing primarily tests identifier–password pairs leaked elsewhere; brute force generates many guesses to find a secret.
2. **Why are Argon2id-hashed passwords still vulnerable to stuffing?** Attackers may already hold the plaintext password from another breach and verify it online on the first try.
3. **Why is IP-only limiting insufficient?** Bots distribute across many IPs, while legitimate users behind NAT share one IP.
4. **Why must identifier limits apply to non-existent usernames too?** So 429 responses and timing differences do not become an account-existence oracle.
5. **Why not trust every `X-Forwarded-For` header?** Clients can forge headers arbitrarily unless normalized and stripped by a trusted proxy/gateway.
6. **What two key parameters define a token bucket?** Bucket capacity `B` and token refill rate `r`.
7. **Why cap concurrent KDFs separately from requests/second?** Multiple simultaneous Argon2id/scrypt verifications can exceed RAM/CPU budgets even at moderate RPS.
8. **What is the flaw in hard-locking after a few wrong guesses?** Attackers can deliberately lock out victims' accounts.
9. **How does MFA help when a leaked password matches?** It demands a second factor before issuing a session, curbing account takeover.
10. **Are per-node in-memory counters enough for multi-node systems?** No; shared state or consistent gateway enforcement is required.
11. **When the rate-limit store fails, should every request hit the password KDF unrestricted?** No; apply an approved degraded policy that still protects service availability.
12. **Which metrics help spot distributed stuffing?** Aggregate failure rates, distinct accounts targeted, source diversity, anomalous successes, MFA failures, and temporal correlation.

**Remember:** **Preventing credential stuffing** requires more than raising password hash work factors. Attackers test **passwords leaked elsewhere**, sometimes matching on the very first attempt. Protect APIs with **multi-dimensional rate limiting, atomic counter updates, and concurrent KDF caps**, combined with **MFA/passkeys, password denylists, non-enumerating responses, monitoring, and session revocation when needed**. Calibrate thresholds on real data while protecting legitimate users from false lockouts.
