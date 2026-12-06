# TLS for Clients, Brokers, and Controllers

Kafka transfers data over the network between clients, brokers, and KRaft controllers. If these connections are not encrypted, records, credentials, or metadata can be observed in transit. TLS (Transport Layer Security) establishes an encrypted channel, authenticates the server, and, when mutual TLS (mTLS) is configured, also authenticates the client using certificates.

In Kafka, enabling TLS on one listener does not mean every network flow in the cluster is protected. Client-to-broker, broker-to-broker, and broker/controller-to-controller connections must be specified separately. With KRaft, the controller listener must also be configured properly to protect control and quorum traffic.

TLS provides transport-layer security. ACLs still determine which topics a principal can read from, write to, create, or which administrative operations it can perform. Transport encryption does not replace authorization, data-at-rest security, or secret management.

## 1. What Does TLS Protect?

TLS creates a connection session with the following core properties:

- **Confidentiality:** encrypts data in transit so third parties cannot read payloads.
- **Integrity:** detects data modification during transmission.
- **Server authentication:** the client verifies that the broker/controller it connects to holds a valid certificate issued by a trusted CA.
- **Client authentication:** when mTLS is enabled, the broker/controller verifies the certificate of the connecting client or node.

Example connections in Kafka:

~~~mermaid
flowchart TB
    C["Java / Spring client"] -->|"TLS"| B1["Kafka broker 1"]
    C2["Kafka Connect / Streams"] -->|"TLS"| B2["Kafka broker 2"]
    B1 <-->|"Inter-broker TLS"| B2
    B1 <-->|"KRaft controller listener TLS"| K1["Controller 1"]
    B2 <-->|"KRaft controller listener TLS"| K2["Controller 2"]
    K1 <-->|"Controller quorum TLS"| K2
~~~

Each connection path must be protected according to deployment requirements. If clients connect via an external listener while internal brokers use another listener, each listener can have its own certificate, truststore, and client authentication policy.

TLS protects data while in transit. It does not automatically encrypt log segments, local state stores, configuration files, backups, or data already written to databases. Those locations require separate encryption-at-rest and access-control mechanisms.

## 2. One-Way TLS and Mutual TLS

### 2.1. One-Way TLS

In one-way TLS, the broker presents a server certificate. The client verifies the certificate chain and the broker's hostname.

Flow:

1. The client connects to the broker hostname/port.
2. The broker sends its certificate chain.
3. The client verifies the certificate is signed by a trusted CA and is still valid.
4. The client checks that the connected hostname matches a Subject Alternative Name (SAN).
5. Both sides negotiate the cipher/protocol and establish session keys.
6. Kafka data is transmitted over the encrypted TLS channel.

One-way TLS authenticates the broker to the client. If the listener does not require a client certificate, the broker does not authenticate the client's identity via a TLS certificate. Applications can use SASL or another authentication mechanism, or restrict permissions via appropriate configuration.

### 2.2. Mutual TLS (mTLS)

In mTLS, both parties present certificates:

- The broker presents its server certificate for the client to verify the broker.
- The client presents its client certificate for the broker to verify the client.

The broker sets `ssl.client.auth=required` on the SSL listener to mandate a client certificate. The broker needs a truststore containing the CA that issued the client certificate. The client still needs a truststore to verify the server certificate and a keystore holding its own private key and client certificate.

| Characteristic | One-way TLS | Mutual TLS |
|---|---|---|
| Client verifies broker | Yes | Yes |
| Broker verifies client via certificate | No | Yes |
| Client needs truststore | Yes, unless using OS trust roots | Yes |
| Client needs keystore | Not required | Yes |
| Broker needs truststore for client CA | Not required unless authenticating client certs | Yes |
| Client identity | Can use SASL or another mechanism | Can be derived from certificate principal |

Common values for `ssl.client.auth` on the broker side:

| Value | Behavior |
|---|---|
| `none` | Does not request a client certificate |
| `requested` | Requests a client certificate but accepts clients that do not send one |
| `required` | Requires the client to send a valid certificate |

`requested` is often useful during a migration phase, but it is not equivalent to mandatory mTLS. When the goal is to authenticate every client via certificate, use `required` once certificates have been issued to all valid clients.

## 3. Certificates, Private Keys, Keystores, and Truststores

To configure TLS, understand these components:

- **Certificate:** contains the public key, subject, issuer, validity period, and verification attributes.
- **Private key:** secret used to prove ownership of the certificate; never sent to other peers.
- **CA (Certificate Authority):** organization/system that signs certificates.
- **Certificate chain:** server/client certificate along with intermediate CAs leading to a trusted root CA.
- **Keystore:** stores the process's own private key and certificate chain.
- **Truststore:** stores CAs or certificates that the process trusts when verifying peers.

Rule of thumb:

| Component | Used for |
|---|---|
| Broker keystore | Broker presents its server certificate and private key |
| Broker truststore | Broker verifies client certificates in mTLS or peer certificates |
| Client truststore | Client verifies broker certificate |
| Client keystore | Client presents its certificate/private key for mTLS |

Kafka/Java supports multiple keystore formats. PKCS12 (`.p12`, `.pfx`) is usually a convenient choice; JKS can also be used. You must set `ssl.keystore.type` and `ssl.truststore.type` to match the actual files.

Do not confuse a truststore with a keystore. Putting the broker's private key in a client truststore breaks the security model and increases key exposure risk.

## 4. SAN, Hostname Verification, and Certificate Chains

A certificate with a valid signature can still be rejected if the hostname does not match.

For example, the client connects to:

~~~text
broker-1.kafka.example.net:9093
~~~

The server certificate needs an appropriate SAN, such as:

~~~text
DNS:broker-1.kafka.example.net
~~~

If clients connect by IP, the certificate needs a matching IP SAN. Do not rely on the legacy Common Name in place of SAN.

Kafka clients support hostname verification. Keep this setting:

~~~properties
ssl.endpoint.identification.algorithm=https
~~~

The value `https` enables hostname checking following Java's endpoint identification rules. Do not set it to an empty string just to work around a certificate mismatch error. Fix the SAN or the addresses in `advertised.listeners`.

The certificate chain must be complete and trusted by the truststore. Common mistakes:

- The broker sends only the leaf certificate and omits the intermediate CA.
- The client truststore has not imported the right CA.
- The certificate is expired or not yet valid.
- The SAN lacks the advertised hostname.
- Using a certificate for `clientAuth` that lacks `serverAuth` EKU on a broker, or vice versa.
- Significant clock skew between client and broker machines.

## 5. Basic TLS Configuration on the Broker

A Kafka broker can use an SSL listener by mapping the listener name to the `SSL` security protocol.

Example listener configuration:

~~~properties
listeners=INTERNAL://0.0.0.0:9093
advertised.listeners=INTERNAL://broker-1.kafka.example.net:9093
listener.security.protocol.map=INTERNAL:SSL
inter.broker.listener.name=INTERNAL
~~~

TLS keystore and truststore:

~~~properties
ssl.keystore.location=/etc/kafka/secrets/broker-1.keystore.p12
ssl.keystore.type=PKCS12
ssl.keystore.password=<BROKER_KEYSTORE_PASSWORD>
ssl.key.password=<BROKER_PRIVATE_KEY_PASSWORD>

ssl.truststore.location=/etc/kafka/secrets/cluster.truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=<BROKER_TRUSTSTORE_PASSWORD>

ssl.enabled.protocols=TLSv1.2,TLSv1.3
ssl.client.auth=required
~~~

This is an mTLS example for a broker listener. If only one-way TLS is needed, you can disable broker client authentication (`ssl.client.auth=none`) and omit client certificates. The client must still verify the broker certificate.

### 5.1. Listener-Specific TLS Configuration

A broker can have multiple listeners, such as `INTERNAL`, `EXTERNAL`, and `CONTROLLER`. You can use default `ssl.*` configs or configure per listener using a prefix:

~~~properties
listener.name.internal.ssl.keystore.location=/etc/kafka/secrets/internal-broker.p12
listener.name.internal.ssl.truststore.location=/etc/kafka/secrets/internal-truststore.p12

listener.name.external.ssl.keystore.location=/etc/kafka/secrets/external-broker.p12
listener.name.external.ssl.truststore.location=/etc/kafka/secrets/external-truststore.p12
~~~

The listener name in the prefix is lowercase. Listener-specific configuration allows separate certificates or trust policies per network. Check precedence and supported properties for the Kafka version being deployed.

Do not assign the same private key/certificate to every broker if per-node certificates can be issued. Individual certificates identify each node and limit the impact if a key is compromised.

## 6. TLS Between Brokers

Broker-to-broker traffic can include replication fetches, metadata, and internal requests. If the internal listener uses SSL, brokers must:

- Trust the CA that signs each other's certificates.
- Have a valid certificate/private key if the listener requires mTLS.
- Connect to a hostname matching the peer's SAN.
- Use the correct listener name and security protocol.
- Have network routes/firewalls open for the internal port.

Because a broker both accepts TLS connections as a server and opens connections to other brokers as a client, a shared certificate used for both roles needs extended key usage (EKU) suitable for both `serverAuth` and `clientAuth`. If separating certificates by listener/role, issue EKUs matching each certificate's role.

Example using the `INTERNAL` listener for inter-broker communication:

~~~properties
listeners=INTERNAL://0.0.0.0:9093
advertised.listeners=INTERNAL://broker-1.kafka.example.net:9093
listener.security.protocol.map=INTERNAL:SSL
inter.broker.listener.name=INTERNAL
~~~

When `inter.broker.listener.name` is set, do not also configure `security.inter.broker.protocol`. Those are two ways of choosing the security protocol for the inter-broker listener; setting both causes a conflict.

If the cluster has both internal and external listeners, advertise only the appropriate listener to the corresponding clients. Do not let external clients receive unroutable internal broker addresses or certificates with mismatched hostnames.

## 7. TLS for the KRaft Controller Listener and Quorum

In KRaft, brokers and controllers exchange metadata through the controller listener. Controllers also communicate with one another to maintain the metadata quorum. Protect the controller listener with TLS to encrypt and authenticate control traffic.

Example of a combined broker and controller node in a lab environment:

~~~properties
process.roles=broker,controller
node.id=1

listeners=INTERNAL://0.0.0.0:9093,CONTROLLER://0.0.0.0:9094
advertised.listeners=INTERNAL://broker-1.kafka.example.net:9093

listener.security.protocol.map=INTERNAL:SSL,CONTROLLER:SSL
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER

controller.quorum.voters=1@controller-1.kafka.example.net:9094,2@controller-2.kafka.example.net:9094,3@controller-3.kafka.example.net:9094
~~~

In the example, `INTERNAL` protects inter-broker traffic and `CONTROLLER` protects broker/controller as well as controller quorum traffic. `advertised.listeners` advertises only the broker listener; the controller listener must not be included in advertised client listeners.

Each node must configure certificates/trust matching the listeners it serves. If using mTLS, controllers must trust the certificates of brokers connecting to the controller listener, and controllers must trust each other's certificates.

### 7.1. Listener-Specific Certificates for Controllers

Example configuring a separate keystore/truststore for the controller listener:

~~~properties
listener.name.controller.ssl.keystore.location=/etc/kafka/secrets/controller-1.p12
listener.name.controller.ssl.keystore.type=PKCS12
listener.name.controller.ssl.keystore.password=<CONTROLLER_KEYSTORE_PASSWORD>
listener.name.controller.ssl.key.password=<CONTROLLER_PRIVATE_KEY_PASSWORD>

listener.name.controller.ssl.truststore.location=/etc/kafka/secrets/controller-truststore.p12
listener.name.controller.ssl.truststore.type=PKCS12
listener.name.controller.ssl.truststore.password=<CONTROLLER_TRUSTSTORE_PASSWORD>
listener.name.controller.ssl.client.auth=required
~~~

Similarly, `listener.name.internal.ssl.*` can be configured separately for the inter-broker listener. If brokers/controllers share a certificate, the SAN must include all hostnames peers use to connect. Separating certificates by role/listener usually keeps permissions and rotation clearer.

### 7.2. Broker-Only and Controller-Only Nodes

In a cluster with separated roles:

- Broker-only nodes bind broker listeners and configure `controller.listener.names` to connect to the controller quorum.
- Controller-only nodes bind the controller listener and do not need to advertise broker listeners to clients.
- Controllers must have quorum voter endpoints and certificate SANs matching the hostnames in those voter endpoints.
- Brokers and controllers must agree on the listener name and security protocol map.

Do not copy a combined-role configuration verbatim to a dedicated-role node without adjusting `process.roles`, `listeners`, `advertised.listeners`, and endpoints for the node's role.

## 8. Combining SSL and SASL_SSL

Kafka has two common options:

| Protocol | Meaning |
|---|---|
| `SSL` | TLS secures the connection; mTLS can be used to authenticate clients via certificate |
| `SASL_SSL` | TLS encrypts transport combined with SASL authentication |

`SSL` with mTLS is suitable when you want certificates as client identity. `SASL_SSL` is suitable when you need a SASL mechanism such as `SCRAM` or `OAUTHBEARER` over a TLS channel.

Example client using `SASL_SSL`:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=<SASL_LOGIN_CONFIGURATION>

ssl.truststore.location=/etc/kafka/secrets/client.truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=<CLIENT_TRUSTSTORE_PASSWORD>
ssl.endpoint.identification.algorithm=https
~~~

TLS still requires a truststore to verify the broker. SASL credentials do not replace the TLS server certificate. If a system also combines client certificates, understand which principal Kafka uses for authorization and configure the listener accordingly; do not assume identities merge automatically.

## 9. Configuring Java Producers, Consumers, and AdminClient

Kafka Java clients share the same basic security configuration.

### 9.1. Client Using One-Way TLS

~~~java
Properties props = new Properties();

props.put("bootstrap.servers",
    "broker-1.kafka.example.net:9093,broker-2.kafka.example.net:9093");
props.put("security.protocol", "SSL");

props.put("ssl.truststore.location",
    "/etc/app/secrets/kafka.truststore.p12");
props.put("ssl.truststore.type", "PKCS12");
props.put("ssl.truststore.password", truststorePassword);

props.put("ssl.endpoint.identification.algorithm", "https");
props.put("ssl.enabled.protocols", "TLSv1.2,TLSv1.3");
~~~

Producers, consumers, and `AdminClient` can all use these properties. Each client still requires its own settings such as serializers, group ID, or request timeouts.

### 9.2. Client Using mTLS

Add the client keystore:

~~~java
props.put("ssl.keystore.location",
    "/etc/app/secrets/orders-client.p12");
props.put("ssl.keystore.type", "PKCS12");
props.put("ssl.keystore.password", keystorePassword);
props.put("ssl.key.password", privateKeyPassword);
~~~

The client truststore verifies the broker. The client keystore lets the broker verify the client. Do not share one client private key across all applications; issue per-service or per-workload certificates so each principal can be revoked and audited individually.

### 9.3. Sharing Configuration Across Multiple Clients

Example creating an `AdminClient`:

~~~java
try (AdminClient admin = AdminClient.create(props)) {
    var cluster = admin.describeCluster();
    System.out.println(cluster.clusterId().get());
}
~~~

Similarly, the properties can be passed to `KafkaProducer` and `KafkaConsumer`. Ensure the client truststore/keystore are mounted at the expected paths and the process has read permissions on the files.

## 10. Configuring TLS in Spring Boot

Spring Boot can configure shared security properties for Kafka clients:

~~~properties
spring.kafka.bootstrap-servers=broker-1.kafka.example.net:9093,broker-2.kafka.example.net:9093

spring.kafka.properties.security.protocol=SSL
spring.kafka.properties.ssl.truststore.location=/etc/app/secrets/kafka.truststore.p12
spring.kafka.properties.ssl.truststore.type=PKCS12
spring.kafka.properties.ssl.truststore.password=<CLIENT_TRUSTSTORE_PASSWORD>
spring.kafka.properties.ssl.endpoint.identification.algorithm=https
spring.kafka.properties.ssl.enabled.protocols=TLSv1.2,TLSv1.3
~~~

For mTLS, add:

~~~properties
spring.kafka.properties.ssl.keystore.location=/etc/app/secrets/orders-client.p12
spring.kafka.properties.ssl.keystore.type=PKCS12
spring.kafka.properties.ssl.keystore.password=<CLIENT_KEYSTORE_PASSWORD>
spring.kafka.properties.ssl.key.password=<CLIENT_PRIVATE_KEY_PASSWORD>
~~~

Shared properties can be consumed by the producer, consumer, and admin client created by Spring Boot. If a component requires distinct security settings, configure them separately under producer/consumer/admin properties and verify property precedence for the running Spring Boot version.

Kafka Streams, Kafka Connect, MirrorMaker, and administrative tools have their own client configurations. Do not assume configuring `spring.kafka.*` automatically secures a Connect worker or another process.

## 11. Creating and Distributing Truststores

A typical certificate workflow:

1. Create or obtain an internal CA from the organization's PKI system.
2. Generate a private key and CSR individually for each broker, controller, or client.
3. Include required hostnames/IPs in the SAN.
4. Have the CA sign the CSR with the appropriate extended key usage (`serverAuth`/`clientAuth`).
5. Package the private key and certificate chain into the node/client's PKCS12 keystore.
6. Import the root/intermediate CA into the truststores of peers that need to trust it.
7. Deliver the files to the right workloads via a secret manager or secure mount mechanism.
8. Verify the chain, SAN, validity period, and file permissions before startup.

Example importing a CA into a PKCS12 truststore:

~~~bash
keytool -importcert \
  -alias kafka-root-ca \
  -file kafka-root-ca.crt \
  -keystore client.truststore.p12 \
  -storetype PKCS12
~~~

Inspect keystore/truststore contents:

~~~bash
keytool -list -v \
  -keystore client.truststore.p12 \
  -storetype PKCS12
~~~

Importing a CA does not create a server certificate and does not import a private key. A broker/client keystore must contain the private key corresponding to the CA-signed certificate.

Do not commit keystores, private keys, passwords, or secret files to Git. Use a secret manager, least-privilege file permissions, and an audited provisioning process.

## 12. Principals and ACLs When Using mTLS

When SSL client authentication is enabled, Kafka can derive the principal from the subject DN of the client certificate. `ssl.principal.mapping.rules` maps the DN to a principal name aligned with organizational conventions.

Example certificate DN:

~~~text
CN=orders-service,OU=Applications,O=Example Corp
~~~

This can be mapped to a manageable principal such as `orders-service`, depending on the rules and Kafka configuration. Test the actual mapping in broker logs before granting ACLs.

TLS verifies identity and encrypts the connection. The authorizer/ACLs decide what the principal is allowed to do:

- Producers need `WRITE`/`DESCRIBE` on topics.
- Consumers need `READ`/`DESCRIBE` on topics and `READ` on groups.
- Admin automation needs administrative permissions on the right resources.
- Brokers/controllers need internal permissions and configuration suited to the cluster mode.

Do not grant `*` or cluster-wide permissions just to resolve a TLS error. If the handshake succeeds but an operation is denied, inspect principal mapping and ACLs instead of changing certificates.

## 13. Zero-Downtime Certificate Rotation

Certificates have expiration dates. If they expire, clients or nodes may fail to connect. Rotation requires an overlap phase in which both old and new CAs/certificates are trusted.

A safe workflow is typically:

1. Issue the new CA/certificate and verify SAN/EKU.
2. Update peer truststores to trust the new CA while keeping the old CA.
3. Roll out the new truststores in batches.
4. Replace certificates/keystores on each broker or controller using an appropriate rolling procedure.
5. Verify handshakes, replication, controller quorum, and client traffic after each node.
6. Rotate client/workload certificates.
7. Wait for all peers to switch to the new chain.
8. Remove the old CA from truststores once you are certain no old certificates remain in use.

Do not replace CA trust and leaf certificates simultaneously across the entire cluster without a rollback plan. If a peer does not yet trust the new CA, handshakes will fail.

Dynamic SSL material reloading depends on the Kafka version and configuration type. Some settings support dynamic updates; some deployments require restarting/reloading the broker or client. Check dynamic update support for your specific version and perform a rolling restart if needed. Do not assume modifying a file on disk causes the JVM to automatically reload it.

## 14. Verifying TLS Before Connecting to Kafka

Use OpenSSL to inspect the server certificate and chain:

~~~bash
openssl s_client \
  -connect broker-1.kafka.example.net:9093 \
  -servername broker-1.kafka.example.net \
  -showcerts \
  -verify_return_error
~~~

Check:

- Is the certificate chain complete?
- Is the CA trusted?
- Is the certificate within its validity window?
- Does the SAN match the hostname?
- Are the TLS protocol/cipher negotiated properly?

The command above tests the TLS handshake at the network layer; it does not verify the Kafka protocol, SASL, principal mapping, or ACLs. Once TLS passes, use the Kafka CLI or a test application with the same security properties to verify Kafka authentication and authorization.

For mTLS, provide the client certificate/private key to the test tool, such as OpenSSL's `-cert` and `-key` flags. Do not put private keys into command history or shared logs.

## 15. Common TLS Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `PKIX path building failed` | Client does not trust the CA or intermediate certificate is missing | Update truststore and certificate chain |
| `No subject alternative DNS name matching` | SAN does not match the broker's advertised hostname | Fix SAN or `advertised.listeners` |
| `SSLHandshakeException` | Protocol/cipher mismatch, invalid certificate, or client-auth issue | Check handshake logs, TLS version, and trust |
| `bad_certificate` | Peer sent an untrusted certificate or wrong EKU | Check CA, EKU, validity, and truststore |
| `certificate_required` | Listener requires mTLS but client sent no certificate | Provision client keystore and configure properly |
| Brokers cannot replicate | Wrong inter-broker listener or truststore | Check listener map, keystore, SAN, and network |
| KRaft controller quorum loses connectivity | Incompatible controller listener TLS or expired certificate | Check controller listener, voter endpoints, and certificates |
| TLS handshake succeeds but gets `TopicAuthorizationException` | Principal lacks matching ACL | Check principal mapping and ACLs |
| Client connects to one broker but fails on another | Inconsistent certificates/SANs/truststores across brokers | Inspect each advertised broker endpoint |
| Replaced certificate but process still uses old one | SSL material has not been reloaded | Check dynamic config support or perform rolling restart |
| Connection fails only in production | DNS, proxy, firewall, or certificate chain differs from test environment | Inspect actual endpoints and network paths |

## 16. TLS for Other Kafka Components

Every Kafka client process needs appropriate security properties:

| Component | Connections to protect |
|---|---|
| Java/Spring producer | Client to broker |
| Java/Spring consumer | Client to broker |
| `AdminClient` | Client to broker/controller via supported APIs |
| Kafka Connect worker | Worker to broker, plus source/target systems if connector supports TLS |
| Kafka Streams | Internal producers/consumers to broker |
| MirrorMaker | Source cluster and target cluster |
| Monitoring/exporter | Client to broker or management endpoints |

Kafka Connect may need separate TLS configurations for worker producer/consumer/admin clients and for connector plugins. TLS from a connector to a database/REST API is a separate channel that must be configured in the plugin itself.

Kafka Streams uses internal producers/consumers; security settings of a Streams application must be passed into client properties. Do not check only external producers and forget internal clients.

## 17. TLS Deployment Checklist

- [ ] Identified all client-to-broker, broker-to-broker, and KRaft controller flows.
- [ ] Listener names correctly mapped to `SSL` or `SASL_SSL`.
- [ ] Keystores contain the private key and certificate chain of the exact node/client.
- [ ] Truststores contain required trusted CAs.
- [ ] SANs match hostnames in bootstrap and `advertised.listeners`.
- [ ] Hostname verification is enabled.
- [ ] TLS protocols/ciphers conform to security policy.
- [ ] Explicitly chose one-way TLS or mTLS.
- [ ] If mTLS, client certificates are required and the right CA is trusted.
- [ ] Inter-broker listener uses TLS consistently across brokers.
- [ ] KRaft controller listener and quorum traffic are protected.
- [ ] Controller listener is not advertised as a client listener.
- [ ] Broker/controller nodes have certificates and truststores suited to their roles.
- [ ] Principal mapping and ACLs are tested separately.
- [ ] Kafka Connect, Streams, MirrorMaker, and `AdminClient` have separate security configs.
- [ ] Secrets are not stored in Git or logs.
- [ ] Expiry monitoring and a rotation/rollback procedure are in place.
- [ ] Tested handshake, replication, quorum, and authorization.

TLS protects Kafka connections through encryption and certificate authentication. Each listener must be configured properly for clients, brokers, and KRaft controllers; SANs must be verified against advertised hostnames; and truststores/keystores must be managed per node or workload. When using mTLS, certificates identify clients, while ACLs still govern access permissions. A secure deployment also requires rotating certificates with an overlap phase, monitoring expiration, and testing both handshakes and replication/quorum operations after changes.
