# Packaging Applications and Managing Environment-Specific RabbitMQ Configuration

> **Chapter:** Deployment and Operations  
> **Module:** SPRING_AMQP — learn to integrate RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; build reliable asynchronous processing systems using publisher confirms, acknowledgments, retries, dead-lettering, transactions, and observability.
>
> **Scope:** **Spring Boot 3.5.x / Spring AMQP 3.x / Java 21** applications, RabbitMQ **AMQP 0-9-1** protocol, packageable as executable JARs and OCI container images. The local, staging, and production examples illustrate how to separate configuration; **they are not a default manifest set suitable for every organization**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **application artifact**, **container image**, **runtime configuration**, **broker topology**, and **broker infrastructure**.
2. Package a Spring Boot application as a JAR/OCI image, attach a traceable version, and run it under a non-root account.
3. Use `application.yml`, profiles, environment variables, `spring.config.import=configtree:...`, and ConfigMaps/Secrets to manage RabbitMQ across **local, staging, and production**.
4. Configure RabbitMQ endpoints, vhosts, credentials, TLS, publisher confirms/returns, listener concurrency, retries, and dead-lettering in the appropriate configuration ownership layer.
5. Separate **exchange/queue/binding declarations** from compatibility-breaking changes; apply policies and planned migrations.
6. Deploy applications using Docker Compose or Kubernetes without causing connection storms, hot requeue loops, or losing control over in-flight messages.
7. Distinguish between **liveness**, **readiness**, broker connectivity, and business readiness; design graceful shutdown for rollouts.
8. Establish deployment/rollback checklists, alerts, environment testing, and incident response procedures.

### End-to-End Scenario

The `order-worker` application has two responsibilities:

- Publish `OrderCreated` from a business flow via `RabbitTemplate` to `orders.events.x`.
- Consume `PaymentConfirmed` using `@RabbitListener` from `payments.confirmed.q`, write data to the database, and ACK upon successful processing.

The development team has three environments:

| Environment | Purpose | RabbitMQ | Management Approach |
|---|---|---|---|
| **local** | Development, debugging, quick topology experiments | RabbitMQ running via Docker Compose | Simple configuration, local-only credentials, data can be reinitialized |
| **staging** | Integration/deployment testing mirroring production | Dedicated broker/vhost, experimental topology | Real secrets and TLS, metrics, rollout/rollback testing, synthetic data |
| **production** | Real user transactions | Cluster/managed RabbitMQ with dedicated durability and operational policies | All secrets/TLS/topology/policies/deployments are strictly controlled |

The goal is to **build a tested artifact once and deploy that exact artifact to staging/prod**; only runtime configuration and infrastructure differ. Never rebuild the application with production passwords embedded inside.

## 2. Five Layers to Manage Separately

```mermaid
flowchart TD
    C["Source code + dependencies"]
    B["CI build: tests, JAR, image, SBOM"]
    I["Immutable OCI image / version / digest"]
    E["Runtime environment: local / staging / prod"]
    S["ConfigMaps + Secret store + TLS trust material"]
    R["Spring Boot process"]
    A["CachingConnectionFactory, RabbitTemplate, @RabbitListener"]
    Q["RabbitMQ broker / vhost / exchange / queue / binding"]
    M["Policies + permissions + capacity + monitoring"]
    C --> B --> I --> R
    E --> S --> R
    R --> A --> Q
    M --> Q
```

### 2.1. Who Owns Which Change?

| Layer | Deployment Unit | Characteristics | Risk if Mixed Together |
|---|---|---|---|
| **Java application** | Versioned JAR/image, checksum/digest | Business logic, listeners, converters, in-code retry policies | Hard to roll back if each environment has its own build |
| **App config** | YAML, env, mounted files | Broker endpoint, vhost, concurrency, timeouts, flags | Password exposure or same image connecting to the wrong broker |
| **Secrets & trust** | Secret manager, certificate files, SSL bundle | AMQP credentials, client key, CA/trust store | Key leakage, faulty TLS verification, or rotation-induced outages |
| **Broker topology** | IaC/definitions/RabbitAdmin by convention | Exchanges, queues, bindings, DLX, retry routes | `406 PRECONDITION_FAILED`, missing bindings, unrouted messages |
| **Broker infrastructure** | Operator/SRE/managed service | Nodes, disks, network, cluster, HA, limits, alarms | Blaming the app when a node runs out of disk or gets blocked |

**An `application-prod.yml` file should never both contain passwords and unilaterally delete/recreate production queues.** Separate responsibilities so deploying the app does not silently alter broker data and resources.

## 3. Packaging a Spring Boot Executable JAR

### 3.1. Example Application Structure

```text
order-worker/
  pom.xml
  src/main/java/.../OrderWorkerApplication.java
  src/main/java/.../RabbitMessagingConfig.java
  src/main/java/.../PaymentConfirmedListener.java
  src/main/resources/application.yml
  src/main/resources/application-local.yml
  src/main/resources/application-staging.yml
  src/main/resources/application-prod.yml
  Dockerfile
  compose.yaml
```

This is an **illustrative structure**, not files being created in this lesson's workspace. One service module needs only one executable artifact, unless you intentionally split the API, consumer, and scheduler into separate deployables.

### 3.2. Maven and the Packaging Plugin

```xml
<!-- Partial pom.xml; Spring Boot version must be managed via BOM/parent -->
<properties>
    <java.version>21</java.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <!-- Only add starter-web when HTTP APIs/probes on a web server are needed. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>

<build>
    <finalName>order-worker</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

With an appropriate Spring Boot parent/BOM and plugin, `spring-boot-maven-plugin` can produce an **executable fat JAR** (with dependencies) from the project. Example commands to run in an **application project**, not commands you need to run to read this lesson:

```bash
./mvnw -B clean verify
./mvnw -B package
java -jar target/order-worker.jar --spring.profiles.active=local
```

`verify` should include unit/integration tests in the CI pipeline per team policy. Do not use `-DskipTests` for the standard release build path; if used in a packaging step after CI has already tested the artifact, document the evidence and avoid producing an artifact different from the verified one.

### 3.3. Immutable Artifacts and Traceability

Each release should have:

- an identifiable `version` and commit hash/build provenance;
- image SHA256/digest, SBOM, and vulnerability scan results per policy;
- profile/secret references **excluded** from the image;
- release notes covering queue schema, topology, and retry/DLQ changes;
- the ability to roll back to the exact previous image/digest without rebuilding.

Using a single image for both staging and prod minimizes drift between the two environments. **Rolling back an image does not automatically roll back queue arguments, broker policies, or database schemas**; therefore, migrations must be managed separately.

## 4. Packaging OCI Images: Dockerfile or Cloud Native Buildpacks

### 4.1. Dockerfile Running the JAR as Non-Root

```dockerfile
# Illustrative Dockerfile; use a version-controlled base JRE.
FROM eclipse-temurin:21-jre
WORKDIR /app

# JAR name matches <finalName>order-worker</finalName> in Maven.
COPY --chown=10001:10001 target/order-worker.jar /app/app.jar

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75.0", "-jar", "/app/app.jar"]
```

`EXPOSE 8080` makes sense here because the example includes HTTP/Actuator via `spring-boot-starter-web`. For a consumer-only worker **without an HTTP server**, omit EXPOSE and choose an appropriate health check mechanism. Do not misuse HTTP probes in a process that has no web listener open.

Example local build/run **in a local environment**:

```bash
./mvnw -B clean verify
docker build -t order-worker:local .
docker run --rm \
  -e SPRING_PROFILES_ACTIVE=local \
  -e SPRING_RABBITMQ_HOST=host.docker.internal \
  -p 8080:8080 \
  order-worker:local
```

`host.docker.internal` is often convenient on Docker Desktop, but it is not a guaranteed DNS name on every Docker/Linux host. In Compose (Section 8), the service name `rabbitmq` is internal DNS on the Compose network and is more reliable for local use.

**Image deployment recommendations:**

- Pin base images by release/digest and update on a schedule; a mutable tag like `21-jre` may point to newer patch versions over time.
- Use a private image registry, scan before pushing, and sign/verify artifacts if required by the platform.
- Never `COPY` an `application-prod.yml` containing passwords, CA private keys, or `.env` files with secrets into the image.
- Restrict filesystem writes, use `readOnlyRootFilesystem` when the app does not need to write, and configure dedicated mounts if temp/cert paths are needed.
- Set CPU/memory limits; ensure the JVM detects container limits, and measure actual heap/native memory along with thread/channel counts.
- Verify read permissions on trust store/secret files under UID 10001, because running non-root often exposes mount/permission issues.

### 4.2. Buildpacks: No Dockerfile Required

The Spring Boot Maven plugin supports building OCI images:

```bash
./mvnw -B spring-boot:build-image \
  -Dspring-boot.build-image.imageName=registry.example.com/order-worker:1.0.0
```

Cloud Native Buildpacks manage layout/layers/runtime according to the builder and plugin configuration. This requires a container runtime/build environment and a builder compatible with your Java version. Both **Dockerfile** and **Buildpacks** are valid options; standardize on one path so CI and operators do not accidentally ship two artifacts with different contents.

With either approach, RabbitMQ configuration is still injected **at container runtime**, not at image build time.

## 5. Rules for Environment-Specific Externalized Configuration

Spring Boot combines multiple configuration sources: `application.yml`, profile-specific files, environment variables, command-line args, config imports, and programmatic configuration. Higher-precedence sources can override lower ones; you must know where the final effective value comes from when debugging.

### 5.1. Properties That Should Be Separated

| Property | Local | Staging | Production |
|---|---|---|---|
| `spring.rabbitmq.host/addresses` | `rabbitmq` or `localhost` | Staging RabbitMQ DNS | Prod cluster/managed endpoints |
| `port / amqp[s]` | `5672` plaintext local-only | `amqps://...:5671` | `amqps://...:5671` |
| `virtual-host` | `/orders-dev` | `/orders-staging` | `/orders-prod` |
| `username/password` | Dedicated local user | Staging secret manager | Production secret manager, rotated per policy |
| `ssl`/trust material | Can be disabled in isolated local | Chain + hostname verification enabled | Chain + hostname verification enabled, mTLS if required |
| `listener.concurrency/prefetch` | Small for debugging | Production-like, benchmarked | Sized to measured throughput and resources |
| `publisher-confirm-type` | `correlated` when testing reliability | `correlated` | `correlated` if the app requires publish confirmation |
| `publisher-returns/mandatory` | Enabled to catch misrouting | Enabled | Enabled for flows requiring routing guarantees |
| `retry/DLQ` | Easy to observe | Thoroughly tested | Bounded retries, governed DLQ/policies and alerts |
| `management endpoints` | Simple locally | Restricted by network/auth | Protected, scoped access, never expose env/config/secrets |

**Do not share vhosts or users between staging and production.** Even if sharing a physical broker cluster, separate vhosts, users, queue names, permissions, and quotas; for strong isolation requirements, consider dedicated brokers.

### 5.2. Shared Configuration: application.yml

```yaml
spring:
  application:
    name: order-worker
  rabbitmq:
    requested-heartbeat: 20s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        default-requeue-rejected: false
        missing-queues-fatal: true
        observation-enabled: true

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

This is a **baseline that must be tuned**, not a universal recommendation. `prefetch=10` and up to 4 consumers can create up to roughly 40 unacked deliveries **per instance** under load. When scaled to 8 replicas, total in-flight messages can be much higher.

`default-requeue-rejected=false` causes final listener exceptions to reject without requeuing; to retain failed messages, queues must have a configured and tested DLX/DLQ. Do not use this property as a substitute for a retry budget or business error classification.

### 5.3. Local Configuration: application-local.yml

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /orders-dev
    username: orders_dev
    password: ${RABBITMQ_DEV_PASSWORD}
    ssl:
      enabled: false
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
```

`RABBITMQ_DEV_PASSWORD` should be set by the runner via an env/secret file outside source control, even locally on shared machines. Never commit a default password and carry that configuration over to other environments.

### 5.4. Staging Configuration

```yaml
# application-staging.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    virtual-host: ${RABBITMQ_VHOST}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
      validate-server-certificate: true
      trust-store: file:/etc/rabbitmq/tls/truststore.p12
      trust-store-type: PKCS12
      trust-store-password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
```

For example, `RABBITMQ_ADDRESSES` is a comma-separated list like `amqps://rabbit-a.staging.example:5671,amqps://rabbit-b.staging.example:5671`. Do not embed usernames/passwords in the URI. When `addresses` is set, standalone `host`/`port` properties may be ignored; confirm the actual endpoints in runtime logs.

### 5.5. Production Configuration

```yaml
# application-prod.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    virtual-host: ${RABBITMQ_VHOST}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
      validate-server-certificate: true
      trust-store: file:/etc/rabbitmq/tls/truststore.p12
      trust-store-type: PKCS12
      trust-store-password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
    listener:
      simple:
        concurrency: ${RABBITMQ_CONSUMERS_MIN:2}
        max-concurrency: ${RABBITMQ_CONSUMERS_MAX:6}
        prefetch: ${RABBITMQ_PREFETCH:10}
```

Parameters with defaults in production (`CONSUMERS_MIN`, `CONSUMERS_MAX`, `PREFETCH`) are only to illustrate placeholder syntax; actual values must be measured, approved, and backed by sufficient broker/downstream capacity. Conversely, `addresses`, vhost, credentials, and trust-store password are **required** and should not have unsafe defaults.

**Warning:** Setting `verify-hostname=true` is mandatory to verify broker identity; TLS is only secure when the certificate chain is verified by the trust store **and** the SAN matches the hostname the client connects to. Never set `validate-server-certificate=false`/`verify-hostname=false` to bypass staging errors and then carry that configuration into production.

### 5.6. How Does the Environment Select a Profile?

```bash
# Running locally from JAR:
export SPRING_PROFILES_ACTIVE=local
export RABBITMQ_DEV_PASSWORD='<secret for local only>'
java -jar target/order-worker.jar

# For staging/prod, the platform injects SPRING_PROFILES_ACTIVE and secrets.
# Never write prod passwords into scripts, images, or shell history.
```

A Spring profile determines **which set of configuration values is active**; it does not provide a security boundary, replace network policies, or grant RabbitMQ permissions. Avoid using `@Profile("prod")` to silently alter queue arguments when topology can be managed through a dedicated process.

## 6. Environment Variables, File Secrets, and configtree

### 6.1. Relaxed Binding and Variable Names

Spring Boot maps environment variables using relaxed binding rules. Examples:

| Spring Property | Environment Variable |
|---|---|
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |
| `spring.rabbitmq.addresses` | `SPRING_RABBITMQ_ADDRESSES` |
| `spring.rabbitmq.virtual-host` | `SPRING_RABBITMQ_VIRTUAL_HOST` |
| `spring.rabbitmq.username` | `SPRING_RABBITMQ_USERNAME` |
| `spring.rabbitmq.password` | `SPRING_RABBITMQ_PASSWORD` |
| `spring.rabbitmq.ssl.enabled` | `SPRING_RABBITMQ_SSL_ENABLED` |
| `spring.rabbitmq.ssl.verify-hostname` | `SPRING_RABBITMQ_SSL_VERIFY_HOSTNAME` |
| `spring.rabbitmq.listener.simple.prefetch` | `SPRING_RABBITMQ_LISTENER_SIMPLE_PREFETCH` |
| `spring.rabbitmq.publisher-returns` | `SPRING_RABBITMQ_PUBLISHER_RETURNS` |

When you need to change a property in a Pod without modifying the image, env vars are straightforward. However, **secrets in env vars can leak** via process inspection, debugging, tooling, or improperly dumped configuration; secret files or a secret manager typically offer stronger governance. Never print the entire `Environment` or expose actuator `/env` publicly for "quick debugging."

### 6.2. Spring Boot configtree with File-Based Secrets

Kubernetes/Docker can mount each key in a Secret as a file. For example:

```text
/run/secrets/rabbitmq/
  spring.rabbitmq.username
  spring.rabbitmq.password
  spring.rabbitmq.ssl.trust-store-password
```

In `application-prod.yml` or an additional configuration file:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/rabbitmq/"
```

The filename `spring.rabbitmq.password` becomes the property name and the file contents are read by Spring Boot as its value. **Do not use `optional:configtree:` for a required set of secrets** if their absence should make the application fail fast; `optional:` allows missing locations.

If combining placeholders, env vars, and configtree, understand precedence rules so a stale secret from an env var does not accidentally override a new secret on a volume. Add tests that verify effective values **without printing secrets**.

### 6.3. SSL Bundles and Certificates

Spring Boot 3.5 also supports `spring.ssl.bundle.jks`/`spring.ssl.bundle.pem` to define named CA/key material sets; `spring.rabbitmq.ssl.bundle` references that bundle. This can replace direct `trust-store` properties:

```yaml
spring:
  ssl:
    bundle:
      jks:
        rabbitmq-client:
          truststore:
            location: file:/etc/rabbitmq/tls/truststore.p12
            type: PKCS12
            password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
  rabbitmq:
    ssl:
      enabled: true
      verify-hostname: true
      bundle: rabbitmq-client
```

Choose **one** consistent TLS management approach per version. For mTLS, you must also provide a separate client certificate/private key, configure the broker to trust the client CA, and decide the AMQP authentication mechanism (password/SASL EXTERNAL) independently of the TLS handshake.

**Rotation:** updating trust store/secret files does not guarantee that an open `CachingConnectionFactory` will immediately use the new SSL context. You need a tested reload/rolling restart procedure and **new** TLS connection tests to verify the CA/SAN, especially when rotating root/intermediate CAs.

## 7. Docker Compose for Local Development

Example `compose.yaml` with RabbitMQ management and a pre-built application:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.1-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: orders_dev
      RABBITMQ_DEFAULT_PASS: "${DEV_RABBITMQ_PASSWORD:?set_DEV_RABBITMQ_PASSWORD}"
      RABBITMQ_DEFAULT_VHOST: /orders-dev
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_local_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 15

  order-worker:
    image: order-worker:local
    depends_on:
      rabbitmq:
        condition: service_healthy
    environment:
      SPRING_PROFILES_ACTIVE: local
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_VIRTUAL_HOST: /orders-dev
      SPRING_RABBITMQ_USERNAME: orders_dev
      SPRING_RABBITMQ_PASSWORD: "${DEV_RABBITMQ_PASSWORD:?set_DEV_RABBITMQ_PASSWORD}"
    ports:
      - "127.0.0.1:8080:8080"

volumes:
  rabbitmq_local_data:
```

Corresponding commands (run inside an actual application project):

```bash
# Set DEV_RABBITMQ_PASSWORD in shell or a gitignored local .env file.
./mvnw -B package
docker build -t order-worker:local .
docker compose up -d
docker compose ps
docker compose logs --tail=100 rabbitmq order-worker
```

**Compose limitations:**

- `depends_on.condition: service_healthy` only waits for the container healthcheck; it does not guarantee that the right exchanges/queues/bindings are declared or that the downstream DB is ready.
- `rabbitmq-diagnostics ping` confirms the node responds, but it is not an end-to-end publish/consume test.
- Binding ports to `127.0.0.1` prevents exposing the broker management UI to the entire dev network; production must enforce proper firewalls/network policies.
- The `rabbitmq_local_data` volume preserves data across container restarts; do not delete the volume if you want to reproduce consumer redelivery/durable state.
- The Docker image's `RABBITMQ_DEFAULT_USER/PASS` is a **local bootstrap mechanism**, not a production identity management and rotation strategy.
- When the application container runs on the Compose network, it connects via hostname `rabbitmq`, not `localhost` (`localhost` inside the container points to that container itself).

## 8. Kubernetes: ConfigMap for Config, Secret for Identity

This is a reference model for **an HTTP + Rabbit listener service**. If running only a background consumer without an HTTP web server, use appropriate probes instead of copying `httpGet` verbatim.

### 8.1. ConfigMap: Non-Secret Values Only

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-worker-config
  namespace: orders-prod
data:
  SPRING_PROFILES_ACTIVE: "prod"
  SPRING_RABBITMQ_ADDRESSES: "amqps://rabbit-a.internal.example:5671,amqps://rabbit-b.internal.example:5671"
  SPRING_RABBITMQ_VIRTUAL_HOST: "/orders-prod"
  SPRING_RABBITMQ_SSL_ENABLED: "true"
  SPRING_RABBITMQ_SSL_VERIFY_HOSTNAME: "true"
  SPRING_RABBITMQ_SSL_VALIDATE_SERVER_CERTIFICATE: "true"
  RABBITMQ_CONSUMERS_MIN: "2"
  RABBITMQ_CONSUMERS_MAX: "6"
  RABBITMQ_PREFETCH: "10"
```

`orders-prod` is a Kubernetes namespace, **distinct** from the RabbitMQ vhost `/orders-prod`. They may share an identifier by convention, but the platform does not automatically link the two.

**Rule:** A ConfigMap may store hostnames, vhosts, flags, concurrency, timeouts, and queue names; **never store** secret usernames/passwords, private keys, or trust-store passwords. Even internal RabbitMQ endpoints can be architecture-sensitive information, so restrict ConfigMap read access per environment.

### 8.2. Secret: Created Through a Managed Mechanism

Assume Kubernetes namespace `orders-prod` already has:

```text
Secret: order-worker-rabbit-credentials
  username
  password
  truststore-password

Secret: order-worker-rabbit-trust
  truststore.p12
```

These secrets should be distributed via a Secret manager/External Secrets/CSI driver or an organization-approved secure IaC pipeline. **Do not commit manifests with production `data`/`stringData` values to Git; base64 is not encryption.** Enforce RBAC, encryption at rest, access auditing, and rotation.

### 8.3. Deployment: Wiring Config, Secrets, Probes, and Resources

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-worker
  namespace: orders-prod
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-worker
  template:
    metadata:
      labels:
        app: order-worker
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: order-worker
          image: registry.example.com/orders/order-worker:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: order-worker-config
          env:
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: order-worker-rabbit-credentials
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: order-worker-rabbit-credentials
                  key: password
            - name: RABBITMQ_TRUSTSTORE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: order-worker-rabbit-credentials
                  key: truststore-password
          volumeMounts:
            - name: rabbit-trust
              mountPath: /etc/rabbitmq/tls
              readOnly: true
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
      volumes:
        - name: rabbit-trust
          secret:
            secretName: order-worker-rabbit-trust
            items:
              - key: truststore.p12
                path: truststore.p12
```

This manifest illustrates structure, not a complete production manifest: you will also need a Service, RBAC, NetworkPolicy, `imagePullSecrets`, matching node/pod security policies, and infrastructure-level configurations as required by your organization.

**Before production:** replace the image tag with an immutable digest or enforce deployment controls via registry policy, size resource requests/limits using benchmarks, ensure secret volumes are readable by the non-root UID, and set `maxSurge`/`maxUnavailable` within your RabbitMQ connection/consumer budget.

In the Section 5 example, `application-prod.yml` uses `trust-store=file:/etc/rabbitmq/tls/truststore.p12`. The mount path in the Deployment must match the path Spring reads exactly. A ConfigMap setting `SPRING_RABBITMQ_SSL_TRUST_STORE` to a different path will override the YAML value; hence checking the **effective configuration** after deployment is essential.

### 8.4. Do ConfigMap/Secret Changes Automatically Update the App?

**Not by default.** Environment variables are read by the process at startup; editing a ConfigMap or Secret referenced via `envFrom`/`valueFrom` does not update environment variables in a **running process**. For volume-mounted secrets, Kubernetes eventually updates the mounted file, but Spring `CachingConnectionFactory` does not by default reload credentials/TLS contexts and re-establish connections from updated files.

For endpoint, password, CA, or queue setting changes, maintain a **tested rollout/reload path**: safely update the secret, start new pods using a rolling strategy, validate the new connections, and reconcile publisher/consumer state during the transition.

### 8.5. Apply Order and Permissions

```text
1. Provision broker cluster / vhost / users / permissions / TLS CA.
2. Provision topology (exchanges, queues, bindings, DLX/retry) or
   confirm RabbitAdmin is permitted to declare the appropriate topology.
3. Create/update Secret and ConfigMap in the Kubernetes namespace.
4. Deploy the new image.
5. Verify probes and consumer registrations.
6. Test publish/consume with publisher confirms, returns, and DB audit.
7. Monitor backlog, DLQ, and error rate before scaling replicas/traffic.
```

Not every system requires this exact sequence, but **topology must be compatible before new listeners/publishers begin using it**; if code expects a new queue and relies on deploying first and waiting for RabbitAdmin to create it, verify that permissions and queue-management rules have been approved.

## 9. Managing Topology: RabbitAdmin, Policies, or Definitions?

Spring AMQP can declare exchanges, queues, and bindings through Spring `Declarable` beans and `RabbitAdmin`. For example:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrderTopology {
    @Bean
    Declarables orderDeclarables() {
        DirectExchange exchange =
            new DirectExchange("orders.events.x", true, false);
        Queue work = QueueBuilder.durable("payments.confirmed.q").build();
        DirectExchange dead =
            new DirectExchange("orders.dead.x", true, false);
        Queue dlq = QueueBuilder.durable("payments.confirmed.dlq").build();
        return new Declarables(
            exchange,
            dead,
            work,
            dlq,
            BindingBuilder.bind(work)
                .to(exchange).with("payment.confirmed"),
            BindingBuilder.bind(dlq)
                .to(dead).with("payment.failed")
        );
    }
}
```

Here, DLX routing for `payments.confirmed.q` **is not yet configured in the queue declaration**. For rejected messages to enter the DLQ, supply a **RabbitMQ policy** or declare DLX arguments intentionally; simply having `orders.dead.x` and `payments.confirmed.dlq` is not enough.

### 9.1. Topology Management Options

| Approach | Strengths | Limitations / Notes |
|---|---|---|
| Spring beans + `RabbitAdmin` | Easy to bootstrap locally/in tests, topology travels with app | Multiple replicas declare simultaneously; app needs `configure` permission; mismatches can cause channel `406` |
| RabbitMQ definitions import | Seeds users/vhosts/exchanges/queues/bindings/policies via infra workflow | Must manage versions/config diffs; only import reviewed definitions |
| RabbitMQ policies | Sets TTL, DLX, queue length/overflow, and certain queue behaviors by pattern | Precedence/semantics interact with x-arguments; must verify exact queue type and RabbitMQ version |
| IaC / Kubernetes Operator | Separation of permissions, reviews, drift detection, and independent rollout | Requires a clear owner and migration plan independent of app releases |

RabbitMQ production guidance recommends importing **definitions** to seed vhosts/users/topology/policies during infrastructure provisioning. Spring `RabbitAdmin` works well locally and in some production patterns when declarables remain compatible; avoid having **two sources of truth** where both IaC and every pod alter topology.

### 9.2. `406 PRECONDITION_FAILED` Errors When Changing Queue Arguments

Suppose production already has a durable queue `payments.confirmed.q` without `x-message-ttl`. A new release accidentally redeclares the same queue name with a different `x-message-ttl`:

```java
// Avoid making direct changes like this to an existing production queue:
Queue work = QueueBuilder.durable("payments.confirmed.q")
    .ttl(60_000)
    .build();
```

The broker can close the channel due to **inequivalent queue arguments**. **Increasing reconnect attempts will not fix this condition.** Choose one of the following strategies:

1. Adjust a suitable **policy** if the attribute is supported by policies and not overridden by existing queue arguments.
2. Create a new queue `payments.confirmed.v2.q`, run producers/consumers in parallel, shift traffic, and drain the old queue.
3. For incompatible changes to queue type, durable/exclusive flags, and other immutable arguments, design a dedicated migration; never delete a queue containing messages just to let the app start.

When multiple replicas self-declare the same queue, all replicas must use a **consistent set of arguments**. Never use dev/prod profiles to create queues with the same name but different queue types on the same vhost.

### 9.3. RabbitMQ Policies for Dead-Lettering and Retries

An illustrative policy on a test broker:

```bash
# Example: apply a policy to the queue named payments.confirmed.q
# in vhost /orders-prod; requires broker admin permissions.
rabbitmqctl set_policy -p /orders-prod payments-dlx \
  '^payments[.]confirmed[.]q$' \
  '{"dead-letter-exchange":"orders.dead.x","dead-letter-routing-key":"payment.failed"}' \
  --apply-to queues
```

Policies are administered independently from the application image and are easier to change than hardcoded x-arguments. However, you must check **precedence between x-arguments and policies**, matching rules, other broker policies, and the exact RabbitMQ version in use. Ensure the source queue, DLX, DLQ, and binding already exist before testing reject-without-requeue.

**Do not treat dead-lettering as unconditional durable storage.** Broker dead-lettering can fail if the target is unavailable; quorum queues offer conditional at-least-once dead-lettering mechanisms. Test `source -> DLX -> DLQ` with a non-production test message before releasing.

### 9.4. Least-Privilege Permissions

Consumer applications need appropriate `read` permissions, producers need `write` to exchanges, and if `RabbitAdmin` declares topology at runtime, `configure` permissions on those resources are also required. When topology is managed via IaC, separate the **deployment identity** used for declarations from the **runtime identity** that only reads/writes messages.

Never use `guest/guest`, broker admin accounts, or a shared user across dev/staging/prod. In multi-tenant clusters, configure vhosts, permissions, and quotas appropriately; queue and exchange names are contracts and should be versioned.

## 10. Readiness, Liveness, and RabbitMQ Dependencies

Spring Boot Actuator exposes health endpoints and supports Kubernetes probes:

| Endpoint / Concept | Question Answered | Should It Depend on RabbitMQ? |
|---|---|---|
| `/actuator/health/liveness` | Is the JVM/process healthy enough to recover? | **No**; a broker outage should not restart every pod |
| `/actuator/health/readiness` | Is the instance ready to accept new requests? | **Depends on contract**: evaluate shared dependencies carefully |
| Aggregated `/actuator/health` | How are health indicators (potentially including Rabbit) surfaced? | May depend on broker based on configuration |
| RabbitMQ consumer count / queue state | Are consumers actually registered and processing? | Observe on broker/container, do not infer solely from HTTP liveness |
| Business smoke test | Do events flow through producer/broker/consumer/DB? | Yes; use dedicated tests to avoid real side effects |

**Spring Boot does not automatically include every external health indicator in the liveness/readiness groups.** Do not put RabbitMQ in liveness: during a broker outage, kubelet will continuously restart app pods, making matters worse.

Readiness may include RabbitMQ if the application's HTTP API **cannot serve requests** when the broker is down. However, if RabbitMQ is a shared dependency and the system uses an outbox or circuit breaker, tying readiness to the broker can needlessly take down all service endpoints. Decide based on SLA, not "more health checks is always better."

### 10.1. Worker-Only Apps Without an HTTP Server

A process running only `@RabbitListener` (without a Spring MVC/WebFlux server) cannot serve `httpGet: /actuator/health/liveness`. You can include Spring Boot + web starter just for probes if the overhead is acceptable, or use an `exec` probe/custom app health mechanism designed appropriately; however, **do not** open a broker connection every 5 seconds just as a JVM liveness check.

### 10.2. Readiness Does Not Mean the Queue Is Empty

A ready consumer can still have a large backlog. Readiness only indicates the service can take work per its contract; backlog, lag, DLQ, failure rates, and consumer registrations must be **separate** metrics and alerts.

## 11. Graceful Shutdown During Rolling Deployments

For Spring AMQP listeners, the hard part is not closing the HTTP port—it is completing **in-flight deliveries** and ACKing at the right moment.

```mermaid
sequenceDiagram
    participant K as Orchestrator
    participant A as Spring Application
    participant L as Listener Container
    participant D as Database
    participant R as RabbitMQ
    K->>A: TERM / graceful stop
    A->>L: Stop accepting new messages, drain or cancel consumers
    L->>D: Complete running transaction
    D-->>L: COMMIT
    L->>R: ACK completed delivery
    A-->>K: Process exit
    Note over R: Remaining unacked messages if channel closes may be redelivered
```

### 11.1. Three Timeouts with Distinct Roles

- **Kubernetes `terminationGracePeriodSeconds`:** caps total time a pod has to exit before receiving SIGKILL.
- **Spring Boot HTTP graceful shutdown / Spring lifecycle:** controls shutdown phases and drains in-flight HTTP requests.
- **Spring AMQP listener container `shutdownTimeout`:** how long the container waits for consumers to finish in-flight messages before forcing channel closure, depending on container type and settings.

Example HTTP + consumer application:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

This snippet **does not automatically synchronize** all timeouts on `SimpleMessageListenerContainer`. To customize listener shutdown, configure the container factory per your API version:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ListenerShutdownConfiguration {
    @Bean("paymentListenerFactory")
    SimpleRabbitListenerContainerFactory paymentListenerFactory(
        ConnectionFactory connectionFactory
    ) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setShutdownTimeout(20_000L);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

On `@RabbitListener`, specify `containerFactory="paymentListenerFactory"` explicitly instead of assuming a custom factory bean is automatically used by all listeners. The `shutdownTimeout` configured here must be balanced against p99 processing time, downstream latency, and `terminationGracePeriodSeconds=60` in the Deployment.

### 11.2. The Reality of At-Least-Once During Shutdown

If a process is killed before its ACK reaches the broker, unacked messages can be **requeued/redelivered** by RabbitMQ. Consumers must be idempotent by `eventId` and DB transaction. Conversely, if the database commits and the connection drops before ACK, the event can still be reprocessed: there is no automatic exactly-once between DB and broker.

If a handler runs tasks taking several minutes, a 60-second termination grace period may not suffice. Options include shrinking job size, splitting long processing into checkpointed steps, adjusting the graceful window, or allowing safe redelivery with idempotency/leases. Never increase timeouts indefinitely hoping the orchestrator will wait forever.

### 11.3. Load Spikes During Rolling Updates

A Deployment with `replicas=3` and `maxSurge=1` can temporarily run **4 pods**, not counting old pods still terminating. If each pod opens consumer channels, publisher channels, and separate connections, RabbitMQ quotas can be exceeded during rollouts even when steady-state load is below limits.

Build a resource budget:

```text
Peak connections ≈ peak pods × connections per pod
Peak consumer capacity ≈ peak pods × consumers per pod
Peak unacked deliveries ≈ peak consumers × prefetch
```

These are **estimates**, not hard caps; the connection factory may open a separate publisher connection or multiple connections depending on cache mode. Verify via RabbitMQ Management/Prometheus before and during deployment.

## 12. Routing, Confirms, Retries, DLQ, and Outbox in Operations

### 12.1. Producer: "send Returns Normally" Does Not Mean Done

With this configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Producers can use `CorrelationData.getFuture()` to receive publisher confirms and `CorrelationData.getReturned()` to detect unroutable messages. A **confirm ACK** does not prove a consumer processed the message, and **an ACK can still arrive alongside a `basic.return`** if a mandatory message cannot be routed.

If the network drops between publish and confirm, the outcome may be **UNKNOWN**, meaning it is uncertain whether the broker received the message. You need a stable `eventId`, bounded retries, an idempotent consumer, and a transactional outbox if the event originates from a DB transaction.

### 12.2. Consumer: Retries and DLQ Must Be Implemented for Real

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentConfirmedListener {
    private final PaymentProjectionService service;

    public PaymentConfirmedListener(PaymentProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
        id = "payment-confirmed",
        queues = "payments.confirmed.q",
        containerFactory = "paymentListenerFactory"
    )
    public void handle(PaymentConfirmed event) {
        service.applyIdempotently(event.eventId(), event.paymentId());
    }
}
```

`PaymentConfirmed` is a project-specific record/DTO; `PaymentProjectionService` must handle DB transactions/idempotency alongside a proper message converter. This is a **contract illustration**, not a standalone compilable class (DTO/service definitions are required). The broker and application must share compatible schemas/versions to prevent poison messages after deployment.

Operational practices:

1. Use bounded retries with backoff for **recoverable** errors such as downstream timeouts.
2. Quarantine/reject invalid payload/schema errors per policy; do not requeue infinitely.
3. Once retries are exhausted, reject without requeue so messages route to the DLQ if topology supports it; verify arrival in the DLQ.
4. Track `x-death.reason`, DLQ depth/age, retry counts, and redeliveries separately; do not collapse them into a single "retryCount."
5. When replaying from the DLQ, preserve `eventId`, rate-limit replay, and reconcile against business state; never auto-replay everything simultaneously after an outage.

### 12.3. Protecting Data During Rolling Migrations

When renaming a queue, exchange, or routing key:

- Create the new destination and binding before switching the producer.
- Run consumers compatible with both old and new schemas during the overlap window.
- Monitor remaining `ready/unacked` messages in the old queue before decommissioning old consumers.
- Avoid letting producers publish to a new queue while consumers are still listening only to the old queue.
- Delete the old queue/binding only after having a drain/audit/rollback plan.

**Never batch-change exchange names or routing keys by editing a profile while another environment still depends on the old route.** Message paths are inter-service contracts and require versioned migrations.

## 13. Deployment, Testing, and Rollback Planning

### 13.1. Reference Release Pipeline

```mermaid
flowchart LR
    A["Pull request"]
    B["Unit + integration tests"]
    C["Build JAR/image + scan + digest"]
    D["Deploy staging"]
    E["Smoke test: publish/consume/DB/DLQ"]
    F["Approve prod + verify topology"]
    G["Rolling update prod"]
    H["Monitor SLO + rollback if needed"]
    A --> B --> C --> D --> E --> F --> G --> H
```

The **CI stage** should cover:

- Unit tests for converters, producer routing keys, retry policies, and consumer idempotency.
- Integration tests with real RabbitMQ and a real test database (Testcontainers) covering publisher confirms/returns, retry/DLQ, and redelivery after connection loss.
- Schema compatibility tests against events already queued by older versions.
- Artifact integrity, dependency/license/vulnerability scanning, and secret scanning.
- Deployment manifest/config validation and dry-runs per organizational tooling.

The **CD stage** should verify:

- Broker endpoints, TLS SAN/CA, permissions/vhost, and queues/exchanges/bindings are ready.
- Connection/channel/consumer headroom suffices for rolling updates.
- Readiness, liveness, and application startup succeed without repeated `403/404/406` errors.
- Publisher confirms/returns, queue ingress, listener ACKs, DLQ depth/age, and business DB effects behave normally.

### 13.2. Kubernetes Operations Commands (Example)

```bash
# Run only after verifying the kube-context and namespace match the target environment.
kubectl --context prod-cluster -n orders-prod \
  rollout status deployment/order-worker

kubectl --context prod-cluster -n orders-prod \
  get pods -l app=order-worker

kubectl --context prod-cluster -n orders-prod \
  describe deployment order-worker

# Use only after diagnosing and obtaining rollback approval:
kubectl --context prod-cluster -n orders-prod \
  rollout undo deployment/order-worker
```

These commands are **documentation examples only**. Running `rollout undo` to an earlier image **does not** revert migrations to RabbitMQ policies/queues, Secrets, ConfigMaps, or databases. Treat rollback as a **multi-component plan**: application + event schema + topology + downstream compatibility.

### 13.3. Changing Config Without Changing the Image

For instance, changing `RABBITMQ_PREFETCH` in a ConfigMap does not mean running processes pick up the new value. Safe rollout procedure:

1. Edit the reviewed ConfigMap/IaC.
2. Determine whether a rolling restart is required to reload new env vars.
3. Roll out incrementally with sufficient broker/consumer headroom.
4. Observe effective prefetch/concurrency, queue throughput/unacked counts, DB pool, and CPU.
5. Revert via manifest/versioned config if metrics degrade.

Do not implicitly rely on automatic volume-mount updates to rotate credentials inside `CachingConnectionFactory` without tested reload logic.

## 14. Post-Deployment Observability and Alerting

| Layer | Signals | Purpose |
|---|---|---|
| Deployment | Pod restarts, readiness failures, OOMKilled, rollout progress | Detect faulty images/config and resource limit issues |
| Spring application | Startup errors, consumer failures, retry exhaustion, JVM heap, thread/DB pools | Detect application inability to process messages |
| RabbitMQ connection | Open/close rates, auth failures, channel errors, connection blocked | Distinguish TLS/permission/topology issues from network/resource issues |
| Publisher | Confirm ACK/NACK, returns, timeouts/UNKNOWN, confirm latency | Avoid judging publish health solely by `send()` call counts |
| Consumer | Consumer count, ACK/NACK/redeliver, handler latency, suppressed duplicates | Measure real throughput and reconnect impact |
| Queue | `ready`, `unacked`, oldest age/backlog, DLQ ingress/depth | Spot missing consumers or poison messages |
| Broker node | Disk free, memory alarms, file descriptors, network/CPU | Detect blocked/throttled nodes and capacity exhaustion |
| Business | Outbox pending age, processed `eventId`s, DB commit outcomes | Reconcile "business action occurred" rather than merely "broker is alive" |

**Avoid high-cardinality metric labels:** `eventId`, `messageId`, user IDs, or raw exception messages belong in logs/traces/audits, never as Prometheus labels. Alert by stable queue/env/app/exception-family dimensions.

### 14.1. Valuable Smoke Checks

1. Publish a test event with a unique `eventId` and valid routing key; receive a publisher confirm **and** no return.
2. Confirm the consumer processes it and the database reflects **one** business effect.
3. Publish an intentionally invalid payload in a test vhost: observe retry/reject → DLQ, avoiding tests on production queues holding live data.
4. Send a duplicate `eventId` to confirm idempotency.
5. Gracefully stop one consumer replica and restart it, observing unacked redelivery and processing.
6. Verify readiness/liveness behave as defined when the broker is unavailable in staging.

In production, restrict smoke tests to events designed to have **no user-facing side effects**, or use a canary queue/vhost; never inject synthetic messages into live payment flows.

## 15. Runbook: Common Errors When Promoting Across Environments

| Symptom | Likely Cause | First Investigation Step | What Not to Do |
|---|---|---|---|
| Works locally, Pod fails to connect | `localhost` in Pod is not the broker; wrong DNS/network policy | Effective `addresses`, DNS, vhost, port 5671/5672 | Open ports indiscriminately to the Internet |
| TLS `PKIX path building failed` | Untrusted CA or missing intermediate cert | CA/truststore mount, certificate chain, permissions | Disable certificate validation |
| TLS hostname mismatch | SAN does not match hostname in `addresses` | DNS/SAN for each endpoint and load balancer | Disable hostname verification |
| AMQP `ACCESS_REFUSED` | Wrong user/vhost permissions | RabbitMQ auth logs, read/write/configure permissions | Use admin/guest credentials |
| `404 NOT_FOUND` exchange/queue | Topology not created or wrong vhost | IaC/RabbitAdmin/definitions, deploy order | Retry infinitely against the same route |
| `406 PRECONDITION_FAILED` | Inequivalent queue declaration | Queue arguments, policies, app version | Delete a populated queue just to "make it start" |
| Pod `Running` but no consumers | Listener container did not start or missing queue/permissions | Listener registry, broker consumer count, error logs | Look only at HTTP liveness |
| Confirm ACK but missing downstream | Return/unroutable, consumer error, DLQ, or DB failure | Mandatory returns, queue metrics, business audit | Claim the broker finished processing |
| Queue backlog grows after deploy | Concurrency, prefetch, DB dependency, schema mismatch | Ready/unacked, consumer count, handler latency | Blindly add replicas without measuring DB/broker |
| Connection blocked | RabbitMQ memory/disk alarm | Node resources, publisher flow control | Open unlimited extra connections |
| Pods crash-loop when Rabbit is down | Liveness depends on broker | Health group design | Increase restart aggressiveness |
| Duplicate processing during rolling restart | Lost ACK after commit / producer retry | `eventId`/inbox DB, redelivery logs | Promise exactly-once via auto-ACK |
| Secret rotated but app still fails | Process holds stale config/TLS context | Rollout/reload, file perms, new handshake | Assume volume updates alone are enough |

### 15.1. Triage Workflow in the First Few Minutes

```mermaid
flowchart TD
    A["App rollout / Rabbit config change"]
    A --> B{"Did Pod/Java process start?"}
    B -->|No| C["Check image, secret mounts, env, memory, startup logs"]
    B -->|Yes| D{"Did TCP + TLS + AMQP login succeed?"}
    D -->|No| E["Check DNS/port, TLS CA/SAN, vhost/user, permissions"]
    D -->|Yes| F{"Are topology and routes valid?"}
    F -->|No| G["Exchanges/queues/bindings, 404/406, RabbitAdmin/IaC"]
    F -->|Yes| H{"Are publisher confirms + consumers working?"}
    H -->|No| I["Returns/NACK/UNKNOWN, consumer count, retry/DLQ"]
    H -->|Yes| J["Reconcile DB effects, idempotency, latency, backlog"]
```

When an outage occurs, the incident report should capture a **timeline**: image digest, config version, RabbitMQ node/vhost, Secret/topology change timestamps, connection close reasons, publisher outcomes, and reconciled `eventId`s. Never include raw passwords, private keys, or sensitive payloads in incident reports.

## 16. Capstone Exercise

### 16.1. Prompt

You have an `order-worker` application running locally with Compose. Staging runs RabbitMQ over TLS. Production runs Kubernetes with 3 replicas, `maxSurge=1`. The service publishes and consumes events with a stable `eventId`; the main queue is durable with a DLQ. A new release adds a field to the event and changes prefetch.

Design a deployment process that satisfies these requirements:

1. **One tested image** is promoted to staging and then production without rebuilding.
2. Production secrets are absent from the image, Git, ConfigMaps, and CLI history.
3. Staging and production use separate users/vhosts; each environment has appropriate trust material.
4. Topology declarations remain compatible; any change to queue type or immutable arguments requires a migration.
5. During rolling updates, the application never ACKs messages before the business DB commit.
6. During a RabbitMQ outage, liveness does not trigger a restart storm.
7. There is evidence of publisher confirms/returns, consumer ACKs, DB side effects, and DLQ behavior.
8. Rolling back does not break processing of messages emitted by the newer version.

### 16.2. Suggested Solution

- Run CI tests and build an image digest; deploy that same digest to staging and prod.
- Inject `RABBITMQ_ADDRESSES`, vhost, and concurrency via ConfigMap/profile; inject credentials and TLS trust/password from a Secret manager/mount.
- Test TLS SAN/CA, namespace/vhost permissions, topology, and event contract compatibility in staging.
- Use canary/rolling updates with headroom for 4 pods, monitoring consumer count, backlog, and DB latency.
- For the new schema, ensure consumers can read both old and new versions during the overlap window; avoid breaking compatibility.
- Use an idempotent consumer keyed by `eventId` and an outbox when publishing must align with a DB commit.
- To roll back, revert to the old image digest **only after** ensuring old code can handle new events or having a drain/transform plan.

### 16.3. Self-Check Questions

1. Why shouldn't you build separate artifacts per environment with passwords embedded in the JAR?
2. Does `SPRING_RABBITMQ_HOST=localhost` inside a Kubernetes Pod reach a RabbitMQ service/external broker?
3. Do environment variables inside a Kubernetes Pod update automatically when a ConfigMap is edited?
4. What problem does `spring.config.import=configtree:/run/secrets/...` solve?
5. When `spring.rabbitmq.addresses` is set, why might editing `host`/`port` have no effect?
6. Why is `RabbitAdmin` auto-declaration not a safe strategy for all queue-argument migrations?
7. When a queue already exists, will reconnecting resolve `406 PRECONDITION_FAILED`?
8. Why shouldn't RabbitMQ be included in `livenessProbe` even though the app needs RabbitMQ to do its job?
9. If a pod is killed after a DB commit but before sending the consumer ACK, what happens?
10. Why is `kubectl rollout undo` insufficient to roll back an event-schema or topology migration?
11. If a publisher receives a confirm ACK while `basic.return` occurred, what outcome should the producer record?
12. Should a Deployment with `maxSurge=1` budget RabbitMQ connections for steady-state replicas or peak replicas?

## 17. Pre- and Post-Release Checklist

### Before Deployment

- [ ] Artifact has a version/digest, is tested and scanned; image contains no credentials or private keys.
- [ ] Correct `SPRING_PROFILES_ACTIVE`, `RABBITMQ_ADDRESSES`, vhost/user, and TLS material are configured.
- [ ] Trust store is securely managed; certificate SAN matches actual hostname, `verify-hostname=true`.
- [ ] Broker permissions and connection/channel quotas have headroom for rolling deployment.
- [ ] Topology/policies are compatible; queues/DLX/DLQ have no missing bindings and no unauthorized immutable argument changes.
- [ ] Integration tests cover routing, confirms/returns, idempotency, retries, dead-lettering, and restarts.
- [ ] Event schema backward/forward compatibility is verified for the rollback window.
- [ ] Runbook and on-call owners are identified for deployment, broker, database, and message contracts.

### After Deployment

- [ ] Readiness/liveness reflect the operational contract; no restart loops.
- [ ] Connection/channel/consumer counts match expectations on the broker/vhost.
- [ ] Publisher confirms/returns and error/timeout rates are stable.
- [ ] Queue ready/unacked counts, retry/DLQ depth/age, and handler latency stay within baseline/SLO.
- [ ] Canary event is processed by a consumer and committed to the database exactly once.
- [ ] No repeated `403/404/406` errors, TLS handshake/certificate errors, or blocked connections.
- [ ] Secrets/config versions on new Pods match target versions; old pods terminated per policy.
- [ ] Image digest, config version, topology version, and smoke test results are recorded for audit/rollback.

## 18. Key Takeaways and Official References

A production-ready Spring AMQP application requires far more than "putting a JAR on a server." You need **immutable artifacts, environment-specific configuration, secure secrets/TLS, versioned topology, least-privilege permissions, graceful shutdown, and end-to-end observability**. Docker/Buildpacks solve packaging; Spring Boot profiles/env/configtree solve configuration; RabbitMQ definitions/policies and Spring `RabbitAdmin` each have distinct roles; Kubernetes orchestrates rollouts but does not guarantee exactly-once business message processing.

**Practical rules:** Build **once**, deploy the **same artifact**, vary only **runtime config**, always know **who owns topology**, test **failure modes**, and verify **business outcomes** after rollout. When a connection drops, publisher outcomes can be UNKNOWN and unacked deliveries may redeliver; idempotency, outbox, confirms, DLQs, and reconciliation remain the foundation of reliability.

**Official versioned references:**

- Spring Boot 3.5 — Externalized Configuration, profiles, and configtree: https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html
- Spring Boot 3.5 — Packaging OCI Images with Maven Buildpacks: https://docs.spring.io/spring-boot/3.5/maven-plugin/build-image.html
- Spring Boot 3.5 — RabbitMQ / AMQP 0-9-1: https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html
- Spring Boot 3.5 — Common Application Properties (`spring.rabbitmq.*`): https://docs.spring.io/spring-boot/3.5/appendix/application-properties/
- Spring Boot 3.5 — Actuator, Kubernetes Probes, and External Dependencies: https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html
- Spring Boot — SSL Bundles: https://docs.spring.io/spring-boot/reference/features/ssl.html
- Spring AMQP — Connection and Resource Management: https://docs.spring.io/spring-amqp/reference/amqp/connections.html
- Spring AMQP — Listener Container Configuration (`shutdownTimeout`, missingQueuesFatal, prefetch): https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring AMQP — Publisher Confirms, Returns, and RabbitTemplate: https://docs.spring.io/spring-amqp/reference/amqp/template.html
- RabbitMQ — Production Deployment Guidelines: https://www.rabbitmq.com/docs/production-checklist
- RabbitMQ — Definition Import and Export: https://www.rabbitmq.com/docs/definitions
- RabbitMQ — Policies: https://www.rabbitmq.com/docs/policies
- RabbitMQ — Dead Letter Exchanges: https://www.rabbitmq.com/docs/dlx
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- Kubernetes — ConfigMaps, Secrets, and Deployment: https://kubernetes.io/docs/concepts/configuration/configmap/ ; https://kubernetes.io/docs/concepts/configuration/secret/ ; https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
