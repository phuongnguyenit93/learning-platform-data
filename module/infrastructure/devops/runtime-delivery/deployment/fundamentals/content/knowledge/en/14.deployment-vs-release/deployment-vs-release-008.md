# Decoupling Deployment and Release

## Cleaning Up Expired Flags and Branches After a Stable Release

Feature flags let teams deploy new code first, then turn on features for a user segment or the whole system when the time is right. This reduces coupling between placing artifacts into environments and delivering functionality to users. However, once a release stabilizes, temporary flags and conditional branches in source code should be scheduled for cleanup.

Keeping every feature flag indefinitely causes codebases to accumulate old and new execution paths, multiplies test combinations, makes configuration opaque, and risks accidentally re-enabling obsolete behavior. Git feature branches that have already been integrated and released should also be closed and deleted per repository policy to keep repositories manageable.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, flag and branch cleanup is post-release work. It closes the lifecycle of a change: confirming the feature is stable, locking in the official behavior, removing unneeded execution paths, updating configs and tests, and recording completion.

### 1. Distinguishing deployment, release, and post-release cleanup

These three related activities serve different goals:

- **Deployment:** placing artifacts and configuration into the runtime environment. Code may exist in production while the feature remains off.
- **Release:** deciding to deliver a feature or change to users, whether via feature flags, cohorts, schedules, or business conditions.
- **Post-release cleanup:** removing temporary flags, legacy code, conditional branches, configurations, and Git branches no longer needed after the new behavior is confirmed stable.

For example, `orders-api 2.8.0` is deployed to production while a new shipping fee calculation is turned on for only 5% of tenants. After the canary passes guardrails, the team expands to 100%. Once the observation window ends and there is no longer a need to revert to the old calculation, the team can remove the feature flag, delete the legacy code branch, and update related tests.

Reaching 100% on a flag does not automatically mean the flag can be deleted immediately. Teams must check legacy clients, environments, background jobs, rollback readiness, data, and other dependencies before deleting the old path.

### 2. Feature flags have a lifecycle

A feature flag is a configuration condition or runtime decision used to select application behavior. Flags can be managed in source code, remote configuration systems, feature management services, or deployment platforms.

A typical lifecycle includes:

1. **Flag creation:** declare purpose, owner, flag type, default value, and target review date.
2. **Code deployment:** ship both new and old execution paths inside the artifact; defaults generally preserve safe behavior or keep the feature off.
3. **Testing:** verify both flag-on and flag-off states across relevant environments.
4. **Controlled release:** enable for internal users, small cohorts, rising traffic percentages, or selected tenants.
5. **Expansion:** widen scope as technical and business guardrails pass.
6. **Stabilization:** confirm the feature meets objectives and no longer needs flag-based rollout control.
7. **Flag cleanup:** select the official behavior, strip conditionals and legacy code, and update tests/configs.
8. **Closure:** remove the flag from the management system once no consumers remain, log the change, and monitor post-cleanup.

Treat flags as assets with owners and review deadlines. A flag lacking an owner, purpose, or review date easily becomes technical debt.

### 3. Classifying flags before cleanup

Not all flags share the same lifespan. Identify the flag type to know whether it should be removed or retained and governed as long-term operational configuration.

| Flag type | Purpose | Post-release handling |
|---|---|---|
| Release flag | Hide a new feature during deployment and rollout | Typically deleted once stable and the rollback window closes |
| Experiment flag | Split cohorts to compare variants | End experiment, save results, adopt winning variant, then delete test logic |
| Ops/kill switch | Quickly turn off a feature during incidents | May need long-term retention; requires owner, runbook, testing, and periodic review |
| Permission/entitlement flag | Determine whether a user or tenant has access to a capability | Do not delete like a rollout flag; migrate to an authoritative authorization/entitlement system |
| Migration flag | Control reads/writes or data migration between two mechanisms | Delete after migration and verification complete with no old consumers remaining |
| Configuration flag | Select operational behaviors or parameters | Consider promoting to formal configuration if values still require tuning |

A temporary flag can evolve into a long-term operational flag if the capability needs an emergency shutoff. In that case, do not delete it just because the feature launched; update its owner, purpose, documentation, tests, and operational runbooks to match its new role.

Never use feature flags as a substitute for authorization. If a user lacks access permissions, the backend must enforce permissions on every relevant request. A rollout flag should only decide whether a feature has been released, not act as the sole guard for sensitive data or operations.

### 4. Metadata required to govern flags

Every flag should carry enough information for others to understand why it exists and when it needs attention:

- Stable flag name easy to locate in code and management systems.
- Purpose and behavior controlled by the flag.
- Flag type: release, experiment, ops, permission, migration, or configuration.
- Technical owner and responsible team.
- Creation date, target expiration date, or next review date.
- Default value and fallback behavior when the flag system is unreachable.
- Environments, tenants, cohorts, or clients using it.
- Dependencies: services, repositories, mobile/web clients, jobs, or dashboards.
- Current status: planned, active, rollout, stable, cleanup, or retired.

Conceptual metadata example:

~~~yaml
flag:
  key: orders.new_shipping_calculation
  type: release
  owner: orders-platform
  purpose: Enable the new shipping fee calculation
  created_at: 2026-10-15
  review_by: 2026-12-15
  default: false
  status: stable
  cleanup_issue: DEP-4821
~~~

This is an illustrative example, not a mandatory schema for any specific feature management vendor. Dates and statuses should be updated per actual workflow. For flags governing critical behavior, link to release decisions, dashboards, and rollback plans.

### 5. Conditions confirming a release is stable

Before cleaning up a release flag, teams need evidence that the new feature has become the official behavior and no longer requires controlled rollout.

Typical conditions to confirm:

- The feature is enabled for the entire intended cohort or user audience.
- All relevant production regions, clusters, tenants, and environments are updated.
- No supported client tier or application version still requires the legacy behavior.
- Error, latency, saturation, and business metrics meet guardrails across an appropriate observation window.
- No open incidents or issues demand reverting to the old behavior.
- The rollback window or legacy-version support window has closed, or accountable owners have explicitly accepted the risk.
- Data, schemas, messages, and APIs remain compatible with removing the old branch.
- The flag owner and release owner agree on the final default behavior.

A feature may be stable on web while unstable on mobile because older mobile clients are still supported. One region may lag behind due to a different maintenance window. Never delete a flag based solely on a dashboard from one user group or one deployment cluster.

Without sufficient evidence, keep the flag in review status with a clear owner and new deadline. Ambiguity is not a valid reason for automated scheduled deletion.

### 6. Identifying legacy code branches to remove

In application code, feature flags commonly introduce conditional branches:

~~~typescript
if (flags.newShippingCalculation) {
  return calculateShippingV2(order);
}

return calculateShippingV1(order);
~~~

Once the release stabilizes, confirm which version becomes the official behavior. If V2 is chosen, simplify the code:

~~~typescript
return calculateShippingV2(order);
~~~

Cleanup must search for all references to the flag, not just the first `if/else` block:

- Backend services and shared libraries.
- Web/mobile clients and supported app versions.
- Workers, scheduled jobs, consumers, and batch processes.
- API gateways, routing policies, and remote configurations.
- Test fixtures, snapshots, mocks, integration tests, and contract tests.
- Dashboards, alerts, analytics events, and reports segmented by the flag.
- Documentation, runbooks, feature catalogs, and customer support guides.

If the flag is read from remote configuration, verify whether any application still queries that key at runtime. Removing the key from the management dashboard before removing consumers can push applications onto unexpected defaults.

### 7. Safe feature flag cleanup workflow

A controlled sequence should execute in order:

1. **Inventory the flag:** locate key, flag type, owner, status, review date, and all references.
2. **Verify scope:** inspect production, staging, regions, tenants, web/mobile versions, and background jobs.
3. **Confirm target behavior:** lock in which branch becomes the sole behavior; record the decision and owner.
4. **Assess rollback:** verify whether the old path is still needed, rollback windows, and data/API constraints.
5. **Remove conditionals in code:** replace two-branch logic with the official behavior and delete functions or dependencies serving only the legacy branch.
6. **Update tests:** remove tests for retired behavior; keep or expand tests for the official behavior and edge cases.
7. **Update configuration:** remove the key from manifests, environments, remote config, and code defaults only after all consumers are updated.
8. **Release the cleanup build:** deploy the flag-free artifact via the standard pipeline and monitor metrics and errors.
9. **Remove flag metadata:** once no consumers remain and the cleanup release stabilizes, archive or delete the flag from the management system per policy.
10. **Record completion:** update the issue with owner, deletion date, release version, and verification evidence.

Never delete the flag in the control plane first and hunt for consumers afterward. That order can cause lingering instances or older clients to read a default value different from tested behavior.

### 8. Choosing the final default behavior

When retiring a flag, make the selected behavior the standard execution path. Do not remove one conditional while overlooking defaults elsewhere.

For example, before cleanup:

~~~typescript
const enabled = flagClient.getBoolean(
  "orders.new_shipping_calculation",
  false
);

const fee = enabled
  ? calculateShippingV2(order)
  : calculateShippingV1(order);
~~~

After confirming V2 as the official behavior:

~~~typescript
const fee = calculateShippingV2(order);
~~~

During cleanup, inspect:

- Fallback values when the SDK cannot reach the flag service.
- Default values in tests and local development.
- Per-environment configurations.
- Flag SDK caching or snapshot logic.
- Consumers running older versions during rollout.
- Behavior of offline clients or devices that have not refreshed remote config.

If the old default was `false` while the official behavior is V2, deleting the key from the management service before updating consumers can cause instances to revert to V1. Update and deploy consumers first before removing the key.

### 9. Updating tests and shrinking state combinations

Every feature flag adds behavioral combinations to test. With multiple independent flags, combinations grow quickly. For example, 8 boolean flags yield up to \(2^8 = 256\) state combinations, before accounting for environments, tenants, and client versions.

Once a release flag reaches end-of-life:

- Remove tests covering only the retired branch.
- Retain tests for the new behavior across valid and boundary cases.
- Update fixtures, snapshots, and mocks to drop old flag values.
- Update integration/contract tests if APIs or message schemas evolved.
- Delete test setups or helpers built solely for the flag.
- Verify coverage does not drop in critical business logic.
- Run tests across supported environments and client-version matrices.

Never delete both branches of tests just because the flag is gone. The chosen behavior still needs tests like normal application logic, free from rollout machinery.

### 10. Caution with mobile clients and slow-updating systems

Web services can be deployed synchronously, whereas mobile apps, desktop agents, IoT devices, or client software can keep multiple versions alive for long periods.

Before deleting a flag evaluated on the client:

- Identify the minimum supported client version.
- Check adoption rates and how many clients still run older versions.
- Check whether remote config is cached offline.
- Verify whether older clients send requests or data under legacy contracts.
- Assess how long API compatibility must be preserved.
- Plan deprecation or end-of-support for older versions if needed.

If legacy clients still depend on the flag to pick behavior, keep server-side compatibility or retain the key intentionally for a defined window. When sunsetting, coordinate announcements, forced upgrades, or sunset policies in line with product support.

Specifically, never delete an API field or legacy schema simply because the server removed a feature flag. Older clients may still send that field or expect the old response. Flag cleanup and breaking API changes are separate decisions.

### 11. Handling migration flags and data changes

Migration flags typically govern reads/writes across old and new schemas, tables, storage, or services. They can impact data consistency and therefore require a dedicated workflow.

For example, migrating from table `orders_v1` to `orders_v2` can follow stages:

1. Add the new schema while keeping the old schema intact.
2. Dual-write or synchronize data via an idempotent process.
3. Read from the new source for a cohort and compare outputs.
4. Shift all read traffic to the new source.
5. Verify row counts, checksums, invariants, and sync lag.
6. Stop writing to the old source.
7. Wait for the rollback window to expire and confirm zero old consumers remain.
8. Remove legacy read/write code, then contract schemas or purge data per policy.

Never delete the legacy read path as soon as the flag switches to V2 if data has not been verified or backups/restores are not ready. Rolling back code might fail to recover data migrated or written in the new format.

For migration flags, cleanup gates require data-level proof, not merely traffic percentages or HTTP metrics.

### 12. Cleaning up operational flags and kill switches

Ops flags or kill switches may remain necessary after a release stabilizes to disable a feature during incidents. Do not lump them in with temporary release flags for deletion.

A retained operational flag requires:

- An accountable owner and on-call team.
- A runbook explaining when to toggle it on/off.
- A safe default when the flag service is unreachable.
- Restricted access permissions and auditing on changes.
- Tests verifying on/off states.
- Alerts when the flag changes unexpectedly.
- Periodic reviews confirming it is still needed.

If the flag is no longer needed, assess whether the behavior can be managed via circuit breakers, rate limits, operational configs, or other resilience mechanisms. Remove the flag only after confirming no procedures rely on it.

### 13. Cleaning up Git feature branches after release

Beyond conditional branches in source code, teams also need to close completed Git feature branches. These two concepts differ:

- **Code branch / conditional branch:** logic branching in code such as `if (flag)` selecting between two behaviors.
- **Git branch:** a repository reference pointing to a commit, such as `feature/new-shipping`.

Once a pull request is merged and the release is stable, the feature branch is usually no longer needed for ongoing work. Pruning branches shrinks stale branch lists, stops people from accidentally committing to finished branches, and clarifies active work.

Before deleting a Git branch, confirm:

- The pull request has been merged or changes were integrated via the official process.
- Released commits exist in the target branch or are confirmed by release tags/commits.
- No open pull requests, cherry-picks, hotfixes, or pending work depend on the branch.
- It is not a release branch, maintenance branch, or branch retained by policy.
- Required build artifacts and release evidence are archived.
- The owner or automation holds repository permission to delete branches.

Once confirmed, delete local and remote branches per team workflow. Git example:

~~~bash
# List local branches already merged into the current branch
git branch --merged

# Delete a local feature branch confirmed complete
git branch -d feature/new-shipping

# Delete a remote feature branch after confirming PR/release
git push origin --delete feature/new-shipping
~~~

`git branch -d` refuses to delete a local branch Git does not recognize as merged into the current branch. However, when pull requests are merged via squash or rebase, ancestry checks may not detect that the branch was integrated. In that case, verify PR status and confirm the commit contents landed in the target branch before deleting. Never use `-D` merely to bypass the warning without understanding why.

Deleting a remote branch does not erase commits already in the target branch or release tags. Release tags and maintenance branches carry their own retention policies; never delete them like routine feature branches. `git fetch --prune` only removes stale local remote-tracking references, not branches on the remote server.

### 14. Cleaning up configurations and supporting resources

Once code stops reading a flag, locate and clean up related configurations:

- Keys in the feature management service or remote config.
- Environment variables, manifests, Helm values, or deployment templates.
- Default values and fallbacks in SDK wrappers.
- Cohort rules, percentage rollouts, and targeting conditions.
- Dashboards, alerts, and queries filtering by the flag.
- Analytics events or experiment assignments.
- Test data, mock servers, fixtures, and snapshots.
- Documentation, runbooks, and support playbooks.
- Permissions or secrets granted exclusively for the old path, if any.

The safe order is confirming consumers are updated, deploying the cleanup code, observing post-release, and only then archiving/deleting central configuration. For dashboards and analytics, historical experiment results may be retained per policy rather than purged.

### 15. End-to-end cleanup workflow

A post-release cleanup can be managed as a small task with clear inputs, decisions, and completion evidence:

1. **Open cleanup task:** link to the release, flag, owner, and expiration date.
2. **Inventory references:** find all consumers across source, config, tests, clients, jobs, and observability.
3. **Confirm stability:** check 100% rollout, guardrails, cohorts, environments, and rollback window.
4. **Lock in official behavior:** document which branch stays and which is removed.
5. **Review compatibility:** verify APIs, schemas, messages, legacy clients, and side effects.
6. **Update code and tests:** strip conditionals, delete dead code, update tests and docs.
7. **Review diff:** ensure business logic, access checks, or still-needed fallbacks were not accidentally deleted.
8. **Release cleanup:** deploy the new artifact through the standard pipeline and monitor.
9. **Clean up configs and Git branches:** delete the flag key once zero consumers remain; delete merged, eligible feature branches.
10. **Close task:** record release, commit, deletion date, verification results, and owner sign-off.

Conceptual flow:

~~~mermaid
flowchart TD
    A["Release stable"] --> B["Inventory feature flags and Git branches"]
    B --> C["Verify all environments and clients"]
    C --> D{"Eligible for cleanup?"}
    D -->|Not yet| E["Keep flag; record owner and review deadline"]
    D -->|Eligible| F["Select official behavior"]
    F --> G["Remove conditional branches and dead code"]
    G --> H["Update tests, configs, and docs"]
    H --> I["Review and deploy cleanup build"]
    I --> J["Monitor and verify zero remaining consumers"]
    J --> K["Archive/delete flag and Git feature branch"]
    K --> L["Record completion"]
~~~

Not every cleanup step has to happen in one pull request. For multi-repository systems or slow-releasing clients, split into linked tasks with clear ownership.

### 16. Post-flag-removal checks

After deploying the cleanup build, confirm:

- Application boots and passes readiness.
- Business workflows that previously depended on the flag still function.
- No requests or logs show the application reading the old key.
- No clients or jobs rely on the deleted branch.
- Metrics, alerts, and dashboards no longer filter incorrectly or lose vital signals.
- Error rates, latency, and business outcomes show no regression.
- No config errors arise from the deleted key or shifted defaults.
- Background tasks and consumers continue processing cleanly.
- The Git branch was deleted in the right repository without affecting release/maintenance branches.

If the system supports audits or flag usage reports, use them to confirm the key is no longer evaluated. Keep in mind usage reports may miss offline clients or low-activity versions; cross-check against client support policies and cache lifespans.

### 17. Common misconceptions

**Assuming hitting 100% on a flag means you can delete it immediately.** Some regions, tenants, legacy clients, or periodic jobs may not have transitioned. Verify full scope and the rollback window.

**Deleting the key from the flag service before removing consumers.** Consumers can fall back to unexpected defaults and revert to the legacy branch. Update and deploy code first, then delete the key.

**Deleting every feature flag after release.** Kill switches, entitlements, or operational flags may still be needed. Classify flags and transfer ownership when appropriate.

**Deleting only the `if/else` without hunting down other references.** Flags can linger in mobile clients, workers, tests, manifests, dashboards, or remote configs.

**Deleting old branches without checking data compatibility.** Older versions may still need to read schemas or messages produced by newer versions. Verify migrations and rollback windows.

**Deleting Git branches immediately after cutting a release.** Release branches, hotfix branches, or branches with dependent PRs may still be needed. Check integration status and retention policies.

**Using force delete to clear branches quickly.** Force deletion can drop references to unintegrated commits. Use destructive commands only under understood recovery workflows and proper approvals.

**Leaving temporary flags without review dates.** Stale flags bloat test matrices and obscure which behavior is canonical. Every flag needs an owner and review date.

### 18. Flag and branch cleanup checklist

Before closing a cleanup task, teams should confirm:

- [ ] Flag is properly classified and has an owner.
- [ ] Feature is stable across all relevant environments, regions, and cohorts.
- [ ] Rollback window and legacy client support requirements are evaluated.
- [ ] Official behavior is chosen and recorded.
- [ ] All flag consumers have been located across source, config, clients, jobs, and tests.
- [ ] Legacy conditional branches and dead code are safely removed.
- [ ] Tests, fixtures, snapshots, and contracts are updated.
- [ ] APIs, schemas, messages, and data stay compatible with supported clients/consumers.
- [ ] Manifests, environments, remote config, and defaults are cleaned up in the right order.
- [ ] Still-needed ops flags/kill switches are retained with proper runbooks.
- [ ] Cleanup build is reviewed, built, tested, and deployed.
- [ ] Post-cleanup metrics show no regression or consumers reading old keys.
- [ ] Git feature branches are verified integrated prior to deletion.
- [ ] Release tags, release/maintenance branches, and experiment history are retained per policy.
- [ ] Cleanup issue records commit, release, completion date, and verifier.

### Conclusion

Cleaning up expired flags and branches completes a release's lifecycle. Before deleting anything, teams must classify flags, confirm feature stability across all environments and clients, lock in the official behavior, verify data compatibility, and remove conditional branches along with related dependencies. Once the cleanup build is deployed and verified to have no remaining consumers, flag keys and integrated Git feature branches can be archived or deleted per policy. This discipline reduces technical debt, shrinks test state combinations, and keeps the codebase clearly reflecting the behavior actually in production.
