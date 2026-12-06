# Verifying Configuration Distribution to All Instances and Detecting Partial Updates

A configuration change can be saved successfully in the control plane without reaching every running instance. Some Pods may have received the new revision while others still hold old values; one region reloaded the secret while another region has not updated yet; or the configuration file inside the container changed while the application still uses values cached in memory. If operations checks only the ConfigMap, Secret, or central admin console, the team may assume the whole system updated while the fleet is running multiple different configurations.

This lesson belongs to the **Configuration and Secrets** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. It guides verifying that configuration has been distributed and loaded across all instances, detecting partial updates or configuration skew, designing revisions/acknowledgements, observing status per Pod and region, handling failed updates, and controlling secret rotation on Kubernetes or cloud platforms.

## 1. Distinguishing saved, distributed, and applied configuration

Configuration passes through multiple layers before actually affecting service behavior:

1. An operator or pipeline creates a new revision at the configuration source.
2. The control plane stores and publishes the revision.
3. An agent, kubelet, sidecar, or application client receives the change.
4. Files, environments, or remote configuration caches are updated.
5. The application reads and validates the new values.
6. The application applies the configuration to the runtime.
7. The instance reports receiving the revision and operates with that configuration.

These states are not equivalent:

| State | Meaning | Evidence |
| --- | --- | --- |
| Published | Revision is stored at the central source | Config version/revision in the control plane |
| Delivered | Distribution mechanism sent the revision to the instance/agent | Delivery status, watch event, or agent acknowledgement |
| Mounted/available | File or environment containing the new config is present | File metadata, mounted revision, or Pod template |
| Loaded | Process read and parsed the new configuration | Application-reported loaded revision |
| Applied | Runtime switched to using the new configuration | Active revision and behavior/health checks |
| Acknowledged | Instance confirmed it applied the revision | Ack record with instance ID and timestamp |

A ConfigMap with a new `resourceVersion` does not prove all processes reloaded. A Secret mounted as a new file likewise does not prove the application read the file. Measure up to the **Applied** state if the goal is confirming runtime behavior.

## 2. Why might a configuration update reach only part of the fleet?

Common causes include:

- Pods were not restarted, so environment variables retain values from container startup.
- ConfigMap/Secret was mounted via `subPath`, so mounted content does not auto-update like regular volumes.
- Kubelet has not synced the projected volume yet; updates can have latency.
- The application does not watch files, poll remote config, or caches old values in memory.
- The file changed, but the watcher tracks the old inode/file and missed the replace event.
- One replica cannot reach the config service or secret provider.
- The agent/sidecar crashed, disconnected, or lacks permissions.
- One region/cluster has a network partition or different policies.
- Rollout is paused, new Pods cannot schedule, or readiness gates failed.
- Multiple configuration sources have different precedence and one overrides the new value.
- Secret rotation replaced the credential at the provider, but connection pools still hold sessions authenticated with the old credential.
- An instance runs an application version that does not understand the new schema/config revision.
- Another pipeline wrote a newer revision while rollout was underway.

Therefore, monitor status per instance and compare against the desired revision. Do not infer that "published" means "applied system-wide".

## 3. Identifying the authoritative configuration source and revision

Before distributing, know the source of truth for each configuration group:

- ConfigMaps, manifests, or Helm values in Kubernetes.
- Secret manager or cloud provider secret store.
- Remote configuration service/feature flag platform.
- Files packaged with the artifact.
- Environment variables injected by Deployment/Job.
- Service discovery or service mesh control plane.
- Database-backed configuration.

Do not allow the same key to be edited manually across multiple sources without clear precedence. If local files, environment variables, and remote config all define `PAYMENT_TIMEOUT`, define which source wins and how to detect overrides.

### Every change should have an identifying revision

A config revision should include metadata:

| Field | Purpose |
| --- | --- |
| `config_name` | Name of the configuration set |
| `revision` | Immutable version or monotonically increasing sequence |
| `environment` | Target environment |
| `scope` | Service, namespace, cluster, region, or tenant |
| `schema_version` | Configuration structure version |
| `created_at` | Creation timestamp |
| `created_by` | Pipeline/actor creating the change |
| `change_id` | Ticket/release/change record |
| `content_digest` | Verifies content was not altered unintentionally; manage appropriately for sensitive data |
| `status` | Draft, published, deploying, applied, superseded, or failed |

Prefer immutable revision IDs rather than relying solely on timestamps. Timestamps can skew across systems and are insufficient to distinguish two revisions created closely together.

Do not put secret values into revision labels, logs, or metrics. For secrets, use version IDs/opaque revisions issued by the secret manager. If using digests, assess the risk of guessing low-entropy secrets; do not expose checksums that could aid dictionary attacks.

## 4. Distinguishing static config, dynamic config, and secrets

Not all configuration types share the same distribution or reload mechanism.

| Type | Examples | Common application method | Partial update risk |
| --- | --- | --- | --- |
| Build-time/static | Compile-time endpoints, bundled features | Build a new artifact | Old instances need a new rollout |
| Environment variable | DB host, pool size, log level | Read at process/container start | Running processes do not automatically pick up new values |
| Mounted file | YAML/JSON/TOML, certificates | Volume/projected volume, file watcher, or reload | File may be new while process has not reloaded |
| Remote dynamic config | Feature flags, timeouts, rate limits | Watch/stream/poll and runtime apply | Instances may receive revisions at different times |
| Secret | Passwords, API keys, private keys | Secret volume, external secret provider, or secret agent | Credential rotation may skew between app and provider |
| Service discovery | Endpoints, cluster membership | DNS, registry, mesh control plane | Caches/connections may retain old endpoints |

For changes requiring process restarts, treat the config update as a rollout. For dynamic config, require validation, atomic apply, and active revision reporting.

## 5. Kubernetes ConfigMap and Secret: semantics to know

Kubernetes provides multiple ways to inject ConfigMaps/Secrets into containers. The method chosen directly affects update behavior.

### Environment variables

When a ConfigMap or Secret is referenced via `env`/`envFrom`, values are injected into the container environment at container creation. Modifying the source object does not automatically update environment variables in running processes. New Pods must be created for processes to pick up new values.

### Standard volume mounts

ConfigMaps/Secrets mounted as regular volumes can be updated by kubelet after a delay. Timing depends on kubelet's sync and caching mechanisms. The application must still re-read the file or watch for changes to apply new values.

### `subPath`

ConfigMap/Secret files mounted via `subPath` do not receive automatic updates like regular volume mounts. If updates are needed, Pods must be restarted or another verified mount/reload mechanism must be used.

### Process cache

Even after a file inside the container changes, the process may still hold the old configuration in memory. Check the active config revision reported by the application, not just whether the file exists.

### Secrets are not a complete secret manager

Kubernetes Secrets distribute sensitive data to workloads, but require RBAC, encryption at rest, auditing, and restricted read permissions. Values in manifests/outputs can leak if printed to terminals or logs. Do not run commands exporting full Secrets as YAML into shared logs to verify updates; check metadata/versions and application status in ways that do not display secret contents.

## 6. Designing immutable revisions and configuration rollouts

A reliable approach is creating a new immutable revision instead of editing a shared object in place and hoping all instances update at once.

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-r42
  namespace: checkout
  labels:
    app: checkout-api
    config-revision: "42"
immutable: true
data:
  application.yaml: |
    requestTimeoutMs: 1800
    pricingEndpoint: http://pricing.checkout.svc
    cacheTtlSeconds: 120
~~~

Deployment referencing a specific revision:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  template:
    metadata:
      annotations:
        config.example.com/revision: "42"
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v5
          volumeMounts:
            - name: app-config
              mountPath: /etc/checkout
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: checkout-config-r42
~~~

This example illustrates an immutable ConfigMap and a revision-tagged Pod template. When the revision changes, updating the reference/annotation in the Pod template triggers a new rollout. `immutable: true` protects the object from in-place edits; a new revision object must be created when configuration changes.

For Secrets, use versioned names/references or external secret provider revisions. Avoid placing secret values in annotations or labels. If pipelines use checksums to trigger rollouts, store only safe metadata and evaluate risks of leaking information via hashes.

### Benefits of immutable revisions

- Clear identification of which Pod uses which revision.
- Easy comparison between desired state and observed state.
- Prevents an object from being edited while some Pods are starting.
- Enables reverting to an old revision if still compatible and unrevoked.
- Easy auditing of change records and authors.
- Supports canarying config on a subset of Pods before fleet-wide rollout.

Do not keep revisions containing old secrets forever. Retention must balance rollback capability with credential revocation and security policies.

## 7. Phased configuration distribution workflow

A controlled process typically includes:

1. **Prepare:** create the revision, run schema validation, and check policies.
2. **Compatibility check:** confirm current application versions understand the new config.
3. **Canary:** distribute to a small group of Pods/regions/tenants.
4. **Observe:** confirm instances loaded and applied the right revision; check behavior.
5. **Expand:** roll out to remaining groups in batches.
6. **Converge:** reconcile inventory, ensuring every target instance applied it.
7. **Close:** record revision, evidence, exceptions, and completion status.

If one batch fails to converge, pause the next batch. Do not keep rolling out simply because the control plane published the new revision.

### Distribution diagram

~~~text
Create config revision R42
          |
          v
Validate schema / policy
          |
          v
Canary instances receive R42
          |
          v
Check loaded + applied revision
          |
      +---+---+
      |       |
      v       v
    PASS     FAIL
      |       |
      v       v
Expand to   Hold / repair /
next batch  rollback config
      |
      v
Compare every target instance
      |
      v
All targets applied R42?
      |
      v
Close configuration rollout
~~~

## 8. Confirming distribution to all instances

To detect partial updates, maintain a list of target instances and each instance's observed state.

For each Pod/VM/agent, track:

- Instance ID or Pod UID.
- Service, namespace, cluster, and region.
- Application version.
- Desired config revision.
- Delivered revision.
- Loaded revision.
- Active/applied revision.
- Receipt and application timestamps.
- Validation result.
- Error reason or stale status.

### Desired revision vs. observed revision

This is the core comparison:

| Instance | Desired | Loaded | Applied | Conclusion |
| --- | --- | --- | --- | --- |
| checkout-7d8a | R42 | R42 | R42 | Converged |
| checkout-91bc | R42 | R42 | R41 | New file present, but process has not applied it |
| checkout-a2f1 | R42 | R41 | R41 | Has not received revision yet |
| checkout-c3e9 | R42 | R42 | Error | Parse/validation/apply failed |
| checkout-e4d0 | R42 | Unknown | Unknown | Lost telemetry or instance not reporting status |

Do not treat Unknown as success. Verify whether the instance is still running, whether telemetry is lost, and whether the config agent is connected.

### Coverage and convergence

You can calculate the proportion of instances that applied the revision:

$$
\text{Applied coverage} =
\frac{\text{Number of target instances that applied revision}}{\text{Total number of active target instances}}
\times 100\%
$$

For example, out of 50 target Pods, 48 report Applied R42; coverage is 96%. If the release requires all replicas on the same revision, 96% is not a PASS. The remaining two Pods must be investigated rather than ignored by looking only at the aggregate percentage.

If an autoscaler creates new Pods during rollout, the target inventory must update according to desired replicas/selectors. New Pods must receive the active revision before becoming Ready.

## 9. Acknowledgements from the application

Agent delivery acknowledgement only indicates that the agent received the data. To verify configuration actually took effect, the application should report the revision currently used by the process.

An internal status endpoint can return:

~~~json
{
  "instance_id": "checkout-7d8a",
  "application_version": "v5.2.1",
  "desired_config_revision": "42",
  "loaded_config_revision": "42",
  "active_config_revision": "42",
  "config_status": "applied",
  "last_config_apply_at": "2026-11-30T08:30:00Z"
}
~~~

Do not include config contents or secret values in this endpoint. Return only revision IDs, status, and safe metadata. The endpoint must be protected by network/auth policies and must not expose internal details to unauthorized callers.

### When should the application acknowledge?

Acknowledge Applied only after:

1. Receiving the exact revision.
2. Parsing and validating the entire configuration.
3. Checking required dependencies/credentials.
4. Creating required new resources.
5. Atomically switching the runtime to the new configuration.
6. Running quick post-apply sanity checks.

If the process only received an event without reloading connection pools or clients yet, status must be `Loaded`/`PendingApply`, not `Applied`.

## 10. Atomic configuration application inside the process

Applications should not update individual fields read concurrently by requests without synchronization. A request could observe half old configuration and half new configuration, causing inconsistent state.

Safe pattern:

1. Read the entire new revision into a separate object.
2. Parse and validate the whole object.
3. Initialize new clients/pools if required by the configuration.
4. Run quick checks against the new resources.
5. Swap the active reference/config snapshot in an atomic operation or proper synchronization mechanism.
6. Let in-flight requests finish with the old snapshot if needed.
7. Close old resources after a drain period.
8. Report Applied for the new revision.

If any required step fails, keep the active snapshot and report `ApplyFailed`. Never let a process run with a partially applied new configuration.

### Pseudocode example

~~~text
on_config_revision(revision):
    candidate = fetch_complete_revision(revision)
    parsed = parse(candidate)
    validate_schema(parsed)
    validate_policy(parsed)

    new_clients = build_required_clients(parsed)
    run_safe_checks(new_clients)

    atomic_swap(active_config, parsed, new_clients)
    drain_and_close(old_clients)

    report_status(revision, "applied")
~~~

The pseudocode must be implemented according to the service's language/runtime. For resources like connection pools, file handles, or TLS contexts, define lifecycles and safe shutdown. Never acknowledge success before the swap finishes.

## 11. Detecting partial updates with inventory and drift detection

A configuration management system should maintain an inventory of target instances and observed revisions. Periodically and after each update, compare desired vs. observed.

Useful states:

| State | Condition | Action |
| --- | --- | --- |
| Converged | Applied revision equals desired revision | No action needed |
| PendingDelivery | Revision not yet received | Check agent, network, permissions, and control plane |
| PendingApply | Loaded but not yet active | Check warm-up/resource initialization |
| ApplyFailed | Validation or apply error | Keep old revision, investigate error, and fix config |
| Stale | Active revision older than desired beyond allowed threshold | Alert, pause rollout, or restart per policy |
| Drifted | Runtime config differs from desired due to override/manual edit | Identify write source and reconcile |
| Unknown | No telemetry/heartbeat | Check instance/agent and do not count toward PASS |
| OutOfScope | Instance outside rollout target | Document exclusion reason and owner |

### Drift can come from multiple sources

For example, the Deployment requests ConfigMap R42, yet an init script overwrites a local file; meanwhile, application environment variables have higher precedence than files. The Pod may report R42 from the volume while actual behavior uses different values.

To detect this, the application should report the **active revision** of the effective snapshot, not just the mounted ConfigMap name. For configs merged from multiple sources, report a revision vector:

~~~json
{
  "active_config": {
    "application": "R42",
    "feature_flags": "F18",
    "database_secret_version": "S9",
    "tls_bundle_version": "T12"
  }
}
~~~

A revision vector reveals when an instance uses the right app config while its secret or certificate is still stale. Never place secret values inside the vector.

## 12. Detecting partial updates across multiple clusters/regions

In multi-cluster or multi-region systems, a revision may be published globally while rolling out per region. Track convergence per scope:

- Environment.
- Cluster.
- Namespace/service.
- Region/zone.
- Tenant/cohort if config is scoped specifically.
- Replica/instance.

Example:

| Region | Target instances | Applied R42 | Coverage | Status |
| --- | ---: | ---: | ---: | --- |
| ap-southeast-1 | 30 | 30 | 100% | Converged |
| ap-southeast-2 | 24 | 22 | 91.7% | Partial |
| eu-west-1 | 18 | 0 | 0% | Not started |

Do not use global coverage to mask an unupdated region. If configuration changes semantics between regions, version skew can cause service-to-service errors or inconsistent data.

### Checking by scope

1. Confirm each region's target inventory.
2. Compare desired/loaded/applied revisions per instance.
3. Check network paths to the config service/secret provider.
4. Inspect workload policy/identity in the failing region.
5. Evaluate service dependencies and traffic crossing different versions.
6. Pause the failing region or hold traffic on stable if contracts are incompatible.
7. Mark global convergence only when all required scopes pass.

If a region is intentionally scheduled for delayed rollout, its status must be deliberate `Pending`/`NotStarted`, not `Converged`.

## 13. Validating configuration and schema before distribution

Many partial-update failures start from a revision that is invalid for certain application versions.

Pre-publish checks:

- Parse YAML/JSON/TOML syntax.
- Validate schema and data types.
- Check required fields, enums, and ranges.
- Validate endpoints, hostnames, ports, and URL formats.
- Verify reasonable values for timeouts, retries, pool sizes, and rate limits.
- Check cross-field constraints, e.g., min pool does not exceed max pool.
- Verify secret references exist and permissions are valid.
- Verify the app version supports the schema version.
- Check policies by environment/region/tenant.
- Diff against the previous revision to spot risky changes.

### Simple JSON Schema example

~~~json
{
  "type": "object",
  "required": ["requestTimeoutMs", "pricingEndpoint"],
  "properties": {
    "requestTimeoutMs": {
      "type": "integer",
      "minimum": 100,
      "maximum": 10000
    },
    "pricingEndpoint": {
      "type": "string",
      "format": "uri"
    },
    "cacheTtlSeconds": {
      "type": "integer",
      "minimum": 0,
      "maximum": 86400
    }
  },
  "additionalProperties": false
}
~~~

Actual schemas must match the application's format and version. `additionalProperties: false` can cause old clients to reject new fields; if rolling out multiple versions, define a clear compatibility policy.

## 14. Version-compatible configuration updates

During Rolling Update, Blue-Green, or Canary, old and new Pods can coexist. A new config revision must be supported by every version receiving it.

Principles:

- Add fields first, use compatible defaults, and only later require them.
- Do not change semantics of existing keys without changing version/schema.
- Do not change data type from string to integer within the same revision if old clients parse differently.
- Keep new enums compatible with old consumers or provide safe fallbacks.
- Separate config schema version from application version.
- Use config capability checks to confirm the app understands a revision before distributing.
- Retain old revisions during the rollback window if instances still need them.

### Config compatibility matrix

| Application version | Config R41 | Config R42 | Conclusion |
| --- | --- | --- | --- |
| app v4 | Supported | Unsupported: new required field | Do not send R42 to app v4 |
| app v5 | Supported | Supported | Can receive R42 |
| app v6 | Supported | Supported | Can receive R42 |

If app v4 still runs in a region, do not publish R42 fleet-wide before handling the old version per policy. You can roll out app v5 first, then roll out config R42 by cohort; or keep two versioned config revisions during the transition.

## 15. Secret rotation and partial updates

Secret rotation is a special case because changing credentials at the provider and applying credentials in the application can happen at different times.

A safe rotation workflow usually uses an overlap phase:

1. Create a new credential and allow both old/new credentials to authenticate.
2. Distribute the new secret version to a subset of instances.
3. Confirm the application loaded it and opened new connections with the new credential.
4. Expand to all target instances.
5. Verify no instances or connections still use the old credential.
6. Revoke the old credential once the fleet converges and drain time passes.

Do not revoke the old credential right when the secret manager reports the new version created. Pods may not have received it, processes may not have reloaded, or connection pools may still hold old sessions.

### Verifying secret rotation

- Desired secret version and active version on each instance.
- Authentication failures by credential version if measurable safely.
- Successful new connections after rotation.
- Connection pools refreshed/drained per policy.
- Certificate expiry, trust chain, and mTLS handshakes.
- No stale workloads outside the inventory.
- Old credential revoked at the right moment.

Do not log secrets, tokens, private keys, or connection strings. Log revision IDs and authentication results, never credential values.

### Certificate rotation

For TLS certificates, you may need to distribute the new CA bundle first, then the new certificate, and only then remove the old CA. If clients and servers update at different times, handshakes can fail. Use trust overlap and verify both client and server sides before revoking old certificates.

## 16. Dynamic config and feature flag updates

Dynamic config can be pushed via stream/watch or polling. Explicitly define:

- Update receipt mechanism and heartbeats.
- Poll interval/lease timeout.
- Revision ordering and ignoring stale events.
- Behavior when disconnected from the config service.
- Cache TTL and fallbacks.
- Atomic apply and acknowledgement.
- How to roll back a revision.

If an instance receives R43 and later receives a delayed R42 event, it must not overwrite the newer configuration. Use monotonic sequences/versions or compare-and-swap so only valid revisions apply.

### Feature flags are not always global config

Feature flags can target by user/tenant/region and change over time. When verifying distribution, distinguish:

- SDK received the new snapshot.
- Flag rules were evaluated with context.
- Flag outcome for a specific user.
- Consistency/propagation SLA of the flag.

Do not look only at the flag dashboard. Check SDK version, last sync time, evaluation results, and offline fallback. For flags gating critical side effects, enforce a safe default when rules cannot be fetched.

## 17. Observability and alerting for configuration rollouts

A configuration dashboard should display desired revision, applied coverage, stale/failed/unknown instances, and convergence time.

Suggested metrics:

| Metric | Type | Meaning |
| --- | --- | --- |
| `config_instances_target` | Gauge | Number of instances in rollout scope |
| `config_instances_applied` | Gauge | Number of instances reporting the desired applied revision |
| `config_apply_total` | Counter | Count of apply successes/failures by result |
| `config_apply_duration_seconds` | Histogram | Duration from receipt to apply |
| `config_last_success_timestamp_seconds` | Gauge | Timestamp of most recent successful apply |
| `config_revision_info` | Info/gauge convention | Active revision on the instance |
| `config_agent_connected` | Gauge | Whether the agent/client is still connected |
| `config_drift_instances` | Gauge | Number of instances whose observed revision differs from desired |

Metric names are suggestions; instrumentation must standardize labels and semantics. Never put config values or secrets into labels.

### Actionable alerts

- Applied coverage fails to reach 100% by the rollout deadline.
- An instance remains stale longer than allowed.
- `ApplyFailed` or validation errors occur.
- Agent/client loses heartbeat or stops receiving revisions.
- Desired revision oscillates continuously due to competing writers.
- Secret rotation is nearly complete yet an instance still uses the old credential.
- A region has not converged while traffic routes to a version requiring the new config.
- Config apply causes error rates, latency, or dependency saturation to rise.

For critical services, even a single unupdated instance may warrant an alert despite 99.9% coverage. Thresholds should reflect blast radius and consistency requirements; do not assume every config needs simultaneous updates.

### Conceptual PromQL

Instances that have not applied the desired revision:

~~~promql
sum(config_instances_target) - sum(config_instances_applied)
~~~

Apply coverage ratio:

~~~promql
sum(config_instances_applied)
/
clamp_min(sum(config_instances_target), 1)
~~~

Drifted instance count:

~~~promql
sum(config_drift_instances)
~~~

These expressions are valid only if metrics share identical scope, revision, and label semantics. With multiple concurrent revision rollouts, group/filter by `config_name`, `desired_revision`, `cluster`, and `region`; do not sum overlapping scopes.

## 18. Kubernetes: inspecting ConfigMaps, Secrets, and Pod revisions

Commands to help check metadata and rollout status:

~~~bash
kubectl get configmap -n checkout
kubectl describe configmap checkout-config-r42 -n checkout
kubectl get secret -n checkout
kubectl describe secret checkout-db-r9 -n checkout
kubectl get deployment checkout-api -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe pod <pod-name> -n checkout
kubectl rollout status deployment/checkout-api -n checkout
~~~

`describe` commands show metadata/key names and status, without printing secret contents into shared terminals/logs. To verify mounted files, use a protected action inside the container to read metadata/revision or call the application status endpoint; never print sensitive values.

Per-Pod revision checks:

- Pod template annotations or labels indicate the desired config revision.
- Pods reference the exact ConfigMap/Secret version.
- Container start/restart time is after the update if using environment variables.
- Application status reports loaded/applied revision.
- Readiness passes only after critical configuration is applied.
- EndpointSlice includes only Pods able to serve per policy.

If a ConfigMap changes without changing the Pod template, the Deployment does not automatically create a rollout merely from ConfigMap content edits. Use versioned objects, checksum annotations for non-sensitive config, or a dedicated controller to trigger controlled rollouts.

## 19. Handling partially updated instances

When inventory reveals some instances have not converged, do not immediately restart the whole fleet. First identify which layer is stuck:

| Status | How to investigate | Potentially suitable actions |
| --- | --- | --- |
| Revision not received | Agent connectivity, RBAC, DNS, network, control plane events | Restore distribution path; bounded retries |
| File not updated | Volume mount, kubelet sync, `subPath`, object reference | Check mount mode; controlled restart if needed |
| File changed, process did not load | File watcher, polling, process cache | Trigger reload or restart instance |
| Load failed | Schema, parse, missing key, permissions | Keep old active config, fix revision, publish a new revision |
| Loaded, apply failed | Pool/client init, dependency auth, resource allocation | Keep old snapshot, fix dependency, then retry |
| Applied, behavior buggy | Valid schema but wrong semantics | Roll back config or disable feature, verify business metrics |
| Instance Unknown | Pod/agent heartbeat, scrape gaps, network | Restore telemetry before concluding |
| Region skewed | Config endpoint, policy, replication, routing | Hold region, reconcile per scope |

### Remediation sequence

1. Freeze the revision rollout and record the desired revision.
2. Export target instance inventory alongside observed status.
3. Classify as `PendingDelivery`, `PendingApply`, `ApplyFailed`, `Stale`, `Drifted`, or `Unknown`.
4. Investigate failures by group/region/version rather than mass-restarting.
5. Fix the root cause in source, agent, mount, or application reload.
6. Retry only on affected instances in small batches.
7. Confirm active revision and post-apply behavior.
8. Reconcile the entire inventory and close the rollout once all targets pass.

If some instances cannot update before the deadline, decide whether version skew can safely remain. If not, remove them from traffic or halt the rollout per runbook; never leave old instances serving requests requiring the new config.

## 20. Configuration rollback and recovery after bad updates

Config rollback differs from application rollback. A new code release may require new config; reverting config to an old version can break the new code. Therefore, check the compatibility matrix between application version and config revision.

Options include:

- Revert to the previous config revision if the current app still supports it.
- Turn off a feature flag or narrow targeting scope.
- Roll forward with a newly fixed revision if the old config is incompatible.
- Roll back application and config together as a verified pair.
- Keep secret overlap and fix the rollout before revoking credentials.

Do not edit historical revisions in place for a quick fix. Create a new revision with an audit trail unless the platform provides a formal revision rollback mechanism.

### Config rollback workflow

1. Pause the config rollout and identify the active revision on each instance.
2. Confirm the previous revision is compatible with the running application version.
3. Create the rollback target or a new revision restoring safe values.
4. Canary the config rollback on a small group.
5. Verify loaded/applied acknowledgements and behavior.
6. Expand to remaining instances/regions.
7. Confirm secrets/connection pools/certificates transitioned to the desired state.
8. Record the faulty revision, recovery revision, and reason.

If faulty config already triggered transactions or side effects, reverting config does not undo already-executed transactions. Perform separate business reconciliation and compensation.

## 21. Combining config rollout with deployment strategies

Configuration and application releases can deploy independently or together. Maintain proper ordering to prevent invalid version skew.

| Strategy | How config is distributed | Key gate |
| --- | --- | --- |
| Recreate | Prepare config before creating new instances or bind config revision to Pod template | New instances load/apply properly before opening traffic |
| Rolling Update | Roll out config in Pod batches or use versioned config bound to each ReplicaSet | Old/new Pods remain mutually compatible during overlap |
| Blue-Green | Bind a dedicated config revision to Green, warm up, and verify before cutover | Green and Blue may access shared dependencies; avoid overwriting shared config/caches |
| Canary | Distribute config to the candidate cohort first or by feature scope | Candidate reports the right revision and stable behavior before expanding |

### When config must precede application

For instance, adding a new endpoint or CA bundle may need distribution beforehand so new code can connect. Retain old configuration during overlap.

### When application must precede config

If new config introduces fields the old app cannot parse, roll out the app supporting the new schema first. Only after enough compatible instances exist should the new config be distributed.

### Secret changes

Credential overlap typically requires the provider to accept the new key first, the app to migrate gradually to the new key, and only then the old key to be revoked. This is a coordinated workflow, not merely editing one Secret object.

## 22. Consistency policies and convergence time

Not every configuration requires fleet-wide atomic updates. Classify by impact:

| Config type | Suitable consistency level | Example |
| --- | --- | --- |
| Critical security/credential revocation | May require very short convergence deadline or coordinated cutover | Revoking a compromised credential |
| Payment/risk policy | Needs versioning, auditing, and strict rollout gates | Transaction limits, fraud rules |
| Routing/service endpoint | Needs consistency sufficient to avoid routing to incompatible backends | Gateway destinations |
| Feature flag | Eventual consistency acceptable if semantics permit | Enabling new UI by cohort |
| Logging verbosity | Usually eventual consistency acceptable | Raising log level during investigation |
| Cache TTL/optimization | Usually gradual rollout acceptable | Adjusting TTL or prefetch |

Define convergence deadlines per category. For example, logging config may allow several minutes; an exposed credential may require immediate disabling per incident process. Do not apply one propagation SLA to every key.

### At what scope is atomicity enforced?

Possible levels include:

- Per-process: a single process swaps an intact snapshot.
- Per-Pod: all relevant containers in a Pod use the same revision.
- Per-service: all replicas converge within a deadline.
- Per-region: every instance in a region reaches the revision.
- Global: all target regions/clusters reach the revision.

If fleet-wide atomicity is impossible, design inter-revision compatibility during transitions and explicitly report partial states.

## 23. Practice: detecting a partial configuration update for Checkout API

**Context:** Checkout API runs 24 Pods across three regions. The team publishes config R42 to update `requestTimeoutMs` and the Pricing Service endpoint. After 10 minutes, the control plane reports Published, but only 21 Pods report Applied R42; two Pods remain on R41 and one Pod has no heartbeat. Region A converged completely, Region B still has two old Pods, and Region C is complete.

### Part A — Determine status

1. Pull the target inventory of 24 Pods and group by region.
2. Compare desired, delivered, loaded, and applied revisions.
3. Determine whether the two Pods in Region B have not received R42 or received it without applying it.
4. Check whether the Pod missing a heartbeat is still Ready/receiving traffic.
5. Cross-check application versions and config schema compatibility.

### Part B — Find the root cause

1. Check ConfigMap references/volume mounts and Pod template annotations.
2. Determine if environment variables or `subPath` are used.
3. Check the config agent, RBAC, network, and kubelet sync status.
4. Inspect application logs by revision ID without printing secret values.
5. Verify whether the new Pricing endpoint is reachable from Region B.
6. Verify whether connection pools/clients reload endpoints after config changes.

### Part C — Controlled remediation

1. Pause expanding the config rollout to subsequent releases.
2. If the two Pods have not received R42, fix the distribution path or perform a controlled restart per policy.
3. If the process has not reloaded, trigger an isolated reload/restart after confirming readiness and capacity.
4. For the Unknown Pod, restore its heartbeat or remove it from traffic per runbook.
5. Confirm every Pod reports Applied R42 and Pricing requests route to the right endpoint.

### Part D — Close rollout

1. Re-reconcile the full inventory of 24 target Pods.
2. Confirm no `PendingDelivery`, `PendingApply`, `ApplyFailed`, `Stale`, or `Unknown` instances remain.
3. Compare error rates, latency, and saturation before/after by region.
4. Verify no requests still go to the old Pricing endpoint outside policy.
5. Record the revision, convergence duration, remediated Pods/regions, and evidence.

### Result record

| Item | Evidence to store |
| --- | --- |
| Source of truth | Config store, object/version, and change ID |
| Target inventory | Total Pods/VMs/agents by service, cluster, and region |
| Desired revision | Target revision and schema version |
| Delivery | Instances receiving revision, timestamp, and agent status |
| Application | Loaded/applied revision, validation result, and app version |
| Partial update | List of stale/failed/unknown instances and root causes |
| Recovery | Retry/reload/restart/rollback and scope executed |
| Secret safety | Secret version ID, never storing secret values |
| Behavior | Errors, latency, dependency routes, and post-apply readiness |
| Convergence | Coverage, deadline, exceptions, and approver |

## 24. Lab completion criteria

Learners complete this lesson when they can:

1. Distinguish Published, Delivered, Loaded, Applied, and Acknowledged config states.
2. Explain why a ConfigMap/Secret update does not mean processes reloaded.
3. Distinguish environment variables, volume mounts, `subPath`, and dynamic config.
4. Design immutable config revisions and a clear source of truth.
5. Build a desired/observed revision inventory per instance and region.
6. Compute applied coverage and detect `Pending`, `Stale`, `Drifted`, `Failed`, or `Unknown`.
7. Design application acknowledgements and atomic config application.
8. Validate schemas, policies, and compatibility before distribution.
9. Perform secret/certificate rotation with overlap and verify new connections.
10. Combine config rollouts with Recreate, Rolling Update, Blue-Green, and Canary.
11. Build dashboards/alerts and runbooks for partial configuration updates.
12. Roll back or roll forward configuration with compatibility checks and convergence evidence.

A configuration update is complete only once target instances have received, validated, and applied the exact revision per the defined consistency policy. Per-instance/region inventories, application acknowledgements, and drift detection expose parts of the fleet that remain stale or unknown. When configuration is versioned, rolled out in batches, and backed by clear secret rotation procedures, teams can resolve partial updates without guessing runtime state from the control plane.
