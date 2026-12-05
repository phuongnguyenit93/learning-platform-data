# TLS Between Manager and Workers in Spring Batch Scaling Operations

> **Chapter:** Security  
> **Topic:** TLS Between Manager and Workers  
> **Context:** Spring Batch **5.2.x**, Java 17, Spring Boot **3.4.x**, Spring Integration/Spring AMQP, and RabbitMQ for illustration.  
> **Goal:** Design and test TLS/mTLS for **remote partitioning** and **remote chunking**, ensuring endpoint authentication, transport security, message authorization, certificate rotation, safe retry/restart, and operation across multiple JVMs/worker pods.

## 1. Why Is TLS Needed When Scaling Spring Batch?

In a single-JVM job, the reader, processor, and writer exchange data through Java method calls. When running the **manager** and **workers** across multiple JVMs/pods, execution requests, data chunks, and replies travel across the network or middleware.

Information that may appear on the communication channel includes:

- `JobExecutionId`, `StepExecutionId`, step/partition name, correlation ID.
- `ExecutionContext` containing file URIs, ranges, source version, business date.
- With remote chunking, `ChunkRequest` may contain **serialized business items**, including PII.
- Replies, error details, counters, processing status, and orchestration metadata.

If an attacker can observe or tamper with traffic, risks include data disclosure and spoofing/replaying messages that trigger business side effects. **TLS protects the transport**, but does not replace broker ACLs, authorization, or idempotent writers.

Security objectives:

| Objective | What TLS Provides | What Still Must Be Done |
| --- | --- | --- |
| Confidentiality | Encrypts bytes over a network hop | Protect broker disk, logs, DB, backups |
| Integrity | Detects data tampering on the hop | Message schema/business validation |
| Server authentication | Client verifies certificate chain and hostname | Trust the right CA and DNS SAN |
| Client authentication | mTLS when server requires a client cert | Map identity to permissions |
| Authorization | **Does not** grant queue or business operation permissions | RabbitMQ vhost/queue ACLs, API RBAC |
| Exactly-once business effect | **No** | Idempotency, transactions, replay/reconciliation |

**Principle:** TLS is a **necessary condition** for sensitive distributed traffic, **not a guarantee that every business message is trustworthy**.

## 2. "Between Manager and Worker" Usually Involves Two TLS Connections

Spring Batch 5.2 supports remote partitioning/remote chunking over middleware configured via Spring Integration and transport adapters. With RabbitMQ, the manager typically **does not open a direct TLS socket to the worker**.

```mermaid
flowchart LR
    M["Manager JVM / pod"] -->|"TLS #1: AMQPS"| B[("RabbitMQ broker")]
    B -->|"TLS #2: AMQPS"| W["Worker JVM / pod"]
    M -->|"TLS #3 if DB over network"| JR[("JobRepository DB")]
    W -->|"TLS #4 if DB over network"| JR
    W -->|"TLS #5 for downstream"| OUT[("Business DB/API")]
```

- **TLS #1:** Manager is the TLS client; RabbitMQ is the TLS server.
- **TLS #2:** Worker is another TLS client; RabbitMQ remains the server.
- **The broker can decrypt and store messages**, so these two TLS sessions are **hop-by-hop**, not end-to-end encryption of the payload from manager to worker.
- TLS for JDBC, HTTP, admin APIs, and broker inter-node traffic must be addressed **separately**.
- If the application uses direct HTTP/gRPC manager→worker calls, TLS on that direct channel has a different architecture; AMQPS config does not protect HTTP.

### TLS Termination Proxies Change the Trust Boundary

If a load balancer/sidecar terminates TLS and forwards plaintext to the broker, traffic **is no longer TLS-protected beyond the proxy**. Choose TLS passthrough or re-encryption to the broker when needed, and document who verifies client certificates. Do not assume the broker can inspect client certs if TLS was already terminated at a proxy.

## 3. Remote Partitioning and Remote Chunking Carry Different Data

| Characteristic | Remote Partitioning | Remote Chunking |
| --- | --- | --- |
| Request | Worker `StepExecution` / partition context | Chunk items from manager |
| Worker | May read its own input per partition | Processor/writer for the chunk |
| Sensitive payload | URIs, file/ranges, tenant, execution metadata | Serialized business items, PII |
| Reply | Worker state via messages or JobRepository polling | Chunk response / correlation |
| Primary risk | Rogue worker claiming a partition, writing to wrong scope | Eavesdropping on payloads or injected/replayed chunks |
| Where is TLS needed? | Every connection manager/worker ↔ middleware | Every connection manager/worker ↔ middleware |
| Prevents duplicate delivery? | **Not via TLS** | **Not via TLS** |

With **JobRepository polling** instead of reply messages, the manager still sends requests and workers still access the repository. Thus, TLS for the broker/DB does not disappear.

## 4. Distinguishing TLS, mTLS, Broker Authentication, and Authorization

- **TLS server verification:** Java client trusts the certificate chain and matches the SAN against the broker's actual hostname.
- **mTLS:** Server also requires the client to present a certificate and verifies the client's chain/usage.
- **AMQP SASL authentication:** Broker authenticates a user via username/password or another mechanism.
- **RabbitMQ EXTERNAL:** Plugin allowing an X.509 client certificate to act as the AMQP identity, provided **both server plugin and client mechanism** are configured.
- **Authorization:** Broker checks which resources a principal is allowed to configure, publish to, or consume from.
- **Application validation:** Worker validates message type, stepName, IDs, tenant, partition/file identity, and retry sequence.

**mTLS does not automatically create a RabbitMQ user.** You can use mTLS to verify certificates **and** still use SASL username/password at the AMQP layer. If you want **certificate-based user authentication**, enable `rabbitmq-auth-mechanism-ssl` and client `EXTERNAL`; see [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control).

Do not use `guest/guest` or whole-vhost admin accounts for production workers.

## 5. PKI: Which Certificates Are Issued to Broker and Workers?

A possible certificate hierarchy:

```mermaid
flowchart TD
    ROOT["Root CA: key protected offline/HSM"] --> ISSUER["Intermediate issuing CA"]
    ISSUER --> BR["Broker server cert<br/>SAN DNS:rabbitmq.messaging.svc.cluster.local<br/>EKU serverAuth"]
    ISSUER --> MC["Manager client cert<br/>EKU clientAuth"]
    ISSUER --> WC["Worker client cert<br/>EKU clientAuth"]
    BR --> B["RabbitMQ TLS listener"]
    MC --> M["Manager keystore"]
    WC --> W["Worker keystore"]
```

Issuance checklist:

1. **Server cert** has a SAN matching the hostname clients connect to (e.g., `rabbitmq.messaging.svc.cluster.local`). Do not rely on CN alone.
2. **Client cert** has `clientAuth` when the broker requires mTLS; each role/workload identity has its own key.
3. **Trust anchors**: Manager/worker trust only the CA issuing the server cert; the broker trusts the CA issuing client certs. Never trust all CAs unconditionally.
4. **Validity/clock**: Valid `notBefore`/`notAfter`, clocks synchronized across hosts, expiry alerts enabled.
5. **Certificate chain**: Leaf + intermediates sent completely; root private key never copied around carelessly.
6. **Key usage/EKU**: Server/client used for their intended purposes; cryptographic algorithms comply with organizational policy.
7. **Revocation/short-lived certs**: Have a plan to revoke identities and close existing sessions during an incident.
8. **Separation of environments**: Never share prod private keys, truststores, or CA admins with dev/test.
9. **Certificate versioning** is controlled to enable clean rotation and rollback.

### Keystore vs. Truststore

| Concept | Contains What? | Used By Whom? |
| --- | --- | --- |
| `client-keystore.p12` | Client private key + leaf cert + chain | Manager or worker |
| `truststore.p12` | CA/trusted certs to verify the broker | Manager/worker |
| `broker-server.key` | Broker private key | Broker only |
| `broker-server-chain.pem` | Broker cert + intermediates | Broker sends to TLS clients |
| `client-ca.pem` | CA for broker to verify client certs | Broker |
| `SSLContext` | Key/trust managers used in handshake | Java TLS stack |

Private keys must never be placed in Git, JAR/container images, `ExecutionContext`, or JobParameters. Passwords protecting keystores must also be provisioned securely; never hardcode them in repositories.

## 6. TLS Handshake and Hostname Verification

```mermaid
sequenceDiagram
    participant M as Manager TLS client
    participant B as RabbitMQ TLS server
    M->>B: ClientHello / SNI broker hostname
    B-->>M: Server certificate chain
    M->>M: Verify CA, validity, SAN hostname
    Note over M,B: If mTLS, server requests client certificate
    M->>B: Client certificate and proof of private key
    B->>B: Verify client certificate chain/usage
    Note over M,B: TLS secure channel established
    M->>B: AMQP SASL auth / vhost open
    B->>B: Broker authorization
    M->>B: Publish partition request
```

Overview diagram; does not depict every exact TLS 1.2/1.3 handshake message.

**Both peer trust verification and hostname verification must be enabled.** A certificate issued by a trusted internal CA whose SAN is `other-service.internal` **must not** be accepted when connecting to `rabbitmq.messaging.svc.cluster.local`.

`TLSv1.3` is preferred when libraries/JDK/broker support it; `TLSv1.2` may be permitted under enterprise policy. Never enable TLSv1.0/1.1 or deprecated cipher suites to work around certificate issues.

## 7. RabbitMQ TLS Listener and mTLS Requirements

Example `rabbitmq.conf` when **all** clients have migrated to TLS:

```properties
# RabbitMQ server config, NOT Spring Boot application.yml
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/client-ca.pem
ssl_options.certfile = /etc/rabbitmq/tls/broker-server-chain.pem
ssl_options.keyfile = /etc/rabbitmq/tls/broker-server.key

ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
```

Per [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl), `verify_peer` requires the server to verify the client chain, and `fail_if_no_peer_cert=true` rejects connections lacking a certificate. Configuring only a TLS port without requiring a certificate yields **server-authenticated TLS only**, not mTLS.

**Operational notes:**

- Do not disable `listeners.tcp` before verifying whether any clients, health probes, or sidecars still depend on plaintext.
- The private key file must be readable by the broker process but **not** world-readable; inspect file permissions.
- The broker server cert needs the right SAN; `cacertfile` is for the client CA, not the server leaf cert.
- If the issuer has intermediates, check chain verification and `ssl_options.depth` according to the CA hierarchy.
- RabbitMQ management HTTPS, inter-node links, and Shovel/Federation have their own TLS configurations.
- If TLS terminates at an ingress/proxy, clarify where `verify_peer`/client identity is handled.

## 8. Spring Boot 3.4: Configuring TLS/mTLS on the AMQP Client

**Spring Batch has no `spring.batch.tls.enabled` switch that applies to all workers.** TLS configuration lives on the transport adapter/`ConnectionFactory`.

Example Manager `application.yml`:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.messaging.svc.cluster.local
    port: 5671
    virtual-host: batch-prod
    username: ${RABBITMQ_MANAGER_USER}
    password: ${RABBITMQ_MANAGER_PASSWORD}
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
      key-store: file:/etc/batch/tls/manager-client.p12
      key-store-type: PKCS12
      key-store-password: ${MANAGER_TLS_KEYSTORE_PASSWORD}
      trust-store: file:/etc/batch/tls/broker-trust.p12
      trust-store-type: PKCS12
      trust-store-password: ${BROKER_TLS_TRUSTSTORE_PASSWORD}
```

Worker with a separate identity:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.messaging.svc.cluster.local
    port: 5671
    virtual-host: batch-prod
    username: ${RABBITMQ_WORKER_USER}
    password: ${RABBITMQ_WORKER_PASSWORD}
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
      key-store: file:/etc/batch/tls/worker-client.p12
      key-store-type: PKCS12
      key-store-password: ${WORKER_TLS_KEYSTORE_PASSWORD}
      trust-store: file:/etc/batch/tls/broker-trust.p12
      trust-store-type: PKCS12
      trust-store-password: ${BROKER_TLS_TRUSTSTORE_PASSWORD}
```

- Host must match the certificate SAN; do not connect by IP when the cert only has a DNS SAN.
- `key-store` holds the **client** key/cert for mTLS; `trust-store` holds the CA trusting the broker.
- `validate-server-certificate` and `verify-hostname` must remain `true`.
- Username/password are still required if using **AMQP SASL PLAIN** after mTLS; using EXTERNAL requires different client/server configuration.
- All passwords are shown as **environment variable placeholders**; never put real secrets into source control, build artifacts, or public actuator env endpoints.
- Prefer secret managers and mounted files with restricted read permissions; environment variables also carry exposure risks to anyone with process/pod inspection rights.
- If manually constructing a Spring AMQP `ConnectionFactory` instead of relying on auto-configuration, ensure it uses a proper `SSLContext` and hostname verification.

Cross-reference [Spring Boot 3.4 — Application Properties](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/index.html).

## 9. Spring Integration: TLS Lives in the Transport, Not in StepBuilder

Example **remote partitioning manager** on Spring Batch 5.2:

```java
package com.example.batch.security;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.MessageChannel;

@Configuration(proxyBeanMethods = false)
public class SecureRemotePartitionManager {

    @Bean
    Step managerStep(
            JobRepository jobRepository,
            @Qualifier("filePartitioner") Partitioner partitioner,
            @Qualifier("outgoingRequests") MessageChannel requests,
            @Qualifier("incomingReplies") MessageChannel replies) {

        return new RemotePartitioningManagerStepBuilder(
                    "managerStep", jobRepository)
                .partitioner("workerStep", partitioner)
                .gridSize(8)
                .outputChannel(requests)
                .inputChannel(replies)
                .build();
    }
}
```

**This is a skeleton illustrating the security boundary; it is not standalone-runnable:**

- Missing `filePartitioner`, `outgoingRequests`/`incomingReplies`, AMQP adapters/queue names, Job, worker step, JobRepository, datasource, and test setup.
- The Spring Integration flow must wire `MessageChannel` to AMQP adapters using a **TLS-configured `CachingConnectionFactory`**; do not let a custom factory silently default to plaintext.
- The worker also has **inbound/outbound channels** and its own transport connection to RabbitMQ. When using repository polling instead of replies, the manager may not need a reply channel, yet still must protect JDBC connections.
- `gridSize` and `partitioner` control work splitting, **unrelated to TLS authentication**.
- `StepExecutionRequestHandler` executes the worker step per contract; you must protect message origin, stepName allowlist, and JobRepository identity.
- The broker decrypts and routes messages: TLS does not replace message-level signatures or encryption if the threat model requires confidentiality from the broker itself.

```text
Batch manager builder
    → Spring Integration output channel
    → AMQP adapter / TLS-enabled ConnectionFactory
    → RabbitMQ (TLS hop #1)
    → AMQP consumer / TLS-enabled ConnectionFactory (hop #2)
    → Spring Integration input channel
    → Batch worker step / StepExecutionRequestHandler
```

## 10. Broker Authorization: Never Grant Wildcard Full Access

Example topology:

```text
vhost: batch-prod
request exchange/queue: batch.partition.requests / batch.partition.request.q
reply exchange/queue:   batch.partition.replies  / batch.partition.reply.q

manager principal:
    publish requests, consume replies

worker principal:
    consume requests, publish replies

provisioner principal:
    declare exchanges/queues/bindings/DLQ
```

| Principal | Request Resources | Reply Resources | Configure |
| --- | --- | --- | --- |
| Manager | Publish | Consume | No, if topology is pre-provisioned |
| Worker | Consume | Publish | No |
| Provisioner | Per deployment | Per deployment | Yes, audited separately |
| External applications | Denied | Denied | Denied |

RabbitMQ enforces permissions per **specific exchange/queue/vhost and operation**. An adapter that auto-declares queues at startup may require `configure` permission, so prefer **pre-provisioning** or narrow, tested ACLs. Do not treat this role table as exact `set_permissions` regex values for every topology.

**An mTLS certificate does not automatically permit publishing to any queue.** With multiple tenants, separate vhosts/authorization rather than trusting a self-declared `tenantId` header.

### Message Validation on the Worker

Even after TLS and broker auth succeed, the worker still needs to validate:

- Message type/schema/version and size limits.
- `jobName`/`stepName` belongs to an allowlist for that role.
- `JobExecutionId`/`StepExecutionId` exists in the trusted JobRepository and is still valid.
- Partition/file/range matches an approved immutable manifest.
- Tenant and source ID fall within the worker's authorized scope.
- Retries/duplicate/stale requests are handled with business idempotency/ownership.
- Never deserialize arbitrary Java objects from untrusted sources; use allowlisted formats/types.

**A broker can enforce ACLs properly yet a worker can still perform the wrong action if payloads go unvalidated.**


## 11. Creating and Distributing Truststores/Keystores Properly

In production, certificates/private keys should be issued by enterprise PKI, Vault PKI, cert-manager, or an approved key management solution. **Do not** generate production private keys during Docker image builds or at job startup without a lifecycle management policy.

A standard provisioning pipeline:

```mermaid
flowchart LR
    ISSUE["PKI issues leaf cert/chain<br/>appropriate SAN and EKU"] --> STORE["Secret manager / encrypted store"]
    STORE --> M["Mount client key/cert<br/>manager pod"]
    STORE --> W["Mount client key/cert<br/>worker pod"]
    STORE --> B["Mount server key/cert<br/>broker pod"]
    ISSUE --> TRUST["Publish trusted CA bundle"]
    TRUST --> M
    TRUST --> W
    TRUST --> B
```

**Operational procedure:**

1. Generate key pairs in a managed environment using algorithm/sizes meeting the security baseline.
2. Require certificates to include appropriate SAN and EKU; inspect Subject, Issuer, expiry, serial, and chain.
3. Issue **distinct client identities** for manager and worker; even if sharing a broker CA, still separate AMQP user/vhost permissions.
4. Issue the broker server cert with SANs for the **actual DNS names** used when connecting.
5. Package PKCS12 keystore/truststore if required by JVM/Boot configuration.
6. Distribute via secret mounts with file permissions matching container UID/GID; never copy into immutable images.
7. Never reuse the same static password across all clusters; secrets should support rotation/auditing.
8. When revoking/rotating certs, update broker trust and client trust following a rollout protocol to avoid mass outages.
9. Verify the chain/hostname with an independent TLS client before handing off to the application team.

### Inspecting a Truststore with keytool

Example **read-only** command (run in an authorized administrative environment):

```bash
# Password sourced from a securely configured environment variable.
# Do not print passwords into shell history/logs.
keytool -list -v \
  -keystore /etc/batch/tls/broker-trust.p12 \
  -storetype PKCS12 \
  -storepass:env BROKER_TLS_TRUSTSTORE_PASSWORD
```

Inspect aliases, issuer, validity, fingerprints, and chain. If importing a new CA, **verify its fingerprint over a trusted channel first**; never blindly `-noprompt` import files downloaded from unverified sources.

### Never Put Private Keys in Logs

Avoid printing:

- `openssl pkey -text` into CI logs.
- Env dumps containing `*_PASSWORD`.
- Entire Spring `Environment` or unprotected actuator env/configprops.
- PEM private keys or base64 `.p12` contents in tutorials/chats/incident tickets.
- Private keys in `StepExecutionContext`/batch metadata.

Public certificates can have their fingerprints/expiry checked under appropriate permissions, but **private keys are never debug data**.

## 12. Java SSL Bundles and Configuration Options in Spring Boot

Spring Boot 3.4 provides **named SSL bundles** via `spring.ssl.bundle`. Bundles are useful when multiple clients reuse key/trust material, though each integration must support bundle references.

Example configuration **replacing** the direct `rabbitmq.ssl.key-store/trust-store` settings from section 8:

```yaml
spring:
  ssl:
    bundle:
      jks:
        manager-broker:
          keystore:
            location: file:/etc/batch/tls/manager-client.p12
            type: PKCS12
            password: ${MANAGER_TLS_KEYSTORE_PASSWORD}
          truststore:
            location: file:/etc/batch/tls/broker-trust.p12
            type: PKCS12
            password: ${BROKER_TLS_TRUSTSTORE_PASSWORD}
  rabbitmq:
    host: rabbitmq.messaging.svc.cluster.local
    port: 5671
    username: ${RABBITMQ_MANAGER_USER}
    password: ${RABBITMQ_MANAGER_PASSWORD}
    ssl:
      enabled: true
      bundle: manager-broker
      validate-server-certificate: true
      verify-hostname: true
```

**This is an alternative option—do not arbitrarily mix multiple SSL config sources at the same time.** Field names `spring.rabbitmq.ssl.bundle` and `spring.ssl.bundle.jks` are supported in Spring Boot 3.4; if the application creates ConnectionFactory manually or uses another Spring Boot version, check the actual auto-configuration.

See [Spring Boot 3.4 — SSL Bundles](https://docs.spring.io/spring-boot/3.4/reference/features/ssl.html).

### There Is No Default "Universal SSL Bundle for Everything"

RabbitMQ, JDBC, Kafka, HTTP clients, and server connectors can use different SSL contexts. A bundle attached to RabbitMQ **does not automatically configure TLS for the PostgreSQL JobRepository** or a downstream RestClient.

If multiple services share the same broker CA, trust anchors can be shared, yet **private keys should never be shared** across roles merely to reduce file counts.

## 13. Container/Kubernetes: Mount Secrets Instead of Baking into Images

A Pod manifest illustrating how to mount **pre-provisioned certificates**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: batch-worker
  template:
    metadata:
      labels:
        app: batch-worker
    spec:
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: example.invalid/batch-worker:versioned-digest
          volumeMounts:
            - name: broker-tls
              mountPath: /etc/batch/tls
              readOnly: true
          env:
            - name: SPRING_RABBITMQ_HOST
              value: rabbitmq.messaging.svc.cluster.local
            - name: WORKER_TLS_KEYSTORE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: batch-worker-tls-password
                  key: password
      volumes:
        - name: broker-tls
          secret:
            secretName: batch-worker-tls
            defaultMode: 0440
```

**Notes before use:**

- `batch-worker-tls` and `batch-worker-tls-password` are placeholder names; create them via approved secret management.
- `image: example.invalid/...` is a placeholder, not an existing image. In production, pin image digests and verify supply chain integrity.
- `defaultMode: 0440` only works if the container's UID/GID has read access to the file; verify `securityContext`/`fsGroup` instead of changing permissions to `0777`.
- Secrets passed as environment variables still risk exposure via process inspection/diagnostics by authorized users; mount passphrase files and use suitable secret integrations when higher assurance is required.
- Never put cert files or passwords in public ConfigMaps; never commit base64 Secret values to Git without encryption and approval workflows.
- `automountServiceAccountToken: false` is appropriate if the worker does not call the Kubernetes API; if it does, grant minimal ServiceAccount/RBAC rather than cluster-wide defaults.
- Each manager/worker needs its own mounts matching its certificate role. This example illustrates a **worker**.
- Verify TLS material reload logic when secret volumes change; **file rotation does not mean connection pools are already using the new cert**.
- NetworkPolicy should restrict worker egress to required broker/DB/monitoring endpoints, and manager egress accordingly; TLS and network isolation complement each other.

### What Happens When a Pod Is Rescheduled?

The new pod must mount valid secret versions and connect over AMQPS before receiving partition/chunk requests. If the TLS handshake fails, the worker should **fail readiness and refuse to consume**, rather than silently falling back to `amqp://...:5672`.

## 14. Certificate Rotation Without Disrupting Large Jobs

Remote Spring Batch jobs can run for hours or days; certificates will expire and connections may reconnect during broker/network interruptions. **Simply replacing key files on a volume does not guarantee Java SSLContext/ConnectionFactory will automatically reload them.**

### Staged Rotation Workflow

```mermaid
flowchart TD
    A["Check current chain, expiry, and consumers"] --> B["Publish new CA into trust bundle<br/>during overlap window"]
    B --> C["Controlled reload/restart<br/>of trust material"]
    C --> D["Issue new server/client leaf certs"]
    D --> E["Rolling broker / manager / worker<br/>reconnect over TLS"]
    E --> F{"All connections using valid certs?<br/>queues and jobs healthy?"}
    F -->|No| R["Controlled rollback<br/>retain both needed trust roots"]
    F -->|Yes| G["Revoke old CA/cert per policy<br/>after grace period"]
```

Execute **step by step**:

1. Inventory: broker endpoints, server certs, client identities, job windows, and persistent connections.
2. Publish a trust bundle containing **both the current CA and the new CA** before changing leaf certs (if rotating the CA).
3. Roll out the trust bundle to both manager and workers; verify it is actually loaded into SSL contexts.
4. Issue new leaf certs for the broker/server with matching SANs; issue new client certs for manager/workers.
5. Perform rolling restarts/reconnects within capacity budgets; monitor consumers, outstanding chunks/partitions, and business DB writes.
6. Run negative tests: expired or revoked old certs must fail as expected by policy.
7. Remove the old CA only after confirming no components still depend on it.

**Important:** Established TLS connections may continue using their existing session until disconnected or rekeyed depending on the implementation; revoking/rotating a certificate is not an instant kill switch for all active sessions. To block a compromised client, combine disabling the principal, closing broker connections, rotating secrets, and revoking the cert.

### Avoid Killing All Workers Simultaneously

In remote partitioning, killing all worker pods at once can leave jobs `STARTED` and in-flight StepExecutions without replies. Use draining, leases/fencing, restart policies, and idempotent writers. TLS rotation is an operational event, **never a reason to bypass checkpoints or reconciliation**.

## 15. TLS Works, Yet the Broker Can Still Hold Plaintext

TLS protects bytes on the network hop. The broker can still:

- Receive messages and persist data on disk or quorum queues.
- Write headers, routing keys, exceptions, or partial payloads into logs/traces.
- Expose messages via management APIs or admin tools.
- Retain backups containing queue contents.
- Forward messages to another broker/cluster via Federation/Shovel with its own transport security.

Therefore, for sensitive data:

- Minimize message payloads: remote partitioning sends **resource IDs/versions** rather than raw secrets or credentialed paths.
- Never pass passwords/JWTs/cloud access keys via `ExecutionContext`, headers, or `JobParameters`.
- With remote chunking, send only the fields the worker actually needs, avoiding overly broad object serialization.
- Configure broker encryption at rest, volume permissions, backup retention, and access auditing according to risk assessment.
- Limit message TTL/DLQ/retention and management access permissions.
- If the broker **must not see message contents**, use **application-level encryption** with separate key management; TLS between client and broker does not satisfy that requirement.

### "Enabling TLS" Does Not Mean "Compliant with Data Classification"

If sources contain PII or financial data, evaluate data classification, data minimization, tenancy, log redaction, and incident response alongside TLS. Never use `ChunkRequest` to ship an object containing private keys or DB connection strings.

## 16. How Does TLS Affect Retry, Restart, and Remote Delivery?

When a TCP/TLS connection drops:

```text
t0  Manager publishes ChunkRequest #42
t1  Worker receives request over AMQPS
t2  Worker commits business DB
t3  TLS connection resets before ACK/reply reaches manager
t4  Broker may redeliver per queue/ack policy
t5  Another worker reprocesses request #42
```

**TLS ensures confidentiality/integrity per connection, not exactly-once delivery.** A handshake/reconnect error after commit can turn into duplicate delivery.

| Failure Point | Symptom | Safe Action |
| --- | --- | --- |
| Before broker accepts publish | Client sees publish fail or ambiguous outcome | Publisher confirms/reconciliation before retry |
| Broker received, client lost confirm | Ambiguous publish outcome | Stable message/business key, deduplication |
| Worker received, not yet business-committed | Message requeued per transport contract | Retry/rollback and validation |
| After business commit, before ACK | Message redelivered | Idempotent writer, same business event key |
| Manager lost reply | Unknown terminal execution state | Repository/worker reconciliation, correlation |
| TLS lost during cert rotation | Consumer disconnect/reconnect | Bounded backoff, liveness/heartbeat, no plaintext fallback |

**Never use `jobExecutionId` alone as a business idempotency key**: a restart creates a new JobExecution; the same business event must still be recognized as the same event. Do not treat a Batch Step's `retryLimit(3)` as a cap on total broker redeliveries or TLS reconnection attempts.

### Distinguish Three Layers of Retry

- **Transport retry/reconnect:** Attempts to re-establish the TLS/AMQP connection.
- **Broker redelivery:** Redelivers unacknowledged messages; can multiply physical processing attempts.
- **Spring Batch retry/restart:** Re-executes items/chunks/steps per policy and JobRepository.

These three layers have different scopes and can compound load. Track attempt counts separately instead of using one vague "retry_total" counter.

## 17. TLS Handshakes and Connection Pooling: Performance Tuning

TLS introduces overhead during handshakes, cryptographic operations, and certificate verification. However, for large Batch workloads, **bottlenecks are usually I/O, DB, processors, or queues**, so do not automatically blame every throughput drop on TLS.

Metrics to measure:

| Metric | Meaning Under TLS Changes |
| --- | --- |
| AMQP connection establishment p95 | TLS handshake and broker authentication |
| TLS handshake failure/retry rate | Cert/CA/protocol/clock mismatch |
| Active AMQP connections/channels | Connection churn or misconfigured pooling |
| Message round-trip latency | Transport + queue + worker processing |
| Manager pending replies | Broker congestion, slow workers/lost replies |
| Worker CPU and GC | Crypto + serialization + workload |
| Broker CPU/socket stats | TLS and routing throughput |
| DB goodput/lock waits | Is another bottleneck dominating? |
| Redelivery/duplicate no-ops | Connection drops during commit/ACK |
| End-to-end job elapsed | Real SLO, not just handshake time |

### Avoid Opening a TLS Connection per Item

If every item/chunk opens a `new ConnectionFactory / new connection`, handshake counts and resource usage spike. Spring AMQP `CachingConnectionFactory` reuses connections/channels per contract; configure pooling and lifecycle properly.

**Do not keep TLS sessions open indefinitely to avoid rotation.** Connection pooling must pair with a certificate rotation/reload protocol and reconnect testing. Any change to timeouts, heartbeats, or reconnect backoff should be tested against the broker under load.

### TLS and Connection Churn Across Many Partitions

A remote partition worker processes many partitions over **a few long-lived AMQP connections**. Raising `gridSize` from 8 to 64 normally increases request/response volume, **not necessarily creating 64 TLS handshakes** if the connection factory is cached properly. If handshake counts scale linearly with item counts, inspect whether the application is mistakenly creating a connection per request.

## 18. JDBC/HTTP Connections Must Also Be Protected: Not Just AMQPS

Example where a remote worker reads a source via JDBC and writes to a downstream API:

```mermaid
flowchart TD
    B["Broker over AMQPS"] --> W["Worker JVM"]
    W -->|"JDBC TLS + DB auth"| SRC[("Source DB")]
    W -->|"HTTPS/mTLS + API auth"| API["Downstream service"]
    W -->|"JDBC TLS + DB auth"| JOB[("JobRepository")]
```

AMQPS to the broker **does not protect**:

- Direct JDBC connections to PostgreSQL/Oracle/MySQL.
- HTTP/gRPC calls from workers to enrichment/payment services.
- Object storage GET/PUT from workers.
- Inter-node traffic inside a RabbitMQ cluster.
- Kubernetes control-plane API or metrics endpoints.

Configure TLS for each driver/protocol according to its own documentation, verifying hostnames/CAs/auth rather than merely toggling `ssl=true` without verifying certificate policy.

### DB Authorization

The manager and workers may share access to `JobRepository`, yet **must not hold DDL/superuser privileges by default**. Separate migration/admin roles from runtime SQL roles when supported. When workers process multi-tenant data, partition ownership and business authorization must still be enforced in the application; JDBC TLS does not replace row-level policies.

## 19. Security Monitoring Without Leaking Secrets

A structured log for TLS/broker events needs enough correlation for investigation without exposing private keys or certificate PEMs:

```text
event=AMQP_TLS_CONNECTED
role=worker brokerHost=rabbitmq.messaging.svc.cluster.local
protocol=TLSv1.3 cipherFamily=approved
connectionRole=consumer
certExpiresInDays=23
outcome=SUCCESS

event=AMQP_TLS_HANDSHAKE_FAILED
role=manager brokerHost=rabbitmq.messaging.svc.cluster.local
reason=HOSTNAME_MISMATCH
outcome=REJECTED

event=AMQP_AUTHORIZATION_DENIED
role=worker vhost=batch-prod operation=publish
resourceClass=unexpected_exchange
outcome=DENIED
```

This is an **illustrative log schema**, not default output from Spring Batch, Spring AMQP, or RabbitMQ. Collecting negotiated TLS protocols/ciphers/cert expiry may require specific listeners/instrumentation; do not fabricate fields without an actual measurement source.

Useful metrics:

- `amqp_tls_handshake_fail_total` by role/reason.
- `amqp_tls_connection_active` by role/broker class.
- `tls_certificate_days_to_expiry` by **stable workload role**, without serial/cert fingerprint labels.
- `amqp_reconnect_attempt_total` and `amqp_auth_failure_total`.
- `broker_permission_denied_total`.
- `batch_remote_request_inflight`, `batch_remote_reply_timeout_total`.
- `batch_remote_redelivery_total`.
- `batch_business_duplicate_noop_total` and reconciliation mismatches.
- `batch_job_failed_total` due to transport-related failures (when properly classified).

**Do not log:** private keys, keystore passwords, raw authorization headers, raw serialized business payloads, full `ExecutionContext` containing credentials, or TLS debug output that exposes secrets in production.

### Metric Labels

Use `jobName`, `role`, `outcome`, and `brokerCluster` where cardinality is bounded. Never attach `JobExecutionId`, `StepExecutionId`, `fileId`, `certificate serial`, or `messageId` as Prometheus labels across millions of messages. Details belong in structured logs/traces with proper retention and access controls.


## 20. Testing Handshakes with OpenSSL and Isolating Failures

Before running a real JobExecution, test the broker TLS listener from the **same network namespace** or a test client holding equivalent trust material. Run these checks only in authorized environments; never copy production private keys to personal laptops for debugging.

Example **Linux shell** when the broker requires mTLS, using a securely provisioned test PEM client key:

```bash
openssl s_client \
  -connect rabbitmq.messaging.svc.cluster.local:5671 \
  -servername rabbitmq.messaging.svc.cluster.local \
  -verify_hostname rabbitmq.messaging.svc.cluster.local \
  -verify_return_error \
  -CAfile /secure/test-ca/broker-ca.pem \
  -cert /secure/test-client/manager-client.pem \
  -key /secure/test-client/manager-client.key \
  -brief < /dev/null
```

- `-servername` sends SNI; `-verify_hostname` checks that server identity matches SAN.
- `-CAfile` must contain the valid broker CA, not a certificate downloaded from an unverified source.
- `-cert` and `-key` are solely a properly authorized test client identity when the broker requires mTLS.
- `-brief` requires OpenSSL support; adjust for your actual version.
- A successful handshake **does not prove** AMQP login, vhost ACLs, or queue publish/consume will succeed.
- Never enable `-debug` or TLS key logging in production without leak controls.

If the application uses PKCS12, there is no need to export a **production private key** to PEM just to debug; use a test client identity and approved logs/traces instead.

### Inspecting Certificate Metadata Without Reading Private Keys

```bash
openssl x509 \
  -in /secure/test-ca/broker-server.pem \
  -noout -subject -issuer -dates -ext subjectAltName
```

Fields to inspect: issuer/chain, SAN, validity, serial/fingerprint, and EKU. If files are malformed or have wrong permissions, fix provisioning—**never fix by disabling certificate validation**.

### Distinguishing Errors

| Error | Common Cause | Verification Step |
| --- | --- | --- |
| `PKIX path building failed` | Truststore missing right CA/intermediate | Client truststore and broker chain |
| `No subject alternative DNS name matching` | Hostname does not match SAN | DNS/SNI/SAN; reissue cert |
| `certificate_unknown` | One peer does not trust the presented cert | Check both client and broker logs |
| `bad_certificate` | Cert wrong issuer/EKU/format | Chain, key usage, issuance |
| `handshake_failure` | Protocol, cipher, client cert, or CA mismatch | Compare supported TLS configurations |
| `unknown_ca` | CA not trusted on one side | Identify which side rejected |
| `connection refused` | Wrong broker listener/port/network | Service/DNS/firewall/network policy |
| Handshake OK, login denied | Wrong AMQP SASL/EXTERNAL user | Broker auth logs and principal |
| Login OK, publish denied | Vhost/queue/exchange permissions | Broker ACLs/bindings |
| Fails only after cert rotation | Stale SSLContext, trust bundle not reloaded | Which certificate client/broker actually uses |
| Manager STOPPING after disconnect | Reply/ACK outcome unclear | JobRepository/worker/business reconciliation |

Do not automatically blame every `SSLHandshakeException` on an expired cert. Pinpoint whether the error lies in **TCP, TLS, SASL, ACLs, message handling, or business transactions**.

## 21. Negative Tests: Rejecting Misconfigured or Invalid Identities

TLS/mTLS testing must include **both positive and negative tests**. An application connecting successfully with a valid certificate does not prove it will reject a spoofed endpoint.

| Case | Fault Injection | Expected Outcome |
| --- | --- | --- |
| A | Broker cert valid CA/SAN and valid client cert | TLS handshake SUCCESS |
| B | Server cert from unknown CA | Handshake FAIL |
| C | Server cert valid CA but wrong SAN | Hostname verification FAIL |
| D | Expired/not-yet-valid server cert | Handshake FAIL |
| E | Client missing certificate, broker requires mTLS | Handshake FAIL |
| F | Client cert signed by CA not trusted by broker | Handshake FAIL |
| G | Client cert has wrong key usage/EKU | Rejected per TLS stack/security policy |
| H | No overlapping TLS protocols/ciphers | Handshake FAIL |
| I | TLS valid, wrong AMQP SASL password | AMQP auth FAIL |
| J | mTLS valid, account lacks queue permission | Publish/consume DENIED |
| K | Worker uses manager principal lacking worker ACL | Consume request DENIED |
| L | TLS listener down, plaintext listener still open | Application FAIL, no fallback |
| M | Add CA-B to trust bundle | New cert from CA-B accepted |
| N | Remove CA-A after cutover | New handshakes with CA-A cert rejected |
| O | Connect by IP when cert only has DNS SAN | Hostname verification FAIL |
| P | Pod mounts wrong keystore/truststore | Startup/connect FAIL |
| Q | Request has wrong stepName/tenant despite valid broker auth | Application validation FAIL |
| R | TLS connection drops after DB COMMIT | Redelivery causes no duplicate business effect |

**Never** run tests in production by disabling hostname/cert verification. Test in isolated environments and record expected failures.

### Verifying Whether mTLS Is Actually Enforced

If a client connects without sending `-cert/-key` to an endpoint claimed to be "mTLS required," check:

1. Are you hitting the intended hostname/port/listener?
2. Were RabbitMQ `ssl_options.verify` and `fail_if_no_peer_cert` loaded?
3. Is a proxy terminating TLS and hiding client identity?
4. Did the application fall back to another plaintext port?
5. Do AMQP server logs show evidence of peer certificate verification?

TLS encryption **does not** imply the server authenticated the client by certificate.

## 22. Integration Testing: Both TLS and Batch Results Must Be Correct

An end-to-end test for **remote partitioning** can follow this contract:

```text
Given:
  Immutable manifest M
  One manager and at least two worker JVMs/pods
  RabbitMQ AMQPS listener, mTLS, and broker ACLs
  Trusted JobRepository
  Business writer idempotent by event key

When:
  Manager launches a JobInstance with manifest M
  Manager publishes StepExecutionRequest over TLS session #1
  Worker consumes over TLS session #2
  Worker executes the exact StepExecution/partition range and COMMITs
  Manager receives reply or polls JobRepository

Then:
  Every partition matches its exact input range/version
  All eligible business keys appear exactly once
  No missing/duplicate/altered effects
  Job/Step terminal statuses match reality
  Both network hops verify CA/SAN/client policy
  No AMQP plaintext fallback
```

Remote chunking is similar, additionally verifying serialized items, chunk reply correlation, broker ACKs, and lost replies. Standalone `openssl s_client` tests **do not replace** end-to-end Batch tests.

### Injecting Faults After COMMIT, Before ACK

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant DB as Business DB
    M->>B: ChunkRequest #42 over AMQPS
    B->>W: Deliver #42 over TLS
    W->>DB: Business COMMIT
    Note over W,B: Drop TLS connection before ACK/reply
    B->>W: Redeliver on reconnect per policy
    W->>DB: Duplicate-safe no-op / payload verify
    W-->>M: Correlated reply
```

Test assertions:

- An event must not be re-applied after replay if already committed.
- Same business key with different payload must trigger a conflict/failure rather than being masked by `ON CONFLICT DO NOTHING`.
- JobRepository must not be forced to `COMPLETED` while replies are unknown or workers are still in-flight.
- Workers must only execute valid StepExecution/partitions in JobRepository/manifest.
- Reconnects after rotation use the new certificate/CA/trust policy.
- Never spawn a new JobInstance via a random `run.id` just to bypass failed/restarted executions.

For tests involving worker threads or separate JVMs, `@Transactional` on a JUnit method **does not automatically cover** worker transactions. Input setup must commit before launching; assertions run after terminal completion/reconciliation.

## 23. Direct Manager-Worker HTTPS/mTLS: Not AMQPS

If an application builds **custom HTTP/gRPC remote invocation**, workers may act as TLS servers and the manager as the TLS client. This differs from broker-mediated AMQP, requiring TLS on both client and server sides.

Example Spring Boot **worker HTTP server**:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/etc/batch/tls/worker-server.p12
    key-store-type: PKCS12
    key-store-password: ${WORKER_SERVER_KEYSTORE_PASSWORD}
    trust-store: file:/etc/batch/tls/manager-client-ca.p12
    trust-store-type: PKCS12
    trust-store-password: ${MANAGER_CA_TRUSTSTORE_PASSWORD}
    client-auth: need
```

**This is solely an HTTPS transport server example; Spring Batch does not auto-generate a remote step HTTP endpoint from this YAML.** The manager needs an SSLContext/client cert and hostname verification; the application needs API authentication/authorization, step allowlists, replay protection, and business validation.

Minimum requirements:

1. Worker server certificate has a SAN matching the service DNS name.
2. Manager performs server trust + hostname verification.
3. `client-auth: need` requires the manager client certificate during TLS handshake.
4. Worker API allows only principals authorized for that JobExecution/StepExecution/tenant.
5. Schema/versioning, correlation IDs, request timeouts, and idempotent retries are present.
6. If behind an ingress/mesh proxy, understand trust termination/bypass accurately.
7. Port 8443 is illustrative; never expose management endpoints under the same privileges as the worker API.

## 24. JMS, Kafka, and Service Mesh: Transport-Specific TLS

Spring Batch remote integration is not limited to RabbitMQ.

| Transport | Where Does TLS Live? | What Must Be Protected |
| --- | --- | --- |
| RabbitMQ AMQP | RabbitMQ `ConnectionFactory` and broker TLS listener | CA/SAN, mTLS/SASL, vhost/queue/exchange ACLs |
| JMS/Artemis | Vendor-specific `ConnectionFactory` and broker SSL transport | Destinations, credentials, trust chain |
| Kafka | Kafka `security.protocol`/`ssl.*` and listeners | Broker identity, keystore/truststore, topic ACLs |
| HTTP/gRPC | Client SSLContext and worker HTTPS server | Client/server certs, per-method RBAC |
| Service mesh | Sidecar mTLS policy and workload identity | Enforcement mode, no bypass, identity propagation |

For Kafka, do not use `spring.rabbitmq.ssl.*`; a Kafka client can use `security.protocol=SSL` or `SASL_SSL` with its corresponding truststore/keystore. For JMS, TLS config is vendor-dependent; there is no universal `spring.jms.tls.enabled` property across all JMS brokers.

### Is a Service Mesh Enough?

Mesh `STRICT mTLS` can protect sidecar-to-sidecar traffic, yet you must verify application→sidecar, sidecar→broker, broker admin API/JDBC, and bypass paths. A mesh also **does not replace** broker ACLs or business message validation.

If the broker is an external service outside the mesh or TLS terminates at a load balancer, protect the remaining hop according to the threat model. Mesh certificate rotation and application AMQPS rotation may follow **two separate lifecycles**.

## 25. Runbook When Manager/Worker Fails to Connect over TLS

A safe investigation sequence:

1. Determine whether the manager, worker, or both are failing and identify the flow type (remote partitioning/chunking).
2. Check DNS, service discovery, port 5671, network policies, and broker listeners.
3. Verify certificate chain/issuer/expiry/SAN/EKU, keystore/private key, and mount permissions.
4. Verify the actual running configuration: right env/profile, `ssl.enabled`, cert verification, and hostname check.
5. Use an independent TLS client to isolate TCP/TLS errors.
6. Once the handshake succeeds, check SASL/EXTERNAL user, virtual host, and broker permissions.
7. Check whether Spring Integration channels/adapters use the right TLS ConnectionFactory.
8. If certs were recently rotated, inspect SSLContext caches, stale sessions, and new handshakes.
9. Check JobRepository, StepExecutions, worker heartbeats, and broker in-flight/unacked/replies.
10. Reconcile business DB effects if a COMMIT occurred before ACK/reply was lost.
11. Choose reconnect, drain, restart, cert/CA rollback, or failover per policy; avoid replaying data lacking idempotency.
12. Add expiry alerts/negative tests and update the runbook.

| Symptom | Common Cause | **What NOT to Do** |
| --- | --- | --- |
| PKIX error | Missing CA/chain | Trust-all manager |
| Hostname mismatch | Wrong SAN | `verify-hostname: false` |
| Broker bad_certificate | Client cert missing/wrong EKU/issuer | Disable `fail_if_no_peer_cert` in production |
| TLS OK but auth fails | SASL user/EXTERNAL mismatch | Use `guest` |
| Auth OK but publish denied | Wrong vhost/ACL | Grant wildcard admin |
| Only workers fail | Keystore/trust config differs from manager | Copy manager private key to workers |
| Rotation done but old cert still used | SSLContext/cache not reloaded | Delete Batch metadata |
| Job STARTED even though process died | Stale in-flight/metadata | Force `BATCH_JOB_EXECUTION.STATUS=COMPLETED` |
| Broker redeliveries rising | Lost ACK after DB COMMIT | Retry with a new business ID |
| CPU spike after TLS rollout | Handshake churn or crypto contention | Disable TLS before profiling |

When a job nears a hard deadline, TLS resets can prolong `STOPPING`. **An accepted `JobOperator.stop()` does not prove remote workers have stopped.** Inspect broker in-flight messages and business effects, then perform controlled recovery.

## 26. Hands-On Labs and Fault Injection

**Lab A — Threat-model.** Diagram manager→broker→worker and metadata/business DBs; mark all TLS hops, plaintext at the broker, and where at-rest encryption is needed.

**Lab B — Server-auth TLS.** Run a broker TLS test where the client verifies CA/SAN without requiring a client cert yet, to see the difference from mTLS.

**Lab C — Enforce mTLS.** Enable `verify_peer` and `fail_if_no_peer_cert=true`; clients without a cert must be rejected.

**Lab D — SAN mismatch.** Issue server cert for DNS A while client connects to DNS B; keep hostname verification enabled and observe failure.

**Lab E — Wrong CA.** Use a truststore lacking the broker's issuer; verify handshake fails, then fix CA/chain.

**Lab F — Missing private key.** Mount only the public client cert; TLS client-auth must fail—do not copy another role's key.

**Lab G — Expiry.** Use an expired/not-yet-valid test cert; verify pre-expiry alerts and TLS handshake failure.

**Lab H — Intermediate chain.** Broker omits an intermediate certificate; fix the chain and verify the result.

**Lab I — EKU.** Use a client cert lacking `clientAuth` when policy requires it; verify rejection by the TLS stack.

**Lab J — TLS protocol mismatch.** Client/broker share no common TLS version; fail-closed, then align on an approved version.

**Lab K — Plaintext fallback.** Shut down the TLS port while leaving a plaintext test port open; application must fail without auto-downgrading.

**Lab L — Separate identities.** Issue distinct client certs/AMQP users for manager and worker; verify audit logs distinguish them accurately.

**Lab M — EXTERNAL mechanism.** Configure the test broker plugin `rabbitmq-auth-mechanism-ssl` and client SASL EXTERNAL; compare against mTLS+password.

**Lab N — Least privilege.** Worker can consume requests/publish replies but cannot publish to an unrelated exchange; must be DENIED.

**Lab O — Forged step.** Send a request with a Step name outside the allowlist from a principal allowed to publish; application still rejects it.

**Lab P — Invalid partition.** Message carries an ID/manifest from another job; worker checks JobRepository/manifest and refuses.

**Lab Q — File permission.** Non-root pod reads mounted PKCS12 cleanly while other users cannot; never use `chmod 777`.

**Lab R — Dual-trust rotation.** Add new CA, rotate broker cert, perform rolling reconnect, then remove old CA; measure handshake failures.

**Lab S — SSLContext cache.** Replace mounted cert files without reloading; observe new connections may use old material, then apply reload protocol.

**Lab T — Lost ACK.** Worker commits event E, then TLS drops before ACK; broker redelivers, output contains only one business effect.

**Lab U — Duplicate chunk request.** Replay the same chunk over AMQPS; event ledger does not duplicate, and payload conflict fails.

**Lab V — Broker permission revoke.** TLS stays OK while user loses publish permission; AMQP operation is DENIED.

**Lab W — JobRepository TLS.** Configure independent JDBC TLS; test wrong DB CA/SAN without assuming AMQPS protects JDBC.

**Lab X — Worker restart.** Kill worker after receipt before reply; new pod mounts valid cert, recovers, and reconciles StepExecution/business effects.

**Lab Y — Telemetry.** Role-based dashboards: handshake fails, cert expiry, reconnects, unacked, reply timeouts, and quality guardrails.

**Lab Z — End-to-end acceptance.** Run isolated manager + 2 workers + TLS/mTLS broker; verify both TLS hops, ACLs, invalid cert rejection, replay, and source→target equivalence.

### Evidence for Each Lab

Record test environment/version, endpoint, TLS policy, **cert fingerprint/expiry (not private keys)**, principal/role, expected handshake/authz verdict, Job/Step IDs, input snapshot, message ack/reply outcome, and business reconciliation. Never include passwords, PEM keys, or PII in reports.

## 27. Production Checklist and References

### Acceptance Checklist

- [ ] Enumerated **every network hop** manager→broker→worker and JDBC/downstream.
- [ ] Broker cert SAN matches exact DNS; manager/worker verify chain + hostname.
- [ ] When mTLS is required, broker enables `verify_peer` and `fail_if_no_peer_cert=true`.
- [ ] Client keys/certificates separated by role/workload, never committed to Git/images.
- [ ] Keystore/truststore have right type and right CA/chain; **no trust-all**.
- [ ] TLSv1.3 or TLSv1.2 per security baseline; no fallback to weak protocols.
- [ ] AMQP SASL or EXTERNAL explicitly configured; certificate handshake is not confused with user authorization.
- [ ] Broker vhost/queue/exchange ACLs are least-privilege, no shared guest/admin accounts.
- [ ] Worker validates StepExecution identity, tenant, manifest, payload schema, and idempotency.
- [ ] No unsafe deserialization or arbitrary file paths from messages.
- [ ] No secrets/PII in JobParameters, ExecutionContext, headers, or error logs.
- [ ] Broker disk, DLQs, backups, and management APIs protected per data classification.
- [ ] Secret mounts read-only with filesystem permissions matching container UID/GID.
- [ ] Certificate expiry alerts, dual-trust rotation, and controlled reconnect tested.
- [ ] No plaintext fallback when TLS handshake fails.
- [ ] Observability covers handshakes, AMQP auth/ACLs, reconnections, and in-flight requests/replies.
- [ ] Negative tests for wrong CA/SAN/expired/missing client cert and unauthorized queues PASS.
- [ ] Crash after DB COMMIT before ACK produces no duplicate side effects.
- [ ] Broker redelivery, Batch retry/restart, and TLS reconnect have separate counters.
- [ ] Runbook, PKI/broker/application/on-call owners, and controlled rollback in place.
- [ ] Never directly edit Spring Batch metadata to fake completion when TLS fails.

### Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html)
- [Spring Batch 5.2.3 — RemotePartitioningManagerStepBuilder Javadoc](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html)
- [Spring Batch 5.2.3 — RemotePartitioningWorkerStepBuilder Javadoc](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/partition/RemotePartitioningWorkerStepBuilder.html)
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Boot 3.4 — Common Application Properties](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/index.html)
- [Spring Boot 3.4 — SSL Bundles](https://docs.spring.io/spring-boot/3.4/reference/features/ssl.html)
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [RabbitMQ — TLS Support and mTLS](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Java 17 — SSLContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLContext.html)
- [Java 17 — KeyStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyStore.html)
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/)

> **Version Scope:** Illustrated Spring Boot configurations target **3.4.x**, Spring Batch builders target **5.2.x**, and RabbitMQ configs follow server documentation. These Java/YAML/shell snippets **are not a standalone runnable project**: they require PKI/CA, secrets, broker vhosts/users/ACLs, AMQP adapters, worker Step, DB, and integration tests. Do not assume Spring Batch 6/Spring Boot 4 share identical APIs. Example hostnames/paths/metrics are illustrative; no real passwords, certificates, or production benchmarks are included in this lesson.

**Remember:** In a Spring Batch **manager → middleware → worker** model, TLS is needed for **both network hops**; the broker can see payloads after decryption. Both manager and worker must verify the broker CA/SAN, mTLS adds client certificates, and SASL/EXTERNAL plus broker ACLs decide **who can publish/consume**. Certificate rotation, TLS reconnects, and lost ACKs/replies can still cause replays despite perfectly encrypted connections, so combine **idempotent business writers, a trusted JobRepository, bounded retries, and reconciled restarts**. Never resolve TLS issues by disabling verification or granting workers full broker permissions.
