# Not Inventorying Shadow APIs and Legacy Versions

In the `SECURITY_API_SECURITY` module, API security must be designed per endpoint, data object, and business flow. A system that secures only documented routes can still leave other access paths open: lingering experimental endpoints, accidentally exposed internal routes, legacy API versions, legacy hostnames, unmanaged GraphQL fields, webhook callbacks, or service endpoints left over from an earlier deployment.

APIs omitted from the official catalog are often called **shadow APIs**. APIs that were once published but are no longer monitored by an owner or maintained are called **zombie APIs**. Legacy versions may still be needed for unmigrated consumers, but without a clear inventory, owner, and security policy, they easily become bypasses around newer authentication, authorization, validation, tenant isolation, or rate-limiting controls.

The anti-pattern is testing and protecting only the endpoints the development team happens to remember, without a process to discover and govern the entire API surface actively receiving traffic. The fix is maintaining an evidence-backed inventory, assigning an owner and lifecycle to every operation, verifying security parity across versions, and validating runtime exposure.

## 1. What are shadow APIs, zombie APIs, and legacy versions?

These concepts are related but distinct:

| Concept | Description | Example |
|---|---|---|
| Shadow API | An API existing or serving traffic outside the managed inventory/catalog | Route `/internal/debug-users` appears in the gateway with no owner |
| Zombie API | An old API still reachable despite being marked retired or unmaintained | `/v1/export` still works after its sunset announcement |
| Legacy version | An older version kept alive for consumer compatibility | `/v1/orders` still serves un-upgraded mobile apps |
| Undocumented endpoint | An endpoint lacking a full contract/documentation | A new controller is merged without updating OpenAPI |
| Orphaned route | A route remaining in gateway/Ingress/DNS after the service or owner changed | An old hostname points to a repurposed service |
| Exposed internal API | An API meant for internal networks/services reachable publicly or across wider trust zones | A management endpoint attached to a public load balancer |

A single endpoint can belong to multiple categories. For instance, `/v1/admin/export` is simultaneously a legacy version, a zombie API if sunsetted but not removed, and a shadow API if no team claims ownership.

### 1.1. Why do they appear?

- Developers add debug routes or temporary endpoints to troubleshoot production issues and forget to remove them.
- An old service is replaced, yet gateway routes, DNS records, or load balancers remain.
- Mobile apps or partner integrations stay on old versions longer than planned.
- Gateway rewrites create new aliases while the catalog tracks only backend routes.
- Controllers are added without updating the OpenAPI/spec.
- GraphQL schemas gain fields/mutations while the inventory only tracks the `/graphql` URL.
- Webhooks, callbacks, RPC methods, or consumer endpoints are excluded from the API governance process.
- Teams rename, disband, or transfer ownership while routes keep receiving traffic.
- Staging/test environments are exposed to the internet or share production credentials.
- A deployment rollback reintroduces an old endpoint without updating the catalog.

### 1.2. Not every old API is a shadow API

An older API version can be a legitimate part of backward compatibility. The problem is not knowing it exists, who uses it, what policies apply, and when support ends. When an older version is inventoried, owned, tested, and fully protected, it can operate safely within a managed window.

Conversely, a brand-new endpoint can become a shadow API on day one if deployed without passing through the catalog, ownership assignment, and security review. A route's age does not determine whether it is governed.

## 2. Why is lacking an API inventory a security risk?

Security controls are normally applied based on catalogs, gateway routes, OpenAPI specs, and known policies. When endpoints fall outside those sources, security teams cannot prove controls cover the whole surface.

### 2.1. Inconsistent authentication and authorization

An old route might sit outside security matchers or use a separate filter chain. Attackers who discover that route can call it directly without current authentication.

Even when the endpoint requires login, authorization can be weaker:

- Checking only that the principal is authenticated without checking functional permissions.
- Querying objects by ID without verifying owner or tenant.
- Trusting `tenantId`, `userId`, or roles from the request body.
- Serializing entities and exposing internal fields already hidden in newer versions.
- Permitting admin operations through legacy controllers.

### 2.2. Security fixes applied only to newer versions

For example, V2 adds tenant predicates and bulk request caps, while V1 still calls the legacy repository. Legitimate clients or attackers can pick V1 to bypass the new controls. If version negotiation falls back silently, callers might even be routed to the weaker contract unintentionally.

### 2.3. Internal endpoints exposed unexpectedly

Operator, debug, or service-to-service routes often assume only internal networks can reach them. Yet DNS, load balancers, Ingresses, gateway rewrites, firewalls, or service meshes evolve over time. If a route becomes public without its own authentication and authorization, network placement becomes the sole security boundary.

### 2.4. Hard-to-detect data exposure

Shadow endpoints may return:

- PII fields or internal notes removed from newer APIs.
- Lists of users, tenants, roles, or resources the caller is unauthorized to see.
- Debug metadata, feature flags, configurations, or system state.
- File exports, signed URLs, or object storage references.
- Error details, stack traces, database metadata, or internal hostnames.

Because the endpoint is missing from the inventory, data classification and log monitoring may miss it completely.

### 2.5. Unbounded abuse and cost

Legacy endpoints may lack body limits, pagination caps, rate limits, concurrency controls, or cost budgets. A bulk, export, deep search, or URL preview request can consume massive resources or trigger external providers unmonitored.

### 2.6. Inability to prove retirement

A deprecation notice does not make a route vanish. Without auditing the gateway, application, DNS, and traffic past the sunset date, an API can remain reachable months or years after the team believes it was turned off.

## 3. Commonly missed entry points

An inventory cannot rely solely on a list of `@RestController` classes or an OpenAPI file. The API surface spans multiple protocols and deployment layers.

### 3.1. HTTP REST and route aliases

Inspect:

- Versioned paths such as `/v1`, `/v2`, `/legacy`, `/internal`.
- Header-based or media-type versioning.
- Hostnames/subdomains and gateway route rewrites.
- Distinct HTTP methods on the same path.
- Trailing slashes, case sensitivity, and path normalization.
- Debug, actuator, admin, health, metrics routes, and management ports.
- Aliases introduced by reverse proxies or compatibility layers.

One backend route can be exposed under multiple public paths. Conversely, one public path can rewrite to different handlers based on headers or host.

### 3.2. GraphQL

GraphQL usually exposes a single HTTP endpoint, yet the schema may define numerous queries, mutations, subscriptions, and field resolvers. Listing `/graphql` alone tells you nothing about exposed operations.

Govern schema fields/mutations, resolver authorization, introspection policies, persisted queries, and complexity/depth limits. Check for legacy fields still receiving calls even after new clients stopped querying them. Deeply nested fields can reach cross-tenant data if resolvers omit object policies.

### 3.3. gRPC, RPC, and service-to-service APIs

Inventory services/packages/methods, listeners/ports, reflection settings, mTLS identities, authorization policies, and network exposure. An internal gRPC method is not safe merely because it has no public REST URL.

### 3.4. Webhooks, callbacks, and registered URLs

Webhook receivers, callback URLs, integration verification endpoints, OAuth redirect/callbacks, and partner event ingestion endpoints are all API surface. Verify signature checks, replay protection, tenant mapping, rate limits, and endpoint ownership.

### 3.5. Async and message-driven interfaces

APIs can be triggered via queues/topics, event subscriptions, job submissions, or worker commands. The inventory must document producers/consumers, message schemas, broker ACLs, consumer authorization, retry/DLQ paths, and side effects—never stop at the HTTP endpoint that enqueues messages.

### 3.6. Files, exports, and object storage

Signed URLs, pre-signed uploads/downloads, report exports, import jobs, and direct object storage endpoints can sit outside the gateway. Govern issuers, object scopes, expirations, HTTP methods, content types/sizes, tenant isolation, and URL lifecycles.

### 3.7. Non-production environments

Staging, QA, demo, preview deployments, sandboxes, and development hosts can hold sensitive data or credentials. They still require inventory, owners, authentication, network exposure controls, and lifetimes. Never assume a test environment carries zero risk simply because it is "not production."

## 4. Discovering live APIs through multiple evidence sources

No single data source reveals the entire API surface. Cross-reference multiple sources to spot discrepancies between design, deployment, and live traffic.

### 4.1. Design and source-code sources

- OpenAPI/Swagger documents and generated clients/SDKs.
- Spring MVC/WebFlux mappings, controllers, and functional routes.
- GraphQL schemas/resolvers, gRPC proto/service implementations.
- Webhook registrations, callback handlers, and message consumers.
- Gateway route definitions, reverse proxy configs, and service mesh routes.
- Infrastructure as Code, Kubernetes Services/Ingresses/Gateway APIs.
- API management portals, developer portals, and service registries.

Code sources show what endpoints *might* be deployed, but do not prove which networks can reach a route or whether it receives live traffic.

### 4.2. Runtime and network sources

- Gateway access logs and route metrics.
- Load balancer listeners, Ingress/Gateway APIs, and DNS inventories.
- Service mesh telemetry and internal service registries.
- Cloud asset inventories, security groups, and firewall rules.
- Internal certificate transparency logs, certificate inventories, and hostname registries.
- WAFs, API discovery tools, and network flow logs.
- Runtime endpoint/method mappings exported by frameworks or service registries.

Conduct network discovery/scans only against assets and scopes authorized by your organization. Start with passive telemetry and asset inventories; when active validation is required, bound rates, time windows, and target environments to avoid overloading systems or invoking side-effecting operations.

### 4.3. Consumer and dependency sources

- Mobile app versions and SDK usage.
- Partner integration registries and contracts.
- Service-to-service call graphs.
- Scheduled jobs, batch processes, and worker configs.
- Frontend sources, persisted GraphQL queries, and webhook subscriptions.
- Support tickets or migration records showing consumers still hitting old versions.

Consumer telemetry identifies who calls an API, but never log tokens or payloads to gather it. Rely on verified client identities, operation IDs, and versions.

### 4.4. Reconciling design against runtime

Build three sets:

1. **Declared:** endpoints/operations in catalogs and contracts.
2. **Deployed:** actual routes, listeners, and handlers deployed.
3. **Observed:** operations genuinely receiving traffic within an observation window.

Compare the sets to classify findings:

| Situation | Action |
|---|---|
| Declared + deployed + observed | Active API with telemetry |
| Declared + deployed but not observed | May be low-frequency, seasonal, or idle in the window; do not delete automatically |
| Deployed but not declared | Shadow API candidate; identify owner and assess exposure |
| Observed but not declared | Investigate route rewrites, aliases, schema operations, or unmapped logs |
| Declared but not deployed | Catalog may be stale; verify release/lifecycle before removing |
| No longer deployed but DNS/listener remains | Orphaned infrastructure requiring controlled cleanup |

Never treat "no traffic in 30 days" as proof an API is unused. Monthly batches, seasonal clients, or emergency integrations appear infrequently. Choose observation windows matching business cycles and consumer contracts.

## 5. Maintaining an API inventory with owner and lifecycle

An inventory has value only when updated alongside code changes and deployments. Manual spreadsheets without owners or CI hooks quickly go stale.

### 5.1. Minimum required fields

| Field | Purpose |
|---|---|
| API/Service ID | Stable identifier for the API family/service |
| Operation ID | Identifier for query, mutation, method, or route operation |
| Protocol/transport | REST, GraphQL, gRPC, webhook, message, file API |
| Method/path/schema | Specific contract and version |
| Exposure | Public, partner, internal, private, or admin plane |
| Environment | Production, staging, QA, sandbox, preview |
| Owner/team | Team accountable for engineering and security |
| Consumer/client | Web, mobile, partner, service, or job |
| Authentication | Session, JWT, API key, mTLS, workload identity |
| Authorization | Function, object, tenant, and property policies |
| Data classification | Public, internal, confidential, restricted |
| Abuse controls | Rate, quota, body, depth, concurrency, cost |
| Dependencies/side effects | Databases, queues, providers, outbound URLs |
| Lifecycle | Draft, active, deprecated, sunset scheduled, retired |
| First/last seen | Deployment/observed traffic timestamps |
| Replacement | Superseding version/operation |
| Evidence | OpenAPI, route ID, tests, telemetry, and deployment references |

### 5.2. Owners must be real accountable teams

Never list an individual who left the organization or an unmonitored mailing list as owner. Each API family needs an owning team, escalation contact, and explicit accountability for lifecycle and security reviews. When a service changes teams, transfer ownership in both the catalog and alerting channels.

### 5.3. Clear lifecycle states

A lifecycle can follow:

```text
Draft -> Reviewed -> Active -> Deprecated -> Sunset scheduled -> Retired
```

- `Draft`: contract under design, not serving production traffic.
- `Reviewed`: has an owner, security review, and test criteria.
- `Active`: currently supported.
- `Deprecated`: announced for removal, still operating during the transition window.
- `Sunset scheduled`: has a firm shutdown date and consumer migration plan.
- `Retired`: route/operation removed or denied at every enforcement point.

Never use `Deprecated` as an excuse to skip fixing vulnerabilities. Apply security fixes immediately to active and deprecated versions; never wait for sunset.

### 5.4. Every route must have a status and owner

CI or deployment policies should block new routes lacking an operation ID, owner, authentication policy, data classification, and contract. Temporary routes must specify an expiration and justification. Debug endpoints are not exempt from inventory merely because they are "only enabled in staging."

## 6. Stopping shadow APIs before they deploy

Post-deployment discovery is necessary, yet preventing unmanaged endpoints during development cuts down sprawl dramatically.

### 6.1. Make API contracts part of pull requests

Every route/schema change must update the corresponding OpenAPI, GraphQL schema, proto, or message schema. Pull requests should declare:

- Operation ID and owner.
- Consumers and exposure level.
- Authentication and authorization requirements.
- Request/response schemas and data classification.
- Rate/body/cost limits.
- Error contracts and audit events.
- Version/lifecycle impact.

If a route is absent from contracts or catalogs, CI can diff runtime mappings/source annotations against the contract to flag undeclared endpoints.

### 6.2. Ban debug endpoints from production

Debug, test, sample, mock, actuator env/config dump, and internal diagnostic endpoints must be excluded from production builds or locked behind dedicated policies. Do not rely solely on profile names; verify effective configurations and live listeners. If a public health endpoint is needed, return minimal data without exposing dependencies, exact versions, or secrets.

### 6.3. Default deny at gateway and service

Gateways should route only registered APIs; unmatched routes must be rejected. Services also need their own authentication/authorization so they do not treat the gateway as the sole boundary, particularly when internal load balancers or direct service access exist.

Never create a catch-all backend route and rely on documentation to state which endpoints are allowed. Never use wildcard paths for admin or internal services without granular policies.

### 6.4. Protect the API management plane

Developer portals, API catalogs, gateway admin APIs, service registries, and route configurations are sensitive control planes. Grant route/credential/policy modification rights only to authorized operators with MFA/step-up auth, auditing, and reviews. An attacker modifying the catalog/gateway can expose many endpoints at once.

## 7. Managing legacy versions without creating security bypasses

Legacy versions exist because clients cannot all migrate simultaneously. Running multiple versions safely requires shared security invariants.

### 7.1. Security parity across all active versions

Controls that must remain consistent:

- Authentication, issuer/audience, and token validation.
- Function permissions and object authorization.
- Tenant predicates and property-level filtering.
- Input validation, parser/body limits, and pagination.
- Rate limits, quotas, concurrency, and cost budgets.
- SSRF destination policies and outbound clients.
- Auditing, logging, redaction, and monitoring.
- Cache scopes, signed URLs, exports, and async workers.

Version adapters can differ in DTOs or response formats, but should translate into canonical commands/queries calling shared application services and policies. Never let V1 query the repository directly while V2 routes through an authorization service.

### 7.2. Version negotiation must never fall back to a weaker version

If a client requests an unsupported version, return an explicit contract error. Never silently fall back to V1 or a default version carrying weaker controls. Emit both requested version and resolved version in telemetry to detect unintended gateway rewrites.

### 7.3. Deprecation and sunset must have concrete dates

Deprecation notices should state the affected versions/operations, replacement, migration guide, sunset date, and support owner. Use headers/metadata such as `Deprecation`, `Sunset`, and `Link` per system contract; verify the gateway preserves consistent headers and values.

Never send a single email and leave routes open indefinitely. Monitor verified consumer/client IDs, last-seen timestamps, and traffic per operation. Account for batch schedules or seasonal cycles before concluding zero consumers remain.

### 7.4. Retire thoroughly across all layers

At sunset:

1. Reject the route/operation at the gateway.
2. Remove the handler or add an explicit deny at the application/service boundary.
3. Delete unused aliases, rewrites, listeners, and DNS records.
4. Revoke credentials/scopes exclusive to the old version, if any.
5. Clean up consumers, SDKs, and scheduled jobs.
6. Verify zero remaining traffic over an appropriate window.
7. Archive audit evidence and mark the catalog entry `Retired`.

Never remove only the gateway route if the service remains directly reachable. Never delete DNS or credentials before verifying legitimate dependencies; retirement needs an owner and safe rollback plan.

## 8. Example of inventorying and detecting drift

Suppose the catalog declares:

| Operation ID | Route | Owner | Lifecycle | Exposure |
|---|---|---|---|---|
| `orders.get.v2` | `GET /v2/orders/{id}` | Commerce API | Active | Public |
| `orders.update.v2` | `PATCH /v2/orders/{id}` | Commerce API | Active | Public |
| `orders.get.v1` | `GET /v1/orders/{id}` | Commerce API | Deprecated | Public |
| `reports.export.v2` | `POST /v2/reports/export` | Reporting API | Active | Partner |

Meanwhile, runtime discovery observes:

| Observed route/operation | In catalog? | Initial classification |
|---|---:|---|
| `GET /v2/orders/{id}` | Yes | Expected |
| `PATCH /v2/orders/{id}` | Yes | Expected |
| `GET /v1/orders/{id}` | Yes | Legacy version, needs parity review |
| `POST /v2/reports/export` | Yes | Expected, needs partner identity check |
| `GET /internal/user-dump` | No | Shadow API, verify owner/exposure immediately |
| `POST /v1/reports/export` | No | Possible alias/legacy shadow route |
| `GET /actuator/env` | No | Management exposure requiring urgent remediation |

Do not delete unknown routes immediately based on name alone. First verify source, owner, consumers, and exposure. If an endpoint is public and returns sensitive data, apply containment immediately while investigating.

### 8.1. OpenAPI operation metadata example

```yaml
paths:
  /v2/orders/{id}:
    get:
      operationId: orders.get.v2
      tags: [orders]
      security:
        - oauth2: [orders:read]
      x-api-owner: commerce-api
      x-api-lifecycle: active
      x-data-classification: confidential
      x-rate-limit-policy: orders-read
      responses:
        "200":
          description: Order representation visible to the caller
        "401":
          description: Authentication required
        "403":
          description: Operation or object access denied
```

`x-` extensions are organization-specific metadata, not standard OpenAPI fields. CI can verify they are present and match the catalog. Declaring `security` in OpenAPI does not enforce authorization at runtime; runtime security configuration and tests must still prove enforcement.

## 9. Java/Spring example: inventorying actual routes

In Spring MVC, you can inspect registered mappings to reconcile against the API catalog. Restrict any inspection endpoint to operators or run it as an internal startup/batch job; never expose full mappings to public callers.

```java
@Component
public class ApiRouteInventoryCheck implements ApplicationRunner {
    private final RequestMappingHandlerMapping mappings;
    private final ApiCatalog catalog;

    public ApiRouteInventoryCheck(
            RequestMappingHandlerMapping mappings,
            ApiCatalog catalog) {
        this.mappings = mappings;
        this.catalog = catalog;
    }

    @Override
    public void run(ApplicationArguments args) {
        mappings.getHandlerMethods().forEach((mapping, handler) -> {
            mapping.getPatternValues().forEach(path -> {
                Set<RequestMethod> methods = mapping.getMethodsCondition().getMethods();
                if (methods.isEmpty()) {
                    catalog.reportUnmapped(path, "ALL_METHODS");
                    return;
                }
                methods.forEach(method -> {
                    if (!catalog.contains(path, method.name())) {
                        catalog.reportUnmapped(path, method.name());
                    }
                });
            });
        });
    }
}
```

This illustrates Spring MVC. Mappings can include conditions on params, headers, and consumes/produces; matching path and method alone may not uniquely identify an operation. Canonicalize routes including context paths, servlet mappings, gateway rewrites, and version negotiation. WebFlux, GraphQL, gRPC, functional routes, and library-provided endpoints require dedicated inventory collectors.

Never build a public `/debug/routes` endpoint dumping all handler mappings. Emit inventory checks as startup reports/CI artifacts or to a control plane with authentication, authorization, and auditing.

### 9.1. CI gate for new routes

A CI check can compare declared catalog operations against built mappings:

```text
for each deployed operation:
    require operation_id
    require owner
    require exposure classification
    require authentication policy
    require authorization policy or explicit public justification
    require request/response contract
    require lifecycle state

if any operation is unmapped:
    fail build and request security review
```

This is policy-gate pseudocode. Maintain an explicit allowlist for framework/public-by-design endpoints such as minimal health checks; every allowlist entry must have an owner and test. Never use wildcard exemptions like `/internal/**` to bypass inventory checks.

## 10. Security review for discovered shadow APIs

When an uncataloged endpoint is found, evaluate it systematically to gauge urgency and choose remediation.

### 10.1. Verify endpoint and owner

- Which service, version, and deployment artifact owns the endpoint?
- Is there a current owner/team?
- Who created the route and what was its original purpose?
- Are legitimate consumers actively calling it?
- Through which hostnames, gateways, load balancers, or ports is it exposed?

Never guess owners from repository names or DNS alone. Rely on deployment metadata, code ownership, service registries, and team confirmation.

### 10.2. Assess exposure and authentication

- Is it intended to be public, partner, internal, or admin-only?
- Can it be reached from the internet or unintended network segments?
- Is authentication mandatory and verifying issuer/audience/client identity properly?
- Are there direct routes bypassing the gateway?
- Do debug/profile/Actuator endpoints expose configs or environment variables?

### 10.3. Assess authorization and data

- Are function permissions matched to the operation?
- Are object authorization and tenant predicates enforced?
- Does property filtering use an allowlist?
- Are there easily missed export/list/search/bulk/nested paths?
- Do responses/errors/logs expose secrets or internal metadata?

### 10.4. Assess abuse and side effects

- Are body size, parser depth, pagination, timeouts, and concurrency bounded?
- Are rate limits/quotas tied to verified identities?
- Does the endpoint send SMS/emails/payments, spawn jobs, or call external URLs?
- Do retry/idempotency controls prevent duplicate side effects?
- Do auditing and monitoring cover the operation?

### 10.5. Select action

| Review finding | Action |
|---|---|
| Legitimate endpoint missing from catalog | Register owner, contract, policies, and tests; bring under governance |
| Endpoint with no remaining consumers and no side effects | Plan retirement after verifying usage cycles |
| Public endpoint lacking authentication | Contain based on risk, then add auth or retire |
| BOLA/cross-tenant exposure present | Block operation or tighten policy immediately; determine what data was accessed |
| Debug/management endpoint exposing secrets/configs | Restrict exposure, rotate secrets if needed, and investigate access |
| Legacy version missing controls | Apply security parity or schedule sunset |
| No owner/consumer identifiable | Escalate; never leave unowned routes running indefinitely |

## 11. Testing inventory, exposure, and version parity

Security tests must verify that the catalog matches runtime and that every active route enforces controls.

### 11.1. Inventory completeness tests

- Diff controller/route mappings against OpenAPI/catalog.
- Diff gateway routes against backend service routes.
- Diff GraphQL schemas/resolvers against the operation registry.
- Diff gRPC services/methods against proto files/catalog.
- Reconcile deployed routes against observed traffic.
- Alert on new endpoints lacking owners or security classifications.

### 11.2. Exposure tests

From authorized public vantage points, verify only public-by-design routes are reachable. From unauthorized internal network segments, verify admin/management endpoints are blocked. Check legacy hostnames, listeners, ports, path aliases, and gateway rewrites.

Do not assert only that a route returns `404` at the gateway; check direct service routes and alternate listeners. Never run scans against assets outside authorized scope.

### 11.3. Security parity matrix

| Invariant | V1 | V2 | Alias/legacy | Newly discovered shadow route |
|---|---|---|---|---|
| Authentication | Test | Test | Test | Test before retaining |
| Function authorization | Test | Test | Test | Test |
| Object/tenant isolation | Test | Test | Test | Test |
| Property filtering | Test | Test | Test | Test |
| Input/resource limits | Test | Test | Test | Test |
| Rate/quota | Test | Test | Test | Test |
| SSRF/outbound policy | Test | Test | Test | Test if fetching URLs |
| Audit/logging | Test | Test | Test | Test |

Status codes may vary by contract, yet no version or alias may return data or trigger side effects forbidden by current policy.

### 11.4. Deprecation and sunset tests

- Deprecation metadata matches catalog lifecycle state.
- Consumer traffic is measured by client/version/operation.
- Retired versions return clear contract errors without falling back to another version.
- Gateways, applications, and direct listeners all reject retired routes.
- Credentials/scopes exclusive to old versions are revoked on schedule.
- No scheduled jobs or workers invoke retired logic.

### 11.5. Runtime drift testing

Post-deployment, export effective route mappings and exposure configurations from the running environment. Compare against approved artifact/config digests. Detect unexpected new routes, listeners, wildcard policies, or debug endpoints.

## 12. Monitoring and detecting orphaned APIs

The inventory must be periodically reconciled against runtime. Monitoring catches drift faster than manual reviews.

Useful metrics/events:

- New routes/operations appearing in gateway or service mappings.
- Traffic hitting deprecated or retired versions.
- Requests hitting paths/hosts without an operation ID.
- APIs lacking an owner or having an inactive owner.
- New public routes or new listeners/ports opened.
- Rates of `401`, `403`, `404`, `410`, `413`, and `429` by operation/version.
- Last-seen consumers/clients on legacy versions and timestamps.
- Deprecation usage and post-sunset traffic.
- API catalog drift across declared, deployed, and observed sets.

Avoid high-cardinality raw paths/resource IDs as metric labels. Normalize to route templates and operation IDs. Detailed request logs must adhere to redaction, access control, and retention policies.

### 12.1. Alerting for zombie APIs

If a `Retired` route still receives requests, check gateway aliases, DNS, CDN caches, direct service paths, and unmigrated consumers. If a route was removed yet traffic persists on an old hostname, an uncleaned listener or backend mapping may still exist.

Never automatically reopen a retired route solely to appease an old client. Verify the consumer, assess risk, and provide a migration path or time-bound exception.

### 12.2. Periodic reviews

Review the inventory per release cycle and periodically by risk tier. Public/partner/admin APIs, APIs handling sensitive data, and APIs triggering costly side effects require more frequent reviews than low-risk internal endpoints. Reviews must audit owners, consumers, data classification, policies, and lifecycle state.

## 13. Safe retirement process

Removing an API without breaking legitimate consumers requires usage data and planning.

1. Identify the route/operation/version and all aliases.
2. Identify consumers via verified client identities and telemetry over a suitable window.
3. Confirm the replacement API and schema/permission differences.
4. Announce deprecation, sunset date, and migration guide.
5. Keep applying security fixes throughout the deprecation period.
6. Monitor traffic, assist consumers, and set owned/expiring exceptions if needed.
7. Disable the route at gateway and application, and clean up listeners/DNS/credentials/consumers.
8. Verify from public/internal vantage points and direct service routes.
9. Update catalog state to `Retired` and retain evidence.

If a severe vulnerability is discovered, immediate disabling before sunset may be required. In that case, notify consumers via incident processes and offer safe workarounds; never delay containment merely to honor a deprecation schedule.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Relying solely on OpenAPI | Misses undeclared routes | Reconcile code, gateway, runtime, and traffic |
| Inventorying only REST paths | Misses GraphQL fields, gRPC, webhooks, and async | Inventory by operation/protocol |
| Missing owner | Nobody patches or retires the endpoint | Mandatory team owner and escalation contact |
| Treating internal network as auth | Direct exposure or lateral movement | Authentication/authorization at service boundary |
| Patching only the latest version | Legacy versions become bypasses | Security parity across all active versions |
| Announcing deprecation without sunsetting | Zombie APIs remain active | Sunset dates, telemetry, and retirement verification |
| Deleting gateway route while forgetting backend | Direct access keeps working | Remove across all enforcement points and listeners |
| Trusting short-term zero traffic | Breaks batch/seasonal consumers | Observation windows matching business cycles |
| Leaving staging debug endpoints public | Leaks configs, data, or secrets | Network restrictions and separate auth; never expose debug |
| Using wildcard allowlists | Uncataloged routes get exposed | Default deny and explicit route registration |
| Testing only status codes | Data leaks/side effects still occur | Inspect responses, DB, queues, and providers |
| Updating catalog manually post-deploy | Inventory quickly goes stale | CI/deployment gates and runtime reconciliation |

## 15. Pre-release review checklist

- [ ] Inventory covers REST, GraphQL, gRPC/RPC, webhooks, async, file/export, and management endpoints.
- [ ] Declared, deployed, and observed API surfaces are reconciled.
- [ ] Every API/operation has an ID, owner, exposure, environment, and lifecycle state.
- [ ] Authentication and authorization are documented per operation, object, tenant, and property.
- [ ] New routes cannot deploy to production without contract/owner/policy.
- [ ] Gateway enforces default deny; services enforce appropriate security boundaries when called directly.
- [ ] Debug, test, actuator, and management endpoints are not exposed beyond design.
- [ ] Legacy versions have consumer inventories, security parity tests, and sunset dates.
- [ ] Version negotiation never falls back to weaker routes.
- [ ] Deprecation/sunset includes migration guides, telemetry, and owners.
- [ ] Retirement removes routes across gateway, application, listeners, DNS, and async consumers.
- [ ] APIs enforce appropriate body/parser/rate/quota/concurrency/cost limits.
- [ ] SSRF/outbound integrations and side effects are controlled.
- [ ] Logs/traces/audits enforce redaction, access control, and retention.
- [ ] Runtime route/exposure drift is detected post-deployment.
- [ ] Tests cover inventory completeness, public/internal exposure, and version parity.
- [ ] Direct service routes and alternate hostnames/ports are audited.
- [ ] Short-term absence of traffic is not treated as proof an API is unused.
- [ ] Retired APIs are verified to receive zero traffic and catalog records hold evidence.

## Conclusion

Failing to inventory shadow APIs and legacy versions leaves organizations blind to active entry points, their consumers, and which security policies apply. Reconcile contracts, source code, gateways, infrastructure, consumers, and telemetry; maintain an inventory with owners, exposure, data classification, and lifecycles; enforce security parity across all active versions; and verify retirement at both gateway and service layers. An API is truly governed only when its catalog state matches what is deployed and serving traffic.
