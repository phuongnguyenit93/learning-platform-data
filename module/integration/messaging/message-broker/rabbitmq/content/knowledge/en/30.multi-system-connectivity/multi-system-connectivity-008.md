# Protecting Credentials and Cross-System TLS Connections in RabbitMQ

## 1. Context and Objectives

The **Multi-System Connectivity** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module extends asynchronous messaging from a single RabbitMQ broker/cluster into communication flows across **multiple services, vhosts, clusters, data centers, or external partners**. Exchanges, queues, bindings, routing, Java Client, and Spring AMQP remain central; publisher confirms, consumer acknowledgements, retries, dead-letter queues, and quorum queues remain essential to preserve messages across disconnects.

When crossing network boundaries, an application may traverse:

- Internal networks of two organizations or two cloud regions;
- Load balancers, reverse proxies, service meshes, ingress controllers, and firewalls;
- Multiple certificates issued by different Certificate Authorities (CAs);
- Different authentication systems: RabbitMQ user/password, LDAP, OAuth 2.0, or mTLS;
- A RabbitMQ **Federation**, **Shovel**, or Java/Spring application bridge;
- Secret stores, CI/CD pipelines, Kubernetes Secrets, config files, runtime parameters, and definition backups.

An `amqp://user:password@broker.internal` URL gets a lab connected fast, yet if printed in logs, committed to Git, or sent over unencrypted networks, it can expose read or publish access to business messages. Switching the URL to `amqps://` is only **step one**: you must verify **CA, hostname/SAN, identity, vhost/resource permissions**, certificate expiration, and secret rotation without dropping live flows.

### 1.1. What You Will Be Able to Do

1. Identify trust boundaries and threat models when passing RabbitMQ messages across networks/systems.
2. Distinguish **TLS encryption, server certificate verification, hostname verification, mutual TLS, authentication, and authorization**.
3. Configure a RabbitMQ AMQPS listener and test TLS using `openssl s_client` and `rabbitmq-diagnostics listeners`.
4. Connect Java Client/Spring Boot over TLS with a **truststore**, optional **client keystore**, and hostname verification.
5. Secure outbound connections of **Shovel** and **Federation** using `amqps`, CA, cert/key, and SNI.
6. Spot where URIs, passwords, tokens, private keys, and password hashes can leak in runtime parameters, definition exports, shell history, or logs.
7. Design independent source/destination identities, least-privilege permissions, and secret/rotation management.
8. Understand TLS's boundaries regarding message payloads, publisher confirms, retries, idempotency, dead-lettering, and availability.
9. Build positive/negative test plans for certificate errors, hostname mismatches, expired tokens, wrong vhosts, revocation, and MITM.
10. Write a certificate rotation runbook that avoids message loss or retry storms.

> **Assumption:** Exercises mainly use RabbitMQ AMQP 0-9-1 on the standard TLS port `5671`; other protocols such as Streams, MQTT, STOMP, AMQP 1.0, and Management HTTPS have their own TLS settings. Verify parameters and CLI flags against your actual RabbitMQ release and Spring Boot version.

## 2. Multi-Trust-Domain Architecture Diagram

A retail platform spans three systems:

- **Orders** in DC-A, using RabbitMQ Cluster A;
- **Fulfillment** in DC-B, using RabbitMQ Cluster B;
- **Finance** at cloud/partner C, accepting only authenticated events.

```mermaid
flowchart LR
    subgraph A["DC-A — Order domain"]
      API["Order API / Java-Spring Publisher"]
      BKA["RabbitMQ Cluster A"]
      API -->|"AMQPS 5671"| BKA
    end
    subgraph L["Bridge — outbound client identity"]
      SH["Shovel or Federation link"]
    end
    subgraph B["DC-B — Fulfillment"]
      BKB["RabbitMQ Cluster B"]
      WK["Fulfillment Workers"]
      BKB -->|"AMQPS"| WK
    end
    subgraph C["Partner C"]
      ERP["ERP / HTTPS API"]
    end
    BKA -->|"source AMQPS + authz"| SH
    SH -->|"dest AMQPS + authz"| BKB
    WK -->|"HTTPS / OAuth2 / mTLS"| ERP
```

The diagram contains **multiple independent TLS connections**. For example, Shovel acts as a client toward **both RabbitMQ A and RabbitMQ B**; it must verify both servers' certificates, and each broker must verify Shovel's identity and vhost permissions.

### 2.1. Questions to Answer for Every Arrow

| Question | Example Evidence Required |
| --- | --- |
| Who initiates the TCP connection? | Bridge in A connects to RabbitMQ A and RabbitMQ B |
| Which protocol/port is used? | AMQPS 5671; do not confuse with HTTPS 15671 |
| Where does TLS terminate? | On broker or TLS-terminating proxy—are there any plaintext hops? |
| How does the client trust the server cert? | Truststore holds right CA, valid chain |
| Which hostname does the client verify? | SAN on cert matches hostname used in URI |
| Does the server require a client cert? | mTLS or only username/password inside TLS |
| Which RabbitMQ user is authenticated? | `bridge_source` separate from `bridge_destination` |
| What are vhost/resource permissions? | Source reads queue, destination writes exchange/queue |
| Where do secrets live? | Secret manager, read-only mounted files; never in CLI/logs |
| What happens on disconnect/cert rotation? | Bounded reconnect, retry, confirms, idempotency |

**Never check only whether a port is open.** A successful TCP connect does not prove TLS handshakes, SASL authentication, vhost access, or routing/consumer processing succeeded.

## 3. Threat Model: What Can Be Attacked?

### 3.1. Primary Risks

| Threat | Example | Corresponding Defense |
| --- | --- | --- |
| Eavesdropping | Sniffing usernames/passwords or AMQP payloads between DCs | End-to-end TLS or hop-verified TLS segmentation |
| Man-in-the-middle | Connecting to a rogue server presenting another cert | Verify CA **and** hostname/SAN |
| Credential exposure in config | URI with `user:password` exported in definitions JSON | Secret storage, export scrubbing, restricted access |
| Credential exposure in logs | Exception printing raw `amqps://user:pass@host` | Redaction; log endpoint stripped of userinfo |
| Publisher spoofing | Compromised bridge account with `write=.*` | Dedicated identity, least privilege, rotation |
| Unauthorized source read | Bridge destination credential used to consume source queue | Separate accounts, vhost/resource/topic permissions |
| Certificate/key compromise | Client private key copied from container | File ownership/RBAC, secrets at rest, rotation/revocation |
| Replay/duplicate delivery | Network cuts after destination commit before source ack | `on-confirm`, `eventId`, idempotent consumer |
| Misrouted destination | Federation/Shovel misconfigured with wrong vhost/routing | Topology checks, mandatory returns, canary messages |
| Denial of service | Large backlog, reconnect storms, TLS handshake floods | Firewalls, limits, backoff/jitter, capacity alerts |
| Lateral movement | Service account with `configure/read/write=.*` across vhosts | Scope per identity, least privilege, audit |
| Supply-chain/script leak | CI printing CLI flags or leaking env secrets into artifacts | Masking, secret scanning, no hardcoded URLs |

### 3.2. How Far Does TLS Protect?

TLS can provide:

- **Confidentiality:** traffic on the TLS link cannot be read directly by network sniffers;
- **Integrity:** detects tampering with data in transit;
- **Server authentication:** clients verify the server certificate, chain, and hostname;
- **Client certificate authentication (with mTLS):** broker/proxy verifies the client's certificate.

TLS **does not automatically**:

- Authorize who may publish to or consume from which queue;
- Encrypt messages at rest on disk, in logs, in DLQs, or in backups;
- Guarantee publisher confirms or consumer acks;
- Prevent duplicates/replays after disconnects;
- Validate business correctness of JSON payloads;
- Authenticate end-user identities stuffed into headers by another app;
- Keep data protected end-to-end if an intermediate proxy terminates TLS and forwards plaintext.

### 3.3. TLS Does Not Mean a RabbitMQ User Is Authenticated

Example **server-authenticated TLS + username/password**:

```text
Client -- TCP+TLS --> RabbitMQ
         |
         +-- Verifies RabbitMQ server's CA and SAN.
         +-- After handshake, sends AMQP SASL PLAIN inside encrypted channel.
         +-- Broker checks user/password and vhost permissions.
```

With **mTLS + SASL EXTERNAL**:

```text
Client -- TCP+TLS --> RabbitMQ
         |
         +-- Client verifies server CA + SAN.
         +-- Server requests and verifies client certificate.
         +-- SASL EXTERNAL maps client certificate to a RabbitMQ identity.
         +-- Broker still enforces vhost and resource/topic permissions.
```

You can require mTLS at the **transport** layer while still authenticating via username/password or OAuth2 at the application layer. Only when `rabbitmq_auth_mechanism_ssl` and `EXTERNAL` are properly configured does the certificate serve as the RabbitMQ login identity.

## 4. Distinguishing Protocols and Secure Ports

| Protocol | Common Scheme/Port | Notes |
| --- | --- | --- |
| AMQP 0-9-1 plaintext | `amqp://...:5672` | Unsuitable for exposing credentials/payloads over WAN |
| AMQP 0-9-1 over TLS | `amqps://...:5671` | TLS handshake runs **immediately after TCP connect**, no STARTTLS |
| AMQP 1.0 over TLS | `amqps` or AMQP 1.0 client TLS config | Features/config paths differ from AMQP 0-9-1 |
| RabbitMQ Streams | TLS listener typically `5551` | Distinct Java stream client/protocol and replica discovery |
| MQTT over TLS | Usually `8883` | Requires MQTT plugin and TLS config |
| STOMP over TLS | Port per STOMP plugin config | Do not connect STOMP ports with an AMQP client |
| Management API HTTPS | HTTPS, usually port `15671` | Distinct from AMQPS; has its own admin RBAC |
| Federation/Shovel | Outbound AMQP connections `amqps` | Both source and destination need proper TLS/auth |
| Erlang inter-node distribution | Configured clustering port | Separate TLS mechanism; **not auto-enabled** by AMQPS |

Ports are customizable; firewalls and clients must target the **actual** endpoints. Enabling an AMQPS listener on the broker **does not automatically secure** Management HTTP, Erlang distribution, Streams, or Shovel/Federation if those links still use other protocols.

## 5. PKI: CA, Leaf Certificate, SAN, Truststore, and Private Key

### 5.1. Distinct Roles

| Component | Role | Can It Be Public? |
| --- | --- | --- |
| Root/intermediate **CA certificate** | Trust anchor to validate chains | Public certificate can be distributed; integrity must be protected |
| Server certificate | Broker proves server identity, SAN/hostname | Public certificate |
| Server private key | Proves ownership of server certificate | **Secret**, readable only by relevant broker/proxy |
| Client certificate | Shovel/Federation/Java client proves identity under mTLS | Public certificate |
| Client private key | Proves ownership of client identity | **Secret**, strict file permissions |
| Truststore | List of CAs/anchors trusted by client | Contains no private keys when purely a truststore |
| Keystore | Can hold certificate chain + private key | **Secret**, protected by password/OS permissions |
| Certificate Revocation List/OCSP | Certificate revocation status per PKI | Needs clear revocation handling for high-risk setups |

In Java, `JKS`/`PKCS12` are common store formats; Erlang/RabbitMQ typically uses PEM files for `certfile`, `keyfile`, and `cacertfile`. Never place a **client private key** inside a truststore and distribute it to unrelated systems.

### 5.2. Chain Validation and Hostname Validation Are Two Checks

A certificate can:

- Be signed by a valid CA (**valid chain**), yet carry SAN `broker-staging.local`;
- While the client connects to `broker-prod.internal`;
- Checking only the CA allows the client to accept a server with the **wrong identity**.

Hence you need **both**:

1. Verify the chain to a trusted CA, validity dates, and proper usages;
2. Match the DNS name/IP the client connects to against the certificate's **SAN**. Behind a proxy/load balancer, the cert must match the name **the client actually connects to**.

Never add an uncontrolled CA or disable hostname verification to "fix" an environment-mismatched certificate. Reissue the certificate with the right SAN or fix the DNS endpoint.

### 5.3. Server Name Indication (SNI)

SNI sends the target hostname during the TLS handshake so a server/proxy can pick the right certificate. For Shovel/Federation (Erlang client), the URI supports `server_name_indication`.

**Schematic** example (containing no credentials):

```text
amqps://broker-b.example.internal:5671/shop
    ?cacertfile=/etc/rabbitmq/ca/partner-ca.pem
    &certfile=/etc/rabbitmq/certs/bridge-client.pem
    &keyfile=/etc/rabbitmq/certs/bridge-client.key
    &verify=verify_peer
    &server_name_indication=broker-b.example.internal
```

**Line breaks here are for readability only—do not copy newlines literally into a URI.** In real config, query parameters belong on a single URI string, properly URI-encoded per tool rules.

`verify=verify_peer` validates the certificate chain; `server_name_indication` enables server hostname validation in the Erlang client per RabbitMQ documentation. Never use `verify=verify_none` in production.

### 5.4. Client Certificate and Key May Be Needed Even for Server Verification

A detail for **Erlang 26+**: RabbitMQ notes that Shovel/Federation outbound TLS clients enable **peer verification by default**. Configuring TLS Shovel/Federation without a client certificate/key pair can fail depending on plugin guidance; provision an appropriate `certfile` and `keyfile` even if you only think of the bridge as a client.

Why? Destination brokers may require client certificates, and Erlang TLS peer verification semantics differ from some Java Client defaults. **Never work around it with `verify=verify_none`**; confirm broker requirements, client TLS options, and your Erlang/OTP version.

## 6. Enabling AMQPS on the RabbitMQ Server

### 6.1. Basic Server TLS Configuration

Example `rabbitmq.conf` for a broker enforcing AMQPS by policy (illustrative; paths/certs assumed safely provisioned):

```ini
# AMQP TLS listener, default port 5671.
listeners.ssl.default = 5671

# Server chain and private key must belong to the same identity.
ssl_options.cacertfile = /etc/rabbitmq/pki/ca.pem
ssl_options.certfile = /etc/rabbitmq/pki/server-chain.pem
ssl_options.keyfile = /etc/rabbitmq/pki/server.key

# Verify client certificate if presented.
ssl_options.verify = verify_peer

# FALSE: client cert not mandatory; can still auth via user/password.
ssl_options.fail_if_no_peer_cert = false
```

Real deployments also need explicit policies enabling/disabling plaintext listeners. `listeners.ssl.default` opens a TLS listener **but does not guarantee** plaintext port 5672 is closed if the deployment still enables it. Inspect active listeners rather than guessing from one snippet.

To require client certificates:

```ini
# This change enforces mTLS: clients without certs are rejected.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

**Setting `fail_if_no_peer_cert=true` does not automatically enable SASL EXTERNAL.** It requires a client certificate at the TLS layer; AMQP authentication can still use username/password unless EXTERNAL is configured.

### 6.2. Mapping Certificates to Users with EXTERNAL

When intentionally using certificates as RabbitMQ login identities, enable `rabbitmq_auth_mechanism_ssl`, the `EXTERNAL` mechanism, and name mapping:

```ini
# Takes effect only when rabbitmq_auth_mechanism_ssl plugin is enabled.
auth_mechanisms.1 = EXTERNAL

# Example: map client certificate Common Name to RabbitMQ username.
ssl_cert_login_from = common_name
```

Ensure users/backends recognize the mapped name and hold vhost permissions. Allowing only `EXTERNAL` **disables PLAIN**, so do not roll it out abruptly while producers/consumers still authenticate with username/password.

If client certificates serve only as an mTLS perimeter on a proxy while the broker uses OAuth2 or username/password, do **not** enable `EXTERNAL` blindly without designing identity mapping.

### 6.3. Distinguishing Internal Cluster Traffic

```text
Application -> Broker A: AMQPS 5671.
Broker A -> Broker B (same RabbitMQ cluster): Erlang distribution.
Bridge -> remote RabbitMQ cluster: AMQPS 5671.

Enabling TLS for Application -> A does NOT automatically enable TLS for Erlang distribution.
```

You can enable TLS for Erlang distribution, which uses separate settings from `listeners.ssl.*`. Never use Federation/Shovel instead of clustering across a WAN merely to encrypt connections; cluster federation and internode clustering are distinct mechanisms.

### 6.4. Is Proxy TLS Termination End-to-End?

```text
Client --TLS--> Load Balancer --plain TCP--> RabbitMQ
            [TLS terminates at LB]
```

This encrypts **client → LB**, while **LB → broker** is plaintext. That is acceptable only if your trust boundaries, network isolation, and security policies permit it.

For hop-by-hop encryption:

```text
Client --TLS--> LB --TLS--> RabbitMQ
```

In TLS re-encryption, validate **server certificates on both hops**, SNI/SANs, and client identity propagation. Do not assume proxying automatically passes client certificates through to RabbitMQ for user identification: either use TLS passthrough or a trusted identity-propagation mechanism.

## 7. Verifying TLS with Observable Tools

### 7.1. Checking Listeners and Broker Configuration

```bash
# Read-only, run on a node with CLI authorization.
rabbitmq-diagnostics listeners

# Inspect server runtime, ports, and operational details.
rabbitmq-diagnostics status

# Another health check only confirms the RabbitMQ app is running.
rabbitmq-diagnostics check_running
```

Look for `amqp/ssl` or the TLS listener on the expected port, not just `amqp`/5672. With multiple nodes, verify **every endpoint behind the load balancer**, not just one node.

### 7.2. Checking Certificate Chain and Hostname

```bash
# Run from a network host matching the Shovel/Federation client toward the remote broker.
openssl s_client \
  -connect broker-b.example.internal:5671 \
  -servername broker-b.example.internal \
  -verify_hostname broker-b.example.internal \
  -CAfile /etc/bridge/partner-ca.pem \
  -verify_return_error \
  </dev/null
```

Check the chain, `Verification: OK`/`Verify return code: 0 (ok)`, and certificate SANs. Use bounded timeouts in automation. `s_client` may pause waiting for AMQP frames after the TLS handshake; do not confuse **TLS passing** with **AMQP login + publish passing**.

Inspect certificate dates/subject from a PEM file:

```bash
openssl x509 -in /etc/bridge/partner-server.pem \
  -noout -dates -subject -issuer -ext subjectAltName

# Avoid printing private keys; inspect public certificates only.
```

### 7.3. Distinguishing Errors

| Symptom | Error Layer | What to Check |
| --- | --- | --- |
| TCP connection refused | Network/listener | DNS, firewall, host, port |
| `wrong version number` or `unknown protocol` | TLS/client sent wrong protocol/port | `amqp` to 5671 or `amqps` to 5672 |
| `certificate verify failed` | Trust chain | CA, intermediate, expiry, truststore |
| `hostname mismatch` | Server identity | SAN vs. URI/SNI hostname |
| `bad certificate`, `unknown ca` on server | Client cert/mTLS | Client cert/key, EKU, client CA |
| TLS handshake passes, `PLAIN login refused` | AMQP authentication | Username/password, SASL/backend |
| Login passes, `access to vhost refused` | Authorization | User permission entry on vhost |
| `ACCESS_REFUSED` on publish/consume | Resource/topic authorization | `configure/write/read` or topic permissions |
| Publish confirms, yet nothing enters queue | Routing | Exchange/binding, mandatory returns |
| Shovel reports repeated reconnects | TLS, auth, missing queue, or WAN | Plugin status + sanitized logs, client cert, broker alarms |

## 8. Java Client: TLS Server Verification with a Truststore

### 8.1. Production-Safe Sample Configuration

In Java 17+ using `com.rabbitmq:amqp-client`:

```java
package example.multisystem;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

public final class VerifiedRabbitConnection {

    public static Connection connect() throws Exception {
        Path truststorePath = Path.of(
            System.getenv("RABBIT_TRUSTSTORE_PATH")
        );

        char[] truststorePassword =
            System.getenv("RABBIT_TRUSTSTORE_PASSWORD").toCharArray();

        KeyStore truststore = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(truststorePath)) {
            truststore.load(in, truststorePassword);
        }

        TrustManagerFactory trustManagerFactory =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        trustManagerFactory.init(truststore);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(
            null, // No client cert in this user/password example
            trustManagerFactory.getTrustManagers(),
            new SecureRandom()
        );

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("broker-b.example.internal");
        factory.setPort(5671);
        factory.setVirtualHost("/fulfillment");
        factory.setUsername(System.getenv("RABBIT_BRIDGE_USERNAME"));
        factory.setPassword(System.getenv("RABBIT_BRIDGE_PASSWORD"));

        factory.useSslProtocol(tls);
        factory.enableHostnameVerification();

        return factory.newConnection("fulfillment-bridge");
    }

    public static void main(String[] args) throws Exception {
        try (Connection connection = connect();
             Channel channel = connection.createChannel()) {
            // Passive check demonstrates connectivity and valid permissions.
            // Never auto-declare queues if runtime identity lacks configure.
            channel.queueDeclarePassive("fulfillment.events");
            System.out.println("TLS, AMQP authentication and queue check OK");
        }
    }
}
```

**Security significance:**

- Truststore restricts which CAs the client trusts.
- `enableHostnameVerification()` ensures the connected DNS name matches the server certificate.
- Username/password travel inside the **TLS session**, not plaintext TCP.
- Never use `useTlsWithNoVerification()` or a trust-all `TrustManager` in production.
- Never log `factory`/URIs containing credentials; never print `RABBIT_BRIDGE_PASSWORD` to stdout.
- `queueDeclarePassive` is a real AMQP operation subject to permissions/protocol semantics. To test only the TLS handshake without queue permissions, use `openssl`.

**Secrets management:** `System.getenv()` keeps the example simple; in real systems, prefer controlled secret injection/credential providers with access control, rotation, and crash-dump protections. Holding plaintext secrets in memory is a risk to minimize, even though no mechanism completely eliminates memory exposure when an app must use credentials.

### 8.2. Java mTLS and SASL EXTERNAL (Outline)

If the broker requires a client certificate, Java must load certificate + private key into a **KeyManager** from a keystore. You can keep username/password login over TLS or switch to `EXTERNAL` if the server supports it.

```java
// trustManagers and trustStore initialized as in the example above.
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (var in = java.nio.file.Files.newInputStream(
        java.nio.file.Path.of("/run/secrets/bridge-client.p12"))) {
    clientKeyStore.load(in, clientKeyStorePassword);
}

var kmf = javax.net.ssl.KeyManagerFactory.getInstance(
    javax.net.ssl.KeyManagerFactory.getDefaultAlgorithm()
);
kmf.init(clientKeyStore, clientKeyStorePassword);

SSLContext tlsContext = SSLContext.getInstance("TLS");
tlsContext.init(
    kmf.getKeyManagers(),
    trustManagerFactory.getTrustManagers(),
    new java.security.SecureRandom()
);

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("broker-b.example.internal");
factory.setPort(5671);
factory.useSslProtocol(tlsContext);
factory.enableHostnameVerification();

// Only when broker enables RabbitMQ SSL auth plugin and EXTERNAL:
// factory.setSaslConfig(... EXTERNAL per Java Client version).
// If broker still authenticates via user/password, keep SASL PLAIN over mTLS.
```

This snippet **extends section 8.1**, rather than compiling standalone. Under mandatory mTLS, key usage/EKU, CA, and identity mapping must all align. Never share the same client private key across unrelated services.

### 8.3. Connecting to Multiple Brokers Does Not Mean One Shared Truststore

If an app connects to **Cluster A** and **Cluster B** with different PKIs, use separate connection factories and independent truststores/credentials when policy dictates. Do not dump every vendor's CA into one global truststore for convenience when trust isolation is needed.

```text
ConnectionFactory A:
  A hostnames + A truststore + svc-a-pub + vhost /shop

ConnectionFactory B:
  B hostnames + B truststore + svc-b-cons + vhost /fulfillment

Never share passwords, client keys, or administrator permissions.
```

## 9. Spring Boot / Spring AMQP: TLS Configuration and Secret Injection

### 9.1. Truststore Example

```yaml
spring:
  rabbitmq:
    addresses: broker-a1.example.internal:5671,broker-a2.example.internal:5671
    virtual-host: /shop
    # Username/password injected via:
    # SPRING_RABBITMQ_USERNAME, SPRING_RABBITMQ_PASSWORD.
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbit-truststore.p12
      trust-store-type: PKCS12
      # trust-store-password supplied via:
      # SPRING_RABBITMQ_SSL_TRUST_STORE_PASSWORD
      validate-server-certificate: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These properties configure **RabbitMQ AMQP 0-9-1** (`spring.rabbitmq.*`). Newer Spring Boot releases also support **SSL bundles** (`spring.rabbitmq.ssl.bundle`) to separate TLS material and reuse trust/key stores. If using an AMQP 1.0 client, properties fall under `spring.amqp.rabbitmq.*`—do not confuse them with 0-9-1.

### 9.2. When the Broker Requires mTLS

Add `key-store`/`key-store-password`/`key-store-type` or an SSL bundle holding the **client keypair**. The broker must trust the client CA, and the app must trust the server CA. Choosing username/password vs. `EXTERNAL` is a **separate** decision: Spring config does not switch from PLAIN to EXTERNAL just because a keystore is configured.

```yaml
spring:
  rabbitmq:
    ssl:
      enabled: true
      trust-store: file:/run/secrets/rabbit-truststore.p12
      trust-store-type: PKCS12
      key-store: file:/run/secrets/bridge-client.p12
      key-store-type: PKCS12
      verify-hostname: true
      validate-server-certificate: true
      # Secret-backed:
      # SPRING_RABBITMQ_SSL_TRUST_STORE_PASSWORD
      # SPRING_RABBITMQ_SSL_KEY_STORE_PASSWORD
```

**Do not set:** `spring.rabbitmq.ssl.validate-server-certificate=false` or `spring.rabbitmq.ssl.verify-hostname=false` in production. Those turn TLS into an encrypted pipe without verifying peer identity.

### 9.3. Multiple Systems with Spring

For two RabbitMQ clusters, create **two distinct `ConnectionFactory`/`CachingConnectionFactory` instances**, each with its own:

- Endpoints and vhost;
- Credentials + role;
- Truststore/client keystore or SSL bundle;
- `RabbitTemplate`, listener container factory, and topology ownership;
- Publisher confirm/return callbacks and monitoring labels.

Never try to list two **independent clusters** inside one `spring.rabbitmq.addresses` property as if they were one cluster. `addresses` lists peer nodes of **one logical cluster** and will not bridge messages between A and B.

### 9.4. Broker Trust vs. Application Trust

A Spring Boot app publishing to Cluster A and consuming from Cluster B holds **two connections** to two brokers; the library does not magically build **Federation/Shovel**. When building an app bridge, the app owns source consume/ack, destination publish/confirm, schema conversion, retries, and idempotency. TLS protects both hops without proving the bridge logic is sound.

## 10. Federation: TLS Is an Outbound Configuration, Not Just Inbound

### 10.1. Who Initiates the Connection?

In RabbitMQ Federation, the **downstream cluster** declares an **upstream**, and the downstream link initiates connections to the upstream RabbitMQ. Both clusters remain independent in metadata, users, vhosts, and permissions.

```mermaid
sequenceDiagram
    participant A as Cluster A / upstream
    participant F as Federation link on B
    participant B as Cluster B / downstream
    F->>A: AMQPS: verify CA, SNI/SAN, authenticate
    A-->>F: Messages per Federation policy
    F->>B: Forward to downstream exchange/queue
    Note over A,B: Not a shared Raft/Khepri cluster
```

A Federation link requires all of:

- Upstream `amqps://` URI with right broker/vhost/port;
- CA trust bundle, plus client certificate/key if required by config or Erlang TLS;
- `verify=verify_peer` and `server_name_indication` matching valid server SANs;
- **Remote upstream** identity and permissions scoped to target resources;
- Federation policy on downstream matching desired exchanges/queues;
- Monitoring of link status, backlog, and auth/certificate expiration.

A TLS listener on port `5671` on Cluster B **does not automatically turn on TLS for outbound B → A links**.

### 10.2. Federation Upstream URI

```text
# Illustrative URI structure without credentials:
amqps://broker-a.example.internal:5671/%2Fshop
  ?cacertfile=/etc/rabbitmq/ca/a-ca.pem
  &certfile=/etc/rabbitmq/client/federation.pem
  &keyfile=/etc/rabbitmq/client/federation.key
  &verify=verify_peer
  &server_name_indication=broker-a.example.internal

# Real URI must be ONE single line with a valid auth mechanism.
# Without userinfo or matching EXTERNAL, Erlang client may default
# to user guest, which is normally blocked from remote connections.
```

| Part | Right | Common Mistake |
| --- | --- | --- |
| `amqps` | TLS from start of TCP session | Using `amqp` over WAN expecting STARTTLS |
| `%2Fshop` | Vhost `/shop` percent-encoded | Using `/shop` breaking URI path parsing |
| `cacertfile` | Trusted CA and valid chain | Trusting every CA / confusing with leaf server cert |
| `certfile` / `keyfile` | Client cert/private key pair on link-hosting nodes | Mounted only on another node or unreadable key |
| `verify_peer` | Verifies peer certificate | `verify_none` "just to clear errors" |
| `server_name_indication` | Specifies hostname/SNI for cert check | Missing SAN / hostname mismatch |
| user/password or EXTERNAL | Dedicated upstream bridge identity | Leaving `guest/guest` or using administrator |
| `connection_timeout`/`heartbeat` | Bounds dead sessions/disconnects | Infinite fast retries or undetected WAN cuts |

### 10.3. Runtime Parameters Are Sensitive Configuration

Upstreams are declared on downstream via `federation-upstream` runtime parameters; policies select matching exchanges/queues. **Redacted illustrative schema (do not run verbatim)**:

```json
{
  "uri": "amqps://BRIDGE_USER:REDACTED@broker-a.example.internal:5671/%2Fshop?cacertfile=/etc/rabbitmq/ca/a-ca.pem&certfile=/etc/rabbitmq/client/federation.pem&keyfile=/etc/rabbitmq/client/federation.key&verify=verify_peer&server_name_indication=broker-a.example.internal",
  "expires": 3600000
}
```

Configuration commands take this form:

```bash
# TEMPLATE ONLY — NEVER put real password URIs straight into shell history:
# rabbitmqctl set_parameter -p /fulfillment \
#   federation-upstream upstream-orders '<SECURE_JSON>'

# Policy scoping federated exchanges:
# rabbitmqctl set_policy -p /fulfillment --apply-to exchanges \
#   federate-orders '^orders\.' \
#   '{"federation-upstream":"upstream-orders"}'
```

Note: `federation-upstream` and policies belong to the **downstream vhost**. When modifying parameters via Management UI/HTTP API, the provisioning account needs management privileges; the runtime upstream credential **does not need administrator rights**.

### 10.4. Inspecting Links Without Leaking URIs

```bash
# Read-only; rabbitmq_federation plugin must be enabled:
rabbitmqctl federation_status

# Show only down links (if supported by release):
rabbitmqctl federation_status --only-down

rabbitmqctl list_policies -p /fulfillment
```

Avoid pasting raw `list_parameters` output or UI upstream details into tickets/chat/logs if they include URI passwords. A `running` link indicates transport health, **not that downstream consumers committed to the database**.

## 11. Shovel: Protecting Both Source and Destination

### 11.1. Shovel Maintains Two Independent AMQP Connections

```mermaid
flowchart LR
    SRC["RabbitMQ A: source queue"] -->|"AMQPS + source user/read"| SH["Shovel bridge"]
    SH -->|"AMQPS + destination user/write"| DST["RabbitMQ B: destination"]
    SEC["Secret manager, CA, client keys"] -.->|"Mounted on every node eligible to host link"| SH
```

A Dynamic Shovel is stored in the hosting cluster's runtime parameters and can run on any node with the plugin. If the node hosting the Shovel fails, the plugin can move the link to another node. **If the standby node lacks CA/client cert/key files at the exact same paths, failover will fail to connect**, even when both RabbitMQ clusters are healthy.

### 11.2. Dynamic Shovel Structure Using Predeclared Topology

```json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://SRC_USER:REDACTED@broker-a.example.internal:5671/%2Fshop?cacertfile=/etc/bridge/ca-a.pem&certfile=/etc/bridge/source-client.pem&keyfile=/etc/bridge/source-client.key&verify=verify_peer&server_name_indication=broker-a.example.internal",
  "src-queue": "orders.events.out",
  "src-predeclared": true,
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://DST_USER:REDACTED@broker-b.example.internal:5671/%2Ffulfillment?cacertfile=/etc/bridge/ca-b.pem&certfile=/etc/bridge/destination-client.pem&keyfile=/etc/bridge/destination-client.key&verify=verify_peer&server_name_indication=broker-b.example.internal",
  "dest-queue": "fulfillment.orders.in",
  "dest-predeclared": true,
  "ack-mode": "on-confirm",
  "reconnect-delay": 5
}
```

This is a **redacted schema template**, not deployable credentials. Replace accounts, vhosts, queue names, and cert paths per environment, injecting credentials through a secure provisioning process.

Benefits of `src-predeclared`/`dest-predeclared` where supported: Shovel waits for pre-provisioned queues instead of declaring them itself, avoiding granting `configure` to the bridge and preventing accidental classic queue creation where quorum is required.

### 11.3. Shovel `ack-mode` Directly Affects Loss/Duplicates

| Mode | When Source Is Acked | Trade-off |
| --- | --- | --- |
| `on-confirm` (default) | Destination broker confirmed publish | Safer against network/broker faults, **duplicates possible** after failures |
| `on-publish` | Shovel published, without waiting for destination confirm | Message-loss risk if destination dies before persisting |
| `no-ack` | Does not wait for source acknowledgement | High message-loss risk; unsuitable for critical data |

**TLS protects transport only; it does not change `ack-mode` semantics.**

```mermaid
sequenceDiagram
    participant A as Source RabbitMQ A
    participant S as Shovel
    participant B as Destination RabbitMQ B
    participant DB as Business DB
    A->>S: Deliver eventId=E-42
    S->>B: Publish over AMQPS
    B-->>S: Publisher confirm
    Note over S: WAN fails before source ack reaches A
    A->>S: Redeliver E-42 after reconnect
    S->>B: Publish E-42 again
    B->>DB: Deduplicate by eventId / unique constraint
```

When destination commits while source never receives ack, Shovel can forward the message again. Downstream consumers must be **idempotent**, never assuming "TLS + on-confirm = exactly once."

### 11.4. Do Not Grant Overly Broad Permissions Just So Plugins Auto-Declare

If a dynamic Shovel omits predeclared and must create source/destination queues itself, its account may need `configure`. That introduces risks:

- An over-privileged ACL allows the bridge to create/delete arbitrary queues;
- Auto-created queues default to classic instead of quorum/stream without matching arguments;
- Mismatched `x-queue-type`, `durable`, or bindings trigger `PRECONDITION_FAILED`;
- Unreviewed data paths could be created accidentally.

Better: **pre-provision topology** via a separate CI/IaC identity, validating queue types, DLX, and bindings; grant runtime Shovel accounts only what they truly execute.

### 11.5. Checking Shovel Status

```bash
# rabbitmq_shovel plugin must be enabled:
rabbitmqctl shovel_status --formatter=pretty_table

# When rabbitmq_shovel_management is enabled:
# GET /api/shovels
# GET /api/shovels/{vhost-percent-encoded}
```

Inspect **source messages, destination confirms, consumer progress, and event IDs**, not just link status. A `running` Shovel can still pile messages into a downstream queue with zero consumers.

## 12. Where URIs, Passwords, and Private Keys Can Leak

### 12.1. An AMQP URI Is a Secret When It Contains Userinfo

```text
# NEVER commit real credentials in configs like this:
amqps://bridge_reader:REDACTED@broker-a.example.internal:5671/%2Fshop
```

URIs can leak into:

- CLI command arguments, shell history, process listings, CI pipeline logs;
- Federation/Shovel runtime parameters stored in cluster metadata;
- `rabbitmqctl list_parameters` or Management HTTP API;
- Exported definitions JSON;
- Static shovel `advanced.config`;
- Application configs, stack traces, exception messages, and debug logs;
- Tickets, screenshots, clipboard/chat, email, and runbooks.

Using `amqps://` **does not encrypt secrets sitting inside JSON files or printed to terminals**.

### 12.2. Percent-Encode Special Characters Properly

An AMQP URI follows:

```text
amqps://<user>:<password>@<host>:5671/<vhost-uri-encoded>
```

Vhost `/shop` becomes `%2Fshop`, while `@`, `:`, `/`, `?`, `#`, `%` inside usernames or passwords must be properly percent-encoded. Bad URI encoding often looks like wrong password or `access to vhost refused`.

Never concatenate URLs manually from untrusted inputs; use standard URI encoding libraries and inspect resulting URIs **without logging passwords**.

### 12.3. Definition Exports: Runtime Parameters Are Not Scrubbed by Default

```text
definitions.json:
  users[]           -> password_hash (sensitive)
  permissions[]     -> ACL information
  parameters[]      -> dynamic shovel src-uri/dest-uri
                    -> federation-upstream URI
  policies[]        -> data flow rules
```

Production definition exports must be treated as **sensitive backups**. When exporting topology solely to share in Git/tests, apply transformations stripping users, permissions, and runtime parameters:

```bash
# rabbitmqadmin v2, read-only toward broker:
rabbitmqadmin definitions export \
  --file ./topology-only.json \
  --transformations exclude_runtime_parameters,exclude_users,exclude_permissions
```

Transformations only reduce risk; still inspect the JSON for internal hostnames, policy fields, endpoints, or credentials in untransformed sections. Never import a scrubbed file and expect Federation/Shovel to work without injecting secrets separately.

### 12.4. Classifying Secrets by Role

| Secret / Metadata | Proper Storage | Do Not Do |
| --- | --- | --- |
| AMQP source password | Secret manager, scoped to source account | Share with destination or embed in Git |
| AMQP destination password | Separate secret, scoped to destination | Grant administrator |
| Client private key PEM/P12 | Read-only mounted secret, strict file permissions | Bake into image layers or public ConfigMaps |
| CA certificate | Distributed with integrity/rotation guarantees | Trust unnecessary CAs |
| Keystore password | Secret manager, suppressed from logs | Hardcode in `application.yml` |
| OAuth2 access token | Short-lived token from controlled provider | Log in URIs, HTTP headers, or exceptions |
| Shovel/Federation runtime parameter | Restricted view/edit access, scrubbed exports | Assume automatic encryption at rest |
| Raw definitions | Encrypted backup vault with access/audit | Attach raw file to tickets/public Git |
| Certificate serial/fingerprint | Inventory/audit | Confuse with private keys or restricted secrets |

RabbitMQ offers **configuration value encryption** for select entries in `rabbitmq.conf`/`advanced.config`. Never assume every dynamic Shovel/Federation runtime parameter is automatically encrypted by that mechanism. The decryption passphrase itself is another secret to protect.

## 13. Least Privilege on Both Connection Endpoints

### 13.1. Separate Identities by Actual Function

| Identity | Scope | Primary Permissions |
| --- | --- | --- |
| `bridge-source-reader` | Cluster A, vhost `/shop` | Consume/read only the source queue or required Federation source rights |
| `bridge-destination-writer` | Cluster B, vhost `/fulfillment` | Publish/write only the target exchange/queue |
| `bridge-configurator` | Hosting cluster management | Create/update link parameters/policies under change approval |
| `ops-bridge-monitor` | Management UI/API | View status/metrics; no publish/consume |
| `platform-admin` | IAM/cluster admin | Provision/revoke accounts, incident response; never bridge runtime |

**Federation** may need internal queue/binding permissions; test ACLs against the exact Federation type and plugin release. **Shovel** may need `configure` if not using predeclared topology.

### 13.2. Example ACLs for a Predeclared Shovel

```bash
# On source RabbitMQ A:
rabbitmqctl set_permissions -p /shop bridge-source-reader \
  '^$' '^$' '^orders\.events\.out$'

# On destination RabbitMQ B (publishing to an existing exchange):
rabbitmqctl set_permissions -p /fulfillment bridge-destination-writer \
  '^$' '^fulfillment\.ingress$' '^$'
```

These are minimal ACLs **for pure AMQP consume/publish**, and may not suffice if Shovel's `dest-queue` publishes via default exchange `amq.default` or a plugin declares/binds extra resources. With `dest-queue`, verify the exact write exchange permission required instead of mechanically copying `fulfillment.ingress`.

Apply topic permissions on both source and destination if routing keys need restriction; the broker does not validate `tenantId` inside JSON payloads.

### 13.3. Management Tags Are Not AMQP Privileges

An account with `policymaker` can manage policies/runtime parameters in its scope; that does not grant `write`/`read` on queues/exchanges. Conversely, a bridge account can validly read/write over AMQP without Management UI access.

Never add the `administrator` tag to a runtime bridge account to silence an `ACCESS_REFUSED` error; inspect the exact operation, vhost, and regex ACL.

## 14. TLS and Broker Reliability Must Go Hand in Hand

### 14.1. Completely Independent Steps

```text
1. TCP connect
2. TLS handshake + verify CA + hostname / client certificate
3. AMQP SASL authentication, vhost access
4. Resource/topic authorization
5. Exchange routing to destination queue
6. Publisher confirms / mandatory returns
7. Consumer delivery, DB commit, acknowledgement
8. Business side effects / idempotency
```

Passing step 2 **guarantees nothing** about steps 3–8. TLS protects confidentiality and integrity on the wire; it does not prevent accidental queue deletion, lost quorum, consumer acks before DB commits, or duplicate publishes after timeouts.

### 14.2. When Connection Drops Mid-Publish

If the destination broker persisted a message yet the confirm failed to reach the bridge due to a network drop, the outcome is **UNKNOWN**. The bridge may retry; if source has not ACKed, it may also redeliver.

You need:

1. Stable event IDs across retries (`eventId`/`messageId`);
2. Shovel `ack-mode=on-confirm` for critical data;
3. Retry/backoff/jitter, rate limits, and reconnect-storm protection;
4. Destination quorum queues/streams when SLA requires replication;
5. Idempotent consumers / transactional inboxes in destination DBs;
6. Outbox/inbox if the application has other side effects needing recovery;
7. DLQ/reprocessing workflows with auditing and security controls.

### 14.3. Encryption in Transit Differs from Encryption at Rest

A message that traveled over TLS still:

- May rest in plaintext on RabbitMQ disks, DLQs, logs, or consumer DBs;
- May carry PII, secrets, or tokens if producers emit them carelessly;
- May be forwarded to downstream systems with varying retention policies;
- Gets backed up/snapshotted under storage policies.

For highly sensitive data, consider **application-level encryption/signing** with strict key lifecycles and key separation. When forwarding to external partners, TLS authenticates only the **hop endpoint**, not downstream data governance.

## 15. Rotating Certificates, CAs, and Credentials

### 15.1. Two Distinct Lifecycles

| Object | When Rotated | Impact |
| --- | --- | --- |
| Server TLS cert/key | Expiry, rotation, compromise | Client CA trust/SAN must match |
| Client mTLS cert/key | Expiry/revocation | Broker must trust client CA; EXTERNAL mapping must match if used |
| CA trust bundle | Root/intermediate change | Can disconnect multiple links simultaneously |
| RabbitMQ account password | Scheduled rotation or compromise | New connections need new secret; existing sessions may survive |
| OAuth2 token | Expiry/revocation | Refresh/re-authenticate and permissions mapping |
| Shovel/Federation URI | Endpoint/secret update | Runtime parameters may store sensitive values |
| Proxy TLS certificate | Ingress/LB rotation | SAN must match client-facing hostname |
| Node secret mount | Pod/VM replacement | Every node hosting bridges needs updated files |

### 15.2. Overlapping Rotation Runbook

1. **Inventory** all endpoints, certificates, SANs, CA chains, Shovel/Federation hosting nodes, and Java/Spring apps.
2. **Prepare** new certs/keys with proper EKUs and validity, storing private keys in a secret store.
3. **Add the new CA** to client truststores alongside the old CA during the transition window when PKI permits.
4. **Rotate server certs** across RabbitMQ nodes/proxies via rolling updates; verify handshakes against real endpoints.
5. **Rotate client certs/keys** across Java/Spring apps and **every node eligible to host Shovel/Federation**.
6. **Perform controlled reconnects** to adopt new certs/credentials; never assume existing connections renegotiate TLS identities automatically.
7. **Monitor** links, publisher confirms/returns, consumer acks, outbox/DLQ/backlogs, and duplicate-skipped counts.
8. **Rotate source/destination passwords** independently if used, avoiding changing every variable at once.
9. **Retire old CAs/certs** once all endpoints have migrated; close active sessions immediately in compromise scenarios.
10. **Audit** cert serials/fingerprints, timestamps, scope, pass/fail metrics, and rollback readiness.

### 15.3. RabbitMQ TLS PEM Cache

The Erlang TLS runtime can cache PEM certificates and keys. RabbitMQ documents clearing the cache after replacing files:

```bash
# Run only during an approved change window on the target node:
rabbitmqctl eval 'ssl:clear_pem_cache().'
```

Never treat this command as "rotation complete"; test a fresh TLS handshake, verify SANs and permissions, and bounce Shovel/Federation/Java clients to pick up new certificates. Clearing the cache does not force active TCP connections to renegotiate certificates.

### 15.4. Rotation Does Not Immediately Revoke Existing Connections

Changing an internal/IdP password or swapping a client key file **does not necessarily sever already-authenticated sessions**. Upon suspected credential compromise:

- Scope the vhosts, resources, and management tags of the exposed identity;
- Revoke or disable the account/token/cert per policy;
- Force-close existing connections for that identity if immediate cutoff is needed;
- Provision a narrower replacement identity/secret;
- Audit anomalous events, queue reads/purges, spoofed publishes, or policy edits;
- Store security audit logs without pasting plaintext secrets into tickets.

## 16. Observability Proving Connections Remain Secure

| Signal | Tooling | What It Tells You |
| --- | --- | --- |
| Cert expiry by SAN/serial | PKI monitoring | Expiring soon; rotate ahead of SLA |
| TLS handshake failures | Broker/proxy/client logs | Bad CA, SAN, client cert, protocol |
| Authn/authz failures | RabbitMQ/IdP | Expired secret, revoked user, missing scope |
| Federation link status | `federation_status` / UI | Link up/down, retries |
| Shovel link status | `shovel_status` / API | Link actively moving messages |
| Source queue age/Ready/Unacked | Broker A metrics | Backlog caused by WAN/bridge |
| Destination queue + DLQ | Broker B metrics | Downstream processing and business errors |
| Publisher confirms/returns | Bridge/Java/Spring | Destination receipt and routing |
| Duplicate skipped | Consumer DB/inbox | Retries/redeliveries deduplicated |
| Secret access audits | Secret manager | Unexpected identities reading credentials |
| Definition exports | CI/management audit | Risk of leaking runtime parameters |

Safe logs should record only `host`, `vhost`, identity alias, retry count, and certificate fingerprint (if policy permits)—never URIs with userinfo, raw JWTs, PII payloads, or client private keys.

```text
INFO bridge.name=orders-to-fulfillment src=broker-a dst=broker-b tls=true
INFO bridge.eventId=E-550 destinationConfirmed=true sourceAckSent=true
WARN bridge.tls_failure dst=broker-b reason=HOSTNAME_MISMATCH
WARN bridge.auth_failure dst=broker-b identity=bridge-dst reason=ACCESS_REFUSED
WARN bridge.retry eventId=E-551 count=3 backoffMs=5000
```

These are **illustrative logs**, not verbatim RabbitMQ log formats.

## 17. Security and Data-Safety Test Matrix

| Test | Config / Fault Injection | Expected Outcome |
| --- | --- | --- |
| T01 | Valid CA/SAN and credentials | TLS + AMQP login pass |
| T02 | Untrusted CA | TLS fails; no fallback to plaintext |
| T03 | Valid CA, wrong SAN hostname | Hostname verification fails |
| T04 | Expired server cert | TLS fails |
| T05 | Expired client cert when broker requires mTLS | TLS fails |
| T06 | Client key mismatches cert | TLS fails |
| T07 | Server requires client cert, client presents none | TLS fails |
| T08 | Server does not trust client CA | TLS fails |
| T09 | `amqps` connecting to plaintext port | Protocol mismatch |
| T10 | `amqp` connecting to TLS port | Protocol mismatch |
| T11 | TLS-only policy yet port 5672 open | Security validation fails |
| T12 | LB certificate mismatches SNI | TLS fails |
| T13 | Wrong source password | Shovel/Federation fails login |
| T14 | Badly encoded vhost URI | Vhost/login fails |
| T15 | Source account lacks `read` | AMQP `ACCESS_REFUSED` |
| T16 | Destination account lacks `write` | AMQP `ACCESS_REFUSED` |
| T17 | Topic permission forbids routing key | Publish rejected |
| T18 | Remote URI omits credentials/auth | `guest` restriction or auth fails |
| T19 | OAuth token wrong audience/issuer | Token validation fails |
| T20 | Monitor account lacks `read` | Cannot consume despite UI access |
| T21 | Definition export includes runtime parameters | Secret scanner flags / export scrubbed |
| T22 | Shovel failover node missing CA/key | Link fails with alert, never flips to `verify_none` |
| T23 | Server cert rotation with overlapping CA trust | Reconnect passes |
| T24 | Old password after rotation | New connection rejected |
| T25 | Shovel `on-confirm` drops WAN after dest confirm | Duplicate possible, DB side effect occurs once |
| T26 | Shovel `on-publish` loses WAN before dest confirm | Test demonstrates data-loss risk |
| T27 | Broker B receives message with bad binding | Mandatory return/route check catches it |
| T28 | Multi-minute WAN outage | Source backlog/disk alerts fire, backoff reconnect |
| T29 | TLS terminates at proxy with plaintext behind | Security threat review flags gap |
| T30 | Valid RabbitMQ identity, wrong `tenantId` | Application business authorization blocks |

**Never run certificate-failure or MITM tests in production.** Use isolated test RabbitMQ clusters/certificates and bounded-timeout assertions.

## 18. Lab A — Java/Spring Connecting via AMQPS to a Remote Cluster

1. Build two test RabbitMQ brokers A and B with separate vhosts and topologies.
2. Give each broker a server certificate with accurate SANs; give Java/Spring a truststore holding the right CA.
3. Verify listeners via `rabbitmq-diagnostics listeners`.
4. Run `openssl s_client` with `-verify_hostname` and `-CAfile`.
5. Connect Java Client using `SSLContext`, `enableHostnameVerification`, and least-privilege user/password.
6. Configure Spring Boot `spring.rabbitmq.ssl.*` with secret injection; test publish confirms, returns, and consumer acks.
7. Swap the truststore CA to an untrusted one; verify TLS fails.
8. Connect via a hostname absent from SAN; verify TLS fails.
9. Test an account lacking `read` or `write`; verify TLS succeeds while the AMQP operation fails.
10. Record outcomes by layer (TCP/TLS/Auth/Routing/Business) without logging raw secrets.

**Pass criterion:** proves TLS server verification does not substitute for RabbitMQ resource authorization.

## 19. Lab B — Dynamic Shovel Between Two Systems

1. Provision source queue and destination queue/exchange with a dedicated provisioning identity.
2. Create `bridge-source-reader` and `bridge-destination-writer`.
3. Configure AMQPS source/destination URIs with CA, client cert/key, and SNI.
4. Ensure all eligible hosting nodes have the files and read permissions.
5. Set `src-predeclared`/`dest-predeclared` and `ack-mode=on-confirm`.
6. Check `rabbitmqctl shovel_status` and event IDs at destination.
7. Disconnect WAN temporarily; observe reconnects and source backlog.
8. Restore WAN; reconcile all event IDs and DB idempotency.
9. Simulate a confirm/ack race to observe duplicate delivery without double business effects.
10. Export definitions and produce a scrubbed version free of URI credentials.

**Pass criterion:** secures **both TLS legs** and handles replays safely.

## 20. Lab C — Federation and Permission Separation

1. Enable the Federation plugin on test Cluster B.
2. Provision an upstream URI to Cluster A with `amqps`, CA, `verify_peer`, and SNI.
3. Apply policies **only** to exchanges/queues requiring federation.
4. Check `rabbitmqctl federation_status`, link up state, and data flow.
5. Test wrong vhost, wrong password, wrong CA, and wrong SAN; classify each failure cleanly.
6. Verify `bridge-configurator` has scoped management permissions while runtime accounts carry no admin tags.
7. Revoke an identity and verify new connections fail.
8. Test recovery/reconnect and before/after queue states.
9. Verify zero secrets leak in exported definitions or CI logs.

**Pass criterion:** cleanly separates **who creates links** from **the identity the link uses to connect remotely**.

## 21. Lab D — Controlled Certificate and Credential Rotation

1. Prepare new CAs/certs with accurate SANs.
2. Update truststores to overlap old and new CAs during transition.
3. Rotate server certificates on nodes or proxies step by step, testing TLS handshakes.
4. Rotate client certs/private keys on **every node** eligible to run the bridge.
5. Perform controlled reconnects; watch Shovel/Federation link status.
6. Rotate source/destination credentials independently if using user/password.
7. Verify new connections using the old password are rejected.
8. Reconcile messages, publisher confirms/returns, consumer acks, and event IDs.
9. Retire old certs/CAs once unused; rerun negative connection tests.
10. Add certificate expiry checks to monitoring.

**Pass criterion:** no step ever disables peer or hostname verification to keep things running.

## 22. Troubleshooting by Failure Layer

| Symptom | Layer / Cause | Fix |
| --- | --- | --- |
| TCP connection refused | DNS/firewall/listener | Verify exact port and host |
| `certificate verify failed` | CA/chain | Distribute valid CA and intermediates |
| `hostname mismatch` | SAN/SNI | Reissue cert or fix DNS; never disable verification |
| `bad certificate` on server | mTLS client cert/key | Check client CA, EKU, key, expiry |
| Wrong TLS version | Port/scheme/client cipher | Verify AMQP vs. AMQPS and runtime |
| TLS passes, login fails | User/password/token/SASL | Check auth backend/secret; never grant admin |
| Vhost access denied | `%2Fshop` or permissions | Fix URI encoding and vhost rights |
| Resource `ACCESS_REFUSED` | `configure/write/read` / topic | Identify failing operation and regex |
| Link down after failover | CA/client key missing on new node | Provision files across all hosting nodes |
| Shovel up, nothing at destination | Routing, exchanges/queues, bindings | Mandatory returns, queue state |
| `on-confirm` shows duplicates | Source ack lost after dest commit | Deduplicate by `eventId` |
| `on-publish` loses messages | Source acked too early | Switch to `on-confirm` per SLA |
| URI secret leaked in definitions | Runtime parameter export | Revoke/rotate, scrub, audit |
| Old connections survive password change | Existing sessions not closed | Close/reconnect per runbook |
| Cert rotation breaks only one node | PEM cache, secret mounts, differing SAN/CA | Inspect each endpoint and clear cache |
| Broker B disk fills after WAN outage | Backlog/capacity | Alarms, throttling, retry/backoff |
| TLS proxy terminates into plaintext | Unsafe trust boundary | Re-encrypt or isolate network properly |

## 23. Pre-Production Checklist

- [ ] Trust boundaries, endpoints, and connection initiators clearly mapped.
- [ ] Every AMQP hop over WAN uses AMQPS or an audited equivalent protection.
- [ ] Both CA chain and hostname/SAN are verified with accurate SNI.
- [ ] Zero `verify_none` or trust-all TLS settings in production.
- [ ] Both source and destination Shovel URIs configure proper TLS and auth.
- [ ] Federation upstream URIs use TLS with tightly scoped policies.
- [ ] Client certificates/private keys and CA files exist on every eligible plugin-hosting node.
- [ ] Secrets come from a Secret Manager; key files mounted read-only with strict permissions.
- [ ] Runtime parameters and definition exports treated as sensitive and scrubbed when shared.
- [ ] Proper URI percent-encoding; no userinfo/passwords/tokens in logs or shell history.
- [ ] Source and destination accounts separated with least privilege per vhost/resource/topic.
- [ ] No admin identities used to run runtime bridges.
- [ ] All plugins and commands validated against the exact RabbitMQ version.
- [ ] Java Client configures `SSLContext` with truststore and `enableHostnameVerification`.
- [ ] Spring Boot enables `ssl.enabled`, `trust-store`/`bundle`, and `verify-hostname`.
- [ ] If using mTLS, `EXTERNAL` and identity mapping are explicit, tested decisions.
- [ ] OAuth2 tokens match issuer/audience/scopes with a refresh/reconnect plan.
- [ ] Shovel uses `ack-mode=on-confirm` whenever data safety matters.
- [ ] Publisher confirms/returns, consumer acks, DLQs, outboxes, and idempotency tested.
- [ ] Monitoring tracks cert expiry, handshake errors, link state, backlog, and disk alarms.
- [ ] Negative tests cover bad CA/SAN/credentials/vhost/permissions.
- [ ] Rotation procedure includes overlapping trust, per-endpoint verification, and rollback.
- [ ] Event IDs reconciled after any WAN outage or bridge failover.

## 24. Self-Check Questions

1. **Does TLS replace usernames/passwords and resource permissions?** — No.
2. **Why is `verify_peer` insufficient without hostname verification?** — A cert can be valid for the wrong host.
3. **Which port does `amqps` commonly use?** — 5671, though configurable.
4. **Does AMQP 0-9-1 have STARTTLS to upgrade from `amqp`?** — No.
5. **What does SNI do?** — Helps select the right hostname/server certificate during the TLS handshake.
6. **Does enabling mTLS on the server automatically enable SASL EXTERNAL?** — No.
7. **Does a client certificate automatically grant publish/consume permissions?** — No.
8. **How many outbound connection legs does Shovel open?** — Two: source and destination.
9. **Why must certificates exist on every Shovel-hosting node?** — The link can fail over to another node.
10. **How is vhost `/shop` encoded in an AMQP URI?** — `%2Fshop`.
11. **Which user might a URI without userinfo default to?** — `guest` if no other mechanism applies, usually restricted to loopback.
12. **Where is a Federation upstream declared?** — Downstream cluster runtime parameters.
13. **Do Management tags replace AMQP resource permissions?** — No.
14. **How does `on-confirm` differ from `on-publish`?** — Waits for destination confirm before ACKing source.
15. **Does `on-confirm` give exactly-once?** — No; duplicates can occur after network failures.
16. **Where can a Dynamic Shovel URI leak?** — Runtime parameters, definition exports, logs/CLI.
17. **How do you export topology without leaking runtime secrets?** — `exclude_runtime_parameters` plus manual JSON review.
18. **Does changing a password automatically kill existing connections?** — Not guaranteed; close/reconnect sessions explicitly.
19. **What is the danger of enabling TLS in Java without hostname verification?** — Accepting a valid cert belonging to an impersonating host.
20. **Does Spring Boot `spring.rabbitmq.addresses` bridge two independent clusters?** — No; it is not an automatic multi-cluster bridge.
21. **Is TLS proxy termination followed by plaintext backend truly end-to-end?** — No.
22. **When source backlog grows during a WAN cut, what should you do?** — Backoff, capacity/alerts, coordinated replay/idempotency.
23. **Why does passing a TLS handshake not prove data reached the consumer?** — Authz, routing, confirms, acks, and DB commits still sit downstream.
24. **What should be verified after certificate rotation?** — Trust chains, SANs, links, connections, end-to-end messages.
25. **If a runtime parameter with a password leaks, is deleting the JSON backup enough?** — No; rotate/revoke credentials, audit logs, and assess impact.

## 25. Conclusion

**Securing cross-system RabbitMQ means protecting every trust boundary**, not just switching port `5672` to `5671`. Every connection requires TLS peer verification, hostname/SAN validation, scoped accounts/vhosts/resource permissions, and separate secret management. Federation and Shovel open outbound AMQP connections with TLS URI parameters, often storing endpoints and credentials inside runtime parameters that travel with definition exports.

A sound design combines **AMQPS, `verify_peer`, hostname verification, least privilege, a Secret Manager, and certificate rotation** with **publisher confirms, consumer acks, retries, DLQs, outboxes, and idempotency** for data reliability. When failures arise, diagnose in sequence—**TCP → TLS → authentication → authorization → routing → message processing**—never disabling verification or granting administrator to "make it work."

## References

- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): AMQPS, TLS verification, mTLS, Java TLS, and certificate rotation.
- [RabbitMQ — TLS Troubleshooting](https://www.rabbitmq.com/docs/troubleshooting-ssl): distinguishing TLS, CA, handshake, and server setup errors.
- [RabbitMQ — URI Specification](https://www.rabbitmq.com/docs/uri-spec): `amqp`/`amqps` and percent-encoding.
- [RabbitMQ — URI Query Parameters](https://www.rabbitmq.com/docs/uri-query-parameters): `cacertfile`, `certfile`, `keyfile`, `verify`, SNI for Erlang client.
- [RabbitMQ — Federation](https://www.rabbitmq.com/docs/federation): upstreams, TLS links, policies, status.
- [RabbitMQ — Federation Reference](https://www.rabbitmq.com/docs/federation-reference): upstream parameters and link semantics.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): source/destination URIs and HA/failover.
- [RabbitMQ — Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): runtime parameters, predeclared topology, ack-mode, status.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): users, vhosts, resource/topic permissions.
- [RabbitMQ — OAuth2 Authentication](https://www.rabbitmq.com/docs/oauth2): JWT issuer/audience/scopes and auth backend.
- [RabbitMQ — Definitions Export/Import](https://www.rabbitmq.com/docs/definitions): runtime parameter export and transformations.
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): configuration value encryption and secrets handling.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): ConnectionFactory, TLS, hostname verification.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ 0-9-1 settings, SSL bundles, clients.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.ssl.*` and publisher confirms/returns.
