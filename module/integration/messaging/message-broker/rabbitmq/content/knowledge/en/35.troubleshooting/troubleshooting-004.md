# NOT_FOUND, Wrong Exchange Name, and Closed Channel in RabbitMQ

## Lesson Objectives

A Java or Spring AMQP publisher calls `basicPublish("orders.eventz", "orders.created", ...)` and sees no exception immediately. Moments later, the application logs `404 NOT_FOUND - no exchange 'orders.eventz' in vhost 'orders-prod'`, and subsequent publishes on that same channel fail stating the channel is closed. This scenario is easily misdiagnosed as a network failure, lost queue, consumer bug, or RabbitMQ failing to reconnect.

In reality, under **AMQP 0-9-1**, RabbitMQ requires publishers to send messages to **an exchange that actually exists in the connection's vhost**. Publishing to a non-existent exchange is a protocol error: the broker returns `channel.close` with reply code **`404 NOT_FOUND`**, and **that channel can no longer be used**. The parent TCP/AMQP connection may stay alive and open new channels once the root cause is fixed. Because the server notifies the error asynchronously, the initial publish call often returns before the app receives the channel-close notification.

This lesson belongs to the **Troubleshooting** chapter of the RabbitMQ module. Scope covers asynchronous messaging systems using exchanges, queues, bindings, routing keys, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLX, quorum queues, and clusters.

After this lesson, you can:

1. Read `404 NOT_FOUND` accurately in AMQP logs, understanding why only the **channel** closes and when it impacts the **connection**.
2. Distinguish a **non-existent exchange** from an **existing exchange whose routing key matches no binding**, missing queues, missing permissions, and property declaration mismatches.
3. Inspect the **vhost, exchange name, type, bindings, permissions, and deployment lifecycle** before changing application code.
4. Capture channel close reasons in RabbitMQ Java Client and track confirms/returns in Spring AMQP.
5. Fix the error without blindly creating a misspelled exchange, retrying infinitely, deleting queues, or losing pending events.
6. Build monitoring and reproducible staging tests.

> **Version scope:** Content is based on RabbitMQ 4.x, RabbitMQ Java Client 5.x, and current Spring AMQP. Check method/signature details against your actual dependency versions. Fault-inducing commands and snippets must run only in **staging/lab**, never publishing test messages into production without proper planning and authorization.

## 1. Recognizing the Symptom: Publish Gets 404, Then Channel Closes

### 1.1. A Typical Sequence of Events

```text
Java Publisher                         RabbitMQ node
      |                                     |
      | AMQP connection open, vhost orders-prod
      |---- channel.open ------------------>|
      |<--- channel.open-ok ----------------|
      |                                     |
      |---- basic.publish ----------------->|
      |     exchange=orders.eventz          |
      |     routing_key=orders.created      |
      |                                     |
      |                           Look up exchange in vhost
      |                           -> DOES NOT EXIST
      |                                     |
      |<--- channel.close ------------------|
      |     404 NOT_FOUND                   |
      |     no exchange orders.eventz       |
      |---- channel.close-ok -------------->|
      |                                     |
      | channel CLOSED; connection may stay OPEN
      |                                     |
      | a new Channel on the valid connection can still open
```

**Illustrative** log example, not fixed output from one RabbitMQ version:

```text
Channel shutdown: reply-code=404
reply-text=NOT_FOUND - no exchange 'orders.eventz' in vhost 'orders-prod'
class-id=60, method-id=40
Channel is already closed due to channel-level exception
```

With `class-id=60` and `method-id=40` in AMQP 0-9-1, the failing method is `basic.publish`. The broker/client may format class/method names or messages differently by library/logging config. **Read the reply code, reply text, exchange, and vhost** rather than only searching for "connection lost."

### 1.2. Why Doesn't the First Publish Always Throw Immediately?

`basic.publish` is an asynchronous send: the client writes frames without waiting for a `basic.publish-ok` response. The broker processes them afterward and sends `channel.close` if the exchange is missing.

Consequently:

- `channel.basicPublish(...)` may return normally before the client receives `404`.
- `addShutdownListener` or Java Client logging may log the error **after** the publish call returns.
- The next publish, `waitForConfirmsOrDie`, or an RPC method on the closed channel throws an exception.
- Never conclude "the message reached the queue" just because `basicPublish` did not throw.
- If multiple messages were in-flight on that channel, reconcile publisher confirms to identify which messages lack an outcome.

**This error does not mean a business consumer failed processing.** The exchange lookup fails at publish time before any consumer can receive the message.

### 1.3. "Channel Closed" vs "Connection Closed"

| What Closed | Scope | Recovery |
| --- | --- | --- |
| **AMQP Channel** | One logical channel inside a connection | Do not reuse the closed channel object; fix the cause and open a new channel / let the framework manage it |
| **AMQP Connection** | TCP/TLS connection and all channels on it | Must reconnect or rely on client/framework recovery after connectivity issues |
| **Consumer subscription** | Subscription consuming messages on a channel | When its channel dies, that subscription stops; unacked messages may be requeued |
| **Queue/exchange** | Broker topology within a vhost | Never create or delete arbitrarily just to clear a channel error |

One connection can carry 20 channels; one channel closed by `404` does not kill the other 19 channels. However, if an app shares a **single channel** for both publishing and consuming, a publish error can also terminate the consumer subscription on that channel.

## 2. Exchange, Queue, Binding, Routing Key: Pinpointing the Exact Failure

### 2.1. Basic AMQP Flow

```mermaid
flowchart LR
    P["Java / Spring publisher"] -->|"basic.publish(exchange, routingKey)"| E["Exchange orders.events"]
    E -->|"binding key orders.created"| Q["Queue orders.created.q"]
    Q --> C["Consumer: process + basic.ack"]
    E -.->|"no matching binding, mandatory=true"| R["basic.return NO_ROUTE"]
    P -.->|"exchange does not exist"| F["channel.close 404 NOT_FOUND"]
```

Three parameters that are frequently confused:

| Parameter | Example | Role |
| --- | --- | --- |
| **Exchange name** | `orders.events` | Resource receiving the publication; must exist in the vhost |
| **Routing key** | `orders.created` | String used by the exchange to decide routing based on type/bindings |
| **Queue name** | `orders.created.q` | Actual destination storing the message if routing succeeds |

Correct example when exchange `orders.events` exists and the queue is bound:

```java
channel.basicPublish(
    "orders.events",     // Existing EXCHANGE
    "orders.created",    // ROUTING KEY matching binding
    null,
    payload);
```

Common mistake:

```java
// Wrong if "orders.created.q" is only a QUEUE NAME,
// and no exchange has that exact name:
channel.basicPublish("orders.created.q", "orders.created", null, payload);
```

Passing a queue name in the exchange argument makes RabbitMQ look for an exchange named `orders.created.q`, not a queue by that name. If no such exchange exists, the error is `404 NOT_FOUND`.

### 2.2. Default Exchange Is a Special Case

The default exchange always exists and has the **empty string `""`** name in AMQP 0-9-1. When a queue is created, RabbitMQ implicitly binds it to the default exchange using a routing key equal to the **queue name**.

```java
// Send directly to an existing queue via the DEFAULT EXCHANGE:
channel.basicPublish(
    "",                 // default exchange name
    "orders.created.q", // routing key = QUEUE name
    null,
    payload);
```

This **does not** mean `queueDeclare` creates an exchange with the queue's name. Nor should you pass `"amq.default"` as the exchange name: the name used in `basic.publish` is **`""`**, not `"amq.default"`.

If queue `orders.created.q` does not exist yet, publishing via the default exchange **does not trigger "no exchange" 404** because the default exchange always exists; instead the message becomes **unroutable** and requires `mandatory/basic.return` to detect.

### 2.3. Exchanges Are Case-Sensitive and Vhost-Scoped

- `orders.events` and `Orders.Events` are **two different names**.
- `orders.events` in vhost `/` and in `orders-prod` are **two different resources**.
- Trailing whitespace, copy-paste errors, or `.v1`/`.v2` prefixes/suffixes cause mismatches.
- Exchange types `direct`, `topic`, `fanout`, `headers` govern routing; a **wrong routing key** does not cause "no exchange."
- System exchanges like `amq.direct` and `amq.topic` are pre-created when a vhost is created; custom exchanges must be declared by the app/IaC owner.

An exchange existing on **another node in the same cluster/vhost** is not a normal explanation: exchange definitions belong to the cluster's vhost namespace. If one node sees a resource and another does not, inspect cluster membership, partitions, stale endpoints, or whether you are actually hitting **two separate clusters**.

## 3. Distinguishing Error Types Before Fixing

| Scenario | Typical Reaction | Channel Closed? | Remediation |
| --- | --- | --- | --- |
| Publish to **missing exchange** | **`404 NOT_FOUND`**, `channel.close` | **Yes** | Fix exchange/vhost or provision via owner |
| `exchangeDeclarePassive` for missing exchange | **`404 NOT_FOUND`** | **Yes** | Inspect via CLI/API or disposable probe channel |
| Consume from missing queue | **`404 NOT_FOUND`** | **Yes** | Fix queue name, vhost, startup order |
| Bind to missing exchange/queue | **`404 NOT_FOUND`** | **Yes** | Check both source and destination in binding |
| Exchange exists, no matching queue, `mandatory=false` | Message dropped or routed via alternate exchange | **Not from this** | Enable returns, check binding/routing |
| Exchange exists, unroutable, `mandatory=true` | `basic.return`, usually **`312 NO_ROUTE`** | **Not from this** | Return callback, routing matrix, binding |
| Missing `write`/`configure`/`read` permission | **`403 ACCESS_REFUSED`** | Usually **yes** on protocol errors | Fix permissions via owner; do not create random resources |
| Redeclare queue/exchange with inequivalent properties | **`406 PRECONDITION_FAILED`** | **Yes** | Compare type/durable/arguments, versioned topology |
| Access exclusive queue of another connection | **`405 RESOURCE_LOCKED`** | **Yes** | Inspect queue ownership and lifecycle |
| Node memory/disk alarm | Publishing connections throttled/blocked | **Not 404** | Check `rabbitmq-diagnostics alarms` and resource metrics |
| TCP/TLS/DNS failure | Connection timeout, reset, handshake error | May drop **connection** | Check network/TLS/heartbeat; do not mislabel as 404 |
| Consumer handler throws exception | NACK/requeue/DLQ per framework | Not inherently 404 | Handle consumer retry/poison message |

**Quick diagnostic rule:** `404` + `no exchange '...'` → track down the exact **exchange**. `312 NO_ROUTE` → exchange usually exists; inspect **binding/routing key**. `406` → inspect **declaration equivalence**, never delete queues to work around it.

### 3.1. Two "Message Never Reached Queue" Cases with Different Causes

**A — Exchange does not exist:**

```text
basic.publish(exchange="orders.eventz", routingKey="orders.created")
      -> exchange lookup fails
      -> channel.close(404 NOT_FOUND)
      -> No basic.return for missing exchange errors
      -> Channel can no longer publish
```

**B — Exchange exists, no matching binding:**

```text
basic.publish(exchange="orders.events", routingKey="orders.create")
      -> exchange exists
      -> matches no queue
      -> mandatory=true: basic.return(312 NO_ROUTE)
      -> publisher confirm may still ACK the unroutable publish
      -> Channel stays open
```

With an **alternate exchange**, RabbitMQ can route the message via the alternate exchange; return behavior must be verified against the actual topology. Never assume a message is dropped if an alternate exchange is configured.

### 3.2. Publisher Confirm ACK Does Not Mean a Consumer Received the Message

When an exchange exists but a message is **unroutable**, the broker can still send a publisher confirm ACK after confirming no queue matched. With `mandatory=true`, `basic.return` is delivered **before the confirm** for that publication. Therefore you need **both confirms and returns** to distinguish broker-processed publications from messages actually routed to at least one queue.

When the exchange **does not exist**, routing never runs; the broker closes the channel instead of sending `basic.return`. Spring AMQP may pass the closure reason to a negative confirm if correlated confirms are enabled, yet applications must not depend on a specific callback always firing after every failure mode.

## 4. Common Causes of `404 no exchange`

| Cause | Example | Evidence to Collect |
| --- | --- | --- |
| **Typo** | `orders.eventz` instead of `orders.events` | Log name vs config/CLI/API |
| **Swapped exchange and queue names** | Exchange arg = `orders.created.q` | Compare Java `basicPublish` or `RabbitTemplate.convertAndSend` overload |
| **Wrong vhost** | Client uses `/`, exchange created in `orders-prod` | Effective connection vhost, `list_exchanges -p` |
| **Publisher deployed before topology** | Service starts before `RabbitAdmin`/IaC bootstrap | Deployment events, `RabbitAdmin` logs, startup timestamps |
| **Resource deleted/retired** | Admin deleted `orders.events` or old v1 | Audit logs, definitions/IaC diff, recent change tickets |
| **Version mismatch after cutover** | Publisher sends to `orders.events.v2` before creation | Release config, feature flags, versioned routing |
| **Auto-delete exchange** | Exchange has `auto_delete=true` and last binding was removed | Exchange properties, consumer/binding lifecycle |
| **Connected to wrong cluster** | `rmq-staging` vs `rmq-prod` via DNS/Service/LB | Server node/cluster name, endpoint, certificates |
| **Provisioning failed** | App lacked `configure`; `RabbitAdmin` declaration failed | Broker logs, Spring startup logs, permission errors |
| **Topology recovery failed** | Exchange/binding not redeclared after reconnect | Recovery logs, app ownership, current queues/exchanges |
| **Publisher derives name from untrusted input** | Exchange name varies by request/customer input | Code path, config validation, allowlist |

Sometimes the **exchange really exists** while the publisher still logs `404`: always verify the exact **vhost and cluster used by the failing connection**, rather than opening Management UI on another endpoint and assuming the resource exists.

### 4.1. Never Auto-Create Exchanges on Error Without Knowing the Owner

A dangerous hotfix:

```java
// DO NOT DO THIS whenever hitting NOT_FOUND:
// channel.exchangeDeclare("orders.eventz", "topic", true);
// You just created a MISSPELLED exchange, likely with zero bindings.
```

That silences the `404` while turning messages **unroutable** and silently losing them if returns are disabled; it also introduces configuration drift and bypasses topology ownership.

Better approach: check the **expected** exchange list in IaC/Spring beans, verify spelling/vhost, and deploy the topology properly through its owner. If an exchange was accidentally deleted, restore its **exact type, flags, bindings, permissions, and related DLXs** before reopening the publisher.

## 5. First 5-Minute Runbook: Isolate Instead of Retrying Continuously

**Scenario:** A Java publisher logs `NOT_FOUND - no exchange 'orders.eventz' in vhost 'orders-prod'`, message rate drops, and some publisher confirms are unsettled.

### Step 1 — Preserve Evidence and Limit Impact

1. Record timestamp, service/instance, connection name, broker endpoint, vhost, exchange/routing key, `reply-code=404`, and channel ID.
2. Mark events **without publisher confirms** as `PENDING/UNKNOWN` in the outbox; **never** mark them successful just because `basicPublish` returned.
3. Use a circuit breaker/rate limit to **stop infinite retries** to the bad exchange while preserving events in the outbox or durable upstream storage.
4. Assess affected customers, newly created events, pending events, and backpressure to gauge incident severity.

Do not restart the entire cluster, purge queues, or change permissions before identifying the root cause.

### Step 2 — Read Logs in the Right Places

- **Application logs:** `ShutdownSignalException`/`AlreadyClosedException`/Spring AMQP callbacks, including root causes.
- **RabbitMQ server logs:** channel exception `not_found`, exchange name, and vhost on the node the connection actually hit.
- **Spring `RabbitAdmin` logs:** did auto-declaration run, or did startup hit 403/406?
- **Deployment events:** did a recent release, feature flag, vhost change, or manual deletion occur?

Secondary exceptions like `AlreadyClosedException` are usually **consequences** of the initial 404, not the root cause. Find the **earliest error** on the timeline.

### Step 3 — Check the Exact Vhost/Cluster

```bash
# Read-only: cluster/node status, alarms, and vhosts
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_vhosts

# Find exchanges in the vhost from the log (DO NOT default to /)
rabbitmqctl -p orders-prod list_exchanges \
  name type durable auto_delete internal

# Check routing/bindings once the exchange is verified
rabbitmqctl -p orders-prod list_bindings

# Check target queues and backlog
rabbitmqctl -p orders-prod list_queues \
  name type state messages_ready messages_unacknowledged consumers

# Check publisher user permissions in the vhost
rabbitmqctl -p orders-prod list_permissions
```

If the broker is not local to the shell, add `-n rabbit@<node>` targeting the verified node. Never use `-p /` or another cluster, which easily yields a **false "exchange exists" result unrelated to the incident**.

### Step 4 — Confirm Root Cause Before Changing Anything

| Finding | Priority Diagnosis |
| --- | --- |
| Only `orders.events` exists, not `orders.eventz` | Typo / app config |
| Exchange exists in `/`, missing in `orders-prod` | Wrong client vhost or topology provisioned in wrong vhost |
| Exchange v2 missing, v1 still present | Provisioning step missed before enabling feature flag |
| Exchange missing in right cluster; recent delete ticket | Topology deleted; restore the **exact** resource |
| Exchange exists, yet `basic.return NO_ROUTE` occurs | Not 404 missing exchange; wrong binding/routing |
| Exchange exists, error is `403` | Permission issue; not a missing-exchange lookup |
| Exchange exists, error `406` at app startup | Declaration mismatch; migration/versioning |

### Step 5 — Verified Recovery

1. Apply the fix **in the owning source**: app config, Spring bean, IaC/Operator definitions, or provisioning pipeline.
2. Verify the exchange exists with **right type/flags and bindings**, target queues are healthy, and permissions match.
3. Open a **new channel** or let Spring/Java Client manage recovery; closed channel objects cannot be reused.
4. Test **one** publication with a test event ID in staging/safe path with `mandatory` + confirms + returns enabled; verify the queue receives it.
5. Re-enable the publisher with rate limiting; replay `PENDING/UNKNOWN` events using stable event IDs to idempotent consumers.
6. Monitor published/confirmed/returned rates, queue backlog, consumer ACKs/DLQ, and business lag.

## 6. Read-Only Verification via Management HTTP API

The `rabbitmq_management` plugin exposes endpoints to inspect exchanges/queues/bindings—ideal for gathering evidence when you lack shell CLI access on nodes.

### 6.1. Read-Only Endpoints

```http
GET /api/exchanges/orders-prod
GET /api/exchanges/orders-prod/orders.events
GET /api/exchanges/orders-prod/orders.events/bindings/source
GET /api/queues/orders-prod/orders.created.q
GET /api/overview
```

The HTTP API requires authentication and usually runs on port 15672 (HTTP) or your configured TLS port, independent of AMQP ports 5672/5671. The default vhost `/` must be percent-encoded as `%2F` in URLs:

```http
GET /api/exchanges/%2F
GET /api/exchanges/%2F/orders.events
```

Exchange names with special characters must also be percent-encoded. An **HTTP 404** from the API proves the endpoint/resource was not found for that request path/context; it is **not the same protocol message** as `channel.close 404`, though both corroborate one another when checking the right cluster/vhost.

### 6.2. Safe `curl` Example Using a Credentials File

```bash
# Run in an authorized environment; never expose passwords in URLs/terminal history.
API="https://rmq-mgmt.internal:15671"
NETRC="/secure/path/rabbitmq-monitor.netrc"

curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/exchanges/orders-prod/orders.events"

curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/exchanges/orders-prod/orders.events/bindings/source"

curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/queues/orders-prod/orders.created.q"
```

These are **GET** requests that neither create nor modify resources. Ensure the account holds minimal required rights, HTTPS certificates are valid, and sensitive details are never logged.

**Note:** The Management plugin may be unreachable during a network incident; "cannot reach API" does not mean the exchange was deleted. Cross-check with node CLI and connection errors.

## 7. Java Client: Reproducing 404 and Observing Channel Shutdown

### 7.1. Staging Demo: Publishing to a Non-Existent Exchange

This Java Client 5.x example should run only in a **lab vhost** with proper permissions where exchange `orders.events.missing` is intentionally **absent**. It shows how `basicPublish` can return before the channel closes **asynchronously**.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class MissingExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setVirtualHost("lab");
        factory.setUsername("lab_user");
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        Connection connection = factory.newConnection("lab-404-demo");
        Channel channel = connection.createChannel();
        CountDownLatch channelClosed = new CountDownLatch(1);

        channel.addShutdownListener(signal -> {
            System.err.println("channel shutdown: " + signal.getReason());
            System.err.println("hard error? " + signal.isHardError());
            channelClosed.countDown();
        });

        try {
            // Intentionally ensure this exchange does NOT exist in vhost lab.
            channel.basicPublish(
                "orders.events.missing",
                "orders.created",
                true,
                MessageProperties.PERSISTENT_BASIC,
                "demo".getBytes(StandardCharsets.UTF_8));

            if (!channelClosed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Did not receive channel.close; inspect broker connection/logs");
            }

            System.out.println("channel open = " + channel.isOpen());
            System.out.println("connection open = " + connection.isOpen());

            // Connection may remain open; use ANOTHER channel to check
            // a system exchange existing in the vhost.
            try (Channel healthy = connection.createChannel()) {
                healthy.exchangeDeclarePassive("amq.topic");
                System.out.println("new channel works");
            }
        } finally {
            if (channel.isOpen()) {
                channel.close();
            }
            if (connection.isOpen()) {
                connection.close();
            }
        }
    }
}
```

**Expected behavior:** the callback reports `404 NOT_FOUND`, `channel.isOpen()` becomes `false`, while `connection.isOpen()` can remain `true`; opening a new channel on the connection still works barring other errors. Do not treat the 5-second lab timeout as a guarantee under all network/cluster loads.

**If the demo gets `403` instead of `404`:** check user/permissions on the lab vhost; permission evaluation order vs exchange lookup may surface differently. The account needs appropriate permissions to test the exchange lookup case.

### 7.2. Simply Catching `AlreadyClosedException` Is Not Enough

Anti-pattern example:

```java
// Anti-pattern: catch "channel closed", open a new channel,
// yet keep publishing to the same bad exchange => continuous 404 loop.
while (true) {
    try {
        channel.basicPublish("orders.events.missing", "orders.created",
                             null, payload);
    } catch (Exception ignored) {
        channel = connection.createChannel();
    }
}
```

This loop causes channel churn, log storms, elevated CPU, and lost visibility into unconfirmed events. Initial `basicPublish` calls may **not** throw immediately, so catching there cannot verify success.

**Correct approach:** on channel shutdown → classify `replyCode + replyText` → **stop retrying bad config** → fix/restore exchange and topology → open a new channel **only after verification** → resume pending events idempotently.

### 7.3. Shutdown Listener and Broker Close Reason

Java Client provides:

```java
channel.addShutdownListener(cause -> {
    String reason = String.valueOf(cause.getReason());
    boolean connectionLevel = cause.isHardError();

    // Record to metrics/logs: app, pending eventId, exchange,
    // routingKey, vhost, channel number, reply code if present.
    // Never log body, password, or token.
    System.err.println("reason=" + reason
        + ", hardError=" + connectionLevel);
});
```

`cause.isHardError()` helps distinguish a **connection-level hard error** from a **channel-level soft error** per AMQP semantics; treat it as a hint, not a substitute for reading `replyText` and the full cause. Java Client exposes `getCloseReason()`/`ShutdownSignalException#getReason()` to inspect the protocol method.

Never invoke blocking AMQP RPCs directly inside a callback running on the network I/O thread without a safe executor. Hand events off to a monitoring thread/queue or log lightly.

### 7.4. Use Passive Declare Only on a Dedicated Probe Channel

To assert an exchange exists at startup:

```java
try (Channel probe = connection.createChannel()) {
    probe.exchangeDeclarePassive("orders.events");
    // If this returns cleanly, the exchange exists in the connection's vhost.
}
```

If the exchange is absent, `exchangeDeclarePassive` returns **`404 NOT_FOUND` and closes that probe channel**. Never run passive checks on a **publisher channel carrying pending confirms**, because a failed lookup can obscure outcomes of other in-flight publishes.

When read-only CLI/Management API is available, use that first to inspect exchange/type/vhost; passive declaration fits startup readiness, not brute-forcing exchange names in production.

## 8. Control Demo: Exchange Exists, Routing Key Does Not Match

To avoid confusing `404` with `NO_ROUTE`, test in a lab where direct exchange `lab.events` exists without a queue binding for routing key `does.not.match`.

```java
// Java Client fragment; channel is an open lab channel.
// Register callback before publishing.
channel.addReturnListener((replyCode, replyText, exchange, routingKey,
                           properties, body) -> {
    System.out.println("RETURN " + replyCode + " " + replyText
        + ", exchange=" + exchange + ", routingKey=" + routingKey);
});

channel.confirmSelect();

channel.basicPublish(
    "lab.events",
    "does.not.match",
    true, // mandatory: request return if unroutable
    MessageProperties.PERSISTENT_BASIC,
    "routing-test".getBytes(StandardCharsets.UTF_8));

channel.waitForConfirmsOrDie(5000);

// If "lab.events" exists, failing to route does not close the channel;
// inspect the basic.return callback to detect returned publications.
```

You should receive `basic.return` with code **`312 NO_ROUTE`**, followed by a publisher confirm **ACK** because the broker processed the publish even though it went to no queue. Protocol ordering guarantees the return arrives before the matching confirm ACK, though callback execution in frameworks follows your running API/version.

**Never omit `mandatory` or the return listener** and assume publish succeeded purely from a publisher confirm ACK. If the exchange does not exist, this test switches to `404`, and the return callback **does not replace** shutdown handling.

### 8.1. Why Publisher Confirms and Returns Belong Together

| Signal | Meaning | What It Does Not Prove |
| --- | --- | --- |
| `basic.publish` returns normally in Java | Client executed the send/pushed frames | Broker/queue received the message |
| `basic.return(312 NO_ROUTE)` | Broker returned publication because unroutable + mandatory | Exchange closed / connection broken |
| `publisher confirm ACK` | Broker processed publication per confirm semantics | Consumer ACKed or a matching queue existed if unroutable |
| `publisher confirm NACK` | Broker refused responsibility for publication | Exact cause without logs |
| `channel.close(404)` | Channel protocol error, e.g., missing exchange | All cluster connections are down |
| No confirm before timeout | **UNKNOWN** outcome for publisher | Message definitely never entered queue |
| Consumer `basic.ack` | Broker received delivery acknowledgement from consumer | Replaces business DB commit |

## 9. Spring AMQP: Detecting Errors via `RabbitTemplate` and Callbacks

Spring Boot typically configures `CachingConnectionFactory` and `RabbitTemplate`. When an app publishes to a missing exchange, RabbitMQ closes the **physical channel**; Spring may log an asynchronous exception and open another channel for later calls. If the exchange name remains wrong, the error repeats.

### 9.1. Configuring Publisher Confirms and Unroutable Returns

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    requested-heartbeat: 20s
    connection-timeout: 10s

messaging:
  orders:
    exchange: orders.events
    routing-key: orders.created
```

`messaging.orders.*` are **custom application properties**, not RabbitMQ server keys. The example uses AMQP 5672 on a private network; production should use AMQPS/TLS with CA/hostname verification and never hardcode secrets.

- `publisher-confirm-type: correlated` enables correlated publisher confirms.
- `publisher-returns: true` and `template.mandatory: true` surface `basic.return` when the exchange **exists** but messages **do not route**.
- These options **do not auto-create misspelled exchanges** and cannot guarantee confirm/return callbacks always reflect success if the connection/channel closes.
- Manage pending `CorrelationData`/outbox and monitor both negative confirms and channel shutdown logs.

### 9.2. Registering Callbacks on a Spring-Managed `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PublisherCallbacksConfig {
    @Bean
    RabbitTemplate publisherTemplate(CachingConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMandatory(true);

        template.setReturnsCallback(returned -> {
            // Exchange exists, yet message DID NOT route.
            // NOT_FOUND missing exchange normally does NOT hit this callback.
            System.err.printf("RETURN code=%d, reason=%s, exchange=%s, key=%s%n",
                returned.getReplyCode(),
                returned.getReplyText(),
                returned.getExchange(),
                returned.getRoutingKey());
        });

        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null ? "unknown" : correlation.getId();
            if (!ack) {
                // For missing exchange, cause may describe 404 channel closure.
                System.err.printf("PUBLISH NOT CONFIRMED id=%s cause=%s%n",
                    id, cause);
            }
        });

        return template;
    }
}
```

**Assumption:** the connection factory is configured with `publisherConfirmType=CORRELATED` and `publisherReturns=true` via Spring Boot properties. This example illustrates callbacks, **not a complete outbox implementation**. `RabbitTemplate` supports **one** confirm callback and **one** returns callback per instance, so centralize registration rather than letting multiple components overwrite each other.

A non-null `cause` in a negative confirm may come from a **channel closed while publishing to a missing exchange**; log the detailed cause. Callbacks run asynchronously; if no callback arrives due to network/protocol errors, the outbox must still hold pending records by timeout.

### 9.3. Publishing with Explicitly Configured Exchange

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;
    private final String exchange;
    private final String routingKey;

    public OrderEventPublisher(
            RabbitTemplate template,
            @Value("${messaging.orders.exchange}") String exchange,
            @Value("${messaging.orders.routing-key}") String routingKey) {
        this.template = template;
        this.exchange = exchange;
        this.routingKey = routingKey;
    }

    public void publish(String eventId, byte[] body) {
        // eventId must stay constant across retries, generated by outbox.
        CorrelationData correlation = new CorrelationData(eventId);
        template.convertAndSend(exchange, routingKey, body, correlation);

        // Normal method return does NOT mean confirm arrived.
        // Outbox is updated only via properly handled callback/future.
    }
}
```

**Never call** `convertAndSend("orders.created.q", event)` thinking the first argument is the exchange: the two-argument overload of `RabbitTemplate` treats the first argument as the **routing key** using the **default exchange**. Only the three-argument overload takes `exchange, routingKey, message`. Always check which overload is invoked when investigating routing bugs.

### 9.4. Spring Auto-Declare and Startup Races

Spring can auto-declare `Exchange`, `Queue`, and `Binding` beans via `RabbitAdmin`. If publishers and provisioners start out of order, publishes can still fire before topology is ready. Valid configuration example:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersTopology {
    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q")
            .quorum()
            .build();
    }

    @Bean
    Binding ordersBinding(Queue ordersCreatedQueue,
                          TopicExchange ordersEvents) {
        return BindingBuilder.bind(ordersCreatedQueue)
            .to(ordersEvents)
            .with("orders.created");
    }
}
```

If topology is owned by **IaC/Operator**, not every publisher needs to self-declare. When auto-declare is enabled, confirm the beans are component-scanned, `RabbitAdmin` holds `configure` permission, names/types do not conflict, and topology is ready **before emitting the first event**.

**Do not "fix" this by declaring the exchange on every publish.** That adds RPC metadata overhead, risks 406 on mismatched properties, and hides the root cause.

## 10. Practical Fixes: Restoring Name, Vhost, and Deployment Order

### 10.1. Case A — Exchange Off by One Character

```text
APP CONFIG:     orders.eventz
RABBITMQ:       orders.events
VHOST:          orders-prod
REPLY CODE:     404 NOT_FOUND - no exchange orders.eventz
```

Resolution:

1. Compare exact exchange names across config, logs, and `list_exchanges`.
2. Fix config from `orders.eventz` to `orders.events`; do not create `orders.eventz` just to silence 404.
3. Deploy config via release pipeline; verify in JVM effective properties.
4. Re-enable the publisher under control while watching confirms/returns and the outbox.
5. Identify any events never confirmed earlier and replay with stable event IDs.

### 10.2. Case B — Right Name, Wrong Vhost

```text
Producer connection virtualHost = "/"
Exchange orders.events          = exists in "orders-prod"
Broker 404: no exchange orders.events in vhost '/'
```

Fix:

- Fix `spring.rabbitmq.virtual-host` or `ConnectionFactory#setVirtualHost`, **not** just the UI connection or Management API host.
- Ensure the user has the right permissions in the target vhost.
- Verify the target node/cluster is production, not a staging endpoint.
- Test passive declare on a **new channel** in the right vhost or use the HTTP API with the right path.

### 10.3. Case C — Exchange Not Deployed Before Producer

Symptom: startup logs `404` for the first 10–30 seconds after rolling deploy, then the resource appears.

Practice:

1. Run exchange+queue+binding provisioning **before** starting publishers, and add topology readiness/preflight checks.
2. Assign clear topology ownership: IaC, `RabbitAdmin`, or an owned bootstrap job.
3. Enable publishers only after `exchange + bindings + queue/quorum readiness` checks PASS.
4. If topology provisioning fails with 403/406, halt deployment instead of silently catching exceptions and continuing to publish.
5. Check multi-pod startup races: pod A publishing before pod B finishes auto-declare is not a valid HA design.

### 10.4. Case D — Exchange Deleted or Switched Between v1/v2

During blue-green/cutover:

```text
Old publisher version still sends to exchange orders.events.v1
Operator/IaC already retired exchange orders.events.v1
=> channel.close 404
```

Fix:

- Compare active publisher versions/feature flags/outbox `target_exchange` against existing topology.
- Never retire v1 exchanges while outstanding events or old client connections remain.
- Complete migrations using **versioned resources**, an observation window, and rollback capability.
- If deleted accidentally, re-provision the exact exchange type/flags/bindings with owner approval rather than creating an empty exchange.
- After recovery, reconcile event IDs and replay idempotently from the outbox; never judge solely by queue depth.

### 10.5. Case E — Broker Has the Exchange, Yet Messages Never Reach the Queue

If there is no `404` and instead you see return `312 NO_ROUTE`:

1. Check exchange type and routing key.
2. For **direct**, the binding key must match exactly; for **topic**, `*` matches one word and `#` matches 0+ words.
3. Check that queue and binding exist in the **same vhost**.
4. Check for an alternate exchange or internal exchange (cannot be published to directly by external publishers).
5. Enable `mandatory + returns` and include event IDs to log returned publications.
6. Never fix this by adding a broad `#` binding in production if routing would expose sensitive data or duplicate consumers.

## 11. Recovering Channels Properly and Protecting Pending Messages

### 11.1. Opening a New Channel Does Not Replace Fixing the Root Cause

After `404`:

- **The old channel is permanently closed**; there is no `reopen()` method on the same object.
- **The parent connection may remain open** and allow `createChannel()`.
- If the exchange name is still wrong, a new channel publishing the same bad name **will close again**.
- Java Client automatic recovery restores connections/channels after **network interruptions**, not wrong exchange names or buggy application logic.
- Spring `CachingConnectionFactory` may evict a broken physical channel and create a new one next time, yet swapping channels **does not fix missing topology**.

Reopen channels only after topology is verified and a strategy exists to recover publisher confirms/returns. If the connection also died due to network/TLS, follow a separate reconnect and health verification flow.

### 11.2. Three Event Groups After an Incident

| Group | State | Action |
| --- | --- | --- |
| **CONFIRMED and properly routed** | Broker accepted responsibility for publication | Do not republish solely because another channel hit 404 |
| **RETURNED (`NO_ROUTE`)** | Exchange exists, no queue routed; message returned | Fix routing and resend from durable storage |
| **PENDING/UNKNOWN** | No reliable confirm; channel/connection closed or timed out | Keep in outbox, verify root cause, retry **with idempotency** |

For publications **known for certain to target a non-existent exchange**, the broker **neither routed nor persisted** them. Still, when multiple publications are in-flight, classify individually by **event ID and confirm sequence** rather than marking a whole batch "definitely unsent" just because the channel closed with 404 afterward.

### 11.3. Outbox Pattern Against Data Loss

```text
DB transaction:
  SAVE business_state
  INSERT outbox(eventId, payload, exchange, routingKey, status=PENDING)
COMMIT

Publisher worker:
  READ outbox PENDING
  basic.publish(exchange, routingKey, persistentProperties, body)
  TRACK correlationId / publish seq
  ON confirm ACK and no basic.return:
       mark CONFIRMED
  ON return / NACK / channel.close / timeout:
       mark FAILED or UNKNOWN, keep record for retry
  RETRY only after topology fixed, with backoff and SAME eventId

Consumer:
  BEGIN TX
  INSERT processed_event_id(eventId) with unique constraint
  APPLY business change if not processed
  COMMIT
  basic.ack only after successful commit
```

Do not treat this as an automatic distributed transaction between DB and RabbitMQ. The outbox may replay an event the broker already accepted if the confirm was lost; consumers must be idempotent.

### 11.4. Bounding Retries on Configuration Errors

`404 no exchange` is a **configuration/topology error**, not a transient packet-loss blip. Retry strategy:

1. Halt publishing to the unverified exchange (circuit breaker or route validation).
2. Alert the topology/deployment owner.
3. Keep events in the durable outbox/buffer; never grow an unbounded in-memory queue in the publisher.
4. Resume only after exchange/binding/quorum are verified and a test publish passes.
5. Replay with rate limiting and preserve `eventId`.

**Never enable "retry forever with no delay"** on 404; it causes thousands of channel shutdowns/second, noisy logs, and CPU/FD pressure.

## 12. Broker and Client Monitoring: Catching Errors Before Customers Report Them

### 12.1. Observation Sources

| Source | Data to Look For | Purpose |
| --- | --- | --- |
| **Application logs** | Event ID, exchange, routing key, vhost, channel shutdown reason | Link business events to failures |
| **RabbitMQ server logs** | `channel exception not_found`, node, peer connection, class/method | Confirm broker closed channel on protocol error |
| **Management API** | Exchange/binding/queue existence, channel count, connection state | Compare expected vs actual topology |
| **Prometheus** | Publisher confirms/returns, unroutable, connection/channel churn, queue publish/ack | Measure rate/impact and onset time |
| **Outbox DB** | Pending/unknown/failed events, oldest pending age | Measure business events not yet delivered to broker |
| **Spring AMQP callbacks** | Confirm `ack=false + cause`, `ReturnsCallback`, channel logs | Distinguish publish exceptions from unroutable messages |
| **Deployment/IaC** | Exchange/version flags, provisioning, changes | Spot races or config drift |

Never rely on open **connection count** alone to declare the broker healthy: a connection stays open even as channels keep closing from protocol errors.

### 12.2. Suggested Metrics/Alerts

- Count of `channel.close` with reply code `404` per app/vhost/exchange (from logs/traces).
- Publisher confirm negative/timeout rate and pending outbox age.
- Returned/unroutable message rate; high `312` returns indicate routing errors, **distinct** from `404`.
- Spike in channel opened/closed rate coinciding with a deploy; reopening channels to publish to a bad exchange raises **channel churn** even when active channel count stays low.
- Missing queues/exchanges/bindings compared to the topology source of truth (check infrequently, not full scans every few seconds).
- Broker resource alarms, cluster unavailability, queue leader quorum status so concurrent incidents are not missed.
- "First failure" per event to avoid logging thousands of `AlreadyClosedException` errors that bury the root cause.

**Never invent Prometheus metric names by reply code.** Verify real metrics in your exporter/version; metrics like `404 no exchange` often must be counted from **structured logs** rather than built-in RabbitMQ Prometheus metrics.

### 12.3. What Should Structured Logs Capture?

```json
{
  "eventId": "evt-8f2",
  "service": "orders-publisher",
  "vhost": "orders-prod",
  "exchange": "orders.eventz",
  "routingKey": "orders.created",
  "amqpReplyCode": 404,
  "amqpReplyText": "NOT_FOUND - no exchange",
  "scope": "channel",
  "result": "PUBLISH_NOT_CONFIRMED",
  "incidentTag": "topology-mismatch"
}
```

The example above uses an **abbreviated `replyText`** and synthetic `eventId`; never log credentials, message bodies, payment cards, PII, or sensitive tenant data. Also avoid putting sensitive info inside client-provided connection names pasted into public tickets.

## 13. Reproducible Tests in Staging

Run tests on an **isolated staging vhost/cluster**, using a publisher with confirms and returns and an idempotent consumer.

### 13.1. Scenario A — Missing Exchange

**Setup:** do not create `lab.events.missing`.

1. Open a connection to the right lab vhost.
2. Register a shutdown listener on the channel.
3. Call `basicPublish("lab.events.missing", ...)`.
4. Wait for channel shutdown; check logs for `404 NOT_FOUND` and `no exchange`.
5. Confirm the connection remains open (barring other faults).
6. Use a **new channel** to verify an existing exchange.

**Expected:** only the offending channel closes; no `basic.return NO_ROUTE` occurs for a missing exchange; publishes to a missing exchange are never routed by the broker.

### 13.2. Scenario B — Exchange Exists, Routing Key Does Not Match

1. Provision `lab.events` of the right type and a lab queue, **without binding** key `does.not.match`.
2. Register a return listener, enable confirms, and publish with `mandatory=true`.
3. Observe `basic.return(312 NO_ROUTE)`.
4. Observe the channel remains open; confirm ACK may arrive even though the message entered no queue.
5. Add the right binding via provisioning, republish, and verify the queue receives the message.

**Expected:** cleanly distinguishes channel close 404 from return 312.

### 13.3. Scenario C — Wrong Vhost

1. Create exchange `lab.events` in `lab-a`.
2. Connect the publisher to `lab-b` (an existing vhost where the user has permission) without creating the exchange there.
3. Publish to the same exchange name.
4. Observe `404 no exchange ... vhost lab-b`.
5. Fix the virtual host, open the appropriate channel/connection, and retest.

**Expected:** identical exchange names do not carry across different vhosts.

### 13.4. Scenario D — Passive Check and Declaration Mismatch

1. Call `exchangeDeclarePassive("lab.events.missing")` on a **probe channel** → 404 and probe channel closes.
2. Create direct exchange `lab.events` via provisioning.
3. Attempt to redeclare the **same name** as type `topic` on a separate lab channel → `406 PRECONDITION_FAILED`.
4. Never delete the exchange just to "clean up"; restore/roll back staging via the owner.

**Expected:** observes three distinct conditions: missing exchange, existing exchange with wrong type, and unmatched routing.

### 13.5. Scenario E — Spring Callbacks After Deploying Wrong Exchange

1. Deploy the Spring app with `messaging.orders.exchange=lab.events.missing` and correlated publisher confirms.
2. Send a message with an `eventId`.
3. Observe Spring logs/callbacks show channel shutdown; returns callback **does not** replace catching 404.
4. Verify the outbox record was not marked confirmed.
5. Fix the exchange config, verify topology is provisioned, and replay with rate limits.
6. Use the same `eventId` to confirm consumer idempotency if duplicates occur.

### 13.6. Acceptance Criteria Table

| Case | Technical Outcome | Business Outcome |
| --- | --- | --- |
| Missing exchange | `404 + channel closed` logged properly | Pending event preserved; no silent loss |
| Unroutable | `312 NO_ROUTE` captured via return | Not marked successful merely on confirm ACK |
| Wrong vhost | Logs/errors and CLI show the exact vhost | No duplicate resources provisioned in wrong vhost |
| Wrong declaration | `406` distinguished from `404` | No backlogged queue deleted to bypass error |
| Recovery | New channel works after fixing root cause | Outbox replayed idempotently with zero duplicate side effects |
| Observability | Alerts fire on 404/churn/returns | Pending age and business lag recover |

## 14. Common Mistakes and How to Avoid Them

| Wrong Reflex | Why It Is Dangerous | Right Practice |
| --- | --- | --- |
| "Just increase retry duration" | Missing exchange will not appear on its own; increases channel churn | Check topology, circuit-break, fix config |
| "No immediate exception means publish OK" | `basic.publish` is asynchronous | Confirms + returns + shutdown listener |
| "Channel closed so RabbitMQ cluster is down" | Protocol error may close only one channel | Check `connection.isOpen()` and broker logs |
| "Queue of that name exists so exchange does too" | Queue ≠ exchange | Use `exchange=""` for default exchange or create custom exchange |
| "Exchange in another vhost still works" | Vhost namespaces are isolated | Fix effective vhost/permissions |
| "Enabling mandatory turns 404 into basic.return" | Missing exchange triggers `channel.close 404` | Distinguish 404 from unroutable 312 |
| "Publisher confirm ACK guarantees consumer processed it" | Confirm is only producer↔broker | Consumer manual ACK after DB commit |
| "Create the misspelled exchange to stop NOT_FOUND" | Creates an unbound exchange and causes routing loss | Fix source of truth and provisioning |
| "Closing channel doesn't affect pending messages" | Confirms may be unknown; unacked consumer deliveries requeue | Track pending + idempotency |
| "Java automatic recovery fixes every error" | Never fixes semantic/config errors | Fix root cause, then reconnect/recover channels |
| "`RabbitTemplate` infinite retry is safe" | Loops 404/channel recreation storms | Backoff, circuit breaker, retain outbox |
| "Run `passiveDeclare` on publisher channel to check" | Failed passive check also closes the channel | Use a dedicated probe channel or Management API |
| "Saw 404, fix permissions first" | Permission denial is usually 403 | Read `replyText`/user/vhost to verify cause |
| "Spring has a `Queue` bean so exchange must exist" | Missing `Exchange` bean/IaC or `RabbitAdmin` skipped | Provision + verify exchange/binding before publish |

## 15. Self-Check Questions and Answers

**Q1.** Publisher sends to `orders.eventz`; broker has `orders.events`. What AMQP 0-9-1 response is expected?

> `404 NOT_FOUND` with `channel.close` because the exchange name does not exist in that vhost. The closed channel cannot be reused.

**Q2.** Why can `basicPublish(...)` return normally even when the exchange is wrong?

> `basic.publish` sends asynchronously; the broker sends `channel.close` afterward. Monitor shutdown listeners/confirms rather than inferring success from method return.

**Q3.** Does a 404 missing exchange close the whole TCP connection?

> **Not automatically.** It is typically a **channel-level soft protocol error**; the connection can stay open and spawn new channels.

**Q4.** How does `basic.return(312 NO_ROUTE)` differ from `404 NOT_FOUND`?

> `312` occurs when the exchange exists, no route matches, and `mandatory=true`; the channel stays open. `404` missing exchange closes the channel and sends no `basic.return` for that failed publication.

**Q5.** Is `basicPublish("orders.created.q", "orders.created", ...)` valid if only a queue named `orders.created.q` exists?

> **No.** The first argument is the exchange name. To send directly to a queue, use the default exchange `""` with the routing key equal to the queue name, or publish to an existing custom exchange with a binding.

**Q6.** The exchange appears in Management UI yet the app still gets 404—what should you check first?

> Compare the **cluster endpoint, vhost, and exchange name of the failing connection**. A same-named exchange in another vhost or cluster will not help.

**Q7.** Is calling `exchangeDeclarePassive` to check for a missing exchange safe on the publisher channel?

> **No**: if absent, the broker sends 404 and closes the channel, leaving any pending confirms on that channel in doubt. Use CLI/HTTP API or a dedicated probe channel.

**Q8.** Is a publisher confirm ACK for an unroutable message enough to say it reached a queue?

> **No.** With `mandatory=true`, check `basic.return` as well; the broker can send a confirm ACK even after determining the publication matched no queue.

**Q9.** Does Spring `RabbitTemplate` automatically create an arbitrary exchange when calling `convertAndSend`?

> **No.** Topology must be provisioned via IaC or valid `RabbitAdmin` declarations. `convertAndSend` does not turn a misspelled exchange into a real resource.

**Q10.** When `404` repeats every time the app opens a new channel, how should you handle it?

> Halt the retry storm, preserve pending events durably, verify exchange/vhost/binding/permissions, fix the source of truth, and then replay with rate limiting.

**Q11.** After fixing the exchange, some earlier events lack confirms; should you replay them?

> Classify outbox records into confirmed, returned, and unknown. Replaying unknown events with the same `eventId` **can produce duplicates**, so consumers must be idempotent.

**Q12.** A consumer channel closes while holding 100 unacked deliveries; what happens?

> Unacked messages can be requeued and redelivered. Business handlers must commit idempotently, and never ACK an old delivery tag on a new channel.

### Short Practice Exercise

You have two configurations:

```yaml
# app A
spring:
  rabbitmq:
    virtual-host: orders-prod
messaging:
  orders:
    exchange: orders.events

# app B
spring:
  rabbitmq:
    virtual-host: /
messaging:
  orders:
    exchange: orders.events
```

Exchange `orders.events` is declared **only** in vhost `orders-prod`. Which application can publish without hitting missing-exchange errors?

> **Answer:** App A (assuming the user holds `write` permission and the exchange exists). App B will receive `404 NOT_FOUND` in vhost `/` despite the identical exchange name. Fix the effective vhost or deliberately provision the resource rather than assuming App B works because App A does.

## References

- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): `404 NOT_FOUND`, `403 ACCESS_REFUSED`, `406 PRECONDITION_FAILED`, handling channel-level exceptions, and asynchronous channel closure.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing to missing exchanges, unroutable messages, `mandatory`, returns, and confirms.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange names, vhosts, default exchange, and binding semantics.
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): exchanges, queues, bindings, routing keys, `""` default exchange.
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `basicPublish`, `ShutdownListener`, `getCloseReason()`, automatic recovery, and channel ownership.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm ACK/NACK, returns before confirms, consumer manual ACK, and duplicate risks.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): read endpoints for exchanges, bindings, queues, and vhost URL encoding.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_exchanges`, `list_bindings`, `list_queues`, `list_permissions`, and cluster status.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, `ReturnsCallback`, missing exchange vs unroutable, and publisher callbacks.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `Exchange`/`Queue`/`Binding` beans and `RabbitAdmin` declarations.
- [Spring AMQP — Connection Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recovery and automatic declarations after failures.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarms causing publisher blocking, distinct from channel 404.

**Key takeaway:** **`404 NOT_FOUND - no exchange`** is an **exchange lookup failure in the target vhost**, not an unmatched routing key. The broker closes the offending **channel** while the connection may remain alive. The proper fix is verifying **exchange name, effective vhost, topology owner, and deploy order**, opening a new channel **only after** topology is valid, and combining **publisher confirms + mandatory returns + shutdown logging + outbox/idempotency** so asynchronous failures never lose events.
