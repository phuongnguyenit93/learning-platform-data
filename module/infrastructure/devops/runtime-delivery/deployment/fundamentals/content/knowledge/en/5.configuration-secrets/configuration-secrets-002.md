# Configuration Sources: Files, Environment Variables, and Configuration Services

An application typically runs across multiple environments such as development, staging, and production. The source code may be identical, but database addresses, dependent service endpoints, resource limits, log levels, and operational options will differ. If these values are hardcoded into code or artifacts, each environment easily becomes a separate application build and releases become difficult to control.

Configuration management is a critical part of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. Deployment teams must determine which values belong to configuration, which are secrets, which source supplies each value, and how to validate them before opening traffic. Three common sources are configuration files, environment variables, and centralized configuration services. Each source has different distribution, update, security, and operational characteristics.

## 1. What Is Configuration and Why Separate It from Source Code?

**Configuration** is the set of values that controls how an application behaves in a specific environment without requiring changes to source code. Examples include:

- Endpoints for databases, caches, message brokers, or external services.
- Listening ports, timeouts, retries, connection pools, and concurrency limits.
- Log levels, sampling rates, and telemetry collector addresses.
- Worker counts, batch limits, and task execution durations.
- Feature flags, maintenance modes, and behavioral options that vary by environment.

An application can include safe default configuration in its artifact and then receive environment-specific values at startup or runtime. This approach allows building an artifact once and deploying that same artifact across multiple environments.

Three categories of data must be distinguished:

| Category | Examples | Management Approach |
|---|---|---|
| Code and artifacts | Order-processing logic, binaries, container images | Version control, build, and release |
| Regular configuration | Timeouts, endpoints, log levels, feature flags | Files, environment variables, or config service |
| Secrets | Passwords, API tokens, private keys, credentials | Secret manager or controlled secret distribution mechanism |

A value can be configuration from a technical standpoint while still being a secret from a security standpoint. For example, a database URL may be configuration, whereas a username/password or token inside a connection string is a secret. Not everything in a configuration file should be treated as public data.

### Goals of Configuration Management

A sound configuration management system should satisfy the following:

1. **Separation of code and environment:** changing an endpoint or timeout does not force rebuilding the artifact.
2. **Authoritative source:** knowing where the current value comes from and who is permitted to change it.
3. **Verifiability:** validating data types, value ranges, and cross-field relationships before the application serves traffic.
4. **History:** knowing what change occurred, by whom, when, and why.
5. **Secure distribution:** restricting read access and preventing secret leaks through logs, repositories, or diagnostic systems.
6. **Resilience:** if a configuration source is temporarily unreachable, the application exhibits predictable behavior.
7. **Rollback capability:** restoring a compatible configuration version when a change causes errors.

## 2. First Source: Configuration Files

Configuration files store values in structured text or simple formats. Common formats include YAML, JSON, TOML, INI, and properties. The application reads the file at startup or reloads it when changes occur.

For example, a YAML file for an orders service:

~~~yaml
server:
  port: 8080
  request_timeout_ms: 2500

database:
  host: orders-db.internal
  port: 5432
  name: orders

logging:
  level: INFO

workers:
  concurrency: 8
  batch_size: 100
~~~

This file contains regular parameters. Database authentication credentials are supplied through a separate secret channel and are not written into examples or committed to a repository.

### 2.1. Default Files and Environment-Specific Files

An application may package a default file with the artifact, for example:

- application-default.yaml: safe default values.
- application-staging.yaml: values for staging.
- application-production.yaml: values for production.

Another approach is maintaining a single configuration structure and mounting the environment-specific file at the path read by the application. The second approach avoids packing every environment's configuration into the artifact, but requires ensuring the right file version is distributed to the right workload.

Default files should only contain values that are safe to use when configuration is missing. Defaults should never point to production or open broad access, because an incompletely configured environment could inadvertently connect to a live system.

### 2.2. Advantages and Limitations

**Advantages:**

- Clear structure, well-suited for multiple nested parameter groups.
- Easy to review via diffs in version control systems.
- Can be stored alongside deployment manifests or mounted from a ConfigMap/config volume.
- Easy to validate syntax and schema before deployment.
- Can be distributed as a versioned and checksummed unit.

**Limitations:**

- Replacing a file does not automatically mean the application picks up new values; the application must support reload or be restarted.
- A large file can cause a small change to touch many unrelated parameters.
- Packaging files inside an image means configuration updates often require building/deploying a new artifact.
- If multiple replicas read files at different times, they may run with differing configurations.
- Files containing secrets can leak through repositories, image layers, backups, or uncontrolled filesystem permissions.

### 2.3. Loading Files Safely

Applications should:

1. Read the file from a clearly defined path.
2. Parse according to the documented format.
3. Validate schema, data types, and required values.
4. Merge with default configuration and override sources in the specified order.
5. Construct a complete configuration object in memory.
6. Begin accepting requests only when the configuration is valid.

During a reload, read, parse, and validate the entire new file into a temporary structure. Swap the active configuration only after all checks succeed. If the new file has syntax errors or missing required fields, continue using the previously valid configuration and emit an alert. Never update fields partially one by one, which could cause concurrent requests to observe a half-old, half-new configuration.

If a system replaces a file by overwriting it in place, a reading process may encounter a partially written file. Write to a temporary file completely and then perform an atomic replacement as supported by the filesystem and platform.

## 3. Second Source: Environment Variables

Environment variables are name-value pairs passed into a process at launch. Many runtimes and deployment platforms support this method to supply configuration without modifying the artifact.

Example:

~~~text
APP_PORT=8080
APP_LOG_LEVEL=INFO
APP_DATABASE_HOST=orders-db.internal
APP_DATABASE_PORT=5432
APP_WORKER_CONCURRENCY=8
~~~

The application reads variables by agreed-upon names, converts strings to appropriate data types, and validates them. Conventions for prefixes, casing, and name mapping are needed to avoid collisions with OS or library variables.

### 3.1. Advantages

- Simple to pass through container runtimes, process supervisors, and CI/CD systems.
- Well-suited for a moderate number of flat parameters.
- Values can be changed per environment without modifying the image.
- Compatible with many languages and frameworks.
- Easy to combine with secret injection if the platform provides appropriate protection mechanisms.

### 3.2. Limitations

- All values are typically represented as strings; the application must parse and validate them.
- Nested structures and complex lists are hard to represent, often leading to hard-to-read naming conventions.
- A process's environment variables are usually determined at startup. Changing a value in the control plane does not automatically update the environment of a running process.
- Values may appear in process inspections, crash dumps, diagnostic bundles, or logs if the application prints the full environment.
- Many scattered variables make version management and change review harder compared to a schema-backed configuration file.

Do not use environment variables as a store for large data or deeply nested configuration. As parameter counts grow, environment variables can point to a file path or a config service reference while detailed structure lives in a more suitable source.

### 3.3. Parsing and Validation

For example, `APP_WORKER_CONCURRENCY` holds the string `"8"`. The application must parse it as an integer and verify it is greater than 0 and does not exceed supported limits.

Common errors include:

- A required variable does not exist.
- A string cannot be parsed into a number or boolean.
- A value has the right type but falls outside the allowed range.
- A variable name does not match the application's naming convention.
- A variable from one environment is mistakenly applied to another environment.

Fail fast when required configuration is invalid. An application should not start with concurrency set to 0 or an empty endpoint and only discover the error when live requests arrive.

## 4. Third Source: Centralized Configuration Services

A configuration service stores and distributes configuration from a centralized management point. Applications or runtime agents access this service via API, SDK, sidecar, or synchronization mechanisms.

Configuration services typically support:

- Managing multiple applications, environments, regions, and tenants.
- Storing configuration versions, change history, and actor records.
- Read/write access control by service identity or admin group.
- Dynamic configuration distribution and change notifications.
- Configuration rollouts by group, percentage, or condition.
- Auditing, approvals, and rollbacks to previous versions.

Some systems focus on operational parameters; others support feature flags, policies, or secrets. Clearly define which capabilities belong in a config service and which must use a dedicated secret manager.

### 4.1. Typical Access Flow

~~~mermaid
flowchart LR
    O[Operator or pipeline] -->|Validate and publish| C[Configuration service]
    C -->|Versioned config| A[Application or config agent]
    A --> V[Validate and apply]
    V --> R[Runtime behavior]
    R --> M[Metrics and logs]
    M --> O
~~~

A pipeline or authorized operator publishes updated configuration to the service. Each configuration revision is validated and versioned. The application retrieves the version matching its service and environment, validates it, and applies it. Telemetry indicates which version is active and the impact of the change.

### 4.2. Advantages

- A single place to manage configuration across multiple services and environments.
- Parameters can be changed without building a new artifact.
- Supports centralized access control, auditing, and approvals.
- Easy to implement controlled rollouts and rollbacks to previous versions.
- Can deliver configuration per tenant, region, or user group.

### 4.3. Costs and Risks

- The application depends on the network and availability of the configuration service.
- Identity, access permissions, certificates, and transport encryption must be managed.
- A centralized configuration error can affect many services simultaneously.
- Dynamic changes may cause replicas to apply updates at different times.
- Caching, retries, timeouts, and disconnected behavior must be designed.
- A centralized management system can become a high-impact control point, so blast radius must be limited.

Applications should not call the config service synchronously on every request. Typically, the application loads configuration at startup, keeps a valid copy in memory, and updates via polling, watch, or push notification. Business requests read the already-applied configuration rather than waiting on remote configuration queries.

### 4.4. Caching and Behavior When the Config Service Is Unavailable

The following cases must be clearly defined:

- **Fresh startup:** if required configuration is missing and the config service is unreachable, the application should not become Ready.
- **During operation:** if a valid configuration is already loaded, the application can continue using the cached copy while disconnected.
- **Invalid new update:** reject applying it, keep the previous version, and emit an alert.
- **Stale cache:** decide based on parameter criticality; some fields can safely be used temporarily, while others require stopping or entering a safe mode.
- **Connection recovery:** resynchronize versions, check ordering, and apply the latest change consistently.

There is no one-size-fits-all fallback policy for every application. A dashboard timeout can tolerate being stale for a few minutes; a policy controlling payments or access permissions may require faster and stricter updates.

## 5. Comparing the Three Configuration Sources

| Criterion | Configuration File | Environment Variable | Config Service |
|---|---|---|---|
| Structure | Strong for nested structures | Primarily name/string pairs | Depends on schema and API |
| Distribution | Image, volume, mount, or file sync | Process/container runtime | API, SDK, agent, or sidecar |
| Runtime changes | Requires reload or restart | Usually requires process restart | Can support dynamic updates |
| Versioning and audit | Via Git/artifact or storage system | Depends on pipeline/orchestrator | Usually built-in if designed for it |
| Multi-environment | Separate files or overlays | Different values per environment | Namespaces/contexts per environment |
| Runtime network dependency | Not required once file is present | Not required once process starts | Typically required during sync |
| Best suited for | Structured config changing with releases | Flat parameters, bootstrap, and overrides | Centralized config, dynamic changes, multiple services |
| Primary risks | Wrong file, version skew, filesystem permissions | Parse errors, leakage via diagnostics, restarts | Central service dependency, blast radius |

No single source is best in every situation. All three can be combined: files provide default structure, environment variables pass deployment parameters, and a config service manages values that need centralized runtime updates.

## 6. Defining Precedence Order Across Multiple Sources

When a parameter appears in multiple sources, the application must define which source takes precedence. Otherwise, the same configuration may yield different results across frameworks, runtimes, and startup methods.

An example order:

1. Safe default values in the application.
2. Configuration file selected for the environment.
3. Environment variables provided by the deployment system.
4. Override values from the config service for fields permitted to change dynamically.

This is only a sample convention, not a mandatory standard. Organizations may choose a different order, provided it is documented and tested automatically. Certain sensitive fields should have a single authoritative source; for instance, secrets should not be arbitrarily overridden by default files or unprotected environment variables.

Record the source of each value without logging sensitive values themselves. For example, diagnostics can indicate that `APP_DATABASE_HOST` came from the environment and `APP_LOG_LEVEL` came from a file, without printing credentials or tokens.

### Configuration Merge Example

Suppose the default file declares:

~~~yaml
server:
  port: 8080
logging:
  level: INFO
workers:
  concurrency: 4
~~~

The production environment provides `APP_WORKERS_CONCURRENCY=8`. The config service sets `logging.level=WARNING` to reduce log volume during an operational window. After merging in the defined order, the application runs with port 8080, concurrency 8, and log level WARNING.

Crucially, each field must have clear rules. Do not let an entire object from a config service overwrite a whole file if only one field is meant to change, because other fields could be accidentally deleted or reverted to old values.

## 7. Schemas, Data Types, and Validation

Configuration is also application input data. It must be validated just like incoming requests or messages.

A schema can describe:

- Required and optional fields.
- Data types: string, integer, boolean, duration, URL, list, or object.
- Default values and valid ranges.
- Relationships between fields.
- Schema version and compatibility rules.

For example, timeout must be greater than 0; min replicas must not exceed max replicas; if TLS is enabled, a valid certificate reference must exist; if retries are greater than 0, total retry duration must be bounded so it does not exceed the request deadline.

Validation can be divided into three layers:

1. **Syntax:** the file parses cleanly and variables are properly formatted.
2. **Schema and value range:** types match, required fields are present, and values stay within limits.
3. **Semantics and dependencies:** endpoints resolve, ports are appropriate, feature flags do not create conflicting combinations, and dependencies meet required conditions.

Not every dependency check belongs in a liveness probe. A health check endpoint may report readiness as false when the application genuinely cannot serve; however, liveness should not force continuous process restarts just because an external service is experiencing an outage.

## 8. Managing Configuration by Environment and Release Lifecycle

Configuration must accompany the release process. Every release should know which configuration version it is using so behavior can be explained and restored if needed.

A typical management model includes:

- **Base config:** shared default values containing no secrets.
- **Environment overlay:** values specific to development, staging, or production.
- **Deployment override:** parameters supplied by the pipeline or orchestrator for a specific deployment.
- **Dynamic config:** the subset permitted to change while the application is running.
- **Secret reference:** references to secrets supplied through a dedicated system.

Avoid copying entire configuration files across environments and editing them manually. That makes it easy for staging and production to diverge structurally or miss new fields. Keep a shared schema and override only values that genuinely differ.

### Associating Configuration with Releases

Record the following metadata in the release record:

- Artifact digest and release ID.
- Config version or revision.
- Environment and region.
- Timestamp applied.
- Validation results.
- Actor or pipeline that executed the change.
- Smoke test and post-apply metric results.

That way, when the error rate rises after a deploy, operations can determine whether the cause was a code change, a configuration change, or both.

### Avoiding Configuration Drift

Configuration drift is the divergence between declared canonical configuration and live active values. Drift can result from manual edits, another pipeline, a config service, or emergency actions.

You need drift detection, a clear canonical source of truth, and a reconciliation process. Do not blindly overwrite live changes without reviewing the diff; an emergency change may currently be keeping the system healthy. After resolving an incident, update the canonical source so the next deployment does not wipe out an accepted fix.

## 9. Safely Updating Configuration While a Service Is Running

A configuration change can affect all replicas simultaneously. For instance, reducing a timeout too aggressively can increase errors; raising concurrency can overload the database; enabling a feature flag for all users can open an unverified code path.

An update procedure should include:

1. Identifying the changed field, owner, and rationale.
2. Validating schema, value ranges, and cross-field relationships.
3. Assessing dependencies, blast radius, and rollback procedure.
4. Applying to a test environment or a small subset first if possible.
5. Monitoring metrics, logs, traces, and business indicators.
6. Expanding scope incrementally.
7. Confirming replicas are running the intended configuration version.
8. Storing an audit record and post-change results.

### Dynamic Reload vs. Restart

Not all parameters can be reloaded safely.

| Parameter Group | Typical Update Method | Notes |
|---|---|---|
| Log level | Can be dynamically reloaded | Guard against excessive log volume |
| Feature flag | Can be dynamically updated | Roll out by cohort and maintain a kill switch |
| Timeout/retry | Can be reloaded if client supports it | Check total deadline and dependency load |
| Connection pool | May require recreating the pool | Avoid closing in-flight connections |
| Listen port | Usually requires restart or endpoint swap | Must coordinate routing |
| Runtime heap/GC options | Usually requires restart | Values are bound at process launch |
| TLS certificate | Can be reloaded if server supports it | Verify chain, expiry, and key pair |

When a restart is needed, use an appropriate rollout strategy to prevent all replicas from going down at once. When dynamically reloading, the application still must validate and apply atomically so every request observes a consistent configuration version.

## 10. Configuration and Secrets: Security Boundaries

Secrets should not be treated like ordinary configuration fields. Passwords, tokens, private keys, certificate private keys, and credentials require separate lifecycles, access permissions, and rotation procedures.

Key principles:

- Do not commit secrets into Git, default configuration files, or images.
- Use a secret manager or platform secret distribution mechanism.
- Prefer workload identity so applications acquire access without storing long-lived credentials.
- Grant read permissions only for the exact secrets required by a given workload.
- Encrypt in transit and at rest according to system capabilities.
- Do not print secrets into logs, exceptions, traces, metric labels, or diagnostic dumps.
- Plan credential rotation so old and new versions can coexist during a transition window.
- Revoke secrets and permissions when a workload or service is decommissioned.

Environment variables can be used to pass secrets in some environments, provided the risks of process inspection, crash dumps, and debugging tools are understood. If the platform supports mounting secrets as files with restricted filesystem permissions or retrieving them directly via a secret manager SDK, evaluate those options against your system's threat model.

Configuration files can hold secret references instead of secret values. For example:

~~~yaml
database:
  host: orders-db.internal
  credential_ref: secret://production/orders-db
~~~

The reference string above merely illustrates the concept; actual syntax depends on the secret manager. The application or agent uses workload identity to fetch the credential and keeps the value only in memory or suitably protected temporary storage.

## 11. Practical Example: Configuring the orders-api Service

Suppose `orders-api` runs in development, staging, and production. Source code and image are identical; environment-specific values are supplied separately.

**The default configuration file** contains the port, default log level, timeout, and worker structure. It does not contain production addresses or credentials.

~~~yaml
server:
  port: 8080
  request_timeout_ms: 2500

logging:
  level: INFO

database:
  port: 5432
  name: orders

workers:
  concurrency: 4
  batch_size: 100
~~~

**Environment variables** provide deployment values such as database host, log level, or concurrency. The pipeline selects the environment and supplies the right values from a controlled configuration store.

~~~text
APP_DATABASE_HOST=orders-db.production.internal
APP_LOG_LEVEL=WARNING
APP_WORKERS_CONCURRENCY=8
~~~

**The secret manager** holds the database credentials. The workload receives read access to the exact secret via a platform-issued identity. Credential values are never placed in template files or regular configuration variables.

**The config service** manages a feature flag that can change at runtime, such as enabling a new order-processing flow for a group of tenants. The application loads the config version, validates it, applies it, and attaches that version to telemetry.

During deployment, the application loads default configuration, environment overlay, environment variables, and dynamic config in the defined order. After validation, it connects to dependencies and becomes Ready. If the config service temporarily loses connectivity, the application retains the cached valid dynamic config according to policy. If a fresh startup lacks required configuration, the application does not report Ready and the pipeline halts the rollout.

When a timeout change is needed, the team updates the canonical configuration source, validates in staging, applies to a small group of replicas, and monitors p95 latency, error rate, and database connections. If metrics degrade, the team rolls back to the previous config version and confirms all replicas have returned to the prior configuration.

## 12. Common Mistakes

- **Hardcoding endpoints and parameters:** each environment requires building a separate artifact, making accidental mis-releases easy.
- **Using unsafe defaults:** missing variables leave the application running with unintended permissions or endpoints.
- **Skipping type and range validation:** malformed strings only trigger errors when real requests arrive.
- **Having multiple sources without precedence:** the same parameter receives different values depending on how the process was launched.
- **Writing secrets in files or images:** secrets persist in Git history, image layers, or backups.
- **Printing the entire environment for debugging:** tokens and credentials can appear in logs or crash reports.
- **Expecting environment variables to self-update:** running processes retain the environment received at startup.
- **Reloading fields individually:** concurrent requests can read an inconsistent configuration.
- **Depending on the config service on every request:** a network issue turns the configuration service into a single point of failure on the business request path.
- **Having no cache/fallback:** losing connection to the config service takes down all replicas even when a valid configuration is already known.
- **Not linking config versions to releases:** makes root-cause analysis difficult when behavior changes after a release.
- **Applying wide configuration changes all at once:** a bad value can impact multiple services or tenants simultaneously.

## 13. Configuration Design and Operations Checklist

### Design

- [ ] Code, regular configuration, and secrets have been classified.
- [ ] Every parameter has a name, data type, unit, and valid range.
- [ ] Safe defaults and required-field rules exist.
- [ ] Canonical sources and precedence order are documented.
- [ ] Per-environment configurations share a common schema.
- [ ] Artifacts contain no production-specific values.

### Security

- [ ] Secrets are stored and distributed through a dedicated mechanism.
- [ ] Workload identity and read permissions are scoped to least privilege.
- [ ] Secrets do not appear in logs, traces, images, or Git.
- [ ] A rotation, overlap, and revocation plan is in place.
- [ ] Configuration access and changes are audited.

### Deployment and Operations

- [ ] Pipeline validates configuration before deploying.
- [ ] Application becomes Ready only after required configuration is valid.
- [ ] Each parameter group has a defined reload or restart policy.
- [ ] Reload applies atomically and retains the prior version if validation fails.
- [ ] Config service has appropriate timeouts, caching, retries, and fallbacks.
- [ ] Telemetry reports the active config version and release.
- [ ] Rollout, rollback, and configuration drift detection procedures exist.
- [ ] Obsolete configurations and unused secrets are properly retired.

## Conclusion

Configuration files suit structured data that is easy to review and typically changes with releases; environment variables are convenient for passing flat deployment parameters into a process; centralized configuration services are helpful when many applications need versioning, auditing, and dynamic updates. All three sources can be combined, provided there are clear schemas, authoritative sources, precedence rules, and error-handling behavior.

Configuration must be validated before the application serves traffic, linked to releases for traceability, updated incrementally with observability, and reversible to a valid version. Secrets require dedicated security management. When these principles are embedded into CI/CD and the runtime platform, the same artifact can be deployed consistently across environments while keeping behavior and risk under control.
