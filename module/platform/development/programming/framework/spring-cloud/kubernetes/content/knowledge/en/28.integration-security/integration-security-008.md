# Managing Secrets with External Tools and Integration Boundaries

In the **Integration Security** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson clarifies how to use external tools to manage secrets and deliver them to Spring applications on Kubernetes. The focus is determining who provisions credentials, who transports them, who is allowed to read them, and who is responsible when credentials change.

Spring Cloud Kubernetes can help applications read Kubernetes Secrets and coordinate configuration updates. That does not automatically turn it into an external secret lifecycle management system. A complete design must connect the secret source, authentication mechanism, delivery method, and the application's actual consumption behavior.

After this lesson, you will be able to:

- Distinguish External Secrets Operator, Secrets Store CSI Driver, direct integration, and encrypted secrets in Git.
- Choose boundaries between secret managers, Kubernetes, and Spring.
- Design least-privilege read access, rotation workflows, and error handling without leaking data.
- Practice verifying credential synchronization and application via status and authentication results instead of printing secret values.

## 1. Separating Source of Truth, Delivery Copy, and Consumption Point

Ongoing scenario: the `orders` application needs a username/password to access PostgreSQL. The operations team wants to manage credentials in an external secret manager and keep passwords out of repositories, images, and ConfigMaps.

Three layers to distinguish:

| Layer | Example | Responsibility |
| --- | --- | --- |
| Management source | Vault or platform secret manager service | Manages values, versions, access policies, and lifecycle per backend capabilities |
| Delivery mechanism | Operator, CSI driver, agent, or client library | Authenticates to source, fetches data, and delivers it to consumers |
| Consumption point | Spring Environment, DataSource, HTTP client, TLS context | Reads values accurately, applies them on time, and stops using expired credentials |

Putting a new password into a secret manager does not automatically change the password in PostgreSQL. For static credentials, you need a workflow synchronizing the target system and the delivery source. For dynamic credentials, the provisioning backend can manage account creation and revocation via its own mechanism.

A Kubernetes Secret is a resource type holding sensitive data. Base64 in the `data` field is a data representation encoding, not a security encryption mechanism. When using a Secret as a delivery copy, still verify encryption at rest, RBAC, and workload access permissions. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

In this example, the secret manager is where values are managed. The Kubernetes Secret, mounted files, and values in Java memory are copies delivered to the runtime; they still need protection.

## 2. Four Common Integration Approaches

| Approach | Main Data Flow | Does It Require a Kubernetes Secret Holding the Data? | Boundary with Spring |
| --- | --- | --- | --- |
| External Secrets Operator, abbreviated ESO | Secret manager → controller → Kubernetes Secret | Yes, for standard ExternalSecret flows | Spring reads the Secret via volume, env vars, or chosen API |
| Secrets Store CSI Driver | Secret manager → provider/driver → Pod volume | Not mandatory; optional sync can be enabled | Spring reads files; needs an appropriate change-application mechanism |
| Direct integration or agent | Secret manager → client/agent → app or files | Not mandatory | Client/agent manages connection and auth; app manages usage |
| SOPS or Sealed Secrets in GitOps | Encrypted data → authorized decryptor → runtime config | Depends on workflow; typically has a Secret at target | Spring still receives data after decryption; does not decrypt just because Spring Cloud Kubernetes is present |

These are architectural options, not four features to enable simultaneously.

SOPS protects configuration contents via encryption for identities authorized to decrypt. Sealed Secrets provides tooling and a controller to turn encrypted data into Kubernetes Secrets. Rotating encryption keys or re-encrypting files does not mean rotating database credentials. [SOPS](https://getsops.io/), [Sealed Secrets](https://github.com/bitnami/sealed-secrets).

Selection criteria should align with needs: whether copies in the Kubernetes API are acceptable, whether dynamic lease-based credentials are needed, whether the app can read files, and who operates the rotation workflow.

## 3. Mapping Data Paths and Permission Paths Clearly

With ESO and a Secret volume:

```mermaid
flowchart LR
    P[Secret manager] -->|Data permitted for reading| E[ESO controller]
    X[ExternalSecret and SecretStore] -->|Mapping declaration| E
    E -->|Create or update| K[Kubernetes Secret]
    K -->|Volume for target container| F[Files in Pod]
    F -->|Read config| S[Spring application]
    S -->|Authenticate with credentials| D[PostgreSQL]
```

Data paths are not identical to the identities performing each step:

| Task | Identity or Permission to Identify |
| --- | --- |
| Creating credentials in PostgreSQL | Assigned administrative principal or provisioning backend |
| Reading secret manager | Identity selected by provider/SecretStore config |
| Writing Kubernetes Secret | Controller's ServiceAccount and RBAC |
| Mounting Secret into Pod | Kubernetes/kubelet mechanism and workload creation/modification rights |
| Reading files in container | User/group, volume mount, and runtime permissions |
| Calling Kubernetes API from app | App's ServiceAccount, if the app genuinely needs to call it |
| Connecting to database | Delivered business credentials |

Do not use one over-privileged account across all rows. The identity ESO or CSI uses to access the backend may rely on workload identity or another auth mechanism, depending on the provider. Check the actual principal in configuration and backend audit logs rather than inferring from the Pod name alone.

An application receiving credentials solely via volumes does not need `get/list/watch secrets` granted for reading those files. If the application also uses DiscoveryClient, grant only the API permissions required for discovery per its implementation; needing discovery does not automatically create a need to read Secrets.

## 4. ESO Example: Scoped Sync to a Single Secret

### 4.1. Example Preconditions

Suppose the lab environment already has:

- ESO and CRDs supporting `external-secrets.io/v1`.
- Namespace `secret-lab` and application ServiceAccount `orders`.
- SecretStore `orders-store` managed by the platform team in this namespace.
- A provider capable of reading an object with properties `username`, `password`, and `revision`.
- Provider identity allowed to read only the test source `training/orders/database`.
- Credentials in the source matching valid credentials on the test PostgreSQL instance.

This lesson does not assume a universal IAM config across all providers. SecretStore must be configured and verified for your chosen backend; do not place long-lived admin access keys in example manifests.

`revision` is a version tag defined by the lab exercise, such as `r1`, not a password or password hash. It aids observation and does not by itself prove authentication succeeds.

### 4.2. Declaring the Mapping

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-db
  namespace: secret-lab
spec:
  refreshPolicy: Periodic
  refreshInterval: 1m
  secretStoreRef:
    name: orders-store
    kind: SecretStore
  target:
    name: orders-db
    creationPolicy: Owner
    deletionPolicy: Retain
  data:
    - secretKey: username
      remoteRef:
        key: training/orders/database
        property: username
    - secretKey: password
      remoteRef:
        key: training/orders/database
        property: password
    - secretKey: revision
      remoteRef:
        key: training/orders/database
        property: revision
```

`ExternalSecret` describes the data to fetch and the target Secret. With `Periodic` and a positive interval, the controller periodically syncs per that policy. One minute is a lab choice, not a guarantee the application will adopt new credentials in exactly one minute. [ExternalSecret API](https://external-secrets.io/latest/api/externalsecret/).

Note two distinct deletion concepts:

- `creationPolicy: Owner` establishes ownership; deleting the ExternalSecret can lead to garbage collection of the target Secret.
- `deletionPolicy: Retain` describes retaining the target Secret when source data is deleted per supported provider behavior; it does not disable the ownership relation above.

Before relying on deletion policies, check provider support and test in an isolated environment. [ESO Lifecycle and Ownership/Deletion Policies](https://external-secrets.io/latest/guides/ownership-deletion-policy/).

### 4.3. Permission to Create ExternalSecrets Is Also Sensitive

Anyone allowed to edit `remoteRef` can instruct the controller to fetch another path readable by the provider identity. Therefore, permissions to edit ExternalSecret and SecretStore must be reviewed alongside backend permissions.

A namespace-scoped SecretStore does not automatically narrow provider IAM. In multi-team models, you can manage separate SecretStores per namespace and provider identities with small key scopes. Do not share a single identity that reads all secrets just because each team has its own namespace. [ESO Multi-Tenancy Model](https://external-secrets.io/latest/guides/multi-tenancy/).

## 5. Delivering Secrets to Spring via Volumes

### 5.1. Mounting the Exact Keys to the Exact Container

The snippet below is a **PodSpec section to merge into an existing Deployment**, not a complete Deployment. The example assumes the application's Linux container runs with UID/GID `10001`.

```yaml
serviceAccountName: orders
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
containers:
  - name: orders
    volumeMounts:
      - name: db-credentials
        mountPath: /run/secrets/orders
        readOnly: true
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db
      defaultMode: 0440
      items:
        - key: username
          path: spring.datasource.username
        - key: password
          path: spring.datasource.password
        - key: revision
          path: app.credentials.revision
```

Filenames are chosen to match property names. Mount only into the containers needing them and verify access permissions using the actual runtime user. Do not treat `readOnly` as preventing the process from reading secrets; it only blocks writes through that mount.

Do not use `subPath` if the design relies on Secret volume content updates. Likewise, the application should not hold an old file descriptor open indefinitely and expect to read updated contents.

### 5.2. Importing the Configuration Tree

Illustrative application configuration:

```yaml
spring:
  application:
    name: orders
  config:
    import: "configtree:/run/secrets/orders/"
  datasource:
    url: jdbc:postgresql://postgres.secret-lab.svc.cluster.local:5432/orders
  cloud:
    kubernetes:
      secrets:
        enabled: false
```

Spring Boot supports `configtree:` to map filenames to properties and file contents to values. This example loads username/password without the app reading Secrets via the Kubernetes API. There is no `optional:` prefix because the credential directory is a required source for the test flow. [Spring Boot Configuration Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtrees).

`spring.cloud.kubernetes.secrets.enabled=false` disables Spring Cloud Kubernetes' Secrets PropertySource path in this example, avoiding accidentally creating an extra Secret read path. It does not disable all Kubernetes features in the application. If using multiple import sources, declare a list consistent with the real application.

The directory existing does not guarantee all keys or valid credentials are present. The application must validate required data and verify connectivity before accepting database-dependent business traffic.

Configuration tree is a loading mechanism; adding the import line alone does not create a mechanism to swap a running DataSource when files change. The post-update application flow is designed separately in the rotation section.

### 5.3. Do Not Create Two Sources for the Same Property

If a password simultaneously appears in a mounted file, an environment variable, a Secret PropertySource, and JVM arguments, the application may use a different source than the one you just updated.

In the deployment profile, specify one authoritative path for each credential. Check precedence according to Spring's exact configuration rules and the release in use. Updating a file while a higher-precedence environment variable overrides it will not yield the expected result.

The example above chooses mounted files for credentials. A ConfigMap can hold non-secret settings like database name or timeouts, but should not be used as a "fallback" place for passwords.

## 6. CSI Branch: Mounting Directly from the Secret Manager

With Secrets Store CSI Driver, the application references a `SecretProviderClass` configured for the provider. Data can reach files inside the Pod without creating a Kubernetes Secret copy.

Volume and mount snippet:

```yaml
containers:
  - name: orders
    volumeMounts:
      - name: external-credentials
        mountPath: /run/secrets/orders
        readOnly: true
volumes:
  - name: external-credentials
    csi:
      driver: secrets-store.csi.k8s.io
      readOnly: true
      volumeAttributes:
        secretProviderClass: orders-db-files
```

Preconditions: driver/provider installed, SecretProviderClass `orders-db-files` in the Pod's namespace, identity restricted, and filenames mapped appropriately for the application. Provider parameters vary, so the volume snippet above does not replace provider configuration. [Using Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/getting-started/usage).

Distinguish two options:

1. **File mount only:** no corresponding Secret exists in the Kubernetes API for Spring Cloud Kubernetes to watch.
2. **Mount plus sync to Kubernetes Secret:** creates an additional copy with permissions and lifecycle that must also be managed.

Secret syncing is an optional feature. Per driver docs, it is tied to a Pod mounting the content; do not design a consumer that merely waits for the synced Secret while ignoring Pod mount lifecycle. [CSI Sync as Kubernetes Secret](https://secrets-store-csi-driver.sigs.k8s.io/topics/sync-as-kubernetes-secret).

Auto rotation must also be enabled and configured per driver/provider version. It updates delivered content; the driver does not automatically restart the application. Changed files require a reload mechanism, while environment variables of running containers do not update automatically. [CSI Driver Rotation](https://secrets-store-csi-driver.sigs.k8s.io/topics/secret-auto-rotation).

If using file-only CSI, do not add a Kubernetes Secret holding the same data just "for the watcher to see" when the architecture does not need it. Choose a file-application mechanism suitable for the application first.

## 7. Direct Integration Branch: Client or Agent Managing Its Own Session

The application can read from the secret manager via an appropriate library, or receive files from a configured agent. In that case, define clearly who manages:

- Initial authentication and token renewal.
- Leases, TTLs, renewals, and revocation if the backend has those concepts.
- Caching, timeouts, retries, and call rate limits.
- Delivering new data to the application and handling failures to retrieve the next version.
- Cleaning up sessions or issued credentials when the workload terminates.

Spring Cloud Vault is a dedicated integration for Vault. It manages token and lease lifecycles according to backend type, configuration, and version. Adding Spring Cloud Kubernetes alone does not provide those mechanisms. [Spring Cloud Vault Lease Lifecycle](https://docs.spring.io/spring-cloud-vault/reference/advanced-topics.html#lease-lifecycle-management-renewal-and-revocation).

With time-bound dynamic credentials, a static Secret holding username/password does not adequately describe who is renewing the lease. Verify whether your tooling supports the backend's exact lifecycle, who holds the lease, and what happens when that holder stops.

Design example: if each replica is issued its own dynamic credential, avoid accidentally pointing all replicas at the same Secret where one replica might revoke it on shutdown. If choosing a shared credential, ensure a lifecycle owner matching that model exists.

Direct paths reduce intermediate copies but increase client or agent responsibilities. Do not call the secret manager on every business request when the design can use proper caching and renewal.

## 8. Where Does Spring Cloud Kubernetes Start and End?

| Component | What It Can Handle | What It Does Not Guarantee Automatically |
| --- | --- | --- |
| Secrets PropertySource | Brings selected Secret data into Spring config | Creating DB accounts, setting IAM, or revoking backend credentials |
| Configuration Watcher | Watches configured Kubernetes sources and sends refresh signals | Receiving events from arbitrary CSI files or arbitrary secret managers |
| Application refresh | Triggers supported reload mechanisms | That every running bean, pool, and connection swaps credentials cleanly |
| DiscoveryClient | Provides Service/instance info per implementation | Authorizing access to secret data |
| Spring Cloud LoadBalancer | Selects instances per source and policy | Authenticating to databases or managing secret manager token lifecycles |

Spring Cloud Kubernetes Secrets PropertySource supports different source selection and read paths. If enabling reads via the Kubernetes API, grant permissions matching actual client behavior; reading by label can result in permissions over a broader set of Secrets than intended. [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

In the ESO branch, the controller updates the Kubernetes Secret, so a suitably configured watcher can observe changes at that layer. That only proves a notification path exists; you must still verify the application reloads the right source and applies the new values.

In the file-only CSI branch, there is no corresponding Secret for the Kubernetes watcher to observe. You can choose controlled rollouts, file-watching mechanisms, or custom reload integration in the application. Do not configure the watcher for a non-existent Secret name expecting it to detect file changes.

If choosing Configuration Watcher, verify release-matching documentation for enabling Secret watching, namespaces, label selectors, and refresh delivery. Enabling Secrets PropertySource reading and enabling change watching are two separate things to verify. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

A refresh notification should not carry full credentials. Its purpose is to tell an authorized recipient to re-read its source, not to broadcast passwords via log payloads, HTTP, or a message bus.

## 9. Rotation Is an End-to-End Process

Distinguish three milestones:

```text
Published:   management source has the new version
Delivered:   runtime Secret or file received the new version
Applied:     application uses the new version and authenticates successfully
```

Do not mark rotation complete merely because ExternalSecret shows `Ready=True`, the Secret's `resourceVersion` incremented, or the file timestamp changed. The Applied milestone requires evidence from where the credential is consumed.

### 9.1. Workflow with an Overlap Window

If the backend allows two credentials to be valid simultaneously, an illustrative workflow is:

1. Provision the new credential at the target system with minimal privileges.
2. Publish the corresponding value set to the secret manager.
3. Wait for the delivery mechanism to receive the new version and verify completeness of the data source.
4. Apply it to each replica via the chosen mechanism.
5. Open a new authenticated session to verify the new credential works.
6. Stop assigning new work to old connections and drain within a deadline.
7. Revoke the old credential once safe conditions are met.
8. Verify the system continues serving after revocation.

If the backend does not support an overlap window, design a coordinated cutover with an explicit downtime budget. Do not promise zero-downtime rotation solely because an operator is present.

### 9.2. Reading a Consistent Credential Set

Username, password, and revision must represent the same cutover version. Do not read a new username and pair it with an old password while the source is mid-update.

The ESO example uses a single source object to represent the dataset. Even so, do not assume every provider executes multiple `remoteRef` lookups in a single transaction. Check version pinning, read semantics, and consistency guarantees of the backend; then validate the entire candidate set before applying it.

### 9.3. Applying to Live Resources

The pseudocode below describes application responsibilities, not a built-in Spring API:

```text
onCredentialCandidateAvailable:
    candidate = readCompleteCredentialSet()
    validateRequiredFields(candidate)

    preparedClient = buildClientOrPool(candidate)
    try:
        verifyUsingNewAuthenticatedSession(preparedClient)
        previousClient = atomicallyActivate(preparedClient)
        reportAppliedRevisionWithoutSecretValues(candidate.revision)
        drainAndClose(previousClient, deadline)
    catch failure:
        closeIfNotActivated(preparedClient)
        reportRedactedApplyFailure(failure)
        applyCurrentCredentialValidityPolicy()
```

Design thread synchronization and resource-closing contracts tailored to the client/pool type. If using rollouts instead of in-process pool replacement, new Pods must verify credentials and readiness before replacing old Pods' capacity.

Reading `app.credentials.revision=r2` is insufficient if the application still holds a DataSource built from `r1`. A health check borrowing an already-authenticated old connection also fails to prove new connections can be opened with `r2`.

Similarly, revoking login privileges does not always terminate every already-open database session immediately. Check database behavior and revocation procedures to determine when old connections are no longer allowed to operate.

## 10. Designing Behavior When Sources or Credentials Fail

The following table is a proposed policy for discussing the `orders` application, not a universal default across all libraries.

| Scenario | Behavior to Design |
| --- | --- |
| Initial startup missing required Secret | Wait boundedly or refuse database-dependent traffic |
| Secret manager temporarily unreachable while current credential remains valid | Continue within approved budget, retry with backoff, and report sync failure status |
| Current credential expired or revoked | Stop using it for authenticated work; readiness or business error paths must reflect capability |
| Candidate missing keys or fails auth | Do not partially apply; keep current state only if still valid |
| ESO or provider permission denied | Fix identity/policy; do not hot-retry or widen store-wide permissions as a quick fix |
| CSI fails to mount during Pod creation | Investigate driver, provider, identity, and volume events before changing app code |
| Target Secret edited manually | Reconcile data ownership; reconciliation may overwrite from source |
| Source Secret deleted | Apply chosen deletion/retention policy; also check credentials at target system |

Keeping the old version does not mean indefinite use. Define termination criteria for using the old version based on credential lifetime, revocation status, and business requirements.

When using dynamic credentials, periodic sync intervals must align with leases and safety margins. A retry loop extending past TTL can leave the application without access even while files remain on disk.

In this lesson's design, liveness reflects whether the process is operational, while readiness reflects ability to accept credential-dependent work. Do not turn every secret manager outage into a synchronized restart of all replicas; restarts can discard currently valid credentials and generate extra secret fetch load.

Rollbacks are also controlled changes at the source or versioned transition flows. Do not manually edit an ESO-managed Secret and treat that as a durable rollback; the controller can overwrite it.

## 11. Controlling Permissions at Each Boundary

### 11.1. Kubernetes RBAC and Workload Modification Rights

In the volume branch, the application ServiceAccount needs no API Secret read permissions for mounting. However, anyone permitted to create or modify Pods/Deployments can attach a Secret in the namespace to a workload they control. `exec` permissions, adding debug containers, and node admin rights must also be factored into the access model.

Secret `list` permission allows retrieving full data, not just a list of names. Do not grant such broad access just to build dashboards or pick a few sources by label. [Kubernetes Secret Security Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Inspect all active RoleBindings/ClusterRoleBindings. A restrictive Role does not "negate" broad permissions granted elsewhere.

### 11.2. SecretStore, Namespaces, and Backend IAM

Restrict both store editors and mapping editors. For ClusterSecretStore, evaluate namespace eligibility conditions and who can change namespace labels. Namespace selection conditions do not automatically enforce per-key read policies at the backend.

ESO provides namespace-scoping mechanisms and deployment options. In multi-tenant environments, combine them with provider permissions and admission policies when mappings or target Secrets must be controlled. [ESO Security Best Practices](https://external-secrets.io/latest/guides/security-best-practices/).

Example policy for this lesson:

```text
Application team:
    may reference orders-store in secret-lab
    may only map source training/orders/database
    may only write target Secret orders-db
    cannot edit provider identity or ClusterSecretStore

Provider identity:
    has read access only to approved source
    has no admin rights, policy changes, or reads for other teams

Orders application:
    reads mounted volume
    has no get/list/watch secrets via API
    discovery permissions, if any, are evaluated separately
```

This is an authorization goal; enforce it with actual Kubernetes, provider, and platform mechanisms. A comment in Git does not enforce policy by itself.

### 11.3. Bootstrap Identity and Network Paths

Prefer platform-supported workload identity mechanisms over embedding a long-lived admin credential to read other credentials. Verify ServiceAccount, namespace, role, audience, and token lifetime bindings per provider.

Do not disable TLS verification just to make the secret manager "connect." Configure proper trust and network paths; restrict egress per environment capabilities while still allowing DNS, identity endpoints, and required backends.

If the application only mounts Secrets and calls no APIs needing a ServiceAccount token, consider disabling automount. If using DiscoveryClient or backend auth needing a token, supply the right token and audience; do not disable tokens mechanically.

### 11.4. Single Owner of Data

In this example, GitOps manages ExternalSecret declarations, ESO manages target Secret data, and the application only consumes. Avoid having GitOps, CSI sync, and ESO simultaneously write to the same credential Secret.

If immutable Secrets are needed, design versioned naming and update workload references accordingly. Do not expect a Secret marked immutable to be updated in-place by an operator for rotation.

Protect copies outside the primary delivery path too: backups, logs, heap dumps, diagnostic bundles, caches, and node-level storage. An external secret manager will not automatically delete credentials copied to those places.

## 12. Hands-On Verification Without Printing Secret Values

The exercise chooses **ESO → Secret volume → configuration tree → controlled rollout**. Configuration Watcher is not required for this branch. Another practice round can evaluate in-process refresh if the application fully supports it.

### 12.1. Preparation and Preconditions

Use an isolated environment with narrowly scoped test credentials. Prepare source `training/orders/database`, approved SecretStore, PostgreSQL, and Deployment `orders` with two replicas.

The test application must:

- Read files per Section 5.
- Validate required keys and authenticate to the database before becoming ready.
- Provide a way to observe the applied revision.
- Include a check opening a new connection session, not only reusing old connections.
- Never print credentials in logs or error messages.

Do not place real passwords in `--from-literal`, shell commands, JVM args, or examples committed to Git. Use the backend's approved secret entry and update workflow.

### 12.2. Verifying Application API Permissions

An operations account with impersonation permission can run:

```powershell
kubectl auth can-i get secret/orders-db -n secret-lab --as=system:serviceaccount:secret-lab:orders
kubectl auth can-i list secrets -n secret-lab --as=system:serviceaccount:secret-lab:orders
kubectl auth can-i watch secrets -n secret-lab --as=system:serviceaccount:secret-lab:orders
```

Expected results for the volume-only design are `no` for all three permissions above. The application must still be able to use mounted files.

`can-i` tests Kubernetes permissions for the queried identity. It does not verify IAM at the secret manager, file read permissions inside the container, or whether someone editing Deployments can attach the Secret to another workload. Those checks are separate branches.

### 12.3. Waiting for Initial Synchronization

Apply the Section 4 ExternalSecret manifest via your test environment's deployment workflow, then observe:

```powershell
kubectl -n secret-lab wait --for=condition=Ready externalsecret/orders-db --timeout=120s

kubectl -n secret-lab get externalsecret orders-db -o "custom-columns=NAME:.metadata.name,REFRESH:.status.refreshTime"

kubectl -n secret-lab get pods -l app=orders -o wide
```

Ready status and refresh timestamps are controller signals. You must still verify the application loaded and authenticated successfully with the initial revision.

If inspecting target Secret metadata is needed, only personnel with proper permissions should do so without outputting `data`. Even a command printing only metadata may issue a full Secret read request at the API; do not grant extra permissions to the application just to run diagnostic commands.

### 12.4. Transitioning from r1 to r2

Follow the overlap-window procedure if supported by the backend:

1. Create a valid new credential in the test database.
2. Update the dataset in the secret manager with revision `r2` via the backend's secure workflow.
3. Check the reconciliation timestamp after the change and confirm the delivery copy updated.
4. Run rollout once target data is ready.
5. Verify each new replica uses r2 and successfully opens a new authenticated session.
6. Revoke r1 per the chosen workflow, then confirm business operations continue working.

Rollout commands in the test environment:

```powershell
kubectl -n secret-lab rollout restart deployment/orders
kubectl -n secret-lab rollout status deployment/orders --timeout=180s
```

`rollout status` succeeding is only partial evidence. Readiness, revision, and new-session authentication must all pass together.

A pre-existing `Ready=True` status on ExternalSecret does not prove r2 was fetched. Cross-check refresh timestamp, delivery path, and the revision confirmed by the application; if needed, check source version per provider capabilities without printing secret values.

### 12.5. Producing Evidence at the Consumption Point

You can build an internal endpoint `/internal/credential-status` returning bounded data such as:

```json
{
  "appliedRevision": "r2",
  "newConnectionVerified": true,
  "lastVerificationTime": "2026-11-25T03:00:00Z"
}
```

This is a custom endpoint built by the lab application, not a built-in Spring endpoint. Report success only after the check actually opens a new authenticated session. Restrict endpoint access and never return usernames, passwords, tokens, connection strings with credentials, or the full Environment.

Do not use password hashes as public version identifiers. Use a separate non-sensitive revision tag, and still treat revision as diagnostic info controlled per context.

### 12.6. Testing Failure Branches

| Test in Isolated Environment | Expected Evidence |
| --- | --- |
| Temporarily deny read access to test source | Controller reports permission error; does not print payload |
| Create candidate missing password | Application does not partially apply or refuses traffic until valid version exists |
| Temporarily disconnect backend | Bounded retries and delayed sync signal appear |
| Publish r2 with data mismatching database | New authentication fails; r2 is not reported as Applied |
| Revoke r1 after r2 is applied | Replicas continue opening new sessions |
| Change source while app loads only at startup | Delivered data changes, yet app does not switch until chosen apply mechanism runs |
| Attempt mapping outside approved source set | Policy blocks at designed layer; other team's data is not read |

Modify only test permissions and sources within the exercise scope. Do not use another team's secrets as negative test data.

## 13. Observing Status, Not Values

The metrics below are design suggestions; exact available metric names depend on tools and versions.

| Signal | Meaning |
| --- | --- |
| Last successful sync time | Confirms controller or provider ran recently |
| Age of delivered data | Detects exceeding sync budget |
| Auth/permission error count by category | Distinguishes lost permissions from network faults |
| Applied revision per replica | Spots replicas that have not transitioned versions |
| Last successful new-auth time | Verifies credentials at the consumption point |
| Time to expiration | Proactively handles expiring leases or credentials |
| Apply failures, queue depth, or rollout count | Detects update loops and disruption |

Do not include tokens, Secret values, or unnecessary detailed secret paths in metric labels. Revision can create high cardinality if kept as a long-term label; choose appropriate status storage or controlled logs.

Error logs should record error layer, allowed normalized source name, timestamp, and status rather than dumping provider response bodies. When reviewing audit logs, ensure policies do not capture sensitive payloads beyond approved needs.

Actuator endpoints and value-masking mechanisms also require configuration, testing, and access restrictions. Do not treat sanitization as a reason to expose `/env`, `/configprops`, or heap dumps publicly.

A useful rotation measurement includes publish time, delivery time, slowest-applying replica, and old-version revocation time. Saying "ESO synced in 10 seconds" does not describe that full lifecycle.

## 14. Choosing the Right Deployment Boundary

| Primary Requirement | Direction to Evaluate | Preconditions to Verify |
| --- | --- | --- |
| Existing app only accepts Kubernetes Secrets | ESO or equivalent sync mechanism | RBAC, encryption at rest, controller rights, and Secret lifecycle |
| Want files without creating data Secrets in API | CSI or suitable agent | Mounts, runtime permissions, update and apply mechanisms |
| Dynamic credentials needing per-session leases | Backend-supporting client/agent | Renewal, revocation, ownership, and swapping live clients |
| GitOps workflow managing encrypted data | SOPS or Sealed Secrets per chosen architecture | Decryption rights, key custody, recovery, and separate credential rotation |
| Only need discovery or LoadBalancer | Keep required integration for discovery | Do not grant Secret rights when no read need exists |

The `orders` example in this lesson chooses ESO and volumes because the application needs database config at startup, accepts a Kubernetes Secret copy, and uses rollouts to apply changes. Spring Cloud Kubernetes can still serve discovery with separate permissions; there is no need to enable Secrets PropertySource or Configuration Watcher just to read those files.

If requirements change to per-replica dynamic credentials or disallowing data in the Kubernetes API, re-evaluate the delivery path and lifecycle owner. Changing tools changes responsibilities, not merely one manifest.

Self-check questions:

- Secret manager has a new version, yet PostgreSQL does not accept that credential yet: has the system completed rotation?
- Why can a ServiceAccount without `get secrets` still read a mounted Secret?
- Why can permission to edit ExternalSecrets be sensitive even though the manifest contains no passwords?
- When using file-only CSI, which Kubernetes resource would Configuration Watcher observe to know files changed?
- How do you prove the DataSource is actually using r2 rather than merely reading the revision r2 property?
- Who is responsible for renewing and revoking a dynamic credential when a replica stops?
- How do deleting the source secret, deleting the ExternalSecret, and revoking the credential at the database differ?
