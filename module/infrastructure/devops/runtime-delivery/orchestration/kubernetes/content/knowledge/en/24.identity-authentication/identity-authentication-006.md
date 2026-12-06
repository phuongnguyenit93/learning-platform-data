# Controlling Automatic Token Mounting When Pods Do Not Need API Access

Not every application running in Kubernetes needs to call the **Kubernetes API server** itself. An HTTP server only serving requests via a Service, a worker reading messages from a queue, or a Job processing files in a PVC usually only needs networking, configuration, and business data. However, Pods are normally assigned a **ServiceAccount**, and without restrictive configuration, Kubernetes can **automatically mount the ServiceAccount's credentials** into containers.

This token is a **credential usable to prove workload identity to the Kubernetes API**; it is not a harmless config file. If the application suffers an arbitrary file read vulnerability, remote code execution, or an untrusted library, an auto-mounted credential becomes a target for theft. Even though modern tokens typically carry an expiration, audience, and Pod binding, **eliminating unnecessary credential issuance remains a vital defense layer**.

Kubernetes lets you control the default behavior with `automountServiceAccountToken: false` on a **ServiceAccount** or **Pod**. This aligns with the **least privilege** principle: an application that does not need to call the Kubernetes API should not automatically receive a token to call that API.

This lesson belongs to the **Identity and Authentication** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Within this module, learners master orchestration across Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, and practice deploying, updating, monitoring, and troubleshooting workloads according to **desired state and safe operations**. This lesson focuses on **deciding when a token is unnecessary, configuring the right layer, and verifying zero credential leakage**.

**After this lesson, you will be able to:**

- Distinguish **ServiceAccount**, **ServiceAccount token**, **authentication**, **authorization/RBAC**, and node/kubelet permissions.
- Explain why a Pod not calling the API can still receive a mounted token under default settings.
- Configure `automountServiceAccountToken: false` on Pods, Deployments, StatefulSets, Jobs, CronJobs, or ServiceAccounts; know that **Pod-level config takes precedence** when both are declared.
- Recognize projected ServiceAccount tokens, common mount paths, and helper files like namespace/CA **without viewing or copying the token**.
- Understand short-lived tokens issued via **TokenRequest**, carrying audience, expiration, and kubelet renewal; distinguish them from legacy Secret-based tokens.
- Identify which features **continue working** when automount is disabled, and which integrations/API clients/identity features **may be affected**.
- Practice three scenarios in a lab namespace: **Pod explicitly disabling**, **Pod inheriting from a disabled ServiceAccount**, and **Pod explicitly enabling to illustrate precedence**.
- Design guardrails via RBAC, admission, GitOps, and NetworkPolicy; troubleshoot missing-credential errors without granting broad permissions recklessly.

## 1. What Identity Is a ServiceAccount?

A **ServiceAccount** is a namespaced Kubernetes resource used to assign an identity to processes/workloads interacting with the Kubernetes API. A Pod can reference only a **ServiceAccount within the same namespace** via `spec.serviceAccountName`. If omitted, Pods normally use the namespace's `default` ServiceAccount.

Pod example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-demo
  namespace: shop
spec:
  serviceAccountName: web-runtime
  containers:
    - name: web
      image: nginx:stable-alpine
```

Here `web-runtime` is a **ServiceAccount name**, not a human Kubernetes user logging in via `kubectl`. The Pod must be created in the namespace containing the matching ServiceAccount; a ServiceAccount in `shop` differs from an identically named ServiceAccount in `billing`.

### 1.1. Three Concepts Often Confused

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Identity** | Who is sending the request? | `system:serviceaccount:shop:web-runtime` |
| **Authentication** | Does the API server trust the credential proving this identity? | Verifying the bearer token sent to the API |
| **Authorization** | Is the authenticated identity permitted to do this action? | RBAC permitting `get configmaps` in namespace `shop` |

Creating a ServiceAccount **does not automatically grant `cluster-admin`**. Actual permissions depend on Roles/ClusterRoles, bindings, and cluster authorization/admission mechanisms. Yet even a **low-privilege token** remains a credential worth protecting: it can call the API within its current permissions and can be abused later if the ServiceAccount's permissions are ever expanded.

### 1.2. Flow of a Pod Using a Token to Call the Kubernetes API

```mermaid
flowchart LR
    P["Pod / API client"] -->|"Bearer token"| A["Kubernetes API server"]
    A --> AUTHN["Authentication: valid token?"]
    AUTHN --> AUTHZ["Authorization: RBAC / authorizer"]
    AUTHZ --> ADMIT["Admission (when applicable)"]
    ADMIT --> OBJ["Read or modify API resource"]
    SA["ServiceAccount in namespace"] -. "Token's identity" .-> AUTHN
    K["Kubelet / TokenRequest"] -. "Issues and refreshes projected token" .-> P
```

**Not every request goes through admission identically.** This diagram illustrates the general logic: the API server authenticates identity, evaluates permissions, and applies relevant admission checks before handling the request. The key point is that **a token is strictly an authentication artifact**, not an authorization policy replacing RBAC.

### 1.3. Pods Do Not Need a Token to Exist in the Cluster

When a Pod is scheduled and run, kubelet communicates with the API server using **the node/kubelet's own identity and credentials**—the application process does not need its own ServiceAccount token for that. Controllers managing Deployments, ReplicaSets, Jobs, or StatefulSets likewise use the **controller's own permissions**, requiring no token inside the application.

Therefore, **disabling automatic token mounting does not stop kubelet from creating/running Pods**, does not block Service routing to Pods, does not halt Kubernetes reconciliation, and does not disable DNS discovery.

## 2. Why Does Kubernetes Auto-Mount Tokens by Default?

Kubernetes runs many workloads that **genuinely need to call the API**, such as:

- Controllers/operators reading and updating Kubernetes objects.
- Apps performing leader election via `Lease` objects in the Kubernetes API.
- Jobs updating `ConfigMaps`, `Job` status, or custom resources by design.
- Agents collecting topology/Pod metadata via the Kubernetes API instead of Downward API alone.
- In-cluster libraries auto-discovering the API endpoint and reading tokens from the standard path.

To support these applications, Kubernetes can automatically supply credentials to Pods when allowed by ServiceAccount/Pod configuration.

### 2.1. Common Mount Path

On many clusters, the token appears at:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
```

The same directory often contains:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
├── token        # ServiceAccount bearer token
├── ca.crt       # CA bundle to verify the API server, if configured
└── namespace    # Pod's namespace
```

**This is the common automount path**, not a guarantee that every cluster, mutating webhook, or application uses this exact mount. An app may mount a token manually at another path. When verifying, inspect the **post-admission Pod spec**, not just one file path before declaring "the Pod has no credentials."

### 2.2. Modern Tokens Usually Live in a Projected Volume

Pods with automount enabled usually receive from admission/kubelet a `projected` volume containing a `serviceAccountToken` source and helper data.

**Illustrative example of a volume Kubernetes might generate**—do not apply manually as an administrative manifest:

```yaml
volumes:
  - name: kube-api-access-example
    projected:
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
        - configMap:
            name: kube-root-ca.crt
            items:
              - key: ca.crt
                path: ca.crt
        - downwardAPI:
            items:
              - path: namespace
                fieldRef:
                  fieldPath: metadata.namespace
```

Volume names, audiences, lifetimes, CA sources, and projection details **can vary by configuration/version**. The core takeaway: the token is a **file-based credential mounted into the container**, not just a metadata field on the Pod.

### 2.3. TokenRequest Mechanism and Time-Bound Tokens

With modern projected ServiceAccount tokens:

1. Kubelet requests a matching token for the ServiceAccount/Pod via the **TokenRequest** mechanism.
2. The token carries identity, expiration, and an **audience** for its intended recipient.
3. Kubelet handles **token renewal** prior to expiration per supported mechanisms.
4. Apps/API clients read the token to send requests; when rotated, clients need logic to **re-read or reload credentials**.
5. When the Pod/ServiceAccount is deleted or the token expires, authentication validity is affected per token validation rules and object state.

Never interpret a short-lived token as "safe to expose externally": an unexpired token **can still be abused** within its audience and granted permissions.

### 2.4. Legacy Secret-Based Tokens Differ from Projected Tokens

Older Kubernetes clusters used to automatically generate **long-lived ServiceAccount token Secrets**. Modern Kubernetes versions **no longer auto-create a long-lived token Secret for every ServiceAccount by default**; projected tokens are preferred for Pods.

When auditing:

- Never deduce "no Secret token" means the Pod **has no token**: a projected token may still exist.
- Never assume all tokens are short-lived if the organization still creates Secret-based tokens manually or has legacy integrations.
- Never create a long-lived Secret token just to work around an app failing to read automatic tokens.
- Never run `kubectl get secrets -o yaml` and share output in tickets, as it may expose credentials.

## 3. `automountServiceAccountToken` on Pods and ServiceAccounts

`automountServiceAccountToken` can be set in **two places**.

### 3.1. On the ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api-runtime
  namespace: shop
automountServiceAccountToken: false
```

This prevents Pods using ServiceAccount `no-api-runtime` from **automatically receiving a token**, unless a Pod explicitly overrides it.

It works well when multiple workloads in a namespace share a ServiceAccount and **do not need to call the Kubernetes API**. However, for strong isolation, prefer creating **dedicated ServiceAccounts per application or group of apps sharing identical permission needs**, rather than pooling every workload into one broad shared identity.

### 3.2. On the Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: shop
spec:
  serviceAccountName: no-api-runtime
  automountServiceAccountToken: false
  containers:
    - name: app
      image: nginx:stable-alpine
```

The field on **Pod spec** applies directly to that Pod. On a Deployment, the equivalent field lives inside `spec.template.spec`, **not** directly at `Deployment.spec`.

### 3.3. Precedence Rule: Pod Overrides ServiceAccount

| Pod `automountServiceAccountToken` | ServiceAccount `automountServiceAccountToken` | Expected Automount Result |
| --- | --- | --- |
| `false` | `true` | **Not auto-mounted** |
| `false` | `false` | **Not auto-mounted** |
| `false` | Omitted | **Not auto-mounted** |
| `true` | `false` | **Auto-mounted**, due to Pod override |
| `true` | `true` | **Auto-mounted** |
| `true` | Omitted | **Auto-mounted** |
| Omitted | `false` | **Not auto-mounted** |
| Omitted | `true` | **Auto-mounted** |
| Omitted | Omitted | **Usually auto-mounted by default** |

This is the **standard configuration precedence**. Custom organizational admission policies or mutating webhooks can add/restrict other mounts, so always check the **post-admission Pod** state.

**Most common pitfall:** setting `automountServiceAccountToken: false` on a ServiceAccount **does not lock out** a Pod that sets `automountServiceAccountToken: true`. If organizational policy forbids mounting tokens on non-API workloads, combine **Pod template reviews, admission policies, Pod creation RBAC, and ServiceAccount modification RBAC**.

### 3.4. When `serviceAccountName` Is Omitted

Example:

```yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sleep", "3600"]
```

The Pod still receives the namespace's **`default` ServiceAccount** as its declared/defaulted identity, yet **does not auto-mount a token** thanks to the Pod-level field.

This does not make the Pod "have no ServiceAccount" or "have no Kubernetes identity." It only stops **automatically placing API credentials onto the workload's filesystem**.

## 4. When Does an Application Not Need a Token?

Survey the **actual behavior of every container** in the Pod, not just the main application container.

### 4.1. Workloads That Usually Do Not Need the Kubernetes API

| Workload Type | How It Operates | Needs Pod ServiceAccount Token? |
| --- | --- | --- |
| Stateless HTTP API | Receives traffic via Service/Ingress/Gateway; calls DB/queue via DNS | **Usually no** |
| Web frontend | Serves pages/files; calls backends over HTTP | **Usually no** |
| Queue consumer | Reads messages from Kafka/RabbitMQ/cloud queues using separate credentials | **Usually no** |
| Batch processor | Reads PVC/object storage, processes, writes outputs | **Usually no** |
| Report-sending CronJob | Scheduled by controller; calls mail/business APIs | **Usually no** |
| Database application | Runs storage engine, serves SQL/TCP | **Usually no** unless controlling the Kubernetes API |
| Log/metrics sidecar | Reads logs/metrics via filesystem/local HTTP | **Depends**: some agents need API discovery |
| Controller/operator | Watches/creates/patches Kubernetes resources | **Usually yes**, requiring dedicated SA + minimal RBAC |
| Lease leader election | Calls API to create/update `Lease` | **Needs suitable API authentication** |
| App using InClusterConfig/client-go | Library reads API endpoint/token/CA | **Needs token or alternative auth mechanism** |

**Never set `false` merely because the image is NGINX/Python/Java.** Injected sidecars, auto-discovery agents, or application libraries may call the API behind the scenes. Inventory runtime behavior, startup scripts, sidecars, and dependencies across the entire Pod.

### 4.2. What Continues Working When Automount Is Disabled

- The Pod gets scheduled onto a node and kubelet starts containers.
- Deployment, ReplicaSet, StatefulSet, Job, and CronJob controllers still manage Pods using the controllers' own permissions.
- Pods still resolve Service DNS and reach backends if **NetworkPolicy/CNI** allows.
- Readiness/liveness/startup probes still run via kubelet.
- Containers still read **explicitly declared ConfigMap/Secret/projected volumes** per cluster policy.
- Pods still use PVCs, `emptyDir`, and other volumes normally.
- Kubelet still pulls images from registries using Pod/ServiceAccount `imagePullSecrets` or configured node registry credentials.
- Autoscalers and Services/EndpointSlices still track workload status without needing tokens inside app processes.

**Disabling ServiceAccount token automounting does not disable Kubernetes networking, storage, DNS, image pulls, or node-side orchestration.**

### 4.3. What Can Be Affected?

- Apps calling `https://kubernetes.default.svc` via an in-cluster Kubernetes client.
- SDKs expecting `/var/run/secrets/kubernetes.io/serviceaccount/token` or `ca.crt`.
- Operators/sidecars reading ConfigMaps, Pods, Namespaces, Leases, or CustomResources via the API.
- Certain **cloud/provider workload identity** mechanisms that exchange a projected ServiceAccount token for cloud credentials.
- External secrets/identity agents or service meshes with custom token projection setups.
- Attestation systems binding Pod identity to a token with a specialized audience.

Cloud identity integrations **do not necessarily call the Kubernetes API directly**, yet still **require a projected token as input**, depending on the provider. Thus the right question is not just "does the app call the Kubernetes API?"—it is **"does anything inside the Pod need a ServiceAccount token to authenticate with another system?"**

## 5. Why Removing Unneeded Tokens Reduces Risk

### 5.1. Tokens Are Bearer Credentials

A bearer token means: anyone holding a valid token in a matching verification context can present it to claim the identity it represents. If an attacker reads the token from the container's filesystem, impact depends on:

- Whether the token is still valid.
- Which audiences the token accepts.
- Which RBAC permissions are bound to that ServiceAccount.
- Whether the API endpoint/network path is reachable.
- Whether the credential has been revoked or expired.

Even though tokens are typically mounted **read-only**, any process able to read the file can **copy its contents**. `readOnly: true` and `readOnlyRootFilesystem: true` do not stop credential reading.

### 5.2. Threat Model Illustration

```mermaid
flowchart TD
    BUG["App has file-read bug / RCE"] --> FS["Process reads container filesystem"]
    FS --> TOK{"Auto-mounted token present?"}
    TOK -- "Yes" --> EX["Attacker gains an extra bearer credential"]
    EX --> API["Can attempt API calls within audience/RBAC/network limits"]
    TOK -- "No" --> LESS["This default credential theft path does not exist"]
    LESS --> OTHER["Still must review Secrets, cloud credentials, IAM, NetworkPolicy"]
```

**Omitting auto-mounted tokens removes one credential theft path**, without eliminating all application risks. A Pod holding other credentials, sensitive Secret mounts, or special privileges can still be exploited via other paths.

### 5.3. Even a Low-Privilege ServiceAccount Is Worth Protecting

Never rationalize "the default SA has no Roles, so mounting it doesn't matter." Risks include:

1. The cluster may grant discovery rights or gain extra permissions via future bindings.
2. Some environments bind broad roles to shared ServiceAccounts unknown to the app team.
3. The credential could authenticate against external services trusting that cluster's issuer/audience.
4. Leaked tokens create investigation, rotation, audit, and incident-response overhead.
5. Token files present in every container able to mount them expand read surfaces for unneeded sidecars/extensions.

Good hygiene is **not issuing tokens when unneeded** while **granting zero unnecessary RBAC permissions** to used ServiceAccounts.

### 5.4. Can a Pod Still Call the API When Automount Is Off?

A Pod can still:

- Use credentials passed via another environment variable or Secret.
- Invoke TokenRequest itself if given credentials/authorization via another mechanism.
- Receive an **explicitly projected** token via `volumes[].projected.sources[].serviceAccountToken`.
- Obtain credentials from a cloud identity/workload identity provider.

Thus `automountServiceAccountToken: false` **is not an API firewall**, not a blanket ban on all authentication, and does not stop manifests from **explicitly projecting tokens** via another config. It governs **default automatic mounting only**.

## 6. Configuring the Right Layer in Workload Controllers

Most applications do not create Pods directly; they create Deployments, StatefulSets, DaemonSets, Jobs, or CronJobs, and controllers create Pods from `PodTemplateSpec`.

### 6.1. Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      serviceAccountName: order-api-runtime
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/shop/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
```

This manifest illustrates the **proper field placement**. The image is a placeholder and should not be assumed to exist in a real registry.

**Right:** `spec.template.spec.automountServiceAccountToken`.

**Wrong:** placing `automountServiceAccountToken` directly under `Deployment.spec` expecting Kubernetes to honor it.

### 6.2. StatefulSet

```yaml
# StatefulSet.spec snippet, not a full object
template:
  spec:
    serviceAccountName: db-runtime
    automountServiceAccountToken: false
    containers:
      - name: database
        image: registry.example.com/db/runtime:1.0.0
```

StatefulSets manage ordinal Pods and can create PVCs via `volumeClaimTemplates`, yet a database engine still **needs no default ServiceAccount token** if it only reads/writes data and serves TCP. If an operator/sidecar inside the Pod calls the Kubernetes API, evaluate it separately.

### 6.3. DaemonSet

```yaml
# DaemonSet.spec snippet
template:
  spec:
    serviceAccountName: node-agent
    automountServiceAccountToken: false
```

DaemonSets run across many nodes, so auto-mounted tokens inside node agents that do not need the API widen credential exposure across **every node**. However, do not blindly disable it on agents that genuinely list/watch Pods or Nodes; inventory API calls first.

### 6.4. Job

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: transform-data
  namespace: shop
spec:
  template:
    spec:
      serviceAccountName: batch-runtime
      automountServiceAccountToken: false
      restartPolicy: Never
      containers:
        - name: transformer
          image: registry.example.com/shop/transformer:1.0.0
```

The Job controller does not need the container inside the Job to hold a Kubernetes API token to mark `Succeeded` or retry the Job. That belongs to the control plane and kubelet. If the container updates API resources for business logic, treat it as a true API-calling workload.

### 6.5. CronJob

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: nightly-report
  namespace: shop
spec:
  schedule: "0 2 * * *"
  jobTemplate:
    spec:
      template:
        spec:
          serviceAccountName: report-runtime
          automountServiceAccountToken: false
          restartPolicy: Never
          containers:
            - name: report
              image: registry.example.com/shop/report:1.0.0
```

**Exact path:** `CronJob.spec.jobTemplate.spec.template.spec.automountServiceAccountToken`. Do not place it directly under `CronJob.spec` or `jobTemplate.spec`.

### 6.6. Common Rule: Updating a Pod Template Creates a New Revision

Editing a Deployment's Pod template creates a new ReplicaSet and rolls out new Pods. For StatefulSets/DaemonSets/Jobs/CronJobs, when new Pods adopt the setting depends on the controller and update strategy.

**Do not expect modifying ServiceAccount automounting to strip mounted tokens from already-running Pods.** To enforce the desired configuration, inspect live Pods, replace Pods via an approved rollout, and verify newly created Pods post-admission.

## 7. Distinguishing Token Automounting from Other Credential Sources

This is why many teams think they "turned off all access" yet still find credentials inside Pods.

### 7.1. `imagePullSecrets` Are Not ServiceAccount API Tokens

A ServiceAccount can reference `imagePullSecrets`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: registry-runtime
  namespace: shop
automountServiceAccountToken: false
imagePullSecrets:
  - name: private-registry-pull
```

`automountServiceAccountToken: false` **does not cause kubelet to lose permission to pull images** using `imagePullSecrets`. Registry credentials serve image pulling by kubelet/container runtime, separate from the **ServiceAccount bearer token** readable by applications.

This manifest illustrates structure only; `private-registry-pull` must be a valid managed Secret in the namespace. Never paste real registry passwords into documentation or commands.

### 7.2. ConfigMap/Secret Volumes Continue Working

A Pod with automount disabled can still declare:

```yaml
volumes:
  - name: config
    configMap:
      name: app-settings
  - name: database-password
    secret:
      secretName: database-credentials
```

This is a **Pod spec snippet**, not an apply-ready Pod. **Disabling ServiceAccount token automounting does not block Secret mounts** or govern who may use a Secret. Anyone permitted to create Pods referencing a Secret in the same namespace can have kubelet mount that Secret data into the Pod per Kubernetes behavior, even if that principal lacks direct API `get secret` rights.

Hence restrict **Pod and Pod template creation/modification rights**, not merely Secret read permissions.

### 7.3. DNS and API Service Env Vars Do Not Equal Credentials

Pods may still receive environment variables such as:

```text
KUBERNETES_SERVICE_HOST=...
KUBERNETES_SERVICE_PORT=...
```

and still resolve `kubernetes.default.svc` if DNS/NetworkPolicy allows. These variables **only advertise the API address** or network endpoints; they carry no valid bearer token.

**TCP reachability to the API server ≠ authenticated.** Egress NetworkPolicy and `automountServiceAccountToken` are two independent layers.

### 7.4. Cloud Workload Identity May Require Projected Tokens

Some cloud integrations authenticate workloads via a **service account token with a specific audience** or a webhook injecting volumes/env vars to exchange tokens for cloud credentials.

Example business requirement:

```text
Pod → reads projected identity token
    → cloud identity endpoint/STS
    → receives scoped credentials to read object storage
```

The app might **not call the Kubernetes API**, yet still need an injected token to prove identity to the cloud provider. When disabling automount:

- Some integrations keep working because a **separate webhook/projected volume** injects the token.
- Other integrations may lose the token path the SDK expects.
- Exact behavior depends on provider, driver/webhook version, audience settings, and IAM policies.

**Never blindly apply "automount false for every Pod"** when using workload identity. Test how each application obtains its credentials.

## 8. RBAC and the Principle of Least Privilege

### 8.1. Two Layers Must Be Controlled Independently

| Layer | Configuration | Question |
| --- | --- | --- |
| **Is a token in the filesystem?** | `automountServiceAccountToken` and projected volumes | Does the app hold a credential to call the API itself? |
| **What can that identity do?** | Role/ClusterRole + RoleBinding/ClusterRoleBinding + authorizers | Given a valid token, which actions does the API permit? |

A Pod with a token and no Roles on its ServiceAccount still **holds a credential**; a Pod with automount disabled whose ServiceAccount is bound to `cluster-admin` remains **a dangerous identity configuration** if another manifest can enable mounting or project tokens.

### 8.2. Workloads Genuinely Needing the API: Use a Dedicated ServiceAccount

Example of an internal controller needing only to read ConfigMaps in namespace `shop`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-configmaps
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-configmaps
```

This exemplifies **ConfigMap read-only** access. Never grant `cluster-admin` to a client needing only namespaced ConfigMaps, never grant `get secrets` without an explicit requirement, and never share one ServiceAccount across Pods with differing needs.

### 8.3. Checking Effective Permissions Properly

For the **current identity**:

```bash
kubectl auth can-i get configmaps -n shop
kubectl auth can-i list pods -n shop
```

For a **specific ServiceAccount**, an operator holding impersonate permission can check:

```bash
# Run only if your account is permitted to impersonate this ServiceAccount
kubectl auth can-i get configmaps -n shop \
  --as=system:serviceaccount:shop:config-reader

kubectl auth can-i get secrets -n shop \
  --as=system:serviceaccount:shop:config-reader
```

`--as` requires **impersonate permission**, which not every developer holds. Getting `Forbidden` does not mean the ServiceAccount lacks that permission; ask an authorized operator to inspect RBAC rather than escalating your own privileges.

### 8.4. Can Anyone Permitted to Create Pods Leverage a ServiceAccount?

In standard Kubernetes, having a privileged ServiceAccount in a namespace creates risk if another principal can **arbitrarily create Pods/Deployments in that same namespace** without admission controls over `serviceAccountName`, automount, or projections.

An account able to create Pods can specify a Pod using the privileged ServiceAccount, allowing container processes to obtain its token per allowed config. **Standard RBAC does not enforce granular "use ServiceAccount" permissions on every `serviceAccountName` field.**

Mitigations:

1. Isolate sensitive ServiceAccounts and controllers into namespaces with restricted creation/edit permissions.
2. Use admission policies restricting which workloads may use which ServiceAccounts.
3. Govern `create/patch deployment, job, daemonset, pod`, not only `get secrets`.
4. Prohibit setting `automountServiceAccountToken: true` on workloads classified as non-API.
5. Audit **explicit projected `serviceAccountToken` volumes**, not only the automount field.

## 9. Explicitly Mounting Tokens for Apps with Special Needs

`automountServiceAccountToken: false` **does not strictly forbid** an approved workload from explicitly declaring a dedicated projected token.

### 9.1. Intentional Projection Example

```yaml
# Pod.spec snippet only for an app authorized to use a token.
serviceAccountName: config-reader
automountServiceAccountToken: false
containers:
  - name: api-client
    image: registry.example.com/platform/api-client:1.0.0
    volumeMounts:
      - name: explicit-api-token
        mountPath: /var/run/secrets/custom-api-auth
        readOnly: true
volumes:
  - name: explicit-api-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            expirationSeconds: 3600
```

This is a **teaching pattern**: the mount path differs from default, so the app must be configured to read the token file there. Since `audience` is omitted, the projected ServiceAccount token defaults to the **cluster-configured default Kubernetes API server audience**. If targeting another verifier, specify its matching audience and verify trust.

Do not assume a client works merely because a `token` file exists:

- The client may also need the CA bundle and API server endpoint for TLS.
- Drivers/SDKs may look only at the default path.
- Tokens expire and rotate, so processes must reload cached tokens.
- RBAC permissions remain required for API requests to succeed.
- Audience only limits accepted recipients; it does not replace API authentication/authorization.

### 9.2. When Is Explicit Projection Valuable?

- Granting a token **strictly to the one container needing it** inside a multi-container Pod, rather than default-mounting into all containers.
- Supplying a **specialized audience** for an external verifying service.
- Mounting at an SDK-specific path without enabling default automount.
- Making token lifetime and intended purpose explicit for Pod template review.

**Limitation:** all containers inside one Pod share a network namespace and namespace resources, with weaker isolation than separate Pods. Mounting a token into only one container shrinks direct file-read exposure, yet **does not guarantee a compromised sibling container cannot impact it under all conditions**. For strong trust boundaries, isolate Pods/workloads/namespaces and API rights.

### 9.3. Token Rotation and SDK Behavior

Projected tokens are automatically updated on the filesystem by kubelet. An application:

- Reading the file per request or supporting credential reload keeps up with rotation cleanly.
- Reading the token once at startup and caching it indefinitely in memory risks **401 Unauthorized** once the old token expires.
- Must handle auth errors safely without logging raw `Authorization: Bearer ...` headers.

Never extend token TTLs excessively just to avoid fixing app reload logic. When clients can use modern Kubernetes SDKs, follow SDK guidance on token rotation and TokenRequest.

## 10. Safe Lab: Three Automount Precedence Scenarios

This lab creates two ServiceAccounts and two Pods **that need no API access** to verify tokens are not auto-mounted. An optional step creates a third Pod with **Pod-level override = true** to demonstrate precedence; run that step only in an approved sandbox and **never read/print token contents**.

**Lab targets:**

| Pod | ServiceAccount | Pod Setting | What to Observe |
| --- | --- | --- | --- |
| `pod-opt-out` | `sa-default-on` with automount `true` | `automountServiceAccountToken: false` | Pod overrides SA: **no automount** |
| `pod-inherit-off` | `sa-default-off` with automount `false` | Automount omitted | Inherits from SA: **no automount** |
| `pod-override-on` (optional) | `sa-default-off` with automount `false` | `automountServiceAccountToken: true` | Pod overrides SA: **can automount** |

Lab ServiceAccounts **must have no RoleBindings granting API permissions**. If cluster admission blocks `automount: true`, respect that guardrail rather than trying to bypass it.

### 10.1. Prerequisites and Safety Scope

Requirements:

- Sandbox context with permissions to create Namespace/ServiceAccount/Pod.
- Image `busybox:1.36` pullable under registry policy.
- Permissions for `get pods`, `get serviceaccounts`, and `create pods/exec` if checking file presence via `exec`.
- No business workloads or Secrets in the lab namespace.

**Do not:** run `cat` on tokens, call APIs with tokens, create elevating RoleBindings, paste tokens into chat/logs, mount hostPath/runtime sockets, or modify production workload ServiceAccounts.

### 10.2. Verify Context and Create a Dedicated Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace sa-token-lab

kubectl auth can-i create serviceaccounts -n sa-token-lab
kubectl auth can-i create pods -n sa-token-lab
kubectl auth can-i get pods -n sa-token-lab
kubectl auth can-i create pods/exec -n sa-token-lab
```

If namespace `sa-token-lab` already exists or belongs to someone else, pick your own isolated namespace per rules and update it consistently across manifests and commands. Never use an app `default` namespace or `kube-system` for labs.

### 10.3. Create File `01-serviceaccounts.yaml`

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-default-on
automountServiceAccountToken: true
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sa-default-off
automountServiceAccountToken: false
```

These two ServiceAccounts have **identical default RBAC** (the lab creates no RoleBindings), differing only in **automatic Pod token mounting**.

```bash
kubectl -n sa-token-lab apply --dry-run=server \
  -f 01-serviceaccounts.yaml

kubectl -n sa-token-lab apply -f 01-serviceaccounts.yaml
kubectl -n sa-token-lab get serviceaccounts
kubectl -n sa-token-lab get serviceaccount sa-default-on \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'
kubectl -n sa-token-lab get serviceaccount sa-default-off \
  -o jsonpath='{.automountServiceAccountToken}{"\n"}'
```

Expect the two jsonpath commands to output `true` and `false` respectively. **Do not run `kubectl describe secret` or token-creation commands**; inspecting the config fields suffices.

### 10.4. Create Two Pods Without Auto-Mounted Tokens: `02-no-token-pods.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-opt-out
  labels:
    app: sa-token-training
spec:
  serviceAccountName: sa-default-on
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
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
---
apiVersion: v1
kind: Pod
metadata:
  name: pod-inherit-off
  labels:
    app: sa-token-training
spec:
  serviceAccountName: sa-default-off
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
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

**Notes:**

- `pod-opt-out` selects a ServiceAccount **allowing automount**, yet the **Pod declares `false`**, so the expected outcome is **no automatic mount**.
- `pod-inherit-off` omits the Pod automount field and inherits **`false`** from the ServiceAccount.
- Both Pods simply run `sleep`, needing no Kubernetes API token.
- Containers are non-root, seccomp RuntimeDefault, dropped capabilities, read-only root filesystem; no PVCs, Secrets, or hostPath mounts.
- BusyBox runs long enough to observe; if a Pod finishes after one hour, recreate it in the lab namespace if needed.

### 10.5. Dry-Run and Inspect Post-Admission Pods

```bash
kubectl -n sa-token-lab apply --dry-run=server \
  -f 02-no-token-pods.yaml

kubectl -n sa-token-lab apply -f 02-no-token-pods.yaml
kubectl -n sa-token-lab wait \
  --for=condition=Ready pod/pod-opt-out --timeout=120s
kubectl -n sa-token-lab wait \
  --for=condition=Ready pod/pod-inherit-off --timeout=120s

kubectl -n sa-token-lab get pods -o wide
kubectl -n sa-token-lab get pod pod-opt-out -o yaml
kubectl -n sa-token-lab get pod pod-inherit-off -o yaml
```

On `pod-inherit-off`, `spec.automountServiceAccountToken` in the Pod YAML **may be omitted** because it inherited from the ServiceAccount. **An empty field in output does not automatically mean automount is on by default**; inspect the referenced ServiceAccount.

Check whether ServiceAccount admission injected any volume/volumeMount:

```bash
kubectl -n sa-token-lab get pod pod-opt-out \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'

kubectl -n sa-token-lab get pod pod-inherit-off \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'
```

In a standard Kubernetes lab setup, neither Pod should have an auto-injected `kube-api-access-*` projected volume. Volume names are only one clue; inspect `spec.volumes[*].projected.sources` and `spec.containers[*].volumeMounts` if custom mutating admission exists.

### 10.6. Check **File Existence Only**, Never Print Tokens

```bash
kubectl -n sa-token-lab exec pod/pod-opt-out -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo TOKEN_PRESENT; else echo TOKEN_ABSENT; fi'

kubectl -n sa-token-lab exec pod/pod-inherit-off -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo TOKEN_PRESENT; else echo TOKEN_ABSENT; fi'
```

Expected:

```text
TOKEN_ABSENT
TOKEN_ABSENT
```

This is the **expected outcome**, not live output from a running cluster. The command uses `test -e` only, **reading no contents**. If the cluster uses custom token injection, a Pod might still hold an **explicit projected token at another path**; inspect the live Pod spec rather than checking only the default path.

### 10.7. Test Precedence with a Third Pod (Optional)

**Strictly in a sandbox, if your organization permits illustrating token automounting**, create `03-pod-override-on.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-override-on
  labels:
    app: sa-token-training
spec:
  serviceAccountName: sa-default-off
  automountServiceAccountToken: true
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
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

SA `sa-default-off` has `automountServiceAccountToken: false`, yet the Pod specifies **`true`**. By precedence, the Pod can receive an auto-mounted projected token.

```bash
# Run only if permitted in the sandbox
kubectl -n sa-token-lab apply --dry-run=server \
  -f 03-pod-override-on.yaml
kubectl -n sa-token-lab apply -f 03-pod-override-on.yaml
kubectl -n sa-token-lab wait \
  --for=condition=Ready pod/pod-override-on --timeout=120s

kubectl -n sa-token-lab get pod pod-override-on \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'

kubectl -n sa-token-lab exec pod/pod-override-on -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo TOKEN_PRESENT; else echo TOKEN_ABSENT; fi'
```

Expected in a standard cluster without blocking admission: `TOKEN_PRESENT`. **Never run `cat`, `head`, `base64`, or inspect the token "just to look."** If admission **rejects the Pod with `true`**, note that the guardrail is working; **never disable admission** just to complete the optional step.

Immediately delete the optional Pod after observing:

```bash
kubectl -n sa-token-lab delete -f 03-pod-override-on.yaml \
  --ignore-not-found
```

### 10.8. Clean Up the Lab Without Affecting Other Workloads

```bash
kubectl -n sa-token-lab delete -f 02-no-token-pods.yaml \
  --ignore-not-found
kubectl -n sa-token-lab delete -f 01-serviceaccounts.yaml \
  --ignore-not-found
```

Delete the namespace only if **you created it yourself** and verified it holds no one else's resources:

```bash
kubectl delete namespace sa-token-lab
```

**Never delete the `default` ServiceAccount or modify RBAC in shared namespaces** to experiment. If you have only read-only permissions on a cluster, learn by inspecting manifests/states of observable workloads without creating token-bearing Pods.

## 11. Verifying Real Deployments/Pods Using Read-Only Commands

In clusters with multiple controllers, inspect **both the desired Pod template and running Pods**.

### 11.1. Check Configuration in a Deployment

```bash
# Replace namespace/name with a workload you are authorized to inspect
kubectl -n shop get deployment order-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl -n shop get deployment order-api \
  -o jsonpath='{.spec.template.spec.automountServiceAccountToken}{"\n"}'
```

If the automount field **is absent**, inspect the Pod template's ServiceAccount and admission policies. Never conclude from a blank line that a token is definitely present or absent.

### 11.2. Check the ServiceAccount

```bash
kubectl -n shop get serviceaccounts
kubectl -n shop get serviceaccount order-api-runtime -o yaml
```

Inspect `automountServiceAccountToken`, `imagePullSecrets`, and relevant fields; avoid editing a ServiceAccount shared across multiple workloads carelessly because **one change can affect many newly created Pods**.

### 11.3. Check the Post-Admission Pod

```bash
kubectl -n shop get pods -l app=order-api -o wide
kubectl -n shop get pod POD_NAME -o yaml
```

Replace `POD_NAME` with an actual Pod. When reading YAML:

- `spec.serviceAccountName` identifies the assigned SA.
- `spec.automountServiceAccountToken`, if present, shows overrides.
- `spec.volumes` may contain `projected.sources[].serviceAccountToken`.
- `spec.containers[].volumeMounts` indicates which containers receive mounts and at what paths.
- `spec.initContainers[]` or `ephemeralContainers[]` may affect access scope depending on the Pod.

**Do not judge solely by volume names like `kube-api-access-*`**, as differently named volumes or custom webhook projections may exist.

### 11.4. No `exec` Needed When Auditing Pod Specs

In many production environments, `pods/exec` is tightly restricted. Inspecting **Pod spec + ServiceAccount + policies/admission + image/runtime inventory** usually suffices for configuration audits.

If an app needs authentication debugging, use redacted logs, Events, or authorized API behavior tests; **never read raw tokens directly for debugging**. Never run ad-hoc internal commands on production Pods outside an approved runbook.

## 12. Admission and GitOps: Preventing Accidental Token Re-Enabling

An organization may require all regular Pods not to auto-mount tokens unless explicitly approved to call the API.

### 12.1. Policy Rules to Define

| Workload Type | Expectation | Exceptions |
| --- | --- | --- |
| Stateless API / web / batch not calling Kubernetes API | Pod template sets `automountServiceAccountToken: false` | None |
| Workloads using an SA set to automount `false` | Must not override to `true` without approval | Reviewed API clients/workload identities |
| Kubernetes controller/operator | Dedicated SA + minimal RBAC + proper credentials | Intentional token mount or projection |
| Shared multi-team namespace | Cannot arbitrarily patch sensitive SAs/namespace labels | Via platform-owned policy |
| Workloads using cloud workload identity | Verify dedicated projection/audience | Per provider contract and data classification |

Policy checking **only** whether the ServiceAccount has `automount: false` is **insufficient**, because a Pod **can override it to `true`**. Conversely, policy checking only Pod-level `false` might block Pods safely inheriting `false` from their SA; organizations must choose between **mandating explicit Pod config** and **permitting inheritance**.

### 12.2. Checks in CI

A manifest review pipeline can verify:

1. Does Pod/PodTemplateSpec specify an appropriate `serviceAccountName`?
2. Does documented architecture justify whether the workload needs the Kubernetes API?
3. If not needed, is `automountServiceAccountToken` set to `false` or inheriting an approved `false` SA?
4. Are there unapproved manual `projected.serviceAccountToken` volumes?
5. Do any init containers, sidecars, or webhooks require a token?
6. What RBAC bindings attach to the ServiceAccount? Are any roles overly broad?
7. When Pod templates change, does GitOps reconcile properly from the source of truth?
8. Are tests verifying **no tokens leak into logs or outputs**?

### 12.3. Admission Policies Can Reject Violations at Pod Creation

ValidatingAdmissionPolicy, policy engines like Kyverno/OPA Gatekeeper, or custom webhooks can enforce:

```text
IF workload belongs to group "no-kubernetes-api"
THEN reject Pod if Pod automountServiceAccountToken=true
AND reject unapproved explicit projected serviceAccountToken
AND constrain serviceAccountName to an allowlist
```

This is **pseudo-policy**, not an apply-ready ValidatingAdmissionPolicy YAML. Writing CEL/webhooks must account for Pod create/update, controller-generated Pods, mutating webhooks, and system-component exceptions.

**Never enforce a cluster-wide admission rule blocking tokens without first inventorying controllers, CSI/CNI/mesh components, cloud identities, and API-dependent workloads.** Roll out policies in audit/warn/test modes before enforcing, with narrow allowlists and rollback plans.

### 12.4. Namespace Separation and Pod Creation Rights

If a team has unrestricted Pod creation rights inside a namespace holding a high-privilege ServiceAccount, even if production Deployments disable automount, someone could spin up **another Pod** using that ServiceAccount with `true` or explicit token projection.

To establish a real trust boundary:

- Do not let untrusted tenants create arbitrary Pods in namespaces with sensitive SAs.
- Govern `create/patch deployments, jobs, pods` via GitOps/CI workflows.
- Separate SAs for regular apps from controllers holding Kubernetes API privileges.
- Enforce admission rules over Pod templates, SA selection, and token projection.
- Protect RoleBinding/ClusterRoleBinding edit permissions, not only token mounts.

**Disabling automount shrinks the credential surface; it does not replace tenant authorization design.**

## 13. NetworkPolicy, API Server, and Complementary Defense Layers

A Pod without a mounted token can still open TCP connections to the Kubernetes API server if the network permits it. Conversely, a Pod with a token and valid RBAC can still fail if an egress NetworkPolicy blocks traffic to the API.

### 13.1. Three Independent Layers

```text
Pod / application
  ├─ No auto-mounted token?  → reduces default credential exposure
  ├─ Egress NetworkPolicy?   → controls network path
  └─ RBAC/admission?         → controls allowed API actions
```

| Layer | Solves | Does Not Solve |
| --- | --- | --- |
| `automountServiceAccountToken: false` | Stops default token auto-mounting into Pods | Does not block all credentials/projections/API networking |
| Egress NetworkPolicy | Restricts which destinations/ports Pods reach when CNI enforces | Does not inspect token validity or Kubernetes RBAC |
| RBAC | Governs API rights of authenticated identities | Does not forbid token file mounting |
| Admission | Governs Pod spec/workload contents against policy | Does not protect API at runtime if a valid token leaks |
| TLS/certificates/audience | Authenticates connections/tokens per mechanism | Does not replace least-privilege RBAC |

Defense in depth combines all three: **omit tokens when unneeded**, **restrict egress/API reachability as needed**, and **avoid over-binding RBAC**.

### 13.2. Do Not Accidentally Block DNS While Blocking API Access

Stateless Pods still need DNS to reach backend Services. Default-deny egress without UDP/TCP port 53 DNS rules breaks name resolution, whereas disabling token automounting **has no effect on DNS**.

When restricting API server reachability:

- Identify the actual API endpoints: ClusterIP, private endpoint, load balancer, node address, or cluster/provider-published addresses.
- Verify how your CNI handles Service VIPs/NAT/hostNetwork/node-local traffic.
- Identify which workloads **genuinely need API access** and create targeted allow rules.
- Never open `TCP/443` to all destinations and call it an "API egress allowlist."

**Standard NetworkPolicy is not a ServiceAccount authentication mechanism**, and not every CNI enforces it identically across all host/network paths.

### 13.3. When a Container Is Compromised

A scenario to evaluate:

```text
Application RCE / file-read vulnerability
       ↓
Is an auto-mounted token present?
       ├── Yes → adds another stealable credential
       └── No  → eliminates one exfiltration path
       ↓
Attackers can still probe Secret mounts, cloud SDKs, outbound network,
or runtime privilege flaws if present.
```

Therefore, alongside disabling automount, enforce:

- Non-root, `allowPrivilegeEscalation: false`, seccomp, dropped capabilities.
- `readOnlyRootFilesystem`, minimal volume mounts, and no unnecessary hostPath mounts.
- Governed Secret mounts, image provenance, and dependency hygiene.
- RBAC/admission/namespace isolation and auditing.
- NetworkPolicy/egress gateways and cloud credential protections.

## 14. Troubleshooting: Missing Tokens, Unexpected Tokens, or API Errors

### 14.1. Scenario Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| App reports missing default token file | Pod/SA `automountServiceAccountToken: false`, or custom projected path | Confirm whether app truly needs API; if so, design proper SA/projection |
| Pod lacks token yet runs Ready | App does not call API; likely **intended** | Do not enable tokens just because the file is absent |
| SA is `false`, yet Pod still has token | Pod sets `automountServiceAccountToken: true`, manual projection, or webhook | Inspect post-admission Pod spec; check precedence |
| Pod sets `false`, yet still holds credentials | Explicit projected token, Secret/env/cloud identity injection | Inventory volumes, env vars, webhooks, and credential sources |
| Pod lacks token despite not setting `false` | SA sets `false` or org admission blocks/injects differently | Inspect ServiceAccount and live Pod spec |
| App gets HTTP `401 Unauthorized` from Kubernetes API | Missing token, expired/wrong audience/invalid, stale cached token | Check auth path, audience, rotation, authn logs; never print token |
| App gets HTTP `403 Forbidden` | Authenticated yet lacks RBAC or other authorization policy | Identify identity, action/resource/namespace; grant minimal permissions |
| API connection timeout | NetworkPolicy, routing, DNS, proxy, firewall, or API availability | Inspect network layer before changing RBAC |
| TLS certificate verification fails | Missing CA, hostname mismatch, invalid cert chain | Fix trust bundle/endpoint; never disable TLS verification |
| App works briefly then hits 401 | SDK cached old token past rotation/expiry | Reload token/SDK config; avoid defaulting to long-lived Secrets |
| Image pull fails after disabling automount | Wrong registry credentials/`imagePullSecrets` or registry policy | Debug image pull independently; never enable API tokens to fix it |
| Sidecar/mesh fails after disabling automount | Sidecar needs API or cloud identity token | Review integration contract, explicit projection, or dedicated SA |
| GitOps reports drift or new Pods re-enable token | Source manifest divergence, mutating webhook, inconsistent SA policy | Fix source of truth; check revisions/admission |
| CronJob has token despite YAML setting `false` | Field placed at wrong nesting level, Pod template override, or old Job | Inspect `jobTemplate.spec.template.spec` and live Pod |
| Token mounted, yet app still cannot call API | Missing RBAC, wrong audience, no network path | Never treat a mounted token as API authorization |
| Pod spec has `kube-api-access-*` despite expecting off | Actual config differs, mutation, or stale workload | Inspect `serviceAccountName`, automount, projected sources |
| Multiple workloads share one high-privilege SA | SAs not split by role, Pod creation overly broad | Design per-workload SAs, narrow RoleBindings, and admission |

### 14.2. Ordered Diagnostic Runbook

**Step 1 — Inspect desired configuration**

```bash
kubectl -n shop get deployment order-api -o yaml
```

Check:

- `spec.template.spec.serviceAccountName`.
- `spec.template.spec.automountServiceAccountToken`.
- Any `projected.serviceAccountToken` volumes declared in the manifest.
- Whether each container/sidecar genuinely needs API or workload identity access.

**Step 2 — Inspect ServiceAccount configuration**

```bash
kubectl -n shop get serviceaccount order-api-runtime -o yaml
```

If SA is `false` and Pod is `true`, **Pod wins**. If both omit it, automount usually defaults on; actual outcomes depend on admission.

**Step 3 — Inspect post-admission Pod**

```bash
kubectl -n shop get pods -l app=order-api -o wide
kubectl -n shop describe pod POD_NAME
kubectl -n shop get pod POD_NAME -o yaml
```

Read projected volumes and mounts rather than guessing from the template. Old Pods might not have rolled over after a manifest edit.

**Step 4 — Separate authentication, authorization, and connectivity**

| Error | Layer to Analyze |
| --- | --- |
| Missing token file | Automount/projection/SDK path |
| 401 | Invalid, missing, or expired token; audience or issuer mismatch |
| 403 | RBAC/authorizer/admission denied action |
| Timeout/connection refused | DNS, Service/API endpoint, network policy, firewall |
| TLS error | CA bundle, certificate hostname/trust |
| Token present yet task fails | API request/resource/namespace, RBAC, app logic |

**Step 5 — Apply the narrowest fix** at the source of truth: SA/token projection if the app truly needs credentials; Role/RoleBinding if 403; NetworkPolicy if network-blocked; client reload if token rotation fails.

Never react by binding `cluster-admin`, printing tokens to copy around, or deleting all NetworkPolicies in the namespace.

## 15. Production Rollout Workflow

### 15.1. Inventory Before Disabling Tokens

1. List target workloads by namespace, owner, controller kind, and ServiceAccount.
2. Inspect API clients/sidecars/agents in images, configs, startup scripts, and code.
3. Check cloud workload identities, external secrets, service meshes, and custom token audiences.
4. Record ServiceAccount RBAC bindings and any unneeded permissions.
5. Inspect manifests and live Pod specs for projected token/CA/namespace mounts.
6. Assess outage risk if disabled: does the app need the API at startup, readiness, leader election, or periodic jobs?

### 15.2. Repeatable Staging Test

- Update Pod template `automountServiceAccountToken: false` without bundling unrelated security changes that obscure root causes.
- Roll out to staging; verify Pod readiness, app logs, and business requests.
- Independently verify DNS/Service/network traffic, image pulls, and Secret mounts.
- For workload identities: verify cloud auth flows via authorized tests **without printing tokens/credentials**.
- Verify post-admission Pod YAML no longer carries default token projection.
- Monitor error rates, latency, crash/restarts, 401/403s, and audits.

### 15.3. Gradual Rollout with Rollback

```text
Inventory workloads & dependencies
         ↓
Classify apps as "no-Kubernetes-API"
         ↓
Staging: Pod automount false
         ↓
Verify Pod spec + app behavior + identity integrations
         ↓
Canary Deployment or low-risk workload
         ↓
Measure 401/403, 5xx, readiness, job success, logs
         ↓
Expand rollout, enforce admission/GitOps policies
         ↓
Periodic audits and time-bound exception handling
```

If rollout fails because an app **genuinely needs a token**, roll back to the working config per procedure, then design a dedicated ServiceAccount + minimal RBAC + suitable token projection/audience. **Never "quick-fix" with `cluster-admin`** or disable cluster-wide admission.

### 15.4. Post-Deployment Monitoring

Signals to watch:

| Layer | Signals |
| --- | --- |
| Pod/Deployment | Ready replicas, restarts, rollout status |
| Application | HTTP 5xx, job failures, leader election/API client errors |
| API authn/authz | 401, 403, audit events per ServiceAccount if readable |
| Cloud identity | Token exchange failures, STS/IAM errors |
| Admission/GitOps | Rejected manifests, drift, unexpected Pod `true` overrides |
| Security | Count of non-API workloads still mounting tokens; overly broad SA permissions |

Never capture raw bearer tokens in logs, dashboards, CI artifacts, or tickets for debugging convenience.

## 16. Security and Operations Checklist

1. **Ask the right question:** does the workload call the Kubernetes API or need a ServiceAccount token for an external identity?
2. **Default off for non-API workloads:** set `automountServiceAccountToken: false` in the Pod template.
3. **Set `false` on the ServiceAccount when helpful:** especially when all workloads on that SA need no API, remembering Pod-level overrides.
4. **Separate ServiceAccounts by duty:** never share one high-privilege SA across a web app, Job, and controller.
5. **Do not inspect RBAC alone:** token automounting and RBAC are two separate layers.
6. **Do not inspect only the SA field:** Pod `true` overrides SA `false`.
7. **Inspect the entire Pod:** init containers, sidecars, debug/ephemeral containers, projected volumes, webhook injections.
8. **Never read tokens to verify:** use Pod YAML and `test -e`, never `cat` or decode JWTs unnecessarily.
9. **Understand projected tokens:** TokenRequest, audience, expiry, rotation, and SDK reloading.
10. **Avoid creating long-lived token Secrets unnecessarily:** avoid adding hard-to-revoke credentials.
11. **Control `serviceAccountName`:** Pod creation permissions and admission govern who can run as privileged identities.
12. **Least-privilege RBAC for API-calling apps:** namespaced Role/RoleBinding when sufficient; never `cluster-admin`.
13. **Keep `imagePullSecrets` separate:** disabling automount should not break image pulling.
14. **Distinguish Secret mounts:** Pods without SA tokens can still read explicitly mounted Secrets.
15. **Review cloud workload identities:** some integrations require token projection even if the app never calls the Kubernetes API.
16. **NetworkPolicy is an additional layer:** allow only needed API/DNS egress; it does not replace authn/authz.
17. **Apply Pod Security/runtime hardening:** non-root, seccomp, dropped capabilities, and no arbitrary hostPath mounts.
18. **Enforce via admission/GitOps:** block unapproved `true`/projections, track time-bound exceptions.
19. **Test in staging and canary:** verify startup, readiness, API clients, Job completion, and metrics post-change.
20. **Separate 401/403/timeout/TLS:** each error stems from a different source; do not toggle automount blindly.
21. **Monitor drift and audits:** post-admission Pods, SA RBAC, anomalous token-bearing workloads.
22. **Maintain safe rollbacks:** know who approves exceptions or restores tokens for workloads that genuinely need them.

## 17. Self-Check Questions

1. How does a ServiceAccount differ from a human Kubernetes user?
2. If a Pod does not call the Kubernetes API and omits `automountServiceAccountToken`, can it still auto-mount a token?
3. If a ServiceAccount sets `automountServiceAccountToken: false` and a Pod sets `true`, what wins by precedence?
4. If a Pod sets `automountServiceAccountToken: false` while its ServiceAccount sets `true`, what happens?
5. When both Pod and SA omit the automount field, what is the typical default behavior?
6. Which identity does a Pod omitting `serviceAccountName` typically receive?
7. Where is the automounted token directory typically located, and why should you not `cat` that file to verify it?
8. Which features of projected ServiceAccount tokens reduce risk compared to legacy long-lived Secret tokens?
9. Is a time-bound token safe to expose publicly? Why or why not?
10. When an app reads its token once at startup, why might it start getting 401s much later?
11. Does disabling automount prevent kubelet from creating Pods or pulling images?
12. Why does disabling automount not stop a Pod from mounting a separately declared Secret in the same namespace?
13. Is the path `Deployment.spec.template.spec.automountServiceAccountToken` correct?
14. In a CronJob, at which path must the automount field be placed?
15. Why might an HTTP API using cloud workload identity still need a projected token despite never calling the Kubernetes API?
16. Does `automountServiceAccountToken: false` block explicit `projected.serviceAccountToken` volumes?
17. Does a mounted token mean the SA automatically has `get secrets` permission?
18. How does an API `401` differ from a `403`?
19. If a NetworkPolicy blocks the API server, will adding a RoleBinding fix timeouts?
20. Why must Pod creation rights in a namespace containing a privileged SA be governed by admission?
21. Is setting `automount: false` on a ServiceAccount enough to prevent a Pod from turning on `true`?
22. Name two ways to verify token automounting **without reading token contents**.
23. Why might changing an SA/Deployment manifest not immediately change tokens on all existing Pods?
24. When an app loses Kubernetes API access after rolling out `false`, which layers should be checked before rolling back?
25. Why should you avoid enabling automount everywhere or granting `cluster-admin` when encountering one Kubernetes client error?

**Answer Key:** (1) SA is a namespaced workload identity; human users authenticate via separate mechanisms. (2) Yes, default automount behavior is typically enabled. (3) Pod `true` wins and can automount. (4) Pod `false` wins and does not automount. (5) Usually auto-mounts the token. (6) The namespace's `default` SA. (7) `/var/run/secrets/kubernetes.io/serviceaccount`; the token is a credential and must not be printed into logs/chat. (8) TokenRequest, expiry, audience, Pod binding, and kubelet rotation where supported. (9) No; while valid, it remains a usable bearer credential. (10) The SDK fails to reload the token after rotation/expiry. (11) No; kubelet and registries use separate credential mechanisms. (12) Disabling automount affects only automatic SA tokens, not separate Secret volumes. (13) Yes. (14) `spec.jobTemplate.spec.template.spec.automountServiceAccountToken`. (15) Cloud STS/workload identity may consume the token to verify identity. (16) No; explicit projections must be reviewed too. (17) No; permissions depend on RBAC/authorizers. (18) 401 usually means unauthenticated; 403 means authenticated yet unauthorized or denied by policy. (19) No; fix networking/CNI. (20) Pod creators could pick that SA and request tokens if admission permits. (21) No, Pod `true` overrides it. (22) Inspect Pod `spec.volumes/volumeMounts` and use `test -e` to check file presence only. (23) Existing Pods, rollouts, and admission are distinct states. (24) App/SDK, workload identity, Pod spec/SA, token projection, RBAC, networking, and TLS. (25) It widens credential exposure and risks over-privilege without fixing the root cause.

**Key Takeaway:** **If a Pod does not need to call the Kubernetes API and has no other identity integration requiring a ServiceAccount token, disable automatic credential mounting** via `automountServiceAccountToken: false` in the **Pod template**, and consider setting `false` on the ServiceAccount as a baseline. **Pod-level settings override ServiceAccount defaults**, so govern overrides and explicit token projections via admission/GitOps. Separate **token presence**, **authenticated identity**, and **RBAC permissions**; disabling automount does not block image pulls, DNS, Services, storage, or kubelet orchestration. Verify using **post-admission Pod specs and file-existence checks without exposing tokens**, while maintaining least-privilege RBAC, proper NetworkPolicies, and cloud workload identity testing before production rollouts.
