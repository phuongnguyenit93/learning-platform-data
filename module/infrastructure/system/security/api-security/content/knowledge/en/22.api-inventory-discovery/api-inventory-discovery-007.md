# Inventorying Across Code, Gateways, DNS, and Traffic

You cannot protect an API when the organization does not know where it exists, which environment it is deployed in, who owns it, or how it is being called. A service may define an endpoint in source code not yet exposed on the gateway; a route deleted from documentation may remain configured on an ingress; an old hostname may still point to a load balancer; or live traffic may be hitting an older API version the development team assumed was decommissioned.

An API inventory is a managed catalog of APIs, endpoints, hosts, versions, owners, environments, access permissions, data, and lifecycle states. Building a reliable inventory requires reconciling multiple sources of evidence: **source code**, **API gateways/ingresses**, **DNS/service discovery**, and **traffic/runtime telemetry**. Each source sees only part of the system; no single source describes the entire API surface on its own.

In API Security, the inventory is the foundation for uncovering shadow APIs, still-active legacy APIs, exposed internal endpoints, unauthenticated routes, risky versions, and ownerless services. The catalog must be continuously updated as code, deployment configurations, and live usage evolve, rather than maintained as a manual table left to go stale.

## 1. What is an API inventory and which questions must it answer?

A useful inventory must be able to answer:

- Which APIs exist and which endpoints are exposed?
- In which environment is each endpoint deployed: development, staging, production, or internal?
- Which hostname, base path, method, and upstream/service handle requests?
- Is the API accessed via the Internet, VPN, private network, gateway, or service mesh?
- Which team or individual is accountable for operations and incident response?
- What authentication and authorization does the endpoint require?
- Does the API handle public data, personal data, financial data, or other sensitive data?
- Is the endpoint still used, when was traffic last observed, and from which source?
- What OpenAPI contract, version, SLA, rate limit, and lifecycle state does the API have?
- Are any active endpoints unmanaged by documentation or gateways?

An inventory is not merely a list of URLs. A standalone URL does not convey method, route template, audience, auth policy, owner, or the data returned by the endpoint. For example, `GET /api/v1/users/{id}` and `DELETE /api/v1/users/{id}` share the same path yet carry vastly different risks and permissions.

## 2. Four primary sources of evidence

| Source | What does it tell you? | Common blind spots |
|---|---|---|
| Source code and API contracts | Declared routes, methods, handlers, request/response schemas, annotations, and security metadata | Dynamically generated routes, runtime configs, undeployed code, or routes disabled by feature flags |
| API gateways, ingresses, and load balancers | Host/path routing, rewrites, upstreams, TLS, authentication, rate limits, and exposure | Direct-to-service traffic, other gateways, undeployed configs, or unused routes |
| DNS and service discovery | Hostnames, CNAMEs, A/AAAA, wildcards, service names, and host/service relationships | DNS does not describe full paths/methods; hostnames may not be APIs, or APIs may use IPs/service meshes |
| Traffic and runtime telemetry | Actually invoked endpoints, callers, statuses, volumes, timestamps, and dependencies | Infrequently used endpoints, routes uncalled in the observation window, or requests blocked prior to collection |

When sources disagree, the discrepancy is a signal to investigate rather than a reason to arbitrarily pick one source as absolute truth. For instance, code showing an endpoint with zero observed traffic could indicate a dormant endpoint, an incident-only route, or an unmonitored environment.

## 3. Building an inventory from source code

Source code reveals the endpoints an application intends to serve. This is a critical source for discovering unpublished routes or routes bypassing the gateway.

### Components to scan

- Controllers, routers, handlers, servlet mappings, and route annotations.
- OpenAPI/Swagger specifications, API schemas, and generated client contracts.
- GraphQL schemas/resolvers, gRPC service definitions, and RPC handlers if within inventory scope.
- Webhook endpoints, callbacks, health/admin endpoints, and endpoints for batch jobs.
- Security annotations, middleware, filters, interceptors, and route-attached policies.
- Dynamically generated route configs, feature flags, profiles, and environment-loaded modules.
- Dependencies calling external APIs or internal endpoints owned by other services.

Example with Spring MVC:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    @GetMapping("/{orderId}")
    OrderResponse getOrder(@PathVariable UUID orderId) {
        return orderService.getOrder(orderId);
    }

    @PostMapping
    OrderResponse createOrder(@Valid @RequestBody CreateOrderRequest request) {
        return orderService.createOrder(request);
    }
}
```

From this declaration, the inventory can produce two operations: `GET /api/v1/orders/{orderId}` and `POST /api/v1/orders`. Store the route template rather than logging only concrete IDs from traffic, because `/orders/1001` and `/orders/1002` belong to the same endpoint template.

### Distinguishing declared routes from actually deployed routes

A controller may sit in source code without being packaged or enabled in production. Conversely, routes can be created by plugins, frameworks, gateway filters, or runtime configs that annotation searches will not detect.

Therefore, tie source scans to commits, build artifacts, modules, profiles, and deployment environments. Static scan results serve as code evidence, not standalone proof that an endpoint is active in production.

### Example of finding routes in a repository

Code search tools can assist reviews, for example using ripgrep:

```bash
rg -n "@(Get|Post|Put|Patch|Delete|Request)Mapping|router\.(get|post|put|patch|delete)" src
rg -n "@Path\(|@GET|@POST|@PUT|@PATCH|@DELETE" src
rg -n "openapi:|swagger:|paths:" . -g '*.yaml' -g '*.yml' -g '*.json'
```

These expressions are only starting points. They do not fully understand inheritance, meta-annotations, programmatic route registration, conditional beans, or custom DSLs. Prefer framework-aware parsers/plugins and verify against actual runtime route maps.

## 4. Using OpenAPI and contracts as a normalization source

OpenAPI describes paths, HTTP methods, parameters, request bodies, responses, authentication schemes, and operation metadata. An inventory can import multiple OpenAPI documents and normalize operations by environment and service.

Abbreviated example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.4.0
servers:
  - url: https://api.example.com
paths:
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Order details
        '404':
          description: Order not found
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

Contracts can be enriched with owner, data classification, environment, lifecycle, and security contact via extensions or metadata inside the inventory system. Never equate having `security` in OpenAPI with an endpoint being properly secured: verify runtime configuration, audience, scopes, and object-level authorization.

OpenAPI may omit internal routes, dynamic routes, framework endpoints, or actual gateway behavior. Use contracts as a key source while still reconciling against runtime sources.

## 5. Inventorying API Gateways, ingresses, and load balancers

Gateways/ingresses typically centralize routing and edge policies. Configurations here show which hostnames/paths clients can use to reach which upstreams and which control layers are enforced.

Information to collect:

- Gateway, listener, hostname, port, TLS certificate, and environment.
- Route path, method, path matching, priority, and rewrite/strip-prefix rules.
- Upstream service, cluster, target group, or destination.
- Authentication plugins, JWT validation, API keys, mTLS, or other policies.
- Rate limits, quotas, body sizes, timeouts, CORS, and IP restrictions.
- Public/private exposure, source allowlists, and network zones.
- Route status, creation/modification timestamps, config versions, and owners.

### Watch out for route rewrites and wildcard routes

A gateway may accept `/public/orders/{id}` and rewrite it to `/internal/v2/orders/{id}`. If the inventory records only the public path or only the backend path, operations teams will miss the link between the two endpoints.

Wildcard routes like `/api/**` can expose new service endpoints without separate review. A catch-all route or proxy pass to an upstream can accidentally make internal APIs publicly reachable. Record both public path and upstream path, alongside method, match priority, and rewrite rules.

### Never assume all requests traverse the gateway

A backend may have a `LoadBalancer`/`NodePort`, a second ingress, a service mesh ingress, internal DNS, or direct access addresses. Reconcile listeners and network paths against cloud load balancers, Kubernetes Service/Ingress/Gateway API resources, and network policies. If the gateway is the only layer enforcing auth while the backend remains directly reachable, policies can be bypassed.

## 6. Inventorying hostnames from DNS and service discovery

DNS helps locate hostnames that may lead to APIs or services. Common record types:

| Record | Meaning | Value to inventory |
|---|---|---|
| `A` | Hostname to IPv4 | Locates target IP and network zone |
| `AAAA` | Hostname to IPv6 | Avoids missing IPv6-only endpoints |
| `CNAME` | Alias to another hostname | Tracks alias chains and destination services |
| `SRV` | Service, port, and target | Can uncover service discovery for protocols/APIs |
| `TXT` | Metadata or domain verification | Can aid classification, though not an API route source |
| Wildcard DNS | Multiple hostnames resolve identically | Requires verifying which hosts are actually served |

Collect internal authoritative zones, cloud DNS, private DNS zones, service registries, and public records within authorized scope. For Kubernetes, combine Service, Ingress, Gateway API, and cluster-managed DNS.

### Tracking CNAMEs and dangling records

A CNAME may point to a deleted cloud or SaaS resource. If the target resource is no longer owned while the DNS record persists, the hostname can become a dangling record vulnerable to subdomain takeover depending on provider mechanics.

The inventory should record CNAME chains, current targets, TTLs, resolution status, and owners. An unresolvable record or unconfigured target error does not automatically prove takeover feasibility; verify against the target service and remediate through domain management workflows.

### DNS does not describe endpoints

A single hostname can serve hundreds of paths and methods via a gateway. DNS only indicates where a name resolves, not which APIs exist on that hostname. Conversely, internal services may be called by service name or discovery registry without any public hostname.

Do not rely on zone transfers or unrestricted DNS scanning to explore outside authorized scope. DNS collection must follow domain governance permissions and organizational policies.

## 7. Discovering APIs from traffic and runtime telemetry

Traffic shows which endpoints are actually invoked. This is essential for detecting APIs absent from documentation or intended configurations.

Telemetry sources can include:

- API gateway access logs and analytics.
- Ingress/load balancer access logs.
- Service mesh telemetry or proxy access logs.
- Application access logs and framework route metrics.
- Distributed tracing and HTTP/RPC spans.
- WAF/security events and network flow logs.
- Message broker or event consumer telemetry if the inventory extends to asynchronous APIs.

Minimum fields to collect:

- Timestamp and environment.
- Host, method, route template, and service/upstream.
- Status code, latency, and request/response bytes.
- Verified caller/client identity in an appropriate identifier format.
- Authentication result, policy decision, or auth scheme as metadata.
- Trace/request ID and telemetry source.

Never log raw `Authorization` headers, cookies, API keys, token-bearing query strings, or full bodies solely to build an inventory. If payload analysis is needed, use schema metadata or policy-filtered sampling.

### Route templates matter more than raw URLs

Traffic logs can contain millions of URLs like `/orders/123`, `/orders/124`, `/orders/125`. The inventory must normalize them to `/orders/{orderId}` to count endpoints, assign owners, and compare against OpenAPI.

Normalization must avoid merging distinct routes by mistake. For instance, `/users/me` may be a distinct static route rather than `/users/{id}`; `/files/{fileName}` may have different matching rules. Use route templates from frameworks/gateways whenever possible instead of guessing purely with regexes.

### Traffic observation windows

An endpoint with zero traffic over 7 days is not necessarily dead. An API may run monthly, quarterly, solely during disaster recovery, or only from batch jobs. Select an observation window matching business cycles and record the observation duration, log sources, coverage, and retention.

Traffic is evidence an endpoint was called during the observation window; absence of traffic is not conclusive proof that an endpoint does not exist or is unneeded.

## 8. Normalizing and consolidating data from multiple sources

Before merging, normalize components to avoid treating the same endpoint as multiple distinct APIs or merging two different endpoints into one.

Common normalized fields include:

- Scheme, hostname, port, base path, and environment.
- HTTP method and route template.
- API/service name, version, and operation ID if available.
- Public path and upstream/internal path.
- Protocol: HTTP/REST, GraphQL, gRPC, WebSocket, or webhook.
- Owner/team, business capability, and data classification.
- Authentication mechanism, authorization policy, and exposure.
- Source evidence, timestamps, confidence, and lifecycle status.

An endpoint identity can be constructed from environment, host/service, protocol, method, and normalized route. Do not key solely by path because multiple services may expose `/health` or `/api/v1/users` on different hosts.

Example normalized record:

```json
{
  "apiId": "orders-prod-get-order",
  "environment": "production",
  "protocol": "http",
  "host": "api.example.com",
  "method": "GET",
  "publicPath": "/api/v1/orders/{orderId}",
  "upstreamService": "orders-service",
  "upstreamPath": "/internal/orders/{orderId}",
  "ownerTeam": "commerce-platform",
  "authentication": "oauth2-bearer",
  "dataClassification": "confidential",
  "exposure": "internet",
  "sources": ["openapi", "gateway", "traffic"],
  "lastSeenAt": "2026-11-18T08:00:00Z",
  "lifecycle": "active"
}
```

This record is an illustrative example. `ownerTeam`, `dataClassification`, and authentication must be confirmed from metadata or owners rather than confidently inferred solely from service names or URLs.

### Recording provenance and confidence

Each attribute should carry its source and observation timestamp. For example, host from DNS, public path from the gateway, method/route from code, and `lastSeenAt` from traffic. When two sources conflict, retain both pieces of evidence and flag for verification instead of silently overwriting.

Confidence levels such as `confirmed`, `observed`, `inferred`, or `unknown` can be used. Endpoints observed across both gateway and traffic can be confirmed active; endpoints seen only in an older OpenAPI file should be marked contract-only until deployment is verified.

## 9. Cross-referencing to find shadow, orphan, and zombie APIs

Once datasets exist from code, gateways, DNS, and traffic, compare them:

| Signal | Possible interpretation | Required action |
|---|---|---|
| In code and gateway, with traffic | Deployed and actively used API | Verify owner, policy, and data classification |
| Traffic present, missing from OpenAPI/code records | Shadow API, dynamic route, or missing data source | Identify upstream and owner; check auth/exposure |
| In code, missing from gateway | Internal API, unpublished route, or direct call path | Check service exposure and network paths |
| In gateway, missing from code | Rewrite route, out-of-scope upstream, other codebase, or stale config | Trace upstream and verify deployment |
| DNS/hostname present, missing route/traffic | Legacy host, other service, or dormant endpoint | Check target, owner, certificate, and lifecycle |
| In documentation, missing code/gateway/traffic | Stale contract or retired API | Confirm with owner before deprecating |
| Traffic hitting an older version | Clients still using legacy API | Identify callers and plan migration |
| No owner or owner no longer exists | Orphan API | Assign owner or isolate/retire per procedure |

Organizations may define `shadow API`, `orphan API`, and `zombie API` slightly differently. Publish internal criteria. For instance, a shadow API is an active endpoint unmanaged by inventory/contracts; a zombie API is an endpoint thought to be decommissioned that still receives traffic or remains reachable.

Do not automatically delete a route solely because traffic was absent over a short window. Verify owners, batch schedules, disaster recovery, partner clients, and retention requirements before modifying production.

## 10. Designing an inventory schema and storing evidence

A simple inventory schema might consist of:

```sql
CREATE TABLE api_inventory (
    api_id VARCHAR(160) PRIMARY KEY,
    environment VARCHAR(30) NOT NULL,
    protocol VARCHAR(30) NOT NULL,
    host VARCHAR(255),
    http_method VARCHAR(12),
    route_template VARCHAR(1000),
    upstream_service VARCHAR(255),
    upstream_path VARCHAR(1000),
    api_version VARCHAR(80),
    owner_team VARCHAR(160),
    exposure VARCHAR(30),
    authentication VARCHAR(80),
    data_classification VARCHAR(80),
    lifecycle VARCHAR(30) NOT NULL,
    first_seen_at TIMESTAMPTZ,
    last_seen_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE api_inventory_evidence (
    evidence_id UUID PRIMARY KEY,
    api_id VARCHAR(160) NOT NULL REFERENCES api_inventory(api_id),
    source_type VARCHAR(40) NOT NULL,
    source_ref VARCHAR(1000),
    observed_at TIMESTAMPTZ NOT NULL,
    confidence VARCHAR(30) NOT NULL,
    attributes JSONB NOT NULL
);
```

This is a conceptual schema. Real systems may need separate tables for hosts, deployments, owners, auth policies, data classifications, versions, and relationships. Evidence should preserve provenance without storing raw secrets or sensitive bodies. Enforce read access control on the inventory because internal hostnames, admin routes, and service topology are themselves sensitive information.

## 11. Attaching security posture to each endpoint

An inventory only benefits security when it enables endpoint-level evaluation. For each operation, record or link:

- Authentication: public, session, OAuth bearer, API key, mTLS, workload identity, or other mechanism.
- Authorization: scopes/roles, object-level, tenant-level, and property-level policies.
- Exposure: Internet-facing, partner, internal, management plane, or restricted network.
- Data classification: public, internal, confidential, restricted, or organizational tier.
- Input controls: schema validation, body size, file types, query limits, and nested depth.
- Output controls: response DTOs, field filtering, cache policies, and error envelopes.
- Abuse controls: rate limits, quotas, concurrency, timeouts, and cost limits.
- Version/lifecycle: active, deprecated, sunset, disabled, or unknown.
- Owner, incident contact, and review date.

A route marked `authenticated` does not equal secure. You must know token audiences/scopes, object permissions, tenant isolation, and returned response data. The inventory should link to security review or test results rather than storing a simple "auth enabled" checkbox.

## 12. Prioritizing findings during remediation

Not every undocumented endpoint carries the same severity. Prioritize by exposure, data, functionality, and activity evidence.

Example evaluation factors:

| Factor | Risk increases when |
|---|---|
| Exposure | Endpoint is Internet-facing or served via a public host |
| Data | Returns personal, financial, credential, or restricted data |
| Action | Performs write, delete, admin, payment, or permission-changing actions |
| Authentication | Missing auth, weak auth, or unverified policy |
| Authorization | Missing object/tenant/property checks or overly broad permissions |
| Usage | Live traffic present, unfamiliar callers, or anomalous volume spikes |
| Ownership | Lacks an owner or accountable party |
| Lifecycle | Legacy/deprecated API remains active or version is end-of-support |

An internal scoring scale can help, but never let a composite score mask a critical condition. An unauthenticated Internet-facing admin endpoint demands urgent remediation even at low traffic. Document clear rationale and evidence so responders understand why a finding was prioritized.

## 13. Periodic discovery and reconciliation workflow

An implementation cycle can include:

1. **Define scope:** cloud accounts, clusters, repositories, domains, gateways, environments, and protocols in inventory scope.
2. **Collect source evidence:** parse code routes, OpenAPI specs, and build/deployment metadata.
3. **Collect edge evidence:** export gateways, ingresses, load balancers, route rewrites, and policies.
4. **Collect DNS/service discovery:** zones, records, CNAME chains, service registries, and targets.
5. **Collect runtime evidence:** gateway/app/mesh logs, traces, and flow metadata over a defined observation window.
6. **Normalize:** host, method, route template, protocol, environment, and version.
7. **Consolidate and reconcile:** find duplicate records, conflicting records, shadow/orphan/zombie APIs, and unowned routes.
8. **Verify:** route findings to owning teams, check deployments, and confirm lifecycles.
9. **Assess security posture:** exposure, auth, authorization, data, abuse controls, and version.
10. **Remediate and track:** fix policies, remove routes, migrate clients, or assign owners; record post-remediation evidence.

Discovery should run both on schedule and event-driven. For example, CI/CD can update the inventory on deploy; gateway config changes can trigger reconciliation; DNS changes can raise findings; and periodic traffic jobs can uncover new endpoints.

## 14. Integrating inventory into CI/CD and change management

To keep the inventory current, embed it into the development lifecycle:

- Pull requests update OpenAPI or route metadata alongside code.
- CI diffs added/removed/changed endpoints and methods against approved contracts.
- New endpoints require an owner, exposure, authentication, and data classification.
- Routes with administrative privileges or sensitive data undergo appropriate security review.
- Deployments update build version, commit, environment, and timestamp.
- Gateway config pipelines catch wildcard routes, public exposure, or unowned upstreams.
- Deprecation releases require a sunset date, client usage evidence, and a migration plan.
- Post-deploy, runtime discovery confirms endpoints actually appeared or disappeared.

Do not automatically block every endpoint change solely over an OpenAPI diff. Backward-compatible changes or unpublished internal routes may be valid; apply risk-based policies and time-bound exception workflows.

## 15. Managing API versions and lifecycles

The inventory should track versions across multiple dimensions: path version (`/v1`), contract version, build version, deployment version, and upstream version. These values need not match one another.

An endpoint can occupy these states:

| State | Meaning |
|---|---|
| `planned` | Declared but not yet deployed |
| `active` | Currently served and supported |
| `deprecated` | Still operating, though announced for removal |
| `sunset` | Reached policy cutoff date; requires runtime verification |
| `disabled` | Turned off at controlled layers |
| `retired` | Confirmed no remaining deployments or routes |
| `unknown` | Insufficient evidence to determine |

Never transition `deprecated` to `retired` based solely on a calendar date in documentation. Check gateways, DNS, traffic, partner clients, and direct access paths. For legacy APIs, the inventory helps identify remaining callers prior to disabling routes.

## 16. Safe discovery without impacting production

Not all discovery requires active scanning. Collecting code, configs, DNS, and telemetry generally has lower impact than firing bursts of probe requests at production.

If active probing or endpoint verification is needed:

- Obtain approval and explicit scope for hosts, environments, timeframes, and methods.
- Prefer staging/test or designated health/read-only endpoints.
- Use low rate limits, timeouts, low concurrency, and an identifiable User-Agent.
- Never send write/delete payloads or inject dummy data into real business flows.
- Never brute-force paths or credentials.
- Never bypass authentication, WAFs, or network controls to "discover thoroughly".
- Abort if abnormal latency, error rates, or system load spikes appear.
- Log probes so test traffic can be distinguished from user traffic.

Active discovery is strictly a controlled verification step. Never treat scan results as the sole evidence for an API inventory, as scans miss auth-gated routes, conditionally enabled routes, or endpoints unresponsive to probe methods.

## 17. Example of reconciling all four sources

Suppose hostname `api.example.com` shows the following evidence:

| Source | Evidence |
|---|---|
| Code | `GET /api/v1/orders/{id}`, `POST /api/v1/orders` |
| OpenAPI | Describes only the two operations above |
| Gateway | Route `/api/v1/**` forwards to `orders-service`; rewrite route `/legacy/orders/**` also forwards to this service |
| DNS | `api.example.com` CNAMEs to a public load balancer; `orders.internal` is a private service name |
| Traffic | Shows `GET /api/v1/orders/{id}` and `GET /legacy/orders/{id}`; zero `POST` observed in a 30-day window |

The inventory should neither assume the legacy route is useless (since traffic exists) nor treat `POST` as dead merely because it did not appear over 30 days. Instead, identify the callers of the legacy route, the owner of the rewrite, the business cycle of `POST`, and whether the backend has alternate call paths. From there, plan to bring the legacy route into the contract, migrate clients, or sunset it per procedure.

## 18. Testing inventory quality

The inventory must be tested for coverage and accuracy:

| Test group | Question |
|---|---|
| Source coverage | Are all repositories, modules, profiles, and route DSLs scanned? |
| Gateway coverage | Are all gateways, ingresses, load balancers, and route rewrites collected? |
| DNS coverage | Are public/private zones, A/AAAA, CNAMEs, and service registries included? |
| Traffic coverage | Are gateways, applications, meshes, and relevant environments covered over a sufficient window? |
| Normalization | Do route templates collapse dynamic paths correctly without merging static routes? |
| Reconciliation | Do cross-source findings include evidence, owners, and remediation status? |
| Lifecycle | Are deprecated/retired APIs verified with runtime and deployment evidence? |
| Security metadata | Are auth, scopes, data classification, exposure, and owners confirmed? |
| Freshness | Does the inventory record update timestamps and the latest data sources? |
| Privacy | Do logs/telemetry avoid storing tokens, cookies, bodies, and sensitive data? |

Track metrics such as: percentage of endpoints with owners, percentage with contracts, percentage of Internet-facing endpoints with verified auth policies, shadow API count, legacy routes with traffic, stale record count, and finding remediation time.

## 19. Drift monitoring and detecting new APIs

Drift occurs when actual runtime state diverges from the approved inventory. For instance, a new route appears on a gateway without OpenAPI; new public DNS is created for an internal service; traffic starts calling an admin endpoint; or a retired endpoint still receives requests.

Automated findings can be generated when:

- New routes/methods appear in gateways or runtime traffic.
- New public hostnames point to internal upstreams.
- Active endpoints lack an owner or contract.
- Auth policies are removed or scopes change outside workflows.
- Deprecated APIs retain callers past their sunset date.
- Public routes target admin/debug/actuator endpoints.
- Traffic arrives from callers or environments outside the baseline.
- Endpoints alter data classification or response schemas.

Findings must carry severity, evidence, first seen, last seen, owner, status, and remediation deadline. Avoid sending repeated alerts for an unchanged finding; update the record and notify only upon significant changes or SLA breaches.

## 20. Checklist for inventorying across code, gateways, DNS, and traffic

- [ ] Scope of repositories, clusters, domains, gateways, and environments is defined.
- [ ] Routes from source code, frameworks, OpenAPI, and dynamic routes are collected.
- [ ] Gateways/ingresses/load balancers are exported including host, method, path, rewrite, and upstream.
- [ ] Public/private DNS, CNAMEs, A/AAAA, wildcards, and service discovery are reconciled.
- [ ] Traffic from gateways, applications, meshes, and tracing is collected with clear observation windows.
- [ ] Route templates are normalized by host, method, protocol, and environment.
- [ ] Every record includes source evidence, timestamp, confidence, and owner.
- [ ] Shadow, orphan, zombie, legacy, and contractless routes are classified.
- [ ] Security posture includes exposure, authentication, authorization, data classification, and abuse controls.
- [ ] Absence of traffic is never treated as conclusive proof an API does not exist.
- [ ] A DNS record is never treated as proof a specific endpoint is active.
- [ ] Inventory is updated via CI/CD, gateway/DNS changes, and runtime discovery.
- [ ] Active discovery has scope, approval, load limits, and abort plans.
- [ ] Logs/telemetry store zero raw credentials, cookies, or sensitive payloads.
- [ ] Findings include owner, severity, evidence, deadline, and remediation status.

## Conclusion

A trustworthy API inventory must combine what code declares, what gateways deploy, what DNS routes, and what live traffic actually observes. Source code and OpenAPI describe intent; gateways and ingresses reveal exposure paths; DNS and service discovery reveal hosts/targets; and traffic reveals which endpoints were invoked over a timeframe. Normalizing these sources into an inventory with owners, environments, security posture, lifecycles, and evidence enables discovering shadow/zombie APIs, catching drift, and prioritizing remediation by risk. Maintaining continuous reconciliation through CI/CD and runtime ensures the catalog reflects the running system rather than stale documentation.
