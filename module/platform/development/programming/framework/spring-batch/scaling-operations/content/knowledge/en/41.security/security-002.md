# Middleware and Broker Credentials

## 1. Overview: Why Are Credentials Needed When Scaling Spring Batch?

In Spring Batch, a `multi-threaded step` or `parallel steps` can run completely within the same JVM, requiring no message broker. However, when moving to **remote chunking**, **remote partitioning**, or certain **remote step execution** implementations, the manager and workers must exchange processing requests through middleware such as RabbitMQ, Apache Kafka, or JMS.

**Middleware/broker credentials** are the information proving an application's identity when connecting to the broker: username/password, client certificates, tokens, or SASL mechanisms. After authentication, the broker must check that identity's **permissions** on queues, exchanges, topics, consumer groups, or virtual hosts. Connections also require TLS to prevent eavesdropping and verify the broker.

Three distinct concepts:

| Concept | Answers the Question | Examples |
| --- | --- | --- |
| Authentication | Who is this process? | RabbitMQ user/password, Kafka SASL/SCRAM, mTLS |
| Authorization | What is it allowed to do and where? | Publish exchange, consume queue, read topic/group |
| TLS | Is it talking to the right endpoint and is data protected in transit? | CA/trust store, hostname verification |

> **Scope:** This lesson focuses on broker credentials in high-volume Spring Batch architectures. Credentials for `JobRepository` or the business database are a **separate** permission system. Having broker access does not imply having read/write permissions on batch metadata.

After this lesson, you will be able to design manager/worker identities, configure Spring Boot broker connections, apply least-privilege authorization, rotate secrets, and diagnose auth errors affecting retry/restart and throughput.

## 2. Manager–Worker Flow and Control Points

```mermaid
sequenceDiagram
    participant M as Manager job
    participant B as Broker / middleware
    participant W as Worker
    participant R as JobRepository
    Note over M,B: Manager uses separate credential, TLS + ACL
    M->>B: Publish request/chunk/partition
    Note over B,W: Worker uses separate credential, TLS + ACL
    B->>W: Deliver request
    W->>W: Process, write data
    W->>R: Update metadata if model requires
    opt Model with reply messages
        W->>B: Publish reply
        B->>M: Consume reply
    end
    opt Repository polling model
        M->>R: Poll StepExecution
    end
```

Not every model has a reply queue:

| Scaling Model | Broker Needed? | Permissions to Analyze |
| --- | --- | --- |
| Single-threaded/multi-threaded step in JVM | Not required | No broker credentials introduced just by using `TaskExecutor` |
| Parallel steps in JVM | Not required | No new broker connections introduced by the model |
| Remote chunking | Usually has middleware | Manager sends chunks and receives results; worker receives chunks and sends results |
| Remote partitioning | Has transport between manager/worker | Request; reply if aggregating via messages, or repository polling |
| Remote step execution | Depends on implementation/version | Sends requests and tracks status; do not assume every model has a reply queue |

A common mistake: the manager **publishes requests successfully**, the worker finishes processing, yet the manager lacks permission to **consume replies**, causing the job to time out. Therefore, you must verify **both directions** of messaging if the setup uses replies.

Additionally, messages may contain order IDs, item lists, partition metadata, or sensitive data. TLS only protects data in transit; the broker and authorized consumers can still read message contents. Payload management, retention, dead-letter queues (DLQs), and auditing are part of data protection.

## 3. Service Account and Least-Privilege Principles

Suppose an application uses RabbitMQ with:

- Request exchange `batch.requests`; request queue `batch.requests.q`.
- Reply exchange `batch.replies`; reply queue `batch.replies.q`.
- Production vhost `batch-prod`.

Create separate identities by **role** and **environment**:

| Service Account | Publish | Consume | Configure Topology |
| --- | --- | --- | --- |
| `batch-manager-prod` | Exchange `batch.requests` | Queue `batch.replies.q` (if using replies) | No, if already provisioned |
| `batch-worker-prod` | Exchange `batch.replies` (if using replies) | Queue `batch.requests.q` | No, if already provisioned |
| `batch-topology-admin` | Only when setup requires | Only when setup requires | Declare exchanges/queues/bindings in proper scope |

Why separate identities? If a worker's secret leaks, whoever holds it cannot automatically publish forged requests under the manager's privileges. The worker account can be revoked independently, audited by role, and rotated per pod group.

**Never use** administrator accounts or `guest/guest` in production; never share a single secret across unrelated applications. In particular, creating two different usernames that both have full `.*` permissions does not achieve least privilege.

## 4. RabbitMQ Permissions: Vhost, Exchange, Queue

RabbitMQ applies permissions per vhost with three primary types: `configure`, `write`, and `read`. With AMQP 0-9-1, publishing typically requires `write` on the **exchange**; consuming requires `read` on the **queue**. Declaring/deleting exchanges/queues and creating bindings carry their own permission requirements. Beyond resource permissions, topic permissions by routing key may also apply.

With topology pre-provisioned by infrastructure and runtime only publishing/consuming, we can restrict permissions as follows:

| Runtime Identity | Configure | Write | Read |
| --- | --- | --- | --- |
| Manager | None | `batch.requests` | `batch.replies.q` |
| Worker | None | `batch.replies` | `batch.requests.q` |

Example commands for the **broker operator** (applies only to the exact illustrative topology):

```bash
rabbitmqctl set_permissions -p batch-prod batch-manager-prod \
  '^$' '^batch\.requests$' '^batch\.replies\.q$'

rabbitmqctl set_permissions -p batch-prod batch-worker-prod \
  '^$' '^batch\.replies$' '^batch\.requests\.q$'
```

The order of the three regexes is **configure → write → read**. `^$` does not match normal resource names. Anchoring with `^` and `$` ensures an exact name match, avoiding granting permissions to other resources. If there are no reply messages (e.g., manager polls `JobRepository`), omit unnecessary reply permissions.

**Note on automatic topology initialization:** `RabbitAdmin` or Spring AMQP may declare queues, exchanges, or bindings at startup. If only the runtime permissions in the table are granted, declaration operations will be rejected. A sustainable approach is having the deployment system provision topology using a separate identity while manager/worker only publish/consume; if runtime must auto-create resources, grant the exact corresponding permissions.

## 5. RabbitMQ Configuration Examples in Spring Boot

These are **Spring Boot 3.x property templates** for RabbitMQ connections, not a runnable remote chunking application without configuring Spring Integration adapters and broker topology.

### 5.1. Manager

```yaml
spring:
  rabbitmq:
    addresses: ${BATCH_AMQP_ADDRESSES}
    virtual-host: ${BATCH_AMQP_VHOST}
    username: ${BATCH_MANAGER_AMQP_USERNAME}
    password: ${BATCH_MANAGER_AMQP_PASSWORD}
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
```

### 5.2. Worker

```yaml
spring:
  rabbitmq:
    addresses: ${BATCH_AMQP_ADDRESSES}
    virtual-host: ${BATCH_AMQP_VHOST}
    username: ${BATCH_WORKER_AMQP_USERNAME}
    password: ${BATCH_WORKER_AMQP_PASSWORD}
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
```

`BATCH_AMQP_ADDRESSES` points to the appropriate TLS endpoint, e.g., `amqps://mq-batch.internal.example:5671`. If the organization uses an internal CA, the application needs a compatible trust store or SSL bundle. If the broker uses mTLS, add a client certificate/key store and manage expiration.

Do not resolve connection errors by disabling `validate-server-certificate` or `verify-hostname`. Fix the CA chain, SAN in the certificate, hostname, and endpoint properly.

The Spring Boot placeholder `${BATCH_MANAGER_AMQP_PASSWORD}` keeps secrets outside source code; the real secret must be injected at runtime from a secret management system. Never hardcode passwords in `application.yml` or attempt production logins with admin accounts.

## 6. Kafka: SASL_SSL and Topic/Consumer Group Permissions

Kafka does not have virtual hosts/exchanges/queues like RabbitMQ's model. The broker can use SASL/SCRAM over TLS, such as `SASL_SSL` + `SCRAM-SHA-512`. Reference Spring Boot client configuration:

```yaml
spring:
  kafka:
    bootstrap-servers: ${BATCH_KAFKA_BOOTSTRAP_SERVERS}
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      sasl.jaas.config: >
        org.apache.kafka.common.security.scram.ScramLoginModule required
        username="${BATCH_KAFKA_USERNAME}"
        password="${BATCH_KAFKA_PASSWORD}";
```

This is a **connection** template; Kafka producers/consumers and Spring Integration flows must be declared separately. Your organization's Kafka cluster might use OAuth, mTLS, or another mechanism; verify listeners, client versions, and trust stores against actual infrastructure.

| Client | Topic ACLs to Consider | Consumer Group to Consider |
| --- | --- | --- |
| Manager sending requests | `WRITE` on topic `batch.work.requests`, required client metadata permissions | No group needed just to publish |
| Worker receiving requests | `READ` on topic `batch.work.requests` | `READ` on group `batch-worker-group` |
| Worker sending replies (if any) | `WRITE` on topic `batch.work.replies` | No group needed just to publish |
| Manager receiving replies (if any) | `READ` on topic `batch.work.replies` | `READ` on group `batch-manager-replies` |

Depending on the Kafka ACL provider and client type, `DESCRIBE` or idempotent producer permissions may also be needed. Test **actual application operations**, not just a login command. Kafka group partition assignment and rebalancing also affect processing progress, redelivery/replay, ordering, and throughput.

**Note:** `sasl.jaas.config` becomes a string containing the password after Spring resolves placeholders. Never dump the Spring Environment or Kafka client properties to logs; sanitize configuration errors.

## 7. Storing and Delivering Secrets

| Provisioning Source | Appropriate Usage | Risks |
| --- | --- | --- |
| Vault/cloud secret manager | Service-identity read policies, auditing, and rotation | Broad secret read permissions, refresh not working |
| Kubernetes Secret | File mount or `secretKeyRef` for pods in the right namespace | RBAC, pod permissions, encryption at rest, secret exposed via debug |
| Deployment-injected environment variables | Bound to Spring placeholders | Process inspection, env dumps, and logs |
| Read-only mounted files | Supplying CA/trust stores, certificates, keys | File permissions, rotation, stale data |
| `application.yml` in Git | Contains only variable names and non-sensitive config | Must never contain real secrets |

Example Kubernetes `Deployment` snippet referencing an **existing** secret:

```yaml
env:
  - name: BATCH_MANAGER_AMQP_USERNAME
    valueFrom:
      secretKeyRef:
        name: batch-manager-broker-credential
        key: username
  - name: BATCH_MANAGER_AMQP_PASSWORD
    valueFrom:
      secretKeyRef:
        name: batch-manager-broker-credential
        key: password
```

Workers use their own secret, mounted strictly onto the worker workload.

**Never store credentials** in `JobParameters`, `ExecutionContext`, chunk/partition payloads, replies, DLQs, tracing, `MDC`, error logs, metrics labels, or deploy scripts. Spring Batch may persist `ExecutionContext`/`JobParameters` in `JobRepository`; putting tokens there allows them to be stored and read by anyone with metadata access.

Env vars are also **not automatically safe**: restrict access to viewing pods, secrets, diagnostics, and error reports; test with dummy data to confirm logs/traces redact them.

## 8. Rotating Credentials While a Batch Is Running

A job processing millions of records can run for several hours. Changing broker passwords while managers/workers remain connected must be controlled:

1. **Create the new credential** with least-privilege ACLs; test TLS and bidirectional publish/consume.
2. **Allow an overlap period** for old/new if the broker supports it; if rotating the same account's password breaks reconnects, create a new account with equivalent permissions to transition gradually.
3. **Distribute the secret** via secret manager and rolling deployment. Remember that pods using env vars typically require a restart to pick up new values.
4. **Monitor** reconnect errors, auth denials, queue depth/Kafka lag, consumer counts, job timeouts, and `JobRepository` status.
5. **Revoke the old secret** once no processes use it anymore; inspect logs/audits and update runbooks.

For client certificate or CA rotation, verify trust chains, hostnames, certificate expiry, and key store reload behavior. For short-lived tokens, refresh before expiration and test behavior during transient secret-provider/network failures.

An open connection does not necessarily pick up new credentials immediately when the secret store updates. You must test the restart/reconnect behavior of the library version in use.

## 9. How Are Security, Throughput, and Retry/Restart Related?

| Symptom | Impact | Mitigation |
| --- | --- | --- |
| Opening a new TLS connection per chunk | Frequent handshakes, high CPU, lower throughput | Reuse clients/connections, bound pools |
| Shared secret revoked for all workers at once | Mass worker reconnect failures | Separate by role, design rollout rotation |
| Missing reply permissions | Manager waits even though worker finished | Verify request/reply ACLs and correlation |
| Wrong password with infinite retries | Log storms, broker overload | Distinguish config/permission errors from transient network failures |
| Token expires mid-job | Consumers stall, backlog grows | Token refresh and alerting |
| Broker redelivers after disconnect | A chunk/partition may execute again | Unique keys, idempotency, proper transactions |
| Message containing secret sent to DLQ | Secret persists in message store | Never put secrets in messages; limit DLQ retention and read access |

Credentials and TLS **do not guarantee exactly-once**. A worker may commit side effects to the database and disconnect before replying/acking; the broker then redelivers. You need idempotency keys, upserts/unique constraints, retry limits, `StepExecution` inspection, and reliable metadata-driven restarts.

When scaling from 5 to 30 workers, measure item/s throughput, publish latency, consumer lag, broker connections/channels, CPU/heap, DB connection pools, transaction locks, and auth errors simultaneously. If the database is the bottleneck, adding more workers will not automatically speed up the job.

## 10. Diagnosing Credential/Broker Incidents

| Symptom | Likely Checks Needed | Resolution Path |
| --- | --- | --- |
| Fails to connect to broker at startup | DNS/port/firewall, user/password, vhost | Check endpoint and secret-masked logs |
| TLS handshake failure | Untrusted CA, expired certificate, hostname/SAN mismatch | Fix trust store/certificate/hostname; do not disable verification |
| Login succeeds but publish fails | Missing `write` on exchange/topic | Check resource ACLs for the exact runtime identity |
| Worker receives no requests | Missing `read` on queue/topic/group; listener targeting wrong resource | Cross-check queue/topic, group ID, and ACLs |
| Manager times out waiting for reply | Missing reply ACL, wrong routing/binding, lost correlation header | Check adapters/headers and repository polling if used |
| Only some pods fail after rotation | Pods not reloaded, reconnecting with old secret | Check rollout, credential version, and connection state |
| Duplicate writes after broker recovery | Redelivery, offset replay, missing idempotency | Check ack/offset, transactions, unique keys, and reconciliation |

Troubleshooting workflow:

1. Clearly identify the **model**—remote chunking, remote partitioning, or remote step—and whether a reply channel exists.
2. Check TLS, endpoint, identity, and ACLs along both publish and consume directions; log only **account names**, never secrets.
3. Inspect queue/topic state, redeliveries, DLQs, backlog/lag, correlation IDs, and `JobRepository`.
4. Fix configuration or ACL errors rather than retrying infinitely; transient connection failures may need backoff.
5. Run a small test job and verify **unique** data at the sink before increasing load.

## 11. Real-World Scenario: Scaling Invoice Processing

A remote chunking system uses a manager sending 200,000 chunks via RabbitMQ to 10 workers. To scale up to 30 workers while remaining operable:

1. Configure separate manager and worker service accounts, TLS verifying CA/hostname, and resource-scoped ACLs.
2. Use a separate identity to provision request/reply exchanges/queues; runtime has no arbitrary create/delete permissions.
3. Store credentials in a secret manager; never push tokens into `JobParameters`, `ExecutionContext`, or messages.
4. Benchmark publish/consume latency, connection/channel counts, prefetch, consumer count, DB locks, and throughput.
5. Intentionally kill a worker after it writes data to verify whether the message redelivers and whether the sink prevents duplicate writes.
6. Test secret rotation via rolling deployment while a job is processing; observe reconnects, lag, and completion.
7. Choose concurrency that meets runtime targets alongside data correctness and recoverability.

If 30 workers exhaust database connections, that is the bottleneck to optimize before adding more workers or provisioning more broker resources.

## 12. Self-Check Questions

**Question 1.** Why does successful publishing by the manager not mean remote chunking has all required permissions?

*Answer:* The model also includes replies. Workers must publish replies and the manager must consume them; missing ACLs in this direction can cause the job to time out.

**Question 2.** TLS is enabled, yet all workers still share an admin account. Does this achieve least privilege?

*Answer:* No. TLS protects data in transit; ACLs and identity separation are what restrict resource access permissions.

**Question 3.** Why should broker passwords not be placed in `ExecutionContext`?

*Answer:* Context can be persisted in `JobRepository`, remain stored long-term, and leak via backups or metadata monitoring systems.

**Question 4.** After a reconnect, the broker redelivers a chunk that was already committed. Do fresh credentials prevent duplicate writes?

*Answer:* No. You need idempotency, business keys/unique constraints, transactions, and a reliable restart strategy.

## 13. Pre-Production Checklist

- [ ] Have a diagram of request flows, replies (if any), repository, and identities at every connection endpoint.
- [ ] Manager/worker have separate accounts and least-privilege ACLs per environment/resource.
- [ ] Topology is provisioned by an appropriate account; runtime holds no excessive admin privileges.
- [ ] TLS is enabled, verifying server certificates/hostnames and trust material.
- [ ] Secrets are injected securely; absent from Git, images, logs, DLQs, payloads, and batch metadata.
- [ ] Rotation/reconnect strategy exists and rolling deployments have been tested during active jobs.
- [ ] Monitoring covers authentication/authorization failures, connection churn, backlog/lag, and job timeouts.
- [ ] Tested worker crashes, broker reconnects, redelivery, retry/restart, and idempotent sinks.
- [ ] Worker count is sized based on throughput, CPU, DB pool, network, and broker limits.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): overview of scaling options and remote chunking.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): remote chunking/partitioning and middleware.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): RabbitMQ/Kafka/TLS properties.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): resource ACLs, vhosts, and publish/consume permissions.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): certificate configuration and verification.
- [Apache Kafka — SASL Authentication](https://kafka.apache.org/44/security/authentication-using-sasl/): SCRAM and SASL_SSL.

**Remember:** broker credentials are part of the operational contract of a distributed Spring Batch system. Only when **identities are properly authenticated, permissions are properly scoped, transport is protected, secrets are managed, and failures recover safely** does increasing concurrency or worker counts truly become sustainable.
