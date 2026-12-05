# Connection Credential Rotation and Application Recovery

When a long-running Java application using **RabbitMQ via Spring AMQP** stays active, it typically holds open AMQP connections for publishing and consuming messages. The login credentials or TLS certificates for those connections still need to be rotated periodically per security policy, or immediately upon suspected compromise. If you only change the password on the broker without properly updating the application side, a single reconnect can take down all publishers and listeners.

**Credential rotation** is the process of replacing an identity or secret used to establish connections. This process is only complete when **new connections genuinely use the new credential**, publish/consume functionality continues working, the old identity is safely revoked, and no business messages are lost or processed twice due to connection interruptions.

This lesson belongs to the **Security** chapter of the **SPRING_AMQP** module. We will connect `RabbitTemplate`, `@RabbitListener`, `CachingConnectionFactory`, exchanges, queues, bindings, publisher confirms, consumer acknowledgments, retries, dead-lettering, transactions, and monitoring to build an operational, verifiable credential rotation procedure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify credentials requiring rotation: RabbitMQ username/password, auth tokens, TLS/mTLS certificates, truststores.
2. Explain why updating a secret in Secret Manager or Kubernetes **does not automatically** change the authentication of already-open connections.
3. Design a **blue/green** identity replacement workflow across replicas with permission verification and a rollback plan.
4. Configure Spring Boot to load credentials from the environment instead of hardcoding them, while verifying connection reload behavior.
5. Distinguish authentication, authorization, TLS, connection, topology, and message routing errors.
6. Identify the **published-before-confirm** and **DB-committed-before-ACK** windows along with outbox/idempotency safeguards.
7. Plan rolling deployments, draining, backlog monitoring, and application recovery measurement.
8. Test failed rotation scenarios before executing in production.

## 2. Different Secret Types Have Different Lifecycles

| Secret type | Example | What needs to change | Main risk |
| --- | --- | --- | --- |
| RabbitMQ user password | `orders_worker_blue` with password version A | Identity or password accepted by broker, client config | Old pods cannot reconnect |
| OAuth 2.0 access token | Time-limited token | Refresh token and update auth mechanism per broker/client capability | Expires before refresh |
| TLS server certificate | Certificate for `rabbitmq.internal` | Cert on broker, trust chain on client | New connections fail TLS handshake |
| mTLS client certificate | Keystore with app private key | App cert and key, trust on broker | Auth failure, private key exposure |
| Truststore/CA | CA-old, CA-new | Set of trusted CAs in SSL context | Client rejects new broker cert |
| Secret read permissions | Service account, IAM policy | Runtime permission to access new secret version | App starts but cannot fetch secret |

**Do not treat all of these secret types as the same operation.** Static passwords are usually checked when opening a new connection. Tokens have expiration times and may have specialized refresh flows. TLS certificates involve SSL contexts and TLS connection lifecycles. Reload strategies must fit each secret type and library version.

### 2.1. Securing Configuration at the Source

Never commit real usernames/passwords, access tokens, private keys, or keystores containing private keys to Git. Store secrets in your organization's secret management system, grant them to workloads under least privilege, and access them over secured channels.

Never print secrets into logs, custom stack traces, metric labels, dashboards, or command history. When tracking a rollout, log only **non-sensitive secret version identifiers** (such as `green-2026-11`), never actual values.

## 3. When Are Credentials Used in Spring AMQP?

In traditional RabbitMQ AMQP 0-9-1 integrations, the client authenticates when establishing the **AMQP connection**. Channels, publishers, and consumers can then reuse that connection for a long time.

~~~mermaid
sequenceDiagram
    participant SM as Secret store
    participant APP as Spring AMQP
    participant RMQ as RabbitMQ

    APP->>SM: Fetch blue username/password
    SM-->>APP: Blue secret
    APP->>RMQ: TLS + AMQP authentication
    RMQ-->>APP: Connection established
    Note over APP,RMQ: Publishers and listeners active
    SM->>SM: Publish green secret
    Note over APP: Old connection does not turn green automatically
    APP->>APP: Verified rolling restart / refresh
    APP->>SM: Fetch green secret
    APP->>RMQ: Open new connection with green
    RMQ-->>APP: New connection accepted
~~~

Placing a new `RABBITMQ_PASSWORD` in the secret store **does not guarantee** a running process re-reads its environment variables. Previously authenticated connections also do not switch identities simply because a secret file changed.

Depending on the broker and auth backend, an old connection **may keep working** after the old password is changed; however, once forced to open a new connection, old credentials may be rejected. Never treat traffic still flowing on old connections as proof that rotation succeeded.

### 3.1. Recovery Levels to Observe

| Level | What success means |
| --- | --- |
| Secret | Workload loaded the exact new credential version |
| TCP/TLS | Socket opened and certificate/hostname verified validly |
| AMQP authentication | User/token/cert authenticated into the right virtual host |
| Channel | Spring AMQP can open publish/consume channels |
| Topology | Required exchanges, queues, and bindings exist with right permissions |
| Publisher | Messages route properly; confirm/return outcomes are handled |
| Consumer | `@RabbitListener` re-registered and receiving deliveries |
| Business | Messages processed and data transactions committed |

**An open socket is not business recovery.** You must verify both successful publishes and consumer commits after rotation.

## 4. The Hazard Window When Changing One Password on the Same User

Suppose three instances all log in as `orders_worker`:

1. RabbitMQ changes the password of `orders_worker` to a new version.
2. Instances A and B still hold old connections, so they continue publishing and consuming.
3. Instance C restarts or drops network connectivity.
4. C still holds the old password in its environment and cannot reopen its AMQP connection.
5. As A and B eventually reconnect, the remaining instances fail as well.
6. Backlog grows even though immediately after the password change the system looked normal.

The danger is that **stale authentication state is masked by long-lived connections**. Failures can erupt later during an unrelated failover rather than at secret-update time.

**Do not treat "change password first, restart later" as a safe default sequence.** When a single user allows only one valid credential at a time under a given configuration, you need an overlap/rollback mechanism or must accept a controlled outage window.

## 5. Recommended Approach: Two Overlapping Identities

If the broker and security policy allow, provision two identities for the same workload:

- **Blue:** `orders_worker_blue`, currently serving traffic.
- **Green:** new `orders_worker_green`, with equivalent least-privilege permissions.
- Keep blue valid while replicas transition gradually to green.
- Revoke blue after verifying no clients still depend on it.

~~~mermaid
flowchart TD
    A["Blue running"] --> B["Create green + exact vhost permissions"]
    B --> C["Smoke test green"]
    C --> D["Canary rollout"]
    D --> E{"Login, publish, consume, commit OK?"}
    E -->|"No"| R["Halt rollout, rollback to blue"]
    E -->|"Yes"| F["Rolling update remaining replicas"]
    F --> G["Verify no clients still need blue"]
    G --> H["Revoke blue"]
    H --> I["Post-check backlog, DLQ, outbox"]
~~~

This strategy lowers the risk of losing all reconnect capability because blue remains available while green is validated. However, during a window **two users hold permissions simultaneously**; schedule revocation and auditing rather than leaving the old identity alive indefinitely.

### 5.1. Blue/Green Runbook

| Phase | Action | Promotion criterion |
| --- | --- | --- |
| Inventory | List pods, workers, scheduled jobs, bridges, vhosts, brokers, secret versions | No actor using old credentials is missed |
| Create green | Provision new user/credential, assign exact permissions | Green logs into right broker/vhost |
| Isolated test | Publish and consume a test message with a unique ID | Routing, ACK, and business commit succeed |
| Canary | One replica uses green | Zero auth/TLS/permission errors |
| Rollout | Replace in small batches; never stop all consumers at once | New connections genuinely use green |
| Verification | Inspect backlog, confirms/returns, DLQ, logs | All workloads migrated |
| Revoke blue | Disable old identity/secret per policy | Blue cannot open new connections |
| Post-check | Reconcile data and monitoring dashboards | Zero lost messages or unprocessed backlog |

If the old credential suffered a severe compromise, prioritize **emergency revocation** per security policy. In that case, accept a controlled outage instead of extending an overlap window solely to chase zero downtime.

## 6. RabbitMQ Permissions: Logging In Does Not Mean Full Usability

RabbitMQ typically enforces permissions per **virtual host** and `configure`, `write`, `read` resource operations. A principal can authenticate successfully yet lack permission to touch a queue or exchange.

| Task | Broker operation | Permission to verify |
| --- | --- | --- |
| `RabbitTemplate` publish | Write to exchange | `write` on exchange |
| `@RabbitListener` receive | Read and ACK deliveries from queue | `read` on queue |
| `RabbitAdmin` declare topology | Create/inspect exchange, queue, binding | `configure` and related permissions per operation |
| DLQ replayer | Consume DLQ, republish to exchange | `read` on DLQ, `write` on target exchange |
| Broker monitoring | Access management/metrics | Separate observability permissions |

The green account should have **least-privilege permissions**, not system-wide admin rights. If topology is already provisioned by infrastructure, the app should not need declare permissions; prevent `RabbitAdmin` from attempting unexpected declarations.

In smoke tests, verify:

- Can it access the **right virtual host**?
- Can it publish to the **right exchange**?
- Do messages enter the right queue via **bindings**?
- Does the listener consume and ACK successfully?
- Does the app auto-declare topology, and if so, does green have sufficient permissions?

Distinguish **authentication failed** (unable to verify identity) from **authorization failed** (authenticated, but missing permissions). These two failures require different remediation.

## 7. Configuring Spring Boot with External Secrets

Spring Boot 3.x example with `spring-boot-starter-amqp`:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /orders

    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}

    requested-heartbeat: 30s
    connection-timeout: 5s

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
~~~

`RABBITMQ_USERNAME`/`RABBITMQ_PASSWORD` must be securely injected by the runtime environment. This config **does not** automatically hot-reload passwords when Secret Manager updates. If a process reads environment variables at startup, changing external secrets normally requires a **rolling redeploy/restart** to spin up new processes and connections.

### 7.1. Different Secret Sources Behave Differently

| Source | When the secret is updated | How to load the new one |
| --- | --- | --- |
| Environment variables | Running process environment does not auto-update | Restart/redeploy process |
| Kubernetes Secret mounted as volume | Files update with Kubernetes sync mechanism/delay | App must re-read file and open appropriate connection |
| Kubernetes Secret mounted via `subPath` | Lacks automatic update behavior of normal volume mounts | Plan rollout/restart |
| Secret Manager SDK | SDK may return new secret version | Must update connection authentication, not just SDK cache |
| TLS keystore/truststore | New files may appear on disk | New SSL context/connection must load the files |

**Never assume** overwriting a file on disk changes credentials currently active inside the JVM. In principle, you need both **reading the new secret** and **switching to a new connection or a supported refresh mechanism**.

### 7.2. Restart vs. Runtime Refresh

There are two models:

**Rolling restart:** each instance stops/drains, and the new process reads the green secret and opens a new connection. This is relatively straightforward to test with static passwords.

**Dynamic credential refresh:** a credentials provider/token manager fetches the new secret and triggers refresh/re-authentication or reopens connections using library APIs. This must be verified against your **exact RabbitMQ, RabbitMQ Java client, and Spring AMQP versions**; never assume every credential type can swap on a live connection.

Do not arbitrarily mutate the password on a `CachingConnectionFactory` bean assuming all channels, listeners, and publisher confirms atomically transition to the new identity. If you want hot reloading, design and test the entire lifecycle thoroughly.

## 8. Topology Configuration and Verifying the Send/Receive Path

To smoke-test after rotation, build an explicit path from exchange to listener. For example:

~~~java
package com.example.rabbit.security;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {

    static final String EXCHANGE = "orders.events.exchange";
    static final String KEY = "order.changed";
    static final String QUEUE = "orders.events.queue";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("order.failed")
                .build();
    }

    @Bean
    Binding ordersBinding(
            DirectExchange ordersExchange, Queue ordersQueue) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(KEY);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersDlq() {
        return QueueBuilder.durable("orders.events.dlq").build();
    }

    @Bean
    Binding ordersDlqBinding(
            DirectExchange ordersDlx, Queue ordersDlq) {
        return BindingBuilder.bind(ordersDlq)
                .to(ordersDlx)
                .with("order.failed");
    }
}
~~~

These beans can be declared by `RabbitAdmin` if configured. During rotation, green needs appropriate permissions to use or declare resources. A `PRECONDITION_FAILED` error from inequivalent queue arguments **is not a password error** and cannot be cured by retrying authentication.

If production topology already exists, never redeclare queues with different arguments just to test secrets. Use an isolated test queue or verify with operations that do not alter live resources.

## 9. Producer: Publisher Confirms Do Not Automatically Rescue Messages on Reconnect

Example event:

~~~java
package com.example.rabbit.security;

import java.util.UUID;

public record OrderChanged(
        UUID eventId, String orderId, long version, String status
) {}
~~~

When `RabbitTemplate` sends an event and the connection closes immediately during rotation, several outcomes are possible:

- The broker **never received** the message.
- The broker **received** it, but the publisher never saw the confirm.
- The broker received it, yet **could not route** it to any queue due to bindings/permissions.
- The client timed out and cannot know the final outcome with certainty.

Therefore, `convertAndSend()` returning without an exception is **insufficient** to conclude that a consumer processed the event.

### 9.1. Publish Confirmation Example

~~~java
package com.example.rabbit.security;

import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {

    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(OrderChanged event) throws Exception {
        String id = event.eventId().toString();
        var cd = new CorrelationData(id);

        template.convertAndSend(
                OrdersTopology.EXCHANGE,
                OrdersTopology.KEY,
                event,
                message -> {
                    message.getMessageProperties().setMessageId(id);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                cd);

        var confirm = cd.getFuture().get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK: " + confirm.getReason());
        }

        if (cd.getReturned() != null) {
            throw new IllegalStateException(
                    "Message could not be routed to any queue");
        }
    }
}
~~~

This snippet demonstrates publish checking, not a full outbox relay. To serialize the DTO to JSON, configure an appropriate message converter. Also enable correlated confirms, publisher returns, and `mandatory` as shown in the YAML example.

**A `getFuture().get(...)` timeout leaves an uncertain outcome.** Never republish with a brand-new `eventId`. An outbox persisting durable event IDs and payloads lets a relay retry safely.

### 9.2. Outbox Protects the Pre-Publish Window

If updating the Order DB and publishing to RabbitMQ are two separate steps:

~~~text
COMMIT orders.status = PAID
         |
         | process restarts due to rotation
         v
RabbitTemplate.publish never happens
~~~

The event can be **lost completely**. The common solution is inserting into an `outbox_events` table inside the **same database transaction** as the business update; a relay reads the outbox, publishes with a stable `eventId`, and marks it published only after observing an appropriate confirmation.

If the relay restarts after broker confirm but before marking the outbox, it may republish. Thus an outbox targets **at-least-once publish** and requires consumer deduplication.

## 10. Consumer: After DB Commit but Before ACK

Spring AMQP's `AcknowledgeMode.AUTO` listener normally ACKs when the listener succeeds per container semantics. It is **not the same** as unconditional `autoAck=true` in the RabbitMQ Java client.

~~~java
package com.example.rabbit.security;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {

    private final IdempotentOrdersService service;

    public OrdersListener(IdempotentOrdersService service) {
        this.service = service;
    }

    @RabbitListener(queues = OrdersTopology.QUEUE)
    public void on(OrderChanged event) {
        service.applyOnce(event);
        // Wait for DB transaction commit before listener returns.
    }
}
~~~

`IdempotentOrdersService` is the service you implement. If the app stops due to a rolling deployment **after DB commit but before the broker receives the ACK**, the message can be redelivered after reconnect. The consumer must protect side effects with a stable key.

Example inbox table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The right approach is **inserting the marker and applying the business update in the same DB transaction**, backed by a unique constraint so two concurrent consumers cannot execute the effect twice. If the marker already exists, return normally without reapplying side effects; the container can ACK the duplicate delivery.

Never use the RabbitMQ delivery tag as an event ID. Tags change per channel and are invalid as deduplication keys across reconnects or republishes.

## 11. Matrix of Failure Windows During Credential Rotation

| Window | Possible consequence | Risk mitigation |
| --- | --- | --- |
| W1 — Source DB commits, publish never executes | Event never reaches broker | Transactional outbox |
| W2 — Publish sent, confirm never received | Unknown outcome; retry may duplicate | Same eventId, confirms/returns, outbox |
| W3 — Green logs in but lacks write permission | Publish fails despite open connection | Verify authorization on exchange |
| W4 — Green can consume but lacks declare permission | Listener fails to start/recover | Smoke-test `RabbitAdmin` and queue permissions |
| W5 — Listener stops mid-processing | DB may roll back, delivery redelivers | ACK after commit, proper transactions |
| W6 — DB commits but ACK never reaches broker | Duplicate delivery | Inbox/idempotency |
| W7 — Secret store updated, app still uses blue | Reconnect fails after revocation | Rolling restart and verify new connections |
| W8 — TLS trust not updated before server cert | Handshake fails | Overlap CA trust before swapping certs |
| W9 — All consumers restart simultaneously | Backlog spike and recovery storm | Rolling rollout and capacity headroom |
| W10 — Endless retries on bad auth | Connection never succeeds; log flood | Classify errors and rollback/fix secret |

**Authentication retries differ from business retries.** If credentials are wrong, retrying the same password forever fixes nothing. If business handling fails due to a transient DB error, use bounded retries and dead-lettering per policy. Never conflate both mechanisms in one retry loop.

## 12. Rolling Updates and Draining

Credential rotation across multiple replicas should limit how many consumers stop at once:

1. Create green and smoke-test from the target network environment.
2. Update the secret source and trigger deployment of the canary.
3. Verify the canary **opened a new connection** with green.
4. Monitor publisher confirms, listeners, queue depth, and authorization errors.
5. Roll out remaining replicas in batches.
6. Wait for in-flight tasks to reach a durable state or tolerate safe redelivery.
7. Check how many instances/connections still use blue.
8. Revoke blue and monitor post-rotation health.

### 12.1. On Kubernetes

Considerations include:

- `Deployment` rolling strategy with `maxUnavailable` and `maxSurge`.
- `PodDisruptionBudget` where available to control voluntary disruptions.
- `terminationGracePeriodSeconds` long enough for listeners to finish bounded work.
- Appropriate shutdown hooks or listener stop lifecycle so no new deliveries are accepted while draining.
- Purpose-built readiness/liveness probes, avoiding restart loops during brief broker outages.
- A mechanism to trigger rollout when secrets change if the app only loads environment variables at startup.

**Updating a Kubernetes Secret does not restart pods by default.** A running process's environment does not update on Secret edits. Secret volume mounts may update files eventually, yet the app must still re-read them and apply credentials on appropriate connections; `subPath` mounts have different update behavior.

### 12.2. Even with Draining, Redelivery Must Be Tolerated

It is impossible to guarantee every in-flight message finishes before a process is killed. For example, a DB transaction might take 20 seconds while termination grace is only 10 seconds, terminating the pod mid-flight.

A sound system must tolerate both:

- DB rollback before ACK → reprocess.
- DB commit before ACK → detect duplicate and avoid repeating effects.
- Publish sent before confirm arrived → relay retries from outbox.

Thus very low downtime during rotation **does not mean** zero duplicate deliveries.

## 13. Token Rotation and Runtime Refresh

With time-limited OAuth 2.0 tokens, rotation happens much more often than with static passwords. The plan should:

- Fetch tokens from a trusted identity provider, never hardcoded in source.
- Refresh **before token expiration**, leaving margin for jitter and network latency.
- Prevent all instances from hitting the token endpoint simultaneously and causing a load spike.
- Track token refresh failures separately from RabbitMQ connection failures.
- Verify whether the AMQP client library and broker support updating credentials on active connections or require reconnecting.
- When no valid token is available, never silently drop events: hold them in the outbox and send after recovery.

Never claim a specific refresh method exists across all `CachingConnectionFactory` versions or all auth backends. When using a runtime credentials provider, test compatibility and recovery across channels, listeners, and pending publisher confirms in your actual deployment version.

## 14. Rotating TLS Server Certs, Client Certs, and CAs

**Password/token rotation and TLS certificate rotation involve different components.** Replacing server certificates also involves hostname validation, trust chains, and the client's SSL context.

### 14.1. Changing the Broker CA

A safe sequence when the broker will switch to a cert signed by a new CA:

~~~text
Phase 1: clients trust CA-old
Phase 2: clients trust both CA-old and CA-new
Phase 3: broker switches to server cert from CA-new
Phase 4: force clients to open new connections and verify TLS
Phase 5: once all clients migrated, remove CA-old
~~~

If the broker adopts the new CA **before clients trust it**, new connections fail TLS handshakes. Existing TLS connections using the old cert may stay alive for a while; just as with passwords, this **hides reconnect risk**.

### 14.2. Replacing Client Certificates (mTLS)

For mTLS, the application needs to:

1. Issue a new client certificate and private key.
2. Ensure the broker accepts the chain and identity mapping of the new certificate.
3. Update the application's protected keystore.
4. Create a new SSL context/connection loading the new cert, or use a verified reload mechanism.
5. Verify new connections and publish/consume flows.
6. Revoke the old client certificate per policy.

Never log private keys or keystore contents. Never disable hostname verification or certificate validation just "to get rotation through".

### 14.3. Classifying TLS Failures

| Symptom | Likely root cause |
| --- | --- |
| TLS handshake fails, unknown CA | Truststore lacks the new CA |
| Hostname mismatch | SAN/hostname or DNS mismatch |
| Client cert rejected | Invalid mTLS certificate, chain, or identity mapping |
| TLS OK yet AMQP auth fails | Wrong username/password/token/vhost |
| AMQP auth OK yet declare fails | Missing `configure` permission or topology conflict |
| Old connections OK yet new ones fail | Secret/trust/SSL context has not been refreshed |

## 15. Monitoring and Completion Criteria

To avoid declaring "rotation succeeded" prematurely, measure **which credential new connections use** alongside message progress:

| Metric / event | Why it matters |
| --- | --- |
| Active connections by principal/version | Verifies green has taken over |
| Authentication failures | Detects wrong or expired credentials |
| Authorization failures | Detects missing queue/exchange/vhost permissions |
| TLS handshake failures | Detects cert/CA/hostname mismatches |
| Reconnect attempts, connection churn | Spots recovery storms |
| Listeners registered/active | Confirms consumers recovered |
| Publisher confirm ACK/NACK/timeout | Separates confirmed publishes from uncertain ones |
| Publisher returns | Detects broken bindings/routing |
| Queue ready/unacked and wait times | Measures backlog and in-flight load |
| Redelivery count and dedup hits | Measures rolling restart impact |
| Outbox pending, oldest age | Identifies events stuck pre-publish |
| DLQ size/oldest age | Identifies unhandled poison messages |
| Time to first successful business commit | Measures business recovery |

These names represent **metric concepts**—do not assume Spring Boot exports all of them out of the box. Labels should include broker/vhost, workload, instance, and **non-sensitive credential version**. Never put passwords/tokens into metric labels.

### 15.1. What Must Hold True Before Revoking Blue

- All instances/background jobs have rolled onto the green version.
- Actively verified **newly opened** connections using green.
- Publishers publish to the right exchange with valid confirms/returns.
- Listeners receive and process messages through DB commit.
- No old app instances still rely on blue to reconnect.
- Outbox/DLQ show no unexplained abnormal backlog.
- A rollback path is preserved or safe revocation is confirmed.

After revoking blue, verify that **new connections with blue are rejected** and **green continues working**.

## 16. Rotation Test Scenarios

Run only in a test environment with isolated brokers, vhosts, and messages. Never revoke live users/certs in production outside formal change management.

### A. Blue → Green Happy Path

1. Create green user with least-privilege permissions.
2. Test connectivity from the app's network path.
3. Publish a test event and verify confirm/routing.
4. Let the green listener process, ACK, and persist the result.
5. Perform a rolling deployment across replicas.
6. Confirm green is used by all instances; revoke blue.

**Expected:** message flow continues without depending on blue.

### B. Secret Changed but Process Not Reloaded

1. Run pods on blue.
2. Update secret in Secret Manager/Kubernetes.
3. Leave processes running without restarting.
4. Verify blue connections may still exist.
5. Attempt opening a new connection using what the process actually holds.

**Expected:** demonstrates secret store updates do not automatically update applications/connections.

### C. Revoking Blue Before Rollout Completes

1. Leave one replica still using blue.
2. Revoke blue on the test broker.
3. Force that replica to reconnect.
4. Observe authentication failures and backlog growth.
5. Restore or properly migrate the replica to green.

**Expected:** distinguishes surviving old connections from actual reconnect capability.

### D. Green Has Right Password but Missing Permissions

1. Grant green login rights without publish/consume/declare permissions.
2. Test each operation.
3. Observe authorization failures.
4. Grant only least-privilege permissions required and re-test.

**Expected:** healthy connection does not equal healthy topology/consumer.

### E. Publish Reached Broker but Confirm Was Lost

1. Insert event `E42` in the outbox.
2. Publish and trigger a disconnect before the caller receives the confirm.
3. Keep the outbox state eligible for retry.
4. After reconnect, republish the same `E42`.
5. Verify the consumer blocks duplicate side effects.

**Expected:** zero lost events and zero duplicate effects.

### F. Consumer DB Commit Succeeded but ACK Was Lost

1. Consumer receives `E43`, commits DB and inbox marker.
2. Drop connection before the broker receives ACK.
3. Let `E43` redeliver after recovery.
4. Verify the marker blocks a second update.

**Expected:** redelivery handled cleanly during rolling updates.

### G. CA Rollover

1. Install both CA-old and CA-new in client truststores.
2. Replace the test broker cert with one signed by CA-new and proper SAN.
3. Open a new TLS connection; verify auth and listeners.
4. Remove CA-old only after all clients migrate.

**Expected:** zero TLS handshake outage window.

### H. Token Provider Outage

1. Simulate the provider failing to issue new tokens.
2. Let the old token approach expiration.
3. Observe refresh failures and reconnect attempts.
4. Verify the publisher keeps events in the outbox.
5. Restore the provider and measure recovery time.

**Expected:** token failure does not drop unpublished messages.

### I. Rolling Restart vs. Simultaneous Restart

1. Send constant load and measure throughput.
2. Stop all consumers simultaneously in a test and measure backlog.
3. Compare against a replica-by-replica rolling restart.
4. Measure backlog catch-up time, redeliveries, and confirm timeouts.

**Expected:** demonstrates benefits of draining/capacity headroom and their limits.

### J. Broken Binding After Rotation

1. Log in as green successfully.
2. Intentionally break a binding in the test environment.
3. Publish with `mandatory`/returns enabled.
4. Verify message returns or routing failure is recorded.
5. Restore topology and retry from outbox.

**Expected:** distinguishes auth success from routing success.

## 17. Runbook When Rotation Fails

When rotation halts publishing or spikes backlog, investigate in order:

1. **Isolate:** which broker/vhost, workload, and credential version?
2. **Classify failure:** TLS handshake, authentication, authorization, topology, routing, or business handler.
3. **Halt further rollout:** stop spreading broken config to more instances.
4. **Preserve data:** never purge outboxes, queues, or DLQs merely to shrink backlog numbers.
5. **Smoke-test green:** from the app's exact network/vhost/permission context.
6. **Recover or rollback:** fall back to still-valid blue if safe, or fix green.
7. **Dampen reconnect storms:** apply reasonable backoff and avoid liveness restart loops.
8. **Confirm business recovery:** publisher confirms, listener deliveries, and DB commits.
9. **Reconcile duplicates/losses:** by event ID across outbox, consumer inbox, and DLQ.
10. **Post-mortem:** update rotation plans, instance inventories, and revocation timing.

Example meaningful log without secrets:

~~~text
workload=orders-consumer broker=rabbitmq.internal
vhost=/orders credentialVersion=green-2026-11
event=amqp_authentication_failed

workload=orders-consumer broker=rabbitmq.internal
vhost=/orders credentialVersion=green-2026-11
event=listener_recovered queue=orders.events.queue

workload=orders-publisher broker=rabbitmq.internal
credentialVersion=green-2026-11
event=publisher_confirmed eventId=E42
~~~

This format **illustrates custom instrumentation**, not fields automatically present in default Spring AMQP logs (`credentialVersion` is custom).

## 18. Common Mistakes and Checklist

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Rotating same user's password before updating pods | Reconnects with old secret fail | Blue/green or verified synchronized runbook |
| Treating Secret update as connection refresh | App keeps using old identity | Rolling restart or tested refresh |
| Seeing open connections and assuming green is active | Connections may still be blue | Force new connections and verify |
| Revoking blue right after canary | Old jobs/pods cannot reconnect | Inventory every workload |
| Granting green excessive admin permissions | Larger blast radius on leak | Least privilege |
| Forgetting to check `RabbitAdmin` | Login OK yet declare fails | Check `configure/read/write` |
| Disabling TLS verify on CA swap errors | Risk connecting to spoofed broker | Dual trust / hostname checks |
| Restarting all pods at once | Queue backlog, reconnect storm | Rolling updates, draining |
| Retrying publish with a new ID | Duplicate business effects | Outbox + stable event ID |
| ACKing before DB commit | Lost side effects on crash | Commit before ACK |
| Lacking inbox/dedup | Redelivery causes duplicate effects | Unique key and transaction |
| Deleting DLQ or outbox during errors | Loss of audit/replay data | Preserve and reconcile |

### Production Checklist

- [ ] Identified secret types, brokers, vhosts, and all workloads using current credentials.
- [ ] Zero secrets stored in source, logs, command history, or telemetry.
- [ ] Green identity/overlap strategy and rollback plan aligned with policy.
- [ ] Green holds least-privilege permissions for exact exchanges, queues, bindings, and vhost.
- [ ] New secret is **loaded in-process** and **used to open new connections**.
- [ ] Canary, rolling update, draining, and connection/consumer monitoring in place.
- [ ] Publisher confirms/returns and transactional outbox enabled for critical messages.
- [ ] Consumer commits before ACK, with idempotency guarding redeliveries.
- [ ] Connection retries separated from business retries; DLQ has bounded termination.
- [ ] TLS certificate/CA rotation never disables certificate verification.
- [ ] Metrics cover auth errors, broker readiness, queue depth, outbox, DLQ, and duplicate suppression.
- [ ] Tested lost confirms, lost ACKs, stale secrets, early blue revocation, missing permissions, and TLS mismatches.
- [ ] Old identity is revoked only after verification completes or when a security incident requires emergency revocation.

## 19. Summary

**RabbitMQ connection credential rotation** comes down to three things: **the new secret is accepted**, **the application actually uses it on new connections**, and **in-flight messages stay protected across disconnects**. A change in Secret Manager or Kubernetes does not complete rotation if running processes still hold old credentials or fail to reconnect.

In **SPRING_AMQP**, a reliable workflow is usually **prepare green → smoke test → canary/rolling rollout → verify publishers, listeners, and business commits → revoke blue**. `CachingConnectionFactory` and listener containers help recover connections/channels, yet cannot eliminate the unconfirmed-publish or pre-ACK-commit windows on their own. You still need **an outbox, confirms/returns, consumer idempotency, retry/DLQ, and end-to-end monitoring**.

Judge rotation complete using three questions: **Which credential do new connections use? How were in-flight messages recovered? And did we prove no workload still depends on the old credential before revoking it?**
