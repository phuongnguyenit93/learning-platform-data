# Identifying Client-Side vs. Broker-Side Configurations

A Kafka consumer group rebalance is the process where the coordinator redistributes partitions among consumer members. A rebalance can begin when consumers join or leave a group, heartbeats are lost, processing exceeds the allowed time, subscriptions change, or partitions are added to a topic.

When investigating rebalances, it is essential to distinguish **configurations sent and enforced by the consumer client** from **broker configurations used to constrain, coordinate, or apply policies to the group**. Many parameters have similar names yet belong to opposite sides. For example, the client declares `session.timeout.ms`, while the broker sets acceptance bounds via `group.min.session.timeout.ms` and `group.max.session.timeout.ms` in the classic group protocol.

This article helps determine where configurations live, who owns them, how values interact, and how to inspect them when a consumer group rebalances continuously or holds partitions for too long.

## 1. How Is Rebalancing Coordinated?

A consumer group has a group coordinator on a broker. The coordinator tracks membership, heartbeats, group state, and partition assignments. The consumer client joins the group, sends heartbeats, calls poll, and executes record processing. The broker coordinates group changes based on the configured protocol and policies.

You can visualize the two sides working together:

~~~mermaid
flowchart TB
    subgraph Client["Consumer client side"]
      C1["group.id / group.instance.id"]
      C2["session / heartbeat"]
      C3["max.poll.interval.ms"]
      C4["subscription / assignor"]
      C5["poll and record processing"]
    end
    subgraph Broker["Kafka broker side"]
      B1["Group coordinator"]
      B2["Session timeout bounds"]
      B3["Initial rebalance delay"]
      B4["Maximum group size"]
      B5["Group protocol and assignment policy"]
    end
    C1 --> B1
    C2 --> B1
    C3 --> C5
    C4 --> B1
    C5 --> B1
    B2 --> B1
    B3 --> B1
    B4 --> B1
    B5 --> B1
    B1 --> A["Partition assignment / rebalance"]
~~~

The client and broker do not operate independently. The client sends group-join information and behavior; the broker validates permitted values, tracks members, and performs coordination. Some client-configured values can be constrained by the broker, while certain policies are decided entirely by the broker.

## 2. Quick Comparison Table of Client and Broker Configurations

| Goal | Client Side | Broker Side |
|---|---|---|
| Group and instance identification | `group.id`, `group.instance.id`, `client.id` | Coordinator stores membership per group |
| Heartbeat and session in classic protocol | `session.timeout.ms`, `heartbeat.interval.ms` | `group.min.session.timeout.ms`, `group.max.session.timeout.ms` constrain session timeout |
| Detecting consumers not calling poll | `max.poll.interval.ms`, `max.poll.records` | Coordinator handles stalled members according to protocol |
| Partition distribution in classic protocol | `partition.assignment.strategy` | Coordinator coordinates members and applies the agreed protocol/assignor |
| Delaying the initial rebalance | No direct client-side equivalent | `group.initial.rebalance.delay.ms` |
| Limiting group member count | Client decides whether to join the group | `group.max.size` |
| New consumer group protocol | `group.protocol=consumer` to select the protocol if supported | `group.consumer.*` configs control heartbeat, session, and broker-side assignor |

This table is a guide. Configuration names and support vary by Kafka client/broker version. In particular, do not blindly apply classic parameters to the new consumer group protocol.

## 3. Consumer Client-Side Configurations

### 3.1. group.id

`group.id` identifies the consumer group an instance joins. Consumers sharing the same group ID share partitions of subscribed topics. Consumers using different group IDs maintain independent reading progress and assignments.

~~~properties
group.id=orders-projection
~~~

This is a client-side configuration. The broker uses the received value to route requests to the group coordinator and manage the corresponding group.

If two applications accidentally use the same `group.id`, they will split partitions instead of each application reading the full topic. This is a common misconfiguration when one consumer serves a dashboard and another serves business logic, yet both share a group ID.

### 3.2. group.instance.id

`group.instance.id` is the stable identifier of a static member. The client supplies this value so the coordinator recognizes the logical instance across short restarts.

~~~properties
group.instance.id=orders-projection-0
~~~

Each instance in the same group must have a unique ID. Simultaneous use of the same ID by two processes can cause fencing and membership errors.

Static membership avoids some rebalances caused by short restarts, but does not eliminate rebalances when topology, subscriptions, or partitions change. It can also cause the coordinator to wait for the session timeout before releasing partitions of a missing instance.

### 3.3. session.timeout.ms in the Classic Group Protocol

In the classic protocol, the consumer client sends `session.timeout.ms` when joining the group. This is the duration the coordinator waits for heartbeats before considering the member disconnected.

~~~properties
session.timeout.ms=45000
~~~

The client-sent value must fall within the bounds permitted by the broker:

~~~properties
group.min.session.timeout.ms=6000
group.max.session.timeout.ms=1800000
~~~

The two broker values above are examples of common settings; check the effective values on your running cluster. If a client requests a session timeout below the min or above the max, the broker may reject the join-group request.

Increasing session timeout helps tolerate longer heartbeat interruptions, but delays detection of dead consumers. Decreasing session timeout detects failures faster, but risks evicting consumers during network jitter or broker overload.

### 3.4. heartbeat.interval.ms in the Classic Group Protocol

`heartbeat.interval.ms` specifies how often the client sends heartbeats in the classic protocol:

~~~properties
heartbeat.interval.ms=15000
~~~

This value is typically significantly lower than `session.timeout.ms`; a common rule of thumb is roughly one-third of the session timeout. Follow the bounds and recommendations for your client/broker version.

Heartbeats tell the coordinator the consumer is active in the group. They do not prove the application has finished processing records. A consumer can keep sending heartbeats while another business thread is stuck, so you must monitor both poll progress and processing time.

### 3.5. max.poll.interval.ms

`max.poll.interval.ms` is a client-side setting limiting the maximum time between `poll()` calls:

~~~properties
max.poll.interval.ms=300000
max.poll.records=100
~~~

If the application fetches a batch and takes too long processing it before the next poll, the consumer may be considered stalled and leave the group or stop sending heartbeats per protocol semantics. The group may then rebalance.

`max.poll.records` caps the number of records returned in a single poll. Reducing the record count can shorten batch processing time; increasing it can raise throughput but also lengthens processing time and increases memory usage.

Do not simply raise `max.poll.interval.ms` to mask slow handlers. Measure batch processing times, set downstream timeouts, and choose an appropriate record count.

### 3.6. partition.assignment.strategy

In the classic protocol, `partition.assignment.strategy` specifies the assignors supported by the consumer client:

~~~properties
partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

Common assignors include:

- `RangeAssignor`: divides partitions among consumers by contiguous ranges.
- `RoundRobinAssignor`: distributes partitions in a round-robin fashion.
- `StickyAssignor`: aims to balance load and keep assignments stable.
- `CooperativeStickyAssignor`: transfers partitions incrementally to avoid revoking the entire assignment during a rebalance.

Members of the same group must agree on the protocol and have compatible assignors. Rolling out a client with an incompatible assignor list can prevent the group from selecting a common strategy or trigger assignment changes.

With the new consumer group protocol, assignor coordination works differently, and you should not assume `partition.assignment.strategy` plays the same role.

## 4. Broker-Side Configurations

### 4.1. group.min.session.timeout.ms and group.max.session.timeout.ms

These two broker configurations define the session timeout range that classic consumers are permitted to request:

~~~properties
group.min.session.timeout.ms=6000
group.max.session.timeout.ms=1800000
~~~

The broker uses them as guardrails for the `session.timeout.ms` sent by clients. They are not default session timeouts automatically applied to all consumers.

Example:

| Broker Min | Broker Max | Client Request | Result |
|---:|---:|---:|---|
| 6 seconds | 30 minutes | 45 seconds | Within bounds |
| 6 seconds | 30 minutes | 3 seconds | Below min |
| 6 seconds | 30 minutes | 40 minutes | Above max |

If you need to adjust detection of disconnected members, check both client session timeouts and broker bounds. Raising broker max alone does not make consumers automatically use the new timeout; clients still send their own configured values.

### 4.2. group.initial.rebalance.delay.ms

This is a broker configuration specifying how long the coordinator delays the initial rebalance to give additional members a chance to join:

~~~properties
group.initial.rebalance.delay.ms=3000
~~~

When a new group is forming, the coordinator can wait briefly before finalizing assignments. This helps when multiple consumers start close together: instead of rebalancing repeatedly as each member arrives, the group can batch those members into the initial distribution.

The trade-off is that time until the group begins processing may increase. This parameter primarily affects the initial rebalance; it is not a fix for ongoing rebalances throughout the group's lifecycle.

### 4.3. group.max.size

`group.max.size` limits the maximum number of members a single group can have on the broker:

~~~properties
group.max.size=2147483647
~~~

The example value above is a large ceiling from common defaults. In multi-tenant or multi-application environments, lower limits may be set to protect the coordinator and control member counts.

When a group reaches the limit, new members cannot join and receive a corresponding error. Increasing consumer count beyond the partition count also does not increase useful group parallelism, because each partition is assigned to at most one consumer in the group at a time.

### 4.4. Group Coordinator and Broker State

The coordinator is the broker role managing group state, membership, generations, and offsets. No client property replaces the coordinator. When the coordinator broker changes or fails, clients must locate the new coordinator and rejoin per the protocol.

When diagnosing, inspect coordinator logs on the broker holding that role, group state, heartbeats, and `JoinGroup`/`SyncGroup`/`Heartbeat` errors. Checking only consumer application logs can miss causes such as the broker rejecting a session timeout or the group hitting its member limit.

## 5. Classic Protocol and New Consumer Group Protocol

Kafka has multiple generations of the consumer group protocol. Heartbeat/session configurations are not identical between the classic protocol and the new consumer protocol.

### 5.1. Classic Protocol

With the classic protocol, the consumer client typically controls these values:

- `session.timeout.ms`
- `heartbeat.interval.ms`
- `max.poll.interval.ms`
- `partition.assignment.strategy`

The broker validates session timeouts using:

- `group.min.session.timeout.ms`
- `group.max.session.timeout.ms`

This is the model many Kafka applications have long used.

### 5.2. New Consumer Group Protocol

Newer Kafka versions support the new consumer group protocol, selected on the client via:

~~~properties
group.protocol=consumer
~~~

In this protocol, several heartbeat and session policies move to the broker. Common broker configurations use the `group.consumer.` prefix, such as:

~~~properties
group.consumer.heartbeat.interval.ms=5000
group.consumer.session.timeout.ms=45000
~~~

The values above are examples only; defaults, limits, and valid property lists depend on the Kafka version. Clients do not control heartbeats/sessions in the same classic way; consult the documentation for your running version to see which properties are supported or no longer apply when `group.protocol=consumer`.

The new consumer protocol also changes how assignments are coordinated. Do not copy classic configurations directly into the new protocol without verifying compatibility across brokers, Java clients, and frameworks.

### 5.3. Which Protocol to Choose?

| Criterion | Classic | New Consumer Protocol |
|---|---|---|
| Heartbeat/session configuration | Primarily sent by client, broker enforces bounds | Many policies managed by broker |
| Assignment | Consumers support assignors and coordinate via group protocol | Broker-side assignment coordination under the new protocol |
| Compatibility | Broadly supported across Kafka versions | Requires supporting broker/client versions |
| Config changes | Uses classic parameters | Must check `group.consumer.*` group and corresponding client properties |

When upgrading, deploy with a plan. Do not switch protocols merely to work around an undiagnosed rebalance error.

## 6. Symptom-Based Reference Table

| Symptom | Client Configs to Check | Broker Configs to Check |
|---|---|---|
| Consumer evicted despite brief network hiccup | `session.timeout.ms`, heartbeat, static membership | Min/max session timeout; coordinator logs |
| Rebalance due to slow batch processing | `max.poll.interval.ms`, `max.poll.records`, handler duration | Coordinator logs and group state |
| Slow consumer group startup | Instance start timings, subscriptions | `group.initial.rebalance.delay.ms` |
| New member cannot join | `group.id`, `group.instance.id`, protocol | `group.max.size`, session timeout bounds, coordinator logs |
| Excessive partition assignment churn | `partition.assignment.strategy`, subscriptions, static identity | Protocol compatibility and group coordinator |
| `FencedInstanceIdException` | Duplicate `group.instance.id` | Coordinator logs confirming member fencing |
| Client cannot use desired session timeout | Actual `session.timeout.ms` value | `group.min.session.timeout.ms` and `group.max.session.timeout.ms` |
| New consumer protocol has unexpected heartbeat/session | `group.protocol` and client version | `group.consumer.heartbeat.interval.ms`, `group.consumer.session.timeout.ms` |

This table points to where to start investigating. A symptom can stem from combined causes, such as oversized batches paired with slow downstreams and an overloaded coordinator broker.

## 7. Classic Configuration Example for Java Consumers

Client example:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092
group.id=orders-projection
client.id=orders-projection-0
group.instance.id=orders-projection-0
group.protocol=classic
session.timeout.ms=45000
heartbeat.interval.ms=15000
max.poll.interval.ms=300000
max.poll.records=100
enable.auto.commit=false
partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

Broker example:

~~~properties
group.min.session.timeout.ms=6000
group.max.session.timeout.ms=1800000
group.initial.rebalance.delay.ms=3000
group.max.size=1000
~~~

These values only illustrate a classic deployment. Always verify effective configurations, broker limits, and actual client versions.

Spring Boot can pass client properties as follows:

~~~properties
spring.kafka.consumer.group-id=orders-projection
spring.kafka.consumer.properties[group.instance.id]=orders-projection-0
spring.kafka.consumer.properties[session.timeout.ms]=45000
spring.kafka.consumer.properties[heartbeat.interval.ms]=15000
spring.kafka.consumer.properties[max.poll.interval.ms]=300000
spring.kafka.consumer.properties[max.poll.records]=100
~~~

If running multiple replicas, each instance needs its own `group.instance.id`. With Spring listener concurrency greater than one, verify how your Spring Kafka version generates identities for child consumers.

## 8. How to Inspect Broker and Client Configurations

### 8.1. Inspecting Broker Configuration

You can inspect broker configuration via the CLI:

~~~bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type brokers \
  --entity-name 1 \
  --describe --all
~~~

This command displays broker configurations depending on version and permissions. Some settings come from static files, while others may be dynamically overridden. Distinguish between default values, config-file values, and dynamic overrides.

To check broker default configs, syntax supports `--entity-default` depending on CLI version:

~~~bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type brokers \
  --entity-default \
  --describe --all
~~~

If your distribution's CLI does not support this option, check `--help` and your version's documentation.

### 8.2. Inspecting Consumer Groups

Check status and lag:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-projection
~~~

If supported by your CLI version, inspect members and assignments:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-projection \
  --members --verbose
~~~

Check group state:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-projection \
  --state
~~~

Options and output fields vary by version. Use `--help` if the CLI does not accept an argument.

### 8.3. Inspecting Actual Client Configurations

Client configurations should be verified on the running process itself, not just by reading template files. You can:

- Enable consumer config logging at startup in a safe environment.
- Log resolved key values after loading environment variables/configs.
- Check command-line flags, environment variables, Spring profiles, and ConfigMaps/Secrets.
- Log the group ID, client ID, group instance ID, and protocol.
- Cross-check the exact `kafka-clients` version actually loaded by the application.

Never log credentials, passwords, JAAS configs, or sensitive data when dumping configurations.

## 9. Step-by-Step Rebalance Diagnostic Workflow

When a consumer group rebalances continuously, follow this order:

1. **Confirm protocol:** check whether the client uses classic or the new consumer group protocol.
2. **Confirm group identity:** verify `group.id`, `group.instance.id`, and actual member count.
3. **Check poll progress:** measure gaps between polls and batch processing times.
4. **Check heartbeat/session:** compare heartbeats, session timeouts, and corresponding broker bounds.
5. **Check assignments:** review assignors, subscriptions, and partition counts.
6. **Check broker coordinator:** look for JoinGroup, SyncGroup, heartbeat, fencing, and coordinator movement logs.
7. **Check system load:** measure CPU, network, GC, downstream latency, and consumer lag.
8. **Test one change:** modify only one configuration group at a time to isolate cause and effect.
9. **Verify after change:** monitor rebalance count, partition assignments, lag, and recovery time.

Do not raise all timeouts simultaneously. If the problem is a hung handler, raising session timeout and max poll interval may only keep partitions stuck longer.

## 10. Common Misconceptions

### session.timeout.ms is a broker configuration

False in the classic protocol. It is a client configuration sent when joining the group; the broker defines min/max limits. With the new consumer protocol, heartbeats/sessions are governed by corresponding broker configurations.

### max.poll.interval.ms is configured on the broker

False. It is a client configuration controlling the maximum gap between polls. The broker reacts when a member no longer meets group progress requirements per the protocol.

### group.initial.rebalance.delay.ms fixes all rebalances

False. It primarily delays the initial rebalance to batch arriving members. It does not fix lost heartbeats, overly slow handlers, duplicate static IDs, or constantly changing subscriptions.

### Increasing session timeout always makes a group more stable

False. Larger timeouts reduce the risk of evicting members due to brief interruptions, but delay detection of dead consumers. Choose based on recovery targets and acceptable unhandled-partition duration.

### Adding more consumers always increases throughput

False. A partition within the same group is assigned to at most one consumer at a time. Consumers exceeding the partition count may receive no assignment.

### Static membership completely eliminates rebalances

False. `group.instance.id` reduces rebalances caused by short restarts of the same logical instance. Changes to topology, subscriptions, partitions, or assignors can still cause the group to rebalance.

## 11. Checklist for Identifying the Right Configuration Side

- [ ] Confirmed whether clients use classic or the new consumer group protocol.
- [ ] `group.id` matches the processing pipeline and is not accidentally shared across independent applications.
- [ ] `group.instance.id` is stable and unique if using static membership.
- [ ] In classic protocol, `session.timeout.ms` is within broker min/max bounds.
- [ ] In classic protocol, `heartbeat.interval.ms` is appropriate for the session timeout.
- [ ] `max.poll.interval.ms` fits actual batch processing times.
- [ ] `max.poll.records` does not cause batches to exceed processing limits.
- [ ] Assignors are compatible across members in the classic protocol.
- [ ] `group.initial.rebalance.delay.ms` is tuned only for initial rebalance goals.
- [ ] `group.max.size` suffices for the expected number of members.
- [ ] If using the new consumer protocol, broker `group.consumer.*` configs have been checked.
- [ ] Runtime configs, broker effective configs, and coordinator logs have been cross-checked.
- [ ] Rebalances, lag, poll intervals, and processing times were measured before making changes.

Rebalancing is the outcome of coordination between consumer clients and the group coordinator. Clients govern how they join, heartbeat, poll, and subscribe; brokers enforce limits, store group state, and execute coordination. Identifying which side owns each configuration enables targeted changes and prevents adjusting the wrong parameters and prolonging incidents.
