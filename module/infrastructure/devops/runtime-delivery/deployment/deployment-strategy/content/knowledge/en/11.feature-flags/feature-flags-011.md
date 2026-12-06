# Distinguishing Flag Shutoff from Artifact Rollback or Reverting Written Data

> **Lesson Scope:** Feature Flags in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson helps distinguish three operations often lumped together under "rollback": turning off behavior via a feature flag, reverting to a known-good application artifact, and recovering mutated data. The focus is picking the right measure by incident root cause, understanding each measure's limits, and coordinating safely on Kubernetes or the cloud.

## 1. Why Distinguish Three Types of Rollback?

When a new version triggers an incident, operations teams want the system back in its pre-release state as fast as possible. However, a release may simultaneously touch code, flag configurations, database schemas, business data, queued messages, and external service states. A single action rarely reverses all of those changes.

Distinguish three groups of actions:

1. **Turning off a feature flag:** halts a behavior or code branch gated by the flag. The running artifact may remain the new version.
2. **Artifact rollback:** reverts the application to a prior image/package/revision. Flag configurations may stay unchanged, and already-created data or side effects do not vanish automatically.
3. **Data recovery or compensation:** repairs, restores, or issues compensating transactions for already-written data mutations. This may require database restore, point-in-time recovery, tested reverse migrations, or dedicated compensation workflows.

Suppose `checkout` releases `v2` with a new fee calculation feature:

- If the new algorithm is wrong while `v1`/`v2` base code runs stably, flipping the flag off immediately returns requests to legacy logic without swapping images.
- If `v2` also has a bug in authentication middleware or connection handling, flipping the pricing flag off does not fix the underlying bug; artifact rollback or a forward fix is needed.
- If `v2` already wrote incorrect totals onto orders, flipping the flag off only stops creating more bad rows—it does not fix already-written orders.
- If `v2` already emitted payment messages or called external partners, rolling back the image does not recall those messages or external transactions either.

~~~text
                    INCIDENT DETECTED
                          |
                          v
                 Identify fault scope
                          |
          +---------------+----------------+
          |               |                |
          v               v                v
    New behavior     Code/runtime       Corrupt data
    gated by flag    bug outside flag   or side effects
          |               |                |
          v               v                v
      DISABLE          ARTIFACT         DATA REPAIR /
       FLAG            ROLLBACK         COMPENSATION /
          |               |                RESTORE
          +---------------+----------------+
                          |
                          v
                 Verify system and
                  data stability
~~~

**Flag disablement, artifact rollback, and data recovery are three distinct decisions.** They may need to be coordinated during one incident, yet none replaces the others.

## 2. What Does a Feature Flag Control?

A feature flag is a configuration condition allowing an application to pick behavior at runtime. Flags can toggle a feature, choose an implementation, limit user access, or control operational modes.

Example:

~~~text
Request
  |
  v
Application v2
  |
  +---- checkout.new-pricing = OFF ---> Legacy pricing logic
  |
  +---- checkout.new-pricing = ON ----> New pricing logic
~~~

A single artifact can execute two different code branches depending on flag evaluation. This allows rapid impact mitigation without rebuilding or redeploying, provided the flag system supports runtime updates and the application picks them up.

### 2.1. Common Flag Types

| Flag Type | Purpose | Lifecycle and Risks |
| --- | --- | --- |
| **Release flag** | Hide new feature when code deploys prior to launch | Needs expiry date and cleanup after stabilization |
| **Operational / kill switch** | Shut off behavior causing load, errors, or side effects | Must work quickly, reliably, and have fallback operational paths |
| **Experiment flag** | Split cohorts to test behavior variations | Keep cohort assignment stable and analytics clean |
| **Permission / entitlement flag** | Control access or feature tiers | Design securely; never use client-side flags as sole security boundary |
| **Migration flag** | Select read/write source or implementation during transition | Control consistency and maintain a retirement plan |
| **Configuration flag** | Tune operational parameters | Requires validation, auditing, and valid value bounds |

Not every flag makes a safe kill switch. Flags gating payments, access control, or security rules need clear fail-safes. When configs cannot be read, default behavior must align with risk—for instance, access checks should fail closed instead of granting access.

### 2.2. Flags Do Not Remove New Code from the Artifact

When a flag is OFF, the new branch still lives inside the binary/container image and still gets deployed. It can still:

- Initialize dependencies or connection pools.
- Load new schemas or configuration.
- Run background workers if workers skip checking the same flag.
- Emit new metrics, logs, or caches.
- Execute code paths ahead of the flag check.
- Harbor bugs in components outside flag coverage.

Map out exactly where flags sit in execution flows and every component depending on them.

## 3. Disabling a Flag Is Not Artifact Rollback

### 3.1. Disabling a Flag: Runtime Behavior Switch

Turning off a flag usually works when:

- The bug is isolated to a clearly bounded feature.
- The legacy code branch remains present and tested.
- Both branches stay compatible with current schemas, APIs, and data.
- Flags evaluate server-side and propagate quickly enough.
- Feature side effects stop cleanly without restarting the service.

Example configuration:

~~~yaml
featureFlags:
  checkout:
    newPricing:
      enabled: false
      reason: "Incident INC-2041: price calculation mismatch"
      updatedBy: "release-operator"
~~~

This is illustrative config, not a standard vendor schema. Real systems store flags in control planes, config databases, or dedicated flag services.

### 3.2. Artifact Rollback: Replacing the Application Version

Artifact rollback is needed when bugs reside in packaged code or build configuration of the new release and cannot be resolved fully by turning off a flag.

Examples:

- Middleware breaks authentication across all endpoints.
- A new runtime introduces a memory leak.
- A dependency upgrade contains a bug.
- Pod startup or graceful shutdown behaves incorrectly.
- Flag evaluator or bootstrap code crashes before flags can even be read.
- Multiple code paths break from a shared foundation change.

Artifact rollback reverts a Deployment to an earlier image/revision, flips Blue-Green routing back to the old environment, or redeploys a known-good package.

### 3.3. Impact Comparison

| Criterion | Disable Flag | Artifact Rollback |
| --- | --- | --- |
| Changes running code? | Not necessarily | Yes |
| Requires building a new image? | Usually no | No if reusing prior artifact; may require pipeline redeploy |
| Time to take effect | Can be fast if config propagates well | Depends on rollout, startup, routing, and draining |
| Scope | Behavior branch guarded by the flag | Entire replaced artifact/revision |
| Fixes already-written data? | No | No |
| Fixes bugs outside the flag branch? | No | Potentially, if bug belongs to the new artifact |
| Risks | Flag misses some instances or fails to cover all side effects | New schema/config may be incompatible with old artifact |
| Key precondition | Legacy branch stays safe and data-compatible | Old artifact remains available and parses current state |

Turning off a flag can serve as initial containment followed by artifact rollback. However, if the flag service itself is broken or code crashes before reading flags, never rely solely on a kill switch.

## 4. Data Recovery Is a Separate Problem

### 4.1. Why Data Does Not Automatically Revert

Suppose `v2` changes total calculation and writes results to the database, and the bug surfaces 15 minutes later. Turning off the flag stops computing totals with the broken formula; rolling back the image restores `v1` code. Yet orders already persisted with wrong totals remain in the database.

Databases hold committed state—they do not know a prior release introduced bad logic. Likewise, published messages, sent emails, fired webhooks, and settled payments each follow their own lifecycles.

~~~text
Before release:
DB: order-100 = 100,000 VND

v2 + flag ON:
DB: order-101 = 120,000 VND (valid)
DB: order-102 = 150,000 VND (wrong due to bug)

Disable flag:
New requests use legacy logic
DB order-102 remains 150,000 VND

Artifact rollback:
Application runs v1
DB order-102 remains unfixed

Data repair / compensation:
Reconcile, compute accurate price, apply audited adjustment
DB and ledger return to valid business state
~~~

### 4.2. Data Recovery Options

| Option | When Appropriate | Notes |
| --- | --- | --- |
| **Forward fix** | New code needs patching while schema/data moved forward and app rollback is unsafe | Ship a fix compatible with current state |
| **Compensating transaction** | External side effects or ledger entries need balancing business adjustments | Must be idempotent, auditable, and approved by business owner |
| **Data repair script** | Exact bad records identified with clear correction rules | Require dry-run, backups, batching, checkpoints, and post-run checks |
| **Point-in-time recovery (PITR)** | Need to restore DB to pre-incident timestamp | Risks losing valid transactions after that timestamp; needs replay/merge plan |
| **Backup restore** | Widespread corruption where other options fail | Assess RPO/RTO, consistency, and downstream systems |
| **Reverse migration** | Migration explicitly built and tested to be reversible | Not every migration can safely reverse |

Never improvise an untested rollback migration command mid-incident without checking newly created rows. Reverse migrations can drop data, truncate values, or break other consumers.

### 4.3. Separating Database Rollback from Application Rollback

Application rollback swaps code/images. Database recovery alters persisted storage state. Both can proceed independently on separate timelines.

For example, if `v2` added a new column while keeping `v1` compatible, you can roll back the application while keeping the expanded schema—far safer than dropping the column immediately. If `v2` wrote a new format `v1` cannot read, ship a forward fix or transform data before returning to `v1`.

## 5. Classifying Incidents to Choose Actions

Before acting, determine which layer broke and whether data was touched.

| Scenario | Disable Flag | Artifact Rollback | Data Recovery |
| --- | --- | --- | --- |
| New feature renders bad UI without data changes | Usually sufficient | Likely unnecessary | No |
| New algorithm miscalculates prices on new requests | Stop new occurrences via flag; check all write paths | Needed if base code also has bugs | Repair wrongly persisted transactions |
| `v2` middleware breaks entire API | Insufficient if flag misses middleware | Usually required | Depends on impact |
| `v2` writes new schema `v1` cannot read | Can stop new writes | Only if compatible or after data conversion | May need forward migration/repair |
| New worker sends duplicate messages | Disable worker flag/consumer and halt producer | Roll back worker if needed | Reconcile processed messages and side effects |
| `v2` double-charges payment provider | Kill switch stops new charges | Roll back code if needed | Reconcile/refund/compensate duplicates |
| Flag service disconnects | Rely on designed fallback; never assume flag is off | Roll back per runbook if needed | Based on actual impact |
| Security bug in shared code path | Flag shutoff likely insufficient | Emergency hotfix/rollback | Remediate affected data/permissions |

A single incident may require all three: turn off the flag to stop more bad transactions, roll back the artifact for a base bug, and execute compensation for transactions already emitted.

## 6. Designing Reliable Kill Switches

### 6.1. Kill Switches Need Clear Scope

A well-designed kill switch defines:

- Which behavior stops.
- Which endpoints, workers, consumers, and scheduled jobs are covered.
- Server-side vs. client-side evaluation.
- Propagation time to every instance.
- Default value if the control plane becomes unreachable.
- Who can toggle and who approves.
- How to verify complete cessation.

Example flag configuration for exports:

~~~yaml
featureFlags:
  reports:
    asyncExport:
      enabled: true
      default: false
      owner: reporting-team
      expiresAt: "2026-12-31"
      killSwitch: reports.export.disabled
~~~

This is an illustrative model. Avoid creating two flags with conflicting meanings without explicit precedence. A dedicated kill switch should normally outrank release flags or experiment assignments.

### 6.2. Fail-Safes and Default Values

If the flag provider disconnects, apps can:

- Use the last cached value.
- Use a bundled default value.
- Fail closed for sensitive behaviors.
- Pause a feature if a safe state cannot be verified.

No single default fits all flags. For low-risk features, last-known-good caches preserve smooth UX. For access or high-risk actions, fail-closed fits better. Kill switches need an operational control path that still works when the primary flag dependency fails.

### 6.3. Propagation Time and Caching

Flipping a flag in the control plane does not update every instance instantaneously. Delays arise from:

- Polling intervals.
- Dropped push/event streams.
- Cache TTLs.
- Local SDK caches.
- Disconnected instances.
- Batch config reloads in workers.
- Client apps holding stale config.

Measure elapsed time from action until every instance confirms the new state. For urgent kill switches, track per-instance/per-region metrics or acknowledgments.

### 6.4. Never Check Flags Only in the UI

Hiding a frontend button does not prevent clients from calling APIs directly. Enforce flags on the backend or service performing side effects. For security/authorization, enforce true authorization policies; feature flags govern release behavior, never access checks.

## 7. Where to Check Flags in Processing Flows

Place flag checks ahead of side-effect points. Example payment flow:

~~~text
HTTP Request
    |
    v
Authentication / Authorization
    |
    v
Validate request
    |
    v
Evaluate kill switch
    |
    +---- OFF ----> Return pause notice / fallback logic
    |
    v
Calculate charge
    |
    v
Idempotency check
    |
    v
Call payment provider
    |
    v
Persist transaction + publish event
~~~

Checking the flag after calling the payment provider means flipping the flag cannot prevent the charge. Similarly, if a worker consumes messages without enforcing the same policy, side effects keep occurring after the API flag is OFF.

Inventory every execution entry point:

- HTTP/API handlers.
- Background workers and queue consumers.
- CronJobs/schedulers.
- Webhook handlers.
- Event subscribers.
- Batch processors.
- Admin tools and internal APIs.
- Client apps for UI visibility.

## 8. Coordinating Feature Flags with Database Migrations

### 8.1. Expand – Migrate – Contract

To keep flag OFF or older artifacts running safely, transition schemas in stages:

1. **Expand:** add new columns/tables/indexes without deleting old structures.
2. **Deploy compatible code:** app reads/writes compatibly with both old and new schemas.
3. **Enable flag gradually:** turn on new behavior for a small cohort.
4. **Migrate/backfill:** transform data with checkpoints, idempotency, and consistency checks.
5. **Observe:** confirm old/new data match and all consumers understand the schema.
6. **Contract:** drop old structures only after rollback windows close and obsolete flags are retired.

### 8.2. Flag OFF Does Not Reverse Migrations

Suppose `v2` adds a `discount_rule` column and populates it. Turning the flag OFF stops applying the new rule in code, while the column and rows stay intact—usually desirable because keeping expanded schemas makes code rollbacks easy.

If a migration already dropped an old column or changed types incompatibly, flipping a flag off will not restore old structures. Controlled restores or forward migrations are required.

### 8.3. Both Branches Must Understand Current State

Before relying on a flag for fast rollback, verify:

| Question | Why It Matters |
| --- | --- |
| Does the legacy branch read the post-migration schema? | Prevents query/serialization crashes when flag is OFF |
| Does the legacy branch understand newly written values? | Prevents data incompatibility |
| Do older workers parse new messages? | Prevents poison messages or queue backlogs |
| Are caches/sessions versioned? | Prevents deserialization errors |
| Does the flag disable all related producers/consumers? | Stops new records from keeping on flowing |
| Can both branches coexist during transition? | Prevents races and inconsistency |

## 9. Coordinating Flags with Rolling Update, Blue-Green, and Canary

### 9.1. Rolling Update

During Rolling Updates, `v1` and `v2` receive traffic simultaneously. Flags must behave consistently across Pods or evaluate by stable cohort.

If the flag provider propagates slowly, some Pods stay ON while others switch OFF. Monitor flag versions/config revisions per instance and design safe transition semantics.

Disabling a flag stops the feature across both versions if both check the key. If `v1` is unaware of the flag or `v2` caches separately, outcomes can differ.

### 9.2. Blue-Green

Deploy Green with the flag OFF, run smoke tests, shift routing, then enable the flag for a small cohort. If bugs occur, flip the flag OFF first to stop new behavior; if bugs lie outside the flag, route back to Blue.

Verify Blue remains compatible with data Green wrote while active.

### 9.3. Canary

Canary sets the share of requests reaching the new version; feature flags select behavior branches inside that version. Both layers form a rollout matrix:

| Version | Flag | Purpose |
| --- | --- | --- |
| Stable `v1` | OFF | Baseline behavior |
| Canary `v2` | OFF | Verify new artifact before activating feature |
| Canary `v2` | ON for small cohort | Trial new behavior |
| Stable `v1` | ON | Only if `v1` supports it and compatibility is proven |

Never enable a flag for all users purely because Canary Pods look healthy. Apply guardrails across both version and flag cohort.

### 9.4. Traffic Mirroring

Shadow requests can enter new code, yet require a dedicated flag or shadow mode to block side effects. Never assume dropping responses suppresses database writes. Disabling side effects may need enforcement across workers and external integrations as well.

## 10. Kubernetes Implementation Example

### 10.1. Flags in Application Config

A simple lab approach puts flags in a ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-feature-flags
  namespace: demo-flags
data:
  flags.yaml: |
    checkout:
      newPricing:
        enabled: false
      paymentV2:
        enabled: false
~~~

The app can mount the config file:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo-flags
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          volumeMounts:
            - name: feature-flags
              mountPath: /etc/checkout/flags
              readOnly: true
      volumes:
        - name: feature-flags
          configMap:
            name: checkout-feature-flags
~~~

When the ConfigMap updates, volume-mounted files are eventually refreshed by kubelet after a delay. However, the app must actively watch/reload the file to read updated values. Files mounted with `subPath` do not receive these updates. Environment variables from ConfigMaps never update in running processes; a Pod rollout is needed.

Hence ConfigMaps work for lab configs or changes requiring controlled restarts. Production kill switches needing fast response generally require a flag SDK/control plane with push/polling, local caching, and state confirmation.

### 10.2. Patching a ConfigMap in the Lab

~~~bash
kubectl -n demo-flags get configmap checkout-feature-flags -o yaml

kubectl -n demo-flags patch configmap checkout-feature-flags \
  --type merge \
  -p '{"data":{"flags.yaml":"checkout:\n  newPricing:\n    enabled: false\n  paymentV2:\n    enabled: false\n"}}'

kubectl -n demo-flags get pods -l app=checkout
~~~

The patch updates the ConfigMap; it does not prove the app reloaded or requests switched to OFF. Inspect Pod logs/config revisions and send verification requests.

### 10.3. Artifact Rollback Independent of Flags

If bugs live in base code, revert the Deployment to an earlier revision:

~~~bash
kubectl -n demo-flags rollout history deployment/checkout
kubectl -n demo-flags rollout undo deployment/checkout
kubectl -n demo-flags rollout status deployment/checkout --timeout=300s
~~~

`rollout undo` reverts the Pod template to the prior Deployment revision. It does not reset ConfigMaps, control-plane flags, database migrations, or business data. Post-rollback, confirm flags remain in valid states and `v1` Pods handle existing configs and schemas.

## 11. Incident Response Flow: Choosing the Right Sequence

A sound runbook starts with containment, then addresses artifacts and data.

### Step 1 — Assess Impact

- Which features/flags are ON?
- Which versions are serving?
- What share of requests, tenants, and regions is affected?
- Were transactions, messages, or rows written?
- Did external partner side effects fire?
- Is the fault inside the flagged branch or shared components?

### Step 2 — Stop Further Damage

If the bug belongs to flag-gated behavior with a safe fallback:

1. Disable the flag in the control plane.
2. Verify config reaches every instance/worker.
3. Confirm new requests stop entering the broken branch.
4. Halt related jobs/consumers/producers if not controlled by the flag.
5. Monitor error rates and side effects.

If the flag cannot be trusted, the crash occurs prior to flag evaluation, or security risk exists, use other containment such as routing back to stable backends, maintenance mode, scaling workers to 0, or artifact rollback per runbook.

### Step 3 — Decide on Artifact Action

Roll back the artifact when:

- Base errors persist after flag OFF.
- Flags do not cover every faulty code path.
- The new version's runtime/dependencies are unstable.
- Flag mechanics or config propagation cannot be trusted.
- A prior artifact compatible with current data is available.

Before rolling back, confirm image/config/revision, schemas, events, and caches remain compatible. Otherwise consider a forward fix.

### Step 4 — Assess Written Data

- Identify the ON window and which instances applied it.
- Query records created/updated during the impact window.
- Correlate request IDs, transaction IDs, event IDs, and audit logs.
- Reconcile against ledgers or authoritative sources.
- Identify duplicates, gaps, malformed rows, or wrong values.
- Categorize records needing repair, compensation, or restore.

### Step 5 — Recover and Verify

- Execute data repair/compensation under an approved change record.
- Verify idempotency and dry-run outputs.
- Re-run post-action reconciliation.
- Check fresh requests, SLIs, queues, and downstream services.
- Keep the flag OFF until a tested fix ships.
- Record owner and criteria before re-enabling.

## 12. Decision Matrix Template

| Symptom | First Action | Next Action | Never Assume |
| --- | --- | --- | --- |
| Bug isolated to new feature, safe fallback | Disable flag | Observe and investigate | Existing data is already fixed |
| Whole process or middleware fails | Contain / roll back artifact | Forward fix if needed | Flag OFF fixes base bugs |
| Flag OFF yet some Pods execute feature | Check propagation/cache | Restart/reload or re-route per runbook | Control plane update means every instance received it |
| Corrupt data already written | Stop further writes | Repair / compensate / restore | Image rollback reverses data |
| New schema breaks old code | Halt writes or forward fix | Compatible migration / controlled recovery | Code can simply be undone immediately |
| External transactions already sent | Kill switch / containment | Reconcile and compensate with owner | Dropped response means zero side effects |
| Flag provider disconnected | Apply designed fallback | Restore control plane and verify instances | Flag OFF reached runtime |
| Security vulnerability | Block affected access path | Hotfix/rollback, rotate secrets, audit | Release flag replaces authorization |

## 13. Lab: Handling a Feature-Flagged Release

### Goals

- Deploy `v2` with the new feature OFF.
- Enable the flag for a test cohort.
- Simulate a feature bug and disable the flag.
- Simulate a base bug requiring artifact rollback.
- Generate flawed test data and run repair/compensation.
- Verify each action produces a distinct effect.

### Lab Prerequisites

- Test Kubernetes cluster and `kubectl`.
- Namespace `demo-flags`.
- `checkout` `v1`/`v2` app supporting server-side feature flags.
- ConfigMap or simulated flag provider.
- Sandbox database with audit logging.
- Mock payment/email providers—never real systems.
- Dashboard separating version and flag cohort.

### Exercise A — Disabling Flag Without Image Rollback

1. Deploy `v2` with `newPricing` OFF.
2. Confirm `v2` image runs while responses keep legacy logic.
3. Enable `newPricing` ON for a lab cohort.
4. Send representative requests and record version, flag evaluation, and outputs.
5. Inject a pricing calculation error in the new branch.
6. Disable the flag.
7. Confirm all Pods/workers adopt OFF and new requests return to legacy logic.
8. Confirm the image stays `v2`; no new rollout triggered just from flipping the flag.

**Record:** elapsed time from OFF toggle to full instance confirmation, requests that entered the new branch, and created data.

### Exercise B — Artifact Rollback

1. Keep flag OFF.
2. Inject a base bug in `v2`, e.g., middleware breaking the health endpoint.
3. Confirm turning off the flag does not resolve the error.
4. Verify `v1` revision remains compatible with current schemas/configs.
5. Roll back the Deployment to `v1`.
6. Check rollout status, endpoints, and live requests.
7. Verify flag state post-rollback.

**Record:** before/after artifacts, revisions, recovery time, and flag state.

### Exercise C — Data Repair

1. In sandbox, enable the flag and intentionally generate miscalculated records.
2. Disable the flag to halt new bad writes.
3. Query records in the impact window by release ID/time range.
4. Run a dry-run script calculating adjustment amounts.
5. Verify record counts, totals, and idempotency keys.
6. Run compensation or repair in sandbox.
7. Reconcile results and archive audit records.

**Record:** affected row count, fixed count, before/after discrepancy totals, and traceable evidence.

### Exercise D — Flag Provider Disconnection

1. Disconnect the flag provider in lab.
2. Observe the app falling back to last-known-good or configured defaults.
3. Confirm sensitive flags fail closed per policy.
4. Restore the provider and verify config revision sync.
5. Log propagation latency and alerts.

### Lab Log

| Milestone | Artifact | Flag | Data | Action | Evidence |
| --- | --- | --- | --- | --- | --- |
| Baseline | `v1` | OFF | Valid | Baseline | Version/SLI |
| Deploy | `v2` | OFF | Unchanged | Deploy | Image digest |
| Enable | `v2` | ON cohort | New records created | Test | Flag revision |
| Incident | `v2` | ON | Bad data present | Detect | Audit/diff |
| Containment | `v2` | OFF | Old data intact | Disable flag | All instances OFF |
| Artifact recovery | `v1` | OFF | Schema compatible | Roll back code | Rollout status |
| Data recovery | `v1` | OFF | Repaired | Compensation | Reconciliation |
| Verify | `v1` | OFF | Valid | Verify | SLI/audit |

## 14. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating flag shutoff as full rollback | New code stays running and written data remains | Bound flag scope and manage artifact/data separately |
| Assuming image rollback reverts DB | Older code may fail reading new state | Design compatible migrations and data recovery |
| Toggling flags only in frontend | Clients still invoke APIs directly | Enforce checks in backend and side-effecting services |
| Ignoring workers/cron jobs | Background tasks keep emitting side effects | Inventory every consumer and scheduler |
| Provider outage with no defaults | Instances enter undefined states | Design fail-safes, caches, and fallbacks |
| Flipping flag without checking propagation | Some Pods keep feature active | Track config revisions/acks per instance |
| Ignoring already-written data | Corrupt transactions linger post-incident | Audit, reconcile, and compensate |
| Improvising reverse migrations | Data loss or broken consumers | Only run pre-designed, tested reverse migrations |
| Using flags instead of authorization | Users call unauthorized APIs | Keep server-side authorization independent |
| Keeping temporary flags forever | Complexity bloat and dead code branches | Enforce owners, expirations, and cleanup tasks |
| Not auditing flag changes | Difficult root-cause investigation and compliance | Enforce RBAC, audit logs, and change records |
| Re-enabling immediately post-incident | Bugs recur | Re-enable only after fix, tests, approval, and staged rollout |

## 15. Knowledge Self-Check

1. When turning off a feature flag, do running images/containers automatically revert to the previous version?
2. Why doesn't disabling a flag repair wrongly written data?
3. A middleware bug triggers before the app evaluates flags. Is disabling a flag enough?
4. When should you disable a flag first before rolling back an artifact?
5. If `v2` wrote a new schema `v1` cannot read, what must happen before rolling back?
6. Why does updating a ConfigMap not automatically update every running process?
7. Why is hiding a frontend button not a safe kill switch?
8. A worker skips flag checks and keeps processing new messages. What controls must be added?
9. When do you choose compensation over full database restore?
10. Which evidence proves an incident is fully recovered?

**Reference answers:** (1) No, flags only switch behavior branches; (2) committed data does not auto-revert; (3) no, use containment or artifact rollback; (4) when the feature branch causes the bug and fallback is safe, stop further writes before investigating; (5) verify data compatibility, forward-fix/repair, or prepare a restore plan; (6) apps must watch/reload mounted files or receive SDK updates, and env vars never update inside running processes; (7) APIs remain directly callable; (8) halt consumers/producers, enforce flag checks in workers, and manage queues; (9) when individual transactions can be adjusted cleanly via business logic without restoring the whole DB; (10) verified flag propagation, artifact/version, requests/SLIs, data, queues, side effects, and audits.

---

**Operational Principle:** disable flags to stop a behavior, roll back artifacts to swap running code, and run data recovery to fix persisted state. Pick actions based on root cause, check compatibility before reverting versions, and always verify side effects and data after the system stabilizes.
