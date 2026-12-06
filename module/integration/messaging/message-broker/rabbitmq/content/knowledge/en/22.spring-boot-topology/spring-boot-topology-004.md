# Accounts, Virtual Hosts, Broker Addresses, and TLS Configuration

A **Spring Boot** application that wants to send or receive messages through RabbitMQ must answer four questions before declaring exchanges, queues, and bindings: **which broker to connect to, which account to use, which virtual host to operate in, and whether to encrypt/authenticate the connection with TLS?** If any of these four parts is misconfigured, the application may fail to connect, fail to see the queue it needs to read, be denied topology declaration permissions, or fail to verify the server certificate.

This lesson belongs to the **Spring Boot and topology** chapter of the RabbitMQ module. The examples focus on **Spring AMQP over AMQP 0-9-1**, using `spring-boot-starter-rabbitmq`, `RabbitTemplate`, and `@RabbitListener`. They apply directly to asynchronous messaging systems with producers, consumers, exchanges, queues, bindings, routing, publisher confirms, ACKs, retries, and DLQs. Do not confuse the `spring.rabbitmq.*` property group with `spring.amqp.*`, which is intended for AMQP 1.0 clients in newer Spring Boot versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authentication** (verifying a user) from **authorization** (granting access to a vhost and RabbitMQ resources).
2. Create an application account, virtual host, and `configure/write/read` permissions; explain how permissions relate to declaring exchanges, queues, bindings, and publishing/consuming.
3. Configure `host`, `port`, `addresses`, `username`, `password`, and `virtual-host` via `application.yml` and environment variables.
4. Distinguish `amqp://` on port 5672 from `amqps://` on port 5671; configure a RabbitMQ TLS listener and a Spring Boot **SSL bundle**.
5. Explain the differences between **server-authenticating TLS**, **client-authenticating mTLS**, and RabbitMQ AMQP account authentication.
6. Verify connections, certificates, vhost permissions, DNS/TCP/TLS errors, and permission errors when Spring auto-declares topology.

## 2. End-to-End Diagram of a Spring Boot → RabbitMQ Connection

```mermaid
flowchart LR
    A["Spring Boot application"] -->|"DNS + TCP :5671"| B["TLS listener on broker"]
    B -->|"Server certificate / CA / hostname"| T["TLS handshake"]
    T -->|"AMQP login: user/password"| U["Account authentication"]
    U -->|"Open virtual host"| V["Vhost: orders-dev"]
    V -->|"configure/write/read"| X["Exchange: orders.events"]
    X -->|"binding: created"| Q["Queue: orders.created"]
    Q --> C["Spring @RabbitListener"]
```

The path of a connection spans several distinct layers:

| Layer | Configuration / check | Common failure symptoms |
|---|---|---|
| Network | DNS, host, port, firewall, Kubernetes Service / Load Balancer | `UnknownHostException`, timeout, `Connection refused` |
| TLS (if enabled) | Trusted CA, certificate chain, expiration, SAN/hostname, client certificate for mTLS | `SSLHandshakeException`, `PKIX path building failed` |
| AMQP authentication | Username/password or SASL mechanism supported by the broker | `ACCESS_REFUSED - Login was refused` |
| AMQP virtual host | Vhost exists, user is permitted access | `ACCESS_REFUSED` when opening connection/vhost |
| Resource permissions | `configure/write/read` regexes within the vhost | `ACCESS_REFUSED` on `queue.declare`, `basic.publish`, or `basic.consume` |

**TLS does not grant queue access permissions**, and a valid user is not automatically allowed to perform every operation inside a vhost.

## 3. RabbitMQ Accounts: Use a Dedicated Identity for the Application

On a newly initialized RabbitMQ node, the broker usually has the default `/` vhost and the `guest/guest` user. By default, **the `guest` user can only log in from a loopback interface**; another Spring Boot container or remote machine will be rejected even with the correct password. Therefore, create a dedicated account for the application and grant appropriate permissions.

Separate identities by role:

- **Service account:** used by the application to publish/consume; do not assign administrative tags unless needed.
- **Operator/administrator:** used to create vhosts, users, permissions, policies, and manage the broker.
- **Monitoring account:** used only for observability within the necessary permission scope.

In production environments, create separate accounts per service or business boundary, use random passwords, store them in a secret manager, and rotate them per procedure. Avoid putting usernames/passwords in URIs, logs, source code, Docker images, or committed files.

### Authentication vs. Authorization

**Authentication** verifies who an account is—for example, `orders_app` supplying the right password. **Authorization** determines whether that account is allowed to use the `orders-dev` vhost and which named resources it may operate on.

The three standard RabbitMQ permissions are declared using **regular expressions** over resource names:

| Permission | Meaning in AMQP 0-9-1 | Examples |
|---|---|---|
| `configure` | Declare or delete exchanges/queues | `exchange.declare`, `queue.declare` |
| `write` | Publish to an exchange; binding to a queue requires write on the queue | `basic.publish`, `queue.bind` |
| `read` | Consume/get from a queue; binding also requires read on the source exchange | `basic.consume`, `basic.get`, `queue.bind` |

For `queue.bind`, the user needs **write on the destination queue** and **read on the source exchange**. If a queue is declared with a dead-letter exchange (DLX), the broker also checks permissions related to the DLX and queue. Therefore, granting permissions only for the message-receiving queue while asking Spring to auto-create bindings can cause startup failures.

User tags such as `administrator`/`management` apply to the management UI/API according to their respective roles; **tags do not replace `configure/write/read` permissions on a vhost**.

## 4. Virtual Hosts Are Logically Isolated Topology Spaces

A RabbitMQ broker/cluster can host multiple **virtual hosts (vhosts)**. Each vhost has its own namespace for exchanges, queues, bindings, policies, and user permissions. Vhosts help logically separate applications or environments, but **they are not separate RabbitMQ clusters**: they still share the node/cluster's CPU, RAM, disk, and network.

Example:

```text
RabbitMQ cluster
├── vhost "/"
│   └── default resources
├── vhost "orders-dev"
│   ├── exchange: orders.events
│   └── queue:    orders.created
└── vhost "orders-prod"
    ├── exchange: orders.events
    └── queue:    orders.created

The same name "orders.created" in 2 vhosts
-> 2 distinct queues, sharing no messages.
```

An AMQP connection attaches to only **one vhost**. To communicate between two vhosts, an application needs a separate connection to re-publish messages, or an appropriate integration tool such as Shovel. Vhosts do not automatically share messages or bindings.

Do not treat a vhost name as a filesystem path. `/` is a special yet valid vhost name; a name like `orders-dev` is simpler when passed in a URI. When embedding a vhost in an AMQP URI, special characters must be **percent-encoded**: the `/` vhost is represented as `/%2F` in a URI. When using the separate `spring.rabbitmq.virtual-host` property, simply specify the exact vhost name, such as `"/"` or `"orders-dev"`.

## 5. Hands-On: Creating a Vhost, User, and Permissions

The experiment below uses a local RabbitMQ instance. If you already have a separate container/broker, substitute the container name or run `rabbitmqctl` directly on that broker.

```bash
docker run -d --name rabbitmq-topology-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management

# Create a dedicated vhost for the lab.
docker exec rabbitmq-topology-lab rabbitmqctl add_vhost orders-dev

# Run in an interactive terminal: the command prompts for a password,
# avoiding writing the password directly on the command line.
docker exec -it rabbitmq-topology-lab rabbitmqctl add_user orders_app

# Grant permissions for the demo to both declare topology and publish/consume.
docker exec rabbitmq-topology-lab rabbitmqctl set_permissions \
  -p orders-dev orders_app \
  '^orders\.(events|created)$' \
  '^orders\.(events|created)$' \
  '^orders\.(events|created)$'

# Inspect permissions on the vhost.
docker exec rabbitmq-topology-lab rabbitmqctl list_permissions -p orders-dev
docker exec rabbitmq-topology-lab rabbitmqctl list_user_permissions orders_app
```

**Explanation:** the example grants `orders_app` permissions on exactly two resources: `orders.events` and `orders.created`. In this lesson, the `orders.events` exchange will be of type `direct`, the `orders.created` queue will be `durable`, and the binding will use routing key `created`. The regex `^orders\.(events|created)$` matches those exact two names; adding retry/DLQ queues or other exchanges requires expanding permissions accordingly.

When deploying via CI/CD, bootstrap definitions, or GitOps, users/vhosts/permissions can be created from a dedicated provisioning step. RabbitMQ supports management via CLI, the Management HTTP API, and definitions import. Do not force a Spring application to hold an administrator account just to create users and vhosts at startup.

### Least-Privilege Permissions When Separating Producer and Consumer

Suppose topology has already been declared by an administrator:

| Account | Configure | Write | Read | Task |
|---|---|---|---|---|
| `orders_publisher` | `^$` | `^orders\.events$` | `^$` | Only publish to the exchange |
| `orders_consumer` | `^$` | `^$` | `^orders\.created$` | Only consume from the queue |
| `orders_topology` | Regex of resources to create | Target queue of binding | Source exchange of binding | Declare exchange, queue, binding |

`^$` is a regex that matches no ordinary resource name and is commonly used to **grant no permission** in that category. If you run Spring Boot with `Queue`, `Exchange`, and `Binding` beans auto-declared by `RabbitAdmin`, the two restricted runtime users in the table above **are not sufficient to self-declare topology**. In that case, separate provisioning from runtime or configure applications that only publish/consume not to auto-declare.

## 6. Configuring Spring Boot for a Single Broker Address

Add the starter to the Spring Boot application's `pom.xml` (version managed by the Spring Boot BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Spring Boot auto-configures the RabbitMQ connection via `CachingConnectionFactory`, `RabbitTemplate`, listener containers, and `RabbitAdmin` based on available beans and features.

Create `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:orders_app}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-dev}
    connection-timeout: 5s
    requested-heartbeat: 30s
```

When running locally, set the `RABBITMQ_PASSWORD` environment variable to the password entered when creating the user. When running on the host machine, `localhost:5672` is the broker's Docker published port; when running inside another container on the same Docker network, use the RabbitMQ container's **DNS/service name** instead of `localhost`. On Kubernetes, you typically use the Service DNS, such as `rabbitmq.messaging.svc.cluster.local`, along with the exposed port.

| Property | Meaning | Example |
|---|---|---|
| `spring.rabbitmq.host` | DNS/IP of a single broker | `rabbitmq.internal` |
| `spring.rabbitmq.port` | AMQP 0-9-1 listener port | `5672` (TCP), `5671` (TLS) |
| `spring.rabbitmq.username` | User for RabbitMQ authentication | `orders_app` |
| `spring.rabbitmq.password` | User secret | Environment variable / secret manager |
| `spring.rabbitmq.virtual-host` | Vhost **that already exists** on the broker | `orders-dev` |
| `spring.rabbitmq.connection-timeout` | Time limit for establishing the connection | `5s` |
| `spring.rabbitmq.requested-heartbeat` | Requested heartbeat; actual value is negotiated by both sides | `30s` |

**Note:** `spring.rabbitmq.virtual-host` does not create a new vhost. The vhost and user permissions must be provisioned beforehand. Spring can create exchanges/queues/bindings inside the vhost if the application has permission, but it does not create the vhost itself.

## 7. Configuring Multiple Broker Addresses (`addresses`)

In a RabbitMQ cluster, the application can be configured with a list of addresses to connect to an available node:

```yaml
spring:
  rabbitmq:
    addresses: "amqp://rabbit-1.internal:5672,amqp://rabbit-2.internal:5672,amqp://rabbit-3.internal:5672"
    username: ${RABBITMQ_USERNAME:orders_app}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-dev
```

When `spring.rabbitmq.addresses` is set, Spring Boot **ignores `host` and `port`**. The address list assists in picking a broker when opening a connection and reconnecting; it is not a mechanism that sends each message to all nodes, nor does it replace quorum queue or stream replication.

If you use DNS/a load balancer, you can configure a single infrastructure-managed endpoint:

```yaml
spring:
  rabbitmq:
    host: rabbitmq-lb.internal
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-dev
```

**Choose an address valid from where the application runs.** `localhost` inside an application container refers only to that container itself, not a RabbitMQ instance running in another container. When a broker cluster sits behind a load balancer, each TCP connection still connects to one node; RabbitMQ manages routing and data replication on the broker side.

With `amqp://` or `amqps://` URIs, certain syntaxes allow embedding credentials/vhost in the URI. To keep secret management clean and avoid percent-encoding mistakes, the examples above **keep username, password, and virtual-host as separate properties**. Do not embed passwords in `addresses` or log full URIs containing passwords.

## 8. TLS: Encrypting Traffic and Authenticating the Broker

RabbitMQ AMQP 0-9-1 can operate over plain TCP or TLS:

| Connection | URI | Common port | Characteristics |
|---|---|---|---|
| AMQP without TLS | `amqp://` | `5672` | Unencrypted traffic on the wire |
| AMQP with TLS | `amqps://` | `5671` | Encrypted; verifies server certificate when client checks properly |

Ports are common conventions and can be changed on the broker. **Changing the port to 5671 alone is not enough**: RabbitMQ must have a TLS listener, and Spring Boot must enable TLS with appropriate trust material.

### 8.1. Server Certificate, CA, and Hostname Verification

When TLS is enabled, the broker presents a **server certificate**. The client must verify at least:

1. The certificate is valid and unexpired, with a valid signature chaining to a configured trusted CA.
2. The DNS name the application connects to matches a **Subject Alternative Name (SAN)** on the certificate (or passes an equivalent hostname check).
3. The certificate was issued for the target broker rather than an arbitrary certificate.

For example, if the application connects to `rabbitmq.prod.internal`, the certificate must include that corresponding DNS name in its SAN. If connecting directly by IP address, a valid IP SAN is required. Trusting the CA alone **does not automatically mean** the server name matches the certificate; keep client/framework hostname checks active according to the library version in use.

Do not work around certificate errors by setting `validate-server-certificate: false`, disabling hostname verification, or trusting all certificates. The right fix is a trusted CA, the right truststore path, and a certificate with the right SAN.

### 8.2. Configuring the TLS Listener on RabbitMQ

Minimal example in `rabbitmq.conf` **on the broker machine**:

```ini
# TLS listener for AMQP 0-9-1
listeners.ssl.default = 5671

# CA, server certificate, and private key must exist on the broker.
ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile   = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile    = /etc/rabbitmq/certs/server-key.pem

# Verify client certificate if presented,
# but do not require a client certificate when using username/password.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false
```

The configuration above **only illustrates the TLS listener** and does not include provisioning valid certificates. You must mount/provide the CA, server certificate, and private key, set proper permissions, and protect the private key. In production, you can set `listeners.tcp = none` if you want to allow AMQPS only; `amqp://...:5672` clients will then be unable to connect.

Broker diagnostic commands (on a TLS-configured environment):

```bash
rabbitmq-diagnostics listeners
rabbitmqctl list_connections name user vhost ssl ssl_protocol
```

In the `list_connections` output, the `ssl` field should indicate the connection uses TLS; `ssl_protocol` shows the negotiated TLS version. Port 15672 is for RabbitMQ Management HTTP, not AMQP/TLS; if Management runs over HTTPS, that is a separate listener/configuration.

## 9. Configuring TLS in Spring Boot Using SSL Bundles

Spring Boot supports **SSL bundles** to centralize truststore/keystore configuration across multiple client types. For RabbitMQ using `spring.rabbitmq.*`, the bundle name is referenced via `spring.rabbitmq.ssl.bundle`.

Example where the broker uses a certificate signed by an internal CA and the application container has `/etc/ssl/rabbitmq/ca.pem`:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-client
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
```

Here, the **truststore** is the trusted CA used to verify the **broker's certificate**. The server still authenticates username/password at the AMQP layer. For certificates issued by public CAs already present in the JVM truststore, a custom CA may not be needed, though proper TLS and hostname configuration are still required.

With multiple nodes, combine an SSL bundle and `amqps` addresses:

```yaml
spring:
  rabbitmq:
    addresses: "amqps://rabbit-1.prod.internal:5671,amqps://rabbit-2.prod.internal:5671"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-client
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
```

Every DNS name in `addresses` must be covered by the corresponding broker's certificate. Ensure certificates, DNS, listeners, and CA remain consistent across nodes.

### JKS/PKCS12 SSL Bundles

If your organization manages CAs via a Java truststore, use a JKS bundle instead of PEM:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-jks
  ssl:
    bundle:
      jks:
        rabbitmq-jks:
          truststore:
            location: file:/etc/ssl/rabbitmq/truststore.p12
            password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

For older Spring Boot releases that do not yet support SSL bundles, you can directly configure `spring.rabbitmq.ssl.trust-store`, `trust-store-password`, `trust-store-type`, and `ssl.enabled` per that Spring Boot version's property reference. Do not mix alternative configurations without verifying precedence.

## 10. How Does mTLS Differ from TLS with Username/Password?

**TLS server authentication**: the application authenticates the broker via CA/certificate; the application can still perform AMQP login using `username/password` inside the encrypted TLS channel.

**Mutual TLS (mTLS)**: the broker also requires the application to present a **client certificate**. Both sides authenticate identities at the TLS layer. The client certificate must have its matching private key and be trusted by the broker.

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant RMQ as RabbitMQ TLS Listener
    App->>RMQ: ClientHello
    RMQ-->>App: Server certificate
    App->>App: Verify CA + SAN + certificate expiry
    Note over App,RMQ: If mTLS: server requests client certificate
    App->>RMQ: Client certificate + proof-of-private-key
    RMQ->>RMQ: Verify client CA
    Note over App,RMQ: TLS handshake complete
    App->>RMQ: AMQP OPEN / SASL authentication
    RMQ->>RMQ: Check user, vhost, permissions
```

On the broker, mTLS can enforce a client certificate:

```ini
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile   = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile    = /etc/rabbitmq/certs/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

In Spring Boot, add the **client certificate and private key** to the SSL bundle:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.prod.internal
    port: 5671
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-mtls
  ssl:
    bundle:
      pem:
        rabbitmq-mtls:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
          keystore:
            certificate: file:/etc/ssl/rabbitmq/client.pem
            private-key: file:/etc/ssl/rabbitmq/client-key.pem
```

In this configuration, RabbitMQ verifies the client's certificate at the TLS layer, but **the AMQP account still logs in using username/password**. If you want to use the client certificate itself to log into RabbitMQ instead of a password, you must enable and configure the `EXTERNAL` mechanism along with the `rabbitmq_auth_mechanism_ssl` plugin, certificate-to-username mapping, and matching client-side SASL configuration. Do not assume that setting `fail_if_no_peer_cert=true` removes the need for username/password.

### Quick Comparison

| Mechanism | Server certificate | Client certificate | AMQP identity |
|---|---|---|---|
| TCP AMQP without TLS | No | No | Usually username/password |
| TLS + username/password | Yes | Optional | Username/password |
| mTLS + username/password | Yes | Yes | Username/password, plus TLS certificate verification |
| mTLS + SASL EXTERNAL | Yes | Yes | Identity mapped from certificate; requires plugin/additional config |

## 11. Spring Auto-Declaring Topology in the Selected Vhost

When using `spring-boot-starter-rabbitmq`, you can define `Exchange`, `Queue`, and `Binding` beans. Spring AMQP uses `RabbitAdmin` to auto-declare resources on the **connection's vhost**. The connecting user must have permissions suitable for those resources.

Example `OrderTopologyConfiguration.java`:

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderTopologyConfiguration {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";

    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return new Queue(QUEUE, true);
    }

    @Bean
    Binding ordersCreatedBinding(
            DirectExchange ordersEvents, Queue ordersCreatedQueue) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersEvents)
                .with("created");
    }
}
```

Example publisher and consumer:

```java
package example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderMessagingService {
    private final RabbitTemplate rabbitTemplate;

    public OrderMessagingService(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopologyConfiguration.EXCHANGE,
                "created",
                "order-created:" + orderId);
    }

    @RabbitListener(queues = OrderTopologyConfiguration.QUEUE)
    public void consumeCreated(String payload) {
        System.out.println("Received: " + payload);
        // Production: validate, idempotent processing, error handling.
    }
}
```

Verifying the mapping:

1. When `spring.rabbitmq.virtual-host=orders-dev`, the exchange and queue are declared **inside `orders-dev`**.
2. Changing `virtual-host` to `orders-prod` causes the application to look at a different vhost. It does not see `orders.created` in `orders-dev`.
3. User `orders_app` from Section 5 has permissions on `orders.events` and `orders.created`, so it can declare the exchange, queue, and binding, publish to the exchange, and consume from the queue.
4. If a user only has `read` permission on the queue without `configure` on the exchange/queue or `write` on the queue for binding, auto-declare will fail. When managing topology outside the application, disable auto-declare in the appropriate Spring AMQP configuration and keep only runtime permissions.

Do not confuse user permissions with topology. Configuration may authenticate successfully, yet `@RabbitListener` still fails to work if the queue does not exist, the binding is wrong, or `read` permission on the queue is missing.

## 12. Separating Local, Staging, and Production Configurations

A sample configuration layout:

```text
application.yml        shared configuration, contains no secrets
application-local.yml  local broker, amqp:// or host localhost
application-prod.yml   AMQPS, addresses, production vhost, trust bundle
environment/secret     username, password, cert/key paths
```

Local example:

```yaml
# application-local.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:orders_app}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders-dev
```

Production example:

```yaml
# application-prod.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-prod}
    ssl:
      enabled: true
      bundle: rabbitmq-client
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
```

When running in production, supply `RABBITMQ_ADDRESSES` using `amqps://...:5671` URIs reachable from the deployment environment, mount the CA at the exact path, and supply secrets through the deployment platform. The profile name `prod` is only an example; always verify the active profile before startup.

**Managing secrets:** prefer a secret manager, Kubernetes Secrets with access controls, or an equivalent mechanism. Do not commit passwords, client private keys, or keystore files containing private keys to the repository. Do not enable DEBUG logging for all connection options if there is a risk of logging URIs containing passwords.

## 13. Layer-by-Layer Connection Checks

When troubleshooting, inspect in the order **DNS → TCP → TLS → AMQP authentication → vhost → resource permissions → topology** so you do not fix the wrong cause.

### Checking on the Broker

```bash
# Run on a host/container with rabbitmqctl and admin privileges:
rabbitmqctl list_vhosts
rabbitmqctl list_users
rabbitmqctl list_permissions -p orders-dev
rabbitmqctl list_user_permissions orders_app

# Check TCP/TLS listeners and active connections.
rabbitmq-diagnostics listeners
rabbitmqctl list_connections name user vhost ssl ssl_protocol
```

### Checking Network and TLS from Where the Application Runs

```bash
# DNS: must resolve hostname from the application pod/container.
getent hosts rabbitmq.prod.internal

# TCP: verify listener is accepting connections.
nc -vz rabbitmq.prod.internal 5671

# TLS handshake, certificate chain, and hostname:
openssl s_client \
  -connect rabbitmq.prod.internal:5671 \
  -servername rabbitmq.prod.internal \
  -CAfile /etc/ssl/rabbitmq/ca.pem \
  -verify_hostname rabbitmq.prod.internal \
  -verify_return_error
```

Tools like `getent`/`nc`/`openssl` must be available in the environment being tested; if a minimal container lacks them, use a separate debug pod/container on the same network. A `Verify return code: 0 (ok)` result shows that the TLS chain and hostname verified against the specified CA; it does **not** verify username/password, vhost, or RabbitMQ permissions.

### Checking Connectivity Directly from Spring Boot

In an example where topology beans are already declared, you can use `RabbitTemplate` to run a passive queue check:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class RabbitStartupCheck implements ApplicationRunner {
    private final RabbitTemplate rabbitTemplate;

    public RabbitStartupCheck(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        rabbitTemplate.execute(channel -> {
            channel.queueDeclarePassive("orders.created");
            return null;
        });
        System.out.println("RabbitMQ connection and queue check passed");
    }
}
```

This code forces the application to actually open a channel and check the queue. In practice, Spring AMQP connections can be created **on demand**, so seeing application startup succeed is not enough to conclude the broker is always reachable. Passive declare also requires corresponding permissions depending on the RabbitMQ version and only checks an existing queue; if the application is not permitted to inspect topology, choose a check compatible with its actual permissions.

## 14. Common Errors and Causes

| Symptom | Common cause | Resolution |
|---|---|---|
| `UnknownHostException` | Wrong broker DNS; cannot resolve from pod/container | Verify DNS and actual Service name |
| `Connection refused` or timeout | Wrong host/port, listener not open, firewall/network policy | Check port 5672/5671, listener, and network path |
| `guest/guest` works on host but fails from another container | `guest` user is restricted to loopback by default | Create a dedicated service account and grant vhost permissions |
| `ACCESS_REFUSED - Login was refused` | Wrong user/password or auth backend | Check secret, user existence, and broker auth log |
| `ACCESS_REFUSED` when opening vhost | Wrong vhost name or user lacks access in that vhost | Create the right vhost, check `list_user_permissions` |
| Login succeeds but `queue.declare` is denied | User lacks `configure` on the queue | Grant permission on the exact resources or provision topology outside the app |
| `queue.bind` is denied | Missing `write` on queue or `read` on exchange | Check permission regexes for both resources |
| `@RabbitListener` cannot find queue | Wrong vhost, undeclared queue, auto-declare failed | Check vhost, queue name, permissions, and Spring `RabbitAdmin` |
| `SSLHandshakeException` / `PKIX path building failed` | Wrong/missing CA, incomplete certificate chain | Check truststore/bundle and certificate chain |
| Hostname verification failed | Connected DNS is missing from server certificate SAN | Use the matching hostname or reissue certificate with proper SAN |
| `bad_certificate` / `certificate_required` under mTLS | Client didn't send cert, wrong CA, or missing private key | Supply valid client cert/key, check broker mTLS requirements |
| TLS client connects to plain port 5672 | Port 5672 does not have TLS enabled | Use the actual TLS listener (usually 5671) |
| `host` is set properly but app connects to another node | `spring.rabbitmq.addresses` is configured | Check effective config, because `addresses` overrides `host/port` |
| App declares only part of the topology | Regex doesn't cover exchange/queue/DLX or binding | Match every command against the `configure/write/read` table |
| Password rotated but old connection still works | Password is checked on connection authentication; changes usually affect new connections | Manage connection lifecycle and perform a controlled rolling restart |

**Regarding TLS errors:** never disable certificate verification or force an outdated TLS version just to get the program connected. Fix the CA, SAN, certificate, and broker listener policy properly.

## 15. Comprehensive Hands-On Lab

Practice in stages:

1. Start local RabbitMQ, create vhost `orders-dev` and user `orders_app` with appropriate permissions per Section 5.
2. Create a Spring Boot app with `spring-boot-starter-rabbitmq`; use `application.yml` from Section 6 and the `RABBITMQ_PASSWORD` variable.
3. Add `OrderTopologyConfiguration` and `OrderMessagingService`, and run the app. Call `publishCreated("O-1001")` from a business flow/test to send an event.
4. Verify in Management that the exchange and queue are in vhost `orders-dev`, the `created` binding is correct, and `@RabbitListener` receives the message.
5. Change the vhost configuration to a name that has not been created and observe the error. Then create the vhost without granting permissions, observe the auth/permission error, and fix the root cause properly.
6. Try separating publisher/consumer users with runtime-only permissions as in Section 5. If Spring auto-declares topology, observe the permission error and switch to provisioning topology with a dedicated account.
7. In a separate environment with a valid CA and server certificate, enable the port 5671 TLS listener and use an SSL bundle; verify with `openssl s_client` and `list_connections` on the broker.
8. With mTLS, require client certs on the broker, configure client certificate/private key in the SSL bundle, and observe the behavior when the certificate is missing.

**Analysis question:** if an application reads queue `orders.created` in vhost `orders-dev` while a producer publishes to an exchange of the same name in `orders-prod`, why won't the consumer see the message? Which vhost, routing configuration, or permissions must change for the two sides to actually meet?

## 16. Knowledge Self-Check

1. What is the difference between username/password authentication and `configure/write/read` permissions?
2. Why is `guest` usually limited to loopback connections?
3. Does a newly created user automatically get permission to access vhost `orders-dev`?
4. Can two vhosts hold queues with the same name `orders.created`? Do they share messages?
5. When `spring.rabbitmq.addresses` is set, does Spring Boot still use `host/port`?
6. Why might an application connect to TLS port 5671 and still fail with a certificate error?
7. Why does mTLS not automatically replace AMQP username/password?
8. Why can `@RabbitListener` fail with a permission error even when the user connects to the vhost successfully?
9. Why can't a client that only has `read` permission on a queue create a binding between that queue and an exchange?
10. Why can't `localhost` be used to connect to RabbitMQ running in another container?

**Suggested answers:** (1) Authentication identifies the user, authorization restricts actions/resources; (2) RabbitMQ restricts the default user to loopback; (3) no, `set_permissions` must be granted; (4) yes, independently; (5) no, `addresses` takes precedence; (6) untrusted CA, expired cert, or SAN mismatch; (7) mTLS authenticates at the TLS layer—using the certificate as the AMQP identity requires configuring SASL EXTERNAL; (8) missing `configure/write/read` during auto-declare; (9) binding requires `write` on the queue and `read` on the exchange; (10) `localhost` is always the loopback of the container running the client itself.

## 17. Key Takeaways

- Create dedicated application users and grant permissions **by vhost and resource name**; never use `guest/guest` for remote or production workloads.
- `virtual-host` defines the namespace of exchanges, queues, bindings, and policies accessible to a connection. A vhost provides logical isolation, not physical cluster resource isolation.
- For Spring Boot RabbitMQ AMQP 0-9-1, use `spring.rabbitmq.*`; `addresses` overrides `host/port` and can list multiple broker endpoints.
- For TLS, use `amqps://` or enable `ssl.enabled`, configure a truststore/SSL bundle, and verify both the certificate chain and hostname.
- For mTLS, add the client certificate/private key; if you want the certificate to replace AMQP login credentials, configure **SASL EXTERNAL** separately.
- When Spring auto-declares topology, the user needs sufficient `configure/write/read` permissions. To keep runtime permissions minimal, provision topology via a separate account or pipeline.
- When diagnosing failures, walk from **DNS/TCP → TLS → authentication → vhost → permissions → topology** to pinpoint the exact failing layer.

## References

- [Spring Boot — AMQP (RabbitMQ AMQP 0.9.1)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starters, `spring.rabbitmq.*`, broker addresses, and auto-configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): list of RabbitMQ and TLS properties.
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): PEM/JKS SSL bundles, truststores, and keystores.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): default user, `configure/write/read`, permission table by AMQP operation.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): resource namespaces, creating vhosts, and access control.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS listener, certificate verification, mTLS, and SASL EXTERNAL.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): TCP/TLS listeners and broker ports.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection factories, SSL, and connection management.
