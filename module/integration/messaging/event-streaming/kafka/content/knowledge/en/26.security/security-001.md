# Attack Surface and Trust Boundaries in a Kafka System

In the **KAFKA** module, learners build an event streaming system with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows, handle retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson approaches Kafka from a systems security perspective: identifying assets to protect, potential attack points, trust boundaries among clients, brokers, controllers, connectors, and target systems, and then selecting appropriate defensive controls.

A Kafka cluster is not just brokers receiving records. The system also includes producers, consumers, administration applications, the KRaft controller quorum, Connect workers, Streams applications, Schema Registry, secret storage systems, monitoring, and external services. Each component has a different identity, access permissions, data flow, and level of trust. If you only enable TLS on the broker port while leaving REST APIs, JMX, the controller listener, or overly permissive credentials exposed, the system can still be compromised.

## 1. Learning Objectives

After this lesson, you can:

- Identify the assets that need protection in a Kafka deployment.
- Map trust boundaries between clients, brokers, controllers, workers, and external systems.
- Distinguish between the data plane, control plane, and management plane.
- Identify the attack surface across listeners, REST APIs, JMX, plugins, credentials, and internal topics.
- Explain the differences between encryption, authentication, and authorization.
- Choose TLS, mutual TLS, or SASL suited to clients and the cluster.
- Apply least-privilege ACLs for producers, consumers, and service accounts.
- Understand the role of `StandardAuthorizer` in Kafka running KRaft.
- Secure inter-broker and controller communication.
- Secure Kafka Connect, Kafka Streams, Schema Registry, and administrative tools.
- Manage secrets, certificates, keys, and the credential lifecycle.
- Design network segmentation, auditing, monitoring, and incident response procedures.
- Build a threat model and hardening checklist for production environments.

## 2. Kafka Security Starts with Assets to Protect

Before choosing security mechanisms, identify what has value and the consequences if it is read, modified, deleted, or disrupted.

| Asset | Examples | Risk when compromised |
|---|---|---|
| Event data | Orders, payments, customer information, logs | Data leakage, data tampering, event spoofing |
| Topic metadata | Topic name, partitions, config, retention | System structure disclosure or configuration tampering |
| Consumer offsets | Read position of a consumer group | Replay, skipped messages, or processing disruption |
| Transaction state | Producer transaction state | Corrupted transaction flows or availability impact |
| Identity and credentials | SASL passwords, certificates, tokens | Attackers impersonating services |
| KRaft metadata | Cluster metadata and quorum state | Loss of cluster coordination |
| Connect configuration | JDBC URLs, API keys, connector classes | Unauthorized reading from source or writing to destination |
| Streams state | State stores, changelog, repartition data | Data leakage or corrupted processing results |
| Schemas and contracts | Avro/Protobuf/JSON schemas | Schema spoofing, breaking data compatibility |
| Management interfaces | REST API, JMX, admin UI | Takeover of cluster operations |
| Audit and telemetry | Security logs, metrics, traces | Loss of ability to detect and investigate incidents |

Not all data requires the same level of protection. Payment events, authentication tokens, or personally identifiable data may require stricter controls than non-sensitive telemetry data. Data classification helps determine who can read data, how long it is retained, whether application-level encryption is needed, and which logs are allowed to be stored.

## 3. Data Plane, Control Plane, and Management Plane

A Kafka system can be divided into three planes to make trust boundaries easier to identify.

- **Data plane:** producers, consumers, broker listeners, and record streams.
- **Control plane:** broker coordination, replication, the KRaft controller quorum, metadata, and operations that change cluster state.
- **Management plane:** Kafka Connect REST API, Schema Registry API, JMX, admin UI, CI/CD, and operational tooling.

~~~mermaid
flowchart TB
    subgraph DATA["Data plane"]
      P[Producer services] -->|TLS + SASL/mTLS| B[Kafka broker]
      B -->|TLS + SASL/mTLS| C[Consumer services]
      B --> R[Replication traffic]
    end
    subgraph CONTROL["Control plane - KRaft"]
      K1[Controller 1] <--> K2[Controller 2]
      K2 <--> K3[Controller 3]
      K1 <--> B
      K2 <--> B
      K3 <--> B
    end
    subgraph MGMT["Management plane"]
      A[Admin / CI pipeline] -->|Protected REST/API| X[Connect workers]
      A -->|Protected API| S[Schema Registry]
      O[Monitoring / JMX] --> B
      O --> X
    end
    X --> B
    S --> P
~~~

The diagram only illustrates the primary flows. In practice, every connection needs a specific policy: which sources are allowed to connect, which listener is used, which identities are accepted, and which resources are permitted to be accessed.

### 3.1. Common Trust Boundaries

1. **Client-to-broker:** external applications send or read records through a client listener.
2. **Broker-to-broker:** brokers exchange replication, metadata, and internal requests.
3. **Broker-to-controller:** brokers send administrative requests and receive metadata from KRaft controllers.
4. **Controller quorum:** controllers exchange metadata logs and quorum communication.
5. **Worker-to-broker:** Connect and Streams use the Kafka protocol to read/write topics and internal topics.
6. **Admin-to-management API:** operators call REST APIs, JMX, or admin UIs.
7. **Connector-to-external system:** plugins connect to databases, object storage, SaaS, or HTTP endpoints.
8. **Application-to-secret provider:** services retrieve passwords, tokens, or certificates.
9. **Monitoring-to-cluster:** metrics/logging systems access observability endpoints.

Each boundary must have appropriate authentication, authorization, encryption, and network controls. You should not assume by default that two components in the same VPC, Kubernetes namespace, or subnet are trustworthy.

## 4. Threat Modeling for Kafka

Threat modeling helps uncover attack paths before deployment. STRIDE can be used as a classification framework:

| Category | Question in a Kafka system | Example |
|---|---|---|
| Spoofing | Who can impersonate a service or broker? | Using stolen credentials to impersonate a producer |
| Tampering | Who can modify events, configs, or metadata? | A principal having Write access to a payment topic |
| Repudiation | Can administrative actions be denied? | Deleting a topic without an audit trail |
| Information disclosure | Who can read data or secrets? | An unauthorized consumer reading a topic containing PII |
| Denial of service | Who can overload the cluster or downstream? | Opening many connections or sending oversized records |
| Elevation of privilege | Can a principal escalate privileges? | Connector REST API exposed to untrusted users |

### 4.1. Identifying Threat Actors

Risk sources are not limited to hackers from the Internet:

- Internal users with overly broad permissions.
- Compromised workloads within the same network.
- Dependencies or connector plugins injected with malicious code.
- Credentials leaked in source code, logs, or CI artifacts.
- Compromised developer machines or jump hosts.
- Misconfigured admin UIs or REST APIs.
- Legitimate producers that are buggy or abused to emit malicious data.
- Compromised external providers or integrated systems.

### 4.2. Mapping Data Flows Before Granting Permissions

For each flow, document clearly:

- Who is the data source?
- Who is the consumer?
- Which topics are read or written?
- Does the flow pass through Connect, Streams, or Schema Registry?
- Where are credentials retrieved from?
- Which network zones does the data traverse?
- Who can modify connectors, ACLs, retention, or schemas?
- Where are logs and audits sent?

If you cannot describe the data flow, it is very difficult to grant minimal ACLs or determine the blast radius when a credential is leaked.

## 5. Attack Surface in a Kafka Deployment

The attack surface is the set of points where an actor can interact with the system and cause unintended behavior.

| Surface | Example actions | Primary controls |
|---|---|---|
| Broker client listener | Produce, fetch, metadata requests | TLS, SASL/mTLS, ACL, network policy |
| Inter-broker listener | Replication, broker requests | Dedicated listener, TLS/SASL, internal firewall |
| KRaft controller listener | Metadata and quorum communication | Allow access only to authorized brokers/controllers |
| Kafka Admin API | Create/delete topics, ACLs, configs | Cluster/topic ACLs, dedicated admin identity |
| Connect REST API | Create/modify/delete connectors | TLS, authentication, authorization, audit |
| Schema Registry API | Register or read schemas | Authentication, authorization, compatibility policy |
| JMX | Metrics and management operations | Network isolation, authentication/TLS, read-only exporter |
| Admin UI | View and modify cluster | SSO/MFA, RBAC, audit |
| Plugin path | Load connectors/converters/SMTs | Supply-chain controls, checksums, review, image hardening |
| Secret provider | Retrieve tokens/passwords | Least-privilege IAM, rotation, audit |
| Host/container | Processes, filesystem, sockets | OS hardening, patching, runtime security |
| Backups and logs | Data copies, configurations, secrets | Encryption, access control, retention |

A port that is not publicly exposed can still be accessed from a compromised workload on the same network. Therefore, network segmentation must be paired with identity and authorization.

## 6. Listeners and Network Boundaries

Kafka can configure multiple listeners for different connection groups. For example:

- CLIENT: producers and consumers.
- INTERNAL: broker-to-broker.
- CONTROLLER: broker/controller communication in KRaft.

Do not use a single listener for every purpose when connection groups have different trust levels and policies.

### 6.1. Distinguishing Listener Properties

| Property | Role |
|---|---|
| `listeners` | Address and port the broker binds to accept connections |
| `advertised.listeners` | Address the broker advertises to clients after bootstrap |
| `listener.security.protocol.map` | Maps listener names to `PLAINTEXT`, `SSL`, `SASL_PLAINTEXT`, or `SASL_SSL` |
| `inter.broker.listener.name` | Listener brokers use to communicate with other brokers |
| `controller.listener.names` | Listener dedicated to KRaft controller communication |

A bootstrap server is only the starting point for cluster discovery. Afterward, clients connect to the addresses returned in broker metadata. If `advertised.listeners` advertises a hostname or port unreachable from the client network, connections will fail even though the initial bootstrap succeeded.

### 6.2. Example of Separating Listeners in KRaft

Illustrative example for a broker with separate listeners:

~~~properties
listeners=CLIENT://0.0.0.0:9093,INTERNAL://0.0.0.0:9094,CONTROLLER://0.0.0.0:9095
advertised.listeners=CLIENT://broker-1.internal:9093,INTERNAL://broker-1.internal:9094

listener.security.protocol.map=CLIENT:SASL_SSL,INTERNAL:SASL_SSL,CONTROLLER:SSL
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER
~~~

Values must be adjusted to match your topology and deployment version. The controller listener is not a listener for regular producers/consumers and should not appear in `advertised.listeners` intended for clients.

When using dedicated controller nodes, only brokers and controllers in the quorum are allowed to access the controller listener as configured. Do not expose this port to user networks, application networks, or the Internet.

### 6.3. Network Segmentation

Network zones can be separated as follows:

- Client zone: producer/consumer applications.
- Broker zone: brokers receiving client traffic and replication.
- Controller zone: KRaft controller quorum.
- Integration zone: Connect, Streams, and Schema Registry.
- Management zone: admin UI, CI/CD, bastion, and JMX exporter.
- External zone: databases, object storage, vendor APIs.

Use firewalls, Kubernetes `NetworkPolicy`, security groups, or service mesh policies to permit only required flows. Network policies should be verified for both ingress and egress; connectors can open outbound connections to external systems.

## 7. Encrypting Data in Transit with TLS

TLS protects the confidentiality and integrity of data moving across the network. It helps prevent eavesdropping and traffic tampering between clients and brokers or between internal components.

Kafka provides common security protocols:

| Protocol | TLS Encryption | SASL Authentication | Notes |
|---|---|---|---|
| `PLAINTEXT` | No | No | Suitable only for labs or isolated controlled networks |
| `SSL` | Yes | Not required; client certificates can be used | Mutual TLS can be enabled |
| `SASL_PLAINTEXT` | No | Yes | Credentials travel unencrypted; avoid in production |
| `SASL_SSL` | Yes | Yes | Common choice for SASL over TLS |

TLS server authentication lets clients verify the broker certificate. Mutual TLS (mTLS) requires clients to also present a certificate so the server verifies identity at the TLS layer.

### 7.1. Client TLS Configuration

Example client configuration using `SASL_SSL`:

~~~properties
security.protocol=SASL_SSL
ssl.truststore.location=/etc/kafka/security/client.truststore.jks
ssl.truststore.password=<inject-from-secret-store>
ssl.endpoint.identification.algorithm=https

sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=<inject-scram-login-module-config>
~~~

This is an illustrative configuration. Secrets must be injected from a secret manager or a secure deployment mechanism; do not commit passwords into Git or shared configuration files.

### 7.2. Verifying Certificates

You need to manage:

- Trusted CAs.
- SAN/hostname on the certificate matching the broker address the client connects to.
- Certificate expiration dates and rotation schedules.
- Private keys with minimal file permissions.
- Certificate revocation when a service or host is compromised.
- Synchronized truststore updates when changing CAs.

Do not disable hostname verification to bypass certificate errors. Fix the SAN, DNS, or `advertised.listeners` properly.

### 7.3. TLS for Replication and Controllers

Encrypting client traffic is not enough. Broker-to-broker and broker-to-controller connections can also carry metadata or record data during replication.

Determine which internal listeners use TLS, which CAs are trusted, and which principals are allowed to connect. If the controller quorum uses a dedicated listener, restrict the network and certificates/identities to the exact brokers/controllers.

## 8. Authentication: Identifying Who Is Connecting

Authentication answers the question: "Who is this client?"

Kafka supports multiple mechanisms, chosen based on the environment and identity provider.

| Mechanism | How it works | Use cases |
|---|---|---|
| `SASL/SCRAM` | Username/password verified via SCRAM challenge | Service accounts, relatively simple deployment |
| `SASL/GSSAPI` | Kerberos ticket authenticates the principal | Enterprise systems with Kerberos |
| `SASL/OAUTHBEARER` | OAuth bearer token is verified | Integration with identity providers and token lifecycle |
| `SSL client authentication` | Client certificate authenticates via mTLS | Workloads with PKI and certificate lifecycle |
| `SASL/PLAIN` | Username/password over SASL | Use only when protected by TLS |

`SASL/PLAIN` over `PLAINTEXT` does not protect credentials from eavesdropping. If using `PLAIN`, it must be combined with TLS and strict credential management.

### 8.1. SASL/SCRAM

SCRAM uses username/password with a challenge-response mechanism instead of sending raw passwords like `PLAIN`. Even so, credentials still need protection during creation, distribution, and storage.

Example client properties:

~~~properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-producer" password="<injected-secret>";
~~~

Do not put lines containing real passwords in repositories, logs, shell history, or learning materials. In Java, you can fetch the JAAS config from a secret provider and pass it into `Properties` at runtime.

### 8.2. SASL/OAUTHBEARER

OAuth bearer fits when an organization has an identity provider issuing access tokens. Verify:

- Issuer and audience.
- Signature and allowed algorithms.
- Token expiration.
- Refresh mechanism.
- Clock skew.
- How token claims map to a Kafka principal.
- Behavior when the identity provider is unavailable.

Short-lived tokens reduce the exposure window if leaked, but clients must refresh them properly. Do not write tokens into logs or metric labels.

### 8.3. Mutual TLS

With mTLS, the client certificate authenticates the workload at the TLS layer. Kafka can map the certificate identity to a principal used for ACLs.

A process for issuing, renewing, and revoking certificates is required. Certificates must not be shared across unrelated services, as doing so eliminates the ability to distinguish principals and investigate incidents.

### 8.4. Authentication Does Not Replace Authorization

A client may authenticate successfully and still lack permission to read or create a topic. After authentication, the Kafka authorizer checks whether the principal is allowed to perform the operation on the resource.

## 9. Authorization with ACLs and StandardAuthorizer

Authorization answers the question: "What is this principal allowed to do on which resource?"

In Kafka running KRaft, `StandardAuthorizer` is the standard authorizer used to evaluate ACLs. Example configuration:

~~~properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
allow.everyone.if.no.acl.found=false
super.users=User:cluster-admin
~~~

Principal names and syntax must match the authentication mechanism, principal mapping, and Kafka version. Super users bypass ACL checks, so they must be tightly restricted, monitored, and protected like system administrator accounts.

### 9.1. Principle of Least Privilege

Each service is granted only the permissions it needs:

- Producers write only to the topics they own.
- Consumers read only their topics and groups.
- Connect workers access only internal topics and configured business topics.
- Streams applications read only inputs, write outputs, and manage required internal resources.
- Admin automation has separate administrative permissions rather than using business application credentials.

Do not grant `All` on the cluster to every service just to avoid authorization errors. When a principal is compromised, narrow ACLs limit the blast radius.

### 9.2. Producer ACL Example

Example allowing principal `orders-producer` to write and describe the `orders` topic:

~~~bash
kafka-acls.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --add --allow-principal User:orders-producer --operation Write --operation Describe --topic orders
~~~

A producer does not need `Read` permission on a topic if it only sends records. Special APIs such as transactions or idempotence may require additional permissions on transactional IDs or cluster resources depending on the version and configuration. Check actual authorization errors and grant the exact required operations.

### 9.3. Consumer ACL Example

A consumer needs permission to read the topic and permission to use the consumer group:

~~~bash
kafka-acls.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --add --allow-principal User:orders-consumer --operation Read --operation Describe --topic orders
~~~

~~~bash
kafka-acls.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --add --allow-principal User:orders-consumer --operation Read --group orders-service
~~~

Do not use the same principal for all consumer groups when per-service permission isolation is needed. A consumer that can read a topic without proper group permissions can fail when joining the group or committing offsets.

### 9.4. Managing ACLs and Auditing Permissions

ACL operations should be executed through an audited pipeline or administrative tool:

- List current ACLs.
- Create ACLs per service account.
- Verify principals and resource patterns.
- Test access using the workload's actual credentials.
- Revoke ACLs when a service is decommissioned.
- Periodically review unused permissions.

Prefer specific resources or clearly scoped prefix patterns. Avoid broad wildcards such as all principals, all topics, or all groups without an approved operational reason.

## 10. Securing the KRaft Control Plane

KRaft replaces ZooKeeper with a controller quorum managing metadata. Because controllers coordinate cluster state, the controller listener and metadata quorum are especially sensitive assets.

Principles:

- Separate the controller listener from client listeners.
- Allow only required brokers/controllers to access the controller listener.
- Do not advertise controller endpoints to producers/consumers.
- Protect quorum traffic with network segmentation and TLS.
- Restrict OS accounts, file permissions, and access to controller hosts.
- Protect metadata logs, snapshots, and backups.
- Monitor cluster metadata changes and controller quorum health.
- Keep the list of super users and broker/controller principals minimal.

The controller listener is not an admin HTTP port. It is a Kafka protocol listener used for the control plane. Do not allow business applications to connect directly to this listener.

### 10.1. Broker Identity and Controller Identity

Brokers and controllers may need separate principals depending on the deployment. If a process runs a combined broker/controller role, identities and listener policies must be configured consistently with that model.

Do not use producer certificates or credentials as inter-broker credentials. If a producer is compromised, the attacker must not be able to impersonate a broker or controller.

### 10.2. Metadata and Internal Topics

Several internal topics hold operational state:

- `__consumer_offsets` stores consumer group offsets and metadata.
- `__transaction_state` stores transaction state.
- Kafka Connect has dedicated config, offset, and status topics.
- Kafka Streams creates changelog and repartition topics according to its topology.

Business applications should not be arbitrarily granted read/write permissions on these topics. Do not delete or edit them manually while the cluster is running without a controlled recovery procedure.

## 11. Securing Kafka Connect and Plugins

Kafka Connect introduces an additional trust boundary because connector plugins can access both Kafka and external systems.

A connector can:

- Read database tables and write data into Kafka.
- Read topics and write to databases.
- Call external APIs.
- Access object storage.
- Use credentials or tokens configured in the connector.

Anyone permitted to create or update a connector can change where data is read from or sent to. Therefore, Connect REST API access can be equivalent to permission to redirect the organization's data flows.

### 11.1. Securing the Connect REST API

- Do not expose the REST endpoint publicly.
- Use TLS and appropriate authentication/authorization.
- Restrict access to the management network.
- Authorize create, update, pause, restart, and delete operations by role.
- Log audits for every connector change.
- Block connector classes not on the internal allowlist if the deployment supports policies.
- Do not allow users to arbitrarily configure sensitive target URLs or file paths.
- Inspect egress to prevent connectors from sending data to unauthorized endpoints.

Kafka broker ACLs do not automatically protect the Connect REST API. These are two separate security layers.

### 11.2. Plugin Supply Chain

Connectors, converters, and SMTs are code running inside the Connect worker process. Untrusted plugins can read any data the worker accesses or execute unintended behavior.

You need to:

- Install plugins only from trusted sources.
- Pin versions and checksums.
- Scan dependencies and images.
- Review plugin code or vendors.
- Keep plugin versions consistent across workers.
- Restrict filesystem and network permissions of workers.
- Avoid mounting the Docker socket or sensitive host paths unless necessary.
- Update plugins through a change management process.

## 12. Securing Kafka Streams and Schema Registry

### 12.1. Kafka Streams

A Streams application typically needs permissions to read input topics, write output topics, and use internal topics/state stores. Use a dedicated principal per `application.id`.

Control:

- `Read` on input topics.
- `Write` on output topics.
- Required permissions on repartition/changelog topics.
- Consumer group and application identity.
- Permissions to create or manage internal resources.
- The `state.dir` directory and filesystem permissions.
- Secrets or credentials for external systems called by processors.

Do not grant cluster-wide permissions to a Streams application simply because the topology creates internal topics. Resources can be pre-provisioned or ACLs scoped by prefix depending on your operational model.

### 12.2. Schema Registry

Schema Registry is typically a separate service with a REST API and storage backend. Secure Schema Registry independently from brokers:

- TLS and authentication for the REST API.
- Authorization by subject or schema resource if supported by the version.
- Restrict who can register new schemas.
- Compatibility policies to prevent changes that break consumers.
- Protect Schema Registry credentials used to access Kafka.
- Audit schema registration and deletion.

A syntactically valid schema does not mean an event is valid at the business level. Consumers still need validation and handling for untrusted data.

## 13. Managing Secrets, Tokens, and Certificates

Secrets are often exposed through simpler paths than protocol bugs:

- Committing passwords to Git.
- Printing `Properties` or JAAS configs to logs.
- Passing tokens in command-line arguments.
- Storing credentials inside Docker images.
- Sharing keystore/truststore files across multiple services.
- Leaving secrets in CI artifacts or build logs.
- Failing to revoke credentials after personnel leave or services are decommissioned.

### 13.1. Secret Management Principles

1. Use a controlled secret manager or secret store.
2. Issue separate secrets for each workload.
3. Restrict secret read permissions by identity.
4. Plan rotations with rollback capability.
5. Do not log secrets or tokens.
6. Revoke credentials when a service is compromised or decommissioned.
7. Scan Git history and CI logs for secrets.
8. Separate client certificates from broker/controller certificates.

### 13.2. Retrieving Configuration from the Environment

Java example reading JAAS config from an environment variable injected by deployment:

~~~java
Properties properties = new Properties();

properties.put("bootstrap.servers", "broker-1.internal:9093");
properties.put("security.protocol", "SASL_SSL");
properties.put("sasl.mechanism", "SCRAM-SHA-512");

String jaasConfig = System.getenv("KAFKA_SASL_JAAS_CONFIG");

if (jaasConfig == null || jaasConfig.isBlank()) {
    throw new IllegalStateException(
        "Missing Kafka SASL configuration"
    );
}

properties.put("sasl.jaas.config", jaasConfig);
~~~

Environment variables are an illustrative way to separate secrets from source code; they are not automatically a secret manager. Protect process environments, container metadata, crash dumps, and host access. In environments with a secret provider, prefer integrated mechanisms and short-lived secrets when possible.

### 13.3. Zero-Downtime Rotation

A rotation procedure should include:

- Generating a new credential or certificate.
- Updating trust/identity configuration in a compatible order.
- Switching clients to the new credential.
- Verifying connections and authorization.
- Revoking the old credential after a transition period.
- Monitoring authentication errors and reconnects.

For CA certificate rotation, an overlap phase trusting both the old and new CAs may be required before replacing certificates across all components. Exact design depends on PKI and rollout strategy.

## 14. Protecting Data at Rest

TLS protects data in transit, but it does not automatically encrypt log files on disk.

At-rest protection layers:

- Encryption at rest on broker volumes or disks.
- Encryption for backups and snapshots.
- IAM and filesystem permissions limiting data access.
- Encrypting sensitive fields at the application layer when needed.
- Retention and compaction aligned with data policies.
- Encryption key management and rotation.
- Access control over logs, dumps, and test environment copies.

Kafka does not automatically encrypt individual payload fields according to a global data policy. If a consumer has permission to read a topic, broker authorization does not hide individual fields from that consumer. For sensitive data, consider tokenization or application-level encryption before writing to Kafka.

### 14.1. Retention Is Not Instant Deletion

Retention determines when segments become eligible for deletion; it is not an immediate data deletion command. Compaction can also retain multiple versions of a key until the cleaner runs, and tombstones are kept for a configured duration.

Do not promise the business that changing `retention.ms` will erase every copy instantaneously. You must account for replicas, backups, object storage, sink databases, logs, and downstream copies.

### 14.2. Data Minimization

Do not place passwords, access tokens, private keys, or unnecessary PII into events. Once a record is replicated across multiple brokers and consumers, deletion scope and copy control become significantly harder.

Publish only the fields needed by downstream business logic. Set retention according to intended use and organizational legal policies.

## 15. Risks by Operation Type

| Operation | Risk | Controls |
|---|---|---|
| Produce | Event spoofing, spam, oversized payloads | Dedicated identity, `Write` ACL, quotas, validation |
| Consume | Unauthorized reading or data exfiltration | `Read` and group ACLs, network policy, audit |
| Create topic | Unauthorized topic creation, resource consumption | `Create` ACL, naming policy, quotas |
| Alter config | Reducing retention, changing cleanup, losing durability | Restricted `Alter`/`AlterConfigs`, review and audit |
| Delete topic | Data loss and consumer disruption | Dedicated `Delete` permission, approval, backup/retention review |
| Alter ACL | Unauthorized privilege escalation | Dedicated admin principal, audit and periodic review |
| Transactional producer | Hijacking transactional ID or disrupting transactions | Transactional ID ACL and principal restriction |
| Connect create/update | Redirecting data to external systems | REST authorization, plugin allowlist, egress control |
| Schema registration | Breaking compatibility or spoofing schemas | Registry authorization, compatibility policy |
| JMX access | Metric exposure or performing management operations | Isolate endpoint, read-only exporter, authentication |
| KRaft access | Altering metadata or disrupting quorum | Controller listener isolation and dedicated identity |

### 15.1. Mitigating Resource Exhaustion and Denial-of-Service Risks

An authenticated principal with valid ACLs can still send too many requests or large records, increasing CPU, network, disk, and queue pressure. ACLs control resource access, not throughput limits.

Combine:

- Client quotas by user or `client.id` to limit producer byte rate, consumer byte rate, and request utilization.
- Limiting request/record batch sizes at client, topic, and broker levels according to version to prevent abnormal payloads.
- Connection limits and monitoring connection churn per listener.
- Monitoring request queues, network processors, disk latency, disk usage, and replication lag.
- Setting retention, storage quotas, and disk watermark alerts to prevent unbounded topic growth.
- Using firewalls, gateways, or network-level rate controls to reduce unwanted traffic before reaching brokers.
- Isolating quotas across critical workloads so a misbehaving producer cannot exhaust cluster capacity.

Quotas must be designed around real load and allocated across services. If quotas are too low, legitimate services may be throttled; if quotas are configured without ACL restrictions, a principal can still access resources outside its scope.

## 16. Secure Java Client Configuration Example

Example producer using `SASL_SSL` and `SCRAM`. Credentials are supplied via environment at runtime.

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;

public class SecureProducerFactory {

    public static KafkaProducer<String, String> create() {
        String jaasConfig =
            System.getenv("KAFKA_SASL_JAAS_CONFIG");

        if (jaasConfig == null || jaasConfig.isBlank()) {
            throw new IllegalStateException(
                "KAFKA_SASL_JAAS_CONFIG is required"
            );
        }

        Properties properties = new Properties();

        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "broker-1.internal:9093,broker-2.internal:9093"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );

        properties.put("security.protocol", "SASL_SSL");
        properties.put("sasl.mechanism", "SCRAM-SHA-512");
        properties.put("sasl.jaas.config", jaasConfig);
        properties.put(
            "ssl.truststore.location",
            "/etc/kafka/security/client.truststore.jks"
        );
        properties.put(
            "ssl.endpoint.identification.algorithm",
            "https"
        );

        return new KafkaProducer<>(properties);
    }
}
~~~

This producer still requires a `Write` ACL on the target topic. TLS/SASL only establish the encrypted channel and identity; the authorizer decides whether the principal is allowed to write.

Do not hardcode the truststore password or JAAS secret in the class. Use a secret provider, protected file mount, or runtime injection suited to the environment.

## 17. Auditing, Monitoring, and Anomaly Detection

Security must be observed continuously. A configuration that is secure today can become risky when new service accounts, plugins, or listeners are added.

### 17.1. Events to Audit

- Authentication success/failure.
- Authorization denials.
- Principal used for requests.
- ACLs created, modified, or deleted.
- Topics created, deleted, or reconfigured.
- Connectors created, updated, paused, restarted, or deleted.
- Schemas registered or deleted.
- Changes to listeners, certificates, and security configs.
- Access to admin UI, JMX, and secret providers.

Audit logs should include timestamp, actor, action, resource, source address, result, and correlation/request ID if available. Do not record passwords, tokens, or private keys.

### 17.2. Metrics and Anomaly Signals

| Signal | May indicate |
|---|---|
| Spike in authentication failures | Expired credentials, misconfigured client, or credential brute-forcing |
| Increase in authorization denials | Missing ACLs or an actor attempting unauthorized access |
| Unusual increase in connection count | Buggy client, scanning, or denial-of-service |
| Spike in Produce/Fetch throughput | Misbehaving producer or data exfiltration |
| New topic appearing outside change window | Unauthorized topic creation or faulty automation |
| Wildcard ACL or super user changes | Unintended privilege escalation |
| Unrecognized consumer group | A new principal reading data |
| New Connect connector or config change | Data flow being redirected |
| Unstable controller quorum | Control plane or network issue |
| Unusual disk usage growth | Retention, spam, or backlog |
| TLS handshake failures | Expired certificate, wrong trust chain, or scanning |
| JMX/API access from unfamiliar subnet | Exposed management plane |

### 17.3. Context-Aware Alerts

Combine metrics with baselines:

- Number of authentication failures per principal.
- Number of topic/ACL changes outside deployment windows.
- Frequency of connector config changes.
- Data volume per topic and principal if telemetry supports it.
- Consumer lag and throughput per group.
- Connection counts per listener and source network.
- Remaining days before certificate expiry.

An alert containing the principal name, resource, and source address is far more actionable than a generic "Kafka security error" alert.

## 18. Security Incident Response

When a leaked credential or anomalous principal behavior is detected:

1. Identify the principal, source host, listener, and timestamp.
2. Identify the topics, groups, connectors, or resources accessed.
3. Collect audit logs, broker logs, controller logs, and network telemetry.
4. Revoke or rotate the compromised credentials/certificates.
5. Temporarily narrow ACLs or block risky network paths.
6. Check whether topics, ACLs, connector configs, schemas, or consumer groups were altered.
7. Assess whether data was read, modified, deleted, or exfiltrated.
8. Restore configurations from a controlled source if unauthorized changes occurred.
9. Verify legitimate workloads have reconnected using new credentials.
10. Preserve evidence and document the root cause.

Do not delete logs or topics immediately upon detecting an incident. Preserve evidence, determine the impact scope, and follow your organization's incident response procedure.

### 18.1. If a Producer Credential Is Compromised

- Revoke or rotate the credential.
- Identify topics where the principal has `Write` permission.
- Inspect anomalous records by timestamp, key, source metadata, and event ID.
- Check the transactional ID if the producer uses transactions.
- Check whether downstream systems executed side effects from forged events.
- Consider quarantining or rebuilding data if forged events were processed.

### 18.2. If a Consumer Credential Is Compromised

- Revoke the credential and associated `Read` ACLs.
- Identify topics/groups the principal could access.
- Assess which data was read or exfiltrated.
- Check group offsets and abnormal commit behavior.
- Check whether the credential was shared with other services.
- Split service accounts if multiple workloads previously shared one.

### 18.3. If Connect REST Is Compromised

- Block REST endpoint access from untrusted sources.
- Inspect new connectors, modified configs, and loaded plugins.
- Inspect egress from workers to databases/APIs/object storage.
- Rotate secrets of source/destination systems that may have been accessed.
- Check whether data was read or sent to unfamiliar destinations.
- Restore connector configs from verified snapshots.
- Verify the integrity of worker images and plugin directories.

## 19. Hardening Baseline by Environment

| Layer | Lab | Staging | Production |
|---|---|---|---|
| Listener | Can use `PLAINTEXT` in an isolated local environment | TLS and test identities | Separate listeners, mandatory TLS and auth |
| Authentication | Minimal to learn the protocol | Separate principal per service | SCRAM/OAuth/mTLS per identity policy |
| Authorization | Basic ACLs | Least privilege for producers/consumers | Full ACLs, review, and audit |
| KRaft | Local controller or lab cluster | Restricted internal listener | Isolated and protected controller quorum |
| Connect REST | Local-only | Protected endpoint | TLS, authentication, authorization, audit |
| Secrets | Non-sensitive test values | Staging secret store | Secret manager, rotation, and access audit |
| Storage | Local disk | Volume encryption | Encryption at rest, backup encryption |
| Monitoring | Basic logs | Security metrics and alerts | Centralized audit, alerts, and incident runbook |
| Plugins | Sample plugins | Version pinning and scanning | Allowlist, checksums, review, and patching |
| Admin access | Local developer | Role-based | MFA/SSO, bastion, and approval |

Do not carry lab configurations into production. `PLAINTEXT`, shared credentials, wildcard ACLs, and open REST APIs may be convenient for testing, but they do not establish an adequate trust boundary.

## 20. Trust Boundary Review Checklist

When reviewing a Kafka deployment, check:

1. Are data, metadata, credentials, and management endpoints needing protection inventoried?
2. Are the data plane, control plane, and management plane clearly classified?
3. Do producers/consumers access only the required client listener?
4. Is the broker-to-broker listener separated and secured?
5. Is the KRaft controller listener restricted from the client network?
6. Does `advertised.listeners` advertise the correct addresses for each network zone?
7. Is TLS enabled for sensitive data and internal traffic?
8. Is hostname verification enabled and do certificates have accurate SANs?
9. Does authentication assign a separate principal per workload?
10. Does authorization enforce least-privilege ACLs for topics and consumer groups?
11. Are super users minimal, protected, and audited?
12. Are Connect REST, Schema Registry API, and JMX secured independently?
13. Do plugins come from trusted sources with version pinning and checksums?
14. Do Connect workers have egress policies restricting destinations?
15. Are secrets excluded from source code, images, logs, and artifacts?
16. Are rotation and revocation plans in place for certificates/tokens?
17. Do internal topics have appropriate ACLs, replication, and retention?
18. Do data at rest and backups have encryption/access controls?
19. Are ACL, topic, connector, and schema changes audited?
20. Is there a runbook for compromised principals or management APIs?

## 21. Hands-On Exercises

### Exercise 1: Map Trust Boundaries

1. Draw producers, consumers, brokers, KRaft controllers, Connect, Streams, Schema Registry, and databases.
2. Label the data plane, control plane, and management plane.
3. Draw each network connection.
4. Note the principal and resources each component accesses.
5. Identify the three highest-risk trust boundaries.
6. Propose firewall rules, TLS, and ACLs for each boundary.

### Exercise 2: Compare Security Protocols

1. Create a local Kafka lab.
2. Connect using `PLAINTEXT` and then `SASL_SSL`.
3. Inspect client and server configurations.
4. Explain which protocol encrypts traffic and which authenticates the principal.
5. Test a certificate hostname mismatch.
6. Restore the proper certificate/SAN and verify the TLS handshake.

### Exercise 3: Least-Privilege ACLs

1. Create principal `orders-producer`.
2. Grant `Write` and `Describe` for the `orders` topic.
3. Use that principal to send records successfully.
4. Attempt to read the topic and confirm denial if `Read` was not granted.
5. Create principal `orders-consumer`.
6. Grant `Read` on the topic and the `orders-service` group.
7. Verify the consumer can read only the required resources.

### Exercise 4: Separate Listeners

1. Configure `CLIENT` and `INTERNAL` listeners in a lab environment.
2. Choose protocols for each listener.
3. Set `advertised.listeners` appropriately for client networks.
4. Confirm producers connect to `CLIENT`.
5. Confirm broker replication uses `INTERNAL`.
6. Verify the controller listener is not exposed to client applications.

### Exercise 5: Secure Connect REST

1. Start Connect in distributed mode.
2. List accessible REST endpoints.
3. Place the REST API behind a protected network boundary.
4. Enable authentication/TLS according to your deployment mechanism.
5. Create a connector using an authorized principal.
6. Attempt to update the connector using an unauthorized principal.
7. Inspect audit and worker logs.

### Exercise 6: Handle a Leaked Credential

1. Create a dedicated service account for a lab producer.
2. Simulate a credential leak in a test environment.
3. Revoke or rotate the credential.
4. Narrow ACLs if needed.
5. Verify the old producer cannot connect.
6. Verify the new producer works with the new credential.
7. Document the procedure and recovery time.

## 22. Self-Check Questions

1. What components make up the attack surface in a Kafka deployment?
2. How do the data plane, control plane, and management plane differ?
3. Why should workloads in the same subnet not be assumed trustworthy?
4. What does TLS protect, and what does it not solve?
5. How do `PLAINTEXT`, `SSL`, `SASL_PLAINTEXT`, and `SASL_SSL` differ?
6. How does authentication differ from authorization?
7. How does SCRAM differ from `SASL/PLAIN`?
8. How does mTLS authenticate clients?
9. Why should principals be separate per workload?
10. What role does `StandardAuthorizer` play in KRaft?
11. Which ACLs does a producer need to write to a topic?
12. Which permissions does a consumer need on topics and groups?
13. Why must `super.users` be restricted?
14. Why should the controller listener not be exposed to clients?
15. How does `advertised.listeners` affect connections after bootstrap?
16. How are the Connect REST API and Kafka broker ACLs two separate security layers?
17. Why are connector plugins part of supply-chain risk?
18. How should secrets be stored and rotated?
19. Does TLS encrypt log files on disk?
20. When a credential is leaked, what should be collected and handled before recovery?

## Conclusion

Kafka security must be designed around real trust boundaries and data flows. Broker listeners, inter-broker traffic, KRaft controllers, Connect REST, Schema Registry, JMX, plugins, secret providers, and external systems are all surfaces requiring control.

TLS protects data in transit; SASL or mTLS authenticates identity; ACLs and `StandardAuthorizer` limit what a principal can do on topics, groups, and resources. Network segmentation reduces reachability, while secret management, certificate rotation, plugin review, auditing, and monitoring maintain security throughout the system lifecycle.

No single configuration protects all of Kafka. Start with an asset inventory and threat model, separate the data/control/management planes, grant least-privilege permissions, secure KRaft and REST endpoints, and test both allowed paths and denied access. When an incident occurs, revoke identities, limit scope, preserve audit evidence, and verify data before bringing the system back into service.

## Key Terms

| Term | Meaning |
|---|---|
| Attack surface | The set of points where an actor can interact with the system and create risk. |
| Trust boundary | A boundary between components or zones with different levels of trust. |
| Data plane | The plane that transmits and processes records. |
| Control plane | The plane coordinating brokers, controllers, and cluster metadata. |
| Management plane | REST APIs, JMX, admin UIs, and operational tooling. |
| Threat model | Modeling assets, actors, data flows, threats, and controls. |
| TLS | Protocol that encrypts and protects connection integrity. |
| mTLS | TLS requiring both server and client to authenticate via certificates. |
| SASL | Framework for authenticating clients to Kafka. |
| SCRAM | SASL mechanism using challenge-response based on username/password. |
| OAuthBearer | SASL mechanism using bearer tokens from an identity provider. |
| Authentication | Verifying a principal's identity. |
| Authorization | Checking whether a principal has permission to perform an operation on a resource. |
| ACL | Authorization rules for a principal on Kafka resources. |
| `StandardAuthorizer` | Standard Kafka authorizer in KRaft for evaluating ACLs. |
| Listener | Endpoint a broker binds to accept connections per protocol/security policy. |
| `advertised.listeners` | Addresses a broker advertises in metadata for clients to connect to. |
| KRaft controller listener | Listener dedicated to broker/controller control-plane communication. |
| Secret rotation | Replacing credentials, tokens, or keys periodically or upon incident. |
| Supply-chain security | Controlling provenance, dependencies, and integrity of plugins/images. |
| Least privilege | Granting only the minimum permissions needed for a principal's task. |
| Data at rest | Data stored on disks, volumes, backups, or snapshots. |
| Audit trail | A record capturing actor, action, resource, timestamp, and outcome. |
