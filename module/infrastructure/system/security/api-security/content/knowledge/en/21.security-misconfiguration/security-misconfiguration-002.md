# Unnecessary HTTP methods or endpoints

Every publicly exposed HTTP method and endpoint opens another path for clients to interact with the system. If an API inadvertently allows unused methods, retains test endpoints, or exposes administrative routes, attackers gain additional opportunities to probe and exploit unintended functionality. This risk commonly arises from overly broad default configurations, unremoved legacy routes, controllers using generic mappings, or mismatched policies between gateways and applications.

An API's **attack surface** is the set of points through which external users or systems can interact with it. Reducing the attack surface means exposing only the endpoints and HTTP methods that genuinely serve business needs, enforcing appropriate permissions for each operation, and removing access paths that are no longer needed. This does not replace authentication, authorization, or validation; it reduces the number of paths those controls must protect.

In API Security, endpoints should be managed through an inventory with owners, purposes, consumers, and lifecycle statuses. Each route should map only explicitly designed HTTP methods. Methods such as `TRACE`, `CONNECT`, or WebDAV methods are generally unnecessary on application APIs and should be disabled at the web server or proxy if there is no specific need. `OPTIONS` and `HEAD` should be evaluated individually because they may serve CORS preflight requests or metadata checks.

## 1. Why do extra methods and endpoints create risk?

An API may work properly with `GET /api/orders/{id}` and `POST /api/orders`, yet the server or controller configuration might inadvertently accept `PUT`, `DELETE`, `TRACE`, or other methods. Similarly, a system might publish only `/api/v1/orders` to clients while still leaving `/internal/debug`, `/test`, `/admin`, `/old-api`, or actuator endpoints on the same host.

These extra access paths can introduce the following risks:

- **Bypassing application assumptions:** a method unused by the UI can still be called directly with an HTTP client or script.
- **Executing unintended actions:** if a route unintentionally allows `PUT` or `DELETE`, data may be modified or deleted.
- **Exposing implementation details:** debug, metrics, schema, health detail, or API documentation endpoints can reveal versions, topology, service names, and configurations.
- **Bypassing controls at one layer:** the gateway restricts to `GET` and `POST`, while the backend still has a `DELETE` route; or a proxy blocks a method, while an internal path calling the application directly does not.
- **Increasing discoverability:** method discovery, route aliases, and old endpoints help attackers map functionality and unpatched versions.
- **Creating authorization bypasses:** legacy endpoints may lack object-level, tenant, or property-level checks present on newer endpoints.
- **Complicating monitoring and maintenance:** duplicate routes, method overrides, or multiple aliases lead to inconsistent logs, rate limits, and policies.

Not every rarely used method is a vulnerability. The risk lies in methods or endpoints being enabled without a clear purpose, owner, access control, and operational lifecycle.

## 2. Endpoint and method inventory

Before disabling a route, you need to know what the system is actually exposing. Do not rely solely on OpenAPI documentation, as it may be outdated or omit dynamically generated routes, internal endpoints, and web server configurations.

An inventory should combine:

- Route mappings in framework controllers and each service's router.
- Published OpenAPI specifications or API catalogs.
- Configurations of ingress, reverse proxies, API gateways, load balancers, and web servers.
- Administrative, health, metrics, debug, schema, documentation, and test fixture endpoints.
- Access logs and telemetry by route template/method over a representative period.
- Consumers, service owners, business purposes, data types, and sensitivity levels.

A minimal inventory table might look like this:

| Route | Required methods | Consumer | Owner | Status |
| --- | --- | --- | --- | --- |
| `/api/orders` | `GET`, `POST` | Web app, mobile app | Orders team | Approved public API |
| `/api/orders/{id}` | `GET`, `PATCH` | Web app, mobile app | Orders team | Approved public API |
| `/api/orders/{id}/cancel` | `POST` | Web app | Orders team | Business action with dedicated permission |
| `/actuator/health` | `GET` | Orchestrator | Platform team | Management network / health probe only |
| `/actuator/env` | Not public | No public consumer | Platform team | Disabled or strictly restricted |
| `/api/v1/legacy-export` | No longer needed | Legacy consumers migrated | Data team | Sunsetting then removing |

The example above only illustrates classification. Actual methods and routes must be confirmed with owners and consumers before making changes.

### 2.1. Classifying endpoints by scope

Routes can be classified into:

- **Public/business API:** serves external consumers or user applications; requires clear contracts and authorization.
- **Internal service API:** intended only for authenticated workloads/services; requires network policies, workload identity, and least privilege.
- **Management/operations API:** health, metrics, diagnostics, configuration, and administration; requires a separate host/network or strong authentication.
- **Development/test API:** mocks, seeds, debug, fixtures, profiling; must not be publicly deployed in production.
- **Deprecated API:** legacy versions or routes being sunset; must have an owner, deadline, and removal plan.

Do not treat the word `internal` in a URL as a security control. Internal routes can still be reached if networks, gateways, or workload identities are misconfigured.

### 2.2. Detecting undeclared routes

Compare actual routes against the API catalog to find ownerless endpoints or routes missing from the contract. Inspect routes generated by annotations, servlets, filters, actuators, static file servers, and reverse proxies. A route absent from OpenAPI does not mean it does not exist.

Traffic logs show which endpoints are in use, but zero recent traffic does not prove an endpoint is safe to delete. Monthly batch jobs, infrequent partner integrations, or rare emergency workflows may depend on it. Before removing a route, notify consumers, observe a full business cycle, and confirm with the owner.

## 3. Allow only necessary HTTP methods on each route

HTTP methods express the type of operation a client requests. Do not enable all methods on every route and expect controllers or the frontend to self-restrict.

| Method | Common meaning | API considerations |
| --- | --- | --- |
| `GET` | Read representation; defined as safe | Allow reading data only within authorization scope; produce no business side effects. |
| `HEAD` | Same as `GET` without response body | Keep if consumers need metadata; enforce authorization and avoid leaking sensitive metadata. |
| `POST` | Submit data for processing or action | Used for commands/operations; requires validation, authorization, and idempotency where appropriate. |
| `PUT` | Create/replace representation at URI; idempotent by HTTP semantics | Enable only when the API supports full-resource replacement per contract. |
| `PATCH` | Apply partial modification | Restrict fields, check property authorization, and define null/omitted semantics. |
| `DELETE` | Delete or request deletion of a resource; idempotent by HTTP semantics | Enable only for routes with deletion business logic; check object, state, and dedicated permission. |
| `OPTIONS` | Query communication options for a resource | May be needed for CORS preflight or discovery; limit exposed information and methods. |
| `TRACE` | Echo request for diagnostics | Usually disabled on production APIs because it can reflect sensitive headers/data. |
| `CONNECT` | Establish a tunnel to a target | Only for dedicated proxies/tunnels; unnecessary on typical application APIs. |
| WebDAV (`PROPFIND`, `PROPPATCH`, `MKCOL`, `COPY`, `MOVE`, `LOCK`, `UNLOCK`) | WebDAV resource management operations | Disable if the application does not provide WebDAV; if enabled, enforce clear authorization and limits. |

Safe or idempotent HTTP semantics do not automatically make a request safe. `DELETE` is idempotent in semantics yet still destructive; `PUT` is idempotent yet can overwrite data. Authorization and validation must always be based on the actual action.

Some frameworks automatically support `HEAD` for `GET` routes and automatically generate `OPTIONS` responses listing a route's methods. Therefore, inventories must verify actual runtime behavior rather than just searching source code for `@HeadMapping` or `@OptionsMapping` annotations.

### 3.1. Do not use generic mappings when only one method is needed

In Spring MVC, `@RequestMapping` without a `method` attribute can match multiple HTTP methods. If an endpoint only reads data, use `@GetMapping`; if it creates resources, use `@PostMapping`; if it updates, choose `@PutMapping` or `@PatchMapping` per the contract.

Overly broad mapping example:

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    @RequestMapping("/{id}")
    ReportView getReport(@PathVariable UUID id) {
        return reportService.get(id);
    }
}
```

Explicit method mapping:

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    @GetMapping("/{id}")
    ReportView getReport(@PathVariable UUID id) {
        return reportService.get(id);
    }
}
```

Explicit mappings allow the framework to return `405 Method Not Allowed` when a route exists but the method is not declared, instead of inadvertently routing the request to a handler not designed for that method. Controllers still require service-layer authorization and must not rely on mapping annotations to grant object access.

### 3.2. Permissions must align with methods and actions

`GET /api/orders/{id}` and `DELETE /api/orders/{id}` may share a resource path yet require different permissions. Authorization configuration must distinguish `orders:read` from `orders:delete`; never grant deletion rights just because a caller can read an order.

Spring Security example:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders:create")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                .hasAuthority("SCOPE_orders:update")
            .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                .hasAuthority("SCOPE_orders:delete")
            .anyRequest().denyAll()
        )
        .cors(Customizer.withDefaults());

    return http.build();
}
```

This is an illustrative example; applications must configure authentication, CORS allowlists, and CSRF appropriate to the client type. The `anyRequest().denyAll()` rule closes unconfigured requests by default, but it does not replace MVC method mappings or object-level authorization in services. When configured properly, the CORS filter handles preflight requests before authorization; do not broaden `Access-Control-Allow-Methods` just to let requests pass. Verify matcher ordering and specific routes so broad rules do not shadow narrow ones.

## 4. Handling unsupported methods properly

When a route exists but the method is not permitted, the server typically returns `405 Method Not Allowed` and may include an `Allow` header listing supported methods. If the route does not exist, return `404 Not Found`. If the server does not recognize an extension method, it may return `501 Not Implemented` per HTTP semantics.

Do not turn every unknown method into `200 OK`, fall back to `GET`, or silently perform a different action. Also avoid returning internal details in the error body.

Example:

```http
DELETE /api/reports/123 HTTP/1.1
Host: api.example.com
```

If the report only supports reading:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, OPTIONS
Content-Type: application/problem+json
```

The `Allow` list must accurately reflect the contract and not advertise unnecessary internal methods. If an endpoint should not be discoverable by unauthorized callers, an organization can use an appropriate response policy to reduce enumeration, provided it is consistent and does not break semantics for supported consumers.

### 4.1. Disabling TRACE and dangerous methods at the server layer

Unused methods should be disabled at the web server, container, or reverse proxy where requests are first received. For example, configure connectors to reject `TRACE`, disable WebDAV modules if unused, and do not enable `CONNECT` proxy tunneling on API virtual hosts.

Do not rely solely on controllers, because some methods may be handled by the web server, servlet container, static resource handler, or proxy before reaching the application. After making changes, test externally through the production-like ingress as well as internal paths.

### 4.2. CORS and OPTIONS

Browsers may send `OPTIONS` preflight requests to ask whether the server permits the intended origin, method, and headers. Do not mechanically block all `OPTIONS` requests if the API requires CORS. CORS configuration must restrict specific origins, methods, and headers; only return `Access-Control-Allow-Methods` for genuinely supported methods.

CORS is a browser policy, not server-side authorization. Scripts, mobile apps, or non-browser HTTP clients can still call endpoints directly. Therefore, every method must still enforce business-level authentication and authorization. Never use `Access-Control-Allow-Methods` as the sole control to forbid `DELETE` or `PUT`.

`OPTIONS` can also be used to discover supported methods. Provide only information aligned with the public contract; avoid exposing administrative or internal endpoints through discovery on public hosts.

## 5. Controlling method override and request normalization

Some applications or proxies support method overrides via headers like `X-HTTP-Method-Override` or form parameters like `_method`, typically so older clients can send methods not directly supported. If overrides are handled inconsistently between the gateway, WAF, and backend, attackers can exploit this to bypass rules based on the original HTTP method.

For example, the gateway allows only `POST`, but the backend reads `X-HTTP-Method-Override: DELETE` and performs a deletion. The gateway logs a `POST` while the application executes a `DELETE`.

Mitigations:

- Disable method override if no consumer genuinely needs it.
- If needed, support it only on specific routes and for authenticated clients.
- Normalize the method once at a trusted boundary before applying authorization, rate limiting, auditing, and routing.
- Ensure the gateway, WAF, application, and logging use the same effective method.
- Reject requests with conflicting method overrides or multiple override sources.
- Do not allow clients to alter the method after authorization decisions have been made.

Do not just strip the header at one layer and assume downstream layers ignore it. Test the actual path and verify which method override filters are enabled in the framework or container.

## 6. Removing test, debug, and administrative endpoints from the public surface

Unnecessary endpoints are not just extra HTTP methods. Routes added for development, testing, or operations can also expand the attack surface if published on a public host.

Categories to review:

- `/debug`, `/test`, `/mock`, `/seed`, `/fixtures`, `/internal`.
- Endpoints enabling profiling, heap dumps, thread dumps, or diagnostics.
- Spring Boot Actuator endpoints such as `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump`, `/actuator/threaddump`.
- Swagger UI, OpenAPI JSON/YAML, GraphiQL, GraphQL introspection, or API explorers if not needed publicly.
- Endpoints managing users, roles, feature flags, job schedulers, and system configuration.
- Legacy routes, old aliases, sunset API versions, or temporary backup/export endpoints.
- Static files, backup archives, log files, or configuration files misplaced under the web root.

Not all health, metrics, or documentation endpoints must be deleted. They should be classified and exposed by purpose: minimal health probes may serve only orchestrators; metrics only the monitoring network; API documentation can be published under controlled access. Administrative endpoints should sit on a separate management port/host or private network and require authentication, authorization, and auditing.

### 6.1. Example of restricting Spring Boot Actuator

Expose only operational endpoints that are genuinely needed:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
```

This example limits the list of web-exposed endpoints and hides health details from regular callers. Configure dedicated security and network controls for `prometheus` and administrative endpoints, because `exposure.include` does not authenticate callers on its own. Do not expose `env`, `configprops`, `heapdump`, or `threaddump` publicly without a clear use case and protective controls.

### 6.2. Debug routes and environment-based configuration

Do not run a production profile with debug endpoints and rely on the frontend not calling them. Exclude development/test endpoints from production artifacts or configuration; verify build and deployment settings so the wrong profile is not activated. If diagnostic endpoints are operationally required, restrict them via management network, workload identity, or administrative permissions and audit every access.

## 7. Removing old routes across the API lifecycle

Legacy endpoints often linger longer than expected because consumers have not migrated or no one takes ownership. Establish a controlled sunset process:

1. Identify the route, method, consumers, owner, and related data/side effects.
2. Check traffic and dependencies across a full business cycle, including batch jobs and low-frequency consumers.
3. Announce deprecation, provide replacement routes, and set a migration deadline.
4. Return `Deprecation`/`Sunset` headers or migration details per contract where appropriate.
5. Track remaining callers, work with owners, and set a cutoff date to stop accepting requests.
6. Disable the route at the gateway and application, and remove unused mappings, tests, and configurations.
7. Verify the old route no longer triggers side effects and no other alias still reaches the old handler.
8. Update the API catalog and inventory.

Do not delete a route solely because recent logs show no traffic. An integration might run monthly/quarterly or only during incidents. Confirm with owners and consumers before removal.

## 8. Synchronizing policies across gateway, proxy, and application

A request typically traverses multiple layers:

```mermaid
flowchart LR
    A[Client] --> B[WAF / CDN]
    B --> C[API Gateway / Ingress]
    C --> D[Reverse Proxy / Web Server]
    D --> E[Framework Router]
    E --> F[Authorization and Service]
```

Each layer can interpret methods, paths, headers, and routes differently. Method policies must be aligned:

- WAF/gateway forwards only required methods per route.
- Reverse proxies and web servers disable unused extension methods.
- Framework routers declare only required methods.
- Authorization differentiates permissions by method/action.
- Logging and rate limiting use the normalized method.
- Internal services still verify permissions if reachable outside the gateway.

If blocked only at the gateway, a route may still be callable via an internal load balancer or service-to-service path. If blocked only at the application, the web server may process `TRACE`, WebDAV, or static resources before the request reaches the controller. Test both public ingress and supported internal paths.

### 8.1. Path normalization and route aliases

A method allowlist is insufficient if the same handler can be reached via multiple path aliases or different normalization behaviors. Review trailing slashes, case sensitivity, encoded path separators, duplicate slashes, path parameters, rewrite rules, and route aliases between the gateway and the framework. Never let the gateway inspect `/admin` while the backend normalizes a different path into the administrative route.

Define canonical routes and normalize once at a trusted boundary. Downstream layers must use the same path representation; authorization must execute against the route actually dispatched. Test encoding variants and rewrites according to the framework in use.

## 9. Examples of testing methods and endpoints

Testing must verify supported methods, rejected methods, method-level permissions, and unpublished endpoints.

| Scenario | Request | Expected result |
| --- | --- | --- |
| Supported method | `GET /api/orders/123` with read permission | Returns data within permitted scope. |
| Unmapped method | `DELETE /api/reports/123` when route only supports GET | `405` if reaching MVC mapping; may be `403` if security filter denies earlier; no side effects. |
| Non-existent route | Call a removed test endpoint | `404` or defined response policy; does not invoke old handler. |
| Dangerous method | `TRACE /api/orders` | Rejected at server/proxy as configured. |
| Unused WebDAV | `PROPFIND /api/orders` | Rejected; no WebDAV handler exposed. |
| CONNECT | `CONNECT api.example.com:443` to API virtual host | Does not establish a tunnel through the API host. |
| Valid CORS preflight | `OPTIONS` with configured origin/method | Returns appropriate CORS headers without opening methods beyond allowlist. |
| Invalid CORS preflight | Disallowed origin or method | Does not grant corresponding `Access-Control-Allow-Origin/Methods`. |
| Method override | `POST` with `X-HTTP-Method-Override: DELETE` | Ignored or rejected per policy; does not execute unintended DELETE. |
| Missing method permission | User with `orders:read` calls DELETE | `403`; data is not deleted. |
| Management endpoint | Anonymous caller requests `/actuator/env` | Inaccessible; endpoint is not public. |
| Legacy route | Consumer calls sunset route after deadline | Route disabled per plan; no legacy side effects executed. |

### 9.1. Spring MockMvc test example

```java
@Test
void reportEndpointRejectsDelete() throws Exception {
    mockMvc.perform(delete("/api/reports/{id}", reportId)
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports:read"))))
        .andExpect(status().isForbidden());

    assertThat(reportRepository.existsById(reportId)).isTrue();
}
```

This illustrative test runs with a `SecurityFilterChain` that includes `anyRequest().denyAll()`, so `DELETE` is rejected with `403` before reaching MVC handler mapping. To test router behavior independently, write an MVC-only test without security filters and verify `405 Method Not Allowed`. The contract should specify expected behavior per processing layer; in all cases, disallowed methods must produce no side effects.

### 9.2. Testing the actual deployment

MockMvc cannot test WAF, ingress, reverse proxy, or connector configurations. Run smoke tests in an integration/production-like environment by sending unused methods to the actual hostname and verifying they are blocked at the expected layer. Inspect `Allow`, CORS headers, redirects, and path rewrites; confirm no unexpected debug or actuator endpoints exist.

## 10. Monitoring and change governance

Monitor requests by route template and method to detect unusual methods, legacy routes still receiving traffic, or ownerless endpoints. Useful signals include:

- Requests using `TRACE`, `CONNECT`, or WebDAV methods on API hosts.
- Methods absent from OpenAPI/API catalogs.
- Sudden spikes in `405`, `404`, or `403` rates on a route.
- Requests to debug, admin, actuator, or legacy endpoints from public networks.
- Method override headers appearing outside registered clients/routes.
- A route receiving methods outside its baseline or contract.
- Consumers continuing to call deprecated endpoints past the sunset deadline.

Logs should record the route template, normalized method, principal/client, decision, status, source network at an appropriate level, and correlation ID. Do not log access tokens or sensitive payloads. Alerts should have an owner and response guide; some unusual requests may be routine Internet scanners, so evaluate frequency and impact before blocking legitimate clients.

Every endpoint/method change should undergo review: requester, purpose, consumers, data and side effects, required permissions, exposure environment, tests, and expiration if temporary. Experimental endpoints should have automatic expiration or be tracked in the inventory so they do not persist indefinitely.

## 11. Checklist for narrowing HTTP methods and endpoints

- [ ] Maintain a route/method inventory from applications, OpenAPI, gateways, proxies, and web servers.
- [ ] Assign an owner, purpose, consumers, and public/internal/management/test classification to each endpoint.
- [ ] Declare explicit methods in controllers/routers; avoid unnecessary generic mappings.
- [ ] Assign separate functional permissions per method while still enforcing object/property authorization.
- [ ] Disable `TRACE`, `CONNECT`, and WebDAV methods if unused by the application.
- [ ] Keep `HEAD`/`OPTIONS` only when a use case exists; restrict CORS origins, methods, and headers.
- [ ] Never use CORS in place of server-side authorization.
- [ ] Disable method override or restrict and normalize it consistently across all layers.
- [ ] Ensure debug, test, admin, actuator, schema, and legacy endpoints are not exposed unexpectedly.
- [ ] Network-isolate or protect management/metrics/health endpoints with appropriate identity and permissions.
- [ ] Assign owners, deprecation/sunset notices, and removal plans for legacy routes.
- [ ] Enforce the same method/path allowlist across gateway, proxy, web server, and application.
- [ ] Test unsupported methods, CORS preflight, overrides, route aliases, and absence of side effects.
- [ ] Run smoke tests against actual ingress and monitor unknown routes/methods.
- [ ] Require review, auditing, and API catalog updates for endpoint changes.

Expose only methods and endpoints that serve defined use cases. When routes have explicit mappings, permissions are bound to each action, management/test/legacy endpoints are managed separately, and policies align from gateway to application, the API reduces its attack surface and limits unintended access paths.
