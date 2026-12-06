# Decoupling Feature Enablement from Code Deployment Using Feature Flags

An application version can be deployed to production while the new feature inside it is not yet enabled for users. A **feature flag** is a mechanism that controls application behavior using a configuration value that can be changed independently of building and deploying code. As a result, a team can ship new code to an environment, verify it in a small scope, enable it by user group, or turn it off quickly during an incident without creating a new build for every feature state change.

This lesson belongs to the **Feature Flags** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, a module that helps learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. The content focuses on decoupling code deployment from feature release, choosing flag types, evaluating users, managing flag configuration and lifecycle, combining feature flags with deployment strategies, and practicing safe feature toggling on Kubernetes or the cloud.

## 1. Distinguishing Code Deployment from Feature Enablement

In a traditional workflow, a single deployment usually puts new code into production and exposes the new behavior to all users at the same time. This tightly couples release timing with activation timing. If a feature has a bug, the team may have to roll back the entire application even if most other changes in the release are healthy.

A feature flag creates a control layer between deployed code and executed behavior:

```text
Build and deploy v2 code
          |
          v
New code is present in production
          |
          v
Read feature flag state
          |
     +----+----+
     |         |
   OFF        ON
     |         |
     v         v
Old behavior  New behavior
```

For example, a team deploys `checkout-api:v2`, which contains both the new shipping fee calculation logic and the old logic. Initially, the `new_shipping_pricing` flag is `false`, so users continue to see results from the old logic. After testing and verification, the team enables the flag for internal staff, then a small group of customers, and then expands further.

| Activity | What Changes | Requires Code Redeployment? |
| --- | --- | --- |
| Build/deploy | Artifact, image, Pod, or instance is changed | Yes |
| Toggle feature flag | Selected behavior inside already-deployed code | Usually no, if the application supports dynamic flag updates |
| Infrastructure config change | Replicas, CPU/RAM, routes, network policies, or storage | Depends on the change |
| Application rollback | Artifact version or deployment config reverts to a previous version | Requires redeployment/revision change |

Feature flags do not replace deployment strategies. Rolling Update still decides how Pods are replaced; Blue-Green still decides how environments are switched; Canary still controls traffic scope. Flags decide which behavior path runs inside the version receiving requests.

## 2. Benefits and Limitations of Feature Flags

Feature flags are useful when a team needs to:

- Deploy code before a feature is ready for all users.
- Decouple the deployment schedule from the product release schedule.
- Enable a feature for employees, beta testers, tenants, or a selected percentage of users.
- Quickly turn off faulty behavior with a kill switch while keeping the application running.
- Run A/B experiments with controlled variants.
- Perform multi-step migrations, such as gradually shifting from an old service to a new service.
- Reduce risk when combining Canary or Blue-Green with behavioral changes.

Flags also introduce complexity. Each flag can create multiple behavior branches, multiple combinations that need testing, and configurations that can drift between environments. Long-lived flags can become dead code or make logic harder to understand. Without owners, expiration dates, and a cleanup process, the system accumulates flags whose intended state no one remembers.

Flags cannot fix a bug in deployed code if the error occurs before the flag check, during application startup, or in a shared dependency. Flags also do not automatically reverse written data, destructive migrations, or emitted messages. Each flag's blast radius and separate data recovery approach must be defined.

## 3. Classifying Feature Flags by Purpose

Not all flags share the same lifecycle or operational requirements. Classification helps determine naming conventions, change permissions, lifetimes, and testing strategies.

| Flag Type | Purpose | Example | Typical Lifecycle |
| --- | --- | --- | --- |
| **Release flag** | Hide an unreleased feature or roll it out gradually as planned | `new_checkout_flow` | Temporary; removed after the feature stabilizes |
| **Operational flag / kill switch** | Toggle behavior on/off to protect the service during an incident | `disable_recommendation_enrichment` | Can be long-lived; requires an owner and runbook |
| **Experiment flag** | Split users into variants to measure outcomes | `checkout_button_variant` | Tied to experiment duration; removed after conclusion |
| **Permission flag** | Control features by role, service plan, or contract | `advanced_export_enabled` | Can be long-lived; must coordinate with authorization |
| **Migration flag** | Control gradual transition between two implementations or dependencies | `read_from_new_catalog` | Temporary; removed after migration completes |

Do not use feature flags as the sole authorization mechanism. A flag can decide which feature is displayed or which processing path is selected, but the API must still authenticate the user and check permissions on the server. A client modifying JavaScript or sending direct requests must never bypass access control.

### Choosing the Right Flag Type

- Use a release flag when code is already deployed but the product team is not ready to announce the feature.
- Use a kill switch for a capability that may need to be shut off quickly to protect SLOs or dependencies.
- Use an experiment flag when you need stable cohort assignment and hypothesis-driven measurement.
- Use a permission flag to reflect usage rights already determined by an entitlement/authorization system.
- Use a migration flag to control reads/writes across old and new systems during a transition.

If a single flag is serving multiple purposes—for example, controlling access permissions while also acting as a kill switch—split those decisions so operators do not accidentally revoke business entitlements when they only intend to shed load on a dependency.

## 4. Flag Design and Naming Conventions

Flag names should describe the behavior or goal rather than being hardcoded to deployment version numbers. A name like `use_v2` quickly loses meaning once `v3` exists; a name like `new_shipping_pricing` describes the controlled behavior.

A helpful set of conventions:

- Use short, clear names in a consistent casing style, e.g., `new_checkout_flow`.
- Avoid vague names like `enable_feature`, `test_flag`, or `temporary`.
- Scope flags to the appropriate service or domain to avoid name collisions.
- Record description, flag type, owner, creation date, goal, review date, and removal conditions.
- Distinguish the default value when the flag system cannot be read from the configured value in the control plane.

Example metadata for a flag:

| Attribute | Illustrative Value |
| --- | --- |
| Key | `new_shipping_pricing` |
| Service | `checkout-api` |
| Type | Release flag |
| Owner | Checkout Team |
| Default | `false` |
| Rollout | Internal → 5% → 25% → 100% |
| Created | Flag creation date |
| Review / expiry | Planned review or removal date |
| Rollback behavior | Disable flag to revert to old logic if data is compatible |

Flag names should not expose personal data, customer names, or security information. Flag values are also not a place to store secrets, tokens, or business data.

## 5. Reading and Evaluating Flags in the Application

The application needs a way to retrieve flag states. Options include static environment-based config, a centralized flag management service, or an SDK that evaluates flags by user/tenant. The choice depends on dynamic update requirements, service count, latency, availability, and auditability.

Simple logic example:

```javascript
async function calculateShipping(order, context) {
  const enabled = await flags.evaluateBoolean(
    "new_shipping_pricing",
    context,
    false
  );

  if (enabled) {
    return calculateShippingV2(order);
  }

  return calculateShippingV1(order);
}
```

The `false` value here is the fallback if the SDK has no value or fails to evaluate the flag. For flags controlling high-risk new features, the fallback should usually preserve known-stable behavior. For a kill switch, the fallback must be chosen based on the consequences of enabling vs. disabling; no single default fits all flag types.

### Avoid Calling the Flag Service on Every Request When Unnecessary

SDKs typically maintain a local cache or receive configuration updates via streaming/polling. This reduces latency and avoids making every request depend on a network call to the flag service. However, the cache can be stale for some period. You need to understand:

- Whether configuration updates arrive via push or polling.
- The maximum time an instance can hold a stale value.
- Behavior when the SDK loses connectivity or starts up for the first time before fetching config.
- How to verify that all replicas have received the same config version.
- How to record flag key, variant, and configuration version in telemetry.

For decisions that must remain consistent within a workflow, evaluate the flag once at the appropriate boundary and pass the result/variant through a trusted context. If each service evaluates independently with different caches, a single workflow might unexpectedly mix multiple variants.

## 6. Evaluating Flags by User, Tenant, or Attributes

Flags can apply to all users or only a specific group. Evaluators usually accept a context containing required attributes, for example:

```json
{
  "userKey": "user-123",
  "tenantKey": "tenant-42",
  "environment": "production",
  "region": "ap-southeast-1",
  "plan": "business"
}
```

This is illustrative data. Pass only the attributes actually needed by the rules; do not include email addresses, phone numbers, or sensitive information in the context without valid justification. Internal IDs or pseudonymous keys can be used for grouping.

Example rules:

| Condition | Flag Result |
| --- | --- |
| Development environment | Enabled for the development team |
| User belongs to internal staff group | Enabled |
| Tenant is on the beta list | Enabled |
| 5% of users deterministically selected | Enabled for Canary cohort |
| All other cases | Disabled |

To keep cohorts stable, systems typically use hashing or persistent assignment keyed by user/tenant. When rollout percentages change, decide whether to retain previously assigned groups or reassign them. For tenants, evaluate load distribution because one large tenant can generate traffic far exceeding the expected percentage.

Do not trust client-declared attributes if they determine privileges or special cohorts. The gateway or backend must extract user/tenant from authenticated identity and strip spoofed headers.

## 7. Combining Feature Flags with Rolling Update, Blue-Green, and Canary

Feature flags control behavior inside code; deployment strategies control how versions are introduced into a cluster or receive traffic. Combining them properly reduces risk, though it also introduces additional states to control.

| Deployment Strategy | Role of Feature Flag | Example |
| --- | --- | --- |
| Recreate | Keep new behavior off while new Pods start; enable after verification | Deploy `v2` during maintenance window, then turn on new feature |
| Rolling Update | Allow old/new Pods to coexist while enabling new behavior only when compatible | Deploy `v2` first with flag OFF; enable once all Pods support the flag |
| Blue-Green | Test Green with flag OFF, then enable flag for Green before or after cutover as planned | Green undergoes smoke tests with new code but old behavior, then feature is activated |
| Canary | Combine traffic cohort and flag cohort to limit test users | Only beta-cohort users receive new behavior even when requests reach `v2` |

Do not use a flag to simulate routing if the goal is to test infrastructure or network paths. A request may still hit the same Pod while a flag selects different behavior; that is different from routing requests to two independent versions.

### Avoiding Incompatible States Between Pods

During a Rolling Update, `v1` Pods that do not yet recognize the flag key may coexist with `v2` Pods running the new code. If the flag service turns the flag on immediately, some requests may hit Pods that do not support the new path. Therefore, follow this sequence:

1. Deploy code capable of reading the flag while keeping the flag OFF.
2. Wait until all relevant Pods/workers are running the flag-aware version.
3. Verify release metrics and readiness.
4. Enable the flag for the planned cohort or percentage.
5. Monitor and disable the flag if needed.

If you cannot guarantee that coexisting versions understand the flag or schema consistently, keep the flag OFF until rollout completes or design cross-version compatibility.

## 8. Using Flags as a Kill Switch

A kill switch is an operational flag that disables a feature or processing path during an incident. For example, if product recommendations call an overloaded dependency, the team can disable `recommendation_enrichment` so the main API keeps serving.

A kill switch requires:

- Clearly defined OFF behavior: skip dependency, use fallback, or return minimal results.
- A safe fallback value if the flag service is unavailable.
- Designated personnel/teams with change permissions and audit logging.
- Dashboards showing flag status and request counts per branch.
- A runbook documenting activation criteria, decision-makers, and post-disable verification steps.
- Periodic drills/tests to ensure the flag still works and has not been bypassed by new code.

A kill switch should not be a single global off-switch for the entire application when only one dependency or function is failing. Narrowing the scope limits impact on unrelated flows.

Do not place the flag check after a path that is already hung or dependent on the failing dependency itself. The flag must be evaluated early enough and have an update path independent of the component being disabled.

## 9. Managing Configuration and Flag Change Permissions

Flags can directly affect production behavior, so changing a flag is an operational change that must be controlled. A flag management system should support access control, environment separation, auditing, and configuration history.

Recommended principles:

- **Environment isolation:** development, staging, and production have separate configs; never automatically copy production state to other environments or vice versa.
- **Least privilege:** users can only modify flags within their assigned service/environment scope.
- **Audit:** record who changed what, when, before/after values, and reason.
- **Review:** flags affecting payments, data, or access control require an appropriate approval workflow.
- **Change history:** ability to view and restore previous configurations.
- **Validation:** check rules, context, and default values before applying.
- **Secret management:** never store credentials or secret keys in flag values.

For high-impact flags, enforce rate or max-exposure limits to prevent an accidental click from enabling a feature for all users. Maintain a separate emergency procedure that still records audit trails afterward.

## 10. Data Compatibility When Toggling Flags On or Off

Turning a flag off only switches the execution path in code. It does not automatically undo data already written while the flag was on.

For example, `new_shipping_pricing` may have populated a new `pricing_version` column or emitted a new event. If you later turn off the flag and revert to old logic, the old system must still be able to read records and events already created. Check:

- Can the OFF path read data produced by the ON path?
- Do both old and new columns/schemas need to be preserved during the rollback window?
- Are there irreversible writes such as charging cards, sending emails, or firing webhooks?
- Are new events compatible with old consumers?
- If the flag is turned back on later, will data state remain consistent?
- Is separate backfill, reconciliation, or migration required at the end of rollout?

For schema changes, continue using **expand → migrate → contract**. Add new structures in a backward-compatible way, deploy code that can read both formats, backfill and reconcile, and only drop old structures after the rollback window expires and no consumers depend on them.

Do not use a feature flag to mask a destructive migration that has already run. If new data cannot be read by old code, you need a roll-forward fix or a controlled data recovery plan.

## 11. Testing Flag States

A flag increases the number of possible execution branches in an application. A single boolean flag creates two states; multiple flags can cause combinations to grow rapidly. Not all combinations are valid, so define a risk-based test matrix.

| Case | Test Objective |
| --- | --- |
| Flag OFF | Old behavior continues working and never invokes the new path |
| Flag ON | New behavior works properly with valid inputs and edge cases |
| Missing flag | Application uses the defined fallback |
| Flag service disconnected | Requests proceed per cache/fallback policy without hanging indefinitely |
| Runtime config update | Instances converge within an acceptable timeframe |
| User/tenant context switch | No misapplied cohorts or cross-tenant state leakage |
| Kill switch triggered | Risky path stops and fallback operates properly |
| Code rollback | Old version handles data created while flag was ON |

Write unit tests for both ON and OFF branches, integration tests with the SDK/config provider, and smoke tests for business flows. For cohort-based flags, test both included and excluded users as well as missing-identity cases.

You do not necessarily need to test every combination of every flag when there are many. Classify flags by impact, pick critical combinations, and automatically detect expired flags for cleanup.

## 12. Observing Flags in Production

Application metrics should expose both the code version and the relevant flag/variant state. If telemetry only logs `release=v2`, the team cannot tell whether a request ran the new or old branch.

Useful telemetry fields include:

- `service`, `release_id`, `environment`.
- `flag_key` and `variant` or ON/OFF state.
- Pseudonymous cohort or tenant group identifier—never raw personal information.
- Request count, error rate, and latency broken down by branch.
- Business outcomes: successful orders, failed transactions, workflow completion rates.
- Flag evaluation errors, cache age, and configuration version.

Avoid putting user IDs, emails, tokens, or sensitive context values into metric labels, as this creates high cardinality and leaks data. Use controlled traces/logs or pseudonymous IDs when investigating.

When enabling a flag, observe both ON and OFF branches and compare against baseline. Looking only at aggregate metrics can allow errors in a small cohort to be masked by the rest of the traffic.

## 13. Flag Lifecycle and Cleanup

A flag should not live indefinitely if it only exists for a release. Every flag needs a lifecycle and an accountable owner.

```text
Propose flag
     |
     v
Create key, owner, type, and review date
     |
     v
Deploy code with flag OFF
     |
     v
Test and roll out by cohort
     |
     v
Evaluate / expand / disable
     |
     v
Lock in default behavior
     |
     v
Remove old branch and flag from code/config
     |
     v
Test, deploy, and update documentation
```

Flag retirement process:

1. Confirm the feature is fully released or the experiment has concluded.
2. Choose the final default behavior and update configuration.
3. Remove unused code branches, SDK evaluations, and obsolete rules.
4. Delete the flag from the control plane once running application versions no longer reference it.
5. Run tests and deploy to verify the codebase no longer depends on the flag.
6. Update owner/status in the flag catalog or release record.

Do not delete a flag from the control plane before all instances have stopped referencing it if the SDK might return an unexpected fallback. Conversely, do not leave old code branches around forever after a flag is permanently ON; leftover branches increase maintenance cost and test state explosion.

Operational flags or permission flags may need to stay long-term, but they still require an owner, periodic reviews, and documentation of ON/OFF behavior.

## 14. Example Flag Implementation on Kubernetes

A Kubernetes ConfigMap can provide simple configuration values to an application. For example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-feature-flags
  namespace: checkout
data:
  NEW_SHIPPING_PRICING: "false"
```

A Deployment can read the value via environment variables:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          env:
            - name: NEW_SHIPPING_PRICING
              valueFrom:
                configMapKeyRef:
                  name: checkout-feature-flags
                  key: NEW_SHIPPING_PRICING
```

This example uses a ConfigMap for illustration. Environment variables inside a container are typically read at process startup; editing a ConfigMap does not automatically update environment variables in running processes. You may need to restart Pods or use a dedicated config-reload mechanism. If you need fast toggling without restarts, use a flag service/SDK or have the application watch file/config updates with tested semantics.

A ConfigMap is not a secrets store and does not natively provide cohort targeting, auditing, or per-user rollouts. For production flags that change frequently, consider a dedicated feature flag management system or a role-controlled configuration control plane.

### Separating Flags by Environment

Do not share a single ConfigMap or flag project between development and production if experimental changes could affect production. Each environment should have its own config, distinct environment name/ID, and matching access permissions. Before toggling a production flag, verify the exact service, project, and environment.

## 15. Safe Feature Enablement Workflow

A workflow you can apply to release flags:

1. **Prepare:** define owner, goal, target user groups, success thresholds, and disable criteria.
2. **Deploy:** deploy code containing ON/OFF branches; keep flag OFF by default.
3. **Verify baseline:** check that all Pods/workers support the flag and share the required schema/config.
4. **Internal enablement:** turn on for employees or selected test groups.
5. **Canary enablement:** open to a small cohort; monitor errors, latency, resources, and business outcomes by flag variant.
6. **Progressive rollout:** expand scope in stages once sample sizes are sufficient and thresholds are met.
7. **Full release:** enable for all eligible targets and keep monitoring after expansion.
8. **Cleanup:** lock in default behavior, remove old branches and temporary flags past the scheduled deadline.

If an error occurs, disable the flag per the runbook, verify the old branch works, and inspect data written by the new branch. If the bug resides in shared code or process startup, roll back the application or ship a fix; turning off the flag may not be enough.

## 16. Lab: Decoupling Deployment and Release of Shipping Pricing

**Scenario:** `checkout-api:v1` currently calculates shipping fees using existing rules. The team develops `v2` with a new algorithm and adds the `new_shipping_pricing` flag. The application runs three replicas on Kubernetes; the database is shared and must remain compatible with both branches.

### Part A — Flag Design

1. Document purpose, flag type, owner, default, target groups, and review date.
2. Define that the OFF branch keeps using legacy logic and the ON branch uses new logic.
3. Define metrics to track: errors, p95, calculated fees, successful orders, and reconciliation discrepancies.
4. Define criteria to enable, increase percentage, halt, and roll back.

### Part B — Deploy Code with Flag OFF

1. Deploy `checkout-api:v2` with the flag OFF.
2. Verify all Pods are Ready and running the same flag-aware release.
3. Invoke the checkout flow and confirm results still follow legacy logic.
4. Test the flag service/config provider; verify fallback when configuration cannot be read.

### Part C — Cohort Enablement

1. Enable the flag for internal staff.
2. Validate fee calculations against a representative dataset and compare with expected outputs.
3. Open to a small cohort, e.g., 5% deterministically assigned users.
4. Monitor separate metrics for ON/OFF branches and inspect written records.
5. Expand scope in stages once sample size and thresholds are satisfied.

### Part D — Test the Kill Switch

In the lab environment, inject a controlled error in the ON branch, such as fee calculations exceeding a defined deviation threshold. Turn off the flag and verify new requests return to legacy logic. Check in-flight requests, flag cache, all replicas, and data already written by the new branch.

### Part E — End the Flag Lifecycle

Once the feature is stable and fully released, set the new logic as the default behavior and remove the legacy branch and release flag from code. Run tests, deploy the cleanup build, and update the flag catalog. If the flag is a long-term kill switch, keep it but transition it to an operational process with an owner and runbook.

### Result Record Sheet

| Item | Evidence to Record |
| --- | --- |
| Flag | Key, type, owner, default, environment, and review date |
| Deployment | Release/image, number of flag-aware Pods, and rollout timestamp |
| Initial state | Flag OFF; old behavior working |
| Cohort | Enabled users/tenants, assignment rules, and percentage |
| Metrics | Error rate, p95/p99, CPU/RAM, and business outcomes by variant |
| Kill switch | Toggle timestamp, convergence time, and post-disable behavior |
| Data | Schema, created records/events, and compatibility when OFF |
| Cleanup | Code branches, temporary flags, and configs removed or justification to keep |

## 17. Lab Completion Criteria

Learners complete this lesson when they can:

1. Explain the difference between deploying code and enabling a feature.
2. Classify release, operational, experiment, permission, and migration flags.
3. Design keys, defaults, owners, cohorts, expiration dates, and disable conditions.
4. Deploy code with flags OFF, then enable independently by user group.
5. Combine feature flags with Rolling Update, Blue-Green, or Canary without creating incompatible Pod states.
6. Use a kill switch and verify fallback behavior when the flag service disconnects.
7. Track metrics by release and flag variant while protecting context and user data.
8. Explain why disabling a flag does not automatically undo data or side effects that have already occurred.
9. Clean up release flags on time and maintain owners/runbooks for operational flags.

Feature flags decouple when code is deployed from when new behavior is activated. When designed with clear fallbacks, stable cohorts, per-branch telemetry, and an owned lifecycle, flags let teams release incrementally and respond rapidly when a new feature causes trouble. That effectiveness is only realized when teams also control data compatibility, change permissions, and cleanup of flags that have served their purpose.
