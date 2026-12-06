# TLS for Client Connections and Server Identity Verification in RabbitMQ

## Lesson Objectives

RabbitMQ is commonly used to connect asynchronous publishers and consumers via exchanges, queues, bindings, and routing. When Java or Spring AMQP applications exchange messages over the network, business data and authentication credentials can be exposed if the transport channel is unprotected. **TLS** encrypts the connection; **certificate and server identity verification** ensures the application is connecting to the legitimate RabbitMQ broker rather than an impostor server.

This lesson belongs to the **Security** chapter and focuses on TLS for **AMQP connections between applications and RabbitMQ**. After this lesson, you will be able to:

1. Distinguish TLS encryption, certificate trust-chain validation, and hostname verification against Subject Alternative Names (SAN).
2. Enable a TLS listener in `rabbitmq.conf`; understand the difference between **server-authenticated TLS** and **mutual TLS (mTLS)**.
3. Configure the RabbitMQ Java Client and Spring Boot/Spring AMQP to **verify the server certificate and hostname**.
4. Test TLS handshakes using OpenSSL, diagnose certificate/hostname failures, and distinguish them from AMQP authentication and authorization errors.
5. Design secure connectivity across multiple nodes, load balancers, Kubernetes, and certificate rotation workflows.

> The DNS names, usernames, vhosts, certificate files, and passwords in these examples are illustrative only. Use environment-appropriate certificates, protect private keys, and retrieve secrets from a secret management system.

## 1. What Problem Does TLS Solve?

Plaintext AMQP connections typically use port **5672** with scheme `amqp://`. AMQP over TLS typically uses port **5671** with scheme `amqps://`. TLS protects traffic in transit, yet involves multiple configuration layers:

| Aspect | Mechanism | If Misconfigured |
| --- | --- | --- |
| **Encryption** | TLS handshake establishes session keys to encrypt AMQP traffic | Messages and credentials can be read in transit over plaintext |
| **Certificate chain validation** | Client verifies signatures, validity period, and chain up to a trusted Certificate Authority (CA) | Client could trust certificates not issued by a valid CA |
| **Server identity verification** | Client matches target hostname against the server certificate's SAN | A valid certificate **for another server** could be used to impersonate RabbitMQ |
| **AMQP authn and authz** | Username/password or SASL EXTERNAL; virtual host permissions | TLS succeeds, yet the app is not permitted to send/receive messages |

For example, suppose an application connects to `rmq.prod.example.internal`. An attacker holds a valid certificate for `other.prod.example.internal` (issued by the same internal CA). Checking the CA chain alone is insufficient: **hostname verification must reject it** because `rmq.prod.example.internal` is absent from the expected SANs.

```text
Spring AMQP / RabbitMQ Java Client
         |
         | TCP + TLS to rmq.prod.example.internal:5671
         v
   RabbitMQ TLS listener
         |
         +-- Sends server certificate and chain
         |
Client checks:
         1. Trusted CA / chain; valid, unexpired certificate
         2. SAN contains DNS:rmq.prod.example.internal
         3. Only if both PASS does AMQP authentication begin
         |
         +-- PASS --> username/password and vhost/queue permissions
         +-- FAIL --> abort handshake; send neither messages nor credentials
```

**Enabling TLS does not mean the client verifies the broker's identity.** In particular, the simple zero-argument `ConnectionFactory.useSslProtocol()` example in RabbitMQ Java Client documentation creates a TLS connection **without verifying the server certificate**. Never copy that into production.

### 1.1. PKI Components

- **Server certificate**: public certificate presented by RabbitMQ identifying the endpoint.
- **Server private key**: corresponding secret key; never commit to Git or share alongside public CA/trust stores.
- **CA certificate**: certificate of a CA trusted by the client; may be an internal CA or appropriate public CA.
- **Certificate chain**: intermediate CAs linking the server certificate to a trusted root CA; the server should present the proper chain.
- **Trust store**: client-side store holding accepted CAs/certificates used to verify the **server**.
- **Key store**: typically holds the **client's** certificate and private key, used when RabbitMQ requires mTLS.

Modern server certificates require a **Subject Alternative Name (SAN)** matching the address the client connects to. For DNS, SAN entries typically look like `DNS:rmq.prod.example.internal`. If clients connect by IP, a matching **IP SAN** is required. **Common Name (CN)** should not be relied upon in place of SAN in new certificate designs.

### 1.2. SNI and Hostname Verification Are Not the Same

**SNI** (Server Name Indication) is the DNS name sent by the client during the TLS handshake so the server or load balancer selects the right certificate when hosting multiple domains. **Hostname verification** is the *client-side check* confirming the server certificate is valid for the expected hostname. Sending the right SNI **does not** guarantee the client has hostname verification enabled.

## 2. Configuring the TLS Listener on RabbitMQ

### 2.1. Server-Authenticated TLS: Client Verifies Broker

In the common pattern, RabbitMQ presents a server certificate, the Java/Spring client verifies the CA chain and hostname, and then the app logs into AMQP over TLS with username/password. The client **does not send its own certificate**.

Example `rabbitmq.conf`:

```ini
# Allow AMQP over TLS on port 5671.
# Disable plaintext only after clients have migrated to TLS.
listeners.tcp = none
listeners.ssl.default = 5671

# Illustrative file paths
ssl_options.cacertfile = /etc/rabbitmq/tls/ca-chain.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server-fullchain.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem

# Broker does not require a TLS certificate from the client;
# Java/Spring clients must still verify the server certificate.
ssl_options.verify = verify_none
ssl_options.fail_if_no_peer_cert = false
```

Explanation:

- `listeners.ssl.default = 5671` opens the TLS listener. `listeners.tcp = none` disables plaintext AMQP.
- `ssl_options.certfile` and `ssl_options.keyfile` hold the matching server certificate and private key. The certificate sent to clients should include required intermediate certificates when using an intermediate CA.
- `ssl_options.cacertfile` is the CA bundle RabbitMQ uses for peer verification; it **does not configure the Java client's trust store**.
- `ssl_options.verify = verify_none` specifies that **RabbitMQ does not verify client certificates**. It has no effect on whether Java clients verify RabbitMQ's certificate.
- AMQP passwords are still authenticated and vhost permissions must still be configured.

To run TLS-only, roll out updated clients and verify operation on 5671 **before** disabling 5672. When updating a cluster, verify each node; editing a config file on one node does not sync automatically to other nodes.

### 2.2. Mutual TLS (mTLS): Both Sides Verify Certificates

To require RabbitMQ to accept only clients presenting a valid certificate:

```ini
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/client-ca-chain.pem
ssl_options.certfile   = /etc/rabbitmq/tls/server-fullchain.pem
ssl_options.keyfile    = /etc/rabbitmq/tls/server-key.pem

ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

Here, RabbitMQ demands a client certificate and validates its chain against its trusted CAs. For true mTLS, **the client must also verify the server certificate and hostname**.

Distinguish clearly:

1. `ssl_options.verify = verify_peer` on the **broker** governs how the broker verifies **client certificates**; it does **not** enable `enableHostnameVerification()` in Java.
2. Presenting a valid client certificate **does not automatically log in an AMQP user**. To use X.509 certificates as AMQP identities, enable the `rabbitmq_auth_mechanism_ssl` plugin, configure `EXTERNAL`, and provision user/vhost permissions. Systems can also combine mTLS with username/password per policy.
3. If applications use only username/password, do not set `fail_if_no_peer_cert = true` before issuing client certificates: handshakes will fail.

### 2.3. Configuring TLS Versions

Prefer **TLS 1.3** and **TLS 1.2** according to what your RabbitMQ, Erlang/OTP, OpenSSL, and Java runtimes support. For example, both versions can be permitted:

```ini
# Use only when Erlang/OTP, OpenSSL, and clients all support them
ssl_options.versions.1 = tlsv1.3
ssl_options.versions.2 = tlsv1.2
```

Do not lock the server to TLS 1.3 only if any client/JDK does not support it. When restricting cipher suites, cross-check ciphers actually supported on both server and client; setting a mismatched list can cause every TLS handshake to fail.

## 3. Verifying Certificates Match the Connection Target

Suppose an application connects to:

```text
Host: rmq.prod.example.internal
Port: 5671
Virtual host: orders-prod
```

The server certificate needs a matching SAN, for example:

```text
X509v3 Subject Alternative Name:
  DNS:rmq.prod.example.internal
```

If applications connect individually to `rmq-a.prod.example.internal` and `rmq-b.prod.example.internal`, each node's certificate must be valid for **the node name the client uses**. If applications connect via a shared load-balancer name, the certificate on the actual TLS endpoint must be valid for **that shared name**.

Before deploying, verify:

| Property | Requirement |
| --- | --- |
| **SAN** | DNS SAN or IP SAN matches the exact name/address the client connects to |
| **Validity** | `Not Before` / `Not After` valid; system clocks synchronized |
| **Chain** | Server presents complete intermediates; client trusts appropriate CA |
| **Purpose** | Server certificate includes `TLS Web Server Authentication` if EKU is present |
| **Private key** | Matches cert, protected, and readable by the RabbitMQ OS user |
| **CA rollover** | Clients have a plan to trust the new CA before the old CA expires |

Inspect a certificate file on disk:

```bash
openssl x509 \
  -in /etc/rabbitmq/tls/server-fullchain.pem \
  -noout -subject -issuer -dates -ext subjectAltName
```

This command inspects only the **local file**. To know which certificate the endpoint **actually serves**, test a network TLS connection as shown in Section 6.

## 4. RabbitMQ Java Client: Enabling Both Chain Validation and Hostname Verification

### 4.1. Create a Trust Store from a Verified CA

Suppose the app uses an internal CA issued by PKI; verify its fingerprint over a trusted channel before importing. On a host with a JDK:

```bash
keytool -importcert \
  -alias rabbitmq-internal-ca \
  -file /opt/certs/rabbitmq-ca.pem \
  -keystore /opt/certs/rabbitmq-truststore.p12 \
  -storetype PKCS12
```

`rabbitmq-truststore.p12` holds the CA the app trusts to verify the broker. It is **separate** from a client key store containing private keys for mTLS.

### 4.2. Java Client Example with Server Verification

The example below uses `TrustManagerFactory` and `SSLContext`—never a "trust all" verifier:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

public class RabbitMqTlsExample {
    public static void main(String[] args) throws Exception {
        String storeFile = "/opt/certs/rabbitmq-truststore.p12";
        char[] password = System.getenv("RABBITMQ_TRUSTSTORE_PASSWORD")
            .toCharArray();

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(storeFile))) {
            trustStore.load(in, password);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trustStore);

        SSLContext tlsContext = SSLContext.getInstance("TLS");
        // No client certificate; trust manager verifies the server.
        tlsContext.init(null, tmf.getTrustManagers(), new SecureRandom());

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rmq.prod.example.internal");
        factory.setPort(5671);
        factory.setVirtualHost("orders-prod");
        factory.setUsername("orders_app");
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        factory.useSslProtocol(tlsContext); // Encryption + CA chain check
        factory.enableHostnameVerification(); // SAN/hostname check

        try (Connection connection = factory.newConnection()) {
            System.out.println("Verified TLS connection established");
            // Only now open Channels to publish/consume messages.
        }
    }
}
```

Step-by-step mechanics:

1. `trustStore.load` loads trusted CAs and `tmf.init` builds the certificate chain verifier; Java checks certificate validity constraints.
2. `factory.useSslProtocol(tlsContext)` enables TLS using that trust manager.
3. **`factory.enableHostnameVerification()` enforces matching the `setHost` hostname against the server certificate's SAN**.
4. `newConnection()` succeeds only if both the TLS handshake and AMQP authentication succeed.

**Never use** no-argument `factory.useSslProtocol()` in production without configuring server verification; RabbitMQ docs warn that this simple form **does not verify the server certificate**. Likewise, never write a custom `TrustManager` that accepts all certificates or swallow `SSLHandshakeException`.

This example verifies only the server. If the broker requires mTLS, the client also needs a `KeyStore` with the client certificate/private key and a `KeyManagerFactory`; initialize `SSLContext` with both `keyManagerFactory.getKeyManagers()` and `trustManagerFactory.getTrustManagers()`, and **still** call `enableHostnameVerification()`.

## 5. Spring Boot / Spring AMQP: Secure TLS Configuration

Spring Boot provides properties to configure RabbitMQ TLS. Example `application.yml` for an order-processing app using username/password over TLS:

```yaml
spring:
  rabbitmq:
    host: rmq.prod.example.internal
    port: 5671
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      trust-store: file:/etc/app/certs/rabbitmq-truststore.p12
      trust-store-type: PKCS12
      trust-store-password: ${RABBITMQ_TRUSTSTORE_PASSWORD}
      validate-server-certificate: true
      verify-hostname: true
```

**Two most critical verification properties:**

- `validate-server-certificate: true` ensures the server certificate is validated against the trust store.
- `verify-hostname: true` requires matching the server's identity to the hostname the client connects to.

These property names are documented in Spring Boot 3.x/4.x; verify against your exact version. Newer Spring Boot releases also support SSL bundles, allowing trust material to be managed via bundles.

If mTLS is needed, **add** the client key store (keeping the verification properties above):

```yaml
spring:
  rabbitmq:
    ssl:
      key-store: file:/etc/app/certs/rabbitmq-client.p12
      key-store-type: PKCS12
      key-store-password: ${RABBITMQ_CLIENT_KEYSTORE_PASSWORD}
```

This snippet is an addition, **not** a complete file replacing the earlier config. If using SASL EXTERNAL, configure the matching auth mechanism on broker and client, along with vhost permissions for the user.

### 5.1. Common Spring Misconfigurations

- Enabling `ssl.enabled` while forgetting the trust store for an internal CA → `PKIX path building failed`.
- Switching `spring.rabbitmq.host` to an IP to "bypass DNS" → hostname verification fails when the certificate has only a DNS SAN.
- Setting `verify-hostname: false` as a workaround → removes protection against server impersonation; fix the SAN/DNS or PKI instead.
- Using `amqp://` on port 5672 while the broker only enables TLS → connection refused.
- Confusing RabbitMQ `ACCESS_REFUSED` with handshake errors; successful TLS does not grant vhost permissions.

Publisher confirms, consumer acknowledgements, retries, dead-lettering, and quorum queues all operate at the AMQP layer **after** the TLS handshake and authentication. TLS failures happen before the application ever sends to an exchange or reads from a queue.

## 6. Hands-On End-to-End TLS Verification

### 6.1. Confirm RabbitMQ Has a TLS Listener

On the RabbitMQ admin host:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics environment
```

The `listeners` output must show the TLS listener on port 5671. For TLS-only deployments, verify AMQP TCP port 5672 is disabled. Also verify effective cert/key paths and file read permissions.

### 6.2. Verify CA Chain and Hostname with OpenSSL

From a host with network reachability to the broker:

```bash
openssl s_client \
  -connect rmq.prod.example.internal:5671 \
  -servername rmq.prod.example.internal \
  -CAfile /opt/certs/rabbitmq-ca.pem \
  -verify_return_error \
  -verify_hostname rmq.prod.example.internal
```

Flags:

- `-connect`: TCP endpoint.
- `-servername`: sends SNI so the server/LB selects the certificate.
- `-CAfile`: CA trusted by the client.
- `-verify_return_error`: fail on certificate verification errors instead of ignoring them.
- **`-verify_hostname`: verifies the certificate was issued for the expected hostname**.

Passing output typically includes:

```text
Verify return code: 0 (ok)
```

That line confirms only that the certificate/hostname passed OpenSSL validation under the given CA; it does **not** verify AMQP username/password or vhost permissions.

### 6.3. Negative Tests: Cases That Must Be Rejected

Test a mismatched SAN hostname against the same endpoint:

```bash
openssl s_client \
  -connect rmq.prod.example.internal:5671 \
  -servername rmq.prod.example.internal \
  -CAfile /opt/certs/rabbitmq-ca.pem \
  -verify_return_error \
  -verify_hostname wrong.prod.example.internal
```

The expected result is a hostname mismatch error. A complete test suite should cover:

| Condition | Expected Result |
| --- | --- |
| Valid CA and hostname, valid AMQP user | Connection succeeds |
| Untrusted CA or broken chain | **TLS handshake fails** |
| Valid certificate yet wrong SAN hostname | **TLS handshake fails** |
| Expired or not-yet-valid certificate | **TLS handshake fails** |
| Valid TLS yet wrong AMQP password | TLS succeeds, **AMQP authentication fails** |
| Valid TLS + login yet missing vhost/queue permissions | Connection may open, **AMQP operation denied** |

**A single successful connection does not prove security.** Negative tests confirm the application actually *rejects* servers with invalid certificates or mismatched hostnames.

## 7. Diagnosing Connection Errors

| Symptom | Hypothesis | How to Verify |
| --- | --- | --- |
| `Connection refused` on port 5671 | No listener, or network/firewall block | `rabbitmq-diagnostics listeners`, firewall, Service, and DNS |
| `PKIX path building failed` / `unable to find valid certification path` | Trust store missing CA or incomplete intermediate chain | Inspect chain with OpenSSL; check trust store |
| `No subject alternative names matching` / `No name matching ... found` | SAN does not match client's DNS/IP | Check SAN and actual client/LB hostname; reissue cert with right name |
| `certificate expired` / `not yet valid` | Expired/premature cert or clock skew | Check `Not Before/Not After` and NTP |
| `bad_certificate` or `certificate_required` | Broker requires mTLS yet client cert missing/wrong | Check client keystore, broker CA, and EKU `clientAuth` |
| `handshake_failure` / `protocol_version` | Incompatible TLS versions or ciphers | Compare versions across RabbitMQ, Erlang/OTP/OpenSSL, and JDK |
| TLS succeeds yet `ACCESS_REFUSED` | Wrong user/password or missing permissions | Check RabbitMQ authentication and vhost permissions |
| Fails over IP, works over DNS | Certificate has DNS SAN but no IP SAN | Use DNS properly or issue valid IP SAN if required |
| After rotation, some clients still fail | LB/node still serving old cert, or client trust store holds old CA | Check each TLS endpoint and plan CA rollover |

Investigate from the outside in:

```mermaid
flowchart TD
    A["Cannot connect to RabbitMQ"] --> B{"Is TCP 5671 reachable?"}
    B -- "No" --> C["Check listener / network / firewall"]
    B -- "Yes" --> D{"Is CA / certificate chain valid?"}
    D -- "No" --> E["Fix CA, chain, validity, or trust store"]
    D -- "Yes" --> F{"Does hostname match SAN?"}
    F -- "No" --> G["Fix DNS, SAN, or certificate"]
    F -- "Yes" --> H{"Did AMQP login succeed?"}
    H -- "No" --> I["Check user/password or SASL EXTERNAL"]
    H -- "Yes" --> J{"Permitted on vhost/queue?"}
    J -- "No" --> K["Grant strictly required permissions"]
    J -- "Yes" --> L["Analyze publish/consume, confirms/acks"]
```

Never fix trust or hostname errors by disabling `validate-server-certificate` or `verify-hostname`. Doing so hides broken PKI/DNS and strips protection against server impersonation.

## 8. TLS Across Clusters, Load Balancers, and Kubernetes

### 8.1. TLS Passthrough vs. TLS Termination

| Architecture | Certificate Seen by Client | Requirement |
| --- | --- | --- |
| Client → broker node directly | Broker node's certificate | SAN contains exact DNS/IP client connects to |
| Client → LB **TLS passthrough** → broker | Broker certificate behind LB | Every backend broker must hold a cert valid for the LB's shared DNS if clients use that shared name |
| Client → LB **TLS termination** → broker | LB certificate | LB's SAN matches client DNS; LB → broker hop needs separate protection |
| Client → LB **termination + re-encryption** → broker | Client verifies LB cert; LB verifies broker cert | Verify CA and hostname on **both hops** |

A load balancer can give applications the impression they "use TLS" while the LB → broker hop remains plaintext unless re-encryption is configured. To protect the entire path, identify and verify every TLS termination point.

### 8.2. Kubernetes and Multiple Nodes

- If apps use Service DNS `rabbitmq.messaging.svc.cluster.local`, the presented certificate must include a valid SAN for that name.
- With multiple nodes, each node or real TLS endpoint needs an appropriate certificate; never assume node A's certificate is valid for node B's DNS.
- Mount private keys from managed Secrets with restricted permissions; never bake keys into images or Git.
- Enabling TLS for AMQP clients **does not automatically enable TLS between RabbitMQ nodes** or HTTPS on the Management UI; those paths have separate configs.

### 8.3. Monitoring and Rotating Certificates

1. Monitor expiration of the **certificate actually served by the TLS endpoint**, not only files on disk.
2. Schedule issuance of new certificates ahead of expiration; verify SAN, CA chain, EKU, and private key.
3. When changing CAs, let clients trust both old and new CAs during a transition window before removing the old CA.
4. Reload/restart listeners or nodes as supported by your RabbitMQ version and deployment method, using rolling restarts in clusters.
5. Test **fresh connections** after rotation, monitoring TLS handshake errors, reconnect rates, publisher confirms, and consumer acknowledgements.

## 9. Hands-On Scenario and Self-Check

**Scenario:** An order system uses a Spring Boot publisher and a Java consumer. The broker is reached at `rmq.prod.example.internal:5671` on vhost `orders-prod`. RabbitMQ's certificate is issued by an internal CA with SAN `DNS:rmq.prod.example.internal`.

**Step 1 — Broker:** configure TLS listener 5671 with valid cert/key, migrate clients, then disable port 5672.

**Step 2 — Spring Boot Publisher:** configure CA trust store, `validate-server-certificate: true`, `verify-hostname: true`, exact DNS, and an environment secret for the AMQP password.

**Step 3 — Java Consumer:** create `SSLContext` with `TrustManagerFactory` from the CA; call `factory.useSslProtocol(sslContext)` and `factory.enableHostnameVerification()`.

**Step 4 — Negative checks:** when the CA is untrusted or the SAN mismatches, the client must reject the handshake; proceed to AMQP only after verification passes.

**Step 5 — Business checks:** publisher sends messages and receives confirms; consumer receives and acknowledges; routing/queue/DLX/quorum-queue issues belong to AMQP and are diagnosed after TLS works.

### Self-Check Questions

1. **Why is trusting the CA alone insufficient?** Because another server can hold a valid certificate from the same CA; you must verify the hostname in the SAN.
2. **Does `ssl_options.verify = verify_peer` on RabbitMQ enable hostname verification in Java?** No; it governs client certificate verification on the broker.
3. **Must a client logging into AMQP with username/password over TLS always have a client certificate?** No, if the broker uses server-authenticated TLS only.
4. **How does a trust store differ from a key store?** A trust store verifies peers; a key store holds the certificate/private key a client presents during mTLS.
5. **Does OpenSSL `-servername` replace `-verify_hostname`?** No; SNI only helps select the certificate.
6. **Does a successful AMQP login prove the server hostname was verified?** No; TLS verification must be enabled independently.
7. **Why can a client fail over IP when the certificate is valid for DNS?** Because the certificate has a DNS SAN without a matching IP SAN.

## References

- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS listeners, peer verification, Java Client, and hostname verification.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): steps for inspecting chains, formats, and handshake failures.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): configuring AMQP/TLS listeners and disabling plaintext ports.
- [RabbitMQ — Client Certificate Authentication](https://www.rabbitmq.com/docs/ssl#using-the-trust-store-for-client-x509-certificate-authentication): SASL EXTERNAL and x.509 identities.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.ssl.*`, certificate validation, and hostname verification.
- [Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): trust managers, key managers, `SSLContext`.

**Key Takeaway:** Using `amqps://` is only the first step. The client must **trust the right CA**, **verify SAN/hostname**, and only then **authenticate to AMQP** and enforce vhost/queue permissions. With mTLS, RabbitMQ also verifies the client's certificate; these mechanisms complement one another.
