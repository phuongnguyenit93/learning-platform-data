# Combining Rolling Update with Feature Flags to Separate Infrastructure and Behavior Risk

## 1. Why separate infrastructure deployment from enabling new behavior?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud.

An application release typically contains two types of changes:

- **Infrastructure/runtime changes:** image, binary, dependencies, process configuration, resource requests/limits, probes, networking, or how the application starts.
- **Product behavior changes:** new algorithms, checkout flows, API behavior, UI, business rules, or how data is read/written.

If new code is deployed and all new behavior is enabled immediately at the same time, when an error occurs it becomes difficult to determine whether the root cause lies in the runtime, configuration, dependencies, or product logic. Rolling Update may replace Pods successfully while the new feature still causes business errors. Conversely, a feature flag can turn off new behavior, but cannot fix an image that fails to start or a missing dependency.

Combining Rolling Update with feature flags separates two decisions:

1. **Deploy:** roll the new artifact onto the cluster in batches, verifying Pod startup, readiness, resources, and infrastructure.
2. **Expose:** decide who gets the new behavior, at what time, and at what percentage.

You can deploy new code across all Pods while the new feature remains off. Once infrastructure is stable, enable the behavior internally, then gradually open it by cohort or traffic percentage. If the new behavior fails while the runtime remains healthy, turn off the flag to return to old behavior without rolling back the image. If the image or runtime fails, use Kubernetes rollback to restore the previous revision.

The two mechanisms complement each other but do not replace each other. Rolling Update orchestrates Pod versions. Feature flags control code paths or exposure at runtime. A flag cannot rescue a Pod that fails to start; rolling back a Deployment does not automatically undo data or side effects already produced.

After this lesson, learners can:

1. Distinguish deployment rollout from feature exposure.
2. Explain how Rolling Update replaces Pods while multiple versions coexist.
3. Design feature flags to toggle behavior independently of the image.
4. Use flag targeting by environment, tenant, user, or cohort.
5. Ensure old and new code remain compatible during mixed-version periods.
6. Design a state machine from deploy-disabled to full rollout and cleanup.
7. Establish separate health gates, business gates, and rollback conditions.
8. Observe runtime health alongside behavior metrics.
9. Use kill switches with proper scope and auditing.
10. Manage flag lifecycles to prevent old flags from accumulating as technical debt.

## 2. Two independent axes of change

### 2.1. Deployment version

Deployment version describes the running artifact/runtime:

- Container image digest.
- Application build ID.
- Runtime/library version.
- Kubernetes Deployment revision.
- ConfigMap/Secret references.
- Resource and probe configuration.

The Kubernetes Deployment controller uses ReplicaSets to gradually replace old Pods with new Pods. During the transition, both revisions can coexist.

### 2.2. Feature state

A feature flag describes which behavior is enabled:

- Off: all requests use the current behavior.
- Internal: only internal users/services are allowed to use the new behavior.
- Cohort: a selected group of testers or tenants.
- Percentage: a deterministic share assigned to the new behavior.
- Full: all eligible requests use the new behavior.
- Archived: the flag has been removed from code and the management system.

A flag may have additional states or more complex targeting rules. What matters is that the policy is clearly defined, has an owner, and is auditable.

### 2.3. Deployment and feature exposure matrix

| Deployment | Feature flag | Outcome |
|---|---|---|
| V1 | Off | Old version, old behavior |
| V2 | Off | New code deployed, but new behavior not yet enabled |
| V2 | Internal | Only internal users use new behavior |
| V2 | Cohort/Canary | A selected group uses new behavior |
| V2 | Full | New behavior open to all eligible targets |
| V1 | On | May fail if V1 lacks the flag's code/contract |

The final row `V1 + On` is one reason compatibility must be managed. If the image is rolled back to V1 while the flag remains enabled, flag evaluation may lack a corresponding code path or V1 may not understand the new schema.

### 2.4. Dual-axis model

~~~mermaid
flowchart TD
    A["Build immutable V2 artifact"] --> B["Deploy V2 with new behavior OFF"]
    B --> C["Rolling Update replaces V1 Pods"]
    C --> D{"All V2 Pods healthy?"}
    D -->|No| E["Pause / rollback Deployment"]
    D -->|Yes| F["Verify V2 with old behavior"]
    F --> G["Enable internal cohort"]
    G --> H{"Business and reliability gates pass?"}
    H -->|No| I["Disable flag / investigate"]
    H -->|Yes| J["Increase exposure gradually"]
    J --> K{"Full exposure and stability gates pass?"}
    K -->|No| I
    K -->|Yes| L["Promote behavior"]
    L --> M["Remove temporary flag after cleanup release"]
~~~

Separating the two axes lets the team know what they are testing. First verify V2 can run stably with the old behavior; only then test the new behavior under controlled traffic.

## 3. How does Rolling Update work?

### 3.1. Deployment and ReplicaSet

When the image or Pod template changes, Kubernetes creates a new ReplicaSet and adjusts replica counts between the old and new ReplicaSets according to the RollingUpdate strategy.

Key fields:

- `replicas`: desired number of Pods.
- `maxSurge`: number of Pods allowed above desired replicas during rollout.
- `maxUnavailable`: maximum number of Available Pods allowed to be missing below desired replicas.
- `minReadySeconds`: duration a Pod must stay continuously Ready before the Deployment counts it as Available.
- `progressDeadlineSeconds`: maximum time without progress before the Deployment reports rollout stalled.

Readiness determines whether a Pod is eligible to receive traffic through a Service. `minReadySeconds` affects Deployment Available accounting; it does not keep a Pod out of Service endpoints once the Pod is Ready.

### 3.2. Rolling Update is not Canary behavior

Rolling Update replaces Pods in batches. Once a new Pod is Ready, it can receive traffic via the Service. Without a separate routing policy, traffic can be distributed to both old and new Pods according to Service/data plane behavior.

Canary behavior restricts exposure to a specific subset of requests or users. Do not assume `maxSurge: 1` means the candidate only receives 1% of traffic. Pod count and request percentage are two distinct quantities.

### 3.3. Why are feature flags useful during mixed-version periods?

While Rolling Update is in progress, requests can be handled by either V1 or V2 Pods. If feature flags are evaluated consistently and both versions' code is compatible, the team can:

- Deploy V2 while keeping the new behavior Off.
- Let both V1 and V2 process the old behavior.
- Wait for all Pods to move to V2.
- Only then enable the new behavior by cohort.

This reduces the risk of requests within the same workflow hitting two different code paths during the rollout.

However, if V1 is unaware of the flag or V1 and V2 handle the flag differently, mixed-version can still cause inconsistent results. A compatibility plan is needed before enabling the flag.

## 4. What are feature flags and which type should be used?

### 4.1. Release toggle

A release toggle hides behavior that is not yet ready. It allows deploying code first and turning it on after verification.

Examples:

- Checkout V2 is deployed but not yet turned on.
- A new API has a new handler, but the route still uses the old behavior.
- A new pricing engine is loaded, but not yet applied to real transactions.

Release toggles typically have a short lifespan and must be removed after rollout completes.

### 4.2. Experiment toggle

Experiment toggles split cohorts to compare product behavior or outcomes. They require deterministic assignment, clear metrics, and avoidance of cross-group contamination.

Do not use experiment assignment as access control. Users in an experiment must still pass authorization for resources.

### 4.3. Operational toggle / kill switch

Operational toggles allow turning off a behavior during an incident:

- Disable new thumbnail generation if workers are overloaded.
- Disable the recommendation engine if a dependency fails.
- Disable a payment route when a provider has an incident.
- Disable background processing that could increase queue lag.

Kill switches must be designed upfront, have safe defaults, and be tested. Not every feature can be turned off without affecting data integrity.

### 4.4. Permission toggles do not replace authorization

Do not use feature flags instead of access control. If a user is not permitted to read another tenant's orders, toggling a flag does not solve that permission check. Authorization must be enforced separately at the application/data layer.

### 4.5. Choosing the right flag type

| Flag type | Purpose | Lifecycle |
|---|---|---|
| Release toggle | Deploy code before enabling behavior | Short, must be cleaned up |
| Experiment toggle | Compare cohorts and outcomes | Tied to experiment |
| Operational toggle | Disable behavior during operational incidents | Can be longer-lived, needs an owner |
| Permission toggle | Control access permissions | Should not be used as primary authorization |

## 5. Designing a state machine for combined releases

A release can use the following states:

1. `PREPARED`: artifact, flag, and policy have been prepared.
2. `DEPLOYING_DISABLED`: Rolling Update brings up V2 with new behavior Off.
3. `INFRA_VERIFIED`: V2 Pods are Ready/Available, and smoke tests and runtime gates pass.
4. `INTERNAL_ENABLED`: new behavior is open only to internal users.
5. `CANARY`: open to a small cohort/percentage.
6. `RAMPING`: exposure increased through checkpoints.
7. `FULL_EXPOSURE`: new behavior open to all eligible targets.
8. `STABILIZING`: observing the stability window and business cycles.
9. `ACCEPTED`: release is accepted.
10. `CLEANUP`: remove the flag and old code paths in a subsequent release.

Failure states can be `PAUSED`, `ABORTED`, or `ROLLED_BACK`. Each transition requires a clear owner, metric, timeout, and condition.

### 5.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> DEPLOYING_DISABLED
    DEPLOYING_DISABLED --> INFRA_VERIFIED: rollout and smoke pass
    DEPLOYING_DISABLED --> PAUSED: pod or infra failure
    PAUSED --> DEPLOYING_DISABLED: retry after fix
    PAUSED --> ROLLED_BACK: deployment rollback
    INFRA_VERIFIED --> INTERNAL_ENABLED
    INTERNAL_ENABLED --> CANARY
    CANARY --> RAMPING: gates pass
    CANARY --> PAUSED: behavior regression
    RAMPING --> RAMPING: next step passes
    RAMPING --> PAUSED: guardrail fails
    RAMPING --> FULL_EXPOSURE: all steps pass
    FULL_EXPOSURE --> STABILIZING
    STABILIZING --> ACCEPTED: business and reliability pass
    STABILIZING --> PAUSED: regression
    PAUSED --> ROLLED_BACK: disable flag or restore image
    ACCEPTED --> CLEANUP
    CLEANUP --> [*]
~~~

### 5.2. Transitions must not be merged

Do not automatically transition from `DEPLOYING_DISABLED` to `FULL_EXPOSURE` simply because the Kubernetes Deployment is Available. Healthy infrastructure is a necessary condition, but it does not prove the new behavior is correct.

Similarly, good business metrics at 1% traffic do not automatically allow scaling down old Pods if the Rolling Update is incomplete or mixed-version compatibility has not been proven.

## 6. Safe deployment sequence

### 6.1. Pre-release preparation

- Identify new behavior and fallback behavior.
- Define flag owner, key, default, and expiration.
- Define infrastructure and business metrics.
- Determine whether old and new versions can run together.
- Verify database schemas and event contracts.
- Verify config/secret compatibility.
- Prepare kill switch and rollback runbook.
- Define internal groups/cohorts and assignment method.
- Define retention time for the flag and old ReplicaSets.

### 6.2. Deploy V2 with behavior Off

1. Build an immutable artifact.
2. Verify image digest, scan, and provenance.
3. Deploy using Rolling Update.
4. Keep the flag Off.
5. Observe startup, readiness, restarts, resources, and Deployment Available status.
6. Run smoke tests on the old behavior.
7. Verify all Pods are running V2 before turning on the flag if required by policy.

During this phase, requests still run on the old behavior even though the new binary already contains the new code. This validates runtime, dependencies, and configuration before putting new logic into the production path.

### 6.3. Enable internally first

Enable the flag for verified internal groups:

- QA.
- Internal tenants.
- Synthetic accounts.
- Service test runners.

Do not trust self-declared client headers as proof of internal status. Cohort assignment must be based on verified identity and server-side policy.

### 6.4. Open Canary and ramp gradually

Example progression:

| Step | Candidate cohort/traffic | Condition |
|---|---:|---|
| Internal | Internal group | Smoke and functional tests pass |
| Canary 1 | 1% | Errors/latency do not exceed hard gates |
| Canary 2 | 5% | Sufficient samples and stable dependencies |
| Canary 3 | 10% | Business outcomes pass |
| Canary 4 | 25% | No regression by segment |
| Canary 5 | 50% | Capacity and downstream still have headroom |
| Full | 100% | All gates and owner approval pass |

Percentages are examples. For low-traffic services, 1% may not provide enough samples; for critical services, cohorts by tenant or region may be needed instead of random percentages.

### 6.5. Close the release

After full exposure:

- Wait through the stability window.
- Verify business cycles.
- Confirm no mixed-version Pods remain if required.
- Evaluate the rollback window.
- Retain old images/revisions and appropriate flag state.
- Clean up the flag only after the new behavior is stable and old code is no longer needed.

## 7. Sample Kubernetes Deployment

Example Deployment for `orders-api`. The feature flag is configured Off by default and read from a flag service or secure runtime configuration. This illustrative example contains no real credentials.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
  labels:
    app: orders-api
spec:
  replicas: 6
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        release-track: stable
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: FEATURE_CHECKOUT_V2_DEFAULT
              value: "false"
            - name: RELEASE_ID
              value: "orders-2026-11"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Adjust values to fit the workload. The default variable is only a safe fallback for code when the flag service has not returned a policy; it should not be the sole place to manage cohorts or permissions.

### 7.1. Flag evaluation example

~~~python
def checkout(request):
    principal = authenticate(request)
    authorize_checkout(principal, request.tenant_id)

    enabled = feature_flags.evaluate(
        key="checkout-v2",
        subject=principal.subject,
        tenant=principal.tenant_id,
        environment="production",
        default=False,
    )

    if enabled:
        return checkout_v2(request)

    return checkout_v1(request)
~~~

The pseudocode shows authentication and authorization running independently of the flag. The flag selects behavior after the caller has already been permitted to use checkout.

### 7.2. What if the flag service fails?

Define defaults per flag:

- Release flags: typically fall back to Off to preserve known behavior.
- Experiment flags: can fall back to the control behavior.
- Operational kill switches: must be designed to turn off behavior if the flag service fails or on emergency command.
- Permission-sensitive behavior: do not rely on flags; authorization must fail closed by policy.

Not all flags share the same default. Document failure modes, cache TTLs, and handling for flag service timeouts.

## 8. Compatibility while old and new Pods coexist

### 8.1. API contract

During a Rolling Update, V1 and V2 may receive requests concurrently. If V2 changes responses or events in a way V1 consumers do not understand, mixed-version can cause errors.

You must:

- Maintain API backward compatibility during the rollout window.
- Add new fields in a way old consumers can ignore.
- Never silently change the semantics of existing fields.
- Version event contracts when necessary.
- Account for older mobile/clients if they outlive server releases.

### 8.2. Database schema

Use expand-contract:

1. Add new schema compatible with V1.
2. Deploy V2 capable of reading/writing both old and new schemas.
3. Backfill data.
4. Verify and switch the read path.
5. Keep the old schema during the rollback window.
6. Contract in a separate release.

Do not enable the flag so V2 writes a schema V1 cannot read while V1 Pods still exist or rollback may be needed.

### 8.3. Dual-write and consistency

If the new feature must write both old and new fields, dual-write requires clear transaction or consistency mechanisms. Monitor mismatches. Backfills must not overwrite newer updates created during rollout.

### 8.4. Cache and session

- Version cache keys if formats change.
- Keep sessions compatible between V1/V2.
- Prevent requests in the same workflow from crossing versions and losing state.
- Define cache invalidation when flags change.
- Do not use local in-memory state as the source of truth for flags or business state.

### 8.5. Events and background workers

A V2 producer may emit new events while V1 consumers are still running. Ensure old consumers can ignore new fields or preserve the old schema during the transition. For incompatible events, deploy supporting consumers before producers or use versioned topics/adapters.

## 9. Flag targeting and deterministic assignment

### 9.1. Target by subject or tenant

Flags can target by:

- Verified user ID/subject.
- Verified tenant ID.
- Internal group.
- Region.
- Environment.
- Server-verified request attribute.
- Release cohort.

Do not use client-supplied values if they can be forged to enter a cohort.

### 9.2. Sticky assignment

A user should experience consistent behavior throughout a workflow. Deterministic hashing using release ID and subject can be used:

~~~text
bucket = hash(release_id + subject_id) mod 100
candidate = bucket < rollout_percentage
~~~

Protect subject IDs, control salt/algorithm changes, and ensure assignment remains stable across the evaluation window. If assigning by tenant, the whole tenant shares the same behavior to avoid inconsistencies between users in the same business workflow.

### 9.3. Segment analysis

Track results by route, tenant tier, region, client version, and transaction type. Do not look only at overall metrics. A feature may fail only for tenants with large data volumes or a specific payment provider.

### 9.4. Flag cache

Flag SDKs often cache policies to avoid calling a remote service on every request. Define:

- TTL.
- Refresh interval.
- Behavior when refresh fails.
- Convergence time across Pods.
- How to force refresh / trigger kill switch.
- Stale metric policy.
- Config versioning method.

If Pods cache different flag states for too long, users may observe inconsistent behavior. Use TTLs and propagation strategies suited to the risk level.

## 10. Separating health gates from business gates

### 10.1. Infrastructure gate

Before turning on new behavior, check:

- Pod startup and readiness.
- Deployment updated/ready/available replicas.
- Restart count.
- CPU/memory and throttling.
- Network connectivity.
- Dependency health.
- Error rate of the old behavior running on V2.
- Logs/traces and security policies.

### 10.2. Behavior gate

After enabling the flag, check:

- Business success rate.
- Conversion/completion.
- Duplicate transactions.
- Data consistency.
- p95/p99 latency of the new code path.
- Errors by route/tenant.
- Downstream call volume.
- Feature-specific metrics.

### 10.3. Do not use one signal for both

A Pod being Ready only proves the Pod's readiness contract passed; it does not prove checkout V2 is correct. Good business metrics do not prove an image is secure or free of memory leaks.

Maintain two dashboards or two metric groups, but link them with the same release ID and flag state so root causes can be investigated.

## 11. Observability and automated conditions

### 11.1. Metrics by deployment revision

Monitor:

- Desired, updated, ready, and available replicas.
- Pod Pending/CrashLoopBackOff.
- Startup/readiness/liveness failures.
- Restart count.
- Image digest and revision.
- Rollout duration.
- Resource saturation.

### 11.2. Metrics by flag variant

Monitor:

- Request count by variant.
- Error rate.
- p95/p99 latency.
- Business success/failure.
- Cohort sample count.
- Flag evaluation errors.
- Stale configuration.
- Downstream usage.
- Data mismatches or duplicates.

### 11.3. Release gate

A gate may require:

- Infrastructure health passes.
- Minimum samples reached.
- Errors and latency below threshold.
- No business outcome regression.
- No critical security/data issues.
- Stable/candidate compatibility intact.
- Rollback path verified.

If metrics are missing or stale, the gate should WAIT/PAUSE rather than automatically treating it as PASS.

### 11.4. Correlation

Logs and traces should include:

- Release ID.
- Image digest or deployment revision.
- Feature flag key.
- Variant.
- Environment.
- Route/region.
- Controlled cohort labels.

Do not put raw user IDs or tokens into metric labels. Pseudonymous subject references can be used in traces/audits with restricted access.

## 12. Kill switches and two-layer rollback

### 12.1. When only the new behavior fails

If the V2 runtime is healthy but the new feature degrades business metrics:

1. Stop increasing exposure.
2. Turn off the flag or return the candidate cohort to control.
3. Confirm flag propagation across Pods.
4. Verify new requests use the old behavior.
5. Monitor metric recovery.
6. Keep V2 running with old behavior for investigation.
7. Do not roll back the Deployment if the runtime remains stable.

This is a behavior rollback. It is usually faster than replacing Pods, but only works if the old behavior still exists and data remains compatible.

### 12.2. When runtime or image fails

If V2 Pods crash, lack dependencies, leak resources, or fail Readiness:

1. Pause rollout.
2. Use Deployment rollback to the previous revision.
3. Verify the old ReplicaSet and Pod Ready state.
4. Keep the feature flag in a safe state.
5. Check config/schema compatibility.
6. Confirm Service routes are stable.

Do not wait for a flag toggle to fix startup or image errors.

### 12.3. When both fail together

You may need to:

- Turn off the feature flag.
- Roll back the Deployment.
- Route back to the stable backend.
- Throttle traffic.
- Stop workers or queue consumers.
- Run a forward-fix or data repair.

Order depends on dependencies and data compatibility. Do not roll back the image if old code cannot read newly written data.

### 12.4. Kill switches must be tested

Before release, rehearse:

- Who has permission to turn it off?
- How long does a flag change take to reach all Pods?
- How do Pods behave if they cannot reach the flag service?
- How long does stale cache persist?
- Do background jobs read the same flag?
- Are there in-flight side effects running?
- Do consumers or schedulers need to be stopped?
- Is there a metric proving the behavior has turned off?

An untested kill switch is not a verified recovery mechanism.

## 13. Coordination scenarios and decisions

| Scenario | Deployment action | Flag action |
|---|---|---|
| V2 Pod not Ready | Pause/roll back Rolling Update | Keep Off |
| V2 Pod healthy, smoke test passes | Continue rollout or keep V2 | Off or Internal |
| V2 feature causes business errors | Keep V2 image if runtime is healthy | Turn flag Off |
| V2 feature performs well internally | No image change needed if stable | Open Canary |
| Canary latency regression | Keep Pods if no infra issue | Reduce/disable exposure |
| Memory leak in V2 | Roll back Deployment | Turn flag Off before or simultaneously |
| New schema incompatible with V1 | Stop rollout/promotion per plan | Keep behavior from writing new schema |
| Flag service unavailable | Pods continue running per defined fail mode | Safe fallback |
| Need runtime dependency fix | Build new artifact and Rolling Update | Keep flag Off |
| Full rollout stable | Retain revision per retention policy | Full exposure then cleanup |

## 14. Feature flag governance and technical debt

### 14.1. Each flag needs metadata

- Key/name.
- Purpose and flag type.
- Owner.
- Created date.
- Expiration/removal target.
- Default value per environment.
- Targeting rules.
- Associated Release ID.
- Kill switch behavior.
- Associated metrics/alerts.
- Affected dependencies or code paths.

### 14.2. Flag lifecycle

A release flag should follow a lifecycle:

1. Created.
2. Used in code with a safe default.
3. Enabled internally.
4. Canary/ramp.
5. Fully enabled.
6. Cleanup old code path.
7. Deleted from the flag service.

Do not let flags at full exposure persist indefinitely. Numerous stale flags multiply the combinations of behaviors needing testing and create confusion during incidents.

### 14.3. Ownership and approval

Only authorized owners or roles may change production flags. Important changes require auditing:

- Who changed it.
- Which flag.
- Before/after values.
- Environment.
- Targeting rules.
- Reason and release.
- Timestamp.
- Approval or incident reference.

### 14.4. Do not use flags to mask an incomplete deployment

If new code lacks a dependency or schema, keeping the flag Off does not make the image safe. V2 still runs startup paths, module initialization, background schedulers, or migration hooks. These parts must be verified even when the new behavior is off.

## 15. Lab exercise: Rolling Update with `checkout-v2` flag

### Objectives

Deploy `orders-api` V2 using Rolling Update while keeping `checkout-v2` Off. Once all V2 Pods are healthy, enable the feature for internal users, Canary with increasing percentages, and practice two types of rollback: behavior rollback via flag and infrastructure rollback via Deployment revision.

### Prerequisites

- Test Kubernetes cluster.
- `orders-api` V1 and V2 with separate image digests.
- 4-replica Deployment.
- Service and Ingress.
- Feature flag service or audited mock.
- Deployment and business metrics dashboards.
- Synthetic checkout tests.
- V1/V2 compatible database schema.
- Separate permissions for Deployment rollback and flag modification.

### Scenario A — Deploy code with behavior Off

1. Confirm V1 is serving and baseline metrics are stable.
2. Build/publish V2 with `checkout-v2` defaulting to Off.
3. Update the Deployment image digest.
4. Use Rolling Update with appropriate `maxSurge` and `maxUnavailable`.
5. Observe new Pods, readiness, restarts, and available replicas.
6. Run smoke tests for old behavior on V2.
7. Confirm `checkout-v2` remains Off across all cohorts.
8. Record rollout duration and peak resource usage.

Question: What has been verified when V2 runs with the flag Off? Which behavior risks remain unverified?

### Scenario B — Internal and Canary

1. Enable the flag for the QA/internal cohort.
2. Run synthetic checkout and verify business outcomes.
3. Open candidate to 1% traffic or a small cohort.
4. Wait for minimum samples and observation window.
5. Check errors, latency, payment success, and duplicate orders.
6. Increase to 5%, 10%, 25% per gates.
7. Maintain stable behavior as control as long as needed.
8. Open to 100% only with sufficient evidence.

### Scenario C — Behavior rollback

1. Simulate `checkout-v2` producing business errors.
2. Halt exposure increases.
3. Turn off `checkout-v2`.
4. Confirm all Pods use V1 behavior.
5. Measure flag propagation time.
6. Monitor business metric recovery.
7. Keep Deployment V2 running for investigation.

### Scenario D — Infrastructure rollback

1. Simulate V2 having a memory leak or readiness failure.
2. Keep the feature flag Off.
3. Pause rollout.
4. Roll back Deployment to the V1 revision.
5. Confirm V1 Pods are Ready and Service is stable.
6. Check schema/config compatibility.
7. Record rollback time and root cause.

### Scenario E — Cleanup

1. Once V2 is accepted, fully enable the flag.
2. Wait through the stability window and business cycles.
3. Confirm no old code paths require rollback.
4. Remove the flag in the next release.
5. Delete old targeting rules.
6. Update documentation and audit records.
7. Retain images/revisions per retention policy.

### Result log table

| Phase | Deployment version | Flag state | Candidate exposure | Pod Available | Error/business metric | Decision |
|---|---|---|---|---:|---|---|
| Baseline | V1 | Off | 0% |  |  |  |
| Deploy disabled | V1/V2 | Off | 0% |  |  |  |
| Infra verified | V2 | Off | 0% |  |  |  |
| Internal | V2 | Internal | Internal |  |  |  |
| Canary 1 | V2 | 1% | 1% |  |  |  |
| Canary 2 | V2 | 5% | 5% |  |  |  |
| Ramp | V2 | 25% | 25% |  |  |  |
| Full | V2 | Full | 100% |  |  |  |
| Behavior rollback | V2 | Off | 0% |  |  |  |
| Infra rollback | V1 | Off | 0% |  |  |  |

### Analysis questions

- Why can deploying V2 with the flag Off still cause runtime errors?
- When should a flag rollback be used, and when must a Deployment rollback be used?
- Why does `maxSurge` not equal Canary percentage?
- If V1 and V2 run concurrently, how consistent must flag evaluation be?
- If V2 has written a new schema, can V1 safely roll back?
- If the flag service loses connectivity, what is the default behavior?
- How do you prove a kill switch has reached every Pod?
- Why do flags not replace authorization?
- When is it safe to clean up a release flag?
- Which metrics belong to the infrastructure gate and which belong to the business gate?

### Completion criteria

- Deploy V2 via Rolling Update while new behavior remains Off.
- Verify Pod readiness and smoke tests independently of the flag.
- Enable the flag for internal/cohorts per policy.
- Increase exposure based on samples and guardrails.
- Observe deployment metrics and behavior metrics separately.
- Successfully execute behavior rollback via flag.
- Successfully execute infrastructure rollback via Deployment.
- Demonstrate data/API compatibility during mixed-version.
- Have flag owner, expiration, and cleanup plan.
- Maintain release evidence and audit logs for flag changes.

## 16. Checklist before combining Rolling Update and feature flags

- [ ] Artifact V2 is built once and identified by digest.
- [ ] New behavior has a safe default of Off.
- [ ] Flag has owner, purpose, type, and expiration.
- [ ] Flag targeting is based on verified identity/tenant.
- [ ] Feature flag does not replace authorization.
- [ ] V1/V2 are compatible during mixed-version periods.
- [ ] Database schema uses expand-contract if needed.
- [ ] Events, caches, and sessions are compatible.
- [ ] Background workers and schedulers also honor flag policy.
- [ ] Flag service timeouts/caches/fail modes are defined.
- [ ] RollingUpdate `maxSurge`/`maxUnavailable` fit capacity.
- [ ] Startup/readiness/liveness probes accurately reflect health.
- [ ] V2 with flag Off passes smoke tests.
- [ ] Infrastructure gates and business gates are separated.
- [ ] Cohort assignment is deterministic.
- [ ] Minimum samples and observation windows are set.
- [ ] Metrics are segmented by deployment revision and flag variant.
- [ ] Kill switch is rehearsed and propagation measured.
- [ ] Both behavior rollback and infrastructure rollback runbooks exist.
- [ ] Data compatibility is checked prior to rollback.
- [ ] Old ReplicaSets/images are retained per policy.
- [ ] Flag cleanup is scheduled with an owner.
- [ ] Production flag changes are audited.

## 17. Self-assessment

Learners complete this lesson when they can deploy V2 to a cluster via Rolling Update while new behavior remains Off, prove V2 infrastructure works with old behavior, and then open the feature by cohort and guardrails. Learners must distinguish when simply disabling a flag suffices versus when an image/Deployment rollback is required.

**Mistakes to avoid:** enabling a flag before new Pods are stable; treating Pod Ready as proof that new behavior is correct; treating `maxSurge` as traffic percentage; using flags to replace authorization; letting V1 read incompatible new schemas; letting Pods cache different flag values for too long; and leaving old release flags indefinitely.

The end result is a release process that separates two risks: Rolling Update controls runtime and Pod changes, while feature flags control when and to whom new behavior is exposed. As a result, teams can verify infrastructure first, roll out behavior on evidence, shut off bad behavior quickly when needed, and roll back images when the runtime truly has an issue.
