# Admin Client and the Asynchronous Model of Administrative Results

Kafka applications sometimes need to create topics, inspect partitions and replicas, check broker configurations, modify topic configurations, or manage consumer groups. These operations belong to cluster administration, which differs from sending and receiving regular records. Kafka provides the Admin API so Java applications can perform those operations through `AdminClient`.

An important point when using the Admin API is that administrative calls typically follow an asynchronous model. A method such as `createTopics()` returns a result object immediately after the client initiates the request; the actual results are represented by one or more `KafkaFuture` instances. The application must decide when to wait, how long to wait, how to handle per-resource errors, and when to close the client upon completion.

## 1. What does AdminClient do?

`AdminClient` is the Kafka administrative client. It connects to the cluster via `bootstrap.servers`, retrieves the necessary metadata, and sends administrative requests to the appropriate broker. Some commonly used API groups include:

| Operation group | Typical APIs | Purpose |
|---|---|---|
| Topic | `createTopics`, `deleteTopics`, `describeTopics`, `listTopics`, `createPartitions` | Create, delete, list, and inspect topic and partition information |
| Configuration | `describeConfigs`, `alterConfigs`, `incrementalAlterConfigs` | Read or modify broker/topic configurations |
| Cluster | `describeCluster` | Inspect cluster ID, broker nodes, and controller |
| Consumer group | `listConsumerGroups`, `describeConsumerGroups`, `deleteConsumerGroups`, `listConsumerGroupOffsets` | Inspect groups, members, and committed offsets |
| ACL | `describeAcls`, `createAcls`, `deleteAcls` | Manage access permissions when the cluster has authorization enabled |

The Admin API requires appropriate permissions on the cluster. For example, an application may be allowed to `describe` topics but not `create` or `delete` topics. You should not grant cluster-wide administrative permissions to every service simply because a service needs to inspect metadata.

`AdminClient` does not replace `KafkaProducer`, `KafkaConsumer`, or `KafkaTemplate`. It serves the control plane: managing resources and reading cluster state. Producers/consumers serve the data plane: transmitting and processing records.

## 2. Creating and reusing AdminClient

You can create the client from a `Properties` or `Map` configuration. For example:

```java
Properties props = new Properties();
props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(AdminClientConfig.CLIENT_ID_CONFIG, "order-service-admin");
props.put(AdminClientConfig.DEFAULT_API_TIMEOUT_MS_CONFIG, "30000");

AdminClient admin = AdminClient.create(props);
```

Configurations that usually require attention:

| Configuration | Meaning |
|---|---|
| `bootstrap.servers` | List of brokers for the client to establish initial connections and fetch metadata |
| `client.id` | Client identifier in broker-side logs and metrics |
| `default.api.timeout.ms` | Default deadline for an Admin API operation |
| `request.timeout.ms` | Wait time for a response to a single network request |
| `retry.backoff.ms` | Pause interval between internal retries on retriable errors |
| `security.protocol` and SASL/TLS configs | Authentication and encryption settings for the connection to the cluster |

`request.timeout.ms` and `default.api.timeout.ms` serve two different levels. An Admin operation may consist of multiple requests or require retries; the API timeout is the total time budget for the operation, whereas the request timeout bounds a single network request. If you set the API timeout too short compared to the time the broker takes to execute the operation, the application can easily hit timeouts even while the cluster is busy processing it.

In long-running applications, you should create a shared `AdminClient` and reuse it. The client maintains background threads and connection resources; creating a new one per HTTP request or per Kafka record causes overhead and makes connection management difficult. Close the client when the application shuts down or when its usage scope ends.

```java
try (AdminClient admin = AdminClient.create(props)) {
    // Perform the required administrative operations.
}
```

In a Spring service, `AdminClient` is typically declared as a bean and closed when the application context shuts down. Do not close a shared client after every API call.

## 3. Why are Admin API results asynchronous?

When you call a method such as `createTopics()`, the client prepares and sends the request to the cluster. The broker processes the request independently of the application's calling thread. Instead of forcing the calling thread to block immediately, Kafka returns a result object containing futures.

For example:

```java
CreateTopicsResult result = admin.createTopics(List.of(
        new NewTopic("orders", 6, (short) 3)
));

KafkaFuture<Void> topicCreated = result.values().get("orders");
```

There are two layers here:

- `CreateTopicsResult` is the result object for the entire topic-creation command.
- `KafkaFuture<Void>` inside `values()` represents the result of creating a specific topic.

Returning from `createTopics()` does not mean the topic is ready. The future only completes when the client receives the result of the corresponding operation or determines that the operation failed or timed out.

### Waiting for results with get()

If the program needs the result immediately at the next step, it can wait on the future:

```java
try {
    topicCreated.get(35, TimeUnit.SECONDS);
    System.out.println("Topic orders has been created");
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.err.println("Cannot create topic: " + cause);
} catch (TimeoutException e) {
    System.err.println("Timed out waiting for topic creation result");
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Thread interrupted while waiting for Admin API", e);
}
```

Calling `get()` without arguments waits indefinitely until the future completes. Using `get(timeout, unit)` bounds how long the calling thread waits. In server applications, avoid waiting indefinitely because it can tie up request-handling threads or stall workers.

### Handling callbacks when you do not want to block the calling thread

`KafkaFuture` supports callbacks via `whenComplete`. This approach fits when the application can continue doing other work while the broker processes the request:

```java
CreateTopicsResult result = admin.createTopics(topics);

result.values().forEach((topicName, future) ->
        future.whenComplete((ignored, error) -> {
            if (error == null) {
                logger.info("Created topic {}", topicName);
            } else {
                logger.error("Cannot create topic {}", topicName, error);
            }
        })
);
```

The callback is invoked when the future completes. Keep callbacks short; if you need to perform long-running work such as calling HTTP services, writing to a database, or running subsequent workflows, offload the work to an appropriate executor. Do not run heavy tasks inside callbacks on the client's completion thread.

## 4. A single command can have multiple futures

Admin APIs often accept a list of resources. For example, `createTopics()` can create multiple topics in a single call and return a map of futures keyed by topic name. Topics do not necessarily succeed or fail together.

```java
List<NewTopic> topics = List.of(
        new NewTopic("orders", 6, (short) 3),
        new NewTopic("payments", 3, (short) 3),
        new NewTopic("inventory", 6, (short) 3)
);

CreateTopicsResult result = admin.createTopics(topics);

result.values().forEach((name, future) -> {
    try {
        future.get(30, TimeUnit.SECONDS);
        logger.info("Topic {} created", name);
    } catch (Exception e) {
        logger.error("Topic {} was not created", name, e);
    }
});
```

You can use `result.all()` to wait for all results as an aggregate operation. However, if you only wait on the aggregate future, when one resource fails the application may need to fall back to the individual futures to see which topics succeeded and which failed. For workflows managing multiple resources, handling each future individually makes logging, retrying, and reporting more accurate.

Do not assume a batch API is an atomic transaction. If you create 3 topics and the second topic fails, the other topics may still have been created. The Admin API does not automatically roll back changes that already succeeded.

## 5. Example of creating a topic and verifying the result

`NewTopic` describes the topic name, partition count, replication factor, and optional configurations. For example:

```java
NewTopic orders = new NewTopic("orders", 6, (short) 3)
        .configs(Map.of(
                "cleanup.policy", "delete",
                "retention.ms", "604800000"
        ));

CreateTopicsResult createResult = admin.createTopics(List.of(orders));
createResult.values().get("orders").get(30, TimeUnit.SECONDS);

DescribeTopicsResult describeResult =
        admin.describeTopics(List.of("orders"));

TopicDescription description = describeResult
        .topicNameValues()
        .get("orders")
        .get(10, TimeUnit.SECONDS);

logger.info("Topic {} has {} partitions",
        description.name(), description.partitions().size());
```

The replication factor is the number of replicas per partition. For example, a replication factor of 3 requires the cluster to have enough eligible brokers to place three replicas; if the cluster cannot satisfy this, the operation may fail with a replication factor error. Partition count affects parallelism, key-based ordering, and administrative overhead. Do not create topics with arbitrary values just because the API allows them.

After a topic is created, metadata may take a short moment to become visible to other clients through metadata refresh. If another producer or consumer just started and has not yet received the new metadata, handle metadata errors with appropriate timeouts/retries rather than treating every brief delay as a topic creation failure.

## 6. Reading cluster and consumer group information

`AdminClient` can query cluster information:

```java
DescribeClusterResult clusterResult = admin.describeCluster();

String clusterId = clusterResult.clusterId().get(10, TimeUnit.SECONDS);
Node controller = clusterResult.controller().get(10, TimeUnit.SECONDS);
Collection<Node> brokers = clusterResult.nodes().get(10, TimeUnit.SECONDS);

logger.info("Cluster {} has {} brokers; controller={}",
        clusterId, brokers.size(), controller);
```

Cluster results are also futures. A single request can provide multiple independent futures for the cluster ID, controller, and broker list. If you only need one field, wait on that specific future instead of waiting on all unnecessary data.

You can list consumer groups and then describe a specific group:

```java
Collection<ConsumerGroupListing> groups = admin
        .listConsumerGroups()
        .all()
        .get(10, TimeUnit.SECONDS);

DescribeConsumerGroupsResult groupResult = admin.describeConsumerGroups(
        List.of("order-service")
);

ConsumerGroupDescription group = groupResult
        .describedGroups()
        .get("order-service")
        .get(10, TimeUnit.SECONDS);
```

Group information helps investigate members, state, and the coordinator. Committed offsets can be read via `listConsumerGroupOffsets()`. This is point-in-time observational data at the moment of the query; the group can rebalance immediately afterward. Do not use describe results as a synchronization lock to control running consumers.

## 7. Timeouts: distinguishing caller wait expiration from operation failure

Timeouts are one of the easiest things to mishandle when using the Admin API. At least two cases need to be distinguished:

1. **The application thread waited past its limit:** `future.get(5, TimeUnit.SECONDS)` throws `TimeoutException` because the caller only allowed waiting 5 seconds.
2. **The Admin API exceeded its deadline:** the operation did not complete within `default.api.timeout.ms` or the timeout set in the API options; the future may complete exceptionally with a timeout error.

In the first case, the caller stopping its wait does not prove the broker canceled the operation. The request may still be in progress and the future may complete later. In both cases, a timeout does not always prove that the change did not occur on the cluster: the broker may have executed the operation, while the response was lost or arrived late.

Therefore, for operations that can be repeated but are not strictly idempotent with respect to the desired outcome, read the state back before deciding to retry. For example, if `createTopics()` times out, use `describeTopics()` to verify whether the topic already exists and check the required partition count/configurations. Do not rely solely on the exception to infer the final state.

API options typically allow setting a per-call timeout, for example:

```java
CreateTopicsOptions options = new CreateTopicsOptions()
        .timeoutMs(20_000);

CreateTopicsResult result = admin.createTopics(
        List.of(new NewTopic("orders", 6, (short) 3)),
        options
);
```

Timeouts should be designed around broker execution time, internal retry time, network latency, and application SLAs. `get(timeout)` is the wait limit on the caller side; `timeoutMs()`/`default.api.timeout.ms` controls the time budget of the Admin API operation.

## 8. Handling errors per resource

Administrative errors should be categorized by cause:

| Error | Common meaning | Handling approach |
|---|---|---|
| `TopicExistsException` | Topic already exists when calling create | Describe the topic and verify partitions/config; only treat as desired state if it matches requirements |
| `UnknownTopicOrPartitionException` | Topic/partition does not exist or metadata has not stabilized | Check the name, creation/deletion state, and retry with limits where appropriate |
| `InvalidReplicationFactorException` | Replication factor cannot be satisfied by the cluster | Check available brokers and the requested configuration |
| `ClusterAuthorizationException` or `TopicAuthorizationException` | Principal lacks permission for the operation | Fix ACL/role; retrying will not resolve missing permissions |
| `TimeoutException` | Operation or caller wait timed out | Read back resource state before retrying |
| `NotControllerException` or similar retriable errors | The broker handling the request is no longer the controller or the cluster is transitioning state | Kafka clients usually retry retriable errors within the API timeout budget; monitor if persistent |

`ExecutionException` wraps the underlying exception from the future. When logging, log `getCause()` to surface the specific Kafka error type. Do not catch all exceptions and only log "admin operation failed"; including the topic, operation, client ID, and cause helps distinguish configuration errors, permission errors, resource state issues, and infrastructure failures.

For topic creation commands, `TopicExistsException` does not automatically mean the system is already in the desired state. The existing topic might have a different partition count, replication factor, or retention from what is required. A reconciliation workflow should describe and compare configurations before reporting success.

## 9. Do not block critical processing threads

`KafkaFuture.get()` is a blocking operation for the calling thread. Waiting for results may make sense during startup, migrations, or in command-line tools where the next step truly depends on the administrative outcome. However, calling `get()` on an HTTP request thread or inside a Kafka listener holds that thread for the wait duration.

In a Kafka listener, waiting too long on the Admin API can slow down listener processing, increase consumer lag, and even affect `max.poll.interval.ms` if the thread does not poll frequently enough. In a web server, many concurrent requests waiting on the Admin API can exhaust the worker pool.

A few principles:

- Use callbacks or bridge futures onto an executor when follow-up work can proceed asynchronously.
- If you must wait, set a bounded timeout and limit concurrent administrative operations.
- Do not create a new `AdminClient` per record or per request.
- Do not run heavy tasks inside callbacks; dispatch them to an application executor.
- Avoid repeatedly calling the Admin API to poll conditions that can be observed via metrics or cached metadata.
- Separate administrative permissions from business-processing services if a service does not need to modify the cluster.

## 10. Integrating with Spring Kafka

Spring Kafka provides `KafkaAdmin` to declare Kafka resources as Spring beans. When the application context starts up, `KafkaAdmin` can use an underlying `AdminClient` to inspect and create `NewTopic` beans.

```java
@Configuration
public class KafkaTopicsConfig {

    @Bean
    KafkaAdmin kafkaAdmin() {
        Map<String, Object> configs = new HashMap<>();
        configs.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                "localhost:9092");
        return new KafkaAdmin(configs);
    }

    @Bean
    NewTopic ordersTopic() {
        return TopicBuilder.name("orders")
                .partitions(6)
                .replicas(3)
                .config(TopicConfig.RETENTION_MS_CONFIG, "604800000")
                .build();
    }
}
```

This is a suitable way to declare topics alongside application configuration. Spring Kafka can automatically create topics if the broker allows it and the account has permission. If a topic already exists, the default behavior does not mean all existing configurations will be altered to match `NewTopic`; changing configurations requires the corresponding administrative mechanism.

When you need dynamic administrative flows, multi-resource handling, detailed state inspection, or multi-step coordination, you can inject `AdminClient`/`Admin` directly as a bean. `KafkaAdmin` is convenient for declaring resources at startup; `AdminClient` is suitable for active administrative logic in applications or operational tools.

## 11. Operational model and checklist

A safe administrative operation should cover all steps: define the desired resource state, send the command, observe the futures, handle each result individually, and read back state if the operation may time out or yield an uncertain outcome.

- Create and reuse `AdminClient`; close the client when the application shuts down.
- Configure `bootstrap.servers`, `client.id`, security, and appropriate timeouts.
- Understand result wrappers and per-resource futures; do not assume batch APIs are atomic transactions.
- Use `get(timeout)` when you need to wait; use callbacks/executors when you need to keep the calling thread non-blocking.
- Distinguish caller timeouts from Admin API timeouts; read back state before retrying an operation with an unknown outcome.
- Handle `ExecutionException` by inspecting the cause; log the operation, resource, and root error.
- Verify the minimum required permissions for create, describe, alter, delete, and ACLs.
- For an existing topic, describe and compare partitions/configs rather than treating `TopicExistsException` alone as success.
- Monitor latency, timeouts, per-operation errors, and administrative retry counts.
- Avoid synchronous Admin API calls on listeners or latency-sensitive request paths unless necessary.

`AdminClient` helps applications automate Kafka administration with APIs that return asynchronous results. Understanding `KafkaFuture`, per-resource scope, timeouts, and partial failures enables applications to know accurately which operations completed, which need re-checking, and when to retry. This forms the foundation for building safe Kafka provisioning, health-check, and operational tools in Java/Spring.
