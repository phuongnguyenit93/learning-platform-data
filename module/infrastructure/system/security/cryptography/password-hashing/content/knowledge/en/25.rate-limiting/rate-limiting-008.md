# Measuring False Positives of Rate Limiting in Login Flows

Rate limiting is an essential defense layer for authentication systems: it bounds attempts, throughput, or resources a request source may consume. When password verifiers are stored with **Argon2id, scrypt, bcrypt, or PBKDF2** using unique salts and appropriate work factors, a single verification consumes significant CPU and RAM. Allowing unlimited login requests lets attackers guess passwords online while forcing the server to run costly KDF computations.

However, overly aggressive rate limiting can **mistakenly block legitimate users**. A household, office, or mobile carrier may place many devices behind one shared IP; users mistype passwords; networks auto-retry; apps accidentally send duplicate requests. None of these are necessarily attacks, yet all can trip thresholds.

**False positive (FP)** in this lesson refers to **a legitimate request or user flagged or inappropriately restricted by the rate limiter**, according to a published measurement definition. Measuring false positives answers: *"How effectively are we stopping attacks, and what user-experience cost are non-abusive users paying?"*

The hardest part is not dividing percentages—it is defining the **unit of measurement**, obtaining **trustworthy benign/abusive labels**, maintaining **observability when requests are blocked**, and understanding **the trade-off between false positives and false negatives**. This lesson explains how to design metrics, run shadow-mode evaluations, analyze cohorts, tune policies, and roll out safely without weakening password hashing.

## 1. Putting False Positives in the Right Security Scope

A login flow may execute these steps:

1. Validate input, request size, and identifier rules.
2. Enforce **rate limiting / admission control** before running an expensive KDF.
3. Look up the user record to obtain algorithm, salt, and work factor.
4. Verify the password with Argon2id/scrypt/bcrypt/PBKDF2 matching the record.
5. Check account status, MFA, risk, and session-creation policy.
6. Return the outcome or rehash after successful verification if needed.

Rate limiting reduces **online guessing** and protects endpoint **availability**. It **does not stop an adversary holding a stolen hash DB from guessing offline**: with hashes, salts, and parameters in hand, adversaries compute locally without ever hitting your API limits.

Consequently, optimizing false positives is never a reason to replace Argon2id with fast SHA-256 or automatically lower work factors. **Measure and manage separately** KDF cost, concurrency caps, queue waits, CPU/RAM resources, and rate-limit policy behavior.

### False Positives Here Are Not Password-Matching Bugs

A properly implemented password-hashing function returns **match** or **mismatch** when comparing a candidate password to a verifier. This lesson is not about "a hash matching the wrong password"; it is about **a traffic-limiting decision engine** mistaking a valid request for abusive traffic.

For example, a user types the correct password yet receives `429 Too Many Requests` because someone else on the same network kept failing logins. That can be a **rate-limiting policy false positive**, even though the password verifier worked flawlessly.

## 2. Defining Labels and the Confusion Matrix

Before claiming "false positives dropped," agree on what counts as **positive**.

In an illustrative binary evaluation:

- **Predicted positive:** The rate limiter decides to **restrict** the request (e.g., block or throttle per a defined rule).
- **Predicted negative:** The rate limiter decides to **allow** it to proceed.
- **Actual positive:** The request is verified as **abusive** in the evaluation label set.
- **Actual negative:** The request is verified as **benign** in the evaluation label set.

| Rate Limiter Decision | Abusive Request (Actual) | Benign Request (Actual) |
| --- | --- | --- |
| **Restrict** | **TP — True positive:** rightly restricted | **FP — False positive:** mistakenly restricted |
| **Allow** | **FN — False negative:** missed abuse | **TN — True negative:** rightly allowed |

From this:

\[
\text{FPR}=\frac{FP}{FP+TN}
\]

\[
\text{TPR / Recall}=\frac{TP}{TP+FN}
\]

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

**False Positive Rate (FPR)** is the fraction of **labeled benign requests mistakenly restricted out of all labeled benign requests**—not blocked requests divided by total requests.

**Recall** measures how much abusive traffic was caught, while **precision** measures what share of restrictions truly hit abusive requests within the labeled set. Never optimize FPR while ignoring recall or CPU/RAM protection.

### Illustrative Fully Labeled Example

An independently verified test set contains:

| Ground-Truth Label | Restrict | Allow | Total |
| --- | ---: | ---: | ---: |
| Benign | 80 (**FP**) | 9,920 (**TN**) | 10,000 |
| Abusive | 450 (**TP**) | 50 (**FN**) | 500 |

Then:

- **FPR = 80 / 10,000 = 0.8%**.
- **Recall = 450 / 500 = 90%**.
- **Precision = 450 / 530 ≈ 84.9%**.

This is **synthetic labeled data**, not production results or mandatory targets. If raising thresholds cuts those 80 FPs at the cost of letting many abusive requests pass, evaluate the entire trade-off rather than reporting FPR alone.

## 3. Choosing the Unit of Measurement: Request, Attempt, User, or Session?

"10 false positives" can mean very different things:

- **Per request:** 10 benign requests restricted, possibly all from one person.
- **Per login attempt burst:** One user mistypes three times and gets rate-limited for the rest of the sequence.
- **Per unique user:** 10 valid accounts impacted, each potentially blocked multiple times.
- **Per device session or auth journey:** A single blocked step causes an entire multi-step login journey to fail.
- **Duration-based:** Waiting 10 seconds differs vastly from being locked out for hours.

Therefore, report **at least two levels**:

1. **Labeled attempt/request-level FPR**, derived from the confusion matrix.
2. **Impacted legitimate user rate**, e.g., unique valid users mistakenly restricted at least once divided by active legitimate users during the window.

Supplement with **time to successful retry**, post-throttle abandonment rate, support ticket counts, and client retry rates.

### Three Distinct Denominators That Must Not Be Mixed

| Metric | Numerator | Denominator |
| --- | --- | --- |
| **Request-level FPR** | Benign-labeled requests restricted | **All benign-labeled requests** in evaluation set |
| **Benign-user impact** | Benign users mistakenly restricted at least once | **Unique benign users** in evaluation set |
| **Overall throttle rate** | All requests restricted by the limiter | **All evaluated requests**, including unlabeled traffic |

**Overall throttle rate is not FPR.** If a botnet ramps up abusive traffic, throttle rate rises even when FPR stays constant. If fewer benign users appear in a sample, ratios also shift due to traffic mix.

One user blocked 20 times inflates request-level FPR sharply while counting as **one user** in benign-user impact. Both perspectives matter.

## 4. Labeling "Benign" vs. "Abusive" Is the Hardest Step

You cannot declare a request an attack solely because:

- The password was wrong.
- The account does not exist in the DB.
- The request came from a public IP, VPN, or shared network.
- The user is traveling or switching devices.
- The rate limiter itself flagged the request as risky.

These signals can feed **risk evaluation**, yet they are **not independent ground truth**.

### Reliable Label Sources You Can Use

| Label Source | Strength | Limitations to Note |
| --- | --- | --- |
| **Pre-designed synthetic traffic in staging** | Exact certainty of benign vs. simulated attack flows | Does not capture every real-world network, behavior, and device |
| **Internal verified test accounts** | Full control over sender and intent | Not representative of all customer cohorts |
| **Sessions completing strong verification** | Fairly strong evidence of a legitimate journey | Blocked requests cannot complete, creating selection bias |
| **Verified support tickets and security investigations** | Surfaces real production false positives | Only a fraction of users contact support; non-random sample |
| **Independently confirmed attack incidents** | Useful for measuring recall and miss risk | Not every anomalous request is conclusively classified |
| **Structured privacy-preserving manual review** | Resolves ambiguous edge cases | Labor-intensive; reviewers may disagree |

**Never use the rate limiter's own output as ground truth.** Assuming "every 429 request is a bot" circularly produces FPR = 0, because falsely blocked requests also carry 429.

### Blocked Requests Cannot Prove Valid Login

If you label only **successful logins** as benign, every request blocked before the KDF drops out of the sample. The system then artificially reports ultra-low FPR because blocked users never had a chance to become a "successful login."

The fix is combining pre-labeled test traffic, out-of-band verified sessions, support feedback, sampling, and controlled evaluations. When evidence is insufficient, label the request **`UNKNOWN`**—never force-fill `BENIGN` or `ABUSIVE`.

Production findings must state **the labeling methodology, unlabeled fraction, and bias sources**, not just a bare percentage.

## 5. Classifying Actions: Block, Slow Down, or Step-Up Verification

Many rate limiters offer more than `allow` and `block`.

| Action | Impact | Is Misapplication a False Positive? |
| --- | --- | --- |
| **Allow** | Lets request proceed to password verification | Counts as FN if request is abusive |
| **Throttle / 429** | Refuses immediate processing, asks to wait/retry | **Yes**, when a benign request is unnecessarily restricted |
| **Delay / queue** | Delays within bounds, still processed | **Latency/UX FP**, requiring a dedicated threshold definition |
| **Challenge (e.g., MFA / suitable extra check)** | Demands extra effort before continuing | Soft/mild FP when triggered unnecessarily |
| **Hard block / temporary lock** | Prevents login for a period | Severe FP, typically tracked separately |

Before computing FPR, specify **which actions count as "positive."** If measurement A counts every challenge as restricted while measurement B counts only hard blocks, their FPR numbers are not comparable.

Track **FPR by impact severity**: `challenge_fp_rate`, `throttle_fp_rate`, and `hard_block_fp_rate`. They can overlap on the same request; never sum rates without defining precedence when multiple rules fire.

An unnecessary challenge still carries UX cost, though it is far milder than locking a user out for hours. Measuring only "permanent lockouts" hides real friction.

## 6. What Should You Log to Measure Without Leaking Passwords?

Analysis requires knowing **what the rate limiter decided**, **why**, and **how it affected the auth flow**.

A policy-evaluation event might include:

| Field | Meaning |
| --- | --- |
| `event_time` and `request_id` | Links a decision to the request journey |
| `policy_version` | Version of thresholds, algorithms, and configuration |
| `rule_id` | Triggering rule, e.g., by source, account, or risk tier |
| `enforcement_mode` | `enforce`, `shadow`, or controlled `disabled` |
| `decision` | `allow`, `throttle`, `challenge`, or `block` |
| `decision_reason` | Technical reason code containing no secret data |
| `cohort` | Aggregate measurement group: shared network, mobile, legacy app version… |
| `kdf_queue_wait_ms` or API latency | Load and UX impact analysis |
| `ground_truth_label` and `label_source`, if available | Records **label provenance** separately, never inferred from the decision |
| Auth journey `outcome` | Final observed outcome; never conflate with ground truth |

**Never log** candidate passwords, Unicode-normalized passwords, full Argon2id strings, salts, peppers, MFA codes, reset tokens, or request bodies. IPs, emails, and device fingerprints also require privacy protection; where event correlation is needed, use controlled pseudonyms, restricted access, and appropriate retention limits.

Do not use **raw SHA-256 digests of emails/passwords** as "anonymous" labels: guessable inputs can be dictionary-checked. When pseudonymizing low-entropy identifiers, use a **keyed HMAC with a separately managed key**, defined key lifecycle, and bounded correlation scope—never put the HMAC key in logs.

### Be Careful with Rule Attribution

One request can trip both an IP rule and an account rule. Logging two separate `blocked` events and summing them counts one request **twice**.

Store **one final decision per request** along with the list of contributing rules, or define explicit rule precedence. To isolate a single rule's impact, use **counterfactual/shadow evaluation** or controlled experiments rather than inferring causality from `rule_id` presence alone.

## 7. Python: Computing FPR, Recall, and Precision from Labeled Data

The example below uses **synthetic data** and Python's standard library. Each record represents **one evaluated request** with an independently verified label and final policy decision. It contains no passwords, emails, IPs, or account info.

```python
from dataclasses import dataclass
from typing import Literal


Truth = Literal["benign", "abusive"]
Decision = Literal["allow", "throttle"]


@dataclass(frozen=True)
class LabeledAttempt:
    truth: Truth
    decision: Decision


def confusion_matrix(attempts: list[LabeledAttempt]) -> dict[str, int]:
    result = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for item in attempts:
        if item.truth == "abusive" and item.decision == "throttle":
            result["tp"] += 1
        elif item.truth == "benign" and item.decision == "throttle":
            result["fp"] += 1
        elif item.truth == "abusive" and item.decision == "allow":
            result["fn"] += 1
        elif item.truth == "benign" and item.decision == "allow":
            result["tn"] += 1
        else:
            raise ValueError("Unsupported label or decision")
    return result


def safe_ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def evaluate(attempts: list[LabeledAttempt]) -> dict:
    counts = confusion_matrix(attempts)
    tp, fp = counts["tp"], counts["fp"]
    fn, tn = counts["fn"], counts["tn"]
    return {
        **counts,
        "fpr": safe_ratio(fp, fp + tn),
        "recall": safe_ratio(tp, tp + fn),
        "precision": safe_ratio(tp, tp + fp),
        "labeled_requests": len(attempts),
    }


# Purely synthetic data, not real logs.
fixture = (
    [LabeledAttempt("benign", "throttle")] * 80
    + [LabeledAttempt("benign", "allow")] * 9920
    + [LabeledAttempt("abusive", "throttle")] * 450
    + [LabeledAttempt("abusive", "allow")] * 50
)

metrics = evaluate(fixture)
assert metrics["fp"] == 80
assert metrics["tn"] == 9920
assert metrics["tp"] == 450
assert metrics["fn"] == 50
assert abs(metrics["fpr"] - 0.008) < 1e-12
assert abs(metrics["recall"] - 0.90) < 1e-12

print({
    "fpr_pct": round(100 * metrics["fpr"], 2),
    "recall_pct": round(100 * metrics["recall"], 2),
    "precision_pct": round(100 * metrics["precision"], 2),
})
```

**Expected output:** 0.8% FPR, 90% recall, and ~84.9% precision. These numbers **apply strictly to this fully labeled synthetic fixture**.

In production, always track the `UNKNOWN` count and unlabeled fraction. Never silently drop hard-to-classify requests and present the remainder as an unbiased sample of all traffic. When sampling, document the sampling strategy and class-imbalance handling.

### Missing Denominator Edge Case

If an evaluation dataset has zero benign requests, `FP + TN = 0`. In that case **FPR is undefined**, not 0%. Likewise, if there are zero abusive requests, recall is undefined. The code returns `None` to avoid reporting a misleading number.

## 8. Uncertainty and Confidence Intervals

A measured rate is never exact truth, especially when:

- The labeled benign sample size is small.
- One person or device group generates many correlated requests.
- The sample reflects only one network, time zone, or traffic period.
- Labels rely on support tickets or challenges, over-representing certain groups.
- Abuse classification has noise, skewing observed FP/FN counts.

Under idealized independent observations, you can use a **Wilson confidence interval** for binomial proportions. Pure Python example:

```python
import math


def wilson_interval(
    positives: int, total: int, z: float = 1.96
) -> tuple[float, float] | None:
    if total <= 0:
        return None
    if not 0 <= positives <= total:
        raise ValueError("Invalid positive count")

    p_hat = positives / total
    z2 = z * z
    denom = 1 + z2 / total
    center = (p_hat + z2 / (2 * total)) / denom
    radius = z * math.sqrt(
        p_hat * (1 - p_hat) / total + z2 / (4 * total * total)
    ) / denom
    return max(0.0, center - radius), min(1.0, center + radius)


# Example from synthetic dataset: 80 benign requests restricted
# out of 10,000 labeled benign requests.
lower, upper = wilson_interval(80, 10_000)
print(round(lower * 100, 3), round(upper * 100, 3))
```

**Do not misuse confidence intervals:** Wilson assumes nearly independent trials and accurate labels. With repeated attempts by the same user, correlated shared-network errors, time-of-day variance, or conditional sampling, a naive Wilson interval can be overly narrow. Consider **user/session-clustered estimators, cluster bootstrap, or appropriate statistical methods**, while noting label error.

**Observing zero FPs does not prove FPR is 0.** On a small sample, the upper bound remains substantial. Always report **counts, denominators, time windows, scope, and labeling method**, not just a percentage.

## 9. Why Does a Rate Limiter Falsely Block Users?

False positives usually stem from **a mismatch between "the unit being limited" and "the real human using the system."**

| Phenomenon | Legitimate Example | Risk with Naive Limiting |
| --- | --- | --- |
| **NAT / shared IP** | Office with hundreds of staff sharing one public IP | One person's traffic triggers throttling for everyone else |
| **Mobile carrier / CGNAT** | Many subscribers share IPs or roam IPs | Per-IP thresholds trigger FPs or unstable tracking |
| **Corporate VPN** | Employees connect through a managed gateway | Many valid requests accumulate in one bucket |
| **Auto-retrying device or app** | Client retries during flaky connectivity | One user action emits multiple requests |
| **User mistypes password** | Forgot password or wrong keyboard layout | Wrong password is not automatically abuse |
| **MFA or multi-step login** | Client sends several requests for one journey | Counting every endpoint as a password guess |
| **Attack on a victim's identifier** | Adversary spams guesses against someone else's account | Per-account limits/locks cause DoS for the owner |
| **Misidentified IP behind proxy** | Every request appears from the load balancer's IP | Almost all traffic lands in one bucket |
| **Clock skew / distributed count drift** | Replicas update counters inconsistently | Rate limit fires prematurely or erratically |
| **Uncoordinated post-429 retries** | Client ignores `Retry-After` and retries immediately | Extends restriction unintentionally |

### Never Assume "One IP = One Person"

IPs are useful operational signals, not reliable personal identifiers. Per-IP limiting should be **one component** within a multi-signal strategy. Account explicitly for NAT, VPNs, mobile carriers, and special-access users instead of setting one global threshold and treating every breach as a bot.

Behind a reverse proxy, trust source address headers only from **configured trusted proxies/gateways**. Never blindly read client-supplied `X-Forwarded-For` values as rate-limit keys; that produces erratic behavior and corrupts metrics.

### Per-Account Limits Can Be Abused to Lock Out Others

If the system locks an account after a few wrong passwords regardless of sender, an adversary can disrupt real users by guessing against known identifiers. That is **attacker-induced false positive / denial of service**.

Separate policies for **login attempts**, **recovery attempts**, **MFA**, and **account verification**, combining signals and bounded wait times to avoid over-blocking simply because an untrusted source kept guessing wrong. External messages must also avoid leaking account existence via differing error codes or 429 thresholds.

## 10. Shadow Mode: Measuring a New Policy Before Enforcement

**Shadow mode** means a candidate policy **evaluates decisions as if enforced**, without actually blocking users. It helps estimate change impact before causing live disruption.

```mermaid
flowchart TD
    A[Login request] --> B[Validate input]
    B --> C[Current policy - enforce]
    B --> D[Candidate policy - shadow]
    C --> E{Allowed to proceed?}
    E -->|Yes| F[Bounded KDF queue]
    E -->|No| G[429 / challenge per policy]
    D --> H[Record hypothetical decision only, do not block]
    F --> I[Argon2id/scrypt/bcrypt/PBKDF2 verify]
    H --> J[(Aggregate metrics, evaluation data)]
    G --> J
    I --> J
    J --> K[Evaluate FP, FN, latency, and impacted cohorts]
```

Key requirements:

- **Shadow policy maintains isolated state:** For token buckets, sliding windows, or fixed windows, update separate hypothetical counters. Never sample only requests already admitted by the live policy and pretend you observed all traffic.
- **Zero unintended side effects:** Shadow mode must not emit 429s, lock accounts, or trigger real challenges.
- **Do not treat shadow output as ground truth:** It only simulates decisions; benign/abusive labels must come independently.
- **Do not multiply KDF cost:** Shadow evaluation computes decisions only—never run an extra dummy password verification outside a dedicated controlled experiment.
- **Control cardinality and privacy:** Emit aggregate metrics by rule/version/cohort without exposing raw emails/passwords/IPs in public events.
- **Account for live-policy censoring:** If the current policy blocks a request before KDF, downstream outcomes cannot be observed. This is data *censoring* in counterfactual evaluation.

Shadow mode shows **how the candidate policy would flag observed traffic**, yet cannot perfectly predict what happens under full enforcement: bot behavior, client retries, and load shapes adapt to real responses.

## 11. Time-Ordered Replay to Compare Thresholds

Rate limiters are **stateful machines**. The decision on request #5 depends on prior requests, so daily request totals cannot accurately predict a windowed limit.

To test new thresholds against labeled data:

1. Prepare a **synthetic event stream or authorized dataset** containing timestamps, pseudonymous bucket keys, and verification labels.
2. Maintain **independent counters for each candidate configuration**.
3. Replay events in **chronological order**, honoring time semantics and bucket keys.
4. Record each configuration's shadow decisions and compute FPR, recall, and user impact.
5. Validate via live shadow mode and then canary rollout; replay does not replace distributed-infrastructure testing.

### Python Example: Fixed-Window Shadow Replay on Synthetic Data

For clarity, this example uses a simple **fixed window**. Fixed windows have boundary effects, so this is **not a recommended production rate limiter**. Buckets are synthetic test labels, not real emails or IPs. The snippet **reuses `LabeledAttempt` and `evaluate()` from Section 7**; when running standalone, keep those definitions in the same test file.

```python
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class SyntheticEvent:
    at_second: int
    bucket: str
    truth: Literal["benign", "abusive"]


def shadow_fixed_window(
    events: list[SyntheticEvent],
    window_seconds: int,
    max_events_per_window: int,
) -> list[LabeledAttempt]:
    if window_seconds <= 0 or max_events_per_window <= 0:
        raise ValueError("Invalid rate limit configuration")
    counters: dict[tuple[str, int], int] = defaultdict(int)
    decisions: list[LabeledAttempt] = []

    for event in sorted(events, key=lambda e: e.at_second):
        window_id = event.at_second // window_seconds
        key = (event.bucket, window_id)
        counters[key] += 1
        decision = (
            "throttle"
            if counters[key] > max_events_per_window
            else "allow"
        )
        decisions.append(LabeledAttempt(event.truth, decision))

    return decisions


synthetic_events = [
    SyntheticEvent(0, "shared-network", "benign"),
    SyntheticEvent(2, "shared-network", "benign"),
    SyntheticEvent(4, "shared-network", "benign"),
    SyntheticEvent(6, "shared-network", "benign"),
    SyntheticEvent(8, "shared-network", "benign"),
    SyntheticEvent(10, "isolated-test-source", "abusive"),
    SyntheticEvent(12, "isolated-test-source", "abusive"),
    SyntheticEvent(14, "isolated-test-source", "abusive"),
    SyntheticEvent(16, "isolated-test-source", "abusive"),
    SyntheticEvent(18, "isolated-test-source", "abusive"),
]

for limit in (3, 4, 5):
    decisions = shadow_fixed_window(synthetic_events, 60, limit)
    print(limit, evaluate(decisions))
```

**How to read it:** In `shared-network`, legitimate requests from multiple people can hit limits even though each person tried only once. Lowering the threshold raises false positives in the fixture while catching more abusive requests in the isolated bucket. Measure **both sides**, not merely `throttle` volume.

This simulation **makes no network calls, adds zero load to live services, and stores no personal data**. Production systems require atomic multi-worker concurrency, distributed counters, clock handling, TTLs, memory limits, Redis/storage failure handling, and deploy consistency; this fixed-window simulation does not substitute for those tests.

## 12. Cohort Analysis to Uncover Pain Hidden by Averages

A low global FPR can still hide severe disruption for a specific user group. Break metrics down by **operationally meaningful cohorts**, respecting data-privacy principles:

| Illustrative Cohort | Potential Issue | Diagnostic Question |
| --- | --- | --- |
| Corporate shared-IP networks | Many valid accounts share one bucket | Is FPR higher on shared networks than elsewhere? |
| Mobile carriers / CGNAT | Dynamic and shared IPs | Do false blocks spike during peak hours? |
| MFA-enabled users | Multiple authentication steps | Are we counting password attempts accurately or double-counting MFA steps? |
| Legacy app versions | Retries lacking backoff | Is a client bug inflating request volume? |
| Newly registered or recovering users | More typos, sequential operations | Are we mis-blocking flows that need user support? |
| Users on unstable connections | Request timeouts, client resends | Do we have idempotency/backoff or are retries double-counted? |
| Time-of-day / server cluster | Hourly or regional traffic patterns | Are thresholds and counters consistent across replicas? |

Purely hypothetical example:

| Labeled Benign Group | Benign Requests | FP | FPR |
| --- | ---: | ---: | ---: |
| Dedicated connections | 8,000 | 16 | 0.2% |
| Shared networks | 2,000 | 64 | 3.2% |
| **Total** | **10,000** | **80** | **0.8%** |

Overall **FPR is 0.8%**, yet shared-network users suffer **3.2% FPR**—16 times worse than dedicated connections, completely masked by the aggregate average.

**Note:** Define cohorts using only data strictly necessary and lawfully permitted for measurement. Never infer sensitive personal attributes from IPs or fingerprints. For small cohorts, avoid granular reporting that could expose individual behavior.

## 13. Reducing False Positives Without Opening the Door to Attacks

Once an FP root cause is confirmed, tailor adjustments to **target the actual cause**:

| Diagnosis | Candidate Adjustment | Guardrail to Preserve |
| --- | --- | --- |
| Many users blocked behind shared IP | Combine additional signals per design, tune contextual thresholds, reduce sole IP reliance | Never allow unlimited password guesses across many accounts |
| Client sending duplicate retries | Fix client, add proper backoff, handle protocol-level retries | Never stop counting genuine password attempts |
| Hard blocks lasting too long | Shorten block duration or use controlled step-up checks | Maintain automated attack prevention |
| Per-account limiter abused by adversaries | Avoid hard-locking on untrusted sources; combine signals | Continue detecting account-targeted abuse |
| MFA steps sharing password bucket | Separate buckets/budgets for password attempts, MFA attempts, and resets | Keep brute-force limits on every individual step |
| New policy too sensitive post-rollout | Roll back by version, re-canary with labeled validation set | Never turn off all rate limiting unconditionally |
| KDF saturated by legitimate bursts | Manage KDF slots and bounded queues; scale capacity with benchmarks | Never arbitrarily lower password-hash work factors |

**Never target `FPR = 0` at all costs.** A filter returning `allow` for everything achieves **FPR = 0** alongside **recall = 0** on attacks—providing zero protection.

Optimization can be framed as:

> Minimize FPR and legitimate-user friction, **subject to** maintaining required abuse-detection recall, KDF cost limits, availability, and minimum security invariants.

Target thresholds are **organizational risk and SLO decisions**—no universal number fits every application. Privileged accounts or sensitive-data systems may warrant stricter thresholds and extra verification steps.

## 14. Capacity Planning: Rate Limiting Shields the Password KDF

An Argon2id call with `memory_cost=65536` allocates **64 MiB** by memory parameter alone, excluding overhead. With 20 concurrent verifications, KDF parameter memory alone takes roughly:

\[
20 \times 64\ \text{MiB} = 1280\ \text{MiB} \approx 1.25\ \text{GiB}.
\]

Reducing false positives by **letting every request hit the KDF unrestricted** can trigger OOMs or timeouts, hurting legitimate users and the entire service. Alongside rate limiting, maintain:

- **Concurrent KDF limits** sized to per-container, per-worker, and deployment-wide CPU/RAM.
- **Bounded queues** with timeouts and distinct overload errors.
- **Multi-layered rate limiting** ahead of expensive operations without relying solely on error-prone signals.
- **Benchmarks** of hash/verify time and end-to-end API p50/p95/p99, measuring peak RSS/native memory and CPU throttling.
- **Post-login rehash simulation:** Accounts on legacy hashes verify and then rehash at the new cost, temporarily increasing load.

Never confuse `429 Too Many Requests` (intentional policy throttling) with `503 Service Unavailable` (infrastructure or KDF capacity exhaustion). Both affect UX, yet **you must not lump 503s into rate-limiter false positives**. Track each reason separately.

When using dummy verification to narrow timing leaks on missing accounts, unknown identifiers also consume a KDF execution. Rate limiting must shield that path from abuse; cutting FPs must never let adversaries use random usernames to force unbounded KDF work.

## 15. HTTP, UX, and Recovery When Users Are Falsely Limited

A good rate limiter must also offer a **reasonable recovery path**. Falsely blocked users should not stay stranded indefinitely or be nudged into unsafe workarounds.

### Appropriate Responses

Example when policy triggers a temporary restriction:

```json
{
  "code": "TOO_MANY_ATTEMPTS",
  "message": "Too many attempts in a short time. Please try again later.",
  "request_id": "req_example_8c"
}
```

HTTP `429` may include `Retry-After` per API contract. Clients should honor wait guidance rather than hammering retries and extending limits. If a user forgot their password, offer a safe recovery flow—**never turn recovery into a bypass around anti-abuse limits**.

**Anti-account-enumeration:** Never let per-account rate limits return noticeably different responses for existing vs. non-existent identifiers to unauthenticated callers. Thresholds, CAPTCHA/challenge states, timing, and side effects can leak information even when text matches.

### Reducing Harm for Falsely Restricted Users

- Provide a **retry timeframe or general guidance** where safely disclosable.
- Avoid indefinite account lockouts triggered by unverified third-party failures.
- Maintain support channels and identity verification at an appropriate assurance level.
- Track **user time-to-recovery** after 429/challenges and abandonment rates—not just raw FP counts.
- Never tell users to disable MFA, weaken passwords, or send passwords to support staff.

Good metrics answer not just *"how many requests were falsely blocked?"* but also *"how quickly can impacted users safely sign back in?"*

## 16. Rollout Workflow: Baseline → Shadow → Canary → Expand

Treat attempt-limit changes as **user-impacting security changes** requiring measurement and rollback capability.

**Step 1 — Baseline.** Collect current decision distributions, 401/429/503 rates, p50/p95/p99 latency, challenge rates, affected users, and KDF capacity. Define measurement windows, units, and label sources.

**Step 2 — Build evaluation datasets.** Combine synthetic user flows, verified support cases, and permitted production samples; keep `UNKNOWN` separate. Never use policy decisions as ground truth.

**Step 3 — Shadow candidate policy.** Run parallel isolated state and log hypothetical decisions without extra blocking. Analyze confusion matrices, high-FP cohorts, and recall shifts.

**Step 4 — Load and threat-model testing.** Under the new policy, check what happens during traffic spikes, high KDF memory costs, cache/store failures, or high worker concurrency—beyond static label accuracy.

**Step 5 — Controlled small canary.** Enable on a small traffic slice with full observability and rollback. Watch 429s, blocked real users, support tickets, login completion rates, and abuse alerts.

**Step 6 — Conditional expansion.** Compare against baseline or matched control groups on FPR, recall, p99, KDF concurrency, and UX loss. Expand only when security and operational guardrails pass.

**Step 7 — Periodic review.** Traffic patterns, shared networks, attack tactics, and Argon2id configs evolve over time. Re-evaluate after raising hash costs, changing proxy topology, rolling out MFA, or updating clients.

### Avoid Two Testing Traps

**Selection bias:** If a canary only covers low-spam users, FPR looks artificially lower without the policy actually being better. Match comparison groups, time windows, and traffic load carefully.

**Feedback loops:** Enforcing a new rate limit alters retries, bot tactics, login completion, and downstream labeling data. Always validate shadow/replay projections under controlled live enforcement.

Never loosen thresholds solely to drive down 429 counts; doing so can invite online guessing or let excessive KDF executions through.

## 17. Operational Dashboard and Alerting Checklist

A dashboard can include:

| Metric | Breakdown | Alerting Principle |
| --- | --- | --- |
| `rate_limit_decision_total` | By policy version, rule, and action | Spot abnormal 429/challenge spikes |
| `labeled_benign_requests` & `labeled_fp_requests` | Supports FPR with accurate denominators | Alert once sample is sufficient or period-over-period shifts significantly |
| `labeled_abusive_requests` & `labeled_tp_requests` | Supports recall/precision | Alert when abuse-mitigation effectiveness drops |
| `unknown_label_fraction` | Tracks uncertainty bounds | Alert when unclassifiable share spikes |
| `affected_benign_users` | Count of impacted legitimate users | Watch cohorts facing repeated blocks |
| `retry_success_after_throttle` | Recovery capability | Catch users unable to recover access |
| `login_request_duration_ms` | End-to-end API p50/p95/p99 | UX and resource guardrail |
| `active_kdf_operations`, peak RSS, CPU throttling | Protects Argon2id/scrypt capacity | Guardrail against OOM/timeouts |
| `auth_429_rate` & `auth_503_rate` | Separates policy limits from service errors | Never fold 503s into FP counts |

Metrics measurable only on **labeled subsets** cannot be presented as exact production-wide figures if labeling is incomplete. Tag them clearly as "estimated," "labeled cohort," or by sampling method instead of using misleading generic names.

Inspect dashboards across **time windows and cohorts**, not solely aggregate charts. Watch post-deploy shifts, peak hours, network regions, and app versions where lawful and feasible. A policy with low global FPR that breaks corporate-VPN logins still demands investigation.

## 18. Common Mistakes When Measuring False Positives

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Dividing total HTTP 429s by all requests and calling it FPR | Wrong denominator; mixes benign and abusive traffic | Compute FPR strictly on benign-labeled requests |
| Treating every wrong-password request as an attack | Forgetful users get labeled as bots | Use independent labels and clear evidence sources |
| Labeling only successful logins as benign | Pre-KDF blocked users vanish, undercounting FPR | Add pre-labeled tests, support cases, and controlled studies |
| Treating every policy block as a true positive | Circular evaluation yielding fake FPR = 0 | Separate policy decisions from ground truth |
| Measuring request-level FPR and presenting it as user impact | One blocked user skews results | Report both request-level and user-level impact |
| Lumping hard blocks and challenges together arbitrarily | Cannot compare across periods or cohorts | Define action tiers and severity weights upfront |
| Testing 20 requests and claiming "FPR is 0" | Statistically unreliable | Report counts, uncertainty intervals, and denominators |
| Ignoring shared networks or peak hours | Average FPR hides severely harmed cohorts | Run cohort and time-window breakdowns |
| Summing FPs per rule when one request trips multiple rules | Double-counting | Record final request decision and clean rule attribution |
| Shadow policy sharing state with enforced policy | Pollutes metrics and alters live enforcement | Use isolated shadow counters/state |
| Replaying events out of chronological order | Stateful rate limiters yield wrong decisions | Replay in time order with isolated state per config |
| Lowering Argon2id cost to cut 429s | Weakens offline cracking protection | Fix limits/capacity while preserving strong password hashing |
| Watching FPR alone while ignoring FN/recall | Policy may let nearly all attacks pass | Track security guardrails in parallel |
| Putting raw emails/passwords/IPs in metrics | Leaks secrets and explodes cardinality | Use aggregated stats and controlled pseudonyms |
| Counting DB/secret-manager errors as wrong passwords or 429s | Masks ops failures and corrupts FP metrics | Track 503/unavailable separately; never fail open |

## 19. Self-Assessment Exercises

### Scenario A — Wrong Denominator

In one hour, an API receives 100,000 requests and returns HTTP 429 to 8,000 of them. An engineer reports "the rate limiter's FPR is 8%."

**Question:** What information is missing?

**Suggested Answer:** We do not know which requests were benign vs. abusive. That 8% is the **overall throttle rate**, not FPR. You need a labeled set to compute `FP/(FP+TN)`, plus label coverage and user-level impact.

### Scenario B — NAT Causes Collateral Blocks

An office has 300 employees behind one public IP. Several accounts fail login repeatedly, causing everyone else to receive 429 on their first try.

**Question:** Is this a password-hashing issue or a rate-limiting issue?

**Suggested Answer:** Primarily a **rate-limiting bucketing/policy** issue collapsing many users under one IP. Measure shared-network cohort FPR, evaluate alternate signals and budgets, and stop treating one IP as one person while preserving anti-abuse protection.

### Scenario C — Keeping Only Successful Logins

A pipeline labels every successful login as benign and drops 429 requests because they lack verification results. The report claims zero FPs.

**Question:** Why is this unreliable?

**Suggested Answer:** Blocked users can never finish login to earn a benign label. That is **selection bias**. Use independent label sources and an `UNKNOWN` bucket instead of systematically dropping likely FPs.

### Scenario D — Eliminating FPs by Disabling the Filter

Operators raise thresholds very high; test FPR drops near zero, yet nearly all abusive requests pass through.

**Question:** Can this be declared a successful optimization?

**Suggested Answer:** No. Recall and online-guessing defense collapsed. Evaluate FP alongside TP/FN, KDF capacity, abuse rates, and SLOs; low FPR alone is never the full security goal.

### Scenario E — Non-Independent Shadow Mode

A new policy runs in shadow mode yet writes into the live policy's Redis counters. Real 429s spike immediately after enabling shadow mode.

**Question:** What went wrong?

**Suggested Answer:** Shadow mode **mutated live decision state** instead of merely observing. Keep counters/state strictly isolated and separate enforcement from counterfactual evaluation, verifying zero side effects.

### Scenario F — Claiming "0 False Positives" from 20 Samples

A policy passes 20 benign requests with zero false blocks. The team declares "FPR is definitely 0."

**Question:** Is this conclusion sound?

**Suggested Answer:** No. Sample size is far too small; 0/20 is an observed point rate, not proof of zero true FPR. Gather larger, diverse samples and report uncertainty bounds and labeling methodology.

### Scenario G — Counting 503 Responses as FPs

During an outage, the secret manager fails to supply the pepper. The API returns 503, and analysts count every 503 as "accounts falsely rate-limited."

**Question:** Is that valid?

**Suggested Answer:** No. That is an **infrastructure verification failure**, distinct from intentional rate-limit throttling. Track `AUTH_UNAVAILABLE`/503 separately from rate-limit decisions, and never drop the pepper just to allow logins.

### Scenario H — Low Overall FPR Masking High Cohort Pain

Overall FPR is 0.8%, while shared-network users see 3.2% FPR vs. 0.2% on dedicated connections.

**Question:** What should be investigated next?

**Suggested Answer:** Analyze cohort FPs, unique impacted users, recovery times, thresholds, and bucket keys. Address the shared-network root cause while keeping abuse-detection guardrails and KDF capacity caps intact.

## 20. Pre-Release Practical Checklist

1. **Define positive precisely:** Requests throttled/challenged/hard-blocked under an agreed rule.
2. **Choose measurement units:** Requests, login journeys, and users—never mix denominators.
3. **Build independent labels:** Benign/abusive/unknown with documented provenance and trust bounds.
4. **Do not drop blocked users from evaluation:** Address selection bias caused by missing login completions.
5. **Compute all four counts (TP/FP/FN/TN):** Broken down by policy version, cohort, and time window.
6. **Report FPR, recall, and precision properly:** Accompanied by sample sizes, `UNKNOWN` shares, and uncertainty bounds.
7. **Separate severity levels:** Challenges differ from brief delays, hard blocks, service outages, and account lockouts.
8. **Monitor cohorts:** NAT/CGNAT, VPNs, retries, MFA flows, and high-FP groups.
9. **Never log secrets:** Keep passwords, salts, peppers, verifiers, tokens, and unnecessary PII out of telemetry.
10. **Run shadow mode with isolated state:** Trigger zero real 429s/challenges and never touch live enforcement counters.
11. **Replay in chronological order:** Stateful rate limiters require ordered events, TTLs, and multi-rule evaluation.
12. **Preserve security guardrails:** Recall, brute-force/stuffing resistance, CPU/RAM limits, and KDF concurrency.
13. **Separate error categories:** 429 for policy, 503 for infrastructure, 401 for credential mismatches.
14. **Canary with rollback:** Compare to baseline across FPR, impacted users, p99, abandonment, and abuse.
15. **Provide safe recovery:** Clear retry/backoff guidance, support paths, and safe recovery flows for falsely blocked users.
16. **Re-evaluate after changes:** Client retries, proxies, MFA, Argon2id work factors, and traffic shifts all change FP distributions.

**Measuring rate-limiting false positives means measuring improper friction on legitimate users, not merely counting HTTP 429s.** A trustworthy process uses independent labels, valid denominators, user-impact metrics, abuse-mitigation checks, and live shadow/canary validation. While tuning policies, continue protecting password verification with **unique salts, Argon2id or a suitable password KDF, benchmarked work factors, concurrency limits, and non-enumerating responses**—reducing false blocks without turning login into an unrestricted guessing endpoint or overloading servers.
