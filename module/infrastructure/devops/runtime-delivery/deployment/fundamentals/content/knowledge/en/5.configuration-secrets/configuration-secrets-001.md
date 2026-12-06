# Separating Environment Configuration from Deployment Package Content

An application typically runs across multiple environments such as development, testing, staging, and production. Source code and tested artifacts should remain identical across environments, whereas database addresses, service endpoints, log levels, resource limits, and authentication credentials often differ. If these values are packaged directly into the deployment bundle, the team must build multiple variants for the same software version and cannot easily prove that production is running the exact artifact that was tested.

**Environment-specific configuration** consists of values that control how an application behaves in a specific environment. **Secrets** are sensitive data that must be protected, such as passwords, API tokens, private keys, or connection details that grant access. Both types of data are supplied to the application at deployment time or runtime, separate from the artifact content.

The core principle is to build an artifact once, test that artifact, and promote the same artifact across environments. Each environment receives its own configuration and access permissions. This approach reduces differences between builds, improves traceability, and supports controlled rollbacks.

## 1. Distinguishing Artifacts, Configuration, and Secrets

An artifact contains the program and the resources required for execution: binaries, packages, container images, or static bundles. Artifacts are identified by version, build ID, checksum, or digest. Once released, artifact contents should be immutable.

Configuration describes how an artifact runs in a given environment. For example:

- `APP_ENV` identifies the running environment.
- `LOG_LEVEL` specifies the logging level.
- `DATABASE_HOST` designates the database server address.
- `PAYMENT_API_URL` specifies the payment integration endpoint.
- `REQUEST_TIMEOUT_SECONDS` sets the timeout for a call.
- `FEATURE_REPORT_EXPORT` enables or disables an application capability if supported by the design.

Secrets are a subset of configuration data with higher protection requirements. Examples include `DATABASE_PASSWORD`, partner API tokens, private keys for signing data, and credentials used to pull artifacts from a registry. Secrets should not be hardcoded into source code, Dockerfiles, image layers, public static files, or logs.

| Component | Example | Appropriate Management Approach |
|---|---|---|
| Artifact | `orders-api:2.4.1`, image digest | Build, test, store in registry, and promote immutably |
| Regular configuration | `LOG_LEVEL=INFO`, service endpoints | Config files, environment variables, or config service |
| Secrets | Database password, API token | Secret manager or protected secret store, scoped per workload |
| Runtime data | Database contents, user-uploaded files | Persistent database or storage; do not bake into the artifact |

Not every value that changes between environments is a secret. Staging and production endpoints may differ but usually do not need to be kept confidential. Conversely, a token may serve the same purpose across environments but must have a distinct value and scope of permissions per environment.

## 2. Why Separate Configuration from Artifacts?

Suppose a pipeline builds the `orders-api` image from commit `4d2a91c`. This image is tested in staging and then promoted to production. If the database URL were baked into the image at build time, the team would have to build a different image for production. In that case, the staging and production artifacts would no longer be identical, and staging test results would not directly validate the released content.

When configuration is provided at runtime, the exact same image digest can be deployed to both environments:

```text
Staging:
  image: registry.example.com/orders-api@sha256:<same-digest>
  APP_ENV: staging
  DATABASE_HOST: db.staging.internal

Production:
  image: registry.example.com/orders-api@sha256:<same-digest>
  APP_ENV: production
  DATABASE_HOST: db.production.internal
```

The artifact stays the same, while configuration is supplied per environment. This enables:

- **Reproducible releases:** the same artifact can be redeployed without rebuilding from scratch.
- **Traceability:** distinguishing source code changes from configuration changes.
- **Meaningful testing:** artifact test results are not invalidated by a separate production build step.
- **Clear rollbacks:** an older artifact can be selected and the corresponding configuration to restore can be identified.
- **Reduced data leakage:** secrets do not need to appear in repositories or artifact registries.

Separating configuration does not mean every value should be changed freely. Certain values that directly affect schemas, protocols, or compatibility behavior need to be versioned and validated before being applied.

## 3. Ways to Supply Configuration to an Application

Applications can receive configuration through several mechanisms. Choose the one suited to the platform, data size, reload requirements, and operational model.

### Environment Variables

Environment variables are a common way to pass simple configuration values into a process. For example:

```bash
APP_ENV=production
LOG_LEVEL=INFO
DATABASE_HOST=db.production.internal
REQUEST_TIMEOUT_SECONDS=5
```

Their advantage is easy integration with containers, service managers, and many frameworks. However, environment variables are typically strings and do not automatically validate data types or structures. The application must parse and validate the values. Environment variables can also be exposed via process configuration, diagnostic dumps, or logs if the operational system is not properly controlled; they should not be treated as a secure secret store on their own.

### Configuration Files

An application can read YAML, JSON, TOML, properties, or custom-formatted files from a designated path. Files are well-suited when there are multiple nested groups of values, lists, or configurations that need to be reviewed in structured form.

Example of a configuration file without secrets:

```yaml
application:
  environment: production
  logLevel: INFO
http:
  port: 8080
  requestTimeoutSeconds: 5
features:
  reportExport: true
```

Configuration files can be mounted into containers or placed in a location managed by a service manager. Read/write permissions, ownership, paths, and update procedures must be controlled. If a file contains secrets, it must be protected like a secret; formats like YAML or JSON do not provide encryption on their own.

### Config Service or Orchestration Platform

A centralized config service or orchestration platform can supply configuration to multiple instances. For example, a Kubernetes ConfigMap can provide non-sensitive configuration via environment variables or volumes; some cloud platforms offer centralized parameter management services.

A centralized approach makes versioning, distribution, and auditing easier across many workloads. However, you must define behavior when the config service is unreachable, how values are cached, when updates take effect, and how to prevent a faulty configuration change from affecting many services simultaneously.

## 4. Managing Secrets Securely

Secrets typically grant access to data or other systems, so their lifecycle must be controlled from creation, storage, distribution, and usage through revocation.

Principles to apply:

- **Store in a secret manager:** use a dedicated secret store or platform secret mechanism with access control, auditing, and appropriate encryption capabilities.
- **Least privilege:** each workload receives only the secrets required for its task; avoid sharing one administrative account across multiple applications.
- **Environment separation:** development, staging, and production credentials must have separate permission scopes. Do not use production tokens for routine testing.
- **Provide at runtime:** inject secrets through a protected mechanism or let the workload retrieve secrets using its workload identity. Avoid writing secrets into source code, images, build arguments, artifact metadata, or static files.
- **Do not log:** mask or strip sensitive values from logs, exceptions, tracing attributes, command output, and CI reports.
- **Rotation and revocation:** have a process to rotate credentials, update workloads, verify connectivity, and revoke old credentials.
- **Audit:** record who or which workload accessed a secret, when, and under what permissions; do not write secret values into audit logs.

For example, in Kubernetes, a Secret is an object used to provide sensitive data to a Pod. Data in manifests is typically represented in Base64, but Base64 is only an encoding representation, not security encryption. You need to configure encryption at rest for the cluster datastore, restrict RBAC, protect API access, and consider integrating an external secret manager. Do not commit manifests containing real secrets to a repository simply because the values are Base64-encoded.

## 5. Validating Configuration at Startup

An application should validate its configuration immediately at startup, before accepting traffic or beginning work. If `DATABASE_HOST` is missing, a timeout is negative, or an endpoint is malformed, the application must report a clear error and not enter a ready state.

The validation flow typically includes:

1. Reading configuration from supported sources.
2. Applying precedence rules between default values and supplied values.
3. Checking required fields, data types, value ranges, and formats.
4. Checking cross-field relationships, such as requiring TLS when using a production endpoint.
5. Verifying dependency connectivity if appropriate for readiness/startup logic.
6. Logging validation results while masking sensitive values.

Pseudocode example:

```text
config = loadConfiguration()

validateRequired(config.database.host)
validatePort(config.http.port)
validateRange(config.http.timeoutSeconds, min=1, max=60)
validateUrl(config.payment.apiUrl)

if validationFailed:
    logSafeConfigurationErrors()
    exitWithFailure()

startApplication(config)
```

Default values should be used for safe settings with clear meaning, such as a default log level or a bounded timeout. Do not provide dummy defaults for required information like database host, signing keys, or production payment endpoints, because the application might start with an incorrect configuration without being noticed.

## 6. Precedence Rules and Configuration Change Management

An application may receive values from defaults in code, configuration files, environment variables, a config service, or startup arguments. Without clear precedence rules, two sources can override each other and produce hard-to-explain behavior.

A common order of precedence is:

1. Safe application default values.
2. Base configuration file or non-sensitive packaged configuration.
3. Environment-specific configuration.
4. Environment variables or deployment parameters with higher priority per documented convention.
5. Secrets supplied from a secret manager into the appropriate target fields.

This is only an example. The actual order must be documented and consistent across environments. Never allow a secret configuration source to be accidentally overridden by defaults or debug values.

Every configuration change needs an owner, a rationale, appropriate approval, and a change history. For critical changes, create a config revision or version ID, validate before applying, and have a way to roll back to a previous revision. This helps distinguish artifact-related incidents from configuration-related incidents.

## 7. Updating Configuration: Reload or Restart?

Not every application automatically picks up new configuration when files or environment variables change. Environment variables are typically read from the process environment at process creation time; editing the value in an external source does not automatically update a running process. Mounted files or config services can change content, but the application only uses the new values if it has a watch-and-reload mechanism.

There are two common approaches:

- **Restart/redeploy:** create new instances with the new configuration, verify the new instances are ready, and then replace the old instances. This approach is easy to control and creates clear revision boundaries, but requires handling graceful shutdown and rollout time.
- **Dynamic reload:** the application re-reads configuration upon receiving a signal or update event. This reduces restarts, but requires validating the entire new configuration before applying it and ensuring the state transition is atomic. If the new configuration is invalid, continue using the old configuration and emit an alert.

Values that affect connections or resources—such as database pools, TLS certificates, thread pools, or routes—may require a dedicated change procedure. Do not apply individual fields piecemeal if multiple fields must remain consistent with one another.

## 8. Configuration and Rollouts Across Environments

When promoting an artifact from staging to production, the pipeline must fetch the exact approved configuration set for the target environment. A deployment manifest can reference the image digest, config revision, and secret references instead of embedding secret values.

```mermaid
flowchart TD
    A[Build single artifact] --> B[Test artifact]
    B --> C[Promote same digest]
    C --> D[Staging config + secrets]
    C --> E[Production config + secrets]
    D --> F[Validate and roll out staging]
    E --> G[Validate and roll out production]
    F --> H[Verify staging]
    G --> I[Verify production]
```

Example of a production workload referencing configuration:

```yaml
image: registry.example.com/orders-api@sha256:<digest>
environment: production
configRef: orders-api-production-r18
secretRefs:
  - orders-api/database-credentials
  - orders-api/payment-token
```

This is an illustrative structure, not a mandatory schema for any specific platform. `configRef` and `secretRefs` point to the data sources to be supplied; the actual secret values are distributed to the workload at runtime by the security system.

Before a rollout, verify that the configuration matches the artifact version, dependencies, and environment. For example, a release requiring a new `PAYMENT_API_VERSION` variable must have the corresponding configuration in both staging and production. If configuration is missing, block the rollout before new instances receive traffic.

## 9. Drift and Consistency Across Environments

Configuration drift occurs when an environment's actual configuration diverges from its managed or approved configuration. Drift can arise from manual edits, failed pipelines, out-of-sync updates, or another tool overwriting values.

For example, production might have `LOG_LEVEL=DEBUG` edited directly during an incident investigation without recording the change. Later, a pipeline deploying an older revision might overwrite this value, or the environment might continue running differently from the reviewed configuration. Both cases reduce reproducibility and complicate troubleshooting.

To control drift:

- Store canonical configuration in a management system with version control or an audit trail.
- Restrict direct edits to production; if an emergency change is needed, record the change and reconcile it back into the managed workflow afterward.
- Compare actual configuration against the desired revision periodically or before rollouts.
- Use infrastructure/configuration as code where appropriate to produce reviewable, reproducible changes.
- Alert when values diverge from the canonical state, and define which source is designated as the source of truth.
- Do not print secret values in drift reports; report only reference names or match/mismatch status.

The goal is to keep environments distinct on intentionally configured values while avoiding unintended differences. Staging and production do not need the same endpoints or secrets, but they should share the same configuration structure and management rules.

## 10. Common Mistakes

- **Building separately for each environment:** easily produces different artifacts and defeats the purpose of promoting a tested artifact.
- **Baking secrets into images or source code:** secrets can persist in image layers, Git history, build caches, or registries even after being deleted in a later step.
- **Treating Base64 as encryption:** Base64 only changes representation; real encryption and access control are required.
- **Sharing credentials across environments:** increases the blast radius if a credential is compromised and makes per-environment revocation difficult.
- **Skipping configuration validation:** errors only surface when live requests arrive, making rollbacks and diagnosis harder.
- **Assuming editing an environment variable updates a running process:** processes typically must be recreated to pick up a new environment.
- **Not versioning configuration:** makes it hard to determine which values produced the current runtime state.
- **Letting multiple sources override without rules:** outcomes depend on configuration load order and are difficult to reproduce.
- **Logging the entire configuration for debugging:** can inadvertently expose passwords, tokens, or private keys.

When preparing a deployment, identify the artifact digest, config revision, secret references, delivery sources, precedence rules, validation method, and update mechanism. After the rollout, record the actual revision and verify that the application uses the correct environment configuration. During an incident, this information helps the team determine whether a change originated in source code, the artifact, configuration, or the secrets supplied to the workload.
