# Anomaly Detection in the Login Flow

## 1. Why isn't a strong password hash enough?

A service using Argon2id with random salts and appropriate CPU/RAM costs significantly raises the price of each **offline** password guess if the database is exposed. Yet attackers may not need the database at all: they can test credentials through the API, use passwords leaked from other breaches, or abuse stolen login sessions.

For example, within a few minutes, a system sees 200 distinct accounts fail login from the same network cluster, each probed only a couple of times. Counting failures **solely per account** misses this campaign. Conversely, a legitimate user traveling on business, switching mobile carriers, and logging in from a new device may look unusual without being an attacker.

**Anomaly detection** is the process of collecting signals from login attempts, spotting suspicious patterns against typical policies/context, and applying proportionate responses: monitoring, throttling, step-up authentication, session protection, or investigation. It is an **additional defensive layer**, not a substitute for password hashing or MFA.

This lesson belongs to the **Login** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. After this lesson, you will know how to:

1. Distinguish brute force, password spraying, credential stuffing, and post-authentication anomalies.
2. Select useful signals while understanding the limits of IPs, devices, geography, and access times.
3. Combine **rate limits, risk scoring, MFA, and session protection** without leaking account existence or causing DoS.
4. Log and measure responsibly; build detection rules, test them, and handle false positives.
5. Integrate with **Argon2id, bcrypt, scrypt, PBKDF2**, salts, work factors, and hash upgrade paths.

**Core principle:** a single unusual signal does not prove fraud. Base decisions on **multiple independent signals, confidence levels, action impact**, and recovery options for real users.

## 2. Threat model: behaviors to detect

Hostile login campaigns look very different from one another:

| Behavior | Common signature | Why a single counter misses it |
| --- | --- | --- |
| **Single-account brute force** | Many passwords tested on one account within a short span | Visible per account, yet can rotate IPs or spread out slowly |
| **Password spraying** | A few common passwords tested across **many accounts** | Each account sees only 1–2 failures, staying below lockout thresholds |
| **Credential stuffing** | Automated testing of username/password pairs from external breaches | Some attempts succeed immediately; hit/miss ratio varies with list quality |
| **Low-and-slow distributed attack** | Slow probing across many addresses, devices, or networks | Five-minute per-IP or per-account windows miss it |
| **Takeover with valid password** | Valid login from unfamiliar environment, followed by email/MFA changes | Checking password match alone misses unauthorized use |
| **API abuse / DoS** | Massive volume of password verifications saturating CPU/RAM | Strong password KDFs force the server to spend resources per request |
| **Stolen session reuse** | Token/session active from unexplained context with no password step | Login events alone cannot see every post-login hijack |

Never equate "multiple failed logins" with "compromised," or "right password" with "legitimate user." Evaluate both **login events** and **sensitive actions after session issuance**.

### Online guessing vs. offline cracking

```text
ONLINE:
  Attacker -> POST /login -> app verifies -> response
  Defenses: rate limits, anomaly detection, MFA, session protection.

OFFLINE:
  Attacker holds salt/hash copy -> tests candidates on own machine
  Defenses: unpredictable passwords + unique salts + strong work-factor KDFs.
```

Argon2id/scrypt consume configurable memory and CPU; bcrypt/PBKDF2 primarily increase compute cost. These algorithms raise offline guessing costs, yet **do not automatically detect bots sending online login requests**. Likewise, API anomaly detectors **do not constrain** programs cracking hashes on an exposed dump.

## 3. Useful signals and their limitations

An effective detection system combines **per-request signals**, **sliding-window history**, and **post-authentication context**.

| Signal group | Examples collected | Value and limitations |
| --- | --- | --- |
| **Per-account** | Failures in 5/15/60 min; last successful login; abnormal session count | Catches brute force and behavioral shifts, but attackers can intentionally trigger lockouts |
| **Network origin** | IP or prefix, ASN, distinct accounts probed, errors/sec | Catches concentrated campaigns; NATs, VPNs, corporate and mobile networks share IPs |
| **Account cohort** | One origin probing many identifiers, failure density per domain/org | Spots password spraying; minimize data to avoid storing excessive identifiers |
| **Device/session** | Trusted vs. new device, passkey/MFA keys, session context shifts | New devices are often legitimate; fingerprints can misfire, be spoofed, and raise privacy issues |
| **Geography / network path** | Estimated country/region, ASN shifts, time delta between logins | GeoIP has errors, VPNs/proxies trigger false alerts; "impossible travel" is not conclusive proof |
| **Temporal** | Traffic spikes, periodic bursts, off-hours logins | Time zones, shift work, holidays, and seasonality drive valid fluctuations |
| **Post-login** | MFA changes, recovery email edits, password changes, new tokens, sensitive exports | Detects takeovers even when password matched; protect sensitive actions and sessions directly |
| **Threat intelligence** | Known abusive networks, corroborated bot signatures | Lists go stale or misclassify; never use as sole reason for permanent lockouts |

### 3.1. Identifying users responsibly

Avoid using **plaintext emails** as keys across every counter when unnecessary. Use internal account IDs when accounts exist; for non-existent identifiers, consider keying derived values from normalized identifiers via **HMAC with a dedicated system secret** to correlate attempts without storing raw names/emails in analytics pipelines.

This **does not automatically fully anonymize data**: IPs, timestamps, and keyed identifiers can still relate back to individuals. Enforce access control, purpose limits, retention bounds, and proper HMAC key management. Never reuse password hash salts or peppers as behavioral analytics keys.

### 3.2. Avoid treating IP, location, and fingerprints as absolute truth

- One IP can represent thousands behind **CGNAT** or corporate gateways; blocking the whole IP disrupts real users.
- IP geolocation is an **estimate**, not verified physical location. VPNs, proxies, mobile networks, and routing alter apparent locations.
- Two close logins from different countries may come from different VPN exits or GeoIP errors. Treat *impossible travel* seriously only when **data quality is high** and corroborating signals exist.
- Device fingerprints change after browser updates, cookie blocks, device replacements, or private browsing. Never treat fingerprints alone as identity proof; avoid intrusive tracking.

## 4. Designing login events and telemetry collection

Reasoned detection starts with knowing which stage a **login event** represents. "Right password" does not equal "authentication complete" when MFA remains.

### 4.1. Events to distinguish

```text
login_attempt_received    -> request received and input checks passed
password_verify_failed    -> password step failed (generic external response)
password_verify_succeeded -> password step passed, MFA not yet guaranteed
login_challenge_required  -> MFA/step-up needed before session issuance
login_completed           -> auth finished, session issued per policy
login_rejected            -> denied by policy/rate limit
session_risk_detected     -> post-session anomaly detected
```

An event may carry these fields **when genuinely needed** for security:

| Field | Role | Safeguards |
| --- | --- | --- |
| `event_id`, `timestamp_utc` | Prevent double-counting, order events | Time sync, unique IDs |
| `stage` and `outcome` | Separate bad passwords, MFA steps, completed logins | Restrict detailed logs; external responses never leak states |
| `account_key` | Link events by identifier | Internal ID/HMAC; no plaintext email needed in pipeline |
| `network_key`, ASN, approx. region | Group traffic from shared origins | Limit granularity and PII retention |
| `device_context` | Check familiar vs. new session context | Avoid invasive fingerprinting without justification |
| `rule_ids`, `risk_score`, `action` | Explain why the system reacted | Internal only; never return to callers |
| `trace_id` | Link to operational telemetry | Never include passwords, tokens, or raw cookies |

**Strictly never record** entered passwords, normalized passwords, intermediate hashes, peppers, KMS secrets, OTP codes, recovery codes, reset tokens, or session cookies in security logs.

### 4.2. Illustrative architecture

```mermaid
flowchart TD
    A["POST /login over TLS"] --> B["Validate input and resource caps"]
    B --> C["Lookup recent risk state/counters"]
    C --> D{"Admitted to verify?"}
    D -->|No| E["Throttle/deny with generic response"]
    D -->|Yes| F["Verify password hash with stored algo/salt/cost"]
    F --> G["Emit controlled event and update counters"]
    G --> H["Evaluate risk signals"]
    H --> I{"Password valid and real account?"}
    I -->|No| J["Generic error, no session"]
    I -->|Yes| K{"Step-up needed?"}
    K -->|Yes| L["Require MFA/challenge per policy"]
    K -->|No| M["Complete auth policies"]
    L --> M
    M --> N["Issue session and monitor post-login risk"]
    E --> O["Data-minimized metrics and monitoring"]
    J --> O
    N --> O
```

The diagram depicts **conceptual architecture**, not a rigid order for every product. For instance, `password_verify_succeeded` is logged after verification yet before MFA; `login_completed` fires only after mandatory factors pass. Distributed pipelines may process analytics asynchronously, while **safety limits** on requests must decide early enough to prevent overload.

## 5. Multi-dimensional detection over time windows

The simplest pattern counts events over **sliding windows**: 5 minutes, 15 minutes, or 1 hour. Counting `failed_attempts(account)` alone is insufficient.

### 5.1. Counter groups

| Aggregation key | Metric | Indicative attack pattern |
| --- | --- | --- |
| `account_key` | Failed verifications in 15 min | Single-account targeting |
| `network_key` | Failures and distinct identifiers in 15 min | Concentrated password spraying or credential stuffing |
| `device_key` (if applicable) | Accounts probed and failure rate | One device/bot probing many accounts |
| `account_key + network_key` | Failures per pair | Repeated hits on one target from one origin |
| `organization/tenant` | Traffic spikes vs. baseline | Campaign targeting an organization |
| `global` / per-instance | Active password KDFs, latency | DoS or auth overload |

To spot a network probing many accounts, **count distinct identifiers**, not just raw request counts. Counting must tolerate duplicate events, delayed deliveries, clock skew, and multi-instance traffic; use a shared store with atomic/TTL primitives rather than local dictionaries in one web worker.

### 5.2. Illustrative rule examples, not standard thresholds

- **Brute force:** one account sees 8+ failed verifications in 15 minutes.
- **Password spraying:** one network origin probes 12+ distinct identifiers with 25+ failures in 15 minutes.
- **Suspected credential stuffing:** an origin sends many identifier/password pairs with high failure rates and automation markers; **does not require 100% failure**.
- **Post-login risk:** unseen device combined with immediate recovery-info changes right after login completes.

These numbers only clarify how rules are expressed. **Never copy these thresholds straight into production**: calibrate against your app's baseline, user scale, legitimate habits, login frequency, and risk tolerance.

### 5.3. Why combine multiple windows?

A 15-minute threshold catches fast bots, yet misses distributed campaigns spanning hours or days. Conversely, an uncommon event within 24 hours can reflect normal user travel. Pair **short windows for immediate resource protection** with **longer windows for low-and-slow patterns**, tuning periodically against real data.

## 6. Risk scoring: combining signals without faking "exact accuracy"

A system can assign risk points per signal and map total scores to responses. Scores are **prioritization tools**, not calibrated probabilities of account takeover unless statistically validated.

Example:

| Signal | Illustrative points | Notes |
| --- | ---: | --- |
| Multiple recent failures on one account | +25 | Could be forgotten password; never lock permanently |
| Network origin probing many identifiers with high errors | +40 | Could be NAT; corroborate with other markers |
| New device when password just matched | +15 | New devices happen normally |
| Highly unusual geo jump with reliable data | +20 | VPNs/GeoIP produce false signals |
| High-confidence threat intel bot flag | +20 | Feeds age quickly and need validation |
| Changing recovery email/MFA right after risky session | +30 | Enforce dedicated reauthentication/step-up |

An experimental mapping:

| Illustrative risk score | Actions to consider |
| --- | --- |
| `0–24` | Proceed normally while logging telemetry |
| `25–49` | Heightened monitoring; on valid password, optionally trigger MFA/step-up |
| `50–79` | Throttle or extra challenge, preferring reversible actions |
| `80–100` | Reject/pause high-risk attempt; require safe recovery channel if needed |

This is **not** a universal safety table. Strong indicators of session theft warrant immediate action even at low aggregate scores, while shared IP blocks can inflate scores falsely. Rules require **blast-radius caps**, explainability, testing, and remediation paths when users are blocked erroneously.

### 6.1. Python example: scoring pre-aggregated signals

This code **does not perform login** or touch passwords. It only illustrates scoring an event summary computed by trusted backend systems. All thresholds are purely educational.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class LoginSignals:
    account_failures_15m: int
    origin_failures_15m: int
    origin_distinct_accounts_15m: int
    unfamiliar_device: bool
    reliable_travel_anomaly: bool
    high_confidence_bot_source: bool


def evaluate_risk(signals: LoginSignals) -> tuple[int, list[str]]:
    # Counters must come from validated internal systems,
    # never directly from request bodies.
    if min(
        signals.account_failures_15m,
        signals.origin_failures_15m,
        signals.origin_distinct_accounts_15m,
    ) < 0:
        raise ValueError("Counters must be nonnegative")

    score = 0
    reasons: list[str] = []

    if signals.account_failures_15m >= 8:
        score += 25
        reasons.append("repeated_account_failures")

    if (signals.origin_failures_15m >= 25
            and signals.origin_distinct_accounts_15m >= 12):
        score += 40
        reasons.append("multi_account_failures")

    if signals.unfamiliar_device:
        score += 15
        reasons.append("new_device")

    if signals.reliable_travel_anomaly:
        score += 20
        reasons.append("travel_anomaly")

    if signals.high_confidence_bot_source:
        score += 20
        reasons.append("bot_source")

    return min(score, 100), reasons


def suggested_response(score: int) -> str:
    # Output guides policy evaluation; NEVER issues sessions itself.
    if score >= 80:
        return "temporary_restriction_and_review"
    if score >= 50:
        return "throttle_or_step_up"
    if score >= 25:
        return "enhanced_monitoring_or_step_up"
    return "normal_flow"
```

Several test cases:

```python
ordinary = LoginSignals(0, 1, 1, False, False, False)
spraying = LoginSignals(2, 40, 20, False, False, True)
new_device = LoginSignals(0, 0, 0, True, False, False)

assert evaluate_risk(ordinary)[0] == 0
assert evaluate_risk(spraying)[0] == 60
assert suggested_response(evaluate_risk(spraying)[0]) == "throttle_or_step_up"
assert suggested_response(evaluate_risk(new_device)[0]) == "normal_flow"
```

**Reading the example accurately:** a score of `15` for a new device **does not** deny login. An origin failing across many accounts is flagged for throttling/step-up rather than blindly blocking everyone sharing that network. Whether evaluation runs **before or after password match**, how counters persist, and action permissions belong in production policy design.

## 7. Risk-proportionate responses: from throttling to MFA and session defense

The goal is not blocking as much as possible, but **reducing takeover probability while minimizing disruption to legitimate users**.

### 7.1. Practical response ladder

1. **Observe:** record events and heighten monitoring on weak signals; do not force challenges merely for switching devices.
2. **Throttle:** bound attempts by account, network origin, tenant, and global capacity using expiring mechanisms.
3. **Step-up authentication:** when a password matches under risky context, demand stronger verification (e.g., passkeys or appropriate MFA).
4. **Guard sensitive operations:** require reauthentication before changing recovery emails, enrolling new MFA, disabling MFA, changing passwords, or exporting sensitive data.
5. **Temporary session limits:** tighten scopes or session lifetimes given strong evidence; ensure safe recovery paths.
6. **Incident response:** investigate and act in bulk when clear campaigns, compromised sessions, or breached accounts emerge.

**Never apply permanent account lockouts solely because of repeated failed logins.** Adversaries can deliberately target victims to cause denial of service. Prefer time-bounded limits, multi-dimensional bot defenses, and sound recovery channels.

### 7.2. Not all MFA challenges offer equal strength

Where systems support **passkeys/FIDO2 or phishing-resistant MFA**, these generally beat OTPs sent over interceptable channels. Still, step-up requirements must weigh user devices, accessibility, and recovery flows; avoid downgrading suspicious users onto weaker channels.

**Credential stuffing** risk stays high even when passwords match, since credentials may have leaked elsewhere. Passing password verification alone does not zero out risk.

### 7.3. Safe security notifications

Applications can notify users upon completed logins from new devices, showing session history and letting them revoke suspicious sessions. However, avoid firing noisy alerts on every failed try; that creates alert fatigue and lets attackers harass users.

Notifications must never carry passwords, MFA codes, reset tokens, or insecure one-click links; sensitive actions should require policy-compliant authentication rather than trusting an email button alone.

## 8. Integrating with password verification without introducing new flaws

Secure systems must **control both the login flow and password hashing costs simultaneously**.

### 8.1. Illustrative processing order

```text
1. Receive request over TLS; validate payload size and syntax.
2. Normalize account identifier per product rules.
3. Enforce limits by origin/account/system-wide.
4. Lookup account and retrieve password hash if present.
5. Verify using exact algorithm, salt, and cost stored in hash; consider
   dummy hash for missing accounts to narrow timing enumeration.
6. Emit safe verification events; update counters consistently.
7. On wrong password: return generic error, issue no session.
8. On right password: evaluate risk, account status, MFA/step-up.
9. If needed, rehash at current cost AFTER successful verification.
10. Issue full session only after all auth requirements complete.
11. Monitor session risk and guard sensitive post-login actions.
```

This is a reference order; real implementations may evaluate risk **both pre-KDF and post-KDF**. Asynchronous counter updates must never allow instantaneous KDF capacity limits to be breached. Nor should a network anomaly block an entire organization sharing a NAT gateway from legitimate logins.

### 8.2. Preventing account enumeration and timing leaks

Never return distinct messages for "email does not exist" versus "wrong password" if that reveals account lists. Timing gaps matter too: skipping the KDF for missing accounts runs far faster than checking real ones. **Dummy verification** with a valid hash narrows the gap, yet spends CPU/RAM and does not fix variances from caches, legacy hashes, or KMS calls.

If detection pipelines need to know whether an identifier was non-existent, keep that fact **strictly inside authorized internal systems**, never exposing it in HTTP responses or broadly readable logs. Rate limits should avoid sharp divergences revealing account presence.

### 8.3. Legacy hashes and work-factor transitions

Some users still carry older bcrypt costs, fewer PBKDF2 iterations, or historical scrypt/Argon2id parameters. Verification must **read the record's exact historical parameters**. After a valid match, generate a fresh hash with a new salt/current config and update conditionally without overwriting concurrent password changes.

Never flag slower logins on legacy accounts as fraud without normalizing for **KDF cost and runtime environment**. Likewise, never disable password hashing or lower work factors during bot attacks to "shed load"; bound active KDF tasks and scale capacity as needed.

### 8.4. Resource management against DoS

Argon2id and scrypt intentionally demand RAM; bcrypt and PBKDF2 consume CPU according to parameters. Bots can trigger thousands of verifications, even against missing identifiers when dummy verifies exist. Enforce:

- Instance-wide concurrency caps on KDF work and its memory footprint.
- Bounded queues, timeouts, and pre-KDF throttling ahead of expensive work.
- Multi-dimensional rate limits beyond IP alone, covering registration and resets too.
- Metrics on CPU, RAM, p95/p99 latency, queue backlog, throttle rates, and real-user impact.

Never let clients pick algorithms, iterations, `m/t/p`, or `N/r/p`: dispatch solely from **server-managed metadata against an allowlist and cost ceilings**.

## 9. Testing detection rules and curbing false positives

Effective detection balances **security** and **usability**. Thresholds set too tight block employees sharing Wi-Fi; thresholds set too loose miss distributed bots.

### 9.1. Test scenario suite

| ID | Scenario | Expectation |
| --- | --- | --- |
| A-01 | One account fails password repeatedly in a short window | Counted per account, progressive throttling, no auto permanent lock |
| A-02 | One origin probes many accounts with few tries each | Detects multi-account pattern beyond per-account thresholds |
| A-03 | Many origins probe one account slowly | Account counters and long windows complement per-IP |
| A-04 | Many valid users share a corporate IP | Does not block whole IP solely for high login volume |
| A-05 | User signs in for first time on new device | Low/medium signal; never presumed fraudulent |
| A-06 | VPN causes sharp GeoIP change | "Impossible travel" alone never triggers hard blocks |
| A-07 | Right password, MFA incomplete | Not logged as `login_completed`, no full session issued |
| A-08 | Right password from risky context, immediate MFA edit | Triggers step-up/reauthentication and security alerts |
| A-09 | Missing email vs. real email with wrong password | Identical public response class; controlled timing checks |
| A-10 | Duplicate or delayed counter events arrive | No miscounting or limit bypass from races |
| A-11 | KMS/pepper or analytics store temporarily fails | Never skips verification, never disables all safeguards |
| A-12 | Bots flood concurrent requests against high-RAM Argon2id | KDF caps protect CPU/RAM; errors degrade cleanly |
| A-13 | Legitimate user falsely throttled | Safe recovery/step-up paths available |
| A-14 | Upgrading legacy hash to Argon2id post-verify | No account loss, no overwriting concurrent password changes |

### 9.2. Measuring detection quality

Do not merely count blocked requests. Track meaningful metrics:

- **Precision:** among flagged events, what fraction are confirmed abuse?
- **Recall:** among confirmed abuse cases, what fraction did detection catch? Requires proper labeled ground truth rather than raw alert logs alone.
- **False-positive rate:** how often are legitimate users challenged, throttled, or locked erroneously?
- **Time to detect/respond:** how quickly are campaigns spotted and mitigated?
- **User friction:** MFA completion rate, account recovery rate, login drop-offs, support tickets.
- **Service health:** verification time, CPU/RAM, 429/503 rates, KDF queue depth, overload rejections.

Optimizing strictly for "blocked requests" encourages over-blocking valid users. Evaluate performance across **diverse networks and device cohorts** whenever thresholds change.

### 9.3. Safe rollout

1. Start in **shadow mode**: compute signals and scores without auto-blocking; establish baselines and false-positive rates.
2. Enable low-impact responses first (observation, soft rate limits, or step-up with recovery).
3. Roll out enforcement to small cohorts, tracking UX and service health with quick rollback switches.
4. Regularly review thresholds, confirmed abuse data, and support feedback.
5. Keep mandatory resource-safety caps (e.g., KDF quotas) distinct from tunable risk rules.

Never retrain or tune rules blindly using unverified labels generated by the system itself: that creates feedback loops reinforcing old rule biases.

## 10. Data protection, privacy, and monitoring operations

To detect anomalies, security teams often want maximum telemetry. Yet **over-collection** creates new sensitive data stores and magnifies breach impact if monitoring systems leak.

### 10.1. Data minimization principle

Retain only fields strictly needed for defense, for bounded durations; protect with access controls, encryption where appropriate, query audits, and deletion policies. IPs and device metadata can constitute personal data depending on context; simple hashing does not automatically make them non-personal.

Never ship raw login logs to external analytics tools without evaluating permissions, purpose, and privacy compliance. Never push passwords, tokens, or peppers into observability tools "for analysis."

### 10.2. Alerts and on-call triage

Good alerts include **the triggered rule, time window, affected account/origin counts, confidence level, and enforced actions**. Never print candidate passwords, OTPs, or session tokens as "proof" of an attack.

Establish runbooks for operators to:

1. Confirm alerts are not merely shared NATs or network glitches.
2. Check whether `login_completed` or abnormal MFA/email changes occurred.
3. Throttle abusive origins at the narrowest feasible scope.
4. Revoke sessions, require password changes, or lock down accounts when takeover evidence exists.
5. Assess whether passwords may be compromised, trigger resets if needed, notify, and support recovery.
6. Record investigation outcomes to tune rules and prevent recurring false positives.

**Never treat a matching password as proof an account is safe.** With password reuse or phishing, key warning signs show up in login context and subsequent session behavior.

## 11. Case study: distributed password probing at morning peak

An online learning platform sees many accounts sign in through shared school or corporate gateways. At 08:30, telemetry shows:

- Gateway A records 300 logins, mostly succeeding; many users share one IP.
- Origin group B generates 70 failures across 42 distinct identifiers in 15 minutes; a few match the password yet fail MFA.
- Account C succeeds on a new device, then immediately tries to change its recovery email.
- Account D records 9 wrong entries because the user just switched password managers.

### Per-case analysis

**Gateway A:** do not block the whole IP merely for high volume. This reflects start-of-day traffic; inspect failure ratios, account counts, and network baselines.

**Group B:** high distinct identifier count with high failures suggests password spraying or credential stuffing. Post-password MFA failures are noteworthy; apply multi-dimensional throttling, inspect active sessions, and investigate targeted accounts.

**Account C:** a new device alone is inconclusive, yet paired with an immediate recovery-info edit right after login, enforce **reauthentication/step-up**, evaluate the session, and consider sending a security alert.

**Account D:** per-account counters may engage throttling, yet avoid permanent lockouts. Provide smooth recovery UX and step-up verification while still protecting against automated bots.

### Design questions

1. Why is applying one per-IP threshold to both A and B insufficient?
2. Which events suggest B might hold valid credential pairs?
3. Why does C need protection on the email-change action even though the password just verified?
4. How can we avoid wrongly locking D while still stopping brute force?
5. If verification uses high-RAM Argon2id, why can't we solve timing by running unbounded KDFs on all requests?
6. If one of B's account hashes leaked and was cracked **offline**, will API counters alone prevent attackers from learning the password?

**Guidance:** detection design must span multiple dimensions and separate **password verify** outcomes from **MFA completion**. Prefer reversible mitigations, cap KDFs, and protect sensitive actions. Against offline hash exposure, strong password KDFs, salts, and work factors are essential; online detection does not replace them.

## 12. Implementation checklist and self-check questions

### Checklist

- [ ] Detect brute force, spraying, credential stuffing, distributed attacks, and post-login anomalies.
- [ ] Separate `password_verify_succeeded` from `login_completed` so bypassed MFA never counts as success.
- [ ] Track counts per account, network origin, identifier cohort, and globally across suitable windows.
- [ ] Treat IP/GeoIP/device as **signals**, never standalone proof of fraud.
- [ ] Enforce multi-dimensional rate limits, KDF/CPU/RAM quotas, and false-positive recovery flows.
- [ ] Avoid leaking account existence via errors or conspicuous timing disparities.
- [ ] Use password KDF verify APIs with historical salts/costs; never lower costs under high load.
- [ ] Rehash after valid logins when upgrades apply using conditional updates.
- [ ] Enforce MFA/step-up and reauthentication for sensitive actions.
- [ ] Never log passwords, OTPs, peppers, tokens, or session cookies.
- [ ] Enforce retention, access controls, and secure monitoring for behavioral data.
- [ ] Test against baselines, false positives, concurrency races, and peak load before rollout.

### Self-check questions

1. How does password spraying differ in attempt pattern from single-account brute force?
2. Why can per-account failure counters miss credential stuffing?
3. Why doesn't high login volume from one IP automatically prove an attack?
4. When a password matches yet MFA remains incomplete, which event should be logged?
5. Why must GeoIP and new-device risk combine with corroborating signals?
6. Does a risk score equal the literal probability of account takeover?
7. Which controls reduce account enumeration leaks across responses and timing?
8. Why can dummy verification and strong KDFs increase resource exhaustion risk under bot traffic?
9. What do Argon2id/scrypt/bcrypt/PBKDF2 work factors protect against that rate limiting cannot?
10. Why must candidate passwords never be logged for behavioral analysis?
11. When is reauthentication or session revocation needed instead of merely throttling login?
12. Why must both false-positive rates and user friction be evaluated when tuning detection?

**Key takeaway:** anomaly detection is **a defensive layer over login flows and sessions**, combining password attempt history, account/origin spread, devices, networks, MFA stages, and post-auth sensitive actions. Never rely on one signal or threshold; respond proportionately with clear recovery paths. Protect telemetry, bound password KDF load, and maintain strong hashing with **unique salts, benchmarked costs, and safe hash upgrade workflows** to defend against both online attacks and database breaches/offline guessing.

### References

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — brute-force resistance, login responses, step-up auth, and flow protection.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — credential probing campaigns, signals, and layered defenses.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, work factors, Argon2id, scrypt, bcrypt, PBKDF2, and hash upgrades.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — event fields, protecting sensitive data, and logging practices.
- NIST, [SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — authentication hardening, attempt throttling, and auxiliary controls.
- MITRE, [CWE-307 — Improper Restriction of Excessive Authentication Attempts](https://cwe.mitre.org/data/definitions/307.html) — risks from missing authentication attempt limits.
