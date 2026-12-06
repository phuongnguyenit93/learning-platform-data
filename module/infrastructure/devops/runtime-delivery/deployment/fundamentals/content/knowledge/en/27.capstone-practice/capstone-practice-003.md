# Designing Environment Configuration and Delivering Secrets Outside the Package

An application can be built correctly yet still fail to start in development, staging, or production. The cause often lies in environment configuration, dependency endpoints, feature flags, certificates, or credentials. If a team bakes these values directly into an image or artifact, the same build cannot be safely promoted across multiple environments; every secret change can also force a rebuild and redeployment.

Good design separates three elements: an **immutable artifact**, **environment-specific configuration**, and **secrets delivered from a secret management system**. The artifact contains the code and dependencies required to run. Configuration describes how the application behaves in the target environment. Secrets supply credentials or cryptographic material to the right workload, at the right time, and within the required permission scope.

This capstone requires designing a process that moves the same artifact across multiple environments, validates configuration before receiving traffic, and delivers secrets without embedding secret values in source, images, packages, or logs. The design must also cover rotation, revocation, and recovery when configuration or secrets are incorrect.

## 1. Practice Objectives and Outputs

After this module, learners will be able to:

- Distinguish between standard configuration, secrets, and secret references.
- Design separate configurations for development, staging, and production.
- Keep artifacts immutable throughout the entire release lifecycle.
- Choose secret delivery mechanisms via a secret manager or workload identity.
- Restrict secret read permissions by application, environment, and resource.
- Validate configuration and secrets before the workload receives traffic.
- Rotate credentials without unplanned disruption.
- Investigate and respond when secrets are exposed or configuration is mismodified.
- Record release, configuration revision, and secret version for controlled recovery.

Required outputs include a configuration design, a secret delivery flow diagram, access policies, a deployment pipeline, and a verification checklist. Examples use hypothetical service names; syntax for secret managers, cloud identities, and orchestrators must be adapted to your actual platform.

## 2. Separating Artifact, Configuration, and Secrets

These three data types have different lifecycles and protection requirements.

| Element | Contents | Management Approach |
|---|---|---|
| Artifact | Binaries, packages, container images, and dependencies | Build once, sign/verify, identify by digest |
| Configuration | Ports, log levels, endpoints, timeouts, feature flags, resource profiles | Controlled version control or configuration service |
| Secret | Passwords, tokens, private keys, signing keys, certificate private material | Secret manager, workload identity, and access policies |

For example, database host and database name are typically configuration; the database password is a secret. The path to a secret in a secret manager is a reference, not the secret value itself. Reference names can reside in deployment configurations, while secret values are only delivered to authorized workloads.

Not every technical-looking value is public configuration. An internal endpoint may reveal sensitive topology or system names; a public certificate is not a private key; a connection string might contain a password. Classify values based on the impact if exposed, altered, or misused.

## 3. Principle of Build Once, Configure at Deploy

The exact same artifact should be promoted across development, staging, and production. Each environment supplies its own configuration and secrets.

Examples:

- Image digest is identical in staging and production.
- Database host differs by environment.
- A feature flag may be enabled in staging and disabled in production.
- Secret references point to separate namespaces or paths.
- Workload identity has permission to read only the target environment's secrets.

Rebuilding the artifact for each environment risks inadvertently releasing content different from what was tested. Baking secrets into images turns the image registry into a secret store, exposing secrets to anyone with image pull access.

Building once does not mean everything is static. Configuration revisions and secret versions still evolve independently, but must be recorded in the release record to know exactly which combination a workload ran with.

## 4. Classifying Configuration by Sensitivity

Before choosing storage locations, inventory the values the application needs:

**Standard Operational Configuration**

- Ports, protocols, and log levels.
- Timeouts, retry budgets, and concurrency limits.
- Resource requests/limits.
- Feature flags containing no sensitive information.
- Queue, topic, or bucket names.
- Approved dependency endpoints.

**Security-Relevant Configuration**

- Allowed origins and callback URLs.
- TLS modes and certificate references.
- Network destinations and egress policies.
- Authentication modes.
- Tenant isolation modes.
- Feature flags enabling administrative or data-mutating capabilities.

**Secrets**

- Database passwords or dynamic database credentials.
- API tokens and OAuth client secrets.
- Private keys used for signing or encryption.
- Registry or cloud credentials.
- Encryption keys and recovery keys.
- Session signing keys.
- Certificate private keys.

Values in the second category may not be secrets, yet still require review and change control. For instance, changing a callback URL could redirect tokens to an unintended endpoint.

## 5. Designing Configuration Structure

Configuration should have a clear structure, consistent naming, and a schema. Illustrative example:

~~~yaml
service:
  name: order-api
  environment: production
  listen_address: 0.0.0.0
  port: 8080
  log_level: info

http:
  request_timeout: 5s
  shutdown_timeout: 30s
  max_in_flight: 400

database:
  host: orders-db.internal
  port: 5432
  name: orders
  tls_mode: verify-full
  credential_ref: secret://production/order-api/database

messaging:
  broker_endpoint: broker.production.internal
  consumer_group: order-api-v3

features:
  new_checkout: false
~~~

The example contains no usernames, passwords, tokens, or private keys. The application retrieves credentials from the secret provider via the reference and its assigned identity.

Configurations should avoid mixing values in confusing formats. Use explicit units for durations, sizes, and limits. Variable names should reflect their meaning rather than deployment location. Do not fall back to production defaults for endpoints or credentials when configuration is missing; a safe default is typically refusing to start when a required value is absent.

## 6. Managing Environment-Specific Configuration

Configuration can be organized using base and overrides:

- Base contains shared non-sensitive values.
- Environment overlays contain only necessary differences.
- Site/region overlays contain site-specific endpoints or capacities.
- Runtime secret references identify required secrets.
- Policies determine which identity may read each secret.

Avoid duplicating entire configurations into nearly identical files. When multiple copies exist, a security fix might only be applied to one environment.

A precedence model might be:

1. Mandatory values supplied by the platform.
2. Approved configuration bundle for the environment.
3. Controlled site/region overrides.
4. Safe application defaults where defaults are genuinely appropriate.

Precedence rules must be documented. Do not allow arbitrary environment variables to override security policies or approved configurations without auditability.

## 7. Schema Validation and Fail-Fast

Applications should validate configuration before accepting traffic. Validation should check:

- Required fields exist.
- Data types and units are valid.
- Values fall within valid ranges.
- URLs use allowed protocols and hosts.
- Timeouts and retries do not create infinite loops.
- Resource limits do not exceed quotas.
- Environment and site identities match the deployment target.
- Secret references exist and have valid formats.
- Configuration contains no prohibited fields such as raw credentials.
- Related values form compatible combinations.

For example, request timeout must be greater than or equal to the timeout of required internal operations; shutdown timeout must suffice for graceful shutdown; retry budgets must stay within overall request time limits.

Fail-fast means the application reports a clear error and refuses traffic when mandatory configuration is invalid. It should never silently fall back to a default production database if a staging secret fails to load, nor use an empty string as a fallback password.

## 8. Configuration Delivery Sources

An application may receive configuration from:

- Files mounted at deploy time.
- Environment variables.
- A configuration service.
- Orchestrator config objects.
- Command-line arguments.
- Controlled service discovery or metadata.

Each method has trade-offs:

| Method | Advantages | Considerations |
|---|---|---|
| Mounted file | Structured, easy to validate schema | File permissions, updates, and reloads must be managed |
| Environment variable | Simple, widely supported by runtimes | Can leak via dumps, process metadata, or diagnostics |
| Config service | Supports centralized updates and auditing | Must handle availability, caching, and versioning |
| Orchestrator config | Tied to workload and deployment | Must manage read permissions and rollouts when config changes |
| Command-line argument | Easy to pass options | Never put secrets in arguments; observable via process list |

No single method is best for all applications. Choose a delivery mechanism that can be validated, access-controlled, versioned, and recovered.

## 9. Secret Managers and Centralized Secret Stores

A secret manager stores, controls access to, audits, and distributes secrets. Capabilities may include:

- Encryption at rest and key management.
- TLS for client connections.
- Policies scoped by identity, environment, and secret path.
- Version history and rotation.
- Dynamic credentials or leases.
- Audit logs for reads, writes, and revocations.
- Replication/availability aligned with DR requirements.

Do not create a single shared secret for all services. Isolate secrets by application, environment, and purpose. For example, production `order-api` only needs to read the `orders` database credentials; it does not need access to the payment service's signing key.

Secret paths should follow a stable naming convention. Path names must not contain sensitive values or personal information. Access policies must be enforced at the secret manager, not merely relied upon via pipeline conventions.

## 10. Delivering Secrets Using Workload Identity

Workload identity lets an application prove its workload identity to a secret manager or cloud provider without embedding long-lived credentials in the image.

High-level flow:

1. Platform establishes an identity for the workload.
2. Workload receives an identity token or certificate via a supported mechanism.
3. Secret manager verifies issuer, subject, audience, and environment conditions.
4. Policy checks which secret paths the workload is allowed to read.
5. Secret manager returns the secret or short-lived credential.
6. Workload uses the credential and renews it per TTL/policy.
7. Audit logs record the identity and secret access.

For CI/CD, OIDC federation can issue short-lived credentials for deployment jobs. For runtime applications, orchestrator or cloud platform workload identity can grant direct permissions. Do not use the deployment pipeline's identity as the application's runtime identity: the deployer needs permission to update workloads, whereas the application only needs access to its business dependencies.

## 11. Bootstrap: How Does the Application Obtain Its First Credential?

A critical design question is that the application needs an identity to fetch secrets, yet the identity-acquisition mechanism itself must be protected.

Do not solve this by embedding a master password in the image. Use platform-provided identity mechanisms:

- Service account bound to the workload.
- Federated identity based on orchestrator-issued tokens.
- Cloud provider instance/workload identity.
- Certificates issued via a controlled bootstrap workflow.
- Platform-managed agents or CSI providers.

Bootstrap tokens require minimal scope and the exact audience. Do not mount cluster-admin tokens into every container. If a workload fails to obtain an identity or the secret manager is unavailable, the application should follow a defined fail-closed or degraded mode policy, never defaulting to built-in credentials.

## 12. Ways to Inject Secrets into a Process

Several common patterns exist:

**Environment Variables**

Secrets are injected into the process environment. Easy to integrate, but can surface in environment dumps, crash diagnostics, process inspection, or logs if the application dumps all variables.

**Mounted Files**

Secrets are mounted as files with restricted permissions. The application reads files at startup or via reload hooks. Ownership, file mode, symlinks, and file update behavior must be controlled.

**CSI/Secret Volumes**

Orchestrators or plugins mount secrets from providers into the workload. Refresh behavior, file rotation, caching, and node/agent permissions must be verified.

**Sidecars or Local Agents**

An agent fetches secrets from the provider and exposes them via local files or sockets. IPC, lifecycle, resource usage, and agent failure handling must be secured.

**Dynamic Credentials**

Applications request credentials on demand with bounded TTLs and scopes. Refresh, lease renewal, and expired-credential handling must be designed.

Choose a pattern that is operable and testable. Do not deliver the same secret over multiple channels without reason; more copies make rotation and revocation harder.

## 13. Why Secrets Must Not Reside in Release Packages

Never place secrets in:

- Source code or committed configuration files.
- Container images, image layers, or build contexts.
- Binaries, packages, archives, or static assets.
- Docker build arguments or build logs.
- CI artifacts and test reports.
- Shared caches.
- Public manifests or templates rendered into repositories.
- Debug output, exception messages, or crash dumps.
- Metric labels, trace attributes, or URLs.

Deleting a secret from a file in a newer commit does not remove the value from Git history, image layers, or older artifacts. If a secret has been committed or built into an image, treat it as exposed: revoke/rotate the secret, trace where it was distributed, and inspect logs/audits. Deleting the file is merely supplementary cleanup.

Build arguments are not secret stores. Some builders store build metadata or layer history. Only pass secrets during a build step if the builder supports secure secret mounts and the task genuinely requires the secret at build time; most runtime credentials should be delivered at runtime.

## 14. Encryption at Rest and in Transit

Secrets must be protected both in storage and over the wire:

- Encryption at rest supported by the secret manager or storage platform.
- TLS verifying server identity, plus mutual TLS where required.
- Encryption keys managed by policy with rotation and auditing.
- Restricted backup/export permissions for secrets.
- Never pass secrets in URL query strings or unencrypted channels.
- Never write secrets to telemetry or error messages.

Encryption at rest does not replace authorization. Someone authorized to read secrets via API can still retrieve plaintext. TLS does not protect a secret once it enters a process or logs. Combine encryption with identity, access policies, isolation, and controls on where secrets are used.

## 15. Permissions by Application and Environment

Apply least privilege per workload:

| Identity | Environment | Required Permissions |
|---|---|---|
| order-api-dev | Development | Read development database credentials |
| order-api-staging | Staging | Read staging database credentials |
| order-api-prod | Production | Read production database credentials |
| release-deployer | Per release | Update workloads and secret references, no plaintext read unless needed |
| migration-job-prod | Production | Read schema migration credentials during job execution |
| observability-agent | Per environment | Read permitted metadata/metrics, never read database passwords |

Separating identities allows revoking production permissions without disrupting development. Never share the same service account across all namespaces or applications just for configuration convenience.

Policies should restrict by secret path, action, and environment. Where the platform supports conditions on workload identity, namespace, cluster, audience, or release, bind them. Check indirect permissions: permission to modify pod specs or service account bindings can let an actor assign a workload to a stronger identity.

## 16. Structuring CI/CD to Avoid Leaking Secrets

Pipelines should segregate permissions:

1. Pull request validation has no production secrets.
2. Artifact builds receive no runtime credentials.
3. Security scans read artifacts and metadata.
4. Release jobs verify digests and provenance.
5. Environment approvals complete before granting deployment permissions.
6. Deploy jobs use OIDC/workload federation to obtain short-lived credentials.
7. Runtime workloads fetch their own secrets using their own identities.
8. Post-deploy verification uses read-only permissions or scoped test credentials.

Never pass plaintext secrets through job outputs, artifacts, or caches. If a pipeline must write a secret to a secret manager, that job needs write access scoped to the exact path and must be audited. Workflow reviewers must inspect triggers, token permissions, runners, and secret injection points.

A successful pipeline run does not prove secrets were delivered safely. Verify policies and audit events in the secret manager or cloud IAM.

## 17. Versioning Configuration and Linking to Release Records

Configurations should have revisions or digests to know which version was applied. Release records can store:

- Service and environment.
- Application artifact digest.
- Configuration revision/digest.
- Secret references and secret version identifiers if supported by the provider.
- Deployment ID and timestamp.
- Workload identity or role used.
- Validation and health check results.
- Approving person or workflow.

Never write secret values into release records. Secret version IDs or non-sensitive metadata may be recorded to identify which credential version the workload received.

When configuration changes independently of the artifact, maintain change history and configuration rollback capability. Never roll back a secret to a revoked or suspected compromised version simply because it corresponds to an old release.

## 18. Safe Configuration Updates and Consistency

A configuration containing multiple interrelated fields must be updated as a consistent unit. If an application reads half of an old configuration and half of a new one, it can enter an invalid state.

Controls:

- Version the entire config bundle.
- Validate before publishing.
- Use atomic swaps or revision pointers if supported by the provider.
- Have the application read a snapshot and record the config revision.
- Define clear reload or restart procedures.
- Check health after applying.
- Roll back configuration when guardrails are violated.

During secret rotation, config references and secret versions must remain compatible. If a database password changes before the application reloads, new connections may fail. Use overlapping credentials or proper refresh mechanisms.

## 19. Rotating Secrets Without Disruption

Rotation replaces a credential with a new value and retires the old one. A safe workflow typically includes:

1. Create a new credential with matching permissions and scope.
2. Configure the provider to allow both old and new credentials during the transition window if supported.
3. Update the secret manager version or dynamic credential policy.
4. Allow workloads to receive the new credential.
5. Open new connections and verify transactions.
6. Monitor authentication errors and consumers still using the old credential.
7. Revoke the old credential once verified that no consumers remain.
8. Record the rotation event and outcome.

Do not immediately revoke the old credential upon creating the new one if workloads have not yet received and verified the new value. Conversely, do not leave the overlap open indefinitely. Set a transition window, owner, and exit criteria.

For signing keys, support key IDs or trust overlap so verifiers accept signatures created prior to rotation during the needed window. For certificates, distribute the new certificate and verify the trust chain before the old certificate expires.

## 20. Dynamic Secrets and Short-Lived Credentials

Dynamic secrets are generated on demand instead of storing a fixed, long-lived password. Secret managers can create database users, tokens, or leases with TTLs.

Advantages:

- Reduces the window during which a credential can be abused.
- Can bind permissions directly to workload identity.
- Can be revoked or expired by lease.
- Provides per-issuance auditing.
- Reduces the need to share one password across multiple instances.

Design considerations:

- TTL long enough for operations without being excessive.
- Refresh before expiration.
- Behavior when the secret manager is temporarily unavailable.
- Whether connection pools can swap credentials.
- Lease cleanup when the workload terminates.
- Limits on dynamic credential counts to avoid overloading the database.
- Behavior if a credential expires mid-transaction.

Not every application can swap passwords without restarting. Test rotation in staging with representative workloads and verify both new and existing connections.

## 21. Secret Rotation in Multi-Site Systems

With multiple regions or sites, rotation must account for replication and config reception timing:

- Does the secret manager replicate to all regions?
- Which sites have received the new version?
- Are any sites offline or partitioned?
- Could the old credential be revoked before a site reconnects?
- Will workloads across sites refresh simultaneously and cause a burst?
- Is a ring-based rollout needed similar to application deployments?

New versions can be rolled out by site groups while monitoring authentication errors and connection health, revoking the old credential only after all sites switch. In a severe secret compromise, emergency procedures may require faster revocation and accepting downtime per incident policy.

Do not assume secret replication is synchronous with config replication. Check each provider and track status per site.

## 22. Delivering Secrets in Kubernetes

In Kubernetes, service accounts, workload identity, Secret Store CSI Driver, or external secret controllers can be combined depending on the platform. Prefer models where Pods retrieve secrets from a provider via scoped identity rather than storing plaintext in manifests.

Conceptual manifest example showing only references:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: production
  annotations:
    identity.example.invalid/role: order-api-production
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: production
spec:
  template:
    spec:
      serviceAccountName: order-api
      containers:
        - name: app
          image: registry.example.invalid/order-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          env:
            - name: APP_ENV
              value: production
            - name: DB_PASSWORD_FILE
              value: /var/run/secrets/database/password
          volumeMounts:
            - name: database-credential
              mountPath: /var/run/secrets/database
              readOnly: true
      volumes:
        - name: database-credential
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: order-api-database
~~~

This is an architectural example, not a ready-to-run manifest for every cluster. Annotations, identity bindings, and `SecretProviderClass` depend on the cloud provider, driver, and organizational policies. Verify token audience, service account mapping, node permissions, rotation behavior, and how the application reads files.

Kubernetes `Secret` objects are base64-encoded in manifests; base64 is not encryption. If using Kubernetes Secrets, enable encryption at rest in the control plane, apply minimal RBAC, avoid storing plaintext manifests in Git, and consider external secret providers. Do not grant permission to read all Secrets in a namespace if a workload only needs one credential.

## 23. Delivering Configuration and Secrets in Containers or VMs

For container runtimes, pass configuration via environment or mounted files and retrieve secrets at runtime. Never add secrets to Dockerfiles, build arguments, or image layers.

For VMs or bare metal:

- Use instance/workload identity if supported by the platform.
- Have an agent fetch secrets from the secret manager using its own identity.
- Store temporary files with restricted ownership and permissions if necessary.
- Do not write secrets into user-data or cloud-init logs.
- Clean up files and credential caches per lifecycle.
- Restrict OS process and user permissions.
- Audit access and verify rotation.

For machines lacking workload identity, bootstrap certificates or credentials must be provisioned through a controlled process with limited lifetimes and revocation support. Never share a single SSH private key or cloud key across an entire fleet.

## 24. Reload, Restart, and Secret Provider Failure Behavior

When configuration or secrets change, an application may:

- Automatically reload upon file change.
- Poll the secret provider periodically.
- Receive events or notifications.
- Perform a controlled restart.
- Keep current credentials until expiration.

Define clear behavior when the provider is unavailable:

- Should newly started applications be allowed to receive traffic if they haven't retrieved secrets yet?
- Can running applications keep using current credentials until expiration?
- Are secrets cached in memory, and what is the cache TTL?
- If rotation fails midway, how is it rolled back?
- Are alerts triggered when secrets are stale or fail to refresh?

Never log secret values for debugging. Log safe metadata such as secret reference, version ID, refresh timestamp, and success/failure status. If the provider fails, never fall back to hard-coded credentials or previously revoked secrets.

## 25. Validating Configuration Before Receiving Traffic

Validation should occur across multiple layers:

**Pre-Deploy**

- Validate schema and data types.
- Verify configuration matches environment/site.
- Verify secret references exist.
- Verify identity policy grants read access to required secrets.
- Verify artifact digest and provenance.
- Verify no secret values appear in source, manifests, or images.

**At Startup**

- Retrieve configuration and secrets via identity.
- Verify dependency connectivity.
- Verify certificates and TLS.
- Check schema compatibility.
- Verify required values.
- Do not become Ready if core functionality is unsafe.

**Post-Deploy**

- Run smoke tests.
- Verify the workload uses the expected config revision.
- Verify secret version/lease metadata if supported by provider.
- Monitor authentication errors, connection pools, and business transactions.
- Verify logs and telemetry contain no secrets.

A lightweight health endpoint might still return success even if the application cannot reach its database. Distinguish between liveness, readiness, and business verification.

## 26. Observing Configuration and Secrets Without Exposing Values

Telemetry should report status without logging plaintext:

- Configuration revision or digest.
- Secret reference and version identifier if safe.
- Timestamp when credentials were issued or refreshed.
- Identity/role used.
- Secret provider access outcome.
- Time remaining until credential expiration.
- Authentication failure count.
- Certificate expiration and trust status.
- Environment, site, and application revision.

Never use secret values as metric labels, trace attributes, or log fields. Avoid dumping the entire environment on startup. Never include tokens in exception messages. Restrict access to logs and audit records, as metadata itself can reveal topology or resource names.

## 27. Responding to Exposed Secrets or Misconfiguration

If a secret exposure is suspected:

1. Identify the secret reference, version, scope, and consuming workloads.
2. Assess whether the credential is still valid and revocable.
3. Halt further distribution paths such as pipelines or artifact promotion.
4. Generate a new credential or revoke the affected one per the incident plan.
5. Update workloads and verify connectivity with the new credential.
6. Inspect audit logs, access logs, CI logs, registries, caches, and artifacts.
7. Identify resources or data that may have been accessed.
8. Revoke temporary roles/tokens and isolate runners/hosts if needed.
9. Purge unnecessary copies per retention and evidence policies.
10. Document timeline, scope, root cause, and corrective actions.

If a secret was committed or baked into an image, treat it as compromised even after deleting the file. Deleting from Git history does not revoke a credential. If leaked via logs, inspect backups, exports, and log sinks.

If misconfiguration caused the application to send data to an untrusted endpoint, restore the verified configuration, inspect network/audit logs, and assess potential data exfiltration.

## 28. Comprehensive Practice: order-api Across Three Environments

Suppose a team operates `order-api` across development, staging, and production. The service needs a database, a message broker, and a payment API. The goal is to use the exact same image digest across all three environments while provisioning endpoints and credentials separately.

### Requirements

- One immutable artifact built and scanned once.
- Non-sensitive configuration versioned per environment.
- No secrets in source, image, manifests, or CI artifacts.
- Each workload has its own identity.
- Production `order-api` only reads its own production secrets.
- Secrets can be rotated without rebuilding the image.
- Deployments receive traffic only after config and dependency validation pass.
- Auditing and runbooks exist for handling compromised credentials.

### Configuration Design

Create a base configuration containing port, timeouts, log level, and concurrency limits. Create overlays per environment containing database endpoint, broker endpoint, payment API base URL, and feature flags. Each overlay points to its own secret path.

Reference name example:

~~~yaml
database:
  credential_ref: secret://development/order-api/database
payment:
  credential_ref: secret://development/order-api/payment-client
~~~

Staging and production use separate namespaces. Never put real passwords or tokens in this file. Secret paths are protected by provider policies.

### Identity and Policy Design

- `order-api-development` is permitted to read the two development secret paths.
- `order-api-staging` is permitted to read the two staging secret paths.
- `order-api-production` is permitted to read the two production secret paths.
- `release-deployer` only has permissions to update workloads and deployment metadata.
- `migration-job` has its own identity and only receives database migration credentials while running.
- No workload may read secrets from another environment.

### Deployment Pipeline

1. Validate source and workflows.
2. Build image and generate digest.
3. Scan image and dependencies.
4. Sign or generate provenance per policy.
5. Promote the same digest to development.
6. Validate config schema and secret references.
7. Deploy, fetch secrets via workload identity, and run smoke tests.
8. Promote digest to staging, run integration/load checks.
9. Require production approval.
10. Deploy to production with production identity.
11. Verify readiness, controlled payment test flow, and order creation.
12. Write release record including image digest, config revision, and secret version metadata.

### Testing Rotation

1. Create a new database credential.
2. Update the secret manager version.
3. Have a subset of instances pick up the new credential.
4. Verify new connections and representative transactions.
5. Expand across all instances.
6. Verify no connections or consumers remain on the old credential.
7. Revoke the old credential.
8. Check alerts and audit events.

Do not rotate by replacing a single password and immediately revoking the old value before connection pools or instances refresh.

## 29. Capstone Acceptance Criteria

The design is considered passing when evidence exists for the following conditions:

| Item | Passing Criterion |
|---|---|
| Artifact | Same digest promoted across environments |
| Configuration | Controlled schema, revisions, and overlays exist |
| Secret externalization | No plaintext secrets in source, images, packages, manifests, or artifacts |
| Identity | Each workload has its own identity; no shared admin credentials |
| Authorization | Policies scope secrets by application and environment |
| Startup | Application fails fast when required config/secrets are missing or invalid |
| Rotation | Process includes overlap, refresh, verification, and revocation |
| Observability | Emits config revision, secret metadata, and audit logs without exposing values |
| Recovery | Config rollback and secret compromise response procedures exist |
| Deployment | Readiness and business verification pass before opening traffic |

Evidence should include config schemas, secret-free overlay samples, identity policies, pipeline flows, deployment records, and rotation test results. Do not include real secrets in acceptance documentation.

## 30. Common Design Mistakes

**Baking secrets into images:** the image registry becomes a credential store and rotation forces rebuilds.

**Using one secret across all environments:** a credential leak in staging can impact production.

**Granting read access to the entire secret store:** a vulnerability in one application can compromise many services.

**Using deployer identity for runtime:** applications may inherit infrastructure-mutation privileges.

**Encrypting secrets without restricting access:** an actor with read access still obtains plaintext.

**Logging the entire environment:** secrets can appear in diagnostics.

**Not versioning configuration:** makes it hard to identify which change broke the application.

**Skipping startup config validation:** workloads accept traffic with wrong endpoints or credentials.

**Revoking old credentials too early:** connection pools or unrefreshed sites can suffer outages.

**Never revoking old credentials:** rotation finishes on paper while old credentials remain usable.

**Failing to distinguish secret reference from secret value:** secret values may get committed to the config repository.

## 31. Pre-Release Checklist

Artifact and configuration:

- [ ] Artifact is built once and identified by digest.
- [ ] Config schema clearly defines types, ranges, and required values.
- [ ] Base config and environment overlays are managed.
- [ ] Sensitive configurations are reviewed and audited.
- [ ] Configuration revision is recorded in the release record.
- [ ] No secrets appear in source, images, packages, build args, or artifacts.

Secrets and identity:

- [ ] Secrets reside in a secret manager or equivalent mechanism.
- [ ] Each application/environment has a dedicated identity.
- [ ] Trust policies validate issuer, audience, subject, and environment.
- [ ] Policies restrict to exact secret paths and actions.
- [ ] Secrets are delivered at runtime, not baked into images.
- [ ] Credentials have appropriate TTLs/rotation/revocation.
- [ ] Secrets or tokens are never logged.

Deployment and operations:

- [ ] Pre-deploy validation checks config and secret references.
- [ ] Startup fails fast when mandatory config is invalid.
- [ ] Readiness reflects safe serving capability.
- [ ] Rotation has been tested with connection pools and multiple instances.
- [ ] Auditing is active for secret access and config changes.
- [ ] Alerts trigger on refresh failures or upcoming credential expiration.
- [ ] Runbooks exist for secret compromise and config rollback.
- [ ] Release record logs artifact, config revision, and secret metadata.

## Conclusion

Designing secure environment configuration and secret delivery requires keeping artifacts immutable, versioning configurations, and retrieving secrets from a dedicated management system via least-privilege identities. The same image digest can be promoted across environments while endpoints, feature flags, secret references, and workload identities are configured separately. Secrets are delivered only to workloads that need them, at runtime, and for an appropriate lifetime.

The capstone meets requirements when the team proves configuration is validated before receiving traffic, secrets never appear in release packages or telemetry, access is isolated per service/environment, rotation can be executed safely, and procedures exist for credential exposure. Release records must link artifact digest, configuration revision, and secret metadata so investigations, rollbacks, and audits can be carried out accurately.
