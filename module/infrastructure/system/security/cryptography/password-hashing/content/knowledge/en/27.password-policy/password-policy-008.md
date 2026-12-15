# Evaluating password policy effectiveness: measuring security, usability, and operational cost

## 1. The problem: does a stricter policy automatically mean better security?

In the **Password Policy** chapter, the **"Evaluating policy effectiveness"** topic focuses on a practical question: **how do we know a new password rule actually reduces risk, rather than merely making sign-up harder or raising operational cost?**

For example, a product mandates uppercase letters, lowercase letters, digits, and special characters; three months later, typo rates and password reset requests both rise. Formal complexity alone cannot prove accounts grew safer. Conversely, a policy allowing long passphrases, encouraging password managers, and blocking exposed strings may have **fewer rules yet yield better outcomes**.

This is the applied side of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**: storing and verifying passwords against offline guessing, distinguishing password hashing from general-purpose encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, using salts, tuning computation cost, upgrading hashes, and protecting login flows. Policy evaluation must examine **input password quality, password hash protection, and live authentication behavior together**.

After this lesson, you can:

1. Define "policy effectiveness" across **security outcomes, user experience, and operational cost**.
2. Distinguish threats: offline guessing, online brute force, credential stuffing, and phishing.
3. Build metrics with explicit **numerators, denominators, time windows, and target populations**.
4. Measure weak/exposed passwords **without sending plaintext passwords or sensitive hashes into analytics**.
5. Evaluate rules covering length, blocklists, password managers, Unicode input, throttling, and MFA.
6. Identify the limits of using account takeover rates to measure small changes.
7. Design safe experiments or rollouts with hypotheses, comparison groups, and guardrails.
8. Illustrate metric calculations in SQL/Python on hypothetical aggregated data.
9. Establish monitoring, rollback criteria, and iterative policy improvement.

## 2. Distinguishing three meanings of "policy"

In practice, **password policy** is more than a regex on the "New password" field. At least three layers must be separated when measuring effectiveness.

| Layer | Examples | Risks addressed | Cannot replace |
|---|---|---|---|
| **Password selection policy** | Minimum length, passphrase support, breached-password denylist, reasonable input bounds | Guessable passwords, reuse of common strings | KDFs and login protection |
| **Password hash storage policy** | Argon2id/scrypt/bcrypt/PBKDF2, unique random salts, work factors, versioning/rehashing | **Offline guessing** after a hash dump leaks | Password quality and MFA |
| **Authentication and lifecycle policy** | Rate limiting, credential-stuffing detection, MFA/passkeys, reset/recovery, session revocation | **Online attacks**, session hijacking, recovery abuse | Strong hashing when DB leaks |

An organization might block breached passwords effectively yet still store fast, unsalted hashes—leaving offline risk high. Or it might run high-cost Argon2id while leaving the login endpoint un-throttled—a different vulnerability.

**Evaluation principle:** tie **each control to its own threat model and target metric**, then examine interactions across layers. Avoid collapsing everything into a single "password strength = 90/100" score.

### 2.1. Policies must be versioned

A policy version can be expressed at configuration level:

```yaml
# Illustrative example — not a recommended production configuration.
policy_id: password-policy-v3
minimum_length: 14
allow_spaces_and_unicode: true
reject_known_compromised: true
composition_rule: none
periodic_rotation_without_evidence: false
password_manager_and_paste: allowed
hash_scheme: argon2id
hash_profile: benchmarked-profile-2026
login_anti_abuse_profile: adaptive-v2
```

Values in this example are **strictly for analysis**, not thresholds prescribed for every app. When comparing outcomes, track which **policy version** each cohort experienced and whether KDF, UX, or rate limiting changed simultaneously.

If multiple changes launch together, observational data reflects the **combined bundle's impact**, making it hard to isolate which piece drove the improvement.

## 3. Anchor the threat model before picking KPIs

### 3.1. Four scenarios with different defensive goals

| Threat | What the adversary has | Key controls | Outcomes to observe |
|---|---|---|---|
| **Offline guessing** | Dump of password hashes, salts, and metadata | Hard-to-guess passwords; Argon2id/scrypt/bcrypt/PBKDF2, proper salt/cost | Weak-password rate in new credentials, KDF profile distribution, cost benchmarks |
| **Credential stuffing** | Username/password pairs leaked from other services | Breached-password blocklists, MFA/passkeys, anti-abuse, risk detection | Confirmed unauthorized logins, breached-credential attempts, anti-abuse reactions |
| **Online brute force** | Ability to send many requests to the login API | Rate limiting, throttling, MFA, bot detection | Blocked requests, false-positive lockouts, behavior under load |
| **Phishing or session theft** | Fake links, tricking OTP entry, or stealing bearer tokens | Passkeys/phishing-resistant MFA, step-up, session revocation | Phishing incidents, token revocation lag, strong-auth adoption |

**No single KPI** proves defense against all four categories. Longer passwords do not directly stop a user from typing into a phishing page, and rate limiting cannot stop offline cracking once a dump is stolen.

### 3.2. Distinguishing password derivation from password selection

- **Password policy:** decides whether a proposed new password is accepted.
- **Password KDF:** turns the password into a verifier with meaningful guessing cost if the DB leaks.
- **Salt:** unique per-hash randomness ensuring identical passwords do not yield identical typical KDF outputs.
- **Pepper (if used):** server-side secret managed separately; never replaces salt/KDF.
- **MFA/passkeys:** reduce the chance a password alone suffices to compromise an account.
- **Recovery:** can expose a weak backdoor even when primary login is strong.

Effectiveness must be measured **per defensive layer**, while account risk assessments must inspect the **weakest permitted path**.

## 4. Defining an "effective" policy

An effective policy should achieve these objectives simultaneously:

1. **Reduce highly guessable passwords:** block common/breached passwords and eliminate rules that breed predictable patterns.
2. **Avoid incentivizing password reuse:** enable password managers to generate unique strings per service.
3. **Keep sign-up/change/reset friction reasonable:** provide clear errors and support passphrases and Unicode per policy.
4. **Preserve legitimate login success:** avoid driving up input failures, false lockouts, or recovery tickets beyond acceptable bounds.
5. **Defend at sustainable resource cost:** keep KDFs costly for offline attackers while fitting server CPU/RAM budgets.
6. **Prevent bypass paths:** enforce consistently across admin, helpdesk, mobile, and legacy APIs.
7. **Stay measurable and improvable:** emit sufficient events, versions, cohorts, and telemetry without collecting passwords or secrets.

A management mistake is optimizing a **vanity metric** (e.g., "100% of passwords contain a special character") instead of **outcomes** (fewer guessable passwords and fewer compromised accounts, with acceptable UX).

### 4.1. Pairing primary goals with guardrails

Example hypothesis:

> "Allowing long passphrases, dropping rigid character-class rules, and rejecting known breached passwords will reduce the weak-password rate in new credentials without increasing registration abandonment or recovery errors."

Define at least:

- **Security goal:** rate of new credentials flagged as common/breached against an **independent reference dataset**.
- **UX guardrails:** registration completion rate, attempts needed to pass policy, legitimate login failure rate.
- **Operational guardrails:** KDF verify latency, concurrent RAM, unexpected 429/503 rates, support/recovery volume.
- **Privacy guardrail:** strictly zero passwords, raw hashes, or tokens logged anywhere in the measurement pipeline.

Measuring solely total blocked passwords is misleading: a policy blocking 35% of inputs **may not be better** if parser bugs block strong strings or push users into predictable substitutions.

## 5. KPI matrix: what to measure and what denominator to use

The table below is a design framework, **not a universal benchmark suite**.

| Category | Metric | Suggested numerator / denominator | Interpretation |
|---|---|---|---|
| **Password quality** | New credentials matching breached set in independent check | Evaluated credentials matching / eligible evaluated credentials | Lower is usually better, subject to dataset freshness/coverage |
| **Password quality** | Common passwords blocked at selection | Proposals blocked by blocklist / total password proposals checked | Reflects proposal behavior; not directly the at-risk account rate |
| **Registration** | Completion rate | Completed sign-ups / eligible started sign-ups | Separate password-caused drop-offs from other steps |
| **Change/reset** | Password-setting success | Completed change/reset flows / valid started flows | Track alongside MFA, email, and backend errors |
| **Usability** | Attempts until accepted | Proposals per completed flow; p50/p90 | High retry counts signal confusing UX or policies |
| **Usability** | Recovery support incidence | Accounts needing support / new or active accounts in window | Keep denominator and window fixed |
| **Login** | Legitimate login success | Successful legitimate logins / identified legitimate attempts | Labeling humans vs. bots is hard; requires reliable ground truth |
| **Anti-abuse** | False-positive challenge/lockout | Legitimate users falsely blocked / legitimate users attempting sign-in | Never count every 429 as a stopped attack |
| **Incidents** | Confirmed account takeovers | Confirmed incidents / active account-months or user-years | Rare; influenced by detection and reporting coverage |
| **KDF** | p95/p99 verify latency | Distribution of KDF verify duration / valid verification calls | Separate queue wait from native library runtime |
| **KDF** | Peak memory/CPU and saturation | Measured usage per node/pod under load | Account for concurrent KDF operations |
| **Recovery/session** | Revocation effectiveness | Rejected old tokens / test probes using old tokens | Measure at token-consuming APIs, not just DB writes |
| **Data security** | Secret exposure in telemetry | Detected exposure events / inspected telemetry surfaces | Design target is zero secrets in telemetry |

### 5.1. Always specify four elements

Every KPI needs:

1. **Population:** which accounts/flows are eligible?
2. **Numerator:** what event counts, excluding duplicates/retries?
3. **Denominator:** total users, flows, proposals, or events?
4. **Time window:** one day, one week, 30 days post-signup, or multiple months?

For instance, `blocked_password_attempts / signup_starts` can exceed 100% when one user tries multiple passwords. That is valid if defined as **attempts per start**, yet must **never be mislabeled** as "% of users blocked".

### 5.2. Users, flows, and attempts are not interchangeable

- **Account-level:** each account counted once per window.
- **Flow-level:** each started registration/change/reset journey is one unit.
- **Attempt-level:** each proposed password or login attempt; one user can generate many.
- **Request-level:** API requests, including retries, bot traffic, and preflights.
- **Account-time:** exposure time contributed by each account.

Mixing these units distorts conclusions. A new policy might raise proposals while leaving account completion unchanged; depending on the question, those mean very different things.

## 6. Measuring password strength without collecting passwords

### 6.1. Never build a second password store for analytics

Never store candidate passwords in event streams, error reports, logs, A/B platforms, or data warehouses to analyze policy. Even **full unsalted SHA-1/SHA-256 digests of passwords** or **stored password hashes** are sensitive data useful for offline guessing.

A minimized measurement flow can work like:

```text
User proposes password
    -> Auth service evaluates policy in memory
    -> Returns ACCEPT / REJECT / UNKNOWN decision
    -> Emits event containing only:
       policy_id, cohort_id, reason_code,
       coarse_length_bucket, flow_id/pseudonymous unit if strictly needed,
       event_time (coarsened if appropriate)
    -> Never emits password, fast fingerprint, salt/digest, OTP, or token
```

Even when events hold user IDs or fine-grained buckets, enforce **access controls, retention, minimization, and linkability protections**. Swapping passwords for `length_bucket` does not make everything automatically harmless.

### 6.2. How to check breached passwords

Options include:

- **Internal blocklist:** local matching without sending candidates externally.
- **Hash-prefix range lookup:** compute lookup digest inside a trusted boundary, send only a short prefix per vetted protocol, match suffixes locally.
- **Controlled independent evaluation set:** used solely for outcome evaluation without sending raw passwords into BI pipelines.

With range lookups, **never send plaintext passwords or full fast digests** to providers; prefixes still leak partial information and warrant privacy review. When sources are unavailable, distinguish **UNKNOWN** from **NOT_FOUND**.

**Note:** if policy blocks using blocklist X and evaluates "post-policy weakness" using that same blocklist X, the gated cohort reads zero by definition. That measures **compliance with rule X**, not real-world **guessing resistance**. Evaluate against a carefully governed separate reference set instead of grading with the answer key.

### 6.3. Long passwords do not automatically mean high entropy

`12345678901234567890` is 20 characters long yet trivial to guess. A long sentence with common structure can also sit in cracking dictionaries. Evaluation should consider:

- Passwords known to appear in breach datasets.
- Common strings and predictable sequential/repeating patterns.
- Cross-service password reuse (hard to measure directly without violating privacy).
- Support for password managers generating independent random passwords per account.

**True entropy of human-chosen passwords cannot be deduced solely from length or character classes.** Estimator strength scores should be interpreted within their model limits, not as proven bits of security.

### 6.4. Never treat total blocked passwords as the final verdict

A policy might block 35% of proposals by forbidding spaces and Unicode, rejecting many strong passphrases. A high block rate here is an **investigation trigger**, not success.

Use clear reason codes:

```text
TOO_SHORT
KNOWN_COMPROMISED
COMMON_OR_PREDICTABLE
TOO_LONG_FOR_SUPPORTED_PROFILE
UNSUPPORTED_INPUT_ENCODING
RATE_LIMITED
LOOKUP_UNAVAILABLE
ACCEPTED
```

Never place the **rejected password value** inside reason codes or telemetry messages.

## 7. Evaluating password selection policies: what to prioritize

### 7.1. Length and passphrases

Policies should support passwords long enough for the risk model, permitting multi-word strings and reasonable characters. Evaluate:

- User completion rate when setting passwords.
- Ability to use passphrases, spaces, and Unicode under clear rules.
- Rejections triggered by byte/character limits.
- Compatibility across legacy clients, password managers, and change APIs.
- Backend ability to store/verify the **full input** without silent truncation.

**Do not copy illustrative thresholds from this document directly as product standards.** Minimums and maximums must match organizational mandates, usability constraints, and password KDF deployments.

### 7.2. Character-complexity rules

Mandatory rules like "1 uppercase + 1 digit + 1 special character" look neat on dashboards yet push users toward predictable habits like capitalizing the first letter and appending digits/symbols at the end. Evaluate by **resistance to guessing**, not regex pass rates.

There is no general security reason to block password-manager pasting or reject valid characters merely because an old parser fails. Where legacy systems impose temporary constraints, document them and plan retirement.

### 7.3. Periodic rotation

Forcing password changes at fixed intervals pushes users to increment trailing numbers or pick guessable variations. Instead of treating **90-day rotation compliance** as a security KPI, ask:

- Is there **evidence of credential exposure or suspected intrusion**?
- Are users holding breached passwords?
- Did an event require revoking sessions/refresh tokens?
- Is rotation inflating helpdesk volume, password reuse, or account lockouts?

Event- or mandate-driven changes can be necessary, yet a dashboard showing frequent password changes **does not by itself prove** accounts are safer.

### 7.4. Password managers and input UX

Policies friendly to password managers foster long, random, site-unique credentials. Track autofill/paste usability through **UX testing and minimal telemetry**, without inspecting or analyzing filled password values.

Avoid keylogging, clipboard snooping, or session replay recording on password fields. Test sign-up, login, and reset screens across major password managers and assistive technologies.

## 8. User experience: measuring friction at the right point

### 8.1. Funnel of a password-setting flow

```mermaid
flowchart TD
    A["User starts sign-up/password change"]
    B["Enters candidate password"]
    C["Check policy + breached list"]
    D{"Passes policy?"}
    E["Show specific guidance without leaking secret"]
    F["Compute KDF hash with fresh salt"]
    G["Update credential/finish remaining steps"]
    H["Sign-up/change completed"]
    I["Abandoned or needs support"]
    A --> B --> C --> D
    D -- "No" --> E --> B
    D -- "Yes" --> F --> G --> H
    B --> I
    E --> I
    G --> I
```

Measurement points should capture:

- Flow start.
- Policy check verdict (status code only, no password).
- Number of retries to satisfy password rules.
- KDF/DB update success vs. failure.
- Flow completion.
- Returns via recovery/support within the observation window.

If completion drops, determine whether the cause is **password rules, email verification, CAPTCHA, MFA, backend errors, or UI friction**—never blame every drop-off on password policy.

### 8.2. User cohort breakdowns

Policies affect user segments differently:

- Mobile vs. desktop users.
- Password-manager users vs. manual typists.
- Users across different languages, scripts, and input methods.
- Users relying on accessibility tools.
- Cohorts on older devices or inconsistent frontends.
- Enterprise, privileged, and consumer accounts.

Segment only with **necessary, authorized data**, avoiding inferring sensitive attributes from passwords. For small cohorts, assess re-identification risks before publishing dashboards broadly.

### 8.3. Separating genuine user errors from bots

High failure counts on a login API often stem from credential stuffing rather than forgetful users. Using raw `failure_count / all_requests` lets bot volume skew UX conclusions.

Combine controlled test labels, authenticated flow behavior, anti-abuse signals, and cohorts to estimate **legitimate login volume**. Report uncertainty explicitly rather than pretending every request carries a perfect label.

## 9. Measuring brute-force and credential-stuffing defenses

### 9.1. Distinguishing control activity from outcomes

"10 million requests rate-limited" shows the system handled traffic, **not that it prevented 10 million account takeovers**.

Better measurements include:

- Login requests by source and risk tier, without storing passwords.
- Share of requests challenged/throttled by defined rules.
- Investigated/confirmed account takeover incidents.
- Legitimate users experiencing false-positive lockouts or challenges.
- Detection and response time for abuse campaigns.
- Impact of attack traffic on p95/p99 latency and availability.

When password policy changes, these metrics are also shifted by **MFA, passkey adoption, bot waves, and detection updates**. Avoid attributing all movement to one password regex.

### 9.2. Lockout can also be abused

Locking accounts after N failures reduces online guessing while letting attackers **intentionally lock out victim accounts**. Evaluate:

- Legitimate users falsely locked out.
- Recovery times and support tickets.
- Ease with which strangers can lock accounts knowing only identifiers.
- Impact on users sharing IPs/NATs.
- Differences between hard lockouts and adaptive throttling/challenges.

Good policy balances **guessing resistance** against **availability for real users**.

### 9.3. Never reveal account existence in errors

Login failure metrics can skew if endpoints return fast for missing identifiers and run costly KDFs for existing ones—which also creates a **user enumeration** channel. Use consistent messaging, evaluate dummy hashes, and monitor timing per threat model; note that dummy KDFs still consume resources and need concurrency bounds.

## 10. Evaluating password hashing policy operationally

### 10.1. Separating "expensive for attackers" from "expensive for servers"

Password KDFs make offline guessing resource-intensive. Yet every legitimate or bogus login also costs server CPU/RAM. Before raising work factors, benchmark and measure under realistic load.

| KDF | Parameters to monitor | Primary operational risks |
|---|---|---|
| **Argon2id** | Memory cost, time cost, parallelism, version | Concurrent RAM, memory bandwidth, CPU, and timeouts |
| **scrypt** | N, r, p, and API `maxmem` bounds | Concurrent RAM, CPU, memory allocation |
| **bcrypt** | Cost/variant, input byte limit | CPU, latency, and legacy hash migration |
| **PBKDF2** | PRF/HMAC, iterations, derived-key length | CPU and latency scaling with iteration count |

Never compare cost numbers across algorithms as if they shared units: **Argon2id m=65536 KiB** cannot be compared directly to **bcrypt cost=12** numerically.

### 10.2. Hypothetical memory budget example

Suppose one Argon2id run uses **64 MiB** of configured memory cost and one process permits **8 concurrent calls**:

```text
Nominal algorithmic memory cost:
64 MiB/verify × 8 concurrent verifications = 512 MiB/process

Across 4 similar processes:
512 MiB/process × 4 processes = 2048 MiB ~= 2 GiB
```

This covers **estimated algorithmic working memory only**, excluding runtime, stacks, buffers, native overhead, caches, other workloads, and pod/host caps—nor does it reflect CPU or memory-bandwidth contention.

When evaluating work-factor policies, collect:

1. KDF p50/p95/p99 latency by profile and operation type.
2. Successful completion throughput and timeouts across load tiers.
3. Peak RSS/memory, OOMs, CPU saturation, and queue depth.
4. Total concurrent KDFs **per host/pod**, not just per process.
5. Secondary work: registration, change/reset, dummy verifies, post-login rehashes.
6. Behavior when clients disconnect while native KDF tasks keep running.

**Never drop work factors down to fast hashes** during overload. Revisit capacity planning, KDF concurrency bounds, backpressure, anti-abuse, and benchmarked configs.

### 10.3. Legacy hash migration affects metrics

While raising costs or migrating from bcrypt/PBKDF2 to Argon2id, multiple profiles coexist. Login p95 can shift due to profile mix, load, or migration—**not necessarily because of password-selection rules**.

Break out separately:

- Verification time on **legacy hashes**.
- Verification time on **current hashes**.
- Post-verification rehash duration.
- Share of credentials remaining on weak/old profiles.
- Rollback readiness if older software must still read newly written hashes.

When verifying old hashes, use the **stored salt/cost**. Generate a **fresh random salt** under current policy only when computing a new hash. Never mutate cost mid-verification and blame a mismatch.

### 10.4. Limits on measuring offline guessing resistance

You cannot directly measure "exact hours an attacker needs to crack every password" without knowing users' passwords, attacker wordlists, hardware, and strategies. Cost tests on authorized hardware yield **model-dependent estimates**, not universal guarantees.

Track proxy indicators instead: KDF profiles, costs, salt lengths, versions, breached-password match rates in evaluation sets, and passphrase support. Never treat a single entropy score or average length as comprehensive proof.

## 11. Account takeover is a key outcome but hard to use alone

### 11.1. Rare events and incomplete observation

Account takeovers are relatively rare compared to login volume, and many go undetected or surface late. In small cohorts or short windows, **zero observed incidents** does not prove absolute security.

Confounding factors include:

- Fraud teams updating rules and detecting more incidents.
- Major credential-stuffing campaigns hitting one group during a test week.
- Differences in new/old user mix or geographic risk.
- Shifts in MFA, passkeys, recovery emails, or reporting visibility.
- Incidents confirmed only weeks later.
- Accounts compromised repeatedly or with differing exposure periods.

### 11.2. Account-months denominators

For time-based incident rates:

```text
ATO rate =
  confirmed account takeovers in period
  --------------------------------------
  total active at-risk account-months in period
```

To report per 10,000 account-months, multiply the rate by 10,000. **Never swap "end-of-month active accounts" for "account-months" without stating it explicitly.**

Policies enforced at password creation may take months to show measurable effect. Record **other concurrent policy changes** throughout that period so causes are not misattributed.

### 11.3. Never measure using real credentials

Evaluating offline resistance **never permits** harvesting or recovering real user passwords to run cracking tests. Use synthetic accounts, dummy passwords, authorized samples, and system/cost benchmarks for engineering research. Never create a new secret dataset merely to "score strength".

## 12. Designing safe, interpretable policy experiments

### 12.1. Write concrete hypotheses

Example:

> "Replacing mandatory character-class rules with passphrase support, password manager encouragement, and blocklist checks will reduce the rate of new credentials matching an independent breached reference set, while keeping completion rate and first-login success within guardrails."

Pre-register **primary metrics** before inspecting data; cherry-picking the best-looking metric afterward invites bias.

### 12.2. Choosing comparison groups without weakening security

Valid approaches:

- **Canary rollout:** deploy to a small group, verify guardrails, then expand gradually.
- **A/B test where both variants meet minimum security baselines:** never turn off mandatory controls solely to manufacture a control group.
- **Controlled before–after:** when group splitting is infeasible, timestamp rollouts and concurrent shifts.
- **Policy-version cohorts:** compare users registered under different policies, adjusting for time/device/risk.
- **Shadow evaluation inside a trusted boundary:** evaluate a candidate policy in memory during the same request **without storing passwords**, logging only aggregate verdicts without altering official decisions.

If a shadow rule detects a known breached password that the live policy permits, consider the duty to protect users: **never leave an obviously weak path open merely to prolong an experiment**.

### 12.3. Stable assignment and change control

- Randomize or assign cohorts cleanly by **account/flow** so users do not hit conflicting policies on retries.
- Lock eligible populations before observing outcomes.
- Log `policy_id`, `variant`, `assigned_at`, and `exposure_at` separately when they differ.
- Check baseline balance across devices, products, and risk tiers without collecting extra sensitive data just for balancing.
- Avoid changing UX, CAPTCHA, KDF cost, and rate limits simultaneously when isolating a single rule.
- Define observation durations and stop/guardrail conditions prior to launch.
- Avoid generalizing metrics from **completers only** to everyone who started the flow.

### 12.4. Common statistical pitfalls

- **Selection bias:** users who abandon sign-up have no final password and drop out of quality metrics.
- **Survivorship bias:** looking solely at accounts still active after 30 days.
- **Confounding:** one cohort happens to have more password-manager users or fewer bots.
- **Multiple comparisons:** testing dozens of KPIs and reporting only favorable ones.
- **Low base-rate:** because ATOs are rare, a few incidents swing percentages wildly.
- **Novelty effect:** users reacting temporarily to UI updates differently than long-term behavior.
- **Delayed outcomes:** resets, recoveries, or takeovers appearing after the experiment closes.
- **Interference:** one person owning multiple accounts/devices sees both policies.

Dashboards cannot automatically eliminate these biases. Analysts and security engineers must examine **causes alongside numbers**.

## 13. Hypothetical data example: choosing between two policies

Suppose a product team evaluates two options **both meeting approved minimum security standards**:

- **A – current:** requires multiple character classes and a basic blocklist.
- **B – candidate:** improves passphrase and password-manager support, removes unproven character-class constraints, and broadens the blocklist within privacy boundaries.

In a hypothetical trial, each arm has **20,000 eligible exposed sign-up flows**. Users count **once** per primary flow; total API requests are not the denominator.

| Metric (hypothetical data) | Group A | Group B |
|---|---:|---:|
| Eligible sign-up flows | 20,000 | 20,000 |
| Completed sign-ups | 16,000 | 17,200 |
| Completion rate | 80.0% | 86.0% |
| Completed credentials checked against **independent reference set** | 16,000 | 17,200 |
| Credentials matching reference set | 400 | 86 |
| Match rate among evaluated credentials | 2.50% | 0.50% |
| Password-related support requests within 30 days | 160 | 155 |
| Support incidence / completed accounts | 1.00% | ~0.90% |

**Calculations:**

```text
Completion(A) = 16,000 / 20,000 = 80%
Completion(B) = 17,200 / 20,000 = 86%
Difference = +6 percentage points

Breach-match(A) = 400 / 16,000 = 2.5%
Breach-match(B) = 86 / 17,200 = 0.5%
Difference = -2.0 percentage points

Support(A) = 160 / 16,000 = 1.0%
Support(B) = 155 / 17,200 ≈ 0.901%
```

### 13.1. What can be concluded?

In this hypothetical sample, B shows **higher completion** and **fewer reference-set matches** among completers. Absolute support cases are nearly identical, with a slightly lower rate per completed account.

From these tables alone, you **cannot** claim:

- B cut account takeovers by 80% or any exact percentage.
- Every password accepted by B is strong.
- Improvement came solely from dropping character rules, since B also altered the blocklist and UX.
- B's support rate improved with statistical significance.
- Abandoners in B would have chosen better passwords.
- Results automatically generalize to MFA accounts, older mobile devices, international users, or longer horizons.

### 13.2. Questions to ask before wider rollout

1. How is the reference set updated, and is it truly independent of B's blocklist?
2. Did both arms share comparable password-manager usage and device distributions?
3. Was a 30-day support window long enough for all user cohorts?
4. Are there Unicode, autofill, or password-reset bugs missing from sign-up data?
5. Do KDF p95/p99 and memory peaks stay within guardrails?
6. Do login success and account recovery differ between the two groups?
7. Do confidence intervals/hypothesis tests align with the study design and multiple-metric count?

**Appropriate conclusion:** hypothetical results are an encouraging signal to consider staged expansion, **not absolute proof** that all risks fell.

## 14. Illustrative SQL: computing KPIs with accurate denominators

Assume a **data-minimized** analytics table recording **one row per policy-assigned flow**. Flags `completed`, `reference_evaluated`, and `reference_breached_match` are emitted by a trusted system **without storing passwords or raw hashes**.

```sql
-- Illustrative PostgreSQL. Do not run directly on a production database.
-- Each row represents ONE policy-exposed flow.
-- Outcome flags are data-minimized and access-controlled.
SELECT
    policy_variant,
    COUNT(*) AS exposed_flows,
    COUNT(*) FILTER (WHERE completed) AS completed_flows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE completed)
        / NULLIF(COUNT(*), 0),
        2
    ) AS completion_pct,
    COUNT(*) FILTER (
        WHERE completed AND reference_evaluated
    ) AS evaluated_credentials,
    COUNT(*) FILTER (
        WHERE completed AND reference_evaluated
              AND reference_breached_match
    ) AS breached_matches,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE completed AND reference_evaluated
                  AND reference_breached_match
        )
        / NULLIF(COUNT(*) FILTER (
            WHERE completed AND reference_evaluated
        ), 0),
        2
    ) AS breached_match_pct
FROM password_policy_flow_metrics
WHERE exposed_at >= :start_time
  AND exposed_at < :end_time
  AND eligible_at_assignment = TRUE
GROUP BY policy_variant
ORDER BY policy_variant;
```

### 14.1. Data that must never enter this table

**Never store** `password`, `new_password`, `SHA1(password)`, `password_hash`, salts/digests, OTPs, reset tokens, session tokens, or full form payloads in this analytics table.

When joining across events, use pseudonymous IDs with strict access controls and retention, keeping only the flags and reason categories required for evaluation. Assess re-identification risk on small groups.

### 14.2. Count flows, not retries

If a user tries 5 passwords inside one flow, the table keeps **one exposure row**, while attempt counts can live in separate aggregated events. If ingesting raw events, deduplicate by event/flow ID before computing completion rates.

When comparing support over **30 days post-completion**, include only accounts observed for the full 30 days or apply survival/time-to-event analysis—never count someone who signed up yesterday as having zero 30-day support tickets.

## 15. Illustrative Python: rates, differences, and confidence intervals

The code below processes **hypothetical count data only**, reading or creating zero passwords. Individual confidence intervals convey **sampling uncertainty**, yet cannot cure selection bias, confounding, or measurement flaws.

```python
from math import sqrt

def rate(numerator: int, denominator: int) -> float:
    if not (0 <= numerator <= denominator) or denominator == 0:
        raise ValueError("Invalid counts")
    return numerator / denominator

def wilson_95(successes: int, trials: int):
    """Approximate 95% Wilson score interval for a binomial proportion."""
    p = rate(successes, trials)
    z = 1.96
    z2 = z * z
    den = 1 + z2 / trials
    center = (p + z2 / (2 * trials)) / den
    half = (
        z * sqrt(p * (1 - p) / trials + z2 / (4 * trials * trials))
        / den
    )
    return max(0.0, center - half), min(1.0, center + half)

control = {
    "exposed": 20_000,
    "completed": 16_000,
    "evaluated": 16_000,
    "breached_matches": 400,
    "support_cases": 160,
}
variant = {
    "exposed": 20_000,
    "completed": 17_200,
    "evaluated": 17_200,
    "breached_matches": 86,
    "support_cases": 155,
}

for name, group in [("A", control), ("B", variant)]:
    completion = rate(group["completed"], group["exposed"])
    breached = rate(
        group["breached_matches"], group["evaluated"]
    )
    support = rate(group["support_cases"], group["completed"])
    print(name, {
        "completion_pct": round(100 * completion, 2),
        "breached_match_pct": round(100 * breached, 2),
        "support_pct": round(100 * support, 2),
        "completion_wilson_95": wilson_95(
            group["completed"], group["exposed"]
        ),
        "breached_wilson_95": wilson_95(
            group["breached_matches"], group["evaluated"]
        ),
    })

completion_difference_pp = 100 * (
    rate(variant["completed"], variant["exposed"])
    - rate(control["completed"], control["exposed"])
)
match_difference_pp = 100 * (
    rate(variant["breached_matches"], variant["evaluated"])
    - rate(control["breached_matches"], control["evaluated"])
)
print("Completion difference (pp):", completion_difference_pp)
print("Breach-match difference (pp):", match_difference_pp)
```

### 15.1. Code limitations

- Wilson intervals assume **independent Bernoulli trials**, not clustering, retries, seasonality, or multi-account correlation.
- Never inspect whether two separate intervals overlap as a **complete test of the difference**.
- When assignment is by organization or users hold multiple accounts, use **cluster-aware** statistical methods.
- Breached-match rate here covers only **completed and evaluated** credentials, not an unbiased estimate across everyone who started.
- Pre-register targets/guardrails and analysis plans rather than shifting windows until numbers look favorable.

**These numbers and snippets exist solely to teach measurement**, not as empirical proof of any real-world policy.

## 16. From metrics to rollout, rollback, and iteration decisions

### 16.1. Set decision thresholds before deployment

For example, a team can specify:

- Target: reduce independent blocklist match rates among new credentials.
- UX guardrails: completion does not fall below agreed floor; lockout and support rates do not rise significantly.
- Operational guardrails: p95/p99 KDF, peak memory, CPU saturation, and login errors remain within budget.
- Security guardrails: outages never silently coerce breached passwords into `NOT_FOUND`; never waive MFA/reauth.
- Privacy guardrails: zero passwords/raw hashes/secrets in telemetry or unapproved egress.

No **fixed percentage thresholds** fit every organization. Thresholds depend on scale, risk appetite, support cost, and incident capacity.

### 16.2. Canaries and feature flags

```mermaid
flowchart TD
    A["Define threat model and hypothesis"]
    B["Pre-register KPIs/guardrails, prepare safe telemetry"]
    C["Pilot on small cohort with recovery support"]
    D["Measure security + UX + KDF"]
    E{"Guardrails hold and improvement signals appear?"}
    F["Investigate/roll back safely"]
    G["Expand cohort progressively"]
    H["Monitor 30/60/90 days by segment"]
    I["Maintain, tune, or replace policy"]
    A --> B --> C --> D --> E
    E -- "No" --> F --> B
    E -- "Yes" --> G --> H --> I
```

Feature flags must cover **server-side enforcement**, not just UI hints. If web registration uses one policy while a mobile API uses another, neither experiment data nor security holds.

### 16.3. Rollbacks must not weaken stored data

If a new policy writes Argon2id hashes at a stronger profile, rolling back UI or password rules **must not revert existing stored hashes to older schemes**. Post-rollback verifiers must keep reading newly written hashes, or legitimate users will be locked out.

Maintain canary compatibility, versioned hash formats, and rollback plans. **Never fall back to weak MD5/SHA-1** or accept old passwords insecurely just to rescue login rates.

### 16.4. Diagnose bad metrics by root cause

- **Completion drops, high `TOO_SHORT`:** review UX copy, length rules, and password-manager support.
- **High `LOOKUP_UNAVAILABLE`:** improve availability/caching/snapshots for breach screening and distinguish `UNKNOWN`.
- **KDF p99 spikes, OOMs:** check concurrency, memory budgets, and hash profiles without blindly weakening security.
- **False-positive lockouts rise:** tune multi-dimensional rate limits, challenges, and recovery paths.
- **ATOs rise:** inspect credential stuffing, recovery, MFA, and sessions—do not blame password length automatically.
- **Support spikes after rotation mandates:** examine locked accounts, behavioral shifts, and affected cohorts.

## 17. Practical scenario: "Stronger passwords" yet rising incidents

A hypothetical company rolls out a new policy:

- Raises minimum length and requires uppercase/digits/special characters.
- Forces password rotation on a short schedule.
- Disables paste on the password-change form.
- Raises bcrypt cost without increasing CPU budget.
- Still permits email-only password resets without extra verification on sensitive accounts.
- Post-rollout, a dashboard celebrates "99.8% of new passwords pass complexity rules".

**However**, login failures climb, support tickets spike, and the KDF pool frequently saturates. Users report writing passwords on sticky notes or choosing sequential digits.

### 17.1. Why do complexity metrics mislead?

High rule pass rates often reflect only **forced compliance**. They reveal nothing about guessability, prior exposure, reuse, or phishing resistance.

Disabling paste blocks password managers; frequent rotation encourages predictable suffixes. Meanwhile, unbudgeted bcrypt cost spikes server latency, failing logins **even for correct passwords** under load.

A weak email recovery path remains exploitable, so cosmetic password complexity does not close the primary attack vector.

### 17.2. Redesigning evaluation

1. Separate password-policy rejections, KDF/resource errors, MFA/recovery failures, and bot traffic.
2. Check breached-password sets **inside a trusted boundary**, emitting aggregated metrics without logging passwords.
3. Measure completion, password-setting attempts, legitimate login success, support load, and false-positive lockouts.
4. Measure KDF latency/memory by profile and concurrency to build proper capacity plans.
5. Pilot policies better supporting passphrases/password managers alongside stronger denylists, **without lowering baseline security**.
6. Harden recovery, MFA/passkeys, and session revocation, tracking account takeovers over time.
7. Roll out in stages, monitor guardrails, and retain hash-compatible rollback readiness.

**Scenario takeaway:** the best policy is not the one with the **most rules**. It is the one reducing guessing and compromise risk with controllable cost and side effects, measured through meaningful metrics.

## 18. Common misconceptions

| Misconception | Accurate view |
|---|---|
| "High complexity-rule pass rate means a great policy" | Measures rule compliance only; does not prove passwords are unguessable |
| "Long passwords mean high entropy" | Long strings can still be common or predictable |
| "Blocking more passwords is always better" | May block strong passphrases and drive abandonment |
| "Frequent forced rotation guarantees safety" | Encourages predictable variations; tie changes to incidents and mandates |
| "Password managers/pasting weaken security" | They enable long, unique credentials per service |
| "`NOT_FOUND` in a breached corpus means never leaked" | Datasets have coverage/freshness limits; `UNKNOWN` is a distinct state |
| "Strength measurement requires logging passwords" | Telemetry should keep minimal verdicts/metadata, never secrets |
| "High-cost Argon2id fixes weak passwords" | KDF raises offline cracking cost; common passwords stay risky |
| "Rate-limiting N requests prevents N takeovers" | Blocked request volume does not equal prevented incidents |
| "All login failures are UX problems" | Bots/credential stuffing often dominate failure counts |
| "Zero ATOs in a one-week test proves safety" | Incidents are rare and delayed; requires time and statistical power |
| "Higher completion equals better security" | Security outcomes and guardrails must be checked together |
| "Any A/B test between policies proves causality" | Needs proper randomization, isolated changes, sample size, and bias checks |
| "Completers represent everyone who started" | Selection bias: abandoners have no final password |
| "Policy rollback means downgrading new hashes to old hashes" | Rollback must keep verifiers compatible without weakening stored credentials |
| "MFA replaces all password-policy controls" | MFA adds defense in depth but does not replace KDFs, recovery, or session hygiene |

## 19. Policy evaluation implementation checklist

### 19.1. Pre-experiment checklist

- [ ] Defined threat model: offline guessing, online brute force, credential stuffing, phishing, and recovery.
- [ ] Separated password selection policy, KDF policy, and login/session policy.
- [ ] Reliable `policy_id`, cohort assignment, and exposure timestamps exist.
- [ ] Every KPI specifies population, numerator, denominator, and time window.
- [ ] **One or a few primary outcomes pre-registered**, not selected post-hoc.
- [ ] Guardrails set for security, UX, KDF resources, privacy, and recovery.
- [ ] All test variants meet minimum security baselines; mandatory controls never disabled for control arms.
- [ ] Aligned blocklist freshness criteria and `LOOKUP_UNAVAILABLE` handling.
- [ ] Zero plaintext passwords, full hashes/digests, OTPs, session tokens, or reset tokens in telemetry.
- [ ] Tested journeys across password managers, autofill, paste, Unicode, and assistive devices.
- [ ] Separated flow-level, account-level, and attempt-level units with deduplication.
- [ ] Planned 30/60/90-day follow-up and delayed outcome monitoring.
- [ ] Prepared rollout, rollback, and compatibility across existing KDF profiles.

### 19.2. Operational checklist

- [ ] Purpose-built password KDF with unique random salts and benchmarked costs.
- [ ] Verify old hashes using stored salt/cost; rehash anew with current policy salt/cost.
- [ ] Bounded KDF concurrency, finite queues, backpressure, and memory budgets.
- [ ] Credential stuffing and rate-limit defenses without uncontrolled lockout DoS.
- [ ] Protected recovery, MFA/passkeys, and risk-based session revocation.
- [ ] Report confirmed account takeovers over proper account-time denominators, disclosing missing data.
- [ ] Analyze by necessary segments while protecting small-group privacy.
- [ ] Review security outcomes, UX guardrails, and infra together—never a single strength score.
- [ ] Dashboards distinguish policy rejections, KDF errors, DB outages, rate limits, and user abandonment.
- [ ] End-to-end tests use synthetic accounts/passwords without collecting real credentials.
- [ ] Rule updates carry hypotheses, owners, and evidence-backed decisions.

## 20. Self-check questions

1. Why can a policy requiring uppercase, digits, and special characters achieve a high "rule pass rate" while still providing weak protection?
2. Distinguish the three layers: password selection policy, password KDF, and login/session policy.
3. Which metrics fit offline guessing risk better, and which fit credential stuffing?
4. Why must passwords, `SHA-1(password)`, or raw password hashes never be logged for analytics?
5. If a user proposes three passwords within one flow, what are the numerator and denominator for completion rate?
6. Why is a high blocked-password rate not automatically a security win?
7. Why evaluate blocklists using an independent reference dataset rather than solely the active blocking list?
8. What can make a 20-character password still easy to guess?
9. What causes other than password policy can drive a spike in login failures?
10. Why must password managers, pasting, and long passphrases be tested during rollouts?
11. What operational risks arise when many Argon2id or scrypt calls run concurrently at high KDF cost?
12. With 8 concurrent KDFs using 64 MiB each, what is the estimated algorithmic memory cost?
13. Why is account takeover an essential outcome yet hard to judge from a short experiment?
14. When should account-months serve as the denominator instead of request counts?
15. In the hypothetical example, by how many percentage points did Group B's completion exceed Group A's?
16. Why does a drop in absolute support cases not automatically prove a meaningful drop in support rate?
17. How does selection bias arise when evaluating only passwords of users who finished registration?
18. In A/B testing, why maintain stable assignments, track concurrent changes, and predefine guardrails?
19. Why must a policy rollback never leave verifiers unable to read newly written hashes?
20. Beyond "passwords match a regex", when can a policy actually be considered effective?

**Key takeaway:** **Evaluating password policy effectiveness means measuring real-world impact, not grading form complexity.** Measure guessable/exposed password rates, user experience, account takeovers, false positives, and operational costs using explicit denominators and time windows. Keep password secrets out of analytics; support passphrases/password managers and proper blocklists; continue using Argon2id, bcrypt, scrypt, or PBKDF2 with proper salts/work factors; and evaluate anti-abuse, MFA, recovery, and sessions together. An effective policy must **demonstrate risk reduction without unacceptable side effects**.