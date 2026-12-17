# Workload-Scoped Secret Access Control

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Secrets Management  
> **Topic:** Workload-Scoped Secret Access Control  
>
> **Core Question:** Two containers run in the same Kubernetes cluster serving different business functions. How do you ensure **the payment service reads only payment credentials**, the reporting service cannot read those credentials, and if one Pod is compromised, an attacker cannot extract every other secret across the namespace, cluster, or cloud account?

## 1. Learning Objectives and Role in DevSecOps

Container workloads need secrets to authenticate to databases, message brokers, third-party APIs, signing services, or internal systems. A platform may already run a secret manager and encryption, yet **if all workloads share one broadly privileged credential**, compromising a single container can still endanger many other systems.

The core challenge is not merely "putting a password into a Kubernetes Secret," but **designing exact identities and authorization per workload**, enforcing them at every access path, proving them with tests, and revoking them during incidents.

After this lesson, learners can:

1. Distinguish **secret**, **workload identity**, **service account**, **principal**, **resource**, **action**, **scope**, **policy**, and **effective permission**.
2. Design access around **least privilege**, **need-to-know**, **separation of duties**, and **default-deny**.
3. Separate permissions to read secrets via the **Kubernetes API**, permissions for a **Pod to reference/mount a Secret**, and **in-container process permissions to read mounted files**.
4. Explain the roles of **Kubernetes ServiceAccounts, RBAC Role/RoleBinding**, projected service account tokens, **token audience/expiry**, and admission policies.
5. Apply isolation across workloads, namespaces, environments, tenants, secret paths/versions, and actions (`read`, `list`, `write`, `rotate`, `delete`).
6. Evaluate secret delivery models: Kubernetes Secret volumes, environment variables, CSI Secret Store, External Secrets Operator, and runtime secret managers.
7. Bind cloud IAM / workload identity federation or Vault Kubernetes auth to service identities without embedding static cloud credentials.
8. Build access control for Docker/Compose/Swarm and CI/CD without confusing **build-time secrets** with **runtime secrets**.
9. Audit attack paths including **Pod creation**, token theft, metadata service abuse, secret path traversal, wildcard policies, and confused deputy.
10. Design **rotation/revocation**, TTLs, auditing, anomaly detection, emergency access, and workload-scoped incident response.
11. Verify **allowed and denied** permissions in a lab namespace without displaying real secret values.
12. Evaluate policies using a **principal x secret x action x environment x conditions** matrix rather than reading a single YAML line in isolation.

This lesson sits within **DEVSECOPS_CONTAINER_SECURITY**: these controls complement minimal image design, SBOM/scanning, registry protection, Linux privileges, Pod Security, network policies, runtime monitoring, and incident response. Scoping secret access does not replace those layers, yet **limits blast radius** when another defense is bypassed.

## 2. Secrets and Workload Identity: Distinguish Before Granting Access

### 2.1. What Counts as a Secret

Common examples:

- Database passwords, application API keys, OAuth client secrets.
- TLS/mTLS private keys, SSH deploy keys, signing keys.
- Cloud access keys or short-lived access tokens.
- Connection strings containing passwords.
- Service-to-service authentication tokens.
- Registry credentials used to pull/push images.
- Encryption keys or key-wrapping credentials.
- Bootstrap/CI build secrets, distinct from runtime credentials.

**Not every configuration setting is a secret.** Database hostnames, queue names, and HTTP ports usually do not belong in a secret manager. However, a connection string embedding a password must be treated as a secret even if stored under a key named `DATABASE_URL`.

### 2.2. Principals and Workload Identity

A **principal** is an entity recognized by an authorization system, such as:

- Kubernetes ServiceAccount `system:serviceaccount:payments:api`.
- Cloud IAM principal linked via workload identity federation.
- Vault auth entity/alias bound to a Pod/service identity.
- Docker Swarm service or external secret manager client identity.
- CI job/workflow identity with issuer, subject, audience, and token lifetime.

**Workload identity** is how a process or workload proves who it is to a secret provider. Trustworthy identities must be issued and verified across controlled boundaries; **a Docker image label, Pod name, or `APP_NAME=payments` environment variable is never a valid identity proof**.

### 2.3. Resource, Action, and Effective Privilege

| Element | Example | Control Question |
|---|---|---|
| Principal | `payments/api-serviceaccount` | Who is this workload actually authenticated as? |
| Resource | `kv/prod/payments/db-readonly` | Is access scoped to one exact secret or an entire namespace/path? |
| Action | `read`, `list`, `update`, `rotate` | Is write/delete permitted or read-only? |
| Scope | `production/payments` | Can it cross into dev or other tenants? |
| Condition | Audience, TTL, namespace, labels, claims | What additional claims are verified from a trusted source? |
| Decision | Allow/Deny | Which component enforces this at the API call site? |
| Evidence | Auth logs, deny tests, audit trail | Is there proof the permissions work as intended? |

**Effective privilege** is the total access reachable across **all access paths**, not just the verbs listed in one Role. For instance, a Pod lacking RBAC `get secrets` can still read any Secret file kubelet mounts into it.

## 3. Why Workload-Scoped Access Control Matters

### 3.1. Shared Account vs. Dedicated Identities

Weak design:

```text
web-api       ┐
billing-job   ├── shares SECRET_MANAGER_ADMIN_TOKEN
report-worker ┘
                    ↓
            Read/modify/delete any secret
```

Stronger design:

```text
web-api             → identity web-api       → read only kv/prod/web/session-key
billing-job         → identity billing-job   → read only kv/prod/billing/charge-api
report-worker       → identity report-worker → read only kv/prod/reports/warehouse-ro
rotation-controller → identity rotator       → rotate only approved secret set
```

If `report-worker` suffers RCE, an attacker gains **report-worker's privileges**, yet has no path to read `billing/charge-api`. This is **impact containment**, not a claim that RCE becomes harmless.

### 3.2. Trust Boundary Diagram

```mermaid
flowchart LR
    subgraph NS["Namespace payments"]
      API["api workload - SA api"]
      JOB["settlement workload - SA settlement"]
    end
    subgraph ID["Identity/authorization"]
      AUTH["K8s API RBAC / Cloud IAM / Vault policy"]
    end
    subgraph STORE["Secrets"]
      S1["db-readonly"]
      S2["payment-provider-token"]
      S3["rotation-admin"]
    end
    API -->|"Read only S1"| AUTH
    JOB -->|"Read only S2"| AUTH
    AUTH -->|"Approved read"| S1
    AUTH -->|"Approved read"| S2
    AUTH -. "Default deny" .-> S3
```

This depicts the **intended policy**, not proof that all paths are blocked. Kubernetes Secret volume delivery differs from Kubernetes API RBAC, and external secret managers enforce separate policies; verify each path individually.

### 3.3. Properties of Strong Access Control

- **Least privilege:** omit `list`, `delete`, and wildcards `*` when only reading a single key is required.
- **Need-to-know:** each workload sees only secrets needed for its business function.
- **Separation of duties:** apps read, rotation services update, and policy approvers differ from publishers.
- **Default-deny:** without an explicit allow policy, access is denied.
- **Short-lived credentials:** limit the window during which stolen tokens remain useful.
- **Workload binding:** never trust self-declared env vars or labels from the app.
- **Auditability:** actor, secret, action, decision, and timestamp are traceable.
- **Revocability:** principals and credentials can be revoked rapidly.
- **Testability:** negative (deny) tests prove workload A cannot read secret B.

## 4. Permission Matrix: Start From Business Needs

### 4.1. E-Commerce Application Example

Assume `prod` runs four workloads:

| Workload | Identity | Required Secret | Action | Disallowed |
|---|---|---|---|---|
| `checkout-api` | `sa-checkout` | `checkout/db-readonly`, `checkout/payment-public-client` | Read | Reporting secrets, rotate/write |
| `payment-worker` | `sa-payment-worker` | `payment/processor-token` | Read | DB admin, reporting secrets |
| `reporting-job` | `sa-reporting` | `reporting/warehouse-ro` | Read | Payment tokens, broad secret listing |
| `secret-rotator` | `sa-rotator` | `payment/processor-token` | Read/rotate per workflow | Secrets outside payment path |

Do not assume resource names alone enforce permissions. External secret stores use distinct path policies and actions, while the Kubernetes API uses verbs `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete`. Translate rules **accurately into each mechanism's syntax**.

### 4.2. Define Scope Across Multiple Dimensions

A production matrix should specify:

1. **Environment:** separate trust domains for dev, staging, and prod.
2. **Tenant/customer:** tenant A workloads never read tenant B secrets.
3. **Application and function:** payment, reporting, billing.
4. **Credential class:** read-only DB vs. admin credential.
5. **Destination:** only needed DB/service endpoints.
6. **Lifetime:** TTL/expiry and rotation schedule.
7. **Identity source:** SA/workload issuer + verified claims.
8. **Network/egress:** reachable destinations (complements, never replaces, IAM).
9. **Lifecycle status:** active, deprecated, revoked, break-glass.
10. **Owner:** approver and periodic reviewer.

### 4.3. Least Privilege Also Applies to the **Secret's Contents**

Even when a workload can read only one exact secret, the credential inside should hold minimal permissions **at the target system**:

- DB account has only `SELECT` if the workload never writes.
- Cloud token accesses only the needed bucket/prefix.
- Payment API key permits only charge/refund operations genuinely required.
- Tokens target only production if needed, never shared with sandbox.
- Certificates/private keys bind narrowly to service identity and purpose.

If a secret named `db-readonly` holds a DB admin password, tight Kubernetes RBAC **cannot make that password read-only**. Audit target-system permissions as well.

## 5. Three Distinct Permission Layers in Kubernetes

### 5.1. Layer 1 — Kubernetes API Access to Secret Objects

Kubernetes **RBAC** governs whether a principal can invoke the API to `get`, `list`, `watch`, `update`, etc., on `secrets`. For instance, a ServiceAccount granted `get` on a specific Secret can query it directly over the API if it holds a valid token and API reachability.

Key nuances:

- `list` or `watch` on secrets generally returns contents across all matching Secrets in scope; **never grant** them just to "check names."
- `get` with `resourceNames` narrows access to **named Secrets** in the namespace.
- `resourceNames` does not cleanly solve `create` by name or all `list`/`watch` filtering. If listing/watching is unneeded, omit those verbs.
- Namespaced `Role`/`RoleBinding` governs namespace resources; avoid unnecessary `ClusterRoleBinding` grants.
- Kubernetes RBAC is additive-allow by default; absence of an allow is deny, and there is no generic deny rule overriding other granted bindings.

### 5.2. Layer 2 — Pod Permission to Reference Secrets via Volumes/Env

This point is **critical**: **A Pod's ServiceAccount does not need RBAC `get secrets` for kubelet to mount a Kubernetes Secret into that Pod.** Kubelet uses node-level credentials and Kubernetes' secret delivery path to fetch Secrets referenced by Pods scheduled to it.

Consequences:

- Any user or controller authorized to **create Pods in a namespace** can launch a Pod referencing an existing Secret in that namespace and read it from inside the Pod, even without direct API `get secret` rights.
- Removing `get` from the Pod ServiceAccount's Role **does not block** the app from reading a mounted Secret file.
- Anyone able to edit PodTemplates/Deployments and specify an arbitrary `secretRef` can indirectly pull Secrets into a workload they control.
- Workload creation/modification rights, admission validation, and namespace isolation must be part of the threat model.

**Distinction:** RBAC controls API requests against Secret objects; Pod admission, Pod specs, and kubelet secret delivery govern whether Secrets materialize inside containers. Never conflate the two paths.

### 5.3. Layer 3 — Process Permission to Read Mounted Files

Once kubelet mounts a Secret volume, Linux kernel filesystem permissions determine **which container processes** can read the files:

- File mode, UID/GID, and group access.
- `runAsUser`, `runAsGroup`, and `fsGroup` where applied and supported by the volume.
- Other processes **in the same Pod** may access files depending on volume mounts and process/container isolation.
- Running as root or with unnecessary capabilities weakens file-mode boundaries.
- `readOnlyRootFilesystem` neither hides Secret volumes nor prevents authorized processes from reading them.
- A Secret volume mounted read-only is **not confidential** from processes granted read access.

**Practical question:** if a debug sidecar in the Pod mounts the same Secret volume, can it read the secret? Inspect mount scopes, `securityContext`, and process credentials—never assume safety merely because it sits in a separate container.

## 6. ServiceAccounts: Pod Identity, Not "Blanket Secret Read Access"

### 6.1. Default ServiceAccount vs. Dedicated Identities

Every Kubernetes namespace includes a `default` ServiceAccount. Sharing `default` across all Pods undermines IAM/RBAC scoping and workload-level auditing.

Better pattern:

```text
namespace payments
  ServiceAccount checkout-api
  ServiceAccount payment-worker
  ServiceAccount reports-reader
  ServiceAccount secret-rotator
```

Bind each ServiceAccount only to its exact Roles and external identities. **Never treat the SA name alone as a credential**: the API server and external providers must verify signed tokens and claims.

### 6.2. Projected ServiceAccount Tokens

Modern Kubernetes supports **projected, bounded service account tokens** via the TokenRequest API and projected volumes, adding `audience` and expiration unlike legacy non-expiring Secret-based tokens.

Properties to verify:

- Which **SA** and namespace receive the token.
- Intended audience: Kubernetes API, secret broker, or external provider.
- Token lifetime and rotation mechanism.
- Whether tokens are mounted into Pods that never call the Kubernetes API.
- Whether tokens leak via logs, HTTP endpoints, or volume mounts.
- Whether external providers verify issuer, signature, audience, expiration, and binding claims.

Example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-api
  namespace: payments
automountServiceAccountToken: false
```

`automountServiceAccountToken: false` prevents automatically mounting a Kubernetes API token when the app **does not need API access**. It neither stops declared Secret volumes from mounting nor strips cloud credentials delivered through other channels.

### 6.3. Providing Tokens to External Secret Providers

When workload identity federation or an external secret manager requires a projected token, **never blindly leave default auto-mounting enabled**. Specify exact token `audience` and `expirationSeconds` and mount explicitly; depending on the provider, a CSI driver, sidecar, or admission system may manage retrieval.

**Sample** projected token snippet for supporting systems:

```yaml
volumes:
  - name: external-auth-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: secret-broker.example.internal
            expirationSeconds: 3600
```

This is a PodSpec fragment only. If the app does not need to read the token directly, let the driver or broker handle it rather than mounting it into the app container. External secret providers must enforce exact audience checks; never treat any arbitrary `audience` as proof of authorization.

### 6.4. Audit Considerations

A Pod can hold multiple identity sources simultaneously: Kubernetes SA tokens, cloud workload identity, sidecar auth, mTLS certs, or unintended node credentials. **Effective permissions equal the union of all reachable paths**, not just the verbs inside one Role.

## 7. RBAC `get secrets`: Example Only When Workloads Must Call the K8s API

### 7.1. Narrowest Resource-Scoped Role

Suppose a reviewed internal controller genuinely must **read a Kubernetes Secret via the Kubernetes API** (not merely mount it). Illustrative Role:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: secret-api-reader
  namespace: payments
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["checkout-db-ro"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: secret-api-reader-bind
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: secret-api-reader
    namespace: payments
roleRef:
  kind: Role
  name: read-one-secret
  apiGroup: rbac.authorization.k8s.io
```

**Limitations of this example:** The Role allows `get` on one Secret in the namespace, yet the app still needs a **valid token and network access to the API server** by design. The SA sets `automountServiceAccountToken: false` to avoid auto-mounting tokens on every Pod; the controller explicitly requests an approved projected token with an appropriate audience when needed.

### 7.2. Permissions Intentionally **Excluded**

- `list`: no need to enumerate all Secrets.
- `watch`: no need to stream Secret changes.
- `create`, `update`, `patch`, `delete`: reading excludes mutation.
- Unbounded `get` across all Secrets via omitting `resourceNames`.
- Cluster-wide `ClusterRoleBinding`.

Note: Kubernetes API RBAC may grant **additional permissions via other RoleBindings or ClusterRoleBindings**. Never declare this Role the sole authority before inspecting effective bindings.

### 7.3. Audit Who Can Create or Modify RoleBindings

If an actor can create RoleBindings referencing existing Roles/ClusterRoles within their scope, or holds `bind`/`escalate` rights, they can widen access. Kubernetes RBAC includes protections against certain privilege escalations via RBAC operations, yet **you cannot assess the full RBAC graph from a single Role YAML file**.

Check:

- Who can modify ServiceAccounts, Roles, and RoleBindings?
- Who holds `bind`/`escalate` or special admin rights?
- Who can create Pods/Deployments running under that SA?
- Who can `exec` into Pods, attach ephemeral debug containers, or read logs?
- Who can read SA tokens via mounts, host nodes, or backups?
- Who administers the external secret manager or cloud IAM?

## 8. Pod-Scoped Secret Mounting and Process Limits

### 8.1. Prefer Secret Volumes Over Environment Variables When Appropriate

For applications able to read credentials from files, secret volumes provide key benefits:

- Values do not sit in the environment inherited by every forked child process.
- Standard Secret volumes can be updated by kubelet when Secrets change (eventually, not instantaneously).
- File modes and mount scopes can be controlled.
- Reduces accidental exposure in command-line arguments and logs.

Example PodSpec fragment using an existing Secret:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-demo
  namespace: payments
spec:
  serviceAccountName: checkout-api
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
      image: registry.example.invalid/payments/checkout@sha256:<REAL_DIGEST>
      volumeMounts:
        - name: db-credential
          mountPath: /run/credentials
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: db-credential
      secret:
        secretName: checkout-db-ro
        defaultMode: 0440
        items:
          - key: password
            path: db-password
```

This is a **non-deployable template** because the digest is a placeholder and the namespace/Secret do not exist yet. Verify file owner/group behavior on your exact cluster/runtime; `fsGroup` grants group read access on Secret volumes when supported by policy and driver.

### 8.2. Secret Volumes Do Not Isolate Every Process Inside a Pod

- Any container mounting that volume/path can read the file per filesystem permissions.
- A sidecar given the secret mount gains corresponding access; never assume sidecars are harmless.
- A container suffering RCE that is authorized to read the secret file gives the attacker **the app's secret access**.
- Granting `hostPID`, `privileged`, Docker/containerd socket mounts, or `hostPath` breaks isolation assumptions.
- A read-only mounted secret file can still be **read and exfiltrated** by authorized processes.

The proper goal is not "nobody can read the secret," but "**only the exact process/workload that needs it can read it**, and the token itself carries minimal scope at the target system."

### 8.3. Mount Only Required Keys

If a Kubernetes Secret holds multiple keys:

```yaml
items:
  - key: username
    path: username
  - key: password
    path: password
```

Project only required keys; better yet, separate secrets by business need, lifecycle, and ownership whenever consumers differ. Storing both read-only and admin DB passwords in one Secret and relying solely on `items` filtering requires careful review, since any actor able to edit Pod specs can change `items`.

### 8.4. Environment Variables: Convenient With Consequences

```yaml
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db-ro
        key: password
```

When a Secret injects into environment variables:

- Apps/processes can accidentally log the environment or emit error dumps.
- Child processes inherit the environment unless filtered.
- Observability/debug tools may expose environments depending on permissions.
- Env values passed at startup **do not update dynamically** when the Kubernetes Secret changes; Pods/processes must restart/recreate to pick up new values.

File mounts likewise do not "force apps to reread": when kubelet updates volume files, apps must reopen or reload them.

## 9. Namespaces, Tenants, and Pod Creation Rights: Blocking Bypass Paths

### 9.1. Namespaces Are Administrative Scopes, Not Complete Sandboxes

Kubernetes Secrets are namespaced resources. A Pod normally references only Kubernetes Secrets in **the same namespace** via Secret volumes or `secretKeyRef`. Namespaces establish boundaries, yet:

- Actors with Pod create/edit permissions in a namespace can launch workloads receiving that namespace's Secrets.
- Actors able to edit Deployments/PodTemplates can alter `secretRef` or `volumeMounts`.
- Actors able to `exec` into secret-mounting Pods can read files under the running process's privileges.
- Node/kubelet/cluster admins hold sensitive reach across namespace boundaries.
- Cross-namespace access can still occur via misconfigured external secret stores, CSI, or IAM.

### 9.2. Attack Path Requiring Zero `get secrets` Permissions

Suppose User A lacks API `get secret` permission, yet can freely create Pods in `payments`:

```mermaid
sequenceDiagram
    participant U as User with create Pod
    participant API as Kubernetes API
    participant K as Kubelet
    participant S as Secret checkout-db-ro
    participant P as User-created Pod
    U->>API: Create Pod referencing checkout-db-ro
    API-->>K: Pod admitted
    K->>S: Fetch Secret via node mechanism
    K->>P: Mount Secret volume
    U->>P: Control workload capable of reading file
    Note over U,P: User never calls API get secret directly
```

This risk applies **unless admission controls, namespace segmentation, policies, or workload permissions block it**. Never promote RBAC `resourceNames` as full protection while an actor can create arbitrary Pods.

### 9.3. Closing Bypass Paths

1. Separate namespaces by trust boundary, environment, and tenant where appropriate.
2. Restrict **who can create/update/patch Pods, Deployments, and Jobs**.
3. Enforce admission policies restricting **ServiceAccounts, secret references, mounts, privileged settings, `hostPath`, and image registries** per workload.
4. Keep developers off shared SAs carrying broad cloud privileges.
5. Restrict `pods/exec`, `pods/ephemeralcontainers`, and remote debugging permissions.
6. Apply Pod Security Admission and NetworkPolicies appropriately, while recognizing they **do not authorize Secret references on their own**.
7. Use an external secret manager enforcing identity-based policies when native Pod `secretRef` cannot enforce per-workload authorization.
8. Treat platform admins, CI deployers, and node operators as distinct privileged principals.

### 9.4. What Pod Security Standards Do and Do Not Solve

Pod Security Standards restrict privileged configurations such as privileged containers, host namespaces/capabilities, and certain volume types under stricter profiles. They curb Pod-to-host escapes, **but do not enforce "only the checkout Pod may mount `checkout-db-ro`."** Secret reference allowlists require dedicated admission/custom policies.

## 10. All Secret Read Paths Must Be Controlled Simultaneously

### 10.1. One Secret Can Be Accessed Across Multiple Layers

```mermaid
flowchart TD
    W["Workload process"] --> ENV["Environment variable"]
    W --> VOL["Secret volume / CSI mount"]
    W --> API["K8s API: get secrets"]
    W --> EXT["External secret API"]
    ENV --> CRED["Credential material"]
    VOL --> CRED
    API --> CRED
    EXT --> CRED
    CRED --> DEST["Database / Cloud API / SaaS"]
    TOK["SA token / workload identity"] --> API
    TOK --> EXT
    POLICY["RBAC + admission + IAM + filesystem + network"] -. "Each control governs a different path" .-> W
```

### 10.2. Effective Access Checklist

A complete authorization audit asks:

- Which Secret env vars or volume mounts does the Pod declare?
- Can sibling processes/containers in the same Pod read them?
- Does the Kubernetes SA hold RBAC `get/list/watch secrets`?
- Which users/CI jobs can modify PodSpec or run under that SA?
- Do external Vault/cloud IAM bindings grant extra permissions?
- Can the workload pull tokens from a cloud metadata service or instance role?
- Are Docker/containerd sockets, `hostPath`, or shared home directories mounted?
- Do secrets appear in logs, config dumps, or command lines?
- What permissions does the credential carry **at the backend service**, even if the Secret object is read-only?
- When the credential expires or rotates, does the process reload and does the old one revoke?

Inspecting only RoleBindings while ignoring mounts and cloud IAM is an **under-scoped audit**.

## 11. Kubernetes Secret Objects Alone Are Not a Complete Secret Platform

### 11.1. Base64 Is Not Encryption

Kubernetes Secret `data` fields use base64 representation in manifests and the API, **not encryption**. Any actor authorized to read Secret data can decode it.

Required supporting controls:

- Encryption at rest for Secret data in etcd/API storage per cluster configuration.
- Encryption key management/KMS and rotation policy where available.
- RBAC and auditing on API access.
- Protection for etcd backups, cluster admins, and kubelet/node access.
- Restricting secret injection to exact required Pods.
- Transport TLS and secret provider identity verification.
- Retention and cleanup for Secret objects, snapshots, and logs.

### 11.2. Updating a Secret Does Not Complete Credential Rotation

When Kubernetes Secret data changes:

- Standard Secret volumes update **eventually** via kubelet sync/watch/cache with latency; never assume instant propagation.
- **`subPath` mounts** do not receive automatic updates like standard projected Secret volumes.
- Environment variables sourced from Secrets do not auto-update inside running processes.
- Apps may retain old credentials in memory, connection pools, or cached configs.
- Backend databases/APIs must execute actual **credential rotation/revocation**; updating a Kubernetes Secret alone leaves backend access untouched.

Immutable Secrets must be **replaced by new objects** during rotation under a defined strategy; never attempt to patch immutable data in place.

### 11.3. Secret Ownership and Lifecycle

| Attribute | Example |
|---|---|
| Secret owner | Payments team |
| Backend account | DB user `checkout_ro` |
| Workload consumers | `checkout-api` |
| Scope | prod/payments |
| Action | DB `SELECT` on required schema |
| Provisioning | External secret manager + controlled sync |
| Rotation | Dual credentials supported, TTL/expiry |
| Revocation | Disable DB account/token |
| Audit | Principal, secret version, access decision |
| Recovery | Owner approval and controlled break-glass |

Maintain this metadata **without storing secret values**. Avoid creating "orphaned credentials" with no accountable owner.

## 12. External Secret Managers: Where Secrets Live and Who Can Fetch Them

### 12.1. Benefits and Limits

An external secret manager (such as HashiCorp Vault or cloud secret services) can provide:

- Principal/path/action policies rather than only namespace-wide rights.
- Short-lived/dynamic credentials, access auditing, and versioning.
- Rotation/revocation workflows and leases/TTLs for supported secret engines.
- KMS/HSM integration matched to risk level.
- Authentication via workload identity federation or Kubernetes auth.
- Separation among secret custodians, consuming apps, and policy admins.

Still, **a service authorized to read a secret can suffer RCE and leak that value**. External secret managers narrow scope, shorten credential lifetimes, and improve auditing; they do not make secrets "unextractable."

### 12.2. Proper Authorization Model

```mermaid
flowchart LR
    P["Pod checkout-api"] --> T["Bound token / workload identity"]
    T --> B["Identity broker / provider auth"]
    B -->|"Verified issuer, audience, claims"| IAM["Provider IAM / Vault policy"]
    IAM -->|"Allow read kv/prod/checkout/db-ro"| SECRET["Secret version"]
    IAM -. "Deny payment-admin/reporting paths" .-> OTHER["Other secrets"]
    SECRET --> P
    AUDIT["Audit: identity + action + resource + outcome"] -.-> IAM
```

During reviews, verify that the provider **actually validates** issuer, audience, expiry, namespace, ServiceAccount, workload binding/claims, and supported conditions. Never trust self-asserted headers like `service=checkout`.

### 12.3. Authentication Is Not Authorization

Keep two layers distinct:

1. **Authentication credential:** token/identity proving the workload is `checkout-api`.
2. **Authorization policy:** that principal is allowed only to `read` `kv/prod/checkout/db-ro`, not `list all` or `delete`.

A valid SA token **does not automatically** authorize reading every secret. The provider must enforce policy. If multiple workloads map onto one external principal holding `secrets:*`, workload isolation is lost outside Kubernetes.

### 12.4. Key Namespaces and Path Naming Do Not Replace Policies

An intuitive folder layout:

```text
kv/
  dev/
    payments/
      checkout/db-ro
      provider-token
  prod/
    payments/
      checkout/db-ro
      provider-token
    reporting/
      warehouse-ro
```

Yet path names **do not enforce isolation by themselves**. Policies must deny wildcards like `kv/prod/*` when a workload needs only one exact path. Specifically in Vault KV v2, `data/` and `metadata/` API paths differ; `read data`, `list metadata`, and write/delete permissions must be scoped to the **exact mount and version**.

## 13. Vault Kubernetes Auth: Binding ServiceAccount Identity to Policies

### 13.1. Conceptual Authentication Flow

A common pattern:

1. Pod or agent receives an appropriate ServiceAccount token.
2. Vault's Kubernetes auth method verifies the token with Kubernetes or configured token review.
3. A Vault role maps the **ServiceAccount name and namespace** (plus applicable conditions) to Vault policies.
4. Vault issues a token with TTL/lease scoped to permitted paths.
5. Workload/agent fetches secrets from Vault over TLS.
6. Audit logs record the access; tokens/leases renew or revoke where supported.

Exact validation mechanics, issuer/audience/JWT review, and TTLs vary by Vault version and auth setup. Never trust any JWT claiming `sub` like an SA without validating signature, issuer, and audience.

### 13.2. Illustrative Policy: Reading Exactly One Path

HCL example for a **Vault KV v2 mount named `kv`**:

```hcl
# Illustrative only; verify exact mount/version in your environment.
path "kv/data/prod/checkout/db-ro" {
  capabilities = ["read"]
}
```

Intentionally **omitted**: `list` metadata, `create`, `update`, `delete`, and wildcard access on `kv/data/prod/*`.

If a workload needs multiple secrets, enumerate each path explicitly or design structured roles/policies—never grant a production-wide wildcard just to save lines.

### 13.3. Bind Exactly One ServiceAccount and Namespace

Hypothetical auth role configuration:

```text
Vault role: checkout-prod
Bound Kubernetes ServiceAccount: checkout-api
Bound Kubernetes namespace: payments
Vault policies: checkout-db-ro
Token TTL: short, aligned with policy and app renewal capability
Token audience/issuer: must match Kubernetes/Vault auth config
```

Never create a role with `bound_service_account_names=*` and `bound_service_account_namespaces=*` for sensitive production policies unless rigorously reviewed with compensating controls.

### 13.4. Risks of Shared Sidecar Agents

When a Vault Agent sidecar fetches secrets and writes files for an app:

- The sidecar holds authentication rights and read access to mapped secrets.
- The app can read the rendered files if filesystem permissions permit.
- If the app is compromised and permitted to read the files, secrets can leak.
- Sidecars may expose local listeners/sockets; never expose them improperly.
- Token renewal and audits span agent, app, and Vault; correlate principals back to workloads.
- Depending on template/reload design, apps may miss updates after secret rotation.

Define clear sidecar/agent boundaries; never assume "the agent reads on the app's behalf, so the app has no secret access."

## 14. Cloud Workload Identity Federation: Avoiding Static Cloud Keys

### 14.1. Objective

Instead of placing a cloud service account JSON file or long-lived access key in a Kubernetes Secret, use **workload identity federation** or provider-native mechanisms to exchange short-lived workload identity for narrowly scoped credentials.

Mechanisms differ by cloud provider, such as AWS EKS IRSA / Pod Identity, Google Kubernetes Engine Workload Identity Federation, and Azure Workload Identity. **Never copy annotations or configs from provider A onto provider B**; consult docs for your exact cluster/provider version.

### 14.2. Both Sides Must Match

| Kubernetes Side | Cloud IAM / Provider Side |
|---|---|
| Exact namespace and ServiceAccount | Matching principal trust condition |
| Projected token issuer/audience/subject | Federated identity provider verifies claims |
| Workload deployment identity | Role or permission set scoped solely to needed resources |
| Token rotation | Token/credential lifetime and revocation |
| Kubernetes audit | Cloud API audit by role/principal |
| Namespace isolation | Cloud IAM conditions preventing cross-tenant/prod leakage |

If `reporting-job` is compromised, it must not be able to impersonate `payment-worker` just because they share a cluster. Audit **who can launch Pods under each SA** and how the cloud provider checks identity subjects and trust conditions.

### 14.3. Cloud Metadata Services Are Another Path

A node or VM with a broad **instance role** and an accessible metadata service can leak credentials if Pods can query metadata endpoints under your network topology and runtime setup. Good workload identity design evaluates:

- Can Pods inadvertently obtain the **node identity**?
- Does the instance role hold `secrets:*`, or is it tightly scoped?
- Are network egress / metadata server access controls enforced?
- How do CNI and runtime protect or intercept identity endpoints?
- Does cloud IAM auditing distinguish individual Pods/workloads?

Never treat Kubernetes RBAC denying `get secrets` as protection for a cloud secret manager.

### 14.4. Short-Lived Tokens Still Cause Harm

Short TTLs narrow the abuse window, **yet do not stop an attacker from using a stolen token immediately**. Combine them with:

- Narrow action and resource scopes.
- Exact audience binding.
- Rate limits/quotas and anomaly detection.
- Egress restricted to required API endpoints.
- Rotation and revocation.
- Device, tenant, and environment separation.
- Process least privilege and runtime hardening.

## 15. Secrets Store CSI Driver: Provider Permissions and Mounts

### 15.1. Concept

The **Secrets Store CSI Driver** lets Pods fetch secrets, keys, and certificates from external providers via CSI volumes in supported environments. Provider plugins and cloud/Vault policies determine which secrets can be retrieved. A `SecretProviderClass` resource specifies objects to mount.

This is a **distinct secret delivery path**, independent of whether the Pod holds RBAC `get secrets` in the Kubernetes API.

### 15.2. General Flow

```mermaid
sequenceDiagram
    participant P as Workload Pod
    participant K as Kubelet
    participant C as CSI Driver/Provider
    participant I as Identity Provider
    participant S as External Secret Store
    P->>K: PodSpec with CSI volume/SecretProviderClass
    K->>C: NodePublishVolume mount request
    C->>I: Verify matching workload identity
    I-->>C: Permitted credentials/claims
    C->>S: Read exact secret per provider IAM
    S-->>C: Secret content (protected transport)
    C-->>K: Mount data for Pod
    Note over P,S: K8s Secret API permissions and external store permissions are separate mechanisms
```

This diagram is conceptual; real deployments vary in provider-specific auth, node DaemonSets, and component privileges. Threat-model the **CSI node plugin** too, not only the application Pod.

### 15.3. CSI Volume Reference Example

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-csi-demo
  namespace: payments
spec:
  serviceAccountName: checkout-api
  containers:
    - name: app
      image: registry.example.invalid/payments/checkout@sha256:<DIGEST>
      volumeMounts:
        - name: checkout-credential
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: checkout-credential
      csi:
        driver: secrets-store.csi.k8s.io
        readOnly: true
        volumeAttributes:
          secretProviderClass: checkout-provider
```

This is a **template**: the `checkout-provider` `SecretProviderClass`, provider plugin, authentication, networking, and RBAC must exist. Without a valid `SecretProviderClass`, mounting fails. Replace `<DIGEST>` with a real digest.

### 15.4. Primary Enforcement Belongs at the Provider

Ensure:

1. `checkout-api` can fetch only checkout provider objects.
2. Node/global admin identities are not shared across all workloads without broker authorization.
3. The CSI provider maintains audit trails and TLS/identity verification.
4. Untrusted users cannot edit `SecretProviderClass` to request other secrets.
5. Namespace/SA associations are verified by the driver/provider, not merely by filename.
6. Rotation semantics match your installed CSI/provider versions.
7. File modes, mount scopes, sidecars, and Pod policies are reviewed.

**Warning:** a `SecretProviderClass` naming one secret **is not itself an ACL** if the underlying provider identity can read all secrets. Provider IAM/policies must enforce boundaries.

## 16. External Secrets Operator: What Can the Controller Access?

### 16.1. How It Works

**External Secrets Operator (ESO)** typically reads secret definitions from CRDs like `ExternalSecret`, authenticates to an external provider, and **creates or updates Kubernetes Secrets** using controller permissions.

How this differs from Secrets Store CSI Driver:

- ESO commonly **syncs data into Kubernetes Secrets**.
- Apps consume those Secrets via env/volumes as usual.
- Once inside Kubernetes, RBAC, kubelet, namespaces, Pod creation, and etcd protections apply.
- ESO controller/provider credentials become high-value assets.

### 16.2. Control Points

| Component | Risk | Control |
|---|---|---|
| `SecretStore` / `ClusterSecretStore` | Overly broad provider credentials | Trust boundaries, namespace-scoped stores where suitable |
| `ExternalSecret` CRD | Actor requests arbitrary remote secret paths | Admission/allowed-path policies, CRD edit RBAC |
| ESO controller | Controller reads external stores and writes K8s Secrets | ServiceAccount/RBAC, node hardening, auditing |
| Target Kubernetes Secret | Referenced by unrelated Pods in same namespace | Namespace, Pod creation, and admission controls |
| Sync/refresh | Unscheduled changes, stale values, or deletions | Versioning, change control, alerts, rotation tests |
| Store credentials | Exposed static keys or broad cloud identities | Workload identity, short TTLs, key rotation |

### 16.3. Often Overlooked: Who Can Create `ExternalSecret` Resources

Suppose a user lacks `get secret`, yet can create an `ExternalSecret` pointing to `prod/admin-root` while the ESO controller holds broad external provider access. Once ESO syncs it into a Kubernetes Secret, the user can create a Pod mounting that target Secret.

This is a **confused-deputy risk**: an overly privileged controller is tricked into acting on behalf of a lower-privileged requester.

Check both layers:

1. Which users can create/edit `ExternalSecret`, `SecretStore`, and `ClusterSecretStore`?
2. Which external secrets can the controller identity fetch, and under what policy?
3. Are remote paths/keys restricted, or bound to namespaces/tenants?
4. Who can mount/use target Kubernetes Secrets?
5. Do admission policies block cross-tenant and wildcard object references?

### 16.4. CSI vs. ESO: Choose by Threat Model

| Attribute | Secrets Store CSI Driver | External Secrets Operator |
|---|---|---|
| Common delivery path | Mounted files via CSI volume | Synced into K8s Secret |
| Who accesses external provider? | CSI provider / node integration | ESO controller |
| K8s Secret object required? | Not necessarily; optional sync depending on config | Normally creates target K8s Secret |
| Key risk | High-privilege node plugin, identity/provider mapping | Confused deputy, target Secret scope, etcd storage |
| Rotation | Driver/provider and app reload semantics | Sync/refresh + Kubernetes volume/env semantics |
| Final data access | Process/file permissions, provider IAM | Kubernetes Secret access/mount + external IAM |
| What to audit | `SecretProviderClass`, workload identity | `ExternalSecret`/`SecretStore` RBAC and controller scope |

Neither option is "inherently more secure"; security holds only when **principals, resources, paths, and delivery fit the threat model**.

## 17. Docker, Compose, and Swarm: Secret Access Must Still Bind to Workloads

### 17.1. Containers on Docker Engine

On standard Docker Engine, containers receive credentials via environment variables, bind-mounted files, or external secret manager clients.

- `docker run -e PASSWORD=...` and env declarations expose values to inspect/debug tools depending on permissions; never treat env as a vault.
- Host file bind mounts require host permission controls, owner/group alignment, read-only mounts, and lifecycle tracking.
- Container processes given file access can read it; read-only mounts do not prevent reading or exfiltration.
- Docker daemon API/socket access grants broad power over workloads and daemon-owner data; never mount the Docker socket to "solve fetching secrets."

### 17.2. Docker Compose Secrets

Compose supports declaring `secrets` and granting them per service. Example using a **synthetic lab file**—never put real passwords in a repository:

```yaml
services:
  checkout:
    image: registry.example.invalid/demo/checkout@sha256:<REAL_DIGEST>
    secrets:
      - source: checkout_db_ro
        target: checkout-db-password

  reporting:
    image: registry.example.invalid/demo/reporting@sha256:<REAL_DIGEST>
    # Does not declare checkout_db_ro.

secrets:
  checkout_db_ro:
    file: ./secrets/checkout-db-password.txt
```

**Constraints:** Compose secrets vary across runtimes/implementations and can rely on **host files**, meaning they are not automatically encrypted by a secret manager. Protect local files, exclude from Git, harden host permissions, protect backups, and restrict Docker daemon access. `target` renames the mounted file inside the container; verify path and app permissions.

### 17.3. Docker Swarm Secrets

In Swarm mode, services receive **only the Swarm secrets explicitly attached to each service**, typically mounted under `/run/secrets`. Swarm stores and distributes secrets differently from standalone Docker/Compose.

Verify:

- Who administers Swarm and secret objects?
- Which services receive which secrets?
- Are secrets delivered only to tasks/nodes that need them?
- Do file modes allow only the intended app to read?
- Does rotation/versioning require creating new secret objects and updating services?
- How are manager permissions, Raft storage, and backups protected?

Never equate a plaintext host file used by Compose with Swarm encrypted secret distribution merely because both use the YAML key `secrets`.

### 17.4. What Does Rootless Docker Help With?

Rootless Docker lowers daemon and container privileges relative to the host in many scenarios. However:

- The rootless socket still lets clients manage that user's containers and secrets.
- Secrets mounted into a workload remain readable by authorized processes.
- One host user running multiple workloads under the same runtime identity widens the shared trust boundary.
- Never use rootless mode as a substitute for service-level secret authorization.

**Ultimate goal:** Docker/Compose/Swarm service A holds neither mounts nor credentials for secret B, even when both services run on the same host.

## 18. CI/CD: Build Secrets Are Not Runtime Secrets

### 18.1. Why Separate Them?

Build jobs need credentials to fetch dependencies or private repositories. Runtime apps need credentials to call databases and services. These two secret classes have **different purposes, authorities, and lifecycles**.

| Secret | Phase | Principal | Intended Permissions |
|---|---|---|---|
| Build dependency token | CI build step | Trusted builder/workflow | Read dependency registry |
| Image push token | Publish step | Release publisher | Push to exact repository |
| Signing identity | Attestation/sign step | Approved signer | Sign exact artifacts/scope |
| Deployment token | GitOps/CD step | Deployment controller | Update exact namespace/workload |
| Database runtime credential | App process | Workload identity | Query database under narrow role |
| Rotation key | Rotation controller | Privileged rotator | Rotate approved credential set |

Giving the `checkout` runtime app the CI image push token violates separation. Giving an arbitrary contributor's PR job the production DB password violates trust boundaries.

### 18.2. BuildKit Secret Mounts Used Properly

Example Dockerfile using a BuildKit secret mount to install dependencies:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
COPY . .
RUN npm run build
```

A CI job can feed `npmrc` from a secret store into that exact build step. This mount **never becomes a runtime Secret**. Never pass `ARG NPM_TOKEN` or `ENV NPM_TOKEN` through image layers or history.

Still, scripts inside `RUN` can **read and log/copy the secret** into artifacts. BuildKit secret mounts eliminate Dockerfile baking risks, not the need for builder/CI trust isolation and auditing.

### 18.3. CI OIDC and Short-Lived Credentials

Where CI platforms support OIDC federation, publishing jobs can exchange signed, audience-bound job tokens for short-lived registry or cloud credentials. Trust conditions must lock onto project/repository, protected branch, environment, workflow identity, and provider-verified claims.

Notes:

- Untrusted pull request code must never receive production signing or deployment credentials.
- Never share one token across build, sign, deploy, and runtime.
- Never log tokens or pass them in command arguments visible in process lists or history.
- Keep credential TTLs short, with rotation and auditing.
- Builders, caches, and workspaces shared across jobs require their own threat model.

### 18.4. Secret Injection in CI and Deployment

When pipelines run Helm, Kustomize, or templating:

- Never render **real secret values** into YAML in Git, logs, or artifact outputs without proper encryption/protection.
- Never print `kubectl get secret -o yaml` or `base64 -d` into CI logs.
- Never place secrets in Docker labels, annotations, or `ENV`.
- Use references to Secret objects/provider paths paired with identity policies.
- Scope CI identity permissions strictly to required namespaces and operations.
- Verify target environment/tenant before applying so staging secrets never enter prod.

## 19. Credential Leasing, Rotation, and Workload-Scoped Revocation

### 19.1. Credential Lifecycle

```mermaid
flowchart LR
    CREATE["Issue secret with scope + TTL"] --> GRANT["Bind workload identity"]
    GRANT --> ACCESS["App reads/consumes"]
    ACCESS --> MON["Audit + monitor"]
    MON --> ROTATE["Rotate/renew before expiry"]
    ROTATE --> RELOAD["App reconnects/reloads"]
    RELOAD --> REVOKE["Revoke old version"]
    REVOKE --> VERIFY["Verify old credential rejected"]
    VERIFY --> CREATE
```

This loop is conceptual; in practice some credentials are issued fresh rather than renewed, and emergency revocation can occur at any step.

### 19.2. Rotation Is More Than Updating a Secret Object

Complete rotation requires:

1. Create the new credential at the **backend** (DB, API provider, cloud IAM).
2. Store the new version in the secret manager with auditing.
3. Deliver the new version to the workload via mount, agent, or API.
4. Ensure the app reloads/reconnects cleanly.
5. Shift traffic and health checks onto the new credential.
6. Revoke the old credential at the backend and confirm denial.
7. Monitor logs, performance, and rollback/dual-key windows.

Updating a Kubernetes Secret env without restarting the app leaves processes using the old value. Swapping mounted files before the backend enables the new credential breaks auth. Changing the secret manager without revoking the old DB user leaves leaked credentials valid.

### 19.3. Static vs. Dynamic Credentials

| Attribute | Static Credential | Dynamic / Leased Credential |
|---|---|---|
| Lifetime | Can stay long-lived unless governed | Typically short / TTL-bound |
| Authentication | Pre-issued value | Provisioned per identity, role, and lease |
| Rotation | Requires active workflow | Can auto-issue and renew |
| Revocation | Backend-dependent, can lag | Can tie to lease/provider mechanics |
| Principal audit | Hard if shared across apps | Granular per issued credential |
| Primary risk | Long-lived tokens, broad sharing | Renewal failures, lease exhaustion, stale app caches |

Not every backend supports dynamic DB credentials. Where unavailable, static secrets can still be safe when **isolated per workload, tightly scoped, rotated regularly, audited, and tested for revocation**.

### 19.4. Overlap Windows and Zero-Downtime Rotation

Some backends allow **dual keys** or concurrent credential versions for smooth transitions:

```text
T0: credential A active
T1: issue credential B, deliver to new/reloading workloads
T2: app reloads/reconnects, verify B works
T3: revoke A after approved grace period
T4: verify A is rejected
```

Never let grace periods linger indefinitely. During key compromise incidents, prioritize **emergency revocation** proportional to risk, even at the cost of partial service disruption.

## 20. Audit Trails: Who Read Which Secret, When, and With What Decision?

### 20.1. Minimum Audit Event Fields

A secret access event should record:

```text
timestamp UTC
principal/workload identity
namespace / tenant / environment
provider or Kubernetes API endpoint
secret resource/path + version (if permitted)
action: read/list/write/rotate/delete
authorization decision: allow/deny
source workload/pod/node correlation
request ID / trace ID
policy version
redacted or policy-hashed credential/token ID
```

**Never log secret values**, private keys, or raw tokens in audit logs. Because even secret paths can be sensitive metadata, protect log retention and access controls per policy.

### 20.2. Kubernetes API Audits Alone Are Not Enough

Secrets mounted into Pods do not generate **a Kubernetes API `get secret` event each time a process reads the file**. When an app reads a local Secret volume:

- Kubelet already fetched and projected the Secret into the Pod.
- The process reads bytes via the local filesystem.
- Kubernetes API auditing does not log every process `open()`/`read()` call.
- Detecting local file access requires runtime/file auditing/EDR or app-level telemetry, balanced against performance and privacy.

Therefore, "zero API `get secrets` events" **never proves** no workload read a mounted Secret.

### 20.3. Alerts Worth Tracking

| Signal | Source | What to Investigate |
|---|---|---|
| SA suddenly performs `list secrets` | API audit/RBAC event | Escalation or controller misconfiguration |
| Pod references unallowlisted Secret | Admission/PodSpec inventory | Pod creation bypass or configuration drift |
| Spike in external store denies | Provider audit | Path probing, bad policy, compromised workload |
| CI principal accesses production secret | CI/cloud IAM audit | Trust boundary violation |
| Secret read outside deploy/normal hours | Secret manager audit | Legitimate maintenance vs. misuse |
| Excessive token TTL or rapid renewals | Auth telemetry | Credential misuse or renewal loop |
| App sends traffic to unapproved domain | Egress/runtime telemetry | Exfiltration risk |
| Added `secrets:*`/`ClusterRoleBinding` grants | IaC review/Kubernetes audit | Privilege expansion |
| Secret rotation failures / stale app | App/provider metrics | Outage risk and lingering old tokens |
| New Pod runs SA with cloud admin role | Admission/IAM correlation | Workload identity misuse |

Alerts need owners, runbooks, calibrated sensitivity, and synthetic testing so teams do not suffer alert fatigue.

## 21. Incident Response When a Workload May Have Read Out-of-Scope Secrets

### 21.1. Establish **Exposure Conditions** First

A finding such as "Pod mounts Secret volume" proves only that the process **had read capability**. To scope an incident, collect:

- Pod, ServiceAccount, namespace, UID, and active timeframe.
- Secret object/path/version and mounted keys.
- Host/node and container runtime context.
- Kubernetes API, RBAC, and admission events.
- External secret provider access logs and token issuances.
- App access/egress logs, process/network telemetry.
- Which CI job or user created/modified the PodSpec, RoleBinding, or ExternalSecret.
- Backend account activity (DB queries, cloud API calls).
- Secret rotation and revocation timestamps.

Without evidence of actual reads, do not state theft as proven fact; however, if an attacker-controlled process could read the secret, treat it as **potential exposure** and prioritize rotation per risk.

### 21.2. Blast-Radius-Driven Response

```mermaid
flowchart TD
    ALERT["Suspicious secret access / Pod compromise"] --> ID["Identify workload identity + mounts + tokens + resource scope"]
    ID --> EVID["Preserve logs, audits, PodSpec, provider auth events"]
    EVID --> SCOPE{"What backend rights did the credential hold?"}
    SCOPE -->|"Narrow"| LIM["Isolate service/namespace scope appropriately"]
    SCOPE -->|"Broad/admin"| WIDE["Expanded IR: cloud/DB/registry/CI and impacted tenants"]
    LIM --> ROT["Revoke/rotate secrets + identity tokens"]
    WIDE --> ROT
    ROT --> FIX["Fix policy/Pod admission, images, and root cause"]
    FIX --> VALID["Negative tests, audit/monitoring, trusted rollout"]
    VALID --> LESSON["Review blast radius and separation of duties"]
```

Do not immediately delete Pods or Secrets if doing so destroys needed forensic evidence, unless emergency containment per organizational runbooks prioritizes halting ongoing exfiltration. If node or control-plane compromise is confirmed, respond at the host/cluster level rather than merely rotating one Secret.

### 21.3. Revoking Identity and Revoking Credentials Are Distinct Actions

- Disabling or deleting a RoleBinding blocks **future API calls** by that principal.
- Revoking ServiceAccount tokens or rotating issuer/trust settings requires provider-specific steps; previously issued JWTs can remain valid until expiry if relying parties skip revocation/binding checks.
- Rotating/revoking DB or API credentials blocks leaked values **at the backend**.
- Stopping a Pod halts ongoing reads of mounted secrets, yet does not recall copies already exfiltrated.
- Deleting a Kubernetes Secret object **does not revoke** cloud access keys or database passwords.

### 21.4. Suspecting Privilege Escalation via Pod Creation

Check which actors can:

1. Create Pods using a privileged SA.
2. Mount arbitrary Secret volumes in the namespace.
3. Create/edit `ExternalSecret` objects requesting other remote paths.
4. Use Kubernetes API impersonation or RBAC `bind`/`escalate`.
5. Access kubelet, node, or container runtime sockets.
6. Read backups, etcd, or cloud metadata credentials.

Simply "removing RBAC `get secrets` from an SA" fails if these other paths stay open.

## 22. Practice 1 — Designing a Least-Privilege Matrix for Four Workloads

### 22.1. Problem Statement

A company runs namespace `shop-prod` with four workloads:

- `checkout-api` queries a read-only DB.
- `payment-worker` calls a payment provider.
- `reporting-cron` exports metrics to a data warehouse.
- `rotation-operator` rotates payment credentials.

The external secret store holds paths:

```text
kv/prod/shop/checkout/db-ro
kv/prod/shop/payment/provider-api
kv/prod/shop/reporting/warehouse-ro
kv/prod/shop/platform/root-admin
```

Currently the company grants a single token `kv/prod/shop/*` with `read, list, update, delete` to all four workloads.

### 22.2. Task

Build the matrix:

| Principal | Resource | Read | List | Write/Rotate | Delete | Expected |
|---|---|---|---|---|---|---|
| `sa-checkout` | `checkout/db-ro` | Allow | Deny | Deny | Deny | PASS |
| `sa-checkout` | `payment/provider-api` | Deny | Deny | Deny | Deny | PASS |
| `sa-payment` | `payment/provider-api` | Allow | Deny | Deny | Deny | PASS |
| `sa-reporting` | `reporting/warehouse-ro` | Allow | Deny | Deny | Deny | PASS |
| `sa-rotator` | `payment/provider-api` | Per runbook | Deny unless needed | Allow scoped | Per policy | REVIEW |
| Any app SA | `platform/root-admin` | Deny | Deny | Deny | Deny | PASS |

This table states the **intended policy**, not proof the provider enforces it. Learners must also specify:

1. Bound SA names/namespaces and provider identities.
2. Prod vs. staging and tenant boundaries.
3. Actual DB/provider permissions attached to each credential inside the secret.
4. TTL, rotation, audit events, and owner per secret.
5. How to verify **deny** decisions using provider-approved tools.
6. Why the existing wildcard token must be revoked after migration.

### 22.3. Follow-Up Questions

If `rotation-operator` updates secrets via API, should it receive `delete` on all secrets? No—grant only required actions/paths, enforce approvals, and keep the rotator from reading unrelated secrets.

If a service runs two replicas, should you create two cloud IAM admin principals? No—determine per-service, per-instance, or dynamic per-Pod identity per threat model; **never grant admin rights just because replicas hold tokens**.

**Passing criteria:** at least four explicit deny tests and zero broad `*` wildcards for normal applications.

## 23. Practice 2 — Auditing Kubernetes RBAC `get` on One Secret

### 23.1. Prerequisites

This exercise can be done as a **paper review**. If executed, run only in an authorized lab namespace, verified Kubernetes context, and synthetic ServiceAccount/Role/RoleBinding with no real secrets.

Sample Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-demo-only
  namespace: secret-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-app-credential"]
    verbs: ["get"]
```

Matching RoleBinding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-demo-only-bind
  namespace: secret-lab
subjects:
  - kind: ServiceAccount
    name: demo-reader
    namespace: secret-lab
roleRef:
  kind: Role
  name: read-demo-only
  apiGroup: rbac.authorization.k8s.io
```

ServiceAccount `demo-reader` must already exist in the lab namespace; a RoleBinding does not create the ServiceAccount.

### 23.2. Checking Permissions Under Approved Impersonation

In a lab cluster, if the operator is **authorized to impersonate** the ServiceAccount:

```bash
kubectl config current-context

kubectl auth can-i get secrets \
  --resource-name=demo-app-credential \
  -n secret-lab \
  --as=system:serviceaccount:secret-lab:demo-reader

kubectl auth can-i get secrets \
  --resource-name=other-demo-secret \
  -n secret-lab \
  --as=system:serviceaccount:secret-lab:demo-reader

kubectl auth can-i list secrets \
  -n secret-lab \
  --as=system:serviceaccount:secret-lab:demo-reader
```

**Important:**

- `kubectl auth can-i` invokes an authorization review; it will be rejected if the caller **lacks impersonation rights**. Rejection does not tell you what permissions the SA holds; use an authorized evaluation path.
- `yes/no` results reflect **all effective RBAC bindings** in the lab cluster, not just the new Role; any other binding on the SA alters the outcome.
- These commands never read **Secret data values**.
- Never grant yourself impersonation or `cluster-admin` solely to run the lab.

### 23.3. Expected Policy Outcomes Without Extra Bindings

| Test | Expected | Rationale |
|---|---|---|
| `get demo-app-credential` | yes | Matches `resourceNames` |
| `get other-demo-secret` | no | Name not listed |
| `list secrets` | no | `list` not granted |
| `watch secrets` | no | `watch` not granted |
| `update demo-app-credential` | no | Read-only |
| `get secret` in another namespace | no | Namespaced Role |

If an unexpected `yes` appears, inspect the full RBAC graph and SA bindings—never dismiss it as a `kubectl` bug without checking.

### 23.4. Advanced Questions

1. Does this Role govern whether a Pod can mount a Secret volume? **No**, that is a separate path.
2. Should `list secrets` be granted just to check whether a Secret exists? **No**, if the workload only needs `get` on a known name.
3. What risk can a user with Pod creation rights in `secret-lab` pose even without RBAC `get secrets`? **Referencing the Secret in a Pod and reading the file**.
4. If the SA disables API token auto-mounting, is the Role completely useless? **No**; when an app needs the API token, an approved projected token can be supplied.

**Passing criteria:** clearly distinguish authorization reviews from reading Secret values, and accurately explain impersonation limits.

## 24. Practice 3 — Secret Volumes, File Permissions, and Service Identity

### 24.1. Safety Conditions

Deploy only in an **authorized lab namespace**, never with production passwords. Without a lab cluster, complete via YAML review and reasoning about expected behavior.

Example Secret holding a **public demo string**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-app-credential
  namespace: secret-lab
type: Opaque
stringData:
  token: "DEMO_NOT_A_SECRET_FOR_LEARNING"
```

This value **is not a real credential**. Never use `kubectl get secret -o yaml` to print production Kubernetes Secrets, as base64 decodes trivially.

### 24.2. Pod Mounting One Demo Key

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-volume-reader
  namespace: secret-lab
spec:
  serviceAccountName: demo-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - "test -r /run/credentials/token && echo demo-readable; sleep 30"
      volumeMounts:
        - name: demo-credential
          mountPath: /run/credentials
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: demo-credential
      secret:
        secretName: demo-app-credential
        defaultMode: 0440
        items:
          - key: token
            path: token
```

**Note:** this is a lab Pod; namespace/SA/Secret must exist, image pulls must be allowed, and cluster policies must permit it. `defaultMode` sets file permissions in Kubernetes YAML; check actual group/mode behavior on your platform without assuming every CSI/volume driver treats `fsGroup` identically.

### 24.3. Key Lesson of This Lab

**Even when `demo-reader` lacks RBAC `get secrets`, Kubernetes can still mount the Secret into the Pod** because the node/kubelet delivers it. That is expected Kubernetes behavior, not a bug requiring you to grant `get` to the SA.

Inspect test output without printing secret bytes:

```bash
kubectl get pod demo-volume-reader -n secret-lab

kubectl logs demo-volume-reader -n secret-lab -c reader
```

Expected logs output `demo-readable` if the file mounted and permissions allow the UID/GID to read it. Never run `cat /run/credentials/token` to prove contents; the goal is testing **permissions**, not disclosing values.

### 24.4. Negative Condition Review

- Remove the Secret volume from PodSpec -> file disappears (unless delivered elsewhere).
- Wrong Secret name/key -> container startup can fail per configuration.
- Change `securityContext`/permissions -> process may lose read access.
- Mount the volume into a sibling sidecar -> sidecar gains new access requiring review.
- Another actor permitted to create Pods references the same Secret -> admission/workload-create policies are required to block this.

**Passing criteria:** explain why SA RBAC `get secrets` and in-Pod file permissions are two separate control layers.

## 25. Practice 4 — Analyzing the Pod Creation Bypass Path

### 25.1. Scenario

In namespace `payments`:

- User A **lacks** API `get secrets` permission.
- User A **holds** `create pods` and can pick arbitrary images and volumes.
- Secret `payment-provider-token` exists.
- No admission policy restricts Secret references.
- The Pod runs code controlled by A.

### 25.2. Questions

1. Can you claim User A cannot read `payment-provider-token`? **No**.
2. What indirect access path exists? **Create a Pod mounting the Secret and run code reading the file**.
3. If User A's Role uses `resourceNames` restricting reads to another Secret, does that block the Pod volume path? **No**.
4. Which controls must constrain this? **Pod/PodTemplate create/update permissions, namespace segmentation, admission allowlists, SA restrictions**.
5. Should you grant `cluster-admin` to test this? **No**; verify on paper or with synthetic resources in an isolated lab.

### 25.3. Desired Policy Example (Pseudocode)

```text
ALLOW create Pod in namespace payments IF:
  requester is approved deployment identity
  Pod.serviceAccountName in allowed_SAs_for_requester
  every volume.secret.secretName in allowlist[workload_identity]
  every env.secretKeyRef.name in allowlist[workload_identity]
  every projected secret source conforms to approved policy
  Pod has no disallowed hostPath, privileged, hostPID or runtime socket mount
  image registry/digest and securityContext satisfy baseline
ELSE DENY
```

This is **pseudocode**, not applyable policy YAML. A real policy engine must also cover `envFrom.secretRef`, init containers, ephemeral containers, and secrets injected by CSI or external operators—never inspect only `spec.volumes[].secret` and claim full coverage.

### 25.4. Evaluation Model

| Path | Policy Owner | Failure If Unchecked |
|---|---|---|
| API `get/list/watch` Secret | Kubernetes RBAC | Direct API reads |
| Create/patch Pod with `secretRef` | Workload RBAC + admission | Indirect read via Pod |
| `SecretStore`/`ExternalSecret` CRD | CRD RBAC + admission | ESO abused as confused deputy |
| CSI `SecretProviderClass` | RBAC/admission + provider IAM | Wrong workload mounts external secret |
| Cloud IAM workload federation | Provider trust/policy | Service A reads service B's cloud secrets |
| Node metadata / host sockets | Network/host/runtime policies | Bypass workload identity |

**Passing criteria:** explain at least two bypass paths **that do not invoke the user's API `get secrets` permission**.

## 26. Practice 5 — Reviewing External Secret Manager Policies

### 26.1. Vault KV v2 Scenario

Two ServiceAccounts:

- `payments/checkout-api` needs read access only to `kv/data/prod/checkout/db-ro`.
- `payments/payment-worker` needs read access only to `kv/data/prod/payment/provider-token`.

Weak policy:

```hcl
# ANTI-PATTERN - do not deploy
path "kv/data/prod/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
```

Flaws: broad wildcard, unneeded write/delete rights, potentially shared role, lack of app/env isolation. Note that in KV v2, `list` typically operates on `metadata` paths separately; never assume `list` on `data` alone is sufficient or accurate.

### 26.2. Narrower Policy

```hcl
# Dedicated policy for checkout-api
path "kv/data/prod/checkout/db-ro" {
  capabilities = ["read"]
}
```

Create a **separate** policy for `payment-worker` granting `read` solely on `kv/data/prod/payment/provider-token`. Bind each Vault auth role strictly to its matching SA name and namespace.

### 26.3. Negative Test Checklist

- Checkout identity reads checkout path -> Allow.
- Checkout identity reads payment path -> Deny.
- Checkout identity lists all prod secrets -> Deny.
- Checkout identity updates/deletes checkout secret -> Deny.
- Payment identity reads checkout path -> Deny.
- Same SA name in a **different namespace** uses the prod Vault role -> Deny.
- Expired token or mismatched audience -> Deny.
- App sends self-asserted `namespace=payments` claims bypassing JWT verification -> Deny.

**Do not** instruct learners to read real secrets to verify; use provider policy simulation/audits or approved demo secrets.

### 26.4. Question

If Vault Agent holds a token permitting reads on both payment and checkout, yet the checkout Pod mounts only the checkout file, is provider-side least privilege satisfied? **No.** Compromising the agent or abusing its listener could still use the broad token to read the payment path. Restrict permissions **at the provider**, not just in rendered file outputs.

## 27. Practice 6 — CSI and External Secrets Operator: Spotting Confused Deputy

### 27.1. Hypothetical Architecture

Namespaces `team-a` and `team-b` share an external secret store. One ESO controller can read `kv/prod/*`, while developers can create `ExternalSecret` objects inside their own namespaces. No admission rule restricts remote paths.

### 27.2. Analysis Exercise

User A in `team-a` creates an `ExternalSecret` requesting `kv/prod/team-b/api-key`, targeting a Secret inside `team-a`.

1. Can the external provider let the ESO controller read that path? If controller policy is overly broad, **yes**.
2. Whose identity actually signs/makes the external API request? **The controller identity**, not User A directly.
3. How can User A consume the target Secret? If User A can create Pods in `team-a`, they can mount the synced Secret.
4. Why is blocking User A's Kubernetes RBAC `get secrets` insufficient? Because of the **CRD -> controller -> target Kubernetes Secret -> Pod mount** chain.
5. Where should fixes apply? ESO controller provider IAM, store boundaries, CRD/`SecretStore` creation RBAC, namespace bindings, admission policies, and workload Pod policies.
6. With CSI Driver, does the risk path differ? Yes; evaluate the driver/provider, `SecretProviderClass`, and mount permissions rather than assuming identical ESO flows.

### 27.3. Required Policy Table

| Workload / Actor | Can Create CRD? | Provider Resource Scope | Target Namespace | Gate |
|---|---|---|---|---|
| Team-a trusted deployer | Scoped `ExternalSecret` | `kv/prod/team-a/*` or narrower | team-a | Allow if policy-compliant |
| Team-a ordinary developer | Cannot pick arbitrary remote paths | No global policy | team-a | Deny outside allowlist |
| Team-a ESO controller | Per controller/service design | Only team-a paths | team-a | Allow per job |
| Team-b caller | Separate team-b permissions | Only team-b | team-b | Cannot see team-a |

**Passing criteria:** identify the controller as an **over-privileged deputy** and block invalid requests **before the controller exercises its privileges**.

## 28. Practice 7 — Rotation and Revocation Tabletop

### 28.1. Scenario

`payment-worker` uses a payment provider API key. An attacker may have read old key A via a Pod RCE exploit. The secret manager now holds new key B, yet some Pods still hold A in environment variables and the backend has not revoked A.

### 28.2. Ordered Response Table

| Step | Question | Evidence Required |
|---|---|---|
| 1. Triage | What rights does key A hold; is exposure confirmed or suspected? | Scope/usage logs and incident severity |
| 2. Contain | Can we isolate Pods/egress or revoke A immediately? | Runbook, owner, impact assessment |
| 3. Issue B | Does B have narrow scope and remain unexposed? | Provider audit |
| 4. Deploy B | How does the app receive B (path/file/env)? | Version mapping, rollout logs |
| 5. Reload | Have Pods adopted B? | Synthetic transaction / health test |
| 6. Revoke A | Has the backend rejected A? | Provider deny / credential status |
| 7. Verify | Are any workflows still using A? | Error rates, token usage audit |
| 8. Prevent | Why did A leak or live too long? | IAM/Pod/image policy updates |

### 28.3. Mandatory Points

- Updating only the Kubernetes Secret **does not revoke A** at the payment provider.
- Processes reading env secrets **do not auto-update** when the Secret object changes.
- When key A is compromised, prioritize **early revocation** rather than waiting for scheduled rotation.
- Never leave grace periods open-ended without an owner.
- For dynamic credentials, verify provider token/lease revocation semantics.
- Keep audit evidence **without putting raw keys A or B into tickets**.

### 28.4. Negative Tests

- API calls using A **fail** after revocation.
- API calls using B on authorized endpoints/actions **succeed**.
- B cannot access out-of-scope resources.
- `reporting-job` cannot fetch or use B via the secret manager.
- Unrelated Pods cannot mount `payment-provider-token` when identity/namespace differ and admission is active.

**Passing criteria:** clearly distinguish rotation, app reload, and backend revocation, and plan availability handling during emergency revocation.

## 29. Practice 8 — Docker Compose Secrets and Service Separation

### 29.1. Prerequisites

This can be completed as a **paper review** or in a dedicated Docker/Compose lab workspace with approved demo images. Never put real secrets on command lines, into repositories, or into logs. The YAML below uses **public synthetic data**.

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "test -r /run/secrets/demo_token && echo api-has-token"]
    secrets:
      - demo_token

  reporter:
    image: busybox:1.36
    command: ["sh", "-c", "test ! -e /run/secrets/demo_token && echo reporter-isolated"]

secrets:
  demo_token:
    file: ./lab-demo-token.txt
```

This illustrates per-service grants in Compose on a supporting runtime. `lab-demo-token.txt` should hold only `DEMO_NOT_A_SECRET` in practice, protected with filesystem permissions and `.gitignore`. **Never assume local Compose files are encrypted at rest automatically.**

### 29.2. Questions

1. Which service is granted the secret? **`api`**.
2. Should `reporter` (without a `secrets` declaration) see `/run/secrets/demo_token`? **No, per intended config**.
3. If `reporter` mounts the Docker daemon socket, do service grants still protect the secret? **No**; the socket is an administrative control plane capable of creating/controlling workloads.
4. If both services run under one rootful daemon, does who controls the daemon matter? **Critically**.
5. Is a plaintext local secret file on the host automatically encrypted merely because Compose defines `secrets`? **No**; encryption and host protection depend on driver/implementation and host controls.
6. If the image baked `ENV API_TOKEN=...` during build, do Compose secrets erase it? **No**; image config/layers remain.

### 29.3. Expected Output

When run in a lab supporting secret grants:

- `api` prints `api-has-token`.
- `reporter` prints `reporter-isolated`.
- Neither container prints the **contents** of the secret file.
- Afterward, delete the demo files and project resources you created per cleanup policy; never run `docker system prune` affecting unrelated assets.

**Passing criteria:** demonstrate why service-level secret consumption is not universal daemon-level authorization.

## 30. Production Architecture Patterns for Workload-Scoped Secret Access

### 30.1. Web API -> Database: Narrow Permissions on Both Ends

**Intended model:**

```text
Namespace: prod-checkout
Pod: checkout-api
ServiceAccount: checkout-api
Identity federation: checkout-production-principal
Secret path: kv/prod/checkout/db-ro
DB credential: checkout_ro with SELECT on required schema
Network: egress allowed only to secret provider and required DB endpoints
Audit: identity, secret path, DB account, action, timestamp
```

Even if a Pod reads `checkout_ro`'s password, that credential must never carry `DROP DATABASE` or cross-tenant access. Where DB dynamic credentials are supported, consider TTLs and lease-based users—testing connection pools and renewal/revocation carefully.

### 30.2. Background Jobs -> Third Parties: Avoid Shared Credentials

A periodic `billing-job` may need a token restricted to `create-invoice`. Sharing a token holding refunds/admin rights across multiple cronjobs turns one compromised job into a broad loss.

Design:

- Dedicated identity for the billing worker.
- Provider token scoped by action/API, environment, and account.
- No tokens in container images or build-time `ENV`.
- Runtime injection via Pod or external auth.
- Appropriate expiry and rate limiting.
- Alerting when tokens are used outside expected job schedules/identities.
- No token sharing between staging and production.
- Image digests and Pod policies verified to curb malware and excess privileges.

### 30.3. Multi-Tenant Platforms

For tenants A and B sharing a cluster:

| Decision | Required Design |
|---|---|
| Namespace/SA | Separate identities per tenant or workload per threat model |
| Secret paths | `kv/prod/tenant-a/*` isolated from `tenant-b/*`, preferably explicit paths |
| External provider | Trust conditions verify tenant principal from validated claims |
| ESO/CSI | Scope `SecretStore`/`SecretProviderClass` per tenant |
| Controller scope | No global provider access without verifying the requester |
| K8s admission | Block cross-tenant Secret refs and SA usage |
| Network | Block unnecessary cross-tenant egress |
| Audit | Correlate tenant ID, namespace, and Pod |
| Blast radius | Never share DB admin accounts or tokens |

Namespace separation **is not a hard multi-tenant security boundary on its own** if node admins, cluster roles, device plugins, or secret controllers hold broad rights. For mutually untrusted tenants, consider separate clusters, node pools, and provider accounts.

### 30.4. Legacy Systems Supporting Only Static Passwords

If an application accepts only `DB_PASSWORD` via environment:

- Scope the secret per workload; never use an admin account.
- Define rolling restarts/updates for rotation.
- Never log environments or dump configs.
- Never store passwords in Dockerfiles, Git, images, or plaintext chart values.
- Restrict Pod creation and namespace deployment rights.
- Plan refactoring to file/provider APIs when risk justifies the effort.
- Maintain a backend/DB revocation runbook for suspected leaks.

You do not have to migrate every legacy app to dynamic credentials overnight; what matters is **least privilege and a verifiable lifecycle**.

## 31. Policy-as-Code: Enforcing "Workloads Only Use Their Own Secrets"

### 31.1. Policy Layers That Must Align

Platforms can enforce admission rules using ValidatingAdmissionPolicy, Kyverno, OPA Gatekeeper, or similar engines. Exact tools and config syntax vary, yet **policy intent** can be stated cleanly:

```text
Principal requesting Pod/Deployment update: deployer identity
Target workload identity: namespace + ServiceAccount + workload name
Allowed Secret references:
  - explicit per-workload allowlist
  - env[].valueFrom.secretKeyRef
  - envFrom[].secretRef
  - volumes[].secret.secretName
  - projected sources and CSI SecretProviderClass
  - initContainers/containers/ephemeralContainers
Forbidden:
  - privileged, hostPath runtime socket, host namespaces when not approved
  - unapproved SA switching
  - secret names outside workload allowlist
  - unapproved external secret store references
Audit:
  - requester, resources, old/new values, policy ID, decision, timestamp
```

**Warning:** these are requirements/pseudocode, not a complete policy implementation. Every policy engine has coverage nuances around nested fields and actor privileges; test `CREATE`, `UPDATE`, controllers, and webhook failure modes.

### 31.2. Reference-Checking Pseudocode

```text
function allowWorkload(pod, requester, policy):
  require requester can deploy this namespace/workload
  require pod.serviceAccountName in policy.allowedServiceAccounts[requester]
  require pod.imageReferences match approved registries and digests

  refs = collectSecretRefs(
    pod.containers[*].env[*].valueFrom.secretKeyRef,
    pod.containers[*].envFrom[*].secretRef,
    pod.initContainers[*].env[*].valueFrom.secretKeyRef,
    pod.initContainers[*].envFrom[*].secretRef,
    pod.volumes[*].secret.secretName,
    pod.volumes[*].projected.sources[*].secret.name,
    pod.volumes[*].csi.volumeAttributes.secretProviderClass
  )

  require every ref in policy.allowedSecrets[
    pod.namespace,
    pod.serviceAccountName,
    pod.workloadIdentity
  ]

  require external secret resources and controller identities satisfy store policy
  require PodSecurity/runtime baseline and no forbidden host mounts
  return ALLOW
```

This is not deployable code: real Kubernetes manifests include complex schemas, controller templates, ephemeral containers, projected tokens, optional refs, and CSI provider variations. **Never ship naive name extraction as enforcement without thorough policy tests.**

### 31.3. Testing Policies With Positive and Negative Cases

| Test | Pod Identity | Secret Reference | Expected Outcome |
|---|---|---|---|
| 1 | checkout | `checkout-db-ro` | Allow |
| 2 | checkout | `payment-provider-token` | Deny |
| 3 | reporting | `checkout-db-ro` | Deny |
| 4 | checkout | `checkout-db-ro` via `envFrom` | Allow if policy permits this channel |
| 5 | checkout | payment token via `envFrom` | Deny |
| 6 | checkout | unapproved `SecretProviderClass` | Deny |
| 7 | checkout | `privileged` + host runtime socket | Deny |
| 8 | developer actor | SA `secret-rotator` | Deny if actor unauthorized for SA |
| 9 | team-a | `ExternalSecret` path `team-b` | Deny |
| 10 | approved rotator | approved paths only | Allow with dedicated controls |

Run tests **on a lab cluster matching your actual policy engine version**. Test not only direct Pod creation, but also modifying PodTemplates on Deployments/Jobs/CronJobs and fail-closed/open behavior when the admission webhook is unavailable.

### 31.4. Why Network Policies Alone Are Insufficient

Network policies can block outbound calls to unapproved secret providers, yet:

- Mounted Kubernetes Secret files are read locally **without making network calls to the API server**.
- Network policies do not restrict credential scope once a token is acquired.
- A workload permitted to reach the provider can still request out-of-scope paths if IAM is too broad.
- Implementations vary in host networking, node traffic, DNS, and CNI features.

Network segmentation is therefore a **complement**, never a replacement for provider-side IAM and admission controls.

## 32. Diagnosing Secret Access Misconfigurations

### 32.1. Never "Fix" `Permission denied` With Wildcards

If `checkout` cannot read its secret:

| Symptom | Valid Hypothesis | Evidence to Collect |
|---|---|---|
| `Forbidden` calling Kubernetes API | Missing RBAC `get`, wrong SA/token/namespace | Auth review, API audit; do not print secret values |
| Pod stuck mounting Secret | Missing Secret/key, wrong namespace, node delivery/CSI failure | Pod events, redacted kubelet/CSI logs |
| File exists, app cannot read | UID/GID/mode/LSM/mount path mismatch | `stat` metadata, `securityContext` |
| Vault `permission denied` | Wrong role/policy path or auth claims | Vault audit (no secrets) |
| Cloud provider `AccessDenied` | Wrong IAM role, resource ARN/path, audience/trust | Cloud audit and identity bindings |
| ESO syncs into wrong Secret | `ExternalSecret`/`SecretStore` mapping, controller policy | CRD spec/status, controller logs |
| Post-rotation app uses old password | Unreloaded env, file cache, connection pool, backend revocation | Token version, app health, DB auth logs |
| Service B reads secret A | Shared principal, broad wildcard, Pod creation bypass | RBAC/IAM graph, admission, provider audit |
| Secret volume "stuck" | `subPath`, kubelet lag, app caching | Mount method, version/timestamps |
| App cannot use new key | Backend not activated, wrong ACL | Provider/backend audit, functional test |

### 32.2. Troubleshooting Workflow

```mermaid
flowchart TD
    A["Workload cannot access secret"] --> B["Identify access path: API, volume, CSI, ESO, cloud"]
    B --> C["Verify principal/namespace/SA/token audience"]
    C --> D["Verify resource path, key, version, and action"]
    D --> E{"Does policy allow exact required access?"}
    E -->|"No"| F["Review need, create approved narrow grant"]
    E -->|"Yes"| G["Check mount/file mode, network/TLS, provider status, app reload"]
    F --> H["Test allow on target resource and deny on others"]
    G --> H
    H --> I["Record evidence, owner, TTL, and monitoring"]
```

Never grant `secrets:*`, attach all Pods to an admin SA, or disable admission/LSMs just to clear an error. Any broader temporary exception requires an owner, security review, expiration date, and rollback plan.

### 32.3. Distinguish AuthN, AuthZ, and Delivery

- **Authentication (AuthN):** workload failed to prove identity -> invalid token, wrong signature/audience/expiry.
- **Authorization (AuthZ):** identity valid, yet policy denies the secret/path/action.
- **Delivery/mount:** access allowed, yet driver, kubelet, volume, or file permissions failed.
- **Backend use:** secret delivered, yet DB/SaaS rejected it or credential expired.
- **Rotation/reload:** secret version updated, yet app holds old version.
- **Availability:** external provider, registry, or cluster component unreachable.

Failing to separate these leads operators to grant extra permissions for a file-mode or DNS error, needlessly expanding blast radius.

## 33. Production Readiness: Workload Secret Access Checklist

### 33.1. Identity and Scope Controls

| Control | Evidence to Retain |
|---|---|
| Dedicated workload/service account | PodTemplate, SA inventory |
| Cloud/Vault identity binding | Trusted issuer/subject/audience and policy ID |
| No broad wildcards | IAM/Vault/K8s RBAC policy diffs, test results |
| Read access limited to required secrets | Principal-resource-action matrix |
| Rotate/write rights separated from apps | Privileged rotator identity/approval |
| Environments/tenants isolated | Namespace/provider path/role separation |
| Unused `list/watch secrets` omitted | Effective RBAC review |
| Cross-workload deny tests | Auth review / provider policy logs |

### 33.2. Pod Injection Controls

| Control | Evidence |
|---|---|
| Secret mounts/env only on required workloads | Effective PodTemplate post-admission |
| Pod/Deployment create/patch rights reviewed | RBAC/admission and audit |
| Secret reference allowlist | Admission policy test matrix |
| SA token auto-mount disabled if unused | SA/Pod spec and runtime check |
| CSI `SecretProviderClass` restricted | Provider IAM and CRD permissions |
| ESO controller prevented from becoming broad deputy | External store IAM, CRD policies |
| File modes/UID/GID aligned | Secret mount metadata, process identity |
| `hostPath`/runtime sockets/`privileged` blocked | Pod Security/admission + runtime telemetry |

### 33.3. Lifecycle Controls

| Control | Evidence |
|---|---|
| Secret owner and consumer inventory | Asset catalog |
| Encryption at rest and protected backups | Cluster/KMS policy, audit, backup access |
| Zero credentials in images/build logs | SBOM/image history/secret scans, CI review |
| TTL/rotation schedule | Provider policy and drill results |
| App reload/reconnect tested for rotation | Integration test |
| Backend revocation verified | Deny logs / credential status |
| Audits omit secret values | Log schema, redaction sampling |
| Alerts and incident playbook | Simulated incident records |
| Break-glass gated by approval/expiry | Access logs, post-event review |

### 33.4. Security Exceptions

A legacy workload might temporarily require a shared credential during migration. Document:

- Specific risk and all co-affected workloads.
- Owner, approver, and expiration date.
- Roadmap to separate identities and credentials.
- Compensating network/egress monitoring and rate limits.
- Rotation/revocation plan if any single consumer is compromised.
- List of potentially impacted assets/tenants.
- Periodic checks and alerts if the exception expands.

**An exception never turns a shared admin grant into least privilege.** It merely tracks governed interim risk.

## 34. Common Misunderstandings

| Misconception or Partial Truth | Accurate Understanding |
|---|---|
| "Putting a secret in Kubernetes means it is encrypted." | Secret `data` is base64; encryption at rest and additional controls are needed. |
| "If a Pod's SA lacks RBAC `get secrets`, the Pod cannot mount Secrets." | Kubelet mounts referenced Secrets via node-level mechanisms. |
| "A user without `get secrets` cannot view Secrets." | Pod creation rights can enable indirect reads via mounts unless blocked by policy. |
| "A Role with `resourceNames` fully protects the namespace." | Must also control Pod creation/PodTemplates, other bindings, and provider IAM. |
| "Read-only mounts prevent copying secrets." | Read-only stops writes to the mount; processes can still read and exfiltrate. |
| "`runAsNonRoot` prevents all Secret leaks." | Non-root apps still read granted secrets. |
| "A sidecar can read a secret without the app getting it." | If the sidecar writes to shared storage, the app may read per file perms; verify. |
| "Namespaces are absolute tenant walls." | Cluster admins, nodes, controllers, CSI, and external IAM can cross namespaces. |
| "Sharing `default` SA is harmless if permissions are read-only." | Shared identities hinder scoping and auditing, especially with broad cloud IAM. |
| "Expiring tokens are safe even if stolen." | Attackers can use them before expiry; scope, audience, and revocation still matter. |
| "Naming cloud secret paths after apps acts as access control." | Provider IAM/policies enforce path and action boundaries. |
| "CSI `SecretProviderClass` lists one path, so it acts as an ACL." | Underlying provider credentials/identities must be equally restricted. |
| "Giving ESO controller admin read across everything is harmless." | `ExternalSecret`/`SecretStore` can turn it into a confused deputy. |
| "`list secrets` returns only names." | Kubernetes API list responses normally include full Secret data; highly sensitive. |
| "Disabling SA token auto-mounting blocks all secrets." | Does not block Secret volumes or other external identity paths. |
| "Updating a Kubernetes Secret updates app env right away." | Injected process environments do not auto-refresh. |
| "Secret volumes always update immediately." | Propagation has latency, and `subPath` has special update limits. |
| "Editing the Secret object completes rotation." | Must rotate/revoke at the backend and reload the app. |
| "Deleting the Pod or Secret revokes copied tokens." | No; revoke credentials at the backend and identity per runbook. |
| "Kubernetes API audits log every app read of a Secret volume." | In-container file reads do not emit API `get` events. |
| "Docker Compose `secrets` always use encrypted vaults." | Can be local host file bind mounts requiring host protections. |
| "Rootless Docker means the socket can be shared with any app." | A rootless socket still controls all assets of the daemon owner. |
| "BuildKit secret mounts solve runtime credentials." | They serve build steps; runtime secrets have a separate path and lifecycle. |
| "Each secret needs only an owner, not a consumer list." | You must know every consumer to rotate and revoke safely. |
| "NetworkPolicy replaces provider IAM." | It neither blocks local file reads nor limits API actions over permitted connections. |
| "Zero secret scanner findings mean no exposure." | Secrets can still leak in runtime memory, volumes, logs, or unsupported formats. |
| "No deny alerts means access is blocked." | Requires explicit negative tests from exact principals/contexts. |
| "Workload identity can trust user-supplied Pod labels." | Providers must validate signed/authorized identity claims. |

## 35. Review and Self-Check Questions With Answers

### 35.1. Self-Assessment Checklist

- [ ] I distinguish secret, credential, workload identity, resource, and action.
- [ ] I can build a production principal x resource x action matrix.
- [ ] I understand why a shared admin token expands blast radius.
- [ ] I distinguish Kubernetes API RBAC from Pod Secret volume delivery.
- [ ] I can explain the risk when a user holds `create pods` without `get secrets`.
- [ ] I know how to avoid `list/watch secrets` and apply `resourceNames` where suitable.
- [ ] I audit effective RBAC rather than a single RoleBinding.
- [ ] I assign dedicated ServiceAccounts across distinct trust boundaries.
- [ ] I disable SA token auto-mounting when an app does not call the API.
- [ ] I understand issuer, audience, expiry, and provider identity bindings.
- [ ] I check file modes and mount scopes, never confusing read-only with confidentiality.
- [ ] I keep real secrets out of Docker images, Git, CI logs, and chart values.
- [ ] I recognize external secret managers do not protect apps suffering RCE.
- [ ] I distinguish CSI mounts from ESO syncing into Kubernetes Secrets.
- [ ] I govern `ExternalSecret`/`SecretStore` creation rights and controller identities.
- [ ] I prevent cloud metadata / node roles from bypassing workload IAM.
- [ ] I separate build secrets from runtime secrets.
- [ ] I verify rotation/reload/revocation end to end.
- [ ] I know Kubernetes API audits do not log individual reads of local Secret files.
- [ ] I execute or analyze negative tests across two workloads.
- [ ] I maintain incident playbooks and time-bound break-glass controls.
- [ ] I distinguish `UNKNOWN` from `PASS` when provider/cluster evidence is missing.
- [ ] I connect secret scoping to host hardening, image security, Pod policies, and monitoring.

### 35.2. Review Questions

1. **What does workload-scoped secret access control mean?** Each workload principal can access only the exact secrets and actions required for its role.
2. **Why should each app have its own ServiceAccount?** Simplifies IAM/RBAC binding, auditing, and blast-radius containment.
3. **Is a base64-encoded Secret encrypted?** No.
4. **Is a Kubernetes Role granting `get secrets` required for a Pod to mount a Secret?** No.
5. **Who fetches Secrets to mount into a Pod?** Kubelet/node via Kubernetes' secret delivery mechanism.
6. **Can an actor with `create pods` but no `get secrets` pose a risk?** Yes, if they can create Pods referencing Secrets.
7. **What does `resourceNames` in RBAC accomplish?** Narrows access to named resources for applicable verbs.
8. **Why avoid `list secrets`?** It returns data across many objects unnecessarily.
9. **Does a read-only Secret volume stop an app from reading and copying it?** No.
10. **Does `automountServiceAccountToken: false` block Secret volumes?** No.
11. **What should be checked on projected service account tokens?** Issuer/signature, audience, expiry, subject/binding, and trust policies.
12. **What is wrong with sharing one cloud IAM role across checkout and reporting?** Grants excess permissions and prevents separate auditing/revocation.
13. **Is naming a secret manager path an ACL?** No; policies enforce access.
14. **Does a Vault policy reading one KV v2 data path need metadata list rights?** Not if the app only reads one known secret.
15. **Can a CSI provider identity hold broader rights than the app needs?** Yes; audit and narrow it.
16. **How does ESO differ from CSI?** ESO typically syncs into Kubernetes Secrets; CSI mounts directly via the provider.
17. **What is confused deputy in ESO?** A lower-privileged actor instructs an over-privileged controller to fetch secrets on their behalf.
18. **Can a Pod without a Kubernetes API token read an external secret?** Depending on the provider/identity path, yes—via CSI or other mechanisms.
19. **Do BuildKit secret mounts embed credentials into the final image by default?** No by design, though build scripts can leak them if copied or logged.
20. **Does `secrets` in `docker-compose.yml` mean encryption at rest?** Not automatically.
21. **Are Swarm secrets and Compose file-backed secrets identical?** No; implementations and trust boundaries differ.
22. **Why must runtime DB credentials be least-privilege inside the DB itself?** K8s/provider policies do not restrict DB-side account rights.
23. **Does updating a Kubernetes Secret env change values inside a running process?** No.
24. **Do Secret volumes always update immediately?** No; propagation latency and `subPath` caveats apply.
25. **How does rotating a secret differ from revoking it?** Rotation issues and rolls out a new version; revocation invalidates the old version at the backend.
26. **Does deleting a Pod stop an attacker from using an already-copied token?** No.
27. **Does Kubernetes auditing record every file read from a Secret volume?** No.
28. **If authentication fails, should you immediately open a wildcard policy?** No; diagnose AuthN, AuthZ, delivery, and root cause.
29. **When multiple RoleBindings exist, can you judge effective access from one Role?** No.
30. **What does a good deny test prove?** That the target principal cannot access out-of-scope resources/actions on the tested path.
31. **Why audit who can create/modify PodTemplates?** They can indirectly pull Secrets into workloads they control.
32. **If an external manager denies access while volume mounts fail, should you blame K8s RBAC?** Not automatically; trace provider, CSI/ESO, and file mode layers.
33. **Does Secrets Store CSI always require creating a Kubernetes Secret object?** Not by default; depends on provider/features.
34. **Why not rely on Kubernetes namespaces as the sole tenant boundary?** Controllers, nodes, admins, and IAM may cross namespaces.
35. **Does workload identity federation eliminate token theft risk?** No; short-lived tokens remain usable until expiration.
36. **If a Pod is suspected of reading an admin secret, what comes first?** Triage/contain per runbook, preserve evidence, and determine blast radius/credential scope.
37. **What IR impact comes from sharing one production credential across 10 apps?** All consumers may need rotation/redeployment and full usage auditing.
38. **If an image scan reports zero findings, are secrets completely safe?** No; runtime, provider, IAM, and Pod policies are still required.
39. **How do you verify an app survives rotation?** Test app reload/reconnection, functional paths, and backend denial of old credentials.
40. **What is the strongest combined defense?** Provider/backend least privilege + verified identities + Pod admission/RBAC + runtime hardening + monitoring + rotation.

## 36. References and Conclusion

For real deployments, always consult official documentation matching your exact **Kubernetes, secret provider, CSI/ESO, cloud IAM, Docker, and admission engine versions**:

- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret objects, secret volumes, env injection, updates, and governance.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, access restriction, and administration.
- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — ServiceAccount Roles/RoleBindings, `resourceNames`, escalation, and auth reviews.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identities and auto-mounted tokens.
- [Kubernetes — Service Account Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — projected service account tokens.
- [Kubernetes — Configure a Pod Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `runAsUser`, `fsGroup`, and file access.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — curbing Pod privileges, host namespaces, and volume risks.
- [Kubernetes — Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — policy enforcement on resource create/update.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — storage encryption and KMS.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — segmentation complementing IAM.
- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — CSI secret provider integration.
- [External Secrets Operator](https://external-secrets.io/latest/) — `ExternalSecret`, `SecretStore`, and provider integrations.
- [HashiCorp Vault — Kubernetes Auth Method](https://developer.hashicorp.com/vault/docs/auth/kubernetes) — JWT/SA auth roles and token review.
- [HashiCorp Vault — Policy Concepts](https://developer.hashicorp.com/vault/docs/concepts/policies) — paths and capabilities.
- [AWS EKS — IAM roles for service accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html) — binding SAs to cloud IAM.
- [Google Cloud — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity) — identity federation on GKE.
- [Microsoft Azure — Workload Identity](https://azure.github.io/azure-workload-identity/docs/) — federated identity for workloads.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret/SSH mounts, build vs. runtime.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) — service-level secret grants.
- [Docker Docs — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/) — Swarm secrets.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — full-lifecycle container protection.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — governance, provisioning, rotation, and access control.

**Conclusion:** Workload-scoped secret access control does not mean merely dropping a password into a `Secret` object or granting a `get` Role. It starts with **verified workload identity -> exact secret/resource -> minimal actions -> target backend permissions -> delivery channel (API, volume, CSI, ESO, cloud IAM) -> positive and negative access tests -> rotation/revocation lifecycle -> auditing and incident response**. In Kubernetes specifically, **API RBAC to read Secrets is independent of Pod Secret volume mounting**, and **Pod or `ExternalSecret` creation rights can open indirect access paths**. Combining dedicated identities, provider-side authorization, Pod admission, least-privilege credentials, file/process security, and negative tests contains blast radius if a container is compromised while preserving auditability and recovery across DEVSECOPS_CONTAINER_SECURITY.
