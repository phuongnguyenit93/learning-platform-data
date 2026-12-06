# Mutual TLS and Client Certificate Authentication in RabbitMQ

A service publishing order events through RabbitMQ can connect via `amqp://` with a username and password. That is simple to set up, yet requires password management, transport security, and credential protection. **Mutual TLS (mTLS)** provides another layer of defense: **the client verifies the RabbitMQ server certificate while the server requires and verifies the client's certificate**. When combined with **SASL EXTERNAL** and RabbitMQ's certificate authentication plugin, applications can also **log in using an X.509 identity** instead of sending passwords over the AMQP session.

This lesson belongs to the **Security** chapter of the RabbitMQ module. Examples use **AMQP 0-9-1** connections, RabbitMQ 4.x, the Java Client, and Spring Boot/Spring AMQP. The focus is securing publisher/consumer connections, though the concepts also carry over to cluster design, policies, and secure messaging operations. Certificate-generation commands are strictly for **isolated lab environments**; production must rely on organization-approved PKI and secret management.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish one-way TLS, **transport-layer mTLS**, **SASL EXTERNAL**, and **RabbitMQ authorization**.
- Understand the roles of CA, certificate chain, private key, SAN, EKU, keystore, and truststore.
- Configure a RabbitMQ TLS listener to verify **and require** client certificates.
- Enable `rabbitmq_auth_mechanism_ssl`, map certificates to RabbitMQ usernames, and grant minimal vhost permissions.
- Connect from the Java RabbitMQ Client using `SSLContext`, `DefaultSaslConfig.EXTERNAL`, and hostname verification.
- Configure a Spring Boot AMQP 0-9-1 application with keystore/truststore and SASL EXTERNAL.
- Test valid cases as well as missing certificate, wrong CA, wrong SAN, nonexistent user, and denied vhost permissions.
- Establish procedures for rotation, auditing, certificate expiration monitoring, and safe troubleshooting.

## 2. Three Security Layers That Must Not Be Conflated

**TLS** encrypts data in transit and lets parties prove cryptographic identity. **SASL** handles identity authentication within the AMQP 0-9-1 protocol. **Authorization** decides whether the authenticated user may access a vhost, publish to an exchange, or consume from a queue.

| Mechanism | Question Answered | Config Example | If Missing |
| --- | --- | --- | --- |
| TLS encryption | Is traffic encrypted in transit? | `listeners.ssl.default=5671` | Traffic can be exposed over plain TCP |
| Server certificate validation | Is the client talking to the real RabbitMQ server? | CA truststore + hostname verification | Risk of connecting to an impostor / MITM |
| Client certificate verification (mTLS) | Does the server verify the client's certificate identity? | `verify_peer` + `fail_if_no_peer_cert=true` | Clients lacking certs can proceed further |
| SASL EXTERNAL + cert mapping | **Which RabbitMQ user** does the client map to? | Plugin `rabbitmq_auth_mechanism_ssl`, `ssl_cert_login_from` | TLS succeeds, yet cert-based AMQP login fails |
| Vhost/resource authorization | Where can the user operate? | `rabbitmqctl set_permissions` | Auth succeeds, yet access/operations are refused |

### 2.1. Connection Flow Diagram

```mermaid
sequenceDiagram
    participant C as Orders Java Client
    participant B as RabbitMQ TLS Listener
    participant A as AMQP Auth / ACL
    C->>B: TLS ClientHello
    B-->>C: Server certificate + chain
    Note over C: Check CA, validity,<br/>SAN matches hostname
    B->>C: Request client certificate
    C-->>B: Client certificate + proof of private key
    Note over B: Check CA chain, EKU,<br/>validity, revocation policy
    B-->>C: TLS handshake succeeds
    C->>A: AMQP connection.start-ok<br/>mechanism=EXTERNAL
    A->>A: Read CN/SAN/DN from client cert<br/>map to RabbitMQ user
    A->>A: Check user & vhost permissions
    A-->>C: AMQP connection.open-ok
    C->>B: Open channel, publish/consume over TLS
```

**Crucial:** A successful TLS handshake **does not prove** the client authenticated as a RabbitMQ user, and successful login **does not prove** the user holds permissions on all queues/exchanges. Each step has separate policies and logs.

### 2.2. How One-Way TLS Differs from mTLS

- **Server-auth TLS:** The client verifies the server certificate. The server may **not require** a client certificate; clients typically authenticate AMQP using `PLAIN`/`AMQPLAIN` over the encrypted TLS channel.
- **mTLS:** The server requires a client certificate and validates its CA/chain, while the client validates the server certificate and hostname.
- **mTLS + EXTERNAL:** Beyond mutual certificate verification at TLS, a RabbitMQ plugin maps fields from the client certificate to a user for AMQP authentication.

An application can use **mTLS + username/password**, in which case the client certificate acts as an extra TLS check and **does not automatically replace the password**. To authenticate with the certificate itself, both server and client must use `EXTERNAL`.

## 3. PKI Components to Understand

| Component | Example | Role |
| --- | --- | --- |
| Root CA | `ca.crt` + protected CA private key | Trust anchor signing server/client certificates |
| Intermediate CA | Intermediate CA (system-dependent) | Signs leaf certs; full chain must be presented |
| Server certificate | `server.crt` | Authenticates RabbitMQ server; SAN must match client's DNS target |
| Server private key | `server.key` | Stays on broker/secret store; never sent to clients |
| Client certificate | `orders-client.crt` | mTLS identity for orders-service |
| Client private key | `orders-client.key` | Stays on orders-service/secret store; proves cert possession |
| Broker CA bundle | `ca.crt` | Used by RabbitMQ to verify client certificate chains |
| Java truststore | `truststore.p12` | Used by client to verify server certificate chains |
| Java keystore | `client.p12` | Contains client certificate + private key presented to RabbitMQ |

### 3.1. Common Name, SAN, and Extended Key Usage

**SAN — Subject Alternative Name** is the standard place for modern server DNS/IP identifiers. If a client connects to `rabbitmq.lab.internal`, the server certificate must include SAN `DNS:rabbitmq.lab.internal`; `CN=localhost` alone **is not enough** for hostname verification in most modern TLS clients.

**EKU — Extended Key Usage** restricts what a certificate may be used for:

- Server certificate: EKU `serverAuth`.
- Client certificate: EKU `clientAuth`.

Certificates also require appropriate `Key Usage`, `Basic Constraints`, validity dates, CA chain, and infrastructure-supported key algorithms/sizes. Avoid reusing a single leaf certificate with both `serverAuth` and `clientAuth` unless specifically required by PKI design.

### 3.2. A Certificate Is Not a Private Key

A server/client certificate contains the **public key** and CA-signed attributes; it may be distributed where needed for verification. The **private key** must remain confidential—never push it to Git, public Docker images, logs, HTTP endpoints, or chat. If a client private key leaks, anyone holding it can impersonate that service until the certificate is revoked or expires and active sessions are handled.

**Note:** Simply trusting a CA does not mean any certificate signed by that CA gains access to every vhost. Beyond TLS verification, **username mapping and RabbitMQ permissions** still apply. When multiple services share a CA, enforce strict certificate/identity issuance policies and consider separate CAs, trust-store allowlists, or complementary authn/authz controls.

## 4. Configuring a RabbitMQ TLS Listener Requiring Client Certificates

This illustrative `rabbitmq.conf` targets a **lab broker**. Paths point to **PEM files existing on the RabbitMQ node's host/volume**, not on client machines.

```ini
# AMQP over TLS (commonly port 5671 by default).
listeners.ssl.default = 5671

# Allow AMQP clients to connect only via TLS in this lab.
# Be careful if existing clients still use AMQP TCP port 5672.
listeners.tcp = none

# Trusted CA for verifying client certificates.
ssl_options.cacertfile = /etc/rabbitmq/tls/ca.crt

# RabbitMQ server identity and private key.
ssl_options.certfile = /etc/rabbitmq/tls/server.crt
ssl_options.keyfile = /etc/rabbitmq/tls/server.key

# Verify client certificates and REJECT clients that do not send one.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true

# Allow only TLS versions matching infrastructure policy, e.g., TLS 1.2/1.3.
# Choose syntax/ciphers based on your running RabbitMQ + Erlang/OTP version.
```

**Two decisive server-side mTLS lines:**

1. `ssl_options.verify=verify_peer` enables peer certificate verification against the CA bundle/trust constraints.
2. `ssl_options.fail_if_no_peer_cert=true` forces TLS clients to present a certificate; if `false`, a client without a certificate can still complete the TLS handshake.

Setting `listeners.tcp=none` on a broker with live clients on port 5672 will cut off those clients once applied. Production requires a **migration plan, phased mTLS rollout, and rollback plan** rather than shutting down old listeners abruptly.

### 4.1. Verify the Broker Actually Listens on TLS

```bash
# On the RabbitMQ host/Pod:
rabbitmq-diagnostics listeners

# Or:
rabbitmq-diagnostics status
```

Look for the `amqp/ssl` listener on port `5671`. Edits to `rabbitmq.conf` must be picked up through your deployment/restart procedure. Never assume "TLS is enabled" just because a config file was edited; verify **effective configuration, listeners, and broker logs**.

### 4.2. Do Not Confuse Application TLS with Other TLS Paths

| Connection Path | Example | Independent Configuration |
| --- | --- | --- |
| Java Client ↔ AMQP listener | `amqps://rabbitmq.lab.internal:5671` | `listeners.ssl.*` and `ssl_options.*` |
| HTTP Management UI/API | `https://...:15671` | `management.ssl.*`, not enabled automatically by AMQP TLS |
| RabbitMQ node ↔ node | Erlang distribution | Separate inter-node TLS configuration |
| MQTT/STOMP/Streams | Corresponding plugins/protocols | TLS listeners per protocol |

Securing the AMQP listener does not automatically encrypt HTTP Management API or inter-node traffic. If a proxy/load balancer terminates TLS, clarify whether the **proxy or RabbitMQ** verifies the client cert; an mTLS handshake at the proxy **does not automatically propagate** as a TLS peer certificate on the backend RabbitMQ node.

## 5. AMQP Authentication with X.509: Enabling the Plugin and SASL EXTERNAL

**This is separate from enabling an mTLS listener.** RabbitMQ provides the `rabbitmq_auth_mechanism_ssl` plugin to map a client certificate to a RabbitMQ user when the AMQP client selects `EXTERNAL`.

On the lab RabbitMQ node:

```bash
rabbitmq-plugins enable rabbitmq_auth_mechanism_ssl
rabbitmq-plugins list --enabled
```

Then add to `rabbitmq.conf`:

```ini
# Accept only certificate-based AMQP authentication for the EXTERNAL lab.
auth_mechanisms.1 = EXTERNAL

# Extract username from the Subject CN of the client certificate.
ssl_cert_login_from = common_name
```

A client certificate with `Subject: CN=orders_client` maps to RabbitMQ username `orders_client` when the client uses `EXTERNAL`. **The matching RabbitMQ user must exist** in the configured authn/authz backend and hold permissions on the vhost.

To support a **phased migration**, you can also allow `PLAIN` on the TLS listener:

```ini
auth_mechanisms.1 = EXTERNAL
auth_mechanisms.2 = PLAIN
```

**Warning:** Keeping `PLAIN` allows clients to still log in with passwords if the mechanism and user permit it. Organizations requiring **certificate-only authentication** should restrict `PLAIN` on the appropriate listener/vhost or clear passwords on certificate-only users and test that passwords cannot act as a bypass. `ssl_options.fail_if_no_peer_cert=true` still forces a TLS client certificate even when `PLAIN` is selected.

### 5.1. Which Certificate Field Supplies the User Identity?

```ini
# Simple option for the lab:
ssl_cert_login_from = common_name
```

| Value | Username Extracted From | Notes |
| --- | --- | --- |
| `distinguished_name` | **Full Subject DN**; RabbitMQ's default | Must create a user matching the exact DN string |
| `common_name` | Subject CN | Human-readable; CA must prevent CN spoofing/collisions |
| `subject_alternative_name` | A SAN entry, e.g., DNS or email | Requires configuring `ssl_cert_login_san_type` and `ssl_cert_login_san_index` |

For example, if the server uses `ssl_cert_login_from=common_name` and the client cert has `CN=payments_client`, RabbitMQ looks up user `payments_client`—it does **not** use `orders_client` just because the Java config had `username=orders_client`. Under `EXTERNAL`, client-supplied username/password fields **are not the source of identity**.

In production, SAN-based service identities often govern better than generic CNs, provided the SAN type/format matches your PKI and RabbitMQ version. Never change mapping from CN to DN/SAN before migrating existing certificates and accounts.

### 5.2. Creating a Certificate-Authenticated User and Granting Permissions

This lab uses the internal backend; run admin commands from a privileged account:

```bash
rabbitmqctl add_vhost tls_lab

# Run once if user does not exist; illustrative temporary password.
# Never use real passwords in shell history/CI logs.
rabbitmqctl add_user orders_client 'LAB_TEMP_PASSWORD_CHANGE_ME'

# Prevent this account from logging in via PLAIN with a password:
rabbitmqctl clear_password orders_client

# Broad permissions ONLY for the isolated lab vhost.
rabbitmqctl set_permissions -p tls_lab orders_client '.*' '.*' '.*'

rabbitmqctl list_users
rabbitmqctl list_permissions -p tls_lab
```

Clearing the password does not block `EXTERNAL`, since identity comes from the certificate and backend user. In production, enforce **least privilege**:

- Publishers receive `write` only on target exchanges.
- Consumers receive `read` only on target queues.
- `configure` is granted only to services that genuinely must create/alter topology.
- Give each service its own user and certificate, scoping vhosts and permissions strictly.

**Never create a `guest` user for mTLS**, and never assign the `administrator` tag to application producers/consumers. If your organization uses LDAP/OAuth/another backend, verify how mapping and permissions work in that backend rather than assuming `rabbitmqctl add_user` applies everywhere.

## 6. Generating Lab Certificates with OpenSSL

In production, certificates should be issued by an **approved internal PKI/CA** with identity verification, lifecycle management, and rotation. The commands below create an **unencrypted CA and private keys strictly for learning in an isolated lab**. Never reuse this lab CA or keys in production.

### 6.1. Create a Test CA

```bash
# Run inside a fresh lab directory accessible only to you.
# NEVER run inside a repository or public/shared directory.
umask 077

openssl req -x509 -newkey rsa:3072 -sha256 -days 30 -nodes \
  -keyout ca.key -out ca.crt \
  -subj "/CN=RabbitMQ Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

In the lab, `ca.key` is the certificate-signing key. **Never copy `ca.key` onto the RabbitMQ node or clients.** Distribute only `ca.crt` to parties that must trust the CA; keep the CA key protected. In production, a root CA is typically offline or protected by an HSM/secret manager.

### 6.2. Create a Server Certificate with SAN and `serverAuth` EKU

```bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout server.key -out server.csr \
  -subj "/CN=localhost"

cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,DNS:rabbitmq.lab.internal
EOF

openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key \
  -CAcreateserial -out server.crt -days 30 -sha256 \
  -extfile server.ext
```

Because the client connects to `localhost`, the server certificate includes `DNS:localhost`. If a real app connects to `rmq.prod.example.com`, the certificate must include that name in SAN, and the client must connect using that exact DNS name for hostname verification to succeed. **Never switch to an IP or disable hostname verification to mask a SAN mismatch.**

### 6.3. Create a Client Certificate with `CN=orders_client`

```bash
openssl req -new -newkey rsa:3072 -nodes \
  -keyout orders-client.key -out orders-client.csr \
  -subj "/CN=orders_client"

cat > client.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=clientAuth
EOF

openssl x509 -req -in orders-client.csr -CA ca.crt -CAkey ca.key \
  -CAcreateserial -out orders-client.crt -days 30 -sha256 \
  -extfile client.ext

# Restrict private key permissions in Linux/macOS labs.
chmod 600 ca.key server.key orders-client.key
```

Because Section 5 sets `ssl_cert_login_from=common_name`, the client certificate carries `CN=orders_client` to map to the identically named RabbitMQ user. Do not confuse client and server certificates: they have **different EKUs**. A client certificate does not need a SAN matching the server DNS to log in; client hostname verification checks the **server certificate**.

### 6.4. Inspect Certificate Contents and Validity

```bash
openssl x509 -in server.crt -noout -subject -issuer -dates
openssl x509 -in orders-client.crt -noout -subject -issuer -dates

# Inspect full SAN/EKU/KU details on both certificates:
openssl x509 -in server.crt -noout -text
openssl x509 -in orders-client.crt -noout -text

# Verify trust chain and purpose:
openssl verify -CAfile ca.crt -purpose sslserver server.crt
openssl verify -CAfile ca.crt -purpose sslclient orders-client.crt
```

Before deploying certificates, verify `Subject Alternative Name`, `Extended Key Usage`, `notBefore/notAfter`, and the issuer/CA chain. For these lab certs, the server SAN must include `DNS:localhost` and the client cert must carry `CN=orders_client`.

### 6.5. Placing Certificates on RabbitMQ

The broker expects the paths configured in Section 4's `rabbitmq.conf`:

```text
/etc/rabbitmq/tls/
  ca.crt          # Public CA certificate to verify clients
  server.crt      # Server leaf certificate (with any required chain)
  server.key      # Server PRIVATE KEY, restricted read permissions
```

In containers/Kubernetes, mount them via secrets/volumes with appropriate permissions. Verify the **OS user running RabbitMQ** can read the files and traverse parent directories. Never copy the CA private key to the broker. When changing cert paths or listener settings, deploy/restart per procedure and confirm listeners come up.

## 7. Converting Client Cert/CA into Java KeyStores

RabbitMQ reads PEM directly, whereas Java TLS APIs commonly use **PKCS#12 keystores** and **truststores**. They serve distinct roles:

| File | Contents | Consumer |
| --- | --- | --- |
| `orders-client.p12` | Private key + client cert/chain | Java client `KeyManagerFactory` |
| `rabbit-truststore.p12` | Trusted CA cert to verify broker | Java client `TrustManagerFactory` |
| `server.crt`/`server.key` | Server identity | RabbitMQ Erlang/OTP TLS stack |

### 7.1. Create a PKCS#12 Client Keystore

```bash
# OpenSSL prompts for a password protecting the .p12 file during export.
openssl pkcs12 -export \
  -inkey orders-client.key \
  -in orders-client.crt \
  -certfile ca.crt \
  -name "orders-client" \
  -out orders-client.p12
```

Never hardcode sample passwords in `application.yml`, Java source, or Docker images. In Spring Boot, pass the keystore password via environment variables or a secret store. If the PKCS#12 file uses a separate private-key password, `KeyManagerFactory.init` must receive that exact key password.

### 7.2. Create a Truststore Containing the CA Certificate

```bash
# keytool prompts for a truststore password and CA confirmation.
keytool -importcert \
  -alias rabbitmq-lab-ca \
  -file ca.crt \
  -keystore rabbit-truststore.p12 \
  -storetype PKCS12

# List only public certificates (does not print private keys).
keytool -list -keystore rabbit-truststore.p12 -storetype PKCS12
```

A truststore holds **public CAs**, never client private keys. Never import client private keys into the truststore by mistake. Production can use **Spring SSL bundles**, JKS/PKCS12, or runtime-managed trust roots, while keeping truststore/keystore contents and lifecycles accurate.

### 7.3. Distinguishing Keystore vs. Truststore When Debugging

- Wrong `orders-client.p12`: client fails to present a certificate, or presents the wrong `CN`/EKU.
- Wrong `rabbit-truststore.p12`: client does not trust the server certificate; TLS handshake fails.
- Broker missing right CA in `ssl_options.cacertfile`: server does not trust the client certificate; TLS handshake fails.
- Trusted CA yet wrong SAN: client still **must reject the server** due to hostname mismatch.
- TLS succeeds yet `orders_client` is missing or unauthorized: **AMQP authentication/authorization fails**, not necessarily TLS.

## 8. Java RabbitMQ Client: TLS + Hostname Verification + EXTERNAL

This snippet uses `com.rabbitmq:amqp-client` (a stable version compatible with your JDK). Paths and passwords are read from **test environment variables** rather than hardcoded:

```text
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5671
RABBITMQ_VHOST=tls_lab
RABBITMQ_CLIENT_P12=/secrets/orders-client.p12
RABBITMQ_TRUST_P12=/secrets/rabbit-truststore.p12
RABBITMQ_CLIENT_P12_PASSWORD=<secret injected>
RABBITMQ_TRUST_P12_PASSWORD=<secret injected>
```

**`MtlsExternalClient.java`**

```java
package example.rabbitmq.security;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultSaslConfig;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.Arrays;

public final class MtlsExternalClient {

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env: " + name);
        }
        return value;
    }

    private static SSLContext buildSslContext() throws Exception {
        char[] keyPassword = required(
                "RABBITMQ_CLIENT_P12_PASSWORD").toCharArray();
        char[] trustPassword = required(
                "RABBITMQ_TRUST_P12_PASSWORD").toCharArray();

        try {
            KeyStore keys = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(
                    Path.of(required("RABBITMQ_CLIENT_P12")))) {
                keys.load(in, keyPassword);
            }

            KeyManagerFactory kmf =
                    KeyManagerFactory.getInstance(
                            KeyManagerFactory.getDefaultAlgorithm());
            kmf.init(keys, keyPassword);

            KeyStore trusted = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(
                    Path.of(required("RABBITMQ_TRUST_P12")))) {
                trusted.load(in, trustPassword);
            }

            TrustManagerFactory tmf =
                    TrustManagerFactory.getInstance(
                            TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(trusted);

            // Allow runtime to select TLS 1.2/1.3 per JDK policy.
            SSLContext ssl = SSLContext.getInstance("TLS");
            ssl.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);
            return ssl;
        } finally {
            Arrays.fill(keyPassword, '\0');
            Arrays.fill(trustPassword, '\0');
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(required("RABBITMQ_HOST"));
        factory.setPort(Integer.parseInt(
                System.getenv().getOrDefault("RABBITMQ_PORT", "5671")));
        factory.setVirtualHost(
                System.getenv().getOrDefault("RABBITMQ_VHOST", "tls_lab"));

        factory.useSslProtocol(buildSslContext());
        factory.enableHostnameVerification();

        // This explicitly selects SASL EXTERNAL instead of PLAIN.
        factory.setSaslConfig(DefaultSaslConfig.EXTERNAL);

        // Lab example does not need automatic recovery.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection =
                     factory.newConnection("orders-mtls-lab");
             Channel channel = connection.createChannel()) {
            System.out.println(
                    "TLS + EXTERNAL login succeeded: " + connection.isOpen());
            // Operate only on authorized exchanges/queues here.
        }
    }
}
```

**Four non-negotiable details:**

1. `KeyManagerFactory` supplies the **client private key and certificate** when requested by the server.
2. `TrustManagerFactory` supplies the **client's trusted CA** to validate the server chain.
3. `factory.enableHostnameVerification()` enforces SAN-to-hostname matching instead of accepting any hostname under a trusted CA.
4. `factory.setSaslConfig(DefaultSaslConfig.EXTERNAL)` requests **certificate-based AMQP authentication**. Without it, the Java Client may try `PLAIN` and fail against an EXTERNAL-only broker.

The example intentionally **omits** `setUsername`/`setPassword`, because the lab broker enables only `EXTERNAL`. In some setups, supplied username/password fields are ignored under EXTERNAL; never rely on them to verify which user logged in.

**Never use** `useSslProtocol()` without a proper verifying truststore and assume it is secure, never install an always-true `TrustManager`, and never disable hostname verification to work around certificate errors. Disabling server verification lets network attackers impersonate RabbitMQ.

### 8.1. Why Can Connection Fail Even When the TLS Handshake Succeeds?

Only after the TLS handshake does RabbitMQ check the user extracted from the certificate, vhost `tls_lab` permissions, and `EXTERNAL`. A valid cert with `CN=unknown_client` lacking a matching user **can pass TLS** and then fail at **AMQP login**. The Java Client throws an exception in `newConnection()`, and RabbitMQ logs record the authentication failure. Do not assume every `SSLHandshakeException` involves usernames, nor that every auth failure is a CA problem.

## 9. Spring Boot: Connecting to mTLS RabbitMQ via Spring AMQP

When using `spring-boot-starter-amqp`, two parts work together:

1. `spring.rabbitmq.ssl.*` supplies the **client keystore, server truststore, TLS, and hostname verification** to the connection factory.
2. A `ConnectionFactoryCustomizer` bean selects **SASL EXTERNAL** on the underlying RabbitMQ Java Client inside `CachingConnectionFactory`.

### 9.1. `application.yml` Configuration

Example for Spring Boot 3.5/4.x using `AMQP 0-9-1` (not AMQP 1.0's `spring.amqp.*`):

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5671
    virtual-host: tls_lab
    ssl:
      enabled: true
      # Never place PKCS#12 private keys in public source or JARs.
      key-store: file:/run/secrets/rabbitmq/orders-client.p12
      key-store-type: PKCS12
      # key-store-password: supplied via env var / secret store
      trust-store: file:/run/secrets/rabbitmq/rabbit-truststore.p12
      trust-store-type: PKCS12
      # trust-store-password: supplied via env var / secret store
      validate-server-certificate: true
      verify-hostname: true
```

Environment variables following Spring Boot relaxed binding:

```text
SPRING_RABBITMQ_SSL_KEY_STORE_PASSWORD=<value provided by secret store>
SPRING_RABBITMQ_SSL_TRUST_STORE_PASSWORD=<value provided by secret store>
```

The application must be able to read the paths inside its container/JVM. If local labs place `orders-client.p12` in a home directory, override paths **in a lab profile** rather than pointing the production profile to an invalid path.

In Spring Boot, `spring.rabbitmq.addresses` with `amqps://...` can enable TLS automatically, yet **does not select EXTERNAL**, does not provide certificates, and `amqps` governs TLS transport only. `spring.rabbitmq.username`/`password` are not the authentication source under `EXTERNAL`; never leave production passwords in config merely because the property exists.

### 9.2. Required Bean for SASL EXTERNAL

**Spring Boot 3.5.x**:

```java
package example.rabbitmq.security;

import com.rabbitmq.client.DefaultSaslConfig;
import org.springframework.boot.autoconfigure.amqp.ConnectionFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExternalAuthConfiguration {

    @Bean
    ConnectionFactoryCustomizer rabbitMqExternalAuthCustomizer() {
        return javaClientFactory ->
                javaClientFactory.setSaslConfig(DefaultSaslConfig.EXTERNAL);
    }
}
```

**Spring Boot 4.x:** `ConnectionFactoryCustomizer` moves to package `org.springframework.boot.amqp.autoconfigure.ConnectionFactoryCustomizer`. The bean logic remains identical; adjust the import per your BOM version. Both customize `com.rabbitmq.client.ConnectionFactory`, not an arbitrary Spring Security authentication implementation.

If you instantiate a factory manually instead of relying on Spring Boot auto-configuration, apply SASL EXTERNAL directly to the **native client connection factory actually used by listeners/publishers**. A customizer bean has no effect on a standalone factory not managed by Boot.

### 9.3. Running Spring Boot Across Multiple Replicas

Each replica needs secure access to its client keystore and truststore; issue **per-workload/per-instance certificates** or per-service identities according to your PKI policy. Whichever certificate identity RabbitMQ maps to a username receives that username's permissions. Avoid generating one private key and copying it permanently across every service, which weakens per-party revocation during incidents.

For Kubernetes/secret rotation:

- Mount key/trust material from managed secrets with restricted read permissions.
- Never bake `*.p12`/`*.key` files into container images or public ConfigMaps.
- Updating secret files **does not automatically** reload new keys on open connections. You need `SSLContext` reload logic, connection factory recreation, or rolling application restarts depending on the framework.
- Implement `readiness`/`startup` probes checking real mTLS connectivity, not just file existence.
- Use backoff when multiple replicas reconnect after rotation; monitor connection churn and broker quotas.

## 10. OpenSSL: Testing the mTLS Handshake Separately from AMQP Login

Before debugging Spring/Java, isolate TLS errors with OpenSSL. Assume the lab RabbitMQ listens on `localhost:5671` with server certificate SAN `DNS:localhost`.

### 10.1. Valid Handshake with Client Certificate

```bash
openssl s_client \
  -connect localhost:5671 \
  -servername localhost \
  -CAfile ca.crt \
  -cert orders-client.crt \
  -key orders-client.key \
  -verify_hostname localhost \
  -verify_return_error
```

Inspect the certificate chain, TLS version, cipher, and hostname result; expected output includes `Verify return code: 0 (ok)` when chain and hostname match. `s_client` is a **TLS client**, **not an AMQP 0-9-1 client**; after the handshake succeeds, it sends no AMQP SASL EXTERNAL frames, so RabbitMQ may close the connection for lacking AMQP frames. **That is not evidence that AMQP certificate login failed.**

### 10.2. Testing Without Presenting a Client Certificate

```bash
openssl s_client \
  -connect localhost:5671 \
  -servername localhost \
  -CAfile ca.crt \
  -verify_hostname localhost \
  -verify_return_error
```

With `ssl_options.fail_if_no_peer_cert=true`, the server must reject a client **without a certificate** during the TLS handshake/subsequent TLS read. Depending on TLS 1.2/1.3 and how `s_client` awaits data, `certificate required`/handshake failure may appear after an I/O step; inspect **broker logs**. Never treat an open TCP port as a passing mTLS handshake.

### 10.3. Testing a Wrong Hostname

```bash
openssl s_client \
  -connect localhost:5671 \
  -servername wrong.example.test \
  -CAfile ca.crt \
  -cert orders-client.crt \
  -key orders-client.key \
  -verify_hostname wrong.example.test \
  -verify_return_error
```

Because the server cert lacks SAN `DNS:wrong.example.test`, hostname verification must fail. **Never fix this by disabling `-verify_hostname` or `factory.enableHostnameVerification()`**; issue a certificate with the right SAN or connect via the real DNS name.

### 10.4. Testing an Untrusted CA

Replace `-CAfile ca.crt` with a test CA that is **not the issuer** of the server certificate. The TLS client must reject the server chain. Symmetrically on the broker side, a client certificate signed by a CA absent from `ssl_options.cacertfile` must be rejected by the server when `verify_peer` and `fail_if_no_peer_cert` are enabled.

**Never use `-verify 0`/`-no_check_time` or a `TrustManager` accepting all certificates to pass.** Skipping verification invalidates the lab's proof of mTLS.

## 11. Verifying AMQP Authentication and Authorization in Java

Once OpenSSL TLS tests pass, run `MtlsExternalClient` from Section 8:

- If **TLS and EXTERNAL login succeed**, the connection opens.
- If the certificate's CA is trusted yet `CN=orders_client` **has no** matching RabbitMQ user, TLS can succeed while AMQP login is rejected.
- If the user exists yet **lacks permissions** on `tls_lab`, `connection.open` fails with an authorization error.
- If the user enters the vhost yet lacks queue/exchange permissions, the connection can open while specific AMQP commands fail/close the channel.

### 11.1. Confirm RabbitMQ Authenticated via EXTERNAL

In another admin terminal while the Java connection remains open:

```bash
rabbitmqctl list_connections \
  name user vhost auth_mechanism ssl ssl_protocol peer_cert_subject
```

Expected columns:

| Column | Expected Example | Meaning |
| --- | --- | --- |
| `user` | `orders_client` | Mapped RabbitMQ user |
| `vhost` | `tls_lab` | Permitted vhost |
| `auth_mechanism` | `EXTERNAL` | **Not PLAIN** |
| `ssl` | `true` | Transport uses TLS |
| `ssl_protocol` | `tlsv1.2` or `tlsv1.3` | Negotiated TLS version |
| `peer_cert_subject` | Subject containing `CN=orders_client` | Client certificate was presented |

`peer_cert_subject` helps debugging, yet do not print full Subject DNs into public logs if they contain private info. Depending on broker/CLI version, verify available column names with `rabbitmqctl list_connections --help`.

**Do not check only `ssl=true` and conclude certificate auth is active.** A TLS connection can still use `PLAIN`. Likewise, `auth_mechanism=EXTERNAL` and `ssl=true` do not automatically grant publish/consume permissions; RabbitMQ authorization still applies.

### 11.2. Testing Permissions After Authentication

In the lab, create dedicated queues/exchanges and verify the three permissions:

```bash
# Narrow lab permissions for illustration:
# configure: only resources prefixed with orders.
# write: only exchange orders.events
# read: only queue orders.inbox
rabbitmqctl set_permissions -p tls_lab orders_client \
  '^orders\..*' '^orders\.events$' '^orders\.inbox$'
```

This example assumes topology with exchange `orders.events`, queue `orders.inbox`, and the required binding, where the user may act only on those resources per RabbitMQ rules. Do not have the app declare a differently named exchange and blame mTLS when `configure` actually blocked it. When testing consumers, create topology with a separate admin if the app user lacks `configure`.

## 12. mTLS Security Test Matrix

A single passing test is insufficient. **Negative** tests confirm invalid clients are properly rejected.

| # | Input | TLS Handshake | AMQP Authn / Authz | Expected |
| --- | --- | --- | --- | --- |
| 1 | Valid CA, client cert `CN=orders_client`, matching server SAN | Pass | EXTERNAL + vhost permission pass | Connection works |
| 2 | No client certificate | **Fail** (server demands cert) | Never reached | No AMQP connection |
| 3 | Client cert signed by different CA | **Fail** at broker | Never reached | No AMQP connection |
| 4 | Java truststore does not trust server CA | **Fail** at client | Never reached | No AMQP connection |
| 5 | Server cert SAN does not match host | **Fail** at client | Never reached | Never disable hostname verification |
| 6 | Client cert expired or not yet valid | **Fail** during validation | Never reached | Rejected with expiry reported |
| 7 | Client cert valid CA yet `CN=unknown_client` | Pass | **Fail** (no such user) | AMQP connection rejected |
| 8 | Client cert `CN=orders_client`, user lacks `tls_lab` permission | Pass | Auth passes, vhost authz fails | Vhost access denied |
| 9 | User has vhost yet lacks queue/exchange permission | Pass | Auth passes, operation authz fails | Resource operation blocked |
| 10 | Client provides cert yet selects PLAIN; broker allows only EXTERNAL | Pass | **Fail** (disallowed mechanism) | No AMQP connection |
| 11 | Client uses `amqp://:5672` when broker sets `listeners.tcp=none` | No TCP listener | No AMQP connection | Connection refused |
| 12 | Client private key and certificate do not match | **Fail** at TLS/client setup | Never reached | Does not work |

**Test objective:** Observe **the exact layer of rejection**. Not every error case produces `SSLHandshakeException`; account/permission failures surface after a successful TLS handshake.

### 12.1. CI or Staging Test Plan

1. Run a test RabbitMQ with TLS listener and production-like plugin settings; generate test CA/certs with restricted scope.
2. Run **positive** Java Client EXTERNAL test and confirm `list_connections` shows `auth_mechanism=EXTERNAL`.
3. Run **negative** tests for missing cert, wrong CA, wrong SAN, expired cert (using a dedicated fixture), nonexistent user, and missing permissions.
4. Assert certificate issuer, Subject/SAN/EKU/expiry in tests rather than only checking an open TLS socket.
5. Verify password fallback is not accidentally enabled, especially when `PLAIN` is also configured.
6. Test rotation: issue a new cert, swap secrets, open a **fresh connection**, and confirm user/permissions still hold.
7. Review broker logs/metrics and clean up lab certificates/vhosts afterward.

**Testcontainers note:** You can run the RabbitMQ image in CI, mount certs from test fixtures/secrets, and enable plugins. Never expose port 5671 to the Internet; bind ports to localhost or an isolated test network. The `openssl` commands above prepare fixtures and are not run by the app while processing messages.

## 13. Certificate Lifecycle Operations: Issuance, Rotation, and Revocation

Certificates expire, private keys can leak, and CAs can change. An mTLS system needs an **ongoing** operational process rather than one-time setup.

### 13.1. Server Certificate Rotation

When the RabbitMQ server certificate nears expiration:

1. Issue a new server certificate with **complete SANs** matching client hostnames, `serverAuth` EKU, and a client-trusted CA chain.
2. Verify the new cert and private key **match**, have the right chain and validity dates, and are readable by the RabbitMQ OS user.
3. If changing CAs, **roll out trust for the new CA to clients first** before switching server certs (dual-trust transition period per policy).
4. Swap server cert/key files via an atomic/supported secret rollout to avoid half-written files.
5. Clear RabbitMQ's SSL PEM cache per your version's docs or perform a controlled rolling restart, then test fresh connections.
6. Remove the old CA from client truststores only after all RabbitMQ nodes serve the new chain and clients are ready.

RabbitMQ TLS docs provide a way to refresh server cert/key files and clear the PEM cache:

```bash
# Run with admin privileges against the target RabbitMQ node.
# Adjust target node as appropriate.
rabbitmqctl eval 'ssl:clear_pem_cache().'

# Verify after certificate replacement:
rabbitmq-diagnostics listeners
```

`ssl:clear_pem_cache()` does not force existing client connections to re-handshake with the new certificate. **TLS certificates are evaluated during handshake or resumption**; open connections can keep old session state. When immediate cutoff is required, plan connection closures/reconnects and verify via logs/metrics.

### 13.2. Client Certificate Rotation

For `orders-service` certs:

1. Issue a new client certificate with `clientAuth`, matching identity mapping (CN/SAN/DN), and dedicated secret.
2. Ensure RabbitMQ's CA/trust policy trusts the new issuer if the CA changed.
3. Update the mounted PKCS#12/secret on the service; never print private keys in logs.
4. **Recreate TLS connections** or rolling-restart replicas; never rely on replacing a `*.p12` file to make open connections reload keys automatically.
5. Inspect `list_connections user auth_mechanism ssl peer_cert_subject` after rotation and watch reconnect error rates.
6. Revoke/remove the old certificate from trust policies once new replicas stabilize, closing stale connections if immediate cutoff is needed.

If the client identity in the certificate **does not change**, RabbitMQ can keep using the same username/permissions, though you should track serial numbers/fingerprints to confirm connections use the new cert. If identity changes, provision the new user and vhost permissions before rollout; never broaden permissions just to silence login errors.

### 13.3. Revocation Is Not Automatic Just Because a Cert Was CA-Signed

Trusting a **CA** does not automatically make the server check online whether every client certificate has been revoked. CRL/OCSP or per-leaf allowlist behavior depends on the TLS stack, plugins, and PKI configuration. Define clearly:

- Are certificates short-lived or long-lived?
- Is there **CRL/OCSP** or an explicit per-leaf certificate allowlist/denylist?
- On key compromise, what is the maximum window an old certificate may continue connecting?
- Must **active open connections** also be severed immediately, beyond blocking new ones?
- Who can issue/revoke certs and under which identity audit?

RabbitMQ provides the `rabbitmq_trust_store` plugin to manage **leaf certificate allowlists** via files or an HTTPS provider when appropriate. This plugin differs from `rabbitmq_auth_mechanism_ssl`: one checks whether a cert is in the trusted allowlist, while the other maps a cert to a RabbitMQ user. The trust-store plugin is not mandatory for every CA-based mTLS setup.

### 13.4. TLS Session Reuse and Trust Change Propagation

With certificate allowlists in the trust store, RabbitMQ documentation warns that **TLS session caching** can bypass re-checking the allowlist on resumed sessions. If removing a cert from the allowlist must take effect immediately for **new/resumed** connections, consider:

```ini
# Add only when required and benchmarked for security/performance impact.
ssl_options.reuse_sessions = false
```

Also account for open TLS sessions, session tickets/caches, and reload capabilities of your Erlang/OTP version. Never assume updating an allowlist/CRL automatically drops existing connections. Disabling session reuse incurs handshake and CPU overhead and must be measured under realistic traffic.

## 14. Diagnosing mTLS and EXTERNAL Errors by Layer

| Symptom | Typical Layer | Possible Cause | How to Check and Fix |
| --- | --- | --- | --- |
| `Connection refused` to 5671 | Network/listener | No TLS listener, firewall, or wrong port | `rabbitmq-diagnostics listeners`; DNS, TCP route |
| `bad certificate` or `unknown ca` on broker | TLS client verification | Client cert issued by CA untrusted by broker | `ssl_options.cacertfile`, chain, issuer |
| `certificate required` / handshake failure | TLS mTLS | Client presented no cert with `fail_if_no_peer_cert=true` | Java keystore, key managers, broker logs |
| `PKIX path building failed` | Java TLS trust | Java truststore lacks server CA | Check truststore, issuer, and chain |
| `No subject alternative names matching...` | Java hostname verification | Client connects to host outside server SAN | Reissue server cert or use matching hostname |
| `certificate_expired` or `not yet valid` | TLS validation | Cert expired/premature or clock skew | Check `notBefore/notAfter`, NTP, rotation |
| `bad certificate usage` | TLS EKU/KU | Server cert lacks `serverAuth` or client cert lacks `clientAuth` | `openssl x509 -text` |
| TLS handshake OK yet `newConnection()` fails | AMQP authentication | Client uses PLAIN on EXTERNAL-only broker, or plugin disabled | Check `auth_mechanisms` and `setSaslConfig(EXTERNAL)` |
| TLS OK, EXTERNAL still reports unknown user | Identity mapping | `ssl_cert_login_from` mismatches CN/SAN/DN/backend user | Safely inspect Subject and compare with RabbitMQ user |
| Auth OK yet `access to vhost refused` | Authorization | User lacks vhost permission | `list_permissions -p ...` |
| Connection OK, publish/declare fails | Resource authorization | Missing `write`/`configure`/`read` | Permission regexes, resource names, broker logs |
| Cert file updated yet client uses old cert | Rotation/cache | Connection not recreated or context holds old key | Rolling reconnect, PEM cache, client secret reload |
| OpenSSL works yet Spring Boot fails | Client-specific | Keystore type/password/path, EXTERNAL bean, dependency version | Compare TLS settings, Spring logs, actual factory |
| TLS via proxy yet RabbitMQ sees no client cert | Topology | TLS terminates at proxy, plain TCP backend | Use TLS passthrough or appropriate backend auth |

### 14.1. Systematic Investigation Order

1. **Host/port/protocol:** Does DNS and TCP reach `5671`? Is the TLS listener up? Is the client accidentally hitting `amqp://:5672`?
2. **Broker cert:** Is the server cert unexpired with valid SAN and chain, and does the client trust the CA?
3. **Client cert:** Does the broker require a cert, and does the client actually send cert/key with `clientAuth` EKU?
4. **SASL:** Is the plugin enabled? Does the broker advertise `EXTERNAL`? Did the Java/Spring client select EXTERNAL?
5. **Mapping:** Which CN/SAN/DN does `ssl_cert_login_from` extract? Does the RabbitMQ user exist?
6. **Permissions:** Does the user hold vhost and exact resource permissions?
7. **Version/rotation:** Are JDK TLS providers, Erlang/OTP, session caches, and new keystore files actually loaded?

Never log private keys, keystore passwords, or full customer payloads during debugging. If you temporarily enable `javax.net.debug=ssl,handshake` in a JVM test, keep it **short-lived**, protect log access, and turn it off afterward since TLS debug output exposes internal metadata.

### 14.2. Useful Inspection Commands

```bash
# RabbitMQ server:
rabbitmq-diagnostics listeners
rabbitmq-diagnostics --silent tls_versions
rabbitmqctl list_connections name user vhost auth_mechanism ssl ssl_protocol

# On a host with certificates/truststore:
openssl x509 -in server.crt -noout -subject -issuer -dates
openssl x509 -in orders-client.crt -noout -subject -issuer -dates
keytool -list -keystore rabbit-truststore.p12 -storetype PKCS12
```

When running multiple RabbitMQ nodes behind a load balancer, test individual nodes as needed; one node with a stale cert or missing plugin can cause **intermittent route-dependent failures** even when most connections work.

## 15. Operational Safeguards: mTLS Is Not the Only Security Layer

### 15.1. Assumptions to Avoid

**False:** "TLS on port 5671 is enabled, so every client must present a certificate." You actually need `verify_peer` and `fail_if_no_peer_cert=true` to require client certs; merely enabling TLS can still be one-way server-auth TLS.

**False:** "A client with a valid certificate automatically logs into RabbitMQ." You need the cert auth plugin, SASL EXTERNAL, user mapping, and a matching backend user.

**False:** "A client that logged in successfully can publish to any exchange." RabbitMQ still enforces vhost and resource permissions, plus topic permissions if configured.

**False:** "Trusting the CA means hostname verification is unnecessary." A CA can sign certificates for many hosts; clients must still check **hostname/SAN** to avoid connecting to the wrong server.

**False:** "The private key is inside a PKCS#12 file so it can be committed to Git." Password-protecting a PKCS#12 file does not make a private-key container a public artifact; both file and password must be protected.

**False:** "mTLS encrypts RabbitMQ messages stored on disk." TLS protects **traffic in transit**; it does not encrypt messages at rest in queues, logs, backups, or DLQs.

**False:** "mTLS on AMQP automatically secures Management UI, inter-node, and Stream traffic." Each protocol/path needs its own TLS and auth configuration.

### 15.2. Production Control Checklist

| Area | Required Control |
| --- | --- |
| Certificate issuance | Managed PKI, approved service identities, valid EKU/KU/SAN |
| Private key protection | Secret store, strict file permissions, never in logs/images/repos |
| Network path | TLS-only where required, network segmentation, firewalls, clear LB design |
| Trust | Accurate server/client CAs, hostname verification, chain and time checks |
| AMQP authentication | EXTERNAL properly enabled, intentional password fallback policy, no `guest` |
| Users/ACLs | Least privilege per service/vhost/exchange/queue; separate admins from apps |
| Revocation | Defined cert lifetimes, CRL/OCSP/allowlist if used, time bound to drop old connections |
| Rotation | Dual CA trust during transitions, verify fresh connections, rollback plan |
| Monitoring | Cert expiry, TLS handshake error rate, auth failures, connection churn |
| Testing | At minimum all negative cases in Section 12, regular rotation drills |

### 15.3. TLS Ciphers and Versions

Do not force a cipher suite or TLS version unsupported by your clients/JDK/Erlang/OTP. In modern infrastructure, prefer TLS 1.3 and TLS 1.2 per current security standards, dropping TLS 1.0/1.1 unless explicitly approved for compatibility. If restricting ciphers/versions in `ssl_options`, cross-check exact RabbitMQ + Erlang/OTP syntax and test against active Java runtimes.

Do not hardcode `TLSv1.2` in the Java Client just to sidestep a certificate issue. `SSLContext.getInstance("TLS")` lets the runtime negotiate supported versions per policy; pin a specific version only when organizational policy demands it and compatibility is tested.

## 16. Comprehensive Hands-On Lab

**Prerequisites:** An isolated RabbitMQ lab with admin privileges, Java 17+ with the RabbitMQ Java Client, OpenSSL/keytool, certificate config access, and optionally a Spring Boot `spring-boot-starter-amqp` service. Never use production CAs or keys in the lab.

### Lab A — Set Up mTLS and EXTERNAL from Scratch

1. Generate the CA and server/client certificates with valid EKUs and SANs per Section 6.
2. Mount `ca.crt`/`server.crt`/`server.key` on the broker; configure `verify_peer` and `fail_if_no_peer_cert=true`.
3. Enable `rabbitmq_auth_mechanism_ssl`, set `auth_mechanisms.1=EXTERNAL`, and `ssl_cert_login_from=common_name`.
4. Create user `orders_client`, clear its password, and grant permissions on vhost `tls_lab`.
5. Run `rabbitmq-diagnostics listeners` to confirm TLS port 5671.
6. Run `openssl s_client` with the client cert to verify the TLS handshake and hostname.
7. Build PKCS#12 files, run `MtlsExternalClient`, and verify on the broker: `user=orders_client`, `auth_mechanism=EXTERNAL`, `ssl=true`.

### Lab B — Test Without a Client Certificate

1. Run `openssl s_client` **without** `-cert`/`-key`.
2. Observe TLS errors and broker logs. If the client still connects and enters AMQP, check `ssl_options.fail_if_no_peer_cert` and which listener is active.
3. Never "fix" this by disabling the client certificate requirement; the lab goal is proving mTLS enforcement.

### Lab C — Test a Valid Certificate with a Nonexistent User

1. Using the same lab CA, issue another client certificate with `CN=unknown_client` (EKU `clientAuth`).
2. Package it in a separate PKCS#12 and run the Java Client with SASL EXTERNAL.
3. Confirm TLS can succeed while AMQP authentication is rejected because the user does not exist.
4. Create the corresponding user **in the lab** with test vhost permissions, rerun, and observe the transition from auth failure to success.

### Lab D — Test Insufficient Vhost and Resource Permissions

1. Ensure `orders_client` exists with a valid certificate.
2. Remove the user's permissions on `tls_lab` and run the client. Observe access refused when opening the vhost.
3. Restore vhost permissions while narrowing `write` or `read`, then try publishing/consuming unauthorized resources.
4. Record the difference between authentication errors, vhost authorization errors, and resource authorization errors.

### Lab E — Test Wrong CA/SAN and Rotation

1. Connect to the lab server using a truststore containing a **different** CA; Java must reject the server.
2. Use a hostname absent from the SAN; hostname verification must fail.
3. Issue a new valid client certificate with the same identity and replace the PKCS#12 file in the app.
4. Open a fresh connection; prove the broker sees the new cert/client identity rather than assuming old connections update automatically.
5. Plan revocation of the old certificate, closing affected connections, and recovering on failure.

**Completion criteria:** Demonstrate a connection that is **TLS-encrypted**, **mutually certificate-verified**, **logged in via SASL EXTERNAL with an X.509 identity**, and **restricted to the exact vhost/resources**. Missing certs, wrong CA/SAN, and wrong user/permissions must fail at their respective layers.

## 17. Self-Check Questions

1. How do one-way TLS and mTLS differ during certificate verification?
2. Why must `ssl_options.verify=verify_peer` typically pair with `fail_if_no_peer_cert=true` when client certs are mandatory?
3. Does a successful TLS connection prove AMQP authenticated the client via certificate?
4. Which plugin maps a client certificate to a RabbitMQ user?
5. Why must the Java Client call `setSaslConfig(DefaultSaslConfig.EXTERNAL)` when the broker requires cert-based login?
6. How does `ssl_cert_login_from=common_name` differ from `distinguished_name` and `subject_alternative_name`?
7. With a cert `CN=orders_client` when RabbitMQ lacks that user, what happens at TLS vs. AMQP?
8. Why must a cert from a trusted CA still be rejected if the server SAN differs from the target hostname?
9. Which side uses EKU `serverAuth` vs. `clientAuth`?
10. How do Java's `KeyManagerFactory` and `TrustManagerFactory` differ in responsibility?
11. In Spring Boot, why is `spring.rabbitmq.ssl.enabled=true` alone insufficient for SASL EXTERNAL?
12. In `list_connections`, which columns confirm the user logged in via EXTERNAL?
13. Why can a successfully authenticated user still fail to publish to an exchange?
14. Does `openssl s_client` completing a handshake prove `@RabbitListener` will connect?
15. Why must hostname verification never be disabled or replaced with a trust-all `TrustManager` on CA errors?
16. After replacing `client.p12`, does an active connection automatically switch to the new private key?
17. Why does removing a certificate from an allowlist not necessarily sever an open TLS connection immediately?
18. Does mTLS automatically encrypt messages at rest, the Management UI, or inter-node traffic?

## References

- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS listeners, peer verification, certificate chains, EKU, Java Client, certificate-based auth, and rotation.
- [RabbitMQ — Authentication and Access Control](https://www.rabbitmq.com/docs/access-control): SASL EXTERNAL, backend users, vhost/exchange/queue permissions.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): passwordless users and x.509 client authentication.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): listeners, file permissions, PEM formats, OpenSSL, and TLS alerts.
- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins): `rabbitmq_auth_mechanism_ssl` and related plugins.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): user management, permissions, and `list_connections` TLS/auth fields.
- [RabbitMQ Java Client — ConnectionFactory API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ConnectionFactory.html): configuring `SSLContext`, hostname verification, and `SaslConfig`.
- [Spring Boot — AMQP 0-9-1](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.*` and `ConnectionFactoryCustomizer`.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.ssl.*`, key-store/trust-store, and verify-hostname.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): TLS keystore/truststore and connection factories.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): verifying TLS peer certificate chains and hostnames.

**Key Takeaway:** To genuinely enforce **mutual TLS and certificate-based login** in RabbitMQ, all **three independent layers** must be complete: (1) both sides verify certificates during the TLS handshake, (2) the client selects **SASL EXTERNAL** and the broker maps the certificate to a RabbitMQ user, and (3) the user holds **permissions on the exact vhost and resources**. Protect certificates, private keys, and trust stores, monitor expiration, and plan rotation/revocation; mTLS does not replace authorization or other message-protection controls.
