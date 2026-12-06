# Choosing Federation, Shovel, or a Relay Application in RabbitMQ

When an enterprise operates two systems across two data centers or geographic regions, the requirement to "send messages from RabbitMQ A to RabbitMQ B" sounds simple. However, the question **why are we transferring them?** determines the architecture:

- If consumer groups in multiple regions need to receive the **same event stream** while still managing RabbitMQ independently, choose **exchange federation**.
- If consumers should be served wherever pending work sits and you want to balance consumption demand across brokers, consider **queue federation**.
- If you need **continuous or one-time movement** of messages from a known queue to another queue/exchange without interpreting business payloads, usually choose **Shovel**.
- If you need **schema transformation, sensitive-data masking, REST API calls, business classification, database/outbox writes, or custom rules**, build a **relay application (custom bridge/relay)**.

Choosing the wrong mechanism causes subtle bugs: events get **consumed away from the source** when they should have been copied, messages crossing a WAN are not idempotent, a federated queue receives no jobs because upstream still has local consumers, or a custom bridge ACKs the source before the destination broker actually persists the message.

This lesson belongs to the **Multi-System Connectivity** chapter of the RabbitMQ module. We will compare all three options, configure a two-independent-broker lab over AMQP 0-9-1, and analyze reliability, security, and data transformation with Java/Spring AMQP. Commands reference RabbitMQ 4.x, particularly RabbitMQ 4.4 documentation; verify your running broker version before applying them.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish a **RabbitMQ cluster** from **Federation, Shovel, and a bridge application**.
- Choose accurately between **exchange federation** and **queue federation**, without calling both "queue replication."
- Understand the `upstream`/`downstream` relationship and which side initiates federation connections.
- Distinguish **copying an event stream** from **moving/competing to consume work**.
- Configure federation upstreams and policies, dynamic shovels, and `on-confirm` ack mode.
- Write a Java Client bridge skeleton forwarding messages from queue A to exchange/queue B under business rules.
- Explain why ack/confirm does not provide exactly-once delivery across two brokers.
- Evaluate WAN partitions, ordering, routing, DLQs, TTL, replay, backpressure, and security.
- Design tests for network cuts, destination shutdowns, relay restarts, and duplicate/lost message verification.
- Build a decision matrix for migrations, multi-region setups, event analytics, and B2B integration.

## 2. Three Inter-System Connectors Are Not a Cluster

RabbitMQ **clustering** merges nodes into a single logical broker: users, vhosts, exchanges, and metadata are shared; quorum queues/streams replicate inside the cluster. Nodes in one cluster require compatible versions and stable, low-latency LAN-grade networking.

By contrast, **Federation/Shovel** connects **independent brokers/clusters**, each with its own accounts, vhosts, queues, and upgrade cycles, over AMQP client connections that tolerate intermittent drops. A **relay application** also uses independent connections while managing forwarding flow in Java, Spring AMQP, or another language.

```mermaid
flowchart TB
    subgraph A["System A — Separate RabbitMQ cluster"]
      AP["Producer A"] --> AX{{"orders.events"}}
      AX --> AQ["orders.bridge"]
    end
    subgraph B["System B — Separate RabbitMQ cluster"]
      BX{{"orders.events"}} --> BQ["billing.orders"]
      BQ --> BC["Consumer B"]
    end
    AX -. "Exchange Federation: copy stream" .-> BX
    AQ -. "Shovel / custom bridge: consume then republish" .-> BX
```

The dashed lines are **alternatives**, not meant to be enabled simultaneously for the same message. If you both federate an exchange and shovel a queue carrying the same event, downstream can receive two unexpected copies.

| Criterion | Cluster | Federation | Shovel | Relay Application |
| --- | --- | --- | --- | --- |
| Endpoints | One logical cluster | Independent brokers/clusters | Independent brokers/clusters | Independent brokers/clusters or HTTP/DB/bus |
| Flaky WAN links | Not an ideal assumption | Supports asynchronous links | Supports reconnect/AMQP acknowledgements | Depends on implementation |
| Routing/forwarding logic | Internal to broker | Per exchange/queue federation | Consume and republish per configured route | Custom-designed and coded |
| Business JSON/DTO transformation | No | No | Not primary purpose | **Yes** |
| Configured via policy/runtime parameter | Not for cross-broker | **Yes** | Dynamic shovel **yes** | No, via application code/config |
| Lifecycle/state | Cluster administration | Federation links | Shovel workers | App deployment/observability |
| Cross-system exactly-once | Not its purpose | Not automatic | Not automatic | Not automatic without transactions/idempotency |

**Do not stretch a cluster across multiple regions just to move a few event types.** Keeping separate clusters with federation, shovel, or a well-bounded bridge reduces network coupling and deployment lockstep.

## 3. Federation: Two Fundamentally Different Models

Federation is provided by the `rabbitmq_federation` plugin. Links are established from **downstream** to one or more declared **upstreams**; upstream URI and policy configuration live on the **downstream side**. "Upstream" is the data source, not necessarily the side initiating TCP connections.

### 3.1. Exchange Federation — **Copy a Publish Stream**

Both clusters define exchanges in the same role, such as `orders.events`. Cluster B marks its exchange federated to cluster A (upstream). Messages published to exchange A can travel across the link to exchange B **if they match routing/binding demand downstream**.

```mermaid
flowchart LR
    P["Order service"] --> XA{{"A: orders.events<br/>topic"}}
    XA --> QA["A: local.audit"]
    XA -. "Federation link<br/>copy per downstream bindings" .-> XB{{"B: orders.events<br/>topic"}}
    XB --> QB["B: billing.orders"]
    XB --> QC["B: analytics.orders"]
```

Characteristics:

- **Source does not lose messages because downstream gets a copy:** messages published in A still route to A's local queues; federation creates a matching copy stream to B.
- Exchange federation **propagates bindings** from downstream to upstream to avoid transferring unneeded messages. It **does not mirror historical exchange traffic** (exchanges do not store past messages).
- If B has no matching binding/queue, do not expect A's messages to cross the WAN.
- Well suited for **regional pub/sub**, multi-site event fan-out, and warm standby when paired with proper retention/routing.
- Keep exchange types compatible on both ends; the **default exchange `""` cannot be federated**.
- In complex topologies, `max-hops` limits traversal across federation links, yet **multiple paths to the same destination can still produce duplicates**.

**Good fit:** Two operational domains need independent `orders.created` analytics. Consumers in both A and B need to see the events rather than splitting work from one queue.

### 3.2. Queue Federation — **Move Work Based on Consumer Demand**

Queue federation links peer queues across brokers. It **does not copy every message to every queue**. A downstream queue pulls messages from upstream **when it has no local messages left, has active consumers needing work, and upstream has transferable spare work**; local consumers where messages already sit take priority.

```mermaid
flowchart LR
    PA["Producer in A"] --> QA[("A: jobs.shared")]
    CA["Consumer A"] <-->|"prioritizes local consumption"| QA
    QA -. "Moves only when B needs work<br/>and upstream has spare messages" .-> QB[("B: jobs.shared")]
    QB --> CB["Consumer B"]
```

Common misconceptions:

1. If A still has local consumers draining jobs, B will not automatically pull everything from A; **queue federation cannot serve as a scheduled 1:1 copier**.
2. Queue federation models **one distributed logical work queue** or certain blue-green migrations; it is not intra-cluster queue replication/quorum.
3. Queue federation **does not propagate queue bindings** like exchange federation. Manage routing/topology on both sides.
4. `basic.get` (synchronous polling) on the downstream queue **does not actively pull messages from upstream when the local queue is empty**; use `basic.consume`/long-lived consumers for demand-driven federation.
5. Across multiple hops or paths, **global ordering is not guaranteed**. TTL and queue limits apply independently per queue; TTL may reset when a message moves.

**Good fit:** Worker pools in two sites process shared tasks; when B has capacity and A lacks local consumers, B picks up part of the work. If the business requires **every site to receive every event**, this is the wrong choice.

### 3.3. Comparing Both Federation Types

| Behavior | Exchange Federation | Queue Federation |
| --- | --- | --- |
| Linked unit | Exchange → exchange | Queue → queue |
| Goal | Copy routed publish event stream | Move messages per consumer demand |
| Local consumers on A | Do not prevent B from getting binding-matched copies | Prioritized to consume messages on A |
| Downstream bindings | Propagated/optimized upstream | Queue bindings not propagated |
| Best for | Regional pub/sub, analytics fan-out | Workload sharing, certain migrations |
| Can reorder/duplicate | Yes, across multiple paths/retries | Yes, across transfer paths/retries |
| Guarantees all historical messages | **No** | **No** |

## 4. Shovel: **Actively Pumping** from One Source to One Destination

The `rabbitmq_shovel` plugin runs a "message pump": it connects to source and destination, consumes from a queue (or configured source topology), republishes at the destination, and acknowledges the source according to `ack-mode`. Shovel fits when you know the **exact source, destination, and direction**, without inspecting JSON contents.

```mermaid
flowchart LR
    P["Producer A"] --> QA[("A: migration.pending")]
    QA --> S["RabbitMQ Shovel<br/>consume + republish"]
    S --> QB[("B: migration.pending")]
    QB --> C["Consumer B"]
```

Unlike exchange federation, when configured with a source queue, Shovel **consumes messages out of the source queue** upon successful transfer per `ack-mode`. If another consumer reads the same queue A, both are **competing consumers**; neither gets a private copy of every message. To both consume locally and forward an independent copy to B, use **two source queues** with separate bindings or exchange federation.

### 4.1. Where Does Shovel Shine?

- Moving messages one way from an old broker to a new broker, including migrations/blue-green cutovers with clear boundaries.
- Draining queue backlogs across vhosts or clusters, e.g., `orders.retry-old` → `orders.retry-new`.
- Connecting brokers with independent versions/upgrade schedules, including over WAN.
- Bridging AMQP 0-9-1 ↔ AMQP 1.0 across supported protocol/endpoint pairs.
- Forwarding by configured routing key or destination without deploying a Java microservice solely to republish.

From RabbitMQ 4.2, **local shovels** use internal APIs for transfers within the same cluster rather than client AMQP connections to another broker. Those options are version-dependent and differ from using Shovel across two independent brokers.

### 4.2. Dynamic Shovel vs. Static Shovel

| Feature | Dynamic Shovel | Static Shovel |
| --- | --- | --- |
| How declared | Runtime parameter, CLI/API/UI | `advanced.config` on node |
| Start/stop/edit | No node restart needed when changing definitions | Config edits may require restart |
| Export/import definitions | Supported via broker definitions | Managed via configuration files |
| Suitable for | Most modern use cases, automation/migration | Specific static Erlang config setups |
| Recommendation | **Default preference** | Choose only with clear operational reason |

A dynamic shovel is scoped to a vhost for **runtime parameter management**, yet `src-uri` and `dest-uri` can point to **two completely different vhosts/clusters**. It is not restricted to intra-vhost transfers.

### 4.3. Three Shovel Acknowledge Modes

| `ack-mode` | When Source Is Acked | Result When Dest/Network Fails |
| --- | --- | --- |
| `on-confirm` (default) | After destination **confirms publish** | Aims for at-least-once; duplicates possible if confirm/ack lost |
| `on-publish` | After sending publish to destination, **without waiting for confirm** | Can lose messages if publish is not accepted by destination broker |
| `no-ack` | Source uses automatic ack | Faster, but risks losing messages on relay/destination faults |

**For business data, prefer `on-confirm`.** Still, publisher confirm proves only that the destination broker handled the publish; it **does not prove consumer B finished**, and **unroutable** publishes to exchanges without matching bindings must still be checked. Targeting predeclared queues directly makes misrouting risks easier to control.

### 4.4. Shovel Is Not an ETL Engine

Shovel can override destination exchange/routing keys and a few message properties; it **does not run Java code to parse JSON, call pricing APIs, transform complex schemas, or update business tables**. If the requirement is `CustomerV1 → CustomerV3` with validation/quarantine, choose a relay application or dedicated transformation pipeline.

## 5. Relay Application: When Should You Build a Custom Bridge?

A **custom bridge** is an application reading messages from A, processing them under organizational rules, and publishing to B. You can use Java Client, Spring AMQP (`@RabbitListener` + `RabbitTemplate`), Node.js, Python, or external integration stacks.

```mermaid
flowchart LR
    A[("A: old.customer.events")] --> BR["Bridge service<br/>validate → transform → enrich<br/>filter → redact"]
    BR --> B{{"B: customers.v2"}}
    B --> QB[("B: crm.customer.sync")]
    BR -. "invalid / unsupported" .-> DLQ[("A: bridge.quarantine")]
```

### Capabilities Only Application Code Handles Well

- **Versioned schema evolution:** e.g., legacy `customer.name` → new `customer.firstName/lastName`, handling non-derivable fields.
- **Enrichment** from databases or REST APIs, plus sensitive-data masking/redaction.
- **Dynamic classification:** routing driven by payload, config, or tenant/permissions.
- **Bridging non-plugin protocols:** RabbitMQ → Kafka, HTTP API, S3, gRPC, database, webhook.
- **Custom error workflows:** validation, reason-tagged DLQ/quarantine, bounded retries, manual replay.
- **Transactional outbox/inbox:** committing DB changes and outbound intent together, deduplicating by business keys.
- **Auditing and tracing:** correlation IDs, business logs, count checks, and reconciliation reports.

### Cost of a Custom Bridge

A self-written bridge must implement connection recovery, publisher confirms, mandatory returns, source acknowledgements, retry/backoff, dead-lettering, idempotency, scaling, concurrency, resource limits, security, and metrics. **If you only need to move raw messages between two queues**, Shovel requires less code and lower operational risk.

**A bridge does not automatically provide exactly-once** even with Spring Boot and database transactions. Source RabbitMQ ack and destination RabbitMQ publish are two independent resources. If destination receives the message and source ACK is lost, source redelivers; downstream must be idempotent using a stable `eventId`.

## 6. Decision Matrix: Pick by Objective

| Need | Preferred Option | Why | What to Test |
| --- | --- | --- | --- |
| Two regions need the **same event stream** | **Exchange Federation** | Copies matching stream per downstream bindings | Fan-out, reconnects, duplicates, TTL |
| Share one logical queue's work by **consumer demand** | **Queue Federation** | Moves work when elsewhere needs it, favors local consumers | When local consumer runs, `basic.consume`, reordering |
| Move backlog queue A → queue B **unchanged** | **Shovel `on-confirm`** | Consumes then republishes; simple to operate | Ack/confirm, replay on network drops |
| Move across vhosts or clusters with fixed destination | **Shovel** | Explicit source/dest config | Permissions, queue types, data safety |
| Supported AMQP 0-9-1 → AMQP 1.0 bridge | **Shovel** | Supports both protocols | Headers/properties/type mapping |
| Forward RabbitMQ → HTTP/Kafka/DB | **Relay application** | Shovel/Federation are not arbitrary multi-protocol connectors | Error semantics, backpressure, dead-letter |
| Change JSON schema, enrich, redact, authorize | **Relay application** | Needs business logic | Contract tests, quarantine, idempotency |
| Cross-WAN warm standby data | **Exchange Federation + clear DR plan** | Replicates stream by routing, asynchronously | Retention, consistency, RPO/RTO, replay |
| *Bidirectional* sync with conflict resolution | **Custom app design** (possibly using federation as transport) | Transport never resolves business conflicts | Conflicts, ordering, loops, idempotency |
| Intra-LAN node replication for RabbitMQ nodes | **Quorum queue/cluster** | Intra-cluster HA problem, not bridging | Quorum, failover, publisher confirms |

**Quick rule:** need to *distribute events across brokers* → Federation; *move messages along a fixed route* → Shovel; *interpret and transform message meaning* → application. Then evaluate reliability, routing, and topology constraints rather than guessing or picking a plugin just for "less code."

## 7. Preparing the Lab: Two **Independent** RabbitMQ Brokers

To observe differences, use two separate RabbitMQ brokers/clusters. Do not run `join_cluster` between them.

| Property | Source A | Destination B |
| --- | --- | --- |
| AMQP URI (lab example) | `amqp://source-broker:5672/integration_lab` | `amqp://dest-broker:5672/integration_lab` |
| Vhost | `integration_lab` | `integration_lab` |
| Event topic exchange | `lab.orders.events` | `lab.orders.events` |
| Local queue for exchange federation | `lab.orders.audit` | `lab.orders.remote` |
| Queue for Shovel | `lab.transfer.source` | `lab.transfer.destination` |
| Connector user | Minimal permissions to consume/declare | Minimal permissions to publish/declare |

**Identical vhost names do not merge two brokers:** each vhost on broker A or B is an independent namespace. If both lab brokers run on one host, map different AMQP ports (e.g., 5672 and 5673) and distinct Management UI ports. Names `source-broker`/`dest-broker` are **hypothetical** hostnames within the same container/lab network; adjust to real DNS.

### 7.1. Create Lab Vhosts and Users

Run on **each lab broker** with its respective admin account:

```bash
# On broker A or B (not a single command for both):
rabbitmqctl add_vhost integration_lab

# Create dedicated connector users (if not already present).
# Never use production passwords or store secrets in Git.
rabbitmqctl add_user lab_link_user 'CHANGE_THIS_LAB_ONLY'

# Broad grants here only to keep lab focus on routing;
# production must use least-privilege regex permissions.
rabbitmqctl set_permissions -p integration_lab \
  lab_link_user '.*' '.*' '.*'
```

**In real deployments:** Federation/Shovel opens AMQP connections like any normal client. Source needs queue read/topology rights used by the plugin; destination needs publish/configure rights as required. Use TLS (`amqps://`), client authentication, scoped vhost/regex permissions, and separate credentials. If runtime parameter URIs contain passwords, they can appear in exported definitions, UI, or logs; restrict definitions access and use secure secret provisioning.

### 7.2. Declare Topology Before Enabling Connectors

For exchange federation, declare:

```text
A:
  topic exchange  lab.orders.events
  queue           lab.orders.audit
  binding         lab.orders.events --orders.#--> lab.orders.audit

B:
  topic exchange  lab.orders.events
  queue           lab.orders.remote
  binding         lab.orders.events --orders.created--> lab.orders.remote
```

For Shovel, declare two **separate** queues:

```text
A: lab.transfer.source        (source queue)
B: lab.transfer.destination   (destination queue)
```

To create topology via Java Client on each broker:

```java
// Run on broker A, channel connected to integration_lab:
channel.exchangeDeclare("lab.orders.events", "topic", true);
channel.queueDeclare("lab.orders.audit", true, false, false, null);
channel.queueBind("lab.orders.audit",
        "lab.orders.events", "orders.#");
channel.queueDeclare("lab.transfer.source", true, false, false, null);

// Run on broker B, separate channel connected to integration_lab:
channel.exchangeDeclare("lab.orders.events", "topic", true);
channel.queueDeclare("lab.orders.remote", true, false, false, null);
channel.queueBind("lab.orders.remote",
        "lab.orders.events", "orders.created");
channel.queueDeclare("lab.transfer.destination",
        true, false, false, null);
```

This Java snippet shows **two scripts running on two different connections**, not declarations executed together on one channel. A durable queue does not automatically make messages persistent: publishers must set persistence and confirms as required.

## 8. Configuring **Exchange Federation** on Broker B

Exchange federation configures the plugin and policies **on downstream B**. Upstream A is not configured to "push to B," though it must allow B's link to connect over AMQP.

### 8.1. Enable the Plugin on B

```bash
# On RabbitMQ B; if B is a cluster, enable on all B nodes.
rabbitmq-plugins enable rabbitmq_federation

# Optional: add the federation tab in Management UI.
rabbitmq-plugins enable rabbitmq_federation_management
```

### 8.2. Declare Upstream A

```bash
# Run on B. Lab URI has a sample password; replace in test environment only.
# -p is the vhost holding the upstream definition and downstream exchange on B.
rabbitmqctl set_parameter -p integration_lab \
  federation-upstream lab-source-a \
  '{"uri":"amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@source-broker:5672/integration_lab","ack-mode":"on-confirm","max-hops":1}'
```

Properties:

- `uri`: upstream A endpoint, including source vhost. In production, typically `amqps://` or an endpoint list for multiple nodes of **the same upstream cluster**.
- `ack-mode=on-confirm`: link maintains safe acknowledgement ordering; does not enable exactly-once across brokers.
- `max-hops=1`: limits federation link hops for exchange messages; helps prevent unexpected cyclic/multi-hop paths.

Defining an upstream **does not make exchange B federated by itself**; a policy targeting the exchange is needed.

### 8.3. Apply the Policy to the Exact Exchange Name

```bash
# On broker B:
rabbitmqctl set_policy -p integration_lab lab-federate-orders \
  '^lab\.orders\.events$' \
  '{"federation-upstream":"lab-source-a"}' \
  --priority 10 \
  --apply-to exchanges
```

For a single named upstream, `federation-upstream` is the valid key. To connect to **multiple distinct upstreams**, use `federation-upstream-set` with a declared set or `all`. Never specify both `federation-upstream` and `federation-upstream-set` in the same policy.

### 8.4. Inspect the Link and Publish Test Events

```bash
# On broker B:
rabbitmqctl list_parameters -p integration_lab
rabbitmqctl list_policies -p integration_lab
rabbitmqctl federation_status
```

On broker A, publish three events to `lab.orders.events`:

```text
routing key = orders.created
routing key = orders.paid
routing key = payments.created
```

Expected results when the link is running, queues/bindings are correct, and no consumer immediately drains messages:

| Routing Key | A: `lab.orders.audit` bound `orders.#` | B: `lab.orders.remote` bound `orders.created` |
| --- | :---: | :---: |
| `orders.created` | Yes | Yes |
| `orders.paid` | Yes | No |
| `payments.created` | No | No |

**Why:** B only demands the `orders.created` stream per its declared binding; federation does not copy every message. `orders.paid` is still consumed in A if A's consumers need it; B has no matching queue binding so it does not receive it.

When the A↔B link is interrupted, new messages may be held in federation-managed **upstream link queues** subject to TTL, `expires`, queue type, link topology, and whether bindings had already propagated. **Infinite retention cannot be promised** across multi-day outages; test backlog/retention and monitor link queues. Exchange federation also **never revives messages published before the link/queue/binding existed**.

### 8.5. Remove Lab Config Afterward

```bash
# On broker B, clean up only config created for the lab vhost.
rabbitmqctl clear_policy -p integration_lab lab-federate-orders
rabbitmqctl clear_parameter -p integration_lab \
  federation-upstream lab-source-a
```

Clearing policies/parameters **does not delete business queues or already-transferred messages**. When stopping a production link, plan cutover/backup/replay and decide how to handle any backlog left in link queues.

## 9. When Do You Need **Queue Federation** Instead of Exchange Federation?

If both A and B have queue `lab.jobs.shared`, workers at each site prefer local broker work and only want to **borrow work from the other site when idle**, queue federation is a candidate.

### 9.1. Basic Configuration on B

```bash
# On B, with rabbitmq_federation enabled.
rabbitmqctl set_parameter -p integration_lab \
  federation-upstream lab-work-a \
  '{"uri":"amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@source-broker:5672/integration_lab"}'

# Match only lab.jobs.shared and apply only to QUEUES.
rabbitmqctl set_policy -p integration_lab lab-federate-jobs \
  '^lab\.jobs\.shared$' \
  '{"federation-upstream":"lab-work-a"}' \
  --priority 10 \
  --apply-to queues
```

Create same-named queues on both A and B and use `basic.consume` on B. While A still has a local consumer, federation may **not move work** to B even if A has queued messages; that is **intended behavior**, not necessarily a broken link.

Avoid applying **both exchange federation and queue federation uncontrollably** to the same queue: messages may get copied by exchange federation and then moved again by queue federation, creating confusing duplicates. Assign one mechanism per data stream and test paths explicitly.

### 9.2. Test Proving Queue Federation Is "On Demand"

1. Create `lab.jobs.shared` on A and publish a batch of messages.
2. Start a local consumer on A; on B, create the matching queue, federation policy, and a consumer. Observe how A gets priority and when B starts receiving work.
3. Stop **consumer A** (without deleting the queue), keeping consumer B waiting. Observe B beginning to pull transferable work as needed.
4. Track each message's `messageId`; do not treat a redelivered event as a "new message" if the broker redelivers.
5. Call `basic.get` on B when the local queue is empty and **no consumer is subscribed**: do not expect it to contact upstream to fetch messages.

**Goal:** Prove queue federation differs from Shovel **actively draining messages from source** and from exchange federation **copying events by routing**.

### 9.3. Clear Queue Federation Policy After Lab

```bash
rabbitmqctl clear_policy -p integration_lab lab-federate-jobs
rabbitmqctl clear_parameter -p integration_lab \
  federation-upstream lab-work-a
```

If another exchange federation policy exists, clearing `lab-federate-jobs` leaves it untouched. Before stopping in production, check where messages sit (A or B) and what consumers are processing; queue federation **moved** messages, so removing the link will not "move back" messages already transferred to B.

## 10. Dynamic Shovel: Moving a Queue from Broker A to Broker B

This is the clearest example when the requirement is **"take messages from an old queue and move them to a new queue unchanged."** Both queues were created in section 7:

```text
A/integration_lab : lab.transfer.source       (existing queue)
B/integration_lab : lab.transfer.destination  (existing queue)
```

Enable the Shovel plugin only on the **Shovel-hosting cluster**, chosen here as broker B:

```bash
# On RabbitMQ B:
rabbitmq-plugins enable rabbitmq_shovel

# Optional: Shovel status management tab in Management UI.
rabbitmq-plugins enable rabbitmq_shovel_management
```

### 10.1. Create a Dynamic Shovel via Runtime Parameter

```bash
# On broker B, vhost hosting the Shovel definition.
# URIs/passwords are LAB examples only; replace with secure config.
rabbitmqctl set_parameter -p integration_lab shovel lab-a-to-b \
  '{
    "src-protocol": "amqp091",
    "src-uri": "amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@source-broker:5672/integration_lab",
    "src-queue": "lab.transfer.source",
    "src-predeclared": true,
    "dest-protocol": "amqp091",
    "dest-uri": "amqp://lab_link_user:CHANGE_THIS_LAB_ONLY@dest-broker:5672/integration_lab",
    "dest-queue": "lab.transfer.destination",
    "dest-predeclared": true,
    "ack-mode": "on-confirm",
    "src-prefetch-count": 100,
    "reconnect-delay": 5
  }'
```

Important fields:

| Field | Meaning | Why Needed |
| --- | --- | --- |
| `src-protocol`/`dest-protocol` | Endpoint protocol type, here `amqp091` | Avoid confusing AMQP 0-9-1 with AMQP 1.0 |
| `src-uri` | Source broker/vhost A | Source endpoint and credentials |
| `src-queue` | Queue Shovel consumes from | Work queue source, not upstream exchange |
| `src-predeclared=true` | Expects source queue already declared | Prevents auto-creating wrong classic queue type |
| `dest-uri` | Destination broker/vhost B | Destination endpoint and credentials |
| `dest-queue` | Destination queue | Publishes directly to queue by name |
| `dest-predeclared=true` | Expects destination queue to exist | Preserves application topology/quorum queue |
| `ack-mode=on-confirm` | ACKs source only after dest publisher confirm | Chooses at-least-once over easy message loss |
| `src-prefetch-count=100` | Bounds unacked in-flight deliveries from source | Avoids buffering too many messages over slow WAN |
| `reconnect-delay=5` | Retry delay after disconnect | Prevents reconnect storms |

**Why use `src-predeclared`/`dest-predeclared`?** If a queue does not exist and no queue arguments are given, some Shovel configs **auto-declare a classic durable queue**. If the architecture calls for a quorum queue, that creates the wrong topology. Predeclared requires the right queue type/arguments to exist before Shovel operates.

For sensitive data, replace `amqp://` with `amqps://`, configure TLS CA/client certificates per RabbitMQ/Erlang client URI rules, and grant least-privilege permissions. Never copy commands with real passwords into shell history or shared docs.

### 10.2. Monitoring and Operating Shovel

```bash
# On broker B:
rabbitmqctl shovel_status --formatter=pretty_table

# View dynamic runtime parameter definitions in vhost:
rabbitmqctl list_parameters -p integration_lab

# Test restarting Shovel after confirming no loss on source/destination:
rabbitmqctl restart_shovel lab-a-to-b

# Stop/delete Shovel definition AFTER cutover, without deleting source queue:
rabbitmqctl clear_parameter -p integration_lab shovel lab-a-to-b
```

Management HTTP API (if management plugin is enabled):

```text
GET    /api/shovels
GET    /api/shovels/integration_lab
PUT    /api/parameters/shovel/integration_lab/lab-a-to-b
DELETE /api/parameters/shovel/integration_lab/lab-a-to-b
```

Special vhost names like `/` must be URL-encoded as `%2F`. The API endpoint creating a dynamic shovel expects JSON with a `value` key wrapping the configuration object; do not send a raw body missing the wrapper.

### 10.3. Message Transfer Results

1. Publish two messages into **source queue** `lab.transfer.source` on A (e.g., via default exchange with queue name as routing key). Give each a distinct `messageId` and mark persistent if needed.
2. When Shovel runs, it consumes messages from queue A, publishes them to queue B, and receives publisher confirms from B.
3. Once broker A receives the source ACK, ready message count on queue A drops.
4. Queue B receives the messages; if no consumer is attached yet, its ready count increases.
5. When B temporarily stops, Shovel disconnects, retries, and **does not ACK source before valid confirms**. Unacked messages become eligible for redelivery by A after reconnect.

**Verify by event IDs:** during a fault between destination confirm and source ACK, the same logical event can exist on B and then be transferred again from A. Shovel `on-confirm` prioritizes avoiding loss, **not eliminating duplicates completely**.

### 10.4. Targeting an Exchange/Routing Key Instead of a Queue

Shovel can also publish to exchange B:

```json
{
  "src-protocol": "amqp091",
  "src-uri": "amqp://SOURCE_LAB_URI",
  "src-queue": "lab.transfer.source",
  "src-predeclared": true,
  "dest-protocol": "amqp091",
  "dest-uri": "amqp://DEST_LAB_URI",
  "dest-exchange": "lab.orders.events",
  "dest-exchange-key": "orders.created",
  "ack-mode": "on-confirm"
}
```

This is an **illustrative JSON sample**, not a runnable URI: replace `SOURCE_LAB_URI`/`DEST_LAB_URI` with valid URIs. Target `lab.orders.events` must **be predeclared** and bound to a receiving queue. Never set `dest-queue` and `dest-exchange` together.

**Critical risk:** publisher confirm can ACK a publish to an exchange that **routes to no queue**. When data must have a destination home, prefer a predeclared target queue or verify routing topology/mandatory-return handling as supported by plugin/version. Never treat `on-confirm` alone as proof consumer B received the message.

### 10.5. Moving *N* Messages and Stopping

Dynamic Shovel supports `src-delete-after` for moving **N messages** and then auto-deleting its definition, as well as `src-delete-after-duration` to stop after a configured duration (depending on Shovel type). Enabling this creates a **bounded migration job**, not a guarantee that subsequent messages will be transferred.

Before using in production:

- Snapshot backlog counts and new producer rates; avoid "finishing N" while the source keeps receiving new data.
- With `src-delete-after=queue-length`, Shovel reads source queue length at startup to decide how many to move; it does not freeze producers. `src-delete-after-duration` runs from source connect time and can reset on reconnect, rather than acting as a global fault-independent deadline.
- Verify destination holds all expected messages by ID reconciliation, not just a counter.
- Decide when to stop publishing to A, switch consumers to B, and delete the Shovel.
- Record cutover timestamp, unconfirmed messages, and the rollback plan.

## 11. Writing a Relay Application with Java Client

When a bridge must **validate contracts and transform schemas** before publishing to B, custom code makes sense. Example:

```text
A queue: lab.bridge.source
Body v1: {"eventId":"evt-201","orderId":"O-201","amountMinor":5000}

Bridge:
  1. Verify JSON/event ID/amount.
  2. Map to v2 object, adding sourceSystem and schemaVersion.
  3. Publish persistent message to B.
  4. Wait for destination confirm (and check unroutable).
  5. Ack A after all checks succeed.

B queue: lab.bridge.destination
Body v2: {"eventId":"evt-201","schemaVersion":2,
          "sourceSystem":"legacy-A","orderId":"O-201",
          "amountMinor":5000}
```

### 11.1. Error Flow to Handle

```mermaid
flowchart TD
    A[("Source queue A")] --> D["Bridge consume<br/>manual ack"]
    D --> V{"JSON/schema valid?"}
    V -->|"No"| Q["Quarantine/DLQ<br/>audit cause"]
    V -->|"Yes"| T["Transform / redact"]
    T --> B["Publish destination B<br/>persistent + mandatory"]
    B --> CF{"Destination confirm<br/>and valid route?"}
    CF -->|"Yes"| ACK["ACK source after success"]
    CF -->|"Uncertain / timeout"| R["NACK/requeue source<br/>bounded retry/backoff"]
    ACK --> I["Downstream idempotent<br/>by eventId"]
```

**Never ACK source before knowing destination outcome.** If the client ACKs A and publishing to B fails, the message can be lost from processing. If publishing to B succeeds and the bridge crashes before ACKing A, A can redeliver and B sees a duplicate; consumer B must deduplicate.

### 11.2. Single-Message Java Lab Example with JSON Validation

This is a **bounded prototype**: it processes one message with `basicGet` to isolate ACK timing; **never use `basicGet` polling for a production bridge**. Production apps should use `basicConsume` with bounded prefetch, concurrency, and lifecycle management.

Example dependencies: `com.rabbitmq:amqp-client`, Jackson 2 `com.fasterxml.jackson.core:jackson-databind`, Java 17+. Queues `lab.bridge.source` and `lab.bridge.destination` **already exist**; do not use production data or credentials.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OneMessageBridgeLab {
    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env " + name);
        }
        return value;
    }

    private static ConnectionFactory factory(String uri) throws Exception {
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        return f;
    }

    private static byte[] toVersion2(
            byte[] payload, String expectedEventId) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        JsonNode old = mapper.readTree(payload);
        if (old == null || !old.isObject()
                || !old.path("eventId").isTextual()
                || !expectedEventId.equals(old.path("eventId").asText())
                || !old.path("orderId").isTextual()
                || old.path("orderId").asText().isBlank()
                || !old.path("amountMinor").isIntegralNumber()
                || old.path("amountMinor").asLong() < 0) {
            throw new IllegalArgumentException("Invalid v1 contract");
        }

        ObjectNode next = mapper.createObjectNode();
        next.put("eventId", expectedEventId);
        next.put("schemaVersion", 2);
        next.put("sourceSystem", "legacy-A");
        next.put("orderId", old.path("orderId").asText());
        next.put("amountMinor", old.path("amountMinor").asLong());
        return mapper.writeValueAsBytes(next);
    }

    public static void main(String[] args) throws Exception {
        var srcFactory = factory(required("BRIDGE_SOURCE_AMQP_URI"));
        var dstFactory = factory(required("BRIDGE_DEST_AMQP_URI"));

        try (Connection srcConn = srcFactory.newConnection();
             Connection dstConn = dstFactory.newConnection();
             Channel src = srcConn.createChannel();
             Channel dst = dstConn.createChannel()) {

            dst.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            // Lab: strictly ONE in-flight message on destination channel.
            dst.addReturnListener((code, reason, exchange, key, props, bytes) ->
                    returned.set(true));

            GetResponse delivery = src.basicGet("lab.bridge.source", false);
            if (delivery == null) {
                System.out.println("Source queue is empty");
                return;
            }

            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProps().getMessageId();
            byte[] output;

            try {
                if (eventId == null || eventId.isBlank()) {
                    throw new IllegalArgumentException("Missing messageId");
                }
                output = toVersion2(delivery.getBody(), eventId);
            } catch (Exception invalidPayload) {
                // Permanent contract error: requires DLX/DLQ or quarantine.
                src.basicReject(deliveryTag, false);
                System.err.println("Rejected invalid v1 message: " +
                        invalidPayload.getClass().getSimpleName());
                return;
            }

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .build();

            try {
                dst.basicPublish(
                        "", "lab.bridge.destination",
                        true, // mandatory: request return if unroutable.
                        props, output);

                dst.waitForConfirmsOrDie(5_000);
                if (returned.get()) {
                    throw new IllegalStateException("Destination unroutable");
                }
            } catch (Exception publishFailure) {
                // Unsure if B received it? Do NOT ACK A.
                // Illustrative only; production uses bounded retry/backoff.
                src.basicNack(deliveryTag, false, true);
                throw publishFailure;
            }

            // Ack OUTSIDE publish catch: if ACK hits a network error,
            // let RabbitMQ redeliver and consumer B deduplicate by eventId.
            src.basicAck(deliveryTag, false);
            System.out.println("Forwarded and acknowledged " + eventId);
        }
    }
}
```

**Mandatory limits to understand before upgrading to a production bridge:**

1. The demo uses single-shot `basicGet` with no concurrency; replace with `basicConsume`, `basicQos`, and controlled consumer lifecycles.
2. `ReturnListener` and publisher confirms arrive via asynchronous callbacks; for **multiple concurrent messages**, correlate returns and confirms per publish, handling races and timeouts. Never use a single global `AtomicBoolean` to decide batch outcomes; this is strictly a one-message example with a predeclared destination queue.
3. A contract-invalid message sent to `basicReject(requeue=false)` only enters a DLQ if the source queue has a **configured dead-letter exchange and routing**. Otherwise it is discarded. In production, verify a durable quarantine path before rejecting.
4. `basicNack(requeue=true)` on transient publish failures can spin a hot loop if the destination stays down. Use delayed retries, backoff, and a maximum budget before alerting/quarantining.
5. If a bridge database participates in processing, use outbox/inbox when atomicity between DB state and publish intent is required; do not wrap non-atomic steps in one `try` block and treat it as a transaction.
6. The example forwards only a small set of fields and normalizes content type. Real messages require explicit TTL, correlation IDs, trace headers, and rules for keeping/forwarding sensitive fields.

### 11.3. When Using Spring AMQP

You can deploy two independent `CachingConnectionFactory` beans for brokers A and B, a `SimpleRabbitListenerContainerFactory` listening on A, and a `RabbitTemplate` publishing to B. With `@RabbitListener` container-managed ack after method return, ensure the method **returns only after the destination satisfies confirmation criteria**; if it throws, the container decides retry/reject per config.

Do not simply call `rabbitTemplate.convertAndSend(...)` and return assuming B persisted the message: publishing is asynchronous, and confirms arrive afterward. Use correlated publisher confirms, returns, timeouts, and appropriate callbacks/futures for your Spring AMQP version, paired with an idempotent consumer B. When multiple listeners forward concurrently, each callback must match the right event ID without sharing a non-thread-safe raw `Channel`.

## 12. Cross-Broker Reliability: No Default Atomic Transaction

Suppose Shovel or a custom bridge receives a message with `eventId=E1` from A and publishes it to B. There are two independent confirmations:

1. **B's publisher confirm**: broker B handled the publish per destination semantics.
2. **Consumer acknowledgement on A**: broker A learns the relay finished and can remove the delivery from pending state.

No standard AMQP 0-9-1 operation turns **"publish on B + ack on A"** into an atomic distributed transaction across two independent brokers.

```mermaid
sequenceDiagram
    participant A as RabbitMQ A
    participant R as Shovel / Bridge
    participant B as RabbitMQ B
    A->>R: Delivery E1 (unacked)
    R->>B: Publish E1
    B-->>R: Publisher confirm ACK
    Note over R: Crash right after confirm
    A-->>R: Connection lost, requeue E1
    R->>A: Reconnect and receive E1 again
    R->>B: Publish E1 a 2nd time
    Note over B: Two copies with same eventId may exist
```

### 12.1. Failure Windows Matrix

| Failure Point | Is E1 on B? | Has A Acked? | Proper Behavior |
| --- | --- | --- | --- |
| Before bridge fetches message | Not via this bridge | No | Can still be fetched from A |
| After fetching from A, before publishing to B | No | No | Requeue on A, retry |
| Publish to B sent, confirm not yet received | **Unknown**: B may have received it | No | Hold/requeue on A; B must dedupe on resend |
| B confirmed, relay dies before ACKing A | **Copy may exist on B** | No | Redelivery from A; same `eventId`, downstream idempotent |
| A receives ACK cleanly | B confirmed per contract | Yes | A stops redelivering that delivery |
| Using `on-publish`, B dies before persist/confirm | Possibly **no** | Possibly yes | **Message loss risk** |
| Destination confirms, yet exchange doesn't route | Possibly **no queue holds it** | Depends on bridge/Shovel | Needs mandatory returns/topology assertions |

**Choose what to protect:** For important business events, tolerating detectable, deduplicatable duplicates is far better than "zero duplicates at the cost of losing messages on network errors." `on-confirm` lowers loss risk, **without guaranteeing exactly-once**.

### 12.2. Ensuring Stable Message Identity

A simple contract should include:

```json
{
  "eventId": "E1",
  "eventType": "orders.created",
  "schemaVersion": 2,
  "occurredAt": "2026-11-28T07:00:00Z",
  "sourceSystem": "orders-A",
  "data": {
    "orderId": "ORD-101"
  }
}
```

When relaying the **same logical event**, preserve `eventId` across republishes, restarts, and schema conversions. You can set AMQP `messageId=eventId`, **never relying solely on delivery tags** (tags change per channel) or the `redelivered` flag (producer duplicates are fresh publishes without that flag).

Downstream uses an inbox table/unique constraint on `(consumer_name, eventId)` committed **in the same transaction** as business side effects. If an event ID is ever reused with a different business payload, verify a payload fingerprint and alert on collisions rather than silently ignoring it.

### 12.3. Viewing Reliability Mechanisms Together

| Mechanism | Where? | What Does It Protect? | What Does It Not Protect? |
| --- | --- | --- | --- |
| Publisher confirms | B / relay publisher | Knows broker B processed publish | Consumer B completion |
| Mandatory returns | B / relay publisher | Detects message unroutable to any queue | Queue existence/consumer health forever |
| Manual acknowledgements | A / relay consumer | Avoids dropping source before handling | Cross-broker atomic A↔B transaction |
| Durable/quorum queues | A/B | Improves queue durability/availability per design | Broken routes/contracts |
| Persistent messages | Publisher | Helps retain messages across broker restarts per queue semantics | Exactly-once delivery |
| Retry/backoff | Federation/Shovel/bridge | Recovers from transient network faults | Permanent data/schema errors |
| DLQ/quarantine | A or B | Isolates unprocessable messages | Not created automatically unless configured |
| Inbox/unique key | Consumer B/DB | Prevents duplicate business effects | Two physical messages existing |
| Outbox | Producer/bridge with DB | Atomic business update + publish intent in **one DB** | Publishing to B only once |

### 12.4. Backpressure and Bottlenecks During WAN Outages

When B pauses:

- **Shovel** with `on-confirm` keeps some in-flight messages on A; unacked ones return to ready state when the connection closes.
- **Exchange federation** accumulates messages in internal upstream queues on the link. Retention, TTL, queue type, and backlog caps determine whether it holds through long WAN outages.
- **Queue federation** stops pulling work without demand and qualifying conditions; backlog remains on A.
- **Custom bridges** must slow reading when B slows, bound concurrency/prefetch, use delayed retries, and alert on backlog.

Never crank prefetch sky-high just for throughput: thousands of in-flight messages spike RAM, recovery time, and post-crash redelivery bursts. Measure batch confirm latency, RTT, message sizes, network bandwidth, and resources on both brokers before raising concurrency.

## 13. Routing, Ordering, TTL, and Loops — Easily Overlooked Risks

### 13.1. Fan-out Across Sites Differs from Sharing a Work Queue

If an event must be processed by both site A and site B, create **independent logical copies for each consumer group**. Exchange federation generally fits: events route on A and copy to exchange B per bindings.

If source queue A holds **one copy** and Shovel competes with consumer A on it, **only one side receives each delivery**. Shovel does not automatically save an extra copy for A.

### 13.2. Ordering Is Not a System-Wide Guarantee

Even when a single RabbitMQ queue maintains publish order under certain conditions, across a WAN:

- Federation can span multiple links, routes, and queue buffers.
- Queue federation can transfer messages along different paths by demand.
- Shovel/bridges involve retries, multiple consumers, prefetch, and queue partitions.
- Message E2 can arrive at B before E1 if E1 hit a retry or B processes concurrently.

If the domain requires order within **one aggregate** (e.g., order state), use `aggregateId` + `aggregateVersion` and serialize/enforce order per entity/partition. Never expect Federation or Shovel to guarantee global FIFO or exactly-once.

### 13.3. TTL and DLX Do Not Synchronize Automatically

Queue/message TTL, DLX, overflow, quorum delivery limits, and retry topologies are declared on **each broker's queues**, not copied automatically by Federation or Shovel.

- Queue federation can **reset TTL timers** when messages move to another queue, per documented semantics.
- Exchange federation maintains internal upstream queues with their own retention/`expires`/queue type; monitor them.
- Shovel can preserve/modify select message properties, yet the destination enforces **queue B's own** TTL/DLX/limits.
- A custom bridge may adjust timestamps or bodies, and must decide expiration policy at destination: preserve original age, reset, or reject past deadline.

**Example:** a message has a 5-minute processing deadline. Sitting 4 minutes on A and moving to B with a reset TTL grants another 5 minutes, breaching business deadlines. Put `expiresAt`/deadline in the contract and check it in consumers against synchronized time rather than relying solely on broker queue TTL.

### 13.4. Avoiding Loops on Bidirectional Links

If A federates B and B federates A, or Shovel A→B runs alongside Shovel B→A, the same message can cycle endlessly without termination conditions and monitoring. Exchange federation has `max-hops` and certain loop guards, **which do not prevent duplicates across multiple distinct paths**. Basic Shovels have no semantic awareness that an event "already passed through here."

Safe design:

1. Every flow has a clear **owner and direction**.
2. If bidirectional, segregate exchanges/queues/routes by **origin** and destination domain.
3. Maintain `eventId`, `origin`, `schemaVersion`, and optionally `hopCount` with a hop cap in custom bridges.
4. Never blindly trust external source headers as authorization proof.
5. Monitor message rates, duplicate rates, and queue growth to catch loops early.

## 14. Security When Connecting Independent Brokers

Federation/Shovel open AMQP connections just like applications; they do not inherit cluster-peer privileges. Each site can have **separate vhosts, users, TLS CAs, and policies**.

### 14.1. Least-Privilege Matrix

| Actor | Source A | Destination B |
| --- | --- | --- |
| Federation exchange link | Rights to consume internal link queue, declare/bind as required by plugin | Admin sets policies/upstreams on B; link operates internally |
| Shovel A→B | `read` source queue, plus `configure` only if auto-declaring | `write` dest exchange/queue, plus `configure` only if auto-declaring |
| Custom bridge A→B | `read` source queue | `write` destination exchange; no admin needed if topology predeclared |
| Admin/automation | Modify parameters, policies, plugins | Same, via separate administrative account |

Never reuse the same `administrator` account across links. To enforce read-only on A and publish-only on B, configure **two distinct credentials** on the two brokers; scope `read`/`write`/`configure` regexes strictly to intended resources, including Federation-created internal queues.

### 14.2. TLS and Secrets

- Use `amqps://` with peer verification/hostname validation matching your RabbitMQ/Erlang and TLS client versions.
- Never disable CA verification just to "make Shovel connect."
- Manage CA trust, certificate rotation, and private key file permissions; if using mTLS, verify client certificates properly.
- Treat URIs with usernames/passwords as secrets; restrict access to runtime parameters, exported definitions, backups, and logs.
- Isolate internal networks; open only necessary AMQP/TLS ports. Keep the Management API off the public internet.
- Enforce tenant isolation across separate organizations or jurisdictions; never let routing move restricted data across policy boundaries.

### 14.3. Trusting Metadata from Upstream

Headers like `userId`, `tenantId`, and `origin` do not automatically become trustworthy proof of origin across brokers. Federation offers `trust-user-id`; **enable it only when you fully trust upstream and every upstream it trusts**, as it affects validated user-id handling. Custom bridges should authenticate sources/authorization and attach verified trace metadata rather than inheriting arbitrary external headers.

Never log full payloads containing PII or secrets on message errors. Log `eventId`, `sourceCluster`, `destinationCluster`, exception class, and correlation IDs within audit/retention rules.

## 15. Link Observability and Troubleshooting

A "running" link only shows a transport connector is up; it does not prove **every valid event was processed at the destination**. Monitor link status, queue depths, throughput, confirm latency, and reconciliation data together.

### 15.1. Observability Tools by Approach

| Option | Observability Tools | What to Verify |
| --- | --- | --- |
| Exchange federation | `rabbitmqctl federation_status` on node / Management `Admin > Federation Status`, `GET /api/federation-links` | Link running, right upstream/exchange, error/reconnect state |
| Queue federation | Same as above, plus queue depths and consumer counts on both sides | Local consumers, downstream demand, transfer rate |
| Dynamic Shovel | `rabbitmqctl shovel_status`, `GET /api/shovels` | Shovel running, right source/dest URIs, retries |
| Custom bridge | App metrics, traces, structured logs, deployment health | Events in/out, transform errors, confirms, returns, acks, DLQ |
| All three | RabbitMQ Management/Prometheus, consumer/business audit | Backlog, end-to-end delay, duplicate rate, loss investigation |

**CLI scope caution:** `rabbitmqctl federation_status` can report links only on **the queried node**, not necessarily cluster-wide; the Management plugin aggregates cluster-level details. If a link runs on another node, CLI on the current node may omit it even while healthy. Per RabbitMQ docs, exchange federation links can move to another node if the hosting downstream node fails.

### 15.2. Metrics to Measure

| Metric / Signal | Purpose | Suggested Alert |
| --- | --- | --- |
| Link status and downtime | Federation/Shovel state | Link down longer than RTO budget |
| Source `messages_ready` | Source queue or observable internal federation queue | Backlog climbing while destination offline |
| Source `messages_unacknowledged` | Delivered but unacked messages | Sustained rise in in-flight messages |
| Destination `messages_ready` | Backlog at destination | Destination consumer falling behind |
| Publisher confirm latency | Shovel/bridge and broker | Slow WAN or quorum destination |
| `bridge_events_in_total` | Custom bridge metric | Compare against egress counts |
| `bridge_events_out_confirmed_total` | Custom bridge metric | Confirmed outputs at destination |
| `bridge_unroutable_total` | Publisher returns | Broken exchanges/bindings |
| `bridge_invalid_payload_total` | Validation/quarantine | Incompatible schemas |
| `bridge_duplicate_seen_total` | Consumer inbox | Spikes in redelivery/retry/loops |
| Age of oldest untransferred event | Queue payload inventory/timestamps | Link lag exceeding SLO |

The `bridge_*` names are **application-defined instrumentation examples**, not built-in RabbitMQ metric names. To measure **end-to-end delivery lag**, stamp event creation time and record when consumer B commits; queue counts alone miss messages that transferred yet failed processing.

### 15.3. Common Symptoms

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| Federation link missing | Plugin disabled on downstream, upstream missing, policy doesn't match | `list_parameters`, `list_policies`, node logs, regex |
| Federation link running, B gets no events | B lacks matching binding, event sent before link ready | Exchange type, B's bindings, publish timestamp, topology |
| Queue federation B gets nothing despite backlog on A | A has local consumer, B lacks demand, using `basic.get` | Consumer counts on A/B, queue federation rules |
| Shovel stuck waiting/reconnecting | Wrong URI/credentials/TLS/permissions, missing predeclared queue | Shovel logs, URI, queue type, ACLs |
| Shovel running, wrong destination | Misconfigured `dest-queue` or `dest-exchange-key` | Parameters, queues/exchanges, and routing |
| Source messages drop, nothing visible at destination | Destination consumer drains immediately, misrouted, or risky ack mode | B consume rate, returns/confirms, Shovel ack mode |
| Same `eventId` appears multiple times at destination | Lost confirm/ack, restart, loop, or two overlapping links | Duplicate audit, link topology, idempotency |
| Destination queue count keeps climbing | Consumer B failing/slow, stuck retry/dead-letter | Consumer health, DLQ, processing latency |
| Message arrives from A to B with broken schema | Bridge mapping bug, cross-language encoding mismatch | Contract fixtures, JSON Schema, contentType |
| Link fails only with TLS enabled | CA, cert/key, hostname, Erlang TLS options | TLS logs on both ends; never disable peer verification |
| Federation policy "disappears" after adding another policy | Multiple user policies match one resource, wrong priority | Effective policy; only one policy wins, no auto-merge |

**Debugging order:** check client/producer publish → source exchange and queue → connector state → WAN/TLS/ACL → destination exchange/binding and queue → consumer B and database. Never look at link status alone and assume the application processed the messages.

## 16. Migration/Cutover: Moving from an Old Broker to a New Broker

Suppose system A handles hundreds of thousands of messages per day and must move to cluster B. Use Shovel for **backlog draining** or queue federation for certain blue-green scenarios, with a plan to avoid losing messages arriving during cutover.

### 16.1. Phases

| Phase | Actions | Exit Criteria |
| --- | --- | --- |
| **Discovery** | Inventory exchanges, queues, bindings, policies, message types, DLQs, schemas | Full map of flows and backlogs |
| **Prepare B** | Create vhosts, accounts, TLS, typed queues/exchanges, permissions, monitoring | B has working topology and sufficient capacity |
| **Dry-run** | Replay fixtures or migrate a lab queue; verify IDs/properties | Zero data loss; duplicates handled cleanly |
| **Enable transfer** | Configure Shovel `on-confirm` or Federation; monitor lag | Link stable, adequate throughput |
| **Freeze new source writes** | Stop producers writing to A **or** use controlled dual-publish/outbox | No unplanned new event stream |
| **Drain and reconcile** | Compare IDs/counts, unacked, DLQ, in-flight, consumer B | Required messages confirmed/consumed |
| **Cut over consumers/producers** | Shift traffic to B via canary/rolling rollout | SLO, latency, acks, and business output met |
| **Post-cutover observation** | Keep A safe for rollback; do not delete prematurely | No missing IDs or loops |
| **Cleanup** | Remove Shovel/Federation runtime params/policies and unneeded resources | Audit/backup stored and rollback plan documented |

### 16.2. Do Not Treat Shovel as a "Backup Copy" Without Thought

Because Shovel consumes from the source queue, it **moves** messages rather than preserving backlog for both A and B consumers simultaneously. To **mirror a live event stream** to run B in parallel before cutover, consider exchange federation or dedicating a separate source queue for Shovel.

If running consumers on both A and B during migration, decide which messages trigger real business effects and which are shadow/read-only canaries. Never let both systems execute real charges/payments on the same event just to benchmark throughput.

### 16.3. Reconcile Data Instead of Comparing Queue Counts

Queue A dropping to 0 does not guarantee destination processed everything: messages may have been dead-lettered, expired, rejected, misrouted, or already picked up by consumer B. Track:

- Lists of `eventId`s accepted by producers, forwarded by the bridge, and committed by consumer B.
- Unique keys/idempotency on business outcomes.
- Conversion errors, quarantine/DLQ, expired, and duplicate counts.
- Unacked/in-flight counts and internal queue backlogs if present.
- A post-cutover observation window long enough for retries and late arrivals.

**Reconciliation by logical event IDs** is far more trustworthy than comparing two queue depths at different instants.

### 16.4. Rollback Plan

If B misses SLOs after cutover:

1. Stop producers from writing in a split-brain pattern.
2. Identify which messages B already committed, which were received but unprocessed, and which remain on A.
3. Choose an approved, **deduplicated** reverse-replay/copy path; never blindly start Shovel B→A while A→B is still running.
4. Preserve event IDs, contract versions, and audit logs.
5. Never delete queues/definitions on A before confirming full recovery.

For immutable, easily replayable events, rollback differs from financial/mutating commands; base every decision on the contract and duplicate-effect risk.

## 17. Hands-On Scenarios Across Two Isolated Brokers

**Preparation:** Two separate lab RabbitMQ brokers, Management UI if available, plugin permissions, Java 17+, RabbitMQ Java Client/Jackson or optional Spring Boot. Never use production credentials or disrupt production cluster networks.

### Lab A — Prove Exchange Federation **Copies Events**

1. Create topic exchange `lab.orders.events` on A and B, plus queues/bindings as in section 7.
2. Enable the Federation plugin on B; declare `lab-source-a` and exchange policy `lab-federate-orders`.
3. Verify `rabbitmqctl federation_status` or Management Federation Status shows the link running.
4. On A, publish routing keys `orders.created`, `orders.paid`, and `payments.created` with distinct `messageId`s.
5. Inspect queues on A and B, noting only `orders.created` appears on B per its binding.
6. Interrupt the A↔B connection **in the lab**, publish additional messages, reconnect, and reconcile retained messages.
7. Verify older events published **before** the binding/link existed do not spontaneously replay.

**What to explain:** A does not surrender its local queue's messages to B; exchange federation creates a copy stream matching downstream routing demands.

### Lab B — Prove Queue Federation Is **Consumer-Driven**

1. Create `lab.jobs.shared` on both A and B.
2. Enable queue federation policy; run consumer A and consumer B.
3. Publish a backlog on A and observe local consumer A being favored; do not expect B to drain it automatically.
4. Stop consumer A while keeping consumer B waiting for work; observe B pulling messages from A on demand.
5. Call `basic.get` alone while B's local queue is empty and consumer B is stopped to demonstrate the polling limitation.
6. Log logical IDs and processing outcomes; check duplicates/reordering on restart.

**What to explain:** Queue federation is not a command to "copy all of queue A to queue B."

### Lab C — Prove Shovel Moves Continuously via `on-confirm`

1. Create `lab.transfer.source` on A and `lab.transfer.destination` on B.
2. Declare dynamic shovel `lab-a-to-b` with `on-confirm`, predeclared topology, and bounded prefetch.
3. Publish 20 messages with distinct `eventId`/`messageId` values to the source.
4. Watch Shovel status, source queue dropping, and destination queue growing when no consumer is running.
5. Pause broker B or cut lab WAN; confirm Shovel retries reconnecting and A retains unacked messages.
6. Restore B and observe possible duplicates in the failure window; deduplicate by ID.
7. Test switching ack mode **only with dummy non-critical messages** to compare `on-confirm` vs. `on-publish`, without intentionally risking real data loss.
8. Remove the Shovel definition after the lab, keeping queues and logs for reconciliation.

### Lab D — Java Bridge Transforming Schemas

1. Create `lab.bridge.source` on A and `lab.bridge.destination` on B, with a DLQ/quarantine on A.
2. Publish valid v1 message `evt-201`, run `OneMessageBridgeLab`, and confirm JSON v2 has `schemaVersion=2` and unchanged `eventId`.
3. Publish an invalid-contract message (missing `orderId` or string `amountMinor`); verify rejection and routing to DLQ **when** configured.
4. Take destination B offline; verify source is not ACKed prematurely.
5. Simulate B confirming while the bridge crashes before ACKing A; rerun with the same `eventId` and verify downstream idempotency.
6. Compare physical message count on B against committed logical events: they can differ due to retries.

### Lab E — Architecture Selection for Hypothetical Requirements

For each requirement, write down your choice, routing topology, and one fault-resilience test:

| Requirement | Suggested Option | Key Test |
| --- | --- | --- |
| Each region needs its own copy of order events | Exchange Federation | Binding filter and link restart |
| Batch jobs distributed wherever idle consumers exist | Queue Federation | Upstream with/without local consumers |
| Drain legacy queue backlog to a new queue | Dynamic Shovel | Destination confirm before source ack |
| Convert legacy Java payload to new JSON contract | Custom bridge | Schema compatibility + quarantine |
| Push RabbitMQ events to a payment webhook | Custom bridge | Timeouts, HTTP idempotency key, outbox |

**Completion criteria:** concrete evidence on independent RabbitMQ A/B demonstrating **copy/move/transform** behaviors, tested disconnects, and clear separation between publisher confirms and business-processing acks.

## 18. Pre-Production Decision Checklist

| Question | If Unanswered, What Must You Do? |
| --- | --- |
| Must messages be **copied** or **moved**? | Define ownership and consumer groups before picking a mechanism |
| Is demand driven by **routing bindings** or consumer idle capacity? | Distinguish exchange vs. queue federation |
| Must schemas change, APIs be called, or DBs updated? | Use an app bridge, contract tests, and an outbox if needed |
| Is this a bounded one-time backlog move? | Consider dynamic Shovel `src-delete-after` with a clear cutover |
| Can data tolerate duplicates? | Build idempotency; never expect exactly-once |
| If the network drops for 30 minutes, where does data sit? | Check source/internal queues, retention, and capacity |
| Do messages have TTL/deadlines? | Test timer resets and business expiration |
| Could two paths A↔B exist? | Audit loops, duplicate routes, and `max-hops` |
| Across sites/regions, who owns policies? | Organize upstreams, permissions, auditing, and change management |
| Where do credentials and TLS live? | Secret management, CA rotation, and least privilege |
| Must consumer B process strictly in order? | Aggregate versions, partitioning strategy, and reorder tests |
| When is cutover considered complete? | Logical event ID reconciliation and SLOs |
| If the bridge/Shovel stops, who gets paged? | Dashboards, link status, RTO, and on-call |
| Need lossless rollback? | Retain source/backups, replay runbooks, and deduplication |

## 19. Self-Check Questions

1. Why should you not stretch a RabbitMQ cluster over a WAN just to forward a few events?
2. What do "upstream" and "downstream" mean in Federation? Which side declares the policy?
3. How does exchange federation differ from queue federation regarding **copy** vs. **move**?
4. Why might a downstream exchange without a binding receive no events from upstream?
5. Is queue federation a tool for mirroring every message from queue A to B?
6. When upstream still has local consumers, how does queue federation handle downstream demand?
7. Does `basic.get` on a federated queue pull messages from a remote broker when locally empty?
8. How does Dynamic Shovel differ from Static Shovel in configuration and restarts?
9. Why is `ack-mode=on-confirm` usually safer than `on-publish` and `no-ack`?
10. If Shovel receives confirm at B and crashes before ACKing A, what can happen?
11. Why can a Shovel reading the same queue as consumer A reduce messages reaching consumer A?
12. For schema transformation, why can't Shovel replace an application bridge?
13. Why does a publisher confirm from B not mean consumer B committed its database?
14. When publishing to an exchange with no bindings, can confirm succeed? How do you detect this?
15. Which identifier must be preserved to deduplicate the same event across retries?
16. Which loop cases does `max-hops` address, and what duplicate risks remain?
17. Does queue B automatically inherit queue A's TTL?
18. Why is reconciling by `eventId` better than comparing two queue counts during migration?
19. What is the risk of running exchange federation and Shovel simultaneously on the same flow?
20. Before shutting down source A during cutover, what data/capacity checks are required?
21. If a bridge application writes to a database and publishes to RabbitMQ, why consider an outbox?
22. When should you use queue federation for work sharing, yet avoid it for fanning out all events?

## References

- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed): comparing clustering, Federation, and Shovel, network assumptions, and distribution models.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): upstream parameters, policies, federation links, cluster operations, and TLS.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): copying event streams, bindings, limits, loops, and `max-hops`.
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues): demand-driven work movement, local consumer priority, `basic.get` limits, and ordering.
- [RabbitMQ — Federation Reference](https://www.rabbitmq.com/docs/federation-reference): `federation-upstream`, `federation-upstream-set`, `ack-mode`, `prefetch-count`, `max-hops`, and TLS.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): message-pump concept, use cases, AMQP 0-9-1/1.0, cluster failover.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `set_parameter shovel`, `src-predeclared`, `dest-predeclared`, `ack-mode`, `src-delete-after`, and status.
- [RabbitMQ — Configuring Static Shovels](https://www.rabbitmq.com/docs/shovel-static): static shovels in `advanced.config` and differences from dynamic.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinction between broker publisher confirms and consumer acks.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, reconnects, and uncertain publish outcomes.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): priority, apply-to, and single effective user policy per resource.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failure recovery, cross-cluster links, retries, and monitoring.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `basicConsume`, `basicGet`, `basicPublish`, `confirmSelect`, and `basicAck`.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): sending messages, publisher confirms/returns, and Spring options.

**Key takeaway:** **Federation** links brokers to share event streams or work according to explicit semantics (**exchange** vs. **queue**); **Shovel** is a low-code, directional message pump with ack/confirms; a **bridge application** fits when you must understand or transform business payloads. Whichever option you choose, **at-least-once delivery, duplicates, TTL, routing, security, and cutover/rollback plans** must be designed and tested explicitly rather than assuming cross-WAN message transfer is atomic.
