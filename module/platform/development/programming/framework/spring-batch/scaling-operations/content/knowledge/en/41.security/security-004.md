# Mutual TLS for Remote Execution in Spring Batch

## 1. Goals and Context

In the **SPRING_BATCH_SCALING_OPERATIONS** module, Spring Batch is scaled to process high-volume data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models such as **remote partitioning** or **remote chunking**. When the manager and workers run on separate machines or containers, the job coordination path becomes part of the attack surface: an unauthorized party could impersonate a worker, eavesdrop on traffic in transit, or inject unauthorized coordination messages.

**Mutual TLS (mTLS)** is a transport security mechanism in which **both sides of a TLS connection authenticate each other's certificates**. In standard one-way TLS, the client verifies the server's identity; with mTLS, the server also requires the client to present a valid certificate. After a successful TLS handshake, data sent over the connection is protected with encryption and integrity checks.

In distributed Spring Batch deployments, mTLS is typically applied to **connections from manager/worker to the message broker**, or to **direct HTTP/gRPC connections** if the system implements a custom orchestration protocol. Spring Batch has no single global flag named "enable mTLS for all remote execution": configuration resides in the **actual transport** such as AMQP/RabbitMQ, Kafka, JMS, HTTP client/server, or a service mesh.

After this lesson, you will be able to:

- Identify connection points requiring mTLS in remote partitioning and remote chunking.
- Explain the roles of CA, server/client certificates, private keys, truststores, and keystores.
- Configure mTLS for a topology using Spring Batch, Spring Integration, and RabbitMQ.
- Separate connection authentication from message broker authorization and JobRepository access permissions.
- Test valid connections, wrong/expired/wrong-hostname certificates, missing permissions, and recovery failures.
- Plan provisioning, monitoring, certificate rotation, and safe multi-worker deployment.

## 2. How Do One-Way TLS and mTLS Differ?

| Criterion | One-Way TLS | mTLS |
|---|---|---|
| Client verifies server certificate | Yes, if verification is properly enabled | Yes, mandatory proper verification |
| Server verifies client certificate | Not required | Yes, mandatory |
| Transport encryption and integrity | Yes | Yes |
| Client identity at TLS layer | Not authenticated by certificate | Authenticated by trusted certificate |
| Queue, job, and data authorization | Still needs a separate mechanism | Still needs a separate mechanism |
| Prevents duplicate processing from redelivery/retry | No | No |

A worker holding a valid organizational certificate is still **not automatically permitted** to consume every queue. After the TLS handshake, the broker still needs to verify the account or identity mapped from the certificate and check **read/write/configure** permissions on exchanges, queues, and virtual hosts.

mTLS reduces risks of eavesdropping, endpoint spoofing, and man-in-the-middle attacks on the protected link. It **does not replace** authenticating who launches jobs, authorizing business operations, encryption at rest, idempotency, retry policies, or CPU/JDBC resource controls.

## 3. Placing Protection Boundaries Accurately in Remote Execution

### 3.1. Remote Partitioning over a Broker

In the common remote partitioning model with Spring Batch Integration, the **manager** splits work into partitions and sends StepExecution requests over messaging; **workers** pick up partition info, execute the worker step, and send replies. Depending on configuration, the manager and workers access the same **JobRepository** to read and update metadata.

~~~mermaid
flowchart LR
    M[Spring Batch Manager] <-->|TLS + client cert M| B[(AMQP Broker)]
    B <-->|TLS + client cert W| W[Spring Batch Worker]
    M <-->|Independent DB TLS| DB[(JobRepository)]
    W <-->|Independent DB TLS| DB
~~~

**Key point:** In a broker-mediated topology, mTLS authenticates each **manager ↔ broker** and **worker ↔ broker** connection separately. The manager and workers **do not directly authenticate each other's certificates** merely by enabling mTLS on these two links. The broker can decrypt messages at the TLS termination point and forward them over another TLS session. If end-to-end payload confidentiality from manager to worker is needed even if the broker is compromised, evaluate message-level encryption/signing or a different architecture.

When workers need to access the metadata database, broker TLS/mTLS **does not protect** the link to JobRepository. Design TLS, identities, database permissions, network policies, and secret management for the DB path separately.

### 3.2. Remote Chunking

In remote chunking, the manager typically reads and sends **items/chunk requests** through the broker, and workers process, write data, and return chunk responses. Because payloads can carry business data, protecting the broker, queues, storage, logs, and network paths requires extra attention.

If the broker persists messages to disk or operators have queue access, mTLS only encrypts **data in transit on each connection**, not **data at rest** inside the broker by default. Consider encryption at rest, retention limits, DLQs, log masking, and ACLs.

### 3.3. Direct Orchestration via HTTP or Service Mesh

An application may implement a custom remote worker API over HTTP/gRPC. In that case, the manager is the TLS client and the worker is the TLS server; the worker must require a client certificate and the manager must verify the server certificate. In a service mesh, sidecars/proxies may perform mTLS on behalf of applications. Determine **whether TLS terminates at the proxy or the application**, what policy governs sidecar-to-process traffic, and which identity the policy engine actually enforces.

Never assume that using Kubernetes, a private VPC, or a service mesh automatically gives every broker, database, actuator, and callback connection mTLS. Every flow must be verified through configuration and real tests.

## 4. Components That Make Up an mTLS Session

| Component | Function | Typical Location / Object |
|---|---|---|
| **Certificate Authority (CA)** | Signs certificates and establishes the trust chain | Internal PKI, enterprise CA, or managed CA |
| **Server certificate** | Proves the broker/worker API endpoint is the real server | Broker TLS listener or HTTP server |
| **Client certificate** | Proves the identity of the manager or worker | Manager/worker TLS client |
| **Private key** | Proves ownership of the public key during TLS handshake; must stay secret | Secret manager, restricted-permission volume |
| **Truststore** | Holds CAs/certificates allowed for peer verification | Client trusts broker; broker trusts CA issuing client certs |
| **Keystore** | Holds the endpoint's own certificate chain and private key | Manager/worker client; broker server |
| **SAN (Subject Alternative Name)** | Binds allowed DNS/IP identities to the server certificate | Broker DNS name in connection config |
| **Certificate policy** | Validity lifetime, EKU, key usage, algorithms, and certificate lifecycle | PKI + operational processes |

Typically, the client uses a **truststore** to validate the broker's certificate chain and a **keystore** to present its own identity. The broker uses its server certificate/private key and a trusted CA to verify client certificates.

For server certificates, **the SAN must match the hostname the client connects to** when using DNS; putting something DNS-like only in the Common Name is insufficient for modern hostname checks. Certificates must also be within their validity period, have a valid CA chain, and carry appropriate extensions such as **serverAuth** for servers or **clientAuth** for clients when required by PKI/transport.

Trust only the CAs necessary for the specific purpose. If a single CA issues all certificates without post-TLS authorization, a valid client from another service could pass the *certificate trusted* check despite not being authorized to run batch jobs. Therefore, design **distinct identities for manager and workers** alongside broker policies restricting permissions by identity.

## 5. Threat Model and Privileges

| Threat | What Does mTLS Help With? | Additional Controls Needed |
|---|---|---|
| Eavesdropping on request/reply between client and broker | Encrypts data on the TLS connection | Protect broker storage, DLQs, and logs containing payloads |
| Broker spoofing or man-in-the-middle attack | Verifies server CA chain and hostname | Never disable hostname/certificate verification |
| External client connecting to broker | Broker accepts only client certs from trusted group | Account/cert mapping auth and per-queue ACLs |
| Valid worker consuming the wrong workload | Proves identity at connection level | Separate virtual hosts, destinations, and role-based ACLs |
| Replaying already-processed messages | Does not solve | Idempotent writers, deduplication, transactions/restarts |
| Private key leaked from pod/secret | Certificate could be forged until revoked/expired | Secret access control, rotation, revocation, auditing |
| Unauthorized JobRepository access | Broker mTLS does not protect the DB | DB TLS, least-privilege DB roles, network policy, secrets |
| Worker overload or retry storms | Does not solve | Concurrency limits, queue capacity, backoff, resource monitoring |

Spring Batch remote execution typically means **workers run steps registered in the application**, not arbitrary OS commands. Even so, an improperly accepted coordination message can trigger unauthorized data processing or cause overload.

## 6. TLS Handshake Sequence and Authorization

In an AMQP TLS example, the conceptual flow is as follows:

~~~mermaid
sequenceDiagram
    participant M as Manager client
    participant B as Broker server
    M->>B: ClientHello / TLS negotiation
    B-->>M: Server certificate and request for client certificate
    Note over M: Verify CA, hostname/SAN, validity, policy
    M->>B: Client certificate and proof of private key
    Note over B: Verify chain, validity, EKU, and client identity
    B-->>M: TLS handshake succeeded
    M->>B: AMQP authentication and publish request
    Note over B: Check vhost, exchange, and queue permissions
    B-->>M: Accept or reject operation
~~~

TLS and AMQP authentication can use client-certificate mapping (e.g., SASL EXTERNAL when enabled/configured) or a separate account after TLS. **Having mTLS does not automatically enable SASL EXTERNAL**, nor does it automatically grant queue read/write access. These are two independent configuration decisions.

If a worker connects to the broker using its own identity, the handshake proceeds similarly. Manager and worker sharing the same trust root does not make their two identities equivalent in permissions.

## 7. Designing Identities, Certificates, and Trust

A concrete design for a data import application:

| Endpoint | Certificate Identity | Required Trust | Minimum Business Permissions |
|---|---|---|---|
| AMQP Broker | DNS **batch-broker.internal.example** in SAN, serverAuth | CA issuing valid client certs | Expose only required TLS listener |
| Manager replica | Identity **batch-import-manager**, clientAuth | CA certifying the broker | Publish requests, consume corresponding replies |
| Worker replica | Identity **batch-import-worker**, clientAuth | CA certifying the broker | Consume requests, publish corresponding replies |
| JobRepository DB | DB server identity; client identity if DB enforces mTLS | Per DB PKI policy | Only the DB permissions the process actually needs |

If multiple workers share one certificate identity, the broker struggles to distinguish or revoke **individual replicas**. Identities can be issued per workload/service account and even per instance if policy requires; balance observability, key management overhead, and rotation speed.

Points to align on upfront:

1. **Trust boundary:** Which CA issues server certs, which CA issues client certs, and whether dev/staging/production need separate roots/intermediates.
2. **Subject/SAN:** Server DNS, URI/SPIFFE ID, or client identity attribute actually evaluated by the broker/policy engine; do not rely on arbitrary certificate names.
3. **Key material:** PKCS#12/PEM format, policy-approved algorithms/key lengths, storage location, and who can read it.
4. **Revocation:** How to respond to key compromise; CRL/OCSP or broker identity/permission revocation fitting the system. TLS does not check revocation by default in every runtime.
5. **Lifecycle:** Issuer, expiration dates, alerts, rotation, and recovery procedures if a CA/certificate incident occurs.

## 8. Example mTLS Configuration with RabbitMQ

Example using Spring Batch + Spring Integration AMQP, where manager and workers communicate via RabbitMQ. This is an **illustrative** configuration for the described topology; adjust paths, credentials, Spring Boot/Spring AMQP versions, and deployment specifics for your environment.

### 8.1. RabbitMQ Side: Enable TLS Listener and Require Client Certificates

In the broker's **rabbitmq.conf**:

~~~properties
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/client-ca-chain.pem
ssl_options.certfile = /etc/rabbitmq/tls/broker.crt
ssl_options.keyfile = /etc/rabbitmq/tls/broker.key
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true
~~~

Meaning:

- **listeners.ssl.default** opens the AMQP-over-TLS port; 5671 in this example.
- **cacertfile** contains the CA chain used to verify client certificates.
- **certfile/keyfile** represent the broker's TLS identity.
- **verify_peer** enables peer certificate verification; **fail_if_no_peer_cert = true** forces clients to present a certificate. Omitting the certificate requirement may yield only one-way TLS.

Also check whether the broker still exposes an AMQP plaintext listener on port 5672. In environments requiring all traffic to be encrypted, **disable or block the plaintext port** per actual configuration/network policy. Distinguish certificates for node-to-node clustering, management UI, and AMQP listeners: securing one listener does not automatically secure the others.

### 8.2. Manager Side: Spring Boot RabbitMQ Client

In the manager's **application.yml**, Spring Boot TLS keys can configure the RabbitMQ client. The keystore holds the manager's client certificate/private key; the truststore holds the trusted CA for the broker.

~~~yaml
spring:
  rabbitmq:
    host: batch-broker.internal.example
    port: 5671
    username: ${BATCH_RABBIT_USERNAME}
    password: ${BATCH_RABBIT_PASSWORD}
    ssl:
      enabled: true
      key-store: file:/etc/batch/tls/manager-identity.p12
      key-store-type: PKCS12
      key-store-password: ${BATCH_KEYSTORE_PASSWORD}
      trust-store: file:/etc/batch/tls/broker-trust.p12
      trust-store-type: PKCS12
      trust-store-password: ${BATCH_TRUSTSTORE_PASSWORD}
~~~

You must verify **the server certificate chain and hostname** using the properties/APIs supported by your Spring Boot/Spring AMQP/RabbitMQ client version. Never enable trust-all modes or disable hostname verification to fix certificate errors. If hostname does not match SAN, fix the DNS/certificate or endpoint configuration properly.

### 8.3. Worker Side: Using a Different Identity from the Manager

Workers use a similar transport configuration but with their own client certificate and account:

~~~yaml
spring:
  rabbitmq:
    host: batch-broker.internal.example
    port: 5671
    username: ${WORKER_RABBIT_USERNAME}
    password: ${WORKER_RABBIT_PASSWORD}
    ssl:
      enabled: true
      key-store: file:/etc/batch/tls/worker-identity.p12
      key-store-type: PKCS12
      key-store-password: ${WORKER_KEYSTORE_PASSWORD}
      trust-store: file:/etc/batch/tls/broker-trust.p12
      trust-store-type: PKCS12
      trust-store-password: ${WORKER_TRUSTSTORE_PASSWORD}
~~~

Both services can trust the same broker-issuing CA yet **should not share a private key by default**. On Kubernetes, mount secrets as read-only volumes into the respective containers; configure file permissions and service accounts to restrict who can read private keys. Secret passwords should be supplied via a secret manager/Kubernetes Secret or approved secret management mechanism, avoiding commits to Git or printing to logs.

**Version note:** property names, SSL bundle configuration APIs, hostname verification behavior, and certificate format support can vary across Spring Boot/Spring AMQP generations. The examples above show common keystore/truststore-based RabbitMQ client settings; when using SSL bundles or a custom ConnectionFactory, verify effective settings on the actual instance creating connections.

### 8.4. Certificates: Creating PKCS#12 from an Issued Certificate and Private Key

After the CA has issued a **valid client certificate** for the manager, the certificate chain and private key can be packaged into a PKCS#12 keystore. Example in a secure administrative environment:

~~~bash
openssl pkcs12 -export \
  -in manager.crt \
  -inkey manager.key \
  -certfile client-ca-chain.pem \
  -out manager-identity.p12 \
  -name batch-manager
~~~

The tool prompts for a passphrase when creating the file; in real workflows, **avoid passing passphrases as literals in shell history or CI logs**. Use a secret manager or certificate provisioning tooling to limit exposure. Both `manager.key` and `manager-identity.p12` contain sensitive material: restrict read permissions and handle temporary copies per organizational policy.

The client's truststore must hold the appropriate CA to verify the broker. If intermediate CAs exist, ensure a consistent certificate chain matching runtime verification policy. **Never put CA private keys inside containers.**

## 9. Broker Authorization After mTLS Authentication

A valid mTLS connection does not prove the manager can publish to every exchange or workers can read every queue. Apply **least privilege** along the data flow:

| Role | Typically Required Actions | Actions That Should Be Restricted |
|---|---|---|
| Manager | Publish requests to allowed exchange/routing key, consume replies | Consume other workloads' queues, manage users/vhosts |
| Worker | Consume requests, publish replies | Read another manager's replies, publish unauthorized jobs |
| Provisioning/operations | Declare exchanges/queues/bindings via controlled pipeline | Never use admin credentials for all workers |

RabbitMQ grants **configure, write, and read** permissions per vhost and resource name, alongside user/certificate authentication depending on config. Test permissions with a connection under the exact role, as some applications auto-declare exchanges/queues at startup and may require `configure`; to minimize runtime privileges, pre-provision topology using a dedicated identity.

If using SASL EXTERNAL to map client certs to users, configure the appropriate broker auth plugin/mechanism and certificate mapping policy. If using username/password alongside mTLS as in the example, TLS authenticates the connection via client cert while the account governs AMQP permissions. Do not mistake these two mechanisms as full substitutes for each other.

Beyond ACLs, separate vhosts and destination sets by environment, tenant, or workload group. Ensure workers cannot accidentally subscribe to queues from another deployment/version.

## 10. Testing Handshakes and Access Permissions

### 10.1. Verifying TLS Connections with an Independent Tool

In a test environment, use the certificate bundle of a test client permitted to access the broker:

~~~bash
openssl s_client \
  -connect batch-broker.internal.example:5671 \
  -servername batch-broker.internal.example \
  -verify_hostname batch-broker.internal.example \
  -CAfile broker-ca-chain.pem \
  -cert client-test.crt \
  -key client-test.key \
  -verify_return_error
~~~

What to verify: TLS handshake succeeds, certificate chain verifies, hostname matches SAN, TLS version/cipher belong to the approved list, and the broker actually demands a client certificate. **A successful handshake does not prove AMQP authorization or StepExecution processing works**, because the command above does not send application-level AMQP operations.

When testing failures, avoid relying solely on a shell pipeline's exit code; read the verify status and error messages directly from the tool. Never paste private keys or full secret contents into tickets or logs.

### 10.2. Positive and Negative Test Matrix

| Scenario | Test Action | Expected Outcome |
|---|---|---|
| Valid manager certificate | Connect to right broker, publish request | TLS succeeds and AMQP publish is authorized |
| Valid worker certificate | Connect, consume request, and publish reply | Handshake, auth, and processing of one test task succeed |
| No client certificate presented | Broker configured to require mTLS | Connection rejected at appropriate handshake/auth stage |
| Client cert issued by unknown CA | Broker trust root lacks that CA | Connection rejected |
| Client cert expired/not yet valid | Use out-of-window test cert | Rejected by handshake or policy check |
| Broker certificate wrong SAN | Connection hostname differs from cert SAN | Client fails to connect when hostname verification is enabled |
| Untrusted broker CA | Client truststore lacks matching CA | Client refuses connection |
| Valid client cert lacking ACLs | Connect with another role's identity | TLS may succeed, but AMQP operation is denied |
| CA/client cert rotation | Swap certificates in an overlap window with old and new | New connections use new cert; job loses/duplicates nothing on reconnect |
| Worker restart mid-chunk/partition | Kill test worker while running | Message/state recovered per policy; output has no duplicates/gaps |

Also verify workers are using **the exact intended key/cert** across multiple instances; one pod using an old secret might stay connected while a new pod hits an expired certificate and crash-loops reconnecting.

## 11. TLS for JobRepository and Dependent Systems

In remote partitioning, manager and workers typically share the Spring Batch metadata store. Therefore, beyond broker TLS, ensure:

- The DB driver connects over TLS, verifies the database CA/hostname, and supplies a client certificate if the DB enforces mTLS.
- Each workload uses least-privilege DB credentials and permissions; shared access to the metadata schema follows JobRepository design.
- Passwords, certificates, JDBC URLs, and TLS settings are securely provisioned to worker replicas.
- API endpoints called by processors/writers also have appropriate TLS/mTLS policies if data is sensitive.
- ExecutionContext/JobParameters, message payloads, or private keys do not spill into logs/traces.

**Do not confuse mTLS with retry/restart.** After a broker disconnect, a request/reply may be redelivered or lost depending on transport and ack/transaction policy. Committed data may diverge from message state. Design **idempotency**, checkpoints, transaction boundaries, and JobRepository monitoring independently of TLS handshake outcomes.

## 12. Performance: Security Overhead and How to Measure It

mTLS adds certificate verification and cryptographic steps during connection handshakes. This overhead is most noticeable when an application **repeatedly opens and closes connections**, rather than causing a TLS handshake per chunk if the transport reuses connections.

For high-throughput batch systems, measure:

| Metric Group | Significance |
|---|---|
| Handshake duration/failure | New connection setup overhead or CA/certificate/hostname errors |
| Connection open/reconnect rate | Whether workers are churning connections and overloading the broker |
| Client and broker CPU | Cost of encryption, TLS processing, and messaging |
| AMQP request/reply latency | Whether delivery or reply latency increased |
| Queue depth and redeliveries | Backlog, retry storms, or unacked messages |
| Throughput item/s, p95 chunk, commit/rollback | How TLS latency impacts job operation |
| JDBC pool/DB latency, heap/GC | Whether downstream bottlenecks mask TLS impact |

Keep **dataset, chunk size, worker concurrency, broker placement, network, and JVM resources** constant when comparing TLS configs. Never weaken certificate or hostname verification to boost throughput. Prioritize **proper connection/channel reuse**, avoiding per-item/per-chunk connections, trimming unnecessary payload size, and tuning parallelism to actual CPU/JDBC limits.

When scaling up workers, the broker must handle more TLS client connections, heartbeats, and messages. Check connection limits, CPU, broker memory, file descriptors, and network policies. New certificates take effect when creating or re-establishing TLS sessions; simply updating a secret file does not ensure **already-open connections** switch to the new certificate.

## 13. Certificate Rotation and Lifecycle Management

Certificates have finite lifetimes and can be revoked. In batch workloads, a job can run for hours; unplanned restarts of all workers simultaneously can interrupt many active partitions/chunks.

### 13.1. Safe Rotation Workflow

1. **Inventory:** catalog identities, CAs, SANs, expiration dates, services/namespaces, secret mounts, replicas, and destinations each certificate serves.
2. **Update trust first:** when changing CAs, add the new root/intermediate CA to partner truststores while keeping the old CA during an approved overlap window.
3. **Issue new certs:** create new private keys, valid certificate chains, proper EKU/SANs, ensuring the broker accepts the identity and ACLs.
4. **Canary:** test one manager/worker replica with the new certificate over real connections, verifying publish/consume/reply and JobRepository state.
5. **Group rollout:** drain or scale down work on replicas slated for certificate swaps, update secrets/restart/reconnect per supported reload capabilities; monitor in-flight/ack/retries.
6. **Full verification:** confirm all new connections use the new certificate; no replicas depend on the old CA, and no messages/StepExecutions were stranded.
7. **Narrow trust:** remove the old CA from truststores once safe, revoke/disable old credentials, and record an audit trail of the rotation.

Trusting both old and new CAs temporarily does not mean skipping chain or hostname checks. During a private key compromise incident, response procedures may require immediate revocation/disabling instead of a gradual transition window.

### 13.2. Kubernetes and Long-Lived Connections

When using Kubernetes Secrets/CSI/secret managers:

- Mount certificates with minimal read permissions, separating secrets for manager and workers.
- Verify whether the application/broker supports **automatic TLS material reload** or loads keystores only at startup. Volume secret updates do not guarantee ConnectionFactory refreshes keys and trust immediately.
- After rotation, establish controlled new connections to verify active certificates; plan draining, rolling restarts, and recovery of unacked partitions/chunks.
- Liveness/readiness probes only show basic process health; design health checks or canaries that **actually connect to the broker with the proper identity** to catch certificate and ACL failures.
- Synchronize machine/node clocks: clock skew can cause certificates to appear not yet valid or expired.

### 13.3. Pre-Expiration Alerts

Set multi-threshold alerts (e.g., 30 days, 14 days, 7 days depending on issuance lifetime), monitoring certificates on **every endpoint**, including broker and client replicas. With long-lived connections, do not look solely at currently healthy connection counts: an expired certificate may surface only later when the broker restarts or a worker reconnects.

## 14. Diagnosing Common mTLS Errors

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| **PKIX path building failed / unknown CA** | Truststore missing CA or incomplete chain | Actual broker chain, client CA trust, intermediates |
| **Hostname verification failed** | Connecting by IP/alias absent from SAN | DNS, endpoint, SAN, and hostname verification config |
| **Bad certificate / certificate required** | Client missing cert, cert untrusted by broker, or wrong key usage | Broker client cert requirement, cert chain, EKU/clientAuth, key |
| **Certificate expired/not yet valid** | Expired cert or clock skew | NotBefore/NotAfter, NTP, which cert the replica actually loads |
| **UnrecoverableKeyException / keystore error** | Wrong keystore password, format, alias, or mismatched key | Mount, password secret, PKCS12, certificate/private key |
| **TLS handshake OK but ACCESS_REFUSED** | Wrong user/cert mapping or ACL | Vhost, read/write/configure, and broker authentication |
| **Connection reset / reconnect loop** | Network, broker limits, TLS policy mismatch, broken cert rotation | Broker/client logs, network policy, TLS version and ciphers |
| **Worker receives request but job FAILED** | Step logic, JobRepository, idempotency, or downstream | StepExecution, ExecutionContext, JDBC, business output |
| **Some pods succeed while others fail** | Different secret/CA/config version or deploy timing | Pod image, secret mount, certificate fingerprint and expiry |

Exact error classes and log strings vary across Java providers, RabbitMQ clients, and library versions; gather **evidence from both client and broker**. When a handshake fails, never quick-fix by disabling certificate validation, accepting any client certificate, or falling back to AMQP plaintext.

## 15. Runbook When mTLS Interrupts Remote Execution

1. **Limit blast radius:** pause new job launches if the manager cannot publish; inspect which workers are running and what requests/replies remain on the broker.
2. **Pinpoint the failure point:** manager → broker, worker → broker, direct HTTP, or DB path. Collect timestamps, deployment versions, certificate expiry, correlation/StepExecution IDs, and reconnect counts.
3. **Compare against working config:** CA chains, DNS/SAN, key/trust stores, client identities, ACLs, and TLS policies between old and new revisions.
4. **Restore connectivity safely:** fix certificates, trust, or ACLs, then deploy/reconnect in a controlled manner. Never blindly purge queues/DLQs or manually edit JobRepository status.
5. **Reconcile progress:** check running/stopped/failed StepExecutions, commits/rollbacks, in-flight messages, acks, and replays. Restart the right JobInstance via Spring Batch mechanisms when needed.
6. **Verify:** run a canary, testing both TLS handshakes and publish/consume/reply permissions; reconcile item counts, business keys, and side effects to prevent loss/duplication.
7. **Ramp load gradually:** monitor TLS failures, broker lag, retries, CPU, JDBC, and throughput; complete the incident record and improve rotation alerting.

In remote partitioning, a worker may have written data while the manager missed the reply due to a connection drop. In remote chunking, chunk responses can be lost or messages redelivered. **mTLS only secures transport**; accurate recovery depends on commit/checkpoint state, ack policies, and writer idempotency.

## 16. Hands-On Lab: Securing a Remote Partitioning System

**Context:** A system runs a manager and 8 workers on Kubernetes, using Spring Batch Integration with RabbitMQ and a PostgreSQL JobRepository. Each job imports 3 million records split into 32 partitions. The team currently uses AMQP plaintext on port 5672 and wants to migrate to mTLS while preserving restartability.

Execute in **staging**, using test certificates issued by a valid environment CA:

1. Diagram all manager/worker ↔ broker, manager/worker ↔ PostgreSQL, and processor-called API connections. Mark which links require TLS or mTLS and identify trust boundaries at each point.
2. Create a server certificate with a SAN matching RabbitMQ's DNS and separate client identities for manager and worker. Configure RabbitMQ listener 5671 to enforce client certificates while blocking the deprecated plaintext port.
3. Mount keystores/truststores into each application, inject passwords via secrets, verify chain/hostname checks are active, and apply role-based ACLs.
4. Test valid TLS, missing client cert, wrong CA, wrong SAN, expired certificate, and valid client lacking consume/publish permissions.
5. Launch a job and check requests/replies alongside StepExecution states. Disconnect one worker mid-run and recover; reconcile record counts, duplicate business keys, and restart behavior.
6. Simulate certificate rotation on one worker replica; confirm the new replica functions, in-flight tasks drain or recover properly, and no connections remain on the revoked cert.
7. Compare broker CPU, reconnect rate, throughput, p95 chunk latency, and JDBC pending waits before/after migration under identical workloads. Propose alert thresholds for cert expiry and TLS handshake failures.

### Self-Check Questions

- If both manager and worker use mTLS to RabbitMQ, have they authenticated each other's certificates directly? Why or why not?
- Why must a worker holding a valid certificate still be denied when attempting to consume another tenant's queue?
- Is updating a worker's Kubernetes Secret alone enough to make all existing TLS connections immediately use the new certificate?
- If a worker committed data but the reply was lost due to a network drop, what prevents duplicate writes upon redelivery?
- When a client reports a hostname mismatch, why should you not disable hostname verification to let the job keep running?
- What additional configuration is needed so data on the path to JobRepository is protected?

## 17. Pre-Production Deployment Checklist

- [ ] Mapped every connection among manager, worker, broker, JobRepository, and external services.
- [ ] Identified exact TLS termination points, whether hop-to-hop TLS or direct mTLS applies.
- [ ] Broker enforces client certificates; clients verify broker CA chain and **hostname/SAN**.
- [ ] Manager and workers have separate identities/secrets; keys have least-privilege read permissions.
- [ ] Broker ACLs match request/reply exchanges, queues, vhosts, and each workload's role.
- [ ] Certificates are valid in lifetime, key usage, EKU, and PKI policy; node clocks are synchronized.
- [ ] No plaintext listeners exposed against policy; no trust-all or disabled hostname validation.
- [ ] Policies cover data-at-rest, DLQs, broker logs, JobParameters, and ExecutionContext.
- [ ] Executed positive/negative TLS test matrix, AMQP permissions, network faults, and restart/redelivery.
- [ ] Pre-expiration alerts, rotation, reconnect, and compromised-certificate revocation mechanisms are in place.
- [ ] Measured CPU, TLS connection counts, broker backlog, throughput, queues, and JDBC pools at real concurrency.
- [ ] Safe runbooks ready for mTLS incidents, draining, rollback, and post-recovery data reconciliation.

## 18. Key Takeaways

**Mutual TLS protects and authenticates individual connections in remote execution**, yet it does not independently decide which worker may run which job, does not replace broker ACLs, and does not resolve retries/restarts or duplicate processing. With broker-mediated Spring Batch, manager and workers usually maintain **two independent TLS sessions to the broker**, while JobRepository and external APIs need their own protection policies. A solid deployment combines accurate certificates/CAs/trust, hostname verification, least-privilege identities and permissions, secret/rotation management, handshake failure testing, and—above all—**data reconciliation after reconnects** when jobs run under real load.
