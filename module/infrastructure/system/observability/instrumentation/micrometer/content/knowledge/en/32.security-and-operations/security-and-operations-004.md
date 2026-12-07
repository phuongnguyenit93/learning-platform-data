# TLS, Network Policies, and Authorization for Sending Data to Receiving Systems

Micrometer helps Java applications record metrics, but the data is only useful when delivered to the right receiving system and protected throughout transit. Metrics can reveal service names, routes, transaction states, dependency topology, traffic volume, and internal health. Export endpoints must therefore be protected as an operational interface with dedicated access controls.

When designing the metrics transport path, three questions must be answered:

1. **Who connects to whom?** Prometheus typically initiates scrapes against the application's endpoint; with push registries or OTLP, the application initiates connections to the collector/backend.
2. **Is the connection protected?** TLS authenticates the server and encrypts transit; mTLS can authenticate the client as well.
3. **Is the sender allowed to send or read data?** Identity authentication, authorization, network policies, and endpoint restrictions are required.

TLS, network policies, and authorization address different layers. Enabling HTTPS alone does not restrict who can scrape; having a `NetworkPolicy` alone does not encrypt data; and valid tokens should never be transmitted over unprotected connections.

## 1. Identify the Metrics Transport Model Before Configuring Security

Micrometer supports multiple registry models. How you protect them depends on the direction of data transfer.

| Model | Connection initiator | Endpoint to protect | Permissions to grant |
|---|---|---|---|
| Prometheus pull | Prometheus connects to the application | `/actuator/prometheus` or the corresponding scrape endpoint | Prometheus is permitted to read the service's metrics |
| OTLP push via collector | Application connects to the OpenTelemetry Collector | Collector's OTLP receiver | Workload is permitted to send telemetry to the collector |
| Direct registry push | Application connects to the metrics backend | Backend ingest API | Service identity is permitted to write metrics to the right project/account |
| Pushgateway | Application or job connects to Pushgateway | Pushgateway API | Job is permitted to write its managed metric group |

In the Prometheus pull model, the application does not actively push metrics to Prometheus. Prometheus accesses the application's export endpoint on a scrape schedule.

In the OTLP or push registry model, the application needs egress permission to the receiver. The collector may then forward data to the backend over a separate connection; the application's send permissions and the collector's send permissions should be managed separately.

Do not open both ingress and egress broadly simply because the model has not been determined. Diagram the data flow and grant permissions only for the required destinations, ports, and identities.

## 2. Distinguish TLS, mTLS, Authentication, and Authorization

| Mechanism | What does it protect? | Example |
|---|---|---|
| TLS | Encrypts data in transit and authenticates the server certificate | Prometheus verifies the application's certificate |
| Mutual TLS (mTLS) | Two-way TLS; the server also verifies the client certificate | Application accepts connections only from Prometheus with a valid client certificate |
| HTTP authentication | Verifies identity at the application layer | Bearer token or OAuth2 access token |
| Authorization | Decides what an identity can do | Only the `METRICS_SCRAPER` role can read the Prometheus endpoint |
| Network policy | Restricts sources/destinations allowed to connect at the network layer | Only the monitoring namespace can reach the management port |
| Secret management | Protects tokens, private keys, and passwords | Kubernetes Secret or secret manager |

TLS does not automatically grant permission to read metrics. A client can complete the TLS handshake and still receive HTTP 401 or 403 if it lacks credentials or authorization.

mTLS verifies the client certificate at the transport layer. The system still needs rules mapping the certificate identity to read or write permissions. Do not treat every certificate signed by the same CA as having identical permissions if that CA issues certificates for multiple workload types.

## 3. Secure the Spring Boot Actuator Scrape Endpoint

With the Prometheus registry, the endpoint is typically:

```text
/actuator/prometheus
```

Expose only the required endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Exposure only allows the endpoint to be published through the web layer. It does not replace authentication or authorization.

One way to isolate management endpoints is to use a separate management port:

```yaml
server:
  port: 8080

management:
  server:
    port: 8443
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

When using a separate port, configure a firewall or `NetworkPolicy` so only Prometheus and operational components can access the management port. The user-facing application port should not accidentally expose metrics endpoints.

Do not bind the management server to all interfaces if the deployment architecture does not require it. The bind address, service type, ingress, and load balancer must match the internal network dedicated to scraping.

## 4. Enable TLS on the Management Endpoint

If the management server uses a separate port, Spring Boot can configure SSL for the management server. The example below uses a PKCS12 keystore mounted from a secret volume:

```yaml
management:
  server:
    port: 8443
    ssl:
      enabled: true
      key-store: file:/run/secrets/metrics-server.p12
      key-store-type: PKCS12
      key-store-password: ${METRICS_KEYSTORE_PASSWORD}
      key-alias: metrics
```

The password value in the example is an environment placeholder. In a real application, inject the value from a secret manager or secret volume using the platform's mechanism. Do not commit passwords, private keys, or keystores containing private keys into the repository.

The server certificate must:

- Be unexpired and have a trusted CA chain.
- Have a SAN matching the hostname Prometheus uses to connect.
- Have appropriate key usage for TLS server authentication.
- Be rotated before expiration.
- Have its private key restricted to read access only for the necessary process.

The client must verify the certificate and hostname. Do not use settings that skip certificate verification just to make scraping work. If there is a hostname mismatch, fix the DNS/target or issue a certificate with the correct SAN.

If mTLS is required, the management server needs a truststore containing the CA that issued the client certificate and must enable client certificate enforcement. Example addition:

```yaml
management:
  server:
    ssl:
      trust-store: file:/run/secrets/prometheus-client-truststore.p12
      trust-store-type: PKCS12
      trust-store-password: ${PROMETHEUS_TRUSTSTORE_PASSWORD}
      client-auth: need
```

At the application layer, continue mapping the certificate/client principal to endpoint read permissions. `client-auth: need` requires the client to present a valid certificate during the TLS handshake; it does not automatically grant the `SCOPE_metrics.read` authority.

## 5. Configure Prometheus to Scrape Over HTTPS

Example of Prometheus scraping the management endpoint using HTTPS and a bearer token:

```yaml
scrape_configs:
  - job_name: order-service
    scheme: https
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - order-service.app.svc:8443
    bearer_token_file: /etc/prometheus/secrets/order-service-metrics-token
    tls_config:
      ca_file: /etc/prometheus/certs/metrics-ca.crt
      server_name: order-service.app.svc
```

In this example:

- `scheme: https` requires TLS.
- `ca_file` provides the CA for Prometheus to verify the server certificate.
- `server_name` is the hostname used to verify SAN and SNI.
- `bearer_token_file` provides the token for HTTP-layer authentication.

The token file must be mounted from a secret store with minimal read permissions. Do not write tokens to logs, dashboards, public configs, or command lines easily exposed via process listings.

If the service requires mTLS, Prometheus can additionally send a client certificate:

```yaml
tls_config:
  ca_file: /etc/prometheus/certs/metrics-ca.crt
  server_name: order-service.app.svc
  cert_file: /etc/prometheus/certs/prometheus-client.crt
  key_file: /etc/prometheus/secrets/prometheus-client.key
```

The client certificate and private key must be managed like credentials. The server must trust the CA that issued the client certificate and have a policy determining which certificates are allowed to access the endpoint.

Do not configure `insecure_skip_verify: true` in production environments. That setting disables server certificate verification and weakens protection against endpoint spoofing.

## 6. Authorize the Endpoint with Spring Security

Even when the endpoint only listens on the management port, HTTP-layer authentication and authorization are still required. The example below permits the health endpoint within a controlled network, allows only tokens with authority `SCOPE_metrics.read` to read the Prometheus endpoint, and denies all other actuator endpoints:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ActuatorSecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("prometheus"))
                    .hasAuthority("SCOPE_metrics.read")
                .requestMatchers(EndpointRequest.toAnyEndpoint()).denyAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

This example assumes the application already has a suitable JWT decoder or issuer configured. Prometheus's token needs the `metrics.read` scope; tokens for other workloads should not automatically receive that scope.

If the system uses API keys, Basic Authentication, or X.509 instead of JWT, apply the corresponding mechanism and restrict permissions to the exact endpoint. When customizing Spring Security, test both application requests and actuator requests; a `SecurityFilterChain` that only matches actuator without another chain can leave remaining requests unprotected.

## 7. Restrict Exposed Data

A metrics endpoint generally does not need all actuator endpoints. Expose only the exact list:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Avoid unnecessarily exposing endpoints that can disclose configuration, environment, bean inventory, heap dumps, thread dumps, or other internal information. Access to sensitive endpoints must be reviewed separately and should not share the metrics-scraping role.

Metrics can also contain sensitive information if instrumentation uses improper tags. Before exporting, verify:

- No access tokens, API keys, passwords, or session IDs.
- No emails, phone numbers, or personally identifiable data.
- No full URLs containing dynamic IDs or sensitive query strings.
- No SQL, exception messages, or arbitrary payloads as tags.
- Service names, environments, regions, and tenant groups contain only approved public/internal values.

Do not put secrets into tags or descriptions. Hiding an endpoint does not fix a meter that already contains sensitive data in its label values.

## 8. NetworkPolicy for Prometheus Pull and OTLP Push

In Kubernetes, a `NetworkPolicy` can restrict which pods may connect to the management port and which OTLP collector the application may connect to.

The example below illustrates a service that is both scraped by Prometheus on port 8443 and sends OTLP to a collector on port 4317:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-service-telemetry
  namespace: app
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: order-service
  policyTypes:
    - Ingress
    - Egress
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
          port: 8443
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app.kubernetes.io/name: otel-collector
      ports:
        - protocol: TCP
          port: 4317
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

This is an example with hypothetical labels and ports. Replace namespaces, pod labels, ports, and DNS labels to match your actual cluster. `NetworkPolicy` effectiveness depends on CNI enforcement support.

When a policy selects `Ingress` and `Egress`, other flows may be blocked if there are no rules yet for databases, service discovery, business APIs, or other dependencies. Consolidate all valid required flows into the workload's policy. Kubernetes `NetworkPolicy` objects are additive across policies applied to a pod; another allow policy can open additional flows.

If a service only uses Prometheus pull, no egress rule to the OTLP collector is needed. If a service only pushes OTLP, do not open an ingress scrape port for Prometheus. Grant both only when the application genuinely uses both models.

## 9. Security Configuration for OTLP Metrics Push

With OTLP push, the application connects to the collector's receiver. The endpoint must use TLS and an authentication mechanism supported by the collector/backend.

Example Spring Boot configuration for the OTLP metrics exporter (cross-check prefixes and properties with your Spring Boot/Micrometer version):

```yaml
management:
  otlp:
    metrics:
      export:
        url: https://otel-collector.observability.svc:4318/v1/metrics
        step: 30s
        headers:
          Authorization: Bearer ${OTLP_METRICS_TOKEN}
```

The token is injected at deploy time from a secret store. Do not store real tokens in YAML files or source control. The collector must verify credentials and accept data only from authorized workloads.

With OTLP/gRPC, the endpoint and port typically differ from OTLP/HTTP. Do not confuse gRPC port 4317 with HTTP port 4318; exporter configuration must match the enabled receiver. If the collector uses an internal CA, configure trust material for the JVM/exporter to verify the collector's certificate. How a truststore or SSL bundle is supplied depends on the exporter and version.

If using another push registry such as Datadog or New Relic, configure the API key, endpoint, TLS, and project permissions according to that registry's guidance. Micrometer does not have a single universal property across all backends.

## 10. Least Privilege for Workloads

Identities that send metrics should be separated per service or service group. Do not share a single administrative API key across all applications.

A least-privilege design may include:

- Service A only writes metrics to Service A's project or tenant.
- Service B uses its own credentials and writes only to its assigned namespace.
- Prometheus only reads declared scrape endpoints.
- The collector only sends telemetry to permitted destination backends.
- Dashboard users only read data within their granted scope.
- Operators have permission to update credential configuration without needing access to unrelated business data.

If the backend supports workload identity, cloud IAM, or short-lived service account tokens, prefer those over long-lived API keys. If API keys must be used, create separate keys per workload, set expiry/rotation, and limit permissions to ingest only.

Granting permission to write metrics does not mean granting dashboard administration or data deletion permissions. Writing telemetry and administering the backend are two separate permissions.

## 11. Certificate and Secret Management

Certificates and credentials need a clear lifecycle:

1. Issue certificates from a trusted organizational or provider CA.
2. Store private keys and tokens in a secret manager or secret volume.
3. Grant read permissions only to the process that needs them.
4. Record expiration dates and owners.
5. Rotate ahead of expiration, avoiding changing all workloads simultaneously.
6. Verify connectivity after rotation.
7. Revoke old credentials after all parties have switched to the new ones.

For certificates, verify the chain, SAN, key usage, system clock, and truststore. For tokens, verify audience, issuer, expiry, scope, and permitted projects/resources.

Do not write secrets into logs, exception messages, metric tags, trace attributes, or debug endpoints. At startup, logs should only record safe configuration status such as "OTLP authentication configured," never the token value or private key.

## 12. Securing the Path Between Collector and Backend

If the application sends to a collector, the data may travel onward to a metrics backend or tracing backend. TLS between the application and the collector does not protect the collector-to-backend leg.

List every hop:

```text
Application
   | TLS + workload credential
   v
OpenTelemetry Collector
   | TLS + backend-specific credential
   v
Metrics Backend
```

Each hop requires:

- Specific endpoint and port.
- TLS validation and CA trust.
- Client identity.
- Ingest permissions scoped to project/tenant.
- Network egress/ingress rules.
- Retry, queue, and data limits.
- Logging that does not expose credentials.

If a collector receives OTLP from multiple namespaces, do not expose a single open receiver to the entire cluster without authentication and network restrictions. Use internal receiver listeners, mTLS, or authentication extensions suitable for your deployment capabilities.

## 13. Retries, Queues, and Failed Send Permissions

Strong security does not mean data will always be delivered successfully. Expired tokens, expired certificates, DNS failures, incorrect `NetworkPolicy` rules, or overloaded receivers can all cause export failures.

Monitor:

- Failed or rejected export requests.
- HTTP 401/403 caused by credentials or authorization.
- TLS handshake errors and certificate validation failures.
- Timeouts, connection refused, and DNS failures.
- HTTP 429 or 5xx from the receiver/backend.
- Full queues, exhausted retries, or dropped telemetry if exposed by the exporter/collector.

Do not retry endlessly at high speed when receiving 401/403; invalid credentials need to be fixed. For 429 or transient errors, use retry/backoff according to the exporter/collector mechanism. Bound queues and memory so telemetry cannot exhaust the application's heap.

Metrics export can also create a feedback loop if export errors are recorded only via the failing exporter itself. Use logs or an independent health signal for critical telemetry pipeline failures.

## 14. Verifying TLS and Access Permissions

You can inspect the certificate chain and hostname using OpenSSL:

```bash
openssl s_client \
  -connect order-service.app.svc:8443 \
  -servername order-service.app.svc \
  -CAfile metrics-ca.crt
```

Verify the HTTP endpoint using the trusted CA and issued credentials:

```bash
curl --cacert metrics-ca.crt \
  --header "Authorization: Bearer $METRICS_TOKEN" \
  https://order-service.app.svc:8443/actuator/prometheus
```

Do not use `curl -k` to bypass certificate verification in acceptance tests. To verify the endpoint requires authentication, test a request without a token and confirm the server returns 401; use a token lacking scope to confirm 403; and use a properly authorized token to confirm 200.

For `NetworkPolicy`, test from the exact source namespace/pod. A `curl` command from a laptop or admin pod might succeed while the Prometheus pod remains blocked because the network sources differ.

## 15. Distinguishing Connection Errors from Permission Errors

| Symptom | Layer that may cause the error | What to check |
|---|---|---|
| DNS lookup failure | DNS/network | Service name, namespace, DNS egress |
| Connection refused | Service/port/listener | Management port, target port, pod readiness |
| Timeout | NetworkPolicy, route, firewall, or overloaded receiver | Source/destination flows, packet path, timeout |
| TLS unknown CA | Trust configuration | CA file, truststore, chain |
| Hostname mismatch | Certificate identity | SAN and target hostname |
| Certificate expired | Certificate lifecycle | `NotAfter`, rotation, and clock |
| HTTP 401 | Authentication | Token, issuer, expiry, header |
| HTTP 403 | Authorization | Scope, role, service identity |
| HTTP 404 | Path/exposure | Metrics path and Actuator exposure |
| HTTP 429 | Ingest quota/rate limit | Backend quota and retry/backoff |
| HTTP 5xx | Receiver/backend | Receiver health, capacity, and exporter retry |

Do not solve TLS errors by disabling certificate verification; do not solve 403 errors by granting system-wide admin privileges. Identify the exact layer rejecting the connection and fix the corresponding configuration.

## 16. Post-Deployment Operational Verification

For Prometheus pull, verify:

- The target status is `UP`.
- The scrape endpoint returns HTTP 200.
- Scrape duration and sample count are within expectations.
- Series have the expected label set without sensitive data.
- Token/certificate rotation does not drop target connectivity.

PromQL example to check the target:

```promql
up{job="order-service"}
```

You can also monitor:

```promql
scrape_duration_seconds{job="order-service"}
```

For OTLP push, check exporter/collector metrics for accepted, rejected, and failed requests, queue size, and dropped telemetry matching your exact collector version. Collector metric names vary by component and configuration; inspect the collector's telemetry endpoint rather than guessing names.

Do not verify only once immediately after deployment. Re-verify after restarts, after token/certificate rotation, and during temporary receiver unavailability.

## 17. Pre-Release Security Checklist

- [ ] Identified pull or push model for each metrics flow.
- [ ] Management endpoint exposed only on necessary networks.
- [ ] Only strictly required health and metrics endpoints exposed.
- [ ] TLS enabled and clients verify the server certificate.
- [ ] SAN matches the hostname used to connect.
- [ ] mTLS enabled when transport-layer client authentication is required.
- [ ] HTTP authentication and authorization restricted to the proper service identities.
- [ ] Prometheus tokens or OTLP credentials stored in a secret manager.
- [ ] NetworkPolicy allows only required sources/destinations and ports.
- [ ] Egress policy still permits valid dependencies such as DNS and business backends.
- [ ] No secrets or personal data in metric tags.
- [ ] Collector-to-backend hop is also protected.
- [ ] Rotation, expiry, and revocation procedures exist for credentials.
- [ ] Retry/backoff and queues are bounded.
- [ ] Tested 401, 403, TLS failures, and NetworkPolicy from the actual workloads.
- [ ] Alerts configured when scraping or exporting is interrupted.

Metrics are an operational interface that can reveal the internal structure and state of a system. Determine the direction of data flow first, protect every hop with TLS, restrict network paths with policies, and grant read/write permissions using least-privilege identities. For Prometheus pull, protect the application's scrape endpoint; for OTLP or push registries, protect the receiver and egress credentials. Periodically verify certificates, tokens, authorization, rotation, and export health so observability data stays both available and delivered to the right receiving system.

## References

- [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — exposure and securing management endpoints.
- [Spring Boot SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html) — SSL and certificate configuration in Spring Boot.
- [Prometheus Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape configuration, TLS, and authentication.
- [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — restricting ingress and egress by pod/namespace.
- [OpenTelemetry Collector Security](https://opentelemetry.io/docs/security/config-best-practices/) — securing receivers, exporters, and telemetry pipelines.
