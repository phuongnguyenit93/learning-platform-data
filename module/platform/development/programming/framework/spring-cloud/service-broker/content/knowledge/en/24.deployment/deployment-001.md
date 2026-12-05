# Packaging the Broker and Managing Environment Configuration

A service broker based on the Open Service Broker API (OSB API) is a long-running application that receives requests from the platform, persists operation state, and calls resource providers to create or manage resources. Therefore, broker deployment must ensure three things: reproducible artifacts, environment-appropriate configuration, and durable business state when the application restarts or runs multiple replicas.

A single build should produce the same artifact that can be promoted through development, staging, and production. Each environment supplies its own endpoints, databases, provider credentials, resource limits, and operational policies through externalized configuration. Do not package secrets or environment-dependent configuration into the JAR or container image.

This lesson walks from an executable JAR to an OCI container image, and then to deployment on Kubernetes or Cloud Foundry. The Spring Cloud Open Service Broker examples use Spring Boot and assume the application already has the appropriate service implementation, catalog, database, and provider adapters.

## 1. Deployment Architecture of a Service Broker

In production, a broker typically consists of multiple components:

| Component | Responsibility | Deployment Requirements |
|---|---|---|
| Broker API | Receives catalog, provision, update, bind, unbind, deprovision, and polling requests | HTTPS, stable route, and scaling capability |
| Broker database | Stores service instances, bindings, provider resource IDs, and tenant mappings | Durability, backups, migrations, and connection pooling |
| Operation store/queue | Tracks synchronous or asynchronous operations | Durability, controlled retries, and deduplication |
| Provider API | Database, storage, Kubernetes, or SaaS | Network egress, credentials, and appropriate timeouts |
| Secret manager | Stores provider credentials and binding secrets | Access control, rotation, and auditing |
| Telemetry | Logs, metrics, traces, and health endpoints | Must not expose credentials or sensitive data |

```mermaid
flowchart TD
    PLATFORM[Cloud Foundry / Kubernetes platform]
    INGRESS[HTTPS ingress / route]
    BROKER[Spring Boot service broker]
    DB[(Broker database)]
    QUEUE[(Operation queue / outbox)]
    SECRET[Secret manager]
    PROVIDER[Resource provider APIs]
    OBS[Logs / metrics / traces]

    PLATFORM --> INGRESS --> BROKER
    BROKER <--> DB
    BROKER <--> QUEUE
    BROKER --> SECRET
    BROKER --> PROVIDER
    BROKER --> OBS
```

The Broker API can run multiple replicas, but all replicas must share the same database and operation store. Never store unique state in memory or in a container's ephemeral filesystem. If a pod is replaced, retry requests and other workers must still be able to find existing service instances and operations.

## 2. Choosing an Application Packaging Format

There are two common artifact formats:

| Packaging Format | Description | When Appropriate |
|---|---|---|
| Executable JAR | Spring Boot packages the application and its dependencies into a single JAR run with Java | Cloud Foundry buildpack, VM, or an environment with an existing Java runtime |
| OCI container image | The JAR and runtime are packaged into an image that can run on container platforms | Kubernetes, container platforms, or Cloud Foundry with image support |

With Spring Boot, the JAR can be run directly:

```bash
./mvnw clean package
java -jar target/service-broker.jar
```

The filename in the example should match the project's actual `finalName` or artifact version. Do not include production configuration files or secrets in the JAR. The JAR should be identical across environments; the runtime provides the corresponding configuration.

### 2.1. Choosing the Java Runtime and Dependencies

Choose a Java runtime compatible with the versions of Spring Boot and Spring Cloud Open Service Broker in use. If the application uses Spring Cloud Open Service Broker 4.4.1, check the project's BOM/dependency management and the Spring Boot/Java compatibility matrix before upgrading the runtime.

Typical dependencies include:

```groovy
dependencies {
    implementation "org.springframework.cloud:spring-cloud-starter-open-service-broker"
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    implementation "org.springframework.boot:spring-boot-starter-validation"

    // Choose the right web stack for the application:
    implementation "org.springframework.boot:spring-boot-starter-webflux"
    // Or use spring-boot-starter-web if the application runs Spring MVC.
}
```

Dependency versions should be managed by the corresponding Spring Boot/Spring Cloud BOM rather than declared individually per library. Do not include both MVC and WebFlux at the same time unless explicitly intended; choose the web stack that the application has been tested with.

### 2.2. Packaging an Executable JAR

With Maven, the Spring Boot Maven Plugin creates an executable archive:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

Build the artifact:

```bash
./mvnw clean verify
```

Before releasing, verify:

- The JAR has the proper `Main-Class` and Spring Boot launcher.
- Runtime dependencies include the required web server, database driver, and provider clients.
- Local configuration, private keys, or `.env` files are not packaged.
- The artifact version is tied to a commit/build number for traceability.
- Unit/integration tests and dependency checks pass in CI.

## 3. Packaging as an OCI Container Image

A container image should contain the runtime and the application artifact, not secrets or runtime data. You can use Spring Boot buildpacks or a multi-stage Dockerfile.

### 3.1. Building an Image with Spring Boot Buildpacks

The Spring Boot Maven Plugin supports creating images via Cloud Native Buildpacks:

```bash
./mvnw spring-boot:build-image \
  -Dspring-boot.build-image.imageName=registry.example.com/platform/service-broker:1.0.0
```

The buildpack selects a base image and packages the application using a standard workflow. In CI, configure a builder/run image aligned with your runtime policy, scan the image, and push the resulting image to an internal registry.

### 3.2. Multi-stage Dockerfile

If the organization needs control over the build/runtime image, a multi-stage Dockerfile can be used:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY .mvn .mvn
COPY mvnw pom.xml ./
RUN chmod +x mvnw && ./mvnw -B dependency:go-offline

COPY src src
RUN ./mvnw -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app

RUN groupadd --system --gid 10001 broker \
    && useradd --system --uid 10001 --gid broker broker

COPY --from=build --chown=10001:10001 \
    /workspace/target/service-broker.jar /app/app.jar

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75.0", "-jar", "/app/app.jar"]
```

Adjust the JAR name, Maven/Java versions, and build command for your project. If the build requires a private Maven repository, pass credentials through a secret mount or your CI secret mechanism; never put tokens in `ARG`, `ENV`, or image layers.

A multi-stage build excludes Maven and source code from the runtime image. Run the process as a non-root user, restrict filesystem write permissions, and expose only the necessary ports.

### 3.3. Image Tags and the Software Supply Chain

Do not use the `latest` tag as a production deployment identifier. An image should be given an immutable tag, for example:

```text
registry.example.com/platform/service-broker:1.4.2
registry.example.com/platform/service-broker:git-a81f2c9
```

After building:

1. Record the commit SHA, version, builder/runtime base image, and dependency lock/BOM.
2. Generate an SBOM and scan dependencies/base images for vulnerabilities.
3. Sign the image or verify provenance according to organizational policy.
4. Push the image to a secured registry.
5. Deploy by digest or immutable tag so that all replicas run the exact same artifact.

Do not rebuild the same version separately for each environment. If a rebuild pulls a different base image or dependency, the actual artifacts will no longer be identical.

## 4. Principles of Environment-Specific Configuration Management

Externalized configuration is configuration supplied at application runtime rather than hardcoded in source code or the artifact. Each environment can change endpoints, databases, provider accounts, timeouts, concurrency, and security policies without rebuilding the JAR/image.

Configuration categories:

| Category | Examples | How to Manage |
|---|---|---|
| Application defaults | Default port, application name, default timeouts | `application.yml` |
| Environment settings | Provider endpoint, database URL, public broker URL | Profile or ConfigMap/platform environment |
| Secret | Password, API token, private key | Secret manager, Kubernetes Secret, or platform binding |
| Operational tuning | Worker concurrency, connection pool, retry limits | Externalized properties with validation |
| Feature/capability | Provider adapter, catalog features, async support | Controlled configuration tested before deployment |

Do not put secrets into `application-prod.yml`, manifests, Dockerfiles, or Git. A profile only selects a configuration group; a profile is not a secret store.

## 5. Structure of application.yml and Spring Profiles

A default configuration can hold non-sensitive values:

```yaml
spring:
  application:
    name: service-broker
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  port: ${PORT:8080}
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true

broker:
  public-base-url: ${BROKER_PUBLIC_BASE_URL:http://localhost:8080}
  operations:
    connect-timeout: 2s
    response-timeout: 10s
    max-concurrency: 8
```

If `prometheus` is enabled in the endpoint exposure list, add the corresponding Micrometer Prometheus registry to dependencies. Expose this endpoint only on an internal monitoring network.

`PORT` is typically provided by platforms like Cloud Foundry. On Kubernetes, you can use the default port or set `SERVER_PORT`. `BROKER_PUBLIC_BASE_URL` must be a URL reachable by the platform over HTTPS in the deployment environment; do not leave a localhost value in production.

### 5.1. Environment-Specific Profiles

Example `application-staging.yml`:

```yaml
broker:
  public-base-url: https://broker-staging.example.com
  provider:
    endpoint: https://api.staging.provider.example.com
  operations:
    max-concurrency: 4
```

Example `application-prod.yml`:

```yaml
broker:
  public-base-url: https://broker.example.com
  provider:
    endpoint: https://api.provider.example.com
  operations:
    max-concurrency: 16
```

Activate a profile:

```bash
SPRING_PROFILES_ACTIVE=staging java -jar app.jar
```

In Kubernetes or Cloud Foundry, set `SPRING_PROFILES_ACTIVE` via the deployment environment. Do not create profiles containing passwords or tokens. Those values must come from a separate secret source.

### 5.2. Property Precedence Order

Spring Boot supports multiple configuration sources. Among common sources, command-line arguments and environment variables can override file-based configuration; profile-specific configuration is applied on top of default configuration. Consult the property source precedence order for your exact Spring Boot version when multiple sources define the same key.

For example, `broker.operations.max-concurrency` in the environment variable `BROKER_OPERATIONS_MAX_CONCURRENCY` can override the value in YAML. Standardize on one authoritative configuration source per environment to avoid difficulty determining the actual runtime value.

## 6. Defining Typed Configuration and Validation

Avoid reading properties with `@Value` scattered across services. Group business configuration into `@ConfigurationProperties`, using explicit types and validation to fail fast when values are missing or invalid.

```java
@ConfigurationProperties(prefix = "broker")
@Validated
public record BrokerProperties(
        @NotNull URI publicBaseUrl,
        @Valid @NotNull Provider provider,
        @Valid @NotNull Operations operations) {

    public record Provider(
            @NotNull URI endpoint,
            @NotNull Duration connectTimeout,
            @NotNull Duration responseTimeout) {
    }

    public record Operations(
            @Min(1) @Max(64) int maxConcurrency,
            @NotNull Duration operationTimeout) {
    }
}
```

Register properties using either approach:

```java
@Configuration
@EnableConfigurationProperties(BrokerProperties.class)
public class BrokerConfiguration {
}
```

Or enable `@ConfigurationPropertiesScan` on the application class. You do not need both for the same class.

Corresponding YAML example:

```yaml
broker:
  public-base-url: https://broker.example.com
  provider:
    endpoint: https://api.provider.example.com
    connect-timeout: 2s
    response-timeout: 10s
  operations:
    max-concurrency: 16
    operation-timeout: 15m
```

Validation should check:

- URLs have an appropriate scheme and hostname; production must not use HTTP for public endpoints.
- Timeouts and retry counts are within operational bounds.
- Worker concurrency and connection pools do not exceed provider/database capacity.
- The public base URL matches the platform-registered route.
- The provider type has a matching adapter.
- Enabled catalog features have supporting service implementations.

Do not log the entire `BrokerProperties` if it could contain secrets or internal endpoints.

## 7. Managing Secrets and Sensitive Configuration

Secrets include platform-to-broker credentials, broker-to-provider API keys, database passwords, binding credentials, TLS private keys, and encryption keys. Do not store them in Git, source code, Docker images, or logs.

Common secret sources:

| Platform | Mechanism |
|---|---|
| Kubernetes | Secret volume, `secretKeyRef`, external secrets operator, or secret manager CSI driver |
| Cloud Foundry | Service binding, CredHub, or credential injection mechanism configured by the foundation |
| VM/container runtime | Secret manager or mounted file with restricted access permissions |
| CI/CD | Pipeline secret store, granted only to the jobs that need it |

### 7.1. Reading Secrets from Environment Variables

Example application property referencing an environment variable:

```yaml
broker:
  provider:
    api-token: ${BROKER_PROVIDER_API_TOKEN}
```

The runtime must supply `BROKER_PROVIDER_API_TOKEN`. Do not place the token value in YAML. If a required property has no value, the application should fail fast rather than silently running with an empty credential.

### 7.2. Reading Secrets from Mounted Files with configtree

Spring Boot supports config tree imports, which is well-suited for secrets mounted as files:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
```

Example files in the mount directory:

```text
/run/secrets/
  broker.provider.api-token
  spring.datasource.password
```

The filename maps to the property key; the file content is the value. You can configure `BROKER_PROVIDER_API_TOKEN` or use configtree import depending on the platform. Choose one clear approach and test it on the actual runtime.

### 7.3. Rotation and Revocation

Secrets have their own lifecycle:

1. Provision credentials with least privilege.
2. Store them in a secret manager and inject them into the broker at startup or refresh them via a configured mechanism.
3. Monitor expiration and alert before credentials expire.
4. Rotate using a process that allows old and new credentials to coexist during a transition period if the provider supports it.
5. Verify that the broker is using the new credentials.
6. Revoke the old credentials and record an audit trail.

Do not assume every property refreshes automatically when a secret file or environment variable changes. If the application has no explicit refresh mechanism, perform a controlled restart/rollout to pick up the new secret.

## 8. Database Configuration and Durable State

The broker stores service instances, bindings, provider resource IDs, idempotency keys, and operation state. This data must reside in a database or durable store, not in the container's writable layer.

Example datasource configuration via environment variables:

```yaml
spring:
  datasource:
    url: ${BROKER_DB_URL}
    username: ${BROKER_DB_USERNAME}
    password: ${BROKER_DB_PASSWORD}
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3000
```

Points to account for:

- Total connection pool size must fit the replica count: `replicas × pool size` must not exceed the database limit.
- Connection timeout should be shorter than the relevant request/operation deadline.
- Use TLS and verify database certificates when the environment supports it.
- Run schema migrations through a controlled pipeline; do not let every replica run risky migrations concurrently.
- Back up and test restores regularly.
- Do not delete operations/tombstones needed for retries and deprovisioning.
- Use transactions and optimistic locking to protect concurrent requests.

If using Flyway or Liquibase, manage migrations as a separate release step. Migrations should be compatible with the older application version during a rolling deployment; prefer expand-and-contract schema changes.

## 9. Deploying on Kubernetes

Kubernetes runs the broker as a Deployment, exposing an internal Service and an HTTPS Ingress/Gateway. ConfigMaps hold non-sensitive configuration; Secrets or external secret integrations hold credentials.

### 9.1. Sample Deployment

Abbreviated example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
  namespace: platform-services
spec:
  replicas: 2
  selector:
    matchLabels:
      app: service-broker
  template:
    metadata:
      labels:
        app: service-broker
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 60
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
      containers:
        - name: broker
          image: registry.example.com/platform/service-broker:1.4.2
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: SPRING_CONFIG_IMPORT
              value: "optional:configtree:/run/secrets/"
          envFrom:
            - configMapRef:
                name: service-broker-config
          volumeMounts:
            - name: broker-secrets
              mountPath: /run/secrets
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 20
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: broker-secrets
          secret:
            secretName: service-broker-runtime
```

This manifest assumes the image can run with a read-only root filesystem, Actuator health endpoints are enabled, and the secret volume has been provisioned by the cluster's security workflow. If the application needs to write temporary files, mount a dedicated `emptyDir` with appropriate permissions; do not make the root filesystem writable just to accommodate a temporary directory.

If the broker needs to call the Kubernetes API to manage resources, `automountServiceAccountToken: false` must be changed according to the workload identity design. Create a ServiceAccount and Role/RoleBinding scoped to the required namespace/resources; do not grant `cluster-admin` by default.

### 9.2. ConfigMap and Secret

ConfigMaps hold non-sensitive values such as the public base URL, provider endpoint, worker concurrency, or feature flags. Secrets hold credentials and private material. Secret read permissions must be restricted by namespace and service account; enable encryption at rest for the cluster datastore if required by policy.

Do not commit manifests containing Base64-encoded secret values. Base64 is not encryption. Use an external secret manager or a secure Secret creation process in the pipeline.

### 9.3. Readiness, Liveness, and Startup Probes

The three probes serve different purposes:

| Probe | Question | Behavior on Failure |
|---|---|---|
| Startup | Has the application finished starting up? | Kubernetes keeps waiting within the configured threshold; liveness/readiness do not run yet |
| Liveness | Is the process still alive and able to recover? | Kubernetes restarts the container |
| Readiness | Can this instance accept OSB requests? | Kubernetes removes the pod from Service endpoints |

Do not include every provider API in the liveness probe. A transient provider disconnect does not mean the broker process is dead; if liveness depends on the provider, a provider outage can cause all pods to restart continuously.

Readiness can check essential dependencies such as the broker database if requests cannot be processed when the database is down. Make an explicit policy decision: whether the broker should still serve the catalog while a provider is temporarily unavailable, and whether new provision requests should be accepted during a provider outage.

Spring Boot Actuator can expose liveness/readiness health groups when probe support is enabled. Expose only the necessary health endpoints over an internal network or protected ingress; do not expose all of Actuator publicly.

### 9.4. Service and Ingress

Internal Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: service-broker
  namespace: platform-services
spec:
  selector:
    app: service-broker
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Ingress/Gateway terminates TLS or forwards TLS to the broker depending on the network architecture. The platform must be able to reach a stable URL, such as `https://broker.example.com`. The `broker.public-base-url` setting must match the URL registered with the platform, especially if the broker returns callback URLs or operation endpoints in responses.

## 10. Deploying on Cloud Foundry

Cloud Foundry can run the broker as a buildpack application or a container image. With the Java buildpack, the platform provides a suitable runtime and injects environment variables such as `PORT`.

### 10.1. Sample Manifest

```yaml
applications:
  - name: service-broker
    path: target/service-broker.jar
    instances: 2
    memory: 1G
    disk_quota: 1G
    buildpacks:
      - java_buildpack_offline
    health-check-type: http
    health-check-http-endpoint: /actuator/health/readiness
    env:
      SPRING_PROFILES_ACTIVE: cloud-foundry
      BROKER_PUBLIC_BASE_URL: https://service-broker.apps.example.com
    services:
      - broker-database
```

Buildpack names, routes, service bindings, and health checks must be adjusted for your foundation. Do not put the broker username/password or provider tokens into a manifest committed to Git.

Deploy:

```bash
cf push -f manifest.yml
cf app service-broker
cf logs service-broker --recent
```

If you change environment variables with `cf set-env`, restart or restage the application depending on the type of change and the buildpack/runtime in use so the process loads the new values. Do not assume environment changes automatically take effect in a running process.

Cloud Foundry provides service bindings through environment variables, typically including `VCAP_SERVICES`. The application needs a mechanism to read the corresponding binding (such as Spring Cloud Connectors or a custom adapter/configuration) to map `broker-database` credentials to the datasource; merely declaring the service name in the manifest does not automatically guarantee the datasource is configured.

### 10.2. Registering the Broker with Cloud Foundry

Once the app has an HTTPS route and a working `/v2/catalog` endpoint, an Admin registers the broker with Cloud Controller:

```bash
cf create-service-broker orders-broker <broker-username> <broker-password> https://service-broker.apps.example.com
```

The username/password in this command are the credentials Cloud Controller uses to call the broker. They must match the broker's authentication configuration and be managed as secrets. Avoid leaving commands filled with real credentials in shell history, tickets, or pipeline logs.

Verify the broker and catalog:

```bash
cf service-brokers
cf service-access
cf marketplace
```

If the broker is registered but the catalog fails to load, inspect the route, TLS trust, authentication, API version, and broker logs. If the catalog is valid but plans do not appear, check service plan access and plan status in Cloud Foundry.

## 11. Configuration Differences Across Environments

Do not rely solely on profile names. Maintain a configuration matrix with clear owners and sources:

| Setting | Development | Staging | Production |
|---|---|---|---|
| Public broker URL | localhost/dev route | staging HTTPS route | production HTTPS route |
| Provider endpoint | sandbox/mock | provider staging | provider production |
| Database | local/test database | staging database | HA/managed database |
| Provider credential | test credential | staging secret | production secret manager |
| Worker concurrency | low | near production | sized to provider quota and load |
| Operation timeout | short for testing | per SLA | per SLA and provider behavior |
| Log level | controlled DEBUG | INFO | INFO/WARN, no secret logging |
| Actuator | local access | internal | internal/secured |
| Catalog | test offerings | staging offerings | approved offerings |

Principles:

- Do not point staging at production providers/databases unless there is a justified reason and approved access.
- Use stable catalog/service plan IDs across environments if platform integrations expect the same offerings.
- Do not leave development flags or mock providers enabled in production.
- Configure quotas, rate limits, and worker concurrency according to provider capacity.
- Use the same image digest across environments when promoting a release.
- Record the config version so you know which configuration set a deployment is running.

## 12. Managing Configuration Changes and Rollouts

Spring Boot typically reads externalized configuration when the application context initializes. Changes to environment variables, ConfigMaps, or Secrets do not guarantee that running beans will update automatically. There are three common approaches:

1. **Restart/rollout:** update the configuration, then create new processes/pods to load it. This is simple and easy to control.
2. **Refresh mechanism:** use Spring Cloud Config/refresh infrastructure if the application has been designed and tested for dynamic refresh.
3. **Provider/client credential refresh:** some clients support reloading tokens or credentials on their own; use the client's official API.

Do not assume `@ConfigurationProperties` will automatically update when a file changes. If using dynamic refresh, identify which beans get refreshed, which beans hold onto old connection pools/clients, and how to roll back if the new configuration is invalid.

### 12.1. Multi-Replica Rolling Deployments

With Kubernetes, a Deployment can roll out new pods incrementally. Ensure:

- Readiness succeeds only when the pod can safely handle requests.
- Old pods have a graceful shutdown period to finish in-flight requests.
- Workers do not lose operations when a pod is terminated; operation state must be durable.
- Two incompatible migrations do not run concurrently.
- Old and new versions can read/write the schema simultaneously during the rollout window.
- Schedulers or background jobs use distributed locks/leader election if only one worker should run at a time.

When a broker runs multiple replicas, avoid storing idempotency state, catalog state, or operation status in memory only. Retry requests may arrive at a different replica.

### 12.2. Graceful Shutdown and Operation Handling

Upon receiving a termination signal, the application should stop accepting new requests, give in-flight requests time to complete, and shut down workers safely. Spring Boot supports graceful shutdown via `server.shutdown=graceful` and `spring.lifecycle.timeout-per-shutdown-phase`.

You cannot rely on graceful shutdown to guarantee that a long-running operation always finishes. Workers must checkpoint state, persist the provider operation ID, and allow another replica to resume after a restart. For async operations, the platform continues polling last operation; the broker must return the status from a durable store.

## 13. Health, Metrics, Logging, and Tracing

Production deployments require observability across both the API and provider side effects.

### 13.1. Health Indicators

Actuator health can report status for:

- Liveness: the process and application context are still healthy.
- Readiness: the broker can accept requests according to policy.
- Dependency health: database, queue, or provider APIs if surfaced separately.

Do not let health checks trigger resource creation/deletion operations. Health endpoints must be lightweight, have timeouts, and produce no side effects.

### 13.2. Metrics

Useful metrics:

| Metric | Meaning |
|---|---|
| Request count/latency by endpoint | Tracks `/v2/catalog`, provision, update, bind, delete, and last operation |
| Operation state count | Counts of `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, and `UNKNOWN` operations |
| Provider latency/error | Detects slow or failing providers |
| Database pool utilization | Detects connection exhaustion |
| Worker queue depth | Detects operation backlogs |
| Idempotency replay/conflict | Tracks retries and conflicting requests |
| Reconciliation drift | Tracks resources whose state has drifted |

Do not use `service_instance_id`, `binding_id`, username, or tenant ID as metric labels if their cardinality can grow without bound. Use logs/traces to track individual resources; metric labels should have low cardinality such as operation type, result, and provider type.

### 13.3. Logging and Tracing

Logs should include the correlation ID, operation ID, service instance ID, and provider request ID in a policy-compliant form. Do not log:

- `Authorization` headers or broker passwords.
- Binding credentials, database passwords, or provider tokens.
- Raw request bodies containing sensitive parameters.
- Secrets in exception messages or JDBC URLs.

Tracing should connect the OSB request with provider calls and async workers via the persisted trace/correlation context. For workers that run after the HTTP request finishes, store the correlation ID in the operation record/outbox to continue the trace.

## 14. Networking and TLS in Deployment

The broker requires two network directions:

- Inbound: the platform or marketplace calls the broker API.
- Outbound: the broker calls the database, provider APIs, secret manager, telemetry backend, and queue.

Verify:

1. The broker's DNS and public route are stable.
2. TLS certificates are valid, hostnames match, and a renewal plan is in place.
3. The ingress/gateway forwards the correct scheme/host if the broker constructs absolute URLs.
4. Outbound egress is restricted to only the required provider endpoints.
5. Network policies do not block legitimate callbacks or webhooks.
6. Timeouts at the load balancer, ingress, application, and provider clients do not conflict.
7. The API version header `X-Broker-API-Version` is sent by the platform and validated by the broker as configured.

If the broker sits behind a reverse proxy, trust forwarded headers only from configured proxies. Do not use arbitrary `X-Forwarded-Host` values from the internet to build public callback URLs or redirects.

## 15. Migrations and Version Compatibility

A service broker holds long-lived state. A new release may change the database schema, catalog, provider adapters, or operation format. Plan for backward-compatible upgrades.

Reference workflow:

1. Inspect the current schema and production data.
2. Create an additive migration: add nullable columns, new tables, or compatible indexes.
3. Deploy a version that can read both the old and new schemas.
4. Backfill data in batches and monitor for errors.
5. Switch the code to the new schema.
6. Drop old columns/fields only in a subsequent release after no replica or consumer uses them anymore.

The catalog is also a contract with the platform. Do not remove a service ID or plan ID that still has existing instances without a migration/deprecation plan. Changes to `bindable`, updateability, or async behavior can affect platform operations; test before refreshing the production catalog.

## 16. CI/CD and Release Workflow

A pipeline may include:

```mermaid
flowchart LR
    COMMIT[Commit]
    TEST[Unit / integration tests]
    PACKAGE[Build executable JAR]
    IMAGE[Build OCI image]
    SCAN[Dependency and image scan]
    SBOM[Generate SBOM / provenance]
    PUSH[Push immutable image]
    STAGING[Deploy staging]
    VERIFY[Smoke / contract tests]
    APPROVE[Release approval]
    PROD[Promote same image to production]

    COMMIT --> TEST --> PACKAGE --> IMAGE --> SCAN --> SBOM --> PUSH
    PUSH --> STAGING --> VERIFY --> APPROVE --> PROD
```

Steps that should be automated:

- Formatting, compilation, and test checks.
- Dependency vulnerability and license checks per policy.
- Building the JAR/image once and tagging with the commit SHA.
- Generating an SBOM, scanning, and signing the image if required by process.
- Deploying to staging with staging secrets/config.
- Running catalog smoke tests, simulated provision/bind, or safe integration tests.
- Promoting the exact same image digest to production.
- Monitoring readiness, error rates, provider latency, and operation queues after rollout.
- Maintaining image and config version rollbacks; migrations must support rollback or forward-fix.

Do not run destructive provision/deprovision tests against production providers in smoke tests without a controlled sandbox and cleanup.

## 17. Pre- and Post-Deployment Testing

| Stage | Verification | Expected Outcome |
|---|---|---|
| Build | JAR, dependencies, main class | Artifact runs on the chosen runtime |
| Image | User, filesystem, base image, ports | Non-root image, contains no secrets, starts cleanly |
| Config | Required properties, profiles, secret mounts | Fails fast if required configuration is missing |
| Startup | Application context, database, migrations | Pod/app starts and reports accurate readiness |
| Catalog | `GET /v2/catalog` with authentication | Valid catalog and stable plan IDs |
| Provision | New requests and retries | No duplicate resources created; state persisted durably |
| Async | `202 Accepted` and polling | Operation ID survives restarts |
| Binding | Create/delete bindings | Credentials properly scoped and revoked on unbind |
| Provider outage | Timeouts/5xx/rate limits | Broker handles errors gracefully without restart storms |
| Scale | Multiple replicas handling requests | Shared state and idempotency work properly |
| Shutdown | Terminate pod/app mid-operation | Operation can resume or be reconciled |
| Rollback | Deploy schema-compatible older version | API keeps serving without state loss |

After deployment, verify the HTTPS route from the platform side, broker authentication, catalog response, API version, health endpoints, and logs. Do not check only that the pod is `Running`; verify readiness and execute an actual OSB request.

## 18. Common Deployment Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Building a separate JAR per environment | Inconsistent artifacts | Build once, externalize configuration |
| Putting secrets in a Dockerfile or Git | Secrets persist in image/history | Use a secret manager or mounted secrets |
| Using the `latest` tag | Hard to identify the running image | Use immutable tags or digests |
| Running containers as root | Larger blast radius if process is compromised | Non-root user and security context |
| Storing operations in memory | State lost on restart/scale | Database or durable queue |
| Using SQLite/local filesystem for multi-replica production | State is unshared and easily lost | Managed database/shared persistent store |
| Unbounded connection pools | Database overloaded when scaling replicas | Size total pool across replica count |
| Liveness probe depending on provider APIs | Provider outage causes restart loops | Liveness checks only the process; readiness follows policy |
| Readiness passing when DB is down | Bulk request failures routed to pod | Check essential dependencies in readiness |
| ConfigMap/Secret updated without rollout | Processes continue using old config | Restart/rollout or tested refresh mechanism |
| All replicas running migrations simultaneously | Lock contention or schema races | Migration job/leader and expand-and-contract |
| No graceful shutdown | In-flight requests cut off | Graceful shutdown and durable operation state |
| Exposing all of Actuator publicly | Runtime internals leaked | Expose only necessary endpoints and protect network |
| Broker URL differs from public base URL | Platform cannot reach callbacks/endpoints | Align routes, forwarded headers, and public URL |

## 19. Deployment Checklist

- [ ] Build an executable JAR with version and commit reference.
- [ ] Select a Java runtime compatible with Spring Boot/Spring Cloud Open Service Broker.
- [ ] Build a multi-stage or buildpack OCI image; run as non-root.
- [ ] Exclude secrets, production config, and runtime data from the artifact/image.
- [ ] Use immutable image tags/digests, scanning, and SBOM per policy.
- [ ] Separate application defaults, environment config, and secrets.
- [ ] Use Spring profiles for configuration groups, not as a secret store.
- [ ] Group business configuration into `@ConfigurationProperties` and validate it.
- [ ] Inject secrets via a secret manager, mounted files, or platform bindings.
- [ ] Use a durable database for instances, bindings, and operation state.
- [ ] Size connection pools for the total replica count.
- [ ] Configure appropriate readiness/liveness/startup probes.
- [ ] Keep provider outages out of the liveness probe.
- [ ] Configure TLS, ingress, DNS, and outbound egress.
- [ ] Set up graceful shutdown, durable workers, and retry recovery.
- [ ] Manage migrations compatible with rolling deployments.
- [ ] Secure Actuator and ensure logs/metrics contain no secrets.
- [ ] Test catalog, provision, binding, async polling, retries, and multi-replica behavior.
- [ ] Prepare image/config rollbacks and post-deploy observability.

## 20. References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot — Container Images](https://docs.spring.io/spring-boot/reference/packaging/container-images/index.html)
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)
- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [Cloud Foundry — Deploying with App Manifests](https://docs.cloudfoundry.org/devguide/deploy-apps/manifest.html)
- [Cloud Foundry — Managing Service Brokers](https://docs.cloudfoundry.org/services/managing-service-brokers.html)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Container Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)

The manifests and commands in this lesson are deployment examples. Adjust image names, runtime versions, buildpacks, namespaces, secret integrations, database drivers, health paths, and resource limits according to your actual Spring Boot version, Cloud Foundry foundation, or Kubernetes cluster.
