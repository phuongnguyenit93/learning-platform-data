# Upstreams, Policies, and Managing Federation Links in RabbitMQ

## Lesson Objectives

When two systems run independent RabbitMQ brokers or clusters, they may need to exchange event streams without merging into one cluster. For instance, an order-processing cluster in the **East** region emits events, while a **West** cluster needs a subset of those events to update reporting systems. RabbitMQ **Federation** provides asynchronous AMQP links between such brokers/clusters and can reconnect after network interruptions.

Within the **Multi-System Connectivity** chapter of the RabbitMQ module, this lesson focuses on **declaring upstreams, selecting resources with policies, and managing federation links**. After completing it, you will be able to:

1. Accurately explain the roles of **upstream**, **downstream**, **upstream set**, **policy**, and **federation link**.
2. Distinguish **exchange federation** from **queue federation**, avoiding confusion between "copying an event stream" and "moving messages toward consumers."
3. Configure upstreams and policies per **virtual host** via CLI, and inspect links via Management UI, CLI, and HTTP API.
4. Tune `ack-mode`, `prefetch-count`, `reconnect-delay`, and exchange-specific parameters, and select secure TLS connection policies.
5. Troubleshoot links not starting, links shutting down, misrouting, duplicate messages, and changing upstreams without unexpectedly losing backlogs.

> **Context:** Systems use exchanges, queues, bindings, and routing; publishers/consumers are built with Java Client or Spring AMQP. Examples use RabbitMQ 4.x and Bash in a two-cluster test environment. Configurations, permissions, and TLS details must be verified against your actual RabbitMQ/Erlang version.

## 1. The Federation Model: Connecting Independent RabbitMQ Systems

Federation uses **AMQP 0-9-1 links** to carry messages from a source to another broker. Brokers do not need to belong to the same cluster, share user/vhost configurations, or reside in the same network or administrative domain.

```text
                    EAST REGION                             WEST REGION
                RabbitMQ cluster A                      RabbitMQ cluster B
                  (UPSTREAM)                              (DOWNSTREAM)

Publisher Java/Spring -----> exchange                      exchange
                              federated.orders.events      federated.orders.events
                                   |                             |
                                   |     Federation link         |  binding: orders.created
                                   +============================>+------> queue
                              (upstream buffer)                           west.orders.projector.q
                                                                                 |
                                                                         West consumer

                                     Message direction: EAST → WEST
                         Upstream + policy + link are configured on WEST
```

**Downstream** is the side actively configuring federation: it declares which upstream to connect to, which resources to link, and starts the link. **Upstream** is the side the link accesses to pull messages. A single broker can act as upstream in one flow and downstream in another; the terms describe **the relationship of each individual link**, not fixed server roles.

Federation differs from RabbitMQ clustering:

| Feature | RabbitMQ Cluster | RabbitMQ Federation |
| --- | --- | --- |
| Relationship between brokers | Nodes belong to the same cluster | **Independent** brokers/clusters connected via AMQP |
| Vhost/exchange/queue/user metadata | Managed within the same cluster | Does not automatically sync all metadata between two systems |
| Purpose | Share topology, administration, and support intra-cluster replicas | Copy exchange streams or move queued messages across systems |
| On network outage | Can cause network partitions affecting quorum/cluster | Links can disconnect and retry reconnecting; brokers keep operating independently |
| Fault tolerance | Per queue/stream type and replica count | Per each federation link's semantics and source/destination resources |
| Duplicate avoidance | Applications must still handle redeliveries | Requires idempotency, especially during link reconnects or multi-path topologies |

Federation does **not** provide instant cluster-wide disaster recovery by default, nor does it guarantee exactly-once message delivery. Exchange federation transmits messages matching interested bindings/routes; queue federation moves messages to serve consumers where needed.

## 2. Four Core Components: Upstream → Upstream Set → Policy → Link

| Component | Definition | Example | When Does It Take Effect? |
| --- | --- | --- | --- |
| **Upstream** | Runtime parameter describing the source AMQP endpoint and link parameters | `east-orders`: URI, `ack-mode`, `reconnect-delay` | When referenced by a policy/upstream set |
| **Upstream set** | Group of one or more upstreams, also stored as a runtime parameter | `regional-sources` containing `east-orders`, `central-orders` | When a policy selects the corresponding `federation-upstream-set` |
| **Policy** | Vhost-scoped rule matching exchanges or queues by regex and binding them to an upstream/upstream set | `federate-orders` matching `^federated\.orders\.events$` | When the real resource exists, regex matches, and the policy is effective |
| **Federation link** | Actual process/connection using AMQP to exchange messages with upstream | Link for exchange `federated.orders.events` to `east-orders` | When upstream + policy + resource + network connectivity + permissions are all satisfied |

Because **upstreams** and **policies** are scoped per **virtual host**, configuring an upstream in vhost `orders-prod` will not make it visible to a policy in vhost `billing-prod`. On a multi-node downstream cluster, runtime parameters/policies are shared across the cluster via metadata, though the Federation plugin must be enabled on the relevant nodes.

A very common mistake is creating only an upstream and expecting messages to flow immediately. **Declaring an upstream alone does not start a federation link**: an effective policy must match a real, existing exchange or queue.

### 2.1. The Implicit `all` Upstream Set

RabbitMQ predefines an upstream set named `all` in every vhost. It includes **every upstream declared in that vhost**:

```json
{"federation-upstream-set":"all"}
```

This is convenient for labs and simple setups. In production, adding a new upstream later will cause a policy using `all` to spin up new links for every matching resource. To control exactly which sources feed each stream, reference a specific upstream or an **explicitly named upstream set**.

### 2.2. Do Not Mix Both Keys in One Policy

The two source-selection keys are **mutually exclusive**:

```json
{"federation-upstream":"east-orders"}
```

or:

```json
{"federation-upstream-set":"regional-sources"}
```

Do not place both `federation-upstream` and `federation-upstream-set` in the same policy. Having multiple policies match a resource does not merge their definitions either: **the highest-priority policy wins**; if priorities tie, selection is indeterminate.

## 3. Choosing Exchange Federation vs. Queue Federation

### 3.1. Exchange Federation: Copying a Message Stream by Binding

Exchange federation forwards messages passing through an **upstream exchange** to a **downstream exchange**. The downstream exchange routes messages to local queues according to downstream bindings. Federation attempts to propagate matching binding details from downstream to upstream so it only pulls messages downstream actually wants.

```text
East publisher ---> East exchange: federated.orders.events
                            |
                   [internal upstream queue]
                            |
                    Federation AMQP link
                            |
                            v
                   West exchange: federated.orders.events
                            |
                   binding "orders.created"
                            |
                            v
                    West queue / consumer
```

**Points to remember:**

- Exchanges with expected names and compatible types must be declared on the respective clusters per topology. You can configure `exchange` in the upstream definition to specify a source exchange name different from downstream.
- The link transfers messages per routing/bindings; it **does not necessarily copy every message** published to the source exchange.
- Bindings sync **asynchronously**. Right after adding a new binding, there may be a delay before upstream begins sending that subset of messages.
- Exchange federation uses an **internal upstream queue** to buffer messages at the source; it has dedicated options such as `expires`, `message-ttl`, `queue-type`, and `resource-cleanup-mode`.
- `max-hops` limits how many federation links a message can traverse (default `1`). Loop controls exist, yet **multiple independent paths can still produce duplicates**.
- The default exchange (empty name) and internal exchanges are not valid targets for exchange federation.

**Use exchange federation** when East emits domain events (`orders.created`, `orders.paid`) and West needs a copy of the event stream to update reporting, caches, or independent integration systems.

### 3.2. Queue Federation: Moving Messages to Where Consumers Are

Queue federation connects **corresponding queues** across brokers/clusters. The queues act as logical peers; the link pulls messages from the upstream queue when upstream **lacks local consumers** and downstream needs to feed its own consumers. It prioritizes **consumers at the site where the message currently resides**, rather than broadcasting event copies to every region.

Key differences:

| Aspect | Exchange Federation | Queue Federation |
| --- | --- | --- |
| Primary target | Exchange and downstream bindings | Queue and consumer demand |
| Messages | **Copies matching message stream** to another system | **Moves** messages to serve consumers on another broker |
| Can data be processed in both regions? | Yes, if regions have separate receiving queues | A message from the source queue is moved, not broadcast to all consumers |
| Propagate bindings upstream | Yes, with possible delay | **No** |
| `basic.get` on downstream when local queue is empty | Reads only messages already in local queue | **Does not** pull messages from upstream via federation for `basic.get` |
| Best fit for | Multi-system event streams, reporting | Distributed consumers, work balancing where capacity exists |
| Hop limits | Has `max-hops` for exchange links | Does not apply `max-hops` by the same mechanism |

**Use queue federation** when workers in multiple sites serve one logical queue and prefer local consumption. If the goal is copying an event to multiple independent systems, choose exchange federation instead of expecting queue federation to fan out.

## 4. Preparing for a Two-Region Link Example

The following example configures **downstream West** to receive events from **upstream East** via exchange federation. Assume:

| Component | East (upstream) | West (downstream) |
| --- | --- | --- |
| Broker/cluster | `rmq-east.internal` | `rmq-west.internal` |
| Virtual host | `orders-prod` | `orders-prod` (two independent vhosts) |
| `topic` exchange | `federated.orders.events` | `federated.orders.events` |
| Queue | Managed by East apps | `west.orders.projector.q` |
| Illustrative routing key | `orders.created` | Binding `orders.created` |
| Federation account | `fed_link_west` with needed rights on East | Runtime parameter on West holding URI to East |

### 4.1. Enable Plugins on Downstream

On the **RabbitMQ nodes of cluster West**:

```bash
# Enable federation core
rabbitmq-plugins enable rabbitmq_federation

# If using Management UI, enable extension to inspect config/links
rabbitmq-plugins enable rabbitmq_federation_management

# List enabled plugins
rabbitmq-plugins list -e
```

When running a RabbitMQ cluster, enable the Federation plugin **on all nodes of the downstream cluster** so links can run and fail over properly. Upstream East must allow AMQP connections to the vhost and target resources; upstream does not need federation policies just to serve as a source.

### 4.2. Access and Topology Prerequisites

Before configuring, ensure:

1. DNS `rmq-east.internal` resolves from West; TCP 5671 is reachable if using `amqps://`. This is the source's **AMQP port**, not Erlang distribution for clustering.
2. Vhost `orders-prod` exists on both East and West; these are **two independent vhosts** despite sharing a name. In the URI, the path after the host identifies the **vhost on East**.
3. User `fed_link_west` on East has the minimum permissions needed on the exchange and auxiliary resources created by the federation link. For exchange federation, the link may need to declare/bind/consume an **internal queue** on upstream.
4. `federated.orders.events` is declared on both sides with matching exchange types. West has a queue and binding for `orders.created`; without a downstream binding, the link may run without transferring expected messages.
5. In production, use TLS with a valid CA and server identity verification; protect upstream URI credentials/secrets.

Example on West using Spring AMQP to declare the local exchange, queue, and binding:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WestOrdersTopology {
    @Bean
    TopicExchange federatedOrdersExchange() {
        return new TopicExchange("federated.orders.events", true, false);
    }

    @Bean
    Queue westOrdersProjectorQueue() {
        return QueueBuilder.durable("west.orders.projector.q")
                .quorum()
                .build();
    }

    @Bean
    Binding westOrdersProjectorBinding(
            Queue westOrdersProjectorQueue,
            TopicExchange federatedOrdersExchange) {
        return BindingBuilder.bind(westOrdersProjectorQueue)
                .to(federatedOrdersExchange)
                .with("orders.created");
    }
}
```

On the East side, the producer app declares its own corresponding exchange and sends events there. The Spring configuration above only creates topology **in the vhost to which the West Spring app connects**; it does not grant permissions or declare exchanges on East.

## 5. Declaring an Upstream on Downstream

### 5.1. Creating an Upstream with `rabbitmqctl set_parameter`

The upstream must be declared **on West**, in the exact vhost `orders-prod`. It is a runtime parameter with component `federation-upstream` and a JSON value.

Example illustrating the JSON structure RabbitMQ expects:

```json
{
  "uri": "amqps://fed_link_west:<password>@rmq-east.internal:5671/orders-prod",
  "ack-mode": "on-confirm",
  "prefetch-count": 200,
  "reconnect-delay": 5,
  "max-hops": 1
}
```

**Never place real passwords in Markdown files, repositories, or shell history.** In real environments, the URI string is provided by a secrets manager; percent-encode username/password/vhost if they contain special characters per AMQP URI rules. TLS settings for the Erlang AMQP client used by Federation (CA, peer verification, and keypair when required by runtime version) must be configured per RabbitMQ documentation; changing `amqp` to `amqps` alone is not enough for server verification.

Bash example using `jq` to produce valid JSON from a URI variable loaded securely into the admin environment:

```bash
# Run on DOWNSTREAM West.
# FEDERATION_UPSTREAM_URI is supplied by a trusted secret source;
# it contains East access credentials, so do not print it to terminal/logs.
test -n "${FEDERATION_UPSTREAM_URI:-}" || {
  echo "Missing FEDERATION_UPSTREAM_URI"
  exit 1
}

UPSTREAM_DEF=$(jq -n --arg uri "$FEDERATION_UPSTREAM_URI" '{
  "uri": $uri,
  "ack-mode": "on-confirm",
  "prefetch-count": 200,
  "reconnect-delay": 5,
  "max-hops": 1
}')

rabbitmqctl -p orders-prod set_parameter \
  federation-upstream east-orders "$UPSTREAM_DEF"
```

`jq` JSON-escapes the URI value, preventing syntax errors if the URI contains `&`, `?`, or special characters. These commands illustrate the mechanism: **command-line arguments and runtime parameters can hold sensitive information**; real operations require secret management tools, restricted admin access, and policies keeping secrets out of logs and shell tracing.

Key explanations:

- `uri`: AMQP URI to **upstream**. Can be a single string or an array of URIs for **nodes in the same upstream cluster** to improve reconnect availability.
- `ack-mode = on-confirm`: the link acknowledges a message to upstream only after downstream sends a confirm; this is the default favoring data safety.
- `prefetch-count = 200`: caps unacked messages on the link; reduces RAM pressure compared to the `1000` default, though it may lower throughput.
- `reconnect-delay = 5`: 5-second wait between reconnect attempts; default is `1` second.
- `max-hops = 1`: for **exchange federation**, prevents messages from traversing more than one link; default is `1`.

An upstream named `east-orders` is defined only inside the current West vhost. That name is not a hostname and will not start a federation link until a matching policy exists.

### 5.2. One Upstream with Multiple URIs vs. Multiple Independent Upstreams

Two distinct cases:

```json
{
  "uri": [
    "amqps://<credentials>@rmq-east-a.internal:5671/orders-prod",
    "amqps://<credentials>@rmq-east-b.internal:5671/orders-prod"
  ],
  "ack-mode": "on-confirm"
}
```

The URIs in **this single upstream** point to nodes in **the same East cluster**. On reconnect, the link picks one URI from the list; these are alternate endpoints for one source, **not** a request to pull every message twice concurrently.

If East and Central are **two independent clusters** emitting events, you must create **two distinct upstreams** (`east-orders` and `central-orders`) and select both via an upstream set. Do not combine URIs of two independent clusters into a single upstream's URI list.

### 5.3. Inspecting Declared Upstreams

```bash
# Run on West; sensitive URIs may appear in output!
rabbitmqctl -p orders-prod list_parameters

# View runtime parameters from diagnostics tool
rabbitmq-diagnostics list_parameters --formatter=pretty_table
```

When taking screenshots or sharing logs for support, **redact usernames, passwords, and secrets in upstream URIs**. Seeing the parameter in the list only proves **configuration is stored**, not that a link is running.

## 6. Creating a Federation Policy to Start the Link

### 6.1. Targeting the Exact Exchange and Upstream

In West's `orders-prod` vhost, create a policy applying to the exact exchange:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream":"east-orders"}' \
  --priority 10 --apply-to exchanges
```

Breakdown of each part:

| Component | Value | Meaning |
| --- | --- | --- |
| Policy name | `federate-orders` | Identifies the policy for updates/removal |
| Regex | `^federated\.orders\.events$` | Matches only an exchange named exactly `federated.orders.events` |
| Definition | `{"federation-upstream":"east-orders"}` | Uses the specific declared upstream |
| Priority | `10` | If multiple policies match, the **highest** priority wins |
| Apply to | `exchanges` | Applies only to exchanges, avoiding accidentally federating queues |

The policy takes effect on matching exchanges, causing Federation to establish links between downstream resources and upstream. If **no exchange matches**, the link list can remain empty even when both the policy and upstream are valid.

Verify:

```bash
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_exchanges name type durable policy

# Links on the node targeted by CLI; not all cluster nodes
rabbitmqctl federation_status
```

### 6.2. Using a Named Upstream Set

When West must receive from **two independent clusters**, after defining `east-orders` and `central-orders`:

```bash
# Define the group of upstreams in West's vhost
rabbitmqctl -p orders-prod set_parameter federation-upstream-set \
  regional-sources '[{"upstream":"east-orders"},{"upstream":"central-orders"}]'

# Update existing policy to use the named upstream set
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream-set":"regional-sources"}' \
  --priority 10 --apply-to exchanges
```

If you want to use **all** upstreams in the vhost instead of a named group:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream-set":"all"}' \
  --priority 10 --apply-to exchanges
```

**Do not run all three variants intending to use them simultaneously**: they are updates to **the same policy**. Using `all` requires considering that adding another upstream later will create new links and pull messages from an unintended source.

### 6.3. Policy for Queue Federation

If the goal is **moving messages for distributed consumers** via queue federation, choose the right resource type and an actual existing queue:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-worker-queues '^federated\.worker\.' \
  '{"federation-upstream":"east-orders"}' \
  --priority 10 --apply-to queues
```

Difference from the exchange example: `--apply-to queues` instead of `exchanges`, and the link selects an upstream queue (defaulting to the same name as the downstream queue) to consume from when queue federation conditions are met. Queue federation **does not propagate upstream bindings** like exchange federation and **does not create broadcast copies** for every downstream.

### 6.4. When a Queue Already Has a TTL or Dead-Letter Policy

RabbitMQ normally selects **one effective user policy** per resource. If queue `federated.worker.jobs` already has a TTL policy with higher priority, a lower-priority federation policy will never take effect.

For attributes supported via policy, **combine them in a single appropriate policy** when needed:

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-worker-queues '^federated\.worker\.' \
  '{"federation-upstream":"east-orders","message-ttl":60000}' \
  --priority 10 --apply-to queues
```

`message-ttl = 60000` here is the **TTL of messages in the downstream queue**, different from the `message-ttl` upstream key in **exchange federation**, which governs messages inside the internal upstream queue. Do not confuse these two configuration layers.

Avoid creating `--apply-to all` policies with overly broad regexes just to "make sure federation works": that can affect unintended exchanges and queues.

## 7. Tuning Links: Throughput, Data Safety, and Loops

Values in the upstream definition determine how the link handles load.

### 7.1. `ack-mode` Determines When Upstream Is Acked

| Mode | When Link Acks Upstream Message | Pros | Risks |
| --- | --- | --- | --- |
| **`on-confirm`** (default) | After downstream confirms receipt of publish | Reduces message loss on link/broker failures | **Duplicates** can occur if downstream confirmed but upstream ack was lost; throughput may be lower |
| **`on-publish`** | After sending publish to downstream, before confirm arrives | Reduces wait time | Can lose messages if downstream fails to persist after upstream already acked |
| **`no-ack`** | No consumer acknowledgements used for fetching messages | Highest throughput in some cases | Can lose messages on network/link/broker faults |

**Recommendation for critical business event streams:** start with `on-confirm`, pair with idempotent consumers, and measure throughput/latency before changing. `on-confirm` only sets the confirmation boundary **between brokers**; producers on East and consumers on West still need their own publisher confirms, consumer acknowledgements, and retry handling.

For example, `eventId=order-1001` is confirmed by West, then the link drops before ACKing East. East keeps the message in the upstream buffer and may resend it after reconnect. **West can receive a duplicate**, so the reporting system needs a unique event ID/deduplication.

### 7.2. `prefetch-count` and `reconnect-delay`

`prefetch-count` bounds unacked deliveries on the link. Raising prefetch can increase throughput, but also increases RAM usage and in-flight counts, especially when West processes slowly. Measure publish rates, CPU/RAM, confirm latency, and backlog before changing it.

`reconnect-delay` adjusts the reconnect wait interval. Do not set it too low across hundreds of links, which can create continuous retry storms when upstream is unreachable. RabbitMQ docs also note a link can **stop retrying** in scenarios like rapid repeated failures, missing sources, or policies no longer requiring the link. Therefore, do not treat `reconnect-delay` as an "infinite auto-recovery guarantee for every error."

### 7.3. Exchange Federation-Specific Parameters

| Upstream Parameter | Effect | Caution |
| --- | --- | --- |
| `exchange` | Upstream exchange name; defaults to downstream name | Source exchange must exist with a compatible type |
| `max-hops` | Max federation links a message may traverse; default `1` | Does not eliminate duplicates when a graph has multiple paths to one destination |
| `queue-type` | Internal upstream queue type, default `classic`; `quorum` where supported | Changing internal queue type can delete/recreate it and lose backlog if unplanned |
| `resource-cleanup-mode` | Governs internal upstream queue cleanup when link stops; default may clean up promptly | Setting `never` preserves buffer across certain changes, requiring controlled cleanup |
| `expires` | Time in **ms** before an unused internal upstream queue is eligible for deletion while disconnected; default never expires | Small values can discard buffered backlog during long WAN outages |
| `message-ttl` | TTL (ms) for messages inside **exchange federation's** internal upstream queue | Can expire messages before link recovers; does not apply to queue federation |

Changing `queue-type`, `resource-cleanup-mode`, `expires`, or `message-ttl` on an exchange link can directly affect the internal queue and backlog on East. If event loss is unacceptable, evaluate active internal resources before editing or deleting policies/upstreams.

## 8. Observing and Managing Federation Link Lifecycle

### 8.1. Why Inspect Link Status Separately?

`upstream` and `policy` are configuration metadata. The **link** is the live connection process. For an active link, all of these must hold simultaneously:

1. Upstream/upstream set exists in the **right vhost**.
2. An effective policy matches a **real exchange/queue**.
3. The Federation plugin is running and the downstream node can connect to the upstream URI.
4. The upstream account has proper permissions, TLS/network conditions pass, and source topology is valid.

When any of these fails, `list_parameters` or `list_policies` still shows configuration, yet **no link runs successfully**.

### 8.2. CLI: Inspecting Links Per Node

```bash
# On one West node; does not automatically aggregate all cluster nodes
rabbitmqctl federation_status

# You can target individual nodes from an authorized admin host
rabbitmqctl -n rabbit@rmq-west-a federation_status
rabbitmqctl -n rabbit@rmq-west-b federation_status

# Runtime config and policies in West vhost
rabbitmqctl -p orders-prod list_parameters
rabbitmqctl -p orders-prod list_policies
```

Output from `federation_status` typically includes fields:

- `type`: `exchange` or `queue`.
- `name`, `vhost`: linked downstream resource.
- `upstream_name`: active upstream.
- `status`: `starting`, `{running, ConnectionName}`, `{shutdown, Error}`.
- `timestamp` and `connection`: link timing/connection details.

**Special note:** `rabbitmqctl federation_status` reports **links on the target node**, not cluster-wide. Exchange links can live on another node and move when a node stops; queue links stick to the node hosting the downstream queue/leader. Do not conclude "no Federation exists" just because running the command on one node returns an empty list.

### 8.3. Management UI and HTTP API

With `rabbitmq_management` and `rabbitmq_federation_management` enabled, the UI typically offers:

- **Admin → Federation Upstreams**: view/define upstreams and URIs for the selected vhost.
- **Admin → Policies**: view regex, priority, `apply-to`, and policy definition.
- **Admin → Federation Status**: view **Running Links** and link startup errors/states across the cluster.

The HTTP API supports inspecting and updating runtime parameters/policies, plus reading link status:

```http
GET /api/parameters
GET /api/parameters/federation-upstream
GET /api/policies/orders-prod
GET /api/federation-links
```

Paths containing vhosts require proper **percent-encoding** if the vhost contains special characters (e.g., `/` as `%2F`). Access the API only over HTTPS with appropriately scoped admin accounts. According to Federation documentation, **the HTTP API has limitations for managing upstream sets**; use CLI or compatible tools for those.

### 8.4. When a Link Disconnects or Relocates

Federation is designed to tolerate WAN/network interruptions, but that does not guarantee messages always arrive on time.

```mermaid
sequenceDiagram
    participant E as East upstream
    participant L as Federation link on West
    participant W as West exchange/queue
    E->>L: Message M
    L->>W: Republish M
    W-->>L: Publisher confirm
    Note over L: WAN drops before acking East
    L-xE: Upstream ack does not arrive
    Note over E: M may still remain awaiting ack
    Note over L: Reconnect per reconnect-delay
    E->>L: May redeliver M
    L->>W: M may be republished
    Note over W: Consumer needs idempotency by eventId
```

With **exchange federation**, a link can start on different nodes of the downstream cluster and relocate if its previous host dies. With **queue federation**, the link generally runs on the node holding the downstream queue, or its leader if replicated. Monitor links wherever they run and across the cluster during failover.

During prolonged disconnects, monitor the **internal upstream queue buffer**, backlog growth, `expires`/`message-ttl`, and source quotas. If the source keeps publishing, backlog grows on East until West returns; if the internal queue expires or is cleaned up, data may no longer exist to replay.

## 9. Modifying, Disabling, and Removing Links Safely

The following operations **affect live message flows**; execute them in real environments only under an observed, controlled plan.

### 9.1. Editing Upstream Endpoints or Settings

To change URI, `reconnect-delay`, or `ack-mode`, update the **existing runtime parameter using `set_parameter`** with the new JSON. This configuration change affects the running link; monitor downtime, reconnect behavior, and backlogs.

A safer option when switching to a different source cluster is to **declare a new upstream under a separate name**, verify connectivity/permissions, and then update the policy to point to the new source during a controlled maintenance window. Account for potential **duplicates** and remaining messages in the old source's internal queue.

### 9.2. Disabling Federation for a Resource

To stop federation for resources matched by policy `federate-orders`:

```bash
# Execute on downstream West, after assessing backlog and routing
rabbitmqctl -p orders-prod clear_policy federate-orders
```

Once the policy is removed, the link is no longer needed and stops. For exchange federation, the **internal upstream queue may be cleaned up according to `resource-cleanup-mode`**; deleting a policy does not mean all messages finished draining. Do not remove policies while the WAN is down and important buffers exist at the source without a data-preservation/export plan.

### 9.3. Deleting an Upstream Definition

Once no policy references the upstream and link/buffer state has been handled:

```bash
rabbitmqctl -p orders-prod clear_parameter \
  federation-upstream east-orders
```

For a named upstream set:

```bash
rabbitmqctl -p orders-prod clear_parameter \
  federation-upstream-set regional-sources
```

**Recommended order:** inventory policies and upstream sets using it → check links and backlogs → shift traffic safely → clear/update policy → verify links stopped → clear unused upstreams/upstream sets. Do not mass-delete parameters while policies still reference them.

### 9.4. Rolling Back When New Configuration Fails

Keep previous upstream/policy configurations in internal configuration management **after handling credentials as secrets**. To roll back:

1. Verify East/West clusters are up and vhost/exchange names are right.
2. Restore the prior upstream URI/parameters or repoint the policy to the old upstream.
3. Restore the policy with exact regex, priority, and `apply-to`.
4. Watch `federation_status` and Management UI until the link reports `running`.
5. Reconcile message/event IDs across systems; resolve duplicates or gaps per business procedure.

Metadata rollback **cannot recreate messages that already expired via TTL or whose internal queue was deleted**.

## 10. Troubleshooting: Link Not Running or Messages Not Arriving

| Symptom | Possible Causes | Check in Order |
| --- | --- | --- |
| Upstream exists, `federation_status` empty | No policy, policy doesn't match resource, or link is on another node | `list_policies`, `list_exchanges`/`list_queues`, Management Federation Status cluster-wide |
| Policy named properly, still no link | Downstream exchange/queue undeclared; another higher-priority policy wins | Inspect real resources and effective `policy` field |
| Link shows `shutdown` or reconnect loops | DNS/TCP failure, CA/TLS, URI, user/vhost, or missing permissions | Downstream node logs; test DNS/port, TLS; upstream user permissions |
| `ACCESS_REFUSED` creating/binding internal queue | Federation user lacks needed `configure`/`read`/`write` | Check user permissions on upstream vhost and internal resource names |
| Link `running`, yet West gets no events | Wrong exchange type/name, missing local binding, routing key mismatch, binding propagation pending | Inspect exchanges/bindings on both sides, send test event, wait for propagation |
| Link `running`, yet not copying every message | Exchange federation uses **binding-aware routing** | Expect only binding-matched messages, not total upstream publish count |
| Queue federation doesn't pull on `basic.get` | `basic.get` does not trigger cross-cluster pulling like a consumer | Use `basic.consume` consumer, check local/remote demand and queues |
| Link reconnected, duplicate messages appear | `on-confirm` with lost upstream ack; two federation paths to same target | Use message ID + dedup; inspect multi-path and policy sets |
| Changed `queue-type`/policy and lost backlog | Internal upstream queue deleted and recreated on config change | Check `resource-cleanup-mode`, backups, and migration process |
| Link runs but throughput is low | Low prefetch, high WAN latency, slow confirms, disk or queue backlog | Measure throughput, in-flight, confirm latency, buffer backlog, and resources |
| One node CLI shows no link, UI shows link | CLI inspects **node-local state** | Use Management API/UI or inspect each downstream node |
| TLS link breaks after Erlang/OTP upgrade | Changed default peer verification/cert requirements | Check CA trust, client cert/key if required, TLS URI, and logs |

### 10.1. Condensed Diagnostic Flow

```mermaid
flowchart TD
    A["West not receiving messages from East"] --> B{"Upstream in right vhost?"}
    B -- "No" --> B1["Declare federation-upstream in right place"]
    B -- "Yes" --> C{"Effective policy matches exchange/queue?"}
    C -- "No" --> C1["Check regex, apply-to, priority, existing resource"]
    C -- "Yes" --> D{"Link running on West node/cluster?"}
    D -- "No" --> D1["Inspect federation_status across nodes, logs, TLS, auth, DNS"]
    D -- "Yes" --> E{"Right topology and semantics?"}
    E -- "No" --> E1["Check bindings / routing / queue federation conditions"]
    E -- "Yes" --> F["Measure backlog, throughput, retries, message IDs, and expiry"]
```

**Do not immediately blame the Java/Spring AMQP publisher for a link failure.** At upstream, the publisher may already have received publisher confirm when the message reached East's exchange/queue; West receiving a copy is a **separate asynchronous stage** requiring its own link monitoring and downstream consumer checks.

## 11. Safe Operations and Continuous Observability

### 11.1. Security

- Use a dedicated Federation account with least-privilege permissions scoped to the exact upstream vhost/resources. Depending on federation type, the link may need permission to create internal queues and bindings, not just read access.
- Prefer `amqps://` with trusted CAs and server identity verification; in some Erlang/OTP setups, TLS federation links also require a client certificate/key depending on peer verification config.
- Protect upstream URIs because they may contain credentials. Restrict read access to runtime parameters/Management API and redact secrets from support outputs.
- Do not assume Federation is "safe" by default just because brokers are on a private network. Enforce network ACLs, TLS, and access checks like any AMQP client.
- When bridging across organizations/regions, agree on event schemas, data trust levels, and forwarded `user-id` handling (only enable `trust-user-id` when truly trusting upstream).

### 11.2. Signals Worth Monitoring

| Signal | Why Monitor It |
| --- | --- |
| Link count and `starting/running/shutdown` per vhost/upstream | Detect lost links or ineffective policies |
| TLS/auth errors, reconnect counts, link downtime | Pinpoint infra/network, credential, or certificate issues |
| Messages/s and bytes/s across link | Detect slow links and traffic shifts |
| Internal upstream queue or upstream queue backlog/bytes | Estimate data lag and disk-full/TTL risks |
| Source and link publisher confirm latency; message nacks/timeouts | Distinguish slow publishing into East from slow transfer to West |
| Message lag by `eventId`/business timestamp | Measure how fresh data really is at West |
| Duplicate IDs and consumer retry/DLQ rate | Detect redeliveries or business-processing errors after reconnect |
| CPU/RAM/disk alarms on both East and West | Resource alarms can block publishers and cause cross-system backlogs |

Set alerts when an **expected link stays out of `running` beyond a short window** or **event lag exceeds SLO**, rather than alerting solely on total message count. Expected link count depends on matching resources and attached upstreams; e.g., 3 exchanges × 2 upstreams = **6 links** in a simple topology.

### 11.3. Data Safety Principles

**Federation provides at-least-once behavior under `on-confirm`, so consumers must be idempotent.** The business key is usually a stable `eventId` in message properties/payload; record processed markers and side effects within a transaction or appropriate outbox/inbox pattern.

```text
East publisher (confirm)  ---> East exchange
                                   |
                              federation link
                         ack-mode = on-confirm
                                   |
                            West exchange/queue
                                   |
                             West consumer
                         manual ack + idempotency

Publisher confirm in East ≠ Federation transfer complete
Federation downstream confirm ≠ West business transaction complete
```

For payments, orders, inventory, or audit streams, completeness checks must include **business event ID reconciliation**, not merely checking that a link says `running`.

## 12. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Create the Right Policy Type

West vhost `orders-prod` has exchange `federated.orders.events`, and upstream `east-orders` is already created. Declare a policy affecting only this exchange.

```bash
rabbitmqctl -p orders-prod set_policy \
  federate-orders '^federated\.orders\.events$' \
  '{"federation-upstream":"east-orders"}' \
  --priority 10 --apply-to exchanges
```

**Verify:** `list_policies`, `list_exchanges name policy`, and `federation_status` (on the node hosting the link). Confirm the link is `running`, publish `orders.created` from East, and inspect the West queue.

### Exercise 2 — Why Is an Upstream Declared Yet No Link Appears?

You see `east-orders` in `list_parameters`, but downstream has not yet created exchange `federated.orders.events`. Expected outcome?

> **No link exists for that exchange yet.** An upstream parameter does not activate on its own; a real resource matching a policy and valid connectivity are required.

### Exercise 3 — Count the Links

There are 4 downstream exchanges matching a policy and an upstream set containing 3 independent upstreams. In a simple topology, how many resource/upstream pairs exist?

> **12 links** (4 × 3). Execution may be distributed across nodes of the downstream cluster.

### Exercise 4 — Choosing `ack-mode`

The system must avoid intentionally dropping messages when West temporarily goes down. Which mode should you start with, and what must clients handle?

> **`on-confirm`**. When a link disconnects before upstream ack, messages can be resent, so the West consumer needs **idempotency**; East and West still need their own confirms/acks.

### Exercise 5 — Choosing Upstream URIs

An East cluster has two nodes `east-a` and `east-b`; an independent Central cluster has `central-a`. Should all three URIs go into one upstream's `uri` array?

> **No.** A single upstream's URI array is for alternate nodes of the same cluster. Create upstream `east-orders` with two URIs and `central-orders` with one URI, then group them in an upstream set if you need both.

### Exercise 6 — Analyzing Policy Conflicts

Queue `federated.worker.jobs` has a TTL policy at priority 20 and a federation policy at priority 10, both matching. No link is created. Why, and how do you fix it?

> Because RabbitMQ applies only **the highest-priority policy**. If both TTL and federation are needed on the queue, merge the keys into a single effective policy or structure policies cleanly without equal-priority overlaps.

### Exercise 7 — Stopping Federation

You want to stop receiving events from East and remove upstream `east-orders`. What stops the link, and what must be checked first?

> Update/clear the relevant policy so the link is no longer required, check **backlog on the internal upstream queue** and `resource-cleanup-mode`, and only clear the upstream parameter once nothing references it. Clearing a policy can delete the internal queue and lose backlog.

## References

- [RabbitMQ — Exchange and Queue Federation](https://www.rabbitmq.com/docs/federation): upstream/downstream model, configuration, link status, TLS, and troubleshooting.
- [RabbitMQ — Federation Reference](https://www.rabbitmq.com/docs/federation-reference): upstreams, upstream sets, `ack-mode`, `prefetch-count`, `reconnect-delay`, `max-hops`, internal queue options.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): binding-aware routing, upstream buffering, loops, and exchange federation semantics.
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues): message movement conditions, local queue consumers, and `basic.get` limits.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): priority, `apply-to`, and combining multiple configuration keys.
- [RabbitMQ — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_parameter`, `list_parameters`, `set_policy`, `clear_policy`, and `clear_parameter`.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): AMQPS connections and client-side certificate verification.

**Key takeaway:** **upstream defines where to fetch messages, policy decides which resources are federated, and link is the live connection that must be observed.** Between two independent RabbitMQ systems, choose exchange or queue federation deliberately, manage policies per vhost, prefer `on-confirm` for critical flows, monitor links alongside backlogs, and handle duplicates with idempotency.
