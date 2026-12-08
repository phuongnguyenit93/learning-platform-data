# Automated abuse detection

## 1. Objectives and scope

In the **Abuse Controls** chapter of the business logic security module, automated abuse detection is the capability to collect signals, correlate behaviors, and detect usage of functionality contrary to its business intent. A request can be well-formed, use a valid account, and return HTTP 200 yet still contribute to an abuse campaign.

For example: many new accounts claiming referral bonuses and funneling rewards to one destination; a group repeatedly reserving inventory but rarely paying; or an employee attempting to approve batches of records outside their assigned scope. The goal of detection is to identify behavior that requires restriction, additional verification, or investigation before losses continue to mount.

OWASP describes automated threats that can exploit legitimate application functionality. Therefore, identification requires understanding the business meaning of actions. See [OWASP Automated Threats to Web Applications](https://owasp.org/projects/automated-threats-to-web-applications).

After this lesson, learners will be able to:

- Translate an abuse scenario into events, features, and detection rules.
- Combine object-level authorization, business invariants, state machines, transactions, and idempotency with risk evaluation.
- Design proportionate, evidence-backed, and time-bound responses.
- Test detection capability, false alerts, and the reliability of the detection pipeline itself.

The thresholds, scores, event names, and Java code in this lesson are **illustrative designs** and must be calibrated to actual products and data. Illustrative scores are not probabilities of fraud.

## 2. Identifying the right problem to solve

### 2.1. Automation and abuse are two different properties

A partner API may legitimately process thousands of transactions per minute. Conversely, a manual operator can still abuse refunds or attempt to bypass approvals. Speed, automation tools, or headless browsers are only part of the context.

Three questions must be answered:

1. Is the behavior within the subject's permissions and terms of use?
2. Does the behavior violate mandatory rules or cause unacceptable business impact?
3. Is the available evidence strong enough to justify a given measure?

A traffic spike caused by a promotional campaign must be evaluated differently from a group tying up all available inventory. OWASP API6 emphasizes identifying sensitive flows and risks from excessive use, such as purchasing, booking, and user referrals. See [API6:2023 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

### 2.2. Four control layers have distinct roles

| Layer | Primary question | Example |
| --- | --- | --- |
| Object-level authorization | Is the subject allowed to act on this object? | User A cannot refund user B's order |
| Invariants and state machine | Is the command valid in the current state? | Cannot disburse before approval |
| Quota, transaction, idempotency | Does the impact exceed limits or execute twice? | A benefit can only be recorded once |
| Abuse detection | Does a sequence of valid or rejected actions show dangerous patterns? | Many new accounts funneling rewards to one destination |

The first three layers must be enforced where business decisions are made. The detector adds visibility across time, multiple accounts, and multiple features.

**Never use a low risk score to permit unauthorized price edits, access to unowned objects, or skipping an approval step.** A violated invariant must cause the command to be rejected even if the account has a good history.

## 3. Start from assets and harmful behaviors

Before writing counters, clearly describe the protected asset, acting subjects, and conditions causing harm. The following table lists design hypotheses for an e-commerce system:

| Flow | Mandatory rule | Signs to detect | Potential impact |
| --- | --- | --- | --- |
| Referral rewards | Qualifying event occurred; each benefit paid once | Many new accounts, concentrated referral relationships, shared payout destination | Promotional budget loss |
| Inventory holds | Total holds do not exceed available stock; holds expire | Frequent holds with few checkouts, repeated holds after expiration | Legitimate customers cannot buy |
| Refunds | Total refunded does not exceed captured amount; valid authorization and state | Abnormal request volume, changing payout destinations, shared object cluster | Financial loss |
| Case approval | Proper object scope and state transition order | Repeated attempts to self-approve or approve out of scope | Internal control bypass |
| Ordering | Price and discounts determined by server | Probing many promo code variants or client-submitted prices | Probing for exploitable conditions |

Distinguish **prevented damage** from **realized damage**. One hundred rejected refund requests are a signal to review; they are not equivalent to one hundred successful refunds.

For each hypothesis, also document:

- Detection unit: account, object, tenant, campaign, or linked cluster.
- Time window and required response speed.
- Which data comes from the server and which can be spoofed by the client.
- Expected response and recovery path for legitimate users.
- Owner responsible for tuning rules and handling alerts.

## 4. Designing events with business semantics

### 4.1. HTTP access logs are insufficient

An access log line `POST /refunds 200` does not tell who owns the order, whether the refund actually committed, or whether the response was an old result returned due to a retry.

Application events must express the action, object, outcome, and reason. OWASP also emphasizes application context, access control events, and suspicious business behavior. See [OWASP Logging Cheat Sheet — Which events to log](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#which-events-to-log).

An illustrative record for a rejected reward claim:

```json
{
  "schema_version": 1,
  "event_id": "evt-781",
  "event_type": "benefit.claim.rejected",
  "occurred_at": "2026-11-22T08:15:30Z",
  "ingested_at": "2026-11-22T08:15:32Z",
  "tenant_id": "tenant-04",
  "actor_ref": "actor-ref-17",
  "actor_type": "CUSTOMER",
  "action": "CLAIM_REFERRAL_BENEFIT",
  "object_type": "BENEFIT_CLAIM",
  "object_ref": "claim-ref-205",
  "campaign_ref": "campaign-ref-09",
  "operation_id": "op-632",
  "request_id": "req-901",
  "trace_id": "trace-705",
  "idempotency_ref": "idem-ref-83",
  "outcome": "REJECTED",
  "reason_code": "QUALIFYING_PURCHASE_REQUIRED",
  "state_before": "PENDING_ELIGIBILITY",
  "state_after": "PENDING_ELIGIBILITY",
  "business_effect": "NONE",
  "request_disposition": "FIRST_ATTEMPT",
  "policy_version": "benefit-policy-v3"
}
```

This is a business event record, not a verdict that the account is fraudulent. The fields `actor_ref`, `object_ref`, and `idempotency_ref` are normalized or pseudonymized internal references, not access tokens.

### 4.2. Distinguish three identifier types

| Identifier | Represents | Used for |
| --- | --- | --- |
| `request_id` | A single received HTTP request | Investigating retries, network errors, latency |
| `operation_id` | A normalized business intent | Counting business commands and linking attempts |
| `event_id` | A specific emitted event | Deduplicating when a broker redelivers the same event |

One operation can generate multiple requests and multiple event types. Do not deduplicate all events solely by `operation_id`, as valid state transitions could be lost. Conversely, counting every duplicate `event_id` as new behavior causes false alerts when consumers restart.

Idempotency keys must be bound per the API contract, typically including tenant, subject, operation type, and normalized business payload. The same key with a different payload must be rejected per idempotency policy. Client-rotated keys do not prove independent intents; business limits still require separate locks or unique constraints.

### 4.3. Record both successes and failures accurately

Distinguish event types such as:

- `command.rejected`: authorization, state, or invariant prevented execution.
- `business.effect.committed`: business change was committed.
- `request.replayed`: returned the result of an existing operation.
- `risk.decision.made`: a policy produced a decision based on a specific snapshot.
- `review.completed`: review outcome, including reasons for upholding or lifting a restriction.

If rejecting via an exception rolls back the transaction, logs written inside that same transaction may be lost. Rejection events need an appropriate recording path with delivery-failure monitoring. Do not record rejection events by partially committing a business change that is being rolled back.

For successful changes, domain events can be written to a transactional outbox in the same transaction as the data change. The publisher redelivers events when needed; consumers must deduplicate. An outbox supports reliable delivery but does not by itself guarantee every consumer executes exactly once.

## 5. From events to detection features

A feature is a value summarizing one aspect of behavior at decision time.

### 5.1. Useful signal categories

| Category | Example feature | Interpretation and limitations |
| --- | --- | --- |
| Frequency | Distinct reward-claim operations in 10 minutes | Distinguish from HTTP request and retry counts |
| Outcome ratio | Rejected operations / total decided operations | Requires sufficient sample size; handle pending operations separately |
| Sequence | Multiple disbursement attempts before approval | Based on server state, not whether a UI page was opened |
| Object scope | Number of unauthorized objects accessed | Only attribute to a subject after reliable authentication |
| Relationship concentration | Multiple accounts sharing a verified payout destination | Could be a legitimate household or organization |
| Impact | Committed benefits or total refunded amount | Distinguish from amounts merely requested by the user |
| Historical deviation | Rate differing sharply from peer cohort or account history | Promotions and new accounts can shift baselines |

For example, "checkout faster than one second" can occur with autofill clients, assistive technologies, or partner APIs. This signal should only contribute limited weight without corroborating business evidence.

### 5.2. Choose appropriate grouping keys

Counting solely by IP easily misses network switchers and easily impacts an entire office behind shared NAT. A practical design can combine:

- `tenant + actor + action` to track individual subjects.
- `tenant + object + action` to spot multiple subjects targeting one asset.
- `tenant + campaign` to track budgets and campaign-wide anomalies.
- `tenant + verified_payout_ref` to find account clusters sharing a benefit destination.
- Network or session groups as lower-confidence supplemental signals.

Every key must have an explicit tenant scope. Cross-tenant correlation should only run with dedicated purpose, authorization, and governance; avoid letting an investigation in one tenant expose another tenant's data.

### 5.3. Use multiple time windows

A group sending only a few commands per hour can evade per-minute thresholds while still draining substantial benefits over a day. Therefore, examine short windows for spikes alongside long windows for accumulation.

Illustrative example:

- Over 1 minute: unusual spike in reservation operations.
- Over 1 hour: many reservations ending without purchase.
- Over 24 hours: multiple accounts sharing a payout destination.
- Over 7 days: a cluster repeating behavior across multiple campaigns.

Clearly specify whether windows are fixed or sliding, whether the current event is included, and whether event time or processing time applies. For example, a sliding window `(t - 1 hour, t]` excludes events on the exact left boundary. For late-arriving events, define a policy for updating results without re-firing previously applied enforcement actions.

Approximate counters can fit risk evaluation. Mandatory limits such as "each benefit issued at most once" must be enforced by data and atomic operations with appropriate correctness guarantees.

### 5.4. Data quality is part of the result

Every snapshot should include generation timestamp, lag, missing-field rate, and calculation version. An uncomputed feature must never be silently converted to 0.

For example, failing to reach the feature store does not mean the account has 0 benefit claims. That is an **insufficient data** state and must follow a defined fallback policy.

## 6. Designing explainable rules

A good rule has a hypothesis, evidence, applicability scope, and concrete response. The template below is an illustrative specification, not configuration for a specific off-the-shelf engine:

```yaml
rule_id: referral-benefit-cluster
version: 3
scope: tenant_and_campaign
target_action: RELEASE_REFERRAL_BENEFIT
window: rolling_24h
minimum_evidence:
  distinct_new_eligible_accounts_same_verified_payout: 6
  recent_cluster_benefit_claims: 10
data_requirements:
  max_feature_age_seconds: 90
  require_complete_snapshot: true
response:
  action: HOLD_NEW_BENEFIT_RELEASE
  review_ttl_hours: 24
  create_or_update_case: true
```

This rule expresses the hypothesis "a cluster of new accounts is concentrating promotional claims to the same destination". It is not sufficient by itself to conclude every member of the cluster is in violation.

Conditions in a rule must refer to the same scope. Do not combine account counts from campaign A with claim counts from campaign B and interpret them as joint evidence.

### 6.1. Single, composite, and anomaly rules

- **Single rules:** easy to explain, suitable for clear signals like repeated attempts at forbidden state transitions.
- **Composite rules:** require multiple corroborating signals, such as new account, high rejection ratio, and shared payout destination.
- **Anomaly detection:** compares against history or peer cohorts to surface shifts lacking explicit rules yet.
- **Link analysis:** finds clusters of accounts, objects, and destinations with structures worth reviewing.

Anomaly detection alone does not prove malicious behavior. A successful marketing campaign can also create sharp deviations from historical baselines.

### 6.2. Avoid double-counting the same evidence

Signals such as "new account", "no purchase history", and "prior transactions equal 0" may represent the same underlying fact. Adding independent scores for all three inflates apparent risk.

Group signals by causal family, cap contributions, and record explicit reasons. Easily spoofed signals like client-sent User-Agent or device ID need low weight and must never serve as sole grounds for strong sanctions.

If machine learning models are used, still control label quality, label delay, and distribution shift. Post-block data is already shaped by the blocking action itself; failure of a blocked user to complete a transaction cannot be treated as independent proof that the initial alert was accurate.

## 7. Structuring synchronous and asynchronous pipelines

Not every detection needs to run on the synchronous request path. Simple features can be read quickly; multi-day correlation or graph analysis is usually better suited to background processing.

```mermaid
flowchart TD
    A["Request and authenticated identity"] --> B["Object-level authorization check"]
    B --> C["Read idempotency result if present"]
    C --> D["Read snapshot and evaluate risk"]
    D --> E["Transaction: re-check state and invariants"]
    E --> F["Write business result, idempotency, and outbox"]
    F --> G["Publisher emits events"]
    G --> H["Consumer deduplicates and updates features"]
    H --> I["Long-term correlation and investigation cases"]
    I --> J["Scoped, time-bound restrictions"]
    H -. "Snapshot for subsequent requests" .-> D
```

The diagram depicts the path of an authorized command without an existing idempotency result to return. Early-rejected requests have their own event recording path. Do not force every request through the entire diagram.

### 7.1. Synchronous path protects the current decision

An illustrative sequence for a reward payout request:

1. Authenticate and derive actor and tenant from trusted context.
2. Load the object within the proper scope; check current authorization.
3. Check idempotency: same key and payload may return the prior result per contract; different payload rejects.
4. If this is a new command, fetch the feature snapshot and risk decision within a bounded timeout.
5. Begin a short transaction; re-read protected state, enforce invariants, and handle concurrency contention.
6. Write the outcome state, idempotency record, and outbox consistently.
7. Return the result matching the committed state.

An idempotency result may only be returned to a subject authorized to view it. If authorization was revoked, the system must not use the cache to leak data or bypass current permissions.

Do not hold database locks while calling a slow remote scoring service. If a risk decision depends on amount, object, or state, bind the decision to those facts with an expiration and re-verify at commit time. Changed payloads or object versions can invalidate an earlier decision.

An eventually consistent detector cannot guarantee visibility of all concurrent requests. If policy requires "at most N successes", atomic quotas or appropriate data constraints on the write path are needed.

### 7.2. Asynchronous path adds broader visibility

Background processing can uncover account clusters or slow abuse patterns. Its outputs can:

- Restrict subsequent benefit issuances.
- Route pending cases into a review queue.
- Reduce allowed reservation counts within a campaign scope.
- Create an investigation case with evidence and timeline.

A detection arriving after a transaction commits does not automatically reverse that transaction. If benefits must be adjusted, clawed back, or reversed, a separate compensating business workflow with its own authorization, conditions, and audit trail is required.

### 7.3. Detection and enforcement are separate responsibilities

An alert should not hold direct permission to mutate arbitrary accounts. The enforcement component should receive a structured command:

```text
case_id + action_id + tenant + subject + restricted_action
+ reason_code + policy_version + evidence_snapshot + expires_at
```

This component verifies the issuer's authority, currency of the evidence, and object state. Redelivery of the same `action_id` must not apply duplicate sanctions or extend durations indefinitely.

For state-mutating commands, use versions or conditional state transitions to prevent stale results from overwriting newer decisions by a human reviewer.

## 8. Java example: risk evaluation for referral rewards

This example uses Java 17 syntax and illustrates only the decision function over an already-aggregated snapshot. It does not implement the feature store, authentication, transactions, or HTTP handling.

Example assumptions:

- Attempt counters apply to the same tenant, actor, and campaign within a 1-hour window.
- One attempt is a decided operation; retries returning the prior result do not create a new attempt.
- The count of accounts using the same payout destination is computed within the same tenant and campaign over 24 hours.
- The payout destination is a server-verified reference, not an arbitrary client-submitted string.
- The snapshot has completed collection for the window per system convention; data lag is tracked separately.
- When data is unavailable, the sample policy holds reward issuance for review; the user can still use other features.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ReferralAbusePolicy {
    private static final String VERSION = "referral-risk-v1";
    private static final Duration MAX_AGE = Duration.ofSeconds(90);

    public enum Action {
        MONITOR,
        STEP_UP,
        HOLD_FOR_REVIEW
    }

    public record Features(
            Instant sampledAt,
            boolean complete,
            long distinctAttempts1h,
            long rejectedAttempts1h,
            long distinctAccountsSameVerifiedPayout24h,
            boolean newAccount) {
    }

    public record Decision(
            Action action,
            Integer score,
            String policyVersion,
            List<String> reasons) {
    }

    public static Decision evaluate(Features f, Instant now) {
        Objects.requireNonNull(f);
        Objects.requireNonNull(now);

        if (!f.complete() || f.sampledAt() == null) {
            return unavailable("FEATURES_UNAVAILABLE");
        }

        Duration age = Duration.between(f.sampledAt(), now);
        if (age.isNegative() || age.compareTo(MAX_AGE) > 0) {
            return unavailable("FEATURES_STALE_OR_CLOCK_SKEW");
        }

        if (f.distinctAttempts1h() < 0
                || f.rejectedAttempts1h() < 0
                || f.rejectedAttempts1h() > f.distinctAttempts1h()
                || f.distinctAccountsSameVerifiedPayout24h() < 0) {
            return unavailable("FEATURES_INVALID");
        }

        int score = 0;
        List<String> reasons = new ArrayList<>();

        if (f.newAccount()) {
            score += 10;
            reasons.add("NEW_ACCOUNT");
        }

        double rejectionRatio = f.distinctAttempts1h() == 0
                ? 0.0
                : (double) f.rejectedAttempts1h()
                    / f.distinctAttempts1h();

        if (f.distinctAttempts1h() >= 20
                && rejectionRatio >= 0.80) {
            score += 30;
            reasons.add("MANY_REJECTED_DISTINCT_ATTEMPTS");
        }

        if (f.distinctAccountsSameVerifiedPayout24h() >= 6) {
            score += 30;
            reasons.add("SHARED_VERIFIED_PAYOUT_CLUSTER");
        }

        Action action = score >= 60
                ? Action.HOLD_FOR_REVIEW
                : score >= 30 ? Action.STEP_UP : Action.MONITOR;

        return new Decision(
                action, score, VERSION, List.copyOf(reasons));
    }

    private static Decision unavailable(String reason) {
        return new Decision(
                Action.HOLD_FOR_REVIEW,
                null,
                VERSION,
                List.of(reason));
    }
}
```

### 8.1. Reading the result correctly

For example, a new account with 25 distinct attempts, 22 of which were rejected, belonging to a 7-account cluster sharing a payout destination:

- New account: 10 points.
- Rejection ratio `22 / 25 = 88%`, sufficient sample: 30 points.
- Payout destination cluster above illustrative threshold: 30 points.
- Total 70 points, returns `HOLD_FOR_REVIEW`.

70 points does not mean a 70% probability of fraud. It is only the sum of contributions under the sample policy.

`MONITOR` means no additional action is required by this policy. The command must still pass authorization, state, eligibility, and issuance-limit checks.

`STEP_UP` requires an additional verification step appropriate to the flow. Passing identity verification does not automatically prove promotional eligibility is met, and must not create a permanent exemption for the account.

`HOLD_FOR_REVIEW` prevents issuing new benefits within the specified scope while creating a time-bound pending state assigned to a human handler. It does not automatically lock the entire account.

### 8.2. Additions needed for integration

The function above takes trusted server-side features. The API must never let clients send `newAccount=false` or self-report rejection counts to obtain a lower score.

Integration must record the policy version, snapshot age, reason codes, and executed action. Threshold configurations require versioning and ownership. Errors calling the feature store must map to an insufficient-data state and go through the defined fallback.

The `sampledAt` timestamp in the example only checks snapshot age. A real system also needs a watermark or equivalent metadata to know whether the snapshot is missing events due to consumer lag.

## 9. Connecting decisions to state machines and transactions

An illustrative state machine for a benefit:

```mermaid
stateDiagram-v2
    [*] --> PENDING_ELIGIBILITY
    PENDING_ELIGIBILITY --> ELIGIBLE: Conditions confirmed
    ELIGIBLE --> PENDING_VERIFICATION: Additional verification needed
    ELIGIBLE --> PENDING_REVIEW: Review needed
    ELIGIBLE --> AWARDED: Eligible and permitted to issue
    PENDING_VERIFICATION --> ELIGIBLE: Verification passed and re-checked
    PENDING_REVIEW --> ELIGIBLE: Hold lifted and re-checked
    PENDING_VERIFICATION --> REJECTED: Failed or expired per policy
    PENDING_REVIEW --> REJECTED: Determined ineligible
    AWARDED --> [*]
    REJECTED --> [*]
```

The transition back to `ELIGIBLE` does not disburse money automatically. The payout command must still execute full checks at commit time.

A benefit-issuance transaction must protect conditions such as:

- Claim belongs to the right tenant and an authorized subject.
- Current state permits issuance.
- Qualifying transaction conditions remain valid.
- Amount or points are computed from server policy.
- No record granting the same benefit already exists.
- Mandatory budget or quota remains sufficient and is deducted atomically.

A unique constraint on the benefit key, such as `(tenant_id, campaign_id, qualifying_purchase_id, benefit_type)`, can be used **if** that is truly the unit of uniqueness in product rules. Do not copy an example key onto a model with different rules.

Idempotency keys and benefit keys solve two related but distinct problems: the same key handles retries; the benefit key prevents issuing the same benefit across multiple different keys.

If benefit issuance calls an external system, a local database transaction does not cover that side effect. Durable delivery commands, downstream-contract idempotency, and outcome reconciliation are needed. Do not hold a transaction open and assume an HTTP timeout means the external system did not process it.

## 10. Choosing proportionate responses and avoiding weaponized lockouts

| Evidence level | Potentially appropriate response | Controls required |
| --- | --- | --- |
| Weak or lacking context | Log, increase limited observation | Do not silently collect arbitrary sensitive data |
| Moderate | Throttle or step-up verification | Provide paths for legitimate clients and accessibility users |
| Multiple corroborating signals | Hold sensitive action temporarily for review | Defined scope, expiration, and SLA |
| Clear invariant violation | Reject command immediately | Never let risk scores or CAPTCHAs grant exceptions |
| Confirmed abuse | Apply measure per business workflow | Evidence, authority, and recovery mechanism |

An automated mechanism that locks an account solely because many requests target that username can become an attack vector. Others send malicious requests to get a victim locked out even though the victim took no action.

Preventive measures include:

- Bind behavior to authenticated identities rather than arbitrary usernames in payloads.
- Distinguish the acting subject from the targeted object.
- Apply limits at the source or at the action where possible.
- Require corroborating evidence before broad or prolonged restrictions.
- Record causes and allow authorized personnel to lift restrictions.

A solved CAPTCHA only proves the outcome of that specific challenge under its mechanism's assumptions. It never allows a user to bypass ownership, server pricing, or approval conditions.

If returning `429 Too Many Requests`, provide proper retry guidance and preserve idempotency semantics. If holding a case pending review, the response must convey the real status to the client; never return "reward issued" while the benefit is still awaiting review.

## 11. Handling failures of the detection system itself

The detector can lose connectivity, overload, or receive corrupt data. Fallback policies must be decided per action and impact, not with a single system-wide switch.

| Failure | Illustrative policy | What must remain guaranteed |
| --- | --- | --- |
| Scoring service times out on catalog read | Allow read per current authorization and log degradation | Never skip authorization checks |
| Features insufficient during high-value payout | Route to pending review, do not issue benefit | Never treat missing data as zero risk |
| Event consumer lagging | Mark snapshot stale; reduce reliance on scores | Quotas and write-path invariants remain enforced |
| Broker redelivers events | Consumer deduplicates by `event_id` within retention | Do not inflate scores repeatedly for one event |
| Investigation case system fails | Persist decision and delivery job for retry | Do not lose track of held benefits |
| Review timeout expires | Run designed expiration workflow, update status | Never leave cases held indefinitely |

"Fail open so users aren't inconvenienced" can create the exact bypass an attacker wants. Conversely, blocking all functionality because an auxiliary dependency failed can unnecessarily harm availability.

Explicitly specify which actions may continue, temporary limits, duration, owner, and what signal ends degraded mode. Mandatory authorization and business validity checks must always remain active.

Limit pipeline resource consumption via maximum event sizes, bounded queues, timeouts, backed-off retries, and retention policies. Do not let a single actor generate unbounded feature keys or huge log bodies that turn the detector itself into a resource-exhaustion point.

## 12. Protecting data and detection evidence

Detection signals can contain user relationships, transaction histories, or device details. Collect only what is needed for the hypothesis, with defined purpose and retention limits.

OWASP recommends excluding sensitive data like passwords, access tokens, secret keys, and sensitive payment details from logs. See [Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

In this lesson's illustrative design:

- Store only server-managed payout destination references; never store raw account numbers or card data for clustering.
- If matching identifiers via HMAC, use separately managed secret keys, key versioning, and appropriate comparison scopes. Plain hashes of low-entropy data can be reversed.
- Treat pseudonymized data as data still requiring protection; authorized users or auxiliary data can re-link it.
- Only trust network addresses inferred through trusted configured proxies; never trust arbitrary IP headers from clients.
- Enforce length limits and normalize client-supplied fields; use structured logging to prevent line injection or field spoofing.
- Control who can read evidence, edit policies, and execute sanctions; audit access and changes.
- Set separate retention periods for raw events, aggregated features, deduplication keys, and investigation cases.

Device fingerprints must be assessed for reliability and collection purpose. They can change when users update browsers, share devices, or actively protect privacy. Do not treat them as definitive identity.

Monitoring metrics should use bounded-cardinality labels such as `rule_id`, `action`, and `outcome`. Do not use every account ID or email as a separate metric label; investigation details belong in access-controlled event stores.

## 13. Measuring detection capability and legitimate-user cost

### 13.1. Distinguish accurate detection from high-volume detection

Given a reliably labeled dataset:

```text
precision = TP / (TP + FP)
recall    = TP / (TP + FN)

TP: detected abuse cases
FP: legitimate cases flagged
FN: missed abuse cases
```

For example, if among 100 cases verified with sufficient evidence there are 20 abuse cases and 80 legitimate cases, precision on that case set is 20%. This ratio does not represent overall traffic if only one special alert cohort was examined.

Estimating recall requires knowing the missed abuse cases as well. Inspecting only the alert queue does not provide that information. Business reconciliation sources, unflagged transaction samples, and labeled simulated scenarios can supplement it. Recall on simulations only reflects the simulated scenario set.

### 13.2. Monitor impact on both sides

| Measurement group | Examples | Purpose |
| --- | --- | --- |
| Detection quality | Precision by rule and user cohort | Identify rules generating excessive false alerts |
| Business loss | Confirmed abused benefits, held inventory | Assess real-world impact |
| Legitimate user impact | Verification rate, drop-off, support tickets | Avoid shifting cost onto customers |
| Operations | Decision latency, snapshot age, consumer lag | Notice degraded detection |
| Case handling | Pending cases, review time, release rate | Ensure temporary measures are resolved |
| Enforcement safety | Duplicate sanction commands, overdue restrictions | Verify the response pipeline |

Total blocked requests is not money saved. One request can be retried many times; requested amounts might never have qualified for payout.

When evaluating changes, account for seasonality, campaigns, customer mix, and adversary adaptation. A drop in losses after a rule tweak is not sufficient proof that the rule caused the entire reduction.

### 13.3. Use sourced labels and allow an unknown state

A case can be `CONFIRMED_ABUSE`, `CONFIRMED_LEGITIMATE`, or `INCONCLUSIVE`. Do not force every uninvestigated case into "fraud" or "legitimate".

Record the verifier, timestamp, evidence type, and labeling delay. When using outcomes for tuning or training, use only data knowable at decision time; never leak future outcomes into features and mistakenly believe the system detects well in practice.

## 14. Logic attack scenario test matrix

The following scenarios are test specifications for engineering teams to run with controllable clocks, fixed data, and simulated dependencies. They do not require stressing or abusing a live service.

| Scenario | Outcome to verify |
| --- | --- |
| Client retries with same key and payload after timeout | Single business impact; retries may be observed separately without increasing benefits |
| Same key with different payload | Rejected per idempotency contract; committed result unaltered |
| Change key to re-claim the same benefit | Business key still prevents issuing a second time |
| Concurrent requests while snapshot is stale | Quotas or unique constraints still preserve invariants |
| Attempt payout while case is unapproved, low risk score | Command rejected due to invalid state |
| Alter price or destination in payload after risk evaluation | Server recomputes price, checks authorization, and does not reuse out-of-scope decision |
| Multiple legitimate employees on one office IP | No broad lockout applied solely based on IP |
| One subject rotates IP and device | Actor, object, and campaign signals still correlate when evidence exists |
| Many new accounts sharing a payout destination | Generates alert or holds eligible benefit in scope; does not auto-convict all members |
| Slow attack over many hours | Long windows observe accumulation even when short windows never trip |
| Broker redelivers the same event | Does not increment counters or execute the same sanction again |
| Late or out-of-order events | Features and responses obey event-time policy without overwriting new state with old results |
| Event exactly on window boundary | Result matches published boundary inclusion or exclusion convention |
| Missing feature, negative count, or future timestamp | Never treated as risk score 0; applies proper action fallback |
| Feature or scoring system times out | Processing time is bounded; invariants and authorization still enforced |
| Another party sends bad inputs targeting a victim's account | Victim is not penalized solely on targeted identifier |
| Rejection event occurs inside rolled-back transaction | Rejection evidence is not lost due to wrong logging path |
| Authorization revoked before returning idempotency result | Cache does not leak result to unauthorized subject |
| Restriction expires or reviewer lifts hold | Old command does not reinstate restriction or extend indefinitely |
| Client sends headers with newlines or oversized fields | Logs stay validly structured and resource-bounded |
| Two tenants share the same local ID | Features, alerts, and evidence of the two tenants never mix |

For the Java function above, additionally test exact boundaries: 19 and 20 attempts; ratio just below and equal to 80%; 5 and 6 accounts sharing a payout destination; snapshot age equal to and greater than 90 seconds. Use the `now` parameter to control time instead of waiting on a real clock.

Tests are valuable when they verify both **decision** and **impact**: which state committed, how many times benefits were issued, which events were recorded, and whether sanctions stayed within scope.

## 15. An illustrative timeline

Suppose a system runs a reward program after a first purchase completes:

| Time | Observation | Handling |
| --- | --- | --- |
| 09:00 | An account requests a reward before the order qualifies | Invariant rejects; logs reason and state |
| 09:01 | Client resends the same operation after missing the response | Returns idempotency result; not treated as a new benefit |
| 09:20 | Multiple new operations rejected in the same campaign | Increases behavioral signal; also checks for buggy client |
| 10:00 | Aggregation finds multiple new accounts sharing a verified payout destination | Creates or updates cluster case with relevant evidence |
| 10:05 | An eligible claim requests benefit issuance | Authorization and invariants pass; policy holds for review |
| 11:00 | Human reviewer determines this is a legitimate user group | Audited hold release; re-runs checks before issuing |
| 11:01 | Consumer receives old event that triggered the alert again | Deduplicates or checks version; does not reapply stale command |

If the verdict is abuse, rejection or clawback must follow product-authorized workflows. If inconclusive, the case must remain time-bound; never use lack of evidence to hold indefinitely.

The timeline shows that the detector supports context-based decisions, while payout correctness remains enforced by business conditions and data operations.

## 16. Controlled rollout and operations

A suitable rollout roadmap for a new system:

1. **Define the hypothesis:** pick a sensitive flow, write invariants, and define loss-reduction goals.
2. **Standardize events:** ensure trusted identities, operation IDs, commit outcomes, and rejection reasons.
3. **Run in observation mode:** compute features and decisions without impacting users; log policy version and evidence.
4. **Sample and review:** inspect false alerts, shared-network or shared-payout groups, and impact of retries or buggy clients.
5. **Enable responses in narrow scope:** choose reversible actions, scoped to an appropriate tenant or campaign.
6. **Monitor and tune:** watch loss metrics, verification rates, wait times, and pipeline health simultaneously.
7. **Expand with evidence:** maintain rule ownership, version rollback capability, and hold-release workflows.

An alert record should contain rule ID, version, evaluation window, feature snapshot, supporting evidence, executed action, expiration, and owner. User notifications should state actionable next steps; internal details useful for probing thresholds should be restricted to authorized investigators.

When a rule causes an incident, rolling back the policy is not enough: you must also find cases held by that version, determine which can be released, and run authorized recovery workflows. A kill switch for a rule must be separate from authorization, transaction, and invariant controls.

## 17. Design mistakes to spot early

- Relying only on IP or User-Agent and locking all associated accounts.
- Treating all automation as abuse, including authorized partner APIs.
- Using request counts as a proxy for payouts or benefit issuances.
- Recording success events before commit and counting rolled-back transactions.
- Letting low scores or passed verifications bypass the state machine.
- Treating missing features as 0 without monitoring event lag.
- Using the fact of being blocked as confirmation of fraud.
- Automatically extending restrictions on every replay of an old event.
- Applying cross-tenant correlation without data governance.
- Generating large volumes of alerts without handlers, SLAs, or recovery paths.

The design meets its goal when it can answer with evidence: **which behavior was suspected, what data supports it, which mandatory conditions were checked, what scope the response has, and how legitimate users recover their state**.
