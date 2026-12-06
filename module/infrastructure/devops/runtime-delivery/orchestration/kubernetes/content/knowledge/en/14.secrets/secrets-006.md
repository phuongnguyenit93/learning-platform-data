# Updating, Rotating, and Revoking Secrets While Applications Are Running

## Lesson Objectives

In a Kubernetes system, applications commonly require database passwords, API tokens, TLS certificates, or registry credentials. When a credential nears expiration or may be compromised, operators cannot simply edit the value inside a Secret. They must also ensure **running workloads adopt the new value**, avoid disrupting traffic, and **revoke the old value wherever the credential is actually verified**.

These three actions are fundamentally different:

1. **Updating a Secret:** modifying data inside the Kubernetes `Secret` object.
2. **Credential rotation:** issuing a new value, transitioning applications to use the new value, and verifying operation.
3. **Revocation:** invalidating the old value so the target system no longer accepts it, while handling active sessions/connections per policy.

**An updated Secret does not mean every container is using the new credential. A deleted Secret does not mean the old credential is invalidated.** This is the most critical boundary of this lesson.

After this lesson, you will be able to:

- Distinguish between the Secret object, external credential sources, and how Pods consume Secrets.
- Explain why Secrets injected via **environment variables** do not update inside running processes.
- Explain how kubelet updates **Secret volumes**, synchronization latency, file re-reading mechanics, and the `subPath` trap.
- Design a strategy with an **overlap window** to transition credentials while minimizing downtime.
- Know when to roll out/restart a Deployment, reload an application, refresh connection pools, or update Services/Ingresses.
- Distinguish deleting a key from a Secret, deleting a Secret, rotating at the target system, and revoking tokens/sessions.
- Handle `immutable: true` Secrets using versioned naming strategies and Pod template updates.
- Apply RBAC controls, auditing, encryption at rest, scope restrictions, and sensitive data hygiene in logs, shells, and Git.
- Practice on `kind`: change **dummy values**, observe env keeping its snapshot, volume files updating, and Pod recreation.
- Build rotation, rollback, and revocation-verification runbooks for real workloads.

**Learning scope:** This lesson belongs to the **Secret** chapter of the Kubernetes module and connects directly to Pods, Deployments, Services, networking, storage, RBAC, autoscaling, rollouts, and troubleshooting under desired-state principles. Examples use **test values with no real access permissions**. Never put real credentials into documentation, Git, terminal history, or logs.

## 1. Scenario: Rotating a Database Password Without Service Disruption

Suppose Deployment `orders-api` runs three replicas, each Pod connecting to a database using a password from a Kubernetes Secret:

```text
orders-api Deployment (3 replicas)
  ├── Pod A ---> DATABASE_PASSWORD
  ├── Pod B ---> DATABASE_PASSWORD
  └── Pod C ---> DATABASE_PASSWORD
                  |
                  v
       Secret orders-db-credential
                  |
                  v
         Database verifies password
```

The security team asks to rotate the credential because the password is too old. If an operator edits `Secret.data.password` and immediately disables the old password, what happens?

- If the app receives the password via an **environment variable**, running processes retain the old value.
- If the app receives it via a **volume**, kubelet may update the file after a delay, yet the application may still **cache** the old password in memory.
- Existing authenticated sessions in a connection pool may stay open or drop depending on database policy; you cannot infer this from Kubernetes alone.
- A new Pod scheduled during cutover may pick up the new credential and work, while older Pods still hold the old credential and fail upon reconnecting.

Consequently, a rotation sequence must account for **Kubernetes**, **the application**, and **the target authentication system**.

### 1.1. State Layers Diagram

```mermaid
flowchart LR
    P["Credential issuer<br/>Database, IdP, Vault, CA"] -->|"Issue new / invalidate old"| T["Valid credentials at target system"]
    P -->|"Sync value"| S["Kubernetes Secret<br/>API server / etcd"]
    S --> K["kubelet on Node"]
    K --> E["Env at container creation"]
    K --> V["Synced Secret volume"]
    E --> A["Application / connection pool"]
    V --> A
    A -->|"Connect, authenticate"| T
```

The Secret in the API server and the valid credential in the database **are not the same record**. Syncing or revoking across the two systems can be automated, yet requires explicit mechanisms—modifying a Secret never triggers it automatically.

## 2. Reviewing Secret Essentials Relevant to Rotation

A Kubernetes `Secret` is a **namespaced** object storing data applications use for authentication or securing communications. Common types:

| Secret Type | Typical Contents | Rotation Considerations |
|---|---|---|
| `Opaque` | App-defined passwords, API tokens, or sensitive config strings | Secret and external auth system must transition in sync |
| `kubernetes.io/tls` | `tls.crt` and `tls.key` keys | Must manage cert/key pairing, chains, expiry, and consumer reload behavior |
| `kubernetes.io/dockerconfigjson` | Registry auth for image pulling | Used by kubelet during pulls; distinct from running process credentials |
| Legacy ServiceAccount token Secret | Long-lived Kubernetes API token via legacy model | Do not edit data manually to "rotate"; prefer short-lived projected tokens where appropriate |

### 2.1. `data` and `stringData`

An `Opaque` Secret can be declared as:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: sample-credential
  namespace: secret-rotation-lab
type: Opaque
stringData:
  app-password: "demo-only-v1"
```

This is a **public illustrative value**, not a secure password. `stringData` lets you write strings without manual base64 encoding, while the API server stores the corresponding bytes under `data`. `stringData` is a convenient input field and is not returned as a separate plaintext store.

When using `data`:

```yaml
type: Opaque
data:
  app-password: ZGVtby1vbmx5LXYx
```

The string above is merely **base64 of `demo-only-v1`**, not encryption. Anyone authorized to read the data can decode it. **Never store real Secrets in Git as base64 assuming they are protected.**

`stringData` does not play nicely with some **server-side apply** workflows; in production, use a tested Secret management/field-ownership workflow or a controller syncing from a secure source. In this lab we use dummy values strictly for demonstration.

### 2.2. Secrets Are Not Encrypted at Rest by Default in Every Cluster

Kubernetes protects API traffic with TLS when properly configured, yet **encrypting Secret data stored in etcd** depends on the cluster's and provider's *encryption at rest* configuration. Never assume a Secret is secure simply because it is named "Secret." You must:

- Enable and verify encryption at rest, protecting encryption keys/KMS.
- Protect etcd backups, snapshots, audit logs, and control plane admin access.
- Restrict RBAC `get/list/watch secrets`, Pod creation, and `exec` permissions.
- Consider a dedicated secret management system when rotation, auditing, and leases are required.
- Keep sensitive values out of logs, CI outputs, shell commands, and repositories.

### 2.3. Namespace and Key Scope

Pods reference Secrets within the **same namespace**. Example:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credential
        key: password
```

A container cannot use `secretKeyRef.name` to point directly to a Secret in another namespace with a dotted name. If credentials must be supplied across multiple namespaces, design explicit syncing and access controls; never assume a cluster-wide Secret scope.

## 3. Updates via Environment Variables: Snapshot at Container Creation

Kubernetes can inject Secret data into a process via `env.valueFrom.secretKeyRef`:

```yaml
containers:
  - name: api
    image: example.invalid/orders-api:1.0
    env:
      - name: DATABASE_PASSWORD
        valueFrom:
          secretKeyRef:
            name: orders-db-credential
            key: password
```

The `example.invalid` image is a placeholder only. At container creation, kubelet injects the Secret value into the environment. Afterward:

1. An operator updates `Secret.data.password`.
2. The API server accepts the new Secret version.
3. **Environment variables of the running process do not change automatically.**
4. The app keeps using the startup value unless it reads from another configuration source.
5. New containers created after kubelet observes the updated Secret receive the new value.

This is why changing a Secret **does not automatically trigger a Deployment rolling update**. The Secret is a separate object; the Deployment's Pod template does not change merely because Secret data changes.

### 3.1. `envFrom` Is Also a Snapshot

```yaml
envFrom:
  - secretRef:
      name: orders-db-credential
```

`envFrom` loads valid keys as environment variables when the container starts. It also **does not auto-update running processes**. Keys that are invalid as environment variable names may be skipped, emitting warning events under the corresponding conditions. Verify key naming conventions and avoid accidentally injecting overly broad data.

### 3.2. Transitioning to a New Secret When Apps Use env

For Deployments, the standard approach is **rolling out new Pods once the new credential is accepted**:

```bash
# Assumes context/namespace are verified and the new credential is ready.
kubectl --context <LAB_OR_APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout restart deployment/<DEPLOYMENT_NAME>

kubectl --context <LAB_OR_APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout status deployment/<DEPLOYMENT_NAME> --timeout=300s
```

Replace placeholders with verified values. **Never run restart commands in production casually while reading this lesson.** A rollout replaces Pods per strategy and readiness rules. With multi-replica Services, tune `maxUnavailable`/`maxSurge` and readiness probes appropriately to avoid downtime.

Some controllers or tools update a checksum annotation on the Pod template to trigger rollouts when a Secret changes. That is tooling or template behavior, **not a built-in Deployment reaction to `Secret.data` changes**.

### 3.3. Why Container Restarts and Rollbacks Are Not Simple

In a Deployment Pod, if a container restarts after crashing, kubelet may rebuild its environment from the current Secret; however, relying on crashes to refresh credentials is dangerous design. Perform intentional, controlled rollouts instead.

`kubectl rollout undo deployment/...` reverts the **Pod template revision**, and does not automatically:

- Revert updated Secret contents.
- Restore old credentials already disabled by the database.
- Recover lost sessions or transactions.

Therefore, Pod template rollbacks and credential rollbacks must be planned **separately yet in coordination**.

## 4. Updates via Secret Volumes: Kubelet Updates Files, Apps Must Re-Read

A container can mount a Secret as a volume:

```yaml
spec:
  containers:
    - name: api
      image: example.invalid/orders-api:1.0
      volumeMounts:
        - name: credentials
          mountPath: /etc/app-credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: orders-db-credential
```

Assuming the Secret has key `password`, the container normally sees `/etc/app-credentials/password`. Each selected key becomes a file managed by kubelet.

**Unlike env**, when a standard Secret volume references an updatable Secret, kubelet can sync new data into the volume after the Secret is edited.

### 4.1. Asynchronous Updates

Sequence:

```text
T0  Secret password = v1
    Container reads /etc/app-credentials/password -> v1

T1  API server receives Secret password = v2

T2  kubelet observes change via watch/cache/sync loop

T3  File inside Secret volume is refreshed -> v2

T4  Application re-opens the file and reads v2
```

There is no guarantee that "once the API update succeeds, every Pod reads v2 immediately." Latency depends on kubelet sync intervals and change-detection strategies (Watch, cache TTL, polling), node/network state, and how the app reads files. **Applications must tolerate a window where replicas hold two different credential versions.**

### 4.2. Atomic Writer, Symlinks, and Stale File Descriptors

Kubernetes typically updates projected/Secret volume contents using directory/symlink swapping so new versions appear atomically. An application that:

- **Re-opens the file path** each time it needs the value receives the new data after kubelet syncs.
- Opens the file once and holds the file descriptor forever continues reading old contents.
- Watches only an old inode with a file watcher may miss updates due to how the volume swaps symlinks/directories.
- Periodically re-reads the path or properly watches directory changes is generally more reliable, though runtime testing is essential.

**A new file does not reopen connection pools automatically.** A Java service may read a password from a file at startup and store it in a datasource; even if the file changes, the datasource keeps using the old value until the app reloads and opens new connections.

### 4.3. The `subPath` Trap

If mounting a **single file** via `subPath`:

```yaml
volumeMounts:
  - name: credentials
    mountPath: /app/config/password
    subPath: password
    readOnly: true
```

the container **does not receive Secret volume updates via `subPath`** under normal mechanics. If dynamic updates are needed, mount the entire Secret volume directory (e.g., `/etc/app-credentials`) and read files inside it.

Never try to alter permissions or delete symlinks inside the container to "force" syncing: Secret volumes are managed by kubelet and mounted read-only as designed.

### 4.4. Reloading Safely in Applications

A safe pattern:

1. Application reads the Secret file into current configuration.
2. On reload signal or file-change detection, **re-open the path**.
3. Validate the new value (syntax, cert/key match, or safe auth check against an endpoint).
4. Construct a new connection pool or certificate context.
5. Shift traffic gradually to the new config; drain the old pool long enough for in-flight requests to finish cleanly.
6. Release old resources and emit a rotation metric **containing no secrets**.

Never program applications to log full file contents to prove a reload occurred. Observe a version/timestamp or non-disclosing authentication verification instead.

### 4.5. Comparing env and Volumes

| Criterion | Secret via env / `secretKeyRef` | Secret via Volume |
|---|---|---|
| How app reads it | `System.getenv` or process environment | Reads file at mount path |
| When Secret object changes | Running process **does not auto-receive new value** | Kubelet updates file after a delay |
| Needs rollout to switch credentials? | Usually **yes** without another source | Not necessarily, **if** app truly reloads the file |
| Can app cache old value? | Yes, env itself is a snapshot | Yes, if file/connections aren't reopened |
| Blocked by `subPath`? | Not applicable | Yes, when mounted via `subPath` |
| If Secret/key missing at startup? | Container fails to start unless configured `optional` | Volume fails to mount and Pod blocks unless configured `optional` |
| Does it rotate credentials at target system? | No | No |

## 5. Safe Rotation: Issue New → Migrate Consumers → Revoke Old

In high-availability production systems, design around **two credential versions coexisting validly during a transition window**, if the target service supports it.

```mermaid
sequenceDiagram
    participant OP as Operator / Automation
    participant ID as Database / IdP / Secret Manager
    participant K as Kubernetes Secret
    participant A as Application replicas
    OP->>ID: Create credential v2, keep v1 valid
    ID-->>OP: v2 ready to authenticate
    OP->>K: Sync v2 value
    OP->>A: Roll out new Pods or reload files
    A->>ID: Authenticate with v2
    ID-->>A: Success
    OP->>A: Verify all replicas migrated
    OP->>ID: Revoke v1 after transition window
    ID-->>OP: v1 no longer accepted
    OP->>A: Monitor reconnects/errors/traffic
```

### 5.1. Step 0 — Inventory Consumers and Dependencies

Before rotating:

- Which Pods, Deployments, Jobs, and StatefulSets reference the Secret?
- Do consumers read via env, volume, CSI driver files, or a custom controller?
- Does the app read once at startup or support hot reload?
- Are there connection pools, token caches, worker queues, or long-lived sessions?
- Is the Secret primary or synced by a controller from Vault/secret manager?
- Are there scheduled Jobs, Pods scaled to 0, or DR environments that might still hold old credentials?
- Do out-of-cluster consumers share the same account?
- Is there telemetry showing active connections using v1, or proof every consumer switched?

You cannot safely revoke an old credential without knowing everything using it.

### 5.2. Step 1 — Issue the New Credential at the Authentication Source

For instance, if a DB supports multiple least-privilege accounts: create `orders_app_v2` with matching rights while `orders_app_v1` stays active. For API tokens, generate a new token in the IdP/secret manager. For certificates, issue a new cert with accurate SANs/chain/expiry and matching private key.

**Not every system allows two concurrent passwords on a single account.** If overlap on one account is unsupported, use two accounts/tokens or schedule controlled downtime/cutover coordination. Never assume v1 and v2 can coexist unless the provider supports it.

### 5.3. Step 2 — Distribute v2 to Kubernetes

Sync the new Secret via an access-controlled workflow. Never paste real tokens onto the command line with `--from-literal`, as traces stay in shell history, process args, and CI logs. Prefer secure secret providers, protected temp files, or tested Secret-managing controllers.

If using External Secrets Operator, Secrets Store CSI Driver, or similar tools, **verify each controller/driver's actual sync mechanics**. Never assume updating an external vault instantaneously updates Kubernetes Secrets, volumes, and applications.

### 5.4. Step 3 — Switch Consumers and Verify

For env: trigger a controlled rollout, ensure new Pods become Ready before terminating old ones, and verify image digests, rollout status, and error rates.

For volumes: wait for kubelet sync, confirm app file reload and live v2 authentication; check both new connections and existing connection pools. For StatefulSets, respect ordered updates/quorum; for running Jobs, account for retries and checkpoints.

### 5.5. Step 4 — Revoke v1 at the Issuing Source

Once every consumer has migrated and the rollback window is accounted for, disable v1 in the **database/IdP/CA/registry** appropriately. Deleting v1 from the Kubernetes Secret alone does not revoke access for copies living in processes, logs, copied files, or external clients.

When revoking, check **existing sessions**: some DBs/tokens remain valid on already-authenticated connections until reconnect, expiry, or administrative termination. Confirm session revocation semantics with the target system.

### 5.6. Step 5 — Monitor and Close the Rotation

Post-revocation:

- Verify authentication success rates and 401/403 or authentication error counts.
- Watch retries, connection pool churn, readiness, and Service endpoints.
- Confirm standby Pods, scheduled Jobs, and out-of-cluster clients are no longer using v1.
- Verify old credentials were purged from config sources per policy.
- Record audit trail: approver, credential version, timestamps for issue/cutover/revoke, and outcomes—**never recording the secret values themselves**.

If a credential is suspected of compromise, incident response may prioritize immediate revocation over zero downtime. That is an emergency containment scenario; never apply overlap mechanically to an already compromised credential.

## 6. Revocation: Does Deleting a Secret Actually Invalidate Access?

**No.** A Secret is a **Kubernetes-managed copy of data**, not the authorization server or authentication engine of a database, SaaS API, CA, or registry.

### 6.1. Distinguishing Four Operations

| Operation | What Changes | What Does Not Happen Automatically |
|---|---|---|
| Editing `Secret.data.password` | Secret version in API server changes | Env-based processes do not change; database might not accept the new value yet |
| Deleting a key from a Secret | Key disappears from the Secret object after update | Clients that already read or cached the key do not forget it |
| Deleting the entire Secret object | Object is no longer served by the API server | Token/password at the provider is not revoked; open sessions do not drop |
| Revoking token/credential at provider | Provider stops accepting the credential per policy | Kubernetes Secret may still hold a copy; apps may keep retrying the old credential |

An application using `env.valueFrom.secretKeyRef` captured the token at startup; even after deleting the Secret from the cluster, **the token string can remain in process memory**. As long as the provider still accepts it, access remains open.

### 6.2. Deleting a Secret While Pods Are Running

Effects vary by consumption path:

- **Env:** values already injected into processes are not stripped from running process environments by Kubernetes.
- **Volumes:** mount/file state inside existing Pods may not reflect deletion immediately; never use Secret deletion as an instant revocation signal. New Pods or container restarts requiring the reference will fail to start once the Secret is gone.
- **Application caches:** copies in RAM, connection pools, or files copied elsewhere are not erased automatically.
- **Out-of-cluster clients:** completely unaffected by Kubernetes Secret deletion.

Therefore, **effective revocation** is measured by the **target authentication system's rejection**, not merely `kubectl get secret` returning `NotFound`.

### 6.3. Invalidating Credentials and Active Sessions

Mechanisms differ by source:

| Credential Source | How to Revoke | Operational Questions |
|---|---|---|
| Database account | Change password, disable account, or revoke privileges via DB | How long do authenticated connections live? Must sessions be terminated? |
| API token in IdP/SaaS | Revoke token/credential via admin API | Do issued access tokens expire independently? Are refresh tokens still valid? |
| TLS private key/certificate | Issue new cert, update trust/identity, revoke cert if supported and checked by clients | Do clients actually check CRL/OCSP? Must trust stores be updated? |
| Registry robot token | Revoke token at registry | Running Pods need not re-pull, yet new Pods/Nodes will need new credentials |
| Leased credentials | Revoke lease or let TTL expire per policy | Does the app auto-renew/reload before expiration? |

**Do not equate "old password cannot start new logins" with "all old connections are closed."** That depends on target-system semantics.

### 6.4. Rotating After Exposure: Prioritize Containment

For credentials showing signs of theft:

1. Assess impact scope and the credential's permissions.
2. Trigger your organization's incident response process.
3. Revoke or restrict the exposed credential at the target system per urgency.
4. Provision a new credential with least privilege.
5. Sync to applications and verify.
6. Hunt for exposed copies in CI logs, repos, tickets, audits, backups, and image layers.
7. Inspect anomalous access before and after revocation.

During an active compromise, **security may take precedence over availability**. Do not prolong a dual-valid credential window just for a "graceful" rollout when v1 is untrusted.

## 7. Rotation by Application Type: No One-Size-Fits-All Recipe

### 7.1. Stateless API in a Deployment

This is the easiest case for zero/low downtime:

- At least two Ready replicas, with `readinessProbe` verifying required serving readiness.
- `RollingUpdate` with `maxUnavailable`/`maxSurge` tuned to cluster capacity.
- Provision credential v2 prior to rollout.
- New Pods receive v2 and are verified Ready/connected before terminating old Pods.
- Once all replicas transition, revoke v1 while watching error metrics.

**Deployment excerpt** illustrating Pod template structure:

```yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
        - name: api
          image: example.invalid/orders-api:2.0
          env:
            - name: DATABASE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credential
                  key: password
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
```

This **is not a complete manifest**; the image is a placeholder and the app must actually serve `/ready`. `maxUnavailable: 0` does not guarantee zero downtime if the cluster lacks capacity, proxies misroute traffic, or the app drops in-flight requests ungracefully—it is only one piece of the strategy.

### 7.2. StatefulSets with Persistent Data

For databases/caches/queues running in StatefulSets, rollouts normally replace Pods in **ordered ordinals**, governed by quorum, PVC attach/detach, and replication protocols. Never run blindly:

```bash
# Command type illustration only; DO NOT run on production databases without a runbook.
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout restart statefulset/<STATEFULSET_NAME>
```

Before acting, know the current primary/leader, failover behavior, replication lag, backups, acceptable downtime, and application-specific rolling steps. **Kubernetes does not preserve database quorum automatically during Secret rotation.**

### 7.3. Running and Pending Jobs / CronJobs

Jobs usually have finite lifetimes:

- **Uncreated** Jobs or **unstarted** Pods receive the new credential at container creation.
- **Currently running** Jobs using env retain the old credential; revoking v1 mid-run can fail remaining requests.
- Jobs **using Secret volumes** can read the updated file, yet batch logic must handle reconnect/reload and checkpointing.
- CronJobs spawn future Jobs after rotation; inspect both **still-running old Jobs** and upcoming schedules.

Do not kill long-running Jobs just to force new Secrets without checking external processing state. You may need to suspend new schedules, drain/cancel old Jobs cleanly, and resume once v2 is active.

### 7.4. Ingress TLS and Service-to-Service TLS

`kubernetes.io/tls` Secrets typically look like:

```yaml
type: kubernetes.io/tls
data:
  tls.crt: <BASE64_CERTIFICATE_BYTES>
  tls.key: <BASE64_PRIVATE_KEY_BYTES>
```

The snippet above is a structural placeholder, not a deployable Secret. TLS rotation requires:

1. New certificate matching domain/SANs and full chain.
2. Matching private key, secured during issuance and storage.
3. Consumers like Ingress controllers, web servers, proxies, or Java runtimes **actually reloading** cert/key.
4. Verifying TLS handshakes from clients, SNI, trust path, expiration, and new connections.
5. Revoking old certs/keys as needed, accounting for real-world CRL/OCSP support and client trust caches.

**Different Ingress controllers reload differently.** A changed `tls.crt` in a Kubernetes Secret neither implies backend application Pods must restart nor guarantees the controller immediately loaded the new cert. Check the documentation, metrics, and live handshake of your controller.

### 7.5. `imagePullSecrets` for Registries

`imagePullSecrets` handles **image pulling**, not application environment variables:

```yaml
spec:
  imagePullSecrets:
    - name: private-registry-credential
```

After rotating registry credentials, already-running Pods using cached images do not need to pull again immediately. Failures only appear when new Pods need to pull images (especially on fresh nodes or uncached images). Test a **real image pull** with the new credential in a lab/staging cluster rather than assuming running Pods prove auth still works.

### 7.6. Projected ServiceAccount Tokens

Credentials for apps calling the Kubernetes API via modern ServiceAccounts should use **projected, short-lived tokens** issued via TokenRequest and refreshed by kubelet across their lifecycle. They should not be treated like manual `Opaque` Secrets whose `data.token` gets edited periodically.

Applications may need to **re-read the token from file** when rotated; official client libraries handle refresh depending on implementation. Legacy long-lived token Secrets carry different exposure risks and revocation workflows. To restrict permissions, favor least-privilege RBAC and short-lived tokens rather than copying ServiceAccount tokens into `Opaque` Secrets for convenience.

## 8. Immutable Secrets and Versioning Strategies

Kubernetes supports declaring:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: db-credential-v1
  namespace: example
immutable: true
type: Opaque
stringData:
  password: "demo-only-v1"
```

`immutable: true` prevents modifying a Secret's data after creation. It helps guard against accidental edits and optimizes watch overhead at scale. However, **immutable Secrets cannot be patched in place like mutable Secrets**; immutability also cannot simply be toggled back to false on the existing object.

### 8.1. Rotation via Versioned Secret Names

Instead of editing `db-credential-v1`:

1. Create `db-credential-v2` with the new credential in the same namespace.
2. Ensure the target provider accepts v2.
3. Update the Pod template to reference `db-credential-v2`.
4. Roll out per strategy and verify new replicas.
5. Revoke v1 at the provider once all consumers have transitioned.
6. Clean up Secret v1 after confirming zero remaining consumers and respecting retention rules.

Pod template excerpt:

```yaml
env:
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: db-credential-v2
        key: password
```

The strength of this pattern is that the Pod template genuinely **changes the Secret name**, prompting Deployment/StatefulSet controllers to create a new Pod revision and roll out cleanly. It also improves auditing by showing explicitly which consumer revision uses which Secret.

### 8.2. Why Not Delete and Recreate an Immutable Secret Under the Same Name?

Deleting and recreating an immutable Secret under the old name does not guarantee running Pods immediately receive the new content. Kubelet and volumes on existing Pods can retain the old data across their lifecycle; operators also risk inconsistent states or `Pending` new Pods while the Secret is briefly missing.

For controlled rotation, **new versioned name + reference update + rollout** is far clearer. Never delete an immutable Secret actively used by critical workloads just to bypass `immutable: true`.

### 8.3. Comparing In-Place Updates vs. Versioned Secrets

| Design | Advantages | Risks / Controls Needed |
|---|---|---|
| Single mutable Secret keeping same name | Fewer PodSpec diffs; fits apps with volume hot reload | Env doesn't auto-update; async updates across nodes; hard to tell versions by name |
| New Secret `-v2`, update reference | Explicit rollout; easier auditing and reference rollback | Must manage multiple objects, prune old ones, and sync with provider |
| Immutable Secret | Blocks accidental data edits; scales watch traffic well | Cannot edit in place; must create new object and update consumers |
| Controller syncing from secret manager | Centralized governance; supports dynamic/leased credentials | Depends on sync/reconcile timing and consumer semantics; does not imply app reload |

## 9. Secret Access Permissions: More Than RBAC `get secrets`

Some teams lock down `get secrets` and assume nobody else can read Secret values. That is **insufficient** if users can still create Pods or run commands inside Pods that have access to those Secrets.

### 9.1. Particularly Sensitive Permissions

| Permission / Capability | Why Caution Is Required |
|---|---|
| `get` Secret | Directly reads Secret contents if granted |
| `list/watch` Secrets | Can expose multiple Secrets in the namespace; avoid granting broadly |
| `create pods` | Can launch a Pod mounting or injecting Secrets in the same namespace and read them inside the container per cluster policy |
| `pods/exec` | Can enter a running Pod and read process files/env per OS permissions |
| Edit Deployment/StatefulSet Pod template | Can hijack containers to read and exfiltrate Secrets |
| Modify admission, webhooks, or credential controllers | Can alter distribution flows or intercept data |
| Access etcd backups or Node admin rights | Can reach Secret data outside normal Kubernetes RBAC |

Depending on the cluster, admission policies, Pod Security Admission, isolation, node configuration, and namespaces reduce risk, yet **anyone allowed to create Pods in a namespace can often consume Secrets in that namespace** even without direct `get Secret` rights.

### 9.2. Designing Least Privilege

- Separate namespaces by environment, owning team, and sensitivity tier.
- Restrict `get/list/watch secrets`, `pods/exec`, and Pod template edit permissions.
- For services needing API access to one Secret, consider constraining with `resourceNames` where supported instead of namespace-wide `list/watch`.
- Never assign `cluster-admin` ServiceAccounts to apps that only talk to a database.
- Disable API token automounting on Pods not calling the Kubernetes API: `automountServiceAccountToken: false`.
- Enable policy-compliant audit logging while keeping sensitive payloads out of audit logs.
- Align admission, NetworkPolicies, filesystem permissions, and secret managers—never assume one control suffices.

### 9.3. Never Print Secrets in Diagnostic Commands

Commands like:

```bash
# DO NOT use on real Secrets if output can enter terminals/logs/tickets.
kubectl get secret <NAME> -o yaml
```

can print base64 data to screen; **base64 is trivial to decode**. Similarly, `kubectl diff` or `kubectl apply --dry-run=server -o yaml` on Secrets can spill contents into log systems. CLI commands passing credentials via `--from-literal` leave traces in shell history and process arguments.

For routine diagnostics, inspect non-sensitive metadata or key names/sizes when permitted:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe secret <SECRET_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get secret <SECRET_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

`kubectl describe secret` normally omits Secret data values, yet **metadata labels/annotations can still expose sensitive details if misconfigured by operators**. Review outputs before pasting into public tickets.

### 9.4. A Secret Version May Already Have Leaked Across Multiple Paths

If a token was placed in env, processes can expose it via dumps/debugging, process inspection, or app logging. If mounted as a volume, processes with file read access—or anyone with container `exec`—can read it per OS permissions. Secrets can also leak through:

- Git manifests, CI artifacts, and `last-applied-configuration` annotations.
- `kubectl get -o yaml` pasted into tickets.
- Application logs, exception stack traces, or debug HTTP payloads.
- Container image layers from accidentally `COPY`ing secret files during builds.
- Backups, snapshots, or audit collectors.

Rotating while the leak path remains open leaves credential v2 vulnerable too. **Close the leak path alongside revoking v1.**

## 10. Lab: Updating a Secret While a Pod Is Running

This lab demonstrates **three different outcomes from a single Secret update**:

1. Container `env-reader` still sees `demo-only-v1` via its environment variable.
2. Container `volume-reader` reads `demo-only-v2` from its file once kubelet syncs.
3. Container `subpath-reader` continues seeing `demo-only-v1` in its `subPath` mount.

We then **recreate the lab Pod** and verify the new env var picks up v2. All Secret contents are **public dummy strings with no security value**, connecting to no real databases or APIs.

### 10.1. Prerequisites and Safety Principles

Required:

- `kubectl`, `kind`, and a container engine supported by `kind`.
- Ability to create/delete a local cluster and lab Namespace.
- Nodes with sufficient resources and networking to pull `busybox:1.36`.
- Permission to create Secrets and Pods in your own Namespace.

**Never run test commands on production or shared clusters.** In particular, never print real Secret values with `kubectl exec printenv`, `cat`, or `kubectl get -o yaml`.

Cluster and namespace names used:

```text
Kind cluster: secret-rotation-lab
Kubectl context: kind-secret-rotation-lab
Namespace: secret-rotation-lab
Secret: rotation-demo
Pod: secret-observer
```

### 10.2. Create the Lab Cluster and Verify Context

```bash
kubectl version --client
kind version
kind get clusters

# Create only if this cluster name does not already belong to another team/person.
kind create cluster --name secret-rotation-lab

kubectl config get-contexts
kubectl --context kind-secret-rotation-lab cluster-info
kubectl --context kind-secret-rotation-lab get nodes -o wide
```

If cluster `secret-rotation-lab` already exists, **do not recreate or delete it casually**. Verify ownership or pick another lab name and update every corresponding context.

Before creating the namespace:

```bash
kubectl --context kind-secret-rotation-lab \
  get namespace secret-rotation-lab
```

If you receive `NotFound` on your authorized cluster:

```bash
kubectl --context kind-secret-rotation-lab \
  create namespace secret-rotation-lab
```

If the Namespace already exists and contains non-lab resources, choose a different namespace name and update both manifests and commands. Never overwrite someone else's Secret.

### 10.3. Create Secret v1 with Dummy Values

Create `demo-secret-v1.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: rotation-demo
  namespace: secret-rotation-lab
  labels:
    app.kubernetes.io/name: secret-rotation-lab
    example.com/purpose: training-only
type: Opaque
stringData:
  app-password: "demo-only-v1"
```

**The value above is a test string, not a real password.** For real credentials, never store plaintext in files committed to Git, copy them into tickets, or let pipelines log commands/inputs. This lab deliberately uses a dummy value so learners can observe the mechanics.

Validate and apply:

```bash
# Omit -o yaml to avoid printing Secret values to the terminal.
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply --dry-run=server -f demo-secret-v1.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f demo-secret-v1.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get secret rotation-demo \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

Expected output of the last command prints only the name and `resourceVersion`, **not Secret data**. On real clusters, dry-run/diff outputs, `last-applied` annotations, and audit logs must be governed to prevent data exposure; this lab is not a guide for putting real credentials into GitOps.

### 10.4. Create a Pod with Three Secret Consumption Methods

Save `observer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-observer
  namespace: secret-rotation-lab
  labels:
    app.kubernetes.io/name: secret-rotation-lab
    example.com/purpose: training-only
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: env-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "env-reader ready; not printing secret"
          while true; do sleep 300; done
      env:
        - name: APP_PASSWORD
          valueFrom:
            secretKeyRef:
              name: rotation-demo
              key: app-password
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
    - name: volume-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "volume-reader ready; not printing secret"
          while true; do sleep 300; done
      volumeMounts:
        - name: credentials
          mountPath: /etc/demo-credentials
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
    - name: subpath-reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "subpath-reader ready; not printing secret"
          while true; do sleep 300; done
      volumeMounts:
        - name: credentials
          mountPath: /tmp/single-password
          subPath: app-password
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
  volumes:
    - name: credentials
      secret:
        secretName: rotation-demo
        items:
          - key: app-password
            path: app-password
```

Three containers receive the same Secret via **different mechanisms**, with no real credentials and no Kubernetes API token. In production multi-container Pods, each container's access should be restricted strictly to what it needs; this lab shares it deliberately for comparison.

| Container | Access Method | Value at Startup |
|---|---|---|
| `env-reader` | `APP_PASSWORD` from `secretKeyRef` | `demo-only-v1` |
| `volume-reader` | `/etc/demo-credentials/app-password` | `demo-only-v1` |
| `subpath-reader` | `/tmp/single-password` via `subPath` | `demo-only-v1` |

### 10.5. Validate and Run the Pod

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply --dry-run=server -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  wait --for=condition=Ready pod/secret-observer --timeout=120s

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pod secret-observer -o wide

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  describe pod secret-observer
```

If the Pod hits `ContainerCreating` or `CreateContainerConfigError`, inspect Events and Secret/key names; if `ImagePullBackOff`, inspect registry/networking. Do not blame Secret rotation when containers have not even started.

### 10.6. Verify All Three Containers Read v1 Without Printing the Secret

Since the data is dummy strings, we can **compare using `test` and print only v1/v2 labels**, without printing the raw content. In production, avoid printing hashes of low-entropy credentials as well since they can be brute-forced offline.

Check environment variable:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c env-reader -- sh -c \
  'if [ "$APP_PASSWORD" = "demo-only-v1" ]; then echo "env=v1"; else echo "env=unexpected"; fi'
```

Check volume file:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c volume-reader -- sh -c \
  'if [ "$(cat /etc/demo-credentials/app-password)" = "demo-only-v1" ]; then echo "volume=v1"; else echo "volume=unexpected"; fi'
```

Check `subPath` file:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c subpath-reader -- sh -c \
  'if [ "$(cat /tmp/single-password)" = "demo-only-v1" ]; then echo "subpath=v1"; else echo "subpath=unexpected"; fi'
```

Expected output:

```text
env=v1
volume=v1
subpath=v1
```

If any command returns `NotFound` or cannot read the file, verify key names, `mountPath`, `items.path`, and logs/Events before continuing.

### 10.7. Update the Secret to v2 While the Pod Still Runs

Create a **separate** file `demo-secret-v2.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: rotation-demo
  namespace: secret-rotation-lab
  labels:
    app.kubernetes.io/name: secret-rotation-lab
    example.com/purpose: training-only
type: Opaque
stringData:
  app-password: "demo-only-v2"
```

This updates **dummy values only**, requiring no external provider issuance because the lab uses no real provider.

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply --dry-run=server -f demo-secret-v2.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f demo-secret-v2.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get secret rotation-demo \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.resourceVersion}{"\n"}'

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pod secret-observer \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.status.phase}{"\n"}'
```

Expect the Pod name and UID **to remain unchanged**, because editing a Secret neither creates new Pods nor modifies the PodSpec. Secret `resourceVersion` changes; never rely on its numeric ordering as an application counter.

### 10.8. Observe Fixed env Snapshot vs. Updated Volume

Check env inside the running container:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c env-reader -- sh -c \
  'if [ "$APP_PASSWORD" = "demo-only-v1" ]; then echo "env=still-v1"; elif [ "$APP_PASSWORD" = "demo-only-v2" ]; then echo "env=v2"; else echo "env=unexpected"; fi'
```

**Expected: `env=still-v1`.** Process environment variables were set at container startup and do not change simply because the Secret object updated.

Read the volume after giving kubelet time to sync:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c volume-reader -- sh -c \
  'if [ "$(cat /etc/demo-credentials/app-password)" = "demo-only-v2" ]; then echo "volume=v2"; else echo "volume=not-yet-v2"; fi'
```

Initially you may see `volume=not-yet-v2`. Re-check after a reasonable delay. Once the file updates, expect `volume=v2` **without deleting the Pod**.

Read `subPath`:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c subpath-reader -- sh -c \
  'if [ "$(cat /tmp/single-password)" = "demo-only-v1" ]; then echo "subpath=still-v1"; else echo "subpath=changed-or-unexpected"; fi'
```

**Expected: `subpath=still-v1`** for the `subPath` mount even after `volume-reader` already has v2. This is not kubelet "forgetting" the Pod; it is the known limitation of `subPath` mounts.

Summary after volume sync converges:

| Read Source | Expected Result in **Same Old Pod** | Cause |
|---|---|---|
| Env | `demo-only-v1` | Snapshot at container creation |
| Directory Secret volume | `demo-only-v2` | Kubelet syncs file contents |
| Secret volume via `subPath` | `demo-only-v1` | `subPath` mounts do not receive updates |

### 10.9. Recreate the Lab Pod so env Receives v2

**In this lab only:** because a standalone Pod has no Deployment controller, to spawn a new instance we delete and reapply the manifest. This causes downtime and is not recommended for production.

Note the earlier Pod UID recorded in Step 10.7:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  delete pod secret-observer

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  apply -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  wait --for=condition=Ready pod/secret-observer --timeout=120s

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pod secret-observer \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\n"}'
```

The new Pod has a **different UID** and the new `env-reader` container gets v2:

```bash
kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  exec secret-observer -c env-reader -- sh -c \
  'if [ "$APP_PASSWORD" = "demo-only-v2" ]; then echo "new-env=v2"; else echo "new-env=unexpected"; fi'
```

Expected: `new-env=v2`. If not, check the actual Secret in the same namespace, container creation status, and whether you accidentally reapplied the v1 file.

In **production Deployments**, instead of deleting standalone Pods, execute a controlled rolling restart/rollout and track Ready replicas, application health, and target authentication before revoking v1.

### 10.10. Safe Cleanup

Delete only resources created **specifically for this practice lab**; inspect the cluster and Namespace contents first:

```bash
kubectl --context kind-secret-rotation-lab cluster-info

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  get pods,secrets

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  delete -f observer-pod.yaml

kubectl --context kind-secret-rotation-lab -n secret-rotation-lab \
  delete -f demo-secret-v2.yaml

# Only delete the Namespace if no one else owns resources inside it.
kubectl --context kind-secret-rotation-lab \
  delete namespace secret-rotation-lab

# Only delete the local kind cluster if you are sure no workloads/data need to stay.
kind delete cluster --name secret-rotation-lab
```

`kind delete cluster` deletes the **entire `kind` cluster** of that name. On shared clusters, never delete the cluster or namespace; delete only resources you own. Running `delete -f demo-secret-v2.yaml` only removes the lab object of that name and **is not how external credentials are revoked**.

### 10.11. What the Lab Proved and What It Did Not Prove

**Mechanically proven:** Secret env is a container snapshot; standard Secret volumes are asynchronously synced by kubelet; `subPath` retains old contents; recreating a Pod loads env from the current Secret.

**Not yet proven:** whether a real application reloaded its connection pool, whether the provider accepted v2, whether v1 was revoked, whether TLS verified cleanly, or whether a production rollout dropped zero requests. Those criteria require integration tests with the target service.

## 11. Troubleshooting: Secret Changed, Yet the App Still Fails

When a rotation fails, separate **Secret distribution failures**, **application consumption issues**, and **target system rejection**.

### 11.1. Layered Workflow

```mermaid
flowchart TD
    A["Application auth fails after rotation"] --> B{"Does Secret object exist<br/>in right namespace and key?"}
    B -->|No| C["Check metadata,<br/>sync source, admission/RBAC"]
    B -->|Yes| D{"Does app consume Secret<br/>via env or volume?"}
    D -->|Env| E["Did new Pods roll out?<br/>Were containers recreated?"]
    D -->|Volume| F["Did file sync?<br/>Any subPath or file caching?"]
    E --> G{"Is the app<br/>actually using v2?"}
    F --> G
    G -->|Not yet| H["Fix rollout/reload<br/>and re-verify"]
    G -->|Yes| I{"Does provider accept v2?"}
    I -->|No| J["Check permissions,<br/>expiry, scope, account, chain"]
    I -->|Yes| K["Check connection pool,<br/>endpoint, DNS, network, readiness"]
    C --> L["Verify audit and success criteria"]
    H --> L
    J --> L
    K --> L
```

### 11.2. Symptoms and Inspection Table

| Symptom | Common Causes | Inspection Steps |
|---|---|---|
| New Pod reports `CreateContainerConfigError` | Required Secret or key missing, bad `secretKeyRef` | `describe pod`, Events, namespace/Secret/key names |
| Pod stuck `FailedMount` or `MountVolume.SetUp failed` | Secret volume missing Secret/key or kubelet/mount error | Volume `items`, Pod Events, Node/kubelet |
| Pod stays Running yet app authenticates with v1 | Env snapshot or app-level config caching | Pod UID/start time, `env` refs, loaded app config version |
| Volume file unchanged right after apply | Kubelet propagation delay, node not yet synced | Wait and re-check; check Node/Events |
| Directory volume updated yet app still uses old value | App holds old file descriptor, connection pool, or TLS context | Reload implementation, new connections, app metrics |
| File via `subPath` never changes | `subPath` limitation | Mount the Secret volume directory instead of a `subPath` file |
| New Pod hits `ImagePullBackOff` | Image pull credentials not updated or unauthorized by registry | `imagePullSecrets`, registry permissions, Events |
| `Forbidden` when operator updates Secret | Denied by RBAC/admission | `auth can-i`, RoleBindings, policies |
| Secret update succeeded yet DB returns auth failed | Provider has not enabled v2, wrong scope, app still sends v1 | Provider audit, credential version, rights/expiry |
| All Pods Ready yet DB requests fail | Readiness ignores dependency health; pool did not reload | App metrics, DB auth logs, readiness semantics |
| Some replicas use v2 while others use v1 | Rollout incomplete, slow node kubelet, inconsistent app reload | Deployment rollout, Pod ages, non-sensitive version logs |
| `immutable` rejects update | Secret marked immutable | Create newly named versioned Secret and update references |
| Secret deleted yet old token still calls API | Provider did not revoke or sessions/tokens remain valid | Revoke at source and verify actual denial |
| `kubectl rollout undo` fails to restore connectivity | Secret/provider credentials do not roll back alongside Pod template | Separate credential rollback plan |
| Scheduled Job fails the next day | New CronJob/Job pulled new Secret while older Jobs did not see changes | New Job status, schedule, env/files, provider |
| TLS error after cert rotation | Wrong SAN/chain/key, proxy didn't reload, stale trust store | TLS handshake, cert chain, controller reload |

### 11.3. Preferred Read-Only Commands

Replace placeholders with verified cluster/namespace/object names:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get secret <SECRET_NAME> \
  -o jsonpath='{.metadata.name}{"\t"}{.type}{"\t"}{.metadata.resourceVersion}{"\n"}'

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout status deployment/<DEPLOYMENT_NAME> --timeout=120s
```

**Never run `kubectl get secret -o yaml` or `kubectl exec -- cat /etc/credentials/...` and paste outputs into production tickets or logs.** Those commands can expose data, even in base64. If inspecting contents is strictly required, use approved administrative tools/environments and proper secret-handling controls.

### 11.4. Checking Permissions Without Escalating Privileges

```bash
# Example checking permissions of the current caller.
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i get secrets

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i update secrets

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i create pods
```

These checks show authorization outcomes for the current user/context at call time; they do not replace full RBAC/admission audits. If missing required permissions, submit an access request through proper governance rather than switching to `cluster-admin` casually.

### 11.5. Missing Keys and `optional`: When May a Secret Be Absent?

By default, a referenced Secret/key must exist when a Pod needs it. You can declare `optional: true`:

```yaml
env:
  - name: OPTIONAL_TOKEN
    valueFrom:
      secretKeyRef:
        name: optional-integration
        key: token
        optional: true
```

Or in a volume:

```yaml
volumes:
  - name: integration-credential
    secret:
      secretName: optional-integration
      optional: true
```

This allows an unpopulated optional source to follow optional semantics, yet **does not make a missing token valid**. If an app requires the credential to function, keep the reference mandatory so configuration fails fast and clearly rather than causing confusing runtime auth failures.

When changing key layouts inside a Secret, make sure both **old and new consumer versions** can still locate the keys they reference during the transition window. Never rename `password` to `newPassword` while older Pod templates still expect `password`.

## 12. Rotation Runbook with Stop Gates and Recovery Plans

A production workflow should enforce **verification gates** between stages, especially for high-privilege database or service Secrets.

### 12.1. Stage Table

| Stage | Required Work | Passing Evidence | If Gate Fails |
|---|---|---|---|
| 0. Prepare | Inventory consumers, rights, app reload behavior, dependencies; approve change | Owner/run ID, scope, window, baseline metrics | Postpone rotation |
| 1. Issue v2 | Create new credential, retain v1 per policy when safe | Test confirms v2 accepted by provider | Fix rights/credential before touching consumers |
| 2. Sync Secret | Update object/provider sync with right name/namespace | Secret shows expected version/metadata, no leaked data | Halt rollout, fix sync |
| 3. Migrate consumers | Roll out env or reload volume/connections | New Pods Ready, v2 connections succeed, stable error rate | Pause rollout and investigate |
| 4. Verify full coverage | Check all replicas, Jobs, CronJobs, and DR consumers | Zero consumers needing v1; old sessions drained | Extend valid overlap within approved window |
| 5. Revoke v1 | Disable v1 at auth system | Test confirms v1 rejected; provider audit logged | Escalate and hunt lingering tokens/sessions |
| 6. Post-check | Monitor auth errors, reconnects, unexpected access | No degradation or v1 usage | Investigate incident; fix forward or roll back appropriately |

### 12.2. Go/No-Go Before Revoking

Never revoke v1 merely because:

- `kubectl apply` updated the Secret successfully.
- The Secret shows a new `resourceVersion`.
- A single Pod restarted.
- Deployment shows most replicas Ready.
- One existing DB connection is still working.

Verify instead:

- **All** relevant consumers (including batch/cron, failover, autoscaling, DR regions) have switched to v2.
- The provider genuinely accepts v2 with the **required permissions**, not merely TCP connectivity.
- Applications have cycled connection pools and new requests.
- You have a plan if v2 fails after v1 is revoked.
- Keeping v1 valid a bit longer aligns with risk and security policy.

### 12.3. Two Kinds of Rollback

**Rollback before revoking v1:** while v1 remains valid and uncompromised, you can revert consumers to the known-good v1 config, halt the rollout, fix v2, and retry. Assess any data written under v2 during transition; rollbacks aren't always safe if schemas or permissions changed.

**After revoking v1:** running `kubectl rollout undo` or reapplying the old v1 Secret **does not make v1 valid again**. If v2 fails, you typically must **fix forward** (issue v3 / fix policy) or execute a controlled provider recovery; if v1 was compromised, **never re-enable v1 just to restore service** without formal incident-command approval.

### 12.4. Using Non-Sensitive Version IDs in Telemetry

Applications can expose metrics/health fields like:

```text
credential_generation=2
credential_reload_success=1
credential_last_reload_timestamp=<timestamp>
auth_success_rate=<metric>
```

These are illustrative metric names, not built-in Kubernetes metrics. Emit only **non-secret version identifiers** assigned by the system (v1/v2 or rotation ID), never password/token values or hashes of weak secrets. Hashes of short passwords can be cracked offline; never consider them safe merely because they aren't plaintext.

For readiness, check what the application needs to serve **essential** traffic. However, avoid turning transient downstream glitches into mass liveness restarts, which can trigger self-inflicted outages if a provider hiccups.

## 13. End-to-End Scenario: Three-Replica API Connecting to a Database

A team prepares to rotate the database credential for `billing-api`:

- Three-replica Deployment with a Service routing traffic to Ready Pods.
- Secret `billing-db-credential` injected via `env.secretKeyRef`.
- Application builds its connection pool at startup.
- Database allows two equally privileged app accounts during transition.
- Pods use a readiness probe verifying appropriate serving conditions.

### 13.1. Before Rotation

Baseline:

```text
DB account v1: valid
Kubernetes Secret: holds credential v1
Pods A/B/C: env v1
Auth errors: within normal baseline
Deployment: 3/3 Ready
```

Before issuing v2, operators verify account rights, rotation run ID, backup status, SLAs, PodDisruptionBudgets where relevant, and cluster capacity for a rolling update.

### 13.2. Issuing and Testing v2

Create account/token v2 with least-privilege permissions and verify authentication over an app-equivalent network path without logging passwords. Only once v2 genuinely works should it be synced into the Secret.

### 13.3. Syncing the Secret and Rolling Out env

Because `DATABASE_PASSWORD` comes from env, changing the Secret **does not make Pods A/B/C switch to v2 immediately**. The operator runs a rolling restart and monitors:

```text
During rollout:
  Pod A(old): env v1
  Pod B(old): env v1
  Pod C(new): env v2

After verified rollout:
  Pod A(new): env v2
  Pod B(new): env v2
  Pod C(new): env v2
```

This timeline is illustrative, not a controller-guaranteed Pod ordering. Readiness passes only once the app is genuinely ready per design. If new Pod C fails DB authentication, **halt the rollout and troubleshoot** rather than revoking v1.

### 13.4. Revoking v1 and Verifying

Once all consumers are accounted for, the DBA disables v1 at the database. Verify:

- New connections using v2 continue succeeding.
- A controlled test of v1 is rejected.
- No stray replicas or background Jobs still run credential v1.
- Old connections have drained/terminated per policy with no unexpected lingering activity.
- Auditing and alerts are active for any attempted v1 logins.

**Deleting Secret v1 in Kubernetes without disabling account v1 leaves the security goal unfinished.**

### 13.5. Why Rollback Needs Separate Planning

After revocation, rolling the Deployment back to an earlier revision restores the old image/template, yet **password v1 is no longer valid**. Prioritize recovering app compatibility with v2 or issuing a new v3 credential. Never treat `rollout undo` as a standalone solution for secret-rotation incidents.

## 14. Another Scenario: Expiring TLS Certificate

An Ingress uses Secret `frontend-tls` containing `tls.crt` and `tls.key`. The old cert expires in a few days.

Required steps:

1. Issue a new certificate from the appropriate CA; verify SANs, expiry, chain, and private key.
2. Sync the matching `tls.crt/tls.key` pair atomically into the Secret or create a new versioned Secret per design.
3. Observe the Ingress controller/web server **reloading properly**—do not assume an updated volume automatically changes TLS handshakes.
4. Test fresh client handshakes with the proper SNI through the real load balancer path, not merely by reading YAML.
5. Check active TLS connections, cert/trust caches, and convergence time.
6. Revoke/retire the old cert/key when needed; assess realistic client/CA revocation checks.

If a Java app reads a keystore once at startup, design a context reload or controlled rollout. If an Ingress controller watches Secrets natively, backend HTTP application Pods may not need restarts at all. **Behavior depends on the specific consumer**, not the Secret type alone.

## 15. Common Mistakes

**Wrong:** "Editing a Secret automatically updates env in all Pods using it."  
**Right:** Running process env does not change; containers must be recreated or use another config source.

**Wrong:** "Once a Secret volume changes, connection pools immediately use the new password."  
**Right:** Apps must reopen the file, validate it, and replace datasources/pools or open new connections per design.

**Wrong:** "Secret files mounted via `subPath` still receive updates."  
**Right:** `subPath` mounts do not receive Secret volume updates automatically.

**Wrong:** "Deleting a Secret revokes the token."  
**Right:** You must revoke at the provider; copies in memory and active sessions can survive Secret deletion.

**Wrong:** "Base64 Secrets are encrypted."  
**Right:** Base64 is directly decodable encoding and offers zero confidentiality.

**Wrong:** "Without `get secrets`, users with `create pods` cannot access Secrets."  
**Right:** Users permitted to create Pods can often mount/read Secrets in the same namespace; evaluate Pod creation and `exec` permissions too.

**Wrong:** "Immutable Secrets can have `data` changed with a stronger patch."  
**Right:** Create a new Secret or run a planned replacement workflow instead of patching in place.

**Wrong:** "`rollout undo` restores the old database password."  
**Right:** Pod templates and authentication systems have separate lifecycles; rollbacks must be coordinated.

**Wrong:** "All Pods Ready means it is safe to revoke v1."  
**Right:** Verify every consumer uses v2 and the provider invalidates v1 per policy, including old sessions.

**Wrong:** "Updating `imagePullSecret` rotates tokens inside the app."  
**Right:** `imagePullSecret` is for kubelet image pulls, distinct from application tokens.

**Wrong:** "When Vault/CSI/External Secrets rotates a token, apps always hot-reload."  
**Right:** Every layer has its own sync mechanics; apps still require reload or rollout support.

**Wrong:** "Even if an old password leaked, keep it running alongside the new one until rollout finishes regardless of risk."  
**Right:** When compromised, incident response may mandate immediate revocation with controlled downtime to stop damage.

## 16. Self-Check and Practice Exercises

### Exercise 1 — Separating Three Stages

A Deployment uses `env.secretKeyRef` for a database password. An operator updates the Secret from v1 to v2 and sees `kubectl apply` succeed.

Explain:

1. What succeeded at the **Kubernetes API**?
2. Do running Pods automatically update `DATABASE_PASSWORD`?
3. If the database accepts only v1 right now, what happens to new Pods starting with v2?
4. What conditions must hold before revoking v1?
5. How do `kubectl rollout status` and a real connectivity test verify two different things?

**Hint:** distinguish the Secret object, authentication source, and process environment. Rollout success is partial evidence, not proof of live authentication.

### Exercise 2 — Comparing env, Volume, and `subPath`

A Secret has key `password` and a Pod has three containers:

```text
Container A: env secretKeyRef
Container B: Secret volume mounted at /etc/credentials
Container C: file mounted via subPath
```

After the Secret updates v1 → v2 without restarting the Pod:

- Which container can read v2 without recreating the container?
- Why does Container A stay on v1?
- Why does Container C stay on v1?
- If Container B reads the v2 file yet still sends v1 to the database, where should you investigate?
- If kubelet has not synced immediately, what conclusion would be premature?

**Guided answer:** B can read v2 after sync; A has an env snapshot; C is blocked by `subPath`; Container B's app likely caches the password or retains an old connection pool.

### Exercise 3 — Ordering a Low-Disruption Runbook

A three-replica API uses a password via env; the database allows **two separate accounts**. Order these steps:

```text
A. Revoke account v1 at database
B. Create account v2 and test access rights
C. Sync Kubernetes Secret using account v2
D. Rolling restart / roll out consumers
E. Verify all replicas and new connections with v2
F. Post-revocation monitoring, check auth errors and audits
```

**Hint:** B → C → D → E → A → F when v1 is uncompromised and policy permits overlap. If v1 was stolen, prioritize emergency containment/revocation differently.

### Exercise 4 — Immutable Secrets

You have:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: payments-key-v1
immutable: true
type: Opaque
stringData:
  token: "dummy-v1"
```

The application needs to migrate to v2. Explain:

1. Should you try patching `data.token` on this object?
2. Which object must be created and which field in the Pod template must change?
3. How do you verify new Pods no longer reference the v1 name?
4. When is it safe to delete Secret v1?
5. Does deleting Kubernetes Secret v1 revoke token v1 at the SaaS API?

### Exercise 5 — What Does Revocation Mean?

An operator runs `kubectl delete secret old-token`, yet an external client still calls the API successfully with the old token.

Identify:

- Why this is not a random kubelet bug.
- Which component must revoke the old token's permissions.
- Why active sessions or refresh tokens may need separate handling.
- What audit evidence proves revocation took effect.

### Exercise 6 — A New Pod Fails to Start

A Pod template has:

```yaml
env:
  - name: API_TOKEN
    valueFrom:
      secretKeyRef:
        name: service-credential
        key: api-token
```

After removing key `api-token` from the Secret so only `new-token` remains, new Pods hit config errors. Identify the cause, propose a safe transition strategy for old and new consumers, and explain why adding `optional: true` does not fix an app missing its required credential.

### Exercise 7 — TLS Certificate Rotation

An Ingress's TLS Secret was updated, yet clients still see the old certificate.

Check in order:

1. Do the new cert/key match with valid SANs and chain?
2. Is the Secret in the right namespace and matching the name referenced by Ingress?
3. Does the controller watch/reload Secrets, and did the last reload succeed?
4. Are there multiple load balancer/proxy instances or cert caches?
5. Does a fresh TLS connection with the right SNI/host return the new cert?

Why is `kubectl get secret -o yaml` inappropriate to paste into this incident ticket?

### Exercise 8 — ImagePullSecret After Rotation

Registry robot account v1 was revoked, and v2 was stored in a new Secret. Existing Pods remain Running, while new Pods on another node hit `ImagePullBackOff`.

Explain why this makes sense, identify why you should inspect `imagePullSecrets`, repository rights, kubelet Events, and test a real image pull with the new credential. Why can running old Pods not serve as proof that registry auth is fixed?

### Exercise 9 — Designing Safe Observability

Propose at least five metrics or audit fields to track a rotation **without leaking secret values**. Distinguish:

- Non-sensitive generation/rotation ID.
- Authentication success/failure rate.
- Replicas rolled out and Ready.
- Client connections still on old sessions if the target system exposes that metric.
- Revocation timestamp and denial verification result.

Explain why logging hashes of low-entropy passwords remains risky.

### Exercise 10 — Rollback Analysis

A Deployment rolled out consumer v2, yet DB account v2 has wrong permissions. An operator wants to run `kubectl rollout undo` to return to v1, even though account v1 was already disabled.

State:

- What `rollout undo` actually changes.
- Why template rollback won't restore authentication.
- When issuing v3 or fixing forward is needed.
- Conditions ensuring a compromised v1 credential is never re-enabled.
- Which logs/audits to preserve for root-cause analysis.

### Exercise 11 — Secret Rotation vs. TokenRequest

An application calls the Kubernetes API via a ServiceAccount. Someone proposes creating an `Opaque` Secret holding a long-lived token and running a monthly cron job to edit it.

Explain why **projected short-lived ServiceAccount tokens** with proper refresh mechanics are usually superior. What must an app do if its client library caches the old token in memory instead of re-reading the file?

### Exercise 12 — Completing the Lab

In your dedicated `kind` cluster:

1. Record the name/UID of Pod `secret-observer` before updating.
2. Apply Secret v2 and read `resourceVersion` without printing `data`.
3. Verify `env-reader` still sees v1.
4. Re-read the Secret volume directory until it shows v2.
5. Verify the `subPath` mount stays on v1.
6. Recreate the Pod **in the lab only**, verifying a new UID and env v2.
7. Explain why recreating standalone Pods is not a zero-downtime production strategy.
8. Clean up lab resources after confirming ownership.

## 17. Final Checklist Before Closing a Rotation

A rotation is complete only when verifiable criteria are met, never simply because a Secret update command succeeded:

| Acceptance Question | Required Evidence |
|---|---|
| Does the auth source accept the new credential? | Controlled v2 auth test confirming right scopes and permissions |
| Does the Kubernetes Secret hold the right new version? | Metadata/rotation ID, approved sync source, security checks |
| Were env consumers recreated where needed? | Pod age/UID, Deployment rollout revision, and live connection results |
| Did volume consumers reload the file? | Reload version metric, new connection tests, no plaintext in logs |
| Are zero replicas/Jobs left on v1? | Inventory of Pods, Jobs/CronJobs, DR, and external consumers |
| Is v1 revoked at the provider? | Provider audit log and verified rejection of v1 auth test |
| Were old v1 sessions handled? | Provider policy/metrics, session termination if required |
| Was availability maintained? | Readiness, Service endpoints, error rates, latency, SLO |
| Is a fix path ready if v2 breaks? | Valid fix-forward/rollback runbook and designated owner |
| Did zero secrets leak into logs/Git/tickets? | Pipeline, audit, and distribution channel verification |
| Is there a traceable change record? | Rotation ID, timestamps, approvals, and test results |

If any critical criterion fails, the proper status is **rotation open** or **investigating**, never "completed" just because the Secret updated.

## 18. Summary

**Updating a Secret** changes only data stored by Kubernetes. If an app reads Secrets via **environment variables**, values inside running processes **never update automatically**, requiring container recreation or rolling restarts. If it reads via a **Secret volume**, kubelet updates files after a delay, yet the app must **re-open files and reload configuration/connection pools**; mounts via **`subPath`** do not receive automatic updates.

**Credential rotation** is a multi-layer workflow: issue v2 at the authentication source, sync the Secret, migrate all consumers, verify connectivity and serving health, and then **revoke v1 at the provider** when safe or per incident-response urgency. Deleting a Secret in Kubernetes **does not revoke** tokens/passwords still cached by processes or external parties.

For **immutable** Secrets, prefer versioned Secret names and controlled Pod template updates instead of trying to edit data in place. For TLS, image pull credentials, and ServiceAccount tokens, identify **which consumer actually uses the credential** and follow its distinct update lifecycle.

Finally, safe rotation demands **least-privilege RBAC, encryption at rest, keeping Secrets out of logs/Git, consumer inventory, readiness/rollouts, auditing, and recovery plans**. By clearly separating Kubernetes desired state from real authentication enforcement at the target system, you can update, rotate, and revoke secrets for running workloads with verifiable evidence, minimal disruption, and lower security risk.
