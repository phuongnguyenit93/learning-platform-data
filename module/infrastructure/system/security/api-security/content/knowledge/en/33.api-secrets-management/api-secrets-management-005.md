# Scoping Secrets by Service and Environment

An API system typically has multiple services, multiple environments, and multiple credential types: database passwords, vendor API keys, OAuth client secrets, webhook signing secrets, private signing keys, certificates, and message broker credentials. If all services share a single secret or all environments read from a single secret store, one compromised service can expand laterally into many other systems.

**Secret scoping** is the practice of restricting secrets by workload, environment, purpose, and required data access boundaries. A service should read only the secrets needed for its own function in its running environment. Development, staging, and production must have separate identities, policies, and secret material. Secret path names help organize and locate items; actual permissions must be enforced through identities and access policies.

For example, `orders-api` in production needs database credentials scoped strictly to reading/writing the orders schema. When payment processing is required, it calls `payment-adapter` via an authenticated internal API; only the adapter holds payment provider credentials. `orders-api` has no need to read `billing-worker` secrets, no need for production credentials in staging, and no need for secret store admin permissions. If two services share one full-privilege credential, revoking or investigating when one service is compromised becomes far harder.

## 1. Why Scope Secrets?

Secrets are credentials or keys that grant resource access. Overly broad secret scopes enlarge the blast radius when a secret or workload is compromised.

Risk scenarios:

- Every microservice shares one database user with permissions across the entire database.
- Production secrets are copied into development to "make testing easy".
- A single Kubernetes service account has permission to read all secrets in a namespace or cluster.
- A CI pipeline has permission to read all production secrets even when deploying only one service.
- One vendor API key is shared across multiple services, making it impossible to determine which service used the key.
- A secret path is named `prod/orders/db`, yet policy allows any workload to read any path.
- Service A's secret leaks in logs, and that same credential also grants access to Service B.
- Employees or background jobs hold permissions to list/export all secrets even when needing only one specific secret.

Proper scoping helps:

1. Limit the impact of a compromised credential.
2. Revoke or rotate one service with minimal impact on others.
3. Prevent untrusted environments from accessing production.
4. Tie audit events to the exact workload, environment, and purpose.
5. Enable policies that can be automatically tested in CI/CD.
6. Support separation of duties across developers, operators, security, and service owners.

### 1.1. Scope Is Not Just a Secret Name

Naming secrets after structures like `prod/orders-api/database` is helpful, but names do not create security boundaries on their own. If every service has `read secrets/*`, an attacker can read another service's secrets regardless of how clearly paths are named.

A scoped design must combine:

- **Workload identity:** identifies the service/process requesting the secret.
- **Environment identity:** determines whether the workload belongs to dev, staging, or production.
- **Resource policy:** restricts the exact secret or secret group an identity may read.
- **Operation policy:** restricts read, write, rotate, delete, list, or administer.
- **Secret purpose:** distinguishes runtime credentials, signing keys, webhook secrets, and admin credentials.
- **Audit:** records identity, secret reference, operation, outcome, and timestamp.

### 1.2. Scoping Is Least Privilege Applied to Credentials

Least privilege does not apply solely to API endpoints or database roles. It applies equally to secret stores and KMS:

- Services read only the secrets necessary to run.
- Producers hold permissions only for keys used to sign or encrypt their own messages.
- Consumers hold permissions only to decrypt data they need.
- Runtime workloads cannot create, delete, or alter secret policies.
- CI/CD does not automatically gain read access to all secrets merely because it can deploy.
- Developers do not use production credentials in local environments.

## 2. Scope Model: Service, Environment, and Purpose

Every secret should be bound to at least three dimensions:

| Scope Dimension | Question | Examples |
|---|---|---|
| Service/workload | Who needs the secret? | `orders-api`, `billing-worker` |
| Environment | Where is the workload running? | `dev`, `staging`, `prod` |
| Purpose/resource | What is the secret used to access or do? | Database runtime, payment API, webhook signing |

Additional dimensions such as tenant, region, data classification, or deployment ring can be added if the architecture requires them. Avoid inventing excessive dimensions solely for complex naming; each dimension must map to an enforceable policy.

Example inventory:

| Secret | Service | Environment | Purpose | Required Permissions |
|---|---|---|---|---|
| Orders DB runtime credential | `orders-api` | `prod` | Read/write orders tables | Read secret; schema-restricted DB role |
| Payment provider API key | `payment-adapter` | `prod` | Call payment API | Read secret; minimal vendor permissions |
| Webhook signing key | `webhook-dispatcher` | `prod` | Sign outbound webhooks | Sign/use key; never export private key if KMS supports |
| Test DB credential | `orders-api` | `staging` | Integration testing | Access staging database only |
| Local development credential | Developer sandbox | `dev` | Run locally | Dummy data, restricted permissions |

### 2.1. One Service, One Runtime Identity

Each service should have its own workload identity per environment. For example:

```text
orders-api / dev       -> identity: dev-orders-api
orders-api / staging  -> identity: staging-orders-api
orders-api / prod     -> identity: prod-orders-api

billing-worker / prod -> identity: prod-billing-worker
```

Do not use one shared identity like `backend-service` across all services. If multiple services share an identity, the secret store cannot distinguish which service is requesting credentials, and revoking one service could impact all of them.

Identities can be issued via cloud workload identity, Kubernetes service account federation, SPIFFE/SPIRE, managed identities, or equivalent mechanisms. What matters is that workload credentials are provisioned automatically, bounded in lifetime, and tied to a verified workload/environment.

### 2.2. One Environment, One Trust Boundary

Development and staging typically have more experimenters, mock data, and broader debugging permissions than production. Therefore:

- Never allow dev/staging identities to read production secrets.
- Never share database passwords or API keys between dev and prod.
- Never place production secrets in test fixtures, sample configs, or CI artifacts.
- Separate secret stores, cloud accounts/projects/subscriptions, or at minimum policy boundaries by environment.
- Use anonymized/synthetic data in non-production; never copy raw production data merely for testing.
- Separate KMS keys or key hierarchies by environment when the threat model and platform allow.

Adding `environment=prod` to a secret name is insufficient if a dev workload still has read access to it.

### 2.3. Purpose Scope

A single service may require multiple secrets, yet not every secret should carry the same privileges:

- Database runtime credentials access only the service's database.
- Migration credentials are used only by schema deployment jobs, never granted to the API runtime.
- Vendor API keys permit only the exact required APIs/products.
- Signing keys are used solely to sign; private keys need not be exported from KMS/HSM.
- Webhook verification secrets are needed only by endpoints receiving the corresponding webhooks.
- Monitoring credentials may submit metrics/logs only, with no access to business data.

Separating credentials by purpose reduces privileges and clarifies audits. Do not bundle every credential of a service into a single `.env` file broadly readable across the entire process when components have differing lifecycles.

## 3. Designing Secret Naming and Hierarchy

Secret names should help humans identify the service, environment, and purpose without embedding sensitive values.

A usable convention:

```text
<environment>/<service>/<purpose>/<credential-name>

prod/orders-api/database/runtime
prod/orders-api/payment-provider/api-key
prod/webhook-dispatcher/signing/outbound
staging/orders-api/database/runtime
dev/orders-api/database/runtime
```

Alternatively, use separate namespaces/projects per environment with shorter names:

```text
project: production
  secret: orders-api-database-runtime

project: staging
  secret: orders-api-database-runtime
```

This is an organizational convention. Resource policies must still bind identities to specific secrets.

### 3.1. Secret Names Must Not Contain Secret Values

Never put passwords, tokens, personal emails, or sensitive data inside:

- Secret names/paths.
- Tags, labels, descriptions, or annotations.
- KMS encryption contexts if those fields can appear in audits/logs and are not appropriately classified.
- CI job names or deployment metadata.

Names should remain stable and independent of secret values. When an API key rotates, the resource name stays the same; the secret version changes.

### 3.2. One Secret per Credential/Purpose

Prefer separating credentials that have different owners, permissions, or lifecycles. For example, a database username/password can be stored in the same version for atomic updates if the provider requires it; however, database credentials and payment API keys should be separate secrets.

Combining multiple secrets into one JSON blob allows any consumer with read access to that blob to obtain all values. Parsing out only one field afterward does not restrict permissions at the secret store. Group values only when they share the same purpose, consumers, and lifecycle.

### 3.3. Secret Versions and Aliases

Secret stores typically have versions or aliases like `current`, `previous`, `active`. Define their semantics:

- Immutable version IDs for auditing and rollback.
- Alias `current` pointing to the version released for runtime.
- Old versions retained temporarily for rotation overlap.
- Revoked versions must not be re-read simply because an alias cache has not updated.

Avoid using `latest` if the platform can change the value mid-deployment without a controlled rollout. For workloads needing reproducibility, pin versions in deployments and update versions deliberately. For credentials requiring rapid rotation, dynamic aliases can be used provided refresh and cache controls are supported.

## 4. Resource Policies Must Be Grounded in Workload Identity

Secret managers must know the exact principal requesting an operation. A well-crafted policy defines:

- Principal/workload identity.
- Environment or trust domain.
- Specific secret resource.
- Permitted operations.
- Additional conditions such as namespace, audience, network, or deployment identity if needed.

Conceptual policy example:

```yaml
principal: workload://prod/orders-api
environment: prod
allow:
  - action: secret.read
    resource: secret://prod/orders-api/database/runtime
deny:
  - action: secret.list
    resource: secret://prod/*
  - action: secret.read
    resource: secret://prod/billing-worker/*
  - action: secret.write
    resource: secret://prod/*
```

This is pseudocode, not a specific cloud provider's schema. Translate it into the platform's exact IAM/Vault policy and test actual deny/allow semantics.

### 4.1. Do Not Grant Broad Service-Group Wildcards

Policies such as:

```text
allow read secret://prod/*
allow read secret://*
allow all secrets in namespace
```

can turn one workload into a principal able to read many unrelated credentials. Prefer specific resource ARNs/paths or small groups managed via policy-as-code. If a wildcard is needed for multiple instances of the same service, restrict the prefix strictly to that service/environment and verify no other secrets reside under that prefix.

### 4.2. Separate Read, List, Write, Rotate, and Administer

Do not assume secret read permission implies list or admin permissions. Secret stores often provide distinct permissions:

| Operation | Meaning | Typical Principal Needing It |
|---|---|---|
| Read/Get | Read one secret version | Runtime service requiring credential |
| List/Enumerate | List secret names | Approved operator/inventory tool |
| Create/Update | Create secrets or new versions | Provisioning/rotation workflow |
| Delete/Disable | Disable/delete secrets | Secret owner/operator per procedure |
| Set policy/Grant | Modify access permissions | Security/platform administrator |
| Rotate/Generate | Generate new credentials/keys | Rotation job or KMS-authorized workload |
| Decrypt/Unwrap | Use KEK to unwrap DEK | Consumer granted corresponding data access |

Runtime services typically need only read or purpose-specific use/sign/decrypt. They do not need permissions to list all secrets, create new secrets, modify IAM policies, or delete keys.

### 4.3. Deny-by-Default and Identity Context Verification

If no policy matches, deny. Never infer environment from pod names, request headers, or client-modifiable variables. Environment must come from a trusted identity provider/deployment trust boundary.

If workload identities carry claims such as service account, namespace, audience, or environment, the policy engine must verify the issuer and enforce audience bindings. Never trust a self-reported header like `X-Environment: prod` sent by an application.

## 5. Separating Development, Staging, and Production

Environment separation is one of the most important boundaries in secret management.

### 5.1. Preferred Isolation Model

When supported by the platform, use separate cloud accounts/projects/subscriptions or separate vaults for production and non-production. High-risk domains can be further separated:

```text
Organization
  |
  +-- Non-production account
  |     +-- Dev secret store / dev KMS
  |     +-- Staging secret store / staging KMS
  |
  +-- Production account
        +-- Orders service secrets
        +-- Billing service secrets
        +-- Webhook service secrets
        +-- Production KMS/HSM
```

This model reduces the risk of a misconfigured dev policy granting access to production. However, separating accounts/projects alone is not enough: identities, networks, CI/CD roles, audits, and admin privileges must also be separated.

### 5.2. When Accounts/Projects Cannot Be Separated

Dedicated vault namespaces, folders, secret paths, or policy boundaries can be used. In that case, ensure:

- Each environment has distinct workload identities.
- Policies prohibit dev/staging identities from reading production paths.
- KMS keys or key policies distinguish environments.
- Production admin privileges are more strictly controlled.
- Cross-environment denial tests exist.
- Non-production pipelines lack credentials to assume production roles.

A namespace is a security boundary only if the secret manager enforces authorization at that namespace and broader admin permissions do not inadvertently cross the boundary.

### 5.3. Never Copy Production Secrets to Non-Production

When integration testing against vendors or databases is needed, create dedicated credentials for vendor sandbox/test accounts. If a vendor lacks a sandbox, consider mocks/stubs or a test account with dummy data and restricted permissions. Never use production API keys in staging for quick checks.

If debugging a production incident is required, access through a time-bounded, audited, approved break-glass workflow; never export production secrets to laptops or chats.

### 5.4. Preview and Ephemeral Environments

Pull request previews, ephemeral namespaces, or test branches must never receive production privileges. Issue temporary secrets from a non-production vault, bound TTLs, and revoke them when the environment is torn down. Never let branch or PR names dictate high-privilege identity selection.

## 6. Example Permission Matrix by Service/Environment

A permission matrix helps expose unnecessary credential sharing:

| Workload Identity | Orders DB prod | Billing DB prod | Payment API prod | Staging secrets |
|---|---:|---:|---:|---:|
| `prod-orders-api` | Read | Deny | Deny | Deny |
| `prod-payment-adapter` | Deny | Deny | Read/use | Deny |
| `prod-billing-worker` | Deny | Read | Deny | Deny |
| `staging-orders-api` | Deny | Deny | Deny | Staging orders only |
| `dev-orders-api` | Deny | Deny | Deny | Dev orders only |
| `prod-deploy-orders` | Cannot read runtime values | Cannot read | Cannot read | Deny |

If `orders-api` needs to invoke `payment-adapter`, prefer calling the authenticated internal API instead of giving `orders-api` the payment provider key directly. Credentials belong in the service that owns the integration.

### 6.1. Secret Scope and Database Privileges Are Two Layers

The secret store limits who can fetch a database password; the database role limits what that password can do. Both are required:

- `orders-api` reads only the `orders-db-runtime` secret.
- That credential connects only to the orders database/schema.
- The runtime role cannot create users, alter schemas, or read billing tables.
- Migration jobs use a separate credential with DDL privileges and run only in controlled pipelines.

If secret scope is tight yet the database user holds superuser privileges, the blast radius remains huge. If the database role is restricted yet any service can fetch that password, it can still be abused.

## 7. Runtime Identity and Secret Retrieval

Secrets should be issued to workloads only after workload authentication. Avoid distributing one static master secret to every process.

### 7.1. Workload Identity Over Static Bootstrap Credentials

Options:

- Cloud managed identities or workload identity federation.
- Kubernetes service account tokens federated to cloud IAM.
- SPIFFE/SPIRE workload identities.
- Short-lived client certificates or time-bounded OAuth client credentials.
- Agents/sidecars authenticated via workload identity to retrieve secrets.

The objective is for workloads to prove their identity without retaining long-lived bootstrap secrets inside images or manifests.

### 7.2. Runtime Retrieval

A reference flow:

1. The workload starts with a platform-issued identity.
2. The workload calls the secret manager over TLS/mTLS.
3. The secret manager verifies identity, environment, and resource policy.
4. The workload receives only authorized secrets.
5. Secrets are held in memory or secure mounts within necessary scope.
6. The workload refreshes versions per rotation policy and clears old references/caches when no longer used.

Never put secrets into URLs or query strings. Never log secret manager responses. Never write secrets into exception messages, startup banners, or actuator/debug endpoints.

### 7.3. Environment Variables, File Mounts, or SDK?

| Delivery Method | Advantages | Risks / Required Controls |
|---|---|---|
| Environment variable | Easy to integrate across runtimes | Can appear in process inspection, crash dumps, diagnostic bundles, or child processes |
| File mount/CSI/sidecar | Supports permission control and file updates | Must protect filesystem, symlinks/paths, read permissions, and reload on version changes |
| Secret manager SDK | Fetches by identity, version, and audits | Creates runtime dependency; requires timeouts, cache TTLs, and failure policies |
| KMS/HSM operations | Keys need not leave hardware/service | Requires per-operation permissions and availability/latency management |

No secret delivery method is universally safe across all environments. Choose according to the threat model, restrict process access, keep secrets out of logs/dumps, and implement refresh mechanisms. If using environment variables, avoid printing the full environment at startup or during debugging.

### 7.4. Bounded Secret Caching

Calling the secret manager on every request can increase latency and network coupling. In-process secret caching can be reasonable, provided it includes:

- A TTL suited to sensitivity and rotation cadence.
- Pre-expiry refresh mechanisms.
- No indefinite caching or arbitrary disk writes.
- Clearing/replacing references when secrets are revoked.
- Tracking the active version in use.
- Explicit policies for when the secret manager is temporarily unreachable.

Never continue using a credential known to be compromised simply because a cached value remains valid. Emergency revocation requires cache invalidation or workload restarts/reloads per incident plans.

## 8. Secrets in CI/CD and Deployment

Build pipelines, deployment pipelines, and runtime workloads are distinct principals. Do not grant read access to production secrets to every job merely because the pipeline has deployment rights.

### 8.1. Separating Build Identity and Deploy Identity

- **Build identity:** compiles, tests, and produces artifacts; typically needs no production runtime secrets.
- **Deploy identity:** updates workloads, images, or secret references; does not necessarily need to read plaintext secrets.
- **Runtime identity:** the running service that needs to read/use its own secrets.
- **Rotation identity:** specialized job creating new versions or rotating credentials.
- **Break-glass identity:** emergency privileges with TTL, approval, and audit.

If a pipeline needs to update secret references or policies, grant only that exact operation. Avoid placing production secrets into build arguments, Docker layers, artifacts, test reports, or caches.

### 8.2. Never Store Plaintext Secrets in IaC State

Infrastructure as Code can manage resources and policies, yet some tools persist secret values inside state/plan files even when fields are marked sensitive. Masking output does not mean data is not stored.

Practices:

- Provision secret containers/references with IaC; populate secret values via the secret manager or a controlled workflow.
- Restrict state read access and encrypt state backends.
- Never commit `.tfvars`, manifests, or values files containing secrets.
- Never pass secrets via command-line arguments where they can be captured in process lists/history.
- Never print secrets in CI output or plan diffs.
- Manage state backups/retention as sensitive data if secret values reside inside.

### 8.3. Pull Requests and Untrusted Forks

Never expose production secrets to pipelines running on forks or unreviewed code. A workflow could be modified to print environment variables, exfiltrate secrets, or build artifacts containing credentials. Gate permissions by branch trust level, approvals, and environment protections.

### 8.4. Secret Scanning

Run secret scanning across repositories, commits, container images, IaC, artifacts, and pipeline logs. When a committed secret is discovered, removing it from history reduces further exposure but does not render the leaked credential safe; revoke/rotate it and investigate where it was cloned/cached.

## 9. Kubernetes and Containers

Kubernetes `Secret` objects are base64-encoded in manifests/API representations; base64 is not encryption. Configure datastore encryption at rest, tight RBAC, and node/pod access controls.

### 9.1. Per-Workload ServiceAccounts

Each service should have its own ServiceAccount rather than sharing a common default account when secret access is needed. Disable service account token auto-mounting if the pod does not call the Kubernetes API. If workload identity federation needs a token to exchange for a cloud identity, mount only a projected token with the exact audience, appropriate TTL, and workload-dedicated volume; do not enable default tokens for every pod.

Conceptual example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: prod-orders
automountServiceAccountToken: false
```

When using workload identity federation, configure platform annotations/labels and trust policies properly. Never allow one ServiceAccount to assume identities of arbitrary services.

### 9.2. Namespaces Are Not the Only Boundary

Namespaces help organize resources and can participate in policy, but they do not replace RBAC, network policies, admission controls, node isolation, and cloud IAM. A pod can read secrets via the Kubernetes API if its ServiceAccount is granted access; containers sharing a node can also be impacted by node or runtime privileges.

Controls:

- RBAC grants service accounts `get` only on exact needed Secrets; avoid wildcard `secrets` or namespace-wide `list`/`watch` unless needed.
- Restrict who can create pods/deployments referencing high-privilege ServiceAccounts.
- Enforce appropriate Pod Security Standards/admission policies.
- Protect nodes, kubelet, container runtimes, and etcd.
- Enable encryption at rest for the Kubernetes API datastore per cluster guidance.
- Never mount all namespace secrets into every pod.

### 9.3. CSI Drivers or External Secret Operators

CSI drivers/external secret operators can mount or synchronize secrets from secret managers. Verify:

- Which pod identity is used to fetch secrets.
- Whether secret store resource mappings are restricted by service/environment.
- Whether file permissions/ownership are minimal.
- Whether rotations update files and applications can reload them.
- Whether secrets are mirrored into Kubernetes Secret objects.
- Whether the controller identity holds overly broad read permissions.
- Whether controller logs print secret values.

If an operator syncs all secrets into a namespace, the operator's permissions and Kubernetes RBAC can become a concentration of risk. Restrict resources and service accounts as needed.

## 10. Dynamic Secrets and Time-Bounded Credentials

Static secrets can persist for months or years without rotation. Dynamic secrets are generated on demand, bound to a lease/TTL, and expire or revoke automatically.

Examples:

- Database credentials created uniquely for one service with a 1-hour TTL.
- Cloud access tokens issued via workload identity and auto-refreshed.
- Short-lived certificates issued to workloads.
- Vendor credentials issued per environment/sandbox with expiry.

Advantages:

- Reduces the window during which an attacker can use stolen credentials.
- Reduces the need to share static passwords.
- Binds credentials to specific workloads/sessions.
- Supports auditing and lease-based revocation.

### 10.1. Leases and Renewal

Consumers must handle:

- Fetching credentials before the current lease expires.
- Renewing or creating new credentials per policy.
- Updating connection pools/clients without dropping requests.
- Closing connections using old credentials once transitioned.
- Revoking leases on service shutdown or deployment termination.
- Handling renewal failures or temporary KMS/secret manager unavailability.

With database connection pools, swapping a secret in memory does not change passwords on already-open connections. Design how new pools are created and old pools drained without downtime. If a provider does not support multiple simultaneous credentials, coordinate the sequence of credential change and reconnection.

### 10.2. Dynamic Does Not Mean Unscoped

Dynamic credentials still require policies defining which workloads may generate credentials for which databases, which roles, what TTLs, and what quotas. A service permitted to create unlimited admin credentials still carries a massive blast radius even if each credential lives only one hour.

## 11. Scoping Secrets by Tenant and Region

Some systems require tenant or region isolation:

- Separate data-encryption keys per tenant.
- Separate vendor credentials per tenant contract.
- Regional secrets to satisfy data residency or distinct endpoints.
- Signing keys per integration/partner.

Do not assume every tenant needs a separate secret store; operational overhead can become prohibitive. Choose key hierarchies and policies aligned with isolation requirements, tenant count, KMS capabilities, and acceptable blast radius.

When secrets are selected by tenant, tenant context must be verified from the principal/session or routing trust boundary. Never read `tenantId` from a request body and allow selecting arbitrary keys.

## 12. Rotation When Scoped by Service/Environment

Rotation should run independently per service and environment so changing one secret does not disrupt the entire system.

A procedure:

1. Create a new credential/key for the exact service and environment.
2. Grant read/use permissions to the corresponding workload identity.
3. Update the secret version/alias or key reference.
4. Deploy/refresh consumers and verify new connectivity.
5. Monitor request success, auth failures, and active versions in use.
6. Revoke the old credential after the defined overlap.
7. Confirm no other service uses that credential before revoking.
8. Record audits and update inventory/ownership.

### 12.1. Do Not Rotate Shared Secrets Without Knowing Consumers

If multiple services share an API key, changing it can break all services or force keeping the old key longer. Before splitting, inventory consumers and issue dedicated credentials per service. Once migrated, revoke the shared key.

### 12.2. Bounded Version Overlap

Some providers allow two API keys to operate concurrently. Use overlap to migrate consumers, but enforce a deadline. Never leave an old key active indefinitely because one client has not updated. Track usage per key ID/owner if supported by the provider.

### 12.3. Emergency Revocation

If a secret leaks:

- Revoke the credential or disable the key at the issuing system.
- Create a new credential with a narrower scope if needed.
- Update the exact service/environment.
- Evict the secret from caches/runtimes where feasible.
- Inspect audit logs, source, CI, artifacts, logs, and potentially exposed endpoints.
- Evaluate abnormal requests made with the exposed credential.
- Never just delete the secret from the secret manager while forgetting to revoke at the vendor/database.

## 13. Secret Sharing and Service-to-Service Integration

If Service A needs data owned by Service B, prefer calling Service B's API using Service A's own identity rather than sharing Service B's database password or vendor key.

Example:

```text
orders-api --(service identity / scoped token)--> payment-adapter
payment-adapter --(vendor API key)--> payment provider
```

In this model:

- `orders-api` cannot read the payment provider API key.
- `payment-adapter` owns the credential and handles its rotation.
- `orders-api` is permitted to invoke only required internal actions.
- Payment adapter authenticates the caller, authorizes the action, and validates the business request.

If sharing a secret is truly unavoidable, issue distinct secrets per consumer or grant decrypt/use permissions by consumer identity. Document owner, consumers, expiry, rotation, and revocation procedures.

## 14. Failure Policies When the Secret Manager Is Unavailable

The secret manager is a critical dependency. Design startup, caching, timeout, and failure behaviors:

- If a service lacks valid credentials at startup, never boot in an open-access state or fall back to default passwords.
- During a secret manager outage, if cache holds an unexpired, unrevoked secret, bounded continuation per policy may be permitted.
- If a secret is expired, revoked, or involved in a compromise incident, never keep using stale cache.
- Retry with exponential backoff/jitter; avoid all pods retrying simultaneously and causing a thundering herd.
- Configure timeouts, circuit breakers, and alerts.
- Never fall back to another environment's secrets.
- Never log secret values during error handling.

### 14.1. Fail Closed or Bounded Last-Known-Good?

No single policy fits all services. For revoked or suspected-compromised credentials, always fail closed. For brief secret manager outages, a workload may continue using a previously verified credential for a bounded duration if policy permits, the credential is unexpired, and no revocation signal exists. The maximum window must be defined and tested.

Never automatically use production secrets in staging or another service's secrets as a fallback. That breaks scope boundaries and complicates incident investigations.

## 15. Auditing, Inventory, and Ownership

Every secret requires governance metadata:

- Secret ID/reference and purpose.
- Owner team/service.
- Environment and resource scope.
- Permitted consumer/workload identities.
- Upstream system/vendor/database.
- Created/rotated/expiry timestamps.
- Rotation policy and emergency contact/runbook.
- Data classification and retention.
- Version state and dependency list.

Never store secret values in the inventory. The inventory holds only references, owners, and non-sensitive metadata.

Audit events should record:

- Principal/workload identity.
- Secret reference and version.
- Operation (read, create, rotate, revoke, delete, policy change).
- Allow/deny outcome, reason code, timestamp, and request ID.
- Source workload/environment per identity provider.

Never log plaintext values or full secret responses. Restrict audit log read access and protect logs against tampering.

## 16. Detecting Secret Scope Creep

Monitor for:

- Workloads reading secrets outside their inventory or environment.
- A service suddenly reading more secrets than its baseline.
- Dev/staging identities requesting production secrets.
- CI runners or developer identities reading runtime secrets unrelated to the job.
- Newly added list/watch permissions or wildcard policies.
- Secrets lacking an owner, expiry, or rotation schedule.
- Secret values appearing in repositories, artifacts, logs, or container layers.
- A credential used from an unexpected workload or network.

Alerts should focus on anomalous behaviors and high-impact policy changes. A single denied request might be a misconfiguration; a dev identity repeatedly probing production secrets or one service reading hundreds of secrets requires investigation.

## 17. Testing Scope and Isolation

Policy testing should cover both allowed and denied cases. Do not only verify that your service can read its own secret.

| Principal | Requested Secret | Expected Result |
|---|---|---|
| `prod-orders-api` | `prod/orders-api/database/runtime` | Allow |
| `prod-orders-api` | `prod/billing-worker/database/runtime` | Deny |
| `prod-orders-api` | `staging/orders-api/database/runtime` | Deny |
| `staging-orders-api` | `prod/orders-api/database/runtime` | Deny |
| `dev-orders-api` | `prod/payment-adapter/vendor/api-key` | Deny |
| `prod-deploy-orders` | Read production runtime secret | Deny |
| `prod-orders-api` | Update/delete secret policy | Deny |
| `prod-orders-api` | List all production secrets | Deny unless an approved use case exists |

### 17.1. Testing Identity Spoofing

- Attempt sending header `X-Environment: prod` from a dev workload.
- Attempt modifying namespace/service account claims if the platform allows in test environments.
- Attempt assuming a production role from a non-production pipeline.
- Attempt using a workload token with the wrong audience.
- Attempt using another service's service account.
- Verify the secret manager rejects requests even when the path name appears valid.

### 17.2. Testing Rotation and Revocation

- Issue a new version and verify only the intended workload receives it.
- Verify other services cannot read the new version.
- Revoke the credential upstream and check caches/runtimes stop using it beyond policy limits.
- Test connection pools after DB password changes.
- Verify rollbacks do not reintroduce compromised credentials.
- Verify audits capture exact identity, version, and operation.

### 17.3. Testing Leakage

- Inspect startup logs, error logs, traces, crash dumps, and metrics.
- Scan source, container images, IaC state, CI artifacts, and build caches.
- Verify secrets never appear in command history or process arguments.
- Inspect Kubernetes manifests/ConfigMaps/annotations and rendered Helm output.
- Verify secrets are not printed when the secret manager times out or returns errors.

## 18. Example Per-Environment Policy Configuration

Conceptual configuration example:

```yaml
environment: prod
service: orders-api
workloadIdentity: workload://prod/orders-api

secrets:
  - name: database-runtime
    resource: secret://prod/orders-api/database/runtime
    operations: [read]
    purpose: connect-to-orders-database

  - name: event-signing
    resource: key://prod/orders-api/events/signing
    operations: [sign]
    purpose: sign-orders-events

denied:
  - secret://prod/billing-worker/*
  - secret://staging/*
  - secret://dev/*
  - secret://prod/orders-api/database/migration
```

This is solely a policy illustration, not provider syntax. If a policy engine uses deny-overrides or allow-overrides, verify exact semantics. Never rely on a single wildcard deny line to replace resource allowlists and identity scoping.

### 18.1. Separating Migration Credentials

Migration jobs may require higher DDL privileges than the runtime service:

```text
workload://prod/orders-api
  -> read secret: prod/orders-api/database/runtime
  -> database role: orders_runtime

workload://prod/orders-migration
  -> read secret: prod/orders-api/database/migration
  -> database role: orders_schema_migrator
```

Migration jobs run only in controlled pipelines with approval and auditing. Never give the API runtime credentials capable of dropping tables or creating database users.

## 19. Implementation Checklist

- [ ] Each service has its own workload identity; no shared identity across the entire backend.
- [ ] Each environment has its own identities and secret boundaries.
- [ ] Production secrets reside in dedicated, separately protected accounts/projects/vaults or policy boundaries.
- [ ] Secret names reflect environment/service/purpose without containing sensitive values.
- [ ] Resource policies bind identities to specific secrets; path naming is not treated as authorization.
- [ ] Runtime services have only required read/use/sign/decrypt permissions; no default list/write/delete/admin.
- [ ] Database runtime credentials are separated from migration/admin credentials.
- [ ] Vendor/API keys are separated by service and environment; never shared arbitrarily.
- [ ] CI build, deploy, runtime, rotation, and break-glass identities are separated.
- [ ] No plaintext secrets in Git, images, IaC state, artifacts, ConfigMaps, or logs.
- [ ] Use workload identities/short-lived credentials instead of static bootstrap secrets where possible.
- [ ] Caches have explicit TTLs and refresh/revoke behaviors.
- [ ] Dynamic credentials handle lease renewal and connection pool transitions.
- [ ] Kubernetes RBAC, ServiceAccounts, CSI/operators, and etcd encryption are properly configured.
- [ ] Rotation schedules, overlaps, emergency revocation, and owners exist for each secret.
- [ ] Inventories track consumers, owners, purposes, environments, expiries, and upstream dependencies.
- [ ] Audits log read/rotate/revoke/policy changes and alert on cross-scope access.
- [ ] Tests cover allow/deny across services, environments, operations, and identity spoofing.
- [ ] Checks inspect for secret leakage in source, builds, runtime logs, and artifacts.

## 20. Key Principles to Remember

Secret scoping must bind to workload identity, environment, resource, and operation. Path names like `prod/orders-api/database/runtime` aid organization but do not replace IAM/Vault policies. Each service needs its own identity; dev, staging, and production must have separate credentials and trust boundaries. Runtime workloads receive only secrets required for their purpose.

Separating secrets by service enables independent revocation and investigation. Separating by environment prevents non-production from becoming an entry point into production. Separating by purpose ensures runtime credentials lack migration/admin privileges and services do not hold vendor keys owned by other services. Both secret manager policies and target-system privileges (databases, vendor APIs, KMS) must enforce least privilege.

Prefer workload identities and time-bounded credentials; bound caching, rotations, and emergency revocation. Control CI/CD, Kubernetes, IaC state, logs, and artifacts since all are potential secret leak vectors. Track inventories, audit continuously, and regularly test cross-service/cross-environment denial cases.

A practical test is using the `staging-orders-api` identity to request `orders-api`'s production secret, then using `prod-orders-api` to request `billing-worker`'s secret. Both must be rejected by the secret manager even when the caller knows the exact secret name. If merely changing a path name bypasses policy, scoping is not properly enforced.

## References

- OWASP Secrets Management Cheat Sheet — secret lifecycle, storage, access control, and rotation.
- OWASP CI/CD Security Cheat Sheet — protecting pipeline identities, credentials, and artifacts.
- NIST SP 800-57 Part 1 — Recommendation for Key Management.
- NIST SP 800-53 Rev. 5 — AC (Access Control), IA (Identification and Authentication), SC (System and Communications Protection).
- SPIFFE/SPIRE specifications — workload identity and trust domains.
- Kubernetes documentation — Secrets, ServiceAccounts, RBAC, and encryption at rest.
- HashiCorp Vault documentation — policies, namespaces, dynamic secrets, and leases.
- Cloud provider IAM/workload identity documentation — resource-scoped permissions and short-lived credentials.
