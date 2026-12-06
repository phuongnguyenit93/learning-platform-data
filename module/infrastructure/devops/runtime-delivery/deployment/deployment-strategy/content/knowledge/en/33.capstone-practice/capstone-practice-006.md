# Decoupling Feature Release with Feature Flags and Rehearsing a Kill Switch

> **Chapter:** Capstone Practice  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — compares Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; learners practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or the cloud.

A software release often contains both technical changes and product behavior changes. Enabling new behavior as soon as a binary is deployed forces operations to handle two risks at once: whether the new version runs stably and whether the new feature behaves properly for users. Feature flags decouple these two decisions. Engineering can ship new code to production while keeping the new behavior disabled; after verifying the runtime, they enable the feature for a small cohort, observe outcomes, and expand gradually.

A kill switch is an operational control allowing rapid deactivation of a harmful behavior or execution path. It can shrink blast radius faster than a binary rollback, yet it does not replace artifact rollback, data recovery, or dependency fixes. A kill switch is only valuable when the application reads its state, applies the right scope, has a safe default, and has been rehearsed beforehand.

This capstone combines feature flags with Recreate, Rolling Update, Blue-Green, and Canary. Learners design flags, deploy code in the off state, gradually roll out the new behavior, measure SLOs and business metrics, trigger a kill switch in a simulated incident, verify its effect, and decide whether a version rollback is also required.

After this lesson, learners can:

- Distinguish deployment, release, and enablement of a feature.
- Choose the right feature flag type for its purpose and lifespan.
- Design flag keys, targeting rules, evaluation contexts, and safe defaults.
- Separate operational kill switches from release toggles or experiment flags.
- Determine how the application fetches, caches, and updates flag state.
- Coordinate feature flags with Canary, Rolling Update, Blue-Green, and rollback.
- Maintain API, database, event, cache, and session compatibility during mixed-version windows.
- Set up telemetry to know who received a flag, which version ran, and what business outcome occurred.
- Rehearse a kill switch, measure detection/propagation time, and verify system recovery.
- Build a runbook, approval permissions, auditing, and a flag retirement plan upon completion.

## 1. Deployment, Release, and Enablement Are Three Distinct Events

- **Deploy:** deliver an artifact, image, or binary to a runtime environment.
- **Release:** allow a version or capability to participate in handling traffic.
- **Enablement:** turn on new behavior for a set of users, tenants, requests, or workloads.

Without feature flags, these three events usually happen nearly simultaneously. With feature flags, code can be deployed earlier while new behavior remains off. Operations gains time to verify images, startup, readiness, dependencies, and telemetry before enabling the feature.

### 1.1. Example Lifecycle

1. Develop new code behind a flag.
2. Deploy the new version with the flag off.
3. Verify new Pods/VMs are Ready, run the right artifact, and leave existing behavior unchanged.
4. Enable the flag for an internal cohort.
5. Open the flag to a small percentage or select tenants.
6. Observe SLOs, business metrics, and dependencies.
7. Expand stage by stage as gates pass.
8. If errors arise, turn off the flag to reduce impact.
9. If code or runtime still fails, roll back or roll forward the artifact as planned.
10. Once the feature stabilizes, remove flag branches and legacy config in a separate release.

### 1.2. Why Decouple the Two Decisions?

| Situation | Deploy Without Flags | Deploy With Flags |
|---|---|---|
| Startup succeeds, but new feature fails | May require rolling back the entire artifact | Can disable just the new behavior |
| Need internal testing first | Requires a separate environment or release | Can target an internal cohort |
| Need gradual tenant rollout | Often requires multiple deployments/routing rules | Flag controls cohorts |
| Need emergency stop | May require rollback/redeploy | Kill switch disables behavior quickly |
| New code not yet active | Can still affect runtime if path runs by default | Flag off preserves legacy path, if designed properly |

Flag-off does not automatically guarantee new code is harmless. Code can still run during initialization, open connections, write data, or alter schemas. Design must ensure side effects are guarded by the flag or remain compatible when the flag is off.

## 2. Choosing the Right Feature Flag Type

Feature flags serve multiple purposes. Never use one generic toggle for every need because lifespans, control permissions, and cleanup criteria differ.

| Flag Type | Purpose | Typical Lifespan | Example |
|---|---|---|---|
| Release toggle | Hide unfinished features or ramp releases gradually | Short to medium-term | `new-checkout-flow` |
| Operational kill switch | Disable load/error-inducing behavior or unstable dependencies | May stay long-term; must have an owner | `disable-recommendation-enrichment` |
| Experiment flag | Split cohorts to measure product impact | Defined experiment window | `checkout-layout-exp` |
| Permission/entitlement flag | Control access or feature tiers | Long-term, tied to policy | `advanced-export-enabled` |
| Migration toggle | Shift gradually between implementation/data paths | Bounded by migration | `use-new-search-index` |

### 2.1. Release Toggle

Release toggles let teams deploy code before announcing the feature. When off, the app continues on the legacy path. When on, the new path serves the selected cohort.

Release toggles should have an owner, creation date, goal, promotion criteria, and expiration date. Keeping them too long clutters the codebase with conditional branches and complicates testing.

### 2.2. Operational Kill Switch

Kill switches support incident response. They require:

- A name accurately describing the behavior disabled.
- An owner/on-call who knows how to activate it.
- A safe default when the flag service is unreachable.
- Measured propagation time.
- Audit logging for changes.
- A dashboard proving the behavior stopped.
- A runbook and periodic drills.

A kill switch should target a specific capability or dependency. An overly broad "disable everything" button can knock out essential functions and make recovery harder.

### 2.3. Experiment Flag

Experiment flags require stable assignment so a user/tenant does not flip variants mid-flow. Record hypothesis, primary metrics, guardrail metrics, sample size, end time, and analysis rules. Never use experiment flags to bypass release safety checks.

### 2.4. Permission Flags Are Not Release Flags

Access permissions should be governed by controlled authorization/entitlement policies. Do not treat ordinary feature flags as security controls. Clients can tamper with browser state or call APIs directly; the server must enforce authorization on all sensitive operations.

## 3. Designing Flags and Evaluation Context

### 3.1. Naming Conventions

Flag names should:

- Describe the behavior or capability.
- Remain stable across code versions.
- Contain no personal names, emails, or sensitive data.
- Avoid vague names like `new-feature`, `test-flag`, or `temp`.
- Be namespaced by service/domain in multi-team organizations.

Examples:

- `checkout.new_payment_orchestration`
- `catalog.disable_personalized_enrichment`
- `search.use_v2_index`

Flag names should be clear in dashboards and incident logs. Never reuse a key for a new purpose after an old flag is retired.

### 3.2. Evaluation Context

The flag engine needs minimal context to evaluate targeting:

| Field | Purpose | Notes |
|---|---|---|
| `user_id` or `tenant_id` | Stable cohorts | Use internal IDs, minimize PII |
| `region` | Traffic partitioning | Standardize region codes |
| `environment` | Separate staging/production | Never evaluate production flags in test without declaration |
| `service/version` | Distinguish runtime cohorts | Attach release and artifact digest |
| `request_type` | Target by operation | Exclude sensitive payloads from context |
| `plan/tier` | Tiered entitlements/experiments | Verify trusted data source |

Pass only fields genuinely needed for targeting. Context must never become a dump of the entire user profile.

### 3.3. Stable Assignment

For percentage-based targeting, assignment should be deterministic on a chosen key, such as a hash of tenant ID combined with flag key and salt. The same tenant stays in the same cohort during a stage, avoiding path flipping across requests.

A simple formulation:

\[
bucket = hash(flagKey, subjectId, salt) \bmod 10000
\]

If the bucket is below threshold, the subject enters the cohort. A threshold of 100 corresponds to 1% across 10,000 buckets. Use a stable, well-distributed hash that users cannot easily game. Never draw a fresh random value per request.

### 3.4. Targeting Precedence

Rules may follow this order:

1. Emergency override/kill switch.
2. Explicit deny or compliance restriction.
3. Explicit allow for internal/pilot cohorts.
4. Region/tenant targeting.
5. Percentage rollout.
6. Default value.

Precedence order must be defined and tested. For example, an emergency kill switch must override all allow rules to disable the behavior during an incident.

### 3.5. Conceptual Configuration Example

~~~yaml
flags:
  checkout.new_payment_orchestration:
    type: release
    owner: checkout-team
    default: false
    targeting:
      environments:
        staging: true
        production:
          allow_tenants:
            - internal-pilot
          percentage: 1
    expires_on: 2027-02-15

  catalog.disable_personalized_enrichment:
    type: operational-kill-switch
    owner: catalog-oncall
    default: false
    semantics:
      when_true: skip_personalized_enrichment
    emergency_override: true
~~~

This is a conceptual schema example, not a standard vendor format. For kill switches named `disable-...`, `true` disables enrichment; document semantics explicitly to prevent true/false inversion mistakes. `default: false` in the config represents normal operation before the kill switch triggers. The fallback passed to the SDK when evaluation fails may be `true` to safely skip enrichment; these two values serve distinct roles. Keep flag names and semantics consistent across code, dashboards, and runbooks.

## 4. Application-Side Evaluation

### 4.1. Server-Side Evaluation

For logic affecting data or permissions, evaluate flags on the server. The server receives trusted context, applies policy, and checks authorization independently.

Pseudocode pattern:

~~~text
function handleCheckout(request):
    context = trustedContext(
        tenantId = authenticatedTenant(request),
        region = servingRegion(),
        environment = runtimeEnvironment(),
        release = currentRelease()
    )

    enabled = flags.evaluate(
        key = "checkout.new_payment_orchestration",
        context = context,
        default = false
    )

    if enabled:
        return checkoutV2.execute(request)

    return checkoutV1.execute(request)
~~~

Both implementations need compatible contracts for inputs, outputs, errors, and side effects during mixed-version operation. Otherwise, use an API adapter or sequence dependency rollouts.

### 4.2. Client-Side Evaluation

Client-side flags can control UI or non-sensitive experiences. Never ship secrets or security rules to the client. API servers must still enforce permissions and feature availability; hiding a UI button is not authorization.

### 4.3. Avoid Calling the Flag Service on Every Request When Unnecessary

Critical request paths should not depend on a network round-trip to the flag service per evaluation if latency/availability cannot tolerate it. SDKs typically maintain snapshots/caches or receive updates via streaming/polling. Design for:

- Startup behavior before config loads.
- Cache TTL and maximum stale-snapshot window.
- State updates when flags change.
- Behavior when stream/polling disconnects.
- Observability of config version and last refresh time.
- Retry caps to prevent retry storms.

### 4.4. Fail-Open or Fail-Closed?

No single default fits every flag. Choose based on impact:

| Flag Behavior | When Flag Service Is Unreachable | Common Default to Consider |
|---|---|---|
| Unverified new feature | Do not enable outside verified cohorts | Fail closed to legacy path |
| Kill switch disabling optional enrichment | Must not lose ability to disable on dependency failure | Local cached override or safe fallback |
| Permission/authorization | Cannot verify permissions | Fail closed; rely on authorization service |
| UI experiment | No new assignments | Retain cached assignment or default variant |
| Payment/write path | Flag service unavailable | Use verified path; never auto-enable new path |

For a kill switch, if state lives only in the control plane and the SDK loses connectivity, the app may keep using a stale snapshot. Therefore, provide an emergency local override or risk-appropriate fallback. Never claim a kill switch is "always instantaneous" when propagation relies on polling/caching.

### 4.5. Snapshots and Config Versions

Each evaluation should be traceable to:

- Applied flag key and value.
- Config revision/version.
- Evaluation reason or matched rule.
- Reduced-sensitivity subject/cohort identifier.
- Runtime release and region.
- Timestamp of last refresh.

Never log full evaluation contexts or secrets. Apply sampling and cardinality controls to avoid creating per-user-ID metric labels.

## 5. What Exactly Should a Kill Switch Turn Off?

A kill switch must specify exactly which behavior is disabled and which continues.

For example, disabling recommendation enrichment:

- Stop calling the enrichment service.
- Return basic catalog results.
- Keep product read flows operating.
- Do not wipe caches or recommendation data.
- Do not shut down the entire catalog API.

For example, disabling a new payment provider:

- Stop routing new transactions to the new provider.
- Select a verified fallback provider if policy permits.
- Do not automatically retry an unknown-status transaction against another provider if double-charging is possible.
- Preserve idempotency keys and reconciliation for in-flight transactions.

### 5.1. A Kill Switch Is Not a Circuit Breaker

| Mechanism | Purpose | Scope |
|---|---|---|
| Feature kill switch | Operator actively disables behavior | Per flag/cohort/service/region |
| Circuit breaker | Automatically stops calling dependency when errors breach criteria | Per dependency and observation window |
| Rate limiter | Caps request rate | Per identity/route/resource |
| Load shedding | Rejects or drops lower-priority work under overload | Per priority/capacity |
| Rollback | Reverts artifact/config to prior version or fixes forward | Per release |

Mechanisms can complement each other. A kill switch can force the app to bypass a dependency; a circuit breaker trips automatically on dependency timeouts; rate limiters and load shedding keep load within capacity. Do not substitute one mechanism for another when failure modes differ.

### 5.2. Irreversible Side Effects

Turning off a flag does not undo:

- Payments already submitted.
- Emails/SMS already sent.
- Events already published.
- Records already written.
- Migrations already executed.
- Cache keys already changed.
- External jobs already created.

For side effects, rely on idempotency, deduplication, outbox/inbox, reconciliation, or compensation workflows. A kill switch only prevents future behavior after taking effect; it does not erase past history.

### 5.3. Scope of Control

Explicitly design which scopes a kill switch supports:

- Entire service.
- Single region.
- Single tenant/cohort.
- Single operation or dependency.
- Single background job type.

Prefer the smallest scope sufficient to mitigate risk. If the incident shows global symptoms or data corruption, widen scope per the incident commander.

## 6. Coordinating Feature Flags with Deployment Strategies

Feature flags govern behavior; deployment strategies govern how binaries/instances enter the fleet. Both layers need distinct plans linked under the same release record.

### 6.1. Recreate

Recreate stops the old version before creating the new version. Flags remain helpful:

- Deploy new code with the flag off to avoid activating unverified behavior.
- Once all new instances are Ready, verify runtime/config.
- Enable the flag for a small cohort if routing supports it.
- If behavior fails, turn off the flag; if the binary/runtime fails, roll back the artifact.

Recreate can incur downtime or capacity loss during replacement. Feature flags do not eliminate downtime caused by having zero serving instances.

### 6.2. Rolling Update

In Rolling Update, old and new versions coexist temporarily:

- New code must be compatible with requests/data from the old version.
- Flag off lets the new version execute the legacy path while rollout completes.
- Enable the flag only after new replicas are Ready/Available and the runtime release is verified.
- If flag-on causes a regression, disable the behavior first and keep the deployment if the binary is stable.
- If the binary has bugs, roll back/roll forward per compatibility rules.

### 6.3. Blue-Green

Blue-Green runs two environments in parallel:

- Deploy Green with the flag off.
- Run smoke/synthetic tests on Green.
- Route a slice of traffic or an internal cohort to Green.
- Enable the flag per cohort after verifying routing.
- At cutover, verify both artifact version and flag config.
- If behavior fails, disable the flag; if Green is unhealthy, switch traffic back to Blue.

Blue-Green rolls back quickly only if Blue remains running, retains capacity, and stays compatible with modified data/configs.

### 6.4. Canary

Canary typically involves two independent axes:

1. Share of traffic routed to the candidate artifact.
2. Share of the cohort with the feature flag enabled.

For instance, candidate artifact receives 10% of traffic while the feature flag enables for 20% of requests in that candidate cohort. Theoretical system-wide exposure is around 2% if routing is independent and traffic mix is uniform. In practice, measure actual exposure because tenant/session affinity and request distribution can skew it.

Do not ramp both axes simultaneously if you want to isolate regression causes. Increase candidate traffic first before enabling the feature, or enable the feature within a stable cohort on candidate before ramping the other axis.

### 6.5. Decision Table

| Strategy | Deployment Role | Feature Flag Role | On Failure |
|---|---|---|---|
| Recreate | Replace all instances | Keep new behavior off during verification | Disable flag if behavior fails; roll back if binary fails |
| Rolling Update | Replace in batches | Separate enablement from mixed-version rollout | Pause rollout, disable flag, or roll back by root cause |
| Blue-Green | Prepare new fleet in parallel | Test Green and open behavior by cohort | Switch traffic to Blue or disable behavior |
| Canary | Ramp candidate exposure gradually | Control behavior independently of candidate traffic | Lower weight/disable flag; roll back if needed |

## 7. Compatibility During Mixed-Version Operation

Feature flags can keep old and new paths inside one binary, yet do not automatically guarantee cross-version compatibility.

### 7.1. API Contracts

- New request/response fields should have defaults or be optional during transition.
- Old consumers must not crash on unknown new fields if the contract permits extension.
- Never alter the semantics of existing fields while old versions still run.
- New versions must handle requests sent by old clients/gateways.
- Contract tests must cover both versions.

### 7.2. Database Expand-and-Contract

1. Expand the schema so old and new code operate concurrently.
2. Deploy code capable of reading old/new schemas.
3. Run controlled dual-read or dual-write if required.
4. Canary the feature path and compare data.
5. Wait until all old consumers are retired.
6. Contract the schema in a separate release after confirming no dependencies remain.

Turning off a flag does not revert a migration. Rolling back old code is safe only if schemas and records written by the new version remain readable.

### 7.3. Events and Queues

- New producers must emit messages compatible with old consumers during the mixed-version window.
- New consumers must read older messages still sitting in the queue.
- Schema versions are explicitly tagged and validated at boundaries.
- Idempotency keys do not change between the two paths.
- A kill switch can stop publishing new event types, yet already-published events must still be processed.

### 7.4. Cache and Sessions

If a flag changes cache/session formats:

- Use versioned keys or backward-compatible serialization.
- Define TTLs and invalidation rules.
- Prevent stable/candidate from overwriting incompatible data.
- Check sticky sessions when users switch cohorts.
- Provide a fallback on cache misses or unreadable state.

### 7.5. Feature Flags and Migration Toggles

A migration toggle shifting traffic between two data paths needs:

- An authoritative source of truth.
- Dual-write/replication and reconciliation mechanisms.
- Key/range data comparisons.
- Conflict resolution rules.
- Thresholds permitting read-path cutover.
- A plan to stop dual-write and clean up.

Never flip a migration flag solely because HTTP request success rates are green. Verify data correctness.

## 8. Telemetry for Feature Flags and Kill Switches

During incident investigation, you must know which behavior ran on which request and under which release/config revision.

### 8.1. Operational Metrics

- Flag evaluation counts by key/value/reason.
- Flag config version and refresh timestamp.
- Candidate/stable request share.
- Kill switch activation timestamp and propagation delay.
- Count of instances that picked up the new config.
- SDK refresh errors/cache age.
- Errors/timeouts/latency by flag state.
- Dependency call counts and failures by behavior.

### 8.2. Business Metrics

- Transaction success/failure.
- Payment authorization/capture/reconciliation.
- Checkout completion.
- Search/catalog result success.
- Queue completion/age.
- Duplicate operations and compensation counts.
- Customer-impacting fallback rate.

Never rely solely on HTTP 200 as proof of success. An API can return 200 with an empty fallback or after skipping a critical operation.

### 8.3. Correlation

Attach release ID, artifact digest, config revision, flag key/state, region, and cohort to trace/log contexts at an appropriate level. Avoid using raw user IDs as high-cardinality metric labels. Hashed/coarsened cohort IDs can be used for analysis.

### 8.4. Minimum Dashboard

1. Current flag state by environment/region.
2. Percentage of instances running the new config revision.
3. Actual feature exposure.
4. Errors/latency/business success by enabled/disabled state.
5. Dependency call rate, timeouts, and circuit breaker state.
6. Kill switch activations and propagation times.
7. Cache age/refresh errors.
8. SLO/error budget and incident annotations.

## 9. Quality Gates Before Enabling a Feature

### 9.1. Deployment Gate

- Artifact digest verified.
- All required targets Ready/Available.
- Startup/readiness and synthetic tests pass.
- CPU/memory/network/disk have headroom.
- Config/secret revisions match.
- No unexplained rollout conditions or unhealthy targets.

### 9.2. Flag Gate

- Flag-off path tested.
- Flag-on path tested in staging.
- Targeting rules and defaults verified.
- Emergency overrides take precedence over allow rules.
- SDK cache/refresh and failure modes tested.
- Audit log and owner assigned.

### 9.3. Business Gate

- Business success shows no regression vs. control.
- Data invariants and idempotency pass.
- Side effects and reconciliation work properly.
- Dependency capacity stays within thresholds.
- Sample size and bake window are sufficient.

### 9.4. Promotion Rule

Promote only when all three gates pass. If the deployment gate passes yet the business gate fails, turn off the feature flag or hold the cohort at its current level. If the deployment gate fails, never enable the feature just to "test further," because the runtime itself is unverified.

## 10. Kill Switch Propagation and Reliability

A kill switch is effective only when all instances executing the behavior receive and apply the updated state within an acceptable timeframe.

### 10.1. Common Update Paths

| Mechanism | Characteristics | Risks to Verify |
|---|---|---|
| Polling | SDK queries config periodically | Max delay near polling interval plus network/retries |
| Push/stream | Server pushes update events | Disconnections, reconnects, duplicate/out-of-order events |
| Local snapshot | App reads local file/config | Requires distribution, reload, and revision verification |
| Central config API | Runtime queries control plane | Control plane outages and cache behavior |

Never assume push is always instant or polling is always slow. Measure real elapsed time from operator activation until every instance applies it.

### 10.2. Propagation Budget

Time to disable behavior may consist of:

\[
T_{disable}=T_{operator}+T_{control-plane}+T_{delivery}+T_{evaluation}+T_{inflight}
\]

Where:

- \(T_{operator}\): time to recognize and perform the action.
- \(T_{control-plane}\): time to persist/publish the change.
- \(T_{delivery}\): time for config to reach instances.
- \(T_{evaluation}\): time until the app begins honoring the new state.
- \(T_{inflight}\): time for in-flight requests/jobs to complete or safely cancel.

Measure each component separately in drills. With long requests or uncancellable jobs, stopping side effects can take longer than flag propagation itself.

### 10.3. Stale Cache

If the SDK continues using cached state when disconnected from the flag service, verify:

- Cache TTL duration.
- Whether post-TTL retains old state or falls back to default.
- Whether a local emergency override exists.
- Whether operators can detect stale instances.
- Whether an app restart wipes overrides.

For critical kill switches, consider a local fallback independent of the main control plane. Design away single points of failure for emergency actions.

### 10.4. Out-of-Order and Concurrent Updates

Config revisions should carry monotonically increasing sequence/version numbers. Instances must not apply an older revision after a newer one. If multiple operators edit the same flag, enforce optimistic concurrency/version checks or locks/audits to prevent overwrites.

### 10.5. Kill Switch During Control Plane Outage

If the flag service is unreachable:

- Use cached state per defined policy.
- For risky behaviors, local overrides can force deactivation.
- Record stale state and raise alerts.
- Never report "disabled fleet-wide" until every cohort/instance is verified.
- If unverifiable, throttle traffic or halt the path per runbook.

## 11. Flag Security and Governance

Flags can govern payments, data paths, or feature entitlements; flag modifications must be protected like production operations.

### 11.1. RBAC

- Developers may create flags in dev/staging.
- Release owners hold promotion rights per workflow.
- On-call engineers hold activation rights for designated kill switches.
- Permission/entitlement changes require policy/security owners.
- Global emergency actions require auditing and notification per incident process.

Exact roles vary by organization; never allow everyone to modify every production flag.

### 11.2. Audit Log

Record:

- Who made the change.
- Flag key and environment.
- Before and after values/rules.
- Scope/cohort/region.
- Timestamp and reason/ticket.
- Config revision.
- Approver if required.
- Post-change verification results.

### 11.3. Secrets and PII

Never store secrets, tokens, credentials, or raw PII in flag values or targeting rules. Use secret manager references when needed and separate access controls. Restrict exports of targeting data.

### 11.4. Emergency Actions

Kill switches need a simple, low-dependency control path with scope confirmation. Global kill switches warrant double-checks or risk-based approval. During high-severity incidents, emergency procedures may allow immediate on-call action with mandatory post-incident audit.

## 12. Kill Switch Drills

Drills must prove both the control action and the behavioral outcome. Flipping a flag on a dashboard without observing application behavior is an incomplete drill.

### 12.1. Drill Objectives

- Measure time from decision until flag state is published.
- Measure propagation across regions/instances.
- Verify the new behavior actually stops.
- Verify the fallback path still functions.
- Measure impact on latency, errors, throughput, and business success.
- Test flag service outage/stale cache behavior.
- Verify operators can restore normal state.

### 12.2. Preparation

1. Pick staging or a pre-approved production cohort for a game day.
2. Select a behavior with a safe fallback.
3. Assign owner, observer, and drill-abort authority.
4. Record baseline SLO/business metrics.
5. Verify rollback/compensation and test data.
6. Set hard stops for errors, latency, and dependency saturation.
7. Announce the change window and impact scope per process.

### 12.3. Execution

1. Deploy candidate with the feature flag off.
2. Verify runtime release and flag config revision.
3. Enable the flag for a small cohort.
4. Verify actual exposure and metrics.
5. Trigger the kill switch.
6. Record action timestamp and per-instance application timestamps.
7. Verify the new behavior stops calling/writing/publishing.
8. Verify fallback path and business success.
9. Inspect in-flight requests/jobs.
10. Restore the flag per change plan if required by the drill.
11. Inspect cache, stale state, audit logs, and dashboards.
12. Write a report and action items.

### 12.4. Drill Scenarios

| ID | Scenario | Expected Result |
|---|---|---|
| KS-01 | Normal kill switch | Candidate behavior stops within propagation budget |
| KS-02 | One region loses flag service connectivity | Region reports stale; local fallback follows policy |
| KS-03 | One instance misses config update | Stale instance detected and isolated/remediated |
| KS-04 | Request in flight when flag toggles off | In-flight requests complete/cancel per contract |
| KS-05 | Retry storm after disabling dependency path | Retry budget/circuit breaker prevents load amplification |
| KS-06 | Operator selects wrong scope | RBAC/approval/confirmation prevents or audits the action |
| KS-07 | Candidate writes data prior to kill | Reconciliation/compensation handles side effects |
| KS-08 | Control plane unavailable | Local override or policy fallback operates |

You do not need to run every scenario at once. Start with KS-01, then add complexity in a controlled environment.

## 13. Example Code and Configuration Structures

### 13.1. Feature Decision in an Application Service

~~~typescript
type CheckoutContext = {
  tenantId: string;
  region: string;
  releaseId: string;
};

async function createCheckout(
  request: CheckoutRequest,
  context: CheckoutContext
): Promise<CheckoutResult> {
  const newFlowEnabled = await flagClient.evaluateBoolean(
    "checkout.new_payment_orchestration",
    context,
    true
  );

  if (!newFlowEnabled) {
    return checkoutV1.create(request, context);
  }

  return checkoutV2.create(request, context);
}
~~~

This illustrates a hypothetical SDK API. In real implementations, avoid awaiting a network call to the flag service per request; the SDK should read from an in-memory evaluation cache/snapshot. If evaluation errors, defaulting to `false` here is appropriate only when the legacy path is verified.

### 13.2. Kill Switch at a Dependency Boundary

~~~typescript
async function enrichCatalogItem(item: CatalogItem): Promise<EnrichedItem> {
  const disabled = await flagClient.evaluateBoolean(
    "catalog.disable_personalized_enrichment",
    runtimeContext(),
    true
  );

  if (disabled) {
    return catalogFallback.withoutPersonalizedData(item);
  }

  try {
    return await recommendationClient.enrich(item);
  } catch (error) {
    metrics.increment("recommendation_enrichment_failure");
    return catalogFallback.withoutPersonalizedData(item);
  }
}
~~~

The kill switch disables optional enrichment while basic catalog functionality continues. Here, falling back to `true` when the SDK cannot evaluate skips enrichment; when the SDK receives the normal `false` config, enrichment runs. Circuit breakers and retry policies remain necessary for dependency failures; a kill switch does not replace timeouts or circuit breakers.

### 13.3. Emergency Local Override

An application can support an operations-protected, audited local override. Conceptual example:

~~~yaml
emergency_overrides:
  catalog.disable_personalized_enrichment:
    forced_value: true
    scope: region-a
    reason: incident-1234
    expires_at: 2026-11-30T18:00:00Z
    approved_by: oncall-lead
~~~

This is an illustrative format. Local overrides must carry expiry, owner, and post-incident cleanup mechanisms. Never place secrets in the file and never allow untrusted processes to edit overrides.

### 13.4. Kubernetes and Cloud

Feature flags can be delivered via an SDK/control plane, config snapshots, sidecars, or a config service. Kubernetes ConfigMaps/Secrets are just one delivery mechanism; updating files/env vars does not automatically make an app reload them. Verify:

- How configs are mounted/refreshed.
- Whether the app watches/reloads or requires restart.
- Whether rollout restarts widen blast radius.
- Config revisions are attached to telemetry.
- RBAC and secret encryption.

On VMs/cloud, inspect agents, local caches, config reloads, service restart policies, and instance refreshes. Never assume a flag change reached every instance simply because the control plane saved the new value.

## 14. Flag Lifecycle Management

Long-lived flags create technical debt and multiply code paths to test.

### 14.1. Mandatory Metadata

Every flag should carry:

- Key and behavior description.
- Flag type.
- Owner/team.
- Creation date and target expiration date.
- Per-environment defaults.
- Targeting rules and precedence.
- Safe fallback.
- Runbook if it is a kill switch.
- Associated dashboards/metrics.
- Ticket or release goal.

### 14.2. Cleanup

Once the feature is stable:

1. Confirm rollout completed across all regions.
2. Confirm no old versions or old consumers remain.
3. Lock in the official default behavior.
4. Remove dead code branches.
5. Remove targeting rules and flag configuration.
6. Remove temporary dashboards/alerts if no longer needed.
7. Retain audit history per retention policy.
8. Run tests and deploy the cleanup.

Operational kill switches may need to live longer than release toggles. They still require an owner, periodic review, and operability testing.

### 14.3. Avoiding Flag Combination Explosion

With \(n\) independent boolean flags, theoretical combinations equal \(2^n\). Eight flags yield 256 combinations. Not every combination needs exhaustive testing, yet dependencies and conflicts between flags must be identified.

Prioritize:

- Testing each flag on/off.
- Testing interacting combinations.
- Testing SDK defaults and failure modes.
- Testing emergency override precedence.
- Testing old/new versions with corresponding flag states.
- Capping concurrent flags on a single request path.

## 15. Runbook for Disabling a New Feature

### 15.1. Triage

1. Identify release ID, artifact digest, flag key, and config revision.
2. Identify which regions/cohorts have the behavior enabled.
3. Check SLOs, business metrics, dependencies, and actual exposure.
4. Determine whether the fault lies in the new behavior, binary/runtime, or dependency.
5. Verify stable/fallback capacity before disabling or shifting traffic.

### 15.2. Activating the Kill Switch

1. Choose the smallest scope sufficient to reduce impact.
2. Record incident/reason and operator.
3. Set the kill switch per runbook.
4. Verify the config revision published.
5. Verify instances/regions applied the new state.
6. Verify candidate behavior/dependency calls dropped as expected.
7. Monitor errors, latency, business success, and the fallback path.

### 15.3. Decisions After Disabling the Flag

| Post-Kill-Switch Observation | Action |
|---|---|
| SLO recovers, binary stable, fallback works | Keep flag off, investigate and fix behavior |
| SLO does not recover, process/runtime still fails | Pause rollout and consider binary rollback/roll-forward |
| Stable/fallback overloaded | Pre-scale, throttle load, or coordinate failback |
| Side effects already occurred | Reconcile/compensate; never treat kill switch as undo |
| Some instances still execute behavior | Isolate stale instances, inspect SDK/config propagation |
| Flag service unavailable | Use local override/fallback and verify per scope |

### 15.4. Re-Enabling the Feature

Never re-enable simply because metrics returned to normal. Ensure:

- Root cause is identified.
- Fix is tested.
- Data/side effects are reconciled.
- Capacity and dependencies suffice.
- Canary cohort is defined.
- Owner approves and a fresh bake window is set.

## 16. Capstone Lab: Deploying Checkout V2 and Rehearsing Kill Switch

Execute in staging or a simulated environment with test data. Never trigger real payments or alter production flags without approval and a runbook.

### 16.1. Context

A checkout system currently uses V1. The team built V2 to invoke a new payment orchestration flow. V2 may increase latency or errors on certain providers. The goal is to deploy V2, test internally, ramp traffic gradually, and quickly disable V2 if error rates climb.

Assumptions:

- 8 instances serve 2,400 requests/second.
- Sustainable capacity per instance is 500 requests/second within SLO.
- Checkout V1 operates stably.
- V2 deploys in the same binary with the flag off by default.
- The new payment provider is a dependency that can be disabled separately.
- The stable path has enough capacity for 100% of traffic, to be verified in testing.

Baseline fleet capacity is 8 × 500 = 4,000 req/s; offered load of 2,400 req/s represents 60% of total sustainable capacity. Draining one instance leaves 7 instances with 3,500 req/s capacity (~68.6% utilization). Draining two instances raises utilization to 80%. Surviving one additional instance failure while one machine is drained leaves 6 instances, also at 80% utilization. With a 75% rollout target and N+1 requirement, pre-scale or throttle offered load before running that batch.

### 16.2. Flag Design

Create two flags:

1. `checkout.new_payment_orchestration` — release toggle, default `false`.
2. `checkout.disable_provider_v2` — operational kill switch; when `true`, no new transactions go to provider V2.

Define precedence: the kill switch overrides the release toggle and allow targeting rules. When kill switch is `true`, zero new requests route to provider V2. Already-submitted transactions must reconcile by transaction state.

### 16.3. Preparing Compatibility

- V1 and V2 share the request/response contract.
- Database schema is expanded upfront; fields needed by V1 are not removed.
- Idempotency keys match across both paths.
- Event schemas remain compatible with old consumers.
- V2 does not run breaking migrations on startup.
- Cache/session formats stay backward-compatible.
- V1 rollback has been tested against records created by V2 in staging.

### 16.4. Deploying with Flag Off

1. Pin image digest and config revision.
2. Deploy via Rolling Update in small batches.
3. Verify new Pods/VMs are Ready/Available.
4. Verify runtime digest and flag-off state.
5. Run smoke tests for the V1 path.
6. Monitor SLOs while V2 code is present but disabled.

If SLOs degrade while the flag is off, investigate startup code, initialization, or side effects outside the flag branch. Never enable V2 to diagnose the issue.

### 16.5. Opening Cohorts and Ramping Traffic

Illustrative stages:

| Stage | Artifact Rollout Scope | Feature Behavior Exposure | Gate |
|---|---|---|---|
| 0 | 100% of fleet deployed | 0% (off) | V1 stable, V2 off-path clean |
| 1 | 100% of fleet deployed | Internal cohort | Smoke/business tests pass |
| 2 | 100% of fleet deployed | 1% request/tenant cohort | Samples and SLOs pass |
| 3 | 100% of fleet deployed | 5% | Dependencies/capacity retain headroom |
| 4 | 100% of fleet deployed | 20% | No business success regression |
| 5 | 100% of fleet deployed | 50% | Bake window and failback capacity pass |
| 6 | 100% of fleet deployed | 100% | Campaign gates and owner approval |

In this capstone, the artifact is deployed fleet-wide in Stage 0, so later stages increase only feature exposure. The table does not represent new Pod percentages. If an organization chooses a separate Canary artifact, track both independent axes: traffic percentage to the candidate artifact and behavior percentage enabled within that candidate cohort.

### 16.6. Incident Drill

In staging, simulate elevated timeouts and errors on provider V2:

1. Enable fault injection at the defined level.
2. Watch provider call rate, timeouts, checkout success, and p99.
3. When hard thresholds breach, on-call activates `checkout.disable_provider_v2`.
4. Verify config revision and propagation across all 8 instances.
5. Verify new requests stop calling provider V2.
6. Inspect in-flight requests and unknown transactions.
7. Verify V1 fallback handles new requests.
8. Monitor checkout success, retries, duplicate payments, and reconciliation.
9. If SLO recovers, keep V2 off and create incident follow-ups.
10. If SLO does not recover, assess binary/dependency rollback or roll-forward.

### 16.7. Drill Recording Table

| Milestone | Timestamp | Evidence |
|---|---|---|
| Alert triggered | … | Error/latency/provider metrics |
| On-call acknowledged incident | … | Incident log |
| Kill switch requested | … | Operator audit |
| Config published | … | Config revision |
| Last instance applied | … | SDK refresh/runtime metrics |
| Provider V2 call rate hit target | … | Dependency metrics |
| Checkout success recovered | … | Business dashboard |
| Decision to roll back or keep flag off | … | Decision log |

Calculate:

\[
T_{response}=T_{kill-request}-T_{alert}
\]

\[
T_{propagation}=T_{last-instance-applied}-T_{config-published}
\]

\[
T_{recovery}=T_{business-recovered}-T_{kill-request}
\]

All milestones must use the same timezone and event timestamps. If telemetry lags, record both event time and ingestion time.

### 16.8. Extended Scenarios

Pick at least two scenarios:

- One instance misses the config update and keeps calling provider V2.
- Flag service disconnects while the SDK still holds a stale snapshot.
- Stable V1 lacks capacity when all traffic falls back.
- A transaction was sent to the provider, response timed out, and payment state is unknown.
- Kill switch is accidentally enabled across the wrong region.
- Candidate artifact fails even with the feature flag off.
- Region B has higher latency, causing slower propagation than Region A.

For each scenario, document root cause, evidence, actions, blast radius, recovery duration, and prevention.

## 17. Deliverables and Grading Rubric

### 17.1. Deliverables

Learners submit:

1. Diagram of deploy/release/enablement and flag control components.
2. Flag catalog containing key, type, owner, default, scope, expiry, and safe fallback.
3. Targeting rules and precedence.
4. Deployment manifests or release plan for Kubernetes/cloud.
5. Compatibility matrix for API, DB, events, cache, and sessions.
6. Dashboard/metric design by release, flag state, cohort, and region.
7. Kill switch runbook and emergency override procedure.
8. Drill report with timestamps, propagation, business recovery, and evidence.
9. Decision to keep flag off, promote, roll back, or roll forward.
10. Cleanup plan and owner for post-release flag removal.

### 17.2. Rubric

| Criterion | Weight | Passing Standard |
|---|---:|---|
| Flag design | 15% | Types, keys, owners, defaults, and scopes are clear |
| Deployment strategy | 15% | Cleanly separates runtime release from feature enablement |
| Compatibility | 15% | API/DB/event/cache/session plan covers mixed-version operation |
| Observability/gates | 15% | Measures actual exposure, SLOs, business outcomes, and dependencies |
| Kill switch | 20% | Disables exact behavior, propagation measured, fallback verified |
| Incident decision | 10% | Distinguishes flag disable from artifact/data rollback |
| Governance/cleanup | 10% | RBAC, audit, expiry, and cleanup have owners |

### 17.3. Failing Conditions

- Relying on client-side flags as an authorization mechanism.
- No safe default or unknown behavior during a flag service outage.
- Failing to verify all instances received the kill switch.
- Assuming disabling a flag undoes committed payments/events/writes.
- Failing to verify stable capacity before failback.
- Checking only HTTP status while ignoring business success.
- Failing to pin artifact/config revisions.
- Lacking owners or audit trails for emergency actions.

## 18. Pre-Enablement Production Checklist

- [ ] Binary deployed and runtime version/digest verified.
- [ ] Flag defaults to off in production.
- [ ] V1/fallback path tested under load.
- [ ] V2 path tested in staging.
- [ ] Flag key, type, owner, expiry, and semantics are clear.
- [ ] Kill switch precedence overrides allow/percentage rules.
- [ ] Server-side authorization does not depend on UI flags.
- [ ] SDK cache, refresh, stale state, and outage behavior tested.
- [ ] Propagation budget measured per region/instance.
- [ ] Stable has capacity to re-absorb traffic.
- [ ] API/schema/event/cache/session remain compatible during mixed-version operation.
- [ ] Side effects have idempotency/reconciliation/compensation.
- [ ] Dashboards separate stable/candidate, flag state, release, and region.
- [ ] Business metrics and SLO gates are pre-defined.
- [ ] Sample size and bake window are sufficient.
- [ ] RBAC, auditing, and emergency owners are defined.
- [ ] Kill switch drill completed in a safe environment.
- [ ] Rollback/roll-forward and data recovery plans evaluated.
- [ ] Cleanup date set for release/experiment/migration flags.

**Operational principle:** deploying code and enabling behavior are two distinct decisions. Ship code with safe defaults, verify the runtime, open cohorts by evidence, and keep an off-switch capable of stopping the exact behavior during incidents. A kill switch only halts future behavior after state reaches the application; side effects already triggered, data already written, and binary faults still require separate reconciliation or rollback workflows.
