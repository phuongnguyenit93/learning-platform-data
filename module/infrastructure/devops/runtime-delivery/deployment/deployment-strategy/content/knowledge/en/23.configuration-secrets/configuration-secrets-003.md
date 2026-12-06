# Evaluating Startup-Loaded vs. Dynamic Configuration Updates

> **Chapter:** Configuration and Secrets  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing deployment strategies Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners practice traffic shifting, health checks, release observability, ensuring data compatibility, and rollback on Kubernetes or cloud platforms.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish configuration read once at startup from configuration updated while the process is running.
2. Evaluate the impact of each approach on consistency, rollback capability, downtime, resources, and operational complexity.
3. Choose which configuration should be pinned per release, which can change dynamically, and which requires a restart.
4. Design a reload mechanism with validation, atomic apply, versioning, auditing, and rollback.
5. Understand update behavior for ConfigMaps, Secrets, environment variables, and mounted volumes on Kubernetes.
6. Rotate secrets/credentials without disrupting active connections or creating authentication gaps.
7. Manage configuration differences between stable and candidate during Rolling Update, Blue-Green, and Canary.
8. Establish observability to know which instance is running which config version.
9. Build a decision matrix and runbook for production configuration changes.

## 1. Why distinguish startup-loaded from dynamic configuration?

An application often receives configuration from environment variables, files, ConfigMaps, Secrets, service discovery, remote configuration services, or feature flag platforms. Although all are called configuration, each type has a different lifecycle and update behavior.

Some values are read once when the process starts, for example:

- The port an HTTP server binds to.
- The number of worker threads created at process start.
- The address or driver of a dependency initialized only once.
- Connection pool structures created at startup.
- Modules/plugins loaded into the runtime.

Some values can change while the process is running, for example:

- Feature flags.
- Rate limit thresholds.
- Reloadable routing rules.
- Lists of tenants enabled for a feature.
- Log verbosity levels.
- Certain timeouts or policies if the library supports safe updates.

If a startup-only value changes without a restart, the process may continue using the old value even though the file or ConfigMap changed. Conversely, restarting for every small change incurs extra rollouts, readiness waits, connection draining, and potential startup failures.

Both approaches have value. The right decision depends on configuration semantics, whether components can change safely, and consistency requirements across instances.

**Updating the configuration source does not mean the application has applied the new configuration.** At least four distinct moments must be separated: the source is updated, the data reaches the instance, the application validates it successfully, and the application actually switches to using the new version.

## 2. Separating three layers: source, delivery, and application

A configuration pipeline has three layers:

1. **Configuration source:** where desired values are stored, such as Git, ConfigMap, secret manager, or feature flag service.
2. **Delivery/distribution:** how configuration reaches the process, such as environment variables, file mounts, polling, watch streams, or push events.
3. **Application/reload:** how the application parses, validates, and swaps the active configuration.

Diagram:

```mermaid
flowchart LR
    S[Configuration source] --> D[Delivery / distribution]
    D --> P[Parse and validate]
    P --> G{Valid and compatible?}
    G -->|No| O[Keep current config and report error]
    G -->|Yes| A[Atomic apply]
    A --> V[Expose active config version]
```

For example, a successfully updated ConfigMap only proves the source changed. If the application reads the file once at startup, it still uses the old snapshot. If the application has a watcher but validation fails, it should retain the running config and report an error instead of partially applying it.

### 2.1. Milestones to track

| Milestone | Meaning | Evidence |
|---|---|---|
| Published | New configuration version is stored | Config revision/version |
| Delivered | Instance received the data | File/resource version or fetch success |
| Validated | Application parsed and checked successfully | Validation result |
| Applied | Runtime switched to the new configuration | Active config version |
| Converged | Instances in scope applied the desired version | Fleet-level status |
| Retired | Old version is no longer in use | Instance inventory and audit |

Do not mark a config rollout complete right when the ConfigMap/secret service API returns success. Confirm the application actually applied it.

## 3. Startup-loaded configuration

### 3.1. How it works

When the process starts:

1. The runtime receives environment variables, file mounts, or arguments.
2. The application reads and parses configuration.
3. Validation checks types, ranges, dependencies, and relationships between fields.
4. Components are initialized based on the configuration snapshot.
5. The process continues using that snapshot until the next start.

Pseudocode example:

```text
config = load_config_from_environment_and_files()
validate(config)

database_pool = create_database_pool(config.database)
http_server = create_http_server(config.listen_address)
worker_pool = create_workers(config.worker_count)

start(http_server, worker_pool)
```

If the configuration file changes after the load step, already-created objects do not change automatically. A restart or a dedicated reload mechanism is required.

### 3.2. Advantages

- **Simplicity:** configuration is read at one clear point in time.
- **Reproducibility:** the same image, config revision, and dependencies can reproduce an equivalent environment.
- **Fewer runtime states:** no need to handle multiple config versions simultaneously inside one process.
- **Early validation:** bad configuration can fail startup before the instance receives traffic.
- **Suited to initialization structures:** values affecting threads, listeners, plugins, or connection pools typically need reinitialization.
- **Easy to bind to releases:** config revisions can be recorded in the release manifest and deployed alongside the image.

### 3.3. Limitations

- Every change requires a restart or rollout.
- Can cause reconnects, connection draining, or cold caches.
- Small changes like log level may also require a deploy if there is no separate dynamic channel.
- If rollout is slow, the fleet may run multiple config versions for an extended time.
- Startup failure due to bad config can prevent rollouts from reaching readiness.
- Simultaneous restarts can cause load spikes on databases, secret managers, or downstream services.

### 3.4. When it is appropriate

Startup-loaded fits values that:

- Affect how the process initializes listeners, threads, runtime modules, or pools.
- Require synchronized release alongside the binary.
- Change infrequently and can be scheduled for rollout.
- Cannot be safely applied while requests are in flight.
- Need testing against an immutable config snapshot.
- Can alter semantics or security boundaries.

Examples: bind ports, database drivers, TLS listener setup, fixed startup worker counts, or protocol implementations.

## 4. Dynamic configuration

### 4.1. How it works

Dynamic configuration allows a process to receive a new configuration version without restarting the entire process. Typically, the application:

1. Polls or receives an event/watch from the source.
2. Downloads the new configuration snapshot.
3. Parses and validates the entire snapshot.
4. Checks compatibility with the current runtime.
5. Creates new objects/resources if needed.
6. Atomically swaps the active config reference.
7. Retains or closes old resources according to their lifecycle.
8. Records the applied version.

Example:

```text
candidate = fetch_config_revision()

parsed = parse(candidate)
validate(parsed)

runtime_state = prepare_runtime_state(parsed)
atomic_swap(active_state, runtime_state)

record_applied_version(candidate.version)
```

Atomic swap here means in-flight requests can finish with the old snapshot, while new requests use the new snapshot. Never let a single request read half its fields from old config and half from new config.

### 4.2. Advantages

- No process restart needed for supported changes.
- Reduces time to bring new policies/feature flags into effect.
- Allows rapid adjustment of rate limits, routing, or log levels.
- Useful for multi-tenant systems or frequently changing policies.
- Enables config rollback by switching back to the previous revision.
- Reduces image rollouts triggered merely to adjust a runtime value.

### 4.3. Limitations

- Higher complexity: must handle fetch, parse, validation, races, timeouts, and partial failures.
- Instances may apply config at different times.
- Some objects do not support changes after initialization.
- New config may be compatible with one process version but incompatible with another.
- Remote config service outages can leave instances holding stale config longer than expected.
- A bad reload can affect all requests immediately.
- Requires observability and auditing to know which revision each instance is using.

### 4.4. When it is appropriate

Dynamic configuration fits values with clear semantics that can be changed atomically while the runtime is active:

- Feature flags.
- Rate limit thresholds.
- Routing weights and allowlists.
- Log levels.
- Certain business rules.
- Retry or circuit breaker thresholds if the library supports safe updates.
- Tenant-level settings with clear schemas and validation.

Do not put every configuration into a dynamic system just because it is possible. Configuration changed at runtime must be designed like an API with a contract, versions, validation, and rollback.

## 5. Comparing startup-loaded and dynamic

| Criterion | Startup-loaded | Dynamic reload |
|---|---|---|
| When applied | At process startup | At runtime after validation |
| Requires restart | Yes when values change | No, if components support it |
| Code complexity | Usually lower | Higher |
| Intra-process consistency | Single snapshot for process lifetime | Old/new requests may coexist concurrently |
| Cross-Pod consistency | Follows rollout and readiness | Depends on distribution/convergence speed |
| Rollback | Roll back config then restart/rollout | Switch active revision back to previous version |
| Risks | Startup failures, rollout/restart impact | Partial apply, config skew, reload races |
| Observability | Release/config version at startup | Delivered and active version per instance |
| Best suited for | Listeners, pools, runtime init | Flags, policies, thresholds, routing |

There is no single best choice. A hybrid model works well: initialization config is pinned per release; reloadable policies are managed separately with versions and audits.

## 6. Classifying configuration before choosing a mechanism

Do not decide solely based on variable names. Ask what behavior the configuration controls and which components must be recreated when the value changes.

| Configuration group | Examples | Usually suitable application method |
|---|---|---|
| Process bootstrap | Listen address, runtime mode, plugin list | Startup-loaded |
| Resource initialization | Worker/thread count, pool size | Startup or reload with component recreation |
| Connection behavior | DB endpoint, TLS material, pool credentials | Needs dedicated lifecycle/rotation; can be dynamic if supported |
| Business policy | Thresholds, eligibility rules, limits | Dynamic if validation/versioning exists |
| Feature exposure | Feature flags, tenant allowlists | Dynamic with auditing and kill switch |
| Observability | Log level, sampling rate | Dynamic within safe bounds |
| Security identity | Signing keys, API credentials, certificates | Secret rotation with overlap and expiry |
| Protocol/schema | Message format, API compatibility | Bound to release/version; do not change arbitrarily |
| Emergency control | Disable feature, shed traffic | Dynamic kill switch with permissions and audit |

### 6.1. Dependent configurations

Some fields are valid only together. Examples:

- DB host, port, TLS mode, and credential.
- Min/max connection pool size.
- Timeout, retry count, and total request deadline.
- Rate limit threshold and burst capacity.
- A feature flag depending on a new schema.
- A certificate and private key forming a pair.

Do not update fields independently if they form a logical configuration unit. Publish a consistent snapshot or a revision bundle.

### 6.2. Distinguishing config, secret, and feature flag

- **Config:** operational values or business policies that are not necessarily secret.
- **Secret:** credentials, private keys, tokens, or data requiring protection.
- **Feature flag:** controls enabling/disabling behavior by cohort, tenant, or time.

Feature flags are usually a form of dynamic config, but require separate governance because they can alter exposure even when code does not change. Secrets require stricter access control, rotation, and auditing than ordinary config.

Do not store secrets in ConfigMaps or public config files just because the application reads files.

## 7. Environment variables, files, and remote configuration

### 7.1. Environment variables

Environment variables are typically read by the process at startup. When changing a Pod/Deployment environment, existing processes do not automatically receive the new values; new processes/Pods must be created.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v4
          env:
            - name: LOG_LEVEL
              value: "info"
            - name: MAX_CONNECTIONS
              value: "40"
```

When `LOG_LEVEL` or `MAX_CONNECTIONS` changes in the Pod template, the Deployment creates a new rollout according to its strategy. Modifying the environment of a running container directly is not a standard way to update configuration.

The advantage of env vars is simplicity and broad compatibility. Limitations include no default reload, awkward representation of nested config, and risk of exposing sensitive values through process inspection, diagnostic dumps, or logs if handled carelessly.

### 7.2. Configuration files

Files fit nested structures, many fields, and versioned snapshots.

An application can:

- Read once at startup.
- Poll modification/version.
- Watch directory/file changes.
- Receive a reload signal.
- Load the new file and atomically swap the active snapshot.

If a file is modified in place while a process reads it, the application might see a partially written file. A safer approach is writing the complete new file, validating, and performing an atomic rename/swap per filesystem semantics; test how actual volume mounts behave.

### 7.3. Remote configuration service

A remote service can provide:

- Versioned configuration.
- Watch/stream notifications.
- Polling with ETag/revision.
- Targeting by environment/tenant/cohort.
- Approvals, auditing, and rollback.
- Server-side policy validation.

Applications must define behavior when the remote service is unreachable:

- Retain last-known-good config.
- Do not apply unvalidated snapshots.
- Alert on stale config past a threshold.
- Do not block all requests just because the config service has a transient error.
- Have a safe startup fallback or fail closed depending on the config type.

For security policies, failing closed may be necessary. For log verbosity, keeping last-known-good is usually more appropriate. Do not use a single fallback policy for every field.

## 8. Kubernetes ConfigMap and Secret

### 8.1. ConfigMap

ConfigMaps store non-sensitive configuration. They can be supplied to Pods as:

- Environment variables.
- Files in a volume.
- Arguments/commands.
- API lookups from an application or controller.

Volume mount example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api-config
  namespace: production
data:
  app.yaml: |
    log_level: info
    request_timeout: 2s
    max_connections: 40
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v4
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: catalog-api-config
```

ConfigMap volumes are updated by Kubernetes via eventual propagation when the object changes, but the application still must reload the file to apply it dynamically. Do not assume an API update means every process is immediately reading the new version.

### 8.2. Secret

Kubernetes Secrets deliver sensitive data to Pods. Secrets can be mounted as files or injected via environment variables.

Notes:

- Secrets are not encrypted automatically in every cluster configuration; enable proper encryption at rest and control access permissions.
- Base64 in YAML is not encryption.
- Secrets via environment variables are usually a snapshot at process start.
- Secret volumes can be updated via projection, but the process must re-read the file; how the application holds file descriptors can affect results.
- Mounting via `subPath` does not receive automatic updates like standard volume projection.
- Verify the exact behavior of the CSI driver or external secret integration in use.

Do not commit real secrets to Git or place secret values in examples, logs, or pipeline output.

### 8.3. ConfigMap/Secret updates do not automatically restart Pods

If the application only reads env vars at startup, updating a ConfigMap/Secret does not change the env of running processes. A common pattern is placing a config checksum/revision in the Pod template annotation so the Deployment triggers a new rollout.

Illustrative example:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256-of-rendered-config"
```

The checksum must be computed from the rendered configuration content in the pipeline or GitOps controller. When content changes, the annotation changes and the Pod template changes. Do not hard-code a fixed checksum.

### 8.4. When to use volume reload vs. rollout?

- Use volume reload if the application supports safe dynamic parsing, validation, and application.
- Use Pod rollout if config is startup-only or components require recreation.
- Use a controller/operator if revision synchronization, restarts, and status across multiple resources are needed.
- Use external secrets/CSI if the organization has centralized secret management; verify the driver's refresh and rotation behavior.

## 9. Designing a safe dynamic reload

### 9.1. Parse and validate the entire snapshot

Do not update fields one by one during parsing. Load and validate the entire snapshot:

- Data types.
- Required/optional fields.
- Ranges and formats.
- Cross-field constraints.
- Compatibility with the application version.
- References to dependencies/secrets.
- Policy and authorization.

If a required field is invalid, keep the running config and report an error. Do not apply the valid subset and discard the rest if they are logically coupled.

### 9.2. Atomic apply

Safe pattern:

1. Read the new revision.
2. Parse into an immutable object.
3. Validate.
4. Prepare new resources if needed.
5. Atomically swap the active pointer/reference.
6. In-flight requests use the old snapshot until completion.
7. Close old resources once no consumers remain.
8. Record the applied revision.

Do not mutate a shared config object while multiple goroutines/threads are reading it without explicit synchronization.

### 9.3. Reload failure

If reload fails:

- Retain last-known-good.
- Record the config revision and the validation/fetch failure reason.
- Increment the reload failure metric.
- Avoid overly tight retry loops.
- Alert if the active version becomes too stale.
- Do not log secret values or entire sensitive payloads.

If the new config could expose data or open unauthorized access, policy may require failing closed for the relevant feature/operation rather than keeping old behavior. This decision must be defined per config category.

### 9.4. Convergence across multiple instances

Each Pod may receive revisions at different times. Track:

- Desired config revision.
- Delivered revision.
- Validated revision.
- Applied revision.
- Timestamp of application.
- Error state and last-known-good.
- Maximum config skew policy.

For changes that can fail under version skew, promote the release only after enough instances in scope have applied the compatible revision. You can use staged rollouts or config targeting by app version.

## 10. Configuration compatibility between old and new application versions

During Rolling Update or Canary, stable and candidate may read from the same configuration source. A new field or new semantics can cause the old app to crash or misinterpret values.

### 10.1. Versioning configuration schemas

Example:

```yaml
config_schema_version: 2
request:
  timeout: 2s
  retry:
    max_attempts: 3
features:
  new_search_path: false
```

Schema versioning helps the application select the right decoder and validation. Do not increment the version on every minor change if compatibility rules allow it; however, when semantics become incompatible, version the schema or provide an adapter.

### 10.2. Compatibility matrix

| Config revision | App v1 | App v2 | How to handle |
|---|---|---|---|
| Config v1 | Readable | Readable if adapter exists | Baseline |
| Config v2 adding only optional fields | Readable if unknown fields are ignored | Readable | Can coexist |
| Config v2 changing field type/semantics | May fail or misinterpret | Readable | Separate revisions or roll out app first |
| Config v3 removing old fields | May fail | Readable | Release only after no old app remains |
| Config with flag enabling new code path | May not be supported | Supported | Target by app version |

### 10.3. Safe config schema change procedure

A safe procedure:

1. Release a bridge app capable of reading both old and new config.
2. Introduce the new config while keeping the old behavior.
3. Verify all required instances support the new schema.
4. Enable the new behavior by cohort/feature flag if appropriate.
5. Observe metrics and compatibility.
6. Remove old fields only after no app/worker needs them and the rollback window ends.

Do not enable a flag with new semantics on shared config if stable does not support it yet. Fast config delivery does not make code compatibility appear automatically.

## 11. Secret rotation and credential lifecycle

### 11.1. Why is rotation different from normal config reload?

Credentials may be held by already-initialized components:

- Database connection pools.
- HTTP clients or SDKs.
- TLS listeners.
- Message broker connections.
- Signed token verifiers.
- External API clients.

Updating a secret file does not necessarily update credentials copied into memory or used to establish current connections. You may need to recreate pools/clients or let old connections terminate.

### 11.2. Rotation with overlap

A rotation procedure typically has these phases:

1. Create a new credential with equivalent permissions and an appropriate expiration.
2. Provide the new credential to the application.
3. Reload or roll out so instances begin using the new credential.
4. Verify new authentication succeeds across the fleet.
5. Monitor old connections/clients being replaced.
6. Revoke the old credential once no consumers use it.
7. Confirm auditing and rotation policy completion.

Diagram:

```mermaid
flowchart TD
    A[Old credential active] --> B[Create new credential]
    B --> C[Distribute new credential]
    C --> D[Instance reload or rollout]
    D --> E{Whole fleet using new credential?}
    E -->|No| F[Keep both credentials and investigate]
    F --> D
    E -->|Yes| G[Drain old connections]
    G --> H[Revoke old credential]
    H --> I[Post-rotation monitoring]
```

If the provider does not support two simultaneous credentials, a special plan is needed such as a maintenance window, dual principals, proxy credentials, or per-service switches. Do not revoke the old credential before confirming the application has switched over.

### 11.3. TLS certificate rotation

TLS certificates introduce additional concerns:

- Certificate chain and trust bundle.
- Private key/certificate must form a matching pair.
- Listeners may need reload or restart.
- Existing client connections may continue using the old TLS session/context.
- New clients must trust the new CA/certificate.
- Certificate overlap and expiry must be monitored.

When changing CAs, a phase trusting both old and new CAs is usually required before switching certificates, after which the old trust is removed. Do not remove the old trust anchor before all clients have migrated.

### 11.4. Do not log secrets during reload

Logs should record only metadata:

- Secret reference/version.
- Rotation operation ID.
- Instance ID/release ID.
- Success/failure.
- Credential type and application timestamp.

Do not log secret values, tokens, private keys, connection strings containing passwords, or Authorization headers.

## 12. Rolling back configuration

### 12.1. Rolling back dynamic config

If a new config revision causes errors:

1. Identify the applied revision and instance scope.
2. Switch the desired revision back to last-known-good.
3. Confirm instances receive and apply the rollback revision.
4. Monitor convergence and health.
5. Keep an audit record of the faulty revision and rollback.
6. Investigate why validation or tests did not catch it.

Config rollback is safe only if the old version remains compatible with the running application version and state created by the new config.

### 12.2. Rolling back startup-loaded config

If configuration is loaded at startup:

1. Revert the config revision or release manifest.
2. Create a new rollout so Pods start with the old config.
3. Monitor readiness, connection draining, and capacity.
4. Confirm all Pods run the desired config version.
5. Check whether state/data created while the new config was active remains compatible.

Do not merely revert a ConfigMap and consider the job done if processes have not restarted.

### 12.3. Rollback may not undo state

A config change can trigger actions with side effects:

- Enabling migrations or background jobs.
- Changing routing so events are sent to a different system.
- Enabling a feature that writes new schema data.
- Changing retention or purging caches.
- Changing permissions or revoking credentials.

Reverting config does not automatically reverse these side effects. Compensation, reverse migration, or a forward fix per the runbook is needed.

## 13. Coordinating configuration with Recreate, Rolling Update, Blue-Green, and Canary

### 13.1. Recreate

Recreate stops the old version before the new version runs. Startup-loaded config can be updated together with the image, but downtime must be accepted and startup verified. If config is invalid, the service may fail to become Ready.

Recommended:

- Validate config before stopping the old version.
- Pin config revision in the release manifest.
- Check dependency/secret existence.
- Keep rollback artifacts and old config.
- Confirm new processes actually apply the desired config version.

### 13.2. Rolling Update

Old and new Pods coexist. Ensure:

- New config remains readable by old Pods if the source is shared.
- Do not delete old fields while old Pods are still running.
- Dynamic config does not enable candidate code paths on stable.
- Config snapshots are scoped to app version or cohort when semantics differ.
- Config rollout and image rollout occur in a compatible order.
- Readiness reflects that required config has been loaded and validated.

If shared config changes before rolling out the bridge app, old Pods may crash-loop. If the app changes before new config is ready, new Pods may fail to become Ready.

### 13.3. Blue-Green

Blue and Green can share a config source or use two separate revisions. Decide clearly:

- Does Blue keep old config for rollback, or receive dynamic updates too?
- Does Green need new config right from startup?
- Can shared config alter Blue's behavior unexpectedly?
- Do feature flags target by deployment color/version?
- When rolling traffic back to Blue, can Blue read state/config written by Green?

For releases needing fast rollback, keeping Blue on a tested config snapshot is often more predictable. Still, verify state/data written by Green remains compatible.

### 13.4. Canary

Canary typically needs config scoped by candidate/cohort:

- Candidate may use its own feature flags.
- Routing weights should be tied to release IDs.
- New config should not turn on unexpectedly on stable.
- Dynamic policies must support targeting by app version or cohort.
- Track applied config version alongside application version.
- On rollback, turn off exposure and revert related config in a safe order.

A shared dynamic config can make 100% of Pods change behavior even when only 5% of traffic routes to the candidate. That is a failure to isolate config scope from traffic scope.

## 14. Observability for the configuration lifecycle

Monitor both the configuration source and runtime state:

| Metric/event | Meaning |
|---|---|
| Desired config revision | Desired source version |
| Delivered revision | Version received by instance |
| Active/applied revision | Version currently used by the process |
| Config age | Time since the last apply |
| Reload success/failure | Reload outcome |
| Validation error count | Why config was rejected |
| Fleet convergence | Percentage of instances that applied the desired revision |
| Config skew | Number of coexisting config versions |
| Restart due to config | Number of Pod restarts caused by config changes |
| Secret rotation status | Progress of instances adopting the new credential |
| Credential expiry | Time remaining before secret/certificate expires |
| Last-known-good revision | Retained fallback version |
| Config fetch latency/error | Health of the config service |
| Rollback count | Number of reversions to a previous revision |

### 14.1. Safe logging

You can log:

```json
{
  "service": "catalog-api",
  "instance": "catalog-api-7c8d9",
  "app_version": "v4.2.0",
  "config_revision": "cfg-184",
  "config_schema_version": 2,
  "event": "config_applied",
  "result": "success"
}
```

Do not log secret values or full configurations if they could contain sensitive information. Log only the field names/reasons needed for investigation.

### 14.2. Useful alerts

- Fleet fails to converge within the allowed time.
- Some Pods have been running an old config revision for too long.
- Reload failures spike.
- Config fetch service is unreachable.
- Validation errors after publish.
- Secrets/certificates are nearing expiration.
- Old credentials are still used past the rotation deadline.
- Config skew between stable/candidate exceeds compatibility policy.
- New config pushes error/latency/business metrics past guardrails.

### 14.3. Avoiding high cardinality and data exposure

Do not put raw config values, user IDs, tokens, or full config JSON into metric labels. Use revision IDs or bounded config types. For tenant targeting, consider controlled logging rather than tenant labels on every metric.

## 15. Practical example: changing request timeout and rotating database credentials

### 15.1. Context

Catalog API runs 6 Pods. Current configuration:

- Request timeout: 2 seconds.
- Database pool max: 40 connections per Pod.
- Database credential A.
- Feature flag `new_catalog_query` is off.

The release needs to increase request timeout to 2.5 seconds, enable the new query path for 10% of tenants, and rotate credentials to B.

### 15.2. Classifying changes

| Change | Type | How to apply |
|---|---|---|
| Request timeout | Runtime policy if middleware supports reload | Dynamic snapshot |
| Pool size | May require pool recreation | Reload with drain or startup rollout |
| Database credential | Secret rotation | Overlap A/B, recreate connection pool |
| Feature flag | Dynamic targeting | Enable by cohort |
| Driver/database endpoint | Bootstrap/dependency init | Startup-loaded or rollout |

Do not lump everything into one file and reload blindly. Each component has its own lifecycle.

### 15.3. Sequence

1. Verify the database supports credentials A and B coexisting.
2. Create credential B with equivalent least-privilege permissions.
3. Provide Secret reference/version B to the candidate.
4. Deploy the bridge app supporting credential rotation and the new config schema.
5. Confirm the candidate can open new connections using B.
6. Keep connections using A while draining the pool per policy.
7. Set the new request timeout below upstream/client deadline limits.
8. Enable the feature flag for a stable selection of 10% of tenants.
9. Monitor query latency, errors, DB connection count, and business results.
10. If guardrails pass, expand the cohort incrementally.
11. Once the whole fleet stops using A, revoke A.
12. If the candidate fails, turn off the flag/revert timeout and roll back app/config per the compatibility matrix.

### 15.4. Stop criteria

Pause or roll back if:

- The candidate cannot connect with B.
- Connection pools spike or fail to release A connections.
- Config versions do not converge.
- The new query path produces wrong results or increases errors.
- Request timeout exceeds the end-to-end deadline.
- Stable mistakenly receives the candidate's feature flag.
- Credential A is revoked while instances are still using it.

## 16. Common mistakes

1. **Editing a ConfigMap and assuming processes changed config.** Processes may read only at startup; check the active revision or restart.
2. **Using env vars for dynamic updates.** Running process environments do not change automatically; use a reload channel or rollout.
3. **Watching a file and mutating config field by field.** Requests can see half-old, half-new state; validate the snapshot and swap atomically.
4. **Applying new config before validating.** One bad value can break the whole fleet; validate first and keep last-known-good.
5. **Not distinguishing delivered from applied.** The file updated, but the process has not reloaded; track the active version.
6. **Using ConfigMaps to store passwords.** ConfigMaps are not for secrets; move to an appropriate secret manager.
7. **Assuming Base64 Secrets are encrypted.** Base64 is only encoding; enable encryption at rest and RBAC.
8. **Using `subPath` and waiting for the file to auto-update.** `subPath` mounts do not receive updates like standard volume projection; choose a suitable mount method.
9. **Reloading certificates without recreating the TLS context.** Listeners still use old keys/certs; check TLS stack lifecycle.
10. **Revoking old credentials immediately after publishing new ones.** Old pools/connections still use credential A; verify the fleet and drain connections first.
11. **Shared config enabling candidate behavior on stable.** Scope by app version/cohort and maintain compatibility.
12. **Not versioning config schemas.** Old apps may misinterpret new fields; maintain schema versions and a compatibility matrix.
13. **Remote config service errors causing the app to fail every request.** Define last-known-good/fail-closed per config type.
14. **Retrying fetch/reload too aggressively.** Causes load and log storms; use backoff, jitter, and retry limits.
15. **No rollback for dynamic config.** Faulty revisions spread quickly; keep prior revisions and support audited reversions.
16. **Rolling back files while forgetting side effects.** Jobs, routing, or data already changed; a separate compensation/runbook is needed.
17. **Not tracking config skew across Pods.** The fleet runs varying policies longer than expected; set convergence deadlines and alerts.
18. **Leaving feature flags around forever.** Increases code branches and obscures default behavior; set owners, expiry, and cleanup plans.

## 17. Checklist for choosing a config update mechanism

| Question | If yes | Usually suitable approach |
|---|---|---|
| Does the value affect listeners/threads/plugins at start? | Runtime objects need reinitialization | Startup-loaded + rollout |
| Does the component support atomic changes? | Safe reload API exists | Dynamic config |
| Can in-flight requests use the old snapshot? | Yes | Atomic snapshot swap |
| Do fields need to change together? | Yes | Versioned config bundle |
| Can the old app read the new schema? | No | Separate revisions / roll out app first |
| Does the config contain credentials? | Yes | Secret manager and rotation workflow |
| Is the credential used by a connection pool? | Yes | Overlap, recreate/drain pool, verify then revoke |
| Need to change behavior by tenant/cohort? | Yes | Dynamic targeting / feature flag |
| Might the config service be unavailable? | Yes | Last-known-good or fail-closed per policy |
| Need fast rollback? | Yes | Versioned revision and audited revert |
| Do multiple Pods need to apply it together? | Yes | Fleet convergence and skew guardrails |
| Does the change have side effects? | Yes | Runbook compensation / forward recovery |

## 18. Self-check questions

**Question 1.** Why does updating an environment variable in a Deployment not change the value inside a running process?

*Suggested answer:* Environment variables are received by the process at startup. Changing the Pod template creates a new process; old processes do not automatically inherit the new environment.

**Question 2.** A ConfigMap volume has updated, yet the application still uses the old value. Why might this happen?

*Suggested answer:* Kubernetes delivered the file, but the application only reads at startup or its watcher is not working. Check both delivered and applied revisions.

**Question 3.** Why should dynamic reload use snapshots and atomic swaps?

*Suggested answer:* So requests do not see half-old and half-new config. The snapshot is validated completely, then the active reference is swapped in one step.

**Question 4.** When should startup-loaded be chosen over dynamic?

*Suggested answer:* When values affect listeners, threads, plugins, pools, or components that need recreation; when semantics must be tied to a release and cannot safely change mid-runtime.

**Question 5.** Why should old credentials not be revoked immediately after publishing new ones?

*Suggested answer:* Some instances or connection pools still use the old credential. Overlap, reload/rollout, fleet-wide verification, and connection draining are required before revocation.

**Question 6.** Does mounting a Secret as a volume automatically make the application use the new value?

*Suggested answer:* No. Volume projection can update the file per Kubernetes/driver mechanics, but the process must re-read and apply it. `subPath` mounts behave differently.

**Question 7.** Why can a shared dynamic config break a 5% Canary?

*Suggested answer:* If the change applies across all Pods, 100% of the fleet can change behavior even though only 5% of traffic is routed to the candidate. Config must be scoped by version/cohort.

**Question 8.** When rolling back config, why check for side effects?

*Suggested answer:* The new config may have triggered jobs, routing, migrations, or data changes. Reverting values does not automatically undo actions that already occurred.

## Conclusion

Startup-loaded and dynamic configuration solve two different needs. Startup-loaded suits values that govern how a process initializes and must stay tightly bound to a release; dynamic reload suits policies that can change safely at runtime, but requires versioning, validation, atomic apply, convergence, and rollback.

Classify each field by its lifecycle rather than choosing a single mechanism for the whole config file. In Kubernetes, remember that an updated ConfigMap/Secret does not mean processes applied it; environment variables require a new process, while mounted files require proper application reloading. Secret rotation requires credential overlap, fleet-wide migration, and draining old resources before revocation. In every rollout strategy, track the application version alongside the active config revision to prevent config skew and ensure stable and candidate only receive tested behavior.
