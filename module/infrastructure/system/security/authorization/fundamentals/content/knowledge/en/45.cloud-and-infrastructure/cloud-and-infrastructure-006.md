# Service Mesh Policy: Controlling Workload-to-Workload Access in Cloud Infrastructure

## 1. What Problems Does a Service Mesh Policy Solve?

In a microservices architecture, a single request often traverses multiple workloads: gateway, identity service, order service, payment service, inventory service, and database adapter. Each service may run across many pods, nodes, or regions. Relying solely on network reachability allows a workload to call another service even when business logic forbids it.

A **service mesh policy** is a set of security rules enforced in or around the communication layer between workloads, determining which workload can call which workload, over what protocol, port, method, and context. A mesh typically combines workload identity, channel encryption, L4/L7 access control, telemetry, and centralized policy management.

For example, a system has:

~~~text
frontend -> orders-api -> payments-api -> ledger-api
                         |
                         +-> fraud-api
~~~

Business requirements:

- `frontend` only calls public APIs of `orders-api`.
- `orders-api` may call `payments-api` to create charges.
- Only `payments-api` may call `ledger-api` to record entries.
- `fraud-api` only accepts risk-assessment requests from `payments-api`.
- Workloads in another tenant or namespace do not automatically inherit permissions just by sharing a cluster.

If every pod in the cluster can open TCP connections to every service, network reachability is broader than business need. If the mesh only encrypts connections without verifying the caller's identity and permissions, an encrypted connection can still be an unauthorized request.

This lesson belongs to the **Cloud and Infrastructure** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Content connects authorization by **subject – action – resource – context**, RBAC, ABAC, object-level ACLs, tenant isolation, server-side enforcement, policy management, auditing, and access testing.

After this lesson, learners can:

1. Distinguish workload identity, authentication, mTLS, and authorization in a service mesh.
2. Write policies based on source workload, destination workload, port, protocol, method, path, and context attributes.
3. Design default deny and allowlists following the principle of least privilege.
4. Distinguish service-to-service permissions from delegated end-user permissions carried on a request.
5. Apply policies at namespace/workload/gateway scopes and avoid overly broad selectors.
6. Deploy policies with versioning, rollout, auditing, observability, and testing.
7. Handle identity, certificate, sidecar/waypoint, control plane, and network partition failures without failing open outside policy.

## 2. Service Mesh in the Request Flow

A service mesh provides an infrastructure layer managing inter-service communication. Depending on architecture, this function may run inside per-pod sidecar proxies, node-level proxies, or dedicated waypoints/gateways.

~~~mermaid
flowchart LR
  A[orders-api workload] --> B[Local mesh proxy]
  B --> C[Encrypted mTLS connection]
  C --> D[Destination mesh proxy]
  D --> E[payments-api workload]
  F[Control plane] --> B
  F --> D
  F --> G[Policy distribution and identity]
  B --> H[Telemetry]
  D --> H
~~~

Common components:

- **Data plane:** proxies or components handling live traffic, enforcing mTLS, routing, and policies.
- **Control plane:** issues/distributes identities, proxy configurations, policies, and rollout status.
- **Workload:** the application/service sending or receiving requests.
- **Service identity:** identity attached to a workload, usually based on a service account and workload certificate.
- **Policy enforcement:** point that blocks requests when identity, operation, or conditions are unmet.
- **Telemetry:** logs, metrics, and traces supporting decision observability and investigation.

A service mesh can relieve individual services from implementing TLS and transport policies themselves, yet does not automatically solve all business authorization. The application still must verify user permissions on each object, field, and transaction while mesh policies govern which workload may call which service.

## 3. Separating Workload Identity, mTLS, and Authorization

These three concepts are often mistakenly conflated:

| Concept | Question | Example |
| --- | --- | --- |
| Workload identity | Which workload is connecting? | `spiffe://cluster.local/ns/orders/sa/orders-api` |
| mTLS authentication | Did both ends verify certificates/identities and establish an encrypted channel? | `orders-api` and `payments-api` verify workload certificates |
| Authorization | Is the authenticated workload permitted to perform this operation on the destination service? | `orders-api` may `POST /v1/charges` to `payments-api` |

mTLS provides mutual authentication and protects the transport channel when properly configured. **Successful mTLS does not mean every request is permitted.** A workload with a valid certificate can still call the wrong service or invoke an unauthorized operation.

Similarly, an ALLOW policy does not create a trustworthy identity on its own. If the identity source is unverified, an attacker can spoof headers or claims to match the policy.

A service-to-service request should be interpreted as:

~~~text
subject = verified workload principal
action = HTTP method / RPC method / operation
resource = destination workload + service/route
context = namespace, port, protocol, tenant/delegation, request facts
decision = ALLOW | DENY | ERROR
~~~

## 4. Workload Identity and SPIFFE-Style Principals

A common identity format is a SPIFFE ID, typically structured as:

~~~text
spiffe://<trust-domain>/ns/<namespace>/sa/<service-account>
~~~

Examples:

~~~text
spiffe://cluster.local/ns/orders/sa/orders-api
spiffe://cluster.local/ns/payments/sa/payments-api
spiffe://cluster.local/ns/ledger/sa/ledger-writer
~~~

Meaning:

- **Trust domain:** the trusted domain issuing identities.
- **Namespace:** organizational scope of the workload in the cluster.
- **Service account:** specific workload identity.
- **Certificate/SVID:** cryptographic proof binding the identity to the workload in SPIFFE-capable systems.

Do not use dynamic pod names as long-lived identities when service accounts/workload identities are appropriate. Pods can be replaced, scaled, or rescheduled; service accounts provide a stable identity across a deployment's scope.

Principles:

1. Each workload has its own service account by function.
2. Never use one high-privilege service account for all applications.
3. Never allow workloads to choose arbitrary principals via headers.
4. Restrict trust domains and trust relationships across clusters/regions.
5. Manage certificate lifecycle, rotation, expiry, and revocation.
6. Verify source identity from the proxy/mesh rather than relying on client-asserted strings.

If `orders-api` and `payments-api` share one service account, policies cannot easily distinguish the two workloads. If one pod is compromised, a broad identity widens the blast radius.

## 5. Source, Destination, Action, and Context in Mesh Policies

A policy typically describes these dimensions:

| Dimension | Example | Fact Source |
| --- | --- | --- |
| Source principal | `orders-api` workload identity | Verified certificate/identity |
| Source namespace | `orders` | Mesh-managed workload metadata |
| Destination | `payments-api` workload | Configured service/selector/target |
| Port/protocol | TCP 8080, HTTP | Listener/connection metadata |
| Operation | `POST /v1/charges` | HTTP/RPC attributes if proxy can observe |
| Context | Request principal, verified JWT claims, environment | AuthN filter, proxy attributes, or application |
| Policy scope | Namespace, workload, gateway | Deployment/policy attachment metadata |

Rule example:

~~~text
ALLOW if:
  source.principal == orders-api
  AND destination == payments-api
  AND protocol == HTTP
  AND method == POST
  AND path == /v1/charges
  AND destination.port == 8080
~~~

Not every protocol provides every attribute. Raw TCP lacks HTTP method/path. gRPC usually runs over HTTP/2 and has RPC paths, yet how operations are represented depends on proxy and configuration. A condition referencing an absent attribute must be checked against the policy engine's semantics; never guess whether a missing attribute evaluates to false or true.

## 6. Service-to-Service Policy Does Not Replace End-User Authorization

A request can carry two identities:

1. **Workload identity:** `orders-api` is the service calling `payments-api`.
2. **End-user identity:** An is the user initiating the order, passed via a verified credential or delegation.

A mesh policy may permit `orders-api` to call the charge endpoint. That does not prove An is authorized to pay from a specific account or operate on a specific order.

~~~text
Mesh authorization:
  orders-api -> payments-api /v1/charges -> ALLOW

Application authorization:
  user-An -> payment.approve -> payment-41 -> DENY
~~~

The target application must verify end-user context when business logic requires it:

- JWT signature, issuer, audience, expiry, and token type must be verified.
- Delegation must identify which service is acting on whose behalf, with what scope and lifetime.
- Never trust `X-User-Id`, `X-Tenant-Id`, or `X-Role` headers unless authenticated and protected end-to-end.
- Never use a powerful service account to bypass object-level authorization.
- Never allow intermediary services to self-escalate by altering claims or improperly re-signing tokens.

**Workload permission and user permission are two independent layers.** Both may need to pass before business side effects are executed.

## 7. Distinguishing mTLS, PeerAuthentication, RequestAuthentication, and AuthorizationPolicy

In Istio, different configuration types carry distinct responsibilities. API names and details may change across versions; always check the schema/version deployed.

| Mechanism | Role |
| --- | --- |
| PeerAuthentication | Defines how workloads accept mTLS connections from peers, e.g., STRICT/PERMISSIVE modes by scope |
| RequestAuthentication | Verifies JWT/request authentication by issuer, keys, and configuration |
| AuthorizationPolicy | Permits/denies requests based on identity, operation, and conditions |
| DestinationRule | Configures connection behavior toward destinations, including TLS mode in some setups |
| Kubernetes NetworkPolicy | Controls network reachability at the network layer, typically by pod/namespace/IP/port |

These layers complement one another:

- Enabling mTLS does not create an operation allowlist.
- Validating JWTs does not grant permissions on every endpoint.
- `AuthorizationPolicy` does not replace certificate management or token verification.
- `NetworkPolicy` can block network paths but cannot fully express per-user HTTP/RPC policies.
- TLS origination or destination configuration is not an authorization decision.

For a clear security posture, explicitly specify identity, channel security, request authentication, workload authorization, application authorization, and network reachability separately.

## 8. Example Istio AuthorizationPolicy for Service-to-Service

The following illustrative policy applies to workload `payments-api` in namespace `payments`. Only principal `orders-api` from namespace `orders` may call `POST /v1/charges` on port 8080.

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-allow-orders-create-charge
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/orders/sa/orders-api
      to:
        - operation:
            ports: ["8080"]
            methods: ["POST"]
            paths: ["/v1/charges"]
~~~

Explanation:

- The policy is placed in namespace `payments`.
- `selector` scopes which workloads receive the policy; labels must be controlled and free of unintended collisions.
- `principals` are verified workload identities, typically requiring appropriate mTLS.
- `ports`, `methods`, and `paths` constrain permitted operations.
- Other requests are not automatically permitted merely for originating from a pod in the cluster.

**This is an example using the Istio AuthorizationPolicy API;** before applying, verify API version, trust domain, namespace, labels, service ports, and behavior of the running Istio version. If traffic is raw TCP, do not add HTTP method/path conditions as if the proxy could observe them.

When an ALLOW policy applies to a workload, understand the exact policy-combining semantics of that mesh version. In Istio, actions and evaluation ordering include types like CUSTOM, DENY, ALLOW, and AUDIT; DENY/ALLOW rules follow specific semantics. Do not assume a single ALLOW policy always combines intuitively. Test permitted requests, non-matching requests, and explicitly denied requests on the actual version.

## 9. Default Deny and Per-Workload Allowlists

A secure rollout explicitly identifies which workloads may call which workloads, then grants permissions for the needed operations.

Example matrix:

| Source Workload | Destination | Operation | Outcome |
| --- | --- | --- | --- |
| `orders-api` | `payments-api` | `POST /v1/charges` | ALLOW |
| `orders-api` | `payments-api` | `GET /v1/admin/keys` | DENY |
| `frontend` | `payments-api` | `POST /v1/charges` | DENY |
| `payments-api` | `ledger-api` | `POST /v1/entries` | ALLOW |
| `orders-api` | `ledger-api` | `POST /v1/entries` | DENY |
| `fraud-api` | `payments-api` | `POST /v1/charges` | DENY if no use case |
| Workload without granted identity | `payments-api` | Any | DENY |

**Default deny** means a request is permitted only when an explicit ALLOW rule matches and all mandatory conditions are satisfied. Check actual engine semantics: some systems have a different default state when no ALLOW policy is attached to a workload. Therefore, do not assume creating one deny or allow policy in a namespace establishes a mesh-wide baseline.

A baseline policy must be deployed and tested on target workloads; policy selectors, root namespaces, `targetRefs`, and policy inheritance must be clearly understood. When changing scope, verify exactly which workloads are affected.

## 10. Policy Scope: Mesh, Namespace, Workload, and Gateway

Policies can be attached at multiple scopes:

- **Mesh/root scope:** broadly affects multiple namespaces or the entire mesh, typically requiring strict approval processes.
- **Namespace scope:** applies within a specific namespace.
- **Workload selector:** scopes to pods/workloads matching labels.
- **Gateway/waypoint target:** controls traffic at gateway points or dedicated proxies, depending on mesh and supported APIs.
- **Application scope:** fine-grained business policies inside the service.

Common risks:

1. Selector `app: api` accidentally matches multiple deployments.
2. Namespace is treated as a trust boundary while service accounts are shared.
3. Root policy applies more broadly than the author intended.
4. Target reference is unsupported by the running mesh version.
5. Labels are controlled by pipelines or unauthorized users.
6. A newly deployed workload accidentally inherits permissions from a generic selector.

In Kubernetes, labels and namespaces are part of the trust boundary. Anyone able to create pods or alter labels can influence workload selection; use RBAC and admission controls to protect these attributes.

## 11. Ingress, East-West, and Egress Policies

A service mesh typically handles three traffic flows:

~~~mermaid
flowchart TD
  U[External client] --> I[Ingress gateway]
  I --> A[orders-api]
  A --> B[payments-api]
  B --> C[ledger-api]
  B --> D[External payment provider]
~~~

- **Ingress:** external traffic entering the mesh through a gateway. Must verify client identity, JWT, or mTLS per threat model, route, and application permissions.
- **East-west:** traffic between workloads inside the mesh. Requires workload identity, mTLS, and source/destination/operation allowlists.
- **Egress:** traffic from workloads to external services. Must constrain destination, DNS/host, port, TLS, and appropriate identity/credentials.

A gateway permitting requests to `orders-api` does not mean every workload in the mesh may call `orders-api`. Likewise, `orders-api` being allowed to call `payments-api` does not mean it may call arbitrary external hosts.

Never configure only ingress while ignoring east-west. Many IDOR or service-to-service privilege escalation paths occur inside the cluster because services assume internal traffic is inherently trustworthy.

## 12. TCP, HTTP, and gRPC: Policies Must Match the Protocol

| Protocol | Inspectable Attributes | Limitations |
| --- | --- | --- |
| TCP | Source identity, destination workload, port, IP/network | No HTTP path/method |
| HTTP/1.1 | Method, path, host, headers, source identity | Requires proxy to identify protocol accurately |
| HTTP/2 | Headers and operations per proxy capability | Requires understanding framework/proxy mapping |
| gRPC | Service/method path, metadata, workload identity | Requires trusted metadata controls and specific methods |
| Opaque/passthrough TLS | Connection-level attributes | Proxy cannot read end-to-end encrypted HTTP contents |

If an application uses raw TCP, policies should rely on L4 attributes such as identity and port. Do not add `methods: POST` or `paths` and assume TCP requests are controlled at L7.

For gRPC, a method may be represented as an HTTP/2 path like `/package.Service/Method`, yet you must verify that the proxy actually sees that path and the policy engine supports the corresponding matcher. Client-supplied metadata is not itself an authenticated identity.

Test the actual protocol and TLS mode in a production-like environment, not just YAML syntax.

## 13. Conditions on Request Identity and JWT

Workload principal answers which service is calling. A verified JWT can supply the request principal or end-user claims if the mesh is properly configured with request authentication.

Conceptual logic example:

~~~text
ALLOW if:
  workloadPrincipal == orders-api
  AND requestPrincipal is authenticated
  AND request.claims.audience includes payments-api
  AND request.claims.scope includes payment.create
  AND request.claims.tenant == verifiedResourceTenant
~~~

Conditions:

- JWT signatures must be verified using trusted issuers/keys.
- Check issuer, audience, expiry, not-before, and token purpose.
- Read claims only after the authentication filter has verified them.
- Never use raw headers `X-User-Id` or `X-Role` as the request principal.
- Never allow workloads to alter token claims or audience themselves.
- If end-user authorization depends on ACLs/ownership/business state, the service still must call the application PDP or check in the domain layer.

Not every mesh supports the same set of JWT claim attributes or policy syntax. The condition example above is a **logical model** that must be translated into the specific engine's schema and tested in practice.

## 14. Service Accounts and Kubernetes RBAC Must Work Together

Mesh identity is usually tied to a Kubernetes ServiceAccount. If multiple workloads share the `default` service account, policies cannot distinguish them and blast radius grows.

Principles:

1. Every critical workload has its own dedicated service account.
2. Never grant Kubernetes RBAC permissions to read Secrets or create workloads unless the service requires them.
3. Restrict who can attach sensitive service accounts to pods.
4. Use admission policies to prevent inappropriate images/namespaces from using powerful identities.
5. Monitor service account token and workload certificate rotation.
6. Never treat Kubernetes RBAC and mesh `AuthorizationPolicy` as the same mechanism.

Kubernetes RBAC controls permissions to call the Kubernetes API (e.g., reading Secrets, creating Pods, modifying Deployments). Mesh policy controls traffic between workloads. A service may lack permission to read Secrets in Kubernetes yet still be allowed to call business APIs; conversely, a workload permitted to read Secrets is not automatically allowed to call every service.

Review both sides to reduce privilege escalation across control plane and data plane.

## 15. NetworkPolicy and Service Mesh Policy Complement Each Other

`NetworkPolicy` typically controls network connectivity by pod selector, namespace selector, IP block, and port (depending on CNI). Service mesh policies can control workload identity and L7 attributes.

| Control | Relevant Question |
| --- | --- |
| Kubernetes NetworkPolicy | Which pods/namespaces can open connections to which pods/ports? |
| Mesh authorization | Which workload principal can invoke which operation on a destination? |
| Application authorization | What can the user do on a specific object/field/transaction? |
| Cloud IAM | Which cloud APIs, buckets, queues, or KMS keys can the workload/identity use? |

For example, `NetworkPolicy` allows only the `orders` namespace to connect to port 8080 of `payments`; mesh policy further restricts only principal `orders-api` to call `POST /v1/charges`; application policy checks whether An has permissions on the specific payment/account.

This is defense in depth. Yet if `NetworkPolicy` is widened or mesh policy is misconfigured, the remaining layer does not automatically prove all requests safe. Test policy composition and actual traffic paths.

## 16. Multi-Tenant: A Namespace Is Not Automatically a Tenant

A Kubernetes namespace may host workloads serving multiple tenants, or a single tenant may span multiple namespaces. Never assume a namespace equals a tenant in the business model.

Clearly establish:

- Which service the workload identity represents and which trust boundary it belongs to.
- Whether tenant context is verified from tokens/memberships/resources or merely a header.
- Whether a multi-tenant service is permitted to handle all tenants or only the tenant authorized per request.
- Whether the data access layer enforces tenant scoping and object-level authorization.
- Whether egress/service-to-service calls propagate protected delegation/context.
- Policies may restrict workloads by namespace, yet the application still must authorize users/objects within the tenant.

For example, `orders-api` being allowed to call `payments-api` does not mean an Acme user can access Beta's payments. The target service must verify tenant/resource against trusted facts and enforce application authorization.

Never inject a client-supplied tenant ID into a mesh principal as if it were a workload identity. Tenant is a business attribute, whereas workload principal is a service identity; the two may relate but do not substitute for one another.

## 17. Sidecar, Ambient, and Where Enforcement Happens

In the sidecar model, a proxy sits beside each workload handling inbound/outbound traffic. In an ambient mesh, some L4 functions may run in node-level proxies while L7 policies may require waypoints or dedicated enforcement points. Exact capabilities depend on mesh, version, mode, and traffic type.

Design questions to answer:

- Which traffic actually passes through proxies?
- Do any workloads bypass the mesh or run without sidecars/waypoints?
- Are both inbound and outbound processed, or only one direction?
- Do L7 policies have an enforcement point for the target workload?
- Is mTLS identity preserved across gateways/bridges or terminated?
- Are health checks, readiness probes, and control-plane traffic handled specially?
- Are there `hostNetwork`, privileged pods, or node-local paths bypassing enforcement?

A policy existing in the control plane protects nothing if traffic bypasses the enforcement point. Verify using real traffic and telemetry, not just reading YAML.

## 18. Policy Evaluation and Combining Order

Many meshes have multiple policy types or actions. In Istio, for example, actions include CUSTOM, DENY, ALLOW, and AUDIT; evaluation semantics and ordering are part of the contract of the running version.

General principles:

- Explicit DENY must have clear meaning and scope.
- ALLOW policies must be understood per engine semantics; never assume all rules combine via OR without checking.
- CUSTOM/external authorization can invoke an external service; requires timeouts, fail behavior, and observability.
- AUDIT may record policy matches without altering decisions, depending on the engine.
- Non-matching rules, missing attributes, proxies lacking L7 metadata, and external authz errors must have defined outcomes.

**Especially for DENY rules using HTTP attributes:** in some engines/modes, absent L7 attributes on raw TCP can have surprising semantics, such as TCP requests matching missing-attribute conditions. Read documentation for your exact version and test both HTTP and TCP before deploying DENY policies using methods/paths.

Never write production policies assuming every engine uses the same combining algorithm. Write tests for:
- Only ALLOW policy present.
- Explicit DENY combined with ALLOW.
- No rule matches.
- CUSTOM service timeout.
- Both HTTP and TCP to the same destination.
- Missing source principal or JWT claim.
- AUDIT match and non-match.

## 19. External Authorization Service and Fail Behavior

Some meshes support calling an external authorization service for dynamic decisions. This helps when policies require looking up memberships, ACLs, or domain data unavailable to the proxy.

Flow:

~~~mermaid
sequenceDiagram
  participant C as Source workload
  participant P as Source/Destination proxy
  participant E as External authz service
  participant A as Destination app
  C->>P: Request + workload identity
  P->>E: Check identity, operation, attributes
  E-->>P: ALLOW / DENY / ERROR
  alt ALLOW
    P->>A: Forward request
    A-->>C: Response
  else DENY or ERROR
    P-->>C: Reject request
  end
~~~

Specify:

- Short timeout matching the latency budget.
- Behavior on authz service failure: for protected actions, typically fail closed.
- Bounded retries to avoid amplifying outages.
- Decision caching and revision/invalidation if supported by the external service.
- Authentication between proxy and authz service.
- Minimal inputs; avoid sending secrets or full bodies unnecessarily.
- Audit request ID, policy version, decision source, and latency.
- Avoid loops: the authz service calling the destination through the very policy awaiting a decision.

Never configure fail-open solely to preserve availability if doing so allows unverified workloads to call sensitive actions. If a degraded mode exists, restrict its actions, duration, and scope per approved policy.

## 20. Ingress Gateway and Identity Propagation

A gateway may terminate TLS or mTLS from clients and establish a new connection to workloads inside the mesh. When that happens, the destination may see the gateway's principal instead of the original client's principal.

Distinguish:

- **Gateway workload identity:** the gateway service calling the backend.
- **Original client identity:** the external user or workload that connected to the gateway.
- **Delegated identity:** the end-user identity verified by the gateway and forwarded as a protected token/context.

Never assume the source principal seen at the backend is the end user. When user-level policies are needed, verify JWTs or delegation tokens at a trusted point and ensure the backend verifies the token was issued for the proper audience.

Never trust `X-Forwarded-User`, `X-Authenticated-User`, or `X-Tenant-Id` if external clients can supply them and the gateway fails to strip/overwrite them with verified values. The gateway must sanitize headers, protect internal paths, and restrict which services may forward context.

## 21. Egress Policies and Permissions to Call Cloud/External Services

A compromised workload can use network egress to exfiltrate data or call external APIs. Egress policies should define which workloads can go where, via which gateway, and using which protocols/ports.

Example:

~~~text
orders-api:
  allow -> payments-api.svc.cluster.local:8080
  allow -> inventory-api.svc.cluster.local:8080
  deny  -> arbitrary internet destinations

payments-api:
  allow -> approved-payment-provider.example:443
  allow -> ledger-api.svc.cluster.local:8080
  deny  -> all other destinations by default
~~~

This describes desired policy intent, not universal syntax across all meshes. DNS resolution, SNI/hostname, IP changes, proxy modes, and external service registries must be handled properly.

Mesh egress does not replace Cloud IAM. If `payments-api` is permitted to connect to cloud storage, Cloud IAM still must constrain buckets/actions/KMS; a network allow to a storage endpoint does not grant permission to read every bucket.

## 22. Policy as Code Management and Rollout

Mesh policies are security configuration code and require a lifecycle similar to application policies:

1. Define owner, scope, workload labels, actions, and goals.
2. Validate schema/API version, selectors, principals, ports, paths, and attributes.
3. Run static linting: wildcards, overly broad namespace scopes, unmatchable rules, overly broad allows.
4. Run tests in a test cluster with real identities and real traffic.
5. Review permission changes, especially adding source principals or opening ports/paths.
6. Approve digest/version and publish per environment.
7. Canary or roll out by namespace/workload.
8. Observe denies/errors/latency and verify target workloads received the policy.
9. Maintain rollback capability and decision history.
10. Audit actor, change ID, policy version, and activation time.

GitOps manifests should carry owner and purpose annotations/metadata per internal conventions. Avoid letting multiple teams edit the same namespace policies without clear ownership.

**Policy applied** in the Kubernetes API does not always mean proxies have received the config and started enforcing it. Check control plane/proxy sync status and run smoke tests on the data plane.

## 23. Observability: Logs, Metrics, and Traces

To investigate service mesh authorization, distinguish:

- Connection failed to establish due to TLS/certificates.
- Authentication failed due to identity/JWT.
- Authorization DENY due to policy.
- External authz timeout/error.
- Request ALLOWED by mesh yet denied by application due to user/object policy.
- NetworkPolicy or routing blocked before reaching proxy.

Useful metrics:

~~~text
mesh_authorization_requests_total{destination="payments", decision="deny"}
mesh_authorization_check_duration_seconds
mesh_policy_active_version{namespace="payments"}
mesh_policy_sync_status{proxy="payments-1"}
mesh_mtls_handshake_failures_total
mesh_external_authz_errors_total
~~~

Metric names are illustrative. Avoid putting high-cardinality user IDs, tokens, full URL queries, or resource IDs into metric labels.

Audit events should contain request/trace ID, verified source principal, destination workload, action/operation, policy version, decision, and a safe reason code. Never log raw tokens, private keys, certificate private material, or sensitive bodies.

Telemetry itself must be protected: centralized logs can leak tenant or identity details if accessible to everyone. Apply separate log read permissions, retention, masking, and auditing.

## 24. Testing Service Mesh Policies

A test suite needs multiple workload identities:

~~~text
Namespaces:
  orders
  payments
  ledger
  untrusted

Service accounts:
  orders-api
  payments-api
  ledger-writer
  default

Policies:
  orders-api -> payments-api POST /v1/charges ALLOW
  payments-api -> ledger-api POST /v1/entries ALLOW
  all other paths default deny under the selected policy model
~~~

Testing matrix:

| Source | Destination/Operation | Expectation |
| --- | --- | --- |
| `orders-api` | `payments-api:8080 POST /v1/charges` | ALLOW |
| `orders-api` | `payments-api:8080 GET /v1/admin/keys` | DENY |
| `frontend` | `payments-api:8080 POST /v1/charges` | DENY |
| `payments-api` | `ledger-api:8080 POST /v1/entries` | ALLOW |
| `orders-api` | `ledger-api:8080 POST /v1/entries` | DENY |
| `default` service account | `payments-api` | DENY |
| Workload without valid mTLS identity | Protected service | Authentication failure |
| Principal from wrong namespace | `payments-api` | DENY |
| Right principal, wrong port | `payments-api` | DENY |
| Right principal, wrong method | Charge endpoint | DENY |
| Right principal, wrong path | Admin endpoint | DENY |
| Expired or wrong-audience JWT | JWT-requiring endpoint | Authentication failure |
| Right workload but end user lacks permission | Specific Payment object | Application DENY |
| Spoofed source header | Backend trusting workload principal | Does not alter verified principal |
| Policy selector matches unintended workload | Deploy/test labels | Lint/test detects overly broad scope |
| New policy not yet synced to proxy | Action with minimum version | Does not use stale policy violating contract |
| External authz timeout | Protected action | Fail closed per policy |
| TCP request hits HTTP-specific rule | Destination receiving TCP traffic | Outcome matches verified engine semantics |
| Ingress gateway forwards user context | Backend | Trusts only verified identity/token |
| Egress to non-allowlisted host | External destination | DENY |
| Workload in different namespace sharing label | Destination selector | Not unintentionally matched by policy |
| Proxy bypassed / traffic skips mesh | Protected route | Test detects bypass path |

### Invariants to Assert

~~~text
assert mTLS_identity_is_verified_before_principal_based_allow
assert workload_identity_does_not_imply_end_user_permission
assert only_declared_source_destination_operation_is_allowed
assert namespace_or_tenant_mismatch_never_bypasses_required_guard
assert unknown_or_missing_required_identity_does_not_become_allow
assert external_authz_error_fails_closed_for_protected_actions
assert policy_scope_matches_only_intended_workloads
assert policy_rollout_state_is_observable_and_versioned
assert application_object_authorization_still_runs_after_mesh_allow
~~~

Test with real traffic in a test cluster or integration environment. Validating YAML/schema is necessary, yet does not prove proxies are enforcing properly, mTLS is enabled, or requests lack bypass paths.

## 25. Failure and Operational Incident Testing

Service mesh policies must be tested when the system is not in an ideal state:

- Expired certificates, slow rotation, or inconsistent trust bundles.
- Temporary control plane disconnection.
- One proxy has not yet received the new policy.
- External authz service times out or returns malformed schema errors.
- Workload restarts and receives a different service account/identity.
- Sidecar/waypoint fails injection or traffic bypasses it.
- Label/namespace changes alter selector matching unexpectedly.
- Region partition or misconfigured multi-cluster trust.
- HTTP/2/gRPC requests misclassified as wrong protocol.
- DENY policy with conditions on attributes absent at L4.
- Gateway terminates mTLS while backend still trusts client-supplied identity headers.

Each scenario needs expected behavior, affected action scope, alerts, runbooks, and audits. Never use PERMISSIVE mode, fail-open, or wildcard allows as permanent workarounds for certificate/policy incidents if they break security guarantees.

## 26. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "With mTLS, the service is authorized" | mTLS verifies identity/channel; authorization still needs policies |
| "Same cluster means trusted" | Internal workloads can also be compromised or misconfigured |
| "Namespace is the tenant" | Namespace is an infrastructure scope; tenant is a business relationship |
| "Default service account is enough" | Shared identities break least privilege |
| "Gateway already authed so backend needs no policy" | Backend must verify delegation and object permissions |
| "Hard-to-guess UUIDs or service DNS are safe" | Knowing an address is not an authorization condition; policies are required |
| "NetworkPolicy replaces mesh authorization" | Network reachability and L7/workload identity are distinct layers |
| "Mesh ALLOW means the user is authorized" | Application still must check objects, fields, tenants, and transactions |
| "Policy applied successfully means proxies enforce it" | Must verify data-plane sync/activation |
| "If external authz errors, allow to keep availability" | Protected actions generally must fail closed |
| "An HTTP rule applies identically to TCP" | Protocol attributes and missing-attribute semantics differ |

## 27. Practice Exercise: Protecting the Payments Service

A SaaS runs on Kubernetes with these workloads:

~~~text
namespace orders:
  serviceAccount orders-api

namespace payments:
  serviceAccount payments-api

namespace ledger:
  serviceAccount ledger-writer

namespace fraud:
  serviceAccount fraud-scorer
~~~

Requirements:

1. Design separate workload identities per service, trust domain, and suitable mTLS modes.
2. Write a policy allowing only `orders-api` to call `POST /v1/charges` on `payments-api`.
3. Allow only `payments-api` to call `POST /v1/entries` on `ledger-api`.
4. Define a policy for `fraud-scorer` accepting risk-scoring requests only from `payments-api`.
5. Distinguish source principal from delegated JWT/end-user principals; do not trust raw user/tenant headers.
6. Define default deny and verify ALLOW/DENY/CUSTOM/AUDIT semantics for your mesh version.
7. Combine NetworkPolicy, Kubernetes RBAC, Cloud IAM, and application authorization.
8. Test valid identity with wrong port, method, path, tenant, ACL, or end-user permissions.
9. Simulate certificate expiry, unsynced proxy policy, external authz timeout, and traffic bypass.
10. Add auditing, metrics, canary/rollout, versioning, and rollback.

### Production Readiness Checklist for Mesh Policies

- Does every sensitive workload have its own service account/identity?
- Are mTLS and authorization configured and tested independently?
- Does the source principal come from verified certificates/identities rather than client headers?
- Do policies restrict destination, port, protocol, method, and path strictly to need?
- Do scope selectors/namespaces/targetRefs match only the intended workloads?
- Have default deny and rule-combining semantics been tested on the exact mesh version?
- Are HTTP, gRPC, TCP, and missing-attribute behaviors well understood?
- Are ingress, east-west, egress, workers, and internal routes all accounted for?
- Are tenant context and end-user delegation verified at the application layer?
- Do Kubernetes RBAC, NetworkPolicy, and Cloud IAM enforce least privilege?
- Are control plane/proxy sync, certificate rotation, and external authz errors alerted?
- Do policy changes have owner, review, version, rollout, audit, and rollback?
- Do integration tests prove no unauthorized workloads or bypass paths exist?

**Remember:** **Service mesh policies control which workload can communicate with which workload and via which operations.** Workload identity and mTLS verify source/channel; authorization policies restrict source, destination, port, method, path, and context; the application still verifies end-user permissions on objects, fields, and transactions. A secure design requires separate identities, allowlists/default deny, tenant boundaries, controlled policy rollouts, fail-closed behavior for protected actions, telemetry, and real-traffic testing.
