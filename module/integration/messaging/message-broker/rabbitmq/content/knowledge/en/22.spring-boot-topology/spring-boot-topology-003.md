# Configuring spring.rabbitmq by Runtime Environment

A Spring Boot application that sends orders through RabbitMQ can run on a developer's laptop, in CI integration tests, in staging, and in production Kubernetes. **The Java business code should remain identical**, yet broker addresses, virtual hosts, permissions, TLS, consumer counts, publisher confirms, retries, and health checks must adapt appropriately to each environment.

If you only write `spring.rabbitmq.host: localhost` and deploy the container to Kubernetes, `localhost` points to **the application container itself**, not the RabbitMQ Service. Conversely, if you copy `application-prod.yml` verbatim onto a personal workstation, the app might accidentally connect to the live broker, auto-declare queues, or consume production messages. That is an **environment configuration** mistake with business impact, not a bug in `RabbitTemplate`.

This lesson belongs to the **Spring Boot and topology** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module as a whole focuses on building asynchronous messaging systems—covering exchanges, queues, bindings, routing, publishing/consuming with Java or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. This installment centers on **Spring Boot externalized configuration for RabbitMQ AMQP 0-9-1**, separating per-environment configuration, and verifying key invariants before emitting real messages.

> **Version scope:** core property names were cross-checked against current Spring Boot 4.2 and Spring AMQP documentation at the time of writing (28/11/2026). Spring Boot 3.x has differences in dependencies/starters and some properties; always verify against your project's exact version. Hostnames, accounts, timeouts, and load parameters in this lesson are **illustrative environment examples**, not mandatory defaults or benchmark results.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the **exact namespace and dependency** for RabbitMQ AMQP 0-9-1, distinguishing them from `spring.amqp.rabbitmq.*` for AMQP 1.0 and `spring.rabbitmq.stream.*`.
2. Configure `host`/`port` or `addresses`, `username`, `password`, and `virtual-host`, and understand precisely which fields are ignored when `addresses` is set.
3. Design `application.yml`, `application-local.yml`, `application-test.yml`, `application-staging.yml`, and `application-prod.yml` using Spring profiles and externalized configuration.
4. Use environment variables, command-line options, config trees, Kubernetes Secrets/ConfigMaps, and credential rotation without committing passwords or certificates to Git.
5. Configure TLS properly via `spring.rabbitmq.ssl.*` and Spring Boot SSL bundles; avoid disabling hostname/certificate validation.
6. Distinguish connection timeout, heartbeat, channel caching, and concurrency/prefetch; design backpressure that does not overload the broker.
7. Enable **publisher confirms + publisher returns + mandatory publishing** without confusing broker confirmation with consumer commit.
8. Configure listener ACK modes, retries, DLX, and transient/permanent error handling without creating hot requeue loops or dropping messages.
9. Provision and verify topology in a controlled way, separating local/test auto-declaration from production deployments.
10. Write integration tests with an isolated broker, verify effective configuration, readiness, and rollout/rollback procedures.

## 2. Identifying the Protocol Before Filling Out Properties

Spring Boot now supports multiple AMQP integration paths. Similar-looking names are **not interchangeable**.

| Protocol / client | Configuration namespace | Representative APIs | Purpose |
| --- | --- | --- | --- |
| **RabbitMQ AMQP 0-9-1** | `spring.rabbitmq.*` | `RabbitTemplate`, `@RabbitListener`, `CachingConnectionFactory` | Primary scope of this lesson: exchanges/queues, ACK/NACK, confirms, DLX |
| **RabbitMQ AMQP 1.0** | `spring.amqp.rabbitmq.*` in Spring Boot 4.x | `RabbitAmqpTemplate` and corresponding AMQP 1.0 client | Different protocol; does not reuse 0-9-1 configuration verbatim |
| **Broker-agnostic AMQP 1.0** | `spring.amqp.*` | `AmqpClient` | Multi-broker AMQP 1.0 integration |
| **Native RabbitMQ Stream Protocol** | `spring.rabbitmq.stream.*` with Stream beans | `RabbitStreamTemplate`, `StreamListenerContainer` | Stream protocol/offsets, not 0-9-1 ACK/prefetch |

**Spring Boot 4.x:** the starter for AMQP 0-9-1 is named `spring-boot-starter-rabbitmq`. **Spring Boot 3.x:** the familiar starter is `spring-boot-starter-amqp`. The two naming conventions across major versions cannot be treated as interchangeable across every build. In this lesson, Java examples use Spring AMQP `RabbitTemplate`/`@RabbitListener`, not the new AMQP 1.0 `RabbitAmqpTemplate`.

Maven example for Spring Boot **4.x**, assuming an appropriate parent/BOM is already configured:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

For Boot 3.x projects, swap in the RabbitMQ starter for that exact release. Do not pin a Spring AMQP version differing from the BOM, which can cause `RabbitProperties`/auto-configuration mismatches.

## 3. Configuration Map for `spring.rabbitmq`

Key groups for an event-producing/consuming service:

| Property | Purpose | Pitfall |
| --- | --- | --- |
| `spring.rabbitmq.host` / `port` | Single endpoint | **Ignored** when `addresses` is set |
| `spring.rabbitmq.addresses` | List of broker endpoints or URIs | Must understand TLS, permissions/vhost, client address selection, and LB behavior |
| `spring.rabbitmq.username` / `password` | AMQP credentials | Never store plaintext secrets in source control |
| `spring.rabbitmq.virtual-host` | Logical vhost holding exchanges/queues/bindings | Wrong vhost looks like "queue does not exist" |
| `spring.rabbitmq.connection-timeout` | Time limit to open TCP connection | Not the publisher confirm timeout |
| `spring.rabbitmq.requested-heartbeat` | Requested AMQP heartbeat interval/timeout | Not retry interval or socket reconnect |
| `spring.rabbitmq.ssl.enabled` | Enables TLS | `amqps://` may auto-enable; trust/hostname validation still required |
| `spring.rabbitmq.ssl.bundle` | Spring Boot SSL bundle name for RabbitMQ | Bundle must exist and certificates must be valid |
| `spring.rabbitmq.publisher-confirm-type` | Publisher confirms | Use `correlated` when mapping confirms back to event IDs |
| `spring.rabbitmq.publisher-returns` | Enables returned messages | Requires `template.mandatory=true` to catch unroutables |
| `spring.rabbitmq.template.mandatory` | Sends the mandatory flag | Not a business delivery guarantee |
| `spring.rabbitmq.template.retry.*` | Retry at the send/template layer | Send outcome can be UNKNOWN; blind retries cause duplicates |
| `spring.rabbitmq.listener.simple.acknowledge-mode` | Listener container `auto`/`manual`/`none` | `auto` is NOT AMQP `autoAck=true` |
| `spring.rabbitmq.listener.simple.prefetch` | Unacked deliveries per consumer | `instances × concurrency × prefetch` can overload consumers |
| `spring.rabbitmq.listener.simple.concurrency` | Minimum consumer threads | Higher concurrency can reorder business commits |
| `spring.rabbitmq.listener.simple.max-concurrency` | Scale cap per single instance | Does not account for total pods |
| `spring.rabbitmq.listener.simple.default-requeue-rejected` | Default requeue when listener fails | `true` plus a poison message creates a tight loop |
| `spring.rabbitmq.listener.simple.retry.*` | In-process listener retry policies | **Not** a durable broker-side delayed retry |
| `spring.rabbitmq.cache.channel.size` | Channels kept in cache | Not by default a hard max channel cap |
| `spring.rabbitmq.cache.channel.checkout-timeout` | Wait for channel when cache is capped | At `0`, creates new channels instead of blocking |
| `spring.rabbitmq.dynamic` | Whether Boot creates `AmqpAdmin` | Does not guarantee all topology beans are declared at startup |

For **actual defaults**, consult the [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/) for your version. Many defaults come from Spring AMQP/client choices and should not be inferred from lesson snippets.

## 4. Environment Configuration Architecture

```mermaid
flowchart LR
    SRC["Same artifact/JAR + Java code"] --> BOOT["Spring Boot config resolution"]
    BASE["application.yml / common defaults"] --> BOOT
    PROFILES["local | test | staging | prod profile"] --> BOOT
    SECRETS["Environment / K8s Secret / configtree"] --> BOOT
    BOOT --> CFG["RabbitProperties + CachingConnectionFactory"]
    CFG --> LOCAL[("Local RabbitMQ (dev)")]
    CFG --> TEST[("Isolated broker (CI test)")]
    CFG --> STAGE[("Staging vhost/cluster")]
    CFG --> PROD[("Production HA cluster + TLS")]
```

A recommended layout:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-prod.yml

src/test/resources/
  application-test.yml

Runtime:
  SPRING_PROFILES_ACTIVE=prod
  SPRING_RABBITMQ_ADDRESSES=amqps://...
  SPRING_RABBITMQ_USERNAME=orders_app
  SPRING_RABBITMQ_PASSWORD=<secret-value-from-secret-manager>
  SPRING_RABBITMQ_VIRTUALHOST=/orders-prod
```

**Never place real secrets inside `application-prod.yml`.** Profile files should describe structure and policy (TLS, concurrency, heartbeat, topology), while sensitive or variable endpoints and credentials come through **trusted runtime configuration**.

## 5. Spring Profiles and Precedence: Which Value Wins?

Spring Boot supports `application.yml`, `application-{profile}.yml`, environment variables, command-line arguments, `@ConfigurationProperties`, `spring.config.import`, and several other property sources. When the same key appears in multiple sources, **the higher-precedence source** wins. In typical setups:

```text
application.yml inside JAR
    <
application-prod.yml inside JAR
    <
application.yml / application-prod.yml at an external location
    <
OS environment variable
    <
command-line --spring.rabbitmq.* (in common configurations)
```

This diagram shows **a slice of precedence order**, not an exhaustive list of every source such as `SPRING_APPLICATION_JSON`, system properties, test properties, and DevTools. When in doubt, consult [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) and inspect effective properties **with secrets masked**.

### Activating a Profile

```bash
# Linux/macOS: specify local profile on a developer machine
export SPRING_PROFILES_ACTIVE=local

# A separate process invocation (example):
java -jar orders-service.jar --spring.profiles.active=staging
```

Do not commit a hardcoded `spring.profiles.active: prod` in an artifact shared across environments. **Profiles are selected at the deployment boundary.** If multiple profiles are active, ordering and merge rules affect the outcome; stick to a single primary environment profile (`local`/`test`/`staging`/`prod`), with any capability profiles following clear contracts.

### Relaxed Binding of Environment Variables

| YAML property | Common environment variable |
| --- | --- |
| `spring.rabbitmq.host` | `SPRING_RABBITMQ_HOST` |
| `spring.rabbitmq.port` | `SPRING_RABBITMQ_PORT` |
| `spring.rabbitmq.addresses` | `SPRING_RABBITMQ_ADDRESSES` |
| `spring.rabbitmq.username` | `SPRING_RABBITMQ_USERNAME` |
| `spring.rabbitmq.password` | `SPRING_RABBITMQ_PASSWORD` |
| `spring.rabbitmq.virtual-host` | `SPRING_RABBITMQ_VIRTUALHOST` |
| `spring.rabbitmq.publisher-confirm-type` | `SPRING_RABBITMQ_PUBLISHERCONFIRMTYPE` |
| `spring.rabbitmq.listener.simple.acknowledge-mode` | `SPRING_RABBITMQ_LISTENER_SIMPLE_ACKNOWLEDGEMODE` |

Spring Boot's canonical rule for environment variables is: **replace dots with underscores, drop hyphens, and uppercase**. For example, `virtual-host` → `VIRTUALHOST`, not necessarily `VIRTUAL_HOST`. Do not rely on a misspelled variable and conclude Boot "ignored the config" due to a framework bug.

### Profiles Are Not Access Control

Setting `SPRING_PROFILES_ACTIVE=prod` does not protect production by itself. **Vhosts, broker network ACLs, credentials, RBAC, and server-side permissions** must block local/test environments from connecting to production even when a developer misconfigures settings.

## 6. `application.yml`: Shared Policy Without Embedded Production Endpoints

The shared file should hold reliability/timeout defaults applicable across environments. Addresses, TLS, credentials, and topology naming are supplied per profile/runtime. An example policy:

```yaml
# application.yml — shared RabbitMQ AMQP 0-9-1 policy
spring:
  application:
    name: orders-service
  rabbitmq:
    connection-timeout: 5s
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    cache:
      channel:
        size: 25
        checkout-timeout: 5s
    template:
      mandatory: true
      retry:
        enabled: false
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
        retry:
          enabled: false

management:
  endpoint:
    health:
      probes:
        enabled: true

app:
  messaging:
    topology:
      auto-declare: false
    exchange: orders.events
    queue: orders.events.main
    routing-key: orders.created
```

`app.messaging.*` is an **application-defined namespace**; Spring Boot does not automatically treat it as RabbitMQ properties. Using it requires `@ConfigurationProperties(prefix="app.messaging")`, `@Value`, or application beans. Conversely, `spring.rabbitmq.*` is bound by auto-configuration into `RabbitProperties`.

**Manual ACK carries obligations:** `acknowledge-mode: manual` is appropriate only if **every listener using that factory properly calls ACK/NACK**. If existing `@RabbitListener` methods simply return without calling `basicAck`, use `auto` globally or override `manual` only on listeners requiring transaction/idempotency boundaries. Global manual mode does not improve reliability unless the code implements it.

**Channel cache:** when `spring.rabbitmq.cache.channel.checkout-timeout` is positive, the channel cache size caps leased channels per connection and makes callers wait when exhausted. When the timeout is `0`, Spring generally creates new channels instead of waiting. This is **not** a publisher-confirm timeout; measure channel usage before changing it.

## 7. Profile `local`: RabbitMQ in Docker, Spring Boot on Host

```yaml
# application-local.yml — developer workstation lab only
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: orders_local
    password: local-only-not-production
    virtual-host: /orders-local
    ssl:
      enabled: false
    listener:
      simple:
        prefetch: 5
        concurrency: 1
        max-concurrency: 2

app:
  messaging:
    topology:
      auto-declare: true
    exchange: orders.events.local
    queue: orders.events.local.main
    routing-key: orders.created
```

The password above is a **mock value for a local broker holding no real data**; serious projects should still inject secrets rather than committing passwords. Never reuse local credentials in staging/prod.

### Illustrative Docker Compose

```yaml
# compose.yaml — local only
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-local
    environment:
      RABBITMQ_DEFAULT_USER: orders_local
      RABBITMQ_DEFAULT_PASS: local-only-not-production
      RABBITMQ_DEFAULT_VHOST: /orders-local
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_local_data:/var/lib/rabbitmq

volumes:
  rabbitmq_local_data:
```

When Spring runs **on the host**, `localhost:5672` reaches the broker via its published port, which works. If Spring **also runs inside Compose**, `localhost` refers only to the Spring container itself; override `SPRING_RABBITMQ_HOST=rabbitmq` to use Docker service DNS. `rabbitmq` is the Compose service name, not the default cluster node name inside RabbitMQ.

```bash
# Linux/macOS host: start local broker and run app
docker compose up -d rabbitmq
SPRING_PROFILES_ACTIVE=local java -jar orders-service.jar
```

On PowerShell you can set `$env:SPRING_PROFILES_ACTIVE='local'` before invoking Java; shell variable assignment syntax is not a Spring property.

## 8. Profile `test`: Isolated Integration Tests with Testcontainers

Unit tests for converters/routers can mock `RabbitTemplate`. However, testing routing, publisher confirms, returns, DLX, or listener ACKs requires a **real broker in the test environment**.

```yaml
# src/test/resources/application-test.yml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        auto-startup: true

app:
  messaging:
    topology:
      auto-declare: true
    exchange: test.orders.events
    queue: test.orders.events.main
    routing-key: orders.created
```

Never hardcode `localhost:5672` or a staging hostname into tests. Testcontainers maps dynamic ports automatically:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class RabbitMqIntegrationTest {
    @Container
    static RabbitMQContainer broker =
            new RabbitMQContainer("rabbitmq:4-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", broker::getHost);
        registry.add("spring.rabbitmq.port", broker::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                broker::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                broker::getAdminPassword);
    }

    @Test
    void topologyCanBeDeclared() {
        // Add assertions and real publish/consume checks in the lab section.
    }
}
```

This requires Testcontainers RabbitMQ/JUnit Jupiter, Spring Boot Starter Test, and a compatible BOM; `getAdminUsername()`/`getAdminPassword()` here belong to the **test container**. On Boot versions supporting `@ServiceConnection`, you can use it instead of `@DynamicPropertySource`, but **do not mix both mechanisms without understanding precedence**. If the container fails to start, the test must **fail** rather than falling back to a staging broker.

### Preventing Tests from Touching Real Data

- CI test identities have zero credentials/ACLs to production.
- Prefix queue/exchange names with `test.` or a unique `runId`.
- Assert the effective endpoint comes from Testcontainers, not a leftover `RABBITMQ_ADDRESSES` variable on the CI worker.
- Never test DLQs by purging/deleting in a shared vhost.
- Separate integration tests from staging smoke tests; do not treat them as having the same safety level.

## 9. Profile `staging`: Production-Like Characteristics, Different Capacity

```yaml
# application-staging.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST}
    ssl:
      enabled: true
      bundle: rabbitmq-client
    listener:
      simple:
        prefetch: 10
        concurrency: 2
        max-concurrency: 4

app:
  messaging:
    topology:
      auto-declare: false
    exchange: orders.events.staging
    queue: orders.events.staging.main
    routing-key: orders.created
```

Staging should share **TLS, dedicated vhosts/credentials, and logically equivalent topology and retry/DLX**, though not necessarily identical node counts or hardware. If staging runs a single broker node to save cost, explicitly record that it cannot validate production quorum failover. The `${...}` expressions are Spring property placeholders that must be provided by the runtime and never default to hardcoded secrets.

## 10. Profile `prod`: Fail Closed When Endpoints, Secrets, or TLS Are Missing

```yaml
# application-prod.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST}
    connection-timeout: 5s
    requested-heartbeat: 30s
    ssl:
      enabled: true
      bundle: rabbitmq-client
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
      retry:
        enabled: false
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
        retry:
          enabled: false

app:
  messaging:
    topology:
      auto-declare: false
    exchange: orders.events
    queue: orders.events.main
    routing-key: orders.created
```

**Prefetch 20 and 4–8 consumers are capacity examples only**, not ready-made optimal defaults. Benchmark against actual payload sizes, business DB latency, broker resources, and total pod count. If strict per-`orderId` ordering is required, competing consumers can commit a newer version ahead of an older one unless partitioned or protected by a sequence gate.

### Illustrative Runtime Variables

```text
SPRING_PROFILES_ACTIVE=prod
RABBITMQ_ADDRESSES=amqps://rmq-0.messaging.svc.cluster.local:5671,amqps://rmq-1.messaging.svc.cluster.local:5671,amqps://rmq-2.messaging.svc.cluster.local:5671
RABBITMQ_VHOST=/orders-prod
RABBITMQ_USERNAME=orders_service
RABBITMQ_PASSWORD=<injected-by-secret-manager>
```

Never embed passwords inside `amqps://user:password@host` in manifests or logs; URIs carrying secrets easily leak through process args, metrics, and exceptions. `addresses` **takes precedence over `host`/`port`**; the latter two are ignored whenever `addresses` is configured. A list of addresses **does not mean publishing concurrently to all three brokers**: normally each connection attaches to one node/endpoint, and RabbitMQ routes to the queue leader internally.

Required placeholders with no defaults should cause the deployment to **stay unready/fail to boot completely** when credentials or endpoints are missing. Add startup config validation and health checks so the app never silently falls back to `guest@localhost` when the wrong profile is chosen.

## 11. Environment Differences Matrix

| Aspect | Local | CI integration test | Staging | Production |
| --- | --- | --- | --- | --- |
| RabbitMQ | Single-node Docker | Ephemeral Testcontainers | Dedicated cluster | HA cluster |
| Endpoint | `localhost` if app runs on host | Dynamic mapped port | Dedicated DNS/addresses | DNS/LB or node address list |
| Credentials | Local only | Container-scoped | Staging secret | Production secret, rotated |
| Vhost | `/orders-local` | Test-only vhost | `/orders-staging` | `/orders-prod` |
| TLS | May be off on loopback lab | Per test scenario | Enabled | Mandatory |
| Topology | May auto-declare | Test-declared | IaC / pre-provisioned | IaC / pre-provisioned |
| Prefetch / concurrency | Low | 1/1 for deterministic tests | Production-like | Tuned by benchmark / SLO |
| Confirms / returns | Enabled to inspect failures | Tested thoroughly | Enabled | Enabled for critical events |
| DLX / retry | Synthetic | Poison/recovery tested | Matches production contract | Bounded retry / runbook |
| Data | Dummy | Synthetic | Sanitized | Real data |

The goal is **keeping the business contract identical** while tuning limits and topology to each environment's failure budget. Staging does not prove production HA if the staging broker has fewer nodes.

## 12. TLS: `amqp://`, `amqps://`, and SSL Bundles

AMQP 0-9-1 commonly uses unencrypted TCP **5672** and TLS **5671** when the broker exposes a secure listener. Spring Boot can auto-detect TLS when `spring.rabbitmq.addresses` uses the `amqps://` scheme. For production, declare explicitly:

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

**TLS does not create trust automatically.** You must configure a valid truststore/CA and ensure the hostname in the broker certificate matches the DNS hostname the client connects to. If a node certificate only lists `rmq-0.example.internal` while clients connect via `rabbitmq.example.internal` missing from its SAN, TLS hostname verification can fail even though the CA is trusted.

### PEM Bundle from Secret-Mounted CA

```yaml
# application-staging.yml or application-prod.yml
spring:
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
  rabbitmq:
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

`/etc/ssl/rabbitmq/ca.pem` must be mounted into the container with appropriate permissions. A CA certificate file **is not a private key**: the public CA certificate may come from a ConfigMap or Secret per policy, while any client private key must come from a Secret.

### When RabbitMQ Requires Mutual TLS (mTLS)

```yaml
spring:
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
          keystore:
            certificate: file:/etc/ssl/rabbitmq/client.crt
            private-key: file:/etc/ssl/rabbitmq/client.key
  rabbitmq:
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

A client certificate is used when the server authenticates clients via mTLS; **it does not automatically remove `username/password`**. RabbitMQ can use the `EXTERNAL` auth mechanism/x509 mapping if configured on the broker; never drop credentials without verifying the auth mechanism and vhost permissions.

### Avoid Arbitrarily Mixing Legacy Options

Spring Boot also has `spring.rabbitmq.ssl.trust-store`, `key-store`, password/type, and `validate-server-certificate`. In releases supporting SSL bundles, stick to **one consistent mechanism** instead of mixing `ssl.bundle` with legacy path/store properties expecting undocumented merge behavior. **Never disable server certificate or hostname verification just to make production "connect".**

### TLS Verification Checklist

1. Port 5671 broker listener actually exists and Service/Kubernetes NetworkPolicy permits traffic.
2. Environment-appropriate CA is trusted; certificates are not expired.
3. SAN covers the actual DNS endpoint, including any LB/Service address.
4. TLS protocols/ciphers conform to policy (coordinated across bundle/client/server).
5. Client private key (if using mTLS) is mounted with least-privilege file permissions.
6. Negative tests fail on wrong CA, wrong hostname, and expired certificates; **do not count a handshake with verification turned off as passing**.

## 13. Secrets and ConfigMaps: Injecting Without Leaking Passwords

Two common patterns:

**Pattern 1: Inject environment variables** from an existing Secret (suits simpler configurations):

```yaml
# Fragment of a Kubernetes Deployment, illustrative only.
spec:
  template:
    spec:
      containers:
        - name: orders-service
          image: registry.example.invalid/orders-service:<pinned-version>
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: RABBITMQ_ADDRESSES
              valueFrom:
                configMapKeyRef:
                  name: orders-messaging-config
                  key: addresses
            - name: RABBITMQ_VHOST
              valueFrom:
                configMapKeyRef:
                  name: orders-messaging-config
                  key: vhost
            - name: RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-rabbitmq-credentials
                  key: username
            - name: RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-rabbitmq-credentials
                  key: password
          volumeMounts:
            - name: rabbitmq-tls
              mountPath: /etc/ssl/rabbitmq
              readOnly: true
      volumes:
        - name: rabbitmq-tls
          secret:
            secretName: orders-rabbitmq-tls
```

This is **not a complete Deployment manifest** (missing metadata/selectors/resources/probes, etc.), and the Secrets/ConfigMaps must be provisioned securely. `image: registry.example.invalid` is merely a placeholder. In Kubernetes, env vars sourced from Secrets normally **do not update inside a running process when the Secret changes**; rotation/rollout and verifying new connections are required.

**Pattern 2: Mount a config tree** so Spring Boot reads secrets as properties. For example, the container holds files:

```text
/etc/app/rabbitmq/
  spring.rabbitmq.username
  spring.rabbitmq.password
  spring.rabbitmq.virtual-host
```

Each file contains **one value** for its property. In configuration:

```yaml
spring:
  config:
    import: "configtree:/etc/app/rabbitmq/"
```

Do not add `optional:` in production if **a missing secret must fail startup**. `optional:` is convenient in local dev yet dangerous if it masks a required Secret. Config tree filenames may include dots; Spring Boot binds them directly to `spring.rabbitmq.username`, etc.

### Which Config Source Actually Wins?

If `application-prod.yml` defines `spring.rabbitmq.username`, configtree also supplies username, and OS env sets `SPRING_RABBITMQ_USERNAME`, the winner follows Spring Boot's **PropertySource order** (typically env overrides config data). Never assume a Secret file "automatically beats every source." **Inspect effective configuration with secrets masked** and eliminate unintended overrides.

### Do Secrets Live in Memory or Logs?

Passwords still reside in JVM process memory and can be exposed via heap dumps, environment/debug dumps, or Actuator if misconfigured. Never log the full `Environment` or `RabbitProperties`. Restrict access to `/actuator/env` and `/actuator/configprops` and keep secrets masked; never expose them publicly just to debug a connection.

## 14. `addresses`, Host/Port, and Vhost: Precedence Rules

### Single Broker via Host/Port

```yaml
spring:
  rabbitmq:
    host: rmq-local
    port: 5672
    username: app_local
    password: local-only
    virtual-host: /orders-local
```

### Cluster Endpoints via `addresses`

```yaml
spring:
  rabbitmq:
    addresses: "amqps://rmq-a.internal:5671,amqps://rmq-b.internal:5671"
    username: app_service
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

If both `host: localhost` and `addresses: amqps://rmq-a...` are present, per [Spring Boot RabbitMQ application properties](https://docs.spring.io/spring-boot/appendix/application-properties/), **`host/port` are ignored**. When runtime config appears to "refuse to change HOST," check whether `SPRING_RABBITMQ_ADDRESSES` is still set in the environment.

### URIs with Vhost or Credentials

A RabbitMQ URI like `amqp://user:pass@host:5672/%2Forders` can carry username/password/vhost inside the URI depending on client parsing. Combining a URI **containing authentication/vhost** with separate properties can yield non-obvious precedence across client/Boot versions. Practical rules:

- Use **`addresses` without embedded credentials/vhost** and specify `username`, `password`, and `virtual-host` separately; or
- If your organization uses full URIs from a secret manager, treat **the entire URI as a single unified secret** without mixing separate auth/vhost properties from other sources.

Never pass a URI containing a password on the command line where it leaks in process lists/logs. For `/` inside a vhost name, percent-encode it when placed in the **URI path**; when using the `virtual-host: /orders-prod` property, supply the exact vhost string as declared on the broker.

### Virtual Hosts Provide Logical Isolation, Not Cluster Failover

Two queues with the same name `orders.events.main` can exist independently in `/orders-staging` and `/orders-prod`; wrong permissions/vhost can cause the application to:

1. Receive `ACCESS_REFUSED` despite valid username/password;
2. See `NOT_FOUND` for an exchange/queue believed to exist;
3. Accidentally declare new topology inside the wrong vhost when the role holds `configure` permission.

Always verify the **(broker cluster, vhost)** pair before concluding topology is missing.

## 15. Connection Timeout, Heartbeat, and Reconnect

These are three distinct mechanisms:

| Parameter / mechanism | Purpose | Does not replace |
| --- | --- | --- |
| `connection-timeout` | Wait for initial TCP connection | Broker confirm timeout or business request timeout |
| `requested-heartbeat` | Detect dead TCP peers via AMQP heartbeats | Reconnect/backoff policy or network routing |
| Connection recovery | Client/Spring reconnects when TCP drops | Guaranteed retry of every published-but-unconfirmed message |
| Application publisher confirm timeout | Limit time waiting for broker ACK/NACK | Heartbeat |
| Reply timeout (RPC) | Limit waiting for request/reply response | Publisher confirm |
| Queue delivery ACK timeout | Broker cap on how long a consumer holds unacked messages | `connection-timeout` |

Example:

```yaml
spring:
  rabbitmq:
    connection-timeout: 5s
    requested-heartbeat: 30s
    template:
      reply-timeout: 10s
```

**Do not set `requested-heartbeat: 0` "to avoid timeouts"** on production networks: disabling heartbeats delays or hinders detecting dead connections. Conversely, an overly short heartbeat on busy networks or GC pauses causes false disconnects. Tune based on measured network latency budgets rather than blindly copying lab values.

### Connection Loss Creates an `UNKNOWN` Window

A publisher calls `RabbitTemplate.convertAndSend`, the broker receives and persists the message, yet the connection drops before the publisher confirm returns to the app. `RabbitTemplate` may throw an exception or leave the confirm future incomplete; **do not infer that the broker did not receive the message**. If the application naively retries with a new event ID, it can create **two business events**.

Proper design requires:

- A persistent outbox saving `eventId` prior to publishing.
- Correlated confirms/returns, timeouts, and controlled tracking of `UNKNOWN` outcomes.
- Retrying with the **same committed `eventId`/payload**, using exponential backoff/jitter.
- Consumer idempotency and consumer ACK after business commit.

### Multiple Nodes Do Not Automatically Mean Full HA

If a cluster has three nodes yet the target queue is a classic queue on a single node, supplying three `addresses` **does not turn that queue into a quorum queue**. The client may connect to node B while the queue/data resides on node A; if A goes down, availability depends on queue type and membership. Client configuration and queue topology must be designed **together**, rather than treating `addresses` as a "no-data-loss" switch.

## 16. Configuring Topology Names via `@ConfigurationProperties`

Each environment may use different exchange/queue names. Instead of repeating string literals in `RabbitTemplate`, `@RabbitListener`, and tests, bind names via `app.messaging`.

Java 17+ example (Spring Boot 4.x requires a release-compatible JDK) using records:

```java
package example.messaging;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.messaging")
public record MessagingNames(
        String exchange,
        String queue,
        String routingKey,
        Topology topology) {

    public record Topology(boolean autoDeclare) {}
}
```

Register binding via `@EnableConfigurationProperties` in the configuration class in the next section. Production apps should use `jakarta.validation` (`@NotBlank`, `@Validated`), guard against two environments accidentally pointing to the same exchange/vhost, and enforce topology checks before serving traffic.

### Why Not Hardcode Queue Names in Listeners?

```java
// Anti-pattern: production name baked into code.
@RabbitListener(queues = "orders.events.main")
public void handle(String body) {
    // ...
}
```

Replace with:

```java
@RabbitListener(queues = "${app.messaging.queue}")
public void handle(String body) {
    // ...
}
```

`${app.messaging.queue}` is a Spring placeholder resolved at runtime; in `test`, the listener uses `test.orders.events.main`. Even so, **switching the queue name only works if the target queue already exists or is declared beforehand**; a property placeholder does not create a queue by itself.

## 17. Creating Topology in Local/Test, Never Mutating Production Arbitrarily

RabbitMQ topology is defined by:

- **Exchange**: direct/topic/fanout/headers with type/durable/auto-delete.
- **Queue**: classic/quorum/stream, durable, arguments/policies.
- **Binding**: links exchange → queue with a routing key.
- **DLX/DLQ**: failure-handling path, designed, tested, and provisioned separately.

In Spring AMQP, `RabbitAdmin` can auto-declare `Queue`/`Exchange`/`Binding` beans when a connection opens. However, **never let every production app freely alter topology**: an application deployed in the same namespace with broad `configure` permissions can redeclare an existing queue with a different type/durable/arguments and trigger `PRECONDITION_FAILED`, or create unintended topology.

### Conditional Topology Bean Driven by a Profile-Specific Property

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(MessagingNames.class)
public class MessagingTopologyConfiguration {

    @Bean
    @ConditionalOnProperty(
            prefix = "app.messaging.topology",
            name = "auto-declare",
            havingValue = "true")
    Declarables localOrTestTopology(MessagingNames names) {
        DirectExchange exchange =
                new DirectExchange(names.exchange(), true, false);
        Queue queue = QueueBuilder.durable(names.queue())
                .quorum()
                .build();
        Binding binding = BindingBuilder
                .bind(queue)
                .to(exchange)
                .with(names.routingKey());
        return new Declarables(exchange, queue, binding);
    }
}
```

**This pattern is for creating topology in local/test.** `QueueBuilder.quorum()` requires the queue type to be quorum **from its initial declaration**; if a classic queue with the same name already exists, declaration fails. A single-node local lab may have only one quorum member and **does not prove HA**. Staging/prod should use controlled provisioning (IaC, Operator, definitions import, or admin scripts) paired with contract verification code.

### `auto-declare` Is a Custom Property, Not a Boot Switch

`app.messaging.topology.auto-declare: false` **only controls the `@ConditionalOnProperty` bean above**. It **does not disable `RabbitAdmin` or prevent other topology beans in the project from being declared**. To suppress application-wide auto-declaration, consider `spring.rabbitmq.dynamic=false` to stop Boot from creating an auto-configured `AmqpAdmin`, and audit any `RabbitAdmin` beans defined directly by the app or dependencies.

```yaml
# application-prod.yml — add under spring.rabbitmq if
# the organization provisions explicitly and does not want Boot to auto-create admin
spring:
  rabbitmq:
    dynamic: false

app:
  messaging:
    topology:
      auto-declare: false
```

`dynamic=false` does not stop the application from connecting, publishing, or consuming: it primarily governs the auto-configured admin. `@RabbitListener` still needs the queue to exist and `read` permission; publishers still need a real exchange and binding.

### What Must Topology-as-Code Verify?

| Attribute | What to check | If different |
| --- | --- | --- |
| Exchange name/type/durable | Is `orders.events` direct or topic? | Redeclaring with different type → channel precondition error |
| Queue name/type/durable | Is `orders.events.main` quorum or classic? | Cannot switch type by redeclaring |
| Bindings/routing keys | Does `orders.created` route to the right queue? | Publishers can see RETURNED/unroutable messages |
| Queue policies | TTL, delivery-limit, DLX, overflow, max-length | Mismatched settings can drop or redirect messages |
| Vhost | Exact `/orders-prod` | `NOT_FOUND` / `ACCESS_REFUSED` |
| Permissions | Publisher write, consumer read, separate admin configure | Runtime should not hold cluster-wide admin rights |
| Replicas/membership | Quorum queue has expected majority and placement | Client `addresses` cannot fix queue HA |

Prefer **RabbitMQ policies** for runtime parameters that can be safely changed per documentation rather than scattering hardcoded queue `x-arguments` across multiple apps. Immutable attributes require queue migration rather than redeclaration.

## 18. Publisher Confirms + Mandatory Returns: Configuration and Limits

In `application.yml`/`application-prod.yml`, we already set:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

The three settings serve distinct purposes:

1. **Publisher confirm ACK/NACK:** the broker accepted responsibility for a publish to queues per broker/queue-type semantics; it does not mean a consumer processed it.
2. **Publisher return:** with `mandatory=true`, an exchange unable to route a message to any queue can trigger `basic.return`; the broker can still send a **confirm ACK** for publishing to the exchange.
3. **Correlation:** `CorrelationData` ties confirms/returns back to the exact event/outbox record; without correlation, you cannot safely update source obligations across concurrent sends.

### Java Sample of a Single Publish Attempt

```java
package example.messaging;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;
    private final MessagingNames names;

    public OrderPublisher(
            RabbitTemplate template, MessagingNames names) {
        this.template = template;
        this.names = names;
    }

    public enum Outcome {
        CONFIRMED_AND_ROUTED, NACKED, RETURNED, UNKNOWN
    }

    public Outcome publishOne(String eventId, String jsonBody) {
        CorrelationData correlation = new CorrelationData(eventId);

        try {
            template.convertAndSend(
                    names.exchange(),
                    names.routingKey(),
                    jsonBody.getBytes(StandardCharsets.UTF_8),
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(eventId);
                        message.getMessageProperties()
                                .setContentType("application/json");
                        message.getMessageProperties()
                                .setDeliveryMode(
                                        MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(10, TimeUnit.SECONDS);
            if (correlation.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return confirm.isAck()
                    ? Outcome.CONFIRMED_AND_ROUTED
                    : Outcome.NACKED;

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (Exception unknownOutcome) {
            // Timeout, broker disconnect, channel error...
            // Production should classify pre-publish validation.
            return Outcome.UNKNOWN;
        }
    }
}
```

This is an **illustrative single publish attempt with timeout**, excluding the database outbox/attempt journal. If `getFuture().get` times out or TCP drops, the broker may **already have received the message** while the confirm was lost: state is **UNKNOWN**, so never delete the source event. Retry with the same `eventId`/committed payload; receivers must be idempotent.

**`RETURNED` differs from `NACKED`:** RabbitMQ can confirm ACK an unroutable publish and emit `basic.return` before the ACK. Hence `confirm.isAck()` **alone is insufficient**. Also verify the **exact target binding/queue**, since a message routed to an unintended queue will not be `RETURNED`.

### Publisher Confirms Are Not a Distributed DB Transaction

```text
BEGIN DB transaction
  UPDATE order SET status='PAID'
COMMIT
RabbitTemplate.convertAndSend(OrderPaid)
// If process crashes between the two steps: business state exists, event does not.
```

For critical business events, use a **transactional outbox**:

```text
BEGIN DB transaction
  UPDATE order...
  INSERT outbox_event(eventId, payload, PENDING)
COMMIT

Relay:
  publish outbox_event with correlated confirms/returns
  mark CONFIRMED only after broker confirm and not returned
  UNKNOWN -> retry same eventId, idempotent consumer
```

**Do not enable `spring.rabbitmq.template.retry.enabled=true` and assume the system has an outbox.** Template retry can repeat an ambiguous publish attempt, causing the broker to receive two copies, and does not atomically join a database update with publishing.

## 19. Consumer ACK Mode: Choosing Explicitly by Contract

Spring AMQP listener containers offer:

| ACK mode | Behavior | When to use |
| --- | --- | --- |
| `AUTO` | Container ACKs when the listener succeeds; on exception, applies error/requeue policy | Synchronous handlers, straightforward business logic |
| `MANUAL` | Application listener explicitly calls `Channel.basicAck`/`basicNack` | When ACKs must occur precisely after a DB transaction or durable handoff |
| `NONE` | Broker treats delivery as ACKed upon dispatch (AMQP autoack) | Only when losing work on consumer crash is acceptable |

**Common trap:** Spring's `AUTO` **is not** AMQP `autoAck=true`. Spring's `NONE` is the mode that does not wait for client ACKs. In `AUTO`, if a handler returns normally before asynchronous work finishes, the container may ACK too early unless using Spring's async listener contract.

### Consumer Manual ACK After Transaction Commit

```java
package example.messaging;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrderEventsListener {
    private final IdempotentOrderHandler handler;

    public OrderEventsListener(IdempotentOrderHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
            queues = "${app.messaging.queue}",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long deliveryTag =
                message.getMessageProperties().getDeliveryTag();

        // Handler applies eventId in one DB transaction, checks
        // processed_event uniqueness and returns AFTER commit.
        handler.applyCommitted(message);

        // If ACK fails after DB commit, redelivery must be safe.
        channel.basicAck(deliveryTag, false);
    }
}
```

`IdempotentOrderHandler` is an application contract you must implement yourself, combining a **processed-event ledger + business update in the same transaction**. This snippet deliberately omits an error handler. When `applyCommitted` fails, no ACK is sent; **the container's error/recovery policy in manual mode** must be designed so messages do not stay unacked forever or enter a hot requeue loop. Throwing an unchecked exception does not by itself guarantee the message goes to a DLQ.

### Delivery Tags and Reconnect

An AMQP `deliveryTag` is **channel-scoped**, not a durable event ID. After a reconnect or leader failover, never ACK with a tag from the old channel. The broker may redeliver an event already committed in business state if the ACK was lost; because `eventId` is already recorded in the DB, the consumer treats it as a safe duplicate and ACKs the new delivery.

## 20. Prefetch, Concurrency, Workers, and Actual In-Flight Counts

With `prefetch=P`, `concurrency=C` per instance, and `pods=K`, an upper-bound estimate for potentially unacked deliveries is:

\[
\text{inflight deliveries}\ \lesssim P\times C\times K
\]

For example, `prefetch=20`, `concurrency=4`, and 6 pods:

\[
20\times4\times6=480\ \text{deliveries}
\]

At 1 MiB/message, payloads alone can occupy hundreds of MiB across the consumer fleet, excluding Java objects, decoding, business transaction contexts, and broker allocations. This is an **estimate**, not a constant: `SimpleRabbitListenerContainer` can scale up to `max-concurrency`, consumer/queue counts vary, and queues/brokers have their own policies.

### With `max-concurrency=8`

```text
6 pods x up to 8 consumers/pod x prefetch 20
= up to ~960 in-flight deliveries
```

Adding consumers helps throughput while the DB still has headroom, yet:

- Each consumer uses channel/connection resources.
- Multiple consumers on the same queue can commit business state **out of order**.
- Do not scale infinitely when downstream DB transactions or HTTP calls are the bottleneck.
- Consider Single Active Consumer or key-based partitioning when strict ordering is required.
- Setting `concurrency: 1` per pod does not restrict the entire queue to one consumer across multiple pods.

### How to Set Concurrency per Environment?

| Environment | Approach |
| --- | --- |
| Local | 1 consumer, small prefetch for clear debugging |
| CI integration | 1/1 for deterministic ACK/retry tests |
| Staging | Near-production to uncover memory/ordering issues |
| Production | Sized by throughput, p99 business commit time, DB pool, queue load, and broker health |

**Never set `prefetch=250` or `max-concurrency=50` merely because some article called them common numbers.** For large payloads, slow/long-running consumers, or strict ordering, `prefetch=1` can be appropriate; measure latency and throughput to decide.

## 21. Per-Environment Retry: Distinguishing Send Retry, Handler Retry, and Delay Queues

Properties containing the word `retry` in different places act on **different stages**:

| Layer | Configuration / mechanism | What is being retried? | Common pitfalls |
| --- | --- | --- | --- |
| **Producer template** | `spring.rabbitmq.template.retry.*` | Retrying `RabbitTemplate`'s send call | Lost confirm → retrying duplicates a message already accepted by broker |
| **Consumer listener advice** | `spring.rabbitmq.listener.simple.retry.*` | Re-executing the listener in-process | Immediate or in-JVM backoff; not a durable delay |
| **Broker requeue** | `basicNack(tag,false,true)` or container requeue | Returning message to the queue | Poison messages trigger hot requeue loops |
| **DLX/TTL delay queue** | Broker policy + retry exchanges/queues | Moving message to another queue for later processing | Retried messages can reorder; DLX transfers have failure risks |
| **App durable retry/outbox** | Application DB + scheduler | Retrying business operations with a stable ID | Must manage `UNKNOWN`/reconciliation states |

**Do not treat `spring.rabbitmq.template.retry.enabled=true` as providing exactly-once publishing.** If a publisher calls `convertAndSend` and the network disconnects after the broker accepted the message but before the confirm arrived, retrying can emit a duplicate. Event IDs, an outbox, and consumer idempotency are required.

### Example Local Test for Synchronous Handler Retry (Only with `AUTO` ACK)

```yaml
# application-test.yml — illustrates synchronous AUTO listener retry only
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        retry:
          enabled: true
          max-retries: 3
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
        default-requeue-rejected: false
```

In a production app using **MANUAL ACK**, do not copy the block above expecting the container to ACK/NACK automatically as in `AUTO`. Under manual mode, the listener author must handle the outcome of every delivery; retry interceptors/error handlers have different scoping depending on the Spring AMQP release. Test with **a controlled failing message** to verify whether the final delivery is ACKed, retained, retried, or dead-lettered.

Retry property boundaries can also change across major Boot releases. Verify `max-retries` semantics in Spring Boot 4.2's property reference (additional retries vs. total attempts) against your exact code/config; do not add numbers mentally and assume an untested business delay.

### A DLX Does Not Appear Automatically When Setting `default-requeue-rejected=false`

`default-requeue-rejected: false` can cause unhandled failures to reject messages **without requeue**. If the source queue **has no dead-letter exchange**, RabbitMQ can discard the message instead of sending it to a DLQ. Therefore:

1. Provision the source exchange/queue/binding.
2. Provision the **DLX and target DLQ** in the right vhost.
3. Configure dead-letter exchange/routing-key policy for the source queue.
4. Test the DLX → DLQ route with a synthetic poison event.
5. Monitor DLQ ready/unacked counts, dead-letter errors, retries, and retention.
6. Check source queue type: quorum queues offer at-least-once dead-lettering under specific conditions; default transfers can be at-most-once.
7. Provide a replay/idempotency runbook for the DLQ once bugs are fixed.

**Never keep `requeue=true` forever on permanent exceptions** (invalid schema, missing required field). It drives CPU/network churn and can trip quorum delivery limits/poison handling. Classify **transient** errors (DB unavailable, HTTP 503) separately from **permanent** ones (bad schema/version, forbidden payload).

### Retries Can Break Per-Entity Ordering

Suppose `OrderPaid(seq=2)` is routed to a TTL retry queue while the main consumer keeps processing `OrderShipped(seq=3)`. Without a sequence check, business state can commit 3 before 2 even though the producer published in order. Implement a **per-aggregate expected-sequence gate** or sequential/paused partition handling per contract.

## 22. How Should DLX Topology Be Provisioned in Staging/Prod?

An illustrative design:

```mermaid
flowchart LR
    P["Order outbox relay"] --> X["orders.events / direct"]
    X -->|"orders.created"| Q[("orders.events.main / quorum")]
    Q --> C["Order listener + manual ACK"]
    C -->|"ACK after business commit"| DONE[("Processed-event ledger")]
    Q -->|"Reject/dead-letter according to policy"| DX["orders.events.dlx"]
    DX --> DQ[("orders.events.failed / DLQ")]
    DQ --> OPS["Operator review + replay with same eventId"]
```

**Do not use `QueueBuilder.deadLetterExchange(...)` to hardcode every production policy** if your organization prefers changing them via RabbitMQ policies. Queue type, durable flag, and immutable arguments require careful migration. The DLX target must have an existing bound queue, valid permissions, and its own retention/replay policy; having a DLQ does not mean failures can never lose data.

In staging, run synthetic test messages:

- One valid message → ACK after DB commit, does not enter DLQ.
- One schema-error message → quarantined in the right place, no hot requeue.
- One transient DB-error message → bounded retry/backoff, not dropped.
- One duplicated retry message → idempotency guarantees one business effect.
- One unavailable DLX target → observe real source/target behavior; do not claim at-least-once unless source quorum is configured properly.

## 23. Service Accounts and RabbitMQ Permissions

RabbitMQ isolates permissions by **vhost** and permission regexes:

| Actor | `configure` | `write` | `read` | Deployment practice |
| --- | --- | --- | --- | --- |
| Publisher runtime | Minimal / none | Permitted exchanges | None on consumer queues | Dedicated identity to publish |
| Consumer runtime | Minimal / none | Certain DLX paths per broker mechanism | Permitted queues | Dedicated identity to consume |
| Topology provisioner | Only on managed names | For binding operations | For verification | GitOps / IaC / Operator |
| Local developer | Scoped to dev vhost | Dev exchanges | Dev queues | Zero access to prod |
| CI integration | Inside Testcontainers | Test vhost | Test vhost | Ephemeral credentials |

If a service both publishes and consumes, it may use **a combined identity** with both write and read, still without cluster-wide admin rights. RabbitMQ permission checks also depend on specific operations and resources (e.g., declaring bindings, publishing via DLX); test against the real topology and role.

**Avoid `guest/guest` outside loopback.** RabbitMQ restricts `guest` from remote connections by common default; never open `guest` remotely just to fix an auth failure.

### Are Vhost and Naming Enough to Isolate Environments?

No. Vhosts create logical isolation inside a broker, yet **the same cluster still shares CPU, disk, memory, and network**. Staging and production require separate failure domains/clusters if load tests must not impact each other. Never run a load test that fills a shared cluster's disk simply because two environments sit in different vhosts.

### Credential Rotation

1. Create new credentials in the broker/secret manager before revoking old ones.
2. Update Secret/configtree/credential provider and perform a rolling restart or client-supported credential refresh.
3. Verify new TCP connections authenticate to the right vhost with TLS.
4. Monitor `ACCESS_REFUSED` and reconnect errors.
5. Revoke old credentials only after all clients have migrated.
6. On suspected leak, follow security incident response; never log raw passwords to stdout for debugging.

**Updating an env var or Secret does not automatically switch an already-open AMQP connection to new credentials.** Plan reconnect/rotation explicitly.

## 24. Validation: Fail Fast When Production Config Is Missing or Mispointed

A production application should refuse readiness if:

- The active profile is not in the allowed list.
- Required `RABBITMQ_ADDRESSES` or vhost is blank.
- The TLS bundle fails to load, or hostname/certificate verification fails.
- Credentials are missing or lack access to the vhost.
- Critical exchanges/queues/bindings do not exist, have the wrong queue type, or lack quorum majority.
- The consumer lacks required idempotency/retry/DLQ policy per contract.

**Do not put all assertions in a Java `ApplicationRunner` assuming it blocks connections from the start**: auto-configured beans and listeners can open connections before runners execute. Validation must combine deployment checks, required properties, bean configuration, and startup/health verification before accepting traffic.

### Example Guard During Bean Creation

```java
package example.messaging;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingSafetyConfiguration {

    @Bean
    MessagingSafetyGuard messagingSafetyGuard(
            @Value("${app.messaging.exchange}") String exchange,
            @Value("${app.messaging.queue}") String queue) {
        if (exchange.isBlank() || queue.isBlank()) {
            throw new IllegalStateException(
                    "Missing required messaging topology names");
        }
        return new MessagingSafetyGuard(exchange, queue);
    }

    public record MessagingSafetyGuard(
            String exchange, String queue) {}
}
```

This pattern checks only **custom topology names**, not TLS or broker credentials; supplement it with deployment checks and integration tests. In production, use `@Validated`/`@NotBlank` on `@ConfigurationProperties` with an appropriate validation starter. Never dump all of `RabbitProperties` to logs just to inspect passwords.

## 25. Actuator Health, Readiness, Liveness, and RabbitMQ Availability

With Spring Boot Actuator on the classpath and matching RabbitMQ infrastructure, Spring Boot can auto-configure a `rabbit` health indicator to probe the broker connection. That is useful, provided you understand its scope:

- **Rabbit health = UP:** the app can reach a broker per the probe; **it does not prove target exchanges/bindings/queues exist**, that queues have quorum, or that publisher events are confirmed.
- **Liveness:** whether the process is alive and can self-recover; **should not depend directly on RabbitMQ**, because a broker outage could make Kubernetes restart every pod and worsen the incident.
- **Readiness:** whether the service is ready to serve requests/work per contract; may depend on RabbitMQ if the request path has no buffer/outbox.
- **Business readiness:** outbox backlog, DLQ depth, consumer processing lag, queue membership, and downstream DB health can matter far more than a bare TCP connection.

### Example Actuator Configuration

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus

spring:
  rabbitmq:
    template:
      observation-enabled: true
    listener:
      simple:
        observation-enabled: true
```

Exporting Prometheus metrics requires the appropriate Micrometer Prometheus registry dependency. Restrict `/actuator/prometheus` with authentication/network controls rather than exposing all Actuator endpoints to the Internet.

### Should `rabbit` Be Added to the Readiness Group?

If the service cannot serve requests when RabbitMQ is unreachable, you can explicitly declare:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,rabbit
```

**This is an application decision, not a universal rule.** If the service writes to a transactional outbox and can accept requests even during a temporary RabbitMQ outage, putting `rabbit` into readiness pulls pods out of rotation right when they are still able to persist requests durably. Instead, monitor outbox backlog and fail business-specific endpoints only past a hard threshold. Never put `rabbit` into **liveness**, to prevent restart storms during cluster-wide outages.

### Startup Topology Validation Is Not Health

A `RabbitHealthIndicator` reporting `UP` does not prove:

1. Exchange `orders.events` has the right type (`direct` vs. `topic`).
2. Queue `orders.events.main` is quorum and holds majority.
3. Binding `orders.created` routes to the right queue.
4. Publishers hold permissions to publish and receive confirms.
5. Consumers hold read permission and have active listeners.
6. DLX, retry queues, and failed queues work properly.

Those checks belong in integration tests or a **pre-deployment topology validator** using an appropriately privileged account. Do not let every production pod mutate topology just to validate it.

## 26. Metrics and Logs Must Be Measured Together

| Goal | Observation source | Meaning |
| --- | --- | --- |
| Connection / reconnect | Spring/`CachingConnectionFactory` logs + RabbitMQ Management | Detects node/endpoint network issues |
| Current / open / closed channels | RabbitMQ metrics | Channel churn from undersized cache or leaks |
| Publisher confirms ACK/NACK | Application correlation ledger | Event accepted / not accepted broker-side |
| Returned messages | `RabbitTemplate` `ReturnsCallback`/`CorrelationData` | Exchange could not route message |
| Publisher outcome `UNKNOWN` | Application outbox | Timeout/disconnect requiring retry/reconciliation |
| Queue `ready` / `unacked` | RabbitMQ metrics | Backlog and in-flight consumer work |
| Consumer count | RabbitMQ queues | Listeners disconnected or mis-scaled |
| Consumer ACK / reject / redelivery | RabbitMQ + app metrics | Retry storms / duplicate deliveries |
| Listener processing latency | Micrometer / Observation | P95/P99 business commit duration |
| DB transaction errors | Application DB metrics | Downstream bottleneck |
| Oldest pending outbox event | Outbox DB | Oldest unpublished obligation |
| DLQ size / oldest age | Broker DLQ + app/runbook | Unhandled poison/failed events |
| Quorum members / leader | RabbitMQ CLI / management | Actual queue HA, not just cluster node count |
| TLS certificate validity | SSL health / secret monitor | Prevents outages from expired certs |

**Never put high-cardinality fields like `eventId`, `orderId`, or `tenantId` into Prometheus labels.** Send them to logs/traces/audit stores with masking, retention, and access controls. Never log full `RabbitProperties`, URIs with passwords, or message bodies containing PII just to debug a connection.

### Giving Connections Meaningful Names

Spring Boot/Spring AMQP can use `ConnectionNameStrategy` to name AMQP connections, making deployments/pods easy to tell apart. Example:

```java
import org.springframework.amqp.rabbit.connection.ConnectionNameStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitConnectionNaming {
    @Bean
    ConnectionNameStrategy connectionNameStrategy() {
        String deployment = System.getenv()
                .getOrDefault("DEPLOYMENT_NAME", "orders-service");
        String instance = System.getenv()
                .getOrDefault("HOSTNAME", "local");
        return factory -> deployment + "/" + instance;
    }
}
```

Connection names aid observability; **never treat them as security principals**. Bound string length and avoid PII; across multiple pods, aim for names that are reasonably unique and stable.

## 27. Troubleshooting: One YAML Can Cause Many Similar-Looking Errors

| Symptom | Common cause | Check and resolution |
| --- | --- | --- |
| `Connection refused localhost:5672` in Kubernetes | Default host / local config, no broker inside pod | Check active profile, effective `addresses`, and Service DNS |
| `UnknownHostException: rabbitmq` on host | Using Docker Compose service DNS outside the Compose network | On host use published `localhost` port; inside Compose use `rabbitmq` |
| `ACCESS_REFUSED` | Wrong username/password/vhost/permissions | Verify credential secret and permissions on the vhost |
| `NOT_FOUND - no exchange` | Wrong vhost, unprovisioned topology, wrong environment name | Check cluster/vhost, exchange name/type |
| `PRECONDITION_FAILED inequivalent arg` | Redeclaring queue with different type/durable/arguments | Never fix a queue via redeclare; plan a migration |
| TLS handshake fails | Wrong CA, expired certificate, hostname mismatch | Check SSL bundle, SAN, trust path, listener |
| Changed `spring.rabbitmq.host` yet app still connects to old node | `addresses` overrides `host`/`port` | Search for `SPRING_RABBITMQ_ADDRESSES` and active property sources |
| Publisher ACK yet consumer sees nothing | Wrong queue/binding, consumer down, backlog, wrong vhost | Check mandatory returns + live bindings + queue status |
| Publisher gets ACK yet message was unroutable | `mandatory=false` or returned messages unchecked | Enable `mandatory`, returns, and correlate results |
| Messages continuously redeliver | Exception + `requeue=true` / missing DLQ / missing retry budget | Separate permanent vs. transient errors; bound retries |
| Messages disappear after error | Reject/no-requeue without DLX, or TTL/overflow | Check source policies, DLX, and failed queue |
| `messages_unacknowledged` grows forever | Manual ACK enabled without calling ACK in listener | Check ACK mode, listener execution, and delivery tags |
| Consumer DB exhausts connection pool | Too many `pods × concurrency/prefetch` | Reduce concurrency/rate; inspect DB pool |
| Unacked messages spike after deploy | Consumer latency or ACK exceptions | Check DB timeouts, manual ACK, channel recovery |
| Test app unexpectedly reads production | Leaked `ADDRESSES` env var or wrong profile | Enforce CI isolation and assert Testcontainers endpoint |
| One RabbitMQ node goes down and publishing fails | Client hardcoded single node, or queue lost quorum | Check `addresses`/recovery + per-queue quorum health |
| Actuator `rabbit` UP yet publish fails | Health probe does not check exchange/binding/permissions | Add synthetic routed publish + topology validator |
| Password rotated yet pod reports auth failure | Pod still holds old env/connection | Rolling restart / refresh credentials; verify new connections |
| Config worked on Boot 3 yet fails on Boot 4 | Starter/namespace/property API changed | Pin version and read release-specific migration notes |

### Avoid Dangerous "Quick Fixes"

- Never set `spring.rabbitmq.ssl.validate-server-certificate=false` to skip TLS verification in production.
- Never open `guest` remotely or grant cluster/vhost admin rights just to test one listener.
- Never `purge` queues/DLQs to zero out message counts without reconciliation.
- Never set `default-requeue-rejected: false` while leaving DLX unconfigured.
- Never raise `prefetch` and `concurrency` when the downstream DB is already saturated.
- Never redeclare a classic queue as quorum under the same name.
- Never disable publisher confirms to cut latency and still claim durability SLOs.
- Never let test, staging, and prod share a vhost or credentials.

## 28. Config Review and Rollout for a New Environment

**Step 1 — Classify the environment:** local, test, staging, or prod; identify broker cluster, vhost, failure domains, data classification, and compliance requirements.

**Step 2 — Prepare the broker:** provision vhosts, accounts, permissions, TLS, exchanges/queues/bindings, DLX, and queue policies via an authorized administrative process; verify queue types and replication.

**Step 3 — Deploy Secrets/Configs:** inject endpoints, SSL bundles, usernames/passwords, active profile, and topology names into the right namespaces. Do not log sensitive values.

**Step 4 — Validate effective config:** confirm `spring.rabbitmq.addresses` overrides `host/port` as intended; verify no stale environment overrides; verify TLS and vhost.

**Step 5 — Smoke test publish:** send a synthetic event to the target exchange/routing key with mandatory/returns enabled, receive publisher confirm ACK, and confirm the message lands in the target queue.

**Step 6 — Smoke test consume:** listener runs a no-op/test-tagged business step, commits, and ACKs; simulate connection loss/replay to verify idempotency.

**Step 7 — Negative tests:** unroutable message, invalid schema, DB timeout, unavailable DLQ target, and rolling restart of one node **only in authorized lab/staging**.

**Step 8 — Capacity/SLO:** measure confirmed rate, queue ready/unacked, processing p95/p99, DB pool usage, DLQ age, and oldest pending outbox event.

**Step 9 — Canary rollout:** deploy a few pods, watch credentials/TLS/connection churn/returns/NACKs/consumer lag; then scale replicas.

**Step 10 — Rollback:** keep previous artifact/config versions, a secret compatibility window, and a queue/schema migration plan; **never roll back by purging or changing queue type in place on a queue holding data**.

### Quick Pre-Production Checklist

- [ ] Starter/dependency matches Spring Boot major version and AMQP 0-9-1.
- [ ] `prod` profile is selected by deployment, not hardcoded in source.
- [ ] No fallback to `guest/localhost` when prod endpoints are missing.
- [ ] `addresses`/DNS/LB verified from inside the container; contains no passwords.
- [ ] TLS enabled, CA/SAN/hostname validation passing, cert rotation planned.
- [ ] Vhost, RabbitMQ service account, and permissions properly scoped.
- [ ] Exchange/queue/binding/queue-type topology provisioned and verified.
- [ ] Correlated publisher confirms/returns/mandatory tested.
- [ ] Outbox/reconciliation handles `UNKNOWN`, and consumers are idempotent.
- [ ] Manual ACK listener matches commit boundaries; if `AUTO`, error handler is verified.
- [ ] Prefetch/concurrency sized via benchmarks across total pods, not a single instance.
- [ ] DLX/failed queue actually exist; bounded retries and replay have clear owners.
- [ ] Health/readiness/liveness separated so outages do not trigger restart storms.
- [ ] Actuator/logs/secrets protected; metrics have bounded cardinality.
- [ ] Integration tests, staging smoke tests, and canary/rollback plans have evidence.

## 29. Hands-On Labs by Environment

Run labs only in **isolated vhosts/brokers**, with synthetic events and authorized permissions. For each lab, record Spring Boot version, profile, effective masked address/vhost, actual exchange/queue names, and PASS/FAIL outcome. Never test failures against a production cluster.

### Lab A — From `application.yml` to `application-local.yml`

1. Create an app with shared config containing no production hosts or credentials.
2. Create `application-local.yml` and a local Docker broker with vhost `/orders-local`.
3. Run with `SPRING_PROFILES_ACTIVE=local`; inspect broker endpoint, user/vhost, and listener.
4. Stop local RabbitMQ and observe connection/health errors.
5. **PASS:** local connects only to the dev vhost, with no real credentials in files.

### Lab B — Profile Precedence

1. Set `prefetch=10` in `application.yml` and `prefetch=5` in `application-local.yml`.
2. Run with the `local` profile and check the effective value.
3. Override from a higher-precedence property source such as `--spring.rabbitmq.listener.simple.prefetch=2`.
4. Explain why the final value is 2 (assuming no higher override exists).
5. **PASS:** explain property precedence rather than guessing by filename order.

### Lab C — Docker Host vs. Compose DNS

1. Run Spring app on the host, RabbitMQ in Compose with published port 5672.
2. Use `host=localhost` and send a synthetic event.
3. Move the Spring app into the same Compose network and retry `host=localhost`.
4. Switch to `SPRING_RABBITMQ_HOST=rabbitmq` and confirm connectivity.
5. **PASS:** distinguish host loopback from container loopback.

### Lab D — `addresses` Overrides `host/port`

1. Set `spring.rabbitmq.host=localhost` and `spring.rabbitmq.addresses=amqp://rmq-a:5672` in a lab environment.
2. Observe which endpoint the app actually chooses.
3. Remove `addresses` and re-test `host/port`.
4. **PASS:** prove `addresses` overrides `host/port`, without mistaking it for a reconnect bug.

### Lab E — Isolated Integration Test with Testcontainers

1. Create a `@Testcontainers` + `@SpringBootTest` + `@ActiveProfiles("test")` test.
2. Use `@DynamicPropertySource` to bind the container's host, dynamic port, and credentials.
3. Send a synthetic event to the test exchange/queue.
4. Intentionally stop Docker/Testcontainers to confirm the test fails rather than falling back to staging.
5. **PASS:** test cannot read from or publish to production.

### Lab F — Detecting Environment Variable Leaks in CI

1. In a simulated CI environment, set `SPRING_RABBITMQ_ADDRESSES` to an unused dummy endpoint.
2. Run an integration test that overrides only `host`/`port` via dynamic container properties.
3. Observe how the app may still pick the stale `addresses`; identify why.
4. Fix the pipeline by unsetting the inherited variable or explicitly overriding `addresses` per test contract.
5. **PASS:** CI never silently falls back to a broker outside the test.

### Lab G — TLS Verification

1. Start a RabbitMQ TLS listener on a lab broker using an internal CA.
2. Inject `spring.ssl.bundle.pem.rabbitmq-client.truststore.certificate` from a mounted file.
3. Connect with `amqps://` using the matching hostname; confirm handshake succeeds.
4. Change to a hostname missing from SAN or a wrong CA; confirm it **fails**.
5. **PASS:** never disable hostname or server certificate validation to get connected.

### Lab H — Secret Rotation

1. Provision dedicated lab accounts/credentials.
2. Inject via Secret/env or configtree; confirm normal send/receive.
3. Provision new credentials and roll out the app to open new connections.
4. Revoke old credentials after confirming the app uses the new ones.
5. **PASS:** zero downtime beyond SLO, no passwords logged or committed to Git.

### Lab I — Separating Virtual Hosts

1. Create `/orders-local` and `/orders-staging` vhosts on a lab (non-production) broker.
2. Create identically named exchanges/queues in both vhosts.
3. Verify publish/consume traffic does not cross between vhosts.
4. Use an account lacking staging permissions and observe `ACCESS_REFUSED`.
5. **PASS:** understand vhosts as logical isolation within one broker, not cluster redundancy.

### Lab J — Conditional Topology Auto-Declare via `app.messaging.topology.auto-declare`

1. Run locally with `auto-declare=true` and `RabbitAdmin` holding sufficient permissions.
2. Confirm `Declarables` creates the exchange/queue/binding with expected names.
3. Simulate staging with `auto-declare=false` and manual/IaC pre-provisioned topology.
4. Delete the queue in the test vhost to confirm the listener reports an error when missing rather than **silently creating invalid topology**.
5. **PASS:** distinguish the custom flag from `spring.rabbitmq.dynamic` and `configure` permissions.

### Lab K — Redeclaring Incompatible Topology

1. In a lab vhost, create a classic queue `orders.test.q`.
2. Attempt to redeclare the same name using `QueueBuilder.quorum()`.
3. Observe `PRECONDITION_FAILED` and channel closure.
4. Create a differently named queue per a migration plan and compare.
5. **PASS:** never propose changing queue type in place via redeclare.

### Lab L — Mandatory Returns and Publisher Confirms

1. Declare an exchange without a binding in the lab.
2. Publish an event with `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`.
3. Observe `CorrelationData.getReturned()` reporting the unroutable message even though confirm ACK can be true.
4. Add the proper binding and resend the same business `eventId` via the outbox flow.
5. **PASS:** never mark a publish successful solely from confirm ACK.

### Lab M — `UNKNOWN` Publisher Confirms

1. Producer saves `eventId` to the outbox prior to publishing.
2. Simulate connection loss before receiving the confirm on the lab broker.
3. Record `UNKNOWN` rather than definitive `FAILED`.
4. Retry with the **exact same `eventId`** after reconnect; consumer handles idempotently.
5. **PASS:** zero lost source obligations, zero duplicate business effects.

### Lab N — Manual ACK vs. `AUTO`

1. Manual ACK consumer processes a message and writes the DB transaction/processed marker.
2. Induce a crash after DB commit yet before the broker receives ACK in the lab.
3. Allow redelivery and confirm only one business side effect occurs.
4. Compare with an `AUTO` synchronous listener and `NONE`, recording the differences.
5. **PASS:** explain why manual mode requires explicit ACK code and why `NONE` risks losing work on crash.

### Lab O — Prefetch/Concurrency and Downstream DB

1. Set `prefetch=1`/`concurrency=1` on a single pod.
2. Raise to `prefetch=20`/`concurrency=4` across multiple replicas.
3. Measure unacked queue depth, p99 DB commit time, RabbitMQ channels, heap, and duplicate effects.
4. **PASS:** calculate upper-bound in-flight deliveries across all pods and match capacity to DB pool limits.

### Lab P — Poison Messages, Retries, and DLX

1. Provision a source queue, retry policy, DLX, and DLQ in a lab vhost.
2. Send an invalid-schema payload.
3. With bounded retries/`default-requeue-rejected=false`, observe the message dead-lettered along the expected route (when configured).
4. Test a source without DLX in a separate lab vhost to observe message drop risk—**never test on real data**.
5. **PASS:** no hot requeue loops, and a DLQ handling runbook exists.

### Lab Q — Actuator Liveness/Readiness During Broker Outage

1. Enable `/actuator/health/liveness` and `/actuator/health/readiness` in a lab app.
2. Bring RabbitMQ down and inspect the `rabbit` health indicator.
3. Ensure a RabbitMQ outage does not fail liveness unnecessarily.
4. Test readiness including `rabbit` when a service cannot function without the broker; compare with an outbox-buffered service.
5. **PASS:** health policy matches business contract without triggering restart storms.

### Lab R — Boot Major Version Migration

1. Record the project's Spring Boot major version, AMQP starter, and RabbitMQ client release.
2. On Boot 3.x, verify `spring-boot-starter-amqp`; on Boot 4.x, use the AMQP 0-9-1 starter per release docs.
3. Compare `spring.rabbitmq.*` against `spring.amqp.rabbitmq.*` meant for AMQP 1.0.
4. Run publish/consume integration tests after upgrading instead of relying on build success alone.
5. **PASS:** no unintended protocol switch; property names bind properly.

### Lab S — Canary Deploy and Rollback

1. Provision a production-like lab cluster vhost with TLS and permissions.
2. Deploy one canary pod with a prod-like profile (mock Secrets).
3. Send synthetic events and watch confirms/returns, ACKs, readiness, and channel counts.
4. Introduce a binding/hostname error on the canary and roll back config without purging data.
5. **PASS:** clear go/no-go metrics and rollback preserves all source obligations.

## 30. Sample Test Report for RabbitMQ Configuration

```text
SERVICE_NAME:          INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ
SPRING_BOOT_VERSION:   <exact>
SPRING_AMQP_VERSION:   <exact>
RABBITMQ_VERSION:      <exact>
PROFILE:               staging
PROTOCOL:              AMQP 0-9-1
ENDPOINT_KIND:         amqps addresses (masked/hosts only)
TLS_VALIDATED:         yes
VHOST:                 /orders-staging
TOPOLOGY_SOURCE:       IaC; auto-declare=false
EXCHANGE_TYPE:         direct
QUEUE_TYPE:            quorum
PUBLISHER_CONFIRMS:    correlated
MANDATORY_RETURNS:     true
CONSUMER_ACK_MODE:     manual
PREFETCH:              10
CONSUMER_CONCURRENCY:  2..4 per pod
TEST_EVENT_IDS:        <count synthetic>
CONFIRMED_ROUTED_IDS:  <count measured>
UNROUTABLE:            <count measured>
UNKNOWN_ATTEMPTS:      <count measured>
BUSINESS_APPLIED_IDS:  <count measured>
DUPLICATE_EFFECTS:     <count measured>
DLQ_ROUTE_VERIFIED:    yes/no
READINESS_POLICY:      <explicit decision>
RESULT:                PASS / FAIL / INCONCLUSIVE
EVIDENCE:              link to logs, metrics, test run IDs
```

**This template is only a reporting frame, not an executed test.** `PASS` must be backed by expected unique event IDs and verified business outcomes, not merely a green broker status or `messages_ready == 0`.

## 31. Self-Check Questions

1. Which RabbitMQ protocol does `spring.rabbitmq.*` serve in Spring Boot 4.x?
2. How does `spring.amqp.rabbitmq.*` differ from `spring.rabbitmq.*`?
3. Why can the RabbitMQ starter name differ between Spring Boot 3.x and 4.x?
4. Are `host`/`port` used when `addresses` is already configured?
5. Why does Spring Boot inside a Docker container usually fail to connect to RabbitMQ via `localhost`?
6. When the app runs on the host and RabbitMQ publishes its port in Compose, can `localhost` work?
7. If `SPRING_RABBITMQ_ADDRESSES` is left over in a CI environment, why is setting only `host`/`port` in `@DynamicPropertySource` not necessarily enough?
8. What effect does `virtual-host` have on exchanges, queues, bindings, and permissions?
9. Does a separate vhost guarantee staging load tests won't affect production on a resource-sharing cluster?
10. How do `application.yml`, `application-prod.yml`, and OS environment variables typically rank in precedence?
11. What environment variable does Spring Boot's relaxed binding map `spring.rabbitmq.virtual-host` to?
12. Why should you not commit a fixed `spring.profiles.active: prod` inside a multi-environment JAR?
13. Does the `prod` profile itself stop a local app from using production credentials?
14. Why should TLS, endpoints, and vhosts live in runtime config rather than hardcoded in code?
15. What are the benefits and limits of `configtree:` when mounting Kubernetes Secrets?
16. Why should you avoid `optional:configtree:` for a mandatory production secret?
17. When a Secret changes, does a Spring app automatically rotate credentials on an already-open TCP connection?
18. With `amqps://`, what conditions must be verified beyond reaching port 5671?
19. How does an SSL truststore differ from a client keystore in mTLS?
20. Why should you never disable certificate/hostname verification just to get a TLS handshake to succeed?
21. If the broker certificate SAN omits the DNS hostname used by the app, what happens?
22. How does `connection-timeout` differ from `requested-heartbeat`, `template.reply-timeout`, and publisher confirm timeout?
23. Why doesn't specifying three RabbitMQ `addresses` automatically turn a classic queue into an HA quorum queue?
24. What does `spring.rabbitmq.dynamic=false` solve, and what does it not solve?
25. Is `app.messaging.topology.auto-declare=false` a built-in Spring Boot property?
26. Which topology beans can `RabbitAdmin` create, and why should production prefer IaC?
27. Why can't you redeclare a classic queue as quorum under the same name via `QueueBuilder.quorum()`?
28. When a queue does not exist in the vhost, can `@RabbitListener(queues="...")` rescue itself?
29. What does `publisher-confirm-type=correlated` provide to an outbox publisher?
30. Why does a publisher confirm ACK not prove the consumer committed business state?
31. Why must `mandatory=true` be paired with publisher returns to detect unroutable messages?
32. Should a publish that receives a confirm ACK alongside `basic.return` mark the source event as successfully delivered?
33. When a connection drops after publishing yet before the confirm arrives, what state is the event in?
34. Why must retrying an `UNKNOWN` publish reuse the same event ID?
35. Does `spring.rabbitmq.template.retry.enabled=true` automatically create a transactional outbox?
36. What are the differences among Spring listener ACK modes `AUTO`, `MANUAL`, and `NONE`?
37. Why is Spring's `AUTO` not equivalent to AMQP `autoAck=true`?
38. What must a manual ACK consumer do **after** its idempotent transaction commits?
39. When the DB commits yet `basicAck` is lost during a connection failure, how does the system prevent duplicate side effects?
40. With 6 pods, 8 consumers per pod, and prefetch 20, roughly how many unacked deliveries can be in flight?
41. Why can `prefetch=1` be better suited to large payloads or strict ordering?
42. How do `listener.simple.retry` and broker DLX/TTL retries differ?
43. What consequence can occur from setting `default-requeue-rejected=false` without a DLX?
44. Why does a DLQ require its own permissions, bindings, target health, and retention?
45. What does Spring's `RabbitHealthIndicator` reporting `UP` prove, and what does it not prove?
46. Why should a RabbitMQ outage not cause every app's Kubernetes liveness probe to fail?
47. When should RabbitMQ health be included in the readiness group vs. letting an outbox accept requests?
48. What bug does Testcontainers `@DynamicPropertySource` prevent compared to tests connecting straight to `localhost`?
49. If RabbitMQ username/password do not appear in `application-prod.yml`, where are they supplied from?
50. Can a deployment with `prod` profile, TLS, and confirms enabled still publish to the wrong queue? Why?
51. When 20 pods concurrently declare the same queue with different arguments, what error can appear?
52. Why should publisher, consumer, and topology provisioner roles have different permissions?
53. If Actuator `/env` or `/configprops` is exposed publicly, what risk applies to credentials?
54. What metrics must be measured before increasing consumer concurrency to "clear a backlog"?
55. Can a staging test with only a single RabbitMQ node prove production quorum failover?
56. If a newly rolled-out config breaks a binding, what rollback approach avoids losing source events?

## 32. Official References

- [Spring Boot — AMQP support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): AMQP protocols, RabbitMQ AMQP 0-9-1 starter, `spring.rabbitmq.*`, `RabbitTemplate`, auto-config, and Streams.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): standard list of `spring.rabbitmq` properties (`addresses`, `host`, `virtual-host`, SSL, confirms, listener, caching, retry, stream).
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): precedence, profiles, config import, environment-variable binding, `configtree:`, and secrets.
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `spring.profiles.active`, profile-specific config, activation, and limitations.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): JKS/PKCS12/PEM truststores/keystores, client-side SSL bundles, and property binding.
- [Spring Boot — Testcontainers integration](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`/`@DynamicPropertySource`, test service connections, and RabbitMQ test support.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health groups, `RabbitHealthIndicator`, liveness/readiness, and exposure.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, returned messages, mandatory publishing, callback ordering, and scoped operations.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, container concurrency, prefetch, and consumer lifecycle.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode.NONE/MANUAL/AUTO`, missing queues/requeue/retry, and error handling.
- [Spring AMQP — Annotation-driven Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener` `ackMode`, property placeholders, and concurrency.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async work, manual acknowledgement, and failure semantics.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhosts, users, `configure/write/read` permissions, and policies.
- [RabbitMQ — TLS](https://www.rabbitmq.com/docs/ssl): broker certificates, client TLS, hostname verification, and mutual TLS.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory return, and consumer delivery ACK semantics.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout, routing, and bindings.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, durable properties, classic/quorum/stream types, and equivalence errors.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum majority, delivery limits, DLX choices, and replicated queues.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, policies, target queues, and retry pitfalls.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): retries, failure recovery, publisher ambiguity, consumer redelivery, and idempotency.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue/node metrics, resource alarms, Management, and Prometheus.

## 33. Key Takeaways

**One application, many environments, yet one business contract.** Keep Spring Boot code unified, use `application.yml` for stable policy, and use `local/test/staging/prod` profiles for connections, topology, and capacity. Externalized configuration via environment variables, Secrets/configtree, and SSL bundles lets you deploy the same JAR everywhere without embedding passwords or production endpoints in source.

**Choose the right protocol first.** In Spring Boot 4.x, `spring.rabbitmq.*` configures **RabbitMQ AMQP 0-9-1** using `RabbitTemplate`/`@RabbitListener`; `spring.amqp.rabbitmq.*` belongs to AMQP 1.0. `addresses` overrides `host/port`; vhost and TLS must match the broker. When the app runs inside a container, `localhost` does not automatically reach Docker/Kubernetes RabbitMQ Services.

**Reliability does not come from a single YAML flag.** Publishers need correlated confirms, returns, mandatory publishing, an outbox, and retries reusing the same event ID on `UNKNOWN` outcomes; consumers need ACKs after idempotent transactions or `AUTO`/error handlers matching the contract. `prefetch`/concurrency must be sized across the entire fleet, while DLX/failed queues, queue types, bindings, permissions, and quorum availability must be genuinely provisioned and verified.

**Production topology must be governed rather than blindly mutated.** Scope custom `app.messaging.topology.auto-declare`/`spring.rabbitmq.dynamic` so local/test can declare conveniently, while staging/prod normally pre-provision via IaC and validation. Tie readiness to the actual business path, and never turn a RabbitMQ outage into a liveness restart storm.

Consider per-environment configuration verified only when **endpoints, vhosts, TLS, permissions, topology, publisher confirms/returns, consumer ACKs, retries/DLX, monitoring, and rollback tests** all have concrete evidence. A "RabbitMQ connected" log line or an `UP` health check is not enough to prove messages are safely routed, persisted, and processed.
