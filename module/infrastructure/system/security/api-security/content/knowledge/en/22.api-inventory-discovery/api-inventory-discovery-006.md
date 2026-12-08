# Gateway Routes Must Match Service Contracts

## 1. Why must API Gateway routes match service contracts?

An API Gateway serves as the centralized entry point for many clients and services. The gateway receives requests, selects a route, enforces part of the security policy, and forwards requests upstream. A service contract describes the API a service actually provides: paths, methods, request/response schemas, authentication, errors, and compatibility behavior.

These two configurations must align. If the gateway and service contract diverge, the system can expose unmanaged APIs:

- The gateway publicly exposes a route absent from the contract or not intended to be exposed by the service.
- The contract specifies an endpoint requires authentication, yet the gateway route permits anonymous access.
- The gateway checks only one HTTP method, while the upstream accepts additional methods.
- The gateway routes version v1 to a v2 service with different schemas or authorization.
- The contract lists an endpoint that the gateway fails to route, prompting clients to use a legacy path or call the service directly.
- The gateway validates requests against an old schema while the upstream interprets fields differently.
- A catch-all route or higher-priority route captures requests ahead of a more specific route.
- A route is removed from the gateway yet remains exposed through a load balancer, ingress, or another public service.

Syntactically valid gateway routes do not mean an API is protected. You must verify inventory completeness, route-to-operation mapping, authentication/authorization, schema validation, upstream identity, and behavior when versions change.

Principle: **every exposed route must map to exactly one approved operation in the contract; every published operation must have an explicit exposure status; and the gateway and upstream must enforce the same security intent.**

## 2. Distinguishing service contract, gateway route, and API inventory

These three concepts are related but do not replace one another:

| Component | Question answered | Example |
|---|---|---|
| Service contract | Which operations does the service commit to providing, and what shape do inputs/outputs take? | OpenAPI describes `POST /v1/orders` |
| Gateway route | Which requests are accepted at the edge and forwarded to which upstream? | Host `api.example.com`, method `POST`, path `/v1/orders`, upstream `order-service` |
| API inventory | Which APIs, versions, hosts, owners, and states exist across the entire organization? | Public, internal, partner, deprecated, shadow APIs |

Service contracts can be expressed in OpenAPI, gRPC/protobuf, AsyncAPI, or other formats. Gateway routes may live in gateway configurations, ingresses, service meshes, reverse proxies, load balancers, or code. The inventory consolidates these sources to present the actual API landscape.

Do not treat an OpenAPI file as a complete inventory: a route can be manually configured without a spec. Conversely, a spec may describe an undeployed or removed endpoint. Reconcile contracts against deployment configurations and runtime observations.

## 3. Defining authoritative sources and ownership

Before synchronizing routes, the organization must establish who is accountable for contracts and routes:

- Service owner is accountable for operations, schemas, semantics, and version compatibility.
- API platform/gateway owner is accountable for routes, plugins/policies, upstreams, and edge configuration.
- Security owner confirms authentication, authorization, exposure level, and protection requirements.
- Product/domain owner confirms which clients, partners, and business flows still use the API.
- Operations owner is accountable for health, rollouts, telemetry, and rollbacks.

Every API should carry minimum metadata:

| Metadata | Purpose |
|---|---|
| API/service ID | Stable identifier independent of display names |
| Contract location and version | Identifies the approved spec |
| Service owner | Accountable person/team |
| Gateway route ID | Links to route configuration |
| Upstream service identity | Target receiving requests |
| Exposure | Public, partner, internal, or private |
| Lifecycle | Draft, active, deprecated, sunset, or retired |
| Data classification | Data types and sensitivity levels |
| Authentication/authorization policy | How principals and permissions are verified |
| Rate/size/timeout policy | Resource limits |
| Last verified / source | Timestamp and reconciliation source |

Authoritative sources must be designated per information type. Contracts are authoritative for schemas/operations; gateway configs are authoritative for deployed routes; identity/policy registries are authoritative for security requirements; runtime discovery reveals what is actually invoked. No single file answers everything accurately.

## 4. Route-to-contract mapping model

A gateway route typically comprises:

- Listener/host/domain and protocol.
- HTTP method or gRPC service/method.
- Path template or route matcher.
- Header, query, or content-type conditions if applicable.
- Authentication plugins and authorization policies.
- Request validation / response transformation.
- Rate limits, quotas, timeouts, and body size limits.
- Upstream cluster/service and service identity.
- Retries, circuit breakers, observability, and lifecycle.

A contract operation also defines method, path, parameters, request body, responses, security requirements, tags, and version. Mapping must identify which route implements which operation.

Example:

~~~text
Contract operation:
  operationId: createOrder
  method: POST
  path: /v1/orders
  security: OAuth2 scope orders:write

Gateway route:
  routeId: public-orders-create-v1
  host: api.example.com
  method: POST
  path: /v1/orders
  auth: OAuth2
  requiredScope: orders:write
  upstream: order-service-v1
~~~

This is a conceptual mapping. Field names and route syntax vary by gateway product; use the actual configuration format of your operating platform.

Every route should have a stable ID referenced by telemetry, audits, policies, and deployments. Do not rely solely on URLs as identifiers because the same path can exist across multiple hosts, versions, or exposure levels.

## 5. Conditions for a route to match a contract

A mapping is considered aligned when the following elements are consistent:

| Element | What to reconcile |
|---|---|
| Host/base path | Whether public domains and prefixes match exposure/version |
| Method | Gateway permits only methods declared by the contract |
| Path | Templates, parameters, and matching rules match the contract |
| Query/header/path parameters | Names, types, required flags, multiplicity, and encoding |
| Request body | Content-Type, schema, required fields, size, and validation |
| Response | Published status codes, content types, schemas, and headers |
| Security | Authentication schemes, scopes/roles, and operation-level overrides |
| Upstream | Correct service, cluster, version, and service identity |
| Transformation | Rewrites, strip prefixes, and header mappings do not alter semantics |
| Lifecycle | Deprecated/sunset/retired states are reflected in both gateway and contract |
| Operational policy | Rates, quotas, timeouts, sizes, and retries match the operation |

Do not compare path strings naively. For example, `/users/{id}` and `/users/me` can conflict if the generic parameterized route is evaluated before the static route. Route ordering and specificity must be verified against gateway semantics.

## 6. Path matching, methods, and route precedence

### 6.1 Templates and parameters

A contract may specify `/orders/{orderId}`, while a gateway uses wildcards or regular expressions. Verify that both representations are equivalent:

- Which segments are parameters and which are literals.
- Whether empty parameters are permitted.
- Whether encoded slashes are accepted inside parameters.
- Whether trailing slashes or path case variations are permitted.
- Whether ID formats and lengths are constrained.
- Whether the route inadvertently matches deeper paths than intended.

Avoid broad wildcards such as `/api/*` when a service only publishes a specific set of operations. Wildcards can automatically expose new upstream endpoints without review.

### 6.2 Route precedence and collisions

Consider two routes:

~~~text
/users/me
/users/{userId}
~~~

If the generic parameterized route matches first, requests to `/users/me` may be processed as `userId=me`. Consequences depend on implementation: fetching the wrong object, bypassing policy, or returning confusing errors.

Check:

- Whether static routes and dynamic routes collide.
- Whether wildcard/catch-all routes shadow specific routes.
- Whether regexes suffer from backtracking or over-matching.
- Whether routes with the same method/path on multiple hosts carry different policies.
- Whether the gateway normalizes paths differently from the upstream router.
- Whether route priority remains deterministic after adding new routes.

Prefer explicit routes, minimal wildcards, and precedence tests. If two routes can match the same request, deployment should fail or require explicit priority configuration.

### 6.3 HTTP methods

The gateway should expose only the methods declared in the contract. Do not allow method wildcards or forward arbitrary methods upstream unless explicitly needed.

Pay particular attention to:

- `TRACE` and `CONNECT`, which are rarely needed for business APIs.
- `HEAD` and `OPTIONS`, which may be handled implicitly by frameworks/gateways and need explicit definitions.
- CORS preflight `OPTIONS` must not imply allowing business operations.
- `PUT`/`PATCH`/`DELETE` must enforce appropriate authorization and CSRF protection for the client type.
- Method overrides via headers or query parameters should be disabled unless required.

Also verify upstream behavior when receiving undeclared methods. The gateway should reject with `405`/`404` as appropriate rather than forwarding requests simply because a service framework provides default handlers.

## 7. Canonical paths and parser consistency

Gateways, WAFs, reverse proxies, and service frameworks may parse paths differently. A route protected on its raw path but normalized later by the upstream can create parser differentials.

Cases to test:

- Percent-encoded slashes or backslashes.
- Dot segments such as `.` and `..`.
- Double encoding.
- Unicode or invalid characters.
- Paths with consecutive slashes.
- Trailing slashes and case sensitivity.
- Duplicate query parameters.

Choose an explicit canonicalization rule and ensure the gateway and upstream use compatible interpretations. Reject ambiguous representations unless support is required. Never let a gateway authorize route A while the upstream interprets it as route B.

If the gateway rewrites prefixes, document the transformation explicitly:

~~~text
External path: /api/orders/v1/{id}
Rewrite:       /v1/orders/{id}
Upstream:      order-service
~~~

Test paths before and after rewriting, including path parameters, query strings, and headers. Avoid re-decoding or re-normalizing in another plugin.

## 8. Security policies must match contracts

Contracts and gateways must consistently represent authentication and authorization. OpenAPI can define security schemes at the root level and override them at the operation level. Understand exact semantics:

- Root-level security applies to operations by default.
- Operation-level security replaces root-level requirements.
- `security: []` on an operation explicitly marks that operation as requiring no authentication.
- Public operations must be explicitly approved, never becoming public due to an omitted configuration.

Example contract:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.4.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      security:
        - oauth2:
            - orders:write
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Created
components:
  securitySchemes:
    oauth2:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.com/oauth/token
          scopes:
            orders:write: Create orders
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
~~~

The gateway route for this operation must validate tokens for issuer, audience, and signature; enforce the `orders:write` scope; and pass trusted principal context upstream per the designed mechanism. Having a token validation plugin alone does not prove the user is authorized to create orders for a specific customer. Object-level and business authorization must still be enforced by the service.

Do not automatically infer policies from `operationId` names or tags. Security metadata must be parsed from the contract and compared against an approved policy registry.

## 9. Request and response schema validation

A gateway can validate requests before forwarding upstream, provided gateway validation stays compatible with the service's parser and schema:

- Required/optional fields.
- Data types, formats, enums, and numeric bounds.
- Nullability, defaults, and unknown fields.
- Nested objects, array sizes, and maximum depth.
- `Content-Type` and content encodings.
- Query/path/header parameters.
- Request body size and decompression limits.

If the gateway uses an outdated schema, it may reject valid new requests or pass fields interpreted differently by the upstream. If the gateway and service use different parser libraries, duplicate JSON keys or number coercion can introduce discrepancies.

Response validation is also helpful for catching drift or out-of-contract data. However, avoid validating every response synchronously on all production paths if it adds latency or leaks error details; apply it in canary, sampling, or contract tests instead. Even with gateway validation, services must still validate inputs independently because they may be called internally or via alternate paths.

Do not treat schema validation as authorization. A schema-valid request can still access another tenant's object or modify sensitive fields.

## 10. Upstream mapping and service identity

Routes must point to the exact approved upstream service and version. A wrong mapping can send requests to a service with different semantics or security policies.

Verify:

- Upstream DNS/service discovery resolves only to registered services.
- Service identity or mTLS authenticates the gateway when calling the upstream.
- The upstream authenticates the gateway/client per the trust model rather than trusting arbitrary headers from the internal network.
- Principal/tenant headers sent by clients are stripped by the gateway and reconstructed from verified tokens.
- Clients cannot control upstream host, cluster, port, or service name.
- Timeouts, retries, and connection pools fit the service.
- Health checks do not expose sensitive information.
- Routes do not inadvertently point to debug/admin endpoints.

Do not skip authorization simply because the upstream sits on a private network. If a service can be called by workers, a service mesh, or other internal paths, it still needs to verify caller identity and business permissions as designed.

## 11. Header transformation and trust boundaries

Gateways frequently add, remove, or rewrite headers. Security-relevant headers require explicit rules:

| Header/group | Rule |
|---|---|
| `Authorization` | Forward only per contract; do not log tokens; do not swap for another credential unless designed |
| `X-User-ID` / `X-Principal` | Strip client-supplied values; generate solely from verified principal if trusted by upstream |
| `X-Tenant-ID` | Derive from verified tenant context; never use raw client headers |
| `Forwarded` / `X-Forwarded-*` | Trust only from configured proxy hops; strip or overwrite untrusted values |
| `Host` / `:authority` | Set per upstream/public host contract; never allow clients to select upstreams |
| Trace/correlation ID | Validate format and length limits; must contain no secrets |
| `Content-Type` | Validate against the operation; do not rewrite to types outside the contract |

If the gateway injects identity headers, the upstream must accept those headers only from an authenticated gateway. Never allow a client to bypass the gateway directly and send `X-User-ID` to spoof a principal.

With mTLS, clearly define which certificate identity represents the gateway, how certificates rotate, and how upstreams distinguish the gateway from other services. TLS protects only the transport channel; it does not replace per-request authorization checks.

## 12. Route policies for rate, size, timeout, and retry

The inventory and contract should record operational policies per operation or operation group:

- Rate limits and quotas per tenant/client/principal.
- Concurrency and queue limits for heavy operations.
- Request/response sizes.
- Overall and upstream timeouts.
- Retry budgets, idempotency, and circuit breakers.
- Cache policies and cacheable data.
- Logging/redaction and retention.

Do not apply identical thresholds to every route. Small metadata reads and massive export endpoints carry vastly different costs. Gateway policies must reflect service contracts and upstream resource budgets.

Retries should only be enabled for idempotent operations or operations using idempotency keys. Never automatically retry a payment or order creation `POST` solely because an upstream timed out; state may already have committed. Contracts should specify idempotency semantics so gateways and clients know how to behave.

## 13. Versioning and backward compatibility

Gateway routes often outlive individual service deployments. When a contract changes, determine whether the change is compatible:

| Contract change | Common impact | Required action |
|---|---|---|
| Adding an optional response field | Old clients may ignore it, though strict parsers may fail | Contract tests and client verification |
| Adding a required request field | Breaking change for old clients | New version or timed migration |
| Removing a field/enum value | Clients may depend on it | Deprecation and migration |
| Changing field type or semantics | Can corrupt data or permissions | New version, explicit mapping |
| Changing auth scopes | Alters access permissions | Security review and client notification |
| Changing upstream service | Can alter behavior/availability | Canary and contract tests |
| Adding a new operation | May be unintentionally exposed | Exposure review and dedicated gateway route |

Path versions like `/v1` or media types are design choices; what matters is that route, contract, and upstream all point to consistent version semantics. Never route all `/v1/*` requests to the `latest` service simply for convenience.

When deprecating:

1. Mark in both contract and inventory.
2. Announce sunset dates and migration paths.
3. Monitor remaining calling clients/tenants.
4. Add `Deprecation`/`Sunset` headers per policy where appropriate.
5. Remove routes after owners confirm no legitimate consumers remain.
6. Delete the service endpoint or block direct access so no gateway-bypass path remains.

## 14. Discovery and finding routes outside the inventory

Contract files alone cannot reveal every API. Combine multiple sources to discover and reconcile:

| Source | What it discovers | Limitations |
|---|---|---|
| Gateway configuration | Configured routes | Can miss other ingresses or load balancers |
| OpenAPI/protobuf/AsyncAPI registry | Published operations | Specs can be stale or undeployed |
| Service code/annotations | Endpoints in source | Reflection/runtime plugins can create routes dynamically |
| Ingress/service mesh | Entry points and service routing | May not always understand operation schemas |
| DNS/cloud load balancers | Public hosts and listeners | Does not describe methods or schemas |
| Access logs/tracing | Actually invoked routes | Sees only traffic occurring in the observation window |
| Client/mobile SDKs | APIs integrated by clients | May contain obsolete code no longer running |
| External scans | Observable public surface | Can miss auth-gated or low-traffic routes |
| Internal scans | Internal surface | Requires appropriate scope and testing permissions |

Reconcile by route ID, host, method, path, upstream, and version. Classify discrepancies:

- In contract, missing from gateway: operation not yet exposed, missing deployment, or stale contract.
- In gateway, missing from contract: undocumented/shadow route requiring investigation.
- Runtime traffic present, missing owner in inventory: requires ownership assignment.
- Service has endpoint, gateway does not route it: may be internal-only or a direct-access path needing verification.
- Gateway route has zero traffic: may be obsolete, though check business cycles before removing.

Do not automatically delete a route solely because zero traffic is observed over a short period. Seasonal jobs, low-volume tenants, or emergency endpoints may lack regular traffic.

## 15. Detecting shadow APIs and gateway bypass paths

Shadow APIs are existing endpoints unmanaged in inventories/contracts or unknown to owners. Zombie APIs are older endpoints still running despite being considered decommissioned.

Common sources creating them:

- Services exposed via `LoadBalancer`/`NodePort` outside the gateway.
- Old ingresses or leftover routes in clusters.
- Debug/admin endpoints bound to public interfaces.
- Older service versions left running after rollouts.
- Secondary hostnames or experimental domains.
- APIs added directly in services without updating contracts.
- Internal endpoints exposed via a service mesh gateway.

Mitigations:

- Maintain an allowlist of listeners/public hosts at cloud and network edges.
- Block direct upstream access from the Internet; allow only the gateway and authorized callers to connect.
- Periodically scan ingresses, load balancers, DNS, and service types.
- Compare discovered routes against contract registries.
- Verify routes enforce authentication, authorization, and logging.
- Assign owners and lifecycles to all routes.
- Remove old endpoints after verifying consumers and preparing rollback plans.

Do not rely solely on firewalls to trust all private-network traffic. A compromised workload can call other services directly; upstreams still need service identity authentication and authorization.

## 16. Checking contracts and routes in CI/CD

Pipelines should verify contracts and gateway configs as coupled artifacts:

~~~text
Pull request
    |
    v
Parse service contract
    |
    v
Parse gateway route config
    |
    v
Normalize operation/route model
    |
    v
Compare method + path + host + version
    |
    v
Compare auth + scopes + schema + upstream
    |
    v
Breaking-change and exposure review
    |
    v
Contract tests + route tests
    |
    v
Deploy canary -> observe -> promote
~~~

Recommended gates:

1. Contract parsing and schema validation succeed.
2. Gateway config linting and route collision/precedence checks pass.
3. Every public route maps to an approved operation.
4. Every operation has an explicit exposure status: public, partner, internal, or not exposed.
5. Methods, paths, parameters, and content types match.
6. Authentication/scopes are no weaker than contracts or policy registries.
7. Upstream services/versions are on the allowlist.
8. Request validation, size, rate, timeout, and retry policies are configured.
9. Breaking changes are detected and carry approvals/migrations.
10. Integration tests confirm routes actually forward to the right upstream and reject invalid requests.

Do not compare files via plain text diffs alone. Two configs with different key orderings may share identical semantics; conversely, a single wildcard line or small route priority shift can drastically alter exposure. Parse into a normalized route model and compare semantics.

## 17. Example mapping verification using a normalized model

An intermediate model might look like:

~~~json
{
  "routeId": "public-orders-create-v1",
  "host": "api.example.com",
  "method": "POST",
  "pathTemplate": "/v1/orders",
  "operationId": "createOrder",
  "contractVersion": "1.4.0",
  "upstreamService": "order-service",
  "upstreamVersion": "v1",
  "authentication": "oauth2",
  "requiredScopes": ["orders:write"],
  "exposure": "public"
}
~~~

This is an illustrative representation for comparison, not a mandatory gateway format.

Automated invariants can check:

~~~text
assert route.method is declared by operation
assert route.pathTemplate matches operation.path
assert route.upstreamService is approved for operation
assert route.exposure is approved by API inventory
assert route.authentication is not weaker than approved policy
assert route.requiredScopes cover operation requirements
assert route.requestSchemaVersion matches contract
assert route has bounded size, timeout and rate policy
~~~

If an operation defines a specific policy, do not infer solely from root-level defaults. Resolve the effective security requirement per exact contract semantics before comparing against the route policy.

## 18. End-to-end gateway route testing

Tests should traverse real listeners and gateways in test/staging environments:

| Test | Request/scenario | Expected result |
|---|---|---|
| Exact route | Valid host, method, path | Reaches the right upstream/version |
| Unknown path | Path absent from contract | `404` or rejected at gateway |
| Wrong method | Undeclared method | `405`/rejected; not inadvertently forwarded |
| Route collision | Static path and parameter both match | Correct route precedence enforced |
| Encoded path | Slash/dot segment/duplicate slash | Gateway and upstream interpret consistently |
| Missing token | Call operation requiring auth | Rejected before business handler |
| Wrong audience/issuer | Token not intended for API | Rejected |
| Missing scope | Valid token lacking required scope | Rejected |
| Object authorization | Has scope but accesses another tenant's object | Service rejects |
| Invalid schema | Missing field/wrong type/disallowed field | Rejected per contract |
| Oversized body | Exceeds request size limit | Rejected before consuming large resources |
| Wrong upstream | Config points to different service/version | CI or deployment gate fails |
| Direct upstream | Call upstream bypassing gateway | Network/service identity policy blocks |
| Deprecated route | Call sunset operation | Behavior matches lifecycle policy |
| Header spoofing | Client sends `X-User-ID`/`X-Tenant-ID` | Gateway strips and rebuilds from trusted context |
| CORS preflight | Misconfigured `OPTIONS` | Does not inadvertently open business operations |
| Retry behavior | Non-idempotent `POST` times out | Does not create duplicate side effects |
| Response drift | Upstream returns out-of-contract field/status | Tests/monitors detect |

Tests should inspect what the upstream actually receives, not just the status code from the gateway. Use request IDs to correlate routes, policy decisions, and service logs.

## 19. Runtime monitoring and drift detection

Post-deployment, contract tests are insufficient because configurations can be altered manually, service discovery targets can shift, or another listener can appear.

Monitor:

- Route ID, host, method, path template, and upstream version.
- Request counts, `404`/`405` rates, and uninventoried routes.
- Authentication/authorization deny rates per operation.
- Request schema validation failures and response contract drift.
- Traffic to deprecated routes.
- Routes lacking owners or overdue for verification.
- Upstream target changes outside approved deployments.
- Direct-to-service traffic bypassing the gateway.
- Rate/size/timeout/retry policy drift.
- New public listeners or DNS records lacking inventory entries.

Metrics should use normalized route IDs/operation IDs, avoiding raw URLs containing user IDs as labels. Logs must exclude tokens, cookies, sensitive bodies, or secret-bearing query strings. Traces should carry service/route/version and permitted principal/tenant identifiers.

Trigger alerts when a new public route appears without a contract, a route's auth policy weakens, an upstream changes unexpectedly, traffic spikes on a deprecated endpoint, or a service receives requests bypassing the gateway.

## 20. Safe route rollouts and changes

Route changes can impact many clients simultaneously. Deployment workflows should include:

1. Review contract diffs and route diffs together.
2. Identify affected clients, tenants, and partners.
3. Run contract tests and end-to-end route tests.
4. Deploy compatible upstreams first or run new versions in parallel.
5. Canary deploy gateway routes to a small slice of traffic.
6. Monitor `4xx`/`5xx`, latency, auth denials, schema failures, and upstream distribution.
7. Gradually increase traffic once criteria pass.
8. Roll back routes and upstream mappings if drift or errors occur.
9. Update inventory/lifecycle records and notify consumers per process.

Never remove old routes before confirming consumers have migrated. Never keep old routes indefinitely simply because callers are unknown; assign an owner, set a sunset date, and monitor traffic to decide.

## 21. Common design mistakes

1. **Gateway route without a contract:** unreviewed endpoints become public.
2. **Contract exists, route absent from inventory:** clients find ways to call the service directly or hit alternate endpoints.
3. **Overly broad wildcards:** new endpoints are automatically exposed.
4. **Unrestricted methods:** upstreams accept methods outside the contract.
5. **Wrong route precedence:** generic routes capture requests ahead of specific routes.
6. **Inconsistent path normalization:** gateway inspects one route while upstream executes another.
7. **Misunderstood security inheritance:** operations become unintentionally public via security overrides.
8. **Authenticating only at the gateway:** services get called directly or object authorization is skipped.
9. **Trusting identity headers from clients:** principals/tenants get spoofed.
10. **Unpinned upstream versions:** v1 routes unexpectedly point to `latest` services.
11. **Stale gateway schemas:** request/response drift between gateway and service.
12. **Retrying non-idempotent POSTs:** side effects get duplicated.
13. **Relying solely on specs:** shadow routes, other ingresses, or load balancers are missed.
14. **Removing routes based on low short-term traffic:** breaks seasonal clients or infrequent partners.
15. **Failing to check direct upstream access:** gateway policies can be bypassed.

## 22. Workflow for reviewing gateway routes against service contracts

For each service/API:

1. Collect approved contracts and identify versions/owners.
2. Collect gateway routes, ingresses, load balancers, and service mesh mappings.
3. Collect runtime evidence to spot active routes and direct access paths.
4. Normalize operations and routes into a comparable model.
5. Reconcile hosts, methods, paths, parameters, schemas, responses, and versions.
6. Reconcile authentication, scopes, tenant context, upstream identity, and exposure.
7. Check wildcards, collisions, precedence, rewrites, and canonical paths.
8. Check rates, quotas, sizes, timeouts, retries, and idempotency.
9. Classify mismatches: undocumented, inaccessible, wrong target, weaker policy, stale contract, or obsolete route.
10. Assign owners, severity, remediation, and deadlines for each mismatch.
11. Run contract/route/security tests in CI and staging.
12. Canary deploy, monitor runtime, and update inventory/lifecycles.

## 23. Review checklist

- [ ] A versioned contract and owner exist for every exposed API operation.
- [ ] Every gateway route has a stable route ID and maps to an operation.
- [ ] Every operation has an explicit exposure state: public, partner, internal, or not exposed.
- [ ] Hosts, methods, paths, parameters, and content types match the contract.
- [ ] Route precedence, wildcards, rewrites, and canonical paths have been verified.
- [ ] Security schemes, issuers, audiences, scopes, and operation-level overrides match policy.
- [ ] Object/tenant authorization is still enforced by the service.
- [ ] Upstream services/versions are allowlisted and authenticated via service identity.
- [ ] Client-supplied identity/tenant forwarding headers are stripped and rebuilt from trusted sources.
- [ ] Request/response schemas and size limits do not drift between gateway and service.
- [ ] Rates, quotas, timeouts, concurrency, retries, and idempotency fit the operation.
- [ ] Contract diffs and route diffs are checked in CI.
- [ ] End-to-end tests cover wrong methods/paths, missing scopes, schemas, and direct upstream access.
- [ ] Discovery reconciles gateways, ingresses, DNS, service code, logs, and external surfaces.
- [ ] Shadow/zombie APIs have owners, lifecycles, and remediation plans.
- [ ] Runtime monitoring detects new routes, policy drift, and gateway-bypassing traffic.
- [ ] Rollouts include canaries, rollbacks, and consumer migration.

Gateway routes must match service contracts so the inventory accurately reflects exposed APIs and policies protect the right operations. Reconciling contracts, gateway configurations, and runtime discovery catches extra routes, missing routes, wrong methods/paths, wrong upstreams, security drift, and shadow APIs. When mappings have owners, automated CI checks, and post-deployment monitoring, the gateway becomes a verifiable contract-enforcement layer rather than merely a request forwarder.
