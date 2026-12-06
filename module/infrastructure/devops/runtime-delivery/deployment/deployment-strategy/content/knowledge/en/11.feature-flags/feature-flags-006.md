# Using a Kill Switch to Disable New Behavior During an Incident

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, feature flags allow enabling or disabling a behavior without redeploying the entire application. A **kill switch** is a flag designed specifically for emergencies: when a new feature causes errors, load spikes, corrupted data, or user impact, authorized operators can rapidly turn off that behavior while the service continues running on its stable processing path.

Kill switches add a layer of control across Recreate, Rolling Update, Blue-Green, and Canary strategies. Teams can halt new application-level behavior while investigating a release, reduce blast radius while preparing a rollback, or leave the current version running if only one function needs disabling. However, a kill switch is only effective when designed, tested, permissioned, and observed before an incident strikes.

## 1. What Is a Kill Switch and What Problem Does It Solve?

A kill switch is a feature flag built to quickly disable a specific behavior. The application evaluates the flag at the feature's execution boundary; when disabled, it bypasses the new branch and switches to a predefined safe behavior.

For example, the checkout service just released a new pricing flow. After enabling it for a slice of users, the team detects orders being charged incorrect shipping fees. Because the new pricing path is gated by `checkout_new_pricing_enabled`, operators can turn off the flag so the application falls back to the stable pricing logic retained in the running build.

A kill switch is useful when:

- New behavior triggers business errors while the app process and infrastructure remain healthy.
- An external integration fails or risks generating duplicate side effects.
- A new algorithm spikes CPU, memory, latency, or database load.
- A subset of users or a region is impacted and needs rapid isolation.
- The team needs investigation time before deciding on a full-version rollback.

A kill switch does not replace rollbacks. It only disables flag-gated behavior; if the release also modified database schemas, core libraries, APIs, or other paths, disabling one feature may not suffice to restore the service.

## 2. Distinguishing Kill Switches from Other Feature Flag Types

Not all feature flags share the same goal or lifespan.

| Flag Type | Purpose | Example | Management Approach |
| --- | --- | --- | --- |
| Release flag | Ship code before wanting to expose the feature to users | Enable new checkout page after testing | Planned removal once release completes |
| Experiment flag | Split cohorts to compare outcomes or run A/B tests | Display two UI variants | Time-bound with test cohorts and exit criteria |
| Ops / Kill switch | Disable behavior during incidents or to shed load | Disable recommendation engine overloading DB | Must have owner, emergency permissions, and drills |
| Permission flag | Control entitlements or access by plan/account | Enable advanced reports for licensed customers | Tied to entitlement model; never replace security authorization |

Kill switches should have names clearly stating the behavior they shut off, such as `checkout_new_pricing_enabled` or `recommendation_engine_enabled`. Avoid vague names like `new_mode`, `flag_17`, or `temporary_switch`, as incident responders must immediately understand the impact of flipping it.

## 3. Designing Safe Fallback Paths When the Flag Is Off

### 3.1. Guard the Right Behavioral Boundary

Place flag checks where they prevent risky execution before side effects occur. For instance, if a new feature calls a payment gateway, check the flag before creating a payment intent or issuing a capture. Disabling the flag after a transaction is sent cannot automatically recall that transaction.

The OFF path must be defined upfront:

- Revert to stable legacy logic retained in the application.
- Skip an optional feature and continue the main flow.
- Return a controlled notice if the capability cannot be safely substituted.
- Reject a hazardous operation if no valid fallback exists.

Never leave an empty `else` branch or return invalid placeholder data. If advanced search is disabled, fall back to basic search; if disabling a step touches security validation, never silently skip security checks.

### 3.2. Example In-App Flag Check

Simple TypeScript example:

```typescript
async function calculateCheckout(input: CheckoutInput) {
  const enabled = await flags.getBoolean(
    "checkout_new_pricing_enabled",
    { tenantId: input.tenantId },
    false
  );

  if (!enabled) {
    return calculateCheckoutLegacy(input);
  }

  return calculateCheckoutV2(input);
}
```

The default `false` ensures the app starts on the stable path if configuration cannot yet be fetched. In production systems, flag clients normally use local caches to avoid calling the flag service per request. Define cache behavior, refresh timing, and behavior when the config source is unreachable.

If asynchronous flag reads add latency, use validated config snapshots refreshed in the background. Still, a kill switch must have bounded, measurable propagation latency; overly long cache TTLs trick operators into thinking a feature is off while instances keep running it.

### 3.3. Never Use Flags in Place of Permission Checks

Feature flags answer "is this behavior currently turned on?" Authorization answers "is this caller allowed to perform this action?" The two checks serve separate purposes.

For example, `admin_export_enabled` cannot replace verifying whether a user has permission to export a tenant's data. If the flag is turned on by mistake, authorization must still block unauthorized callers. Conversely, flipping a kill switch should not alter user permissions on unrelated features.

## 4. Choosing the Appropriate Shutoff Scope

Kill switches can operate at multiple scopes. Broader scopes stop impact faster, yet disrupt more users than strictly necessary.

| Scope | When to Use | Example |
| --- | --- | --- |
| Global | Severe incident affecting the entire service | Disable new pricing algorithm on all requests |
| Region / zone | Incident isolated to one region or failure domain | Disable new image processing in one region |
| Tenant / customer | Specific customer or tenant affected | Disable new integration for impacted tenant |
| Cohort / percentage | Narrowing blast radius or halting a group trial | Disable for 10% canary user cohort |
| Request / operation | One specific operation failing | Disable new report export format while keeping other APIs up |

Design for both global emergency stops and narrower scopes where feasible. Define clear rule precedence: for instance, global OFF must always override tenant ON so a tenant-level setting cannot accidentally re-enable an emergency-disabled feature.

## 5. Defaults and Behavior When the Flag Service Fails

A kill switch must specify how the app reacts when it cannot read configuration:

- **Fail safe / default off:** new behavior turns off without reliable config. Fits new, high-risk features or those with stable fallbacks.
- **Fail open:** keep current behavior or cached value when the flag source fails. Only suitable when that behavior is already proven safe and shutting it off causes worse harm.
- **Last known good:** use the latest valid snapshot for a bounded period while alerting on stale config.

No single policy fits all flags. A kill switch guarding a new algorithm can default off when config is unreadable, whereas a flag gating a critical path must be designed to keep the service available during flag-provider outages. Base the choice on business risk, not habit.

For safety- or security-critical flags, never let a flag-provider disconnect cause the app to bypass mandatory checks. Core security enforcement must execute independently of release flags.

## 6. Propagating Flag Changes to Every Instance

When an operator flips a flag off, the change must reach every active instance serving traffic. Common distribution methods include:

- **Polling:** SDK queries the flag provider periodically. Simple to operate, though update delay depends on polling interval.
- **Push / streaming:** provider pushes change events to SDKs. Updates faster, but requires handling disconnects, reconnects, and resyncs.
- **Local cache / snapshot:** instances read local config to minimize latency and network dependency. Needs TTLs, versions, and refresh mechanisms.
- **Environment/config file:** processes read config at startup or reload. Often requires restarts/reloads, making it unsuitable for rapid kill switches unless hot reload is verified.

Set an explicit propagation target—for example, all instances receive changes within 30 seconds. That number is illustrative; critical services may demand tighter bounds. Measure the time from operator confirmation until the last request stops entering the new branch.

Factors to verify:

- Poll interval and cache TTL.
- Reconnect delay when SDK connections drop.
- Number of instances, regions, and zones to update.
- Whether stale configs linger in instance memory.
- Whether newly booting instances fetch the latest snapshot.
- Whether each instance reports its active config version/revision.
- Whether un-updated instances trigger alerts, draining, or isolation.

Do not trust an admin dashboard merely displaying "flag disabled." Require runtime adoption metrics, revisions, and update timestamps confirming which instances applied it.

## 7. Emergency Permissions, Safeguards, and Auditing

Because kill switches directly alter live service behavior, change access must be explicit. Never allow every developer or dashboard viewer to toggle production flags freely.

A sound permission model includes:

| Role | Permissions |
| --- | --- |
| Viewer / Observer | View flag states, change history, and metrics; no edits |
| Feature Owner | Create, edit, and toggle flags within assigned service scope |
| On-call / Incident Responder | Trigger emergency kill switches per runbook with mandatory audit |
| Approver | Approve broad-impact changes or post-incident re-enablement |
| Platform / Security Admin | Manage roles, policies, providers, and auth keys |

For emergencies, on-call responders may need permission to disable immediately without waiting for pre-approval, provided they log reasons and notify per procedure. Re-enabling after an incident usually requires review to avoid re-triggering the root cause.

Audit records should capture:

- Flag name, before/after values, and target scope.
- Human or service account actor.
- Timestamp, environment, and config revision.
- Reason or incident/change ID.
- Instance distribution outcome and confirmation status.
- Approver or person confirming re-enablement.

Never log tokens or sensitive data inside reason fields. Protect audit logs against tampering and retain them per organizational policy.

## 8. Observing Kill Switch Effectiveness

After turning off a flag, confirm that the new behavior actually stopped and service health recovered. Track at minimum:

- Count of instances running the new revision vs. old configs.
- Request volume hitting the new branch vs. the fallback branch.
- Error rates, p95/p99 latency, throughput, and timeouts.
- CPU, memory, connection pools, queue lag, and dependency load.
- Business metrics like payment success, valid orders, or completed jobs.
- Alerts on flag provider health, stale caches, out-of-sync instances, or fallback errors.

A kill switch is confirmed effective only when all required instances receive the config, metrics confirm the new branch receives zero calls, and SLIs recover. If requests still enter the new branch past the expected window, check disconnected instances, unrefreshed caches, code paths bypassing the flag, or long-running requests started prior to the change.

## 9. Coordinating Kill Switches with Deployment Strategies

| Strategy | Role of Kill Switch | Incident Action |
| --- | --- | --- |
| Recreate | Shut off new behavior in the running version if fallback exists | Mitigate impact before or while redeploying the previous version |
| Rolling Update | Disable new branch on updated Pods without necessarily halting the rollout | Pause batches, disable flag, observe, then decide continue vs. rollback |
| Blue-Green | Turn off new feature in active environment or prior to traffic shift | Turn off flag in new environment; if insufficient, route back to old environment |
| Canary | Disable feature in canary group or system-wide | Turn off flag or set canary weight to 0; verify both traffic and code branches |

Kill switches and traffic routing control separate layers. Dropping Canary traffic to 0% stops new requests from hitting the canary version, but does not disable the feature on Stable if Stable also contains it. Flipping a system-wide feature flag keeps versions and traffic weights intact while shifting all requests onto the old code path. Incidents sometimes require both.

## 10. Practical Example: Disabling New Pricing Flow on Kubernetes

Suppose the checkout service runs six Pods with `checkout_new_pricing_enabled` enabled for 10% of users. Dashboards show orders with erroneous shipping fees breaching thresholds. Incident responders must turn the feature off fast.

**Step 1 — Confirm scope.** Observers inspect metrics by version, tenant, and cohort, confirming errors belong to the new pricing branch rather than a general database outage.

**Step 2 — Disable flag.** An on-call responder with emergency permissions sets `checkout_new_pricing_enabled` to `false` globally or for the affected cohort per runbook. The system records an audit entry and publishes a new config revision.

**Step 3 — Verify propagation.** Verify all Pods received the new revision. With a 10-second SDK poll, wait past the defined propagation window and confirm `calculateCheckoutV2` metrics drop to zero. Never rely solely on dashboard flag status.

**Step 4 — Verify recovery.** Monitor valid order rates, error rates, latency, and database load. Once metrics normalize, keep the flag off during root-cause investigation.

**Step 5 — Assess rollback.** If bugs extend beyond the flagged path or corrupt data was written, halt rollouts and consider version rollback. Disabling the flag does not repair already-miscalculated orders; run business data review and adjustment procedures separately.

A ConfigMap can hold simple flag settings for internal labs, but ConfigMaps do not natively provide per-flag RBAC, approval workflows, instant distribution, or per-instance acknowledgments. For production kill switches, use a flag provider or control plane offering authentication, RBAC, auditing, propagation tracking, and clear application status. Never store secrets inside ConfigMaps.

## 11. Testing Kill Switches Before You Need Them

Treat kill switch verification as part of release readiness:

1. **Functional test:** when on, new branch runs; when off, fallback works without data loss.
2. **Propagation test:** changes reach all instances across zones/regions within target SLA.
3. **Provider-disconnect test:** verify defaults, last-known-good, cache TTLs, and alerts behave properly.
4. **Load test:** disable flag under high traffic without causing spikes or mass restarts.
5. **Permission test:** viewers cannot edit flags; on-call can only toggle assigned scopes; changes generate audits.
6. **Incident drill:** execute shutoff per runbook and measure elapsed time until new branch calls cease.
7. **Re-enablement test:** verify criteria, approvals, and small canary step before full re-enablement.

## 12. Flag Lifecycle and Cleanup

Temporary flags are easily forgotten and clutter codebases. Every flag should record:

- Accountable owner.
- Purpose and controlled behavior.
- Default and fallback values.
- Application scope and rule precedence.
- Triggers or thresholds for activating the kill switch.
- Review date or planned removal date.
- Associated runbook, dashboard, and emergency permissions.

Once a release stabilizes, decide whether to retain the flag as a long-term ops kill switch or retire it. If retained, continue auditing permissions, propagation, and runbooks. If retired, delete the old code branch, flag configs, rules, temporary dashboards, and documentation after confirming zero dependencies remain.

## 13. Kill Switch Checklist

- [ ] Risky or new behavior has an explicitly named dedicated flag.
- [ ] Flag check runs prior to executing side effects.
- [ ] OFF fallback path is defined and tested.
- [ ] Default and flag-provider-failure behavior are documented.
- [ ] Propagation SLA and per-instance confirmation exist.
- [ ] Supports both global shutoff and narrower scoped disables where suitable.
- [ ] Viewer, owner, on-call, and approver permissions are separated.
- [ ] Emergency actions record audit entries and reasons.
- [ ] Dashboards track flag revision, code branch, error rate, latency, and business metrics.
- [ ] Runbook distinguishes flag shutoff, rollout pause, traffic shift, and rollback.
- [ ] Rehearsed under high load and flag-provider disconnection.
- [ ] Owner and review/cleanup schedule exist for temporary flags.

A kill switch succeeds when on-call responders can turn off the exact offending behavior within target time, every instance picks up the change, the fallback preserves correctness, and metrics prove the impact stopped. Prepare and rehearse this mechanism prior to launching new features so it truly mitigates risk during an incident.
