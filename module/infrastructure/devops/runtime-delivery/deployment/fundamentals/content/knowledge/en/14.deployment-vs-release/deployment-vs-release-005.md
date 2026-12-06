# Feature Flag Interaction Across Multiple Running Versions

## 1. Why feature flags must be designed for multiple versions

A feature flag (or feature toggle) lets an application decide at runtime whether to enable or disable a functional branch. This allows teams to deploy source code to an environment first, then release functionality to users by group, percentage, or specific conditions. This approach separates software deployment from delivering changes to users (release).

During a rolling deployment, old and new versions typically coexist for a period of time. One request may hit an old replica, while the next hits a new replica; background workers, schedulers, and message consumers may also be updated at different times. If running versions do not understand the same flag state or are incompatible with data controlled by the flag, users can experience inconsistent behavior.

For example, version 3.8 of `checkout-service` lacks the new checkout screen, whereas version 3.9 contains code for the new payment flow protected by the `checkout_v2` flag. During rollout, several 3.8 and 3.9 replicas serve traffic concurrently. If the flag is turned on as soon as the first 3.9 replica is ready, requests routed to 3.8 replicas may not understand the new state or fail to return the contract expected by clients. Teams must wait until compatible versions are in place, verify dependencies, and define clear flag-activation conditions.

A solid feature flag design in a multi-version environment ensures:

- Every version still receiving traffic handles all possible flag states safely.
- Flags have unambiguous data types, default values, and semantics.
- Configuration changes are distributed in a controlled, observable manner.
- Targeted user groups remain stable as requests traverse multiple replicas.
- When the flag system fails, the application follows defined fallback behavior.
- Toggling and modifying flags can be audited, permission-restricted, and reverted.
- Temporary flags are removed after functionality has stably launched.

Feature flags do not automatically make two versions compatible. They only control behavioral branches inside deployed code. APIs, database schemas, message formats, and data still must be designed so coexisting versions run safely.

## 2. Components of a feature flag system

A feature flag system typically consists of the following components:

| Component | Role |
|---|---|
| Flag definition | Declares key, type, default value, variants, and description |
| Flag management/control plane | UI or API to create, edit, enable, disable, and target |
| Configuration store | Persists configurations, config versions, and change history |
| SDK/evaluator | Reads configurations and evaluates flags inside the application |
| Distribution mechanism | Pushes or synchronizes configurations to instances |
| Targeting context | Non-sensitive attributes used to select users, tenants, or groups |
| Audit and observability | Records who changed flags, which config is applied, and operational outcomes |

Typically, the control plane manages definitions and policies; the data plane evaluates flags along the request processing path. SDKs may receive configs periodically, via streaming, or via webhooks, then evaluate flags locally to avoid network calls to the management service on every request.

### Local vs. remote flag evaluation

**Local evaluation** downloads configuration into the process and computes results directly inside the application. This lowers latency and avoids calling the flag service on each request. In return, replicas may receive configs at slightly different times; freshness and sync status must be monitored.

**Remote evaluation** sends context to the flag service to obtain a result. This centralizes policy logic but introduces a network dependency, added latency, and a failure point in the request path. Timeouts, caching, fallbacks, and limits on outbound context data are needed.

Some platforms combine both approaches: SDKs receive configs via stream or polling while evaluating locally; or remote evaluation is reserved for targeting requiring centralized data. Either way, clearly define when a flag change is considered effective across the entire fleet.

### Flag definitions need a contract

Each flag should have at minimum:

- A unique, stable key that is never reused for a different meaning.
- Data type: boolean, string, number, or schema-validated variant structure.
- Default value and behavior when configuration cannot be read.
- Description of the functionality or risk controlled by the flag.
- Responsible owner and groups authorized to modify it.
- Applicable environments, targeting conditions, and rollout percentage.
- Configuration version, modification timestamp, and audit history.
- Review date or expiration date if the flag is temporary.

Simple boolean flags suit turning a feature on or off. Multi-variant flags can select UI layouts, algorithms, or configuration levels. Validate value types and schemas so older versions do not misread or silently ignore unsupported variants.

## 3. Flag classification and risk levels

Not every flag has the same purpose or failure-handling strategy.

| Flag type | Purpose | Priority behavior |
|---|---|---|
| Release flag | Roll out functionality by group | Default to off until conditions are met |
| Operational kill switch | Quickly shut off a feature causing overload or errors | Safe shutoff path, rapid updates |
| Experiment flag | Split cohorts to compare experiences or outcomes | Stable bucketing and exposure tracking |
| Permission/entitlement flag | Control access or service tiers | Do not use as a substitute for authorization systems |
| Configuration flag | Select operational parameters or strategies | Validate types, value ranges, and version compatibility |

Release flags are usually enabled gradually after code has been deployed. Kill switches must operate reliably in emergencies, such as disabling a new processing path overloading the database. Experiment flags must keep users in the same cohort throughout the test to avoid noisy data.

Flags are not security mechanisms. Hiding a UI button with a flag does not stop users from calling the API directly. Data access permissions and sensitive operations must still be enforced on the backend via authentication and authorization. For entitlements, flags can assist UI rendering or feature orchestration, but must not be the sole authority if access policy demands independent checks.

### Assessing risk by flag type

For a flag governing a non-critical feature, fallback can simply disable the feature. For a flag governing data write paths or payments, fallback must be designed around business correctness. Defaulting to `false` is not always safe: a flag might choose between two algorithms where both need to stay active, or `true` might be the safe state in a specific context.

Document the default state per flag and test behavior when the SDK cannot connect, configuration is unloaded, keys are missing, or values are invalid.

## 4. Flag compatibility between old and new versions

When multiple versions run simultaneously, each version may understand a different set of flags and variants. Build a compatibility matrix before changing flag states.

Example:

| Version | `checkout_v2 = false` | `checkout_v2 = true` | Requirement |
|---|---|---|---|
| 3.8 | Uses legacy checkout | Unsupported | Do not enable flag while 3.8 receives traffic |
| 3.9 | Uses legacy checkout | Uses new checkout | Supports both states |
| 4.0 | May retain compatibility or only have new flow | Uses new checkout | Remove legacy flow only after rollback window expires |

The matrix helps answer which versions understand a flag, which states are safe, which flags can be enabled at each stage, and which versions must be drained from routing before flipping states.

### Backward compatibility principles

A new version should generally understand both the current flag state and the default state. During a rolling upgrade, old versions may not know a new key exists. Therefore, do not enable a new flag until all versions capable of receiving traffic support that behavior, unless routing or version-aware targeting guarantees requests never reach older versions.

Never change the data type of an active key. If a boolean flag is changed to an object or string, older SDKs may reject the value or misinterpret it. Create a new key, migrate consumers sequentially, and retire the old key after all versions have transitioned.

Never reuse a deleted key for a different feature. Old caches, logs, dashboards, or outdated SDKs might still hold values for the old key; reusing it can cause applications to pick up the wrong configuration.

### Unknown flags and unknown variants

If a version encounters an unrecognized key or variant, behavior must be deterministic. It can use a safe default, reject the unsupported variant, or log an incompatibility state. Never fall back arbitrarily based on enum ordering or implicit type coercion.

For JSON or object structures, include a schema version and rules to safely ignore unknown fields. If a new field changes required semantics, create a new contract version and maintain compatibility during transition.

## 5. Sequence for deploying code and enabling flags

A safe sequence typically divides into stages:

1. **Create flag in a safe default state:** define key, type, owner, default, and targeting; do not expose functionality to users yet.
2. **Deploy code supporting both branches:** the new version must handle both off and on states while preserving contracts with older versions.
3. **Roll out the new version:** deploy in batches, verifying startup, readiness, and errors at each batch.
4. **Confirm fleet compatibility:** verify running replicas, workers, schedulers, and consumers support the expected key and states.
5. **Enable for internal group or canary:** expose the feature to a small group; monitor metrics and feedback.
6. **Expand targeting:** raise percentages or user groups according to predefined checkpoints.
7. **Full release:** only after metrics pass requirements and a shutoff plan is ready.
8. **Remove the old branch:** once the rollback window ends and data is compatible, remove legacy code, the flag, and obsolete targeting config.

~~~mermaid
flowchart TD
    A[Create flag with safe default] --> B[Deploy code supporting on/off]
    B --> C[Roll out in batches]
    C --> D{All consumers compatible?}
    D -->|Not yet| E[Keep flag in default state]
    E --> C
    D -->|Yes| F[Enable for internal group or canary]
    F --> G[Monitor errors, latency, and business metrics]
    G --> H{Criteria met?}
    H -->|No| I[Turn off flag or halt expansion]
    H -->|Yes| J[Expand release percentage]
    J --> K[Complete release]
    K --> L[Rollback window ends]
    L --> M[Remove old branch and flag]
~~~

The key insight is that flag state and application version are two independent dimensions of change. Code can be deployed without releasing the feature; functionality can also be turned off via the flag without rolling back the artifact as long as legacy code remains in the current deployment.

## 6. Coordinating flags while old and new versions serve concurrently

There are three common strategies to avoid enabling flags on unsupported versions.

### Wait for all consumers to be compatible

The simplest approach is enabling the flag only after all replicas, workers, and consumers in scope have upgraded. Remember to check scheduled jobs, low-activity processes, standby regions, and workers outside the primary deployment.

This is easiest to control when a flag affects shared behavior or data contracts. Rely on evidence from inventory, deployment status, or version metrics rather than merely assuming a rollout pipeline succeeded.

### Target by application version

The flag service can receive application version or capability metadata in the evaluation context. Policies can enable the flag only for versions 3.9 and above. This helps when a fleet spans multiple versions and gradual activation is needed.

However, version targeting must be engineered carefully. Verify the binary version, actual capability, and whether workers share the same capability. A version string alone may not reflect feature capability if builds differ or include backports. Prefer sending explicit capability identifiers, such as `supports_checkout_v2=true`, instead of relying solely on version string comparisons.

### Split routing by capability

Some systems route requests exclusively to backends supporting a given capability. For example, a new endpoint routes only to a pool of new replicas; the old endpoint continues serving unmigrated clients. This requires service discovery, gateways, and health checks to be capability-aware while preventing sessions or callbacks from hitting the wrong pool.

Never assume that because a user's previous request reached the new version, the next request will also land there. Load balancers may pick a different replica unless sticky sessions or capability-based routing are explicitly configured.

## 7. Configuration distribution and consistency across replicas

With local evaluation, replicas may receive flag configurations at different times. During seconds or minutes of transition, one replica may evaluate a flag as `false` while another evaluates `true`, causing divergent behavior across requests.

Determine acceptable consistency levels:

- **Eventual consistency:** configurations propagate gradually; suitable for release flags that do not require instantaneous cutovers.
- **Bounded staleness:** allows lag up to a defined maximum duration; SDKs should expose timestamps or config age.
- **Strong coordination:** applied only when all consumers acknowledge the same revision or a coordination mechanism guarantees synchronized switching.

Most feature flags do not require system-wide strong consistency, though operations such as switching data write formats or entering maintenance mode may require tighter coordination. Never use an eventually consistent flag to guard a change requiring atomicity unless the system enforces it.

### Revisions and configuration snapshots

Each update should carry a configuration revision or version. SDKs can report their active revision; dashboards show which replicas received the new config and which are stale.

Updating multiple interrelated flags should be published as a consistent snapshot when flags depend on each other. Toggling them individually can expose replicas to invalid intermediate states. Bundle related changes into a single revision or use a composite flag with a clear schema.

### Push, polling, and caching

Push/streaming mechanisms deliver configs faster, though they must handle reconnects, missed events, and update ordering. Polling is simpler, but introduces delay and periodic load. Regardless of mechanism, SDKs should perform a full resync after reconnects and detect skipped revisions.

Caches need TTLs and staleness policies. For standard release flags, last-known-good values can continue within a bounded window. For safety flags or kill switches, prioritize rapid updates and alert when replicas fail to receive new states.

Avoid calling the flag management service on every request unnecessarily. A control-plane outage should never become a full application outage simply because SDKs fail to refresh config.

## 8. Sticky targeting and stable user bucketing

In percentage rollouts, users must be bucketed stably. If each request draws a new random number, the same user may see the feature enabled on one request and disabled on the next, causing inconsistent UX and invalidating experiment results.

A common method hashes a stable identifier with the flag key and salt:

\[
bucket = hash(subject\_id, flag\_key, salt) \bmod 100
\]

The bucket is then compared against the rollout percentage. For instance, enabling buckets 0 through 9 covers roughly 10% of subjects. When increasing from 10% to 20%, the initial 10% group stays inside the cohort as long as the algorithm and salt remain unchanged.

The identifier can be an account ID, tenant ID, or user ID depending on the goal. Choose the right bucketing unit: if a feature affects an entire organization, use tenant ID so all users in that tenant share the same state. Avoid using sensitive personal data as hash input unnecessarily; follow privacy policies and restrict context sent externally.

### Sticky targeting is not session affinity

Sticky targeting keeps a flag evaluation consistent for a subject across evaluations. Session affinity pins a client's requests to the same replica. These are distinct mechanisms. Sticky targeting works across multiple replicas as long as every replica shares the same configuration, algorithm, and context.

Ensure the salt, hash algorithm, and subject key remain stable across application versions. If a release changes the bucketing algorithm or swaps the key, cohorts get reshuffled. In experiments, this breaks data continuity and skews analysis.

### Targeting by environment and internal groups

Separate development, staging, and production environments. Enabling a flag in staging must not automatically enable it in production. Internal groups or test accounts should be explicitly defined, bounded, and audited. Avoid placing long personal email lists in configs when managed groups or attributes can be used.

## 9. Default values and behavior when the flag service fails

Applications must know how to handle situations where:

- The flag service is unreachable.
- The SDK has not completed its initial config load.
- A key has not been created or was deleted.
- Returned values have the wrong type or an unrecognized variant.
- Configuration is too stale.
- Context lacks attributes required for targeting.
- Connectivity drops mid-update.

Define a fallback policy per flag. Example:

| Situation | Release flag | Kill switch | Data-operation flag |
|---|---|---|---|
| No initial config yet | Use safe default, typically keeping new feature off | Use defined protective state | Block operation if safe state cannot be confirmed |
| Connection lost after loading config | Last-known-good within age limit | Prefer override mechanism or safe local state | Do not use config stale beyond limit |
| Unknown key/variant | Use compatible default | Choose risk-minimizing behavior per design | Return controlled error or skip write |
| Mistyped config | Reject value, log error, and use default | Never silently ignore protective state | Halt step depending on malformed config |

There is no blanket rule to always fail-open or always fail-closed. For recommendations, failing closed may just hide recommendations. For payments, an ambiguous state may require rejecting the transaction. For a kill switch guarding a risky feature, failing to fetch new config could leave an instance in the old state; design an appropriate emergency control path.

Distinguish flag defaults in the provider from defaults in code. If code defaults to `false` while the SDK returns a last-known-good `true`, the application may still enable the feature. Test behavior across disconnects, cold starts, and stale configs.

## 10. Kill switches and emergency controls

A kill switch is a flag enabling rapid shutoff of a risky feature or processing path—for example, stopping a new algorithm overloading the database, disabling a failing external integration, or switching the system to read-only mode.

A kill switch requires:

- A clear name and target, separate from unrelated release flags.
- Defined behavior when toggled and when config cannot be read.
- Change permissions restricted to on-call personnel or operations teams.
- Audit logs recording reason, timestamp, and actor.
- Fast distribution and signals confirming each replica received it.
- Dashboards displaying actual fleet state.
- Runbooks to verify impact and recover.

Never assume clicking "disable" means all replicas stopped the feature. With local evaluation, know propagation delays and which replicas still hold older revisions. During an incident, teams may need to pause traffic, scale back to a safe version, or apply supplementary routing until flag states converge.

Kill switches also do not replace rollbacks. If the new version wrote data in a format older versions cannot read, turning off the flag will not restore data. If a bug exists in startup code before flags are evaluated, a kill switch cannot save the crashing process.

## 11. Flags and API, database, and message compatibility

Flags usually alter runtime behavior, yet they can indirectly shift contracts or data. Inspect the entire pipeline.

### API

When new functionality adds fields or alters response shapes, old and new clients and servers may coexist. Prefer additive changes: add optional fields, retain old fields during transition, and avoid changing the semantics of existing fields.

If a flag enables a new response for some users, check whether gateways, caches, and clients understand that variation. Cache keys may need to include cohort or variant to avoid serving one group's response to another.

### Database schemas and data writes

Do not use flags to assume a schema is ready. Apply expand-and-contract:

1. Add new schema elements compatibly with older versions.
2. Deploy code capable of reading both old and new formats while still writing the old format.
3. Enable the flag for a cohort to begin writing or reading the new format.
4. Monitor data integrity, errors, and synchronization.
5. Migrate all consumers and jobs to the new format.
6. Remove legacy columns or compatibility paths only after the rollback window closes.

If older versions are still running while a new version starts writing incompatible data, subsequent requests routed to older versions may fail. Check read paths, write paths, workers, reports, and recovery jobs.

### Messages and events

New producers may publish events containing new fields or semantics while old consumers are still running. Flags controlling new event emission must ensure old consumers safely ignore optional fields or have already been upgraded. If an event introduces new business semantics, version the schema or use a distinct event type and test compatibility.

Do not turn on a new event-producing flag merely because new API replicas are ready. Verify all consumer groups, retry queues, dead-letter queues, and replay jobs that could encounter the new event.

## 12. Testing flag and version combinations

With multiple flags, combinations expand rapidly. For \(n\) boolean flags, the theoretical number of states is:

\[
2^n
\]

With 8 flags, there are already 256 combinations. Adding multiple application versions and targeting cohorts makes exhaustive testing impractical.

Prioritize high-risk combinations:

- Every flag in its default state and enabled state.
- Interdependent flags.
- Old versions running with new configuration.
- New versions running with old or stale configuration.
- Unknown keys/variants and mismatched types.
- Flag service disconnects during cold start and steady state.
- Kill switch activated mid-rollout.
- Config changing between two requests in the same workflow.
- Old and new producers/consumers reading/writing messages concurrently.
- Caching and sticky targeting across multiple replicas.

Pairwise testing can cover important state pairs alongside contract and integration tests for high-risk flows. For flags governing data or payments, test explicit business combinations rather than relying solely on pairwise coverage.

### Pre-activation checks

Before expanding rollout percentages, verify:

- All replicas and workers receiving traffic support the flag.
- Config revision has propagated to target instances.
- Targeting context contains required attributes without identifier mistakes.
- Metrics distinguish version, variant, and cohort.
- Flag shutoff and fleet convergence have been verified.
- API, database, and event contracts are compatible.
- Background jobs and low-frequency consumers have been checked.

## 13. Observing release outcomes by version and variant

Watching only the flag enablement percentage is insufficient to know if a release is safe. Correlate flag states with application versions and business outcomes.

Signals to collect:

- Flag evaluation counts by key, variant, application version, and environment.
- Configuration revision and config age per instance.
- Number of replicas or workers that have not received the new revision.
- Request rate, error rate, and latency by version/variant.
- Business outcomes: checkout success, payment completion, order creation, or task completion.
- Dependency load: database connections, query latency, cache misses, broker lag, and API quotas.
- Fallback counts, unknown flags, type mismatches, and SDK errors.
- Toggle timestamps, actor, reason, and revision.

Never include user IDs, emails, tokens, or personal data in metric labels. High cardinality can overwhelm metric systems. Use cohort IDs, tenant tiers, or controlled attributes when analysis is needed.

### Exposure vs. evaluation

Evaluation is the SDK computing a flag's value. Exposure is when the user or subject actually encounters the experience determined by the flag. In experiments, logging only evaluation can skew the denominator if a user has the flag evaluated but never reaches the feature. Log exposure at the appropriate point in the user journey and keep cohort identifiers stable.

### Isolating bugs by version

If a bug appears only in the new version, you need to know which flag values were evaluated and which config revision was used. If the same variant shows different error rates between versions 3.9 and 4.0, a compatibility bug or code-path difference may exist. Dashboards should support slicing by version, variant, and dependencies without logging sensitive values.

## 14. Access control and governance for flag changes

Changing a flag in production can affect all users without deploying a new binary. Govern it like any production change.

Recommended controls:

- RBAC by environment and owning team.
- Separation of permissions to create flags, edit targeting, and perform broad high-risk activations.
- Approvals or two-person confirmation for kill switches, data flags, and payment-impacting flags.
- Immutable audit logs capturing actor, timestamp, old value, new value, and reason.
- Guardrails limiting changes by tenant, percentage, and timing.
- Emergency procedures with clear accountability and post-incident review.
- Protection for API keys and flag management service access.

Targeting rules may reference tenants, regions, service plans, or user segments. Restrict data passed in context, govern read access, and avoid storing unnecessary PII. Never use flags to replace authorization, data controls, or protection of sensitive APIs.

## 15. Feature flag lifecycle and retirement

Temporary flags are often forgotten after release. Over time, code accumulates stale branches, inflating test combinations and making actual behavior hard for operators to understand.

Every flag needs an owner, purpose, creation date, and review date. Once a feature stabilizes:

1. Confirm rollback to the legacy branch is no longer required.
2. Select the final behavior to retain.
3. Update code to remove unused branches.
4. Deploy and verify the simplified code.
5. Remove flag definitions, targeting rules, dashboards, or temporary alerts.
6. Confirm no consumers or jobs still reference the key.
7. Retain audit logs and update documentation.

Never delete a flag before all running versions stop referencing it. Old SDKs or workers might still look up the key to evaluate behavior. For long-lived operational flags, classify them explicitly as permanent operational controls with owners and periodic reviews; do not let temporary flags silently become permanent configuration.

### Flag debt

Flag debt arises when flags lose owners, pass expiration dates, or guard obsolete branches. Track debt with periodic inventories: unused flags, flags permanently on/off, overlapping targeting rules, and flags unsupported by current versions. CI can warn when flags expire or when keys are deleted while code still references them.

## 16. Example: releasing a new checkout while two versions run concurrently

A checkout system runs 12 replicas of version 3.8.0. The team develops version 3.9.0 with a new payment flow guarded by the `checkout_v2` flag. Both versions can coexist during a rolling deployment.

Suggested sequence:

| Stage | Version and flag | Promotion criteria |
|---|---|---|
| 1. Preparation | Create `checkout_v2=false` in production | Safe default, owner, and auditing configured |
| 2. Code deployment | 3.8.0 and 3.9.0 coexist; flag remains false | 3.9.0 supports both old and new checkout; 3.8.0 unaffected |
| 3. Fleet verification | All API replicas and workers upgraded to 3.9.0 or compatible version | No consumers supporting only legacy checkout remain |
| 4. Canary | Enable for internal group or 1% cohort | Config revision reached target instances; metrics split by variant |
| 5. Expansion | Raise to 5%, 10%, 25%, 50% at checkpoints | Error rate, payment success, latency, and dependency load within bounds |
| 6. Broad release | Enable for all eligible targets | Business metrics stable over observation window |
| 7. Cleanup | Remove legacy checkout branch and flag after rollback window | No consumers require legacy state |

If during canary, payment success drops or database connection waits rise, the team halts expansion and disables the flag per the runbook. After disabling, confirm replicas received the new revision; in-flight requests may still finish under the state read earlier. If the bug lies in startup code or an incompatible schema, roll back or forward-fix the application version rather than only toggling the flag.

In this example, deploying 3.9.0 did not release the new checkout. Release began only when the flag opened for the target group. Expanding the flag is an observed sequence of decisions independent of swapping binaries.

## 17. Common mistakes and how to avoid them

| Mistake | Consequence | How to improve |
|---|---|---|
| Enabling flag while old versions still receive traffic | Old replicas do not understand the new branch | Wait for compatible fleet or use routing/capability targeting |
| Assuming all replicas receive configs simultaneously | Behavior diverges across requests | Monitor config revision and config age |
| Omitting defaults | Cold starts or SDK failures cause undefined behavior | Define risk-based defaults per flag |
| Changing type or meaning of an active key | Old SDKs misread or reject configs | Create a new key and transition by version |
| Using flags as authorization | APIs can be called directly despite hidden UI | Enforce permissions on the backend |
| Random targeting on every request | Users continuously flip experiences | Use sticky bucketing on a stable subject |
| Measuring evaluation without exposure | Experiment denominators are inaccurate | Log exposure where users actually encounter the feature |
| Enabling flag before schema compatibility | Old versions fail reading/writing data | Use expand-and-contract and test all consumers |
| Kill switch lacking propagation verification | Some replicas still run risky code | Track revisions and confirm fleet state |
| Not cleaning up flags post-release | Bloated code branches and test matrices | Assign owners, expiry dates, and retirement steps |
| Changing targeting without auditing | Hard to trace production changes | Log actor, reason, old/new values, and timestamp |

## 18. Checklist for operating feature flags in a multi-version environment

**Before deploying code:**

- [ ] Each flag has a unique key, type, default, owner, and clear purpose.
- [ ] Flag type is identified: release, kill switch, experiment, entitlement, or configuration.
- [ ] All coexisting versions and the flag states they support are mapped out.
- [ ] Related API, database schema, event, and worker contracts are identified.
- [ ] Behavior for flag service failure, stale config, and unknown variants is designed.
- [ ] Appropriate subject key, targeting, and sticky behavior are selected.
- [ ] Metrics, dashboards, stop thresholds, and runbooks are defined.

**During rollout and release:**

- [ ] Code is deployed with the new feature in a safe default state.
- [ ] Wait until all relevant replicas, workers, and consumers reach compatible versions.
- [ ] Verify config revision and freshness across the fleet.
- [ ] Enable for internal/canary groups before broader expansion.
- [ ] Monitor errors, latency, business outcomes, and dependency load by version/variant.
- [ ] Increase percentages at checkpoints with assigned owners and stop criteria.
- [ ] When disabling a flag, verify propagation and handle in-flight requests/jobs.

**Post-release:**

- [ ] Verify feature stability over the observation window.
- [ ] Conclude experiments and record exposure data if applicable.
- [ ] Evaluate when rollback to the legacy branch is no longer required.
- [ ] Remove unused code branches, flag definitions, and targeting rules.
- [ ] Confirm no workers, jobs, or legacy versions still reference the flag.
- [ ] Update inventory and review schedules for long-lived operational flags.

## 19. Connecting feature flags with deployment and release strategies

Deployment brings artifacts and feature-supporting code to the environment. Release decides which user groups receive the feature and when. Feature flags are tools to control that boundary, yet they must be coordinated with application versions, configuration, data schemas, routing, and background consumers.

While multiple versions run concurrently, keep flags in compatible states until all relevant consumers are ready. Then enable for small cohorts, monitor outcomes, and expand under control. If an incident occurs, disabling the flag can quickly stop a functional branch while the code remains healthy; if the problem stems from the binary, contract, or data, address it with a corresponding rollback or forward-fix.

When every flag has a clear contract, owner, default, distribution policy, compatibility matrix, and lifecycle, teams can release functionality independently of deployment without introducing inconsistent behavior across replicas. That reduces risk during rolling updates, supports canaries and experiments, and preserves control when a failing feature must be shut off rapidly.
