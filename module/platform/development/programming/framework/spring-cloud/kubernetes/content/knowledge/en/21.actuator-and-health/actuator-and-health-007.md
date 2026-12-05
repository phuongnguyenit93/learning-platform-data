# Limiting Publicly Exposed Health Details

Health endpoints tell Kubernetes and monitoring systems whether an application can keep serving. However, an overly detailed health response can also leak Pod names, namespaces, internal addresses, database types, disk paths, or connection error messages. Public callers typically only need a status signal, whereas operations teams need a controlled diagnostic channel.

This lesson belongs to the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module. Its goal is to limit externally exposed health data while preserving probe behavior, HTTP status codes, and troubleshooting capability for Spring applications running on Kubernetes.

## 1. Determine Which Information May Be Made Public

Before writing configuration, define the audience and purpose of each health path.

| Caller | Need | Data It Should Receive |
| --- | --- | --- |
| Public status checker | Know whether the chosen serving path is ready | Status and HTTP code per the defined contract |
| Kubelet | Execute liveness/readiness/startup probes | Signal matching the probe type; no topology or credentials needed |
| Authorized monitoring tool | Identify the degraded component | Selected components and bounded details |
| Operator investigating an incident | Correlate health with logs, metrics, and events | Diagnostics over an authenticated, authorized, and network-scoped channel |

There is no default requirement to open all of `/actuator/**` to the Internet so kubelet can read health. Kubelet can reach Pods directly, while public paths and operational paths can be routed separately.

In this lesson, "public" means reachable by callers without diagnostic privileges. An endpoint inside the cluster that every Pod can reach also needs evaluation based on actual trust boundaries, not just its Service name.

### Three Layers of Information in a Response

Consider the following illustrative structure; field names inside each `details` map depend on the actual indicator:

```json
{
  "status": "DOWN",
  "components": {
    "kubernetes": {
      "status": "UP",
      "details": {
        "namespace": "apps",
        "podName": "orders-example",
        "serviceAccount": "orders-runtime"
      }
    },
    "partnerGateway": {
      "status": "DOWN",
      "details": {
        "endpoint": "https://partner.internal.example",
        "error": "Internal connection error message"
      }
    }
  }
}
```

There are three distinct decisions:

1. Whether to expose the aggregated `status`.
2. Whether to list `components` and each component's status.
3. Whether to show `details` for each component.

Removing only `error` can still leak architecture through component names. Hiding the body only in a frontend UI does not stop users from calling the endpoint directly. [Spring Boot Health Response Structure](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/health.html).

## 2. Understand the Protective Configuration Layers Properly

The examples align with Spring Boot 3.5 and Spring Cloud Kubernetes 3.3. When applying them, use your project's compatible BOM and dependencies; do not assume Java packages or all defaults remain unchanged across major versions.

| Config / Mechanism | What It Controls | What Must Not Be Inferred |
| --- | --- | --- |
| `management.endpoints.web.exposure.include` | Which endpoints are exposed over HTTP | Does not decide who may read each endpoint |
| `management.endpoint.health.show-details` | When health details are displayed | Does not replace HTTP access rules |
| `management.endpoint.health.show-components` | When the component tree is displayed | Does not alter whether components are checked |
| `management.endpoint.health.roles` | Which roles may see data in `when-authorized` mode | Does not require login for all health requests by itself |
| Spring Security | Request-level authorization by identity | Does not sanitize data produced by custom indicators |
| Ingress, firewall, NetworkPolicy | Access path and network origin | Does not establish roles in Spring Security |

The two visibility properties accept `never`, `when-authorized`, and `always`. If `show-components` is unset, Spring Boot falls back to the corresponding `show-details` setting. Setting both explicitly makes policies easier to audit across configuration layers. [Spring Boot Health Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html#appendix.application-properties.actuator).

The easiest trap with `when-authorized`: if `roles` is omitted, any authenticated user can view data under that policy. An ordinary business user account should not implicitly have infrastructure diagnostic privileges. Specify appropriate roles and configure authentication to emit the matching authorities. [Health Information Visibility Policy](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health).

Conversely, setting `roles` does not turn `show-details: always` into an authorized-only mode. To gate visibility by role, pair `when-authorized` with matching HTTP security rules.

## 3. Minimal Configuration When Only Status Is Needed

If no caller needs health details over HTTP, a minimal starting configuration can look like:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      show-components: never
```

This configures exposure and payload content. Your project still needs to decide which security chain permits reading health endpoints. Do not add `include: "*"` just to fix an unreachable probe error.

A health path response with no extra metadata can be as simple as:

```json
{
  "status": "UP"
}
```

When health changes, status must still reflect the real result:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"DOWN"}
```

Hiding details does not stop indicators from running, does not exclude them from aggregation, and does not turn `DOWN` into `UP`. Under default mappings, `DOWN` and `OUT_OF_SERVICE` return HTTP 503. Do not remap all results to 200 to make the endpoint look less informative, as probes and monitors can misinterpret it. [Mapping Health Status to HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health.writing-custom-health-indicators).

Nor is the root `/actuator/health` guaranteed to contain only a single `status` field: when health groups exist, the response may include metadata such as group names. If a public contract requires a narrow, stable field set, pick a dedicated group path, restrict routes, and verify the actual response body. `show-components` and `show-details` are not arbitrary filters over every metadata field.

## 4. Separating Public Health and Diagnostic Groups

When operators need details, split into groups instead of enabling `always` across the entire health endpoint. The example below replaces the minimal configuration in section 3 with a fuller setup.

Assume a Servlet application with Actuator, Spring Security, main port `8080`, default base path `/actuator`, no context path, and no separate management port. Default `ping` and `diskSpace` contributors are not disabled; `readinessState` is provided when probes are enabled.

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      discovery:
        enabled: false
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
      group:
        public:
          include: readinessState
          show-details: never
          show-components: never
        internal:
          include: ping,diskSpace
          show-details: when-authorized
          show-components: when-authorized
          roles: HEALTH_DETAILS
```

Purpose of each path:

| Path | Expected Content | Usage Contract |
| --- | --- | --- |
| `/actuator/health/public` | Status of `public` group, no component tree or details | Public check based on selected readiness state |
| `/actuator/health/liveness` | Liveness group, inherits hidden-details policy | Kubelet liveness probe |
| `/actuator/health/readiness` | Readiness group, inherits hidden-details policy | Kubelet readiness probe |
| `/actuator/health/internal` | Selected components and details when authorized | Internal diagnostics |
| `/actuator/health` | Overall system health | Not exposed publicly in section 5's security example |

In this example, the `public` group reflects only `readinessState`; it does not assert every dependency is healthy. If another dependency must be checked before accepting traffic, explicitly decide which serving group it belongs in. Do not add the database to liveness just so external callers can see it is failing.

Groups inherit default health settings and can override visibility/role policies. Spring Boot also validates at startup that referenced contributors exist. If `diskSpace` is disabled, update the list to match real contributors; do not disable membership validation to mask typos or missing dependencies. [Health groups](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health.groups).

Disabling the discovery page only reduces listing Actuator links; it does not block URLs callers already know. Nor is a group named `internal` protected until matching access rules are enforced.

### Placing Kubernetes Info in the Right Group

Spring Cloud Kubernetes' Pod Health Indicator can expose Pod name/IP, namespace, ServiceAccount, node name/IP, and whether the app is inside or outside Kubernetes. This is useful during investigations, but unnecessary in public responses. [Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html).

If the `kubernetes` contributor is truly present in the application and needed for diagnostics, you can update the `internal` group list to:

```yaml
include: ping,diskSpace,kubernetes
```

This line replaces `management.endpoint.health.group.internal.include`, not a standalone manifest. Keep the group's visibility and role policies intact. Avoid habitually using `include: "*"` if every new contributor should be reviewed before exposing it to operations.

If you do not need that contributor, disable it separately:

```properties
management.health.kubernetes.enabled=false
```

Disabling a contributor differs from hiding data: it removes an information source from health and can affect aggregation or groups referencing it. It is not a master switch to turn off all of Spring Cloud Kubernetes, nor proof that DiscoveryClient/Watcher stopped running.

## 5. Enforcing HTTP Authorization Explicitly

The following configuration is a complete example of request rules in a small Servlet application. It uses the exact URLs from section 4: GET on public and probe groups is allowed; internal requires a role; other Actuator paths are denied; remaining business requests require authentication.

```java
package com.example.orders.security;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration(proxyBeanMethods = false)
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET,
                        "/actuator/health/public",
                        "/actuator/health/liveness",
                        "/actuator/health/readiness")
                    .permitAll()
                .requestMatchers(HttpMethod.GET,
                        "/actuator/health/internal",
                        "/actuator/health/internal/**")
                    .hasRole("HEALTH_DETAILS")
                .requestMatchers(EndpointRequest.toAnyEndpoint())
                    .denyAll()
                .anyRequest()
                    .authenticated());
        http.httpBasic(withDefaults());
        return http.build();
    }
}
```

The example assumes your project already has a suitable user store or authentication provider. It does not create users, store passwords, or grant roles automatically. HTTP Basic illustrates local testing; when sending credentials over a network, use TLS and an approved authentication mechanism for your deployment environment. If your project uses OAuth2/JWT or multiple filter chains, integrate this policy into the existing configuration instead of adding a competing chain with unclear ordering.

Under default role conventions, `hasRole("HEALTH_DETAILS")` checks for the `ROLE_HEALTH_DETAILS` authority. Declaring `roles: HEALTH_DETAILS` in the health group must also map properly within the application's security context. A similarly named scope or an unmapped JWT claim will not satisfy that check automatically. [Spring Security 6.5 Request Authorization Rules](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html).

Rule ordering matters: specific paths must come before the Actuator catch-all denial. Do not place `/actuator/health/**` with `permitAll` before the internal rule, or internal requests will match the broader rule first. Under the illustrative config, a direct GET to `/actuator/health/kubernetes` is not opened merely because a caller knows the component name.

When declaring your own `SecurityFilterChain`, Spring Boot delegates HTTP security rules to your configuration. Thus, retain rules for both administrative endpoints and the rest of the application. The code above illustrates Servlet only; WebFlux requires `SecurityWebFilterChain` and its corresponding API rather than reusing this class verbatim. [Securing Actuator](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.security).

Because the `public` group uses `never`, even logged-in operators will not see details at the public URL. They must use the internal path. That is an important difference from using `when-authorized` on a single public endpoint: the latter can return different bodies per identity and requires careful cache/proxy controls.

## 6. Keeping Probes Functional Without Exposing Details

Kubelet does not need node names, disk space, or exception messages to run HTTP probes. In the example configuration, it calls the probe groups permitted for GET:

```yaml
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
```

This belongs inside container configuration, not a standalone Deployment. Intervals are illustrative; slow-starting applications need an appropriate startup budget, such as via a startup probe.

Probes must receive real health outcomes, not a redirect to a login page or 401/403 from missing credentials. Kubernetes evaluates HTTP probes by HTTP status; returning extra JSON fields does not make checks more reliable. [Configuring HTTP Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

If you separate the management port or change the base path, update URLs, ports, and security matchers accordingly. When exposing `/livez` and `/readyz` on the application port, they are also health paths subject to payload and access policies. Do not test only the URL advertised by Ingress. [Management Port and Base Path](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

In routing, expose only the exact route required, such as `/actuator/health/public`. Probe paths may only need kubelet access; internal paths should sit behind an operational channel with source restrictions and authentication. Avoid overly broad public prefixes like `/actuator` unless needed.

Kubernetes RBAC governs Kubernetes API access, such as reading ConfigMaps/Secrets. It does not authorize HTTP `/actuator/health/internal`. Kubelet probing a Pod or a caller possessing a ServiceAccount does not automatically grant `HEALTH_DETAILS` in Spring Security. [Kubernetes RBAC Scope](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 7. Limit Data Right at the Health Source

Visibility policies are one layer of defense, yet sensitive data should still never be placed carelessly into `Health.details`. When profiles change, groups are added, or new roles are granted, that data can surface elsewhere.

Example to avoid when `exception` or URLs may carry sensitive data:

```java
return Health.down(exception)
        .withDetail("connectionUrl", connectionUrl)
        .withDetail("configuration", configurationProperties)
        .build();
```

Do not treat exception messages as sanitized data. They can contain internal hostnames, file paths, connection parameters, or payloads returned by external systems. Configuration objects can also contain Secrets, tokens, or account credentials.

A more bounded result might look like:

```java
return Health.down()
        .withDetail("reason", "UPSTREAM_UNAVAILABLE")
        .build();
```

Application-controlled reason codes help operations categorize faults without leaking raw payloads. Deeper diagnostics can be cross-referenced in logs configured with masking policies and restricted access; do not simply move raw secrets from health into logs and consider the problem solved.

Principles when writing custom indicators:

- Include only fields needed for the defined operational decision.
- Never include passwords, tokens, private keys, Secret contents, or full ConfigMap maps.
- Do not assume all URLs are safe; userinfo and query strings can hold credentials.
- Keep reason codes bounded; avoid turning verbatim error messages into state names or metric labels.
- Never let a public check trigger slow operations, writes, or unnecessary heavy load.

Setting `show-details: never` also does not sanitize custom controllers, error handlers, or gateway responses. If you build a custom `/health` controller that serializes Actuator objects yourself, verify that endpoint's policy separately; do not assume standard HTTP visibility rules apply automatically.

## 8. Check Every Path That Could Leak Information

To restrict public health exposure, inspect adjacent surfaces too:

| Surface | Examples to Review |
| --- | --- |
| Root and health groups | `/actuator/health`, `/actuator/health/public`, `/actuator/health/internal` |
| Components and nested components | `/actuator/health/kubernetes`, subpaths of the internal group |
| Additional health paths | `/livez`, `/readyz`, custom proxy or app aliases |
| Other endpoints | `/actuator/info`, `env`, `configprops`, `metrics`, `prometheus` if exposed |
| Other network paths | Ingress, Service DNS, Pod IP, management port, port-forward |
| Copied data | Logs, status pages, dashboards, cached/proxied responses |

Spring Cloud Kubernetes also includes an `InfoContributor` that can append Pod information to the `info` endpoint. Hiding `health` details does not automatically hide information published at `info`. You can omit exposing that endpoint or disable the contributor individually when unneeded:

```properties
management.info.kubernetes.enabled=false
```

[Spring Cloud Kubernetes Info Contributor](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/info-contributor.html).

Similarly, value sanitization on `env`/`configprops` is not a universal guarantee that custom health details are masked. Each endpoint requires appropriate exposure, authorization, and data policies.

If a URL can return identity-dependent details, reverse proxies/CDNs must never serve privileged responses to unprivileged callers. Avoid shared caches on diagnostic responses and check actual cache headers/policies. Setting a TTL does not substitute for access separation.

When ConfigMaps, profiles, or environment variables override configuration, verify effective values and output on every replica. Editing a config file or seeing one Pod respond right does not prove the rest applied it. Nor should you assume every management property updates automatically when Configuration Watcher sends a refresh; use the appropriate update/restart mechanism and verify results.

## 9. Practice Verification Using an Authorization Matrix

Prepare an application using the group and security configuration from sections 4–5. Suppose your authentication source defines two test users: `reader` without the diagnostic role and `ops` with `ROLE_HEALTH_DETAILS`. Do not hardcode sample passwords in manifests or shell commands.

Locally, use `curl.exe` on Windows or `curl` on other systems:

```shell
curl.exe -i http://localhost:8080/actuator/health/public
curl.exe -i http://localhost:8080/actuator/health/liveness
curl.exe -i http://localhost:8080/actuator/health/readiness
curl.exe -i http://localhost:8080/actuator/health/internal
curl.exe -i --user reader http://localhost:8080/actuator/health/internal
curl.exe -i --user ops http://localhost:8080/actuator/health/internal
curl.exe -i --user ops http://localhost:8080/actuator/health/public
curl.exe -i http://localhost:8080/actuator/health/kubernetes
```

Providing only the username makes `curl` prompt for a password; avoid storing real credentials in command history or URLs. The HTTP commands here target localhost; when testing over a network, use the designed secure channel.

| Check Under Illustrative Config | Expected Outcome to Verify |
| --- | --- |
| Anonymous calls `public` group | Status readable; no `components` or `details` |
| `ops` calls `public` group | Still no components/details, because `public` uses `never` |
| Anonymous calls `internal` | Rejected; with illustrative HTTP Basic typically 401 |
| `reader` with valid credentials calls `internal` | Rejected due to missing role, typically 403 |
| `ops` calls `internal` | Can read selected contributors and whatever details they provide |
| Anonymous calls component directly | Cannot read status or details of that component |
| Kubelet calls liveness/readiness | Receives real health result, not a login page |
| App or group is unready/down | HTTP status matches health and mapping; do not assume always 200 |

Do not just search for the string `details` at the top JSON level; component trees can be nested. For public responses, inspect the entire body, HTTP code, redirects, and headers. Do not conclude data is hidden simply because the endpoint returned 401 when you used invalid credentials: test valid requests both with and without the role.

Repeat checks over the actual public route and the authorized administrative path. Using port-forward to test a single Pod proves behavior on that Pod, not that Ingress routes or all replicas behave identically.

## 10. Keep Limits Enforced During Error States Too

A brief `UP` response is not enough to prove a policy is safe. Test controlled failure scenarios in a test environment, since indicators often add `details.error` only when failing.

Sample verification plan:

1. Record the public response while the application is ready.
2. Induce a safe fault in a contributor belonging to the group under test.
3. Verify that status and HTTP mapping update properly, while the public body adds no hostnames, stack traces, URLs, or credentials.
4. Verify unauthorized callers still cannot read the internal group or component paths.
5. Verify operators receive sufficient signals over the authorized channel.
6. Recover the dependency and confirm endpoints return to the expected state.

Do not break production dependencies just to test health formatting. Use a test indicator or an isolated environment. If the failing contributor does not belong to the `public` group, `public` remaining `UP` can match the group contract; document that clearly rather than altering bodies to fake expected output.

Common configuration mistakes:

| Symptom | Cause to Inspect | Appropriate Fix |
| --- | --- | --- |
| Details hidden yet database/cache names still shown | `show-components` still permitted | Set explicit component policy and check group overrides |
| Business account can view diagnostics | `when-authorized` lacks specific `roles` or rules are too broad | Specify roles, map authorities, and restrict internal path |
| `public` group leaks details after profile switch | Group settings overridden | Check effective config across every replica |
| Probe returns 401/403 | HTTP rule blocks probe paths | Permit GET on probe groups while keeping payload minimal |
| Root health is sparse yet `info` still leaks Pod info | Another endpoint has its own contributor | Audit exposure and contributors per endpoint |
| Public health replaced by HTML page | Gateway rewrite, redirect, or error handler | Inspect actual path to app and security chain |
| Ingress blocked yet other Pods still read details | Listener/Service still reachable without HTTP auth | Enforce app-level authorization and restrict network sources |
| `internal` caller has right role yet sees status only | Group policy still `never` or authority not mapped as expected | Verify both request auth and visibility conditions |

## 11. Practice Exercise

For a Spring Cloud Kubernetes service running two replicas, write the policy and verify the following requirements:

1. Public callers can read only the group reflecting the chosen readiness contract, seeing no topology or error details.
2. Kubelet continues running probes without using operational accounts.
3. Only identities carrying the designated role can access the diagnostic group.
4. Kubernetes metadata is included in the internal group only when the contributor truly exists and is needed.
5. A dependency failure in the test environment causes no extra information to leak in the public response.
6. Both replicas enforce the exact same policy after configuration rollout.

Your explanation should clearly distinguish "denying endpoint access", "permitting access returning status only", "hiding the component tree", and "not registering the contributor". Also identify the authentication source, role/authority, network path, and where operators gather information during incidents.

A sound deployment starts with minimal public data, preserves accurate health semantics, and opens diagnostic channels only for concrete operational needs. Using DiscoveryClient, ConfigMap/Secret, Spring Cloud LoadBalancer, or Configuration Watcher does not increase any reason to broadcast infrastructure details to arbitrary callers.
