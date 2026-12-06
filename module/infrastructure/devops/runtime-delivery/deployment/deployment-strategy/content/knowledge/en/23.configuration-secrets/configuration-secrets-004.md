# Keeping Configuration Compatible When Two Application Versions Run Together

> **Lesson scope:** Configuration and secrets in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides designing and releasing configuration so old and new application versions can run safely together during Rolling Update, Canary, Blue-Green, or rollback. Content focuses on config contracts, version skew, additive changes, ConfigMap/Secret on Kubernetes, config reloading, credential rotation, feature flags, health checks, and recovery.

## 1. Why does configuration also need version compatibility?

During a rollout, an application usually does not switch from v1 to v2 at a single instant. Rolling Update replaces Pods in waves; Canary keeps v1 and v2 serving simultaneously; Blue-Green runs two pools in parallel; rollback may restart v1 after v2 has already run.

During that window, instances may read different configurations. If a new configuration deletes old keys, changes data types, or changes meanings, some instances may fail to start or process business logic incorrectly.

For example, Checkout v1 uses the configuration:

~~~yaml
pricing:
  tax_rate: 0.08
  currency: VND
  use_new_rounding: false
~~~

Checkout v2 adds rounding mode and tax source:

~~~yaml
pricing:
  tax_rate: 0.08
  currency: VND
  rounding_mode: HALF_UP
  tax_source: regional-rule
  use_new_rounding: true
~~~

If v1 uses a strict parser and rejects unknown keys, updating a shared ConfigMap can break v1 even though its binary has not changed. If v2 requires `rounding_mode` while the old config lacks this key, v2 may fail to start or use a wrong default.

Configuration must be managed as a contract between the application and the runtime environment:

~~~text
               Configuration source
                       |
             Config revision C1 / C2
                       |
          +------------+-------------+
          |                          |
       App v1                      App v2
       stable                      candidate
          |                          |
    parse/validate              parse/validate
          |                          |
          +------ compatible --------+
                       |
              runtime behavior
                       |
             health + telemetry
~~~

It is essential to clearly specify which application version can read which configuration version, when config is loaded, how it is reloaded, and how to revert to a previous revision.

## 2. Distinguishing application version and config version

The application version identifies the artifact or code; the config version identifies the configuration set applied to a workload/release. These two dimensions are independent:

| Application | Config | Meaning |
| --- | --- | --- |
| App v1 | Config C1 | Current baseline |
| App v1 | Config C2 | Old version reading new configuration |
| App v2 | Config C1 | New version reading old configuration |
| App v2 | Config C2 | Target combination |

This matrix is critical during rollback. If v2 fails and v1 must restart, you need to know whether v1 can read C2. If not, you must keep or restore C1 for the v1 pool.

### 2.1. Config revision is not image version

An image v2 can be deployed multiple times with different config revisions. Conversely, config can change without building a new image. Record at minimum:

- service name and service version;
- immutable image digest;
- config schema version;
- config revision/ID;
- environment and region;
- feature flag revision if applicable;
- application timestamp and source of change.

Do not embed secret values into release metadata. Record only non-sensitive secret references/version IDs if supported by the platform.

### 2.2. Config is part of the runtime contract

A config contract includes:

- key names and structure;
- data types and units;
- required/optional status;
- defaults and fallbacks;
- valid value ranges;
- business meaning;
- behavior when a key is missing or unrecognized;
- when it is applied: startup, reload, or per request;
- access permissions and sensitivity;
- compatibility rules between schemas.

Renaming a key can be a breaking change even without touching code. Changing a value from seconds to milliseconds can also make config parse cleanly while causing timeouts to be off by a factor of 1,000.

## 3. Compatibility matrix between app and config

Before rollout, specify which combinations must work:

| Combination | Needs testing | Expected status |
| --- | --- | --- |
| App v1 + C1 | Baseline | PASS |
| App v1 + C2 | Rollback or config rollout while v1 still runs | PASS if C2 preserves the old contract or config is pinned separately |
| App v2 + C1 | Deploying app before new config | PASS if v2 has compatible defaults/fallbacks |
| App v2 + C2 | Target combination | PASS |

Do not assume every combination must be supported indefinitely. The release plan must specify which combinations can appear during Rolling Update, traffic shifts, failover, and the rollback window.

### 3.1. When is v1 + C2 needed?

This combination must be tested if:

- Config is updated at a shared source while v1 is still running.
- v1 Pods can reload the new configuration file.
- A v1 rollback may use the same new config revision.
- A standby region or cluster receives new config before upgrading the app.
- A rollback operation changes only the image without changing ConfigMap/Secret references.

If v1 cannot read C2, use separate versioned config per pool or keep config compatible throughout the mixed-version phase.

### 3.2. When is v2 + C1 needed?

This combination commonly appears when deploying the v2 binary first, then enabling the new configuration. v2 should have safe defaults or fallbacks compatible with C1. If v2 cannot run with C1, deploy the config expansion first and prove v1 is unaffected.

### 3.3. Document the supported matrix

A release manifest can describe:

~~~yaml
release:
  service: checkout
  applicationVersion: 2.4.1
  configSchemaVersion: 2
  supportedConfigSchemas:
    - 1
    - 2
  rollbackTarget:
    applicationVersion: 2.3.8
    configSchemaVersion: 1
~~~

This is an illustrative schema defined for this lesson, not a standard Kubernetes API. The pipeline should validate this metadata alongside contract tests before promotion.

## 4. Safe config change principle: Add – Migrate – Retire

Configuration changes should be rolled out in steps analogous to database Expand–Migrate–Contract.

### 4.1. Add — add new keys additively

- Add new keys as optional or with safe defaults.
- Keep old keys.
- Do not change the type or unit of existing keys.
- Do not change the meaning of old keys.
- Ensure old parsers ignore new keys or use separate config revisions.
- Verify the new config remains valid for all running app versions.

Example adding a new timeout while keeping the old timeout:

~~~yaml
http:
  request_timeout_seconds: 10
  upstream_timeout_seconds: 8
~~~

### 4.2. Migrate — transition the application to the new key

- Deploy an app able to read both old and new keys.
- Define clear precedence when both exist.
- Log a warning if the legacy key is used.
- Transition config per environment/region.
- Observe behavior and check actual runtime values.
- Keep fallback for the rollback window.

Example logic:

~~~text
if upstream_timeout_seconds exists:
    use upstream_timeout_seconds
else:
    use request_timeout_seconds
~~~

If both coexist, specify which key takes precedence. Do not let each service pick a different precedence on its own.

### 4.3. Retire — remove the old key last

Remove the old key only when:

- No app/worker/sidecar still uses that key.
- No old pool can receive traffic.
- The rollback window no longer needs the old config.
- Standby regions have been upgraded.
- Dashboards/logs confirm legacy fallback is no longer used.
- Config owner and service owner approve.

Removing the old key should be a separate change, not bundled with first enabling the new behavior.

## 5. Designing defaults, validation, and handling unknown keys

### 5.1. Defaults must be safe and meaningful

Defaults help the new app read old config, but wrong defaults can silently alter business logic. Examples:

- Default retry count of 0 may eliminate transient resilience.
- Default timeout of 0 may be interpreted as infinite in some libraries.
- Default TLS verify of false may disable protection.
- Default feature flag ON may enable untested behavior.
- Default currency of VND may be wrong for other tenants.

For configuration affecting security, money, access permissions, or data, fail closed or require explicit values instead of guessing.

### 5.2. Required and optional

Document each key:

| Attribute | Example |
| --- | --- |
| Key | database.pool.max_open |
| Type | integer |
| Required | Yes |
| Default | None |
| Range | 1–100 |
| Unit | Connection |
| Introduced in | Config schema v2 |
| Removed in | Not yet |
| Sensitivity | Non-secret |
| Reload behavior | Startup only |

For new required keys, ensure there is a phase where old apps can no longer receive that config before enabling required validation.

### 5.3. Unknown keys

There are two common approaches:

- **Tolerant parser:** ignore unknown keys and emit a rate-limited warning.
- **Strict parser:** reject config containing keys unsupported by the current schema.

Strict validation is useful for catching typos like `request_timout`, but can break mixed-version setups if new config is shared with the old app. You can use versioned config and validate separately per app version.

Do not silently ignore important keys that operators believe have been applied. Config validation should clearly report unsupported keys, and release gates should catch them.

### 5.4. Type and semantic validation

Check both type and meaning:

- timeout must be positive and within bounds;
- retry count must be non-negative and have a maximum;
- URLs must match allowed schemes/hosts;
- pool size must fit database capacity;
- currency/region must belong to a valid catalog;
- TLS verification is not disabled outside policy;
- secret references must exist and the workload must have read permission;
- related keys must satisfy invariants.

Parsing YAML successfully does not prove the configuration is correct.

## 6. Immutable configuration and versioned ConfigMaps

One way to reduce version skew on Kubernetes is creating a new ConfigMap for each config revision instead of modifying an object currently used by multiple Pods.

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-v2
  namespace: production
  labels:
    app.kubernetes.io/name: checkout
    config.example.com/schema-version: "2"
    config.example.com/revision: "2026-11-30-04"
immutable: true
data:
  application.yaml: |
    pricing:
      currency: VND
      rounding_mode: HALF_UP
    http:
      request_timeout_seconds: "10"
~~~

Deployment v2 references the exact ConfigMap:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-v2
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      track: v2
  template:
    metadata:
      labels:
        app: checkout
        track: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
          volumeMounts:
            - name: app-config
              mountPath: /etc/checkout
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: checkout-config-v2
~~~

Blue or stable v1 can continue referencing ConfigMap v1. During rollback, shift traffic back to the v1 pool with its verified config revision.

### 6.1. Immutable ConfigMap

When `immutable: true` is set, ConfigMap data cannot be updated in place. To make changes, create a new object with a new name/revision and update the Pod template. This helps:

- Maintain clear config history.
- Prevent old Pods from unexpectedly reading new configuration.
- Simplify comparing releases.
- Roll back to a known revision.
- Trigger a Pod template change so the controller performs a controlled rollout.

Have a cleanup procedure for old ConfigMaps after the rollback window closes and no Pods reference them.

### 6.4. Managing revisions with GitOps

With GitOps, manifests and references to versioned ConfigMaps/Secrets are part of the desired state. Each config change should have a reviewed commit/revision, paired with the compatible app version and config schema. The pipeline can:

- Validate YAML/schema and policies before merging.
- Run compatibility tests for running app versions.
- Create a new immutable ConfigMap or update references to pinned secret versions.
- Update the Pod template to trigger a controlled rollout.
- Record commit SHA, release ID, and config revision in the deployment event.
- Monitor sync/health status after the controller reconciles.

On rollback, revert desired state or choose a known-stable commit according to repository procedures. Do not merely edit the ConfigMap directly in the cluster because the GitOps controller may reconcile back to the faulty revision. Secret values must not be committed to Git; manage only references, safe templates, or encrypted secrets per organizational policy.

### 6.2. Pod template must reference the revision explicitly

If you only edit the content of a mutable ConfigMap without changing the Pod template, a Kubernetes Deployment may not create a new rollout. With volume mounts, projected content may update gradually, yet the app might not reload. With environment variables, running processes do not receive new values.

Use versioned ConfigMap names in the Pod template or a non-sensitive revision annotation to trigger an intentional rollout.

### 6.3. Do not put secrets into ConfigMaps

ConfigMaps are for non-secret configuration data. Passwords, tokens, private keys, and credentials must be stored in Secrets or a secret manager. Base64 in Kubernetes Secrets is not encryption. Enable encryption at rest for etcd, apply least-privilege RBAC, and manage credential lifecycles.

## 7. How do ConfigMaps and Secrets update on Kubernetes?

How configuration is injected into containers directly impacts mixed-version behavior.

| Usage | When object changes | Notes |
| --- | --- | --- |
| Environment variables from ConfigMap/Secret | Values in running processes do not change automatically | Pods must be restarted to pick up new values |
| Volume mount ConfigMap/Secret | Kubelet updates projected content after a delay | App must reload the file safely on its own |
| Volume mount using `subPath` | Does not receive projected content updates like normal volumes | Must replace the Pod or change the mount approach |
| Versioned immutable object | Pods reference a fixed object | Easy to pin revisions and roll back |
| External secret CSI/provider | Depends on driver/provider and rotation policy | Must verify sync/reload behavior |

### 7.1. Environment variables

Example:

~~~yaml
envFrom:
  - configMapRef:
      name: checkout-config-v2
  - secretRef:
      name: checkout-db-credentials-v2
~~~

Environment variables are injected into the container when the process starts. Editing the ConfigMap or Secret afterward does not change the environment of running processes. To apply a new revision, Pods must be restarted/rolled out.

The advantage is stable configuration throughout the process lifetime. The drawback is that rotation requires a rollout and mixed-version state must be managed during replacement.

### 7.2. Volume mounts

Mounting ConfigMaps/Secrets as volumes allows kubelet to update projected content via eventual updates. The application must watch for changes and reload properly. Do not assume a file change means handlers automatically pick up new configuration.

If the application reads the file once at startup, a volume update does not automatically change config in memory. A watcher/reload endpoint or Pod rollout is required.

### 7.3. `subPath`

Mounting a file via `subPath` does not receive projected ConfigMap/Secret updates like regular volume mounts. If using `subPath`, plan to replace Pods when config changes.

This is a common mistake when operators see an updated ConfigMap while the container keeps reading old content.

### 7.4. Do not arbitrarily reload partial config

If a file contains multiple related keys, the app should not read the file mid-write and apply half-old, half-new values. Use a snapshot:

1. Read the entire revision.
2. Parse and validate into a new object.
3. Check invariants across keys.
4. If valid, atomically swap the pointer to the new snapshot.
5. If invalid, keep last-known-good or fail per policy.
6. Record the applied config revision.

For changes impacting security or access permissions, do not retain last-known-good indefinitely if that config was revoked due to an incident. Define a separate policy for revocation.

## 8. Keeping configuration compatible during Rolling Update

Rolling Update has v1 and v2 Pods running simultaneously. There are two ways to deploy config:

### 8.1. Versioned config per Pod template

- v1 continues using ConfigMap/Secret revision C1.
- v2 uses C2.
- Both pools/ReplicaSets run with pinned configuration.
- Traffic shifts gradually to v2.
- Rollback sends traffic back to v1 and C1.

This is the easiest approach to control when config changes schema or semantics.

### 8.2. Compatible shared config

If all versions read a single shared ConfigMap, the new configuration must be compatible with all running app versions. Only add optional keys when old parsers can ignore them. Do not change types, names, or meanings of existing keys.

With shared mutable volumes, updates can reach Pods at different times. The app must tolerate config revision skew and emit telemetry showing which revision each instance is applying.

### 8.3. Rollout gates

Before replacing Pods:

- Validate config schema.
- Verify Secret references and access permissions.
- Run compatibility tests for v1/C2 and v2/C1 if those combinations can occur.
- Confirm readiness succeeds only after config loading/validation finishes.
- Monitor config revision per Pod.
- Halt rollout if new Pods crash or report the wrong config version.

Do not mark Ready merely because the HTTP server opened a port if required config has not been loaded yet.

## 9. Canary: separating config rollout from traffic rollout

Canary can test new code, new config, or both. Changing both simultaneously makes root cause identification difficult when errors happen.

An easy-to-investigate sequence:

1. Create a new additive config revision.
2. Test parser/validator with app v1/v2.
3. Deploy v2 with the new config while keeping the new behavior disabled.
4. Shift a small share of traffic to v2.
5. Monitor errors, latency, and config load status.
6. Enable the feature flag or new key for a small cohort.
7. Observe business metrics and guardrails.
8. Increase traffic/variants per gates.
9. Retire the old key after the rollback window.

If config and code must change together, document the release bundle explicitly and ensure partial rollback capability.

### 9.1. Config flags vs. feature flags

Config typically describes operational parameters; feature flags control behavior by cohort or runtime conditions. The two can be related, but should not be used interchangeably:

- Static config: pool size, timeout, endpoint, TLS mode.
- Dynamic config: limits, thresholds, policies updatable at runtime.
- Feature flag: enable/disable behavior or bucket requests.
- Secret: credentials/private keys/tokens.

Feature flags need safe defaults, owners, expiry, and telemetry. Do not put secrets in flags or use flags as a credential store.

### 9.2. Shifting config by cohort

If a flag is evaluated per user/tenant, the same Pod can handle multiple variants. Attach the variant to the request/span or exposure event; do not pin a fixed variant onto a Pod if assignment is not Pod-scoped.

## 10. Blue-Green and configuring two parallel pools

Blue-Green keeps Blue and Green coexisting. Each pool should pin its application artifact and config revision:

~~~text
                    Gateway / Service
                           |
                     traffic switch
                       /       \
                      /         \
              Blue pool         Green pool
              App v1            App v2
              Config C1         Config C2
              Stable            Candidate
~~~

Sequence:

1. Keep Blue v1/C1 serving.
2. Create C2 and verify compatibility.
3. Deploy Green v2/C2.
4. Run smoke/synthetic tests over internal routes.
5. Verify Secrets, certificates, and dependencies.
6. Shift traffic incrementally to Green.
7. Retain Blue/C1 during the rollback window.
8. If Green fails, route back to Blue.
9. Retire C1 only when Blue is no longer a rollback path.

Do not modify ConfigMap C1 in place while Blue still needs it. Pinning revisions makes failback reproducible.

## 11. Recreate and configuration during downtime

Recreate stops the old app before the new app starts. Ensure the new config is verified before stopping v1:

- Validate syntax/schema.
- Check Secret references and permissions.
- Verify endpoints, certificates, and connectivity.
- Boot the candidate in staging or a preflight Job.
- Keep the old config revision for restoration.
- Have a plan if the new app fails to become Ready.
- Factor config loading and secret retrieval time into RTO.

If the new config is invalid, Recreate can prolong downtime because no old pool is serving. Do not wait until after stopping v1 to discover a missing required key.

## 12. Rotating Secrets and credentials while two versions run together

Secret rotation is a sensitive form of config migration. Changing a password/key immediately can break v1 connections before v2 receives the new credential.

### 12.1. Rotation with an overlap phase

For database credentials supporting two principals:

~~~text
Phase 1:
  Database accepts credential A
  App v1 uses A

Phase 2:
  Create credential B, keep A
  App v2 receives B
  Verify connectivity and permissions

Phase 3:
  Rolling update instances still using A
  Monitor connections and authentication failures

Phase 4:
  Confirm no clients remain on A
  Revoke A
~~~

If the system allows only one password per user, consider creating a new user/role to achieve overlap. Check permissions, connection pools, and lifetimes of old connections.

### 12.2. TLS certificate rotation

For certificates/keys:

1. Distribute the new CA/trust bundle while still trusting the old CA.
2. Confirm all clients can trust both.
3. Issue and deploy the new certificate to servers.
4. Verify handshakes and hostname/SANs.
5. Wait for old connections and old certificates to finish their required lifecycle.
6. Remove the old trust once no endpoints depend on it.

Swapping the server certificate before clients trust the new CA can cause an outage. Rotate trust bundles and leaf certificates in an order suited to the topology.

### 12.3. Secret version and application version

Record non-sensitive secret references/version IDs to know which revision each Pod uses. Do not write secret values into logs, metrics, annotations, command-line arguments, or error messages.

Do not use hashes of low-entropy secrets as public labels/annotations; hash values can aid guessing. Prefer version identifiers issued by the secret manager.

### 12.4. Emergency revocation

If a credential is compromised, there may not be time for a long overlap. Prioritize containment:

- Revoke the exposed credential per incident policy.
- Issue a new credential.
- Update workloads and verify connectivity.
- Accept controlled restarts if necessary.
- Inspect access logs and anomalous activity.
- Do not retain an old credential solely for rollback if it is no longer safe.

## 13. External Secret Managers and secret synchronization

In cloud/Kubernetes, secrets may come from Vault, a cloud secret manager, or a CSI driver. Understand the data path:

~~~text
Secret Manager
      |
      v
External Secrets / CSI provider
      |
      v
Kubernetes Secret or mounted file
      |
      v
Application process
      |
      v
Credential / TLS client
~~~

Each layer can have its own caching, sync interval, and rotation behavior.

### 13.1. Points to verify

- Does the Pod's identity have permission to read the exact secret path?
- Which secret version is selected: `latest` or a pinned version?
- What is the refresh interval?
- During a provider outage, does the app use the last-known value or fail?
- Is the secret mounted as a file or injected into the environment?
- Does the app reload files/keys?
- Must connection pools reconnect to use the new credential?
- Do audit logs record who read/rotated secrets?

Do not assume updating the secret manager immediately changes the credential inside the process. Check the provider, sync controller, volume, and application.

### 13.2. Pin or track versions

For reproducible releases, pin a verified version ID or record the version resolved at deploy time. Using `latest` can cause two Pods starting at different times to receive different secret revisions.

If automatic rotation on `latest` is needed, ensure overlap exists and the app supports refreshing. Do not mix pinning and `latest` without defining rollback behavior.

## 14. Dynamic configuration and safe reloading

Some systems update config without restarting Pods. This avoids downtime but increases control requirements.

### 14.1. Atomic snapshot

The application should:

- Receive a complete config revision.
- Parse/validate all keys.
- Check relationships between values.
- Apply as an atomic snapshot.
- Record the active revision.
- Retain last-known-good if policy permits.
- Never let different requests read half-old/half-new config.

### 14.2. Monotonic revisions

Attach incrementing revisions or version IDs to detect out-of-order updates. If a Pod has already applied revision 12, it must not revert to revision 10 due to a delayed old event, unless it is an approved rollback.

### 14.3. Reload and readiness

If the new config is invalid:

- Do not mark config as applied.
- Keep the old revision if safe policy allows.
- Emit metrics/config errors and alerts.
- If a required credential or policy is missing, readiness may transition to false.
- Never continue serving requests with empty values or dangerous defaults.

Readiness should reflect ability to serve with current config. Do not turn liveness into a check on transient dependencies if doing so causes restart loops.

### 14.4. Asynchronous config propagation

In multi-region rollouts, regions may receive revisions at different times. Dashboards must display config revisions per cluster/Pod and have gates preventing traffic from routing to instances lacking the required revision.

If config contains shared policies, decide whether temporary version skew is acceptable. For security policies or authorization, tighter synchronization may be needed.

## 15. Observing config revisions and detecting version skew

Safe operation is impossible without knowing which config each Pod uses.

Metrics/logs/traces should include bounded metadata:

- `service.name`;
- `service.version`;
- `environment`;
- `region/cluster`;
- `config.schema_version`;
- `config.revision`;
- non-sensitive secret version reference;
- feature flag revision or variant where appropriate.

Example structured log:

~~~json
{
  "event": "config.applied",
  "service": "checkout",
  "service_version": "2.4.1",
  "environment": "production",
  "region": "ap-southeast-1",
  "config_schema_version": "2",
  "config_revision": "checkout-config-v2",
  "timestamp": "2026-11-30T10:15:00Z"
}
~~~

### 15.1. Metrics to track

| Metric | Purpose |
| --- | --- |
| `config_load_success_total` | Count of successful config loads |
| `config_validation_error_total` | Count of validation errors |
| `config_revision_active` | Active revision per instance |
| `config_reload_duration_seconds` | Reload duration |
| `config_revision_skew_instances` | Number of instances still on old revisions |
| `secret_refresh_success_total` | Secret refresh outcome |
| `secret_auth_failure_total` | Authentication failures after rotation |
| `tls_handshake_error_total` | TLS errors |
| `feature_flag_evaluation_error_total` | Flag evaluation errors |
| `app_ready_by_config_revision` | Readiness by config revision |

Do not put secret values or credentials into labels. Config revisions can create per-release cardinality; use appropriate bounded revision/retention and keep full details in logs/deployment events.

### 15.2. Alerts and rollout gates

Halt rollout or stop increasing traffic when:

- Candidate fails to load config.
- Config schema version is not in the supported list.
- Pods use the wrong environment/region revision.
- Secret references fail to resolve or permission is denied.
- Authentication failures increase after rotation.
- Some instances have not received a required revision.
- Feature flag evaluation errors or returns fallbacks outside policy.

Do not check only that the ConfigMap exists. Verify the application loaded and is using the right revision.

## 16. Runbook for compatible config rollout

### Before release

- List config keys and secret dependencies.
- Document schema version, type, unit, default, and required status.
- Create the compatibility matrix for App v1/v2 with Config C1/C2.
- Test strict/tolerant parsers and unknown keys.
- Decide between shared config and versioned config.
- Define config load/reload behavior.
- Verify secret rotation overlap and permissions.
- Prepare the old config revision and rollback target.
- Add telemetry for config revision and validation.

### During release

1. Create a new additive config revision.
2. Validate schema and policies before applying.
3. If using immutable ConfigMaps/Secrets, create new objects.
4. Deploy the candidate with the pinned config revision.
5. Wait for readiness and verify config is applied.
6. Run smoke tests against the candidate.
7. Shift traffic in steps.
8. Monitor config skew, auth failures, and business metrics.
9. Enable new behavior only once all required dependencies are ready.

### On failure

- Pause rollout or traffic ramp.
- Turn off the feature flag if the bug lies in the new behavior.
- Route back to the stable pool if compatible.
- Restore the previous config revision for the appropriate pool.
- Do not edit immutable objects; create a new revision if needed.
- Check secret rotation and whether credentials remain valid.
- Reconcile any data/side effects that occurred.
- Record the post-recovery app version and config revision.

### After release

- Confirm all Pods/regions use the target revision.
- Monitor legacy key/fallback usage.
- Wait for the rollback window to close.
- Revoke old credentials once no consumers remain.
- Retire old config keys in a separate change.
- Clean up old ConfigMap/Secret versions per retention policy.
- Archive the release/config audit record.

### Config rollback vs. config roll-forward

If config C2 causes errors and C1 remains compatible with the running app, restore the reference to C1 or turn off the new behavior via flag. If C1 is no longer compatible, or C2 is already required for the current runtime state, create a fixing revision C3 and deploy through gates. Do not edit the content of an immutable ConfigMap; create a new revision object. With GitOps, commits/reverts to desired state must reflect this decision so the controller does not overwrite recovery actions.

Before rolling back config, verify which revision the app loaded, whether config reload is atomic, whether credentials remain valid, and whether in-flight requests use the old or new snapshot. After the change, check active revisions per Pod/region and verify SLIs/business behavior.

## 17. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Renaming/deleting keys mid-rollout | Old app cannot parse config | Add–Migrate–Retire |
| Changing type or unit while keeping the name | Parses cleanly but behavior is wrong | Create a new key, version schema, and migrate gradually |
| Updating a shared mutable ConfigMap | Old Pods may reload incompatible config | Versioned immutable config or shared contract |
| Assuming env vars auto-update | Processes continue using old values | Roll out Pods to inject new env |
| Using `subPath` and waiting for auto-update | Mount does not receive projected updates like normal volumes | Restart Pods or change mount approach |
| Assuming volume update equals app reload | Processes keep old snapshot | Watcher/reload logic and revision metrics |
| Putting passwords in ConfigMaps | Credentials exposed via config/logs/RBAC | Secret manager/Kubernetes Secret with RBAC and encryption |
| Rotating credentials immediately | Old Pods lose connectivity | Overlap, rollout, verify, then revoke |
| Putting secret hashes in labels | Can aid guessing and leak information | Use non-sensitive version IDs |
| Unsafe defaults | TLS/auth/timeout or business logic breaks | Fail closed and validation |
| Using `latest` secrets without controls | Pods start with different revisions | Pin versions or design refresh with overlap |
| Toggling feature flags alongside many config edits | Hard to identify error root cause | Separate changes and roll out through gates |
| Not recording config revisions | Unknown which instance uses which values | Structured logs/telemetry |
| Retiring old keys right as v2 hits 100% | Rollback/old workers may still need keys | Wait for rollback window to end and verify usage |
| Rolling back image while keeping incompatible config | Old app fails to start | Rollback matrix for both app and config |

## 18. Practical exercise: rolling out new config while v1 and v2 coexist

### Objectives

- Create additive config schema C2.
- Test v1/v2 with C1/C2.
- Deploy revisioned immutable ConfigMaps.
- Verify env variable and volume mount behaviors.
- Simulate secret rotation with overlap.
- Perform Canary and roll back to v1/C1.
- Observe config revisions and detect skew.

### Lab prerequisites

- Test Kubernetes cluster or dedicated namespace.
- Checkout v1 and v2.
- ConfigMaps C1/C2 and sandbox Secrets.
- Readiness endpoint checking config validation.
- Dashboards/logs by app version and config revision.
- Secret manager or secret fixtures containing no real credentials.
- Do not modify production secrets or config in the lab.

### Exercise A — Creating config C2

1. Deploy Checkout v1 with C1.
2. Create C2 by adding optional key `rounding_mode`.
3. Run config validation with app v1 and v2.
4. If v1's strict parser rejects C2, keep C1 separate for v1 and pin config revisions.
5. Confirm app v2 can run with C1 or document why C2 must deploy first.
6. Record the compatibility matrix and release metadata.

### Exercise B — Versioned ConfigMap

1. Create ConfigMap `checkout-config-v2` with `immutable: true`.
2. Deploy Checkout v2 referencing object C2.
3. Verify the Pod template contains the right config revision name.
4. Attempt to edit the immutable ConfigMap and confirm the API rejects data updates.
5. Create `checkout-config-v3` for the next change.
6. Observe the Deployment creating a rollout when the reference changes.

### Exercise C — Comparing env and volume

1. Deploy a Pod using `envFrom` ConfigMap C1.
2. Replace the test object or create a new revision.
3. Verify the environment in the running process does not auto-update.
4. Deploy a Pod mounting a ConfigMap as a volume.
5. Observe projected content updating over time.
6. Confirm the application changes behavior only when reload logic runs.
7. Try mounting with `subPath` and observe it does not receive updates like regular volumes.

### Exercise D — Secret rotation

1. Create credential A for the sandbox database.
2. Create credential B with equivalent permissions while A remains valid.
3. Deploy a v2 pool using B.
4. Check authentication and connection pools.
5. Drain instances still using A.
6. Confirm no clients remain using A.
7. Revoke A and monitor auth failures.
8. Practice rolling back v1 in the lab with a currently valid credential or execute an appropriate bridge config.

### Exercise E — Canary and rollback

1. Keep v1/C1 serving stable.
2. Deploy v2/C2 to the candidate pool.
3. Run smoke tests and verify config applied.
4. Shift 5% of traffic to the candidate.
5. Monitor errors, latency, config skew, and business metrics.
6. Simulate a config validation failure.
7. Pause Canary and route back to v1/C1.
8. Verify candidate receives no new requests and old secrets adhere to policy.
9. Record release ID, image digest, config revision, and decision.

### Lab log

| Milestone | App | Config | Traffic | Config health | Decision |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | C1 | v1 100% | PASS | Stable |
| Expand | v1 | C1 + C2 created separately | v1 100% | Validation PASS | Continue |
| Candidate | v2 | C2 | v1 95%, v2 5% | PASS | Observe |
| Rotation | v1/v2 | Secret A/B overlap | Mixed | Auth PASS | Drain A |
| Failure drill | v2 | C2 invalid | Candidate | Validation FAIL | Pause/rollback |
| Recovery | v1 | C1 | v1 100% | PASS | Verify |
| Contract | v2 | C2/C3 | v2 100% | Legacy usage 0 | Retire after approval |

These states are examples. Record Pod UID, app version, config revision, secret version reference, timestamp, and check results. Never write secret values into the log.

## 19. Self-check questions

1. Why must config version be tracked independently from application version?
2. Which combinations belong in the compatibility matrix during Rolling Update and rollback?
3. Why can adding a new key break an old app even without deleting any keys?
4. Distinguish ConfigMaps used via environment variables vs. volume mounts when the object updates.
5. Why is `subPath` unsuitable if projected config updates are expected?
6. Why do versioned immutable ConfigMaps help Blue-Green and rollback?
7. When should defaults be used vs. failing closed?
8. Why should you not change the type or unit of an existing key in place?
9. What is the sequence for rotating credential A to B with overlap?
10. Why must clients trust the new CA before the server switches to the new certificate?
11. If a ConfigMap volume has changed but the app still uses the old snapshot, what must be done?
12. Why does turning off a feature flag not undo side effects that already happened?
13. How should secret revisions be recorded without exposing credentials?
14. What conditions must be met before retiring an old key or revoking an old credential?

**Reference answers:** (1) the same binary can run with different configs, and config changes independently; (2) v1/C1, v1/C2 if possible, v2/C1, and v2/C2; (3) strict parsers may reject unknown keys; (4) process env does not auto-update, projected volumes may update but the app must reload; (5) `subPath` does not receive projected updates like normal volume mounts; (6) each pool pins the exact revision, avoiding unexpected changes; (7) defaults for safe behavior, fail closed for auth/security/critical business config; (8) old apps may fail to parse or misinterpret semantics; (9) create B, supply to v2, roll out clients, verify no A remains, then revoke A; (10) prevents clients from rejecting the new certificate; (11) validate snapshot then atomically reload or roll out Pods; (12) data, payments, events, or notifications already produced remain; (13) use non-sensitive secret version/reference IDs; (14) all apps/workers/regions migrated, old usage is 0, rollback window closed, and owner approved.

---

**Operational principle:** treat configuration as a versioned contract. Add new keys additively, keep old keys during mixed-version and rollback windows, pin config revisions per pool when needed, verify the app loaded the right revision, and rotate credentials with an overlap phase. Retire old keys or revoke old secrets only after all consumers have migrated and runtime evidence confirms it.
