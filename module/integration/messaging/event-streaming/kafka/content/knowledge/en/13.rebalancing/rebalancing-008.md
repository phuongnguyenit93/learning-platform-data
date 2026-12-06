# Reducing Rebalances During Application Deployments or Restarts

Whenever a consumer joins, leaves a consumer group, or loses connectivity long enough, Kafka may have to reassign partitions. This process is called a **rebalance**. Rebalancing is a necessary mechanism for a group to adapt to membership changes, yet if it occurs repeatedly during deployments or application restarts, data reading can be disrupted, consumers may have to reprocess records, and latency increases.

To reduce unnecessary rebalances, coordinate deployment patterns, shutdown duration, assignment mechanisms, and membership configurations. Three key approaches are controlled rolling deployments, using **static membership** when instances have stable identities, and using the **cooperative-sticky assignor** to revoke only the partitions that actually need to move.

## 1. Why Do Application Deployments Cause Rebalances?

A consumer group maintains a member list and assigns partitions to each consumer. When membership or subscriptions change, the group coordinator coordinates with members to update assignments.

Common scenarios:

- A new consumer starts and joins the group.
- A consumer shuts down gracefully or crashes.
- Containers/pods are replaced during a deployment.
- Liveness/readiness probes cause instances to restart continuously.
- Network disruptions between consumers and brokers prevent heartbeats from reaching the coordinator.
- Consumers fail to call poll within the allowed time because batch processing takes too long.
- Partition counts, subscriptions, or partition assignor configurations change.

During a rolling deployment, if all instances stop and restart simultaneously, the group can undergo multiple membership changes. With eager rebalance, members may have to pause processing and revoke all partitions before new assignments apply. Even if deploying one instance at a time, if new and old instances join and leave continuously, multiple rebalances can still occur.

~~~mermaid
flowchart TD
    A["Deploy new version"] --> B["Old consumer stops"]
    B --> C["Group sees membership change"]
    C --> D["Coordinator initiates rebalance"]
    D --> E["Partitions are reassigned"]
    E --> F["Consumers resume polling"]
    F --> G["Application stabilizes"]
~~~

The operational goal is to minimize membership changes and reduce the number of partitions paused or moved during each rebalance. Rebalances cannot be eliminated completely when group topology genuinely changes.

## 2. Distinguishing Eager and Cooperative Rebalance

The partition assignor determines how partitions are distributed among group members. Two key protocol styles are eager and cooperative.

### Eager Rebalance

In eager rebalance, participating consumers revoke all partitions they currently hold before receiving new assignments. Consequently, a small membership change can temporarily pause processing across many partitions, including partitions that do not need to move to another consumer.

### Cooperative Rebalance

Cooperative rebalance transfers partitions incrementally. Consumers revoke only partitions that need to move; partitions remaining with the same consumer can continue being processed. In the next rebalance round, the group completes assigning the revoked partitions.

**The cooperative-sticky assignor** combines two goals:

- Sticky: strives to keep partitions on their previous consumers if the assignment remains valid, reducing partition movement.
- Cooperative: revokes only partitions that need to move instead of revoking the entire assignment at once.

| Criterion | Eager | Cooperative |
|---|---|---|
| Revocation scope | May revoke all partitions of members | Revokes only partitions needing transfer |
| Processing disruption | Potentially broader | Typically narrower |
| Rebalance rounds | One round under the eager protocol | May take multiple rounds to finish handover |
| Preserving old assignment | Depends on assignor | Sticky tries to keep assignments stable |
| Goal | Simplicity, broad compatibility | Reduce partition movement and disruption time |

Cooperative rebalance reduces disruption scope, yet does not guarantee zero rebalances. When a member is permanently lost, a consumer is added, or partition counts change, the group still must adjust assignments.

## 3. Configuring CooperativeStickyAssignor

With the Kafka Java Consumer, you can configure the partition assignment strategy:

~~~properties
partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

Java example:

~~~java
import java.util.List;
import java.util.Properties;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("group.id", "billing-service");
properties.put("key.deserializer", StringDeserializer.class.getName());
properties.put("value.deserializer", StringDeserializer.class.getName());
properties.put(
    "partition.assignment.strategy",
    "org.apache.kafka.clients.consumer.CooperativeStickyAssignor"
);

KafkaConsumer<String, String> consumer =
    new KafkaConsumer<>(properties);
consumer.subscribe(List.of("orders.events"));
~~~

In environments with multiple consumer versions running during a rolling upgrade, ensure members have compatible assignor sets and share a common assignor. Assignment protocol changes should follow the compatibility plan for your Kafka client version; avoid changing multiple group and assignor properties simultaneously in a single deployment without testing.

Modern Kafka clients may list multiple default assignors. If switching from eager to cooperative, verify the effective assignor list and how clients pick a common assignor; merely appending `CooperativeStickyAssignor` to the end of the list may not switch the group to it if an eager assignor still takes precedence.

## 4. Static Membership Preserves Consumer Identity Across Restarts

Normally, a consumer joins a group with a coordinator-assigned member ID. When the consumer stops, the group detects the departing member and may rebalance to redistribute partitions.

**Static membership** allows an application to declare a stable `group.instance.id`. The coordinator recognizes the member by this identifier across restarts. If the instance returns within the session timeout, it can resume as the same member and retain its old assignment, avoiding a rebalance caused merely by a short restart.

Example:

~~~properties
group.id=billing-service
group.instance.id=billing-worker-0
session.timeout.ms=60000
~~~

`group.instance.id` must be unique within the same consumer group. If two active consumers use the same ID, Kafka may fence one member with a `FencedInstanceIdException`. Never share the same value across all replicas.

### Choosing a Stable Instance ID

The ID value must stay the same when the same instance restarts, yet differ from other instances in the group.

| Deployment Platform | Suitable ID Generation |
|---|---|
| Kubernetes StatefulSet | Use a stable ordinal, e.g., `billing-0`, `billing-1` |
| Fixed VMs or servers | Use managed node/slot names |
| Deployments with random pod names | Requires a stable slot/identity mechanism; a new pod UID per restart cannot preserve static identity |
| Multiple consumers in one JVM | Each consumer needs its own ID; check how the framework suffixes each child container |

Do not use hostnames or pod names if the platform generates a new name on every replacement when the goal is preserving membership across restarts. Also, do not assign an ID to a new instance while the old instance is still running.

### Static Membership Is Not Free

A static member need not be treated as a new member after a short restart. However, if an instance dies permanently, the coordinator may have to wait for the session timeout before concluding the member is lost and reassigning its partitions to other consumers. Therefore:

- A session timeout that is too short may not cover restart time.
- A session timeout that is too long delays detecting an instance that truly died.
- Duplicate IDs can fence active members.
- During deployment, factor drain, shutdown, image pull, startup, and group-join times into the expected restart window.

Static membership fits instances with stable identities and predictable restart windows. For workloads with continuously churned pods, dynamic membership with cooperative assignors and sound rollouts may be more suitable.

## 5. Configuring Static Membership in Java

Example of a consumer with a fixed per-slot ID:

~~~java
Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("group.id", "billing-service");
properties.put("group.instance.id", "billing-worker-0");
properties.put("session.timeout.ms", 60_000);
properties.put("heartbeat.interval.ms", 20_000);
properties.put("partition.assignment.strategy",
    "org.apache.kafka.clients.consumer.CooperativeStickyAssignor");
properties.put("enable.auto.commit", false);
~~~

`billing-worker-0` is illustrative. Each replica must receive a distinct ID, and the same slot's ID must remain stable across restarts.

With dynamic membership, a consumer typically sends `LeaveGroup` on graceful shutdown so the coordinator can reassign promptly. With static membership, temporary departures are handled differently: the coordinator can hold membership until the session timeout rather than immediately removing that slot. This enables quick restarts without triggering an immediate rebalance.

## 6. Heartbeat, Session Timeout, and Max Poll Interval

These three settings govern different aspects of liveness:

| Configuration | Meaning |
|---|---|
| `heartbeat.interval.ms` | Interval between heartbeats sent by the consumer to the group coordinator in the classic consumer group protocol |
| `session.timeout.ms` | Duration the coordinator waits for a valid heartbeat before considering a member disconnected |
| `max.poll.interval.ms` | Maximum time between two polls; exceeding it indicates the application is not processing/progressing at the expected cadence |

In the classic consumer group protocol, `heartbeat.interval.ms` is typically set lower than `session.timeout.ms`, often around one-third of the session timeout. This is a reference guideline; check client and broker constraints.

Successful heartbeats do not prove the application is processing records. A consumer can continue heartbeating while business code is hung or taking too long. `max.poll.interval.ms` adds detection for cases where the consumer fails to call poll frequently enough.

When `max.poll.interval.ms` is exceeded:

- The consumer may be considered stalled and the group needs to redistribute partitions.
- With static membership, redistribution may be delayed until the session timeout expires.
- Increasing `max.poll.interval.ms` also lengthens the time required to detect a hung consumer.

Do not blindly increase `session.timeout.ms` and `max.poll.interval.ms` to reduce rebalances. First measure batch processing times, poll gaps, GC pauses, and actual restart durations.

### Notes on the New Consumer Group Protocol

In Kafka clients/brokers supporting the new consumer group protocol (`group.protocol=consumer`), certain heartbeat and session timeout settings are managed by the broker rather than relying solely on classic client properties. Configuration names and bounds may differ by version. Confirm the protocol in use before applying heartbeat/session timeout examples from this article.

## 7. Graceful Shutdown to Avoid Losing Progress

When shutting down an application, give consumers time to finish in-progress work and save checkpoints safely:

1. Stop accepting new work or stop dispatching records to workers.
2. Wait for in-flight records to complete within the shutdown budget.
3. Commit offsets of contiguously completed records per partition.
4. Close the consumer/listener container properly.
5. Let the process exit before the orchestrator sends SIGKILL.

If a consumer commits before finishing processing, the application may skip records on restart. If processing finishes without committing, records may be re-read. Therefore, business processing should be idempotent whenever side effects can repeat.

With the Java Consumer API, you can use `wakeup()` to wake `poll()` from another thread and close the consumer on its owning thread:

~~~java
private final AtomicBoolean running = new AtomicBoolean(true);
private KafkaConsumer<String, String> consumer;

public void stop() {
    running.set(false);
    consumer.wakeup();
}

public void run() {
    try {
        while (running.get()) {
            var records = consumer.poll(Duration.ofMillis(500));
            processAndCommitSafely(records);
        }
    } catch (WakeupException exception) {
        if (running.get()) {
            throw exception;
        }
    } finally {
        consumer.close(Duration.ofSeconds(30));
    }
}
~~~

This is an illustrative skeleton. `processAndCommitSafely` must ensure only completed offsets are committed. Do not call arbitrary `KafkaConsumer` APIs from a shutdown thread; `KafkaConsumer` is not thread-safe, and `wakeup()` is the mechanism designed for this scenario.

In Spring Kafka, let Spring `ApplicationContext` shutdown manage the listener container lifecycle and configure suitable timeouts. Do not spin up a separate consumer inside `@PreDestroy` to commit on behalf of the running consumer.

## 8. Rolling Deployments with Multiple Replicas

Rolling updates reduce how many members change at once:

1. Determine the current replica count, partition count, and consumer concurrency.
2. Choose a small `maxUnavailable`, often starting at 1 for workloads needing high availability.
3. Wait for the new pod to become ready and its consumer to join the group stably before replacing the next pod.
4. Allow the old pod to drain work and shut down gracefully.
5. Monitor rebalance count, consumer lag, unconsumed intervals, and commit errors throughout the deployment.

With a Kubernetes Deployment, you can use a rolling update:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-consumer
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: example/billing-consumer:1.2.0
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
~~~

This is a skeleton example, not an as-is configuration for every cluster. `preStop` sleep only adds a delay before the container receives the termination signal; it does not drain Kafka listeners on its own. The application must still handle SIGTERM, stop fetching new records, and finish in-flight work. `terminationGracePeriodSeconds` must exceed actual drain/shutdown duration; if it expires, Kubernetes may forcibly terminate the container.

When using `maxSurge: 1`, a new pod can join the group before an old pod leaves, temporarily increasing membership and triggering a rebalance. A cooperative assignor revokes fewer partitions; static membership can preserve slots if identity and rollout are properly designed. Test in staging to verify the exact sequence.

If combining static membership with `maxSurge` greater than 0, never let a new pod reuse the `group.instance.id` of an old pod while both are running. Two members sharing an ID will fence each other or cause one to be evicted. Transfer a slot only after the old member has stopped and its ID is released; with a StatefulSet, rolling out by ordinal makes slot management much more stable.

## 9. Spring Boot and Spring Kafka Configuration

Example consumer configuration using the cooperative-sticky assignor and static instance ID:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: billing-service
      enable-auto-commit: false
      properties:
        partition.assignment.strategy: org.apache.kafka.clients.consumer.CooperativeStickyAssignor
        group.instance.id: ${KAFKA_GROUP_INSTANCE_ID}
        session.timeout.ms: 60000
        heartbeat.interval.ms: 20000
        max.poll.interval.ms: 300000
    listener:
      ack-mode: record
~~~

`KAFKA_GROUP_INSTANCE_ID` must be provisioned uniquely per consumer instance and remain stable when that instance restarts. Never give every replica the same value.

If the listener container has concurrency greater than 1, each child consumer needs a unique group instance ID. Some Spring Kafka versions automatically append suffixes to `group.instance.id` per concurrency thread; verify the behavior of your framework version and inspect actual IDs at consumer startup.

`AckMode` `record` is just an example of when the container commits after the listener successfully processes a record. Choose `RECORD`, `BATCH`, or `MANUAL` according to your application's processing semantics; ack settings do not prevent rebalances if listeners take too long.

## 10. Reducing Rebalances Caused by Slow Processing or App Errors

Not all rebalances stem from deployments. A consumer can repeatedly leave a group if:

- Processing a batch takes too long and exceeds `max.poll.interval.ms`.
- Long GC pauses prevent the consumer from polling/heartbeating on schedule.
- Slow downstream databases/APIs block the listener.
- Containers lack CPU or memory, leading to throttling/OOM.
- Readiness/liveness probes are overly aggressive, causing restarts merely under high load.

Remediation steps:

- Measure p95/p99 processing times and adjust `max.poll.records` accordingly.
- Decouple slow I/O from the poll thread while bounding worker queues and keeping commit ordering safe.
- Increase resources or optimize bottlenecked dependencies.
- Base probes on actual application health; do not treat transient lag as a liveness failure.
- Increase `max.poll.interval.ms` only when metrics prove batches genuinely require longer durations.
- Monitor GC pauses, CPU throttling, OOMs, and pod restart counts.

## 11. When Is a Rebalance Necessary?

Do not try to eliminate every rebalance. Several changes require the group to update assignments:

| Change | Why Adjustment Is Needed |
|---|---|
| Increasing/decreasing consumer count | Redistribute partitions to utilize new members or handle lost members |
| Increasing topic partition count | New partitions must be assigned to consumers |
| Changing subscriptions | The set of partitions the group needs to read changes |
| Member permanently lost | That member's partitions must be reassigned to resume processing |
| Changing assignor/protocol | The group must agree on how assignments are distributed |

Cooperative assignors, static membership, and rolling deployments reduce rebalances caused by transient changes. They do not replace the need to redistribute when topology genuinely changes.

## 12. Monitoring Rebalances During Deployments

During each deployment or restart, monitor:

- Rebalance count and duration per rebalance.
- Partitions revoked/assigned per member.
- Consumer group state and active member count.
- Consumer lag per partition and post-rebalance catch-up rate.
- Startup time, group join time, and listener readiness time.
- Restart counts, restart reasons, and shutdown duration.
- `max.poll.interval.ms` violations, heartbeat/session timeouts, and coordinator errors.
- CPU, memory, GC pauses, network latency, and downstream request latency.

Common tools:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group billing-service
~~~

On Windows, use `kafka-consumer-groups.bat` under `bin/windows`. This command displays members/assignments/lag depending on CLI version; to find exact rebalance causes and durations, combine consumer logs, coordinator logs, and client/broker metrics.

## 13. Runbook When Deployments Cause Continuous Rebalances

1. Verify `group.id` remains consistent between old and new versions.
2. Check member count, partition assignments, and exact pod restart timestamps.
3. Inspect logs to determine whether rebalances stem from `LeaveGroup`, session timeouts, poll timeouts, or subscription/partition changes.
4. Verify the effective partition assignor; if needed, plan a migration to `CooperativeStickyAssignor`.
5. If using static membership, confirm `group.instance.id` is stable and unique.
6. Verify graceful shutdown, termination grace periods, and drain durations.
7. Measure batch processing times, poll gaps, heartbeats, GC, and downstream latency.
8. Redeploy in a rolling manner with a small `unavailable` count, waiting for the group to stabilize between steps.
9. Confirm lag returns to normal, partition assignments stabilize, and zero commit errors occur before concluding the rollout.

Avoid changing `group.id`, partition count, assignor, static instance ID, and timeouts simultaneously without a migration plan. Changing multiple variables at once makes identifying rebalance root causes harder and can produce unexpected assignments.

## 14. Self-Check Exercises

1. Why can restarting a dynamic member trigger a rebalance?
2. How does cooperative rebalance differ from eager rebalance in terms of revoked partition scope?
3. Why must `group.instance.id` be both stable and unique?
4. How can a static member restarting within the session timeout avoid a rebalance? Conversely, what happens when the instance dies permanently?
5. How does `max.poll.interval.ms` differ from `session.timeout.ms`?
6. Why is `preStop: sleep 10` insufficient to guarantee a consumer has drained safely?
7. During a rolling deploy with `maxSurge: 1`, why can group membership temporarily increase?

## Conclusion

Reducing rebalances during application deployments or restarts requires combining multiple layers. The cooperative-sticky assignor limits how many partitions must be revoked and moved; static membership preserves consumer identity across short restarts; graceful shutdown and rolling deployments keep membership changes controlled. Heartbeat, session, and poll timeouts must be chosen according to restart durations, processing times, and failure detection requirements.

Measure rebalances, partition movement, consumer lag, poll gaps, and shutdown times in staging before broad rollout. The goal is for consumers to continue processing stably across planned restarts while still detecting and replacing genuinely lost members.
