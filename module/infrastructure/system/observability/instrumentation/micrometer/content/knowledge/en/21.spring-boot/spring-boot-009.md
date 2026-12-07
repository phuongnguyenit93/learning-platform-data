# Exposing /actuator/prometheus and Securing Access Paths

Spring Boot Actuator provides the `/actuator/prometheus` endpoint so Prometheus can scrape metrics recorded by Micrometer. For the endpoint to work, the application needs the Prometheus registry, HTTP endpoint exposure, and access controls matching the monitoring network. These three are distinct configuration layers: having the dependency does not mean the endpoint is exposed, and exposing the endpoint does not mean every client is allowed to read it.

Metrics can reveal service names, routes, dependency states, load levels, and infrastructure layout. Therefore, the Prometheus endpoint should only be opened inside a controlled observability network, while requiring authentication or equivalent protection where appropriate.

## 1. Three Layers for the Prometheus Endpoint to Work

A scrape endpoint requires three conditions:

1. **Registry and endpoint present:** the application has the Micrometer Prometheus registry to convert meters into Prometheus exposition.
2. **Exposed over HTTP:** Spring Boot allows the `prometheus` endpoint to appear on the web.
3. **Authorized access:** Spring Security and the network layer determine which clients can read the endpoint.

Request flow:

~~~text
Prometheus server
      |
      | HTTP(S) GET /actuator/prometheus
      | Authorization / client identity
      v
Network policy / firewall / ingress
      |
      v
Spring Security
      |
      v
Spring Boot Actuator endpoint
      |
      v
PrometheusMeterRegistry
      |
      v
Prometheus text / OpenMetrics payload
~~~

If the dependency is missing, the endpoint may not be created. If the endpoint is not exposed, requests typically return 404. If the security policy requires authentication and the request fails to meet it, the server typically returns 401 or 403 depending on rules. If the response is 200 yet Prometheus still cannot scrape, check connectivity, TLS, `Content-Type`, and scrape configuration.

## 2. Adding Actuator and the Prometheus Registry

With Gradle, common dependencies are:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

Spring Boot dependency management selects a Micrometer version compatible with the project's Boot version. Avoid pinning a different registry version from the BOM without verifying compatibility.

Actuator provides management and observation endpoints. The Prometheus registry provides the implementation to convert meters to Prometheus format. Once the registry is detected and configured, Spring Boot can create the corresponding Prometheus endpoint.

Simply adding the dependency does not automatically open the endpoint externally. Exposure and security must be configured separately.

## 3. Exposing the /actuator/prometheus Endpoint

Spring Boot Actuator endpoints are exposed over HTTP via configuration. Example exposing only health and Prometheus:

~~~properties
management.endpoints.web.exposure.include=health,prometheus
management.endpoint.health.show-details=never
~~~

If other information is needed, explicitly add each endpoint to the list. Do not use `*` in production without a concrete reason, as it can expose many additional management endpoints.

The default path of the Prometheus endpoint is:

~~~text
/actuator/prometheus
~~~

You can keep the default base path or change it:

~~~properties
management.endpoints.web.base-path=/manage
~~~

When changing the base path, the scrape path changes correspondingly to `/manage/prometheus`. If using custom path mappings, Prometheus scrape configuration must also use the new path.

Distinguishing properties:

| Configuration | Effect |
|---|---|
| `management.endpoints.web.exposure.include` | Selects which endpoints are exposed over HTTP |
| `management.endpoints.web.base-path` | Changes the HTTP path prefix |
| `management.server.port` | Selects a separate port for management endpoints |
| Spring Security | Authenticates and authorizes requests |
| Firewall / NetworkPolicy | Restricts network sources allowed to connect |

Exposure only controls whether an endpoint is served over the web. It does not replace authentication, authorization, or network control.

## 4. Separating the Management Port from the Application Port

In production environments, management endpoints can run on a dedicated port:

~~~properties
server.port=8080
management.server.port=8081
management.endpoints.web.exposure.include=health,prometheus
~~~

The application then serves business requests on port 8080, while Actuator serves on port 8081. Prometheus scrapes:

~~~yaml
scrape_configs:
  - job_name: "orders-service"
    metrics_path: "/actuator/prometheus"
    static_configs:
      - targets:
          - "orders-service:8081"
~~~

The scrape example above uses default HTTP. If `scheme: https` is set in Prometheus, the management endpoint must actually serve TLS or requests must pass through a reverse proxy terminating TLS. Simply changing `scheme` in scrape config does not automatically enable HTTPS for Spring Boot. When using direct TLS, configure certificates and private keys for the management server per the Boot version; when terminating TLS at a proxy, restrict the path from proxy to application within a trusted network.

Separating ports helps configure dedicated ingress, firewalls, or Kubernetes Services for management traffic. However, a separate port is not automatically secure: if that port is still published to the Internet or user networks, the endpoint remains accessible.

You can bind the management server to an internal network address:

~~~properties
management.server.address=10.20.0.15
~~~

The address must exist on an interface of the host or container. If set to `127.0.0.1`, only processes able to reach loopback in the same network namespace can connect. Prometheus running in another pod or host will not be able to scrape that loopback address.

In Kubernetes, it is common to create a separate Service for the management port and use a NetworkPolicy allowing only the Prometheus namespace or designated scrapers to connect. Do not expose the management port through a public Ingress without an explicit requirement.

## 5. Protecting the Endpoint with Spring Security

When an application uses Spring Security, require a dedicated role for the Prometheus endpoint. You can use `EndpointRequest` to match Actuator endpoints by ID instead of hard-coding path strings; this is more resilient when the base path changes.

~~~java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
            .requestMatchers(EndpointRequest.to("prometheus"))
                .hasRole("METRICS")
            .requestMatchers(EndpointRequest.to("health"))
                .permitAll()
            .anyRequest()
                .authenticated()
        );

        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

In this example:

- Requests to the Prometheus endpoint require authority `ROLE_METRICS`.
- The health endpoint is permitted publicly per this example policy.
- All other requests require authentication.
- HTTP Basic is enabled to illustrate how Prometheus sends credentials.

`hasRole("METRICS")` automatically checks for the authority prefixed with `ROLE_`. The scraping user must be granted `ROLE_METRICS` by the user store, LDAP, OAuth2 resource server, or authentication mechanism the application uses.

When declaring a custom `SecurityFilterChain`, Spring Boot Actuator's default security configuration may back off in favor of it. In that case, the application must define rules for both management endpoints and business routes. Do not create a chain protecting only Prometheus and inadvertently leave remaining routes without proper rules.

There is no need to disable CSRF globally just to let Prometheus scrape via GET. If the application has form login or state-changing endpoints, keep appropriate CSRF policies for them.

## 6. Issuing Dedicated Credentials for Prometheus

Prometheus can send HTTP Basic credentials when scraping:

~~~yaml
scrape_configs:
  - job_name: "orders-service"
    scheme: https
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "orders-service.internal:8081"
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/orders-metrics-password
~~~

The password file should be mounted from a secret store or the environment's secret management mechanism. Restrict file read permissions to the Prometheus process. Do not commit real passwords to Git, do not log credentials, and do not reuse a broad administrative account for scraping.

HTTP Basic only encodes credentials with Base64, not transport encryption. When sending credentials over a network, use HTTPS/TLS. Where infrastructure supports it, mutual TLS, service identity, or bearer tokens can be used instead of Basic Auth.

The scrape account should have permission to read required metrics and no permission to modify configuration, business data, or other administrative endpoints.

## 7. Combining Authentication with Network Restrictions

Strong protection usually has multiple layers:

- Bind the management port only on an internal interface or private network.
- Publish the management port only through a Service dedicated to monitoring.
- Use firewalls or NetworkPolicy to restrict sources to Prometheus scrapers.
- Require authentication and a dedicated role in Spring Security.
- Use TLS whenever credentials or metrics cross a network.
- Monitor denied requests and endpoint configuration changes.

An internal network should not be treated as trusted by default. Another pod in the same cluster could be compromised; if every workload can reach the management port, the endpoint still presents a significant attack surface.

If using a reverse proxy, ensure the proxy does not open an alternate path bypassing Spring Security. Do not rely on client-supplied IP headers to identify trusted sources unless the proxy is configured to strip and overwrite those headers.

## 8. Avoiding Sensitive Data in Metrics

The Prometheus endpoint typically contains metric names, tags, routes, dependency states, and operational data. These details can help outsiders infer system architecture or load behavior.

Do not put the following values into tags:

- Access tokens, API keys, session IDs.
- Emails, phone numbers, or personal data.
- User IDs, order IDs, request IDs.
- Full URLs containing query strings or real IDs.
- Exception messages that may contain input data.

Use route templates and finite-cardinality status groups, such as `uri=/orders/{id}` or `outcome=success|failure`. If per-request analysis is needed, use tracing or logs with controlled access and retention rather than metric tags.

Securing the endpoint does not replace minimizing sensitive data inside the metric payload itself. An authenticated scraper can still store inappropriate data if instrumentation created bad tags.

## 9. Verifying the Endpoint with curl

You can check responses from a host with network reachability to the management port.

Without credentials:

~~~bash
curl -i https://orders-service.internal:8081/actuator/prometheus
~~~

If the endpoint requires authentication, the expected response is `401 Unauthorized`.

With credentials:

~~~bash
curl -i \
  --user prometheus-scraper \
  https://orders-service.internal:8081/actuator/prometheus
~~~

`curl` will prompt for the password interactively when omitted from the command line. This avoids leaving passwords in shell history. In automated environments, use proper secret injection and avoid printing secret values to logs.

Check three outcomes:

| Result | Interpretation |
|---|---|
| 401 Unauthorized | Missing or invalid credentials |
| 403 Forbidden | Authenticated but missing `METRICS` role or denied by policy |
| 200 OK | Request permitted; proceed to inspect body and `Content-Type` |

If you receive 404, check the Prometheus registry dependency, exposure include list, base path, management port, and path mapping. If you receive 200 but the body is HTML or JSON, the request may be hitting the wrong endpoint or being intercepted by a proxy/login page.

Valid payloads typically contain HELP, TYPE, and sample lines. Exact metric names depend on meters and registry; verify the actual payload before writing PromQL.

## 10. Testing Access Permissions

You can test security rules with Spring Boot test and Spring Security Test. The following example assumes Actuator and the Prometheus registry are in test runtime, the endpoint is exposed on the application port, and the SecurityFilterChain above is active.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=prometheus"
})
@AutoConfigureMockMvc
class PrometheusEndpointSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void unauthenticatedRequestIsRejected() throws Exception {
        mvc.perform(get("/actuator/prometheus"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "USER")
    void authenticatedUserWithoutMetricsRoleIsForbidden()
            throws Exception {
        mvc.perform(get("/actuator/prometheus"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "METRICS")
    void metricsRoleCanReadEndpoint() throws Exception {
        mvc.perform(get("/actuator/prometheus"))
            .andExpect(status().isOk());
    }
}
~~~

Add the matching test dependencies, typically `spring-security-test` alongside `spring-boot-starter-test`. If the management server runs on a separate port, MockMvc on the application port does not fully represent the management server; use an integration test over HTTP targeting the actual management port.

Beyond authorization tests, verify from the network boundary:

- Hosts outside the monitoring network cannot connect to the management port.
- A valid Prometheus scraper can connect and authenticate.
- A scraper without the role receives 403.
- TLS certificates are properly verified.
- The endpoint is not unintentionally exposed via a public ingress.

## 11. Complete Example Configuration

A minimal configuration for an application using a separate management port:

~~~properties
server.port=8080

management.server.port=8081
management.endpoints.web.base-path=/actuator
management.endpoints.web.exposure.include=health,prometheus
management.endpoint.health.show-details=never
management.metrics.tags.application=orders-service
~~~

Dependencies:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-security")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

`SecurityFilterChain` restricts the Prometheus endpoint to role `METRICS`. Prometheus scrapes the management port over HTTPS with a dedicated account and a password mounted from a secret. Firewalls or NetworkPolicy allow only the scraper to access port 8081.

This is a sample configuration; addresses, TLS termination, user stores, role provisioning, and properties should be adapted to your Spring Boot version and deployment infrastructure.

## 12. Common Mistakes

- **Adding the dependency but forgetting to expose the endpoint:** the registry exists, yet the HTTP endpoint is unreachable.
- **Exposing the endpoint without the Prometheus registry:** the endpoint may not be created or lacks expected data.
- **Using a wildcard for all endpoints:** inadvertently exposes more administrative functions than necessary.
- **Assuming a separate management port is sufficient security:** the port may still be reachable from untrusted networks.
- **Using `permitAll()` for Prometheus in production:** any client reaching the endpoint can read metrics.
- **Using a scrape account with administrative privileges:** increases blast radius if credentials leak.
- **Using HTTP Basic over unencrypted HTTP:** credentials can be sniffed in transit.
- **Protecting only at the proxy:** internal routes or alternate access paths may bypass the proxy.
- **Custom SecurityFilterChain forgetting other routes:** custom configuration alters default security auto-configuration behavior.
- **Binding management to loopback when Prometheus is on another host/pod:** the scraper cannot connect.
- **Putting IDs or personal data in labels:** even a secured endpoint can propagate sensitive data to the metrics store.
- **Failing to test 401, 403, and 200:** makes it harder to distinguish authentication, authorization, and connectivity errors.

## 13. Production Deployment Checklist

- [ ] Compatible `spring-boot-starter-actuator` and Prometheus registry are present.
- [ ] Only `prometheus` and genuinely required endpoints are exposed.
- [ ] Correct path, base path, and management port are verified.
- [ ] Management port or management network is separated where appropriate.
- [ ] Only Prometheus scrapers are allowed to connect via firewall/NetworkPolicy.
- [ ] Endpoint is protected with authentication and a dedicated role.
- [ ] HTTPS/TLS or mutual TLS is used across the network.
- [ ] Credentials are stored in a secret store, never committed to the repository.
- [ ] No sensitive data or unique IDs are included in tags.
- [ ] Unauthenticated requests return 401.
- [ ] Users lacking the role return 403.
- [ ] Valid scrapers receive 200 and the metrics payload.
- [ ] Endpoint is not routed through an unintended public ingress.
- [ ] Scrape failures, access denials, and configuration changes are monitored.

The `/actuator/prometheus` endpoint should be exposed intentionally and restricted to the monitoring system. Combining the right dependencies, minimal HTTP exposure, Spring Security, TLS, and network policies enables Prometheus to collect metrics without granting operational data read access to unnecessary clients.
