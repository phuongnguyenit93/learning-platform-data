# Provisioning Secrets via Managed Mechanisms and Restricting Read Access

Before promoting a service to production, teams must prove the application can receive the exact secrets it needs, at the right time, and strictly within authorized bounds. Secrets typically include database passwords, API keys, tokens, private keys, certificates, provider credentials, or encryption keys. Storing them in source code, images, logs, or shared config files means a minor release mistake can expose access broadly.

Operational Readiness Review (ORR) must examine how secrets are created, stored, provisioned, used, rotated, revoked, and audited. Deploying a secret manager alone does not prove readiness: workloads must also authenticate their identity, hold least-privilege permissions, retrieve secrets under normal operating conditions, handle temporary provisioning outages safely, and support replacement procedures when compromised or expired.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this topic focuses on provisioning secrets via managed mechanisms and restricting read permissions. The goal is for operations teams to answer: which secrets are needed, where they are stored, which workloads may read them, how permissions are granted, how secrets reach the application, who tracks lifecycles, and whether access can be revoked during an incident.

## 1. Distinguishing standard configuration and secrets

**Configuration** describes how an application behaves in an environment: hostnames, ports, feature flags, timeouts, queue names, log levels, or connection limits. **Secrets** are data that, if disclosed, could allow unauthorized access, identity impersonation, data decryption, or performing actions on behalf of a system or user.

Examples:

| Value | Common classification | Rationale |
|---|---|---|
| Database service name | Configuration | May require protection as infrastructure info, but does not itself grant access |
| Database port | Configuration | Describes the connection endpoint, not authentication data |
| Database password | Secret | Can grant read or write access to data |
| Provider API key | Secret | Can allow calling services under the organization's identity |
| JWT signing private key | Secret | Can allow minting trusted tokens |
| Public certificate | Usually non-secret | Used to advertise identity or verify signatures |
| Certificate private key | Secret | Can impersonate endpoints or decrypt depending on key type |
| Non-sensitive feature flag | Configuration | Controls application behavior |
| Short-lived access token | Secret | Grants permissions for a bounded time window |

Not every value called "config" is safe to share. URLs can contain user/password credentials, connection strings can embed credentials, and config files can mix ordinary settings with secrets. Classify based on exposure impact, not merely field names or file formats.

A useful principle is separating configuration from secrets in storage and authorization. Configuration can be managed in configuration systems or release artifacts; secrets belong in controlled secret stores with dedicated audits and lifecycles.

## 2. Lifecycle of a secret

Secrets must be managed from creation until they are no longer used. A typical lifecycle includes:

1. **Create or onboard:** generate credentials or receive them from a provider through an approved process.
2. **Register and store:** place the secret in a secret manager or managed store with an owner, purpose, environment, and lifecycle policy.
3. **Grant access:** specify which workload or role may read only the required secret.
4. **Provision:** the workload authenticates its identity and receives the secret via API, file mount, agent, or another integration.
5. **Use:** the application retains the secret only within required scope and duration, avoiding logging or insecure transmission.
6. **Rotate:** create a new version, transition applications to the new version, and verify operation.
7. **Revoke or expire:** disable old credentials, remove unneeded permissions, and confirm no consumers remain.
8. **Audit:** log who or which workload accessed metadata, versions, and administrative actions; never log secret values into audit logs.

Every critical secret needs an owner responsible for purpose, access permissions, rotation schedule, and incident handling. An unowned secret or unknown consumer list is a readiness gap.

## 3. Using a secret manager or managed secret store

A secret manager is a service dedicated to storing and provisioning secrets. Depending on the platform, it may provide encryption at rest and in transit, identity authentication, resource-level authorization, secret versioning, audit logs, rotation integrations, and dynamic credential issuance.

A reference architecture:

~~~mermaid
flowchart TD
    A["Administrator / credential provisioning workflow"] --> B["Secret manager"]
    B --> C["Secret version and policy"]
    W["Production workload"] --> I["Workload identity"]
    I --> P["IAM / access policy"]
    P -->|Permit exact secret| B
    B -->|TLS, authorized version| W
    W --> R["Application uses credential"]
    B --> L["Audit log: identity, action, timestamp"]
    P --> L
    O["Operations / Security team"] --> L
    O -->|Rotation / revoke| B
~~~

When choosing or configuring a secret manager, verify:

- Is the service organization-approved with an operational owner?
- How are secrets encrypted at rest and in transit? Who manages the encryption keys?
- Which mechanism authenticates workload identities?
- Are policies scoped down to individual secrets, versions, environments, and actions?
- Are audit logs captured for read, write, delete, policy change, and rotation operations?
- Are versioning, controlled rollback, and revocation supported?
- What are the quotas, rate limits, availability targets, and fallback plans if the secret manager is disrupted?
- Do alerts exist for anomalous access, expiring secrets, and failed rotations?

Do not assume a service labeled "managed" automatically satisfies all requirements. Teams must still verify IAM configurations, key policies, network paths, backups/replication, retention, and support responsibilities.

## 4. Authenticating workloads via identity, avoiding shared credentials

Applications must prove which workload they are before reading secrets. The preferred approach is platform-managed workload identity, such as workload identity, service accounts, managed identities, or equivalent federation mechanisms.

### How workload identity works

1. The platform binds a clearly scoped identity to a workload or service account.
2. The workload obtains a short-lived token or identity proof from the platform's trust mechanism.
3. The workload uses that identity to authenticate with the secret manager.
4. The secret manager checks policies and returns only permitted secrets.
5. Identity tokens expire or renew per policy; permissions can be revoked at the IAM layer.

This avoids embedding a long-lived bootstrap credential inside an image or config just to fetch other credentials. If the platform does not yet support workload identity, establish a controlled bootstrap mechanism with an owner, restricted permissions, rotation schedule, and migration plan toward managed identities.

### Dedicated identity per workload

Do not use one service account with permission to read all secrets across all services. Separate identities by application, environment, and operational role. Examples:

| Workload identity | Appropriate read permissions | Permissions it should not hold by default |
|---|---|---|
| Order API production | Order database connection secret and API signing keys | Payment worker secrets, staging secrets, or backup admin keys |
| Payment worker production | Payment provider credentials and related database secrets | Order API secrets unless explicitly required |
| Order API staging | Staging-specific secrets | Production credentials |
| CI deployment identity | Permission to deploy workloads or reference secrets per release workflow | Permission to read all runtime secrets |
| On-call operations staff | Permission to inspect metadata or run approved procedures | Permission to view secret values unless required by the task |

Separate production from non-production. Never reuse production secrets in test environments, personal workstations, or standard test pipelines.

## 5. Applying least privilege for read operations

Least privilege means each identity holds only the permissions needed to do its job, within the right scope and duration. For secret managers, constrain access along at least these dimensions:

- **Principal:** which workload, service account, role, or user may access.
- **Resource:** specific secret or functionally grouped secrets, never the entire store.
- **Action:** read value, view metadata, create version, update policy, delete, or rotate.
- **Environment:** production, staging, development, and individual tenants if applicable.
- **Version:** current version or a specified version.
- **Time:** ongoing necessary access or temporary access tied to a ticket/approval.
- **Network/context:** access origin, workload boundary, or additional authentication conditions if supported by the platform.

Separate secret read permissions from secret administration permissions. An application may need to read a database credential without needing to create, delete, or alter policies on that secret. An on-call team may need to view rotation status without reading private key material.

### Example least-privilege policy

Conceptual example:

~~~text
Principal: workload/order-api-production
Resource:  secret/prod/order/database
Actions:   read-current-version
Condition: approved production workload identity

Deny by default:
  - list all secret values
  - read secret/prod/payment/*
  - read secret/staging/*
  - create or delete secrets
  - change access policies
~~~

This is an illustrative policy description, not syntax for a specific provider. When implementing, use the platform's official policy language and verify allow/deny evaluation order, inheritance, wildcards, group memberships, and conditions.

### Testing effective permissions

Do not just read policies on paper. Verify that:

- Workloads can read the exact secrets they require.
- Workloads cannot read secrets belonging to other services or environments.
- Workloads cannot edit policies or delete secrets unless authorized for that role.
- CI identities do not automatically inherit broader runtime permissions.
- Users removed from authorized groups lose access within expected timeframes.
- Permissions inherited from projects, folders, namespaces, or groups do not inadvertently widen scope.

Test both allowed and denied cases. Denial events must be logged sufficiently for investigation without exposing secrets.

## 6. Provisioning secrets to applications

There are multiple ways to deliver secrets from a secret manager to workloads. Choose based on platform, runtime language, reload needs, sensitivity, and operational capabilities.

### 6.1. Fetching secrets via API at startup or on demand

The application authenticates using workload identity, calls the secret manager, and retrieves authorized values. Fetching can occur at startup or on demand.

Advantages:

- No need to write secrets into images.
- The application controls versions, in-memory caching, and error handling.
- Can re-fetch secrets upon rotation if the application supports refresh.

Points to watch:

- The application needs libraries and logic for authentication, retries, timeouts, caching, and refresh.
- The secret manager becomes a startup or runtime dependency.
- Fetching on every request increases latency and load; caching with an appropriate TTL is usually needed.
- Never log responses or exceptions containing secret values.

### 6.2. Mounting secrets as files via managed mechanisms

An agent or CSI driver authenticates the workload and mounts secrets as files inside the container or pod filesystem.

Advantages:

- Applications read files through standard interfaces.
- File mounts can be restricted to only the containers that need them.
- Some mechanisms support updating files upon secret rotation.

Points to watch:

- Check permissions, ownership, modes, mount paths, and readability from other containers.
- Never mount into publicly served directories or package into artifacts.
- Does the application watch file changes and reload safely?
- Understand whether file updates are atomic and how the application handles old files.
- Verify files no longer persist after the pod or workload is deleted per platform expectations.

### 6.3. Injecting as environment variables

Some platforms can inject secrets into container environments at launch.

Advantages are ease of reading and zero secret-manager integration logic in the app. However, environment variables may surface in process inspections, crash dumps, diagnostic bundles, debug configs, or admin tools depending on the platform. Values typically do not update automatically inside running processes upon rotation.

If using environment variables:

- Inject only into containers that genuinely need them.
- Restrict permissions for viewing process configurations and debugging.
- Never print full environments into logs or startup diagnostics.
- Have a safe restart/redeploy plan when secrets change.
- Verify pipelines, manifests, and observability tools do not persist values.

Never place secrets into build arguments or image layers. Build-time values can remain in layer history, build caches, or image metadata.

### 6.4. Agent or sidecar

An agent running alongside the application handles authentication, secret retrieval, refreshing, and writing files into a shared volume. This minimizes integration logic inside the application, while adding another component to operate.

Determine whether the agent uses its own identity or the pod's identity, whether secrets are shared across volumes with other containers, how the agent updates files, failure behavior, and which metrics indicate provisioning failures.

### Comparison of provisioning methods

| Method | Advantages | Operational/risk points to control |
|---|---|---|
| API fetch | Proactive, flexible versioning and refresh | Auth/retry logic; runtime dependency; risk of logging responses |
| File mount/CSI | File interface, separates secrets from images | File permissions, mount scope, reload, and atomic updates |
| Environment variable | Easy integration with legacy apps | Hard to hot-rotate; may leak via process/debug; requires restart |
| Agent/sidecar | Decouples provisioning logic from app | Extra component, volumes, identity, and failure modes |

No single method fits every application. Pick one meeting security and update requirements, then verify how the application actually uses the secret.

## 7. Example of a safer Kubernetes configuration

A Kubernetes `Secret` is an object holding sensitive data, but storing values in a Kubernetes Secret does not automatically secure them. Base64-encoded data is not encrypted. You must configure encryption at rest for the cluster datastore, least-privilege RBAC, backup protection, auditing, and restricted Secret read access within namespaces.

One pattern uses workload identity alongside an external secret provider or CSI driver so workloads read secrets from a managed store. The manifest below illustrates structure using placeholder references; it contains no secret values:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: production
  annotations:
    identity.example.org/role: order-api-production
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api
      containers:
        - name: app
          image: registry.example.org/order-api:VERSION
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

Domains, annotations, drivers, and resources above are illustrative only. Actual configurations depend on cloud providers, identity plugins, and CSI driver versions. Verify:

- The service account is bound only to the intended workload.
- Trust relationships map to the exact cluster, namespace, and service account.
- The secret provider class references only Order API production secrets.
- The pod mounts the volume only into containers that need it.
- Files are mounted read-only with permissions matching the application's runtime user.
- RBAC does not let workloads read all Kubernetes Secrets in the namespace.
- Nodes, kubelets, control plane, backups, and audits enforce proper access controls.
- Secret update mechanisms work with the chosen driver; the application reloads or restarts in a controlled manner.

If syncing Kubernetes Secrets from an external store, understand that data may be persisted in etcd and present in cluster backups. An external secret manager does not eliminate the need to protect copies inside the cluster.

## 8. Keeping secrets out of source code, images, and pipelines

A secret can leak in many places outside the secret manager:

- Source files, default config files, test fixtures, or samples.
- Git history, pull requests, patches, issues, or CI logs.
- Dockerfiles, build arguments, image layers, image metadata, or build caches.
- Helm values, manifests, Terraform plans/state, or rendered files.
- Environment variables printed during debugging.
- Application logs, exceptions, trace attributes, metric labels, or crash dumps.
- Artifacts, backups, snapshots, or diagnostic bundles.
- Developer machines, shell history, clipboards, or temporary files.

Release workflows should use secret references or workload identities to obtain values at runtime. Pipelines typically need permission only to deploy workloads and reference configurations, not to read all production secrets.

### Controls in CI/CD

- Run secret scanning on repositories and commit history per tool capabilities.
- Block or warn when credentials appear in diffs, artifacts, and logs.
- Use short-lived pipeline identities scoped by repository, branch, environment, or deployment target.
- Avoid passing secrets via command-line arguments if they could surface in process lists or logs.
- Do not enable debug outputs that might print sensitive variables.
- Restrict artifact download and build cache access permissions.
- Separate deployment approval permissions from runtime secret read permissions.
- Establish procedures when secrets are accidentally committed: revoke/rotate first, then remediate history and copies per policy.

Secret scanning helps catch known credential patterns, but does not replace secure provisioning design. Valid tokens may evade scanner patterns, and an exposed secret must be revoked even after deletion from the latest commit.

## 9. Rotation: replacing secrets without disruption

Rotation replaces a secret or credential with a new version on a schedule or upon a security event. Rotation must be designed alongside the application and target system. Simply updating the value in the secret manager does not mean the application is using the new value.

### Controlled rotation workflow

1. Identify owner, consumers, copy locations, and credential-accepting systems.
2. Generate the new credential or new secret version via the target system's mechanism.
3. Grant workloads read permission to the new version; enable a controlled transition window if possible.
4. Update the secret manager and trigger refresh signals or redeploy workloads.
5. Verify the application connects, signs, or authenticates successfully using the new credential.
6. Monitor authentication errors, failed requests, and consumers still using the old credential.
7. Revoke the old credential after confirming no legitimate consumers remain.
8. Record results, timestamps, owner, and exceptions.

For systems supporting two simultaneous credentials, use an overlap workflow: activate the new credential first, migrate applications, then revoke the old credential. If the system permits only one credential, coordinate update timing and maintain an explicit recovery plan.

### Automatic and manual rotation

Automatic rotation reduces reliance on human intervention, yet still requires compatibility checks, retries, partial-failure handling, and consumer notifications. Manual rotation may be necessary for third-party providers or legacy systems, but must have a schedule, ticket, approver, executor, and completion evidence.

For signing or encryption private keys, rotation may require publishing the new public key, accepting both old and new keys during a transition period, updating key identifiers, and verifying previously signed data. Do not revoke an old key while valid data or tokens still rely on it for verification, unless incident response mandates emergency revocation.

## 10. Revocation, expiration, and handling compromised secrets

When a credential is exposed, immediate revocation may be needed rather than waiting for scheduled rotation. Response procedures should define:

- Who is authorized to disable or revoke credentials in an emergency?
- How long does the target system take to enforce revocation?
- Can audit logs identify which workloads, users, or IPs read the secret?
- Are any consumers still using the old credential and needing transition?
- Do related credentials, sessions, tokens, certificates, or derived keys also need replacement?
- How to verify the old credential is no longer accepted?
- Are access log investigations, executed action reviews, and data impact assessments needed?

Revoking secret read permissions in IAM and revoking the credential itself at the target system are two distinct actions. If an application already fetched the secret and holds it in memory, removing read permission alone does not invalidate the credential. Disable the credential at the authentication target while restarting or refreshing workloads as appropriate.

For expiring secrets, alerts must fire early enough for owners to rotate. Track expiration dates for secrets, certificates, and credentials at target systems alike; their expiration timelines may differ.

## 11. Handling secret manager or provisioning unavailability

The secret manager is a critical dependency. Teams must decide how applications behave when secrets cannot be fetched or refreshed.

### At startup

If a mandatory secret cannot be retrieved, the application should generally fail startup or remain unready rather than running with default credentials or empty configs. Logs must indicate the logical secret name, error type, and correlation ID, without printing values or tokens.

Include retries with backoff and jitter, timeouts, startup time limits, alerts, and investigation guides. Prevent multiple replicas from crash-looping and hammering the secret manager at high rates simultaneously.

### While running

If the application already holds a valid secret in memory and the secret manager experiences a brief outage, it may continue using the current value for a policy-permitted period. Define:

- How long can the current secret remain in use?
- Is the application permitted to continue when unable to refresh?
- Is there risk that the credential has been revoked or compromised?
- Can transient secret manager errors be distinguished from authentication rejections at the target system?
- Once the safe duration expires, will the application stop accepting requests, enter degraded mode, or shut down?

Do not blindly rely on stale secrets. If signs indicate secret compromise, prioritize revoking and blocking the old credential per incident procedures.

### When the target system rejects credentials

Do not loop indefinitely with the same credential. Log the authentication failure, check the active secret version, rotation timing, clock synchronization, workload permissions, and credential status at the target system. Route alerts to both the secret owner and target service owner.

## 12. Auditing, monitoring, and detecting anomalous access

Secret managers must provide audit logs for critical operations. Logs should capture:

- Workload or user identity performing the operation.
- Accessed secret resource or logical identifier.
- Action: read, write, version, policy change, delete, rotate, or revoke.
- Timestamp, access origin, and allow/deny result.
- Request ID or correlation ID linking to operational activity.

Audit logs must not contain secret values, full tokens, or sensitive payloads. Restrict log edit/delete permissions, define retention, and ensure investigators can retrieve logs when needed.

### Signals to monitor

| Signal | Meaning | Possible required action |
|---|---|---|
| Spike in secret read denials | Misconfigured policy, wrong workload identity, or unauthorized access attempt | Check principal, resource, deployment, and policy |
| Workload reads unexpected secret | Overly broad permissions or anomalous behavior | Verify owner, tighten permissions, and investigate |
| Sudden surge in secret reads | Refresh loop, retry storm, or anomalous access | Inspect clients, agents, and request sources |
| Failed rotation | New credential not created or consumers not switched | Trigger rotation runbook and monitor old credential |
| Expiring secret/certificate | Risk of authentication disruption | Notify owner and initiate rotation |
| Rising secret manager latency/errors | Workloads may fail to start or refresh | Check dependencies, quotas, network, and fallback options |
| Unscheduled policy change | May widen permissions or break legitimate access | Verify change record and actor |

Application metrics and logs should use logical secret names or version IDs if needed, never attaching secret values to labels. Avoid creating high-cardinality metrics from individual tokens or credentials.

## 13. Example: provisioning database credentials for Order API

Suppose Order API runs multiple replicas in production and connects to PostgreSQL. The database password resides in a secret manager; each pod has its own service account linked to workload identity.

Workflow:

1. Pod starts with Order API's service account.
2. Platform issues a short-lived identity token for the workload.
3. Secret provider validates the token and checks policies for the production database secret.
4. Only the required secret is mounted read-only into the Order API container.
5. Application reads the credential when initializing its connection pool; credential is never logged.
6. Dashboards monitor mount errors, database authentication errors, expiration times, and rotation status.
7. During rotation, the system creates a new credential, updates the secret version, refreshes pods or reloads configuration per design, verifies connectivity, and then revokes the old credential.

ORR checks:

- Staging pods cannot read production secrets.
- Payment worker cannot read Order API secrets without an approved request.
- Service account lacks permissions to list or read all secrets in the namespace.
- Sidecar/auxiliary containers do not mount the credential volume.
- If the secret manager is unreachable at startup, pods stay unready and fire clear alerts.
- If the secret manager is disrupted post-startup, existing credential usage follows defined policy.
- Rotation is tested in an appropriate environment, proving the application uses the new version.
- When the old credential is revoked, new connections using it fail; legitimate consumers have migrated.
- Audit logs record the workload reading the right secret without storing credential values.

Adapt this example to actual database authentication mechanisms. If using IAM database authentication or short-lived credentials, the application may fetch tokens periodically rather than mounting static passwords. In that case, verify token lifetimes, connection pool refreshes, and existing connection behavior.

## 14. Evidence required in the ORR package

Configuration and secrets sections should retain the following evidence:

| Record | Content to demonstrate |
|---|---|
| Secret inventory | Logical name, purpose, environment, owner, consumers, secret type, and expiration date |
| Secret manager design | Managed service, region, encryption, availability, and operational accountability |
| Workload identity map | Workloads, service accounts/principals, trust relationships, and identity scopes |
| Access policy | Principals, resources, actions, conditions, environments, and approvers |
| Delivery mechanism | API, file mount, CSI, agent, or env injection; where the app reads the secret |
| Runtime handling | Cache/refresh, permissions, reload, timeouts, and dependency failure behavior |
| Rotation procedure | Schedule, transition steps, overlap, verification, and old credential revocation |
| Revocation/incident runbook | Authorized revokers, blast radius, investigation, and recovery |
| Audit evidence | Allow/deny logs, policy changes, secret reads, and retention |
| CI/CD controls | Secret scanning, pipeline identities, artifact protection, and reference passing |
| Test evidence | Positive/negative access tests, rotation tests, expiry, and secret manager outage drills |
| Ownership | Secret owners, application owners, platform/security teams, and escalation paths |

Never include secret values in ORR packages, tickets, or screenshots. Evidence must show policies, resource IDs, version IDs, test results, and sign-offs; secret values are not evidence to store.

## 15. Readiness checklist

| Question | Acceptable condition |
|---|---|
| Are critical secrets inventoried and assigned owners? | Inventory, purpose, consumers, and lifecycle exist |
| Are secrets stored in a managed store? | Encryption, access controls, auditing, and clear accountability exist |
| Do workloads authenticate with proper identities? | Dedicated identities or controlled bootstraps with expiry and owners exist |
| Does read access follow least privilege? | Read restricted to exact secrets, actions, versions, and environments |
| Are admin permissions separated from runtime permissions? | Workloads cannot alter policies or delete secrets themselves |
| Is the provisioning method controlled? | File/API/env/agent permissions, reload, and failure behavior are clear |
| Are secrets prevented from leaking via source, images, pipelines, or logs? | Secret scanning and artifact/diagnostic controls are active |
| Can rotation occur without downtime? | Procedures, testing, overlap, or restart plans exist |
| Can old credentials be revoked? | Owners, revocation authority, and verification evidence exist |
| Is secret manager outage behavior safe? | Timeouts, retries, cache policies, alerts, and runbooks exist |
| Are auditing and alerting sufficient? | Allow/deny logs, policy changes, expiry, and anomalous access alerts exist |
| Can on-call staff handle incidents? | Appropriate permissions, guides, and escalation paths exist |

If a production secret lacks an owner, workloads share overly broad credentials, secrets can print to logs, or exposed secrets cannot be revoked, that is a readiness gap requiring resolution or formal risk acceptance with clear mitigations and deadlines.

## 16. Common mistakes

**Committing secrets to a repository and deleting them in a later commit.** Values may remain in Git history, forks, clones, or artifacts. Revoke/rotate credentials and handle copies per procedure.

**Granting all workloads read access to all secrets.** A flaw in one app can expose credentials for many services. Separate identities and policies by workload, environment, and resource.

**Using one long-lived credential to bootstrap all workloads.** That root credential becomes a major single point of risk. Prefer workload identity or short-lived credentials; if unavailable yet, constrain permissions and lifetimes of bootstrap credentials.

**Treating Base64 as encryption.** Kubernetes Secrets and Base64-encoded files contain recoverable data. Enforce encryption at rest, RBAC, auditing, and backup protection.

**Putting secrets in images or build arguments.** Values can persist in layers, caches, or metadata. Fetch secrets at runtime via managed identities.

**Assuming updating the secret manager automatically updates applications.** Environment variables typically stay static in running processes; file mounts or agents also depend on refresh and reload mechanics. Verify consumers adopted the new version.

**Revoking IAM permissions while forgetting the credential at the target system.** Workloads may retain cached copies. To block usage, revoke credentials at the authenticating target and handle running consumers.

**Rotating without overlap or compatibility plans.** New credentials may exist while older app instances still use old credentials. Verify every consumer before revoking.

**Audit logs recording secret values.** Logs become high-risk copies often accessible to more people than the secret manager. Record only necessary metadata.

**Lacking plans for secret manager outages.** Unbounded retries can cause overload and continuous pod restarts. Define timeouts, backoffs, cache policies, readiness, and runbooks.

## 17. Completion criteria for secret provisioning

This assessment step can be considered complete when:

- Critical secrets have clear purposes, owners, consumers, and lifecycle policies.
- Secrets are stored in managed mechanisms with appropriate encryption, auditing, and operational accountability.
- Workloads authenticate via verifiable identities; remaining bootstrap credentials are controlled.
- Policies constrain read access by principal, resource, action, environment, version, and time where appropriate.
- Runtime read permissions are separated from administration, rotation, and deletion permissions.
- Secret delivery to applications is documented; permissions, reload, caching, and error handling are verified.
- Secrets are absent from source code, images, build artifacts, logs, traces, or metrics.
- Rotation, expiration, and revocation have procedures, owners, alerts, and test evidence.
- Behavior when the secret manager or target systems are unavailable is defined and backed by runbooks.
- Audit logs suffice to trace access and policy changes without storing secret values.
- On-call teams have the permissions, tools, and contacts to resolve provisioning failures or secret leaks.

Once a team can prove which workload may read which secret, under which identity, via which mechanism, for how long, and how it can be replaced or revoked, secret provisioning has sufficient grounds for approval in ORR.
