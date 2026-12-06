# Idempotency, Timeouts, and Verifying Administrative Operation Outcomes

The Kafka Admin API lets applications create topics, increase partitions, modify configurations, manage ACLs, and inspect cluster state. These operations are typically executed through `AdminClient` and return results asynchronously. In distributed environments, a request may have been applied by the broker while the response was lost or arrived late. Consequently, an application cannot conclude an operation failed simply because the caller received a timeout.

Safe administration requires combining three principles:

- **Define the desired state:** specify the target topic, partitions, configs, or ACLs.
- **Execute operations in a controlled manner:** classify errors, configure timeouts, and bound retries.
- **Reconcile against actual state:** use describe APIs to verify what the broker applied before resending operations.

This is how idempotent behavior is built at the application layer. Not every Admin API has the same idempotency semantics; you must understand the meaning of each operation and verify the resulting state.

## 1. Why do administrative operations need idempotency?

Suppose an automation calls `CreateTopics` to create topic `orders`. The broker creates the topic successfully, but the response is lost due to a network blip. The client gets a timeout and does not know whether the topic was created.

If the application blindly resends the request, the broker may return `TopicExistsException`. This is not necessarily a business error: either the first request succeeded, or the topic already existed beforehand with a different configuration.

Similar scenarios occur with other operations:

- `CreatePartitions` increased partitions, but the response timed out.
- `IncrementalAlterConfigs` updated configs, but the caller did not receive the result.
- `DeleteTopics` requested deletion, but deletion has not finished yet.
- An administrative request targets multiple topics, where some succeed and some fail.

Sequence diagram for an ambiguous timeout:

~~~mermaid
sequenceDiagram
    participant App as Admin application
    participant Broker as Kafka broker/controller

    App->>Broker: Create topic orders
    Broker->>Broker: Apply topic creation
    Broker--xApp: Response lost
    Note over App: Caller gets timeout<br/>unknown whether operation applied
    App->>Broker: Describe topic orders
    Broker-->>App: Actual state
    App->>App: Compare desired state with actual state
~~~

A timeout reflects the caller's wait expiration. It is not proof that the broker rolled back the operation.

## 2. What is idempotency at the Admin API layer?

An idempotent operation can be invoked repeatedly while leaving the final state identical to executing it once. For Kafka administration, a practical design is to describe the desired state and reconcile it against the actual state.

Desired state example:

- Topic `orders` exists.
- Topic has 12 partitions.
- Each partition has replication factor 3.
- `min.insync.replicas` equals 2.

Instead of blindly issuing a create command on every run, the application checks existing state first, applies only missing changes, and reads back to confirm.

| Operation | Behavior when re-invoked | Safe handling |
|---|---|---|
| `CreateTopics` | May return `TopicExistsException` if the topic already exists | Describe topic and compare partitions, replicas, and configs |
| `CreatePartitions` | Cannot reduce partitions; repeating current count may be rejected | Read current partition count; increase only when below target |
| `IncrementalAlterConfigs` with `SET` | Sets config to the specified value | Re-read config to verify |
| `IncrementalAlterConfigs` with `DELETE` | Removes override to fall back to default | Verify override/default state |
| `IncrementalAlterConfigs` with `APPEND` | Can add elements to list-typed configs | Do not repeat blindly; read list before and after |
| `DeleteTopics` | Topic may be in deleting state or already gone | Describe and confirm final state |
| `CreateAcls` | ACL binding may already exist | Describe ACLs to compare actual bindings |

Key distinction: **desired-state idempotency differs from protocol-request idempotency**. The application must verify outcomes rather than assuming every repeated request is safe.

## 3. AdminClient returns results asynchronously

Java `AdminClient` exposes administrative APIs returning result objects that contain `KafkaFuture` instances. For example:

~~~java
CreateTopicsResult result =
    admin.createTopics(List.of(new NewTopic("orders", 6, (short) 3)));

result.all().get();
~~~

Calling `createTopics` returns before the operation finishes. Calling `get` blocks for the result. In production code, always use explicit timeouts and handle exceptions.

Several API results provide per-resource futures:

- `CreateTopicsResult` has a future map keyed by topic.
- `CreatePartitionsResult` has a future map keyed by topic.
- `AlterConfigsResult` or `IncrementalAlterConfigsResult` has futures keyed by `ConfigResource`.
- `DeleteTopicsResult` has futures keyed by topic name.

When operating on multiple resources, do not assume all succeed or all fail together. Some resources may succeed while others fail. Check per-resource results when accurate recovery is required.

## 4. Distinguishing timeout layers

`AdminClient` has multiple timeout layers with distinct meanings.

| Configuration | Scope | Meaning |
|---|---|---|
| `request.timeout.ms` | Single network request | How long the client waits for a response before marking that request timed out |
| `default.api.timeout.ms` | Single Admin API operation | Default operation timeout when no explicit timeout is passed |
| Timeout passed to `Future.get` | Waiting application thread | Bound on how long the caller waits for the future result |
| `retry.backoff.ms` | Client retries | Base pause between retry attempts |
| `retry.backoff.max.ms` | Client retries | Upper bound for exponential backoff on supported clients |
| `transaction.timeout.ms` | Kafka transactions | Not an Admin API timeout |

Do not confuse request timeout with API timeout. A single administrative operation may trigger multiple requests or require coordinator/controller processing time; the default API timeout covers the client-side operation budget.

### 4.1. Timeout when waiting on Future.get()

Example:

~~~java
try {
    result.all().get(30, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Caller wait timed out.
}
~~~

A timeout in `Future.get` does not prove the request was canceled at the broker. The request may still be in progress, or may have succeeded while the response has not arrived.

After a timeout, the next step should be reading actual state via a describe API. Resend the operation only after determining current state and applying the operation's retry rules.

### 4.2. API timeout and request timeout

You can configure `AdminClient`:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092
client.id=platform-admin
request.timeout.ms=30000
default.api.timeout.ms=60000
retry.backoff.ms=200
retry.backoff.max.ms=1000
~~~

These values are examples. Choose timeouts based on network latency, controller load, operation size, and automation SLAs.

Setting timeouts too high can hang jobs when the cluster is unhealthy. Setting timeouts too low can cause the application to report errors while brokers are still executing the operation.

## 5. AdminClient internal retries vs. application retries

`AdminClient` can internally retry certain transient errors per protocol and client configuration. Applications should not wrap calls in unbounded outer retry loops without classifying errors.

Common error categories:

| Error category | Examples | Action |
|---|---|---|
| Transient errors | `NetworkException`, broker/controller unavailable, request timeout | Let client retry; if final outcome is unknown, reconcile with describe |
| Already exists | `TopicExistsException` | Describe and compare with desired config |
| Invalid state | `InvalidPartitionsException`, `InvalidConfigurationException` | Read current state, fix desired state, or halt |
| Access permissions | `AuthorizationException` | Do not retry repeatedly; check ACLs/principal |
| Invalid config | `ConfigException`, invalid request | Fix input or client version |
| Resource not found | `UnknownTopicOrPartitionException` | Verify resource name and operation status |
| Unknown outcome after timeout | Caller does not know whether broker applied change | Read actual state before deciding |

Retries only make sense for recoverable errors. Authorization failures or invalid configurations will not resolve themselves across retries.

An application retry loop should enforce:

- Maximum attempt count.
- Overall deadline.
- Exponential backoff and jitter.
- Retriable vs. non-retriable classification.
- Reconciliation between attempts.
- Per-resource logging and metrics.

Do not retry an entire batch if only one topic failed while the other topics were already created successfully.

## 6. Safe CreateTopics pattern

The goal is not merely sending `CreateTopics`, but ensuring the topic reaches its desired state.

Example ensuring topic `orders` has 6 partitions and replication factor 3:

~~~java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.CreateTopicsResult;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.admin.TopicDescription;
import org.apache.kafka.common.errors.TopicExistsException;

public class TopicProvisioner {

    public static void ensureTopic(
            AdminClient admin,
            String topicName,
            int expectedPartitions,
            short expectedReplicationFactor) throws Exception {

        NewTopic request = new NewTopic(
            topicName,
            expectedPartitions,
            expectedReplicationFactor
        );

        try {
            CreateTopicsResult result =
                admin.createTopics(List.of(request));

            result.all().get(30, TimeUnit.SECONDS);

        } catch (ExecutionException exception) {
            if (!hasCause(exception, TopicExistsException.class)) {
                throw exception;
            }
            // Topic already exists: inspect actual state below.

        } catch (TimeoutException timeout) {
            // Outcome unknown. Do not immediately re-send create.
            // Reconcile using describe topic.
        }

        TopicDescription actual = admin
            .describeTopics(List.of(topicName))
            .allTopicNames()
            .get(30, TimeUnit.SECONDS)
            .get(topicName);

        if (actual.partitions().size() != expectedPartitions) {
            throw new IllegalStateException(
                "Partition count mismatch for " + topicName
            );
        }

        boolean replicationMatches = actual.partitions()
            .stream()
            .allMatch(partition ->
                partition.replicas().size() == expectedReplicationFactor
            );

        if (!replicationMatches) {
            throw new IllegalStateException(
                "Replication factor mismatch for " + topicName
            );
        }
    }

    private static boolean hasCause(
            Throwable error,
            Class<? extends Throwable> expectedType) {

        Throwable current = error;

        while (current != null) {
            if (expectedType.isInstance(current)) {
                return true;
            }
            current = current.getCause();
        }

        return false;
    }
}
~~~

This example checks if the topic exists and verifies partition count and replication factor. In production implementations, when `CreateTopics` times out, `describeTopics` may need to be retried within a short deadline because creation may still be finishing. If the topic still has not appeared after the deadline, the job should report an unknown state or continue reconciliation per policy; never run an infinite create loop.

If the actual replication factor differs from target, increasing replication factor is not performed via `CreateTopics`. Plan a separate replica reassignment. Similarly, partition counts can only be increased, not decreased, via `CreatePartitions`.

### 6.1. validateOnly does not replace reconciliation

`CreateTopicsOptions` can use `validateOnly` to check a request without creating the topic:

~~~java
CreateTopicsOptions options =
    new CreateTopicsOptions().validateOnly(true);

admin.createTopics(List.of(request), options);
~~~

`validateOnly` helps catch certain request errors before execution. It does not reserve topic names, prevent cluster changes between validation and creation, or prove the real operation will succeed afterward.

## 7. Increasing partitions by desired state

`CreatePartitions` only increases partition counts. Automation should read the current partition count and compare it against the target.

~~~java
int currentCount = admin
    .describeTopics(List.of(topicName))
    .allTopicNames()
    .get(15, TimeUnit.SECONDS)
    .get(topicName)
    .partitions()
    .size();

if (currentCount < desiredCount) {
    admin.createPartitions(
        Map.of(topicName, NewPartitions.increaseTo(desiredCount))
    ).all().get(30, TimeUnit.SECONDS);
} else if (currentCount > desiredCount) {
    throw new IllegalStateException(
        "Kafka partitions cannot be reduced by CreatePartitions"
    );
}

// Read back to verify actual partition count.
~~~

If the partition increase succeeded while the response timed out, the next run will observe the new partition count. When actual state matches desired state, there is no need to resend `CreatePartitions`.

Note that increasing partitions can change key-to-partition mapping under the default partitioner. Records with the same key sent after the partition increase may route to a different partition, affecting topic-wide key ordering. Evaluate business impact before increasing partitions.

## 8. Modifying configs with IncrementalAlterConfigs

For topic configurations, prefer `IncrementalAlterConfigs` on supported versions instead of replacing all configs with the legacy `AlterConfigs`.

Example setting `min.insync.replicas` to 2:

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AlterConfigOp;
import org.apache.kafka.clients.admin.ConfigEntry;
import org.apache.kafka.common.config.ConfigResource;

ConfigResource resource = new ConfigResource(
    ConfigResource.Type.TOPIC,
    "orders"
);

AlterConfigOp setMinIsr = new AlterConfigOp(
    new ConfigEntry("min.insync.replicas", "2"),
    AlterConfigOp.OpType.SET
);

admin.incrementalAlterConfigs(
    Map.of(resource, List.of(setMinIsr))
).all().get(30, TimeUnit.SECONDS);
~~~

Operation types:

| Operation | Meaning | Idempotency notes |
|---|---|---|
| `SET` | Set config to specified value | Usually suits desired-state reconciliation |
| `DELETE` | Remove override to use default value | Verify effective/default config afterward |
| `APPEND` | Add value to list-typed config | Do not repeat blindly as it may duplicate entries |
| `SUBTRACT` | Remove value from list-typed config | Read back to confirm final list |

After `SET` or `DELETE`, call `describeConfigs` to verify. With `DELETE`, the effective value may come from broker defaults or inherited configs; distinguish removing an override from the effective value disappearing.

### 8.1. Reading back config after modification

~~~java
Config actual = admin.describeConfigs(List.of(resource))
    .all()
    .get(15, TimeUnit.SECONDS)
    .get(resource);

String effectiveValue = actual.entries()
    .stream()
    .filter(entry -> entry.name().equals("min.insync.replicas"))
    .map(ConfigEntry::value)
    .findFirst()
    .orElse(null);

if (!"2".equals(effectiveValue)) {
    throw new IllegalStateException(
        "min.insync.replicas was not applied as expected"
    );
}
~~~

Some configs may be flagged as default or synonym. If your goal is verifying a specific override, check config entry metadata and config synonyms appropriate for your Kafka version instead of comparing values alone.

## 9. DeleteTopics and asynchronous deletion state

`DeleteTopics` also yields an unknown outcome when the caller times out. The topic may have received the deletion request while metadata has not vanished immediately.

Safe workflow:

1. Send `DeleteTopics`.
2. Wait on the future within a deadline.
3. On timeout or unclear response, call `DescribeTopics`.
4. If the topic no longer exists, consider the desired state reached.
5. If the topic still exists, inspect controller status, `delete.topic.enable` config, permissions, and broker logs.
6. Resend the request only according to bounded retry policies.

Deleting a topic is a destructive operation. Automation should require exact resource names, write audit logs, and inspect topic listings before deleting. Do not treat `UnknownTopicOrPartitionException` as sole proof of success if the topic name could have been mistyped.

## 10. Multiple resources can partially succeed

When invoking an API across multiple topics or `ConfigResource` items, the outcome is not necessarily atomic across the whole list.

Example creating three topics at once:

~~~java
CreateTopicsResult result = admin.createTopics(List.of(
    new NewTopic("orders", 6, (short) 3),
    new NewTopic("payments", 6, (short) 3),
    new NewTopic("shipments", 3, (short) 3)
));
~~~

`orders` and `payments` may succeed while `shipments` fails due to configuration or permissions. The aggregate `result.all()` future may fail if one part fails, but that does not roll back the topics that succeeded.

How to handle:

- Read futures per topic from `result.values()`.
- Record status individually per resource.
- Reconcile each resource against desired state.
- Retry only failed resources or resources in unknown state.
- Do not delete succeeded resources merely to simulate batch rollback unless you have a clear plan.

The Admin API is not a general-purpose transaction across administrative operations. If you must alter multiple resources, design workflows with checkpoints and re-entrancy.

## 11. Java AdminClient: configuration and lifecycle management

Example creating `AdminClient`:

~~~java
import java.time.Duration;
import java.util.Properties;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;

Properties props = new Properties();

props.put(
    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put(AdminClientConfig.CLIENT_ID_CONFIG, "platform-admin");
props.put(AdminClientConfig.REQUEST_TIMEOUT_MS_CONFIG, 30000);
props.put(AdminClientConfig.DEFAULT_API_TIMEOUT_MS_CONFIG, 60000);

try (AdminClient admin = AdminClient.create(props)) {
    // Perform create/describe/alter/delete and verify results.
}
~~~

`AdminClient` maintains network resources and background threads. Reuse one instance across administrative tasks with an appropriate lifecycle, then close via `try-with-resources` or `close` with a timeout.

Do not create a new `AdminClient` for every HTTP request if a service can reuse a single thread-safe client. Manage shutdown so in-flight operations have time to complete or are recorded as unknown.

## 12. Application-layer timeouts, deadlines, and backoff

An administrative workflow should enforce an overall deadline instead of allowing each step to retry indefinitely.

Example:

| Attempt | Illustrative backoff |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.6 seconds |
| 5 | 3.2 seconds |

Add jitter so multiple automations do not retry in lockstep when the controller recovers. Backoff does not replace timeouts; each wait and describe call consumes the deadline budget.

A workflow can proceed as:

1. Read actual state.
2. If already matching desired state, finish successfully.
3. If gaps remain, send one appropriate operation.
4. Wait on the future within timeout.
5. If outcome is unknown, re-describe.
6. If state is not yet reached and error is retriable, back off and retry within limits.
7. If error is permanent or deadline expires, report the exact state and resource.

Do not retry an operation simply because an exception is unrecognized. The safe default is to preserve unknown state and require reconciliation or intervention.

## 13. Modeling administrative operation outcomes

Instead of returning only true/false, automation should represent detailed outcomes:

| Status | Meaning |
|---|---|
| `APPLIED` | Verified actual state matches desired state |
| `ALREADY_SATISFIED` | Resource was already in desired state before the operation |
| `PARTIAL` | Some resources succeeded while others have not reached state |
| `RETRYABLE` | Classified transient error with remaining retry budget |
| `UNKNOWN` | Caller timed out and outcome has not been verified yet |
| `REJECTED` | Permission, configuration, or invalid request error |
| `DRIFT` | Resource exists but differs from desired state and requires a separate change |

The `UNKNOWN` status is critical. It prevents the system from reporting false failures or re-sending destructive operations simply because a response was lost.

An audit record should contain:

- Workflow operation ID.
- Resource type and resource name.
- Desired state.
- Actual state before and after the operation.
- Timestamp, client ID, and principal.
- Attempt count and final exception.
- Final status.

Do not put passwords, tokens, or secrets into audit logs.

## 14. Verifying outcomes with describe APIs

Each operation group has a corresponding read-state API:

| Operation | Verification API |
|---|---|
| `CreateTopics` | `describeTopics`, `describeConfigs` |
| `CreatePartitions` | `describeTopics` |
| `IncrementalAlterConfigs` | `describeConfigs` |
| `DeleteTopics` | `describeTopics` |
| `CreateAcls`/`DeleteAcls` | `describeAcls` |
| Broker/config resource | `describeConfigs` with matching `ConfigResource` |
| Cluster metadata | `describeCluster`, `describeTopics`, or matching API |

Verification must compare the exact target properties. For instance, a topic existing does not mean it has the right partition count, replication factor, or min ISR.

When verifying replica assignments, do not check only the replication factor. Inspect broker IDs in replicas, leaders, ISRs, and rack placement if required by desired state.

## 15. Security and administrative permissions

`AdminClient` uses the principal configured via security protocol, SASL, or SSL. Operations require matching ACL permissions.

For example:

- Creating topics requires corresponding topic administrative rights.
- Altering topic configs requires config alteration rights.
- Deleting topics requires deletion rights.
- Describing topics/configs requires metadata/config read rights.
- Managing ACLs requires ACL administration rights.

`AuthorizationException` is not a transient error to retry repeatedly. Log the denied principal, resource type/name, and operation clearly; never log credentials.

Grant least privilege to automation. A job that only needs to create topics does not need permission to delete topics or edit cluster-wide ACLs.

## 16. Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| `CreateTopics` returns `TopicExistsException` | Topic already existed or previous attempt succeeded | Describe and compare desired state |
| `Future.get` times out yet topic appears | Broker applied operation while response was late/lost | Treat timeout as `UNKNOWN`, reconcile |
| `CreatePartitions` fails on retry | Partition count was already increased in the prior attempt | Describe partition count before resending |
| Alter config reports success yet value differs | Checked wrong override/default or resource | `describeConfigs` and check config entries/synonyms |
| Some topics created, rest failed | API processes per resource without batch rollback | Check per-resource futures |
| `DeleteTopics` times out | Deletion still in progress or response lost | Describe and inspect controller/delete config |
| Retries endlessly without success | Authorization or invalid configuration | Classify non-retriable and stop |
| Admin job hangs for a long time | Timeout too high or retries lack deadline | Set API timeout, overall deadline, and backoff |
| `APPEND` config creates duplicate entries | Re-sent append operation after timeout | Read current list and compute missing elements |

## 17. Checklist for building idempotent Admin workflows

- [ ] Desired state defined per resource.
- [ ] Request idempotency distinguished from desired-state idempotency.
- [ ] `AdminClient` uses explicit timeouts and is closed per lifecycle.
- [ ] Futures awaited with bounded deadlines.
- [ ] Timeouts treated as unknown outcomes until verified by describe.
- [ ] `TopicExistsException` handled by describing, not blindly treated as success.
- [ ] `CreatePartitions` increases partitions only when actual count is below target.
- [ ] `SET`/`DELETE` config changes verified; `APPEND`/`SUBTRACT` never retried blindly.
- [ ] `DeleteTopics` verified before resending.
- [ ] Results checked per resource in multi-resource operations.
- [ ] Retries restricted to transient errors with backoff and jitter.
- [ ] `UNKNOWN`/`PARTIAL`/`DRIFT` states modeled in the workflow.
- [ ] Audit log records operation, desired state, actual state, and outcome.
- [ ] Authorization failures are not retried repeatedly.
- [ ] Tested response timeout after broker already applied the operation.
- [ ] Tested a batch containing both succeeded and failed resources.

The Kafka Admin API provides asynchronous operations, but the administrative application remains responsible for timeouts, retries, and state verification. When a response is lost, treat the result as unknown, read actual state via describe before deciding the next step. Designing around desired state, handling resources individually, and bounding retries allows automation to be re-run safely without unintended side effects.
