# Preventing Secrets from Entering Deployment Logs, Artifacts, or Routing Flags

**Chapter: Configuration and Secrets**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` service. During Recreate, Rolling Update, Blue-Green, or Canary deployments on Kubernetes/cloud platforms, pipelines must pass configuration, authenticate to registries, access cloud APIs, connect to databases, call APIs, and control traffic. Sensitive values can pass through many tools and intermediate layers: CI runners, shells, build systems, container images, Helm, GitOps controllers, the Kubernetes API, log collectors, tracing backends, and feature flag systems.

A secret leaked in logs or artifacts often outlives the deployment that caused it. Logs can be replicated across systems; images can be cached or mirrored; release bundles can be downloaded; route configs can be saved in Git or deployment history. Therefore, design the secret flow from issuance through revocation, restrict where secrets are decrypted, and inspect every storable output.

Core principle: **logs, artifacts, and routing/feature flags are operational data readable by many systems and users; they are not secret stores.** Pass secrets only to components that genuinely need them, for the shortest duration, with least privilege and revocability.

## 1. Identifying secrets and where they can leak

Secrets are data that, if known by unauthorized parties, can be used to access systems, impersonate identities, decrypt data, or perform actions on the system's behalf.

| Category | Examples | Risk if exposed |
|---|---|---|
| Authentication credential | Passwords, API keys, access tokens, refresh tokens | Unauthorized access to services or accounts |
| Signing/encryption key | Private keys, JWT signing keys, KMS data keys | Forging tokens or decrypting data |
| Database credential | Username/password, connection strings with passwords | Reading, modifying, or deleting data |
| Cloud credential | Access keys, service account keys, kubeconfig | Compromising cloud/cluster resources |
| Registry credential | Container registry login tokens | Unauthorized image pulls or pushes |
| TLS material | Private keys, client certificates and private keys | Impersonating endpoints or decrypting connections in certain scenarios |
| Webhook/integration secret | Signing secrets, webhook tokens | Forging callbacks or triggering integrations |
| Recovery material | Backup encryption keys, recovery codes | Accessing data backups or unauthorized recovery |

Not all configuration is secret. Hostnames, ports, timeouts, replica counts, and route weights are usually ordinary configuration. However, connection strings can contain passwords; URLs can contain tokens; route rules can contain sensitive identifiers. Classify by actual content, not by filename.

Common leak surfaces:

- CI/CD console output and command traces.
- Shell history, process arguments, and environment dumps.
- Build logs, test reports, crash dumps, and debug bundles.
- Docker build contexts, image layers, and build caches.
- Helm values, rendered manifests, release history, and GitOps diffs.
- Kubernetes Secrets, ConfigMaps, annotations, and events.
- Application logs, access logs, audit logs, and distributed traces.
- Feature flags, routing rules, request headers, URL queries, and cookies.
- Artifact repositories, SBOMs, provenance, package registries, and backups.
- Tickets, chats, screenshots, or attachments created during incident handling.

## 2. Secret lifecycle model in the delivery pipeline

Secrets need a clear lifecycle: creation/provisioning, distribution, usage, rotation, and revocation.

~~~mermaid
flowchart LR
    A["Secret manager / KMS"] -->|"Short-lived identity"| B["CI/CD runner"]
    B -->|"Build without embedding"| C["Image / artifact"]
    B -->|"Deploy reference only"| D["Kubernetes / cloud runtime"]
    D -->|"Workload identity"| A
    A -->|"Runtime secret"| E["Application process"]
    E --> F["Use in memory or protected file"]
    G["Logs / traces / artifacts"] -.->|"Must exclude secret values"| H["Redaction and scanning"]
~~~

A sound design exhibits these traits:

- Secrets have an owner, purpose, scope, and expiration/rotation policy.
- CI runners use short-lived identities instead of static cloud keys where supported.
- Build stages receive secrets only when truly needed; never write them into image layers or caches.
- Deployment artifacts contain only secret references, never plaintext.
- Workloads retrieve secrets via workload identity or controlled runtime injection.
- Applications read only the secrets required for their function.
- Logs/traces record only allowlisted metadata, never credentials or sensitive payloads.
- Secrets can rotate/revoke independently of image releases.
- All secret accesses are audited at an appropriate level.

Do not pass secrets through every layer simply because the pipeline can access them. A build job compiling source code does not need production database credentials.

## 3. Do not treat CI/CD masking as a security boundary

CI platforms often provide secret stores and masking to obscure certain values in console output. This is a risk-reduction layer, not a guarantee that secrets cannot leak.

Masking can fail when:

- Values are encoded, escaped, split, or transformed.
- A tool prints part of a secret or a structure containing a secret.
- Logs are produced by a helper tool or child container.
- The secret was not registered with the masking system.
- Values appear across multiline output.
- Secrets are written to artifacts/reports rather than console output.
- A debug command dumps the entire environment or request headers.

Thus, the first rule is never printing secrets. Masking is defense-in-depth for accidents, not justification for permitting debug output with credentials.

## 4. Preventing secret exposure in CI logs and shells

Convenient debug commands frequently cause leaks:

~~~bash
# Do not use in jobs holding secrets
set -x
env
printenv
cat .env
curl -v -H "Authorization: Bearer $API_TOKEN" "$API_URL"
docker login -u "$REGISTRY_USER" -p "$REGISTRY_PASSWORD"
~~~

These can write values into console logs, shell traces, process lists, or tool logs. Never enable shell tracing around secret-handling blocks. Avoid passing credentials via command-line arguments when a tool supports stdin, file descriptors, or secure secret files; command lines can appear in process inspection or diagnostic logs.

Safer practices:

- Retrieve secrets from the CI secret store or secret manager only when a job actually needs them.
- Disable shell tracing for sensitive sections.
- Use stdin login mechanisms or credential helpers instead of passing passwords as arguments.
- Never run `env`, `printenv`, `set`, `cat` on secret files, or dump request objects.
- Do not print response bodies/headers from authentication APIs.
- Do not use `curl` verbose or HTTP debug along paths carrying `Authorization`/`Cookie`.
- Restrict log read permissions on runners; use ephemeral runners and wipe workspaces after jobs.
- Avoid sharing the same runner between untrusted jobs and jobs holding production secrets.
- Use short-lived tokens with restricted audience/scope and automatic expiration.
- Delete temporary files containing secrets in cleanup steps; prefer ephemeral runners and `tmpfs` where appropriate.

Example registry login via stdin:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" |
  docker login registry.example.com     --username "$REGISTRY_USER"     --password-stdin
~~~

This example avoids passing the password in `-p` and avoids actively printing the value. Still ensure the shell does not have `xtrace` enabled, wrappers have no debug logging turned on, and environments are not saved into artifacts.

### 4.1. Never put secrets in URLs

Avoid:

~~~text
https://deploy.example.com/release?token=SECRET_VALUE
https://api.example.com/v1?api_key=SECRET_VALUE
~~~

URLs can appear in access logs, browser history, proxy logs, tracing spans, monitoring, and referrers. Use the `Authorization` header or proper identity mechanisms, while configuring logs to exclude sensitive headers. For webhooks, prefer signature headers and replay-resistant timestamps instead of query string tokens.

### 4.2. Avoid secrets in exceptions and test output

Test frameworks can print full requests, environments, or objects on assertion failures. Design test helpers to redact before serializing. Never put real secrets into fixtures; use revocable sandbox credentials with minimal permissions.

## 5. Using workload identity and short-lived credentials

Static access keys in CI variables can persist for months, get copied across environments, and become hard to track.

Where supported by the platform, use federation/OIDC or workload identity:

1. The runner receives an identity token with a specific audience.
2. Cloud IAM verifies the issuer, subject, repository/environment, and policy.
3. IAM issues temporary credentials with a short lifetime.
4. Credentials carry only the permissions needed for the job.
5. Tokens expire after the job; trust policies can be revoked when needed.

Restrict trust by repository, branch/tag, environment, workflow, and audience. Never grant production access to arbitrary branches or pull requests from forks.

In Kubernetes, Pod workload identity lets applications access a cloud secret manager without mounting static cloud service account keys. Disable auto-mounting service account tokens if a Pod does not need the Kubernetes API; if needed, restrict RBAC and appropriate audience/token lifetimes.

## 6. Storing secrets in a secret manager

A secret manager/KMS provides storage for sensitive values with access policies, auditing, and rotation.

Recommended requirements:

- Isolate secrets by environment, service, and purpose.
- Enforce least privilege at the secret/path/secret-version level.
- Audit accesses, denied accesses, and rotation events.
- Versioning and current/previous states.
- Rotation with overlap so consumers swap credentials safely.
- Expiration or checks for overly aged unused credentials.
- Key management backup/recovery per policy.
- Separate secret administration permissions from application deployment permissions.
- Never grant read/list across an entire vault to a workload needing only one secret.

Never reuse the same password across dev, staging, and production. If staging is compromised, production must not be affected.

## 7. Kubernetes Secret: Base64 is not encryption

Kubernetes Secret objects represent data values in Base64 within YAML/JSON. Base64 is merely encoding, not secret protection. When Secrets are stored in etcd, configure encryption at rest and protect API/etcd access permissions.

Safeguards:

- Enable encryption at rest for Secrets in etcd, preferring envelope encryption with an appropriate KMS.
- RBAC allows only required ServiceAccounts/namespaces to read specific Secrets.
- Restrict `get`, `list`, and `watch` on secrets; `list` permission can expose multiple secrets in the same namespace.
- Do not mount every Secret into every container.
- Never place Secrets into ConfigMaps, annotations, labels, or plaintext Git manifests.
- Restrict exec/debug access into Pods because users with exec permissions can read process files/env.
- Use network policies and workload identity for secret manager access.
- Audit reads and modifications of Secrets.
- Never run `kubectl get secret -o yaml` into logs or share its output.

With GitOps, commit only references or manifests encrypted with properly key-managed tools. Never log rendered plaintext manifests or decrypted diffs.

### 7.1. Referencing Secrets from Pods

Example Deployment referencing only a pre-provisioned Secret:

~~~yaml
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
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
          volumeMounts:
            - name: database-credentials
              mountPath: /var/run/app-secrets/database
              readOnly: true
      volumes:
        - name: database-credentials
          secret:
            secretName: catalog-db-credentials
            defaultMode: 0400
~~~

The manifest contains no passwords; it only references the Secret object. The application reads the needed files from the volume. Ensure the process UID/GID can read the file and other containers cannot mount that volume.

Secret volumes update via Kubernetes projection, yet the application must re-read the file to get the new version. Mounting via `subPath` does not receive automatic updates like normal volume projection. When using environment variables, values do not auto-change in running processes; Pods usually need restarting after rotation.

### 7.2. Secrets via environment variables vs. file mounts

| Approach | Advantages | Risks / limitations |
|---|---|---|
| Environment variables | Easy integration with legacy apps | Can leak via process inspection, crash dumps, debug endpoints, or env dumps; do not auto-update on rotation |
| Read-only secret volume | Keeps values out of manifests and process environments | Requires managing file permissions, reloads, and volume projection |
| Secret manager SDK | Identity-based access and ability to fetch new versions | Application must manage caching, retries, timeouts, and auditing |
| CSI/external secret integration | Decouples secret lifecycle from images | Depends on controller/provider and permission configuration |

Choose based on runtime and threat model. No method is safe if the application logs the value after reading it.

## 8. Using External Secrets or CSI to store only references in manifests

A common pattern is External Secrets Operator or Secrets Store CSI Driver. Manifests hold the secret name/path and key mappings; the controller/driver fetches values from the secret manager using its granted identity.

Conceptual example:

~~~yaml
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: catalog-db-credentials
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: production-secret-store
    kind: ClusterSecretStore
  target:
    name: catalog-db-credentials
  data:
    - secretKey: username
      remoteRef:
        key: production/catalog/database
        property: username
    - secretKey: password
      remoteRef:
        key: production/catalog/database
        property: password
~~~

This example follows External Secrets Operator; API versions and CRDs must match what is installed in the cluster. The manifest contains references and key names, not secret values. Protect read permissions on the ExternalSecret, target Secret, controller identity, and controller logs.

## 9. Never bake secrets into container images or build artifacts

A severe mistake is placing credentials into Dockerfiles, build arguments, or image environments.

Do not do this:

~~~dockerfile
ARG API_TOKEN
ENV API_TOKEN=$API_TOKEN
COPY .env /app/.env
RUN echo "$API_TOKEN" > /app/token.txt
~~~

Values can persist in image metadata, build history, layers, caches, or the filesystem. Deleting a file in a later layer does not remove data from earlier layers. Multi-stage builds reduce exposure surface, yet cannot save secrets left in accessible layers/caches.

Never pass secrets through `ARG`/`ENV` for builds. If the build truly must fetch private dependencies, use BuildKit secret mounts:

~~~dockerfile
# syntax=docker/dockerfile:1.7
FROM alpine:3.20 AS build
RUN --mount=type=secret,id=repo_token ./fetch-private-dependency.sh --token-file /run/secrets/repo_token
~~~

A secret mount does not automatically guarantee safety if the script prints the token, writes it to a file, cache, or command output. Scripts must consume tokens in memory/protected inputs without logging values.

Pass build secrets using the builder's secret mount mechanism, never putting values into the build context or command-line arguments. Enforce access controls on build caches; caches can also hold sensitive data if a build script writes mistakenly.

### 9.1. Restricting the build context

Use `.dockerignore` to exclude unnecessary files:

~~~text
.git
.env
.env.*
*.pem
*.key
kubeconfig*
secrets/
credentials/
*.tfstate
~~~

This list is an example and should be tailored to the repository. `.dockerignore` reduces the chance of sending sensitive files into the build context, but does not replace secret scanning and Dockerfile reviews.

### 9.2. Inspecting artifacts post-build

Before publishing an image/package:

- Scan the filesystem and image layers.
- Inspect image history, metadata, and labels.
- Check package archives, test reports, and generated configs.
- Audit build caches under access controls.
- Scan for secret patterns and abnormal entropy.
- Confirm artifacts contain no `.env`, `kubeconfig`, private keys, or tokens.
- Verify SBOM/provenance contain no secrets in metadata or command parameters.

SBOMs and provenance are supply-chain transparency documents; they are not secret stores. Include only packages/versions, digests, build identities, and traceability metadata.

## 10. Never put secrets into Helm values or rendered manifests

Helm values are often stored in repositories, CI logs, release metadata, or viewed with debug commands. Never pass passwords/API tokens via `values.yaml`, `--set`, `--set-string`, or rendered manifests.

Avoid:

~~~bash
helm upgrade --install catalog-api ./chart   --set database.password="$DB_PASSWORD"   --debug
~~~

Values can appear in command logs, shell traces, process arguments, Helm release records, or debug output. Do not assume `--hide-secret` or masking protects all output; verify the behavior of your exact Helm version and plugins.

Use references:

~~~yaml
database:
  existingSecret: catalog-db-credentials
  usernameKey: username
  passwordKey: password
~~~

The chart stores only Secret names and key names. Do not log rendered manifests containing injected data. If encrypted secret manifests must be stored, use an encryption tool with clear KMS/key ownership and decrypt only in authorized environments.

## 11. Preventing secret leaks in application logs, access logs, and audit logs

Even if the pipeline never prints secrets, the application can record credentials when handling requests or errors.

Commonly leaked items:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- Query parameters such as `token`, `key`, `password`, `signature`.
- Request/response bodies containing authentication data.
- Database connection strings.
- Exception messages containing URLs or headers.
- Environment/config dumps.
- SQL statements with literal credentials or personal data.
- Webhook payloads/signatures.
- Debug objects dumping full request contexts.

Design allowlist-based logging:

- Log only fields explicitly deemed safe.
- Redact sensitive headers before logging or exporting traces.
- Strip sensitive query parameters from logged URLs.
- Do not log request bodies by default; use schema-specific field allowlists if needed.
- Redact exceptions before serialization.
- Do not record tokens in span attributes, baggage, or metric labels.
- Use request IDs/trace IDs to correlate events instead of logging credentials.
- Restrict log read access, retention periods, and export capabilities.
- Test redaction with mock values before release.

Safe log example:

~~~json
{
  "event": "outbound_request_failed",
  "service": "catalog-api",
  "dependency": "inventory-service",
  "http_status": 503,
  "duration_ms": 820,
  "release": "4.8.2",
  "request_id": "req-test-1042",
  "authorization": "[REDACTED]"
}
~~~

Even better is omitting the `authorization` field from logs when unneeded. Redaction should occur before data leaves the process, not wait until reaching the dashboard.

## 12. Tracing, baggage, and metrics can also leak secrets

Distributed tracing propagates metadata across services. Putting access tokens, cookies, emails, or raw user identifiers into span attributes/baggage causes data to replicate across collectors and tracing backends.

Rules:

- Never record `Authorization`/`Cookie` in spans.
- Never put passwords, API keys, or private keys in baggage.
- Propagate only approved correlation IDs or cohort IDs.
- Never use secrets/tokens as metric labels.
- Never use raw URLs containing query tokens as span names.
- Enforce attribute allowlists and size limits.
- Check whether auto-instrumentation captures headers/bodies automatically.
- Redact at the SDK/collector before export.
- Restrict trace access permissions and retention.

High-cardinality metric labels can also leak data if they include user IDs, emails, or tokens. Use only bounded dimensions such as route templates, regions, releases, and bounded cohorts.

## 13. Routing rules and feature flags are not secret stores

Routing flags and feature flags determine which version or behavior handles a request/job. They are often stored in config repositories, databases, control planes, or widely accessible dashboards.

Never store in flags or route configs:

- API keys, passwords, access/refresh tokens.
- Private signing keys or certificate private keys.
- Webhook secrets.
- Connection strings with credentials.
- Secrets used for service-to-service authentication.
- URL queries containing tokens or credentials.

Flags should hold operationally publishable control data:

- Enabling/disabling a feature.
- Canary weights or rollout phases.
- Region/route allowlists.
- Normalized or pseudonymized cohort identifiers.
- Release/version selectors.
- Kill switches and expiration timestamps.

Example:

~~~yaml
routing:
  service: catalog-api
  stable:
    weight: 90
  candidate:
    weight: 10
  match:
    region:
      - ap-southeast-1
    cohort: internal-test
~~~

This example contains only routing metadata. If a route needs a credential to call upstream, route config should reference the proxy's or workload's dedicated identity/secret; never embed tokens in rules.

### 13.1. Never use secrets as routing keys

Never route based on bearer tokens, API keys, or cookies containing credentials. Such values can be logged in proxies, cache keys, traces, analytics, and audit trails.

Use attributes designed for targeting:

- Non-sensitive headers validated and normalized by the gateway.
- Random or pseudonymous cohort IDs.
- Bounded-cardinality tenant tiers.
- Regions or release channels.
- Stable hashes over approved identifiers, when consistent bucketing is needed.

Do not place PII or raw user IDs into feature flags unnecessarily. Respect consent, retention, and access policies.

### 13.2. Protecting flag administration

Feature flags may not contain secrets, yet permission to change them impacts production traffic. Apply RBAC, approvals for high-risk flags, audit logs, and expirations for temporary flags. Separate permissions to edit routing weights from permissions to read the secret manager.

A quick flag rollback does not replace rotating/revoking an exposed credential. If a token leaked, revoke the token at the issuing authority; turning off a route or flag only temporarily reduces exposure.

## 14. Protecting manifests, config, and GitOps

GitOps repositories should store declarative configuration and secret references. Prevent plaintext secrets from appearing in:

- Deployment/StatefulSet manifests.
- ConfigMaps.
- Helm values and chart defaults.
- Kustomize patches/overlays.
- Argo CD/Flux diffs or rendered output.
- CI-generated manifests.
- Release bundles and repository backups.

Safeguards:

- Use a secret manager or an approved encrypted secret workflow.
- Never commit `.env`, private keys, or `kubeconfig`.
- Enable pre-commit and server-side secret scanning.
- Enforce branch protection, reviews, and signed commits per policy.
- Restrict access to CI logs and deployment artifacts.
- Disable debug output that might print decrypted values.
- Inspect generated manifests before applying.
- Never send manifests with plaintext Secrets into tickets/chats.

`.gitignore` only ignores untracked files; it does not remove already-committed secrets. Any committed secret must be treated as exposed to everyone who could read the repository during that window.

## 15. Secret scanning and policy enforcement in CI

Secret scanning must run at multiple stages:

| Checkpoint | What is checked |
|---|---|
| Developer/pre-commit | Detects keys/tokens before committing |
| Pull request | Scans diffs and new files |
| Repository history | Finds historical secrets ever committed |
| Build context | Checks files sent into the builder |
| Image/package | Scans layers, metadata, and archives |
| Rendered manifest | Searches deployment output for plaintext |
| Logs/reports | Checks outputs and test artifacts |
| Runtime | Detects anomalous secret access and policy violations |

Scanners detect known patterns or high entropy, yet cannot guarantee catching every secret. Custom secrets, encoded tokens, or split credentials can slip through. Pair scanners with justified allowlists, policy-as-code, and reviews.

A pipeline should:

1. Run secret scans before building.
2. Block merges/publishes on unresolved critical findings.
3. Scan images/artifacts post-build.
4. Scan rendered manifests pre-deploy.
5. Inspect logs and test reports.
6. Record finding IDs, file/paths, and detected secret types without logging secret values in reports.
7. Allow exceptions only with an owner, expiry, and justification.

Never use regex scanners as an excuse to store secrets in artifacts. A clean scan is just one control signal, not a replacement for secure secret flow design.

## 16. Rotation, revocation, and zero-downtime rollout

Secret rotation replaces a credential with a new version and removes the old credential. This process must align with rollouts because multiple Pods/regions may run in parallel.

A safe cycle typically includes:

1. Create the new credential with appropriate permissions.
2. Allow both old and new credentials to stay valid for a short window if the target system supports it.
3. Update the secret manager version or external secret reference.
4. Trigger application reload/restart via the designed mechanism.
5. Verify all Pods/regions use the new credential.
6. Verify requests succeed and authentication failures are absent.
7. Revoke the old credential.
8. Inspect audit logs and confirm the old credential is no longer used.

With Kubernetes Secrets via environment variables, Pods usually require restarts to pick up new values. Secret volumes can update via projection, yet applications must re-read files; `subPath` does not auto-update like regular projected volumes. Test behavior before applying in production.

If a secret is discovered leaked:

- Immediately revoke/rotate potentially exploitable credentials.
- Determine scope, owner, permissions, and exposure window.
- Inspect access/audit logs for signs of use.
- Remove or restrict access to affected artifacts/logs/repositories per incident policy.
- Hunt for copies across images, caches, registries, CI artifacts, backups, and tickets.
- Redeploy workloads if needed to purge the secret from runtime.
- Never just delete log lines or rewrite Git history and consider the incident closed.
- Document the incident and assess data impact.

Removing a secret from Git history or an image tag does not revoke a copied credential. Rotation/revocation is the most important control.

## 17. Secrets in deployment logs: operational rules

Before running a deploy job:

- Identify the exact secrets the job needs.
- Use short-lived identities with minimal scopes.
- Disable shell tracing around sensitive steps.
- Never enable tool debug/verbose flags that may print headers, values, or rendered manifests.
- Never dump environments or entire configs.
- Never pass secrets via URLs or arguments.
- Never save secrets into generated artifacts.
- Confirm log redaction works using test values.
- Restrict who can view logs and artifacts.
- Set retention according to operational needs.

During execution:

- Log only secret reference names/versions, never values.
- Never log decoded tokens or credentials.
- Never echo secret manager responses.
- Never include secrets in exception messages.
- Never write secrets to pipeline output variables unless the mechanism is explicitly designed to protect values.
- Never upload debug logs to chats/tickets before verifying redaction.

After execution:

- Scan logs and artifacts.
- Check registries and build caches.
- Check release history/rendered manifests.
- Revoke temporary credentials if they do not auto-expire.
- Record an audit entry for the access.

## 18. Conceptual secure pipeline example

A workflow should separate build and deploy:

~~~text
Build job:
  checkout source
  secret scan
  compile and test
  build image without production secrets
  scan image and package
  publish immutable image digest
  create SBOM and provenance without secret values

Deploy job:
  authenticate using short-lived workload identity
  fetch only deployment permissions
  render manifest with secret references
  validate policy and scan rendered output
  apply deployment
  wait for health and rollout
  verify traffic and release health
  revoke temporary credentials / end session
~~~

The build job does not need production database passwords. The deploy job usually does not need to read database password values either; it only needs permission to update manifests or secret references. The application runtime is what actually needs the credential to connect to the database.

### 18.1. Example application runtime reading a secret file

Pseudocode:

~~~python
from pathlib import Path

def load_database_password():
    secret_path = Path("/var/run/app-secrets/database/password")
    return secret_path.read_text(encoding="utf-8").strip()

def create_database_pool():
    password = load_database_password()
    return build_pool(password=password)
~~~

This is an illustrative example. Never log the password variable, connection string object, or exceptions containing credentials. In production, handle permissions, reload/rotation, file replacement, and safe pool recreation properly.

## 19. Runbook for preventing and handling secret leaks

**Step 1 – Classify data**

- List secrets, ordinary configs, and routing metadata.
- Identify owners, environments, scopes, and expirations.
- Identify which components genuinely need each secret.

**Step 2 – Map data paths**

- CI runners and shells.
- Build contexts, image layers, and caches.
- Helm/GitOps/rendered manifests.
- Kubernetes Secrets and runtime volumes.
- Application logs, traces, and audits.
- Feature flags, routing configs, and release artifacts.

**Step 3 – Close leak paths**

- Move secrets into a secret manager.
- Use workload identity/short-lived credentials.
- Strip secrets from build arguments, images, and manifests.
- Configure redaction allowlists for logs/traces.
- Remove secrets from routes/flags and replace with appropriate references.
- Enable scanners across source, artifact, and deployment stages.

**Step 4 – Pre-deploy verification**

- Scan source, images, and rendered manifests.
- Test CI logs with mock secret test values.
- Verify artifacts contain no sensitive files/keys.
- Check RBAC and workload identity.
- Test rotation/reload behavior.
- Confirm routes/flags hold only necessary metadata.

**Step 5 – If a leak is detected**

- Revoke/rotate the credential.
- Pause rollouts if the new credential has not been safely distributed.
- Identify places where copies may exist.
- Inspect audit accesses and anomalous activity.
- Restrict access to related logs/artifacts/repositories.
- Redeploy workloads and verify the new credential.
- Record the incident, scope, and corrective actions.

**Step 6 – Post-remediation verification**

- Scanners show zero unresolved findings in current artifacts.
- Old credential is revoked.
- Runtime uses the new secret version.
- Logs/traces record no secrets in test cases.
- Routes/flags contain no credentials.
- Access policies and auditing work properly.
- Regions/Pods have converged.

## 20. Practical exercise: auditing secret flow in a deployment

Perform in a lab/staging repository and cluster using revocable mock credentials. Never introduce production secrets into the exercise.

**Step 1 – Create a test secret**

- Create a sandbox token with least privilege.
- Store it in the lab's secret manager or secret store.
- Record the secret reference and version without writing the token value into the form.

**Step 2 – Check CI logs**

- Run a test build/deploy job.
- Check shell tracing, environment dumps, and tool verbosity.
- Use a test value to confirm masking/redaction.
- Verify logs contain only secret references or status, never values.

**Step 3 – Check images/artifacts**

- Scan build contexts and image layers.
- Inspect Dockerfiles, build args, `ENV`, and `COPY`.
- Inspect archives, test reports, SBOMs, and provenance.
- Confirm the test secret does not appear in artifacts/caches.

**Step 4 – Check Kubernetes manifests**

- Render the chart or manifests.
- Search output for passwords/tokens/private keys.
- Confirm Deployments only reference Secrets.
- Check RBAC and Secret read permissions.
- Check Secret volume read-only settings and file permissions.

**Step 5 – Check logs and tracing**

- Send test requests with mock `Authorization` headers and query markers.
- Trigger a controlled error.
- Inspect application logs, access logs, traces, and exceptions.
- Confirm sensitive values were stripped before export.

**Step 6 – Check routing and feature flags**

- Create a Canary flag with weights and a test cohort.
- Confirm route configs contain no tokens/passwords.
- Verify targeting does not use bearer tokens or raw PII.
- Check auditing and RBAC of flag administration.

**Step 7 – Rotation and revocation**

- Create a new secret version.
- Update the runtime and confirm the application uses the new version.
- Revoke the old token.
- Confirm new requests succeed and the old credential is rejected.
- Verify no restart storms or unexpected disruptions occur.

### Verification record

| Item | Result to record |
|---|---|
| Secret inventory | Type, owner, environment, and secret reference |
| Identity | Workload identity, scope, and credential lifetime |
| CI logs | Shell tracing, masking, and redaction results |
| Build | Build context, args, layers, and cache scan |
| Artifact | Image/package/SBOM/provenance scan |
| Manifest | Helm values, rendered output, and Secret references |
| Runtime | Secret volume/env, permissions, and reload behavior |
| Logs/traces | Header/body/query redaction and exception safety |
| Routing/flags | Weights, cohorts, route metadata, and admin RBAC |
| Rotation | New version, old credential revoked, and runtime verification |
| Conclusion | Pass / Fail / Inconclusive and remaining risks |

## 21. Completion criteria

A deployment pipeline prevents secret leaks effectively when operations can prove:

- Secrets are classified with owners, purposes, scopes, and rotation policies.
- CI/CD uses a secret manager and short-lived credentials whenever possible.
- Shell traces, command arguments, environment dumps, and debug outputs do not expose secrets.
- Build contexts, Dockerfiles, image layers, caches, and packages contain no credentials.
- Helm values and rendered manifests store only secret references.
- Kubernetes Secrets are protected by encryption at rest, RBAC, and appropriate auditing.
- Runtime receives only needed secrets via file mounts, a secret manager, or protected mechanisms.
- Application logs, access logs, traces, baggage, and metrics contain no credentials.
- Routing rules and feature flags hold only control metadata, never secrets or tokens used as routing keys.
- Secret scanning runs across source, build, artifact, and deployment stages.
- Rotation can proceed during rollouts without unexpected downtime.
- When leaks happen, credentials are revoked/rotated and potential copies are investigated.
- Evidence, owners, audit records, and runbooks exist for both prevention and response.

Secrets must be managed as resources with dedicated lifecycles and access controls. Logs exist for observability, artifacts exist for software distribution, and routing/feature flags exist to control behavior and traffic. When these layers hold only necessary metadata and applications fetch credentials from controlled sources at runtime, teams can deploy, shift traffic, and roll back without spreading secrets across every release.
