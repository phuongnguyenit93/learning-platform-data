# Distinguishing Artifact Changes from Configuration Changes During Deployment

> **Chapter: Configuration and Secrets.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary based on downtime, resource, and risk requirements; and practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or cloud platforms. This lesson distinguishes **artifact changes (code/image/package)** from **runtime configuration and secret changes**, explaining how to version them, inject configuration into workloads, and roll out and roll back safely.

## 1. Artifacts and configuration are two different inputs of a run

A production application is typically composed of multiple components:

- **Artifact:** binary, package, container image, static assets, or chart that is built and released.
- **Configuration:** values that determine how the application behaves in an environment, such as endpoints, timeouts, feature settings, concurrency limits, and queue names.
- **Secret:** credentials or sensitive data that must be protected, such as passwords, API tokens, private keys, certificates, and database credentials.

The artifact answers the question "what software is running?". Configuration answers "with what parameters does that software operate?". Secret answers "with what protected credentials is the software allowed to authenticate and access resources?".

For example, the same `orders-api` image can run in staging and production:

| Component | Staging | Production |
| --- | --- | --- |
| Image | `orders-api@sha256:abc...` | Same image digest |
| Database endpoint | `orders-staging.internal` | `orders-prod.internal` |
| Log level | `debug` | `info` |
| Payment mode | Sandbox | Live |
| DB credential | Staging credential | Production credential |
| Replica count | 1 | 6 |

Building a separate image for each environment just to change an endpoint or log level reduces reproducibility. A common pattern is to build an immutable artifact once, then provide environment-specific configuration and secrets at deploy time.

## 2. Distinguishing build-time configuration and runtime configuration

Not every configuration value can be changed after the build.

### 2.1. Build-time configuration

Build-time configuration is baked into the artifact during compilation or bundling:

- Features stripped out by compiler flags.
- URLs/API endpoints baked into a static frontend bundle.
- Dependency versions or schema code generation.
- Optimization settings, target architecture, or build profiles.

Changing these values usually requires building a new artifact. If a frontend bundle contains the production endpoint, you cannot simply change a backend ConfigMap and expect the bundle to change automatically.

### 2.2. Runtime configuration

Runtime configuration is supplied when the process starts or while the process is running:

- Database/Redis/broker endpoints.
- Timeouts, retries, concurrency, and batch sizes.
- Log levels and sampling rates.
- Feature flags or business limits.
- Regions, tenant policies, or integration modes.

Runtime config can be supplied via environment variables, mounted files, a configuration service, or a feature flag service. Whether a change requires a restart depends on how the application reads and reloads values.

### 2.3. Comparison table

| Characteristic | Artifact change | Runtime config change |
| --- | --- | --- |
| Content | Code, binary, dependencies, assets | Operational parameters and policies |
| Produced by | Build/package pipeline | Config management/deployment pipeline |
| Identification | Version, immutable tag, digest | Config revision/version/checksum |
| Change usually requires | Building and deploying a new artifact | Updating config, reloading, or restarting |
| Testing | Unit, integration, compatibility, security | Schema validation, policy validation, runtime smoke test |
| Rollback | Run the previous artifact revision | Restore the previous config revision |
| Risk | Code behavior, dependencies, schema/API | Incorrect values, missing keys, wrong environment, expired secrets |

An actual release may change both the artifact and the config. Both revisions must be recorded so you know the exact combination currently running.

## 3. Immutable artifacts and reproducibility

An artifact should be treated as an immutable build output:

- Built from a specific source commit.
- Tagged with version and build metadata.
- Stored with checksum/digest.
- Dependency- and image-scanned.
- Signed if the pipeline supports artifact signing.
- Promoted as the same artifact across staging and production.
- Image contents are never modified after promotion.

Example Kubernetes Deployment using a digest:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

A digest identifies the exact image content. A tag like `latest` can point to different content later, so mutable tags should not be used as the sole proof of the running artifact.

### 3.1. Release identity includes both artifact and config

To reconstruct a release, store at minimum:

- Source commit/build ID.
- Artifact version and image digest.
- Helm chart/manifests revision.
- Config revision/checksum.
- Secret reference/version or rotation generation, without recording secret values.
- Feature flag state/targeting revision.
- Database schema version and migration ID.
- Environment, region, and deployment timestamp.

Example release record:

~~~yaml
release:
  service: orders-api
  artifact:
    version: "3.2.0"
    imageDigest: "sha256:0123456789abcdef..."
    sourceCommit: "7f3a91c"
  configuration:
    revision: "orders-prod-config-42"
    checksum: "sha256:89abcdef..."
  secrets:
    databaseCredentialRef: "orders-db/versions/18"
    paymentCredentialRef: "payments/versions/7"
  schema:
    minimum: 18
    current: 19
~~~

This is example metadata. The release record must not contain passwords, tokens, or private keys; only store references/versions sufficient to trace access permissions and rotation.

## 4. Common types of configuration

| Category | Examples | How to manage |
| --- | --- | --- |
| Environment | Region, environment name, tenant scope | Environment-specific config, valid value checks |
| Endpoint | Database, cache, broker, downstream URL | Allowlist, TLS, network policy |
| Timeout/retry | Request timeout, retry count, backoff | Bounded limits and overall deadline |
| Capacity | Worker concurrency, pool size, batch size | Sized according to resources/downstream capacity |
| Feature/policy | Feature flag, rate limit, business rule | Version, owner, rollout, and audit |
| Observability | Log level, sampling, metric toggle | Cost control and avoiding data exposure |
| Secret | Password, API key, signing key, certificate | Secret manager, rotation, least privilege |
| Trust material | CA bundle, public certificate | Versioning, expiry monitoring, trust chain |

Not every value belongs in a single config file. Separate groups by sensitivity, ownership, rate of change, and blast radius.

## 5. Configuration sources and precedence order

An application can receive config from multiple sources:

- Default values in code.
- Configuration files packaged with the artifact.
- Mounted config files.
- Environment variables.
- Command-line arguments.
- Configuration service/feature flag service.
- Secret manager for sensitive values.

The precedence order must be clearly defined. If two sources declare the same key, the application needs a rule to determine which source wins and log the source/revision without logging secret values.

Example:

~~~text
Code defaults
    |
    v
Environment config file
    |
    v
Mounted runtime config
    |
    v
Environment variables / explicit overrides
    |
    v
Validated effective configuration
~~~

This is only an example order; frameworks may use a different precedence. Deployment documentation must state the exact actual order, how duplicate keys, empty values, and undeclared variables are handled.

### 5.1. Fail fast on invalid config

An application should validate configuration right at startup:

- Required keys are present.
- Data types are correct.
- URLs have valid schemes/hosts.
- Timeouts/concurrency are within bounds.
- Related values do not conflict.
- The environment does not mistakenly use another environment's endpoint or credential.
- Feature dependencies are enabled in a valid order.

Do not automatically substitute an important value with a dangerous default. For example, a missing payment mode defaulting to live could cause unintended real transactions. For required config, refuse startup and report a clear error without exposing secrets.

### 5.2. Schema validation example

~~~typescript
type RuntimeConfig = {
  environment: "staging" | "production";
  databaseUrl: string;
  requestTimeoutMs: number;
  workerConcurrency: number;
  paymentMode: "sandbox" | "live";
};

function validateConfig(config: RuntimeConfig) {
  if (!config.databaseUrl.startsWith("postgres://")) {
    throw new Error("DATABASE_URL must use the approved PostgreSQL scheme");
  }
  if (config.requestTimeoutMs < 100 || config.requestTimeoutMs > 30_000) {
    throw new Error("REQUEST_TIMEOUT_MS is outside the allowed range");
  }
  if (config.workerConcurrency < 1 || config.workerConcurrency > 64) {
    throw new Error("WORKER_CONCURRENCY is outside the allowed range");
  }
  if (config.environment === "production" && config.paymentMode !== "live") {
    throw new Error("Production payment mode does not match policy");
  }
}
~~~

This is illustrative pseudocode. Checking production payment mode is only appropriate for systems with a policy like the example; a production environment may intentionally run read-only or sandbox in a separate workflow. Do not print the entire config object when validation fails because it can expose credentials.

## 6. Configuration in Kubernetes

Kubernetes has common mechanisms to pass config into a Pod:

- ConfigMap for non-secret configuration.
- Secret for sensitive data at the Kubernetes API level.
- Environment variables.
- Volume mounts.
- External Secrets Operator or CSI driver connecting to an external secret manager.

ConfigMap and Secret are only mechanisms for distributing data to workloads. They do not automatically validate application semantics, guarantee safe rotation, or replace permission management processes.

### 6.1. ConfigMap and environment variables

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v42
  namespace: production
data:
  LOG_LEVEL: "info"
  REQUEST_TIMEOUT_MS: "2500"
  WORKER_CONCURRENCY: "8"
  PAYMENT_MODE: "live"
~~~

Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          envFrom:
            - configMapRef:
                name: orders-api-config-v42
~~~

Environment variables are injected into the process when the container starts. If the ConfigMap changes afterward, environment variables in running processes do not change automatically. New Pods must be created / a restart rollout must occur for processes to pick up the new values.

### 6.2. Mounting a ConfigMap as a file

~~~yaml
volumes:
  - name: app-config
    configMap:
      name: orders-api-config-v42
containers:
  - name: api
    volumeMounts:
      - name: app-config
        mountPath: /etc/orders
        readOnly: true
~~~

Kubernetes updates projected ConfigMap volumes via eventual propagation. The application will only use the new config if it re-reads the file or has a reload mechanism. Mounting via `subPath` does not receive automatic updates in the way standard volume projection does; verify the behavior of your specific configuration.

Even after the file is updated, the application may still hold the old config in memory. A signal/reload endpoint or Pod restart is needed as designed.

### 6.3. Immutable ConfigMap and versioned names

One way to reduce config drift is to create a new ConfigMap for each revision instead of modifying it in place:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v43
  namespace: production
immutable: true
data:
  LOG_LEVEL: "warn"
  REQUEST_TIMEOUT_MS: "3000"
  WORKER_CONCURRENCY: "6"
  PAYMENT_MODE: "live"
~~~

The Deployment changes its reference from `orders-api-config-v42` to `orders-api-config-v43`, creating a new Pod template revision. You can keep the previous revision during the rollback window and delete it after retention expires. Immutable/versioned config makes it clear exactly which Pod uses which revision.

## 7. How are Secrets different from ConfigMaps?

Secrets hold data that requires protection:

- Database username/password.
- API tokens and webhook signing secrets.
- Private keys and certificates.
- OAuth client secrets.
- Credentials for accessing brokers or object storage.

Do not put secrets into:

- Source code or Git repositories.
- Dockerfile build arguments or image layers.
- Container images.
- ConfigMaps.
- Logs, traces, metric labels, or error messages.
- Unprotected CI outputs/artifacts.

By default, a Kubernetes Secret is an API object base64-encoded when represented in a manifest, but base64 is not encryption. Enable encryption at rest for etcd, enforce least-privilege RBAC, protect backups, and control who can read Secrets.

### 7.1. Using Secrets via environment or volume

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-api-db-credentials-v18
  namespace: production
type: Opaque
stringData:
  username: orders_app
  password: REPLACE_WITH_SECRET_MANAGER_INJECTION
~~~

The example manifest only illustrates the structure. Do not commit real passwords to Git. Production should sync from a secret manager or inject via pipeline/CSI/External Secrets with least privilege.

Deployment referencing keys:

~~~yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-api-db-credentials-v18
        key: username
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-api-db-credentials-v18
        key: password
~~~

Like ConfigMap environment variables, secrets are injected into the process at container start. Changing the Secret object does not automatically update environment variables in a running process; a restart/reload is required as designed. Avoid letting secrets appear in diagnostic dumps or crash reports.

### 7.2. External secret manager

A dedicated secret manager can provide:

- Centralized access policy and audit.
- Secret versioning.
- Rotation and expiry.
- Time-limited dynamic credentials.
- KMS-backed encryption.
- Integration with workload identity.

Examples of sources include a cloud secret manager or Vault. Pods should use a workload identity/service account granted the appropriate permissions, rather than embedding long-lived secret manager credentials in the image.

## 8. Secret rotation is not the same as a normal config change

Changing a password/token can disrupt connections if the old credential is revoked before all instances switch to the new credential.

A safe rotation procedure typically has these steps:

1. Create the new credential in the target system, temporarily allowing both old and new credentials.
2. Provide the new secret version to the workload.
3. Reload or roll out Pods so processes use the new credential.
4. Verify new connections, successful requests, and that no instances are still using the old credential.
5. Revoke the old credential.
6. Monitor authentication errors and close the rotation record.

For databases, two separate users/credentials or a password overlap mechanism may be needed. For certificates, verify trust chain, SAN, expiry, and client reload. Do not revoke the old credential immediately once the secret store is updated if processes still hold connection pools authenticated with the old credential.

### 8.1. Secret rotation and connection pools

An application may read the new password while the existing connection pool still holds connections opened with the old credential. You need to know:

- Which credential are new connections created with?
- Can the pool recycle connections?
- How long does the old credential remain valid?
- Can the pool be drained without dropping requests?
- Is a Pod-by-Pod rollout needed to preserve capacity?

## 9. Configuration drift and desired state management

Configuration drift occurs when the actual configuration differs from the approved configuration or the one stored in the source of truth:

- An operator edits a ConfigMap directly in production.
- A timeout is changed in the cloud console without updating IaC.
- One Pod receives a new secret version while another Pod still uses the old version.
- A feature flag changes without being logged in a release record.
- Helm values and running manifests fall out of sync.

Drift makes reproduction, auditing, and rollback difficult. Ways to reduce it:

- Manage desired config via GitOps/IaC or a versioned config registry.
- Use immutable/versioned ConfigMap/Secret references where appropriate.
- Attach revision/checksum to the Pod template.
- Track the effective config version per Pod.
- Restrict direct edit permissions in production.
- Have an emergency change process and reconcile back to the source of truth.

### 9.1. Config checksum triggering rollout

A common approach is to add a config checksum to the Pod template annotation. When config content changes, the checksum changes and creates a new Pod template revision:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256:89abcdef0123456789abcdef0123456789abcdef0123456789abcdef01234567"
~~~

The annotation is only metadata; the pipeline/Helm/Kustomize must compute and update the checksum accurately. Do not put secret values in annotations. For secrets, use a secret version/reference or a safe checksum that does not reveal content; avoid directly hashing low-entropy secrets because it can aid guessing the value.

## 10. Artifact and config changes across deployment strategies

Artifacts and config can be rolled out together or separately. The choice affects root cause identification and rollback.

| Strategy | Artifact rollout | Config rollout | Risks to control |
| --- | --- | --- | --- |
| Recreate | Stop old Pods, run new image | New config is loaded when new process starts | Downtime; invalid config can prevent all instances from becoming Ready |
| Rolling Update | Replace Pods incrementally | New Pods may use the new config revision while old Pods still use the previous revision | Mixed config/version; the two groups may write data with different semantics |
| Blue-Green | Two image pools coexist | Each pool can have its own config revision or share one config | Green may write state that Blue does not understand on rollback |
| Canary | One cohort runs the new artifact | New config/flag may be enabled for the same cohort | Hard to tell if an error comes from code or config if both change without revision tagging |

### 10.1. Does changing config require a rollout?

It depends on how the application reads config:

- Environment variable: usually requires creating a new process/container.
- Mounted config file: the file may be updated; the application must re-read/reload it.
- Config service/feature flag: can update dynamically if the client supports it.
- Secret: may require credential reload and connection recycling.
- Build-time config: requires building a new artifact.

Do not assume "edited the ConfigMap" means all running Pods are already using the new config. You must verify the effective config version on each instance.

### 10.2. Separating code and config changes for investigation

If you change the image and 20 config keys at the same time, it is hard to find the cause when metrics degrade. When risk permits, you should:

1. Standardize config and verify the baseline.
2. Deploy the new artifact with compatible/unchanged config.
3. Evaluate release health.
4. Change config in a separate revision or small batches.
5. Monitor and record the link between config revision and outcome.

For a change where code and config must coexist, release in a sequence with a compatibility window rather than splitting them mechanically.

## 11. Config compatibility between old and new versions

During Rolling Update or Blue-Green, two versions may read the same config simultaneously. Therefore, config is also a versioned contract.

Example:

- v3.1 reads the key `PAYMENT_TIMEOUT_MS`.
- v3.2 reads `PAYMENT_REQUEST_TIMEOUT_MS`.
- If the new config removes the old key immediately, still-running v3.1 Pods may fail startup.

Compatibility procedure:

1. Add the new key, keep the old key.
2. Deploy code that can read both, preferring the new key if present.
3. Update config to provide the new key.
4. Verify all Pods/workers are running the new code.
5. Wait for the rollback window to close.
6. Remove the old key in a separate config revision.

### 11.1. Deprecation for config keys

Each important key should have:

- Owner and description.
- Data type, range, and default.
- Allowed environments/regions.
- Version where support began.
- Deprecated version and planned removal date.
- Metrics/logs showing if any instances still read the old key.
- Migration guide.

Do not log secret values when tracking config usage. You can log key name, source, and revision.

## 12. Feature flags are not synonymous with ordinary configuration

A feature flag controls enabling/disabling a behavior or limiting a cohort. It can change without deploying an artifact, yet it can still cause business and data changes.

Distinction:

- **Operational flag:** kill switch, disabling a dependency path, or limiting load.
- **Release flag:** enabling a new feature by cohort.
- **Experiment flag:** splitting variants to measure impact.
- **Permission flag:** determining whether a user/tenant may use a capability.

Feature flags need an owner, safe default, expiry/cleanup, audit, and clear targeting. Flags do not replace authorization; access permissions must be checked server-side.

### 12.1. Flags can create incompatible state

If a new flag causes the application to write schema v2, turning the flag off does not automatically convert v2 data back to v1. Before using a flag as a rollback mechanism, verify:

- Does the new behavior have side effects?
- Can the flag be turned off while requests are in flight?
- Is data already written readable when the flag is off?
- Is data repair/forward-fix needed?
- Do older versions understand the current state?

## 13. Artifact rollback and configuration rollback

Artifacts and config need independent rollback capability, but compatibility must be verified as a pair.

| Scenario | Action |
| --- | --- |
| Buggy image, current config is compatible with old image | Revert image to the previous digest |
| Wrong timeout config, image has no bug | Restore previous config revision or set a verified value |
| New secret fails authentication | Switch to a valid credential per rotation plan; check connection pools |
| New image requires a new config key | Restore both image/config as a compatible pair |
| New config has created data or side effects | Evaluate state/data before rolling back config |
| Feature flag causes errors without changing schema | Turn off flag if the kill switch has been verified |

Do not mechanically restore old config if new code already depends on a new key or data has been written with new semantics. A release should record a known-good artifact/config pair, along with secret reference versions and schema compatibility.

### 13.1. Reproducible release manifest

~~~yaml
service: orders-api
environment: production
artifact:
  image: registry.example.com/team/orders-api
  digest: sha256:0123456789abcdef...
configuration:
  configMap: orders-api-config-v42
  revision: "42"
secrets:
  database: orders-db/versions/18
  payment: payments/versions/7
featureFlags:
  checkoutV2: "10-percent-cohort"
compatibility:
  databaseSchema: "18-19"
rollbackTarget:
  artifactDigest: sha256:fedcba9876543210...
  configRevision: "41"
~~~

The example only stores references and approved flag states, containing no secrets. The rollback target must be checked against the current schema/state before use.

## 14. Security and least privilege

Config and secret management requires per-workload access control:

- A service only reads the secrets it needs.
- Do not share one production credential across all services.
- Separate Secret read permissions from Deployment/Pod edit permissions if possible.
- Restrict exec access into containers because process environments may contain secrets.
- Do not put secrets in command lines or logs.
- Use workload identity instead of long-lived cloud keys where supported.
- Encrypt in transit and at rest.
- Audit reads, writes, and rotations.
- Have a revocation procedure when a credential is exposed.
- Limit secret lifetime in process memory and crash dumps as supported by the runtime.

Non-secret config can still be sensitive. Internal hostnames, tenant routing, security policies, or feature targeting can reveal system structure; control access according to data classification.

## 15. Observing config and secrets in production

Dashboards/release records should track:

- Artifact version/digest per Pod.
- Config revision/checksum per Pod.
- Secret reference/version or rotation generation.
- Startup validation failures by key name.
- Config reload success/failure.
- Credential authentication errors and expiry.
- Feature flag revision/cohort.
- Pod restarts and readiness after config rollout.
- Drift between desired state and actual state.

Do not put secret values into metrics, logs, or annotations. You may record non-sensitive metadata such as secret version ID, expiry timestamp, or rotation generation.

### 15.1. Distinguishing artifact bugs from config errors

When a release fails, compare:

1. Do the failing Pods share the same image digest?
2. Do the failing Pods share the same config revision?
3. Did errors start after secret rotation?
4. Is a specific region/tenant using a different config?
5. Does the error appear on the old image with the new config?
6. Does the error appear on the new image with the old config?

If safe, a staging/canary matrix can be used to test both directions. Do not test incompatible combinations directly in production.

## 16. Practical exercise: separating image release and config change

### Context

An `orders-api` service is running image v3.1 with ConfigMap revision 41. The team is preparing to:

- Upgrade the image to v3.2.
- Change the database endpoint to a new read replica.
- Increase request timeout from 2 seconds to 3 seconds.
- Rotate the database password.
- Enable the checkout v2 feature flag for 10% of users.

After deployment, some Pods fail to connect to the database and checkout completion drops.

### Tasks

1. Classify which changes belong to artifact, config, secret, and feature flag.
2. Design a release record to trace image/config/secret/flag revisions.
3. Propose a rollout order that reduces difficulty in finding the root cause.
4. Determine how to verify whether Pods are using the new or old credential.
5. Decide when to roll back the image, config, secret, or disable the flag.
6. List the conditions that must be verified before reverting to image v3.1.

### Suggested solution

Image v3.2 is an artifact change; the database endpoint and timeout are runtime config; the password is a secret rotation; checkout v2 is a feature flag. Each revision should be stored separately and checked for compatibility. If simultaneous changes are needed, break them into observable steps: verify the read replica endpoint and access permissions; perform credential overlap/rotation; deploy compatible code; then enable the flag by cohort. The exact order depends on whether v3.2 requires the new endpoint or new credential format.

Cross-check image digest, config revision, and secret version per Pod. Do not print passwords to identify credentials; use secret references/versions and authentication outcomes. If image v3.2 is buggy while the new config/secret is compatible with v3.1, the image can be rolled back. If the endpoint config is wrong, restore the config revision after verifying the database role. If the new credential does not work, use the rotation procedure to restore a valid credential, ensuring connection pools are refreshed. If checkout v2 causes errors without incompatible side effects, disable the flag and reconcile any transactions that occurred.

Before bringing v3.1 back, verify it can read the current schema/data, understands the selected config revision, and can authenticate with the currently active credential. Do not revoke the old credential before all Pods have switched over and been successfully verified.

## 17. Pre-release checklist for artifacts/config/secrets

### Artifact

- [ ] Artifact is built from a specific source commit.
- [ ] Image/package has an immutable version and digest.
- [ ] Artifact has been scanned/tested and promoted consistently across environments.
- [ ] Release record stores source commit, image digest, and chart revision.

### Configuration

- [ ] Build-time and runtime config are distinguished.
- [ ] Schema/types/ranges/defaults and validation are present.
- [ ] Config source precedence order is documented.
- [ ] Config revision/checksum is attached to the Pod/release.
- [ ] It is known whether config changes require a reload or restart.
- [ ] No unexplained config drift exists.
- [ ] Old/new versions can read config during the compatibility window.

### Secret

- [ ] No secrets in Git, images, ConfigMaps, logs, or CI output.
- [ ] Secrets are provisioned from a managed source with least privilege.
- [ ] Encryption at rest/in transit and RBAC are configured.
- [ ] Rotation includes overlap, verification, and ordered revocation.
- [ ] Connection pools/processes have picked up the new credential.
- [ ] Expiry monitoring and auditing are in place.

### Deployment and recovery

- [ ] Artifact/config/secret/flag revisions are recorded separately.
- [ ] Rolling/Blue-Green/Canary has a way to observe each revision.
- [ ] Rollback target is a tested artifact/config pair.
- [ ] Secret rollback complies with rotation/revocation policy.
- [ ] Feature flags are not treated as data rollback.
- [ ] Metrics exist per Pod/version/config revision and business outcome.
- [ ] After rollback, readiness, authentication, and business behavior are verified.

## Key takeaways

Artifacts, configuration, and secrets are three distinct inputs to a workload. The artifact defines the software; runtime configuration defines how the software operates; secrets provide credentials that must be protected. Building immutable artifacts aids reproducibility, while config and secrets require separate versioning, access control, validation, and rotation.

Changing a ConfigMap does not automatically update environment variables in a process; mounted files only take effect when the application re-reads them; secret rotation must account for connection pools and when to revoke old credentials. In Rolling Update, Blue-Green, and Canary, multiple revisions may coexist, so the config schema must be compatible. Record the image digest, config revision, secret reference, and feature flag state to analyze incidents and choose the right rollback. Do not roll back image, config, or secret independently if the resulting combination is no longer compatible with the running data and system.
