# API gateway: managing and protecting API interfaces

An **API gateway** is an intermediary component that receives requests from clients or calling systems, enforces shared policies, and routes requests to backend services. Gateways typically handle functions such as routing, authentication, token verification, traffic limiting, protocol translation, logging, telemetry, and request/response protection. They establish a centralized management point for APIs exposed through the gateway.

In attack surface management, a gateway is both an infrastructure asset and a control point. A gateway helps organizations know which APIs are published, which callers are accessing them, which policies apply, and which backends receive requests. However, a gateway only protects flows that actually pass through it. If backends remain directly reachable, if routes are misconfigured, or if policies omit per-resource permission checks, the gateway cannot automatically compensate for those weaknesses.

Therefore, inventory the gateway along with its listeners, hostnames, routes, upstreams, consumers, policies, credentials, logs, and administrative accounts. Every API traversing the gateway still needs evaluation by operation, identity, permissions, data, and business impact. The goal is to understand which part of the attack surface the gateway governs, what lies outside it, and which paths could bypass this control point.

## Where does an API gateway sit in the architecture?

Gateways typically sit between clients and one or more backends. Callers may be browsers, mobile apps, partners, internal services, or workloads. The gateway accepts requests on a hostname or listener, resolves the route, enforces policies, and forwards requests to the appropriate upstream.

~~~mermaid
flowchart LR
    WEB[Web application] --> GW[API gateway]
    MOBILE[Mobile app] --> GW
    PARTNER[Partner system] --> GW
    GW --> AUTH[Authentication / policy]
    AUTH --> ORDER[Order service]
    AUTH --> USER[Customer service]
    AUTH --> PAY[Payment adapter]
    ORDER --> DB[(Order database)]
    USER --> PII[(Customer data)]
    GW --> OBS[Logs / metrics / traces]
    ADMIN[Gateway administrators] --> CP[Control plane]
    CP --> GW
~~~

In this architecture, the gateway can be a cloud-managed service, an organization-operated proxy cluster, or an ingress layer in a container platform. Deployment models vary, yet the security questions remain similar: who can alter configurations; which requests are accepted; which backends are invoked; where permissions are checked; and whether backends can be reached via another path.

### Data plane and control plane

Many gateway platforms distinguish two planes:

- **Data plane:** where API traffic is actually received and processed, applying routes, authentication, quotas, and forwarding requests.
- **Control plane:** where administrators or automation create, edit, and deploy policies, routes, certificates, and gateway configurations.

The two planes carry different risks. The data plane faces untrusted requests, high traffic volumes, and runtime policy bugs. The control plane can alter how every API is published and protected; a compromised admin account or config pipeline can create public routes, disable authentication, or redirect traffic to unintended backends.

Protect both planes. The control plane requires dedicated identities, MFA, least privilege, change approvals, and audit logs. The data plane requires hardened configuration, resource limits, caller controls, monitoring, and resilient error handling.

## How does a gateway differ from a reverse proxy, load balancer, and service mesh?

These components may share proxy and routing capabilities, but their goals and scopes differ.

| Component | Typical Role | Security Aspects to Note |
|---|---|---|
| Reverse proxy | Accepts requests on behalf of backends, handles TLS, host/path routing, and basic policies | May publish many apps; control hosts, headers, upstreams, and direct access paths |
| Load balancer | Distributes traffic across multiple instances or zones | Protect listeners, health checks, backend pools, and network rules |
| API gateway | Manages APIs and policies by consumer, route, or operation | Control authentication, authorization, quotas, schemas, API lifecycle, and admin access |
| Service mesh | Manages service-to-service communication, workload identities, mTLS, and east-west policies | Protect control plane, workload identities, service authorization, and sidecar/proxy configs |
| Web application firewall (WAF) | Inspects and filters HTTP requests against application protection rules | Supplementary layer; does not replace authentication, business authorization, or app validation |

One product may combine several roles. For example, an API gateway may run atop a reverse proxy; a cloud load balancer may sit in front of a gateway; a service mesh may protect internal communication between gateway and backend. Inventories must record all present layers and their responsibilities rather than assuming a single product performs every control.

## Common security functions at an API gateway

Not every gateway supports every capability. Verify actual configuration and runtime behavior instead of relying solely on product feature lists.

| Function | Purpose | Inventory Questions |
|---|---|---|
| Listeners and routing | Accepts requests and picks upstreams by host, path, method, or header | Which listeners are public? Which routes are enabled? What are the target backends? |
| TLS termination | Terminates client TLS and optionally opens new TLS connections to backends | Which certificates are used? Is gateway-to-backend traffic encrypted and verified? |
| Authentication | Verifies callers or tokens | Does it use OAuth/OIDC, API keys, mTLS, or another mechanism? Which issuers/audiences are accepted? |
| Authorization / policies | Checks permissions by consumer, scope, role, route, or operation | Do backends still enforce object- and tenant-level permissions? |
| Rate limiting and quotas | Limits request rates or total volume | Scoped by consumer, user, IP, route, or subscription? |
| Schema validation | Validates request/response format and structure | Which schemas are enforced? Does the backend validate too? |
| Threat filtering | Blocks anomalous requests or common attack patterns | Which rules are enabled? Are tuning and false-positive workflows in place? |
| Request/response transformation | Alters headers, paths, payloads, or protocols | Does it change semantics, identity, or data? |
| Caching | Stores responses to reduce load and latency | Could personal data enter shared caches? Are cache keys correct? |
| Logging and telemetry | Records request metadata, errors, latency, and policy events | Do logs capture caller and route while avoiding secrets or sensitive payloads? |
| Developer portal / subscriptions | Manages consumers, API products, and credentials | Who can register? Are credentials issued and revoked per lifecycle? |

Gateways reduce duplicate configuration across services, yet centralized policies also create wide blast radius when misconfigured. A shared route or auth change can affect many APIs. Changes must be tested, reviewed, and deployed through controlled workflows.

## Authentication and authorization through a gateway

A gateway can verify caller identity before forwarding requests—for instance, validating JWT signatures, issuer, audience, expiration, and scopes, or verifying client certificates under mTLS. With API keys, the gateway can validate the key and bind the corresponding consumer.

However, authenticating a caller does not mean the caller may access every resource. Multiple decision layers are often required:

1. The gateway verifies the request comes from a valid consumer or principal.
2. The gateway checks policies at the API product, route, operation, or scope level where sufficient context exists.
3. The backend verifies business permissions, object ownership, tenant boundaries, and resource state.
4. Data services enforce permissions and access boundaries aligned with the workload identity.

For example, a token with scope `orders.read` permits the caller to use the order-reading function. The backend must still verify whether the caller is permitted to read the specific `orderId`. Checking only the scope without checking per-order permissions allows users to read others' data by swapping IDs.

### Points to verify in policies

- Accept only approved issuers, audiences, algorithms, and token types.
- Verify signatures, expiration, not-before, and required claims.
- Restrict scopes, roles, and consumers by API or operation.
- Verify which consumer owns each API key, whether it remains valid, and whether its usage scope is appropriate.
- Confirm how the gateway forwards identity to backends and ensure backends trust those headers only from the gateway.
- Never treat client-supplied headers like `X-User`, `X-Role`, or `X-Tenant` as identity proof.
- Enforce object-, tenant-, and business-level authorization in backends.
- Define fail-safe denial behavior when IdPs, policy engines, or credential checks are unavailable.

If the gateway forwards identity via headers, it must strip matching client-supplied headers before injecting verified values. Backends should accept identity headers only over trusted, authenticated gateway-to-backend channels.

## TLS, mTLS, and connection boundaries

Gateways commonly terminate client TLS to inspect requests and apply policies, then open a new connection to backends. These are two separate connection legs and must be evaluated separately.

- **Client to gateway:** enforce appropriate TLS versions, hostname-matching certificates, and cipher suites per current policy.
- **Gateway to backend:** continue using TLS across networks or trust boundaries; verify backend certificates and hostnames rather than encrypting without destination validation.
- **mTLS:** can authenticate client or workload identities on one or both connection legs.
- **Certificate lifecycle:** track owners, private key storage, expiration, rotation, and revocation.

Never assume gateway-to-backend links are safe merely because both sit inside the same VPC or private network. Network boundaries do not replace identity and authentication. Furthermore, when TLS terminates at the gateway, protect data in memory, logs, caches, and downstream links.

## Rate limits, quotas, and resource protection

Gateways can enforce limits by API key, consumer, subscription, user, IP, route, or operation group. The goal is curbing abuse, controlling costs, and preserving availability.

When designing limits, consider:

- **Rate limit:** requests allowed over a short interval.
- **Quota:** total usage over a longer period or service tier.
- **Concurrency limit:** simultaneous in-flight requests or running jobs.
- **Payload limit:** request and response sizes.
- **Timeout:** maximum time waiting on a backend.
- **Burst handling:** handling short-term traffic spikes within bounds.
- **Retry policy:** preventing unbounded retries from amplifying load.

IP-only limits can harm legitimate users behind NAT or proxies. For APIs with consumer identities, combine identity-based and resource-based limits. Resource-heavy operations like search, report exports, uploads, or GraphQL queries may need dedicated policies.

Rate limits do not replace authorization and cannot prevent every denial-of-service vector. Combine them with capacity planning, autoscaling, timeouts, circuit breakers, backend protections, and traffic monitoring.

## Schema validation and request handling

Gateways can validate requests against schemas—checking content types, sizes, data types, required fields, and format bounds—blocking malformed traffic before it reaches backends.

However, a schema-valid request is not automatically business-valid. A request may pass JSON schema checks yet attempt a transfer exceeding limits, update another caller's order, or supply an invalid state transition. Backends still must enforce business validation, permissions, and state rules.

When using request transformations, verify:

- Which headers or parameters are added, stripped, or overwritten.
- Whether identity fields can be altered or spoofed by clients.
- Whether encoding, content type, and canonicalization match between gateway and backend.
- Whether the backend interprets the transformed request identically to the gateway.
- Whether error responses disclose internal details or configuration.

Parsing discrepancies between gateways and backends can create request-processing vulnerabilities. Keep configurations explicit, test edge cases, and avoid unnecessary transformations.

## Logging, monitoring, and traceability

Gateways are well positioned to observe API traffic, yet logs must aid investigation without leaking sensitive data.

Useful metadata typically includes:

- Timestamp and request/correlation ID.
- Host, route, operation, and API version.
- Verified consumer or principal.
- Authentication result and policy decision.
- Target upstream or backend.
- HTTP status, latency, request/response sizes, and quota decisions.
- Error indicators, retries, timeouts, and circuit-breaker events.

Never log verbatim `Authorization` headers, API keys, cookies, private data, or sensitive payloads without approved justification and safeguards. Redact or omit sensitive fields, restrict log access, bound retention, and control exports.

Monitor events such as route changes, disabled policies, certificate swaps, API key issuance, quota increases, new consumers, authentication-error spikes, and anomalous traffic. Synchronize clocks and propagate request IDs from gateway to backend to trace requests across services.

## Common risks at API gateways

| Risk | Why It Happens | Control |
|---|---|---|
| Backend bypass | Backend exposes public listeners or network routes allowing direct access | Restrict backends to accept traffic only from the gateway or authorized workloads; authenticate gateway-to-backend |
| Overly broad routes | Wildcard paths/hosts or default routes accidentally publish APIs | Use explicit routes, deny-by-default, and review new routes |
| Authentication bypass | Routes excluded from policy, misattached policies, or fail-open behavior | Verify policies per route/operation; test negative cases; fail closed for sensitive APIs |
| Trusting client headers | Gateway fails to strip forged headers or backend trusts any source | Strip and reset headers; authenticate gateway-backend connections |
| Flawed token validation | Missing issuer, audience, expiry, or algorithm checks | Enforce strict validation configs and test valid/invalid tokens |
| Excessive permissions | Scopes or API keys granted across entire API products | Per-consumer credentials, least-privilege scopes, periodic permission reviews |
| Overly broad CORS | Allowing unnecessary origins or echoing arbitrary origins | Allowlist origins, methods, and headers; never use CORS as authorization |
| Cache data leakage | Cache keys omit identity or personalized responses hit shared caches | Disable shared caching for sensitive content or fix cache keys/policies |
| Logs leaking secrets | Logging full headers or request bodies | Redact fields, restrict access, and enforce retention |
| Weak control plane governance | Broad admin accounts or unprotected config pipelines | MFA, least privilege, approvals, separation of duties, and auditing |
| Gateway single point of failure | Gateway cluster or auth dependency lacks resilience | Design HA, capacity, health checks, and recovery plans |
| Configuration drift | Instances or environments run divergent policies | Version-control configs, deploy systematically, and verify runtime state |

A secure default configuration rejects undeclared routes or consumers, restricts admin rights, mandates TLS, and logs critical changes. When a policy engine or IdP fails, define whether to proceed or reject based on API sensitivity; APIs handling sensitive data or critical actions typically require fail-closed behavior.

## Gateways do not replace backend security

A gateway is a centralized control layer, not the application's sole boundary. Backends still must:

- Authenticate service or caller identity per the trust model.
- Enforce function, object, tenant, and property authorization.
- Validate data and business rules.
- Protect data, databases, files, and message queues.
- Bound resources and handle errors safely.
- Log audit trails for impactful actions.

In particular, prevent paths bypassing the gateway. Use private networking, security groups/firewalls, service identities, mTLS, or equivalent controls to restrict backend reachability. Do not rely solely on a secret header or assume requests came from the gateway because the source IP looks internal.

If internal APIs do not traverse the gateway, document the rationale, owner, callers, protection mechanisms, and monitoring. Not all service-to-service traffic needs to route through a public gateway when using a service mesh or equivalent policy layer; what matters is equivalent protection and complete mapping.

## Controlled API gateway design

A structured design and operations workflow can follow these steps:

### 1. Define scope and roles

Document API products, environments, hostnames, listeners, consumers, backends, and data types. Distinguish public, partner, internal, and management APIs. Identify teams responsible for gateway, backend, identity, networking, and operations.

### 2. Map routes and upstreams

List every listener, hostname, base path, route, method, version, and upstream. Record published APIs, internal-only APIs, wildcard routes, and default-route behavior. Reconcile against the API inventory and specifications.

### 3. Define caller policies

For each API or operation, specify consumers, authentication methods, scopes/roles, quotas, network sources, and extra conditions. Avoid applying one broad policy if APIs differ in sensitivity or impact.

### 4. Design backend connectivity

Define TLS/mTLS, backend identities, network paths, firewall rules, and verified identity forwarding. Ensure backends cannot be reached improperly via alternative listeners or unexpected public addresses.

### 5. Set limits and validation

Define request sizes, timeouts, rate limits, quotas, concurrency, retries, and schema validation tailored to each API. Align limits with backend capacity so the gateway cannot overwhelm downstream processing.

### 6. Configure logging and alerting

Select metadata to retain, redaction rules, retention, log read permissions, and alerts. Propagate request IDs from gateway to backend. Define alert recipients and response playbooks for policy changes or bypass indicators.

### 7. Test policies before release

Use valid and invalid requests to verify routes, tokens, scopes, methods, quotas, headers, TLS, and backend access. Test both through the gateway and confirm backends reject unauthorized direct access. Use scoped test environments and accounts.

### 8. Version-control and review

Store gateway configs in reviewable, versioned form and deploy through controlled pipelines. Record requesters, approvers, policy changes, timestamps, environments, and test outcomes. Periodically review unused routes, consumers, keys, certificates, admin permissions, and backends.

## Designing a gateway inventory record

Gateways also require an asset inventory record linked to managed APIs.

| Field | Information to Record |
|---|---|
| Gateway ID | Stable identifier of the gateway or gateway instance |
| Name and platform | Service, product, or vendor name |
| Owner | Operations team, API team, and security contact |
| Environment | Development, staging, production, or other |
| Control plane | Admin console/API, tenant, admin permissions, and config pipeline |
| Data plane | Listeners, IPs/hostnames, ports, regions, and instances |
| Exposure | Public, partner, internal, or management |
| Routes | Hosts, paths, methods, versions, and API products |
| Upstreams | Target backends, services, clusters, or providers |
| Policies | Authentication, authorization, quotas, validation, CORS, and WAF |
| Certificates | Certificates, issuers, owners, key storage locations, and expiration |
| Network controls | Ingress/egress, firewalls, private links, and mTLS |
| Consumers | Applications, partners, workloads, and subscriptions |
| Observability | Logs, metrics, traces, alerts, and retention |
| Lifecycle | Active, migrating, deprecated, or retired |
| Evidence | IaC, gateway exports, change records, tests, and owner confirmation |
| Last verified | Verification date and data status |

Never store private keys, API keys, or tokens in the inventory. Record only metadata and references to appropriate secrets management systems.

## Example: gateway for an Order API

An e-commerce platform publishes an Order API for web and mobile apps, plus a webhook endpoint for shipping partners. The gateway routes requests to the Order service and enforces authentication, quotas, and logging.

| Route / Operation | Consumer | Gateway Policy | Required Backend Controls |
|---|---|---|---|
| GET /orders | Web, mobile | Verify token, `orders.read` scope, per-consumer quota | Return only orders belonging to current customer and tenant |
| GET /orders/{orderId} | Web, mobile | Verify token, `orders.read` scope | Verify authorization on `orderId` |
| POST /orders/{orderId}/cancel | Web, mobile | Verify token, `orders.cancel` scope, rate limit | Validate order status, cancel permission, and duplicate protection |
| POST /partner/shipping-events | Shipping partner | Verify partner identity and configured signature | Validate event, state, and idempotency |

The gateway logs request ID, consumer, route, policy decision, status, and latency. The backend logs principal, order ID, action, and business outcome without storing verbatim tokens or payment data.

In this example, if the Order service still exposes a public listener permitting direct access, callers can bypass gateway quotas or policies. Restrict listeners and authenticate service-to-service connections. Moreover, the gateway cannot decide whether a customer owns an order unless the backend checks that relationship.

## Risk prioritization and governance metrics

Gateways or routes requiring priority review include:

- Public gateways managing APIs with personal, financial, or business-confidential data.
- Admin, credential-issuance, permission-changing, or irreversible-action routes.
- Backends with public listeners or access paths outside the gateway.
- Policies using wildcards, default routes, or unauthenticated exceptions without an owner.
- Shared consumers or API keys with broad scopes or no expiration dates.
- Gateway control planes with broad admin rights or unprotected deployment pipelines.
- Gateway-to-backend connections lacking identity verification or required encryption.
- Logs potentially capturing tokens, cookies, or sensitive payloads.
- Legacy APIs, routes with unclear consumers, or environment configuration drift.

Useful governance metrics include registered APIs/routes, percentage of routes with verified owners and policies, count of directly reachable backends, count of expiring credentials, count of zero-traffic unverified routes, percentage of version-controlled configurations, count of reviewed control-plane changes, and time to remediate misconfigurations.

Metrics must distinguish routes with zero traffic during an observation window from confirmed retired routes. Never delete routes solely based on low request logs; verify consumers and dependencies before retirement.

## Common misconceptions

- **Having an API gateway means all APIs are protected.** Backends or internal APIs may bypass the gateway.
- **Gateway token validation is sufficient.** Backends still must check object, tenant, and business-rule permissions.
- **Private networks mean backends are safe.** Workload identities, permissions, and connection limits are still required.
- **WAF replaces API authorization.** WAFs filter known patterns; they do not understand per-resource caller authorization.
- **TLS termination at the gateway means data is always encrypted.** Gateway-to-backend connections require separate evaluation.
- **One policy for every route is simple and safe.** APIs with different data, consumers, and impact require commensurate policies.
- **More logging is always better.** Logging full headers and bodies risks exposing tokens, cookies, or sensitive data.
- **The gateway is merely an operational component.** Its control plane governs how all APIs are exposed and protected, so it must be treated as a privileged asset.
- **APIs with no traffic can be deleted immediately.** Check infrequent consumers, long schedules, and partner dependencies.

## Self-check

1. Distinguish the data plane and control plane of an API gateway. Why must both be protected?
2. How does an API gateway differ in purpose from a reverse proxy, load balancer, and service mesh?
3. Why is token validation at the gateway insufficient to protect individual customer data?
4. What must be controlled on the gateway-to-backend connection after TLS terminates at the gateway?
5. What configurations can create gateway bypass paths?
6. Why is redaction necessary when logging requests and responses?
7. Which fields belong in a gateway inventory to track routes, policies, consumers, and backends?

## Conclusion

An API gateway is an intermediary for routing, enforcing policies, and observing API traffic. Secure governance requires inventorying both data plane and control plane, clearly identifying listeners, routes, consumers, upstreams, credentials, policies, certificates, and logs. Gateways verify callers, limit traffic, and standardize controls, yet backends still must enforce business authorization and protect data. By blocking direct access paths, securing administrative planes, version-controlling configurations, and regularly reconciling the inventory, organizations clarify which parts of the attack surface the gateway protects and reduce misconfiguration risks.
