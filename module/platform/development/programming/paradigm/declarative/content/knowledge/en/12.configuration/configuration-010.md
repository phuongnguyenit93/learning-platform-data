# Dynamic Reloading, Consistency, and When New Values Take Effect

Configuration describes how a program or service should operate: dependent service addresses, timeouts, resource limits, retry policies, feature flags, log levels, connection settings, and many other parameters. In declarative programming, configuration is commonly treated as part of desired state. The application reads configuration, interprets it into operational state, and continues running under that state.

When configuration changes, an important question arises: **when and in what scope do the new values take effect?** Writing a file successfully or receiving a successful API response does not guarantee every running request, thread, or instance already uses the new values. Some configuration is read only at startup; some can be dynamically reloaded; some requires a restart or rollout; and in distributed systems, instances may receive the same version at different times.

Good reload design clearly defines configuration sources, change detection, validation and publication of new versions, cross-field consistency, activation timing, behavior when reload fails, and observability of the running version. The goal is transitioning to new configuration in a controlled way without creating a half-old, half-new state.

## 1. Configuration as Input to Operational State

### Static and dynamic configuration

Configuration can be categorized by when the application reads it and whether it can change:

- **Startup configuration:** read when the process starts and typically fixed for the process lifetime. Examples include listening ports, once-initialized thread pool sizes, or runtime settings needed for library initialization.
- **Reloadable configuration:** can be read and applied while the process is running. Examples include log levels, alert thresholds, feature flags, or timeouts whose consuming components support updates.
- **Restart-required configuration:** source changes can be detected, yet dependent components do not support in-place updates. A process restart, new Pod, or rollout is required.

This classification is based on application behavior, not file format. YAML, JSON, properties, environment variables, or ConfigMaps can all hold both dynamic fields and startup-only fields.

### Configuration is not business data

Configuration usually defines policies or how the application operates; business data is information created and processed by the application during normal operation. The boundary may vary across systems, but must be clearly drawn because they have different lifecycles, access permissions, histories, and consistency requirements.

Examples:

| Value | Usually considered | Reason |
|---|---|---|
| Service call timeout | Configuration | Alters how the application executes |
| Maximum connection count | Configuration | Controls runtime resources |
| Order status | Business data | Created and mutated by business workflows |
| Feature flag | Configuration / policy | Enables or disables a behavior branch |
| API key or password | Configuration secret | Requires dedicated protection and rotation |
| Customer email content | Business data | Data processed by the application |

Never store secrets like ordinary configuration in broadly readable files or logs. Secrets require proper provisioning, access control, encryption, auditing, and rotation workflows.

### Desired configuration and effective configuration

In a reload-capable system, distinguish:

- **Desired configuration:** the configuration version that the control plane or administrator intends to apply.
- **Loaded configuration:** content that the process has successfully read and parsed.
- **Effective configuration:** the configuration actually being used by components to process work.

These three states can diverge temporarily. For example, the control plane published version 42, the process loaded that version, yet a connection pool has not been reconfigured; or another instance is still running version 41.

Tracking only `desired_version` is insufficient. Monitor `loaded_version` and, where possible, `effective_version` per component or instance.

## 2. Ways to Detect Configuration Changes

An application can reload only when it learns of a change or proactively re-reads configuration on a defined schedule.

### Read once at startup

This is the simplest approach:

1. Read files or environment variables.
2. Parse and validate.
3. Initialize dependent components.
4. Run the process with the loaded configuration.

Its advantage is predictable behavior and minimal concurrent state. Its downside is that configuration changes typically require a restart or rollout. In containers, changing environment variables usually requires creating a new Pod because an existing process does not automatically receive updated environment values.

### Periodic polling

The application periodically checks the configuration source, for example every 30 seconds:

~~~java
while (!shutdownRequested) {
    ConfigDocument latest = configClient.fetch();
    if (latest.version() > currentVersion) {
        reload(latest);
    }
    sleep(pollInterval);
}
~~~

Polling is straightforward to implement and works with sources that do not emit events. The trade-off is that changes have a maximum latency roughly equal to the polling interval plus fetch-and-apply time. Polling too frequently creates load; polling too slowly delays activation of new configuration.

Use versions, ETags, or revisions so content is downloaded only when the source has changed. Implement timeouts, backoff, jitter, and network error handling.

### Watch events or subscriptions

A configuration source can emit events when content changes: file watchers, message buses, database notifications, watch APIs, or subscriptions from a configuration service.

Events usually react faster than polling, but understand their limits:

- Events can be coalesced, duplicated, delivered out of order, or lost when a subscriber disconnects.
- A single file write can produce multiple events for the same change.
- An event may only signal that a change occurred without carrying a full snapshot.
- Watchers may behave unreliably on certain network filesystems or container environments.

Therefore, treat events as signals to re-read the latest version from the authoritative source. After reconnecting, a subscriber should resynchronize its current version rather than assuming no events were missed.

### Administrative reload requests

An internal endpoint, signal, or administrative command can ask the application to re-read configuration. Example:

~~~bash
kill -HUP <pid>
~~~

Signals are appropriate only when the process and libraries handle them safely. Signal handlers should not perform file parsing, large allocations, or blocking operations directly in signal context; typically they only set a flag for a management thread to perform the reload.

Reload endpoints must be protected with authentication/authorization and auditing. If any user could invoke the endpoint, they could induce load, alter behavior, or trigger repeated errors.

## 3. Safe Reload Workflow

A reload should be treated like a small configuration transaction: build a candidate, validate it, prepare necessary resources, publish the new version, and observe the outcome.

### Do not mutate in-use configuration in place

Suppose the application is currently using:

~~~yaml
http:
  timeout: 2s
  maxConnections: 100
feature:
  newCheckout: false
~~~

When receiving new configuration, do not mutate individual fields on an object actively read by other threads. During reload, a request might observe the new `timeout` paired with the old `maxConnections`. That produces a hybrid state the administrator never declared.

Instead:

1. Fetch the entire configuration document into a separate candidate.
2. Parse data types and values.
3. Validate relationships across fields.
4. Prepare new resources if needed.
5. Publish the candidate as a complete snapshot.
6. Close old resources once no active requests use them.

### Immutable snapshots and atomic publication

A common Java pattern stores configuration in an immutable object and uses `AtomicReference` to swap references:

~~~java
record AppConfig(
    long version,
    Duration requestTimeout,
    int maxConnections,
    boolean newCheckoutEnabled
) {}

final class ConfigStore {
    private final AtomicReference<AppConfig> current;

    ConfigStore(AppConfig initial) {
        this.current = new AtomicReference<>(initial);
    }

    AppConfig snapshot() {
        return current.get();
    }

    void publish(AppConfig validatedCandidate) {
        current.set(validatedCandidate);
    }
}
~~~

Each request reads a snapshot:

~~~java
AppConfig config = configStore.snapshot();
handleRequest(request, config);
~~~

When `publish` swaps the reference, requests holding the old snapshot finish using the old configuration, while subsequent readers receive the new snapshot. No request sees a partially mutated object.

`AtomicReference` only guarantees a thread-safe reference swap within a single process. It does not synchronize multiple instances, make external resources change atomically, or ensure components caching their own copies pick up the new snapshot.

### Validate before publishing

Example:

~~~java
AppConfig candidate = parser.parse(document);

if (candidate.requestTimeout().isNegative()
        || candidate.requestTimeout().isZero()) {
    throw new IllegalArgumentException("requestTimeout must be positive");
}

if (candidate.maxConnections() < 1
        || candidate.maxConnections() > 10_000) {
    throw new IllegalArgumentException("maxConnections is out of range");
}

configStore.publish(candidate);
~~~

In real systems, validation must also check relationships across fields. For instance, `minConnections` must not exceed `maxConnections`; client timeout must align with gateway timeout; a feature flag may only be enabled when a compatible backend version is deployed.

Never publish a candidate and discover it is invalid afterward. If the candidate is invalid, keep the running configuration, log an observable error, and report a failed reload status.

### Prepare resources before switching

Some settings are more than scalars. Changing a database endpoint may require building a new connection pool; changing TLS certificates requires parsing the certificate and initializing a new SSL context.

Good workflow:

1. Construct new resources from the candidate.
2. Verify connectivity/health of the new resources.
3. Swap the snapshot or reference so new requests use the new resources.
4. Wait for old requests to finish or for a grace period to elapse.
5. Close old resources.

If preparation fails, tear down candidate resources and continue using existing ones. Never close an active connection pool before the new pool is ready.

## 4. Consistency Across Configuration Fields

### Consistency within a snapshot

Many configuration values are interrelated. Examples:

- `retryCount` and `retryDelay` together determine total retry duration.
- `minConnections` and `maxConnections` define pool bounds.
- `issuerUrl` and `audience` must match the token provider.
- Frontend feature flags must be compatible with the deployed backend.

If fields update independently, the application can temporarily observe invalid combinations. A versioned, complete snapshot ensures fields publish together at the process level.

### Updates across multiple sources are not automatically atomic

Suppose timeout lives in a ConfigMap, the API key lives in a secret store, and feature flags live in a configuration service. Three sources can change at three different times. Reading them sequentially can yield a combination never published as a coherent version.

Ways to handle this include:

- Grouping related values into a single versioned document.
- Using a manifest referencing specific versions of each source.
- Publishing a shared generation ID, activating only once all components of that generation are ready.
- Using a control plane that manages snapshots and exposes a consistent read API.

When multi-source transactions are impossible, accept and explicitly design transitional states. For example, support both old and new secrets concurrently during a rotation window.

### Versions and update ordering

Every configuration should carry a monotonically increasing version or revision:

~~~yaml
version: 42
http:
  timeout: 3s
  maxConnections: 150
~~~

The application can discard stale events whose version is less than or equal to the active version. This prevents a delayed event from rolling configuration backward to an old state.

If a source lacks ordered versions, use revisions/ETags or immutable IDs and query the latest state. Never rely solely on client machine timestamps for ordering when clocks across machines can skew.

### A single request should use one version throughout

If every configuration field access calls `configStore.snapshot()`, a long-running request could read `timeout` from version 41 and then read a feature flag from version 42 after a reload occurs. Acquire the snapshot once at the start of a request or unit of work and pass it down to dependent components.

This provides per-request consistency within a process. For workflows spanning multiple services, propagate the config version or policy version when downstream steps must apply the exact same policy decision.

## 5. When New Values Take Effect

There is no single activation moment applicable to every kind of configuration. Distinguish these milestones:

1. **Published:** the authoritative source wrote the new version.
2. **Detected:** the process or controller learned a change occurred.
3. **Fetched:** the new content was downloaded.
4. **Validated:** the candidate passed checks.
5. **Activated:** the process switched to the new snapshot.
6. **Propagated:** all required instances or components received the new version.
7. **Observed:** telemetry confirms the new version is active across the target scope.

A system may report publication success at step 1 without yet confirming every instance applied it at step 6.

### Immediate activation within a process

If an application uses snapshots and atomic reference swaps, new requests in that process can use the new configuration immediately after activation. Requests already holding the old snapshot can complete with the old configuration.

Thus, "configuration takes effect immediately" must be understood accurately: requests starting after publication within that process see the new version; in-flight work may continue using the old version.

### Activation after restart

Settings read at startup, such as environment variables or library initialization parameters, typically require a process restart. In Kubernetes, updating environment variables in a Pod template creates new Pods via rollout; running containers do not automatically pick up new environment variables.

Some libraries allow runtime reconfiguration while others do not. Classify every field and document whether it is reloadable or restart-required in the schema/configuration docs.

### Activation on sync cycles

With polling or file projection, changes may take effect only after the next sync cycle. Controllers may also reconcile via queues and backoffs. Consequently, define propagation latency targets—for example, 95% of instances updated within 30 seconds—rather than promising every instance switches instantaneously at the same moment.

## 6. Reloading in Kubernetes Environments

Kubernetes clearly illustrates the gap between updating a configuration source and updating a process.

### Volume-mounted ConfigMaps and Secrets

When a ConfigMap or Secret is mounted as a regular volume, kubelet updates projected volume contents per node sync mechanics. Changes do not necessarily appear instantaneously inside the container. The application must re-read the file or use a watcher to load updated content.

If the application reads the file only once at startup, the volume may update while the process keeps using old values. Having a new file on disk does not mean the configuration is activated.

### Environment variables

ConfigMaps/Secrets injected as container environment variables are set when the container starts. Updating the ConfigMap or Secret does not modify environment variables in a running process. Applying new values this way requires creating new Pods, usually via a rollout.

### `subPath`

Files mounted with `subPath` do not receive projected volume updates the way whole-directory mounts do. If file reload is needed, inspect mount behavior carefully and consider mounting the entire directory or triggering a rollout.

### Rollout when configuration changes

A common deployment pattern attaches a checksum of the ConfigMap/Secret to Pod template annotations. When config content changes, the checksum changes and the Deployment triggers a new rollout.

~~~yaml
spec:
  template:
    metadata:
      annotations:
        config-checksum: "sha256:REPLACE_WITH_GENERATED_HASH"
~~~

The checksum should be computed from configuration contents in the deployment pipeline. Never put plaintext secrets into annotations or logs just to compute a checksum; also consider whether a hash could leak information if values are guessable.

Rollouts replace processes with new Pods that read configuration at startup. There is a transition period where old and new Pods serve traffic simultaneously; the application must remain compatible while both versions coexist.

## 7. Last-Known-Good and Handling Reload Failures

### Never replace active configuration with a broken candidate

If YAML parsing fails, values exceed bounds, or a new connection pool cannot be created, never overwrite the active snapshot with a half-populated object or unexpected defaults.

Last-known-good pattern:

1. Keep the active snapshot running.
2. Fetch the new candidate.
3. Parse and validate everything.
4. Prepare required resources.
5. If all steps succeed, activate the candidate.
6. On failure, record the error and keep using the old snapshot per policy.

This prevents configuration errors from taking down the service immediately. However, retaining old configuration is not safe in all cases—for example, when a secret has been revoked or an old endpoint has been decommissioned. Fallback policy must depend on the category of configuration.

### Fail-open and fail-closed

- **Fail-open:** continue operating with old configuration or safe defaults when the new source fails. Suitable for low-risk settings, though it may retain outdated policies.
- **Fail-closed:** reject operations or halt components when safe configuration cannot be confirmed. Suitable for access permissions, security policies, or mandatory controls.

Do not apply a single fallback policy across all fields. For instance, a failure loading log levels can keep the old level; a failure loading updated access permissions may require failing closed.

### Distinguish load errors from apply errors

Telemetry should separate:

- Source unreachable.
- Download succeeded, parsing failed.
- Validation failed.
- Candidate valid, yet failed to initialize new resources.
- Activation succeeded, yet downstream subsystem has not applied it.

If only a generic `reload_failed` state exists, operators struggle to know whether to fix the file, permissions, network, or runtime resources.

## 8. Distributed Configuration: Multiple Instances, Multiple Timelines

### Eventual consistency

In a service running multiple replicas, each process can receive new configuration at a different time. During transition, instance A has version 42 while instance B still runs version 41. This is eventual consistency when the system guarantees instances will converge on the new version under normal source and network operation.

Never assume a single write to a configuration service takes effect simultaneously across all instances. Set propagation objectives, measure lag, and define behavior during mixed-version windows.

### When is stronger consistency needed?

Some settings tolerate gradual updates, such as log levels or cache limits. Yet settings affecting authorization, transactions, or data formats may require tighter coordination.

For example, if one application instance writes data in a new schema while another instance still reads only the old schema, the system can break. Safe rollout usually uses a multi-version compatibility strategy:

1. Deploy readers understanding both old and new formats.
2. Confirm all instances support the new format.
3. Enable writers or feature flags producing the new format.
4. After a transition window, remove legacy support.

This is the expand-and-contract strategy. It handles compatibility while multiple versions coexist.

### Version acknowledgment

Each instance can report its active version back to the control plane:

~~~json
{
  "instance": "api-7f8c9",
  "desiredVersion": 42,
  "loadedVersion": 42,
  "effectiveVersion": 42,
  "reloadState": "ACTIVE"
}
~~~

The control plane can determine:

- How many instances have applied the new version.
- Which instances are lagging or failing reload.
- Whether it is safe to proceed to the next rollout step.
- Whether rollback or alerting is needed.

Do not treat `loadedVersion` as sufficient if a subsystem caching its own values or resources still uses the old value. Add subsystem activation tracking where critical.

### Canary and staged rollouts

Configuration changes can be released in cohorts:

1. One instance or a small percentage receives the new version.
2. Monitor error rates, latency, saturation, and business metrics.
3. If healthy, expand rollout percentage.
4. On degradation, halt rollout or revert to the previous version.

Staged rollouts limit blast radius, but require configuration versions to coexist compatibly. For urgent security changes, faster propagation with fewer stages may be required.

## 9. Secret Rotation and Sensitive Configuration

Secrets have a distinct lifecycle because changing credentials can break active connections.

### Rotation with overlap windows

A safe process typically:

1. Provisions the new credential in the target system.
2. Publishes the new secret version.
3. Clients load and verify the new credential.
4. New connections switch to the new credential.
5. Confirm no clients remain on the old credential.
6. Revoke the old credential.

Revoking the old secret before all clients receive the new one causes request failures. Keeping the old secret too long increases security exposure. Set the overlap window according to propagation time and connection/session lifetimes.

### Never log secret values

Log versions, sources, and rotation status; never log tokens, passwords, private keys, or full Secret contents. When reporting errors, avoid printing full configuration objects that could contain sensitive information.

### Reloading connection pools and TLS contexts

When credentials or certificates change, applications may need new pools or contexts. Existing open connections do not automatically switch to new credentials. Define clearly:

- Which secret version do new connections use?
- How long are existing connections kept?
- Must old pools be drained?
- If creating the new pool fails, how long can the old pool stay in use?
- When can the old credential be revoked?

## 10. Feature Flags and Fast-Changing Configuration

Feature flags are commonly reloaded dynamically to toggle capabilities without redeploying. Yet flags are also policies directly affecting behavior.

### Snapshot per decision

A single request may evaluate multiple flags. If each check reads a different version, the request may traverse inconsistent execution paths. Capture a flag snapshot once per request or unit of business work.

For example, a checkout flow checks both `newPricing` and `newPaymentFlow`. If both flags must enable together to be valid, publish them as a group or combine them into a single flag to avoid invalid intermediate combinations.

### Flags need owners and removal dates

Temporary flags often outlive their intended lifespan. Every flag should record:

- Purpose and related ticket/decision.
- Responsible owner.
- Target user cohort or rollout criteria.
- Review or removal date.
- Safe default value.
- Metrics for evaluating results.

Once a feature stabilizes, remove the old branch and retire obsolete flags. Uncleaned flag repositories create combinatorial complexity and increase testing cost.

## 11. Observing and Operating Reloads

A good reload system informs operators what is happening without exposing sensitive data.

### Metrics to track

- `config_desired_version`: version the control plane intends to apply.
- `config_loaded_version`: version loaded and parsed by the process.
- `config_effective_version`: version actively used by runtime components.
- `config_reload_success_total` and `config_reload_failure_total`.
- `config_reload_duration_seconds`.
- `config_propagation_lag_seconds`.
- Number of unconverged instances or instances on last-known-good.

### Logs and audits

A useful reload log includes:

- Instance or service identifier.
- Old and new versions.
- Start and completion timestamps.
- Validation and activation outcomes.
- Error codes scrubbed of sensitive data.

Control-plane audit logs should record who published, which field groups changed, rationale, and before/after versions. Avoid logging plaintext secrets or dumping entire configurations.

### Alerts

Trigger alerts when:

- An instance fails to update past a propagation threshold.
- Reloads fail repeatedly.
- Instances span more than the allowed version spread.
- Critical security configuration stays on an old version.
- A reload coincides with unusual error or latency spikes.

## 12. Testing Consistency and Activation Timing

### Unit tests for parsers and validators

Verify:

- Missing required fields.
- Wrong data types or out-of-range values.
- Invalid cross-field relationships.
- Defaults and source precedence.
- Secrets omitted from error messages.

### Atomic publication tests

Create two snapshots with interrelated values and run concurrent requests during a reload. Each request must observe either the entire old version or the entire new version; never allow a mixed combination of fields if the spec requires consistent snapshots.

### Reload failure tests

Simulate corrupted files, unreachable source timeouts, permission denied, invalid candidates, and failed resource initialization. Verify last-known-good remains active per policy and failure states are observable.

### Multi-instance propagation tests

Run multiple replicas, publish a new version, and measure acknowledgment times per replica. Verify an instance reconnecting after missed events syncs to the latest version. Verify out-of-order events never regress the active version.

### Restart-required tests

For startup-only fields, changing the source while keeping old processes must not create the illusion that running processes use the new value. After rollout/restart, verify new processes report the expected version and values.

### Rollout compatibility tests

Test old and new application versions running concurrently during deployment. Pay special attention to schemas, message formats, feature flags, permissions, and secret rotation.

## 13. Dynamic Configuration Design Checklist

| Question | What must be defined |
|---|---|
| Which fields are reloadable? | List of reloadable vs. restart-required fields |
| What is the authoritative source? | File, config service, database, ConfigMap, or secret store |
| How are changes detected? | Polling, watch events, subscriptions, or admin action |
| How are candidates validated? | Types, ranges, cross-field constraints, and version compatibility |
| How are updates published? | Immutable snapshots, atomic references, or equivalent |
| Which version does a request use? | One snapshot per request/workflow |
| What happens on reload failure? | Last-known-good, fail-open, or fail-closed per field |
| How do multiple instances converge? | Version acknowledgment, propagation SLO, and retries |
| How do secrets rotate? | Overlap window, pool swap, confirmation, then revocation |
| How is it observed? | Versions, reload state, duration, lag, errors, and audits |
| How is it rolled back? | Prior version, data compatibility, and rollback-failure handling |

## 14. Common Misconceptions

**"The configuration file changed, so the app is already using the new value."** Incorrect. The process may not have detected, fetched, validated, or activated it in runtime components.

**"Watch events guarantee no missed updates."** False across many environments. Events can be lost or coalesced; subscribers must resynchronize versions from the authoritative source.

**"Mutating one field on the config object is good enough."** Unsafe with concurrent readers. Build a full candidate and publish a consistent snapshot.

**"`AtomicReference` synchronizes all instances."** Incorrect. It only swaps references within one process. Distributed systems require dedicated versioning, propagation, and acknowledgment.

**"Updating a ConfigMap updates container environment variables."** Incorrect. Environment variables are set at container startup; a restart or rollout is required for processes to receive new values.

**"On reload failure, just fall back to defaults."** Potentially dangerous. Defaults might widen access or remove safety limits. Fallback policies must be specified per configuration category.

**"Restarting is always the safest way to apply configuration."** Not always. Restarts can cause downtime, drop in-memory state, or trigger connection storms. Proper rollouts and readiness checks are needed.

**"All instances must switch configuration at the exact same instant."** Difficult to guarantee in distributed systems. Define propagation windows and design mixed-version compatibility; use tight coordination protocols only when business rules truly demand it.

## 15. Self-Check Questions

1. Distinguish desired configuration, loaded configuration, and effective configuration.
2. When is polling more suitable than watch events? Why must a subscriber resynchronize versions after reconnecting?
3. Why should you build a candidate and validate it before publishing a snapshot?
4. Which problem does `AtomicReference` solve within one process, and which problems does it not solve across multiple instances?
5. When should a long-running request acquire configuration to avoid reading mixed versions?
6. Why does updating an environment variable in a ConfigMap fail to update a running process?
7. For which kinds of configuration is last-known-good appropriate? When must a system fail closed?
8. What problem does an overlap window solve during secret rotation?
9. How do you know all replicas have applied a configuration version?
10. What tests prove that reloads never produce mixed state across two snapshots?

Dynamic reloading is reliable only when the system defines who owns configuration, which version is active, and what conditions permit switching to a new version. Validate candidates before publishing, use consistent snapshots per processing unit, track propagation across instances, and define explicit fallback/rollback rules. When a field cannot change safely at runtime, treat restarts or rollouts as an explicit part of the configuration lifecycle.
