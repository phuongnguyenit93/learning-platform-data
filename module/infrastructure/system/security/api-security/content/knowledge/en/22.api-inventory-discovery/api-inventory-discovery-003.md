# Shadow APIs and Undocumented Routes

An API inventory is a controlled catalog of the interfaces a system actually exposes: endpoints, methods, versions, environments, owners, processed data, and security policies. In practice, official catalogs often fail to reflect everything currently running. A service may retain legacy routes, an older mobile app may continue calling an API removed from documentation, or a backend may be accessed directly without going through the API gateway. These interfaces constitute *shadow APIs* or *undocumented routes*.

An API missing from documentation is not necessarily a vulnerability. It could be a properly protected internal endpoint or a newly added route whose spec has not yet been updated. Risk arises when the organization does not know the route exists, lacks an owner, skips permission checks, does not monitor traffic, or has no lifecycle plan. An old endpoint can still hold sensitive data and administrative privileges even when the current user interface no longer calls it.

In API Security, discovery must combine static sources and runtime sources. OpenAPI, source code, or gateway configs alone can each have blind spots. The goal is to uncover the actual API surface, verify which routes are valid, assess risk, and bring them under continuous governance.

## 1. Shadow APIs, undocumented routes, and zombie APIs

These terms are often used closely together but carry distinct meanings:

| Term | Meaning | Example |
|---|---|---|
| Documented API | An API registered in the official inventory/spec with an owner | `/api/v2/orders` has an OpenAPI spec, auth policy, and accountable team |
| Undocumented route | An existing route with missing or inaccurate documentation/inventory | `POST /api/orders/{id}/recalculate` exists in the service but is absent from the spec |
| Shadow API | An API deployed or used outside approved API governance/management processes | A service exposed publicly via a separate load balancer, bypassing the gateway and inventory |
| Zombie API | A legacy API considered decommissioned or unsupported that remains active | `/api/v1/users` still returns data even though new clients moved to v3 |
| Orphaned endpoint | A route without a clear owner or whose owner has left the team | A debug endpoint left open after a project concluded |

A single route can simultaneously be undocumented, shadow, and zombie. Classify by governance status and lifecycle rather than by label alone.

## 2. Why do APIs appear outside the inventory?

Common causes include:

- **Unremoved older versions:** mobile apps, desktop clients, or partners continue using API v1 after the backend releases v2/v3.
- **Emergency deployments:** developers add an endpoint to resolve an incident but forget to update OpenAPI, gateway policies, or security reviews.
- **Direct access paths:** services exposed via separate ingresses, load balancers, container ports, or hostnames, bypassing the central gateway.
- **Exposed internal routes:** endpoints intended for operations, debugging, or maintenance accidentally exposed to public networks.
- **Environment discrepancies:** routes exist in staging, preview, QA, or production, while the inventory records only one environment.
- **Partner integrations:** callbacks, webhooks, or dedicated APIs manually configured outside the registration process.
- **Stale documentation:** source code changes while specs, developer portals, and contract tests are not updated.
- **Framework-generated endpoints:** actuators, health, metrics, GraphQL, gRPC reflection, or routes provided by plugins/frameworks omitted from the inventory.
- **Shadow IT or externally procured services:** a team deploys an API or SaaS integration unknown to governance teams.

The fact that a route is not called by the frontend does not prove it is no longer used. Older clients, cron jobs, webhooks, partners, or other services may still depend on it.

## 3. Why are shadow APIs a security risk?

APIs outside the inventory often lack one or more controls applied to official APIs:

- No authentication or accepting weak/legacy credentials.
- Authentication present, but lacking function authorization or object-level authorization.
- No tenant isolation, allowing data from other organizations to be read.
- Overly broad scopes or highly privileged service accounts.
- No rate limits, payload limits, timeouts, or quotas.
- Returning debug data, stack traces, internal IDs, emails, or personal information.
- Allowing dangerous HTTP methods or undocumented administrative actions.
- Running outdated framework/dependency versions.
- Bypassing WAFs, gateways, auditing, or standard telemetry.
- Lacking an owner to handle alerts, patch vulnerabilities, or decommission the endpoint.

A legacy endpoint can become a bypass around newer controls. For example, API v2 checks `orders:read` and per-order permissions, whereas the v1 route still requires only a valid token. An attacker can call the old route directly if they know or discover the URL.

## 4. Do not rely solely on OpenAPI to find APIs

OpenAPI/Swagger is an important source for understanding contracts, yet it reflects only what is described in the spec. It can omit internal routes, legacy routes, dynamically generated endpoints, or undeclared methods. Conversely, the spec can contain routes that were already deleted.

Combine multiple independent sources:

| Discovery source | What it can detect | Limitations |
|---|---|---|
| OpenAPI/Swagger and developer portals | Published routes, schemas, and auth schemes | Can be outdated, incomplete, or mismatched with runtime |
| Source code and framework route registries | Controllers, routers, annotations, method mappings | May miss dynamically created routes or external-repo services |
| API gateway/ingress/load balancer configs | Hosts, paths, methods, upstreams, and exposure | Can miss direct access paths to services |
| Access logs and gateway traffic | Actually invoked routes, callers, status, volume | Sees only traffic within log retention; uncalled routes are absent |
| Distributed tracing/APM | Inter-service and downstream call flows | Sampling may omit routes; URLs/headers require redaction |
| DNS, certificates, and cloud asset inventories | Hostnames, listeners, load balancers, public endpoints | Hosts may be inactive or non-API |
| Web/mobile clients and SDKs | APIs called by clients, including older versions | Does not cover every client/partner |
| CI/CD artifacts and deployment manifests | Built or deployed services/routes | Manifests may not reflect actual runtime state |
| Webhook/integration registries | Callbacks and partner endpoints | Registries may omit manually configured integrations |
| Service meshes and network flows | Service-to-service destinations and traffic | Not all protocols map cleanly to HTTP routes |

Comparing results across sources reveals discrepancies: code has a route unknown to the gateway; the gateway has an upstream absent from the inventory; traffic hits an unlisted host; or a spec declares an endpoint no longer served at runtime.

## 5. Two-pronged discovery workflow: passive and active

### Passive discovery

Passive discovery gathers metadata from existing activity and configurations without actively sending probe requests for endpoints. Typical sources include access logs, traces, gateway configs, service registries, DNS/certificate inventories, source repositories, and deployment manifests.

Its advantages are low system impact and reflecting routes actually in use. Its drawback is not detecting routes that received no traffic during the observation window or are only invoked seasonally.

When analyzing logs/traces, collect only route templates, methods, hosts, status codes, and necessary metadata. Do not copy access tokens, cookies, secret-bearing query strings, or raw payloads into the inventory.

### Active discovery

Active discovery sends controlled requests to authorized hosts/paths within scope to verify routes, methods, authentication, and responses. Crawlers, API scanners, or contract checks can be used.

Before running:

- Clearly define hostnames, IPs, environments, and services in scope.
- Prefer staging or test environments; production requires approval and rate throttling.
- Use least-privilege test accounts and synthetic data.
- Start with low-impact methods like `GET`, `HEAD`, or `OPTIONS` where supported.
- Do not automatically send `POST`, `PUT`, `PATCH`, or `DELETE` against real data without knowing the side effects.
- Configure request rates, concurrency, timeouts, and stop thresholds.
- Log the scanner, timeframe, scope, and request IDs so owners can distinguish test traffic.

Active discovery is not an excuse to fuzz or brute-force out-of-scope paths. The objective is to verify known or approved surfaces without causing disruption or modifying data.

## 6. Building an inventory with sufficient security context

An inventory line recording only a URL is insufficient. Every API/service should carry metadata identifying its owner, exposure, data, and policy.

| Field | Information to store |
|---|---|
| API/service ID | Stable identifier for the API or service |
| Host/base URL | Hostname, base path, and environment |
| Route/method | Path template, HTTP method, or operation name |
| Protocol/style | REST, GraphQL, gRPC, WebSocket, webhook, or other protocol |
| Version | API version, schema version, or legacy status |
| Owner | Accountable team, contact, and escalation path |
| Exposure | Public, partner, internal, private network, or management plane |
| Authentication | OAuth/OIDC, mTLS, API key, session, or anonymous |
| Authorization | Function permissions, object policies, tenant scope, and service identity |
| Data classification | Public, internal, confidential, personal, or regulated data |
| Dependencies | Associated databases, services, providers, queues, and storage |
| Lifecycle | Active, deprecated, sunset planned, retired, or unknown |
| Discovery evidence | Source code, spec, gateway, traffic, DNS, or scanner |
| Last verified | Timestamp of last runtime and policy reconciliation |
| Security status | Owner assigned, reviewed, exception, or remediation pending |

Illustrative example record:

```yaml
apiId: orders-api
environment: production
host: api.example.test
route: /api/v1/orders/{orderId}/export
method: POST
protocol: REST
version: v1
owner: commerce-platform
exposure: public
authentication: oauth2-access-token
authorization:
  functionPermission: orders:export
  objectScope: tenant-and-order
dataClassification: confidential
lifecycle: deprecated
discoveredFrom:
  - gateway-traffic
  - service-route-registry
lastVerified: 2026-11-18
```

The record above is a structural example. Do not store tokens, secrets, real payloads, or personal data in the inventory. Store references to a secret manager or policy document if needed, never secret values.

## 7. Normalize routes before comparing

A common mistake is comparing URLs as literal strings. The same route can appear in multiple forms or match differently depending on the framework, proxy, and server.

Normalize and store individual components separately:

- Scheme, hostname, port, and environment.
- Base path and route template, e.g., `/orders/{orderId}`.
- HTTP method, including `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, and `OPTIONS`.
- Version in the path, header, or media type.
- Content type and response media type.
- Query parameter names and schemas, without storing sensitive values.
- Authentication scheme and required permissions.
- Trailing slashes, case sensitivity, and percent-encoding rules matching the actual server.
- Redirects, rewrite rules, aliases, and gateway-generated routes.

Do not merge two routes just because their paths look similar. `GET /users/{id}` and `DELETE /users/{id}` have different impacts and permissions. `POST /orders/{id}/cancel` also differs in business meaning from `POST /orders` despite sharing the same method.

Variants such as `%2F`, encoded dot segments, duplicate slashes, or path normalization may be interpreted differently by gateways and backends. Check route matching configurations and ensure gateway and backend layers normalize consistently. Do not rely on a simple regex to conclude an endpoint is protected.

## 8. Do not miss non-standard REST APIs

The inventory must cover every communication surface capable of processing data or actions:

| Interface type | Examples to inventory |
|---|---|
| REST | Path/method and version |
| GraphQL | Endpoint, schema, queries/mutations, resolvers, and introspection policy |
| gRPC | Service, RPC methods, reflection, and transport exposure |
| WebSocket | Handshake, subprotocol, message types, and post-connect authorization |
| Webhook | Inbound callbacks, outbound destinations, event types, and signature policies |
| Async API | Queues/topics, event schemas, producer/consumer identities, and tenant scopes |
| Management/operations | Health, metrics, actuator, admin, debug, and maintenance endpoints |
| File transfer | Uploads/downloads, signed URLs, and object storage APIs |
| Partner API | Hostnames, client registrations, contracts, and dedicated credentials |

A GraphQL endpoint might have a single URL yet expose dozens of queries and mutations. A WebSocket might authenticate at handshake yet require per-message or per-subscription authorization. A queue consumer has no HTTP URL yet still acts as an inter-service API. Do not limit the inventory to a list of REST controllers.

## 9. Distinguish existing routes from actually exposed routes

A route in source code is not necessarily reachable from the Internet. Conversely, a service can be exposed via a hostname or listener absent from documentation.

Verify the request path:

```mermaid
flowchart LR
    A[Internet / Partner / Internal caller] --> B[DNS / Load balancer]
    B --> C[Ingress / API Gateway]
    C --> D[Service listener]
    D --> E[Framework route]
    E --> F[Authorization / Business logic]
```

For each route, determine:

- Which hosts resolve to the listener?
- Does the listener have a public IP or public load balancer?
- Does the route pass through a gateway, WAF, or authentication middleware?
- Can the service be reached directly by IP/port or internal DNS?
- Do the gateway and backend share the same path normalization rules?
- Is the management port exposed alongside the application port?
- Are there route rewrites or aliases creating alternate access paths?

An internal route still requires proper authentication and authorization because internal networks are not absolute trust boundaries. Network restrictions are an additional layer, not a substitute for identity and permissions.

## 10. Finding discrepancies across code, specs, gateways, and traffic

Build route sets from each source and reconcile by host, method, path template, version, and environment.

| Finding | Initial interpretation | What to verify |
|---|---|---|
| Route in code, missing from spec | Undocumented route or unupdated spec | Owner, traffic, auth, and purpose |
| Route in gateway, missing from current code | Stale upstream, rewrite, or stale config | Target backend, deployment, and actual traffic |
| Traffic has host/path outside inventory | Shadow API or unregistered hostname | DNS, certificates, load balancers, and service owner |
| Route in spec, no observed traffic | Rarely used API, seasonal client, or dead route | Observation window, legacy clients, and partner contracts |
| Backend directly reachable | Gateway bypass or unexpected exposure | Network policy, auth middleware, and firewall |
| Route appears in production but only documented for staging | Cross-environment drift | Release manifests and per-environment security policies |

Do not automatically delete a route solely because no traffic was seen for a few days. An API might only be called at month-end, quarter-end, during reconciliation, or in emergencies. Use an observation window aligned with business cycles and confirm with owners/clients before retiring.

## 11. Assessing risk of unmanaged routes

Prioritize investigations by exposure and impact, rather than solely by endpoint count.

High-priority indicators:

- Public or partner-facing routes lacking authentication.
- Handling personal, financial, trade secret, or regulated data.
- Providing admin, impersonation, role management, export, refund, or delete functionality.
- Lacking function authorization or object/tenant-level authorization.
- Accepting long-lived API keys/tokens, overly broad scopes, or expired-lifecycle credentials.
- Allowing unbounded queries/batches or invoking costly dependencies.
- Exposing actuator, debug, metrics, or internal configuration.
- Running unsupported or outdated dependencies/frameworks.
- Lacking an owner, logs/audits, or incident response procedures.
- Direct backend reachability bypassing gateway policies.

An internal route can carry high risk if it performs privileged operations. A public route returning only public data may carry lower priority, yet it still requires clear ownership and lifecycle management.

## 12. Verifying security controls on each endpoint

Once a route is found, do not merely mark it "has authentication". Inspect across every layer:

| Layer | Verification questions |
|---|---|
| Authentication | Are credentials verified for issuer/audience/signature/expiry or client identity? |
| Function authorization | Does the caller have the right permission for the action and HTTP method? |
| Object authorization | Does the caller have permission on the referenced object? |
| Tenant isolation | Are queries, caches, files, and responses scoped to the trusted tenant? |
| Input validation | Are schema, size, enums, ranges, nested objects, and unknown fields controlled? |
| Resource protection | Are rates, concurrency, page sizes, batches, timeouts, and payloads bounded? |
| Data protection | Do responses return only required fields; are TLS, caching, and secrets handled properly? |
| Error handling | Do errors avoid leaking stack traces, SQL, internal hostnames, or credentials? |
| Audit/monitoring | Are owner, request correlation, security events, and alerts in place? |
| Lifecycle | Are version, deprecation plan, support window, and retirement owner defined? |

Test permissions across multiple principals and tenants. A valid token does not prove the caller is authorized for every function. Both v1 and v2 routes require the same security bar; never assume an older version is safe just because it sees low usage.

## 13. Controlling administrative and debug endpoints

Operational endpoints can disclose configurations, route mappings, health details, environment variables, dependency statuses, or internal data. For instance, in Spring Boot Actuator, endpoints like `mappings`, `env`, `configprops`, `heapdump`, and `loggers` require careful management.

Principles:

- Expose only strictly necessary management endpoints.
- Separate management ports/networks from application traffic when architecture allows.
- Require strong authentication and dedicated permissions for administrative actions.
- Restrict read and write permissions per management endpoint.
- Never expose heap dumps, environment variables, configs, or detailed route mappings to the Internet.
- Do not treat a `health` endpoint as harmless if its response includes hostnames, databases, dependencies, or internal details.
- Check both endpoints auto-generated by frameworks/plugins and endpoints enabled via environment configuration.

For example, a Spring Boot Actuator configuration might expose only health over the HTTP management interface:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
```

This is only part of exposure configuration. The application must still configure security for management endpoints, decide whether to use a dedicated management port, and ensure health responses do not leak sensitive details. Never enable `include: "*"` in production solely for debugging convenience.

## 14. Handling routes with unknown owner or purpose

Do not delete or block a route immediately when a scanner finds it. First verify:

1. Which host/service and deployment serve the route?
2. Which team owns the code, gateway config, and related data?
3. Which callers use the route within the observation window?
4. Do legacy clients, mobile apps, partners, or scheduled jobs depend on it?
5. Does the route trigger side effects or handle sensitive data?
6. Can the route be replaced by a managed API?
7. Can exposure or permissions be temporarily restricted without breaking business operations?

If an owner cannot yet be found, assign a temporary governance owner to coordinate the investigation. High-risk public routes lacking clear ownership must be escalated to the security/platform team; do not leave the status as `unknown` indefinitely.

During investigation, risk-based mitigations may be applied such as blocking Internet access, requiring authentication, restricting source networks, or applying rate limits. Always test impact and avoid applying a broad policy that disrupts legitimate endpoints for other tenants.

## 15. Safe deprecation and retirement

When a route is confirmed unnecessary or superseded, execute a planned deprecation:

1. Identify affected owners, clients, traffic, and data.
2. Select the replacement API and confirm equivalent functionality/permissions.
3. Notify clients/partners with the transition deadline and migration guide.
4. Use `Deprecation` and `Sunset` headers where appropriate for the contract and infrastructure.
5. Monitor remaining traffic by client/version without logging tokens or sensitive payloads.
6. Reduce exposure or scope where possible while preserving compatibility during the announced window.
7. After the deadline, disable the route at both gateway and backend; verify all aliases, hostnames, and HTTP methods.
8. Remove unused configs, secrets, certificates, DNS records, policies, and documentation per procedure.
9. Retain audit/evidence of the retirement date and how remaining calling clients were handled.

The `Sunset` header can communicate when a resource is expected to become unresponsive; `Deprecation` can indicate deprecated status. Headers do not disable endpoints automatically and do not replace direct communication with clients/partners.

Do not consider a route retired merely because it is absent from the spec. Verify at runtime across gateways, ingresses, backends, and host aliases. A route may remain directly reachable even after gateway mappings are removed.

## 16. Integrating API inventory into CI/CD

Discovery should become a continuous process rather than a one-time audit.

In CI/CD, you can:

- Extract routes from frameworks, build artifacts, or API specifications.
- Compare OpenAPI diffs to detect added, modified, or removed endpoints/methods/schemas.
- Require owner, classification, authentication, and permissions for new routes.
- Verify new routes appear in corresponding gateway/ingress configs.
- Run contract/security tests for authentication, function/object authorization, and tenant isolation.
- Block releases if sensitive routes lack required policies or owners.
- Record inventory versions tied to commits, builds, and deployments.

Do not block every new route solely for lacking a spec if the pipeline supports an internal interface with its own workflow. Instead, require the route to carry an interface type, owner, security policy, and appropriate contract source. API governance must cover REST, GraphQL, gRPC, webhooks, and async interfaces.

## 17. Runtime discovery and drift detection

Post-deployment, reconcile the route inventory against runtime traffic and configs:

- New routes/hosts appearing in gateways or access logs.
- Backends having uninventoried listeners or public addresses.
- Traffic calling methods/paths absent from registered contracts.
- Legacy routes still receiving traffic past their sunset date.
- Services reachable directly via unapproved network paths.
- Rising authentication/authorization failures on a legacy route.
- Endpoints without an owner or overdue for verification.

Generate risk-tiered drift alerts with a triage workflow. Do not alert on every unfamiliar URL individually without grouping by host/path template; that creates excessive noise. Likewise, do not log raw queries/bodies containing personal data or tokens for discovery purposes.

## 18. Example of reconciling inventory against runtime

Suppose the inventory contains:

```text
GET  /api/v2/orders/{orderId}       documented, owner=commerce
POST /api/v2/orders/{orderId}/cancel documented, owner=commerce
```

Yet gateway traffic logs:

```text
GET    /api/v1/orders/{orderId}
POST   /api/v1/orders/{orderId}/refund
GET    /actuator/mappings
```

Findings should be classified as:

- `/api/v1/orders/{orderId}` may be a zombie/legacy route; identify remaining clients and compare policies against v2.
- `/api/v1/orders/{orderId}/refund` has financial impact; prioritize highly to verify authentication, `payments:refund`, object/tenant scope, approval, and auditing.
- `/actuator/mappings` can expose route structures; verify exposure, network controls, and management security.

Do not conclude every route must be deleted based solely on its name. Owners must confirm purpose and traffic; security teams assess risk; platform teams verify the actual exposure path.

## 19. Testing API discovery and route governance

A solid discovery process needs testing to prevent blind spots or self-inflicted false positives:

| Scenario | Expected result |
|---|---|
| Route present in code and spec | Inventory records exact method, version, and owner |
| Route in code but missing spec | Raises undocumented route finding for triage |
| Gateway has route but backend is gone | Detects stale mapping and verifies before removal |
| Public backend bypasses gateway | Detects exposure and requires policy/network remediation |
| API v1 still called by legacy client | Has owner, usage evidence, and deprecation plan |
| Debug/actuator endpoint appears | Exposure verified; sensitive endpoints are not public |
| Only one HTTP method listed in spec | Discovery detects other active methods |
| Route has trailing slash/encoded path/alias | Normalized and compared per runtime semantics |
| GraphQL/gRPC/WebSocket/webhook | Inventoried under the correct interface type |
| No traffic in a short window | Not automatically retired without evaluating business cycles |
| Unowned route | Escalated and assigned a temporary owner |
| Retired route | Gateway, backend, aliases, and direct access all stop serving |
| Client calls sunset route | Generates metric/alert without logging credentials or sensitive payloads |

Separately test authorization on discovered routes: missing tokens, valid tokens lacking permissions, cross-user objects, cross-tenant access, alternate HTTP methods, and direct backend access. A route can be inventoried yet remain insecure if policies are not enforced.

## 20. Shadow API governance checklist

- [ ] Combine source code, OpenAPI, gateways, traffic, DNS, cloud assets, clients, and service meshes.
- [ ] Distinguish documented, undocumented, shadow, zombie, and orphaned APIs.
- [ ] Inventory includes host, environment, method, route template, version, protocol, owner, and lifecycle.
- [ ] Record authentication, function/object authorization, tenant scope, and data classification.
- [ ] Cover REST, GraphQL, gRPC, WebSocket, webhooks, async, and management endpoints.
- [ ] Normalize paths/methods/versions while preserving gateway and backend semantics.
- [ ] Verify public exposure, direct backend access, and management ports.
- [ ] Active discovery defines scope, test accounts, rate limits, and stop thresholds.
- [ ] Routes with unknown owners are triaged/escalated, never forgotten.
- [ ] Legacy routes have owners, client evidence, and deprecation/sunset plans.
- [ ] CI/CD detects route drift and enforces policies on new endpoints.
- [ ] Runtime monitoring detects hosts/paths/methods outside the inventory.
- [ ] Retirement verifies gateways, backends, DNS, aliases, credentials, and clients.
- [ ] Logs/traces used for discovery exclude tokens, secrets, or sensitive payloads.

## Conclusion

Shadow APIs and undocumented routes emerge when code, deployments, gateways, clients, and documentation drift out of sync. They can retain legacy permissions, bypass gateways, expose sensitive data, or lack accountable owners. Combine discovery from source, specs, infrastructure, and traffic; normalize routes by host, method, version, and protocol; and verify authentication, function/object authorization, tenant scope, and data handling on every endpoint. Unneeded routes must be deprecated and retired through a workflow involving owners, client communication, and runtime verification. When inventories are updated in CI/CD and continuously reconciled with production, organizations can catch unmanaged APIs before they become forgotten access paths.
