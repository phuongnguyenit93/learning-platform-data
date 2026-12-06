# Configuration and Secrets

## Provisioning Secrets to Applications via Authorized Mechanisms

Applications often need database passwords, API tokens, signing keys, certificates, or authentication credentials to access other services. These values are called **secrets** because unauthorized parties who obtain them could impersonate identities, read data, or perform unauthorized actions. How secrets are provisioned directly affects both security and deployment reliability.

A secure approach is for the application to prove its workload identity to a secret management system, after which the system checks permissions and returns only the secrets that workload is authorized to use. This eliminates the need to embed secrets into source code, images, or shared configuration files. Access can be restricted by application, environment, operation type, and lifetime.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, secret provisioning is part of preparing configuration and the target environment. Artifacts should remain unchanged across environments; workload identities and permissions are established in the runtime environment so the application fetches the right secrets when needed.

### 1. Distinguishing Regular Configuration from Secrets

Configuration describes how an application behaves in an environment. Some values are non-sensitive, while others enable access or identity impersonation.

| Data Category | Examples | Appropriate Management |
|---|---|---|
| Regular configuration | Environment name, log level, timeout, public endpoint address | Configuration files or environment variables with version control |
| Internal routing information | Database hostname, queue name, private endpoint | Per-environment configuration; restrict read access if it reveals architecture |
| Authentication secrets | Database password, API token, client secret | Secret manager or protected secret store |
| Cryptographic keys | Private keys, data encryption keys, signing keys | Key management service or dedicated key management system |
| Certificates and private keys | TLS certificates and private keys | Certificate manager or secret store with dedicated permissions and renewal workflows |

A database endpoint may not be a secret, whereas the username and password used to connect usually are. Similarly, a bucket name may be non-sensitive, while credentials allowing read or delete operations on that bucket must be protected.

Do not treat every configuration value as a secret. Placing everything into a secret store adds unnecessary permission and operational overhead. Conversely, never assume a value is safe merely because it lives in an environment variable or YAML file. Classify data based on the capabilities it grants to whoever holds it.

### 2. Key Concepts to Distinguish in Authorization

Secret provisioning answers two separate questions:

- **Authentication:** Who is the workload? The secret system must verify the identity of the application or process requesting access.
- **Authorization:** What is that identity permitted to do? Access policies govern which secrets may be read, written, listed, versioned, or revoked.

A workload with a valid identity is not automatically permitted to read every secret. For example, the `orders-api` service may authenticate using its own service account yet only be allowed to read credentials for its own production database. The `billing-api` identity must not share this permission.

Key components:

- **Workload identity:** an identity bound to an application, service, pod, task, or virtual machine, issued or verified by the platform.
- **Principal:** the entity granted permissions, typically a service account, managed identity, workload identity, or role.
- **Secret manager:** the store holding secrets, managing versions, enforcing permissions, and logging access activity.
- **Access policy / IAM policy:** rules specifying which operations a principal may perform on which secret or group of secrets.
- **Token or assertion:** temporary proof used by a workload to demonstrate its identity when calling the secret manager.
- **Audit log:** a record of who or which workload accessed a secret, when, and what action was performed.

Read permissions for secrets should be granted to specific workload identities. Avoid granting broad permissions to every application in a cluster or an entire development group if only one service needs the value.

### 3. Using Workload Identity Instead of Embedded Credentials

Applications need a way to authenticate with the secret manager. Common mechanisms include:

**Managed identity.** The cloud platform attaches a managed identity to a virtual machine, application, or service. The workload obtains a token from the platform identity mechanism; developers do not store long-lived client secrets inside images.

**Service account or workload identity.** In orchestration platforms, each workload can run under its own service account. The platform or an identity plugin issues short-lived tokens to the workload and binds that identity to an IAM role in the secret manager.

**OIDC workload federation.** A pipeline or workload receives an identity token from a trusted provider. The secret manager verifies the token's issuer, audience, subject, and conditions, then grants the corresponding permissions. This avoids creating long-lived access keys solely so pipelines or workloads can access resources.

**Workload certificates.** Some systems use client certificates to authenticate workloads. Certificates must be issued, renewed, stored, and revoked via processes that protect private keys.

These mechanisms differ in naming and configuration across platforms. What they share is that identity is verified by a trusted environment and can be revoked or time-bounded. If a platform does not yet support workload identity, a bootstrap credential may be required; such credentials must be strictly protected, narrowly scoped, and slated for replacement.

Never create a long-lived API key and put it into a Dockerfile, source code, a committed `.env` file, or a shared image. Whenever the image is copied to staging, registries, or developer machines, the embedded credential travels with it.

### 4. Authorized Secret Provisioning Flow

A typical secret provisioning flow proceeds as follows:

1. **Create a dedicated identity:** the platform binds the workload to a managed identity or service account specific to the application and environment.
2. **Declare policies:** an administrator or infrastructure pipeline grants read access to only the required secrets, restricting actions and resource scopes.
3. **Launch the workload:** the application starts with its attached identity; the artifact contains no credentials for accessing the secret manager.
4. **Obtain an identity token:** the workload requests a short-lived token from the platform's identity provider.
5. **Request the secret:** the application uses the token to call the secret manager for a specific secret or authorized version.
6. **Verify permissions:** the secret manager validates the token, principal, audience, policy, and secret status.
7. **Return result and write audit log:** if permitted, the secret manager returns the secret over a secure channel and records the access event.
8. **Use and renew:** the application uses the secret within the required scope and refreshes tokens or secrets according to TTL and rotation policies.

Diagram:

~~~mermaid
sequenceDiagram
    participant App as Workload orders-api
    participant IdP as Identity provider
    participant IAM as IAM / Access policy
    participant Vault as Secret manager
    App->>IdP: Request token via workload identity
    IdP-->>App: Short-lived token
    App->>Vault: Request secret with token
    Vault->>IAM: Verify principal and read permission
    IAM-->>Vault: Allow or deny
    Vault-->>App: Authorized secret
    Vault->>Vault: Write audit event
    App->>App: Use secret to connect to service
~~~

If a token is invalid or the policy denies access, the request must be rejected. Never handle authorization failures by falling back to a broader-privileged backup credential, as doing so defeats the security policy.

### 5. Designing Permissions Using Least Privilege

The principle of least privilege requires each principal to hold only the permissions needed to perform its task. Applied to secrets, this restricts **who**, **can do what**, **to which secret**, **in which environment**, and **for how long**.

Practical guidelines:

- Create separate identities for distinct applications or workloads with separate trust boundaries.
- Separate identities across development, staging, and production; never reuse production permissions in test environments.
- Grant only secret-read actions when an application only needs to read; avoid granting create, update, delete, or list-all permissions unnecessarily.
- Scope resources down to the exact secret or namespace required.
- Use roles or groups with clear names and purposes; avoid wildcard policies across all secrets.
- Set lifetimes on credentials and tokens; periodically review active permissions.
- Separate secret administration permissions from application secret-usage permissions.
- Require dedicated approval workflows for sensitive operations such as modifying policies, deleting secrets, or issuing new credentials.

Example permissions matrix:

| Principal | Resource | Granted Permissions | Unnecessary Permissions |
|---|---|---|---|
| `orders-api-prod` | Production orders database credential secret | Read active version | List all secrets, modify policies, delete secrets |
| `orders-api-staging` | Staging database secret | Read staging secret | Read production secret |
| Orders CI pipeline | Artifact registry and allowed deployment configs | Publish artifacts, update deployments | Read production database password |
| Authorized operations team | Secrets within on-call scope | View metadata or execute documented rotation | Full-store admin privileges if not required |

This example is a conceptual permission model. Actual role names and actions must match your platform's IAM model. Some systems separate metadata read permissions from secret value read permissions; verify the scope of each permission.

### 6. Fetching Secrets at Runtime vs. Injecting at Deployment Time

There are multiple ways to deliver secrets to an application. Each has distinct trade-offs and must be chosen according to the platform, runtime, and data sensitivity.

| Delivery Method | Mechanism | Advantages | Risks to Control |
|---|---|---|---|
| Runtime SDK/API fetch | App authenticates to secret manager and reads secret | Fetches fresh versions, enforces permissions at access time, avoids embedding secrets in artifacts | App depends on network and secret manager; requires caching, timeouts, and error handling |
| Agent or sidecar | Agent fetches secret and writes to file or serves via local socket | App needs minimal secret-manager auth logic | Must protect files/sockets, filesystem permissions, agent lifecycle, and secret updates |
| Mounted file | Platform or CSI provider mounts secret into a protected path | App reads files via standard interface; keeps secrets out of env vars | Must control file permissions, version sync, and behavior upon secret rotation |
| Environment variable | Platform injects secret into process environment | Easy integration with legacy apps | Can leak via process inspection, dumps, logs, or admin tools; usually requires restart for new values |
| Deploy-time injection | Pipeline or controller fetches secret and embeds into deploy config | Works for systems lacking runtime secret retrieval | Secrets may persist in state, manifests, logs, or pipeline history if misconfigured |

Whenever possible, prefer workload identity and retrieving secrets from a secret manager or mounting via platform-protected mechanisms. If using environment variables, restrict access to configuration and process listings, and avoid printing the entire environment in logs or debug pages. Environment variables do not encrypt secrets; they are merely a mechanism for passing values into a process.

If an application fetches secrets directly via an SDK, avoid calling the secret manager on every business request. Instead, fetch secrets at startup or on an appropriate schedule, cache them in memory with a bounded TTL, and refresh before expiration. Caching must be designed so revoked credentials are not retained beyond an acceptable window.

### 7. Example Secret Reference Configuration

Deployment manifests or configuration should reference secrets and identities rather than containing actual secret values.

Conceptual configuration example:

~~~yaml
workload:
  name: orders-api
  environment: production
  identity:
    provider: platform-workload-identity
    principal: orders-api-prod
  secrets:
    - name: DATABASE_PASSWORD
      source: secret-manager
      resource: production/orders/database-password
      version: current
      access: read
~~~

This is an illustrative example, not a standard schema for Kubernetes or any specific cloud provider. The `resource` field is the secret identifier; the password value never appears in the manifest. Read permissions must be configured in the secret manager or corresponding IAM system. Where supported by the platform, pin a specific version for a deployment or use an alias managed under rotation policy.

A Kubernetes configuration can reference a Secret object or use a CSI Secret Store Provider to mount data from an external secret manager. Understand clearly where the data actually resides. Kubernetes Secret objects normally represent data as Base64 in manifests/APIs; Base64 is not encryption. Enable encryption at rest for etcd data per cluster guidelines, restrict RBAC, protect backups, and consider an external secret manager. Never commit secrets to Git inside manifests encrypted with a key accessible to everyone.

### 8. Managing Secret Lifecycles and Rotation

Secrets should not exist indefinitely. The lifecycle typically spans creation, distribution, usage, renewal, rotation, revocation, and deletion according to retention policy.

**Creation.** Generate secrets using a cryptographically secure random source or let the target system issue them. Never pick weak passwords manually or share a single value across multiple applications.

**Storage.** Store secrets in a secret manager or key management service with access controls, encryption at rest, and encryption in transit. Root encryption keys must be governed by the system's dedicated mechanisms.

**Provisioning.** Workloads fetch secrets using authorized identities. Supply the right secret to the right environment and record the active version.

**Rotation.** Replace an old secret with a new value via a controlled procedure. For database credentials, create a second credential, update the application to use the new value, verify connectivity, and then revoke the old credential.

**Revocation.** When a workload no longer needs access, a team member leaves, or a credential is compromised, revoke permissions or credentials immediately per incident response procedures. Merely deleting a secret from current configuration does not guarantee the old credential is invalidated on the target system.

**Deletion.** Delete secrets from the store when no longer needed and permitted by backups, replicas, and retention rules. Deletion must be controlled to avoid breaking workloads still referencing them.

A zero-downtime rotation procedure typically involves:

1. Creating a new secret version or secondary credential on the target system.
2. Updating the secret manager and verifying workload read permissions.
3. Refreshing the secret in the application via the chosen mechanism.
4. Verifying connectivity and critical business flows.
5. Revoking the old credential once confirmed no workloads still use it.
6. Recording the version, timestamp, and rotation outcome in audit or change records.

With short-lived tokens or dynamic secrets, the system can automatically issue credentials with a TTL and revoke them upon expiration. This shrinks the abuse window, though the application must renew on time and handle temporary secret manager unavailability.

### 9. Handling Secrets in CI/CD Pipelines

Pipelines need credentials to fetch source code, publish artifacts, or deploy workloads. Pipeline credentials must use separate identities and permissions distinct from application runtime identities.

For example, the `orders-api` build pipeline may need permission to read source and push images to a registry. During deployment, the pipeline may need permission to update workloads or create revisions. The pipeline generally does not need to read the production database password; the running workload is the principal requiring that permission at runtime.

Apply the following principles:

- Prefer OIDC federation or short-lived credentials issued by the CI/CD platform.
- Separate build, artifact publish, and deploy permissions when stages cross trust boundaries.
- Never store secrets in logs, artifacts, build caches, command lines, or printable output variables.
- Log masking is only a risk-reduction layer; it does not replace minimizing where secrets are present in the pipeline.
- Expose secrets only to jobs that need them and avoid sharing across unrelated jobs.
- Restrict permissions by repository, branch, environment, or pipeline identity where supported.
- Require approvals or protection rules before pipelines deploy to production.
- Revoke old pipeline credentials when changing runners, repositories, administrators, or trust configurations.

If a pipeline must pass secret references to a workload, pass the name or resource identifier alongside appropriate access policies. Avoid having the pipeline read the secret value and write it into manifests, state files, or job outputs.

### 10. Handling Access Errors and Availability

An application may fail to retrieve a secret for several reasons: missing attached identity, expired token, mismatched audience, missing policy permission, renamed secret, revoked version, or network disruption to the secret manager.

Classify failures by layer:

| Symptom | Possible Cause | Diagnostic Check |
|---|---|---|
| Unable to obtain token | Workload identity not enabled, wrong service account, or mismatched token audience | Check identity configuration, issuer, audience, and subject |
| Permission denied | Valid principal, but policy forbids reading the secret | Check role, resource scope, action, and policy conditions |
| Secret not found | Wrong name, namespace, version, or deleted secret | Check resource identifier and version history |
| Timeout or connection error | DNS, firewall, private endpoint, or secret manager outage | Check network path, endpoint, and service status |
| App still uses old credential | Cache TTL not expired, mounted file out of sync, or process not reloaded | Check refresh strategy, cache duration, and reload mechanism |
| Target service rejects connection | Wrong secret, expired credential, or permissions changed on target system | Check secret version and target system audit logs |

Never log secret values for troubleshooting. Log resource names, version identifiers, error codes, correlation IDs, and the requesting principal—provided these do not reveal sensitive details. Secret manager audit logs help trace access requests without printing secrets.

Applications need clear behavior when the secret manager is unavailable. For secrets required at startup or for authentication, the safe choice is generally not accepting traffic without valid credentials. For secrets refreshable at runtime, continuing to use a cached copy for a defined short window may be acceptable if permitted by security policy. Never fall back automatically to default credentials or bypass authentication.

### 11. Example: Granting Database Password Read Access to orders-api

Suppose the `orders-api` service runs in production and connects to the `orders-prod` database. The password is stored in the secret manager under resource identifier `production/orders/database-password`.

**Step 1 — Create a workload identity.** The platform binds `orders-api-prod` to a dedicated managed identity or service account. Staging uses a separate identity.

**Step 2 — Grant permissions.** A policy allows `orders-api-prod` to read only `production/orders/database-password`. This identity cannot list or read `billing-api` secrets, nor modify policies.

**Step 3 — Start the application.** The deployment references only the workload identity and resource identifier. The container image contains no password.

**Step 4 — Retrieve the secret.** The application obtains a short-lived token from the identity provider, presents it to the secret manager, and retrieves the active secret version.

**Step 5 — Connect and observe.** The application builds its connection pool, logs error codes without printing the password if connection fails, and the secret manager records an audit event for the read.

**Step 6 — Rotate.** When password rotation is due, the team creates a new database credential, updates the secret manager, lets the application refresh connections, verifies access, and revokes the old credential.

In this example, permissions are bound to a specific workload and resource. If an `orders-api` image is copied to staging, that image does not carry production permissions with it; staging holds only staging identity and policies.

### 12. Common Mistakes

**Putting secrets in source code or images.** Credentials persist in Git history, container layers, caches, and artifact copies. Remove secrets from artifacts, revoke exposed credentials, and adopt runtime provisioning.

**Sharing one credential across multiple services.** If one service is compromised, every system sharing that credential is exposed. Assign distinct identities and secrets per workload, environment, and access scope.

**Granting read access to the entire secret store.** Wildcard permissions inflate blast radius if a token is stolen. Restrict resource scopes and permitted actions.

**Assuming environment variables inherently protect secrets.** Values can appear in dumps, debug logs, or process management tools. Control process-inspection permissions and consider file mounts or SDKs.

**Changing a secret in the store without updating the target system.** The secret manager may hold a new value while the database or API still expects the old credential. Rotation must update both sides and verify connectivity.

**Revoking old credentials too early.** Instances or jobs that have not yet received the new secret may suffer outages. Use a transition window, monitor active versions, and revoke only after verification.

**Missing audit logs.** During an incident, teams cannot tell which principal read a secret or when. Enable auditing, restrict log access, and retain logs per policy.

**Using production secrets in staging or CI.** This expands the number of environments capable of accessing sensitive credentials. Separate secrets and identities by environment; pipelines should hold only the permissions needed for deployment tasks.

### 13. Pre-Release Checklist

Before deploying a workload that requires secrets, confirm:

- [ ] Each workload has a dedicated identity verified by a trusted platform.
- [ ] No long-lived secrets are embedded in source code, images, manifests, or artifacts.
- [ ] Policies restrict principals, actions, resources, and environments under least privilege.
- [ ] Staging and production use separate identities and secrets.
- [ ] Tokens have appropriate audiences and lifetimes; refresh flows are tested.
- [ ] Secrets are transmitted over secure channels and never appear in logs or debug output.
- [ ] File mounts, environment variables, or SDKs are chosen according to risk and platform capabilities.
- [ ] Caches and refreshes have explicit TTLs and handle rotation and revocation.
- [ ] Audit logs capture secret accesses and policy changes.
- [ ] Procedures exist for rotation, revocation, and exposed-secret response.
- [ ] Applications handle transient secret manager errors without bypassing authentication.
- [ ] CI/CD pipelines use dedicated identities and do not read runtime secrets unnecessarily.

### Conclusion

Secure secret provisioning starts with assigning an identity to a workload, authenticating that identity with a secret management system, and enforcing least-privilege policies. Applications receive only the values they need via SDKs, agents, file mounts, or controlled injection mechanisms. Secrets require an explicit lifecycle—planned rotation, timely revocation, and auditing of critical accesses. By separating runtime identities from pipeline credentials and other environments' configurations, teams can deploy a single artifact across environments while keeping secret access strictly within intended boundaries.
