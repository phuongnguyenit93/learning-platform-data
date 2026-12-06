# Designing Target Audiences and Consistency When Enabling Features

> **Chapter:** Feature Flags  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** designing targeting by user, account, and tenant; stable grouping during percentage rollouts; maintaining consistency across requests, sessions, and multiple services; controlling caching, config versions, propagation delay, and rollbacks on Kubernetes or the cloud.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish feature flags, rollout percentages, cohorts, segments, and access permissions.
2. Choose the right assignment unit: user, account, tenant, organization, session, or request.
3. Design deterministic assignment so the same subject receives the same variant throughout a release.
4. Explain how to handle flag evaluation across multiple services, workers, and clients.
5. Manage caching, configuration versions, propagation latency, and fallback decisions when the flag provider is temporarily unreachable.
6. Execute staged targeting rollouts, monitor per-cohort metrics, and safely disable features during incidents.

## 2. Feature Flags and the Question "Who Gets the Feature Enabled?"

A **feature flag** is a condition that controls behavior inside an application. A single binary can contain both old and new logic; the flag decides which branch executes in a given context.

For example, the **new-checkout-flow** flag can be enabled for internal staff, then 5% of accounts, then 25%, 50%, and finally all eligible targets. Throughout the rollout, remaining requests continue using the old checkout flow.

To do this accurately, the system must answer:

- Which entity is being evaluated: user, account, tenant, or session?
- Which attributes determine segment membership?
- Over what eligible population is the percentage calculated?
- Does an entity stay in the same group when logging back in or calling another service?
- Do all services receive the same flag decision?
- When configuration changes or the flag provider is briefly disrupted, how does the application behave?

If toggle checks are scattered without defining context and grouping rules, services can give the same user conflicting experiences. One request creating an order might use new logic, while the next request reading order status uses old logic.

**The goal of good targeting** is selecting the right audience, keeping cohorts stable, propagating decisions consistently, and explaining why any subject has a feature enabled or disabled.

## 3. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| Feature flag | Condition toggling a behavior branch on/off | `new-checkout-flow` |
| Targeting rule | Rule identifying eligible subjects | Tenant in pilot group and in supported region |
| Segment | Group of subjects sharing attributes | Internal employees, enterprise customers |
| Cohort | Group assigned to the same variant in an experiment/rollout | 5% of accounts assigned to variant B |
| Percentage rollout | Method for selecting a percentage from eligible targets | 10% of authenticated users |
| Variant | Value or branch assigned to a subject | `control`, `new_flow` |
| Evaluation context | Attributes passed when evaluating a flag | user ID, tenant ID, plan, region |
| Assignment | Specific grouping outcome for a subject | User 123 always gets `new_flow` |
| Authorization | Decision on whether a subject may perform an action | User has permission to refund orders |

Feature flags are not an authorization system. Do not use flags as security boundaries for APIs or data. The server must still enforce authorization independently, even when the flag is enabled for that user.

## 4. Choosing the Right Grouping Unit

The grouping unit dictates experience consistency and blast radius if something breaks.

### 4.1. User-Based Targeting

User-level grouping fits personal features:

- Personal UI or experience changes.
- Individual display preferences and actions.
- User behavior experiments.
- Features limited to specific user accounts.

Benefits include straightforward cohort distribution and user-level adoption tracking. Risks arise when a user spans multiple devices, sessions, or belongs to multiple tenants; define canonical user IDs and how context behaves when switching organizations.

### 4.2. Account/Tenant-Based Targeting

For multi-tenant SaaS, features usually belong at the tenant or account level if members need shared behavior:

- An organization adopts a new approval workflow together.
- A tenant enables a new schema or integration.
- A pilot customer requires synchronized support and rollback.
- A feature affects shared data or workflows inside the tenant.

If enabled per user inside a shared tenant, two teammates could see different states of the same record or edit one workflow with two logic versions. User-level splitting inside a tenant is only safe when the application is explicitly built for mixed cohorts.

### 4.3. Session-Based Targeting

Session-based grouping can work for temporary experiences or UI trials. However, the same user may see two variants on two devices or after a session expires. If a business operation spans multiple sessions, session assignment is insufficient for consistency.

### 4.4. Request-Based Targeting

Per-request grouping is generally unsuitable for features requiring a consistent experience. Every request could land in a different variant, changing workflow behavior mid-stream. Request-based decisions should only be used when logic is stateless, results do not persist, and switching between calls causes no impact.

### Grouping Unit Selection Table

| Feature Type | Unit to Consider | Rationale |
| --- | --- | --- |
| Personal page layout experiment | User | Users expect consistent UI across visits |
| Enterprise approval workflow | Tenant/account | Organization members need uniform rules |
| Contract pricing calculation | Account/tenant | Avoid processing one contract under two policies |
| Short-lived landing page test | Session or user | Can be scoped to a single visit/experience |
| Stateless API without multi-step workflows | Request or user | Only if cross-call inconsistency has no impact |
| Per-customer data migration | Tenant/account | Can be enabled, monitored, and rolled back per customer |

No single unit fits every flag. Pick the smallest unit that still preserves the business invariants and consistency required by the feature.

## 5. Designing Stable Cohorts with Deterministic Assignment

Randomly picking 10% on every request causes a user to flicker between enabled and disabled. This confuses users and invalidates experiment metrics.

**Deterministic assignment** combines a stable key and deterministic algorithm so the same subject always lands in the same bucket throughout a rollout.

### 5.1. Grouping Principle

A simple model:

```text
assignment_key = flag_key + ":" + stable_subject_id + ":" + rollout_salt
bucket = hash(assignment_key) mapped to [0, 9999]

enabled = bucket < rollout_percentage × 100
```

Example for a 10% rollout:

- Buckets span 10,000 values from 0 to 9,999.
- Subjects with buckets 0–999 are assigned to the enabled group.
- Identical `flag_key`, `stable_subject_id`, and `rollout_salt` yield identical results.
- Raising the rollout from 10% to 20% keeps the original group enabled as long as the mapping and salt remain unchanged.

Do not use hash functions that vary across runtimes or languages if services compute assignments independently. Standardize the algorithm and input normalization, or share a single flag SDK/provider.

### 5.2. Pseudocode Example

```javascript
function assignBucket(flagKey, subjectId, salt) {
  const input = flagKey + ":" + subjectId + ":" + salt;
  const digest = stableHash(input);
  return digest % 10000;
}

function isInRollout(flagKey, subjectId, salt, percentage) {
  const bucket = assignBucket(flagKey, subjectId, salt);
  const threshold = Math.floor(percentage * 100);
  return bucket < threshold;
}
```

`stableHash` here represents a chosen deterministic hash standardized across services; pseudocode does not prescribe a specific cryptographic algorithm. In distributed systems, never implement separate custom hash variants and assume identical outputs. To prevent users from gaming IDs to enter a cohort, use a server-managed secret salt or HMAC.

### 5.3. Salts and Stability Across Releases

The salt defines cohort boundaries. Changing the salt mid-rollout shifts subjects across buckets even if percentages stay constant. Therefore:

- Keep the salt stable for the rollout/experiment lifespan.
- Version assignments explicitly when intentionally re-bucketing.
- Store assignments or config versions if historical decisions must be reproduced exactly.
- Avoid putting personal data in salts or logging secret salts.
- Keep ID normalization order consistent across services.

If the goal is scaling from 5% to 10% while keeping the initial 5% cohort, keep the algorithm, key, and salt unchanged and adjust only the threshold. If creating a fresh experiment cohort, create a new experiment ID/salt and document it as a new assignment.

### 5.4. Persisting Assignments vs. Recomputing Every Time

**Stateless deterministic assignment:**

- Requires no per-user storage records.
- Scales easily and stays consistent wherever the same algorithm runs.
- Changing salt, key, or context can shift assignments.
- Requires stable identities and uniform normalization rules.

**Persisted assignment:**

- Records the user/account variant on first assignment.
- Preserves cohort even if algorithm or percentages change.
- Requires storage, race-condition handling, and policies when users switch tenants.
- Requires protecting assignment data and supporting audit queries.

Some systems combine both: deterministic bucketing chooses the initial group, and persistence guarantees the experiment never shifts across evaluations.

## 6. Verifying Identity and Protecting Targeting Context

Targeting is only accurate when identity is trustworthy.

### 6.1. Do Not Trust Client-Declared IDs

Clients can forge headers or bodies containing `userId`, `tenantId`, `plan`, or internal flags. The server must extract identity from authenticated sessions/tokens and authoritative permission data.

Never let clients pass `isInternal=true` to unlock internal features. Do not rely on an unverified email domain alone as proof of internal membership without verifying domain and membership.

### 6.2. Standardizing Evaluation Context

An evaluation context typically includes:

- `userId`: stable ID from the identity provider.
- `tenantId`/`accountId`: active organization or account.
- `environment`: development, staging, or production.
- `region`: region derived from trusted data.
- `plan`/`entitlement`: service tier or usage rights from authoritative sources.
- `appVersion`/`platform`: client version when rules depend on client capabilities.

Do not include access tokens, emails, phone numbers, physical addresses, or sensitive PII in context when a pseudonymous ID suffices. Send only rule-required attributes and apply log/retention limits per data policy.

### 6.3. When One User Belongs to Multiple Tenants

Define whether flags evaluate against the currently active tenant, the resource-owning account, the global user, or a combination of contexts.

For example, a user belongs to Tenant A (enabled) and Tenant B (disabled). When switching tenants, evaluation results must reflect the active tenant. Do not cache flag decisions keyed solely by `userId` when rules depend on `tenantId`.

For resource operations, extract the tenant from verified resource ownership rather than trusting a `tenantId` query string.

## 7. Keeping Consistency Across Requests and Services

A typical architecture includes Gateway, APIs, workers, notification services, reporting, and web/mobile clients. If each component evaluates flags with differing contexts or config snapshots from different times, one workflow can fracture into mismatched behaviors.

### 7.1. Evaluate Once at Workflow Boundaries When Needed

For long-running business workflows, evaluate flags at the start and store the result in the workflow context:

```text
Request starts
   |
   v
Authenticate user + tenant
   |
   v
Evaluate flags with standard context
   |
   v
Create workflow context:
  flag_key -> variant
  config_version
  evaluated_at
   |
   +--> checkout service
   +--> pricing service
   +--> order service
   +--> event/worker
   |
   v
All steps use the recorded decision
```

For example, when creating an order, the system decides `new-pricing-flow = variant_b`. Attach this decision to the order/workflow so billing, order persistence, retries, and async workers use the same variant. Do not let a worker re-evaluate the flag 30 minutes later and apply new logic to a workflow started under old logic.

### 7.2. Propagating Context Between Services

Internal propagation context can include:

- Required flag keys and variants for the workflow.
- Config version/revision.
- Workflow ID or correlation ID.
- Evaluation timestamp.
- Decision source or experiment ID for auditability.

This context must be generated or validated at a trust boundary. Never trust client-supplied headers; the Gateway must strip forged headers and only accept signed metadata or authenticated service-to-service channels.

Do not broadcast all of a user's flags to every service. Pass only the decisions needed by downstream services, following least privilege.

### 7.3. Snapshotting Decisions for Critical Workflows

For transactions, orders, or approval flows, persist a snapshot:

```json
{
  "workflowId": "order-1001",
  "flagDecisions": {
    "new-pricing-flow": "variant_b",
    "tax-calculation-v2": "off"
  },
  "flagConfigVersion": "release-2026-11-30-03",
  "evaluatedAt": "2026-11-30T10:15:00Z"
}
```

This structure is illustrative. Omit unnecessary sensitive details. Snapshots enable retries and audits to reproduce exact historical decisions even after flag configs change.

### 7.4. Avoiding Mid-Transaction Flag Changes

If a flag updates while a multi-step request is executing, repeated reads can return conflicting values. For workflows requiring consistency:

- Evaluate once at request/workflow entry.
- Store results in request context.
- Reuse the same variant across the entire transaction.
- On retry, reuse the persisted decision if the retry belongs to the same workflow.
- Apply new configs only to new workflows, unless a specifically designed emergency kill switch overrides it.

## 8. Caching, Streaming, and Configuration Propagation Latency

Flag providers commonly use SDKs with local caches, polling, or streaming to avoid network calls on every evaluation. This cuts latency and improves resilience during provider blips, but creates windows where instances hold different config versions.

### 8.1. Sources of Inconsistency

- Pod A receives the new config while Pod B still holds stale cache.
- Long-lived worker processes fail to refresh flags.
- Mobile apps hold old config snapshots for hours.
- A service caches by `userId` but omits `tenantId`.
- Config updates arrive mid-workflow.
- The flag provider is unreachable and services fall back differently.

### 8.2. Caching Strategies

| Caching Approach | Advantages | Risks to Manage |
| --- | --- | --- |
| Local in-memory cache | Fast, zero per-request network dependency | Pods may update at slightly different times |
| Periodic polling | Simple, predictable polling load | Bounded max lag equal to polling interval |
| Streaming/push updates | Fast config propagation | Must handle reconnects, dropped events, and initial snapshots |
| Persisted assignment | Keeps cohorts stable | Requires storage, migrations, and concurrency control |
| Workflow snapshot | Consistent per workflow | New workflows may run under newer config |

No single TTL suits every flag. Kill switches need fast propagation and an emergency control path. Low-risk UI flags tolerate longer caches. Measure real update latency rather than trusting SDK docs blindly.

### 8.3. Cache Keys Must Include Full Context

If a flag depends on user and tenant, the cache key must include both:

```text
cache_key = flag_key + environment + user_id + tenant_id + context_version
```

Keying only by flag and user lets a user in Tenant A bleed results into Tenant B. If rules depend on plan/region, include those attributes in the cache key or invalidate caches properly.

Never cache sensitive entitlements longer than their validity period. Feature flags do not replace authorization, so permission caching must obey separate security policies.

### 8.4. Measuring Config Propagation

Track:

- Active config version per Pod/service.
- Timestamp of last update received.
- Count of out-of-sync instances.
- Evaluation errors and fallback counts.
- Time from publishing a flag change to service adoption.
- Workflows still executing under older snapshot versions.

When enabling by tenant, dashboards should display which tenants are enabled, config versions, and which services handle their traffic.

## 9. Decisions When the Flag Provider Is Unreachable

Applications need explicit behavior when the SDK cannot fetch config or caches expire.

### 9.1. Fail-Safe by Flag Type

Do not apply one fallback policy to all flags:

| Flag Type | Common Fallback Behavior | Rationale |
| --- | --- | --- |
| Release flag for new logic | OFF or legacy variant | Preserve stable behavior when config is unknown |
| Load-shedding kill switch | Hold safe cached state or designed fallback | Avoid accidentally re-enabling risky paths |
| Experiment flag | Hold stored assignment or control | Avoid shifting cohorts and corrupting test metrics |
| Permission/entitlement | Query dedicated authorization source | Do not rely on feature flags to grant access |
| Cosmetic UI flag | Safe default | Lower business impact |

Fail-closed can reduce feature availability; fail-open can activate unauthorized logic. Choose per flag based on consequences and document the choice in design specs.

### 9.2. Distinguishing Flag Config from Kill Switches

Release flags govern feature launches. Kill switches are operational toggles that rapidly disable faulty behavior. High-side-effect functions need an off-switch that does not wait on a new code rollout.

Kill switches require:

- Restricted change permissions and auditing.
- Prioritized propagation path.
- Explicit fallback states.
- Regular drills.
- Metrics confirming instances applied the disabled state.

## 10. Rule Precedence and Handling Overlaps

One flag can hold multiple rules: internal, pilot tenants, region, plan, and percentage rollouts. Define strict precedence so identical contexts always produce predictable outcomes.

Example precedence:

1. Incident hard disable.
2. Approved exclusion/deny list.
3. Internal test group.
4. Pilot tenants/accounts.
5. Entitlement/region rules.
6. Percentage rollout over remaining eligible subjects.
7. Default variant.

Exact order depends on the flag system, but it must be explicit and tested. A subject on an allowlist should not be overridden accidentally by a downstream percentage rule. Incident exclusions must outrank standard enablement rules.

### Illustrative Rule Example

```json
{
  "flag": "new-checkout-flow",
  "environment": "production",
  "rules": [
    { "type": "kill_switch", "enabled": false },
    { "type": "exclude_tenant", "ids": ["tenant-blocked"] },
    { "type": "allow_tenant", "ids": ["tenant-pilot-a", "tenant-pilot-b"] },
    { "type": "segment", "name": "internal-users", "variant": "new" },
    { "type": "percentage", "subject": "tenantId", "value": 10 }
  ],
  "defaultVariant": "control",
  "saltVersion": "v3"
}
```

This structure is logical illustration, not a vendor-standard schema. Clarify whether a `kill_switch` set to OFF disables the entire flag, and whether `exclude_tenant` precedes allowlists. In production systems, eliminate ambiguous overlapping rule orders.

## 11. Cohort Rollouts and Scaling Scope

A rollout plan might include:

| Phase | Audience | Goal |
| --- | --- | --- |
| Internal | Authenticated staff/QA | Validate flow and gather early feedback |
| Pilot | Selected tenants/accounts | Validate integrations and real workflows |
| Small cohort | 1–5% eligible users/tenants | Catch bugs in a narrow blast radius |
| Wider cohort | 10–25% | Verify load, adoption, and business metrics |
| Majority | 50–75% | Evaluate across most traffic |
| General availability | 100% eligible targets | Complete release and schedule flag removal |

Percentages are illustrative. When grouping by tenant, 5% of tenants can carry vastly different traffic than 5% of users. Pick cohorts representative of plans, regions, data volumes, and workflow types.

### 11.1. Expanding Percentages Without Shifting Existing Assignments

With deterministic bucketing using fixed salts and buckets, raising the threshold from 5% to 10% keeps the original 5% and adds the next 5%. This provides monotonic rollout expansion.

Changing hash implementations or salts can shuffle the entire active user set. Test percentage expansion in staging and record assignment versions.

### 11.2. Avoid Cohorts Made Solely of Easy Targets

A pilot consisting only of internal staff or tiny tenants fails to represent:

- Tenants with millions of records.
- Customers using heavy integrations.
- Regions with higher latency/network variance.
- Older un-updated clients.
- Multi-step workflows with retries.

Stratify cohorts along risk-relevant attributes while using only necessary, trusted data. Do not target on sensitive attributes without valid justification and approval.

## 12. Feature Flags Across Multiple Services and Workers

A feature often spans multiple services:

```text
Web / Mobile
    |
API Gateway
    |
Checkout API ---- Pricing Service
    |                  |
Order Service ---- Inventory Service
    |
Outbox / Event
    |
Background Worker
    |
Notification / Reporting
```

Decide where flags are evaluated:

- **Central evaluation:** one service or flag provider decides and passes variant/context downstream.
- **Local evaluation:** each service uses the SDK and standardized context independently.
- **Hybrid:** the workflow entry service evaluates and snapshots decisions; downstream services honor passed decisions while local ops flags remain evaluated locally.

For critical workflows, hybrid approaches simplify consistency. However, snapshots must carry workflow ID, version, and timestamp alongside policies for emergency kill-switch overrides.

### 12.1. Workers Processing Delayed Messages

An event may be emitted while the flag is ON and reach a worker after it turns OFF. Define exact semantics:

- Should the worker honor the event's stored decision to finish the workflow under the initial variant?
- Or should the worker re-evaluate the latest flag to enforce current operational behavior?
- Do kill switches override snapshots?

For financial or data-sensitive flows, persisting the original variant usually preserves consistency. Kill switches may halt subsequent side effects if hazardous, provided partial workflows have a clear handling procedure.

### 12.2. API Clients and Mobile Apps

Mobile clients can hold stale configs when users delay app updates. For security or core business logic, the server remains the authority. Client-side flags govern UI display only; APIs must re-verify flags/entitlements using server context.

If API responses change shape behind a flag, ensure older clients handle the response or enforce API versioning. Never enable a flag for client versions incompatible with the new contract.

## 13. Observing and Measuring Effectiveness by Cohort

Aggregate dashboards hide regressions in small groups. Break telemetry down by flag, variant, release, and subject type:

- Exposure count: how many users/tenants actually evaluated and triggered the branch.
- Assignment count: how many subjects were assigned to each variant.
- Adoption: how many subjects actively used the feature.
- Error rate, latency, and crashes per variant.
- Business outcomes by cohort: conversion, payment success, task completion.
- Flag evaluation errors, fallbacks, and config versions.
- Services/Pods still running old configs.
- Share of workflows running stale snapshots or inconsistent variants.

Avoid high-cardinality labels like raw `userId` or `tenantId` in metrics. Use flag/variant/environment on metrics and store cohort identifiers in access-controlled analytics events.

### Distinguishing Assignment from Exposure

Assigning a user to a new variant does not prove they saw or exercised the feature. Emit exposure events only when the code path is genuinely rendered or executed as defined. When calculating conversion rates, clarify whether the denominator is all assigned subjects or exposed subjects to avoid skewed conclusions.

## 14. Consistent Rollback and Disabling

When bugs strike, turning off a flag can be faster than redeploying images, though speed depends on propagation and caches.

Workflow:

1. Identify affected flag, environment, variant, and cohort.
2. Trigger kill switch or set flag OFF via audited workflow.
3. Monitor config versions and confirm Pods/services adopt the new state.
4. Verify new requests follow the safe branch.
5. Check in-flight sessions/workflows holding stale snapshots.
6. Handle retries, queues, open transactions, and emitted side effects.
7. If the bug lies outside the flagged path, perform application/traffic rollback.
8. Log exposed counts and records needing reconciliation.

Turning a flag off does not delete written rows, refund charges, recall emails, or cancel emitted messages. If an active workflow using the new variant must finish under the same logic, decide explicitly whether to continue, abort, or safely migrate it.

### 14.1. Post-Disable Consistency Checks

- Do all services share the new config version or an acceptable fallback state?
- Have stale caches expired or been invalidated?
- Do web/mobile clients receive the updated config on their next fetch?
- Do active workers finish using old snapshots as designed?
- Does the kill switch override active workflows or only block new ones?
- Do metrics confirm zero new exposures?

Do not stop after seeing "OFF" in the flag admin UI. Verify actual runtime evaluation telemetry.

## 15. Lab: Consistent Per-Tenant Checkout Rollout

**Scenario:** A multi-tenant SaaS introduces `new-checkout-flow`, changing promotion calculation, and needs gradual rollout. Tenants have multiple users, web/mobile clients, and async order workers across Checkout API, Pricing Service, Order Service, and Notification Worker.

### Tasks

1. Choose user vs. tenant as the rollout unit; explain what breaks if members of one tenant see different variants.
2. Define trusted evaluation context: `userId`, `tenantId`, `plan`, and `clientVersion`.
3. Design deterministic assignment so expanding from 5% to 10% retains the original 5% cohort.
4. Define rule precedence for kill switch, exclusion list, pilot tenants, and percentage rollout.
5. Determine which service evaluates the flag and how decisions propagate to Pricing/Order/Workers.
6. Persist flag decision snapshots on orders/workflows so retries use the same variant.
7. Design cache keys including tenant context and verify propagation on config change.
8. Define fallback when the flag provider is unreachable; distinguish release flags from authorization.
9. Enable for internal users, two pilot tenants, then 5% of eligible tenants.
10. Monitor exposure, error rate, payment success, discount accuracy, and config versions by cohort.
11. Disable the flag in staging while one Pod holds stale cache; verify handling of in-flight requests/workflows.
12. Rehearse kill switch, traffic rollback, and reconciliation of orders processed under the new variant.

### Sample Consistency Test Matrix

| Scenario | Expected Outcome | Evidence |
| --- | --- | --- |
| Same-tenant users make multiple requests | Same variant throughout rollout | Assignment log/test |
| User switches tenants | Evaluated under active tenant | Context and response |
| Two services process one workflow | Identical variant/config snapshot | Correlation ID, decision version |
| Worker processes delayed event | Uses persisted decision per policy | Event/workflow snapshot |
| Expand 5% to 10% | Initial 5% cohort remains enabled | Assignment comparison |
| Pod misses new config | Hold promotion if needed, track version | Config propagation metric |
| Flag provider disconnects | Fallback per flag type, never auto-enable risky paths | Evaluation error/fallback metric |
| Kill switch OFF | Stop new exposures within propagation SLA | Runtime evaluation and exposure count |

### Self-Check Questions

1. **Why choose tenant over user for shared workflows?**  
   *When members collaborate under shared rules and data, tenant-level assignment prevents two people in one organization from processing the same workflow under two versions.*

2. **Why does random 10% per request cause inconsistency?**  
   *One user can bounce between variants across requests, breaking user experience and workflow state.*

3. **Does expanding rollout from 5% to 10% always preserve the original 5%?**  
   *Only when assignment keys, hash functions, normalization, and salts stay constant, or assignments are persisted.*

4. **Can a client-supplied `X-Tenant-ID` header decide cohorts?**  
   *No, unless tenant access is authenticated. The server must derive context from verified identity and resource ownership.*

5. **Why should workers use workflow flag snapshots?**  
   *Workers may execute after configs change; snapshots keep all steps of a workflow aligned to one decision.*

6. **Does disabling a flag roll back all side effects?**  
   *No. Already-written data, transactions, events, and notifications require separate handling.*

## 16. Targeting and Consistency Design Checklist

**Targeting and Identity**

- [ ] Appropriate grouping unit chosen: user, account, tenant, session, or request.
- [ ] Identity and tenant context sourced from authenticated authorities.
- [ ] Rule precedence and default variant explicitly defined.
- [ ] Flags not used in place of authorization or entitlement checks.
- [ ] Only necessary attributes passed; personal data minimized in context/logs.

**Assignment and Cohorts**

- [ ] Assignment stays stable across requests and sessions as required.
- [ ] Hash/normalization/salt versioned and applied uniformly.
- [ ] Increasing percentages does not unintentionally shuffle old cohorts.
- [ ] Decision made between persisted assignment vs. stateless deterministic evaluation.
- [ ] Cohorts represent relevant tenant tiers, plans, regions, and clients.

**Cross-Service Consistency**

- [ ] Services share evaluation context or workflow snapshots.
- [ ] Flag decisions persisted for workflows requiring retries/audits.
- [ ] Cache keys include all targeting attributes.
- [ ] Propagation latency and runtime config versions measured.
- [ ] Clear policies exist for workers/older clients when flags change.
- [ ] Kill switch precedence defined and rehearsed.

**Observability and Rollback**

- [ ] Dashboards separate assignment, exposure, and adoption.
- [ ] Technical/business metrics segmented by variant.
- [ ] Provider-outage fallbacks defined per flag type.
- [ ] Able to verify runtime instances applied the OFF state.
- [ ] Runbook covers in-flight workflows, data, and side effects after disabling.
- [ ] Owner, review date, and removal plan documented for temporary release flags.

**Conclusion:** Designing target audiences goes beyond picking rollout percentages. Select the right user/account/tenant unit, apply deterministic assignment, authenticate evaluation context, and carry consistent decisions across requests, services, and workers. Define clear semantics for caches, config propagation, workflow snapshots, and kill switches. Combining these practices with per-cohort metrics and rehearsed rollbacks allows operations teams to expand features safely while maintaining consistent experiences and bounded risk.
