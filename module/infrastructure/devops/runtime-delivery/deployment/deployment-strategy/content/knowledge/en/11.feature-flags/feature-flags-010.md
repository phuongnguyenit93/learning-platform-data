# Assigning Owners, Expiration Dates, and Retirement Plans for Unused Flags

## 1. Why Do Feature Flags Need Owners and End Dates?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; and practice traffic shifting, health checks, release observation, data compatibility, and rollbacks on Kubernetes or the cloud. Feature flags decouple code deployment from when new behavior turns on. Teams can deploy code first, enable features for a cohort later, ramp exposure gradually, or shut them off rapidly during an incident.

Yet every added flag introduces another logic branch, configuration entry, and state needing tests. Without accountable owners and deadlines, temporary flags linger for years. Stale flags multiply behavior combinations, obscure dead code, cause drift across environments, and make rollbacks unpredictable.

Therefore, govern every feature flag as a lifecycle-managed change: **defined purpose, named owner, expiration or review date, shutoff criteria, code removal plan, and completion evidence**.

After this lesson, you can:

- Classify flags by purpose and risk level.
- Assign appropriate technical and business owners.
- Set expiration dates, review dates, and removal conditions when creating flags.
- Plan transitions from initial creation through complete removal.
- Define testing, observability, rollback, and configuration cleanup once a flag serves its purpose.
- Establish periodic stale-flag reviews to curb technical debt.

## 2. Distinguishing Feature Flag Types

Not every flag has the same lifespan. Classify flags to enforce proportional governance and cleanup schedules.

| Flag Type | Purpose | Typical Lifespan | Risk If Left Too Long |
| --- | --- | --- | --- |
| Release flag | Deploy code early, enable behavior later | Short-lived, typically one release or a few sprints | Old/new branches coexist, multiplying test combinations |
| Experiment flag | Split cohorts to measure variant impact | Tied to registered experiment duration | Skewed analytics if cohorts/assignments drift; abandoned test branches |
| Operational / kill switch | Quickly shut off a feature or shed load in incidents | Can be long-lived if critical ops control; needs periodic reviews | Switch fails during emergency because fallback went untested |
| Permission / entitlement flag | Gate entitlements or service tiers | Can be long-lived; govern like policy | Flag configuration misused as a substitute for proper authorization |
| Migration flag | Control reads/writes between old/new schemas or backends | Bounded by migration timeline | Dual paths and split data formats persist unexpectedly |
| Configuration flag | Tune runtime behavior or thresholds | Can be long-lived with owner and change control | Config values lose clear origin and change governance |

Release, experiment, and migration flags are temporary and require concrete expirations. Kill switches or permission flags may live longer, provided they retain owners, behavior docs, periodic drills, and review cadences. Never slap a "permanent" label on a flag to bypass governance.

## 3. Assigning Accountable Owners

An unowned flag quickly becomes orphaned when its creator switches teams or leaves. Ownership must belong to a person or team responsible for maintaining decisions about the flag's behavior until final resolution.

### 3.1. Roles to Distinguish

- **Flag owner:** primarily responsible for purpose, state, expiration, reviews, and removal plan—usually the tech lead, service owner, or feature lead.
- **Business owner / product owner:** validates business semantics, cohorts, experiment outcomes, and when to expand or retire.
- **Operational owner:** owns incident usage, kill switch operation, alerts, runbooks, and fallback testing.
- **Code owner:** removes code branches, tests, configs, and technical dependencies during cleanup.

In small teams, one person may hold multiple roles. Still, the record must name who carries ultimate accountability. Avoid recording only "whoever clicked Create"; that person may no longer maintain the service months later.

### 3.2. Minimum Responsibilities of a Flag Owner

A flag owner must:

1. Explain what the flag controls and its default behavior.
2. Identify affected services, routes, tenants, clients, and data.
3. Choose flag type, expiration date, and review date.
4. Confirm expansion, disable, and rollback criteria.
5. Monitor flag status and act on approaching-expiry alerts.
6. Coordinate code/config deletion once the flag is obsolete.
7. Update records, link cleanup PRs, and attach verification evidence.

If an owner leaves the team, transfer ownership to a new person/team before closing handoff tickets or revoking access. Even when a team owns a flag, list an explicit point of contact.

## 4. Setting Expiration Dates and Review Schedules at Creation

An **expiry date** is the milestone by which the owner must either retire the flag or submit a justified extension. Set a **review date** ahead of expiry so the team has time to schedule cleanup.

Illustrative reference policy:

| Flag Type | Suggested Default Lifetime | Review Cadence |
| --- | --- | --- |
| Release flag | 14–30 days after rollout starts | Weekly until removed |
| Experiment flag | Ends upon sufficient sample or registered experiment end | At agreed analysis milestones |
| Migration flag | End of migration plus data compatibility sign-off | Weekly during dual-path window |
| Operational kill switch | No short hard expiry required | At least quarterly and after every activation |
| Permission/entitlement flag | Tied to entitlement and contract policies | Matches access/policy review cycle |
| Configuration flag | Tied to config lifecycle | Quarterly or on major service changes |

These timelines are starting guidelines for internal policy, not rigid universal rules. Tailor them to your release cadence, criticality, compliance obligations, and operational capacity.

### 4.1. Choose Actionable Expirations

Never set vague expirations like "later," "once stable," or "end of year." Anchor expirations to concrete milestones and dates:

- Expected rollout completion date plus observation window.
- Registered experiment end date.
- Scheduled migration contract date once old clients are gone.
- Next scheduled kill-switch review and fallback drill date.

If a milestone depends on an uncertain date, set a near-term review date and a fallback expiration date. Update them whenever the release schedule shifts.

### 4.2. Extensions Require Justification

Extending an expiration should never mean bumping a date just to silence alerts. Require the owner to document:

- Why the flag cannot yet be removed or fully enabled.
- Risks of keeping the flag and coexisting code branches.
- Remaining work, responsible owner, and revised completion date.
- Exit criteria required before retiring the flag.
- Approver sign-off for high-risk or repeatedly extended flags.

If a flag keeps getting extended, revisit its design. It may actually represent a long-term policy, an unowned migration, or an undecided product feature.

## 5. Minimum Metadata for a Feature Flag

Flag records should carry enough detail for someone else to understand intent and act if the owner is unavailable.

| Field | Content |
| --- | --- |
| `key` | Unique, stable name following naming conventions |
| `description` | Controlled behavior and rationale |
| `type` | `release`, `experiment`, `operational`, `permission`, `migration`, or `configuration` |
| `owner` | Accountable individual/team plus internal contact channel |
| `business_owner` | Business decision-maker if different from flag owner |
| `created_at` | Creation timestamp |
| `review_at` | Mandatory review date |
| `expires_at` | Expiration or decision deadline |
| `default_value` | Behavior when flag provider is unreachable or unconfigured |
| `scope` | Affected services, environments, routes, tenants, cohorts, or clients |
| `success_criteria` | Criteria for rollout expansion or experiment conclusion |
| `rollback_plan` | Shutoff/recovery steps and trigger conditions |
| `cleanup_plan` | Code, tests, configs, dashboards, and resources to delete |
| `ticket` | Linked work item or decision record |

Illustrative YAML record:

```yaml
key: checkout.new-shipping-pricing
description: "Use new shipping fee calculation algorithm for checkout"
type: release
owner: checkout-service-team
business_owner: commerce-product-owner
created_at: "2026-11-30"
review_at: "2026-12-07"
expires_at: "2026-12-21"
default_value: false
scope:
  service: checkout-api
  environments: [staging, production]
  cohort: internal-then-progressive
success_criteria:
  - "Fee calculation accuracy meets target"
  - "Zero payment or checkout SLO violations"
rollback_plan: "Disable flag, keep legacy algorithm; inspect created transactions"
cleanup_plan: "Remove old branch, flag config, obsolete tests, and temporary dashboards"
ticket: CHG-12345
```

This is illustrative metadata, not a mandatory provider schema. Align field names, date formats, and owner conventions with internal tooling. Never store secrets or sensitive details inside descriptions or metadata.

## 6. Feature Flag Lifecycle

A straightforward lifecycle can be modeled with these states:

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Active: Owner, expiry, and plan defined
    Active --> RollingOut: Begin cohort enablement
    RollingOut --> Active: Hold to observe or adjust
    RollingOut --> Completed: Broad rollout criteria met
    RollingOut --> Disabled: Rollback / halt experiment
    Completed --> Cleanup: Lock final behavior and open removal PR
    Disabled --> Cleanup: Confirm flag branch no longer needed
    Cleanup --> Removed: Code, config, tests, and dashboards cleaned
    Removed --> [*]
```

### Proposed

Document purpose, flag type, owner, scope, default, expiry, success criteria, and rollback plan. Never create a flag without knowing who will close it.

### Active

The flag exists in the provider/config and code reads it. The owner verifies proper per-environment configuration, required metrics/traces, and provider-failure fallbacks.

### RollingOut

Adjust percentages or cohorts per plan. Log timestamps, percentages, guardrails, and promote/hold/rollback decisions. Prevent concurrent targeting edits without auditing.

### Completed

The feature is broadly enabled or the experiment finished. The owner locks in the final flag value and opens cleanup work to strip obsolete branches. "100% enabled" does not mean the flag is cleaned up.

### Disabled

The flag was shut off due to rollback or cancellation. Confirm default behavior works properly and reconcile created data and side effects. Disabled flags still leave code, configs, and test branches behind to remove.

### Cleanup / Removed

Remove flag conditionals from code, delete configs and targeting from the provider, drop legacy-only tests, and update dashboards/alerts and docs. After confirming zero remaining references, mark `Removed` and save evidence.

## 7. Planning Removal From the Moment You Create a Flag

A strong cleanup plan identifies every artifact requiring updates once the flag ends. Check at least:

1. **Code:** `if/else` conditionals, helpers, wrappers, fallback implementations, and dependencies serving only the obsolete branch.
2. **Tests:** legacy-branch tests, test matrices, fixtures, and obsolete mocks; retain tests covering the final behavior.
3. **Flag provider/config:** targeting rules, segments, percentage allocations, environment values, SDK key references, and metadata.
4. **Data/schema:** temporary fields, enums, cache keys, event versions, or migrations tied to the old branch.
5. **Observability:** dashboards, alerts, metric labels, log filters, and trace attributes created solely for the flag.
6. **Documentation/runbooks:** toggle instructions, change records, troubleshooting guides, and architecture diagrams.
7. **Automation:** pipeline conditions, scheduled jobs, scripts, and stale-flag scanners.

Never delete core operational dashboards or metrics still needed long-term. Cleanup means stripping artifacts tied strictly to the retired toggle while preserving signals needed to monitor the service.

### 7.1. Determining the Final Value

Before deleting a flag, lock in which branch becomes permanent behavior:

- Successful rollout: keep the new branch, delete the old branch.
- Concluded experiment picking variant A: keep A, delete B and assignment logic.
- Rolled-back and cancelled feature: keep safe legacy behavior, delete unreleased new code if no longer planned.
- Long-term kill switch: keep the flag under operational flags with owner, reviews, and periodic drills; do not delete purely due to age.

### 7.2. Never Delete a Flag Before the Rollback Window Closes

Deleting a flag immediately upon hitting 100% strips your ability to shut off late-surfacing bugs quickly. Define a post-rollout observation window covering batch jobs, queues, reconciliations, and older clients. Proceed to cleanup only when:

- Guardrails are clean and business indicators have stabilized.
- The required observation cycle has elapsed.
- Flag-based reversion to the old branch is no longer required.
- Data/schemas are compatible with the final behavior.
- Owner and reviewers approve moving to cleanup.

## 8. Safe Cleanup Workflow

A workflow for release flags:

1. **Confirm final state:** verify the flag has stabilized at 100% ON or OFF per decision; targeting is frozen.
2. **Audit dependencies:** search everywhere reading the key—SDK wrappers, configs, tests, dashboards, pipelines, and jobs.
3. **Pick the retained branch:** decide whether new or old behavior becomes permanent.
4. **Refactor code:** replace the flag conditional with the winning branch; delete dead paths and helpers.
5. **Update tests:** prune impossible combinations; keep unit/integration/contract tests for final behavior.
6. **Verify data compatibility:** confirm schemas, caches, events, and clients no longer need the old branch; run contract migrations separately if needed.
7. **Delete flag config:** remove key, targeting, segments, and environment values from the provider after code stops reading it.
8. **Clean observability/docs:** remove temporary dashboards/alerts, update runbooks and decision records.
9. **Verify:** build/test, grep for leftover references, inspect runtime logs, and confirm the provider records zero key reads.
10. **Close record:** link PR, deletion timestamp, verifier, and cleanup evidence; transition flag to `Removed`.

Order of code vs. config deletion must match your provider and rollout mechanics. Typically, deploy code with the flag reference removed first, verify runtime instances no longer read it, and then delete the key in the provider. Deleting the provider key while running code still reads it can cause SDKs to emit unexpected defaults or fallbacks.

## 9. Before and After Cleanup Example

Before cleanup:

```typescript
function calculateShipping(order: Order, flags: FlagClient): Money {
  if (flags.enabled("checkout.new-shipping-pricing", order)) {
    return calculateNewShipping(order);
  }

  return calculateLegacyShipping(order);
}
```

After successful rollout, the new behavior becomes permanent:

```typescript
function calculateShipping(order: Order): Money {
  return calculateNewShipping(order);
}
```

Cleanup must inspect callers of `calculateShipping`, unit tests for the legacy algorithm, fixtures, flag client mocks, flag-segmented dashboards, and provider configs. Never delete a single `if` statement and declare cleanup finished.

If retaining a long-term kill switch, keep the flag check while making defaults and fallbacks crystal clear:

```typescript
function enableNewCheckout(flags: FlagClient): boolean {
  // Kill switch: false means use the safe fallback path.
  return flags.enabled("checkout.kill-switch-disabled") === false;
}
```

This snippet illustrates intent only. In real code, pick flag names that express enabled/disabled clearly and avoid double negatives like `kill-switch-disabled`; standardize boolean conventions and test both branches thoroughly. Long-lived kill switches require runbooks, state metrics, and drills proving they work.

## 10. Managing Flags Across Environments and Targeting

A flag can hold different values across development, staging, and production. Manage those differences deliberately:

- Declare code defaults and define behavior when the provider times out, disconnects, or returns invalid values.
- Synchronize keys and metadata across environments; audit production targeting changes.
- Never reuse one key for two unrelated purposes or recycle a deleted key name.
- Restrict who can edit targeting, especially on permission/entitlement flags and kill switches.
- Log change history: actor, timestamp, before/after values, and reason.
- Verify cache/config propagation timing so you know how fast edits take effect.

If the provider becomes unreachable, the app needs risk-appropriate fallbacks. For payments or access checks, choose fail-open vs. fail-closed intentionally per business and security requirements; no universal safe default fits every flag.

## 11. Detecting Expired or Unused Flags

Combine provider metadata, code search, and telemetry to spot stale flags.

Signals to review:

- `expires_at` passed while the flag remains active.
- Owner no longer exists or stops responding.
- Flag stays 100% ON for a long stretch while code still maintains both branches.
- Flag stays OFF indefinitely with no release plans.
- Zero evaluation events or reads over an extended window.
- Flag is absent from active release plans, experiments, or migrations.
- Overlapping flags control the same behavior.
- Key exists in the provider with zero codebase references.

Never auto-delete a flag purely from zero evaluation counts. It may guard a rarely used route, a scheduled batch job, or an emergency incident path. Inspect code, schedules, and runbooks before deciding.

### 11.1. Stale Flag Report

A periodic report might look like:

| Flag | Owner | Type | Expiry | Last Review | Signal | Action |
| --- | --- | --- | --- | --- | --- | --- |
| `checkout.new-shipping-pricing` | checkout team | release | 10 days overdue | 2 weeks ago | 100% ON, legacy branch remains | Open cleanup PR |
| `search.rank-experiment` | search team | experiment | 3 days overdue | Yesterday | Experiment ended | Lock winner and remove assignment |
| `payments.safe-mode` | payments on-call | operational | No short expiry | This month | Active kill switch | Retain, run periodic drills |
| `orders.new-schema-write` | orders team | migration | 7 days left | Today | Dual-write still active | Verify backfill and draft contract plan |

This table illustrates reporting only. "Overdue" status should trigger owner tasks and policy alerts—not blind automated shutoffs that could unexpectedly alter production behavior.

## 12. Automating Governance Without Silently Altering Production

Automate checks and reminders:

- Require owner, type, expiry, review date, default, and cleanup plan at creation.
- Run CI checks ensuring new flags carry complete metadata and compliant key naming.
- Generate scheduled reports listing flags nearing expiry, overdue, unowned, or unreviewed.
- Run static/AST scans flagging keys in code missing metadata, or metadata with zero code references.
- Require owner/service-owner review on cleanup pull requests.
- Post-deploy, verify runtime evaluations and provider usage drop to zero before deleting the key.

Automation should detect issues and file alerts/tickets. Never auto-disable or delete a production flag purely because its expiry passed—unless your organization enforces an explicit policy with risk review and recovery paths. Expiration dates mandate human review, not unverified production mutations.

## 13. Lab: Cleaning Up Checkout Feature Flags

A `checkout-api` service has three flags:

| Flag | Current State | Current Owner | Situation |
| --- | --- | --- | --- |
| `checkout.new-shipping-pricing` | 100% ON in production for 21 days | Original engineer switched teams | Rollout succeeded; legacy pricing branch still in code |
| `checkout.payment-safe-mode` | OFF in production, ON in staging | Payments on-call | Kill switch used during payment provider outages |
| `checkout.tax-experiment` | 50/50 split | Product analyst | Experiment reached sample size, winner not yet chosen |

Tasks:

1. Determine which flag is ready for cleanup, which stays, and which awaits a decision.
2. Assign a new owner and business verifier for `checkout.new-shipping-pricing`.
3. Set review/expiry schedules per flag type and risk.
4. List code, tests, configs, dashboards, and docs to remove for the release flag.
5. Identify tests to keep after deleting the legacy pricing branch.
6. For the kill switch, describe drills and metrics proving the fallback works.
7. For the experiment, specify who picks the winning variant and what statistical evidence is needed before cleanup.
8. Draft a stale-flag report and a justified extension procedure.

### Reference Approach

`checkout.new-shipping-pricing` has been at 100% for 21 days while its original owner moved teams. First transfer ownership to the checkout service team and have the product owner confirm new behavior as permanent. Verify data, SLOs, rollback window, and older clients; then open a PR removing the legacy branch, obsolete tests, and flag config. Deploy code with the key removed, verify zero evaluations at runtime/provider, then delete the provider key and update records.

`checkout.payment-safe-mode` is an operational kill switch and should be kept if operationally needed. Confirm `payments on-call` ownership and document triggers, defaults/fallbacks, change permissions, dashboards, and drill cadence. Never delete a kill switch simply because it currently sits OFF.

`checkout.tax-experiment` cannot be cleaned up until the product analyst or product owner locks the winning variant. Review assignment stability, sample size, primary metrics, guardrails, and statistical results. Once a variant is chosen, delete the losing branch and assignment code, and archive a decision record explaining the choice.

## 14. Feature Flag Governance Checklist

### At Creation

- [ ] Clear purpose and flag type defined.
- [ ] Flag owner and business/operational owner assigned as needed.
- [ ] Default value and provider-failure behavior specified.
- [ ] Scope defined by service, environment, cohort, or client.
- [ ] Concrete review and expiry dates set.
- [ ] Success criteria, rollback plan, and cleanup plan documented.
- [ ] Ticket/decision record linked and change permissions enforced.

### During Rollout or Active Use

- [ ] Targeting changes audited with accountable actors.
- [ ] Dashboards separate metrics by flag state/cohort appropriately.
- [ ] Exposure can be reduced or shut off per runbook.
- [ ] Owners review on schedule and act on approaching expirations.
- [ ] Data/schemas/clients stay compatible while both branches coexist.

### At Retirement

- [ ] Final behavior locked in and flag rollback window closed.
- [ ] All code, test, config, job, and pipeline references audited.
- [ ] Unused branches deleted and tests updated.
- [ ] Schema, cache, event, and client compatibility verified.
- [ ] Code with flag reads removed deployed prior to deleting provider key per procedure.
- [ ] Targeting, segments, temporary dashboards/alerts, and stale docs cleaned up.
- [ ] Zero evaluations/references verified and cleanup evidence saved.
- [ ] Record transitioned to `Removed` and ticket closed.

Feature flags deliver agility when backed by explicit owners and lifecycles. Every flag needs an accountable person, a scheduled review date, exit criteria, and a concrete removal plan. Once rollout completes, lock in final behavior, delete dead branches, update tests and configs, and confirm zero remaining references before closing the record. Keep flags long-term only when they serve clear operational or policy roles with active owners and periodic verification.
