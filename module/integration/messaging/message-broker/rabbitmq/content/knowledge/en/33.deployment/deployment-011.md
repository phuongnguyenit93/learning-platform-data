# Post-Deployment Verification via Messaging Round Trips and Data Validation

## Lesson Objectives

After this lesson, you will be able to:

1. Design **post-deployment verification** for RabbitMQ across four layers: healthy node/cluster, accurate topology and permissions, **real message publish–consume**, and **committed, reconciled business outcomes**.
2. Distinguish TCP listeners, health endpoints, publisher confirms, mandatory returns, consumer acknowledgements, and **business success**; never substitute one signal for the others.
3. Write a **canary/smoke test** with the RabbitMQ Java Client using `messageId`, `correlationId`, SHA-256 checksums, persistent delivery, publisher confirms, mandatory returns, manual consumer ACK, and bounded timeouts.
4. Integrate verification into Spring AMQP, checking deserialization/schemas, idempotency, and transaction commits; catch wrong exchanges, routing keys, bindings, virtual hosts, queue types, and ACL permissions.
5. Verify quorum/cluster membership, retry/DLX/parking, message TTL, disk/memory alarms, backlogs, and Prometheus metrics without corrupting live production data.
6. Build **deployment gates**, **GO/NO-GO** decision rules, rollback/roll-forward plans, event ID reconciliation, and repeatable verification reports.

This lesson belongs to the **Deployment** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging systems with RabbitMQ using exchanges, queues, bindings, and routing in Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

> **Core principle:** "RabbitMQ is running" **does not equal** "the app sends and receives properly and data was processed." Mark a deployment successful only when you have **evidence at every responsibility boundary**—from the event producer, through the broker, to the consumer and durable destination state.

## 1. After Deployment, What Are We Actually Verifying?

Suppose Orders emits `OrderCreated` to an exchange, RabbitMQ routes it to quorum queue `inventory.orders.q`, and the Inventory consumer updates its database:

~~~mermaid
flowchart LR
    O["Orders<br/>outbox + producer"] --> X{"orders.events.x"}
    X -->|"order.created"| Q[("inventory.orders.q<br/>quorum queue")]
    Q --> C["Inventory consumer"]
    C --> DB[("Inventory DB")]
    O -. "publisher confirm" .-> X
    C -. "manual/AUTO ACK after commit" .-> Q
    Q -->|"reject / DLX"| D[("inventory.orders.parking.q")]
~~~

A check that merely pings the broker misses all of these failures:

- The exchange exists yet the **binding is missing** or has the wrong routing key.
- The producer connects to the **wrong vhost** and publishes into a different topology.
- The queue was declared **classic** when the plan required **quorum**.
- The producer account can connect yet lacks **`write`** on the exchange.
- The producer receives a publisher confirm ACK for a message **routed to zero queues**.
- The consumer receives the message yet fails to deserialize the new JSON/schema.
- The consumer runs yet its database transaction **rolls back** or business effects never commit.
- Messages are ACKed too early and lost if the consumer crashes.
- Retry/DLX is misconfigured so failed events are **dropped** instead of reaching parking.
- A quorum queue claims three members on paper while one or more replicas are offline or lagging.
- A disk/memory alarm blocks publishers even while REST health endpoints still return 200.

### Four Verification Layers

| Layer | Checks | Required Evidence | **Does Not Prove** |
| --- | --- | --- | --- |
| **L1: Node/cluster** | Broker running, AMQP listener, resource alarms, vhosts | CLI/HTTP health, alarm states | Correct bindings/consumers/DB |
| **L2: Topology & security** | Vhost, exchanges, queues, bindings, queue types, DLX, ACLs | Definitions/runtime checks and broker metadata | Messages actually routed/consumed |
| **L3: Transport E2E** | Publish → route → consumer receives → ACK | Canary ID, publisher confirm, no return, checksum match | Production consumer business transaction committed |
| **L4: Business E2E** | Outbox → broker → consumer → durable DB commit | Event ID appears once in business state, reconciled | Every other event outside test scope is guaranteed fine |

**L1–L3 are necessary, not substitutes for L4.** A canary on a dedicated queue proves the **canary transport path** works; it does not test production exchanges, bindings, or consumer business logic. To validate deployed app logic, also run a **business synthetic transaction** through a safely designed real path.

## 2. Lock In GO/NO-GO Criteria Before Deploying

Never wait until after deployment to decide "it passes if the queue looks empty." Write the acceptance contract upfront:

| Criterion | Minimum PASS Condition |
| --- | --- |
| Broker readiness | In-scope nodes run the target version, AMQP listeners ready, zero abnormal alarms |
| Topology | Vhosts, exchanges, queues, bindings, arguments, and policies match design |
| Security | Producers/consumers sign in with intended identities; write/read scoped strictly to permitted resources |
| Canary transport | Publish unique `eventId`, receive confirm ACK, **zero mandatory returns**, target queue receives exact bytes/properties |
| Consumer ACK | ACK occurs only after valid processing; message marked done on queue |
| Business completion | Destination transaction **committed**; query by `eventId` and business key matches |
| Integrity | Checksum/schema/correlation/`eventId` match; zero unexpected messages or duplicate business effects |
| Retry/DLX | Negative case enters intended retry/parking path without infinite requeues or silent drops |
| Quorum | Members/leader/majority healthy per HA design |
| SLO | End-to-end latency, publish confirms, and lag/backlog within agreed bounds |
| Recovery | Rollback/roll-forward plan ready, preserving ability to process accepted events |

Example policy:

~~~text
GO:
  L1 + L2 + L3 + L4 all PASS
  Zero critical alarms, missing confirmed events, or schema mismatches
  P95 E2E canary and real-synthetic latencies within SLO

NO-GO:
  Any mandatory check is FAIL or UNKNOWN after timeout
  Message landed in wrong queue/vhost, publisher returned/unconfirmed
  Consumer commit failed or outcome unproven
  Risk of unreconciled message loss
~~~

For the canary, "message unseen after 15 seconds" is a **FAIL/TIMEOUT** per test policy—not proof the message vanished. Its final state could be pending, retrying, unroutable, or grabbed by another consumer; investigate and reconcile before retrying or rolling back.

## 3. Preflight: Checking Nodes, Cluster, Listeners, and Alarms

### 3.1. Official Health Check Levels

~~~bash
# Run on an authorized RabbitMQ node/host.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q check_virtual_hosts
rabbitmq-diagnostics cluster_status
~~~

Step by step:

- `ping`: Erlang runtime is alive and CLI can connect/authenticate to the node.
- `status`: detailed node info and resource stats.
- `check_running`: the RabbitMQ application is running (not stopped/paused).
- `check_local_alarms`: zero resource alarms **on that node**; inspect remaining nodes too.
- `check_virtual_hosts`: checks vhost status.
- `cluster_status`: cluster nodes, Erlang mesh, and cluster overview.

**Never treat these commands combined as proof messages are processed:** even when all exit 0, a producer may have the wrong routing key or a consumer may lack DB access.

### 3.2. Health via the Management HTTP API

When `rabbitmq_management` is enabled, RabbitMQ exposes:

~~~http
GET /api/health/checks/ready-to-serve-clients
~~~

This endpoint returns `200` when the node passes readiness checks (node in service, AMQP/AMQPS listeners up, under connection limits) and `503` otherwise. It **does not exercise consumer/producer business round trips**.

~~~bash
# In an environment with HTTPS and auth enabled for Management API:
# Illustrates endpoint only; never embed passwords in commands.
curl --fail-with-body --silent --show-error \
  --user "$RMQ_MONITOR_USER" \
  "https://rabbit-node.internal:15671/api/health/checks/ready-to-serve-clients"
~~~

`curl --user "$RMQ_MONITOR_USER"` may prompt interactively depending on environment; in CI use proper secret injection and avoid printing credentials. Never turn on plaintext HTTP over the Internet just to poll a health check.

**Avoid deprecated endpoints:** `GET /api/aliveness-test` is deprecated and a no-op in modern RabbitMQ; `rabbitmqctl node_health_check` is likewise unsuitable as a transactional test. Use targeted health checks and an **application-controlled canary**.

### 3.3. Scope Must Cover Every Relevant Node

| Item | Where to Verify |
| --- | --- |
| Broker liveness/readiness | Every node in rollout scope and peer cluster nodes |
| TCP/AMQPS listener | Exact endpoint **real clients** use, including load balancer/DNS |
| Disk/memory alarms | Cluster nodes, especially nodes hosting replicas |
| Quorum queues | Leader **and** followers/members; active majority |
| Client authentication | Exact URI/vhost/TLS cert/usernames used by producers and consumers |
| Business transaction | Newly deployed app **and** real downstream DB/service |

A Kubernetes readiness probe checking only `localhost:5672` can pass even while a TLS proxy, NetworkPolicy, or app vhost credential is broken. **To verify the real path**, run the canary from the same network context and identity as the deployed app.

## 4. Verifying Topology and Permissions Before Sending the Canary

### 4.1. What to Compare Against Manifests

~~~mermaid
flowchart LR
    V["vhost: /orders"] --> X{"exchange: orders.events.x<br/>type=direct, durable"}
    X -->|"routing key=order.created"| Q[("queue: inventory.orders.q<br/>type=quorum, durable")]
    Q --> C["Inventory consumer<br/>read permission"]
    X -. "producer write permission" .-> P["Orders producer"]
    Q -. "DLX policy/arguments" .-> D{"inventory.parking.x"}
    D --> PQ[("inventory.parking.q")]
~~~

Verify:

1. Exact `vhost`; production `/orders` is distinct from `/`. AMQP URIs with virtual host paths must be percent-encoded properly (`/%2F` for vhost `/`).
2. Exchange **name, type** (direct/topic/fanout/headers), durable flag, and alternate-exchange if used.
3. Queue **type** (**classic/quorum/stream**), durability, arguments, and vhost.
4. Bindings: source, destination, routing key/pattern. One wrong character triggers mandatory returns.
5. Permissions: producer holds **`write`** on exchange, consumer holds **`read`** on queue, provisioner holds configure/bind as required.
6. DLX, message TTL, delivery limit, and overflow policies are intentional—never leave `drop-head` silently on critical events.
7. Queue consumer count and app state; **having consumers** does not guarantee they are processing/committing cleanly.

Reference broker commands:

~~~bash
rabbitmqctl list_vhosts name
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_queues -p /orders \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders
rabbitmqctl list_permissions -p /orders
rabbitmq-diagnostics cluster_status
~~~

**Note:** broker CLI output confirms **metadata and state at the moment of inspection**. During deployments, rollouts may still change policies/bindings or reconnect consumers; always run live publish–consume checks once topology settles.

### 4.2. A Quorum Queue Is Not Just the Word "quorum" in Its Name

~~~bash
rabbitmq-queues quorum_status -p /orders inventory.orders.q
~~~

Inspect the leader, member count, replica states, active nodes, and majority. `x-quorum-initial-group-size=3` is an **initial declaration** setting, not proof all members are healthy now; classic queues inside a three-node cluster **do not replicate** messages automatically.

**Never take down nodes in production as part of post-deploy smoke testing.** Run real failover tests in staging with an equivalent cluster and an approved fault-injection plan.

### 4.3. Separate "Provision" from "Probe"

The **provisioner** holds `configure` rights on topology and runs before apps. The **probe runtime** should hold minimal permissions to:

- `read` one dedicated canary queue.
- `write` one dedicated canary exchange.
- Never purge/delete production queues.
- Never auto-create exchanges/queues in production.
- Never read business data outside its test scope.

**Never call `queueDeclare(...)` with a read/write-only user** and "fix" errors by granting administrator. Inside probes, use `queueDeclarePassive`/`exchangeDeclarePassive` to confirm provisioned resources exist; to verify bindings, publish mandatory and receive live.

## 5. Designing a Data-Verifiable Canary

### 5.1. Use a Dedicated, Explicitly Named Canary Path

~~~mermaid
flowchart LR
    CI["Deployment verifier"] -->|"mandatory publish"| EX{"deploy.canary.x"}
    EX -->|"deploy.canary"| CQ[("deploy.canary.q")]
    CQ -->|"manual ACK"| CI
    EX -. "publisher confirm" .-> CI
~~~

Example on vhost `/deployment-lab`:

| Resource | Example Value | Permissions / Rules |
| --- | --- | --- |
| Exchange | `deploy.canary.x`, durable direct | Pre-provisioned |
| Queue | `deploy.canary.q`, durable classic | **Dedicated** to one probe run; zero other app consumers |
| Binding | Key `deploy.canary` | Must match; verified via live delivery |
| Canary identity | `deployment_probe` | Read queue, write exchange; zero `configure` |
| Message | UUID `eventId`, UUID `correlationId`, body SHA-256 | Zero PII, sensible TTL, clear ownership |
| Deadline | e.g., 15 seconds | Bounded timeout, `RUN FAILED` criterion |

**Why a dedicated queue?** If a canary runs `basic.get` on a real business queue, it could steal a delivery from business consumers; calling `purge` could wipe user data. A dedicated canary queue allows repeatable tests without touching business traffic.

**Never auto-delete the canary queue** when a check fails: unacked or returned messages are needed for investigation. Clean up pipeline-owned resources **after** auditing per approved retention rules.

### 5.2. Use Checksums to Verify Bytes, Not Just "Non-Empty Text"

Canary message payload:

~~~json
{
  "eventId": "a77c5481-dbe7-4b4c-9149-a12da8fd43cd",
  "correlationId": "deploy-2026-11-28-xyz",
  "kind": "deployment-canary",
  "schemaVersion": 1,
  "sentAtUtc": "2026-11-28T07:45:00Z",
  "payload": "probe-only-no-business-effect"
}
~~~

Compute SHA-256 over the **exact `byte[]` body** before publishing and send it in a probe-defined header. The consumer reads the delivery and compares **byte-by-byte hash**, `messageId`, `correlationId`, content type, schema marker, and parsed payload—never just `contains("probe")`.

A checksum in an AMQP header catches **accidental corruption or serializer mismatches**, **not malicious tampering**: any attacker able to publish could alter both body and hash. Preventing tampering requires HMAC/application signatures, protected private keys, and strict TLS/ACLs.

### 5.3. Choose Durability Matching What You Want to Verify

- A canary verifying basic AMQP transport can use a **classic durable queue + persistent message + confirms**, avoiding unnecessary Raft churn.
- To verify **quorum replication/majority**, use a separate properly provisioned quorum queue and inspect member health.
- If production uses a **Spring JSON converter**, also run a business synthetic message through the exact real converter/contract; a raw-byte canary **does not** test converters.
- For **streams**, follow offset/consumer-group semantics; reading records does not delete them from the retained log.

A "green" transport canary only proves the **canary path is green**. L4 still requires verifying the real application and business data.

## 6. Provisioning Canary Topology with the Java Client

Run this **once during provisioning** using an account with `configure` rights on `deploy.canary.*`. Never grant configure permissions to the smoke-test runtime merely to make declare calls succeed.

### 6.1. Java Dependency

Example uses Java 17 and RabbitMQ AMQP 0-9-1 Java Client 5.x:

~~~xml
<!-- dependencies section of pom.xml for a standalone example -->
<dependencies>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.38.0</version>
  </dependency>
</dependencies>
~~~

Pick a Java Client version tested against your project's BOM, security policy, and RabbitMQ release; `5.38.0` was a stable version used when authoring this example and may not be the latest when you read it.

### 6.2. Dedicated Least-Privilege Provisioner Class

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class CanaryTopologyProvisioner {
    static final String EXCHANGE = "deploy.canary.x";
    static final String QUEUE = "deploy.canary.q";
    static final String ROUTING_KEY = "deploy.canary";

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(required("RMQ_PROVISION_AMQP_URI"));
        f.setConnectionTimeout(5_000);
        if (required("RMQ_PROVISION_AMQP_URI")
                .startsWith("amqps://")) {
            f.enableHostnameVerification();
        }

        try (Connection connection =
                 f.newConnection("deployment-canary-provisioner");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            AMQP.Queue.DeclareOk declared = channel.queueDeclare(
                QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
            System.out.printf(
                "Canary topology ready, queue=%s, messages=%d%n",
                declared.getQueue(), declared.getMessageCount());
        }
    }
}
~~~

**Permission boundary:** this example uses a separate provisioner URI; over AMQPS, supply CA trust and hostname verification. `rabbitmqctl set_permissions`, IaC topology provisioning, or admin tooling work equally well; the key is **creating the exact queue and binding intentionally** without accidentally redeclaring production queues with conflicting types/arguments.

**Queue type:** this canary declares a durable **classic** queue using the vhost/broker default queue type (if a default queue type policy applies, verify and declare explicitly as needed). It tests transport only. To test quorum, create a **separate queue** with `x-queue-type=quorum` on a multi-node cluster; never change an existing queue's type by redeclaring it.

## 7. Java Client: Publish, Confirm, Receive, Verify, ACK

This is a **bounded-time smoke test**, not a long-lived consumer. Run it using the **probe identity's** environment URI, with only this process consuming the canary queue during the test. If validation fails, the program **does not ACK** the invalid delivery so it requeues when the channel closes for operator investigation.

### 7.1. Complete `DeploymentCanary.java`

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class DeploymentCanary {
    private static final String EXCHANGE = "deploy.canary.x";
    private static final String QUEUE = "deploy.canary.q";
    private static final String KEY = "deploy.canary";

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Missing environment variable " + key);
        }
        return value;
    }

    private static String sha256(byte[] bytes) throws Exception {
        byte[] digest = MessageDigest
            .getInstance("SHA-256").digest(bytes);
        return HexFormat.of().formatHex(digest);
    }

    private static void verify(
            com.rabbitmq.client.Delivery delivery,
            String expectedId,
            String expectedCorrelation,
            byte[] expectedBody,
            String expectedHash) throws Exception {
        AMQP.BasicProperties props = delivery.getProperties();
        if (!expectedId.equals(props.getMessageId())) {
            throw new IllegalStateException("messageId mismatch");
        }
        if (!expectedCorrelation.equals(props.getCorrelationId())) {
            throw new IllegalStateException(
                "correlationId mismatch");
        }
        if (!"text/plain".equals(props.getContentType())) {
            throw new IllegalStateException("contentType mismatch");
        }
        Object headerHash = props.getHeaders().get("sha256");
        if (headerHash == null
                || !expectedHash.equals(headerHash.toString())) {
            throw new IllegalStateException("sha256 header mismatch");
        }
        byte[] actual = delivery.getBody();
        if (!MessageDigest.isEqual(actual, expectedBody)
                || !expectedHash.equals(sha256(actual))) {
            throw new IllegalStateException(
                "Canary body changed in transit");
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_PROBE_AMQP_URI");
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(false);
        if (uri.startsWith("amqps://")) {
            factory.enableHostnameVerification();
        }

        String eventId = UUID.randomUUID().toString();
        String correlationId = UUID.randomUUID().toString();
        byte[] payload = (
            "deployment-canary|eventId=" + eventId
            + "|sentAtUtc=" + Instant.now()).getBytes(
                StandardCharsets.UTF_8);
        String expectedHash = sha256(payload);

        CountDownLatch received = new CountDownLatch(1);
        AtomicReference<Throwable> validationError =
            new AtomicReference<>();
        AtomicReference<String> returnReason =
            new AtomicReference<>();
        AtomicBoolean consumerAcked = new AtomicBoolean(false);

        try (Connection connection =
                 factory.newConnection("deployment-canary")) {
            // Consumer callback and publisher use separate channels.
            try (Channel consumer = connection.createChannel();
                 Channel publisher = connection.createChannel()) {

                consumer.exchangeDeclarePassive(EXCHANGE);
                AMQP.Queue.DeclareOk queue =
                    consumer.queueDeclarePassive(QUEUE);

                // Queue DEDICATED to one run; zero other consumers.
                if (queue.getMessageCount() != 0
                        || queue.getConsumerCount() != 0) {
                    throw new IllegalStateException(
                        "Canary queue is not isolated/empty");
                }

                consumer.basicQos(1);
                DeliverCallback callback = (consumerTag, delivery) -> {
                    try {
                        verify(delivery, eventId, correlationId,
                            payload, expectedHash);

                        // ACK after verifying payload integrity.
                        consumer.basicAck(
                            delivery.getEnvelope().getDeliveryTag(),
                            false);
                        consumerAcked.set(true);
                    } catch (Throwable failure) {
                        // Do not ACK/NACK: closing the channel
                        // requeues the unacked delivery.
                        validationError.set(failure);
                    } finally {
                        received.countDown();
                    }
                };
                consumer.basicConsume(QUEUE, false,
                    callback, tag -> {});

                publisher.confirmSelect();
                publisher.addReturnListener(returned ->
                    returnReason.set(returned.getReplyText()));

                AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .correlationId(correlationId)
                        .contentType("text/plain")
                        .deliveryMode(2)
                        .headers(Map.of(
                            "sha256", expectedHash,
                            "kind", "deployment-canary",
                            "schemaVersion", 1))
                        .build();

                long startNanos = System.nanoTime();
                publisher.basicPublish(
                    EXCHANGE, KEY, true, properties, payload);

                // Confirm proves broker received publish;
                // mandatory return proves routing failed.
                publisher.waitForConfirmsOrDie(10_000);
                if (returnReason.get() != null) {
                    throw new IllegalStateException(
                        "Unroutable: " + returnReason.get());
                }

                if (!received.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Timed out waiting for canary delivery");
                }
                if (validationError.get() != null) {
                    throw new IllegalStateException(
                        "Canary integrity check failed",
                        validationError.get());
                }
                if (!consumerAcked.get()) {
                    throw new IllegalStateException(
                        "Consumer did not ACK canary");
                }

                long elapsedMs =
                    TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startNanos);
                System.out.printf(
                    "PASS eventId=%s sha256=%s roundtripMs=%d%n",
                    eventId, expectedHash, elapsedMs);
            }
        }
    }
}
~~~

### 7.2. Why Does This Code Use Two Channels?

RabbitMQ Java Client advises against publishing **concurrently from multiple threads on the same `Channel`**. Here the listener callback ACKs on the consumer channel while the main thread publishes and awaits confirms on the publisher channel—never sharing one channel across threads for publish/ACK.

### 7.3. What Does This Program Actually Prove?

| Step | Proof |
| --- | --- |
| Connect via `RMQ_PROBE_AMQP_URI` | DNS/network/TLS/credentials/vhost allow opening an AMQP connection |
| Passive declare exchange/queue | Both resources were pre-provisioned with exact names/vhost |
| Empty queue and 0 consumers beforehand | Probe has exclusive delivery window for this run |
| `basicPublish(..., mandatory=true)` | Broker must return the message if unroutable |
| `waitForConfirmsOrDie` | Broker ACKed publish, or test fails on NACK/timeout |
| Empty return listener | Zero mandatory returns on this test publish |
| Consumer receives `eventId`/`correlationId` | Message matches this specific run |
| Body and SHA-256 match | Payload unaltered in transit |
| Consumer sends `basicAck` without error | Delivery ACKed at protocol level by client |

**Critical caveat:** `basicAck` is a one-way frame with **no publisher-style confirm sent back to the consumer**. Thus `consumerAcked=true` proves the client sent `basicAck` without a synchronous error; it is **not** absolute proof the broker processed the ACK if the network dropped at that instant. To verify the canary left the queue, inspect the queue **after the consumer/channel closes and the broker settles**, and use a durable business completion record when stronger proof is needed.

This test **creates zero business side effects**, does not test app DLX/schemas, and **never** proves "exactly-once." It measures only a **single-process round trip**, since `System.nanoTime()` cannot be subtracted across different hosts/processes.

### 7.4. How to Run It Safely

~~~text
1. Provision exchange, queue, and binding via CanaryTopologyProvisioner
   using RMQ_PROVISION_AMQP_URI.
2. Grant probe identity write on deploy.canary.x and
   read on deploy.canary.q in the right vhost.
3. Ensure only one pipeline run owns this queue;
   if deployments run concurrently, allocate one queue per run.
4. Inject RMQ_PROBE_AMQP_URI from secret manager; never print to CI logs.
5. Run DeploymentCanary; require exit code=0 and one PASS line.
6. Archive eventId, hash, timestamps, and status for audit.
7. On FAIL, keep message/queue for investigation; never auto-purge.
~~~

Windows/Linux shells differ in how secrets enter environment variables; **never put URIs containing passwords directly into instructions or pipeline logs**. Use `amqps://` over untrusted networks and verify CA/hostname and NetworkPolicies. Topology provisioning belongs in a dedicated migration/Helm/IaC step rather than app startup when runtime users lack `configure`.

## 8. Negative Controls: Verify Your Test Actually Catches Failures

A smoke test that "always passes" might be a **false green**. To verify the probe detects routing/data errors, run negative controls **in a lab only**:

| Case | Intentional Change | Expected Probe Outcome |
| --- | --- | --- |
| N01 | Delete binding `deploy.canary` | Mandatory return fires; test FAILS despite confirm ACK |
| N02 | Point URI at vhost missing resources | Passive declare fails; FAILS |
| N03 | Revoke `write` on exchange | `ACCESS_REFUSED`/channel error; FAILS |
| N04 | Revoke `read` on queue | Consume rejected; FAILS |
| N05 | Mutate `messageId` before verification | Event ID check fails |
| N06 | Flip one byte in body (lab harness) | SHA-256/byte check fails |
| N07 | Leave a stale message in canary queue | Preflight non-empty check FAILS instead of reading stale data |
| N08 | Consumer skips ACK | Tool times out or message stays unacked; never reports business success |
| N09 | RabbitMQ node stops AMQP listener | Connect/readiness FAILS |
| N10 | Misconfigured TLS trust | Handshake FAILS; verification never bypassed |

**Never run negative controls against live production business queues.** Use dedicated test queues, fake IDs, and scoped permissions. The goal is proving the check turns red on real faults—not breaking production data "to be thorough."

## 9. Spring AMQP: Verifying Real Consumers and Database Commits

The raw-bytes canary answered "does the AMQP path work?". Now verify the **newly deployed application code**: new serializer/JSON converter, event schema, listener container, retry rules, transactions, idempotency, and business output.

### 9.1. Never Let a Test Event Trigger Unintended Real Side Effects

A **business synthetic event** needs a strict safety contract:

- `tenantId=deployment-test` or an **explicitly supported** application sandbox entity that never triggers real payments, shipments, or user notifications.
- Unique `eventId` and `orderId` per run, marked `synthetic=true` with a trace expiration.
- Consumer executes **the exact handler/schema/transaction path under test**—never route a shortcut bypassing real logic.
- Outcome persists in a **durable table/audit record** queryable by `eventId` after listener ACK.
- Clean up test records under approved retention/reconciliation rules; **never delete real production orders**.

**If the system lacks a safe synthetic mode, never inject fake `OrderCreated` events into live flows.** Use an equivalent staging setup first, or design an approved business probe before enabling production canaries.

### 9.2. Minimum JSON Contract

~~~json
{
  "eventId": "7ec9248b-19e1-4f7f-bdb2-fb94689dfb90",
  "orderId": "deploy-probe-2026-11-28-001",
  "tenantId": "deployment-test",
  "schemaVersion": 1,
  "synthetic": true,
  "occurredAtUtc": "2026-11-28T07:45:00Z",
  "sku": "PROBE-NO-STOCK",
  "quantity": 1
}
~~~

Corresponding Java record:

~~~java
import java.time.Instant;

public record OrderCreatedEvent(
    String eventId,
    String orderId,
    String tenantId,
    int schemaVersion,
    boolean synthetic,
    Instant occurredAtUtc,
    String sku,
    int quantity
) {}
~~~

Apps may use Protobuf/Avro instead of JSON; when they do, the canary must use the **exact serializer and schema registry version**. Never validate schemas just by seeing delivery counts rise.

### 9.3. Spring AMQP Consumer Delegating to a Transactional Service

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryOrderListener {
    private final ObjectMapper mapper;
    private final InventoryEventService service;

    public InventoryOrderListener(
            ObjectMapper mapper,
            InventoryEventService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = "inventory.orders.q")
    public void receive(Message message) throws IOException {
        OrderCreatedEvent event = mapper.readValue(
            message.getBody(), OrderCreatedEvent.class);

        if (event.eventId() == null
                || event.eventId().isBlank()
                || event.schemaVersion() != 1
                || event.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid OrderCreated schema");
        }

        // @Transactional lives on a SEPARATE bean:
        // by the time this call returns, the DB transaction has committed.
        service.applyOnce(event);

        // Container AUTO ACKs only after the listener returns normally.
    }
}
~~~

Business interface:

~~~java
public interface InventoryEventService {
    /**
     * Atomically:
     * - claim eventId via unique constraint;
     * - apply business side effect safely/idempotently;
     * - commit transaction before returning.
     *
     * For tenant deployment-test, write only approved audit/test state.
     */
    boolean applyOnce(OrderCreatedEvent event);
}
~~~

### 9.4. Durable Idempotency Implementation Example with PostgreSQL

This example uses PostgreSQL and Spring JDBC; tables must be migrated via approved DB migration tools **before running**:

~~~sql
CREATE TABLE inventory_received_events (
    event_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE inventory_probe_results (
    event_id VARCHAR(64) PRIMARY KEY
        REFERENCES inventory_received_events(event_id),
    order_id VARCHAR(128) NOT NULL,
    result VARCHAR(32) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

And a **synthetic-tenant-only** service so real inventory updates are not simulated with fake SQL:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SyntheticInventoryEventService
        implements InventoryEventService {
    private final JdbcTemplate jdbc;

    public SyntheticInventoryEventService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional
    public boolean applyOnce(OrderCreatedEvent event) {
        if (!event.synthetic()
                || !"deployment-test".equals(event.tenantId())) {
            // Illustrative canary-only handler.
            // Production apps need real handlers for non-synthetic events.
            throw new IllegalArgumentException(
                "Synthetic handler only");
        }

        int inserted = jdbc.update("""
            INSERT INTO inventory_received_events(
                event_id, order_id, tenant_id)
            VALUES (?, ?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """,
            event.eventId(),
            event.orderId(),
            event.tenantId());

        if (inserted == 0) {
            return false; // Already processed.
        }

        jdbc.update("""
            INSERT INTO inventory_probe_results(
                event_id, order_id, result)
            VALUES (?, ?, 'APPLIED')
            """,
            event.eventId(), event.orderId());

        return true; // Transaction commits at proxy boundary.
    }
}
~~~

**Example boundary:** the class above handles synthetic events only; wiring it directly to a production queue receiving real events would reject real traffic. To exercise real business handlers safely, integrate the synthetic branch **into an approved design** traversing the same parser, validations, concurrency, DB transaction, and idempotency as live traffic. Never leave a production consumer accepting only canaries.

Why put `@Transactional` on a **separate Spring bean**? The Spring proxy opens and commits the transaction when `service.applyOnce` returns, so the outer listener returns only after commit succeeds. Self-invoking `@Transactional` on the same bean or running async work after the listener returns breaks the commit-before-ACK guarantee.

### 9.5. Querying the DB Back to Verify Postconditions

After publishing the canary `eventId` and polling within a bounded timeout, read **durable state**:

~~~sql
SELECT event_id, order_id, result, committed_at
FROM inventory_probe_results
WHERE event_id = :event_id;
~~~

Expectations:

1. **Exactly one** row with the published `event_id` and `result='APPLIED'`.
2. `order_id` matches the original event; `committed_at` is valid.
3. Replaying the same `eventId` intentionally in the lab yields zero duplicate business rows/effects; duplicate deliveries may occur, yet the unique constraint preserves a single outcome.
4. Count checks do **not** spuriously pass because another `eventId` ran concurrently; query by the exact key.

**Never declare success just because the listener logged `"Received"`.** Logs can flush before DB rollback; even metric `listener_invocations_total` does not equal durable business completions.

### 9.6. Spring `RabbitTemplate` Publisher Confirms and Returns

Spring AMQP should enable **correlated publisher confirms** and **mandatory returns** whenever routing matters. Boot config example:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 100
~~~

Verify these keys against your actual Spring Boot version and custom `RabbitTemplate`/`CachingConnectionFactory`/listener factories. `AUTO` in Spring ACKs after the listener returns normally; **it does not equal** AMQP protocol `autoAck=true` on delivery.

Publisher using `CorrelationData` to verify outcome:

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CheckedBusinessPublisher {
    private final RabbitTemplate template;

    public CheckedBusinessPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishOrder(String payloadJson, String eventId)
            throws Exception {
        CorrelationData correlation =
            new CorrelationData(eventId);

        template.convertAndSend(
            "orders.events.x",
            "order.created",
            payloadJson,
            message -> {
                message.getMessageProperties()
                    .setMessageId(eventId);
                message.getMessageProperties()
                    .setContentType("application/json");
                message.getMessageProperties()
                    .setDeliveryMode(
                        org.springframework.amqp.core
                            .MessageDeliveryMode.PERSISTENT);
                return message;
            },
            correlation);

        var confirm = correlation.getFuture()
            .get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Publish not ACKed: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: " + correlation.getReturned());
        }
    }
}
~~~

**Never treat `confirm.isAck()` as business success.** You must still await the DB outcome from section 9.5. Also test async callback/reply ordering and exception handling on your exact Spring AMQP version; this snippet shows bounded waiting for **one canary publish**, not an optimal high-throughput pattern for millions of messages/s.

**Another real-code check:** passing a `String` to `convertAndSend` can produce unexpected content-types/serialization without the right converter. For critical schemas, configure a Jackson JSON converter or send properly serialized bytes and verify the schema end-to-end.

## 10. Verifying Data, Identities, and Consistency

### 10.1. Checkpoints Where Data Must Reconcile

~~~mermaid
sequenceDiagram
    participant O as Orders DB + Outbox
    participant P as Publisher
    participant Q as RabbitMQ
    participant C as Inventory Listener
    participant D as Inventory DB
    O->>O: Commit eventId=evt-101
    O->>P: Outbox relay loads evt-101
    P->>Q: Publish evt-101
    Q-->>P: Publisher confirm ACK
    Q->>C: Deliver evt-101
    C->>D: Idempotent transaction
    D-->>C: Durable commit
    C-->>Q: Consumer ACK
    Note over O,D: Reconcile eventId/payload/business effect
~~~

For deployment canaries, record:

| Field | Role |
| --- | --- |
| `deploymentId` | Rollout/canary run ID (logs/traces, never a per-run Prometheus label) |
| `eventId` | Stable ID across retries/redeliveries for dedup and reconciliation |
| `correlationId` | Links publisher and consumer spans for one test |
| `schemaVersion` | Verifies producer/consumer compatibility |
| `occurredAtUtc` | Start timestamp for defined business latency |
| `payloadSha256` | Verifies wire bytes when no valid transform applies |
| `confirmedAt` | Broker accepted publish; **not** business commit yet |
| `receivedAt` | Consumer began processing; measures age |
| `committedAt` | DB transaction succeeded; E2E milestone |
| `ackAttemptedAt` | Consumer sent ACK; broker sends no ACK-confirm back |
| `terminalOutcome` | `COMPLETED`, `REJECTED`, `PARKED`, `PENDING`… |

### 10.2. Never Alter `eventId` or Timestamp on Retry

When a producer misses a confirm, state is **`UNKNOWN`**: the broker may have stored the message while the ACK was lost. Retrying that business event must:

- Keep the **original `eventId`**, `occurredAt`, and business payload unchanged.
- Rely on the consumer's **idempotency key** and durable uniqueness/transaction.
- Never overwrite `occurredAt=now` during DLX, Shovel, or app republish retries to artificially shorten E2E latency.
- Reconcile that one `eventId` may show multiple physical deliveries yet **one business effect**.

There is no single atomic transaction spanning **source outbox DB → RabbitMQ → destination DB** simply from enabling publisher confirms and consumer ACKs. Those remain three distinct transactional boundaries.

### 10.3. Hashing After Schema Transforms

If consumers perform valid transforms—reordering JSON keys, decompressing, or upgrading Protobuf versions—**raw body SHA-256** need not stay identical. Split verification into two checks:

1. **Transport canary:** identical `byte[]` before publish and after delivery; SHA-256 must match.
2. **Business synthetic:** parse the schema and compare **business fields** (`orderId`, SKU, quantity, `eventId`, DB outcome), allowing contract-approved transforms.

Never cry "data corruption" over normalized JSON key ordering, yet never skip wire-byte verification on raw transport canaries lacking transforms.

## 11. Verifying Routing, Topology, and Version Compatibility

### 11.1. Routing Matrix by Event Type

With topic exchange `orders.events.x`, bindings might look like:

| Event / Routing Key | Expected Destination Queue | Expected Behavior |
| --- | --- | --- |
| `order.created` | `inventory.orders.q` | Inventory receives |
| `order.created` | `audit.orders.q` | Audit receives a **separate copy** |
| `order.cancelled` | `inventory.cancellations.q` | Inventory cancellation flow |
| `invoice.created` | No binding to inventory | Never reaches Inventory |
| `order.malformed` | Contract-defined error/rejected path | Creates zero business effects |

Tests publishing/consuming via the default exchange `""` with routing key = queue name **bypass application exchanges/bindings**, failing to validate real deployment routing.

**Practice:** run a "routing matrix" canary with `mandatory=true` for keys that **must route**, binding isolated canary queues to the exchange under test keys and verifying each ID lands where expected. For keys intentionally **unrouted**, check `basic.return`/alternate exchange per contract—never treat a publisher confirm ACK as proof of delivery.

### 11.2. Bindings Can Shift Right After Inspection

Running `list_bindings` before deploy gives only a snapshot. After Helm/IaC/migrations apply:

1. Re-read metadata from the target broker.
2. Wait for rollout stabilization, queue leader election, and consumer attachment.
3. Publish the canary via real routing keys.
4. Verify destination queues/consumers receive the ID.
5. Watch for binding/policy drift during the post-deploy observation window.

If a rollout attempts declaring a different exchange type on an existing name, RabbitMQ returns `PRECONDITION_FAILED` and closes the channel. **Never delete production exchanges/queues "to redeclare cleanly"**: you lose bindings and backlogs. Plan compatible topology migrations, dual-publish/dual-consume, or approved cutovers.

### 11.3. Producer and Consumer Schemas

| Change | Risk | Post-Deploy Verification |
| --- | --- | --- |
| Add optional JSON field | Old consumer may accept, depending on converter settings | Both old/new consumers deserialize same sample |
| Rename required field | Old consumer fails or silently defaults | Contract test and DLQ monitor |
| Change `contentType` | Converter picks wrong format | Assert header and real parser |
| Bump `schemaVersion` | Consumer rejects unknown version | Bidirectional compatibility per rollout order |
| Change routing key | Messages become unroutable | Mandatory returns, binding matrix |
| Change queue type classic → quorum | Cannot mutate in-place | Provision new queue, migrate data cleanly |
| Change DLX/retry policy | Failed events dropped or loop | Negative E2E retry test |
| Change Avro/Protobuf schema | Wire bytes/schema registry version shifts | Producer/consumer compatibility tests |

**Dual-sided rollouts need strategy:** deploy consumers supporting the new schema before producers start emitting it; if rolling back, the older version must still handle events sitting in the backlog. Test **old-version backlog messages** alongside new-version events.

## 12. Verifying Retries, DLX, and Poison-Message Behavior

A deployment can ace the happy path yet **lose messages on errors** if DLX/retry is misconfigured.

~~~mermaid
flowchart LR
    P["Producer"] --> X{"orders.events.x"}
    X --> Q[("inventory.orders.q")]
    Q -->|"ACK after commit"| DB["Inventory DB"]
    Q -->|"reject/nack requeue=false"| DLX{"inventory.retry.x"}
    DLX --> RQ[("inventory.retry.q<br/>TTL/backoff")]
    RQ -->|"expire / route back"| Q
    Q -->|"permanent/exhausted"| PX{"inventory.parking.x"}
    PX --> PQ[("inventory.parking.q")]
~~~

### 12.1. Test All Three Failure Classes in Sequence

| Failure Class | How to Simulate in Staging/Lab | Expected Outcome |
| --- | --- | --- |
| **Transient:** DB briefly down | Inject controlled timeout | Bounded retry without infinite requeue; eventually commits |
| **Permanent:** invalid schema/validation | Payload missing required field | Rejected without requeue; lands in configured parking/DLQ |
| **Duplicate** from lost ACK | Republish same `eventId` | Zero duplicate business effects; duplicate delivery ACKed |

Verify:

- Queue has valid DLX binding and destination queue exists.
- Retries enforce `TTL/backoff` and **max attempts** or delivery limits.
- DLX/quorum at-least-once dead-lettering (if used) and target queue capacity verified.
- `x-death` (where dead-lettering occurs) tracks queue/reasons; never confuse it with internal Spring Retry attempts.
- Parking queue has retention, monitoring, and a replay runbook—never quietly purged.
- Every `eventId` has a recorded terminal outcome rather than treating vanishing from the main queue as success.

**Trigger intentional errors only on test vhosts/queues or designed synthetic events.** Never shut down production databases, reset nodes, or inject poison payloads into live business flows just "to be thorough."

### 12.2. ACK and NACK Mean Very Different Things

| Consumer Action | Effect | Pitfall |
| --- | --- | --- |
| `basicAck(tag,false)` after commit | Marks delivery done on queue | ACKing before DB commit risks losing business events |
| `basicNack(tag,false,true)` | Requeues/redelivers | Permanent errors create hot loops |
| `basicNack(tag,false,false)` | Rejects without requeue | Without DLX, messages can be dropped |
| Connection lost while unacked | Broker redelivers | May duplicate if DB committed before ACK dropped |
| `autoAck=true` | Broker marks delivered immediately upon dispatch | Skips verifying business processing |

In Spring `AcknowledgeMode.AUTO`, the container ACKs when the listener returns cleanly and rejects/nacks per error handler/requeue policy on exception. It is **not** AMQP protocol auto-ack. In post-deploy tests, inspect actual beans/configs and exception paths rather than guessing from one property name.

### 12.3. Quorum Queue Delivery Limits and Poison Messages

Quorum queues enforce `delivery-limit`; messages redelivered beyond the limit are dead-lettered or dropped depending on topology/policy. In staging, inject a poison event with a unique `eventId` and verify:

1. Reject/requeue attempts match the limit.
2. It lands in the **real parking queue** rather than vanishing everywhere.
3. No infinite DLX → source queue loop occurs.
4. The main queue keeps processing valid events normally.
5. DLQ/parking alerts fire per operational thresholds.

**Never alter production `delivery-limit`/overflow policies merely to make a test pass.** Those policies govern real data and require change control.

## 13. Verifying Cluster, Quorum, and Recoverability

### 13.1. Readiness Is Not Redundancy

A `quorum` queue keeps publishing/consuming whenever majority holds, yet **may already have lost planned redundancy**. If designed for three members A/B/C and one drops offline, the canary passes on A/B while zero fault tolerance remains.

~~~text
Expected: 3 quorum members across 3 RabbitMQ nodes
Actual:   leader A, follower B, follower C
GO:       all members healthy, majority available, no alarms

Degraded: leader A, follower B, C offline
Decision: transport canary may PASS while HA gate FAILS
~~~

Inspect:

~~~bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /orders inventory.orders.q
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers
~~~

**Do not use these checks on a Stream as if it were a quorum work queue**: Streams have distinct leader/replica/retention and offset semantics. For native Streams, check `rabbitmq-streams stream_status` alongside consumer-group/offset lag; retained records persist after reads, so work-queue `messages_ready` does not represent Stream backlog.

### 13.2. Quorum Failover Is a Dedicated Resilience Test

To prove a rollout survives losing one member:

1. Stand up a **real three-node staging cluster** with a healthy three-member quorum queue.
2. Send a batch of events with `eventId` and publisher confirms.
3. Stop one node/leader **in staging** via approved fault injection.
4. Observe leader election, publisher reconnects, consumer redeliveries, and DB idempotency.
5. Restore the node; verify member catch-up and backlog drain.
6. Reconcile **all confirmed event IDs**, not just a single passing canary after recovery.

This is not a probe to run inside Kubernetes liveness checks; make it a periodic **resilience/integration test** or pre-release gate for high-risk changes. Never kill production nodes routinely on every deploy gate.

### 13.3. Cross-Cluster DLX and Bridges

With Shovel/Federation/cross-cluster bridges, a canary on Broker A does not prove Broker B received events. Track:

- **Source broker:** producer confirms, ready/unacked counts on dedicated source queue.
- **Shovel/Federation/bridge:** worker state, reconnects, retries.
- **Destination broker:** target queue/consumer receives `eventId`.
- **Destination DB:** business commit and idempotency.

Shovel `on-confirm` can duplicate deliveries if the destination confirms yet the source ACK fails. Across multiple brokers, propagate `eventId`/`occurredAt` end-to-end and **reconcile at the destination**, never calling source ACK end-to-end success.

## 14. Observability: Prove with Metrics, Not Just One `PASS` Line

### 14.1. Broker Metrics

Enable the exporter in an authorized admin context:

~~~bash
rabbitmq-plugins enable rabbitmq_prometheus
~~~

The RabbitMQ Prometheus plugin usually listens on port `15692`. With many queues, scrape aggregated `/metrics` or filtered `/metrics/detailed` by family/vhost/queue to cap overhead; never blindly scrape `/metrics/per-object` on clusters with hundreds of thousands of objects.

Example:

~~~text
GET /metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2Forders&queue=^inventory%5C.orders%5C.q$
~~~

Here `vhost` represents the real vhost (`/orders`) URI-encoded properly for the endpoint, and `queue` uses a URL-encoded backslash regex. In pipelines, use a URL builder/HTTP client instead of hand-concatenating strings with reserved characters.

Selected detailed RabbitMQ metrics:

| Metric | Meaning | Watch During Deployment |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages awaiting delivery | Sudden backlog growth post-rollout |
| `rabbitmq_detailed_queue_messages_unacked` | Delivered yet unacked messages | Stuck listeners/DB/transactions |
| `rabbitmq_detailed_queue_messages_acked_total` | Total consumer-acked deliveries | Queue-level processing throughput |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Redelivered message count | Consumer crashes/retries/lost ACKs |
| RabbitMQ disk free / alarm metrics | Node/resource pressure | Blocked publishers |
| RabbitMQ connections/channels/consumers | Client reconnect churn | Abnormal flaps during rollout |

**Exact metric names/labels depend on exporter version and scraped families**; inspect live `/metrics/detailed` before writing dashboards/alerts. Broker queue statistics still do not prove DB commits.

### 14.2. Post-Commit Application Metrics

A deployment dashboard should track:

| Signal | Measurement Point |
| --- | --- |
| `orders.outbox.pending`, oldest outbox age | Producer/Orders DB |
| `orders.publisher.confirmed`, `publisher.returned` | `RabbitTemplate`/Java Client producer |
| `inventory.processing.success` | After durable DB commit, deduped by `eventId` |
| `inventory.processing.duplicate` | Idempotency service |
| `inventory.processing.failure` | Consumer error handler |
| `inventory.business.e2e` Timer/histogram | `committedAt - occurredAt` of original event |
| DLQ/parking depth | RabbitMQ |
| Synthetic probe pass/fail | Deployment verifier and audit log |
| Last successful canary timestamp | Separate status gauge, never labeled per `eventId` |

**Never put individual `eventId`, `orderId`, or `deploymentId` values into Prometheus labels.** One time series per event triggers cardinality explosion. Keep IDs in structured logs/traces/DB audit tables; use only low-cardinality labels like `service`, `event_type`, `outcome`, and `environment`.

### 14.3. Sample PromQL: ACKs and Backlog

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="inventory.orders.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="inventory.orders.q"
}
~~~

5-minute ACK rate:

~~~promql
sum(
  rate(
    rabbitmq_detailed_queue_messages_acked_total{
      vhost="/orders", queue="inventory.orders.q"
    }[5m]
  )
)
~~~

5-minute redelivery rate:

~~~promql
sum(
  rate(
    rabbitmq_detailed_queue_messages_redelivered_total{
      vhost="/orders", queue="inventory.orders.q"
    }[5m]
  )
)
~~~

For low-traffic canaries, 5-minute rates are too coarse to verify individual events: use **exact-match `eventId` checks in durable audit records** for pass/fail while Prometheus tracks system trends and blast radius.

### 14.4. E2E Latency and Deadlines

Business SLO definition:

\[
L_{\mathrm{business}} = t_{\mathrm{destination\;DB\;commit}}
                       - t_{\mathrm{source\;event\;commit}}
\]

In a single-process Java canary, `roundtripMs` measures publish → consume → ACK attempt on the local monotonic clock; it **excludes** source DB outbox delay, transforms, and downstream DB commits. Never substitute it for true business E2E latency.

Across multiple hosts, use NTP/chrony-synchronized UTC timestamps; within one process, prefer `System.nanoTime()`. Never subtract monotonic nanosecond clocks across two machines.

**SLOs must account for unfinished messages:** a histogram of completed samples looks falsely healthy when consumers die completely (zero new samples). Add **oldest outstanding event age** or reconciliation of outbox IDs missing completion past deadline.

## 15. Automating Deployment Gates in CI/CD

A clean verification flow separates **infrastructure provisioning**, **app rollout**, **transport canary**, **business synthetic**, and **metrics verification**.

~~~mermaid
flowchart TD
    A["Preflight manifest + backup/rollback plan"] --> B["Controlled topology/policy apply"]
    B --> C["Staged broker/app rollout"]
    C --> D{"L1 broker readiness<br/>L2 topology/ACL"}
    D -->|FAIL| STOP["NO-GO: preserve logs, investigate, rollback/roll-forward"]
    D -->|PASS| E{"L3 canary publish/receive<br/>confirm + checksum"}
    E -->|FAIL| STOP
    E -->|PASS| F{"L4 business synthetic<br/>DB commit + dedup"}
    F -->|FAIL| STOP
    F -->|PASS| G{"Metrics/SLO/alarms<br/>stable over observation window"}
    G -->|FAIL| STOP
    G -->|PASS| GO["GO: open traffic / continue canary rollout"]
~~~

### 15.1. Splitting Responsibilities

| Stage | Owner | Evidence |
| --- | --- | --- |
| Provision topology | IaC/DBA/messaging platform | Apply result, definitions diff, queue types |
| Broker readiness | Platform/SRE | Node/cluster health, alarms, quorum member health |
| Canary transport | Deployment pipeline | `eventId`/hash/pass, bounded latency, queue name/vhost |
| Business synthetic | Service owner | Durable DB result and ID reconciliation |
| Monitoring gate | SRE + service owner | P95/P99, DLQ, resource headroom, error rates |
| Promotion/rollback | Release manager | GO/NO-GO decision, timestamps, owner |

### 15.2. Pipeline Pseudocode

~~~yaml
stages:
  - stage: provision
    actions:
      - verify_runtime_parameters_and_topology
      - apply_reviewed_declarative_changes
      - verify_queue_types_and_bindings
  - stage: deploy
    actions:
      - rollout_service_in_small_batch
      - wait_for_application_readiness_with_timeout
      - rabbitmq_health_and_resource_checks
  - stage: verify_transport
    actions:
      - run_one_shot_deployment_canary_with_protected_amqp_uri
      - require_confirm_ack_and_no_mandatory_return
      - compare_message_id_correlation_id_sha256
  - stage: verify_business
    actions:
      - publish_synthetic_order_with_unique_event_id
      - poll_durable_inventory_result_until_deadline
      - verify_one_business_effect_and_schema
  - stage: monitor
    actions:
      - observe_errors_queue_lag_dlq_alarms_and_slo
  - stage: decide
    policy:
      on_all_pass: promote_next_batch
      on_failure_or_unknown: halt_and_investigate
~~~

This is an **illustrative workflow**, not copy-pasteable GitHub Actions/GitLab YAML. Map every step to real jobs/commands with appropriate permissions, timeouts, log redaction, and owners.

### 15.3. Kubernetes: Never Wire an E2E Canary as a 10-Second `livenessProbe`

**Never publish/consume inside `livenessProbe`**:

- Floods canary messages during Pod scaling or concurrent probes.
- Triggers restart loops whenever downstream DB blips while RabbitMQ is healthy.
- Mutates state at high frequency, polluting business metrics/SLOs.
- Without strict ownership/cleanup, probes contend with consumers and leak queues.

Better architecture:

- **Liveness/readiness:** lightweight RabbitMQ/app readiness checks governing Pod traffic with sensible timeouts/`failureThreshold` to prevent flapping.
- **Post-deploy one-shot Job:** runs L3 + L4 canaries **once per release**, with bounded retries, deadlines, and archived results.
- **Continuous synthetic monitoring:** a dedicated scheduled job with strict quotas/TTL separate from kubelet liveness, with clear owners and real alerts.

Example rollout commands (names/namespaces are placeholders):

~~~bash
# In CI with valid kubeconfig/RBAC, substitute real names:
kubectl rollout status deployment/inventory -n messaging \
  --timeout=180s

# Then run the one-shot deployment canary inside the target network namespace;
# never treat rollout status SUCCESS as proof RabbitMQ round trips work.
~~~

**Never run pipelines as `administrator`** just to check readiness; separate accounts for data-plane probing, API monitoring, and topology provisioning.

### 15.4. Concurrent Release Deployments

If two pipeline runs consume the same canary queue simultaneously, one run steals the other's message and reports checksum mismatches or lost messages. Mitigations:

1. **Serialize** deployments per environment using a release lock so each run gets exclusive queue ownership.
2. Provision a **per-release queue** and binding under `deploy.probe.<release>` with scoped permissions.
3. Include correlation/event IDs in metadata and audit logs to detect cross-run interference.
4. Never use auto-named ephemeral queues assuming they preserve durable backlogs if a service goes offline.
5. Enforce explicit cleanup rules—never delete queues containing unacked messages or held for operator investigation.

**An un-isolated canary causes false failures** that trigger unnecessary rollbacks. Test isolation is part of reliability engineering.

## 16. Rollback, Roll-Forward, and Handling `UNKNOWN` Outcomes

### 16.1. Not Every Failure Calls for an Immediate Rollback

| Condition | Suggested Decision | Reason |
| --- | --- | --- |
| L1 readiness fails, new Pod taking zero traffic | Halt rollout; restore config/node count | Broker cannot safely serve traffic |
| L2 wrong binding/routing after topology migration | Pause new producers; fix topology cleanly | App rollback alone may not restore old bindings |
| L3 mandatory return | NO-GO; fix binding/vhost/exchange | Confirm ACK does not prove queue delivery |
| L3 timeout, publish outcome unclear | Mark `UNKNOWN`; reconcile `eventId` | Blind retry risks duplicates |
| L4 DB commit/schema mismatch | Halt new app rollout; verify backward compatibility | Already-emitted events will not vanish |
| Quorum degraded while transport canary passes | Block promotion at HA gate | Redundancy dropped; risk of losing majority |
| DLQ grows post-deploy | Pause traffic ramp; inspect payload/schema | Shrinking main queue does not mean data succeeded |
| Slight E2E P95 bump still within budget | Watch over observation window | Single fast canary does not replace trend metrics |
| Critical alarm, publishers blocked | NO-GO; restore resource headroom | Broker protecting disk/memory from exhaustion |

**Never treat "rollback" as deleting queues or purging backlogs.** Publisher-confirmed messages may sit in old queues, retry/DLQ queues, or already be partially consumed; reinstalling an older app binary **does not undo queued state**.

### 16.2. Safe Steps When Halting a Rollout

1. **Freeze promotion:** stop rolling the new version to more Pods/nodes.
2. **Preserve evidence:** deployment ID, event IDs, producer confirms/returns, logs/traces, schema versions, queue/DLQ depths, node alarms.
3. **Determine accepted messages:** outbox state, broker confirms, destination business outcomes.
4. **Choose data remediation:** fix topology then replay; route to backward-compatible consumer; park safely; or roll back app binary where data/schemas permit.
5. **Never ACK/drop "to clean up":** if consumers never committed, keep messages on valid redelivery/parking paths.
6. **Reconcile and re-run the canary** after fixing; never skip gates because earlier runs passed.
7. **Track partial success:** if new consumers already committed some events, never re-run side effects for those same `eventId`s.

### 16.3. Blue/Green and Rolling Deploys Do Not Fan Out Automatically

If old and new consumer versions **subscribe to the same queue**, they act as **competing consumers**. Neither receives every event; sharing one queue is not shadow traffic.

To test a new consumer safely alongside the old one:

- Create a dedicated **shadow queue** bound to the same exchange (only for permitted data), writing to a shadow DB/sink with zero real side effects.
- Or replay PII-scrubbed event IDs in staging.
- Or follow an approved dual-read/dual-write migration strategy.
- **Never** attach two consumers to one queue and compare counts expecting both saw everything.

When promoting green, verify ordering/idempotency and drain/migrate outstanding messages. Never break queue types or schemas in place merely because the deployment manifest applied cleanly.

## 17. Canary Security and Operations

### 17.1. Least-Privilege Accounts

| Identity | Required Permissions | Unnecessary Permissions |
| --- | --- | --- |
| `topology_provisioner` | Scoped configure/write/read on `deploy.canary.*` per migration | Cluster-wide runtime administrator |
| `deployment_probe` | Write `deploy.canary.x`, read `deploy.canary.q` | Purging/deleting business queues |
| `orders_publisher` | Write `orders.events.x` | Reading all queues |
| `inventory_consumer` | Read `inventory.orders.q` | Configuring all exchanges |
| `metrics_reader` | Monitoring API/Prometheus per RBAC | AMQP publish/consume of business data |
| `business_probe` | Access synthetic tenant and read test audit | Bypassing production validation |

Scope ACLs by **vhost and resource regex**. In RabbitMQ, permission order is `configure write read`. Illustrative example **only after creating user/vhost**:

~~~bash
# On lab broker targeting vhost /deployment-lab:
rabbitmqctl set_permissions -p /deployment-lab \
  deployment_probe '^$' '^deploy\.canary\.x$' '^deploy\.canary\.q$'
~~~

Permission to publish to the default exchange `amq.default` differs from `deploy.canary.x`; never grant vhost-wide write when one canary exchange suffices. Passive declarations may check resource existence under protocol/ACL rules, so test under the **exact probe identity**, not just admin.

### 17.2. Secrets and TLS

- Use `amqps://` with CA/hostname verification across untrusted networks; never treat `--insecure` or disabling peer verification as a production fix.
- Store URIs/passwords in a secret manager; never echo them to stdout, visible CI variables, tickets, dashboards, or metric labels.
- Percent-encode vhost paths in explicit AMQP URIs (`/%2F` for vhost `/`).
- Use stable client-provided connection names like `deployment-canary` for tracing, **never** putting sensitive data into connection names.
- Even SHA-256/eventId audit logs need bounded retention and access control; never log full PII payloads.
- Canary NetworkPolicies/firewalls must mirror the real apps under test. A canary running directly on a broker host can pass while application Pods remain firewalled off.

### 17.3. Quotas, Cleanup, and Concurrency

- Keep canary volume **tiny and bounded** (e.g., one message per verification run), never using it as a load test.
- Never purge production queues or delete app-owned bindings when a test fails.
- Never set overly short TTLs that expire canary messages under normal load before deadlines, causing mysterious false negatives.
- Never leave infinite TTLs without cleanup; failed canary messages will accumulate on disk.
- On failure, keep evidence for investigation, then clean up only pipeline-owned `deploy.canary.*` resources.
- Isolate canary queues/prefixes per environment or serialize releases to avoid cross-pipeline consumer contention.

## 18. Post-Deployment Integration Test Matrix

| ID | Scenario | PASS Condition |
| --- | --- | --- |
| D01 | Broker starts on target release | `ping/status/check_running` pass on target nodes |
| D02 | Zero resource alarms | `check_local_alarms` and cluster metrics show no blocking alarms |
| D03 | AMQP/AMQPS readiness | Health API clean; canary connects from real client network context |
| D04 | Wrong vhost | Passive declare/consumer FAILS clearly; zero false green |
| D05 | Missing exchange | Passive exchange declare FAILS without silently creating it |
| D06 | Missing binding | Mandatory return caught even when publish confirm ACKs |
| D07 | Producer lacks write | `ACCESS_REFUSED`, gate NO-GO |
| D08 | Consumer lacks read | Consume rejected, gate NO-GO |
| D09 | Happy-path canary | `eventId`/`correlationId`/SHA-256 match; client ACKs after validation |
| D10 | Stale message in canary queue | Preflight FAILS instead of consuming stale message |
| D11 | Two concurrent canaries | Release lock/queue isolation prevents cross-run interference |
| D12 | Incompatible schema version | Deserialization/validation FAILS with clear error |
| D13 | Business synthetic commit | DB holds one durable result for `eventId` |
| D14 | Duplicate business event | Redelivery/replay triggers zero duplicate business effects |
| D15 | Transient DB rollback | No ACK before commit; bounded retry/backoff works |
| D16 | Poison event | Routed to DLX/parking without infinite loop |
| D17 | Degraded quorum replica | HA gate flags degradation even if transport canary passes |
| D18 | Publisher confirm timeout | Outcome marked `UNKNOWN`, not assumed failed |
| D19 | Disk alarm in staging | Publisher blocking observed; health check PASS not mistaken for business PASS |
| D20 | Schema migration across rolling deploy | Consumer supports both old backlog and new producer events |
| D21 | Shovel/Federation to second broker | Destination broker + DB outcome verified independently |
| D22 | E2E duration exceeds deadline | Gate NO-GO per SLO with trace/`eventId` for debugging |
| D23 | Broker node loss in staging | Quorum/failover/reconnect within RTO with data integrity intact |
| D24 | After rollback/roll-forward | Full L1–L4 re-run rather than trusting stale results |

**Do not execute fault injection D17/D19/D23 on every production deploy.** Split into two tiers:

1. **Mandatory every rollout:** health, topology, ACLs, happy-path canary, business synthetic, metrics gates, audit (D01–D14 and matching checks).
2. **Scheduled in staging/pre-release:** missing bindings/permissions, DB failures/retries, DLX, node failover, disk alarms, and backward-compatibility tests.

Record every check explicitly as **`PASS`/`FAIL`/`UNKNOWN`** rather than collapsing into one opaque boolean hiding unexecuted checks.

## 19. Investigation Runbook When Post-Deploy Verification Fails

~~~mermaid
flowchart TD
    S["Deployment canary FAILS"] --> H{"Broker readiness/alarms OK?"}
    H -->|No| INFRA["Node/version/cluster/disk/memory"]
    H -->|Yes| T{"Vhost/exchange/queue/binding right?"}
    T -->|No| META["Provisioner/policy/queue-type mismatch"]
    T -->|Yes| P{"Publisher confirm ACK<br/>and zero returns?"}
    P -->|No| PUB["Write ACL, routing, connection,<br/>publisher blocked/timeout"]
    P -->|Yes| C{"Consumer receives right ID/checksum?"}
    C -->|No| CON["Read ACL, competing consumer,<br/>binding, schema, connection"]
    C -->|Yes| DB{"Business DB commit right?"}
    DB -->|No| APP["DB rollback, serialization,<br/>retry, idempotency, DLQ"]
    DB -->|Yes| OBS["Metrics, HA, SLO, GO/NO-GO"]
~~~

### Practical Diagnostic Sequence

1. **Read the first pipeline failure** (network, 403/`ACCESS_REFUSED`, return, confirm timeout, consumer timeout, checksum mismatch, missing DB row).
2. Compare TLS URI/vhost and DNS target against manifests; pointing at an old cluster hostname is a critical deploy error.
3. Check `rabbitmq-diagnostics` health and alarms; never blame bindings when publishers are disk-blocked.
4. Read live exchanges, bindings, routing keys, queue types, DLX, and users/permissions from the broker.
5. Trace `eventId` across publisher audit logs, RabbitMQ delivery metrics/logs, consumer logs, and DB audit tables.
6. Classify state: **`NOT_PUBLISHED`**, **`CONFIRMED`**, **`ROUTED`**, **`DELIVERED`**, **`COMMITTED`**, **`PARKED`**, **`UNKNOWN`**.
7. If confirmed yet undelivered, check mandatory returns, competing consumers, DLX/TTL, and unavailable/overflowing queues.
8. If delivered yet uncommitted, check schema/transactions/retries; never ACK/purge just to empty queues.
9. Preserve traces/logs and observed broker state before fixing; apply fixes under change control.
10. **Re-run L1–L4 verification** and record the new GO/NO-GO decision afterward.

### Symptom → Likely Cause Table

| Symptom | Primary Suspect | Check |
| --- | --- | --- |
| Health green yet canary fails to connect | NetworkPolicy, TLS, user/vhost, load balancer | URI from real Pod/host, certificate validation |
| `NOT_FOUND` on passive declare | Missing exchange/queue or wrong vhost | Were definitions applied? |
| `PRECONDITION_FAILED` on service startup | Different exchange type/queue type/arguments | Compare manifest; never delete production queue |
| `ACCESS_REFUSED` on publish | Wrong user or missing write ACL on exchange | Vhost/resource permissions |
| Confirm ACK received yet consumer gets nothing | Mandatory return/unroutable, bad binding, or stolen by another consumer | Return callback, bindings, competing consumers |
| Canary body/hash mismatch | Serializer, stale event/run, body transform | IDs, hashes, exclusive queue ownership |
| Consumer processes yet DB lacks row | DB rollback, uncommitted async work | Transaction boundary and durable query |
| DB has two business effects | Missing idempotency/unique constraint | Replay same `eventId` and inspect transaction logs |
| Main queue shrinks while DLQ grows | Poison event or breaking schema | DLX reason, parking queue, `x-death` |
| Queue `unacked` keeps climbing | Hung listener, DB latency, oversized prefetch | Consumer processing P95, thread pool |
| Quorum canary PASSES yet node lacks replica | Majority alive, redundancy degraded | `quorum_status`, node placement |
| All pipeline checks time out | Timeout too tight or blocked dependency | Separate waiting vs. failed; clear SLO gates |

## 20. Hands-On Labs and Self-Check Questions

### Lab A — L3 Transport Canary

1. Create vhost `/deployment-lab` in lab RabbitMQ with a least-privilege provisioner user.
2. Run `CanaryTopologyProvisioner` to create `deploy.canary.x`, `deploy.canary.q`, and binding `deploy.canary`.
3. Create `deployment_probe` with only exchange write and queue read; store URI in secret storage.
4. Run `DeploymentCanary`; record `eventId`, SHA-256, `roundtripMs`, and exit code.
5. Verify the canary queue is empty after channel close and broker settle; never use `purge` to fake results.
6. Delete the binding **in the lab only** and rerun; confirm the mandatory return causes FAIL despite publish confirm ACK.

**Pass:** distinguish broker confirms from destination consumption, ACK only after byte verification, and explain the lack of consumer ACK-confirms.

### Lab B — L4 Business Synthetic and Idempotency

1. Set up synthetic `OrderCreatedEvent` schema and permitted test tenant ensuring zero real side effects.
2. Run the consumer with the transaction/idempotency service and durable `inventory_probe_results` table.
3. Publish a new `eventId` through `orders.events.x` / `order.created` with valid JSON schema.
4. Poll with a **bounded timeout** for the `APPLIED` DB row—never guess with `Thread.sleep(3000)`.
5. Republish the **same `eventId`** in the lab; prove zero second DB row/effect occurs.
6. Inject a controlled DB rollback; verify the consumer does not ACK before commit and the event enters retry/parking.

**Pass:** verify destination commit rather than listener invocation alone, and single business effect on duplicates.

### Lab C — Quorum Deployment Gate

1. Stand up a real three-node staging cluster and three-member quorum queue.
2. Check `cluster_status`, `quorum_status`, and node/resource alarms.
3. Publish/consume an `eventId`, reconciling publisher confirms and DB commit.
4. Stop one node **in staging only** and observe degraded state vs. canary; note transport can PASS while the HA gate fails.
5. Restore the node, confirm replica catch-up, and rerun L1–L4.

**Pass:** never mistake "still serving" for "meeting designed redundancy."

### Lab D — Rollout / Schema Compatibility

1. Prepare two producer/consumer versions sharing an event contract with an intentional schema evolution.
2. Leave old-version events in the queue, deploy the new consumer, and verify it parses old events.
3. Deploy the new producer, publish synthetic v2 events, and verify the new consumer handles them.
4. Simulate rolling back the consumer if backward compatibility is supported; observe failure when v2 is unreadable.
5. Log GO/NO-GO decision, unresolved event IDs, and remediation.

**Pass:** explain why rolling back an app binary does not roll back already-published events/schemas.

### Self-Check Questions

1. Why doesn't `rabbitmq-diagnostics ping` passing prove application message delivery works?
2. Can a publisher confirm ACK fire when an exchange has zero bindings? Which flag and callback catch that?
3. Is observing `messages_ready=0` enough to conclude business messages committed?
4. Why does the canary use its own dedicated queue instead of `basicGet` on a production queue?
5. What failures does a body SHA-256 check catch, and why isn't it a tamper-proof security signature?
6. In the Java example, why do publisher and consumer use **two separate channels**?
7. When a consumer commits to the DB yet its ACK is lost, what can happen next?
8. What reconciliation proof is stronger than seeing `"Received"` in application logs?
9. How does Spring `AcknowledgeMode.AUTO` differ from AMQP `autoAck=true`?
10. When deploying a producer with a schema change, should the compatible consumer or new producer roll out first?
11. If a quorum queue keeps majority yet one replica is down, should the HA gate auto-pass?
12. Why shouldn't Kubernetes `livenessProbe` publish a test message every few seconds?
13. What failure occurs if two deployment jobs consume the same canary queue simultaneously?
14. When a publisher confirm times out, why can't you assume the message definitely missed the broker?
15. If rolling back an app while v2 events remain in the backlog, what compatibility must be verified?
16. If the DLQ grows post-deploy while the main queue shrinks, is that a success or NO-GO?

**Lesson completion criteria:** you can build an isolated transport canary verifying payload/hash and ACK, run a business synthetic through real transaction/idempotency code, evaluate broker/HA/SLO gates, classify `UNKNOWN` outcomes, and record auditable rollout decisions.

## 21. Official References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): health check levels, node/cluster metrics, ready/unacked queues, and application monitoring.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/health/checks/ready-to-serve-clients`, admin endpoints, and deprecated APIs.
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `ping`, `status`, `check_running`, `check_local_alarms`, `check_virtual_hosts`.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): list commands for queues/exchanges/bindings/permissions and `await_startup`.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing, `mandatory`, unroutable messages, confirms, and unknown publish outcomes.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual consumer ACK, publisher confirms, redelivery, and guarantee boundaries.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `ConnectionFactory`, `Channel`, passive declarations, return listeners, consumer ACKs, recovery, and concurrency.
- [RabbitMQ — AMQP 0-9-1 URI Specification](https://www.rabbitmq.com/docs/uri-spec): TLS URIs, credential percent-encoding, and vhosts.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): users, vhosts, permissions, and least privilege.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): peer/hostname verification, CAs, and AMQPS.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, declaration equivalence, and consumer behavior.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): membership, majority, dead-lettering, leader/follower, and availability.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retry/DLQ routing and dead-letter metadata.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, expiry semantics, and operational consequences.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, queue delivery metrics, and scrape costs.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, reconnects, at-least-once, duplicates, and idempotency.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, and returned messages.
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): acknowledgement modes, prefetch, error handling, and transaction boundaries.

> **Takeaway:** Post-deployment verification must walk the full path **broker ready → accurate topology → publish confirm + mandatory no-return → delivery/verify → consumer ACK → business DB commit and `eventId` reconciliation**. Never equate health checks, publisher ACKs, or empty queues with business success. Dedicated canaries protect live data; business synthetics verify new application code; every `FAIL`/`UNKNOWN` must preserve evidence before rolling back or replaying.
