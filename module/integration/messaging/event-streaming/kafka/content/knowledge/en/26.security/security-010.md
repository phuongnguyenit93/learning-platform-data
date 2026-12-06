# Managing Secrets, Rotating Certificates, and Credentials

## Objectives

A secure Kafka cluster must protect the identities of brokers, controllers, applications, and operators. SASL passwords, private keys, client certificates, truststores, OAuth client secrets, and tokens are all sensitive assets. Simply turning on TLS or SASL is not enough: the system must also store secrets safely, grant scoped permissions, rotate them before expiration, and revoke them quickly upon signs of compromise.

This lesson focuses on the secret and credential lifecycle in Kafka: where to store them, how to deliver them to brokers/clients, how to rotate SCRAM passwords and TLS certificates, and how to verify and troubleshoot after changes.

After this lesson, you can:

- Distinguish transport encryption, authentication, and authorization.
- Classify secrets, certificates, private keys, tokens, and trust anchors.
- Store secrets using a secret manager or controlled file mounts.
- Configure TLS, mTLS, and SASL/SCRAM for Kafka clients.
- Manage SCRAM credentials in KRaft and rotate them without downtime using a new principal.
- Rotate CAs, broker certificates, and client certificates with a trust overlap strategy.
- Use Kafka Connect `ConfigProvider` to reference external secrets.
- Inspect ACLs, certificate chains, SANs, certificate expirations, and connection status.
- Build a runbook for revoking compromised credentials.

## 1. Four Protection Layers to Distinguish

Kafka security spans multiple layers, each answering a different question:

| Layer | Question | Typical mechanisms |
|---|---|---|
| Encryption in transit | Can data be read on the wire? | TLS |
| Authentication | What identity does the connection carry? | TLS client certificate, SASL/SCRAM, SASL/OAUTHBEARER, Kerberos |
| Authorization | What is that identity allowed to do? | Kafka ACLs, `StandardAuthorizer` |
| Secret lifecycle | How are credentials stored, issued, rotated, and revoked? | Secret manager, certificate authority, automation, audit |

For instance, a producer connecting with SASL/SCRAM over TLS:

- TLS encrypts the connection and verifies the broker's certificate.
- SCRAM authenticates the producer's username/password.
- ACLs decide whether the producer may write to the topic.
- A secret manager supplies the password and supports versioned password updates.

Enabling SASL without configuring an authorizer lets brokers authenticate identities without restricting what those identities can access. Enabling TLS without requiring client certificates or SASL may only authenticate the server and encrypt transit; clients lack distinct identities for authorization.

### 1.1. Which Secrets Need Management?

| Data type | Examples | Impact if compromised |
|---|---|---|
| Password | SCRAM password, SASL/PLAIN password | Others can log in as that principal |
| Private key | Broker TLS key, client mTLS key, OAuth signing key | Can impersonate broker or client depending on certificate/identity |
| Keystore password | Password protecting JKS/PKCS12 | Can open keystore if the corresponding file is obtained |
| Truststore | CA certificates | CA certificates themselves are public; altering trust anchors can widen trusted parties |
| OAuth client secret | Client credentials secret | Can obtain tokens with the client's permissions |
| Access token | OAuth bearer token | Can access resources while the token remains valid |
| JAAS config | Username/password or keytab path | Can expose credentials and auth configuration |
| Admin credential | Cluster administration account | Can modify ACLs, topics, users, and broker configs |

Not every security file is secret. CA certificates and truststores usually contain public certificates, though their integrity must still be protected so attackers cannot add untrusted CAs. Private keys, passwords, and tokens must remain strictly confidential.

## 2. Secret Management Principles

### 2.1. Never Store Secrets in Source Code

Never commit the following to Git:

- Passwords in `application.properties`, `server.properties`, or connector files.
- Private keys or keystores protected by weak passwords or stored alongside their passwords.
- OAuth client secrets, bearer tokens, API keys.
- JAAS files containing real passwords.
- Configuration dump files with rendered secrets.

Never place secrets in Docker images, logs, metric labels, command-line arguments, tickets, chat messages, or screenshots. Removing a secret in a new commit does not erase it from Git history; if exposed, rotate/revoke immediately.

### 2.2. Prefer a Secret Manager or Controlled File Mount

Applications can obtain secrets from:

- A centralized secret manager such as Vault or a cloud secret manager.
- Kubernetes `Secret` mounted into containers via a read-only volume.
- Files updated by an agent/sidecar with minimal access permissions.
- Environment variables injected at runtime when the deployment platform enforces proper controls.

Choose a mechanism based on your environment and refresh needs. Environment variables are convenient for containers but hard to update inside running processes and can surface in dumps/process diagnostics. File mounts allow an agent to swap files, though the application still needs a reload or restart mechanism to pick up new values.

Do not treat `ConfigMap` or plain config files as secret stores. In Kubernetes, restrict RBAC permissions to read `Secret` objects, enable etcd encryption at rest per platform standards, mount secrets only into containers that need them, and avoid baking secrets into image layers.

### 2.3. Least Privilege and Identity Separation

Each application should have its own principal, for example:

~~~text
svc-order-producer
svc-inventory-consumer
svc-payment-consumer
svc-kafka-connect
svc-kafka-streams
ops-kafka-admin
~~~

Do not share an admin account across producers, consumers, Connect, and Streams. When a service is compromised, per-workload principals limit the scope of ACLs that must be revoked.

Every secret needs:

- An accountable owner.
- Purpose and consuming services.
- Storage location and access permissions.
- Creation date, expiration date, or rotation schedule.
- Current version and rollback procedure.
- Audit trail for reads, creations, rotations, and revocations.

### 2.4. Do Not Confuse Rotation with Restart

Changing a secret in a secret manager does not automatically update credentials inside every running Kafka client. An already initialized producer/consumer typically retains its authentication configuration for the lifetime of that instance. Design a reload mechanism or rolling restart/client recreation to pick up new credentials.

Similarly, replacing a certificate file on disk does not make already open TLS connections immediately switch certificates. Changes generally take effect for new connections once the broker/client reloads configuration or restarts.

## 3. TLS, Keystores, and Truststores

TLS provides transport encryption and certificate authentication. Key concepts to distinguish:

| Component | Contents |
|---|---|
| Private key | Secret key used to prove identity or sign |
| Certificate | Public key along with identity, validity dates, and CA signature |
| Certificate chain | Leaf certificate and intermediate CAs leading to a trust anchor |
| Keystore | Stores the node/client's own private key and certificate chain |
| Truststore | Stores CA certificates trusted when verifying peers |
| CA | Certificate Authority that signs and issues certificates |
| SAN | Subject Alternative Name containing DNS/IP identities represented by the certificate |

Brokers use keystores to prove server identity. Clients use truststores to verify broker certificates. When mutual TLS (mTLS) is enabled, brokers also validate client certificates; brokers must then trust the CA that signed client certificates.

### 3.1. TLS Server Authentication

Clients verify the broker's certificate and encrypt the connection. Example client configuration:

~~~properties
security.protocol=SSL
ssl.truststore.location=/run/secrets/kafka/cluster-truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=<INJECTED_AT_RUNTIME>
ssl.endpoint.identification.algorithm=https
ssl.enabled.protocols=TLSv1.2,TLSv1.3
~~~

`ssl.endpoint.identification.algorithm=https` enables hostname verification. This has been the default for Kafka clients since Kafka 2.0; keep hostname verification enabled so certificates must match the DNS/IP the client connects to. Never disable it with an empty string just to bypass SAN errors.

Broker certificates need SANs matching hostnames/IPs published in `advertised.listeners`. If a client connects to `broker-1.kafka.internal`, the SAN must include that DNS name. If a client connects by IP, the SAN must include that IP.

### 3.2. mTLS

With mTLS, the client also has a keystore containing its private key and certificate:

~~~properties
security.protocol=SSL
ssl.truststore.location=/run/secrets/kafka/cluster-truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=<INJECTED_AT_RUNTIME>

ssl.keystore.location=/run/secrets/kafka/client-identity.p12
ssl.keystore.type=PKCS12
ssl.keystore.password=<INJECTED_AT_RUNTIME>
ssl.key.password=<INJECTED_AT_RUNTIME>
~~~

On the broker listener, set `ssl.client.auth=required` to mandate a trusted client certificate. If using separate listeners, configure via `listener.name.<listener>.ssl.client.auth`. Kafka recommends avoiding `requested`, because clients without certificates can still connect, creating a false impression that mTLS is enforced.

Brokers need a truststore containing the CA signing client certificates. Inside a cluster, broker certificates must also be valid for both `serverAuth` and `clientAuth` if brokers act as both server and client during inter-broker communication.

### 3.3. Broker TLS Configuration

Illustrative broker configuration:

~~~properties
listeners=INTERNAL://:9093,EXTERNAL://:9094
advertised.listeners=INTERNAL://broker-1.kafka.internal:9093,EXTERNAL://broker-1.example.net:9094
listener.security.protocol.map=INTERNAL:SASL_SSL,EXTERNAL:SASL_SSL
inter.broker.listener.name=INTERNAL

listener.name.external.ssl.keystore.location=/run/secrets/kafka/broker-external.p12
listener.name.external.ssl.keystore.type=PKCS12
listener.name.external.ssl.keystore.password=<INJECTED_AT_RUNTIME>
listener.name.external.ssl.key.password=<INJECTED_AT_RUNTIME>
listener.name.external.ssl.truststore.location=/run/secrets/kafka/client-ca.p12
listener.name.external.ssl.truststore.type=PKCS12
listener.name.external.ssl.truststore.password=<INJECTED_AT_RUNTIME>
listener.name.external.ssl.client.auth=required

ssl.enabled.protocols=TLSv1.2,TLSv1.3
~~~

This is an example listener configuration, not a complete production file. You must separately configure SASL mechanisms/JAAS per listener, the inter-broker protocol, the KRaft controller listener, and all actual cluster listeners.

Kafka supports JKS, PKCS12, and PEM with the modern default SSL engine factory. With PEM, the private key goes into `ssl.keystore.key`, the certificate chain into `ssl.keystore.certificate.chain`, and CA certificates into `ssl.truststore.certificates`. `ssl.keystore.password` and `ssl.truststore.password` are not used for PEM; if the PEM private key is encrypted, use `ssl.key.password`.

With JKS/PKCS12, `ssl.keystore.password` opens the keystore while `ssl.key.password` unlocks the private key. The two values may be identical or different. Do not assume rotating one password rotates the certificate itself.

## 4. SASL and Credentials

SASL authenticates principals through mechanisms enabled on the listener. Common Kafka mechanisms:

| Mechanism | Authentication method | Notes |
|---|---|---|
| `PLAIN` | Username/password | Use only over TLS to protect passwords in transit |
| `SCRAM-SHA-256` / `SCRAM-SHA-512` | Challenge-response using salted verifiers | Should pair with TLS; well suited to service accounts |
| `OAUTHBEARER` | OAuth bearer token/JWT | Use short-lived tokens, accurate issuer/audience, and production refresh |
| `GSSAPI` (Kerberos) | Ticket/keytab | Suited to Kerberos/KDC environments |

Example client using SCRAM over TLS:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="svc-orders-v2" password="<INJECTED_AT_RUNTIME>";

ssl.truststore.location=/run/secrets/kafka/cluster-truststore.p12
ssl.truststore.type=PKCS12
ssl.truststore.password=<INJECTED_AT_RUNTIME>
ssl.endpoint.identification.algorithm=https
~~~

Strings like `INJECTED_AT_RUNTIME` are example placeholders. Kafka clients do not automatically expand arbitrary `ENV_VAR` syntax or placeholders inside properties files. Applications or deployment platforms must retrieve secrets from a secret manager and construct `Properties` before creating Producers/Consumers. Never log rendered `Properties`.

### 4.1. SCRAM in KRaft

In KRaft, Kafka's default implementation stores SCRAM credentials in the metadata log. Brokers do not store raw passwords; they store salted credential material such as salt, iteration count, `StoredKey`, and `ServerKey`.

Kafka supports `SCRAM-SHA-256` and `SCRAM-SHA-512`. Initial credentials can be created via `kafka-storage.sh` when formatting storage, or created/updated dynamically via `kafka-configs.sh` once the cluster is running. Credentials used for inter-broker authentication must be prepared before brokers start.

SCRAM must be paired with TLS. Without transport encryption, attackers can observe the exchange and attempt offline dictionary attacks depending on conditions.

Example creating credentials for a new user on a running cluster:

~~~bash
bin/kafka-configs.sh --bootstrap-server broker-1:9092 --alter --add-config 'SCRAM-SHA-512=[iterations=8192,password=<SECRET_FROM_SECURE_ADMIN_WORKFLOW>]' --entity-type users --entity-name svc-orders-v2 --command-config admin.properties
~~~

This is illustrative syntax. Never paste real passwords into command history, terminal recordings, process lists, or tickets. In production, use a secret-safe administrative workflow to supply passwords; `admin.properties` must itself be protected like a secret.

Verify existing credential metadata:

~~~bash
bin/kafka-configs.sh --bootstrap-server broker-1:9092 --describe --entity-type users --entity-name svc-orders-v2 --command-config admin.properties
~~~

There is no API to read back the original password from SCRAM metadata. If a password is forgotten, rotate it with a new credential rather than trying to extract it.

### 4.2. SASL/PLAIN

`PLAIN` sends username/password inside the SASL exchange. Use it only over `SASL_SSL`, never over `SASL_PLAINTEXT` on untrusted networks. In production, a callback handler can retrieve and verify passwords from an external source instead of storing plaintext passwords in JAAS configs.

### 4.3. OAUTHBEARER

OAuth fits when an organization already has an Identity Provider and wants short-lived tokens. Brokers must verify tokens by issuer, audience, signature, and validity window. Clients must refresh tokens before expiration.

Never use Kafka's default unsecured JWT implementation in production; it is suitable only for dev/test. Production requires a supported built-in JWT retriever or custom callback handler to retrieve and verify tokens securely.

With `client_credentials`, clients can fetch tokens using a client secret or client assertion. Client assertions sign a short-lived JWT with a private key so the private key is never transmitted to the Identity Provider. Even so, private keys and client secrets still require lifecycle management, access controls, and rotation.

## 5. Authorization with ACLs

Authentication yields a `KafkaPrincipal`; authorization decides which operations that principal may perform on which resources.

In KRaft, Kafka provides `StandardAuthorizer`. This configuration must appear on all nodes participating in cluster metadata, including brokers, controllers, and combined nodes:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
~~~

ACLs can apply to `Topic`, `Group`, `Cluster`, `TransactionalId`, `DelegationToken`, and `User`. Use per-service principals and grant minimal operations.

Example granting producer permissions on a topic:

~~~bash
bin/kafka-acls.sh --bootstrap-server broker-1:9092 --add --allow-principal User:svc-orders-producer --producer --topic orders.v1 --command-config admin.properties
~~~

Example granting consumer permissions on a topic and group:

~~~bash
bin/kafka-acls.sh --bootstrap-server broker-1:9092 --add --allow-principal User:svc-inventory-consumer --consumer --topic orders.v1 --group inventory-service --command-config admin.properties
~~~

Inspecting a topic's ACLs:

~~~bash
bin/kafka-acls.sh --bootstrap-server broker-1:9092 --list --topic orders.v1 --command-config admin.properties
~~~

For producers using `transactional.id`, Kafka Streams, Connect, or management services, grant additional permissions for transactional IDs, internal topics, consumer groups, and cluster operations as needed. Never copy admin ACLs to every service just to make an application run.

### 5.1. Default Deny in KRaft

Without an authorizer configured, authenticated principals may have broad cluster permissions. With `StandardAuthorizer` configured, if no ACL matches a resource, access is denied except for principals in `super.users`.

`super.users` bypasses ACL checks; treat this list like root accounts. Never put normal application accounts here. `allow.everyone.if.no.acl.found=true` opens resources lacking ACLs to every principal and should be used only during a controlled migration, never kept as a long-term production state.

### 5.2. Broker, Controller, and Service Principals

In KRaft, protect all of:

- Client-facing listeners.
- Inter-broker listeners.
- Controller listeners.
- Broker-controller connections.
- Admin tool connections.
- Connect/Streams/MirrorMaker connections.

Never expose the controller listener to business clients. Use network segmentation and dedicated principals for brokers/controllers. If configuring a custom principal builder, verify principal serialization/deserialization when brokers forward requests to KRaft controllers.

## 6. Storing Secrets in Kafka Connect and Java Applications

### 6.1. Kafka Connect `ConfigProvider`

Kafka Connect supports `ConfigProvider` to fetch passwords, API keys, and credentials from external sources. Built-in providers include:

- `FileConfigProvider`: reads mounted properties files.
- `DirectoryConfigProvider`: reads file contents keyed by filename in a directory.
- `EnvVarConfigProvider`: reads environment variables.
- Custom `ConfigProvider`: integrates with Vault or a custom secret service.

Example worker configuration:

~~~properties
config.providers=fileProvider,envProvider

config.providers.fileProvider.class=org.apache.kafka.common.config.provider.FileConfigProvider
config.providers.fileProvider.param.allowed.paths=/run/secrets/connect

config.providers.envProvider.class=org.apache.kafka.common.config.provider.EnvVarConfigProvider
config.providers.envProvider.param.allowlist.pattern=^KAFKA_CONNECT_.*
~~~

Connectors can reference credentials in properties files:

~~~properties
database.user=${fileProvider:/run/secrets/connect/orders-db.properties:username}
database.password=${fileProvider:/run/secrets/connect/orders-db.properties:password}
~~~

Secret files must restrict read permissions to the user running Connect. Use `allowed.paths` or `allowlist.pattern` to narrow provider access scope. Do not place secrets on `plugin.path`; Connect reads plugin paths before `ConfigProvider` is initialized.

`ConfigProvider` is a Kafka Connect mechanism, not a default interpolation syntax across all Kafka Java clients. For Producer/Consumer/Streams, applications must retrieve secrets from a secret manager or runtime injection and pass the values into client configuration.

### 6.2. Secrets for Java/Spring

Java applications should centralize a configuration layer responsible for loading secrets and constructing Kafka `Properties`. This can integrate with Spring Cloud Vault, cloud secret managers, Kubernetes volumes, or custom providers.

Example configuration free of real passwords:

~~~java
Properties kafkaProperties = new Properties();
kafkaProperties.put("bootstrap.servers", brokers);
kafkaProperties.put("security.protocol", "SASL_SSL");
kafkaProperties.put("sasl.mechanism", "SCRAM-SHA-512");

String username = secretProvider.read("kafka/orders/username");
String password = secretProvider.read("kafka/orders/password");

// buildJaasConfig must escape strings according to JAAS syntax.
kafkaProperties.put(
        "sasl.jaas.config",
        buildJaasConfig(username, password));

KafkaProducer<String, String> producer =
        new KafkaProducer<>(kafkaProperties);
~~~

`buildJaasConfig` must properly escape quotes, backslashes, and special characters per JAAS syntax; never concatenate unescaped passwords carelessly. Never log `kafkaProperties`, `sasl.jaas.config`, or exceptions that could contain credentials.

Existing Producer/Consumer instances do not automatically adopt a new secret merely because the secret manager was updated. In simpler setups, perform a rolling service restart or recreate clients after reading new secrets. If zero-downtime reload is required, design a lifecycle manager to instantiate new clients, shift traffic, drain old clients, and close them.

### 6.3. Secrets in REST APIs and Connector Configs

The Kafka Connect REST API can accept connector configs containing passwords or `ConfigProvider` references. Restrict REST API access, enforce TLS and authentication on the management network, and never expose the endpoint to the Internet.

Do not assume passwords are masked in REST responses, logs, or config dumps across all versions/plugins. Use provider references, restrict access to the worker config topic, and never enable debug logging that could print credentials.

## 7. SCRAM Credential Rotation Workflow

Credential rotation can be done in two ways:

1. Updating the password of the same username.
2. Creating a new principal, granting the same permissions, migrating clients to the new principal, and then revoking the old principal.

The second approach supports overlap and rollback better because both principals can coexist during transition. Kafka SCRAM stores one credential per user/mechanism; do not assume one username can simultaneously accept two different passwords.

### 7.1. Zero-Downtime Rotation with a New Principal

Suppose a service currently uses `svc-orders-v1`:

~~~mermaid
sequenceDiagram
    participant A as Admin
    participant K as Kafka KRaft
    participant S as Secret Manager
    participant C as Orders Service

    A->>K: Create SCRAM user svc-orders-v2
    A->>K: Grant minimal equivalent ACLs
    A->>S: Store v2 credential
    S->>C: Deliver v2 secret
    C->>K: Connect using svc-orders-v2
    C->>K: Verify produce/consume succeeds
    A->>K: Revoke v1 ACLs and credential
~~~

Execution steps:

1. Inventory services, groups, topics, transactional IDs, and ACLs of the old principal.
2. Create a new SCRAM principal with a strong random password.
3. Grant minimal ACLs matching the service's real responsibilities.
4. Store the new credential in the secret manager under a new version.
5. Update the deployment so the service reads the new secret.
6. Perform a rolling restart or recreate Kafka clients to open connections with the new credential.
7. Verify authentication, produce/consume, lag, error rates, and audit logs.
8. Monitor long enough to confirm no instances remain on the old principal.
9. Revoke ACLs and delete the SCRAM mechanism of the old principal.
10. Mark rotation complete and record an audit event with the revocation timestamp.

If an old service still holds open connections, deleting the credential does not necessarily drop those connections immediately. Actively recycle clients/connections and check telemetry to confirm the old principal is no longer used.

### 7.2. Updating the Password on the Same Username

Kafka supports dynamic SCRAM credential updates via `kafka-configs.sh`; the new credential validates new connections. However, clients using the old password may fail to open new connections once the password changes.

Use this method only when client rollout timing is coordinated or a maintenance window is acceptable. If overlap is needed, create a new principal as described above.

### 7.3. Rotating Broker/Inter-Broker Credentials

Credentials between brokers and controllers are infrastructure credentials, unlike application credentials. They affect quorum, replication, controller communication, and cluster startup.

Plan separately:

- Prepare credentials/JAAS for every relevant broker and controller.
- Inspect active listeners and SASL mechanisms.
- Confirm every node can authenticate with new credentials before revoking old ones.
- Execute rolling steps in an order suited to the KRaft topology.
- Monitor quorum, under-replicated partitions, request failures, and controller logs.
- Never delete old credentials until all nodes have successfully switched.

Initial inter-broker credentials must be prepared before brokers start. Never run `kafka-storage.sh format` on an existing storage directory just to rotate a password; formatting initializes storage and is not a rotation procedure.

## 8. TLS Certificate Rotation Workflow

Certificate rotation requires managing leaf certificates, private keys, CA chains, truststores, and open connections.

### 8.1. Inventory Before Rotating

List:

- Certificates on every broker and controller.
- Client certificates if using mTLS.
- Trusted root and intermediate CAs.
- Which listener uses each certificate: external, internal, inter-broker, controller.
- Which services connect to each listener.
- Required SANs matching DNS/IPs in `advertised.listeners`.
- Expiration dates and owners of every certificate.

Inspect Connect, Streams, MirrorMaker, `AdminClient`, monitoring exporters, CLIs, and operational tools too. Checking only broker certificates is insufficient because mTLS client certificates can also expire.

### 8.2. Trust Overlap When Changing CAs

When transitioning from an old CA to a new CA, never swap truststores and certificates in a single step. Use an overlap phase:

1. Issue the new CA and distribute the new CA certificate to truststores of brokers, controllers, clients, and services verifying certificates.
2. Keep the old CA in truststores during transition.
3. Issue new leaf certificates from the new CA with valid SANs, key usage, extended key usage, and chain.
4. Update broker certificates per node/listener; then update client certificates if using mTLS.
5. Open new connections and verify handshakes, hostname verification, authentication, and ACLs.
6. Drain/restart clients still holding older TLS connections.
7. Remove the old CA only after confirming no old certificates remain and no clients depend on it.

If new leaf certificates are still signed by the same CA, updating keystores is usually simpler. When changing CAs, trust overlap is essential to keep brokers and clients trusting each other's certificates mid-migration.

### 8.3. Rotating Broker Keystores

Kafka 4.4 supports dynamically updating keystores of existing listeners without restarting brokers. Settings are updated per broker and must carry the `listener.name.<listener>.` prefix:

- `ssl.keystore.type`
- `ssl.keystore.location`
- `ssl.keystore.password`
- `ssl.key.password`

Example target configuration for the `external` listener:

~~~properties
listener.name.external.ssl.keystore.type=PKCS12
listener.name.external.ssl.keystore.location=/run/secrets/kafka/broker-external-v2.p12
listener.name.external.ssl.keystore.password=<INJECTED_AT_RUNTIME>
listener.name.external.ssl.key.password=<INJECTED_AT_RUNTIME>
~~~

These values must be applied through the dynamic per-broker configuration workflow, not merely by editing `server.properties` and waiting for brokers to reread it. Use `kafka-configs.sh` or `AdminClient` per admin workflow to update each broker and verify the result.

For inter-broker listeners, brokers permit replacing the keystore only if the new certificate is trusted by the currently configured listener truststore. To prevent client authentication failures when dynamically replacing leaf certificates, Kafka docs require the new certificate to be signed by the same CA as the old one. If changing CAs, perform trust overlap first.

### 8.4. Rotating Broker Truststores

Kafka 4.4 also supports dynamically updating truststores of existing listeners:

- `ssl.truststore.type`
- `ssl.truststore.location`
- `ssl.truststore.password`

The new truststore validates new connections. For inter-broker listeners, the current keystore must be trusted by the new truststore. Never remove a CA still signing active broker/client certificates.

Truststore changes apply only to new connections; established TLS connections do not automatically re-handshake. Monitor client reconnects or recycle connections on schedule.

### 8.5. Rotating Client-Side Certificates

Client certificates are typically loaded when the Kafka client builds its SSL context. After the secret manager updates the keystore file, the application must instantiate a new Kafka client or follow a rolling restart plan to adopt the new certificate.

With mTLS, a safe sequence is:

1. Add the new CA to broker truststores.
2. Issue new client certificates.
3. Update service secret files.
4. Perform a rolling restart/recreate Kafka clients.
5. Verify principal mapping, ACLs, and handshakes.
6. Revoke old certificates once all instances have migrated.
7. Remove the old CA from truststores once no clients require it.

Do not check expiration alone. Verify SANs, issuer, chain, key usage, extended key usage, and algorithms accepted by JVM/Kafka.

## 9. Verifying Certificates and Connections

### 9.1. Inspecting a Certificate

~~~bash
openssl x509 -in broker.crt -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
~~~

Check:

- `notBefore` and `notAfter`.
- Subject and issuer.
- Whether SAN contains the right DNS/IPs.
- Whether Extended Key Usage includes `serverAuth`/`clientAuth` as required.
- Whether the chain contains required intermediate CAs.

### 9.2. Inspecting a PKCS12/JKS Keystore

~~~bash
keytool -list -v -keystore broker.p12 -storetype PKCS12
~~~

Never pass real passwords on the command line if shell/process auditing records arguments. Use interactive prompts or a secret-safe execution environment.

### 9.3. Testing the TLS Handshake

~~~bash
openssl s_client -connect broker-1.example.net:9094 -servername broker-1.example.net -verify_return_error -CAfile ca-chain.pem
~~~

`-servername` sends SNI; `-verify_return_error` returns CA verification failures explicitly. Results should confirm a valid chain and matching hostname. This checks the TLS server side; if the broker requires mTLS, also supply the client certificate and private key.

### 9.4. Verifying SCRAM/ACLs

After changing credentials:

1. Open a new connection using the new principal.
2. Produce a record to an authorized topic.
3. Consume the record using an authorized consumer group.
4. Attempt accessing an out-of-scope topic to verify denial.
5. Check broker logs for the effective principal.
6. Verify ACLs and audits to confirm the old principal is no longer active.

Do not check only whether the client can bootstrap. Verify real business operations such as produce, consume, offset commit, transactions, or Connect tasks.

## 10. Securing Kafka Connect, Streams, and KRaft

### 10.1. Kafka Connect

Kafka Connect workers use client configs to access Kafka internal topics. Connectors can also carry separate credentials for databases, object storage, or APIs.

- Protect worker configs and the REST API.
- Use `ConfigProvider` to load connector secrets externally.
- Grant dedicated ACLs for config/offset/status topics and business topics.
- Keep secret provider plugins and file permissions consistent across all workers.
- Avoid logging connector configs containing resolved passwords.
- Rotate connector database credentials independently from Kafka worker credentials.

### 10.2. Kafka Streams

Kafka Streams uses internal Kafka producers/consumers inside the application. Security properties (`security.protocol`, SASL, TLS, credential providers) must be supplied just like any regular client application.

The Streams principal needs permissions to read input topics, write output topics, access its consumer group, and use internal repartition/changelog topics. Never use an admin principal just to avoid configuring ACLs.

### 10.3. KRaft Controllers and Metadata

KRaft controllers hold the metadata log containing cluster information such as topic metadata, ACLs, and SCRAM credentials under the default mechanism. Protect the controller listener and broker-controller network; restrict access to storage, backups, and hosts.

Kafka does not encrypt log segments, indexes, snapshots, or controller metadata on disk. If data-at-rest security is required, enable filesystem/block device or storage-layer encryption, encrypt backups, and protect KMS keys. TLS only protects data in transit.

## 11. Rotation Schedules and Automation

Do not wait until expiration day to start rotating. Schedule by credential type:

| Asset | Trigger to rotate | How to manage |
|---|---|---|
| SCRAM password | Per policy, suspected leak, or owner change | New principal/overlap, rolling clients |
| OAuth client secret | Approaching expiry or compromise | Generate new secret in IdP, update clients, revoke old secret |
| OAuth token | Approaching expiry | Automatic refresh before expiry |
| Broker certificate | Before `notAfter` or CA/key change | Trust overlap, per-listener keystore update |
| Client mTLS certificate | Before `notAfter` or identity change | Trust overlap, rolling clients |
| Root/intermediate CA | Per PKI lifecycle | Distribute trust first, replace leaves next, remove old CA last |
| Admin credential | Per policy and personnel changes | Separate admin principals, audit, and revoke |

Automation should:

- Read expiration dates from certificate inventory.
- Alert at 90/60/30/7-day thresholds per policy.
- Create tickets for owners linked to dependent services.
- Create new secret versions without blindly overwriting old values.
- Deploy via canary/rolling stages and verify each broker/client.
- Record audit events without logging secret values.
- Revoke old versions only after health checks pass.

Never rotate all brokers, controllers, and clients at once. Break the scope into batches so faulty nodes or services can be isolated and rolled back.

## 12. Handling Compromised Secrets or Certificates

When a credential compromise is suspected:

1. Identify which principal, private key, or token is affected.
2. Identify dependent services, groups, topics, listeners, and environments.
3. Generate new credentials or new certificates from trusted sources.
4. Grant minimal ACLs to the new principal and migrate workloads.
5. Revoke old ACLs, SCRAM credentials, tokens, or certificates.
6. If a CA/root private key is compromised, execute a PKI incident procedure; replacing leaf certificates alone is insufficient.
7. Inspect audit logs, broker logs, network flows, and anomalous actions.
8. Scan Git history, CI logs, container images, backups, and artifacts for copies of the secret.
9. Assess unauthorized data reads/writes and notify per incident policy.
10. Document timeline, root cause, scope, and preventive actions.

Revoking a password or certificate does not erase data already accessed. Check audits and business data to evaluate impact.

## 13. Troubleshooting

| Symptom | Common cause | Check |
|---|---|---|
| `SSLHandshakeException` | Untrusted CA, expired cert, wrong SAN, incomplete chain | Inspect certificate, truststore, hostname, and system clock |
| `No subject alternative DNS name matching` | SAN does not match hostname in bootstrap/advertised listener | Check DNS, `advertised.listeners`, and SAN |
| `PKIX path building failed` | Missing root/intermediate CA or wrong truststore | Check chain and truststore used by client |
| `UnrecoverableKeyException` | Wrong keystore/key password or wrong store type | Check PKCS12/JKS, `ssl.keystore.password`, `ssl.key.password` |
| `SaslAuthenticationException` | Wrong username/password, mechanism disabled, or wrong listener | Check principal, credential version, SASL mechanism, and listener prefix |
| `TopicAuthorizationException` | Principal authenticates but lacks ACLs | Check principal, topic, operation, and ACLs |
| `GroupAuthorizationException` | Missing permission on consumer group | Grant `READ` for the target group |
| `ConfigProvider` fails to resolve | Wrong alias/class, missing file, or provider lacks read permission | Check `config.providers`, classpath, `allowed.paths`, and file permissions |
| Old connections keep running after rotation | Connection authenticated before credential change | Rolling restart/recreate clients and monitor principals |
| One broker fails after CA rotation | Missing trust overlap or wrong keystore/truststore update order | Check old/new CAs on all peers and controllers |

### 13.1. Hostname Verification Errors

Never disable `ssl.endpoint.identification.algorithm` to work around SAN errors. Verify the actual hostname the client connects to, DNS aliases, `advertised.listeners`, and certificate SANs. With load balancers, every broker endpoint clients receive from metadata needs a valid certificate.

### 13.2. Errors After Rotating a Password

Check:

- Has the service read the new secret version?
- Has the Kafka client instance been recreated?
- Are the username and SCRAM mechanism accurate?
- Was the secret improperly escaped in the JAAS string?
- Has the new principal been created in KRaft metadata?
- Does the new principal have sufficient ACLs for required operations?

If new connections succeed yet requests are denied by authorization, the fault lies in ACLs rather than the password.

### 13.3. Errors After Rotating a Certificate

Check:

- Does the new certificate have the right SAN and EKU?
- Is the chain complete with intermediate CAs?
- Do peer truststores contain the new CA?
- Did the broker accept the dynamic config/restart successfully?
- Are clients still reusing older connections?
- Is there severe clock skew between brokers and clients?
- On inter-broker listeners, is the new certificate trusted by the current truststore?

## 14. Pre- and Post-Rotation Checklists

### Before Rotation

- [ ] Owner and inventory exist for secrets/certificates.
- [ ] All dependent brokers, controllers, clients, Connect, and Streams workloads are identified.
- [ ] New credentials/certificates are ready with verified expiry, chain, SAN, and key usage.
- [ ] Truststores include the new CA before swapping certificates when changing CAs.
- [ ] Minimal ACLs are granted for the new principal.
- [ ] New secrets are stored in the secret manager with verified access controls.
- [ ] Canary, rolling, rollback plans, and observation windows are defined.
- [ ] Backup admin access is available to fix configurations if rotation fails.

### After Rotation

- [ ] New clients authenticate successfully.
- [ ] Produce/consume/commit or transactions operate properly.
- [ ] Broker/controller quorum and replication are healthy.
- [ ] No abnormal TLS/SASL/authz errors remain.
- [ ] Old services have stopped using the old credential.
- [ ] Old principals/credentials/certificates have been revoked on schedule.
- [ ] Old CA is removed only when no certificates still depend on it.
- [ ] Audit logs contain rotation events without secret values.
- [ ] Certificate inventory and secret versions are updated.

## 15. Hands-On Labs and Self-Check

### Lab A — TLS and SAN

1. Create a lab CA and a broker certificate with a DNS SAN matching the address clients connect to.
2. Create PKCS12 keystore and truststore.
3. Configure a TLS broker listener.
4. Configure console producer/consumer with the truststore.
5. Use `openssl s_client` to verify chain and hostname.
6. Connect using a hostname absent from the SAN and observe verification failure.
7. Restore the proper SAN and confirm connection success.

### Lab B — SCRAM and ACLs

1. Create principal `svc-orders-v1` with `SCRAM-SHA-512`.
2. Grant producer ACLs only on topic `orders.v1`.
3. Connect with `SASL_SSL` and send records.
4. Attempt writing to another topic to confirm denial.
5. Create `svc-orders-v2`, grant required ACLs, and store the password in a secret manager.
6. Rolling-restart the producer onto the new principal.
7. Confirm traffic succeeds, then revoke the old principal.

### Lab C — Certificate Rotation with Trust Overlap

1. Create a new CA and new leaf certificates.
2. Add the new CA to truststores while retaining the old CA.
3. Update broker certificates per node/listener per your Kafka version's procedure.
4. Open new connections and confirm the new certificate is presented.
5. Update client mTLS certificates if applicable.
6. Drain old connections.
7. Remove the old CA once all clients/brokers have migrated.

### Lab D — `ConfigProvider` for Kafka Connect

1. Create a properties file holding database credentials inside a secret mount directory.
2. Configure `FileConfigProvider` and `allowed.paths`.
3. Create a connector using placeholders for username/password.
4. Verify the connector runs and REST configs do not expose raw secrets.
5. Update the secret version and restart/reconfigure the connector as supported by the plugin.
6. Check logs, file permissions, and audits.

### Self-Check Questions

1. How do encryption in transit, authentication, and authorization differ?
2. Why is enabling SASL without configuring an authorizer insufficient?
3. How do keystores and truststores differ in the data they hold?
4. How does SAN relate to `advertised.listeners`?
5. When is mTLS needed, and what must the broker configure to mandate client certificates?
6. Why should `SASL/PLAIN` and `SCRAM` run over TLS?
7. Where does KRaft store SCRAM credentials?
8. Why does creating a new principal allow less disruptive rotation than changing the password on the same username?
9. Why must ACLs be granted to the new principal before migrating clients?
10. Why must a new CA be added to truststores before replacing leaf certificates?
11. Does dynamic broker keystore/truststore updating take effect immediately on already open connections?
12. How does Kafka Connect's `ConfigProvider` differ from how Java clients fetch secrets?
13. Why must `super.users` be protected like root credentials?
14. Does Kafka automatically encrypt log segments and controller metadata on disk?
15. What must be done when a private key or SCRAM credential is compromised?

## Conclusion

Managing secrets in Kafka is a continuous lifecycle spanning inventory, provisioning, authorization, rotation, verification, and revocation. TLS protects transit; SASL or mTLS authenticates principals; `StandardAuthorizer` and ACLs restrict operations. When rotating SCRAM, a new principal allows staged client migration prior to revoking the old principal. When rotating certificates, trust overlap keeps brokers, controllers, and clients trusting each other during a CA transition. Kafka Connect offers `ConfigProvider` to reference external secrets, while Java clients require application-level secret manager integration. Every rotation requires health checks, auditing, rollback capability, and confirmation that no workloads continue using old credentials.

## References

- [Apache Kafka 4.4 — Security Model](https://kafka.apache.org/44/security/security-model/)
- [Apache Kafka 4.4 — Encryption and Authentication using SSL](https://kafka.apache.org/44/security/encryption-and-authentication-using-ssl/)
- [Apache Kafka 4.4 — Authentication using SASL](https://kafka.apache.org/44/security/authentication-using-sasl/)
- [Apache Kafka 4.4 — Authorization and ACLs](https://kafka.apache.org/44/security/authorization-and-acls/)
- [Apache Kafka 4.4 — Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka 4.4 — Kafka Connect Configs](https://kafka.apache.org/44/configuration/kafka-connect-configs/)
- [Apache Kafka 4.4 — Configuration Providers](https://kafka.apache.org/44/configuration/configuration-providers/)
