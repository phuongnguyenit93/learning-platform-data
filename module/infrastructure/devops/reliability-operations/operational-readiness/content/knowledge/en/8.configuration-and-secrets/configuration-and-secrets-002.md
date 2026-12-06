# Defining Authoritative Configuration Sources and Value Precedence

A production service typically receives configuration from many places: application defaults, configuration files, environment variables, startup arguments, centralized configuration management systems, deployment platforms, and secret managers. Without defining which source is authoritative for each value and which rules decide the final value, two instances can run with different configurations, production changes become hard to trace, and incidents drag on because teams do not know which value is actually in effect.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, defining authoritative configuration sources is part of assessing operational readiness before promoting a service to production. The module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore, configurations require an owner, an authoritative source, transparent precedence, change controls, and evidence showing that runtime uses the approved values. Operational Readiness Review (ORR) must confirm both standard configuration and how secrets are provisioned, rotated, and protected.

An "authoritative configuration source" does not necessarily mean a single file or a single tool for the entire system. Authoritative sources are determined per value group and per environment. For example, desired workload configuration may be managed in a repository/IaC; environment-specific values injected via the deployment system; credentials managed in a secret manager; and runtime state observed from the application or platform. What matters is that every key has an owner and a controlled path from the approved value to the effective value.

## 1. Distinguishing configuration, secrets, and runtime state

### 1.1. What is configuration?

Configuration is data that controls how an application or infrastructure behaves and can change by environment, workload, or operational need without altering program logic. Examples:

- Hostnames and endpoints of databases, brokers, and API providers.
- Listener ports, context paths, timeouts, retries, and connection pools.
- Feature flags, load limits, concurrency, and batch sizes.
- Log levels, sampling rates, telemetry endpoints, and health check paths.
- Queue/topic names, retention, schedules, and request size limits.
- Deployment parameters such as replica counts, resource requests/limits, and autoscaling thresholds.

A value may be configuration in one system and business data in another. Define boundaries based on intended use and change permissions.

### 1.2. What is a secret?

A secret is data requiring protection because anyone holding it can authenticate, sign, decrypt, or access resources. Examples: passwords, API tokens, private keys, client secrets, database credentials, signing keys, and certificate private keys.

Secrets can be referenced by configuration, but they require separate lifecycles and access permissions. Secret names, reference paths, versions, and metadata may appear in configuration; actual secret values must not be embedded in source code, images, regular configuration files, logs, or ORR documentation.

### 1.3. Runtime state is not the authoritative source

Values currently running inside a process represent state that has already been loaded or computed from earlier sources. It is useful for verifying what the application is using, but it is not automatically an authoritative source for permanent configuration changes. If an operator edits an instance directly without updating the declarative source, the instance may revert to the old value after a restart or rollout, and other replicas may not receive the change.

Distinguish three layers:

| Layer | Meaning | Examples |
|---|---|---|
| Desired configuration | Values approved and managed as the intended state | Git/IaC, deployment manifests, configuration repositories |
| Delivered configuration | Values supplied to the workload by the platform | ConfigMaps, environment variables, mounted files, secret references |
| Effective runtime configuration | Values the application actually uses after parsing, merging, and validating | Effective timeout, endpoint, feature flag inside the process |

ORR needs a way to link these three layers so reviewers can trace a value from its source to runtime.

## 2. Identifying authoritative sources by configuration group

Do not simply state "configuration lives in environment variables" or "configuration lives in Kubernetes." Those mechanisms are usually where values are delivered, not necessarily where approved values are decided.

### 2.1. Common sources

| Source | Common role | Control points |
|---|---|---|
| Application defaults | Fallback or safe default values | Can become stale; requires documentation and versioning |
| Config files in repository | Shared values, structure, and examples | Change review, no secrets, avoid local machine dependencies |
| Environment-specific config | Values specific to dev/test/staging/prod | Permissions, review, and environment isolation |
| Environment variables | Mechanism to inject values into processes | Variable origin, precedence, exposure, and restart behavior |
| Command-line arguments | Overrides at launch time | Command audits, process lists, and precedence |
| Deployment manifest/Helm values | Workload desired state | GitOps/IaC, review, drift detection, and rollout |
| Central configuration service | Centralized or dynamic configuration | Availability, versioning, access control, caching, and rollback |
| Secret manager | Provisions secrets by identity and version | IAM, rotation, audit, leases, and secret delivery |
| Platform/operator defaults | Values supplied by the platform or operator | Versioning, scope, default behavior, and platform updates |
| Runtime admin interface | Changes taking effect while running | RBAC, audit, expiry, persistence, and cross-replica sync |

A source can be authoritative for one set of keys while acting only as a delivery mechanism for another. For example, Git may be the authoritative source for Helm values; Helm renders manifests; the cluster stores applied manifests; the process receives values via environment variables. Runtime values must be traceable back to the corresponding commit and release.

### 2.2. Building an ownership and source-of-truth matrix

For each configuration group, document the authoritative source, owner, delivery mechanism, and runtime verification point.

| Key group | Reference authoritative source | Owner | Delivery/verification location |
|---|---|---|---|
| HTTP port and listener | Application config/deployment values | Service Engineering | Process args, pod spec, listener health |
| Database endpoint | Environment deployment configuration | Service Owner + Platform | Secret/config reference, connection telemetry |
| Database password | Secret manager | Database/Security Owner | Secret version metadata, auth test; do not expose value |
| Request timeout | Versioned service configuration | Service Engineering | Effective config metadata, traces/metrics |
| Replica count and resource limits | IaC/GitOps manifest | Platform/Operations | Applied workload spec, cluster state |
| Feature flags | Feature management system or release config | Product/Service Owner | Flag audit log, effective state by environment |
| TLS certificates | Certificate manager/PKI | Security/Platform | Certificate inventory, expiry telemetry |
| Temporary log level | Audited runtime config control | Operations Owner | Admin audit, config version, and expiry |

The matrix should state both write-capable sources and read-only sources. If a key can be edited from Git, a portal, a CLI, and a runtime admin interface, choose one official change flow or clearly specify synchronization mechanisms. Multiple editing interfaces do not imply multiple authoritative sources.

## 3. Defining value precedence

When the same key appears in multiple sources, the application or platform needs rules to decide the effective value. This rule is commonly called precedence or override order. There is no universal order across all frameworks and platforms; the order depends on implementation, loaders, profiles, startup arguments, and how configuration is injected.

Therefore, teams must document the exact order in use and verify it through runtime behavior. One example of a precedence order could be:

1. Approved, audited, time-bounded runtime override.
2. Startup command-line argument.
3. Workload environment variable.
4. Configuration injected from deployment/central configuration.
5. Environment-specific configuration file.
6. Shared configuration file.
7. Application default.

This is only an illustrative order for policy design. An actual system may have a different order, or deployment manifests may simply generate environment variables rather than acting as an independent precedence layer inside the application. Describe the actual mechanism rather than copying this list as a default rule.

### 3.1. Precedence must be defined per key

Not every key should be overridable from every source. Examples:

- `server.port` may be overridable by environment or startup argument.
- `database.url` may be supplied via environment-specific config.
- `database.password` should only come from a secret manager or approved secret injection mechanism.
- `security.tls.enabled` may be locked by production policy and cannot be arbitrarily disabled by a runtime operator.
- `feature.checkout_v2` may be managed in a feature flag service with its own audit and rollout policy.

A critical key can have an allowlist of sources permitted to set its value. If a value arrives from a disallowed source, the application should refuse to start or ignore it per defined policy, accompanied by a detectable alert. Do not silently accept sensitive overrides from low-trust sources.

### 3.2. Distinguishing override, merge, and fallback

These three behaviors must be documented separately:

- **Override:** a value from a higher-precedence source completely replaces a lower-precedence value.
- **Merge:** structures are combined according to rules, such as maps merged by key or lists appended/replaced.
- **Fallback:** if a higher-precedence source has no value or is unavailable, the system uses a backup value.

For object or list configurations, merge outcomes vary by library. One loader may replace an entire list, while another merges by index or appends elements. Document how missing keys, empty values, `null`, wrong types, or keys removed from a higher-precedence source are handled.

In particular, `null`, an empty string, and an omitted key can carry three distinct meanings. For example, omitting a key may allow fallback; an empty string may be a valid value; `null` may clear an override or trigger a validation error. Do not guess; test the loader's behavior.

### 3.3. Configuration resolution example

Suppose timeout has the following values:

| Source | Value |
|---|---:|
| Application default | 2,000 ms |
| Shared config file | 2,500 ms |
| Production file | 3,000 ms |
| Environment variable | 3,500 ms |
| Startup argument | 4,000 ms |

If the actual system prioritizes startup arguments over environment variables, the effective value is 4,000 ms. If designed in reverse, the result is 3,500 ms. Inspecting an individual file or manifest alone is insufficient to know which value the process is using.

When reporting, include both the effective value and the winning source, e.g., `request.timeout=4000ms`, `source=command-line`, `config_version=release-2026.12.01`. Never include secret values in debug reports.

## 4. Separating configuration by environment and scope

Each environment may require different endpoints, quotas, logging, replica counts, and feature flags. Distinguish shared configuration from configuration specific to an environment, region, tenant, or workload.

### 4.1. Shared vs. environment-specific configuration

Keep stable, non-sensitive, shared values in a common config layer. Environment-dependent values should be injected via deployment configuration or authorized central configuration. Avoid maintaining full file duplicates for every environment, as they easily drift apart and obscure which changes were intentional.

Example:

```yaml
service:
  name: order-service
  request-timeout: 2500ms
  retry:
    max-attempts: 3
    backoff: 200ms

database:
  pool:
    max-size: 20

observability:
  tracing:
    enabled: true
```

Environment-specific values can be supplied separately:

```yaml
# production values (illustrative)
service:
  request-timeout: 3000ms

database:
  host: order-db.prod.internal
  pool:
    max-size: 40

observability:
  tracing:
    sample-rate: 0.05
```

This example only illustrates layering; key names and merge mechanics must match the actual application. Do not put passwords in these files. Even when a production file contains non-secret values, restrict edit permissions and require reviews because changes can impact capacity, security, or cost.

### 4.2. Do not rely on environment labels as the sole security control

A profile named `prod` or an `ENV=production` variable does not by itself guarantee the application is protected. Critical controls such as mandatory TLS, secret access permissions, network policies, and auditing must be enforced at appropriate layers. Prevent a simple environment variable from disabling critical security controls without review.

### 4.3. Configuration by region, tenant, and workload

When multiple regions or tenants exist, define scope precedence, e.g., global → environment → region → tenant → workload. Specify which keys can be overridden at lower scopes and which keys are locked at higher scopes. Do not allow tenants to override security parameters or resource limits beyond policy bounds.

With a large number of tenants, avoid creating manual configuration files per tenant. Use schemas, policies, and an audited configuration management system; monitor delivery error rates and rollback capability.

## 5. Managing secrets as a separate stream

Secrets require their own authoritative source, access permissions, and lifecycle. Having a secret in an environment variable does not prove it is safely managed; teams must know how secrets are created, stored, provisioned, rotated, revoked, and audited.

### 5.1. Authoritative source for secrets

Typically, a secret manager or PKI system is the authoritative store for managing secrets. Deployment manifests should only contain references or identity bindings so the workload can fetch the secret. If the platform uses Kubernetes Secrets, determine where the secrets originate, how encryption at rest is configured, who has read access, and how rotation works; a Secret object does not automatically replace a full secret management process.

Principles:

- Do not commit secrets to Git, images, public chart values, or shared `.env` files.
- Do not pass secrets via command-line arguments if they can appear in process lists, shell history, or audit logs.
- Prefer workload identity and short-lived credentials when supported by the platform.
- Grant read access only to the exact secret/path/version needed by the workload.
- Do not log secrets, and do not return secrets in health or diagnostic endpoints.
- Use secret references and version metadata for traceability without exposing values.

### 5.2. Secret injection and precedence

Secrets can enter a process via mounted files, environment variables, sidecars/agents, or API calls to a secret manager. Choose the method suited to the platform and reload capabilities. If the same secret key could be set in a file, environment, and remote secret store, mandate a single permitted source and define behavior when that source is unavailable.

With secrets, fallback is often riskier than with regular configuration. If the secret manager is unreachable, falling back to an old password in a file might keep the service running while violating policy or masking a provisioning failure. Clearly define when the application fails closed, when it uses a validly issued cache, and the maximum cache TTL.

### 5.3. Rotation and revocation

A rotation process must define:

- Who or which system initiates rotation.
- How new credentials are generated and when they take effect.
- How the application obtains the new version via reload, restart, or lease refresh.
- Whether there is an overlap window between old and new credentials.
- How to confirm every replica is using the new version.
- When the old credential is revoked.
- How to roll back if the new credential fails to work.
- Alerts when secrets approach expiry, leases expire, or rotation fails.

For certificates, also track expiration dates, chains, hostnames, and reload processes. A rotation that succeeds in the secret manager while processes still serve the old certificate is not complete.

## 6. Static configuration, dynamic configuration, and application timing

Not every configuration change can take effect immediately while the process is running. Every key must declare how it is applied and the risks of changing it.

| Type | Common application method | Examples |
|---|---|---|
| Startup-only | Read only at startup; requires restart/rollout | Listener port, datasource pool, JVM/runtime options |
| Reloadable | Can reload files or signals via application mechanism | Log level, certificates, certain routing rules |
| Dynamic/remote | Updated via control plane or config service | Feature flags, certain quotas or policies |
| Immutable per release | Tied to artifact/release, unchanged at runtime | Schema compatibility, build-time features, protocol contracts |

Document which keys belong to which type. If a startup-only value is changed via a portal without restarting, the control plane may report updated status while the process still runs the old value. Conversely, dynamic config may update some replicas before others; define how to detect inconsistent states.

### 6.1. Safe change distribution

A production configuration change should have:

1. Request and purpose of the change.
2. Appropriate owner and reviewer.
3. Old value, new value, or a safe diff that does not expose secrets.
4. Scope of affected environments/workloads/tenants.
5. Pre-application schema and policy checks.
6. Rollout, observation, and rollback plans.
7. Effective time and runtime evidence that the configuration was received.

For high-impact changes, roll out via canary or subsets of replicas, monitoring SLIs and errors before expanding. For feature flags, define owner, audience, rollout percentage, disable conditions, and expiration dates to prevent temporary flags from persisting indefinitely.

### 6.2. Dynamic configuration requires a consistency model

When a config service distributes changes, instances may receive values at different times. Document whether the system requires eventual convergence or simultaneous versioned application. For security parameters or schemas that break under inconsistency, use staged rollouts, compatibility windows, or barriers before advancing.

Applications should expose a config version or revision so logs/metrics indicate which version each instance runs. Do not place full configurations or secrets into metric labels; only record safe revisions/identifiers.

## 7. Validating configuration before use

A value from the right source with the wrong type, out-of-bounds range, or incompatibility can still break a service. Validation must happen at appropriate times, typically on config load or before rollout.

### 7.1. Validation layers

- **Syntax:** files or payloads parse cleanly.
- **Schema/type:** keys exist with correct types, structure, and schema versions.
- **Required fields:** mandatory keys are present.
- **Range:** timeouts, ports, pool sizes, and retry counts fall within reasonable bounds.
- **Cross-field constraints:** related values are consistent, e.g., min pool does not exceed max pool.
- **Environment policy:** production forbids debug mode or test endpoints.
- **Reference validation:** hostnames, secret references, certificates, and dependencies exist.
- **Compatibility:** values are compatible with the application version and deployment platform.
- **Authorization:** the modifier has permission to edit that key in the allowed scope.

### 7.2. Fail fast and safe error messages

If critical configuration is invalid, the application should abort startup or reject the update per policy rather than running with undefined values. Error messages should state the key, source, error type, and revision; never print secret values or full sensitive configurations.

Example property checks:

```yaml
validation:
  request-timeout:
    required: true
    type: duration
    min: 100ms
    max: 30s
  database.pool.max-size:
    required: true
    type: integer
    min: 1
    max: 100
  security.tls.enabled:
    required: true
    allowed-in-production: [true]
```

This illustrates a policy representation, not a specific framework schema. Real rules must be enforced via validation libraries, admission policies, CI checks, or appropriate mechanisms.

## 8. Detecting configuration drift

Configuration drift occurs when the actual configuration diverges from the approved desired state. Drift can arise from manual edits, hotfixes, out-of-band deployments, auto-updating operators, differing secret versions, or an instance failing to receive new configuration.

### 8.1. Types of drift

- **Source drift:** repositories or IaC no longer reflect actual changes.
- **Environment drift:** staging and production differ beyond declared differences.
- **Replica drift:** instances of the same service run different configuration revisions.
- **Runtime drift:** processes retain old values after the config source changed.
- **Secret drift:** workloads use different secret versions or revoked secrets.
- **Policy drift:** network rules, IAM permissions, or security settings diverge from standard policies.

### 8.2. Detection and remediation

Reconcile desired state against applied state and effective runtime metadata. Use IaC plan/diff, GitOps reconciliation, deployment inventories, config revisions, audit logs, and telemetry. For secrets, compare versions/rotation status or safe fingerprints; never read and log secret values into drift tools.

When drift is detected:

1. Determine the scope, timestamp, and origin of the change.
2. Assess impact on security, SLIs/SLOs, capacity, and business behavior.
3. Confirm whether the change was an approved emergency change.
4. Decide whether to bring the authoritative source in line with actual state or restore runtime to the approved state.
5. Execute via an audited change/release process.
6. Verify all instances converge on the target revision.
7. Document root cause and preventive actions.

Do not automatically overwrite all drift without evaluation. An emergency change may be mitigating an active incident; record and formalize it post-incident before rolling back.

## 9. Access permissions and configuration change control

Not everyone with deploy permissions should be able to edit all configurations or read all secrets. Apply role- and scope-based access control:

- Developers can propose configuration changes in repositories and development environments.
- Service Owners approve keys affecting business behavior or SLOs.
- Platform/Operations manages deployments, resources, and platform configurations within scope.
- Security/Secret Owners manage secret permissions, certificates, and sensitive policies.
- On-call may hold limited, audited, expiring emergency override permissions.

Organizations can combine separation of duties, pull request reviews, approval policies, RBAC/ABAC, and audit logs. For sensitive keys, define who can modify, who can read, and who can approve exceptions.

Every change should record actor, timestamp, reason, source, revision, scope, outcome, and ticket/change ID. Audit logs must never record plaintext secrets. Runtime overrides need an expiration, owner, and automatic revocation or review reminders.

## 10. Example of defining precedence in a service

Suppose an API has the following configuration sources:

| Key | Default | Production file | Environment | Startup argument | Allowed sources |
|---|---|---|---|---|---|
| `server.port` | 8080 | 8080 | 8081 | 8082 | File, environment, startup |
| `request.timeout` | 2s | 3s | 3500ms | 4s | File, environment, startup |
| `database.url` | None | Internal endpoint | Deployment endpoint | Disallowed | Environment/deployment only |
| `database.password` | None | None | Secret reference/injection | Disallowed | Secret manager only |
| `security.tls.enabled` | true | true | Override disallowed | Override disallowed | Locked by production policy |
| `feature.new-checkout` | false | false | Unused | Unused | Feature flag service |

Suppose the application ranks startup arguments above environment, environment above production file, and production file above defaults. Effective `request.timeout` is 4 seconds. `database.url` is accepted only from the deployment environment; if missing, the application fails fast. `database.password` is fetched from the secret manager via workload identity. `security.tls.enabled` is locked to `true` by production policy, so an unauthorized environment variable cannot disable TLS.

This example shows that precedence should not be one uniform ladder for all keys. Some keys permit controlled overrides; some are policy-locked; some have only one valid source. Encode these rules in schemas or policies that can be checked automatically.

## 11. Authoritative configuration records and source metadata

For each critical key, record:

| Field | Meaning |
|---|---|
| `key` | Stable configuration name |
| Description | Impact and purpose of the value |
| Type/schema | Type, unit, range, and validation |
| Scope | Global, environment, region, tenant, or workload |
| Authoritative source | Official source permitted to make changes |
| Allowed overrides | Permitted override sources and precedence order |
| Merge behavior | Replace, merge, append, or fallback |
| Required/optional | Whether mandatory or has a default |
| Sensitivity | Public, internal, sensitive, or secret reference |
| Apply mode | Startup-only, reloadable, dynamic, or immutable |
| Owner | Person/team accountable for the key and policy |
| Runtime verification | Where effective values/revisions are verified |
| Rollback | How to revert to the prior value/revision |
| Evidence | Related commits, deployments, audits, and tests |

### 11.1. Example metadata manifest

```yaml
configuration:
  - key: request.timeout
    description: "Maximum time for synchronous request processing"
    type: duration
    unit: milliseconds
    scope: environment
    authoritative_source: service-config-repository
    allowed_overrides:
      - environment-deployment
      - startup-argument
    precedence: "startup-argument > environment > production-file > default"
    merge: replace
    required: true
    sensitivity: internal
    apply_mode: startup_only
    owner: service-engineering
    validation:
      min: 100ms
      max: 30s
    runtime_verification: effective-config-metadata
    rollback: previous-approved-config-revision

  - key: database.password
    description: "Database credential"
    type: secret-reference
    scope: workload
    authoritative_source: secret-manager
    allowed_overrides: []
    precedence: "secret-manager-only"
    merge: replace
    required: true
    sensitivity: secret
    apply_mode: restart_or_supported_refresh
    owner: database-security-owner
    runtime_verification: secret-version-metadata
    rollback: previous-valid-secret-version
```

This is sample metadata, not an application config file. `precedence` values must match actual loaders and policies. Never store secret values in metadata.

## 12. Testing precedence and authoritative sources

Precedence must be tested as part of the application and deployment pipeline. Reading documentation alone does not prove the loader implements the right order.

Tests should cover:

1. **Default test:** with no overrides, the application uses expected defaults.
2. **Single-source test:** each individual source loads keys and types properly.
3. **Conflict test:** the same key has multiple values; the higher-precedence source wins per rule.
4. **Disallowed-source test:** unauthorized sources cannot override locked keys.
5. **Merge test:** maps/lists/null/empty are handled according to published semantics.
6. **Missing-required test:** missing mandatory keys cause startup or reload to fail safely.
7. **Invalid-value test:** wrong types or out-of-range values are rejected without exposing secrets.
8. **Environment-isolation test:** production values do not leak into dev/test and vice versa.
9. **Secret-access test:** workloads with the right identity read required secrets; other identities are denied.
10. **Rotation test:** the application adopts new secret/certificate versions per procedure.
11. **Runtime-convergence test:** all replicas receive the same revision within target timelines.
12. **Rollback test:** reverting to the previous config revision succeeds and effective behavior is verified.

### 12.1. Example precedence test using simulated configuration

A simple test can set different values in each source to prove which source wins. Hypothetical example:

```text
default:             request.timeout = 2000ms
production file:     request.timeout = 3000ms
environment:         REQUEST_TIMEOUT = 3500ms
startup argument:    --request.timeout=4000ms
expected effective:  request.timeout = 4000ms
expected source:     startup argument
```

Tests should verify both the final value and its origin if the framework exposes it. Then test a locked key, such as `security.tls.enabled`, to ensure an environment variable cannot alter production policy. Do not print full environments or process arguments into CI logs if they could contain credentials.

## 13. Linking configuration to observability and runbooks

When an incident happens, on-call staff need to know which revision an instance runs and which source supplied the effective value. Applications can expose safe metadata such as:

- Config revision or deployment release ID.
- Profile/environment name and config schema version.
- Timestamp of most recent configuration load.
- Synchronization status across replicas.
- Secret version identifier or safe certificate serial/fingerprint.
- Critical keys and the winning precedence source, if permitted for internal disclosure.

Do not expose secret values, tokens, private keys, or full configurations via public health endpoints. Internal diagnostic endpoints also require authentication/authorization and sensitive-field filtering.

Dashboards can track instance counts by config revision, time from release to convergence, load/reload failures, config fetch latency, secret refresh failures, certificate expiry, and drift. Alerts must map to specific owners and runbooks.

Runbooks should instruct how to:

1. Identify the release and config revision of affected instances.
2. Check the authoritative source, commit/change record, and key precedence.
3. Compare desired, delivered, and effective runtime states.
4. Check validation errors, config service availability, and secret version metadata.
5. Identify the scope of unconverged replicas/regions/tenants.
6. Roll back or publish fixed configuration through an approved process.
7. Verify SLIs/SLOs and runtime state after the change.
8. Revoke emergency overrides and update the authoritative source if needed.

## 14. Common errors

| Error | Consequence | Remediation |
|---|---|---|
| Not defining an authoritative source | Teams edit in multiple places without knowing which value is approved | Create a key/source/owner matrix |
| Assuming all frameworks share the same precedence | Runtime values differ from expectations | Document actual order and test conflicts |
| Using environment variables for all data types | Secrets may leak via diagnostic/process context and are hard to rotate | Use a secret manager and controlled injection |
| Multiple sources writing to the same key | Drift and hard-to-trace changes | One authoritative source; others only deliver or override by policy |
| Not distinguishing merge vs. replace | Lists/maps get combined unintentionally | Define merge semantics per data type |
| Treating runtime overrides as permanent state | Restarts lose changes or replicas diverge | Persist back to authoritative source and set override expiry |
| Skipping config validation | Service runs with invalid or unsafe values | Schema, range, cross-field, and policy validation |
| Not checking config revision on replicas | Part of traffic runs with stale values | Track convergence and alert on revision skew |
| Falling back to old secrets on secret manager errors | Uses revoked or unsafe credentials | Define fail-closed rules or bounded cache leases |
| Rotating without verifying process reload | New secret exists while workloads still use old secret | Track versions/fingerprints and confirm across all replicas |
| No rollback path | Bad configuration changes prolong incidents | Store previous revisions and practice rollbacks |
| Logging configs/secrets | Data and credential exposure | Redaction, metadata allowlists, and log testing |

## 15. Bringing configuration sources and precedence into ORR

Reviewers must verify that configurations are traceable, changes are controlled, and runtime states are verifiable.

| ORR question | Appropriate evidence |
|---|---|
| Does each key group have an authoritative source and owner? | Configuration inventory, ownership matrix, service catalog |
| Is precedence documented and tested? | Loader documentation, conflict tests, schema/policy |
| Are any keys locked or override-restricted? | Policies, admission checks, production configuration tests |
| Is environment-specific configuration controlled? | Git/IaC, environment diffs, deployment approvals |
| Are secrets managed separately and kept out of artifacts? | Secret manager policy, scan results, workload identity, access audits |
| Do rotation and revocation work? | Rotation exercises, version metadata, expiry alerts, runbooks |
| Can runtime trace back to source and revision? | Effective config metadata, release ID, config convergence dashboard |
| Does dynamic config have consistency and rollback? | Config service design, rollout tests, revision/rollback evidence |
| Is drift detected and handled? | IaC/GitOps diffs, audit logs, drift alerts, incident records |
| Can on-call staff investigate configuration issues? | Runbooks, access permissions, dashboards, and drills |

Release-blocking issues include: not knowing which source has authority to change production credentials, secrets stored in artifacts, security keys arbitrarily overridable, replicas running incompatible configurations, or lacking a rollback mechanism. Exceptions require an authorized risk acceptor, scope, mitigations, and an expiration date.

## 16. Completion criteria

A configuration profile is ready for ORR when it satisfies the following conditions:

1. Configuration groups and secrets are clearly classified.
2. Each critical key has an authoritative source, owner, and scope.
3. Allowed overrides, precedence, merge, fallback, and empty/null value handling are defined.
4. Shared configuration is appropriately separated from environment/region/tenant-specific configuration.
5. Secrets have authoritative sources, least-privilege permissions, injection, rotation, expiry, and revocation processes.
6. Each key has an apply mode: startup-only, reloadable, dynamic, or immutable.
7. Schemas, types, ranges, required fields, and cross-field constraints are validated.
8. Tests prove precedence, disallowed overrides, secret access, and rollback.
9. Desired, delivered, and effective runtime configurations can be reconciled.
10. Drift, config revisions, secret rotation, and replica convergence have suitable dashboards/alerts.
11. Changes have owners, approvals, audit trails, and runbooks.
12. ORR evidence shows production configuration matches the approved state.

When authoritative sources and precedence are defined key by key, teams can explain why a value is in effect, who is authorized to change it, and how to recover if a configuration is wrong. That reduces drift across environments, protects secrets, and anchors production operations on verifiable state.
