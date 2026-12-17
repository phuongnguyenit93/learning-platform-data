# Disabling Automatic Token Mounting When a Workload Does Not Need It

> **Chapter:** Workload Identities  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Core Topic:** Controlling Kubernetes automatic injection of ServiceAccount tokens into Pods via `automountServiceAccountToken`, reducing the risk of exposing workload identities upon container compromise while ensuring applications and integrations that genuinely require authentication continue working properly.  
> **Audience:** Developers, DevOps, SREs, Platform Security, reviewers of Kubernetes manifests, Helm/Kustomize, and admission policies.  
> **Scope:** Kubernetes Pods, ServiceAccounts (SA), projected bound tokens, API server, RBAC, identity federation, image pull, sidecars/operators, auditing, and CI/CD policies. Docker examples are used solely for model comparison and do **not** imply Docker has ServiceAccount tokens.

A Kubernetes Pod is typically associated with a ServiceAccount. Unless configured or constrained otherwise by policy, admission mechanisms can automatically add a volume containing a **ServiceAccount API token** and supporting data for accessing the API server into the Pod. This is convenient for controllers, operators, and applications calling the Kubernetes API; however, a web server, batch job, or backend talking only to a database normally **does not need** to use the Kubernetes API.

When an application does not need a Kubernetes API identity, the auto-mounted token is a **redundant credential**: if the container suffers remote code execution (RCE), a file-disclosure flaw, or overly broad shell/debug access, an attacker can locate and use that token within its validity window and granted permissions. Rather than merely reducing RBAC permissions, we can also reduce **credential exposure**: set `automountServiceAccountToken: false` at the right scope, then verify the Pod has no unintended mounted token.

**Important distinction:** Disabling *automatic mount* does not delete the ServiceAccount, does not disable RBAC, does not block Pod network calls to the API server, and **does not prevent a token volume from being explicitly declared or manually injected**. This is an attack-surface reduction layer within defense in depth, not an absolute "forbid Kubernetes API" switch.

## Learning Objectives

After this lesson, the learner can:

1. Distinguish `ServiceAccount`, API server bearer tokens, Kubernetes RBAC, projected volumes, the TokenRequest API, and externally federated identities.
2. Describe the default flow injecting a ServiceAccount token into a Pod, common mount paths, and the roles of kubelet/admission.
3. Identify which workloads **do not need** the Kubernetes API, which genuinely need it, and cases involving sidecars/agents/webhooks.
4. Correctly apply `automountServiceAccountToken: false` on Pods and ServiceAccounts, explaining Pod > ServiceAccount precedence.
5. Understand the differences among **no auto-mount**, **minimal RBAC**, **network restrictions**, **custom-audience TokenRequest/projected tokens**, and **`imagePullSecrets`**.
6. Review Pod/Deployment/Job/CronJob/DaemonSet/StatefulSet manifests, Helm/Kustomize outputs, and post-admission manifests to avoid configs that only look safe in Git.
7. Verify with read-only commands that a specific Pod lacks a default API token volume/mount, **without printing tokens** to terminals or logs.
8. Diagnose errors after disabling mounts without "fixing" them by granting `cluster-admin` or placing long-lived tokens in environment variables.
9. Design justified exceptions for Kubernetes API clients, controllers, CSI/monitoring sidecars, and workload identity federation.
10. Build policy-as-code/CI gates covering Pod templates, overrides, annotations, and mutating admission webhooks.
11. Practice safely in labs using YAML and synthetic data without accessing real Secrets or tokens.
12. Design audits, incident response, and blast-radius reduction checklists for compromised Kubernetes ServiceAccount tokens.

## 1. Threat Model: Why Is a "Convenient Default" Token a Risk?

### 1.1. Possible Attack Chain

A typical scenario:

1. A web application has an RCE, path traversal, or arbitrary file-read vulnerability.
2. The Pod runs with the default ServiceAccount; a Kubernetes API token is auto-mounted into the container.
3. An attacker obtains the token or uses it from inside the container.
4. The attacker calls the Kubernetes API as that ServiceAccount within the token's audience, lifetime, and RBAC bounds.
5. If RBAC is broad, the attacker can inspect internal resources, access Secrets via direct or indirect permissions, or modify workloads.
6. If RBAC is narrow, risk is reduced, yet discovery/metadata exposure or lateral movement opportunities may still exist depending on the cluster.

```mermaid
flowchart LR
  WEB["Web app vulnerable to RCE"]
  FILE["Auto-mounted ServiceAccount token"]
  API["Kubernetes API server"]
  AUTH["Authentication (token, audience, expiry)"]
  RBAC["Authorization/RBAC"]
  DATA["Allowed API operations"]
  WEB -->|"read token file"| FILE
  FILE -->|"Bearer token"| API --> AUTH --> RBAC --> DATA
```

This scenario does not imply every Pod will be hijacked or every token holds admin rights. The point is to eliminate **credentials with no business need**; an application-layer exploit should not by default hand the attacker an extra identity to probe the control plane.

### 1.2. Assets Involved

| Asset | Value | If token leaks |
|---|---|---|
| Kubernetes API | Controls cluster state | Can call APIs as the SA within permitted scope |
| Secret objects | App and platform credentials | Readable if RBAC or indirect paths allow |
| Workload objects | Pod, Deployment, Job, ConfigMap | Observable/modifiable if granted permissions |
| Namespace metadata | Names, labels, endpoints, events | Can reveal system topology |
| Identity federation | Right to obtain cloud/service tokens | Abusable via projected tokens/other integrations |
| Audit/telemetry | Traces actor, source, API operation | Helps detect abnormal token usage signals |

### 1.3. Distinct Defense Layers

| Layer | Control question | Handled by `automountServiceAccountToken`? |
|---|---|---|
| Credential exposure | Does the container have a token on its filesystem? | **Yes**, for standard auto-mount mechanisms |
| Authentication | Is the token valid and matching audience? | No; handled by API server/token issuer |
| Authorization | What is the identity allowed to do? | No; handled by RBAC and authorization plugins |
| Network reachability | Can the container reach the API server? | No; NetworkPolicy/firewall/egress |
| Workload identity federation | Through what channels can the app get cloud tokens? | Integration-dependent; review separately |
| Runtime hardening | Can container code read mounts or break isolation? | No; user/caps/seccomp/LSM/host policy |
| Token lifecycle | How long is the token valid, when rotated/bound? | No; TokenRequest/projected token logic |

**Principle:** Low credential exposure + minimal RBAC + network controls + runtime hardening + monitoring together form defense in depth.

### 1.4. Classifying Workloads by Actual Need

| Workload type | Usually needs a Kubernetes API token? | Recommended default |
|---|---|---|
| HTTP web server | No, unless designed to call Kubernetes API | Disable auto-mount |
| Backend API using only DB/cache/upstream HTTP | No | Disable auto-mount |
| CronJob sending email or processing data | No, if using only external services | Disable auto-mount |
| Data worker reading message queues | No | Disable auto-mount |
| Controller/operator managing Pods/CRDs | Yes, typically authenticates to Kubernetes API | Provision token as needed with dedicated SA/RBAC |
| Autoscaler/agent reading Kubernetes resources | Possibly | Review code, token audience, and permissions |
| Job running internal `kubectl` | Yes, if actually calling cluster API | Do not disable blindly; design minimal SA/RBAC |
| Admission webhook server | Not necessarily; many only receive admission requests | Check whether client actually calls API |
| Service mesh/monitoring sidecar | Depends on integration and identity method | Inspect token mounts post-mutation |
| Cloud workload identity client | Depends on provider and token federation | Review projected token/metadata server mechanisms |

Every decision must rest on **workload behavior and integrations**, not image or namespace names alone.

## 2. Kubernetes ServiceAccount: Identity Differs from Credential

### 2.1. What Is a ServiceAccount?

A `ServiceAccount` is a namespace-scoped identity resource for processes/workloads, distinct from human user accounts. A Pod can specify identity via `spec.serviceAccountName`. When omitted, admission typically assigns the `default` ServiceAccount in that namespace (if present), though cluster policy may alter or reject some configurations.

One ServiceAccount can be referenced by multiple Pods. Kubernetes RBAC Roles/RoleBindings or ClusterRoles/ClusterRoleBindings link permissions to SA subjects. **An SA alone does not imply admin rights**; effective permissions depend on bindings and other authorizers.

### 2.2. Identity Attached to a Pod Even Without Mounting a Token

Example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reports-worker
  namespace: identity-lab
spec:
  serviceAccountName: reports-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/team/reports@sha256:REPLACE_WITH_VALID_DIGEST
```

The Pod still specifies ServiceAccount `reports-worker`, while requesting **no automatic mounting** of an API token into the Pod. Consequently:

- The SA's RBAC bindings are not deleted or modified.
- The Pod spec still carries `serviceAccountName`, which admission/identity systems can inspect.
- Anyone authorized to replace Pods, inject token volumes, or provision credentials via another channel must be monitored separately.
- The workload may use another authentication method such as cloud metadata or static credentials; review all of them.

**Do not conclude:** "The ServiceAccount disappeared," "the Pod cannot reach the API server," or "there are zero credentials."

### 2.3. What Does a Kubernetes API Token Contain?

A ServiceAccount API token is typically a bearer token accepted by the API server if:

- Signature/issuer/key verification succeeds.
- The audience matches the API server or intended relying party.
- The token has not expired and its binding remains valid under the active mechanism.
- The identity is recognized and not rejected by other checks.

After authentication, RBAC/authorization decides API permissions. **Successful authentication does not guarantee successful authorization.**

Tokens are sensitive credentials; never print, copy, commit, or decode active tokens in lab exercises. To study theoretical claim structure, use a fabricated non-valid JWT, never a production token.

### 2.4. Legacy Long-Lived Tokens vs. Bound Projected Tokens

In older Kubernetes versions, ServiceAccount tokens were commonly created/stored as `kubernetes.io/service-account-token` Secrets with long lifetimes and no Pod binding. Modern versions predominantly use `TokenRequest` and projected ServiceAccount tokens **time-bound and tied** to a Pod or object under current API mechanisms. Kubelet can request and refresh tokens inside the projected volume.

Key points to remember:

- Modern auto-mounted tokens **are generally not** auto-created long-lived Secret tokens dedicated to each SA.
- Short-lived tokens can still be abused while valid.
- Legacy Secret-based tokens may still exist from migrations or manual creation; inventory and handle them per version/provider.
- Disabling auto-mount does not automatically revoke a previously leaked token.
- Audience, expiry, bound object, and refresh fields must be verified against the cluster version.

### 2.5. Common Mount Location

On a Pod with an auto-mounted token under standard default settings, the path is typically:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
  token       # bearer token, NEVER print contents
  ca.crt      # CA trust data for the API
  namespace   # Pod's namespace
```

These files usually reside in a projected volume managed by admission/kubelet. The volume name often has a prefix like `kube-api-access-...`. **Do not rely solely on volume names:** tokens can be mounted at other paths when explicitly declared or injected by webhooks.

### 2.6. The Token Is Not Required to Pull Private Images

`imagePullSecrets`, node/kubelet credential providers, and cloud registry identities handle **kubelet pulling images**, not the ServiceAccount token mounted into the application filesystem. A ServiceAccount can list `imagePullSecrets` and Pods can still use them when `automountServiceAccountToken: false`, depending on admission/config.

Never re-enable API token automount just to fix an `ImagePullBackOff` error without first analyzing registry authentication separately.

## 3. Auto-Mount Mechanism and Precedence Rules

### 3.1. Two Exact Configuration Locations

In `ServiceAccount`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reports-worker
  namespace: identity-lab
automountServiceAccountToken: false
```

In `Pod` (or `spec.template.spec` of a workload controller):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reports-worker
  namespace: identity-lab
spec:
  serviceAccountName: reports-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.invalid/team/reports@sha256:REPLACE_WITH_VALID_DIGEST
```

Both fields share the same name at **different YAML paths**. On a Pod, the field sits under `spec`; on a ServiceAccount, it is a top-level field of the SA resource.

### 3.2. Pod and ServiceAccount Precedence Table

Assuming standard ServiceAccount admission is enabled with no interfering webhooks:

| Pod `spec.automount...` | SA `automount...` | Default auto-mount outcome |
|---|---|---|
| `false` | `false` | **No** |
| `false` | `true` | **No** — Pod overrides |
| `false` | Unspecified | **No** |
| `true` | `false` | **Yes** — Pod overrides |
| `true` | `true` | **Yes** |
| `true` | Unspecified | **Yes** |
| Unspecified | `false` | **No** — inherits SA |
| Unspecified | `true` | **Yes** |
| Unspecified | Unspecified | **Yes** by typical default |

**Rule:** When the Pod specifies `automountServiceAccountToken`, the Pod's value takes precedence over the ServiceAccount's value. If the Pod omits it, the ServiceAccount is checked; if both omit it, standard admission auto-mounts.

### 3.3. Why Set Both SA and Pod?

Setting both is not always strictly necessary, yet for workloads not calling the Kubernetes API, an explicit defensive setup includes:

- **ServiceAccount default `false`**: new Pods using that SA that forget the Pod field will not auto-mount.
- **Pod template `false`**: the workload itself states intent and will not accidentally enable mounting if its ServiceAccount changes.
- **Admission policy**: prevents Pods from intentionally overriding to `true` without an approved exception.

Because Pod `true` overrides SA `false`, configuring only the SA **is not enough** to enforce organizational policy. Combine CI/admission policies with runtime reviews.

### 3.4. Changing the ServiceAccount Does Not Automatically Fix Running Pods

ServiceAccount defaulting/mutation typically occurs **at Pod creation**. If an SA is switched to `automountServiceAccountToken: false` after Pods already exist, existing Pods do not automatically lose their token volume/mount just because the SA field changed.

Proper procedure:

1. Update the ServiceAccount and the workload owner's **Pod template**.
2. Validate effective manifests and admission mutations.
3. Roll out/recreate new Pods in staging and inspect actual mounts.
4. For production, use an approved rollout strategy, verify availability, and avoid mass-deleting Pods.
5. Address prior token exposure/risk per policy and token lifecycle.

**Do not try to fix this by editing `Pod.spec.volumes` directly on running Pods:** most Pod fields are immutable or restricted from updates; manage changes via Deployment/StatefulSet/Job templates.

### 3.5. Disabling Auto-Mount Does Not Block Manually Declared Tokens

A Pod can set `automountServiceAccountToken: false` and still **explicitly** declare a projected token volume:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-identity-client
  namespace: identity-lab
spec:
  serviceAccountName: example-identity
  automountServiceAccountToken: false
  containers:
    - name: client
      image: registry.example.invalid/team/client@sha256:REPLACE_WITH_VALID_DIGEST
      volumeMounts:
        - name: external-identity-token
          mountPath: /var/run/secrets/tokens
          readOnly: true
  volumes:
    - name: external-identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: identity-token
              audience: external-service.example.invalid
              expirationSeconds: 3600
```

This example **merely explains** a projected token with an audience for a specific relying party; image/digest are placeholders, do not deploy. This is **not** a "tokenless" Pod: despite `automount: false`, container `client` explicitly receives a token. Audit both `volumes[*].projected.sources[*].serviceAccountToken` and `volumeMounts`, not just the automount boolean.

### 3.6. Field Names and Boolean Values

- Correct: `automountServiceAccountToken: false` (YAML boolean).
- Avoid string `"false"` or `"true"` when the schema expects a boolean.
- Correct in Pod template: `spec.template.spec.automountServiceAccountToken`.
- For `CronJob`: `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`.
- For standalone `Pod`: `spec.automountServiceAccountToken`.
- For `ServiceAccount`: `automountServiceAccountToken` (top-level).

Avoid placing the field under `metadata.annotations` or `spec.containers[*]` and assuming Kubernetes applied it.

## 4. Proper Configuration Across Kubernetes Workload Types

### 4.1. Deployment — Path Is the Pod Template

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: web-frontend
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-frontend
  namespace: identity-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-frontend
  template:
    metadata:
      labels:
        app: web-frontend
    spec:
      serviceAccountName: web-frontend
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: registry.example.invalid/team/web@sha256:REPLACE_WITH_REAL_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
          ports:
            - name: http
              containerPort: 8080
```

This sample **cannot be deployed verbatim** since the digest is a placeholder, the image is unverified, and the app may need writable paths. It illustrates the **correct field placement** and complementary controls:

- `automountServiceAccountToken: false` sits under `spec.template.spec`, not directly under `Deployment.spec`.
- The Pod still specifies `serviceAccountName: web-frontend` to bind a dedicated identity.
- Non-root, seccomp, read-only rootfs, and resource limits harden runtime without **replacing** auto-mount control.
- The ServiceAccount sets `false` as a clear baseline; the Pod also sets `false` to prevent drift if the ServiceAccount changes.
- No `RoleBinding` is attached because the app is assumed **not to call the Kubernetes API**. Avoid granting permissions "just in case."

### 4.2. StatefulSet — Same Path as Deployment

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: data-worker
  namespace: identity-lab
spec:
  serviceName: data-worker
  replicas: 1
  selector:
    matchLabels:
      app: data-worker
  template:
    metadata:
      labels:
        app: data-worker
    spec:
      serviceAccountName: data-worker
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: registry.example.invalid/team/worker@sha256:REPLACE_WITH_REAL_DIGEST
```

StatefulSets typically use PVCs for persistent state, yet reading a PVC does not require the **application container** to hold a Kubernetes API token. The CSI controller/kubelet handles storage provisioning/mounting under platform identities. Never enable auto-mount for an app just because it uses a PVC.

### 4.3. DaemonSet — Check Why It Runs on the Node

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-metrics
  namespace: identity-lab
spec:
  selector:
    matchLabels:
      app: node-metrics
  template:
    metadata:
      labels:
        app: node-metrics
    spec:
      serviceAccountName: node-metrics
      automountServiceAccountToken: false
      containers:
        - name: agent
          image: registry.example.invalid/team/node-metrics@sha256:REPLACE_WITH_REAL_DIGEST
```

A DaemonSet reading only Linux host metrics via a granted mechanism may not need the Kubernetes API. However, many node agents use `client-go` to watch Nodes/Pods or call TokenReview/SubjectAccessReview. **Do not infer from DaemonSet kind alone whether to enable or disable tokens**; check actual dependencies, RBAC, and host mounts. The sample above shows only the YAML path.

### 4.4. Job — Short-Lived Tasks Do Not Inherently Need a Token

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-export
  namespace: identity-lab
spec:
  backoffLimit: 2
  template:
    spec:
      serviceAccountName: report-export
      automountServiceAccountToken: false
      restartPolicy: Never
      containers:
        - name: job
          image: registry.example.invalid/team/report-export@sha256:REPLACE_WITH_REAL_DIGEST
```

A Job reading data via an application API/database and writing to object storage **does not need** a Kubernetes API token, even if it requires cloud workload identity via a provider mechanism. Do not treat `restartPolicy` or `backoffLimit` as related to ServiceAccount permissions.

### 4.5. CronJob — Pod Template Is Nested Deeper

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: cleanup-report
  namespace: identity-lab
spec:
  schedule: "15 3 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          serviceAccountName: cleanup-report
          automountServiceAccountToken: false
          restartPolicy: OnFailure
          containers:
            - name: job
              image: registry.example.invalid/team/report-cleanup@sha256:REPLACE_WITH_REAL_DIGEST
```

For a CronJob, the exact path is `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`. Disabling the token can break CronJobs that run `kubectl`; distinguish jobs that solely process data from jobs that manage Kubernetes resources.

### 4.6. Unstarted Pods/Jobs May Still Receive Injected Sidecars

Admission webhooks, service mesh injectors, monitoring agents, or security agents can add containers/volumes to a Pod upon creation. Therefore:

1. Review the source manifest.
2. Review Helm/Kustomize rendered output.
3. Check relevant admission policies and mutating webhooks.
4. Inspect the **persisted Pod post-admission** in a lab namespace.
5. Review every `initContainer`, `container`, sidecar, and manually projected token volume.

With Pod template `false`, Kubernetes default ServiceAccount token injection is usually suppressed; **another webhook may still inject its own credential**. Verify actual behavior rather than claiming one field controls every webhook.

### 4.7. ServiceAccount Is Not the Process User

`spec.serviceAccountName` assigns Kubernetes identity; `securityContext.runAsUser` selects the Linux UID inside the container. A Pod with `runAsUser: 10001` can still auto-mount a ServiceAccount token. Conversely, a Pod with `automount: false` can still run as root. Both controls require independent review.

### 4.8. When Are `imagePullSecrets` Needed?

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: private-app
  namespace: identity-lab
automountServiceAccountToken: false
imagePullSecrets:
  - name: registry-pull-only
```

Pods using this ServiceAccount can receive credentials for **kubelet to pull images** via admission without receiving a default ServiceAccount API token mount in the app. The `registry-pull-only` Secret must exist in the right namespace and be managed separately—never commit credentials to YAML. In clusters with kubelet credential providers or cloud integrations, `imagePullSecrets` may be unnecessary.

## 5. Determining Whether a Workload Genuinely Needs the Kubernetes API

### 5.1. Start from Code and Behavior, Not the SA Name

Search design docs, source code, and dependencies for:

- Client libraries: `client-go`, Python `kubernetes` client, Fabric8, official SDKs.
- API calls like listing/watching Pods, reading ConfigMaps/Secrets, patching Deployments, creating Jobs.
- `kubectl` inside entrypoints, scripts, migrations, or bootstrap hooks.
- Token path `/var/run/secrets/kubernetes.io/serviceaccount/token`.
- `InClusterConfig()` (Go), `load_incluster_config()` (Python), or equivalent SDK calls.
- Libraries reading `KUBERNETES_SERVICE_HOST`/`KUBERNETES_SERVICE_PORT` and the token path.
- Sidecars needing TokenReview, admission callbacks, metrics discovery, or node discovery.
- Vault Kubernetes auth, cloud identity webhooks, and integrations consuming projected SA tokens.

Merely "importing a Kubernetes client" does not prove production code paths execute it; inspect code paths, feature flags, and runtime logs. Conversely, an app that does not call the API directly may still run a **sidecar** that depends on the token.

### 5.2. Decision Tree

```mermaid
flowchart TD
  A["Workload ready to deploy"]
  B{"Calls Kubernetes API?"}
  C["Use dedicated SA + minimal RBAC + bound/audience-matched token"]
  D{"Sidecar/agent/cloud federation uses token?"}
  E["Inspect integration: which token, mounted in which container?"]
  F["Disable auto-mount on SA and Pod template"]
  G["Audit post-admission mounts + smoke tests"]
  H["If needed, use explicit scoped projected token"]
  A --> B
  B -->|"Yes"| C --> E
  B -->|"No"| D
  D -->|"Yes/Unclear"| E --> H
  D -->|"No"| F --> G
  H --> G
```

### 5.3. When API Access Is Genuinely Necessary

Design principles:

1. A dedicated ServiceAccount per controller/job with a clear identity and owner.
2. RBAC restricted to exact resource/verb/namespace/`resourceNames` where usable.
3. Projected, bound token with appropriate TTL and audience per modern Kubernetes mechanisms.
4. No static long-lived SA Secret tokens unless justified by a documented exception.
5. Never share the token with other containers in the same Pod if unneeded; inspect `volumeMounts`.
6. Monitor API audits: user `system:serviceaccount:<namespace>:<name>`, verb, resource, namespace, result.
7. Test authorization failures in the lab, distinguishing `401 Unauthorized` from `403 Forbidden`.

**Auto-mount does not always have to be enabled** when API access is required: an application can use an explicit projected token at a custom path, provided the client library and admission/provider support that design.

### 5.4. Example Role and RoleBinding to Read One ConfigMap

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: identity-lab
roleRef:
  kind: Role
  name: configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

This identity/authorization sample **creates no token mount**. If a Pod actually needs to read that ConfigMap via the Kubernetes API, it must be given an appropriately scoped/audience/TTL token (e.g., via an explicitly configured projected token) and tested. This Role does not grant `list/watch secrets`, `create pods`, or cluster-level permissions.

### 5.5. Never Use `cluster-admin` to Fix a 403 Error

`403 Forbidden` usually indicates authentication succeeded while the identity lacked authorization for the operation; escalating to `cluster-admin` creates a massive escalation path if the token leaks.

Instead:

- Identify the exact `verb`, `apiGroup`, `resource`, `namespace`, `subresource`, and `resourceName`.
- Create or narrow the corresponding Role and RoleBinding.
- Use `kubectl auth can-i` with impersonation only when the reviewer is authorized; never request reading the token.
- Test allow and deny cases in a lab namespace.
- Store RBAC policies in Git/IaC with independent review.

### 5.6. `401` Is Not `403`

| Outcome | Typical interpretation | Checks |
|---|---|---|
| `401 Unauthorized` | Missing valid credential, expired token/wrong audience, auth failure | Token mount, issuer, client config, API endpoint, identity |
| `403 Forbidden` | Authenticated identity lacks permissions or authorizer denied | Effective RoleBindings, policies, namespace/resource |
| Network timeout/refused | Cannot reach API endpoint or DNS/TLS/network error | NetworkPolicy, DNS, API server health, TLS trust |
| SDK `in-cluster configuration not found` | Client did not find expected token/CA/service host | Does the app truly need the API? If so, explicit supported auth path |

Status codes may be altered by proxies/API gateways; inspect audit/request IDs to confirm root cause. Never re-enable auto-mount solely due to an unanalyzed network error.

## 6. Identity Federation and Projected Tokens: Avoiding Breaking Valid Flows

### 6.1. A Kubernetes Token Is Not a Cloud Access Token

A ServiceAccount token issued by Kubernetes can serve as a **subject token** in federation to obtain another identity, such as cloud IAM credentials or a Vault token. Integrations may:

- Use Kubernetes TokenRequest and a projected token with a dedicated `audience`.
- Use a mutating webhook injecting a projected volume and environment variables pointing to the token file.
- Use node metadata/proxies/credential providers delivering credentials outside the default API token path.
- Use a service mesh/identity agent with its own lifecycle.

You cannot assume every integration reads `/var/run/secrets/kubernetes.io/serviceaccount/token` or continues working when auto-mount is disabled. Read **provider- and version-specific documentation**.

### 6.2. AWS, Azure, Google Cloud, and Internal Systems

Examples requiring review (not copy-paste configurations):

| Environment | Related mechanism | What to verify |
|---|---|---|
| AWS EKS IAM Roles for Service Accounts | Web identity token and AWS SDK exchange | Token projection/injection, audience, trust policy subject, role ARN, SDK token path |
| Azure Workload Identity | Workload identity webhook / federated credential | Pod labels/SA annotations, token audience, env/volume injection, identity binding |
| GKE Workload Identity Federation | GKE metadata server / Kubernetes identity mapping by mode | Credential delivery mechanism, KSA/GSA/IAM policies, audience/token dependence |
| Vault Kubernetes auth | Kubernetes JWT authentication | Token path, `audience`, bound SA/namespace, TokenReview/auth config |
| SPIFFE/SPIRE | Workload identity and attested identity | Socket/agent mounts, node/workload attestation, whether SA token is needed |

**Warning:** A webhook may still inject a token into a Pod setting `automountServiceAccountToken: false`, or conversely disabling auto-mount may break a client expecting the default token. Disabling automount is not a blanket ban on all projected tokens; inspect manifests **post-admission** and verify actual SDK usage.

### 6.3. Exact Audience Is a Protective Boundary

A token meant for the Kubernetes API should not be misused as a universal credential for registries, Vault, or cloud services. When a relying party supports TokenRequest:

- Request a token with an audience specific to that relying party.
- Configure an appropriate TTL and bound identity where supported.
- Verify the relying party **validates issuer, signature, audience, expiry, subject, and trust conditions**.
- Scope mounts to the right container/path; do not add them blindly to all containers.
- Never print tokens in CI/debug logs or HTTP headers.

A custom audience does not replace Kubernetes RBAC for API server calls. The relying party's authorization boundary and Kubernetes' authorization boundary are two distinct layers.

### 6.4. Manual Token Projections Can Coexist with `automount: false`

The example in Section 3.5 explicitly mounts `external-identity-token` into one container. This is valid when the workload **genuinely** needs identity federation; reviewers must distinguish:

- Default API token auto-mount is disabled.
- An explicit projected token still exists with an appropriate audience and expiry.
- The token resides on the receiving container's filesystem and thus still faces credential exfiltration risks.
- RBAC, cloud IAM/trust conditions, and network access must still be restricted.
- Rotating a projected token does not erase copies already exfiltrated from the container.

### 6.5. When Should `automountServiceAccountToken` Not Be Changed Immediately?

Before modifying a production workload, check:

1. Is there a Kubernetes client or operator reconciliation loop?
2. Is there a sidecar needing TokenReview, metadata discovery, service mesh identity, or a policy agent?
3. Is cloud federation/webhook injection deployed?
4. Do startup/migration scripts call `kubectl`?
5. Does a CronJob call the API only at rare schedules or during failure recovery?
6. Does a healthcheck/metrics agent read the Kubernetes API?
7. Are there end-to-end tests for cold starts, reschedules, HPA rollouts, and restarts?
8. If switching to an explicit projected token, is the client configured with the right token file path, audience, and refresh logic?

If uncertain, mark `NEEDS_REVIEW` and test in staging. Never auto-approve permanent exceptions simply because "the app failed once."

## 7. Defense in Depth When Disabling Automatic Mounting

### 7.1. RBAC Does Not Vanish When Mounting Is Disabled

An SA with a broad ClusterRoleBinding retains its control-plane permissions even when Pods set `automountServiceAccountToken: false`. If a token is obtained through another path, those permissions remain dangerous. Therefore:

- Audit all RoleBindings/ClusterRoleBindings for the SA.
- Avoid binding `cluster-admin` to the `default` ServiceAccount.
- Use separate SAs for controllers and ordinary workloads.
- Prevent Pods from borrowing high-privilege SAs merely by editing `serviceAccountName` where admission/tenant policies require restrictions.
- Minimize `get/list/watch secrets`, `create pods`, `pods/exec`, `impersonate`, and workload mutation rights to actual need.

### 7.2. The `default` ServiceAccount

Pods omitting `serviceAccountName` typically use the namespace's `default` ServiceAccount. Governance options:

1. Set `automountServiceAccountToken: false` on `default` in namespaces covered by policy (when no exceptional workloads rely on the default behavior).
2. Still require each workload to have a dedicated SA with a clear purpose and `automount: false` in its Pod template if not calling the API.
3. Use admission to block Pods from overriding to `true` outside an allowlist.
4. Monitor newly created namespaces and the `default` SA lifecycle.

Patching `default` SA in production can affect newly created Pods; inventory dependencies and prepare a rollout plan rather than applying changes en masse untested.

### 7.3. NetworkPolicy Complements, Does Not Replace, Token Controls

Network policies can restrict paths from Pods to the Kubernetes API endpoint where CNI implementations support it. However:

- NetworkPolicy does not remove mounted credentials.
- The API server may be reachable via ClusterIP, host IPs, load balancers, or special routes; understand your CNI, host networking, and exceptions.
- Different network-policy engines treat egress to node/API/control plane differently.
- Blocking API access over the network can break webhook callbacks, identity federation, or telemetry depending on the workload.

Never replace `automountServiceAccountToken: false` with "blocking port 443 is enough," and never assume default-deny NetworkPolicy suffices without verifying actual reachability paths.

### 7.4. Pod Security and Linux Runtime

`runAsNonRoot`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `seccompProfile: RuntimeDefault`, and `capabilities.drop: ["ALL"]` reduce container compromise surfaces. However, a token mounted read-only can still be read by processes with file read access; `readOnlyRootFilesystem` **does not** make the token unreadable.

Pod Security Admission `restricted` enforces many runtime privilege controls; it **does not automatically guarantee `automount: false`**. Enforce that field with a dedicated policy or organizational control.

### 7.5. Secret Management and Image Pulls Do Not Solve API Token Exposure

Never use:

- Registry credentials to call the Kubernetes API.
- Database passwords as ServiceAccount tokens.
- `imagePullSecrets` as "proof a Pod lacks an SA token."
- Static Kubernetes Secrets holding legacy API tokens as a workaround when disabling auto-mount.

Each credential has its own audience, scope, issuer, and consumer. If a workload needs the Kubernetes API, use a ServiceAccount identity with minimal RBAC and supported token mechanisms; if not, avoid provisioning credentials.

### 7.6. API Server Auditing and Token Misuse

When audit integration is active, monitor:

- `user.username` matching `system:serviceaccount:<ns>:<sa>`.
- Verb, resource, subresource, namespace, and response status.
- Source IP, user agent, request URI, and timestamp (per audit policy).
- Token usage from unexpected Pods/workloads or outside normal schedules.
- RBAC binding changes widening SA permissions.
- Unusual projected token / TokenRequest creation events if surfaced by API audit.

Audit policies must avoid logging raw Authorization headers, tokens, Secret values, or sensitive bodies; enforce SIEM RBAC and retention. Never assume audit logs always include the Pod name on API calls: mapping actor→Pod may require correlating network/telemetry records.

## 8. Inspecting Kubernetes Manifests and Live Pods **Without Reading Tokens**

### 8.1. Recommended Inspection Order

1. Identify namespace, workload controller, Pod template, ServiceAccount, and all containers/sidecars.
2. Read Pod-level and ServiceAccount-level `automountServiceAccountToken` via metadata.
3. Cross-check the precedence table in Section 3 to determine auto-mount intent.
4. Inspect `volumes` and `volumeMounts` post-admission rather than trusting a single boolean.
5. Check for manually declared or webhook-injected projected `serviceAccountToken` volumes.
6. Inspect RBAC/RoleBindings and any other identity federation mounts.
7. Check application smoke tests and API audits after rollout.
8. Save **sanitized** evidence: Pod/SA names, volume names, mount paths, booleans, and ticket IDs; never save token values.

### 8.2. Viewing Pod and ServiceAccount Automount Fields

Using read-only access in the assigned lab namespace:

```bash
# POD_NAME is an existing Pod in namespace identity-lab.
# Only reads the service account name and boolean field; never prints Secret values.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}'

# SA_NAME obtained from the Pod; may be default.
kubectl get serviceaccount SA_NAME -n identity-lab \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'
```

**Interpreting results:**

- `false` on Pod: Pod requests no automatic mount; still verify actual volumes.
- `true` on Pod: Pod overrides SA setting even if SA is `false`.
- **Blank line:** Field is unset, **not `false`**. Check SA and default behavior.
- `false` on SA with blank Pod field: usually no auto-mount due to SA setting.
- Both blank: common default is auto-mount unless another policy intervenes.

Never conclude a token is absent solely because JSONPath prints blank. Never modify production SAs/Pods directly to test.

### 8.3. Viewing Pod Volume Names Without Viewing Token Bytes

```bash
# Shows names and projected source types. Does not read filesystem tokens.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{range .projected.sources[*]}{.serviceAccountToken.path}{" "}{.serviceAccountToken.audience}{" "}{end}{"\n"}{end}'

# Shows mount names/paths for regular containers.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{range .volumeMounts[*]}{.name}{":"}{.mountPath}{" "}{end}{"\n"}{end}'
```

If the Pod has init containers/sidecars, also inspect `.spec.initContainers` and applicable container types; e.g.:

```bash
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{"\t"}{range .volumeMounts[*]}{.name}{":"}{.mountPath}{" "}{end}{"\n"}{end}'
```

Live Pods may show a projected volume like `kube-api-access-xxxxx`; inspect volume sources and mounts. **A different volume name** does not prove safety, since webhooks can mount tokens at custom paths; `volumeMounts` shows which containers can access a volume.

These commands return metadata only, yet metadata can still reveal internal hostnames, audiences, or paths; store evidence only in authorized locations. Never run `kubectl exec ... cat /var/run/secrets/kubernetes.io/serviceaccount/token`—that leaks credentials.

### 8.4. Inspecting Workload Controllers / Templates

Example with Deployment:

```bash
kubectl get deployment web-frontend -n identity-lab \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}{.spec.template.spec.automountServiceAccountToken}{"\n"}'
```

With CronJob:

```bash
kubectl get cronjob cleanup-report -n identity-lab \
  -o jsonpath='{.spec.jobTemplate.spec.template.spec.serviceAccountName}{"\n"}{.spec.jobTemplate.spec.template.spec.automountServiceAccountToken}{"\n"}'
```

Checking only the controller template is insufficient: running Pods may belong to an older revision. Cross-check ReplicaSet/Pod labels, rollout revisions, and actual Pod volume/mount metadata.

### 8.5. Checking RBAC Under the Exact Identity

When the reviewer has impersonation permissions in the lab namespace:

```bash
# Evaluates authorization only; requires no token value.
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:identity-lab:config-reader \
  -n identity-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:identity-lab:config-reader \
  -n identity-lab
```

Notes:

- `--as` uses API server impersonation; the caller must be **authorized to impersonate** that subject—it is not granted by default.
- `can-i` answers permissions for the queried identity at that moment, without proving the running app actually uses that token.
- Admission/webhook policies can enforce extra conditions when creating/modifying resources; RBAC simulation does not replace end-to-end integration tests.
- `yes` for `get configmaps` may be broader than the sample Role if `resourceNames` is used; verify exact resource constraints in policy/review.

### 8.6. Never Print the Token to Verify "Token Is Disabled"

**Do not do:**

```bash
# WRONG — illustrates a command you must not run:
kubectl exec POD_NAME -n identity-lab -- \
  cat /var/run/secrets/kubernetes.io/serviceaccount/token
```

If a token exists, that command exposes the bearer credential in terminals, shell history, recordings, or CI logs. Check only **volume declarations/mount paths** and app behavior. In a sandbox, file-existence probes without printing contents may be used if authorized and strictly necessary; for most reviews, Pod metadata suffices.

### 8.7. Server-Side Dry Run and Admission Mutations

When you have a secret-free manifest and the sandbox cluster permits:

```bash
# Server dry-run: invokes API/admission without persisting the object, depending on
# API server/webhook dry-run support. Use dummy manifests only.
kubectl apply --dry-run=server -f pod-no-token.lab.yaml -o yaml
```

**Limitations:** Server-side dry-run may be rejected if an admission webhook does not support dry-run or rejects the policy. Output can still reveal metadata and defaulted fields. For real manifests containing sensitive `environment` fields, do not print full output to logs/tickets. Server dry-run helps preview mutations, yet the **persisted Pod post-admission** is the true evidence for deployed workloads.

### 8.8. Post-Rollout Checks

| Check | Evidence | Valid conclusion |
|---|---|---|
| Pod/SA flags | JSONPath booleans | Auto-mount intent per precedence |
| Pod volumes | Names and projected source types | Presence/absence of SA token volume as reviewed |
| VolumeMounts of all containers | Mount paths/names | Which specific containers see the token |
| Sidecar injection | Stored Pod spec / admission audit | Credentials injected by webhooks |
| Application smoke tests | Healthy, no kube-api client regression | Primary functionality works |
| RBAC bindings | Roles/RoleBindings/`can-i` | Authorization scope was not widened |
| API audit | SA username, verbs, resources | Whether SA shows unexpected API usage |

Never conclude "no token can exist anywhere" merely because the default mount is absent; another credential may arrive via secret volumes, env vars, `hostPath`, metadata server, or sidecars.

## 9. Lab A — Static YAML Review and Precedence (No Cluster Needed)

### 9.1. Purpose and Safety Scope

Lab A uses **hypothetical manifests** containing no real tokens, creates no Pods, and requires no cluster. Learners can inspect them directly or run a YAML/schema linter in a lab environment. All `registry.example.invalid`/digest placeholders are **non-deployable**, so **do not run** these sample manifests.

Determine whether the default API token auto-mounts based on the two fields, and then inspect for explicit projections.

### 9.2. ServiceAccounts Fixture Set

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-deny
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-allow
  namespace: identity-lab
automountServiceAccountToken: true
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-unspecified
  namespace: identity-lab
```

### 9.3. Six Cases to Solve

| Case | Pod automount | ServiceAccount | SA automount | Expected outcome |
|---|---|---|---|---|
| A | `false` | `sa-allow` | `true` | No auto-mount |
| B | Unspecified | `sa-deny` | `false` | No auto-mount |
| C | `true` | `sa-deny` | `false` | **Auto-mounts** |
| D | Unspecified | `sa-unspecified` | Unspecified | Auto-mounts by default |
| E | `false` | `sa-unspecified` | Unspecified | No auto-mount |
| F | Unspecified | `sa-allow` | `true` | Auto-mounts |

**Mandatory explanation:** Case C proves setting only SA `false` is insufficient if the Pod explicitly sets `true`. Case D demonstrates "unspecified" is not `false`.

### 9.4. Case G — Field Is `false` Yet Explicit Token Exists

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: manual-token
  namespace: identity-lab
spec:
  serviceAccountName: sa-deny
  automountServiceAccountToken: false
  containers:
    - name: federation-client
      image: registry.example.invalid/team/client@sha256:REPLACE_WITH_REAL_DIGEST
      volumeMounts:
        - name: projected-identity
          mountPath: /var/run/secrets/external
          readOnly: true
  volumes:
    - name: projected-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: external-service.example.invalid
              expirationSeconds: 3600
```

Answer: **Default automatic mount is disabled; an explicit projected token is still mounted** for container `federation-client`. If the policy goal is "container must have zero SA tokens," Case G must be treated as an exception or **BLOCK** depending on business purpose and policy.

### 9.5. Case H — Checking `imagePullSecrets` Semantics

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-private
  namespace: identity-lab
automountServiceAccountToken: false
imagePullSecrets:
  - name: registry-pull-only
```

Answer: Kubelet can still use registry credentials via ServiceAccount/`imagePullSecrets` to pull the image without auto-mounting a Kubernetes API token into the application container. Do not conclude `imagePullSecrets` is automatically safe just because `automount` is `false`; review Secret type, scope/rotation, and registry role.

### 9.6. Submission and Criteria

Learners complete a table for A–H:

- Auto-mount default API token? `YES/NO`.
- Explicit projected token present? `YES/NO`.
- Which containers receive the volume/token?
- What RBAC is needed if an API client exists?
- Decision `PASS/NEEDS_REVIEW/BLOCK` per policy?

No `kubectl` is needed yet. This exercise assesses manifest reading and reasoning without touching real tokens.

## 10. Lab B — Kubernetes Sandbox: Comparing Two Pods With and Without Auto-Mount

### 10.1. Prerequisites and Limits

Lab B is **optional**, performed only with an authorized `identity-lab` namespace assigned by the platform owner, Pod/ServiceAccount creation permissions in that namespace, and cluster policy approval. Otherwise, use the expected outputs in Section 10.5 and perform metadata analysis.

Never use production namespaces, read raw tokens, create ClusterRoleBindings or grant `cluster-admin`, or modify `default` SAs in shared namespaces. Authoring workers **do not execute** any Kubernetes commands.

### 10.2. Two ServiceAccounts

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-no-token
  namespace: identity-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-default-token
  namespace: identity-lab
automountServiceAccountToken: true
```

Create no RoleBindings; neither SA receives extra permissions in this lab. **Note:** Clusters may have pre-existing ClusterRoleBindings, so never blindly assert effective permissions are strictly zero. Check if lab policy requires verification.

### 10.3. Two Test Pods

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-auto-token
  namespace: identity-lab
  labels:
    lab: token-mount
spec:
  serviceAccountName: lab-no-token
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: with-default-token
  namespace: identity-lab
  labels:
    lab: token-mount
spec:
  serviceAccountName: lab-default-token
  # Omits automount on Pod: inherits from SA (true).
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

Image `pause:3.10` is strictly for testing admission/Pod metadata in a sandbox, **not a digest-pinned production image**. Image policy may require signed/digest-pinned references or a registry mirror; if pulling is blocked, substitute an approved sandbox image. Never place tokens into images, `env` files, or container arguments.

### 10.4. Two Practice Levels

**Level 1 — Without creating any Pods:** Save manifests in a secret-free lab directory and run only linters/client dry-runs if permitted:

```bash
kubectl apply --dry-run=client -f sa.lab.yaml
kubectl apply --dry-run=client -f pods.lab.yaml
```

This is a client-side syntax check; it **does not** prove API server mutations or actual volumes. In clusters permitting server dry-run, you may compare output within lab scope, without logging manifests containing credentials to production logs.

**Level 2 — Sandbox with resource creation permissions:** Authorized platform owners/learners may apply dedicated manifests inside the lab namespace and inspect **metadata only**:

```bash
# Run only when authorized to create these exact lab resources.
kubectl apply -f sa.lab.yaml
kubectl apply -f pods.lab.yaml

# Read fields only; never print tokens.
kubectl get pod no-auto-token -n identity-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\n"}{end}'
kubectl get pod with-default-token -n identity-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\n"}{end}'
```

For Pods with default tokens, reviewers typically observe `kube-api-access-...`; for `no-auto-token`, that volume is typically absent. However, cluster admission webhooks may inject other volumes, so inspect `projected.sources` and `volumeMounts`, not just names.

**Test limitation:** Having no new `RoleBinding` does not mean the token fails authentication. This lab tests identity exposure in Pod specs, not API exploitation.

### 10.5. Expected Observations

| Pod | SA setting | Pod setting | Expected default token mount |
|---|---|---|---|
| `no-auto-token` | `false` | `false` | No default token volume/mount |
| `with-default-token` | `true` | Unspecified | Default projected token volume/mount under standard admission |

If results differ from expected, inspect admission webhooks, API server version, ServiceAccount admission configuration, effective Pod spec, and policies. Never jump to "the cluster was hacked."

### 10.6. Sandbox Resource Cleanup

Only after verifying namespace and resource ownership:

- Delete **by exact name** the two Pods and two ServiceAccounts created by the lab, per sandbox policy.
- Never delete shared namespaces or the `default` SA.
- Never run namespace-wide deletion, `kubectl delete all --all`, or broad unverified label selectors.
- If the lab uses a shared namespace, cleanup must be performed by an authorized operator/learner.

This lesson executes no cleanup. If cluster operations are not permitted, stopping at Level 1 / static review suffices.

## 11. Lab C — Simulating Policy and Precedence with Python Standard Library

### 11.1. Objective

No Docker, Kubernetes, network, tokens, Secrets, or accounts required. The script uses **in-memory fixture lists only**, performing no file reads or API calls.

Learners verify:

- Explicit Pod `false` always blocks **automatic** token mounting even if SA is `true`.
- Explicit Pod `true` overrides SA `false`.
- Unspecified Pod inherits the SA setting.
- Unspecified Pod + SA uses default behavior.
- Explicit projected tokens can still appear when `automount` is `false`.
- Missing SA metadata in inventory must be marked **UNKNOWN**, never guessed as PASS.
- `imagePullSecrets` does not imply a Kubernetes API token.

### 11.2. Simulation Script

Save as `automount_review_lab.py` in your personal lab directory. This code requires no third-party packages and must not be used as a production Kubernetes admission policy:

```python
#!/usr/bin/env python3
"""Kubernetes SA token exposure model (fixtures only; no API/network)."""

# True/False = field declared; None = field omitted.
SERVICE_ACCOUNTS = {
    ("identity-lab", "sa-deny"): False,
    ("identity-lab", "sa-allow"): True,
    ("identity-lab", "sa-unspecified"): None,
    ("identity-lab", "sa-private"): False,  # Has imagePullSecrets in lab.
}

PODS = [
    dict(id="A", ns="identity-lab", sa="sa-allow", pod=False),
    dict(id="B", ns="identity-lab", sa="sa-deny", pod=None),
    dict(id="C", ns="identity-lab", sa="sa-deny", pod=True),
    dict(id="D", ns="identity-lab", sa="sa-unspecified", pod=None),
    dict(id="E", ns="identity-lab", sa="sa-unspecified", pod=False),
    dict(id="F", ns="identity-lab", sa="sa-allow", pod=None),
    dict(id="G", ns="identity-lab", sa="sa-deny",
         pod=False, projected=True),
    dict(id="H", ns="identity-lab", sa="sa-private",
         pod=None, image_pull_secret=True),
    dict(id="I", ns="identity-lab", sa="sa-not-in-inventory", pod=None),
]

def decide(pod):
    """Return default token mount policy & explicit token review status."""
    # Reviewers never guess when inventory lacks information.
    key = (pod["ns"], pod["sa"])
    if pod["pod"] is None and key not in SERVICE_ACCOUNTS:
        return "UNKNOWN_SA"

    pod_setting = pod["pod"]
    sa_setting = SERVICE_ACCOUNTS.get(key)

    if pod_setting is not None:
        default_mount = pod_setting
    elif sa_setting is not None:
        default_mount = sa_setting
    else:
        default_mount = True  # Common admission default.

    if pod.get("projected"):
        # False does not remove manually declared token volumes.
        return "EXPLICIT_TOKEN_REVIEW" if not default_mount else "DEFAULT_AND_EXPLICIT"

    return "AUTO_ON" if default_mount else "AUTO_OFF"

results = {pod["id"]: decide(pod) for pod in PODS}
for case, decision in results.items():
    print(case, decision)

assert results == {
    "A": "AUTO_OFF",
    "B": "AUTO_OFF",
    "C": "AUTO_ON",
    "D": "AUTO_ON",
    "E": "AUTO_OFF",
    "F": "AUTO_ON",
    "G": "EXPLICIT_TOKEN_REVIEW",
    "H": "AUTO_OFF",
    "I": "UNKNOWN_SA",
}

assert sum(value == "AUTO_ON" for value in results.values()) == 3
assert sum(value == "AUTO_OFF" for value in results.values()) == 4
print("LAB PASS")
```

### 11.3. Expected Output

```text
A AUTO_OFF
B AUTO_OFF
C AUTO_ON
D AUTO_ON
E AUTO_OFF
F AUTO_ON
G EXPLICIT_TOKEN_REVIEW
H AUTO_OFF
I UNKNOWN_SA
LAB PASS
```

This script classifies baseline state; it **does not verify actual Pod admission**, read projected volumes, inspect RBAC/IAM, or check provider-specific injection. A real CI checker must validate manifest structures and rendered/admitted Pods, not just precedence tables.

### 11.4. Negative Tests to Reinforce Precedence

In a copy of the script:

1. Change Case C `pod=True` to `pod=False` → result must shift from `AUTO_ON` to `AUTO_OFF`, regardless of SA setting.
2. Change Case B from `sa-deny` to `sa-allow` → `AUTO_ON` if Pod omits the field.
3. Remove `projected=True` in G → `AUTO_OFF`, remembering that real manifests would still need to drop the explicit volume.
4. Change Case H to Pod explicit `true` → `AUTO_ON`; `imagePullSecrets` does not govern this.
5. Assign Case I Pod explicit `false` → `AUTO_OFF` despite missing SA setting, yet **SA inventory remains incomplete**, requiring an independent governance finding.

If modifying fixtures, update expected assertions accordingly. Never simply delete assertions to get `LAB PASS`.

### 11.5. Advancing from Metadata to Policy

A production policy aiming to ensure "workloads needing no API token have none" must examine:

- Exact Pod-level field after Helm/Kustomize/overrides.
- SA reference/namespace and SA-level field.
- ServiceAccount admission defaulting.
- Projected token volumes with explicit audiences.
- Mounts across app, init/sidecar, and webhook-injected containers.
- RBAC and identity federation permissions.
- Exception approved scope, owner, and expiry.

An admitted Pod can receive token volumes/mounts through other mechanisms; precedence-table modeling alone will miss them.

## 12. Policy-as-Code and CI/CD: Enforcing Without Breaking Valid Workloads

### 12.1. Defining the Target Policy

Policy should not simply state "every Pod must be `false`" if the organization operates controllers needing the Kubernetes API. Classify workloads:

**Group 1 — No Kubernetes API needed:** Pod template `automountServiceAccountToken: false` is required; SA should also be `false`; no explicit SA token volumes without an exception.

**Group 2 — Needs Kubernetes API:** Dedicated SA, minimal RBAC, bound/short-lived/audience-appropriate token, and auditing. May use default auto-mount or explicit projected token per approved architecture.

**Group 3 — Needs federation to cloud/Vault:** Default `false` for API token if integration supports it; provision exact projected token/metadata credential, audience, and reviewed permissions. Never treat cloud credentials as "uncontrolled" simply because no default Kubernetes token exists.

**Group 4 — Undetermined:** `NEEDS_REVIEW`; never auto-mark as false positive or permanently approve.

### 12.2. Gate Stages

```mermaid
flowchart TD
  SOURCE["Git: YAML / Helm / Kustomize"]
  RENDER["Render manifests / allowed values"]
  STATIC["Static check: SA + Pod fields + explicit projections"]
  RBAC["RBAC/Identity permission review"]
  ADMIT["Admission policy + controlled mutations"]
  STAGE["Staging Pod mounts + app smoke test"]
  AUDIT["Post-rollout API audit and drift detection"]
  SOURCE --> RENDER --> STATIC --> RBAC --> ADMIT --> STAGE --> AUDIT
```

1. **Source lint:** Catch missing/wrong fields in YAML/Kustomize/Helm pre-merge.
2. **Rendered manifest check:** Inspect actual Pod templates after Helm values/overlays.
3. **Identity check:** SA mappings, RoleBindings, projected tokens, and federation annotations.
4. **Admission enforcement:** Use ValidatingAdmissionPolicy/Kyverno/Gatekeeper or platform policy per version/setup, checking exact boundaries.
5. **Runtime verification:** Inspect actual Pod mounts post-mutation/cold start in staging.
6. **Audit:** Monitor SA/API usage and permission drift post-deployment.

Never print tokens or dump full Secret objects as "security evidence."

### 12.3. Vendor-Neutral Pseudopolicy

```yaml
# PSEUDOPOLICY: not an apply-ready Kubernetes resource.
policy_id: K8S-SA-AUTOMOUNT-001
target: "Pods for workloads classified as no-kubernetes-api"
required:
  pod_template_spec:
    automountServiceAccountToken: false
  service_account:
    purpose_and_owner: documented
    automountServiceAccountToken: false
  projected_token_volumes: "none unless approved exception"
  rbac: "no unused API permissions"
exceptions:
  require:
    - owner
    - api_use_case
    - namespace_and_service_account
    - minimal_rbac
    - audience_and_token_lifecycle
    - expiry_date
    - approver
verification:
  - "inspect admitted Pod volume and mounts"
  - "smoke-test workload"
  - "check API audit and identity drift"
```

Setting `automount: false` in source aids reviews and avoids relying on SA settings in other namespaces, yet policies must also check projected token volumes and sidecar injection if the goal is "no tokens."

### 12.4. Two Reasonable Policy Variants

| Policy | PASS condition | Trade-off |
|---|---|---|
| **Strict explicit false** | Every "no-API" workload writes `false` directly in its Pod template | Easy to read/scan; may require updating many manifests |
| **Effective default false** | Pod leaves blank while SA is `false`; no actual token mount | Flexible, yet relies on SA and admission; requires cross-resource resolution |

For high-risk workloads, prefer strict explicit `false` plus an admission guard; for legacy workloads, roll out namespace by namespace, reducing false positives by reading SA inventory. Under either policy, **Pod explicit `true` overriding SA `false`** must always be flagged.

### 12.5. Helm Charts and Values

Charts often follow conventions like:

```yaml
# values.yaml — non-secret example, depends on chart template implementation.
serviceAccount:
  create: true
  name: "web-frontend"
  automountServiceAccountToken: false
pod:
  automountServiceAccountToken: false
```

Keys in `values.yaml` **are not Kubernetes schema**. The Helm chart must actually render them into:

- Top-level `automountServiceAccountToken` on ServiceAccount.
- `Deployment.spec.template.spec.automountServiceAccountToken` (or matching workload kind).

If a chart ignores a value, the setting has no effect. Always inspect rendered manifests via Helm CLI or CI render tools; never infer from value names.

### 12.6. Kustomize Overlays

Overlays can alter `serviceAccountName` or Pod template fields. Reviewers must compare:

- Base vs. dev/staging/prod overlays.
- Object name/namespace after transformers.
- Whether patch selectors target the right resource.
- Whether the field sits at the right nesting inside Pod template.
- Whether admission/sidecar injection adds projected tokens post-render.

A base Pod template with `false` overridden to `true` in the prod overlay is **drift/risk** and must not be overlooked because the base looked safe.

### 12.7. ValidatingAdmissionPolicy, Kyverno, Gatekeeper

Admission engines can enforce cluster/namespace policies when deployed at supported versions. Ensure you:

- Target actual Pod kinds observed by admission, including controller-created Pods.
- Inspect the **final Pod post-mutation** when policies regulate volumes/mounts.
- Scope by namespaces/labels/SAs and governed exception allowlists.
- Run `audit/warn` before `enforce` during migrations where supported.
- Never trust self-written tenant annotations as exceptions unless enforced/approved by security platform controls.
- Maintain high availability for policy engines and webhooks; decide fail-open vs. fail-closed deliberately.

For example, a rule checking only `Pod.spec.automountServiceAccountToken == false` can **miss** explicit projected token volumes. Conversely, a rule checking only "no volume named `kube-api-access`" can be bypassed with a differently named token mount. Policies must inspect projected source structures and effective objects.

### 12.8. Auditing RBAC Across the Lifecycle

Disabling auto-mount must never be used as an excuse to leave unused RoleBindings behind forever. CI/policy should detect:

- Decommissioned ServiceAccounts still holding ClusterRoleBindings.
- Apps converted to no-API that still retain `list/watch secrets`.
- `default` SAs bound to unnecessary broad permissions in namespaces.
- TokenRequest permissions or identity federation trust conditions broader than needed.
- Privileged debug/ephemeral containers permitted to read out-of-scope mounts.

RBAC review requires understanding authorizers/provider implementations. Indirect permissions like creating Pods/Jobs running as another SA create escalation paths if admission fails to govern identity usage.

### 12.9. Time-Bounded Policy Exceptions

A valid exception must record:

| Field | Example |
|---|---|
| Workload/namespace | `operator-a / platform-ops` |
| ServiceAccount | `operator-a-controller` |
| Reason | Watch specific CRDs and reconcile Deployments |
| Token mechanism | Bound projected token, audience for API server |
| RBAC | Namespaced get/list/watch for designated resources |
| Owner | Platform operators |
| Approver | Security/platform reviewer |
| Evidence | Integration tests, API audit, Pod volume review |
| Expiry/review | Re-review date upon version upgrade or feature change |

Never accept "the operator needs all permissions" or "it's always been this way" as standalone justification. Permissions and token exposure must trace to actual behavior.

### 12.10. CI Negative Tests

In secret-free CI fixtures:

1. Base Deployment template `false` → passes `no-API` class.
2. Production overlay sets `true` → fails.
3. ServiceAccount `false`, Pod `true` → fails (Pod override).
4. Pod `false` with unapproved explicit projected SA token → fails.
5. Chart sets `false` in values but template omits field → fails strict mode.
6. CronJob places field under `spec.template.spec` (wrong nesting) → fails schema validation.
7. Allowlisted operator with minimal RBAC and valid token audience → conditional review/pass.
8. Pod without auto-mount yet webhook injects cloud token → triggers provider identity path review, never marked "credential-free."
9. Unknown/missing SA in inventory → `NEEDS_REVIEW`, never auto-PASS.
10. `imagePullSecrets` present alongside `automount: false` → not flagged as a violation (two separate mechanisms).

## 13. Troubleshooting After Disabling Auto-Mount

### 13.1. Error and Root Cause Matrix

| Symptom | Possible cause | Safe check |
|---|---|---|
| `in-cluster configuration not found` | SDK looks for missing default token path | Does app truly need API? Check code paths, Pod volumes, client config |
| `401 Unauthorized` from Kubernetes API | Missing/expired/wrong-audience token | Inspect client/identity config and audit, **never print token** |
| `403 Forbidden` from Kubernetes API | Authenticated but lacking RBAC rights | Review Roles/RoleBindings and namespace/verb/resource |
| `kubectl` in Job fails | Job previously relied on default token | Add dedicated API-client SA, token mechanism, and minimal RBAC |
| Web server healthy yet metrics sidecar fails | Sidecar calls Kubernetes API itself | Review sidecar dependency, scoped token path, and permissions |
| Vault Kubernetes auth fails | Vault requires matching token/projected audience | Check Vault auth config, TokenReview, projected token/mount |
| AWS IRSA/Azure workload identity fails to get credentials | Wrong token projection/webhook env/volume | Check provider-specific injection, audience, trust subject |
| GKE app still gets cloud credentials when `automount: false` | Uses metadata server or separate integration | Check actual identity path; do not assume zero cloud rights |
| App fails private image pull | `imagePullSecrets`/registry auth error | Check SA `imagePullSecrets`, node identity, kubelet events; do not hastily enable API token |
| Controller retains permissions when token mount disabled | RBAC bindings still exist | Audit bindings; disabling mount does not revoke RBAC |
| `kube-api-access-...` present despite SA `false` | Pod explicit `true` or admission/webhook behavior | Check Pod field, actual volume/projected sources, all containers |
| No `kube-api-access` yet token still present | Manual projected token or custom secret/sidecar mount | Check all `volumes`/`volumeMounts`, audience, and source |
| SA `false` yet new Pod auto-mounts | Pod `true` overrides SA `false` | Fix Pod template, enforce policy, roll out |
| Old Pods retain tokens after ServiceAccount edit | Existing Pods do not lose token volumes automatically | Update template and roll out new Pods |
| CI PASS yet production Pod has token | Helm/Kustomize overlay, webhook, or config drift | Render actual values/profiles and inspect admitted Pod |
| `kubectl auth can-i --as` returns Forbidden | Reviewer lacks impersonation rights | Request authorized read-only review from platform; never grab tokens as workaround |
| Pod fails to start after security change | Image/user/seccomp/volume/resource issues | Debug separately; do not blindly blame auto-mount |
| Audit shows `system:serviceaccount:ns:name` after disabling mount | SA still active via another token/old Pod | Correlate Pod revisions, projections, events, source IP |
| Switching from `default` SA to custom SA breaks registry pull | Custom SA lacks `imagePullSecrets` | Manage image pull credentials separately from Kubernetes API tokens |
| Policy engine blocks valid controller | Incomplete exception classification | Add narrow allowlist with owner, RBAC, and expiry |
| Token leaked in CI logs | Logging/exec/debug read token value | Revoke/rotate per mechanism, investigate access and remediate |

### 13.2. Decision Flow to Distinguish Error Types

```mermaid
flowchart TD
  A["Workload fails after change"]
  B{"Actually calls Kubernetes API?"}
  C["Inspect app/local runtime/network normally"]
  D{"Credential/token available via right mechanism?"}
  E["If API unneeded: fix app/library dependency"]
  F["If needed: SA + projected token/audience/client config"]
  G{"API authentication succeeds?"}
  H["Check issuer, expiry, audience, trust"]
  I{"API authorization sufficient?"}
  J["Fix minimal RBAC, never use cluster-admin"]
  K["Inspect sidecars, webhooks, federation, audit"]
  A --> B
  B -->|"No"| C
  B -->|"Yes"| D
  D -->|"No"| F --> G
  D -->|"Yes"| G
  G -->|"No"| H --> K
  G -->|"Yes"| I
  I -->|"No"| J --> K
  I -->|"Yes"| K
  C --> E
```

Never assume HTTP 401 always means missing token: issuer/audience/expiry/TLS/proxies can cause it. Never assume 403 requires `cluster-admin`: a wrong-namespace RoleBinding or one missing verb may be the cause.

### 13.3. Safe Inspection Commands

```bash
# Read basic metadata; never dump Secret/token.
kubectl get pod POD_NAME -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{" | "}{.spec.automountServiceAccountToken}{"\n"}'

kubectl get serviceaccount SA_NAME -n identity-lab \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'

# View Pod events/status for image pull or scheduling issues.
kubectl describe pod POD_NAME -n identity-lab
```

`kubectl describe pod` can display **literal environment variable values** and internal metadata depending on workload/cluster, so run only in authorized environments and **do not share full output** into tickets or public chats. For token mount security reviews, prefer targeted JSONPath fields over long dumps.

### 13.4. Spotting Hidden Causes

- App uses `KUBERNETES_SERVICE_HOST` as a signal it is in-cluster and attempts to read the token even though Kubernetes API client features are disabled.
- A library uses the Kubernetes API only on error paths or leader election, so basic smoke tests miss it.
- An init container runs `kubectl get configmap` before the main container starts.
- Sidecar injection adds a token after the source manifest was scanned.
- A token is mounted, yet the client reads the wrong `KUBERNETES_SERVICE_ACCOUNT_TOKEN_FILE` (variable name depends on SDK/integration, with no single universal standard).
- Changing the ServiceAccount alters `imagePullSecrets` or cloud trust mappings beyond token auto-mount.
- The token projection is mounted into the main container instead of the sidecar that needs it, or vice versa.
- Old Pods created before the template change mix revisions during rollout.

### 13.5. Fix the Root Cause Instead of Minting Endless Credentials

When a workload genuinely needs the Kubernetes API:

1. Document the use case and exact API operations.
2. Assign a dedicated ServiceAccount and verify RBAC/RoleBindings.
3. Choose justified auto-mount or an explicit projected token with matching audience/path.
4. Verify token rotation/refresh in the SDK/provider; never embed fixed tokens in code.
5. Scope mounts to needed containers only, withholding them from unrelated workers in the same Pod.
6. Test read/write allow/deny in staging and monitor API audits.

If the workload does not need the Kubernetes API, investigate and remove the dependency/client path trying to read the token; never re-enable auto-mount solely to silence startup errors.

## 14. Safe Production Rollout Process

### 14.1. Why Does Rollout Need Planning?

For a web server not using the Kubernetes API, disabling the token rarely affects functionality. However, production apps may involve:

- Injected sidecars depending on the token.
- Metrics collectors/Kubernetes clients running only nightly.
- Cloud identity federation or Vault integrations.
- Recovery jobs calling `kubectl` during failures.
- Helm charts/overlays unexpectedly overriding fields.

Thus even a small security hardening change requires reviewing service dependencies and actual runtime impact.

### 14.2. Nine-Step Sequence

1. **Inventory:** List Deployments/StatefulSets/DaemonSets/Jobs/CronJobs and Pods/SAs in the namespace.
2. **Classify:** Identify code paths, sidecars, identity federation, and genuinely required API operations.
3. **Baseline:** Record Pod templates, effective SAs, auto-mount flags, projected sources, mounts, and RBAC without reading tokens.
4. **Design:** For no-API workloads, set Pod template `false` and SA `false` where appropriate; prune excess RBAC.
5. **Render:** Render Helm/Kustomize with actual production values; review overlays and policy exceptions.
6. **Validate:** Run YAML/schema checks, policy-as-code, change previews, and server dry-runs in authorized environments.
7. **Staging:** Create fresh Pods, inspect actual projected volumes/mounts, and smoke-test functionality, cold starts, error paths, and sidecars.
8. **Rollout:** Follow the app's rollout strategy, monitor availability/errors, and keep an approved rollback ready.
9. **Post-check:** Verify new Pod revisions, API audits, RBAC, identity federation, and drift; record evidence.

### 14.3. Canaries and False Positives

If policy classifies the app as no-API, **do not** re-enable tokens simply upon seeing a warning like "could not load in-cluster config" without checking real impact. An optional library may log a warning simply because the Kubernetes client is intentionally disabled. Conversely, if the workload uses `client-go` to renew a Lease for leader election, disabling the token may fail only during leader failover. Test both **happy paths and failure/recovery paths**.

### 14.4. Rollbacks Can Reintroduce Tokens

Rolling back to an older Pod template may re-enable auto-mount and provision projected API tokens on new Pods. If a rollback is necessary to restore service:

- Obtain incident/change approval.
- Temporarily constrain RBAC, NetworkPolicy, and workload exposure as feasible.
- Inspect token mounts and audits during rollback.
- Record a remediation owner and expiry so unneeded token exposure does not persist indefinitely.

A rollback is not a "security-neutral" action; track both functionality and permissions.

### 14.5. Existing Pods and Rollout Semantics

- Deployment template updates create new ReplicaSets/Pods per rollout strategy.
- StatefulSet updates follow StatefulSet update strategies and Pod ordinals.
- DaemonSet rollouts depend on node availability and taints/tolerations.
- CronJob template changes typically affect **newly created** Jobs rather than rewriting running Pods.
- Standalone Pods without controllers require separate recreation procedures.

Never blindly run `kubectl delete pod --all` or mass `kubectl rollout restart` in production just to update a boolean; use change-approved commands with clear owners, namespaces, and rollback plans.

### 14.6. Post-Deployment Compliance Record

```yaml
# DOCUMENTATION RECORD — not a Kubernetes resource.
change_id: IDENTITY-LAB-CHG-001
namespace: identity-lab
workload: web-frontend
workload_class: no-kubernetes-api
service_account: web-frontend
pod_template_automount: false
service_account_automount: false
default_api_token_mount_detected: false
explicit_projected_tokens_detected: false
extra_sidecars_reviewed: true
rbac_review: "no-kubernetes-api-permissions-needed"
staging_smoke_test: pass
admission_policy_review: pass
audit_baseline_link: "redacted-reference"
review_owner: platform-security
review_date: "2026-12-14"
```

These fields illustrate evidence structure, not live cluster results. Never include real IDs/tokens or full Pod specs containing sensitive env values in reports.

## 15. Detecting and Responding to Exposed ServiceAccount Tokens

### 15.1. Common Credential Leakage Paths

- Web application RCE reads default mount `/var/run/secrets/kubernetes.io/serviceaccount/token`.
- CI script accidentally runs `kubectl exec ... cat token` and writes it to logs.
- Debug/ephemeral container gains access to shared volumes/namespace and reads tokens per configuration.
- Over-privileged operator/sidecar receives broad token without adequate hardening.
- Token is copied to env vars, ConfigMaps, Docker images, build artifacts, or unprotected volumes.
- Long-lived legacy ServiceAccount token Secret persists and leaks in backups.
- App path-traversal vulnerability reads the token and returns it over HTTP.
- Workload identity federation token is exfiltrated and exchanged for cloud credentials.

### 15.2. Containment Is More Than Deleting the Token File

If a token leaks:

1. **Identify the identity:** Namespace, SA, Pod/bound object (if determinable), audience, timestamp, and resource permissions.
2. **Assess blast radius:** Which Roles/ClusterRoles are bound to the SA, which cloud federation trusts apply, and were other tokens issued?
3. **Contain:** Isolate the compromised Pod/runner, narrow/revoke SA permissions and identity federation trust per incident plan.
4. **Verify token lifecycle:** Bound/projected tokens expire; legacy tokens follow different revocation/invalidation mechanics. Never assume all tokens revoke immediately simply by deleting one Pod.
5. **Investigate API audit:** Inspect verbs/resources, namespaces, source IP/user agent, TokenRequests, and auth failure patterns.
6. **Check data impact:** Secrets/configs read, Pods/Jobs created, workloads or cloud resources modified.
7. **Remediate:** Patch the vulnerability/leak path; disable auto-mount where unneeded, tighten RBAC, forbid redundant long-lived tokens.
8. **Post-verification:** New Pods lack default token mounts (when unneeded), cloud IAM/cluster rights are scoped, and alerts work.
9. **Preserve evidence:** Never store raw token values; use redacted identity/audit references and an incident timeline.

### 15.3. Do Not Equate "Disabling a ServiceAccount" with Revoking Tokens

A Kubernetes ServiceAccount is not a user account with a universal "disable" toggle across all versions/integrations. Containment techniques may include narrowing RoleBindings, controlled identity removal/replacement, deleting bound Pods/objects, waiting out token expiry, intervening on issuer keys/policies, or revoking at downstream backends as supported. Effectiveness and side effects **depend on token type/issuer/version**.

Never arbitrarily delete a ServiceAccount shared by multiple workloads or rotate cluster signing keys merely to test incident response. Identify all consumers and choose an approved plan with rollback.

### 15.4. What Do Short-Lived Tokens Mitigate?

Bound projected tokens with expiration and binding shrink the window during which a stolen copy remains accepted, depending on token validation and bound object status. However, an attacker can still abuse the token **while valid**, or if still controlling the workload, obtain newly rotated tokens. Always narrow SA permissions, block unneeded API access, and fix the root compromise.

### 15.5. Incident Drill Without Real Tokens

In a tabletop exercise:

```text
Alert:
  Unexpected API requests using system:serviceaccount:app-team:web-app
Known intent:
  Web app should not call Kubernetes API
Evidence:
  Pod revision R1 had auto-mounted token
  New revision R2 has automount false
Questions:
  Which Pods are still R1?
  Any explicit token projection via webhook?
  What RoleBindings/ClusterRoleBindings exist?
  Which API verbs/resources were accessed?
  Was cloud workload identity also available?
  Are secrets/data changes observed?
  What containment can be done without breaking production?
```

Required output: incident timeline, identity access graph, containment decision, remediation, and tests. No need to mint tokens, make unauthorized API calls, modify real RoleBindings, or touch production clusters.

### 15.6. Safe Evidence Preservation

| Safe to store | Must not store |
|---|---|
| Namespace/SA/Pod identifiers | Raw bearer token/JWT |
| Pod automount flags | Contents of `token` file |
| Volume source types and mount paths | Full Secret objects/data |
| Role/RoleBinding metadata | Auth headers or kubeconfigs with credentials |
| API audit event IDs/times/statuses | Debug logs containing plaintext cloud credentials |
| Policy decision/exception IDs | Full projected token file contents |

If a token appeared in logs, redaction alone does not replace server-side incident handling. Retain forensic data through secure channels, handle credentials by type/lifecycle, and notify per policy.

## 16. Fourteen Practical Scenarios and Analysis

### Scenario A — RCE in a Web Server Not Using the Kubernetes API

A frontend Pod is deployed using the `default` ServiceAccount with automatic token mounting. A web framework vulnerability lets an attacker run code inside the container.

**Risk:** The attacker can read the default SA token and probe the Kubernetes API within RBAC/token lifetime limits, even though the web server has no business need for the API.

**Better design:** Assign a dedicated `web-frontend` SA, set `automountServiceAccountToken: false` on both SA and Pod template, grant no unneeded RoleBindings, add runtime hardening, and check API audits. If already compromised, containment/incident response is still required; editing manifests does not revoke already-exposed tokens.

### Scenario B — ServiceAccount `false` Yet Pod `true`

Platform sets `automountServiceAccountToken: false` on the `default` ServiceAccount. A Helm chart renders a Pod template:

```yaml
spec:
  serviceAccountName: default
  automountServiceAccountToken: true
```

**Outcome:** Pod explicit `true` overrides SA `false`. Without a validating policy, the Pod still auto-mounts.

**Fix:** Fix the chart/template, add a policy gate blocking `true` for no-API workloads, and inspect actual Pod mounts in staging. Never claim "the namespace is safe because default SA is false."

### Scenario C — Updating SA Yet Existing Pods Keep Tokens

A team sets ServiceAccount `web` to `false`, yet existing Deployment Pods retain the `kube-api-access-...` projected volume.

**Explanation:** Admission mutation happens at Pod creation; updating an SA does not remove mounts from existing Pods. Tokens maintain their own binding/lifecycle.

**Fix:** Update the Pod template, perform a controlled rollout, and inspect both new and old Pods by revision; do not mass-delete production Pods.

### Scenario D — Sidecar Calling Kubernetes API Breaks After Hardening

The main app is an HTTP server not calling the API, while a sidecar reads ConfigMaps to reload config. After disabling auto-mount, the sidecar loses the default token.

**Issue:** Classifying solely by the main container and overlooking the sidecar.

**Fix:** Consider replacing the sidecar with a platform-supported ConfigMap volume/watch or provisioning a scoped projected token/dedicated SA per architecture. Remember **containers in the same Pod share the ServiceAccount identity** if using SA tokens; if isolation requirements differ, consider splitting workloads/Pods. Review minimal RBAC for the sidecar.

### Scenario E — Private Image Pull Fails; Team Considers Enabling Token

A Pod has `automountServiceAccountToken: false` and a private registry image hits `ImagePullBackOff`. The team thinks kubelet needs the default SA API token to pull.

**Analysis:** Image pull auth uses `imagePullSecrets` or credential providers/node identities, not the application API token file.

**Fix:** Verify image reference, registry hostname, permissions, Secret namespace/type, ServiceAccount `imagePullSecrets`, and node integration. Keep `automount: false` if the app does not need the API.

### Scenario F — CronJob Occasionally Runs `kubectl`

A Job normally processes reports; at month-end it runs `kubectl annotate deployment` to trigger downstream work. After disabling auto-mount, month-end fails while daily smoke tests pass.

**Analysis:** Infrequent API dependency; inadequate integration test coverage.

**Fix:** Isolate the API-calling automation with a dedicated narrow SA/RBAC, or switch the trigger to a GitOps/event API. Test rare schedules and recovery paths. Never grant `cluster-admin` to the entire report Job.

### Scenario G — SDK Logs Warning "in-cluster config not found"

A Java/Python app imports a shared Kubernetes client library even though Kubernetes discovery is disabled in production. After setting `automount: false`, a warning appears in logs while the app stays healthy.

**Analysis:** A log warning does not necessarily mean the workload needs a token. Never provision credentials just to make logs green.

**Fix:** Disable client initialization via feature flag/code path; verify functional tests and audits. If a genuine API use case exists, open a scoped exception.

### Scenario H — NetworkPolicy Blocks API Yet Token Remains in Pod

A namespace enforces deny egress, yet Pods hold mounted bearer tokens via default SA auto-mount.

**Analysis:** NetworkPolicy does not delete tokens; CNI/host/API endpoints may have bypass paths, and exfiltrated tokens can be used from outside.

**Fix:** Disable automount when unneeded, minimize RBAC, verify network reachability/policy enforcement, and eliminate token exposure.

### Scenario I — Manual Token Projection Bypasses the "`false`" Rule

A Pod template sets `automountServiceAccountToken: false`, yet a webhook adds a projected volume with `serviceAccountToken.audience` for external identity.

**Analysis:** The default auto-mount is gone, yet **another token** sits inside the container. Scanners checking only the boolean miss this credential exposure.

**Fix:** Inspect actual Pod `volumes.projected.sources`/`volumeMounts`, audience/trust conditions, every container receiving the mount, and policy exceptions.

### Scenario J — Azure/AWS/GKE Identity Behavior Differs from Expectations

A team disables automount on Pods assuming all cloud credentials are blocked; the app still calls cloud APIs because the provider credential mechanism remains active.

**Analysis:** Cloud workload identity uses diverse delivery paths such as injected projected tokens or metadata servers, distinct from default Kubernetes API mounts.

**Fix:** Review provider version, SA↔cloud mapping, IAM, token audience, annotations, node metadata, and actual Pod mounts. To block cloud access, adjust cloud IAM/trust/metadata policies.

### Scenario K — CI Logs Token to Verify It Exists

A script runs `kubectl exec ... cat /var/run/secrets/kubernetes.io/serviceaccount/token` and posts the raw token into CI logs.

**Analysis:** The verification check itself caused a bearer credential leak.

**Fix:** Handle as an incident, check token lifetime, revoke/narrow rights as needed, audit logs, and switch to reading Pod metadata and linters. Never paste tokens into tickets.

### Scenario L — One Broad SA Shared Across an Entire Namespace

Five microservices share ServiceAccount `backend`, which is bound to `get/list secrets` because one admin service needed it. Three services disable auto-mount while two leave it enabled.

**Analysis:** Disabling mounts shrinks exposure in three services but **does not remove** broad rights from the SA; the other two services and projected token paths remain vulnerable.

**Fix:** Separate SAs per workload, grant permissions only to the controller genuinely needing them, audit RoleBindings/ClusterRoleBindings, and enforce separate auto-mount policies for no-API services.

### Scenario M — Kubernetes API Audit Still Logs SA After Disabling Mount

After a no-token rollout, audits show requests from `system:serviceaccount:app-team:web`.

**Hypotheses:** Older Pods are still running; an explicit projected volume exists; a webhook injects tokens; another Job uses the same SA; or another credential remains unrevoked.

**Fix:** Correlate timestamps, Pod revisions, source IP, actor, mount metadata, TokenRequest events, and RBAC. Audit identity alone does not reveal the **exact Pod** without correlation data.

### Scenario N — Cluster-Wide Policy Enforcement Causes Controller Outage

A new ValidatingAdmissionPolicy/Kyverno/Gatekeeper rule requires every Pod to set `automountServiceAccountToken: false`. It blocks controllers/operators needing the Kubernetes API with no exception path.

**Analysis:** Policy scope failed to classify workloads; security was applied as a global boolean.

**Fix:** Build a narrow inventory/allowlist for API consumers with RBAC reviews and token mechanisms; roll out `audit/warn` → `enforce` as appropriate. Test cluster addons/platform components in staging; require owners, evidence, and expiries on exceptions.

## 17. Fifteen Exercises and Critical-Thinking Questions

### Exercise 1 — Reading the Precedence Matrix

A ServiceAccount sets `automountServiceAccountToken: false`; the Pod specifies `true`. Describe the effective behavior, risk, and how a policy gate handles it. Explain why "protecting via SA `false`" is insufficient.

### Exercise 2 — Identifying Paths for Three Workload Kinds

Write the YAML path to the automount field for:

- Deployment.
- Job.
- CronJob.

Distinguish the ServiceAccount resource path from the Pod template path. State the common mistake of placing the field under `metadata`.

### Exercise 3 — Separating Kubernetes Identity from Linux User

A Pod sets `runAsNonRoot: true` and `runAsUser: 65532` while omitting the automount field. Explain whether an automatic token is mounted and why Linux UID does not control credential injection.

### Exercise 4 — No-API HTTP Service

Design a ServiceAccount and Deployment for a web server not calling the Kubernetes API, with 2 replicas, default token automount `false` on both SA/Pod, non-root user, dropped capabilities, `RuntimeDefault` seccomp, and resource budgets. Note limitations of read-only rootfs and image compatibility.

### Exercise 5 — Controller Needing to Watch ConfigMaps

Create a Role/RoleBinding granting only `get/list/watch` ConfigMaps in the lab namespace and a dedicated ServiceAccount. Choose the token mechanism, audience/TTL, and verify the Role does not grant `list/watch secrets`. Describe how to narrow further with namespace or `resourceNames` where API behavior permits.

### Exercise 6 — Analyzing a Pod with an Explicit Projected Token

A Pod sets `automountServiceAccountToken: false` yet has `volumes[].projected.sources[].serviceAccountToken`. Explain the difference between default API tokens and explicit tokens, who sees the mount, and why linters checking only the boolean are inadequate.

### Exercise 7 — CI Helm Values Fail to Render Field

Helm values set `serviceAccount.automountServiceAccountToken: false`, yet the rendered Pod template omits `automount` and the SA also lacks the field because the chart ignores it. Propose how to test rendered manifests, effective SA, admission behavior, and negative tests.

### Exercise 8 — ImagePullBackOff After Changing SA

An application moves from the `default` SA to a dedicated SA and loses `imagePullSecrets`. Analyze why image pulling fails while the default API token is unrelated. Outline how to inspect Secret namespace/registry scope and node credential providers.

### Exercise 9 — Inspecting Without Exposing Tokens

Propose `kubectl get ... -o jsonpath` commands reading SA name, automount boolean, volume names/types, and mount paths without printing tokens. Explain what **blank output** means when the Pod field is unset.

### Exercise 10 — Cloud Identity Federation

A Pod uses AWS/Azure/GKE workload identity with `automountServiceAccountToken: false`, yet the SDK still gets cloud credentials. List the identity paths to inspect and distinguish Kubernetes API audience from external identity token audience.

### Exercise 11 — Sidecars and Admission Webhooks

A web app does not use the Kubernetes API, yet a service-mesh/monitoring sidecar is injected. Write a checklist inspecting actual Pod `volumeMounts` for all containers, webhook injection, RBAC, audiences, and failure tests when the sidecar restarts.

### Exercise 12 — Configuring the `default` SA in a Namespace

You want to set the `default` SA to `automount: false` namespace-wide. Write an inventory plan, controller exceptions, rollout, audit, and rollback plan. Why does Pod explicit `true` still need admission validation?

### Exercise 13 — Python Lab

Run `automount_review_lab.py` against fixtures or evaluate manually:

1. Record the 3 `AUTO_ON` cases and 4 `AUTO_OFF` cases.
2. Explain Case G `EXPLICIT_TOKEN_REVIEW`.
3. Why must Case I `UNKNOWN_SA` not return `PASS`?
4. Modify one case and update assertions for expected behavior.
5. List information sources the script **does not inspect** in a real cluster.

### Exercise 14 — Token Compromise Tabletop

Audit logs indicate a web app's SA with no Kubernetes API business use executed `list secrets`. Write a runbook: identify SA/RoleBindings/Pod revision, source IP, mounted tokens, containment, evidence, application patch, and rollout disabling auto-mount. Create no real tokens and perform no destructive actions.

### Exercise 15 — Writing a Security Approval Report

A namespace contains 20 Pods: 12 web/API, 3 Jobs, 2 controllers, 2 monitoring agents, and 1 workload identity federation client. Do the following:

- Classify Pods by API need and identity path.
- Recommend where to set `automount: false` on Pods/SAs.
- Specify exceptions and minimal RBAC for controllers.
- Assess projected token volumes and cloud federation.
- Describe Helm/admission/CI gates.
- List metadata readbacks and smoke tests required for submission.
- Design alerts when an SA shows unexpected API usage.
- Conclude `PASS/NEEDS_REVIEW/BLOCK` per group and rollback conditions.

**Criteria:** Never claim "token-free" solely from `automount: false`; inspect actual Pod mounts/identity integrations and RBAC.

## 18. Operational and Pre-Deployment Approval Checklist

Apply this checklist to **each workload**, every container in the Pod, its ServiceAccount, and the actual manifest revision. Mark `N/A` only with justification; `UNKNOWN` must remain `NEEDS_REVIEW`, never flipped to PASS.

### 18.1. Determining Kubernetes API Need

- [ ] Workload owner and namespace are documented.
- [ ] Confirmed whether application code calls the Kubernetes API.
- [ ] Entrypoints/startup/migration scripts do not silently run `kubectl`.
- [ ] Kubernetes SDK dependencies, error paths, and leader election reviewed.
- [ ] All init containers, sidecars, agents, and injected containers reviewed.
- [ ] Vault, cloud workload identity, SPIFFE/service mesh, or metadata-server dependencies reviewed.
- [ ] Evidence exists for genuinely needed API operations: verb/resource/namespace/audience.
- [ ] Workload is classified as `NO_API`, `API_CLIENT`, `EXTERNAL_FEDERATION`, or `UNKNOWN`.
- [ ] For `UNKNOWN`, an owner is assigned to investigate; tokens are not granted "just in case."

### 18.2. ServiceAccount and Pod Template

- [ ] Workload uses a dedicated ServiceAccount when identity isolation per app/team is required.
- [ ] SA-level `automountServiceAccountToken: false` is used as a baseline default where appropriate.
- [ ] Pod templates of `NO_API` workloads explicitly set `automountServiceAccountToken: false`.
- [ ] No Pod explicitly sets `true` to unintentionally override SA `false`.
- [ ] Standalone Pods use `spec.automountServiceAccountToken` at the right level.
- [ ] Deployments/StatefulSets/DaemonSets use `spec.template.spec.automountServiceAccountToken`.
- [ ] Jobs use `spec.template.spec.automountServiceAccountToken`.
- [ ] CronJobs use `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`.
- [ ] No string `"false"` used instead of boolean or misplaced outside schema.
- [ ] If using `default` SA, namespace permissions/auto-mount and override policies are reviewed.

### 18.3. Actual Token Exposure

- [ ] Pod flags read back post-admission, not solely from source YAML.
- [ ] ServiceAccount flags read back in the same namespace, not inferred from SA name.
- [ ] Pod volumes inspected by projected sources, not solely by `kube-api-access` name.
- [ ] `volumeMounts` of all containers/init containers/sidecars reviewed.
- [ ] No unapproved explicit ServiceAccount token projections exist.
- [ ] No webhook injects tokens outside reviewed identity paths.
- [ ] No token copies exist in environment variables, ConfigMaps, images, logs, or artifacts.
- [ ] Evidence **contains no raw tokens**, Secret data, kubeconfigs, or Authorization headers.
- [ ] Old Pods and new Pods post-rollout are distinguished by owner/revision.

### 18.4. RBAC/Authorization

- [ ] ServiceAccount holds no redundant RoleBindings/ClusterRoleBindings.
- [ ] No `cluster-admin`/admin roles bound to ordinary application SAs.
- [ ] `get/list/watch secrets` strictly restricted to need.
- [ ] `create pods`, `pods/exec`, `impersonate`, rolebinding updates, and escalation rights reviewed.
- [ ] API clients hold namespaced Roles/RoleBindings limited to required verbs/resources.
- [ ] Allow/deny tests or `kubectl auth can-i` via authorized impersonation performed.
- [ ] Disabling auto-mount is not used as an excuse to skip RBAC cleanup.
- [ ] Permissions to create Pods using high-privilege SAs are controlled in multi-tenant clusters.

### 18.5. External Workload Identity

- [ ] Identity provider/integration has an owner, version, and configuration docs.
- [ ] Clear whether default K8s API token is needed or only custom projected tokens/cloud metadata.
- [ ] Audience, issuer, subject, expiry, and trust conditions verified.
- [ ] Token projections mount only into required containers and include refresh mechanisms.
- [ ] Cloud/Vault IAM permissions are no broader than the actual use case.
- [ ] `automount: false` is not misunderstood as disabling all cloud identities.
- [ ] `imagePullSecrets`/node registry credentials are managed separately from API tokens.
- [ ] KMS/Vault/cloud federation token reuse and leakage scenarios are threat-modeled.

### 18.6. CI/CD and Admission Enforcement

- [ ] Linter validates schema and exact field nesting per workload kind.
- [ ] Actual Helm values are rendered and checked against manifests.
- [ ] Kustomize/production overlays do not re-enable auto-mount without approval.
- [ ] CI policy distinguishes no-API workloads from API-needing controllers.
- [ ] Admission policy blocks explicit `true` on no-API workloads outside exceptions.
- [ ] Policy inspects manual projected ServiceAccount token volumes.
- [ ] Debug/maintenance sidecars and webhook injections are covered.
- [ ] Exceptions record owner, reason, RBAC, audience, expiry, and approver.
- [ ] Policy/suppression logic itself is protected by independent review.
- [ ] Negative tests for SA `false` + Pod `true`, `auto: false` + explicit token, and missing fields pass expectations.

### 18.7. Runtime, Logging, and Incidents

- [ ] App stays healthy post-change; smoke tests cover cold start/restart and error paths.
- [ ] Sidecars, CronJobs, and recovery Jobs are tested across schedules/scenarios.
- [ ] Host/runtime hardening: non-root, dropped caps, seccomp/LSM, and secret hygiene.
- [ ] NetworkPolicy/egress reviewed without replacing auto-mount policy.
- [ ] API audit detects unexpected API usage by SAs.
- [ ] Token values never appear in logs, debug output, or user-facing responses.
- [ ] Compromise runbook covers identity scope, RBAC, cloud federation, audits, and token lifecycle.
- [ ] Rollback plan documents security impact rather than silently re-enabling auto-mount.
- [ ] Post-deploy drift detection monitors live Pods and identity grants.

### 18.8. Release Decision Table

| Conclusion | Conditions | Action |
|---|---|---|
| **BLOCK** | No-API workload has unneeded token mount / Pod explicit `true` violates policy / unaddressed token leak | Do not deploy; fix manifest/incident first |
| **NEEDS_REVIEW** | Unknown sidecar/API dependency, unknown SA, unexplained projected token/audience | Assign owner, gather evidence, test in staging |
| **CONDITIONAL_APPROVAL** | API client/federation exception with narrow RBAC/audience, owner, and expiry | Review periodically and monitor |
| **PASS_CONFIG** | Source/rendered manifests accurate and static policy passes | Proceed to post-admission checks |
| **PASS_ADMISSION** | Actual Pod token volumes/mounts match intent | Proceed to smoke tests |
| **PASS_OPERATIONAL** | App/sidecars/identity integrations function properly; audit/RBAC/rollback pass | Approve deployment under change control |

Specifically, `PASS_CONFIG` **is insufficient** to conclude a Pod lacks tokens post-mutation; nor does `PASS_ADMISSION` prove the workload holds no credentials in its image, env, or external metadata provider.

## 19. Frequently Asked Questions

**1. Are a ServiceAccount and a ServiceAccount token the same thing?**

No. A ServiceAccount is a Kubernetes identity; a token is a credential used to prove that identity. A workload still references an SA even when it does not auto-mount a token.

**2. Why is disabling auto-mount beneficial for apps not calling the Kubernetes API?**

It removes an unnecessary bearer credential from container filesystems. If the app is compromised, the attacker loses an immediate credential for calling the Kubernetes API.

**3. Is it mandatory to set `automountServiceAccountToken: false` on both Pod and SA?**

Not syntactically required, yet setting both clarifies intent and provides defense in depth. The Pod field still takes precedence over the SA; admission policies guard against overrides.

**4. What happens if ServiceAccount is `false` while Pod is `true`?**

Pod explicit `true` wins. That is why a namespace with `default` SA set to `false` can still spawn Pods with auto-mounted tokens if policy permits.

**5. Does an omitted Pod field mean `false`?**

No. The Pod may inherit the SA setting, or fall back to automatic mounting if the SA also omits it. Never infer `false` from blank JSONPath output.

**6. Does a running Pod lose its token if its ServiceAccount changes from `true` to `false`?**

No. Admission/defaulting runs when the Pod is created. You must update the Pod template and perform a controlled rollout/recreation of new Pods; old tokens keep their own lifecycle.

**7. Does disabling auto-mount delete the ServiceAccount's RBAC permissions?**

No. Roles/RoleBindings remain; if an SA token is obtained via another mechanism, those permissions still apply.

**8. Does disabling token mount block a Pod from reaching the Kubernetes API over the network?**

No. It is not a firewall or NetworkPolicy. Pods can still reach the network endpoint if routing permits, though operations requiring auth will need valid authentication.

**9. Can a Pod still use an explicit projected token when `automount` is `false`?**

Yes. `automount: false` stops only Kubernetes default automatic mounting; it does not automatically ban declared or injected `serviceAccountToken` projections.

**10. Where is the token automatically mounted?**

Usually at `/var/run/secrets/kubernetes.io/serviceaccount` with files such as `token`, `ca.crt`, and `namespace`. Paths and volume behavior can vary with admission/integrations.

**11. Should `kubectl exec ... cat token` be used for testing?**

No. It exposes the bearer token in terminals/logs/history. Inspect volume metadata, mount paths, and client behavior without reading the raw token.

**12. Why are modern tokens safer than legacy long-lived tokens yet still worth disabling when unused?**

Bound projected tokens have expiries and bindings that limit abuse windows, yet can still be stolen and used while valid. Unneeded credentials should be eliminated.

**13. Can a container without a shell leak its token?**

Yes. RCE or arbitrary file read/path traversal can read files even in distroless images lacking a shell. Never equate "no bash" with token protection.

**14. With `readOnlyRootFilesystem: true`, is a mounted token safe?**

Insufficient. Default tokens are mounted read-only anyway, and processes can still read their contents. Read-only restricts writes, not credential reads.

**15. Does `runAsNonRoot` eliminate auto-mounted tokens?**

No. Process UID and Kubernetes credential injection are independent controls.

**16. Does disabling the API token break private image pulls?**

Application API token auto-mount is not the registry pull mechanism. `imagePullSecrets` or kubelet/node credential providers handle registry authentication. Changing the ServiceAccount itself can alter `imagePullSecrets`, which must be checked separately.

**17. What if an app genuinely needs the Kubernetes API?**

Design a dedicated SA, minimal RBAC, short-lived/bound/audience-scoped tokens, and auditing. Use auto-mount or justified explicit projected tokens; never grant `cluster-admin`.

**18. How does `403 Forbidden` differ from `401 Unauthorized`?**

401 usually relates to authentication/tokens, while 403 usually indicates authenticated identity lacking authorization. Inspect logs/audits since proxies can alter response behavior.

**19. Can Pod Security Admission enforce `automount: false`?**

Pod Security Standards govern many runtime privileges, but do not inherently mandate disabling auto-mount. Dedicated policies such as ValidatingAdmissionPolicy/Kyverno/Gatekeeper or template/SA governance are needed.

**20. Does disabling auto-mount block AWS IRSA, Azure Workload Identity, or GKE Workload Identity?**

No single answer applies to all. They rely on distinct projected tokens, webhooks, and metadata servers. Some integrations continue working while others require specific mount/identity paths; consult docs and verify post-admission Pods by version.

**21. Can a sidecar receive a token even if the main app does not need one?**

Yes, depending on Pod spec/admission. Inspect token volumes and mount paths for **every container**, including init containers and sidecars, not just the primary app.

**22. If no token appears at the default path, are there definitely no tokens?**

No. Tokens may be mounted at custom paths, copied into env/volumes, injected by webhooks, or supplemented by other cloud credentials. Inspect projected sources, mounts, and identity integrations.

**23. How should the `default` ServiceAccount be configured?**

In namespaces not needing the API, setting `automount: false` as a baseline while assigning dedicated SAs to workloads is good practice. Before altering production `default` SAs, inventory dependencies and plan the rollout.

**24. If a token leaked before disabling mounts, is updating YAML enough?**

No. Run incident response: audit usage, revoke/constrain identity per token type/issuer, review data access, and fix the leak vector; account for older Pods and leaked copies.

**25. Does Pod field `false` mean Kubernetes API authorization always returns deny?**

No. The SA still has RBAC, tokens may be obtained via TokenRequest/manual projections or other credentials, and network access to the API may remain open.

**26. Is setting `automount: true` on a controller a vulnerability?**

Not necessarily; controllers legitimately call the API and need valid tokens. Review for dedicated identity, minimal RBAC, short-lived/bound tokens, container exposure, and auditing.

**27. Why inspect both Helm values and rendered manifests?**

Because a chart might ignore the key placed in values, or a production overlay might override it. Kubernetes enforces only what appears in the rendered manifest submitted to the API.

**28. Does `kubectl auth can-i` prove a Pod currently holds a token?**

No. It queries a subject's permissions via the API without inspecting container credential exposure. Separate Pod mount metadata inspection is required.

**29. What is the best way to test post-change without exposing credentials?**

Use field-targeted JSONPath, inspect projected volume sources/mounts, run smoke tests, and check API audits. Never read raw token files or dump Secrets.

**30. Why is setting only SA `false` insufficient cluster-wide?**

Pod `true` can override, workloads may use other SAs, and manual projections or webhook injections can still occur. CI/admission enforcement and runtime verification are needed.

**31. Can `automount: false` be applied blindly to every Job?**

Do not decide solely by workload kind. Some Jobs run `kubectl` or control the Kubernetes API. Classify by actual use case and dependencies.

**32. What belongs in a security review report?**

Pod/SA fields, namespace, workload class, actual post-admission token mounts, projected tokens/exceptions, RBAC, federation dependencies, smoke-test results, audit evidence, approver, and expiry. Never token values.

## 20. Official References and Further Reading

The following references serve as starting points to verify semantics by Kubernetes version and cluster distribution. Plugins, webhooks, and cloud identity integrations vary across versions; never copy placeholder-digest manifests or policy pseudocode into production.

### 20.1. Kubernetes ServiceAccounts and Token Lifecycle

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities, token credentials, and security implications.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `automountServiceAccountToken` on ServiceAccounts and Pods, precedence rules.
- [Kubernetes — Bound Service Account Token Volume](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): TokenRequest, projected tokens, lifecycle, and legacy token management.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): `serviceAccountToken` projection, audience/expiration/paths.
- [Kubernetes — ServiceAccount TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/): token issuance and related fields.
- [Kubernetes — API Access Control](https://kubernetes.io/docs/concepts/security/controlling-access/): authentication, authorization, and admission.

### 20.2. RBAC, Admission, and Pod Security

- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding/ClusterRole, service-account subjects, and least privilege.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): service-account admission/defaulting and webhooks.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): mutating/validating webhooks and dry-run concerns.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL-based validation by version.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): runtime privilege controls and scope limits.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, read-only rootfs, seccomp.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policies/events, log privacy, and correlation.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network segmentation and CNI dependencies.

### 20.3. Image Pull and Workload Controllers

- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): `imagePullSecrets` and registry auth.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image pulls, policies, and credential behavior.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Pod templates/rollouts.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): update strategies and stateful Pods.
- [Kubernetes — DaemonSets](https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/): node agents.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): batch workloads.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): scheduled Pod templates.

### 20.4. Provider Workload Identity and Secrets Integrations

- [Amazon EKS — IAM roles for service accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html): IAM trust, web identity tokens, and Pod SDK integration.
- [Azure Workload Identity](https://azure.github.io/azure-workload-identity/docs/): federated identity, webhooks, and projected token mechanisms.
- [GKE — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity): KSA/Google IAM/metadata server models.
- [HashiCorp Vault — Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes): token audience/TokenReview/access.
- [SPIFFE/SPIRE documentation](https://spiffe.io/docs/latest/): workload identities and attestation.
- [Helm — Template Guide](https://helm.sh/docs/chart_template_guide/): how values render into Kubernetes manifests.
- [Kustomize — Kubernetes Declarative Management](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): overlays and patches.
- [Kyverno](https://kyverno.io/docs/): policy-as-code/admission.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): constraint templates/admission validation.

### 20.5. Supporting Standards and Guides

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container, host, and runtime security boundaries.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): service-account/RBAC/Pod security review.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): token/credential lifecycle and incidents.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): control-plane/worker/RBAC configuration review.

### 20.6. Glossary Summary

| Term | Meaning in this lesson |
|---|---|
| `ServiceAccount` | Kubernetes identity for a workload inside a namespace |
| `serviceAccountName` | Pod reference to a ServiceAccount |
| `automountServiceAccountToken` | Controls **automatic** default admission token mounting |
| Projected token | Credential delivered via projected volume/TokenRequest with audience/TTL per support |
| Bound token | Token bound to object/lifetime under current Kubernetes mechanisms |
| `kube-api-access-...` | Common auto-generated volume prefix, **not** the sole indicator of a token |
| RBAC | Authorization: which verbs/resources/namespaces an identity is permitted |
| Audience | The service/relying party a token is intended for |
| Workload identity federation | Exchanging Kubernetes/workload identity for external service credentials |
| `imagePullSecrets` | Credentials for kubelet/container runtime to pull private images, distinct from API token mounts |
| Admission | Mutating/validating steps on a Pod prior to persistence |
| Policy-as-code | Versioned security rules executed automatically |
| Drift | Running configuration/Pods diverging from approved source/baseline |

## Summary

**Disabling automatic ServiceAccount token mounting when a workload does not need the Kubernetes API is an effective, easily verifiable attack-surface reduction control.** Set `automountServiceAccountToken: false` on the Pod template; configure the corresponding ServiceAccount to `false` as a baseline where appropriate; remember **Pod takes precedence over ServiceAccount**, and Pods created before updating an SA do not automatically lose their mounts.

However, **`automount: false` does not mean a workload lacks identities or credentials**. RBAC still exists, manual projected tokens can still be mounted, webhooks/cloud federation can provision credentials through other channels, and kubelet `imagePullSecrets` are not application API tokens. Therefore, classify API needs for every app and sidecar, design minimal ServiceAccounts/RBAC, inspect Pod volumes and mounts **post-admission**, run smoke tests, and monitor API audits.

A reliable DevSecOps workflow combines **workload classification → explicit SA/Pod intent → rendered manifest checks → admission policies → staging verification → rollout with rollback → auditing and incident response**. Never print a token to prove it exists; never grant `cluster-admin` to fix a 403; and never declare a workload "token-free" without inspecting default mounts, explicit token projections, and external identity integrations.
