# Protecting connections to telemetry backends

## 1. Why do telemetry connections also need protection?

Spring Boot applications using **Spring Modulith** commonly send metrics, traces, and logs to an OpenTelemetry Collector or telemetry backend. This data helps observe the module graph at runtime, track event publications, measure processing times, and investigate cross-module failures. However, telemetry can also contain module names, event names, routes, exceptions, infrastructure details, trace attributes, and business data.

If an application sends telemetry over an unencrypted connection, anyone able to observe the network can read the data or tamper with requests. If the backend does not authenticate clients, unauthorized workloads can inject fake data or exhaust ingest resources. If the client does not verify the server's identity, the application could send telemetry to an imposter endpoint.

This lesson belongs to the **Security** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This learning module uses Spring Modulith to generate application module boundary documentation and observe interactions between parts of Spring Boot via the module graph, Actuator, event metrics, tracing, and context propagation. The direct topic here is **protecting connections to telemetry backends**: authenticating the server with TLS, authenticating the client with mTLS or tokens, configuring OTLP exporters, managing secrets, restricting egress, securing the Collector, and testing transport paths before production.

After this lesson, you will be able to:

1. Distinguish TLS, mTLS, and bearer token authentication.
2. Configure OTLP endpoints using HTTPS and trust the appropriate CA.
3. Use Spring Boot 4.x SSL bundles for trace, log, and metrics exporters.
4. Understand OTLP configuration differences between Spring Boot 3.5 and 4.x.
5. Secure the OTLP receiver on the OpenTelemetry Collector.
6. Manage tokens, client certificates, and CAs following rotation procedures.
7. Test TLS handshakes, client authentication, ingestion authorization, and ingest outcomes.

## 2. Connection model and trust boundaries

A pipeline typically has three hops:

1. **Application → nearby Collector:** the application sends OTLP traces, metrics, or logs.
2. **Collector → Collector gateway/backend:** the Collector batches, filters, or enriches attributes and forwards data.
3. **Collector/backend → storage and observability UI:** data is stored and queried by operators.

~~~mermaid
flowchart LR
    App["Spring Boot + Spring Modulith"]
    Local["OpenTelemetry Collector"]
    Gateway["Telemetry Gateway"]
    Store["Telemetry Backend"]
    IdP["Identity Provider"]
    App -->|"OTLP over TLS / mTLS"| Local
    Local -->|"TLS + OAuth2 client"| Gateway
    Gateway -->|"TLS"| Store
    Local -.->|"Token request"| IdP
    Gateway -.->|"Token validation"| IdP
~~~

If the application runs in the same Pod/host as the Collector, the first hop may use loopback or a Unix domain socket depending on architecture. The hop from the Collector to the gateway usually crosses the network and requires TLS plus a dedicated authentication mechanism. Do not assume an internal connection is automatically safe simply because it sits inside the same VPC or Kubernetes cluster.

### What needs protection

| Asset | Risk | Control |
| --- | --- | --- |
| Traces, metrics, logs | Eavesdropping or tampering in transit. | TLS, hostname verification, and certificate chain validation. |
| OTLP receiver | Unknown clients sending data or causing overload. | mTLS, OAuth2/bearer tokens, network policies, and rate limits. |
| Client credentials | Tokens/private keys leaked via repositories or logs. | Secret managers, mounted secrets, file permissions, and rotation. |
| Telemetry attributes | Personal data or secrets exported externally. | Redaction, attribute allowlists, sampling, and data minimization. |
| Collector gateway | Abused as a relay to other backends. | Egress allowlists, per-exporter authentication, and pipeline limits. |

## 3. Distinguishing TLS, mTLS, and bearer tokens

These three mechanisms answer different questions:

| Mechanism | Who is authenticated | Purpose |
| --- | --- | --- |
| **One-way TLS** | Client authenticates server using a certificate. | Encrypts the connection and prevents sending data to an imposter server. |
| **mTLS** | Client and server authenticate each other's certificates. | Identifies workloads permitted to connect at the transport layer. |
| **Bearer token / OAuth2** | Server authenticates client identity/permissions via token. | Authorizes by service account, tenant, or scope. |

TLS alone does not determine which clients are allowed to send data. mTLS provides client identity at the certificate layer; bearer tokens let the backend enforce policies by subject, audience, or scope. A system can combine both mTLS and OAuth2 when two control layers are needed.

**Always keep TLS enabled when using bearer tokens.** A token is a bearer credential; anyone who obtains it can use it until it expires or is revoked. Never send tokens over plain HTTP.

## 4. TLS server authentication via certificate chain

When an application connects to a Collector's HTTPS endpoint, the TLS client must:

1. Receive the server certificate and intermediate certificates.
2. Build a chain to a CA trusted by the client.
3. Verify certificate validity periods and signatures.
4. Verify the Subject Alternative Name (SAN) contains the endpoint hostname.
5. Complete the handshake before sending OTLP payloads.

If the backend uses a certificate issued by a public CA, the JVM trust store usually already contains that CA. If using a private CA, add the CA certificate into the trust material used by the exporter. With a private CA, trust the issuing CA rather than pinning a short-lived leaf certificate, unless you have a managed pinning and rotation process.

Do not disable certificate verification to work around handshake errors. Settings like `insecure`, `insecureSkipVerify`, or `trust-all` make the client accept forged servers and defeat the security objective.

## 5. OTLP endpoints, transport, and ports

OpenTelemetry Collector commonly uses default ports:

| Transport | Common port | Notes |
| --- | ---: | --- |
| OTLP/gRPC | 4317 | Uses HTTP/2 and gRPC. |
| OTLP/HTTP | 4318 | Uses HTTP; signal endpoints have paths like `/v1/traces`, `/v1/metrics`, `/v1/logs`. |

These are common default ports, not a guarantee of every Collector's configuration. Verify the actual receiver and network policy before configuring the application.

With OTLP/HTTP, a shared base endpoint might be:

~~~text
https://otel-gateway.example.net:4318
~~~

Spring Boot can append signal paths when using a shared endpoint. If setting separate endpoints per signal, use the exact path URL expected by each exporter, for example:

~~~text
https://otel-gateway.example.net:4318/v1/traces
https://otel-gateway.example.net:4318/v1/metrics
https://otel-gateway.example.net:4318/v1/logs
~~~

Do not point an HTTP exporter at a gRPC port or vice versa. A port/protocol mismatch may surface as connection reset, HTTP 404/415, or an HTTP/2 error rather than an authentication error.

## 6. Configuring HTTPS and SSL bundles on Spring Boot 4.x

Spring Boot 4.x supports configuring SSL bundles to share trust material and client certificates across connections. The example below uses PEM:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        otlp-client:
          truststore:
            certificate: file:/run/secrets/otel/collector-ca.pem
          keystore:
            certificate: file:/run/secrets/otel/client.crt
            private-key: file:/run/secrets/otel/client.key

management:
  opentelemetry:
    otlp:
      endpoint: https://otel-gateway.example.net:4318
      compression: gzip
      headers:
        Authorization: "Bearer ${OTEL_EXPORT_TOKEN}"
    tracing:
      export:
        otlp:
          ssl:
            bundle: otlp-client
          transport: http
    logging:
      export:
        otlp:
          ssl:
            bundle: otlp-client
  otlp:
    metrics:
      export:
        ssl:
          bundle: otlp-client
~~~

In this example:

- **truststore.certificate** holds the CA used to verify the Collector's certificate.
- **keystore.certificate** and **keystore.private-key** represent the client identity when the Collector requires mTLS.
- **management.opentelemetry.otlp.*** configures the shared endpoint, compression, and headers.
- Trace and log exporters reference the bundle under the `management.opentelemetry` namespace.
- The Micrometer OTLP metrics exporter references the bundle under the `management.otlp.metrics.export` namespace.

The bundle reference properties in the example are:

| Signal | SSL bundle property |
| --- | --- |
| Traces | management.opentelemetry.tracing.export.otlp.ssl.bundle |
| Logs | management.opentelemetry.logging.export.otlp.ssl.bundle |
| Metrics | management.otlp.metrics.export.ssl.bundle |

If using one-way TLS only, you can omit the keystore and configure only the truststore. If the backend does not use tokens, omit the `Authorization` header. Never put real tokens directly in YAML files or commit secrets to the repository.

### 6.1. Separate headers per signal

Boot 4.x allows setting separate endpoints/headers for traces, logs, and metrics. Signal-specific settings take precedence on key conflicts; signal-specific headers are merged with shared headers and override matching header names.

Example:

~~~yaml
management:
  opentelemetry:
    otlp:
      endpoint: https://otel-gateway.example.net:4318
      headers:
        Authorization: "Bearer ${OTEL_DEFAULT_TOKEN}"
    tracing:
      export:
        otlp:
          headers:
            X-Telemetry-Signal: traces
    logging:
      export:
        otlp:
          headers:
            X-Telemetry-Signal: logs
~~~

Only use a shared token when the backend genuinely grants the same permissions across all three signals. If metrics, traces, and logs have distinct permissions or tenants, issue separate credentials per signal.

## 7. mTLS: Collector requiring a client certificate

mTLS is useful when only workloads with valid certificates are allowed to send telemetry. On the client side, the application presents its certificate and proves possession of the private key. On the Collector side, the receiver verifies the client certificate against a trusted CA.

Example OTLP/HTTP receiver:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/tls/server.crt
          key_file: /etc/otel/tls/server.key
          client_ca_file: /etc/otel/tls/client-ca.pem

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

`cert_file` and `key_file` are the Collector server's certificate/private key. `client_ca_file` is the CA used to verify client certificates. The `debug` exporter is only for testing the pipeline; production requires an exporter to a real backend with corresponding data-protection settings.

Address `0.0.0.0` listens on all interfaces. In environments with multiple network interfaces, prefer binding to the appropriate private/Pod interface and restricting sources with firewalls or NetworkPolicies. If the platform requires binding all interfaces inside a container, keep the receiver on a private network and do not publish the port to the Internet.

### 7.1. Distinguish the two CAs

- **Server CA:** used by the application to verify the Collector's certificate.
- **Client CA:** used by the Collector to verify the application's certificate.

The two CAs may be the same or different depending on your PKI. Never place a CA's private key into the application or Collector runtime; distribute only the required certificate chains.

### 7.2. mTLS does not replace authorization

mTLS proves a workload possesses an issued certificate. If every workload in a cluster shares the same client certificate, the backend can only distinguish the entire group as a single identity. Issue distinct certificates per service/namespace/environment and enforce policies by subject/SAN when fine-grained authorization is needed.

## 8. Authentication with bearer tokens and OAuth2

A backend may require an HTTP header:

~~~http
Authorization: Bearer <access-token>
~~~

In Spring Boot, the header can be configured via `headers.*` properties or environment variables/secret injection. Example:

~~~yaml
management:
  opentelemetry:
    otlp:
      headers:
        Authorization: "Bearer ${OTEL_EXPORT_TOKEN}"
~~~

This is a static token configuration captured when the exporter is created. If tokens are short-lived and need automatic refresh, do not store an expiring access token in YAML and expect the exporter to refresh it automatically. Use a Collector as an intermediary to obtain tokens via OAuth2 client credentials or integrate a suitable workload identity mechanism.

### 8.1. Collector acquiring tokens for forwarding

The Collector supports auth extensions for exporters. Example using an OAuth2 client to fetch tokens from an identity provider and attach them to requests sent to a remote Collector:

~~~yaml
extensions:
  oauth2client:
    client_id: telemetry-agent
    client_secret: ${env:OTEL_OAUTH_CLIENT_SECRET}
    token_url: https://identity.example.net/oauth2/token

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  batch:

exporters:
  otlp_grpc/remote:
    endpoint: remote-collector.example.net:4317
    tls:
      ca_file: /etc/otel/tls/remote-ca.pem
    auth:
      authenticator: oauth2client

service:
  extensions: [oauth2client]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_grpc/remote]
~~~

This example illustrates the Collector's token mechanism; TLS configuration for the exporter to the remote endpoint must still match the backend's certificate/CA. If the Collector receives telemetry from applications over the network instead of loopback, enable TLS/mTLS or auth on that receiver as well.

## 9. Managing secrets and private keys

Telemetry credentials must be managed like database passwords or API keys:

- Obtain tokens/private keys from a secret manager or platform-mounted secret volume.
- Restrict read permissions on secret files to the user/container running the application.
- Never commit `.pem`, `.key`, tokens, or password-protected keystores to Git.
- Never print `Authorization` headers, private keys, token responses, or full exporter configurations to logs.
- Separate credentials by environment and service; avoid sharing one token across dev, staging, and production.
- Maintain a credential revocation process when a workload is compromised.

Example using an environment variable injected from a secret:

~~~yaml
management:
  opentelemetry:
    otlp:
      headers:
        Authorization: "Bearer ${OTEL_EXPORT_TOKEN}"
~~~

Environment variables are only a mechanism for passing values into a process, not a secret manager by themselves. Ensure the platform does not expose values in dashboards, process inspection, diagnostic dumps, or logs.

## 10. Configuration differences between Spring Boot 3.5 and 4.x

Do not copy OTLP namespaces verbatim across major versions:

| Feature | Spring Boot 3.5 | Spring Boot 4.x |
| --- | --- | --- |
| Trace endpoint | management.otlp.tracing.endpoint | management.opentelemetry.tracing.export.otlp.endpoint |
| Trace headers | management.otlp.tracing.headers.* | management.opentelemetry.tracing.export.otlp.headers.* |
| Trace TLS bundle property | No `ssl.bundle` field in `OtlpTracingProperties` 3.5. | management.opentelemetry.tracing.export.otlp.ssl.bundle |
| Metrics endpoint | management.otlp.metrics.export.url | management.otlp.metrics.export.url |
| Metrics headers | management.otlp.metrics.export.headers.* | management.otlp.metrics.export.headers.* |
| Metrics TLS bundle property | No `ssl.bundle` in `OtlpMetricsProperties` 3.5. | management.otlp.metrics.export.ssl.bundle |
| Common endpoint/headers across signals | Configured per signal. | Provides `management.opentelemetry.otlp.*` for shared endpoint, headers, and compression. |

Spring Boot 4.x can use SSL bundles for the corresponding exporters. Spring Boot 3.5 uses older property namespaces and has different limitations between traces and metrics. Therefore, do not assume a trace TLS customizer automatically applies to metrics or logs.

## 11. Advanced TLS configuration for the trace exporter on Boot 3.5

On Boot 3.5, `OtlpHttpSpanExporterBuilderCustomizer` lets you add a custom CA and client certificate to the HTTP trace exporter. The example below reads material from secret files:

~~~java
package com.example.shop.observability;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;

import org.springframework.boot.actuate.autoconfigure.tracing.otlp.OtlpHttpSpanExporterBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;

@Configuration(proxyBeanMethods = false)
class OtlpTraceTlsConfiguration {

    @Bean
    OtlpHttpSpanExporterBuilderCustomizer traceTlsCustomizer(
            ResourceLoader resourceLoader) {
        return builder -> {
            try {
                byte[] trustedCa = read(
                        resourceLoader.getResource("file:/run/secrets/otel/ca.pem"));
                byte[] clientKey = read(
                        resourceLoader.getResource("file:/run/secrets/otel/client.key"));
                byte[] clientCertificate = read(
                        resourceLoader.getResource("file:/run/secrets/otel/client.crt"));

                builder.setTrustedCertificates(trustedCa);
                builder.setClientTls(clientKey, clientCertificate);
            }
            catch (IOException ex) {
                throw new UncheckedIOException("Cannot load OTLP TLS material", ex);
            }
        };
    }

    private static byte[] read(Resource resource) throws IOException {
        try (InputStream input = resource.getInputStream()) {
            return input.readAllBytes();
        }
    }
}
~~~

`setTrustedCertificates` configures the CA used to verify the server; `setClientTls` configures the client's private key and certificate. If only one-way TLS is needed, omit reading the client key/certificate and the `setClientTls` call.

This customizer is for the **OTLP HTTP trace exporter**. If using gRPC, you need `OtlpGrpcSpanExporterBuilderCustomizer` and the corresponding gRPC builder API. For OTLP metrics in Boot 3.5, check the SSL mechanism of the Micrometer registry/client in use, or run a nearby Collector so the Collector handles the mTLS connection to the backend. Do not treat this trace snippet as security configuration for all three signals.

## 12. Protecting the Collector-to-backend hop as well

When using a Collector, the application only authenticates the nearby Collector. The Collector itself is an independent client and needs its own trust/auth when connecting to a remote backend.

A common operational model:

- The application sends to a Collector sidecar/agent over loopback or mTLS.
- The Collector agent sends to a gateway over TLS and OAuth2 client credentials.
- The gateway accepts connections only from authenticated agents/gateways.
- The gateway is permitted egress only to allowlisted telemetry backend endpoints.

Do not assume the Collector automatically inherits the application's token or client certificate. Every hop is a separate connection with its own endpoint, trust store, credentials, and retry policy.

## 13. Restricting egress and protecting the network

TLS and tokens do not replace network segmentation. At the infrastructure layer:

1. Allow application workloads to connect only to the required Collector host/service and port.
2. Allow the Collector gateway to egress only to required telemetry backends, identity providers, and DNS.
3. Do not expose the OTLP receiver publicly unless required; prefer private endpoints or internal load balancers.
4. Do not expose ports 4317/4318 via default public ingress.
5. Use Kubernetes NetworkPolicy, cloud security groups, or firewalls to restrict sources/destinations.
6. Monitor rejected connections and allowlist changes.

Example logical policy:

| Source | Destination | Port | Policy |
| --- | --- | ---: | --- |
| Application namespace | Internal Collector Service | TCP 4317 or 4318 | Allow by namespace/pod selector. |
| Untrusted namespace | Collector Service | TCP 4317/4318 | Deny. |
| Collector gateway | Telemetry backend | Per configured endpoint | Allow by approved FQDN/IP and port. |
| Application namespace | Arbitrary Internet | Any | Deny under default egress policy if appropriate. |
| Collector gateway | Identity provider | HTTPS 443 | Allow when using OAuth2 tokens. |

If using Kubernetes NetworkPolicy, ensure the CNI supports enforcement. DNS egress may need its own rule; when using FQDN allowlists, confirm whether the platform supports hostname-based policies or requires managing IP/CIDR ranges.

## 14. Minimizing sensitive data before export

Transport encryption does not make telemetry payloads automatically safe. Data may be retained long-term, replicated across Collectors, or accessed by multiple teams.

Before exporting, review:

- Do not put access tokens, cookies, passwords, private keys, or Authorization headers into span/log attributes.
- Avoid recording request/response bodies by default if bodies contain personal data or secrets.
- Redact SQL parameters, emails, phone numbers, payment references, and customer identifiers when unnecessary.
- Use low-cardinality attributes such as module name, event type, outcome, and environment for metrics.
- Use controlled trace/log fields for investigation, and restrict backend access permissions.
- Set retention and access policies according to telemetry sensitivity.

With Spring Modulith, event publication metrics can report module and event type; traces can carry module spans, methods, routes, and error details. Only add business attributes when there is a clear purpose and matching storage policy.

## 15. Testing TLS and mTLS from the application runtime environment

Test from the exact container/Pod or network namespace where the application actually runs. A test on a laptop does not prove the production container has the same DNS, CA file, or network route.

### 15.1. Verify the server certificate

~~~bash
openssl s_client \
  -connect otel-gateway.example.net:4318 \
  -servername otel-gateway.example.net \
  -CAfile /run/secrets/otel/collector-ca.pem \
  -verify_return_error
~~~

Expected: valid certificate chain, matching hostname/SAN, and verification succeeds. This command tests the TLS handshake; it does not prove token authentication or OTLP ingestion succeeds.

### 15.2. Verify mTLS

~~~bash
openssl s_client \
  -connect otel-gateway.example.net:4318 \
  -servername otel-gateway.example.net \
  -CAfile /run/secrets/otel/collector-ca.pem \
  -cert /run/secrets/otel/client.crt \
  -key /run/secrets/otel/client.key \
  -verify_return_error
~~~

Compare results with and without the client certificate. If the receiver requires mTLS, connections lacking a valid certificate must be rejected.

### 15.3. Verify OTLP ingest

After the handshake succeeds, emit a test observation/trace from the application. Verify:

1. The exporter logs no `UNAVAILABLE`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, or certificate verification errors.
2. The Collector receives the request and records the batch.
3. The pipeline has active processors/exporters.
4. Telemetry appears in the backend with the correct service name and resource attributes.
5. No tokens or private keys appear in logs.

Do not use an HTTP GET to `/v1/traces` to conclude the exporter works; an OTLP receiver expects requests using the proper protocol and method.

## 16. Testing configuration and operations in CI

Automated checks can include:

- Verifying configuration contains no `http://` endpoints in the production profile when the backend requires TLS.
- Verifying referenced SSL bundle names exist in configuration.
- Verifying secret paths are mounted in containers with sufficiently strict file permissions.
- Using a test Collector or TLS-enabled mock OTLP endpoint to verify the handshake.
- Including negative mTLS tests: missing certificates or certificates signed by untrusted CAs must fail.
- Including negative auth tests: missing, expired, or wrong-audience tokens must be rejected.
- Running a smoke test exporting a trace/metric/log and verifying the Collector receives it.
- Checking exporter error metrics and queue/drop metrics in the test environment.

Tests must never write real tokens or private keys into artifacts. Use dedicated test certificates, short-lived tokens, and mock backends.

## 17. Diagnosing telemetry backend connection errors

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| PKIX path building failed | JVM/exporter does not trust the CA signing the server certificate. | Add the right CA chain to trust material; verify the bundle is used by that signal's exporter. |
| No subject alternative DNS name matching | Endpoint hostname is not in the certificate SAN. | Use the right DNS name or reissue the certificate with an appropriate SAN. |
| certificate expired | Server/client certificate expired or clock skew. | Check system time, issue a new certificate, and rotate. |
| handshake_failure | Incompatible TLS version/cipher or mTLS certificate rejected. | Check protocol, certificate chain, key format, and client CA on the receiver. |
| HTTP 401 | Missing or invalid token. | Check Authorization header, issuer, audience, expiry, and secret injection. |
| HTTP 403 | Valid identity but lacks ingest permission. | Check scope/role/tenant and backend policy. |
| gRPC UNAUTHENTICATED | Invalid metadata token or client identity. | Check auth interceptor/headers and mTLS identity. |
| gRPC PERMISSION_DENIED | Backend denied client permissions. | Check policy and granted scopes. |
| Connection refused/timeout | Wrong host/port, firewall, or route. | Check DNS, service endpoint, egress policy, and Collector receiver. |
| HTTP 404/415 | Wrong OTLP path or protocol/encoding. | Use the correct HTTP signal path or gRPC endpoint. |
| App exports traces but metrics fail | Traces and metrics use separate exporter/config namespaces. | Check dependencies, endpoints, headers, and SSL bundle for each signal. |
| Local Collector receives data but backend shows nothing | Collector pipeline/exporter/auth or remote egress failed. | Check Collector logs, exporter queue, auth token, and remote TLS. |
| Works after restart but breaks after token rotation | Static token loaded at startup or exporter does not refresh. | Use token refresh/Collector auth extension or recreate exporter per procedure. |

Do not enable debug logging that leaks Authorization headers or sensitive payload data in production. When tracing a TLS handshake is needed, use a test environment and restrict log access.

## 18. Certificate and token rotation

Rotation must avoid breaking active connections:

### CA rotation

1. Distribute the new CA into the client's trust bundle first.
2. Configure the server/Collector to use a new certificate chaining to the new CA.
3. Verify handshakes from real workloads.
4. Wait out the transition window and confirm no old certificates remain.
5. Remove the old CA from the trust bundle.

### Client certificate rotation

1. Issue a new client certificate for the proper service identity.
2. Add the CA signing the new client certificate to the Collector's trust bundle.
3. Mount the new certificate/key and reinitialize the exporter or workload via supported reload mechanisms.
4. Confirm the Collector recognizes the new client identity.
5. Revoke the old certificate after all instances have switched over.

### Token rotation

1. Issue a new token/secret and allow a brief overlap if the backend supports it.
2. Update the secret manager or OAuth2 client credentials.
3. Confirm the exporter/Collector succeeds using the new token.
4. Revoke the old token.
5. Verify the old token no longer appears in logs, manifests, or configuration history.

Whether an SSL bundle or secret volume supports live reload depends on the configuration and components in use; do not assume every exporter automatically reloads files when they change on disk. Test rotation on the exact Spring Boot/OpenTelemetry exporter version you run.

## 19. Pre-production checklist

- [ ] OTLP endpoints use HTTPS or gRPC TLS; never send telemetry over untrusted networks over plain HTTP.
- [ ] Server certificate chain is verified and hostname matches SAN.
- [ ] Private CA is added to the trust material of the right exporters.
- [ ] mTLS is enabled when transport-layer workload authentication is required.
- [ ] Tokens/OAuth2 have appropriate audience, scope, and lifetime.
- [ ] Tokens/private keys are supplied via secret manager or mounted secrets.
- [ ] No credentials or sensitive payloads are written to logs.
- [ ] Traces, metrics, and logs each have accurate endpoint/header/SSL configurations.
- [ ] Property namespaces match the running Spring Boot version.
- [ ] Collector receiver is exposed only on required interfaces/networks.
- [ ] Collector-to-backend has its own TLS and auth for that hop.
- [ ] Egress allowlists restrict hosts/ports to Collector, backend, and identity provider.
- [ ] Telemetry attributes are redacted and retention is defined.
- [ ] TLS, mTLS, positive/negative auth, and OTLP ingest tests exist.
- [ ] Alerts exist for expiring certificates, exporter failures, and Collector queue/drops.
- [ ] Runbooks exist for rotating and revoking tokens/certificates.

## 20. Official references

- **Spring Boot — Observability:** https://docs.spring.io/spring-boot/reference/actuator/observability.html — configuring OTLP endpoints, headers, compression, and environment variable mapping on Boot 4.x.
- **Spring Boot — Tracing:** https://docs.spring.io/spring-boot/reference/actuator/tracing.html — configuring OTLP tracing exporters and builder customizers.
- **Spring Boot — SSL:** https://docs.spring.io/spring-boot/reference/features/ssl.html — JKS/PEM SSL bundles, truststores, and keystores for clients/servers.
- **Spring Boot 3.5 — Tracing:** https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html — Boot 3.5 OTLP dependencies and properties.
- **Spring Boot 3.5 — OtlpTracingProperties API:** https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/tracing/otlp/OtlpTracingProperties.html — Boot 3.5 trace exporter configuration fields.
- **Spring Boot 3.5 — OtlpHttpSpanExporterBuilderCustomizer API:** https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/tracing/otlp/OtlpHttpSpanExporterBuilderCustomizer.html — extension point for the trace exporter.
- **OpenTelemetry Collector — Configuration:** https://opentelemetry.io/docs/collector/configuration/ — configuring receivers/exporters, authenticators, and pipelines.
- **OpenTelemetry Collector — Security guidance:** https://opentelemetry.io/docs/security/config-best-practices/ — securing the Collector, storing secrets, and reducing attack surface.
- **OpenTelemetry — Handling sensitive data:** https://opentelemetry.io/docs/security/handling-sensitive-data/ — data minimization and processors for handling sensitive attributes.
- **OpenTelemetry — Collector hosting best practices:** https://opentelemetry.io/docs/security/hosting-best-practices/ — least privilege, protecting receivers, and Collector resources.
- **OpenTelemetry Protocol — Exporter specification:** https://opentelemetry.io/docs/specs/otel/protocol/exporter/ — endpoints, TLS certificates, and exporter authentication.

## 21. Summary

Protecting telemetry backend connections requires combining **encryption, authentication, authorization, and network controls**. TLS verifies the server and encrypts payloads; mTLS additionally verifies client workloads; bearer tokens/OAuth2 add identity- and scope-based authorization. Every hop from the application to the Collector and on to the backend must have appropriate trust material and credentials.

Spring Boot 4.x supports SSL bundles for the respective OTLP exporters, whereas Boot 3.5 uses older property namespaces and has different limitations between traces and metrics. Verify configurations for your exact version and per signal, keep secrets out of repositories, restrict egress, test rejection cases, and establish rotation procedures. When these layers are controlled, Spring Modulith telemetry can be shipped to backends for operations without turning the observability pipeline itself into a data leak vector or unauthorized ingestion gateway.
