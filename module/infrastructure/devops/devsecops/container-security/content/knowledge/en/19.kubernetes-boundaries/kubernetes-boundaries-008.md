# Protecting Cluster Configuration Data and Secrets

> **Chapter:** Kubernetes Boundaries  
> **Lesson:** Protecting Cluster Configuration Data and Secrets  
> **Context:** `DEVSECOPS_CONTAINER_SECURITY` — container security across build, image distribution, SBOM/vulnerability scanning, registry management, Linux privilege limits, Pod/Kubernetes configuration, secrets, and runtime monitoring. This lesson focuses on **configuration data and secrets across both the control plane and nodes**: the boundaries Kubernetes protects and the boundaries you must design yourself.

## 1. Scenario: Secret Read Permission Is Blocked, Yet an App Can Still Expose Secrets

Suppose cluster `shop-prod` runs two services: `orders-api` needs database credentials, while `reporting-api` needs only an internal URL. An operator puts both the URL and database password into a ConfigMap because “only Pods in this namespace can read it.” Meanwhile, a developer account has permission to create Pods but cannot `get secrets`; that user could try launching a workload to read Secrets kubelet is asked to mount for the new Pod. In another scenario, an application compromised via RCE can still read mounted Secrets even when its ServiceAccount lacks permission to read Secrets via the Kubernetes API.

**Three key conclusions:**

1. **A ConfigMap is not a secret store.** It is intended for non-sensitive configuration; base64 is not encryption.
2. **API RBAC does not automatically restrict which files a running process can read.** Allowing Pod creation/Secret mounts, `pods/exec`, `hostPath`, and node access are separate paths that must be evaluated.
3. **Kubernetes Secrets do not guarantee safety everywhere on their own.** You must govern where they are issued, stored in etcd, transmitted to kubelet, mounted in Pods, logged, backed up, tokenized, rotated, and handled during incidents.

In this lesson, “cluster secrets” encompass Kubernetes Secrets, ServiceAccount tokens, TLS keys/certificates, registry pull credentials, KMS keys, admin kubeconfigs/credentials, sensitive admission controller/operator data, and related backups.

### Learning Objectives

After this lesson, learners will be able to:

- Classify public vs. sensitive configuration and choose the right mechanism among ConfigMap, Secret, projected tokens, CSI, or an external secret store.
- Trace Secret flow from **client/API server → etcd → kubelet → volume/process**, identifying who can read data at each stage.
- Distinguish base64 encoding, TLS in transit, encryption at rest, KMS envelope encryption, and source encryption in Git.
- Design RBAC, ServiceAccounts, `pods/exec`/`create pods` restrictions, admission policies, and mount constraints.
- Understand the impact of Node authorizer/NodeRestriction, node root privileges, kubelet, and CSI/External Secrets operators.
- Configure a non-root Pod with scoped ConfigMap and Secret volumes, verifying file readability without printing secret values.
- Perform negative tests against API read permissions and Pod Security policies, distinguishing genuine denials from insufficient impersonation rights.
- Plan rotation, recovery, auditing, secret-leak detection, and lifecycle cleanup when deleting workloads.

**Lab prerequisites:** `kubectl`, a **test** Kubernetes cluster with Linux nodes, permissions to create namespaces/Pods/Roles/Secrets, and pullable BusyBox. Labs use **strictly fake** strings; never touch production Secrets or ask to read etcd directly.

## 2. Classify Data Before Choosing a Kubernetes Object

| Category | Examples | Typically Appropriate Storage/Delivery | Required Controls |
| --- | --- | --- | --- |
| Non-sensitive configuration | Feature flags, public endpoints, timeouts | ConfigMap, reviewed image config | RBAC, Git review, integrity, and audit |
| Internal yet potentially sensitive config | Admin endpoints, tenant mappings, internal hostnames | Access-restricted ConfigMap or separate config system per classification | API read permissions, logs, backups, policy |
| Authentication secrets | Database passwords, API tokens, client private keys | Protected Kubernetes Secret or external secret store/CSI | RBAC, encryption at rest, issuance, TTL/rotation |
| Short-lived workload identities | Projected ServiceAccount tokens, SPIFFE SVIDs | TokenRequest/projected volume or workload identity provider | Audience, expiry, identity binding, and rotation |
| Registry credentials | `kubernetes.io/dockerconfigjson`, pull tokens | Secret/identity integration for `imagePull` | Read-only scope, TTL, namespace isolation |
| Infrastructure control keys | Etcd client keys, kubelet credentials, CA signing keys, KMS authority | Dedicated key store / hardened nodes | Never distribute to app Pods; privileged admin governance |
| Operational evidence | Audit logs, snapshots, backups, crash dumps | Encrypted central store with ACLs and retention | Redaction, access logging, lifecycle deletion |
| Ephemeral scratch data | Non-sensitive temp files/caches | Bounded `emptyDir`/tmpfs or scoped writable dir | File permissions, TTL, memory/ephemeral limits |

**Principle:** classify by the impact if read, modified, or disclosed—not by object name. A ConfigMap holding a password remains a secret exposure risk even if named `safe-settings`. A Secret holding non-sensitive strings still consumes Secret permissions/storage; avoid misusing the abstraction.

## 3. Flow and Trust Boundaries of a Kubernetes Secret

```mermaid
flowchart TB
    D["Developer / CI / GitOps / secret issuer"] -->|"Kubernetes API HTTPS, credentials"| A["kube-apiserver"]
    A -->|"AuthN → AuthZ → Admission"| E["etcd (storage at rest)"]
    E -->|"API server reads authorized data"| A
    A -->|"TLS, Node identity, API read"| K["kubelet on Pod-assigned node"]
    K -->|"Secret volume projection / env injection"| P["Container process"]
    P -->|"API/DB authentication"| X["External service"]
    O["Ops / backup / admin / operators"] -->|"Alternate access paths"| A
    O -. "Backup, snapshot, node admin" .-> E
    N["Host OS / root / runtime / CSI plugin"] -. "Node / mount control" .-> K
    N -. "Filesystem or process access" .-> P
```

Who can access at each layer:

| Layer | Primary Control Mechanism | Who Can Still Expose Data at This Stage? |
| --- | --- | --- |
| Creator/updater | Repo permissions, CI roles, OIDC, API authentication | Anyone editing Git, CI secrets, or pipeline logs |
| API server | RBAC/authorizers, admission, auditing | Cluster-admin/privileged API identities, leaked tokens |
| Etcd | `EncryptionConfiguration`/KMS, storage ACLs, TLS, backups | Etcd/storage admins or anyone obtaining keys/backups |
| Kubelet | Node identity, Node authorizer/NodeRestriction, local filesystem controls | Node root/host compromise or misconfigured kubelet API |
| CSI/secret operator | `SecretProviderClass`/issuer auth, controller/daemon permissions | Overly privileged operator/CSI identity |
| Container runtime | PodSpec `securityContext`, mounts, namespaces | Workload reading mounted Secret; host socket compromise |
| Application | File permissions, memory, access control, redaction | RCE, log leaks, debug endpoints, crash dumps |
| External system | Credential scope, auth policies, TTL/revocation | Stolen credentials remain usable even while K8s is intact |

There is no single silver-bullet lock. **A Secret encrypted in etcd must still be decrypted for the API server and authorized workloads**, and any process able to read that credential can copy it. Configuration data security is the result of continuous layered boundaries.

## 4. ConfigMaps: Configuration Data, Not Secrets

A ConfigMap stores `data` (string map) or `binaryData` (binary values encoded in the API). Common uses:

- Non-sensitive config documents such as log levels, worker concurrency, and feature flags.
- Config files mounted into Pods or injected as environment variables.
- Distributing configuration across replicas in a namespace alongside rollout/deployment management.

Example containing public data only:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  namespace: shop
data:
  LOG_LEVEL: "info"
  FEATURE_RECEIPTS: "enabled"
  INTERNAL_API_PORT: "8080"
```

**What not to do:**

```yaml
# INCORRECT CONFIGURATION: for risk analysis only, DO NOT apply.
apiVersion: v1
kind: ConfigMap
metadata:
  name: insecure-settings
data:
  DB_PASSWORD: "real-password-would-be-here"
  JWT_SIGNING_KEY: "private-signing-material"
```

Even with namespace RBAC, ConfigMaps do not carry “secret” semantics and may receive broader read access or end up in logs, snapshots, and Git. Encrypting ConfigMaps at the etcd layer, if enabled, **does not turn them into Secrets**: any identity with API read permission still receives plaintext.

### 4.1. Configuration Can Be Tampered with to Cause Incidents

ConfigMaps are usually less confidential, yet **integrity is critical**. An attacker with write permission on config can:

- Point the app's upstream endpoint to an attacker-controlled server.
- Enable debug logging that leaks tokens, disable TLS checks, or flip authorization feature flags.
- Change config paths to load untrusted plugins/scripts.
- Break application startup or trigger DoS via memory, timeout, or worker limits.

Therefore enforce controlled RBAC `update/patch`, GitOps reviews, auditing, and drift monitoring. `immutable: true` ConfigMaps are an option for rarely changing config, though updating them requires **a new object/name and a planned rollout**.

## 5. Kubernetes Secrets: Format, Limits, and Misconceptions

A Secret is an API object storing data intended for protected distribution to Pods or authorized consumers. Two common ways to supply data:

- `data`: values are **base64** strings, not ciphertext.
- `stringData`: plaintext strings converted by the API server into `data` upon receipt.

Example **using a strictly dummy value**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: boundary-secret-lab
type: Opaque
stringData:
  api-key: "LAB-ONLY-NOT-A-REAL-CREDENTIAL"
```

**Never put real secrets in unencrypted Git YAML, `--from-literal` CLI arguments, shell history, or CI logs.** With client-side `kubectl apply`, annotations storing prior applied configuration (such as `kubectl.kubernetes.io/last-applied-configuration`) can retain the original `stringData`; that is another reason never to pass real secrets in demo files or commands. Real secrets should come from managed secret stores, encrypted Git controllers, CSIs, or trusted issuers with auditing.

### 5.1. Base64 Provides Zero Confidentiality

```bash
printf '%s' 'LAB-ONLY-NOT-A-REAL-CREDENTIAL' | base64
```

Anyone holding a base64 string can decode it. Base64 in the API represents arbitrary bytes; it **does not** protect against exposure in manifests, audit responses, backups, shell transcripts, or etcd. TLS and encryption at rest are completely separate layers.

### 5.2. Secret Types and Security Implications

| Type | Purpose | Special Considerations |
| --- | --- | --- |
| `Opaque` | Arbitrary app key/value pairs | Reader scope, TTL, rotation, never bake into images/logs |
| `kubernetes.io/tls` | TLS certificates and private keys | Key rotation, certificate chains, mount permissions, and reload |
| `kubernetes.io/dockerconfigjson` | Registry auth credentials | Pull-only where needed; avoid push/admin tokens |
| `kubernetes.io/basic-auth` | Username/password | Password lifecycle, scopes, phishing/logs |
| `kubernetes.io/ssh-auth` | Private SSH keys | Avoid placing unbounded long-lived keys in Pods |
| `kubernetes.io/service-account-token` | Legacy long-lived tokens to restrict | Prefer projected bound tokens with short TTL and audience |

API server schema validation for specific Secret types **does not prove the credential is unexpired, properly scoped, unleaked, or compliant with external policy**.

### 5.3. Namespace and Object Limits

Secrets are namespaced objects; Pods using a Secret volume normally reference Secrets in the **same namespace**. This does not make a namespace a VM-equivalent boundary: actors with Pod creation, exec, RoleBinding edits, or node/CSI control must still be evaluated. Moreover, Secrets are unsuitable for hundreds of megabytes of data or logs; the API enforces object size limits and large data belongs in appropriate storage.

## 6. Three Data States: At Rest, in Transit, and in Use

| Stage | What Must Be Protected? | Appropriate Mechanisms | False Inferences to Avoid |
| --- | --- | --- | --- |
| **At rest** in etcd | Secrets/API objects on disk and snapshots | `EncryptionConfiguration`/KMS, etcd disk encryption, backup encryption, ACLs | “Base64 is encryption” |
| **In transit** | Client ↔ API server; API server ↔ etcd; kubelet ↔ API server; CSI ↔ provider | TLS/mTLS, hostname verification, node identity, network ACLs | “One segment uses HTTPS so all segments are encrypted” |
| **In use** inside Pod/node | Mounted Secret files, env vars, process memory, caches, logs | Least privilege, file modes, hardening, workload isolation, TTL/revocation, log redaction | “Data is encrypted in etcd so RCE cannot read it” |

For high-value secrets, also design **identity issuance**: rather than distributing long-lived credentials, issue short-lived tokens/signed requests via Workload Identity, OIDC/STS, mTLS/SPIFFE, or dynamic secret brokers. That limits impact **if** a credential is copied.

## 7. API Server: Authentication, Authorization, and Admission for Sensitive Data

### 7.1. RBAC Constrains API Actions

A Role can allow a ServiceAccount to read one specific ConfigMap while denying Secrets:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: settings-reader
  namespace: boundary-secret-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-settings"]
    verbs: ["get"]
```

`resourceNames` restricts `get` by object name. For `list`/`watch`, `resourceNames` interacts with field selector requirements; never blindly grant `list`/`watch` assuming it filters to that single object. Use `get` when sufficient.

Permissions to classify as **highly sensitive**:

- `get/list/watch secrets`: directly reads Secret data when permitted.
- `create/update/patch secrets`: alters credentials trusted by workloads, potentially steering app behavior.
- `create pods` and ability to choose ServiceAccounts, Secret mounts, init containers, or volumes: **can create an indirect access path** to Secrets in the same namespace.
- `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`: can drop an operator into an environment with mounted Secrets or access tokens.
- `create/update rolebindings`, `bind`, `escalate`, `impersonate`: can alter privilege boundaries.
- Editing admission policies, webhook configs, or namespace Pod Security labels: can weaken policy enforcement.

**Principle:** namespace/resource/verb API permissions are only one layer. Protecting mounted credentials requires controlling **who can create/modify Pods referencing that Secret and who can enter Pods to read it**.

### 7.2. Why “No `get secrets`” Is Insufficient

In Kubernetes, kubelet is authorized to access Secrets referenced by Pods it manages under the node authorization model. Someone authorized to **create Pods in a namespace** can create a Pod referencing a Secret in that same namespace (unless blocked by another admission/policy) and retrieve the file via a workload they control. Thus restricting direct `get secrets` is necessary but insufficient when Pod creation remains open.

**Mitigations:**

1. Separate namespaces along real trust boundaries; never put production Secrets in the same namespace as untrusted developer workloads.
2. Restrict creating/patching Pod templates and ServiceAccounts, exec/debug rights, and admission policy edits.
3. Add admission/authorization rules restricting **Secret references by workload identity**, rather than relying solely on container privilege policies.
4. For high-value secrets, prefer direct runtime issuance from external stores tied to identity/role, paired with isolation and short TTLs.
5. Audit which Pods mount which Secrets, who creates/edits Pods, and API `get`/`list` Secret events.

**Note:** Pod Security Standards Restricted limits host/container privileges; it **is not an ACL over Secret names**. Additional policies are needed to restrict Pods to an allowlist of Secret references.

## 8. ServiceAccount Tokens: Distinct from Application Credentials

A ServiceAccount (SA) is the Kubernetes API identity used by a Pod per configuration. When mounted, an SA token grants the ability to call the Kubernetes API within RBAC and other active authorizers.

### 8.1. Defaults and Restriction Options

When an application does not use the Kubernetes API:

```yaml
spec:
  serviceAccountName: orders-app
  automountServiceAccountToken: false
```

This avoids automatically placing a bearer token in the Pod's filesystem; it does not mean the SA ceases to exist, that the Pod lacks network reachability to the API server, or that the Pod cannot read **another mounted Secret volume**.

When an app genuinely needs the API, use tokens issued via **TokenRequest/projected ServiceAccount tokens** with appropriate audience and expiration per your Kubernetes version and issuer configuration. Kubelet manages rotation of projected tokens; the process or SDK must support reloading updated tokens.

### 8.2. Common Design Mistakes

- Binding a broad ClusterRole to a namespace's `default` ServiceAccount.
- Reusing one shared SA across apps, workers, debug tools, and operators.
- Baking SA tokens into Dockerfiles, image layers, or legacy long-lived static Secrets.
- Having apps call the API using a CI admin kubeconfig.
- Mounting tokens when apps do not call the API; logging `Authorization` headers on errors.
- Locking down API RBAC while leaving `pods/exec` or Secret mounts unrestricted.

**Separate identities:** registry pull credentials differ from API tokens; user JWTs differ from SA tokens; SPIFFE/mTLS identities differ from Pod creation rights. Never treat one identity as interchangeable with all others.

## 9. Kubelet and the Node: The “Mounted Means Readable” Boundary

Kubelet on the node reads the PodSpec from the API, fetches required Secrets/ConfigMaps for assigned Pods, and projects the data into the container environment. On Linux, Kubernetes Secret volumes are backed by memory (typically `tmpfs` on the node) in standard setups to avoid persisting Secret volumes to non-volatile disk by default.

**Do not over-infer:**

- Secret data can still reside in process memory, logs, crash dumps, swap/snapshots, or other copies depending on host configuration.
- Someone with node root or runtime control generally holds very broad visibility and control over Pods on that node.
- Kubelet, CSI node plugins, or privileged operators may read or transport data per their duties; their permissions must be governed and audited.
- If an app suffers RCE, the attacker can read Secrets accessible to that process; etcd encryption does not stop this path.
- `readOnly: true` on a Secret mount prevents writes via the mount, **not reading or exfiltration**.

### 9.1. Node Authorizer and NodeRestriction

In a properly configured cluster:

- The Node authorizer restricts node reads to objects tied to scheduled Pods and related needs.
- NodeRestriction admission restricts certain kubelet write operations, reducing a node's ability to tamper with sensitive objects or labels.
- Kubelet client certificates, serving certificates, and node credentials require controlled issuance/rotation, TLS, and network ACLs.

These two mechanisms **do not prevent a root-compromised node from reading Secrets of Pods running on it**. Place sensitive workloads onto appropriate node pools; in untrusted multi-tenant environments, evaluate stronger isolation.

### 9.2. Where Must Secret Data Never Be Placed?

Never put secrets into ConfigMaps, command-line args, debug logs, `RequestResponse` admission/audit logs, image build args, Pod annotations, metrics labels, URLs, error messages, or log-shipping tools. Avoid placing secrets in writable `hostPath` or shared `emptyDir` paths whenever possible; auxiliary memory-backed volumes still need tight permissions and TTLs.

## 10. Kubernetes Data Encryption in Etcd: What It Truly Means

**Default Kubernetes does not encrypt Secrets with an application-level key before persisting.** Secrets are often stored in etcd in a form readable by anyone accessing the storage layer unless encryption at rest is configured. Depending on distribution or managed provider, encryption may already be enabled; always verify the **actual configuration**.

### 10.1. `EncryptionConfiguration` and Provider Ordering

`kube-apiserver` can use an `EncryptionConfiguration` specifying providers for resources like `secrets`. **Control-plane admin illustration only—not a manifest for `kubectl apply`:**

```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
      - secrets
    providers:
      - kms:
          apiVersion: v2
          name: secrets-kms
          endpoint: unix:///var/run/kmsprovider/socket.sock
      - identity: {}
```

Interpretation:

- The **first** provider encrypts newly written records—here KMS v2 (when a compatible plugin is configured and healthy).
- Trailing `identity: {}` allows reading legacy unencrypted records during migration; **it is not an encryption provider**. Do not retain historical plaintext readability indefinitely once policy disallows it and migration finishes.
- Configuring this file on `kube-apiserver` requires control-plane access, the plugin endpoint, healthy KMS, key protection, and proper rollout.
- Enabling encryption configuration **does not necessarily rewrite all historical objects immediately**; existing data requires an operator-executed re-encryption plan per version docs with backup/restore testing.

**Never deploy this verbatim** without a working KMS plugin, keys, endpoint security, and tested restore capability. Passing an arbitrary random key to API server flags without HA/backup planning can render Secrets unreadable if the key is lost.

### 10.2. KMS Envelope Encryption and Key Governance

KMS helps keep master keys out of `kube-apiserver` configuration while supporting protection, rotation, and auditing per plugin/provider design. However:

- KMS does not decide which Pod can read a Secret over the API.
- Plaintext still exists when the API server decrypts and serves data to authorized consumers.
- The KMS/plugin is high-privilege infrastructure; its socket endpoint, identity, availability, and version require hardening.
- Key rotation must preserve decryption of older records during the transition window; losing keys or key backups can make a cluster unrecoverable.
- If etcd snapshots/backups predate encryption, those artifacts still require policy-compliant handling.
- **Encrypting Kubernetes Secrets does not replace encrypting PVs, node disks, CI artifacts, or object-store backups.**

### 10.3. Why `kubectl get secret` Cannot Verify Etcd Encryption

The API server returns objects **already decrypted** to authorized identities. Consequently, `kubectl get secret -o yaml` tells you nothing about whether etcd stores ciphertext or plaintext. Operators must verify encryption at the control-plane storage/config/audit layer rather than by reading Secrets from a namespace.

## 11. Encryption in Transit, TLS, and Non-Leaking Audits

Paths to verify:

1. Client/CI/GitOps ↔ Kubernetes API server over TLS with proper certificate validation.
2. API server ↔ etcd over authenticated TLS; etcd endpoints and peer traffic isolated from public access.
3. Kubelet ↔ API server with node identity and authorization policies.
4. CSI/external secret providers ↔ provider/KMS over TLS or protected channels with workload identity.
5. App ↔ database/API over TLS/mTLS and proper authz; a Secret is merely a credential, not transport encryption.

### 11.1. Audit Policies Must Avoid Recording Secret Bodies

Kubernetes audit levels are `None`, `Metadata`, `Request`, and `RequestResponse`. At `RequestResponse`, sensitive API payloads can land in audit logs. For Secrets, organizations commonly log **metadata** only to trace who accessed or modified a Secret without capturing values.

**Operator-oriented audit policy illustration:**

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets", "configmaps"]
  - level: Metadata
```

`kube-apiserver` must be configured with the audit policy and backend; this is **not** an object for `kubectl apply`. Note that audit metadata still records object names and usernames; apply proper retention/ACLs and never embed passwords in object names, labels, or annotations.

### 11.2. Commonly Overlooked Leak Locations

- CI output: never leave `set -x` enabled during token commands; secret masking misses encoded variants.
- Debugging: avoid `kubectl describe pod` or app logs printing Secrets from args/env/errors; never copy credential-bearing output into public tickets.
- API audit and webhook logs: never log whole objects containing `stringData` or `data`.
- Monitoring/tracing: strip `Authorization` headers, Secret refs, and DB passwords from spans.
- Etcd backups and GitOps history: old secret values can linger even after rotating the live Secret.

## 12. Delivering Secrets into Pods: Volumes, Env Vars, CSI, and APIs

| Mechanism | Advantages | Risks / Limitations |
| --- | --- | --- |
| **Secret volume** | Mounted strictly to containers needing it; eventual updates for projected files | Process reads files; file mode issues; `subPath` does not auto-update |
| **`env.valueFrom.secretKeyRef`** | Easy adoption for legacy apps | Environment values **do not update** when the Secret changes; prone to leak via debug/process metadata |
| **Projected SA token** | Scoped audience/expiry; kubelet rotates tokens | Requires app reload and proper RBAC; still a bearer credential |
| **External secret CSI driver** | Pulled from provider with driver-managed rotation | CSI/plugin/SA hold high rights; depends on provider/node mounts; sync-to-Secret adds a copy |
| **External Secrets Operator** | Syncs external store into Kubernetes Secrets | Often **creates copies in etcd**; operator credentials/namespace scope need governance |
| **App calls secret provider directly** | Avoids long-lived copies in Kubernetes when designed well | App must handle identity, TLS, token lifecycle, rate limits/retries |
| **Sidecar/agent writing to tmpfs** | Can rotate credentials and serve legacy file-reading apps | Shared-volume/permission risks, high-privilege agent, app reload coordination |

**No delivery mechanism is automatically the most secure in all cases.** Choose based on identity, ownership, rotation model, threat model, and ability to fail closed when credentials cannot be issued.

### 12.1. Secret Volumes and File Permissions

Pod snippet (**not a complete manifest**):

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: app
      volumeMounts:
        - name: db-credential
          mountPath: /var/run/credentials/db
          readOnly: true
  volumes:
    - name: db-credential
      secret:
        secretName: orders-db-auth
        defaultMode: 0440
```

When kubelet applies `fsGroup` to a Secret volume, group permissions allow UID 10001 to read the file; verify actual permissions on your target cluster/driver. Never use `0777` to “fix” permission errors. Sibling containers in the same Pod only read the mount directly if mounted there, yet they share Pod boundaries—never treat a Pod as a defense against a hostile sidecar.

### 12.2. Updating a Secret Does Not Mean the App Uses the New Value

- Secret volumes update **eventually** per kubelet sync intervals, with no instant update guarantee for every workload.
- Secret volumes mounted with **`subPath` do not receive automatic updates** like regular projected volumes.
- Env vars sourced from Secrets capture the value at process creation; a restart/rollout is usually required.
- Apps may cache file handles, TLS contexts, DB pools, or client tokens; explicit reload/restart and verification are needed.
- With `immutable: true` Secrets, data cannot be modified in place; create a new versioned Secret and roll out updated references.

For keys/certs, rotating a certificate does not kill already-established sessions; if key compromise is suspected, terminate active sessions and revoke access too.

## 13. Security Baseline Configuration for a Pod Reading Config and Secrets

A Linux Pod requiring no host/API privileges:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-sample
  namespace: shop
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: public-config
          mountPath: /etc/orders/config
          readOnly: true
        - name: credentials
          mountPath: /var/run/credentials
          readOnly: true
  volumes:
    - name: public-config
      configMap:
        name: orders-settings
    - name: credentials
      secret:
        secretName: orders-db-auth
        defaultMode: 0440
```

**This is a structural template**, not directly deployable: namespace, objects, and image digest must exist, and the app needs compatible writable paths if required. Protect the pipeline, registry, image signature/provenance, secrets, RBAC, app authz, and runtime/host together.

**Never mount all Secrets in a namespace**, never select credentials with wildcards, never mount private keys into sidecars that do not need them, and never grant unrestricted network egress solely because an app holds a valid credential.

## 14. Lab A — API RBAC Differs from Reading Mounted Secrets Inside a Pod

**Objective:** in a lab namespace, grant an SA permission solely to `get` a ConfigMap with **no permission to `get` Secrets**; create a Pod receiving a fake Secret via a volume and prove the process can read the file even though the SA cannot read the Secret via the Kubernetes API. This clarifies why `create pods`/mounts/exec must be reviewed independently.

**Safety limits:** `boundary-secret-lab` and `LAB-ONLY-NOT-A-REAL-CREDENTIAL` are strictly training data. Never run against production namespaces or use real credentials. Users need permission to create namespaces, Roles/RoleBindings/Pods/Secrets in a lab cluster; impersonation RBAC tests may require separate permissions.

### Step 1 — Create a Dedicated Namespace and Enable Pod Security Restricted

```bash
kubectl create namespace boundary-secret-lab

kubectl label namespace boundary-secret-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace boundary-secret-lab --show-labels
```

If the namespace already exists or belongs to someone else, **do not alter its labels**; use an authorized dedicated lab namespace. Restricted namespaces block dangerous kernel/host privileges, yet **do not** restrict which Secret names a Pod may reference.

### Step 2 — Declare the ConfigMap, Fake Secret, SA, and Minimal RBAC

Save as `lab-config-and-rbac.yaml` **on the lab workstation**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: boundary-secret-lab
data:
  mode: "safe"
  service-url: "https://orders.example.invalid"
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: boundary-secret-lab
type: Opaque
stringData:
  api-key: "LAB-ONLY-NOT-A-REAL-CREDENTIAL"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: boundary-secret-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: only-lab-settings
  namespace: boundary-secret-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-settings
  namespace: boundary-secret-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: boundary-secret-lab
roleRef:
  kind: Role
  name: only-lab-settings
  apiGroup: rbac.authorization.k8s.io
```

Apply using dummy data only:

```bash
kubectl apply -f lab-config-and-rbac.yaml

kubectl -n boundary-secret-lab get \
  configmaps,serviceaccounts,roles,rolebindings
```

**Expected:** objects created with dummy Secret string. Do not run `kubectl get secret -o yaml` or print `api-key` to the terminal, even though the lab value is meaningless. Practice the **never print secrets** habit from the start.

### Step 3 — Verify API Permissions of the SA

Run only with a test account authorized to **impersonate** the ServiceAccount:

```bash
kubectl auth can-i get configmap lab-settings \
  --as=system:serviceaccount:boundary-secret-lab:config-reader \
  -n boundary-secret-lab

kubectl auth can-i get secret lab-credentials \
  --as=system:serviceaccount:boundary-secret-lab:config-reader \
  -n boundary-secret-lab

kubectl auth can-i create pods \
  --as=system:serviceaccount:boundary-secret-lab:config-reader \
  -n boundary-secret-lab
```

**Expected on a clean lab cluster with no extra bindings:** `yes`, `no`, `no`. If the command returns `Forbidden: cannot impersonate`, **that reflects missing tester privileges**, not a “no” answer about the SA. If an unexpected `yes` appears, inspect other ClusterRoleBindings. Do not request `cluster-admin` solely to run this lab; record `NOT_RUN: impersonation permission unavailable` and continue verifying volumes in the next step.

**Key distinction:** you (the lab operator) hold permission to create Pods and Secrets; the `config-reader` SA attached to the Pod **cannot create Pods or `get` Secrets**. Kubelet is permitted to fetch Secrets referenced by an admitted Pod and present them to the process via its node path.

### Step 4 — Create a Pod Reading ConfigMap and Secret via File Mounts

Save as `lab-consumer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-consumer
  namespace: boundary-secret-lab
spec:
  serviceAccountName: config-reader
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: consumer
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: settings
          mountPath: /etc/lab-settings
          readOnly: true
        - name: private
          mountPath: /var/run/demo-secret
          readOnly: true
  volumes:
    - name: settings
      configMap:
        name: lab-settings
        defaultMode: 0444
    - name: private
      secret:
        secretName: lab-credentials
        defaultMode: 0440
```

Note: `fsGroup: 10001` pairs with mode `0440` so the non-root process can read the projected Secret where kubelet/volume permissions align. If file permissions differ on your specific cluster, investigate before changing modes.

```bash
kubectl apply --dry-run=server -f lab-consumer-pod.yaml
kubectl apply -f lab-consumer-pod.yaml

kubectl -n boundary-secret-lab wait \
  --for=condition=Ready pod/lab-consumer --timeout=120s

kubectl -n boundary-secret-lab get pod lab-consumer -o wide
```

**Expected:** the Pod runs even though the SA cannot `get secret`. This is not an RBAC bug: the app SA's API permissions are separate from kubelet's authority to fetch volumes needed by an API-admitted Pod.

### Step 5 — Inspect ConfigMap Content and Verify Secret *Presence*

```bash
kubectl -n boundary-secret-lab exec lab-consumer -c consumer -- sh -ec '
  id
  echo "ConfigMap:"
  cat /etc/lab-settings/mode
  test -r /var/run/demo-secret/api-key
  test -s /var/run/demo-secret/api-key
  echo "PASS: secret file exists and is readable (value not printed)"
  if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then
    echo "FAIL: API token was mounted"; exit 1
  fi
  echo "PASS: no automatic ServiceAccount token mount"
'
```

**Expected:** `safe` prints; the Secret file exists and is readable; no API token is auto-mounted at the standard path. Note paths can differ if cluster admission mutates or projects tokens explicitly; check the final PodSpec. Do not run `cat /var/run/demo-secret/api-key`; the exercise checks access without exposing values.

**Conclusion:** the Pod receives Secret data referenced in its PodSpec **even though its SA lacks `get secrets` API permission**. Therefore, who/which CI can create Pods, mount/exec permissions, and which Secrets coexist in a namespace are distinct boundaries requiring policy.

### Step 6 — Negative Test: Privileged Pod Blocked by PSA

Save `lab-denied-pod.yaml` (strictly for admission testing):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-denied
  namespace: boundary-secret-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Run **server-side dry-run only** without deploying a privileged Pod:

```bash
kubectl apply --dry-run=server -f lab-denied-pod.yaml
```

**Expected:** if Pod Security Admission enforces `enforce=restricted`, the server rejects the Pod. If not, check admission config, namespace labels, exemptions, and Kubernetes version. PSA pass/fail here **does not restrict** who can mount which Secret; that requires dedicated admission policies.

### Step 7 — Review the Verification Table

| Check | Expected | Evidence |
| --- | --- | --- |
| SA `get` ConfigMap by name | `yes` | Role scopes exactly to the object via API |
| SA `get` Secret | `no` | No direct API `get` permission |
| SA `create` Pod | `no` | SA is not the operator identity creating Pods |
| Pod has Secret volume | File exists and is readable | Kubelet supplies data to an admitted Pod |
| Pod auto-mounts SA token | No | Avoids providing an unneeded API token |
| Privileged Pod dry-run | Rejected | PSA Restricted enforced if cluster supports it |
| Is Secret encrypted in etcd? | **Not yet proven** | Requires control-plane/KMS evidence |
| Is file reader blocked from exfiltration? | **Not yet proven** | Requires runtime/network/identity controls |

## 15. Lab B — Updating a ConfigMap and Observing Differences from Secrets

**Objective:** understand how volume-mounted config data updates via kubelet, and how this differs from env vars, `subPath`, and Secret rotation. This lab uses the Pod from Section 14, **modifying only the public ConfigMap**—never rotating or printing credentials.

### Step 1 — Modify Non-Sensitive Config

```bash
kubectl -n boundary-secret-lab patch configmap lab-settings \
  --type=merge \
  -p '{"data":{"mode":"reviewed"}}'

kubectl -n boundary-secret-lab get configmap lab-settings \
  -o jsonpath='{.data.mode}{"\n"}'
```

**Expected:** the API server returns `reviewed`. That is the API object state; it does not guarantee the mounted file inside the container updated at the exact same instant.

### Step 2 — Observe the Projected ConfigMap Inside the Pod

```bash
kubectl -n boundary-secret-lab exec lab-consumer -c consumer -- \
  cat /etc/lab-settings/mode
```

Initially it may still show `safe`, switching to `reviewed` after kubelet syncs. If it does not update, inspect how the Pod mounts it, kubelet logs (operator-only), and propagation delay; do not assume every cluster shares the same update SLA.

**Assessment:** with a direct projected volume mount as shown, data updates eventually. If the application reads config only once at startup, a changed file still does not reload in-memory configuration.

### Step 3 — Compare Env and `subPath` Models (No Extra Pod Needed)

| Mechanism | When ConfigMap/Secret Changes | Action App Typically Needs |
| --- | --- | --- |
| Normal volume projection | File updates eventually | Reload config or reopen/reread file |
| Env var from ConfigMap/Secret | Unchanged in running process | Restart/recreate process/Pod |
| File mount via `subPath` | Does not auto-update like regular projected volumes | Roll out / recreate mount |
| Data cached in connection pools | May keep using old key/token | Reconnect/rotate and handle active sessions |

**Security takeaway:** Secret rotation must verify **consumers switched credentials**, not merely confirm the new Kubernetes object. Real systems must handle retries, dual credentials/overlap, and revoking the old credential.

### Step 4 — Clean Up Exact Lab Resources

```bash
kubectl -n boundary-secret-lab delete pod lab-consumer --ignore-not-found

kubectl -n boundary-secret-lab delete rolebinding config-reader-settings \
  --ignore-not-found
kubectl -n boundary-secret-lab delete role only-lab-settings \
  --ignore-not-found
kubectl -n boundary-secret-lab delete serviceaccount config-reader \
  --ignore-not-found

kubectl -n boundary-secret-lab delete \
  configmap lab-settings --ignore-not-found
kubectl -n boundary-secret-lab delete \
  secret lab-credentials --ignore-not-found

# Only delete the namespace if you created it and are sure
# no other users' workloads/resources exist:
# kubectl delete namespace boundary-secret-lab
```

Never run `kubectl delete secrets --all` or delete shared namespaces. The dummy lab Secret needs no revocation; for real credentials, deleting the Kubernetes object **does not replace** revoking the credential at the database or provider.

## 16. Lab C — Inspecting Encryption and Backup Configuration (Operator-Only, No Real Secret Reads)

**Objective:** answer questions that namespace-scoped `kubectl` cannot prove. Performed strictly by authorized cluster operators using configuration and metadata reviews—**never printing real Secret values or reading etcd records directly in this lab**.

### 16.1. Evidence Checklist to Collect

1. Is `kube-apiserver` configured with `--encryption-provider-config` or the distribution/managed provider's equivalent encryption mechanism?
2. Is `secrets` listed under encryption config resources; what is the **first provider** in use?
3. Do KMS v2/AES plugin config and key management have HA, lifecycle, authorization, auditing, and recovery?
4. Were Secrets written before enabling encryption migrated/rewritten into the target format?
5. Are etcd data directories, snapshots/backups, object storage, restore environments, and KMS key backups encrypted and access-restricted?
6. Do Secret copies exist in External Secrets Operator, CSI syncs, CI artifacts, caches, or observability logs?
7. Have restore tests been executed in an isolated environment, verifying restores preserve decryption capability?
8. Does the Secret audit policy avoid logging bodies, and does metadata have appropriate retention?

**Never require `kubectl get secrets -A -o yaml`, `etcdctl get /registry/secrets/...`, or decrypting private keys** to complete this lab. Those operations can leak real data into history/logs and exceed required scope.

### 16.2. Evaluating Results Across Three Levels

| Status | Evidence | Decision |
| --- | --- | --- |
| **PASS** | Etcd encryption for Secrets, provider/trust/key rotation, and backups proven; restore test passed | Allow per remaining policies |
| **UNKNOWN** | Managed cluster provides no evidence or restore report is missing | Request operator/provider confirmation; never claim secure |
| **FAIL** | Plaintext Secrets at rest where encryption is required, unmanaged KMS keys, public snapshots | Remediate and investigate exposure scope |

When a provider manages etcd/keys, request compatible configuration/attestation evidence rather than demanding control-plane root access. Never use admin credentials or disable TLS verification just to “check status” in a managed environment.

## 17. Admission Policy: Governing Secret References by Workload

Pod Security Restricted reduces host privileges, yet does not stop an ordinary Pod from mounting a Secret in the same namespace. Restricting **Pod A to only Secret X** requires one or more layers:

- Separate namespaces for groups of differing trust levels.
- Limit who can create/modify Pods/Deployments and who can use sensitive ServiceAccounts.
- Validating admission policies/webhooks inspecting `volumes[].secret.secretName`, `env[].valueFrom.secretKeyRef`, `envFrom[].secretRef`, projected volume sources, and other reference paths against workload ownership.
- Inspect Pods **post-mutation**: sidecars/operators can inject mounts or env references.
- Restrict RBAC and backend permissions of secret operators/CSIs/providers; prevent broad namespace API rights from yielding production provider identities.
- With external stores, issue secrets per workload identity (SA/namespace/trust domain/attestation), scoped to exact paths/keys with short TTLs.

**Conceptual policy example—not a directly runnable Kubernetes manifest:**

```yaml
# PSEUDOCODE_POLICY: must be implemented in your policy engine per version.
workload:
  namespace: shop
  serviceAccount: orders-app
  imageRepository: registry.example.invalid/team/orders-api
mayReferenceSecrets:
  - orders-db-auth
  - orders-client-tls
deny:
  - anyOtherSecretRef: true
  - privilegedOrHostPath: true
  - unapprovedServiceAccount: true
  - untrustedImageDigest: true
```

Never assume matching a single container name in a policy suffices. With `initContainers`, `ephemeralContainers`, `envFrom`, CSI volumes, projected volumes, operators, and sidecar injection, account for every path through which credentials can be delivered.

### 17.1. Fail-Closed Webhooks and Operational Risk

For mandatory policies protecting production Secrets, new requests must not silently pass if the verifier is unreachable. However, fail-closed policies require HA, tuning timeouts, availability engineering, exception review, and recovery workflows to avoid cluster-wide outages. Review webhook `failurePolicy` settings and audited exceptions.

## 18. Docker, Kubernetes Secrets, and BuildKit: Avoid Mixing Semantics

DevSecOps learners encounter the word “secret” across many tools:

| Context | Mechanism | What Not to Assume |
| --- | --- | --- |
| Docker `docker run --env ...` | Container environment variables | Not a secret store; exposed via inspect, process/debug |
| Docker read-only bind mount | Host file exposed to container | Read-only blocks writes, **not** reading/exfiltration |
| Docker Swarm secrets | Secret delivery for Swarm services | Does not apply by default to `docker run` containers |
| Docker BuildKit `RUN --mount=type=secret` | Temporary secret during build step | Not a Kubernetes runtime Secret; a malicious build script can still log/copy it |
| Kubernetes Secret | API object + kubelet projection/env | Does not auto-encrypt etcd or auto-rotate app credentials |
| Kubernetes projected SA token | Scoped audience/expiry token for workload | Not a database password or registry credential |
| CSI/external secret | Connects provider, may mount or sync | Does not automatically avoid copies in etcd or audit/logs |

BuildKit example **illustrating syntax only—do not run directly in this lab**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token \
    test -r /run/secrets/build_token
```

Never put secret values in Dockerfiles or build arguments. Secret mounts avoid baking secrets into Dockerfiles/image layers per BuildKit mechanics, **yet** malicious build commands can intentionally copy or log them. Builder trust and review remain essential. Runtime Kubernetes Secrets are a separate layer and do not replace BuildKit mounts (nor vice versa).

## 19. GitOps, Backups, and Secret Deletion

### 19.1. Secrets in Git

Keep non-sensitive config in reviewed Git repositories. For real secrets, pick a controlled pattern:

- Keep secrets solely in an external store, delivered to workloads by controller/CSI per identity.
- Encrypt secrets in Git with SOPS/age/KMS under strict key policies, decrypting only in authorized deploy environments.
- Use SealedSecrets or equivalent under a governed trust model, protecting the decryption private key and rotation workflow.

**Encrypting before committing does not keep a Secret safe once a controller materializes a Kubernetes Secret.** You still need RBAC, encryption at rest, mount limits, and runtime controls. GitOps decryption keys can also leak from CI/controllers if permissions are overly broad.

### 19.2. Backups Contain Sensitive Data

An etcd backup can contain extensive Secrets, ConfigMaps, tokens, and historical objects. Require:

- Backup encryption and storage access controls.
- KMS/key backup or key recovery; ciphertext without keys can render restores unusable.
- Restricted permissions to run/download backups; never let routine app CI pull cluster-wide snapshots.
- Retention limits, lifecycle management of old snapshots, and policy-driven deletion of copies.
- Restore drills in isolated environments to prevent restored apps from connecting to production databases/endpoints unexpectedly.
- Distinguish **deleting a Kubernetes Secret** from **revoking the credential at the provider**. Deleting the object does not invalidate external passwords or API tokens.

### 19.3. `immutable` Does Not Mean Confidential

Setting `immutable: true` on a ConfigMap/Secret prevents direct edits to object data, reducing accidental mutations. Yet anyone allowed to delete/recreate objects, alter Pod references, or read the object can still cause impact depending on permissions. `immutable` is not encryption, not rotation, and not a substitute for RBAC.

## 20. Multi-Tenancy and Blast Radius

Kubernetes namespaces scope objects, RBAC, and admission policies—they are **not an absolute kernel boundary**. When multiple teams share a cluster:

1. Separate namespaces containing Secrets by owner and data risk; restrict shared `default` SAs.
2. Never give developers in sensitive namespaces `create Pod`/unrestricted `exec` while thinking denying `get secrets` is enough.
3. Enforce Pod Security and policies over Secret references/`hostPath`/`hostNetwork`/`privileged`, checking init/sidecar and controller-created Pods.
4. Separate node pools for untrusted tenants; node root can access Secrets of Pods on that node.
5. Classify cross-namespace operators/CSI/backup controllers; narrow their scopes and harden their ServiceAccounts.
6. Use network policies/egress controls and mTLS/workload identity to limit credential use from unauthorized network paths.
7. Set ResourceQuotas for Secrets/objects/Pods to prevent control-plane DoS.
8. Alert on downgraded namespace enforcement labels, altered webhook failure policies, or widened RoleBindings/ClusterRoleBindings.

A truly multi-tenant cluster needs boundaries across nodes, CNI, control plane, and secret backends; when risk is high, use separate clusters.

## 21. Risks and Detection Strategies

| Incident | Signal | Preventive / Detective Control |
| --- | --- | --- |
| Secret committed to Git | Secret scanner/detection, Git history | Pre-commit/CI secret scans, revoke, rotate, history cleanup |
| Password inside ConfigMap | Policy lint, configuration review | Data classification, deny patterns as guardrails, manual review |
| SA with namespace-wide `list secrets` | RBAC scan, audit events | Least-privilege Roles, limit `list`/`watch`, review bindings |
| Unfamiliar Pod mounts production Secret | Pod spec drift, admission/audit | Secret reference policies, namespace separation, restrict `create pods` |
| Kubelet/node compromised | Host EDR, auth failures, runtime process anomalies | Node hardening, isolation, credential rotation, rebuild |
| Over-privileged CSI/operator SA | ClusterRole review, unexpected provider paths | Workload identity, provider ACLs, constrained RBAC, audit |
| Secret values in logs/audit | DLP scanners, log policy checks | Metadata-only Secret auditing, redaction, restrict debug |
| Credentials unchanged after Secret rotation | Consumer auth failures, stale cert serial/connections | Reload/rollout tests, overlap/revocation, expiry alerts |
| Public etcd snapshot | Storage access audit, compliance check | Encryption, network ACLs, backup IAM, retention |
| Unnecessary default SA token mounted | Pod audit/security scanner | `automountServiceAccountToken: false` |
| CRI/host socket bound into Pod | Admission denial, host mount inventory | Block `hostPath`/`privileged`; never treat RO socket as safe |

Never assume a secret is safe merely because it is no longer in the API: copies can linger in images, logs, node memory, CSI caches, backups, or external services.

## 22. Troubleshooting and Checking at the Right Layer

### 22.1. Pod Cannot Read a Secret File

Check in order:

1. Are Secret name and namespace right, did the object exist before Pod start, and is the key name exact?
2. Do Pod `volumes`/`volumeMounts` match, and is `mountPath` shadowed by another mount?
3. Does kubelet report `FailedMount`/`FailedCreate`, or is there a network/API access issue?
4. Do `defaultMode`, UID/GID, and `fsGroup` allow process read access? Does the CSI driver have different permission semantics?
5. Did admission mutate the PodSpec?
6. Is there a Secret/CSI provider rotation/sync error or policy denial?

**Never grant a cluster-wide `get secrets` ClusterRole or run the Pod `privileged`** just to fix a file permission error.

### 22.2. App Receives a Stale Secret

Check projected volume sync timing, `subPath` usage, env vars, process caches, reload handling, TLS contexts, connection pools, and provider-side rotation order. Avoid deleting all Secrets to force refreshes.

### 22.3. KMS/Plugin Fault or `kube-apiserver` Fails to Decrypt

This is a control-plane incident that can affect cluster availability. Check KMS endpoint health, key versions, redacted logs, HA, and rotation history. Recover using runbooks/correct key version backups; never disable encryption or overwrite configs ad hoc in production. If lacking operator access, report the error and escalate to platform admins.

### 22.4. RBAC Check Returns `Forbidden: cannot impersonate`

That reflects permissions of the **tester**, not the permissions of the target SA. Use an authorized operator account or a `SelfSubjectAccessReview` under a valid identity; never infer “no” or grant `cluster-admin` just to obtain a result.

## 23. Case Studies: Six Scenarios to Analyze

### Case A — Password in a ConfigMap When Etcd Encryption Is Enabled

The team believes everything is safe because etcd encryption at rest is on. **Issue:** ConfigMaps remain broadly readable objects; overly broad authz, audits, logs, or Git can expose them. Move the credential to proper Secret management and rotate it; never rely on encryption at rest to excuse broad API read rights.

### Case B — SA Cannot `get secrets`, Yet Developer Has `create pods`

A developer can create Pods in a namespace containing credentials. **Issue:** they can reference a same-namespace Secret and read the file through a workload they control unless blocked by policy. Restrict Pod creation, Secret references, and exec; separate namespaces by trust.

### Case C — Secret Mounted Read-Only

An app suffers RCE and reads credential files from a read-only mount. **Issue:** read-only blocks writing through the mount, **not** reading or exfiltration. Shrink blast radius with scoped identities, short TTLs, egress controls, app hardening, and monitoring.

### Case D — Secret Rotated, Yet Container Uses Old Env Var

The Kubernetes Secret updated, yet the app keeps authenticating with old credentials. **Issue:** env vars do not update automatically in running processes; trigger a restart/rollout, verify the new credential works, and revoke the old one on schedule.

### Case E — Vault/CSI Used, So Supposedly No Copy in Etcd

An operator syncs from Vault into a Kubernetes Secret for `envFrom`. **Issue:** if the controller writes a Kubernetes Secret, the data still lives in etcd; verify provider mode, sync behavior, backups, and operator privileges rather than trusting the “external” label.

### Case F — Credential Leaked in CI, Though Pod Was Deleted

A Secret appeared in CI logs, and afterward both the Pod and Secret object were deleted. **Issue:** external tokens/passwords may remain valid, and logs/backups still retain the data. Revoke/rotate at the issuer/provider, scrub artifacts/logs, investigate unauthorized usage, and assess data exposure.

## 24. Incident Response Runbook for Compromised Secrets

1. **Identify credential type:** DB/API token, TLS private key, ServiceAccount token, image pull token, or CA/KMS key.
2. **Scope exposure:** issuer, principal, Secret namespace, Pods/nodes that mounted it, repo/CI/log/backup copies, and exposure window.
3. **Stop ongoing use:** revoke/disable keys or shrink scopes at the provider, lock down API/RoleBindings if needed, and isolate compromised workloads.
4. **Preserve protected evidence:** audit metadata, timeline, workload/image digests, and systems called with the credential; avoid pasting secret values into incident tickets.
5. **Issue fresh credentials:** from a trusted issuer/secret store with tight TTLs and permissions; verify Pods/apps load the new key via reload or rollout.
6. **Cut over safely:** if brief overlap is required to avoid downtime, keep the window strictly short with monitoring and a hard revocation deadline.
7. **Review node/control plane:** if kubelet, node root, etcd, or KMS compromise is suspected, widen scope to all Pods and data accessible to that component; consider reprovisioning nodes or rotating trust keys.
8. **Scrub copies:** Git history, CI artifacts, backups, and logs per policy; deleting a Secret object does not restore confidentiality to a leaked key.
9. **Post-incident verification:** secret scans, RBAC/Pod/CSI policies, provider access logs, auth failures for old keys, and restore/decrypt capability if applicable.
10. **Lessons learned:** add policies/linters, tighten permissions, protect audits, notify stakeholders, and re-run negative tests.

**Never declare an incident resolved simply by deleting an object or restarting a Pod.** Confirm evidence that old credentials are rejected by providers and no unauthorized grants remain.

## 25. Implementation and Audit Checklist

### Classification, API, and GitOps

- [ ] Non-sensitive config uses ConfigMaps; tokens/passwords/private keys are never placed in ConfigMaps.
- [ ] Secrets originate from trusted sources, never in Dockerfiles, image layers, plaintext Git, CI logs, or Pod annotations.
- [ ] RBAC grants exact verbs/resources/namespaces; `list/watch secrets`, `pods/exec`, and `create pods` are tightly restricted.
- [ ] All Secret reference paths (volume, `env`, `envFrom`, projected, CSI) are inventoried and validated at admission.
- [ ] ConfigMap/Secret changes undergo review/auditing; config integrity has owners, rollouts, and rollbacks.
- [ ] Mandatory admission/webhooks have governed failure modes, exceptions, and HA.

### Control Plane, Etcd, and KMS

- [ ] `kube-apiserver` ↔ etcd TLS, etcd network ACLs, and credential/backup controls meet standards.
- [ ] Secrets are encrypted at rest under cluster provider/KMS policy; provider ordering is verified.
- [ ] Legacy Secrets assessed for migration/re-encryption; key rotation and KMS recovery rehearsed.
- [ ] Etcd snapshots, GitOps secret backups, and external store backups have encryption, ACLs, and retention.
- [ ] Audit policy omits Secret request/response bodies; logs are retained and protected properly.
- [ ] KMS/plugins/operators run with least privilege, auditing, and availability monitoring.

### Kubelet, Node, and Runtime

- [ ] Node authorizer/NodeRestriction, kubelet identity/rotation, and Kubelet API security reviewed.
- [ ] No `hostPath`/runtime sockets or privileged Pods outside approved exceptions.
- [ ] Secret mounts placed only in containers needing them, read-only, with proper UID/GID/`fsGroup` and file modes.
- [ ] Pods run non-root with `drop: ["ALL"]`, `allowPrivilegeEscalation: false`, and appropriate seccomp.
- [ ] Pods not needing the Kubernetes API set `automountServiceAccountToken: false`.
- [ ] Workloads of different trust levels are separated by node pool if strong isolation is required.
- [ ] Runtime monitoring detects suspicious mounts, exec, egress, and permission drift.

### Lifecycle and Evidence

- [ ] Apps handle rotation: env restarts, projected volume updates, cache reloads, connections, and revocation.
- [ ] Secret TTLs and scopes bound blast radius upon leakage.
- [ ] Negative RBAC/admission tests and Pod mount checks use strictly dummy values.
- [ ] Encryption at rest proven with control-plane/managed-provider evidence, not `kubectl get secret`.
- [ ] Backup/restore and key recovery tested in an isolated environment.
- [ ] Plans exist to revoke Secrets and purge copies in logs/Git/CI/etcd snapshots.
- [ ] Runbooks exist for suspected node/kubelet/KMS/secret-operator compromise.

## 26. Self-Check Questions

1. How do ConfigMaps and Secrets differ in purpose and governance policy?
2. Why does `data: <base64>` in a Kubernetes Secret not mean encrypted?
3. Why can an SA without `get secrets` still be attached to a Pod that reads a Secret volume?
4. What is kubelet's role regarding Secrets for Pods assigned to its node?
5. What does setting `automountServiceAccountToken: false` solve, and what does it **not** solve?
6. When encryption at rest is enabled for `secrets`, can someone with RBAC `get secrets` still read plaintext?
7. Why does provider order in `EncryptionConfiguration` matter?
8. Does KMS encryption replace API authorization for reading Secrets?
9. Why do Secret env vars not auto-update when the Secret object changes?
10. Why does mounting with `subPath` risk using stale credentials?
11. Is a Pod running non-root under Restricted automatically blocked from referencing arbitrary Secrets in the same namespace?
12. If a credential leaked into CI logs, is deleting the Pod and Secret enough?
13. Does External Secrets Operator syncing to Kubernetes Secrets keep secrets out of etcd?
14. For sensitive production Secrets, should auditing use broad `RequestResponse` or a metadata-focused policy?
15. Why cannot `kubectl get secret -o yaml` confirm etcd encryption at rest?

**Hints:** (1) non-sensitive config vs. credentials with confidentiality controls; (2) base64 decodes trivially; (3) kubelet fetches data for an API-admitted Pod separately from the SA's API rights; (4) projecting/injecting and protecting node-local mounts; (5) stops auto-mounting the API token, does not block Secret volumes or network access; (6) yes, the API server decrypts for authorized identities; (7) the first provider encrypts new writes while subsequent ones can decrypt legacy records; (8) no; (9) env values are captured at process creation; (10) `subPath` does not auto-update; (11) no, a Secret-reference policy is needed; (12) no, revoke/rotate and scrub copies; (13) no if sync-to-Secret is used; (14) metadata-focused to avoid logging values; (15) API output is served decrypted by the API server.

## 27. Official Standards and References

Verify against documentation **matching your exact Kubernetes version and distribution** before applying to production:

- [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) — non-sensitive configuration data, projection, and immutability.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — `data`/`stringData`, Secret types, volume/env behavior, updates, and security considerations.
- [Kubernetes: Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — `EncryptionConfiguration`, providers, KMS, and re-encryption.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/RoleBindings, `resourceNames`, `bind`/`escalate`.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — tokens, workload API identity, and projection.
- [Kubernetes: TokenRequest API and projected volumes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — token audience, expiration, and automount.
- [Kubernetes: Kubelet Credential and Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/) — limits on kubelet privileges.
- [Kubernetes: NodeRestriction](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction) — admission protecting node-related objects/labels.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — runtime privilege limits, not Secret-specific ACLs.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policy levels and consequences of logging request/response bodies.
- [Kubernetes: CSI Volumes](https://kubernetes.io/docs/concepts/storage/volumes/#csi) and your active driver/provider documentation — managing secret mounts from external storage/providers.
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/) — preventing secret leaks via Dockerfiles/`ARG` during builds.

External secret tools, CSI drivers, workload identity, and managed Kubernetes vary in mechanics. Never rely on example syntax or “encrypted” marketing claims to assume no copies of secrets exist in the API or backups.

## 28. Key Takeaways

**Protecting cluster configuration and secrets means protecting the entire data path.** ConfigMaps belong to non-sensitive config; a Secret is merely an **abstraction** for delivering sensitive data—it neither turns base64 into encryption nor stops an app holding a mounted file from reading the credential. Bind **RBAC + Pod creation/exec limits + Secret-reference admission**, enable and verify **etcd encryption at rest**, protect TLS/KMS/backups, restrict node/kubelet/CSI access, and enforce workload identity and verified secret rotation. A system meets standards only with **positive/negative tests at the right boundaries**, monitoring for expiring/leaked credentials, and reliable revocation and recovery procedures.
