# Distinguishing Release, Ops, Experiment, and Permission Flags

> **Chapter: Feature Flags.** In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or the cloud. This lesson distinguishes four types of feature flags by purpose: **release flags control when a feature launches; ops flags control operational behavior; experiment flags group users to measure impact; permission flags represent entitlement to use a feature**.

## 1. What Is a Feature Flag?

A feature flag (also called a feature toggle) is a mechanism that allows an application to decide at runtime whether to enable a behavior or functional branch. The decision can be based on configuration, environment, user, tenant, geographic region, version, allocation percentage, or business rules.

For example, the same application image can:

- Keep a new checkout screen turned off in production even though the code is already deployed.
- Temporarily disable report exporting when the storage system encounters an issue.
- Route 10% of users into a new experience to measure completion rates.
- Allow only tenants on the Enterprise plan to use an advanced feature.

Feature flags decouple **code deployment** from **behavior activation**. CI/CD can push code to an environment first; product or operations teams turn the feature on after verifying conditions. However, flags do not replace deployment strategies, health checks, data migrations, access control, or rollbacks.

A feature flag typically has:

- **Key:** a stable identifier, e.g., `checkout.new_flow`.
- **Type/purpose:** release, ops, experiment, or permission.
- **Default/fallback:** the value used when configuration cannot be fetched or no rule matches.
- **Targeting rules:** conditions by environment, user, tenant, region, or other attributes.
- **Variation/value:** result can be boolean, string, number, or a schema-validated structure.
- **Owner:** accountable team or person.
- **Lifecycle metadata:** creation date, review/expiry date, status, and removal plan.
- **Audit history:** who changed it, when, before/after values, and reason.

Not every flag should be a boolean. Experiments may have A/B/C variants; permissions may require entitlements; ops flags may control thresholds or degraded modes. Use explicit data types and validated schemas instead of cramming multiple meanings into an arbitrary string.

## 2. Four Flag Types with Different Goals

| Flag Type | Primary Question | Example | Typical Lifecycle |
| --- | --- | --- | --- |
| **Release flag** | When and to whom is the new feature released? | Enable new checkout flow for 5%, then expand gradually | Temporary; usually removed after launch completes |
| **Ops flag** | When must behavior change to protect stability? | Disable PDF export when the rendering service is overloaded | Can be temporary or long-lived; needs owner/on-call and testing |
| **Experiment flag** | Which variant is assigned to a test group to measure impact? | A/B test two signup button layouts | Time-bound to the experiment; needs stable assignment and analysis |
| **Permission flag** | Which user/tenant is allowed to use this capability? | Tenants with the `advanced_analytics` entitlement | Usually long-lived; must stay synced with entitlements and contracts |

Naming differs across platforms. Some systems call permission flags entitlements or feature access; some group release and experiment under rollouts. What matters is classifying by purpose, risk, and operational ownership.

## 3. Release Flags — Controlling Feature Launch Timing

Release flags allow deploying new code without enabling the new behavior for all users. Teams can enable internally, let selected tenants try it, and then expand by percentage or cohort.

### 3.1. When to Use

- Decouple merge/deploy from product launch timing.
- Reduce blast radius by enabling for a small group.
- Combine with Canary releases to inspect technical and business metrics.
- Stage features ahead of a launch date.
- Quickly turn off a new feature if bugs appear while keeping the rest of the application running.

### 3.2. Example

```typescript
if (flags.isEnabled("checkout.new_flow", {
  userId: user.id,
  tenantId: user.tenantId,
  environment: "production"
})) {
  return renderNewCheckout();
}

return renderLegacyCheckout();
```

This example only illustrates branching. In a real application, the SDK must initialize with an explicit fallback, context must come from authenticated identity, and both branches must be tested.

### 3.3. Key Considerations

- Both branches must coexist safely during rollout.
- Database schemas/APIs/events must be compatible with both old and new branches.
- A disabled flag does not mean new code is undeployed or unreachable via another endpoint.
- Define who has permission to enable the flag in production and who owns rollback.
- Once launch completes, delete the old branch and flag to avoid maintaining two code paths forever.

A release flag controls application behavior. Canary traffic routing directs requests to different versions. The two can be combined, but they are not synonymous: a request may reach the new image while the flag remains off, or reach Canary while internal flags are still disabled.

## 4. Ops Flags — Protecting the System in Operations

Ops flags (operational toggles) allow operations teams to alter system behavior when load, dependencies, or incidents exceed limits. The main goal is to keep the service running at an acceptable level.

Examples:

- Disable large thumbnail generation when image-processing CPU is overloaded.
- Switch reporting to read-only mode while the database is recovering.
- Reduce background worker concurrency to protect the database.
- Temporarily turn off product recommendations if the recommendation service is unresponsive.
- Enable degraded responses so core APIs continue working when auxiliary services fail.

### 4.1. Ops Flags Need Clear Safe Behavior

| Attribute | Question to Answer |
| --- | --- |
| Trigger | Who or which metric activates the flag? |
| Scope | Does it affect an endpoint, tenant, region, or the whole system? |
| Default | When the flag service disconnects, which behavior does the app pick? |
| Duration | How long is the flag kept active and who reviews turning it back? |
| Recovery | What conditions permit re-enabling the feature? |
| Observability | Which metrics confirm the degraded mode is taking effect? |
| Authority | Does on-call, SRE, or automation have permission to change it? |

Ops flags often require fast action and dedicated on-call permissions. However, never let an arbitrary flag disable security checks, auditing, or data invariants. Ops flags must have bounded scope, change logging, and a recovery procedure.

### 4.2. Circuit Breaker / Degraded Mode Example

```typescript
const recommendationsEnabled =
  flags.isEnabled("ops.recommendations.enabled", {
    environment: "production"
  });

if (!recommendationsEnabled) {
  return {
    items: popularItems,
    recommendationMode: "degraded"
  };
}

return recommendationService.getFor(user.id);
```

This illustrates disabling an auxiliary feature to preserve the main flow. For critical dependencies, pair this with appropriate circuit breakers, timeouts, bulkheads, and retry policies; a manual ops flag does not replace automated resilience mechanisms.

### 4.3. Ops Flags Are Not a Cure-All

If a disable signal fails to reach all instances, some Pods may keep running the old path. If config caches live too long, reaction time slows down. If the disabled branch drops essential data, the incident can worsen. Rehearse ops flags under flag-provider disconnection, Pod restarts, and rollouts.

## 5. Experiment Flags — Grouping Users to Measure Impact

Experiment flags assign users or analysis units to variants to measure the impact of a change. For example:

- A: signup button in its current position.
- B: signup button in a new position.
- C: same layout as B with updated helper copy.

The goal is not merely "turning something on for some people," but constructing a designed comparison: hypothesis, randomization unit, primary metric, guardrails, run duration, and conclusion rules.

### 5.1. Essential Components

1. **Hypothesis:** which metric is expected to move and in what direction.
2. **Randomization unit:** user, tenant, session, or account; chosen by the unit experiencing the effect.
3. **Variants:** control and treatment, clearly defined.
4. **Assignment:** stable grouping so the same unit does not jump between variants.
5. **Primary metric:** main indicator used to evaluate the hypothesis.
6. **Guardrails:** errors, latency, refunds, churn, or protective metrics.
7. **Sample size/duration:** enough data spanning appropriate usage cycles.
8. **Analysis plan:** how to handle outliers, multiple testing, missing data, and segments.

### 5.2. Grouping Example

```text
Experiment: signup_button_copy
Randomization unit: authenticated user

Control (A): 50% -> "Sign up"
Treatment (B): 50% -> "Start free"

Primary metric:
  signup_completed / eligible_users

Guardrails:
  signup_error_rate
  p95_latency
  account_duplicate_rate
```

Do not declare B superior just because click-through rate is higher. If the target metric is signup completion, measure end-to-end. Check guardrails as well to avoid boosting conversions while increasing failed or fraudulent accounts.

### 5.3. How Experiment Flags Differ from Release Flags

Release flags usually ask "should we turn this new feature on for this group?" and expand to everyone once launch succeeds.

Experiment flags ask "which variant produces better outcomes?" and must preserve assignment, control/treatment separation, metrics, analysis, and stopping rules. Ending an experiment does not automatically mean a variant won; results can be inconclusive or harm guardrails.

Do not alter assignments mid-experiment just to boost traffic to one variant. If an allocation change is unavoidable, record a protocol change and assess its impact on statistical validity.

## 6. Permission Flags — Feature Usage Entitlements

Permission flags (feature permissions/entitlements) determine whether a user or tenant is entitled to use a product capability.

Examples:

- Tenants on the Enterprise plan can use advanced analytics.
- Accounts that purchased an add-on can export data.
- An organization is granted access to a custom integration API.
- Users with a matching role can access administrative functions.

Permission flags are typically tied to subscriptions, entitlements, roles, or policies. They outlive release flags and must synchronize with billing, identity, or authorization systems.

### 6.1. Permission Flags Do Not Replace Authorization

This is a critical security boundary:

- Feature permission indicates whether a capability is granted to a tenant/user.
- Authentication verifies identity.
- Authorization decides whether that identity may perform a specific action on a specific resource.

A flag such as `tenant.has_advanced_analytics = true` is not sufficient to let every user in that tenant read every report. The server must still enforce role, scope, ownership, resource-level policies, and access rules.

Never rely on frontend flags to protect APIs. The UI may hide a button, but the server endpoint must still perform authorization on every request. Clients can alter JavaScript, cookies, or request bodies.

### 6.2. Entitlement and Authorization Check Example

```typescript
async function exportReport(request, principal) {
  const tenantHasExport =
    await entitlements.has(principal.tenantId, "report_export");

  if (!tenantHasExport) {
    throw new ForbiddenError("Feature not included in plan");
  }

  const allowed = await authorization.can(
    principal,
    "report:export",
    request.reportId
  );

  if (!allowed) {
    throw new ForbiddenError("Not allowed to export this report");
  }

  return reportService.export(request.reportId);
}
```

Here, entitlement checks whether the tenant has the feature granted; authorization checks whether the current user is allowed to export that specific report. Both checks are required.

### 6.3. Rules When Entitlements Are Unreachable

For feature usage rights, choose an explicit policy:

- If entitlement cannot be verified, default to denying sensitive operations (fail closed) or use a policy-approved valid cache.
- Do not cache revocable permissions indefinitely.
- Include version, timestamp, and TTL on entitlement snapshots.
- Audit grants, revocations, and plan changes.
- Distinguish provider errors from a user genuinely lacking permission.

For authorization protecting sensitive data, never fail open just because the flag service failed. A short controlled cache or local policy engine may be appropriate, but the decision must be grounded in your threat model and compliance rules.

## 7. Detailed Comparison of the Four Flag Types

| Criterion | Release | Ops | Experiment | Permission |
| --- | --- | --- | --- | --- |
| Goal | Control launch | Protect operations | Measure variant impact | Grant capability access |
| Targeting unit | User, tenant, region, % | Environment, service, endpoint, incident scope | Randomized user/tenant/session | User, tenant, plan, role/entitlement |
| Owner | Product + Engineering | SRE/On-call/Service owner | Product/Experiment owner + Data | Product/Commercial + Security/Identity |
| Lifespan | Usually short | Situational; needs review | Experiment duration | Usually long-lived, tied to plan/permission lifecycle |
| Typical value | Boolean/variant | Boolean or threshold/mode | Variant A/B/C | Entitlement/policy |
| Key risks | Long-lived dual code paths, launching to wrong group | Wrongly disabling a function, degraded mode causing secondary bugs | Bias, bad sample, wrong conclusions | Data exposure or over-broad access |
| Audit needed? | Yes | Yes, especially emergency changes | Yes, including assignment and protocol | Mandatory per access policy |
| On completion | Remove flag and old code path | Turn off, keep if owned operational control | Lock outcome, archive, and clean up | Revoke per entitlement lifecycle |

A single flag can exhibit traits of multiple categories—for example, a release flag used in an experiment, or an ops flag targeted by region. However, each flag should have one primary purpose and metadata indicating accountability. Avoid reusing the same key for launches, emergency kill switches, and access permissions because their default, owner, and audit rules differ.

## 8. Choosing Defaults and Behavior When the Flag Provider Fails

Applications can evaluate flags from local SDK caches, remote providers, config files, or internal services. When the provider is unreachable, define behavior per type:

| Flag Type | Common Fallback Consideration | Rationale |
| --- | --- | --- |
| Release | Keep stable branch / disable new feature | Avoid accidentally launching an unapproved feature |
| Ops | Pick a defined safe mode per function | Some ops flags protect when enabled, others when disabled; no universal default |
| Experiment | Keep stored assignment or use control | Prevent users switching variants and skewing measurement data |
| Permission | Use policy-valid entitlement cache or deny | Avoid granting access simply because verification failed |

Do not apply a blanket "all flags default to false on error" rule. For an ops flag like `payments.read_only_mode`, `false` allows writes during a provider outage whereas `true` may be safer. Defaults must be defined per flag semantics and tested under outage conditions.

### 8.1. Caching and Configuration Updates

If the SDK caches flags:

- Define TTL and the maximum duration stale configuration may remain active.
- Handle lost or out-of-order update events.
- Provide refresh/reconciliation once connectivity returns.
- Record the config version/revision used by each instance.
- Avoid synchronous remote provider calls per request if doing so adds latency or creates a new failure point.

For fast-acting kill switches, measure end-to-end propagation from trigger time until every instance applies it. Do not rely solely on a dashboard showing the new state.

### 8.2. Flag Changes Must Be Controlled

Production changes should record:

- Flag key and environment.
- Before/after values, targeting rules, and blast radius.
- Human or automation actor.
- Reason/ticket/incident ID.
- Application timestamp and review deadline.
- Post-change observation results.

Change permissions for release, ops, experiment, and permission flags can differ. In particular, permission flags must never grant broad access via a dashboard without proper approval/authorization.

## 9. Flag Lifecycle Management and Technical Debt

Unremoved temporary flags multiply code branches and test combinations. With $n$ independent boolean flags, the theoretical number of combinations is $2^n$. Ten flags yield 1,024 combinations; constraints may reduce real states, yet complexity still grows rapidly.

### 9.1. Release Flag Lifecycle

1. Create flag with owner, purpose, default, and review date.
2. Deploy code containing both old and new branches.
3. Test both branches and data compatibility.
4. Enable internally, then roll out by cohort/traffic.
5. Monitor guardrails and roll back if needed.
6. Once launch completes, switch default to the new branch.
7. Remove the flag, old code path, obsolete tests, and unused config.

### 9.2. Ops Flag Lifecycle

Ops flags can be long-lived controls, such as throttling auxiliary features. If kept long-term, document trigger, owner, default, runbook, metrics, and drills. If created temporarily to handle an incident, attach a ticket and post-incident cleanup deadline.

### 9.3. Experiment Flag Lifecycle

Concluding an experiment requires:

- Locking metrics and concluding: win, loss, or inconclusive.
- Recording the chosen variant and rationale.
- Updating code to the final behavior.
- Archiving assignments/results per retention policy.
- Removing the flag and unused variant branches.

Do not let an expired experiment continue silently bucketing users.

### 9.4. Permission Flag Lifecycle

Permissions/entitlements are not removed on launch day. Manage them alongside plan, contract, user lifecycle, and revocation policies. When a tenant cancels a plan, entitlements must update and caches must expire within the committed timeframe.

## 10. Testing Flag Types

### 10.1. Testing by Type

| Type | Required Test Cases |
| --- | --- |
| Release | Flag off/on, accurate cohort targeting, fallback, both code paths, migration compatibility |
| Ops | Trigger on dependency failure, propagation, restarts, provider outage, recovery |
| Experiment | Stable assignment, sample ratio, no mid-session variant switching, accurate events/metrics |
| Permission | Missing entitlement, valid entitlement, missing role, cross-tenant, revocation, provider failure |

### 10.2. Deliberate Combination Testing

You do not need to test every combination when flag counts are high, but identify critical interactions:

- Release flag ON while an ops flag is degraded.
- Permission flag ON while the user lacks the required role.
- Experiment treatment combined with a release flag OFF.
- Provider disconnection right after an ops kill switch changes.
- One Pod holding an old config revision while another Pod holds the new revision.
- Code rollback while remote flag state retains values from the new release.

Flag state can change independently of the image. When rolling back an image, decide which flags stay as-is, which must be inverted, and who is responsible. Never assume rolling back a deployment automatically rolls back remote flag configuration.

### 10.3. Targeting and Privacy Checks

- Do not use sensitive data as targeting attributes without valid justification.
- Normalize tenant/region/plan values to avoid mismatched rules.
- Never trust client-declared context.
- Verify users cannot tamper with headers/cookies to enable flags or alter permissions.
- Limit logs to avoid recording PII/tokens.

## 11. Example Flag Configuration with Metadata

An internal structure might store metadata like this:

```yaml
flags:
  checkout.new_flow:
    type: release
    owner: checkout-team
    default: false
    targeting:
      environment: production
      rolloutPercent: 10
    expiresAt: "2026-12-15"
    fallback: false

  ops.recommendations.enabled:
    type: ops
    owner: recommendation-oncall
    default: true
    fallback: false
    runbook: "runbooks/recommendations-degraded-mode"
    reviewInterval: "30d"

  signup.copy_experiment:
    type: experiment
    owner: growth-team
    assignmentUnit: user
    variants:
      control: 50
      treatment: 50
    primaryMetric: signup_completed_rate
    guardrails:
      - signup_error_rate
      - p95_latency
    endsAt: "2026-12-10"

  analytics.advanced:
    type: permission
    owner: entitlements-team
    source: subscription-entitlements
    default: deny
    cacheTtlSeconds: 60
    auditChanges: true
```

This is an illustrative schema, not a universal format across all flag providers. In production, enforce schema validation, type-based change permissions, auditing, and config rollout controls. The `default`/`fallback` fields must be interpreted consistently by the SDK; `default: deny` on a permission flag does not replace per-resource authorization.

## 12. How Feature Flags Coordinate with Deployment Strategies

| Deployment Strategy | Role of Flag | Coordination Example |
| --- | --- | --- |
| Recreate | Keep new feature off during maintenance and enable after smoke test | Deploy new image in maintenance window, verify, then enable release flag |
| Rolling Update | Allow new code on some Pods without exposing new behavior yet | Verify compatibility first, roll out Pods, enable flag by environment/cohort |
| Blue-Green | Allow testing Green with new features disabled prior to cutover | Deploy Green, verify, switch routing, enable flag per release gate |
| Canary | Enable new feature for Canary cohort or combine with version routing | Route a traffic slice to Canary and enable feature flag only for the matching cohort |
| Traffic mirroring | Shadow can run new code in read-only mode for comparison | Mirror requests, disable side effects via ops/release flag and DB permissions |

Note: flags and routers are two separate control layers. If a request routes to Canary while the release flag is off, the new code may still execute the legacy branch. If the router shifts traffic back to Stable while a user holds a permission flag, Stable must handle it or return a clear error. Manage compatibility across routing, flag state, and schemas.

## 13. Lab: Classifying and Managing Four Flags

### Scenario

A SaaS platform prepares to roll out:

1. A new checkout flow gradually enabled for 5% of users.
2. Heavy report exporting that can be turned off when the database is overloaded.
3. Two signup button copy variants to A/B test over two weeks.
4. Advanced analytics reserved exclusively for Enterprise-plan tenants.

### Tasks

1. Classify each flag as release, ops, experiment, or permission.
2. Define owner, default, fallback, and review timeline.
3. Choose the appropriate targeting unit: user, tenant, or environment.
4. Define metrics/guardrails for each flag.
5. Define behavior when the flag provider loses connectivity.
6. Explain why a frontend permission flag is insufficient to protect an API.
7. Plan removal of the release and experiment flags upon completion.

### Suggested Solution

| Feature | Type | Suggested Owner | Fallback / Conditions |
| --- | --- | --- | --- |
| New checkout 5% | Release | Checkout team | Disable new branch; cohort rollout with payment metrics |
| Disable export on DB overload | Ops | SRE/Reporting on-call | Tested degraded/read-only mode |
| A/B button copy | Experiment | Growth + Data | Keep assignment stable, control when variant cannot be determined |
| Enterprise Analytics | Permission | Entitlements + Security | Deny if entitlement cannot be verified or use policy-valid cache; server still enforces authorization |

For checkout, ensure data compatibility and idempotency before expanding. For export, the ops flag must genuinely shed load without dropping already-confirmed requests. For A/B, randomization unit should be user or tenant depending on workflow; never switch variants mid-session. For Analytics, keep entitlement and authorization checks separate.

## 14. Checklist Before Creating or Modifying a Flag

### Design

- [ ] Primary purpose is classified: release, ops, experiment, or permission.
- [ ] Owner and approver are assigned.
- [ ] Key, type, data type, default, and fallback are explicit.
- [ ] Targeting unit and context come from trusted sources.
- [ ] Review/expiry date is set if temporary.

### Operations and Safety

- [ ] Propagation/cache TTL to each instance is known.
- [ ] Provider outages and restarts have been tested.
- [ ] Audit trail and proper change permissions are in place.
- [ ] Ops flags have runbooks, triggers, and recovery conditions.
- [ ] Permission flags are checked server-side; authorization still runs per resource/action.
- [ ] Flags are not used in place of security policies or data invariants.

### Measurement and Maintenance

- [ ] Release flags have metrics/guardrails and a rollback path.
- [ ] Experiments have hypotheses, assignment units, primary metrics, and durations.
- [ ] Both branches and key combinations are tested.
- [ ] A plan exists to remove flags/code branches or perform periodic reviews.
- [ ] Flag state is managed separately from image deployment and tracked by revision.

## Key Takeaways

Choose flag types based on the question they answer: **release** controls launch timing, **ops** protects runtime operations, **experiment** groups users to measure impact, and **permission** determines feature usage entitlement. Each type has distinct ownership, lifecycle, fallback, and audit requirements.

Specifically, permission flags do not replace authentication/authorization; ops flags do not replace circuit breakers; experiment flags do not replace statistical design; release flags do not replace deployment and data compatibility. When governed by purpose and retired on schedule, feature flags enable flexible delivery without creating an unmanageable web of code branches and access rules.
