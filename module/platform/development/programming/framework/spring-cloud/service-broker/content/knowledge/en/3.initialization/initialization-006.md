# Configuring application.yml and Separating Configuration by Environment

A service broker built with Spring Cloud requires multiple configuration groups to start and operate: application name, HTTP port, state-store database connection, provisioner endpoint, timeouts, retry policies, logging, health checks, and authentication details. Spring Boot allows you to centralize these values in `application.yml` while overriding them per deployment environment.

For the `SPRING_CLOUD_SERVICE_BROKER` module, configuration must support a broker implementing the Open Service Broker API (OSB API): the platform calls broker endpoints to fetch the catalog and to provision, update, bind, unbind, and deprovision resources. Because these operations can run asynchronously and must be retry-safe, the broker needs durable state persistence, connectivity to resource-provisioning systems, and credential protection. Configuration must therefore make it clear what is shared, what differs per environment, and what constitutes a secret supplied by the deployment system.

## 1. The Role of application.yml

Spring Boot automatically loads configuration from sources such as `application.properties`, `application.yml`, environment variables, JVM arguments, and command-line arguments. YAML works well when configuration has nested structures, such as `spring.datasource`, `management`, and broker-specific business configuration groups.

A typical project structure looks like:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml
```

`application.yml` holds shared settings and values that must be supplied by the environment. Profile-suffixed files such as `application-local.yml` or `application-prod.yml` contain only the overrides for their respective profiles. Spring Boot merges configuration sources; values from higher-priority sources override lower-priority ones.

For example, `server.port` can be defined in `application.yml` with a default value, and then overridden by the deployment environment via `SERVER_PORT`. Similarly, `broker.provisioner.base-url` can be configured differently for developer machines, test environments, and production.

## 2. Categorizing Service Broker Configuration

Before writing YAML, categorize values by purpose and sensitivity.

| Group | Examples | How to Manage |
|---|---|---|
| Application identity | `spring.application.name` | Usually shared across environments. |
| HTTP server | `server.port`, graceful shutdown | Can use defaults and be overridden at deployment time. |
| State-store connection | JDBC URL, pool size, timeouts | URL and pool limits vary by environment; credentials come from secrets. |
| Provisioner | Base URL, connect timeout, read timeout | Endpoint varies by environment; timeouts are explicitly bounded. |
| Operation lifecycle | Retries, timeouts, polling intervals | Use bounded values so async operations do not run forever. |
| Observability | Log levels, health endpoints, metrics | Production exposes only necessary endpoints and protects access. |
| Security | DB password, provider credentials, signing keys | Supplied via secret manager, environment variables, or mounted secrets. |

Not every value belongs in YAML. Catalog service and plan names are broker business data. Depending on your Spring Cloud Open Service Broker version and integration approach, the catalog may be built via Java APIs or beans. Do not invent arbitrary YAML keys assuming the library will automatically understand them; only use properties actually supported by the library version in use. Application-specific operational parameters can be placed under a team-defined prefix such as `broker.*` and bound to a `@ConfigurationProperties` class.

## 3. Shared application.yml File

The following example illustrates a broker using PostgreSQL to store instance, binding, and operation state while calling an internal provisioner. The `broker.*` prefix is application-defined configuration; `spring.*`, `server.*`, and `management.*` are Spring Boot configuration groups.

```yaml
spring:
  application:
    name: spring-cloud-service-broker

  datasource:
    url: ${BROKER_DB_URL}
    username: ${BROKER_DB_USERNAME}
    password: ${BROKER_DB_PASSWORD}
    hikari:
      maximum-pool-size: ${BROKER_DB_POOL_SIZE:10}
      connection-timeout: 30000

server:
  port: ${SERVER_PORT:8080}
  shutdown: graceful

spring.lifecycle:
  timeout-per-shutdown-phase: 30s

broker:
  provisioner:
    base-url: ${PROVISIONER_BASE_URL}
    connect-timeout: 2s
    read-timeout: 30s
  operations:
    max-attempts: 3
    retry-delay: 5s
    timeout: 15m

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true

logging:
  level:
    root: INFO
    org.springframework: INFO
```

Key points to note:

- `spring.application.name` identifies the application in logs, tracing, and Spring ecosystem integrations.
- `spring.datasource.*` is only needed if the broker uses JDBC to store state or business data. If you use a different data store, configure its corresponding client instead of leaving unused datasource settings.
- `server.port` lets the deployment platform control the HTTP port via an environment variable. In real deployments, the broker should sit behind a TLS-terminating ingress or load balancer.
- `spring.lifecycle.timeout-per-shutdown-phase` gives components time to close connections and finish shutdown phases. This value should align with container termination grace periods and deployment procedures.
- `broker.provisioner.*` and `broker.operations.*` are application-specific configuration. Timeout and retry values must be finite so workers do not hold resources indefinitely.
- `management.endpoints.web.exposure.include` exposes only `health` and `info` over the web. Never expose sensitive endpoints such as `env`, `configprops`, or `beans` to public networks.

Placeholders like `${ENV_VAR}` require the corresponding environment variable to exist. Placeholders like `${ENV_VAR:default-value}` supply a default when the variable is unset. Only provide defaults for non-sensitive values or intentional local development settings; never place production passwords or default access keys in shared files.

## 4. Separating Configuration by Spring Profile

Spring Profiles let you choose environment-specific configuration sets without changing source code. For example:

- `local`: runs on a developer machine, connecting to a local database and a mock provisioner.
- `dev`: integrates with shared development services.
- `staging`: mirrors production for pre-release verification.
- `prod`: uses real-environment endpoints, resources, and secrets.

An `application-local.yml` file can provide convenient defaults for development:

```yaml
spring:
  datasource:
    url: ${BROKER_DB_URL:jdbc:postgresql://localhost:5432/service_broker}
    username: ${BROKER_DB_USERNAME:broker_local}
    password: ${BROKER_DB_PASSWORD:local-only-password}

broker:
  provisioner:
    base-url: ${PROVISIONER_BASE_URL:http://localhost:8081}
  operations:
    max-attempts: 2
    retry-delay: 2s
```

Defaults in this file are strictly for local environments with test data. Never reuse sample passwords or mock endpoints in environments holding real data.

`application-prod.yml` overrides only the values that need tuning for production:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 30

server:
  shutdown: graceful

broker:
  operations:
    max-attempts: 5
    retry-delay: 10s
    timeout: 30m

logging:
  level:
    root: INFO
```

Production provisioner endpoints and database details continue to come from environment variables or a secret store. When a profile file omits a property, Spring Boot uses the value loaded from the shared configuration or another property source.

Selecting a profile at startup:

```bash
# Linux/macOS
SPRING_PROFILES_ACTIVE=local ./mvnw spring-boot:run

# Windows PowerShell
$env:SPRING_PROFILES_ACTIVE = "local"
./mvnw spring-boot:run
```

In containers, you can set `SPRING_PROFILES_ACTIVE=prod` via deployment configuration. Avoid hard-coding `spring.profiles.active: prod` inside `application.yml`, as that makes the artifact harder to reuse across environments and risks accidentally booting the wrong profile.

## 5. Binding Custom Broker Configuration with @ConfigurationProperties

Custom properties should be grouped into a strongly typed class rather than read piecemeal with `@Value`. `@ConfigurationProperties` supports relaxed binding, nested structures, `Duration` conversion, and validation.

Example with Spring Boot 3 and Jakarta Validation:

```java
package com.example.broker.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.net.URI;
import java.time.Duration;

@Validated
@ConfigurationProperties(prefix = "broker")
public record BrokerProperties(
        @Valid @NotNull Provisioner provisioner,
        @Valid @NotNull Operations operations
) {
    public record Provisioner(
            @NotNull URI baseUrl,
            @NotNull Duration connectTimeout,
            @NotNull Duration readTimeout
    ) {}

    public record Operations(
            @Min(1) int maxAttempts,
            @NotNull Duration retryDelay,
            @NotNull Duration timeout
    ) {}
}
```

Register the configuration class with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(BrokerProperties.class)` on a configuration class:

```java
package com.example.broker;

import com.example.broker.config.BrokerProperties;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class ServiceBrokerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ServiceBrokerApplication.class, args);
    }
}
```

With the YAML above, Spring Boot binds `broker.provisioner.base-url` to `Provisioner.baseUrl`, `broker.operations.max-attempts` to `Operations.maxAttempts`, and strings like `2s`, `30s`, `15m` to `Duration`. If the URL is malformed, a required property is missing, or `maxAttempts` is less than 1, the application fails fast at startup. Failing fast catches misconfiguration before the broker receives requests from the platform.

If your project uses Spring Boot 2, check your library version and use the matching validation namespace (`javax.validation` instead of `jakarta.validation` where applicable). Do not copy Boot 3 imports verbatim into a Boot 2 project.

## 6. Environment Variables and Name Mapping Rules

Spring Boot supports relaxed binding between kebab-case property names and uppercase environment variable names. A common rule of thumb is replacing dots with underscores, stripping hyphens, and converting to uppercase:

| Property | Environment Variable |
|---|---|
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |
| `server.port` | `SERVER_PORT` |
| `spring.datasource.url` | `SPRING_DATASOURCE_URL` |
| `broker.provisioner.base-url` | `BROKER_PROVISIONER_BASEURL` |
| `broker.operations.max-attempts` | `BROKER_OPERATIONS_MAXATTEMPTS` |

For properties containing hyphens, Spring Boot's relaxed binding strips hyphens when generating environment variable names. Thus, `base-url` maps to `BASEURL`, not `BASE_URL`. For organization-named variables such as `PROVISIONER_BASE_URL`, reference them directly via `${PROVISIONER_BASE_URL}` in YAML to bind into `broker.provisioner.base-url`.

Example configuration when running a container:

```bash
SPRING_PROFILES_ACTIVE=prod
SERVER_PORT=8080
BROKER_DB_URL=jdbc:postgresql://postgres.internal:5432/service_broker
BROKER_DB_USERNAME=service_broker
PROVISIONER_BASE_URL=https://provisioner.internal
```

Never pass password values directly in shell commands stored in terminal history or pipeline logs. Supply `BROKER_DB_PASSWORD` from the deployment platform's secret store.

## 7. Managing Secrets and Sensitive Configuration

A broker may require database passwords, resource-provider API credentials, tokens, or encryption keys. Never commit these values to Git, hard-code them in `application.yml`, bake them into container images, or write them to logs.

Common ways to supply secrets:

1. **Platform secret manager:** pipelines or workloads retrieve secrets from a secret management system and inject them into processes/containers with least privilege.
2. **Environment variables:** supported on many deployment platforms; restrict access to process configuration and avoid dumping the entire environment to logs.
3. **Mounted secret/config tree:** the platform mounts each value as a file, and the application imports that directory using `spring.config.import`.

Example importing a configtree secret directory:

```yaml
spring:
  config:
    import: optional:configtree:/run/secrets/
```

If `/run/secrets/` contains a file named `spring.datasource.password`, its contents are loaded as the value of that property. The `optional:` prefix allows the application to start if the directory does not exist; only use it when that environment genuinely does not require the secret. Production must verify that required secrets are present and valid before accepting traffic.

In Kubernetes, ConfigMaps suit non-sensitive settings such as endpoints or timeout limits; Secrets suit credentials. Restrict RBAC, mount permissions, and read permissions, and enable secret data protection according to cluster policy. In Cloud Foundry or similar platforms, supply configuration variables and secrets through platform-supported environment or service binding mechanisms. Delivery mechanisms differ, yet the application should still read configuration via Spring Environment or `@ConfigurationProperties`.

A `.env` file is not automatically loaded by Spring Boot just because it sits next to `pom.xml` or `application.yml`. If you use `.env`, a local runner or integration library must explicitly load it. Do not confuse Docker Compose, shell, or IDE behavior with Spring Boot's default behavior.

## 8. Precedence Order and Avoiding Configuration Overrides

Spring Boot merges configuration from multiple property sources. In operations, sources like YAML files, profile files, environment variables, system properties, and command-line arguments can define the same key. Higher-priority sources determine the final value.

For example, if `application.yml` declares:

```yaml
server:
  port: 8080
```

but the container starts with `SERVER_PORT=9090`, the server will listen on port 9090. This mechanism makes it easy to reuse a single artifact across environments, but it can also cause surprises if a pipeline accidentally retains stale environment variables.

When troubleshooting misconfiguration, inspect in this order:

1. Confirm which profile is actually active.
2. Check the base configuration file and loaded profile files.
3. Inspect the process's environment variables and system properties.
4. Check command-line arguments or platform-injected configuration.
5. Verify data types, placeholders, secret mounts, and file read permissions.

Do not expose Actuator's `env` or `configprops` endpoints publicly just for debugging. If you need to inspect bound configuration, use a test environment with restricted access and masked sensitive values. For startup errors, favor validation messages that name the property and configuration source without printing secret values.

## 9. Aligning Configuration with the OSB API Lifecycle

Broker configuration directly affects the reliability of OSB API operations:

- **Provision:** connection and provider processing timeouts must align with resource creation behavior. If work takes a long time, the broker records the operation durably and returns an async response per contract rather than raising HTTP timeouts indefinitely.
- **Update:** retry limits and timeouts should allow workers to recover from transient provider errors while avoiding repeated application of non-idempotent configuration.
- **Bind/unbind:** provider credential configuration and security policies must suffice to create or revoke access per binding. Never reuse one shared secret as credentials for all applications.
- **Deprovision:** workers must have permission to reclaim resources; timeouts and retries must handle cases where the provider deleted the resource but the response was lost.
- **Last operation:** the state store must be durable so polling endpoints can read status after process restarts or when requests hit a different broker replica.

Values like `max-attempts`, `retry-delay`, and `timeout` in the examples are illustrative parameters. Tune them based on provider SLAs, rate limits, actual provisioning durations, and worker design. Retrying too aggressively can overload the provider; timeouts that are too short can falsely mark a still-running operation as failed.

Never store operation state solely in static variables or in-memory on a single application instance if the broker runs multiple replicas. When the platform sends a polling request to another replica, that replica must still read the exact same state from the shared store.

## 10. Pre-Traffic Configuration Checks

A broker should validate configuration right at startup:

- Required properties such as database and provisioner URLs exist and are well-formed.
- Timeouts are positive and bounded; retry counts are at least 1.
- The production profile is selected properly; the local profile is not accidentally active.
- Required secrets are supplied and readable by the process.
- Database connectivity and critical dependencies can be verified via startup validation or readiness probes.
- Health endpoints expose only necessary status and do not leak credentials or sensitive topology.
- Production log levels do not enable `DEBUG`/`TRACE` for requests containing tokens or connection details.

For example, if `BROKER_DB_URL` is not provided, the `${BROKER_DB_URL}` placeholder fails to resolve and the application fails on startup. This is the right outcome for a mandatory dependency: a broker must not accept provision requests when it cannot persist lifecycle state durably.

In your CI pipeline, verify at minimum that the application starts with test configuration, required properties bind cleanly, and the intended profile is selected. Never embed production secrets in image build steps; secrets belong only at runtime with least privilege.

## 11. Deployment Examples on Kubernetes and Cloud Foundry

### Kubernetes

A Kubernetes deployment typically separates non-sensitive configuration from secrets:

- A ConfigMap holds `SPRING_PROFILES_ACTIVE=prod`, `PROVISIONER_BASE_URL`, pool sizes, and timeouts.
- A Secret or secret manager supplies `BROKER_DB_USERNAME`, `BROKER_DB_PASSWORD`, and provider credentials.
- The Deployment injects values into containers via `env`, `envFrom`, or secret file mounts.
- Readiness/liveness probes call appropriate health endpoints; the Service routes traffic only to ready pods.

Illustrative container configuration snippet (ConfigMap/Secret names are examples):

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
  - name: PROVISIONER_BASE_URL
    valueFrom:
      configMapKeyRef:
        name: service-broker-config
        key: provisioner-base-url
  - name: BROKER_DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: service-broker-secrets
        key: database-password
```

### Cloud Foundry

With Cloud Foundry, the broker application can receive its profile and configuration variables from a manifest or the platform's environment mechanism. Credentials should be provided through your organization's service credential or secret management mechanism. Distinguish two flows: the configuration of the broker application itself when running on Cloud Foundry, and the OSB API requests the broker receives from the platform to provision services for other applications.

In both environments, the broker artifact can remain identical across stages. Each environment supplies its own profile, endpoints, and secrets at deployment time; thus promoting from dev to staging to production requires no source code edits or rebuilds just to change URLs.

## 12. Common Configuration Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| App fails to start due to placeholder | Missing environment variable or secret mount | Check variable names, profile, and secret read permissions. |
| Broker calls the wrong provisioner | Wrong profile or environment variable overriding the URL | Verify the active profile and final winning property source. |
| DB connection fails | Wrong JDBC URL, DNS, credentials, or network policy | Check URL, secret, DNS, and network access permissions. |
| Worker retries continuously | Retry delay too short or persistent provider outage | Cap retries, add backoff and timeouts; improve operation observability. |
| Polling returns inconsistent state | State stored only in one replica's memory | Use a durable, shared state store. |
| Secrets appear in logs | Logging full Environment, requests, or exceptions | Mask sensitive data and narrow log scope. |
| Local profile runs in production | Profile hard-coded or mis-injected by pipeline | Set profile at runtime and verify during deployment. |

## 13. Configuration Checklist for a New Environment

1. Select the profile and confirm it contains no configuration from another environment.
2. Provide database and provisioner endpoints via runtime configuration.
3. Supply usernames, passwords, tokens, and keys via a secret store.
4. Set pool sizes, timeouts, retries, and worker limits according to expected load.
5. Enable necessary health/readiness endpoints and restrict access.
6. Run a test startup, checking validation and dependency connectivity.
7. Confirm the broker persists operations durably and polling works across multiple replicas.
8. Verify logs contain no secrets and the production profile is selected correctly.

When configuration is layered this way, `application.yml` defines the shared application baseline, Spring Profiles capture environment differences, and the secret store supplies sensitive values at runtime. The service broker can then be deployed consistently on developer workstations, Cloud Foundry, or Kubernetes while connecting to the right database and provisioner, managing operations durably, and protecting credentials throughout the entire OSB API lifecycle.
