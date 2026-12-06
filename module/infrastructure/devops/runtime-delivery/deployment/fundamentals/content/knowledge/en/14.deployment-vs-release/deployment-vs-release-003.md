# Enabling by Percentage, Account, and Business Conditions

An application version can already be deployed to production without needing to be visible to all users right away. For instance, an engineering team may want to install the new version during off-peak hours, turn the feature on for internal staff first, then open it to a pilot group of customers, and finally make it broadly available. This approach separates the moment code is placed into the runtime environment from the moment users gain access to the functionality.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, this is the distinction between **deployment** and **release**. Deployment places artifacts and configuration into the target environment; release decides which capability is delivered, to whom, and under what conditions. Feature flags, targeting rules, and rollout mechanisms let teams release by percentage, by account, or by business conditions while observing impact before widening scope.

Separating these two moments reduces release risk, though it also introduces additional state to manage. A feature may exist in production code while remaining off; one set of accounts may be enabled while another is not yet permitted; a business condition may vary by data or order status. These decisions require clear ownership, explicit rules, auditing, and emergency shutoff mechanisms.

## 1. Distinguishing deployment and release

**Deployment** is the process of installing an artifact version or configuration onto a runtime environment. It can include creating or updating workloads, images, packages, manifests, environment variables, secret references, network routes, and supporting resources.

**Release** is the decision to deliver a capability or change to specific users, systems, or target groups. Release determines where a feature is enabled, for whom, at what percentage, and starting when.

For example, a team deploys version 2.8.0 of `checkout-service` across all of production. Code supporting a new payment method is present in the artifact, but the feature flag remains off. This is a completed deployment, whereas the new capability has not yet been released to customers. Once the flag is turned on for internal employees, the team begins a controlled release without redeploying the artifact.

| Aspect | Deployment | Release |
|---|---|---|
| Core question | Where have the code and configuration been installed? | Who gets to use the new change? |
| Target | Artifacts, workloads, infrastructure, and runtime config | Capabilities, users, accounts, or business flows |
| Mechanism | CI/CD, orchestrator, package manager, IaC | Feature flags, targeting rules, rollout policies |
| Outcome | Version running in the target environment | Feature delivered to the selected scope |
| Primary risks | Installation, startup, compatibility, and capacity errors | Behavioral bugs, business impact, mis-targeted audiences |
| Recovery | Roll back artifact or deployment config | Turn off flag, narrow targeting, or revert policy |

Deployment and release are related, but do not have to happen simultaneously. Teams can deploy many times before a release, or release a capability by updating a flag without redeploying code.

~~~mermaid
flowchart TD
    A[Build and test artifact] --> B[Deploy to production]
    B --> C[Health check and readiness]
    C --> D[New feature remains off]
    D --> E[Enable for internal group]
    E --> F[Rollout by percentage or account]
    F --> G[Monitor guardrails]
    G --> H{Results pass?}
    H -->|Yes| I[Expand release scope]
    H -->|No| J[Turn off flag or narrow scope]
    I --> K[Broad release]
~~~

## 2. Why separate deployment from release?

### Reduce blast radius

If a new feature is turned on for everyone immediately upon deployment, a logic bug can impact all traffic simultaneously. By decoupling release, teams can start with a small group, observe errors, and stop before impact spreads.

### Allow controlled verification in production

Some behaviors can only be verified against real dependencies, data, configuration, and traffic. Teams can deploy code first, then turn it on for employees or controlled test accounts to validate end-to-end flows.

### Align releases with business operations

A feature might need to be turned on when a contract takes effect, when an account becomes eligible, when inventory reaches a threshold, or within a specific time window. Conditional releases keep technical changes aligned with business policies.

### Reduce dependency on deployment schedules

If every feature toggle requires building and deploying, releases become slow and prone to deployment failures. Feature flags allow adjusting availability independently of the artifact lifecycle, provided flags are designed and managed safely.

### Support fast behavioral rollback

When a bug is discovered in a capability, teams can turn off the flag or shift targeting back to a safe group. This is typically faster than rolling back an entire artifact, especially when a release contains multiple unrelated changes.

Turning off a flag only restores behavior when old code remains compatible with newly created data, schemas, and state. Flags do not replace artifact rollbacks or data recovery plans for every class of failure.

## 3. Feature flags and common flag types

A **feature flag** is a control condition that lets an application choose behavior at runtime. Flags can be read from configuration, a flag management service, a database, or a policy system.

Common types of flags:

| Flag type | Purpose | Example |
|---|---|---|
| Release flag | Hide/enable new functionality during release | Enable new checkout flow |
| Experiment flag | Split cohorts to compare variants | Compare two checkout layouts |
| Operational flag | Adjust operational behavior | Disable heavy image processing under overload |
| Permission flag | Control permissions or entitlements | Allow only Pro accounts to use advanced APIs |
| Kill switch | Rapidly disable a risky capability | Stop sending notifications through a failing provider |

Do not reuse a single flag for multiple unrelated purposes. Release flags typically have a short lifecycle and must be removed once the feature stabilizes; permission flags can be a long-term part of the entitlement model; kill switches need reliable control paths and periodic testing.

### Flags should have a clear contract

Each flag should have:

- A unique name describing the purpose and affected capability.
- Technical owner and business owner where needed.
- A safe default value.
- Permitted environment scope and target groups.
- Data type and valid variants.
- Creation date, review date, and expected lifespan.
- Fallback rules when the flag service cannot be read.
- Conditions for disabling, rolling back, or removing the flag.
- Links to the release, ticket, or change decision.

Flag names should describe the capability or decision, such as `enable_new_checkout_flow`, rather than short-lived campaign names without meaning. Avoid leaving flags around when nobody knows what behavior they protect.

## 4. Percentage rollouts

Percentage rollouts open a feature to a slice of the audience rather than all users. Percentages can apply to requests, users, accounts, tenants, or devices. The allocation unit must be chosen based on business characteristics.

For example, a team can open a new feature to 1% of accounts, then 5%, 10%, 25%, 50%, and 100% if metrics stay within thresholds.

### Choosing the allocation unit

- **Per request:** each request can be selected independently. Suitable for some stateless tests, though the same user may see behavior change across requests.
- **Per user:** a single user is stably assigned to a group. Suitable for personal experiences and UI experiments.
- **Per account/tenant:** all users within the same business account receive the same behavior. Suitable for B2B products and features with organization-level settings.
- **Per device/session:** can fit client-side tests, though lifecycle and consistency must be managed.
- **Per region or cluster:** suitable for infrastructure or regional service rollouts.

For features affecting shared organizational data, targeting by account is usually safer than targeting individual users. If members of the same account see two different workflows, they may create incompatible data or encounter confusing experiences.

### Stable assignment

If each request randomizes independently, a user may see the new feature one moment and the old feature the next. For user/account rollouts, use stable assignment (sticky assignment).

A common approach is hashing a stable identifier together with the flag key and a salt:

~~~text
bucket = hash(flag_key + stable_subject_id + salt) mod 100
enabled = bucket < rollout_percentage
~~~

For example, a 10% rollout enables the feature for subjects with buckets from 0 to 9. The same subject under the same configuration receives a consistent result. When increasing the percentage from 10% to 25%, subjects already in the 10% group remain enabled while a portion of new subjects is added.

Choose an appropriate identifier; do not use email addresses or personal data directly as a public salt. Internal account IDs or protected subject IDs can be used. Changing the salt between rollout stages can unexpectedly shuffle assigned cohorts.

### Target percentage vs. actual traffic percentage

A 10% rollout does not guarantee that exactly 10% of requests or revenue will hit the new version. Actual ratios depend on subject selection, subject count, load distribution, and user behavior. One large account can generate more traffic than thousands of small accounts.

Monitor all of the following:

- Number of assigned subjects.
- Number of subjects actively using the feature.
- Request rate and traffic share.
- Error rate by cohort.
- Business metrics by group.
- Skew between the enabled group and the unenabled group.

## 5. Rollout by account, tenant, or customer group

In B2B systems, the account or tenant is usually the unit managing data, permissions, and contracts. Releasing by account lets teams open features to specific customers, control pilots, and avoid mixing behaviors among members of the same organization.

### Common account groups

- Internal employees and sandbox accounts.
- Design partners or co-development customers.
- Pilot customer groups that opted into testing.
- Accounts grouped by service plan or entitlement.
- Groups by region, industry, or size.
- All accounts once the release is accepted.

Do not scatter arbitrary lists of account IDs in source code. Targeting lists should be managed through a configuration system with permissions, auditing, and review dates.

### Verifying tenant boundaries

When evaluating flags, the application should derive tenant identity from an authenticated context. Do not trust a client-supplied tenant ID unless its permissions have been verified. Otherwise, users could modify requests to access features meant for another account.

Ensure:

- Tenant is derived from verified identity or trusted tokens.
- Flag evaluation occurs at the proper tenant boundary.
- Result caches are not inadvertently shared across tenants.
- Entitlement rules are checked server-side.
- Audits record targeting changes and the acting identity.
- A mechanism exists to immediately remove an account from a cohort if needed.

### Allowlists and blocklists

An **allowlist** explicitly specifies accounts or groups to enable. This suits small pilots. A **blocklist** explicitly specifies targets that must not be enabled even if other conditions pass. Blocklists can exclude accounts experiencing incidents or not yet ready.

Precedence must be defined. For example, a global kill switch should hold the highest shutoff priority; a security blocklist can override an allowlist; then account and percentage targeting rules apply. Conflicting rules must never be resolved in arbitrary order.

## 6. Releasing by business conditions

A feature can be enabled only when a subject satisfies business conditions. Conditions can depend on account status, contracts, quotas, region, inventory, payment method, or effective timestamps.

Examples:

- Only accounts that have signed a contract addendum use the new API.
- Only orders with total value below a threshold route through the new fee calculation flow.
- Only warehouses with synchronized inventory enable the stock reservation feature.
- Only accounts with the proper entitlement use analytics features.
- Only transactions in regions that completed regulatory compliance enable the payment method.

### Distinguishing targeting from authorization

Feature flags can decide whether a feature is visible or offered in a release. Authorization decides whether a principal has permission to perform an action. The two mechanisms are related but do not replace each other.

For example, a flag enabling report export for a pilot tenant does not mean every member of that tenant is permitted to download every report. The API must still verify role, resource ownership, and data access permissions server-side.

Do not use feature flags as the sole security layer. Client-side flags can only hide UI elements; they do not prevent users from calling APIs directly if the server fails to verify permissions.

### Business conditions must be clearly defined

A good rule specifies:

- Data fields used for evaluation.
- Data source and reliability.
- Evaluation timing: at login, page load, transaction creation, or step-by-step execution.
- How missing or stale data is handled.
- Precedence when multiple conditions apply simultaneously.
- Effective period and update mechanism.
- Business owner responsible for rule content.

If a condition depends on order status, decide whether the rule is evaluated once at order creation or continuously across the lifecycle. If conditions change between two steps, behavior may become inconsistent. For critical transactions, consider snapshotting release/eligibility decisions onto the transaction record to preserve auditability and explainability.

## 7. Combining percentage, account, and conditions

A targeting policy can combine multiple dimensions. For example:

1. Kill switch must allow the capability (not tripped).
2. Tenant must be in the permitted list.
3. Account must hold the entitlement.
4. Account must be in a supported region.
5. Subject is bucketed according to the percentage.
6. Transaction must satisfy business conditions at execution time.

Example logic:

~~~text
if global_kill_switch:
    disabled
else if tenant_id in blocked_tenants:
    disabled
else if tenant_id not in allowed_tenants:
    disabled
else if not has_entitlement(tenant_id, "new_checkout"):
    disabled
else if region not in supported_regions:
    disabled
else if bucket(tenant_id, flag_key) >= rollout_percentage:
    disabled
else if order_type not in eligible_order_types:
    disabled
else:
    enabled
~~~

This is illustrative pseudocode. Real systems must define precedence, data types, caching, and handling when a condition source is unavailable.

### Decision table

| Kill switch | Allowed tenant | Entitlement | Within percentage | Business condition | Result |
|---|---|---|---|---|---|
| On | Any | Any | Any | Any | Off |
| Off | No | Yes | Yes | Yes | Off |
| Off | Yes | No | Yes | Yes | Off |
| Off | Yes | Yes | No | Yes | Off |
| Off | Yes | Yes | Yes | No | Off |
| Off | Yes | Yes | Yes | Yes | On |

Decision tables help review edge cases and prevent rules from being interpreted differently across frontend, backend, and pipelines.

## 8. Precedence and behavior when flags cannot be read

Feature flags can be distributed from a config service or flag management system. Specify what happens when that service loses connection, caches go stale, or rules cannot be evaluated.

A reference precedence order:

1. Emergency kill switch.
2. Security or operational blocklist.
3. Mandatory authorization/entitlement conditions.
4. Approved pilot allowlist.
5. Account or regional targeting.
6. Rollout percentage.
7. Flag default value.

Actual precedence should match product policy. Crucially, emergency shutoff decisions and access controls must not be overridden by a broader rollout rule.

### Fail-closed and fail-open

- **Fail-closed:** if the flag cannot be evaluated, the new feature is turned off. Suitable for capabilities with high risk, data mutations, or strict control requirements.
- **Fail-open:** if the flag cannot be evaluated, the application continues with default behavior or legacy functionality. Suitable only when fallback behavior is proven safe and does not grant unauthorized permissions.

Do not apply a single fallback policy to every flag. Kill switches, permission flags, and release flags have different requirements. For permissions/entitlements, a flag service failure must never turn into broader access rights.

### Caching and update latency

Applications can cache flags to avoid calling remote services on every request. Define TTL, update delivery mechanism, maximum time for a kill switch to take effect, and behavior when the cache becomes too stale.

For kill switches, propagation time is part of operational requirements. If shutoff must happen within seconds, polling every few minutes is insufficient. Push notifications, streaming updates, or a control plane with an emergency path can be used, while still testing behavior when connectivity is interrupted.

## 9. Distinguishing rollout from A/B experiment

Rollouts and experiments can both use feature flags, but their objectives differ.

**Rollout** expands the usage scope of a chosen version or capability. The primary goal is reducing risk, verifying stability, and gradually reaching all intended audiences.

**A/B experiment** splits audiences into variants to measure causal impact or compare effectiveness. It requires a control group design, primary metric, observation period, sample size, and appropriate statistical analysis.

| Criterion | Rollout | A/B experiment |
|---|---|---|
| Goal | Safe release | Compare variants |
| Groups | Cohort expanded in stages | Deliberately assigned treatment and control |
| Duration | Until release is accepted | Per experiment design |
| Decision | Expand, hold, narrow, or roll back | Select variant based on results and guardrails |
| Metrics | Health, errors, latency, business guardrails | Primary metric, guardrails, and statistical analysis |

Do not call every 10% rollout an A/B test. Without a control group and proper measurement design, data only shows how the new version performs for a small group—it does not prove it is better.

## 10. Guardrails and rollout expansion criteria

Every rollout stage needs criteria to advance or stop. Criteria should combine technical and business signals.

### Technical guardrails

- Error rate and timeouts by release/cohort.
- p95/p99 latency.
- CPU, memory, throttling, and restarts.
- Database connection wait time and query latency.
- Queue lag, retries, and dead-letter queues.
- Cache hit ratio and dependency errors.
- Saturation and remaining capacity.

### Business guardrails

- Transaction completion rate.
- Payment success rate.
- Order cancellation or failure rate.
- Support ticket or complaint rate.
- Duplicate, missing, or corrupt data rate.
- User completion rate on the new flow.

### Observation window

Do not expand after just a few successful requests. The observation window must be long enough to cover representative traffic, peak hours, or key business cycles. Daily or weekly batch jobs require longer evaluation windows than interactive endpoints.

Thresholds must be defined in advance, for example:

- Continue if error rate does not increase significantly over baseline and SLOs remain met.
- Stop if there are signs of data loss, permission violations, or irreversible side effects.
- Narrow or disable if latency, errors, or business conversion cross thresholds.
- Do not raise percentages when sample size is too small to evaluate.

Specific thresholds depend on the service and SLO; do not copy a single generic number across all products.

## 11. Phased rollout workflow

A reference roadmap:

| Stage | Target audience | Objective | Promotion criteria |
|---|---|---|---|
| 0. Dark deploy | Enabled for no one | Verify artifact deployed and flag defaults to off | Health and smoke tests pass |
| 1. Internal | Internal employees | Test real flows at small scope | No severe bugs |
| 2. Pilot accounts | Selected accounts | Verify with customers who opted in | Guardrails pass over sufficient window |
| 3. Small percentage | 1–5% of eligible subjects | Evaluate behavior under real traffic | Errors, latency, and business metrics pass |
| 4. Progressive expansion | 10%, 25%, 50%... | Expand in increments | Each step meets criteria |
| 5. General availability | 100% of eligible targets | Broad release | SLOs and operations stable |
| 6. Cleanup | Post-release | Remove temporary flags and old code | Flag-based rollback no longer needed |

Percentages are illustrative. A service with a few large tenants may need per-tenant pilots instead of 1% of accounts; a high-traffic API can use traffic percentages while keeping user/account assignment sticky if consistency is needed.

~~~mermaid
flowchart LR
    A[Dark deploy] --> B[Internal]
    B --> C[Pilot accounts]
    C --> D[Small cohort]
    D --> E[Progressive rollout]
    E --> F[General availability]
    F --> G[Remove temporary flag]
    D -->|Guardrail fail| H[Pause / Disable]
    E -->|Guardrail fail| H
    C -->|Critical issue| H
~~~

## 12. Designing kill switches and release rollbacks

A kill switch is a mechanism to quickly shut off a capability when errors or risks are detected. It must be designed as an independent operational control with restricted access and reliable update delivery.

A good kill switch needs:

- A safe default value.
- Server-side checking for impactful actions.
- Separate activation permissions and full auditing.
- Defined propagation time.
- Independence from the failing feature itself.
- A dashboard showing flag state across instances.
- Post-shutoff verification instructions.
- Drills to confirm the operation works.

### Is turning off the flag enough?

Turning off a flag works when new code remains deployed but execution can revert to the old code path. If the release changed the schema in a way old code cannot read, or produced irreversible side effects, a data recovery plan or forward fix is needed.

Coordination may require:

1. Turning off the capability to stop creating further impact.
2. Stopping or throttling traffic to affected endpoints.
3. Inspecting running messages/jobs and handling in-flight work.
4. Restoring data state if a safe procedure exists.
5. Rolling back the artifact when necessary.
6. Verifying legacy behavior and business metrics.
7. Documenting root cause and updating flag policies.

## 13. Data safety and cross-version compatibility

During a rollout, the same database can be accessed by both old and new versions. Feature flags only control code paths; they do not automatically make schemas compatible.

Apply the Expand–Migrate–Contract pattern:

- **Expand:** add new structures while old code still functions.
- **Migrate:** deploy code able to read/write both old and new structures, backfill data, and transition gradually.
- **Contract:** remove old structures only after rollout completes, the rollback window ends, and no old consumers remain.

When enabling flags per account, new data may be created for only a subset of tenants. When turning off the flag, decide whether created data is retained, converted, or hidden. Never assume hiding a UI deletes data or reverses transactions.

### Events and messages

New producers may emit events that old consumers do not yet understand. Keep schemas compatible during transition, use versioned topics if necessary, and monitor message backlogs. Producer and consumer flags must be coordinated so one side does not enable before the other supports it.

### Idempotency and side effects

During percentage rollouts, the same subject may retry or hit different instances. Operations creating transactions, sending notifications, or mutating data require idempotency. Do not use flag assignment as a substitute for transaction control or deduplication.

## 14. Security, privacy, and auditing

Targeting often relies on user, tenant, region, subscription, or business state attributes. These attributes can be sensitive or personally identifiable.

Requirements:

- Use only attributes strictly necessary for targeting decisions.
- Prefer internal IDs or categorical attributes over direct PII.
- Restrict permission to view and edit rules.
- Encrypt and protect targeting data per system policy.
- Do not log tokens, emails, payment info, or sensitive payloads in flag evaluation logs.
- Audit who modifies percentages, allowlists, rules, and kill switches.
- Require review for wide-reaching targeting changes.
- Periodically clean up unneeded cohorts and data.

A targeting change can impact customer entitlements or terms of service. Rules tied to pricing, billing, entitlements, or contractual terms must have business owners and proper approval workflows.

## 15. Operating flag services and evaluation performance

If an application calls a remote flag service on every request, the flag service becomes a dependency on the critical path. When the flag service slows down or fails, application latency and availability suffer.

Design patterns:

- Load a configuration snapshot at startup.
- Use an SDK or local evaluator to evaluate rules in-process.
- Cache flags and targeting data with appropriate TTLs.
- Use push/streaming to deliver updates quickly.
- Set timeouts and retry limits.
- Define per-flag fallbacks.
- Monitor evaluation latency, cache age, and active rule versions.

Flag evaluation should be deterministic within a request context. If the same transaction calls the evaluator multiple times and receives different results because a flag just changed, the workflow can become inconsistent. For critical transactions, evaluate once at the start of the flow and attach the decision/version to the transaction context.

## 16. Managing flag lifecycle and avoiding technical debt

Feature flags add logic branches. Without cleanup, the codebase accumulates old conditions, multiplying paths to test and obscuring behavior.

Each flag needs a lifecycle:

1. **Proposed:** has goal, owner, and rollout plan.
2. **Created:** defined with safe default and initial rules.
3. **Deployed dark:** code is in production, but capability is off.
4. **Rolling out:** enabled for cohorts under policy.
5. **Generally available:** feature broadly released.
6. **Cleanup:** remove temporary flags, old code branches, and unneeded rules.
7. **Archived:** retain audits and history per requirements.

Not every flag must be deleted. Permission/entitlement or operational flags can be long-term configuration. Still, they need owners, documentation, and periodic review.

### Flag debt

Signs of flag debt:

- Flags permanently on or permanently off that remain in code.
- Nobody knows the owner.
- Nested flags controlling the same capability.
- Missing tests for on/off states.
- Old targeting rules still listing accounts that ended trials.
- One flag used simultaneously for release, permissions, and experiments.
- Unknown which flag version is active on each instance.

Once a release stabilizes, consolidate code paths, remove old branches, and delete temporary flags in a tested change. Do not remove a flag simply because the percentage is 100%; verify that flag-based rollback is no longer needed and all instances have received the new configuration.

## 17. Practical example: releasing a new payment method

Suppose `checkout-service` adds a Pay-by-Bank payment method. Artifact version 2.8.0 contains the new code, but the feature is protected by the `checkout.pay_by_bank` flag.

**Deployment:** the pipeline builds the artifact, runs tests and scans, then deploys 2.8.0 to production. The flag defaults to off, so users remain on existing payment methods. Health checks and smoke tests confirm the new version runs stably.

**Internal release:** enable the flag for employee sandbox accounts. The team tests intent creation, authentication, callbacks, and transaction states. Operations use the sandbox provider with no real funds moved.

**Account pilot:** enable for three opted-in customer accounts. Rules check tenant ID, entitlement, supported region, and order type. All members of a tenant receive the same state to prevent divergent payment workflows within one organization.

**Percentage rollout:** after pilot criteria pass, the team opens to 5% of eligible tenants using sticky assignment. Dashboards compare error rate, payment success, latency, and cancellation rate between the enabled cohort and baseline.

**Business conditions:** allow Pay-by-Bank only on orders whose currency and region are supported by the provider. If eligibility data cannot be read, the system keeps the old method and hides the new option.

**Expansion:** raise percentage to 20%, 50%, then 100% after each observation window. If payment failures exceed thresholds, the kill switch turns off the flag and checkout reverts to the old flow. The team keeps the new artifact deployed to investigate as long as the old code path behaves safely.

**Cleanup:** once the release stabilizes and the rollback window ends, the team removes the temporary flag or converts the rule into a long-term entitlement if needed by the product. Obsolete code and experiment dashboards are cleaned up as scheduled.

This example shows that deployment only installs new capability into production. Release decides which group gets to use it, while business policies still verify eligibility at transaction time.

## 18. Common mistakes

- **Enabling the feature for everyone immediately after deploy:** skips small-scope verification.
- **Allocating per request when per-user stability is needed:** a single user sees behavior change constantly.
- **Using user ID for tenant-scoped state:** members of the same organization can create data under two different flows.
- **Trusting client-supplied tenant IDs:** can let users target another tenant.
- **Using flags instead of authorization:** APIs can still be called directly even when UI elements are hidden.
- **Undefined precedence:** allowlists, blocklists, percentages, and kill switches conflict.
- **No fallback when flag service fails:** release-control dependency disrupts all requests.
- **Caching flags for too long:** kill switches fail to take effect in time.
- **No guardrails:** increasing rollout despite worsening error rates or business metrics.
- **Calling a rollout an A/B test:** drawing efficacy conclusions without proper control-group design.
- **Incompatible schemas and messages:** turning off a flag still leaves the old version unable to handle new data.
- **Not cleaning up flags:** codebase accumulates hard-to-test logic branches and states.
- **No targeting audits:** impossible to trace who opened a feature to which customers.

## 19. Checklist for separating deployment and release

### Before deployment

- [ ] Artifact contains the new capability, and the flag has a safe default.
- [ ] Old code path continues working during the transition period.
- [ ] Schemas, events, and APIs are compatible with running versions.
- [ ] Health checks, smoke tests, and release-level telemetry are in place.
- [ ] An artifact rollback plan exists if flags are insufficient to recover.

### Before enabling release

- [ ] Flag has a clear name, description, owner, and review deadline.
- [ ] Targeting unit is chosen properly: request, user, account, or tenant.
- [ ] Precedence is defined for kill switch, blocklist, allowlist, and rollout percentage.
- [ ] Tenant identity and entitlements are verified server-side.
- [ ] Business conditions have clear data sources and evaluation timing.
- [ ] Safe fallbacks exist when the flag service or targeting data fails.
- [ ] Technical and business guardrails plus observation windows are set.

### During rollout

- [ ] Start with an appropriate internal or pilot cohort.
- [ ] Sticky assignment is enabled if a consistent experience is needed.
- [ ] Monitor subject counts, traffic share, and cohort metrics.
- [ ] Advance percentages only when gates pass.
- [ ] Kill switch is tested and has an assigned owner.
- [ ] Every targeting change is audited.

### Post-release

- [ ] Confirm the feature reached the intended audience.
- [ ] Monitor errors, latency, and business metrics after expansion.
- [ ] Preserve data compatibility during the rollback window.
- [ ] Remove temporary flags and old code branches when no longer needed.
- [ ] Archive release decisions, rule versions, and observation results.

## Conclusion

Separating deployment from release allows artifacts to be shipped to production first, followed by deciding when and at what scope to deliver functionality. Percentage rollouts expand exposure gradually; account or tenant targeting keeps organizational experiences consistent; business conditions ensure features appear only when subjects and transactions are eligible.

To keep this mechanism safe, choose the right allocation unit, maintain sticky assignment when needed, define precedence and fallbacks, verify authorization server-side, monitor guardrails, and maintain a reliable kill switch. Feature flags also require owners and a cleanup lifecycle. When deployment, release, and data are managed independently yet coordinated through the pipeline, teams can release changes step by step, shrink blast radius, and exercise finer control over user impact.
