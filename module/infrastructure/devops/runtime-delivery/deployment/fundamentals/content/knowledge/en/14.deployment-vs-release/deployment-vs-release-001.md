# Deploying Code to an Environment vs. Enabling Features for Users

An application version may already be deployed to production while users do not yet see the new functionality. Conversely, a feature can be enabled for a small group of users while the majority continues using the old behavior. This is possible when a team separates two activities: **deployment** puts new artifacts and code into the runtime environment; **release** decides when, for whom, and at what scope a feature is made available.

Distinguishing these two activities helps teams reduce release risk. Code can be deployed and verified in production before a feature is opened; teams can enable features in stages, monitor feedback, and quickly turn them off when issues are detected. In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this forms the foundation for combining CI/CD, feature flags, canary releases, and post-release verification into a controlled change process.

## 1. Deployment and release are two different decisions

**Deployment** is the process of putting an artifact or software version into a target environment and making it runnable. Work may include pulling images, updating workloads, providing configuration, running compatible migrations, waiting for readiness, and verifying new instances.

**Release** is the decision to make a change or feature available to specific users, services, or target groups. A release can be controlled via feature flags, routing configuration, access permissions, experiment cohorts, or an operation that enables functionality.

| Aspect | Deployment | Release |
|---|---|---|
| Core question | Which code or artifact is installed and running in which environment? | Who gets to use the new feature, starting when, and under what conditions? |
| Target of change | Artifacts, workloads, runtime configuration, deployment resources | Features, product behavior, user groups, or traffic percentage |
| Common tools | CI/CD, container registry, orchestrator, IaC, deployment manifests | Feature flags, policies, product configuration, routing, and release management |
| Outcome to verify | Correct artifact running, instances ready, configuration valid | Target user group has access and new behavior works as expected |
| Recovery method | Redeploy previous artifact, fix configuration, or replace workload | Turn off the flag, narrow the user group, or shift traffic back to stable behavior |

The two activities often happen close together but do not have to be simultaneous. Deployment can finish before release; release can take place after verifying the new code in production. In some simple systems, deployment and release remain a single action because new features automatically appear as soon as the new code runs.

## 2. Example: code is already in production, but the feature is not yet enabled

Suppose the checkout service adds a new payment method. The team deploys version 2.5.0 to production, but the feature is controlled by a flag named **new-payment-method**.

Initially, the flag is off. The new application still runs, but the branch handling the new payment method is not activated for users. The team can:

1. Confirm that image 2.5.0 is running in production.
2. Run smoke tests and check existing payment flows.
3. Enable the flag for internal accounts or a testing group.
4. Monitor errors, latency, and transaction success rate.
5. Gradually expand the user group if results meet thresholds.
6. Turn off the flag if an issue affecting the new feature is detected.

In this example, deployment completed in the initial step, while release was carried out afterward in scoped stages. Turning off the flag can restore the old behavior faster than redeploying the entire application, provided that the old and new code coexist safely and the flag genuinely controls all relevant execution paths.

## 3. Why separate deployment time from release time?

Separating deployment from release brings several benefits:

- **Reduces pressure at release time:** code has already been deployed and checked beforehand, so when enabling the feature, the team focuses on user behavior and business metrics.
- **Limits blast radius:** the feature can be enabled for employees, a beta group, or a small percentage of users before expanding.
- **Detects issues early:** new code can run in the real environment without wide public exposure, helping verify configuration, integrations, and telemetry.
- **Separates technical authority from product authority:** the operations team can deploy artifacts following the pipeline process; the product team or authorized personnel can decide when to open a feature according to policy.
- **Flexible recovery:** for bugs confined to flag-controlled functionality, turning off the flag can quickly reduce impact while the team investigates.
- **Supports independent release schedules:** code can be shipped to production frequently, while features are opened according to product plans, customer support readiness, or business conditions.

These benefits are only achieved when flags are properly designed and managed. A flag cannot make a schema change that breaks older versions compatible; nor can it prevent startup failures or bugs outside the protected code branch.

## 4. Feature flags are a common tool for controlling releases

A feature flag (also called a feature toggle) is a configuration condition that lets an application enable or disable a behavior without necessarily redeploying the artifact.

Simple example:

~~~text
if new_payment_method_enabled:
    show_new_payment_method()
else:
    show_existing_payment_methods()
~~~

This is pseudocode illustrating the concept. The flag may be fetched from local configuration, a flag management service, or a policy system. The application needs a safe default value if the flag cannot be loaded.

A flag typically has:

- A unique name and description of its purpose.
- A default state.
- Environment scope.
- Targeting rules, such as account groups or user percentages.
- An owner and people authorized to make changes.
- A start time, review deadline, or planned removal date.
- A way to observe results and a way to turn it off during an incident.

Flags can be read at application startup, refreshed periodically, or queried when handling a request. Each approach has different latency and characteristics. If flags are cached, turning one off does not necessarily take effect immediately across all instances; the team needs to know the propagation time and verify the actual state.

## 5. Types of feature flags and their purposes

Not all flags have the same lifecycle. Some common types:

| Flag type | Purpose | Example |
|---|---|---|
| Release flag | Hide functionality under development until ready to release | Enable the new checkout interface |
| Experiment flag | Split user groups to compare variants | Test two signup page layouts |
| Operational flag | Enable/disable a component to shed load or respond to incidents | Disable large image processing when the system is overloaded |
| Permission flag | Control features by service tier or account permissions | Allow only Enterprise accounts to use advanced reporting |

Different flag types may share the same technical mechanism, but they require different policies. Release flags typically have a short lifespan and should be removed once the feature stabilizes. Permission flags can be a long-term part of the product permission model and need to be governed like authorization logic. Feature flags should not be used to replace an authorization system for sensitive data or operations.

## 6. Dark deployment and dark launch

**Dark deployment** typically refers to deploying new code or components into an environment without allowing users to use that functionality yet. The code may be loaded and started, but the feature branch remains disabled.

**Dark launch** can put part of a new processing path into production without showing the result to users. For example, the system runs a new search algorithm in parallel, logs results to compare with the current algorithm, but still returns the old results to users.

Dark launches are useful for evaluating performance, compatibility, and behavior against production data. However, parallel execution still consumes resources and can produce side effects. Experimental branches should not send emails, create payments, write data, or call external systems as real transactions unless isolation mechanisms are in place.

If shadow traffic is used, duplicated requests must be tagged and have write permissions restricted. Read-only operations are generally safer, but can still increase database load or expose data if the shadow system is not adequately protected.

## 7. Releasing by user group and traffic percentage

Feature flags allow phased releases by group:

1. Internal group: employees or test accounts.
2. Beta group: customers who opted into testing.
3. Canary cohort: a small group selected by stable criteria.
4. Broader percentage: opened to a portion of users or requests.
5. General availability: enabled for all eligible audiences.

Teams can select users by account, tenant, region, service tier, or percentage. Rules must remain stable during testing. If each request randomly chooses a different state, a single user might see the new interface on one request and revert to the old interface on the next.

For percentage rollouts, use stable assignment based on an appropriate identifier, such as hashing the account ID combined with the flag key. This keeps an account consistently in the same cohort throughout the test. User identifiers must be protected, avoiding putting personal data into logs or metric labels.

Releasing by group does not mean the percentage of users equals the percentage of requests. A small group of highly active users may generate most of the traffic; teams need to monitor both cohort size and request volume.

## 8. Combining deployment with canary release

A rolling deployment replaces groups of running instances incrementally. A canary release limits the portion of users or traffic exposed to a change. The two mechanisms can be combined, though they are not synonymous.

For example, a team can:

- Rolling-deploy the new version to all production replicas while keeping the feature flag off.
- Turn the flag on for the internal group to verify.
- Open the flag to 5% of eligible accounts.
- Monitor error rates and business metrics.
- Gradually increase to 25%, 50%, and then 100% if thresholds are met.

In other cases, canarying can be done at the routing layer by sending only a percentage of requests to the new instance group while the rest go to the old version. That is canary deployment at the infrastructure level. Feature flags typically control behavior within the same version or workload group.

When using both, record both the instance version and the flag state. Knowing only that 5% of traffic went to the canary without knowing which flags were enabled can leave root-cause analysis incomplete.

## 9. Workflow from code to release

A workflow that separates deployment and release can include:

1. **Development:** add new functionality behind a flag that is off by default.
2. **Integration:** run unit tests, integration tests, and test both flag-on and flag-off branches.
3. **Build:** create an artifact with a defined version and digest.
4. **Deploy:** promote the same artifact through staging and production via the CI/CD pipeline.
5. **Platform verification:** verify workloads, readiness, configuration, connectivity, and telemetry.
6. **Private verification:** enable the flag for internal accounts or run a controlled dark launch.
7. **Phased release:** open the flag to a small cohort, then increase scope when signals pass.
8. **Stability confirmation:** verify technical and business metrics over an appropriate observation period.
9. **Completion:** enable broadly, update release status, and schedule removal of temporary flags.

The pipeline can automate most steps, though broad feature activation may require approval under product or operational policy. Approvals should be tied to the specific release, cohort, monitoring thresholds, and shutoff plan.

## 10. Testing both flag-on and flag-off states

A flag creates multiple behavioral branches. Testing only when the flag is on risks breaking the old behavior still used by most users. Testing only when the flag is off risks the new feature failing when turned on.

The test suite should cover:

- Flag off: existing behavior remains correct.
- Flag on: new functionality works as specified.
- Flag unreachable: application falls back to a safe default.
- Flag changed while running: updates take effect according to policy.
- Unauthorized user: cannot enable or use restricted features.
- Cohort boundaries: accounts inside and outside the test group are handled properly.
- Coexisting versions: requests or data can be processed safely during rollout.

For flags controlling access permissions, tests must confirm server-side authorization. Hiding a button in the UI is not enough to protect an API; users can still call the endpoint directly.

## 11. Monitoring releases with technical and business metrics

When enabling a feature, the team needs to measure the impact of the feature itself, not just overall service health.

Signals can include:

- Request success and error rates by flag variant.
- p50, p95, p99 latency of the new flow.
- Business completion rates, such as successful checkouts or completed registrations.
- Rate of users encountering errors or abandoning the flow.
- Resource consumption generated by the new processing.
- Errors in related dependencies, queues, or databases.
- Actual number of users with the flag enabled and cohort request volume.

Telemetry should be tagged with release ID, application version, and flag variant. Do not write tokens, emails, or personal data directly into metric labels. When a cohort is small, interpret rates cautiously because small sample sizes cause high variance.

For A/B experiments, in addition to tracking technical errors, define the primary metric, control group, and experiment duration in advance. Do not conclude one variant is better from a few random observations or pick favorable metrics after the experiment ends.

## 12. Turning off a flag and rolling back a deployment are different operations

When a bug is detected, the team needs to determine whether the bug lies in the feature itself or in the artifact/runtime:

| Situation | Typically appropriate action |
|---|---|
| Only the new feature branch fails; base code remains stable | Turn off the flag or narrow the cohort |
| New artifact causes crashes, startup failures, or breaks existing features | Stop rollout and redeploy a stable artifact |
| Flag configuration targets the wrong user scope | Fix the policy or flag configuration, then re-verify the cohort |
| Database migration makes the old version incompatible | Stop changes and handle data per runbook; do not just swap images |
| External dependency fails for both versions | Shed load, use fallback, or address the dependency; rolling back code may not resolve the root cause |

Turning off a flag can be a fast mitigation, but only while the application is running and the old branch remains valid. If new code breaks startup before reading the flag, the flag cannot help recover. If a migration has already broken the old schema, turning off the flag does not automatically restore data.

A release plan should clearly define conditions for turning off the flag, who is authorized to act, and how to confirm the change has propagated to instances. If flags are cached, know the maximum update delay and have a way to read the actual active state.

## 13. Risks of using feature flags

Feature flags introduce additional state and logic branches, which also carry costs:

- **Long-lived flags:** old and new code coexist, increasing complexity and the number of branches to test.
- **Inconsistent configuration:** instances cache different values, giving users inconsistent behavior.
- **Mis-scoped flags:** features get enabled for unintended tenants or environments.
- **Dependency on the flag service:** if the service is unavailable, the application needs safe defaults and caching.
- **Misuse for authorization:** flags do not replace server-side authorization.
- **Side effects:** the new branch may still run in the background or write data even if the UI does not display it.
- **Hard to trace:** missing flag metadata leaves teams unsure which variant a user experienced.

Every temporary flag should have an owner, purpose, review date, and removal condition. After a release stabilizes, the team should remove the old branch and unnecessary flags. Keep a flag permanently only when it serves a long-term role and is managed as part of product or operational policy.

## 14. Database and data changes still require compatibility

Separating deployment and release does not eliminate migration risk. New code may be deployed with the flag off; however, the deployment process might still have run migrations or altered data.

For example, the new version needs a **delivery_note** column. The team can add the column in a backward-compatible way before deploying the new code. The new code is deployed with the flag off; after verification, the flag is enabled for a small cohort. Only when no old versions depend on the previous schema anymore are the old structures removed.

A safe sequence:

1. Expand the schema in a way that old versions still work.
2. Deploy new code with the flag off by default.
3. Verify the new code and data compatibility.
4. Release the feature by group.
5. Migrate or backfill data in batches when needed.
6. After the release stabilizes and no old code depends on it, contract the schema.

If a migration produces incompatible data or deletes data, turning off the flag is not enough to undo it. A forward fix, backup restoration, or separate reconciliation plan is needed.

## 15. Access governance and auditing for release decisions

Deployment and release can be performed by different teams or roles. This is useful when separation of duties is needed, but permissions and history must be clear.

A governance model can include:

- Build pipelines are allowed to create artifacts but lack permission to enable production features.
- Deploy identities are allowed to update workloads per environment.
- Feature management identities can only modify flags within their assigned scope.
- Release approvers can confirm cohort expansions according to policy.
- Runtime identities only read the necessary flags or configurations.

Audit logs should record which user or workload changed the flag, timestamp, before/after values, environment, cohort, and release ID. Do not log secret contents. Production changes must be traceable and have a procedure to restore the previous configuration.

For flags affecting payments, access control, or sensitive data, perform stricter reviews and server-side testing. Features enabled by cohort must still comply with authorization, validation, and corresponding business controls.

## 16. End-to-end example: releasing a new payment method

The checkout team develops an e-wallet payment method. The feature is placed behind a flag named **wallet-payment-enabled**.

**Build and deploy:** CI runs tests for both flag-on and flag-off branches, builds artifact 2.5.0, and deploys the same digest to staging and then production. The production flag defaults to off. The team verifies readiness, database connectivity, logs, and metrics.

**Internal verification:** the flag is turned on for employee accounts. The team performs sandbox transactions, checks callbacks, and reconciles status. Telemetry records version, release ID, and flag variant.

**Limited release:** the flag is turned on for the beta group. The team monitors payment success rate, provider timeouts, p95 latency, and user drop-off rate. Once metrics pass thresholds with sufficient sample size, the scope is expanded.

**Expansion:** the cohort percentage increases in stages. If errors occur only in the e-wallet branch, the team turns off the flag so users fall back to existing methods while investigating. If the new artifact causes errors even in the existing checkout flow, the team stops the rollout and evaluates redeploying a stable artifact.

**Completion:** once the feature stabilizes, the team enables it broadly for eligible users, updates operational documentation, and removes the temporary release flag in a follow-up change. Any migrations and generated data are handled under a separate plan.

This example shows that deployment brings code into the runtime environment, while release controls when users access the feature. The two steps can have different criteria, responsible owners, and recovery methods.

## 17. Checklist for separating deployment and release

Before bringing changes into production, the team can review:

- [ ] Artifacts have a clear version and digest, are tested, and trace back to a commit.
- [ ] New code can run safely when the feature is not yet enabled.
- [ ] Flags have safe defaults and fallback behavior when the flag service is unreachable.
- [ ] Both flag-on and flag-off branches are tested.
- [ ] Cohorts and targeting rules are defined, reviewed, and verifiable.
- [ ] Permission to enable production flags is separated from build and deploy permissions where appropriate.
- [ ] Telemetry records version, release ID, and flag variant.
- [ ] Technical and business thresholds exist for each expansion step.
- [ ] An owner is assigned and the flag shutoff procedure has been verified.
- [ ] Artifact rollback and data recovery have separate plans when needed.
- [ ] Migrations are compatible with coexisting versions.
- [ ] Temporary flags have an owner and a removal schedule.
- [ ] Actual behavior is verified and results are recorded post-release.

Deployment answers which code is running in which environment; release answers who gets to use the feature and when. Separating the two activities allows teams to deploy early, verify privately, and open features within a controlled scope. When feature flags have safe defaults, clear change permissions, cohort-level telemetry, and appropriate recovery plans, an organization can release flexibly while maintaining traceability and risk control.
