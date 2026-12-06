# mTLS and Certificate-Based Identity

Mutual TLS (mTLS) is a TLS mechanism in which both the client and the server present certificates to authenticate their identities. With Kafka, brokers authenticate certificates from producers, consumers, Kafka Connect workers, or Kafka Streams applications; at the same time, clients authenticate the broker certificate to avoid connecting to the wrong endpoint.

mTLS provides encryption in transit and peer authentication at the connection layer. A valid certificate does not automatically grant permission to read or write topics. Kafka must map the certificate to a principal and then apply ACLs to decide what that principal is allowed to do.

This lesson covers PKI, CAs, certificate chains, keystores, and truststores; configuring mTLS on brokers/listeners, Java/Spring clients, Kafka Connect, and Kafka Streams; mapping Distinguished Names (DNs) to Kafka principals; granting ACLs, KRaft deployment, certificate rotation, and troubleshooting handshake errors.

## 1. TLS and mTLS

### 1.1. TLS Authenticates the Server

In a standard TLS connection:

1. The client connects to the broker.
2. The broker sends the server certificate and certificate chain.
3. The client verifies the chain signature using CAs in its truststore.
4. The client checks the validity period, key usage, and broker hostname.
5. Both parties negotiate session keys and encryption algorithms.
6. The connection is encrypted.

The client knows it is talking to a legitimate broker. The broker does not necessarily know the client's identity at the certificate level.

### 1.2. mTLS Authenticates Both Ends

With mTLS, the broker requires the client to present a certificate:

1. The client authenticates the server certificate as in standard TLS.
2. The broker sends a client certificate request.
3. The client sends its certificate and proves possession of the corresponding private key.
4. The broker verifies the client's certificate chain using the broker's truststore.
5. The broker derives the principal from the certificate DN or a custom principal builder.
6. Kafka authorization checks the principal's ACLs before executing the request.

~~~mermaid
sequenceDiagram
    participant C as Kafka client
    participant B as Kafka broker
    C->>B: ClientHello
    B->>C: Server certificate
    C->>C: Verify chain and hostname using truststore
    C->>B: Client certificate + proof of private key
    B->>B: Verify client chain using truststore
    B->>B: DN -> Kafka principal
    B->>B: Check ACLs
    B-->>C: Allow request or return authorization error
~~~

The CA does not need to participate online in every handshake once the certificate has been signed and the trust chain is in place. The TLS provider/JVM verifies the signature and chain using configured trust material.

### 1.3. Distinguishing Encryption, Authentication, and Authorization

| Layer | Question answered | Component |
|---|---|---|
| Encryption | Can network traffic be eavesdropped? | TLS cipher and session key |
| Server authentication | Is the client connecting to the right broker? | Broker certificate, client truststore, hostname verification |
| Client authentication | Can the broker identify the client? | Client certificate, broker truststore, mTLS |
| Identity mapping | Which principal does the certificate correspond to? | DN, `ssl.principal.mapping.rules`, `KafkaPrincipalBuilder` |
| Authorization | Does the principal have permission on the topic/group/cluster? | Authorizer and ACLs |

A successful handshake does not prove the client has permission to produce or consume. If the certificate is accepted but ACLs do not permit the operation, Kafka still rejects the request.

## 2. PKI, CAs, and Certificate Chains

mTLS relies on Public Key Infrastructure (PKI). PKI manages issuing, verifying, renewing, and revoking certificates.

### 2.1. What Is a CA?

A Certificate Authority (CA) is an organization or system authorized to sign certificates. A CA has its own public/private key pair:

- The CA private key is used to sign certificates.
- The CA certificate contains the public key and CA identifying information.
- Clients and brokers trust the CA certificate in their truststores.
- Certificates signed by the CA are verified through digital signatures and the chain of trust.

In enterprise environments, a corporate CA or centralized PKI service is typically used. For a lab, you can create a private CA to sign test certificates.

The CA private key holds immense authority. If compromised, an attacker can issue forged certificates accepted by every system trusting that CA. Therefore, the CA private key must be protected with an HSM, restricted access, or a centralized signing workflow; never distribute the CA private key to brokers or applications.

### 2.2. Broker and Client Certificates

Each broker and each client workload should have its own certificate.

| Component | Suggested Subject/CN | SAN / EKU |
|---|---|---|
| Broker 1 | `broker-1` | SAN with DNS `broker-1`; `serverAuth` and `clientAuth` for bidirectional broker communication |
| Broker 2 | `broker-2` | SAN with DNS `broker-2`; `serverAuth` and `clientAuth` when needed |
| Controller | `controller-1` | SAN with controller endpoint; `clientAuth`/`serverAuth` per role |
| Order producer | `orders-producer` | `clientAuth` |
| Billing consumer | `billing-consumer` | `clientAuth` |
| Kafka Connect worker | `connect-worker-1` | `clientAuth` |
| Kafka Streams app | `order-streams` | `clientAuth` |

Do not share one client certificate across all applications. Separate certificates identify individual workloads, enable least-privilege ACLs, allow revoking a compromised client without impacting others, and preserve connection auditability.

### 2.3. Subject and Subject Alternative Name

An X.509 certificate has a subject DN, for example:

~~~text
CN=orders-producer,OU=KafkaClients,O=Example,C=VN
~~~

Kafka can use the DN as the principal. However, the DN is not the broker's hostname.

Hostname verification relies on the Subject Alternative Name (SAN) inside the server certificate. For instance, if a broker is accessed at:

~~~text
broker-1.kafka.example.net
~~~

The broker certificate needs matching SANs:

~~~text
DNS:broker-1.kafka.example.net
DNS:broker-1
IP:10.10.20.11
~~~

If clients connect by IP while the certificate only has DNS SANs, hostname verification can fail. Design `advertised.listeners` and SANs to match the endpoints clients actually use.

### 2.4. Extended Key Usage and Key Usage

Extended Key Usage (EKU) restricts the purposes for which a certificate can be used:

- `serverAuth`: server authentication in TLS.
- `clientAuth`: client authentication in TLS.

Client certificates typically need `clientAuth`. Broker certificates need `serverAuth` when accepting client connections. Brokers also act as TLS clients when connecting to other brokers or controllers; hence certificates used for inter-broker/controller communication may need both `serverAuth` and `clientAuth`.

Key Usage typically includes `digitalSignature`; depending on key type and algorithm, `keyEncipherment` or `keyAgreement` may also be required. Have the PKI issue the proper profile for Kafka instead of modifying extensions after signing.

Kafka may reject the handshake if the CA issues a broker certificate with only `serverAuth` while the broker must also act as a client for internal cluster communication.

### 2.5. Certificate Chain

A certificate signed by an intermediate CA typically needs the intermediate certificate alongside it to build a chain up to the root CA.

~~~text
Root CA
  |
  +-- Intermediate CA
        |
        +-- broker-1 certificate
        |
        +-- orders-producer certificate
~~~

A broker/client keystore needs the private key and the appropriate certificate chain. A truststore needs the CA certificates that party trusts. Missing intermediate certificates can prevent the JVM from building a trust chain even when the leaf certificate is still valid.

## 3. Keystores and Truststores

### 3.1. A Keystore Holds Your Own Identity

A keystore typically holds the broker's or client's private key, corresponding leaf certificate, and certificate chain leading to the CA. The private key must be kept secret. Do not place keystores containing private keys into source control, bake them into public images, or share them across environments.

### 3.2. A Truststore Holds the CAs You Trust

A truststore holds CA certificates or trust anchors used to verify peer certificates.

- The broker truststore holds CAs that sign client certificates.
- The client truststore holds CAs that sign broker certificates.
- The broker truststore for inter-broker traffic holds CAs that sign peer broker certificates.

A truststore does not need the CA's private key. Distribute only public CA certificates.

Note on trust scope: when importing a CA certificate into a truststore, the broker trusts any valid certificate signed by that CA, not just one specific leaf certificate. If different workload groups have different trust levels, use separate CAs or truststores per trust domain, while mapping principals and granting ACLs per workload.

### 3.3. Configuration Table by Party

| Component | Keystore | Truststore |
|---|---|---|
| Kafka broker | Private key + broker certificate chain | CAs signing client certificates and trusted peers |
| Kafka producer | Private key + producer certificate chain | CAs signing broker certificates |
| Kafka consumer | Private key + consumer certificate chain | CAs signing broker certificates |
| Kafka Connect worker | Private key + worker certificate chain | CAs signing broker certificates |
| Kafka Streams app | Private key + application certificate chain | CAs signing broker certificates |

In mTLS, both sides have a keystore and a truststore. The keystore answers "who am I"; the truststore answers "whose certificates do I trust."

### 3.4. JKS, PKCS12, and PEM

| Format | Characteristics |
|---|---|
| JKS | Legacy Java format, still supported |
| PKCS12 | Standard format, well suited for exchanging across tools |
| PEM | Base64 text certificates and private keys; convenient for containers and secrets |

With Kafka 4.4, the default SSL engine factory supports JKS, PKCS12, and PEM. PEM has its own constraints: private keys must be in PKCS#8 format; truststore/keystore passwords are not used as with JKS/PKCS12; encrypted private keys require configuring the corresponding key password.

## 4. TLS Handshake and Certificate Verification

### 4.1. Broker Verifies Client Certificate

The broker needs a truststore containing the CA that signed the client certificate. Upon receiving the client certificate, the TLS stack checks:

- Certificate signature and certificate chain.
- Validity dates (`notBefore`/`notAfter`).
- Whether the CA is in the truststore.
- Whether EKU and Key Usage are appropriate.
- Whether the certificate is valid under the deployed PKI/SSL provider policy.
- Proof of possession confirming the client holds the corresponding private key.

If the client sends no certificate when the broker requires one, or if the certificate is untrusted, the TLS handshake fails before any Kafka request is processed.

### 4.2. Client Verifies Broker Certificate

The client needs a truststore containing the CA that signed the broker certificate. The client must also verify the endpoint's hostname.

Kafka clients default to:

~~~properties
ssl.endpoint.identification.algorithm=https
~~~

Do not set it to an empty string just to bypass hostname errors. If hostname verification fails, inspect the SAN, DNS, `advertised.listeners`, and bootstrap addresses instead of disabling checks.

### 4.3. Expired Certificates and Revoked Certificates

An expired certificate is no longer valid. A revoked certificate may still be within its validity window but has been invalidated by the CA/PKI.

Distinguish:
- Expiration: expired according to `notAfter`.
- Revocation: revoked prior to the expiration date.
- Trust removal: removing a CA from the truststore so certificates under that CA are no longer trusted.
- Key compromise: private key leaked, requiring certificate revocation and key replacement.

How CRL/OCSP checking works depends on Kafka version, JVM, SSL engine factory, and PKI policy. Do not assume merely adding a certificate to a truststore gives you a complete revocation process; verify that revocation checking is enabled and tested.

## 5. Enabling mTLS on a Kafka Broker

### 5.1. Creating an SSL Listener

A Kafka server supports multiple listeners. Each listener has a name, bind address, and security protocol.

~~~properties
listeners=CLIENT://0.0.0.0:9093
advertised.listeners=CLIENT://broker-1.kafka.example.net:9093
listener.security.protocol.map=CLIENT:SSL
inter.broker.listener.name=CLIENT
~~~

Production typically separates listeners for client traffic and broker-to-broker traffic. The configuration above illustrates only a single SSL listener.

### 5.2. Configuring the Broker Keystore and Truststore

Example using PKCS12:

~~~properties
listener.name.client.ssl.keystore.type=PKCS12
listener.name.client.ssl.keystore.location=/etc/kafka/tls/broker-1.p12
listener.name.client.ssl.keystore.password=<BROKER_STORE_PASSWORD>
listener.name.client.ssl.key.password=<BROKER_KEY_PASSWORD>

listener.name.client.ssl.truststore.type=PKCS12
listener.name.client.ssl.truststore.location=/etc/kafka/tls/client-ca.p12
listener.name.client.ssl.truststore.password=<CLIENT_CA_STORE_PASSWORD>

listener.name.client.ssl.client.auth=required
listener.name.client.ssl.enabled.protocols=TLSv1.2,TLSv1.3
~~~

In listener-prefixed configurations, the listener name in the prefix is lowercase: `listener.name.client.ssl.*`.

If there is only a single SSL listener, global `ssl.*` settings may suffice. When there are multiple listeners using different certificates/truststores, per-listener configuration helps separate trust boundaries.

### 5.3. Meaning of `ssl.client.auth`

| Value | Behavior |
|---|---|
| `none` | Does not request a client certificate |
| `requested` | Requests a client certificate but allows the client not to send one |
| `required` | Client must send a valid certificate |

For listeners requiring mTLS, use `required`. `requested` often creates a false sense that mTLS is enforced while misconfigured clients can still connect without a certificate. Use `requested` only when you intentionally need a transitional compatibility mode.

### 5.4. Separating Keystores by Listener

If a broker has client-facing and inter-broker listeners, consider using separate keystores. This reduces the blast radius if the client-facing listener's private key is compromised: that key cannot be used to impersonate a broker on the internal listener.

Separate truststores can also be used per listener to accept only the CAs appropriate for each client group.

## 6. mTLS for Inter-Broker Communication

Brokers communicate with each other for partition replication, metadata synchronization, and cluster operations. If using mTLS, each broker must have a certificate and truststore to authenticate peers.

~~~properties
listeners=CLIENT://0.0.0.0:9093,INTERNAL://0.0.0.0:9094
advertised.listeners=CLIENT://broker-1.kafka.example.net:9093,INTERNAL://broker-1.internal:9094

listener.security.protocol.map=CLIENT:SSL,INTERNAL:SSL
inter.broker.listener.name=INTERNAL

listener.name.client.ssl.client.auth=required
listener.name.internal.ssl.client.auth=required
~~~

Brokers need a certificate for the respective listener and a truststore containing the CA that signed peer certificates. The certificate used on the `INTERNAL` listener must have a SAN matching the broker address verified by peers.

If brokers use different CAs or trust domains, design truststores so all communicating brokers can verify one another. Do not expose the `INTERNAL` listener to client networks; use firewalls, security groups, or network policies to restrict connection sources.

## 7. mTLS in KRaft

KRaft has two internal connection types to distinguish:

- Broker listener: client traffic and inter-broker traffic.
- Controller listener: broker-controller and controller-controller communication.

The controller listener is not an endpoint for regular producers/consumers. Isolate this listener from client networks.

Example of a KRaft combined broker/controller structure:

~~~properties
process.roles=broker,controller
listeners=BROKER://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093

inter.broker.listener.name=BROKER
controller.listener.names=CONTROLLER
controller.quorum.bootstrap.servers=controller-1.kafka.internal:9093,controller-2.kafka.internal:9093,controller-3.kafka.internal:9093

listener.security.protocol.map=BROKER:SSL,CONTROLLER:SSL
listener.name.broker.ssl.client.auth=required
listener.name.controller.ssl.client.auth=required
~~~

This is an illustrative listener structure. You must add appropriate keystores/truststores and certificates for each listener, configured consistently across all nodes according to their roles.

With dedicated brokers and dedicated controllers, brokers still need to know the controller listener and corresponding SSL properties to connect to the controller quorum. Controllers need to configure the listener for incoming broker and peer controller connections.

Certificates used for broker/controller communication may need both `serverAuth` and `clientAuth` because a node can both accept incoming TLS connections and initiate outgoing ones.

## 8. How Does a Client Certificate Become a Kafka Principal?

After TLS authenticates the certificate, Kafka must determine the principal name to enforce ACLs.

### 8.1. Default Uses Distinguished Name

For example, a client certificate has DN:

~~~text
CN=orders-producer,OU=KafkaClients,O=Example,C=VN
~~~

By default, the SSL principal is constructed from the certificate's DN:

~~~text
User:CN=orders-producer,OU=KafkaClients,O=Example,C=VN
~~~

A DN is an X.500 identifier, not a topic name or client ID. Two certificates with different DNs map to different principals.

### 8.2. Mapping DNs Using `ssl.principal.mapping.rules`

DNs are often long and contain many attributes. You can use `ssl.principal.mapping.rules` to transform a DN into a short name.

~~~properties
ssl.principal.mapping.rules=RULE:^CN=([^,]+),OU=KafkaClients.*$/$1/,DEFAULT
~~~

A certificate with DN `CN=orders-producer,OU=KafkaClients,O=Example,C=VN` maps to principal `User:orders-producer`.

Rules are evaluated in order; the first matching rule is used. `DEFAULT` preserves the default mapping if no rule matches.

Do not write a regex based solely on `CN` while ignoring `OU`/`O` if there is a risk of multiple certificate groups sharing the same `CN`. Choose a rule tight enough to prevent two distinct identities from mapping to the same principal.

### 8.3. Custom `KafkaPrincipalBuilder`

For more complex identity needs, you can implement `KafkaPrincipalBuilder` and configure `principal.builder.class`.

A custom builder can use certificate information, SANs, or extensions to construct principals matching internal standards. However, in KRaft, a custom principal must implement `KafkaPrincipalSerde` so principals can be serialized/deserialized when brokers forward requests to controllers.

Only use a custom builder when default mapping rules cannot satisfy the requirement. A buggy custom builder can break authentication for all clients or cause authorization mismatches between brokers and controllers.

## 9. Authentication Does Not Replace ACL Authorization

mTLS confirms the client possesses a certificate signed by a trusted CA. Kafka ACLs determine what operations that principal is permitted to perform.

In KRaft, Kafka's default authorizer is:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
~~~

When the authorizer is enabled, if no matching ACL exists, the request is denied unless the principal is in `super.users`. If no authorizer is configured, authenticated principals may have broad permissions under the cluster's default behavior.

With KRaft, `StandardAuthorizer` configuration must be consistent across all broker and controller nodes. Also ensure broker/controller principals have required cluster permissions or are deliberately declared in `super.users`.

### 9.1. Granting Producer Permissions

~~~bash
bin/kafka-acls.sh \
  --bootstrap-server broker-1.kafka.example.net:9093 \
  --command-config admin-mtls.properties \
  --add \
  --allow-principal User:orders-producer \
  --producer \
  --topic orders
~~~

The convenience option `--producer` creates the permissions needed for a producer under Kafka's ACL model. In production, inspect the generated ACLs and grant only the exact resources/operations needed.

### 9.2. Granting Consumer Permissions

~~~bash
bin/kafka-acls.sh \
  --bootstrap-server broker-1.kafka.example.net:9093 \
  --command-config admin-mtls.properties \
  --add \
  --allow-principal User:billing-consumer \
  --consumer \
  --topic invoices \
  --group billing-service
~~~

A consumer typically needs `READ`/`DESCRIBE` on the topic and `READ` on the consumer group.

### 9.3. Inspecting a Principal's ACLs

~~~bash
bin/kafka-acls.sh \
  --bootstrap-server broker-1.kafka.example.net:9093 \
  --command-config admin-mtls.properties \
  --list \
  --principal User:orders-producer
~~~

If the TLS handshake succeeds but the producer receives `TOPIC_AUTHORIZATION_FAILED`, check principal mapping and topic ACLs. If the consumer receives `GROUP_AUTHORIZATION_FAILED`, check group ACLs.

### 9.4. `super.users`

`super.users` is the list of principals that bypass ACL checks. This is a very broad privilege and must be restricted to brokers/controllers or truly necessary administrative accounts.

~~~properties
super.users=User:broker-admin;User:controller-admin;User:kafka-security-admin
~~~

SSL DN principals can contain commas, so Kafka uses semicolons to separate super users. Do not add every client certificate to this list.

## 10. Configuring mTLS for Java Kafka Producers/Consumers

Clients need two sets of information: a truststore to verify the broker and a keystore to send the client certificate and prove possession of the private key.

Example `client-mtls.properties`:

~~~properties
bootstrap.servers=broker-1.kafka.example.net:9093,broker-2.kafka.example.net:9093
security.protocol=SSL

ssl.truststore.type=PKCS12
ssl.truststore.location=/etc/app/kafka/broker-ca.p12
ssl.truststore.password=<TRUSTSTORE_PASSWORD>

ssl.keystore.type=PKCS12
ssl.keystore.location=/etc/app/kafka/orders-producer.p12
ssl.keystore.password=<KEYSTORE_PASSWORD>
ssl.key.password=<PRIVATE_KEY_PASSWORD>

ssl.endpoint.identification.algorithm=https
ssl.enabled.protocols=TLSv1.2,TLSv1.3
~~~

The same configuration set can be used for producers, consumers, and `AdminClient` if they share the same identity. In production, issue separate certificates per workload and configure each client accordingly.

### 10.1. Java Producer

~~~java
import java.util.Properties;

import org.apache.kafka.clients.CommonClientConfigs;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.config.SslConfigs;

Properties props = new Properties();

props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
          "broker-1.kafka.example.net:9093");
props.put(CommonClientConfigs.SECURITY_PROTOCOL_CONFIG, "SSL");
props.put(SslConfigs.SSL_TRUSTSTORE_TYPE_CONFIG, "PKCS12");
props.put(SslConfigs.SSL_TRUSTSTORE_LOCATION_CONFIG,
          "/etc/app/kafka/broker-ca.p12");
props.put(SslConfigs.SSL_TRUSTSTORE_PASSWORD_CONFIG,
          truststorePassword);
props.put(SslConfigs.SSL_KEYSTORE_TYPE_CONFIG, "PKCS12");
props.put(SslConfigs.SSL_KEYSTORE_LOCATION_CONFIG,
          "/etc/app/kafka/orders-producer.p12");
props.put(SslConfigs.SSL_KEYSTORE_PASSWORD_CONFIG,
          keystorePassword);
props.put(SslConfigs.SSL_KEY_PASSWORD_CONFIG,
          privateKeyPassword);
props.put(SslConfigs.SSL_ENDPOINT_IDENTIFICATION_ALGORITHM_CONFIG,
          "https");
~~~

Do not hardcode passwords into source code. Read secrets from a secret manager, protected environment, or a Kafka `ConfigProvider` suited to the platform.

### 10.2. Java Consumer

~~~java
import java.util.Properties;

import org.apache.kafka.clients.CommonClientConfigs;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.common.config.SslConfigs;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();

props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
          "broker-1.kafka.example.net:9093");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "billing-service");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());

props.put(CommonClientConfigs.SECURITY_PROTOCOL_CONFIG, "SSL");
props.put(SslConfigs.SSL_TRUSTSTORE_TYPE_CONFIG, "PKCS12");
props.put(SslConfigs.SSL_TRUSTSTORE_LOCATION_CONFIG,
          "/etc/app/kafka/broker-ca.p12");
props.put(SslConfigs.SSL_TRUSTSTORE_PASSWORD_CONFIG,
          truststorePassword);
props.put(SslConfigs.SSL_KEYSTORE_TYPE_CONFIG, "PKCS12");
props.put(SslConfigs.SSL_KEYSTORE_LOCATION_CONFIG,
          "/etc/app/kafka/billing-consumer.p12");
props.put(SslConfigs.SSL_KEYSTORE_PASSWORD_CONFIG,
          keystorePassword);
props.put(SslConfigs.SSL_KEY_PASSWORD_CONFIG,
          privateKeyPassword);
~~~

The consumer certificate must map to a principal with `READ` ACLs on the topic and `READ` on the group.

## 11. Configuring mTLS with Spring Boot and Spring Kafka

Spring Kafka uses the Kafka client underneath. Therefore, mTLS configuration uses the same `security.protocol` and `ssl.*` properties.

Example `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - broker-1.kafka.example.net:9093
      - broker-2.kafka.example.net:9093
    properties:
      security.protocol: SSL
      ssl.truststore.type: PKCS12
      ssl.truststore.location: /etc/app/kafka/broker-ca.p12
      ssl.truststore.password: KAFKA_TRUSTSTORE_PASSWORD_FROM_SECRET
      ssl.keystore.type: PKCS12
      ssl.keystore.location: /etc/app/kafka/order-service.p12
      ssl.keystore.password: KAFKA_KEYSTORE_PASSWORD_FROM_SECRET
      ssl.key.password: KAFKA_PRIVATE_KEY_PASSWORD_FROM_SECRET
      ssl.endpoint.identification.algorithm: https
      ssl.enabled.protocols: TLSv1.2,TLSv1.3
~~~

`spring.kafka.properties` applies shared properties to Kafka clients configured by Spring Boot. If producers, consumers, and `AdminClient` require different certificates, configure them separately in the producer/consumer/admin property groups rather than sharing one identity.

Values suffixed with `FROM_SECRET` in the example are placeholders. Inject real passwords from a secret manager or protected property source. Do not place PKCS12 files or private keys inside the `resources` directory bundled in a JAR. Mount certificates from a secret store or secret volume with restricted file permissions.

## 12. Kafka Connect and Kafka Streams Using mTLS

### 12.1. Kafka Connect Worker

A Kafka Connect worker is a Kafka client. The broker connection configuration needs the corresponding truststore and client keystore:

~~~properties
bootstrap.servers=broker-1.kafka.example.net:9093,broker-2.kafka.example.net:9093
security.protocol=SSL

ssl.truststore.type=PKCS12
ssl.truststore.location=/etc/kafka-connect/tls/broker-ca.p12
ssl.truststore.password=<TRUSTSTORE_PASSWORD>

ssl.keystore.type=PKCS12
ssl.keystore.location=/etc/kafka-connect/tls/connect-worker.p12
ssl.keystore.password=<KEYSTORE_PASSWORD>
ssl.key.password=<PRIVATE_KEY_PASSWORD>

ssl.endpoint.identification.algorithm=https
~~~

The worker identity needs ACLs for Connect's internal topics, connector topics, and required resources. If connector tasks create their own Kafka producers/consumers or override client properties, inspect `producer.*` and `consumer.*` prefix settings to ensure they use proper security configs.

mTLS between the Connect worker and Kafka brokers does not automatically secure Kafka Connect's REST API. The REST listener requires separate TLS/authentication if the API is accessed across an untrusted network.

### 12.2. Kafka Streams

Kafka Streams also accepts standard client properties:

~~~properties
application.id=orders-enrichment-v1
bootstrap.servers=broker-1.kafka.example.net:9093

security.protocol=SSL
ssl.truststore.type=PKCS12
ssl.truststore.location=/etc/orders-streams/tls/broker-ca.p12
ssl.truststore.password=<TRUSTSTORE_PASSWORD>

ssl.keystore.type=PKCS12
ssl.keystore.location=/etc/orders-streams/tls/orders-streams.p12
ssl.keystore.password=<KEYSTORE_PASSWORD>
ssl.key.password=<PRIVATE_KEY_PASSWORD>
ssl.endpoint.identification.algorithm=https
~~~

The Streams application principal needs ACLs on input/output topics, the consumer group, and internal changelog/repartition topics. When using exactly-once, it also needs permissions on transactional IDs per the application's configuration.

## 13. Using PEM Directly in Kafka Configuration

Kafka supports PEM for brokers and clients. Example client configuration:

~~~properties
security.protocol=SSL

ssl.keystore.type=PEM
ssl.keystore.certificate.chain=<CLIENT_CERTIFICATE_CHAIN_PEM>
ssl.keystore.key=<CLIENT_PRIVATE_KEY_PEM>

ssl.truststore.type=PEM
ssl.truststore.certificates=<BROKER_CA_CERTIFICATE_PEM>

ssl.endpoint.identification.algorithm=https
~~~

In PEM:

- `ssl.keystore.certificate.chain` holds the PEM-formatted certificate chain.
- `ssl.keystore.key` holds the PEM-formatted private key.
- `ssl.truststore.certificates` holds trusted CA certificates.
- `ssl.keystore.password` and `ssl.truststore.password` are not used as they are with JKS/PKCS12.
- If the private key is encrypted, use `ssl.key.password` as supported by the SSL engine factory.

Configurations containing PEM private keys are still secrets. Do not write these values into Git, logs, shell history, or world-readable configuration files. Use a secret manager/config provider and enforce access controls.

## 14. Certificate Issuance and Provisioning Workflow

A controlled issuance workflow typically includes:

1. The workload generates a private key where it will be used.
2. The workload generates a Certificate Signing Request (CSR) containing the required subject and SANs.
3. The PKI validates the request and signs the CSR according to a certificate profile.
4. The workload receives the certificate and intermediate chain.
5. The certificate is installed into a keystore or secret volume.
6. The CA certificate is installed into peer truststores.
7. The client/broker verifies the chain, SAN, EKU, and expiration.
8. The principal is mapped and ACLs are granted.
9. Connectivity is tested before placing the workload into production.

### 14.1. Creating a Keystore and CSR with `keytool`

~~~bash
keytool -genkeypair \
  -alias orders-producer \
  -keyalg RSA \
  -keysize 3072 \
  -validity 365 \
  -storetype PKCS12 \
  -keystore orders-producer.p12 \
  -dname "CN=orders-producer,OU=KafkaClients,O=Example,C=VN"

keytool -certreq \
  -alias orders-producer \
  -keystore orders-producer.p12 \
  -storetype PKCS12 \
  -file orders-producer.csr
~~~

The CSR is sent to the CA/PKI for signing. When creating a broker certificate, the request must include SANs containing the DNS/IP addresses clients use to connect. When creating a client certificate, require a certificate profile with EKU `clientAuth`.

Example creating a CSR for a broker requiring SANs:

~~~bash
keytool -certreq \
  -alias broker-1 \
  -keystore broker-1.p12 \
  -storetype PKCS12 \
  -file broker-1.csr \
  -ext SAN=DNS:broker-1.kafka.example.net,IP:10.10.20.11
~~~

Do not use self-signed leaf certificates in production when organizational policy requires a centralized CA.

### 14.2. Importing the CA and Signed Certificate

~~~bash
keytool -importcert \
  -alias kafka-root-ca \
  -file kafka-root-ca.crt \
  -keystore orders-producer.p12 \
  -storetype PKCS12

keytool -importcert \
  -alias orders-producer \
  -file orders-producer-signed.crt \
  -keystore orders-producer.p12 \
  -storetype PKCS12
~~~

Ensure the certificate is imported under the exact alias of the private key entry and the chain contains all intermediate CAs. Inspect the result:

~~~bash
keytool -list -v \
  -keystore orders-producer.p12 \
  -storetype PKCS12
~~~

### 14.3. Inspecting Certificates with OpenSSL

~~~bash
openssl x509 \
  -in broker-1.crt \
  -noout \
  -subject \
  -issuer \
  -dates \
  -ext subjectAltName \
  -ext extendedKeyUsage
~~~

Verify the chain:

~~~bash
openssl verify \
  -CAfile root-ca.crt \
  -untrusted intermediate-ca.crt \
  broker-1.crt
~~~

The certificate must be unexpired, have a valid chain, match the endpoint SAN, and carry an EKU appropriate for its role.

## 15. Testing mTLS with Kafka

### 15.1. Testing the TLS Handshake

~~~bash
openssl s_client \
  -connect broker-1.kafka.example.net:9093 \
  -servername broker-1.kafka.example.net \
  -CAfile broker-ca.crt \
  -cert orders-producer.crt \
  -key orders-producer.key \
  -verify_hostname broker-1.kafka.example.net \
  -verify_return_error \
  -showcerts
~~~

This command tests the TLS layer and does not replace testing the Kafka protocol or ACLs.

### 15.2. Testing the Producer

Create `client-mtls.properties` with the producer's truststore and keystore, then run:

~~~bash
bin/kafka-console-producer.sh \
  --bootstrap-server broker-1.kafka.example.net:9093 \
  --topic orders \
  --producer.config client-mtls.properties
~~~

Send a record and confirm the producer receives no authentication/authorization errors.

### 15.3. Testing the Consumer

~~~bash
bin/kafka-console-consumer.sh \
  --bootstrap-server broker-1.kafka.example.net:9093 \
  --topic orders \
  --group orders-consumer-lab \
  --consumer.config consumer-mtls.properties \
  --from-beginning
~~~

If the handshake succeeds but the consumer cannot read, check topic and group ACLs.

### 15.4. Testing Negative Cases

An mTLS test suite must also confirm rejection cases:

- Client sends no certificate.
- Client sends a self-signed certificate not in the truststore.
- Expired certificate.
- Certificate with an inappropriate EKU.
- Client connects using a hostname absent from the SAN.
- Valid certificate whose principal lacks ACLs.
- Valid certificate whose principal mapping produces a different name than expected in ACLs.

Testing only one valid client does not prove the listener is enforcing mTLS.

## 16. Rotating Certificates and CAs

Certificates expire. Rotation must be scheduled before certificates expire.

### 16.1. Rotating a Leaf Certificate with the Same CA

A common workflow:

1. Generate a new key pair.
2. Submit a new CSR to the current CA.
3. Verify SAN, EKU, chain, and expiration.
4. Install the new certificate into the keystore.
5. Update brokers/clients via a rolling process or dynamic broker config if supported.
6. Establish new connections and verify principal/ACLs.
7. Monitor handshake errors and connection churn.
8. Revoke the old certificate once sure no workloads still use it.

Do not reuse the old private key if the rotation is intended to replace a key after a key compromise incident.

### 16.2. Rotating the CA

When changing CAs, do not remove the old CA before peers trust the new CA.

~~~mermaid
flowchart TD
    A["Truststore has only old CA"] --> B["Add new CA, keep old CA"]
    B --> C["Issue and deploy new certificates"]
    C --> D["Verify all clients/brokers use new chain"]
    D --> E["Remove old CA from truststore"]
    E --> F["Monitor connections and auth errors"]
~~~

During the overlap period, truststores contain both the old and new CAs. Once all certificates have transitioned, the old CA can be removed. If the old CA is removed too early, clients that have not yet switched certificates will lose connectivity.

### 16.3. Dynamic Updates on a Kafka Broker

Kafka 4.4 supports updating certain listener keystores and truststores at the broker level without restarting the broker via dynamic broker configuration.

Settings must be prefixed by listener, for example:

~~~text
listener.name.client.ssl.keystore.location
listener.name.client.ssl.keystore.password
listener.name.client.ssl.key.password
listener.name.client.ssl.truststore.location
listener.name.client.ssl.truststore.password
~~~

The new truststore is used to validate new connections. Removing a CA from the truststore can prevent clients using that CA from establishing new connections. Already established TLS connections do not automatically swap certificates simply because the store file was updated.

Update support depends on property type and Kafka version. Check the update mode of each broker config, test on staging, and prepare a rollback plan before modifying production listeners.

### 16.4. Managing Private Keys and Secrets

- Do not commit keystores/private keys to Git.
- Do not copy the CA private key to application hosts.
- Use a secret manager, HSM, or secret volumes.
- Restrict file permissions on private keys.
- Separate certificates across dev/test/staging/prod environments.
- Record owner, serial number, expiry, issuer, and principal mapping.
- Track expiring certificates with monitoring or a PKI inventory.
- Revoke compromised certificates and issue replacements with new keys.

## 17. Combining mTLS with `SASL_SSL`

Kafka supports both TLS client authentication and SASL authentication. Both mechanisms can be combined on a `SASL_SSL` listener.

| Configuration | Encryption | Authentication |
|---|---|---|
| `SSL` + mTLS | TLS | Client certificate |
| `SASL_SSL` | TLS | SASL mechanism |
| `SASL_SSL` + mTLS | TLS | SASL and client certificate |

mTLS fits when an organization already has PKI and wants certificates as workload identities. SASL fits when username/password, SCRAM, Kerberos, or OAuth tokens are needed. Combining both can add an extra check, but it also increases operational, principal mapping, and troubleshooting complexity.

Do not confuse `security.protocol=SSL` with `SASL_SSL`. When using pure mTLS, clients configure `security.protocol=SSL`; when using SASL over TLS, clients use `SASL_SSL` alongside the corresponding SASL properties.

## 18. Common Errors When Deploying mTLS

| Symptom | Common cause | What to check |
|---|---|---|
| `PKIX path building failed` | Truststore missing CA or intermediate | Check truststore and chain |
| `Received fatal alert: certificate_unknown` | Peer does not trust certificate | Check CA, alias, and truststore |
| `bad_certificate` | Wrong certificate purpose, chain, or validity dates | Check EKU, Key Usage, dates |
| `No subject alternative names matching` | SAN does not match connected hostname/IP | Check `advertised.listeners` and SAN |
| `UnrecoverableKeyException` | Wrong store/key password or unreadable key | Check keystore password and key password |
| `Keystore was tampered with, or password was incorrect` | Wrong password or corrupted store file | Check file/secret and store type |
| Client connects but gets authorization failed | Principal lacks ACLs or DN mapping is wrong | Check principal logs and ACLs |
| Client sends no certificate | Client missing keystore config or listener requires mTLS | Check `ssl.keystore.*` |
| Broker-to-broker handshake fails | Broker certificate lacks `clientAuth`/`serverAuth` or peer CA untrusted | Check EKU and inter-broker truststore |
| KRaft controller cannot connect to broker | Controller listener missing SSL config or wrong certificate/CA | Check `controller.listener.names` and listener-prefixed properties |
| Some clients connect, others fail | Inconsistent certificate profiles or CA chains | Inspect each certificate |
| Many connection failures after rotation | Insufficient trust overlap or clients still using old certificates | Check rollout and truststore |
| TLS succeeds but producer cannot write | Missing `WRITE` ACL or wrong principal mapping | Check `TOPIC_AUTHORIZATION_FAILED` |
| Consumer reads topic but fails to join group | Missing group permission or group ID does not match ACL | Check `GROUP_AUTHORIZATION_FAILED` |

### 18.1. Layered Diagnostic Procedure

1. Verify TCP reachability and listener port.
2. Inspect broker certificate, issuer, SAN, and validity dates.
3. Inspect client certificate, issuer, EKU, and validity dates.
4. Inspect truststores on both broker and client.
5. Verify hostname verification.
6. Confirm the TLS handshake succeeds.
7. Confirm the DN maps to the expected principal.
8. Check the principal's ACLs on topics, groups, and transactional IDs.
9. Check the broker/controller listener separately if the issue appears only in a KRaft cluster.
10. Inspect SSL handshake and authorization logs on the broker.

Do not disable hostname verification or set `ssl.client.auth` to `none` to mask errors. Fix the root cause in SANs, chains, truststores, or client identities.

## 19. Lab: Setting Up mTLS for Local Kafka

Goal: configure a broker SSL listener requiring client certificates, connect using console producer/consumer, and verify principal-based ACLs.

### Step 1: Prepare a Lab CA

Use a dedicated lab CA. Create a CA private key and CA certificate using PKI tools or OpenSSL. Never use the lab CA in production.

### Step 2: Generate Broker Key Pair and CSR

Create a PKCS12 keystore for the broker with a SAN containing the hostname clients will access. Submit the CSR to the lab CA to sign with EKU `serverAuth` and the proper certificate chain.

### Step 3: Generate Client Key Pairs and CSRs

Create separate certificates for producer and consumer. Use different subjects so you can test principal mapping and ACLs independently. Request EKU `clientAuth`.

### Step 4: Create Truststores

- Broker truststore contains the CA signing producer/consumer certificates.
- Client truststore contains the CA signing the broker certificate.

Import only the CA public certificate; do not import the CA private key.

### Step 5: Configure the Broker Listener

Enable the SSL listener, configure keystore/truststore, and set:

~~~properties
listener.name.client.ssl.client.auth=required
~~~

Start the broker and verify the listener is listening.

### Step 6: Configure Client Properties

Create producer properties and consumer properties with:

- `security.protocol=SSL`
- `ssl.truststore.*`
- `ssl.keystore.*`
- `ssl.key.password`
- `ssl.endpoint.identification.algorithm=https`

Use separate certificates for each client.

### Step 7: Test the Handshake

Use OpenSSL `s_client` or Kafka console producer/consumer. Attempt connecting without a client certificate; the broker must reject the connection when the listener uses `required`.

### Step 8: Check Principal Mapping

Read broker logs or use ACL tests to confirm the DN maps to the expected principal. If using `ssl.principal.mapping.rules`, test both a certificate matching the rule and one falling back to `DEFAULT`.

### Step 9: Grant ACLs

Grant the producer principal write access to topic `orders`. Grant the consumer principal read access to topic `orders` and group `orders-lab`.

### Step 10: Test Permissions

- Producer with valid certificate and ACL: writes successfully.
- Producer with valid certificate but no ACL: rejected by authorization.
- Client without a certificate: TLS handshake fails.
- Client with a certificate from an untrusted CA: TLS handshake fails.
- Client with a valid certificate but mismatched broker SAN: hostname verification fails.

### Step 11: Practice Certificate Rotation

Issue a new certificate under the same CA. Update the client's keystore and reconnect. Then practice adding a new CA to the truststore, migrating certificates to the new CA, and finally removing the old CA from the truststore.

### Step 12: Record Results

Document certificate serials/subjects, principal mappings, ACLs, handshake results, producer/consumer results, and rotation timing.

## 20. Production Checklist

- [ ] Managed and protected PKI/CA is in place.
- [ ] CA private key is not stored on brokers/clients.
- [ ] Every broker and workload has its own certificate.
- [ ] Broker certificates have SANs matching advertised endpoints.
- [ ] Certificates have EKUs matching their client/server roles.
- [ ] Brokers/clients have complete certificate chains.
- [ ] Keystores contain the node's own private key and certificate.
- [ ] Truststores contain trusted CAs and no private keys.
- [ ] mTLS listeners set `ssl.client.auth=required`.
- [ ] `requested` is not used as a permanent substitute for `required`.
- [ ] Clients keep default hostname verification enabled.
- [ ] TLS 1.2 or higher is used; TLS 1.3 preferred where supported.
- [ ] Client, inter-broker, and controller listeners are properly separated.
- [ ] KRaft controller listener is not exposed to client networks.
- [ ] DN mapping yields stable principals with no unintended collisions.
- [ ] `StandardAuthorizer`/ACLs are configured and tested.
- [ ] Normal workloads are not placed in `super.users`.
- [ ] Producers, consumers, Connect, and Streams have separate certificate identities.
- [ ] Secrets/private keys are externalized with restricted read permissions.
- [ ] Inventory of certificate serials, issuers, owners, and expiry dates exists.
- [ ] Rotation plan exists for leaf certificates and CAs with trust overlap.
- [ ] Revocation procedure exists for compromised certificates.
- [ ] Negative cases and authorization failures have been tested.
- [ ] Inter-broker and KRaft controller connections have been verified.
- [ ] Logging/monitoring exists for handshake failures, expiry, and ACL denials.

## 21. References

- [Apache Kafka 4.4 – Encryption and Authentication using SSL](https://kafka.apache.org/44/security/encryption-and-authentication-using-ssl/)
- [Apache Kafka 4.4 – Security Model](https://kafka.apache.org/44/security/security-model/)
- [Apache Kafka 4.4 – Listener Configuration](https://kafka.apache.org/44/security/listener-configuration/)
- [Apache Kafka 4.4 – Authorization and ACLs](https://kafka.apache.org/44/security/authorization-and-acls/)
- [Apache Kafka 4.4 – Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Java keytool documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/keytool.html)
- [OpenSSL documentation](https://docs.openssl.org/)

mTLS protects Kafka connections by authenticating certificates on both the client and the broker. Implementing it properly requires managing CAs and certificate chains, verifying SANs/EKUs, configuring per-listener keystores/truststores, mapping DNs to principals, and granting per-workload ACLs. Certificate rotation and revocation procedures must be prepared from the start so key replacement does not disrupt producers, consumers, Connect, Streams, or internal KRaft communication.
