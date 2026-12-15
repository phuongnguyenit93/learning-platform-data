# MFA challenge rate

## 1. What does this metric tell us?

**MFA challenge rate** is the proportion of authentication transactions in an observed set that are issued a new multi-factor verification challenge. In IAM observability, this metric helps reveal how often users actually encounter an MFA step, the impact of access policies, and changes in the sign-in experience.

For example, an application has 10,000 login transactions eligible for MFA evaluation in one hour; 5,800 transactions receive a new challenge. If each transaction has at most one logical challenge within this scope, the challenge rate is 58%.

That number alone does not answer the following questions:

- How many users completed MFA successfully?
- Did transactions that needed MFA actually receive challenges completely?
- Did the policy miss cases that should have required MFA?
- Which authentication method did the challenge use, and what assurance level did it provide?

Thus, MFA challenge rate is a metric of authentication flow behavior. It does not by itself prove the system is more secure or less secure. A high rate may stem from stricter policies, or from session loss forcing users to be prompted repeatedly. A low rate may reflect valid reuse of MFA evidence, or a misconfiguration that bypasses verification.

## 2. Defining the observed set before calculating

No single denominator fits every system. Dashboards must explicitly state whether they measure sign-in, step-up for sensitive actions, or another transaction type.

In this lesson, we use a convention for a **user sign-in flow**:

> An observable eligible transaction is a transaction that has reached the MFA policy decision point, has sufficient context for evaluation, and falls within the scope the organization intends to track.

This decision point does not always sit after a password. Federated or passwordless flows may supply context differently. What needs to remain stable is the meaning of the decision event, not a fixed screen order.

Under this convention:

| Component | Measurement convention |
| --- | --- |
| Counting unit | Logical authentication transaction, not HTTP requests |
| Denominator | User transactions that reached the MFA evaluation point within the chosen scope |
| Numerator | Transactions in that set issued a new MFA challenge |
| Time interval | By transaction cohort or clearly described operational window |
| Exclusions | Health checks, workload identities, routine token refreshes, and transactions not reaching the evaluation point |
| Separate flows | Step-up for sensitive actions measured separately, not arbitrarily summed into sign-in |

A request that fails password entry before reaching the evaluation point does not belong in this denominator. If operations also needs to measure the challenge rate over **all login attempts**, an additional metric with its own name and denominator can be created. The two ratios answer different questions and should not be placed side by side as if they shared the same definition.

Workload identities typically use certificates, tokens, or machine-to-machine authentication mechanisms. Mixing that traffic into the human MFA denominator can sharply depress the rate even when human MFA behavior has not changed.

## 3. Formulas and companion metrics

Let:

- `E`: number of observable eligible transactions.
- `R`: number of transactions with a decision requiring a new MFA challenge.
- `I`: number of transactions actually issued a new MFA challenge.
- `S`: number of transactions completing the challenge successfully within the defined cohort.

When each transaction in scope has only one new logical challenge:

```text
MFA challenge rate (%) = I / E × 100

New-MFA requirement rate (%) = R / E × 100

Challenge issuance coverage (%) = I / R × 100

MFA completion rate (%) = S / I × 100
```

These ratios do not substitute for one another:

| Metric | Question answered |
| --- | --- |
| Challenge rate | How many eligible transactions actually received a new challenge? |
| Requirement rate | For how many transactions did policy require a new challenge? |
| Issuance coverage | How many transactions needing a new challenge were issued one? |
| Completion rate | How many challenged transactions completed verification? |

If `R` is high while `I` is low, inspect the challenge issuance path: orchestrator, authentication provider, queues, or result-delivery errors. Monitoring only `I / E` can mask this gap.

If `I / E` is steady while `S / I` drops, the problem may lie in completion: failing authentication methods, users not receiving prompts, entering wrong codes, or abandoning the flow.

When the denominator equals 0, the ratio is undefined. Dashboards should display `N/A` or a missing-data state rather than interpreting it as a meaningful 0%.

## 4. Logical challenges vs. method attempts

A logical challenge is a single verification requirement serving a specific access decision. It can involve multiple technical operations:

```text
One login transaction
  → requires logical MFA A
  → sends verification notification
  → user requests resend
  → switches to fallback method
  → verifies successfully
```

If resending a notification and switching methods still serve logical MFA A, the transaction-level numerator increments only once. Notification sends or method attempts may increment multiple times, but belong to separate metrics.

If HTTP requests to the provider are used as the numerator, retries can push the challenge rate above 100%. That is no longer the ratio of challenged transactions. To measure operational load, name it explicitly—such as `MFA delivery attempts per transaction`—and recognize it as an average attempt count.

A transaction may also genuinely require multiple independent challenges. In that case, choose one of two approaches:

1. Keep the transaction unit: count transactions receiving **at least one** new challenge.
2. Switch to an assurance-decision unit: each decision point has its own identifier and at most one logical challenge is counted.

Do not use a per-transaction challenge formula while ignoring the possibility of multiple challenges within the same transaction.

### Deduplication at the event source

The `challenge_issued` event needs uniqueness rules and deduplication. An illustrative design uses a logical key:

```text
authentication_transaction_id + assurance_decision_id
```

Here, the transaction ID links the authentication flow, while the decision ID distinguishes separate assurance decisions. Retries processing the same decision must not generate extra records counted in the numerator.

Place the `issued` recording point where the system confirms the logical challenge was created or accepted by the provider per the integration contract. Sending a command that times out is not enough to know whether the challenge exists; reconcile using identifiers and integration idempotency rules.

`Issued` also does not mean the user saw the prompt on their device. Device delivery and user interaction should be tracked separately if the system has that data.

## 5. Sessions, SSO, and existing MFA evidence

Not every transaction without a new challenge lacks MFA protection.

For instance, a user has already verified MFA at the identity provider. When accessing the next application via SSO, the application may accept the prior authentication evidence if the issuer, assurance level, freshness, and policy conditions are all valid. This transaction does not create a new challenge yet can still satisfy the application's assurance requirements.

Similarly, an existing session may continue to be accepted within policy limits. The challenge rate metric should not force those session uses to be counted as new challenges.

To explain the rate, the decision point can record distinct outcomes:

| Illustrative policy outcome | Meaning |
| --- | --- |
| `require_new` | New challenge required |
| `reuse_assurance` | Existing MFA evidence accepted as still valid under policy |
| `exempt` | Policy permits exemption in the specific context |
| `deny` | Access denied at the decision point |

This is an illustrative value set, not a mandatory schema across all IAM products. When used for reconciliation, outcomes must be mutually exclusive and cover the exact defined transaction set.

If an organization enables SSO and increases valid reuse of MFA evidence, the challenge rate may drop along with user interruptions. To evaluate the change, inspect evidence reuse rates, authentication freshness per policy, and access outcomes as well.

## 6. Calculation example with a complete cohort

Suppose we track 10,000 eligible login transactions. All transactions in the cohort have reached a policy decision; challenges have reached a terminal state within the observation window.

| Outcome at decision point | Transactions |
| --- | ---: |
| New challenge required | 6,000 |
| Valid MFA evidence reused | 3,500 |
| Exempt by policy | 400 |
| Denied at decision point | 100 |
| Total | 10,000 |

Out of the 6,000 transactions requiring a new challenge, 5,800 were actually issued one. The remaining 200 need analysis by specific cause; one cannot assume all 200 are provider errors.

Outcomes of the 5,800 issued challenges:

| Terminal status | Transactions |
| --- | ---: |
| Succeeded | 5,220 |
| Verification failed | 290 |
| Expired | 174 |
| User cancelled or abandoned, per chosen classification rule | 116 |
| Total | 5,800 |

Corresponding ratios:

```text
Challenge rate       = 5,800 / 10,000 × 100 = 58%
Requirement rate     = 6,000 / 10,000 × 100 = 60%
Issuance coverage    = 5,800 / 6,000 × 100 ≈ 96.67%
Completion rate      = 5,220 / 5,800 × 100 = 90%
```

Operational conclusions have two distinct parts: 58% of transactions encountered a new challenge; within the group needing a new challenge, there was still a 3.33% issuance gap. The 90% completion rate applies only to challenged transactions, not to all transactions needing MFA.

In practice, users closing browsers often do not produce an explicit termination event. Systems need rules defining `abandoned`, `expired`, and `pending`, avoiding assigning one challenge to multiple states simultaneously. Pending challenges should not be classified as failures before the observation window closes.

## 7. Time windows and event latency

Two perspectives are useful, with differing levels of precision.

### Operational tracking with sliding windows

A dashboard can divide the challenge issuance rate over 15 minutes by the rate of transactions reaching the evaluation point in the same 15 minutes. This gives fast feedback, though the two event streams do not necessarily belong to the exact same cohort.

For example, a transaction reaches evaluation at 09:59:59 while its issuance event arrives at 10:00:02. The two events fall into different windows. The discrepancy is noticeable during low traffic, queuing, or rising ingestion latency.

Short-window ratios can occasionally exceed expected bounds even when logical counting rules are correct. Do not cap at 100% and ignore it: check latency, data loss, duplicate counting, and filter consistency.

### Accurate reporting by cohort

To compute a cohort ratio, select transactions by the time they enter the evaluation point, then join issuance events for those exact transactions. For completion rate, continue waiting until transactions finish or hit the published observation timeout.

Reports should include the data cutoff timestamp, the count of still-pending transactions, and how late events are handled. That way, shifts caused by incomplete data are not mistaken for policy changes.

## 8. Metric design and illustrative queries

A set of counters can be structured as follows:

```text
iam_auth_decisions_total{
  flow="signin",
  mfa_decision="require_new|reuse_assurance|exempt|deny"
}

iam_mfa_challenges_issued_total{flow="signin"}

iam_mfa_challenge_outcomes_total{
  flow="signin",
  outcome="success|failed|expired|abandoned"
}
```

The `|` notation above describes possible values. Each actual sample carries a single concrete value, such as `mfa_decision="require_new"`.

Metrics in this example include only user transactions belonging to the agreed eligible set. The decision counter increments once upon a decision outcome; the issuance counter increments once per challenged transaction under deduplication rules. The outcome counter increments only when the challenge reaches a system-defined terminal state.

The following PromQL illustrates challenge rate over a sliding window:

```promql
100 *
sum(rate(iam_mfa_challenges_issued_total{flow="signin"}[15m]))
/
sum(rate(iam_auth_decisions_total{flow="signin"}[15m]))
```

Rate at which policy requires a new challenge:

```promql
100 *
sum(rate(iam_auth_decisions_total{
  flow="signin", mfa_decision="require_new"
}[15m]))
/
sum(rate(iam_auth_decisions_total{flow="signin"}[15m]))
```

These queries illustrate operational measurement and do not replace cohort correlation. When there is no traffic, the presentation layer must handle undefined results as `N/A`. Alerts also need a minimum transaction-volume condition to avoid reacting to a handful of events.

When aggregating across multiple instances or applications, sum numerators and denominators before dividing. Do not take a simple average of percentages: an application with 10 transactions should not have equal weight to an application with 100,000 transactions.

### Choosing bounded analysis dimensions

Commonly useful dimensions include environment, registered application, flow type, policy group, and risk tier. Value sets must be controlled so time-series counts do not grow without bound.

Do not place user ID, email, transaction ID, challenge ID, IP address, or tokens in metric labels. Identifiers needed for reconciliation can live in access-controlled logs or traces; do not log OTP codes, authentication secrets, or token contents. Keep only data needed for investigation and apply appropriate retention limits.

If analyzing by method, distinguish offered, selected, and attempted methods. A challenge with multiple fallback methods cannot be summed across all methods and treated as the number of challenged transactions.

## 9. Reading fluctuations and investigating causes

| Symptom | Hypothesis to check | Cross-check data |
| --- | --- | --- |
| Challenge rate rises after deployment | Policy requires verification more frequently | Requirement rate, policy version, rollout time |
| Challenge rate rises, requirement rate also rises, reuse rate drops | Sessions or authentication evidence no longer accepted as before | Non-reuse reasons, session lifetime changes, SSO context |
| Requirement rate steady while challenge rate drops | Issuance path not fulfilling requirements | Issuance coverage, orchestration errors, latency and integration failures |
| Challenge rate steady while completion rate drops | Difficulty completing verification | Outcomes by method, completion duration, delivery errors |
| Challenge rate rises in one risk tier | Policy reacting to risk context or skewed signals | Risk evaluation outcomes, event types, evaluator version |
| Overall ratio drops while per-app rates stay unchanged | Traffic mix shifted toward apps with fewer challenges | Transaction counts and ratios per application |

A sound investigation sequence starts by confirming the metrics still share the same definition and scope. Next, check data completeness and separate traffic-mix shifts. Only then cross-check policy decisions, issuance, and completion outcomes.

If many consecutive challenge requests appear with few completions, look at resend counts, risk decisions, and user feedback to distinguish integration errors from abusive behavior. Aggregate challenge rate alone cannot determine the root cause.

## 10. Context-aware alerting

Avoid generic goals like “MFA challenge rate must be as high as possible.” Access policy dictates when new verification is needed; observability should confirm that the policy is enforced and users can complete it.

A meaningful alert typically combines:

- Deviation from baseline for the same application, flow type, and time cycle.
- Sufficiently large transaction volume and sustained duration.
- Issuance coverage or completion rate to determine impact.
- Policy, SSO, and session deployment metadata to explain intentional changes.
- Data collection status to distinguish IAM incidents from missing telemetry.

For instance, an application has a steady requirement rate around its normal level, but issuance coverage drops continuously alongside rising challenge-creation errors. This combination is far more actionable than an alert merely stating challenge rate dropped, as it pinpoints policy requirements failing to translate into actual verification steps.

On an IAM dashboard, place challenge rate alongside eligible transaction volume, requirement rate, issuance coverage, completion rate, and completion latency. That set of metrics connects three questions: **what did policy require, what did the system issue, and how did users complete it**.
