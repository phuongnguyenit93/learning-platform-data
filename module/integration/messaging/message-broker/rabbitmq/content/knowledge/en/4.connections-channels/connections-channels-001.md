# Setting Up RabbitMQ Connections Using URI and Broker Address Lists

## 1. Why Must Connections Be Configured Before Publishing and Consuming?

In an asynchronous messaging system using RabbitMQ, publishers and consumers must establish a **connection** to the broker before opening a **channel** to send or receive messages. RabbitMQ supports exchanges, queues, bindings, and routing; however, if the broker address, virtual host, credentials, or TLS are misconfigured, the application will not even reach the step of operating on those resources.

This lesson in the **Connections and Channels** chapter focuses on two ways to configure RabbitMQ endpoints in a Java or Spring AMQP application:

1. **AMQP URI**: combines the protocol, hostname, port, login credentials, and virtual host into a single configuration string.
2. **Broker address list**: provides multiple endpoints for the RabbitMQ Java Client to try connecting to when a node is unavailable, commonly seen in a RabbitMQ cluster.

Both approaches can be used separately or combined, but you need to clearly understand which properties apply globally to the connection and which only select the **target node**.

### Connection Model

```mermaid
flowchart LR
    APP["Java / Spring AMQP Application"]
    C["TCP connection<br/>AMQP 0-9-1, optional TLS"]
    N1["RabbitMQ node A"]
    N2["RabbitMQ node B"]
    N3["RabbitMQ node C"]
    V["Vhost: orders"]
    CH["Channel #1: publish<br/>Channel #2: consume"]
    APP -->|"URI or address list"| C
    C -->|"One selected endpoint"| N1
    N1 -.->|"Nodes in the same cluster"| N2
    N2 -.-> N3
    N1 --> V
    V --> CH
```

A connection connects through one node at a time. A **channel** is a logical stream running over that connection; multiple channels can be opened on a single TCP connection to perform AMQP operations. Putting multiple addresses in the configuration **does not mean** a single connection automatically connects to all nodes simultaneously.

## 2. Distinguishing Connection, Channel, Vhost, and Node

| Concept | Role | Key Configuration Considerations |
|---|---|---|
| Broker/node | The RabbitMQ process accepting AMQP connections. | Hostname/IP, listening port, network status, and TLS. |
| Connection | A long-lived TCP connection between the application and a RabbitMQ node; can be wrapped in TLS. | Authentication, vhost selection, heartbeat, timeout, automatic recovery. |
| Channel | A logical AMQP session multiplexed over a connection. | Publish, consume, confirm, ack; do not arbitrarily share a single channel across threads. |
| Virtual host (vhost) | A logical namespace for exchanges, queues, bindings, and permissions. | The user must have permissions on the right vhost; the same queue name in a different vhost is a different resource. |
| Cluster | Multiple RabbitMQ nodes participating in a cluster. | An address list helps choose a connection point; durability and availability also depend on queue type, quorum, and cluster state. |

**Example:** An application sends messages to `orders.events` in the `orders` vhost. If the connection is mistakenly configured for the `/` vhost, an exchange with the same name in that vhost is a **different exchange**; if it does not exist, publishing can close the channel due to a protocol error.

Connections are typically kept long-lived and reused. Opening a new connection for **every message** adds TCP handshakes, authentication, broker resource usage, and coordination overhead. Channels are cheaper than connections, yet still have cost; the number of channels and consumers must be managed reasonably.

## 3. AMQP URI Structure

### 3.1. URI Syntax and Components

A common URI for the AMQP 0-9-1 protocol has the form:

```text
amqp://username:password@hostname:5672/vhost
amqps://username:password@hostname:5671/vhost
```

| Component | Example | Meaning |
|---|---|---|
| Scheme | `amqp://` | AMQP over plain TCP by default; commonly uses port 5672. |
| Scheme | `amqps://` | AMQP over TLS; commonly uses port 5671. |
| Username | `order_app` | Account for authenticating with RabbitMQ. |
| Password | `<password>` | Password; must be managed as a secret, never committed directly to Git. |
| Hostname | `rabbitmq.internal` | Endpoint the client connects to via DNS or IP. |
| Port | `5672` or `5671` | AMQP port; different from the Management UI port `15672`. |
| Vhost path | `/orders` | Vhost named `orders` in this example; special characters must be URI-encoded. |

A URI may omit the port, credentials, or vhost; the client applies defaults according to URI rules and client configuration. In real applications, explicitly specify the essential values and verify the vhost/port in use, especially when moving from a local machine to a cluster.

**Syntax learning example** (the hostnames and secrets are illustrative only):

```text
amqp://order_app:example-secret@rabbitmq.internal:5672/orders
amqps://order_app:example-secret@rabbitmq.internal:5671/orders
```

When an application uses RabbitMQ Management UI at `http://localhost:15672`, that address is for the **management UI/API**; the Java AMQP client must connect to a protocol port such as `5672` or `5671`, not `15672`.

### 3.2. Representing the Vhost in a URI

The part after the first slash in the URI represents the URL-encoded vhost name. This is a common source of errors:

| Actual Vhost | Path Part in URI | Illustrative URI |
|---|---|---|
| `/` | `/%2F` | `amqp://localhost:5672/%2F` |
| `orders` | `/orders` | `amqp://localhost:5672/orders` |
| `team/orders` | `/team%2Forders` | `amqp://localhost:5672/team%2Forders` |
| `team dev` | `/team%20dev` | `amqp://localhost:5672/team%20dev` |

**Note:** the default vhost has the actual name `/`, so represent it explicitly as `/%2F` instead of typing `//`. When omitting the path completely, the URI per the AMQP specification may use the default vhost; however, across different environments, pass the vhost explicitly to avoid confusion.

Username and password must also percent-encode characters with special meaning in URIs, for example `@` as `%40`, `:` as `%3A`, and `/` as `%2F`. Avoid manually concatenating raw strings containing secrets into a URI; if possible, use separate configuration properties for host, username, password, and vhost, or a URI builder that escapes properly.

### 3.3. A URI Does Not Replace Network and Permission Configuration

A syntactically valid URI can still fail to connect because:

- DNS cannot resolve the hostname, a firewall blocks the port, the broker is not listening, or the endpoint is wrong.
- The user does not exist, the password is wrong, or the authentication mechanism does not match.
- The user has not been granted permissions on the specified vhost, or the vhost has not been created yet.
- The client chooses `amqps://` while the endpoint only listens for non-TLS AMQP, or vice versa.
- The TLS certificate is untrusted, the hostname does not match the certificate, or the certificate chain is missing components.

A URI only describes **how to connect**; it does not create vhosts or grant permissions. Declaring exchanges/queues/bindings is a separate step performed after successfully connecting and opening a channel.

## 4. Java Client: Creating a Connection from a URI

In the RabbitMQ Java Client, `com.rabbitmq.client.ConnectionFactory` provides the `setUri(...)` method to read connection configuration from an AMQP URI string. The following code uses an environment variable to avoid putting secrets in source code.

### 4.1. Complete Java Example

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ConnectRabbitMqByUri {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Missing RABBITMQ_URI environment variable"
            );
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(10_000);  // connection timeout: ms
        factory.setRequestedHeartbeat(30);     // seconds; negotiated with broker
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000); // ms

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            System.out.println("Connected to RabbitMQ successfully");
            System.out.println("Channel is open: " + channel.isOpen());
            // Next, perform exchangeDeclare/basicPublish/basicConsume...
        }
    }
}
```

For a local run with the `/` vhost and an authorized account, you can set a similar environment variable:

```powershell
$env:RABBITMQ_URI = "amqp://lab_user:local-only-password@localhost:5672/%2F"
```

On Linux/macOS, you can use the corresponding shell syntax:

```bash
export RABBITMQ_URI='amqp://lab_user:local-only-password@localhost:5672/%2F'
```

**Security note:** this is an illustrative string, not a pre-created default account. Passing passwords directly on the command line can leave them in shell history; for real environments, use a secrets manager or your deployment platform's secure environment variable injection mechanism. Do not log the URI because it may contain a password.

### 4.2. Configuration Order in `ConnectionFactory`

When calling `factory.setUri(uri)`, the client applies the host, port, user, password, vhost, and TLS scheme from the URI. Afterward, you can set **parameters not included in the URI**, such as connect timeout, heartbeat, or recovery.

If you call both `setUri` and `setHost`, `setPort`, `setVirtualHost`, or `setUsername`, those calls can overwrite one another in sequence. Therefore, choose one clear configuration source and only re-set a property when you intentionally want to override it. To connect to multiple nodes, the next section uses a list of `Address` objects as endpoint candidates.

### 4.3. Connection and Channel Lifecycle

```mermaid
sequenceDiagram
    participant A as Java application
    participant F as ConnectionFactory
    participant R as RabbitMQ broker
    A->>F: setUri, timeout, heartbeat
    A->>F: newConnection()
    F->>R: TCP connect (+ TLS if amqps)
    R-->>F: AMQP handshake, authentication, vhost
    F-->>A: Connection
    A->>R: createChannel()
    R-->>A: Channel ready
    A->>R: basic.publish / basic.consume
    A->>R: close Channel and Connection
```

For long-running applications, connections are typically managed at the service level or via a connection pool/framework, while channels are allocated according to publish/consume needs. The example uses `try-with-resources` to verify the connection once and close it immediately, which is not the architecture of a continuously running consumer.

## 5. Connecting Using a Broker Address List

### 5.1. When Are Multiple Addresses Needed?

In production environments, RabbitMQ can run as a **cluster** with nodes such as:

```text
rmq-a.internal:5672
rmq-b.internal:5672
rmq-c.internal:5672
```

If an application only points to `rmq-a.internal`, a temporary outage on that node will cause new connections to fail even though other nodes in the cluster remain operational. The RabbitMQ Java Client allows passing **`List<Address>`** to `ConnectionFactory.newConnection(...)` so the client tries endpoints when establishing a connection.

```mermaid
flowchart TB
    START["Application needs to open a connection"]
    LIST["Endpoint list<br/>rmq-a / rmq-b / rmq-c"]
    TRY{"Can an endpoint<br/>be connected?"}
    CONN["Connection to one node"]
    FAIL["Could not connect to any endpoint<br/>→ handle error / retry"]
    START --> LIST --> TRY
    TRY -->|Yes| CONN
    TRY -->|No, candidates remain| TRY
    TRY -->|All tried| FAIL
```

**This is an endpoint selection/recovery mechanism for connections**, not a message fanout mechanism or automatic message replication across nodes. A connection is opened to **one node** that succeeds; the application still publishes/consumes via channels on that connection. Quorum queues, replication, and data availability are determined by queue design and cluster state, not solely by the number of elements in the address list.

### 5.2. Java: `newConnection(List<Address>)`

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public class ConnectRabbitMqCluster {
    public static void main(String[] args) throws Exception {
        String username = System.getenv("RABBITMQ_USERNAME");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalStateException("Missing RabbitMQ credentials");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(username);
        factory.setPassword(password);
        factory.setVirtualHost("orders");
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        List<Address> brokers = List.of(
            new Address("rmq-a.internal", 5672),
            new Address("rmq-b.internal", 5672),
            new Address("rmq-c.internal", 5672)
        );

        try (Connection connection = factory.newConnection(brokers);
             Channel channel = connection.createChannel()) {
            System.out.println("Connected successfully, channel=" + channel.isOpen());
            // Perform AMQP work here.
        }
    }
}
```

This code assumes the nodes **belong to the same cluster**, share the `orders` vhost, have compatible authentication mechanisms and permission sets, and all listen for AMQP on `5672`. The node names are examples, not hostnames directly reachable outside a configured environment. If using TLS, configure SSL/TLS accordingly on the factory and use port `5671` (or the TLS port provided by the system), while also verifying certificates.

The address list can be managed via deployment configuration instead of hardcoding. Nodes might not be tried in the exact declared order depending on the Java Client and address resolver; do not rely on list order as a strict node priority guarantee. The application must handle the case where **no endpoint can be reached**.

### 5.3. Combining a URI with an Address List

You can use a URI to declare **shared settings** (scheme/TLS, credentials, vhost) and then pass an address list for endpoint selection, for example:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public class ConnectWithUriAndAddresses {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri); // user, password, vhost, and TLS from URI
        factory.setRequestedHeartbeat(30);

        List<Address> addresses = List.of(
            new Address("rmq-a.internal", 5671),
            new Address("rmq-b.internal", 5671),
            new Address("rmq-c.internal", 5671)
        );

        try (Connection connection = factory.newConnection(addresses)) {
            System.out.println("Connected: " + connection.isOpen());
        }
    }
}
```

For the combined example above, `RABBITMQ_URI` can be an **`amqps://`** URI with suitable login credentials and vhost, such as `amqps://order_app:...@rmq-a.internal:5671/orders`. The hostnames in `List<Address>` are the **actual endpoints tried** when calling the `newConnection(addresses)` overload; the host address in the URI is no longer the source for selecting the endpoint for that connection attempt. Therefore, keep **scheme/port**, vhost, certificate hostname, credentials, and permissions consistent across all nodes.

Do not turn a list of multiple nodes into a string like `amqp://host1,host2:5672/...` assuming standard AMQP URIs support that syntax. With the Java Client, use the proper `Address` list API, an appropriate `AddressResolver`, or an infrastructure-provided load balancer entry point.

### 5.4. How Does a Node List Differ from a Load Balancer and DNS?

| Endpoint Selection Approach | What Does the Application Know? | Pros | Points to Watch |
|---|---|---|---|
| Single URI to one node | One hostname and one port. | Simple configuration. | Target node failure can prevent the application from opening connections. |
| `List<Address>` | Multiple broker hostnames/ports. | Client tries other candidates when establishing or recovering a connection. | List must be updated when cluster nodes change; does not load-balance messages automatically. |
| Single hostname of a TCP load balancer | One stable entry point. | Infrastructure selects the backend, simplifying client configuration. | Requires proper health checks, TCP/TLS, and timeouts; does not guarantee published messages are processed. |
| DNS with multiple IPs | One hostname resolving to multiple addresses. | Reduces node hardcoding. | Address selection/caching behavior depends on DNS, JVM, and address resolver; retry logic must be designed. |

When deploying a RabbitMQ cluster, it is not always necessary to list every node in the application if a well-designed load balancer or service discovery mechanism is in place. Choose a solution suited to your infrastructure and test actual node/network failure scenarios.

## 6. Spring Boot and Spring AMQP

Spring AMQP uses `CachingConnectionFactory` to manage and reuse connections/channels for `RabbitTemplate` and listener containers. In a Spring Boot application, most configuration can be placed in `application.yml` and injected via environment variables or a secrets manager.

### 6.1. Single Endpoint via URI

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_URI}
    requested-heartbeat: 30s
    connection-timeout: 10s
```

Example `RABBITMQ_URI` environment variable: `amqp://order_app:<encoded-password>@rabbitmq.internal:5672/orders`. Spring Boot uses the address in the configuration to set up the connection factory. When using a URI containing user/password/vhost, avoid configuring conflicting values in other properties; check the precedence rules of the Spring Boot version in use.

If you prefer not to embed the password in the URI, configure the properties separately:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders
    requested-heartbeat: 30s
    connection-timeout: 10s
```

Placeholders must be supplied by the actual environment. Avoid committing passwords or `.env` files containing secrets to Git.

### 6.2. Multiple Addresses in Spring Boot

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders
    requested-heartbeat: 30s
    connection-timeout: 10s
```

In this case, `addresses` specifies **the `host:port` candidates to try**, while username, password, and vhost are shared settings. The hostnames in the example must be replaced with addresses provisioned for your real environment.

When the application uses TLS, switch to TLS endpoints and configure SSL, truststore/CA, and hostname verification appropriate for your Spring Boot/Spring AMQP version. **Do not simply change port 5672 to 5671 and expect TLS automatically** when the configuration uses a plain `host:port` list.

### 6.3. From Connection to Publisher and Consumer

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String jsonPayload) {
        rabbitTemplate.convertAndSend(
            "orders.events", "orders.created", jsonPayload
        );
    }
}
```

`RabbitTemplate` uses the configured connection factory. To use Java objects instead of JSON strings, configure an appropriate message converter; the example only shows that the endpoint configuration is reused when sending. **Publisher confirms** and **return callbacks** must be configured/checked separately if you need to know the broker received and routed the message; being able to connect does not prove a message reached the queue or was processed by a consumer.

A consumer declared with `@RabbitListener(queues = "orders.created.q")` also uses the corresponding connection factory. If manual acknowledgement control is desired, configure the listener/container and acknowledgement mode per design; this is not directly tied to URI syntax or broker address lists.

## 7. Heartbeat, Timeouts, and Automatic Recovery

Good endpoint configuration must be paired with a strategy for detecting and handling connection loss.

| Parameter | Java Client Example | Meaning | Notes |
|---|---|---|---|
| Connection timeout | `setConnectionTimeout(10_000)` | Maximum time to wait for TCP connection establishment, in ms. | Not a business processing timeout or confirm timeout. |
| Requested heartbeat | `setRequestedHeartbeat(30)` | **Negotiated** heartbeat interval between client and broker, in seconds. | Helps detect dead connections; effective value depends on agreement with the broker. |
| Automatic recovery | `setAutomaticRecoveryEnabled(true)` | Client attempts to recover connections/channels after supported connection failure scenarios. | Does not guarantee unconfirmed messages were received by the broker. |
| Network recovery interval | `setNetworkRecoveryInterval(5_000)` | Interval between reconnection attempts under the recovery mechanism, in ms. | Consider fleet size to avoid thundering herds when the whole cluster recovers. |
| Topology recovery | `setTopologyRecoveryEnabled(true)` | Restores certain topology declarations/consumers tracked by the connection during recovery, if supported. | Does not replace topology management and schema migration. |

These values are examples that can be tuned according to network, broker, system scale, and client version. A heartbeat that is too short in an environment with frequent congestion or JVM pauses can cause false positives; a heartbeat that is too long delays failure detection.

### 7.1. When a Connected Node Shuts Down

The typical sequence of events is:

```mermaid
sequenceDiagram
    participant App as Java publisher/consumer
    participant A as RabbitMQ node A
    participant B as RabbitMQ node B
    App->>A: Active connection
    A--xApp: Node A stops or network fails
    Note over App: Client receives error or heartbeat timeout
    App->>B: Attempt recovery via available endpoint
    B-->>App: New AMQP connection
    Note over App: Restore supported state
    App->>B: Resume publish/consume after recovery
```

**Important:** connection loss can happen right after a publisher sends a message or right after a consumer sends an ack. A publisher must not deduce that *every unconfirmed message failed to reach the broker*. Some messages may have entered the queue while the confirm was lost, so resending can create duplicates. A consumer may have completed its transaction while the ack never reached the broker, so the message may be redelivered. A reliable system design requires:

- Publisher confirms and handling of uncertain outcomes on timeout/network loss.
- Consumer manual acknowledgement after processing/commit and idempotency based on event ID.
- Bounded retries, dead-lettering when needed, and mechanisms to control in-flight message counts such as prefetch/backpressure.
- Monitoring queues, connections, channels, and cluster activity, including quorum queues when used.

Automatic recovery helps **re-establish the transport and supported client state**. It does not automatically resolve business transactions, duplicate messages, or unknown outcomes of unconfirmed publishes.

### 7.2. When the Broker Is Alive but the Application Misuses a Channel

A successful connection does not prevent channel errors like `NOT_FOUND` when publishing to a nonexistent exchange or `PRECONDITION_FAILED` when declaring a queue with inequivalent properties. These protocol/application errors must be distinguished from TCP connection loss. Infinite reconnection will not fix an invalid topology configuration.

## 8. Security: URI, TLS, and Access Control

### 8.1. Do Not Put Credentials in Logs

A URI can contain the raw username and password. The following actions risk exposing secrets: committing `application.yml` containing passwords, printing the full URI during debugging, passing secrets on the command line, writing them into exceptions/logs, or sending configuration over insecure channels.

Recommended practices:

1. Use a secrets manager, secret injection mechanism, or managed environment variables.
2. Restrict read permissions on configurations and logs; never log passwords even when connection fails.
3. Grant RabbitMQ permissions following the principle of least privilege: **configure**, **write**, and **read** within the appropriate vhost.
4. Separate application service accounts from broker admin accounts whenever possible.
5. Rotate credentials periodically and verify applications can reconnect with new secrets.

RabbitMQ's default `guest` account is typically restricted to loopback under the default configuration. Do not treat `guest/guest` as a production account or a way to connect to a remote cluster.

### 8.2. TLS and `amqps`

`amqps://` requires an AMQP-over-TLS connection to a TLS-configured endpoint. To protect traffic **and authenticate the correct broker**, configure:

- The broker with a TLS listener, valid certificate, and private key.
- The client to trust the appropriate certificate authority/truststore.
- Hostname verification matching the endpoint's DNS name/certificate.
- If the system requires mutual TLS, configure the client certificate and private key per policy.

TLS connections can still fail when using an address list if a certificate is only valid for one hostname while the client tries other hostnames. Every endpoint in the list must be compatible with the TLS configuration and hostname used by the client.

**Do not disable certificate or hostname verification as a quick fix for production issues.** Instead, verify the CA, SAN/hostname, certificate chain, listener port, and TLS configuration consistency across nodes.

## 9. Hands-On Verification of Both Connection Approaches

Prepare a running RabbitMQ instance, the `orders` vhost (or replace all examples with your assigned vhost), and an account with appropriate access permissions. You do not need to declare exchanges/queues just to **verify the connection**, but you must have the vhost and credentials.

### Experiment A — Connecting via URI

1. Set `RABBITMQ_URI` with a valid scheme, host, port, credentials, and vhost.
2. Run `ConnectRabbitMqByUri` in an application with the RabbitMQ Java Client.
3. Verify the output `Connected to RabbitMQ successfully` and `Channel is open: true`.
4. Open RabbitMQ Management UI → **Connections** to observe the connection **while the program is still running**; the demo program closes the connection immediately upon exit, so it may be too fast to observe in the UI.
5. To test vhost handling, replace the vhost in the URI with a nonexistent name and observe the connection error; restore the valid configuration before continuing.

### Experiment B — Connecting via Multiple Addresses

1. Prepare at least two valid RabbitMQ endpoints from the **same cluster** (if you only have one local broker, you can demonstrate the mechanism through code rather than simulating a real cluster).
2. Set the shared username, password, and vhost in `ConnectionFactory`.
3. Create the corresponding `List<Address>` and call `newConnection(addresses)`.
4. Verify the program opens a connection/channel.
5. In an authorized lab environment, temporarily make **one** endpoint unavailable and run again. The client can try a remaining endpoint; inspect logs/output without logging secrets.
6. When no endpoints remain reachable, verify the application records the error and does not treat it as a successful publish.

**Do not intentionally shut down nodes in a production system or shared cluster** for exercises. You can test on an isolated lab cluster or use hypothetical scenarios for analysis.

### Experiment C — Distinguishing AMQP Traffic from Management UI

| Action | Example Address/Port | Expected Result |
|---|---|---|
| Open management UI in a browser | `http://localhost:15672` | Management UI page if the plugin/port is enabled. |
| Java Client opens an AMQP connection | `amqp://localhost:5672/%2F` + credentials | AMQP handshake and channel open. |
| Java Client mistakenly uses port 15672 | `amqp://localhost:15672/%2F` | Fails to perform a valid AMQP handshake. |
| Java Client uses `amqps://` on a non-TLS listener | `amqps://localhost:5672/%2F` | TLS handshake fails. |

The examples in the table assume a local environment using default ports. A real system may use different ports, proxies, or load balancers; rely on the provided infrastructure configuration.

## 10. Troubleshooting by Symptom

| Symptom | Common Causes | How to Check/Resolve |
|---|---|---|
| `UnknownHostException` | Hostname cannot be resolved; wrong DNS/network. | Check hostname, DNS, and resolution inside the runtime/container running the app. |
| `ConnectException: Connection refused` | No listener at host:port, broker not running, or wrong port mapping. | Verify AMQP listener, Docker port mapping, firewall, and address. |
| `SocketTimeoutException` on connect | Network path blocked, node slow/unresponsive, or timeout too short. | Check reachability, latency, network policy, and connection timeout. |
| Authentication error `ACCESS_REFUSED` / login refused | Wrong user/password or auth mechanism, restricted account. | Check credentials, auth backend, broker logs; do not print passwords. |
| Cannot open vhost | Wrong vhost, nonexistent vhost, or user lacks permissions. | Verify the URI-encoded path, vhost, and permissions in RabbitMQ. |
| TLS handshake / certificate error | Wrong scheme/port, missing CA, chain, hostname, or client certificate. | Check TLS listener and truststore/certificate/hostname verification. |
| Connection succeeds but publish fails | Nonexistent exchange, missing write permission, or channel error. | Check exchange/vhost, permissions, and AMQP error code on the channel. |
| Address list still fails to connect | All nodes unavailable, stale hostnames, inconsistent port/TLS. | Check each endpoint and cluster state, not just the number of elements. |
| Continuous reconnects, many short-lived connections | Misconfigured heartbeat, unstable network, resource exhaustion, or recovery loop. | Check connection logs/metrics, heartbeat timeout, broker memory/disk alarms. |
| Consumer receives duplicate deliveries after reconnect | Delivery was not acked before connection loss. | Ensure idempotency, ack after commit, and safe redelivery handling. |

### Checklist When the Application Cannot Connect

```text
[ ] Using the correct AMQP protocol? (amqp/amqps, not HTTP Management)
[ ] Are hostname/IP and port reachable from the application's own container/VM?
[ ] Are DNS, firewall, and proxy/load balancer configured properly?
[ ] Does the URI properly encode the vhost, username, and password?
[ ] Does the RabbitMQ user have access permissions on the right vhost?
[ ] Are the TLS listener, CA, hostname, and certificates valid?
[ ] If using List<Address>, does every node share the same vhost, account, and TLS policy?
[ ] Are root cause, failure timestamp, and endpoint logged (without exposing secrets)?
[ ] Are automatic recovery/backoff appropriate and observed?
```

A helpful diagnostic practice is to **separate connection errors from channel errors**. Successful login does not mean you have permission to publish to an exchange; opening a channel does not mean topology is right; a successful publisher confirm does not prove the consumer finished processing.

## 11. Design Recommendations for Production Systems

| Decision | Practical Recommendation | Reason |
|---|---|---|
| Configuration source | Standardize configuration via env/secrets/config server. | Avoids hardcoding addresses and secrets in code. |
| Connection count | Reuse connections; use framework pooling/caching where appropriate. | Reduces TCP/AMQP handshake overhead and broker resource usage. |
| Multiple nodes | `Address` list, DNS, or TCP load balancer matching infrastructure. | Provides connection fallback when a node is unavailable. |
| TLS | Use `amqps`/SSL configuration and verify certificates/hostnames. | Protects traffic and authenticates the broker. |
| Vhost | Select the right vhost and apply least-privilege permissions. | Keeps topology isolated and limits blast radius. |
| Heartbeat/recovery | Set reasonable timeouts/intervals and monitor reconnects. | Detects transport failures and recovers in a controlled manner. |
| Message reliability | Publisher confirms, manual acks, idempotency, retry/DLQ. | Connection recovery does not replace business-level guarantees. |
| Data HA | Design quorum queues/replication and test failures. | A node list only selects endpoints; it does not replicate queues. |
| Monitoring | Track connection/channel counts, disconnect rate, auth failures, ready/unacked counts, node resources. | Detects bottlenecks and distinguishes application, network, and cluster issues. |

**Key takeaway:** A URI describes an endpoint and connection parameters; `List<Address>` is a list of endpoints giving the client fallback options when a node is unavailable. Both take the application to the step of opening a **connection**. Only then does the application open a **channel**, publish to an exchange, or consume from a queue. Good connection configuration must be paired with security, recovery, and idempotent message processing so a RabbitMQ system operates reliably when failures occur.
