# Feature Flags in Release Control

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, deployment puts an application version and configuration into a target environment; release decides when a change or feature becomes available to users. The two activities can happen at the same time, but they do not have to coincide. A feature flag is a mechanism that separates when code is deployed from when a feature is enabled.

An application can be deployed to production containing the source code for a new feature while its flag remains off. After verifying that the version is stable, the team can enable the feature for internal employees, a small group of users, or a limited percentage of traffic. If signs of error appear, the team can turn off the flag to reduce impact without waiting to build and redeploy the entire application, provided the path when the flag is off remains safe.

Feature flags also introduce a runtime configuration layer that must be managed as part of the release. A flag must have an owner, purpose, targeting rules, default value, expiration, and observability. Leaving flags around indefinitely or toggling them without control causes the system to accumulate multiple logic branches and hard-to-test states.

After this lesson, learners will be able to:

- Explain how feature flags separate deployment from release.
- Distinguish release flags, operational flags, experiment flags, and permission flags.
- Design stable targeting by user, group, region, or traffic percentage.
- Organize phased rollouts and define conditions to expand, hold, or reduce release exposure.
- Use a kill switch to disable a feature during an incident.
- Manage the flag lifecycle, test flag states, and monitor results by cohort.
- Recognize the limits of feature flags and avoid using flags to replace security mechanisms or deployment processes.

## 1. Separating deployment time from release time

Deployment answers the question: which application version is installed or running in the environment? Release answers the question: which change is being provided to users, to which user group, and starting from when?

| Concept | Decision | Example |
|---|---|---|
| Deployment | Put artifact and runtime configuration into the environment | Deploy checkout-api 3.8.0 to production |
| Release | Make functionality available | Enable e-wallet payment for 5% of users |
| Feature flag | Control a functional branch by state or rule | WALLET_PAYMENT_ENABLED=false or a rule applying only to the canary cohort |
| Rollback deployment | Return workload to a previous artifact or configuration version | Run image digest 3.7.4 again |
| Disable feature | Turn off a function at runtime | Turn off the wallet payment flow while basic checkout keeps working |

For example, version 3.8.0 contains both the existing checkout and the new wallet payment flow. The team deploys this version to production with the flag off. After checking readiness, logs, and existing flows, the team enables the flag for internal employees. If everything is stable, the team expands by traffic percentage.

Separating the two moments allows teams to prepare source code and infrastructure ahead of time, then decide when users actually access the feature. However, flags do not replace testing, approvals, or post-release verification. New code is still deployed and running in production, so it must meet the same quality, security, and compatibility requirements as any other code.

## 2. Types of feature flags and their purposes

Not every flag serves the same goal. Classification helps determine who can change it, what needs to be monitored, and when it must be removed.

| Flag type | Purpose | Typical lifecycle | Example |
|---|---|---|---|
| Release flag | Keep a new feature off until ready to release | Short-term; should be removed after rollout completes | Enable the new checkout interface |
| Operational flag | Control operational behavior or shed load | Can be long-term if it has an owner and policy | Disable thumbnail generation to reduce CPU load |
| Experiment flag | Group users to compare experiences | Time-bound to the experiment | Compare two checkout page layouts |
| Permission flag | Control access by entitlement or service tier | Can be long-term | Allow a tenant to use advanced features |

Release flags typically create temporary code branches while a feature is being rolled out. Operational flags can serve as service protection switches—for instance, disabling a background task when a dependency is overloaded. Experiment flags require proper cohort design and statistical analysis. Permission flags relate to entitlements, but should not be the sole authorization mechanism for sensitive resources.

A flag can be misused if its name and owner are unclear. For example, using a release flag as an authorization gate can let users access data if the flag is misconfigured. Access permissions must still be verified on the backend using proper identity and policies.

## 3. Structure and components of a feature flag

A flag is not just a boolean variable. In real systems, it can include an identifier, default state, targeting rules, applicable environments, configuration version, and governance metadata.

| Attribute | Role | Example |
|---|---|---|
| Key | Stable identifier in code and management system | checkout.wallet-payment |
| Type | Value type | boolean, string, number, or structured variant |
| Default value | Behavior when configuration cannot be retrieved | false |
| Targeting rules | Conditions to select users or requests | tenant, user cohort, region |
| Environment | Configuration scope | staging, production |
| Owner | Responsible team | team-checkout |
| Purpose | Reason for existence | rollout wallet payment |
| Created/expiry date | Creation timestamp and review deadline | 2026-12-15 |
| Fallback behavior | Behavior when provider fails | retain defined safe value |
| Audit history | Who changed the state and when | change event and approval |

Illustrative configuration example:

~~~yaml
flags:
  checkout.wallet-payment:
    type: boolean
    default: false
    enabled: true
    owner: team-checkout
    purpose: gradual rollout of wallet payment
    environments:
      staging:
        enabled: true
        targeting:
          - cohort: internal-testers
      production:
        enabled: false
        targeting:
          - cohort: internal-testers
            enabled: true
    review_date: 2026-12-15
~~~

The actual structure depends on the feature management platform. What matters is that states and rules are traceable, verifiable, and changed under control. Do not put secrets, private keys, or credentials into flag metadata.

## 4. How flags are evaluated and how users are targeted

When an application receives a request, the SDK or configuration layer evaluates the flag based on key, context, and rules. Context can include user ID, tenant ID, region, application version, or permitted attributes.

Examples:

- Enable only for internal employee accounts.
- Enable for tenants enrolled in beta.
- Enable for a region after verifying dependencies in that region.
- Enable for 5% of production users.
- Enable for customers with the appropriate entitlement.

Targeting needs well-defined rules and should avoid unnecessary personal data. When splitting by percentage, use stable hashing on an appropriate identifier so the same user gets the same result throughout the experiment or rollout. Re-randomizing on every request can cause a user to repeatedly flip between two experiences, skewing analytical data and producing inconsistent behavior.

Several principles:

1. Use a stable, appropriately scoped identifier, such as a tenant ID or internal user ID.
2. Prefer cohorts that can be explained and reproduced during investigations.
3. Define clear precedence across allowlists, denylists, tenant rules, and percentage rollouts.
4. Avoid targeting based on sensitive attributes without justification and proper controls.
5. Do not write raw personally identifiable data into flag evaluation logs.
6. Ensure rules yield deterministic results when context is missing or invalid.

If a flag is evaluated on the client, never treat flag state as proof of authorization. Users can modify the client or send direct requests. The backend must independently authenticate permissions and verify entitlements before performing sensitive operations.

## 5. Phased rollouts

Gradual rollout expands feature availability in small steps. Each step has an observation window and criteria to decide whether to continue, hold, or stop.

An example plan:

| Stage | Enablement scope | Verification objective |
|---|---|---|
| Local/CI | Developers and test automation | Verify code branches and contracts |
| Staging | Testers and stakeholders | Verify integrations, business flows, and configuration |
| Internal production | Internal employees | Verify on production infrastructure at small scope |
| Canary | 1–5% of traffic or a defined cohort | Compare errors, latency, and business metrics |
| Limited rollout | 10–25% | Check scalability and dependency impact |
| Broad rollout | 50–100% | Confirm stability at higher load |
| Completed | All eligible audiences | Record release and schedule release flag removal |

The percentages above are examples, not universal thresholds for every system. For low-traffic services, small percentages may produce too few requests to draw conclusions. For systems with financial transactions or high impact, teams may need to roll out by tenant or region rather than random sampling.

Before each percentage increase, check:

- Error rate and latency of the new version compared to baseline.
- Completion rates of critical business flows.
- Load on databases, queues, and dependencies.
- Retry counts, timeouts, and circuit breaker trips.
- User feedback or support tickets.
- Metric quality and sufficient sample size for evaluation.

Do not advance a rollout solely because the application still returns HTTP 200. Check business outcomes and dependency signals as well.

## 6. Conditions to continue, hold, or stop a rollout

Feature flags enable rapid changes to release scope, but decisions should be based on predefined criteria.

| Decision | Example condition | Action |
|---|---|---|
| Continue | Error rate, latency, and business metrics are within thresholds | Expand cohort or percentage as planned |
| Hold | Metrics lack sufficient sample size, show variance, or dependencies are unstable | Keep current percentage and extend the observation window |
| Reduce | New version performs worse than baseline without severe impact | Decrease percentage or narrow the cohort |
| Disable | Severe errors, corrupt data, or security risk | Turn off the flag and verify traffic stops entering the new branch |
| Rollback deployment | Bug is in code or runtime that the flag cannot isolate | Stop rollout and deploy a stable artifact |

Define who has decision-making authority. Some operational flags may be disabled automatically by automation when thresholds are breached; production release flags may require confirmation from an on-call responder or incident commander. Changes affecting data or access rights need dedicated procedures.

When disabling a flag, verify that actual behavior has switched back to the safe execution path. If the application caches flags for a long period or some instances have not received the new configuration, part of the traffic may still execute the faulty code path. Observe the applied revision and evaluation results.

## 7. Kill switches and the limits of turning off flags

A kill switch is a flag or control mechanism that allows quickly disabling a feature or operation at risk of causing an incident. For example, disabling PDF invoice generation when the rendering service is overloaded, or turning off a payment method when a provider returns errors.

A good kill switch needs:

- Tested safe shutoff behavior.
- Rapid change capability, restricted to authorized personnel or automation.
- A deterministic fallback value when the flag service is unreachable.
- Logging/auditing for every toggle event.
- A dashboard to confirm the applied state across instances.
- An owner and a runbook for activation scenarios.

Not every feature can be shut off instantaneously. If new code has already written data in an incompatible schema, turning off the flag may not recover the data. If the bug lies in initialization code before the flag is evaluated, an application-level kill switch may not let the process start. If the flag service fails, the application must use a pre-designed fallback.

A kill switch also does not replace rollback. It is useful when a bug is contained within an isolatable functional branch; if a new artifact breaks the entire process, memory usage, or protocol, a rollback or roll-forward is required.

## 8. Configuration sources, caching, and flag consistency

Flags can be distributed through a feature management platform's control plane, local SDK evaluation, configuration files, or internal services. Many SDKs cache rules to lower latency and keep working during disconnections.

This introduces several issues:

- Instances can receive different config revisions for a period of time.
- Cache TTL delays a flag turn-off from updating immediately on some instances.
- Flag provider disconnection may cause the SDK to fall back to defaults or cached values.
- Client and backend may evaluate the same flag under different contexts.
- A flag may be changed while metrics are not yet sufficient to confirm all instances applied it.

Define:

1. Authoritative configuration source and who is allowed to modify it.
2. Distribution mechanism and maximum cache duration.
3. Fallback behavior when the provider is unavailable.
4. How to track the revision received on each instance.
5. How to verify the actual traffic split after a change.
6. Procedure to restore a previous config revision.

For flags controlling sensitive operations, fallback behavior must be chosen by risk. For example, if a new payment flag cannot be read, defaulting to `false` may be safer; however, if a flag controls an essential function, disabling everything could disrupt the service. Decisions must be documented in the design rather than letting the SDK pick an unintended default.

## 9. Feature flags do not replace authorization or security policies

Feature flags primarily control the visibility or execution of a feature. Authorization determines whether an identity is permitted to perform an action on a resource. These two layers must work together, but cannot replace one another.

For example, a flag might control whether the UI displays a refund button. When receiving a refund request, the backend must still verify identity, role, permissions on the order, business limits, and anti-fraud policies. Hiding a button on the frontend does not stop forged requests.

Principles:

- Backend always checks authorization for sensitive operations.
- Do not use flags as secrets or authentication mechanisms.
- Do not place tokens or credentials in flag values or metadata.
- Restrict who can modify production flags.
- Audit flag changes that affect permissions or data.
- Verify that defaults/fallbacks do not accidentally open sensitive functionality.
- Do not let the client decide entitlements solely based on a flag received from the server.

Permission flags can represent a tenant's or plan's entitlements, but actual permissions must be verified against an authoritative data source on the backend.

## 10. Testing across multiple flag states

Feature flags add behavioral branches. A feature can have off, on, targeted, percentage rollout, and provider-failure fallback states. When multiple flags interact, the number of combinations grows rapidly.

A testing strategy is needed:

- **Default/off path:** verify the application behaves properly when the flag is off.
- **Enabled path:** verify the new functionality when the flag is on.
- **Targeting path:** verify the target cohort is enabled and out-of-scope cohorts remain off.
- **Fallback path:** test when the flag provider times out or lacks configuration.
- **Transition path:** test when the flag switches from off to on and vice versa.
- **Compatibility path:** test multiple application versions receiving flags concurrently during rollout.
- **Authorization path:** verify the backend still rejects unauthorized requests even when the flag is on.
- **Interaction path:** test dependent or mutually exclusive flags.

Testing every combination of all flags is not always necessary. Prioritize combinations with high impact on business flows, data, security, and resilience. Flags with dependencies should be documented in the schema or configuration documentation.

A helpful rule is that every release flag must have a test for its safe default state and a test for the new branch. After the release completes and the flag is removed, delete old code branches and update tests to reduce the number of states to maintain.

## 11. Observing release outcomes by cohort and version

Looking only at aggregate service metrics can mask errors in a small cohort within overall traffic. Therefore, attach version and flag state information to telemetry without exposing personal data.

Signals to track:

| Group | Metric or event | Purpose |
|---|---|---|
| Flag evaluation | Key, variant, config revision, environment | Know which rule each instance used to evaluate the flag |
| Exposure | Cohort or rollout group | Identify who actually received the feature |
| Reliability | Error rate, timeout, retry, crash | Compare new branch with baseline |
| Performance | p50/p95/p99 latency, CPU, memory | Detect performance degradation |
| Business | Checkout success, payment authorization, conversion | Measure business outcomes |
| Dependency | DB connections, queue lag, provider errors | Detect cascading impacts |
| Operations | Flag change event, actor, timestamp | Trace who changed the state |

Do not use raw user IDs or emails as metric labels because of high cardinality and privacy risks. Cohort IDs, tenant classes, or controlled identifiers can be used instead.

When comparing cohorts, account for differences in traffic, devices, regions, and behavior. A small group may not represent all users. Experiments need proper cohort design and analytical methods; canary releases need operational risk assessment before expansion.

## 12. Managing flag lifecycle and technical debt

A flag has a lifecycle similar to a release configuration:

1. **Created:** declared with key, owner, purpose, and default.
2. **Tested:** verified in CI/staging across required states.
3. **Deployed disabled:** code is in the environment, but the flag is not broadly open.
4. **Targeted:** enabled for a small group or test cohort.
5. **Rolling out:** gradually expanded per plan and release gates.
6. **Fully released:** feature is available to the target audience.
7. **Cleanup:** remove the flag and unneeded code branches.
8. **Archived:** store change history per policy.

Release flags should generally be removed after rollout completes and a verification period passes. Keeping them too long means every code change may have to maintain both old and new branches. Many interacting flags create hard-to-test combinations and raise the risk of dead logic.

Minimum recommended metadata:

- Responsible owner or team.
- Purpose and flag type.
- Creation date and review/expiry date.
- Defaults per environment.
- Targeting rules.
- Affected systems or business flows.
- Personnel authorized to make production changes.
- Cleanup conditions and related tickets if needed.

Alerts can be automated for overdue flags, ownerless flags, or flags left at 100% too long while old code branches remain.

## 13. Example: releasing an e-wallet payment method

A team develops an e-wallet payment method for checkout. Version 3.8.0 contains the new code path, but the feature is controlled by the `checkout.wallet-payment` flag.

**Preparation:** The team creates the flag with default `false` in production, owner `team-checkout`, and a review date. The backend checks authorization, entitlements, and transaction status independently of the flag. CI tests both flag-off and flag-on branches.

**Deployment:** The pipeline deploys the same artifact 3.8.0 to staging and production. In production, the flag remains off, so users continue using existing payment methods. The team verifies readiness, error rates, database migrations, and endpoint configuration.

**Internal release:** The team enables the flag for internal employees and authorized test accounts. The system records config revisions and cohort metrics. The team tests creating payment intents, callback handling, timeouts, and idempotency.

**Canary:** The flag is enabled for a small group or 5% of eligible users. Dashboards split payment success rate, provider errors, latency, and duplicate transactions by cohort. If metrics meet thresholds, the team expands to 20%, 50%, and 100% across observation windows.

**Incident:** If the provider returns errors or payment failure rate exceeds thresholds, the on-call engineer turns off the flag. The system verifies that instances received the new config revision and new requests no longer enter the e-wallet branch. Already-created transactions must be reconciled by transaction ID; turning off the flag does not automatically cancel or reverse submitted payment intents.

**Completion:** After a stabilization period, the team marks the release complete, removes temporary code branches if no longer needed, removes the flag from configuration, and retains the audit record. If a bug exists in the artifact or shared code path, the team executes a deployment rollback or roll-forward per the runbook.

This example shows that feature flags help control usage scope and shorten response time. They do not replace transaction data management, permission checks, observability, or deployment-level recovery plans.

## 14. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Treating deployment as synonymous with release | Users may see features immediately when code is deployed | Keep flags off until release gates pass |
| Using flags instead of authorization | Direct requests can bypass UI controls | Backend checks permissions independently |
| No clear default | Provider failure can cause undefined behavior | Define risk-based fallbacks |
| Randomizing cohorts per request | Users flip states continuously and metrics are skewed | Use stable targeting |
| Monitoring only aggregate metrics | Small-cohort errors are hidden | Split by version, variant, and cohort |
| Enabling at 100% without removing the flag | Accumulates code branches and technical debt | Set expiry dates and cleanup tasks |
| Letting too many people edit production flags | Uncontrolled changes and poor traceability | RBAC, approvals, and auditing |
| Using a kill switch for every type of failure | Fails to handle startup, data, or shared-code bugs | Define flag scope and rollback runbooks |
| Not checking cache propagation | Some instances still use old rules | Track config revisions and cache TTL |
| Creating too many dependent flags | State combinations grow rapidly | Manage dependencies and test by risk |
| Logging user IDs into metric labels | High cardinality and privacy risks | Use cohort/aggregate dimensions |
| No owner or review date | Flags live indefinitely | Enforce metadata and lifecycle policies |

## 15. Checklist before releasing with feature flags

### Design and governance

- [ ] Flag has a stable key, type, owner, and clear purpose.
- [ ] Defaults and fallbacks are defined for each environment.
- [ ] Targeting rules have clear precedence and deterministic results.
- [ ] Review/expiry date and cleanup plan are set.
- [ ] Production flag change permissions are restricted and audited.

### Engineering and security

- [ ] Both off and on code paths are tested.
- [ ] Backend authorization does not rely on client-side flags.
- [ ] No secrets or sensitive data are stored in flag metadata.
- [ ] Cache TTL and config propagation are clearly understood.
- [ ] Fallbacks exist when the flag provider loses connection.
- [ ] Flag changes are traceable by revision.

### Rollout and observability

- [ ] Appropriate internal or canary cohort is defined.
- [ ] Percentages, observation windows, and continue/hold/disable criteria are set.
- [ ] Metrics are segmented by version, variant, and cohort.
- [ ] Reliability, performance, and business outcomes are all monitored.
- [ ] Kill switch is tested and backed by a runbook.
- [ ] In-flight transactions are accounted for when disabling the feature.

### Post-release

- [ ] Feature is verified at 100% of the target audience.
- [ ] Release record logs config revision, timestamp, and approver.
- [ ] Temporary release flags are scheduled for removal.
- [ ] Obsolete code branches and unnecessary tests are cleaned up.
- [ ] Audit history is retained per retention policy.

## 16. Conclusion

Feature flags separate deploying code from delivering functionality to users. As a result, teams can ship artifacts to environments early, verify in production at small scope, expand gradually, and quickly turn off a functional branch during an incident. This approach works effectively when flags have safe defaults, stable targeting, clear owners, controlled change permissions, and metrics granular enough to evaluate each cohort.

Feature flags do not replace authorization, testing, data management, or deployment rollbacks. They are runtime release control tools. When managed across their full lifecycle—from creation, testing, and rollout to cleanup—feature flags enable more flexible releases while maintaining traceability and risk control.
