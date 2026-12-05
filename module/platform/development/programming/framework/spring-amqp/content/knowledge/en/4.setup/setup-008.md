# Separating Environment Configurations and Verifying Initial Connectivity

An application using **Spring AMQP** may run on a personal machine, in testing environments, staging, and production. Environments typically differ in RabbitMQ addresses, ports, virtual hosts, credentials, TLS, access permissions, and operational settings. Copying a single hardcoded configuration into source code can cause an application to connect to the wrong broker, leak secrets, or only fail after real messages start flowing.

This lesson belongs to the **Setup** section of the **SPRING_AMQP** module. We will design environment-specific Spring Boot configuration, run RabbitMQ locally, and verify each layer of connectivity before developing flows with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, retries, dead-lettering, transactions, and system observability.

## 1. Objectives and Configuration Separation Principles

After this lesson, you will be able to:

1. Distinguish shared configuration, environment-specific configuration, and **secrets** such as passwords or TLS key material.
2. Use `application.yml`, `application-local.yml`, and `application-prod.yml` via **Spring Profiles**, without hardcoding production details.
3. Verify an actual AMQP connection, then verify the proper virtual host, permissions, queues, and routing paths as needed.
4. Distinguish connection errors, authentication errors, authorization errors, TLS errors, and routing errors to address the right root cause.

A sensible separation model:

| Configuration type | Examples | Appropriate location |
| --- | --- | --- |
| **Application-wide** | Application name, connection timeout, requested heartbeat | `application.yml` |
| **Environment-dependent** | Host, port, virtual host, environment-specific queue names | `application-{profile}.yml` or environment variables |
| **Secrets** | AMQP password, TLS keys, keystore passwords | Secret manager or secrets injected at runtime |
| **Operational settings** | TLS, concurrency levels, prefetch, publisher confirms, retry policies | Per environment, after evaluating load and reliability requirements |

**Key principle:** Profiles indicate which environment the application is running in; **profiles are not a password-protection mechanism**. Secrets must still be supplied via an appropriate secret management mechanism with controlled access, avoiding exposure in logs, Git, or container images.

```mermaid
flowchart TD
    A["Spring Boot Application"] --> B["application.yml: shared configuration"]
    A --> C{"Active profile?"}
    C -->|local| D["application-local.yml"]
    C -->|test| E["application-test.yml + test broker"]
    C -->|prod| F["application-prod.yml"]
    D --> G["Local RabbitMQ"]
    E --> H["Test RabbitMQ / Testcontainers"]
    F --> I["Environment variables / Secret manager"]
    I --> J["Production RabbitMQ over TLS"]
```

## 2. Initial Project Prerequisites

This example assumes the Spring Boot application already includes the Spring AMQP dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

To use the RabbitMQ health check endpoint, add **Spring Boot Actuator**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

If using Gradle, declare the equivalent starters in `dependencies`. For Spring Boot projects, let the Spring Boot parent/BOM manage Spring AMQP and RabbitMQ Java client versions rather than mixing `spring-rabbit` or `com.rabbitmq:amqp-client` versions without verifying compatibility.

Spring Boot typically auto-configures `ConnectionFactory`, `RabbitTemplate`, and listener infrastructure when the starter, configuration, and required conditions are present. **An application starting up does not prove RabbitMQ connected successfully**: many connection paths are only opened when a listener starts, a message is sent, or a health check actually contacts the broker.

## 3. Preparing Local RabbitMQ for Practice

If you have Docker, you can spin up a dedicated broker for this lesson with a single command:

```bash
docker run -d --name spring-amqp-local \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=app_local \
  -e RABBITMQ_DEFAULT_PASS=local-demo-only \
  -e RABBITMQ_DEFAULT_VHOST=orders_local \
  rabbitmq:management
```

Multi-line commands using `\` are for Bash-style shells; on Windows PowerShell, put the flags on **one line** or use PowerShell's line-continuation character. The `rabbitmq:management` image is a convenient tag for trying things out; for CI or production, **pin a verified tag/digest** so environments are reproducible.

Commonly used ports:

| Port | Role | Used in this example |
| --- | --- | --- |
| `5672` | Plain AMQP without TLS; Spring AMQP client connects here | `localhost:5672` |
| `5671` | AMQP over TLS, if the broker has an SSL listener configured | Sample production config |
| `15672` | RabbitMQ Management UI (HTTP) if the plugin is enabled | `http://localhost:15672` |

Because ports are bound only to `127.0.0.1`, the sample broker is reachable from the machine running Docker. This username and password are **publicly safe demo credentials**—never reuse them for staging or production. If the application runs **inside another container**, `localhost` inside that container refers to **the application container itself**, not the RabbitMQ container; in that scenario, place both on the same Docker network and use the RabbitMQ service hostname.

To inspect the container:

```bash
docker ps --filter name=spring-amqp-local
docker logs spring-amqp-local
```

Once RabbitMQ has started and is ready, visit `http://localhost:15672` with `app_local` / `local-demo-only`. Confirm that the `orders_local` virtual host exists. The Management UI helps inspect connections, channels, exchanges, queues, `ready`, and `unacked` messages in later lessons.

## 4. Splitting Spring Boot Configuration Files

### 4.1. `application.yml`: shared baseline

In `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: spring-amqp-demo
  rabbitmq:
    connection-timeout: 5s
    requested-heartbeat: 30s

management:
  health:
    rabbit:
      enabled: true
```

- `spring.rabbitmq.connection-timeout`: maximum wait time for initial broker connection (here, 5 seconds), helpful when the host is wrong or the network is unresponsive.
- `spring.rabbitmq.requested-heartbeat`: heartbeat interval requested by the client; the final value is negotiated per RabbitMQ's protocol rules. Heartbeats detect dropped connections and do not guarantee a message was processed successfully.
- `management.health.rabbit.enabled`: enables the RabbitMQ health contributor when Spring Boot Actuator is present and auto-configuration conditions match.

These are **starting values for practice**, not an optimal parameter set for every system. Tune timeouts and heartbeats according to your network, broker, and operational requirements. Do not place production passwords in the shared file.

### 4.2. `application-local.yml`: development broker

In `src/main/resources/application-local.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local

management:
  endpoint:
    health:
      show-components: always
      show-details: always
```

Values in this file **only match the demo Docker broker in section 3**. Never copy sample passwords into real systems. `show-details: always` helps inspect health contributors while learning locally; in production, restrict access and limit exposed health details.

To run the application with the local profile:

```bash
java -jar app.jar --spring.profiles.active=local
```

Or set the `SPRING_PROFILES_ACTIVE=local` environment variable in the application's runtime environment. If using an IDE, configure the profile in your Run Configuration. When `local` is active, Spring Boot loads the shared values along with overrides from `application-local.yml`.

### 4.3. `application-prod.yml`: reading connection info from the environment

In `src/main/resources/application-prod.yml`:

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST}
    ssl:
      enabled: true

management:
  endpoint:
    health:
      show-details: when-authorized
```

Illustrative **placeholder-style** environment values, not real endpoints or credentials:

```text
SPRING_PROFILES_ACTIVE=prod
RABBITMQ_ADDRESSES=rmq-1.example.internal:5671,rmq-2.example.internal:5671
RABBITMQ_USERNAME=<provisioned production account>
RABBITMQ_PASSWORD=<secret injected at runtime>
RABBITMQ_VHOST=orders_prod
```

When using `addresses`, avoid conflicting `host`/`port` declarations. Configure the proper hostname, AMQPS port, and target environment's certificate trust mechanism; **enabling `ssl.enabled` alone does not prove every certificate and hostname is verified properly**. If RabbitMQ uses an internal CA or mutual TLS, configure the truststore/keystore and verification policy appropriate for your Spring Boot/RabbitMQ Java client version.

Note: `RABBITMQ_ADDRESSES` contains only `host:port` in this example; do not embed `user:password@...` in URLs to avoid leaking credentials in logs or configuration management screens. URI-based AMQP address parsing and property precedence can differ across Boot versions; consult your project version's documentation when using URIs with schemes or credentials.

Do not assign usable default fallbacks to required production placeholders: missing `RABBITMQ_PASSWORD`, for example, should fail visibly rather than silently falling back to a local password. When running multiple instances, all instances in the same environment must connect to the planned virtual host and topology.

### 4.4. `application-test.yml`: isolated testing

The goal of the `test` profile is to **never send messages to a developer's local environment or production**. You can use a dedicated test RabbitMQ instance or RabbitMQ Testcontainers in integration tests:

```yaml
# src/test/resources/application-test.yml
spring:
  rabbitmq:
    host: ${TEST_RABBIT_HOST:127.0.0.1}
    port: ${TEST_RABBIT_PORT:5672}
    username: ${TEST_RABBIT_USERNAME:app_test}
    password: ${TEST_RABBIT_PASSWORD:local-test-only}
    virtual-host: ${TEST_RABBIT_VHOST:orders_test}
```

These defaults **illustrate an already-prepared test broker**; they do not automatically create a broker, user, or virtual host. With Testcontainers, host and port can be wired dynamically via `@DynamicPropertySource` or `@ServiceConnection` (if supported by your Spring Boot and test dependency versions); in that case avoid hardcoding `localhost:5672` since Docker ports can change. Test configurations should maintain an isolated lifecycle and data that can be safely reset between runs.

### 4.5. Configuration precedence rules

Spring Boot merges properties from multiple property sources; environment variables, command-line arguments, configuration files, and other sources have **different precedence levels**. Under standard behavior, active profile configurations override shared defaults, while environment variables or command-line arguments can override values in YAML files.

For example, `application-local.yml` sets `port: 5672`, yet an environment variable `SPRING_RABBITMQ_PORT=5673` supplied at runtime can make the application connect to port 5673. Therefore, when diagnosing issues, do not look solely at YAML files; check the **effective configuration** in the actual runtime environment and trace what overrides what, while never printing passwords or full secrets.

## 5. Understanding Connection Parameters Before Testing

| Spring Boot property | Question to answer | Typical error when wrong |
| --- | --- | --- |
| `spring.rabbitmq.host` / `port` | Can the app reach the right AMQP host and port? | Connection refused, timeout, DNS failure |
| `spring.rabbitmq.addresses` | Are multiple broker addresses configured, and are all valid? | Connection failure or connecting to wrong node |
| `spring.rabbitmq.username` / `password` | Does the broker accept the app's credentials? | `ACCESS_REFUSED`/authentication failure |
| `spring.rabbitmq.virtual-host` | Does the user have access to the right vhost? | Vhost does not exist or permission denied |
| `spring.rabbitmq.ssl.enabled` | Does the broker have a TLS listener and does the client trust it properly? | TLS handshake failure or protocol error |
| `spring.rabbitmq.connection-timeout` | During network loss, how long does the app wait to connect? | Startup/tasks hang for a long time before failing |
| `spring.rabbitmq.requested-heartbeat` | How do both sides detect dead connections? | Dropped connections go unnoticed or are tuned poorly |

**A virtual host is not a hostname.** A single RabbitMQ broker can host multiple vhosts, each containing independent exchanges, queues, bindings, and permissions. Successfully connecting to a host/port with the wrong vhost still prevents the application from accessing the intended topology.

Notably, RabbitMQ by default restricts the `guest` account to loopback connections. An application running from another container or host should not rely on `guest`/`guest`; create a dedicated account, grant the required permissions on the right virtual host, and verify access policies from where the application actually runs.

## 6. Verifying Connectivity Layer by Layer

Passing one layer **does not automatically mean** the next layer works:

```mermaid
flowchart TD
    A["Can the app resolve the hostname?"] --> B["TCP connection to the right port?"]
    B --> C["Valid TLS handshake (if TLS is used)?"]
    C --> D["AMQP authentication + virtual host succeeded?"]
    D --> E["Can open connection/channel?"]
    E --> F["Has permissions on required exchanges/queues?"]
    F --> G["Publish routes to the right queue?"]
    G --> H["Consumer processes and acks properly?"]
```

### 6.1. Confirm the broker is running on the right port

For the demo broker from section 3, run:

```bash
docker ps --filter name=spring-amqp-local
docker logs spring-amqp-local
```

On the machine running Spring Boot, you can test TCP connectivity with OS tools, such as PowerShell:

```powershell
Test-NetConnection -ComputerName localhost -Port 5672
```

Or on Linux/macOS with `nc`:

```bash
nc -vz localhost 5672
```

**TCP success only means the port is open**; it does not test the AMQP protocol, username, password, vhost, TLS, publish permissions, or queues.

### 6.2. Using Actuator to check RabbitMQ at the application level

Once `spring-boot-starter-actuator` is added, run with the local profile and query:

```bash
curl -i http://localhost:8080/actuator/health
```

Adjust the URL if the application runs on a different HTTP port. Spring Boot normally auto-configures the Rabbit health contributor when RabbitMQ conditions are met. With the `local` profile above (`show-details: always`), the response may look like:

```json
{
  "status": "UP",
  "components": {
    "rabbit": {"status": "UP"}
  }
}
```

This is a **shortened example**; real responses may include other contributors and metadata. When RabbitMQ cannot connect, the corresponding contributor can report `DOWN` and bring down the overall status, depending on configuration. If the `rabbit` component does not appear, check that Actuator is on the classpath, the health contributor is enabled, auto-configuration conditions are met, and detail visibility is permitted. A root-level `"status":"UP"` without observing the `rabbit` contributor is not enough to confirm RabbitMQ was checked.

Do not expose `show-details: always` without access restrictions in production. Depending on operational policy, separate liveness and readiness: temporary broker outages may affect **readiness** to receive traffic, but should not by default trigger endless process restarts. Design probes to match the resilience of the application and orchestrator.

### 6.3. Smoke testing with `RabbitTemplate` to open a real channel

To prove the application can establish an AMQP connection/channel with the active credentials, you can add a check scoped **only to the local profile**:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("local")
public class RabbitConnectionSmokeCheck implements ApplicationRunner {

    private final RabbitTemplate rabbitTemplate;

    public RabbitConnectionSmokeCheck(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        Boolean channelOpen = rabbitTemplate.execute(channel -> channel.isOpen());
        if (!Boolean.TRUE.equals(channelOpen)) {
            throw new IllegalStateException("Cannot open RabbitMQ channel");
        }
        System.out.println("RabbitMQ connection/channel: OK (local)");
    }
}
```

`RabbitTemplate.execute(...)` borrows a channel from the connection factory; if the broker is unreachable, or authentication or the virtual host is wrong, the call typically throws an exception rather than returning `true`. Never log passwords or URIs containing credentials. This class **fails fast locally** to catch misconfiguration early; do not copy it verbatim as a mandatory production startup check when the broker might be temporarily unavailable and the application needs self-recovery.

Try temporarily changing `spring.rabbitmq.port` to an unused port, or setting an invalid username or vhost in the local profile and re-running. Observe the exception and health state, then restore the valid values before moving on.

### 6.4. Verifying permissions and routing paths with a test message

Opening an AMQP channel **does not yet prove** the application has permission to declare queues, publish to exchanges, or consume from queues. After verifying connectivity, run a topology test **reserved strictly for local/test**:

1. Declare a test exchange, queue, and binding—for example `demo.setup.events`, `demo.setup.queue`, and binding key `setup.ping`—via Spring AMQP or RabbitMQ Management on **vhost `orders_local`**.
2. Use `RabbitTemplate.convertAndSend("demo.setup.events", "setup.ping", "ping-<unique-id>")` to send a message. In real code, generate `unique-id` via UUID or a unique identifier; never send sensitive data.
3. Use a test `@RabbitListener` reading from `demo.setup.queue`, log the message identifier, and confirm the consumer receives the exact payload.
4. Observe queue depth and `ready`/`unacked` on the Management UI; verify the message is acknowledged upon successful processing per the chosen listener mode.
5. Try a routing key that **does not** match the binding to verify the difference between *published* and *routed*. If you need to detect unroutable messages, configure `mandatory`, publisher returns/callbacks, and publisher confirms appropriately; `convertAndSend` returning normally **does not prove** the message reached a queue.

To verify permissions without altering topology, inspect user/vhost settings in the Management UI or use a *passive* declaration for an existing queue. However, passive operations still require permissions per RabbitMQ policy and will error if the queue does not exist. Never run tests by creating queues or injecting fake messages into production business exchanges/queues without an explicit plan.

## 7. Common Errors and How to Isolate Them

| Symptom | Cause to verify | Resolution |
| --- | --- | --- |
| `Connection refused` | Broker not running, wrong host/port, or port not published | Check `docker ps`, AMQP listeners, port mappings, and actual endpoint |
| Timeout or `UnknownHostException` | DNS/network, firewall, wrong address, or container mistakenly using `localhost` | Check hostname from **where the app runs**, network routes, and security rules |
| `ACCESS_REFUSED` when opening connection | Wrong username/password, missing permissions on vhost, or vhost does not exist | Check broker logs, re-verify credentials/vhost and user permissions |
| TLS handshake / hostname verification error | Using `5672` with TLS, `5671` without TLS, untrusted CA, or certificate hostname mismatch | Check TLS listener, truststore, hostname/SAN, and client SSL settings |
| Actuator only shows overall `UP` | Rabbit contributor missing or details hidden | Check Actuator, health indicator conditions, and controlled detail exposure settings |
| Channel opens, yet queue/exchange throws `NOT_FOUND` | Resource does not exist or lives in another vhost | Check topology and exact vhost; provision via planned IaC/RabbitAdmin |
| `PRECONDITION_FAILED` when declaring queue | Same queue name with different properties (durable/arguments/queue type...) | Compare existing queue configuration; handle topology changes cleanly |
| Publish leaves no message in queue | Unmatched routing key, wrong exchange, missing binding, or consumer drained it immediately | Check bindings, confirms/returns, and consumers/metrics |
| Consumer does not receive despite messages in queue | Listener not started, wrong queue name, consumer throwing errors, dropped connection, or missing read permission | Check `@RabbitListener`, container logs, active consumers, and permissions |

When analyzing, always read **the first exception and root cause** alongside broker logs. For instance, `AmqpConnectException` is a Spring wrapper exception; the `Caused by` chain typically contains more specific details about networking, authentication, or TLS failures. Never paste full configurations or stack traces containing secrets into public channels.

## 8. Limitations of Initial Connectivity Checks

Passing initial connectivity checks is a necessary condition, **not** a guarantee of reliable asynchronous messaging.

| What is verified | What is NOT yet verified |
| --- | --- |
| TCP/TLS reaches the right broker endpoint | Broker will remain available during network disruptions |
| AMQP login and virtual host are valid | Application has permissions on every exchange/queue |
| Connection/channel opens via `RabbitTemplate` | Messages are routed to the target queue |
| `RabbitHealthIndicator` reports connection active | Consumer processed and committed business data |
| A test message is received by a listener | Application has proper retries, DLQs, idempotency, and transaction boundaries under failure |

In subsequent lessons, you must separately verify **publisher confirms/returns**, **consumer acknowledgements** (`AUTO`/`MANUAL`), **retries and dead-letter exchanges/queues**, duplicate message handling, transactions, and metrics. For example, publisher confirms only verify that the broker accepted a publish; consumer acks report delivery completion from the consumer; neither replaces database transactions.

In production, establish continuous monitoring for connections/channels, consumer counts, queue depth, `ready`/`unacked` messages, redelivery rates, and DLQs. Checking connectivity solely at startup does not catch failures that arise later.

## 9. Practice Checklist and Expected Outcomes

Before building your first RabbitMQ flow, check the following items:

- [ ] Project includes `spring-boot-starter-amqp`; if using `/actuator/health`, it also includes the Actuator starter.
- [ ] `application.yml` contains only shared settings; `local`, `test`, and `prod` profiles are clearly separated.
- [ ] Real passwords/secrets are injected via environment variables or a secret manager; never committed to Git or logged.
- [ ] Local broker runs on `localhost:5672`, UI on `localhost:15672` (or the corresponding container network address).
- [ ] User has permissions on the right virtual host; host, port, vhost, and TLS match the runtime environment.
- [ ] `RabbitTemplate.execute(...)` or the Rabbit health contributor confirms an actual AMQP connection.
- [ ] If testing publish/consume, a dedicated local/test exchange/queue/binding verified routing and acks.
- [ ] When intentionally breaking port, credentials, or vhost, clear errors were observed and valid settings were then restored.
- [ ] Health/readiness, logging, and production monitoring are defined with appropriate information exposure levels.

**Key takeaway:** Separate configuration by environment so applications never connect to the wrong broker; keep secrets out of source code; and verify layer by layer: **TCP → TLS → AMQP authentication/vhost → channel → permissions → routing → consumer**. This is the foundation for implementing `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and reliable retry, dead-letter, transaction, and observability mechanisms in Spring AMQP.
