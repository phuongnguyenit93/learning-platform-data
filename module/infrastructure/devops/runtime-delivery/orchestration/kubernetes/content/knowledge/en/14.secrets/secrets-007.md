# Protecting Secrets with RBAC, Encryption at Rest, and Backup Controls

In Kubernetes, an application may need database passwords, signing keys, TLS certificates, or tokens to call other services. A **Secret** is the API object used to manage such data and deliver it to workloads. However, placing data in an object named "Secret" **does not automatically mean the data is fully encrypted or unreadable by other accounts**.

Suppose an organization configures RBAC so only operational accounts can read Secrets while enabling Secret encryption in etcd. Later, another account is granted permission to create Pods in the same namespace and mounts a Secret into a container it controls; or an etcd snapshot is copied to a broadly accessible backup store with the decryption key stored alongside it. These cases show **Secrets must be protected across the entire data path**, not just a single YAML field.

This lesson belongs to the **Secret** chapter of the Kubernetes orchestration curriculum, covering Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and troubleshooting. The focus is on three coordinated layers of defense:

1. **RBAC and access path controls:** who can read Secrets via the API, who can create workloads consuming Secrets, and who can access containers holding Secrets?
2. **Encryption at rest:** how are Secret values in API server/etcd storage encrypted, who manages keys, and how are they rotated?
3. **Backup and restore:** where are snapshots, exported configs, and decryption keys stored, who can access them, how long are they retained, and have restores been tested?

After this lesson, you will be able to audit RBAC for least privilege, understand the boundaries of encryption at rest, distinguish etcd snapshots from application backups, design rotation/restore procedures, and practice safely with **dummy Secrets** without exposing real data.

## 1. Which Components Does a Secret Pass Through?

To protect Secrets effectively, identify the **path** secret values take from their configuration source to where they are consumed.

~~~mermaid
flowchart TB
    SRC["Secret source / secret manager"] --> API["Kubernetes API server"]
    API --> ETCD["etcd: API state storage"]
    API --> K["kubelet on authorized node running Pod"]
    K --> V["Secret volume or environment variable"]
    V --> APP["Application process"]
    ETCD --> BK["etcd snapshot/backup"]
    API --> AUD["API audit metadata"]
    APP --> LG["Application logs / diagnostics"]
    BK --> REST["Control plane restore"]
~~~

Different paths carry different risks:

| Location | How Data May Appear | Protection Mechanism Needed |
| --- | --- | --- |
| Manifests and pipelines | Plaintext `stringData`, base64 `data`, CLI arguments | Never commit secrets; use CI/CD secret stores; control logs/artifacts |
| Kubernetes API | Secret objects returned to authorized identities | TLS, authentication, **RBAC/admission**, auditing |
| etcd | Secret objects and values after API server storage processing | **Encryption at rest** for relevant resources; harden etcd hosts |
| Kubelet and containers | Decoded data for application use | Node hardening, mount only to right containers, `securityContext`, restrict `exec`/logs |
| Snapshots, exports, offsite copies | API data captures or plaintext exports | Separate backup encryption, key management, ACLs, retention |
| Apps and external systems | Passwords/tokens in memory, requests, temp files, or accidental logs | End-to-end TLS, prevent log leaks, rotation, scope restrictions |

**No single protection layer covers the entire table.** Encrypting Secrets in etcd does not hide values from users granted `get secret` via RBAC. Conversely, strict RBAC does not protect a copied etcd snapshot if it can be decrypted with an exposed key.

### 1.1. A Secret Is Not an "Encrypted Password" Just Because It Has `data`

A Secret can be declared as:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-credentials
type: Opaque
data:
  username: ZGVtbw==
  password: ZmFrZS1vbmx5
~~~

These base64 values are **dummy test data**, not real accounts. Base64 simply encodes bytes into YAML/JSON-safe text; anyone able to read `data` can decode it trivially. **Base64 provides zero confidentiality.**

The `stringData` field lets you enter plaintext values for the API server to convert into `data` on create/update, yet that does not make manifests containing `stringData` safe to push to Git:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-credentials
type: Opaque
stringData:
  username: demo
  password: FAKE_ONLY_NOT_A_PASSWORD
~~~

**Use only dummy values in examples.** If a manifest contains real credentials, the contents exist wherever the file is saved, in editor history, CI tools, review systems, or command logs before the API server ever sees them.

### 1.2. Secret Types Do Not Automatically Determine Permissions

Secrets can carry type `Opaque`, `kubernetes.io/tls`, `kubernetes.io/dockerconfigjson`, or other use-case types. Types describe data structure and enable certain structural validations; they **do not make RBAC more secure automatically**. A TLS private key inside a Secret can still leak if a Role grants read access or workloads mount it improperly.

Secrets are **namespaced** resources. Pods normally reference Secrets directly only in the **same namespace**, yet that is not an absolute wall: users or ServiceAccounts may hold rights across multiple namespaces, ClusterRoleBindings can grant cluster-wide rights, and workload-control privileges can open indirect read paths.

## 2. Threat Model: Who and What Are We Defending Against?

Instead of asking broadly "are Secrets safe?", list specific threats and operational failure modes:

| Risk | Example | Primary Control Layer |
| --- | --- | --- |
| Direct API read | Identity holds unnecessary `get/list/watch secrets` | Least-privilege RBAC, authentication, auditing |
| Indirect read via workload | User with `create pods` mounts Secret into their own Pod | Pod/Deployment permissions, admission policies, namespace separation |
| Read via running container | Access to `pods/exec`, node runtime, or debug containers | Subresource RBAC, node hardening, admission, least privilege |
| Secret exposed in logs | Script prints env vars or stack trace dumps config | Coding conventions, log redaction, trace controls |
| Reading storage directly | Accessing etcd snapshots or storage disks | Encryption at rest, encrypted backups, restrict etcd access |
| Encryption key leak | `EncryptionConfig` key stored alongside ciphertext backup | Key management/KMS, separation of duties, rotation, key recovery |
| Overly broad exports | Exporting `kubectl get secrets` to a file and uploading to shared storage | Controlled backup workflows; ban ad-hoc bulk exports |
| Incomplete revocation | Old token lingers in Pods, env, logs, or backups | Rotation, source revocation, rollouts, and retention controls |
| Restoring to wrong environment | Restoring production backup to lab while still pointing at prod systems | Network/identity isolation, restore runbooks, credential rotation |

**Security cannot be measured merely by counting Secrets**; measure how many identities can reach the data, how long credentials stay valid, where copies live, and how fast you can recover or revoke during an incident.

## 3. RBAC: Controlling Direct API Access to Secrets

Kubernetes RBAC uses `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding` to bind permissions by API verb, resource, and scope.

For Secrets, pay special attention to:

| API Permission | Meaning | Risk Level |
| --- | --- | --- |
| `get` on `secrets` | Read a single named Secret | Exposes full `data`/metadata of that Secret |
| `list` on `secrets` | List Secrets in the granted scope | Can retrieve **contents of multiple Secrets**, not just names |
| `watch` on `secrets` | Watch changes to Secret objects | Receives secret data for newly created/updated Secrets |
| `create` | Create Secrets | Can affect application behavior if misused |
| `update`/`patch` | Modify existing Secrets | Can alter credentials/configs, causing compromise or outage |
| `delete` | Delete Secrets | Can prevent new Pods from starting or loading config |
| `*` | Wildcard over verbs | Overly broad for almost all workloads |

An easily missed detail: **`list secrets` is not a "names-only" permission**. The API list response returns Secret objects complete with `data`. A Role granting `list` without `get` is not a safe way to "only view Secret names."

### 3.1. `Role` and `ClusterRole` Have Different Scopes

- **Role** is namespace-scoped and defines permissions for resources within that namespace.
- **RoleBinding** binds a Role or ClusterRole to subjects within **a single namespace**.
- **ClusterRole** defines permissions at cluster scope; it can also be reused per namespace via RoleBindings.
- **ClusterRoleBinding** grants ClusterRole permissions across the entire cluster, which is usually far more sensitive.

For example, binding a `ClusterRole` `secret-reader` via a **RoleBinding in `team-a`** does not grant cluster-wide access. Conversely, a **ClusterRoleBinding** can extend Secret read access across all namespaces.

Never grant cluster-wide `get/list/watch secrets` to monitoring agents, dashboards, or pipelines that only need Pod/Job status. Health-checking systems need health/status permissions, not credentials.

### 3.2. Restricting Access with `resourceNames`

Suppose a ServiceAccount genuinely needs to read **one** Secret via the Kubernetes API. A Role can limit `get` by name:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: secret-security-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-app-credentials"]
    verbs: ["get"]
~~~

With this Role, bound subjects can `get` Secret `demo-app-credentials` and cannot read other Secrets **via this Role**. Still audit all other RoleBindings/ClusterRoleBindings, because Kubernetes RBAC is **additive**: there are no deny rules where a narrow Role overrides broader permissions granted elsewhere.

**Limitations of `resourceNames`:** it restricts `get` by object name, and can apply to `list`/`watch` requests specifying `metadata.name` via an appropriate field selector; it does not constrain arbitrary `create` calls cleanly. This example grants only `get` to avoid unnecessary complexity.

### 3.3. Binding Permissions to the Right ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: secret-security-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-read-one-secret
  namespace: secret-security-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: secret-security-lab
roleRef:
  kind: Role
  name: read-one-secret
  apiGroup: rbac.authorization.k8s.io
~~~

A Pod calling the API as `audit-reader` specifies `serviceAccountName: audit-reader` and uses appropriate tokens/credentials. In modern Kubernetes, projected ServiceAccount tokens provide controlled lifetimes and audiences; **avoid creating long-lived token Secrets by default**. Never enable token mounting for containers that only need to read mounted config files.

Key point: **a ServiceAccount without a RoleBinding for `get secret` can still mount Secrets as volumes in Pods**, provided the Pod is validly created and kubelet retrieves the data on the node's behalf. This distinction between app API rights and workload-mounted files is explored next.

## 4. Indirect Reading: `create` Pods Can Matter as Much as `get` Secrets

This is a decisive point during RBAC reviews.

A user without `get secrets` permission who **has permission to create Pods in a namespace** can create a Pod referencing Secrets in that namespace via volumes or environment variables. Once the Pod runs, the container process can read the mounted data. This creates an **indirect read path** invisible to `auth can-i get secrets`.

~~~mermaid
flowchart LR
    U["Deploying identity"] -->|create pods| API["API server"]
    API --> POD["Pod with spec.volumes.secret"]
    POD --> K["kubelet fetches Secret from API"]
    K --> M["Secret mounted in Pod"]
    M --> APP["Process reads content"]
    U -. "May lack get secrets" .-> S["Secret API object"]
    S --> K
~~~

Consequently, when auditing who can access Secrets, also audit:

- `create`/`update`/`patch` on Pods or controllers that create Pods, such as Deployments, StatefulSets, and Jobs.
- `create pods/exec`, ephemeral debug containers, logs, and node/runtime administration.
- Rights to modify ServiceAccounts, RoleBindings, or workloads.
- Pod Security Admission, admission policies, and rules restricting which Secrets may be mounted.
- Namespace separation between environments requiring distinct trust boundaries.

**Namespaces alone are not complete isolation.** Within one namespace, broad workload management rights allow significant access to credentials used by sibling workloads. Across untrusted teams, use dedicated namespaces backed by matching RBAC and admission policies—or separate clusters when risk warrants it.

### 4.1. Separating API Rights from In-Container File Reading

| Scenario | Does the App Need API `get secret`? | Can the Secret Be Used? |
| --- | --- | --- |
| Pod mounts Secret volume with valid name/key | Typically **no** | Yes, kubelet mounts the volume and the process reads the file |
| Pod receives env var via `secretKeyRef` | Typically **no** | Yes, value is injected into env at container startup |
| App uses Kubernetes client to call `GET /api/v1/.../secrets` | **Yes**, requires authentication and matching RBAC | Yes, if appropriate permissions are granted |
| User has `create pods` yet lacks `get secrets` | Not directly via API | Can create a workload mounting the Secret unless blocked by admission |

Never grant API `get secrets` to an app **that only mounts Secrets via Pod spec**. Shrink the exposure surface by mounting only the specific Secrets and keys each container actually needs.

### 4.2. Permissions Never to Grant Broadly

Avoid Roles like:

~~~yaml
# DANGEROUS CONFIG - FOR ANTI-PATTERN IDENTIFICATION ONLY
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["*"]
~~~

Another common mistake is granting a ClusterRoleBinding to read all Secrets to a metrics agent's ServiceAccount. Never "soften" it simply to `list` or `watch`—both still return secret data.

Be especially cautious with `system:authenticated` or `system:serviceaccounts` in RoleBindings/ClusterRoleBindings, as they can unintentionally open access to vast numbers of principals.

## 5. Auditing RBAC Without Reading Real Secret Values

Security audits aim to determine **who has access**, not copy secret contents to your screen.

### 5.1. Check Current Identity Permissions

~~~bash
kubectl config current-context
kubectl auth can-i get secrets -n NAMESPACE_NAME
kubectl auth can-i list secrets -n NAMESPACE_NAME
kubectl auth can-i watch secrets -n NAMESPACE_NAME
kubectl auth can-i create pods -n NAMESPACE_NAME
kubectl auth can-i create pods/exec -n NAMESPACE_NAME
~~~

`kubectl auth can-i` uses authorization review APIs to check permissions. `yes` does not guarantee admission webhooks will permit the request, and `no` for `get secrets` does not prove Secrets cannot be read **via Pods**.

### 5.2. Check Another ServiceAccount's Permissions

If an administrative identity holds appropriate **impersonate** permissions, you can test:

~~~bash
kubectl auth can-i get secret/demo-app-credentials \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
kubectl auth can-i list secrets \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
~~~

Expected result with the narrow Role above: `yes` for `get` on the named Secret and `no` for `list` assuming no extra grants exist.

**Note:** `--as` is not an arbitrary identity switcher. If your current principal lacks impersonate rights, the API returns `Forbidden`; that reflects the caller's testing rights, **not** whether the target subject actually has the permission. Never request admin privileges just to bypass this check.

Because permissions can accumulate across bindings, also inspect:

~~~bash
kubectl -n NAMESPACE_NAME get roles,rolebindings
kubectl get clusterroles,clusterrolebindings
~~~

Listing cluster-wide roles/bindings can require high privileges and return huge outputs; in real environments, filter by target or use security-approved RBAC auditing tools.

### 5.3. Audit Logging Should Target Sensitive Actions

When Kubernetes audit logging is enabled, monitor anomalies such as:

- `get/list/watch` Secret calls by principals outside approved groups.
- Modifications to Secret-related Roles/RoleBindings/ClusterRoleBindings.
- Creating or editing Pods/Deployments to add non-standard Secret volumes or `secretKeyRef`s.
- `pods/exec` or ephemeral debug containers targeting sensitive workloads.
- Administrative API server/etcd access and snapshot/restore operations.

**Audit policies must avoid recording raw Secret payloads** in request/response logs. Favor metadata and controlled access events; `RequestResponse` audit level on Secrets can leak credentials directly into audit log storage unless carefully scoped.

## 6. Encryption at Rest: Which Layer Does It Protect?

**Encryption at rest** in Kubernetes lets the API server encrypt selected resource payloads before persisting them to its storage backend (typically etcd). Secret objects returned to an **authenticated and authorized** API client still contain usable decoded values.

~~~text
Authorized Client      API server                     etcd
       |                   |                           |
       | POST Secret       |                           |
       +------------------>| serialize + encrypt       |
       |                   +-------------------------->| ciphertext
       |                   |                           |
       | GET Secret        |                           |
       +------------------>| read + decrypt            |
       |<------------------+ plaintext Secret API      |
~~~

Keep these layers distinct:

- **TLS in transit:** protects network communication, e.g., client–API server or component-to-component links per configuration.
- **Encryption at rest:** protects data written by the API server into storage.
- **RBAC:** governs whether a principal may read or modify objects through the API.
- **Application encryption:** if an app encrypts payloads before storing them, that is a separate layer from Kubernetes resource encryption.
- **Backup encryption:** protects backup files in external storage; never infer it solely from resource encryption being on.

### 6.1. Why Base64 Has Nothing to Do with Encryption at Rest

When `kubectl get secret` returns base64 `data`, that is strictly the **API serialization format**. Even if etcd stores the Secret encrypted via KMS, a principal permitted to read it via the API still receives values decodable from base64 back to the original bytes.

Therefore:

**Seeing base64 in YAML does not prove Secrets are encrypted in etcd.** And enabling etcd encryption cannot fix a RoleBinding that lets users read Secrets over the API.

### 6.2. Encryption Config Is a Control Plane Responsibility

In self-managed Kubernetes, encryption at rest is configured on **kube-apiserver** via an `EncryptionConfiguration` object and corresponding startup flags/config. This requires control plane admin privileges, key management, and change planning; **it is not a namespaced resource you can enable by applying YAML into a namespace**.

Illustrative KMS provider structure:

~~~yaml
# ILLUSTRATION FOR CONTROL PLANE ADMINISTRATORS;
# not a manifest to kubectl apply; endpoint is an example only
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
      - secrets
    providers:
      - kms:
          apiVersion: v2
          name: organization-kms
          endpoint: unix:///var/run/kmsplugin/socket.sock
      - identity: {}
~~~

In this model:

- `resources: [secrets]` selects Secrets for encryption handling.
- The **first** provider encrypts newly written records once the config takes effect.
- `kms` points to a deployed KMS plugin; declaring an endpoint **does not deploy a KMS plugin**.
- `identity` placed after an encryption provider allows reading previously unencrypted records. **If `identity` is placed first, new records are written unencrypted**, defeating the goal.

This illustrates the concept only: provider schemas, supported API versions, KMS plugins, compatibility, and API server reload/restart procedures **must be verified against your exact Kubernetes distribution and version**. On managed Kubernetes services, the cloud provider typically controls most of this; verify provider documentation and status rather than attempting to edit control plane flags.

### 6.3. Local Key Providers vs. KMS

Depending on version, Kubernetes supports local key providers configured directly on the API server as well as **KMS plugins**.

| Model | Where Are Keys Managed? | Key Considerations |
| --- | --- | --- |
| Local key provider, e.g., AES-based provider | Key material given to API server via admin config | If the key file leaks alongside an etcd snapshot, protection drops sharply |
| KMS plugin (where supported) | Separate key management service interacting via plugin | KMS permissions, availability, auditing, latency, recovery, and key lifecycle |
| No resource encryption, or `identity` first | Storage may hold unencrypted objects at API layer | Must reassess threat model for etcd and snapshots |

Encryption requires **decryption availability during operations**. If keys or KMS become unreachable, the API server can fail when reading or writing encrypted resources. Key rotation and KMS recovery are therefore **control plane availability** concerns as well as security decisions.

### 6.4. What Does Encryption at Rest Not Protect Against?

It **does not** automatically:

1. Block principals with RBAC access from reading Secrets via the API.
2. Stop kubelet from delivering Secrets to Pods permitted to mount them.
3. Stop root or container runtimes on nodes from reading container data according to host privileges.
4. Encrypt environment variables in process memory or stop apps from logging them.
5. Encrypt snapshots, YAML exports, or backup files **captured after data was decrypted via the API**.
6. Revoke credentials that were copied previously.
7. Guarantee restores if all decryption keys are lost.

That is why protecting Secrets requires combining **RBAC + storage encryption + backup policies + runtime hardening + credential rotation**.

## 7. Auditing and Rotating Cluster Encryption Keys

In multi-API-server clusters, encryption configurations must stay consistent across all instances so one server never writes records another server cannot read.

### 7.1. Verifying Encryption at Rest Properly

You cannot verify it by running:

~~~bash
# This ONLY reads the API object if authorized; it DOES NOT prove at-rest encryption
kubectl -n NAMESPACE_NAME get secret SECRET_NAME -o yaml
~~~

This output always shows base64 `data` whether storage is encrypted or not. It also **displays Secret data** in terminals/logs if run on real Secrets; **never run this to test production encryption**.

Instead, a proper audit will:

- Identify the cluster type (self-managed vs. managed), API server version, and active encryption policy.
- Inspect `kube-apiserver` config evidence, provider order, covered resources, and KMS setup **through approved admin channels**.
- Verify key/provider availability, uniform config across all API servers, KMS access audits, and error alerts.
- On self-managed clusters, admins can inspect raw etcd storage state via secure procedures **without printing secret values** and without modifying storage carelessly.
- Test recovery in staging when a key version rotates or KMS experiences temporary unavailability.

**Never copy raw etcd/Secret payloads or encryption keys into tickets as "audit evidence."** Base conclusions on configuration metadata and controlled verification procedures.

### 7.2. Key Rotation Is Not Application Password Rotation

**Encryption key rotation** changes the cryptographic keys protecting stored data. **Credential rotation** changes the actual passwords/tokens applications use to authenticate to external services. The two are independent:

| Activity | What Changes? | Forces Apps to Use a New Password? |
| --- | --- | --- |
| Rotate encryption provider key | Key protecting ciphertext in etcd | No; logical Secret values remain identical |
| Rotate password inside Secret | Credential consumed by apps | Yes, if target system changes password and Pods/apps adopt the new value |
| Rotate KMS root/master key | Key/method protecting data keys in KMS | Does not change application passwords |
| Rotate ServiceAccount token | Workload identity token per issuer | Can update automatically for projected tokens if clients reload properly |

Never remove the old key immediately upon introducing a new provider, because existing objects may still be encrypted with the old key. Typical storage key rotation follows:

1. Add the new provider/key in the first (write) position.
2. Keep the old key listed **afterward** to continue decrypting legacy records during transition.
3. Run a controlled **read-and-rewrite of existing objects** to re-encrypt them under the new key—simply editing the config file does not re-encrypt untouched records.
4. Verify all API servers can read the data and old objects were migrated.
5. Only when safe, retire the old key while retaining key backups aligned with backup retention requirements.

Bulk rewriting all Secrets impacts API load, audits, controllers, and availability; **never improvise a "get all secrets and replace" script blindly**. Administrators must use official runbooks tested for the exact Kubernetes version, provider, and KMS.

### 7.3. Keep Key Backups Separate from Data Backups

If an etcd snapshot is encrypted yet **the decryption key or KMS credentials sit in plaintext in the same backup directory with the same ACLs**, anyone who steals the backup can decrypt it.

Conversely, if zero key copies or recovery mechanisms exist, backups **may become permanently unrecoverable**. Strike the balance by:

- Storing keys in KMS or an independently controlled vault, separating backup admin and key admin duties.
- Maintaining organization-approved KMS/key recovery procedures not dependent on a single person or account.
- Limiting decryption rights and auditing every key usage.
- Matching old key retention to the lifespan of backups that might still need restoration.
- Testing restores with full KMS dependencies in an **isolated environment**, not merely checking that a snapshot file exists.

## 8. Backup Controls: Where Else Can Secrets Be Replicated?

There is never just one "Kubernetes backup." Depending on the platform, secret values or recovery material can appear in multiple places:

| Backup Source | What It May Contain | Risks to Control |
| --- | --- | --- |
| **etcd snapshot** | API objects, including Secrets in their stored representation | Who reads snapshots, encryption/keys, scope, consistency |
| **Config/API export backups** | Secret manifests or API-retrieved objects | May contain easily decodable base64 or plaintext `stringData` |
| **GitOps/CI backups** | Values, env files, secret-injection artifacts, or commit history | Secrets can persist long-term and proliferate via forks/caches |
| **Disk/node snapshots** | Files, caches, logs, or app data on nodes/storage | Secrets previously present in processes/logs/temp files |
| **PVC/database backups** | Credentials if apps write them into data/logs/metadata | Retention policy separate from etcd |
| **Log and trace archives** | Request headers, env vars, or exceptions containing leaked tokens | Redaction, access control, TTL, and export limits |
| **External secret manager** | Releases, prior versions, and audit metadata | Key lifecycle, independent backups, service/workload access |

**Encrypting Secrets at rest in etcd does not guarantee every copy across the systems above is encrypted.** In particular, exporting via the Kubernetes API creates files holding plaintext or decodable base64.

### 8.1. Why Avoid Dumping All Secrets with `kubectl`?

Running "export all Secrets across all namespaces to a file" builds a **centralized trove of sensitive credentials**. If that file lands in shared object storage, a ticket attachment, or a CI artifact, the blast radius far exceeds a single Secret leak.

Therefore:

- Never export all Secrets as a routine check.
- Use dedicated backup tools with encryption, strict ACLs, auditing, and defined retention.
- If a controlled export is strictly required for recovery, narrow its scope, encrypt the channel, and avoid uncontrolled copies.
- Never treat base64 as protection inside export files.
- After an export leak incident, evaluate **every credential inside that export's scope**, not just the first workload noticed.

### 8.2. Backup Policy Design Principles

A Secret backup plan should define:

1. **Asset inventory:** which Secrets/namespaces require recovery, and is their origin Kubernetes or an external secret manager?
2. **Source of truth:** are Secrets synced from an external store or native to the API? Restore the source or restore the snapshot?
3. **Backup encryption:** use approved cryptography, separate keys, and restricted decryption permissions.
4. **Separation of duties:** should the person creating backups, reading backup files, and holding decryption keys be different people?
5. **Retention/immutability:** how long are backups kept, are immutable/offsite copies used, and how are expired backups purged?
6. **Failure domains:** do backups live outside the source zone/account/cluster?
7. **Integrity:** checksums, backup validation, and periodic checks.
8. **Restore tests:** have restores been rehearsed in an isolated environment and confirmed working?
9. **Auditing:** who performed backup/restore, when, why, and which data was touched?
10. **Revoked credentials:** older backups can hold revoked passwords; restoring must not inadvertently re-activate old access.

### 8.3. RPO and RTO When Recovering Secrets

- **RPO (Recovery Point Objective):** maximum acceptable data loss upon restore. For frequently rotated Secrets, RPO includes not just losing new objects, but also the risk of restoring expired/old credentials.
- **RTO (Recovery Time Objective):** target time to restore the API, Secrets, KMS, permissions, and working workloads.

For instance, a 24-hour-old etcd snapshot might restore an old Secret object even though the database rotated its password two hours ago. Restoring the snapshot without reconciling with the credential issuer leaves new Pods unable to log in. **"etcd restore succeeded" does not mean "services using Secrets work."**

## 9. Safe Secret Recovery: Restore Is a Process, Not a Command

A recovery workflow must ask **which Secret source is the source of truth at recovery time**.

### 9.1. Pre-Restore Verification Flow

~~~mermaid
flowchart TD
    A["Incident or scheduled restore drill"] --> B["Identify Secret source: etcd or secret manager"]
    B --> C["Determine version, RPO/RTO, blast radius"]
    C --> D["Verify backup integrity + access rights"]
    D --> E["Ensure KMS/keys are recoverable"]
    E --> F["Stand up isolated restore environment"]
    F --> G["Restore data and required RBAC"]
    G --> H["Reconcile credentials with issuing systems"]
    H --> I["Run minimal app and access checks"]
    I --> J["Record results and tear down test environment"]
~~~

This is a general model. Restoring full etcd affects many API resource types beyond Secrets. Always follow distribution-specific runbooks for snapshot timestamps, etcd membership, cluster identity, and post-restore controller reconciliation.

### 9.2. Isolated Recovery Environment Rules

When testing a production backup restore, staging environments could receive still-valid credentials for production databases or APIs if unguarded. Therefore:

- Block unnecessary outbound networking from the restore environment.
- Never reuse production workload identities or cloud permissions unless explicitly approved.
- Separate DNS, service endpoints, namespaces, and audit systems.
- Grant restore access strictly to the authorized recovery team using time-bound accounts.
- Prevent CronJobs/Jobs with external side effects from auto-running on restored state until reviewed.
- Document test success **without screenshotting or printing Secret values** in reports.
- Clean up test data, auxiliary snapshots, and temporary credentials afterward.

### 9.3. What Happens If You Have the Backup Without the Key?

If backups are encrypted with a provider the current environment cannot decrypt, full recovery can fail—for example, if KMS key versions were deleted too early or the DR environment cannot reach the KMS plugin/endpoint. Key retention must therefore align with **backup retention lifecycles**, not merely current Secret lifetimes.

Conversely, keeping every key forever without governance raises exposure risk. Classify backups, set retention limits, plan re-encryption/expiration, and retire keys safely once valid recovery needs expire.

## 10. Credential Rotation and Responding to Exposed Secrets

**Encryption key rotation does not revoke leaked passwords.** If an unauthorized actor read a password, re-encrypting etcd changes only the storage layer; the actor still knows the old password.

### 10.1. Controlled Credential Rotation Workflow

1. Identify the Secret and the target systems accepting that credential.
2. Inventory workloads mounting the Secret, env variables, external secret managers, and dependencies.
3. Generate the new credential at the target system; prefer an **overlap window allowing both old and new** when supported.
4. Update the managed secret source and sync the Secret to the cluster.
5. Roll out new Pods or trigger reload according to how the application consumes the Secret.
6. Verify login success and workload metrics under the new credential.
7. Revoke the old credential at the **issuing/target system** when safe.
8. Audit logs, backups, caches, and CI environments, applying retention cleanup for any old copies.

For full-directory Secret volume mounts, files update **after a kubelet delay**. For Secrets consumed via environment variables or `subPath`, running processes **do not update automatically**. Know whether your app reloads or requires a rollout.

### 10.2. Handling Suspected Secret Exposure

| Priority | Required Action |
| --- | --- |
| Containment | Identify Secret, namespace, timeframe, principal, and target systems |
| Cut ongoing access | Tighten RBAC/RoleBindings and Pod/`exec`/admission rules; avoid recklessly wiping forensic evidence |
| Revoke credential | Rotate/revoke wherever the credential is enforced—not just editing the Secret object |
| Investigate | Check Kubernetes audits, CI/CD, logs, backup access, KMS audits, workload behavior |
| Recover | Update workloads safely, verify readiness/Services, roll back per runbook if needed |
| Prevent recurrence | Isolate namespaces/rights, fix pipelines, enforce log redaction and backup controls |

**Deleting a Secret object from the API does not erase copies inside running Pods, memory, logs, or backups.** To stop credential usage, revoke it at the **system that issues or validates the credential**.

### 10.3. External Secret Managers Do Not Eliminate All Risks

Systems like Vault or cloud secret managers handle versioning, rotation, auditing, and dynamic credentials. A controller/operator can **sync** those values into Kubernetes Secrets. When doing so:

- Synced Secrets still exist as Kubernetes API objects and can reside in etcd.
- Kubernetes RBAC, encryption at rest, and backup controls **still apply**.
- If apps fetch secrets directly from an external vault instead of syncing to the API, etcd exposure changes, yet workload identity, tokens, networking, caching, and availability still need management.

Never market a Secret-syncing tool as replacing all other security layers. Specific architecture determines where data resides.

## 11. Safe RBAC Practice Using Completely Dummy Secrets

This lab demonstrates two concepts: a Role permitting **reading one named Secret** and a Pod mounting a Secret even when its ServiceAccount **lacks API `get secrets` permission**. **Never use real credentials, and never print Secret values to screens or logs.**

### 11.1. Check Cluster and Permissions Before Starting

~~~bash
kubectl config current-context
kubectl get namespace secret-security-lab
kubectl auth can-i create namespaces
~~~

`get namespace` may return `NotFound` if it does not exist yet, which is normal. Continue only when the context points to an **authorized test cluster**, the namespace name is unclaimed by others, and you hold creation rights.

~~~bash
kubectl create namespace secret-security-lab
kubectl auth can-i create secrets -n secret-security-lab
kubectl auth can-i create roles -n secret-security-lab
kubectl auth can-i create rolebindings -n secret-security-lab
kubectl auth can-i create serviceaccounts -n secret-security-lab
kubectl auth can-i create pods -n secret-security-lab
~~~

If `Forbidden` appears, never grant yourself admin rights. Study the manifests and ask an admin for an **isolated test namespace with minimal permissions**, or stop the hands-on steps.

### 11.2. Create a Dummy Secret

Save `fake-secret.yaml`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-app-credentials
  namespace: secret-security-lab
  labels:
    purpose: education-only
type: Opaque
stringData:
  username: demo
  password: FAKE_ONLY_NOT_A_PASSWORD
~~~

Commands:

~~~bash
kubectl apply -f fake-secret.yaml
kubectl -n secret-security-lab get secret demo-app-credentials
~~~

**PASS:** The Secret appears in the lab namespace; `get secret` requires neither `-o yaml` nor decoding data. Data in this file is completely dummy, included purely to learn manifest structure, with no access to any real system.

In production, **never put real passwords under `stringData` in repository manifests**. Use your organization's approved secret provisioning workflow.

### 11.3. Create ServiceAccounts with a Narrow Role

Save `secret-rbac-demo.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: secret-security-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api-secret-reader
  namespace: secret-security-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: secret-security-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-app-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-read-one-secret
  namespace: secret-security-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: secret-security-lab
roleRef:
  kind: Role
  name: read-one-secret
  apiGroup: rbac.authorization.k8s.io
~~~

Apply:

~~~bash
kubectl apply -f secret-rbac-demo.yaml
kubectl -n secret-security-lab get serviceaccounts
kubectl -n secret-security-lab get role read-one-secret
kubectl -n secret-security-lab get rolebinding audit-reader-read-one-secret
~~~

Explanation:

- `audit-reader` is bound to a Role allowing `get` on **one** Secret.
- `no-api-secret-reader` has no RoleBindings created by **this lab**; remember permissions could still exist from other cluster bindings.
- `automountServiceAccountToken: false` prevents Pods using the ServiceAccount from getting default API tokens mounted unless overridden elsewhere. It **does not block Secret volumes** declared in the Pod spec.
- If an app genuinely needs to **call the API** as `audit-reader`, proper tokens/identities must be provisioned; in this lab we only inspect manifests and authorization without fetching Secret values from inside a Pod.

### 11.4. Verify Permissions Using Impersonation When Permitted

~~~bash
kubectl auth can-i get secret/demo-app-credentials \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
kubectl auth can-i list secrets \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
kubectl auth can-i get secret/demo-app-credentials \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:no-api-secret-reader
~~~

On a cluster with no extra grants, expected results are **yes, no, no** respectively. `--as` **requires impersonation rights** for the caller. If denied, the API returns `Forbidden` and you should note `BLOCKED: impersonation`, never asserting the subject's RBAC status from the caller's missing permission.

**Never run `kubectl get secret ... -o jsonpath='{.data.password}'` on real data** just to prove a Role works. Audit permissions using authorization reviews/audits without extracting contents.

### 11.5. Pod Mounts a Secret Volume Even Without `get secrets`

Save `secret-mount-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-mount-demo
  namespace: secret-security-lab
  labels:
    purpose: education-only
spec:
  serviceAccountName: no-api-secret-reader
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: credentials
          mountPath: /run/credentials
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
        secretName: demo-app-credentials
        items:
          - key: username
            path: username
          - key: password
            path: password
~~~

Apply and **check only filenames/permissions**, never printing values:

~~~bash
kubectl apply -f secret-mount-demo.yaml
kubectl -n secret-security-lab wait --for=condition=Ready pod/secret-mount-demo --timeout=120s
kubectl -n secret-security-lab exec secret-mount-demo -- ls -la /run/credentials
kubectl -n secret-security-lab describe pod secret-mount-demo
~~~

**PASS:** the mount exists with files `username` and `password` (entries may appear as symlinks in volume projection). The Pod needed no automounted API token for kubelet to project Secret files. Anyone with `create pods` permission can craft another Pod consuming this Secret; that is the **indirect** read path that workload permissions and admission must defend.

**Do not run `cat /run/credentials/password` in this lab**, even though values are dummy: practice checking **permissions and metadata** without displaying sensitive values. With distroless images or Pods banning `exec`, inspect mount status and Events per authorized workflows rather than weakening production security.

### 11.6. Interpreting Results Accurately

| Observation | What It Proves | What It Does **Not** Prove |
| --- | --- | --- |
| `auth can-i get secret/demo-app-credentials` → yes for `audit-reader` | RoleBinding permits that specific API action | Does not prove other Secrets are safe from other bindings |
| `auth can-i list secrets` → no for `audit-reader` | Lab Role does not grant `list` | Does not prove the principal lacks indirect read paths |
| Pod mounts Secret cleanly under `no-api-secret-reader` | Kubelet projects Secret volumes for valid Pods | Does not mean the app has Kubernetes API `get secrets` rights |
| Secret mounted without printing values | File metadata can be verified safely | Does not prove etcd encryption at rest is enabled |

### 11.7. Why This Lab Does Not Enable Encryption at Rest

Encryption at rest is a **control plane configuration** requiring key/KMS governance and API server compatibility; editing it solely for a lab exercise risks breaking an entire cluster. Hence this exercise **neither alters `kube-apiserver`, reads etcd directly, nor creates snapshots holding real data**.

For encryption and backups, practical verification means **reviewing approved configuration/runbook evidence** alongside platform administrators and rehearsing restores in an isolated environment they prepare—never guessing configuration from `kubectl get secret`.

## 12. Operating Secrets Safely in Deployments, Jobs, and CronJobs

Secrets are typically consumed in three ways:

| Pattern | Example | When Secret Changes | Main Risk |
| --- | --- | --- | --- |
| Secret volume | `volumes[].secret.secretName` | File updates per kubelet sync for normal mounts | Readable by container mounting it; app must reload |
| `env.valueFrom.secretKeyRef` | DB password via env var | Running process does not auto-update | Leaks via logs/diagnostics; requires rollout |
| App reads via Kubernetes API | Client calls `get secret` | Depends on watch/poll and caching | Requires direct RBAC, widening attack surface |

Beyond these paths, CSI drivers or external secret managers may deliver Secrets via custom mechanics. Know whether data is **synced into the Kubernetes Secret API** so you assess etcd/backup risks accurately.

### 12.1. Supply Only to Containers That Need It

Multi-container Pods often run an app alongside a logging sidecar. If the sidecar **does not need** the DB password, do not mount the Secret into the sidecar just for manifest uniformity. Each container has its own `volumeMounts`; mount Secrets strictly in containers that need them.

Secret volumes support selecting keys via `items`, narrowing which files appear inside the container. However, if a principal has API `get` permission on the whole Secret, they can still read remaining keys. **Filtering `items`** protects the container's file surface, not key-level API RBAC.

### 12.2. Stopping an Application Does Not Revoke Tokens

Scaling a Deployment to 0 or deleting a Pod does not invalidate tokens that already escaped into logs or backups. If a token is long-lived, anyone holding a copy can keep using it outside the cluster until it expires or is revoked.

For workload identities, prefer **short-lived tokens with tight audience/scopes** rotated automatically where supported. For static passwords, maintain rotation schedules, impact checks, and revocation at the issuing source.

### 12.3. Secrets in Short-Lived Jobs Still Need Protection

A Job running for only seconds can write credentials to logs or exfiltrate data outside the cluster. TTL cleanup of completed Jobs/Pods **does not erase** centralized logs, backup objects, or leaked credentials.

For CronJobs, scope ServiceAccount rights per task; avoid granting namespace-wide `get secrets` to every batch job merely because they share a namespace. When Secrets are shared, audit Pod creation/`exec` permissions and how job templates reference them.

## 13. Troubleshooting Permission, Encryption, and Backup Failures

### 13.1. Classifying Failures by Layer

| Symptom | Root Cause Layer | Safe Investigation Path |
| --- | --- | --- |
| `Forbidden` reading Secret via API | RBAC or authentication/impersonation | `kubectl auth can-i`, RoleBindings, and audit logs |
| Pod `ContainerCreating` with `FailedMount` | Secret missing, wrong namespace/key, kubelet or admission | `describe pod`, Events, Secret metadata |
| Pod runs yet app says file missing | Wrong `secretName`/`items`/`mountPath`; volume not mounted as expected | Pod spec, file path, Events |
| App uses old password after Secret update | Env var or `subPath` does not update, or app did not reload | Secret consumption method and rollout workflow |
| API server cannot read some Secrets after encryption change | Provider/key/KMS or API server config mismatch | Admin-reviewed control-plane logs/KMS health, key rollback plan |
| Backup fails to restore | Missing key/KMS, corrupt snapshot, version mismatch, wrong workflow | Backup integrity, runbook, isolated restore drill |
| Secret leaked in logs | App prints values or excessive debug logging | Log redaction, incident response, credential rotation |
| Pod mounts Secret despite SA lacking `get` | Kubelet mounts volumes per Pod spec; broad workload creation rights | Pod/Deployment RBAC, admission, namespace boundary |
| etcd encryption on yet YAML export readable | API returns plaintext data to authorized principals | Difference between API authorization and storage encryption |
| Restored old data fails to authenticate | External credentials already rotated/revoked | Reconcile with secret manager version; rotate/sync |

### 13.2. Metadata-First Observation Commands

~~~bash
kubectl config current-context
kubectl -n NAMESPACE_NAME get secret
kubectl -n NAMESPACE_NAME get rolebindings
kubectl -n NAMESPACE_NAME get roles
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.lastTimestamp
kubectl auth can-i get secrets -n NAMESPACE_NAME
kubectl auth can-i create pods -n NAMESPACE_NAME
~~~

**Tabular `kubectl get secret`** shows names, types, and key counts without opening values. For deeper inventory, use approved tooling exporting rotation status/metadata rather than dumping `data` from all Secrets.

For volume failures, `describe pod` and Events reveal missing Secrets/keys without printing values. For auth failures, verify credential versions and delivery paths—never paste passwords into chat or tickets.

### 13.3. When Storage Encryption Recovery Fails

If a batch of Secrets becomes unreadable after changing keys/KMS:

1. **Halt further changes**, keeping old config/keys intact per runbook.
2. Check every API server's status, provider order, KMS plugin/endpoint, and KMS audits.
3. Distinguish decryption errors from RBAC/admission denials or storage outages.
4. Never mass-delete and recreate Secrets before assessing data recovery feasibility and blast radius.
5. Execute rollback/remediation per control plane admin procedures.

Never edit encryption config files or run raw etcd commands in production based solely on this lesson; those high-risk operations require authorization, peer review, and verified recovery snapshots.

## 14. Security Design Scenarios

### 14.1. A Dashboard Only Needs to List Secret Names?

If a dashboard holds `list secrets`, it receives `data` from the API too. That permission **is not equivalent to viewing a list of names**. A safer approach is a backend controller/API returning **filtered metadata** under reviewed authorization, or reading non-secret config references/labels. Never open `list secrets` broadly just to show an item count in a UI.

### 14.2. A Team Can Create Deployments Without `get Secret`

They can modify a Pod template to mount Secrets into containers they control if namespace/admission allows it. Thus **blocking API `get Secret` alone is insufficient**. Restrict workload modification rights, separate namespaces, use admission policies constraining allowed Secret mounts, and audit Pod template changes.

### 14.3. Cluster Has KMS Enabled, Yet Snapshots Are Widely Shared

If snapshots hold ciphertext, downloaders cannot immediately decrypt them while KMS keys stay protected. Even so, snapshots remain sensitive assets: they contain metadata, unencrypted resource types, and offline attack value when paired with leaked keys/configs or other backups. Enforce **separate** backup encryption, ACLs, offsite retention, and audits—never use KMS as an excuse to share snapshots broadly.

### 14.4. Restoring a Database While Secrets Are Older

Restoring a PVC/database to time T while restoring etcd Secrets to time T−1 creates mismatched credentials. If the target system already rotated keys, reconcile with the secret manager and verify the current identity. Never force a database back to an old password just to match an unverified snapshot.

### 14.5. Secret Deleted from Git Yet Still in History

Deleting a file in a new commit does not remove copies in Git history, forks, CI artifacts, or caches. If real credentials were ever committed, treat them as **compromised**: rotate/revoke, audit exposure scope, and clean repository history per security procedures. Encrypting the file in a newer commit does not invalidate the old credential.

### 14.6. Pod No Longer Running, So Is It Safe?

Not necessarily. The Secret may have been copied into env, memory, tmp files, logs, or crash dumps. Check credential lifetimes and where data may have escaped, tighten node/runtime controls, and revoke when necessary.

## 15. Applied Exercises

1. A Secret contains `data.password: ZmFrZQ==`. Why does that base64 string not prove encryption at rest? What evidence must you ask administrators for to verify it?
2. A Role grants `list` but not `get` on `secrets`. Is that safe if you only want users to see Secret names? Why or why not?
3. A ServiceAccount lacks `get secret`, yet its Pod mounts a Secret volume cleanly. Is that an RBAC bug? Who retrieves the data for the Pod?
4. A user holds `create deployments` in a namespace containing DB credentials. Why are they still a sensitive principal despite lacking `get secrets`?
5. A cluster has three API servers; two use a new provider key while one was not updated. What risks arise?
6. Why does merely changing the encryption key on API servers fail to convert all stored Secrets to the new ciphertext? What must happen before dropping the old key?
7. Why shouldn't encryption keys and etcd snapshots live in the same backup location under identical access controls? Conversely, what risk arises if the key is completely lost?
8. An app consumes a Secret via environment variables. After the Secret object updates, the process keeps using the old password. Why, and what must be done?
9. A log collector starts shipping HTTP `Authorization` headers into log storage. Does Secret RBAC stop people from reading those tokens in logs? What controls are needed?
10. A Job uploads an artifact and crashes before exiting `0`. If retried with credentials from a Secret, what business risks arise and how do you mitigate them?
11. Why does a successful etcd backup restore not guarantee applications can log into dependent systems after credential rotation?
12. An organization uses an external secret manager syncing into Kubernetes Secrets. Can they skip Kubernetes encryption at rest and RBAC?
13. If an identity loses `get secrets` permission today, do values it read last week automatically vanish or stop working?
14. List at least five **metadata** fields safe to include in a Secret audit report without revealing secret values.

### Answer Hints

- **Q1:** base64 is encoding; ask admins for encryption config/provider order, covered resources, KMS config, and storage security verification.
- **Q2:** no; `list` returns object bodies including `data`, so use filtered metadata inventory mechanisms instead.
- **Q3:** no; kubelet mounts Secret volumes for valid Pods without the app needing direct API `get`.
- **Q4:** they can edit Pod templates to mount Secrets, making workload rights an indirect read path.
- **Q5:** inconsistent config causes unreadable records or failed requests across API servers; deploy config uniformly.
- **Q6:** only newly written objects use the top provider; run a controlled rewrite/re-encrypt pass while keeping the old key readable until verified.
- **Q7:** losing key–ciphertext separation weakens encryption; losing required keys renders backups unrestorable.
- **Q8:** env is frozen at container startup; perform controlled rollout/restarts, ensure the target system accepts the new credential, then revoke the old one.
- **Q9:** no; logs are a separate copy; block header logging, redact, restrict log access, and rotate leaked tokens.
- **Q10:** retries can produce duplicate outputs; use idempotency keys, transactions/conditional writes, and operational logging.
- **Q11:** restored Secrets may no longer match current DB/API passwords; check versions and reconcile with the credential source.
- **Q12:** not when synced into native Kubernetes Secrets; the API, etcd, and backups still store them.
- **Q13:** no; revoke/rotate the real credentials at the target systems and audit leaked copies.
- **Q14:** name, namespace, type, `resourceVersion`, non-sensitive labels, owner, creation timestamp, config version, rotation timestamp, and aggregated access counts—never `data` or tokens.

## 16. Pre-Production Secret Protection Checklist

| Verification Item | Expected Evidence |
| --- | --- |
| Secrets absent from Git/logs in plaintext or base64 | Pipeline secret scanning, manifest reviews, and CI artifact checks |
| Direct read RBAC minimized | Roles scoped with `resourceNames` where appropriate; no broad `list/watch` |
| Pod/Deployment creation/edit rights evaluated | Audited indirect Secret read paths via workloads |
| Exec/debug access controlled | Appropriate RBAC on `pods/exec`, ephemeral containers, and node/runtime access |
| Secrets mounted only in needed containers | Reviewed Pod `volumeMounts`, `secretKeyRef`, and key selections |
| Short-lived, scoped workload tokens | ServiceAccount token projection, audience, expiration, rotation |
| Encryption at rest enabled per policy | Consistent API server/provider/KMS configuration evidence |
| Key lifecycle governed | Rotation/re-encryption, key backups, KMS recovery, and audits |
| Backups protected independently | Encryption, ACLs, retention, immutability/offsite storage, and audits |
| Restores tested in isolation | Restored Secrets/keys, verified credentials, and app readiness |
| Secrets excluded from audits/logs | Audit policy avoids raw sensitive payloads; app log redaction verified |
| Credential rotation and incident response plans | Source revocation, rollouts, and auditing old copies |
| Clear external secret source of truth | Documented where secrets originate, sync, and replicate |
| Storage/etcd/KMS admin duties separated | No single principal trivially reads both backups and keys |
| RPO/RTO measured, not just written on paper | Rehearsed restore drills with verified results and owners |

## 17. Lab Cleanup Without Affecting Other Data

After the lab, inspect the `secret-security-lab` namespace **you created**, ensuring it holds only dummy data:

~~~bash
kubectl -n secret-security-lab get pods
kubectl -n secret-security-lab get secrets
kubectl -n secret-security-lab get serviceaccounts
kubectl -n secret-security-lab get roles,rolebindings
~~~

Delete only **specific lab objects** when nobody else uses them:

~~~bash
kubectl -n secret-security-lab delete pod secret-mount-demo --ignore-not-found
kubectl -n secret-security-lab delete rolebinding audit-reader-read-one-secret --ignore-not-found
kubectl -n secret-security-lab delete role read-one-secret --ignore-not-found
kubectl -n secret-security-lab delete serviceaccount audit-reader no-api-secret-reader --ignore-not-found
kubectl -n secret-security-lab delete secret demo-app-credentials --ignore-not-found
~~~

If the namespace is exclusively for this lab and verified free of out-of-scope resources:

~~~bash
kubectl delete namespace secret-security-lab
~~~

Deleting a namespace destroys all namespaced resources inside it, not just Secrets. Never run it on a shared namespace. Deleting the dummy Secret in this lab **is not how real credentials are revoked**: real credentials require revoking/rotating at the issuing system and cleaning copies across logs, backups, and Pod runtimes per policy.

## Key Takeaways

**A Kubernetes Secret requires defense in depth, and is not "encrypted data" merely because `data` is base64.** RBAC must restrict `get/list/watch` as well as Pod/Deployment/`exec` controls that open indirect read paths. Encryption at rest protects storage representation in etcd via API server/KMS configuration, **without hiding data from principals authorized by the API**; key rotation must include re-encryption workflows while preserving restore capability. Etcd snapshots, exports, logs, and app backups need **independent encryption, access controls, retention, and isolated restore testing**. When a credential leaks, revoke it at the target system—do not merely delete the Secret or rotate storage encryption keys. Combining least privilege, namespace/identity isolation, key management, copy controls, and recovery drills is the foundation for safely operating stateful and sensitive Kubernetes workloads.
