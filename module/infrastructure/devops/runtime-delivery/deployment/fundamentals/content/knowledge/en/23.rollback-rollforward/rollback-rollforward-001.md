# Rollback and Roll Forward

## Distinguishing Rollback, Roll Forward, and Feature Disable

When a release causes an error, the team needs to choose a recovery approach suited to the root cause and system state. There are three common options:

- **Rollback:** reverting the application, configuration, or traffic to a previously working version or state.
- **Roll forward:** fixing the issue with a new change, deploying the next version, and moving the system forward to a correct state.
- **Feature disable:** disabling the faulty behavior using a feature flag or kill switch while keeping the currently running application version.

These three options can be combined. For example, a team can disable the new feature to prevent errors from spreading, then roll forward with a patch. In some situations, rolling back the artifact is the fastest recovery path; in others, the old version is incompatible with newly written data, making roll forward safer.

The decision is not based solely on which version has the bug. You must consider blast radius, compatibility, modified data, side effects that have already occurred, recovery time, and post-action evidence. A deployment-level rollback that succeeds can still leave behind corrupted data or already-executed transactions.

### 1. Comparing the Three Recovery Approaches

| Approach | Primary Action | When Appropriate | Key Limitations |
|---|---|---|---|
| Rollback | Restore artifact/config/traffic to a previous state | Previous version is still compatible with schema, data, and dependencies | Does not automatically reverse data or side effects that already occurred |
| Roll forward | Fix the bug and deploy a newer version | Old version is unsafe to revert to, or a patch is faster and lower risk | Requires building, testing, and deploying the fix; errors may continue while waiting |
| Feature disable | Turn off a feature or code path via flag/kill switch | Error is isolated within a flag-controlled feature with a safe fallback path | Does not fix the root cause, reverse side effects, or help if the flag does not cover the faulty code |

**Rollback** returns the system to a previously known state. **Roll forward** advances the system to a new, fixed state. **Feature disable** changes the served behavior without necessarily replacing the running artifact.

Do not use these terms as if they are interchangeable. Disabling a feature flag can serve as an immediate mitigation, while rollback or roll forward serves as the subsequent recovery path.

### 2. Rollback: Reverting to a Known-Stable Version

Application rollback typically redeploys the previous artifact or shifts traffic back to the old backend. Artifacts must be identified by an immutable digest/checksum, not solely by a tag that can be overwritten.

Commonly suitable situations:

- The new version causes increased error rates or latency and the previous version remains compatible.
- Startup, configuration, or dependency errors appear only in the new artifact.
- Canary analysis shows the new behavior fails guardrails.
- A code change can be eliminated by restoring the previous artifact.
- Traffic can be shifted back to stable without losing in-flight transactions.

Rollback can be performed at multiple layers:

- **Application rollback:** redeploying the previous image/package.
- **Configuration rollback:** restoring the previous config version or parameters.
- **Traffic rollback:** shifting routing back to the stable backend/replicas.
- **Infrastructure rollback:** reverting an infrastructure change if the reverse operation is safe.
- **Database/data recovery:** restoring or repairing data under a separate plan; not included by default with an application rollback.

Before rolling back, verify whether the previous version can read the current schema and data, interact with new APIs/messages, and still access current dependencies.

### 3. Roll Forward: Fixing the Bug and Releasing the Next Version

Roll forward means deploying a new change to bring the system to a correct state. The new version can be a small patch, a configuration fix, a compensating migration, or a rebuilt release with fixed code.

Roll forward is appropriate when:

- The previous version is incompatible with the schema or data written by the new version.
- A migration has made a change that cannot be safely reversed.
- The new version has produced messages or side effects that the old version cannot process.
- The error lies in configuration or dependencies that rolling back the artifact will not resolve.
- A fix can be tested and safely deployed faster than restoring the entire previous state.
- An already-applied security or data change must be preserved.

Roll forward still requires release controls: identify the artifact, run appropriate tests, evaluate schema compatibility, deploy to a narrow scope, monitor metrics, and have a recovery plan if the fix continues to fail.

Do not call directly patching a few instances in production a complete roll forward if the desired state, artifact, and configuration in the pipeline/Git have not been updated. Manual changes are easily overwritten by controllers or leave instances inconsistent.

### 4. Disabling a Feature via Feature Flag or Kill Switch

Feature flags allow selecting behavior at runtime. If the new feature is wrapped behind a flag with a tested fallback path, the team can disable the feature to prevent users from entering the faulty branch.

Example:

~~~typescript
if (flags.newShippingCalculation) {
  return calculateShippingV2(order);
}

return calculateShippingV1(order);
~~~

When V2 is found to miscalculate shipping fees, the team can disable `newShippingCalculation` so subsequent requests use V1. The artifact remains the new version, but the chosen execution path changes.

Feature disable is appropriate when:

- The error is isolated to a feature or a flag-controlled flow.
- The fallback path has been maintained and tested.
- The flag can be changed quickly, with auditing and a clear targeting scope.
- Disabling does not break dependent features.
- The fallback behavior is compatible with current data and contracts.

Do not rely on a flag if the error occurs before the application reads flags, during startup, in a shared library, or in a code path not covered by the flag. Also, do not use feature flags as the sole authorization mechanism.

### 5. Kill Switches and Feature Flags Are Not Identical

Release flags typically control the rollout or delivery of a new feature. A kill switch is a mechanism to rapidly turn off a behavior or integration when incident mitigation is needed.

| Characteristic | Release Flag | Kill Switch |
|---|---|---|
| Purpose | Enable a feature by cohort/stage | Rapidly disable a risky or overloaded function |
| Lifecycle | Usually temporary, with a cleanup date | May be long-lived if operationally needed |
| Access Control | Product/release owner per policy | Usually restricted to on-call/operations or authorized roles |
| Default Behavior | Per rollout plan | Must be explicitly designed for when the flag service fails |
| Testing | Both enabled and disabled branches | Rapid shutoff, safe state, and recoverability |

A kill switch should have a runbook, owner, audit log, restricted access, and periodic testing. Turning off the switch must take effect within a timeframe matching operational requirements. If the application caches flags for a long period, you must know the propagation time and how to verify that all instances have received the new state.

### 6. Decision Tree for Choosing a Recovery Approach

When a release issue is detected, first mitigate impact and gather state. The following decision sequence can be used:

~~~mermaid
flowchart TD
    A["Error detected after release"] --> B["Stop increasing traffic / rollout"]
    B --> C["Assess scope, data, and side effects"]
    C --> D{"Can the error be isolated with a flag?"}
    D -->|Yes, safe fallback| E["Disable feature / kill switch"]
    D -->|No| F{"Is previous version compatible with current schema and data?"}
    E --> G["Verify behavior and metrics"]
    G --> H{"Is the incident under control?"}
    H -->|Yes| I["Keep mitigation, prepare root fix"]
    H -->|No| F
    F -->|Yes| J["Rollback artifact/config/traffic"]
    F -->|No| K["Roll forward or compensating migration"]
    J --> L["Post-action verification"]
    K --> L
    L --> M["Monitor, document, and close incident"]
    I --> M
~~~

This is a decision framework, not an automated procedure for every incident. For severe security or data errors, you may need to stop traffic or isolate components even before determining the final rollback plan.

### 7. What Must Be Checked Before Rolling Back

Before restoring an old version, check:

- Is the previous artifact still in the registry with a verified digest?
- Is the previous version compatible with the current schema?
- Has new data been written in a format or semantics that the previous version does not understand?
- Are new messages/events sitting in queues or already processed by consumers?
- Have API contracts with other services changed?
- Are configurations, secrets, certificates, and IAM policies still compatible?
- Have migrations altered constraints, indexes, or data state?
- Can in-flight requests complete or do they need to be drained/cancelled?
- Will rolling back lose new transactions or cause duplicate side effects?
- Is there sufficient capacity for the old version when it receives traffic again?

If critical questions cannot be answered, stop in a HOLD state and investigate further. Do not assume rollback is safe just because the platform has a command to revert to a previous revision.

### 8. Application Rollback Does Not Equal Database Rollback

This is the most critical distinction in releases with migrations.

For example, a new release adds a `display_name` column, backfills data, and begins writing to this column. If `customer_name` still exists and the new application performs compatible dual-writes, the artifact can be rolled back to the previous version. However, if the release already dropped the old column or only wrote new data in the new format, the previous version may fail to operate.

Schema/data follow their own lifecycle:

- **Expand:** add new structures while keeping old structures.
- **Deploy compatible code:** both old and new versions can operate together.
- **Backfill/synchronize:** migrate data and verify.
- **Switch reads/writes:** transition the application to the new structure.
- **Contract:** remove old structures only when no consumers remain and the rollback window has ended.

During the rollback window, keep the schema compatible with any version that might need to be restored. Once past the contract phase, recovery may require a reverse migration, backup restore, or rolling forward with new code; each approach carries different risks.

Do not run destructive migrations simply because application deployment is complete. Contract migrations should be a separate step with gates, reviews, and evidence that no old consumers remain.

### 9. Data and Side Effects Do Not Disappear on Rollback

Rolling back code does not erase what the faulty version already did:

- Orders or transactions already created.
- Emails, SMS, or webhooks already sent.
- Messages published and processed by consumers.
- Data converted or written under the new schema.
- Caches or search indexes already updated.
- IAM permissions, secrets, or network rules already modified.
- Responses already returned to users.

For side effects that have already occurred, assess the impact and choose how to handle them:

- Keep results if they are valid.
- Create compensating actions if business rules allow.
- Flag transactions for reconciliation or manual handling.
- Emit compensating messages with an idempotency key.
- Restore data from backup/PITR when necessary and after assessing resulting data loss.

Do not restore the entire database to an old snapshot just to reverse an application bug if doing so would lose valid transactions created after the snapshot. Data recovery must be evaluated separately from artifact rollback.

### 10. Rollback, Roll Forward, and Compensation

**Compensation** is a new business operation intended to offset a side effect that has already occurred. It does not necessarily restore the previous state byte-for-byte.

Examples:

- An incorrectly charged order may require an adjustment or refund via financial workflows.
- An invalid event already processed by a consumer may require a compensating event to fix downstream state.
- A transformed record may require a data-fixing migration.
- A notification already sent cannot be "recalled"; a correction notice may need to be sent.

| Situation | Rollback | Roll Forward / Compensation |
|---|---|---|
| New code causes errors, schema remains compatible | Restore old artifact | Deploy patch if new code must be kept |
| Schema already contracted | May be infeasible if old code needs dropped columns | Add compatibility-restoring migration or fix code |
| Erroneous transactions recorded | Not safely auto-deleted | Reconcile and create adjustment transactions |
| Invalid message already processed | Cannot recall consumer side effects | Emit compensating message or repair downstream state |
| Feature flag enabled for wrong cohort | Disable flag / adjust targeting | Fix policy and re-verify cohort |
| Secret exposed | Code rollback does not revoke secret | Revoke/rotate credential and verify consumers |

A good recovery plan clearly identifies which operations are reversible, which require compensation, and which cannot be fully undone.

### 11. Rollback via GitOps

In a GitOps model, Git is the declarative source of desired state. If a controller continuously reconciles, a manual change applied directly to the cluster may be overwritten by the repository contents.

Common rollback methods:

- Revert the commit that introduced the faulty release into the environment branch.
- Re-promote the manifest pointing to the previous artifact digest.
- Restore a verified config version.
- Use a rollout/traffic controller to shift back to the stable backend while updating desired state accordingly.

Process considerations:

1. Identify the offending commit/revision and artifact digest.
2. Select a known-stable revision or manifest.
3. Create the revert/restore change through the appropriate review workflow.
4. Verify the diff affects only the intended service/environment.
5. Let the GitOps controller reconcile and inspect actual state.
6. Verify traffic, health, and business flows after reconciliation.

A direct cluster command can be useful for emergency containment, but Git must then be updated so desired state reflects the retained state. Otherwise, the controller may bring the faulty version back.

### 12. Rollback in Rolling, Blue-Green, and Canary

The rollout strategy determines how rollback takes place:

**Rolling deployment:** the new version gradually replaces old replicas. When an error is detected, stop the rollout, identify running revisions, and restore replicas to the previous version. During transition both versions may coexist, so schema/API compatibility is critical.

**Blue-green deployment:** two environments or backend groups exist in parallel. If green fails and blue is still ready, traffic can be shifted back to blue. However, you must review data written by green, sessions, caches, and side effects before switching.

**Canary/progressive delivery:** only a portion of traffic reaches the new version. When guardrails fail, stop increasing traffic and shift canary traffic back to stable. Verify actual routing weights and handle in-flight requests.

| Strategy | Common Recovery Method | Risks to Check |
|---|---|---|
| Rolling | Stop rollout, restore previous revision | Both versions running simultaneously; compatibility and capacity |
| Blue-green | Shift route back to stable group | Side effects/data created by the new group, sessions, and caches |
| Canary | Pause/abort, return traffic to stable | Traffic weights, cohorts, and in-flight requests |

Do not assume shifting traffic back to the old backend reverses data written by the new backend. Traffic rollback and data recovery are two separate decisions.

### 13. Controlled Roll Forward

Roll forward does not mean skipping testing for the sake of speed. An emergency patch still requires minimum steps:

1. Identify the root cause or a testable failure hypothesis.
2. Choose the smallest change that reduces risk.
3. Build a new artifact with a distinct digest and clear source revision.
4. Run targeted bug tests, regression tests, and compatibility checks.
5. Verify configuration, migrations, and dependencies.
6. Deploy to a small scope or an appropriate canary environment.
7. Check post-deployment signals and guardrails.
8. Promote incrementally once sufficient evidence exists.
9. Monitor the stability window and close the incident when criteria are met.

If the root cause is unclear, first use a feature flag or traffic control to reduce impact, then continue investigating. Avoid bundling unrelated changes into a hotfix, as it becomes hard to tell which change fixed or introduced further bugs.

### 14. Trigger Conditions for Rollback or Roll Forward

Criteria should be defined prior to release:

- Error rate exceeds threshold over a defined number of consecutive windows.
- p95/p99 latency exceeds SLO or rises significantly compared to stable.
- Business transaction success rate drops.
- Incorrect data, duplicates, or invariant violations.
- Authentication/authorization or security boundary failures.
- Startup/readiness fails within timeout.
- Dependency saturation or queue lag exceeds threshold.
- An affected region or cohort exceeds acceptable scope.
- Migration renders the old version inoperable.

Not every failure should trigger an automatic rollback. A severe data error may require halting writes or isolating a flow before changing versions. A brief metric alert may require a HOLD and gathering more evidence. Policies should distinguish:

- **Abort:** stop subsequent rollout steps.
- **Pause:** hold current state to investigate.
- **Rollback:** revert to previous artifact/config/traffic.
- **Roll forward:** deploy a new fix.
- **Disable:** turn off a feature for mitigation.
- **Compensate:** handle side effects that already occurred.

### 15. Recovery Time and Blast Radius

When choosing an approach, consider:

- **Time to mitigate:** time to stop the error from causing further impact.
- **Time to restore:** time to restore the service to an acceptable level.
- **Blast radius:** number of users, tenants, regions, or systems affected.
- **Data impact:** number of records/transactions corrupted or at risk of loss.
- **Compatibility:** whether the old version can run with the current schema, messages, and dependencies.
- **Reversibility:** whether the operation is reversible and has been tested.
- **Confidence:** degree of certainty about the root cause and effectiveness of the action.

During an incident, rapid mitigation may differ from the permanent fix. For example, disabling a feature flag within seconds can reduce blast radius, giving the team time to prepare a roll forward. It is important to document the temporary state and exit conditions.

### 16. Recovery Runbooks Prepared Before Release

Every significant-risk release should have an executable recovery plan:

- Previous stable version and artifact digest.
- How to verify the current artifact/config.
- Tested rollback/traffic-switch commands or workflows.
- Schema and data compatibility matrix.
- Executed migrations and their reversibility.
- Feature flags/kill switches, owners, and default states.
- Metrics, guardrails, and trigger thresholds.
- Dependencies and side effects to check.
- Authorized decision-makers and executors.
- Post-action verification steps.
- Roll-forward conditions if rollback is unsafe.
- Procedures for handling already-occurred data/transactions.

The runbook should specify exact commands or workflow paths using the organization's tooling. On-call responders should not have to guess old revisions or hunt for artifacts during an incident.

### 17. Example: orders-api Miscalculating Shipping Fees

Suppose release `orders-api 8.3.0` rolls out a new shipping fee algorithm to 10% of traffic. After a few minutes, dashboards show an increase in orders with abnormal fees.

**Step 1 — Containment:** stop increasing canary traffic. If the `newShippingCalculation` flag has a tested V1 fallback, disable the flag for affected cohorts. Verify all replicas have received the disabled state.

**Step 2 — Assess:** check the release digest, config version, cohort, number of created orders, paid orders, and emitted events. Determine whether the bug is isolated to the calculation or affects downstream data.

**Step 3 — Choose direction:** if schema and data remain compatible, the artifact can be rolled back to `8.2.x`. If the new version has written data unreadable by the old version, keep the feature disabled and prepare a roll forward.

**Step 4 — Recover:** deploy the old artifact or new patch per the chosen plan. Check readiness, routes, order success, and fee accuracy.

**Step 5 — Data compensation:** list orders with incorrect fees, reconcile according to business rules, and issue adjustments/refunds through authorized workflows. Application rollback does not automatically fix existing orders.

**Step 6 — Verify:** monitor error rate, p95, order success rate, fee distribution, and consumer feedback. Close the incident only when affected data has been handled or assigned an owner for tracking.

This example shows that feature disable can reduce impact quickly, rollback can restore code, and compensation handles transactions that already occurred. One approach does not replace all others.

### 18. Example: Migration That Cannot Be Safely Rolled Back

Suppose release `billing-api 4.0` migrates data from `amount_cents` to a new currency representation and has stopped writing to the old column. After partial stabilization, the team discovers rounding errors for certain currencies.

Rolling back the artifact to version 3.x may be unsafe because:

- The old version only reads `amount_cents`.
- Some new records only have data in the new structure.
- Emitted messages have payloads following the new schema.
- A downstream consumer has already processed the new values.

The handling approach may be to disable the new calculation flow if a compatible flag exists, halt affected transactions, and roll forward with a fix. The team needs migration/reconciliation to ensure old and new data align, then reconcile transactions that occurred.

Do not restore the database to a pre-migration snapshot if doing so loses valid transactions created after the snapshot. Data recovery must account for RPO, transaction logs, and reconciliation procedures.

### 19. Post-Action Verification After Recovery

After rollback, roll forward, or feature disable, verify actual state rather than relying solely on command output:

- The correct artifact digest/config version is running.
- The expected replica count is present and all instances are ready.
- Routing/traffic weights reflect the chosen plan.
- Feature flags have the desired value across all instances/cohorts.
- No new requests enter the faulty branch.
- Database schema and migration history are in a known state.
- Message queues, workers, and consumers are processing properly.
- Side effects and transactions in the incident window have been evaluated.
- Error rate, latency, saturation, and business metrics are back within thresholds.
- Logs/traces show no further errors from the same cause.
- Alerts and dashboards remain functional with accurate release labels.

If metrics lack data or the observation window is insufficient, the status should be HOLD/UNKNOWN. Do not close an incident simply because the health endpoint returns 200.

### 20. Common Mistakes

**Rolling back immediately without checking schema/data compatibility.** The old version may fail to read new data. Verify compatibility before changing artifacts.

**Assuming code rollback undoes transactions.** Messages, emails, payments, or orders already created still exist. Compensation or reconciliation is needed.

**Disabling a flag and assuming the bug is fixed.** Feature disable only mitigates the execution path. Find the root cause and plan to fix or remove the flag.

**Rolling forward with multiple changes at once.** Hard to tell which change had an effect. Keep hotfixes small and tied to the confirmed bug.

**Using mutable tags to roll back.** Tags can point to different artifacts. Store the stable version's digest and verify before deploying.

**Only patching production directly in GitOps.** Controllers may reconcile it back. Update desired state in Git and verify convergence.

**Failing to pause rollout while investigating.** Traffic continues increasing into the faulty version. Pause/abort before gathering more evidence.

**Auto-rolling back whenever any metric breaches a threshold.** Noisy metrics or missing data can cause unnecessary rollbacks. Distinguish FAIL from HOLD and use contextual guardrails.

**Forgetting workers, batch jobs, and consumers.** Rolling back only the API does not stop background tasks running the new version or logic. Check all participating components.

**Closing the incident right after health checks turn green.** Business outcomes and data generated during the failure window must be verified.

### 21. Pre-Release Checklist

Before releasing, the team should confirm:

- [ ] Previous stable artifact has an immutable digest and remains in the registry.
- [ ] Application/config/traffic rollback procedures have been tested.
- [ ] Old version compatibility with schema and data within the rollback window has been checked.
- [ ] Migrations are clearly classified: expand, backfill, switch, or contract.
- [ ] Potential side effects and generated data have a reconciliation/compensation plan.
- [ ] Feature flags/kill switches have safe fallbacks, owners, permissions, and state verification methods.
- [ ] Pause, abort, rollback, and roll-forward conditions are defined.
- [ ] Per-release and business-flow metrics/guardrails are ready.
- [ ] Runbook, decision-makers, and executors are assigned.
- [ ] Post-action verification steps and stability window are defined.

### 22. Incident Checklist

- [ ] Stop increasing traffic and restrict further rollout.
- [ ] Identify artifact, config, environment, cohort, and error start time.
- [ ] Assess blast radius, data, and side effects.
- [ ] Check whether a flag/kill switch can safely isolate the error.
- [ ] Verify whether the previous version is compatible with current schema/data.
- [ ] Choose rollback, roll forward, feature disable, or a combination.
- [ ] Identify affected background tasks, queue consumers, and dependent services.
- [ ] Execute actions per runbook and record the decision-maker.
- [ ] Verify artifact, routing, readiness, flags, and migration state post-action.
- [ ] Reconcile data/transactions created during the incident window.
- [ ] Monitor metrics and business outcomes for a sufficient duration.
- [ ] Document root cause, blast radius, and preventive actions.

### Conclusion

Rollback, roll forward, and feature disable are three recovery tools with distinct goals. Rollback returns to a known artifact or state; roll forward fixes errors with a new change; feature disable turns off a controllable behavior to mitigate impact. Before choosing, inspect schema, data, messages, side effects, and old-version compatibility. Afterward, verify artifacts, routing, health, and business outcomes, while handling transactions that already occurred. A good recovery plan prepares both backward and forward paths so incident decisions rely on actual state rather than assumptions.
