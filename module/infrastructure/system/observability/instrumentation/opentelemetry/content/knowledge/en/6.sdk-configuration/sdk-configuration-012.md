# Separating Configuration by Environment and Protecting Credentials

## Learning Objectives

After this lesson, learners can:

- Explain why OpenTelemetry configuration should be separated from source code and vary by deployment environment.
- Categorize resource, exporter, sampling, propagation, processor, and security settings.
- Select appropriate environment variables and configuration sources for Java/Spring Boot applications.
- Organize endpoints, TLS, authentication, and credentials following least-privilege principles.
- Use ConfigMaps, Secrets, or a secret manager to supply configuration in containerized environments.
- Verify effective configuration, troubleshoot export errors, and rotate credentials safely.

## 1. Why Separate Configuration by Environment?

A Java/Spring Boot application typically runs across multiple environments such as local, development, staging, and production. Business logic stays the same, while telemetry destinations, sampling policies, deployment identities, and security requirements differ.

For example, during local development, an application might send telemetry to a Collector running in Docker Compose. In staging, it sends to a staging Collector. In production, it may send to an internal Collector gateway over TLS using platform-issued credentials.

If endpoints, tokens, or environment names are hard-coded in source code, changing environments requires editing and rebuilding the application. That creates mix-ups, leaks credentials into repositories, and makes deployments hard to reproduce.

Separating configuration lets you:

- Run the same application artifact across multiple environments.
- Change endpoints, protocols, and sampling policies without modifying business code.
- Manage credentials independently from source code.
- Enforce environment-specific access controls and retention policies.
- Audit and reproduce configurations during deployments or incident response.

In module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, configuration must enable Java/Spring Boot applications to emit traces, metrics, and logs with unified context, then route telemetry through a Collector for cross-service diagnostics.

## 2. Categorizing OpenTelemetry Configuration

Before picking configuration sources, classify the values to manage. Not every value shares the same lifecycle or sensitivity level.

| Category | Examples | Purpose |
|---|---|---|
| Service identity | service.name, service.version, service.instance.id | Identify the telemetry emitter |
| Environment and infrastructure | deployment.environment.name, host, container, Kubernetes | Distinguish where the app runs |
| Exporter | OTLP endpoint, protocol, timeout, compression | Choose destination and transport |
| Sampling | Sampler, sampling ratio | Control trace retention volume |
| Processor and reader | Batch size, queue size, metric export interval | Shape data flow before sending |
| Propagation | Trace Context, Baggage | Pass context across services |
| Security | TLS certificates, client certificates, tokens, headers | Authenticate and protect transport |

Values can be grouped into three governance tiers:

- **Standard configuration:** internal endpoints, protocols, environment names, export intervals, and sampling ratios. These must be controlled, though they are not authentication secrets.
- **Sensitive credentials:** bearer tokens, API keys, passwords, private keys, and credentials. Supply them only to processes that need them via a secret store or equivalent mechanism.
- **Runtime metadata:** instance ID, pod name, host name, or region. The deployment platform or resource detectors typically supply these.

Do not lump everything into a single config file. Categorization lets you apply suitable read permissions, update workflows, and lifecycles to each group.

## 3. Configuration Sources in Java/Spring Boot Applications

OpenTelemetry Java supports configuration via environment variables and Java system properties. The Java agent and SDK autoconfigure usually read standard `OTEL_*` properties. An application creating the SDK in code may need to read configuration itself or use the autoconfigure module; do not assume environment variables automatically affect every SDK initialization method.

Common sources:

1. **Environment variables:** fit passing configuration from Docker, Kubernetes, CI/CD, or runtime platforms.
2. **Java system properties:** passed at JVM launch via `-D...` flags; avoid putting secrets on the command line because process listings can be inspected.
3. **Application configuration:** Spring `application.yaml` or profiles can hold app- and integration-specific properties. Exact property names, binding support, and precedence depend on the starter or auto-configuration used.
4. **Code configuration:** useful for custom SDK builds, while keeping environment-varying values in external config sources.
5. **Secret management platforms:** secret managers, workload identity, or mounted secret volumes deliver credentials and certificates at runtime.

With OpenTelemetry Java autoconfigure, system properties typically take precedence over environment variables when setting the same property. However, Spring configuration, the Java agent, starters, and custom SDK code may have distinct binding or precedence rules. Check documentation for your exact version and avoid declaring the same value in multiple places.

A sound practice is choosing one authoritative source per configuration group. For instance, deployment provides service name and endpoint; the secret manager provides secrets; the SDK reads and applies those values.

## 4. Common OpenTelemetry Environment Variables

The variables below belong to the common OpenTelemetry Java configuration set. Actual support depends on SDK, Java agent, exporter, and integration versions.

| Variable | Meaning | Non-Sensitive Example |
|---|---|---|
| OTEL_SERVICE_NAME | Logical service name | order-service |
| OTEL_RESOURCE_ATTRIBUTES | Additional resource attributes | service.version=2.3.1,deployment.environment.name=staging |
| OTEL_EXPORTER_OTLP_ENDPOINT | Shared OTLP endpoint | http://otel-collector:4317 |
| OTEL_EXPORTER_OTLP_PROTOCOL | OTLP protocol | grpc or http/protobuf |
| OTEL_TRACES_SAMPLER | Trace sampling policy | parentbased_traceidratio |
| OTEL_TRACES_SAMPLER_ARG | Sampler argument | 0.10 |
| OTEL_PROPAGATORS | List of propagators | tracecontext,baggage |
| OTEL_EXPORTER_OTLP_TIMEOUT | Export timeout | 10000 (milliseconds) |
| OTEL_EXPORTER_OTLP_COMPRESSION | Payload compression if supported by exporter | gzip |
| OTEL_METRIC_EXPORT_INTERVAL | Metric export interval | 60000 (milliseconds) |

Per-signal endpoints can be set via `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, and `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`. Verify how shared and per-signal endpoints apply according to your SDK's OTLP rules.

OTLP commonly uses port 4317 for gRPC and 4318 for HTTP. Ports are common deployment conventions; the actual endpoint must match the Collector's enabled receiver. With OTLP/HTTP, signal paths may be appended to a base endpoint or configured directly per exporter rules.

Example configuring an app using the Java agent:

~~~bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,service.version=2.3.1,deployment.environment.name=staging"
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
export OTEL_PROPAGATORS=tracecontext,baggage

java -javaagent:/otel/opentelemetry-javaagent.jar -jar order-service.jar
~~~

This example uses an internal test endpoint. Production requires TLS and proper authentication. Never copy local endpoints or sampling policies into production without evaluating traffic, security, and cost.

## 5. Separating Local, Staging, and Production Configurations

Each environment can have different endpoints and policies, while the service's logical identity should stay consistent. For example, `service.name` stays `order-service` across all three environments; `deployment.environment.name` indicates `development`, `staging`, or `production`.

| Property | Local | Staging | Production |
|---|---|---|---|
| service.name | order-service | order-service | order-service |
| deployment.environment.name | development | staging | production |
| OTLP endpoint | Local Collector | Staging Collector | Internal Collector gateway |
| Sampling | Can capture all traces under light load | Ratio suited for testing | Tuned to ops goals and budget |
| Transport | Can be plain on local machine | TLS per infrastructure | Mandatory TLS across protected networks |
| Credential | Optional or test credential | Staging-specific credential | Least-privilege production credential |
| Retention | Short | Per testing needs | Per operational and compliance policy |

Avoid embedding the environment name into `service.name`, such as `order-service-prod` and `order-service-staging`, when the only goal is distinguishing environments. That fragments service identity and complicates aggregate queries.

A deployment layout can store non-sensitive per-environment config in files or ConfigMaps while delivering credentials and private keys via a separate secret store. Source code needs no knowledge of real tokens or every environment's endpoint.

## 6. Spring Boot and Java Agent Configuration

### 6.1. Using the Java Agent

The Java agent loads before application startup and auto-instruments supported frameworks. `OTEL_*` variables are usually the direct way to configure the agent.

Example:

~~~bash
OTEL_SERVICE_NAME=order-service \
OTEL_RESOURCE_ATTRIBUTES="service.version=2.3.1,deployment.environment.name=production" \
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.internal:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:/otel/opentelemetry-javaagent.jar -jar order-service.jar
~~~

This illustrates the launch command; certificates and credentials must come from the environment's security mechanism. Never put bearer tokens or private keys directly in shell commands because command lines can appear in process listings, deployment logs, or command history.

### 6.2. Using Spring Boot Integration

If the application uses the OpenTelemetry Spring Boot starter or another integration, distinguish:

- Standard OpenTelemetry `OTEL_*` variables supported by the integration.
- Starter-specific properties that may use a distinct prefix and binding rules.
- Spring profiles that switch application properties without automatically forwarding every property to the SDK.

For example, an app may receive endpoint and service name via environment variables while `application-staging.yaml` holds only non-sensitive business properties. Verify via documentation and output telemetry that the integration actually reads those values.

Do not configure the SDK simultaneously with a starter, Java agent, and manual code without clearly defining ownership. Choose one primary mechanism to create the SDK; other components should only add compatible instrumentation.

### 6.3. Configuring the SDK Programmatically

If the application creates the SDK with Java builders, it can read values from Spring `Environment` or a custom configuration class and pass them into builders. This gives tight control, while requiring the team to manage:

- Configuration sources and precedence order.
- Validation of endpoints, protocols, and sampling values.
- Creation of exporters and processors.
- Supplying and rotating credentials and certificates.
- Closing providers when the application context stops.

Avoid writing a partial custom parser for `OTEL_*` variables when OpenTelemetry autoconfigure already meets your needs. If configuring manually, document which properties are supported and test configuration across every environment.

## 7. Protecting Credentials

Credentials used to ship telemetry may grant access to a backend or a specific tenant. If a token leaks, attackers could inject fake data, inflate ingestion costs, read data, or disrupt investigations.

Fundamental principles:

1. **Never commit secrets:** keep tokens, passwords, API keys, and private keys out of source code, committed YAML files, Docker images, and doc examples.
2. **Use a secret manager:** inject credentials at deployment or runtime using the platform's secret manager.
3. **Least privilege:** application credentials should only allow sending telemetry to the required endpoint; never use backend admin credentials.
4. **Separate by environment:** development, staging, and production must use distinct credentials.
5. **Rotate credentials:** maintain a workflow to issue new credentials, roll applications onto them, verify traffic, and revoke old credentials.
6. **Scope access:** restrict permissions to only the tenant, endpoint, or signals the service needs.
7. **Check for leaks:** never write auth headers or secret values into logs, traces, metrics, or error messages.

Not every environment can avoid environment variables completely. When using environment variables to pass secrets into a process, lock down machine/container access and avoid printing full environments in logs or diagnostic endpoints. Where supported, workload identity or read-only mounted secret files reduce long-lived credentials in configuration.

Kubernetes Secrets distribute sensitive data, yet Secret data is base64-encoded in manifests and not automatically encrypted at rest on every cluster. Enable etcd encryption per platform policy, restrict RBAC, keep secrets out of Git, and use proper secret management tooling.

## 8. Supplying Credentials to the OTLP Exporter

Exporters may need authentication headers or certificates to connect to a Collector/backend. Configuration depends on the protocol and exporter.

### 8.1. Authentication Headers

OTLP exporters can support headers via settings like `OTEL_EXPORTER_OTLP_HEADERS`. A value may look like `Authorization=Bearer [TOKEN]`; `[TOKEN]` must be replaced at runtime from a secret store, never committed as a real value in repositories or deployment docs.

When using environment variables, let the platform fetch the value from a secret manager and populate `OTEL_EXPORTER_OTLP_HEADERS`. Never print this variable in startup logs or attach headers as span attributes.

Some backends require tenant headers or custom headers. That is vendor-dependent; configure them only when required and verify exact header names, formats, and permission scopes.

### 8.2. TLS and Server Certificates

TLS encrypts traffic in transit and lets the client verify the server's identity. For HTTPS or secure OTLP/gRPC endpoints, the client must trust the server certificate via a configured trust store or CA.

OpenTelemetry Java OTLP configuration variables can include:

- `OTEL_EXPORTER_OTLP_CERTIFICATE`: path to the CA or certificate used to verify the server, as supported by the exporter.
- `OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE`: client certificate for mutual TLS.
- `OTEL_EXPORTER_OTLP_CLIENT_KEY`: private key paired with the client certificate.

Never paste raw private keys into plain-text config variables or commit them to repositories. Mount certificate files from a secret store with minimal read permissions, restrict the container user, and protect copies on nodes.

Never disable certificate verification in production as a shortcut for TLS errors. Check hostname, CA chain, certificate expiration, system clock, and trust store configuration instead.

### 8.3. Kubernetes Example Referencing ConfigMap and Secret

The manifest below shows separating standard configuration from authentication headers. The Secret is only referenced; the credential content never appears in the manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  labels:
    app: order-service
spec:
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: app
          image: example/order-service:2.3.1
          env:
            - name: OTEL_SERVICE_NAME
              value: order-service
            - name: OTEL_RESOURCE_ATTRIBUTES
              value: service.version=2.3.1,deployment.environment.name=production
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: https://otel-gateway.internal:4317
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: grpc
            - name: OTEL_EXPORTER_OTLP_HEADERS
              valueFrom:
                secretKeyRef:
                  name: otel-exporter-auth
                  key: otlp-headers
~~~

The `otel-exporter-auth` Secret must be provisioned and governed through cluster security workflows. The `otlp-headers` value contains headers in the format expected by the exporter; never expose it in manifests or logs. In mTLS environments, mount certificates and private keys from a read-only Secret volume and point the exporter to the file paths.

## 9. Securing the Telemetry Path Through the Collector

In multi-service architectures, applications commonly send telemetry to a Collector agent or internal gateway. The Collector receives, processes, and exports data to backends. This is an ideal point to centralize security and governance policies.

Illustrative flow:

~~~text
Spring Boot service
  | OTLP + TLS + send-only credential
  v
OpenTelemetry Collector gateway
  | authenticate sender
  | filter sensitive data
  | rate-limit and route
  | OTLP + TLS + backend credential
  v
Observability backend
~~~

Design principles:

- Expose Collector receivers only on required networks or interfaces.
- Enable TLS and authentication when telemetry crosses network boundaries or protected tenants.
- Use separate credentials for applications sending to the Collector and for the Collector sending to backends.
- Limit permissions and scope of each credential.
- Allow applications access only to the needed Collector endpoint; never grant backend admin permissions.
- Use processors to filter or strip sensitive attributes before exporting.
- Monitor authentication failures, export errors, and rejected telemetry volume.

Running a Collector inside an internal network does not automatically make data safe. Protect receivers, exporters, config files, secrets, and host access on the Collector machine as well.

## 10. Minimizing Sensitive Data

Telemetry often flows across services and gets stored centrally. Data put into spans, logs, or metrics can be replicated across backends and retained per retention policies.

Do not collect these values without explicit approval:

- Passwords, access tokens, refresh tokens, API keys, and session cookies.
- Private keys, database credentials, and workload secrets.
- Payment card numbers, payment auth data, or unnecessary personal info.
- Request/response bodies that may contain sensitive data.
- Query strings or URLs containing tokens and personal identifiers.

Prefer normalized routes like `/orders/{orderId}` instead of raw URLs holding dynamic identifiers. For correlation needs, use pseudonyms or scoped, time-bounded attributes per data policy. Never put secrets into Baggage because Baggage propagates across multiple services.

Filter data as close to the source as possible. Add Collector filtering as defense in depth, rather than relying solely on the backend to redact fields after ingestion.

## 11. Sampling and Load-Based Configuration

Sampling directly affects the volume of traces sent and stored. Local environments can sample all traces for debugging; production typically needs policies tuned to traffic, investigation goals, and cost.

Example:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

This sets a 10% sampling ratio for trace-ID-based decisions where applicable; the parent-based sampler also obeys the parent span's decision. Coordinate values with cross-service sampling policy so services within the same trace do not make conflicting decisions.

Key points:

- Low ratios can miss traces of rare incidents.
- Sampling 100% under high traffic can inflate costs and load.
- Tail sampling at the Collector needs all spans of a trace and enough resources to buffer pending traces.
- Aggregate metrics still need monitoring to track overall traffic trends.
- Never infer overall system error rates directly from sampled trace counts without adjusting for the sampling policy.

Sampling should be an environment- or workload-level setting changeable via deployment without altering business logic.

## 12. Rotating Credentials and Updating Configuration

Credentials must be replaced before expiration or immediately upon suspected exposure. A safe rotation workflow can include:

1. Create a new credential with the same or narrower permission scope.
2. Store the new credential in the secret manager or platform vault.
3. Update the secret reference or mounted file for the application/Collector.
4. Restart or reload components according to what the integration supports.
5. Verify exporters send successfully and the backend receives telemetry.
6. Revoke the old credential once all instances have transitioned.
7. Monitor authentication errors and confirm no workload still uses the old credential.

Not every exporter or integration reloads secrets automatically when files or environment variables change. Environment variables of a running process typically do not update when a Secret is edited. Confirm the platform's reload or rollout restart mechanism.

When rotating TLS certificates, allow an overlap period between old and new CAs/certificates if infrastructure supports it. Update clients and servers in compatible order to prevent export outages.

## 13. Verifying Effective Configuration

A syntactically valid config file does not prove the application exports telemetry successfully. Verify end-to-end from the Java process to the Collector and backend.

Verification workflow:

1. **Confirm config source:** identify whether the app uses the Java agent, starter, or manual SDK.
2. **Verify identity:** check `service.name`, `service.version`, and `deployment.environment.name`.
3. **Verify endpoint:** hostname, port, protocol, and OTLP path must match the receiver.
4. **Verify TLS:** check CA, hostname, certificate expiration, and mTLS config if used.
5. **Verify auth:** confirm credentials are supplied properly and do not appear in logs.
6. **Generate test telemetry:** send a request to create a span, emit a metric, and write a log per app config.
7. **Inspect Collector:** check whether receivers ingest data, processors drop anything unexpectedly, and exporters report errors.
8. **Inspect backend:** confirm traces, metrics, and logs appear with expected resource attributes.
9. **Verify shutdown:** confirm buffered batch data flushes within the allowed shutdown window.

Never print all environment variables or system properties for diagnostics if they could contain secrets. Check variable names, presence/absence, and non-sensitive values; mask or strip auth headers and secret paths from logs.

## 14. Diagnosing Common Configuration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No telemetry at Collector | SDK not initialized, exporter disabled, or wrong endpoint | Verify initialization mechanism, exporter, and endpoint |
| Connection errors or timeouts | Wrong hostname/port, DNS, firewall, or Collector unavailable | Check network, receiver, and protocol |
| TLS handshake error | Untrusted CA, wrong hostname, or expired cert | Check trust chain, SAN, expiration, and system clock |
| HTTP 401/403 or auth error | Missing, expired, or under-scoped token | Check secret reference and send permissions |
| Traces work but metrics/logs missing | Providers or exporters for those signals not enabled | Check per-signal exporter configuration |
| Resource shows wrong environment | Config overridden or detector returned another value | Check sources and precedence order |
| Fewer traces than expected | Sampler drops traces or parent context not propagated | Check sampler and propagation |
| Data lost on app stop | Batch not flushed, short timeout, or forced kill | Check graceful shutdown and timeouts |
| Secrets appear in logs | Config or headers logged at startup | Remove sensitive logging and rotate exposed credentials |

When investigating, change one configuration group at a time. Changing endpoint, protocol, TLS, and credentials all at once makes root-cause identification hard.

## 15. Pre-Production Deployment Checklist

- [ ] `service.name` is consistent across environments; environment is expressed via `deployment.environment.name`.
- [ ] OTLP endpoint and protocol match the Collector receiver.
- [ ] Exporters enable only the signals the application actually needs to send.
- [ ] TLS and authentication are enabled per network and tenant requirements.
- [ ] Production credentials come from a secret manager or platform secret, never repositories or images.
- [ ] Credentials follow least privilege and are separate from staging/development.
- [ ] Private keys and certificates are stored, mounted, and permissioned properly.
- [ ] Sampling matches traffic and investigation goals.
- [ ] No tokens, cookies, passwords, or unnecessary personal data appear in telemetry.
- [ ] Collector enforces filtering, resource limits, retries, and export error monitoring.
- [ ] Credential rotation and revocation procedures are established.
- [ ] Telemetry is verified post-deployment and during graceful shutdown.

## 16. Configuration Operations Principles

Treat OpenTelemetry configuration as part of the application's runtime configuration. Keep service identity and resource attributes consistent; tailor endpoints, protocols, sampling, and batching per environment; deliver credentials via secret management; and enforce TLS and least privilege when sending telemetry over networks.

For Java/Spring Boot, establish clearly whether the application uses the Java agent, a starter, or a manual SDK to prevent multiple sources from initializing or overriding settings. Check documentation for your exact version, as property binding and secret reloading depend on the integration.

Finally, verify live data from the application through the Collector to the backend. A configuration is operationally sound when telemetry carries the right identity, travels securely, excludes unintended secrets, remains queryable, and has clear credential rotation workflows.

## Conclusion

OpenTelemetry configuration must be separated from source code so the same Java/Spring Boot application can run safely across environments. `OTEL_*` variables, Java system properties, Spring integrations, and SDK configuration offer different setup paths; understand the precedence rules of your integration. Endpoints, protocols, resources, sampling, and processors are runtime settings; tokens, private keys, and credentials must come from a secret manager or platform security mechanism. TLS, least privilege, data filtering, credential rotation, and end-to-end pipeline verification protect telemetry from the application through the Collector to the backend.
