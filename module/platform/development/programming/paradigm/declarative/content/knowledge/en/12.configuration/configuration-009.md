# Environment-Specific Configuration and Reproducing Deployment Behavior

## Objectives

After this lesson, you will be able to:

- Explain configuration as declarative data describing how an application or system should behave in each environment.
- Separate shared configuration, environment-specific configuration, and operational secrets.
- Design merge rules across multiple configuration layers with clear, testable precedence.
- Validate configuration using schemas, data types, defaults, and cross-field constraints.
- Understand how configuration references and secrets are resolved at deployment time or runtime.
- Reproduce a deployment by recording artifact versions, configuration, dependencies, and environment inputs.
- Detect drift, manage configuration changes, and deploy safely across environments.
- Test to ensure a deterministic set of inputs produces predictable behavior.

## 1. Configuration Is Data Describing Desired Behavior

Applications require values to decide how to operate: network ports, log levels, connection limits, replica counts, service endpoints, timeouts, enabled features, and retry policies.

If these values are scattered directly in source code, every minor change can force code edits, recompilation, and redeployment. When expressed as configuration data, the application can read configuration and apply behavior per environment.

For example, an application may declare:

~~~yaml
server:
  port: 8080
  requestTimeoutSeconds: 15

logging:
  level: INFO

worker:
  concurrency: 4
  retryLimit: 3
~~~

Configuration describes the values the application needs to use. Source code or the runtime reads those values and executes according to the defined contract.

This is a declarative form: operators specify desired states or parameters, while the execution component is responsible for interpreting, validating, and applying them.

However, a YAML file by itself does not guarantee the application is declarative. Declarativeness comes from the semantics of the configuration and the engine processing it: the same data structure must have clear meaning, be validated, and be applied according to stable rules.

## 2. Why Is Environment-Specific Configuration Needed?

A system typically runs across multiple environments:

| Environment | Purpose | Typical configuration characteristics |
|---|---|---|
| Development | Local developer machine or shared dev environment | Verbose logging, mocked services, test data |
| Test / CI | Automated testing | Isolated data, pinned dependency versions, short timeouts |
| Staging | Pre-production verification | Production-like architecture, anonymized data |
| Production | Serving real users | Tight permissions, monitoring, resilience, controlled resources |

Environments require the same application but do not necessarily use the same configuration values.

For example:

- Development may use a local database.
- Test may use an ephemeral database created per run.
- Staging may use services resembling production at smaller scale.
- Production uses dedicated endpoints, quotas, secrets, and security policies.

Environment-specific configuration preserves shared core application behavior while varying values necessary for each deployment target.

### 2.1. What should differ?

Values that typically vary by environment:

- Endpoints and external resource identifiers.
- Connection pool sizes and replica counts.
- Log levels and sampling rates.
- Timeouts, retry budgets, and resource limits.
- Feature flags or experimental capabilities.
- Secret references.
- Access, networking, and storage policies.

These differences must be deliberate. If development handles data completely differently from production, bugs may only appear after release.

### 2.2. Do not turn environments into different application builds

If every environment has its own source branch or separate build, comparing and reproducing behavior becomes harder.

A stable approach is:

1. Build an artifact with an immutable identifier.
2. Test that artifact.
3. Promote the exact same artifact across environments.
4. Supply configuration tailored to each environment.
5. Record the exact configuration and dependencies used.

This separates source-code bugs from configuration or environment bugs.

## 3. Classifying Configuration Data

Not all values used by an application should be managed in the same way.

They can be grouped into four categories.

### 3.1. Application defaults

These are sensible values used when no overrides are supplied to the application.

Example:

~~~yaml
http:
  connectTimeoutMs: 2000
  readTimeoutMs: 5000

logging:
  level: INFO
~~~

Defaults should be safe and documented. Never set defaults for required sensitive data such as production credentials or encryption keys.

### 3.2. Deployment configuration

These are values tied to an environment or deployment instance:

~~~yaml
application:
  environment: staging

database:
  host: db-staging.internal
  port: 5432
  poolSize: 12

worker:
  replicas: 2
~~~

These values can live in a configuration repository, deployment management system, or platform manifests.

### 3.3. Operational secrets

Secrets include passwords, tokens, private keys, certificates, API keys, and sensitive data requiring protection.

Never write secret values directly into ordinary configuration files or commit them to repositories. Configuration can store references instead:

~~~yaml
database:
  username: app_user
  passwordSecretRef: vault://production/orders/database-password
~~~

The runtime or deployment controller resolves the reference using appropriate permissions.

### 3.4. State data and dynamic runtime inputs

Some values are not static configuration:

- IDs assigned by a cloud provider.
- Dynamic IP addresses.
- Current queue depth of pending messages.
- Service health status.
- Short-lived tokens issued at runtime.

Do not freeze these values into long-lived configuration if they can change. Use service discovery, engine outputs, or appropriate runtime APIs.

## 4. Base Configuration and Override Layers

A system may draw configuration from multiple sources:

1. Built-in application defaults.
2. Base configuration file.
3. Environment-specific file.
4. Environment variables or deployment parameters.
5. Dynamic configuration management system.
6. Separately resolved secret references.

For predictable results, precedence order must be clearly defined.

For example, an application may adopt:

~~~text
application defaults
    < shared configuration
    < environment overlay
    < deployment override
    < explicitly permitted runtime override
~~~

The less-than sign indicates that the layer on the right can override the layer on the left for the same key. This is only an illustrative policy; each application must publish its actual order rather than letting precedence depend on how a library happens to load files.

### 4.1. Base configuration example

~~~yaml
application:
  name: order-service

server:
  port: 8080
  requestTimeoutSeconds: 15

logging:
  level: INFO

database:
  poolSize: 8
  connectTimeoutSeconds: 3

worker:
  replicas: 1
  concurrency: 2
~~~

### 4.2. Production configuration example

~~~yaml
server:
  requestTimeoutSeconds: 10

logging:
  level: WARN

database:
  poolSize: 24
  connectTimeoutSeconds: 5

worker:
  replicas: 4
  concurrency: 8
~~~

If the merge policy merges maps recursively and overrides scalars by layer, the resulting configuration preserves `application.name` and `server.port` from the base while replacing `requestTimeoutSeconds`, log level, pool size, replicas, and concurrency from production.

The resolved result can be visualized as:

~~~yaml
application:
  name: order-service

server:
  port: 8080
  requestTimeoutSeconds: 10

logging:
  level: WARN

database:
  poolSize: 24
  connectTimeoutSeconds: 5

worker:
  replicas: 4
  concurrency: 8
~~~

This example illustrates what merging means. Actual syntax and behavior depend on the configuration library or tool.

### 4.3. Precedence rules must be testable

A good rule set answers:

- Which source can override which source?
- If a key is declared twice, what is the result?
- Does an empty value mean delete, set empty string, or do not override?
- Is `null` permitted?
- Are unrecognized keys ignored or treated as errors?
- Can dynamic configuration override deployment configuration?

Operators should never have to guess final values by tracing import order across many places.

## 5. Merge Semantics: Maps, Lists, and Scalars

Merging configurations is not simply concatenating two text files. Each data type may require its own rules.

### 5.1. Scalars

Scalars include strings, numbers, Booleans, and single values.

Example:

~~~yaml
logging:
  level: INFO
~~~

If the production layer sets `level` to `WARN`, the override policy replaces `INFO` with `WARN`.

### 5.2. Maps or nested objects

For maps, keys can be merged recursively:

~~~yaml
database:
  host: db.internal
  poolSize: 8
~~~

Another layer declares only:

~~~yaml
database:
  poolSize: 24
~~~

The result can retain `host` and replace `poolSize`. Yet some tools replace the entire map instead of deep merging. Determine the exact semantics of the tool in use.

### 5.3. Lists or arrays

Lists are the most common source of confusion.

Example:

~~~yaml
allowedOrigins:
  - https://app.example.test
  - https://admin.example.test
~~~

A production layer declaring another origin may:

- Replace the entire list.
- Append elements.
- Merge by an identifier key.
- Deduplicate according to a specific rule.

There is no universal list merge rule. If a list represents permissions, endpoints, or resources, appending may accidentally retain values no longer permitted.

Document whether lists use replace, append, or merge-by-key. For identifiable items, merging by key is usually easier to reason about than positional concatenation.

### 5.4. Deleting a key or inheriting a value

Distinguish:

- Key omitted: retain the value from the prior layer.
- `null` declared: may delete, set `null`, or raise an error depending on schema and merge engine.
- Empty string: a string value, not implicitly a delete directive.
- Special marker: some tools provide dedicated syntax to remove inherited values.

Without clear conventions, an overlay may be unable to remove a value declared in the base layer.

## 6. Configuration Schemas and Validation

Configuration is application input data, so it must be validated like API data.

A schema can define:

- Data type of each key.
- Required and optional keys.
- Default values.
- Value ranges or enums.
- Min/max limits.
- Nested structures.
- Cross-field rules.
- Policy for unrecognized keys.

Conceptual schema example:

~~~text
server.port:
  type: integer
  required: true
  minimum: 1
  maximum: 65535

logging.level:
  type: enum
  values: [TRACE, DEBUG, INFO, WARN, ERROR]
  default: INFO

worker.replicas:
  type: integer
  minimum: 1
  maximum: 20
~~~

If `port` is the string `"eighty"` or `replicas` is negative, the application should reject the configuration before serving requests.

### 6.1. Fail fast

Fail fast means catching invalid configuration early, typically during loading or startup.

Example:

~~~text
Configuration validation failed:
- server.port must be between 1 and 65535
- database.host is required in production
- worker.replicas must be at least 1
~~~

Messages should state the key name, the value or error source when safe, and the violated rule. Never print passwords, tokens, or secrets in errors.

An application running with bad configuration causes far harder-to-diagnose failures than refusing to start immediately.

### 6.2. Cross-field validation

Some rules cannot be verified by checking individual field types alone.

Examples:

- If TLS is enabled, `certificateRef` and `privateKeyRef` must be present.
- If `retryLimit` is greater than 0, `retryBackoff` must be positive.
- If `database mode` is managed, the endpoint must be supplied by service discovery.
- If environment is production, debug endpoints must be disabled.
- If `worker replicas` is greater than 1, storage must support shared state per design.

These are configuration invariants. Express them as named validators with dedicated tests.

### 6.3. Unrecognized keys

If an application ignores unknown keys, typos can cause critical configuration to have no effect:

~~~yaml
databse:
  poolSize: 24
~~~

If the valid key is `database`, the application may silently use the default. In many systems, reject unrecognized keys or at least emit a clear warning. Systems needing schema extensibility can permit controlled open namespaces.

## 7. Default Values and Safety

Defaults keep configuration concise, yet bad defaults can cause unsafe behavior.

A good default should:

- Be sensible for common cases.
- Stay within resource limits.
- Not widen access permissions.
- Be explainable and testable.
- Be versioned or documented when changed.

Never default to:

- Enabling debug or admin endpoints in production.
- Allowing access from all addresses.
- Using default credentials.
- Disabling authentication when config is missing.
- Infinite retries or infinite timeouts.
- Deleting data when a configuration key is omitted.

For sensitive or mandatory values, require explicit configuration and fail fast when missing.

### 7.1. Distinguishing omitted from default values

When a schema sets defaults, define where defaults apply:

- In a configuration generator tool.
- When merging layers.
- During deserialization.
- At application startup.
- Inside a controller during reconciliation.

If layers apply defaults at different times, outcomes can diverge. Maintain one explicit configuration resolution step to establish final values before use.

## 8. Secrets and Non-Secret Configuration

Secrets need separate management due to security, access control, rotation, and audit requirements.

A configuration file can hold references:

~~~yaml
database:
  username: order_service
  passwordSecretRef:
    provider: vault
    path: production/orders/database
    version: 12
~~~

The application or secret manager uses an authorized identity to fetch the secret. The configuration file stores only the reference identifier and version, not the secret value.

### 8.1. Keep secrets out of artifacts and logs

Avoid:

- Committing passwords to Git.
- Baking tokens into Docker images.
- Writing secrets to log files when printing full configuration.
- Passing secrets via observable command-line arguments.
- Putting secrets into exceptions or telemetry.
- Exposing secret values in plan output if unprotected.

Use a secret manager or platform secret mechanism, enforce least privilege, and audit access.

### 8.2. Versioned references and rotation

If configuration only references an alias pointing to the latest secret, the same configuration can yield different outcomes across two deployments.

For reproducibility, reference a specific secret version or record the resolved version ID. When rotating, release a new configuration version with the new reference and test compatibility.

Sometimes fetching `latest` automatically is required for security or rapid rotation. In those cases, record the actual resolved version in the deployment record without logging the secret value.

### 8.3. Secret access permissions

Secrets should be granted only to the specific workload or identity that needs them. Never share one admin credential across all environments.

Separating permissions per environment reduces blast radius if a credential leaks and prevents staging from accidentally accessing production data.

## 9. Environment Variables and Runtime Configuration

Environment variables are a common way to pass configuration to a process:

~~~text
APP_ENV=production
SERVER_PORT=8080
LOGGING_LEVEL=WARN
DATABASE_HOST=db-prod.internal
~~~

The application reads environment variables and converts them to corresponding data types. For instance, `SERVER_PORT` must be parsed into an integer and range-checked.

### 9.1. Advantages

- Decouples configuration from source code and images.
- Easy to pass via container runtimes or deployment platforms.
- Suits simple scalar values.
- Integrates with platform secret injection.

### 9.2. Limitations

- No unified schema unless built by the application.
- Variable names become long and typo-prone.
- Nested structures are awkward to express.
- Source and precedence can become unclear.
- Some environments may expose values through process inspection or diagnostic dumps.

Treat environment variables as a configuration source with an explicit contract, not a catch-all bucket regardless of structure or sensitivity.

### 9.3. Startup configuration and dynamic configuration

Startup configuration is usually read when the process starts. Modifying the config source does not necessarily update a running application.

Dynamic configuration can be refreshed at runtime, such as:

- Feature flags.
- Threshold limits.
- Blocklists.
- Sampling rates.
- Routing policies.

Dynamic configuration must define:

- How changes are detected.
- How the new version is validated.
- When changes take effect.
- How refresh failures are handled.
- Whether atomic full-snapshot updates are required.
- How to roll back to a previous version.

Not every setting should change hot. Settings affecting schemas, connection pools, or security may require a restart or dedicated transition procedure.

## 10. Reproducing Deployment Behavior

A deployment is reproducible when we have enough information to recreate the same state, or at least the same behavior under the defined contract.

Saving only source code is not enough. Behavior also depends on:

- Deployed artifact or image.
- Resolved configuration version.
- Dependency and provider versions.
- Deployment parameters.
- Secret version or resolved reference identity.
- External data and state.
- Feature flags.
- Runtime, platform, and deployment region.
- Timestamp or dynamic data sources if relevant.

### 10.1. Build once, promote the same artifact

A common practice:

1. Build the artifact once.
2. Tag with an immutable version or digest.
3. Test that artifact.
4. Promote the exact same artifact through staging and production.
5. Supply environment-specific configuration.
6. Record resolved configuration and deployment outcomes.

For example, the exact same image digest deployed in two environments:

~~~text
Image: registry.example/order-service@sha256:abc123...

Staging:
  config revision: cfg-staging-42

Production:
  config revision: cfg-production-17
~~~

Same image, intentionally different configuration. This helps pinpoint whether a production-only bug stems from configuration, data, or dependent services.

### 10.2. Recording deployment manifests

A deployment record can store:

~~~yaml
deployment:
  application: order-service
  artifactDigest: sha256:abc123
  configRevision: cfg-production-17
  environment: production
  platformVersion: 1.30
  providerLockRevision: providers-8
  featureFlagRevision: flags-203
  secretReferences:
    databasePasswordVersion: "12"
~~~

Never put secret values in manifests. Records need enough information to trace used versions and reconstruct configuration when authorized.

### 10.3. Artifact immutability

If an image tag like `latest` can point to changing content, a deployment record listing only the tag cannot guarantee reproducibility.

Use immutable digests or versions and restrict artifact overwrites. A tested release must reference the exact bits that were tested.

## 11. Configuration and Drift Across Environments

Drift occurs when actual configuration diverges from declared configuration or the approved version.

Examples:

- A production environment variable is edited manually.
- A replica count is altered directly on the cluster.
- A feature flag is toggled outside the release process.
- A secret alias points to a different version.
- A database parameter is tweaked directly in the console.

A desired-state controller or deployment tool can detect discrepancies and converge state back to desired configuration per policy.

### 11.1. Drift should not always be overwritten automatically

A manual change may be a temporary incident mitigation. If a controller immediately overwrites it, the incident may worsen.

Define clearly:

- Which component is the source of truth for each field.
- Which changes are permitted during emergencies.
- When manual changes should be adopted back into declarative configuration.
- When state should be reverted to standard.
- Who approves and audits changes.

### 11.2. Comparing resolved configuration

When comparing two environments, compare configuration after applying all layers and defaults. Comparing only base files can miss differences from environment variables, secret references, or runtime overrides.

Diff reports should classify:

- Expected environment-specific differences.
- Unexplained differences.
- Sensitive or security-impacting differences.
- Dynamic values that cannot be compared directly.

Never show secrets in diffs. Compare only identifiers or version references where permitted.

## 12. Versioned Configuration and Change Management

Configuration is part of a release. Changing one value can alter load, security, retry behavior, or cost.

Manage configuration with versions or revisions:

~~~text
cfg-production-16
cfg-production-17
cfg-production-18
~~~

Each revision should record:

- Content or checksum of resolved configuration, excluding secret values.
- Configuration sources and merge order.
- Person or pipeline that created the change.
- Timestamp and rationale.
- Validation result.
- Compatible artifact.
- Deployment and rollback outcomes, if any.

### 12.1. Configuration changes can be breaking changes

For example, renaming a key:

~~~yaml
database:
  poolSize: 20
~~~

to:

~~~yaml
database:
  maxConnections: 20
~~~

If older application instances still read `poolSize`, deploying the new configuration before updating the application may cause the app to fall back to defaults or fail startup.

A safe transition workflow can be:

1. Release an application version supporting both old and new keys.
2. Migrate configuration to the new key.
3. Verify all environments use the new key.
4. Drop support for the old key in a later release.

Versioned schemas help catch incompatible changes prior to deployment.

### 12.2. Configuration rollback

Rolling back can restore a previous revision, yet verify:

- Is the current artifact compatible with the old configuration?
- Does the old secret version still exist and remain allowed?
- Can database migrations roll back?
- Do feature flags depend on already-mutated data states?
- Have irreversible external side effects occurred?

Rolling back configuration does not automatically undo all data changes or side effects.

## 13. Safe Deployment Across Environments

A promotion pipeline can carry the same artifact while varying configuration per environment:

~~~text
Build artifact
      |
      v
Validate base configuration
      |
      v
Deploy to development
      |
      v
Run automated tests
      |
      v
Promote same artifact to staging
      |
      v
Validate production configuration
      |
      v
Approval / release policy
      |
      v
Deploy to production
      |
      v
Observe health and behavior
~~~

Each step should verify:

- Configuration schema is valid.
- Secret references resolve under the corresponding identity.
- Artifact digest matches the tested build.
- Required resources and dependencies are ready.
- Configuration changes fall within approved scope.
- Post-deployment health checks and metrics meet thresholds.

### 13.1. Canary and gradual rollouts

For risky changes, roll out incrementally:

- Deploy to a small subset of instances.
- Monitor errors, latency, saturation, and business metrics.
- Expand if results are healthy.
- Halt or roll back if thresholds are breached.

For dynamic configuration, define how instances receive the same revision. If some instances run new configuration while others run old configuration, system-wide behavior can become inconsistent.

### 13.2. Backward-compatible configuration

During rolling deployments, old and new application versions coexist. Configuration must remain compatible with both versions during the transition window.

Techniques include:

- Schema versioning.
- New keys with compatible defaults.
- Dual-read during transition.
- Time-bounded feature flags.
- Two-phase migrations.

Never keep legacy keys indefinitely. Every compatibility shim needs a retirement plan.

## 14. Testing Configuration to Ensure Reproducibility

Configuration tests must verify both input data and post-resolution behavior.

### 14.1. Schema validation tests

Check:

- Missing required keys.
- Wrong data types.
- Out-of-range values.
- Invalid enums.
- Unrecognized keys.
- Malformed nested structures.
- Missing or malformed secret references.

### 14.2. Merge precedence tests

Create a base configuration and override layers with distinct values. Verify final output matches precedence order.

Example:

| Source | `logging.level` | `worker.replicas` |
|---|---|---:|
| Default | `INFO` | 1 |
| Base | `DEBUG` | 2 |
| Staging overlay | `WARN` | 3 |
| Deployment override | `ERROR` | Not declared |
| Result | `ERROR` | 3 |

Test maps, lists, `null`, empty strings, and key deletion separately.

### 14.3. Golden configuration tests

Given a fixed set of inputs, store the resolved configuration output as an expected fixture. When changing merge libraries or schemas, compare new output against the fixture.

If output changes, determine whether the change was intentional or a regression.

Never place real secret values in golden files. Replace them with stable placeholders or mock secret references.

### 14.4. Environment parity tests

Compare environments to detect differences outside the allowlist:

- Same artifact digest upon promotion.
- Same schema version.
- Same critical dependency versions.
- Endpoints and resource IDs differing by environment as expected.
- Security policies not inadvertently relaxed.
- Feature flags with explicit revisions and scopes.

Parity does not mean every value must be identical. It means differences must be explained and controlled.

### 14.5. Reproduction tests

Take a deployment record from a past release and reconstruct configuration from the same revision, artifact, and dependency lock. Compare:

- Resolved configuration.
- Secret reference versions.
- Provider/runtime versions.
- Deployment parameter values.
- Observed state and behavior in a test environment.

If it cannot be reproduced, identify which inputs remain mutable or unrecorded.

## 15. Common Misconceptions

**"Separating files by environment is enough for safe configuration."** Not enough. You also need schemas, merge rules, access controls, secret management, and testing.

**"Same source code means same behavior."** Incorrect. Configuration, dependencies, secrets, feature flags, and environment differences can alter behavior.

**"File load order is an obvious merge rule."** Incorrect. Precedence and semantics for maps, lists, and `null` must be explicitly defined.

**"Environment variables don't need validation."** Incorrect. They are still inputs that can be mistyped, missing, or out of range.

**"Secrets only need to stay out of Git."** Insufficient. Secrets also require access controls, rotation, auditing, and protection from leaks in logs or diagnostic dumps.

**"The `latest` tag is enough to reproduce a deployment."** Not guaranteed. A tag can shift to another artifact; immutable digests or versions are reliable.

**"Rolling back configuration fully restores the system's prior state."** Incorrect. Database migrations, data mutations, and external side effects may be irreversible.

**"Every difference between staging and production is a bug."** Incorrect. Endpoints, quotas, and secrets usually must differ. Distinguish intentional differences from out-of-policy drift.

**"Dynamic configuration is always better than startup configuration."** Incorrect. Dynamic refresh requires version management, consistency, refresh-failure handling, and rollback.

**"Schema-valid configuration means deployment is guaranteed to succeed."** Incorrect. Schemas only verify structure and encoded constraints; providers, permissions, dependencies, and readiness can still fail.

## 16. Process for Designing Reproducible Configuration

When designing or modifying configuration for an application, follow this sequence:

1. **Classify data:** defaults, environment config, secrets, and runtime data.
2. **Define schema:** types, required fields, defaults, value domains, and cross-field invariants.
3. **Define configuration layers:** base, environment overlay, and deployment overrides.
4. **Publish precedence:** specify which source wins when writing the same key.
5. **Publish merge semantics:** maps, lists, `null`, empty values, and key deletion.
6. **Separate secrets:** use a secret manager, least-privilege identity, and versioned references.
7. **Resolve and validate:** produce an inspectable configuration snapshot before deployment.
8. **Build immutable artifacts:** use non-overwritable digests or versions.
9. **Record deployment manifests:** artifact, config revision, dependencies, platform, and secret references.
10. **Promote the same artifact:** vary configuration per environment in a controlled manner.
11. **Monitor drift and health:** compare actual state against desired state and track rollouts.
12. **Test rollback and reproduction:** verify inputs can be reconstructed and understand rollback limits.

## Conclusion

Environment-specific configuration enables a single application to operate in development, test, staging, and production with appropriate settings. For predictable outcomes, configuration requires a schema, safe defaults, explicit precedence and merge rules, and dedicated secret management.

Reproducing deployment behavior demands recording more than source code: it requires immutable artifacts, resolved configuration, dependencies, platform versions, feature flags, and secret reference versions. When inputs are managed and validated, a single release can be promoted across environments with deliberate, comparable, and investigable differences.

Treat configuration as a versioned part of every release. Validate before execution, test merge rules, monitor drift, manage changes, and record deployment manifests. In doing so, declarative descriptions become a clear contract among application code, deployment platforms, and operational environments.
