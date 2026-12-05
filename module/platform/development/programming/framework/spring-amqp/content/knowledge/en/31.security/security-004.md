# mTLS or Other Authentication Mechanisms Based on Client/Broker Capabilities

> **Chapter:** Security  
> **Technologies:** Spring AMQP, Spring Boot, RabbitMQ  
> **Focus:** Distinguishing TLS transport protection, mutual TLS (mTLS) authentication, AMQP/SASL login mechanisms, and RabbitMQ authorization. Implementing secure connections for `RabbitTemplate` and `@RabbitListener`, while selecting username/password, X.509 `EXTERNAL`, OAuth 2.0/JWT, or LDAP based on the capabilities of **both client and broker**.

## 1. Why Does a TLS Connection Not Automatically Mean Certificate-Based App Authentication?

Suppose `PaymentService` uses Spring AMQP to publish to the `payments.events` exchange, and a consumer uses `@RabbitListener` to process payment events. An operator enables TLS on RabbitMQ and configures a certificate in Spring Boot, then concludes: "Now every application logs in via mTLS and we no longer need to manage access permissions." This conclusion is wrong at **two different layers**:

1. **TLS secures the transport:** the client verifies the **server** identity of RabbitMQ via the server certificate; data is encrypted and integrity-protected. This is **server-authenticated TLS** and does not necessarily involve a client certificate.
2. **mTLS verifies both sides:** the broker requests and verifies a **client certificate** during the TLS handshake. However, to use that identity as a **RabbitMQ user** instead of a username/password, the client and broker must also agree on an **application authentication mechanism**, such as SASL `EXTERNAL` with RabbitMQ's X.509 plugin.

After authentication succeeds, RabbitMQ still checks **authorization**: which virtual hosts the user can access, which exchanges/queues it can `configure`, which exchanges it can `write` to, and which queues it can `read` from. No certificate automatically grants full permissions to publish, consume, declare exchanges, bind queues, or dead-letter.

**Lesson goal:** choose an appropriate authentication model, configure TLS/mTLS securely on both the broker and Java client, separate identity from permissions, test with `RabbitTemplate` and `@RabbitListener`, diagnose handshake/`ACCESS_REFUSED` errors, and plan certificate/token rotation without breaking message flows.

## 2. Layered Security Model

```mermaid
flowchart LR
    A["Spring application"] -->|"TLS/mTLS: verify peer, encrypt"| B["RabbitMQ listener"]
    B --> C{"AMQP authentication"}
    C -->|"PLAIN/AMQPLAIN"| D["User/password backend"]
    C -->|"EXTERNAL"| E["X.509 certificate identity"]
    C -->|"JWT via supported mechanism"| F["OAuth2 backend"]
    D --> G{"Authorize user in vhost"}
    E --> G
    F --> G
    G -->|"write"| X["Exchange"]
    G -->|"read"| Q["Queue"]
    G -->|"configure"| T["Exchange/queue/binding lifecycle"]
```

| Layer | Question addressed | Common mechanisms | What must not be assumed |
| --- | --- | --- | --- |
| Transport encryption | Can wire data be eavesdropped or tampered with? | TLS 1.2/1.3 with secure ciphers and configuration. | Does not prove the app user has queue access rights. |
| Broker identity | Is this truly the broker the client intends to reach? | CA/truststore, SAN/hostname verification of server certificate. | Does not verify the client's identity. |
| Client identity at TLS | Does the client possess the private key for a trusted cert? | mTLS, client CA, `verify_peer`, and `fail_if_no_peer_cert`. | Does not automatically replace AMQP login. |
| Application authentication | Which user does the broker assign to the connection? | `PLAIN`, `EXTERNAL`, token/JWT, and the appropriate backend. | Does not grant permissions across all vhosts. |
| Authorization | Which operations can the user perform on which resources? | Vhosts, `configure/write/read` regexes, topic permissions, policies. | Cannot be "fixed" by disabling TLS checks. |
| Business safety | Can messages be duplicated, and is data processed correctly? | Publisher confirms, acknowledgements, retries, idempotency, DLQ, transactions/outbox. | TLS/mTLS does not guarantee exactly-once delivery or effect. |

**Authentication** answers "who are you?", while **authorization** answers "what are you allowed to do?". A valid certificate is only part of authentication. You must also enforce least-privilege permissions on Shovel/Federation connections, administrative apps, producers, consumers, and observability tools.

## 3. Authentication Options: Choosing Based on Actual Capabilities

RabbitMQ supports multiple authentication/authorization backends. With Spring AMQP, the available mechanisms depend on the **wire protocol** (AMQP 0-9-1, RabbitMQ AMQP 1.0, MQTT/STOMP, etc.), the corresponding **Java client**, and broker plugin configuration. Do not assume a single `spring.rabbitmq.*` property works across all protocols.

| Option | TLS required? | How RabbitMQ obtains identity | Deployment prerequisites | Best suited when |
| --- | --- | --- | --- | --- |
| **Username/password over TLS**, typically SASL `PLAIN` | **Must use TLS in production** to protect passwords on the wire. | Validates username/password against internal backend or LDAP/HTTP backend as configured. | Broker allows PLAIN; client has credentials, vhost, and permissions. | Simple, broadly compatible, easy secret manager integration. |
| **mTLS + still using PLAIN** | Yes, both sides exchange and verify certificates. | Even though the client presents a cert, RabbitMQ still logs in using username/password. | Server requires cert, client has keypair/trust; PLAIN remains enabled. | Need an extra device/service verification layer without switching to certificate-only login yet. |
| **mTLS + X.509 `EXTERNAL`** | Yes, broker must verify the client certificate. | Plugin `rabbitmq_auth_mechanism_ssl` extracts identity (DN/CN/SAN) as the RabbitMQ user; password is ignored. | Plugin + `EXTERNAL` on broker; client selects `EXTERNAL`; matching user/backend permissions. | Want PKI-based workload identity and less application password management. |
| **OAuth 2.0/JWT** | Yes, TLS is required to protect tokens. | `rabbitmq_auth_backend_oauth2` verifies JWT token and scopes/permissions. | IdP, properly configured plugin/broker, client able to fetch and refresh tokens. | Infrastructure uses OAuth/OIDC, service identities, short-lived credentials. |
| **LDAP/HTTP auth backend** | Yes for AMQP traffic and for the broker-to-backend link over untrusted networks. | Client usually still sends username/password via PLAIN; **the broker** queries the backend. | Backend plugin and broker–directory/API connectivity. | Centralized identity needing synchronized account/permission rules. |

**LDAP is not a separate SASL mechanism that `RabbitTemplate` enables on its own.** It is a RabbitMQ server-side authentication/authorization backend: the Java client still uses a login mechanism accepted by the server. Similarly, OAuth/OIDC login for the **Management UI** does not mean Java AMQP clients automatically obtain JWTs; token acquisition and lifecycle must be integrated separately.

AMQP 0-9-1 commonly uses SASL `PLAIN` or `AMQPLAIN`; `EXTERNAL` requires the plugin and support on both sides. RabbitMQ AMQP 1.0 has its own negotiation and client API (e.g., `RabbitAmqpTemplate` instead of `RabbitTemplate`); when designing `EXTERNAL` or tokens with AMQP 1.0, **check the exact SASL/TLS capabilities of the library and version in use**, rather than copying `DefaultSaslConfig` APIs from the 0-9-1 client to the 1.0 client.

## 4. Two Common TLS Models and Their Boundaries

### 4.1. Server-Authenticated TLS + PLAIN

```text
Spring app                               RabbitMQ
  Trust CA -------- verifies ----------> Server certificate + private key
  Encrypted TLS channel ============================================>
  AMQP SASL PLAIN (username/password) ------------------------------>
                                       User backend + vhost permissions
```

The application has a truststore containing the CA to verify the server certificate, but **does not need to send its own certificate**. The broker can use `ssl_options.verify = verify_none`, or set `verify_peer` with `fail_if_no_peer_cert=false` if it wants to validate a certificate when provided without requiring every client to have one. For production security, choose one consistent policy and avoid listeners that create ambiguity about client certificate requirements.

### 4.2. Mutual TLS + SASL EXTERNAL

```mermaid
sequenceDiagram
    participant A as Spring AMQP client
    participant B as RabbitMQ TLS listener
    participant U as RabbitMQ auth backend

    A->>B: TLS ClientHello + SNI
    B-->>A: Server certificate and client certificate request
    A->>A: Verify broker CA, hostname/SAN
    A->>B: Client certificate + proof of private-key possession
    B->>B: Verify client CA, chain, validity, key usage
    A->>B: AMQP SASL EXTERNAL
    B->>U: Map CN/DN/SAN to username, look up permissions
    U-->>B: Identity and permissions
    B-->>A: Connection opens once checks pass
```

In this model, the broker needs **two configuration layers**: (1) a TLS listener requiring/verifying client certificates, and (2) the `EXTERNAL` mechanism plus the plugin mapping certificates to RabbitMQ users. The client must (1) possess a keypair and trust the server CA, and (2) actively select `EXTERNAL` during protocol handshake. Doing only half of this can result in rejected connections or silent fallback to PLAIN if the server still allows it.

### 4.3. Why Does TLS Termination at a Proxy Need Careful Review?

When a proxy/load balancer **terminates TLS** from the app and opens a separate TLS connection to RabbitMQ, RabbitMQ **does not automatically see the application's original certificate**. mTLS on the app → proxy hop does not mean the broker can use `EXTERNAL` to authenticate the true client. If your architecture requires certificate identity at RabbitMQ, prefer end-to-end TLS to the broker or a supported, independently verified proxy identity-forwarding mechanism with a clear threat model; **never blindly trust an HTTP header carrying a username**.

## 5. Configuring RabbitMQ: From TLS Listener to Certificate-Only Auth

The snippets below are **configuration samples** for test environments or operator-managed deployments. Certificates, CAs, DNS, keys, permissions, and the RabbitMQ version must be prepared beforehand. Never commit private keys, real certificates, or production passwords to a repository.

### 5.1. TLS Listener with Server Certificate Verification (Client Cert Not Yet Mandatory)

Example excerpt in `rabbitmq.conf`:

```ini
# Direct TLS termination at RabbitMQ; standard AMQPS port
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/pki/ca.pem
ssl_options.certfile   = /etc/rabbitmq/pki/server-cert.pem
ssl_options.keyfile    = /etc/rabbitmq/pki/server-key.pem

# Demo: allow clients without a certificate, as SASL PLAIN is still used.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false

auth_mechanisms.1 = PLAIN
```

This is **not mandatory mTLS**: `fail_if_no_peer_cert=false` permits clients not to send a certificate. If a client does send a certificate, the broker still validates it per `verify_peer`. PLAIN passwords travel inside the protected TLS channel. Production setups should configure firewalls and consider `listeners.tcp = none` so **unencrypted port 5672 is not left open** once all clients have migrated to TLS.

```ini
# Enable only once all clients are confirmed not to need plain TCP:
listeners.tcp = none
```

### 5.2. Enabling mTLS + X.509 EXTERNAL Authentication

RabbitMQ needs the certificate authentication plugin (`rabbitmq_auth_mechanism_ssl`). Administrators enable it on the target node/cluster per deployment procedures:

```bash
rabbitmq-plugins enable rabbitmq_auth_mechanism_ssl
```

In `rabbitmq.conf`, replace the policy from the previous section with:

```ini
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/pki/trusted-client-ca.pem
ssl_options.certfile   = /etc/rabbitmq/pki/server-cert.pem
ssl_options.keyfile    = /etc/rabbitmq/pki/server-key.pem
ssl_options.verify     = verify_peer
ssl_options.fail_if_no_peer_cert = true

# Accept only certificate authentication at the AMQP layer.
auth_mechanisms.1 = EXTERNAL

# Extract identity from CN, e.g. client certificate has CN=svc-orders.
ssl_cert_login_from = common_name
```

**Critical requirements:** `ssl_options.fail_if_no_peer_cert = true` instructs the broker to reject TLS clients that omit a certificate; `auth_mechanisms.1 = EXTERNAL` tells the broker to use the identity supplied by the external auth mechanism. `ssl_cert_login_from` also supports `distinguished_name` (subject DN) or `subject_alternative_name` with SAN type/position per plugin configuration. Prefer a **stable, unique identifier structure** per your PKI policy; generic CNs easily cause identity collisions.

In `EXTERNAL` mode, **any password sent by the client is ignored**, yet RabbitMQ must still map the name extracted from the certificate to an existing user in the internal/LDAP/appropriate backend, and that user must hold permissions. A certificate with a valid chain whose user does not exist or lacks vhost permissions **is still rejected**.

If you need to support **both** `EXTERNAL` and `PLAIN` during a migration, you can configure:

```ini
auth_mechanisms.1 = EXTERNAL
auth_mechanisms.2 = PLAIN
```

However, this is **no longer a certificate-only policy**: a client using `PLAIN` can still authenticate with valid credentials. Even though the broker requires a certificate at the TLS layer, `PLAIN` remains permitted at the AMQP layer. The security team must explicitly decide **whether mTLS + PLAIN is acceptable during transition**, rather than equating it with certificate-only login.

## 6. Identity and Authorization: Certificates Do Not Replace Least Privilege

Suppose a certificate uses `CN=svc-orders` and RabbitMQ is configured with `ssl_cert_login_from=common_name`. For the connection to succeed, user `svc-orders` must be provisioned in the chosen backend. With the internal backend, you can use definitions import or administrative tools to create the user; RabbitMQ supports passwordless users for certificate-based login. In a lab with a pre-existing internal account and a randomly generated password, `EXTERNAL` **does not check that password**.

RabbitMQ assigns permissions **per virtual host**, with three regexes per user:

- `configure`: declare/delete or alter queues/exchanges and resources needing configuration privileges.
- `write`: publish to exchanges and write operations defined by the broker.
- `read`: consume from queues and corresponding read operations.

Example grant for a demo app that both publishes and consumes while `RabbitAdmin` declares topology. The user and vhost **have already been created**:

```bash
rabbitmqctl set_permissions -p /orders svc-orders \
  '^(orders\.events|orders\.received)$' \
  '^(orders\.events|orders\.received)$' \
  '^(orders\.events|orders\.received)$'
```

The regex above limits permissions to **two named resources** instead of `.*`. In production, it is usually better to **separate identities** by role: `orders-publisher` has `write` on `orders.events`, `orders-consumer` has `read` on `orders.received`; a separate bootstrap/admin account declares exchanges, queues, bindings, and policies such as DLX. When runtime apps do not need to create topology themselves, set `configure=^$` to limit blast radius if credentials leak.

**Note on bindings:** creating a binding can require `read` on the source exchange and `write` on the destination queue, in addition to `configure` on the declarables. When using `RabbitAdmin` auto-declaration, grant sufficient permissions **only for the topology it manages**; do not change permissions to `.*` across the entire vhost just to silence startup errors without diagnosing the cause.

### 6.1. Check Topic Authorization as Well

`write` permission on a topic exchange **does not automatically mean** any routing key can be published if RabbitMQ enforces **topic permissions**. For tenant-partitioned events (`tenant-A.order.paid`), consider topic permissions or dedicated vhosts to keep one publisher from writing into another tenant's namespace. Relying solely on a `tenantId` JSON payload field without broker-side access control **is not** safe data isolation.

## 7. Spring Boot + `RabbitTemplate`: TLS Connection with Username/Password

First consider the most common setup for Spring AMQP **AMQP 0-9-1**. The application needs the RabbitMQ AMQP 0-9-1 module/starter matching its Spring Boot version (e.g., `spring-boot-starter-rabbitmq` in Boot 4.x; in older Boot lines the starter name may differ). Boot auto-configures `CachingConnectionFactory`, `RabbitTemplate`, and `@RabbitListener` when the appropriate dependency is present.

### 7.1. Trusting the Server CA with an SSL Bundle

```yaml
spring:
  rabbitmq:
    host: mq.internal.example
    port: 5671
    virtual-host: /orders
    username: ${RABBIT_USER}
    password: ${RABBIT_PASSWORD}
    ssl:
      enabled: true
      bundle: rabbit-trust

  ssl:
    bundle:
      pem:
        rabbit-trust:
          truststore:
            certificate: file:/run/secrets/rabbit/ca.pem
```

`spring.rabbitmq.ssl.bundle` points to `spring.ssl.bundle.pem.rabbit-trust`, giving the client the trusted CA to verify the server certificate. **No client private key/certificate is needed** if the broker in Section 5.1 does not require mTLS. Username/password must come from secret injection, never committed to git or logs. Use a hostname matching the server certificate's SAN; never connect by an arbitrary IP when the cert only contains DNS names.

If using PKCS12/JKS keystores/truststores instead of PEM, Spring Boot also supports `spring.ssl.bundle.jks.<name>` with `keystore.location/password` and `truststore.location/password`; pick one clear management style and ensure keystore passwords come from secrets. While Spring Boot also supports `spring.rabbitmq.ssl.key-store`/`trust-store` directly, **avoid mixing multiple TLS configuration sources**, which makes it hard to tell which certificates are actually in effect.

### 7.2. `amqps://` URIs and the Right Namespace

In Spring Boot using AMQP 0-9-1, `spring.rabbitmq.addresses` can contain `amqps://...` URIs; when `addresses` is set, separate `host`/`port` settings may be ignored per Boot rules. Keep usernames/passwords out of URIs in logs/debug output whenever managed properties can be used instead. `amqps://` means **AMQP over TLS**, not **X.509 certificate login**.

If the project uses **RabbitMQ AMQP 1.0**, the corresponding beans and properties in Spring Boot 4.2+ typically live under `spring.amqp.rabbitmq.*` and `RabbitAmqpTemplate`, **not** `spring.rabbitmq.*`/`RabbitTemplate`. The mTLS principles still hold at the TLS layer, but SASL configuration must use the actual AMQP 1.0 client's API.

## 8. Spring Boot + `RabbitTemplate`: mTLS and Login via `EXTERNAL`

To move from TLS + PLAIN to **certificate login**, we must have the Java 0-9-1 client send a certificate **and** choose SASL `EXTERNAL`.

### 8.1. Providing the Client Certificate/Keypair

```yaml
spring:
  rabbitmq:
    host: mq.internal.example
    port: 5671
    virtual-host: /orders
    ssl:
      enabled: true
      bundle: rabbit-mtls

  ssl:
    bundle:
      pem:
        rabbit-mtls:
          keystore:
            certificate: file:/run/secrets/rabbit/client-chain.pem
            private-key: file:/run/secrets/rabbit/client-key.pem
          truststore:
            certificate: file:/run/secrets/rabbit/server-ca.pem
```

`client-chain.pem` contains the client certificate and needed intermediate chain, `client-key.pem` contains the matching private key, and `server-ca.pem` lets the client verify the broker. The client certificate must be trusted by the broker and carry an identity matching the user-mapping policy, e.g., `CN=svc-orders`. The server certificate should contain a SAN matching `mq.internal.example`; never disable hostname verification.

**This YAML only configures mTLS.** Spring Boot does not infer from the presence of a keypair that the application wants AMQP login via `EXTERNAL`. You must configure the next step. On the broker, the `EXTERNAL` plugin and policy from Section 5.2 must also be active.

### 8.2. Selecting SASL `EXTERNAL` in the Java 0-9-1 Client

Example for **Spring Boot 4.2+** when using the auto-configured native RabbitMQ 0-9-1 `ConnectionFactory`:

```java
import com.rabbitmq.client.DefaultSaslConfig;
import org.springframework.boot.rabbitmq.autoconfigure.ConnectionFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitClientAuthConfig {
    @Bean
    ConnectionFactoryCustomizer x509ExternalAuth() {
        return nativeFactory -> nativeFactory.setSaslConfig(
                DefaultSaslConfig.EXTERNAL);
    }
}
```

This customizer modifies the **native `com.rabbitmq.client.ConnectionFactory`** used by Boot to build `CachingConnectionFactory`. The TLS certificate/truststore remains configured via the SSL bundle in Section 8.1; `setSaslConfig(DefaultSaslConfig.EXTERNAL)` only changes the **AMQP authentication mechanism**. With Spring Boot **3.x** or manual configuration, the `ConnectionFactoryCustomizer` package/hook into the native factory differs; check your running version instead of copying Boot 4.2 imports into Boot 3.x.

If constructing the bean manually instead of using auto-configuration, the equivalent principle is:

```java
// Conceptual pattern: nativeFactory configured with an SSLContext holding keypair and CA.
com.rabbitmq.client.ConnectionFactory nativeFactory =
        new com.rabbitmq.client.ConnectionFactory();
nativeFactory.setHost("mq.internal.example");
nativeFactory.setPort(5671);
nativeFactory.setVirtualHost("/orders");
nativeFactory.useSslProtocol(sslContext);  // sslContext includes KeyManager + TrustManager
nativeFactory.setSaslConfig(com.rabbitmq.client.DefaultSaslConfig.EXTERNAL);

org.springframework.amqp.rabbit.connection.CachingConnectionFactory springFactory =
        new org.springframework.amqp.rabbit.connection.CachingConnectionFactory(
                nativeFactory);
```

This snippet **illustrates API wiring**, not a complete Java class: `sslContext` must be built securely from keystore/truststore (for instance via Spring Boot's `SslBundle.createSslContext()`), and `springFactory` registered as a Spring bean with proper lifecycle management. When using the native factory with `useSslProtocol(sslContext)`, ensure **hostname verification** is enabled per your client version and TLS setup; recent Java client releases lean toward secure-by-default TLS. Never use `useTlsWithNoVerification()` or `skipServerCertificateValidation=true` in production.

**Remember:** passwords are no longer used when `EXTERNAL` works properly; if the broker does not enable `EXTERNAL`, or the client still selects `PLAIN`, the connection may fail even though the TLS handshake succeeded. Supporting a temporary fallback must be a **controlled security decision**, never silently adding PLAIN on the server while claiming certificate-only login.

## 9. `RabbitTemplate` and `@RabbitListener` Running Over a Secured Connection

The difference with TLS/mTLS lies mainly in the **connection factory**, not in the send/receive method names. Once the connection is authenticated and authorized, exchanges, queues, bindings, and consumers are used through standard Spring AMQP APIs.

### 9.1. Declaring Topology for a Test Environment

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SecureOrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.received";

    @Bean
    DirectExchange secureOrdersExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue secureOrdersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding secureOrdersBinding(DirectExchange secureOrdersExchange,
                                Queue secureOrdersQueue) {
        return BindingBuilder.bind(secureOrdersQueue)
                .to(secureOrdersExchange)
                .with("order.created");
    }
}
```

Declarable beans will be declared by `RabbitAdmin` when appropriate auto-declaration is enabled. In an environment with **runtime least privilege** (`configure=^$`), have the platform team **pre-provision exchanges, queues, and bindings** and configure the app not to attempt creating those resources with an unprivileged runtime user. Do not grant full permissions just so demo code avoids `ACCESS_REFUSED` errors.

### 9.2. Publisher and Listener

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SecureOrdersPublisher {
    private final RabbitTemplate rabbitTemplate;

    public SecureOrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String operationId) {
        rabbitTemplate.convertAndSend(
                SecureOrdersTopology.EXCHANGE,
                "order.created",
                "created:" + operationId);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SecureOrdersConsumer {
    @RabbitListener(queues = SecureOrdersTopology.QUEUE)
    public void onCreated(String body) {
        // Production: validate schema, record business/idempotency state, and succeed
        // only after the data transaction commits.
        System.out.println("Received securely: " + body);
    }
}
```

If both publisher and consumer use the **same** `CachingConnectionFactory`, they share that connection's authentication policy. To separate identities and permissions, run two services/processes with distinct identities or configure two separate `ConnectionFactory`/`RabbitTemplate`/listener factories and inject the right beans; you cannot assign different broker permissions to producer and consumer merely by naming Java methods differently.

Verified TLS/secure channels **do not eliminate** duplicate sends on publisher timeouts or consumer redeliveries when acks are lost. For a reliable system, publisher confirms/returns, idempotency by `operationId`, bounded retries, DLQs, and data transactions still must be designed independently of authentication.

## 10. OAuth 2.0/JWT, LDAP, and Non-Client-Certificate Options

### 10.1. OAuth 2.0 for Workloads with Short-Lived Tokens

RabbitMQ provides the `rabbitmq_auth_backend_oauth2` plugin to authenticate/authorize based on **JWT access tokens** from a configured Identity Provider. A typical flow:

```mermaid
sequenceDiagram
    participant A as Spring service
    participant I as Identity Provider
    participant R as RabbitMQ OAuth2 backend

    A->>I: Client credentials grant (TLS)
    I-->>A: Access token JWT, expiry, scopes
    A->>R: AMQP connection over TLS with token
    R->>R: Verify JWT signature, issuer/audience, expiry, scopes
    R-->>A: Accept or reject + resource permissions
    Note over A,R: Expiring tokens require refresh/reconnect per client capability
```

With the **RabbitMQ Java AMQP 0-9-1 client**, you can use a `CredentialsProvider`/`OAuth2ClientCredentialsGrantCredentialsProviderBuilder` or suitable provider to acquire, cache, and refresh tokens instead of hardcoding a JWT in `application.yml`. Many client setups pass the access token in the password field of a PLAIN-compatible flow over TLS; the key is that **both the client and broker plugin must support the same authentication contract**, rather than treating a JWT as a permanent password. Exact configuration varies by library/IdP version; consult the docs for your actual client.

Risks to control: token TTL, refresh timing, open connections when tokens approach expiration, scope restrictions per vhost/resource, issuer/key rotation, and IdP outages. TLS is still required to protect tokens in transit; RabbitMQ only verifies JWTs when the OAuth2 plugin/backend and trust configuration work properly.

### 10.2. LDAP/HTTP Backends

With LDAP, the broker can delegate username/password verification and/or permissions lookup to a directory via `rabbitmq_auth_backend_ldap`. Spring applications typically **do not change `RabbitTemplate`**: they still send credentials via SASL PLAIN **over TLS**. Using LDAP does not mean the application speaks LDAP directly; the broker queries the directory. When enabling external backends, monitor backend timeouts, caching, and outages, since the broker may reject new connections if the backend is unavailable.

The HTTP auth backend works similarly: it is a plugin through which the broker queries an authn/authz HTTP service. Do not use ad-hoc tokens sent by the app inside message headers as a substitute for AMQP connection authentication; headers are **payload/application metadata**, not connection identities automatically enforced by RabbitMQ.

### 10.3. Do Not Conflate Protocols and Plugins

| Case | What must be verified |
| --- | --- |
| `RabbitTemplate` over AMQP 0-9-1 | Does `com.rabbitmq.client.ConnectionFactory` have the right `SaslConfig`, `SSLContext`, and credentials provider? |
| `RabbitAmqpTemplate` over RabbitMQ AMQP 1.0 | Does the 1.0 client support SASL EXTERNAL/OAuth as needed? Is TLS configured in the AMQP 1.0 namespace? |
| RabbitMQ Stream protocol | Uses Stream client/stream listener and its own TLS/auth config; do not assume `spring.rabbitmq.ssl.*` covers native stream connections. |
| Inter-broker Shovel/Federation | Each link has its own URI, TLS trust, credentials/cert, and permissions on source and destination brokers. |
| RabbitMQ Management UI/HTTP API | HTTPS and session/OIDC/Basic auth belong to the management endpoint; **separate** from the AMQP listener and do not protect the AMQP TCP port. |

Each mechanism above must be evaluated per **client library + plugins/backends + broker version + permission model**. For infrastructures requiring auditing, verify the actual effective identity at RabbitMQ once the connection opens.

## 11. Systematic TLS/mTLS Testing and Diagnostics

When a connection fails, diagnose layer by layer to avoid fixing the wrong thing:

1. **Network:** DNS, port 5671, firewall, load balancer, network policy.
2. **TLS server authentication:** CA/truststore, certificate chain, validity dates, SAN/hostname.
3. **TLS client authentication:** client sends certificate + private key, broker trusts client CA, proper EKU, `fail_if_no_peer_cert`.
4. **SASL authentication:** does the server allow `PLAIN` or `EXTERNAL`? Which mechanism is the client choosing? Does CN/DN/SAN map to the right user?
5. **Authorization:** does the user have access to the vhost, exchange, queue, binding, DLX/topic?
6. **Messaging:** do exchanges/queues/bindings exist, are consumers active, and how are confirms/acks/returns and DLQs behaving?

### 11.1. Using OpenSSL to Diagnose TLS, Without Confusing It with AMQP Login Tests

```bash
# Test server certificate/hostname; a strict mTLS broker may reject
# because this command does not send a client certificate.
openssl s_client -connect mq.internal.example:5671 \
  -servername mq.internal.example \
  -CAfile server-ca.pem -verify_return_error \
  -verify_hostname mq.internal.example

# When the broker requires mTLS, add the client certificate and private key:
openssl s_client -connect mq.internal.example:5671 \
  -servername mq.internal.example \
  -CAfile server-ca.pem -verify_return_error \
  -verify_hostname mq.internal.example \
  -cert client-chain.pem -key client-key.pem
```

These are diagnostic commands for an **authorized test environment**, not already-executed outputs. Success with `openssl s_client` only proves the **TLS handshake**; it **does not** prove SASL EXTERNAL, vhost permissions, `RabbitTemplate` publishing, or `@RabbitListener` consumption succeeded.

On the broker, administrators can use `rabbitmq-diagnostics listeners`, `rabbitmqctl list_connections` (selecting certificate/TLS fields supported by the version), TLS/auth logs, and the RabbitMQ Management UI to pinpoint causes. When logging, record only fingerprints/subjects/issuers and needed operational fields; **never log private keys, JWTs, passwords, or sensitive payloads**.

### 11.2. Common Failure Table

| Symptom | Possible cause | Right fix |
| --- | --- | --- |
| Connection refused on 5671 | Broker has no TLS listener, wrong host/port, or firewall. | Check `listeners.ssl.default`, DNS/port/listeners, network routes. |
| `PKIX path building failed` / unknown CA | Client doesn't trust server CA or chain lacks intermediate. | Fix truststore/chain; never disable certificate checks. |
| `No subject alternative DNS name matching` | Host connected to is missing from server certificate SAN. | Use right DNS or reissue cert with valid SAN; never disable hostname validation. |
| `bad certificate`, `certificate required` | Client omitted cert, wrong private key, invalid chain/EKU, or untrusted by broker CA. | Check client keystore, chain, `clientAuth` EKU, `verify_peer` policy. |
| TLS succeeds but SASL `EXTERNAL` rejected | `rabbitmq_auth_mechanism_ssl` not enabled, server disallows EXTERNAL, client still uses PLAIN, or CN/DN/SAN doesn't map to user. | Check plugin, `auth_mechanisms`, `DefaultSaslConfig.EXTERNAL`, user/backend. |
| `ACCESS_REFUSED` opening vhost | User authenticated but lacks permission on vhost or vhost doesn't exist. | Grant least-privilege on the right vhost; don't grant admin tag unnecessarily. |
| `ACCESS_REFUSED` on declare/bind/publish/consume | Missing `configure`/`read`/`write` on involved resource. | Check permission regexes and binding/topic permissions; separate deploy/runtime accounts. |
| Connections drop after cert/token rotation | New connections see expired cert/untrusted new issuer, expired token, or broken refresh. | Coordinate CA overlap/secret rotation, controlled reconnects, monitor before expiry. |
| TLS connects but messages never reach queue | Wrong routing key, missing binding, exchange/queue topology, or consumer error. | Diagnose routing/confirm/return/ack separately; don't blame everything on TLS. |

## 12. Operations: Issuing, Rotating, and Revoking Identities

Certificates/tokens reduce certain static-password risks, shifting responsibility to **PKI and lifecycle governance**:

| Task | Minimum requirement |
| --- | --- |
| Issuing client certificates | Dedicated workload identity, clear SAN/CN policy, protected private key, `clientAuth` EKU, appropriate lifetime. |
| Issuing broker certificates | DNS in SAN, `serverAuth` EKU, CA trusted by clients, valid identity per endpoint/load balancer. |
| Storing secrets | Secure mounts/secret manager, minimal file permissions; never commit `.p12`, `.key`, tokens, or passwords to git. |
| Rotating CAs/leaf certificates | Overlapping trust window for old/new CAs, ordered client/server rollout, test fresh reconnects before retiring old CA. |
| Reconnecting | An open TLS connection does not automatically switch to a new cert just because a key file changed on disk. Use client-supported reload/recreate or a safe rolling restart. |
| Revoking | Disable user/role, revoke/remove CA or leaf trust per PKI capability; handle active sessions and TLS session resumption per policy. |
| Monitoring | Auth failure counts, TLS handshake errors, expiring certs, cert subjects, vhost denials, token refresh errors, reconnects, publish/consume lag. |

**Especially with mTLS:** rotating or revoking a certificate at the issuer **does not guarantee existing connections are cut immediately**. Depending on how the broker/client verifies or caches TLS sessions, revocation may only take effect on a new handshake or after refreshing trust material. Have an explicit procedure to actively close unauthorized connections and check TLS session resumption if policy demands immediate revocation.

Never manually edit certificates/CAs on one cluster node and forget the remaining nodes; manage secrets consistently, verify each node's hostname/CA, and perform rollback-safe deployments. For Shovel/Federation, remember to verify both upstream and downstream links when CAs or tokens change.

## 13. Three-Stage Practice and Completion Criteria

To verify the full chain **connect → authenticate → authorize → publish/consume**, run these tests **in a lab environment only**:

### Stage A: TLS + PLAIN

1. Enable RabbitMQ's TLS listener on 5671, allow PLAIN, and configure a dedicated user/vhost.
2. Run Spring Boot with `spring.rabbitmq.ssl.bundle` trusting the server CA and username/password from secrets.
3. Publish an `order.created` event with `RabbitTemplate`; verify `@RabbitListener` receives and processes it.
4. Use a mismatched SAN host or wrong truststore to confirm the client **rejects** invalid brokers.

### Stage B: mTLS + EXTERNAL

1. Issue a client cert with `CN=svc-orders` (or SAN per policy), and provision the corresponding user/backend and permissions for `/orders`.
2. Enable `rabbitmq_auth_mechanism_ssl`, set `verify_peer`, `fail_if_no_peer_cert=true`, configure `EXTERNAL`, and map `common_name`.
3. Put the client cert/private key/server CA in an SSL bundle; add `ConnectionFactoryCustomizer` selecting `DefaultSaslConfig.EXTERNAL`.
4. Test **sending no client certificate**: must fail at TLS when the broker requires client certs.
5. Test a trusted cert whose CN has no user: TLS may succeed, while AMQP authentication must be denied.
6. Test a user with the right CN but lacking `write` on the exchange: connection may open, while publish must be denied.
7. Succeed once certificate, SASL, backend user, vhost, and permissions all align.

### Stage C: Changing Login Mechanism While Preserving Business Logic

1. In an isolated environment, configure an OAuth2/JWT or LDAP backend and use a client version supporting that option.
2. Keep `RabbitTemplate`/listener code unchanged; swap only the credentials provider wiring, connection factory, and corresponding broker config.
3. Test token expiry/refresh, wrong scopes, IdP/backend unavailability, and reconnect retries; confirm no tokens leak in logs.
4. Compare operational effort, client compatibility, secret management overhead, and auditing before choosing a production strategy.

### Evaluation Matrix

| Test | Expected outcome |
| --- | --- |
| Untrusted server certificate or wrong hostname | Client blocks the TLS handshake. |
| Strict mTLS, client has no certificate | Broker rejects the TLS connection. |
| EXTERNAL with valid cert but missing user | Broker rejects authentication at the AMQP layer. |
| Valid user missing vhost permission | Cannot open the target vhost. |
| User has queue `read` but lacks exchange `write` | Consume can succeed; publish is forbidden. |
| Producer sends and consumer receives over valid TLS/mTLS | Messages route to the queue as normal; business handling still works. |
| Server/CA or token rotated | New connections authenticate with current identity; reconnect/refresh operates in a controlled manner. |
| Consumer crashes after DB commit but before ack | Redelivery may occur; idempotency prevents duplicate business side effects. |

## 14. Decision Checklist and Conclusion

Before deploying Spring AMQP to production, answer all of the following questions:

1. **Protocol and client:** are you using `RabbitTemplate`/AMQP 0-9-1, `RabbitAmqpTemplate`/AMQP 1.0, or another client? Which EXTERNAL, OAuth2 token refresh, and TLS policies does your client actually support?
2. **Threat model:** do you only need encryption/broker verification, or is **workload client verification via cert** mandatory? Does any TLS-terminating proxy strip client certificate identity before the broker?
3. **Authentication:** which SASL `PLAIN`, `EXTERNAL`, OAuth2/JWT, or LDAP/HTTP backends does the broker enable? Is any fallback intentionally allowed?
4. **Authorization:** which vhosts can each user enter; do they have exact `configure/write/read`, topic, and DLX/binding permissions? Can bootstrap admin accounts be separated from runtime accounts?
5. **PKI/secrets:** how are certificate chains, SANs, EKUs, CA trust, lifetimes, rotation, and revocation managed?
6. **Reliability:** if auth/TLS errors trigger continuous reconnects, does the app have backoff, alerts, and event preservation? Are idempotency, publisher confirms, and consumer acks designed separately?

**Conclusion:** mTLS is a **mutual verification mechanism at the TLS layer**; logging into RabbitMQ using an **X.509 certificate identity** also requires the mapping plugin and the appropriate **AMQP SASL `EXTERNAL`** mechanism. When a widely compatible approach is sufficient, username/password over TLS with secret rotation and least-privilege permissions remains acceptable in many systems; OAuth2/JWT and LDAP fit well when identity infrastructure, clients, and RabbitMQ all fully support them. Regardless of choice, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, retries, dead-lettering, and business transactions continue to follow AMQP semantics; **connection security never replaces end-to-end message reliability**.

### References

- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): listeners, `verify_peer`, `fail_if_no_peer_cert`, certificate validation, and mTLS.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): authn/authz, vhost permissions, SASL `EXTERNAL`, and resource permissions.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): user/password, certificate login, and secret policies.
- [RabbitMQ — X.509 Authentication Plugin](https://github.com/rabbitmq/rabbitmq-server/blob/main/deps/rabbitmq_auth_mechanism_ssl/README.md): certificate subject mapping and the `EXTERNAL` mechanism.
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2): JWT validation, token scopes, and authorization integration.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): TLS, `CredentialsProvider`, OAuth2 client credentials, and the native factory.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): PEM/JKS truststores, keystores, and bundles for managing certs/keys.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): connections and factories for AMQP 0-9-1/AMQP 1.0.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, `RabbitConnectionFactoryBean`, and TLS.
