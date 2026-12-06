# Authentication, Authorization, and Admission Flow in API Requests

## 1. Which Control Gates Does a `kubectl` Command Pass Through?

Suppose a developer has connected to a Kubernetes cluster with a kubeconfig and runs:

```bash
kubectl --context LAB_CONTEXT -n orders get pods
```

Or a container running inside the cluster uses a ServiceAccount token to call the Kubernetes API:

```text
GET /api/v1/namespaces/orders/pods
Authorization: Bearer <token>
```

The request is not sent directly to etcd or kubelet to fetch data on its own. It goes to **kube-apiserver**, the control gate of the Kubernetes API. Before returning results or creating/modifying a resource, the API server must answer distinct questions:

1. **Authentication:** who is sending the request? Is the certificate, bearer token, or authentication mechanism valid?
2. **Authorization:** is the authenticated identity allowed to perform this action on that specific resource, namespace, or subresource?
3. **Admission:** for relevant operations, does the authorized object or request comply with creation/modification/deletion policies, and do controlled defaults/mutations need to be applied?
4. **Validation and API business handling:** does the request match API schemas/rules without conflicts; if it is a write operation, state is persisted and controllers continue reconciliation.

These three steps—**authentication**, **authorization**, and **admission**—solve three different problems. A valid bearer token does not mean permission to view Secrets; being allowed by RBAC to create Pods does not mean permission to create privileged Pods; and a Pod approved by admission does not mean the application is Ready or a Service has endpoints.

This lesson belongs to the **Identity and Authentication** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The overall goal is to understand Kubernetes from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling, while practicing deploying, updating, monitoring, and troubleshooting workloads according to **desired state** and **safe operation** principles.

### Learning Objectives

After this lesson, you will be able to:

- Correctly interpret the processing chain from TLS connection, **authentication → authorization → admission**, to API validation, persistence, or returned results.
- Distinguish user identities, groups, ServiceAccounts, kubeconfig contexts, client certificates, and bearer/OIDC tokens.
- Write and read Roles, ClusterRoles, RoleBindings, and ClusterRoleBindings following the **least privilege** principle.
- Explain why `pods/log`, `pods/exec`, `secrets`, and `pods` require separate permissions, and why HTTP methods do not always map one-to-one to RBAC verbs.
- Distinguish Mutating Admission, Validating Admission, Pod Security Admission, ResourceQuota, LimitRange, and admission webhooks/policies.
- Analyze `401`, `403`, validation errors, webhook timeouts, and RBAC incidents without confusing them with workload failures.
- Practice a ServiceAccount permitted only to **list Pods**, denied **listing Secrets**, and a privileged Pod **rejected by admission** in a lab namespace.

## 2. Request Processing Diagram in kube-apiserver

### 2.1. Core Logical Flow

```mermaid
flowchart TD
    C["kubectl / application / controller"] --> TLS{"HTTPS/TLS connection and request valid at protocol level?"}
    TLS -->|No| TF["TLS/transport error; may not have reached HTTP API"]
    TLS -->|Yes| A{"Authentication: which identity is attached to the request?"}
    A -->|Cannot authenticate and no suitable anonymous access| R401["HTTP 401 or mechanism-specific response"]
    A -->|Identity found / anonymous configured| Z{"Authorization: is verb/resource/scope permitted?"}
    Z -->|No| R403["HTTP 403 Forbidden"]
    Z -->|Yes| M{"Does the operation require admission?"}
    M -->|Usually no: GET/LIST/WATCH| READ["API read / watch and handle response"]
    M -->|Yes: e.g. CREATE/UPDATE| MUT["Mutating admission, relevant defaulting"]
    MUT --> VAL["Validating admission: policy/webhook"]
    VAL --> V{"Validation, conflict, quota, and API rules valid?"}
    V -->|No| ERR["4xx or corresponding error; object not committed"]
    V -->|Yes| STORE["Process API and persist state when needed"]
    STORE --> RECON["Asynchronous controller reconciliation"]
```

This diagram is a **teaching model**; it does not depict every internal function of kube-apiserver. Decoding, request structure checks, defaulting, version conversion, validation, and admission have detailed interactions and execution points depending on API type; do not use this simplified order to claim that all validation occurs only *after* validating admission. What matters is that **authorization cannot be replaced by admission**, and admission must not be treated as a general filter for read APIs.

### 2.2. Three Distinct Questions

| Layer | Core Question | Inputs | Output |
| --- | --- | --- | --- |
| **Authentication** | "Who is calling?" | Client certificate, bearer token, external identity integration, API server settings | `username`, `uid`, `groups`, `extra`, or error |
| **Authorization** | "What can they do, and where?" | Identity + verb, API group, resource/subresource, namespace/name, or non-resource URL | Allow, deny/no-opinion per configured authorizers |
| **Admission** | "Does an already-authorized request satisfy object policies?" | Operation, resource, old/new object, userInfo, namespace, policy/webhook | Mutate, allow, or reject |

Never design security workflows as "once authenticated, any API call works." A valid identity only tells the API server who is making the request; **permissions are decided in the next step**.

### 2.3. A Write API Call Does Not Mean the Workload Is Immediately Serving

When a Deployment creation request is permitted and the resource is persisted, the **Deployment controller**, ReplicaSet controller, scheduler, kubelet, and other components still have to reconcile the desired state. Therefore:

- A successful `kubectl apply` **does not guarantee** Pods are Running/Ready.
- Admission approving a Pod **does not guarantee** the image can be pulled, PVCs can be mounted, or the scheduler has a suitable node.
- An allowed Service creation request **does not prove** EndpointSlices already have Ready backends.

This is a critical boundary between **control plane API governance** and **workload operations**.

## 3. Authentication: Where Does Identity Come From?

### 3.1. Common Mechanisms

| Authentication Method | Typical Identity | Strengths / Limitations |
| --- | --- | --- |
| **Client certificate (X.509)** | Subject CN usually maps to username, O represents groups in standard mapping | Supports client mTLS; lifecycle, CA, expiry, and revocation require strict management |
| **Bearer token** | ServiceAccount or user from an identity system | Convenient for API clients; token is a credential that must remain secret |
| **OIDC/JWT or integrated identity provider** | User/group from the identity provider | Useful for SSO; claim mappings, issuer, audience, and validity window must match |
| **Authentication webhook/proxy** | UserInfo supplied by a trusted auth system | Flexible, but requires securing proxy, headers, trust boundary, and availability |
| **ServiceAccount token** | `system:serviceaccount:<namespace>:<name>` | Workload identity inside the cluster; should use tokens with explicit audience/expiration |
| **Anonymous (when enabled by config)** | Typically `system:anonymous`, group `system:unauthenticated` | Should not be treated as authenticated; permissions must be severely restricted |

A cluster does not necessarily enable all of the above. Issuer names, claim mappings, certificate policies, and anonymous access **depend on kube-apiserver configuration and distribution**.

### 3.2. TLS Server Authentication Is Not Kubernetes User Authorization

`kubectl` typically uses HTTPS to connect to the API server. The client must trust the server certificate via a proper CA or trust configuration. If CA/SAN/hostname mismatches occur, the **TLS handshake can fail before authorization takes place**.

When using **client certificates**, the client's certificate can also supply identity to Kubernetes if trusted by the API server. However:

- An HTTPS connection protecting the channel does not automatically grant `list secrets`.
- A valid client certificate also requires authorization.
- Never use `--insecure-skip-tls-verify` to "fix RBAC"; that flag skips verifying server identity and opens the door to man-in-the-middle attacks.

### 3.3. Kubeconfig: Context, Cluster, and User Entry

Kubeconfig typically links:

```text
context name
  ├── cluster entry: API server URL + CA / TLS settings
  ├── user entry: client cert/token/exec credential plugin
  └── default namespace
```

The **`users[].name` field in kubeconfig is a client-side alias**, not proof that the API server will see the same username. An `exec` credential plugin can fetch a token from an identity provider; the server derives identity from the verified credential, not from the alias in the file.

Safe inspection commands:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
```

**Never run `kubectl config view --raw` and paste the output into tickets/chat**, because kubeconfig may contain bearer tokens, certificates/keys, or sensitive credential paths. Share only redacted info, and never print tokens/private keys to terminals/logs.

### 3.4. ServiceAccount Is an API Object; Human Users Are Not

A ServiceAccount is a **namespaced** Kubernetes resource:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: reports
```

When a Pod has `serviceAccountName: report-reader`, a valid ServiceAccount token can be used to call the API server. The corresponding identity typically has the name:

```text
system:serviceaccount:reports:report-reader
```

and groups such as `system:serviceaccounts`, `system:serviceaccounts:reports`, `system:authenticated` in standard configurations.

Conversely, Kubernetes **does not have a general `User` API resource to create humans the way you create ServiceAccounts**. Users are typically identified via client certs, OIDC, or external identities. **Creating a RoleBinding for an unverified username from an authenticator** may fail to grant permissions to the right person.

### 3.5. Projected ServiceAccount Tokens and Credential Lifecycle

Modern Kubernetes typically provides **projected, bound ServiceAccount tokens** for Pods with token automounting enabled. Tokens can carry an audience/expiration and are automatically rotated by kubelet. You should avoid creating indefinite legacy Secret tokens by default.

Some applications **do not need to call the Kubernetes API**. In those cases, prefer disabling automount:

```yaml
spec:
  automountServiceAccountToken: false
```

If a workload needs API access, provision a dedicated ServiceAccount with minimal RBAC and appropriate audience/expiration. A token is a **bearer credential**: anyone possessing a valid token can exercise the permissions bound to that identity within the token's scope and other controls.

Do not print tokens to logs, debug environment variables, or store long-lived tokens in Git. If a credential leaks, follow revocation/rotation procedures via the identity provider or ServiceAccount token lifecycle; do not merely delete a text file where the token was written.

## 4. Authorization: Once Identity Is Known, What Does the API Server Check?

### 4.1. Request Attributes and RBAC Verbs

Kubernetes authorization evaluates attributes such as:

- **User/groups:** identity produced by authentication.
- **Verb:** `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `deletecollection`, ...
- **API group:** e.g., `""` for core API (Pod, Secret, Service), `apps` for Deployment, `batch` for Job.
- **Resource/subresource:** `pods`, `pods/log`, `pods/exec`, `deployments/scale`...
- **Namespace and resource name:** namespace of a namespaced request, object name if present.
- **Non-resource URL:** e.g., `/healthz` in authorization mechanisms that support it.

HTTP methods and RBAC verbs **do not always map one-to-one**:

| Request/API Operation | Typical RBAC Verb/Resource Required | Why |
| --- | --- | --- |
| `GET /api/v1/namespaces/demo/pods` | `list` on `pods` | Reading a Pod **collection** |
| `GET /api/v1/namespaces/demo/pods/api-123` | `get` on `pods` | Reading **a single object** |
| `kubectl get pods --watch` | `list`/`watch` depending on client behavior | Watching change stream |
| `kubectl logs pod-name` | `get` on `pods/log` | Log is a **subresource** |
| `kubectl exec ...` | Permission on `pods/exec`, usually `create` per client/protocol | Exec is a sensitive subresource, distinct from reading Pods |
| `kubectl patch deployment ...` | `patch` on `deployments` in `apps` group | Modifying a workload resource |
| HPA updating scale | Corresponding permission on `.../scale` | Scale is a separate subresource |

Permission for `get pods` **does not imply `get pods/log` or `create pods/exec`**. Someone may be able to view Pod YAML without running commands inside containers or reading logs containing sensitive data.

### 4.2. Which Authorizers Can Exist?

Kubernetes supports authorization mechanisms such as **RBAC**, **Node**, **ABAC**, and **Webhook** depending on configuration. In most practice, we focus on RBAC because it is the familiar declarative role/binding mechanism. However, the final decision is governed by the **configured authorizer chain**. Never assume "having a RoleBinding guarantees every authorizer layer outside RBAC will allow it."

RBAC is an **allow-rule** system. There is no RBAC "deny" rule to override an allow rule by priority. An identity's permissions can accumulate across multiple valid bindings in scope, so **adding a low-privilege Role does not revoke permissions already granted by another binding**.

### 4.3. Role/Binding Scope

| Resource | Object Scope | Effect |
| --- | --- | --- |
| **Role** | Namespaced | Rules for resources inside a single namespace |
| **ClusterRole** | Cluster-scoped | Rules usable cluster-wide or bound within a namespace |
| **RoleBinding** | Namespaced | Grants a Role or ClusterRole **within the binding's namespace** for namespaced resources |
| **ClusterRoleBinding** | Cluster-scoped | Grants a ClusterRole across appropriate cluster scope |

**A RoleBinding to a ClusterRole is not a ClusterRoleBinding.** A RoleBinding in `reports` can reference a ClusterRole that reads Pods, yet it only grants Pod read permissions **within namespace `reports`**, not across all namespaces.

### 4.4. Example Role Allowing Only Pod Reads

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

This rule **does not grant** `list secrets`, `get pods/log`, `create pods`, or cluster-level permissions. Adding `resources: ["*"]` or `verbs: ["*"]` expands privileges enormously and is inappropriate for simple Pod observation.

Bind the Role to a ServiceAccount in the same namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

`subjects` identifies who receives the permissions; `roleRef` points to the Role or ClusterRole. Always verify the **RoleBinding's namespace**, the **ServiceAccount subject's namespace**, and **roleRef.kind/name**. A RoleBinding neither creates a ServiceAccount nor authenticates a user's token.

### 4.5. Why Is `list secrets` Sensitive?

A Kubernetes Secret is an API object containing data that may be credentials, certificates, or tokens. `Secret.data` is typically base64-encoded for API representation, **not encrypted content**. Anyone permitted to `get/list secrets` can read sensitive data within the granted namespace.

Someone permitted to **create Pods** with access to use a ServiceAccount or mount a Secret in the same namespace in standard setups can also achieve indirect access. Therefore, reviewing `get secrets` alone **is not enough**; you must control workload creation/modification rights, RBAC, admission, namespace tenancy, and ServiceAccount usage policies.

## 5. How Can Authorization Be Checked?

### 5.1. `kubectl auth can-i` for the Current Identity

```bash
kubectl config current-context
kubectl --context LAB_CONTEXT auth can-i list pods -n reports
kubectl --context LAB_CONTEXT auth can-i list secrets -n reports
kubectl --context LAB_CONTEXT auth can-i create pods -n reports
kubectl --context LAB_CONTEXT auth can-i get pods/log -n reports
```

`LAB_CONTEXT` and `reports` are examples here and must be replaced with actual context/namespace values. These commands query the **permissions of the credential in the current kubeconfig**, not automatically those of ServiceAccount `report-reader`.

If the result is `yes`, that is the authorization decision for that action at check time. It **does not guarantee** admission will allow a specific object to be created, or that the cluster has enough capacity to run the Pod.

### 5.2. Do Not Use `--as` Without Impersonate Permission

You may encounter instructions like:

```bash
kubectl --context LAB_CONTEXT auth can-i list pods -n reports \
  --as=system:serviceaccount:reports:report-reader
```

This command **should only be used in contexts authorized for impersonation testing**, because the API server must allow the current identity to **impersonate** another principal. Without that permission, receiving `Forbidden` is expected; never grant broad `impersonate users/groups/serviceaccounts` permissions just to run a lab. Impersonating inaccurate user/group values can also lead to false conclusions.

In Section 9's lab, rather than impersonating, we use a **real Pod carrying its own ServiceAccount** to send requests and observe HTTP statuses. That approach reflects actual workload identity more accurately.

### 5.3. SubjectAccessReview Is Not a "Self-Granting" Permission

Kubernetes provides permission review APIs such as **SelfSubjectAccessReview** and **SubjectAccessReview**. `kubectl auth can-i` typically relies on the corresponding review API. A principal cannot submit a `SubjectAccessReview` to make the API server grant extra permissions; it is a **permission evaluation query**, not an object that alters authorization.

Evaluating permission on a specific resource/verb also **does not prove** every admission policy or data-plane policy will permit the final operation.

## 6. Admission: Even Authorized Requests Can Be Blocked or Modified

### 6.1. Mutating and Validating Admission

Admission comprises controls on **objects or operations** after a request passes authorization. A practical view:

- **Mutating admission:** can add/update object fields before storage, e.g., defaulting resource requests or injecting components per policy/controller.
- **Validating admission:** checks the object and organizational conditions, allowing or denying it, **without modifying the object as a validating step**.

For instance, a Pod without declared resource requests may be defaulted by **LimitRanger** according to a namespace `LimitRange`. After mutation occurs, validating admission can check total requests against `ResourceQuota`; a security policy can reject a privileged Pod.

In real systems, mutating webhooks may be reinvoked per `reinvocationPolicy` if configured; exact ordering and defaulted/mutated objects at each step must be understood from API/controller documentation. Do not assume "Webhook A always runs before B in YAML order" or that every mutation happens only once.

### 6.2. Key Admission Controllers and Policies to Know

| Mechanism | Role | Example |
| --- | --- | --- |
| **Pod Security Admission (PSA)** | Enforces Pod security standards via namespace labels and cluster config | Rejects a `privileged` Pod in a namespace enforcing `restricted` |
| **LimitRange / LimitRanger** | Defaults or bounds container/PVC requests/limits as configured | Adds default CPU requests or rejects out-of-range resources |
| **ResourceQuota** | Caps total resource consumption in a namespace | Rejects creating more Pods/PVCs when exceeding quota |
| **MutatingAdmissionWebhook** | Calls a webhook service that can mutate objects | Adds organization-approved labels or settings |
| **ValidatingAdmissionWebhook** | Calls a webhook to approve/reject objects | Verifies image registries, mandatory labels, naming policies |
| **ValidatingAdmissionPolicy** | Uses CEL expressions within the Kubernetes API when supported/configured | Validates object rules without a separate webhook server |

Not every cluster enables/installs all of the mechanisms above. A namespace PSA label has effect **only if the cluster's Pod Security Admission is actually enforcing**. An existing admission policy YAML also needs proper bindings/parameters and enforcement state to take effect.

### 6.3. Admission Does Not Fix "No Permission" Errors

Suppose user `alice` **does not have RBAC `create pods`**. When `alice` attempts to create a valid or invalid Pod:

1. Authentication verifies `alice` successfully.
2. Authorization sees `create pods` is not permitted.
3. The API server returns `403 Forbidden` **before the Pod ever reaches admission security checks**.

Thus, adding an "admission approved" annotation or changing Pod Security labels **does not grant RBAC permissions**. Conversely, a user with `create pods` permission will still be rejected by PSA/webhooks if the object violates policy.

### 6.4. Admission Typically Does Not Inspect GET/LIST/WATCH Requests

Admission usually intercepts state-changing operations like `CREATE`, `UPDATE`, `DELETE`, and certain special operations depending on plugins. **Do not rely on admission webhooks as a general restriction for GET/LIST/WATCH.**

For example:

- To block an identity from reading Secrets: design **authorization (RBAC/authorizer)** and data-protection layers.
- To prevent Pods from being created with `privileged: true`: design **PSA/validating admission**.
- To restrict API clients to application HTTP endpoints by user role: use **application/API gateway authorization**, not Kubernetes API RBAC for Pods.

### 6.5. Admission Webhooks and Fail-Open vs. Fail-Closed

A validating/mutating webhook may specify:

- `clientConfig` pointing to the service/URL and trusted CA.
- `rules`, `namespaceSelector`, `objectSelector`, `matchConditions`, or `matchPolicy` depending on version/config.
- `timeoutSeconds` and `failurePolicy`.
- `sideEffects` so the API server knows whether `dryRun` is safely supported.

**`failurePolicy: Fail`** generally causes matching requests to be rejected if the webhook fails or times out; **`Ignore`** can allow requests past a failing webhook, though other RBAC/admission/validation layers are not automatically skipped. Both involve an **availability vs. policy enforcement** trade-off; never switch from Fail to Ignore in production just to "get the API working again" without assessing risk.

## 7. Reading Errors at the Right Layer: 401, 403, 422, and Others

### 7.1. Why Can the Same `403` Have Two Completely Different Causes?

First example, `403` from RBAC:

```text
User "system:serviceaccount:orders:report-reader"
cannot list resource "secrets" in API group "" in namespace "orders"
```

Second example, `403` from Pod Security Admission:

```text
pods "unsafe" is forbidden: violates PodSecurity "restricted": ...
```

Both are "Forbidden", yet the fixes are completely different:

- RBAC: review identity, Role/RoleBinding/authorizer. If business logic does not require reading Secrets, **do not grant more permissions**; that error is the intended security outcome.
- PSA: fix the Pod's securityContext, volume types, capabilities, and privilege settings to satisfy policy. **Do not broaden RoleBindings to fix PSA errors**.

A validating webhook or quota can also produce a `Forbidden` message. **Read the exact `Status.message`, reason, resource/operation, Events, and audit logs** rather than acting on the status code alone.

### 7.2. Symptom Classification Table

| Symptom | Layer to Check First | Investigation Hints |
| --- | --- | --- |
| TLS `certificate signed by unknown authority` / SAN mismatch | Transport/TLS | CA/server hostname, kubeconfig, API endpoint |
| `401 Unauthorized` | Authentication | Expired token, wrong audience/issuer, untrusted client cert |
| `403 ... cannot list ... secrets` | Authorization | RBAC/authorizer, user/groups, namespace, verb/resource |
| `403 ... violates PodSecurity` | Admission | Namespace PSA labels, Pod securityContext, volumes/capabilities |
| `403 ... exceeded quota` | Admission/ResourceQuota | Namespace quota, usage, resource requests |
| `failed calling webhook` | Admission infrastructure | Webhook service, CA, timeout, failurePolicy, availability |
| `400 BadRequest` | Request parsing/protocol/validation | Syntax, field/value, API version |
| `422 Invalid / Unprocessable Entity` | API object validation | Required fields, immutable fields, field constraints |
| `409 Conflict` | API concurrency/ownership | resourceVersion, optimistic concurrency, apply conflicts |
| `429 Too Many Requests` | API flow control/quotas depending on context | Client burst, APF, retry/backoff |
| `404 NotFound` | API/resource path/scope | Namespace, name, non-existent API group/resource |
| `kubectl apply` succeeded, Pod Pending | Controller/scheduler/kubelet | Requests, taints, PVC, image, scheduling events |

**Note on 401/403:** when the API server enables anonymous authentication, unauthenticated requests without credentials may be assigned identity `system:anonymous` and **denied at authorization with 403**, rather than receiving 401 right at authentication. Actual responses depend on configuration; never infer exclusively from the status code.

### 7.3. A Request Can Be Rejected Even After User SSO Login

Successfully logging into an identity provider only proves the external system authenticated the credentials. Kube-apiserver must still:

1. Trust the token via issuer, signature, audience, expiration, and claim mappings.
2. Derive the exact `username/groups` referenced by RBAC.
3. Have a RoleBinding/ClusterRoleBinding/authorizer permitting the verb/resource.
4. Have admission policies accepting the object if it is a write operation.

SSO can be completely healthy while kubeconfig uses an expired token or an unexpected group claim. Do not alter admission to resolve a token-mapping issue.

## 8. End-to-End Example: One Identity Calling Two Resources and Attempting Pod Creation

Suppose ServiceAccount `system:serviceaccount:reports:report-reader` has a Role for `get/list/watch pods` in namespace `reports`. Expected outcomes:

| API Request | Authentication | Authorization | Admission | Expected Outcome |
| --- | --- | --- | --- | --- |
| `GET /api/v1/namespaces/reports/pods` | Valid token → ServiceAccount identified | `list pods` permitted | GET bypasses normal admission | **200 OK**, Pod list |
| `GET /api/v1/namespaces/reports/secrets` | Same token | `list secrets` not granted | Does not reach admission | **403 Forbidden** |
| `POST /api/v1/namespaces/reports/pods` | Same token | `create pods` not granted | Does not reach admission | **403 Forbidden** |
| Another user with `create pods` creates a privileged Pod in a PSA restricted namespace | Authentication succeeds | `create pods` permitted | PSA detects violation | **Rejected**, typically 403 |
| User has `get pods`, but backend container is not Ready | Authentication succeeds | Reading Pod permitted | Unrelated | **200 OK**, still shows Pod Pending |

You cannot deduce the true state of all requests from a single RoleBinding if the identity also holds permissions via other bindings/authorizers. In an **isolated lab namespace**, we create a fresh ServiceAccount and narrow Role to conduct a controlled experiment.

### 8.1. Visualizing the Three Barriers

```mermaid
flowchart LR
    U["Credential / token"] --> I{"Who?"}
    I -->|ServiceAccount| A{"Verb/resource permitted?"}
    A -->|list pods| OK["Read Pods"]
    A -->|list secrets: unauthorized| DENY["403 RBAC"]
    A -->|create pods: authorized for another user| V{"Object meets policy?"}
    V -->|Privileged Pod in restricted namespace| PS["403 Pod Security Admission"]
    V -->|Valid| P["Persist Pod, scheduler/kubelet handle next"]
```

A good verification practice includes both **positive tests** (reading Pods succeeds) and **negative tests** (reading Secrets fails, privileged Pods are blocked by admission). Checking only permitted requests fails to prove that policies reject what should be rejected.

## 9. Lab: Read-Only ServiceAccount + RBAC + Pod Security Admission

### 9.1. Scope and Mandatory Conditions

The lab creates a **dedicated namespace `auth-flow-lab`** with Pod Security Admission at `restricted` level, a ServiceAccount permitted only to `get/list/watch pods`, a corresponding RoleBinding, and **a Python client Pod**:

- The Pod uses a **real projected ServiceAccount token**; Python reads the token only in memory, sends it over HTTPS using the cluster CA, and **never writes/prints the token**.
- The Pod calls the `list pods` API in the lab namespace, expecting **HTTP 200**.
- The same Pod calls `list secrets` in the lab namespace, expecting **HTTP 403** because the ServiceAccount lacks that permission.
- A user with `create pods` permission can test a **server-side dry-run** with a privileged Pod manifest, expecting `restricted` admission to reject it **without creating an actual Pod**.

Run only on **kind/minikube or an approved lab cluster**. Do not create ClusterRoleBindings, do not enable `cluster-admin`, do not read production Secrets, do not print tokens, and do not edit cluster-wide kube-apiserver, RBAC/PSA/webhook configurations.

**Validity conditions:** the authn/authz test is meaningful when the API server, Kubernetes DNS/Service, and CA mount work, and no other policy grants broad permissions to new ServiceAccounts. The admission test is meaningful when **Pod Security Admission is enforcing `enforce: restricted`** and the identity running `kubectl` has permission to create Pods in the lab namespace. If any condition is missing, document the limitation instead of loosening policies to force results.

### 9.2. Context and RBAC Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
kubectl --context LAB_CONTEXT auth can-i create serviceaccounts -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create roles -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create rolebindings -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create pods -n auth-flow-lab
```

Replace `LAB_CONTEXT` with your verified real context. If the namespace already exists and is used by another team, **do not overwrite or delete it**; choose another name and replace it consistently across manifests, Python code, URLs, and commands.

If `auth can-i` returns `no`, stop at the step requiring that permission or ask for a properly scoped lab environment. **Never grant impersonate or cluster-admin** just to finish the lesson.

### 9.3. Lab Manifest: Namespace, ServiceAccount, Role/RoleBinding, and Pod

Save the following as `identity-api-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: auth-flow-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-observer
  namespace: auth-flow-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: auth-flow-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-pod-observer-read-pods
  namespace: auth-flow-lab
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: auth-flow-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
---
apiVersion: v1
kind: Pod
metadata:
  name: api-auth-probe
  namespace: auth-flow-lab
  labels:
    app: api-auth-probe
spec:
  serviceAccountName: pod-observer
  automountServiceAccountToken: true
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import ssl
          import time
          from pathlib import Path
          from urllib import error, request

          api = "https://kubernetes.default.svc"
          token_path = Path("/var/run/secrets/kubernetes.io/serviceaccount/token")
          ca_path = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
          token = token_path.read_text(encoding="utf-8").strip()
          context = ssl.create_default_context(cafile=ca_path)

          for resource in ("pods", "secrets"):
              path = "/api/v1/namespaces/auth-flow-lab/" + resource
              req = request.Request(
                  api + path,
                  headers={"Authorization": "Bearer " + token},
                  method="GET",
              )
              try:
                  with request.urlopen(req, context=context, timeout=8) as resp:
                      print("GET " + resource + ": HTTP " + str(resp.status), flush=True)
              except error.HTTPError as exc:
                  print("GET " + resource + ": HTTP " + str(exc.code), flush=True)
              except Exception as exc:
                  print("GET " + resource + ": transport or TLS error "
                        + type(exc).__name__, flush=True)

          print("No token, response body, or Secret data printed.", flush=True)
          time.sleep(1800)
      resources:
        requests:
          cpu: 25m
          memory: 48Mi
        limits:
          cpu: 150m
          memory: 192Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Security decisions explained:**

- The Role only grants `get/list/watch pods` in `auth-flow-lab`; it **does not** include `list secrets` or cluster-wide permissions.
- The ServiceAccount sets `automountServiceAccountToken: false` **as the ServiceAccount default**, while the test Pod **explicitly overrides it to `true`** because this Pod's job is calling the Kubernetes API. Other Pods using the same ServiceAccount without overriding will not auto-mount tokens.
- Projected token/CA are supplied by Kubernetes via the Pod's default ServiceAccount volume mechanism if supported by cluster config. Python neither prints nor writes the token to logs; it uses the token in the request header over an HTTPS connection **verifying the CA**.
- The code only sends **GET** to two collections in the lab namespace. It **does not read response bodies**, retrieve Secret data, or send write requests.
- The Pod runs non-root, `readOnlyRootFilesystem`, seccomp RuntimeDefault, dropped capabilities, no privilege escalation, and no hostNetwork/hostPath/privileged flags. Pod Security `restricted` should accept this configuration unless additional custom cluster policies apply.
- `python:3.12-alpine` is used only because the standard library includes `ssl` and `urllib`; in production, pin image digests, scan for vulnerabilities, and use images approved by your organization's registry.
- `time.sleep(1800)` keeps the Pod alive long enough to read logs. **No secrets are placed in command/args**: the token is read only at runtime, so it never appears in the Pod spec.

If the namespace has a default-deny egress NetworkPolicy, Python might not reach `kubernetes.default.svc` or DNS resolvers; in that case, a transport error does not prove authentication failed. Inspect policies and network paths within scope first.

### 9.4. Apply and Inspect Created Identities and Rules

```bash
kubectl --context LAB_CONTEXT apply -f identity-api-lab.yaml
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  describe role read-pods-only
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  describe rolebinding allow-pod-observer-read-pods
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  wait --for=condition=Ready pod/api-auth-probe --timeout=180s
```

Expect Pod `api-auth-probe` to become Running/Ready after the image pulls and Python starts. If the Pod is Pending or fails PodSecurity, inspect `describe pod`/Events and registry/runtime policies first. Do not enable privileged mode or alter PSA to make the Pod run.

### 9.5. Check Authentication + Authorization Results

```bash
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  logs pod/api-auth-probe -c client --tail=30
```

Expected output in a lab cluster without unexpectedly broad permissions:

```text
GET pods: HTTP 200
GET secrets: HTTP 403
No token, response body, or Secret data printed.
```

Analysis:

1. **GET pods: 200:** TLS/CA and bearer credential sufficed for the API server to authenticate the identity, and authorization for `list pods` was granted in the lab namespace.
2. **GET secrets: 403:** same credential, yet the Role does not permit `list secrets`. The system is **denying as intended**.
3. Both requests are **GET**, not a Pod creation case hitting admission. The difference lies in the **resource/verb** evaluated by authorization.

If `GET pods` returns `403`, inspect the Role/Binding/ServiceAccount token and extra policies. If `GET secrets` returns `200`, **do not print the response body**; immediately investigate other bindings/authorizers granting unexpected access to the ServiceAccount, as that exceeds the intended lab scope.

### 9.6. Compare Kubeconfig Permissions vs. ServiceAccount Permissions

```bash
kubectl --context LAB_CONTEXT auth can-i list pods -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i list secrets -n auth-flow-lab
kubectl --context LAB_CONTEXT -n auth-flow-lab get pod api-auth-probe \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl --context LAB_CONTEXT -n auth-flow-lab get rolebinding \
  allow-pod-observer-read-pods -o yaml
```

The two `auth can-i` commands here check the **person running kubectl**, so they may easily return `yes` while Python inside the Pod is denied `list secrets`. These are **two different identities**, not a contradiction.

Do not run `kubectl create token pod-observer` and print the token to the screen to "verify" during the lab; the Pod already has a projected token and sends requests safely.

### 9.7. Admission: Server-Side Dry-Run of a Forbidden `privileged` Pod

Create a local file `psa-denied-pod.yaml` **strictly for dry-run**, without applying a real Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-denied-example
  namespace: auth-flow-lab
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
      command: ["/bin/sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Verification commands:

```bash
kubectl --context LAB_CONTEXT auth can-i create pods -n auth-flow-lab
kubectl --context LAB_CONTEXT create --dry-run=server -f psa-denied-pod.yaml
kubectl --context LAB_CONTEXT -n auth-flow-lab get pod psa-denied-example
```

**Run strictly with `--dry-run=server`.** Expected when Pod Security Admission `enforce=restricted` is active and the user has `create pods` permission:

```text
Error from server (Forbidden): ... violates PodSecurity "restricted" ...
```

Exact message details vary by Kubernetes version and policy. The final `get pod psa-denied-example` must confirm **no Pod was created by the test**. Dry-run is processed by the API server and passes through appropriate validation/admission without committing the object. Some webhooks with `sideEffects` incompatible with dry-run may raise a separate error; in that case inspect the webhook config rather than changing `failurePolicy`.

If `auth can-i create pods` returns `no`, a `403` when testing the Pod is **authorization denying earlier**, not proof that PSA is enforcing. If PSA is not enabled or is configured differently, admission results may differ from expectations; **do not switch to creating a real privileged Pod to test**.

### 9.8. Controlled Cleanup

Namespace `auth-flow-lab` contains the ServiceAccount, Role, RoleBinding, and Pod created by the lab. Delete the namespace only if **you created this dedicated namespace yourself** and it holds no one else's resources:

```bash
kubectl --context LAB_CONTEXT get namespace auth-flow-lab
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT delete namespace auth-flow-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/auth-flow-lab --timeout=180s
```

If the namespace is shared, **do not delete the Namespace**. Delete only Pod `api-auth-probe`, RoleBinding `allow-pod-observer-read-pods`, Role `read-pods-only`, and ServiceAccount `pod-observer` that you own, after verifying ownership.

The lab does not modify ClusterRoleBindings, webhook configurations, control plane, APIService, Pod Security Admission plugin, or real users' RBAC. Local YAML files are not deleted by the Kubernetes commands above.

## 10. Practical Diagnostics by Layer

### 10.1. When Encountering Authentication Errors

Symptoms may include:

- Expired token, audience not intended for the API server, untrusted issuer/signature.
- Kubeconfig `exec` credential plugin failing login or returning expired credentials.
- Expired client cert, client cert CA not trusted by the API server.
- Token used against a different cluster than the one that issued it.
- TLS connection failing because the client does not trust the server CA or server hostname mismatches.

**Diagnostic path:** verify context/server URL, system time, credential source/identity provider, CA, and TLS. Never paste full tokens/certificate keys into chat or tickets; never disable TLS validation to hide errors.

### 10.2. When Encountering RBAC Errors

Example:

```text
Error from server (Forbidden): pods is forbidden:
User "system:serviceaccount:auth-flow-lab:pod-observer"
cannot list resource "pods" in API group "" in the namespace "other-namespace"
```

The lab ServiceAccount has a RoleBinding **only in `auth-flow-lab`**. Requests to `other-namespace` are rightly denied unless other permissions exist. Verify subject namespace, RoleBinding namespace, roleRef, verbs, and API groups/subresources.

If an operator needs `watch pods` but only has `list pods`, `watch` requests can be denied. If DevOps has `get pods` without `pods/log`, `kubectl logs` can return 403 even though `kubectl get pods` succeeds.

### 10.3. When Encountering Admission Errors

Example webhook rejection due to unapproved image registry:

```text
admission webhook "...example..." denied the request: unapproved image registry
```

The resolution path differs from RBAC:

1. Determine whether the request already passed authorization.
2. Read the admission policy/webhook name, kind, and targeted operation.
3. Compare the object manifest before and after defaulting/mutation if possible using server-side dry-run.
4. Fix image/labels/securityContext/resources per organizational policy.
5. If a webhook times out, inspect the webhook's Service/EndpointSlice, TLS CA, timeout, and failurePolicy with platform-team permissions.

Do not grant `cluster-admin` to bypass validating admission. High RBAC privileges **do not automatically exempt objects from all admission policies**; any exemptions depend on policy/control plane configuration and must be governed.

### 10.4. When the Request Succeeds, Yet the Workload Still Does Not Run

If `kubectl create -f deployment.yaml` succeeds but Pods remain Pending:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployments,replicasets,pods
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Investigate **scheduler, CPU/memory requests, taints/tolerations, image pull, Pod Security, PVC, and kubelet** rather than repeatedly changing RBAC. A workload accepted by the API server still has asynchronous work ahead before becoming Ready.

## 11. Auditing, Observability, and Least Privilege in Production

### 11.1. Why Are Audit Logs Needed?

Kubernetes audit can record stages such as `RequestReceived`, `ResponseStarted`, `ResponseComplete`, or `Panic` per audit policy. Depending on configured audit levels, logs can include:

- Authenticated `user.username` and `user.groups`.
- Verb, request URI, API group/resource, namespace/name.
- Timestamp and `responseStatus.code`.
- Annotations related to authorization/admission depending on configuration and implementation.

**Not every cluster enables the same audit policy**, and not every stage/field appears in logs. Audit logs can contain sensitive data: do not enable `RequestResponse` level broadly for Secrets/tokens or export raw audit logs to unprotected locations.

A 403 audit record can pinpoint the exact user, namespace/resource, and denial message; however, if auditing is not enabled or a webhook timed out, API Events/controller logs per runbook are still needed.

### 11.2. Identity Security Checklist

| Item to Check | Safe Practice |
| --- | --- |
| **User credentials** | Use SSO/OIDC or short-lived, rotated client credentials; never share kubeconfigs containing secrets |
| **ServiceAccount** | Dedicated identity per workload when needed; avoid broad permissions on the default SA |
| **Token mounting** | `automountServiceAccountToken: false` for Pods not calling the API; use projected/bound tokens when needed |
| **RBAC** | Grant minimal verbs/resources/namespaces; separate `pods/log`, `pods/exec`, `secrets` |
| **Bindings** | Verify subject, roleRef, namespace; avoid unnecessary broad ClusterRoleBindings |
| **Impersonation** | Restrict `impersonate` permissions; never use to circumvent real controls |
| **Admission** | Enforce PSA restricted where appropriate, quotas/LimitRanges, approved validating policies/webhooks |
| **Webhook resilience** | TLS, service availability, timeouts, failurePolicy, monitoring, and blast radius |
| **Audit** | Record critical API changes and access denials under data protection policies |
| **Workload** | Separate API authorization from Pod scheduling/readiness/data-plane authorization |

### 11.3. High Privileges Inside a Namespace Are Also Dangerous

Even without a ClusterRoleBinding, a subject permitted to create/modify Pods, Deployments, or RoleBindings in a namespace can exert significant impact within that namespace. Specifically:

- Creating workloads running with high-privilege ServiceAccounts.
- Mounting or consuming Secrets/configurations in the namespace.
- Altering images, entrypoints, commands, or volumes to read application data.
- Modifying NetworkPolicies/Services/Ingress/Gateway routes if granted corresponding permissions.
- Abusing `pods/exec` into critical service Pods.

Therefore, **namespace scope does not automatically make all permissions safe**. Design RBAC, Pod Security Admission, image policies, ServiceAccount assignment, secrets management, NetworkPolicy, and auditing as complementary layers of defense.

### 11.4. Protecting Webhooks/Admission from Cascading Failures

An admission webhook serving multiple namespaces can become a dependency for workload creation/updates. If the webhook goes down with `failurePolicy: Fail`, many deployments may be blocked. Design should include:

- Appropriate HA/availability, sensible timeouts, controlled TLS/CA rotation.
- Narrow matching scopes, avoiding unnecessary resources/namespaces.
- Monitoring admission error rate/latency and alerting before webhook rollouts.
- Server-side dry-run and staging tests, with rollback plans.
- Reviewing policy changes so required controllers are not inadvertently blocked.

**Do not resolve a failing webhook by switching `failurePolicy: Ignore` in production without security approval and a recovery plan.**

## 12. Common Scenarios and Layer-Accurate Solutions

### 12.1. "`kubectl get pods` works, but `kubectl logs` reports Forbidden"

`get pods` and `get pods/log` are **two different permission checks**. Read the error message, inspect Role rules, and assess actual need. If the role requires viewing logs, grant `get pods/log` in the needed namespace/subject—do not open `resources: ["*"]` just for one subresource.

### 12.2. "OIDC login succeeded, yet every request returns 403"

The API server may have authenticated the username, while the RoleBinding fails to reference the exact user/group claim, or lacks permissions in the target namespace/resource. Inspect identity mapping and RBAC rather than trying to create a Kubernetes User object (Kubernetes has no standard User API object).

### 12.3. "ServiceAccount token is valid, yet reading Secrets is forbidden"

This may be the **intended behavior** of least privilege. Do not add Secret permissions unless the application genuinely requires them. If an app needs a specific Secret, prefer a proper delivery design with scoped Secret RBAC and policy; avoid namespace-wide `list secrets` just to read one value.

### 12.4. "Already `cluster-admin`, yet the Pod still violates restricted policy"

High RBAC privileges permit submitting the Pod creation request to admission, **without automatically making PSA/webhooks bypass policy**. Fix the Pod's securityContext/container capabilities/volume types to comply rather than relaxing Pod Security Admission to legitimize unneeded privileges.

### 12.5. "Server-side dry-run failed, while client-side dry-run passed"

`--dry-run=client` processes mostly client-side within the tool and does not run full API server authorization/admission/validation. `--dry-run=server` sends the request to the API server to apply those checks without persisting the object when webhooks support dry-run. Choose server-side when testing real policies; do not treat the two as equivalent.

### 12.6. "New Pod has no token even though the ServiceAccount exists"

The Pod or ServiceAccount may specify `automountServiceAccountToken: false`, or token projection/mounting failed. Inspect the Pod spec/ServiceAccount and Events. Enable automount only for workloads **genuinely needing API access**; do not enable it globally to fix one Pod.

### 12.7. "Kubeconfig uses the wrong context, command reports Forbidden"

The context points to a different cluster or different user credentials, so the API server evaluates a different identity/permissions. Always run `kubectl config get-contexts` and pass `--context`/`-n` explicitly before risky operations. Do not create a RoleBinding in the wrong cluster to match an accidentally sent command.

### 12.8. "Namespace has a quota; Deployment creation succeeds, yet Pods are not created"

The Deployment creation request can be accepted by the API server, while the ReplicaSet controller creating Pods afterward hits quota/admission/scheduling and emits Events. Read ReplicaSet/Pod events, quotas, and resulting objects. **Admission is evaluated per API request**, with no guarantee that future controller requests will also be accepted.

### 12.9. "A validating webhook timeout blocks multiple teams from deploying"

If the webhook is broadly scoped and fail-closed, many resource write requests can be blocked. Diagnose the webhook backend/Service/EndpointSlice/TLS/network and audit logs per platform permissions. Do not hastily disable the entire policy.

### 12.10. "API reads Pods fine, yet HTTP calls to the Service return 503"

Kubernetes API RBAC only governs **permissions against the Kubernetes API**, not HTTP authorization or application health behind a Service. Inspect Service selectors, EndpointSlices, Pod readiness, gateway/ingress, networking, and the app as a separate chain.

## 13. Ordered Runbook: Check Identity, Permissions, Admission, Then Workload

### 13.1. Start by Establishing Scope Facts

1. **Context/cluster:** are the API server URL and context right? Which cluster did the request hit?
2. **Namespace/resource:** what are the API group, kind, name, subresource, and RBAC verb?
3. **Credential/identity:** which service account or kubeconfig user entry? Is the token/cert valid?
4. **HTTP status and message:** 401, 403 from RBAC, 403 from admission, 422 schema, or something else?
5. **Relevant policies:** Roles/Bindings or ClusterRoles/Bindings, PSA labels, ResourceQuotas, LimitRanges, webhooks.
6. **Desired state and outcome:** was the object persisted? How far did controllers/scheduler/kubelet progress?
7. **Recovery evidence:** retry the exact scoped operation with appropriate credentials; check audit/Events, not just "kubectl apply succeeded".

### 13.2. Commands to Gather First

The commands below are **templates only**; substitute names within an authorized environment:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT auth can-i get pods -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i get pods/log -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i list secrets -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas,limitranges
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Whether a user has sufficient permission to run all the `get` commands above depends on RBAC. If `Forbidden`, note the exact missing resource/verb; ask someone with properly scoped read access to provide needed outputs—**never open cluster-wide RBAC for a debug command**.

### 13.3. When Validating a New Manifest

For a manifest containing no secrets and verified to target a safe namespace:

```bash
kubectl --context LAB_CONTEXT create --dry-run=server -f manifest.yaml
```

This requires permission to create the corresponding resource and may be blocked by admission; it **does not persist the resource** when dry-run is supported. It tests API-level authorization/admission/validation, but does not simulate Pod scheduling, CNI networking, image pulls, or application readiness after actual creation.

### 13.4. When Changing RBAC or Admission Policies

Follow change control:

- Identify subject, resource, verb, namespace, and real business need; avoid wildcards unless strictly justified.
- Review all existing bindings: adding a "narrow" Role does not revoke broad permissions granted elsewhere.
- Manage policies as code, peer-review, and run positive/negative tests in lab/staging.
- For admission webhooks, evaluate `timeoutSeconds`, `failurePolicy`, `sideEffects`, and scope selectors.
- Verify audit logs and metrics post-change, maintain a rollback plan, and avoid touching control-plane components broader than the issue at hand.
- For ServiceAccount tokens, limit audience/lifetime, avoid keeping unneeded tokens, and handle exposed credentials per runbook.

## 14. Self-Check Questions and Summary

1. **Which step answers "who sent the request"?** Authentication.
2. **Which step decides whether a ServiceAccount can `list secrets`?** Authorization, typically RBAC.
3. **Which step usually blocks a `privileged` Pod in a namespace enforcing restricted?** Pod Security Admission.
4. **Does a valid ServiceAccount token automatically grant all permissions?** No. The token proves identity; permissions are determined by authorizers.
5. **Do `kubectl get pods` and `kubectl logs` require the same RBAC resource?** No. `pods` differs from `pods/log`.
6. **Is `kubectl exec` automatically permitted by `get pods`?** No. `pods/exec` has its own permission, typically `create`.
7. **Does a RoleBinding in namespace A grant permission to read Pods in namespace B?** No, if it is only namespaced permissions of a Role/ClusterRole bound via RoleBinding A.
8. **Can a RoleBinding reference a ClusterRole?** Yes. Its namespaced permissions are then limited to the binding's namespace.
9. **Does adding a low-privilege RoleBinding revoke broad permissions held by a subject?** No. RBAC allow rules accumulate across bindings.
10. **Does a username need a Kubernetes User resource created before attaching a RoleBinding?** No standard User API object exists; identity comes from an authenticator.
11. **Is `users[].name` in kubeconfig the username authenticated by the API server?** Not necessarily; it is a client-side alias.
12. **Should a Pod that does not need the Kubernetes API automount a token?** Typically no; use `automountServiceAccountToken: false`.
13. **Should a ServiceAccount token be printed into debug logs to inspect permissions?** No. It is a sensitive bearer credential.
14. **If the API server allows anonymous authentication, does a tokenless request always return 401?** No. It can enter authorization as `system:anonymous` and receive 403.
15. **Does `403 Forbidden` always mean RBAC denied it?** No. PSA, quotas, or validating webhooks can also deny requests.
16. **Does RBAC permitting `create pods` bypass validating admission?** No.
17. **Is admission the primary mechanism to block `GET /secrets`?** No; authorization is required.
18. **How does mutating admission differ from validating admission?** Mutating can modify the evaluated object; validating inspects and allows or rejects it.
19. **Do LimitRange and ResourceQuota serve the same purpose?** No. LimitRange focuses on per-object resource defaults/bounds; ResourceQuota caps total usage per namespace.
20. **Does webhook `failurePolicy: Ignore` mean RBAC is skipped?** No. It only affects how errors from that specific webhook are handled per configuration.
21. **Does server-side dry-run actually send the request to kube-apiserver?** Yes, without persisting the object when dry-run is supported; unlike client-side.
22. **If Deployment creation succeeds, does that guarantee Pods are immediately running?** No. Controllers, scheduler, kubelet, and admission on subsequent requests are still involved.
23. **In the lab, why does reading Pods succeed while reading Secrets returns 403?** The Role only grants `get/list/watch pods`, not `list secrets`.
24. **If a Pod using a ServiceAccount is blocked by RBAC, should you grant cluster-admin to debug?** No; inspect resource/verb/scope and grant minimal permissions if genuinely required.
25. **What is the role of audit logs?** Recording evidence of identity, operation, status/trace per audit policy for investigation and monitoring; sensitive data must be protected.
26. **If PSA `restricted` rejects a privileged Pod in dry-run, does that prove the Pod will run once privileged is removed?** No. That is only one admission check; image, scheduling, volumes, networking, and readiness still apply.

### Pre-Conclusion Checklist Before Calling an API Request "Allowed"

| Check | Question |
| --- | --- |
| **Cluster/TLS** | Are kubeconfig context/API endpoint right and TLS server verification healthy? |
| **Authentication** | Do token/cert/OIDC mappings match issuer, audience, expiry, user/groups? |
| **Authorization** | Are verb, API group, resource/subresource, namespace, and binding right? |
| **Permission Scope** | RoleBinding or ClusterRoleBinding? Are wildcards or other bindings expanding access? |
| **Admission** | Which PSA/LimitRange/ResourceQuota/webhook/policy evaluates this operation? |
| **Validation** | Are schema/API version, immutable fields, resourceVersion, and constraints valid? |
| **Persistence** | Did the API server persist the object, or was it only a dry-run? |
| **Reconciliation** | Have controllers/scheduler/kubelet turned desired state into Ready Pods/Services? |
| **Audit & Security** | Is the request traceable, free of leaked tokens/Secrets, and are permission changes reviewed? |

### Key Takeaways

- **Authentication = identity**, **authorization = permissions**, **admission = control over already-authorized requests/objects**. These are separate boundaries that cannot substitute for one another.
- **A kubeconfig user alias is not a User API resource**; a ServiceAccount is a namespaced workload identity whose tokens must be protected.
- **Roles/ClusterRoles describe rules; RoleBindings/ClusterRoleBindings grant rules to subjects by scope**. `pods`, `pods/log`, and `pods/exec` are distinct permissions.
- **Standard RBAC grants additive allows**, with no "deny Role" to override permissions from other bindings.
- **PSA, quotas, and admission webhooks can reject a request already permitted by RBAC**; do not diagnose every 403 as a RoleBinding error.
- **GET/LIST/WATCH usually do not pass through admission like CREATE/UPDATE**; protect read access with authorization and appropriate security mechanisms.
- **API apply success is not workload Ready**: controller reconciliation, scheduling, image/volume/network setup, and readiness remain.
- **Safe operations:** least privilege, short-lived projected tokens, never printing Secrets, server-side dry-run in lab environments, auditing, and controlled changes.

When investigating Kubernetes API issues, always ask questions in order: **"Who does the API server believe this is?", "Is that identity permitted to perform this operation?", "Is this object accepted by admission policies?", and "Once persisted, has the workload actually reached desired state?"**. Answering each question separately pinpoints the exact failure layer, avoids unnecessary privilege escalation, and keeps the cluster secure.
