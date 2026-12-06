# Choosing User, Session, or Tenant as the Grouping Unit

> **Chapter: A/B Testing.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observability, data compatibility, and rollback on Kubernetes or in the cloud. This lesson guides choosing the right **randomization unit** for an experiment: user, session, or tenant. This decision directly affects experience consistency, cross-group contamination risk, and the reliability of conclusions.

## 1. What Is a Grouping Unit?

In A/B testing, the grouping unit (randomization unit) is the entity assigned to an experiment variant. For example:

- **User-level:** an individual user is assigned to A or B; subsequent visits and devices of that user continue receiving the same variant.
- **Session-level:** a single visit session is assigned to A or B; the same user may receive a different variant in the next session.
- **Tenant-level:** an organization/customer account is assigned to A or B; all users within that tenant experience the same variant.

This unit must be chosen based on how the intervention affects users and how outcomes can spill over to other entities. The smallest unit is not always the best. If multiple users in the same tenant share data, workflows, or permissions, splitting individual users across two variants can cause them to affect one another.

### 1.1. Distinguishing Three Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| Randomization unit | The entity assigned a variant | Tenant |
| Observation/analysis unit | The unit at which the metric is recorded or analyzed | User, invoice, tenant |
| Exposure unit | The entity that actually sees or uses the variant | User who opened the page containing the feature |

These three units can differ. For instance, tenants may be randomized while metrics are recorded per user. During analysis, users within the same tenant may have correlated outcomes; you must not treat all users as completely independent observations.

Before running an experiment, document clearly:

1. Who/what is randomized?
2. Who/what receives the treatment?
3. What denominator is used to compute the outcome?
4. Which entities can influence one another?

## 2. Choosing Based on How Impact Propagates

The most important criterion is **interference**: whether an entity receiving variant A alters the outcome of another entity receiving variant B.

Examples:

- Two independent users viewing two layouts of a sign-up button can usually be grouped separately.
- Two employees in the same tenant editing the same invoice may need a shared workflow and state. If one is in A and the other is in B, data or workflows can become inconsistent.
- One user opening multiple sessions on the same account might see two different UIs. If the user remembers, compares, or continues work across sessions, the treatment is cross-contaminated.

Practical rule: choose the smallest unit that still preserves independence and experience consistency. If the intervention operates at the organization level, randomize by tenant. If the impact stays strictly within an anonymous session, session may be suitable. If behavior and data are tied to a personal account across visits, user is usually better.

## 3. User-Level Randomization

### 3.1. When Is It Appropriate?

Choose user as the grouping unit when:

- The feature is primarily experienced individually.
- Users log in or have a persistent identifier.
- The same variant must persist across multiple sessions and devices.
- Outcomes such as sign-up rate, purchases, or task completion are measured per user.
- Users do not significantly affect other users' experiences.

Example: testing two layouts for a personal profile page. A user should always see the same layout A or B when logging in on a laptop and on a phone; if randomized per request, the UI could switch between page loads.

### 3.2. Advantages and Limitations

| Advantages | Limitations to handle |
| --- | --- |
| Consistent experience across multiple sessions | Requires stable identity and protection of identifying data |
| Fits user-level metrics | One user may have multiple devices or accounts |
| Usually provides more units than tenant-level | Highly active users may generate more requests, skewing traffic share |
| Assignment can be persisted via hash or assignment store | Anonymous-to-login transitions require merge rules |

### 3.3. Multiple Devices and Anonymous-to-Login Transitions

A person may:

- Visit via a cookie before logging in.
- Log in on multiple devices.
- Clear cookies or use another browser.
- Have multiple accounts or switch between personal and business accounts.

If randomized by cookie before login and by user ID after login, that person may switch variants. Choose a policy upfront:

1. **Authenticated-first:** only begin assignment after authentication. Before login, show the default control or exclude from the experiment.
2. **Anonymous assignment with merge:** assign by anonymous ID, and after login link the assignment to the user under clear precedence rules.
3. **Stable account assignment:** once a user ID exists, user-ID assignment is the source of truth across all devices.

If merging two anonymous profiles that had different assignments, do not silently pick one variant and ignore analytical impact. Log such cases, define which users are counted, and exclude them in sensitivity analyses if contamination cannot be resolved.

Do not use email, phone number, or access token directly as a public hash key. Use an internal ID or HMAC with a securely managed secret.

## 4. Session-Level Randomization

### 4.1. When Is It Appropriate?

A session is a bounded period of interaction, usually identified by a session ID/cookie and an expiration timeout. Session-level is suitable when:

- Users are not logged in and lack a persistent identifier.
- The variant's impact lasts only within a single session.
- One session can be treated as independent from another session.
- No state or decision inside a session significantly affects subsequent sessions.

Example: testing two search-result sorting methods for anonymous visitors, where each session performs a single search and preserving the variant across return visits is unnecessary.

### 4.2. Advantages and Risks

| Advantages | Risks |
| --- | --- |
| No login account required | The same person may receive A in this session and B in the next |
| Assignment can be stored in a cookie/session store | Clearing cookies or switching browsers creates a new assignment |
| Fits short-term, single-session effects | Carryover effect: earlier experience influences behavior in later sessions |
| Easy to measure session conversion | One user has multiple sessions, so data is not independent at the user level |

### 4.3. Carryover and Contamination

Suppose a user sees checkout flow B in the first session, learns the new button location, and returns in a later session where they are assigned A. Behavior in session A may already be influenced by B. This is a carryover effect.

If the primary outcome is single-session behavior with no lasting effect, session-level may be acceptable. If measuring long-term impact, habits, or purchase decisions across multiple sessions, user-level is usually more appropriate.

Do not treat each session as an independent user when computing statistical confidence if one user creates multiple sessions. Analyze at the user level or use statistical methods that account for within-user correlation.

## 5. Tenant-Level Randomization

### 5.1. When Is It Appropriate?

Choose tenant as the grouping unit when:

- Multiple users in the same organization share data, workflows, or resources.
- The feature affects organization-level configuration.
- Collaborative workflows among employees must remain consistent.
- APIs/schemas or business state are shared across members.
- One user receiving treatment can alter colleagues' outcomes.

Example: testing a new invoice-approval workflow in a B2B SaaS product. If one user creates an invoice in A while an approver in the same tenant sees UI B, the workflow may become inconsistent. Assigning the entire tenant to the same variant reduces cross-contamination.

### 5.2. Advantages and Limitations

| Advantages | Limitations to handle |
| --- | --- |
| Preserves a consistent experience across the organization | Number of tenants may be small, requiring longer sample collection |
| Reduces cross-contamination among users in the same tenant | Tenants vary greatly in size and traffic volume |
| Fits account/plan/workflow-level features | One large tenant can account for a huge share of traffic or revenue |
| Easy to apply organization-level policies | Must manage tenant lifecycle, merges/splits, and ownership changes |

### 5.3. Tenant Size and Stratification

With simple 50/50 tenant randomization, one group can accidentally contain more large tenants. Results would then be driven by tenant size and activity level rather than the feature.

You can stratify before randomizing by:

- Number of users in the tenant.
- Baseline requests or transactions.
- Product plan.
- Region.
- Industry or workflow type.
- Current feature usage level.

Then randomize within each stratum so the two groups are better balanced. For very large or critical tenants, you can place them in a separate group or exclude them based on pre-defined criteria; never exclude them after viewing results because that biases conclusions.

### 5.4. Tenant Merge, Split, and Ownership Transfer

In B2B, tenants can be merged, split, or transferred during an experiment. Define rules for:

- Does assignment follow the original tenant ID or the post-merge tenant ID?
- How are two tenants with different variants handled when merged?
- Are newly created tenants randomized under the same policy?
- When a tenant splits, do child tenants inherit the variant or get re-randomized?

Log identity/assignment changes. If a unit switches variants mid-experiment, flag contamination and handle it according to the analysis plan.

## 6. Decision Matrix for Choosing the Unit

| Question | User | Session | Tenant |
| --- | --- | --- | --- |
| Need consistency across multiple visits? | Very suitable | Not guaranteed | Suitable for the whole organization |
| Need consistency across multiple logged-in devices? | Suitable | No | Possible, if tenant is the unit |
| Anonymous users without accounts? | Harder | Suitable | Usually not |
| Multiple people operating on shared data? | Contamination risk | High risk | Usually suitable |
| Impact persists across sessions? | Suitable | Carryover risk | Suitable if impact is organization-wide |
| Can the number of units be very large? | Usually yes | Usually yes | Can be small |
| Need to measure organization-level outcomes? | Requires aggregation | Not ideal | Suitable |

The final decision should be based on the hypothesis and how the intervention works, not merely on maximizing sample count.

## 7. Randomization, Assignment, and Keeping Variants Stable

### 7.1. Randomize Once, Reuse Assignment

Do not re-select A/B on every request. For user-level, a stable hash can be used:

```text
bucket = HMAC-SHA256(experiment_secret, user_id) mod 10000

if bucket < 5000:
    variant = A
else:
    variant = B
```

For tenant-level, replace `user_id` with `tenant_id`. For session-level, use `session_id` and persist the assignment for at least the session lifetime.

Keep the secret, ID normalization, and bucket function unchanged throughout the experiment. Changing the salt mid-experiment can shift users between variants and contaminate data. When creating a new experiment, use a distinct experiment key/namespace to avoid unintentionally inheriting old assignments.

### 7.2. Assignment Store or Deterministic Hashing?

| Approach | Advantages | Limitations |
| --- | --- | --- |
| Deterministic hash | No need to store each assignment; easy to compute consistently across services | Changing secret/logic shifts groups; hard to support per-entity overrides without a separate layer |
| Assignment store | Supports auditing, overrides, history retention, and identity merges | Requires database/cache, TTL, consistency, and write protection |
| Hybrid | Hash for default grouping, store for overrides/special assignments | Requires precedence rules and reconciliation capability |

Assignments should be persisted or emitted as events before the entity receives the treatment. Record the experiment ID, pseudonymous unit ID, variant, policy version, and assignment timestamp. Avoid storing unnecessary personal data.

### 7.3. Scaling Traffic Share Without Shuffling Existing Groups

With hash buckets 0–9,999:

- 10%: buckets below 1,000.
- 20%: buckets below 2,000.
- 30%: buckets below 3,000.

Keeping the hash key and bucket mapping unchanged ensures units already in treatment remain in treatment when raising the threshold. This approach does not automatically guarantee balance across tenant size or region; if stratified randomization is required, assignment must be computed within each stratum.

## 8. Grouping Unit and Statistical Analysis Unit

Choosing the right randomization unit while analyzing at the wrong level still produces wrong conclusions.

### 8.1. Analyzing at the Correct Level

- User randomization: metrics can be calculated per user; if using multiple events/requests from one user, aggregate to the user level or model within-user correlation.
- Session randomization: metrics are per session, though multiple sessions from the same user may be correlated.
- Tenant randomization: metrics can be tenant conversion, revenue/tenant, or aggregated user outcomes within the tenant. If analyzing individual users, adjust for users in the same tenant belonging to one cluster.

Do not treat request count as the number of independent samples when treatment is assigned by user or tenant. 100,000 requests from 500 tenants are not equivalent to 100,000 randomization units.

### 8.2. Cluster Effect and Design Effect

When randomizing by tenant, users within the same tenant typically exhibit correlated behavior. Effective sample size is smaller than the raw observation count.

An approximate formula for design effect in clusters with average size $m$ and intraclass correlation $\rho$:

$$
DE = 1 + (m - 1)\rho
$$

Approximate effective sample size:

$$
n_{eff} \approx \frac{n_{observations}}{DE}
$$

For example, if each tenant has an average of 20 users and intraclass correlation is 0.1:

$$
DE = 1 + 19 \times 0.1 = 2.9
$$

10,000 user observations in a tenant-level experiment may carry information equivalent to only about 3,448 independent observations under this approximation. Real-world cluster designs require appropriate analytical methods, especially when tenant sizes vary widely.

If the number of tenants is small, increasing requests within the same tenants cannot substitute for having more independent tenants. Power/sample size must be estimated from cluster count, between-cluster variance, and the primary metric.

### 8.3. Choosing Metrics and Denominators

Define metrics before running:

| Metric | Example definition |
| --- | --- |
| User conversion | Completed users / eligible randomized users |
| Session conversion | Sessions with completion / eligible sessions |
| Tenant adoption | Tenants using the feature / randomized tenants |
| Revenue per tenant | Revenue in defined window / grouped tenants |
| Error rate | Failed requests / total eligible requests, split by variant |

Distinguish **assigned** from **exposed**. A user assigned to B who has never seen UI B has not been exposed to the treatment. You can run an intention-to-treat analysis (keeping all units in their assigned groups) and an exposure/treatment-on-treated analysis as a supplement. Do not arbitrarily exclude unexposed units from the primary analysis after inspecting results.

## 9. Sample Ratio Mismatch and Assignment Quality Checks

Sample Ratio Mismatch (SRM) occurs when the observed unit ratio across groups deviates significantly from the expected allocation. For example, a 50/50 experiment whose assignment data shows 62/38.

Possible causes:

- One variant errors out before emitting assignment/exposure events.
- One group of users is filtered out by targeting conditions.
- The assignment key is unstable across requests.
- Bots, internal traffic, or duplicate IDs are unevenly distributed.
- Event tracking is dropped preferentially for one variant.
- Caches or rollout configs cause some instances to apply a different policy.

SRM is a signal to investigate, not automatic proof that treatment works. Before reading results:

1. Check the randomized unit count per variant.
2. Check ratios by eligibility and strata.
3. Check for dropped assignment events and exposure events.
4. Check identity merges, duplicates, and cohort churn.
5. Verify all services use the same experiment policy version.
6. Pause conclusions until the sample imbalance is explained.

For tenant-level experiments, check ratios by both tenant count and traffic/tenant size. A 50/50 tenant split can still yield 80/20 traffic if group B happens to have more large tenants.

## 10. Example Experiment Configuration

An internal configuration might describe:

```yaml
experiment:
  key: invoice_workflow_v2
  owner: billing-product
  status: running
  randomization:
    unit: tenant
    method: deterministic-hash
    hashKeyVersion: "v3"
    bucketCount: 10000
    assignment:
      control:
        minBucket: 0
        maxBucketExclusive: 5000
      treatment:
        minBucket: 5000
        maxBucketExclusive: 10000
  eligibility:
    environment: production
    plans:
      - business
      - enterprise
  metrics:
    primary: invoice_approval_completed_per_tenant
    guardrails:
      - invoice_error_rate
      - duplicate_invoice_rate
      - p95_latency
  analysis:
    unit: tenant
    window: 28d
    minimumClustersPerVariant: 100
  safety:
    killSwitch: invoice_workflow_v2.enabled
    stopOnDataInvariantViolation: true
```

This is an illustrative schema, not a standard format of any specific flag provider. The `minimumClustersPerVariant` threshold must be determined by power analysis; 100 is not suitable for every metric or effect size. For tenant-level experiments, cluster size and stratification must be considered.

## 11. Relationship to Deployment and Feature Flags

An A/B test's randomization unit is not necessarily the traffic-routing unit:

- A deployment can roll out the same image to all Pods.
- A feature flag assigns a tenant to treatment or control.
- A router can perform weighted routing between two versions for another technical goal.
- A Canary release can group by request, while a product experiment groups by user/tenant.

Do not mix the two grouping mechanisms without defining their order clearly. For example, if a tenant is assigned to treatment while the tenant's requests are weighted-routed randomly between two versions, the tenant no longer receives a consistent experience.

Before enabling an experiment on a Canary:

- Ensure Stable and Canary both understand the assignment context.
- Only enable treatment for eligible cohorts.
- Ensure schema/API compatibility while both versions run concurrently.
- Metrics must distinguish release version and experiment variant.
- The kill switch must return behavior to a safe state without losing assignments/audit records.

## 12. Scenarios for Choosing the Unit

### Scenario A — Testing Sign-Up Page Copy

Logged-in users frequently return multiple times and may use multiple devices. Sign-up button copy only affects each individual.

**Recommendation:** user-level. Persist assignment across sessions/devices; primary metric is user sign-up completion rate. Verify identity merging and avoid re-randomizing on every page view.

### Scenario B — Testing Search Layout for Anonymous Visitors

Users view only a single search session, have no account, and no state is saved across sessions.

**Recommendation:** session-level may fit. Store the variant in a session cookie; if the user returns and starts a new session, they may receive a different variant. If the goal is measuring long-term impact or users frequently return, switch to a persistent user identifier or document the limitation.

### Scenario C — Testing a SaaS Invoice-Approval Workflow

Multiple employees in a tenant create, review, and approve the same invoice. Workflow state is shared.

**Recommendation:** tenant-level. All employees in an organization use the same variant. Stratify tenants by size and plan; analyze at the tenant level or use cluster-aware methods.

### Scenario D — Testing a Two-Person Chat Feature

A conversation has two sides. If one side uses UI/protocol A and the other uses B, the experience may be incompatible.

**Recommendation:** randomize by conversation/room or connected group if the intervention affects both sides. This example shows that the right unit sometimes lies outside the three choices user/session/tenant; choose the actual unit of interaction.

## 13. Practice: Choosing a Unit for the Invoice Workflow

### Context

A B2B SaaS platform has 600 tenants and about 18,000 users. Each tenant has multiple creators, reviewers, and approvers for invoices. The team wants to test a new workflow:

- A: current approval workflow.
- B: adds a review step before submitting payment.
- Creators and approvers operate on the same invoice.
- Tenants range from 5 to 300 users.
- A few tenants have much higher invoice volume than the rest.

### Tasks

1. Choose user, session, or tenant as the randomization unit.
2. Explain the risks if randomized by user.
3. Define primary metrics and guardrails at the tenant level.
4. Propose how to stratify tenants by size or volume.
5. Explain why 18,000 users are not 18,000 independent units when randomizing by tenant.
6. Define how to handle new tenants, tenant merges, and changed assignments.
7. State stop conditions if invoice error or duplicate rates increase.

### Suggested Solution

Tenant-level is appropriate because the workflow is shared between creators and approvers. Randomizing by user could cause the same invoice to be created under A and approved under B; session-level is even more prone to switching variants. Stratify by user count, baseline volume, and plan, then randomize tenants within each stratum. The primary metric can be the rate of approved and paid invoices per eligible tenant; guardrails include duplicate invoices, workflow errors, approval duration, and p95 latency.

Analysis must account for the 600 tenant clusters, unequal cluster sizes, and within-tenant correlation among users. Do not treat each event/user as an independent observation. If SRM appears or one group contains more large tenants, investigate assignment/stratification before drawing conclusions. Stop the experiment if duplicate payments or data invariant violations occur per hard guardrails.

## 14. Pre-Launch A/B Test Checklist

### Choosing the Unit

- [ ] Described the entity affected by the treatment.
- [ ] Evaluated interference among users, sessions, tenants, or interacting groups.
- [ ] Selected user/session/tenant or another unit with clear rationale.
- [ ] Defined handling for multiple devices, anonymous-to-login transitions, and identity merges.
- [ ] Considered tenant size, shared workflows, and cluster effects.

### Assignment and Measurement

- [ ] Assignment is stable and not re-randomized per request.
- [ ] Hash keys/policy versions are managed and audited.
- [ ] Defined assigned, exposed, and analysis populations.
- [ ] Primary metric, guardrails, denominator, and measurement window are finalized.
- [ ] Sample size/power calculated according to the randomization unit.
- [ ] Checks in place for SRM and cohort churn.
- [ ] Analysis accounts for correlation within users/tenants.

### Safety and Conclusion

- [ ] Both variants are data- and API-compatible.
- [ ] Kill switch and critical stop conditions are defined.
- [ ] Treatment cannot corrupt access permissions or side effects.
- [ ] Owner, duration, analysis plan, and post-experiment decision criteria are defined.
- [ ] Plan in place to archive results and clean up flags/code paths.

## Key Takeaways

Choose the randomization unit where the impact actually occurs: **user** when individual consistency across visits is needed; **session** when impact exists only within a single session and switching variants across sessions is acceptable; **tenant** when multiple people in an organization share data or workflows.

After selecting the unit, keep assignment stable, measure with the proper denominator, check SRM, and analyze at the matching level. When randomizing by tenant, multiple users in the same tenant form one cluster rather than independent samples. An experiment with many events can still lack enough independent units to support a conclusion. Designing the right unit upfront ensures A/B results reflect true impact rather than cross-contamination bias or miscounted samples.
