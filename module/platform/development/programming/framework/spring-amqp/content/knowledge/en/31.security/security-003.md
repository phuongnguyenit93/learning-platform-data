# TLS, Trust Stores, and Broker Identity Verification

> **Chapter:** Security  
> **Module:** SPRING_AMQP — integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; building reliable asynchronous flows with acknowledgments, retries, dead-lettering, transactions, and observability.
>
> **Security goal:** Not merely encrypting the transport, but **verifying that the application is genuinely connecting to a trusted RabbitMQ broker**. Content focuses on RabbitMQ **AMQP 0-9-1**, Spring Boot 3.5/Spring AMQP 3.x; newer versions may change starter names or APIs.

## 1. What Will You Be Able to Do After This Lesson?

1. Distinguish TLS, transport encryption, certificate chain validation, **hostname verification**, and RabbitMQ user authentication.
2. Explain the roles of CA, server certificate, SAN, private key, trust store, key store, `SSLContext`, and the TLS handshake lifecycle.
3. Configure a RabbitMQ TLS listener and a Spring Boot client connecting over `amqps` or port 5671 **without disabling certificate verification**.
4. Use `spring.rabbitmq.ssl.*` or a **Spring Boot SSL bundle** to supply trust material and, when needed, client certificates for mTLS.
5. Diagnose `PKIX path building failed`, hostname mismatch, expired certificate, missing intermediate, handshake failure, and AMQP authentication failure.
6. Test configurations that **must fail** before deployment; plan certificate/CA rotation without compromising verification safety.
7. Separate TLS connection errors from `RabbitTemplate` publish errors, `@RabbitListener` message processing errors, and retry/DLQ mechanisms.

### Context

A Spring Boot service sends `OrderCreated` with `RabbitTemplate` and receives `PaymentConfirmed` with `@RabbitListener`. The application connects to DNS name `rabbitmq.internal.example`. The operations team enables TLS to prevent eavesdropping, yet configures the client to **trust any certificate**, or validates the CA without **checking the hostname**.

In that situation, bytes on the wire may be encrypted, but the client is still at risk of mistakenly connecting to a spoofed endpoint. A proper design requires both conditions:

- The certificate is signed by a **CA belonging to the set of CAs trusted by the client**, is within its validity period, and has a valid chain.
- **The DNS/IP identity of the endpoint** being connected to matches the identity information in the certificate (primarily the SAN).

TLS does not replace RabbitMQ `configure`/`write`/`read` permissions, tenant checks, idempotency, or delivery confirmation.

## 2. Trust Diagram: What Does TLS Solve?

```mermaid
sequenceDiagram
    participant A as Spring AMQP client
    participant N as TCP/TLS network
    participant R as RabbitMQ broker
    A->>N: Open TCP to rabbitmq.internal.example:5671
    N->>R: TCP connection
    A->>R: TLS ClientHello (SNI if applicable)
    R-->>A: Server certificate + intermediate chain
    Note over A: Verify chain, validity window, key usage, trusted CA
    Note over A: Verify hostname rabbitmq.internal.example against SAN
    alt Certificate and hostname are valid
        A->>R: Complete TLS handshake
        A->>R: AMQP 0-9-1 handshake and authentication
        A->>R: RabbitTemplate publish / @RabbitListener consume
    else Chain or hostname is invalid
        A--xR: TLS handshake fails, no fallback allowed
    end
```

TLS typically protects:

| Requirement | What does TLS provide? | What else must be done? |
|---|---|---|
| **Confidentiality** | Encrypts bytes in transit | Restrict broker/management permissions, encrypt at rest when needed; TLS does not encrypt data already sitting in a queue |
| **Integrity** | Detects tampering in transit | Validation and schema checks on business payloads |
| **Server authentication** | Verifies endpoint certificate against trust policy | Enable chain validation **and** hostname verification |
| **Client authentication** | Can present client certificate if using **mTLS** | Decide AMQP authentication via password/SASL EXTERNAL and vhost permissions |
| **AMQP delivery safety** | Does not confirm broker persistence or consumer processing | Publisher confirms, returns, consumer ack/nack, idempotency |

**Remember:** Enabling `ssl.enabled=true` only states that the connection uses TLS. Security strength also depends on trust configuration, hostname matching, and certificate/private key management.

## 3. How Does a Trust Store Differ from a Key Store?

| Component | What does it hold? | Who uses it? | Does it contain a private key? |
|---|---|---|---|
| **Server certificate** | Public certificate of the RabbitMQ endpoint, SAN, validity, public key | Sent by the broker to the client during TLS handshake | No |
| **Server private key** | Secret key matching the server certificate | RabbitMQ/TLS terminator proves key possession | **Yes; must be kept secret** |
| **CA certificate** | Public certificate of root/intermediate CA | Client builds and validates the chain of trust | No |
| **Client trust store** | CAs or certificates trusted by the client | `TrustManager` validates the server certificate chain | Usually no |
| **Client key store** | Client certificate chain **plus private key** | `KeyManager` presents client identity when broker requests mTLS | **Yes** |
| **Server CA bundle** | CAs trusted by the server to verify client certificates when mTLS is enabled | Broker verifies client certificate | No |

### 3.1. A Trust Store Is Not a Password List

In Java, a trust store is usually a **PKCS12** (`.p12`/`.pfx`) or **JKS** (`.jks`) file. It holds trust anchors/certificates used by `TrustManager` to verify digital signatures.

The **trust store password** protects access/integrity of the store file depending on format; it **does not** replace broker identity verification, is not an AMQP password, and is not the server private key.

If RabbitMQ uses an internal CA (`Example-Internal-Root-CA`), the client needs that CA or an appropriate trust anchor in its trust store. If the server certificate is signed by a public root CA that the JVM already trusts by policy, the default JVM trust store can be used; however, in enterprise environments, the list of allowed CAs should be actively controlled.

### 3.2. Why Are Intermediate Certificates Needed?

Example chain:

```text
Root CA (trust anchor in Java trust store)
    |
    +-- Intermediate CA (sent by broker or pre-configured on client)
              |
              +-- Broker certificate (SAN: rabbitmq.internal.example)
```

The client must build a valid chain from the leaf server certificate to a trust anchor. A missing intermediate CA can cause `PKIX path building failed` even when the root CA is trusted. The right fix is typically configuring the broker/TLS terminator to **send the complete certificate chain** or distributing the proper chain via PKI infrastructure—not disabling certificate validation.

### 3.3. Trust Only the Necessary CAs

Importing an overly broad CA into the trust store causes the client to trust many certificates issued by that CA. Hence it must be paired with **hostname verification**. For an internal CA, restrict issuance rights, monitor issuance, and rotate regularly; for highly sensitive environments, consider a smaller trust-anchor set per organizational policy.

Never "fix" TLS errors by importing arbitrary CAs or certificates retrieved from an untrusted endpoint into the trust store. Import only after verifying provenance, fingerprint, and organizational approval.

## 4. Hostname Verification: Confirming the Broker Has the Right Identity

Suppose `rabbitmq.internal.example` resolves to `10.10.0.42`. The certificate has:

```text
Subject: CN=ignored-for-primary-check.example
X509v3 Subject Alternative Name:
  DNS:rabbitmq.internal.example
  DNS:rabbit-1.internal.example
```

When the client connects using hostname `rabbitmq.internal.example` with hostname checking enabled, the DNS SAN matches. If the client is configured to connect directly via `10.10.0.42`, and the certificate **lacks `IP SAN = 10.10.0.42`**, identity verification can fail even though it is the exact same node.

| Client connects to | Server certificate SAN | Expected outcome |
|---|---|---|
| `rabbitmq.internal.example` | `DNS:rabbitmq.internal.example` | Valid if chain and other checks also pass |
| `rabbit-1.internal.example` | Only `DNS:rabbitmq.internal.example` | **Hostname mismatch** |
| `10.10.0.42` | Only `DNS:rabbitmq.internal.example` | **IP address mismatch** |
| `10.10.0.42` | Has `IP:10.10.0.42` | Can be valid if chain and validity dates pass |
| `rabbit-2.internal.example` | Has policy-compliant wildcard, e.g. `DNS:*.internal.example` | May match; verify wildcard rules of the verifier |

**Prefer Subject Alternative Name (SAN).** Do not rely on `Common Name (CN)` as the primary verification mechanism; modern TLS libraries/versions use SAN and increasingly disallow CN fallback. The certificate must include a SAN reflecting the **endpoint name the application actually uses**, not just the hostname of the machine that generated the certificate.

### 4.1. Chain Validation and Hostname Verification Are Two Separate Checks

```mermaid
flowchart TD
    A["Client receives server certificate"]
    A --> B{"Valid chain to a trust anchor?"}
    B -->|No| X["Reject TLS connection"]
    B -->|Yes| C{"Certificate within validity dates, valid key usage?"}
    C -->|No| X
    C -->|Yes| D{"SAN matches connected hostname/IP?"}
    D -->|No| X
    D -->|Yes| E["TLS authentication succeeds; proceed to AMQP authentication"]
```

If you only enable TLS encryption and accept any certificate, **server identity is unproven**. If you validate the chain but skip hostname verification, another server presenting a valid certificate from the same CA could be wrongly accepted.

### 4.2. Clusters, Load Balancers, and TLS Termination

When `spring.rabbitmq.addresses` lists multiple nodes, **each endpoint chosen by the client** must present a certificate with a SAN matching the name the client uses. A shared trust store can trust the cluster's common root CA, but sharing the same CA does not automatically make every hostname valid.

If TLS terminates at a load balancer/reverse proxy, the client validates **the TLS terminator's certificate**, not necessarily the backend RabbitMQ certificate. The hop from the terminator to the broker must have its own protection as required (TLS re-encryption/mTLS, network isolation). Do not claim end-to-end TLS to the broker if traffic is decrypted at an intermediate proxy.

**SNI (Server Name Indication)** can help the server/proxy select the certificate matching the hostname during the TLS handshake; it does not replace hostname verification.

## 5. Configuring the RabbitMQ TLS Listener

Example of a **test RabbitMQ broker** using a server certificate issued by an internal CA:

```ini
# rabbitmq.conf — one-way TLS server authentication example, mTLS not required
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/ca-chain.pem
ssl_options.certfile = /etc/rabbitmq/tls/server-chain.pem
ssl_options.keyfile = /etc/rabbitmq/tls/server-key.pem

# For one-way TLS: broker presents cert; client cert is not required.
ssl_options.verify = verify_none
ssl_options.fail_if_no_peer_cert = false
```

**Exact interpretation:**

- `listeners.ssl.default=5671` opens the AMQP 0-9-1 TLS listener on port 5671 (the standard default port).
- `listeners.tcp=none` disables the plaintext AMQP TCP listener; plan migration for legacy clients before enabling this.
- `ssl_options.certfile` and `keyfile` form the server identity, containing the certificate chain and corresponding private key.
- `ssl_options.cacertfile` supplies CA material for the broker to verify peers if configured; it **does not automatically create a trust store for Java clients**.
- `ssl_options.verify=verify_none` in the one-way example controls **how the broker verifies client certificates**, not disabling client-side verification of the server. The Java client must still validate the RabbitMQ certificate chain and hostname.

For environments requiring client certificates, Section 8 changes `ssl_options.verify`/`fail_if_no_peer_cert`. Never leave a private key readable by all system users or commit private keys into repositories. Server files need minimal filesystem permissions restricted to the RabbitMQ process.

### 5.1. Distinguishing Protocols and Ports

| Connection | Common port | Scenario |
|---|---|---|
| AMQP 0-9-1 plaintext | `5672` | Use only when permitted by policy (typically dev/internal legacy) |
| AMQP 0-9-1 over TLS | `5671` | Spring AMQP client must verify the broker |
| RabbitMQ Management HTTPS | Separate configured port | Not the same listener as AMQP TLS |
| Native RabbitMQ Streams TLS | Separate stream protocol port | Do not configure `spring.rabbitmq.ssl.*` and assume the native stream client is protected |

Firewalls, Kubernetes Services, and ingress/proxies must forward the right protocol. Do not point `amqps` at a plaintext-only port and expect the broker to auto-upgrade the connection.

### 5.2. Inspecting the Running Broker Configuration

Example verification commands in a test environment or broker shell:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
```

Expect to see the TLS listener on the declared port. If the broker fails to start, inspect logs for private key read permissions, PEM formatting, key/certificate mismatch, or unsupported ciphers/protocols. Having a TLS listener **does not mean** the chain/hostname is valid; you must test from the client side.

## 6. Configuring Spring Boot 3.5 with a Trust Store

This is a straightforward approach when the organization provides a dedicated PKCS12 (or JKS) trust store for the application. Before running, the trust store must contain the **verified and approved** trusted CA; the file and password must be supplied outside the repository.

```yaml
# application.yml — Spring Boot 3.5, RabbitMQ AMQP 0-9-1
spring:
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    virtual-host: /orders
    username: orders_service
    password: "<from-secret-manager>"
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbitmq-trust.p12
      trust-store-type: PKCS12
      trust-store-password: "<from-secret-manager>"
      validate-server-certificate: true
      verify-hostname: true
    requested-heartbeat: 20s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Key points:**

1. `ssl.enabled=true` requires TLS; the client connects to `rabbitmq.internal.example:5671`.
2. `trust-store`/`trust-store-type` supplies the CA to validate the server certificate.
3. `validate-server-certificate=true` enables chain validation; `verify-hostname=true` enables hostname matching. **Both must remain enabled**.
4. `username/password` remain normal AMQP login credentials; TLS does not create accounts or grant vhost permissions.
5. `publisher-confirm-type`/`publisher-returns` protect publish outcome/routing visibility; they do not directly relate to TLS certificate validity.

Timeout values are illustrative for test environments; tune according to network, broker, and SLA. With `spring.rabbitmq.addresses` (e.g., a list of `amqps://...`), Boot uses the address list instead of standalone `host`/`port`. Hostnames in the list must still be verified against each endpoint's SAN.

**Never use** `validate-server-certificate=false` or `verify-hostname=false` as a "certificate fix" in production. Fix the broken CA chain or incorrect SAN/hostname instead.

### 6.1. Creating a Trust Store from an Approved CA

Once the CA certificate has been obtained **from a trusted source**, an administrator can create the application's trust store:

```bash
# Example creating a PKCS12 file; keytool prompts interactively for the password.
# Use ca-approved.pem, NEVER fetch a CA directly from an unverified endpoint.
keytool -importcert \
  -alias rabbitmq-approved-ca \
  -file ca-approved.pem \
  -keystore rabbitmq-trust.p12 \
  -storetype PKCS12

# Inspect imported certificate/fingerprint/trust entry.
keytool -list -v \
  -keystore rabbitmq-trust.p12 \
  -storetype PKCS12
```

Do not pass passwords in `-storepass` arguments on shared systems because they can end up in shell history or process lists. `-importcert` may prompt to confirm trusting the certificate; verify the fingerprint over an independent channel before accepting. A root CA certificate is public material, yet the list of trusted CAs remains sensitive configuration requiring controlled change management.

### 6.2. JKS or PKCS12?

- **PKCS12** is the standard format for both trust stores and key stores on modern JVMs.
- **JKS** remains supported when an organization already maintains `.jks` files.
- Match `trust-store-type` to the actual file. A `.p12` file will not automatically load properly if the configured type is `JKS`.
- The JVM has a default trust store (`cacerts`), but when specifying a custom trust store, **do not assume** the JVM automatically merges all default CAs with your custom CA: that depends on how `TrustManager` is initialized.

If multiple CAs are needed during a migration, old and new CAs may coexist in the trust store temporarily with clear deadlines and approval; do not let the CA set grow indefinitely over time.

## 7. Spring Boot SSL Bundles: Managing Trust Material by Name

Spring Boot supports **SSL bundles** to declare trust/key material once and reference it across integrated clients. With Spring Boot 3.5, you can use `spring.ssl.bundle.jks` or `spring.ssl.bundle.pem`.

### 7.1. Bundle with a PKCS12 Trust Store

```yaml
spring:
  ssl:
    bundle:
      jks:
        rabbitmq-client:
          truststore:
            location: file:/run/secrets/rabbitmq-trust.p12
            password: "<from-secret-manager>"
            type: PKCS12

  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    username: orders_service
    password: "<from-secret-manager>"
    ssl:
      bundle: rabbitmq-client
```

The `rabbitmq-client` bundle holds the trust material. `spring.rabbitmq.ssl.bundle` points to the exact declared name. Use **one primary approach**: either specify an SSL bundle or traditional key/trust store properties per your version's docs; avoid conflicting duplicate settings.

### 7.2. PEM Bundle When the CA Is Distributed as `.pem`

```yaml
spring:
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/run/secrets/ca-approved.pem

  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    username: orders_service
    password: "<from-secret-manager>"
    ssl:
      bundle: rabbitmq-client
```

The advantage of a PEM bundle is avoiding converting CA files to PKCS12 solely to configure trust material. To protect private keys when moving to mTLS, use a secret store, minimal file permissions, and rotation procedures. An **SSL bundle** is a configuration representation; it does not allow a certificate with a mismatched SAN to bypass hostname verification.

### 7.3. Be Careful with Versions

Examples in this lesson use properties present in Spring Boot 3.5. On Spring Boot 4.x, documentation further separates AMQP 1.0 and AMQP 0-9-1; choose the right dependencies/starters and configuration prefixes for your protocol. Do not copy AMQP 1.0 examples (`spring.amqp.*`) into a Spring Rabbit AMQP 0-9-1 application (`spring.rabbitmq.*`) without checking.

## 8. When the Broker Requires mTLS: Adding Client Identity

**One-way TLS:** the client verifies the server certificate, then typically logs into RabbitMQ using username/password/SASL.

**mTLS:** the broker also requests a **client certificate** and verifies it against CAs the broker trusts. This is mutual verification at the **TLS layer**. However, it **does not automatically** mean RabbitMQ picks a username from the certificate: using a TLS certificate for AMQP authentication requires an appropriate auth mechanism (such as SASL EXTERNAL and the RabbitMQ SSL auth plugin) and explicit mapping/authorization configuration.

```mermaid
sequenceDiagram
    participant A as Spring Boot client
    participant R as RabbitMQ TLS listener
    A->>R: ClientHello
    R-->>A: Broker certificate chain
    A->>A: Verify chain + hostname
    R-->>A: CertificateRequest
    A->>R: Client certificate chain + proof of private key possession
    R->>R: Verify client chain
    alt Both sides verify successfully
        A->>R: TLS handshake completes
        A->>R: AMQP login (password or EXTERNAL, depending on design)
    else Client cert invalid or missing
        R--xA: TLS alert / connection rejected
    end
```

### 8.1. Broker Requiring a Client Certificate

```ini
# rabbitmq.conf — additions on test broker when mTLS is desired
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/tls/client-ca-chain.pem
ssl_options.certfile = /etc/rabbitmq/tls/server-chain.pem
ssl_options.keyfile = /etc/rabbitmq/tls/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

`ssl_options.verify=verify_peer` and `fail_if_no_peer_cert=true` require the client to present a certificate and the broker to validate its chain. This is only the TLS client authentication step; AMQP authentication/authorization must be designed separately. Do not confuse the **broker's client CA file** with the **trust store Java uses to verify the broker**.

### 8.2. Client Keystore + Truststore for mTLS

```yaml
# Spring Boot 3.5, AMQP 0-9-1
spring:
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    username: orders_service
    password: "<from-secret-manager>"
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbitmq-trust.p12
      trust-store-type: PKCS12
      trust-store-password: "<from-secret-manager>"
      key-store: file:/run/secrets/orders-client.p12
      key-store-type: PKCS12
      key-store-password: "<from-secret-manager>"
      validate-server-certificate: true
      verify-hostname: true
```

- `key-store` holds the certificate and **private key of `orders_service`** to present to the broker.
- `trust-store` holds CAs to verify the **broker**. Do not replace the trust store with the client key store unless the file truly holds the required trust anchors.
- Username/password can still be used **after the TLS handshake** if the broker is configured that way for AMQP authentication; a TLS client cert does not replace them automatically.
- If you want certificate-based AMQP user login, configure SASL EXTERNAL and the corresponding plugin/mechanism per RabbitMQ documentation, then test both authentication and vhost permissions.

### 8.3. Policies That Must Be Decided

| Question | Architectural decision |
|---|---|
| Is a certificate mandatory for all clients? | Enable `fail_if_no_peer_cert=true`, or keep one-way TLS if only server auth is required |
| Which CAs are trusted for client certs? | Use a controlled client CA bundle on RabbitMQ |
| Which vhosts can a client certificate access? | Map identity to a RabbitMQ user and grant least-privilege `read/write/configure` |
| Where is the client private key stored? | Secret store/Kubernetes Secret with minimal file permissions; never commit to source control |
| How are revoked or rotated certs handled? | Revocation/rotation process, old and new connections, session teardown when needed |
| Does TLS terminate at a proxy? | Is client identity genuinely forwarded to the broker? Decide pass-through vs. TLS re-encryption |

## 9. `RabbitTemplate` and `@RabbitListener` Examples After TLS Handshake

Once `spring.rabbitmq.ssl.*` or an SSL bundle is configured via Boot auto-configuration, `RabbitTemplate` and listener containers use the resulting `ConnectionFactory`. You do not need to insert TLS logic into each send/receive callback:

```mermaid
flowchart LR
    C["CachingConnectionFactory (TLS + verify)"]
    P["RabbitTemplate"]
    L["@RabbitListener / container"]
    X["Exchange"]
    Q["Queue"]
    C --> P
    C --> L
    P --> X --> Q --> L
```

### 9.1. Illustrative Producer

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SecureOrderPublisher {
    private final RabbitTemplate rabbit;

    public SecureOrderPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publish(String eventId, String json) {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(eventId);

        rabbit.send(
            "orders.events.x",
            "order.created",
            new Message(json.getBytes(StandardCharsets.UTF_8), props)
        );
    }
}
```

`rabbit.send` requires a valid TLS/AMQP connection before publishing. If the certificate is untrusted, hostname mismatches, or a required client certificate is missing, the connection must fail **before** any publish operation is accepted.

**However:** `send()` returning normally does not prove the consumer processed the message. When reliability is required, combine publisher confirms, returns, stable `eventId`s, and the outbox pattern if events are generated inside a database transaction.

### 9.2. Illustrative Listener

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SecureOrderListener {
    private final OrderProcessor processor;

    public SecureOrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(Message raw) {
        processor.processIdempotently(raw);
    }
}
```

`OrderProcessor` is a project-implemented business service responsible for schema validation, idempotency, and required transactions. The listener container can recover connections after network blips, but it must **never disable hostname verification to reconnect at all costs**.

### 9.3. Verifying TLS Before Testing Messages

Do not treat an HTTP 200 response from the service as proof that TLS to RabbitMQ is working: the RabbitMQ connection might be created **lazily** on the first publish or listener startup. Check handshake logs, management connection details, publish confirms, and consumer registration on the right vhost/connection.

If there are multiple `ConnectionFactory` beans for multiple brokers/vhosts, each factory must be configured with trust material and hostname verification for its own endpoint. TLS on one factory does not prove TLS on all factories.

## 10. Troubleshooting TLS: Follow the Right Order

**Investigation rule:** separate **TCP**, **TLS handshake**, **AMQP authentication/permission**, and **message processing** errors. Misclassifying a hostname error as "RabbitTemplate retry failed" leads to a retry storm without fixing the root cause.

| Symptom | Common cause | Check/fix |
|---|---|---|
| `Connection refused` on port 5671 | Broker not listening on TLS port, wrong service/firewall | `rabbitmq-diagnostics listeners`, service/port, NetworkPolicy |
| `Read timed out`/`Connection reset` | Network, proxy, timeout, or broker restart; sometimes failed handshake | Client and broker logs, TLS handshake, packet/path |
| `PKIX path building failed` | Untrusted CA, missing intermediate, wrong trust store | Check server chain and supplied trust anchors |
| `No subject alternative DNS name matching ...` | SAN does not match connected hostname | Reissue cert with proper DNS SAN or fix endpoint DNS per design |
| `No subject alternative names matching IP address ...` | Connecting by IP while cert only has DNS SAN | Use DNS name covered by cert or issue cert with proper IP SAN |
| `CertificateExpiredException`/`not yet valid` | Expired cert, not yet valid, or clock skew | Check `notBefore/notAfter`, NTP, rotate certificate |
| `bad_certificate`, `unknown_ca` from broker | Broker doesn't trust client cert in mTLS or client didn't send chain | Check broker client CA bundle, client key store, and chain |
| `handshake_failure` | No matching TLS protocol/cipher, missing client cert, or crypto policy | Compare TLS 1.2/1.3, cipher suites, key algorithms, broker/JVM versions |
| Trust store load error/`UnrecoverableKeyException` | Wrong password, store type, or file path | Check PKCS12/JKS, file permissions, and secret mount |
| TLS handshake succeeds but `ACCESS_REFUSED` | RabbitMQ user/vhost permission or AMQP authentication failure | Check RabbitMQ user, vhost, configure/read/write |
| Connected but publish is returned/unroutable | Mismatched exchange/binding/routing key | Check topology, mandatory returns, and publisher confirms |

**Do not confuse errors:** AMQP channel `403 ACCESS_REFUSED` or `406 PRECONDITION_FAILED` after TLS completes is **not** evidence of broken TLS. Likewise, a JSON parser exception inside `@RabbitListener` does not mean the client lost server certificate verification.

### 10.1. Using OpenSSL to Inspect the Certificate Chain

Run from a **host/pod on the same network path as the application**, in an authorized environment:

```bash
# Inspect certificates sent by the broker and verify chain + hostname.
openssl s_client \
  -connect rabbitmq.internal.example:5671 \
  -servername rabbitmq.internal.example \
  -CAfile ca-approved.pem \
  -verify_return_error \
  -verify_hostname rabbitmq.internal.example \
  -showcerts
```

The output lets you inspect the chain, TLS version, and OpenSSL verification result. Set `-servername` to the TLS endpoint hostname to test SNI when a proxy is present. Set `-verify_hostname` to **check identity**, not just the CA chain.

Do not take `Verify return code: 0` as proof for **a JVM application** if the app uses a different trust store or network path. OpenSSL uses trust material from `-CAfile`, while Java uses the trust manager configured in the application.

### 10.2. Checking Certificate SAN and Validity Window

```bash
# Once you have a copy of the certificate from a trusted source:
openssl x509 -in broker-server.pem -noout -subject -issuer -dates
openssl x509 -in broker-server.pem -noout -ext subjectAltName

# List the trust store (keytool prompts for password).
keytool -list -v \
  -storetype PKCS12 \
  -keystore rabbitmq-trust.p12
```

When reviewing the output, verify:

- Does the SAN match the exact DNS/IP used by Spring AMQP?
- Are `NotBefore`/`NotAfter` valid at connection time and on the system clock?
- Is the issuer the expected intermediate CA and does the chain lead to a trusted CA?
- Are key usage/extended key usage appropriate for a TLS server certificate?
- Do certificate and private key match, and can the broker read the files?

Never print private keys to logs, Slack, or shared docs. Java SSL debug logs can contain certificate info, endpoints, and handshake details; enable only temporarily with restricted access.

### 10.3. JVM SSL Handshake Debug (Use with Care)

When OpenSSL succeeds but the Java app still fails, you can temporarily enable diagnostic logging:

```text
-Djavax.net.debug=ssl,handshake
```

Check which trust store the JVM actually uses, the negotiated TLS protocol, certificate alerts, and hostnames. **Do not leave enabled in production** because logs can be verbose, reveal PKI structure, and increase logging overhead.

### 10.4. Classifying Root Causes in Order

```mermaid
flowchart TD
    A["Spring AMQP fails to connect to RabbitMQ"]
    A --> B{"Does TCP to target host/port work?"}
    B -->|No| T["Fix DNS, firewall, port, broker listener"]
    B -->|Yes| C{"Did TLS handshake complete?"}
    C -->|No| D["Check chain, CA, SAN, validity, ciphers, mTLS"]
    C -->|Yes| E{"Are AMQP login + vhost permissions valid?"}
    E -->|No| F["Fix RabbitMQ user/password/permissions"]
    E -->|Yes| G{"Is publish/consume topology right?"}
    G -->|No| H["Fix exchange/queue/binding/routing"]
    G -->|Yes| I["Check ack, retry, DLQ, idempotency"]
```

## 11. Safely Rotating Certificates and CAs

Certificates expire; systems need a rotation plan before expiration. Especially if clients only trust a private CA, rotating root/intermediate CAs without updating every client's trust store can cause **fleet-wide connection loss**.

### 11.1. Routine Rotation Under the Same CA

1. Issue a new certificate for the required hostname/SAN; check key usage, validity period, and CA signature.
2. Deploy the new certificate chain and private key to RabbitMQ/TLS terminator with minimal file permissions.
3. Apply the reload/restart procedure appropriate for your RabbitMQ/OTP version and environment topology; do not assume every version reloads certificate files instantaneously.
4. Open a **new TLS connection** from a test application and verify chain and hostname.
5. Monitor publisher confirms, consumer restarts/redeliveries, and connection counts per node.

Already-established TLS connections may continue using old sessions for a while; **do not** treat a live connection as proof that the new certificate is used for **all new connections**.

### 11.2. Rotation When Changing CAs

```mermaid
flowchart LR
    A["Client trust store: old CA"] --> B["Overlap phase: old + new CA"]
    B --> C["Broker switches to cert from new CA"]
    C --> D["Verify all clients reconnect using new CA"]
    D --> E["Remove old CA after approved cutover"]
```

Detailed steps:

- Before the broker switches to a certificate signed by the new CA, distribute a trust store **containing both the old CA and the new CA** to all required clients.
- Restart/reload client TLS contexts per framework capability; do not assume replacing a trust store file on disk causes a running `CachingConnectionFactory` to reload immediately.
- After proving all clients have received the new CA, swap the broker certificate and force new test connections to verify.
- Reconcile consumer recovery and publisher outcomes as each node/instance restarts.
- After the overlap period ends and no broker uses the old CA anymore, remove the old CA from the trust store.

When using mTLS, rotate **both client certificates** and the server-side client CA bundle. When revoking a certificate due to a leaked private key, run an emergency procedure: replace keys, revoke permissions/identity, and terminate active sessions as needed rather than waiting for natural expiration.

### 11.3. Do Not Let Retries Mask Misconfiguration

Errors like `PKIX path building failed` or hostname mismatch from misconfiguration **do not heal themselves** by retrying every second. Spring AMQP containers reconnect automatically, so alert clearly on root cause and avoid log/retry storms. Choose fail-fast or degraded readiness based on how critical RabbitMQ is to the business; never allow automatic fallback to plaintext.

## 12. Testing TLS and Broker Identity Before Production

Run against a **dedicated test broker/vhost**; never intentionally break certificates or disable TLS in production.

| Test | How to set up | Mandatory expectation |
|---|---|---|
| **T1 — Happy path** | Right CA, valid cert, matching DNS SAN, port 5671 | TLS handshake and AMQP login succeed; publish/consume work |
| **T2 — Untrusted CA** | Server uses cert signed by CA absent from test client trust store | TLS connection **is rejected** |
| **T3 — Hostname mismatch** | Connect to `rabbit-other.internal.example` while cert only has SAN for `rabbitmq.internal.example` | TLS connection **is rejected** even with a valid CA signature |
| **T4 — IP mismatch** | Connect by IP while cert only has DNS SAN | TLS connection **is rejected** |
| **T5 — Missing intermediate** | Test broker omits required intermediate cert | Chain validation fails when client does not already have the intermediate |
| **T6 — Expired/not-yet-valid cert** | Use test cert with invalid validity dates | Client rejects; never "fix" by disabling verify |
| **T7 — Wrong trust store password/type** | Point to unreadable test store | Application connection setup fails with logged cause |
| **T8 — mTLS missing client cert** | Broker requires `fail_if_no_peer_cert=true`, client has no key store | TLS handshake is rejected |
| **T9 — mTLS untrusted client cert** | Client cert signed by CA not in server-side client CA bundle | Broker rejects client cert |
| **T10 — Valid TLS, wrong AMQP user** | Wrong username/password or missing vhost permission | TLS handshake succeeds, AMQP login/authorization fails |
| **T11 — Wrong exchange/binding** | Valid TLS and login, wrong routing | Connection stays secure; check publisher return/confirm and topology |
| **T12 — Broker restart/CA rotation** | Rotate cert per procedure and restart test broker | Client reconnects, still verifies chain/SAN; unacked messages may redeliver |
| **T13 — Two cluster addresses** | Client `addresses` has two hosts, each with matching SAN cert | Failover does not skip hostname verification on the second node |
| **T14 — TLS terminator** | Use load balancer termination in test | Endpoint cert is validated; analyze the backend TLS leg to the broker |

### 12.1. Evidence to Record in Test Reports

```text
springBootVersion / springAmqpVersion / rabbitMqVersion / javaVersion
clientHostname / targetPort / TLS protocol version
certificate SAN / issuer / notBefore / notAfter
truststore type / trust anchor fingerprint (do not store passwords)
hostnameValidation enabled / certificateValidation enabled
client certificate required? / mTLS authenticated?
AMQP username / vhost authorization result
connection open/close reason / RabbitTemplate confirm
listener consumer registered / redelivery / DB idempotency result
```

Do not attach private keys, client secrets, or full keystore files to reports. You may record public certificate fingerprints and issuers for verification.

### 12.2. What Counts as PASS?

A secure TLS configuration does not just pass T1. **Negative tests T2–T9 must also fail properly**. If the application still connects when the hostname is wrong, trust anchor is invalid, or a mandatory client cert is missing, the configuration is unacceptable even if producers and consumers can exchange messages.

## 13. Common Misconceptions

| Misconception | What to understand instead |
|---|---|
| "Using port 5671 guarantees broker verification." | Port/TLS is only the first step; chain and hostname must be verified. |
| "Trusting the CA is enough; SAN isn't needed." | The CA tells who issued the cert; the SAN tells whether this endpoint holds the requested identity. |
| "A matching CN in the certificate is enough." | SAN is the primary identity field for modern hostname validation. |
| "The trust store holds the server's private key." | Trust stores hold trust anchors/certificates; the server private key belongs only on the broker/TLS terminator. |
| "mTLS automatically grants RabbitMQ permissions." | mTLS verifies certificates at the TLS layer; AMQP/vhost permissions require mapping and authorization. |
| "An SSL bundle fixes all TLS errors automatically." | Bundles only organize key/trust material; CA and SAN must still be valid. |
| "Retrying handshake errors forever will make them pass." | Wrong CA, SAN, password, or expired certs are configuration bugs that require fixing the root cause. |
| "If OpenSSL connects, the JVM definitely will." | OpenSSL and the JVM can use different trust stores, network paths, and TLS settings. |
| "A connection opened before rotation proves the new cert is valid." | You must test a **new** TLS connection after the update. |
| "TLS guarantees messages won't be processed twice." | TLS does not alter ack/redelivery semantics; idempotency is still required. |
| "You must use mTLS instead of username/password." | mTLS can authenticate TLS clients, but AMQP authentication and permissions are separate configuration choices. |
| "Once TLS is enabled, exchange/queue permissions aren't needed." | TLS protects the channel; RabbitMQ permissions, tenant isolation, and secret management remain mandatory. |

## 14. Scenario Exercise

**Prompt:** An application with `spring.rabbitmq.host=rabbitmq-service.internal` uses TLS on port 5671. When broker node A is running, the app connects cleanly; on failover to node B at `rabbit-b.internal`, logs show:

```text
javax.net.ssl.SSLHandshakeException:
  No subject alternative DNS name matching rabbit-b.internal found
```

Node B has a certificate signed by **the same CA** as node A, but its SAN only lists `rabbit-a.internal`.

**Tasks:**

1. Determine whether this is a chain validation error or a hostname verification error. Why is a valid CA not enough?
2. If the application uses `spring.rabbitmq.addresses` to connect directly to each node, which SANs must each node's certificate have?
3. If the application goes through a load balancer with one stable DNS name, how would you manage certificates and TLS termination?
4. Explain why fixing this with `verify-hostname=false` is wrong.
5. Plan reissuing node B's certificate and running negative/positive tests before moving to production.
6. After fixing TLS, do you need to check `@RabbitListener` redelivery or `RabbitTemplate` publisher confirms? Why?

**Suggested approach:** Issue a certificate containing a SAN for **the endpoint name actually connected to**, signed by a CA the application trusts; keep hostname verification enabled, test a new connection, and reconcile any publishes/consumes with uncertain outcomes during failover. If the connection dropped after a database commit but before consumer ack, RabbitMQ may redeliver and the business logic must be idempotent.

## 15. Takeaways and References

A secure Spring AMQP connection to RabbitMQ needs **three separate layers**: (1) TLS encrypting the transport, (2) the client verifying **server certificate chain + hostname SAN**, and (3) RabbitMQ enforcing **AMQP authentication and authorization** for the right user/vhost/queue/exchange. A `trust store` defines which CAs the client trusts; a `key store` is only needed for client identity when configuring mTLS; Spring Boot supports configuring `spring.rabbitmq.ssl.*` directly as well as SSL bundles.

TLS troubleshooting must be grounded in evidence about trust anchors, SANs, validity dates, and chains—**never by disabling certificate verification**. During CA/certificate rotation or post-incident reconnection, continue validating broker identity on **new connections**, while monitoring publisher confirms, consumer redelivery, retry/DLQ, and idempotency to keep asynchronous processing reliable.

**Official references:**

- RabbitMQ — TLS Support: https://www.rabbitmq.com/docs/ssl
- RabbitMQ — Troubleshooting TLS-enabled Connections: https://www.rabbitmq.com/docs/troubleshooting-ssl
- RabbitMQ — URI Query Parameters (TLS parameters): https://www.rabbitmq.com/docs/uri-query-parameters
- RabbitMQ — Authentication and Authorization: https://www.rabbitmq.com/docs/access-control
- Spring AMQP — Connection and Resource Management (`RabbitConnectionFactoryBean`, SSL): https://docs.spring.io/spring-amqp/reference/amqp/connections.html
- Spring Boot 3.5 — Common Application Properties (`spring.rabbitmq.ssl.*`): https://docs.spring.io/spring-boot/3.5/appendix/application-properties/
- Spring Boot — SSL Bundles: https://docs.spring.io/spring-boot/reference/features/ssl.html
- Spring Boot — RabbitMQ / AMQP 0-9-1: https://docs.spring.io/spring-boot/reference/messaging/amqp.html
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
