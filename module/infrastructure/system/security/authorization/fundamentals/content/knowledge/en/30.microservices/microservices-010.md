# Service mesh authorization — Authorization between microservices at the service mesh layer

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions evaluate **principal, action, resource, and context**; identity authentication does not mean authorization. RBAC/ABAC models and object-level, tenant-level permissions must still be enforced at the server even when the application has an infrastructure security layer.

The **Service mesh authorization** lesson, belonging to the **Microservices** chapter, helps learners:

1. Distinguish service mesh **control plane, data plane, workload identity, mTLS, proxy PEP, and authorization policies**.
2. Explain why **mTLS authenticates peer services yet does not automatically grant all communication or business permissions**.
3. Design **default-deny, least-privilege** policies by source/destination, namespace, port, method, path, and environment; understand the difference between **L4 and L7**.
4. Recognize limitations of **sidecar/ambient meshes, gateways, JWTs, and external authorization**, especially with streaming and bypass paths.
5. Combine mesh policies with **business PEP/PDP** to verify users, actions, real resources, tenants, and delegated contexts.
6. Practice illustrative policy-as-code, TypeScript/SQL, auditing, testing, rollout/revocation, and scenarios with solutions.

## 1. What is service mesh authorization?

An e-commerce application may flow through:

~~~text
User An
  -> API Gateway
  -> order-service
        -> inventory-service
        -> payment-service
        -> event-broker
~~~

**Service mesh authorization** is the capability to evaluate and enforce **which workload/service principal is allowed to connect to or invoke which service/operation** at the service mesh data plane, typically executed by proxies or mesh data-plane components.

Example:

~~~text
principal = spiffe://prod.example/ns/commerce/sa/orders
action    = HTTP POST
resource  = inventory-service:8080/internal/reservations
context   = production, mTLS peer identity verified

decision  = PERMIT
~~~

Yet the same service calling:

~~~text
principal = spiffe://prod.example/ns/commerce/sa/orders
action    = HTTP POST
resource  = payments-service:8080/internal/payments/release

decision  = DENY
~~~

**A valid workload does not mean permission to call every method.** Service identity and service permissions are two distinct questions.

### 1.1. What a mesh can and cannot protect

| Question | Can the mesh handle it? | Limitations |
| --- | --- | --- |
| Who is the source workload? | Yes, when verifying peer identity | Requires a trust chain and workload binding |
| May workload A call workload B? | Yes | Valid per source–destination policy |
| May orders `POST /reservations`? | Yes, if enforcing L7 | L4 cannot inspect HTTP paths |
| Does a JWT have the right issuer/audience? | Possible via auth integration | A valid JWT does not automatically grant business permissions |
| May User An edit `invoice-81`? | Does not know inherently | Backend needs object metadata and grants |
| May `order-service` refund on An's behalf? | Not with route allow alone | Requires action/user/tenant, SoD, and workflow |
| Does a response contain a forbidden field? | Does not know inherently | Backend must return the right field projection |
| May a broker topic allow DLQ consumption? | Insufficient on its own | Requires separate broker ACLs and message authorization |
| Are direct paths to Pods blocked? | Depends on coverage | Audit all actual traffic paths |
| Who may modify mesh policies? | Control plane governance | Kubernetes/IAM/GitOps approvals |

**The mesh protects service call boundaries; the application PEP must still protect data and business operations.**

### 1.2. One service serving multiple tenants

Suppose `order-service` handles both tenants **north** and **south**. User An in `north` is allowed to read **order-81**, yet cannot view **order-S99** in `south`.

The mesh sees principal **svc:orders:prod** and may allow it to connect to the database service. The mesh **does not inherently know which order An is viewing** when permission data lives in a database or business PDP. Allowing the route is only **one necessary condition**, not proof of permission on the actual object.

## 2. Control plane, data plane, and PEP

~~~mermaid
flowchart TD
    C["Mesh control plane / policy distribution"] -.-> P1["Proxy for order-service"]
    C -.-> P2["Proxy for inventory-service"]
    C -.-> P3["Proxy for payments-service"]
    O["Order application"] --> P1
    P1 -->|"mTLS"| P2
    P2 --> I["Inventory application"]
    P1 -->|"mTLS"| P3
    P3 --> F["Payments application"]
    I -.-> D["Business PDP / resource store"]
    F -.-> D
~~~

- **Control plane:** manages/distributes trust, identity metadata, policies, and traffic configuration.
- **Data plane:** proxies/waypoints or node datapaths handling real traffic and enforcing supported policies.
- **Application:** business logic, loading resources/tenants and applying object/action permissions.

| Role | Mesh and microservices |
| --- | --- |
| **PEP** | Inbound proxy/waypoint/gateway blocking/allowing requests |
| **PDP** | Policy engine inside the proxy or external authorization service |
| **PIP** | Verified peers, workload registry, namespaces, token claims, metadata |
| **PAP** | Policy declarations, reviews, approvals, versioning/rollout |
| **Application PEP/PDP** | Checks user, delegated authority, object, tenant, ABAC, deny rules |
| **Audit** | Records distinct decisions, enforcement, and outcomes |

A system does not need each component to be a separate microservice; it must be clear **which checkpoint actually blocks protected operations**.

### 2.1. Policies exist yet may not be enforced

If traffic can travel:

~~~text
Caller -> direct Pod IP / alternate port -> application
~~~

bypassing the required proxy/waypoint, mesh policies do not protect that request.

Verify:

- Are workloads/namespaces genuinely enrolled in the mesh?
- Do all HTTP, gRPC, debug, metrics, admin, TCP, and WebSocket ports traverse the intended PEP?
- Do direct Pod IPs, NodePorts, `hostNetwork`, sidecar exclusions, or direct ingresses create bypass paths?
- Can an un-enrolled workload reach the backend?
- Are other clusters or legacy clients subject to different policies?
- Did the PEP receive the right policy revision, rather than lingering on a stale snapshot past SLA?

**Enabling a mesh does not automatically mean every path to business services is authorized.**

## 3. Workload identity and mTLS

mTLS can authenticate peer workloads and encrypt transport. A service identity can be expressed using SPIFFE:

~~~text
spiffe://prod.example/ns/commerce/sa/orders
spiffe://prod.example/ns/inventory/sa/inventory
spiffe://prod.example/ns/finance/sa/payments
~~~

An identity is meaningful only when derived from a **verified certificate/SVID or authentication evidence**, never because a request carries a self-declared header containing a SPIFFE string.

### 3.1. Three verification layers

~~~text
1. Peer authentication:
   Is this genuinely the orders workload?

2. Mesh authorization:
   Is orders allowed to call inventory POST /reservations?

3. Business authorization:
   May this action run on product-81 in north
   for user An and a valid order?
~~~

**mTLS success ≠ authorization PERMIT.** Sharing a CA or trust domain does not mean every service holds the same role.

### 3.2. Strict mTLS does not replace allowlists

A deployment can reject plaintext connections using strict mTLS mode. However, a peer holding a valid certificate from the same trust domain can still attempt to call methods not meant for it.

~~~text
Peer identity valid
  + Destination available
  != Allowed to perform payment.release
~~~

Grant **action/service-specific permissions**, never relying solely on TLS, private subnets, service DNS, or namespace names.

### 3.3. Trust domains, rotation, and workload attestation

Check:

1. Trust anchors, chains, identity fields, certificate validity, and key usage.
2. Issuers/trust bundles and cross-cluster trust-domain federation.
3. Which workloads/service accounts are permitted to receive which identities.
4. Certificate and secret rotation, revocation/expiry, and policy propagation.
5. Whether production/staging environments can ever confuse trust.
6. Who has permissions to deploy a pod using a privileged ServiceAccount.
7. How already-open connections are handled when policies/credentials are revoked.

**If anyone can deploy a workload assuming `payment-service`'s identity, mTLS cannot preserve separation between services.** Control-plane access and workload attestation are also part of the authorization surface.

## 4. Distinguishing L4 and L7 policies

### 4.1. L4 — Permitting connections

An L4 policy might state:

~~~text
source principal: svc:orders:prod
destination: inventory-service
port: 8080
protocol: TCP
decision: PERMIT
~~~

L4 cannot inspect HTTP methods/paths, gRPC RPC methods, payloads, or object IDs. It blocks connections to wrong targets/ports, **yet cannot distinguish `GET /stock` from `POST /admin/adjust` on the same port**.

### 4.2. L7 — Permitting requests

When a proxy genuinely parses HTTP/gRPC, policies can use:

- Peer workload identity, namespace, or service account.
- Destination workload/port.
- HTTP method, path/authority, and normalized routes.
- Verified tokens and certain claims per configuration.
- Other conditions supplied by the gateway/PDP.

~~~text
ALLOW from orders to inventory-service
  POST /internal/reservations

DENY from orders to payments-service
  POST /internal/payments/release
~~~

**Allowing a path does not automatically grant permissions on objects inside the path/body.** The backend must still verify real resources and tenants.

### 4.3. When L7 does not apply as expected

| Protocol/path | What to watch out for |
| --- | --- |
| Custom TCP | Mesh may only enforce at L4 |
| End-to-end TLS not decrypted by proxy | Proxy cannot inspect URI/method |
| gRPC streaming | Permission to open a stream differs from per-message permissions |
| WebSocket | Allowing the upgrade does not automatically allow every subsequent frame |
| HTTP path rewrites/canonicalization | Proxy and backend may interpret URIs differently |
| Database protocols | Connection rights do not grant every SQL query |
| Broker message traffic | Mesh connection policy does not replace topic/consumer-group ACLs |

**L4 protects connections; L7 protects requests; application PEPs protect business actions.**

### 4.4. Long-lived streams and revocation

If a stream opens while policy is PERMIT and the policy is later revoked, proxies may not reauthorize every message depending on protocol and implementation. Never promise instant revocation for subsequent bytes if the system only checks at connection establishment. For sensitive operations, backends need per-message authorization or stream-termination/reconnection mechanisms per the consistency contract.

## 5. Sidecar and ambient architectures: where are PEPs checked?

A mesh is not a single fixed architecture. Implementations may use **sidecar proxies beside applications**, per-node proxies, intermediate waypoints, or gateways at service boundaries.

### 5.1. Sidecar mode

A common pattern:

~~~text
orders container -> local sidecar proxy
     -> encrypted connection
     -> inventory sidecar proxy -> inventory container
~~~

**Advantages of the model:** proxies can observe inbound/outbound traffic per configuration and enforce L4/L7 rules. Yet the boundary depends on interception, listeners, port exclusions, network setup, and workload privileges.

Verify:

- Is the sidecar injected and ready before the application accepts traffic?
- Can a pod without a sidecar call services requiring mTLS?
- Does the application listen on a port excluded from interception?
- Can privileged pods, `hostNetwork`, or custom routing bypass the proxy?
- Is L4/L7 enforcement attached at **the target inbound sidecar** or only the source outbound proxy?
- If the source outbound proxy is bypassed, does the destination inbound sidecar still block?

**Relying solely on outbound policies at the source is easily bypassed** if the source is compromised, rerouted, or calls another destination. Authorization at **destination ingress** is usually critical for protecting targets.

### 5.2. Ambient mode: ztunnel and waypoints

In the **Istio ambient** model (one concrete implementation), two concepts must be distinguished:

- **ztunnel** provides zero-trust networking at **L4** for enrolled ambient workloads.
- **waypoint proxies** add **L7** processing for traffic/resources configured to use a waypoint.

~~~mermaid
flowchart LR
    A["orders workload"] --> Z1["ztunnel L4"]
    Z1 --> Z2["ztunnel L4"]
    Z2 --> W["Waypoint L7 where configured"]
    W --> B["inventory workload"]
~~~

The diagram is a conceptual model and does not depict every hop or routing option. Remember:

**An HTTP method/path policy requires corresponding L7 enforcement. If traffic passes only through L4 ztunnel, never assume `GET`/`POST` methods and URI paths are controlled.**

Verify that workloads/services genuinely route through the waypoint, namespace/service attachments, and how policies bind to targets. Never copy an L7 sidecar config and assume it has the exact same effect in ambient mode.

### 5.3. Handling heterogeneous traffic directions

| Direction | Authorization concern |
| --- | --- |
| Ingress from outside cluster | Gateway authenticates callers and restricts routes; backend still checks business logic |
| East-west between workloads | Peer identity + source→destination authorization |
| Egress to external services | Check destination/allowlists; never treat DNS names as security proof |
| Cross-cluster / multi-network | Trust domains, identity federation, and policies on both ends |
| Service → database | L4/network policy plus DB roles/RLS and business logic |
| Service → broker | L4 mesh policy plus broker topic ACLs, groups, and event provenance |
| External auth service | Requires dedicated identity, rate limits, timeouts, and failure modes |

### 5.4. Assumptions to verify with tests

A team says: "We have AuthorizationPolicies, so no one can call unauthorized APIs." Ask back:

1. Does the policy target the right **namespace/workload or Gateway/waypoint**?
2. Is the source principal authenticated via mTLS?
3. Does actual traffic traverse the right PEP?
4. Does the policy enforce L4 or L7?
5. Does another allow policy emit PERMIT for the same request?
6. Do admin/debug ports bypass it?
7. Are gRPC/HTTP/stream routes parsed identically?
8. Do failures when an external PDP is unavailable fail closed?
9. How is direct traffic from non-mesh workloads handled?
10. Does the backend API check user/object/tenant permissions?

## 6. Designing least-privilege mesh policies

Suppose:

~~~text
namespace commerce:
  orders workload (SA orders)
  gateway workload (SA api-gateway)

namespace inventory:
  inventory workload (SA inventory)

namespace finance:
  payments workload (SA payments)
~~~

Requirements:

- **orders** may call **inventory** for the specific `reserve` action.
- **gateway** may only call public APIs of orders, not database/admin endpoints.
- **orders** must not call **payments.release**.
- **analytics** must not directly call **finance admin API**.
- **security audit service** may view audit metadata, with no rights to transfer money.
- Staging workloads must not be allowed to call production.
- Policies must not trust source namespaces from raw headers.

### 6.1. Separating source, destination, action, and context

~~~text
Policy P:
  source = verified SPIFFE orders identity
  destination = inventory workload
  operation = POST /internal/reservations
  context = production, right port/protocol
  effect = ALLOW
~~~

Do not merely use:

~~~text
Allow all sources in commerce namespace
to all workloads in inventory namespace
for all ports and operations.
~~~

when only `orders` needs reserve access. Namespace-wide grants may feel convenient administratively, yet expand the blast radius whenever a new workload deploys into that namespace.

### 6.2. Default deny and handling allow rules

Recommended pattern:

1. Identify resources/workloads to protect.
2. Establish **default deny** across the right scope.
3. Grant individual allow rules for callers/actions genuinely required.
4. Separate approved exceptions with expirations and audits.
5. Test valid requests and all DENY paths.
6. Inspect effective policies after merges, rollouts, restarts, label changes, and mesh upgrades.

**Never treat a single isolated rule as the whole effective authorization.** Multiple policies can target the same workload and combine according to product semantics.

### 6.3. Policy combination and mandatory deny

In systems like Istio, there are **ALLOW, DENY, CUSTOM** policy actions with implementation-defined precedence/combining semantics. Multiple rules can contribute to the final decision.

Application principles to uphold:

~~~text
An intended DENY must not be bypassed by another broad ALLOW.
No applicable valid grant must not become success.
If attributes required for authorization are unknown,
protected action must not execute.
~~~

Never assume every policy engine uses deny-overrides, first-match, or permit-overrides. Understand the exact semantics of the mesh in use, including selectors, `targetRefs`, namespaces, and root scopes.

### 6.4. Method/path matching caveats

An allowed path is reliable only if proxy and application agree on the exact request:

- Path normalization, double slashes, encoded slashes, and dot-segments.
- Prefix matching vs. exact path matching.
- HTTP methods/`HEAD`, letter case, route rewrites, and gRPC paths.
- Host/authority, port, and path when traversing gateways.
- Request methods after HTTP→gRPC or HTTP→TCP translation.
- WebSockets and streaming messages post-connection.

**Test actual paths with raw HTTP requests**, never inferring security from the UI hiding a button.

### 6.5. Health, readiness, metrics, and administration

A default-deny rollout can break health checks, readiness probes, or telemetry. The safe fix is to **allow specific probe and monitoring principals**, never opening wildcards on all ports.

Likewise, debug/admin endpoints should use dedicated listeners/ports/identities or stay unexposed to production networks. Avoid lumping **`/health`** and **`/admin/delete`** into a single broad public access policy.

## 7. Illustrative Istio AuthorizationPolicy

This is a configuration example **following the Istio Kubernetes resource family** to illustrate policy scoping and review. Cross-check against your **Istio version, workload selection, sidecar/ambient mode, Gateway API `targetRefs`, and current security policies** before deploying. Examples target **sidecar inbound workloads**; do not assume identical enforcement across all ambient topologies.

### 7.1. Selecting target workloads and default deny

Namespace **inventory** has workloads labeled **app: inventory**:

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: inventory-default-deny
  namespace: inventory
spec:
  selector:
    matchLabels:
      app: inventory
  action: ALLOW
  # Empty rules: allows no requests to the
  # selected workload per AuthorizationPolicy semantics.
~~~

**An ALLOW policy with no rules** in Istio means no calls are allowed by this policy. However, consider **all other applicable ALLOW/CUSTOM/DENY policies**, never interpreting this policy alone as an absolute negation overriding every other allow.

### 7.2. Allowing orders to call exact method/path

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: inventory-allow-orders-reserve
  namespace: inventory
spec:
  selector:
    matchLabels:
      app: inventory
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/orders"
      to:
        - operation:
            ports:
              - "8080"
            methods:
              - "POST"
            paths:
              - "/internal/reservations"
~~~

This illustrates **mesh PERMIT strictly for the specified caller identity and route**. The principal string and **cluster.local** trust domain are common examples, yet deployments may use other trust domains or federation policies. Verify real principal names from trusted identity sources.

**Points to note:**

- The workload must genuinely carry **app: inventory** and traffic must pass through the PEP.
- The principal must be authenticated via mTLS, not raw headers.
- Exact path/method is only route-level access control. The backend must still evaluate tenant, stock object, user context, quantity, and business policies.
- Another broad **ALLOW** targeting the same workload may open requests outside this rule.
- Connections to **other ports** must be classified and tested separately.
- Sidecar and ambient **differ** in L7 enforcement capabilities; never apply path policies without an L7 PEP in place.

### 7.3. Explicit deny on a sensitive action

Example **method/path DENY** policy on the `payments` workload:

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-deny-orders-release
  namespace: finance
spec:
  selector:
    matchLabels:
      app: payments
  action: DENY
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/orders"
      to:
        - operation:
            ports:
              - "8080"
            methods:
              - "POST"
            paths:
              - "/internal/payments/release"
~~~

When the **DENY** rule matches, the proxy must block per semantics. Yet if a gRPC payload performs the same business operation on a different path, or a legacy endpoint version remains open, this policy does not protect that path automatically.

### 7.4. Limitations that cannot be ignored

- In Istio, **DENY rules** with L7 attributes applied to **TCP** traffic may behave differently when HTTP attributes are absent, potentially blocking more broadly than intended if rules lack clarity. Restrict **ports** and test the actual protocol.
- Never use unverified **`request.headers["x-service-name"]`** in place of `source.principal`.
- Never use unreviewed wildcard principals/namespaces when the security goal is service-specific.
- Never grant admin policies just because an administrator has app-deployment permissions.
- Test after policy rollouts because **label/selector changes** can silently detach rules.
- In ambient mode, verify effective **waypoint policy attachment** and ztunnel enforcement instead of copying sidecar policies and assuming paths are blocked.

## 8. JWT/user authentication layer in the mesh

A mesh can verify JWTs at gateways/proxies when request authentication is configured properly, yet distinguish:

~~~text
JWT is structurally and cryptographically valid
  != JWT authorizes this service operation
  != user can access document-81 in north
~~~

A valid JWT may belong to another API audience, a non-policy issuer, or a subject lacking object permissions.

### 8.1. RequestAuthentication and AuthorizationPolicy are not the same

In the Istio ecosystem, **RequestAuthentication** specifies how JWTs are verified (issuer, JWKS, and related context), whereas **AuthorizationPolicy** evaluates permissions based on source/request principals/claims and operations when those attributes are used.

Crucial detail: configuring JWT authentication **does not automatically require every request to carry a token** unless an accompanying authorization/challenge rule requires it. Test **missing tokens**, **invalid tokens**, **valid tokens lacking scopes**, **anonymous access**, and actual authentication enforcement.

### 8.2. Both identities must still remain distinct

For APIs acting on behalf of users:

~~~text
peer service = spiffe://prod.example/ns/commerce/sa/orders
end-user     = user:an
action       = inventory.reserve
resource     = product-81
tenant       = north
~~~

The mesh can authenticate the caller peer and, if configured, a user token. The application must verify **service permission and user/delegation permission on the real resource**. Never take caller-sent **`X-User-Id`** as an authenticated user.

### 8.3. Propagating tokens across multiple hops

Avoid forwarding a raw bearer token meant for **api-gateway** to **payment-service** if audience/scope do not match. Use token exchange or delegated tokens with:

- Valid issuer, audience, expiry/nbf, token type, and signature.
- Proven calling service binding and actor identity.
- Narrow scope/action and tenant/object scope.
- Revocation, freshness, and replay controls.
- Auditing without logging raw tokens.

**Mesh peer identity and business actor identity must stay separate yet linked by an explicit trust contract.**

## 9. External authorization: when the mesh queries an external PDP

Some service meshes/proxies can integrate **external authorization** such as Envoy `ext_authz`, policy gateways, or dedicated PDP/OPA services.

~~~mermaid
sequenceDiagram
    participant C as Caller orders workload
    participant M as Destination mesh PEP
    participant A as External authorization service
    participant S as Inventory application
    participant D as Business PDP / DB
    C->>M: POST /internal/reservations
    M->>M: Verify mTLS peer and request properties
    M->>A: Authz check (trusted caller/action/route)
    A-->>M: ALLOW or DENY or error
    alt Allowed by mesh policy
        M->>S: Forward authorized request
        S->>D: Check delegated user, tenant and stock
        D-->>S: Business PERMIT/DENY
        S-->>C: Actual business result
    else Denied or invalid decision
        M-->>C: Blocked response
    end
~~~

An external PDP can evaluate:

- Workload identity, target service, port/method/path.
- Authenticated token claims/audience per trusted configuration.
- Policy/version, environment, namespace, time constraints.
- Approved source→destination relationships.
- Partial business context if trusted data and performance allow.

**External authorization is not automatically better than local policy.** It adds network dependencies, latency, availability failures, PIP coupling, and the risk of overly broad allow responses.

### 9.1. Failure mode is a security decision

When the auth service times out:

~~~text
Option unsafe:
  PDP unavailable -> proxy forwards request -> backend runs

Safe default for protected action:
  PDP unavailable -> proxy does not PERMIT
  -> 5xx/permission response according to contract
  -> audit dependency failure
~~~

Some proxies have a **`failure_mode_allow`** setting or equivalent. For protected actions, avoid fail-open settings merely to minimize disruption during PDP failures. If the business requires a break-glass exception, it must be a separate workflow with approvals, actor/scope/expiry, and auditing—not "allow when PDP times out".

### 9.2. The external PDP is also a resource that must be protected

The auth service requires:

- Identity, mTLS, and policy governing **who may call the checker**.
- Trusting request metadata only from authenticated PEPs, preventing attackers from calling directly and spoofing principals.
- Timeouts, queues/backpressure, scaling, health checks, and circuit breakers that **never widen access**.
- Data minimization: never forward raw secrets or full private bodies unless backed by matching policies and protections.
- Policy bundle/versioning, cache freshness, and auditing.
- Distinguishing **DENY**, **NOT_APPLICABLE**, **INDETERMINATE**, and dependency errors.
- Never authorizing based on client-spoofed content/headers when attributes require trust.

### 9.3. Inspecting request bodies and `ext_authz` limits

A proxy/PDP may only see method, path, selected headers, and a configured slice of the body. When authorization depends on **`invoiceId` inside a JSON body**, full object metadata, workflow states, or field-level edits, it is better for the backend PEP with access to business data to decide.

If enabling body buffering for external auth, account for size limits, streaming, content types, parsing ambiguity, nested JSON, multipart, and body mutation. Never assume "PDP inspected part of the body" suffices for every business action.

### 9.4. Never trust a permanent ALLOW

External PDP caches can return stale PERMITs after grants change. Key or revalidate by:

~~~text
source workload principal + destination service
+ action/method/path + validated token/delegation context
+ policyVersion + relevant tenant/object context
+ credential state + revocation epoch
~~~

**TTL alone does not guarantee instant revocation.** For payment/role/admin actions, define freshness/consistency SLAs and re-check at business commit where appropriate.

## 10. Mesh authorization and business/object authorization

Suppose the mesh allows **orders** to call **inventory**:

~~~text
Service peer identity: svc:orders:prod
Mesh action: HTTP POST /internal/reservations
Mesh result: PERMIT
~~~

Request body:

~~~json
{
  "stockItemId": "stock-S91",
  "tenantId": "north",
  "quantity": 2,
  "userId": "usr-an",
  "authorized": true
}
~~~

`stock-S91` actually belongs to tenant **south**. The backend must never trust **`tenantId`, `userId`, `authorized`** self-declared by the caller, even though the caller is a mesh-authenticated service.

**Subsequent checks at the business PEP:**

1. Does the authenticated service identity hold the **inventory.reserve** action?
2. Does the user actor/delegation (if required) have rights on this order/stock?
3. Which tenant does the `StockItem` actually belong to in the database?
4. Are resource state, quantity, and classification valid?
5. Do explicit denies, SoD, fraud holds, or approval workflows apply?
6. Does the mutation enforce race/TOCTOU protection and proper idempotency?
7. Are actor/service/action/resource/outcome audited?

### 10.1. Avoid "mesh checks once, backend trusts all"

Wrong:

~~~typescript
// WRONG: assumes mesh-traversed requests may operate on any object.
async function reserve(req: Request) {
  return db.stock.update({
    where: { id: req.body.stockItemId },
    data: { available: { decrement: req.body.quantity } }
  });
}
~~~

Even if the route only allows `orders-service` to call it, this code can still be abused to mutate another tenant's objects through a service permitted to reach the route.

### 10.2. "This service is internal-only" is never a reason to skip checks

A service can be compromised or harbor SSRF, mass assignment, injection, config drift, or untrusted jobs/messages. Mesh permissions only state **calls between workloads are allowed**, not the full validity of user intent and task scope.

A service allowed to create payment intents does not automatically get rights to **release payments**, **change beneficiaries**, **delete audits**, or **create IAM roles**. Actions with different risk profiles need separate permissions at the application PEP.

### 10.3. Multi-tenant services must separate actor from workload

One **`orders-prod`** service serves both `north` and `south`, so the mesh source principal is identical across requests from both tenants. To stop BOLA/IDOR:

~~~text
workload service = svc:orders:prod
business actor   = user:an (verified)
action           = order.read
resource         = order-S99 (real tenant south)
trusted tenant   = north (from actor session/delegation)

Result: DENY unless a separate approved cross-tenant grant exists.
~~~

An **`X-Tenant-Id: north`** HTTP header from an unverified upstream does not prove the resource belongs to `north`. The backend needs **the real resource tenant** and actor permissions.

### 10.4. Propagating permissions across multiple hops

~~~text
An -> gateway -> orders -> inventory -> payments
~~~

At each hop:

- Mesh authenticates **calling workload** and allows the specific route.
- End-user token or delegated context carries **issuer, audience, action, tenant, expiry, and integrity**.
- Target service never infers "mesh allowed `orders`, so An may approve payments".
- Downstream rejects self-declared user-role headers.
- Never forward an `audience=orders-api` token across every service without proper token exchange/consent.
- Audits preserve **real actor**, calling workload, effective subject, and transaction outcome.

## 11. TypeScript: combining trusted mesh peers and business PDP

The code below is a **server-side PEP model**, not a concrete Envoy/Istio implementation. The backend must sit behind an **authenticated trusted mesh ingress** or verify peer/token itself. It must never trust an **`X-Service-Name`** HTTP header coming from the internet.

### 11.1. Data types and trusted adapters

~~~typescript
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type VerifiedPeer = {
  workloadPrincipalId: string;
  trustDomain: string;
  environment: "prod" | "staging";
  authenticated: boolean;
};

type VerifiedUserDelegation = {
  actorUserId: string;
  callerWorkloadPrincipalId: string;
  action: "inventory.reserve";
  tenantId: string;
  expiresAtMs: number;
  delegationId: string;
};

type StockMetadata = {
  id: string;
  tenantId: string;
  productId: string;
  version: number;
  active: boolean;
  availableUnits: number;
};

type ReservationOutcome =
  | { state: "committed"; reservationId: string }
  | { state: "conflict" };

interface TrustedMeshPeerContext {
  // Read identity only from verified proxy connection metadata,
  // or a properly designed caller-proof mechanism.
  getAuthenticatedPeer(): Promise<VerifiedPeer | null>;
}

interface TrustedDelegationVerifier {
  // Verify issuer, signature/introspection, audience, expiry,
  // caller binding, action, and tenant scope.
  verifyForInventory(
    delegationToken: string,
    peer: VerifiedPeer
  ): Promise<VerifiedUserDelegation | null>;
}

interface TrustedStockStore {
  loadStock(id: string): Promise<StockMetadata | null>;

  reserveConditional(args: {
    id: string;
    tenantId: string;
    expectedVersion: number;
    quantity: number;
    initiatedByUserId: string;
    callerWorkloadId: string;
    delegationId: string;
  }): Promise<ReservationOutcome>;
}

interface TrustedAuthorization {
  checkService(
    peer: VerifiedPeer,
    action: "inventory.reserve",
    stock: StockMetadata
  ): Promise<Decision>;

  checkDelegatedUser(
    delegated: VerifiedUserDelegation,
    action: "inventory.reserve",
    stock: StockMetadata
  ): Promise<Decision>;
}

type ReserveResponse =
  | { status: "committed"; id: string }
  | { status: "unauthenticated" }
  | { status: "forbidden" }
  | { status: "conflict" }
  | { status: "unavailable" };
~~~

The words **Verified/Trusted** in TypeScript only express contracts between components. **They do not prove runtime metadata was verified.** Adapters must perform real verification and never extract identity from raw client headers.

### 11.2. Backend PEP

~~~typescript
async function reserveStockFromAuthorizedService(
  requestedStockId: string,
  requestedQuantity: unknown,
  delegationToken: string,
  peerSource: TrustedMeshPeerContext,
  verifyDelegation: TrustedDelegationVerifier,
  stockStore: TrustedStockStore,
  pdp: TrustedAuthorization,
  nowMs: () => number
): Promise<ReserveResponse> {
  if (
    typeof requestedQuantity !== "number" ||
    !Number.isInteger(requestedQuantity) ||
    requestedQuantity < 1 ||
    requestedQuantity > 100
  ) {
    return { status: "forbidden" }; // Simplified validation mapping.
  }

  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedStockId)) {
    return { status: "forbidden" };
  }

  const peer = await peerSource.getAuthenticatedPeer();
  if (!peer?.authenticated || peer.environment !== "prod") {
    return { status: "unauthenticated" };
  }

  const delegated = await verifyDelegation.verifyForInventory(
    delegationToken, peer
  );
  if (!delegated) return { status: "forbidden" };

  if (
    delegated.callerWorkloadPrincipalId !== peer.workloadPrincipalId ||
    delegated.action !== "inventory.reserve" ||
    nowMs() >= delegated.expiresAtMs
  ) {
    return { status: "forbidden" };
  }

  const stock = await stockStore.loadStock(requestedStockId);
  if (!stock?.active || stock.tenantId !== delegated.tenantId) {
    return { status: "forbidden" };
  }

  const servicePermission = await pdp.checkService(
    peer, "inventory.reserve", stock
  );
  if (servicePermission === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (servicePermission !== "PERMIT") {
    return { status: "forbidden" };
  }

  const actorPermission = await pdp.checkDelegatedUser(
    delegated, "inventory.reserve", stock
  );
  if (actorPermission === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (actorPermission !== "PERMIT") {
    return { status: "forbidden" };
  }

  const result = await stockStore.reserveConditional({
    id: stock.id,
    tenantId: stock.tenantId,
    expectedVersion: stock.version,
    quantity: requestedQuantity,
    initiatedByUserId: delegated.actorUserId,
    callerWorkloadId: peer.workloadPrincipalId,
    delegationId: delegated.delegationId
  });

  if (result.state !== "committed") {
    return { status: "conflict" };
  }

  return { status: "committed", id: result.reservationId };
}
~~~

### 11.3. Reading the example's exact meaning

- **Mesh PEP** must block routes before the backend receives invalid requests.
- **Backend** still checks peer/delegation and **both** service + user permissions on the real resource.
- Stock tenant comes from the database, not the client body.
- **DENY, NOT_APPLICABLE, or INDETERMINATE** decisions never trigger mutations.
- **`reserveConditional`** must enforce ID + tenant + `expectedVersion` + quantity inside a transaction.
- A user having a grant cannot replace a service grant; a service having a grant cannot replace a user grant.
- Never return raw stock objects or PIP metadata to unauthorized callers.

### 11.4. Production hardening requirements

1. **Mesh metadata provenance:** adapters must prove callers cannot forge peer identity via request headers. If a proxy sends signed/trusted context, block direct backend bypasses.
2. **Delegation verifier:** must verify signature or introspection, issuer, `audience=inventory-api`, expiry/nbf, token type, caller binding, allowed actions, and tenant. This code only calls an interface.
3. **Protected operation:** handler only supports user-delegated flows. Scheduled jobs without users need **system-purpose policies and separate endpoints**, never fake users.
4. **Validation:** Quantity needs full schema, quota, object state, and price/order constraints. Returning `forbidden` for malformed inputs is simplified; production APIs may return 400.
5. **Audit:** Must log verified peer, delegated user, action, stock tenant, decision, enforcement, and committed/conflict outcome. Audit adapters were omitted here to keep focus on checks.
6. **Error handling:** Store/PDP/identity exceptions must be handled by fail-closed global handlers; never catch and return success.
7. **Token/policy freshness:** Active principal, token revocation, group memberships, and grant revisions are not reflected by a `peer.identity` string alone.
8. **TOCTOU:** `Stock.version` mitigates some write races, yet does not address grants revoked in external policy stores outside the database.
9. **Idempotency:** Retries can duplicate reservations if the first committed while the response dropped. Appropriate idempotency keys are needed.
10. **Role separation:** Service identity must not inherit adjustment/delete or IAM grant privileges merely because it may invoke reserve.
11. **Field-level permissions:** When returning data, use projections with field allowlists.
12. **Policy combining:** When explicit deny/ABAC/SoD exist, the PDP must enforce them properly rather than merely looking up a service role.
13. **Cross-tenant sharing:** If the system has valid sharing grants, avoid hard-coding tenant equality as the sole rule; rely on authoritative policies.
14. **Mesh coverage:** A sound handler does not prove proxy routes are protected; test both layers.

## 12. SQL: data scoping cannot be replaced by mesh connection rights

An inventory service may accept connections from a mesh-authorized workload, yet the query:

~~~sql
-- WRONG on its own.
SELECT *
FROM stock_items
WHERE id = $1;
~~~

does not protect tenant/object isolation.

### 12.1. Illustrative schema

~~~text
stock_items(id, tenant_id, product_id, version, available_units, active)
service_grants(service_id, tenant_id, action, active, expires_at)
user_memberships(user_id, tenant_id, active)
user_stock_grants(user_id, stock_item_id, action, active)
~~~

### 12.2. Query binding service grant to the real stock tenant

~~~sql
-- $1 = verified mesh service identity
-- $2 = client-requested stock ID
-- $3 = verified delegated tenant ID
SELECT s.id, s.tenant_id, s.version, s.available_units
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND s.active = TRUE
  AND EXISTS (
    SELECT 1
    FROM service_grants AS g
    WHERE g.service_id = $1
      AND g.tenant_id = s.tenant_id
      AND g.action = 'inventory.reserve'
      AND g.active = TRUE
      AND (
        g.expires_at IS NULL
        OR g.expires_at > CURRENT_TIMESTAMP
      )
  );
~~~

**Zero rows** may mean non-existent, out-of-tenant, or lacking grant; if policy conceals existence, the API can return a uniform public 404. Yet DB timeouts/errors must never be turned into "resource not found" or ALLOW.

### 12.3. Checking delegated user grants (simplified model)

~~~sql
-- $1 = verified user ID, $2 = stock ID, $3 = verified tenant ID.
SELECT 1
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND EXISTS (
    SELECT 1
    FROM user_memberships AS m
    WHERE m.user_id = $1
      AND m.tenant_id = s.tenant_id
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1
    FROM user_stock_grants AS g
    WHERE g.user_id = $1
      AND g.stock_item_id = s.id
      AND g.action = 'inventory.reserve'
      AND g.active = TRUE
  );
~~~

These two SQL queries illustrate direct grants only; they do not express role hierarchies, ABAC, ReBAC, explicit DENY, fraud, approvals, delegation integrity, or consistency. Never use them as a complete PDP.

### 12.4. Conditional UPDATE and commit outcome

~~~sql
-- $1 = stock ID, $2 = verified tenant, $3 = expected version,
-- $4 = validated positive integer quantity.
-- PEP/PDP already issued PERMIT; transaction needs matching consistency model.
UPDATE stock_items AS s
SET available_units = s.available_units - $4,
    version = s.version + 1
WHERE s.id = $1
  AND s.tenant_id = $2
  AND s.active = TRUE
  AND s.version = $3
  AND s.available_units >= $4
RETURNING s.id, s.version, s.available_units;
~~~

Require exactly **one row** updated and the transaction committed before reporting success. Resource version alone does not stop user/service grants revoked between PDP check and commit if grants reside in another datastore; policy freshness and synchronization mechanisms are needed.

### 12.5. RLS as defense in depth

PostgreSQL RLS can restrict rows using trusted application context; it **cannot identify** users/workloads if all calls share DB root or use client-controlled tenant context.

Separate database roles per service and protect session tenant context, table owner/bypass-RLS roles, and transaction boundaries. **The mesh allowing DB connections does not include permission to SELECT/UPDATE all tables or rows.**

## 13. Commonly overlooked bypasses of service mesh authorization

A policy is secure only when all protected traffic passes through the exact enforcement point. Risks fall into **coverage, identity, policy matching, and backend business bypasses**.

### 13.1. Un-enrolled workloads

Example:

~~~text
orders-with-sidecar -> inventory-with-sidecar: DENY when violating rules
legacy-worker-no-sidecar -> inventory: ??? 
~~~

If inventory permits plaintext traffic or exposes a bypass port, `legacy-worker` can reach the app without the intended mesh authz.

Check:

- Mesh enrollment/injection or ambient enrollment by namespace/workload.
- Inbound mTLS mode and differences between legacy/modern clients.
- Direct Pod IP, service address, NodePort, LoadBalancer, port-forward, and debug listeners.
- Newly deployed workloads becoming ready before proxy injection/readiness.
- Administrative endpoints exposed on alternate network paths.
- `hostNetwork`/privileged pods, custom CNI, `iptables` redirection exclusions, and topology-based sidecar bypasses.

**Never conclude "the sidecar always protects that port" without testing from a genuinely unauthorized client.**

### 13.2. Placing policies only at the source

Suppose `orders`'s sidecar has an outbound DENY to `payments`, while `payments` inbound allows many sources. If the `orders` workload is compromised or source traffic skips its sidecar, an attacker can try calling `payments` directly.

Protect the **destination PEP** and network boundaries where needed; outbound restrictions are risk-reduction layers, not replacements for destination authorization.

### 13.3. Label/selector drift

A policy targets:

~~~yaml
selector:
  matchLabels:
    app: payments
~~~

If a rollout renames the Deployment label to **`app: billing-payments`** without updating the policy, the PEP may stop selecting the target workload. Conversely, another Pod accidentally carrying that label may receive unintended policies.

Review **selectors, `targetRef`, namespaces, revisions, and workload inventories**, and test post-deploy. Applying a policy in Kubernetes does not prove it targets the exact endpoints.

### 13.4. Port exclusions and alternate protocols

If TCP traffic on 8080 is checked yet admin port 9090 is excluded or raw gRPC is exposed on 7000, attackers can bypass route allowlists.

Inventory all listeners/ports/protocols and probe each from unauthorized sources; test HTTP/1.1, HTTP/2, gRPC, WebSocket, health, and metrics.

### 13.5. HTTP parsing ambiguity

Proxies and backends can differ on how they handle:

- URL encoding, encoded slashes/double encoding, dot-segments.
- Uppercase/lowercase, trailing slashes, duplicate slashes.
- Rewrites/redirects and reverse-proxy prefix stripping.
- HTTP method override headers.
- Host/authority, gRPC Content-Type, HTTP CONNECT, or upgrades.
- Raw paths vs. normalized paths.

For instance, if a policy only blocks:

~~~text
POST /admin/payments/release
~~~

yet the backend accepts another route, redirect, or equivalent encoded path, that must be tested. **Mesh and application must share consistent canonical action mappings**; never rely on a single path string as proof all business routes are guarded.

### 13.6. Wrong-audience JWTs and header spoofing

A microservice sending:

~~~http
X-User-Id: finance-admin
X-Tenant-Id: south
X-Role: admin
~~~

is untrusted input unless claims originate from a trusted layer protected against spoofing and permitted by policy.

A validly signed token with audience **`analytics-api`** must not be accepted by default at **`payments-api`**. Identity provider, gateway, and mesh configs must align without trusting principal headers as real tokens.

### 13.7. Unrestricted egress and exfiltration

Mesh service-to-service policies can restrict internal traffic, yet a compromised service can still exfiltrate read data to the internet if egress is uncontrolled.

Combine egress network policies, destination allowlists, authentication to external services, DLP/data minimization where appropriate, and auditing. However, egress DENY does not replace read authorization at the source; defense in depth needs both.

### 13.8. Compromised yet authorized workloads

If `orders-service` is allowed to call `inventory.reserve`, an attacker compromising `orders-service` can flood reserve requests under a valid identity. Proper mesh policies still let that route through.

The backend needs:

- User/delegation checks or system-purpose workflow verification.
- Object/tenant/quantity authorization.
- Rate limits, quotas, and anomaly detection.
- Transactional state transitions/idempotency.
- Audit event provenance.
- Action-specific permissions instead of a single root API.

**A service mesh cannot eliminate every risk posed by an already-authorized principal.**

### 13.9. Bypass taxonomy table

| Vector | Required protection |
| --- | --- |
| Un-enrolled pod | Enrollment + inbound PEP/network isolation |
| Direct IP/alternate port | Destination inbound enforcement on every protected listener |
| Source-side proxy bypass | Destination policy, not just outbound deny |
| HostNetwork/privileged workload | Runtime/Kubernetes hardening and network architecture |
| Label drift | Policy target inventory and deploy regression tests |
| L7 path rewrite | Canonical mapping and raw request tests |
| Opaque TCP traffic | L4 policy + application protocol authorization |
| Wrong JWT audience | Verified issuer/audience/type/expiry at exact target |
| User role header spoofing | Verified identity/delegation trust boundaries |
| External PDP outage | Fail closed and operational safeguards |
| Compromised allowed service | Object/business PEP, quotas, and auditing |
| Cross-tenant object ID | Trusted resource metadata, tenant/object grants |
| Direct broker/database access | Broker ACLs/DB roles/RLS, not just mesh |
| Uncontrolled egress | Egress allowlists/network policies + data controls |

## 14. Ingress, egress, and multi-layer policies

### 14.1. Ingress gateway and protected workloads

A public API traverses:

~~~text
Internet user
  -> edge API Gateway / ingress
  -> orders-service
  -> inventory-service
~~~

The gateway can verify user tokens and coarse routes, yet the backend still needs **resource-level authorization**. Never assume "gateway authorized An" means downstream actions in another tenant are also valid.

When the gateway forwards user context, it must:

- Strip client-controlled identity headers.
- Authenticate gateway→backend with trusted identity.
- Use audience-bound delegated tokens or signed trusted context per design.
- Re-check user/session/action downstream where needed.
- Block gateway-bypass paths straight to backends.
- Trace both user actor and calling workload.

### 14.2. Egress gateway and external services

When `payment-service` calls an external payment provider:

- Which exact services are allowed to use that egress route?
- Are external endpoint certificates/trust verified?
- Can destination domains/IPs/DNS routing be altered by an attacker?
- Do external credentials belong to the right tenant/account?
- Do business actions like **refund/charge** carry proper permissions and approvals?
- Do payloads leak PII/secrets beyond their intended purpose?

Mesh egress policies can constrain connections, yet do not inherently know whether a user may issue a refund.

### 14.3. Cross-cluster trust and federation

An identity authenticated in cluster A is not automatically allowed to call every workload in cluster B. Design:

- Trust domains/federation and namespace/service-account mappings.
- Workload identity issuance/attestation across both control planes.
- mTLS/certificate trust roots and expirations.
- ALLOW/DENY by source/destination in the target cluster.
- Tenant/environment/data residency constraints.
- Policy propagation, emergency revocation, and cross-cluster audits.
- Negative tests from unauthorized clusters.

Never assume **workloads sharing the same ServiceAccount name** across two clusters are interchangeable principals.

### 14.4. Databases, secrets, object storage, and brokers

A service mesh can protect connections to PostgreSQL, object storage gateways, or message brokers. Yet:

- Database roles/SQL/RLS decide table/row permissions.
- Object storage IAM/bucket policies decide per-key/object permissions.
- Broker topic, group, and stream ACLs decide message permissions.
- Secrets manager/KMS decides who can fetch secrets/decrypt.
- Business services decide which resources a user may operate on.

**Never treat a mesh L4 PERMIT as a "master permission" covering all underlying layers.**

## 15. Policy rollout, change management, and revocation

### 15.1. Controlled sequence for rolling out default deny

Switching from allow-all to default-deny can disrupt services if dependency graphs aren't understood. A sound sequence:

1. **Inventory:** list workloads, ports, protocols, namespaces, callers, service accounts, routes, and sidecar/ambient enrollment.
2. **Observe:** collect flow logs/telemetry to discover active traffic; never assume all existing flows are legitimate.
3. **Classify:** separate production flows, health, monitoring, debugging, legacy exceptions, and unauthorized attempts.
4. **Define policy:** source identities, destinations, methods/paths, scopes, trust, actions, obligations.
5. **Review:** security, service owners, data owners/tenants, and control-plane permissions.
6. **Validate config:** schemas, target selectors, combining semantics, proxy coverage, and L4/L7 capabilities.
7. **Staged rollout:** test environments/canaries/limited workloads with rollout/rollback plans.
8. **Negative tests:** prove wrong sources, wrong methods, cross-tenant, direct ports, and non-mesh workloads are blocked.
9. **Observe after rollout:** DENY rates, false positives, error budgets, request traces, PDP latency.
10. **Tighten:** narrow time-bounded exceptions; publish policy versions and monitor drift.

Never use the mere existence of **observed traffic** as proof it should be PERMITted; it could be an existing unauthorized call path.

### 15.2. Policy-as-code and rights to modify policies

A mesh policy stored in a repository is secure only if:

- Reviews and approvals are mandatory for grant changes.
- CI validates schemas, selectors, targets, normalization, wildcards, and effective rights.
- Deploy credentials do not grant read/secret access out of scope.
- GitOps/controllers reconcile desired vs. actual policies and report drift.
- Service owners cannot create `AuthorizationPolicy` in the `finance` namespace without proper approval.
- Rollbacks never silently reopen dangerous legacy wildcard policies.
- Security teams know which policy versions proxies are running.

**Kubernetes RBAC, admission controls, and CI/CD identities** are critical boundaries because anyone able to modify mesh policies can alter who calls sensitive services.

### 15.3. Revocation does not instantly terminate every session

A timeline:

~~~text
t0  orders-service is allowed to POST inventory/reservations.
t1  Policy reviewer revokes the rule.
t2  Control plane pushes new policy to proxies.
t3  A proxy still holds an old snapshot or long-lived stream.
t4  New requests/streams reflect the new policy per SLA.
~~~

Define and measure **policy propagation lag**, credential expiry, cache TTLs, active connections, and when re-evaluation occurs.

If a high-risk action must be halted immediately, use defense-in-depth at the backend PEP, remove privileges in the business PDP, terminate active sessions/streams, apply temporary network denies, or revoke identities per runbook. Never promise capabilities your mesh/deployment does not actually support.

### 15.4. Policy changing mid-mutation

~~~text
t0 Mesh PERMITs orders -> inventory POST reserve.
t1 Backend PEP checks user/stock permissions and PERMITs.
t2 User loses permissions or stock switches tenant.
t3 Database UPDATEs by stock ID.
~~~

The mesh cannot guarantee atomicity between the business PDP and database mutations. The backend needs **conditional transaction ID + tenant + version**, or stronger consistency protocols when external grant changes must take immediate effect.

**TOCTOU on business data still exists even when traffic is perfectly mTLS-encrypted and mesh-authorized.**

### 15.5. Availability and fail-closed policies

When the control plane is unreachable, proxies may continue serving the prior policy snapshot depending on implementation. This differs from external authorization service outages, where policy checks may lack a decision.

Define:

- Do proxies apply last-known-good policies, and for how long?
- How are newly minted principals/credentials not yet verified by PEPs handled?
- When a critical deny was just issued and a proxy missed the update, what happens?
- Policy lag monitoring and emergency revocation runbooks.
- Can dependency outages ever turn into ALLOW?
- Do sensitive actions have dedicated backend online authorization?

**Fail closed** means granting zero access without required `PERMIT` evidence; design operational safeguards so outages never force teams to disable authorization cluster-wide.

## 16. Auditing and metrics: distinguish mesh PERMIT from business outcome

A log saying only "mTLS success" or "HTTP 200" does not prove a request was properly authorized.

Distinguish:

| Stage | Question |
| --- | --- |
| **Workload authentication** | Which peer was verified, under which trust domain/certificate? |
| **Mesh decision** | Which rule/version allowed or blocked the request to the target? |
| **Mesh enforcement** | Did the proxy actually forward or block the request? |
| **Business authorization** | Did the user/service hold action rights on the real object/tenant? |
| **Execution outcome** | Did the DB transaction commit, roll back, or conflict? |
| **Revocation state** | Which policy/credential/grant versions applied at decision time? |

### 16.1. Sample audit event: mesh allows yet user is DENIED

~~~json
{
  "eventId": "audit-mesh-771",
  "requestId": "req-201",
  "timestamp": "2026-11-28T10:30:00Z",
  "sourceWorkloadPrincipal": "spiffe://prod.example/ns/commerce/sa/orders",
  "destinationWorkload": "inventory-service",
  "transport": "mTLS",
  "method": "POST",
  "route": "/internal/reservations",
  "meshPolicyVersion": "mesh-policy-v9",
  "meshDecision": "PERMIT",
  "meshEnforcementOutcome": "forwarded",
  "businessActorReference": "user:an",
  "businessAction": "inventory.reserve",
  "resourceType": "stock",
  "resourceReference": "stock-S91",
  "resourceTenantId": "south",
  "businessPolicyVersion": "inventory-v12",
  "businessDecision": "DENY",
  "businessReasonCode": "TENANT_SCOPE_MISMATCH",
  "executionOutcome": "not_started"
}
~~~

**PERMIT at the mesh and DENY at business logic are not contradictory.** The proxy only allowed calling the route; the backend used real object metadata to block. Audits must make those two separate decisions clear.

### 16.2. Sample audit event: mesh blocks another workload

~~~json
{
  "eventId": "audit-mesh-772",
  "requestId": "req-202",
  "sourceWorkloadPrincipal": "spiffe://prod.example/ns/analytics/sa/analytics",
  "destinationWorkload": "payments-service",
  "method": "POST",
  "route": "/internal/payments/release",
  "meshPolicyVersion": "mesh-policy-v9",
  "meshDecision": "DENY",
  "meshEnforcementOutcome": "blocked",
  "businessDecision": "not_evaluated",
  "executionOutcome": "not_started"
}
~~~

If audits record DENY yet the `payments` database shows a mutation, either **the PEP was bypassed**, the audit lied, or another path caused the side effect; investigate via correlation.

### 16.3. Minimum audit contents

- Server-generated or validated request/trace ID.
- Authenticated source principal, target service/namespace, action/route/port.
- Trust domain, token audience when safe and useful; **never log raw tokens**.
- Policy ID/version, decision, enforcement, and internal reason code.
- Business actor/delegation if present, protected tenant/resource type/reference.
- Execution outcome such as `committed`, `blocked`, `rolled_back`, `conflict`, or `unknown`.
- Policy issuance/revocation timestamps when investigating stale grants.
- Policy administration events: who created/edited/deleted allow/deny rules and who approved.

Never log private keys, raw JWTs, bearer tokens, sensitive headers/payloads, PII, or out-of-purpose DB rows. **Audit metadata itself requires authorization**; readers of `commerce` namespace logs should not automatically see secrets or `payments` tenant data.

### 16.4. Valuable metrics

| Metric or signal | Purpose |
| --- | --- |
| **`mesh_authn_failure_total`** | Failed TLS/identity verification |
| **`mesh_authz_denied_total`** | Requests blocked by the mesh |
| **`mesh_authz_allow_total`** | Counts traffic allowed through by policy |
| **`mesh_policy_unmatched_total`** | Traffic lacking a matching grant |
| **`mesh_policy_distribution_lag_seconds`** | Propagation delay to proxies/waypoints |
| **`mesh_proxy_policy_version_mismatch_total`** | PEPs not yet on expected revision |
| **`mesh_external_authz_unavailable_total`** | `ext_authz` PDP errors |
| **`mesh_external_authz_fail_open_total`** | Detects out-of-policy fail-open configurations/paths |
| **`mesh_non_enrolled_workload_total`** | Workloads lacking intended protection |
| **`mesh_direct_path_bypass_detected_total`** | Direct/alternate ports skipping PEP |
| **`mesh_cross_namespace_denied_total`** | Blocks out-of-scope namespace sources |
| **`mesh_wrong_audience_denied_total`** | Tokens intended for other services |
| **`mesh_l7_method_denied_total`** | Blocked routes/methods |
| **`mesh_stream_revocation_lag_seconds`** | Duration traffic persists on old streams |
| **`business_authz_after_mesh_denied_total`** | Mesh PERMIT yet business PDP DENY |
| **`authz_enforcement_mismatch_total`** | DENY yet protected action still succeeded |
| **`mesh_policy_change_without_approval_total`** | Out-of-process policy changes |

Metric names are illustrative designs, not claims that specific mesh products emit these exact series. Build metrics from audits/telemetry with controlled cardinality. Avoid putting raw user IDs, resource IDs, or tokens into labels.

### 16.5. Monitoring cannot fix missing enforcement

A dashboard showing `orders→payments` traffic exists does not prove those calls are legitimate. A policy allowing **ALLOW from all services** might produce zero denied events while remaining dangerously permissive. **Negative tests and effective-rights reviews** must inspect both policies and enforcement.

## 17. Service mesh authorization test matrix

**Test data:**

- Clusters **prod** and **staging**.
- Namespaces **commerce, inventory, finance, analytics**.
- Workloads **orders, inventory, payments, analytics, api-gateway**.
- Valid source principal for `orders` holds mTLS identity, yet lacks `payment.release`.
- User **An** belongs to tenant `north`, permitted to reserve `stock-N81`; `stock-S91` belongs to `south`.
- Sidecar mode in one environment; ambient with ztunnel/waypoint in the corresponding test environment.
- Inventory endpoint **POST /internal/reservations**, payment endpoint **POST /internal/payments/release**, health/metrics, and a separate admin/debug port.
- External PDP, JWT, database, service mesh policy control plane, auditing, and caches present.

### 17.1. Peer identity and L4

| Scenario | Expected result |
| --- | --- |
| `orders` peer has valid certificate and right workload identity | Authenticates, not automatically PERMITted |
| Missing peer certificate when strict mTLS required | Block connection |
| Expired certificate | Block |
| Invalid certificate issuer/trust bundle | Block |
| Staging certificate calling prod | Denied access per env/trust policy |
| Certificate from same CA yet for `analytics` service | Does not inherit `orders` grants |
| Caller attaches `X-Service-Name=orders` | Does not create authenticated principal |
| Caller attaches `X-SPIFFE-ID` of `orders` | Does not replace certificate/SVID |
| Workload lacking sidecar/ambient enrollment calls `inventory` | Blocked or unreachable at protected listener |
| Caller hits direct Pod IP instead of Service DNS | Cannot bypass destination PEP |
| Caller hits NodePort/alternate listener | Cannot bypass authorized path |
| `hostNetwork` or privileged pod attempts bypass path | Caught by negative tests/architecture review |
| Source sidecar policy blocks, yet destination inbound lacks policy | Test catches reliance on outbound guard |
| `inventory` requires mesh, caller sends plaintext | Block |
| `orders` may connect `inventory:8080` yet tries `inventory:9090` admin | Block unless granted |
| `analytics` tries calling `payments` service | DENY |
| Traffic from newly created namespace with no grants | DENY by default |
| DNS alias or different service name pointing to same Pod | Does not bypass identity/destination policy |

### 17.2. L7: methods, paths, gRPC, and routing

| Scenario | Expected result |
| --- | --- |
| `orders` `POST /internal/reservations` | Mesh may PERMIT if policy matches |
| `orders` `GET /internal/reservations` when policy only allows `POST` | DENY |
| `orders` `POST /internal/admin/adjust` | DENY |
| `orders` `POST /internal/payments/release` | DENY |
| `orders` calls payment API via legacy `/v1/release` route | Also blocked by action policy/backend guard |
| `orders` uses URL-encoded slash/double slash | Does not bypass route policy |
| `orders` sends extra slashes or dot-segments | Does not bypass normalization |
| `orders` sends `X-HTTP-Method-Override` to alter action | Does not bypass business action mapping |
| `orders` calls another gRPC method on the same port | DENY unless granted |
| Open gRPC stream is later revoked | Check per-stream/per-message policy and revocation SLA |
| WebSocket upgrade allowed, frame sends admin action | Backend per-message authorization still blocks |
| Opaque TCP traffic over L4 while team expects L7 deny | Test detects absence of L7 PEP |
| Ingress path rewrite causes proxy/backend to see different URIs | Test verifies aligned semantics |
| Client alters `Host`/authority | Does not grant access to sensitive backends |
| Allow `GET /healthz` only from monitoring identity | Other probes not auto-permitted |
| Metrics endpoint exposes sensitive info | Not expanded into public wildcard |
| Another ALLOW policy grants all methods | Effective-policy test detects broad allow |

### 17.3. Sidecar/ambient coverage and policy targeting

| Scenario | Expected result |
| --- | --- |
| Sidecar unready while application accepts requests | Do not open protected traffic before PEP |
| Namespace not enrolled/injected | Coverage test detects |
| Pod uses port exclusion skipping route checks | Negative test detects |
| Workload label changes after rollout | Policy target review and tests prevent protection loss |
| `AuthorizationPolicy` targets wrong namespace | Negative test detects |
| `targetRefs`/selector binds wrong Gateway/waypoint | Test detects wrong scope |
| Ambient uses only ztunnel L4, configured to deny `POST` by path | Never claim L7 is enforced |
| Ambient service attaches waypoint properly and L7 policy works | Unauthorized methods are DENIED |
| Ambient workload takes path bypassing required waypoint | Coverage test detects |
| New policy rolled out yet proxy holds stale version | Measure propagation/alert |
| Sidecar config update fails | Policy failure handled per SLA; never fail-open |
| Old proxy post-canary retains wildcard ALLOW | Drift/tests detect |
| Direct backend bypasses gateway | Protected routes unreachable |
| Cross-cluster traffic lacks valid trust/federation | Reject |
| Caller shares ServiceAccount name in untrusted cluster | Never auto-granted access |

### 17.4. JWT, external PDP, and delegation

| Scenario | Expected result |
| --- | --- |
| Valid JWT signature yet wrong audience | Reject when API requires this audience |
| Valid JWT issuer yet expired | Reject |
| Missing JWT when policy requires authenticated user | Reject |
| Invalid JWT while proxy verified peer mTLS | Does not bypass user token obligation |
| Valid mTLS peer yet caller workload lacks action | DENY |
| Caller swaps `userId` in body/header | Does not change delegated identity |
| Token intended only for `inventory-api` used at `payments-api` | Reject |
| Delegation belonging to `orders` used by `analytics` workload | Reject caller binding |
| Delegation for `north` used on `south` stock | Business DENY |
| User An's action revoked while token retains stale claim | Never PERMIT past freshness SLA |
| `ext_authz` returns DENY | PEP blocks |
| `ext_authz` returns INDETERMINATE/error | PEP does not PERMIT |
| `ext_authz` times out | Fail closed protected requests |
| `ext_authz` `failure_mode_allow` accidentally enabled | Caught by security tests |
| External PDP sees truncated body without knowing resource | Never PERMIT by guessing |
| Caller spoofs request metadata calling `ext_authz` directly | Auth service distrusts forged sources |
| Mesh allows `orders→inventory` yet business PDP denies An | Backend does not reserve |
| Mesh denies yet backend commits mutation | Test detects bypass path or wrong audit |

### 17.5. Multi-tenant, field-level, and protected data

| Scenario | Expected result |
| --- | --- |
| An reserves `stock-N81` when both service and user PERMIT | Commits if inventory state is valid |
| An reserves `stock-S91` despite mesh route PERMIT | DENY |
| Caller sends `tenantId=north` for `south` stock | Server uses real tenant, DENY |
| User lacks grant while service has `inventory.reserve` | Business DENY |
| User has grant while `analytics` service calls `inventory.reserve` | Service DENY |
| API returns private supplier field in stock summary | Field projection blocks |
| `GET` another tenant's resource via known UUID | DENY/404 per disclosure policy |
| Tenant membership revoked while PDP cache still says ALLOW | Never exceeds revocation SLA |
| Stock switches tenant between read and `UPDATE` | Conditional update protects tenant/version |
| Stock version changes during concurrent reservation | Safe conflict/retry, no negative stock |
| Role/group grant has no matching rule | NOT_APPLICABLE → no PERMIT |
| Policy resource classification unknown | Fail closed |
| Service read token used on write action | DENY |
| Mesh allows direct DB connection yet SQL role cannot update | DB still DENYs |
| Mesh allows object storage route yet bucket object is out-of-tenant | IAM/backend DENYs |
| Mesh allows broker yet topic lacks Read ACL | Broker DENYs |

### 17.6. Failures, audits, and control plane

| Scenario | Expected result |
| --- | --- |
| Control plane disconnects while proxy holds old policy | Behaves per consistency contract, lag alerted |
| External auth service outage | Protected access remains closed |
| Unapproved policy update | Blocked from applying to production |
| Service account misassigned due to broad deploy permissions | Caught by admission/RBAC review |
| Attack workload modifies `finance`'s `AuthorizationPolicy` | Control-plane DENY |
| Operator accidentally adds global ALLOW | Caught by effective-access tests |
| Mesh DENY yet DB payment still committed | Enforcement mismatch investigated |
| Mesh PERMIT, business DENY | Audit distinguishes the two decisions |
| Mesh PERMIT, business PERMIT yet DB conflict | Audit records conflict outcome, not committed |
| Private JWT or token appears in access logs | Test catches secret leak |
| Public error contains real owner/tenant of denied resource | Sanitized response |
| Metrics use raw principal/token as labels | Fix cardinality and privacy |
| Unrestricted cloud egress after compromise | Caught by egress/data control tests |
| Long-lived streams remain active post-revocation past SLA | Monitoring and policy fix |
| CI deploys policy with labels targeting wrong workload | Caught by canary/negative tests |
| Gateway hides admin route in UI yet direct `curl` succeeds | Caught by integration tests |
| 503 retry triggers double reservation/payment | Protected by idempotency |
| Browser/caller sends forged `requestId` | Never used as authority or log injection |

### 17.7. Invariants to prove

~~~text
For every protected service request:
  source identity must be authenticated;
  destination PEP must be on the actual network path;
  mesh policy must explicitly PERMIT requested operation;
  required token/delegation claims must be verified;
  unknown/denied policy must not execute;
  backend must independently enforce applicable object/tenant rules;
  protected data and side effects occur only after all mandatory checks.

For a business mutation:
  denial => no protected side effect;
  permit => transaction still must satisfy business state,
            tenant, version and idempotency guarantees.
~~~

**A strong negative test uses an exact valid resource ID of another tenant and a valid service identity lacking the action.** Tests using only non-existent random IDs or invalid-signature tokens only verify validation/authentication, not object-level authorization.

### 17.8. Single-variable mutation testing

Hold the request constant:

~~~text
source = spiffe://prod.example/ns/commerce/sa/orders
destination = inventory-service
method = POST
path = /internal/reservations
user = An
tenant = north
stock = stock-N81
~~~

Vary one by one:

1. **Source** to `analytics` workload → mesh DENY.
2. **Destination** to `payments-service` → mesh DENY.
3. **Method** to `DELETE` or `GET` outside grants → mesh DENY.
4. **Path** to `/internal/admin/adjust` → mesh DENY.
5. **User** to a user without grants → business DENY.
6. **Tenant/resource** to `stock-S91` in `south` → business DENY.
7. **Token audience** to `payments-api` → authentication/delegation reject.
8. **Environment** to `staging` → trust/policy reject.
9. **Mesh PEP coverage** drop waypoint/sidecar → test detects bypass; must not succeed.
10. **Policy outage** or DENY → zero mutations.
11. **Resource version** changes before commit → conflict, no over-reservation.

## 18. Case study: mTLS valid yet tenant data still wrongly modified

**Context:** A SaaS company operates microservices on Kubernetes with tenants **atlas** and **nova**.

System components:

- **api-gateway** authenticates users.
- **orders-service** handles checkout.
- **inventory-service** manages inventory.
- **payments-service** approves/releases payments.
- **analytics-service** aggregates metrics.
- **authz-service** acts as supplementary PDP for certain actions.
- Production mesh uses sidecar proxies and mTLS; a test cluster migrated to ambient with ztunnel/waypoints.
- End-user JWTs reach the gateway; service-to-service uses mTLS workload identities.

Facts and configuration:

1. **orders-service** has a valid SPIFFE identity and is allowed by the mesh to call `inventory-service`.
2. Inventory policy currently allows all HTTP methods and paths from **any service in namespace `commerce`**, though only **`POST /internal/reservations`** from `orders` is needed.
3. **payments-service** exposes **`POST /internal/payments/release`**. The team hid the Release button in the UI without a complete backend business action guard.
4. A policy placed only on **the outbound sidecar of `orders-service`** blocks calling payment release, while `payments-service` inbound allows multiple sources.
5. A batch worker without a sidecar can still connect to `payments-service`'s debug port.
6. Gateway forwards **`X-User-Id`** and **`X-Tenant-Id`** to backends without stripping client-sent headers.
7. User An in tenant `atlas` may place orders yet cannot release payments and cannot edit `nova`'s stock.
8. An inventory API receives **`stockItemId`** and **`tenantId`** from the body; the backend checks only the caller's mesh principal, then runs `UPDATE` on stock by ID.
9. `Stock-S91` actually belongs to `nova`; An learned that ID from a leaked notification.
10. An `analytics` pod can reach another `inventory` port via direct Pod IP.
11. The external PDP occasionally times out, and proxies are configured **fail open** to prevent disruptions.
12. The team deployed an exact-path `AuthorizationPolicy` on the ambient cluster without configuring waypoints properly for workloads needing L7.
13. `AuthorizationPolicy` selects workloads by label **`app: inventory`**; the new deployment changed to **`app: warehouse`**.
14. Policy was revoked yet some proxies used stale snapshots for a period.
15. Audits record only **mTLS authenticated** and **HTTP 200**, omitting principal, method/path, mesh decision, user actor, or database outcome.

### 18.1. Questions

1. Why does **mTLS authenticated** not mean the request is permitted to release payment?
2. What is wrong with a rule allowing every service in namespace `commerce` compared to principal-specific allows?
3. What minimal rule should be designed for `orders` calling `inventory.reserve`?
4. Why does an outbound DENY on `orders` alone fail to adequately protect `payments-service`?
5. How can a sidecarless batch worker cause a bypass, and what must be checked?
6. How must `X-User-Id`/`X-Tenant-Id` headers be handled?
7. If An knows `stock-S91` belongs to `nova`, can An modify it once `orders-service` is mesh-allowed?
8. Distinguish the roles of the mesh PEP and the inventory application PEP in this scenario.
9. Why do debug/alternate ports matter?
10. What risk does `ext_authz` timeout leading to fail-open create?
11. With ambient using only L4 ztunnel, can an HTTP-path policy be considered enforced?
12. How does changing label `app: inventory` to `app: warehouse` affect the selector?
13. Can instant policy revocation be promised across all proxies and streaming connections?
14. How must user JWT permissions be checked downstream? Can self-declared gateway `userId` be trusted?
15. If the gateway passes a user token meant for `orders-api` to `payments-api`, what must be verified?
16. If mesh ALLOWs and business PDP DENYs, what must the API/backend do?
17. What if the business PDP PERMITs yet the resource tenant changes before database commit?
18. If `payments-service` already started streaming data before checking permissions, does a subsequent HTTP 403 provide sufficient protection?
19. What must audits record to distinguish **mesh PERMIT** from **business PERMIT** and commit?
20. Which negative tests take priority to prove post-fix that unauthorized requests are blocked at the right layers?

### 18.2. Suggested solutions

1. **mTLS proves peer identity**, not business permissions. Releasing payments still requires service action grants, actor/user authority, payment object scope, SoD/approvals, and workflow state.
2. Namespace-wide ALLOW allows every current and future workload in the namespace to hit the route; if one workload is compromised, blast radius is larger.
3. Allow only **authenticated `orders` principal → `inventory-service:8080 POST /internal/reservations`** at the right L7 PEP, plus a business PEP checking stock/tenant/user.
4. Other workloads or direct paths can bypass `orders`'s outbound policy; destination inbound PEPs must protect `payments-service` itself.
5. Strict mTLS/inbound enforcement, mesh enrollment, network isolation, and direct-port testing; legacy workloads must never bypass boundaries.
6. Strip client-supplied headers, authenticate the gateway peer, use signed/verified delegated context with the right audience; never treat raw headers as authority.
7. **No.** `Stock-S91` belongs to `nova`; mesh route allow does not prove An may update `nova` stock. The backend must DENY.
8. Mesh PEP evaluates **`orders→inventory` route**; application PEP evaluates **service action, user actor, stock object, and real tenant**, plus state/transactions.
9. Debug ports may lack L7 path policies applied to the main port; inventory all listeners and test direct IP/alternate ports.
10. Proxies could forward protected requests whenever the PDP cannot verify; fail closed or use separately approved workflow exceptions.
11. **No.** Effective L7 waypoint/attachment is required; L4 ztunnel does not evaluate HTTP methods/paths on its own.
12. Policies may stop selecting the new workload. Verify effective targets in rollouts/canaries and run negative tests after label changes.
13. Do not promise it blindly. Define propagation/cache/active-session SLAs, emergency revocation runbooks, and backend defense-in-depth.
14. User JWTs need issuer/audience/expiry verification, exact actor/delegation, and business grants; self-declared headers are insufficient.
15. `payments-api` must reject wrong-audience tokens despite a shared issuer; narrow-scoped token exchange may be needed.
16. Execute zero business actions, return a safe error (403/404 or per API contract), and audit both decisions separately.
17. Conditional update/transaction by **ID + tenant + version**, plus appropriate authz freshness mechanisms when grants change.
18. **No.** Already-transmitted bytes cannot be recalled via error statuses. Authorization and field projection must occur before protected streaming.
19. Source service principal, target, method/path, policy version, mesh decision/enforcement, user actor/delegation, resource tenant, business decision, and DB outcome.
20. Test **unapproved peers**, other namespaces, direct Pod IPs, no-sidecar, debug ports, different methods/paths, wrong audiences, forged identity headers, `ext_authz` outages, missing waypoints, selector drift, known cross-tenant stock IDs, revocation races, and real business side effects.

## 19. Service mesh authorization implementation checklist

### 19.1. Identity and trust boundaries

- [ ] Workloads have explicit service identities, never relying on IPs/DNS/self-declared headers.
- [ ] mTLS/trust domains/certificate validation configured properly for protected traffic.
- [ ] ServiceAccounts, workload attestation, and deployment permissions are protected.
- [ ] Staging identities are never accepted automatically as production.
- [ ] Namespace/service-account/certificate identities map to authoritative policies.
- [ ] Tokens/JWTs verify issuer, audience, expiry, token type, signature, or introspection.
- [ ] Peer authentication is never equated with business authorization.
- [ ] Tokens for service A's audience are never forwarded to service B without an appropriate delegation mechanism.
- [ ] Caller identity and user/delegated actor stay separated in contexts and audits.
- [ ] Gateways strip client-supplied identity headers and block backend bypasses.

### 19.2. Mesh PEP coverage and policies

- [ ] Inventory all workloads, namespaces, routes, ports, protocols, and admin/debug listeners.
- [ ] Destination inbound PEPs genuinely sit on all protected paths.
- [ ] Mesh enrollment/sidecar injection or ambient enrollment is verified.
- [ ] Block direct Pod IP/alternate port, non-mesh clients, and unauthorized cross-cluster paths.
- [ ] Policies cleanly separate **L4 connection** from **L7 method/path**.
- [ ] In ambient mode, HTTP policies attach to proper waypoints with real L7 enforcement.
- [ ] Policies target active workload selectors/`targetRef`/Gateways/namespaces accurately.
- [ ] Default deny applies across the right scope with least-privilege allow rules.
- [ ] Never grant blanket ALLOW across namespaces/services/methods unnecessarily.
- [ ] Verify effective combining of ALLOW/DENY/CUSTOM and exceptions in your specific product.
- [ ] Attach explicit DENYs for dangerous actions where required by policy.
- [ ] HTTP canonicalization/path rewrites/ports/protocols tested with raw requests.
- [ ] gRPC, WebSockets, opaque TCP, and long-lived streams have dedicated threat models.
- [ ] Health/metrics are never widened into public debug/admin access.
- [ ] Egress and ingress policies together protect destinations, not just source outbound denies.

### 19.3. Business authorization and data protection

- [ ] Backend PEPs verify user/service actions on real resources and exact tenants.
- [ ] RBAC/ABAC/ACL/ReBAC and mandatory DENYs follow business semantics.
- [ ] Delegations bind issuer/audience/action/tenant/resource/caller.
- [ ] Prevent confused deputy: a service's route grant cannot substitute for user grants.
- [ ] Never take `ownerId`/`tenantId`/`authorized=true` from clients as decision inputs.
- [ ] Data field projections block unauthorized private/sensitive attributes.
- [ ] Mutations use conditional transactions, versioning/idempotency, and authorization freshness.
- [ ] Databases, brokers, object storage, KMS, and secrets access have separate permission layers.
- [ ] Batch/async jobs and streams never exceed runtime grants or valid delegated scopes.
- [ ] Default deny/fail closed when policy is unknown or PIP/PDP cannot evaluate.

### 19.4. Operations, auditing, and testing

- [ ] Policies are reviewed/approved as security code; control-plane IAM/RBAC is not over-privileged.
- [ ] Rollouts use canary/staging with rollback plans that never reopen dangerous wildcard grants.
- [ ] Reconcile desired policies against effective proxy configs, workloads, and mesh enrollment.
- [ ] Version/propagation metrics and emergency revocation runbooks follow real SLAs.
- [ ] External PDP timeouts/errors never turn into PERMIT for protected actions.
- [ ] Never log raw JWTs/private keys/headers containing secrets; audits have restricted access.
- [ ] Audits capture source/destination/action/route, mesh policy, decision, and enforcement.
- [ ] Business audits separate user actor, tenant/resource, business decision, and transaction outcome.
- [ ] Negative tests use real workload credentials to check unauthorized sources, methods, paths, and ports.
- [ ] Negative tests check known cross-tenant object IDs, wrong-audience delegated tokens, and policy outages.
- [ ] Test direct IPs, alternate ports, non-mesh workloads, missing waypoints, and selector drift.
- [ ] Test revocations mid-session/stream and between PDP check and DB commit.
- [ ] Test that DENY leads to **zero protected data or business side effects**, not just returning HTTP 403.
- [ ] Monitor unusual calls, overbroad ALLOWs, policy drift, and authz enforcement mismatches.
- [ ] Periodically review privilege creep across service-to-service grants and policy exceptions.

## Key takeaway

**Service mesh authorization protects who may call which service over connections or requests, yet does not decide who may operate on which business data.** mTLS/SPIFFE prove **workload identity**; mesh policies and L4/L7 PEPs restrict **service-to-service access**; **application authorization** must still verify user principals or delegated actors, actions, real resources, tenants, ABAC, and deny rules before returning data or committing mutations.

To achieve **least privilege and fail closed**, you need default-deny policies with verified coverage, accurate proxy/waypoint targeting, network bypass prevention, safe `ext_authz` outage handling, post-rollout effective-policy verification, SLA-aligned revocation/stream/cache management, and direct negative testing. **Mesh PERMIT is not business PERMIT**; only when all mandatory checkpoints return PERMIT and transaction state is valid may a microservice execute a protected action.
