# Adding the Java Client Library and Creating a `ConnectionFactory`

## 1. Objectives and Context

When a Java application needs to send or receive messages via RabbitMQ, the first step is to add the **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) and configure `ConnectionFactory` to open an AMQP connection to the broker. This is the foundation for subsequent hands-on lessons on exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, and quorum queues.

After this lesson, you will be able to:

- Add the RabbitMQ Java Client library using Maven or Gradle.
- Distinguish between `ConnectionFactory`, `Connection`, and `Channel`.
- Configure host, port, virtual host, credentials, heartbeat, and timeouts.
- Write a Java program that connects to RabbitMQ, opens a channel, and releases resources properly.
- Recognize common errors when establishing a connection; know what needs to change when moving from a learning environment to production.

In the **RabbitMQ Java Client** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, we work directly with the Java library using the **AMQP 0-9-1** protocol. If a project uses Spring Boot/Spring AMQP, Spring's `CachingConnectionFactory` layer has its own configuration and resource management approach; you should not apply the connection/channel lifecycle from plain Java examples verbatim to Spring beans.

## 2. Three Objects to Distinguish

```mermaid
flowchart LR
    A[Java Application] --> F[ConnectionFactory<br/>Connection configuration]
    F --> C[Connection<br/>TCP/AMQP connection to broker]
    C --> H1[Channel A<br/>Publish messages]
    C --> H2[Channel B<br/>Consume messages]
    C --> H3[Channel C<br/>Declare resources]
    H1 --> R[(RabbitMQ broker)]
    H2 --> R
    H3 --> R
```

| Object | Role | Typical Usage |
| --- | --- | --- |
| `ConnectionFactory` | Holds configuration and creates connections; instantiating the factory itself does **not** open a network connection. | Configured at application startup and reused to create connections when needed. |
| `Connection` | Physical/logical AMQP connection to the broker; creates channels. | Kept long-lived in a service; avoid creating a new one per message. |
| `Channel` | AMQP channel running on a connection; performs queue/exchange declarations, publishing, consuming, acks, etc. | Created per task or processing thread; avoid concurrent access to the same channel from multiple threads. |

**Practical flow:** `ConnectionFactory` → `newConnection()` → `createChannel()` → AMQP operations → close `Channel` and `Connection` at the appropriate time. Successfully creating a `ConnectionFactory` **does not prove** that RabbitMQ is reachable; network or authentication errors usually surface only when calling `newConnection()`.

## 3. Prerequisites Before Running

1. Have a Java project (for example, JDK 17 or higher) using Maven or Gradle.
2. Have a running RabbitMQ broker with a reachable address/port. Standard AMQP connections use **5672**; AMQP over TLS typically uses **5671**, if the broker has a TLS listener configured.
3. Have a **username**, **password**, and access permissions on the corresponding **virtual host** (`vhost`). The default vhost is usually `/`, but production application accounts should use a dedicated vhost and permissions granted by an administrator.
4. Firewalls, DNS, and network policies allow the application to reach the broker. **15672** is the HTTP management UI port (if enabled), not the AMQP port for the Java Client.

> The default `guest` account is typically restricted by RabbitMQ to connections from `localhost` on the machine running the broker itself. When the application runs on another machine or container, use an application account with granted permissions instead of treating `guest/guest` as a shared configuration.

## 4. Adding the Java Client Library

### Maven (`pom.xml`)

Add the following dependency to your project's `<dependencies>` section:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.22.0</version>
</dependency>
```

`5.22.0` is an **illustrative version** for the examples in this lesson, not a guarantee that it is the latest release. Real-world projects must choose a version compatible with the JDK and the development team's upgrade/security policies. When using a BOM or system dependency management, you can let that mechanism manage the version.

### Gradle (Groovy DSL, `build.gradle`)

```groovy
dependencies {
    implementation 'com.rabbitmq:amqp-client:5.22.0'
}
```

### Gradle (Kotlin DSL, `build.gradle.kts`)

```kotlin
dependencies {
    implementation("com.rabbitmq:amqp-client:5.22.0")
}
```

**Explanation:** The `amqp-client` artifact provides `com.rabbitmq.client.ConnectionFactory`, `Connection`, `Channel`, and the AMQP 0-9-1 API. It does not start a RabbitMQ broker itself. If you use `spring-boot-starter-amqp`, Spring already manages the Java client dependency, so inspect the dependency tree before adding a standalone version to avoid conflicts.

## 5. Configuring `ConnectionFactory` in Java

### Commonly Used Properties

| API | Effect | Notes |
| --- | --- | --- |
| `setHost("localhost")` | Broker hostname/IP. | In Docker/Kubernetes, `localhost` refers to the machine/container running the **application**, not automatically the broker. |
| `setPort(5672)` | AMQP listener port. | TLS typically uses listener 5671 if configured. |
| `setVirtualHost("/")` | Vhost containing the resources the client will access. | The account must have permissions on that exact vhost. |
| `setUsername(...)`, `setPassword(...)` | AMQP authentication credentials. | Read from environment variables/secret manager; never hardcode passwords in source code. |
| `setRequestedHeartbeat(30)` | Requests a 30-second heartbeat to help detect dropped connections. | The actual heartbeat value is negotiated with the broker and may not equal the requested value. |
| `setConnectionTimeout(10_000)` | TCP connection establishment timeout (milliseconds). | Does not represent the total timeout for all AMQP operations. |
| `setHandshakeTimeout(10_000)` | AMQP handshake time limit (milliseconds). | Should be evaluated alongside network latency and broker policies. |
| `setAutomaticRecoveryEnabled(true)` | Allows the client to automatically recover an established connection after interruption. | Does not replace retry logic when the initial `newConnection()` call fails. |
| `setTopologyRecoveryEnabled(true)` | Recovers client-tracked topology after reconnecting. | Does not guarantee that published messages are re-sent or processed exactly once. |

### Complete Java Example

Create the file `src/main/java/example/RabbitMqConnectionDemo.java`:

```java
package example;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class RabbitMqConnectionDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();

        factory.setHost(envOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(envOrDefault("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(envOrDefault("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));

        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        factory.setHandshakeTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection = factory.newConnection("java-client-demo");
             Channel channel = connection.createChannel()) {

            System.out.println("Connection open: " + connection.isOpen());
            System.out.println("Channel open: " + channel.isOpen());
            System.out.println("Connected to RabbitMQ successfully.");
        }
    }

    private static String envOrDefault(String name, String fallback) {
        String value = System.getenv(name);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

**Why is it configured this way?**

- `envOrDefault` uses defaults for non-sensitive settings, which is convenient when running a local broker; `requiredEnv` forces the runner to supply credentials via the environment.
- `factory.newConnection("java-client-demo")` is what actually connects and authenticates with the broker. The connection name helps identify the application in the management tool and when observing connections.
- `connection.createChannel()` verifies that the application can open an AMQP channel. This example only tests connectivity, so it does not declare queues or publish messages to the system.
- `try-with-resources` closes the channel and connection when the program ends, even if an exception occurs. For long-running services, keep the connection alive until the service stops.

### Running the Example

Set the following environment variables in your IDE run configuration or deployment environment:

```text
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5672
RABBITMQ_VHOST=/
RABBITMQ_USERNAME=<assigned-account>
RABBITMQ_PASSWORD=<password-from-secret>
```

Use a real broker and an account that actually has permissions on the vhost. Open `RabbitMqConnectionDemo.main()` in your IDE to run it. Expected output on successful connection:

```text
Connection open: true
Channel open: true
Connected to RabbitMQ successfully.
```

After the program finishes, the connection is closed due to `try-with-resources`; therefore, it may appear only very briefly in the management screen. If the program reports a missing environment variable, set `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` before diagnosing network issues.

## 6. Alternative Configuration Methods and Security Principles

### Using a URI

The Java client also supports configuration via a URI:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setUri(System.getenv("RABBITMQ_URI"));
// Example syntax: amqp://user:password@broker.example:5672/my-vhost
```

With a URI, the host, port, credentials, and vhost are combined in a single string. Special characters in the username/password/vhost must be **percent-encoded** according to URI rules; in particular, the `/` vhost must be properly represented. Do not log URIs containing passwords, and do not commit URIs with secrets into Git. If you also need heartbeat/timeout settings, you can still configure them using the corresponding setters after calling `setUri(...)`.

### Using TLS (`amqps`)

For connections over untrusted networks or environments requiring encryption, enable TLS **after the broker has a TLS listener and valid certificates**. Example configuring the basic steps when using a CA already trusted by the JVM:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.example.internal");
factory.setPort(5671);
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("/");

factory.useSslProtocol();
factory.enableHostnameVerification();
```

In environments with a private CA, configure an appropriate **trust store** or `SSLContext` so the client verifies the broker's certificate chain. `enableHostnameVerification()` requires the hostname in the connection to match the name on the certificate; setting port 5671 alone does not enable TLS automatically. If the broker requires client certificates (mutual TLS), configure the key material as well. Never disable certificate validation just to work around handshake errors.

## 7. Connection Lifecycle in a Real Application

The `main()` example above deliberately closes the connection immediately after the smoke test. In a long-running application, the typical organization is:

1. Load configuration and initialize `ConnectionFactory` at service startup.
2. Open one or a few `Connection` instances serving the application's needs, based on load and publisher/consumer isolation.
3. Each worker or processing thread uses an appropriate `Channel`; **do not share a single `Channel` for concurrent publishing across multiple threads**, as this can cause protocol errors and frame interleaving issues.
4. When the service stops, stop processing threads first, then close channels and connections in a controlled manner.

**Notes on recovery:** `setAutomaticRecoveryEnabled(true)` helps recover a connection after an active connection drops. It does not retry infinitely when the initial `newConnection()` fails, does not automatically restore all business state, and does not replace **publisher confirms, consumer acknowledgements, and idempotency** covered in subsequent lessons. When the broker is overloaded, monitor resources, apply load limits, and design retries with backoff rather than continuously opening more connections.

## 8. Common Issues

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `Connection refused`, `ConnectException` | Broker is not running, wrong host/port, or listener not enabled. | Check hostname, AMQP port 5672/5671, network policy, and listener status. |
| `UnknownHostException` | Incorrect or unresolvable DNS/hostname. | Verify the hostname in the exact Java runtime environment. |
| `ACCESS_REFUSED`, `Login was refused` | Wrong username/password, incompatible authentication mechanism, using `guest` remotely. | Check credentials, user configuration, and authentication logs on the broker. |
| Vhost access permission error | Account lacks permissions on the configured vhost. | Check `setVirtualHost(...)` and user permissions on the broker. |
| `SSLHandshakeException` | Client/broker TLS configuration mismatch; invalid CA or certificate hostname. | Check TLS listener, trust store, certificate SAN/CN, and mTLS config if applicable. |
| Timeout during initialization | High network latency, blocked by firewall, slow broker response, or wrong port. | Check TCP connectivity, heartbeat/handshake, broker logs, and client timeouts. |
| Connected successfully, then disconnected | Unstable network, missed heartbeats, broker restart, or resource alarm. | Check logs on both sides, recovery mechanism, resource status, and connection count. |

Log **hostname, port, vhost, connection name, and exception type** for easier diagnosis, but never log passwords or URIs containing passwords. Do not rely solely on `connection.isOpen()` to conclude that all publish/consume operations succeeded; business outcomes must be verified on the corresponding operations themselves.

## 9. Self-Check Questions

1. Why is it possible to instantiate `new ConnectionFactory()` successfully and still encounter `ACCESS_REFUSED` when running the application?
2. When using Docker, why does `setHost("localhost")` sometimes fail to connect to RabbitMQ even though the broker is running?
3. If an application needs to publish from 10 worker threads, why shouldn't all of them share a single `Channel`?
4. What is the difference between `setConnectionTimeout(...)` and `setRequestedHeartbeat(...)`?
5. When a broker temporarily stops and restarts, why is enabling automatic recovery not enough to guarantee no lost or duplicate message processing?

**Practice completion criteria:** the project resolves the `amqp-client` dependency, the program creates a `ConnectionFactory` using environment configuration, connects successfully to the right broker/vhost, opens a channel, and closes resources with the proper lifecycle. This is the starting point for building publishers/consumers in Java or integrating Spring AMQP in the following lessons.
