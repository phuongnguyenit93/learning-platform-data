# CAPTCHA and Challenges in Login Flow Protection

## 1. The Problem: Strong Password Hashing Alone Does Not Stop API Guessing

An application may store passwords using **Argon2id**, **bcrypt**, **scrypt**, or **PBKDF2** with unique salts and appropriate computational cost, yet attackers can still send huge volumes of **online** login requests. If a user reuses a leaked password, the attacker does not even have to crack the hash—they simply submit that password directly through the API.

**CAPTCHA** and other **challenge** mechanisms add an extra step to distinguish, slow down, or raise the effort required for automated traffic exhibiting signs of abuse. Within the **Rate limiting** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, they belong alongside other control layers: rate limiting, concurrent KDF task caps, risk monitoring, strong authentication, and session protection.

Suppose a bot sends thousands of login attempts across many network addresses. **Rate limiting** caps volume against identifying keys; a **challenge** can require an additional step before executing CPU-intensive or sensitive actions. However, a solved or passed CAPTCHA **does not prove the sender is a legitimate user**, nor does it mean the supplied password is correct.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish CAPTCHA, risk-based challenges, MFA, and rate limiting, stating the exact role of each layer.
2. Model **brute force, password spraying, credential stuffing, account enumeration, and DoS** threats at login.
3. Design policies that **challenge only when warranted**, avoiding unnecessary harm to legitimate users.
4. Verify challenges **server-side**, validating expiration, purpose, origin, and replay resistance within provider capabilities.
5. Integrate the challenge step without letting clients decide outcomes or bypass defense branches.
6. Evaluate accessibility, privacy, false-block rates, operational costs, and provider-dependency failures.
7. Write end-to-end tests and monitor effectiveness with safe metrics and audit events.

> **Core Principle:** CAPTCHA does not replace a **password KDF**, **rate limiting**, **MFA**, load limits, or session protection. It is an **anti-abuse signal/friction step**, not proof of identity.

## 2. Threat Model: What Do CAPTCHAs and Challenges Mitigate?

| Threat | Adversary Behavior | How Challenges Help | What They Cannot Solve Alone |
| --- | --- | --- | --- |
| **Online brute force** | Repeatedly guessing passwords for one account | Increases interaction cost for suspicious flows | Weak passwords, rate limits, and capacity resilience |
| **Password spraying** | Trying a few common passwords across many accounts | Blocks some portion of automated traffic | Distributed IPs/devices and enumeration |
| **Credential stuffing** | Testing leaked user/password pairs | Can slow down automated campaigns | Attackers with valid passwords can still solve/bypass CAPTCHA; requires MFA/passkeys |
| **Account enumeration** | Probing whether identifiers exist | Caps bulk lookup throughput | Differing messages, error codes, and latency can still leak state |
| **KDF DoS** | Flooding requests to exhaust CPU/RAM | Can block suspicious traffic before KDF execution | Needs concurrency limits, queues/backpressure, and rate limiting |
| **Reset/OTP spam** | Requesting many codes/emails to harass a victim | Adds friction to public forms | Does not replace cooldowns, send quotas, and per-target anti-abuse |
| **Automated account creation** | Bulk automated signups | Deters simple automation scripts | Does not verify identity or stop human-created fake accounts |

CAPTCHA mitigates **automation** up to a point; it does not reliably stop sophisticated bots, paid human solvers, driven browsers, or compromised hosts. Never design a policy assuming "once CAPTCHA is passed, the request is fully trustworthy."

**Distinguish two attack environments:**

- **Offline guessing:** The attacker already has password hashes, salts, and costs from a breached DB; they test passwords on private hardware. There are no login requests to challenge. Defense requires an appropriately tuned KDF, unique salts, hard-to-guess passwords, and DB/backup security.
- **Online guessing:** The attacker goes through the application's API; rate limiters, challenges, MFA, and monitoring can intervene. At the same time, the API itself must not become a DoS amplification target.

## 3. How Do CAPTCHA, Challenges, Rate Limiting, and MFA Differ?

| Mechanism | Question It Answers | What State Can Be Concluded | Key Limitation |
| --- | --- | --- | --- |
| **Rate limiting** | "How many requests is this source/subject still allowed to send?" | Allowed, delayed, or denied per quota | IP-only keys fall short under distributed bots or NAT |
| **CAPTCHA** | "Does this request look more like human interaction than a bot?" | Challenge solved or risk signal meets threshold | Does not verify identity or password secrecy |
| **Adaptive challenge** | "Does this flow's risk require an extra step?" | Additional step requested/completed | Rules and risk data can err, causing false positives |
| **MFA / passkey** | "Does this person control a registered authentication factor?" | One or more factors verified | Must implement protocol correctly and resist phishing/replay |
| **Password KDF verify** | "Does the input password match the stored verifier?" | Password matches / does not match | Does not prove request isn't a bot or account isn't compromised |
| **Device attestation** | "Does the client meet expected device/app properties?" | Signal about the client environment | Not always available, can be bypassed, carries privacy implications |

### 3.1. Common Challenge Types

1. **Visual CAPTCHA:** Image recognition, object selection, puzzle sliding, or visual tasks; carries accessibility costs and can be defeated by automated solvers.
2. **Audio/accessible alternatives:** Non-visual completion paths; real-world usability must still be tested.
3. **Background risk challenge:** Provider evaluates browser, network, or behavioral signals, potentially without user interaction. Results are **probabilistic signals**, not final auth decisions.
4. **Proof-of-work / client computation:** Forces client-side computation; slows simple automation yet penalizes low-power devices, battery life, and slow networks.
5. **Step-up authentication:** Requests another enrolled factor or higher-assurance method. This is **stronger authentication**, not merely a CAPTCHA.
6. **Cooldown / interactive retry:** Controlled delay or requiring deliberate user retry. This is throttling, not proof of "humanity."

A product may combine multiple mechanisms while avoiding stacked challenge loops. Pick the **minimum friction commensurate with risk** and provide safe support paths.

## 4. Challenge Based on Risk—Do Not Force Everyone Through Constant Prompts

Putting a CAPTCHA on every login deters basic bots yet frustrates legitimate users—especially people with disabilities, slow connections, privacy-hardened browsers, or older devices. Good policies combine signals to choose between **no challenge / challenge / block or throttle**.

### 4.1. Signals to Consider

| Signal Category | Examples | Careful Interpretation |
| --- | --- | --- |
| Source traffic | Request rate, distinct identifiers tried, error ratio | NAT/VPN/proxies can share a single IP |
| Account history | Failure count, unusual channel/method changes | Never hard-lock solely because outsiders submit wrong guesses |
| Flow / session | Valid flow token, fresh cookie, out-of-order requests | Missing cookies do not prove a user is a bot |
| Submission speed & sequence | Abnormal cadence, repeating steps, multiple form submits | Users employ autofill, assistive tech, or retry on flaky networks |
| Client signals from provider | Risk score or signed verification check | Scores have false positives and vary by region/device |
| Infrastructure state | Deep KDF queue, DoS risk, CPU exhaustion | Protect compute resources before running expensive hashes |

Never treat **geographic IP, browser type, or assistive-technology usage** as proof of malice. Signal collection must respect privacy policies, retention limits, and impact across user groups.

### 4.2. Example Decision Matrix

Thresholds below **only illustrate policy structure**; they are not safe defaults for every service.

| Risk / Condition | Action | Rationale |
| --- | --- | --- |
| Normal traffic, no abuse signals | **Allow password check** within quota | Avoid unnecessary user friction |
| A few failures or moderate anomaly signals | **Require challenge** before further verification | Raises automation cost without locking the account |
| Heavy flood severely exceeding quota | **Throttle / 429 or temporary reject** | Never allow solving CAPTCHA to bypass hard limits |
| User's device cannot solve visual CAPTCHA | **Accessible option or safe alternative step** | Do not exclude legitimate users |
| Password valid, high account-takeover risk | **MFA / passkey step-up** | CAPTCHA does not prove account ownership |
| Challenge provider outage | **Approved degraded / fallback policy** | Never default to "let every request through" |

**Hard load limits must always win.** If CPU/pods are saturated, even a request bearing a "solved" CAPTCHA must obey quotas, queues, and KDF capacity. Otherwise, an attacker solves one challenge and floods verification work.

## 5. Designing a Challenge-Aware Login Flow

```mermaid
flowchart TD
    A["POST /login: identifier + password over HTTPS"] --> B["Validate size/types; resolve flow ID"]
    B --> C["Distributed rate limiter + KDF concurrency cap"]
    C --> D{"Quota remaining?"}
    D -- "No" --> E["Throttle / 429; generic audit"]
    D -- "Yes" --> F["Risk policy decides challenge"]
    F --> G{"Challenge needed?"}
    G -- "No" --> L["Look up account, verify password with KDF"]
    G -- "Yes" --> H["Server requires challenge bound to flow/action"]
    H --> I["Client completes CAPTCHA / accessible alternative"]
    I --> J["Server calls provider verify over secure channel"]
    J --> K{"Token valid, matches action/host/flow, unexpired/unreplayed?"}
    K -- "No" --> M["Reject challenge step, bound retries"]
    K -- "Yes" --> N["Mark token/flow as used"]
    N --> L
    L --> O{"Password and account policy valid?"}
    O -- "No" --> P["Generic error, update attempt limits"]
    O -- "Yes" --> Q["MFA/step-up if policy requires"]
    Q --> R["Create session per policy and audit"]
```

In this flow, the challenge check happens **only after initial quota/resource controls**. Whether an account exists **must not leak through challenge prompts or error text**. Triggering challenges per identifier must avoid creating an **account enumeration** oracle: adversaries may deliberately probe fake identifiers to observe differences.

### 5.1. When to Compute the Password Hash

Perform CPU/RAM-heavy KDF verification only after enforcing rate limits and passing any required challenge. For instance, Argon2id may allocate tens of MiB of RAM per verification; if unblocked automated requests slip past initial filters, concurrent KDFs can exceed capacity.

However, never use a challenge as an excuse to **skip password verification, skip MFA, or weaken cost**. The verifier must load the stored salt/algorithm/cost; upgrade costs via rehashing only after valid verification and under safe transactional conditions.

### 5.2. Account Enumeration and Error Messages

Responses like "This account requires a CAPTCHA due to too many failed attempts" or "This email is not registered, no challenge needed" leak account status. For unauthenticated clients:

- Return **neutral login failure messages** per policy.
- Avoid letting status codes, MFA branches, timing, or challenge presence directly reveal private account state.
- Trigger challenges based on **general flow/risk signals** rather than purely on whether an account record exists.
- Test with both existing and non-existent identifiers; timing gaps can exist beyond response text.

No system can promise **every request takes the exact same millisecond**. The goal is eliminating exploitable differences within your actual threat model.

## 6. Challenge Tokens Are Temporary Credentials, Not "Verified Status"

Most modern CAPTCHAs return an **opaque response token** to the client. That token is submitted **to your application server**, which then calls the **provider's verification endpoint** using a server-side secret/authentication mechanism. Client-side JavaScript results or parameters like `captcha_passed=true` sent by the client are **untrusted**.

### 6.1. Mandatory Verification Checks

1. **Protect the secret:** Keep server-side verify secrets in a secret manager/vault—never in HTML/JS, mobile apps, or logs.
2. **Call only the official verify endpoint:** Outbound HTTPS, TLS validation, allowlisted hostname, bounded timeouts—never use client-supplied URLs.
3. **Check the verification payload:** Do not stop at `HTTP 200`; inspect **success/valid** fields and provider-attested metadata per contract.
4. **Verify origin/hostname/site key:** Prevents tokens minted for another site from being replayed against your service. Field names and semantics vary by provider.
5. **Verify action:** When using action-specific tokens, ensure the server expects `login`; reject tokens minted on other public pages.
6. **Verify flow/context:** Bind challenges to a **server-issued** request/session/action state rather than matching strings self-reported by clients.
7. **Expiration and replay protection:** Enforce provider TTL/single-use rules and add server-side replay checks where needed. Reject expired or already-used tokens.
8. **Score policy:** For score-returning providers, compare against **server-configured** thresholds and handle missing scores/metadata safely.
9. **Before admitting:** Re-confirm the request still satisfies quotas and concurrency limits; solving a challenge never erases prior quota violations.

Provider APIs and metadata differ: never assume every service returns `hostname`, `action`, `score`, `challenge_ts`, or single-use IDs under identical field names. **Read your specific provider's documentation** and test missing-field responses. Code below describes internal application contracts, **not any specific vendor's wire format**.

### 6.2. Valid Verification Still Requires Replay Protection

Example: a challenge is solved when opening a form. If the API accepts that same token across countless login requests, a single challenge becomes a "free pass" to guess thousands of passwords.

Mitigations:

- Enforce short TTLs, **one-time** provider tokens, or contract replay protections properly.
- Bind the challenge to a server-managed **flow ID/action** or risk context so callers cannot swap actions or accounts after obtaining a token.
- If the provider does not enforce single-use within your context, perform an **atomic claim** on a safe token digest in a TTL-backed store to avoid multi-node races.
- After successful verification, quotas remain enforced; never turn `rate_limited` into `unlimited`.
- Never write raw tokens to audit DBs or logs; if storing a replay key, keep only a keyed digest/HMAC inside a tightly restricted TTL store.

### 6.3. Three Critical Verification Outcomes

| Outcome | Meaning | Handling |
| --- | --- | --- |
| **Verified** | Provider confirms token is valid for context and policy | Proceed to KDF if quotas and risk policy still allow |
| **Rejected** | Token missing, invalid, expired, reused, or mismatched | Reject or issue a fresh challenge with bounded retries |
| **Unavailable** | Timeout, network error, provider outage, untrusted response | Apply **approved fallback policy**; never treat as Verified |

Never conflate `unavailable` with `rejected` in operational metrics, and **never silently bypass challenges when the provider fails**. For real users, provider outages need clear retry guidance or protected alternatives rather than trapping them in broken CAPTCHA loops.

## 7. Designing UX: Secure Without Excluding Users

### 7.1. CAPTCHAs Must Be Accessible

Image selection or distorted-text CAPTCHAs create major barriers for people who are blind, deaf, or have motor, cognitive, or assistive-technology needs. Relying solely on visual puzzles can **lock out legitimate users**, undermining service goals.

Preparations to include:

- Evaluate against **WCAG** and applicable accessibility requirements; offer equivalent options not tied to a single sensory modality.
- Support keyboard navigation, screen readers, accessible error announcements, and generous timeouts.
- If offering audio challenges, verify real usability—simply having an "audio button" does not guarantee accessibility.
- Provide a safe fallback when a user cannot complete a challenge, such as registered step-up auth, verified support, or another approved anti-bot control.
- Test slow connections, script/third-party-cookie-blocking browsers, mobile apps, and high-latency networks.
- Do not force endless new challenges whenever a user mistypes a single character or refreshes the page.

### 7.2. Privacy and Third Parties

A CAPTCHA provider may process IPs, device traits, browser signals, cookies, interaction telemetry, or other behavioral data for bot detection. Integrating one is a **data-processing decision**, not merely adding a UI widget.

Before integration, evaluate:

1. Exactly what data is transmitted, where it is processed/stored, retention periods, and provider terms.
2. Legal/contractual obligations and cookie/consent policies where applicable.
3. How users who reject tracking can still complete legitimate logins.
4. Operation in restricted networks or regions where the provider is blocked/unreachable.
5. Retention and access controls on challenge logs—avoid over-collecting tokens or device fingerprints.

Never display "Verify you are human" as if it established user identity. At best, a CAPTCHA output is a **signal about automation likelihood**.

### 7.3. Sample UX Copy When a Challenge Is Needed

```text
We need to run one extra verification step to help protect
your sign-in.

Complete the check below or choose an available
accessibility option.

If this check does not load, please try again shortly
or contact official support.
```

Never say "You are suspected of being a bot," and never expose detailed risk scores or account-lock reasons. When challenges fail due to server/provider issues, never blame the user or permanently block login over an infrastructure error.

## 8. Python Code: Decoupling Challenge Decisions from Password Verification

This first example is a **pure policy engine** operating on synthetic server-derived signals. It **does not implement a distributed rate limiter** and reads no trust indicators from the client. Thresholds are **illustrative assumptions for learning logic**, not production settings.

```python
from dataclasses import dataclass
from enum import Enum


class GateAction(str, Enum):
    ALLOW = "allow"
    CHALLENGE = "challenge"
    THROTTLE = "throttle"


@dataclass(frozen=True)
class AbuseSignals:
    # Metrics collected/verified by the system, never self-reported by clients.
    hard_quota_exceeded: bool
    recent_failures: int
    many_identifiers_from_source: bool
    provider_risk_high: bool
    kdf_pool_saturated: bool


def choose_gate(signals: AbuseSignals) -> GateAction:
    # Throttle is a hard limit. Challenges must never override it.
    if signals.hard_quota_exceeded or signals.kdf_pool_saturated:
        return GateAction.THROTTLE

    if (
        signals.recent_failures >= 4
        or signals.many_identifiers_from_source
        or signals.provider_risk_high
    ):
        return GateAction.CHALLENGE

    return GateAction.ALLOW


# Usage example:
normal = AbuseSignals(False, 0, False, False, False)
suspicious = AbuseSignals(False, 5, False, False, False)
overloaded = AbuseSignals(True, 5, True, True, True)

assert choose_gate(normal) == GateAction.ALLOW
assert choose_gate(suspicious) == GateAction.CHALLENGE
assert choose_gate(overloaded) == GateAction.THROTTLE
```

**Requirements when moving from example to production:**

- Counters must use **shared state** across nodes or consistent enforcement. Per-pod in-memory counters can be bypassed under distributed traffic.
- **Never lock an account solely because someone else submitted failures.** Guard against victim lockout DoS; weigh broader risk signals instead of one rigid per-account threshold.
- `recent_failures >= 4` merely illustrates the branch; calibrate with operational data, threat modeling, false positives, and availability targets.
- Check `kdf_pool_saturated` **before** KDF work using a real semaphore/queue, not stale metric flags.
- Returning `ALLOW` **does not mean login succeeded**; it only permits advancing to password verification within quota.

## 9. Pseudocode for Server-Side Challenge Verification Integration

The example below shows the **contract between the application, provider verifier, and replay store**. It is *Python-like pseudocode*: `rate_limiter`, `challenge_provider`, `replay_store`, `flow_store`, and `password_verifier` are adapters to implement for your framework/provider—**not ready-to-run production code**.

```python
def post_login(req, services):
    flow = services.flow_store.load_verified_flow(req.flow_id)
    if flow is None or flow.is_expired():
        return deny_generic()  # Do not reveal account existence.

    if not valid_identifier_and_password_size(req):
        return deny_generic()

    quota = services.rate_limiter.check_and_charge(
        source=services.trusted_source(req),
        subject_key=services.subject_pseudonym(req.identifier),
        action="login",
    )
    if not quota.allowed or services.kdf_pool.at_capacity():
        services.audit.emit("auth.login.throttled", flow.id)
        return throttled_response()

    gate = services.risk_policy.choose(flow, quota, req)
    if gate == "challenge":
        token = req.challenge_response_token
        if not token:
            return challenge_required(flow.public_ref)

        # secret, endpoint, timeout, and TLS are server-configured.
        result = services.challenge_provider.verify(
            response_token=token,
            expected_hostname=services.config.login_hostname,
            expected_action="login",
            expected_site_key=services.config.login_site_key,
        )

        if result.state == "unavailable":
            return services.challenge_outage_policy.respond_safely(flow)
        if result.state != "verified":
            services.audit.emit("auth.challenge.rejected", flow.id)
            return challenge_required(flow.public_ref)

        # Verify server-issued context; never trust client-asserted
        # flow_id/action/hostname as proof.
        if not services.flow_store.matches_verified_result(flow, result):
            return challenge_required(flow.public_ref)

        # claim_once must be atomic across nodes with a TTL.
        # Use only a safe token fingerprint; never log raw tokens.
        if not services.replay_store.claim_once(
            token_fingerprint=services.token_hmac(token),
            flow_id=flow.id,
            ttl_seconds=services.config.challenge_replay_ttl,
        ):
            return challenge_required(flow.public_ref)

    # Even after a challenge, quotas, KDF concurrency, and anti-abuse still apply.
    with services.kdf_pool.acquire_or_reject():
        user = services.accounts.find_for_login(req.identifier)
        stored = user.password_hash if user else services.dummy_verifier
        password_ok = services.password_verifier.verify(
            stored, req.password
        )

    if not user or not password_ok or not services.policy.account_allowed(user):
        services.audit.emit("auth.login.failed", flow.id)
        return deny_generic()

    # MFA / step-up must still complete before issuing a session.
    return services.auth_flow.continue_after_password(user, flow)
```

### 9.1. Security Invariants in the Pseudocode

1. **A client challenge response is not self-proving**; the server must call the trusted provider or verifier itself.
2. Never accept client-supplied `captcha_passed`, `risk_score`, `hostname`, or `action` as verified facts.
3. **Network source** must come from trusted reverse proxies/chains; client `X-Forwarded-For` headers can be spoofed.
4. **Token fingerprints** belong only in a tightly restricted TTL replay store; never log tokens or HMAC keys in audits.
5. `claim_once` must use **atomic compare-and-set**, not separate `GET` and `SET` calls prone to multi-node races.
6. When the provider fails to return a definitive verification, the state is `unavailable`, **not** `verified`; apply an explicit response policy.
7. If the flow or token expires, the client must **solve a fresh challenge**, never reuse old tokens indefinitely.
8. The password KDF uses the **stored** salt/algorithm/cost. Never hash with a new salt and compare strings; never use raw SHA-256 for passwords.
9. Failure history, rate limits, and KDF caps **do not reset** merely because a challenge succeeded.
10. Login succeeds only after MFA/policies and session issuance **actually complete**, never upon passing CAPTCHA alone.

### 9.2. Example Atomic Replay-Claim Pattern

On stores supporting conditional TTL writes, the pattern is:

```text
key = "challenge-used:" + HMAC(server_key, opaque_response_token)
created = atomic_SET_if_absent(key, flow_id, TTL)

if created:
    # Proceed after provider confirms token validity.
else:
    # Token already consumed for a flow; reject reuse.
```

Never reuse the **password pepper** or session-signing key for audit/replay keys; separate key domains and lifecycles. A challenge token fingerprint is still sensitive metadata if linkable to users; retain it in the replay store only as long as necessary. Match the TTL to the provider's token lifetime and flow deadline, and **never extend token validity**.

## 10. Provider Outages, Fail-Open/Fail-Closed, and Availability

A CAPTCHA provider can become slow, get blocked on certain networks/regions, exhaust quotas, or suffer DNS/TLS failures. If an app **blocks all logins whenever the provider fails**, availability suffers. Conversely, if it **automatically skips challenges on failure**, adversaries can exploit outages to ramp up guessing.

### 10.1. Three Policies to Distinguish

| Policy | Benefit | Risks / Conditions |
| --- | --- | --- |
| **Fail closed** on high-risk flows | Preserves mandatory security control | Legitimate users cannot log in during provider outages |
| **Fallback to another approved challenge** | Preserves login availability during single-provider outages | Fallback must remain trustworthy rather than becoming a weak link |
| **Conditional continuation** under low risk | Keeps low-risk traffic flowing | Must keep quotas, MFA, KDF caps, and log the degraded decision |

**No single rule fits every system.** Your threat model, user base, compliance obligations, and account sensitivity determine the choice. Every fallback must enforce server-side conditions, time bounds, monitoring, and recovery paths—never a client flag like `skip_captcha=1`.

### 10.2. Avoid Turning Provider Verification into a DoS Vector

- Bound token/response length before calling the verify endpoint.
- Set timeouts and concurrency caps on outbound calls; fail fast without infinite retries inside login requests.
- Use circuit breakers, backoff, and metrics to detect outages.
- Isolate challenge API worker pools/circuit breakers from the KDF pool if needed.
- Never send passwords or password hashes to the challenge provider.
- Never allow clients to specify the verify URL or site secret.
- Monitor **p95/p99** of both challenge verification and password KDF execution, not just client-side solve times.

If blocked traffic never reaches the KDF yet floods outbound provider verification unthrottled, you have merely **shifted the bottleneck to another dependency** rather than solving capacity protection.

## 11. Privacy and Auditing Challenge Events

Systems need visibility into *why challenges triggered, whether they worked, and how they impacted users*—without logging every device fingerprint or token.

### 11.1. Suggested Event Taxonomy

| Event | Meaning | Suggested Fields |
| --- | --- | --- |
| `auth.challenge.required` | Policy demanded a challenge | `flow_id`, challenge type, policy version, risk bucket |
| `auth.challenge.verified` | Provider verified token for action/host | `flow_id`, verifier category, latency bucket |
| `auth.challenge.rejected` | Invalid, expired, wrong-action, or replayed token | Reason enum, `flow_id`, no raw token |
| `auth.challenge.unavailable` | Provider timeout or invalid response | Error category, provider ID, circuit state |
| `auth.challenge.accessibility_fallback` | User selected accessible alternative | Chosen option; never store health/disability status |
| `auth.login.throttled` | Hard limit triggered | Rule ID, risk bucket, minimized source info |
| `auth.login.failed` | Passed gates but credential/policy failed | Generic outcome; never reveal user existence |

**Never log:** entered passwords, password hashes, salts/peppers, CAPTCHA response tokens, API secrets, cookies, access/refresh tokens, full raw provider payloads, excessive device fingerprints, or user medical/accessibility details.

For IPs, device signals, and browsing telemetry, enforce **purpose limitation, privacy rules, retention caps, and access controls**. If pseudonymizing identifiers for aggregate analytics, use a keyed HMAC with managed keys; plain SHA-256 of emails **does not guarantee anonymity**.

### 11.2. Metrics to Judge Challenge Effectiveness

Monitor together:

- Fraction of total login attempts requiring a challenge, segmented by **risk bucket**.
- Rates of challenges completed, rejected, expired, replayed, and provider-unavailable.
- **Challenge completion time** (p50/p95/p99) and user abandonment rate.
- Logins passing the challenge that still fail password check, plus hard-throttle counts.
- Valid login completion rate before/after enabling challenges; false positives verified on labeled samples.
- KDF CPU/RAM, KDF calls blocked pre-execution, queue depth, and DoS indicators.
- Breakdowns across browsers, devices, network regions, and **accessibility paths**, using minimized data without inferring sensitive traits.
- Provider latency, TLS errors, provider rate/quota limits, and operational cost.

**A high CAPTCHA completion rate does not automatically mean security.** It may show real users solve it easily, or that bots are defeating it; correlate with post-authentication and anti-abuse signals.

## 12. Common Design Mistakes

| Mistake | Correct Approach |
| --- | --- |
| "Once we have CAPTCHA, we don't need rate limiting." | Keep quotas and KDF concurrency caps **before and after** challenges. |
| "Trust `captcha_passed=true` from the client." | Server must verify directly with the trusted provider/primitive. |
| "Provider HTTP 200 means valid." | Inspect **success/valid**, hostname, action, TTL, policy, and error fields per contract. |
| "A solved token can be reused indefinitely." | Enforce single-use/replay protection, flow/action binding, and TTL. |
| "Skip MFA when CAPTCHA passes." | CAPTCHA does not authenticate account ownership. |
| "Allow unlimited password tries after CAPTCHA." | Challenges never reset hard quotas or remove resource caps. |
| "Skip CAPTCHA for non-existent accounts." | Differing branches leak **account enumeration**. |
| "Hard-lock the account after 5 failed attempts." | Easily abused to lock victims out; use risk policies and reasonable limits. |
| "Trust any client IP from `X-Forwarded-For`." | Trust only configured proxy/ingress chains. |
| "Image puzzles alone satisfy accessibility." | Provide equivalent accessible alternatives and test with assistive tools. |
| "Provider score proves a real user." | Scores are **probabilistic signals** with false positives and negatives. |
| "Skip CAPTCHA automatically whenever the provider errors." | Apply an **approved** fallback / fail-open / fail-closed policy. |
| "Dump raw CAPTCHA tokens into SIEM for debugging." | Tokens can be abused; log only safe events/results. |
| "Solved CAPTCHA means the account won't be compromised." | Credential stuffing still succeeds with reused valid passwords; require MFA/passkeys. |
| "CAPTCHA lets us run a faster password KDF." | Offline defense relies on KDF cost, salts, and DB protection independently. |
| "Measuring completion rate once is enough." | Continuously monitor UX, false positives, abuse, provider outages, and drift. |

## 13. Case Study Exercises with Solutions

### Exercise 1 — CAPTCHA Instead of Rate Limiting?

**Prompt:** A team removes all login request limits after enabling CAPTCHA in the UI. What can go wrong?

**Solution:** Bots can bypass or pay to solve CAPTCHAs, or hit the API directly bypassing the UI; without quotas, brute force, credential stuffing, and KDF CPU/RAM exhaustion remain serious risks. Keep server-side rate limiting, KDF concurrency caps, risk-based challenges, and MFA.

### Exercise 2 — Trusting Client Results

**Prompt:** The frontend sends `{"captcha_ok": true}` and the backend reads that flag to skip verification. Why is this insecure?

**Solution:** The client runs in an adversary-controlled environment; attackers can send that flag themselves. The backend must receive an opaque token and **verify it with the provider**, checking outcome, action/hostname, TTL, and replay per contract.

### Exercise 3 — Provider Returns HTTP 200

**Prompt:** The provider's verify endpoint returns HTTP 200 with JSON `success=false`, yet the app allows login to proceed. What is wrong?

**Solution:** HTTP 200 only means the HTTP request was processed—**not that the CAPTCHA passed**. Inspect verification status, metadata, errors, and internal policy before advancing to the password KDF.

### Exercise 4 — One Token Used for Many Password Attempts

**Prompt:** One CAPTCHA is solved initially, and the API then accepts that same token for 100 different password guesses. What needs fixing?

**Solution:** Enforce token **TTL/single-use**, bind to flow/action, use atomic replay claims if needed, limit attempt counts independently of challenges, and never let tokens bypass quotas.

### Exercise 5 — Distinguishing Accounts via CAPTCHA

**Prompt:** The login page shows a CAPTCHA after three wrong tries only if the email exists, and never shows one if it does not. What risk arises?

**Solution:** Adversaries can use **CAPTCHA presence** to enumerate accounts. Apply uniform risk signals and messages across unauthenticated identifiers, audit timing/status, and limit lookup rates.

### Exercise 6 — Users Unable to Solve Visual Puzzles

**Prompt:** A screen-reader user cannot complete an image-selection CAPTCHA. Someone suggests "just ask someone else to solve it for you." Critique this.

**Solution:** This is an accessibility failure and encourages unsafe credential/session sharing. Provide accessible equivalents per accessibility standards, test with assistive tech, and offer safe support/step-up paths without forcing users to share passwords.

### Exercise 7 — Provider Outage

**Prompt:** The CAPTCHA provider times out for 15 minutes; the app proposes setting `skip_challenge` globally. How should you decide?

**Solution:** Do not blindly bypass every flow. Apply an **approved degraded policy**: hard limits and KDF protections stay active, optionally fall back to another challenge, and fail closed or ask high-risk flows to retry. Emit outage events and alerts.

### Exercise 8 — KDF DoS After Challenge Success

**Prompt:** A system caps Argon2id at 10 workers yet lets 300 CAPTCHA-solved requests enter the verifier at once. Why is this still risky?

**Solution:** CAPTCHA does not cap compute resources. Allowing 300 concurrent KDFs can exhaust RAM/CPU; enforce a **semaphore/queue with backpressure**, hard quotas, and over-capacity rejection before verifying.

### Exercise 9 — Bot Uses a Leaked Password

**Prompt:** A bot bypasses CAPTCHA and submits a user's exact password reused from a breach. How did CAPTCHA "fail"?

**Solution:** CAPTCHA only curbs automation—**it does not verify password ownership or additional factors**. Pair with MFA/passkeys, credential-stuffing detection, breached-password checks on set/change, session protection, and risk-based step-up.

### Exercise 10 — Evaluating Rollout Effectiveness

**Prompt:** After enabling CAPTCHA, challenge completion hits 98%. Is that enough to conclude bots are stopped with zero user harm?

**Solution:** Not enough. Measure false positives/abandonment, latency, assistive-tech impact, post-challenge failures, hard throttles, KDF load, provider outages, and legitimate login completion—never look at completion rate alone.

## 14. Practical Implementation Checklist

- [ ] Documented threat model: brute force, password spraying, credential stuffing, enumeration, and DoS.
- [ ] Distributed **server-side rate limiter** and KDF concurrency cap enforced; CAPTCHA never overrides hard limits.
- [ ] Challenges triggered by policy/risk without forcing everyone through constant prompts or creating abusable lockouts.
- [ ] **Accessibility** alternatives and handling for blocked scripts / unavailable providers in place.
- [ ] Backend **verifies tokens with the provider**, never trusting client flags like `captcha_ok`.
- [ ] Validates success, action, hostname/origin/site key, expiration, and score per **provider contract**.
- [ ] **Replay protection** and flow/action binding enforced, using atomic claims/TTL where required.
- [ ] Verify secret stored on server / in secret manager, never embedded in JS, mobile apps, or logs.
- [ ] Provider calls use verified HTTPS/TLS, allowlisted URLs, bounded timeouts, and concurrency caps.
- [ ] Challenge tokens, passwords, password hashes, OTPs, cookies, API secrets, and raw provider payloads excluded from audits/traces.
- [ ] Account existence not leaked via challenge presence, error messages, or obvious timing gaps.
- [ ] Post-challenge password verification still uses **KDF with stored salt/cost**, enforcing MFA and session policy.
- [ ] Approved fallback / fail-open / fail-closed policy defined for provider outages, audited, and measured.
- [ ] Monitor p95/p99 challenge latency, completion/rejection rates, false positives, and UX impact.
- [ ] Test multi-node concurrency, token reuse, expired tokens, mismatched actions, provider errors, exhausted quotas, and KDF overload.
- [ ] Review privacy, third-party data-processing terms, and user accessibility.

**Completion Criteria:** You can design a **risk-based CAPTCHA/challenge** flow that curbs unwanted automation **without dropping rate limiting**, verifies tokens server-side, prevents replay and account enumeration, handles provider outages, supports accessibility, and bounds password KDF resources—while recognizing CAPTCHA **does not prove identity, replace MFA, or stop offline hash guessing**.

### References

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login protection, guessing defense, account controls, and multi-factor authentication.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): credential stuffing defenses and CAPTCHA/challenge trade-offs.
- [OWASP Automated Threats to Web Applications](https://owasp.org/www-project-automated-threats-to-web-applications/): threat modeling for automated abuse.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): KDFs, salts, costs, and defenses against leaked password hashes.
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility principles for login mechanisms and interactive challenges.
- [Cloudflare Turnstile — server-side validation](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/): example provider documentation on server-side token validation, TTLs, and single-use behavior; exact fields depend on provider.
- [Google reCAPTCHA — Verify the user's response](https://developers.google.com/recaptcha/docs/verify): illustrates server-side response token verification and why client results cannot be trusted.
