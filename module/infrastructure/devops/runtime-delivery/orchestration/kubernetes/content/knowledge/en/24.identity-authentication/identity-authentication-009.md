# Distinguishing Kubernetes API Authentication from Application User Authentication

An employee runs `kubectl get pods -n orders` and gets the list of Pods in the cluster. Next, they open the application `https://orders.example.invalid` and receive HTTP `401 Unauthorized` when calling the API to read orders. Another case: a user logs into the app successfully and is permitted to view their own orders, yet the app fails with `403 Forbidden` when attempting to create a ConfigMap in Kubernetes.

This is not necessarily a misconfiguration. **The Kubernetes API and the application's business API are two separate trust boundaries and two distinct authentication/authorization systems.** The same person may hold permissions in one system while lacking them in the other. Even when both share one Identity Provider (IdP) such as a corporate OIDC system, **tokens, audiences, clients, scopes, groups/roles, and enforcement points** can still differ.

> **Kubernetes API authentication answers "which principal is calling kube-apiserver?". Application authentication answers "which end user or service client is calling the business API?". Kubernetes RBAC governs actions on Kubernetes resources; business permissions like viewing orders, approving payments, or managing customer records must be enforced inside the application or an explicitly delegated authorization system.**

This lesson belongs to the **Identity and Authentication** chapter of the Kubernetes module, connecting with orchestration across Pods, Deployments, Services, networking, storage, RBAC, and autoscaling. The objective is operating workloads by desired state while **keeping cluster admin identities, workload identities, and end-user identities cleanly separated**, avoiding confusing Kubernetes ServiceAccounts with application user accounts.

After studying this lesson, you will be able to:

- Distinguish Kubernetes API **authentication (AuthN)**, **authorization (AuthZ)**, and **admission** from application AuthN/AuthZ.
- Trace the `kubectl → kube-apiserver` flow via kubeconfig, client certificates, bearer tokens, or exec credential plugins, followed by authorizers and admission.
- Understand **ServiceAccounts**, projected bound tokens, `audience`, `expiration`, and why workload identity **is not** end-user identity.
- Distinguish **OAuth 2.0**, **OpenID Connect (OIDC)**, access tokens, ID tokens, session cookies, and JWT validation inside applications.
- Identify where policies belong: Kubernetes RBAC, Gateway/Ingress authentication, application code, or business policy engines.
- Interpret `401`/`403` accurately per layer, avoiding blaming Kubernetes RBAC for application errors and vice versa.
- Design least privilege for Pods calling only internal apps vs. Pods needing to call the Kubernetes API.
- Practice in a test namespace: inspect Kubernetes permissions with `kubectl auth can-i` and independently test an HTTP endpoint **simulating** app AuthN using zero real tokens.
- Mitigate risks of token reuse, token audience confusion, identity spoofing, proxy headers, auditing, and credential leakage.

## 1. Two Trust Boundaries on the Same Cluster

~~~mermaid
flowchart LR
    H["Employee / kubectl"] -->|"kubeconfig + credentials"| K["Kubernetes API server"]
    K --> KA["K8s AuthN → AuthZ/RBAC → Admission"]
    KA --> OBJ["Pods, Deployments, Secrets, RBAC..."]
    U["Browser user"] -->|"OIDC login / session / app access token"| EDGE["Ingress / Gateway / LB"]
    EDGE --> APP["Orders application API"]
    APP --> AA["App AuthN + AuthZ<br/>orders, accounts, tenant"]
    AA --> DB["Business database"]
    APP -.->|"If Kubernetes API needed:<br/>separate workload identity"| K
~~~

Both Kubernetes administrators and application end users may log in via the **same corporate IdP**. That **does not automatically bridge permissions** between the two systems: the API server requires its own configured authenticators; the application likewise needs its own OIDC/token/session validation and business permission checks.

### 1.1. Comparison by Practical Questions

| Question | Kubernetes API | Application API |
| --- | --- | --- |
| Endpoint called | `https://kube-apiserver:6443` or cluster management endpoint | `https://orders.example.invalid/api/orders` |
| Who is the principal? | User/group, ServiceAccount, or identity recognized by API server | End user, mobile client, backend service, app machine identity |
| Credential | Client certificate, bearer token, kubeconfig exec plugin, webhook/OIDC per config | Session cookie, OAuth/OIDC token, mTLS service identity, or app-designed auth |
| Who authenticates? | **kube-apiserver authentication chain** | App, auth middleware, API gateway/IdP integration per architecture |
| Who decides permissions? | RBAC or another cluster-configured authorizer | Business permissions, scopes/roles/ownership/tenant policy |
| Example permissions | `get pods`, `create deployments`, `get secrets` | `orders.read`, `orders.approve`, view only own orders |
| Controlled resources | API objects and Kubernetes subresources | Business resources, records, functions, and domain operations |
| Audit | Kubernetes API audit logs and controller logs per config | Application/auth gateway/IdP audit per policy |
| 401/403 | Invalid token/identity or API principal lacks rights; varies by anonymous/authenticator/admission | Unauthenticated/invalid token or user lacks business permission |

**Kubernetes RBAC does not block HTTP requests to a ClusterIP Service**, and logging into an app does not grant permission to run `kubectl`.

### 1.2. Three Identities to Track Separately in Diagrams

| Identity | Example | Scope |
| --- | --- | --- |
| **Cluster administrator/operator identity** | User in kubeconfig using SSO exec plugin | Kubernetes API verbs/resources per authorizer |
| **Workload identity** | `system:serviceaccount:orders:orders-reader` | Pod/app rights calling the Kubernetes API or external services via matching federation |
| **Application end-user identity** | `sub=customer-42` from app-specific IdP | Rights to read/modify business data after AuthN/AuthZ |

If a backend must **both** handle user requests **and** call the Kubernetes API, it manages **two distinct identity contexts**: end-user identity for business logic and workload/service identity for infrastructure. Never merge them into "the Pod's token."

## 2. Authentication (AuthN) Differs from Authorization (AuthZ)

**Authentication** determines who the calling principal is; **authorization** determines whether that principal is allowed to perform a specific operation.

~~~text
Authentication (AuthN):
  "Which principal does this token/certificate belong to?"

Authorization (AuthZ):
  "Is that principal allowed to perform action X on resource Y
   within namespace/tenant Z?"
~~~

Examples:

- User `alice` authenticates to the API server yet lacks RBAC `delete pods` in `production` → **AuthN succeeds, AuthZ denies**.
- User `customer-42` holds a valid app session yet tries to read `customer-99`'s order → **AuthN succeeds, business AuthZ must deny**.
- A tokenless request succeeds on `/health` yet is rejected on `/orders` → a public route does not mean the entire app skips authentication.

### 2.1. An Extra Layer in Kubernetes: Admission

The Kubernetes API adds **admission control** after relevant authentication/authorization steps for supported API operations. Admission can **mutate** or **validate/reject** objects, such as requiring approved image registries or forbidding privileged containers.

~~~mermaid
flowchart LR
    R["Kube API request"] --> T["TLS / Request parsing"]
    T --> N["Authentication"]
    N --> Z["Authorization<br/>RBAC / Node / Webhook / ..."]
    Z --> A["Admission<br/>mutating / validating"]
    A --> STORE["API operation / etcd"]
    Z -.->|"Forbidden"| DENY["Request rejected"]
    A -.->|"Validation failed"| DENY
~~~

**Admission does not replace application authentication.** A Pod passing Pod Security Admission does not mean the Pod's business endpoints protect user data. Similarly, an HTTP 403 emitted by an app says nothing about Kubernetes admission.

### 2.2. Never Guess Failure Causes from Status Codes Alone

| Symptom | Clue | Do Not Jump to Conclusions |
| --- | --- | --- |
| `kubectl` reports `Unauthorized` | API server credential invalid/expired or authentication failed | Not "the app user isn't logged in" |
| `kubectl` reports `Forbidden` | Kubernetes authorizer or other mechanism denied the action | Does not mean the token is invalid |
| HTTP `401` on `/api/orders` | App/gateway requires login or token is invalid | Does not mean Kubernetes RBAC is missing |
| HTTP `403` on `/api/orders/123` | App/gateway denied access to the resource | Does not mean API server denied `get pods` |
| HTTP `503` from Gateway | Upstream/service/readiness/networking may be failing | Not necessarily related to AuthN |
| `kubectl port-forward` returns `Forbidden` | Missing Kubernetes API/`portforward` subresource permission | Does not prove the app authenticated properly |

Some API servers enable/limit **anonymous authentication**. Requests without credentials may fail at AuthN or resolve to `system:anonymous` and fail at AuthZ; thus `401`/`403` depends on configuration. When debugging, identify **which layer returned the status** and who the principal is.

## 3. Flow of a Human/Operator Calling the Kubernetes API

### 3.1. `kubeconfig` Is Not an Application Account

`kubeconfig` defines **clusters**, **users**, and **contexts**:

~~~yaml
# ILLUSTRATIVE STRUCTURE; not real credentials
apiVersion: v1
kind: Config
clusters:
  - name: sandbox
    cluster:
      server: https://cluster.example.invalid:6443
      certificate-authority-data: BASE64_CA_PLACEHOLDER
users:
  - name: operator-sso
    user:
      exec:
        apiVersion: client.authentication.k8s.io/v1
        command: approved-sso-helper
        interactiveMode: IfAvailable
contexts:
  - name: sandbox-operator
    context:
      cluster: sandbox
      user: operator-sso
      namespace: team-a
current-context: sandbox-operator
~~~

**This is mock data**, non-functional without a valid helper and CA. `users[].name` in kubeconfig is an **internal kubeconfig reference name**, not guaranteed to be the username authenticated by the API server. The actual principal comes from the certificate/token once validated by the API server.

An exec credential plugin can fetch short-lived tokens via SSO/OIDC, yet the plugin command must come from a trusted source; kubeconfigs can contain **credentials or commands executed on the user's machine**. Never open untrusted kubeconfigs and never paste tokens into tickets/logs.

### 3.2. Typical Request Workflow

~~~mermaid
sequenceDiagram
    actor Dev as Operator
    participant K as kubectl / kubeconfig
    participant IdP as Identity Provider
    participant API as kube-apiserver
    participant Authz as Kubernetes authorizer
    participant Store as API resource
    Dev->>K: kubectl get pods -n team-a
    K-->>IdP: exec auth helper / login if needed
    IdP-->>K: Cluster-appropriate credential
    K->>API: HTTPS request + credential
    API->>API: TLS + authentication
    API->>Authz: Principal, verb=get, resource=pods, namespace
    Authz-->>API: Allow / Deny / NoOpinion
    alt Allowed
      API->>Store: Perform API operation
      API-->>K: Response
    else Denied
      API-->>K: Appropriate Forbidden/Unauthorized
    end
~~~

TLS authenticates the **server endpoint** via CA/hostname and encrypts transit. Client authentication to kube-apiserver uses **client certificates**, **bearer tokens**, or **webhook/identity provider integrations** depending on the cluster. Never equate trusting the TLS server certificate with granting Kubernetes API permissions.

### 3.3. Common Kubernetes API Authentication Methods

| Auth Method | Typical Principal | Key Consideration |
| --- | --- | --- |
| X.509 client certificate | Some admins/operators or system components | Subject/CN/groups mapped per config; rotation and CA trust matter |
| Valid bearer token | Users via IdP or workloads | Token needs matching authenticator, audience, and lifetime |
| OIDC/JWT via API server auth config | Users/SSO | API server validates issuer/signature/claims per config, mapping username/groups |
| Authentication webhook | External identity system integration | API server delegates auth decisions to a configured endpoint |
| ServiceAccount projected token | Pods calling API server | Principal `system:serviceaccount:<ns>:<name>`, using TokenRequest/audience/expiration |
| Anonymous access if enabled | Requests lacking valid credentials | May map to `system:anonymous` and `system:unauthenticated`; requires strict AuthZ/anonymous config |

**Not every JWT from an IdP is accepted by the Kubernetes API.** The API server must be configured to trust that issuer, audience, and authenticator. An app access token with `aud=orders-api` does not automatically work as a `kubectl` token.

### 3.4. Kubernetes Principals and Groups Are Not Business Roles

After authentication, the API server may resolve an identity like:

~~~text
username: alice@company.example
groups:
  - platform-readers
  - system:authenticated
~~~

These values feed **Kubernetes authorizers** such as RoleBindings/ClusterRoleBindings. Being in `platform-readers` does not automatically let Alice read all orders in the app—unless the app itself implements an **explicitly designed federation and mapping workflow**.

## 4. What Actions Does Kubernetes RBAC Govern?

RBAC operates on **verbs**, **resources/subresources**, **apiGroups**, **namespaces**, and **RoleBindings/ClusterRoleBindings**. It has no awareness of business order IDs or invoices.

### 4.1. Role and RoleBinding

~~~yaml
# Example granting Pod read-only access in a lab namespace
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-viewer
  namespace: auth-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-viewer-binding
  namespace: auth-lab
subjects:
  - kind: ServiceAccount
    name: auth-demo-reader
    namespace: auth-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-viewer
~~~

**Example only**, not auto-applied in the baseline lab. Creating a RoleBinding elevates Kubernetes API permissions for that ServiceAccount; it requires approval, threat modeling, and appropriate RBAC. This Role **does not grant HTTP `/orders/read`**—only `get/list/watch pods` in `auth-lab`.

### 4.2. Namespace Scope vs. Cluster-Scoped Resources

A RoleBinding in namespace `auth-lab` cannot grant cluster-wide `get nodes` merely because a Role mentions that resource name. Cluster-scoped resources like Nodes, PersistentVolumes, or ClusterRoles require matching binding types and rules. Follow least privilege and avoid `cluster-admin` for applications.

### 4.3. RoleBindings Do Not Create Identities

For a principal to be authorized, the API server must **authenticate the request's identity** first. If a token is invalid, creating a RoleBinding for an imagined username **cannot fix authentication failures**.

Conversely, creating a ServiceAccount object grants zero permissions to read Secrets/Pods. It establishes a potential principal; authorizers still require policies allowing specific operations.

### 4.4. Does RBAC Affect App Access via `kubectl`?

Certain operations let operators reach Pods/apps through the Kubernetes API:

~~~text
kubectl exec <pod> -- ...
kubectl port-forward service/<svc> 18080:80
kubectl logs <pod>
kubectl get secrets
~~~

These use the Kubernetes API and **separate subresources/permissions** such as `pods/exec`, `pods/portforward`, or `pods/log`. Someone holding exec/port-forward permissions can access runtime state or application network paths unlike normal Internet clients. Thus these permissions are sensitive and require strict governance and auditing.

**Even when an operator is permitted to port-forward to an app, its `/private` endpoint must still authenticate users/tokens per application design.** Kubernetes RBAC allowing a tunnel does not create business sessions or privileges.

## 5. ServiceAccount: Workload Identity Calling the Kubernetes API

A Pod can contact the Kubernetes API using a **ServiceAccount**. For example, an internal controller listing ConfigMaps in a namespace does not need an administrator's token or a web user's identity.

### 5.1. Namespaced Service Account Identity

Example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-controller
  namespace: orders
~~~

When authenticated by the API server, its principal normally has username:

~~~text
system:serviceaccount:orders:orders-controller
~~~

and groups:

~~~text
system:serviceaccounts
system:serviceaccounts:orders
system:authenticated
~~~

This is the **workload's Kubernetes API identity**, not customer `customer-42` calling `GET /orders/123`. Every namespace has a default ServiceAccount named `default`, yet **never share `default` with broad permissions across all applications**.

### 5.2. Mount Tokens Only When Genuinely Needed

A Pod that does not need to call the Kubernetes API:

~~~yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: example.invalid/company/orders-api:v1
~~~

Image `example.invalid` is a placeholder—do not apply directly. Setting `automountServiceAccountToken: false` shrinks API token exposure if the app is compromised. It **does not stop the app from using business access tokens** from HTTP clients, nor is it **a universal block against calling the Kubernetes API**: Pods may still have network paths or other credentials if supplied.

For workloads with legitimate reasons to call the Kubernetes API:

~~~yaml
spec:
  serviceAccountName: orders-controller
  automountServiceAccountToken: true
~~~

Pair this with **least-privilege Roles/RoleBindings** for exact needed verbs/resources/namespaces. Never grant `list secrets`, `create pods`, `impersonate`, or `cluster-admin` unless strictly required.

### 5.3. Modern ServiceAccount Tokens Typically Carry Expiration and Audience

Modern Kubernetes clusters supply ServiceAccount tokens via **projected volumes** using the TokenRequest API or equivalent mechanisms. These tokens typically:

- Have **short lifetimes** refreshed by kubelet.
- Carry an `aud` specifying the intended recipient API/service.
- Include claims binding them to the ServiceAccount/Pod as issued.
- Are constrained by API server issuer/signature/validation settings.
- No longer exist as auto-created long-lived Secret tokens across all modern versions.

Historically, Kubernetes used legacy ServiceAccount token Secrets. **Never copy tokens from `/var/run/secrets/kubernetes.io/serviceaccount/token` into documentation, logs, or tickets**, even on test clusters.

### 5.4. Every Audience Serves a Distinct Purpose

~~~text
ServiceAccount token:
  sub = system:serviceaccount:orders:orders-controller
  aud = kubernetes API audience

Application access token:
  sub = customer-42
  aud = orders-api

Two credentials serving two distinct verifiers and permission sets.
~~~

If an external service accepts Kubernetes ServiceAccount tokens as workload identity, it needs a token with the **external verifier's audience** and matching trust/federation config. Never reuse a kube-apiserver token to bypass end-user authentication on a backend.

**A Kubernetes ServiceAccount token is not automatically a valid access token for every app**, nor is an end-user app token automatically a valid bearer token for kube-apiserver.

### 5.5. What Happens When a Pod Calls the Kubernetes API?

Suppose a Java app inside a Pod needs to read a ConfigMap to update runtime behavior:

1. Pod uses a dedicated ServiceAccount.
2. Projected token is read by the Kubernetes client SDK via in-cluster config if enabled.
3. API server authenticates the token and resolves `system:serviceaccount:...`.
4. Kubernetes authorizer checks `get configmaps` in that namespace.
5. API server returns data or `Forbidden`; the token alone grants no permissions.
6. The app must still authenticate HTTP end users at **a separate layer** for business endpoints.

If the app only needs static config, **ConfigMap volumes** or standard config delivery avoid needing API permissions altogether. Avoid unnecessary token mounts and RBAC just to read a port or URL.

## 6. Application User Authentication: IdP, Tokens, Sessions, and Business Logic

An application inside Kubernetes remains a standard web/API application: it must authenticate and authorize users per **application architecture**. Kubernetes does not add login pages, user/password stores, OIDC flows, or record-level authorization merely because containers run in Deployments.

### 6.1. Common Patterns

| Pattern | Client–App Credential | Enforcement Point |
| --- | --- | --- |
| Browser + server-side session | Short-lived session cookie (`Secure`/`HttpOnly`/`SameSite`, CSRF protection) | App/backend session store + authorization |
| Browser/mobile + OIDC Authorization Code + PKCE | OAuth/OIDC tokens or post-login session | IdP, token validation, and app AuthZ |
| API client using OAuth 2.0 access token | Bearer token with proper audience/scope and lifetime | API gateway and/or resource server |
| Backend service-to-service | OAuth client credentials/mTLS/workload federation | Service identity, scopes/policy |
| Small internal tool using basic auth | Authorization header over HTTPS if intentionally designed | App/proxy and credential store; avoid casually on large systems |

**OIDC (OpenID Connect)** is an identity layer atop OAuth 2.0; **OAuth 2.0** is a delegated authorization framework. An **ID token** informs an OIDC client that a user logged in, while an **access token** targets protected resource servers/APIs. Never substitute a web client's ID token for an access token unless the API is explicitly designed for it.

### 6.2. Application Login Flow with OIDC

~~~mermaid
sequenceDiagram
    actor User as End user
    participant Browser as Browser/App client
    participant IdP as OIDC Identity Provider
    participant Gateway as Ingress/Gateway
    participant API as Orders API
    User->>Browser: Open application
    Browser->>IdP: Authorization Code + PKCE
    IdP-->>Browser: Authorization code
    Browser->>IdP: Exchange code for tokens via secure flow
    IdP-->>Browser: Token/session per architecture
    Browser->>Gateway: HTTPS GET /api/orders + app credential
    Gateway->>API: Route request per configuration
    API->>API: Validate auth credential + business authorization
    API-->>Browser: 200/401/403 per business permissions
~~~

This diagram illustrates logical flow; in a **Backend for Frontend (BFF)** architecture, the server handles token exchange and sessions so frontend JavaScript never holds raw tokens. **Never put access/refresh tokens in URLs, query strings, logs, or browser `localStorage` by default**; choose flows and storage based on threat modeling, XSS/CSRF risks, and IdP guidance.

### 6.3. Validating JWTs Properly, Not Merely Decoding

When an access token is a **JWT**, the resource server should validate appropriately:

1. **Signature** using allowed algorithms and keys from a trusted issuer; never accept `alg=none` or arbitrary self-signed tokens.
2. **`iss`** matching an allowed identity provider/tenant.
3. **`aud`** matching the target API (e.g., `orders-api`); reject tokens issued for the Kubernetes API or another app.
4. **`exp`**, `nbf`, and timing rules with bounded clock skew.
5. **`scope`/roles/permissions** matching the business operation; never treat arbitrary claims as permissions.
6. **Tenant/resource ownership** per record—e.g., users read only their own orders.
7. Revocation/session freshness, replay protection, key rotation, and error handling as needed.

**Base64-decoding a JWT payload is not authentication.** Anyone can forge a string shaped like a JWT; trust claims only after signature, issuer, audience, and contextual checks pass completely.

Not every access token is a JWT; some are **opaque tokens** requiring introspection with the authorization server. Never try to decode opaque tokens or pass `id_token` instead of an access token to a resource server.

### 6.4. Business Authorization Does Not Stop at Roles

Suppose an app token carries scope `orders.read`. That may allow calling the order-reading API, yet not reading **every customer's orders**:

~~~text
User: customer-42
Scope: orders.read
Request: GET /api/orders/123

AuthN: valid token?               → yes
Coarse AuthZ: orders.read?        → yes
Resource-level AuthZ:
  order 123.owner == customer-42? → must verify
~~~

Skipping that final check introduces **Broken Object Level Authorization (BOLA/IDOR)**. Kubernetes RBAC cannot enforce `order.owner` or tenant boundaries inside your database.

## 7. Token Audience: Identical JWT Format Does Not Mean Identical Purpose

One of the most dangerous mistakes is **token audience confusion**: system A accepts a token minted for system B. When multiple services share one IdP, this happens whenever an API validates signature/issuer while **ignoring audience**.

### 7.1. Two JWTs Issued by the Same IdP

**Redacted and completely hypothetical** claim examples:

~~~json
{
  "iss": "https://login.example.invalid/tenant-one",
  "sub": "employee-42",
  "aud": "kubernetes-api-client",
  "exp": 1999999999
}
~~~

Another application token:

~~~json
{
  "iss": "https://login.example.invalid/tenant-one",
  "sub": "employee-42",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
~~~

Both payloads look similar—even sharing `iss` and `sub`—yet **each verifier must check that the token was issued for itself**. Kube-apiserver must not accept `aud=orders-api`; Orders API must not accept `aud=kubernetes-api-client` just because the same issuer signed it.

**Note:** client names, audiences, and claim formats vary by IdP and API server config. Values above are **illustrative only**, not a real Kubernetes OIDC setup; `aud` is also not always a single string.

### 7.2. Never Skip Audience Checks Because of a "Shared IdP"

Anti-pattern:

~~~text
if jwt.signature_valid and jwt.issuer_is_trusted:
    allow_request()
~~~

Insufficient—also verify:

~~~text
jwt.audience_contains_this_api?
jwt.not_expired_and_time_valid?
jwt.token_type_and_scope_appropriate?
request.principal_can_access_this_resource?
~~~

If an API accepts any token signed by the corporate IdP, a token minted for a low-sensitivity app can be replayed against a high-sensitivity API. That creates **cross-service token replay / confused deputy** risks.

### 7.3. "Identity" and "Permission" Are Not Equivalent

An OIDC token proves a user logged in, yet before executing a transaction the app must still check:

- Does the user hold valid scopes/roles for the action?
- Does the user belong to the right tenant?
- Does the resource belong to or share with the user?
- Is the account locked, needing step-up MFA, or outside policy conditions?
- For machine callers, does the client hold specific service-to-service rights?

**`sub` is strictly an identity**, never implicitly granting `orders.approve`. Likewise, ServiceAccount `system:serviceaccount:orders:api` never implicitly holds `get secrets`.

## 8. Services, Ingress, and Gateways Route Traffic—They Do Not Log Users In

Kubernetes networking objects:

- **Service** creates a logical address mapping to backend Pods.
- **Ingress/Gateway** uses controllers/implementations to expose HTTP/TCP/TLS traffic, route by hostname/path, and apply traffic features.
- **NetworkPolicy** defines L3/L4 connection rules across Pods/namespaces/IPs where enforced by the CNI.

**None of these objects inherently grant permissions to read business data.**

~~~mermaid
flowchart LR
    B["Browser / API client"] -->|"HTTPS + app credential"| GW["Ingress/Gateway"]
    GW -->|"Route to Service"| S["ClusterIP Service"]
    S --> POD["App Pod"]
    POD --> AUTH["Validate token/session"]
    AUTH --> AZ["Business authorization"]
    AZ --> DATA["Data store"]
    SA["ServiceAccount"] -.->|"Only if Pod calls K8s API"| K8S["kube-apiserver"]
    RBAC["K8s RBAC"] --> K8S
~~~

### 8.1. TLS Termination Differs from Authentication

An Ingress holding a valid TLS certificate for `orders.example.invalid` only proves the HTTPS endpoint identity and encrypts that transport segment. It **does not prove a user logged in** or is allowed to read orders.

With TLS termination at the gateway, the gateway → backend hop may run HTTP or HTTPS/mTLS depending on architecture. Platform teams must evaluate network trust, end-to-end TLS, cert rotation, and Service access controls.

### 8.2. Gateways Can Perform External Authorization, When Configured

Some Ingress controllers / Gateway implementations support:

- OAuth/OIDC login proxies.
- External authorization filters/services.
- JWT signature/issuer/audience validation.
- mTLS client identities.
- WAF/rate limiting/request policies.

These capabilities **depend on the controller, Gateway API extensions, and live configuration**; declaring `kind: HTTPRoute` alone never sends authenticated user identities to the app.

### 8.3. Header `X-User-Id` Is Not Authentication Proof

Mistake:

~~~text
Client sends:
  X-User-Id: admin

App:
  reads X-User-Id → treats caller as admin
~~~

Any client can forge headers. If an authentication proxy forwards user identities via headers, ensure:

1. The proxy uses a trusted identity source and performs real AuthN.
2. The proxy **strips/overwrites** client-supplied identity headers.
3. The backend **accepts requests strictly from the trusted proxy**, enforced via NetworkPolicy/mTLS or proxy authentication.
4. Direct Pod/Service access is blocked or the app validates credentials itself.
5. Multi-proxy forwarding headers and auditing are properly governed.

Even when receiving a verified user identity from a gateway, **the app must still enforce business permissions per resource/tenant** if the gateway lacks domain context.

### 8.4. Kubernetes NetworkPolicy and App Authorization Complement Each Other

~~~text
NetworkPolicy:
  "Only gateway Pods in namespace ingress-system
   may connect to app Pods on TCP 8080."

Application AuthN/AuthZ:
  "Only users with a valid session/token, scope orders.read,
   and matching tenant/owner may read orders."
~~~

NetworkPolicy does not inspect JWT claims or cookies; application auth does not stop other cluster Pods from attempting TCP connections without network policies. Sensitive systems require both layers.

## 9. One Business Request Can Involve Two Different Identities

Suppose `orders-api` exposes `POST /orders/{id}/dispatch`. When a user calls it, the backend updates order state and launches a Kubernetes Job to run processing.

~~~mermaid
sequenceDiagram
    actor User as User customer-42
    participant Edge as Gateway
    participant App as Orders API Pod
    participant Auth as App authorization
    participant K as kube-apiserver
    participant R as K8s RBAC
    User->>Edge: POST /orders/123/dispatch + app access token
    Edge->>App: HTTPS request across trust boundary
    App->>Auth: AuthN user + check order ownership/policy
    Auth-->>App: Allow orders.dispatch for order 123
    App->>K: Create Job using Pod's ServiceAccount
    K->>R: Can this ServiceAccount create jobs?
    R-->>K: Allow / Deny
    K-->>App: Created / Forbidden
    App-->>User: Appropriate business response
~~~

**Two independent authorization decisions:**

1. **App layer:** Is `customer-42` allowed to dispatch order 123?
2. **Kubernetes layer:** Is `system:serviceaccount:orders:orders-dispatcher` allowed to `create jobs.batch` in that namespace?

With only step 2, anyone able to hit the app endpoint could abuse the ServiceAccount's Job-creation privilege. That is a **confused deputy**: an application performing privileged actions for an unverified/unauthorized caller.

### 9.1. Do Not Forward Raw User Access Tokens to `kube-apiserver` by Default

An app access token targets the app API. Sending it to kube-apiserver:

- Will usually fail due to mismatched issuer/audience.
- Even if accepted under special federation configs, requires explicit AuthN/AuthZ design.
- Risks leaking user tokens in logs/proxies or misusing scopes.

For standard backend automation, **use a least-privilege ServiceAccount** to call the Kubernetes API, and **authorize the end user's business permissions beforehand**.

### 9.2. Separate ServiceAccounts by Function

Examples:

| Workload | Needs Kubernetes API? | ServiceAccount Design |
| --- | --- | --- |
| Web frontend serving HTML/JS | No | `automountServiceAccountToken: false` |
| Orders API querying database only | No | Do not mount API token if unneeded |
| Controller updating specific ConfigMaps | Yes | Dedicated SA, narrow Role for `get/patch configmaps` |
| Operator managing Jobs in namespace | Yes | Dedicated SA, matching Role for `create/get/watch jobs` |
| Backup agent reading Secrets | Only if genuinely needed | Dedicated SA/permissions under strict audit and threat model |

Never grant `cluster-admin` to "skip RBAC setup," and never share one broad SA across all apps in a namespace.

### 9.3. Service-to-Service Identity Is Not End-User Identity Either

When service A calls service B over mTLS or OAuth client credentials, B knows **service A** is calling. Yet if the call originated from end user U, B may still need an **authorized user context** to enforce business rules.

Never assume "service A is trusted, so every user behind service A can do anything." Design token exchange/on-behalf-of, delegation, audiences, and scopes per IdP/architecture. Avoid blindly forwarding raw user tokens across hops.

## 10. What Do Kubernetes `TokenReview` and `SubjectAccessReview` Do?

Kubernetes provides APIs to **check Kubernetes token identities** and **check Kubernetes API permissions**. They are often mistakenly assumed capable of replacing web-app authentication/authorization entirely.

### 10.1. `TokenReview` Validates Credentials Known to Kubernetes

The TokenReview API lets a trusted component **ask kube-apiserver to validate a token** supported by the API server, such as a ServiceAccount token carrying a declared audience.

Illustrative manifest structure (**do not apply with real tokens**):

~~~yaml
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: REPLACE_WITH_PLACEHOLDER_ONLY
  audiences:
    - example-audience
~~~

TokenReview output includes `status.authenticated`, `status.user.username/groups/uid/extra`, and `status.audiences` where applicable. **TokenReview cannot answer whether a user may read order 123**, nor can Kubernetes validate arbitrary app JWTs from every external issuer.

Calling TokenReview requires matching Kubernetes API permissions; this is sensitive, typically cluster-scoped, and never granted broadly. Never commit real bearer tokens in Git YAML or print tokens into terminal/chat history.

### 10.2. `SubjectAccessReview` Checks Kubernetes Permissions

A SubjectAccessReview can ask:

~~~text
Principal: system:serviceaccount:orders:orders-controller
Verb: get
Resource: configmaps
Namespace: orders

→ Does the Kubernetes authorizer allow this?
~~~

It **knows nothing** about business order ownership, app roles like `orders.approve`, or tenant policies. A cluster-management application may delegate authn/authz using TokenReview and SubjectAccessReview by design, yet that does not turn Kubernetes RBAC into a universal business authorization engine.

### 10.3. `SelfSubjectAccessReview` and `kubectl auth can-i`

`kubectl auth can-i` typically uses SelfSubjectAccessReview to ask what **the current credential** is allowed to do on the Kubernetes API:

~~~bash
kubectl auth can-i get pods -n auth-lab
kubectl auth can-i create deployments.apps -n auth-lab
kubectl auth can-i get secrets -n auth-lab
kubectl auth can-i create pods/portforward -n auth-lab
~~~

These checks **neither delete nor modify resources**, and tell nothing about app end-user rights. Outcomes depend on current context/user/namespace and active authorizers.

Compatible `kubectl` versions support `kubectl auth whoami` to print the current authenticated principal; on older versions, inspect safely via platform metadata rather than printing credentials.

### 10.4. Never Use Impersonation Casually

`kubectl auth can-i --as=<user> ...` or API impersonation evaluates another identity's permissions, yet **requires `impersonate` permissions**. Never assume anyone can run impersonation, and never grant broad `impersonate users/groups/serviceaccounts` just for labs.

If a cluster admin holds impersonate permissions, log the target identity, namespace, and test purpose; results reflect Kubernetes permissions at check time, not business API rights.

## 11. Designing a Spring Boot API: AuthN and AuthZ at the Right Layer

For a Java Spring Boot app deployed in a Deployment, protect HTTP APIs **at the Spring Security/resource server layer**, rather than expecting Kubernetes RBAC to enforce user checks.

### 11.1. Architecture Pattern Using OAuth 2.0 Resource Server

~~~mermaid
flowchart TD
    USER["Browser / mobile client"] --> IDP["OIDC/OAuth2 IdP<br/>Authorize + PKCE"]
    IDP --> TKN["App access token<br/>issuer + audience + scopes"]
    TKN --> ROUTE["Ingress/Gateway → Service"]
    ROUTE --> SEC["Spring Security Resource Server<br/>JWT verification/introspection"]
    SEC --> PERM["Business policy:<br/>role/scope + tenant/owner"]
    PERM --> HANDLER["OrdersController"]
    HANDLER --> DB["Orders database"]
    SA["Pod's ServiceAccount"] -.->|"Only if app must call kube-apiserver"| K["Kubernetes API"]
~~~

Partial **Spring Security 6.x Java code** illustration (not a complete project):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> {}));
        return http.build();
    }
}
~~~

Notes:

- Requires **Spring Security OAuth2 Resource Server/Jose** dependencies and matching issuer/JWKs/introspection settings.
- JWT verifier setup must validate **issuer, signature, expiration, and exact API audience**; **never assume every framework version/config validates audience automatically**. Depending on version, configure dedicated JWT validators/audience checks.
- Mapping `scope` → `SCOPE_orders.read` depends on IdP conventions and claim formatting.
- Public `/health` is illustrative for probes; production health endpoints should avoid leaking sensitive details.
- Scope checks on `/api/orders/**` **are not enough** to enforce order ownership/tenancy; business services must enforce ownership.
- The snippet omits full CSRF/CORS/session/security headers; design those per client type and threat model.

A request from a user lacking `orders.read` receives 401/403 at the **application layer**, regardless of how broad or narrow the Pod's ServiceAccount permissions are on the Kubernetes API.

### 11.2. Issuer and Audience Are Two Separate Configurations

**Placeholder configuration** example, not a live IdP:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.invalid/tenant-one
~~~

Issuer URI lets the resource server validate the issuer and discover JWKs in standard setups, yet **you must add audience validation for `orders-api` per framework version**. Never check only `iss` and accept every token from that issuer.

For opaque tokens, configure introspection with matching IdP credentials rather than assuming every token is a JWT. Never commit client secrets or private keys into source code or unprotected ConfigMaps.

### 11.3. Business Authorization Tied to Owner and Tenant

Illustrative Java pseudocode:

~~~java
public Order readOrder(String orderId, AuthenticatedUser user) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    if (!user.hasScope("orders.read")) {
        throw new ForbiddenException();
    }
    if (!order.tenantId().equals(user.tenantId())) {
        throw new ForbiddenException();
    }
    if (!order.ownerId().equals(user.subject())
            && !user.hasBusinessRole("orders.support")) {
        throw new ForbiddenException();
    }
    return order;
}
~~~

This is **intent pseudocode**, not standalone compilable Java. For complex rules, consider policy engines/authorization services with versioned policies. The takeaway: **never turn Kubernetes `get pods` permission into permission to read arbitrary orders**.

## 12. Special Hazard: Broad Kubernetes Permissions Inside a Compromised Pod

If an app suffers RCE/SSRF/arbitrary file read and its container holds a ServiceAccount token, an attacker can steal that token and call `kube-apiserver` with **the workload's permissions**.

### 12.1. Two Separate Lines of Defense

~~~text
App user token stolen:
  → impacts business APIs per token scopes, audience, TTL,
    session revocation, and app authorization.

ServiceAccount token stolen:
  → impacts Kubernetes API per RBAC, audience, TTL,
    token bound claims, and network/API access.
~~~

Both are serious, yet **blast radii differ**. An API server token holding `create pods` or `read secrets` enables cluster abuse even if business endpoints are thoroughly authenticated.

### 12.2. Minimal Hardening for Pods Not Needing API Tokens

~~~yaml
# Illustrative Pod template snippet for an HTTP-only app
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example.invalid/company/orders-api:v1
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

This is only part of a Pod spec; account for writable volumes, UIDs, networking, probes, and Pod Security policies. `automountServiceAccountToken: false` does not stop apps from using other credentials to call the API, yet removes default token exposure.

### 12.3. ServiceAccount Kubernetes API Permissions Must Stay Narrow

Example of a controller genuinely needing to read one ConfigMap:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: single-config-reader
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime"]
    verbs: ["get"]
~~~

When needed, bind this Role to the **exact ServiceAccount** via an approved RoleBinding. Verbs like `list/watch` with `resourceNames` carry field-selector nuances; this example uses strictly `get` to avoid confusion.

This adds zero roles to application business auth: the Role governs solely **Kubernetes API `get configmaps/orders-runtime`**.

### 12.4. Never Put Human Credentials in Images

Anti-pattern:

~~~text
Dockerfile:
  COPY ~/.kube/config /root/.kube/config

ENV KUBERNETES_TOKEN=<admin token>
~~~

Never do this. Admin kubeconfigs, long-lived tokens, private keys, and client secrets must never be baked into images, committed to Git, printed in logs, or passed via URLs/query strings. Use ServiceAccounts/workload identity/short-lived credentials and approved secrets management.

## 13. API Server `AuthenticationConfiguration` and IdP: Where SSO Actually Connects

A cluster can authenticate users via one or more mechanisms—**X.509 client certificates**, **OIDC/JWT authenticators**, **webhook token authentication**, or managed identity provider integrations. The platform team owns the trust between `kube-apiserver` and the issuer/user directory.

### 13.1. Adding "OIDC" in App YAML Does Not Enable `kubectl` Login

When an app declares:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.invalid/tenant-one
~~~

that affects **strictly the Spring app**, never updating kube-apiserver authentication config. For the API server to trust the same issuer, the platform team must configure the **API server authenticator**, token audience, claim mappings/group prefixes, and version/distribution-specific settings.

No namespace-level permission can modify cluster-wide API server AuthN.

### 13.2. Same IdP, Two App Registrations / Audiences

Typical architecture:

| Attribute | `kubectl` / Kubernetes API | Orders App |
| --- | --- | --- |
| IdP | Corporate SSO | Corporate SSO |
| Client registration | Kubernetes CLI/cluster client | Orders web/API client |
| Audience | API server per config | `orders-api` |
| User/group claims | Mapped to Kubernetes username/groups | Mapped to app user/roles/scopes |
| Authorization | RBAC/other authorizers | App permissions/tenant policy |
| Session/refresh | CLI plugin and IdP token handling | Browser session/BFF/token flow |
| Audit | Kube API audit | IdP/app API audit |

**An SSO-recognized user does not receive identical scopes/roles across every app registration**, and IdP group names do not automatically align with Kubernetes GroupBindings or business roles.

### 13.3. Trust Boundary of Authentication Webhooks

Kube-apiserver can use a webhook to validate bearer tokens. Here, an authentication webhook is a **component trusted by the API server to resolve Kubernetes principals**, not automatic HTTP login middleware on every Service inside the cluster.

Likewise, a **mutating/validating admission webhook** checking Pod YAML **is not an authentication webhook**. Similar naming hides the fact they run at **completely different stages** of API server request handling.

## 14. Practice A: Inspecting Kubernetes API Identity Without Reading Credentials

This section uses **read-only API calls or SelfSubjectAccessReview**, never deleting/modifying Pods, Roles, RoleBindings, or Secrets. It answers: **which principal does kube-apiserver see, and which Kubernetes operations are allowed?**

### 14.1. Safe Context Inspection

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl config view --minify
~~~

`kubectl config view --minify` redacts sensitive auth data by default, though output still contains endpoints/namespaces/user aliases. **Never pass `--raw` to print tokens or certificate private keys in reports.**

If the cluster supports `kubectl auth whoami`:

~~~bash
kubectl auth whoami
~~~

This reveals the Kubernetes principal authenticated by the API server—**not the web user logged into Orders API**. If unsupported on older `kubectl`, document the CLI version limit rather than guessing principal names from `users[].name`.

### 14.2. Querying Current RBAC Without Touching Production Resources

~~~bash
kubectl auth can-i get pods -n default
kubectl auth can-i list deployments.apps -n default
kubectl auth can-i get secrets -n default
kubectl auth can-i delete pods -n default
kubectl auth can-i create pods/portforward -n default
~~~

Outputs are `yes` or `no` per authorizer. **There is no single "correct" output**, as every kubeconfig/principal holds different rights. For an admin, `get secrets` may return `yes`; for a viewer, `no`. The goal is **observing and explaining**, not trying to turn everything into `yes`.

If an isolated test namespace exists, swap `-n default` for your permitted namespace. Never run an actual `delete pods` in production just to "prove `can-i`"; SelfSubjectAccessReview queries suffice.

### 14.3. Separating "Kubernetes Permitted" from "App Logged In"

Record actual results:

| Check | Result / Data | Layer |
| --- | --- | --- |
| `kubectl auth whoami` | Kubernetes user/groups if supported | Kubernetes AuthN |
| `can-i get pods` | yes/no | Kubernetes AuthZ |
| `can-i get secrets` | yes/no | Kubernetes AuthZ |
| `can-i create pods/portforward` | yes/no | Kubernetes AuthZ |
| `GET /api/orders` without app token | Requires separate test; cannot infer from `can-i` | Application AuthN/AuthZ |

**Part A PASS:** you can explain principal, Kubernetes resource verbs, and namespace **without confusing them with application user permissions**. If SelfSubjectAccessReview itself returns `Forbidden` due to cluster policy, record `BLOCKED: cannot query authorization review` and consult the platform team rather than granting RBAC yourself.

## 15. Practice B: Mock HTTP App Authentication in a Lab Namespace

This lab demonstrates:

1. Creating a ServiceAccount for a Pod **without auto-mounting a Kubernetes API token**.
2. Running a mock HTTP API with two endpoints:
   - `GET /health` returning HTTP 200 to any HTTP client reaching the Service.
   - `GET /private` returning **401** if a **public demo string** is missing/wrong in the Authorization header; returning **200** when that demo string matches.
3. Using `kubectl port-forward` to reach the Service; `port-forward` itself requires **Kubernetes API auth/RBAC**, while the HTTP API enforces its **own rules**.
4. Proving **Kubernetes Roles/RoleBindings/tokens are unnecessary for the app to return 200/401 based on the demo header**.

**Warning:** The string `demo-public-only-not-a-credential` in this lab **is intentionally public and is not a security credential**. Header comparison strictly **simulates** an authentication check to illustrate boundaries—it is **not a real OIDC/JWT/session implementation**, lacking replay protection, secret keys, or per-user authorization. **Never deploy this sample server to production/the Internet or use it to protect real data.**

### 15.1. Prerequisites and Safety Rules

- Use only a **test cluster** or dedicated assigned namespace; never alter production Ingress/Gateway/NetworkPolicy.
- Ensure rights to create the namespace (or use an isolated lab namespace), ConfigMap, ServiceAccount, Deployment, Service, and port-forward.
- Image `python:3.12-alpine` must be allowed by image policy/registry (or substitute an approved internal mirror).
- Tiny test footprint: two GET endpoints, zero databases/Secrets/PVCs.
- Zero real tokens, client certificates, employee logins, or corporate passwords.
- `ClusterIP` only—**never create LoadBalancer/NodePort/Ingress** exposing the lab.
- If namespace `auth-lab` already exists and is not owned by you, **never reuse or delete it**; pick another name and update manifests/commands consistently.

Check:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace auth-lab
kubectl auth can-i create namespaces
~~~

If approved and the namespace does not exist yet:

~~~bash
kubectl create namespace auth-lab
kubectl auth can-i create serviceaccounts -n auth-lab
kubectl auth can-i create configmaps -n auth-lab
kubectl auth can-i create deployments.apps -n auth-lab
kubectl auth can-i create services -n auth-lab
kubectl auth can-i create pods/portforward -n auth-lab
~~~

If permissions are missing, record `BLOCKED: insufficient lab RBAC`. Never create ClusterRoleBindings for yourself, copy admin kubeconfigs, or use `--as` to bypass policies.

### 15.2. Python Script Simulating HTTP Authentication

Save `auth-demo.yaml` containing four objects: ConfigMap with script, ServiceAccount, Deployment, and Service.

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: auth-demo-code
  namespace: auth-lab
data:
  server.py: |
    import hmac
    import json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    # PUBLIC TOY VALUE: not a real security password/token.
    DEMO_HEADER = "Bearer demo-public-only-not-a-credential"

    class DemoHandler(BaseHTTPRequestHandler):
        def respond(self, code, message, need_auth=False):
            payload = json.dumps({"message": message}).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            if need_auth:
                self.send_header("WWW-Authenticate", 'Bearer realm="demo-app"')
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == "/health":
                return self.respond(200, "healthy")
            if self.path == "/private":
                supplied = self.headers.get("Authorization", "")
                if not hmac.compare_digest(supplied, DEMO_HEADER):
                    return self.respond(401, "demo app authentication required", True)
                return self.respond(200, "demo private content: no real data")
            return self.respond(404, "not found")

        def log_message(self, format, *args):
            # Never log Authorization headers or cookies.
            return

    ThreadingHTTPServer(("0.0.0.0", 8080), DemoHandler).serve_forever()
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: auth-demo-no-api-token
  namespace: auth-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: auth-demo-api
  namespace: auth-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: auth-demo-api
  template:
    metadata:
      labels:
        app: auth-demo-api
    spec:
      serviceAccountName: auth-demo-no-api-token
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: python:3.12-alpine
          command: ["python", "-B", "/app/server.py"]
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: app-code
              mountPath: /app
              readOnly: true
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 32Mi
            limits:
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: app-code
          configMap:
            name: auth-demo-code
            defaultMode: 0444
---
apiVersion: v1
kind: Service
metadata:
  name: auth-demo-api
  namespace: auth-lab
spec:
  type: ClusterIP
  selector:
    app: auth-demo-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Boundary breakdown:**

- The ConfigMap holds HTTP code **and a public demo string**, containing no real Secrets or tokens.
- `automountServiceAccountToken: false` is set on both ServiceAccount and Pod; the Pod gets no auto-mounted projected Kubernetes API token.
- `ServiceAccount` remains a workload identity object, yet the HTTP handler **never queries Kubernetes RBAC** to authenticate app users.
- `readOnlyRootFilesystem: true` and `python -B` prevent root filesystem/`__pycache__` writes; the script mounts **read-only** from ConfigMap.
- The app runs non-root on port 8080 without privileged mode, hostPath, or API privileges.
- `Service.type: ClusterIP` keeps the endpoint inside the cluster network; learners use port-forward only when authorized.
- Public `/health` returns mock status containing no credentials or system internals.
- `/private` only distinguishes 401 vs. 200 responses. Checking an **intentionally public** string is not usable authentication outside the lab.

### 15.3. Deploy and Wait for the App to Become Ready

~~~bash
kubectl apply -f auth-demo.yaml
kubectl -n auth-lab rollout status deployment/auth-demo-api --timeout=180s
kubectl -n auth-lab get serviceaccount auth-demo-no-api-token
kubectl -n auth-lab get deployment,pods,services -o wide
kubectl -n auth-lab describe service auth-demo-api
~~~

If the Pod is not Ready, check:

~~~bash
kubectl -n auth-lab describe deployment auth-demo-api
kubectl -n auth-lab get pods -l app=auth-demo-api -o wide
kubectl -n auth-lab get events --sort-by=.lastTimestamp
kubectl -n auth-lab logs deployment/auth-demo-api -c api
~~~

Issues may stem from registry pull policies, Pod Security Admission denial, Python image differences, ConfigMap mount errors, or scheduling failures. **Never disable cluster security or modify production images just to make the lab green.**

### 15.4. Confirm the Pod Does Not Auto-Mount a Kubernetes Token

Inspect the Pod spec and ServiceAccount:

~~~bash
kubectl -n auth-lab get serviceaccount auth-demo-no-api-token -o yaml
kubectl -n auth-lab get deployment auth-demo-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'
kubectl -n auth-lab get deployment auth-demo-api \
  -o jsonpath='{.spec.template.spec.automountServiceAccountToken}{"\n"}'
~~~

Expect ServiceAccount `auth-demo-no-api-token` and `automountServiceAccountToken: false` on the Deployment. **Never run `kubectl exec ... cat /var/run/secrets/.../token` in the lab**, honoring the rule against reading or printing bearer tokens.

### 15.5. Verify Port-Forward Permission Before Testing HTTP

~~~bash
kubectl auth can-i create pods/portforward -n auth-lab
kubectl auth can-i get services -n auth-lab
kubectl auth can-i list pods -n auth-lab
~~~

If lacking `pods/portforward` permission, stop local access testing or use a platform-approved testing path. **Never grant cluster-wide port-forward rights** or create a public LoadBalancer to evade RBAC.

Open **terminal one** and keep this running throughout the test:

~~~bash
kubectl -n auth-lab port-forward service/auth-demo-api 18080:80
~~~

Port-forward uses a Kubernetes API stream to reach a Service-backed Pod. It is a **Kubernetes API permission** providing a direct path distinct from Internet traffic through Ingress; therefore, port-forward/exec permissions require tight governance. **It does not create app sessions or user privileges.**

### 15.6. Call the Application with an HTTP Client in Terminal Two

On Linux/macOS or environments with `curl`:

~~~bash
# 1. App health endpoint, requires no app credential
curl -i http://127.0.0.1:18080/health

# 2. Private endpoint, no app credential → HTTP 401
curl -i http://127.0.0.1:18080/private

# 3. Wrong public string → HTTP 401
curl -i -H "Authorization: Bearer wrong-public-demo-value" \
  http://127.0.0.1:18080/private

# 4. Matching lab public string → HTTP 200
curl -i -H "Authorization: Bearer demo-public-only-not-a-credential" \
  http://127.0.0.1:18080/private
~~~

On Windows PowerShell, use `curl.exe` if `curl` is aliased to `Invoke-WebRequest`; quoting/escaping rules vary by shell. **Use strictly the public demo string in terminals.** With real tokens, never put credentials in command-line arguments logged to shell history, process lists, or terminal outputs; use secret-safe input mechanisms supported by your organization.

Expected results:

| Request | App-Level Credential | HTTP Response |
| --- | --- | --- |
| `GET /health` | None | **200** with message `healthy` |
| `GET /private` | None | **401**, with `WWW-Authenticate: Bearer` |
| `GET /private` | Wrong demo string | **401** |
| `GET /private` | Matching demo string | **200** with mock data |

**What this proves:** the **Kubernetes API** allowed you to open a port-forward tunnel, yet the app still returned 401 without an **app-layer credential**. With the demo string, the app returned 200 **without creating any RoleBindings or fetching a ServiceAccount token**. The two checks are independent.

### 15.7. Accurately Interpreting Two Failure Modes

**Case A:**

~~~text
kubectl port-forward:
  Error from server (Forbidden): pods/portforward ...
~~~

This is a Kubernetes API authorization issue for the current principal. You **have no tunnel** to test the HTTP app this way. Do not judge `/private` behavior from a port-forward failure.

**Case B:**

~~~text
kubectl port-forward: forwarding established
curl GET /private: HTTP 401
~~~

Kubernetes permitted the tunnel; **the app** rejected the request for lacking the demo value in the Authorization header. Adding Kubernetes RoleBindings cannot fix an app 401.

**Case C:**

~~~text
kubectl port-forward: forwarding established
curl GET /health: HTTP 200
curl GET /private + demo header: HTTP 200
~~~

This is a **PASS for the simulation**, not proof that the app implements real OAuth2/OIDC. The lab intentionally uses a public string protecting zero sensitive data.

### 15.8. Do Not Confuse with `kube-proxy` or `kubelet` Authentication

Service routing via ClusterIP and port-forward involve networking/kubelet/API streams, yet **they do not turn kubelet or kube-proxy into application user login systems**. They are infrastructure transport/orchestration components, not replacements for business AuthN/AuthZ.

### 15.9. Evidence Table to Record

| Test | PASS Signal | Layer |
| --- | --- | --- |
| `kubectl auth can-i create pods/portforward` | Recorded accurately; `yes` if permitted | Kubernetes RBAC/AuthZ |
| ServiceAccount exists | `auth-demo-no-api-token` | Workload identity object |
| Deployment disables token automount | `automountServiceAccountToken: false` | Credential exposure control |
| Deployment and Pod Ready | Web app runs with zero crashes | Kubernetes workload |
| GET `/health` | HTTP 200 | Public app route |
| GET `/private` without token | HTTP 401 | App auth simulation |
| GET `/private` with wrong demo token | HTTP 401 | App auth simulation |
| GET `/private` with matching public demo token | HTTP 200 | App auth simulation |
| No RBAC binding created for app users | Script still returns expected HTTP statuses | Proves K8s RBAC independence |

**Do not report PASS merely because the Pod/Service started without verifying HTTP responses.** If lacking port-forward rights, report `BLOCKED: no pods/portforward` rather than opening unauthorized access paths.

## 16. Practice C — Answering Authorization Questions Without Minting New Tokens

This section is a **paper walkthrough and read-only inspection**—never invoking TokenRequest, extracting ServiceAccount bearer tokens, or granting extra RBAC to experiment.

### 16.1. Analyzing Four Independent Requests

| Request | Principal to Authenticate | Credential Receiver | Policy Deciding Access |
| --- | --- | --- | --- |
| `kubectl get pods -n auth-lab` | User in current kubeconfig | Kube-apiserver | Kubernetes AuthN + RBAC/authorizer |
| `GET http://127.0.0.1:18080/private` after port-forward | Lab HTTP client | Python demo app | HTTP demo Authorization header |
| `orders-api` Pod calling `GET /api/v1/namespaces/orders/configmaps` | ServiceAccount (if issued a token) | Kube-apiserver | Kubernetes AuthN + RBAC |
| Browser calling `GET /api/orders/123` | Application end user | App/Gateway + IdP | App AuthN + scope/tenant/owner |

A user with `cluster-admin` **does not automatically bypass `/private` in the lab** over HTTP, because the lab does not integrate Kubernetes identities into the HTTP handler. A browser holding a valid app token **does not automatically get a kubeconfig** or Kubernetes API permissions.

### 16.2. Two Hypothetical Cases to Avoid Confusing "Pod Users"

**Case 1:** Pod uses ServiceAccount `orders-reader` permitted to `get pods` in namespace `orders`; client sends an app token with scope `orders.read`.

~~~text
User app token:
  Can they view orders per app authz?  → must check.

Pod ServiceAccount:
  Can it get Pods via K8s API?         → yes if RoleBinding permits.

Neither answer implies the other.
~~~

**Case 2:** App Pod mounts no ServiceAccount token, yet a user logged in via valid OIDC.

~~~text
User → Orders API:
  App validates token → still serves business requests.

Orders API → Kubernetes API:
  No auto-mounted Pod credential → cannot call K8s API
  as the ServiceAccount merely because the ServiceAccount object exists.
~~~

### 16.3. When Running a Real Kubernetes-Interacting Backend Controller

Platform teams should design:

1. Dedicated ServiceAccount for the controller.
2. Projected token or workload federation with proper **audience and expiry**.
3. Strictly required RBAC verbs/resources/namespaces; use `resourceNames` where appropriate.
4. Separate authorization of business callers before the controller executes cluster actions.
5. Auditing Kubernetes API principals alongside app users and correlation IDs **without leaking tokens**.
6. Monitoring for 401/403s, expired tokens, RBAC denials, and retry behavior.
7. Procedures for revoking permissions/rotating tokens, handling long-running clients, and error budgets.

Never copy tokens from one Pod to another to "share permissions," and never create legacy long-lived ServiceAccount Secret tokens without special justification and security sign-off.

## 17. Separating Errors: Which Layer Produced 401 or 403?

An end-to-end request can traverse multiple systems:

~~~mermaid
flowchart TD
    Q["A request fails"] --> A{"kubectl command or app HTTP call?"}
    A -->|kubectl| B{"401/Unauthorized?"}
    B -->|Yes| C["Kube API AuthN: token/cert/issuer/audience<br/>expiry, exec plugin, API endpoint"]
    B -->|No, 403| D["K8s RBAC/authorizer:<br/>principal, verb, resource, namespace"]
    A -->|App HTTP| E{"Response from LB/Gateway or app?"}
    E -->|Gateway| F["Gateway auth filters, TLS, routing,<br/>external auth service, and logs"]
    E -->|App| G{"401 or 403?"}
    G -->|401| H["App authentication:<br/>cookie/token/issuer/audience/expiry"]
    G -->|403| I["App authorization:<br/>scope, role, tenant, ownership"]
~~~

This diagram covers common scenarios; in practice:

- Admission can also reject Kubernetes operations after AuthZ allows them.
- Gateways/proxies can return 401/403 on an app's behalf when auth filters are configured.
- An app may intentionally return 404 instead of 403 to avoid leaking resource existence.
- WAFs/rate limiters/backends/networks can return 429/5xx.

**Never rely on status code alone to decide where to add permissions.** Inspect request path, timestamp, response headers, logs, and identity context.

### 17.1. `kubectl` Reports Unauthorized

Example:

~~~text
error: You must be logged in to the server (Unauthorized)
~~~

Check in order:

1. Does `kubectl config current-context` point to the right cluster?
2. Which kubeconfig user reference, server endpoint, and CA are active?
3. Did the OIDC/SSO exec plugin session expire? Do you need to log in again per org workflow?
4. Does the token carry the right issuer/audience for the API server?
5. Has the client certificate expired or does CA trust mismatch?
6. Is the API server's authentication webhook/IdP integration failing?
7. Did someone accidentally use an **app access token** inside kubeconfig?

**Never fix this by grabbing a privileged ServiceAccount token or setting `insecure-skip-tls-verify: true`.** Fix the underlying credential/CA/issuer properly.

### 17.2. `kubectl` Reports Forbidden

Example:

~~~text
pods is forbidden: User "alice@example.invalid"
cannot list resource "pods" in API group ""
in the namespace "team-a"
~~~

The principal likely authenticated to the API server, yet the **authorizer denied `list pods`** in that namespace. Check:

~~~bash
kubectl auth can-i list pods -n team-a
kubectl auth can-i get pods -n team-a
kubectl config current-context
~~~

`get` and `list` are **two different verbs**; permission to `get` one Pod does not grant listing the namespace. If access is needed, submit a change request for a minimal RoleBinding/ClusterRoleBinding through the owner rather than asking for `cluster-admin` reflexively.

### 17.3. Browser SSO Login Succeeds, Yet the App API Still Returns 401

Investigation steps:

- Did the client actually attach the session cookie or access token to the API call?
- Do browser cookies have valid `Secure`, `SameSite`, `Domain`, `Path`, TTL, and CSRF protections?
- Do frontend and API share an origin, or are CORS/credentials/redirects interfering?
- Was an ID token mistakenly sent where an access token is required?
- Does the access token carry the API's `aud`, the IdP's `iss`, valid signature, and unexpired timing?
- Are IdP key rotation/JWKS caches updating properly?
- Did the gateway strip or alter the Authorization header?
- Are node/application clocks skewed relative to `exp/nbf`?

Never resolve this by granting `get secrets` to Pods or disabling Spring Security. Invalid tokens must be **refreshed or re-issued via the proper flow**, never accepted by bypassing validation.

### 17.4. App Returns 403 When User Is Already Authenticated

Investigation steps:

- Does the access token hold the required scope/role/permission for the action?
- Does the user belong to the right tenant and own the target object?
- Does the feature require step-up MFA or additional policies?
- Did app mappings from IdP groups/roles change?
- Is a gateway external-authorization or policy engine denying it?
- Did someone confuse a Kubernetes `RoleBinding` with an application role?

Never "fix" an app 403 by running `kubectl create clusterrolebinding ... --clusterrole=cluster-admin`. That only escalates cluster privileges and introduces a major vulnerability.

### 17.5. App Calling the Kubernetes API Returns 403

Example log entry:

~~~text
Forbidden: User "system:serviceaccount:orders:orders-api"
cannot create resource "jobs" in API group "batch"
in the namespace "orders"
~~~

This failure comes from **Kubernetes RBAC for the ServiceAccount**. Ask:

1. Does the app genuinely need to create Jobs, or should the architecture use a queue/separate controller?
2. Which ServiceAccount and namespace is the Pod running under?
3. Does the Role/RoleBinding specify exact `apiGroups: ["batch"]`, `resources: ["jobs"]`, `verbs: ["create"]`?
4. Are requested permissions broader than business logic requires?
5. Was the triggering end user **authorized at the app layer** first?

Only the permission/resource owner should adjust RBAC after review. **Never solve this by forwarding the end user's app token to `kube-apiserver`.**

### 17.6. App Calling the Kubernetes API Returns 401

Unlike 403, a 401 can mean:

- The workload lacks a valid token, or `automountServiceAccountToken: false` is set while code assumes the default path exists.
- The token expired and the SDK failed to refresh/reload the projected token.
- The token was issued for an external service audience, not the API server.
- Token issuer/signer/certificate validation mismatch.
- API server endpoint/CA/trust config mismatch.

Inspect **metadata/policies**, without dumping bearer tokens:

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl -n TEN_NAMESPACE get pod TEN_POD \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'
kubectl -n TEN_NAMESPACE get serviceaccounts
kubectl -n TEN_NAMESPACE describe pod TEN_POD
~~~

Note that `automountServiceAccountToken` on the Pod may be omitted to inherit ServiceAccount/default behavior. Never interpret blank output as `false`; inspect the ServiceAccount and live admission policy.

## 18. Securing Tokens, Sessions, and Headers in Kubernetes

### 18.1. Never Misuse Secrets or Kubernetes Tokens

| Anti-Pattern | Why Dangerous | Alternative |
| --- | --- | --- |
| Copy admin kubeconfig into container images | Compromised Pods gain long-term high privileges | Least-privilege workload SA, short-lived tokens |
| Log full Authorization bearer tokens | Tokens can be replayed from log systems | Redact tokens; log safe request IDs/subjects |
| Accept app JWTs solely on valid signature | Cross-audience/issuer confusion | Validate issuer, audience, expiry, scopes, tenant |
| Use Kubernetes ServiceAccount tokens as user session cookies | Wrong principal and lifecycle | App-managed OIDC/sessions |
| Put client secrets inside public ConfigMaps | ConfigMap read RBAC is often wider than Secret policy | Secret managers/Secrets with tight ACLs, rotation, and encryption |
| Forward raw user tokens indiscriminately across backends | Replay/leakage risk, audience mismatch | Designed OBO/token exchange/mTLS |
| Trust client-supplied `X-User-Id` | Client identity spoofing | Auth gateway strip/overwrite + mTLS/network trust or app validation |
| Use `--insecure-skip-tls-verify` to bypass CA errors | Risk connecting to spoofed servers | Fix CA/cert chain and endpoint |
| Grant `cluster-admin` to web services | RCE compromises the whole cluster | Narrow RBAC; separate controllers from web apps |
| Store refresh tokens in `localStorage` by default | XSS can steal tokens | BFF/session cookies and threat-model-appropriate flows |

### 18.2. Session Cookie Security

For browser apps, session cookies typically require:

- `Secure`: sent over HTTPS only.
- `HttpOnly`: blocks JavaScript cookie access.
- `SameSite`: matched to login/redirect flows; not a sole CSRF defense.
- Minimal path/domain scope; TTL, rotation, and logout/session invalidation.
- CSRF protection for state-changing requests when cookies attach automatically.
- XSS prevention, CSP/output escaping, and dependency hygiene.

**Kubernetes Ingress TLS does not configure cookies this way automatically.** Apps/BFFs and IdPs must manage session security explicitly.

### 18.3. Access Tokens and Refresh Tokens Differ

- **Access tokens** go to resource servers within scoped audiences/scopes and short lifetimes.
- **Refresh tokens** obtain fresh access tokens per IdP policy, making them highly sensitive and tightly restricted.
- **ID tokens** inform OIDC clients of login identity; never use them as default resource-server authorization.
- **Kubernetes ServiceAccount tokens** are workload credentials with their own audiences/expirations, replacing none of the three above.

Apps can use BFF/sessions to keep OAuth access tokens out of browser JavaScript entirely. Choose flows by threat model rather than forcing every system into one pattern.

### 18.4. TLS Between Components Does Not Authenticate End Users

~~~text
Browser --HTTPS--> Gateway --mTLS--> Orders API
~~~

mTLS between Gateway and Orders API proves the **connection came from a valid workload/proxy** if certificate validation is proper, yet the app still needs trusted sessions/tokens/delegated identities to know which user logged in and what business actions they are allowed to do.

**Service identity ≠ end-user identity.** This is the single most important distinction in service meshes, API gateways, and zero-trust service-to-service architectures.

### 18.5. Audit Across Both Domains

Kubernetes API audits should answer:

~~~text
Principal: system:serviceaccount:orders:orders-controller
Action: create jobs.batch
Namespace: orders
Time: ...
Result: allow/deny
~~~

Application audits should answer:

~~~text
End user: customer-42 (or authenticated app subject ID)
Business action: dispatch order 123
Tenant: tenant-a
Time/correlation: ...
Result: success/denied
~~~

When an app request triggers a Kubernetes Job, link audit trails with a controlled **correlation ID**—without logging bearer tokens, refresh tokens, or unneeded PII. Remember Kubernetes audit policies can capture request/response payloads depending on level; choose levels carefully to avoid logging Secrets/tokens.

## 19. Reviewing Boundaries and Selecting Controls

A production application commonly has five entry/exit paths:

~~~text
A. Internet / VPN end user → Gateway → Service → API Pod
B. Internal service / batch job → Service → API Pod
C. Operator → Kubernetes API → kubectl exec/port-forward/logs
D. API Pod → Kubernetes API via ServiceAccount
E. API Pod → external cloud/database via workload identity/credentials
~~~

Each path needs matching controls:

| Path | Authentication | Authorization | Supporting Controls |
| --- | --- | --- | --- |
| **A** | User login/session/OIDC | Business roles/scopes/tenant ownership | TLS, Gateway auth, rate limits, logging |
| **B** | Service identity/mTLS/OAuth token | Service scopes, caller policy, user delegation if needed | NetworkPolicy, workload federation, short TTL |
| **C** | Kubeconfig/SSO/client cert | Kubernetes RBAC `pods/exec`, `pods/portforward`, `pods/log` | API audit, approvals, least privilege |
| **D** | Bound ServiceAccount token | Kubernetes RBAC by verbs/resources | Token audience, API access, rotation, Pod hardening |
| **E** | External IAM/workload identity/client credentials | Cloud/database IAM or app policy | Egress policies, mTLS/TLS, secrets management |

### 19.1. "Network Reachability" Does Not Mean "Permission"

- Service DNS resolution and TCP connection prove **reachability** only.
- Working Ingress/Gateway routes prove **routing** only.
- Valid TLS server certs prove **server identity and encryption** per trust config.
- Valid app tokens prove **authentication** at the app verifier.
- Scopes/tenants/record ownership govern **business authorization**.
- Kubernetes RoleBindings apply strictly to **Kubernetes API actions**, replacing none of the above.

### 19.2. "Permission" Does Not Mean Working Network Paths

A ServiceAccount permitted to `get configmaps` may still fail to reach kube-apiserver due to network policies, DNS, TLS CAs, or broken API endpoints. A user with a valid app session can still receive 503 if backends are unready.

**Never respond to every API failure by granting more permissions.** Separate AuthN, AuthZ, admission, networking, TLS, availability, and application errors.

### 19.3. Ordered Checklist for User-to-Application Flows

1. Do DNS/TLS/Gateway routes reach the right app?
2. Are identity provider/login/session flows working?
3. Is the API receiving the expected cookie/access token?
4. Is the token passing signature/issuer/audience/time/token-type validation?
5. Is the app checking scopes/roles **and resource ownership/tenancy**?
6. Do Pod→database/downstream service paths, credentials, and permissions work?
7. If the app also calls the Kubernetes API, do ServiceAccount credentials and RBAC align?
8. Do logs/metrics/audits from **the layer returning the error** identify the root cause?

This beats blindly reacting with "user can't access, so add a RoleBinding."

## 20. Quick Diagnostic Matrix

| Symptom | Layer to Inspect | Priority Action |
| --- | --- | --- |
| `kubectl` cannot reach API server | Context, DNS, TLS, network | Check endpoint/CA/routes; never disable TLS |
| `kubectl` reports Unauthorized | Kubernetes authentication | Exec plugin, token expiry, x509, issuer/audience |
| `kubectl` reports Forbidden | Kubernetes authorization | `kubectl auth can-i`, RBAC verbs/resources/namespace |
| Pod apply rejected by webhook | Kubernetes admission | Pod Security/validating webhook and Events |
| `kubectl port-forward` Forbidden | Kubernetes RBAC subresource | `pods/portforward` permission; do not blame app 401 |
| Port-forward OK, `/private` returns 401 | Application authentication | Cookie/Authorization header, verifier/token |
| Valid app token, yet `/orders/123` returns 403 | Application authorization | Scope, tenant, ownership, policy |
| Browser SSO OK, yet API returns 401 | App token/session forwarding | Audience/issuer, cookie scope, proxy headers |
| Gateway returns 401 before reaching app | Gateway/external auth | Gateway controller logs and auth integration |
| HTTP 200 on `/health`, `/private` returns 401 | Public vs. protected routes | Intended pattern if health is public |
| SA Pod cannot call API: 401 | Workload credential/AuthN | Automount, TokenRequest/audience/expiry/rotation |
| SA Pod calling API returns 403 | Kubernetes RBAC | SA principal, Role/RoleBinding, verb, namespace |
| App reads ConfigMap, yet users still get 403 | Two independent permission layers | Business roles/tenant/owner |
| ServiceAccount token exists, yet app API is public | App fails to enforce AuthN | Add Spring Security/Gateway auth appropriately |
| App JWT for API A works on API B | Token audience confusion | Enforce exact aud, iss, token type, and scopes |
| App trusts client-sent `X-User-Id` | Header spoofing | Proxy trust/mTLS + strip/overwrite or app validation |
| RCE on app Pod running `cluster-admin` SA | Cluster privilege escalation | Revoke rights, incident response, least privilege |
| API audit shows SA, yet triggering user unknown | Missing app audit/correlation | Log end-user context separately without tokens |
| Response 503 after user logged in | Availability/routing | EndpointSlices, readiness, ingress logs, networking |
| Valid token signature, yet API still returns 401 | Audience/issuer/time/claims mismatch | Check verifier and IdP configuration |
| Kube API token placed in app Bearer header | Credential type confusion | Use audience-specific tokens; reject mismatches |
| ID token sent as access token | OAuth/OIDC token misuse | Send access token meant for resource server |
| Kubernetes RBAC grants `get` Pod, yet `list` fails | Different verbs | Separate `get`, `list`, `watch` |
| RoleBinding created, yet still Unauthorized | AuthN still failing | Fix credentials before AuthZ |
| Lab namespace Pod rejected by PodSecurity | Admission/pod spec | Fix securityContext/image per policy; do not bypass |
| HTTP auth demo returns 200 with public string | Expected simulation, **not security** | Never deploy demo server to production |

## 21. Applying This to Production Systems

Deploying an authenticated application on Kubernetes should split cleanly into **two workstreams**: Kubernetes platform and application security. Both teams collaborate without doing each other's jobs.

### 21.1. Kubernetes / Platform Workstream

1. Define kube-apiserver endpoints, CAs, API authentication providers, and SSO/exec plugin mechanisms.
2. Verify **username/group** mappings into Kubernetes RBAC/authorizers.
3. Provision namespaces, Roles/RoleBindings/ClusterRoleBindings under least privilege.
4. Create **dedicated ServiceAccounts** for workloads genuinely needing the Kubernetes API; never put admin kubeconfigs in Pods.
5. Configure Pod Security, projected token handling, workload identity federation, and network segmentation.
6. Restrict `pods/exec`, `pods/portforward`, `secrets`, and `impersonate` due to high security sensitivity.
7. Enable appropriate auditing and alerts on API 401/403s, admission failures, and denied actions.
8. Maintain credential rotation, revocation, cert expiry tracking, and incident response workflows.

### 21.2. Application Workstream

1. Pick **OIDC/OAuth2/sessions** tailored to browsers, mobile apps, SPAs, BFFs, and machine clients.
2. Register exact IdP clients/resource servers, issuers, audiences, redirect URIs, and PKCE.
3. Enforce app credential validation at a **clear trust boundary**: app or tightly integrated gateway—never mere routing.
4. Validate token signatures/iss/aud/exp/nbf, token types, key rotations, or opaque introspection.
5. Implement authorization combining **scopes/roles + resource ownership/tenancy**, not wildcard routes alone.
6. Secure cookies/sessions, CSRF/XSS, CORS, rate limits, refresh, and revocation.
7. Enforce TLS/HTTPS and strict proxy header trust per architecture.
8. Audit business actor, action, resource, result, and correlation ID; redact secrets.
9. Test 401/403/200, wrong-audience tokens, expired tokens, cross-tenant attempts, logout, and service-to-service calls.

### 21.3. Intersection of Both Workstreams

| Intersection | Shared Decision |
| --- | --- |
| Ingress/Gateway auth | Who validates user credentials; does the app re-validate? |
| Header forwarding | Which proxies are trusted; are identity headers stripped/overwritten? |
| App Pod calling `kube-apiserver` | Business authz first; dedicated ServiceAccount and narrow RBAC second |
| Workload identity federation | Token audience, issuer trust, and external service permissions |
| Secret storage | How app secrets/IdP client credentials are provisioned and rotated |
| NetworkPolicy | Which client/gateway Pods can reach backends; never skip app auth |
| Auditing | Linking end-user actions to SA actions when apps call Kube API |
| Incident response | Leaked app token vs. SA token: where to revoke/cut permissions |

**Avoid "linking Kubernetes RBAC to app roles" by default** just to simplify setup. If an organization builds a cluster-management app deliberately delegating identity/authz to Kubernetes, that is a **specialized architecture** requiring TokenReview/SubjectAccessReview, user delegation, audiences, RBAC, and dedicated threat modeling.

### 21.4. Example Proper Authorization for a Job-Launching Flow

Suppose an app includes a feature launching a report-processing Job:

~~~text
HTTP:
  POST /api/reports/weekly/run

App identity:
  user = analyst-42
  required business permission = reports.execute
  tenant = company-a

Kubernetes:
  Pod ServiceAccount = report-launcher
  allowed K8s resource = jobs.batch
  allowed verbs = create, get/watch as needed
  namespace = reports

Decision:
  [App] Does user hold reports.execute and access to this tenant?
  [Kube API] Can SA report-launcher create jobs.batch in reports?
~~~

If the app confirms business roles yet the SA lacks `create jobs`, the call fails at the Kubernetes layer; log the distinction for debugging. If the SA holds permission yet the user lacks `reports.execute`, the app must return 403 **before creating any Job**. Both policies are **additive gates**, never replacements for one another.

### 21.5. When Should an App Call the Kubernetes API Directly?

Not every app running on Kubernetes should touch Kubernetes APIs. Consider:

- **No API access needed** if the app just serves HTTP, reads mounted ConfigMaps/Secrets, or calls other services.
- **Narrow API access may be needed** for operators/controllers, job launchers, dynamic discovery, or cluster-management tools.
- **Split controllers** when cluster rights are sensitive while web exposure is high: the web app enqueues tasks; a separate controller with a narrow SA creates Kubernetes resources—both enforcing authz, auditing, and input validation.

A public endpoint wired straight to `create pods` or `create secrets` is a high-risk attack surface. Never let business users submit arbitrary YAML/Pod specs merely because they hold an `admin` role in the application.

## 22. Common Misconceptions

**"Once logged into Kubernetes, you can access every app inside the cluster."** False. Kube API login does not mint app sessions or tokens.

**"Once logged into an app via corporate SSO, you can run `kubectl`."** False. `kube-apiserver` needs its own trust/credentials and RBAC.

**"Sharing an IdP means tokens work everywhere."** False. Same issuer is insufficient; audience, token type, and scopes differ.

**"Kubernetes RBAC decides who can view orders."** Not by default; RBAC governs Kubernetes API operations, while apps govern business resources.

**"A RoleBinding granting `get pods` also opens `GET /orders`."** False. Those are completely separate HTTP endpoints and authorization systems.

**"ServiceAccount is the end user calling the app."** False. ServiceAccount represents the workload calling the Kubernetes API or verifiers trusting workload identity.

**"A Pod has a ServiceAccount, so it can call any Kubernetes API."** False. ServiceAccount AuthN does not grant broad RBAC.

**"ServiceAccount tokens always live in long-lived Secret objects inside Pods."** False. Projected bound tokens with expiration/audience dominate modern Kubernetes; exact behavior depends on cluster/version.

**"`automountServiceAccountToken: false` prevents users from logging into the app."** False. App user authentication is a separate system.

**"Disabling SA token automount guarantees the Pod cannot call the Kubernetes API in any way."** Insufficient; workloads could obtain other credentials or still have network paths to the API server.

**"Kubernetes API 401 and app 401 share one root cause."** False. Determine which layer returned the status and which credential was checked.

**"Kubernetes 403 always means the token is invalid."** False. AuthN may have passed while RBAC/authorizers denied the verb/resource.

**"When the app returns 403, fix the ClusterRoleBinding."** Wrong in virtually all business API cases; inspect app roles/scopes/ownership.

**"A RoleBinding can fix an app JWT audience mismatch."** False. RoleBindings do not replace app signature/iss/aud validation.

**"A decodable JWT is authenticated."** False. Signature, issuer, audience, expiration, and policy must all be verified.

**"Access tokens and ID tokens are identical."** False. They serve different purposes and recipients in OAuth2/OIDC.

**"Every access token is a JWT."** False. Some are opaque tokens requiring introspection.

**"Having scope `orders.read` lets you read every customer's orders."** False. Always enforce ownership/tenant and business policy.

**"Ingress TLS means the user is authenticated."** False. Server TLS does not replace user login or authorization.

**"Creating a Gateway HTTPRoute automatically adds OAuth login."** False. Explicit auth integration/controller config is required.

**"NetworkPolicy blocks users using JWT claims."** Not in standard Kubernetes NetworkPolicy; it operates at L3/L4.

**"HTTP header `X-User-Id` is always trustworthy."** False. Clients can spoof it unless a trusted proxy strips/overwrites it and the backend authenticates the proxy.

**"mTLS between two services proves which end user is calling."** False; it usually authenticates service/client identity, not the human user.

**"Having `port-forward` rights makes `/private` return 200 automatically."** False. Port-forward opens a network tunnel; app auth remains independent.

**"Having `kubectl exec` rights means an admin business role."** False. That is a sensitive Kubernetes subresource permission, unrelated to app roles.

**"Admission webhooks handle app user logins."** False. Kubernetes admission governs API resource mutations/validations, not app HTTP logins.

**"TokenReview validates arbitrary tokens from any OIDC provider."** False; only tokens supported by `kube-apiserver` per its config and matching audiences.

**"SubjectAccessReview knows whether a user can read order 123."** False. It evaluates Kubernetes API permissions, knowing nothing about business orders.

**"If a ServiceAccount can create Jobs, any app user can trigger Job creation."** False; the app must authorize callers beforehand to prevent confused-deputy attacks.

**"Logging full bearer tokens helps debugging."** False. Credentials can be replayed; log redacted metadata and correlation IDs.

**"Putting client secrets in a ConfigMap is safe in a private namespace."** Avoid. Use secret management with tight ACLs/RBAC and rotation.

**"Running all namespaces on `default` ServiceAccount with `cluster-admin` is convenient."** Extremely dangerous; maximizes blast radius upon Pod compromise.

**"An HTTP demo app using a public header is a real authentication system."** Absolutely not. It strictly teaches layer separation and must never leave the lab.

## 23. Self-Assessment Exercises

1. An operator runs `kubectl get pods` successfully yet receives HTTP 401 on `GET /api/orders`. Is this a contradiction? Why or why not?
2. A user logged into Orders API via OIDC; do they automatically get `delete pods` in `production`?
3. Distinguish Kubernetes API AuthN, AuthZ, and admission.
4. How does a Kubernetes RoleBinding differ from an application role `orders.approve`?
5. Is `users[].name` in kubeconfig guaranteed to be the username authenticated by `kube-apiserver`?
6. Why might the same IdP issue two tokens with identical issuers yet different audiences?
7. Does `kube-apiserver` automatically accept any JWT signed by the corporate IdP?
8. What should happen when an application resource server receives a valid-signature JWT whose `aud` belongs to the Kubernetes API?
9. If decoding a JWT reveals `role=admin`, can you trust it right away? What conditions must pass?
10. Why must an app check tenant and order owner even when the token contains scope `orders.read`?
11. Who does ServiceAccount `system:serviceaccount:orders:api` represent? Is it the customer clicking "Buy"?
12. Can a Pod with `automountServiceAccountToken: false` still authenticate and serve browser users?
13. A workload uses a ServiceAccount yet receives 403 on `create jobs.batch`. Which system denied it?
14. A workload uses a ServiceAccount yet receives 401 from the API server. Name at least four credential-related causes.
15. If an app leaves endpoints public without AuthN while its Pod uses a low-privilege ServiceAccount, is business data safe?
16. What does `kubectl auth can-i get secrets -n team-a` test? Does it check whether a user can read `/orders/123`?
17. Why are `pods/exec` and `pods/portforward` sensitive even though they are not end-user RoleBindings?
18. A user has `port-forward` permission yet receives 401 on `GET /private`. Should you edit Kubernetes RBAC or app authentication?
19. Which different aspects do Ingress TLS and app user authentication protect?
20. A gateway passes `X-Authenticated-User`. What is required so clients cannot spoof that header?
21. Is mTLS between service A and B sufficient to prove user U can read tenant T's data?
22. What does TokenReview verify, and why does it not replace app business authorization?
23. Can SubjectAccessReview answer `can create jobs.batch in namespace reports`? Can it answer `can approve payment 123`?
24. App endpoint `POST /jobs` receives a request from user U. Which checks must happen before the app uses its SA to create a Kubernetes Job?
25. When the app returns 403 while `kubectl auth can-i get pods` says `yes`, why can't you conclude RBAC is malfunctioning?
26. An SSO token meant for a mobile app is sent to an admin service and accepted. Which critical check was skipped?
27. Why should access tokens never go into URLs or logs, and refresh tokens not sit in `localStorage` by default?
28. Does `automountServiceAccountToken: false` replace NetworkPolicy or app AuthZ? Explain.
29. In the Python lab, why is `demo-public-only-not-a-credential` strictly a simulation and unsuitable for production auth?
30. Draw the two separate paths: `kubectl → kube-apiserver → RBAC` and `browser → Gateway → Orders API → business AuthZ`.
31. An app holds SA permission to read ConfigMaps yet fails to verify app access tokens. Which flaw can attackers exploit?
32. State three differences among an ID token, an OAuth access token, and a Kubernetes ServiceAccount token.
33. Why shouldn't an HTTP 503 during login automatically be blamed on token expiry or RBAC?
34. How do you correlate user audit events with Kubernetes Job creations without logging bearer tokens?
35. Propose a minimum checklist for safely deploying a new Spring Boot API with OIDC onto Kubernetes.

### Suggested Answers

- **Q1:** No; kubectl AuthN/AuthZ and app AuthN/AuthZ are independent.
- **Q2:** No; Kubernetes principals and RBAC are separate.
- **Q3:** AuthN identifies the caller, AuthZ decides API operations, admission validates/mutates eligible resource changes afterward.
- **Q4:** RoleBinding grants Kubernetes verbs/resources; app roles grant business permissions inside the app system.
- **Q5:** No; that is a kubeconfig alias; actual principal comes from the credential/authenticator.
- **Q6:** Two verifiers/resource servers serve different purposes and require distinct audiences.
- **Q7:** No; requires configured trust, issuer, audience, claim mappings, and validity checks.
- **Q8:** Reject on audience mismatch; never trust merely because the signature checks out.
- **Q9:** No; must validate signature/key/alg, iss, aud, exp/nbf, token type, and AuthZ.
- **Q10:** Prevent BOLA/IDOR and cross-tenant data access.
- **Q11:** Workload identity calling the Kube API, not an end user.
- **Q12:** Yes; business API auth uses separate tokens/sessions and does not require an SA token.
- **Q13:** Kubernetes authorizer/RBAC on kube-apiserver (or related policy).
- **Q14:** Missing/expired token, wrong audience, SDK not refreshing, issuer/trust mismatch, wrong API endpoint/CA config.
- **Q15:** No; low SA rights do not protect app data from unauthenticated/unauthorized HTTP callers.
- **Q16:** Kubernetes `get secrets` permission in the namespace; says nothing about business endpoints.
- **Q17:** Grants direct runtime/stream/network access bypassing normal ingress paths and potentially exposing data.
- **Q18:** App authentication; port-forward permission already opened the tunnel.
- **Q19:** TLS secures transport/server identity; app AuthN identifies users and AuthZ enforces business rights.
- **Q20:** Proxy must run real AuthN, strip/overwrite client headers, backend must trust only the authenticated proxy and still enforce app AuthZ.
- **Q21:** No; service identity differs from end-user identity, requiring tenant/user checks.
- **Q22:** Validates Kubernetes-recognized tokens by audience; has no concept of order owners/tenants.
- **Q23:** Yes for Kubernetes API operations; no for business payment actions.
- **Q24:** Validate app user token/session, scopes, tenant/permission, inputs, rate limits; then use least-privilege SA for Kube API + audit correlation.
- **Q25:** Two independent authorizers; app 403 is unrelated to `get pods` rights.
- **Q26:** Audience validation for the specific resource server, plus potentially token type/scope checks.
- **Q27:** Replay risk via logs/history/XSS; use secure credential storage and flows.
- **Q28:** No; only trims SA token exposure—NetworkPolicy and app AuthZ protect completely different layers.
- **Q29:** Public demo string with no issuer/signature/expiry/identity or real permission checks.
- **Q30:** One path authenticates/authorizes Kube API principals via RBAC; the other checks end-user sessions/tokens via business AuthZ.
- **Q31:** Confused deputy or business authorization bypass; SA privileges can be abused through app endpoints.
- **Q32:** ID tokens serve OIDC client identity, access tokens target resource server APIs, SA tokens target workload verifiers/Kube API audiences.
- **Q33:** 503 can stem from Service/EndpointSlice/upstream/reachability/readiness; inspect which layer returned it.
- **Q34:** Correlation ID, safe subject/action/namespace/timestamp, zero bearer tokens or secrets logged.
- **Q35:** OIDC/token validation (iss/aud/exp/JWKS), scopes + owner/tenant checks, TLS, least-privilege SA / `automount: false` if unneeded, Pod Security/NetworkPolicy, RBAC, auditing, 401/403 tests, and rollback.

## 24. Safe Deployment and Operations Checklist

| Category | What to Verify | Signals / Controls |
| --- | --- | --- |
| System separation | Kubernetes API and app API endpoints/trust boundaries clearly documented | Two distinct flows in architecture |
| Principals | Human operator, ServiceAccount, and app end user kept separate | Never conflate all three as one "user" |
| Kubeconfig | Right context, API endpoint, and CA | Never use `--raw` or `insecure-skip-tls-verify` in reports |
| Kubernetes API AuthN | Valid client cert, OIDC/SSO exec plugin, webhook, or SA token | Proper issuer/audience/expiry/trust |
| Kubernetes API AuthZ | Minimal Role/RoleBinding/ClusterRoleBinding | `kubectl auth can-i` by verb/resource/namespace |
| Sensitive rights | `secrets`, `pods/exec`, `pods/portforward`, and `impersonate` | Governed with approvals and auditing |
| Admission | Proper Pod Security, validating/mutating policies | Never confuse admission with app login |
| ServiceAccount | Which workloads actually need Kubernetes API access? | Dedicated SAs and narrow Roles |
| SA token mounts | Tokens mounted only when needed | `automountServiceAccountToken: false` where applicable |
| SA token lifetime | Projected/short-lived, right audience, SDK refresh | Never embed long-lived admin tokens |
| App AuthN | Browser/API clients use valid flows | OIDC code+PKCE, sessions/BFF, mTLS per threat model |
| App token verifier | Trusted signature/JWKS verification or introspection | Never decode claims without verifying |
| App token issuer | `iss` belongs to allowed IdP/tenant | Never trust arbitrary issuers |
| App token audience | `aud` matches this exact resource server | Reject tokens meant for Kubernetes or other APIs |
| App token expiry | `exp`/`nbf`/rotation and bounded clock skew | Reject expired tokens |
| Token types | ID, access, and refresh tokens used strictly as intended | Never use ID tokens as default API authz |
| App AuthZ | Scopes/roles **and** tenant/resource ownership | Test BOLA/IDOR, not just route roles |
| Gateway auth | Is gateway AuthN actually configured? | Never rely on HTTPRoute/Ingress TLS alone |
| Proxy header trust | Strip/overwrite identity headers; authenticate proxy | Never trust client-sent `X-User-Id` |
| NetworkPolicy | Strictly needed network paths; CNI enforcement verified | Never replace user auth with NetworkPolicy |
| TLS | TLS at client edge and internal hops as required | Valid certs, chains, termination, mTLS where needed |
| Cookies/sessions | `Secure`, `HttpOnly`, `SameSite`, CSRF, expiry | Keep session tokens out of JS/logs |
| Secret management | IdP client secrets/keys protected and rotated | Never bake into images or public ConfigMaps |
| Workload-to-K8s | App authz runs before SA triggers cluster actions | Prevent confused-deputy abuse |
| Auth error source | 401/403 logged with exact emitting layer | Never fix app 403s via Kubernetes RBAC |
| Auditing | Both Kube API audit and app business audit active | Correlation IDs; zero bearer tokens logged |
| Tests | Test missing/invalid/wrong-audience/expired tokens | Expect 401; valid token lacking permission returns 403 |
| Tenant tests | Same role in wrong tenant/owner must be rejected | Prevent cross-tenant data leaks |
| SSO failures | IdP outage, refresh/rotation, key rollover | Approved degraded modes/rollbacks |
| Incident response | Leaked SA token vs. app token handled in respective domain | Revoke/rotate rights, audit, containment |
| Ownership | Platform owns cluster AuthN/RBAC; app team owns business AuthZ | Clear RACI and change control |

### 24.1. Minimum Pre-Release Application Acceptance Tests

A safe acceptance test suite for an application:

~~~text
GET /health
  → 200 if endpoint is intentionally public for health checks

GET /api/orders without credentials
  → 401 per app authentication policy

GET /api/orders with invalid signature or wrong audience
  → 401

GET /api/orders with valid token lacking scope
  → 403 (or policy-specific denial leaking zero info)

GET /api/orders/123 with valid token, right scope, wrong owner/tenant
  → 403/404 per security and anti-enumeration policy

GET /api/orders/123 with valid token, right scope, matching owner/tenant
  → 200 if resource exists

kubectl auth can-i get pods -n <namespace>
  → yes/no per Kubernetes principal, independent of the six HTTP tests
~~~

Nothing in these HTTP tests requires granting `cluster-admin` to the application Pod. Real applications may add step-up MFA, refresh/logout, token revocation, rate limiting, CSRF, XSS, and session fixation tests.

### 24.2. Test Suite for Workloads That Genuinely Call `kube-apiserver`

~~~text
Kubernetes API principal:
  system:serviceaccount:orders:orders-controller

Tests:
  - get configmap orders-runtime → allowed per narrow Role
  - list secrets                → denied if unneeded
  - create clusterrolebindings  → denied
  - impersonate users           → denied
  - delete namespaces           → denied

Application:
  - user without reports.execute → app blocks before controller runs
  - authorized user              → app submits controlled request
  - controller touches only permitted namespaces/resources
~~~

This is a **conditional design and test matrix**, not an instruction to grant dangerous permissions just to try destructive actions. Use SelfSubjectAccessReview/SubjectAccessReview appropriately in approved lab environments to verify denies rather than attempting real deletions.

## 25. Lab Cleanup According to Ownership

If you completed only **Parts A/C**, no new resources need deletion. If you completed **Part B**, stop the `kubectl port-forward` process in its terminal first, then inspect the namespace:

~~~bash
kubectl config current-context
kubectl -n auth-lab get deployments,pods,services
kubectl -n auth-lab get configmaps,serviceaccounts
kubectl -n auth-lab get pvc
~~~

If `auth-lab` is a **shared platform-provided namespace**, **delete only the resources you created**:

~~~bash
kubectl -n auth-lab delete deployment auth-demo-api --ignore-not-found
kubectl -n auth-lab delete service auth-demo-api --ignore-not-found
kubectl -n auth-lab delete configmap auth-demo-code --ignore-not-found
kubectl -n auth-lab delete serviceaccount auth-demo-no-api-token --ignore-not-found
~~~

If namespace `auth-lab` **was created by you solely for this lesson**, confirmed free of anyone else's PVCs, Secrets, CustomResources, or workloads, and you are authorized to delete it:

~~~bash
kubectl delete namespace auth-lab
~~~

**Never delete shared namespaces**, ClusterRoles/ClusterRoleBindings, authentication webhooks, IdP configs, Kubernetes API credentials, or production Gateway/Ingress resources. `kubectl get all` **does not list every namespaced resource kind**; verify owners and scope before deleting.

### 25.1. Evidence-Classified Lab Report Template

~~~text
CLUSTER_CONTEXT:            <real authorized context>
NAMESPACE:                  auth-lab
KUBE_PRINCIPAL:             <auth whoami, if supported>
KUBE_AUTHZ_GET_PODS:        yes / no / blocked
KUBE_AUTHZ_PORTFORWARD:     yes / no / blocked
APP_DEPLOYMENT_READY:       yes / no
SERVICE_TYPE:               ClusterIP
SA_TOKEN_AUTOMOUNT:         false
APP_GET_HEALTH:             HTTP 200 / error + reason
APP_GET_PRIVATE_NO_HEADER:  HTTP 401 / error + reason
APP_GET_PRIVATE_WRONG_TOY:  HTTP 401 / error + reason
APP_GET_PRIVATE_TOY:        HTTP 200 / error + reason
LAB_CREDENTIALS:            public toy only; no real tokens
RUNTIME_ASSESSMENT:         two independent auth boundaries understood
CLEANUP:                    complete / follow-up owner
RESULT:                     PASS / BLOCKED / FAILED + evidence
~~~

Never fabricate results or paste real tokens into reports. Note that this text represents **authored instructional material**, not a claim that these lab commands have been executed against a live cluster.

## 26. Summary — Keep Both Identity and Permission Layers Separate

**Kubernetes API authentication** resolves which principal is calling `kube-apiserver` via kubeconfig/certificates/SSO bearer tokens/ServiceAccount tokens or other trusted mechanisms; **Kubernetes authorization** such as RBAC then determines which operations that principal may perform on Pods, Deployments, Secrets, Jobs, and Kubernetes resources. Admission further validates/mutates eligible API writes. Thus, `kubectl get pods` succeeding **does not authenticate users to applications running inside Pods**.

**Application authentication** belongs to the application or a purposefully designed auth gateway, usually built on OIDC/OAuth 2.0, session cookies, JWT access tokens, introspection, or service identities. **Business authorization** must check scopes/roles, tenants, owners, and policies against real business data. Services, Ingresses, Gateways, TLS, and NetworkPolicies provide routing, transport encryption, or network boundaries, yet **never replace user login and business permission checks**.

**A ServiceAccount is a workload identity**, not an end-user account. When an application uses a ServiceAccount to call the Kubernetes API, **two independent decisions** are required: first the app must authorize the caller's business request, and second `kube-apiserver` must authorize the ServiceAccount's operation under least privilege. Tokens require proper issuers, audiences, expirations, and protection; never turn Kubernetes tokens into app sessions, never trust JWTs merely because they decode, and never grant `cluster-admin` to fix application 401/403s. In production, verify each layer with independent evidence, maintain safe auditing, govern credentials, and keep rollbacks ready. **Accurately distinguishing who calls the Kubernetes API from who calls business APIs is the foundation of secure Kubernetes authentication, authorization, and operations.**
