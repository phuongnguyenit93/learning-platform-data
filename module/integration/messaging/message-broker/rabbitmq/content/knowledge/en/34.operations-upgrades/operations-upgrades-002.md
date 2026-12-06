# Inventorying Connections, Channels, Consumers, and Unused Resources in RabbitMQ

## Lesson Objectives

RabbitMQ can run stably for months while still accumulating **connections, channels, consumers, queues, exchanges, bindings, policies, or runtime parameters** that no longer match the current system. Forgotten resources increase memory, file descriptor, metadata, telemetry, and storage overhead. Conversely, mistakenly deleting a queue that appears unused can discard business backlog, lose dead-letter messages, or break a batch job that only runs weekly.

This lesson belongs to the **Operations and Upgrades** chapter of the RabbitMQ module. The context is an asynchronous messaging system featuring exchanges, queues, bindings, routing, Java/Spring AMQP publishers, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, security, and clustering.

After this lesson, you will be able to:

1. Build an **inventory by node, virtual host, application, and owner** for connections, channels, consumers, queues, and related resources.
2. Use **RabbitMQ CLI, Management UI/HTTP API, and Prometheus** to measure counts, states, activity, and churn without mistaking a snapshot for history.
3. Identify signs of **connection/channel leaks**, missing consumers, abandoned backlog, and apparently unused resources.
4. Distinguish **genuinely redundant** resources from standby queues, DLQs/retry queues, reply queues, durable subscriptions, federation/shovel links, streams, or scheduled jobs.
5. Follow the **owner review → candidate tagging → observation → controlled change → verification → ticket closure** workflow, avoiding automated deletion based on a single metric.
6. Reduce inventory drift in Java/Spring AMQP through connection naming, connection/channel reuse, topology ownership, and lifecycle cleanup.

> **Version note:** Commands and APIs are illustrated according to RabbitMQ 4.x documentation (referencing 4.4). CLI/API fields, metrics, and plugins may vary by version, queue type, or protocol. Examples assume appropriate operational permissions; **no deletion commands need to be executed while studying**. This step focuses on safe inventory and maintenance and does not replace production change management procedures.

## 1. Why conduct periodic inventories?

```text
                       Application / client fleet
               +---------------------------------+
               | orders-api   billing-worker     |
               | cron job     web gateway        |
               | RPC client   MQTT/STOMP device  |
               +---------------------------------+
                      | TCP/TLS connections
                      v
                  RabbitMQ cluster
           +---------------+----------------+
           | Node A        | Node B         | Node C
           | connections   | connections    | connections
           | channels      | channels       | channels
           +---------------+----------------+
                     | RabbitMQ vhosts
                +----+------------------+
                | orders-prod           |
                | Exchange -> Bindings  |
                | Queue -> Consumers    |
                | Retry / DLQ / RPC     |
                +-----------------------+
                     |
               Inventory / reconciliation
                     |
              owner + evidence + risk
                     |
             KEEP / INVESTIGATE / RETIRE
```

A good inventory answers four distinct questions:

| Question | Required data | If skipped |
| --- | --- | --- |
| **What resources currently exist?** | Node, vhost, connection, channel, consumer, topology, runtime parameters | Easy to miss queues/connections on other nodes or vhosts |
| **Who owns and uses them?** | Service, pod/host, account, connection name, deployment, data owner | Easy to delete a business queue that simply had no consumer at snapshot time |
| **How are the resources behaving?** | Windowed rates, queue depth/bytes, redelivery, churn history, last deployment | Easy to mistake a valid idle connection for a leak or a scheduled queue for an orphan |
| **Can they be safely retired?** | Data retention policy, queue type, bindings, publishers, DLQ/replay, approvals | Accidental message deletion or broken routing and SLOs |

**Zero consumers** does not mean a **queue is unused**. A durable queue may intentionally retain messages while consumers are offline, support replay, serve error investigation, or be read by a scheduled batch processor. Similarly, a `running` connection with low traffic may be a standby connection pool, and a channel without consumers may be publishing.

### 1.1. Scope must include resources not directly visible from the application

- AMQP 0-9-1 connections and channels.
- Consumer registrations (`basic.consume`), prefetch, and manual/auto ack.
- Queues: classic, quorum, streams; ready, unacked, bytes, and replica state.
- Exchanges and bindings, including DLX, alternate exchanges, and exchange-to-exchange bindings.
- Temporary/exclusive/auto-delete queues, RPC reply queues, and plugin-created queues.
- Vhosts, users, permissions, policies, operator policies, and runtime parameters.
- Federation upstreams/links, shovels, and stream protocol clients if plugins are used.
- Jobs outside RabbitMQ: publisher outboxes, consumer deployments, cron jobs, service discovery, IaC, and alerting.

Inventory records must be **snapshots stamped with time, cluster, node/vhost, and version**; never record "inventoried" without knowing when and on which system.

## 2. Choosing the right inventory unit: node, vhost, cluster, and protocol

| Object | Proper scope | Common pitfalls |
| --- | --- | --- |
| **TCP connection** | A connection terminates at **one RabbitMQ node**, belonging to one vhost/user/protocol | Inspecting only node A misses connections attached to B/C |
| **Channel** | Belongs to **one AMQP connection**; multiple channels per connection | Do not infer channel counts from message totals; channel count scales with concurrency |
| **Consumer registration** | Subscription on a queue over a channel/vhost | Zero consumers in a point-in-time snapshot does not prove long-term disuse |
| **Queue/exchange/binding** | Metadata scoped to **one vhost** in the cluster | A string-matching queue name in another vhost is a separate resource |
| **Quorum replica / stream replica** | Dedicated replica set placed across multiple nodes | A queue may have its leader on A and replicas on B/C; never call followers junk queues |
| **Policy, users, permissions** | Vhost/cluster depending on configuration type | A regex policy may still govern resources even if nothing appears to reference it directly |
| **Management HTTP API** | Aggregates across cluster nodes when plugins/connections are healthy | Unlike `rabbitmqctl list_connections`, which inspects only the target node |
| **Stream, MQTT, STOMP** | Protocol/plugin-specific; pair with appropriate Management/API endpoints | AMQP CLI tools may not list all non-AMQP connections |

**Specifically:** `rabbitmqctl list_connections` mainly lists TCP AMQP connections **on the queried node**; Management `GET /api/connections` can include non-AMQP connections, though some AMQP fields do not apply. The Stream protocol exposes dedicated Management endpoints when its corresponding plugin is enabled.

### 2.1. Multi-node inventory order

In a three-node cluster `rabbit@rmq-a`, `rabbit@rmq-b`, `rabbit@rmq-c`:

1. Check cluster status and running nodes.
2. Capture connection/channel snapshots **per node**, never using one node as a proxy for all.
3. Query consumers/queues per vhost using the appropriate API/CLI.
4. Correlate owners via client-provided connection name, user, peer host, pod metadata, and deployment.
5. Collect Prometheus metrics from **all three nodes** to analyze history and recent node restarts.
6. Check plugin-specific connections if using MQTT/STOMP/Stream/Federation/Shovel.

Do not begin cleanup while the cluster has a network partition, offline nodes, or incomplete API responses: the inventory may be **incomplete**.

## 3. Inventorying connections: who connects to which node?

### 3.1. Key fields to collect

| Field | Why it matters |
| --- | --- |
| `name` | Connection identifier reported by the broker, usually TCP host/port pair; used to look up a specific connection |
| `user`, `vhost` | Authentication identity and permission scope for owner matching |
| `peer_host`, `peer_port` | IP/host of application or proxy; insufficient alone to identify owner behind NAT |
| `host`, `port` | RabbitMQ node listener address |
| `state` | `running`, `flow`, `blocking`, `blocked`, `closing`, etc. |
| `channels` | Number of AMQP channels on the connection |
| `connected_at` | Connection timestamp; helps distinguish long-lived connections from recent reconnects |
| `ssl`, `ssl_protocol` | Verifies client TLS usage where applicable |
| `client_properties` | Client metadata that may hold application-set `connection_name` for service mapping; filter secrets |
| Receive/send counters | Cumulative throughput; take deltas over time to compute rates |

**A connection in `running` state does not prove business events are still being processed.** A producer may be idle on a schedule; a consumer may hold an open connection without registering a consumer on the queue.

### 3.2. Read-only CLI checks per node

```bash
# Check cluster health before taking snapshots
rabbitmqctl -n rabbit@rmq-a cluster_status

# Snapshot AMQP TCP connections on node A
rabbitmqctl -n rabbit@rmq-a list_connections \
  name user vhost peer_host peer_port state channels connected_at ssl

# Nodes B and C must also be inspected
rabbitmqctl -n rabbit@rmq-b list_connections \
  name user vhost peer_host state channels

rabbitmqctl -n rabbit@rmq-c list_connections \
  name user vhost peer_host state channels

# Example check for connections holding many channels
rabbitmqctl -n rabbit@rmq-a list_connections name channels
```

These commands are **read-only**; they require matching Erlang cookie/CLI authentication and permissions to reach the target node. Never run commands without `-n` assuming the entire cluster has been inventoried: that typically queries only the local/default target.

Simplified example output:

```text
name                                  user            vhost         state   channels
10.0.3.12:54321 -> 10.0.1.5:5672   orders_app      orders-prod   running 8
10.0.3.13:54322 -> 10.0.1.5:5672   billing_app     orders-prod   running 4
10.0.3.14:54323 -> 10.0.1.5:5672   old_rpc         orders-prod   running 120
```

The `name` values above are **TCP connection addresses**, not a custom name like `orders-api/instance-3`. Application-set names typically reside in metadata such as `client_properties.connection_name` and appear in the Management UI/server logs. Combine that field with user/peer host and pod/container metadata to determine the owner; never assume a NAT IP maps to a single service. If inspecting `client_properties` via CLI, check for sensitive content before saving or sharing output.

### 3.3. Connection names help observability, not security identity

RabbitMQ Java Client can set a client-provided connection name:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rmq.internal");
factory.setVirtualHost("orders-prod");
factory.setUsername("orders_app");
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

Connection connection = factory.newConnection(
    "orders-api/publisher/instance-3");
```

This is a connection lifecycle snippet, not a complete program; production requires try/finally/shutdown, TLS, and multi-node failover. The connection name is strictly for observability; **never use it for authentication or authorization**, and never embed tokens, customer names, or passwords in it.

With Spring AMQP, configure connection naming via `CachingConnectionFactory`/`ConnectionNameStrategy` depending on version, and include service name/instance/role in monitoring metadata.

## 4. Inventorying channels: detecting churn and long-held channels

### 4.1. Channels belong to a connection

One AMQP connection can open multiple logical channels; each channel maintains state for publisher confirms, consumers, unacknowledged deliveries, prefetch, and transactions. Opening/closing channels still incurs overhead despite being cheaper than TCP connections.

Useful fields to inspect:

- `connection` and `number`: parent connection and channel ID within that connection.
- `user`, `vhost`: scope and authorization.
- `consumer_count`: how many consumers use the channel.
- `messages_unacknowledged`: deliveries not yet acknowledged to the broker.
- `messages_unconfirmed`: pending publisher confirms.
- `prefetch_count`: configured in-flight delivery limit.
- `confirm` or `transactional`: channel mode.

### 4.2. CLI channel inventory per node

```bash
rabbitmqctl -n rabbit@rmq-a list_channels \
  connection number user vhost consumer_count \
  messages_unacknowledged messages_unconfirmed prefetch_count confirm

rabbitmqctl -n rabbit@rmq-b list_channels \
  connection number consumer_count messages_unacknowledged

rabbitmqctl -n rabbit@rmq-c list_channels \
  connection number consumer_count messages_unacknowledged
```

Example:

```text
connection (Erlang PID)     number consumer_count messages_unacknowledged
<0.803.0>                   1      0              0
<0.803.0>                   2      0              0
<0.812.0>                   1      2              25
<0.840.0>                   1      0              0
...
```

The `connection` column in `rabbitmqctl list_channels` is an **Erlang connection process ID**, not the client-provided connection name; correlate it with connection records to identify the app. **Never close or delete a channel solely because `consumer_count = 0`**: it may be a publisher channel using publisher confirms. Suspect a leak when channels keep climbing on a connection while worker/request counts remain flat.

### 4.3. Three chart patterns to distinguish

| Chart pattern | Possible interpretation | How to verify |
| --- | --- | --- |
| High `opened/s` and high `closed/s`, low active | **Channel churn**: channels constantly opened and closed | Check `createChannel()` in hot paths, insufficient Spring channel cache |
| Sustained `opened/s > closed/s`, rising active | Possible **leak**, or intentional rollout/concurrency increase | Cross-check pod/worker count, connection owner, build version |
| High yet steady active channels | Can be completely normal: many concurrent consumers or publishers | Compare concurrency, ack/s, FD/RAM, channel max |

RabbitMQ documentation treats sustained churn above roughly **100 connection/channel opens or closes/second** as a signal worth investigating in many systems, **not a hard limit or fixed SLO**. Compare churn rates against messages/s and application profile.

### 4.4. Avoid creating new faults during investigation

Do not **close a channel holding `messages_unacknowledged`** just to free resources. When a channel/connection closes, unacked messages can be requeued and redelivered, causing redelivery/duplicate business actions. On a publisher channel, unresolved confirms can cause outbox retries to produce duplicates.

Fix application lifecycle issues and scale/redeploy cleanly first, then observe churn drop; closing connections via the Management API is a **disruptive action** requiring owner approval.

## 5. Inventorying consumers: presence, prefetch, and stability

### 5.1. Consumers are not connections

`basic.consume` registers a consumer on a queue; one connection can hold multiple channels and one channel can host multiple consumers. Having `consumers = 0` on a queue while an application still holds an open broker connection **does not** prove listeners are active.

Fields to inventory:

| Field | Meaning |
| --- | --- |
| Queue/vhost | Which queue the consumer reads from |
| Consumer tag | Subscription identifier scoped to the channel |
| Channel/connection | Links consumer to actual app/instance |
| Ack required | `auto_ack` vs. manual acknowledgements |
| Prefetch | Max in-flight messages; `0` may denote unlimited |
| Consumer count | How many subscriptions are online |
| Ack/deliver/redelivery rates | Real activity vs. retry loops |
| Unacked and oldest event age | Work backlog and latency from a business perspective |

### 5.2. CLI and API

```bash
# AMQP 0-9-1 consumers in vhost orders-prod
rabbitmqctl -p orders-prod list_consumers

# Queue totals to match consumer count with backlog
rabbitmqctl -p orders-prod list_queues \
  name type state consumers messages_ready messages_unacknowledged

# Inspect channels hosting multiple consumers or holding unacked messages
rabbitmqctl -n rabbit@rmq-a list_channels \
  connection consumer_count messages_unacknowledged
```

The RabbitMQ Management API provides:

```http
GET /api/consumers
GET /api/consumers/orders-prod
GET /api/queues/orders-prod/orders.created.q
GET /api/channels
```

For the stream protocol, do not assume every stream consumer appears in AMQP `list_consumers`; check dedicated plugin/API endpoints such as `/api/stream/consumers/{vhost}` when `rabbitmq_stream_management` is enabled.

### 5.3. Zero-consumer situations where you MUST NOT delete the queue

- The consumer is a **batch/cron job** running nightly at 01:00 or only at month-end.
- The queue is a **DLQ** awaiting manual investigation and replay, with no permanent consumer.
- A **quorum/stream** queue retains data needed for recovery while consumers are intentionally paused per runbook.
- The application is undergoing a rolling deploy and consumers are reconnecting after failover.
- A queue sources a **Federation/Shovel** link or integration bridge consuming differently from direct AMQP clients.
- Temporary/session queues used for RPC or plugins with their own lifecycle.
- A newly provisioned queue created ahead of an application launch before deployment day.

Hence `consumers = 0` is an **investigation candidate**, never a command to run `delete_queue`.

## 6. Inventorying queues, exchanges, bindings, and related resources

### 6.1. Queue snapshots must include both data and state

Minimum fields:

```bash
rabbitmqctl -p orders-prod list_queues \
  name type state durable auto_delete exclusive \
  consumers messages_ready messages_unacknowledged message_bytes policy

# Offline durable queues only (leader unavailable)
rabbitmqctl -p orders-prod list_queues --offline name type state

# Inspect exchanges and bindings in the target vhost
rabbitmqctl -p orders-prod list_exchanges \
  name type durable auto_delete internal policy

rabbitmqctl -p orders-prod list_bindings
```

If a broker version or queue type does not support a column, check help/docs and fall back to the API instead of assuming 0. For offline queues, many metrics may be **unavailable**; never classify them as junk merely because current stats are missing.

Example:

| Queue | Type | Consumers | Ready | Unacked | Initial assessment |
| --- | --- | ---: | ---: | ---: | --- |
| `orders.created.q` | quorum | 8 | 1,200 | 40 | Active |
| `orders.created.dlq` | quorum | 0 | 95 | 0 | Has backlog needing investigation, **do not delete** |
| `billing-month-end.q` | quorum | 0 | 0 | 0 | Possibly monthly batch, check schedule |
| `reply.aa9f...` | classic | 0 | 0 | 0 | Possibly orphaned reply queue; check owner/expiry |
| `retired-service.events.q` | classic | 0 | 0 | 0 | Retirement candidate after confirming deployment shutdown |

**Queue bytes reflect more than payloads:** `message_bytes` typically reflects message bodies rather than total WAL/segment files, headers, or replica disk overhead. When estimating capacity savings, correlate actual per-node disk metrics and queue types.

### 6.2. An exchange without bindings is not necessarily useless

An exchange may still:

- Receive producer publishes that become unroutable (an active routing bug needing a fix).
- Be used via alternate exchanges, exchange-to-exchange bindings, or topology under migration.
- Be pre-provisioned for a new application release to bind queues to.
- Belong to plugin/internal topology or default exchanges (`""`, `amq.*`).

**Never delete system exchanges or exchanges with no consumers** via a broad regex. Exchanges never have consumers directly; inventory **bindings and publish activity** and match with an owner.

### 6.3. DLX, retry queues, and poison messages require special flagging

A queue with `consumers = 0` and `messages > 0` usually signals a need to **restore consumers or triage DLQ items**, not a candidate for deletion. Deleting a queue drops unprocessed messages. Purging removes ready messages and can also destroy replay capability.

Ask:

1. Which service declared this queue?
2. Do any source queues route here via DLX/routing keys?
3. What TTL, retention, and poison-message policies apply?
4. When did the last message arrive, and what is its business value?
5. Are audit, reconciliation, or manual recovery required?

Quorum queues host leaders and replicas across multiple nodes. **Never use an idle follower without direct consumers** as justification to delete replicas or shrink quorum; membership changes belong to a dedicated cluster runbook.

### 6.4. Vhosts and access permissions also need inventory

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_users

rabbitmqctl -p orders-prod list_permissions
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_parameters
```

An account without active connections today may be a **standby service account** or used only by periodic jobs. Runtime parameters can contain **upstream URIs with credentials**, so store only redacted versions in reports. Never paste full `list_parameters` or definitions exports into chat, public tickets, or repositories.

## 7. Management UI/HTTP API: filtered and paginated inventory

The `rabbitmq_management` plugin exposes cluster-level data from any healthy Management node, aggregating metrics from peers. The HTTP API works well for ad-hoc investigations and sparse snapshots, whereas Prometheus suits long-term time series.

### 7.1. Key endpoints

| Endpoint | Scope |
| --- | --- |
| `GET /api/connections` | Cluster-wide connections, paginated |
| `GET /api/vhosts/{vhost}/connections` | Connections within one vhost |
| `GET /api/channels` | Cluster-wide channels, paginated |
| `GET /api/vhosts/{vhost}/channels` | Channels per vhost |
| `GET /api/consumers/{vhost}` | Consumers in a vhost |
| `GET /api/queues` | Queue list, summary |
| `GET /api/queues/{vhost}` | Queue details in a vhost |
| `GET /api/queues/{vhost}/{queue}` | Single specific queue |
| `GET /api/exchanges/{vhost}` | Exchanges in a vhost |
| `GET /api/bindings` | Bindings; paginate/filter appropriately |
| `GET /api/definitions/{vhost}` | Exports vhost topology definitions, **contains no messages** |
| `GET /api/parameters` | Runtime parameters; may contain secrets |
| `GET /api/federation-links` | Federation links if plugin enabled |
| `GET /api/stream/connections/{vhost}` | Stream clients if supported by management plugin |

**URL paths must percent-encode vhosts and resource names.** The default vhost `/` must be encoded as `%2F`. Never pass unescaped strings into HTTP API paths.

### 7.2. Reading the API with protected credentials

Example using Bash on an admin workstation with a **least-privilege monitoring/management account** and a restricted-permission `.netrc` file. Never place real usernames/passwords in docs:

```bash
# Example: API uses HTTPS and authorized network access.
API="https://rmq-mgmt.internal:15671"
NETRC="/secure/path/rabbitmq-monitor.netrc"

# Fetch the first page of 100 connections rather than pulling everything in one request.
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/connections?page=1&page_size=100&pagination=true"

# Vhost orders-prod: use the vhost-scoped endpoint
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/vhosts/orders-prod/channels?page=1&page_size=100&pagination=true"

# Compact queue list: reduces Management API load on large clusters
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/queues?page=1&page_size=100&pagination=true&disable_stats=true&enable_queue_totals=true"
```

The RabbitMQ HTTP API supports pagination with `page`, `page_size` (default 100, maximum 500), and filters. **Iterate through all pages per pagination metadata** for a full cluster inventory; **do not read only page 1 and conclude no other queues exist**.

When the response wraps results in an `items` field, `jq` can extract fields:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NETRC" \
  "$API/api/connections?page=1&page_size=100&pagination=true" |
  jq -r '.items[] | [.name, .user, .vhost, .node, .state,
      (.client_properties.connection_name // "")] | @tsv'
```

**Note:** Verify pagination response shapes and field names against your API version/object type; the `jq` snippet assumes an `items` wrapper. `client_properties.connection_name` is optional and differs from the `name` field identifying the TCP connection. Avoid `.items[]?` to silently ignore schema mismatches; mark the snapshot **incomplete** on missing fields or HTTP errors.

### 7.3. Why avoid polling list endpoints aggressively?

On clusters with tens of thousands of connections, queues, or channels, repeatedly calling unpaginated `GET /api/connections`, `/api/channels`, `/api/queues/detailed`, or `/api/definitions` produces huge JSON payloads and adds CPU/bandwidth load onto the very broker being monitored.

Practices:

- Take inventory snapshots once or twice per runbook instead of polling full lists every few seconds.
- Query **single-resource** endpoints when vhost and name are known.
- Use `page_size=100` and limit returned fields/stats where supported.
- Track historical trends with `rabbitmq_prometheus` instead of continuously exporting Management objects.
- Distinguish an endpoint timing out due to broker overload from "zero objects exist".

### 7.4. Definitions export is for reconciliation, not message backup

`GET /api/definitions` or `/api/definitions/{vhost}` reports exchanges, queues, bindings, users/permissions, and policies/parameters according to scope. It **does not export message contents**.

Never treat a definitions export as a way to recover backlog after accidentally deleting a queue. Runtime parameters and user entries in exports can be **sensitive**, requiring storage encryption, access controls, and retention policies for inventory artifacts.

## 8. Prometheus: history and churn, not just snapshots

### 8.1. Scrape every node and select metric families

RabbitMQ ships `rabbitmq_prometheus` on default port `15692`. Scrape **every node**, not just behind a load balancer, because connection/channel churn and RAM/FD metrics are **node-local**.

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics listeners

# Quick metric snapshot from an authorized host
curl --fail --silent http://rmq-a.internal:15692/metrics | head
```

The `/metrics/detailed` endpoint lets you select metric families to avoid exporting per-object series for every queue/connection:

```text
/metrics/detailed?family=connection_churn_metrics
/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count
/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&vhost=orders-prod
```

Metrics from `/metrics/detailed` use the **`rabbitmq_detailed_`** prefix; do not query `/metrics` names expecting identical names there.

### 8.2. Official churn metrics

RabbitMQ 4.4 documents the `connection_churn_metrics` family:

| Metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_connections_opened_total` | Counter of connections opened |
| `rabbitmq_detailed_connections_closed_total` | Counter of connections closed |
| `rabbitmq_detailed_channels_opened_total` | Counter of channels opened |
| `rabbitmq_detailed_channels_closed_total` | Counter of channels closed |
| `rabbitmq_detailed_queues_declared_total` | Counter of queue declarations |
| `rabbitmq_detailed_queues_created_total` | Counter of queue creations |
| `rabbitmq_detailed_queues_deleted_total` | Counter of queue deletions |

**Crucial distinction:** `queues_declared_total` differs from `queues_created_total`. An app calling `queueDeclare` with the same name on every request drives a high **declaration rate** without increasing queue count; an app creating queues per request ID drives a high **creation rate**.

Illustrative PromQL (when scraping `connection_churn_metrics`):

```promql
# Connections opened per second, per node
rate(rabbitmq_detailed_connections_opened_total[5m])

# Channels closed per second, per node
rate(rabbitmq_detailed_channels_closed_total[5m])

# New queues created per second
rate(rabbitmq_detailed_queues_created_total[5m])

# Queue declarations (may not create new queues)
rate(rabbitmq_detailed_queues_declared_total[5m])
```

Counters reset on node restarts, so use `rate`/`increase` appropriately and correlate with uptime/deployments. Never subtract raw counter values across a restart and report it as a sudden mass resource drop.

### 8.3. Metrics for consumers and backlog

`/metrics/detailed` includes the `queue_consumer_count` family:

```text
rabbitmq_detailed_queue_consumers
```

and `queue_coarse_metrics` exposes ready/unacked/total message counts. Verify exact metric names and labels on your running endpoint:

```promql
rabbitmq_detailed_queue_consumers{
  vhost="orders-prod",
  queue="orders.created.q"
}
```

**Warning:** a consumer can disappear for several minutes during a deployment or failover; always correlate with expected deployment replica counts, queue backlog growth, ack rates, and maintenance windows. Never auto-delete a queue solely because Prometheus reports `queue_consumers == 0`.

### 8.4. Building a grouped inventory dashboard

```text
RabbitMQ Resource Inventory Dashboard
├── Per-node connections active, opened/s, closed/s
├── Per-node channels active, opened/s, closed/s
├── Per-vhost queue counts and queue type distribution
├── Per-queue consumer count, ready/unacked, ack rate, age
├── Queue declared/s, created/s, deleted/s
├── Quorum leader/member health and stream state
├── Node memory/disk/FD/CPU, resource alarms
├── Federation/Shovel link status (if used)
└── Application owner map: service, deployment, queue names
```

This dashboard supports **human decision-making**, not automated deletion scripts. A queue absent from metrics because of a missed scrape or disabled exporter family is **not** proof the queue no longer exists.

## 9. Classifying "unused" candidates instead of purging on zeros

### 9.1. Signals that only justify adding an item to the review list

| Signal | Hypothesis | Must verify further |
| --- | --- | --- |
| Open connection, near-zero send/receive | Idle pool or hung application | Duration, heartbeat, logs, scheduled jobs |
| High connection/channel `opened/s` and `closed/s` | Per-request connection/channel churn | Client code, deploy/pool/cache, connection names |
| Steadily growing channel count | Leak or rising concurrency | Pod count, workload, cache settings |
| Queue `consumers = 0` for hours | App down or low-frequency queue | Cron, DLQ, retention, producer routes |
| Queue `messages_ready = 0` and no consumers | Possibly idle queue | Publish history, upcoming release, owner, dependencies |
| Exchange with no current bindings | Possibly unused | Alternate exchange, pending integration, publish history |
| Long-lived `reply.<UUID>` queue | Uncleaned RPC queue | Exclusive/auto-delete flags, connection owner, `x-expires` |
| Orphaned policy/upstream parameter | Config drift | Regex matches, federation links, shovels, operator-managed |
| User with zero active connections | Unused account | Scheduled jobs, standby, external integrations |
| Offline queue/stream | **Incident needing recovery**, not unused | Cluster/quorum, node failure, persistence |

**Right mindset:** `candidate != approved_to_delete`. Require at least two observation windows covering batch/seasonal cycles plus owner confirmation before retirement.

### 9.2. Suggested classification tags

```text
KEEP
  Verified owner, real traffic, or required data retention role.

INVESTIGATE
  Missing owner / prolonged inactivity / suspected orphan.

DRAIN_AND_RETIRE
  Owner confirmed retirement, no consumers/publishers remain,
  no unprocessed messages remain, rollback plan documented.

BLOCKED
  Queue holds backlog/DLQ, unhealthy replicas, active policies,
  or unverified producers/consumers.
```

A `quorum` queue with no active consumers yet holding messages for reconciliation belongs under `KEEP` or `BLOCKED`, never retired solely because nobody is currently consuming.

## 10. Linking inventory to owners, deployments, and architecture changes

RabbitMQ does not automatically know business ownership. To keep inventories maintainable, applications should provide **correlatable metadata**:

- `serviceName`, `environment`, `teamOwner` in your organization's catalog/IaC.
- Connection name: `orders-api/publisher/pod-3`; never include secrets/PII.
- Dedicated RabbitMQ vhost/user per application or trust boundary where appropriate.
- Queue/exchange/binding definitions in Spring `@Bean`, Helm/Operator, or provisioning IaC.
- Runbooks: retention policy, DLX, replay strategy, traffic schedule, and owner approval.
- Deployment history, feature flags, and active clients/integrations.
- **Publisher checks:** is any service still publishing to an exchange even without active consumers?

### 10.1. Sample tabular inventory record

| Column | Example | Meaning |
| --- | --- | --- |
| Snapshot timestamp | `2026-11-28T07:00:00Z` | Measurement time |
| Cluster / env | `rmq-orders-prod` | Prevents confusing staging/production |
| Vhost | `orders-prod` | Namespace |
| Resource kind | `queue` | Queue/connection/channel/consumer/exchange/... |
| Name | `orders.created.dlq` | Actual name |
| Owner / service | `payments-platform` | Approving decision owner |
| Queue type / attributes | `quorum, durable` | Storage/quorum risk |
| Current state | `consumers=0, messages=95` | Snapshot |
| Historical activity | `DLQ +20/24h` | Evidence |
| Dependencies | `orders.created.q -> DLX` | Prevents accidental deletion |
| Decision | `BLOCKED` | Conclusion |
| Review date / ticket | `review-2026-12-05` | Change tracking |

To reduce toil, automate **collection and candidate suggestions**, never **auto-execute DELETE**. Always include timestamp, data source, completeness status, and diffs across inventory runs.

### 10.2. Detecting ownership drift after upgrades

After changing service names, vhosts, or queue naming conventions, compare running topology against expected infrastructure definitions:

```text
EXPECTED (IaC/source)
  orders.events -> orders.created.q
  orders.created.q --DLX--> orders.failed.x -> orders.created.dlq

OBSERVED (RabbitMQ)
  orders.events -> orders.created.q
  orders.events -> legacy.orders.q   ?
  orders.created.q --DLX--> orders.failed.x -> orders.created.dlq

=> legacy.orders.q is an investigation candidate; do not delete while
   producers/consumers remain or messages still need processing.
```

Metadata **absent from IaC** may represent valid dynamic queues, plugin-owned resources, or emergency objects. Reconciliation needs allowlists and lifecycle categories rather than assuming anything outside Git is invalid.

## 11. Safe production resource cleanup workflow

### 11.1. Phase 0 — Scope and authorization

- Verify exact cluster, vhost, resource name, and owner; avoid mistyped `-p /` commands or mis-encoded endpoints.
- Use **read-only monitoring** accounts during collection; require separate elevated permissions and approval for mutations.
- Confirm the cluster has quorum, no network partitions, and no resource alarms distorting metrics.
- Restrict cleanup to a maintenance/change window; prepare topology recreation rollback and data recovery plans.
- Export definitions (with secrets controlled) for topology reference, **never** as a message backup.

### 11.2. Phase 1 — Collect periodic evidence

Example internal policy:

1. Capture queue/consumer/message/rate snapshots at T0.
2. Observe across at least one full business cycle (including cron/batch, weekend, or month-end runs).
3. Verify zero active publishers, consumers, retry/DLX routes, or Federation/Shovel dependencies remain.
4. Check metrics across **all nodes**, ensuring no node or API call failed during observation.
5. Submit the candidate list to the resource owner and data steward.

There is **no single universal observation window**: a month-end batch queue may need 30+ days of observation, whereas a temporary reply queue lives for minutes. Choose based on business lifecycle.

### 11.3. Phase 2 — Drain and decouple traffic before topology deletion

Safe sequence for retiring a business queue:

1. Remove routing/bindings or switch publishers to the new queue per migration plan, **stopping new messages from entering the old queue**.
2. Let consumers drain remaining backlog, or move/replay messages per an approved runbook.
3. Reconcile event IDs and business state.
4. Wait for steady `messages_ready = 0` **and** `messages_unacknowledged = 0` over an appropriate window.
5. Confirm no remaining consumers, publisher routes, retry/DLX sources, and obtain owner approval.
6. Only then execute retirement; **never use `purge` as a shortcut to clean up**.

Migration order varies with topology; if a queue participates in retry/DLQ flows, resolve policies and stored payloads before removing bindings. Never leave a producer publishing to an exchange with no matching queues; monitor `mandatory/basic.return`, alternate exchanges, and publisher confirms.

### 11.4. Phase 3 — Conditional deletion and its limitations

The RabbitMQ Management HTTP API supports conditional queue deletion:

```http
DELETE /api/queues/{vhost}/{name}?if-empty=true&if-unused=true
```

`if-empty` requires the queue to have no ready messages; `if-unused` requires zero consumers. These are **extra technical guardrails**, not replacements for owner approval, historical analysis, or publisher route checks.

**Important warnings:**

- `messages = 0` at one instant does not prevent a message arriving moments later; a **race condition** exists between inspection and deletion.
- Producers can immediately redeclare the queue if auto-declaration is active; deleting on the broker does not fix configuration drift.
- Deleting a queue alters bindings and topology, potentially causing unroutable messages even when the queue was empty.
- Deleting quorum queues or streams removes replicated data/state across multiple nodes; never treat it as a lightweight "free RAM" operation.
- Any API error or missing-resource response must be surfaced clearly in change logs, never swallowed by blind retry loops.

This guide **intentionally omits copy-pasteable `curl DELETE` commands** to reduce accidental deletion risk. Execution must go through approved change tooling with explicit resource ID/vhost/owner checks and operator review.

### 11.5. Phase 4 — Verify and rollback

After the change:

- Verify only intended queues/bindings/exchanges changed and no unrelated resources were touched.
- Watch publisher returns, confirm nacks/timeouts, consumer reconnects, DLQ/retries, and business lag.
- Confirm vhosts/users/policies were not accidentally removed.
- If a producer turns out to still need the queue, **routing/topology** can be rolled back, whereas **deleted messages do not return** by re-importing definitions alone.
- Record change evidence: ticket, approval, snapshots, actions, outcomes, owner, and lessons learned.

**Never batch queue purges/deletions, user deletions, vhost deletions, and policy deletions into one sweeping change.** Retire incrementally to isolate blast radius and allow early abort.

## 12. Expiring queues, auto-delete, and exclusive: avoid misuse

### 12.1. Queue TTL differs from message TTL

| Mechanism | What expires? | Suitable for | Risk |
| --- | --- | --- | --- |
| **Message TTL** `message-ttl` | Messages exceeding allowed queue age | Expiring events, retry queues | Expired messages drop or go to DLX without proving business completion |
| **Queue TTL** `expires`/`x-expires` | **The queue itself** after unused period | Short-lived reply/temp queues | Deletes the entire queue and all its messages if misconfigured |
| **`auto_delete=true`** | Queue deleted after having at least one consumer and the last one disconnects | Ephemeral subscriptions | Unsuitable for holding backlog across consumer restarts |
| **`exclusive=true`** | Queue scoped to one connection, deleted when connection closes | Per-connection reply/session queues | Unsuitable for shared consumers/services |
| **Durable business queue** | Never auto-expires unless configured | Orders, DLQs, workflows | Needs explicit owner lifecycle, never driven by consumer count |

RabbitMQ Queue TTL defines "unused" as having no consumers, no recent redeclarations, and no `basic.get` calls during the period—it does **not** mean "the queue has zero messages". Per docs, Queue TTL typically suits **transient classic queues**, and **streams do not support queue expiration**.

### 12.2. Scope `expires` strictly to controlled temporary namespaces

Example **strictly for staging testing**: a Queue TTL policy scoped to clearly owned temporary reply queues:

```bash
# IMPACT: this policy can automatically delete matching queues.
# Run ONLY in STAGING with owner confirmation.
rabbitmqctl -p lab-vhost set_policy \
  expire-temp-replies '^reply\.temp\.' \
  '{"expires":1800000}' \
  --priority 10 --apply-to queues
```

`1800000` is **30 minutes in milliseconds**. Idle unused queues become eligible for deletion, though exact millisecond-precise removal is not guaranteed. **Never apply a `.*` regex policy** in production vhosts, or you risk deleting durable queues and DLQs. When other TTL/DLX policies exist, verify effective policy precedence; RabbitMQ generally does not merge arbitrary user policies together.

### 12.3. RPC: curb queue churn by design

An RPC application creating a new exclusive reply queue per HTTP request generates heavy queue churn, especially when requests time out and leak cleanup. Consider:

- **Direct Reply-To (`amq.rabbitmq.reply-to`)** if **at-most-once** replies are acceptable and callers handle retries/idempotency.
- One reusable reply queue per requester instance when durable buffering is needed.
- Server-named temporary queues with explicit expiry and bounded lifecycle.
- Bounding concurrent RPC requests, pending correlation IDs, and client timeouts.

Do not switch to Direct Reply-To if business requirements demand durable replies across connection drops. Inventory hygiene must respect **semantics**, not chase lower queue counts blindly.

## 13. Java/Spring AMQP: preventing orphaned resources and leaks

### 13.1. Reuse connections/channels and declare topology at startup

Anti-pattern to look for in application code:

```java
// ANTI-PATTERN: if executed per message or HTTP request:
Connection c = factory.newConnection();
Channel ch = c.createChannel();
ch.queueDeclare("orders.created.q", true, false, false, null);
ch.basicPublish("orders.events", "orders.created", null, payload);
// Even when closed afterward, per-message overhead is severe.
```

**Design improvements:**

- Tie `ConnectionFactory` to application lifecycle with long-lived connections or appropriate pooling.
- Allocate channels per worker or via Spring `CachingConnectionFactory`; **never share one Java `Channel` concurrently across multiple publishing threads**.
- Declare queues/exchanges/bindings at startup/provisioning, not per event.
- Inject `RabbitTemplate` as a singleton/managed bean rather than constructing it per HTTP request.
- Keep publisher confirms and manual consumer acknowledgements enabled per reliability requirements.
- On reconnect, verify topology recovery does not register duplicate consumers or unexpected dynamic queues.

### 13.2. Owned Spring AMQP topology example

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersAmqpTopology {
    @Bean
    TopicExchange ordersEventsExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q")
            .quorum()
            .build();
    }

    @Bean
    Binding ordersCreatedBinding(
            Queue ordersCreatedQueue, TopicExchange ordersEventsExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
            .to(ordersEventsExchange)
            .with("orders.created");
    }
}
```

When retiring a queue, **update or remove the owner service's topology beans and config** before or alongside broker cleanup; otherwise Spring `RabbitAdmin` can **redeclare** the queue when the app restarts or reconnects. Never delete a queue on the broker while leaving its declaration beans active in code.

For `quorum` queues, applications must respect replica/quorum membership; never attempt to convert a queue to `classic` by redeclaring the same name in a new release.

### 13.3. Service naming and post-deploy leak monitoring

Set connection names as `service/role/instance` and assign clear vhost/user ownership. Monitor:

```text
Expected:
  5 pods x 2 connections/pod ~= 10 steady connections
  5 pods x 8 concurrent channels/pod ~= 40 active channels

Observed:
  connections climb from 10 -> 300 after each deploy
  channels rise while throughput stays flat
  channel opened/s >> channel closed/s for hours

=> Likely leak or recovery loop; inspect application lifecycle,
   never delete resources just to mask symptoms.
```

In Spring `CachingConnectionFactory`, when `channelCheckoutTimeout` is not > 0, `channelCacheSize` sets the number of **idle cached channels**, not a hard cap on total channels. When `channelCheckoutTimeout > 0`, it bounds checkout concurrency. Check your Spring AMQP version docs so misconfiguration does not cause unexpected timeouts.

## 14. Runbook: investigating a suspected orphaned queue

**Scenario:** Staging/production shows `legacy.orders.q` with zero consumers and zero current messages, seemingly left over from an older app release.

### Step 1 — Full snapshot

```bash
rabbitmqctl -p orders-prod list_queues \
  name type state durable consumers messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_parameters

rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

**Provisional conclusion:** this is a **candidate** because it currently shows zero consumers/messages; **it does not yet prove no publishers or batch jobs use it**.

### Step 2 — Trace all related message paths

- Are there bindings from `orders.events` or an alternate exchange to `legacy.orders.q`?
- Is the queue a DLQ, backup, or retry target for an older workflow?
- Does any stream/federation/shovel bridge pull from it?
- Does any application codebase/config/IaC still declare this queue at startup?
- Do any service accounts or uninventoried cron jobs still hold permissions?

### Step 3 — Observe across sufficient cycles

Monitor over an appropriate business period (such as a full batch cycle), checking publish/deliver/ack history, application logs, and deployments. Stamp the inventory with timestamp and owner. If exporter metrics are unavailable, mark **evidence incomplete** instead of inferring zero traffic.

### Step 4 — Confirm owner and execution plan

If the owner approves retirement:

1. Stop publishers/routes targeting the old queue and update app topology definitions.
2. Re-verify empty ready/unacked counts and ensure no business state requires replay.
3. Remove bindings/resources through an approved change using conditional checks.
4. Monitor post-change metrics and reconcile publisher returns/unroutable messages.
5. Archive the change ticket, topology rollback steps, and protected definitions export.

If the owner cannot be identified or the queue holds retained data: **do not delete**; label `INVESTIGATE` or `BLOCKED` and escalate.

### Step 5 — Verify outcome

| Before cleanup | Expected after cleanup |
| --- | --- |
| Queue still exists, `consumer=0` | Resource removed only after owner sign-off |
| App code still declares old queue | App config removed corresponding declaration/binding |
| Bindings still route to old queue | Routing switched per plan; no lost events |
| Inventory lacked owner | Owner and data steward recorded |
| No rollback plan | Recreation steps and independent data replay plan verified |

Success is measured not just by `queue_count` dropping, but by **uninterrupted message flows and intact business state**.

## 15. Quick operational reference table

| Symptom | Do not jump to conclusion | Rational action |
| --- | --- | --- |
| Many TCP connections on node A | Connection leak | Compare against app replicas, MQTT clients, pools, and churn |
| Zero consumers at 02:00 | Unused queue | Check cron/batch jobs, DLQs, standby workflows, and schedules |
| Queue has 0 messages | Safe to delete | Check publishers, bindings, DLX, owner, and history |
| Queue `state = down` | Junk queue | Recover node/replica/leader first |
| Channel `consumer_count = 0` | Junk channel | May be a publisher confirm channel |
| `queues_declared_total` climbing fast | Many new queues created | Check `queues_created_total`; may simply be repeated redeclarations |
| High CPU/FD with low active connections | Broker bug | High churn can exhaust TCP/TLS/OS resources |
| Low-traffic vhost | Delete vhost | Check users/permissions, scheduled integrations, and retained queues |
| Exchange without bindings | Unused | Check route history, alternate exchanges, and upcoming releases |
| Definitions export succeeded | Data backed up | Export covers topology only; **contains no messages** |
| Auto-delete queue still exists | Plugin bug | Check whether it ever had a consumer and verify lifecycle/Queue TTL |
| Deleted queue reappears | RabbitMQ bug | Spring `RabbitAdmin`, Java topology recovery, or IaC is redeclaring it |
| API returns empty list | Cluster out of resources | Check vhost URL encoding, pagination, permissions, and node health |

## 16. Staging lab and self-check questions

### 16.1. Repeatable staging exercise

Set up an isolated staging environment with:

- Exchange `lab.events` and two queues: `lab.active.q`, `lab.batch.q`.
- Continuous Spring AMQP consumer on the active queue; batch consumer launched manually on demand.
- A publisher using `RabbitTemplate` with publisher confirms.
- A temporary/reply queue created by an RPC lab with a clear lifecycle.
- Prometheus scraping `connection_churn_metrics`, `queue_coarse_metrics`, and `queue_consumer_count` per node.

**Procedure:**

1. Collect a baseline using `list_connections`, `list_channels`, `list_consumers`, and `list_queues`.
2. Run a Java publisher reusing connections/channels; observe steady `opened/s` and `closed/s`.
3. In a small isolated test, intentionally create a connection/channel per message to observe rising churn, then stop the workload and confirm return to baseline.
4. Stop the batch consumer; observe `lab.batch.q` with `consumers=0` yet **do not** classify it as an orphan.
5. Start the batch consumer, confirm messages drain and ACK, proving a single snapshot is insufficient for deletion.
6. Create a temporary queue with an appropriate `x-expires` and verify cleanup after inactivity without touching durable queues.
7. Populate the inventory table with owner/decision/evidence, perform a reviewed cleanup in **staging**, and verify end-to-end message flow afterward.

**Pass criteria:** complete snapshot across vhosts/nodes, Prometheus churn accurately explained, no business queue mistakenly deleted, changes backed by owner approval and verification logs.

### 16.2. Self-check questions

**Q1.** Does running `rabbitmqctl list_connections` on node A show every connection in a three-node cluster?

> **No.** It queries the target node only. Check A/B/C individually or use the cluster-level Management API, keeping non-AMQP/stream protocols separate per plugin.

**Q2.** Queue `orders.created.dlq` holds 95 messages and `consumers=0`. Should it be deleted to reduce queue count?

> **No.** It may be a DLQ holding payloads needing investigation or replay; verify owner, retention, and triage plan.

**Q3.** Average active connections is only 10, yet `connections_opened/s = 1,000` and `connections_closed/s = 1,000`. What is suspicious?

> **High connection churn**, likely caused by short-lived connections created on a hot path; never judge health by low active counts alone.

**Q4.** `channels_opened/s` is rising and `consumer_count = 0` on most channels. Can you close all of them?

> **No.** They may be publisher channels. Check confirm mode, pending/unconfirmed messages, owners, and churn/leak patterns first.

**Q5.** `rabbitmq_detailed_queues_declared_total` rises rapidly while `...queues_created_total` stays flat. Why?

> The application is likely redeclaring an already-existing queue repeatedly. Idempotent declarations do not create new queues, yet still consume metadata/protocol overhead.

**Q6.** A queue is empty and has zero consumers. Is `DELETE ...?if-empty=true&if-unused=true` sufficient to guarantee zero impact?

> **Not yet.** A producer could publish right after the snapshot, and bindings/producers may still depend on it. Confirm owner, routing, history, and migration first.

**Q7.** Is Queue TTL `expires` the same as Message TTL `message-ttl`?

> **No.** `expires` can delete the queue itself after being unused for that duration; Message TTL only expires individual messages inside the queue.

**Q8.** After deleting an old queue, a Spring service restarts and the queue reappears. What is the likely cause?

> Topology beans, `RabbitAdmin`, Java topology recovery, or IaC still declare the queue. Retire it in the **source of truth** before removing it on the broker.

**Q9.** Can `GET /api/definitions` back up messages sitting in a queue before deletion?

> **No.** Definitions exports capture topology/config only and contain no message bodies or backlog.

**Q10.** A queue shows `state = down` and `messages = 0` because its leader node is offline. Can it be tagged unused?

> **No.** Stats can be unavailable while offline. Recover the node/quorum first and re-inventory.

**Q11.** Why is `rabbitmq_detailed_queue_consumers = 0` insufficient to delete a queue?

> Consumers may run on a schedule, or the queue may be a DLQ/retry queue, standby queue, or stream topology with its own lifecycle. Activity history and owner approval are required.

**Q12.** Why shouldn't you scrape `/api/queues/detailed` every few seconds on a very large cluster?

> Responses carry large per-object payloads and consume heavy CPU/bandwidth. Use Prometheus for time series and paginated/filtered Management API calls for sparse inventories.

## References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): broker/node observability strategy, Management API, and anti-pattern detection.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifetime, connection churn, client names, memory/FD implications.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel ownership, churn, leaks, state, and CLI inspection.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_connections`, `list_channels`, `list_consumers`, `list_queues`, `list_exchanges`, `list_bindings`, and queue filters.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): paginated inventory endpoints, conditional deletion, and definitions export.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): cluster-level Management UI/API, permissions, and monitoring overhead.
- [RabbitMQ — Monitoring with Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus): `connection_churn_metrics`, `queue_consumer_count`, and `/metrics/detailed`.
- [RabbitMQ — TTL and Expiration](https://www.rabbitmq.com/docs/ttl): queue expiration vs. message expiration, `x-expires`, and cleanup policies.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete, property equivalence, server-named queues, and quorum.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): RPC reply queues and pseudo-queue limitations.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): priority, queue TTL, operator policies, and effective configuration.
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel management, and Spring RabbitAdmin.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): data safety when channels/connections close or messages redeliver.

**Remember:** **inventory** builds evidence, not deletion commands. Connections/channels must be inspected by **node and churn**; consumers/queues by **vhost, business schedule, and retained data**; exchanges/bindings/policies by **owner and source-of-truth topology**. Retire a resource only after all dependencies are verified, messages are drained or preserved per plan, approval is granted, and rollback has been validated.
