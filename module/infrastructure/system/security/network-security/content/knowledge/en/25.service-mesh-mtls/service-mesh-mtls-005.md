# Peer Authentication and Request Authentication in a Service Mesh: Workload Identity, JWT, and Access Control

A microservices system running on Kubernetes includes `frontend`, `orders-api`, `payment-api`, and `database`. `frontend` calls `orders-api` over the internal network. Logged-in users send an access token in their HTTP requests, while `frontend` itself is a workload holding a distinct identity issued and verified by the service mesh. When `orders-api` receives a request, there are **two distinct questions**:

1. **Peer authentication:** *Which workload/service actually initiated this connection?* For example, `frontend`'s service account, verified via **mutual TLS (mTLS)**.
2. **Request authentication:** *Which user/client identity does the request carry, and is the token valid?* For example, a **JWT** access token issued by a trusted identity provider.

And there is a third question that must not be overlooked: **Authorization:** *Does that workload, acting on behalf of that user, have permission to perform this operation on this data?*

A successful mTLS connection **does not prove** the user is permitted to place an order. A valid JWT **does not prove** the request came from a trusted frontend. Authenticated peer and JWT identities still **do not automatically** grant access to read all orders. These layers must work alongside segmentation, NetworkPolicy, firewalls, ingress gateways, IAM, and application-layer controls.

Within the **Service mesh and mTLS** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson explores how to build these trust boundaries using general service mesh concepts while illustrating specific **Istio** resources: `PeerAuthentication`, `RequestAuthentication`, and `AuthorizationPolicy`. Exact syntax and effective scope can vary by Istio version, sidecar/ambient datapath, and target object type; verify every example in a real environment before deploying.

After this lesson, you will be able to:

1. Explain the difference between **peer identity** and **request identity**, as well as authentication and authorization.
2. Describe mTLS handshakes, certificate chains, trust domains, and SPIFFE-style workload identities.
3. Read and write Istio `PeerAuthentication` with `STRICT`, `PERMISSIVE`, and `DISABLE` modes within supported scopes.
4. Read and write Istio `RequestAuthentication` to validate JWT issuer, audience, JWKS, signature, expiration, and token sources.
5. Combine it with `AuthorizationPolicy` to **actually require a JWT**, restricting by peer principal and HTTP method/path.
6. Predict outcomes for **missing JWT**, **invalid JWT**, **bad mTLS**, **valid peer lacking permission**, or multiple overlapping policies.
7. Explain deployment nuances at ingress gateways, sidecars, and ambient mesh/waypoints, including traffic not handled by proxies.
8. Design rollouts from compatibility modes to strict, observe failures, diagnose, and perform controlled rollbacks.
9. Build positive/negative labs, threat models, and checklists for secure service-to-service connections.

> **Convention:** `commerce`, `frontend`, `orders-api`, `issuer.example.test`, `api.example.test`, and all tokens/subjects in this document are example data. Hostnames in `.test` **have no real identity provider to reach**; learners must substitute issuers, JWKS, and CAs from an authorized lab. Illustrative manifests require Istio and matching capabilities; never apply verbatim to production.

## 1. Clearly Separating Three Decisions: Peer, Request, and Authorization

### 1.1. Peer authentication verifies the other end of the connection

In an mTLS-enabled service mesh, proxies or datapath components authenticate the **connecting party's certificate**. The certificate may bind to a workload identity such as:

```text
spiffe://cluster.local/ns/commerce/sa/frontend
```

This is an **illustrative SPIFFE URI**, representing service account `frontend` in namespace `commerce` within trust domain `cluster.local`. It is **not** a DNS name or Kubernetes label `app=frontend`.

When `orders-api`'s proxy verifies the mTLS connection, it can establish that the peer presented a valid certificate for that identity, assuming trusted PKI and mesh config. That **does not prove who the end user** sending the request is.

### 1.2. Request authentication verifies the request's token

In HTTP/gRPC, a request may carry:

```http
GET /orders/123 HTTP/1.1
Host: orders-api.commerce.svc.cluster.local
Authorization: Bearer <signed-access-token>
```

A JWT access token might contain claims like:

```json
{
  "iss": "https://issuer.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "iat": 1795800000,
  "exp": 1795803600,
  "scope": "orders:read"
}
```

This is an **example payload**, not a signed JWT or usable token; timestamps are illustrative as well. A valid JWT must be verified for **signature, trusted keys, issuer, audience, relevant claims, and validity window** per policy. Base64URL-decoding a token alone is not authentication.

Upon request authentication, the mesh knows the request asserts subject `user-123` signed by a trusted issuer. That **does not automatically ensure** this user may view order `123`: the application must still verify ownership/tenant/role against business data.

### 1.3. Authorization decides access permissions

Given two authenticated identities:

```text
Peer identity:       frontend workload
Request identity:    user-123
Operation:           GET /orders/123
Resource owner:      user-987
```

The proper outcome is usually **DENY**, even though both mTLS and JWT are valid, because `user-123` may not be permitted to read `user-987`'s order.

Service mesh `AuthorizationPolicy` can restrict **paths, HTTP methods, peer principals, request principals, and certain claims**, whereas dynamic business checks like order ownership or granular ABAC typically belong in the **application or a business-aware authorization system**.

### 1.4. Comparison table

| Question | Peer authentication | Request authentication | Authorization |
|---|---|---|---|
| Who is verified? | Workload/service peer | User/client or subject in request token | What caller/subject may do |
| Common mechanism | mTLS + X.509 + SPIFFE ID | JWT + JWKS + issuer/audience | RBAC/ABAC/policy + business rules |
| Typical processing layer | TLS transport at proxy/mesh | HTTP/gRPC L7 at proxy/gateway | L4/L7 proxy and application |
| Example identity | `cluster.local/ns/commerce/sa/frontend` | `https://issuer.example.test/user-123` (logical principal format) | Allow `GET /orders` yet deny `/admin` |
| Missing/invalid | mTLS handshake fails or policy unsatisfied | JWT rejected if invalid and policy applies | Request denied when no rule matches |
| Does not solve alone | User/tenant identity, URL-level authorization | Whether connection uses mTLS or true workload peer | Whether keys/certs/tokens are valid without authentication |

**Rule:** *Authentication establishes identity; authorization decides actions.* Never treat an authentication signal as proof of access permission.

## 2. Request Path: From Socket to Business Decision

### 2.1. Inside a sidecar service mesh

```mermaid
sequenceDiagram
    participant U as User
    participant G as Ingress Gateway
    participant FP as Frontend Proxy
    participant OP as Orders Proxy
    participant A as Orders Application
    U->>G: HTTPS + user JWT
    G->>G: TLS / authn / edge policy if configured
    G->>FP: Forward request along protected route
    FP->>OP: mTLS handshake + request JWT (if validly propagated)
    OP->>OP: PeerAuthentication checks mTLS connection
    OP->>OP: RequestAuthentication validates JWT
    OP->>OP: AuthorizationPolicy evaluates peer + request + operation
    alt Allowed
        OP->>A: Forward HTTP/gRPC
        A->>A: Check data/tenant permissions
        A-->>U: Business response via proxies
    else Denied
        OP-->>U: 401/403 or corresponding error via proxies
    end
```

**Note:** the diagram illustrates functional stages, not a guaranteed filter order across every version or TLS termination point. Error responses may originate at ingress, mesh proxies, or the application with varying HTTP codes depending on cause.

In a sidecar mesh, mTLS typically operates **proxy ↔ proxy**. The **local app ↔ sidecar** segment may be plaintext inside the same Pod netns depending on config. Therefore, in compliance documentation, record **exact encryption start/end points and identity check points**, avoiding false claims that every byte is app-to-app end-to-end encrypted.

### 2.2. One request spans multiple hops and identities

```text
User
  → Public TLS → Gateway
  → Internal mTLS → Frontend
  → Internal mTLS → Orders API
  → TLS → Database
```

At each hop, **peer identity** can differ:

- Gateway sees the Internet TLS client; clients may authenticate solely via bearer tokens without presenting client certificates.
- Frontend receives connections from the gateway (`peer = gateway`).
- Orders receives connections from frontend (`peer = frontend`).
- Database receives connections from the orders workload or a database proxy/connector.

**User JWTs are not automatically propagated unchanged across every hop.** Apps/gateways need policies for token propagation, token exchange, audience scoping, delegation, and avoiding logging/leaks. If the gateway strips tokens before calling backends, backend `RequestAuthentication` cannot conjure a subject out of thin air.

### 2.3. TLS handshake and HTTP token are separate stages

```text
1. TCP/transport established per network and policy.
2. TLS handshake:
      server certificate verified
      client certificate verified if mTLS
      session keys established
3. HTTP request transmitted over established channel:
      Authorization: Bearer JWT
4. L7 proxy validates JWT and applies request authorization.
5. Application checks business authorization.
```

If the mTLS handshake fails in step 2, the backend HTTP handler **may never receive a request**—so there may not be an HTTP `401`. If the JWT is bad in step 4, TLS succeeded yet the proxy may return `401`. If identities are valid yet unauthorized, proxy or app typically returns `403`, depending on policy.

### 2.4. Authenticated identity does not mean authorized identity

Example:

```text
Trusted workload certificate: frontend
JWT: valid, issuer=corporate IdP, audience=orders-api
Request: DELETE /orders/123
```

The mesh still needs an authorization policy deciding whether `frontend` **is permitted** to call `DELETE`. The app must also verify whether the user/role may delete the order. This is why enabling only `STRICT` mTLS or only JWT validation cannot achieve least privilege.

## 3. Service Mesh Workload Identity and PKI

### 3.1. X.509 certificates prove the peer

In a typical mesh, workloads/proxies receive short-lived certificates from a trusted CA or control plane. The certificate contains a **Subject Alternative Name** representing workload identity in a mesh-supported format (e.g., SPIFFE URI).

During an mTLS handshake:

1. The connecting side presents its certificate and proves possession of the private key.
2. The peer validates the certificate chain to a trust anchor, validity window, key usage, and configured identity.
3. Control and data planes map certificate identity to the provisioned workload/service account.
4. L4/L7 policies use the verified identity to make permission decisions.

**A CA-valid certificate is insufficient** if all services share one identity or policies permit the entire trust domain. Risks lie in **issuer trust scope**, issuance controls, workload/service account creation rights, and authorization rules.

### 3.2. SPIFFE ID and Istio principal

URI example:

```text
spiffe://cluster.local/ns/commerce/sa/frontend
```

In Istio authorization, principal identifiers are typically written as:

```text
cluster.local/ns/commerce/sa/frontend
```

Do not confuse this with:

- Kubernetes Pod `metadata.name`.
- Label `app: frontend`.
- Service DNS `frontend.commerce.svc.cluster.local`.
- JWT user `sub: user-123`.

These serve different purposes. Secure workload identity must tie to a service account and controlled certificate issuance; a workload can change Pod IPs/names while retaining its service identity when properly deployed.

### 3.3. Certificates do not verify user permissions

To stop `frontend` from calling sensitive `payment-api` endpoints, mTLS alone is insufficient. If mesh policies permit **any trusted certificate**, an attacker compromising `frontend` can still call `payment` as a valid workload.

Restrict with `AuthorizationPolicy` based on:

- Source principal/service account.
- Namespace and available trusted attributes.
- Destination workload/port.
- HTTP method/path when L7 enforcement is truly active.
- Valid request principal or JWT claims where required.

### 3.4. Key rotation channels and CA outages

A service mesh can automatically issue and rotate workload certificates. Operations must:

- Bound certificate lifetimes and protect private keys.
- Verify system clocks and certificate `NotBefore`/`NotAfter`.
- Monitor CSR failures, CA/control-plane health, and secret distribution.
- Never disable verification to mask CA errors.
- Maintain backups and rotation procedures for trust anchors/issuers.
- Test mTLS and service authorization after CA, namespace, service account, or trust domain changes.

**mTLS depends on the trust domain.** For multi-cluster setups, design federation or trust-domain aliases carefully; never open wildcard principals simply because two clusters share service names.

## 4. Istio `PeerAuthentication`: Authenticating Inbound Connections with mTLS

`PeerAuthentication` is an Istio security configuration resource governing **acceptance of inbound mTLS connections** at workloads within policy scope. It is not a Kubernetes `NetworkPolicy` and does not set user/HTTP-method permissions.

### 4.1. Key modes to know

| `mtls.mode` | Meaning in matching sidecar model | Risks and purpose |
|---|---|---|
| `STRICT` | Requires mTLS for inbound connections covered by policy | Eliminates plaintext/non-mesh peers; may break legacy clients |
| `PERMISSIVE` | Accepts both mTLS and plaintext on supported processing paths | Useful during migration; **does not** ensure all connections are encrypted |
| `DISABLE` | Disables mTLS validation at endpoint/port per supported mode | Use only with strict justification and scope; easily leaves unauthenticated paths |
| `UNSET` | Inherits from higher-scoped policy/config | Verify effective policy; never assume it means strict |

**Do not confuse these modes with client outbound settings.** `PeerAuthentication STRICT` mandates inbound mTLS at the destination; the client side also needs matching connection mode, TLS settings, and identity. With auto-mTLS enabled, proxies may pick mTLS for mesh destinations, yet verify rather than assuming every peer supports it.

**Especially for ambient mesh:** modes/exceptions do not mirror sidecar mode identically; `DISABLE` is not a supported mechanism to turn off mTLS in common ambient Istio models. Verify your actual version and datapath rather than copying sidecar port-level configs onto ztunnel unchecked.

### 4.2. Enabling `STRICT` for an entire namespace

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: namespace-strict-mtls
  namespace: commerce
spec:
  mtls:
    mode: STRICT
```

Omitting `selector` targets **namespace scope** per Istio rules. When the data plane enforces it and a source sends plain HTTP/TCP over a protected path, connections may be rejected **before HTTP request processing**.

**Caution:** A namespace may contain unmeshed workloads, legacy jobs, probes, gateways, or node traffic. Never enforce namespace-wide strict without listing flows and testing every peer.

### 4.3. Enabling `STRICT` for one workload via label

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: orders-peer-strict
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  mtls:
    mode: STRICT
```

This example selects `app=orders-api` workloads in namespace `commerce` in supported Istio models. It **does not automatically affect other services or Pods** merely for sharing the namespace.

Always verify:

- Current Pod labels and labels after rolling updates.
- Whether the workload is actually managed by the sidecar/ambient datapath.
- Which namespace/root or workload-specific policies are active.
- Whether conflicting policies exist at the same scope.
- Whether traffic from gateways/ingress/external meshes uses mTLS.

### 4.4. `PERMISSIVE` supports migration, not a default end security state

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: orders-transition
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  mtls:
    mode: PERMISSIVE
```

When a workload serves both mesh-enabled and legacy clients, `PERMISSIVE` helps measure **which clients still send plaintext** prior to switching to strict. However:

- During permissive mode, plaintext callers may **lack an authenticated peer principal**.
- Never grant privileges based on **untrusted source IPs/headers** as if equivalent to mTLS principals.
- `AuthorizationPolicy` can still restrict specific sources/operations, though mTLS-aware policies must recognize plaintext lacks that identity signal.
- Define a **migration end date**, legacy client inventory, and negative tests.

### 4.5. Per-port customization when genuinely necessary

In sidecar Istio models supporting port-level configuration, you may encounter:

```yaml
# SYNTAX ILLUSTRATION ONLY; DO NOT USE TO LEAVE PORTS OPEN BY DEFAULT.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: app-port-exception-example
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  mtls:
    mode: STRICT
  portLevelMtls:
    8081:
      mode: DISABLE
```

This illustrates **sensitive exception semantics**, not a recommended baseline. `portLevelMtls` in Istio targets the **workload port** where the proxy handles traffic, not by default the Service port; do not infer key `80` from `Service port: 80` when `targetPort: 8080`.

If creating a plaintext port exception, require:

1. Business justification, owner, expiration date, and audit.
2. Source restriction via NetworkPolicy/host firewall within enforceable scope.
3. Guarantees against leaking data/secrets or unconditionally accepting spoofed JWT/identity headers.
4. Corresponding TLS/probe test scenarios and direct-path tests.
5. A plan to remove the exception post-migration.

**Never copy port-level `DISABLE` into ambient mesh as a clone of sidecar config.** Enforcement capabilities/limits depend on the data plane.

### 4.6. Absence of `PeerAuthentication` does not mean absence of mTLS

Istio has mesh/global/namespace defaults, automatic mTLS selection between meshed peers, and potentially broader-scoped `PeerAuthentication` resources. Therefore, **seeing no resource in a namespace does not prove traffic is plaintext or strict**.

Inspect **effective configuration** at proxies/workloads, connection metadata, peer certificates/identities, and negative tests from non-mTLS sources.

## 5. Istio `RequestAuthentication`: Validating JWTs Per Request

`RequestAuthentication` specifies how workloads/proxies **validate JSON Web Tokens** on applicable requests, typically L7 HTTP/HTTP2/gRPC traffic handled by the proxy.

### 5.1. Example JWT configuration

```yaml
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: orders-jwt-validation
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  jwtRules:
    - issuer: "https://issuer.example.test"
      jwksUri: "https://issuer.example.test/.well-known/jwks.json"
      audiences:
        - "orders-api"
      fromHeaders:
        - name: Authorization
          prefix: "Bearer "
```

**`.test` URLs are placeholders only**, with no live JWKS server. Do not deploy verbatim. In a lab, use an issuer capable of issuing signed JWTs, a trusted JWKS endpoint reachable by the data/control plane per implementation, and `orders-api`'s actual audience.

Meaning:

- `selector` chooses target workloads by labels in namespace `commerce` in matching sidecar models.
- `issuer` must match JWT `iss` **exactly** per validation rules, including trailing `/` if present on the real issuer.
- `jwksUri` supplies **public keys** to verify JWT signatures; private signing keys are never published.
- `audiences` restricts tokens to those issued **for this API**.
- `fromHeaders` specifies extracting tokens from `Authorization: Bearer ...`.

Beyond this rule, the system still needs TLS transport, token issuance/rotation, and proper authorization policies.

### 5.2. Core behavior: "validate token if present" differs from "require a token"

This is the most frequent pitfall when starting with Istio:

| JWT in request | `RequestAuthentication` alone | Plus `AuthorizationPolicy` requiring `requestPrincipals: ["*"]` |
|---|---|---|
| **No token** | Usually **not rejected solely for missing token** | **DENY** unless matching another allow rule |
| Valid JWT, right issuer/audience | Authenticated, gets request principal | May **ALLOW** if other conditions also match |
| Bad signature/issuer/audience/expired JWT | Usually **rejected at authentication** by proxy | Remains rejected; does not reach normal authorization |
| Valid token, request lacks permission | JWT auth succeeds | **DENY** by method/path/peer/claims |

**Key point:** `RequestAuthentication` **does not automatically require every request to carry a JWT**. To mandate tokens, pair it with `AuthorizationPolicy` or appropriate application checks.

Exact HTTP status codes (`401`/`403`) depend on rejection point and proxy version. When debugging, distinguish **authentication failure** from **authorization failure** via logs and filter response flags.

### 5.3. How is a JWT validated?

For a JWT formatted `header.payload.signature`, validation includes:

1. Parse token in supported format; never merely Base64URL-decode.
2. Read header, determine algorithm and key ID `kid` per policy.
3. Fetch **verification key** from trusted JWKS and verify signature.
4. Verify `iss` matches configured issuer.
5. Verify `aud` matches target API when required by policy.
6. Check `exp`, `nbf`, and time constraints; bound clock skew per mechanism.
7. Pass verified request principal/claims to authorization logic.

**Never fetch public keys from a URL declared inside the token itself without trusted issuer/JWKS policy.** JWT headers and payloads prior to signature verification are untrusted data. Never accept `alg=none` or algorithms outside the verifier allowlist.

### 5.4. `aud` is as critical as `iss`

Suppose the IdP issues a token for `reports-api`, yet `orders-api` checks only the issuer. A token with a completely valid signature and issuer can be **misused across services** if audience is unchecked.

```text
JWT:
  iss = https://issuer.example.test
  aud = reports-api

orders-api expects:
  aud = orders-api

Expected: REJECT
```

Audience checking curbs **token substitution** across services. Never let a backend accept tokens for all APIs simply because "the same IdP issued them."

### 5.5. Multiple JWT rules and token locations

A policy may handle multiple trusted issuers or token locations where appropriate, though this increases complexity:

- Restrict issuer/audience per tenant/service.
- Avoid configs letting a secondary issuer grant privileges equal to the primary issuer.
- Never assume sending **multiple simultaneous JWTs across headers/queries** resolves predictably; Istio has undefined behaviors for multiple tokens in a single request.
- Tokens in **URL query parameters** leak easily via browser history/proxies/access logs; avoid as default.
- Cookie/token headers must align with CSRF/browser defenses if web frontends exist.

Prefer **one clear token location**, tight issuer and audience constraints, and an explicit client contract.

### 5.6. When does `RequestAuthentication` fail to apply properly?

HTTP-semantic JWT request authentication **cannot inspect opaque TCP payloads or UDP packets**. If workloads use database protocols, custom binary protocols, or L4-only mesh datapaths, use other identity/protocol authorization mechanisms.

In **ambient mesh**, ztunnel focuses on **L4/mTLS**; request-level JWT/L7 rules require an L7-capable component such as a **configured waypoint proxy or ingress gateway** with workload/Service enrollment. Do not assume a sidecar workload-selector `RequestAuthentication` behaves identically at ztunnel.

## 6. `AuthorizationPolicy`: Combining Peer Identity and JWT into Access Control

In Istio, `PeerAuthentication` and `RequestAuthentication` produce verified identity signals. `AuthorizationPolicy` consumes those signals to decide whether a request may proceed.

### 6.1. Requiring a valid JWT for a workload

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-require-jwt
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  action: ALLOW
  rules:
    - from:
        - source:
            requestPrincipals: ["*"]
```

`requestPrincipals: ["*"]` here requires an **authenticated request principal**, typically produced upon successful JWT validation. When an ALLOW policy applies to a workload, requests not matching **any applicable ALLOW rule** are denied per Istio semantics, after evaluating higher-precedence policies.

**Prerequisite:** a matching `RequestAuthentication` must validate JWTs and populate request principals. Without request authentication, an allow rule requiring `requestPrincipals` will cause requests needing this permission to fail matching.

**Do not stop at a JWT-only rule** when you need to restrict workload peers, methods/paths, tenants, and resource owners. It allows any caller with a valid token to invoke endpoints not meant for them.

### 6.2. Restricting peer service account via mTLS

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-allow-frontend-peer
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/frontend"
      to:
        - operation:
            ports: ["8080"]
```

`source.principals` validates the **mTLS** peer principal. A plaintext client **has no equivalent trusted mTLS peer principal**. This example restricts access to `orders-api` port `8080` to the `frontend` service account per supported policy.

Yet this rule **does not require a JWT** and does not restrict HTTP methods or paths. Moreover, a compromised `frontend` workload could still invoke allowed operations over that connection.

### 6.3. Combining both peer and request principal in one rule

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-allow-frontend-with-jwt
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/frontend"
            requestPrincipals:
              - "*"
      to:
        - operation:
            methods: ["GET"]
            paths: ["/orders", "/orders/*"]
            ports: ["8080"]
```

When `orders-api` is targeted and the Istio L7 datapath applies properly:

- `source.principals` verifies the **workload peer is `frontend`**;
- `source.requestPrincipals` requires the **request holds an authenticated JWT identity**;
- `to.operation.methods/paths/ports` opens only **`GET /orders`** and matching subpaths on port `8080`.

Conditions **within the same rule** must all match per policy semantics. The two identity types come from two distinct trust domains, and both must hold.

**Never use the union of two separate ALLOW rules** to express an AND requirement:

```yaml
# WRONG example if intending "peer is frontend AND valid JWT".
rules:
  - from:
      - source:
          principals:
            - "cluster.local/ns/commerce/sa/frontend"
  - from:
      - source:
          requestPrincipals:
            - "*"
```

Two `rules` items are evaluated as **OR across alternatives**, allowing a request matching **either** condition. To require both, place them **inside the same `source` object** as in the valid example.

### 6.4. `AuthorizationPolicy` ALLOW does not replace all control layers

If a broader `AuthorizationPolicy` `ALLOW` also selects the same workload, permitted requests expand under combined semantics. **Review all effective policies**, not just the manifest you just wrote.

Istio also supports actions like `DENY`, `CUSTOM`, and `AUDIT` with version/extension-specific evaluation semantics; `DENY` rules take precedence over `ALLOW`. **Do not equate them to standard Kubernetes NetworkPolicy rules.**

Points to remember:

- A mis-scoped `DENY` policy can break health checks.
- L4 traffic lacks HTTP methods/paths, so placing L7 conditions on the wrong datapath may not behave as expected.
- When writing `DENY` on absent HTTP attributes, some matchers can **match more broadly** than intended. Read version docs and test.
- `CUSTOM` introduces external authorization dependencies/latency/failure modes, requiring a policy when the verifier is unavailable.
- The app must still enforce business-level RBAC/ABAC and object authorization.

### 6.5. User authorization vs. service authorization

A valid request:

```text
service: cluster.local/ns/commerce/sa/frontend
user:    user-123
HTTP:    GET /orders/123
```

The mesh can decide:

```text
Frontend service principal permitted to call GET /orders/*
AND JWT user principal exists and is valid
→ Forward to application
```

The application then decides:

```text
owner(order-123) == user-123 ?
tenant(order-123) == tenant(token) ?
role(token) sufficient to read data ?
→ Business ALLOW or DENY
```

**Never let a user read every order simply because they hold a valid JWT.** When authorizing by IdP-issued claims, verify provenance, issuer, audience, claims semantics, and role/tenant changes over time.

## 7. Sample Policy Bundle for `orders-api` in a Sidecar Mesh

Illustrative target:

```text
Namespace: commerce
Destination workload: app=orders-api
Frontend Pod/service account: frontend
Application workload port: TCP/8080

Peer authentication:
  STRICT mTLS

Request authentication:
  JWT from trusted issuer, aud=orders-api

Authorization:
  Only frontend workload, valid JWT, GET /orders or /orders/*
  Other requests denied unless another ALLOW policy exists.
```

### 7.1. Full three-layer manifest

```yaml
# 1. Require mTLS for orders-api inbound traffic.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: orders-peer-strict
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  mtls:
    mode: STRICT
---
# 2. Validate JWT when an HTTP request presents a token.
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: orders-jwt
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  jwtRules:
    - issuer: "https://issuer.example.test"
      jwksUri: "https://issuer.example.test/.well-known/jwks.json"
      audiences: ["orders-api"]
      fromHeaders:
        - name: Authorization
          prefix: "Bearer "
---
# 3. Require BOTH authenticated workload peer and JWT subject.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-restrict-reads
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/frontend"
            requestPrincipals:
              - "*"
      to:
        - operation:
            methods: ["GET"]
            paths: ["/orders", "/orders/*"]
            ports: ["8080"]
```

These manifests are **not enough to run a complete lab system**:

- They do not create the Namespace/Deployment/Service/ServiceAccount, gateway, or real issuer/JWKS.
- They do not configure Kubernetes NetworkPolicy, cloud firewalls, or mesh enrollment.
- They do not define health/metrics endpoints, token exchange, or DB authentication.
- They do not set up certificate issuance and rotation processes.
- They do not fully decide per-order/tenant authorization.
- They may not suit ambient datapaths without converting policies to `targetRefs`/waypoint/gateway per version.

### 7.2. Policy bundle decision flowchart

```mermaid
flowchart TD
    A["Request to orders-api:8080"] --> B{"Inbound mTLS valid and mesh peer?"}
    B -- No --> X["Connection rejected"]
    B -- Yes --> C{"JWT present and valid?"}
    C -- Bad token --> Y["Authentication reject"]
    C -- Missing JWT --> Z["Authorization deny"]
    C -- Valid JWT --> D{"Peer = frontend SA?"}
    D -- No --> Z
    D -- Yes --> E{"GET /orders or /orders/*?"}
    E -- No --> Z
    E -- Yes --> F["Forward request to orders-api"]
    F --> G{"App business permission OK?"}
    G -- No --> H["Application denies"]
    G -- Yes --> I["Authorized response"]
```

**Diagram limitation:** requests with invalid JWTs may be rejected at L7 before authorization rules run; step order is drawn for clarity. A request may also be denied by **other applicable policies**, routing/NetworkPolicy, or TLS verification—not solely these three manifests.

### 7.3. Test case table

| Peer mTLS | JWT | HTTP operation | Expected result with the three illustrative policies |
|---|---|---|---|
| Valid Frontend SA | Valid, `aud=orders-api` | `GET /orders` | **ALLOW** to app; app may still DENY on business rules |
| Valid Frontend SA | Missing | `GET /orders` | **DENY** by authorization |
| Valid Frontend SA | Expired | `GET /orders` | **REJECT** JWT authentication |
| Valid Frontend SA | Signed by untrusted issuer | `GET /orders` | **REJECT** JWT authentication |
| Valid Frontend SA | Wrong audience | `GET /orders` | **REJECT** JWT authentication |
| Other workload SA | Valid JWT | `GET /orders` | **DENY** due to wrong peer |
| Valid Frontend SA | Valid JWT | `POST /orders` | **DENY** due to disallowed method |
| Valid Frontend SA | Valid JWT | `GET /admin` | **DENY** due to disallowed path |
| Plaintext/legacy client | Valid JWT | `GET /orders` | **REJECT** mTLS when STRICT active |
| Valid Frontend SA | Valid JWT | TCP to another port | **Not allowed** by L7 illustrative policy, yet verify datapath |

These results assume **only the illustrative policies apply** and proxies received full config. If broader `ALLOW` `AuthorizationPolicies` or alternate gateways exist, outcomes can differ; run negative tests.

### 7.4. Avoiding accidentally locking out health endpoints

The bundle allows only `GET /orders*` from `frontend` with a JWT. If kubelet/ingress health checkers call `GET /ready` without a JWT, they may fail policy like regular app requests, or probes may be handled by probe rewriting.

Clearly determine:

- Do probes hit **Pod IP, app port, sidecar status port, or gateway**?
- Does kubelet/monitoring/mesh use probe rewrite or host networking?
- Do health checkers carry mTLS/JWT and identities like app clients?
- Should a separate health listener/port be used and restricted by **node/host/cloud controls**?
- How do we stop public clients from spoofing a health exception path?

Never write a `GET /ready` allow rule for **all peers on all ports** just to silence health check failures. Scope exceptions to the exact probe path and run negative tests.

## 8. JWT Security: Issuer, JWKS, Audience, Expiration, and Replay

JWTs serve as access tokens in many systems, yet **JWT is a token format**, not a guarantee that any token qualifies as an **access token for this API**. Request authentication must align with the identity provider and application contract.

### 8.1. Four groups of conditions to verify

| Group | Checks | If skipped |
|---|---|---|
| **Signature/algorithm** | Valid signature, allowed algorithm, exact public key/`kid` | Claim forgery or algorithm confusion |
| **Issuing source** | `iss` matches trusted issuer, JWKS fetched from managed source | Accepting tokens from unauthorized tenants/issuers |
| **Intended target** | `aud` matches target API, token type/scope per design | Tokens meant for another app replayed here |
| **Time/status** | `exp`, `nbf`, clock skew, revocation/rotation strategy | Accepting expired or unreflected revoked tokens |

When checking extra claims like `azp`, `client_id`, tenant ID, or token type, rely on the **issuer's real semantics**; do not assume all IdPs share identical claims.

### 8.2. JWT header and JWKS rotation

Illustrative logical header:

```json
{
  "alg": "RS256",
  "kid": "key-2026-11",
  "typ": "JWT"
}
```

This is **illustrative JSON**, not a trustworthy header by itself. `kid` selects a public key **within an already-trusted JWKS**; it never lets the client dictate which server to fetch keys from.

When the IdP rotates signing keys:

1. Publish the new key in JWKS sufficiently ahead of schedule.
2. Ensure proxies/control plane fetch or refresh JWKS on cycle.
3. Begin signing new tokens with the new key.
4. Keep the old key active long enough for valid existing tokens to expire per policy.
5. Remove the old key after migration/revocation completes.
6. Monitor signature failures, JWKS fetch errors, and unexpected key IDs.

If JWKS becomes unreachable or the control plane fails to sync keys, requests carrying valid tokens may fail depending on proxy cache/retry/failure semantics. Never fix this by **disabling JWT verification** or dropping issuer validation.

### 8.3. JWT `exp` does not equal instant revocation

A self-contained bearer JWT remains valid until `exp` even if an account was just locked, unless the verifier checks additional revocation/state. To shrink the window:

- Use short-lived access tokens, keeping refresh tokens protected at the IdP.
- Perform sensitive operations with session/revocation checks where appropriate.
- Rotate/revoke signing keys in emergencies per threat model and blast radius.
- Bind tokens to audience, scope, tenant, and client identity when supported by standards.
- Never issue "forever" tokens just for convenience between services.

**A valid JWT signature does not mean an account has not been revoked in real time.** The mesh checks only the claims/policies it is configured to inspect.

### 8.4. Bearer tokens can be replayed

Anyone holding a valid bearer token can try reusing it within its permissions and lifetime. Peer mTLS on internal hops lowers workload spoofing risks under tight proxy policies, yet **does not turn a bearer JWT into a proof-of-possession token**.

Mitigate risk via:

- TLS on every path carrying tokens.
- Never logging `Authorization` headers, cookies, or token query params.
- Tight token audience/scope and short lifetimes.
- Rate limits, anomaly detection, and idempotency on sensitive operations.
- Considering sender-constrained tokens/DPoP or mTLS-bound tokens where truly supported, with verification at the proper layer.
- Securing token issuers and client/browser token storage.

### 8.5. Request principal and claims are not all authorization info

In Istio, the request principal is typically built from authenticated issuer/subject. Certain JWT claims can be matched via version-dependent policy attributes like `request.auth.claims[...]`.

However:

- `sub=user-123` may not suffice to separate tenants.
- Claim `scope=orders:read` does not verify ownership of `order-123`.
- User roles can change after a JWT is issued.
- Never pull JWT `sub` from a client-supplied header instead of verifier-extracted data.

**Applications should retain checks on specific resources**, especially for multi-tenant data or ownership logic.

## 9. Dividing Authentication Responsibilities Between API Gateway and Mesh

An architecture may have an **edge gateway** and **internal sidecars/waypoints**. The question is not merely "where is the JWT checked?" but **"can the backend be reached via another path bypassing that checkpoint?"**

### 9.1. Three patterns

| Pattern | Strength | What must be protected |
|---|---|---|
| JWT at ingress gateway | Centralizes authN for public API entry | Backends cannot bypass gateway; identity propagation needs trust boundaries |
| JWT at each service/L7 sidecar | Services self-protect even against internal callers | JWKS/policy rollout, latency, proxy coverage, workload selectors |
| JWT at gateway **and** backend checks | Defense in depth; curtails bypasses | Audience/token forwarding/exchange, avoiding inconsistencies and token leaks |

No single pattern fits every app. Public read-only APIs differ from multi-tenant financial systems. In practice, **application business authorization** is usually required in all patterns.

### 9.2. Risks of trusting `X-User-*` headers

Suppose after validating a JWT, the gateway sends:

```http
X-Authenticated-User: user-123
X-Authenticated-Tenant: tenant-a
```

If the backend **trusts any request carrying these headers** without ensuring only the trusted gateway can call it and headers from untrusted sources are stripped/overwritten, attackers can spoof identity.

A stronger design:

1. Gateway strips client-supplied identity headers and sets/overwrites them from verified results.
2. Backend accepts calls only from gateways/workloads verified via mTLS identity and `AuthorizationPolicy` allowlists.
3. If identity must cross multiple hops, use **signed identity context or token exchange** under a verified contract.
4. Application enforces its own authorization without skipping business ACLs.
5. Detect direct backend access, NodePorts, or alternate ingress bypasses.

### 9.3. Token forwarding between microservices

When `frontend` calls `orders-api` on behalf of a user, two common patterns exist:

- **Token propagation:** forwarding the user token to the backend if `aud` and scope match, with leak prevention policies.
- **Token exchange / on-behalf-of:** `frontend` obtains a fresh token scoped specifically to `orders-api`, embedding actor/delegation per IdP standards/features.

Never assume a token issued for `frontend` is valid for calling `orders-api`: that may be an **audience mismatch** requiring proper delegation design, **not** disabling audience validation.

### 9.4. Ingress mTLS and internal mTLS are different connections

```text
External user -- HTTPS/TLS --> Ingress gateway
Ingress gateway -- mTLS --> Frontend proxy
Frontend proxy -- mTLS --> Orders proxy
```

Internet users may lack SPIFFE workload certificates. That does not conflict with requiring mTLS on internal hops. At Orders, peer identity may be the **`frontend` service account**, while request identity is the user JWT. Never try mapping user `sub` to a gateway service account.

### 9.5. Gateway-to-gateway mTLS does not prove app authN ran

If gateway A forwards an mTLS request to gateway B, it proves only **the two gateways authenticated each other**. The user JWT might have been stripped, expired, or scoped to the wrong audience for B. Validate request identity where full L7 context exists, and enforce authorization at the backend.

## 10. Sidecar, Ambient, and Gateway: Where Does Policy Take Effect?

Service meshes offer multiple datapath modes. Syntactically valid YAML placed at a **point lacking L7 processing** will not deliver expected protection.

### 10.1. Sidecar mode

```mermaid
flowchart LR
    subgraph A["Frontend Pod"]
        AF["Application"] --> AP["Sidecar proxy"]
    end
    subgraph B["Orders Pod"]
        BP["Sidecar proxy"] --> BF["Application"]
    end
    AP <-->|"mTLS + L7 if configured"| BP
```

In this model:

- `PeerAuthentication` executes via effective inbound config at the destination proxy.
- `RequestAuthentication` and `AuthorizationPolicy` use the L7 proxy when traffic is properly handled HTTP/gRPC.
- App ↔ local sidecar typically lacks a separate end-to-end mTLS channel.
- If a Pod is uninjected or traffic bypasses the sidecar, sidecar-only policies **do not apply on that path**.

Verify sidecar injection status, port exclusions, protocol detection, listener configs, and network capture paths before assuming all requests traverse Envoy.

### 10.2. Ambient mesh: ztunnel and waypoint

Logical model:

```mermaid
flowchart LR
    A["Frontend Pod"] --> ZA["Source ztunnel"]
    ZA <-->|"Mesh L4 mTLS / HBONE"| ZB["Destination ztunnel"]
    ZB --> W["Waypoint proxy if enrolled"]
    W --> B["Orders Application"]
```

This is a **role diagram**, not the exact sequence for every routing topology or waypoint placement.

- **ztunnel** provides L4/identity-aware tunneling per ambient capabilities.
- **Waypoints** handle HTTP/gRPC/L7 policies when bound to services/workloads and traversed by traffic.
- `RequestAuthentication` validating JWTs requires a properly configured **L7 enforcement point** (waypoint/gateway).
- Sidecar `selector`-based policies may not share identical semantics with ambient `targetRefs` to Services/Gateways; support varies across Istio releases.
- `PeerAuthentication` and policy modes in ambient have distinct constraints; do not rely on sidecar-style `DISABLE` port exceptions.

Enabling ambient/ztunnel enrollment alone and claiming "JWT required on every `orders-api` request" creates a **false sense of security** if no waypoint/gateway performs L7 authentication and matches the destination.

### 10.3. Conceptual example attaching `RequestAuthentication` to an L7 waypoint

In Istio versions supporting `targetRefs`, a policy may bind to a Service in ambient mode:

```yaml
# Apply only when Istio version and waypoint enrollment support these semantics.
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: orders-jwt-at-waypoint-example
  namespace: commerce
spec:
  targetRefs:
    - group: ""
      kind: Service
      name: orders-api
  jwtRules:
    - issuer: "https://issuer.example.test"
      jwksUri: "https://issuer.example.test/.well-known/jwks.json"
      audiences: ["orders-api"]
```

**Never combine `selector` and `targetRefs` arbitrarily.** Nor is this manifest sufficient by itself to prove the waypoint is in use; verify:

1. Istio control and data plane versions support `targetRefs` for this policy kind.
2. Service `orders-api` exists and is bound to the proper waypoint.
3. Which traffic to Service/Pod/alternate addresses actually traverses the waypoint?
4. Is there a matching `AuthorizationPolicy` mandating the token?
5. In mixed-version control planes, does `istio.io/rev` need to pin the policy to a supporting revision?
6. Are there waypoint bypass paths via direct Pod IPs, host networking, or service-specific routes?

Never copy sidecar examples into ambient and assume **request authN is enforced** just because Kubernetes accepted the YAML.

### 10.4. Ingress/Egress gateway

Gateways are often ideal for checking public JWTs and TLS. Yet different Gateway resources/Ingress controllers carry different semantics; policies must target the right gateway workload or Gateway target per version, route, and listener.

Verify:

- Public client → gateway TLS endpoint: certs, hostnames, protocols.
- Gateway JWT authentication and audience; invalid/missing token behavior.
- Gateway → backend mesh mTLS identity and backend `AuthorizationPolicy`.
- Alternate origins, bypasses via NodePort/LoadBalancer/internal service-to-service paths.
- Health checks, CORS/preflight behavior, and WebSockets/gRPC.

### 10.5. Mesh trust domain and cross-cluster

Across two clusters using different trust domains, the peer identity of identically named services can differ. Allowing cross-cluster traffic solely by `namespace=commerce` or label `app=frontend` can be overbroad.

Review federation/`trustDomainAliases`, CA roots, multi-cluster routing, gateway identities, service account namespace scope, and post-gateway source principals. Ensure JWT issuers/audiences are not mixed across **tenants**, **environments**, and **clusters**.

## 11. Combining With Kubernetes NetworkPolicy and Cloud Firewalls

`PeerAuthentication` and `RequestAuthentication` operate within **mesh traffic interception**. Kubernetes NetworkPolicy and cloud firewalls handle **network-layer reachability** ahead of or alongside them.

```mermaid
flowchart LR
    C["Client workload"] --> N["NetworkPolicy / CNI"]
    N --> T["mTLS PeerAuthentication"]
    T --> J["JWT RequestAuthentication"]
    J --> P["AuthorizationPolicy"]
    P --> A["App authorization"]
    A --> D["Protected data"]
```

**This diagram illustrates the logical chain of responsibility**, not the strict execution order across every datapath.

### 11.1. Each layer answers a distinct question

| Layer | Decides | Does not decide |
|---|---|---|
| Namespace default-deny `NetworkPolicy` | Which Source/Pods can reach destination/port | TLS peer certs, user JWTs, object ownership |
| SG/NSG/host firewall | Routes/ports at node/VPC/VNet/network | User authorization or ServiceAccount tokens |
| `PeerAuthentication STRICT` | Accepts valid inbound mTLS connections | By default does not limit **which peer** may call each API |
| `RequestAuthentication` | Whether JWT is valid for issuer/audience | **Does not force** token presence |
| `AuthorizationPolicy` | Which identities/claims/operations are allowed | Does not necessarily know business data ownership |
| Application/DB auth | Business, row, resource, and tenant permissions | Does not replace network isolation and mTLS |

### 11.2. Example of a compromised source

If an attacker compromises `frontend`:

- NetworkPolicy can block `frontend` from calling the database directly.
- mTLS binds connections to the **valid `frontend` workload identity**—an attacker inside `frontend` still rides the granted channel.
- `AuthorizationPolicy` can limit `frontend` to `GET /orders*`.
- User JWT validation and business authorization can reject reads of other users' orders.
- Runtime security, IAM, app patches, and anomaly detection address privilege escalation inside `frontend`.

No single layer prevents data breaches alone; **coordination** limits blast radius.

## 12. Legacy Clients, Health Probes, and Non-Meshed Traffic Paths

Organizations often have mixed workloads: some Pods run Istio sidecars, others are older batch jobs, on-prem VMs over VPN, or apps health-checked by cloud LBs. Flipping strict too early triggers **mTLS handshake errors** and outages.

### 12.1. Inventory callers before `STRICT`

| Caller | Has mesh identity? | Connection path | What to verify |
|---|---|---|---|
| Frontend sidecar → Orders sidecar | Usually yes, if enrolled and certs valid | Mesh mTLS | Source principal and authorization |
| Uninjected CronJob/Pod | Potentially no | Plain TCP/HTTP or custom TLS | Will strict reject it? Safe onboarding path? |
| External VM/on-prem client | Not automatically | VPN/HTTPS/gateway | Gateway authentication, mTLS bridging/service identity |
| Kubernetes kubelet probe | Not an mTLS workload client by default | Node → app/status port | Probe rewrite, endpoint path, CNI/mesh exceptions |
| Ingress gateway | May hold mesh service identity | Gateway → backend | TLS/mTLS mode, destination routing, principal |
| Service mesh telemetry agent | Mode-dependent | Control plane/metrics path | Port identity and scope, do not open cluster-wide |
| Ambient Pod → sidecar Pod | Depends on enrollment/trust domain | L4 mesh tunneling/sidecar | Interoperability, encryption enforcement |

**Never treat sources inside the VPC or same Kubernetes cluster as trusted mTLS peers** without proper mesh certificate/identity issuance.

### 12.2. Blocked probes

When workloads enforce mTLS, kubelet liveness/readiness probes may not present mesh client certificates. Some Istio sidecar setups perform **probe rewriting** so kubelet calls an agent/status port and the agent executes the probe; behavior depends on injection, annotations, and deployment.

Safe workflow:

1. Identify `httpGet`/`tcpSocket`/`grpc` probes in Pod specs.
2. Check whether admission injection rewrote them and which **ports/paths** probes hit.
3. Inspect Pod events, probe response codes, and sidecar/ztunnel/waypoint logs.
4. Test canary rollouts before enabling namespace-wide strict.
5. Avoid exposing unauthenticated `/health/details` or plaintext admin ports to work around probes.

### 12.3. Routing legacy clients through a gateway

If a client cannot hold a mesh workload certificate:

```text
Legacy client -- HTTPS + explicit auth --> Internal gateway
Internal gateway -- mesh mTLS --> Orders API
```

This is generally cleaner than leaving `orders-api` in `PERMISSIVE` forever. The gateway should enforce:

- Legacy client authentication (appropriate mTLS/token/API identity).
- Route/method/tenant authorization.
- Trusted identity context propagation without spoofing `frontend`'s principal.
- Downstream mTLS and logging.
- Blocking direct client → backend access.

**Peer identity at Orders is now the gateway**, not the legacy client's own identity. If Orders needs the original actor/user, use signed token/identity propagation or a proper delegation model.

### 12.4. Outbound traffic is not automatically protected by inbound strict

`PeerAuthentication STRICT` on Orders requires inbound mTLS. It **does not automatically encrypt** Orders → external payment providers, databases, or arbitrary Internet targets. Those paths need dedicated TLS/client auth, matching `DestinationRule`/mesh outbound policies (if used), egress gateways, firewalls, and app credentials.

**Mesh mTLS is a hop-specific guarantee**, not a blanket claim that every byte across the entire system is encrypted and authenticated.

## 13. Phased Rollout: From Inventory to Strict mTLS and Mandatory JWT

Rollouts must balance **security** and **availability**, especially with unupgraded callers or inconsistent token audiences.

### 13.1. Phase 0 — Confirm identity and traffic map

Build a table:

```text
Source workload principal:
Destination workload/service:
Transport encryption & mesh enrollment:
User/client JWT issuer:
Expected JWT audience:
HTTP/gRPC methods, paths:
Business authorization at app:
Health/metrics dependencies:
Owner / SLO / rollback:
```

Without knowing **who calls in** and which identities are needed, never flip strict or mandatory JWT namespace-wide in one abrupt change.

### 13.2. Phase 1 — Enable mesh identity and measure live traffic

- Verify workload service accounts and Pod labels.
- Check sidecar/ambient enrollment, certificate issuance, and trust domains.
- Measure actual mTLS vs. plaintext ratios across services from live telemetry.
- Read existing namespace/root `PeerAuthentication` defaults, `DestinationRule`s/outbound TLS settings, and `AuthorizationPolicy` objects.
- Check ingress/egress gateways, probes, and cross-cluster paths.
- Capture baseline error rates, latency, TLS handshake errors, and user-facing SLIs.

**Goal:** discover which connections lack peer identity and why.

### 13.3. Phase 2 — Migrate with `PERMISSIVE` where appropriate

In matching **sidecar mode**, `PERMISSIVE` can be used on a workload/namespace while upgrading clients to mTLS. You must:

1. Track plaintext sources rather than treating them as "trusted because private."
2. Prioritize onboarding key service-to-service clients.
3. Give VM/legacy clients identity via gateways or supported agents.
4. Keep application authorization; never rely solely on permissive transport.
5. Set an expiration schedule for permissive mode.

In ambient mesh, do not copy sidecar migration options verbatim if the data plane lacks identical semantics.

### 13.4. Phase 3 — JWT validation and audience discipline

Before mandating JWTs:

- Issue tokens from a real issuer with exact per-backend `aud`.
- Define token propagation or token exchange across services.
- Ensure JWKS retrieval/rotation and certificate trust chains work.
- Verify `RequestAuthentication` is active on the right **L7 proxy**.
- Test valid, invalid, missing, wrong-audience, and expired JWTs.
- Document any endpoints allowed without tokens (if any) and protect them via peer/network/route rules.

**Never jump straight to mandatory JWT policies before all legitimate callers obtain valid tokens.** Internal cronjobs, health checks, or callbacks may break.

### 13.5. Phase 4 — Enable restrictive `AuthorizationPolicy`

Example:

```text
Only frontend service account
AND JWT authenticated request principal
AND GET /orders/*
on orders workload port 8080
```

Test thoroughly:

- Frontend + valid JWT = allow.
- Frontend + missing/expired/wrong-audience JWT = deny.
- Wrong service account + valid JWT = deny.
- Frontend + valid JWT + disallowed method/path = deny.
- External/plaintext caller = deny when strict is on.
- Approved health/metrics/monitoring paths continue working.

**Review all effective ALLOW policies** so an older rule does not silently widen access.

### 13.6. Phase 5 — Transition to `STRICT`

Only once every expected inbound flow supports mTLS, switch the target workload/namespace to `STRICT`. Monitor:

- Workload mTLS handshakes and certificate errors.
- Request JWT verification failures and authorization rejects.
- HTTP 4xx/5xx, gRPC statuses, p95/p99 latency.
- Probes/readiness, EndpointSlices, and egress/gateway connection health.
- CNI/NetworkPolicy denies and ingress errors.
- Percentage of endpoints/data-plane versions carrying the new policy.

One successful `kubectl apply` does not mean every proxy/node **has applied the same policy**.

### 13.7. Targeted rollback instead of stripping all protections

If issues appear after enabling strict:

- Distinguish **TLS handshake failures**, **JWT rejects**, and **authorization denies** before rolling back.
- Avoid switching an entire namespace to `DISABLE` or deleting all AuthorizationPolicies.
- Roll back only the **canary workload** or adjust the specific JWT audience/peer principal.
- Any plaintext exception must be bounded by **source/port/expiration**, with alternative authentication.
- Keep logging/tracing on to investigate; never mask `401`/`403` errors with infinite retries.

Rollback procedures must be tested **before** applying strict, with approval, owner, and SLO stop criteria.

### 13.8. Rollout decision flowchart

```mermaid
flowchart TD
    A["Inventory peers, issuers, audiences, ports"] --> B["Sidecar/ambient/gateway datapath verified"]
    B --> C["Trust domain and mTLS telemetry OK?"]
    C -- No --> D["Fix enrollment / CA / network"]
    C -- Yes --> E["JWT verified at intended L7 point?"]
    E -- No --> F["Fix issuer, audience, JWKS, waypoint"]
    E -- Yes --> G["AuthorizationPolicy canary + negative tests"]
    G --> H{"Correct ALLOW/DENY, SLO OK?"}
    H -- No --> I["Targeted policy correction / canary rollback"]
    H -- Yes --> J["PeerAuthentication STRICT canary"]
    J --> K{"Legacy/probes/health still OK?"}
    K -- No --> I
    K -- Yes --> L["Staged expansion + continuous monitoring"]
```

**Note:** this is a sample transition sequence, not a mandate to deploy JWT before mTLS in every organization. Order may vary by threat model, provided each milestone verifies **exact identity and access rights**.

## 14. Observability: Distinguishing TLS, JWT, and Authorization Rejections

When users report access failures, denials can arise from multiple layers. A dashboard counting only `403`s is insufficient since gateways, meshes, and apps can all reject.

### 14.1. Data sources

| Source | Useful info | Limitation |
|---|---|---|
| Istio/Envoy access logs | Response codes, response flags, upstream peer info, request paths | Must configure logging; not all fields enabled by default |
| Envoy metrics | TLS failures, authZ rejects, JWT errors per filter | Counter names vary across versions/filters |
| Istio control plane | Config pushes, cert/secret delivery, proxy sync | Does not replace live traffic tests |
| Kubernetes events | Sidecar readiness, injection, Pod restarts, probes | Does not reflect every packet |
| Application logs | Post-auth user identity, business `403`, object rules | Blind to requests blocked by mesh before the app |
| IdP/JWKS logs | Token issuance, key rotation, JWKS fetch outages | Does not map mTLS connections directly |
| CNI/network logs | Source/dest IP/port, route/NetworkPolicy verdict | Does not verify JWT signatures |
| Certificate/PKI telemetry | `NotAfter`, CA chain, issuance/renewal failures | Does not replace trust-domain testing |

### 14.2. Identity and access SLIs

| Metric | What to measure |
|---|---|
| `authenticated_mtls_connection_ratio` | Share of inbound connections with verified peer mTLS identity per data plane |
| `mtls_handshake_failure_rate` | TLS failures by target/namespace/trust domain |
| `jwt_validation_failure_rate` | Tokens failing signature/issuer/audience/expiry/JWKS availability |
| `authorization_deny_rate` | Transport-valid requests denied by policy |
| `policy_push_lag` | Delay for policy/control-plane sync to proxies |
| `certificate_expiry_time` | Remaining time before cert/CA expiration |
| `jwks_refresh_failure` | Failures fetching/refreshing signing keys |
| `user_facing_request_success` | Request success per SLO, not merely mesh signals |

Table names are **logical names**, not guaranteed verbatim in Prometheus/Envoy/Istio. Map them to real metrics, units, labels, sampling, and retention.

### 14.3. Sample log of a denied decision

```json
{
  "timestamp": "2026-11-28T08:30:00Z",
  "destination_service": "orders-api",
  "destination_namespace": "commerce",
  "workload_peer_principal": "cluster.local/ns/commerce/sa/frontend",
  "request_principal": "https://issuer.example.test/user-123",
  "method": "POST",
  "path": "/orders",
  "decision": "DENY",
  "reason": "OPERATION_NOT_ALLOWED",
  "policy_version": "orders-restrict-reads-v3",
  "request_id": "req-demo-001"
}
```

**This schema is illustrative**, not the default Istio access log. If a JWT has not been verified, never log its raw `sub` as a **verified request principal**. Not all Envoy filters or policies expose `policy_version`/`reason` identically.

### 14.4. Protecting log data

**Never log:** bearer JWTs, refresh tokens, session cookies, private keys, full `Authorization` headers, or unnecessary user PII.

Log only what is needed for investigation: timestamp, workload ID, issuer ID, verified request principal where available, outcome, source/destination, error class, and correlation ID. Apply RBAC, encryption, log retention, and audit exports.

### 14.5. Correlating across hops

```text
client request ID
  → ingress gateway access log
  → frontend trace/span
  → orders sidecar/waypoint authn/authz log
  → orders application audit
```

Do not claim a client-supplied `x-request-id` cannot be forged. Normalize/generate IDs at a trusted gateway and link them with policy-processed trace contexts.

## 15. Troubleshooting: Identifying Where the Decision Was Denied

Diagnostic goals separate:

- **Network failure:** cannot reach proxy/Pod/service.
- **TLS/mTLS failure:** connection cannot verify peer/trust.
- **JWT authentication failure:** invalid token or JWKS/issuer/audience mismatch.
- **Authorization failure:** peer/JWT authenticated yet unauthorized per policy.
- **Application failure:** API logic, object-level authorization, or dependencies.

### 15.1. Decision diagram

```mermaid
flowchart TD
    A["Client cannot call Orders API"] --> B{"DNS/route/Service/EndpointSlice OK?"}
    B -- No --> C["Fix Service/CNI/NetworkPolicy/LB path"]
    B -- Yes --> D{"TLS/mTLS handshake succeeds?"}
    D -- No --> E["PeerAuthentication, cert, CA, trust domain, enrollment"]
    D -- Yes --> F{"JWT present? valid issuer/aud/key/exp?"}
    F -- Invalid --> G["JWT authn failure, JWKS/clock/issuer/audience"]
    F -- Missing --> H{"AuthorizationPolicy requires requestPrincipal?"}
    H -- Yes --> I["Authorization deny per policy"]
    H -- No --> J["May allow if other policies match"]
    F -- Valid --> K{"Peer + request identity + method/path match?"}
    K -- No --> L["AuthorizationPolicy deny or wrong identity"]
    K -- Yes --> M{"App permits resource access?"}
    M -- No --> N["Application business deny"]
    M -- Yes --> O["Request successful; measure SLO/latency"]
```

**This workflow does not assert an absolute filter execution order**, rather helping locate which evidence to check at each layer.

### 15.2. Inspecting policy resources and Pod identities

In an authorized lab namespace:

```bash
# Read-only inspection, no cluster changes.
kubectl config current-context
kubectl get pods -n commerce --show-labels -o wide
kubectl get serviceaccounts -n commerce
kubectl get peerauthentications.security.istio.io -n commerce
kubectl get requestauthentications.security.istio.io -n commerce
kubectl get authorizationpolicies.security.istio.io -n commerce

# Inspect manifests of each policy.
kubectl get peerauthentication orders-peer-strict -n commerce -o yaml
kubectl get requestauthentication orders-jwt -n commerce -o yaml
kubectl get authorizationpolicy orders-restrict-reads -n commerce -o yaml
```

Verify policies sit in the **right namespace** and workloads have expected labels/service accounts. Also inspect the **mesh root namespace** and active parent/namespace policies per architecture, not just `kubectl get` inside one namespace.

### 15.3. Inspecting effective Istio configuration

Illustrative commands, depending on version/tools:

```bash
# Observe proxy synchronization.
istioctl proxy-status

# Inspect config pushed to a Pod.
istioctl proxy-config listener <orders-pod> -n commerce
istioctl proxy-config cluster <orders-pod> -n commerce

# Authorized use only; output may contain sensitive info
# about certificates/secrets and mesh connections.
istioctl proxy-config secret <orders-pod> -n commerce

# Static/descriptive policy & config checks.
istioctl analyze -n commerce
```

These commands **may not apply verbatim to ambient ztunnel/waypoint**; use the tools supported by your Istio/data-plane version and exact Pod/gateway target. `<orders-pod>` is a placeholder; do not run verbatim.

`proxy-status` showing `SYNCED` does not prove **policy logic is sound** or all traffic traverses the proxy. Confirm via positive/negative tests from live callers and L7 points.

### 15.4. Distinguishing HTTP statuses and network failures

| Observation | Likely cause | Next evidence |
|---|---|---|
| TCP timeout/connection refused | DNS/route, NetworkPolicy, listener, endpoint, CNI | EndpointSlice, network logs, listener port |
| TLS alert/handshake reset | CA/SAN/trust domain, wrong TLS mode, strict/permissive | Envoy TLS logs, peer certificate/config |
| HTTP `401` from proxy | Bad JWT, or missing token in certain authN configs | Response flags, JWT filter logs, issuer/aud/JWKS |
| HTTP `403` from proxy | `AuthorizationPolicy` mismatch, wrong peer principal | Effective policies, source & request principals |
| HTTP `403` from app | User/tenant/object permission denied | App request ID, business audit |
| HTTP `503` | No healthy upstream, upstream mTLS failure, proxy route, dependency | Envoy upstream metrics and backend health |
| Only one AZ/node fails | Proxy policy/CA sync, route, CNI, time skew | Compare data-plane config, DNS, clocks, and node logs |
| Missing JWT still returns `200` | `RequestAuthentication` does not require tokens, or another allow rule | `AuthorizationPolicy` ALLOW rules and proxy path |
| Valid JWT yet rejected | Audience mismatch, wrong source principal, method/path mismatch | Verified claims, peer identity, effective policies |
| HTTP succeeds yet data leaks | Weak app object authorization | Business audit, ABAC/IDOR review |

Never blame every `401` on `RequestAuthentication` or every `403` on Istio: **other gateways/apps can return the same codes**. Traces/logs must pinpoint which component generated the response.

### 15.5. Testing tokens without leaking bearer credentials

In a lab environment:

```bash
# Example from an authorized source against real lab hostname/cert.
curl --fail-with-body --max-time 8 \
  --cacert ./lab-trusted-ca.pem \
  -H "Authorization: Bearer ${LAB_ACCESS_TOKEN}" \
  https://api.example.test/orders
```

`LAB_ACCESS_TOKEN` must be a **test token** with no real privileges and never emitted to public logs/scripts. Passing bearer tokens in CLI arguments can expose them in process listings or shell debugging depending on environment. Use organization-approved secret handling; never `echo` tokens, paste them into tickets, or pass `-k`/`--insecure`.

A test from a public client through the gateway **does not prove** backend `PeerAuthentication` verified client mTLS directly: the backend likely sees only the **gateway as peer**. To test service-to-service mesh policy, invoke from the actual internal caller identity.

### 15.6. Identifying which principal actually arrives at the destination

Example `frontend → internal gateway → orders`:

```text
Expected by developer:
  orders sees peer = frontend

Actual at orders:
  orders sees peer = internal-gateway
```

This can be **correct** behavior if the gateway terminates/re-originates mTLS. In that case `principals: ["cluster.local/ns/commerce/sa/frontend"]` will **not match**.

Never "fix" it by allowing `*` across all mesh workloads. Instead:

- Identify the service identity of the final hop.
- Design gateway authorization/delegation and matching backend policy.
- Propagate user identity via properly scoped JWTs or signed contexts.
- Maintain app authorization, logs, and trust boundaries.

### 15.7. `RequestAuthentication` applied to the wrong endpoint

A policy with selector `app=orders-api` will not validate tokens at the ingress gateway if the gateway is not targeted. Conversely, a gateway policy does not guarantee direct internal calls to `orders-api` traverse the gateway.

When debugging:

1. Trace the entire route: client → gateway → service → backend.
2. Check policy namespace, labels, `targetRefs`, and waypoint/gateway enrollment.
3. Verify `RequestAuthentication` has an active filter at the real L7 proxy.
4. Test an **invalid token** to observe authentication rejection at the expected point.
5. Test a **missing token** alongside `AuthorizationPolicy` to verify mandatory enforcement.

If both invalid and missing tokens pass and return `200`, investigate **policy coverage or another broad allow rule**, rather than assuming the JWT plugin is "log-only."

## 16. Threat Modeling: What Flaws Result from Misplaced Authentication?

### 16.1. Assets and boundaries

| Asset to protect | Threat | Defense |
|---|---|---|
| Workload private key/certificate | Theft, impersonating peers in trust domain | Key isolation, short-lived certs, issuance controls |
| Mesh CA and trust roots | Issuing wrong identities or root compromise | CA hardening, rotation/federation policies |
| JWT signing keys/JWKS | Forged tokens or verifier outage | KMS/HSM, key rotation, issuer config, JWKS monitoring |
| Bearer access token | Theft/replay in logs, traces, browsers/sidecars | TLS, token hygiene, short TTL, audience/scope |
| `RequestAuthentication` config | Accepting wrong issuer/audience, missing target workloads | Policy review, negative tests |
| `AuthorizationPolicy` rules | Wildcard allow/OR bug, bypass | Least privilege, GitOps, rule linting |
| Gateway identity headers | Clients forge users via headers | Trusted header sanitization, signed propagation |
| Workload K8s service accounts | Misaligned with app rights, misassigned | RBAC/admission, SA ownership, cert issuance |
| Mesh waypoint/sidecar coverage | Paths skipping L7 filters | Datapath inventory, enrollment tests |
| Business data | IDOR/tenant breach inside allowed flows | App-side object authorization |

### 16.2. Scenario: `RequestAuthentication` exists without requiring JWT

```text
Orders proxy has RequestAuthentication
BUT no restrictive AuthorizationPolicy

Request GET /orders without Authorization header
   → No JWT to validate
   → May pass mesh request-authn stage
   → App receives request
```

If the application also skips authentication checks, data can leak. This is a **common misconfiguration** from assuming `RequestAuthentication` means "JWT required."

### 16.3. Scenario: JWT accepted for the wrong audience

```text
Token aud=reports-api
Orders validates only trusted issuer, does not constrain audience properly
   → Token intended for Reports may be accepted at Orders
```

Prevent via per-API audience validation and signed/token-exchange designs. Never rely solely on `iss` or `sub`.

### 16.4. Scenario: Permissive `PeerAuthentication` and spoofed source headers

```text
Legacy/plaintext client → Orders API
X-Forwarded-Client-Cert: frontend
X-Authenticated-User: admin
```

If Orders trusts client-supplied headers, a client lacking a workload cert can **impersonate callers**. Never use `X-Forwarded-Client-Cert`, `X-User`, or custom headers from untrusted networks for authentication without proxy sanitization and authenticated channels.

### 16.5. Scenario: Separate allow rules causing OR instead of AND

```text
Rule A allows frontend peer without JWT
Rule B allows any JWT-valid client
```

When both sit in an `ALLOW` policy, a request satisfying **A or B** can pass; it need not satisfy both `frontend` identity **and** JWT. Put conditions in the **same rule** and verify no other policy broadens access.

### 16.6. Scenario: Host-level/direct Pod path bypass

An attacker may try:

- Calling a Pod IP on a path not intercepted by sidecars/waypoints.
- Using `hostNetwork`/`NodePort` or an alternate load balancer.
- Reaching a debug listener excluded from interception.
- Calling a non-mesh-enabled service from a reachable source.

Defend with **mesh coverage verification**, Kubernetes NetworkPolicy, cloud firewalls, workload hardening, and application auth. `PeerAuthentication STRICT` at a proxy cannot block packets traveling a path **that proxy never handles**.

### 16.7. Scenario: Synchronized CA/JWKS rotation outage

If CA certificates expire, mTLS fails broadly. If JWKS signing keys rotate before proxies update, JWTs start getting rejected. This is both an **availability and security** incident.

Measures:

- Alerts well ahead of CA/JWKS rotation deadlines.
- Test rollovers with canary tokens/workloads.
- Monitor distinctions between authN rejects and network errors.
- Maintain rollback/key overlap/controlled revocation per policy.
- Never drop verification as a "temporary fix" without assessing consequences.

### 16.8. Scenario: Frontend authorized yet user is not

`frontend` holds a valid cert and forwards a valid user JWT; the backend forgets to verify order ownership and leaks another tenant's data. **Not an mTLS/JWT signature flaw**, rather a business authorization flaw (e.g., IDOR/BOLA).

Mesh layers shrink the sources/requests admitted, yet the app must still verify the user is allowed to view the **exact object**.

## 17. Twelve Common Incident Scenarios

### Scenario A — Missing JWT yet Orders still returns 200

**Symptom:** The team created `RequestAuthentication` with `issuer` and `jwksUri`, then called `GET /orders` with no JWT and still succeeded.

**Possible cause:** `RequestAuthentication` usually validates **presented JWTs**, without mandating token presence. Either no `AuthorizationPolicy` requires `requestPrincipals: ["*"]`, or another `ALLOW` policy leaves the path open.

**Remediation:** Review effective policies, add an `ALLOW` rule requiring request principal at the right L7 point and method/path. Test both tokenless and valid-token requests.

### Scenario B — Valid IdP JWT rejected

**Symptom:** A properly signed JWT triggers a proxy authentication error.

**Possible causes:** `iss` mismatch, wrong `aud`, `kid` missing from JWKS, expired token, clock skew, issuer key rotation, or token sent in an unconfigured location.

**Remediation:** Compare verified issuer, audience, `kid`, JWKS refresh, token lifetime, header format, and proxy logs. Never disable signature/audience checks to let requests pass.

### Scenario C — Frontend mTLS succeeds yet receives 403

**Symptom:** Traffic is encrypted and `frontend` has a valid cert, yet the Orders sidecar returns `403`.

**Possible causes:** missing JWT, mismatched JWT principal, disallowed `method`/`path`/`port`, or actual source principal is not `frontend`.

**Remediation:** Inspect both **verified** peer and request principals, effective AuthorizationPolicies, and HTTP operation. Distinguish mesh `403` from app `403`.

### Scenario D — Enabling `STRICT` breaks liveness probes

**Symptom:** Pods crash-loop after applying namespace strict `PeerAuthentication`.

**Possible causes:** probes rejected by mTLS handshake or probe rewrite/port misconfigured; or sidecar not ready / port exclusion issue.

**Remediation:** Check kubelet events, actual probe paths, sidecar status ports, injection, and logs; fix protected probe mechanisms. Never open plaintext public admin ports.

### Scenario E — Valid JWT fails after IdP key rotation

**Symptom:** New tokens consistently get `401` while older tokens still work on some proxies.

**Cause:** JWKS cache/push has not updated the signing key, `kid` differs, key publication happened too late, or JWKS fetch is unreachable.

**Remediation:** Check `kid`, JWKS content/cache/fetch errors, and propagation across proxies; roll back key switch cleanly or restore JWKS. Never publish private signing keys.

### Scenario F — API Gateway checks JWT yet internal backend is called directly

**Symptom:** Public requests without tokens are blocked, yet an internal Pod calling Orders directly without a JWT succeeds.

**Cause:** JWT enforced only at gateway; backend lacks mandatory policy or direct paths bypass gateway.

**Remediation:** Block direct paths via NetworkPolicy/mesh peer authorization or enforce request authN at backend L7; address token forwarding/exchange and app authorization.

### Scenario G — Policy intended as AND behaves as OR

**Symptom:** A non-frontend workload with a valid JWT calls Orders, or `frontend` without a JWT calls Orders.

**Cause:** Two separate `ALLOW` rules: one for `frontend` peer, one for any JWT principal.

**Remediation:** Place peer and request principals inside the **same `from.source`**, combine with method/path/port, and audit other policies.

### Scenario H — Ambient has ztunnel mTLS yet JWT policy does not block

**Symptom:** Mesh telemetry confirms L4 mTLS, yet tokenless requests still pass to Orders.

**Possible causes:** Service lacks an L7 waypoint, `RequestAuthentication` uses selectors unsupported on that datapath, or `targetRefs` does not match the real Service/Gateway.

**Remediation:** Verify Istio version, ambient enrollment, waypoint attachment, effective `targetRefs`, and L7 JWT filters. Never treat ztunnel mTLS as JWT authorization.

### Scenario I — Multi-cluster calls identically named service yet fails peer principal

**Symptom:** `frontend` in cluster B holds a valid cert yet is denied by Orders in cluster A.

**Possible causes:** differing trust domains, root CA/federation, principal naming, intermediate gateway mTLS identity, or service account differences.

**Remediation:** Verify peer SPIFFE ID/trust, gateway identity, and expected principal. Never replace rules with trust-domain wildcards without review.

### Scenario J — Server returns `403` for a valid user

**Symptom:** Same JWT and peer succeed on `GET /orders/123` yet receive `403` on `GET /orders/456`.

**Likely accurate explanation:** Application enforces **object-level authorization**. The second record belongs to another user/tenant; this is a correct security decision, not an mTLS bug.

**Remediation:** Check redacted app audits, business ACLs, and user context; never broaden mesh policies to bypass app permissions.

### Scenario K — Proxy sees peer as gateway rather than `frontend`

**Symptom:** Orders rejects `principals: ["cluster.local/ns/commerce/sa/frontend"]` even though `frontend` traffic passed through the gateway.

**Cause:** Gateway terminates/re-originates mTLS; peer identity on the final hop is the **gateway**.

**Remediation:** Update authorization/delegation model to match the hop; never spoof original peers via unauthenticated headers. Maintain user identity via valid tokens.

### Scenario L — Widespread handshake failures after mesh CA swap

**Symptom:** Services have healthy Pod IPs/routes, yet TLS resets spike across namespaces.

**Possible causes:** flawed trust root rotation, expired certs, untrusted issuer, incomplete config push, clock skew, or mixed-version incompatibility.

**Remediation:** Inspect cert chains/expiration, trust bundles, policy distribution, and rollout history; restore trust chains cleanly rather than disabling mTLS cluster-wide.

## 18. Lab: Verifying Both mTLS Peer and JWT Request Simultaneously

This lab verifies three conditions:

1. **Transport channel requires a valid peer identity** under `PeerAuthentication STRICT`.
2. **Requests must carry a valid JWT for the right audience** via `RequestAuthentication` + `AuthorizationPolicy`.
3. **Even with valid peer and JWT, unauthorized methods/paths/permissions are blocked**.

### 18.1. Environment and prerequisites

```text
Cluster: approved isolated Kubernetes lab
Mesh: Istio sidecar mode (a version verified to support sample APIs)
Namespace: commerce-lab

Source workload:
  name: frontend
  serviceAccountName: frontend
  sidecar injected

Destination workload:
  name: orders-api
  serviceAccountName: orders-api
  sidecar injected
  HTTP listener TCP/8080

IdP:
  issuer: lab HTTPS issuer
  JWKS endpoint: TLS verified
  audience: orders-api

Other test callers:
  unauthorized workload service account
  approved gateway with explicitly mapped identity (optional)
```

For ambient mode, **do not apply sidecar labs verbatim** without configuring waypoints/`targetRefs` and routing through L7; build a separate ambient lab after checking version support.

### 18.2. Components to prepare

Practitioners need:

- Namespaces/service accounts/Deployments/Services with defined mock labels.
- Permissions to **read and apply policies in the lab**, never in production.
- A test IdP issuing signed JWTs for the right issuer/audience, with at least two keys or token variants to test rotation.
- **Short-lived test tokens containing no real data**, stored securely.
- Tools to read Pods, proxy status, CNI/Envoy telemetry, and request logs.
- An HTTP test app distinguishing `/orders`, `/orders/123`, `/admin`, and `/ready`.
- Baseline metrics, test windows, and rollback policies.

**Important:** this document **does not supply private signing keys or real tokens**. Never forge JWTs by editing raw JSON payloads or attempting to sign with public keys.

### 18.3. Lab policy bundle

Example targeting `app=orders-api`, namespace `commerce-lab`, and service account `frontend`. Replace `issuer.example.test` with your real lab issuer/JWKS and ensure valid TLS certificates:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: orders-strict
  namespace: commerce-lab
spec:
  selector:
    matchLabels:
      app: orders-api
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: orders-jwt
  namespace: commerce-lab
spec:
  selector:
    matchLabels:
      app: orders-api
  jwtRules:
    - issuer: "https://issuer.example.test"
      jwksUri: "https://issuer.example.test/.well-known/jwks.json"
      audiences: ["orders-api"]
---
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-allow-frontend-read
  namespace: commerce-lab
spec:
  selector:
    matchLabels:
      app: orders-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce-lab/sa/frontend"
            requestPrincipals:
              - "*"
      to:
        - operation:
            methods: ["GET"]
            paths: ["/orders", "/orders/*"]
            ports: ["8080"]
```

**Assumptions to verify before running:**

- Mesh trust domain is `cluster.local`, unaltered/unaliased.
- JWT rules extract `Authorization: Bearer ...` by default per your Istio version; set `fromHeaders` explicitly as in Section 5 if preferred.
- Workload `orders-api` receives traffic via a mesh L7 proxy.
- The frontend Pod actually runs under Kubernetes ServiceAccount `frontend`.
- No broader `ALLOW` or root policies alter the outcome.
- Kubelet probes/metrics are handled separately without disabling authentication.

### 18.4. Running tests from the exact workload identity

Authorized test requests must originate **inside a mesh-enrolled `frontend` Pod** (or a source holding the same legitimately issued identity), not an arbitrary debug Pod mimicking `frontend`'s label.

Lab example from an application container with an HTTP client:

```bash
# Illustrative command; Pod name, hostname, and token must be real in your lab.
# Token is injected via lab-specific secret handling.
kubectl exec -n commerce-lab <frontend-pod> -- \
  sh -c 'curl --max-time 5 --fail-with-body \
    -H "Authorization: Bearer ${LAB_ACCESS_TOKEN}" \
    http://orders-api.commerce-lab.svc.cluster.local:8080/orders'
```

`LAB_ACCESS_TOKEN` must be securely provisioned **inside the test process environment**, never placed in user-visible logs or repositories. If the variable is unset in the container, the command sends an empty token and fails to represent a valid JWT test. Prepare **token injection** clearly before inferring conclusions from HTTP statuses.

**The app → sidecar hop may be plaintext HTTP**, while sidecar → destination sidecar uses mTLS. Do not interpret the app-side HTTP URL as proof that the mesh connection is unencrypted.

### 18.5. 20-case testing matrix

| Code | Conditions | Expected |
|---|---|---|
| **PA-01** | Frontend mTLS + valid JWT, `GET /orders` | **ALLOW** to application |
| **PA-02** | Frontend mTLS + no JWT | **DENY** due to required request principal |
| **PA-03** | Frontend mTLS + expired token | **REJECT** JWT |
| **PA-04** | Frontend mTLS + invalid signature | **REJECT** JWT |
| **PA-05** | Frontend mTLS + untrusted issuer | **REJECT** JWT |
| **PA-06** | Frontend mTLS + wrong audience | **REJECT** JWT |
| **PA-07** | Other workload mTLS + valid JWT | **DENY** source principal |
| **PA-08** | Frontend mTLS + valid JWT + `POST /orders` | **DENY** method |
| **PA-09** | Frontend mTLS + valid JWT + `GET /admin` | **DENY** path |
| **PA-10** | Plaintext client + valid JWT → strict Orders | **REJECT** peer TLS |
| **PA-11** | Frontend valid peer + JWT, yet `aud=frontend` | **REJECT** when Orders requires `aud=orders-api` |
| **PA-12** | Frontend valid peer + wrong tenant token, app checks rights | App **DENYs** resource/tenant |
| **PA-13** | Healthy JWKS rotated per schedule | Tokens signed by new key continue verifying |
| **PA-14** | JWKS endpoint unavailable in controlled lab | Observe verifier cache/failure behavior; **never assume fail-open** |
| **PA-15** | Another workload without valid cert/identity | **REJECT** or fail mTLS establishment |
| **PA-16** | Liveness/readiness probes after strict enabled | Run on approved path without restart storms |
| **PA-17** | Calling backend via unauthorized alternate/direct path | Blocked by mesh/network/app controls |
| **PA-18** | Broad `ALLOW` rule added in monitored lab | Regression tests detect **widened access** |
| **PA-19** | Sidecar proxy has not synced new policy in lab | Report INCONCLUSIVE/FAIL, do not treat API apply as done |
| **PA-20** | Separate ambient waypoint/L7 lab if supported | JWT validation/authZ enforced at waypoint; ztunnel L4 not mistaken for L7 |

**PA-14 and PA-18–PA-20** impact authentication/control planes; execute only in approved test environments with rollbacks and zero real user traffic. If preconditions are missing, record **NOT RUN** instead of breaking production JWKS or meshes.

### 18.6. Evidence per test

```text
Test ID: PA-07 — Wrong workload with valid JWT must be denied
Environment: isolated commerce-lab
Source:
  Kubernetes ServiceAccount: unexpected-client
  Verified mesh peer principal:
    cluster.local/ns/commerce-lab/sa/unexpected-client
Destination:
  orders-api, workload port TCP/8080
Request:
  GET /orders, valid JWT aud=orders-api

Expected:
  Transport mTLS valid
  JWT valid
  AuthorizationPolicy DENY (peer principal mismatch)

Evidence:
  [ ] Pod UID + service account + mesh identity
  [ ] Effective PeerAuthentication & RequestAuthentication
  [ ] Effective AuthorizationPolicy and policy version
  [ ] Proxy access log response/flag
  [ ] No application handler invocation

Result: PASS / FAIL / INCONCLUSIVE
Owner: ...
Rollback/Cleanup: only lab resources
```

**Without confirming both mTLS and JWT are valid**, a rejection does not prove `AuthorizationPolicy` constrained the caller. For example, a wrong-audience token may be rejected before peer rules run. Always pair with a **positive control** hitting the same endpoint/issuer with the valid peer.

### 18.7. Avoiding creating new vulnerabilities in the lab

- Never put real users, real tokens, or company private signing keys in docs/public labs.
- Never open public NodePorts or LoadBalancers just for internal testing unnecessarily.
- Never disable cert verification or create hardcoded admin secrets.
- Never write full JWTs into shell history, CI logs, or snapshots.
- Never modify production trust roots/JWKS.
- Clean up exception policies, test credentials, and debug endpoints when finished.

## 19. Incident Response Runbook When Mesh AuthN/AuthZ Causes an Outage

### 19.1. Triage before fixing

If requests begin failing after a policy change:

1. **Confirm scope:** one workload, namespace, gateway, cluster, or all clusters?
2. **Measure real experience:** 5xx/4xx, request success, latency, gRPC statuses, and synthetic checks.
3. **Check recent change timestamps:** `PeerAuthentication`, `RequestAuthentication`, `AuthorizationPolicy`, CA/JWKS rotation, sidecar/waypoint/ingress rollouts.
4. **Separate layers:** network route, mTLS handshake, JWT verifier, authZ policy, and app.
5. **Inspect actual identities:** final-hop workload peer principal, verified JWT issuer/audience/subject.
6. **Inspect all active policies:** namespace/root, selectors, `targetRefs`, and other ALLOW/DENY policies.
7. **Check control-plane/data-plane sync:** did proxies/waypoints receive the policy config?
8. **Compare against baseline and canary:** which release first failed and what changed?
9. **Choose minimal remediation:** fix audience/issuer/labels, restore JWKS availability, or roll back canary policy.
10. **Verify after fix:** both ALLOW and DENY tests, user SLOs, telemetry/health.

### 19.2. Reactions to avoid

**Never by default:**

- Flip an entire namespace from `STRICT` to `DISABLE` because one legacy client failed.
- Strip JWT signature/audience verification to let tokens through.
- Create an allow-all `AuthorizationPolicy` or `principals: ["*"]` without evaluation.
- Trust client-sent `X-Authenticated-User` as real identity.
- Disable access logs/traces or discard cert/JWKS incident evidence.
- Restart the whole cluster for one bad `targetRefs`/selector.
- Paste real tokens into tickets to debug `401`s.
- Replace TLS verification with IP allowlists.

Any emergency exception needs **scope, TTL, owner, approval, monitoring, rollback, and post-verification**, never becoming a permanent backdoor.

### 19.3. Incident A — Widespread mTLS loss after CA rotation

```text
Symptoms:
  TLS handshakes fail across workloads.
  DNS/network routes remain healthy.
  Envoy reports trust/certificate issues.

Actions:
  1. Identify affected trust domain / CA rollout.
  2. Compare certificates, root trust bundles and policy versions.
  3. Restore supported trust overlap / rollback per PKI plan.
  4. Re-test peer identities and strict negative tests.
  5. Review certificate issuance, revocation and monitoring.
```

Never expose private keys or sensitive trust roots to unauthorized places.

### 19.4. Incident B — Token valid at IdP yet rejected by mesh

1. Ensure the token is not logged/leaked; inspect claim metadata only via authorized tools.
2. Compare `iss`/`aud`/`exp`/`kid` against `RequestAuthentication`.
3. Verify JWKS endpoint trust/reachability/cache and key rotation timeline.
4. Check request token location/header format at the L7 proxy.
5. Confirm `AuthorizationPolicy` also matches the identity/operation post-authN.
6. Run valid and invalid lab tokens to confirm boundaries.

**An HTTP `403` after a valid JWT may be right authorization**; never widen token scopes if the app is blocking unauthorized users.

### 19.5. Incident C — Backend receives tokenless requests after opening a new route

1. Check if the new route bypasses the gateway/waypoint.
2. Verify `RequestAuthentication`/`AuthorizationPolicy` at the **actual backend endpoint**.
3. Check if any `ALLOW` rules permit access without `requestPrincipal`.
4. Close bypass paths via CNI/network/mesh policies or require backend auth.
5. Inspect all alternate hosts, ports, NodePorts/public LBs, and IPv4/IPv6 paths.
6. Review logs to check whether unauthorized data access occurred.

### 19.6. Incident D — Suspected compromised workload identity/token

If a frontend Pod/service account or user JWT is leaked:

1. **Contain:** restrict workload networking and IAM while preserving IR/telemetry paths.
2. **Identify:** Pod UID, service account, certificate ID, JWT issuer/audience/subject, and data accesses.
3. **Revoke:** appropriate credentials/tokens/sessions, and reissue workload identity if needed.
4. **Inspect:** effective mesh ALLOW policies, mTLS peers, app business logs, and object-level accesses.
5. **Remediate:** patch root vulnerability, remove unneeded token forwarding/logging, and redeploy from trusted images.
6. **Verify:** unauthorized peers/JWTs denied while valid business flows work.
7. **Review:** least-privilege policies, cert/token TTLs, alerts, and postmortem.

**`PeerAuthentication STRICT` does not revoke a stolen JWT, and JWT rotation does not revoke a compromised workload certificate.** Address each identity domain independently.

### 19.7. Incident report template

```text
Incident:
Start time / first bad request:
Scope: namespace / workloads / gateway / clusters
User impact (SLI/SLO):
Recent policy / CA / JWKS / rollout changes:
Observed peer principal:
Observed request principal / issuer / audience (redacted):
Actual enforcement point: sidecar / waypoint / gateway / app
Root cause: network / mTLS / JWT / authz / business auth
Containment / rollback:
Positive tests:
Negative tests:
Outstanding exceptions and expiration:
Owner / peer review / prevention:
```

## 20. Review Questions and Guided Answers

### Question 1. How does peer authentication differ from request authentication?

**Hint:** Peer authentication verifies the identity of the other end of a connection (usually workload cert via mTLS); request authentication verifies the user/client/token identity attached to each HTTP/gRPC request.

### Question 2. Can every valid mTLS connection call every API in the mesh?

**Hint:** No. mTLS authenticates peers and secures transport. Authorization by service principal, method/path, request identity, and business rules is still required.

### Question 3. What does Istio `PeerAuthentication STRICT` solve?

**Hint:** Requires inbound mesh mTLS on the target workload/applied scope. It does not validate user JWTs or grant business permissions.

### Question 4. What is `PERMISSIVE` used for and what risk does it carry?

**Hint:** Migration while legacy/plaintext callers remain. Risk is non-mTLS traffic may still be accepted on supported paths without an authenticated peer principal.

### Question 5. Should `DISABLE` be used on a health port across all workloads?

**Hint:** Not by default. Check probe rewrite/status ports, source restrictions, risks, and sidecar/ambient differences; exceptions must stay narrow and non-public.

### Question 6. Does `RequestAuthentication` require all requests to carry a JWT?

**Hint:** No. Tokenless requests can pass the authN stage; `AuthorizationPolicy` requiring a request principal or app auth is needed.

### Question 7. Are a bad-signature token and a missing token the same case?

**Hint:** No. A present yet invalid token is typically rejected by the JWT verifier; a missing token passes `RequestAuthentication` and is denied by `AuthorizationPolicy` if mandated.

### Question 8. Why is `audiences: ["orders-api"]` needed?

**Hint:** To prevent tokens issued for another API from being accepted at Orders, even if issuer and signature are valid.

### Question 9. Do `iss` and `sub` mean the same thing?

**Hint:** `iss` is the issuer, `sub` is the issuer-asserted subject. Subject must be interpreted within issuer/tenant scope and only after signature/issuer validation.

### Question 10. Does `jwksUri` serve private keys or public keys?

**Hint:** JWKS provides public keys for verifiers per trust policy; private signing keys must stay secret at the IdP/KMS.

### Question 11. If two JWTs are sent in multiple headers/queries simultaneously, is the result always deterministic?

**Hint:** Do not assume so. Istio has caveats for multiple tokens; standardize on one token source, issuer, and audience.

### Question 12. Why can two separate `AuthorizationPolicy` ALLOW rules not express "peer A AND valid JWT"?

**Hint:** Rules combine with OR. Put peer `principals` and `requestPrincipals` inside the same rule's conditions, and ensure no other ALLOW policy widens access.

### Question 13. Is peer principal `cluster.local/ns/commerce/sa/frontend` a user JWT subject?

**Hint:** No. It is a mesh workload identity by namespace/service account/trust domain, distinct from JWT `iss`/`sub`.

### Question 14. When Frontend calls Orders via an internal gateway, does Orders necessarily see frontend's peer identity?

**Hint:** No. If the gateway terminates/re-originates mTLS, the final-hop peer may be the gateway.

### Question 15. Why can a user with a valid JWT still not view another user's order?

**Hint:** JWT authN does not grant object-level authorization. The app must verify owner/tenant/role.

### Question 16. Does sidecar mTLS mean app-to-app TLS encrypts end-to-end?

**Hint:** Not necessarily. App ↔ local sidecar may be plaintext; sidecar ↔ sidecar uses mTLS.

### Question 17. In ambient mesh, is ztunnel alone enough to validate JWTs?

**Hint:** No. ztunnel focuses on L4; an enrolled L7 waypoint/gateway with properly enforced JWT policies is needed.

### Question 18. Does `RequestAuthentication` at the gateway ensure direct Pod calls verify JWTs?

**Hint:** No, if direct paths bypass the gateway. Backend enforcement or network policies blocking bypass are needed.

### Question 19. If a JWT is valid yet the mesh returns `403`, where should you look?

**Hint:** Effective AuthorizationPolicies, source principal, request principal, method/path/port, namespace/waypoint scope; the `403` may also come from the app.

### Question 20. How can JWT key rotation cause an outage?

**Hint:** JWKS cache/push lacks the new key or JWKS is unreachable, causing valid tokens to fail; key overlap and canaries are needed.

### Question 21. Can an attacker replay a request sent over mTLS with a JWT?

**Hint:** Bearer tokens can still be copied/replayed if leaked; mTLS transport does not make a JWT proof-of-possession. TTL, audience, token handling, and sender-constrained mechanisms (where supported) are needed.

### Question 22. Why does an HTTP 401/403 not automatically pinpoint Istio as the source?

**Hint:** Gateways, JWT filters, `AuthorizationPolicy`, or the application can all return those codes. Use request IDs, access logs, and response flags to locate the source.

### Question 23. If liveness probes break right after enabling `STRICT`, must mTLS be removed?

**Hint:** No. Inspect kubelet probe paths, sidecar probe rewrites, status ports, and data planes; configure only genuinely needed, bounded exceptions.

### Question 24. Why not use label `app=frontend` as a cryptographic identity?

**Hint:** Labels are metadata modifiable under RBAC; mesh peer identity requires cert/service account binding and issuance policies.

### Question 25. What conditions are required to conclude an mTLS/JWT policy rollout succeeded?

**Hint:** Evidence of real enforcement plus multiple positive/negative tests: right peer+token allowed, wrong peer or missing/bad JWT denied, disallowed operations denied, and health/SLOs met.

## 21. Secure Peer/Request Authentication Checklist

### 21.1. Scope and PKI

- [ ] Target workloads/namespaces/gateways/Services and sidecar vs. ambient modes are clearly identified.
- [ ] Diagram covers client → ingress → workload → downstream, marking **every TLS termination and identity verification point**.
- [ ] Mesh trust domain, SPIFFE identities, CA roots, signing/issuance permissions, and certificate rotation are verified.
- [ ] Service accounts have owners, and Kubernetes RBAC/admission restricts workload creation and service account changes.
- [ ] Pod IPs/labels/Service DNS are never treated as authenticated peer identities.
- [ ] Alerts exist for certificate/JWKS expiration/rotation, CA errors, and proxy config sync lag.
- [ ] Multi-cluster identity/`trustDomainAliases`/federation are reviewed rather than trusting wildcard clusters.

### 21.2. PeerAuthentication

- [ ] `PeerAuthentication` matches exact namespace, selector, and workload ports per effective policy.
- [ ] `STRICT` is enabled after measuring real clients with canary/rollback; never unexpectedly breaks legacy/probes.
- [ ] If `PERMISSIVE` remains, owner, plaintext sources, migration deadline, and alternative auth are documented.
- [ ] `DISABLE`/port exceptions are used only within sidecar-supported scopes, approved, and never expose public/admin ports.
- [ ] Sidecar `DISABLE`/port-level exceptions are never copied into ambient when unsupported.
- [ ] TLS trust chains, peer certificate SAN/identity, and cert rotation are verified via telemetry and negative tests.
- [ ] Outbound external TLS/egress is not mistakenly assumed protected solely due to inbound strict.

### 21.3. RequestAuthentication and JWT

- [ ] JWT verifier operates at the **actual L7 enforcement point**; selector/`targetRefs`/waypoint/gateway match version.
- [ ] `issuer` matches `iss` exactly; JWKS comes from a trusted source with controlled public key rotation.
- [ ] `audiences` restricts tokens to the right API rather than trusting signature/issuer alone.
- [ ] `exp`/`nbf`, clock skew, algorithm allowlist, and token type/claims semantics are validated per policy.
- [ ] Valid, expired, invalid-signature, untrusted-issuer, wrong-audience, and missing JWTs are each tested.
- [ ] Raw JWTs are never passed in URL queries without justification/risk review, and never logged.
- [ ] Token forwarding/exchange preserves proper audiences and delegation without spoofing user headers.
- [ ] Bearer replay/revocation/credential compromise are mitigated via TTL, scope, monitoring, and runbooks.
- [ ] Everyone understands `RequestAuthentication` **does not require token presence on its own**.

### 21.4. AuthorizationPolicy and Application

- [ ] `AuthorizationPolicy` requires `requestPrincipals` on endpoints needing JWTs.
- [ ] When both workload mTLS and JWT are required, `source.principals` and `requestPrincipals` sit inside the **same rule/condition**.
- [ ] No other broad ALLOW rule/policy undermines restrictions.
- [ ] Policies match right methods/paths/ports and never place L7 matches on L4-only points.
- [ ] Source principal is verified for the **final hop**, especially behind gateways.
- [ ] Health/metrics exceptions are tightly scoped by source/port/path rather than opening all traffic.
- [ ] Application enforces object/tenant/role authorization even when peer and JWT are valid.
- [ ] Direct Pod IPs, NodePorts, `hostNetwork`, alternate gateways, IPv6, and non-mesh bypass paths are evaluated.

### 21.5. Rollout, Observability, and Incidents

- [ ] Legacy/mesh callers, current TLS modes, and token audiences are mapped before deployment.
- [ ] Canaries and negative test matrices exist; never rely solely on `200` from one frontend.
- [ ] Monitoring distinguishes TLS handshakes, JWT validation, `AuthorizationPolicy` denies, and app business denies.
- [ ] CNI NetworkPolicy/cloud firewalls shrink reachability outside protected mesh paths.
- [ ] JWKS fetches, cert expiry, mTLS handshakes, 401/403/503s, latency/SLOs, and probes/readiness are monitored.
- [ ] Policy/label/ServiceAccount mutations, policy versions, and change actors are audited.
- [ ] Logs/PCAPs never expose bearer tokens, private keys, JWKS secrets, or PII.
- [ ] Incident runbooks cover CA outages, JWKS rotation, missing-JWT bypasses, wrong peer principals, and token compromise.
- [ ] Rollbacks are scoped to failing workloads/policies; emergency exceptions have owners, scope, TTL, and verification.
- [ ] Post-change tests verify both **ALLOW** and **DENY**, exact source principals, and real L7 routes.

**Remember:** **Peer authentication** answers "which workload initiated this connection?" using mTLS identity; **request authentication** answers "which token identity does this request carry and is it valid?"; **authorization** answers "who is allowed to do what?". In Istio, `PeerAuthentication STRICT`, `RequestAuthentication`, and `AuthorizationPolicy` must be configured with **matching scopes and exact enforcement points**, then verified using both legitimate *and* unauthorized test cases. A secure design does not merely mention TLS and JWT in config—it blocks missing JWTs, wrong peers, wrong audiences, wrong methods/paths, and bypass paths while preserving health probes, SLOs, and business permissions.
