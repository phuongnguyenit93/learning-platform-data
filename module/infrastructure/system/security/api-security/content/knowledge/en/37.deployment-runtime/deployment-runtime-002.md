# API Gateway, Service Mesh, and Network Policy

A production API rarely consists of just a single application receiving requests directly from the Internet. Traffic may pass through a CDN, load balancer, API gateway, ingress controller, service mesh sidecar, or proxy node before reaching the business service. Services also call one another over internal networks, message brokers, or egress gateways. Each layer can authenticate callers, encrypt connections, throttle traffic, or enforce policies; however, if these layers lack clear trust boundaries, attackers can take alternate paths to bypass controls.

An **API gateway** manages incoming traffic and typically serves as the policy enforcement point for north-south traffic. A **service mesh** manages service-to-service communication, usually focusing on east-west traffic, workload identity, mTLS, routing, and telemetry. A **network policy** restricts which workloads can connect to which workloads/ports at the network layer. These three mechanisms complement one another, but none of them replaces authentication, function/object authorization, or validation within the application itself.

Within `SECURITY_API_SECURITY`, security must be designed by endpoint, object, and business flow across the entire request path. The gateway can validate tokens and reject invalid requests; the mesh can verify workload identities; network policies can restrict connections. The target service must still verify the caller, tenant, permissions, and business invariants before reading or modifying data.

## 1. Roles and Boundaries of Each Layer

| Layer | Primary scope | Controls typically placed here | Should not be treated as |
|---|---|---|---|
| CDN/WAF/edge | Internet traffic before the gateway | DDoS mitigation, edge TLS, coarse filtering, bot/rule signals | The sole place authenticating users or checking object permissions |
| API gateway/ingress | North-south API traffic | Routing, TLS, token validation, coarse authorization, rate limits, body/header limits, request logging | A replacement for in-service authorization |
| Service mesh | East-west service traffic | Workload identity, mTLS, service-to-service authorization, retries/timeouts, telemetry | Proof that the end user has permission on an object |
| Network policy/firewall | Connections between network endpoints/workloads | Source/destination/port/protocol allowlists, segmentation, egress restrictions | Inspection of JSON fields, business rules, or user permissions |
| Application/service | Endpoints and business operations | Authentication context validation, function/object/field authorization, validation, transactions, auditing | Able to trust any header sent by proxies or clients |

### 1.1. North-south and east-west traffic

- **North-south** is traffic entering the system from clients/Internet or leaving the system to external destinations. API gateways typically manage public routes, authentication entry points, rate limits, and edge contracts.
- **East-west** is traffic between services within the system. Service meshes and network policies typically manage workload identity, encryption, and segmentation.

A request may traverse multiple layers:

~~~mermaid
flowchart LR
    C[Browser / Partner] --> E[Edge / WAF]
    E --> G[API Gateway]
    G --> M[Service Mesh Proxy]
    M --> A[Orders API]
    A --> P[Payments Service]
    A --> D[(Orders Database)]
    P --> X[External Provider]
    N[Network Policy] -. constrains .-> G
    N -. constrains .-> A
    N -. constrains .-> P
~~~

The diagram illustrates conceptual control layers. Actual deployments may place the gateway inside the mesh, use the mesh's ingress gateway, or involve multiple proxies. Diagram the actual running traffic path to understand where policies are enforced and whether any bypass paths exist.

### 1.2. Defense in depth requires consistent policies

Multiple control layers do not mean each layer defines a different set of permissions independently. If the gateway allows `POST /payments` and the mesh allows the workload to call the payment service, but the service fails to check tenant/object ownership, requests can still cause cross-tenant access. Conversely, if the gateway blocks legitimate requests due to misconfiguration, availability suffers even when application policies are right.

Define a unified policy model, then assign each layer to enforce the appropriate part:

- The gateway identifies client/API entry points and enforces coarse-grained policies.
- The mesh identifies caller workloads and protects service-to-service channels.
- Network policies restrict the ability to open connections.
- Services verify principals/delegation and decide permissions on functions/objects/fields.

## 2. Designing a Secure API Gateway

An API gateway is a useful centralization point for public and partner traffic. It can enforce shared controls, though gateway configuration itself is also part of the attack surface.

### 2.1. Route allowlist and method policy

Only publish necessary routes. Each route should have:

- Explicit hostname and path template.
- Supported HTTP methods.
- Target backend service/cluster.
- Appropriate authentication scheme and token audience.
- Rate limit/quota class.
- Request/response size limits and timeouts.
- Owner, API version, and lifecycle state.
- Logging/audit requirements.

Avoid overly broad wildcard routes that forward unknown paths to a shared backend. Undeclared routes should be rejected rather than automatically falling back to another service. Unsupported methods should return an appropriate response and must not be rewritten into sensitive methods.

### 2.2. Authentication at the gateway

The gateway can validate JWTs or opaque tokens before forwarding requests:

- Only trust configured issuers.
- Verify signatures using keys/algorithms on an allowlist.
- Check `aud` intended for the API/resource server.
- Check `exp`, `nbf`, and clock skew per policy.
- Verify token type and required claims.
- Handle key rotation and key revocation.
- Do not log tokens or `Authorization` headers.

If the gateway validates a token and forwards the request to a backend, the backend needs to know the gateway identity and trust model. Two common models exist:

1. The backend re-verifies the access token/delegation token.
2. The gateway passes identity context over a strongly authenticated channel, and the backend only trusts that context when the request originates from a verified gateway identity.

Never trust `X-Authenticated-User`, `X-User-Role`, `X-Tenant-Id`, or `X-Authz-Decision` headers if callers can supply them directly. The gateway must strip client-provided headers with the same names before generating internal values. The backend must block direct access or verify gateway/workload identity so headers cannot be spoofed via another path.

### 2.3. Coarse-grained authorization at the gateway

The gateway can check scopes or roles at the route level, such as `reports:read` to call a group of reporting endpoints. This reduces invalid traffic and enforces broad policies. However, a route scope does not prove the caller has permission on a specific report, specific customer, or specific field.

For example, the gateway may allow a user with `orders:read` to call `GET /v1/orders/{id}`. The orders service must still load the order within the principal's tenant and verify object authorization. Do not place complex ownership logic solely in the gateway if the backend can be reached from another route.

### 2.4. Request limits and protocol normalization

The gateway should enforce limits on:

- Header count and header size.
- Request body size per route.
- Upload/download size.
- URL/path/query length.
- Request timeout and idle timeout.
- Concurrent requests and connection counts.
- Batch size and pagination parameters where definable.

The gateway and backend must agree on how paths, headers, and HTTP framing are parsed. Test duplicate headers, encoded path separators, trailing slashes, method overrides, and `Content-Length`/`Transfer-Encoding` handling against the actual stack. If the gateway inspects one representation while the backend interprets another, request smuggling or route bypasses can occur.

### 2.5. Rate limiting at the gateway

The gateway is well positioned to stop bursts before requests consume application resources. Limits can be keyed by client ID, API key ID, principal, tenant, route, or IP depending on identity trustworthiness.

- Prefer authenticated identities for client/user/tenant quotas.
- Use IP as a secondary signal, since NAT/CGNAT can aggregate many users.
- Separate rate limits for expensive endpoints from lightweight read endpoints.
- Combine rate limits, concurrency, payload/query complexity, and long-term quotas.
- Return `429` and `Retry-After` per contract where appropriate.
- Do not allow clients to mint new keys or alter headers to evade tenant-level budgets.

Gateway rate limits do not replace hard limits inside services/workers. Async jobs, internal calls, or alternate paths may not traverse the same gateway.

## 3. TLS Termination and Protecting Connections Across Multiple Hops

TLS at the edge only protects the connection between the client and the TLS termination point. If the gateway forwards requests over the internal network using HTTP, data can be read/modified in transit and workload identity is not verified by TLS.

Questions to answer:

- Does TLS terminate at the CDN, load balancer, gateway, or application?
- Is traffic encrypted from the edge to the gateway/backend?
- Does east-west traffic use mTLS?
- How are certificates issued, rotated, and revoked?
- Do services verify hostnames/SANs and trust chains?
- Are there any plaintext paths or auxiliary ports?

### 3.1. TLS at the edge

Use modern TLS, valid certificates, and cipher/protocol settings matching organizational baselines. Redirecting HTTP to HTTPS can be helpful for browsers, but sensitive API endpoints should prefer exposing HTTPS only; never process credentials over plaintext before redirecting.

### 3.2. TLS between gateway and backend

If the gateway and backend run on different hosts/containers, use TLS or mTLS according to the threat model. If the backend only accepts traffic from the gateway, restrict the network path and verify the gateway identity. Do not assume a private subnet is safe enough to transmit tokens or sensitive data in plaintext.

### 3.3. mTLS in a service mesh

mTLS authenticates workloads at the connection layer and encrypts east-west traffic. A service mesh can issue short-lived certificates for workload identities and rotate them automatically. Verify:

- Which service accounts/workloads are bound to which identities.
- Trust domains and namespace mappings.
- Certificate issuance, rotation, and revocation.
- Whether any workloads are unexpectedly running in plaintext/permissive mode.
- Whether proxy traffic can be bypassed via host networking, port exclusions, or special configurations.

mTLS proves a workload holds an identity on the connection side; it does not prove the end user is permitted to view an object. If service A calls service B on behalf of a user, appropriate delegation context or user tokens are required, and B must enforce authorization per contract.

## 4. Service Mesh: Workload Identity and Service Authorization

A service mesh typically provides a data plane proxy and a control plane managing certificates, routing, telemetry, and policies. Product names and implementations vary, but the trust model must be explicit.

### 4.1. Workload identity

Each workload should have a distinct identity, typically tied to a service account, namespace, trust domain, or SPIFFE ID. Do not use a single shared identity for all services if they have different privileges.

Conceptual identity examples:

~~~text
spiffe://prod.example/ns/orders/sa/orders-api
spiffe://prod.example/ns/payments/sa/payments-api
spiffe://prod.example/ns/reporting/sa/report-worker
~~~

Identities must reflect actual workloads, be issued by a trusted control plane, and have managed lifecycles. Do not take a service name from a caller-supplied header to determine workload identity.

### 4.2. Authorization by source workload, destination, and operation

Mesh policies can restrict:

- Which workloads may call which services.
- Which namespaces/service accounts may call which ports.
- Which HTTP methods/paths may be invoked when the mesh supports L7 authorization.
- Which JWT claims are required if the mesh validates tokens.

Example policy: only `orders-api` may call `payments-service` on the create-payment route; `report-worker` may only call reporting read endpoints. Even when the mesh permits the connection, the payments service must still verify user/tenant permissions, payment state, and amount/business rules.

### 4.3. Do not equate namespace with authorization

A namespace can serve as an organizational/deployment boundary, but it does not automatically prove all workloads within the namespace share the same trust level. A single namespace may contain multiple different service accounts and workloads. Use specific workload identities and least-privilege policies; avoid broad rules like "any pod in this namespace may call any service."

### 4.4. Fail-closed and failure behavior

If the mesh proxy or policy control plane fails, define data plane behavior. Never allow policy enforcement to fall back to allow-all when the control plane loses connectivity. Already-issued certificates may remain valid for a designed window; new policies might not yet propagate. Understand:

- How does the proxy behave when it cannot fetch updated policies?
- Do workloads continue using expired certificates?
- Is there a permissive/strict TLS mode?
- Are policy updates atomic?
- Do proxy restarts or injection failures open bypass paths?

For sensitive services, choose failure modes that do not grant access when callers cannot be verified. Test control plane outages, certificate rotation, and pod restarts.

## 5. Network Policy and Segmentation

Network policies restrict which workloads can open connections to which workloads over specific protocols/ports. This layer reduces lateral movement after a service is compromised.

Network policies typically operate at L3/L4 (IP, protocol, port). They do not know which user is logged in, which object ID appears in a JSON request, or whether an action is valid in a workflow. Therefore, network allow does not equal application allow.

### 5.1. Default deny and allowlists

A common strategy:

1. Start with default policies blocking ingress/egress for a namespace or workload group.
2. Allow ingress from gateway/mesh identities or required workloads.
3. Allow egress to specific DNS, databases, brokers, and downstream dependencies.
4. Keep the management plane isolated.
5. Verify policy enforcement by the CNI/network platform.

Default deny exposes undeclared dependencies. Inventory them first and roll out in a controlled manner to avoid accidentally breaking services.

### 5.2. Kubernetes NetworkPolicy example

The following policy illustrates blocking default ingress for pods in the `orders` namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-default-deny-ingress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

Then allow ingress from gateway workloads in the `edge` namespace to pods labeled `app: orders-api`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-edge-to-orders
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Within a single peer item, `namespaceSelector` and `podSelector` are combined (AND): pods labeled `app: gateway` in namespace `edge`. If written as two separate items in the `from` list, they act as two alternatives (OR), which can unintentionally widen access.

This is an illustrative example. Check actual labels, namespace labels, container ports, CNI, and other policies. Kubernetes `NetworkPolicy` has additive allowlist semantics across applicable policies; multiple policies can combine allowed rules. Not every CNI supports all extended features identically.

### 5.3. Egress policy

Blocking egress by default helps limit a compromised service's ability to call metadata endpoints, arbitrary databases, or the Internet. Then open only required dependencies:

- Configured DNS resolvers.
- Specific database/broker endpoints and ports.
- Required internal services.
- Egress gateways or proxies for external APIs.

Egress policies must account for DNS, IPv4/IPv6, service discovery, node-local DNS, and CNI behavior. Allowing all egress merely because a service needs to call one provider largely defeats segmentation. Use an egress proxy or gateway to enforce hostname policies and SSRF controls at higher layers.

### 5.4. NetworkPolicy is not a full firewall

Standard Kubernetes `NetworkPolicy` typically only supports selecting pods/namespaces/IP blocks and ports/protocols with allow semantics; it lacks prioritized deny rules provided by many commercial firewalls. Policies are enforced by the CNI; if the CNI does not support or enforce them, the existence of a manifest does not prove traffic is blocked.

`NetworkPolicy` also does not replace host firewalls, cloud security groups, gateway ACLs, or application authorization. Test from actual network zones and inspect CNI flow logs/telemetry.

## 6. Designing Canonical Paths and Preventing Gateway Bypass

A backend should only receive traffic from defined sources. If a service can be called directly from the Internet or untrusted workloads, attackers can bypass gateway rate limits, authentication, or request validation.

Verify:

- Backend services do not have unintended public LoadBalancers/NodePorts.
- Firewalls/security groups only open required gateway/mesh ingress sources.
- Internal DNS does not resolve publicly unless intended.
- Direct pod/service IPs cannot be reached from unauthorized network zones.
- Backends still validate tokens/workload identities and authorization.
- The gateway strips client-sent identity headers and constructs fresh context.
- No auxiliary routes, debug ports, or management ports open wider access paths.

### 6.1. Gateway identity to backend

If the backend trusts headers generated by the gateway, ensure:

1. Connections to the backend arrive only from verified gateway identities.
2. The gateway strips any client-sent headers with the same names.
3. The gateway creates new headers from verified tokens rather than copying unverified claims.
4. Headers cannot be overwritten by subsequent proxy hops.
5. The backend only accepts those headers over defined trust channels.
6. Direct backend requests with spoofed headers are tested to confirm they are blocked.

In multi-hop systems, document which proxies are trusted and how `Forwarded`/`X-Forwarded-*` are handled. Do not use `X-Forwarded-For` from Internet clients to determine source IP if an edge proxy has not overwritten/normalized the header.

### 6.2. Do not trust arbitrary Host and forwarded headers

`Host` headers, forwarded host/proto, and path rewrites can affect redirect URLs, tenant routing, callback URLs, or absolute links. Only trust values from configured proxies; validate allowed hosts and schemes. Never construct password reset links or callback destinations from an arbitrary `Host` header.

## 7. SSRF and Egress Control

A service can suffer SSRF when accepting a user-supplied URL and connecting to it directly. Network policies and egress gateways reduce blast radius, but the application still needs URL validation and DNS/IP validation.

Coordinated controls:

- Allow only necessary schemes, typically HTTPS.
- Parse URLs with standard libraries and canonicalize hostnames.
- Block loopback, private, link-local, metadata, multicast, and reserved IPs.
- Resolve both A/AAAA records and address DNS rebinding/TOCTOU.
- Disable automatic redirects or validate every hop.
- Pin verified destinations or use an SSRF-safe egress proxy.
- Block metadata IPs and administrative subnets at the network layer.
- Do not forward internal `Authorization`/cookies to external destinations.
- Bound connect/read/total timeouts, response sizes, and redirect counts.

IP-based egress allowlists may not work well for providers using CDNs or dynamic IPs. Use an egress proxy that understands hostnames/TLS SNI and domain policies, combined with certificate validation. Do not open full Internet egress just because a service has a URL-fetching feature.

## 8. Retries, Timeouts, and Circuit Breakers Across Gateway/Mesh

Gateways and meshes can automatically retry requests on timeouts or transient errors. If retries do not understand business semantics, a `POST` operation can create duplicate payments/orders even though the client sent it only once.

### 8.1. Only retry safe operations

- Automatic retries fit idempotent requests or operations carrying idempotency keys.
- Do not retry `POST` requests with side effects unless deduplication/idempotency semantics are in place.
- Bound retry counts and overall deadlines.
- Use backoff/jitter to avoid retry storms.
- Do not retry 401, 403, validation, or business conflict errors as if they were network failures.
- Decide whether retries happen at the client, gateway, or mesh; retrying at multiple layers multiplies attempts.

For example, 3 client retries, 2 gateway retries, and 2 mesh retries can multiply into many attempts for a single operation. Calculate end-to-end retry budgets and log attempt/correlation IDs.

### 8.2. Timeout budgets

Total downstream timeouts must be less than or equal to the remaining deadline of the original request. Setting independent timeouts at every hop without coordination can leave workers running after the client has timed out. For async jobs, return an operation ID and manage the lifecycle rather than holding synchronous connections open too long.

### 8.3. Circuit breakers are not authorization fallbacks

When a dependency fails, a circuit breaker can stop sending requests to protect the system. Never let a circuit breaker cause authorization to fail open. If a policy engine or identity verifier is unavailable, sensitive actions must be denied or placed into an approved safe degraded mode.

## 9. Policy Consistency and Configuration as Code

Gateway routes, mesh authorization, and network policies often live in separate repositories or pipelines. Drift between configurations can create vulnerabilities.

Manage:

- Owners and versions for each policy.
- Mandatory reviews for public routes, wildcards, allow-all rules, and policy exceptions.
- GitOps/IaC or audited deployment workflows.
- Policy validation/linting before applying.
- Diffs and approvals for security-sensitive changes.
- Clear rollback versions.
- Drift detection between desired state and runtime state.
- Expirations for temporary exceptions.

Avoid configurations such as:

- Wildcard gateway routes forwarding all paths to an admin backend.
- Mesh authorization allowing any principal in a namespace.
- Permissive TLS lingering after migration.
- Network policies opening all ingress/egress to handle a temporary incident.
- Identity headers trusted on every listener.
- Exceptions without owners or expiration dates.

### 9.1. Policy precedence

Each platform has different semantics when multiple policies apply: allowlist union, explicit deny precedence, default deny, or policy hierarchy. Do not assume all gateways, meshes, and CNIs evaluate rules identically. Document precedence and test policy combinations, especially when adding a new allow rule.

### 9.2. Canary and rollout

When migrating from permissive to strict mTLS or default-deny network policies:

1. Inventory actual dependencies and traffic.
2. Run audit/dry-run mode if supported by the platform.
3. Create minimal allowlist policies.
4. Test positive and negative paths.
5. Roll out by canary namespace/service.
6. Monitor denied flows, latency, and error rates.
7. Enforce strict mode.
8. Remove temporary exceptions upon expiration.

Do not leave audit-only mode running indefinitely, and do not treat "would deny" logs as proof that enforcement is active.

## 10. Observability and Auditing Across Layers

Telemetry should show which layers a request traversed, which identity was verified, and which policies made decisions.

### 10.1. Gateway telemetry

Record route template, method, verified client ID/key ID, status, latency, upstream cluster, rate-limit decision, and request ID. Do not log tokens, cookies, API key secrets, or raw bodies containing PII.

### 10.2. Mesh telemetry

Record source/destination workload identity, namespace/service account, mTLS status, authorization decision, response code, retry count, and latency. Do not use caller-supplied workload names or trace headers as identity.

### 10.3. Network telemetry

Flow logs can report source/destination IPs, ports, protocols, and allow/deny verdicts. Use them to detect workloads calling undeclared dependencies, anomalous egress, or traffic to metadata/private subnets. Map IPs to workloads at the time of observation because pod IPs can change.

### 10.4. Application audit

Services must still record actor/subject, tenant, action, object reference, decision, and operation ID per audit policy. Gateway/mesh logs do not replace business auditing: a successful mTLS connection does not prove a user is permitted to refund a payment.

## 11. Testing Gateway, Mesh, and Network Policy

Testing must verify both allowed traffic and blocked traffic, while checking for bypass paths.

| Category | Scenario | Expected outcome |
|---|---|---|
| Gateway route | Undeclared path/method | Rejected, no fallback to backend |
| Gateway authentication | Token with wrong issuer/audience/signature | Rejected before business handler |
| Gateway headers | Client sends `X-User-Role`/`X-Tenant-Id` | Headers stripped; no spoofed identity created |
| Gateway bypass | Direct backend call from unauthorized zone | Blocked by network or backend authenticates caller |
| Object authorization | Valid token but object in another tenant | Denied by service |
| mTLS | Workload lacks trusted certificate | Connection rejected |
| Mesh authorization | Valid workload calls disallowed service/port | Denied |
| Mesh policy outage | Control plane loses connectivity | Data plane does not switch to allow-all |
| Network ingress | Disallowed pod connects to backend | Flow blocked |
| Network egress | Service tries calling metadata/private subnet | Egress blocked |
| DNS/IPv6 | Egress via AAAA or DNS rebinding | Does not bypass destination policy |
| Retry | Non-idempotent `POST` hits timeout | Does not create duplicate side effects |
| Timeout | Downstream exceeds deadline | Request/job stops within budget |
| Management port | Anonymous access to metrics/config/dumps | Blocked or returns only minimal policy-allowed info |
| Policy drift | Runtime config differs from desired state | Alert/finding generated |
| CORS/OPTIONS | Preflight and business `OPTIONS` | CORS handled properly; business routes stay protected |

### 11.1. Testing from multiple network zones

Test from an Internet test zone, gateway zone, application namespace, same-namespace workload, cross-namespace workload, and management network. Results must match intended flows. Do not test only from inside the cluster, as that perspective may be overly trusted.

### 11.2. Verifying workload identity

Test the right service account, a different service account in the same namespace, a workload from another namespace, and a workload without sidecar/mesh enrollment. Verify the actual certificate principal, not just pod labels. Also test during pod restarts and certificate rotations.

### 11.3. Verifying policy at runtime

Correct manifests do not prove policies are enforced. Check CNI/mesh status, proxy configurations, flow logs, denied counters, and live connections. For `NetworkPolicy`, verify CNI enforcement support; for meshes, verify proxy injection/ambient enrollment and ensure no port bypasses exist.

## 12. Design Example Across a Business Flow

Suppose a browser calls `POST /v1/orders/{id}/refund`:

1. The edge accepts only HTTPS and applies DDoS/WAF policies.
2. The API gateway matches the exact route/method, verifies JWT issuer/audience/signature/expiry, and applies coarse scope `orders:refund` and rate limits.
3. The gateway strips client-sent identity headers and forwards the request to the orders service over mTLS.
4. The mesh verifies the gateway workload and permits calling the orders service on the required route.
5. Network policies allow only the gateway/approved workloads to connect to the orders service; only the orders service may call the payments service.
6. The orders service verifies the principal/delegation, tenant, and permissions on the specific order.
7. The service checks order state, amount, idempotency key, and business invariants.
8. The orders service calls the payments service using its workload identity; the payments service verifies the caller and operation/permission context.
9. Database transactions, outbox, and audit record the state; retries are controlled.
10. The response travels back through the mesh/gateway, with error mapping leaking no sensitive data.

If the gateway permits the route but the service omits object ownership checks, tenant A can refund tenant B's order. If the mesh lets every workload in the namespace call payments, a compromised workload can trigger unintended payment actions. If network policies allow unrestricted egress, a service with an SSRF bug can connect to metadata/private destinations. Each layer addresses a distinct risk.

## 13. Common Deployment Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Gateway is the only layer checking permissions | Direct backend calls or alternate routes bypass policies | Services enforce function/object authorization themselves |
| Trusting any header from the gateway | Spoofed headers forge principals or tenants | Strip/recreate headers and verify gateway identity |
| Treating private networks as trusted | Compromised workloads call sensitive services | Workload identity, mTLS, and least privilege |
| Single shared service account | Cannot differentiate permissions between workloads | Distinct identity per workload |
| Indefinite permissive mTLS | Workloads without identities can still connect | Strict mode, migration deadlines, and drift alerts |
| NetworkPolicy with only default deny ingress | Egress can still reach Internet/metadata | Evaluate and enforce egress policies |
| CNI does not enforce NetworkPolicy | Manifests exist but traffic is not blocked | Verify CNI and test at runtime |
| Overly broad namespace rules | Unrelated workloads can call services | Select specific service accounts/workloads |
| Blind gateway/mesh `POST` retries | Duplicate payments/orders | Idempotency keys and retry budgets |
| Egress allowing all of the Internet | SSRF can reach arbitrary destinations | Egress proxy, IP policies, and application validation |
| Not testing direct backend paths | Gateway bypasses go unnoticed | Test from multiple network zones |
| Undetected policy drift | Runtime diverges from desired security state | IaC/GitOps, auditing, and drift detection |

## 14. Review Checklist for Gateway, Service Mesh, and Network Policy

- [ ] Actual north-south and east-west traffic paths are diagrammed.
- [ ] Each gateway route has an owner, method, backend, auth policy, limits, and lifecycle.
- [ ] Unknown routes/methods are rejected; no fallback to a generic backend.
- [ ] JWT/opaque tokens are verified for issuer, audience, signature, expiry, and key lifecycle.
- [ ] Client-supplied identity headers are stripped; backends only trust context over verified channels.
- [ ] Gateway coarse authorization does not replace object/tenant/field authorization in services.
- [ ] TLS is protected across required hops; plaintext listeners are inventoried.
- [ ] Distinct workload identities and mTLS are enforced according to trust boundaries.
- [ ] Mesh authorization restricts source workload, destination, and method/path/port appropriately.
- [ ] Mesh failures do not fail open to allow-all; strict/permissive modes have lifecycles.
- [ ] Network policies have appropriate ingress and egress allowlists; CNI enforcement is verified.
- [ ] Databases, brokers, and the management plane only accept traffic from required workloads.
- [ ] Egress policies and SSRF controls block metadata, private ranges, and disallowed destinations.
- [ ] Retries, timeouts, circuit breakers, and idempotency have end-to-end budgets.
- [ ] Gateway, mesh, network, and application logs have correlation without recording secrets.
- [ ] Direct backend/gateway bypass tests are conducted across network zones.
- [ ] Tests cover workload identity, mTLS, object authorization, egress, and policy outages.
- [ ] Policies are managed as code with review, canarying, auditing, and drift detection.
- [ ] Temporary exceptions have owners, justifications, and expirations.

API gateways, service meshes, and network policies form distinct protective layers along the request path. The gateway manages entry points and broad policies; the mesh verifies workloads and secures service-to-service communication; network policies restrict connectivity at the network layer. They are effective only when the target service also verifies the principal, tenant, permissions, and business state. When traffic paths, identities, policy precedence, and failure behaviors are clearly defined, systems reduce gateway bypass, lateral movement, and SSRF blast radius while preserving accurate authorization at endpoints and objects.
