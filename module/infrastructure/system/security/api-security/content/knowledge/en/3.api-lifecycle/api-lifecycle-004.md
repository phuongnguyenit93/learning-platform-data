# Deployment via Gateway, Service Mesh, and Runtime Policy

API security must be enforced across multiple layers along the request path. An API gateway controls incoming traffic and routes it to the appropriate service; a service mesh authenticates, protects, and restricts communication between workloads; runtime policies apply rules directly within the application context, where the system understands the user, data, and business state. These three layers complement one another to protect endpoints, data objects, and business flows throughout API deployment and operations.

No single layer solves the entire problem on its own. A gateway can validate access tokens and enforce rate limits, but it usually does not know whether a user is authorized to modify a specific order. A service mesh can verify that a calling service is a workload with an issued identity and permit only certain communication flows, yet mTLS does not prove an end user has permission to read data. Runtime policies can check permissions per object, yet still rely on network and API-edge layers to reduce malicious traffic, protect connections, and limit resources.

## 1. Three Enforcement Layers in API Architecture

A request from the Internet to a service typically passes through a gateway, then traverses service-to-service connections managed by a service mesh. Upon reaching the application, runtime policies and business logic decide whether the request is permitted to operate on specific data.

```mermaid
flowchart LR
    C[Client] -->|HTTPS, access token| G[API Gateway]
    G -->|Route, identity context| M[Service Mesh]
    M -->|mTLS, workload identity| A[API Service]
    A --> P[Runtime Policy / Authorization]
    P --> D[(Database / Domain Data)]
    A -->|Filtered response| M
    M --> G
    G --> C
```

| Layer | Primary scope | Appropriate controls | Question answered |
| --- | --- | --- | --- |
| API gateway | System edge, north-south traffic | TLS termination, token validation, routing, quotas, rate limits, request limits, WAF, and basic schema validation | Which client is allowed to call this API and is the request allowed to enter the system? |
| Service mesh | Workload-to-workload communication, east-west traffic | Workload identity, mTLS, service allowlists, policies by namespace/service/method/path, timeouts, and telemetry | Which workload is calling which workload, over what connection, and how are they allowed to communicate? |
| Runtime policy | Endpoints, objects, and business flows | Function-level permissions, object/field-level permissions, tenant isolation, business state, validation, and data filtering | Is this principal allowed to perform this action on this specific data in the current context? |

**North-south traffic** is traffic entering the system from outside or leaving the system to the outside. **East-west traffic** is traffic between services inside the system. This boundary helps decide where to enforce policies, though not every system shares the same topology: a gateway can run inside a cluster, and a service mesh can manage both ingress gateways and internal workloads.

## 2. API Gateway: Controls at the API Edge

An API gateway is the centralized entry point for external clients or a group of APIs. The gateway typically handles TLS termination, route selection, credential validation, traffic limits, and forwarding requests to backends. Consequently, common rules can be managed consistently without duplicating all of them in every service.

### 2.1. Authentication and Request Control

For APIs using OAuth 2.0 access tokens or JWTs, the gateway can verify signatures with trusted keys, issuer, audience, expiration, and required claims. If a token is invalid or not intended for the target API, the gateway rejects the request before forwarding. The gateway can also check scopes or route-level permissions—for example, allowing only tokens with the `orders:read` scope to call `GET /api/orders`.

The gateway should enforce limits matching the API contract:

- Expose only necessary routes and HTTP methods; do not expose administrative routes or internal endpoints to the Internet.
- Limit request body sizes, headers, file uploads, batch item counts, and timeouts.
- Apply rate limits and quotas per API key, client, identity, tenant, or route; use dedicated policies for high-cost endpoints.
- Validate content types, schemas, and basic formats when supported by the gateway; reject malformed protocols or missing required fields.
- Apply WAF or anomaly-detection rules where suited to the attack surface.
- Route to the right backend version, enforce TLS to upstream if required by the architecture, and avoid writing credentials into access logs.

Checks at the gateway block unsuitable requests early, reduce backend load, and create a unified policy management point. However, a valid schema does not mean the data is valid in business terms. For example, `quantity: 3` may be a valid integer type yet still exceed available inventory; this must be checked in the application against the latest business data.

### 2.2. Authorization at the Gateway Has Limits

A gateway can check function-level permissions at the route or scope level, but it should not infer per-record permissions if it lacks trusted context and data. For `GET /api/orders/{orderId}`, a token with the `orders:read` scope only indicates the client may invoke the order-reading function. The backend must still verify whether the order belongs to the caller's user or tenant.

If the gateway forwards identity information down to the backend via headers, it must strip any identically named headers sent externally by clients before generating trusted headers itself. Never blindly accept `X-User-Id`, `X-Tenant-Id`, `X-Role`, or similar headers from the Internet. Backends must only trust identity data when the transport path and generating source are explicitly protected—such as the gateway validating the token and signing the context, or the backend verifying the token directly. In environments with multiple gateways and services, clearly define which components are allowed to issue and verify context.

### 2.3. Example Gateway Policy Configuration

The YAML snippet below is a conceptual illustration, not a schema directly applicable to every gateway product. Field names and plugin declarations must be adapted to the gateway in use.

```yaml
routes:
  - name: orders-read
    match:
      path: /api/orders
      methods: [GET]
    upstream: orders-service
    security:
      require_access_token: true
      issuer: https://identity.example.com/
      audience: orders-api
      required_scopes: [orders:read]
    limits:
      requests_per_minute: 120
      max_body_bytes: 65536
```

This illustrative policy shows three independent actions: the route accepts only published methods, the token must be verified for issuer/audience and required scopes, and traffic is capped by quota. Rate limiting must account for NAT, multiple users sharing an IP, burst traffic, and tenant needs; IP-only rate limiting can inadvertently lock out legitimate users.

## 3. Service Mesh: Protecting Workload-to-Workload Communication

When a system has many services, protecting requests solely at the gateway is not enough. Services may call one another across multiple hops, and a compromised service may attempt to access other services or data. A service mesh provides a management layer for workload communication, typically via sidecar proxies alongside workloads or an equivalent dataplane mechanism.

### 3.1. Workload Identity and mTLS

A service mesh can issue or distribute workload identities based on service accounts, namespaces, clusters, or a workload identity system. With mutual TLS (mTLS), both ends of a connection authenticate each other's certificates and encrypt traffic in transit. Strict mTLS policies prevent anonymous workloads or plaintext connections from reaching protected services.

For example, with Istio, mTLS can be required for workloads in a namespace:

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: orders
spec:
  mtls:
    mode: STRICT
```

When using this configuration, ensure legitimate workloads join the mesh and possess valid identities/certificates before enabling strict mode. The API version may vary depending on the deployed Istio version.

mTLS verifies identity at the workload level and protects the communication channel. It does not replace end-user authentication. If `checkout-service` calls `orders-service` on behalf of user Alice, the mTLS certificate proves the calling workload is `checkout-service`; it does not prove Alice is permitted to view the requested order.

### 3.2. Restricting Service-to-Service Communication

A mesh can apply allowlists by workload identity, namespace, service account, HTTP method, or path. For example, only `checkout` can call the internal order-creation endpoint; reporting services may only read published data; workloads without a need to call the Internet are prohibited from making outbound connections.

The Istio `AuthorizationPolicy` example below allows only the `checkout` workload in the `checkout` namespace to invoke `GET` on `/internal/orders/*` paths of selected services in the `orders` namespace:

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: allow-checkout-read
  namespace: orders
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/checkout/sa/checkout
      to:
        - operation:
            methods: [GET]
            paths: ["/internal/orders/*"]
```

This is a workload-identity policy. It restricts which services can call a set of endpoints, but it does not prove which user the request belongs to or whether that user owns the order. The `orders` service must still perform runtime authorization checks. Verify actual mesh-issued principals, label selectors, evaluation order, and default behavior of `ALLOW`/`DENY` policies in the deployed Istio version before applying.

### 3.3. Flow Control and Operational Reliability

Service meshes often provide or integrate operational mechanisms such as timeouts, retries, circuit breakers, connection limits, telemetry, and egress controls. These help mitigate cascading failures and abnormal resource consumption.

- Set timeouts per request type and end-to-end time budget; overly long timeouts tie up resources, while overly short timeouts break legitimate operations.
- Retry only safe or idempotent operations; retrying a payment creation command can cause duplicate side effects.
- Use circuit breakers or connection limits to keep one failing backend from bringing down the whole system.
- Restrict egress to workload needs; services that do not need Internet access should have unnecessary outbound paths blocked.
- Monitor TLS errors, workload authentication failures, policy denials, blocked egress, retries, timeouts, and abnormal inter-service traffic.

A mesh does not automatically protect all traffic if a workload sits outside the mesh, uses a bypass route, or has configuration exceptions. Inventory participating workloads, control alternative paths, and verify the actual state of the dataplane.

## 4. Runtime Policy: Decisions in the Application Context

Runtime policies are enforced when the application processes a request. This is where user identity, functional permissions, ownership relationships, tenants, resource properties, and business state can be combined to decide on a specific action.

Runtime policies can be written directly inside domain services or decoupled into a policy engine such as Open Policy Agent (OPA), Cedar, or an internal authorization decision service. Either way, the application must clearly define which input data is trusted, when the policy is invoked, and how decisions are enforced.

### 4.1. Attributes Needed in a Decision

An authorization decision usually requires three groups of information:

- **Subject:** user ID or workload ID, tenant, roles, scopes, and verified attributes.
- **Action:** e.g., `orders:read`, `orders:change-address`, `payments:refund`.
- **Resource and context:** order ID, owner ID, tenant ID, order status, sensitivity level, timestamp, and relevant business conditions.

The application must derive the subject from the verified principal, fetch resource attributes from a trusted data source, and standardize actions under a consistent convention. Never pass client-supplied `ownerId`, `tenantId`, or roles straight into policy inputs and treat them as truth.

### 4.2. Example Order-Read Authorization Policy Using OPA

The following Rego v1 policy allows a user to read an order only if they belong to the same tenant and own the order, or hold a support role with an explicitly granted read permission:

```rego
package api.orders

default allow := false

allow if {
    input.action == "orders:read"
    input.subject.tenant_id == input.resource.tenant_id
    input.subject.id == input.resource.owner_id
}

allow if {
    input.action == "orders:read"
    input.subject.tenant_id == input.resource.tenant_id
    "SUPPORT" in input.subject.roles
    input.subject.permissions[_] == "orders:read:any"
}
```

The application can send input constructed from the principal and the record loaded from the repository:

```json
{
  "subject": {
    "id": "user-42",
    "tenant_id": "tenant-a",
    "roles": ["CUSTOMER"],
    "permissions": []
  },
  "action": "orders:read",
  "resource": {
    "id": "order-100",
    "tenant_id": "tenant-a",
    "owner_id": "user-42"
  }
}
```

With this input, the policy allows access because the user belongs to the tenant and owns the order. Changing `owner_id` to `user-99` or changing the resource's tenant causes the policy to deny. This illustrative example focuses on read permission; update, cancel, or refund actions need separate rules and must check business state.

### 4.3. Policy Engines Do Not Replace Data Controls

A policy engine returns decisions based on the input the application provides. If the application passes the wrong tenant or loads resources via a query lacking tenant scoping, the policy can yield the wrong decision even when the policy expression itself is correct. Therefore:

- Load resources using queries constrained by tenant or owner where appropriate.
- Use only verified claims and resource attributes from trusted sources.
- Default to deny when a policy is missing, input is incomplete, or the policy engine cannot make a decision under a fail-closed policy.
- Define explicit behavior when the policy engine errors or times out; never silently allow sensitive requests.
- Do not cache decisions too long if permissions, resource state, or membership can change; define TTLs and cache invalidation mechanisms.
- Enforce decisions at the execution point; never let code call the policy engine and ignore the result.

For sensitive data, the runtime must also filter response fields, restrict updatable fields, and enforce business validation. Being allowed to "read an order" does not automatically permit reading every property of that order.

## 5. Passing Identity Securely Across Multiple Layers

In a flow spanning a gateway, mesh, and multiple services, distinguish **user identity** from **workload identity**:

- User identity represents the end user or client authenticated at the API edge.
- Workload identity represents the service opening a connection to another service.

A single request can carry both simultaneously. For example, the gateway authenticates Alice; `checkout-service` receives the request and uses its own workload identity to call `orders-service`; the request still needs to carry Alice's verified user context so `orders-service` can check permissions on the order.

There are several ways to propagate user context:

1. The backend re-verifies the access token and checks audience/scopes suited to the target service.
2. The gateway or an intermediary service performs token exchange to mint a token scoped to the target service's audience and least-privilege permissions.
3. A trusted component issues a signed context or equivalent protective mechanism; the receiving service must verify issuer, integrity, expiration, and usage scope.

Do not forward the original access token to every service by default. Tokens should have appropriate audience, scopes, and lifetimes; avoid placing tokens in logs, traces, or error messages. If internal headers are used, prevent external clients from spoofing them, restrict trusted issuers, and secure inter-hop connections. mTLS protects workload identity and transport channels, but does not inherently make user identity headers trustworthy.

## 6. Integrating Policies into the Deployment Lifecycle

Security policies should be managed as part of API and infrastructure changes. A deployment workflow can be broken into the following steps:

1. **API discovery and classification:** inventory routes, methods, versions, owners, sensitive data, clients, and dependencies. Mark public APIs, internal APIs, and administrative APIs.
2. **Policy design:** define identities, scopes, object/field permissions, traffic limits, allowed workload communications, egress, and audit requirements. Tie each policy to specific threat models and business flows.
3. **Policy-as-code definition:** store gateway, mesh, and runtime policies in version control; review changes, check syntax, test allow/deny cases, and record owners.
4. **Pipeline testing:** test valid/invalid tokens, cross-tenant access, unauthorized workloads, oversized requests, rate limits, and policy engine failures. Use test environments with representative data containing no real secrets.
5. **Phased rollout:** test in staging or a small group of workloads/routes; use dry-run or shadow mode if supported by the platform; compare expected decisions against actual behavior before full enforcement.
6. **Observation and tuning:** monitor denials, authentication errors, policy latency, timeouts, quotas, and user impact; roll back or fix policies through change control if false positives are detected.
7. **Rotation and revocation:** manage the lifecycle of token signing keys, workload certificates, API keys, and service permissions; revoke old identities or routes when clients/services retire.

When rolling out new policies, avoid temporary broad permission grants without expiration dates. If an exception is needed to restore service, record scope, accountable owner, rationale, and expiration time.

## 7. Testing by Layer and Along Real Paths

Testing each configuration in isolation is necessary, but not sufficient. A request must traverse the real gateway, mesh, and runtime policies in a production-like environment to uncover bugs caused by overwritten headers, wrong-audience tokens, workloads outside the mesh, or unenforced policies.

| Testing layer | Scenarios to test | Expected outcome |
|---|---|---|
| Gateway | Missing, expired, wrong issuer/audience/signature tokens; missing scopes; unpublished routes or methods | Rejected before reaching backend. |
| Gateway | Oversized request body/headers, quota breaches, or traffic bursts | Returns appropriate errors like `413` or `429`; backend does not process blocked requests. |
| Gateway context | Client sends forged `X-User-Id`, `X-Tenant-Id`, or roles | Forged headers are stripped or ignored by backend. |
| Service mesh | Workload lacks valid identity, plaintext connection when mTLS required, service calls endpoint outside allowlist | Connection or request is denied per policy. |
| Service mesh | Workload sits outside mesh or uses a bypass path | Unprotected path is detected and remediated architecturally. |
| Runtime | User A reads User B's object; Tenant A accesses Tenant B's data; user modifies forbidden field | Denied; no data leaked or state altered. |
| Runtime | Policy engine timeout, input missing attributes, or policy not loaded | Fail-closed behavior for protected operations; logs and metrics emitted. |
| End-to-end | Valid request traverses all three layers; user token and workload identity are distinguished | Request succeeds only when all three layers permit it and business rules hold. |

Verify both responses and database side effects. An API that returns `403` after already writing data before checking permissions is still a critical security flaw. For retried operations, test idempotency and ensure duplicate side effects do not occur.

## 8. Observability and Incident Handling

Each layer should produce telemetry sufficient to correlate decisions across a single request. Use correlation IDs or trace IDs spanning the gateway, mesh, and application. Do not place tokens or personal data into trace baggage without appropriate protections.

Useful operational signals:

- **Gateway:** rates of `401`, `403`, `413`, `429`; requests by route/client/tenant; reached quotas; upstream errors and token validation latency.
- **Service mesh:** mTLS errors, invalid workload identities, policy denials, blocked egress connections, retries, timeouts, circuit breakers, and inter-service latency.
- **Runtime:** allow/deny decisions by action and policy ID; policy engine errors or timeouts; cross-tenant object access attempts; validation failures; sensitive data changes.

Logs should avoid containing access tokens, API keys, passwords, secrets, sensitive payloads, or full personal data. Record policy ID/version, route template, service principal, action, outcome, and correlation ID at a level sufficient for investigation. Log access rights, retention periods, and incident handling procedures must be governed as security data.

When denial rates spike suddenly, identify the layer generating the decisions, the active policy version, and affected clients/workloads. Distinguish attacks, legitimate client changes, and misconfigurations before relaxing policies. If rolling back, revert to a known-good policy version and re-verify the end-to-end path.

## 9. Common Deployment Mistakes

- **Pushing all authorization into the gateway:** the gateway knows routes and tokens, but rarely holds the latest object state. Backends must check resource permissions and business state.
- **Treating mTLS as user permission:** mTLS authenticates workloads and encrypts connections; it does not prove the end user is permitted to read or modify data.
- **Trusting client-supplied headers:** identity headers can be spoofed if the gateway fails to strip and re-issue them, or if the backend does not verify a trusted source.
- **Protecting only Internet traffic:** a compromised service can move laterally to other services if east-west traffic lacks allowlists and workload identities.
- **Allowing requests when the policy engine fails:** fail-open behavior can turn an infrastructure hiccup into unauthorized access. Choose fail-closed for sensitive actions and design appropriate availability measures.
- **Unbounded or non-idempotent retries:** can amplify load, duplicate transactions, and cause repeated side effects.
- **Deploying policies directly without observability:** new policies can cause false blocks or overly broad permissions; test, roll out gradually, and monitor telemetry.
- **Configuration drift across environments:** staging and production may differ in issuers, trust domains, namespaces, or policy versions; check for drift and verify actual runtime configuration.

## 10. Pre-Production Checklist

- [ ] Gateway exposes only intended routes/methods; validates tokens for issuer, audience, expiration, and required scopes.
- [ ] Body, upload, timeout, rate limits, and quotas are configured per endpoint characteristics.
- [ ] Client-supplied identity headers are stripped or verified; backends know the exact trusted identity source.
- [ ] Protected services have workload identities and mTLS; service-to-service policies follow allowlists.
- [ ] Egress paths and workloads outside the mesh are controlled.
- [ ] Runtime enforces function, object, field, tenant, and business state checks on trusted data.
- [ ] Policy engine has appropriate fail-closed behavior, timeouts, caching, and update workflows defined.
- [ ] Policy-as-code is reviewed, tested for allow/deny, and rolled out in stages.
- [ ] End-to-end tests confirm requests actually traverse gateway, mesh, and runtime policies.
- [ ] Logs, traces, metrics, and alerts correlate decisions without leaking credentials or sensitive data.
- [ ] Rollback procedures, token/key/certificate revocation, and time-bound exception handling exist.

The API gateway protects entry points and controls north-south traffic; the service mesh authenticates workloads and restricts east-west communication; runtime policies decide permissions over data and business actions. When all three layers share a clear identity model, tested policies, and end-to-end telemetry, the system can enforce consistent security from the initial request down to each operation inside a service.
