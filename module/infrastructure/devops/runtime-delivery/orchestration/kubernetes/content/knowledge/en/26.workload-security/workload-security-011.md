# Coordinating Pod Policy, RBAC, NetworkPolicy, and Data Protection

## 1. Why Does Workload Security Require Multiple Coordinated Layers?

A payment system running via Deployments in Kubernetes may look securely configured on paper: containers run non-root, Pods live in their own namespace, Secrets sit in Kubernetes, and only one Service is exposed. Yet consider what happens when an application library is exploited for remote command execution inside a container:

1. If the Pod automatically mounts a **ServiceAccount token**, an attacker can call `kube-apiserver` using the workload's own identity.
2. If **RBAC** grants `list secrets` or overly broad workload edit rights, credentials and data belonging to other applications in the namespace can leak.
3. If **NetworkPolicy** does not constrain required connections, the compromised process can probe internal services or exfiltrate data to external endpoints.
4. If Secrets are mounted needlessly, printed to logs, baked into images, or stored in unguarded backups, even tight RBAC cannot protect copies already exposed.
5. If the Pod sets `privileged: true`, `hostPath`, or broad Linux capabilities, impact can break beyond the container boundary.

No **single YAML flag** blocks this entire attack chain. You must coordinate Pod policy, Kubernetes API identity and permissions, workload-to-workload traffic controls, and data/credential lifecycle protection.

This is the focus of **"Coordinating Pod Policy, RBAC, NetworkPolicy, and Data Protection"** in the **Workload Security** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The module aims to build mastery of Kubernetes orchestration—from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—while deploying, monitoring, and troubleshooting clusters according to **desired state** and **safe operational** principles.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **Pod Security Admission / Pod `securityContext`**, **RBAC**, **NetworkPolicy**, and **data protection** controls by what each enforces and where each stops.
- Build a threat model spanning Pod creation, identity assignment, network connections, Secret reads, data processing, and teardown.
- Configure non-root execution, read-only root filesystems, dropped Linux capabilities, seccomp, and `ServiceAccount` tokens under least privilege.
- Explain why permission to create Pods does not allow creating privileged Pods, and why RBAC to read Pods does not govern Pod-to-Pod HTTP traffic.
- Write ingress NetworkPolicies combining default-deny with allowlists, understanding CNI enforcement conditions, egress/DNS handling, and selector/namespace label pitfalls.
- Protect Secrets using RBAC, minimal mounts, encryption at rest, rotation, log/backup/retention hygiene, and network controls.
- Run an integrated lab testing **positive/negative RBAC**, **positive/negative NetworkPolicy**, and a `Restricted`-compliant Pod while recognizing test boundaries.
- Diagnose `403 Forbidden`, admission denials, NetworkPolicy timeouts, and Secret mount failures without broadly relaxing security.

## 2. Control Layer Map: What Does Each Layer Block?

### 2.1. Control Plane, Node/Runtime, Data Plane, and Data

```mermaid
flowchart TD
    D["GitOps / kubectl / controller"] --> AP["kube-apiserver"]
    AP --> AU["Authentication + RBAC authorization"]
    AU --> PS["Admission: Pod Security / quota / policy"]
    PS --> ET["Persist object; controllers/scheduler reconcile"]
    ET --> K["Kubelet + container runtime"]
    K --> P["Pod: UID/GID, capabilities, seccomp, mounts"]
    P --> API["Kubernetes API via ServiceAccount token if mounted"]
    P --> NET["Pod-to-Pod / Service / egress traffic"]
    P --> DATA["Secret, PV/PVC, logs, backups, external data"]
    API --> AU
    NET --> NP["CNI enforcement of NetworkPolicy"]
    DATA --> PROT["RBAC + mount policy + encryption + rotation + retention"]
```

This diagram is a **conceptual model**—not a claim that every request passes one single hook or that every CNI enforces `NetworkPolicy`. Controls operate across separate layers and **cannot substitute for one another**.

| Layer | Primary Mechanism | Decides | Cannot Protect Against Alone |
| --- | --- | --- | --- |
| **Kubernetes API identity** | Client certs, OIDC, ServiceAccount tokens | Who is calling the API? | Linux permissions of container processes |
| **Authorization** | RBAC, configured authorizers | Allowed to `get secrets`, `create pods`, `patch deployments`? | Direct HTTP to apps, Pod-to-Pod TCP flows |
| **Pod admission** | PSA, validating/mutating policies/webhooks | Does the Pod object meet policy before persistence? | Clean images (CVEs), bug-free app logic (RCE), Ready runtime |
| **Runtime hardening** | UID/GID, seccomp, capabilities, mount flags | What can processes do inside the container? | API rights of mounted tokens or TCP routes |
| **Network** | CNI-enforced NetworkPolicy, firewalls, mTLS | Are connections by Pod/namespace/IP/port permitted? | Kubernetes API authorization, reading mounted files |
| **Data** | Secret management, RBAC, encryption, backups, rotation | How credentials/data are issued, stored, backed up, purged | Whether a Pod can launch privileged |
| **Observability** | Audit logs, Events, metrics, runtime logs | Who changed policy and which requests were denied? | Does not replace active policy enforcement |

### 2.2. Attack Paths and Where Each Layer Applies

Suppose the `catalog-api` process is compromised. Defense layers address each step:

| Attack Vector | Risk-Reducing Control | Key Reminder |
| --- | --- | --- |
| Calling API using Pod token | Disable automount when unused; dedicated ServiceAccount; tight RBAC | Unused tokens should **never be mounted** |
| Reading Secrets via K8s API | Tight RBAC on `secrets`; restrict workload create/edit rights | Pod creation rights can open indirect access paths |
| Reaching unrelated internal services | Default-deny + allowlist ingress/egress via capable CNI | Govern Pod labels; NetworkPolicy doesn't authenticate app users |
| Exfiltrating data to Internet | Egress policy, egress gateway/proxy, DNS and firewall rules | Ingress default-deny alone does **not** block **egress** exfiltration |
| Reading mounted Secrets/files | Minimal volume mounts, file modes, non-root, no credential logging | RBAC `deny secrets` never hides already-mounted Secret files |
| Compromising host/kernel | PSA `Restricted`, dropped caps, seccomp, no privileged/`hostPath` | Still relies on kernel/runtime patching |
| Leaking Secrets from Git/etcd/backups | Never commit secrets; encryption at rest/KMS; backup ACLs; rotation | Base64 **is not encryption** |

### 2.3. Policies Must Align With Business Dependencies

In production, security acts as an **operational contract**: which API calls are needed, which service connections are valid, which paths are writable, what data may persist, and who can edit labels and policies. Applying default-deny before inventorying dependencies can break DNS, APIs, or database connections.

Therefore, before flipping to deny-by-default, inventory traffic, prepare positive/negative tests, wire alerts, plan rollbacks, and assign owners. **Never rescue a broken service by widening every policy to `*` or `privileged`.**

## 3. Pod and Runtime Policies: Limiting Blast Radius on App Exploit

### 3.1. Pod Security Standards and Pod Security Admission

Kubernetes defines **Pod Security Standards (PSS)** levels:

- **Privileged:** least restrictive; reserved for infra components genuinely needing host privileges under separate governance.
- **Baseline:** blocks common escalation/host-access patterns without reaching `Restricted` strictness.
- **Restricted:** significantly shrinks container privileges; suited for most application workloads.

**Pod Security Admission (PSA)** enforces those standards via namespace labels and cluster configs:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: defense-app-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

The three modes serve different roles:

| PSA Mode | Outcome |
| --- | --- |
| `enforce` | Can **reject** Pod creates/updates violating the configured standard at admission |
| `audit` | Records violations inside audit annotations when audit logging is configured |
| `warn` | Returns client warnings without blocking solely for warn mode |

These are **Namespace labels**, not a `NetworkPolicy`. Whether policy enforces also depends on PSA enablement in the cluster and the configured version. Namespace labels are sensitive: anyone able to modify them can alter enforcement scope, so protect them via RBAC/admission.

### 3.2. Pod/Container securityContext Example

```yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example.invalid/approved-app:v1
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is an **illustrative Pod spec snippet**, not a deployable manifest with a real image. Each attribute handles a specific control:

- `runAsNonRoot: true` forbids UID `0`; `runAsUser` selects a numeric UID. If an image expects root or leaves user undefined, kubelet may refuse to start the container.
- `runAsGroup` sets the primary GID. `fsGroup`/supplemental groups may be needed for volumes depending on filesystem/CSI behavior.
- `allowPrivilegeEscalation: false` blocks process privilege-escalation paths; it does not replace dropping capabilities.
- `capabilities.drop: ["ALL"]` strips unneeded Linux capabilities.
- `seccompProfile: RuntimeDefault` applies the runtime's default syscall filter; it neither blocks every risky syscall nor eliminates kernel bugs.
- `readOnlyRootFilesystem: true` protects the image rootfs; mount bounded writable `emptyDir`/PVC paths selectively where apps need writes. **PSS `Restricted` does not mandate `readOnlyRootFilesystem` for all Pods**; it is extra hardening.
- `automountServiceAccountToken: false` prevents Pods that don't call `kube-apiserver` from automatically receiving bearer tokens.

Java apps often need writable paths for temp files, heap dumps, logs, or caches. Provision tightly scoped, size-bounded volumes rather than dropping `readOnlyRootFilesystem`. Never store credential-bearing heap dumps on shared or unencrypted volumes.

### 3.3. What PSA Does Not Cover Completely

PSA validates **Pod specifications at admission**, and does not:

- Scan images for CVEs or verify image signatures/provenance.
- Guarantee applications lack SQL injection, RCE, or HTTP data leaks.
- Create ingress/egress `NetworkPolicy` objects.
- Revoke previously issued Kubernetes API tokens or replace RBAC.
- Encrypt Secrets inside etcd.
- Guarantee admitted Pods will schedule or launch cleanly on kubelet.

Governing registries, digests, SBOMs/signatures, runtime activity, and patching requires dedicated supply-chain and admission workflows. **Never treat "PSA `Restricted` PASS" as full workload security certification.**

### 3.4. Admission Differs From RBAC

A user with `create pods` in `defense-app-lab` can submit a privileged Pod yet be rejected by PSA `enforce: restricted`. Conversely, a user lacking `create pods` is rejected by RBAC **before** PSA ever evaluates the spec.

Always inspect `Forbidden` error messages carefully:

```text
User "...": cannot create resource "pods" ...    # typically authorization/RBAC
pods "..." is forbidden: violates PodSecurity ... # typically PSA/admission
```

Never add a `RoleBinding` to fix a `PodSecurity` error, and never downgrade `enforce` to fix missing API permissions.

## 4. RBAC: Bounding Kubernetes API Access by Identity and Verb

### 4.1. ServiceAccount Is Workload Identity, Not an Admin Pass

A Pod may configure:

```yaml
spec:
  serviceAccountName: pod-observer
  automountServiceAccountToken: true
```

When token mounting is enabled, workloads receive a projected `ServiceAccount` token to authenticate against the API server under an identity formatted like:

```text
system:serviceaccount:defense-app-lab:pod-observer
```

Tokens require scoped audiences/expirations and protection as credentials. Services never calling the Kubernetes API **must not** automount tokens merely because they run in-cluster.

### 4.2. Role Defines Permissions; RoleBinding Grants Them to Subjects

Read-only Pod role example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: defense-app-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-observer
  namespace: defense-app-lab
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: defense-app-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
```

This `Role` **grants zero** `list secrets`, `get pods/log`, `create pods/exec`, or `patch deployments` access. A `RoleBinding` applies only inside its own namespace for namespaced resources. To reuse rule sets across namespaces, reference a `ClusterRole` via **per-namespace `RoleBinding`s** rather than granting a cluster-wide `ClusterRoleBinding`.

### 4.3. RBAC Is Allow-Only and Additive

A "read-pods-only" `Role` **cannot subtract** broader permissions granted to that same `ServiceAccount` via another `ClusterRoleBinding`. Effective permissions accumulate across all `RoleBinding`s, `ClusterRoleBinding`s, and group memberships—always audit **effective union permissions**.

Commonly confused permissions:

| Request | Typical RBAC Resource / Verb | Why Sensitive |
| --- | --- | --- |
| `kubectl get pods` | `list pods` | Exposes workload metadata |
| `kubectl logs` | `get pods/log` | Logs can leak user data or credentials |
| `kubectl exec` | `pods/exec` (usually `create`) | Runs commands directly inside containers |
| `kubectl get secrets` | `list secrets` | Reads Secret payloads holding credentials |
| `kubectl patch deployment` | `patch apps/deployments` | Modifies code/Pod specs, enabling indirect data access |
| `kubectl scale deployment` | `deployments/scale` with matching verb | Affects availability and cost |
| Creating RoleBindings to privileged roles | `create rolebindings` plus `bind`/escalation checks | Enables indirect privilege escalation if unchecked |

**Permission to create Pods/Deployments or choose `ServiceAccount`s can grant indirect Secret access** within a namespace even without direct `get secrets`. Govern workload creation, admission, `ServiceAccount` selection, Secret mount scope, and tenancy together—RBAC on `secrets` alone is insufficient.

### 4.4. Checking Your Permissions Does Not Equal Bypassing Admission

```bash
kubectl --context LAB_CONTEXT auth can-i list pods -n defense-app-lab
kubectl --context LAB_CONTEXT auth can-i list secrets -n defense-app-lab
kubectl --context LAB_CONTEXT auth can-i create pods -n defense-app-lab
```

These commands test the **current kubeconfig credential**, not the Pod's `ServiceAccount`. Running `--as=system:serviceaccount:...` requires `impersonate` rights—do not grant broad impersonation just for labs.

Seeing `can-i create pods: yes` **never guarantees** PSA admits a privileged Pod. Likewise, `can-i list secrets: no` does not stop a process from reading Secret files already mounted into its Pod filesystem.

## 5. NetworkPolicy: TCP/IP Boundaries Are Not RBAC

### 5.1. NetworkPolicy Selects Pods by Labels

A `NetworkPolicy` describes allowed **ingress** or **egress** flows for Pods matching `spec.podSelector` in **the policy's namespace**. Actual blocking depends on whether the **CNI/networking dataplane implements `NetworkPolicy`**.

If your CNI lacks `NetworkPolicy` enforcement, the API still creates the objects cleanly while **no traffic is blocked**. Hence `kubectl get networkpolicy` proves nothing about enforcement—always run positive and negative traffic tests.

```mermaid
flowchart LR
    A["approved client (label access=approved)"] -->|"TCP 8080 allowed"| W["web Pod (app=defense-web)"]
    B["unapproved client (access=other)"] -.->|"ingress denied by CNI"| W
    W --> SV["Service / Kubernetes DNS"]
    NP["Default-deny ingress + allow-list ingress"] --> W
```

This illustrates client-to-backend flow; for `Service` traffic, `kube-proxy`/eBPF and the CNI perform DNAT at different stages. Never assume all CNIs observe identical source/destination IPs when writing `ipBlock` rules.

### 5.2. Default-Deny Ingress Plus an Allow Rule

The first policy selects **all Pods** in the namespace and puts them into **ingress-isolated** state:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: defense-app-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

The second permits same-namespace clients labeled `access: approved` to reach **web Pods** on TCP `8080`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-to-web
  namespace: defense-app-lab
spec:
  podSelector:
    matchLabels:
      app: defense-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: approved
      ports:
        - protocol: TCP
          port: 8080
```

**Both policies union their allows**—the second does not overwrite the first. For web Pods selected by both, ingress succeeds only when explicitly permitted by an allow rule. Any live flow must satisfy both the **source's egress policy** (if egress-isolated) and the **destination's ingress policy** (if ingress-isolated).

### 5.3. Selecting Peers Correctly: Labels Are Not Signed Identities

`podSelector` inside `ingress.from` matches Pods **only in the policy's namespace**, not "any Pod cluster-wide." Putting `namespaceSelector` and `podSelector` inside **the same peer list item** creates a logical **AND**; placing them as **separate list items** creates a logical **OR**.

Critically: **Pod labels are neither immutable nor cryptographically signed identities.** Anyone permitted to create/edit Pods or labels in a namespace can slap `access: approved` onto their own Pod. Multi-tenant environments require tight RBAC on Pod/label edits, admission label locks, namespace isolation, and workload authn (such as mTLS) when application-tier caller verification is needed.

### 5.4. NetworkPolicy Does Not Encrypt or Authenticate HTTP by Default

`NetworkPolicy` normally filters L3/L4 traffic by Pod/namespace/IP/port/protocol within CNI scope. It does not:

- Encrypt traffic with TLS.
- Validate JWTs or users on HTTP requests.
- Protect Secret files mounted inside containers.
- Restrict Kubernetes API verbs (RBAC's role).
- Inspect payloads to stop sensitive leaks.
- Guarantee identical handling for `hostNetwork`, node traffic, or special NAT paths.

Even when a client passes `NetworkPolicy`, services still need application authentication/authorization and often TLS/mTLS to verify caller identity.

### 5.5. Do Not Forget Egress When Stopping Exfiltration

Section 5.2 controls **Ingress** only. It **does not prevent** Pods from reaching the Internet, the Kubernetes API, or internal services without source-side egress isolation and network guardrails.

Sample default-deny egress policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: defense-app-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

**DO NOT apply this verbatim to live applications** until you inventory DNS, APIs, databases, telemetry, image/plugin outbound needs, and matching egress allow rules. Blocking all egress breaks DNS lookups, databases, webhooks, object storage, and service dependencies.

### 5.6. DNS and API Egress

Under default-deny egress, Pods resolving `*.svc` generally need egress to the cluster DNS server or NodeLocal DNSCache. **Syntax sample only:**

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
        podSelector:
          matchLabels:
            k8s-app: kube-dns
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
```

**This `spec.egress` snippet is illustrative, not a universal DNS rule.** Depending on CNI/distro, CoreDNS Pod labels, namespace, NodeLocal DNSCache IP, `kube-dns` Service IP, and DNS paths differ—inspect your live topology first. Furthermore, Pods calling `kubernetes.default.svc` also need explicit egress to the resolved API server endpoints/ports; opening DNS alone isn't enough.

Never add a wide `0.0.0.0/0` egress rule and still claim exfiltration is restricted—it opens virtually all IPv4 destinations. Standard Kubernetes `NetworkPolicy` defines no FQDN authorization; domain allowlists or HTTP identities require CNI extensions or egress proxies/gateways if supported.

### 5.7. Nodes and `hostNetwork`: Known Limits

Node-to-Pod flows, `hostNetwork` Pods, `Service` NAT, ICMP, and other protocols vary across CNIs and Kubernetes distributions. Never treat a passing/failing `ping` as proof TCP `NetworkPolicy` works. Test from real source Pods to real Service/Pod IPs and TCP ports matching your deployed CNI.

## 6. Protecting Data Across Secrets, PVs, Logs, Backups, and Network Flows

### 6.1. Kubernetes Secrets Require Multi-Layer Protection, Not Assumed Encryption

`Secret.data` is merely **base64-encoded** in API/YAML. Base64 is encoding, **not encryption stopping authorized readers**. Protect Secrets simultaneously at every stage:

- **Kubernetes API:** RBAC and auditing on `get/list/watch secrets` and rights to create/edit workloads referencing Secrets.
- **etcd/storage:** encryption at rest managed and monitored by platform teams—never assume every cluster encrypts etcd Secrets by default.
- **Node/Pod:** mount paths, file permissions, credential TTLs, and runtime isolation.
- **Application:** keep credentials out of logs, metric labels, error responses, heap/crash dumps, and HTTP replies.
- **Pipelines:** keep plaintext Secrets out of Git, image layers, CI artifacts, tickets, and chat.
- **Backups/snapshots:** encryption, strict access controls, retention caps, and purge workflows for stale copies.

When using KMS or external secret managers, track who holds decrypt rights, sync paths, TTLs/rotation, and failure modes. Using an external manager **does not automatically purge copies** already materialized in Kubernetes or Pods.

### 6.2. Mount Secrets Only Where Strictly Needed

An app serving static public HTML **needs no Secrets mounted**. When credentials are required, mount narrow keys instead of `envFrom`-ing every Secret in the namespace.

Pod snippet example:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
  containers:
    - name: app
      image: example.invalid/app:v1
      volumeMounts:
        - name: db-credentials
          mountPath: /var/run/db-credentials
          readOnly: true
  volumes:
    - name: db-credentials
      secret:
        secretName: app-db-credentials
        defaultMode: 0440
        items:
          - key: password
            path: password
```

**Illustrative `PodSpec` snippet only**, not standalone runnable YAML. `defaultMode: 0440` and `fsGroup` express owner/group-only read intent, yet verify **live filesystem permissions** because projected Secret ownership, kubelet/CSI drivers, admission, and security settings affect actual modes. Never use `0777` to "fix" Secret reads.

When apps only need external tokens, workload identity federation and short-lived credentials reduce reliance on long-lived static Secret passwords—still govern token lifetimes, audiences, access scopes, and logging.

### 6.3. Secrets via Environment Variables vs. Mounted Files

| Injection Method | Operational Behavior | Risks |
| --- | --- | --- |
| `env.valueFrom.secretKeyRef` | Captured at container start; **never auto-updates inside running processes when Secret changes** | Exposed in env dumps/debug output; requires planned restarts/rollouts |
| `envFrom.secretRef` | Imports every key into env vars | Easily over-exposes unrelated credentials |
| `volumes[].secret` | Kubelet updates projected Secret volumes **after sync/cache delay** | App must reload files dynamically; file modes/paths must match |
| Secret volume with `subPath` | `subPath` mounts **receive zero automatic updates** like normal Secret volumes | Credential rotation gets missed easily |
| External secrets / CSI integrations | Behavior depends on driver/provider config | Audit access, rotation, cleanup, and leak paths |

**Updating a Secret in the API never guarantees running apps immediately switch credentials.** Design reload/rollout hooks, overlap windows, and live connectivity checks.

### 6.4. Encryption in Transit and Application Data Protection

A `NetworkPolicy` allowing TCP `443` **does not verify TLS encryption or server certificates**. Enforce TLS/mTLS where confidentiality, integrity, or workload identity matters—and manage cert expirations, private keys, trust chains, rotation, and authz carefully.

When Pods route via gateways or egress proxies, protect data in transit, access logs, and external sinks. Port-level `NetworkPolicy` never substitutes for database user roles, tenant filters, or row-level permissions.

### 6.5. PV/PVCs, Caches, Temp Files, and Residual Data

With persistent PVCs, **deleting a Pod leaves the PVC intact** by default. Even upon deleting a PVC, `PersistentVolumeReclaimPolicy: Delete` vs. `Retain` and the storage driver dictate disk handling—disappearance of the API object **does not prove underlying disk blocks were securely wiped**.

`emptyDir` ties to Pod lifecycle yet briefly lands on node storage before cleanup; memory-backed `emptyDir` counts toward kernel/kubelet memory limits and shouldn't store long-lived secrets.

Temp files, JVM heap dumps, core dumps, backups, DB logs, and `stdout`/`stderr` all risk leaking sensitive data. Bound permissions, sizes, retention, export paths, encryption, and audits. **Never deem "Secrets encrypted in etcd" sufficient if your app logs passwords to stdout.**

### 6.6. Avoid Storing Sensitive Secrets in Broadly Shared Namespaces

Namespaces aid governance without acting as a hard security wall between co-located Pods. Separate workloads of differing trust levels into dedicated namespaces with tight RBAC/admission on workload edits, `ResourceQuota`, `NetworkPolicy`, scoped Secret access—and separate clusters when threat models require it.

## 7. Select Policies by Threat Model Rather Than Paper Checklists

### 7.1. A Concise Threat Model

Before writing workload YAML, note:

1. **Assets:** customer data, API tokens, DB passwords, audit logs, PVCs, private keys.
2. **Actors:** frontend, backend, jobs, operators, developers, CI controllers, namespace admins.
3. **Legitimate paths:** which Pods call the K8s API? Which services reach DBs? Which outbound domains/IPs are valid?
4. **Risks:** RCE, stolen tokens, privileged Pods, cross-namespace lateral movement, secret exfiltration, leaks via logs/backups.
5. **Controls:** PSA/runtime, RBAC, `NetworkPolicy`, TLS, encryption, rotation, auditing, rollback.
6. **Verification:** positive tests for allowed flows and negative tests for flows that must be denied.

### 7.2. Three-Tier System Example

| Component | Kubernetes API | Runtime / Pod Policy | NetworkPolicy | Data |
| --- | --- | --- | --- | --- |
| Frontend | No API needed → `automount: false` | Non-root, `Restricted`, read-only rootfs | Ingress from Gateway only; egress to backend | Zero DB creds mounted |
| Backend API | Disable token unless K8s API required | `Restricted`, size-bounded scratch volume | Ingress from frontend; egress to DB, DNS, required telemetry | Narrow DB Secret mounts, rotation/TLS |
| Queue worker | Strictly required API grants only | Non-root, tuned requests/limits | Egress to queue/object store; deny inbound | Short-lived credentials, encryption |
| Infra operator | Dedicated `ServiceAccount` + resource-scoped RBAC | Dedicated review of elevated needs | Connects strictly to intended API/targets | Heavy auditing, strict secret workflows |

For DB access, opening egress to the DB is only **one prerequisite**; the DB still must authenticate the account and enforce role/table permissions. If an exploited app connects as a superuser DB role, `NetworkPolicy` cannot enforce row-level security.

### 7.3. Interaction Between Labels, RBAC, and NetworkPolicy

Suppose `NetworkPolicy` lets Pods labeled `access: approved` connect to `web`. If an untrusted developer can **create Pods in that namespace** and apply that label, the CNI treats their Pod as an approved peer.

Mitigate via:

- Separating trust tiers into distinct namespaces with label governance.
- Restricting `create/patch pods`, `update deployments`, and namespace label edits in RBAC.
- Enforcing admission rules restricting labels and `ServiceAccount` assignments per team.
- Refusing to treat Pod labels alone as strong identity—layer mTLS or application authorization when threat models require it.

**Combining RBAC/admission with `NetworkPolicy` keeps allowlists trustworthy**, rather than relying on labels named `"trusted"`.

## 8. Phased Defense-in-Depth Rollout Strategy

### 8.1. Observe Before Blocking Live Production Traffic

In running production clusters:

1. **Inventory workloads:** namespaces, owners, `ServiceAccount`s, API verbs, Secret mounts, PVCs, and network dependencies.
2. **Audit Pod specs:** hunt UID `0`, `privileged`, `hostPath`, writable rootfs, broad capabilities, and `default` `ServiceAccount` use.
3. **Audit RBAC:** existing roles/bindings, group bindings, wildcards, `pods/exec`, `secrets`, `bind`/`escalate`.
4. **Measure real traffic:** Service selectors, `EndpointSlice`s, DNS, DBs, telemetry, external APIs, webhooks, node-local services.
5. **Verify CNI enforcement:** confirm policies enforce across every node and Pod network path.
6. **Audit data hygiene:** Secret lifecycles, encryption at rest, logs, backups, snapshots, and rotation.
7. **Test in staging/canary:** enable PSA `warn`/`audit` where appropriate, apply network allowlists to controlled Pods, and run positive/negative tests.
8. **Switch to enforce:** monitor SLOs closely with rollback ready; commit changes to GitOps source of truth and change logs.

Never enable `deny-all-egress` cluster-wide as instant "hardening"—unobserved dependencies will break immediately.

### 8.2. Verification Must Reach Application Behavior

```mermaid
flowchart TD
    A["Reviewed manifest"] --> B["Admitted by API"]
    B --> C["Pod Running + Ready"]
    C --> D["RBAC: exact API verbs"]
    D --> E["NetworkPolicy: exact source/dest/port"]
    E --> F["Data: minimal mounts & access"]
    F --> G["App meets latency / error SLOs"]
    G --> H["Audits & alerts show zero unexpected access/traffic"]
```

A successful `kubectl apply` **never proves** CNI rules enforce, Secrets stay contained, or clients still reach backends. Verify both allowed traffic **and** traffic expected to fail.

## 9. Integrated Lab: Goals and Prerequisites

### 9.1. Lab Design

This lab creates a fresh `defense-app-lab` namespace running PSA `restricted`. Contents:

| Resource | Purpose | Protection Rule |
| --- | --- | --- |
| `ConfigMap/web-content` | Public HTML `"defense-lab-ok"` | Contains zero credentials |
| `Secret/training-marker` | Dummy data testing **RBAC denies Secret reads** | Never mounted into any Pod; not a real password |
| `ServiceAccount/pod-observer` | Probe Pod identity needing Pod listing | RBAC grants `get/list/watch pods` only |
| `Role` & `RoleBinding` | Grants Pod read scope inside lab namespace | Zero `secrets`, `exec`, or cluster-wide rights |
| `Pod/defense-web` | HTTP server on port `8080` serving `ConfigMap` | Non-root, read-only rootfs, zero API token or Secret mounts |
| `Service/defense-web-svc` | In-namespace HTTP via port `80` | `ClusterIP` only; no NodePort/LoadBalancer |
| `Pod/approved-probe` | Client labeled `access: approved` calling K8s API | Token solely for RBAC probe; HTTPS with CA verification |
| `Pod/unapproved-probe` | Client labeled `access: other` | Automount token disabled |
| `deny-all-ingress` | Isolates inbound traffic to all lab Pods | Does not isolate egress on its own |
| `allow-approved-to-web` | Opens only TCP `8080` to server from `approved` Pod | Depends on CNI enforcement and label governance |

**Two test pairs:**

1. **RBAC:** `approved-probe` calls K8s API `list pods` → expects HTTP **200**; `list secrets` → expects **403**.
2. **NetworkPolicy:** before policy, both clients reach the server; post-policy, `approved` succeeds while `unapproved` is blocked (typically a timeout—**not HTTP 403**).

Pairing positive and negative tests separates "things work" from "the guardrail actively enforces."

### 9.2. Mandatory Prerequisites

Appropriate only on **kind/minikube or an authorized test cluster**. Require:

- Unused namespace `defense-app-lab`; if occupied, choose a unique name and update files/commands/Python script consistently.
- Rights to create Namespace, `ServiceAccount`, `Role`/`RoleBinding`, `ConfigMap`, dummy `Secret`, Pods, `Service`, and `NetworkPolicy` **within your authorized scope**.
- Cluster PSA `Restricted` support to validate Pod admission.
- **CNI with live NetworkPolicy ingress enforcement** to test network denial. Some test clusters expose the `NetworkPolicy` API without CNI enforcement; record that limitation cleanly instead of faking a pass.
- Functioning DNS, Service routing, and `kubernetes.default.svc` with no pre-existing egress blocks stopping the API probe.
- Modest CPU/memory for 3 small Pods; `python:3.12-alpine` and `busybox:1.36` permitted by registry/admission.

**Never alter CNI, `kube-apiserver`, PSA, CSI, or cluster-wide RoleBindings just to force a lab pass.** Never use real production Secrets. This lab omits default-deny egress intentionally so we isolate ingress enforcement cleanly while letting the probe reach the Kubernetes API under control.

### 9.3. Preflight Context, Quotas, and Permissions

Replace `LAB_CONTEXT` with your verified kubeconfig context:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace defense-app-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

`NotFound` before creating the namespace is normal. On missing rights or namespace ownership conflicts, **never overwrite or delete someone else's resources**. Once the namespace exists, check `kubectl auth can-i create pods -n defense-app-lab`, `... create networkpolicies`, `... create roles`, and `... create rolebindings`—remembering these evaluate **your current credential**, not the demo `ServiceAccount`.

No single built-in `kubectl` command confirms "the CNI enforces every NetworkPolicy." Evidence comes from **before/after traffic tests** combined with platform CNI details.

## 10. Base Manifests: Restricted Pods, Tight RBAC, and Dummy Data

Save as `workload-defense-base.yaml`—a self-contained manifest for your **own lab namespace**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: defense-app-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-content
  namespace: defense-app-lab
data:
  index.html: |
    defense-lab-ok
---
apiVersion: v1
kind: Secret
metadata:
  name: training-marker
  namespace: defense-app-lab
type: Opaque
stringData:
  marker: "TRAINING_ONLY_NOT_A_SECRET"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-observer
  namespace: defense-app-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: defense-app-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-observer
  namespace: defense-app-lab
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: defense-app-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
---
apiVersion: v1
kind: Pod
metadata:
  name: defense-web
  namespace: defense-app-lab
  labels:
    app: defense-web
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: python:3.12-alpine
      command:
        - python
        - -B
        - -m
        - http.server
        - "8080"
        - --bind
        - 0.0.0.0
        - --directory
        - /site
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: public-site
          mountPath: /site
          readOnly: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 150m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: public-site
      configMap:
        name: web-content
---
apiVersion: v1
kind: Service
metadata:
  name: defense-web-svc
  namespace: defense-app-lab
spec:
  type: ClusterIP
  selector:
    app: defense-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: approved-probe
  namespace: defense-app-lab
  labels:
    app: defense-probe
    access: approved
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  serviceAccountName: pod-observer
  automountServiceAccountToken: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10002
    runAsGroup: 10002
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: python:3.12-alpine
      command: ["python", "-B", "-u", "-c"]
      args:
        - |
          import ssl
          import time
          from pathlib import Path
          from urllib import request, error

          root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
          ctx = ssl.create_default_context(cafile=str(root / "ca.crt"))
          api = "https://kubernetes.default.svc"
          paths = (
              ("pods", "/api/v1/namespaces/defense-app-lab/pods"),
              ("secrets", "/api/v1/namespaces/defense-app-lab/secrets"),
          )
          while True:
              token = (root / "token").read_text(encoding="utf-8").strip()
              for label, path in paths:
                  req = request.Request(
                      api + path,
                      headers={"Authorization": "Bearer " + token},
                      method="GET",
                  )
                  try:
                      with request.urlopen(req, context=ctx, timeout=5) as resp:
                          print(label + ": HTTP " + str(resp.status), flush=True)
                  except error.HTTPError as exc:
                      print(label + ": HTTP " + str(exc.code), flush=True)
                  except Exception as exc:
                      print(label + ": transport/TLS " +
                            type(exc).__name__, flush=True)
              print("---", flush=True)
              time.sleep(30)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 150m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: unapproved-probe
  namespace: defense-app-lab
  labels:
    app: defense-probe
    access: other
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10003
    runAsGroup: 10003
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 1200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

### 10.1. Why Is the Sample Designed This Way?

- **PSA `Restricted`** is enabled via Namespace labels. Every Pod runs non-root with `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`, and `seccompProfile: RuntimeDefault`. `readOnlyRootFilesystem: true` adds hardening without implying PSA requires it directly.
- **Web server** serves only public ConfigMap HTML—**zero Secret mounts** (`training-marker`) and **zero API tokens** since it never calls the Kubernetes API.
- **Dummy Secret** exists solely to verify RBAC denies `list secrets`. `TRAINING_ONLY_NOT_A_SECRET` has zero security sensitivity—**never replace it with a real credential and commit to Git**.
- **`ServiceAccount` `pod-observer`** disables automount by default, while `approved-probe` explicitly sets `automountServiceAccountToken: true` because it calls the API. Both web and unapproved Pods omit tokens.
- **Python API probe** runs `GET` collections and prints **HTTP status codes only**—never tokens, response bodies, or Secret contents—over HTTPS verifying the projected SA CA.
- **Client labels** `access: approved` and `access: other` isolate traffic streams for `NetworkPolicy` comparison. In real production, restrict who may set those labels.
- **ClusterIP Service** keeps traffic strictly inside the cluster forwarding port `80` to `8080` with zero Ingress, NodePort, LoadBalancer, or `hostPath`.
- **`activeDeadlineSeconds: 1200`** caps Pod runtime at ~20 minutes. Timed-out Pods turn `Failed`, while **Namespace, Role, Policies, and Secrets remain**—explicit cleanup is still required.
- **Small requests/limits** bound resource use; neither Python's built-in `http.server` nor these lab limits suit production traffic SLAs.

Tags `python:3.12-alpine` and `busybox:1.36` keep the lesson readable; production requires approved registries, pinned digests, scanning, and supply-chain verification. Never equate PSA approval with image safety.

### 10.2. Do Not Confuse Secret API RBAC With Mounted Secrets

Even though `approved-probe` lacks `list secrets`, if an operator mounted a readable Secret into that Pod, the process would read it under **Linux file permissions** without triggering RBAC per read. This lab **avoids mounting any Secret** so no bypass masks the RBAC check.

Conversely, `defense-web` holds no API token yet can still make outbound network calls without egress isolation—proving **`automountServiceAccountToken: false` never replaces `NetworkPolicy`**.

## 11. Applying NetworkPolicy and Running Integrated Verification

### 11.1. Deploy Base Resources and Check Status

Assuming you substituted `LAB_CONTEXT` and own `defense-app-lab`:

```bash
kubectl --context LAB_CONTEXT apply -f workload-defense-base.yaml
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pods,services,serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n defense-app-lab \
  wait --for=condition=Ready pod/defense-web --timeout=180s
kubectl --context LAB_CONTEXT -n defense-app-lab \
  wait --for=condition=Ready pod/approved-probe --timeout=180s
kubectl --context LAB_CONTEXT -n defense-app-lab \
  wait --for=condition=Ready pod/unapproved-probe --timeout=180s
```

**Expected:** all three Pods reach `Running`/`Ready`, and `defense-web-svc` lists an endpoint targeting `defense-web`. Without a `readinessProbe`, `Ready` alone does not guarantee HTTP is listening yet; the positive HTTP check below verifies live serving.

Inspect `Service` and `EndpointSlice` if needed:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get service defense-web-svc -o wide
kubectl --context LAB_CONTEXT -n defense-app-lab get endpointslices \
  -l kubernetes.io/service-name=defense-web-svc
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe pod defense-web
```

If Pods stick in `Pending`, hit image pulls, or fail PodSecurity, **stop before adding `NetworkPolicy`**. Inspect `describe pod` and Events rather than inflating `ServiceAccount` RBAC.

### 11.2. Verify RBAC Before Network Changes

`approved-probe` polls the Kubernetes API periodically over HTTPS with its projected token. View logs:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  logs pod/approved-probe -c probe --tail=30
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe rolebinding bind-pod-observer
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe role read-pods-only
```

Expected output:

```text
pods: HTTP 200
secrets: HTTP 403
---
```

**Why?**

- `pods: HTTP 200`: token/CA and `ServiceAccount` authenticate properly; `RoleBinding` allows `list pods` in `defense-app-lab`.
- `secrets: HTTP 403`: same identity, yet the role **omits** `list secrets`. This is **desired enforcement**, not an error to fix.
- If you see `secrets: HTTP 200`, halt the demo and audit **unexpected extra bindings/authorizers** granting broad privileges—never dump response payloads or Secret data.
- If logs show `transport/TLS`, separate DNS/routing/CA/API availability from RBAC; if the probe can't reach the API over the network, authorization hasn't been tested yet.

Note again: `kubectl auth can-i` under your own kubeconfig **does not directly evaluate `pod-observer`**. Avoid `--as` unless impersonation is explicitly authorized, and never print raw bearer tokens.

### 11.3. Baseline: Both Clients Must Succeed Before NetworkPolicy

From `approved-probe`, request public HTML via `Service`:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/approved-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://defense-web-svc", timeout=5); print(r.status, r.read(100).decode())'
```

Expected:

```text
200 defense-lab-ok
```

From `unapproved-probe`:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/unapproved-probe -c probe -- \
  wget -T 5 -qO- http://defense-web-svc
```

Expected: prints `defense-lab-ok` and exits cleanly. This is your **baseline**, proving DNS, `Service`, routing, and the HTTP server work **before** introducing denials.

If either client fails **before `NetworkPolicy`**, you cannot credit later failures to `NetworkPolicy`. Fix DNS, Service selectors, `EndpointSlice`, the HTTP process, Pod readiness, base CNI health, or pre-existing cluster policies first.

### 11.4. Dedicated NetworkPolicy Manifest

Save as `workload-defense-policy.yaml` only once baseline passes:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: defense-app-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-to-web
  namespace: defense-app-lab
spec:
  podSelector:
    matchLabels:
      app: defense-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: approved
      ports:
        - protocol: TCP
          port: 8080
```

**Exact semantics:**

- `deny-all-ingress.spec.podSelector: {}` matches **all Pods in `defense-app-lab`** and marks them ingress-isolated.
- `allow-approved-to-web.spec.podSelector` targets **only `web`**. Other Pods remain blocked on ingress.
- `ingress.from.podSelector` allows **same-namespace source Pods** labeled `access: approved`—a Pod label, unrelated to `ServiceAccount` RBAC.
- `port: 8080` specifies the **target container port**, since the Service exposes port `80` mapped to container `targetPort: 8080`.
- Both policies form an **additive allow union**—default-deny does not override allow rules.
- Both declare `policyTypes: [Ingress]` only, leaving **egress unrestricted** by these policies.

### 11.5. Apply Policy and Verify Both Clients

```bash
kubectl --context LAB_CONTEXT apply -f workload-defense-policy.yaml
kubectl --context LAB_CONTEXT -n defense-app-lab get networkpolicies
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe networkpolicy deny-all-ingress
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe networkpolicy allow-approved-to-web
```

Allow a brief window for dataplane synchronization, then initiate **fresh HTTP connections**.

Approved client:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/approved-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://defense-web-svc", timeout=5); print(r.status, r.read(100).decode())'
```

Expected: still returns **HTTP 200 + `defense-lab-ok`**.

Unapproved client:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/unapproved-probe -c probe -- \
  wget -T 5 -qO- http://defense-web-svc
```

Expected: **`wget` fails**, typically timing out or failing to connect—**never HTTP 403 from the Kubernetes API**. Exit codes and strings vary across BusyBox, CNI, and runtimes; `NetworkPolicy` does not mandate a specific HTTP status.

If both clients **still return `200`**:

1. Verify both NetworkPolicies exist in the exact namespace with matching Pod/label selectors.
2. Confirm your CNI actually supports **NetworkPolicy enforcement** (many minimal lab CNIs ignore it).
3. Allow sync delay and confirm tests run **from inside Pods**, never from host nodes.
4. Never trust `kubectl get networkpolicy` output alone as enforcement proof.

If both clients **time out**:

1. Verify `access: approved` on the approved client and `app: defense-web` on the server Pod.
2. Confirm `from.podSelector` targets the same namespace and `port: 8080` matches the container port.
3. Check for unrelated **egress policies** blocking the client or ingress policies missing flows.
4. Inspect DNS, Service readiness, app logs, and CNI state.

### 11.6. Four-Layer Evidence Matrix Post-Policy

| Check | Tool / Path | Expected | Proves & Bounds |
| --- | --- | --- | --- |
| `defense-web` running non-root | `get/describe pod` | `Running`, `Restricted` spec | Admission/runtime enforces Pod config; doesn't scan image CVEs |
| `approved-probe` calls `list pods` | Projected token HTTPS → API | **200** | Authn + RBAC allows `pods` |
| `approved-probe` calls `list secrets` | Same token → API | **403** | RBAC blocks Secret API; doesn't block all mounted Secret reads |
| Approved HTTP to web | Approved Pod → Service | **200** | CNI ingress allowlist and web server work |
| Unapproved HTTP to web | Unapproved Pod → Service | **Timeout / failure** | CNI blocks disallowed ingress |
| Web holds zero API tokens or Secrets | Inspect Pod spec/volumes | Zero unneeded mounts | Shrinks exposure without guaranteeing bug-free app code |
| Internet egress | Untested here | **Unconstrained by these ingress rules** | Never claim full exfiltration defense |

Every signal maps to **one specific layer**. Never use a network timeout to conclude RBAC works, or an API `HTTP 403` to prove `NetworkPolicy` is active.

## 12. Validating Pod Admission and Data Safety Without Creating Risk

### 12.1. Optional: Server-Side Dry-Run of a Privileged Pod

When PSA `Restricted` runs on your lab cluster, verify **admission rejection**. Save `psa-denied-lab.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: must-be-rejected
  namespace: defense-app-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 30"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Never apply or actually create this Pod.** Run server-side dry-run only:

```bash
kubectl --context LAB_CONTEXT auth can-i create pods -n defense-app-lab
kubectl --context LAB_CONTEXT create --dry-run=server -f psa-denied-lab.yaml
kubectl --context LAB_CONTEXT -n defense-app-lab get pod must-be-rejected
```

Assuming your user holds `create pods` and PSA `enforce=restricted` is live, `kube-apiserver` should deny `privileged: true` referencing `PodSecurity`. The final `get` returns `NotFound` because dry-run persists nothing.

**If `auth can-i create pods` is `no`, a `403` from dry-run proves RBAC blocked you before PSA ever ran—never report that as a PSA pass.** Distinguish webhook dry-run/`sideEffects` errors from PSA too. Never broaden RBAC, lower PSA labels, or relax webhook `failurePolicy` to pass a test.

### 12.2. Confirm Secrets Are Neither Mounted Nor Logged

The lab created a dummy Secret yet **mounted it nowhere**. Verify Pod specs without fetching Secret bodies:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pod defense-web -o yaml
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pod approved-probe -o yaml
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pod unapproved-probe -o yaml
```

Inspect `spec.volumes`, `volumeMounts`, `automountServiceAccountToken`, and `serviceAccountName`. `defense-web` holds neither Secrets nor API tokens; only `approved-probe` holds a token for RBAC testing. Apply the same discipline to real workloads.

**Never run `kubectl get secret training-marker -o yaml` and paste it into logs or tickets** as a "verification step." Practice avoiding raw Secret dumps even for dummy objects—inspect existence and bindings via metadata only.

### 12.3. Distinguish Encryption at Rest From Lab Scope

This lab proves **RBAC rejects Secret API reads from a `ServiceAccount`**. It **does not test** etcd encryption at rest, KMS policies, or backup/snapshot protection. Platform/data security teams verify those through cluster config and audits—never access etcd or KMS keys directly in exercises.

### 12.4. Clean Up in Proper Order

Since this namespace contains solely training resources created by you, check scope first:

```bash
kubectl --context LAB_CONTEXT get namespace defense-app-lab
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pods,services,networkpolicies,serviceaccounts,roles,rolebindings
```

Once sure the namespace is exclusively yours, delete Pods before deleting the namespace:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  delete pod defense-web approved-probe unapproved-probe --wait=true
kubectl --context LAB_CONTEXT delete namespace defense-app-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/defense-app-lab --timeout=180s
```

Deleting the namespace garbage-collects remaining RoleBindings, Roles, Services, ConfigMaps, dummy Secrets, and NetworkPolicies. **Never delete `NetworkPolicy` before terminating Pods**: stripping deny/allow rules while Pods still run briefly reopens blocked traffic.

If working in a shared namespace, **never delete the namespace**—remove solely your own lab objects per ownership records without touching others' policies or Secrets.

If `wait` times out on a stuck finalizer/controller, **never force-strip finalizers** just to finish early; inspect lingering objects and contact cluster admins if needed.

## 13. Runbook: Investigating Failures in the Right Security Layer

### 13.1. Rapid Triage Questions

When a workload fails to start or connect, identify:

1. **What failed?** Kubernetes API call, Pod creation, Pod-to-Pod HTTP, or file read?
2. **Who is the caller?** Kubeconfig user, Pod `ServiceAccount`, Pod source IP/labels, or app identity?
3. **What is the error signal?** `401`/`403`, `PodSecurity` message, TCP timeout, DNS failure, filesystem `Permission denied`, or `CrashLoopBackOff`?
4. **Which network/data path?** API server, Pod IP, Service `ClusterIP`, Gateway, volume, or Secret file?
5. **Which policy applies?** RBAC/`RoleBinding`, PSA/webhooks, ingress/egress `NetworkPolicy`, Secret file mode, or external IAM/KMS?
6. **Does the latest positive test still pass?** If both approved and denied clients fail, check DNS/backend/Service rather than allowlist selectors.
7. **Were any data/credentials exposed?** If so, revoke/rotate tokens, lock permissions, and trigger incident response rather than just tweaking YAML.

### 13.2. Symptom and Action Matrix

| Symptom | Priority Layer | Evidence / Remediation |
| --- | --- | --- |
| `Forbidden: cannot list secrets` | RBAC/authorization | Check SA, Roles/Bindings, and actual need; if unneeded, `403` is proper |
| `Forbidden: violates PodSecurity restricted` | Admission | Fix privileged/capabilities/UID/host mounts in Pod spec—don't raise RBAC |
| Pod `Running`, HTTP from sibling Pod times out | Network/CNI/`NetworkPolicy` | Check dest ingress + source egress, labels, ports, Service/`EndpointSlice` |
| Approved gets `200`, unapproved also gets `200` | Enforcement/selectors | CNI enforces NP? Policy matches exact targets/labels? Extra allow policy? |
| Both clients time out | Service/`EndpointSlice`/DNS/policy | Check baseline, server logs, `NetworkPolicy` ingress/egress, and DNS |
| `*.svc` fails DNS post egress deny | DNS networking | Verify CoreDNS/NodeLocal DNSCache paths on UDP/TCP `53` |
| App has RBAC yet fails calling API | Networking/TLS | Check API endpoint, CA cert, token audience, egress, and DNS |
| App reads Secret file despite `can-i list secrets=no` | Volume mount / file exposure | Find mounted Secret; RBAC never guards per-file container reads |
| Secret updated yet app sees stale value | Rotation/reload | Env vars don't live-reload; projected volumes lag; `subPath` never updates |
| Non-root Pod hits `Permission denied` on PVC | Linux/CSI/ownership | Audit UID/GID, `fsGroup`, CSI driver, NFS ACLs, mount flags |
| Tokenless Pod tries calling API | Identity design | Does app really need API? If so, issue a narrow dedicated SA |
| `NetworkPolicy` passes TCP, app gets HTTP `401`/`403` | App / API gateway | App-layer authn/authz rejection; don't widen `NetworkPolicy` blindly |
| Secret persists in backups after API deletion | Data lifecycle | Audit retention, backup ACLs, KMS keys, and purge procedures |
| Pods schedule yet Service returns `503` | Workload/data plane | Check readiness, `EndpointSlice`, app logs, Service selector, Ingress/Gateway |
| Pod Security passes yet image carries CVEs | Supply chain | Scan, pin/sign digests, rebuild image; PSA isn't a CVE scanner |

### 13.3. Low-Impact Inspection Commands

Substitute contexts/namespaces/resources within authorized scope:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get services,endpointslices
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get networkpolicies
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  describe networkpolicy LAB_NETWORKPOLICY
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE logs pod/LAB_POD \
  -c LAB_CONTAINER --tail=100
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
```

Remember `kubectl get networkpolicies` lists **desired policy objects**, not proof of CNI enforcement. Capture live tests from **source Pods**, checking both source egress and target ingress rules.

Check caller RBAC permissions:

```bash
kubectl --context LAB_CONTEXT auth can-i get pods -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i list secrets -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i create pods -n LAB_NAMESPACE
```

Again, this tests your current kubeconfig user, **not the Pod `ServiceAccount`**. Never print tokens, grant broad `ClusterRoleBinding`s, or grant loose impersonation to troubleshoot permission errors.

### 13.4. Correlating Logs and Audits Across Layers

Where supported by the platform:

- **Kubernetes audit:** captures user, groups, verb, resource, namespace, `responseStatus`, and admission annotations—secure audit stores and avoid logging Secret bodies.
- **Admission events/messages:** PSA restricted denials, `LimitRange`/`ResourceQuota`, or webhook rejects. On webhook timeouts inspect endpoints, TLS, and `failurePolicy` rather than blindly switching to fail-open.
- **CNI flow logs/observability:** source/destination, allow/deny verdicts, and ports where supported by the CNI.
- **Runtime/Pod logs:** filesystem permission denials, process UID/GID, DNS failures, app `401`/`403`s—always sanitized.
- **Secret/KMS audits:** who read, rotated, or used credentials; trigger formal incident response on leaks.

An outage often spans multiple layers at once—for example, DNS fails due to egress deny while credentials also expired. Fixing DNS reveals the `401` next; diagnose methodically **without disabling every guardrail at once**.

## 14. Anti-Patterns and Production Operating Principles

### 14.1. Misconceptions to Eliminate

**Myth 1 — "Running non-root protects mounted Secrets."** False. If a Secret is mounted readable to that UID/GID, non-root processes read it cleanly. Minimize mounts, lock permissions, govern RBAC/SAs/rotation, and sanitize logs/backups.

**Myth 2 — "Denying RBAC `get secrets` guarantees zero Secret leaks."** False. Anyone creating/editing workloads can mount Secrets indirectly, containers read mounted files directly, and logs/backups capture copies.

**Myth 3 — "PSA `Restricted` blocks unauthorized network traffic."** False. PSA inspects Pod specs; `NetworkPolicy`/CNI controls L3/L4 flows.

**Myth 4 — "Default-deny ingress `NetworkPolicy` prevents data exfiltration."** False. Egress rules, proxies, app controls, and DLP govern outbound leaks; ingress-deny isolates inbound connections only.

**Myth 5 — "With two NetworkPolicies on one Pod, the deny policy overrides allow."** False. Kubernetes NetworkPolicies enforce the **union of allowed traffic** per policyType direction with zero object-name deny precedence.

**Myth 6 — "`kubectl apply networkpolicy` succeeding means CNI enforces it."** False. Requires CNI support and empirical traffic verification.

**Myth 7 — "Label `access: approved` proves the Pod is trustworthy."** False. Only strong RBAC/admission governing who edits Pods/labels plus mTLS/app identity establishes trust.

**Myth 8 — "Opening TCP/443 means traffic is encrypted."** False. Port `443` doesn't guarantee valid TLS or verified certificates.

**Myth 9 — "Base64 Secrets are encrypted."** False. Enforce encryption at rest, KMS access controls, strict API/mount RBAC, clean logs, and rotation.

**Myth 10 — "Updating a Secret immediately updates every Pod."** False. Env vars never reload inside running processes, projected volumes lag slightly, and `subPath` mounts never auto-update—design reloads/rollouts.

**Myth 11 — "Enabling `privileged` or `hostPath` is a faster permission fix."** That balloons blast radius. Check UID/GID, `fsGroup`, volume flags, CSI policies, admission, and image paths instead.

**Myth 12 — "A dedicated namespace guarantees complete multi-tenant isolation."** False. Pair with RBAC, `NetworkPolicy`, Pod/runtime hardening, admission, storage/IAM bounds, and label/namespace governance.

### 14.2. Aligning Under Desired State

Manage these components via reviewed GitOps/Helm/manifests:

| Group | Source of Truth | Tests to Maintain |
| --- | --- | --- |
| Namespace policy | PSA labels, `ResourceQuota`, `LimitRange`, admission bindings | Valid Pod admitted; privileged Pod rejected |
| Workload identity | `ServiceAccount`, automount setting, RBAC `Role`s/`Binding`s | Allowed verbs pass; unnecessary `secrets`/subresources denied |
| Pod runtime | `SecurityContext`, images, requests/limits, volumes | Non-root, read-only rootfs, app writes only bounded volumes |
| Network segmentation | Ingress/egress `NetworkPolicy`, allowed peers/ports | Positive and negative traffic tests against real CNI |
| Secret lifecycle | External secrets/KMS, mount paths, rotation | Zero leaks in repos/logs, read-only mounts, working reload |
| Data storage | PVCs, encryption, backups/snapshots/retention | Clean restores verified; zero orphaned resources |
| Audit/monitoring | Audit policy, telemetry, alerts, incident playbooks | Action traceability and drift detection |

**Never patch clusters directly while leaving desired-state source out of sync.** GitOps reconcilers will revert ad-hoc changes, restoring loose privileges or dropping urgent deny rules unexpectedly.

### 14.3. Low-Risk Rollout Path

1. **Define owners and threat models** per namespace and workload.
2. **Separate identities:** disable token automount unless required; assign dedicated SAs where API calls exist.
3. **Shrink Pod rights:** non-root, drop capabilities, seccomp, read-only rootfs with narrow writable volumes.
4. **Trim excess RBAC:** audit Secret, `exec`, and workload-create bindings using real workload identities.
5. **Measure DNS/Service/dependency flows** and verify CNI enforcement in staging.
6. **Roll out ingress deny/allow via canary**, then verified egress policies matching real dependencies.
7. **Manage Secret lifecycles:** provenance, TLS, encryption at rest, rotation/expiry, logging, backups, recovery.
8. **Monitor SLOs and security signals:** request errors, dropped flows, admission rejections, token activity, API audits, Pod readiness.
9. **Keep scoped rollbacks ready:** revert isolated policies/commits without dropping cluster-wide guards; track owners and windows.
10. **Audit periodically:** namespace labels, RBAC group/aggregate bindings, post-upgrade CNI behavior, Secret/backup retention.

### 14.4. When a Security Incident Already Happened

If credentials leaked or a Pod was compromised, tweaking `NetworkPolicy` is **partial containment**, not full recovery:

- Inventory impacted Pods, `ServiceAccount`s, Secrets, PVCs, and outbound connections.
- Revoke/rotate exposed credentials, verifying token TTLs, API scopes, and external IAM.
- Preserve forensic/audit evidence per approved runbooks without dumping new secrets into logs.
- Quarantine the workload cleanly while respecting monitoring needs and availability impact.
- Audit API calls and data access for persistence mechanisms and exfiltration routes.
- Rebuild images, patch app vulnerabilities, redeploy under verified baselines, and publish a postmortem.

Never assume a Secret is safe just because you deleted the Pod or `RoleBinding`—exfiltrated copies may already sit outside the cluster.

## 15. Self-Check Questions and Summary

1. **Where does Pod Security Admission primarily protect?** Admission evaluation of Pod specs against configured rules—it does not replace RBAC or `NetworkPolicy`.
2. **What does RBAC control?** Identity permissions over Kubernetes API resources, subresources, and verbs.
3. **What does `NetworkPolicy` control?** Pod ingress/egress flows via CNI enforcement; it does not authenticate HTTP callers.
4. **Is Kubernetes `Secret.data` encrypted simply by base64?** No.
5. **Why disable token automount on Pods not using the Kubernetes API?** To strip an unnecessary credential an attacker could abuse if the process is compromised.
6. **Does `runAsNonRoot: true` hide mounted Secret files?** No; file permissions, mounts, and UID/GID still govern reads.
7. **Does `readOnlyRootFilesystem: true` stop writes to a mounted `emptyDir`?** No; dedicated writable volumes still allow writes per file modes.
8. **If PSA rejects a privileged Pod, can granting stronger RBAC fix it?** No; fix the Pod spec or follow proper admission policy governance.
9. **Does a `ServiceAccount` granted `list pods` automatically get `list secrets`?** No, unless granted by another binding.
10. **Whose rights does `kubectl auth can-i` test by default?** Your current kubeconfig credential, not the Pod's `ServiceAccount`.
11. **Why can someone lacking `get secrets` still expose a Secret?** Permissions to create/edit Pods and mount Secrets create an indirect access path.
12. **Does default-deny ingress block outbound Internet egress?** No.
13. **What must align for a client to reach an ingress-isolated Pod?** An ingress allow on the destination Pod and (if egress-isolated) an egress allow on the source Pod.
14. **Does `NetworkPolicy` filter traffic if the CNI ignores it?** Objects exist in the API without enforcing actual packet filtering.
15. **When two NetworkPolicies match one Pod, which wins?** The union of permitted traffic in that direction—no deny/allow priority ordering exists by name.
16. **What does top-level `podSelector: {}` match?** Every Pod in the policy's namespace.
17. **Where does a peer `podSelector` without `namespaceSelector` match?** Pods inside the policy's own namespace only.
18. **How do `namespaceSelector` and `podSelector` combine inside one peer item vs. two items?** Same item = **AND**; separate items = **OR**.
19. **Why isn't `access: approved` anti-spoofing on its own?** Anyone permitted to create/edit Pods can set that label; enforce RBAC/admission/mTLS too.
20. **Does allowing TCP/443 in `NetworkPolicy` prove TLS/mTLS works?** No.
21. **In the lab, `approved-probe` getting 200 on Pods and 403 on Secrets proves which layer?** API authentication and RBAC authorization on `ServiceAccount` verbs/resources.
22. **Approved getting HTTP 200 while unapproved times out proves which layer?** CNI ingress `NetworkPolicy` enforcement, assuming valid baseline and source/destination setup.
23. **If unapproved still gets 200 post-policy, what should you check?** Policy selectors, CNI enforcement support, sync lag, overlapping allow policies, and testing from actual Pod sources.
24. **If both clients time out pre-policy, did `NetworkPolicy` block them?** No; resolve DNS/Service/server/base network baseline first.
25. **Do `NetworkPolicy` denials return HTTP 403 by default?** No; they usually appear as timeouts/drops/resets at the CNI layer, unlike Kubernetes API denials.
26. **How do Secret mounts and Secret API RBAC differ?** Mounted files check Linux permissions; API calls check Kubernetes RBAC.
27. **Do `secretKeyRef` env vars live-update inside running containers on Secret change?** No; require restart/rollout.
28. **Do `subPath` Secret mounts receive automatic kubelet updates?** No, unlike normal projected Secret volume mounts.
29. **Does etcd encryption at rest stop apps from logging Secrets?** No.
30. **Does deleting a PVC guarantee cloud disks/snapshots are wiped cleanly?** No; inspect reclaim policies, provisioners, retention, backups, and backend cleanup.
31. **Enabling egress-deny risks breaking which dependencies?** DNS, Kubernetes API, DBs, telemetry, external APIs, object storage, and outbound services.
32. **Why avoid claiming `0.0.0.0/0` blocks exfiltration?** It opens nearly all IPv4 destinations.
33. **Does PSA `Restricted` replace image scanning and signature verification?** No.
34. **Is a separate namespace sufficient as a complete multi-tenant security wall?** No; pair with RBAC, `NetworkPolicy`, Pod hardening, admission, storage/IAM, and label locks.
35. **What proof is needed before declaring a security lab validated?** Pod admission compliance, positive/negative RBAC checks, baseline + positive/negative CNI traffic checks, zero unneeded Secret mounts, and healthy app serving.
36. **If a token leaks, is deleting the Pod enough?** No; revoke/rotate credentials, audit RBAC/activity, and inspect accessed copies/data.

### Pre-Deployment Workload Security Checklist

| Area | Pass Criterion |
| --- | --- |
| **Threat model** | Data, identities, ingress/egress, risks, and owners documented |
| **Pod policy** | Namespace PSA matches target; workloads comply with `Restricted`/`Baseline` |
| **Container security** | Non-root UID/GID, zero privileged/`hostPath`, minimal caps, seccomp, bounded writable paths |
| **ServiceAccount** | Token automount disabled unless API needed; dedicated SA per API-calling workload |
| **RBAC** | Exact verb/group/resource/namespace grants; zero unneeded `secrets`, `exec`, `bind`/`escalate` |
| **Role bindings** | Audited group bindings, `ClusterRoleBinding`s, and workload creation rights |
| **Network isolation** | CNI enforces NP; ingress/egress allowlists cover DNS/API/telemetry accurately |
| **Traffic tests** | Positive and negative tests run pre/post rollout across real Pods, targets, ports |
| **Network identity** | Labels never trusted alone; backed by RBAC/admission and mTLS where needed |
| **Secret mounts** | Secrets mounted strictly where needed under tight read-only file modes |
| **Secret lifecycle** | Zero plaintext in Git; encryption at rest/KMS, rotation, short-lived creds |
| **Data lifecycle** | Clear retention, ACLs, and purge plans across logs, caches, PVCs, backups |
| **Supply chain** | Approved registry/digest, scanning/patching, extra admission gates |
| **Audit / observability** | Alerts watch authz/admission denials, CNI drops, Secret ops, and app SLOs |
| **Change management** | GitOps source of truth, canaries, reviews, scoped rollbacks, clear owners |

### Takeaways

- **Pod Security Admission and runtime hardening** limit process privilege without governing APIs, networks, or data lifecycles.
- **RBAC** governs Kubernetes API verbs per identity—it stops neither direct Pod TCP traffic nor reading mounted Secrets.
- **`NetworkPolicy` enforces only if the CNI implements it**; allow rules union additively, and ingress/egress apply independently.
- **Ingress default-deny is not egress deny**; always open DNS/API/DB egress strictly from mapped dependencies.
- **Base64 Kubernetes Secrets are not encrypted**; guard data via minimal mounts, encryption at rest, rotation, log/backup hygiene, and TLS.
- **Labels are not unforgeable identities**; control Pod/label edits via RBAC/admission and authenticate callers where needed.
- **Always validate with both positive and negative tests:** `200` on Pods / `403` on Secrets, `200` on approved HTTP / failure on unapproved HTTP, and PSA rejection on privileged dry-runs once authorized.
- **Never widen RBAC, PSA, or `NetworkPolicy` wholesale to mask unlocalized errors**; isolate the broken layer and fix desired state cleanly.

A secure Kubernetes workload isn't a Pod stuffed with extra YAML flags. It is a workload whose **process holds only needed Linux rights, identity calls only required Kubernetes APIs, network reaches only intended peers, and data appears solely in controlled locations and lifetimes**. Coordinating Pod policy, RBAC, `NetworkPolicy`, and data protection alongside threat modeling, empirical tests, and audits shrinks blast radius while preserving application reliability.
