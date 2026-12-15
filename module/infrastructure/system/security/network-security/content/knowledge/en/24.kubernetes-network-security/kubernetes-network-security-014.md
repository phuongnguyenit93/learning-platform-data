# Controlling ServiceAccounts When Accessing Services in Kubernetes

## Learning Objectives

After this lesson, you can:

1. Distinguish **Kubernetes ServiceAccount**, **Service** objects (`ClusterIP`/`NodePort`/`LoadBalancer`), **Kubernetes API server**, **workload identity**, **authentication**, **authorization**, and **network policy**.
2. Explain how Kubernetes authenticates a ServiceAccount when a Pod calls the **Kubernetes API** and why **RBAC does not decide whether Pod A can call Service B's HTTP API**.
3. Design per-workload/per-namespace ServiceAccounts under **least privilege**, avoiding reliance on the `default` ServiceAccount and restricting token mounting.
4. Understand **projected bound ServiceAccount tokens**, `audience`, `issuer`, `subject`, `expiration`, `TokenRequest`, `TokenReview`, token lifecycles, and avoiding credential leaks.
5. Protect service-to-service traffic with **network segmentation + service identity + mTLS or appropriate token authentication + per-resource/action authorization**, without mistaking labels/IPs for verified identity.
6. Apply patterns for **Kubernetes RBAC, ServiceAccount, projected token volumes, NetworkPolicy, and service-mesh AuthorizationPolicy** in a controlled manner.
7. Understand cloud workload identity federation, boundaries between Kubernetes tokens and cloud credentials, and risks including **token theft, confused deputy, privilege escalation, and cross-namespace/cross-cluster attacks**.
8. Build **allow/deny test matrices**, observe audit/telemetry, investigate 401/403/TLS/network failures, and practice an offline Python policy model.

## 1. Problem Statement: "Service Account Accessing a Service" Can Mean Many Things

Suppose a cluster runs two workloads:

- `checkout-api` in the `shop` namespace, running with ServiceAccount `checkout-sa`.
- `payment-api` in the `billing` namespace, reached via Kubernetes Service `payment-api.billing.svc.cluster.local`.

Operations wants **only trusted checkout workloads to call the payment API**, while any other Pod—even inside the cluster—must be denied.

Avoid three incorrect conclusions:

1. **"A Pod with a ServiceAccount is allowed by default to call every Service"** — false. A ServiceAccount is primarily a workload identity for the Kubernetes API and token-based identity systems; network paths and application authorization are separate layers.
2. **"Creating a RoleBinding for the ServiceAccount makes the HTTP Service reject callers lacking that role"** — false. Kubernetes RBAC governs requests sent to the **Kubernetes API server**, not requests to an application running behind Service `payment-api`.
3. **"A NetworkPolicy allowing source `checkout` authenticates ServiceAccount `checkout-sa`"** — false under standard Kubernetes NetworkPolicy: selectors match **pod/namespace/IP**, not application-layer ServiceAccount authentication.

When discussing "controlling ServiceAccount access to a service", specify **which service**:

- **Kubernetes API:** requests to the API server to read ConfigMaps, create Pods, update Services, read Secrets, etc. → Kubernetes authentication + RBAC/admission.
- **In-cluster application service:** HTTPS/gRPC/DB APIs behind a Service or Pod → network policy + TLS/mTLS/JWT + application or service mesh authorization.
- **Cloud managed service:** object storage, secrets manager, queues, cloud APIs → cloud workload identity/IAM, provider OIDC federation/agents, and endpoint/network controls.
- **Control/observability service:** Envoy admin, metrics, cert manager, service discovery → dedicated identity and permissions, avoiding admin privileges just to read metrics.

This lesson belongs to the **Kubernetes Network Security** chapter in the `SECURITY_NETWORK_SECURITY` module covering segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless, cloud, and secure network architecture. It bridges **Kubernetes RBAC** with **network-layer and service-identity security policies**.

> **Principle:** **A ServiceAccount identifies a workload via Kubernetes mechanisms; whether a workload may connect or perform operations on a service must be governed at the appropriate enforcement point.** Never turn "holding a token" into blanket network access.

### 1.1. Terms to Distinguish

| Term | Role | What It Does Not Provide Automatically |
|---|---|---|
| **ServiceAccount (SA)** | Namespaced identity object for workloads | Firewall; HTTP business API authorization |
| **`spec.serviceAccountName`** | Specifies which SA a Pod uses | Guarantee the Pod is uncompromised |
| **Service `ClusterIP`** | Provides stable virtual IP/DNS for backend endpoints | Authorization based on caller SA |
| **Kubernetes API server** | Cluster management API authenticating callers and enforcing RBAC/admission | Checking every HTTP request hitting an application Service |
| **Role/RoleBinding** | Grants Kubernetes API resource permissions within scope | Permission to call `/payments` on an application |
| **NetworkPolicy** | Restricts L3/L4 traffic to/from selected Pods when CNI enforces | Native authentication of users, JWTs, or SAs |
| **Service mesh identity** | Workload identity attested via CA/mTLS per product | Blanket permission for every API method |
| **mTLS** | Mutual TLS authentication using certificates | Record-level payment authorization |
| **OIDC/JWT token** | Carries claims validated against issuer/audience/signature/lifetime | Protection against replay or over-scoped roles by itself |
| **Workload Identity Federation** | Links workload identity to cloud identity per provider config | Least-privilege cloud permissions by default |
| **AuthorizationPolicy** | Policy enforced by mesh/gateway for identity-aware traffic | Proof that backend code is bug-free |
| **Admission policy** | Controls accepted resource specs at create/update time | Runtime API protection |

## 2. ServiceAccount Identity and Trust Boundaries

### 2.1. ServiceAccounts Are Namespaced Resources

Kubernetes ServiceAccounts are scoped per namespace. Conceptually, a workload is identified in the Kubernetes API as:

```text
system:serviceaccount:<namespace>:<serviceaccount-name>

Examples:
system:serviceaccount:shop:checkout-sa
system:serviceaccount:billing:payment-sa
```

The name `checkout-sa` **is not globally unique across namespaces**, and an identically named namespace in a **different cluster** does not imply the same identity or trust domain.

A Pod declares:

```yaml
spec:
  serviceAccountName: checkout-sa
```

When created, it uses the `checkout-sa` ServiceAccount inside the **Pod's namespace** if present and permitted by admission controls.

### 2.2. Where Does "Authenticated as SA" Hold Meaning?

A **ServiceAccount bearer token** verified by Kubernetes or a configured verifier proves the token binds to that SA identity, bounded by **issuer, audience, lifetime, and bindings**.

However:

- A token can be stolen and replayed until expiration or revocation via applicable mechanisms.
- SA identity identifies the **workload account** issued the token—it does not prove the calling process runs trusted code or that a business user approved the request.
- A backend that merely reads `X-Service-Account: checkout-sa` has **zero** proof of identity; clients can forge headers arbitrarily.
- Running in namespace `shop` does not grant a Pod the rights of every SA in `shop`. Rights depend on tokens/credentials and how services authenticate them.
- Applications may run with an over-privileged SA, magnifying impact if its token leaks.

### 2.3. Identity Differs from IP, Tags, and Labels

A network policy matching:

```yaml
podSelector:
  matchLabels:
    app: checkout
```

selects **Pods labeled** `app=checkout` in the target namespace. That **does not guarantee the Pod actually runs** `serviceAccountName=checkout-sa`, nor does it verify cryptographic identity.

Labels are controlled by principals permitted to create/edit Pods. Permissions to alter labels or pick ServiceAccounts must be constrained by RBAC/admission; otherwise an attacker able to deploy Pods can label themselves into network allowlists.

## 3. Four Policy Layers That Must Work Together

```mermaid
flowchart LR
    W["Pod checkout\\nSA checkout-sa"] --> NP["CNI / NetworkPolicy\\nReachability L3/L4"]
    NP --> M["mTLS / identity proxy\\nAuthenticated principal"]
    M --> AZ["Service Authorization\\nWho may call what?"]
    AZ --> P["Payment application\\nBusiness authorization"]
    W --> K["Kubernetes API\\nServiceAccount token"]
    K --> RB["API authentication + RBAC"]
    W --> C["Cloud service\\nWorkload identity / IAM"]
```

### 3.1. Layer 1 — Kubernetes API Authorization

When `checkout-api` calls the Kubernetes API to read a specific ConfigMap, the API server authenticates the token and checks **RBAC**. A RoleBinding governs only verbs/resources within the role's scope.

### 3.2. Layer 2 — Network Reachability

When `checkout-api` calls `payment-api.billing.svc.cluster.local:8443`, CNI/network gateways/cloud firewalls decide whether packets reach the target based on policy and datapath.

**Standard NetworkPolicy has no `serviceAccountName` field to match flows.** Some CNIs/vendor extensions offer SA-based identity selectors; consult product capabilities and verify enforcement rather than assuming standard Kubernetes NetworkPolicy supports it natively.

### 3.3. Layer 3 — Service Identity and mTLS/Tokens

A sidecar/gateway or the application itself verifies:

- Which workload identity is attested by the client's mTLS certificate from a trusted CA?
- Or does the client present a token with valid **issuer/audience/signature/expiry/binding**?
- Were claims extracted from a **trusted verifier**, rather than client-supplied headers?
- Is a trust domain or federation rule enforced across clusters?

This links **SA identity to service call authorization** when an appropriate mesh or identity broker is used.

### 3.4. Layer 4 — Application/Business Authorization

Even when `checkout-sa` is authorized to call `payment-api`, the application must still verify:

- Which API method/path is allowed (`POST /charges` vs. `GET /admin/export`).
- Which tenant/order/customer the caller may operate on.
- Scopes, rate limits, idempotency, and input validation.
- End-user identity when acting on behalf of a user.
- Audit trails and deny verdicts.

**Workload identity does not replace end-user authorization.** A trusted service can be compromised or abused as a **confused deputy**.

## 4. Pod ServiceAccounts: Creation, Usage, and Restrictions

### 4.1. Never Share One Default Account Across All Workloads

Every namespace typically has a `default` ServiceAccount. If a Pod omits `serviceAccountName`, it normally runs with that namespace's `default` SA.

Good practice:

- Provision a **dedicated ServiceAccount per workload or group of workloads sharing identical trust requirements**.
- Name accounts by function: `checkout-sa`, `payment-sa`, `metrics-reader-sa`.
- Avoid `default` for sensitive workloads where explicit identification is required.
- Never grant elevated rights to `default` in a multi-workload namespace.
- Enforce ownership and admission guardrails preventing Pods from arbitrarily selecting privileged SAs.
- Never create a single org-wide SA bound to `cluster-admin`.

### 4.2. A ServiceAccount Is Not Inherently a Long-Lived API Token

A ServiceAccount is an **identity object**, while a token is a **credential** issuable via different mechanisms. In modern Kubernetes, default Pod tokens are typically **projected, time-bounded, and kubelet-rotated**, not static infinite Secret-based tokens.

Legacy cases or manually created Secret tokens may still exist. Never keep long-lived ServiceAccount tokens as shared passwords when **short-lived bound tokens, workload identity, or mTLS** are available.

### 4.3. Disable Automounting Kubernetes API Tokens When Unneeded

For example, an HTTP service calling internal APIs over mTLS with zero need for the Kubernetes API:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-sa
  namespace: shop
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      serviceAccountName: catalog-sa
      automountServiceAccountToken: false
      containers:
        - name: catalog
          image: registry.example.test/catalog@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
```

**Illustrative manifest only**: placeholder digest; org must supply namespace/registry/app. Do not deploy verbatim.

Meaning:

- `serviceAccountName` assigns the Pod a stable SA identity in config.
- `automountServiceAccountToken: false` prevents automatically mounting the default Kubernetes API token when unneeded.
- A **service mesh may issue workload credentials via its own mechanism**; do not assume disabling token automount leaves every mesh/identity integration untouched or broken without testing.
- The SA still exists and can appear in RBAC subjects; suppressing token mounts removes one credential exposure path without stripping all RBAC rights.
- Pods allowed to declare **explicit projected token volumes** can still receive tokens, so review all Pod volumes.

### 4.4. Automount Precedence

Both `PodSpec` and `ServiceAccount` expose `automountServiceAccountToken`. When specified on the **`PodSpec`**, the Pod-level setting generally takes precedence over the SA's setting.

Therefore, setting `automountServiceAccountToken: false` solely on the SA does not guarantee protection across all Pods: inspect **actual manifests, admission policies, and declared projected volumes**.

## 5. RBAC: Least-Privilege Permissions for the Kubernetes API

### 5.1. Example: Reading One Named ConfigMap Only

Suppose a workload needs to read ConfigMap `checkout-public-config` in namespace `shop`. A namespaced Role can limit access:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-sa
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["checkout-public-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-read-config
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout-sa
    namespace: shop
roleRef:
  kind: Role
  name: checkout-config-reader
  apiGroup: rbac.authorization.k8s.io
```

This **permits only `GET` on the exact named ConfigMap**, omitting broad `list` or `watch`, denying Secret reads, and conferring zero authorization for `payment-api`'s business API.

### 5.2. Avoid Overly Broad Permissions

| Mistake | Impact | Right Practice |
|---|---|---|
| `cluster-admin` on app SAs | Nearly full cluster takeover if token leaks | Narrow Role per resource/verb |
| Namespace-wide `secrets get/list` | Leaks credentials of sibling workloads | Restrict access; omit entirely if unneeded |
| Unrestricted `pods create` or controller edits | Attacker deploys Pods claiming privileged SAs/volumes | Admission, policies, and namespace/role separation |
| Ungoverned `roles`/`rolebindings` `bind`/`escalate` | API privilege escalation | Block RBAC escalation verbs |
| Shared SA across all microservices | Poor audit attribution, wide blast radius | Distinct SA per service |
| Broad `impersonate` grants | Impersonate other API subjects | Tight administrative scoping and audit |
| Public-facing app allowed to mutate `Service`/`NetworkPolicy` | Can alter network boundaries post-compromise | Grant zero unneeded write permissions |
| Namespace admins freely mounting privileged SA tokens | Token theft/misuse | Admission and ownership policies |

**"Least privilege" goes beyond `get` vs. `list`.** Rights to create workloads, `exec`, read Secrets, edit RoleBindings, or assign SAs can indirectly yield broader access.

### 5.3. `RoleBinding` and `ClusterRoleBinding`

- `Role` defines permissions inside a namespace.
- `RoleBinding` binds subjects to a `Role` or `ClusterRole` granting permissions within the **binding's namespace**, per resource scope.
- `ClusterRole` defines cluster-scoped permissions or reusable permission sets.
- `ClusterRoleBinding` operates cluster-wide and is highly sensitive.
- ServiceAccount subjects must specify the exact **namespace** in the binding.

**Do not reach for `ClusterRoleBinding` merely because workloads span several namespaces**; prefer explicit per-namespace bindings within required scope.

### 5.4. RBAC Is Not a Service's HTTP Policy

Giving `checkout-sa` a Role to `get configmaps` does not cause the Kubernetes API server to "approve" TCP connections to `payment-api:8443`. Kubernetes Service routing can still deliver packets if network paths allow.

To ensure payment accepts only checkout, add **identity verification and authorization** at the payment app, API gateway, or service mesh.

## 6. ServiceAccount Tokens: Structure and Risks

### 6.1. Modern Token Concepts

A ServiceAccount token is typically a JWT with key claims:

| Claim / Attribute | Verification Meaning |
|---|---|
| `iss` | Token issuer: who signed/issued it |
| `sub` | Subject, typically representing the ServiceAccount identity |
| `aud` | Audience: intended relying parties |
| `exp` | Expiration timestamp |
| `nbf`/`iat` | Not-before / issued-at timestamps where present |
| Kubernetes private claims | SA/namespace/Pod binding details depending on version and token type |
| Signature / `kid` | Selects verification key and proves cryptographic authenticity |
| Bound object | Optionally binds the token to a Pod/object, tying lifetime to that object |

**Not every token carries identical claims**: version, issuer, and issuance path matter. Anyone can base64-*decode* a JWT without *verifying* it; reading decoded payloads **never** proves a token valid.

### 6.2. `TokenRequest` and Projected Bound Tokens

The Kubernetes `TokenRequest` API issues short-lived tokens scoped to `audiences`, `expirationSeconds`, and optional object bindings. Kubelet manages refreshing **projected ServiceAccount tokens** inside Pods.

Advantages over static tokens:

- Limits **validity lifetime**.
- Limits **audience** when enforced by verifiers.
- Ties lifetime to Pod/ServiceAccount lifecycle and binding metadata.
- Reduces copying long-lived tokens into Secrets or repositories.
- Provides workload identities for token federation/identity gateways when configured.

**Short-lived tokens are not single-use tokens.** If stolen, an attacker can replay them within the issuer/audience/expiry window subject to binding/revocation checks enforced by the verifier.

### 6.3. Tokens for Kubernetes API vs. Tokens for Application Services

A single Pod may hold:

- A token whose audience targets the **Kubernetes API** (if needed).
- A **separate projected token** with audience `payments-api` meant strictly for a relying party configured to verify that audience.
- Mesh-issued credentials (mTLS certificates/workload identities) within a trust domain.

**Never forward the default Kubernetes API token to every service.** Relying parties should reject API-server tokens, and sending bearer tokens to untrusted targets risks credential theft.

## 7. Projected Tokens Scoped to a Specific Service

### 7.1. Dedicated-Audience Pattern

An application presents a ServiceAccount token to a controlled identity-aware gateway configured for audience `payments-api`.

```yaml
# ILLUSTRATIVE DEPLOYMENT: contains no real runnable app and does not
# replace TokenReview/OIDC verification design on the payment side.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-sa
  namespace: shop
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      serviceAccountName: checkout-sa
      automountServiceAccountToken: false
      containers:
        - name: checkout
          image: registry.example.test/checkout@sha256:REPLACE_WITH_REAL_DIGEST
          volumeMounts:
            - name: payment-identity
              mountPath: /var/run/identity
              readOnly: true
      volumes:
        - name: payment-identity
          projected:
            sources:
              - serviceAccountToken:
                  path: payment-token
                  audience: payments-api
                  expirationSeconds: 3600
```

Under appropriate config, kubelet maintains `/var/run/identity/payment-token`. Key boundaries:

1. `automountServiceAccountToken: false` blocks the **default mount**; explicitly declared `projected` volumes still supply tokens.
2. Read tokens from **files**, never printing them into logs, environment variables, or traces.
3. Applications must reload the file after kubelet rotates it, never caching bearer tokens forever.
4. `expirationSeconds` is a requested duration subject to API-server bounds/policies; never hardcode an assumption of exactly 3600s on every cluster.
5. `audience: payments-api` only protects if the relying party **validates audience** and issuer; `audience` is not a secret.
6. Payment tokens **must not** work as Kubernetes API credentials when audiences differ.
7. Never mount credentials into unneeded sidecar/init containers; volumes are attached per container and need explicit review.
8. Never trust a Pod **self-declaring** `serviceAccountName` over HTTP; validate tokens/credentials cryptographically.

### 7.2. How Callers Present the Token

Logical client flow:

```text
1. Read /var/run/identity/payment-token at request time.
2. Connect over HTTPS to payment gateway with certificate verification.
3. Send Authorization: Bearer <short-lived-token> over the protected channel.
4. Gateway verifies token and populates internal verified-identity context.
5. Authorization policy checks if SA checkout-sa may invoke this action.
6. Backend also checks tenant, order ID, end-user context, and business logic.
```

**Never record real tokens in documentation, shell histories, proxy access logs, or SIEM events.** JWT payloads may expose internal metadata and bearer tokens are active credentials.

## 8. Verifying Tokens Service-Side: Beyond Decoding JWTs

### 8.1. Two Verification Approaches

**Approach A — Kubernetes `TokenReview`:** a trusted verifier calls the Kubernetes `TokenReview` API to validate token and audience against the API server. Fits architectures wanting Kubernetes itself to validate token validity and object bindings.

**Approach B — OIDC/JWT validation:** a relying party validates signatures via trusted issuer/JWKS, issuer, audience, expiry, and claims, alongside lifecycle/binding/revocation checks suited to the threat model.

Key differences:

- Offline signature/claim checks **may miss tokens invalidated when a Pod/ServiceAccount was deleted**, lacking live object state.
- `TokenReview` queries live cluster context from the API server, introducing an API-server dependency and requiring verifier permissions.
- Relying parties must reject tokens from arbitrary issuers regardless of syntactic JWT validity.
- Enforce an **audience allowlist**, never blindly trusting whatever `aud` appears inside the incoming token.
- Identical namespace/SA names can exist across multiple clusters; bind **cluster issuer/trust domain** into identity policies.

### 8.2. Illustrative `TokenReview` Request

```yaml
# Kubernetes authentication.k8s.io/v1 TokenReview example.
# Never insert real tokens into docs or unprotected files.
apiVersion: authentication.k8s.io/v1
kind: TokenReview
spec:
  token: "REPLACE_ONLY_IN_TRUSTED_VERIFIER"
  audiences:
    - payments-api
```

After the API server responds, the verifier must inspect **`status.authenticated`, identity, audiences, and errors**—never infer validity merely from an HTTP 200 on the `TokenReview` call.

Verifiers creating `TokenReview` objects require appropriate API permissions; **never grant broad `TokenReview` creation to arbitrary workloads or clients**. Token verification belongs in a **hardened gateway/identity service**.

### 8.3. Minimum Verification Steps for a Relying Party

1. Accept tokens solely over authenticated TLS or equivalent protected channels.
2. Verify **issuer/trust domain** against an allowlist.
3. Verify cryptographic signatures using pinned trusted algorithms/keys; reject token-chosen algorithms.
4. Verify `aud` matches the verifier resource.
5. Check `exp`, `nbf`, reasonable clock skew, and required token binding/lifecycle rules.
6. Validate `sub`, namespace, ServiceAccount, and cluster identity.
7. Map verified identity to **roles/actions** per approved policy.
8. Reject missing claims, malformed tokens, expired tokens, or non-matching policies.
9. Log **decision and identity**, never logging raw tokens.
10. Test positive, negative, replay, expired, wrong-audience, and wrong-issuer cases in authorized labs.

**A validly signed token with the wrong audience must still be rejected.** Never equate `decode` showing `sub=checkout-sa` with authentication.

## 9. "Who May Call Which Service?" From a Workload Identity View

### 9.1. Sample Authorization Matrix

| Verified Caller Identity | Destination | Action | Expected |
|---|---|---|---|
| `shop/checkout-sa` | `billing/payment-api` | `POST /charges` | ALLOW per business policy |
| `shop/checkout-sa` | `billing/payment-api` | `GET /admin/export` | DENY |
| `shop/catalog-sa` | `billing/payment-api` | `POST /charges` | DENY |
| `billing/payment-sa` | `billing/payment-api` | `GET /health` | May ALLOW per health design |
| `monitoring/metrics-sa` | `billing/payment-api` | `GET /metrics` | Read-only ALLOW if approved |
| `monitoring/metrics-sa` | `billing/payment-api` | `POST /charges` | DENY |
| Anonymous/unknown | `billing/payment-api` | Any sensitive action | DENY |
| Wrong issuer/audience token | `billing/payment-api` | Any | DENY prior to authorization |

**Caller identity must come from verified authentication**, never a self-asserted request header.

### 9.2. Where Should Authorization Live?

- **Target application:** resource, business tenant, and transaction rules; closest to business context.
- **API gateway/identity proxy:** pre-verifies tokens/mTLS, enforces rate limits and route allowlists; bypass paths must be blocked.
- **Service mesh:** L4/L7 policies based on mTLS workload principals when traffic traverses the mesh dataplane.
- **Cloud IAM:** cloud managed service APIs rely on federation/IAM roles; never expect Kubernetes RoleBindings to grant cloud permissions.

Layer controls with **deny by default at sensitive points**. If a gateway acts as PEP yet PodIP/NodePort lets callers hit the backend directly, authorization can be bypassed unless the backend also enforces checks.

### 9.3. Workload Identity Is Not End-User Identity

A payment API accepting requests from `checkout-sa` must still know **which user/tenant/order** triggered the call; workload identity lets the checkout service talk to the API, not process arbitrary customer orders unchecked.

When one service calls another on behalf of a user, govern **delegation**, token exchange, or verified end-user claims architecturally instead of forwarding one omnipotent bearer token across every hop.

## 10. Service Mesh mTLS and ServiceAccount-Derived Identity

### 10.1. SPIFFE-Style Identity

Some service meshes express workload identity as SPIFFE URIs built from trust domain, namespace, and ServiceAccount, for example:

```text
spiffe://cluster.local/ns/shop/sa/checkout-sa
spiffe://cluster.local/ns/billing/sa/payment-sa
```

This illustrates a compatible mesh's identity format, **not a mandatory format for all Kubernetes clusters**. `cluster.local` is an illustrative trust domain; inspect your live config and federation rules.

In a supporting mesh:

1. The control plane verifies a workload's eligibility for an identity.
2. Short-lived certificates/credentials are issued to the proxy/workload.
3. Client and server proxies negotiate **mTLS**, verifying cert chains and workload identities.
4. Authorization policies inspect the **authenticated principal** and requested operation.
5. Applications receive policy-approved traffic while still enforcing business-level rules.

**Never treat a client-supplied `X-SPIFFE-ID` header as proof of mTLS.** Trust only identity verified by a secured proxy/PEP over a protected backend channel.

### 10.2. Istio: Enforcing mTLS for Payment Workloads

Example **specific to Istio and active mesh config**, not native Kubernetes NetworkPolicy:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: payment-strict-mtls
  namespace: billing
spec:
  selector:
    matchLabels:
      app: payment-api
  mtls:
    mode: STRICT
```

`STRICT` requires mTLS for selected workloads along Istio's datapath. It does not replace NetworkPolicy, and you must verify traffic actually enters the mesh (checking for sidecar exclusions, `hostNetwork`, ambient enrollment quirks, or alternate routes).

### 10.3. Istio: Allowing Only the Checkout Principal to Call Payment

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payment-allow-checkout
  namespace: billing
spec:
  selector:
    matchLabels:
      app: payment-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/shop/sa/checkout-sa"
      to:
        - operation:
            methods: ["POST"]
            paths: ["/charges"]
            ports: ["8443"]
```

Key subtleties:

- `principals` in this example matches an **mTLS-verified workload principal**, not a freeform string.
- Once ALLOW policies select a workload, unmatched requests are rejected under Istio authorization semantics; **sibling policies, DENY/CUSTOM rules, and evaluation order still interact**.
- `methods`/`paths` require L7 HTTP parsing in the mesh; raw TCP permits only L4 conditions.
- `ports` refers to the **destination port seen by the policy engine** at its hook; inspect container/service target ports and proxy interception.
- `/charges` is illustrative; verify path normalization, query strings, gRPC method names, and exact routing per product.
- If an ingress gateway terminates mTLS and opens a fresh connection to payment, payment sees the **gateway's identity**, not the downstream client or end-user. Design identity propagation/delegation explicitly.
- An identically named SA in another cluster is untrusted unless trust domain/issuer federation permits it.
- Mesh **no-policy defaults** often permit traffic; apply policies explicitly and run negative tests from unauthorized callers.

### 10.4. Not Every Cluster Uses Istio

Alternatives include other service meshes, proxies, API gateways, and application-native mTLS. Do not deploy Istio `AuthorizationPolicy` YAML onto a cluster running only Calico/Cilium NetworkPolicy expecting it to enforce.

If a CNI/vendor policy supports SA identity matching natively, consult **specific CRDs/APIs and verify enforcement**. It is **not** a standard property of `networking.k8s.io/v1 NetworkPolicy`.

## 11. NetworkPolicy: Limiting "Who Can Reach" Ahead of Service Identity

### 11.1. Two-Namespace Topology

Suppose:

```text
Namespace shop
  Pod checkout(app=checkout, SA=checkout-sa)
        |
        | TCP/8443
        v
Namespace billing
  Service payment-api -> Pods(app=payment-api, SA=payment-sa)
```

An ingress NetworkPolicy selecting payment Pods and allowing only `checkout` Pods from `shop`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payment-ingress
  namespace: billing
spec:
  podSelector:
    matchLabels:
      app: payment-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 8443
```

This filters strictly by **namespace/pod labels + destination port**, not cryptographic SA checks.

### 11.2. Interaction With Authorization

Even when network policy allows traffic from `app=checkout` Pods, payment must still demand **workload identity `checkout-sa`** via token/mTLS and check actions.

If an attacker can create a Pod labeled `app=checkout` running under a different SA, standard NetworkPolicy may allow **network reachability**, while mesh/application authorization denies the mismatched identity.

Conversely, a legitimate Pod holding `checkout-sa` but missing the expected label/network rule gets dropped before reaching authentication. **Network selectors and identity policies must align.**

### 11.3. Checkout Egress Also Needs Allowance

If namespace `shop` enforces egress isolation, checkout needs an egress policy to payment TCP/8443; otherwise connections time out even when payment ingress allows them.

Check companion dependencies:

- DNS resolver for `payment-api.billing.svc.cluster.local`.
- Workload certificate/mesh control plane for issuing identities.
- Secrets/identity token federation endpoints if used.
- Telemetry/logging and time sync per architecture.

Never open namespace-wide `0.0.0.0/0` egress merely to fix one required dependency.

### 11.4. Limits of Standard Kubernetes NetworkPolicy

1. Rules are **additive allows**; another policy selecting the same Pod can widen access.
2. No native `serviceAccountName` selector in the standard schema.
3. No HTTP method/path or JWT claim filtering.
4. Requires a **supporting, enforcing CNI**; applying the manifest does not guarantee runtime filtering.
5. Node/`hostNetwork` traffic, Service VIP DNAT, NAT/gateways, and rule ordering vary by datapath.
6. IP/CIDR blocks are not equivalent to FQDN/URL policies.
7. NetworkPolicy does not govern **Kubernetes API RBAC** or cloud IAM roles directly.

## 12. API Gateways and Application-Native Identity

### 12.1. Without a Service Mesh

An API gateway can accept HTTPS calls carrying a payment-audience projected token, verifying the SA via **`TokenReview`** or trusted OIDC validation, then enforcing an allowlist:

```text
verified subject: system:serviceaccount:shop:checkout-sa
verified issuer: cluster-issuer-A
verified audience: payments-api
requested action: POST /charges
decision: ALLOW
```

Every attribute here must come from the **verified token/authn context**, never client-supplied headers.

### 12.2. Preventing Gateway Bypass

If the Payment Pod/Service remains directly reachable from other namespaces, callers can sidestep the gateway. Enforce:

- NetworkPolicy permitting only approved gateway sources to reach payment, or payment **directly verifying identity itself**.
- TLS/mTLS on the gateway→backend hop.
- Backend authorization for sensitive actions.
- Blocking direct PodIP/NodePort/alternate Ingress paths across IPv4/IPv6.
- Stripping/overwriting untrusted client headers like `X-Authenticated-User` or `X-Service-Account` at trust boundaries.

### 12.3. Using JWTs Appropriately

Before adopting Kubernetes SA tokens as application credentials, consider:

- Should the app instead obtain a **purpose-built OAuth2 access token** with scoped claims from an IdP/STS?
- Does the relying party understand cluster issuer, audience, and bindings?
- Could tokens leak into debug logs, URL queries, or proxy headers?
- Are token TTL/rotation compatible with connection pooling, retries, and offline consumers?
- How are cross-cluster trust and revocation handled?
- Could an API-server token sent externally be replayed by an untrusted recipient?

**A Kubernetes SA token is a purpose-scoped credential**, not a universal skeleton key across all services.

## 13. Cloud Workload Identity and Accessing External Services

### 13.1. Kubernetes RBAC Does Not Replace Cloud IAM

A workload may need zero Kubernetes API access while needing access to cloud object storage, secrets, or queues. Copying static cloud access keys into Pod Secrets risks long-lived credential exposure on compromise.

Cloud providers offer **federation/identity agent** models exchanging workload identity for short-lived cloud credentials:

- **AWS EKS IRSA:** links Kubernetes ServiceAccounts to IAM roles via OIDC trust; verify issuer/audience/subject in trust policies and IAM permissions.
- **AWS EKS Pod Identity:** uses a different agent and trust flow from IRSA; do not assume identical mechanics across every EKS setup.
- **Workload Identity Federation for GKE:** links Kubernetes workloads to Google Cloud IAM per current provider mechanisms.
- **Microsoft Entra Workload ID on AKS:** uses federated identity per Azure/Kubernetes SA config, token audiences, and app identities.

Exact annotations, webhooks, agents, token paths, and claims vary by **provider and version**. Always consult current vendor documentation.

### 13.2. Federation Trust Model

```mermaid
sequenceDiagram
    participant P as Pod with ServiceAccount
    participant K as Kubernetes / token issuer
    participant S as Cloud STS / identity provider
    participant R as Cloud resource
    K-->>P: Projected identity token (issuer/audience/expiry)
    P->>S: Exchange/assert token according to provider flow
    S->>S: Validate issuer, audience, subject, trust relationship
    S-->>P: Scoped, temporary cloud credential
    P->>R: API call with cloud credential
    R-->>P: Cloud IAM authorization result
```

This diagram illustrates federation. EKS Pod Identity or meshes may invoke **local agents, sockets, or metadata endpoints** rather than direct token exchange from app code at every step. Never assume one universal data flow.

### 13.3. Risks of Overly Broad Trust Policies

- Trusting every SA in a namespace via prefix wildcards.
- Letting staging cluster SAs assume production cloud roles.
- Granting IAM roles `*` permissions across buckets/secrets.
- Letting developers freely edit ServiceAccount annotations or IAM bindings.
- Omitting audience/issuer constraints in federation trusts.
- Reusing one shared SA across Pods and environments.
- Missing cloud audit visibility into workload identity / STS role assumptions.

**Cloud access must be governed by cloud identity and resource policies**, not merely Pod network reachability to cloud HTTPS endpoints.

## 14. Token Theft, Replay, and Confused Deputy

### 14.1. How Tokens Leak

- Application logs or debug endpoints printing `Authorization` headers.
- Passing tokens in environment variables dumped in crash reports.
- Mounting SA token volumes into unneeded containers or sidecars.
- RCE inside a container reading mounted token files.
- Backups, Secrets, or repos storing static long-lived tokens.
- CI jobs copying tokens to artifacts or chat.
- API gateways forwarding tokens to untrusted upstreams.
- Overly permissive `exec`/debug/privileged containers reading mounted credentials.
- Admission/Pod-create rights letting attackers select privileged SAs in the namespace.

### 14.2. Core Controls

1. **Disable automounting** API tokens whenever unneeded.
2. Enforce **short-lived, audience-restricted, bound tokens** where supported.
3. Isolate SAs per workload and tenant; avoid broad RBAC/cloud roles.
4. Restrict who can **create Pods or assign SAs** in sensitive namespaces.
5. Restrict `pods/exec`, `pods/ephemeralcontainers`, Secret reads, and mounts.
6. Never log raw tokens; redact `Authorization`/`Cookie` headers in proxies, traces, and SIEMs.
7. Enforce mTLS/workload identity or verified gateway authentication.
8. Apply egress network policies limiting where attackers can send stolen tokens.
9. Monitor unusual API verbs, `TokenReview`/federation calls, and cross-service anomalies.
10. Maintain revocation/rotation runbooks replacing compromised Pods and credentials.

### 14.3. Confused Deputy

Suppose `checkout-sa` is authorized to call `payment-api`, yet a cart-viewer user crafts a request making checkout issue a charge against **someone else's order**.

Even though mesh mTLS cleanly verified `checkout-sa`, this remains an **application-level authorization/delegation flaw**. Payment must verify securely propagated end-user/tenant/order context so checkout never uses workload authority to bypass user permissions.

### 14.4. Stolen Tokens: Deleting One File Is Not Enough

Deleting a token file inside a Pod does not invalidate copies exfiltrated elsewhere. Check:

- Is the credential a short-lived bound token or a static Secret token?
- What are its remaining expiry, Pod/SA bindings, and audiences?
- Does `TokenReview`/issuer still treat it as valid?
- Were RBAC roles or cloud federation abused?
- Must Pods be deleted/recreated, IAM roles/sessions revoked, or trust policies changed?
- Were long-lived caches or independent cloud STS tokens already exchanged?

**Real revocation depends on credential type and verifier behavior**; rotating Pod tokens may not immediately revoke already-minted cloud STS temporary credentials.

## 15. RBAC, Admission, and ServiceAccount Selection Governance

### 15.1. Who May Bind a Privileged ServiceAccount?

A Pod specifies `spec.serviceAccountName` inside its namespace. Anyone allowed to create Pods should be audited for whether they can **attach a high-privilege SA** or mount volumes exposing tokens.

Standard Kubernetes RBAC does not provide a standalone built-in "use ServiceAccount" verb enforced automatically on Pod creation across clusters. Organizations therefore combine:

- Namespace and workload-owner separation along trust boundaries.
- Admission controllers (`ValidatingAdmissionPolicy`, Kyverno, Gatekeeper, or equivalent).
- Allowed-ServiceAccount mappings per owner/deployment.
- Tight controls on editing SAs, Roles/RoleBindings, Deployments, and Pods.
- Keeping regular users out of namespaces housing privileged SAs.
- Auditing Pod/Deployment changes and unexpected `serviceAccountName` values.

**Admission is an additive layer**; it does not replace runtime security or indirect escalation via controllers.

### 15.2. Recommended Admission Rules

| Policy | Rationale |
|---|---|
| Production workloads must declare an explicit `serviceAccountName` | Avoid shared `default` |
| `default` ServiceAccount holds zero cluster-scoped privileges | Shrinks blast radius |
| Kubernetes API token automount disabled unless required | Shrinks credential exposure |
| Only approved workloads may use SAs holding Secret or Pod-mutation rights | Prevents privilege escalation |
| Pods cannot switch SAs via unauthorized overrides | Protects identity binding |
| Sensitive namespaces restrict Pod/Job/ephemeral container creation | Prevents token harvesting |
| Disallow unneeded `hostNetwork`/`privileged`/capabilities | Reduces bypass/isolation risks |
| SAs using cloud federation match approved workload/subject rules | Prevents unauthorized cloud role assumptions |
| Sidecars receive only scoped tokens if genuinely required | Prevents cross-container leakage |
| Policy changes require review, audit, and staged rollout | Prevents drift |

### 15.3. Pseudo Policy-as-Code Example

```yaml
# PSEUDOCODE illustrating security intent, NOT an executable Kyverno/OPA policy.
policy: workload-service-identity-v1
namespace: billing
requirements:
  service_account_explicit: true
  block_default_sa_for_sensitive_workloads: true
  block_automount_kube_api_token_if_not_needed: true
  restrict_pod_sa_selection_to_workload_owner: true
  require_verified_client_identity_for_payment_api: true
  allowed_callers:
    - issuer: trusted-cluster-issuer-A
      namespace: shop
      service_account: checkout-sa
      actions: ["POST /charges"]
  deny_unknown_principals: true
  log_authorization_decision: true
```

CI/admission tooling must compile these requirements into **enforceable policies**. Never mistake a pseudocode intent file for active enforcement.

## 16. Controlling Access Across Namespaces and Clusters

### 16.1. Namespaces Are Relative Governance Boundaries

Namespaces group resources and RBAC scopes, **not act as firewalls**. Under common cluster defaults, Pods in namespace A can connect to Services in namespace B if routing allows.

Combine:

- Enforced NetworkPolicy or network controls restricting sources/destinations.
- Service authentication and authorization by verified principal.
- RBAC/admission preventing unauthorized Pods from claiming trusted SAs or labels.
- Mesh trust domains and cert/key rotation for mTLS.
- Secrets isolation and per-tenant credentials.

### 16.2. Cross-Cluster Collisions and Trust Domains

`shop/checkout-sa` may exist in both staging and production clusters. If payment checks only `sub=system:serviceaccount:shop:checkout-sa` without verifying **issuer/trust domain**, staging tokens/identities could impersonate production.

In multi-cluster setups:

1. Explicitly document each cluster's **issuer/trust domain**.
2. Maintain an explicit allowlist of federated/cross-cluster identities.
3. Never trust staging identities in production by default.
4. Validate cert trust chains alongside signed JWT `iss` and `aud`.
5. Test that wrong-cluster identities receive **DENY**.
6. Record cluster origin in audit logs, never just SA names.

### 16.3. Service DNS and Routing Do Not Authenticate Identity

`payment-api.billing.svc.cluster.local` is a DNS/service-discovery name; it never proves server identity if clients skip TLS verification. Ingress/Gateways need accurate FQDN/SNI config, and internal clients must verify server certificates/trust anchors or run over secured mesh channels.

**Caller ServiceAccount identity and destination TLS identity are separate halves** of mutual trust.

## 17. Tying Workload Identity to Ingress, Egress, and Gateways

### 17.1. Never Authenticate Sources Solely by IP or Label

Backends may sit behind multiple topologies:

```text
Client Pod checkout
  -> Kubernetes Service
  -> payment Pod

Or:
Client Pod checkout
  -> shared ingress gateway
  -> Kubernetes Service
  -> payment Pod
```

Behind a gateway, the payment Pod often sees the **gateway's IP and mTLS principal**, not `checkout` directly. If payment allows only principal `checkout-sa` while the gateway terminates mTLS, legitimate calls get denied.

Design explicitly:

- **Where caller identity is verified:** sidecar, gateway, or payment app?
- **Which identity is checked at each hop:** caller, gateway, or mesh SA?
- **Which identity data is propagated:** signed assertion/token exchange or headers?
- **Who is trusted to mint identity assertions:** which IdP/STS/proxy?
- **Bypass paths:** can callers hit PodIP/NodePort directly skipping the gateway?
- **Final service authorization:** does the backend still check tenant/role or blindly trust the gateway?

### 17.2. Trusted Gateway Pattern

```mermaid
sequenceDiagram
    participant C as checkout Pod
    participant G as Trusted gateway
    participant P as payment API
    C->>G: HTTPS + purpose-bound token or mTLS
    G->>G: Authenticate and authorize caller
    G->>P: Protected upstream with verified context
    P->>P: Check workload role + business permissions
    P-->>G: Response
    G-->>C: Response
```

When a gateway authenticates clients and forwards identity upstream:

1. The gateway must strip/overwrite any identity headers supplied directly by the client.
2. The backend must authenticate the **connection from the gateway** and trust attributes only over that protected channel.
3. Untrusted callers must never reach backend Pods/Services directly.
4. Internal signed tokens/assertions must validate issuer, audience, and lifetime.
5. Forward only minimal necessary claims; avoid logging bearer tokens or excess PII.

### 17.3. Authorization Differs Between HTTP and Raw TCP

- HTTP/gRPC exposes methods, paths, headers, and resource IDs at L7.
- Raw TCP database protocols cannot filter HTTP "`POST /charges`".
- Meshes passing encrypted traffic through without L7 termination/inspection enforce primarily L4/identity policies.
- Multi-port Services (app, metrics, admin) require per-port policies; **allowing an SA to the app port** must never unlock debug/admin ports.
- TLS `serverAuth` and `clientAuth` profiles must be verified properly.

Never share a single coarse "`SA-A` can call `Service-B`" rule across endpoints of differing sensitivity.

## 18. Egress and Service Identity: Control Destinations, Not Only Callers

### 18.1. A Properly Identified Workload Can Still Exfiltrate via Egress

`checkout-sa` may be authorized to call payment, yet if its Pod is compromised with wide-open Internet egress, an attacker can:

- Exfiltrate tokens/credentials to unapproved endpoints.
- Probe unintended internal services.
- Access metadata/control-plane routes still reachable.
- Use DNS/HTTPS as covert exfiltration channels.
- Abuse workload cloud credentials against unintended APIs.

**Authorization on payment does not stop checkout from sending its tokens elsewhere.** Combine egress segmentation with narrow token scopes, IAM, secret hygiene, and telemetry.

### 18.2. Checkout Egress Inventory

| Destination | Purpose | Network Policy | Service Identity / Auth |
|---|---|---|---|
| `payment-api:8443` | Create transactions | Checkout Pods to payment | mTLS/token, allow `POST /charges` |
| Cluster DNS UDP/TCP 53 | Resolve service names | Approved resolvers only | Organizational DNS security policy |
| Identity/mesh controller | Fetch/rotate credentials | Required endpoints only | TLS and workload identity |
| Approved audit collector | Record transaction audit | Telemetry endpoints only | Authenticated/encrypted transport |
| Unknown Internet hosts | Unneeded | Deny | Never rely on "app auth" to replace egress blocks |
| Kubernetes API | Unneeded if using projected payment token | Grant zero unneeded network/API access | Minimal Kubernetes RBAC |
| Cloud secrets manager | Only if required | Private endpoint/egress gateway | Narrow federated cloud IAM role |

**Kubernetes API traffic over Pod networks** may receive special handling depending on CNI/provider and cluster config; verify live enforcement instead of assuming YAML denies hold universally.

### 18.3. Destination-Side Isolation

At payment:

- NetworkPolicy allows traffic solely from authorized callers or trusted gateways.
- Mesh `AuthorizationPolicy` validates client identity.
- Application validates business actions and resources.
- Metrics/admin/cert-debug endpoints sit on separate ports with distinct auth.
- Cloud SGs/host firewalls admit traffic only over approved paths.
- Telemetry records both **network denies** and **application auth denies**.

Use defense in depth—never widen network policy casually merely because payment uses mTLS.

## 19. ServiceAccounts for Jobs, CronJobs, Controllers, and Monitoring

### 19.1. Batch Jobs Need Dedicated Identities

A database schema-migration Job must not reuse the production web API's SA if it holds schema-change privileges or broader Secrets.

- Create a dedicated `db-migration-sa` with tight temporal/permission scope.
- Restrict who may launch Jobs binding that SA.
- Restrict network egress solely to the DB and required dependencies.
- Ensure RoleBindings/cloud IAM do not leave active admin rights permanently attached after jobs finish.
- Log run ID, ticket, SA, target, and result.
- Prevent long-running Pods from reusing finished Jobs' credentials.

### 19.2. Cluster-Scoped Controllers

Ingress controllers, cert managers, CNI controllers, and operators require broader Kubernetes API rights than business apps.

Reduce risk:

- Isolate controller SAs strictly from application workloads.
- Scope `get/list/watch` and mutations precisely to needed resources/namespaces.
- Never assign `cluster-admin` by default if official minimal roles exist.
- Isolate control-plane Pods via admission and dedicated namespaces.
- Restrict controller admin ports and egress to the API server/cert issuers.
- Audit controller-originated API calls, Secret reads, and config changes.
- Never lump diverse controllers under a single generic `controller` ServiceAccount.

### 19.3. Monitoring Readers

Monitoring typically needs two distinct access types:

1. **Kubernetes API reads:** list Pods/Endpoints/metadata via an SA with read-only RBAC.
2. **Application metrics:** scrape workload `/metrics` using mTLS, HTTP auth, and dedicated network policies.

If a read-only metrics exporter runs with an SA allowed to create Pods or read namespace Secrets, privileges are far too broad. **Never grant admin tokens to monitoring just to read counters.**

### 19.4. Debug and Ephemeral Containers

Authorized `exec`/debug users may inspect processes, volumes, or Pod networking depending on `securityContext` and runtime support. Neither assume ephemeral containers automatically get every mount/token nor assume debug access is benign.

Controls:

- Strictly restrict RBAC for `pods/exec`, `pods/attach`, and `pods/ephemeralcontainers`.
- Audit who invokes debug subresources and when.
- Prevent debug logs/shell histories from dumping tokens.
- Never spin up privileged/`hostNetwork` debug Pods inside sensitive namespaces ad hoc.
- Use approved incident workflows when forensic evidence must be preserved.

## 20. Kubernetes Service Ports, RBAC, and NetworkPolicy: End-to-End Example

### 20.1. Assumptions

Checkout calling payment:

```text
shop namespace:
  Deployment checkout: serviceAccountName=checkout-sa, app=checkout
  Service checkout (optional): HTTP 8080

billing namespace:
  Deployment payment: serviceAccountName=payment-sa, app=payment-api
  Service payment-api: TCP/8443 -> targetPort 8443
  Istio mTLS STRICT + allow checkout principal only
  Kubernetes NetworkPolicy: allow shop/checkout Pods -> billing/payment Pods 8443
```

This creates **three independent gates**:

- **Network:** caller has a route and CNI allowance to Pod port 8443.
- **Authentication:** payment mesh/gateway verifies caller principal.
- **Authorization:** principal is allowed to perform the target operation; app checks tenant/order.

### 20.2. Kubernetes Service Has No `allowServiceAccount` Field

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payment-api
  namespace: billing
spec:
  type: ClusterIP
  selector:
    app: payment-api
  ports:
    - name: https
      port: 8443
      targetPort: 8443
      protocol: TCP
```

This Service defines **routing/port mapping**; it **contains no ServiceAccount allowlist** and does not enable TLS/auth merely because the port is named `https`.

The app or mesh must actually terminate TLS on the listener. Naming a port `https` never makes an app serve HTTPS by itself.

### 20.3. NetworkPolicy + Mesh Policy Still Require Testing

In staging, run positive/negative tests:

| Caller | Path | Expected |
|---|---|---|
| `shop/checkout-sa` + `checkout` label | payment TCP/8443, `POST /charges` | Network allow, identity allow, app policy allow |
| `shop/checkout-sa` + `checkout` label | payment `GET /admin/export` | Network allow, L7 deny |
| `shop/catalog-sa` with `checkout` Pod label | payment TCP/8443 | Network may allow, identity deny |
| `shop/checkout-sa` lacking CNI-matched label | payment TCP/8443 | Network deny unless another policy allows |
| `marketing/campaign-sa` | payment TCP/8443 | Network deny |
| Unauthenticated Pod | payment TCP/8443 | Network/mesh deny depending on path |
| Gateway with verified checkout assertion | payment upstream | Allow if gateway architecture approves |
| Wrong-cluster checkout identity | payment TCP/8443 | Identity deny |
| Expired/mismatched token | payment | Authentication deny |
| Monitoring SA | payment `/metrics` | Allowed per metrics policy, denied on `POST /charges` |

If a caller holds the right SA yet CNI drops packets, that is a **network path/policy failure**, not proof the SA token is bad. Conversely, network allow followed by HTTP 403 indicates **authorization working properly**.

## 21. Pre-Release Checks: Declared, Observed, Enforced

### 21.1. Declared State

Inspect manifests/IaC and document:

- `serviceAccountName` for every Deployment/Job/Pod.
- Which ServiceAccounts automount tokens.
- Explicit projected token volumes, `audience`s, and TTLs.
- Roles, ClusterRoles, RoleBindings, ClusterRoleBindings.
- Cloud IAM role / workload federation mappings.
- NetworkPolicy/CNI vendor policies, Ingress/Gateway, cloud firewalls.
- Mesh mTLS/`AuthorizationPolicy` and trust-domain settings.
- App/gateway token validators, issuer/audience allowlists, app roles.
- Sidecar/agent/telemetry access and secret handling.

### 21.2. Enforced Runtime State

Verify at runtime:

- Which **actual SA does the Pod run under** post-admission/mutation and rollout?
- Do policy selectors match the intended Pods?
- Do containers receive unexpected default mounts or explicit token volumes?
- Do effective RoleBinding rights exceed design?
- Can an unauthorized SA assume the cloud role?
- Does the CNI enforce NetworkPolicies and does the mesh actually enforce mTLS?
- Can gateway/NodePort/PodIP/direct routes bypass authentication?
- Do token/cert issuers, audiences, and trust domains match design?
- Do logs record principals and deny reasons rather than source IPs alone?

### 21.3. Verification by Testing

- **Positive:** checkout successfully performs intended payment operations.
- **Negative workload identity:** `catalog` using a different SA under matching network/labels gets rejected by identity policy.
- **Negative network:** Pods outside trust zones cannot reach payment.
- **Negative action:** checkout cannot invoke admin/export operations.
- **Negative token:** wrong audience, expired, or wrong issuer gets rejected at authn.
- **Kubernetes API:** checkout can `GET` only the named ConfigMap and cannot read Secrets.
- **Cloud:** checkout assumes only its approved cloud role and cannot read other accounts' data.
- **Resilience:** token rotation and mTLS cert renewal keep legitimate traffic working.
- **Audit:** identity and authorization verdicts appear in the right telemetry streams.

## 22. Read-Only Observation Commands in Authorized Clusters

### 22.1. Check Actual Assigned ServiceAccounts

```bash
# Run only on clusters/namespaces where you have read authorization.
kubectl get serviceaccounts -n shop

# Inspect Pod ServiceAccounts without printing tokens or Secrets.
kubectl get pods -n shop \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,PHASE:.status.phase

# Inspect a specific Deployment configuration.
kubectl get deployment checkout -n shop -o yaml
```

Deployment YAML output can include env vars or Secret references; redact before sharing externally. Check the **effective running Pod spec** in case mutating admission webhooks alter fields at admission time.

### 22.2. Inspect RBAC Within Scope

```bash
kubectl get roles,rolebindings -n shop
kubectl describe role checkout-config-reader -n shop
kubectl describe rolebinding checkout-read-config -n shop

# Check permissions of current kubeconfig identity.
kubectl auth can-i get configmaps -n shop
```

**`kubectl auth can-i` defaults to checking your current kubeconfig identity**, not `checkout-sa`.

In admin environments granting **impersonation privileges**, simulate Kubernetes API authorization for an SA:

```bash
# ONLY with approved admin/impersonate permissions:
kubectl auth can-i get configmaps \
  --resource-name=checkout-public-config \
  --as=system:serviceaccount:shop:checkout-sa \
  -n shop

kubectl auth can-i get secrets \
  --as=system:serviceaccount:shop:checkout-sa \
  -n shop
```

Expected: querying the named ConfigMap returns **`yes`**, while querying Secrets returns **`no`** under Section 5's Role/RoleBinding—**assuming no other bindings grant extra rights**.

**Note:** `--as` requires the caller to hold impersonation rights; lacking impersonation errors out without proving the SA lacks permission. API RBAC answers also never prove network reachability to an application Service.

### 22.3. Inspect Traffic Policies

```bash
kubectl get services -n billing
kubectl get endpointslices -n billing \
  -l kubernetes.io/service-name=payment-api
kubectl get networkpolicies -n billing
kubectl describe networkpolicy payment-ingress -n billing
```

Inspect policies in **source namespaces too**, alongside the active CNI. `kubectl get` returning a policy object does not prove CNI packet filtering is enforcing.

When using Istio or another mesh, inspect custom policy CRDs read-only; never infer from CRD presence alone that every Pod is enrolled in the mesh.

### 22.4. Commands Never to Use as Default Checks

- Never print real tokens to terminals/logs with `cat /var/run/secrets/.../token`.
- Never run `kubectl get secrets -o yaml` and paste into tickets just to "check if an SA has a token".
- Never manually mint long-lived tokens or extra `TokenRequest`s merely to verify RBAC configs.
- Never spin up privileged/`hostNetwork` Pods or `exec` into production Pods outside approved procedures.
- Never use `--insecure` requests and declare TLS/mTLS verified.
- Never run cluster-wide port scanners to prove network isolation; test **exact approved lab sources and targets**.

## 23. Telemetry and Identity Audit Observation

### 23.1. Signal Sources by Layer

| Source | Questions It Answers | Limitations |
|---|---|---|
| **Kubernetes API audit** | Which SA invoked which API verb/resource, and outcome? | Does not see HTTP business APIs outside the API server |
| **RBAC inventory** | Which permissions are bound to an SA? | Does not prove Pods hold tokens or can reach app Services |
| **`TokenReview` verifier logs** | Did the token verify with valid audience/subject? | Never log raw tokens; not business authorization by itself |
| **Mesh/gateway auth telemetry** | Which mTLS principal called which service/method/route, allow/deny? | Depends on dataplane enrollment and log coverage |
| **CNI/network flow logs** | Which IP/port/pod/namespace was allowed/denied? | Often lacks cryptographic SA identity |
| **Application audit logs** | Which tenant/user/resource was processed? | Lacks network policy and cluster context unless correlated |
| **Cloud IAM/STS logs** | Which workload/role/federation used cloud credentials? | Granularity depends on provider and session tags |
| **Admission audit** | Who launched a Pod using a privileged SA or edited policies? | Accepted config does not prove runtime enforcement |
| **Secrets/endpoint logs** | Any anomalous credential reads? | Risk of accidentally logging raw secrets |

### 23.2. Sample Authorization Event

```json
{
  "event_type": "k8s.workload_service_authorization",
  "observed_at": "2026-11-28T13:00:00Z",
  "source_cluster": "training-cluster-a",
  "source_namespace": "shop",
  "source_service_account": "checkout-sa",
  "authenticated_principal": "cluster.local/ns/shop/sa/checkout-sa",
  "identity_verified_by": "mesh-mtls",
  "destination_namespace": "billing",
  "destination_service": "payment-api",
  "method": "POST",
  "path_template": "/charges",
  "decision": "ALLOW",
  "policy_id": "payment-allow-checkout",
  "trace_id": "synthetic-trace-014",
  "environment": "lab"
}
```

This is a synthetic event, not a built-in Kubernetes/Istio log schema. **Record `authenticated_principal` only after cryptographic verification**; never store a client-supplied string as a verified field.

### 23.3. High-Priority Alerts

- A production Pod suddenly switches to an SA with stronger RBAC rights.
- Unusual RoleBindings/ClusterRoleBindings granting Secret reads, Pod mutations, impersonation, or `cluster-admin`.
- An application SA that never uses the Kubernetes API starts hammering token/Secret/resource management endpoints.
- Repeated tokens with wrong audience or wrong issuer hitting payment.
- An SA identity invokes API methods outside its allowlist.
- Mesh traffic to sensitive workloads arrives without mTLS despite `STRICT` mode.
- Unknown principals probing cross-namespace or cross-cluster.
- A staging ServiceAccount attempts assuming a production cloud role.
- Spikes in `TokenReview` calls from unrecognized/untrusted verifiers.
- Pods running with expired tokens/certs or failing identity rotation.
- Raw tokens or `Authorization` headers appearing in logs or bug reports.
- NetworkPolicy permits flows that service auth repeatedly denies—signaling overly broad network rules or probing.

Do not treat every 403 as an attack: expired credentials, rollouts, or policy drift cause legitimate denies. Correlate with change logs and cluster health.

## 24. Offline Python Lab: Service Authorization Decision Model

This lab uses **simulated data assumed already verified by an identity verifier**. The code opens no sockets, calls no `TokenReview`, performs no JWT signature crypto, reads no live tokens, and touches no Kubernetes API.

### 24.1. Problem Spec

Payment policy:

- Allow only trusted issuer `cluster-a`.
- Require audience `payments-api`.
- Allow only SA `shop/checkout-sa` to call `POST /charges`.
- Allow `monitoring/metrics-sa` only `GET /metrics`.
- Expired token or `verified=false` → DENY.
- `shop/catalog-sa` even in the same namespace → DENY.
- `checkout-sa` must not call `GET /admin/export`.

### 24.2. Simulated Python Code

```python
from dataclasses import dataclass
from typing import Tuple

TRUSTED_ISSUERS = frozenset({"cluster-a"})
REQUIRED_AUDIENCE = "payments-api"

ALLOW = frozenset({
    ("shop", "checkout-sa", "POST", "/charges"),
    ("monitoring", "metrics-sa", "GET", "/metrics"),
})

@dataclass(frozen=True)
class AuthenticatedContext:
    verified: bool
    issuer: str
    audiences: Tuple[str, ...]
    namespace: str
    service_account: str
    expires_at: int
    # In a real system this context MUST come from a trusted verifier,
    # never parsed directly from unverified client JSON/headers.

def authorize(ctx, method, path, now):
    if not ctx.verified:
        return "DENY_UNVERIFIED"
    if ctx.issuer not in TRUSTED_ISSUERS:
        return "DENY_ISSUER"
    if REQUIRED_AUDIENCE not in ctx.audiences:
        return "DENY_AUDIENCE"
    if now >= ctx.expires_at:
        return "DENY_EXPIRED"
    requested = (
        ctx.namespace, ctx.service_account, method, path
    )
    if requested not in ALLOW:
        return "DENY_ACTION"
    return "ALLOW"

def principal(ns, sa, *, issuer="cluster-a",
              audiences=("payments-api",),
              verified=True, expiry=2000):
    return AuthenticatedContext(
        verified=verified,
        issuer=issuer,
        audiences=audiences,
        namespace=ns,
        service_account=sa,
        expires_at=expiry,
    )

cases = [
    (principal("shop", "checkout-sa"),
     "POST", "/charges", 1000, "ALLOW"),
    (principal("shop", "checkout-sa"),
     "GET", "/admin/export", 1000, "DENY_ACTION"),
    (principal("shop", "catalog-sa"),
     "POST", "/charges", 1000, "DENY_ACTION"),
    (principal("monitoring", "metrics-sa"),
     "GET", "/metrics", 1000, "ALLOW"),
    (principal("monitoring", "metrics-sa"),
     "POST", "/charges", 1000, "DENY_ACTION"),
    (principal("shop", "checkout-sa", issuer="cluster-b"),
     "POST", "/charges", 1000, "DENY_ISSUER"),
    (principal("shop", "checkout-sa", audiences=("kubernetes",)),
     "POST", "/charges", 1000, "DENY_AUDIENCE"),
    (principal("shop", "checkout-sa", verified=False),
     "POST", "/charges", 1000, "DENY_UNVERIFIED"),
    (principal("shop", "checkout-sa", expiry=900),
     "POST", "/charges", 1000, "DENY_EXPIRED"),
]

for ctx, method, path, now, expected in cases:
    result = authorize(ctx, method, path, now)
    assert result == expected, (ctx, result, expected)
    print(ctx.namespace + "/" + ctx.service_account, result)
```

Expected: **9 assertions pass** when executed in an appropriate Python environment. This validates **policy decision logic**; it does not prove TLS, token signatures, Kubernetes SA binding, cloud IAM, network reachability, or live mesh enforcement.

### 24.3. Why Never Roll Your Own JWT Verifier From Scratch?

Because JWT validation requires enforcing **issuer/JWKS/key rotation, allowed signature algorithms, audience, expiry/clock skew, bindings, replay defenses, and trust boundaries**. Decoding a JWT manually and trusting `sub` easily creates critical vulnerabilities.

In production, prefer **standard verification libraries, governed `TokenReview`, or identity-aware gateways/service meshes**, backed by positive and negative tests.

### 24.4. Extension Exercises

1. Add `cluster_id` to trusted identity beyond a plain `issuer` text check.
2. Add `trust_domain` checks for mTLS principals.
3. Require request `tenant_id` to match an authorized tenant list.
4. Add JWT `nbf`/clock skew checks on verified context inputs.
5. Restrict `checkout-sa` from calling specific maintenance-sensitive operations outside maintenance windows.
6. Ensure a monitoring-only service rejects tokens minted for `payments-api`.
7. Model a Pod deleted while its token signature stays valid: what `TokenReview`/binding checks are needed?
8. Add cloud role mappings permitting reads solely on named buckets.
9. Model a network policy Pod label mismatch against SA identity and separate the deny layers.
10. Add an `"incident-read-only"` role with an approved expiry timestamp.
11. Model two identically named SAs from clusters A and B: explain why matching `subject` alone fails.
12. Emit decision audit logs **containing zero raw tokens**.

## 25. Layered Troubleshooting: Network, Identity, and Authorization

### 25.1. Diagnostic Flow

Suppose `checkout` cannot call `payment`:

1. Confirm the **caller Pod, namespace, live SA, and image/config revision**.
2. Confirm payment's **Service DNS, endpoints, `targetPort`, and TLS listener**.
3. Verify the caller has a network path through CNI/NetworkPolicy/cloud rules.
4. Check DNS A/AAAA records, Service routing, IPv4/IPv6, and mesh datapath.
5. Check TLS server identity and mTLS handshake where required.
6. Verify token audience/issuer/lifetime or mTLS principal at the verifier.
7. Check `AuthorizationPolicy`/gateway/app allow rules and method/path.
8. Check business auth (tenant/order/user), not merely workload principal.
9. Inspect logs/audits across **CNI, mesh, gateway, app, and Kubernetes API** at each layer.
10. Apply the minimal fix, re-run allow/deny tests, and record change evidence.

### 25.2. Symptom Table

| Symptom | Possible Explanation | What to Check |
|---|---|---|
| DNS resolution fails | Egress policy blocks DNS or resolver/service unhealthy | DNS UDP/TCP 53, NodeLocalDNS, CoreDNS |
| TCP timeout | CNI deny, missing Service endpoints, routing/cloud firewall | Pod/source network, NetworkPolicy, flow logs |
| TCP connection refused | App not listening, wrong `targetPort`, backend restarting | Process/Service endpoints/readiness |
| TLS handshake failure | CA/trust/clock/cipher/SNI mismatch or missing client cert | TLS/mTLS config and certificate lifecycle |
| HTTP 401 | Missing/expired token, wrong issuer/audience, validator failure | Authn logs, `TokenReview`, key rotation |
| HTTP 403 | Authenticated yet denied by role/action/tenant rule | `AuthorizationPolicy`, app RBAC, and request context |
| Kubernetes API `Forbidden` | SA lacks RBAC API verb/resource | Roles/RoleBindings and effective permissions |
| Cloud API `AccessDenied` | Federation/cloud IAM trust or role policy mismatch | Cloud STS, resource policies, role mapping |
| Correct SA name yet denied | Gateway hop swapped principal, cert/trust-domain mismatch | Verified identity at enforcement point |
| Correct SA name yet network timeout | NetworkPolicy matches different labels, egress blocked | CNI/NetworkPolicy/routes |
| SA-named label matches yet app denies | Labels are not verified cryptographic identity | mTLS/token subject, expected auth deny |
| Sidecar missing injection | Mesh enrollment/injection labels misconfigured | Namespace labels/ambient enrollment, proxy health |
| Token rotated, client hits 401 | App caches stale token in memory | Reload projected token file, refresh/retry logic |
| Wrong environment | Prod/staging issuers/trust domains crossed | Expected issuer/audience, cluster identity |
| Policy YAML exists yet traffic passes | CNI not enforcing, additive allow policy, bypass path | Datapath, additive policies, `hostNetwork` |
| Metrics missing after policy change | Egress collector, cert, or monitoring SA broken | Read-only role, scrape auth, and routes |
| Access denied on one endpoint only | Method/path/business authorization | API authorization—do not widen network rules |

### 25.3. Actions Never to Use as "Fixes"

- Never switch a workload to the `default` SA just to borrow higher rights.
- Never bind `cluster-admin` "to test" and forget to remove it.
- Never create a wildcard ALLOW `AuthorizationPolicy` because one route returned 403.
- Never disable mTLS/hostname verification to silence certificate errors.
- Never paste production tokens into Postman, chat, or logs.
- Never open NetworkPolicy egress `0.0.0.0/0` to cure a DNS timeout.
- Never grant `privileged`/`hostNetwork` beyond approved requirements.
- Never trust client-sent `X-Service-Account` headers.
- Never conclude an SA lacks permission just because `kubectl auth can-i --as` failed due to your own missing impersonation rights.

## 26. Runbook When a ServiceAccount Credential or Privilege Is Exposed

### Phase A — Scope Confirmation

1. Identify namespace, SA, and Pods/Jobs/Deployments bound to that SA.
2. Classify the credential: **bound projected token, legacy Secret token, mesh certificate, or cloud temporary credential**.
3. Collect audit events, RoleBindings, cloud federation trusts, and service auth logs; **never put raw tokens into tickets**.
4. Inspect issued issuer/aud/expiry/binding and where copies could reside.
5. Map direct and indirect rights: Secrets, Pod create/`exec`, RoleBindings, cloud roles, service-to-service APIs.
6. Assess SA traffic, cross-namespace/cross-cluster calls, and touched services.
7. Distinguish **suspicious usage, confirmed credential exposure, and confirmed compromise**.

### Phase B — Controlled Containment

8. Constrain usable privileges via **scoped RBAC, authorization policies, cloud IAM, and network restrictions**.
9. For compromised workloads, isolate/recreate Pods or rotate workload identity per incident procedure; check Pod bindings.
10. For long-lived tokens, revoke/delete credentials per token type and policy; never assume deleting one Pod invalidates all credential types.
11. Revoke/restrict cloud roles or active STS sessions where provider-supported; audit still-valid issued cloud credentials.
12. Tighten service authorization policies, blocking unwanted calls while protecting critical services per plan.
13. Audit overly broad wildcard issuer/audience/subject trust policies.
14. Preserve evidence and logs; notify affected service owners.
15. Never rotate every credential blindly without a plan if doing so breaks telemetry or recovery paths.

### Phase C — Recovery and Post-Incident Review

16. Reissue short-lived least-privilege credentials/tokens.
17. Restore exact legitimate network flows and service roles.
18. Verify Kubernetes API RBAC denies, app service allow/deny, wrong-audience/issuer rejects, and TLS.
19. Verify cloud IAM/STS permissions and confirm old tokens fail via live checks.
20. Audit CI/admission policies, token leaks in logs/sidecars, and image/container mounts.
21. Document timeline, root cause, owners, lessons learned, alert improvements, and evidence.
22. Schedule periodic reviews of orphan SAs, broad RBAC bindings, and long-lived credential exceptions.

**There is no single "revoke ServiceAccount" button that instantly kills every Kubernetes API token, mesh certificate, and cloud temporary credential.** Incident response must target each verifier and issuing authority.

## 27. Technical Acceptance Matrix

| Test ID | Scenario | Expected Result |
|---|---|---|
| T01 | Pod omits explicit SA in sensitive workload | Admission reject or explicit exception |
| T02 | HTTP-only workload needing no API token | `automountServiceAccountToken: false` and no default token |
| T03 | Workload needing projected audience token | Volume matches audience/TTL with zero token leakage |
| T04 | Running Pod SA differs from manifest due to mutation | Drift detected, owner verified |
| T05 | `default` SA bound to out-of-policy privileged role | BLOCK |
| T06 | Checkout SA `GET`s named ConfigMap | API RBAC ALLOW |
| T07 | Checkout SA `LIST`s all ConfigMaps | API RBAC DENY absent other grants |
| T08 | Checkout SA `GET`s Secrets | API RBAC DENY |
| T09 | Checkout SA `CREATE`s Pods | API RBAC DENY if unneeded |
| T10 | Checkout SA `CREATE`s RoleBindings | API RBAC DENY |
| T11 | Untrusted user tries launching Pod with privileged SA | Admission/RBAC DENY |
| T12 | Short-lived `TokenRequest` token | Expiry and binding verified |
| T13 | Relying party receives wrong-audience token | Authentication DENY |
| T14 | Relying party receives wrong-issuer token | Authentication DENY |
| T15 | Relying party receives expired token | Authentication DENY |
| T16 | Relying party receives malformed/unsigned token | Authentication DENY |
| T17 | `TokenReview` returns `authenticated=false` | Reject request |
| T18 | Offline JWT validation receives token from deleted Pod | Do not treat as indefinitely valid; enforce binding/revocation |
| T19 | App tries logging raw bearer token | Security logging check FAIL / redacts |
| T20 | Checkout SA → payment `POST /charges` | Network + mTLS + business policy ALLOW |
| T21 | Checkout SA → payment `GET /admin/export` | Authorization DENY |
| T22 | Catalog SA carrying `checkout` network label | Network may reach, workload identity DENY |
| T23 | Wrong-namespace SA also named `checkout-sa` | Authorization DENY |
| T24 | Wrong-cluster SA sharing namespace/name | Issuer/trust-domain DENY |
| T25 | Untrusted namespace → payment | NetworkPolicy DENY per path |
| T26 | Checkout Pods → payment TCP/8443 | NetworkPolicy ALLOW |
| T27 | Checkout Pods → DB direct | Network deny absent business need |
| T28 | Checkout egress to approved DNS UDP/TCP 53 | ALLOW per DNS policy |
| T29 | Checkout egress to unapproved Internet host | DENY |
| T30 | App presents Kubernetes API token to payment gateway | DENY for wrong audience |
| T31 | Mesh payment mTLS `STRICT` | Plaintext callers denied on protected datapath |
| T32 | Mesh `AuthorizationPolicy` on payment Pods | Allow/deny aligns with principal and method |
| T33 | One payment Pod lacks mesh injection | Unprotected workload detected, release BLOCKED |
| T34 | Gateway terminates mTLS then calls payment | Actual principal recognized and auth context securely propagated |
| T35 | Client spoofs `X-Service-Account` | Grants zero elevation |
| T36 | Direct PodIP/NodePort bypasses gateway | DENY or app authenticates directly |
| T37 | Monitoring SA → `/metrics` | Read-only ALLOW |
| T38 | Monitoring SA → mutation API | DENY |
| T39 | Migration Job uses dedicated SA | Bounded scope/lifetime, audited |
| T40 | Out-of-policy Kubernetes `exec`/debug access | RBAC DENY |
| T41 | Staging SA tries assuming prod cloud role | Cloud IAM/STS DENY |
| T42 | Approved cloud SA federation | Receives minimal role/permissions |
| T43 | Token cache after kubelet rotation | Client reloads/retries cleanly |
| T44 | SA token nears expiration needing renewal | Traffic stays within SLO; alerts fire on failure |
| T45 | DNS A/AAAA and IPv4/IPv6 traffic | Equivalent security policy |
| T46 | NetworkPolicy YAML exists yet CNI does not enforce | BLOCK |
| T47 | Another policy opens broad ingress via additive rule | Detected and remediated |
| T48 | Certificate renewal / trust root rotation | mTLS handshake and identity checks PASS |
| T49 | Per-tenant/order API authorization | Caller blocked from other tenants' records |
| T50 | Namespace/SA deleted, cleanup | Tokens/roles/metrics reconciled |
| T51 | Token theft incident drill | Revoked/contained per credential type and verified |
| T52 | HA/DR and secondary cluster | Consistent trust domains/roles/policies without over-granting |
| T53 | Telemetry/Audit | Captures identity, action, policy, decision, UTC without raw secrets |
| T54 | IaC/admission review | Declared and runtime SA/RBAC/mesh/CNI match |
| T55 | Deny test times out while payment is unhealthy | INCONCLUSIVE, never fake PASS |
| T56 | Canary rollout of new policy | SLOs, errors, identity rotation, and negative tests PASS |

This matrix is a **reference test suite**, not a requirement that every platform have all 56 cases. Unapplicable items must record **N/A with justification**, never auto-mark PASS.

## 28. Common Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Treating ServiceAccount as a default Kubernetes firewall identity | Any Pod can reach Services if network policy allows | NetworkPolicy/CNI + service identity |
| Using RoleBindings to protect `POST /charges` | Application Services do not read K8s RBAC natively | Mesh/gateway/app authz |
| Using Pod labels alone as authentication | Labels can be misassigned/spoofed by deployers | Cryptographic token/mTLS identity |
| Granting `cluster-admin` to every app SA | Full cluster compromise if token leaks | Least-privilege Roles/Bindings |
| Attaching broad rights to `default` SA | Pods inherit unneeded identity/rights | Dedicated SAs and admission |
| Letting any Pod pick any privileged SA | Workload privilege escalation | Pod-create RBAC/admission restrictions |
| Automounting tokens when app needs none | Larger token-theft surface | Disable automount, explicit minimal tokens |
| Sharing static long-lived Secret tokens across services | Hard to revoke, wide blast radius | Bound short-lived tokens / federation |
| Base64-decoding JWTs without verification | Ignores signature, issuer, audience, expiry | Trusted validator / `TokenReview` |
| Skipping audience validation | Token replayed across wrong services | Exact audience allowlist |
| Comparing ServiceAccount names alone | Namespace/cluster issuer collisions | Full verified identity and trust domain |
| Logging tokens to debug 401s | Credential leakage | Log error codes, minimal claims, redact |
| Sending Kubernetes API tokens to external partners | Wrong-purpose token exposure | Purpose-built credentials or federation |
| Equating mTLS success with business authorization | Cert-holding caller can still abuse records | Per-resource action/tenant checks |
| Letting payment trust client-supplied user headers | Identity spoofing | Trusted proxy / verified context |
| Applying ingress NetworkPolicy only | Caller egress or DNS may still fail/leak | Check both directions and dependencies |
| Assuming NetworkPolicy matches SAs natively | Standard API offers L3/L4 selectors only | Mesh app auth or vendor identity policy |
| Forgetting additive policy semantics | Sibling policy widens network access | Effective policies + negative tests |
| Ignoring NodePort/PodIP/`hostNetwork` | Bypasses gateway authn | Endpoint inventory + CNI/cloud controls |
| Forgetting gateways re-originate identity on new hops | Backend sees gateway principal | Explicit delegation/propagation |
| Wildcarding SA subjects in cloud federation | Staging assumes prod roles | Tight issuer/aud/subject IAM trusts |
| Rotating SA tokens without revoking cloud STS sessions | Exchanged STS tokens remain usable | Revoke/expire per provider |
| Assuming HTTP 403 means "network blocked" | App denies differ from CNI denies | Correlate layer-specific logs |
| Assuming SA is denied when `kubectl auth can-i --as` lacks impersonation | Misread impersonation failure | Inspect exact error and caller rights |
| Testing mTLS with `curl -k` | Skips server identity verification | Enforce CA and hostname validation |
| Testing only a single cluster | Cross-cluster issuer collisions | Multi-cluster trust tests |
| Closing incidents immediately after deleting a Pod | Bound/static/cloud tokens outlive Pods differently | Credential-specific containment |

## 29. Review Questions and Answers

**Question 1 — Kubernetes API vs. Application?** `checkout-sa` has a RoleBinding to `get configmaps`. Does this automatically allow calling `POST /charges` on payment API?

**Answer:** No. Kubernetes RBAC governs the **Kubernetes API**; payment HTTP authorization requires independent gateway/mesh/app policy.

**Question 2 — Default SA.** When a Pod omits `serviceAccountName`, which account does it normally use?

**Answer:** The `default` ServiceAccount in its namespace. Avoid binding broad permissions to this shared account.

**Question 3 — Pod identity.** A Pod declares `serviceAccountName: checkout-sa`. Does that prove the live client actually uses that SA's token?

**Answer:** Not yet. Verify runtime/admission state, token/cert validation, and caller context rather than reading YAML alone.

**Question 4 — Automount.** With `automountServiceAccountToken: false`, can a Pod still receive an explicit projected token?

**Answer:** Yes. That setting controls the default mount; explicitly declared `projected.serviceAccountToken` volumes must be audited separately.

**Question 5 — Service routing.** Kubernetes Service `payment-api` has a `ClusterIP`. Does Kubernetes automatically allow only checkout's SA to connect?

**Answer:** No. Services route traffic; there is no standard SA allowlist in `ServiceSpec`.

**Question 6 — Standard NetworkPolicy.** Does `networking.k8s.io/v1 NetworkPolicy` have a `serviceAccountName` peer selector?

**Answer:** No. It selects Pods/namespaces/IPs/ports; vendor CRDs or service meshes may offer identity-based policies outside the standard API.

**Question 7 — Label spoofing.** A Pod using SA `catalog` but labeled `app=checkout` calls payment. What happens?

**Answer:** Label-based NetworkPolicy may permit the TCP connection, while mTLS/token identity authorization must **deny SA `catalog`** unless authorized.

**Question 8 — Role scope.** Does a Role granting `get` on one ConfigMap via `resourceNames` grant `list secrets`?

**Answer:** No. Permissions depend on resource, verb, namespace, name, and all applicable bindings.

**Question 9 — Token audience.** A validly signed token with `aud=kubernetes` is sent to relying party `payments-api`. Should it be accepted?

**Answer:** No, if audience does not match the configured policy.

**Question 10 — Decoding JWTs.** Does decoding `sub=system:serviceaccount:shop:checkout-sa` prove a token is valid?

**Answer:** No. Anyone can decode a JWT without a valid signature; verify issuer/keys/audience/expiry and required bindings.

**Question 11 — TokenReview.** Does HTTP 200 from creating a `TokenReview` mean the token passed authentication?

**Answer:** No. Inspect `status.authenticated`, verified audiences/identity, errors, and role mappings.

**Question 12 — Offline JWTs.** A token's signature stays valid after its Pod is deleted. Is the token guaranteed usable?

**Answer:** You cannot assume so. Token binding/lifecycle may require `TokenReview` or revocation mechanisms; offline signature validation has limits.

**Question 13 — mTLS.** The mesh authenticates principal `checkout`. Is that enough for checkout to update any tenant's transactions?

**Answer:** No. Payment must still verify business authorization, tenant, and caller/user roles.

**Question 14 — Gateway.** When an ingress gateway uses mTLS to reach payment, which principal does payment see?

**Answer:** Typically the **gateway workload identity**, not `checkout`; explicit delegation/verified assertions and per-hop policies are required.

**Question 15 — AuthorizationPolicy.** Is an Istio ALLOW rule matching principal/method equivalent to a Kubernetes RBAC RoleBinding?

**Answer:** No. `AuthorizationPolicy` is a mesh-enforced service policy; RBAC governs Kubernetes API permissions.

**Question 16 — ServiceAccount and Cloud.** Can a RoleBinding alone grant access to cloud object storage?

**Answer:** No. Cloud APIs require cloud IAM/federation or managed credentials outside Kubernetes RBAC.

**Question 17 — Cross-cluster.** Both clusters contain `shop/checkout-sa`. Is matching namespace/name sufficient?

**Answer:** No. Enforce issuer/trust-domain checks and explicit federation so staging cannot impersonate production.

**Question 18 — Network deny.** Checkout has a valid token yet connections to payment time out over TCP. Does that prove the token is invalid?

**Answer:** No. Check Service endpoints, DNS, NetworkPolicy, cloud firewalls, and routing before blaming authentication.

**Question 19 — 403.** Payment returns HTTP 403 to `GET /admin/export` from checkout. Could this be desired behavior?

**Answer:** Yes, when payment authenticated checkout and mesh/business authorization intentionally denied that operation.

**Question 20 — Token lifecycle.** Kubelet rotates the projected token while the app keeps the initial token cached in RAM forever. Outcome?

**Answer:** Once the cached token expires, requests fail with 401; apps must re-read the token file or use refresh-capable client libraries.

**Question 21 — Egress.** Since payment authenticates checkout anyway, can checkout keep full Internet egress open?

**Answer:** Not by default. Restrict egress to dependencies to shrink C2/exfiltration and token-leakage risk.

**Question 22 — Default deny.** Does a default-deny ingress NetworkPolicy on payment block all traffic unconditionally if another policy adds allows?

**Answer:** No. Standard NetworkPolicies combine additively; inspect all effective policies.

**Question 23 — Monitoring.** A metrics SA holds read-only Kubernetes API RBAC yet can hit a payment mutation endpoint over the same network. Where to fix?

**Answer:** Network policy, mesh, and app authorization must block mutations; read-only Kubernetes API RBAC does not protect application business APIs.

**Question 24 — Incident.** Is deleting the `checkout` Pod after a token leak enough to close the incident?

**Answer:** Never assume so. Determine token type, bindings, cloud STS sessions, audit logs, authorizations, and verifier behavior, then verify containment/revocation.

## 30. Implementation and Acceptance Checklist

- [ ] Clearly distinguish **Kubernetes API, application API, cloud service, and admin interface** targets.
- [ ] Every workload has an explicit ServiceAccount, namespace, and owner without careless privilege sharing.
- [ ] Sensitive workloads declare an explicit `serviceAccountName`; `default` SA has no broad privileges.
- [ ] Pods receive Kubernetes API tokens only when genuinely required; automounting is restricted.
- [ ] Explicit projected tokens enforce scoped audience, TTL, binding, and mount review.
- [ ] No ownerless or unjustified long-lived static tokens remain.
- [ ] Roles/RoleBindings grant minimal **verbs/resources/`resourceNames`**.
- [ ] Specially audit ClusterRoleBindings/`cluster-admin`, Secret reads, and Pod/RoleBinding mutations.
- [ ] Guard Pod creation, `exec`, debug, and SA assignment via admission/RBAC.
- [ ] Never mistake Kubernetes Service/Endpoint/Ingress for SA identity authentication.
- [ ] Enforce ingress/egress NetworkPolicy/CNI scoped to intended callers and destinations.
- [ ] Do not write standard NetworkPolicies assuming native ServiceAccount selectors exist.
- [ ] Protect Pod/namespace label control against unauthorized edits.
- [ ] Service mesh/gateway/app authenticates **caller identity via tokens/mTLS**.
- [ ] Verifiers check issuer, trusted keys/signatures, audience, expiry, and binding/revocation per requirements.
- [ ] `TokenReview` gateways run with dedicated minimal API permissions, never granted broadly to all Pods.
- [ ] Clients never forward default Kubernetes API server tokens to unrelated services.
- [ ] Test Kubernetes RBAC and application service authorization independently.
- [ ] Backends verify business methods, tenants, resources, and end-user delegation post workload authn.
- [ ] Validate Istio/mesh policies against version, dataplane/mTLS enrollment, and trust domains.
- [ ] Gateways strip/overwrite untrusted identity headers; direct bypass to backends is blocked.
- [ ] Eliminate PodIP/NodePort/`hostNetwork`/direct-route bypasses around enforcement points.
- [ ] Align cloud workload identity/STS trusts strictly to exact SA, issuer, audience, and environment.
- [ ] Keep cloud IAM roles/resource policies least-privilege even when bound to SAs.
- [ ] Permit cross-cluster trust domains/federation strictly for approved identities.
- [ ] Maintain required network paths for DNS, telemetry, secrets, token refresh, and cert renewal.
- [ ] Constrain Internet/private/metadata egress according to threat model.
- [ ] Enforce TLS server hostname/trust verification and mTLS client identity checks; never use trust-all.
- [ ] Never log raw JWTs, secret tokens, `Authorization` headers, or private keys.
- [ ] Audit records capture verified principal, policy, action, decision, resource, and UTC timestamp.
- [ ] Verify runtime Pod SA, effective RBAC, NetworkPolicy, and live mesh/ingress behavior.
- [ ] Run negative tests for wrong SA, namespace, cluster, issuer, audience, expiry, and action.
- [ ] Run positive tests confirming legitimate service flows, authentication, and app SLOs.
- [ ] Test token/cert rotation to rule out stale credential caching.
- [ ] Maintain incident playbooks handling SA tokens, mesh certs, and cloud temporary credentials separately.
- [ ] Never close critical findings solely on timeouts, HTTP 200s, or a passing YAML manifest.
- [ ] Require owner, change ticket, revision, review, and rollback plan for every change.
- [ ] Perform specialized technical content QA prior to publishing.

## 31. References

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccount concepts, Pod identity, and tokens.
- [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName`, automounting, and projected service account tokens.
- [Kubernetes — ServiceAccount Token Volume Projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection): audience, expiration, and token volumes.
- [Kubernetes — TokenRequest API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-request-v1/): requesting ServiceAccount tokens.
- [Kubernetes — TokenReview API](https://kubernetes.io/docs/reference/kubernetes-api/authentication-resources/token-review-v1/): verifying tokens via the API server.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles, RoleBindings, ClusterRoles, and least privilege.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): users/service accounts, JWTs, and authentication.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): enforcement when creating/modifying resources.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): selectors, additive rules, ingress/egress, and CNI limitations.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): Service routing and endpoints.
- [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identity and SPIFFE IDs.
- [SPIRE — Concepts](https://spiffe.io/docs/latest/spire-about/spire-concepts/): issuing SVIDs and workload attestation.
- [Istio — Security Authorization](https://istio.io/latest/docs/concepts/security/#authorization): enforcing policy on mTLS identity.
- [Istio — PeerAuthentication](https://istio.io/latest/docs/reference/config/security/peer_authentication/): mTLS modes and workload selectors.
- [Istio — AuthorizationPolicy](https://istio.io/latest/docs/reference/config/security/authorization-policy/): principals, operations, and policy matching.
- [AWS EKS — IAM roles for service accounts](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html): IRSA and trust from ServiceAccounts.
- [AWS EKS — Pod Identities](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html): EKS Pod Identity model.
- [Google Cloud — Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/concepts/workload-identity): workload federation with Google Cloud IAM.
- [Microsoft Learn — Microsoft Entra Workload ID for AKS](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview): identity federation for AKS.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): per-resource authentication/authorization rather than implicit trust from network location.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): securing workloads, orchestration, and container networks.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims, issuer, audience, and expiration.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization server metadata where applicable.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): channel authentication and TLS.
- **Documentation for your organization's exact CNI, service mesh, cloud IAM/STS, API gateway, and Kubernetes versions:** verify actual runtime behavior, defaults, CRDs, and trust configurations before applying examples to production.

**Remember:** **A ServiceAccount is a namespaced Kubernetes workload identity, not an HTTP filter or automatic firewall for every Service.** **Kubernetes API** access relies on API authentication and RBAC; **application Service** calls need constrained network reachability, **cryptographically verified workload identity** via mTLS/appropriate tokens, and **action/data-level authorization**; cloud services additionally require federation/IAM. Only by protecting tokens, issuers/audiences, admission, multi-cluster trusts, logging/auditing, and testing both allows and denies do you establish a trustworthy security boundary.
