# Distinguishing User Identities from Workload ServiceAccounts

> **Chapter: Identity and Authentication.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: understand Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practice deploying, updating, monitoring, and troubleshooting workloads on a cluster according to the principles of **desired state** and **safe operations**. Focus: both **human identities** and **workload ServiceAccounts** can be authenticated by the API server, but they differ in identity source, credential issuance, lifecycle, scope, and authorization.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user identities** (employees, admins, external CI accounts) from **ServiceAccounts** managed by Kubernetes per namespace.
2. Explain the chain **authentication → authorization → admission → execution**, understanding why successful authentication does not equate to permission to perform an action.
3. Read a `kubeconfig` at a structural level and explain certificates, bearer tokens, and OIDC/exec credential plugins; avoid confusing the `users:` entry in kubeconfig with a `User` object in the Kubernetes API.
4. State how a ServiceAccount is identified in the form `system:serviceaccount:<namespace>:<name>`, the groups `system:serviceaccounts` and `system:serviceaccounts:<namespace>`, and the role of `serviceAccountName` in a Pod.
5. Understand that modern ServiceAccount tokens are typically **projected, time-bound, and audience-scoped**, issued by the API server via TokenRequest; distinguish them from legacy long-lived Secret-based tokens.
6. Design least-privilege RBAC using Role/RoleBinding/ClusterRole/ClusterRoleBinding, avoiding granting `cluster-admin` or confusing namespace-scoped permissions with cluster-wide permissions.
7. Control automatic token mounting using `automountServiceAccountToken`, knowing when a workload needs a token and when it does not.
8. Practice a lab with two ServiceAccounts: one SA allowed to `list pods` in a namespace, and one SA without that permission; compare `HTTP 200/403` responses **without printing the token**.
9. Diagnose `401 Unauthorized`, `403 Forbidden`, audience/issuer/certificate errors, expired tokens, replaced Pods, or RBAC attached to the wrong subject.
10. Distinguish Kubernetes ServiceAccounts from cloud workload identity, application authentication, NetworkPolicy, and regular Services.

## 1. Mental Model: Who Is Sending Requests to the Kubernetes API?

In a cluster, many principals call the API server:

- **Operators** use `kubectl` to inspect Pods, deploy Deployments, check logs, or update NetworkPolicies.
- **GitOps controllers** synchronize manifests according to granted permissions.
- **Applications inside Pods** call the Kubernetes API to watch ConfigMaps, list Pods, or update Leases when genuinely needed.
- **Controllers and control plane components** reconcile desired state.
- **Kubelets/nodes** call the API using their own identities, not always using the ServiceAccount of an arbitrary Pod.

The same action "`GET /api/v1/namespaces/team-a/pods`" could be sent by **employee A** or **ServiceAccount team-a/reader**. The API server does not rely on a Pod name or request IP to grant permissions by default. It must authenticate the credentials, construct subject information, and evaluate authorization accordingly.

```mermaid
flowchart LR
    HUMAN["User / kubectl<br/>OIDC, client cert, exec plugin"] --> API["Kubernetes API server"]
    POD["Pod workload<br/>ServiceAccount token"] --> API
    API --> AUTHN["Authentication<br/>Verify identity"]
    AUTHN --> AUTHZ["Authorization<br/>RBAC / configured mechanism"]
    AUTHZ --> ADMIT["Admission<br/>validate / mutate request"]
    ADMIT --> OBJECT["API object / controller<br/>reconcile desired state"]
```

**Authentication answers "Who are you?"**  
**Authorization answers "Is that identity allowed to do this?"**  
**Admission evaluates/modifies a specific request against policies** after appropriate authn/authz, especially for write operations. Do not assume that a ServiceAccount with a valid token has permission to read all Secrets or create Deployments.

### 1.1 A Valid Identity Is Not an Unlimited Pass

| Scenario | Authentication | Authorization | Typical Result |
|---|---|---|---|
| User has a valid OIDC token, granted `get pods` via RoleBinding | Succeeds | Allows `get` within appropriate scope | API returns the resource if it exists. |
| ServiceAccount has a valid projected token, but lacks `list pods` permission | Succeeds | Denies `list pods` | **403 Forbidden**. |
| Token is expired or not accepted by the API server | Fails | No matching authenticated subject | Usually **401 Unauthorized**, depending on anonymous/authn config and response. |
| User has permission to create Pods, but admission policy rejects the image | Succeeds | Permitted to create Pod | Request is still rejected at admission. |
| HPA controller is allowed to edit scale target | Succeeds as controller identity | Permitted to update/patch `scale` | Desired replicas change; actual Pods still depend on the scheduler. |

**401 and 403 are not absolute rules for every proxy/cluster**: the API server may allow anonymous authentication, an upstream proxy may alter status codes, or another auth layer may intervene. Always inspect the **message, audit logs, and request path** when diagnosing.

## 2. Comparison Table: User Identities vs. ServiceAccounts

| Aspect | User Identity (human / external identity) | Kubernetes Workload ServiceAccount |
|---|---|---|
| Common principals | Employees, SREs, admins, CI systems with identities external to the cluster. | Pods/Jobs/Deployment controllers or workloads that need to call the Kubernetes API. |
| Identity source | IdP/OIDC, client certificate, webhook, authenticating proxy, or cluster-configured integration. | API object `ServiceAccount` existing **within a namespace**. |
| Is there a native `User` API object created via YAML? | **No** standard `User` API object created with `kubectl create user`. | **Yes**: `apiVersion: v1`, `kind: ServiceAccount`. |
| Name scope | Username/UID/groups returned by the authenticator; not bound to a single namespace just by "user name". | Name lives inside a namespace, e.g., `reader` in `team-a` differs from `reader` in `team-b`. |
| Typical API username format | E.g., OIDC `alice@example.org` or specific issuer/subject mapping; no single fixed format. | `system:serviceaccount:team-a:reader`. |
| Groups | Groups from IdP/cert/authenticator; typically includes `system:authenticated` after authentication. | `system:serviceaccounts`, `system:serviceaccounts:team-a`, `system:authenticated` in standard models. |
| Credential | IdP token, client cert, plugin fetching short-lived credentials, or other mechanisms. | Projected token (typically JWT) issued via Kubernetes TokenRequest, with audience/expiration/binding. |
| Where are credentials typically located? | In kubeconfig/credential helper; static tokens should not be embedded in Git. | Token is mounted into the Pod if automount is enabled or an appropriate projected volume is declared. |
| Lifecycle | Managed by IdP, CA, organization, and account lifecycle; access can be revoked when staff leave. | Tied to the namespaced SA; tokens/projected tokens have expiry, can be bound to a Pod, and become invalid when the bound object is deleted. |
| RBAC | RoleBinding/ClusterRoleBinding references subject `User` or `Group`. | RoleBinding/ClusterRoleBinding references subject `ServiceAccount` or an appropriate SA group. |
| Default permissions | Depends on cluster/RBAC config and identity groups. | Usually very restricted; **does not have admin privileges by default** just because a Pod has a token. |
| Purpose | API access for human work or governed external accounts. | API access from workloads with least privilege, isolated per app/controller. |
| Primary risks | Leaked token/cert, stale offboarding, overly broad group bindings. | Token stolen via compromised container, unnecessary automounting, many Pods sharing a high-privilege SA. |

**Remember:** A ServiceAccount is also a form of **user identity in API server authentication info** in the sense of being a requester; however, it is not a "real user" with an HR employee account. Declaring `kind: ServiceAccount` does not create an OIDC account, and adding a user to kubeconfig does not create an API ServiceAccount.

## 3. User Identities: Kubernetes Typically Delegates Authentication Externally

Kubernetes does not provide a standard `User` resource for you to create users via manifests like a `Pod`. Typically, the API server is configured to accept one or more authentication methods, such as:

- **OIDC/JWT** with issuer, audience, and claim mappings to extract username/groups as configured;
- **Client certificates** trusted by an appropriate CA, mapping subjects from the certificate;
- **Authenticating proxy** with trusted identity headers as configured;
- **Webhook/token authenticator** or supported built-in identity methods;
- **Exec credential plugin** in kubeconfig fetching credentials from SSO/cloud providers at runtime.

An organization can change login policies without modifying individual Pods/ServiceAccounts. Conversely, issuing a user identity from an IdP **does not automatically grant Kubernetes API permissions**: permissions still depend on RBAC/authorizers.

### 3.1 Kubeconfig Is Not the Cluster's User Database

A `kubeconfig` file consists of client-side configuration sections:

```yaml
apiVersion: v1
kind: Config
clusters:
  - name: training-cluster
    cluster:
      server: https://api.training.example.test:6443
      certificate-authority: /path/to/cluster-ca.crt
users:
  - name: staff-session
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: staff-training
    context:
      cluster: training-cluster
      user: staff-session
      namespace: team-a
current-context: staff-training
```

This is an **illustrative structure**, not a usable kubeconfig: the address/CA/exec plugin are all placeholders. Do not download or run `approved-sso-helper` unless approved by your organization.

**Three objects in kubeconfig:**

- `clusters[]`: API server endpoint and TLS trust configuration.
- `users[]`: **how the client supplies credentials**; entry names like `staff-session` are client-side aliases and do not necessarily match the actual username the API server sees.
- `contexts[]`: pairs a cluster, a user entry, and a default namespace for kubectl.

Selecting a namespace in a context **does not** turn a user into an account belonging to that namespace or grant corresponding permissions. The default namespace only tells kubectl where to send requests if `-n` is omitted.

### 3.2 Inspecting Contexts Without Exposing Credentials

```bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
kubectl auth can-i get pods -n team-a
kubectl auth can-i list secrets -n team-a
```

`kubectl config view --minify` can display endpoint info, certificate paths, and configuration details. **Do not use `--raw` and paste the output into tickets or chat**: kubeconfig can contain credential data, including embedded certificates/keys/tokens. When sharing configurations, **strip tokens, client keys, personal certificates, and sensitive identifiers**.

### 3.3 Client Certificates: Identity Is Not a ServiceAccount

When a cluster supports client certificate authentication, the API server maps certificate contents such as Common Name and Organization according to that method. Structural example:

```text
Client certificate:
  CN = platform-operator
  O  = example-platform-team

API server (in client cert auth model):
  username ~ platform-operator
  groups   ~ example-platform-team
```

In practice, it also depends on the configured CA, certificate validity, expiry/revocation, and cluster policies. This **does not** create a ServiceAccount with an equivalent namespace/name. If the client private key leaks, anyone can impersonate the user within the certificate's scope until it is revoked/expires and the auth backend updates.

Issuing long-lived client certificates to all employees is discouraged when the organization has SSO/OIDC and better-controlled short-lived credentials.

### 3.4 OIDC: User/Groups Come from the Identity Provider

For example, a user logs in via an IdP and receives a token with subject and group claims. The API server verifies the issuer, audience, signature, expiry, and username/groups mappings according to **cluster configuration**. A RoleBinding can grant permissions to the `dev-team` group or a specific user.

**Do not assume the email in a claim is the Kubernetes username**: claim/username prefix mappings may differ. When `kubectl auth can-i` returns "no", distinguish what username/groups the user is currently recognized as versus whether the binding references them correctly. Only teams with audit/auth config access can fully inspect those details.

## 4. ServiceAccount: A Kubernetes Identity Managed per Namespace

A ServiceAccount is a namespaced API resource:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-reader
  namespace: team-a
```

From this ServiceAccount, the API server can recognize the requester under the username:

```text
system:serviceaccount:team-a:app-reader
```

Typical groups for that ServiceAccount:

```text
system:serviceaccounts
system:serviceaccounts:team-a
system:authenticated
```

**`system:...` strings carry special meaning.** Do not name external users or OIDC usernames to spoof reserved system namespaces; organizations must configure identity prefixes/claim mappings to avoid collisions. Do not grant broad permissions to the `system:serviceaccounts` group if the intent is only for one workload.

### 4.1 Two ServiceAccounts with the Same Name in Different Namespaces

| Resource | Kubernetes Requester Username | Same Identity? |
|---|---|---|
| `team-a/app-reader` | `system:serviceaccount:team-a:app-reader` | No, compared to SAs in other namespaces. |
| `team-b/app-reader` | `system:serviceaccount:team-b:app-reader` | No. |
| `team-a/default` | `system:serviceaccount:team-a:default` | Different from `team-a/app-reader`. |

Every namespace typically has a ServiceAccount named `default`. If a Pod does not specify `serviceAccountName`, Kubernetes usually assigns that namespace's `default`.

**Do not use `default` as a shared admin identity** for all applications. Create dedicated ServiceAccounts per workload or group of workloads sharing the same permissions, while reviewing both RBAC and cloud access permissions.

### 4.2 Which ServiceAccount Does a Pod Use?

In PodSpec:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: reader-pod
  namespace: team-a
spec:
  serviceAccountName: app-reader
  containers:
    - name: app
      image: registry.example.test/approved-app:1.0
```

This is only an **illustrative snippet**; the image domain is a placeholder, and production Pods also require resource requests, probes, securityContext, image digests, etc.

Key points:

- The Pod and ServiceAccount must belong to the **same namespace** for assignment via `serviceAccountName`.
- `serviceAccountName` selects the **Pod's identity** for API calls made with that credential; it does not create a RoleBinding or grant permissions on its own.
- ServiceAccounts are set under `spec.template.spec.serviceAccountName` for Deployment/DaemonSet/StatefulSet/Job templates as appropriate.
- Changing the ServiceAccount in a Pod template normally results in **new Pods** during controller rollout; do not expect to swap the identity of a running Pod in place under normal operations.
- A Pod can run multiple containers; projected ServiceAccount credentials are typically available to containers where admission mounts the corresponding token, so a **compromised sidecar can also access the same identity** if mounted.

### 4.3 ServiceAccount and Service Are Different

A `ServiceAccount` **is not** a Kubernetes `Service` (`ClusterIP/NodePort/LoadBalancer`):

| Concept | Used For | Example |
|---|---|---|
| `kind: ServiceAccount` | Workload identity calling the API. | `app-reader`. |
| `kind: Service` | Stable address for clients to reach backend Pods via DNS/network. | `api-web:8080`. |
| `serviceAccountName` | Selects requester identity in PodSpec. | `team-a/app-reader` in the Pod's namespace. |
| `Service.spec.selector` | Selects Pod endpoints for application traffic. | `app=api-web`. |

Having a ServiceAccount token **does not automatically open a network path** to kube-apiserver; NetworkPolicy, DNS, Service routing, firewalls, and TLS must still allow the connection. And a Service allowing network traffic **does not grant RBAC permissions**.

## 5. Authentication, Authorization, and Admission Are Three Separate Decisions

### 5.1 Authentication Produces Requester Info

Upon receiving an HTTPS request to the Kubernetes API, the authentication layer verifies the credential via configured methods:

- trusted client TLS certificate;
- bearer token issued by IdP/Kubernetes;
- webhook/proxy/other authenticators.

If valid, the API server obtains a corresponding **UserInfo**, typically including username, UID/groups, and extra fields depending on the authenticator. Even when authenticated, that identity may have no permissions to read any resources beyond API discovery granted by default cluster bindings.

### 5.2 Authorization Checks Verb/Resource/Scope

Example request:

```text
GET /api/v1/namespaces/team-a/pods
Requester = system:serviceaccount:team-a:app-reader

Kubernetes authorization attributes:
  resource = pods
  verb     = list
  namespace= team-a
```

RBAC Roles/RoleBindings and enabled cluster authorizers determine permissions. **"Get pods" and "list pods" are two distinct verbs**. A Role granting only `get` does not automatically grant `list`. Permission for `pods/log` is also a **different subresource** from `pods`. Similarly, `create pods` does not equate to `patch deployments/scale`.

### 5.3 Admission Evaluates Requests Even After Permission Is Granted

Suppose a ServiceAccount has `create Pod` permission, but the PodSpec uses a privileged container/hostPath forbidden by platform policy. Admission (such as Pod Security Admission or a corresponding validating webhook) can still reject the request.

Therefore:

- **Authn:** whether the token is valid.
- **Authz:** whether `create Pod` is permitted in this namespace.
- **Admission:** whether the Pod being created complies with image policies, securityContext, quotas, and other schemas.
- **Controller/runtime:** once the Pod exists, whether suitable nodes/volumes/images are available to run it.

Do not use a successful `kubectl apply` as proof that a Pod is Running, and do not conclude from an admission error that a ServiceAccount token is invalid.

## 6. RBAC: Granting Permissions to the Right Subject, in the Right Scope

Kubernetes RBAC commonly uses four resources:

| Resource | Object Scope | Role |
|---|---|---|
| **Role** | Namespaced | Set of permission rules within a namespace. |
| **ClusterRole** | Cluster-scoped | Set of permissions applicable to cluster-scoped resources or bound into a namespace/cluster as appropriate. |
| **RoleBinding** | Namespaced | Binds a Role or ClusterRole to a subject **within the RoleBinding's namespace**. |
| **ClusterRoleBinding** | Cluster-scoped | Binds a ClusterRole cluster-wide according to resource rules; can grant broad access across many namespaces. |

**A RoleBinding referencing a ClusterRole still only grants matching namespaced permissions within the RoleBinding's namespace**; it does not turn into a ClusterRoleBinding. Conversely, a ClusterRoleBinding can grant very broad access, so caution is needed with `secrets`, `pods/exec`, `serviceaccounts/token`, and `impersonate` permissions.

### 6.1 Least-Privilege Example: Read-Only Pod Metadata

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-pod-reader
  namespace: team-a
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-list-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: api-pod-reader-binding
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: api-pod-reader
    namespace: team-a
roleRef:
  kind: Role
  name: pod-list-reader
  apiGroup: rbac.authorization.k8s.io
```

Key points:

- `apiGroups: [""]` is the **core API group**, not "all API groups".
- `resources: ["pods"]` does not include `secrets`, `pods/log`, `pods/exec`, or `deployments`.
- `verbs: ["get","list"]` does not grant `create`, `update`, `patch`, or `delete`.
- The RoleBinding is in `team-a`, so Pod read permissions from this Role apply only in `team-a`.
- SA `team-a/api-pod-reader`, even with a valid token, cannot automatically list Pods in `team-b`.
- Omitting the `namespace` field on a `ServiceAccount` subject in a RoleBinding is not a good way to express cross-namespace references; specify the namespace explicitly.

### 6.2 RoleBinding for a ServiceAccount from Another Namespace

Suppose an application in namespace `build-bot` needs to list Pods in namespace `release-a`. The owner of target namespace `release-a` can create a Role/RoleBinding in `release-a` with the subject:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-build-bot-list-pods
  namespace: release-a
subjects:
  - kind: ServiceAccount
    name: pipeline-reader
    namespace: build-bot
roleRef:
  kind: Role
  name: pod-list-reader
  apiGroup: rbac.authorization.k8s.io
```

This requires the Role `release-a/pod-list-reader` to **already exist**. ServiceAccount `build-bot/pipeline-reader` does not need to move namespaces; its token still presents username `system:serviceaccount:build-bot:pipeline-reader`.

**No ReferenceGrant is needed** for an RBAC RoleBinding to reference a cross-namespace SA; ReferenceGrant is a mechanism for certain Gateway API references solving a different problem.

### 6.3 Users and Groups Are Also RBAC Subjects

A RoleBinding can bind a user/group returned by an authenticator:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: team-viewer
  namespace: team-a
subjects:
  - kind: Group
    name: example-team-viewers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: ClusterRole
  name: view
  apiGroup: rbac.authorization.k8s.io
```

This is a structural example: the actual group depends on OIDC/authenticator, and the `view` ClusterRole must actually exist/be configured on the cluster. The standard `view` ClusterRole can grant more permissions than a minimal Pod Role; **do not use it as an absolute least-privilege example**.

Do not bind a guessed group name in a RoleBinding without knowing the exact username/group mapping from the IdP. If an employee has left the organization, deleting the RoleBinding without addressing the account/tokens at the IdP may leave offboarding incomplete.

### 6.4 Avoid Broad Grants via ServiceAccount Groups

Risky patterns to avoid:

- `ClusterRoleBinding` for `system:serviceaccounts` with privileges close to `cluster-admin`;
- `list/get secrets` permissions for all workloads without genuine need;
- unrestricted `create serviceaccounts/token`, allowing minting credentials for privileged SAs;
- broad `impersonate users/groups/serviceaccounts` permissions;
- uncontrolled `pods/exec`, `pods/attach`, and Pod creation rights in sensitive namespaces;
- sharing one high-privilege SA across an ingress controller, web app, and unrelated batch jobs.

**Advanced note:** permission to create Pods in a namespace containing a privileged SA can create an **indirect escalation path**, because a Pod creator can choose `serviceAccountName` of an existing SA in that namespace unless restricted by admission policy. Protect Pod creation rights, SA usage, token projection, and bindings—not just the workload's Role.

## 7. Modern ServiceAccount Tokens: Projected, Short-Lived, Audience-Scoped

This is a major shift compared to older Kubernetes documentation.

In the modern model, kubelet/API server can provide a **projected ServiceAccount token** to a Pod via the **TokenRequest API**; the token typically includes:

- issuer info and signature so verifiers can trust it;
- ServiceAccount subject in the form `system:serviceaccount:<namespace>:<name>`;
- `aud` (audience), i.e., the intended recipient service;
- expiration time;
- optional binding to the Pod or appropriate bound object (for TokenRequest-issued tokens where applicable);
- kubelet mechanisms to request/refresh the token when needed according to Kubernetes implementation.

A common location inside a container:

```text
/var/run/secrets/kubernetes.io/serviceaccount/
  token
  ca.crt
  namespace
```

**Do not assume the token in that file works forever or cannot be invalidated**. Kubelet can replace/rotate the token file, and applications must be able to re-read the token over long runtimes. A token whose audience does not match the API server or target service can be rejected even with a valid signature.

### 7.1 TokenRequest vs. Legacy Secret-Based Tokens

| Criterion | TokenRequest/projected token | Legacy Secret-based SA token |
|---|---|---|
| Lifetime | Typically short-lived with expiration; bounded by server policy. | Historically long-lived, easily becoming stale credentials. |
| Audience | Audience can be specified/verified. | Many older tokens lacked equivalent audience constraints. |
| Object binding | Can be bound to a Pod/supported object. | Many older tokens lacked lifecycle binding like projected tokens. |
| Rotation | Projected tokens can be refreshed automatically by kubelet. | Static Secret tokens require separate management/rotation. |
| Typical storage | Projected volume/file inside the Pod. | Secret object holding the token; can be mounted/copied. |
| Recommendation | Prefer short-lived tokens, appropriate audience, least privilege. | Avoid manually creating long-lived credentials unless strictly required. |

**Version note:** since Kubernetes v1.24, **automatically creating a long-lived Secret token for every ServiceAccount** is no longer the legacy default. However, a cluster may still contain legacy Secret tokens from upgrades, manual admin creation, or legacy software. **Never claim "Secret tokens no longer exist"** solely based on version.

TokenRequest is the API for Kubernetes to issue tokens. Users with appropriate permissions can run `kubectl create token`, though the output is a **sensitive credential**. This lesson's lab **does not require printing tokens to the screen**.

### 7.2 Manual Token Creation Illustration: Do Not Put Output in Chat/Logs

The following command is **for reference only** and **not to be run in regular lab steps**:

```bash
# This command prints a credential to stdout. Only authorized personnel should use it.
# Do not run in terminals with inappropriate session recording/logging.
kubectl create token app-reader \
  -n team-a \
  --duration=10m
```

Actual token duration may be adjusted by the API server per configuration. Permission to create ServiceAccount tokens is sensitive, typically tied to the `serviceaccounts/token` subresource; do not grant it indiscriminately to every Pod.

Do not embed command output in Git, pipeline logs, issue trackers, URLs, shell history, or screenshots. Do not use production SA tokens for demos on personal laptops when better-governed SSO credentials can be used.

### 7.3 Token Audience Protects the Intended Recipient

A token intended for the **Kubernetes API server** should not be automatically accepted by an **external service**. For federation or an internal API validating SA tokens, specify an appropriate audience, and have the verifier check issuer, signature, expiration, bound claims where applicable, and authorized identities.

Example of a separate projected token for an external recipient (describes PodSpec only; does not mean the service already trusts the issuer):

```yaml
volumes:
  - name: external-identity-token
    projected:
      sources:
        - serviceAccountToken:
            path: token
            audience: api.example.test
            expirationSeconds: 3600
```

The container must then mount the volume and the application must use **the right token for the right audience**. The API server and external service may perform different checks; never reuse one token across multiple places or skip audience verification. Token audience does not automatically grant RBAC or cloud permissions.

### 7.4 Why Can a Token Fail Even While the Pod Is Still Running?

- The token expired and the app cached the old token string in memory without re-reading the rotated file.
- The token has an audience meant for another system.
- The ServiceAccount or bound Pod was deleted/replaced; the old token is no longer valid per lifecycle rules.
- API server issuer/signing key/CA configuration changed.
- Kubelet/projection failed, volume was not mounted, or file permissions are wrong.
- API server clock/clock skew or TLS/certificate verification error.
- Application sent the token in the wrong header or with trailing newlines/whitespace.

Do not resolve this by immediately creating a "non-expiring" token for production. Identify the root cause across refresh, audience, and lifecycle.

## 8. Token Automounting: Should a Token Be Placed in the Pod?

By default, Kubernetes often mounts ServiceAccount credentials into a Pod via a projected volume unless disabled. This can be controlled using:

- `ServiceAccount.automountServiceAccountToken`;
- `Pod.spec.automountServiceAccountToken`.

**The Pod-level field takes precedence over the ServiceAccount field** when both are specified.

### 8.1 When a Workload Does Not Need to Call the Kubernetes API

For example, a web app only serving HTTP to clients and calling a database via an application endpoint:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-no-kube-api
  namespace: team-a
spec:
  serviceAccountName: web-identity
  automountServiceAccountToken: false
  containers:
    - name: web
      image: registry.example.test/approved-web:1.0
```

This is an illustrative manifest, not ready for deployment due to the placeholder image and missing requests/health/securityContext.

**Why disable automount:** if the container is compromised, no API server token is automatically placed on the filesystem in the standard way. However, that **does not mean the Pod has no ServiceAccount identity** across the entire configuration: admission, identity federation, node/cloud, or sidecars may have other mechanisms that must be checked separately.

Do not use ServiceAccount tokens as application authentication credentials between microservices if the application architecture uses separate OAuth/mTLS without a proper verifier/token trust setup.

### 8.2 When a Workload Genuinely Needs to Call the Kubernetes API

For example, a controller needing to watch ConfigMap/Lease/Pod with least privilege:

- create a dedicated SA for the controller;
- Role/RoleBinding with only required verbs/resources;
- allow appropriate token projection;
- run the Pod non-root and restrict filesystem/network by design;
- configure the Kubernetes client library to read the token/CA properly and support token rotation;
- do not log tokens or bake credentials into images;
- monitor API audit logs and access behavior.

If a token is automatically mounted into multiple containers in the same Pod, consider **restricting mounts per container using custom projected volumes** when better isolation is needed. Setting `automountServiceAccountToken: false` on the Pod and creating a dedicated projected volume for the one container needing the token is a viable design pattern, though admission/runtime must be tested and you should not assume all SDKs/sidecars read custom mount paths automatically.

### 8.3 A Token Does Not Replace NetworkPolicy or TLS

A workload with a token and a Role for `list pods` still needs a network path to the API endpoint. If an egress NetworkPolicy blocks traffic to the Kubernetes API/Service DNS, requests may time out; that is **not** a 403 RBAC error.

Conversely, opening egress to the API server does not give an SA without a RoleBinding permission to `list pods`. **Authentication credentials, RBAC authorization, and network reachability are three separate layers**.

## 9. Controlled Lab: Two ServiceAccounts, Two Permission Levels

> **Scope:** run only on an **authorized lab cluster/dedicated namespace**. The lab creates 2 ServiceAccounts, 1 Role, 1 RoleBinding, and 3 small Pods. Do not grant ClusterRoleBindings, do not require cluster-admin, do not create long-lived tokens, and do not print JWT values in output. If the cluster disallows the image/curl, perform the RBAC verification using read-only commands or hypothetical discussion; do not relax Pod Security just to force it to run.

### 9.1 Step 1 — Check Cluster and Namespace

```bash
kubectl config current-context
kubectl get nodes
kubectl get namespace identity-lab
kubectl auth can-i create serviceaccounts -n identity-lab
kubectl auth can-i create roles -n identity-lab
kubectl auth can-i create rolebindings -n identity-lab
kubectl auth can-i create pods -n identity-lab
```

If namespace `identity-lab` does not exist and you are allowed to create it on the **lab cluster**:

```bash
# WRITE COMMAND only in lab cluster:
kubectl create namespace identity-lab
```

If the namespace does not exist yet, namespaced `kubectl auth can-i` commands may still answer based on request attributes, which does not substitute for actual resource conditions; re-run after creating the namespace. Do not use a shared namespace without the owner's consent.

### 9.2 Step 2 — Create Two SAs and One Role Allowing Only Pod list/get

Save as `identity-lab-rbac.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reader-sa
  namespace: identity-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: unbound-sa
  namespace: identity-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: identity-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-reader-sa
  namespace: identity-lab
subjects:
  - kind: ServiceAccount
    name: reader-sa
    namespace: identity-lab
roleRef:
  kind: Role
  name: read-pods-only
  apiGroup: rbac.authorization.k8s.io
```

**Expected permissions:**

| Subject | `list pods` in identity-lab? | `list secrets`? | Why |
|---|---|---|---|
| `reader-sa` | **Allowed** by this RoleBinding. | **Not granted** by this Role. | Rule only covers `pods:get/list`. |
| `unbound-sa` | **Not granted** by the lab manifest. | **Not granted** by the lab manifest. | No RoleBinding targets this subject. |
| Human user running kubectl | Depends on the user's own RBAC/IdP. | Depends on their own RBAC/IdP. | SA RoleBindings do not alter user permissions. |

**Test condition:** the lab cluster might already have a broad ClusterRoleBinding attached to `system:serviceaccounts` or `system:authenticated`. In that case, `unbound-sa` might still be permitted to `list pods` and a 403 result will **not** occur. Inspect relevant bindings and use a lab cluster with suitable policies; **do not delete production bindings to force the result**.

Validate the YAML, inspect diffs, then apply:

```bash
kubectl apply --dry-run=server -f identity-lab-rbac.yaml
kubectl diff -f identity-lab-rbac.yaml

# WRITE COMMAND only in lab namespace:
kubectl apply -f identity-lab-rbac.yaml

kubectl get serviceaccounts -n identity-lab
kubectl get role,rolebinding -n identity-lab
```

`kubectl diff` may return exit code 1 when expected differences exist. Server dry-run only checks schema/admission; it does not prove networking or JWT token projection works.

### 9.3 Step 3 — Pods Using the ServiceAccounts

Save to `identity-lab-pods.yaml`. In this example, two Pods use credentials to call the API; the third Pod uses the same `reader-sa` but **disables automount**.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-reader
  namespace: identity-lab
  labels:
    app: identity-demo
    role: reader
spec:
  serviceAccountName: reader-sa
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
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
  name: pod-unbound
  namespace: identity-lab
  labels:
    app: identity-demo
    role: unbound
spec:
  serviceAccountName: unbound-sa
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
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
  name: pod-no-token
  namespace: identity-lab
  labels:
    app: identity-demo
    role: no-token
spec:
  serviceAccountName: reader-sa
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: curlimages/curl:8.11.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Image note:** `curlimages/curl:8.11.1` is a simple HTTP tool example, not an organization-vetted image. On clusters requiring digest pinning/registry mirrors, Pod Security, and image policies, use an image approved by your platform. If this image cannot run, stop the lab at RBAC verification rather than enabling privileged mode, skipping TLS verification, or altering production admission.

**Do not mount tokens into shared directories** across Pods, do not mount hostPath, and do not pass JWTs via environment variables/command arguments.

### 9.4 Step 4 — Dry-Run, Deploy, and Read Pod Identities

```bash
kubectl apply --dry-run=server -f identity-lab-pods.yaml
kubectl diff -f identity-lab-pods.yaml

# WRITE COMMAND in lab:
kubectl apply -f identity-lab-pods.yaml

kubectl get pods -n identity-lab -o wide
kubectl get pod pod-reader -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl get pod pod-unbound -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl get pod pod-no-token -n identity-lab \
  -o jsonpath='{.spec.serviceAccountName}{" / "}{.spec.automountServiceAccountToken}{"\n"}'
```

Wait for all three Pods to reach Running state. If Pending, inspect events/image policy/quota/scheduling; do not jump to concluding the SA token is wrong.

### 9.5 Step 5 — Check Mount Files Without Reading Token Contents

In Pods with automount:

```bash
kubectl exec -n identity-lab pod-reader -- \
  sh -c 'test -r /var/run/secrets/kubernetes.io/serviceaccount/token && echo "token file present"'

kubectl exec -n identity-lab pod-unbound -- \
  sh -c 'test -r /var/run/secrets/kubernetes.io/serviceaccount/token && echo "token file present"'
```

In the Pod with automount disabled:

```bash
kubectl exec -n identity-lab pod-no-token -- \
  sh -c 'if [ -e /var/run/secrets/kubernetes.io/serviceaccount/token ]; then echo "token path exists; inspect Pod mounts"; else echo "no auto-mounted token"; fi'
```

**Do not run `cat /var/run/secrets/kubernetes.io/serviceaccount/token` in logged terminals or print JWTs to the screen.** You only need to know whether the file exists, **not its value**. If a custom admission injector/volume still creates a token path for a Pod with automount disabled, inspect the post-admission manifest and volume mounts; that is not standard automount behavior.

### 9.6 Step 6 — Check Authorization via an Impersonate-Permitted User (Optional)

`kubectl auth can-i` can verify permissions when the **caller is permitted to impersonate the subject**:

```bash
kubectl auth can-i list pods \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:reader-sa

kubectl auth can-i list pods \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:unbound-sa

kubectl auth can-i list secrets \
  -n identity-lab \
  --as=system:serviceaccount:identity-lab:reader-sa
```

**Expected if the user can impersonate and no extra bindings exist:** `yes`, `no`, `no` respectively. If the user **lacks impersonate permission**, the API may return `Forbidden` **because impersonation itself was denied**, not because reader-sa lacks permission. Do not request cluster-wide `impersonate` permissions just to run the lab; use the in-Pod verification in the next step if policy allows.

Impersonation via `--as` **does not require knowing the ServiceAccount token**; it is an API feature strictly for callers with matching impersonate rights and must be controlled and audited.

### 9.7 Step 7 — Test Requests from the Pods Themselves, Outputting Only HTTP Status

The goal is **not leaking JWTs** in logs/output. The script below reads the token **inside the Pod**, passes the header to `curl` via **stdin config** instead of command-line arguments, and prints only the HTTP status code.

```bash
# Test Pod reader-sa, expecting HTTP 200 if RoleBinding is valid.
kubectl exec -n identity-lab pod-reader -- sh -c '
  token_file=/var/run/secrets/kubernetes.io/serviceaccount/token
  ca_file=/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
  token=$(cat "$token_file") || exit 1
  printf "header = \"Authorization: Bearer %s\"\n" "$token" |
    curl --silent --show-error \
      --output /dev/null --write-out "HTTP %{http_code}\n" \
      --cacert "$ca_file" \
      --config - \
      https://kubernetes.default.svc/api/v1/namespaces/identity-lab/pods
  unset token
'

# Test Pod unbound-sa, expecting HTTP 403 if no other bindings exist.
kubectl exec -n identity-lab pod-unbound -- sh -c '
  token_file=/var/run/secrets/kubernetes.io/serviceaccount/token
  ca_file=/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
  token=$(cat "$token_file") || exit 1
  printf "header = \"Authorization: Bearer %s\"\n" "$token" |
    curl --silent --show-error \
      --output /dev/null --write-out "HTTP %{http_code}\n" \
      --cacert "$ca_file" \
      --config - \
      https://kubernetes.default.svc/api/v1/namespaces/identity-lab/pods
  unset token
'
```

**Security notes on this example:**

- The token **is not printed**, nor passed in the URL or command-line arguments of `curl`.
- The header is piped into `curl` config; it still resides in **process memory**, so run only in trusted lab Pods, keep shell tracing off, and do not enable HTTP verbose/header dumps.
- `--cacert` preserves TLS verification; **never use `-k/--insecure`**.
- `--output /dev/null` avoids printing Pod list metadata; `--write-out` prints only the HTTP code.
- `HTTP 200` proves that this specific Pod list request succeeded at that moment, not that the SA has broader permissions.
- `HTTP 403` aligns with missing RBAC permission, though inspect further if proxies/middleware exist.
- `HTTP 000`, DNS lookup errors, cert errors, or timeouts are typically **network/TLS**, not yet RBAC evidence.
- `HTTP 401` usually requires checking validity/audience/issuer/token, not creating a ClusterRoleBinding.

When a cluster uses custom CNI/NetworkPolicy blocking Pod egress to the API server, both requests may time out; the lab must not ask to open cluster-wide network access just to demonstrate authorization.

### 9.8 Step 8 — Cross-Check Against RBAC and PodSpec

```bash
kubectl get serviceaccount reader-sa unbound-sa -n identity-lab -o yaml
kubectl get role read-pods-only -n identity-lab -o yaml
kubectl get rolebinding bind-reader-sa -n identity-lab -o yaml
kubectl describe pod pod-reader -n identity-lab
kubectl describe pod pod-no-token -n identity-lab
```

Check:

1. Does `reader-sa` exist in namespace `identity-lab`?
2. Do the RoleBinding subjects match `kind: ServiceAccount`/`name: reader-sa`/`namespace: identity-lab`?
3. Does `roleRef` point to Role `read-pods-only`?
4. Does the Role have `apiGroups: [""]`, `resources: ["pods"]`, `verbs: ["get","list"]`?
5. Does Pod `pod-reader` use `serviceAccountName: reader-sa`?
6. Does Pod `pod-no-token` have `automountServiceAccountToken: false`?
7. Are there any other RoleBindings/ClusterRoleBindings granting unexpected permissions?
8. Is network/TLS blocking requests before reaching authorization?

**Never print full JWTs** in any debug command. Modern `ServiceAccount -o yaml` usually does not contain tokens directly, though related Secrets or annotations may expose sensitive metadata; share outputs according to organizational policy.

### 9.9 Step 9 — Clean Up the Right Namespace

Only for lab resources you have confirmed owning:

```bash
# WRITE COMMAND: delete Pods before removing their identities.
kubectl delete pod pod-reader pod-unbound pod-no-token \
  -n identity-lab --ignore-not-found

# Delete only lab-owned binding and Role:
kubectl delete rolebinding bind-reader-sa \
  -n identity-lab --ignore-not-found
kubectl delete role read-pods-only \
  -n identity-lab --ignore-not-found

# Delete the two lab ServiceAccounts:
kubectl delete serviceaccount reader-sa unbound-sa \
  -n identity-lab --ignore-not-found
```

Do not delete shared namespaces, do not delete the `default` ServiceAccount, do not modify cluster RBAC groups, and do not delete human OIDC accounts in this lab. With GitOps, update the manifest source first so resources are not recreated.

## 10. Workloads Requiring Privileged or Specialized ServiceAccounts

### 10.1 Controllers Watching Pods or Leases

A controller may need:

- `get/list/watch` on a resource type;
- `create/update/patch` on resources it manages;
- `Lease` access for namespaced leader election;
- updating `status` or `finalizers` via separate subresources/permissions.

Separate by namespace/resource and verify exact verbs/subresources. Do not grant `edit` or `cluster-admin` because "the controller needs many permissions" when it only uses a specific set of resources.

### 10.2 Standard Applications Not Calling the Kubernetes API

A web API, batch ETL, or worker sending requests to a DB/queue typically **does not need** permission to list Pods or read Secrets from the Kubernetes API. It can receive configuration via env/ConfigMap/Secret mounted by kubelet without calling the API directly.

In such cases:

- use `automountServiceAccountToken: false`;
- create a dedicated SA if Pod identity/policy differentiation is needed;
- do not grant a RoleBinding to read Secrets for an app that only needs a mounted Secret;
- protect Secrets/ConfigMaps via Pod admission, RBAC on who can create Pods, and separate storage policies.

**Kubernetes API RBAC does not control what an app reads from an already mounted filesystem**: if a Pod is configured to mount a Secret, the process can read that file per OS permissions without calling the Kubernetes API each time.

### 10.3 GitOps/CI: User Identity or ServiceAccount?

There are two distinct models:

1. **External CI** calls the API server from outside the cluster via kubeconfig/SSO/federated workload identity, short-lived credentials, and governed RBAC.
2. **In-cluster controller/CI runner Pod** can use a ServiceAccount with appropriate Roles/RoleBindings.

Do not assume "CI must be a ServiceAccount". An out-of-cluster pipeline may authenticate as an external principal via an IdP, whereas an in-cluster Pod uses an SA. Choose the model with fewer static secrets, easier auditing/offboarding, and clearer boundaries.

### 10.4 Cloud Integration Controllers Are Not Equivalent to Kubernetes RBAC

A ServiceAccount can be linked to cloud workload identity to call S3/GCS/Key Vault or cloud APIs. However, Kubernetes RBAC and cloud IAM are **two separate authorization systems**:

- **Kubernetes RBAC:** `get pods`, `list configmaps`, `patch deployments`.
- **Cloud IAM / federation:** access to buckets/objects, key vaults, queues, or cloud APIs per principal/provider.

Attaching a cloud role to an SA **does not automatically grant** `get secrets` from the Kubernetes API. Granting a Kubernetes RoleBinding **does not automatically grant** cloud bucket permissions. Federation setup also requires checking audience, issuer, trust relationships, SA namespace/name subject, IAM permissions, and token lifecycle per provider.

### 10.5 Do Not Use Kubernetes API Tokens as a "Universal Key" for Microservices

A service receiving a JWT from a client should not accept any Kubernetes SA token simply because its signature is valid. It must verify:

- the token was issued by a trusted issuer;
- the audience matches the receiving service;
- appropriate expiration and binding/revocation semantics;
- authorized workload subject and application permissions;
- TLS/mTLS connection, replay risk, and logging/secret hygiene.

Kubernetes authorization (RBAC) only governs permissions **against the Kubernetes API**; it does not replace user/group authorization inside enterprise applications.

## 11. Authentication and Authorization Errors: 401, 403, Timeouts, Admission

### 11.1 Quick Triage Table

| Symptom | Suspected Layer | Investigation Direction |
|---|---|---|
| `kubectl` prompts to log in again, token expired | Human identity/IdP/exec plugin. | Kubeconfig context, plugin, SSO, token expiry; do not paste new tokens into Git. |
| `kubectl get pods` returns `Forbidden` | RBAC/authorizer for current user/group. | `kubectl auth can-i`, RoleBinding/ClusterRoleBinding, group mapping. |
| Pod calling Kubernetes API gets 401 | SA token invalid, expired, wrong audience/issuer, or missing credential. | Token file presence, rotation, audience, issuer, Pod UID/lifecycle, API response. |
| Pod calling API gets 403 | Valid credential, but missing verb/resource/namespace or blocked by another authorizer. | Subject, Role/RoleBinding, exact verb/subresource. |
| Pod calling API times out | NetworkPolicy/DNS/Service/route/firewall or API unavailable. | DNS, TCP/TLS connect from the Pod, egress NetworkPolicy. |
| X509 certificate validation fails | CA/SAN/serving certificate or TLS proxy. | CA bundle, endpoint hostname, rotation; do not skip TLS verification. |
| Pod Running, but token path missing | Automount disabled, custom projection, admission/runtime, or volume mount. | `spec.automountServiceAccountToken`, SA setting, Pod volumes/mounts. |
| Token file exists, but client still uses old token | App caches token and does not re-read after rotation. | SDK/refresh logic, expiration, mount path. |
| Pod creation permitted, but rejected by admission | PodSecurity/Quota/ValidatingAdmissionPolicy/webhook. | Admission message and policy; do not change SA token. |
| `kubectl auth can-i --as=...` returns Forbidden | Caller lacks impersonate permission. | Caller's impersonation RBAC; do not assume SA lacks permissions. |
| SA bound to Role, yet still cannot list | Wrong namespace, subject, verb, RoleRef, or resource group; RBAC delay. | Compare exact YAML, `auth can-i`, audit/events. |
| Old SA token still works unexpectedly | Legacy token or unexpired token/different claim binding. | Token issuance type, signing keys, audience/expiry, rotation policy. |
| SA can call API, but app cannot reach DB | Kubernetes RBAC does not govern DB authorization/network. | App credentials, network, DB grants, and TLS. |
| Human with kubeconfig succeeds, but Pod fails | Different identities/credentials/permissions/network paths. | Compare user/group vs. SA, RoleBindings, and Pod egress. |

### 11.2 Diagnostic Sequence for a Request from a Pod

1. Confirm **context/namespace/Pod UID** and `Pod.spec.serviceAccountName`.
2. Check whether the **Pod has a projected token mount**, **without printing token contents**.
3. Verify **network DNS/TLS** from the Pod to the API server. If it times out, investigate NetworkPolicy/CNI/Service/firewall.
4. Check HTTP status and message: 401 and 403 have different meanings.
5. If 401: inspect token expiration, audience, issuer, token rotation, bound Pod/SA lifecycle, and CA/TLS. Do not add a RoleBinding to fix an invalid token.
6. If 403: inspect username `system:serviceaccount:<ns>:<name>`, verb/resource/subresource/namespace, RoleBindings/ClusterRoleBindings, and additional authorizer policies.
7. If authn/authz passed but create/update is still rejected: inspect admission/ResourceQuota/PodSecurity.
8. If the API persisted the object successfully but the workload is not running: check scheduler, image pull, probes, network, storage—this is no longer the original SA RBAC issue.
9. After fixing, test the **exact required operation**, not just `get pods` when the app needs `watch leases`.
10. Record permission deltas in the GitOps source, use controlled rollback, and monitor audit logs.

### 11.3 Never Grant Admin Just to "Make It Run"

A common anti-pattern:

```yaml
# DO NOT apply in production/lab to fix 403 errors.
kind: ClusterRoleBinding
roleRef:
  kind: ClusterRole
  name: cluster-admin
```

This snippet illustrates **risk only**, not a complete manifest. Granting cluster-admin to a workload turns a minor RoleBinding mistake into a massive attack surface; if the Pod is compromised, an attacker can control critical cluster resources.

Instead, use a Role for the **exact verbs/resources/namespace**, adding permissions with evidence from audit logs. For genuinely cluster-scoped controllers needing to read Nodes or namespaces, create a minimal ClusterRole and approved binding; never default every controller to admin.

## 12. User Identities and ServiceAccounts in Auditing and Offboarding

### 12.1 Owner Separation Aids Traceability

An API audit event can contain fields such as:

- requester username/groups;
- verb, resource, namespace, name;
- timestamp, response status, request source IP (per audit config);
- userAgent and other metadata.

If the requester is `system:serviceaccount:payments:reconciler`, SREs can contact the workload/controller team using that SA. If it is a human user from SSO, they can trace the user/group from the IdP.

**Never share a single admin token** between humans and automation: audit logs cannot distinguish actors, revoking access for one side breaks the other, and the risk surface grows.

### 12.2 User Offboarding

When an employee leaves the organization or changes roles:

- IdP/SSO disables the account and revokes sessions/tokens per policy;
- revoke remaining static certificates/credentials;
- update group memberships and RoleBindings/ClusterRoleBindings;
- remove credentials from secrets/config management where improperly stored;
- review anomalous audit events, especially after the access end date.

Merely deleting a kubeconfig from a laptop **does not guarantee** credentials are invalidated server-side.

### 12.3 Revoking ServiceAccount Permissions

When a workload no longer needs Kubernetes API access:

- remove unneeded RoleBindings/ClusterRoleBindings;
- stop or switch the Pod template to a lower-privilege SA;
- disable automount if a token is no longer needed;
- avoid leaving static/legacy Secret tokens;
- revoke separate cloud workload identity bindings if present;
- check existing Pods, token expiry, and audit access after changes.

**Do not assume deleting a RoleBinding invalidates the token**: the token may still authenticate the identity, while authorization for the corresponding action is denied. Conversely, deleting/rotating an SA token does not remove permissions for another subject still bound.

## 13. Privilege Escalation Risks to Recognize

### 13.1 Sharing a Privileged ServiceAccount

If multiple Pods of unrelated applications share one high-privilege SA, one compromised app can use the token to call the Kubernetes API with those elevated permissions. You should:

- isolate SAs per workload;
- bind Roles to exact namespaces/resources;
- disable automount for Pods not needing the API;
- restrict network egress and token mounts;
- review audit/token lifespans;
- regularly audit new bindings.

### 13.2 RoleBinding with Wrong Subject Namespace

A RoleBinding intended for `build-bot/pipeline-reader` that declares subject namespace `release-a` will grant permissions to a **different SA**, if it exists, or have no effect on the intended subject. Always verify the **ServiceAccount's namespace**, not just the RoleBinding's namespace.

### 13.3 Confusing `get pods` with `pods/exec` and `secrets`

A Role granting `get/list pods` does not grant container shell access via `pods/exec`. Conversely, permission to create Pods or exec into Pods carries higher risk than reading metadata because it can reach mounted filesystems/Secrets in Pods. Analyze **indirect** paths that lead to credential use or data reading.

### 13.4 Minting Tokens for Another ServiceAccount

Permission to call the TokenRequest subresource `serviceaccounts/token` allows obtaining credentials for another SA within API and RBAC controls. Do not grant this to every workload; restrict by `resourceNames`/scope and admission where appropriate.

TokenRequest issues short-lived tokens, but **short lifetimes do not make overly broad token-minting permissions harmless**.

### 13.5 Impersonation and Auditing

`--as` / `--as-group` flags in kubectl serve RBAC testing when authorized, yet `impersonate` permissions are highly sensitive. An account able to impersonate an admin has an escalation path equivalent to substantial privileges. Protect RBAC impersonation, monitor audit logs, and do not treat it as a shortcut to bypass authorization.

### 13.6 Broad Group Bindings

A RoleBinding for `system:authenticated` or `system:serviceaccounts` can apply to **far more requesters than intended**. Never use broad system groups when the actual requirement is one SA in one namespace. For human identities, avoid overly broad IdP groups like "all employees" for workload-modifying permissions.

## 14. Operational Scenarios

### Scenario A — Employee Logs In Successfully but Cannot Read Pods

A user logs in via SSO successfully, and `kubectl get pods -n orders` reports Forbidden.

**Analysis:** authentication worked; inspect current context, username/group mapping, and RoleBindings/ClusterRoleBindings in scope. Do not create a new ServiceAccount for the employee as a workaround.

### Scenario B — Pod Has a Token, but API Returns 403

Pod `orders/reconciler` mounts a token, sends `list secrets`, and the API returns Forbidden.

**Analysis:** the SA authenticated, but RBAC may not allow `list secrets`; only grant permission if the app genuinely needs it and the security owner approves. If the app only needs one Secret at startup, consider mounting that Secret under Pod/admission controls rather than granting permission to list all Secrets.

### Scenario C — Two SAs with the Same Name

`ops/reader` and `app/reader` exist; a RoleBinding in `ops` grants access to `ops/reader`, while a Pod in `app` uses `app/reader`.

**Analysis:** these are two different usernames. The namespace in the subject must be exact; never infer permissions from the name `reader` alone.

### Scenario D — No Token Inside a Web Pod

A Pod uses `web-sa` and `automountServiceAccountToken: false`; the Kubernetes SDK client reports missing credentials.

**Analysis:** this may be an intentional security design when the web app does not need the Kubernetes API. If the workload genuinely needs to call the API, determine appropriate permissions and token delivery rather than enabling automount for all Pods.

### Scenario E — Projected Token Expired

A controller reads the token once from the filesystem at startup, runs for hours, and then receives 401 from the API.

**Analysis:** the token was refreshed by the projected volume mechanism, while the client kept using the old string. Fix the client/SDK to re-read credentials and handle token rotation; do not default to long-lived tokens.

### Scenario F — Cross-Namespace RoleBinding Fails to Work

A RoleBinding in `release-a` aims to grant permissions to SA `build-bot/pipeline-reader`, but the subject namespace was written as `release-a`.

**Analysis:** the binding targets the wrong identity. Fix the subject namespace to the SA's namespace while keeping the RoleBinding in the namespace where permissions are granted.

### Scenario G — Human User and CI Share One Certificate

When an employee leaves, the certificate is still used in pipelines, so the organization hesitates to revoke it.

**Analysis:** shared credentials make offboarding and auditing unsafe. Separate identities, using IdP/short-lived credentials for humans and dedicated workload/CI identities with a transition plan so pipelines do not break.

### Scenario H — SA Can Call Cloud Storage, but Not the Kubernetes API

A Pod has cloud workload identity to read object storage; the same Pod receives Forbidden when calling `list pods`.

**Analysis:** cloud IAM and Kubernetes RBAC are two separate authorization systems; granting one does not create the other.

### Scenario I — Pod Has a Role, but API Calls Time Out

The RoleBinding is valid and `kubectl auth can-i --as ...` returns yes, yet the app times out calling `https://kubernetes.default.svc`.

**Analysis:** RBAC tests do not check network connectivity from the Pod. Inspect DNS, NetworkPolicy, TLS, Service/endpoints, and kube-apiserver reachability.

### Scenario J — Pod Creation Permitted, but Rejected by Admission

An SA has `create pods` in the lab namespace, yet a privileged/hostPath Pod is rejected by Pod Security policy.

**Analysis:** authorization passed, but admission rejected the request. Do not escalate RBAC to fix policy violations; fix the PodSpec.

## 15. Self-Check Questions

1. Does Kubernetes have a core API `User` object equivalent to `ServiceAccount` that can be created via YAML?
2. Is a ServiceAccount a namespaced or cluster-scoped resource?
3. What is the typical API requester name for ServiceAccount `team-a/reader`?
4. Are two ServiceAccounts with the same name in two different namespaces the same identity?
5. If a Pod omits `serviceAccountName`, which SA does it typically use?
6. Does adding `users: - name: dev` in kubeconfig create a user on the cluster?
7. What references does a kubeconfig context contain?
8. Why is an OIDC email not always equal to the username seen by the API server?
9. How do authentication and authorization differ?
10. Can admission reject a request even when RBAC allows it?
11. What response type usually results from a valid token lacking permission to `list pods`?
12. What response type usually results from an expired/invalid token, and what exceptions exist?
13. How does `system:serviceaccounts` differ from `system:serviceaccounts:team-a`?
14. Can a RoleBinding reference a ServiceAccount in another namespace?
15. Does a RoleBinding referencing a ClusterRole automatically grant cluster-wide permissions?
16. What is the risk of using a ClusterRoleBinding for a high-privilege ServiceAccount?
17. In RBAC, what does `apiGroups: [""]` mean?
18. Does `get pods` automatically include `list pods` and `pods/exec`?
19. Why can a Pod with Pod creation rights pose a risk related to another ServiceAccount?
20. How do projected tokens differ from legacy Secret tokens regarding lifetime and rotation?
21. Why should you not print `kubectl create token` output into CI logs?
22. Who must the token audience match?
23. Why can a token be rejected even when its signature is valid?
24. What precedence does `automountServiceAccountToken: false` on a Pod have over a ServiceAccount?
25. When should token automounting be disabled?
26. Does an application not calling the Kubernetes API need a `list secrets` Role just to use a pre-mounted Secret?
27. Does an SA with Kubernetes RBAC permissions automatically gain cloud IAM permissions?
28. Does a Pod with cloud workload identity automatically get `get pods` on the Kubernetes API?
29. What special permission does `kubectl auth can-i --as=...` require for the caller?
30. When `kubectl auth can-i --as` returns Forbidden because the caller cannot impersonate, what can you conclude about the target SA's permissions?
31. Why is `HTTP 000`/timeout when a Pod calls the API insufficient to prove missing RBAC?
32. If a Pod's token file has rotated but the app still gets 401, which part of the application should you inspect?
33. Can two containers in the same Pod share ServiceAccount credentials?
34. Why is `system:authenticated` a dangerous subject when granted broad permissions?
35. When retiring a workload, does deleting its RoleBinding immediately invalidate its token?
36. What should be checked before granting `serviceaccounts/token` permission to a workload?
37. Why should you not share one admin token between employees and CI?
38. When is a ServiceAccount more appropriate than an external user identity for automation?
39. Which layers must be distinguished when a Kubernetes API request is denied?
40. Name at least five security controls for a production controller's ServiceAccount.

**Summary Answer Key:** (1) No standard core API User object. (2) Namespaced. (3) `system:serviceaccount:team-a:reader`. (4) No. (5) The namespace's `default` SA. (6) No. (7) Cluster, user credential entry, namespace. (8) Due to claim mapping configuration. (9) Identity verification vs. action authorization. (10) Yes. (11) Usually 403. (12) Usually 401, depending on anonymous/proxy/config. (13) Group of all SAs vs. only one namespace. (14) Yes, the subject specifies the SA's namespace. (15) No, a RoleBinding only grants appropriate namespaced permissions within its own namespace. (16) Over-privilege/escalation if a Pod is compromised. (17) Core API group. (18) No. (19) It can create Pods selecting a high-privilege SA if preventive policies are absent. (20) Projected tokens have expiration/audience/refresh; legacy Secret tokens can be long-lived. (21) It is a sensitive credential. (22) The intended token recipient. (23) Invalid audience/expiry/issuer/binding. (24) Pod-level setting takes precedence. (25) When a Kubernetes API token is not needed. (26) No, reading mounted Secret files does not use SA API RBAC at read time. (27–28) No; two separate authorization systems. (29) Impersonate. (30) Only that the caller lacks impersonate rights; target SA permissions remain unverified. (31) It could be DNS/network/TLS. (32) Credential refresh/re-read logic. (33) Yes, if the token is mounted into the containers. (34) It encompasses many authenticated identities. (35) No, the token may still be valid for authn while losing permissions under authz. (36) Scope of token minting, subject, RBAC, expiry/audience, and auditing. (37) Hard to audit/revoke/offboard. (38) When running in-cluster needing a namespaced/least-privilege API identity. (39) Network/TLS → authentication → authorization → admission → runtime. (40) Dedicated SA, minimal Role, short-lived tokens, intentional automount, projection/network protection, audit/rotation, and GitOps review.

## Official References

- [Kubernetes: Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — UserInfo, client certificates, OIDC, bearer tokens, ServiceAccount authentication.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity, namespaces, tokens, and usage.
- [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — `serviceAccountName`, automount, projected tokens, and lifecycle.
- [Kubernetes: ServiceAccount Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection) — audience/expiration/token mount.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, RoleBindings, ClusterRoles, ClusterRoleBindings, and subject groups.
- [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#kubectl-auth-reconcile) — managing bindings by desired state.
- [Kubernetes: API Access from a Pod](https://kubernetes.io/docs/tasks/run-application/access-api-from-pod/) — API URL, ServiceAccount token, and CA inside Pods.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — admission processing after authentication/authorization.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — workload privilege restrictions, independent of RBAC.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — inspecting requester behavior and targeted resources.
- [Kubernetes: TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/) — issuing ServiceAccount tokens via API, expiration, audiences, and binding.

## Conclusion

**User identities and ServiceAccounts can both authenticate to the Kubernetes API, but they belong to two different governance models.** Human users typically authenticate via IdP/OIDC, certificates, or credential plugins; kubeconfig only configures how the client uses credentials and **does not create User objects on the cluster**. A ServiceAccount is a namespaced object with requester username `system:serviceaccount:<namespace>:<name>`, normally selected by a Pod via `serviceAccountName` and using **time-bound/audience-scoped projected tokens** when needed. **Having credentials does not equal having permissions**: RBAC Roles/RoleBindings decide verbs/resources/scope; admission and network/TLS remain independent layers. Safe operations require **dedicated ServiceAccounts per workload, least privilege, restricted automounting, avoiding long-lived tokens, controlling token minting/impersonation, distinguishing Kubernetes RBAC from cloud IAM, auditing, and GitOps-based rollback**. Diagnose 401, 403, network timeouts, and admission denials at their exact layers rather than granting `cluster-admin` to a Pod "just to make it run".
