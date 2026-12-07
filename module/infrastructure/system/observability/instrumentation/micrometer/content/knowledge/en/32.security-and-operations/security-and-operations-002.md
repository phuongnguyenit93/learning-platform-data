# Securing Actuator or Scrape Endpoints

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Actuator endpoints such as `/actuator/prometheus` provide runtime application data to monitoring systems. This data is useful for operations, but it also reveals information about the JVM, memory, threads, requests, dependencies, and custom application-defined tags. Therefore, the metrics endpoint must be restricted like an internal administrative interface.

Protecting a scrape endpoint requires coordinating three layers: exposing only the necessary endpoints; authenticating and authorizing Prometheus or the collector; and restricting the network paths that can reach the management port. A separate port or an obscure path does not replace authentication, authorization, and network policy.

## 1. Distinguishing Exposure, Authentication, and Network Access

Three mechanisms address three different questions:

| Layer | Question | Common mechanism |
| --- | --- | --- |
| Endpoint exposure | Which endpoints are published over HTTP? | `management.endpoints.web.exposure.include/exclude` |
| Authentication/authorization | Who is allowed to call the endpoint? | Spring Security, Basic/Bearer authentication, role/authority |
| Network boundary | Which hosts or workloads can connect to the management port? | Private network, firewall, Kubernetes NetworkPolicy, security group, service mesh |

For example, exposing only `health` and `prometheus` does not mean everyone is allowed to read metrics; it only determines which endpoints exist on HTTP. Conversely, configuring Spring Security does not hide the endpoint from the network if the port remains publicly open. All three layers must be combined.

```mermaid
flowchart TD
    A[Prometheus / Collector] --> B[Private network policy]
    B --> C[Management port]
    C --> D[Spring Security authentication]
    D --> E[Role METRICS authorization]
    E --> F[Actuator Prometheus endpoint]
    F --> G[Metrics registry]
```

## 2. Expose Only the Necessary Endpoints

With Spring Boot Actuator and the Prometheus registry, the application needs the corresponding dependencies:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Expose only the endpoints you need:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: when-authorized
```

The Prometheus endpoint is provided when the registry dependency is on the classpath and the endpoint is exposed. Endpoints such as `env`, `configprops`, `heapdump`, `threaddump`, `loggers`, `mappings`, `conditions`, or `shutdown` can reveal sensitive information or allow altering application state; do not expose them wholesale just for debugging convenience.

Avoid configuring `include: "*"` in production. If the configuration uses multiple profiles, check the final resolved value after configuration files and environment variables are merged; the production profile must not accidentally inherit a wildcard from development configuration.

## 3. Use a Separate Management Port and Keep It on an Internal Network

Actuator can be separated from the user-facing HTTP port:

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
    address: 0.0.0.0
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

The application serves business requests on port 8080 and management endpoints on port 8081. In containers, bind to `0.0.0.0` or the required pod interface so Prometheus in another pod can connect. Then restrict port 8081 using a `NetworkPolicy`, firewall, or internal service configuration.

If the management server binds only to `127.0.0.1`, a Prometheus instance running in another pod or host will not be able to reach it. If it binds to `0.0.0.0` without network restrictions, the management port can be accessed by unintended workloads.

A separate management port is not automatically secure. Do not put this port into a public Service, Ingress, or Internet-facing load balancer. Create only internal routes dedicated to the monitoring system.

## 4. Protect Endpoints with Spring Security

With Spring Security, you can create a filter chain dedicated to Actuator. `EndpointRequest` matches by endpoint ID rather than hard-coded paths, so it continues working even when the base path changes.

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class ActuatorSecurityConfiguration {

@Bean
@Order(1)
SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .requestMatchers(EndpointRequest.to("prometheus")).hasRole("METRICS")
            .anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
}
```

In this example, the health endpoint is permitted according to the chosen policy; the Prometheus endpoint requires the `ROLE_METRICS` authority because `hasRole("METRICS")` automatically prepends the `ROLE_` prefix. All other Actuator endpoints are denied in this filter chain.

HTTP Basic is only an authentication mechanism; you must configure a `UserDetailsService`, `AuthenticationProvider`, or existing identity provider to issue the scraper account with the proper role. Use strong passwords stored in a secret manager and transmit them only over TLS. Do not hard-code usernames/passwords in source code.

When defining a custom `SecurityFilterChain`, Spring Boot's default security configuration may no longer apply as before. Ensure there is another filter chain with an appropriate order to protect the remaining business requests using the application's existing authentication mechanism. Do not leave non-Actuator requests unprotected by configuring only a single chain with a narrow matcher.

## 5. Grant Only the Required Scrape Permissions

The Prometheus account should have permission to read the metrics endpoint, without needing application administrative privileges. You can model a dedicated authority such as `ROLE_METRICS` and use it exclusively for the `prometheus` endpoint.

Authorization principles:

- Create a separate identity for each environment or scraper workload.
- Grant only the role required to read metrics.
- Do not use administrator accounts or business user accounts.
- Do not allow the scraper account to call `shutdown`, `env`, `heapdump`, or other management endpoints.
- Revoke credentials when Prometheus/the collector is replaced or the workload no longer needs access.

If your organization uses OAuth2 Resource Server, mTLS identity, or an authenticating reverse proxy, you can use that mechanism instead of Basic Auth. What matters is that the mapping from scraper identity to endpoint read permissions is clear and auditable.

## 6. Configure Prometheus to Send Credentials

When the endpoint requires HTTP Basic, Prometheus can read the password from a file mounted as a secret:

```yaml
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    scheme: https
    static_configs:
      - targets:
          - order-service.internal:8081
    basic_auth:
      username: metrics-scraper
      password_file: /etc/prometheus/secrets/order-service-password
    tls_config:
      ca_file: /etc/prometheus/secrets/metrics-ca.crt
```

Prometheus sends credentials when scraping and verifies the server certificate using the configured CA. The password file must be mounted from a secret store with minimal read permissions for the Prometheus process. Do not write passwords directly into `prometheus.yml`, public ConfigMaps, images, or Git repositories.

If using `scheme: http`, Basic Auth does not encrypt credentials in transit. Use HTTP only when the network path is already protected by another trusted encryption layer; production should generally use HTTPS or service mesh mTLS.

## 7. Use TLS or Mutual TLS

TLS encrypts the connection and allows Prometheus to verify the server's identity. With mutual TLS (mTLS), the server also requires the client to present a valid certificate, ensuring only workloads with a trusted client certificate can establish a connection.

The Prometheus client side can declare certificates:

```yaml
scrape_configs:
  - job_name: order-service
    scheme: https
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["order-service.internal:8081"]
    tls_config:
      ca_file: /etc/prometheus/secrets/server-ca.crt
      cert_file: /etc/prometheus/secrets/prometheus-client.crt
      key_file: /etc/prometheus/secrets/prometheus-client.key
      server_name: order-service.internal
```

The server side must be configured to require and verify the client certificate, typically at the management server or the reverse proxy/service mesh in front of it. Simply declaring `cert_file` and `key_file` in Prometheus does not enable mTLS on the server.

Certificate lifecycle management includes issuance, renewal, revocation, and zero-downtime replacement. Do not place private keys in images or repositories; mount them from a secret store and restrict read permissions. Avoid disabling certificate verification in production.

## 8. Restrict Access with Kubernetes NetworkPolicy

In Kubernetes, you can restrict ingress to application pods to only the monitoring namespace and Prometheus pods. Illustrative example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-prometheus-to-management
  namespace: application
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 8081
```

This example allows only Prometheus pods in the `monitoring` namespace to reach port 8081 of pods labeled `app: order-service`. Namespace/pod labels and ports must match the actual cluster. A `NetworkPolicy` takes effect only if the cluster's CNI supports policy enforcement; check default-deny and existing policies to avoid unintentionally broadening access.

`NetworkPolicy` is a connection source restriction layer; it does not replace Spring Security. If another pod can connect due to a misconfigured policy or network change, authentication must still prevent it from reading metrics.

## 9. Protect Endpoints Behind a Reverse Proxy or Service Mesh

Some systems do not have Prometheus call application pods directly, instead routing through an internal ingress, gateway, or sidecar. In that case:

- Publish the metrics route only on an internal listener.
- Restrict the scraper's source identity or service account.
- Use TLS/mTLS between hops as required by security policy.
- Do not let the proxy strip authentication headers and forward requests as a trusted caller without another verification mechanism.
- Restrict allowed HTTP methods; scrape endpoints typically only need `GET` and `HEAD` if supported by the exporter.
- Do not cache metrics responses for long, as data must reflect fresh samples; if caching is used, set a clear TTL and semantics.

If the proxy terminates TLS, protect the proxy-to-application leg with a trusted internal network or internal TLS as well. Do not assume the proxy-to-pod connection is automatically safe just because client-to-proxy is encrypted.

## 10. Metrics Endpoints Can Also Expose Sensitive Data

Metrics typically do not contain request payloads, yet they can still reveal operational details:

- Service name, hostname, pod, region, and application version.
- Queue names, database pools, dependencies, or internal endpoints.
- Custom tags that may accidentally contain user IDs, tenant IDs, order IDs, emails, or raw URLs.
- Thread counts, connection counts, request counts, and processing states that reveal load or activity timing.
- Custom meters that record values related to business data.

Do not put secrets, tokens, emails, personal data, or per-entity identifiers into metric tags. Use access-controlled logs/traces when investigating a specific request. High cardinality both increases cost and expands the amount of information that can be inferred from metrics.

## 11. Do Not Use Scrape Endpoints as Administrative Endpoints

A scrape endpoint should be dedicated to reading metrics. Avoid sharing a scraper account with endpoints that allow changing application configuration or state.

Some Actuator endpoints have sensitive behavior:

| Endpoint | Risk if broadly exposed |
| --- | --- |
| `env` / `configprops` | Can reveal configuration and environment details |
| `heapdump` | Generates a dump file that may contain sensitive data in the heap |
| `threaddump` | Reveals thread structure, classes, and internal state |
| `loggers` | Can modify runtime log levels if writes are permitted |
| `shutdown` | Can stop the application |
| `mappings` | Reveals routes and endpoint structure |

Enable administrative endpoints only when there is a clear use case, protect them with a separate role, and apply strict network restrictions. The scraper account should not receive these permissions.

## 12. Testing Endpoint Access Permissions

Tests should verify at least three cases: unauthenticated receives `401`, authenticated without the required role receives `403`, and a scraper with a valid role receives `200`.

Example with `MockMvc` and Spring Security Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PrometheusEndpointSecurityTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void requiresMetricsRole() throws Exception {
        mockMvc.perform(get("/actuator/prometheus"))
            .andExpect(status().isUnauthorized());

        mockMvc.perform(get("/actuator/prometheus")
                .with(user("regular-user").roles("USER")))
            .andExpect(status().isForbidden());

        mockMvc.perform(get("/actuator/prometheus")
                .with(user("scraper").roles("METRICS")))
            .andExpect(status().isOk());

        // Real Basic Auth test using a user configured in the test profile.
        mockMvc.perform(get("/actuator/prometheus")
                .with(httpBasic("scraper", "test-password")))
            .andExpect(status().isOk());
    }
}
```

Add the following dependency to test scope:

```groovy
testImplementation("org.springframework.security:spring-security-test")
```

The test assumes the Prometheus endpoint is exposed and the test profile provides a `scraper` user with the `METRICS` role. `user(...)` mocks a principal with authorities to verify authorization; `httpBasic(...)` goes through the Basic Auth mechanism and tests the actual test `AuthenticationProvider`/`UserDetailsService` configuration.

Additionally, verify that unexposed endpoints return `404`, the health endpoint follows the intended public/protected policy, and other administrative endpoints are denied. With a separate management port, run integration tests against the right port or test in the environment to confirm the listener is not published to a public ingress.

## 13. Credential Rotation and Exposure Handling

Scraper credentials should be rotated like other operational secrets:

1. Issue a new credential or certificate for Prometheus.
2. Update the secret mounted into Prometheus and confirm the scraper can use the new credential.
3. Update the application-side identity/credential or trust store to accept the new credential.
4. Revoke the old credential after targets have switched over.
5. Check authentication logs and scrape errors to confirm no old clients remain.

For systems requiring zero downtime, you can support a short transition window with two valid credentials, then revoke the old credential. Do not keep old credentials indefinitely.

If a credential is compromised, revoke or rotate it immediately, inspect management endpoint access logs, identify which workloads read the secret, and assess whether metrics data was accessed without authorization. Do not record the compromised secret in tickets, logs, or operational chat.

## 14. Observing the Scrape Endpoint Itself

The metrics endpoint also needs to be operated as a component that can fail. Monitor:

- Prometheus target health and scrape errors.
- HTTP status codes of scrape requests, especially `401`, `403`, `404`, and `5xx`.
- Scrape duration and response size.
- Scrape timeout rates or truncated responses.
- Certificate errors, certificate expiration, and authentication errors.
- Series count changes after adding new meters/tags.

When Prometheus fails to scrape, check in order: DNS/route, NetworkPolicy/firewall, management port/path, TLS handshake, authentication, authorization, and finally the exporter. `401` usually indicates missing or invalid credentials; `403` indicates the principal authenticated but lacks permission; `404` usually means the endpoint is not exposed or the path/base path is wrong.

Do not fix scrape errors by temporarily opening the endpoint publicly. Use logs and check each layer to identify the exact root cause.

## 15. Implementation Checklist

| Check | Expected outcome |
| --- | --- |
| Web exposure | Only `health` and `prometheus` or strictly required endpoints |
| Management listener | Dedicated port or internal listener, not routed through public ingress |
| Network policy | Only Prometheus/collector can connect to the management port |
| Authentication | Scraper has a dedicated identity; credentials come from a secret store |
| Authorization | Scraper only has the metrics-reading role; other endpoints are denied |
| Transport | HTTPS or mTLS; do not transmit Basic Auth over unencrypted networks |
| Secret handling | Do not commit/log passwords, tokens, private keys, or certificate secrets |
| Metrics labels | No PII, secrets, or high-cardinality IDs |
| Tests | Verify 401, 403, 200, and unexposed endpoints |
| Rotation | Process exists to replace and revoke credentials/certificates |

## 16. Guiding Principles

Expose only the required scrape endpoints, keep the management port on an internal network, authenticate the scraper, and grant a dedicated metrics-reading role. Use TLS or mTLS to protect transit; manage credentials in a secret store and rotate them regularly. NetworkPolicy/firewalls restrict connection sources, while Spring Security ensures only principals with the appropriate role can read the endpoint.

Keep the metrics endpoint dedicated to observability and do not share permissions with administrative endpoints. Control tags to avoid leaking sensitive data, test `401`/`403`/`200` responses, and monitor scrape errors after deployment. A well-protected scrape endpoint has minimal exposure, clear identity, least-privilege permissions, and a restricted network path.
