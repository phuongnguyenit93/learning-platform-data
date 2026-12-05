# Managing exporter credentials

## 1. Why do exporters need credentials?

In a Spring Boot application using **Spring Modulith**, Micrometer Tracing can record calls across application modules such as **orders**, **inventory**, **payments**, and **notifications**. Spans are assembled into traces and then sent to an OpenTelemetry Collector or tracing backend by an **exporter**. If the telemetry receiving endpoint sits outside the process or outside a trusted network, the system needs to authenticate the client and protect data in transit.

An **exporter credential** is the information an application or collector uses to prove its identity when sending telemetry to an endpoint. Credentials can be a bearer token/API key in a header, authentication tokens issued by OAuth2, or a client certificate used for mutual TLS (mTLS).

A common mistake is writing tokens directly into `application.yml`, committing config files to Git, or enabling HTTP wire logging that exposes `Authorization` headers. Another mistake is sharing a single credential across multiple services, making revocation or access investigation difficult.

The lesson **"Managing exporter credentials"** belongs to the **Security** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module uses Spring Modulith to generate application module boundary documentation and observe interactions between parts of a Spring Boot application. This lesson focuses on OTLP trace exporter credentials, how to store and supply secrets, TLS/mTLS, token rotation, and validating safe configuration.

After this lesson, you will be able to:

- Distinguish endpoints, credentials, TLS certificates, and trace context.
- Identify credentials used at each hop: application → collector → backend.
- Configure bearer tokens/API keys via Spring Boot properties without writing secrets into source code.
- Distinguish OTLP tracing properties between Spring Boot 3.5 and Spring Boot 4.x.
- Use Kubernetes Secrets or a secret manager to supply credentials at runtime.
- Configure trust certificates and client certificates for TLS/mTLS.
- Understand when to use OAuth2/workload identity instead of static tokens.
- Rotate, revoke, and test credentials without exposing secret values.
- Diagnose 401/403, TLS handshake, and exporter authentication errors.

## 2. Distinguishing security artifacts in the telemetry transport path

A tracing pipeline typically has two separate hops:

~~~mermaid
flowchart LR
    A["Spring Boot application"] -->|"OTLP + TLS + app credential"| B["OpenTelemetry Collector"]
    B -->|"OTLP + TLS + collector credential"| C["Trace backend"]
    A -.->|"Trace context propagation"| D["Other service / module"]
~~~

- **Application → Collector:** the application's credential is verified by the Collector upon receiving OTLP.
- **Collector → Backend:** the Collector may use a different credential to send data to the backend.
- **Service → Service:** trace context is propagated to link spans. Trace ID is not a credential and is not used for authentication.
- **TLS:** encrypts transit and verifies server identity via certificates.
- **mTLS:** both sides verify each other's certificates; the client certificate can represent workload identity.

| Component | Function | Is it a secret? |
| --- | --- | --- |
| OTLP endpoint | Address receiving traces, e.g. HTTPS host and port | Usually not, though still internal configuration info |
| API key/bearer token | Authenticates the application or collector | Yes |
| OAuth2 client secret | Allows a workload to obtain an access token | Yes |
| Access token | Proves permission to send telemetry for a limited period | Yes |
| CA certificate | Verifies peer certificates | Typically not a secret |
| Client certificate | Public identity of the client in mTLS | Not a secret key, but integrity must be protected |
| Client private key | Proves ownership of the client certificate | Yes |
| traceId/spanId | Links logs and spans | Not a credential; still needs management as operational data |

Never embed tokens, private keys, or passwords into trace attributes, baggage, resource attributes, metric labels, or log messages. Those fields serve observability and may be exported to many other systems.

## 3. Choosing the right authentication mechanism

### 3.1. Bearer token or API key

This is straightforward when the Collector or tracing backend requires an authentication header. Example:

~~~http
Authorization: Bearer <TOKEN>
~~~

Or the backend may require a custom header such as `X-API-Key`. The header name and format must match the receiving endpoint's contract.

Advantages:
- Easy to configure with HTTP OTLP exporters.
- Easy to issue separate credentials per service/environment.
- Tokens can be revoked and replaced without re-releasing the application if secrets are supplied via runtime configuration.

Limitations:
- Static tokens can be long-lived and copied.
- Expired tokens must be reissued.
- If HTTP headers are logged or configs are dumped, tokens can leak.

Only send bearer tokens over HTTPS or a verified TLS channel. Never send tokens over plain HTTP, even inside a private network, except in completely isolated local test environments with no real data.

### 3.2. OAuth2 access tokens and workload identity

For systems supporting OAuth2/OIDC, workloads can use client credentials or workload identity to obtain short-lived access tokens. The Collector can use an authenticator extension to fetch tokens when exporting; the receiver can also validate tokens sent by clients.

Advantages:
- Tokens have limited lifetimes, scopes, and audiences.
- Permissions can be revoked or adjusted at the identity provider.
- Avoids distributing a long-lived API key to every instance.

Limitations:
- Requires an identity provider, token endpoint, and refresh configuration.
- Must handle token expiry, clock skew, audience, and scope permissions.
- Not every exporter automatically supports fetching and refreshing OAuth2 tokens.

If a Spring Boot exporter is configured only with a static `Authorization` header, changing a token in the secret store does not automatically turn it into an OAuth2 client. When dynamic tokens are needed, use a mechanism supported by the exporter/SDK or offload outbound authentication to a Collector with an OAuth2 client authenticator.

### 3.3. TLS and mTLS

TLS protects data confidentiality and integrity in transit while verifying the server's certificate. mTLS adds client certificate verification so the Collector/backend knows which workload is connecting.

- **Server TLS:** the application verifies the Collector's certificate.
- **Client certificate:** the application presents its certificate when connecting.
- **mTLS:** the Collector verifies the client certificate against a trusted CA; the application also verifies the Collector's certificate.

TLS does not replace authorization. A client holding a valid certificate may still need policies governing which tenant/project it may send traces to.

## 4. Configuring bearer tokens with Spring Boot 3.5

In Spring Boot 3.5, OTLP tracing uses the property group prefixed with **management.otlp.tracing**. Key properties include `endpoint`, `headers`, and `transport`.

Illustrative dependencies with OpenTelemetry:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

`application.yml` configuration referencing only an environment variable:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: "https://otel-collector.example.net:4318/v1/traces"
      transport: http
      headers:
        Authorization: "Bearer ${OTEL_EXPORTER_TOKEN}"
~~~

In this example:
- Endpoint is the OTLP/HTTP trace endpoint; replace it with the actual environment address.
- The `Authorization` header reads the token from an environment variable at application startup.
- The token value does not appear in committed configuration files.
- If the endpoint requires a different header, use the exact name and format specified by the provider.

Spring Boot 3.5 documents **management.otlp.tracing.headers.\*** for custom HTTP headers. If using OTLP/gRPC or needing dynamic metadata/authenticators, check the exporter bridge capabilities and consider `OtlpGrpcSpanExporterBuilderCustomizer` instead of assuming HTTP header configuration applies identically across all transports.

## 5. Configuring bearer tokens with Spring Boot 4.x

In Spring Boot 4.x, OpenTelemetry OTLP tracing configuration uses the prefix **management.opentelemetry.tracing.export.otlp**.

Illustrative dependencies for Spring Boot 4.2 with OpenTelemetry + OTLP:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

Spring Boot 4.2 example:

~~~yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "https://otel-collector.example.net:4318/v1/traces"
          transport: http
          headers:
            Authorization: "Bearer ${OTEL_EXPORTER_TOKEN}"
~~~

If you want to share an endpoint/headers across traces, logs, and metrics, Spring Boot 4.x also provides the **management.opentelemetry.otlp** group. However, credentials for each signal may differ; signal-specific configuration is usually easier for applying least privilege.

Example using a credential solely for traces:

~~~yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          headers:
            Authorization: "Bearer ${OTEL_EXPORTER_TOKEN}"
~~~

Do not copy Boot 3.5 prefixes verbatim to Boot 4.x. When upgrading, check the configuration metadata and application properties for the exact minor version.

### 5.1. Quick property comparison by version

| Purpose | Spring Boot 3.5 | Spring Boot 4.x |
| --- | --- | --- |
| Traces endpoint | management.otlp.tracing.endpoint | management.opentelemetry.tracing.export.otlp.endpoint |
| Auth headers | management.otlp.tracing.headers.* | management.opentelemetry.tracing.export.otlp.headers.* |
| Transport | management.otlp.tracing.transport | management.opentelemetry.tracing.export.otlp.transport |
| SSL bundle | Verify exporter/version capabilities; may require customizer or JVM trust material | management.opentelemetry.tracing.export.otlp.ssl.bundle |
| Common OTLP headers | Do not use the same Boot 4.x prefix | management.opentelemetry.otlp.headers.* |

The properties above belong to OpenTelemetry/OTLP auto-configuration. If using Brave + Zipkin, Wavefront, another Zipkin exporter, or the OpenTelemetry Java Agent, credential configuration differs. Read the documentation for the exact exporter you run.

## 6. Supplying tokens via environment variables

Spring Boot supports placeholders in configuration. The application reads the token from an environment variable provided at runtime by a secret manager or deployment platform.

Example configuration:

~~~yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          headers:
            Authorization: "Bearer ${OTEL_EXPORTER_TOKEN}"
~~~

Do not put real values in `application.yml`, `Dockerfile`, committed `.env` files, or startup scripts that retain history. Instead:
1. Store tokens in an organization-approved secret manager.
2. Grant secret read permissions only to the specific workload.
3. Inject secrets into the process environment or mount them as files.
4. Restrict read access to process environment/configuration.
5. Verify logs and diagnostics do not print secret values.

If a required placeholder has no environment variable provided, the application may fail during configuration binding or startup. This behavior is helpful for catching missing credentials early; do not add fake tokens or empty strings as fallbacks in production.

### 6.1. Kubernetes Secret

A Deployment can obtain a token from a Secret created via a secret manager, External Secrets, or secret governance workflows:

~~~yaml
env:
  - name: OTEL_EXPORTER_TOKEN
    valueFrom:
      secretKeyRef:
        name: otlp-exporter-credentials
        key: token
~~~

The snippet above is only the Pod configuration referencing a Secret. Never commit real tokens or Secret manifests containing sensitive data to a repository. Protect Kubernetes Secrets with encryption at rest, RBAC, namespace isolation, and minimal read permissions. Only services that need to export traces should be granted this secret.

If using file-mounted secrets, set file permissions readable only by the user running the application and reference them via an appropriate config import/placeholder mechanism. Never bake private keys into image layers or build artifact directories.

## 7. Using SSL bundles for TLS and mTLS in Spring Boot 4.x

Spring Boot 4.x allows the OTLP tracing exporter to reference an SSL bundle. The bundle holds trust material to verify the Collector and, when using mTLS, the client certificate/private key.

Example PEM bundle:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        otlp-client:
          truststore:
            certificate: "file:/run/secrets/otel-ca.pem"
          keystore:
            certificate: "file:/run/secrets/client-cert.pem"
            private-key: "file:/run/secrets/client-key.pem"

management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "https://otel-collector.example.net:4318/v1/traces"
          ssl:
            bundle: otlp-client
~~~

Explanation:
- `otel-ca.pem` is the CA certificate used to verify the Collector's certificate.
- `client-cert.pem` is the client certificate.
- `client-key.pem` is the corresponding private key; it must be mounted from a secret store with restricted read permissions.
- `ssl.bundle` references the bundle named `otlp-client`.
- The endpoint uses HTTPS to protect telemetry data.

If only server-authenticated TLS is needed, you can configure only the truststore certificate. If the Collector requires mTLS, provide both the keystore certificate and private key. The Collector side must also enable client certificate verification.

### 7.1. Configuring the Collector receiver for mTLS

Example OTLP/HTTP receiver configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /run/secrets/collector-server-cert.pem
          key_file: /run/secrets/collector-server-key.pem
          client_ca_file: /run/secrets/client-ca.pem

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]

processors:
  batch:

exporters:
  debug:
    verbosity: basic
~~~

The Collector uses the server certificate/private key to serve TLS and `client_ca_file` to verify application certificates. Certificate/key files must be provisioned securely; never put private keys directly into a config repository.

In this example, the `debug` exporter only illustrates a complete pipeline. In production, replace it with an exporter configured with its own endpoint and credentials to ship data to the backend.

If the Collector runs inside the same cluster, restrict the endpoint via network policies/firewalls and allow only authorized workloads to connect. TLS/mTLS does not replace network controls or per-tenant authorization.

## 8. Authentication at Collector and backend are two separate concerns

In an architecture with an intermediate Collector, the application does not need to hold credentials to access the backend directly. You can use:
- Credential A: application → Collector.
- Credential B: Collector → backend.

Credential A only grants permission to send telemetry to the Collector. Credential B only grants the Collector permission to export data to the backend. Do not share the same token when the two hops have different permission scopes and lifecycles.

### 8.1. Collector authenticating requests sent to its receiver

OpenTelemetry Collector uses authenticator extensions to authenticate incoming HTTP/gRPC requests to a receiver. Example OIDC authenticator (requires a Collector distribution containing that extension):

~~~yaml
extensions:
  oidc:
    issuer_url: "https://identity.example.net/realms/observability"
    audience: "otel-collector"

receivers:
  otlp/auth:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
        auth:
          authenticator: oidc

service:
  extensions: [oidc]
  pipelines:
    traces:
      receivers: [otlp/auth]
      processors: [batch]
      exporters: [debug]

processors:
  batch:

exporters:
  debug:
    verbosity: basic
~~~

Clients sending to the receiver must hold a token issued by the identity provider with matching issuer/audience. The OIDC extension does not automatically accept arbitrary API key strings; if using API keys, select an authenticator extension supporting that mechanism and verify the extension exists in your Collector distribution.
In the example, the `debug` exporter helps test the receiver and pipeline; production must replace it with a backend exporter carrying its own outbound credential.

### 8.2. Collector using its own credential when exporting to the backend

The Collector also supports client authenticator extensions for exporters. Example OAuth2 client fetching tokens to send to a remote Collector/backend:

~~~yaml
extensions:
  oauth2client:
    client_id: "${env:OTLP_CLIENT_ID}"
    client_secret: "${env:OTLP_CLIENT_SECRET}"
    token_url: "https://identity.example.net/oauth/token"

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  otlp_grpc/backend:
    endpoint: "trace-backend.example.net:4317"
    auth:
      authenticator: oauth2client

service:
  extensions: [oauth2client]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_grpc/backend]
~~~

This example requires a Collector distribution with the `oauth2client` extension. Client ID/secret must be provided via a secret manager or environment injection. Do not put those values into committed YAML files.

## 9. Least privilege rules for exporter credentials

Exporter credentials should hold the minimum permissions needed to send required telemetry:

- Issue separate credentials per application or workload; do not share one token across an entire cluster.
- Separate dev, staging, and production.
- If exporting only traces, use signal-specific headers/credentials rather than a shared credential for traces, metrics, and logs.
- Restrict the tenant, project, dataset, or endpoint the token is allowed to write to.
- Do not grant trace-reading or backend-admin permissions if the exporter only needs ingest permission.
- Set expiration, a rotation schedule, and an owning person/team.
- Revoke old credentials after confirming new instances are exporting successfully.
- Audit secret creation, reads, changes, and revocations.
- Use workload identity/OIDC or mTLS if supported and operable on your platform.

Never use trace ID, span ID, service name, or module name as secrets. Those values are observability metadata and do not prove workload identity.

## 10. Rotating and revoking credentials

Credentials must have a clear lifecycle. A safe rotation procedure can include:

1. **Create new credential:** issue a new token/certificate with the same minimal required permissions.
2. **Distribute:** update the secret manager or secret references for authorized workloads.
3. **Rollout:** restart/reload instances via supported configuration mechanisms so exporters pick up the new credential.
4. **Verify:** check that exporters no longer receive 401/403 and new traces appear in the backend.
5. **Revoke:** disable the old credential after all instances have switched.
6. **Audit:** record timestamp, owner, scope, and rotation outcome.

Environment variables are typically read at process startup. Updating a Secret or environment source does not guarantee values inside running processes change automatically. Check your platform and exporter reload mechanisms; if dynamic refresh is unsupported, perform a controlled rollout.

For short-lived OAuth2 tokens, use an authenticator capable of fetching and refreshing tokens automatically rather than putting an expiring access token into a static header. For certificates, schedule replacement ahead of expiry and verify both the new trust chain and private key.

When token compromise is suspected:
- Revoke the token immediately per incident procedure.
- Issue a new credential and roll it out.
- Inspect Collector/backend access logs for the relevant timeframe.
- Review ingest permissions, tenants, and source IPs/workloads.
- Remove the secret from unauthorized storage and handle Git history/artifacts per incident response procedures.
- Do not merely delete the token from the latest file and assume history is safe.

## 11. Never let credentials appear in telemetry or logs

Exporter credentials can leak via paths outside source code:

- HTTP client wire logging recording `Authorization` headers.
- Debug logs printing full exporter configuration.
- Actuator `env`/`configprops` endpoints exposed too broadly.
- Exception messages containing URLs with user/password or tokens.
- CI logs printing environment variables.
- Crash dumps, heap dumps, or diagnostic bundles.
- Container environment inspection and process metadata.
- Manually added trace attributes, baggage, or resource attributes.

Principles:

- Do not log full request headers or exporter configurations in production.
- Do not write tokens/private keys into exceptions, span attributes, or baggage.
- Redact `Authorization`, `Cookie`, API keys, and sensitive query parameters in proxies/log pipelines.
- Restrict read permissions on heap dumps and diagnostic files.
- Do not expose Actuator `env`/`configprops` to users without administrative privileges.
- Ensure CI/CD pipelines do not echo secrets to the console.
- When debugging is needed, log endpoint host, protocol, status code, and correlation ID; never log credential values.

## 12. Testing safe exporter configuration

An integration test should verify:
1. The exporter sends requests to the expected endpoint.
2. Requests carry the configured authentication header.
3. TLS certificates are verified.
4. Wrong or expired tokens are rejected as expected.
5. New credentials work after rotation.
6. Log output contains no tokens or private keys.
7. When the Collector/backend is unavailable, the exporter reports appropriate errors without leaking credentials in exceptions.
8. Trace credentials are not accidentally sent to other signals/endpoints.

In tests, use fake tokens generated exclusively for testing and a mock Collector/HTTP server. You can assert a header exists or equals a fake fixture value, but never read or print production secrets in test reports. Never commit fixture tokens with real access permissions.

### 12.1. Checking via operational symptoms

| Symptom | Possibility | How to investigate |
| --- | --- | --- |
| HTTP 401 Unauthorized | Missing token, wrong/expired token, or incorrect scheme | Check secret reference, header name, and `Bearer` prefix |
| HTTP 403 Forbidden | Valid token but lacks ingest/tenant permission | Check scope, audience, project, and authorization policy |
| HTTP 404 Not Found | Wrong endpoint or OTLP path | Check signal-specific endpoint and `/v1/traces` |
| TLS handshake failure | Untrusted CA, expired certificate, or hostname mismatch | Check trust bundle, certificate chain, and DNS name |
| mTLS client certificate rejected | Missing client cert, mismatched key, or untrusted CA | Check keystore bundle and `client_ca_file` |
| Exporter timeout | Slow network, proxy, Collector, or backend | Check egress, DNS, collector health, and timeouts |
| Traces missing despite HTTP 2xx | Sampling, pipeline, processor, or backend ingest | Check sampling, Collector pipeline, and trace backend |
| Logs contain Authorization header | Wire logging or proxy logging too verbose | Disable header logging and enable redaction |

Never put token values into error messages or tickets. When diagnostic logs must be shared, keep only status code, sanitized endpoint, service name, and trace ID if appropriate.

## 13. Pre-production exporter security checklist

| Item | Pass criteria |
| --- | --- |
| Endpoint | Uses HTTPS or mTLS with verified hostname |
| Credential | Token/API key obtained from secret manager or runtime secret |
| Scope | Has only required trace ingest permissions |
| Isolation | Separate credentials per service and environment |
| Configuration | No tokens/private keys in source, images, or committed configs |
| Spring Boot version | Property prefixes match Boot 3.5 or Boot 4.x in use |
| Headers | Signal-specific credentials used if signals have different permissions |
| TLS | Trust CA configured; certificate verification never bypassed |
| mTLS | Client cert/private key securely mounted with a rotation schedule |
| Collector | Receiver auth and exporter auth configured separately per hop |
| Rotation | Procedures exist for issuance, rollout, verification, and revocation |
| Logging | Authorization headers and exporter secrets are redacted |
| Actuator | Sensitive endpoints open only to administrative roles/users |
| CI/CD | Secrets never echoed; secret scanning enabled on repositories and artifacts |
| Testing | Tests cover wrong/expired tokens, TLS, and log redaction |
| Audit | Owner, expiry, access permissions, and rotation history exist |

## 14. Key takeaways

**Exporter credentials authenticate permission to send telemetry; TLS/mTLS protects and verifies the connection.** These two mechanisms complement each other. Trace ID, span ID, and module identifier help link observability data but are not credentials.

With Spring Boot 3.5, OTLP tracing uses `management.otlp.tracing.*`; Spring Boot 4.x uses `management.opentelemetry.tracing.export.otlp.*` and supports referencing SSL bundles for exporters. Obtain tokens from a secret manager or runtime secret, restrict permissions by service/signal, and never write secrets into source code, logs, or telemetry.

In architectures with an OpenTelemetry Collector, manage credentials separately for the application → Collector and Collector → backend hops. Use OAuth2/workload identity or mTLS where appropriate, rotate before expiry, and verify via status/export metrics after rollout. Disciplined credential management protects trace data and reduces operational exposure of access credentials.

## References

- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): OTLP dependencies, `management.otlp.tracing.*` configuration, and exporter customizers.
- [Spring Boot 4.2 — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): common and signal-specific OTLP configuration, headers, and environment-variable mapping.
- [Spring Boot 4.2 — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `management.opentelemetry.tracing.export.otlp.headers.*` and `ssl.bundle`.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): configuring trust material, PEM/JKS, and SSL bundles.
- [OpenTelemetry — OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): endpoints, headers, protocols, and certificate environment variables.
- [OpenTelemetry Collector — Authentication and Certificates](https://opentelemetry.io/docs/collector/configuration/): authenticator extensions, receiver/exporter authentication, TLS, and mTLS.
- [OpenTelemetry Collector — Configuration Best Practices](https://opentelemetry.io/docs/security/config-best-practices/): storing secrets, encryption, authentication, permissions, and network exposure.
- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): principles for protecting telemetry pipelines and data.

> **Version boundaries:** Boot 3.5 and 4.x property examples use different prefixes; do not mix them. `ssl.bundle` configuration illustrates current Boot 4.x. OTLP/gRPC, custom exporters, Collector authenticator extensions, and token refresh mechanisms depend on implementation/distribution; verify exact dependencies and versions before deployment.
