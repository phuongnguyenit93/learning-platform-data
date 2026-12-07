# Managing Tokens, Target URLs, and Registry Credentials via Dedicated Configuration

Micrometer can export metrics to many monitoring systems. Each registry may require its own URL, token, account ID, organization, bucket, or HTTP headers. These values must be configured per deployment environment and supplied from a secret management source; do not put real tokens in source code, committed configuration files, or metric tags.

When designing configuration, separate three kinds of data:

1. **Target address:** URL, hostname, port, and path of the metrics endpoint. This is typically environment configuration, not necessarily a secret.
2. **Credentials:** API key, bearer token, username/password, client certificate, or private key. These are sensitive data and require a dedicated source.
3. **Service descriptors:** service name, environment, region, or deployment. These are observability metadata, not credentials.

This separation lets you change endpoints without re-releasing code, rotate tokens without modifying artifacts, and avoid sending credentials into telemetry.

## Registries Can Push or Be Scraped

Before configuring credentials, determine which transfer model the registry uses:

| Model | Examples | Who initiates the connection? | Typical authentication point |
|---|---|---|---|
| Pull/scrape | Prometheus scraping `/actuator/prometheus` | Prometheus calls the application | Scraper or reverse proxy authenticates with the endpoint; the app protects Actuator |
| Push | OTLP, Datadog, New Relic, InfluxDB | Application sends batches to the backend | Application provides token/header/API key to the registry |
| Push via gateway | Prometheus Pushgateway | Application pushes to Pushgateway; Prometheus scrapes gateway | Application authenticates with the gateway; Prometheus authenticates when scraping if the gateway is protected |

Not every registry has an API key field. With standard Prometheus pull, the application does not send a token to Prometheus when exporting. Prometheus actively scrapes the endpoint; if the endpoint needs protection, configure TLS/auth on the web server, Spring Security, or proxy, and configure the scraper to send the corresponding credentials.

With push registries, credentials typically reside in registry-specific properties or HTTP headers. Do not assume a token used for Datadog can also be used for OTLP or another environment.

## Managing Dependencies and Environment-Specific Configuration

Spring Boot auto-configures a registry when the corresponding dependency is on the classpath. For example, with OTLP:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

Registry versions should be managed by Spring Boot dependency management or a compatible BOM. Do not manually mix different lines of Micrometer Core, registry implementations, and Spring Boot without verifying compatibility.

Committed configuration files should only contain non-sensitive defaults or placeholders:

~~~yaml
management:
  otlp:
    metrics:
      export:
        enabled: true
        url: ${METRICS_OTLP_URL}
        step: 30s
        connect-timeout: 2s
        read-timeout: 10s
        headers:
          authorization: "Bearer ${METRICS_OTLP_TOKEN}"
~~~

`METRICS_OTLP_URL` is endpoint configuration that can vary across local, staging, and production. `METRICS_OTLP_TOKEN` is supplied from the application's runtime environment. Do not replace placeholders with real tokens before committing.

If a token is mandatory in production, let the application fail when the secret is missing rather than falling back to an unsafe default endpoint or credential. Use defaults for URLs only if that default is genuinely appropriate for local development; never set defaults for tokens.

Non-sensitive configuration can be separated by profile:

~~~yaml
# application-prod.yml
management:
  otlp:
    metrics:
      export:
        url: ${METRICS_OTLP_URL}
        headers:
          authorization: "Bearer ${METRICS_OTLP_TOKEN}"
~~~

A profile only selects configuration. It is not a secret vault: profile files can still be packaged inside artifacts or stored in repositories. Tokens must come from environment variables, mounted secrets, or a secret manager.

## Supplying Tokens via Environment Variables

For simple environments, the deployment system can inject the token into the process environment. For example, on Linux:

~~~bash
export METRICS_OTLP_URL="https://collector.example.net:4318/v1/metrics"
export METRICS_OTLP_TOKEN="<token-from-secret-store>"
java -jar app.jar
~~~

In CI/CD or an orchestrator, fetch the value from a secret store and inject it into the process at runtime. Do not write tokens directly into committed scripts, command-line arguments, build logs, or diagnostic output.

Environment variables separate secrets from source code, but they are not a vault. Anyone with permission to read process environments, container configurations, or crash dumps can access the value. Restrict host/container access and prefer mounted secrets or a secret manager when supported by the environment.

For map header properties, the least error-prone approach is to keep the header key in YAML and use a placeholder for the value:

~~~yaml
management:
  otlp:
    metrics:
      export:
        headers:
          authorization: "Bearer ${METRICS_OTLP_TOKEN}"
~~~

Do not arbitrarily use environment variable names containing header names as new keys; check the binding rules of your Spring Boot version if you want to bind maps directly from the environment.

## Supplying Tokens via Mounted Secrets and Config Trees

In containers or Kubernetes, secrets can be mounted as read-only files. Spring Boot supports config trees to map filenames to property keys.

Example mount structure:

~~~text
/run/secrets/
  metrics.otlp.authorization
~~~

The `metrics.otlp.authorization` file contains only the token, without the `Bearer` prefix:

~~~text
<token-from-secret-store>
~~~

Import the config tree and reference the secret in configuration:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"

management:
  otlp:
    metrics:
      export:
        url: ${METRICS_OTLP_URL}
        headers:
          authorization: "Bearer ${metrics.otlp.authorization}"
~~~

The filename becomes the `metrics.otlp.authorization` property. The placeholder adds the `Bearer` prefix when building the HTTP header. If the secret is mandatory, consider removing `optional:` so the application fails to start when the mount is missing. Set file and mount permissions so only the user running the application can read it.

Filenames in the config tree must match the property keys referenced by the application. Verify the actual mount and import configuration in the deployment environment; do not assume a secret is mounted just because a manifest declares it.

## Configuring OTLP URLs and Headers

With the Micrometer OTLP registry, Spring Boot binds configuration under the `management.otlp.metrics.export` prefix. The HTTP metrics URL typically includes the `/v1/metrics` path:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: https://otel-collector.internal:4318/v1/metrics
        headers:
          authorization: "Bearer ${METRICS_OTLP_TOKEN}"
        step: 30s
        connect-timeout: 2s
        read-timeout: 10s
~~~

Items to verify:

- The URL points to the right Collector or backend, with the right scheme, hostname, port, and path.
- OTLP/HTTP typically uses port 4318 and metrics path `/v1/metrics`.
- OTLP/gRPC typically uses port 4317; you cannot simply change the HTTP client's port and treat it as gRPC.
- The header carrying the token must follow the scheme required by the backend, such as `Bearer` or a custom API key header.
- `step` controls the publish interval; it is not a timeout duration.
- Connect and read timeouts should match network conditions and batch sizes.

Do not embed tokens in URLs such as `https://user:password@host/path?token=...`. URLs frequently appear in logs, exceptions, proxy access logs, and configuration dashboards. Use headers or the registry's official authentication mechanism.

Spring Boot also supports `management.otlp.metrics.export.headers.*` properties for custom headers. When using this configuration, keep header names static and place secrets only in externally injected values.

## TLS, Private CAs, and Mutual TLS

A token does not replace transport encryption. When sending telemetry over the network, use HTTPS or the corresponding protocol's TLS. Verify the endpoint's certificate chain and hostname; do not disable certificate checks as a temporary workaround for trust errors.

If the Collector uses an internal CA, configure appropriate trust material for the HTTP client. Spring Boot provides SSL bundles and registry properties such as `management.otlp.metrics.export.ssl.bundle` in supported versions. You can declare bundles for a truststore or client certificate as required by the endpoint.

Mutual TLS uses a client certificate and private key to authenticate the application to the server. The private key must be supplied from a secret store or a mounted file with restricted permissions. Do not commit keystores, PEM private keys, or keystore passwords.

If the backend requires both TLS client authentication and a bearer token, both mechanisms can coexist: TLS authenticates the connection at the transport layer, while the token authorizes ingest permissions at the application layer. Configure according to the backend policy.

## Each Registry Has Its Own Prefix and Credentials

Spring Boot provides property prefixes per registry. Examples:

| Registry | Endpoint/target | Commonly configured credentials or metadata |
|---|---|---|
| OTLP | `management.otlp.metrics.export.url` | `headers.*`, SSL bundle |
| Datadog | `management.datadog.metrics.export.uri` | `api-key`; `application-key` if metadata API is needed |
| New Relic | Default endpoint or `management.newrelic.metrics.export.uri` | `api-key` and `account-id` |
| InfluxDB | `management.influx.metrics.export.uri` | `token`, `org`, and `bucket` |
| Prometheus scrape | `/actuator/prometheus` endpoint | Auth/TLS protecting the endpoint and matching scraper/proxy config |

Datadog configuration example:

~~~yaml
management:
  datadog:
    metrics:
      export:
        enabled: true
        uri: https://api.datadoghq.eu
        api-key: ${DATADOG_API_KEY}
        step: 30s
~~~

Choose the site URI matching your Datadog account. The API key must be injected from a secret store. Do not include an application key in configuration if the export feature in use does not require it.

New Relic configuration example:

~~~yaml
management:
  newrelic:
    metrics:
      export:
        enabled: true
        api-key: ${NEW_RELIC_API_KEY}
        account-id: ${NEW_RELIC_ACCOUNT_ID}
        step: 30s
~~~

InfluxDB v2 configuration example:

~~~yaml
management:
  influx:
    metrics:
      export:
        uri: https://influx.example.net:8086
        org: ${INFLUX_ORG}
        bucket: ${INFLUX_BUCKET}
        token: ${INFLUX_TOKEN}
~~~

Property names and availability depend on the Spring Boot version and registry implementation. Cross-check the configuration metadata of the exact version in use before deploying; do not copy prefixes from a different version without verifying.

## Prometheus Pull and Securing the Actuator Endpoint

Prometheus typically scrapes the application. The application exposes the endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

The `/actuator/prometheus` endpoint is not where the application sends ingest tokens. Prometheus connects to this endpoint. If authentication is required, protect the endpoint using Spring Security, a reverse proxy, or a service mesh; then configure the Prometheus scrape client to use the corresponding TLS and credentials.

Do not expose all of Actuator just so Prometheus can scrape metrics. Expose only necessary endpoints, restrict network access, and prevent health/configuration endpoints from revealing internal details.

If using Pushgateway, the application connects to the gateway according to push registry configuration. In that case, protect the application -> Pushgateway path; Prometheus still scrapes Pushgateway under its own configuration. Do not confuse these two authentication legs.

With Spring Boot Prometheus Pushgateway integration, push configuration and credentials sit under a dedicated branch:

~~~yaml
management:
  prometheus:
    metrics:
      export:
        pushgateway:
          enabled: true
          address: pushgateway.internal:9091
          scheme: https
          username: ${PUSHGATEWAY_USERNAME}
          password: ${PUSHGATEWAY_PASSWORD}
          push-rate: 30s
~~~

If the gateway uses a bearer token instead of Basic authentication, use the `token` property supported by your Spring Boot version and do not configure unnecessary authentication mechanisms at the same time. The port, scheme, and credentials must match the gateway configuration. Prometheus scraping the gateway is a separate connection; if the gateway protects its scrape endpoint, configure authentication on the Prometheus side separately.

Example when the gateway requires a token:

~~~yaml
management:
  prometheus:
    metrics:
      export:
        pushgateway:
          enabled: true
          address: pushgateway.internal:9091
          scheme: https
          token: ${PUSHGATEWAY_TOKEN}
~~~

Choose either username/password or token configuration according to the mechanism enabled on the gateway; do not populate both at once just to try them.

## Do Not Leak Credentials into Metrics or Logs

Tokens and credentials are not service metadata. Do not put them into:

- Meter names, tags, common tags, or distribution tags.
- Observation low-cardinality/high-cardinality key-values.
- Resource attributes such as `service.name` or `deployment.environment`.
- Exception messages, log statements, tracing baggage, or span attributes.
- URL query strings, request paths, or metric filenames.

Incorrect example:

~~~java
registry.counter(
        "metrics.export",
        "api_key", apiKey,
        "endpoint", endpoint
).increment();
~~~

Correct example: the metric only records export status using a bounded set, while the endpoint is configured separately:

~~~java
registry.counter(
        "metrics.export.failures",
        "backend", "otlp",
        "reason", "unauthorized"
).increment();
~~~

Do not log raw `Authorization` headers or configuration objects containing tokens. When diagnosing issues, log only the backend, allowed hostname, HTTP status, error type, and a sanitized correlation ID. Review logging and Actuator redaction policies; do not assume every version or custom endpoint automatically masks every sensitive property.

## Least Privilege, Environment Separation, and Rotation

Ingest tokens should have the minimum required permissions: only writing metrics to the specific project, tenant, or organization. Do not use account administrator tokens if the backend offers ingest-only tokens. Separate tokens across local, staging, and production; separate tokens between services or workload groups when supported by backend policy.

A rotation workflow should include these steps:

1. Create a new token with the same least-privilege permissions.
2. Update the secret store or mounted secret for the workload.
3. Restart or reload configuration according to the application's capabilities.
4. Confirm successful export via logs/metrics and data appearing in the backend.
5. Revoke the old token after all instances have switched to the new token.
6. Verify no remaining workloads are using the old token.

Many registries read configuration at startup and do not automatically reload tokens when a secret file changes. If the application does not support safe refresh, roll out new instances to load the new credentials. Do not revoke the old token before confirming the rollout is complete, unless the token was compromised and requires emergency revocation.

Configure expiration and pre-expiration alerts if the backend supports them. Record the owner, purpose, environment, permissions, and rotation date of each credential in your secret management system; do not record token values in operational documentation.

## Testing Configuration Without Real Tokens

You can test property binding using dummy values in tests:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: http://localhost:4318/v1/metrics
        headers:
          authorization: "Bearer test-token"
~~~

Context tests can confirm the registry receives the expected URL and header without connecting to a real backend. For integration tests, use a mock HTTP server or a local Collector to inspect the sent requests, status codes, and headers. Do not print full headers in test reports; only assert the header exists or compare in memory.

Checks to include:

- The URL has the right scheme, host, port, and path.
- Credentials bind from the expected property source.
- Missing mandatory tokens cause the application to fail according to the chosen policy.
- Headers are sent with the exact name and scheme.
- TLS verifies certificates and hostnames.
- HTTP 401/403 responses are recognized as authentication/authorization errors.
- HTTP 404 or protocol errors are distinguished from token errors.
- Credentials do not appear in logs, diagnostic endpoints, or metric tags.
- Rotation genuinely switches workloads to the new token.

Do not use production tokens in unit tests, screenshots, pastebins, or issue trackers. Test secret sources using mock fixtures; test production connectivity through controlled operational procedures.

## Diagnosing Export Errors

| Symptom | Common cause | How to check |
|---|---|---|
| HTTP 401 | Missing, wrong, or expired token, or wrong header scheme | Check property source, header name, and token status in secret manager |
| HTTP 403 | Valid token lacking ingest permission or wrong tenant/project | Check scope, account, organization, and project |
| Connection refused | Wrong host/port, Collector not running, or network policy blocking | Check DNS, port, route, and receiver status |
| HTTP 404 | Wrong path or endpoint does not support the signal type | Check path, e.g., OTLP metrics `/v1/metrics` |
| TLS handshake failure | Untrusted CA, expired certificate, hostname mismatch, or wrong client certificate | Check truststore, SSL bundle, expiry, and certificate SAN |
| Still exporting to localhost | URL not overridden or profile not activated | Check active profiles and effective property sources |
| Only some instances export | Secret mount or environment differs across replicas | Compare non-sensitive config metadata and rollout status |
| Old token continues to be used | Registry does not reload config after secret changes | Roll out instances or use a supported refresh mechanism |
| Backend rejects large batches | Payload/batch exceeds limits or times out | Check batch size, step, and backend response |
| Logs contain credentials | Overly verbose request/configuration logging or missing redaction | Stop sensitive logging, handle exposed logs, and rotate tokens |

Do not log tokens to prove configuration bound properly. Only confirm the secret is present, its length if policy allows, the property source, or authentication status; avoid printing token prefixes/suffixes as they can still leak information.

## Operational Checklist

- [ ] Identified whether the registry uses pull, push, or push via gateway.
- [ ] Target URL is configured per environment with the correct protocol/path.
- [ ] Tokens or credentials come from a secret manager, environment, or mounted secret.
- [ ] Committed configuration files contain only placeholders, with no real secrets.
- [ ] Each registry uses its own property prefix and dedicated credentials.
- [ ] Credentials have least-privilege ingest permissions and are separated by environment.
- [ ] Endpoints use TLS; certificate chain and hostname are verified.
- [ ] Secret files have restricted read permissions and are not packaged into images.
- [ ] No credentials placed in URLs, metric tags, resource attributes, traces, or logs.
- [ ] Actuator exposes only needed endpoints and is properly secured.
- [ ] Rotation, expiration, and revocation procedures exist for tokens.
- [ ] Tested HTTP 401/403, wrong endpoint, TLS, and network failures.
- [ ] Verified actual configuration across all replicas without printing secrets.

Managing tokens, URLs, and credentials through dedicated configuration allows Micrometer to export metrics to the right backend without embedding secrets in code or telemetry. Keep endpoints in environment configuration, supply credentials from secret sources, separate permissions per registry, and verify TLS. During rotation, verify every instance has loaded the new token before revoking the old one; when export errors occur, diagnose using endpoints, status codes, and sanitized configuration state rather than writing tokens to logs.

## References

- [Spring Boot Metrics and Supported Registries](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [Micrometer OTLP Registry](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html)
