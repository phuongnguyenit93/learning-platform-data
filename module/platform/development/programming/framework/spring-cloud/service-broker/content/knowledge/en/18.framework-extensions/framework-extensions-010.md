# Adding Dashboards and Admin Endpoints Without Conflicting with OSB Paths

## Two Communication Surfaces in a Broker Application

A Spring Cloud Service Broker application typically serves two groups of callers with very different goals:

- **The service-consuming platform** calls the Open Service Broker API (OSB API) to read the catalog, provision, update, bind, unbind, deprovision, and track operations.
- **Operators or administrators** need dashboards and admin APIs to view broker status, look up instances, inspect operations, review integration failures, and execute authorized operational actions.

Both surfaces can live inside the same Spring application, but they must maintain clear boundaries around paths, authentication, authorization, and permitted response data. The OSB API is a machine-to-machine contract with the platform; the dashboard/admin API is a dedicated operational interface. If custom routes overlap OSB routes, valid platform requests can be captured by the wrong controller, or admin endpoints can accidentally become exposed under broker authentication rules.

In the `SPRING_CLOUD_SERVICE_BROKER` module, extensions must preserve OSB API behavior and place operational interfaces under separate namespaces. Spring Cloud Open Service Broker handles the protocol endpoints; dashboard and admin controllers should call the application's domain services or query services without interfering directly with protocol handlers.

## Defining Namespaces for Each Endpoint Group

Before adding controllers, map out the application's route table. A clear layout looks like this:

| Group | Example prefix | Purpose | Caller |
|---|---|---|---|
| OSB API | `/v2/**` | Standard catalog and service instance/binding lifecycle. | Cloud Foundry or compatible OSB platform. |
| Dashboard | `/console/**` | UI pages for operators. | Administrators via browser. |
| Admin API | `/admin/api/v1/**` | Querying state, operations, and executing administrative tasks. | Authenticated dashboard or operational tools. |
| Health/metrics | `/actuator/health`, `/actuator/prometheus` | Health checks and metrics per configuration. | Orchestrators and monitoring systems. |
| Internal integration | `/internal/**` if truly needed | Controlled internal endpoints between components. | Authenticated internal components under network restrictions. |

The prefixes above are recommended application conventions. Cross-check the actual OSB API base path exposed by your Spring Cloud Open Service Broker version and application configuration. If the broker mounts the OSB API under a different base path, dashboard/admin namespaces must still remain separate and never overlap that base path.

Examples of key OSB API endpoints:

| Method | OSB path | Function |
|---|---|---|
| `GET` | `/v2/catalog` | Advertise services and plans. |
| `PUT` | `/v2/service_instances/{instance_id}` | Provision an instance. |
| `PATCH` | `/v2/service_instances/{instance_id}` | Update an instance. |
| `DELETE` | `/v2/service_instances/{instance_id}` | Deprovision an instance. |
| `GET` | `/v2/service_instances/{instance_id}/last_operation` | Poll operation status. |
| `PUT` | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Bind a consumer. |
| `DELETE` | `/v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Unbind a consumer. |

Do not create dashboard routes such as `/v2/admin`, `/v2/dashboard`, or a catch-all controller `/v2/**` to serve custom UI pages. The `/v2` prefix should be reserved exclusively for the OSB protocol supported by the broker.

## Route Design Principles to Avoid Conflicts

### Use a Dedicated, Versioned Prefix for Admin APIs

Place admin endpoints under a clear namespace, such as `/admin/api/v1`. Separate versioning allows dashboard response structures to evolve without affecting the OSB API contract.

Examples:

```text
GET  /admin/api/v1/overview
GET  /admin/api/v1/instances
GET  /admin/api/v1/instances/{instanceId}
GET  /admin/api/v1/operations/{operationId}
POST /admin/api/v1/instances/{instanceId}/reconciliation
```

Mutating endpoints such as retry, reconciliation, or operation cancellation must be designed specifically around permission and audit policies. Do not let the dashboard call OSB endpoints directly as though it were a platform client.

### Use a Separate Prefix for the Dashboard and Static Assets

Admin UI pages can be served under `/console`, with CSS, JavaScript, images, and fonts placed under `/console/assets/**`. When using an SPA, any fallback route returning `index.html` must apply only within the dashboard namespace.

A common mistake is configuring an overly broad fallback where any unmatched path returns `index.html`. A mistyped request under `/v2/catalog` could then receive HTML instead of JSON or an OSB error response. Fallbacks must exclude protocol prefixes, admin APIs, and actuator paths.

### Avoid Overly Broad Catch-All Mappings and Path Variables

Mappings such as `/**`, `/{path}`, or `/v2/**` can intercept requests intended for broker controllers. If a broad route is truly needed for the dashboard, constrain it under `/console/**` and verify `HandlerMapping` precedence.

Spring MVC/WebFlux selects handlers based on path, HTTP method, mapping conditions, and configuration order. Never assume that a controller declared later will always take priority or yield cleanly. Inspect the actual registered mappings in the application and write integration tests for critical OSB paths.

## Admin API Example in Spring MVC

An admin controller should accept requests, validate inputs, and delegate to an application service. It should not contain direct database create/delete logic or manipulate internal OSB framework repositories directly.

```java
@RestController
@RequestMapping("/admin/api/v1/instances")
public class InstanceAdminController {

    private final InstanceAdminQueryService queryService;

    public InstanceAdminController(InstanceAdminQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping
    public Page<InstanceSummaryDto> list(
            @RequestParam(required = false) String state,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "25") int size) {
        return queryService.search(state, page, size);
    }

    @GetMapping("/{instanceId}")
    public InstanceDetailDto get(@PathVariable String instanceId) {
        return queryService.getDetail(instanceId);
    }
}
```

This example is for Spring MVC. `InstanceAdminQueryService`, DTOs, and `Page` belong to the application; another pagination type can be substituted. For WebFlux applications, use reactive controllers and appropriate reactive return types. Never mix Servlet `SecurityFilterChain` with WebFlux `SecurityWebFilterChain` inside the same web stack.

An admin DTO should contain only information needed for operations, for example:

```json
{
  "instanceId": "inst-orders-001",
  "serviceName": "postgresql",
  "planName": "standard",
  "state": "READY",
  "createdAt": "2026-11-27T08:30:00Z",
  "lastOperation": {
    "operationId": "op-123",
    "type": "PROVISION",
    "state": "SUCCEEDED"
  }
}
```

Never return passwords, tokens, binding credentials, private keys, or raw provider payloads inside admin DTOs. If operators need to verify secrets, the dashboard should show status/references and require a separate secret-access workflow governed by security policy.

## Distinguishing OSB Authentication from Admin Authentication

The OSB API and Admin API serve different callers:

| Aspect | OSB API | Dashboard/Admin API |
|---|---|---|
| Caller | Platform or service manager. | Operators, administrators, or authorized internal tools. |
| Authentication | Broker/platform-configured mechanism, usually service-to-service credentials. | SSO/OIDC, JWT, sessions, or enterprise identity mechanisms. |
| Authorization | Determines which platforms may call the broker and act under the contract. | RBAC/ABAC by role, tenant, instance scope, and action. |
| Audit | Logs OSB requests and operation IDs. | Records actor, action, target, reason, and outcome explicitly. |
| Response | Conforms to OSB API schema and semantics. | Dashboard-oriented DTOs supporting pagination and filtering. |

Never share a high-privilege admin account with platform clients. Likewise, never assume hitting `/admin/**` proves a caller is authenticated. Every namespace must be protected by its own security policy.

### Authorization by Role and Action

A reference role model:

| Role | Example permissions |
|---|---|
| `BROKER_VIEWER` | View dashboards, instance summaries, and permitted operation statuses. |
| `BROKER_OPERATOR` | View details, redacted logs, and trigger approved operational actions. |
| `BROKER_ADMIN` | Manage broker configuration and execute high-impact administrative tasks. |
| `BROKER_AUDITOR` | Read audit trails without modifying resources. |

Roles are only the first layer. For endpoints like `/admin/api/v1/instances/{instanceId}`, verify whether the user is authorized to view instances belonging to that tenant or scope of responsibility. Never rely on a user guessing `instanceId` or passing a tenant ID query parameter to grant access.

### Example Security Matcher for the Admin API

In a Spring MVC application using Servlet Spring Security, you can create a dedicated security chain for the Admin API. The JWT authentication setup below applies only when the system already configures an OAuth2 Resource Server with an issuer/JWK:

```java
@Bean
@Order(1)
SecurityFilterChain adminApiSecurity(HttpSecurity http) throws Exception {
    return http
            .securityMatcher("/admin/api/v1/**")
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.GET, "/admin/api/v1/**")
                    .hasAnyRole("BROKER_VIEWER", "BROKER_OPERATOR", "BROKER_ADMIN")
                    .requestMatchers(HttpMethod.POST, "/admin/api/v1/**")
                    .hasAnyRole("BROKER_OPERATOR", "BROKER_ADMIN")
                    .anyRequest().hasRole("BROKER_ADMIN"))
            .oauth2ResourceServer(oauth -> oauth.jwt())
            .build();
}
```

This illustrates a single dedicated chain; the application must also configure the OSB chain and fallback chain so every request falls under exactly one intended policy. Verify `@Order`, matchers, and JWT claim-to-role mapping in your actual configuration. Do not copy this verbatim if the application uses WebFlux or a different authentication mechanism.

If the dashboard uses cookies/sessions, preserve CSRF protection for state-changing operations. If using stateless bearer tokens, CSRF policy may differ, but it must remain consistent with how tokens are transmitted. Never disable CSRF globally just to make one admin endpoint work.

## Dashboards Must Not Expose Sensitive Data

Dashboards typically aggregate data from instances, bindings, operations, and providers. This makes it easy to accidentally display more information than operations actually require.

Apply these rules:

- Mask or completely omit passwords, tokens, private keys, and binding credentials.
- Never display `Authorization` headers, provider secrets, or raw request/response bodies containing sensitive data.
- Bound error details; never return stack traces, SQL, internal hostnames, or secret configurations.
- Enforce tenant/instance-level authorization on every detail query.
- Enforce pagination, maximum page sizes, and controlled filters to prevent heavy queries.
- Record audit logs for retries, reconciliation, plan changes, or manual interventions.
- Never allow dashboards to perform destructive actions via a `GET` request.

Admin operations with side effects should use appropriate HTTP methods (`POST`, `PATCH`, `DELETE` by design), require explicit permissions, validate business preconditions in the application layer, and record actor/reason in audit logs. Avoid generic endpoints like `/admin/execute?command=...` that can invoke arbitrary internal commands.

## Integrating Spring Boot Actuator

Spring Boot Actuator can expose health, info, metrics, and operational endpoints. This endpoint group is separate from both the OSB API and business Admin APIs.

Illustrative configuration:

```yaml
management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when_authorized
```

Exact property names and capabilities depend on your Spring Boot version. Expose only the endpoints you genuinely need. Endpoints such as `env`, `configprops`, `beans`, `heapdump`, `loggers`, or `shutdown` can leak internal configuration or mutate state; never expose them publicly without explicit need and strict security controls.

In production, you can bind the management server to a dedicated port via `management.server.port` and restrict access with network policies, firewalls, or a service mesh. Separating ports does not secure endpoints on its own; authentication, authorization, and network restrictions are still required. Liveness/readiness probes should return only the level of detail orchestrators need without revealing provider specifics or secrets.

## Avoiding Conflicts in Spring MVC/WebFlux and Reverse Proxies

### Inspecting Registered Mappings

During development, inspect registered handler mappings via startup logs or the actuator mappings endpoint in a protected development environment. Confirm that:

- OSB controllers still own `/v2/**` and their expected HTTP methods.
- The dashboard matches only `/console/**`.
- The Admin API matches only `/admin/api/v1/**`.
- Actuator resides on its own base path.
- No catch-all mapping shadows OSB paths.

Never expose the actuator `mappings` endpoint publicly just to debug routes. Use development logs or a protected internal endpoint instead.

### Reverse Proxies and Context Paths

If the broker runs behind an ingress or reverse proxy, align external paths with the paths the application sees. For example, a proxy might expose the broker under `/broker` and rewrite `/broker/v2/**` to `/v2/**`. The dashboard might be exposed under `/broker/console/**` while forwarding to `/console/**` in the application.

Verify that:

- The proxy does not rewrite `/v2` into `/admin` or vice versa.
- Forwarded headers and HTTPS schemes are handled properly.
- Dashboard cookie paths do not inadvertently apply to OSB clients.
- CORS permits only required dashboard origins; server-to-server OSB calls do not need broad CORS enabled.
- Static resources and SPA fallbacks do not intercept API requests.
- URLs generated by the dashboard respect the context path when deployed under a prefix.

Never trust `X-Forwarded-*` headers from arbitrary clients unless trusted proxies are properly configured. Spoofed headers can falsify hosts, schemes, or client addresses in audits and redirects.

## Testing to Ensure the OSB API Is Unaffected

Every time you add dashboard/admin routes, include integration tests covering both new routes and existing OSB routes.

| Test | What to verify |
|---|---|
| `GET /v2/catalog` | Still returns catalog response matching the OSB schema. |
| `PUT /v2/service_instances/{id}` | Still routes to the provision handler, not captured by an admin controller. |
| `GET /v2/service_instances/{id}/last_operation` | Still returns polling responses matching the contract. |
| `PUT/DELETE .../service_bindings/{binding_id}` | Bind/unbind routes are unaffected by dashboard routes. |
| `GET /console/` | Serves dashboard only to authorized users. |
| `GET /admin/api/v1/instances` | Requires authentication and appropriate roles. |
| `POST /admin/api/v1/...` | Viewer-only users are rejected. |
| Querying another tenant's instance | Rejected even when the caller knows `instanceId`. |
| `/actuator/health` | Exposes only status permitted by probe/monitoring policy. |
| Invalid path under `/v2/**` | Does not receive `index.html` from an SPA fallback. |

Route test example with `MockMvc`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BrokerRouteIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void catalogRouteRemainsOwnedByOsbApi() throws Exception {
        mvc.perform(get("/v2/catalog")
                        .header("X-Broker-API-Version", "2.17"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON));
    }

    @Test
    void adminApiRequiresAuthentication() throws Exception {
        mvc.perform(get("/admin/api/v1/instances"))
                .andExpect(status().isUnauthorized());
    }
}
```

This is an illustrative test skeleton; the exact status returned by an admin endpoint depends on the authentication mechanism (such as `401` or a redirect to an IdP/login page). Catalog tests require fixtures and OSB authentication matching your application setup. With WebFlux, use `WebTestClient` instead of `MockMvc`.

## Safe Process for Adding Dashboards

1. List the OSB API base path and all HTTP methods/paths used by the framework.
2. Pick separate namespaces for the dashboard, admin API, and management endpoints.
3. Build DTOs and query services returning only operationally necessary data.
4. Configure separate authentication and authorization for dashboard/admin surfaces.
5. Protect mutating operations with roles, resource-level authorization, and auditing.
6. Restrict static resource and SPA fallbacks exclusively to `/console/**`.
7. Verify reverse proxy rules, context paths, CORS, CSRF, and forwarded headers.
8. Write integration tests confirming OSB routes continue operating properly.
9. Review exposed Actuator endpoints and restrict access.
10. Monitor route logs, authentication failures, and audit events after deployment.

## Conclusion

Dashboards and Admin APIs can coexist cleanly inside a Spring Cloud Service Broker application when placed in separate namespaces, isolated behind distinct security boundaries, and restricted to accessing domain services through explicit interfaces. Reserving `/v2/**` for the OSB contract, using `/console/**` for the UI, `/admin/api/v1/**` for administrative APIs, and a dedicated management base path prevents route conflicts. Integration tests covering catalog, provision, binding, and polling are essential whenever extending the application, ensuring operational tools never alter the behavior the OSB platform depends on.
