# Managing Flag Change Permissions, Change History, and Environment Scope

Feature flags allow enabling or disabling application behavior without redeploying the entire software version. As a result, release teams can separate **code deployment** timing from **feature release** timing, scope features to an environment, tenant, or user group, and expand gradually once evidence supports it.

Flag change permissions directly impact production behavior, data, and customer experience. One mis-enabled flag can expose an untested flow; an accidentally disabled kill switch can leave a broken path running during an incident. Effective flag governance therefore defines who can view, create, edit, toggle, and delete flags; which changes need approval; what change history must capture; and which environment, tenant, or user group a value applies to.

## Learning Objectives

After this lesson, learners can:

1. Distinguish code deployment, feature release, and feature flag config changes.
2. Design roles, least-privilege permissions, and approval workflows for flag changes.
3. Define change history fields needed for tracing and state restoration.
4. Manage flag values independently across development, staging, and production.
5. Design flag scopes by environment, tenant, user, cohort, and rollout percentage.
6. Manage the full flag lifecycle from creation, testing, rollout, and deprecation through removal.
7. Integrate feature flags with Canary, Blue-Green, and CI/CD pipelines without turning flags into security authorization mechanisms.

## 1. Where Do Feature Flags Fit in the Release Pipeline?

### 1.1. Decoupling Deploy from Release

Suppose `orders-api:v2.4` is built and deployed to production, while the new payment method inside it is not yet open to customers. The app ships with the new code while the `new-payment-flow` flag remains OFF. Once operations and product owners confirm readiness, they enable the flag for a pilot group and expand incrementally.

```mermaid
flowchart TD
    A[Code changes] --> B[Build and test]
    B --> C[Deploy version with new code]
    C --> D[Feature flag is OFF]
    D --> E[Internal / pilot testing]
    E --> F{Ready for release?}
    F -- Not yet --> D
    F -- Passed --> G[Enable flag for approved scope]
    G --> H[Monitor metrics and feedback]
    H --> I{Stable?}
    I -- Yes --> J[Expand or complete release]
    I -- No --> K[Disable flag / roll back behavior]
```

Feature flags enable faster behavior switches in many scenarios, yet do not replace compatibility testing, migrations, workload rollouts, or rollback plans. Even with the flag OFF, deployed code can consume resources, run startup logic, or harbor bugs affecting the app.

### 1.2. Distinguishing Flag Types

| Flag Type | Purpose | Example | Management Approach |
| --- | --- | --- | --- |
| Release flag | Hide/expose new features during rollout | `new-checkout-flow` | Creation date, owner, target removal date |
| Experiment flag | Split cohorts to compare variants | `checkout-layout-experiment` | Hypothesis, split ratio, exclusions, experiment end date |
| Operational flag / kill switch | Disable a function during incident or overload | `enable-recommendation-worker` | Explicit change permissions, emergency action, alerts |
| Permission flag | Gate visibility or access by plan/entitlement | `premium-reporting-ui` | Never replaces authorization; backend still enforces access |
| Configuration flag | Select runtime parameter or tuning behavior | `search-ranking-v2` | Type validation, valid range, compatibility checks |

The longer a flag lives, the higher the cost of reasoning about and testing code branches. Release/experiment flags should plan for removal once stable. Operational flags can live longer, provided they retain owners, runbooks, and periodic checks.

## 2. Flag Change Permissions and Separation of Duties

### 2.1. Why Permission Governance Matters

Changing a flag value can:

- Open a feature to all customers or a specific tenant.
- Alter payment, pricing, display permissions, or data pipelines.
- Spike load on databases, queues, or external dependencies.
- Skew experiment results and analytics data.
- Disable a kill switch or re-open a failing component.

Accordingly, not everyone with flag access should freely modify every flag across every environment. Permissions must align with role, environment, flag type, and blast radius.

### 2.2. Reference Roles

| Role | Appropriate Permissions | Recommended Limits |
| --- | --- | --- |
| Viewer / Auditor | View configs, states, history, and audit logs | Cannot edit or delete flags |
| Developer | Create flags in dev, update metadata and assigned test configs | Cannot turn on production flags unless explicitly authorized |
| QA / Tester | Read staging configs, enable test cohorts within approved bounds | Cannot alter production or real customer allowlists |
| Release manager | Coordinate release flag changes, schedules, and rollouts | Approve per policy; no default permission to alter arbitrary ops flags |
| Service owner / Product owner | Confirm business impact, scope, and release criteria | Cannot self-grant technical privileges outside assigned scope |
| SRE / Operations | Manage operational flags, kill switches, and incident response | Must record reason, ticket/incident, and post-action review on emergencies |
| Flag administrator | Administer providers, projects, roles, policies, and integrations | Narrowly scoped admin access, monitored and audited separately |

In smaller teams one person may wear multiple hats, yet high-risk changes still benefit from compensating controls such as peer review, service-owner sign-off, or tamper-resistant audit logs.

### 2.3. Action-Level Permissions

Instead of one blanket "manage flags" role, split permissions by action:

- `flag.read`: view states and configs.
- `flag.create`: create flags and metadata.
- `flag.update_metadata`: edit description, owner, ticket, expiry.
- `flag.change_value`: alter values or targeting rules.
- `flag.promote`: expand scope/percentage to higher environments or larger cohorts.
- `flag.rollback`: restore prior configuration.
- `flag.archive`: mark deprecated/retired.
- `flag.delete`: remove flag after confirming zero remaining references.
- `policy.manage`: edit roles, approval policies, and integrations.

Deletion should be more restricted than toggling off. During an incident, an on-call responder needs to flip a flag OFF promptly without needing permission to delete flags, edit allowlists, or change global policies.

### 2.4. Least Privilege and Separation of Duties

Apply these principles:

1. Grant least privilege per environment and service group.
2. Separate proposer, approver, and executor for high-risk changes.
3. Restrict production flag edits to designated personnel.
4. Separate changing simple values from editing targeting rules or tenant allowlists.
5. Grant time-bounded temporary permissions for releases or incident mitigation.
6. Periodically audit roles and memberships; revoke access upon team transfers or project end.

Someone allowed to view flags does not need edit rights. A developer permitted to toggle flags in dev does not automatically need access to enable flags for all production tenants.

## 3. Flag Change Approvals

### 3.1. Classifying Changes by Risk

Not every flag operation requires the same ceremony. Classify by impact:

| Change Level | Example | Suggested Control |
| --- | --- | --- |
| Low | Toggle flag in dev for developer testing | Developer permissions in dev project; history still logged |
| Medium | Enable feature in staging or internal pilot | Ticket, QA sign-off, service owner aware of scope |
| High | Open feature to a production tenant or raise 5% to 50% | Change record, independent approver, metrics, and rollback plan |
| Very high | Enable new payments for all customers, alter pricing logic, or access rules | Policy-mandated approval, business/security review, staged rollout, on-call coverage |
| Emergency | Shut off failing feature via kill switch | Scoped break-glass access, mandatory incident/reason log, post-incident review |

This classification is a template, not a universal regulatory standard. Calibrate thresholds to blast radius, data sensitivity, reversibility, and SLAs.

### 3.2. Required Fields in a Change Request

A flag change request should state:

| Field | Content |
| --- | --- |
| Flag key | Unique, unambiguous flag name |
| Environment | Dev, staging, production, or other environment |
| Current value | Active ON/OFF state or targeting rules |
| Proposed value | New value and exact diff |
| Scope | Global, tenant, user, cohort, region, or percentage |
| Purpose | Feature, incident, or experiment driving the change |
| Risk | Expected impact, dependencies, and touched data |
| Validation | Tests, dashboards, smoke tests, and success criteria |
| Rollback | Prior value, restoration steps, and trigger conditions |
| Owner/approver | Proposer, accountable owner, and approver |
| Duration | Start time, expiry, or review date |

Approvals must bind to the **exact flag key, environment, value, scope, and timeframe**. If targeting rules or percentages change after approval, re-run approval per policy. A generic "release approved" sign-off must never serve as blanket authorization for subsequent flag tweaks.

### 3.3. Sample Approval Workflow

```mermaid
flowchart TD
    A[Propose flag change] --> B[Verify owner, scope, and expiry]
    B --> C[Assess risk and rollback]
    C --> D{Approval required?}
    D -- No per policy --> E[Execute within granted permissions]
    D -- Yes --> F[Reviewer / Service owner approves]
    F --> G{Approved?}
    G -- No --> H[Reject and log reason]
    G -- Yes --> I[Update flag value]
    E --> I
    I --> J[Audit log + metrics]
    J --> K{Criteria met?}
    K -- Yes --> L[Retain or expand per plan]
    K -- No --> M[Roll back flag / open incident]
```

Automated workflows can integrate with CI/CD, change management, or flag providers. Ensure executors clearly see which exact environment and scope an approval covers.

## 4. Change History and Audit Logs

### 4.1. Why Preserve History?

When a feature unexpectedly turns on for all customers, operations must answer:

- Who changed the flag?
- When and in which environment did it happen?
- What were the before and after values?
- Which targeting rules, percentages, or allowlists changed?
- Did the change come through UI, API, CLI, or pipeline?
- Who approved it and which ticket/incident applied?
- Was the change rolled back or overwritten by another action?

Storing only current state makes root-cause analysis and exact restoration difficult. Audit logs support investigations, compliance evidence, and catching out-of-band changes.

### 4.2. Fields in an Audit Event

| Field | Description |
| --- | --- |
| Event ID | Unique event identifier |
| Timestamp | UTC time with synchronized clocks |
| Actor | Executing user or service identity |
| Actor role | Role/permission active at execution time |
| Action | Create, update, toggle, promote, rollback, archive, delete |
| Flag key | Modified flag |
| Project/environment | Target project and environment |
| Before/after | Previous and new values, targeting rules, percentages, or variations |
| Scope | Tenant/user/cohort/region or global |
| Reason | Justification, ticket, change ID, or incident ID |
| Approval | Approver, timestamp, and approval outcome |
| Source | UI, API, CLI, pipeline, or automation |
| Result | Success/failure and error code if any |
| Correlation | Related release ID, trace ID, or request ID |

Never write secrets, access tokens, cookies, unnecessary personal data, or confidential values into audit events. For targeting rules referencing customer IDs, store protected internal IDs subject to retention policies.

### 4.3. Audit Logs Must Be Tamper-Resistant and Queryable

Common safeguards:

- Stream audit events to a centralized append-only log store.
- Separate flag administration rights from audit-log deletion rights.
- Enable auditing on both the flag provider and platform admin APIs.
- Synchronize clocks across components to correlate events accurately.
- Enforce retention, backups, and retrieval procedures per compliance rules.
- Alert on production edits outside change windows or bypassing approval flows.
- Log failed and denied attempts as well when supported by the provider.

Never assume every flag provider guarantees immutable or infinite log retention. Verify provider retention limits, export capabilities, and organizational backup protection.

### 4.4. Change History vs. Current State

Current state shows whether a flag is ON/OFF and what rules apply right now. History shows the sequence of actions leading there. A dashboard reading `new-checkout-flow = ON` cannot tell you who flipped it, for whom, or whether it was approved.

Support querying history by flag key, project, environment, actor, timestamp, and change ID. For targeting rules, render structured diffs so reviewers immediately spot changes to percentages, match conditions, or tenant lists.

## 5. Rolling Back Flag Values

### 5.1. Flag Rollback Is Not Code Rollback

When deployed code misbehaves upon activation, turning off the flag can restore old behavior faster than redeploying an older image. However:

- The new code remains inside the running binary/container.
- Database migrations and already-written rows do not vanish automatically.
- Emitted messages, emails, payments, or external side effects still exist.
- Changes lacking an OFF path or that deleted old logic cannot be reversed by a flag.

Before relying on a flag as a rollback switch, verify that the OFF branch is genuinely safe and compatible with current data state.

### 5.2. Snapshot Configuration Before Changes

Before expanding a production flag, capture the current configuration state or rely on provider revision history. Snapshots should record:

- Flag key and environment.
- Default value.
- Targeting rules and precedence order.
- Percentage rollout/cohort allocation.
- Variations and values.
- Relevant allowlists/denylists.
- Config version/revision and timestamp.

Blindly restoring an entire historical snapshot can overwrite valid concurrent edits made afterward. Compare current vs. target states during rollback and restore only intended portions—or use controlled per-flag revision restores where supported.

### 5.3. Rollback Triggers

Predefine triggers such as:

- Error rates, timeouts, or latencies crossing thresholds.
- Business KPI drops.
- Security, authorization, or data-leak defects.
- CPU, memory, database, or queue usage exceeding budgets.
- Unintended cohorts/tenants receiving the flag.
- Flag provider evaluation failures or disconnected policy services.

For kill switches, grant immediate shutoff authority per runbook without waiting on standard approvals—while still logging incident ID, actor, timestamp, and post-incident review. Never bury a kill switch behind multi-step approvals that block responders from stopping active damage.

## 6. Environment Scope: Dev, Staging, and Production

### 6.1. Same Flag Key, Independent Values

Keep flag keys uniform across environments so code references the same name, while isolating configs and targeting completely:

| Environment | Purpose | Example Value |
| --- | --- | --- |
| Development | Fast developer iteration | ON for dev accounts or OFF by default |
| Test/QA | Integration and regression suites | ON for test suites/tenants with synthetic data |
| Staging | Pre-production verification | ON for internal QA within bounded scope |
| Production | Live customer traffic | Initially OFF, then pilot and approved expansion |

Never blindly copy full production configs to dev or vice versa. Each environment has distinct identities, datasets, dependencies, and privileges. A staging tenant ID may collide with or differ entirely from a real customer tenant in production.

### 6.2. Environment-Scoped Permissions

Sample permission matrix:

| Role | Dev | Staging | Production |
| --- | --- | --- | --- |
| Developer | Create/edit/toggle in assigned projects | Propose or toggle test flags per policy | View; cannot self-expand sensitive flags |
| QA | View and toggle test cohorts | Toggle per test plan | View or join pilot per approval |
| Release manager | View/edit per workflow | Coordinate verification | Execute approved releases |
| SRE/Operations | View | View | Manage ops flags/kill switches per runbook |
| Auditor | Read history | Read history | Read audits and export evidence |
| Flag admin | Manage scoped projects/roles | Manage assigned policies | Limited production admin, separately audited |

This matrix is illustrative; adapt to your provider, org structure, and risk profile. Avoid giving CI/CD pipelines a single admin service account spanning all environments just for convenience.

### 6.3. Controlled Config Promotion

A safe promotion flow:

1. Create flag key and metadata in dev.
2. Review code and test ON/OFF branches.
3. Define matching config in staging using test users/tenants.
4. Verify rules, defaults, and fallbacks in staging.
5. Open a production change record specifying exact target values and scope.
6. Authorized approver signs off; pipeline or operator promotes the exact config.
7. Monitor metrics and store the audit event.

Never promote literal targeting lists from staging if they contain test IDs, staff emails, or secrets. Promote rule structure/intent, then populate user/tenant lists using target-environment identities.

### 6.4. ConfigMaps and Flag Services

Kubernetes ConfigMaps can store non-sensitive settings, yet lack per-flag RBAC, user/tenant targeting, structured change history, or instant per-request updates. If containers read ConfigMaps via environment variables, values load only at startup; patching the ConfigMap leaves running processes unchanged. Volume mounts update files via kubelet eventually, though the application must still watch and reload them.

For flags needing independent toggles, auditing, and targeting, use a dedicated flag service/provider or configuration control plane. Regardless of tooling, verify cache TTLs, provider-disconnect behavior, defaults, and replica synchronization.

## 7. Scope by Tenant, User, Cohort, and Percentage

### 7.1. Rule Evaluation Precedence

A flag can pair a default value with multiple targeting rules. Example:

```text
default: OFF

if environment == "development": ON
else if tenant_id in approved_pilot_tenants: ON
else if user_id in internal_testers: ON
else if stable_bucket(user_id, flag_key) < rollout_percent: ON
else: OFF
```

This is pseudocode. Actual providers may order rules, fallthroughs, or segments differently. Clarify precedence, how conflicts between pilot allowlists and denylists resolve, and behavior when identity attributes are missing.

### 7.2. Choosing Scope Granularity

- **Environment:** toggle across dev/staging/production.
- **Tenant:** every user under one customer receives consistent behavior.
- **User:** specific accounts targeted for testing.
- **Cohort/segment:** groups defined by verified attributes like plan, region, or internal status.
- **Percentage:** random or deterministically hashed share of identities.
- **Request attribute:** restricted to a specific route, HTTP method, or client version.

In B2B SaaS, tenant-level scoping keeps experiences uniform within an organization. For personal UI tweaks, user-level works well. For high-volume stateless endpoints, router-level weighted traffic may fit better. Never base scope on unauthenticated client headers.

### 7.3. Stable Hashing and Bucketing

Example deterministic bucketing by user:

```text
bucket = stable_hash(flag_key + ":" + user_id) mod 100
enabled = bucket < rollout_percent
```

Expanding rollout from 5% to 10% keeps buckets 0–4 enabled while adding buckets 5–9, preventing cohorts from flickering between requests. Use authenticated identities—never client-asserted `userId` strings.

To shuffle cohorts across distinct experiments/releases, include `experiment_id` or `release_id` in the hash input, and document the rule so analytics do not mix cohorts across runs.

### 7.4. Denylists and Holdbacks

Certain users/tenants must stay excluded from a rollout despite matching broad cohorts—such as customers with custom integrations or tenants undergoing incident support. Denylists/holdbacks require owners, reasons, expiration dates, and audits. Clarify whether denylists override allowlists; a safe rule lets an approved holdback block automatic rollout expansion.

## 8. Feature Flag Lifecycle

### 8.1. Creation and Metadata

When creating a flag, record:

- Stable key describing controlled behavior.
- Flag type and technical/business owners.
- Applicable project and environments.
- Safe default value.
- Ticket/epic or release ID.
- Creation date, review date, and target expiry date.
- Dependencies, data impact, and rollback runbook.

Avoid vague keys like `new-feature-1` or recycling deleted keys for new purposes. Because keys appear in code, dashboards, policies, and audits, treat them like public interfaces.

### 8.2. Testing and Expansion

After verifying in dev/staging, enable for pilot tenants or a small percentage. Step up gradually as metrics and KPIs meet gates. Log scope, percentage, actor, and timestamp at every step. When flags affect data writes, verify schema compatibility and confirm the flag can safely turn off after new data exists.

### 8.3. Completing Release and Removing the Flag

Once stable:

1. Lock in the final behavior branch and verify code paths.
2. Delete unused code branches, tests, and documentation.
3. Clean up obsolete targeting rules/segments once confirmed unused.
4. Archive or retire the flag before hard deletion if supported by the provider.
5. Retain audit/history records per retention policy.
6. Confirm zero services or older clients still query the flag key.

Never just flip a flag to 100% and leave dead branches and rules around forever. Flag debt multiplies test states and risks someone accidentally re-enabling a buggy legacy path.

### 8.4. Managing Kill Switches

Kill switches require:

- Defaults chosen for service safety.
- Emergency toggle rights restricted to appropriate on-call staff.
- Dashboards/alerts showing active state and last modification.
- Runbooks detailing ON/OFF effects and verification steps.
- Periodic drills proving the app genuinely responds when flipped.

If a kill switch halts request intake or disables a dependency, check whether toggling drops in-flight work. Flags do not replace circuit breakers, rate limiters, or dedicated infrastructure protections.

## 9. Combining Feature Flags with Deployment Strategies

| Strategy | Role of Feature Flag | Notes |
| --- | --- | --- |
| Recreate | Deploy new code during maintenance window, keep flag OFF, enable after verification | Disabling flag does not eliminate workload replacement downtime |
| Rolling Update | Keep new behavior OFF while Pods roll out; enable once all versions are compatible | Flags and code must stay compatible while old/new Pods coexist |
| Blue-Green | Green holds new code with flag OFF; enable for pilot or post-cutover | If Blue and Green share one flag config, edits affect both slots |
| Canary | Flag selects user/tenant/feature cohort; router selects Canary backend | Do not confuse feature exposure with backend traffic routing; both can coordinate |
| Traffic mirroring | Shadow evaluates code branch when flag enters shadow/test mode | Prevent shadow from triggering production side effects or altering shared flags |

Multiple replicas in the same project/environment typically read the same flag config. To enable a flag exclusively on a Canary workload, scope by version/slot or separate config—never assume a global flag distinguishes Stable vs. Canary Pods without targeting context.

## 10. Practical Flag Management Example

### 10.1. Defining Flag Metadata

Example metadata for a release flag:

```yaml
key: new-checkout-flow
type: release
owner: checkout-team
description: Enable the redesigned checkout flow
default: false
environments:
  development:
    enabled: true
    scope: internal-testers
  staging:
    enabled: true
    scope: qa-tenant
  production:
    enabled: false
    rollout_percent: 0
metadata:
  change_id: CHG-2026-0412
  review_date: 2026-12-15
  expiry_date: 2027-01-15
```

This YAML illustrates metadata structure rather than a universal provider schema. In real systems, separate per-environment values and targeting into provider APIs/configs; never store credentials or secrets in flag files.

### 10.2. Production Rollout Plan

| Step | Scope | Gate Before Proceeding |
| --- | --- | --- |
| 0 | Globally OFF | Code deployed, flag OFF, health checks and dashboards green |
| 1 | Internal testers | Smoke tests, access checks, and business flow verified |
| 2 | 1 pilot tenant | Tenant owner consent, metrics and support ready |
| 3 | 5% eligible users/tenants | Error rates, latency, and KPIs within thresholds |
| 4 | 25% | Sufficient sample size, zero regressions by tenant tier/region |
| 5 | 50% then 100% | Policy approval and verified capacity |
| 6 | Flag removal | Legacy code path removed, audits retained, zero remaining consumers |

Percentages and scopes are examples. Never jump from 5% to 100% purely because time elapsed; require empirical data and accountable sign-off.

### 10.3. Verifying History and Rollback

Record the active revision before toggling. Afterward:

1. Verify actor, environment, scope, and new revision in audit logs.
2. Monitor metrics by cohort and version.
3. On regression, restore previous config or flip flag OFF per runbook.
4. Confirm new requests stop entering the new branch.
5. Reconcile data/side effects produced during the ON window.
6. Log incident/change record and decide whether to stay OFF or retry.

## 11. Operational Scenarios

### Scenario A — Developer Accidentally Flips Production Flag

A developer holding admin permissions across all environments turns on `new-payment-flow` for 100% of production while intending to test staging.

**Mitigation:** Scope permissions by environment; developers edit dev only, QA toggles staging tests, production requires release manager/service owner or policy approval. Separate environments/projects cleanly to prevent misclicks.

### Scenario B — Unable to Identify Who Opened a Flag

A feature is at 100%, yet the dashboard shows only current state with no actor or timestamp.

**Mitigation:** Enable audit events across UI/API/CLI/pipelines, export to centralized logs, and record before/after, scope, actor, source, and change ID. Audit admin privileges and provider retention windows.

### Scenario C — Staging and Production Share Targeting Lists

A staging QA tenant happens to share ID `T-100` with a real production customer. Copying pilot config verbatim exposes the feature to a live customer by mistake.

**Mitigation:** Isolate targeting by environment; never copy identity lists across environments. Promote rule structure only, rebuild allowlists from target-environment identities, and verify before toggling.

### Scenario D — Flag Disabled Yet Errors Continue

After setting the flag OFF, the API keeps writing the new schema and a background worker continues processing new messages.

**Mitigation:** Audit every code path and consumer to verify flag checks. Flag OFF never auto-reverts migrations, queued messages, or side effects. Halt workers/queues per runbook and execute forward-fix or restore if needed.

### Scenario E — Flag Provider Disconnects

Some replicas fail to pull new configs; Pods run mismatched cached values.

**Mitigation:** Define cache TTLs, last-known-good bounds, outage defaults, and synchronization checks. For critical flags, pick safe defaults, alert on stale configs, and test disconnects beforehand. Never assume instant propagation across all replicas.

## 12. Feature Flag Governance Checklist

### At Flag Creation

- [ ] Unique key clearly stating behavior and flag type.
- [ ] Technical/business owners, ticket, review date, and expiry set.
- [ ] Safe default defined and OFF branch tested.
- [ ] Environment, scope, and targeting precedence documented.
- [ ] Flag is not used as an authorization mechanism.

### Before Modifying a Flag

- [ ] Actor holds valid permission for project/environment/flag.
- [ ] Value, targeting rules, scope, and schedule match change request.
- [ ] Proper approval granted if required by policy.
- [ ] Pre-change snapshot/revision and rollback plan recorded.
- [ ] Metrics, alerts, on-call owner, and stop criteria ready.

### After Modifying a Flag

- [ ] Audit captures actor, timestamp, before/after, scope, reason, and approval.
- [ ] Replicas confirmed on expected config; stale caches checked.
- [ ] Metrics and KPIs monitored by cohort/environment.
- [ ] If rolled back, created data and side effects verified/reconciled.
- [ ] Ticket and decision history updated.

### At Feature Retirement

- [ ] Final behavior confirmed and legacy code branch removed.
- [ ] Zero remaining consumers or services reference the flag key.
- [ ] Archived/deleted per permissions and retention policy.
- [ ] Audit evidence preserved for required retention duration.

## 13. Practice Exercises

### Exercise 1 — Designing a Permission Matrix

A team has developers, QA, release managers, and SREs. Propose who may create, toggle, expand, roll back, and delete flags across dev, staging, and production.

**Hint:** Developers create/toggle in dev; QA runs staging tests; release managers coordinate approved production promotions; SREs hold emergency kill-switch/rollback rights during incidents; deletion occurs only after owners confirm zero consumers and retain audit records.

### Exercise 2 — Auditing a Flag Change

`new-checkout-flow` jumped from 5% to 100% in production at 14:05 and triggered errors. List the audit fields to query to identify root cause and accountable actor.

**Hint:** Actor/role, timestamp, before/after, scope, targeting rules, source (UI/API/pipeline), approval, change ID, result, and release ID.

### Exercise 3 — Environment Separation

Staging uses tenant `T-100` for QA, and production also has a customer tenant `T-100`. Why should staging targeting rules not be copied verbatim to production, and how should promotion work?

**Hint:** Identical IDs represent distinct entities across environments. Promote rule structure, rebuild allowlists using verified production identities, and review/approve before enabling.

### Exercise 4 — Flag Rollback vs. Data Impact

A flag enabled writes to a new schema for 30 minutes. After turning it off, the older version fails to read those newly created records. Why wasn't flipping the flag enough, and what steps are needed?

**Hint:** Flags only switch code paths; they do not transform written data. Verify schema compatibility, apply a forward-fix or tested reverse migration/restore, and reconcile side effects.

### Exercise 5 — Handling Provider Disconnection

The flag provider disconnects for 10 minutes; some Pods hold cached ON while others start with default OFF. What is the risk, and what should be designed pre-release?

**Hint:** Inconsistent flag state across replicas. Define last-known-good/defaults, TTLs, refresh mechanisms, stale-config alerts, and fail-safe behaviors; for sensitive changes, hold expansion or disable paths when state cannot be verified.

## Key Takeaways

- Feature flags decouple deploy from release and bound behavior by environment or cohort.
- Separate permissions for viewing, creating, editing values, promoting, rolling back, and deleting by role, environment, and risk.
- Production changes must record flag key, before/after, scope, rationale, approval, and rollback details.
- Audit logs must trace actor, timestamp, origin, revision, and outcome without logging secrets/tokens.
- Dev, staging, and production must keep independent values, identities, and targeting even when sharing flag keys.
- Rolling back a flag reverts only controlled behavior—never code, migrations, written data, or side effects.
- Flags require owners, expiry/review dates, and clear lifecycles; delete flags after removing code paths and consumers.
- Feature flags never replace authentication/authorization; backends must still check permissions on every request.
