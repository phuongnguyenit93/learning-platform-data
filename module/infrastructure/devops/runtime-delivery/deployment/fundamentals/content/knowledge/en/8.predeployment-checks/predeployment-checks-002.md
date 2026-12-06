# Checking Required Configuration, Secrets, and Access Permissions

Before introducing an application version into a target environment, the deployment team must confirm that the application has the required configuration, secrets, and permissions to start up and serve its intended functionality. A successfully built artifact can still fail if an environment variable is missing, an endpoint reference is wrong, credentials have expired, or it lacks permission to access a database, queue, or object storage. Even worse, misconfiguration can cause an application to connect to the wrong environment, expose internal services, or grant broader permissions than necessary.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, pre-deployment checks serve as a control gate to detect these issues before a rollout affects users. Verification must validate configuration correctness, secret retrieval capability, execution identity, and the workload's effective permissions. Results must be recorded thoroughly enough for traceability without exposing sensitive values.

## 1. Scope of Pre-Deployment Checks

A preflight check should answer four questions:

1. Does the application receive the right configuration for the target environment?
2. Do required secrets exist, remain valid, and can the workload retrieve them securely?
3. Are the deployment identity and runtime identity correct, least-privileged, and able to access required resources?
4. Are connectivity, certificates, network policies, and dependencies ready for the application to operate?

The scope may include:

- Application configuration: endpoints, timeouts, retries, feature flags, queue names, ports, and resource limits.
- Secrets: passwords, tokens, private keys, certificates, and service account credentials.
- Identities: pipeline accounts, workload identities, service accounts, users, and groups.
- Permissions: RBAC, IAM policies, permissions on databases, queues, buckets, registries, and clusters.
- Connectivity: DNS, routes, firewalls, network policies, TLS, and reachability of dependent services.
- Environmental conditions: namespaces, quotas, resource limits, database schemas, and runtime versions.

Not everything can be fully verified before the pipeline runs inside the target environment. Distinguish between static checks in the pipeline and dynamic checks executed under the corresponding identity and network context. A check passing on a CI runner does not automatically prove that a production workload has the same permissions or network path.

## 2. Checking Environment-Specific Configuration

Configuration determines where the application connects and how it behaves. Therefore, configuration checks must verify both the structure and the meaning of each value.

### Validating Structure and Data Types

First, verify that the configuration file or bundle conforms to the schema:

- Required fields exist.
- Data types are correct, such as integers for timeouts and booleans for feature flags.
- Values fall within allowed ranges.
- There are no misspelled keys or unsupported fields.
- Interdependent fields form valid combinations.
- The schema version is compatible with the application version.

Example partial configuration:

~~~yaml
service:
  name: orders-api
  environment: production
  port: 3000
  requestTimeoutMs: 2500
  retry:
    maxAttempts: 3
    initialDelayMs: 200
dependencies:
  database:
    host: orders-db.production.internal
    port: 5432
  queue:
    name: orders-production
~~~

This example illustrates structure only and contains no credentials. A validator can reject the configuration if `requestTimeoutMs` is a string, `maxAttempts` is negative, or the environment name does not match the selected target.

### Verifying Target Environment Fit

Syntactically valid configuration can still point to the wrong environment. The pipeline should cross-check operationally sensitive fields against target metadata:

- The environment in configuration must match the deployment environment.
- Database, queue, and storage endpoints must belong to the intended environment.
- Production feature flags must comply with approval policies.
- Namespace, tenant, account, or project names must match the target.
- Debug settings or administrative endpoints must not be enabled outside permitted environments.
- Timeouts, retries, and resource limits must stay within environment thresholds.

Do not rely solely on comparing environment name strings. You may need to verify that hostnames belong to allowed domains, account IDs, cluster identities, or platform-verified metadata.

### Verifying Source and Revision

The pipeline should use a specific configuration revision, such as a commit SHA or config bundle version. Branch names like `main` or aliases like `latest` can change and are not sufficient to reproduce a deployment accurately.

A release record should link:

- Artifact digest or checksum.
- Config repository and revision.
- Target environment.
- Configuration schema version.
- Pipeline run and approval ID.
- Pre-deployment check results.

If configuration contains secrets, store only safe references and version IDs. Never write the full rendered configuration into logs or debug artifacts without stripping sensitive fields.

## 3. Checking Secrets and Secret Delivery

Secrets are values that can grant access or expose data if leaked. Preflight checks must verify that the application can retrieve the right secrets without passing secret values through insecure channels.

### Verifying Secret References

For each required secret, check:

- Does the reference exist in the secret manager or approved system?
- Does the secret belong to the right environment, tenant, and workload?
- Does the requested version exist and is it in an allowed state?
- Does the workload identity have permission to read that specific secret?
- Does the secret have an expiration or rotation policy to account for?
- Are the secret's format and type suitable for the application?

If the application uses an alias such as `current` or `active`, the pipeline should resolve the actual version at release time and record the version ID if policy allows. Storing only an alias makes investigation difficult after the alias is moved to another version.

### Delivering Secrets at Runtime

Common secret delivery patterns:

- The workload accesses the secret manager directly using workload identity.
- An agent or sidecar fetches secrets and provides them through protected files.
- An external secret controller syncs secrets from a dedicated system into the orchestration platform.
- The platform provides secrets through a controlled built-in mechanism.

Prefer mechanisms that avoid storing long-lived secrets in source code, images, public manifests, or shared pipeline variables. If secrets are provided via environment variables, recognize that they may appear in process dumps, debug tools, or logs if the application dumps the entire environment. File mounts or secret-access APIs may be more appropriate depending on the runtime and security model.

### Never Verify by Printing Values

Preflight only needs to know whether a secret can be accessed and used properly. There is no need to print passwords, tokens, or private keys to prove it.

Safe metadata can be logged:

~~~text
secret_reference=production/orders-api/database
secret_version=42
access_check=passed
credential_validation=passed
~~~

Never log:

~~~text
DATABASE_PASSWORD=...
ACCESS_TOKEN=...
PRIVATE_KEY=...
~~~

The final lines represent the kinds of data that must be excluded from logs. If an authentication check fails, log the error code, target service, correlation ID, and controlled reference name; never log request headers or response bodies containing credentials.

### Rotation and Expiration

Secrets can expire, be revoked, or rotate while the application is running. Preflight should verify that the referenced version is still valid and has enough remaining lifetime for the deployment process. If a rotation is underway, determine whether the workload can switch over safely.

Do not automatically revoke the old version immediately after creating a new version. First confirm that replicas have loaded the new version and existing connections using the old credential have been handled as planned.

## 4. Checking Identities and Access Permissions

Two identities typically appear in a deployment:

- **Deployment identity:** the identity of the pipeline or person performing resource updates in the target environment.
- **Runtime identity:** the identity the application uses while running to access databases, queues, storage, APIs, or other services.

These two identities serve different purposes and should not share an administrative credential.

### Deployment Identity

Before deploying, verify:

- The pipeline authenticates as the right account or service principal.
- Credentials or tokens are issued from a trusted source and remain valid.
- Permissions include only the operations needed on the selected target.
- The pipeline does not hold broader permissions than necessary in other environments.
- Production operations satisfy approval conditions and policies.
- Deployment activity is recorded in audit logs.

Short-lived credentials, federation, or workload identity generally carry lower risk than long-lived static credentials. If static credentials are needed, there must be clear procedures for storage, rotation, revocation, and auditing.

### Runtime Identity

The application needs its own identity to access resources. For example, the orders API may be permitted to read and write to the orders database and send messages to the orders queue, without needing cluster admin privileges or read access to the payment service's secrets.

Sample permissions table:

| Component | Required permissions | Permissions that should not be granted by default |
| --- | --- | --- |
| Deploy pipeline | Update designated workload, read rollout status | Administer entire cloud account or read all secrets |
| Orders API | Connect to orders database, send/receive messages per functionality | Administer cluster, read other services' credentials |
| Migration job | Execute approved schema migrations | Unlimited database admin privileges after migration completes |
| Monitoring agent | Read metrics and status needed for monitoring | Write business data or read application secrets |

### Principle of Least Privilege

Least privilege means each identity is granted only the permissions required for its specific task. When designing permissions:

1. Identify the resources and actions genuinely needed.
2. Scope access by environment, namespace, project, or resource.
3. Separate read, write, delete, and administrative permissions whenever possible.
4. Use reusable, reviewable roles or policies.
5. Remove temporary permissions after the task finishes.
6. Check effective permissions, not just the policy files that were written.

Permissions in a policy can be affected by multiple layers: IAM, RBAC, resource policies, network policies, database grants, and target service settings. Inspecting a single role in isolation does not necessarily reveal the final effective permissions.

## 5. Checking Connectivity and Transport Security

An application can have the right configuration and permissions and still fail to connect due to DNS, routes, firewalls, network policies, or TLS.

Preflight should check:

- DNS resolves hostnames to the expected addresses.
- Routes and firewalls allow connections from the right workload or subnet.
- Network policies allow required traffic flows and block unnecessary ones.
- Service ports are correct and listeners are active.
- TLS certificates are valid, match the hostname, and have a trusted chain.
- The application verifies the server and checks certificates per policy.
- Proxies, service meshes, or egress gateways have compatible configuration.

A successful TCP check only proves a connection can be opened to the port; it does not prove credentials are valid or business logic works. Similarly, a successful TLS handshake does not prove the application has permission to perform database operations. Layer checks from network, TLS, and authentication through authorization and business operations.

Do not bypass certificate verification by disabling TLS checks in production just to make preflight pass. If a certificate fails, fix the hostname, trust chain, expiration, or certificate issuance process.

## 6. Checking Permissions by Resource Type

Each dependent service has its own permission model. Examples:

| Resource | Check to perform |
| --- | --- |
| Container registry | Node or runtime has permission to pull the exact repository and digest |
| Database | User has permission to connect and operate on the required schema/tables |
| Message queue | Workload has permission to publish or consume on the right queue/topic |
| Object storage | Role can read/write only the required bucket and prefix |
| Cloud API | Service identity has the required actions on the specific resource |
| Kubernetes API | Service account has the required verbs and resource scope |
| Secret manager | Workload can read only the designated secret and version |
| External API | Credential is valid, and quota and scope meet functional needs |

Check permissions using an identity equivalent to the execution identity. An administrator running a test command successfully does not prove the application's service account has the same permissions.

## 7. Automating Preflight in CI/CD

Preflight should be a repeatable set of steps that return clear results. It can be organized into layers:

1. **Static validation:** check schema, data types, required values, and configuration policies.
2. **Target validation:** cross-check environment, account, region, cluster, namespace, and workload.
3. **Artifact validation:** verify digest/checksum, registry access, signatures, and scan status.
4. **Secret validation:** check references, versions, read permissions, and validity status without outputting values.
5. **Identity validation:** verify pipeline identity and runtime identity.
6. **Permission validation:** check effective permissions on required resources.
7. **Connectivity validation:** check DNS, network, TLS, and authentication to dependencies.
8. **Policy gate:** aggregate results and decide whether rollout is allowed.

Flow diagram:

~~~mermaid
flowchart TD
    A["Release manifest"] --> B["Validate config schema"]
    B --> C["Validate target"]
    C --> D["Verify artifact"]
    D --> E["Resolve secret references"]
    E --> F["Check deployment and runtime identity"]
    F --> G["Check effective permissions"]
    G --> H["Check DNS, network and TLS"]
    H --> I{"All required checks pass?"}
    I -- "No" --> J["Block rollout and report safe diagnostics"]
    I -- "Yes" --> K["Allow deployment"]
    K --> L["Post-deployment verification"]
~~~

### Structured Check Results

Each step should return a status and non-sensitive diagnostic information. Example:

~~~yaml
preflight:
  configSchema: passed
  targetEnvironment: passed
  artifactDigest: passed
  secretReferences: passed
  deploymentIdentity: passed
  runtimePermissions: passed
  databaseConnectivity: passed
  tlsValidation: passed
  overall: passed
~~~

If a step fails, the pipeline should stop before rollout and indicate the component, error code, failing check, and remediation direction. Do not return secret values, tokens, or full configuration dumps just to help operators debug.

### Fail Closed for Critical Conditions

For critical security checks, if something cannot be verified, do not treat it as passing. For example, if the secret manager does not respond, the pipeline cannot confirm secret availability; if the policy engine cannot evaluate production permissions, the rollout should be blocked per policy.

Non-essential checks may be allowed to proceed in warning mode if defined by organizational policy. However, exceptions must have scope, an approver, an expiration, and an audit trail. There should not be a global bypass flag that disables all preflight checks.

## 8. Distinguishing Pre-Deployment Checks from Post-Deployment Checks

Preflight verifies prerequisites before changing the environment. Post-deployment verification confirms the application actually works properly after the change.

| Aspect | Pre-deployment | Post-deployment |
| --- | --- | --- |
| Configuration | Schema, revision, target mapping, and policy | Application loaded the expected revision |
| Secrets | References, versions, read permissions, and expiration | Workload authenticates successfully with expected credentials |
| Permissions | Policy and expected effective permissions | Actual operations are permitted and properly scoped |
| Connectivity | DNS, routes, firewalls, TLS, and reachability | Real transactions or smoke tests through dependencies |
| Runtime | Runtime version and available resources | Processes are ready with no abnormal restarts |
| Rollout | Stop conditions, capacity, and defined strategy | New replicas are healthy; errors and latency are within thresholds |

A passing preflight is not an absolute guarantee. Secret status, permissions, network, or dependencies can change between check time and when the application starts running. Therefore, post-deployment verification and continuous monitoring remain necessary.

## 9. Example: Pre-Deployment Check for Orders API

A team is preparing to deploy a new version of the orders API to production. The artifact has been built and tested in staging. Before rollout, the pipeline performs these checks:

**Configuration:** the pipeline confirms the config revision is approved, the environment is production, the database endpoint belongs to the production domain, the queue is `orders-production`, and timeouts are within limits.

**Secrets:** the pipeline verifies that references for the database credential and payment token exist, their versions are permitted, and the workload identity has permission to read those exact two secrets. Secret values are never logged.

**Deployment identity:** the pipeline uses a short-lived identity with permission to update the `orders-api` workload in the `orders` namespace. It does not have permission to read all secrets or administer the cluster.

**Runtime identity:** the orders API service account has permission to connect to the orders database and send messages to the required queue. It does not have permission to access the payment secret if the payment token is managed by a separate component.

**Connectivity:** checks DNS, network policies, and TLS to the database and queue. Verifies authentication with a non-destructive operation suited to the service.

**Policy gate:** the pipeline allows rollout only when all mandatory conditions pass. If config points to the staging database, a secret version is missing, or the deployment identity lacks permission, the pipeline stops and reports a structured error.

After rollout, the system verifies new replicas are ready, database connectivity succeeds, a test order creation flow works, and error/latency metrics stay within thresholds. Preflight and post-deployment results are linked under the same release ID.

## 10. Common Mistakes

**Checking only config syntax:** a valid schema does not prove endpoints, permissions, or secrets match the environment. Semantic and integration checks are also needed.

**Printing secrets to prove they were loaded:** this creates extra sensitive copies in logs and log collectors. Record only references, version IDs, and verification results.

**Using administrator credentials to run preflight:** results do not reflect the real permissions of the pipeline or workload. Use an identity equivalent to the executing identity.

**Granting broad permissions to avoid permission errors:** overly broad permissions increase blast radius. Identify specific actions and resources, then grant least privilege.

**Checking only declared permissions:** policies can be restricted or expanded by other IAM, RBAC, and resource policy layers. Check effective permissions.

**Assuming a check from a CI runner proves workload connectivity:** the runner and workload may sit in different subnets, identities, or network contexts. Check from the appropriate context.

**Disabling TLS verification to pass preflight:** this hides trust errors and creates man-in-the-middle risk. Fix the certificate or trust chain instead of skipping verification.

**Allowing rollout when the checking system is unresponsive:** for mandatory security conditions, unverifiable must be treated as failed.

## 11. Pre-Rollout Checklist

- [ ] Config revision matches the target environment, schema is valid, and values are within limits.
- [ ] Endpoints, queues, buckets, namespaces, and feature flags match the selected target.
- [ ] No secret values appear in source, manifests, build artifacts, or logs.
- [ ] Secret references exist, versions are valid, and the workload can retrieve them with proper permissions.
- [ ] Deployment identity is approved and follows least privilege.
- [ ] Runtime identity is configured separately and accesses only required resources.
- [ ] Effective permissions on databases, queues, storage, registries, and APIs have been verified.
- [ ] DNS, routes, firewalls, network policies, and TLS meet requirements.
- [ ] Resource quotas, runtime, architecture, and dependencies are compatible.
- [ ] Approval conditions and policy gates have passed.
- [ ] Preflight results are recorded using non-sensitive metadata.
- [ ] Post-rollout verification and stop/recovery plans are in place if checks fail.

## Conclusion

Checking configuration, secrets, and access permissions before deployment helps catch errors early that could prevent an application from starting, connect it to the wrong environment, or grant excessive access. An effective preflight verifies config revisions, secret references, deployment identity, runtime identity, effective permissions, and connectivity paths. Results must be recorded using safe metadata, while secret values remain protected inside dedicated mechanisms. When required checks are automated as policy gates and followed by post-rollout verification, deployment teams can release with much better-controlled risk.
