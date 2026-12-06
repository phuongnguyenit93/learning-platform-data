# Limiting Connections, Channels, and Queues per User or Virtual Host in RabbitMQ

A RabbitMQ cluster may serve multiple applications, each opening multiple AMQP connections, channels, and queues. If a service opens a new connection per HTTP request or creates temporary queues without cleaning them up, broker resources can be exhausted and impact other applications. **Resource limits** enable administrators to set caps that prevent one tenant's bugs from spreading.

This lesson belongs to the **Configuration and Policies** chapter of the RabbitMQ module, focusing on **count limits** for connections, channels, and queues per **user**, **virtual host (vhost)**, and related ceilings. We will distinguish them from **queue length** policies, inspect them via `rabbitmqctl`/HTTP API, and practice with the Java Client or Spring AMQP. The primary scope applies to RabbitMQ AMQP 0-9-1; other protocols may have separate connection/session limits.

## 1. Learning Objectives

After this lesson, you can:

- Explain the relationships among RabbitMQ users, vhosts, connections, channels, and queues.
- Precisely distinguish `max-connections`, `max-channels`, and `max-queues` quotas by scope.
- Configure, inspect, and clear limits using `rabbitmqctl` or the Management HTTP API.
- Distinguish per-user limits from per-vhost limits, per-connection channel caps, and per-node/cluster caps.
- Calculate quota budgets from replica counts, listener concurrency, channel pools, and expected queue counts.
- Build lab exercises proving that new connections, channels, and queue declarations are rejected once thresholds are exceeded.
- Handle quota-exceeded errors without infinite retries or deleting queues containing data.
- Understand why quotas provide only **soft isolation**, and do not replace permissions, monitoring, or system resource protection.

## 2. Big Picture: What Belongs to a User vs. a Vhost?

RabbitMQ is a multi-tenant system. A **vhost** is a logical namespace for exchanges, queues, bindings, and permissions. When opening an AMQP 0-9-1 connection, the client chooses **one vhost**; that connection cannot directly declare queues in another vhost. A **user** is an authentication identity that may hold permissions across multiple vhosts.

Over each AMQP 0-9-1 connection, an application can open multiple **channels**. A channel is a logical session for publishing, consuming, or declaring topology. Queues reside in a vhost, rather than belonging to a specific user in terms of queue-count quotas.

```mermaid
flowchart TB
    U1["User: orders_app<br/>user limits: connections, channels"]
    U2["User: billing_app<br/>user limits: connections, channels"]
    V1["Vhost: /orders<br/>vhost limits: connections, queues"]
    V2["Vhost: /billing<br/>vhost limits: connections, queues"]
    U1 -->|"connection A"| V1
    U1 -->|"connection B"| V2
    U2 -->|"connection C"| V2
    V1 --> Q1["Queue orders.created"]
    V2 --> Q2["Queue billing.inbox"]
    V2 --> Q3["Queue billing.dlq"]
    N["Node limits + channel-per-connection limit"] -.-> V1
    N -.-> V2
```

**Key point:** A connection from `orders_app` into `/billing` counts toward the connection quota of **user `orders_app`** and also toward the connection quota of **vhost `/billing`**. Channels on that connection consume the user's channel quota and are subject to the **per-connection** channel cap. Queues created in `/billing` consume the vhost's queue quota regardless of which user created them.

### Limit Scope Table

| Limit | Calculation Scope | Configuration Name | Is It a Per-User Queue Count Quota? |
| --- | --- | --- | --- |
| **User** connections | Connections opened by the user across all authorized vhosts | `rabbitmqctl set_user_limits ... max-connections` | No |
| **User** channels | Total open channels across **all connections of the user** per current RabbitMQ docs | `rabbitmqctl set_user_limits ... max-channels` | No |
| **Vhost** connections | Total client connections into the vhost from **all users** | `rabbitmqctl set_vhost_limits ... max-connections` | No |
| **Vhost** queues | Total queues created in the vhost, regardless of creator | `rabbitmqctl set_vhost_limits ... max-queues` | **Yes, but per vhost, not per user** |
| Channels **per connection** | AMQP channels multiplexed over that connection | `max_channels_per_connection` (legacy alias: `channel_max`) | No |
| Connections **per node** | Client connections to a single RabbitMQ node | `max_connections` (legacy alias: `connection_max`) | No |
| Channels **per node** | Total channels across all connections on a node | `channel_max_per_node` | No |
| Queues **per cluster** | Total queues across the whole cluster | `cluster_queue_limit` | No |

**Version note:** Current RabbitMQ 4.4 *Per-user Resource Limits* documentation explicitly states that `max-channels` counts **total channels across all connections of a user**. Some older manpage snippets use shorter phrasing ("on a connection") that can mislead. In operations, prioritize the per-user guide for your **exact deployed RabbitMQ version** and test on that version. Never equate per-user channel limits with `max_channels_per_connection`.

## 3. When Is Each Limit Useful?

| Problem | Appropriate Limit | Why |
| --- | --- | --- |
| One service forgets to close TCP connections | User `max-connections` | Stops that user from opening unbounded new connections |
| Multiple services on the same vhost open too many connections | Vhost `max-connections` | Protects the vhost regardless of which user generates load |
| One user opens many channels across many connections | User `max-channels` | Limits channel leaks and RAM/CPU growth |
| One connection opens too many channels | `max_channels_per_connection` | Caps multiplexing per individual connection |
| One tenant creates thousands of temporary queues | Vhost `max-queues` | Blocks new queues beyond the vhost budget |
| Combined tenants overload a node | Node `max_connections` / `channel_max_per_node` | Protects overall node resources |
| Cluster-wide queue count grows unexpectedly | `cluster_queue_limit` | Cluster-level guardrail |
| One queue accumulates too many messages | Policy `max-length` or `max-length-bytes` | That is a **queue length limit**, not a queue count limit |

There is no default `max-queues-per-user` quota analogous to `max-queues` per vhost in this standard command group. To allocate queue budgets per team, give each team **its own vhost** with dedicated vhost quotas and permissions. A `configure` permission regex can restrict resource names a user may create, yet **cannot replace numeric count quotas**.

## 4. Combined Example: Two Thresholds Applying to One Connection

Suppose:

- User `orders_app`: max **3 connections** across authorized vhosts, max **8 total channels**.
- Vhost `limits_lab`: max **2 connections from all users**, max **2 queues**.
- Broker sets `max_channels_per_connection=6`.

| Action | Expected Outcome | Reason |
| --- | --- | --- |
| `orders_app` opens connections 1 and 2 to `limits_lab` | Allowed if node quota remains | User 2/3, vhost 2/2 |
| Another user tries opening connection 3 to `limits_lab` | Rejected | Vhost already has 2 connections |
| `orders_app` opens a connection to **another authorized vhost** | May be allowed | Different vhost has its own budget; user is under 3 |
| `orders_app` already has 8 channels open across connections | Cannot open a 9th channel | Hit user channel quota |
| One connection tries to open a 7th channel | Denied if negotiated cap is 6 | Hit **per-connection** channel cap |
| `limits_lab` already has 2 queues; any user declares a new queue | Rejected | Vhost reached `max-queues=2` |
| Publishing to an existing queue when queue quota is full | Not blocked **solely by `max-queues`** | This limit blocks **creating new queues**, not messages |

This is a conceptual example; exact errors, exceptions, and detection timing depend on protocol/client and broker version. Setting a low quota **does not automatically delete existing queues** or heal an overloaded broker. Do not reduce two quota layers to a simple single `min(...)` across all scenarios: user quotas span multiple vhosts, while vhost quotas sum across all users.

## 5. Preparing a Test Vhost and Account

The examples below assume an administrator runs `rabbitmqctl` with RabbitMQ admin privileges. Practice only on a **lab broker/vhost**—never apply 2-connection/2-queue quotas to production.

### 5.1. Create Lab Resources

```bash
# Run with a RabbitMQ admin account on the lab node.
rabbitmqctl add_vhost limits_lab

# Replace sample password with a private test secret; avoid real passwords
# in terminal history, CI logs, or repositories.
rabbitmqctl add_user quota_lab_user 'LAB_PASSWORD_CHANGE_ME'

# Broad permissions solely for an isolated lab vhost.
# The three regexes are configure, write, and read respectively.
rabbitmqctl set_permissions -p limits_lab quota_lab_user '.*' '.*' '.*'
```

On Windows with `rabbitmqctl.bat`, quoting JSON strings and passwords differs from Bash/PowerShell; subsequent sections present Bash/Linux commands first and then Windows examples.

**Do not add admin tags** to `quota_lab_user`: it is a test user needing only queue declaration and publish/consume rights in `limits_lab`. Managing limits is an admin task, not given to application users.

### 5.2. Distinguishing Permissions from Quotas

A user can authenticate successfully yet lack vhost permissions, yielding `ACCESS_REFUSED` or an authorization error. Conversely, a **fully authorized** user can be denied creating connections/queues due to quotas.

| Aspect | Access Permissions | Resource Limits |
| --- | --- | --- |
| Goal | Who can act on which resources? | At most how many resources can be used? |
| Configuration | `set_permissions -p ...`, topic permissions | `set_user_limits` / `set_vhost_limits` |
| Can both occur together? | Yes | Yes |
| How to inspect | `list_permissions -p limits_lab` | `list_user_limits`, `list_vhost_limits` |
| On error | Check regex/name/vhost | Count connections/channels/queues vs. quota |

Vhosts provide **logical isolation**, not strict physical resource isolation: CPU, RAM, disk, file descriptors, and broker nodes are still shared. For mutually untrusted tenants, quotas and permissions do not replace separate clusters.

## 6. Setting Per-User Quotas with `set_user_limits`

RabbitMQ supports two main per-user limits:

1. `max-connections`: number of connections the user can open.
2. `max-channels`: **total** channels the user can open across their connections (per current docs).

Illustrative command:

```bash
# User allowed max 3 connections and 8 total channels.
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 3, "max-channels": 8}'

# Verify the setting saved by the broker.
rabbitmqctl list_user_limits quota_lab_user
```

When sizing `max-channels`, sum channels used by listeners, publishers, publisher confirms, RPC, administration, and other AMQP tasks. With Spring AMQP, connection factories and listener containers can create/hold multiple channels; setting `max-channels=1` for a multi-consumer service is usually far too low.

### 6.1. Properties Not to Confuse

- If a user has permissions on multiple vhosts, the **same user** shares their user quota. Opening a connection to vhost B can be blocked because the user exhausted their quota on vhost A.
- User `max-channels` is not a **consumer** count limit. A channel may host consumers, publishers, or topology actions; the metric to watch is **open channels**.
- RabbitMQ also negotiates a per-connection channel ceiling, so even with 8 user-quota channels remaining, one connection cannot open 8 channels if `max_channels_per_connection=6`.
- Per-user quotas do not create a per-user queue-count limit. Queue count is governed by vhost quotas.
- Changing quotas **does not increase node capacity** or fix application leaks.

### 6.2. Inspecting and Clearing User Limits

```bash
# Inspect configuration:
rabbitmqctl list_user_limits quota_lab_user

# Clear individual limits applied in the lab.
rabbitmqctl clear_user_limits quota_lab_user max-connections
rabbitmqctl clear_user_limits quota_lab_user max-channels

# Or clear all limits for the lab user:
rabbitmqctl clear_user_limits quota_lab_user all
```

**Do not abuse `0` to "disable" all quotas:** current CLI docs and guides contain phrasing around special user-limit values that is easy to misread. When your intent is to **remove** user limits, use explicit `clear_user_limits` or HTTP `DELETE`. For vhosts, official docs explicitly state `max-connections=0` **blocks new connections** while `-1` represents unlimited.

## 7. Setting Per-Vhost Quotas with `set_vhost_limits`

Per-vhost supports:

- `max-connections`: **total** AMQP client connections into the vhost across all users.
- `max-queues`: **total** queues declared in the vhost, regardless of which user declared them. Not message count, binding count, or consumer count.

```bash
# Max 2 connections and 2 queues in the test vhost.
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 2, "max-queues": 2}'

# Read back active limits.
rabbitmqctl list_vhost_limits -p limits_lab
```

Example: `orders.inbox` and `orders.dlq` already consume the 2-queue budget. When an app tries to declare a new `orders.retry`, the broker can reject it. **Never delete a DLQ holding failed messages** just to free up a slot for a new queue: evaluate quotas/architecture and adjust intentionally.

### 7.1. Clearing or Adjusting Vhost Limits

```bash
# -1 indicates unlimited for each attribute.
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": -1, "max-queues": -1}'

rabbitmqctl list_vhost_limits -p limits_lab
```

With the RabbitMQ Management HTTP API, you can use `DELETE /api/vhost-limits/{vhost}/{name}` to **remove limit definitions**, which is clearer than assigning unlimited values. When changing real quotas, record before/after values, approver, and rollback path.

### 7.2. What Happens When a Vhost Has Multiple Queue Types?

In modern RabbitMQ, classic queues, quorum queues, and streams all count as queue resources in the vhost, each with distinct broker/replication requirements. `max-queues` caps **queue count in the vhost**, not memory/disk/retention of an individual queue. A quorum queue with multiple replicas is still **one logical queue** in the namespace even though it consumes resources across multiple nodes.

Never treat auto-named or temporary queues as exempt from quotas. RPC apps creating an exclusive callback queue for **every request** can hit queue limits rapidly; measure actual queue counts and clean up lifecycles properly, or consider Direct Reply-To when reliability requirements allow.

## 8. Connection, Node, and Cluster Limits — Not to Be Confused with User/Vhost Quotas

Besides identity/vhost quotas, RabbitMQ provides broader protective settings in `rabbitmq.conf`. Current RabbitMQ documentation uses clearer key names:

```ini
# rabbitmq.conf on a lab broker (some changes require node restart).

# Max 32 AMQP 0-9-1 channels per connection.
max_channels_per_connection = 32

# Max 1000 client connections to this node.
max_connections = 1000

# Max 8000 channels on this node.
channel_max_per_node = 8000

# Max 10000 queues across the cluster.
cluster_queue_limit = 10000
```

These are **illustrative values**, not universal recommendations. Choose thresholds based on replicas, consumers, queue topology, memory, file descriptors, CPU, disk, and real benchmarks.

| Key | Scope | Things to Remember |
| --- | --- | --- |
| `max_channels_per_connection` | One AMQP 0-9-1 connection | Client/server negotiate channel max at connect time; legacy alias `channel_max` |
| `max_connections` | RabbitMQ node | Legacy alias `connection_max`; counts total client connections accepted by that node |
| `channel_max_per_node` | RabbitMQ node | Sums channels across multiple connections |
| `cluster_queue_limit` | RabbitMQ cluster | Caps total queues; configure consistently across nodes |
| `vhost_max` | RabbitMQ cluster | Caps vhost count, not queues per vhost |
| `max-length` in policy | **One queue** | Caps message count; does not count queues in a vhost |
| `max-length-bytes` in policy | **One queue** | Caps message body size in a queue; does not limit queue count |

Even though cluster-wide limits are configured in each node's `rabbitmq.conf`, they must be consistent per operational guidelines. Changing some broker limits requires config-update/restart procedures and cluster monitoring; `set_user_limits`/`set_vhost_limits` are separate tools and should not be mistaken for editing `rabbitmq.conf`.

### 8.1. How Is Channel Max Negotiated?

If the broker sets `max_channels_per_connection=32` and the Java Client requests at most 16 channels, the connection uses the **lower** negotiated cap. On the Java Client side:

```java
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setRequestedChannelMax(16); // Requested by Java Client.
```

The client cannot ask for 500 channels to bypass the broker's cap of 32. The negotiated per-connection ceiling and the per-user `max-channels` quota are **two independent layers**. Exceeding the negotiated connection ceiling can **close the connection**; exceeding a user quota can reject/close channels depending on broker version/protocol semantics.

**Never set `max_channels_per_connection=0` just for "convenience"**: in AMQP that means unlimited; a channel leak can grow until the broker runs out of resources.

### 8.2. Queue Count Quota vs. Per-Queue Policy

Example:

```bash
# Limit total queues created in the vhost:
rabbitmqctl set_vhost_limits -p limits_lab '{"max-queues": 100}'

# A separate policy can limit messages held in EACH queue:
rabbitmqctl set_policy -p limits_lab bounded \
  '^task\.' '{"max-length": 10000, "overflow": "reject-publish"}' \
  --apply-to queues
```

These two settings serve different goals:

- `max-queues=100` does not stop a single queue from receiving many messages.
- `max-length=10000` does not limit the vhost to 10,000 queues.
- Queue TTL, message TTL, dead-lettering, and quorum delivery limits are also **per-queue/message** settings, not user/vhost queue count quotas.

Never use `overflow=drop-head` carelessly for critical business events. Policy edits require understanding the queue type and overflow consequences.

## 9. Configuring via RabbitMQ Management HTTP API

For automated RabbitMQ management, you can use the Management HTTP API. The API requires `rabbitmq_management` and appropriate permissions. Examples use environment variables for admin credentials:

```bash
# Replace with real Management API HTTPS URL and admin account.
# Never put passwords in Git, shell history, or CI logs.
export RABBITMQ_API='https://rabbitmq.example.internal:15671'
# RABBITMQ_ADMIN_USER and RABBITMQ_ADMIN_PASS come from a secret store.

# Set user connection limit.
curl --fail-with-body -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -H 'content-type: application/json' \
  -X PUT "$RABBITMQ_API/api/user-limits/quota_lab_user/max-connections" \
  -d '{"value":3}'

# Set user channel limit.
curl --fail-with-body -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -H 'content-type: application/json' \
  -X PUT "$RABBITMQ_API/api/user-limits/quota_lab_user/max-channels" \
  -d '{"value":8}'

# Set vhost queue limit.
curl --fail-with-body -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -H 'content-type: application/json' \
  -X PUT "$RABBITMQ_API/api/vhost-limits/limits_lab/max-queues" \
  -d '{"value":2}'
```

### Reading and Clearing Limits via HTTP API

```bash
# Read all user/vhost limits:
curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  "$RABBITMQ_API/api/user-limits/quota_lab_user"

curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  "$RABBITMQ_API/api/vhost-limits/limits_lab"

# Clear two tested limits:
curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -X DELETE "$RABBITMQ_API/api/user-limits/quota_lab_user/max-channels"

curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -X DELETE "$RABBITMQ_API/api/vhost-limits/limits_lab/max-queues"
```

If a vhost has a special name such as `/`, it must be **URL-encoded** as `%2F` in the HTTP API, e.g., `GET /api/vhost-limits/%2F`. By contrast, `rabbitmqctl -p /` takes the vhost name directly in the shell.

**Avoid keeping admin passwords in shell history:** `curl -u` with expanded credentials can also expose secrets in process lists on some systems. In production, use tightly permissioned secret files/configs, short-lived credentials, or appropriate secure authentication, avoiding `-v`/debug output. Call APIs only over trusted TLS.

### 9.1. Linux/Bash and Windows Quoting

When invoking `rabbitmqctl` directly, JSON must survive shell quoting intact. In **Bash**:

```bash
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 3, "max-channels": 8}'
```

For `rabbitmqctl.bat` called from **Windows PowerShell**, RabbitMQ docs illustrate Windows JSON escaping:

```powershell
rabbitmqctl.bat set_user_limits quota_lab_user "{""max-connections"": 3, ""max-channels"": 8}"
rabbitmqctl.bat set_vhost_limits -p limits_lab "{""max-connections"": 2, ""max-queues"": 2}"
```

Passing JSON from PowerShell to `.bat` can behave differently across `cmd.exe` or PowerShell versions; if JSON parsing fails, use `rabbitmqadmin` or the HTTP API to bypass shell quoting. **Always read limits back after every change.**

## 10. Inspecting Quotas via Broker Observation Commands

Before writing Java tests, capture a snapshot of current state on the lab broker:

```bash
# Limit configurations:
rabbitmqctl list_user_limits quota_lab_user
rabbitmqctl list_vhost_limits -p limits_lab

# Open connections and channel counts per connection:
rabbitmqctl list_connections name user vhost channels channel_max

# Open channels: owner, vhost, and connection:
rabbitmqctl list_channels name user vhost connection

# Queues in the test vhost:
rabbitmqctl list_queues -p limits_lab name durable

# Permissions for the test vhost:
rabbitmqctl list_permissions -p limits_lab
```

Observe in the **RabbitMQ Management UI**:

- **Connections**: inspect user, vhost, client name, state, and channel count; spot connection churn/leaks.
- **Channels**: inspect channel count, user, and associated consumers/publishers; detect continuously opening channels.
- **Queues and Streams**: inspect queue count, queue types, and forgotten temporary queues.
- **Overview/metrics**: total connections/channels/queues, resource pressure, file descriptors, and resource alarms.

**Do not rely on single-node counts when quotas apply across a cluster.** Applications may open connections to multiple nodes. Combine management metrics and CLI at the right scope; verify broker version and differences between global and per-node columns.

### 10.1. Why Is There No Single Metric Saying "Quota Almost Full"?

For instance, a user might be at 2/3 connections while the vhost is already at 2/2 connections; the user will still be blocked from opening a connection to that vhost. Conversely, vhost connections may be low while the node has hit `max_connections`. Therefore, dashboards must compare **current usage against limits at every scope**.

Some limits govern only new creations; lowering a quota on a running system should not be expected to automatically terminate existing connections or delete existing queues. To reduce active usage, follow an explicit operational procedure and confirm impact before closing clients or deleting resources.

## 11. Sizing Quotas Based on Application Configuration

Suppose a Spring Boot service runs **4 replicas**, and each replica:

- Maintains one primary connection serving listeners and publishers.
- May open a separate publisher connection if producer/consumer connection separation is enabled.
- Runs 6 concurrent consumers at peak.
- Uses additional channels for publishing, publisher confirms, RPC, or topology operations.

Initial budget estimate:

```text
connection_budget ≈ replicas × connections_per_replica + headroom

channel_budget ≈ replicas ×
  (consumer_channels + peak_publisher_channels + other_channels)
  + headroom

queue_budget(vhost) =
  business_queues + DLQs + retry_queues + temporary_queues + headroom
```

These formulas are **budgeting estimates**, not guarantees of exact connection/channel counts opened by a framework. Illustrative example:

| Component | Estimate |
| --- | ---: |
| Replicas | 4 |
| Connections/replica | 2 |
| Baseline total connections | 8 |
| Consumer channels/replica | 6 |
| Publisher/other channels/replica | 5 |
| Baseline total channels | 44 |
| Example channel headroom | 30% |
| Preliminary channel budget | Around 58 |

If multiple services **share a user**, user `max-channels` must sum across all of them. If multiple users **share a vhost**, vhost `max-connections`/`max-queues` must include all of them. Size quotas for reasonable peaks with headroom for rolling deployments, scale-outs, reconnect storms, and maintenance.

### 11.1. How Spring AMQP `CachingConnectionFactory` Affects Quotas

With the Spring Boot AMQP starter, `CachingConnectionFactory` reuses connections and channels:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: limits_lab
    # Supply username/password via secret/env; never hard-code in Git.
    cache:
      connection:
        mode: channel
      channel:
        size: 16
        checkout-timeout: 3s
    listener:
      simple:
        concurrency: 3
        max-concurrency: 6
        prefetch: 20
```

Two critical points:

1. With `channelCheckoutTimeout=0` (a common default), `channelCacheSize` **only limits the number of idle cached channels**, not a hard cap on active open channels. Under load spikes, Spring can open more channels than cache size until the broker blocks it.
2. When `channelCheckoutTimeout > 0`, `channelCacheSize` becomes a limit on channels leased **per connection**; once exhausted, threads wait and may hit `AmqpTimeoutException`. This is an application-side limit, **not a replacement for broker quotas**.

Depending on configuration, `RabbitTemplate` may use a separate publisher connection while `@RabbitListener` holds channels long-term. If user `max-channels=8` while running 6 listener consumers plus concurrent publishers, quota exhaustion is easy; measure open channel counts directly. Low broker quotas do not fix channel leaks, and a large cache size does not grant permission to exceed broker quotas.

### 11.2. Planning Queue Counts by Topology

Do not count only main business queues:

- Each consumer group receiving an independent copy of events generally needs its own queue.
- Retry queues, delayed queues, and DLQs also consume the vhost's queue budget.
- Dynamically created RPC callback queues can spike queue counts quickly.
- Quorum queues replicate data and require more CPU/disk than simple classic queues; **counting queues alone is insufficient for node capacity planning**.
- Never create a new queue per customer/request when routing keys/headers and stable queues suffice.

If an app needs 50 business queues, 50 DLQs, 50 retry queues, and 10 auxiliary queues, `max-queues=100` will fail even though there are only 50 main business queues.

## 12. How Clients and the Broker React When Quotas Are Exceeded

Not every quota triggers the same exception type. Some fail during **connection establishment**, some when **opening a channel**, and some when **declaring a queue**. An operation can trigger an asynchronous AMQP error so the channel/connection reports closure slightly later.

| Over-Limit Action | Limit Tier | Typical Symptom | Action Needed |
| --- | --- | --- | --- |
| Opening 4th connection for user capped at 3 | User `max-connections` | Connection setup fails or rejected by broker | Check user, vhost, quota, and actual connections |
| Opening 3rd connection into vhost capped at 2 | Vhost `max-connections` | Connection rejected even though user has quota left | Count connections from **all users** in that vhost |
| Opening another channel when user is at `max-channels` | User `max-channels` | Broker rejects new channel or closes channel/connection per version semantics | Check channel count across all user connections |
| Opening channel above negotiated `channel_max` | Per-connection | Protocol-level exception, may close connection | Reduce channel pool/concurrency or raise cap cleanly |
| Declaring 3rd queue when vhost `max-queues=2` | Vhost `max-queues` | Queue declaration rejected, may close channel | Do not retry infinitely; inspect existing queues and quota |
| Node hits node-wide connection/channel cap | Node limit | Clients fail even with user/vhost quota remaining | Check node/cluster status instead of raising just user quota |

**Do not hard-code expectations for a single AMQP/Java exception across all limits and RabbitMQ versions.** The Java Client may receive `IOException`, `ShutdownSignalException`, or a shutdown callback after a broker error; Spring AMQP may wrap errors in `AmqpIOException`/`AmqpConnectException`. Rely on **broker logs**, shutdown reasons, and the exact operation attempted to diagnose accurately.

### 12.1. Connection Quotas and Reconnect Storms

When multiple replicas lose connections simultaneously, apps try to reconnect. If user/vhost quotas are tighter than the connections needed once replicas recover, some replicas fail repeatedly. Use **bounded retries with backoff + jitter**, maintain long-lived connections, and minimize connection churn—never just shrink reconnect intervals to a few milliseconds.

Quotas prevent resource explosions, yet setting them too tight can trigger self-inflicted outages during rolling deployments or failovers. Account for old and new replicas coexisting during rollouts.

### 12.2. Channel Quotas and Channel Lifecycle

If an application opens a channel per publish and forgets to close it, raising `max-channels` merely **delays** failure instead of fixing the leak. Best practices:

- Reuse a long-lived connection rather than creating a connection per message.
- Manage channel lifecycles clearly, and never share a native `Channel` carelessly across concurrent threads.
- With Spring AMQP, let `RabbitTemplate` and listener containers manage channels; never manually close container-owned channels.
- Monitor **channel open/close rates**, idle/busy channel counts, and shutdown logs.

### 12.3. Queue Quotas and Topology Declaration

Spring Boot's `RabbitAdmin` may auto-declare exchanges, queues, and bindings on connect. If the vhost queue quota is full, declaration fails and leaves the application unable to function properly even though the connection succeeded.

Verify queue names, queue types, current queue count, `configure` permissions, and vhost state. Avoid infinite bootstrap retry loops and never delete production queues holding data to bypass quotas. Before raising `max-queues`, check memory/disk/cluster capacity and investigate why queue counts grew unusually.

## 13. Java Client: Verifying Quotas with Two Connections

The snippet below uses only the RabbitMQ Java Client, without Spring. It proves that one user can open channels across multiple connections and that exceeding limits triggers failures.

**Prerequisites:** Prepare the lab vhost/user; user has `max-connections=3`, `max-channels=8`; vhost has `max-connections=2` and the broker allows at least 4 channels/connection. Queue tests later are separate scenarios.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.ArrayList;
import java.util.List;

public final class QuotaChannelProbe {

    public static void main(String[] args) throws Exception {
        // Example URI: amqp://quota_lab_user:<password>@localhost:5672/limits_lab
        // Set LAB_AMQP_URI in test environment/secret store;
        // never put real credentials into source.
        String uri = System.getenv("LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("LAB_AMQP_URI is required");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection1 = factory.newConnection("quota-probe-1");
             Connection connection2 = factory.newConnection("quota-probe-2")) {

            List<Channel> opened = new ArrayList<>();
            connection1.addShutdownListener(
                    reason -> System.err.println("conn1 shutdown: " + reason));
            connection2.addShutdownListener(
                    reason -> System.err.println("conn2 shutdown: " + reason));

            // 4 channels on the first connection.
            for (int i = 0; i < 4; i++) {
                Channel ch = connection1.createChannel();
                if (ch == null) {
                    throw new IllegalStateException("No channel ID available");
                }
                opened.add(ch);
            }

            // 4 channels on the second connection -> 8 user channels total.
            for (int i = 0; i < 4; i++) {
                Channel ch = connection2.createChannel();
                if (ch == null) {
                    throw new IllegalStateException("No channel ID available");
                }
                opened.add(ch);
            }

            System.out.println("Requested 8 channels across 2 connections");

            // Exceed user quota; error outcome may be asynchronous.
            try {
                Channel extra = connection2.createChannel();
                if (extra == null) {
                    System.out.println("Ninth channel unavailable");
                } else {
                    extra.addShutdownListener(reason ->
                            System.err.println("extra shutdown: " + reason));
                    System.out.println("Ninth open attempted; inspect broker logs");
                }
            } catch (Exception expectedInQuotaLab) {
                System.out.println("Over-limit attempt: " +
                        expectedInQuotaLab.getClass().getSimpleName());
            }

            // Keep resources open while observing in debugger/logs.
            // Do not rely solely on catching an exception as the only assertion.
        }
    }
}
```

**Note:** `createChannel()` may return before the broker delivers an asynchronous error; do not test with only a single `assertThrows(...)`. Check whether the broker accepted the channel, shutdown listeners, logs, `rabbitmqctl list_channels`, and before/after connection counts. Even if a broker error closes the connection, `try-with-resources` ensures resources are released.

Do not use the same `Channel` from multiple worker threads to create races; the goal of this lab is counting quotas, not testing thread safety.

### 13.1. Testing Vhost Connection Quota Separately

While `connection1` and `connection2` are open to `limits_lab`, open a third connection to the same vhost with the same user or another authorized user:

```java
// Add while the two previous connections are still open.
try (Connection third = factory.newConnection("quota-probe-3")) {
    System.out.println("Third connection open attempt; inspect status");
} catch (Exception expectedInQuotaLab) {
    System.out.println("Third connection rejected: " +
            expectedInQuotaLab.getClass().getSimpleName());
}
```

Because the vhost already has `max-connections=2`, the third connection **is not permitted to operate normally** under the configured quota. If the test shows no error, verify the vhost in the URI, confirm the first two connections are actually open (not already closed by the broker), and check that the quota was applied.

In labs, change **only one limit per test case**, avoiding false conclusions that a user quota blocked you when the vhost quota was actually reached.

## 14. Practice: Verifying Each Quota in a Controlled Way

### Preparation

1. Use a test broker with `rabbitmq_management` or run a standalone RabbitMQ container; never touch production clusters.
2. Create `limits_lab` and user `quota_lab_user`, granting permissions on the exact vhost.
3. Read all existing limits via `list_user_limits`/`list_vhost_limits`.
4. Ensure the test vhost **contains no important data queues**. Never set tight limits in a shared vhost.
5. Keep an admin CLI session ready to clear quotas so test apps aren't locked out.

### Lab A — User Connection Limit

```bash
# On test broker:
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 2, "max-channels": 16}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 10, "max-queues": 20}'
```

Open connections 1, 2, and 3 using the lab user to `limits_lab`. **Expected:** First two succeed if no other limit interferes; third is rejected. Close the first connection and retry: a slot should become available. If it still fails, check broker logs, connection cleanup delay, and other limits.

### Lab B — Vhost Connection Limit

```bash
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 10, "max-channels": 32}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 2, "max-queues": 20}'
```

Open two connections into `limits_lab`. Using a **different** authorized user on the same vhost, try a third connection: **still blocked**, proving the quota **sums across all users in the vhost**. If you lack a second user, you can test with the same user, though that less clearly demonstrates per-vhost scope.

### Lab C — User Channel Limit

```bash
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 3, "max-channels": 8}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 2, "max-queues": 20}'
```

Run `QuotaChannelProbe`: two connections, four channels each; attempt opening a ninth channel. Observe via Management UI or `rabbitmqctl list_channels name user vhost connection`. To separately test the per-connection cap, set a small `max_channels_per_connection` on the lab broker **after accounting for a restart**, and observe the distinct error for negotiated channel max.

### Lab D — Vhost Queue Count Limit

```bash
# Close connections/channels from labs A–C before testing queues.
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 5, "max-channels": 32}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 5, "max-queues": 2}'

# Ensure the vhost currently has fewer than 2 queues.
rabbitmqctl list_queues -p limits_lab name durable
```

With a Java `Channel` over the **lab connection**, try in order:

```java
channel.queueDeclare("lab.quota.q1", false, false, false, null);
channel.queueDeclare("lab.quota.q2", false, false, false, null);

// Expected rejection once two queues already exist:
channel.queueDeclare("lab.quota.q3", false, false, false, null);
```

If the third queue is rejected and the broker closes the channel, **do not reuse that closed channel** to delete queues. Open a new channel after verifying the connection is valid, or use the Management UI/CLI with admin permissions to clean up **only those two lab queues**. Never delete queues belonging to other applications.

**Expected:** `max-queues=2` blocks **creating new queues**, not publishing to existing `lab.quota.q1`. Declaring an existing queue name with matching properties **does not create a new queue**; if properties differ, `PRECONDITION_FAILED` occurs independently of quotas.

### Lab E — Clear Quotas and Recover

```bash
# Lab user:
rabbitmqctl clear_user_limits quota_lab_user all

# Clear lab vhost limits:
rabbitmqctl clear_vhost_limits -p limits_lab

# Verify limits are removed:
rabbitmqctl list_user_limits quota_lab_user
rabbitmqctl list_vhost_limits -p limits_lab
```

`clear_vhost_limits -p limits_lab` clears the vhost's limit configuration per current RabbitMQ CLI docs. Deleting the lab user/vhost is a separate action that deletes test resources; **only delete when certain no data needs to be kept**.

### Completion Criteria

- Actual evidence/screenshots of user connection and channel quotas.
- Evidence that vhost connection quota applies across **all users**.
- Evidence that vhost `max-queues` blocks new queues without blocking new messages to existing queues.
- Read back quotas and documented recovery steps; no resource leaks left in lab.
- Can explain which errors stem from permissions, which from quotas, and which from negotiated channel max.

## 15. Troubleshooting: Distinguishing Quotas, Permissions, and Other Failures

When an app reports connection or channel errors, never immediately raise all quotas. These cases have different root causes:

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `ACCESS_REFUSED` opening vhost/queue | Insufficient user permissions, wrong vhost, wrong credentials | `list_permissions -p ...`, auth logs, vhost in URI |
| New connections fail while old connections stay up | User/vhost/node connection limit or network | `list_user_limits`, `list_vhost_limits`, `list_connections`, broker logs |
| User A cannot connect to vhost X, can connect to vhost Y | Vhost X hit its connection quota | Total connections from **all users** into X |
| Opening a new channel fails on a connection | Negotiated channel max or user/node quota | `list_connections ... channels channel_max` and `list_channels` |
| Connection closed after channel max error | Per-connection channel ceiling exceeded | Negotiated `channel_max`, channel-opening logic, broker logs |
| Nth `queueDeclare` rejected | Vhost `max-queues` or missing `configure` permission | `list_vhost_limits`, queue list, shutdown reason |
| `queueDeclare` fails with `406 PRECONDITION_FAILED` | Queue exists with incompatible arguments/durable/type | Actual queue properties; do not blame quotas |
| Many `amq.gen-...` queues exist | App creates temporary queues; RPC callbacks or subscriber lifecycle | Who owns the connection, exclusive/auto-delete, consider Direct Reply-To |
| Channel count spikes as Spring listeners scale | Higher consumer concurrency/publisher parallelism | `@RabbitListener` config, `CachingConnectionFactory` metrics |
| Quorum queues consume heavy resources despite low queue count | Replication, disk I/O, backlog, leader/follower load | Per-queue/node metrics, not just `max-queues` |
| Slow consumers and growing `messages_ready` | Slow handler, prefetch, slow downstream, or resource alarms | Rates, unacked, disk/memory alarms, retries; do not blindly raise quotas |

### Diagnostic Steps in Order

1. **Pinpoint failure stage:** connection handshake, channel open, queue declaration, publish, or consume?
2. **Confirm identity:** user, vhost, RabbitMQ node, protocol, and timestamp of error.
3. **Inspect active quotas:** `list_user_limits`, `list_vhost_limits`; if needed, node config `rabbitmq.conf`.
4. **Count resources:** connections per user/vhost, channels per user/connection, queues per vhost.
5. **Read logs:** identify authorization failure, resource limit, protocol exception, resource alarm, or network failure.
6. **Fix the root cause:** plug leaks, curb dynamic creation, tune application pooling, or raise quotas deliberately.
7. **Re-verify:** new connections succeed, queue headroom covers DLQs/retries, channel churn drops, and other services stay healthy.

**Note:** A permission or topology error cannot be fixed by raising quotas. Likewise, raising quotas does not add file descriptors, disk, or CPU to an overloaded node.

## 16. Operations and Security Checklist

### Before Setting Quotas

- Identify all services/users/vhosts sharing the RabbitMQ cluster.
- Measure **peak concurrent connections**, **channels**, **queue counts**, and queue depths, adding headroom for deployments/failovers.
- Separate test, staging, and production into proper vhosts; never treat vhosts as absolute physical isolation boundaries.
- Account for DLQs, retry queues, callback queues, and framework-created dynamic queues.
- Document who administers quotas, who holds topology `configure` permissions, and which services limits can affect.

### During Rollout

- Apply quotas during low-traffic windows with a rollback plan ready.
- Verify commands against your exact RabbitMQ version and validate JSON/shell quoting.
- Read back limits after every change, recording timestamps and prior configuration.
- Never store admin passwords in source, shell history, CI logs, or messages.
- Never set `max-queues` too low while a broker still needs to bootstrap/redeclare many queues.
- Alert early before usage hits thresholds; monitor connection/channel churn, resource alarms, and queue growth.

### During Incidents

- Never delete queues holding messages to free quota without a backup/migration plan.
- Never raise `max-connections` indefinitely when there is an active connection leak.
- Never enable reconnect/declaration retries without backoff, which compounds broker overload.
- Never assume the broker lost messages merely because listeners cannot connect; check queues, deliveries, acknowledgements, and DLQs.
- Never equate queue count quotas with TTL or `max-length` policies; these two limit tiers protect different things.

### 16.1. Provisioning Vhost Groups with Default Limits

When managing many dynamically created vhosts, RabbitMQ supports default limit patterns by vhost name in `rabbitmq.conf`:

```ini
# Illustrative only; use after reading docs for your exact broker version.
default_limits.vhosts.1.pattern = ^tenant_
default_limits.vhosts.1.max_connections = 20
default_limits.vhosts.1.max_queues = 200

# Fallback pattern for remaining vhosts:
default_limits.vhosts.2.pattern = .*
default_limits.vhosts.2.max_connections = 50
default_limits.vhosts.2.max_queues = 500
```

This is a **pattern-based pre-provisioning default**, and does not replace checking explicit limits on existing vhosts. If patterns overlap, verify precedence rules for your RabbitMQ version instead of assuming "top line always wins" unverified. In production governance, store templates under version control with change approval.

### 16.2. Limits Are Guardrails, Not Absolute Safety Guarantees

A vhost with only 20 queues can still consume huge disk space if queues hold massive backlogs. A user with only a few connections can still publish huge data volumes. Combine controls:

| Control Group | Goal |
| --- | --- |
| User/vhost quotas | Block creating excessive connections/channels/queues |
| Permissions/TLS | Restrict who can connect and which resources they can touch |
| Queue policies/TTL/DLX | Govern retention, backlogs, and error paths |
| Resource alarms/flow control | Protect nodes under RAM/disk pressure |
| Metrics and alerting | Catch misconfigurations, leaks, capacity gaps, and abnormal growth |
| True cluster isolation | Serve mutually untrusted tenants requiring strong isolation |

## 17. Self-Check Questions

1. A user connects to two vhosts: does user `max-connections` apply separately per vhost?
2. Does vhost `max-connections=10` mean each user gets up to 10 connections in that vhost?
3. How does user `max-channels` differ in scope from `max_channels_per_connection`?
4. Why can a user with remaining channel quota still be denied opening a new channel on a connection?
5. To limit **how many queues can be created in a vhost**, which key do you use?
6. Is there a **per-user** queue count command like `set_user_limits ... max-queues` in the limit group presented here?
7. How many slots out of `max-queues` does one queue with a DLQ and two separate retry queues consume?
8. Why doesn't `max-queues=2` mean a queue accepts at most two messages?
9. How does queue policy `max-length=10000` differ from vhost `max-queues=10000`?
10. Which command reads user limits? Which command reads vhost limits?
11. When **removing** user limits, why is `clear_user_limits` clearer than choosing `0`?
12. What effect does vhost `max-connections=0` have on opening new connections?
13. Is Spring `channelCacheSize=16` always a hard limit of 16 channels?
14. Why can an RPC service creating a callback queue per request hit `max-queues`?
15. An application throws `406 PRECONDITION_FAILED` on queue declare: is it definitely hitting the queue quota?
16. Why should connections/channels be measured across the entire cluster rather than on a single node or connection?
17. If a broker node hits a memory alarm, will increasing user `max-channels` solve the problem?
18. Propose preliminary quotas for a 4-replica service, where each replica uses 2 connections and 6 consumers, with headroom for rolling updates.

## References

- [RabbitMQ — Per-user Resource Limits](https://www.rabbitmq.com/docs/user-limits): `max-connections`, `max-channels`, per-user channel totals, set/list/clear commands, and HTTP API.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): vhost namespaces, `max-connections`/`max-queues` limits, soft isolation, and pattern-based defaults.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): per-connection, per-node, per-cluster limits, queue policies, and configuration aliases.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel max negotiation, channel resources, channel churn, and observation.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifecycle, AMQP channel multiplexing, resource usage, and best practices.
- [RabbitMQ — rabbitmqctl manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): syntax for `set_user_limits`, `list_user_limits`, `set_vhost_limits`, `list_vhost_limits`, `clear_vhost_limits`.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/user-limits`, `/api/vhost-limits`, and GET/PUT/DELETE operations.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): distinguishing queue length/overflow policies from queue-count quotas.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel cache, and checkout timeout.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): client, listener, and connection factory configuration.

**Key takeaway:** User and vhost `max-connections` quotas have **different scopes**, user `max-channels` is not the **per-connection** channel cap, and `max-queues` caps **total queues in a vhost** rather than message counts. Manage each layer individually, read back settings after changes, monitor actual usage, and verify your quota-removal plan before production rollout.
