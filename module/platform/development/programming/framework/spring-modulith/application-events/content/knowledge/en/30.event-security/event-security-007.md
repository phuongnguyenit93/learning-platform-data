# Encryption in Transit

## Objectives

Application events in Spring Modulith can be handled within the same application or externalized to Kafka, RabbitMQ, HTTP endpoints, and other systems. Once data leaves the process or crosses the network, payloads, metadata, and authentication details can be read or modified if the channel is unprotected.

**Encryption in transit** protects data while moving between publishers, brokers, consumers, Schema Registry, and related services. The foundational mechanism is typically TLS; mutual TLS (mTLS) adds certificate authentication for both client and server. For sensitive data requiring protection across multiple hops, application-layer payload encryption can complement TLS.

After this lesson, you can:

- Identify which network hops in an application event flow require encryption.
- Configure TLS and mTLS for Kafka, RabbitMQ, HTTP, and Schema Registry.
- Distinguish encryption, identity authentication, and access authorization.
- Manage trust stores, client certificates, secrets, and certificate lifecycles.
- Understand the limitations of hop-by-hop TLS and when end-to-end payload encryption is needed.
- Test, observe, and operate secure connections for event integrations.

## 1. Identifying Data Flows to Protect

Within a single Spring application context, `ApplicationEventPublisher` dispatches events to in-process listeners. Because this flow does not cross the network, TLS does not apply directly between publisher and listener. However, subsequent steps may traverse the network:

- Events externalized from the application to Kafka or RabbitMQ.
- Consumers in another application reading messages from the broker.
- Adapters calling HTTP webhooks or REST APIs of external systems.
- Producers/consumers connecting to Schema Registry to register or fetch schemas.
- The Event Publication Registry, outbox, or inbox persisting data to a database on another host.
- Key management services (KMS), secret managers, or tracing systems receiving related metadata.

Each connection must be treated as a separate hop. Enabling TLS for Kafka connections does not automatically protect connections to Schema Registry, databases, or HTTP callbacks.

```mermaid
flowchart LR
    A[Business module] --> B[Application event]
    B --> C[Spring Modulith externalization]
    C -->|TLS| D[Kafka / RabbitMQ]
    D -->|TLS| E[Remote consumer adapter]
    E --> F[Consumer module]
    C -->|TLS| G[Schema Registry]
    B --> H[Event Publication Registry]
    H -->|TLS if DB is remote| I[(Database)]
    E -->|HTTPS / mTLS| J[External API]
```

### Mapping Connections

Before configuring, inventory each hop:

| Hop | Data in Transit | Common Protection Mechanisms |
| --- | --- | --- |
| Application to Kafka | Key, value, headers, credentials | TLS; mTLS or SASL over TLS; topic ACLs. |
| Application to RabbitMQ | Message, routing metadata, credentials | AMQPS/TLS; mTLS or broker authentication; vhost/exchange/queue permissions. |
| Application to Schema Registry | Schema, subject, schema ID, credentials | HTTPS/TLS and authentication/authorization. |
| Consumer to HTTP service | Event payload or command | HTTPS; mTLS when mutual authentication is needed. |
| Application to database | Publication/inbox/outbox and event data | TLS for remote database connections; least-privilege database roles. |
| Application to KMS/secret manager | Requests to retrieve or decrypt keys | TLS, workload identity, and key/purpose-scoped permissions. |

Flow diagrams should also indicate where TLS terminates. If a load balancer or proxy terminates TLS and forwards plain internal HTTP, downstream hops can still be eavesdropped. Explicitly define trust boundaries and re-encrypt across every hop needing protection.

## 2. What Does TLS Protect?

TLS creates an encrypted channel between two connection endpoints. When configured with proper certificate verification, TLS provides:

- **Confidentiality:** intermediaries cannot read network traffic simply by sniffing packets.
- **Integrity:** tampering with data in transit is detected.
- **Server authentication:** the client verifies the server's certificate and identity against the trust chain and hostname.
- **Optional client authentication:** with mTLS, the server also requires the client to present a valid certificate.

TLS does not decide which topics a client may publish to or which queues it may consume from. That is the role of authorization mechanisms like Kafka ACLs, RabbitMQ permissions, or API scopes. TLS also does not protect data after an endpoint decrypts it, does not stop applications from logging payloads, and does not encrypt data at rest in databases or brokers.

### TLS and mTLS

| Mechanism | Authentication | Use Cases |
| --- | --- | --- |
| One-way TLS | Client authenticates server via server certificate. | Connecting to brokers/APIs where client identity is authenticated by another mechanism. |
| mTLS | Client authenticates server; server also authenticates client via client certificate. | Service-to-service connections needing workload identity at both ends. |
| SASL over TLS | TLS protects the channel; SASL authenticates the client per supported mechanism. | Kafka requiring username/password, SCRAM, or other SASL mechanisms over an encrypted channel. |

mTLS and SASL address different authentication layers. You can use mTLS to authenticate workloads and ACLs to restrict permissions, or SASL over TLS per platform policy. Never send SASL credentials over plaintext connections.

### Protocol Versions

Prefer TLS 1.2 or TLS 1.3 depending on broker, client, runtime capabilities, and organizational policy; prefer TLS 1.3 when the entire stack supports it. Disable SSL and deprecated legacy TLS versions. Enable only cipher suites supported by the platform and approved by your organization.

Never downgrade protocols or disable certificate verification merely to make a connection work. When handshakes fail, inspect the trust chain, hostname, certificate expiration, protocol, and configuration at both endpoints.

## 3. TLS for Kafka in Spring Applications

When Spring Modulith externalizes application events to Kafka, the integration adapter uses the Kafka client to connect to the broker. TLS is configured on the Kafka client/container; the `@Externalized` annotation only marks an event for externalization and does not automatically enable network encryption.

### TLS Connections with Server Authentication

Example Spring Boot YAML configuration for a Kafka client using a trust store:

```yaml
spring:
  kafka:
    bootstrap-servers: kafka.internal.example:9093
    properties:
      security.protocol: SSL
      ssl.endpoint.identification.algorithm: https
    ssl:
      trust-store-location: file:/run/secrets/kafka-truststore.p12
      trust-store-password: ${KAFKA_TRUSTSTORE_PASSWORD}
      trust-store-type: PKCS12
```

The trust store holds the CA or trusted certificates the client uses to verify the broker. `ssl.endpoint.identification.algorithm=https` enables hostname verification per Kafka client configuration; do not set it to an empty value to bypass server name checks. The hostname used to connect must match a SAN in the broker certificate.

### mTLS with Client Certificates

When the broker requires a client certificate, add a key store containing the application's private key and certificate chain:

```yaml
spring:
  kafka:
    bootstrap-servers: kafka.internal.example:9093
    properties:
      security.protocol: SSL
      ssl.endpoint.identification.algorithm: https
    ssl:
      trust-store-location: file:/run/secrets/kafka-truststore.p12
      trust-store-password: ${KAFKA_TRUSTSTORE_PASSWORD}
      trust-store-type: PKCS12
      key-store-location: file:/run/secrets/app-client.p12
      key-store-password: ${KAFKA_KEYSTORE_PASSWORD}
      key-store-type: PKCS12
      key-password: ${KAFKA_KEY_PASSWORD}
```

Exact property names may vary across Spring Boot and Kafka client versions. Verify against the configuration metadata of your project's version. Store files should be mounted from secret volumes or supplied via a secret manager; never commit keystores/passwords to source control or container images.

### SASL over TLS

If Kafka uses SASL/SCRAM, set the protocol to `SASL_SSL` so SASL authentication runs inside the TLS channel:

```yaml
spring:
  kafka:
    bootstrap-servers: kafka.internal.example:9094
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: ${KAFKA_SASL_JAAS_CONFIG}
      ssl.endpoint.identification.algorithm: https
    ssl:
      trust-store-location: file:/run/secrets/kafka-truststore.p12
      trust-store-password: ${KAFKA_TRUSTSTORE_PASSWORD}
      trust-store-type: PKCS12
```

`KAFKA_SASL_JAAS_CONFIG` must be supplied from a secret manager or secure deployment environment. Avoid placing usernames/passwords directly in YAML, startup logs, or observable command lines. The mechanism must match the broker configuration; the example above applies only when the cluster enables SCRAM-SHA-512.

### Producer and Consumer Configuration

Spring Boot commonly shares Kafka client properties across producers, consumers, and admin clients. In systems with multiple clusters or differing trust identities, configure each client factory separately instead of assuming every connection shares the same trust store or credentials. Verify that both actual producers and consumers connect over the secure protocol; configuring one client does not prove the other is protected.

## 4. TLS for RabbitMQ and HTTP Adapters

### RabbitMQ over AMQPS

RabbitMQ supports TLS listeners, typically on the AMQPS port. Spring Boot applications can enable SSL for the Rabbit client and configure trust stores and client key stores per broker policy.

Conceptual configuration example:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    ssl:
      enabled: true
      algorithm: TLSv1.3
      validate-server-certificate: true
      verify-hostname: true
      trust-store: file:/run/secrets/rabbit-truststore.p12
      trust-store-password: ${RABBIT_TRUSTSTORE_PASSWORD}
      key-store: file:/run/secrets/app-client.p12
      key-store-password: ${RABBIT_KEYSTORE_PASSWORD}
```

Supported properties and mTLS capabilities depend on Spring Boot, Spring AMQP, and RabbitMQ configuration. Verify supported properties in your actual version. The broker must enable a TLS listener, install a valid certificate chain, and require client certificates if mTLS is desired. Confirm that hostname verification remains enabled.

TLS does not replace RabbitMQ authentication and authorization. Use dedicated users/service identities per application and restrict vhosts, exchanges, queues, and routing keys as needed.

### HTTPS for Webhooks or REST Endpoints

If events are delivered over HTTP, always use HTTPS. Clients must verify the server's certificate chain and hostname. With mTLS, the client presents its own certificate and the server validates the client certificate against trusted CAs.

When configuring a Java HTTP client, use an SSL context and trust material managed by the runtime or secret provider; avoid creating a trust manager that accepts all certificates. In production, never use `trust-all` settings or disable hostname verification to silence certificate errors.

If TLS terminates at an API gateway, the gateway must authenticate clients per policy; the hop from the gateway to internal services must also be protected whenever crossing networks or trust boundaries. Never assume an internal network is inherently safe.

## 5. Protecting Connections to Schema Registry and Databases

Kafka producers and consumers may connect to the broker over TLS while still reaching Schema Registry over plain HTTP if the endpoint is misconfigured. When using a remote registry, configure an HTTPS URL and dedicated trust/authentication settings. Registry credentials do not need to match Kafka broker credentials; grant least privilege per service.

The Event Publication Registry persists publication state in a database. If the database resides on another host, configure TLS in the JDBC/database driver and verify the server certificate according to database policy. An outbox or inbox holding event payloads or metadata must also be protected while in transit to the database. Broker TLS does not cover database connections.

KMS and secret managers are also network endpoints. When applications fetch payload encryption keys, connections and workload identities to the KMS must be protected. Never retrieve secret keys over unauthenticated endpoints or cache them longer than policy allows.

## 6. Hop-by-Hop TLS and End-to-End Payload Encryption

TLS typically protects individual connections between two endpoints. For example, a producer encrypts when sending to Kafka; the broker decrypts upon receipt and stores the message; the consumer establishes TLS again when reading. The broker and authorized broker components can still access plaintext messages.

If security requirements forbid brokers, proxies, or certain operators from reading contents, encrypt payloads at the application layer before publishing so only target consumers can decrypt. This is end-to-end payload encryption, which complements TLS rather than replacing it.

### Payload Encryption via Envelope Encryption

A common implementation is envelope encryption:

1. The producer requests the KMS to generate or issue a data encryption key (DEK).
2. The producer uses the DEK to encrypt the payload with an AEAD algorithm such as AES-GCM.
3. The DEK is encrypted (wrapped) with a key encryption key (KEK) managed by the KMS.
4. The message carries the ciphertext, nonce/IV, authentication tag, key ID, and wrapped DEK.
5. An authorized consumer asks the KMS to unwrap the DEK, then decrypts and verifies the authentication tag.

Conceptual envelope:

```json
{
  "encryptionVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyId": "kms://events/order-payload-key/v3",
  "wrappedDataKey": "base64:...",
  "nonce": "base64:...",
  "ciphertext": "base64:...",
  "authTag": "base64:..."
}
```

This is an illustrative structure, not a standard wire format. Use vetted cryptographic libraries and organization-approved KMS services; never design custom algorithms, never reuse a nonce with the same key in AES-GCM, and never store plaintext DEKs in messages or logs.

### Limitations to Understand

- Metadata outside the ciphertext—such as topic, partition, key, message size, timestamp, and some headers—remains observable.
- Consumers need the envelope schema/version and a way to resolve the key ID.
- Searching or filtering on encrypted fields becomes difficult or impossible directly at the broker.
- Every consumer needs decryption rights; granting overly broad access defeats the end-to-end goal.
- Historical replay requires retaining older key versions or running a re-encryption workflow.
- Payload encryption does not authenticate the sender without an appropriate identity/signature mechanism; AEAD authenticates ciphertext and associated data only within the key's scope.

Encrypt only fields that truly require protection if consumers still depend on routing metadata. When using field-level encryption, clearly define version, key ID, nonce, tag, and key-rotation rules.

## 7. Managing Certificates, Trust Stores, and Secrets

TLS is only as secure as the management of certificates and private keys.

### Trust Stores and Key Stores

- **Trust stores** hold the CAs/certificates a client trusts to verify server or client certificates.
- **Key stores** hold the application's own private key and certificate chain when the client must prove its identity, such as in mTLS.
- **Private keys** must be protected from unauthorized users; restrict file permissions, volume mounts, and process access.
- **Certificate chains** must include complete intermediate CAs per server/client configuration; avoid installing only the leaf certificate when trust verification requires intermediates.

Avoid trust stores packed with unnecessary public or internal CAs. Trust anchors should be scoped to the environment and service. Certificate SANs must include the actual hostname clients use to connect.

### Certificate Lifecycle and Rotation

Certificate rotation workflows should include an overlap window to avoid outages:

1. Issue the new certificate and verify subject/SAN, EKU, chain, and expiration.
2. Update trust stores on receiving sides to trust the new CA/certificate while the old certificate remains valid.
3. Roll out new client/server certificates in a compatible order.
4. Verify handshakes, hostnames, and access permissions across all instances.
5. Monitor connections and remove old trust entries once no clients use them.
6. Revoke compromised or invalid certificates per PKI procedures.

Set alerts ahead of expiration dates. In multi-instance workloads, track which instances still use old certificates. Never wait until expiration to rotate; simultaneous failures can halt publishing/consuming and accumulate backlogs.

### Secret Management

- Fetch passwords and key material from a secret manager or platform secret volume.
- Never commit secrets, sample files with real values, Docker images, or logs to Git.
- Never pass passwords via command-line arguments where they may appear in process listings.
- Separate credentials by service and environment; rotate periodically or upon signs of compromise.
- Restrict read permissions on keystore files and permissions to invoke KMS.
- Never share a single client certificate/private key across multiple applications when distinct identities can be issued.

## 8. Authentication, Authorization, and Network Controls

Encryption is only one layer in protecting event transport. Systems must combine:

| Layer | Question Answered | Example Controls |
| --- | --- | --- |
| Encryption | Who can read data in transit? | TLS/mTLS, payload encryption. |
| Authentication | Which workload is connecting? | Client certificates, SASL/SCRAM, service identities, OAuth client credentials. |
| Authorization | What is the workload allowed to do? | Kafka ACLs, RabbitMQ vhosts/permissions, API scopes, database grants. |
| Network isolation | From where to where can connections travel? | Private endpoints, firewalls, security groups, network policies. |
| Audit | Who connected and what did they do? | Broker audit logs, identities, topic/queue access logs. |

Create separate identities for producers, consumers, and administrative services. Producers only need topic write permissions; consumers only need read permissions on corresponding topics/groups; schema management services only need permissions for required subjects. Never use a shared admin account across all applications.

## 9. Observing and Troubleshooting TLS

Misconfigured TLS typically manifests as handshake failures, connection timeouts, or certificate verification errors. Collect enough signals to distinguish network errors, trust errors, and identity errors.

Monitor:

- Connection/handshake success and failure rates per broker/endpoint.
- Expired certificate, unknown CA, hostname mismatch, and rejected client certificate errors.
- Remaining time before certificates expire.
- Producer/consumer connections, reconnect counts, and disconnection durations.
- Consumer lag, incomplete publications, and outbox backlogs when the broker is unreachable.
- Access errors to Schema Registry, databases, and KMS broken down by endpoint.

Error logs should record logical endpoint, client identity, error category, and correlation ID where appropriate; never log private keys, passwords, tokens, plaintext payloads, or full TLS secrets. Do not enable overly verbose TLS debug logging in production, as logs may capture sensitive data and generate high log volumes.

### Handshake Failure Investigation Checklist

1. Confirm hostname and port target the proper TLS endpoint.
2. Verify the server certificate is unexpired, its SAN matches the hostname, and the chain is complete.
3. Verify the client trust store contains the required CA and the file/password are readable.
4. When using mTLS, inspect the client certificate, private key, EKU, and CA trusted by the server.
5. Verify both sides share overlapping TLS protocol versions and cipher suites.
6. Check whether proxies/load balancers terminate TLS or require client certificates at an intermediate hop.
7. Check SASL/authentication and ACLs after the TLS handshake succeeds.
8. Check system time and clock skew if certificate validity checks fail.

Never "fix" issues by disabling hostname verification, trusting all certificates, or falling back to plaintext. Fix the trust chain, SAN, credentials, or listener configuration at the root cause.

## 10. Testing Encryption in Transit

Tests must prove connections are encrypted and endpoints verify identities properly. Essential test cases include:

| Scenario | What to Verify |
| --- | --- |
| Client connects to broker with valid TLS | Handshake succeeds; producer/consumer operate normally. |
| Server certificate signed by untrusted CA | Client rejects the connection. |
| Hostname does not match SAN | Client rejects the connection when hostname verification is enabled. |
| Expired certificate | Connection is rejected and alerts fire. |
| mTLS missing client certificate | Server rejects client per policy. |
| Client certificate not signed by trusted CA | Server rejects handshake. |
| Wrong SASL credentials over SASL_SSL | TLS may succeed, yet authentication fails. |
| ACL forbids publish/consume | Connection authenticates, yet operations are denied. |
| Schema Registry without TLS or wrong CA | Producer/consumer cannot use endpoint per policy. |
| Temporary broker outage | Client reconnects; publications/messages resume per configured reliability mechanism. |
| Certificate rotation | Old and new clients transition during overlap without unplanned disconnections. |

Integration tests can use a TLS-configured broker/container with dedicated test certificates. Never use production certificates or real private keys in tests. Negative-path tests are critical: if connections still succeed with a wrong server certificate or mismatched hostname, verification is being bypassed.

With Spring Modulith, verify that externalized events actually travel through the TLS-configured Kafka client; verify listener/publication states when the broker is unavailable and after connectivity recovers. The Event Publication Registry tracks publications, but does not prove TLS is enabled. Inspect configuration and handshakes at the transport layer.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling TLS only for Kafka, forgetting Schema Registry | Schemas and credentials may traverse plain HTTP. | Configure dedicated HTTPS/trust/auth for the registry. |
| Disabling hostname verification to avoid certificate errors | Clients can connect to rogue servers with mismatched certificates. | Fix the SAN or DNS endpoint and enable hostname verification. |
| Using trust-all certificates | Clients accept untrusted servers. | Install the proper CA in the trust store. |
| Confusing TLS with authorization | Encrypted workloads can still access overly broad topics/queues. | Enforce separate ACLs/permissions/scopes. |
| Sharing credentials across all services | Hard to revoke and attribute access during incidents. | Issue separate workload identities with least privilege. |
| Storing passwords/keystores in Git | Secrets remain exposed across history and artifacts. | Use secret managers, secret volumes, and rotation workflows. |
| Encrypting one hop then sending internal plaintext | Data can be sniffed downstream after TLS termination. | Encrypt every hop across trust boundaries; consider payload encryption. |
| Failing to monitor certificate expiration | Brokers/clients lose connectivity abruptly upon expiration. | Set pre-expiry metrics/alerts and rotate with overlap. |
| Using payload encryption without key versioning | Consumers cannot decrypt historical messages after key rotation. | Retain required key versions and establish re-encryption/retention workflows. |

## 12. Implementation Workflow

When securing event communication in a Spring Modulith application:

1. Map every network hop: broker, Schema Registry, HTTP, database, and KMS.
2. Enable TLS 1.2/1.3 per policy; verify certificate chains and hostnames on all clients.
3. Choose mTLS or SASL/OAuth appropriately for workload authentication; configure separate ACLs/permissions.
4. Configure Kafka/RabbitMQ clients and HTTPS endpoints using securely provisioned trust/key material.
5. Protect database, Schema Registry, and secret manager connections independently of the broker.
6. Identify TLS termination points and re-encrypt across hops crossing trust boundaries.
7. If brokers must not read payloads, design envelope encryption with KMS, explicit key IDs, and versioning.
8. Manage certificates, secrets, rotation, expiry alerts, and revocation procedures.
9. Test valid handshakes as well as invalid certificate/hostname/authentication scenarios.
10. Monitor TLS failures alongside consumer lag, publication backlogs, and externalization errors.

Encryption in transit protects events as they travel between components. Combining proper TLS/mTLS, least-privilege authentication and authorization, lifecycle-managed certificates, and negative-path testing enables a Spring Modulith application to externalize application events across the network while preserving data confidentiality and integrity.
