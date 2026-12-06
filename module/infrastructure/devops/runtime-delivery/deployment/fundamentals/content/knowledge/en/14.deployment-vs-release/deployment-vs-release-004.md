# Keeping Safe Default Behavior When the Flag System Fails

Feature flags let teams deploy new code while independently deciding when and at what scope to enable that behavior. This supports separating deployment from release: code can already reside in production while the feature stays off until actively enabled by the team. However, if the flag management service is unreachable, the SDK is uninitialized, configuration is malformed, or flag values are stale, the application must still know how to behave.

**Safe default behavior** is the outcome an application chooses when it cannot reliably fetch or evaluate a feature flag. Default values must be determined by the purpose and consequences of each flag. A flag controlling an experimental UI can safely default to off; a flag guarding against a dangerous operation must retain protection even when the flag system fails.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, safe defaults are part of controlled release design. Teams need to define upfront how to behave when the provider fails, how to use the last verified value, how long stale configuration may be used, how to observe errors, and how to test degraded states. A flag control service must never become a single point of failure that renders the application unable to serve traffic.

## 1. What is a feature flag and why do safe defaults matter?

A feature flag is a condition evaluated at runtime to decide whether a piece of behavior executes. Flags can turn entire features on or off, target a user group, choose an algorithm, shift traffic percentages, or trigger operational modes.

For example, an application can deploy code processing payments through a new provider while enabling it only for internal employees. After verification, the team expands the user scope gradually. If bugs occur, the flag can be turned off to revert to the old flow without rebuilding the artifact.

Feature flags help:

- Release code and activate functionality at different times.
- Limit user or traffic scope.
- Run canaries by tenant, group, or percentage.
- Rapidly disable a feature when bugs are found.
- Experiment with multiple variants.
- Control operational behavior without deploying new artifacts.

However, every flag evaluation can encounter errors. If the application waits on a remote control service for every request, network or provider issues can increase latency and break core functionality. If the SDK returns an inappropriate default value, the application could accidentally enable unverified features or bypass a protective guardrail.

Safe defaults clarify what happens when decisions from the flag system are unavailable or untrustworthy.

## 2. Distinguishing deployment, release, and activation

These three activities are related, though they can occur independently:

- **Deployment:** putting artifacts and required configuration into the target environment.
- **Release:** permitting a new version or capability to be used under release policy.
- **Activation:** turning on a feature flag or expanding the usage scope of a feature.

For example, image version 3.4 has been deployed to production. New code is packaged inside the image, but the `new-checkout-flow` flag remains off. The team can turn the flag on for internal staff, then open it to 5% of users, and expand gradually if metrics pass thresholds.

When the flag provider suffers an outage, the application needs to know which behavior to maintain. Safe defaults help the application keep operating under defined policy without relying on a remote decision for every request.

Separating deployment and release is only safe when old and new code can coexist during transition, data remains compatible, and flag states are explicitly managed.

## 3. There is no single universal default for all flags

A common design mistake is using `false` or `true` as the default for every flag. The safe default depends on the flag's purpose, the consequence of accidentally turning it on, and the consequence of accidentally turning it off.

Common flag categories:

| Flag type | Purpose | Typically appropriate default behavior |
|---|---|---|
| Release toggle | Control rollout of a new feature | Keep new feature off until explicitly permitted |
| Experiment toggle | Select an experiment variant | Use the stable variant or control group |
| Operational toggle | Enable/disable operational functions | Retain the safe state defined for each function |
| Kill switch | Stop a failing behavior | Have an independent stop path and default to not triggering risky behavior |
| Permission/security gate | Control permissions or sensitive actions | Deny when permissions cannot be verified |
| Migration toggle | Switch between old and new read/write paths | Choose the compatible path; avoid uncontrolled dual writes |
| Performance toggle | Select algorithms or resource-heavy processing | Use the stable, benchmarked option |

The table above is a guideline; inspect each flag individually. For example, defaulting a new payment feature to off protects users from unverified code; however, defaulting a duplicate-transaction guard flag to off can make the system less safe. Guard flags should not be the sole control layer for a security or correctness requirement.

## 4. Fail-open and fail-closed

Two common terms describe behavior when the flag system cannot return a result:

- **Fail-open:** allow the behavior or request to proceed when the flag cannot be evaluated.
- **Fail-closed:** deny or keep the behavior restricted when the flag cannot be evaluated.

These names can be misleading because "open" does not always mean enabling a feature, and "closed" does not always mean shutting down the application. Describe the exact business decision instead.

Examples:

- For an experimental banner, fall back to the stable default UI when the flag cannot be fetched.
- For a data deletion operation, if safety conditions cannot be verified, deny the operation.
- For product recommendations, skip the optional feature and return baseline results.
- For account access rights, if permissions cannot be verified, do not allow access.
- For a kill switch on a failing flow, provide a way to trigger the stop that does not depend entirely on the failing provider itself.

Write policies in terms of concrete outcomes—for example, "If the deletion-permission flag cannot be verified, do not execute deletion"—rather than simply writing "fail-closed."

### Decision matrix

| Question | If yes | Default direction |
|---|---|---|
| Could enabling the feature cause data loss, bad transactions, or permission violations? | High consequence | Do not enable when unverifiable |
| Could disabling the feature remove a critical protective layer? | Disabling can be dangerous | Maintain an independent protection mechanism |
| Does the feature only enhance UX and have a stable fallback? | Graceful degradation possible | Use stable fallback |
| Does the feature require the latest flag state to guarantee correctness? | Stale data can cause errors | Reject dependent operations or switch to a safe state |
| Is the flag used only for non-critical experiments? | Limited impact | Use the approved default variant |

## 5. Choosing safe defaults by business consequence

To determine defaults, teams should analyze both sides: what happens if the flag is treated as on during a provider outage, and what happens if it is treated as off.

For each flag, answer:

1. Which behavior does the flag control?
2. How do on and off behaviors differ?
3. Who or which systems are affected?
4. Could accidental activation cause data loss, duplicate transactions, data leaks, or privilege escalation?
5. Could accidental deactivation bypass a protection or cause downtime?
6. Is there a tested, stable fallback option?
7. Can the latest cached value be used, and for how long?
8. When no trustworthy value exists, which requests must be rejected?
9. Who owns default changes and risk sign-off?

Defaults must be evaluated in the context of the business flow. For example, a flag enabling a new payment method might default to off so transactions route to the legacy provider. Yet if the legacy provider has already been decommissioned, that fallback is no longer safe. Teams must specify an explicit state such as "payments temporarily unavailable" rather than attempting to send transactions to an invalid endpoint.

## 6. Flag control architecture: control plane and data plane

A feature flag system typically has two parts:

- **Control plane:** where administrators or pipelines create, edit, approve, and distribute flag configurations.
- **Data plane:** where applications or SDKs evaluate flags while handling requests.

SDKs usually keep a local copy of configuration to evaluate quickly without calling a remote provider per request. The provider distributes changes via polling, streaming, or another synchronization mechanism.

~~~mermaid
flowchart LR
    A["Flag admin / CI pipeline"] --> B["Feature flag control plane"]
    B --> C["Distribute config and revisions"]
    C --> D["SDK cache inside application"]
    D --> E["Evaluate flags at runtime"]
    E --> F["Application behavior"]
    G["Metrics, logs, and audit"] <-- E
~~~

Local evaluation reduces latency and network dependency in the request path. When the provider is temporarily unreachable, the SDK can keep using previously received configuration if policy allows.

However, local caches have limits: values can go stale, fresh startups may lack a snapshot, and an emergency change might not reach every instance. Therefore, caches must store metadata on revision and update timestamp so the application can decide whether it is still permitted to trust them.

## 7. Fallback order when the provider fails

A typical fallback order might be:

1. Use the current verified in-memory configuration.
2. If unavailable, load a signed or protected local snapshot that is within its allowed freshness window.
3. If no valid snapshot exists, use the per-flag default value defined in the application.
4. If the default behavior cannot ensure safety for an operation, reject that operation or transition to an appropriate manual process.
5. Record the degraded state and emit alerts.

Not every system needs all layers. For example, a stateless service might use only an in-memory snapshot; a workload that must restart while the provider is down may need an on-disk snapshot or managed bootstrap configuration.

Snapshots must have their origin, structure, revision, and expiration verified. Never load an arbitrary configuration file just because it exists on the filesystem.

### Snapshot example

~~~yaml
flags:
  new-checkout-flow:
    value: false
    revision: 184
  product-recommendations:
    value: true
    revision: 184
metadata:
  generated_at: "2026-12-02T08:00:00Z"
  environment: production
  schema_version: 2
~~~

This is illustrative data. Real snapshots require proper formatting, signatures or integrity checks, and should not contain secrets. Avoid tying a global default across all flags without storing per-flag policies.

## 8. Last-known-good and staleness limits

**Last-known-good (LKG)** is the most recent configuration received, verified, and validated as sound. When the provider temporarily fails, the application can continue using LKG instead of abruptly resetting all flags to defaults.

LKG prevents sudden behavioral flips from a brief connection drop. However, using stale configuration forever can be dangerous. A flag might have been shut off in an emergency after an error was spotted, while a disconnected instance keeps holding the old enabled value.

Each flag or flag group needs a freshness policy:

- Timestamp when the snapshot was received.
- Revision or configuration version.
- Maximum duration stale data is permitted.
- Behavior once the maximum duration is exceeded.
- How emergency changes requiring priority are identified.
- How to observe which revision each instance is running.

Not every flag needs the same TTL. Experimental flags can tolerate staler data than security-related flags or kill switches. For high-consequence flags, if the latest state cannot be confirmed within the allowed window, the application may need to halt operations depending on that flag.

### LKG must be a valid configuration, not just the last received payload

A new payload might violate the schema, miss fields, or contain invalid values. Update LKG only after fully validating structure, data types, signatures, revision, and business rules. If validation fails, keep the previous LKG and emit an alert.

## 9. Behavior when the provider fails at different stages

Failures can occur during application startup, while serving requests, or when receiving a configuration update.

| Stage | Risk | Required behavior |
|---|---|---|
| Startup, no snapshot | Value from provider is unknown | Use defined bootstrap defaults or withhold traffic for flag-dependent flows |
| Startup, valid LKG exists | May use an older revision | Load LKG and enforce freshness policy |
| Running, provider disconnected | New updates are not received | Continue LKG within allowed window; monitor provider health |
| SDK flag evaluation fails | No reliable decision available | Use per-flag fallback; do not let exceptions crash requests unexpectedly |
| Invalid payload received | New config may corrupt behavior | Reject payload, keep LKG, and alert |
| Cache expired | State may be outdated | Switch to safe default or reject operation per policy |
| Provider recovers | Instances may hold different revisions | Sync, verify, and converge to a valid revision |

### Startup and readiness

If an application strictly requires flag configuration before serving a critical flow, readiness may wait for that flow until a valid configuration is obtained. However, do not make the entire application dependent on the provider if core functions can still be served safely.

Distinguish liveness from readiness. Flag provider disconnection is not necessarily a reason to continuously restart the process. Liveness should reflect whether the process is alive; readiness or feature availability can reflect serving capability per policy. A restart storm will not recover the provider and can wipe out in-memory flag caches.

## 10. Do not call the remote provider on every request

If every request calls a remote flag service, the provider becomes a dependency directly on the critical path. When the provider slows down or fails:

- Latency of every request rises accordingly.
- Threads or connection pools are exhausted by waiting calls.
- Retries can generate additional load.
- A control-plane outage cascades into the data plane.
- Application availability becomes coupled to provider availability.

A more suitable design has the SDK receive configuration periodically or over an update stream, store a local snapshot, and evaluate flags in memory. If remote evaluation is unavoidable, enforce strict timeouts, caching, circuit breakers, and per-flag fallbacks; never wait indefinitely.

Do not set a large timeout and treat it as a fallback mechanism. Timeouts must fit within the request latency budget and prevent concurrent calls from piling up without bound.

## 11. Kill switches must have an independent path when the control plane fails

A kill switch allows quickly stopping behavior that can cause bugs or risk. However, if the kill switch can only be controlled through the failing provider itself, teams may be unable to activate it in time.

A solid design should have multiple layers of protection:

- Restrict or disable risky behavior using controlled local configuration.
- Retain ability to roll back the artifact or shift traffic to a stable version.
- Use circuit breakers or blocking mechanisms at the application/proxy layer where appropriate.
- Maintain an emergency operational procedure independent of the provider.
- Record who triggered it, when, and the affected scope.
- Verify kill switch state on each instance or revision.

Do not build an unauthenticated bypass just to flip a kill switch. Emergency paths still require authorization, auditing, and state verification.

If a flag guards against a dangerous operation, core safety checks should live inside reliable business logic or a policy engine. Feature flags add control flexibility, but should not be the sole line of defense.

## 12. Safety when using flags for permissions and security

Flags controlling access rights, authentication, approvals, or sensitive data require stricter policies than UI flags.

Examples:

- Enabling access to an administrative API.
- Allowing downloads of sensitive data.
- Enabling a new identity verification flow.
- Bypassing verification checks or transaction limits.
- Allowing a tenant group to use privileged features.

If the provider fails or flag data is stale, never default to permitting sensitive actions. Permission decisions must rely on authoritative authentication and authorization systems, not an unprotected experimental flag.

Also distinguish feature flags from authorization policies. Feature flags control whether a capability is offered; authorization policies decide whether a principal has the right to perform the action. Turning off a feature may hide UI elements, but the backend must still check permissions on every protected operation.

## 13. Consistency across multiple instances

In a multi-replica cluster, instances may receive flag updates at different times. When the provider disconnects, some instances may hold a new revision while others continue using an older LKG.

This may be acceptable for a UI experiment, but dangerous for data read/write paths or contract changes.

Determine:

- Does the flag require immediate consistency, or is eventual consistency sufficient?
- Are instances allowed to run two revisions during transition?
- Can revisions be attached to metrics and logs to spot stale instances?
- Is the new configuration compatible with both old and new application versions?
- Should flags be scoped to artifact versions or workload groups?
- What happens if an instance fails to receive updates within the allowed window?

For high-impact changes, use a two-phase approach: deploy compatible code and supporting configuration first, then activate the flag at small scope. Expand only after required instances have received the appropriate revision.

## 14. Updating flag configuration atomically

A flag payload often contains multiple interrelated fields. If the application applies fields individually while requests are reading them, a request can observe a half-old, half-new combination.

Recommended steps:

1. Receive the full new snapshot.
2. Validate schema, revision, signature, and freshness.
3. Verify required flags and dependency rules.
4. Construct a new configuration object in memory.
5. Atomically swap the current reference to the new object using proper synchronization.
6. Release the old configuration once no requests reference it.
7. Record the applied revision.

If the new snapshot is invalid, keep the active configuration intact. Do not apply partial payloads unless the system explicitly defines independence per flag.

Configurations should include a schema version so older SDKs reject incompatible payloads rather than misinterpreting new fields.

## 15. Designing a safe flag evaluation API

A flag evaluation API should accept an explicit default value and let the application observe the source of the decision. Illustrative example:

~~~text
evaluateBoolean(
  flagKey = "new-checkout-flow",
  context = requestContext,
  defaultValue = false
)
~~~

The `false` value in the example is appropriate only if disabling the new flow is safe for that flag. Never use the same default blindly for every flag.

A well-designed API can also return:

- Evaluated value.
- Decision source: provider, local cache, snapshot, or default.
- Revision used.
- Freshness status.
- Reason for fallback or error.
- Metadata for auditing if required.

The application does not need to log every detail on every request. Aggregate metrics and bounded logging can avoid excessive overhead or leaking user context.

### Never treat null or undefined values as decisions

If the SDK fails to return a value, the application must handle it explicitly. Do not allow `null` to coerce implicitly into `true`/`false`, avoid unchecked type casts, and do not let exceptions crash business flows when a safe fallback exists.

## 16. Testing when the flag system fails

Normal testing only verifies that the provider works. Failure scenarios must also be tested to prove safe defaults actually take effect.

Scenarios to test:

- Provider unreachable at application startup.
- Provider disconnects after the application has received configuration.
- SDK times out or returns evaluation errors.
- Snapshot is missing, has invalid schema, or fails verification.
- LKG exceeds its allowed freshness window.
- One instance receives new revisions more slowly than others.
- Provider returns a payload with a missing or mistyped flag.
- Kill switch cannot be updated through the control plane.
- Application restarts during a provider outage.
- Provider recovers after a prolonged outage and needs resynchronization.

For each scenario, verify:

1. Does the application continue serving safe functionality?
2. Which source was used to evaluate the flag?
3. Was any sensitive operation accidentally permitted?
4. Do logs, metrics, and alerts identify the fallback state?
5. Once the provider recovers, does configuration converge to the correct revision?
6. Are restart loops, retry storms, or unbounded waiting requests avoided?

Fault injection or mock providers can be used in integration tests. Network outage tests must be executed in controlled environments with recovery plans.

## 17. Observing and alerting on fallback states

A system might be running on defaults or LKG without operators realizing it. In that case, a rollout might proceed even though new flags are not taking effect.

Signals to track:

- Flag provider connection health and error status.
- Time since last successful synchronization.
- Active revision per instance or workload group.
- Evaluation counts by source: provider, LKG, snapshot, and default.
- Number of flags rejected due to invalid schemas or values.
- Age of the active configuration.
- Number of operations rejected because flags could not be verified.
- Kill switch activation status.
- Error rates and latency of affected flows.

Metrics should use low-cardinality labels such as `source`, `status`, `environment`, or `flag_group`. Do not put user IDs, request IDs, or full evaluation contexts into metric labels.

Alert when:

- Provider disconnection exceeds a threshold.
- LKG configuration approaches expiration.
- A group of instances fails to converge on a revision.
- Default-fallback evaluation rates spike abnormally.
- A critical protective flag cannot be verified.
- A kill switch fails to apply on some instances.

Do not page on every brief fallback if it is designed and self-healing. Alerts should reflect risk level and duration of degradation.

## 18. Rollback and recovery after the provider returns

When the provider recovers, do not immediately apply every change without verification. The application should:

1. Re-establish connection with the provider.
2. Fetch the new snapshot and verify origin, schema, and revision.
3. Compare the new revision against the active LKG.
4. Check for high-impact or incompatible changes.
5. Apply the new configuration atomically.
6. Monitor behavior after flag updates.
7. Confirm instances have converged.
8. Record degradation duration and recovery time.

If the provider sends a flag value different from the default used during the outage, switching states can cause an abrupt behavioral shift. For critical flags, stage a dedicated rollout or approval for that transition.

Rolling back a feature flag is generally faster than rolling back an artifact, though not always sufficient. If the flag has already produced new data, transactions, or side effects, turning off the flag does not undo what happened. Inspect data and business state separately.

## 19. Example: flag provider disconnects while opening a new checkout

A team has deployed an application version with a new checkout flow. The `new-checkout-flow` flag is enabled for 10% of users. The SDK has received revision 184 and holds the snapshot in memory.

The provider experiences a network outage:

- Running instances keep using revision 184 within the permitted LKG window.
- Newly started instances load a verified snapshot from the local bootstrap source.
- If the snapshot is missing or expired, the new checkout flag defaults to off and the stable checkout flow is used.
- If the legacy flow cannot be verified as available, the application returns a "payments temporarily unavailable" status rather than attempting an unsafe flow.
- Dashboards display provider disconnected, active revision, and evaluation percentages by LKG/default.

After the provider recovers, the SDK downloads the new revision, verifies it, and updates the flags. The team checks transaction success rates before resuming scope expansion.

~~~mermaid
flowchart TD
    A["Application evaluates feature flag"] --> B{"Provider available?"}
    B -->|Yes| C["Receive and verify new revision"]
    C --> D["Apply verified configuration"]
    B -->|No| E{"LKG still valid?"}
    E -->|Yes| F["Use LKG within allowed window"]
    E -->|No| G{"Valid snapshot exists?"}
    G -->|Yes| H["Load verified snapshot"]
    G -->|No| I["Use per-flag default"]
    F --> J["Observe fallback state"]
    H --> J
    I --> K["Reject unsafe operations if needed"]
    K --> J
    D --> L["Monitor revision and behavior"]
    J --> L
~~~

This example illustrates that an application does not have to halt completely just because the control plane fails. It can continue operating with trusted configuration within defined bounds while rejecting operations that cannot be executed safely.

## 20. Common misconceptions

**"When the provider fails, all flags should default to false."** Turning some flags off is safe, while turning others off removes protective controls. Defaults must be determined by the consequences of each flag.

**"When the provider fails, just keep using LKG indefinitely."** Old values may no longer be safe, especially for kill switches or access permissions. LKG requires revision, timestamp, and maximum TTL.

**"Feature flags can replace authorization."** Flags control feature release; the backend must still verify permissions for sensitive actions.

**"Kill switches always work even when the provider fails."** If a kill switch can only be toggled through the disconnected provider, it may become unusable. An independent, controlled emergency path is required.

**"When the SDK fails, just call the provider directly per request."** Doing so brings a failing dependency back onto the critical path. Use bounded timeouts, caching, and fallbacks.

**"All instances receive new flags at the same time."** Synchronization has latency. Track revisions per instance and design compatibility during transitions.

**"Turning off a flag rolls back all changes."** Turning off a flag does not reverse data, transactions, or side effects that already occurred. Assess data state separately.

**"Fallbacks don't need observability because failures are rare."** When a fallback triggers, teams must know which values the application is using, from which source, and for how long.

## 21. Safe default design checklist

Before bringing a feature flag to production, teams should confirm:

- Are the flag's purpose and type clearly documented?
- Are enabled and disabled behaviors concretely described?
- Have the consequences of accidental activation and deactivation been assessed?
- Is the default declared explicitly at the evaluation site?
- Do permission- or security-related flags have independent verification mechanisms?
- Is the provider kept off the synchronous path of every request?
- Does the SDK support local evaluation and appropriate caching?
- Does LKG include revision, timestamp, and a maximum expiration limit?
- Are bootstrap snapshots verified for origin and schema?
- Is behavior defined for startup without the provider?
- Has behavior when the provider fails during runtime been tested?
- Does the kill switch have an independent activation and verification path?
- Can instances track revision and freshness?
- Are metrics and alerts in place for provider errors, fallback sources, and stale configs?
- Does provider recovery have a safe sync and application procedure?
- Does turning off the flag require handling already-created data or side effects?
- Is someone responsible for lifecycle, old-flag removal, and auditing?

## 22. Connecting safe defaults to the release lifecycle

Feature flags make it possible to deploy artifacts first and open new behavior in steps. That benefit is meaningful only when the application behaves safely when the flag system is slow, disconnected, or returning invalid configurations.

Teams must categorize flags, define risk-based defaults, maintain time-bounded last-known-good configs, validate snapshots, track revisions, and design emergency paths. During rollouts, instances must clearly expose whether they are reading from the provider, cache, or defaults. When the provider recovers, new configurations must be verified and applied under control.

A safe default is not merely a boolean literal in code. It is a testable business decision defining how the system continues serving, degrades, or denies operations when the control plane is unavailable. When designed and tested upfront, teams can separate deployment from release while keeping production behavior safe.
