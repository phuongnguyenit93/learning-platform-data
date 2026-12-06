# Creating, Describing, Listing, and Deleting Topics

In the **KAFKA** module, learners build event streaming systems with Apache Kafka; understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson guides topic administration using the **Kafka Admin API**: creating topics, inspecting metadata and configurations, listing topics in a cluster, and deleting topics when they are no longer needed.

The Kafka Admin API lets administrative applications perform operations without invoking shell scripts. Java `AdminClient` sends requests to brokers and returns results asynchronously via `KafkaFuture`. Consequently, applications must manage timeouts, per-topic errors, ACL permissions, and client lifecycles explicitly. Deleting topics can cause data loss, so the topic name, environment, and permissions must be verified before execution.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the role of the Kafka Admin API and `AdminClient`.
- Initialize, configure, and close `AdminClient` properly.
- Create one or more topics using `NewTopic` and `createTopics()`.
- Choose partition counts, replication factors, and topic configurations when creating topics.
- List topics with `listTopics()` and filter internal topics.
- Describe topics, partitions, leaders, replicas, and ISRs with `describeTopics()`.
- Read topic configurations using `describeConfigs()`.
- Delete one or more topics with `deleteTopics()`.
- Handle asynchronous results, timeouts, and common administrative errors.
- Distinguish administrative topic operations from automatic topic creation by producers.
- Integrate topic administration into Java or Spring Kafka applications.

## 2. Kafka Admin API and AdminClient

Kafka provides the Admin API to perform cluster administration operations such as:

- Creating, listing, describing, and deleting topics.
- Adding partitions to a topic.
- Viewing and modifying broker or topic configurations.
- Describing brokers, clusters, consumer groups, and ACLs.
- Managing other administrative operations depending on the Kafka version.

In Java, the administrative API is exposed through the `Admin` interface and the `AdminClient` implementation class. `AdminClient` is the administrative client used to send requests to a Kafka cluster.

~~~mermaid
flowchart LR
    A[Java application] --> B[AdminClient]
    B --> C[Kafka broker]
    C --> D[Controller]
    D --> E[Cluster metadata]
    C --> F[Topic partitions]
    B --> G[KafkaFuture results]
    G --> A
~~~

`AdminClient` does not store topic data and does not replace the broker controller. It sends administrative requests; the controller and brokers process the requests, update metadata, and return results.

### 2.1. When to use AdminClient?

Use `AdminClient` when an application needs to:

- Create topics when onboarding a new tenant or workload.
- Check whether a topic exists and verify its partition count.
- Display topic metadata in an administration dashboard.
- Inspect leaders, replicas, and ISRs to support operations.
- Inspect topic configs such as retention or cleanup policy.
- Delete test topics or topics marked for decommissioning.
- Build provisioning tools for dev, test, or production environments.

In production infrastructure, topics are usually provisioned via pipelines or controlled administrative tools. Business applications should not arbitrarily create and delete topics per user request without clear policies.

### 2.2. AdminClient is an asynchronous client

Administrative methods typically return a result object containing `KafkaFuture` instances. For example:

~~~java
CreateTopicsResult result = admin.createTopics(topics);
result.all().get();
~~~

`createTopics()` sends the request and immediately returns a result object. `all().get()` waits for all operations in the request to complete or throws an exception.

Do not assume calling `createTopics()` means the topic creation has already finished. If you need to use the topic immediately afterward, wait for the result or handle the corresponding future.

## 3. Initializing AdminClient

`AdminClient` uses configurations similar to other Kafka clients. At a minimum, `bootstrap.servers` is required.

~~~java
import org.apache.kafka.clients.admin.AdminClient;
import java.util.Properties;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");

try (AdminClient admin = AdminClient.create(properties)) {
    // Perform administrative operations here.
}
~~~

Practical configurations typically include:

| Property | Role |
|---|---|
| `bootstrap.servers` | List of brokers for the client to bootstrap and discover the cluster. |
| `client.id` | Client identifier in logs and metrics. |
| `request.timeout.ms` | Wait time for a response to a single request. |
| `default.api.timeout.ms` | Default timeout for Admin API operations that support timeouts. |
| `security.protocol` | Security protocol, e.g. `PLAINTEXT`, `SSL`, `SASL_SSL`. |
| `sasl.mechanism` | SASL mechanism if the cluster uses SASL. |
| `ssl.truststore.location` | Truststore when configuring TLS with a truststore. |

Configuration example:

~~~java
Properties properties = new Properties();
properties.put("bootstrap.servers", "kafka-1:9092,kafka-2:9092");
properties.put("client.id", "topic-admin-service");
properties.put("request.timeout.ms", 15000);
properties.put("default.api.timeout.ms", 30000);
~~~

If the cluster uses SASL or TLS, `AdminClient` must be configured with the appropriate security settings just like other clients. Do not hardcode passwords or private keys in source code; retrieve secrets from a secret manager or deployment environment.

### 3.1. Lifecycle management

`AdminClient` holds internal threads and network connections. Always close the client when it is no longer needed.

- Use `try-with-resources` for short-lived tasks.
- For long-running services, create a shared `AdminClient` tied to the application lifecycle.
- Do not create a new `AdminClient` for every record or every HTTP request.
- On shutdown, call `close(Duration)` or `close()` to release resources.

A single `AdminClient` can serve multiple concurrent administrative operations. However, bound request counts and timeouts so you do not generate excessive administrative load.

## 4. Creating topics with NewTopic and createTopics()

To create a topic, use the `NewTopic` class. The common constructor accepts:

- Topic name.
- Partition count.
- Replication factor.

Example creating topic `orders` with 6 partitions and replication factor 3:

~~~java
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.NewTopic;

import java.util.List;
import java.util.Properties;

public class CreateOrdersTopic {

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put("bootstrap.servers", "localhost:9092");

        try (AdminClient admin = AdminClient.create(properties)) {
            NewTopic orders = new NewTopic(
                "orders",
                6,
                (short) 3
            );

            admin.createTopics(List.of(orders)).all().get();

            System.out.println("Topic orders created");
        }
    }
}
~~~

`createTopics()` accepts a collection of `NewTopic` objects, so multiple topics can be created in a single call.

~~~java
List<NewTopic> topics = List.of(
    new NewTopic("orders", 6, (short) 3),
    new NewTopic("payments", 3, (short) 3),
    new NewTopic("shipments", 6, (short) 2)
);

admin.createTopics(topics).all().get();
~~~

The number of replicas must fit the available brokers and failure-domain policies. For example, a replication factor of 3 typically requires at least three eligible brokers to host replicas.

### 4.1. Configuring topics at creation time

`NewTopic.configs()` lets you set topic-level configurations at creation time.

~~~java
import java.util.Map;

NewTopic orders = new NewTopic(
    "orders",
    6,
    (short) 3
).configs(Map.of(
    "retention.ms", "604800000",
    "cleanup.policy", "delete",
    "min.insync.replicas", "2"
));
~~~

In the example above:

- `retention.ms=604800000`: retains data for up to about 7 days under time-based retention.
- `cleanup.policy=delete`: deletes old segments according to the retention policy.
- `min.insync.replicas=2`: requires at least two replicas in ISR for writes with `acks=all`.

Configurations must be chosen according to business and cluster requirements. Brokers may apply defaults if a topic does not override them. Do not copy example values directly into production without evaluating storage capacity, replication, and SLAs.

### 4.2. Partition count and replication factor

| Parameter | Meaning | Considerations |
|---|---|---|
| Partitions | Number of partitions in the topic | Consumer parallelism, throughput, ordering, and metadata overhead. |
| Replication factor | Number of replicas assigned to each partition | Fault tolerance, broker count, and storage capacity. |
| `min.insync.replicas` | Minimum replicas in ISR for `acks=all` writes | Trade-off between durability and availability. |

Partition count is not just a performance parameter. It affects:

- How many consumers can process in parallel within a group.
- Ordering: Kafka only guarantees ordering within a single partition.
- Load and replica distribution.
- Number of log files, metadata, and operational overhead.

Replication factor is neither the consumer count nor the partition count. Each partition has one leader and follower replicas.

### 4.3. Pre-creation checks

Several items should be verified:

1. The topic name follows naming conventions and is not already in use.
2. The partition count matches throughput and consumer concurrency needs.
3. The replication factor does not exceed the number of eligible brokers.
4. Topic configs are valid and supported by the brokers.
5. The caller has the `Create` ACL on the topic or equivalent administrative permission.
6. The topic name does not collide with internal topics or topics reserved for other services.

Kafka does not automatically turn a create operation into an upsert. If the topic already exists, the request may return `TopicExistsException`. Applications should describe the existing topic and compare it with the desired configuration rather than arbitrarily deleting and recreating it.

### 4.4. Validate-only

Some Kafka versions support `CreateTopicsOptions.validateOnly(true)` to ask the broker to validate the request without actually creating the topic.

~~~java
import org.apache.kafka.clients.admin.CreateTopicsOptions;

CreateTopicsOptions options = new CreateTopicsOptions()
    .validateOnly(true)
    .timeoutMs(10000);

admin.createTopics(List.of(orders), options).all().get();
~~~

Check the broker and Java client versions in use. Validate-only is useful in configuration verification tools, but it does not replace checking permissions, capacity, and deployment policies.

## 5. Listing topics with listTopics()

Use `listTopics()` to retrieve the list of topics in a cluster.

~~~java
Set<String> topicNames = admin.listTopics().names().get();

for (String topicName : topicNames) {
    System.out.println(topicName);
}
~~~

`names()` returns the set of topic names. If you need metadata such as whether a topic is internal, use `listings()`:

~~~java
admin.listTopics().listings().get().forEach(topic -> {
    System.out.printf(
        "name=%s internal=%s%n",
        topic.name(),
        topic.isInternal()
    );
});
~~~

### 5.1. Hiding internal topics

Kafka maintains internal topics such as `__consumer_offsets` and `__transaction_state`. To list only user topics, use `ListTopicsOptions`:

~~~java
import java.util.Set;
import org.apache.kafka.clients.admin.ListTopicsOptions;

ListTopicsOptions options = new ListTopicsOptions()
    .listInternal(false);

Set<String> names = admin.listTopics(options).names().get();
~~~

When investigating the cluster, you can enable `listInternal(true)` to observe internal topics as well. Do not delete an internal topic simply because it appears in the listing.

### 5.2. Listing is not detailed description

`listTopics()` primarily returns the topic list. If you need leader, replica, ISR, or partition metadata, call `describeTopics()` for the topics you want to inspect.

Avoid describing thousands of topics on every UI request unnecessarily. Paginate or scope requests at the application layer if the management system has many topics.

## 6. Describing topics with describeTopics()

Use `describeTopics()` to fetch topic metadata.

~~~java
import java.util.Map;
import java.util.Set;
import org.apache.kafka.clients.admin.TopicDescription;

Map<String, TopicDescription> descriptions =
    admin.describeTopics(Set.of("orders"))
         .allTopicNames()
         .get();

TopicDescription description = descriptions.get("orders");

System.out.println("topic=" + description.name());
System.out.println("internal=" + description.isInternal());
System.out.println("partitions=" + description.partitions().size());
~~~

`TopicDescription` contains the topic name, internal flag, and a list of `TopicPartitionInfo` entries.

Each partition provides:

- Partition ID.
- Current leader.
- List of replicas.
- List of ISRs.
- Additional metadata depending on the API version.

### 6.1. Printing leader, replicas, and ISR

~~~java
import java.util.stream.Collectors;
import org.apache.kafka.common.Node;
import org.apache.kafka.common.TopicPartitionInfo;

for (TopicPartitionInfo partition : description.partitions()) {
    Node leader = partition.leader();

    System.out.printf(
        "partition=%d leader=%s replicas=%s isr=%s%n",
        partition.partition(),
        leader == null ? "none" : leader.id(),
        partition.replicas().stream()
            .map(Node::id)
            .collect(Collectors.toList()),
        partition.isr().stream()
            .map(Node::id)
            .collect(Collectors.toList())
    );
}
~~~

Example output:

~~~text
topic=orders
partition=0 leader=1 replicas=[1, 2, 3] isr=[1, 2, 3]
partition=1 leader=2 replicas=[2, 3, 1] isr=[2, 3]
partition=2 leader=3 replicas=[3, 1, 2] isr=[1, 3]
~~~

How to read it:

- Partition 0 has three replicas and all three are in the ISR.
- Partition 1 has replica broker 1 outside the ISR at the time of observation.
- Partition 2 has replica broker 2 outside the ISR.
- The leader is the broker currently serving as the partition leader.

If the leader is `null` or the ISR is missing replicas, check broker status, replica lag, and the controller. Metadata only reflects the state when the request was processed; the state can change immediately after results are returned.

### 6.2. Describing multiple topics

You can pass multiple topic names in a single call:

~~~java
Map<String, TopicDescription> descriptions =
    admin.describeTopics(
        Set.of("orders", "payments", "shipments")
    ).allTopicNames().get();
~~~

If you need independent results per topic, inspect the futures in the result map and handle per-topic errors instead of calling only `allTopicNames().get()` for the entire request.

## 7. Reading topic configurations with describeConfigs()

Partition metadata does not include all topic configs. Use `describeConfigs()` with `ConfigResource.Type.TOPIC`.

~~~java
import java.util.List;
import org.apache.kafka.clients.admin.Config;
import org.apache.kafka.clients.admin.ConfigEntry;
import org.apache.kafka.common.config.ConfigResource;

ConfigResource resource = new ConfigResource(
    ConfigResource.Type.TOPIC,
    "orders"
);

Config config = admin.describeConfigs(List.of(resource))
    .all()
    .get()
    .get(resource);

for (ConfigEntry entry : config.entries()) {
    System.out.printf(
        "name=%s value=%s default=%s sensitive=%s%n",
        entry.name(),
        entry.value(),
        entry.isDefault(),
        entry.isSensitive()
    );
}
~~~

Some configs may be defaults inherited from the broker. `isDefault()` distinguishes whether an active config is a default value or overridden at the topic level. For sensitive values, the API may omit the actual content.

Configs commonly worth inspecting:

| Config | Meaning |
|---|---|
| `retention.ms` | Time to retain logs before they become eligible for deletion by policy. |
| `retention.bytes` | Log size limit per partition. |
| `cleanup.policy` | `delete`, `compact`, or combined policy. |
| `min.insync.replicas` | Minimum ISR threshold for `acks=all` writes. |
| `max.message.bytes` | Record batch size limit configured on the topic. |
| `segment.bytes` | Target log segment size. |

If you need to modify configs, modern Kafka clients provide `incrementalAlterConfigs()`. Identify which configs can be updated dynamically, the broker default values, and the impact of changes before updating.

## 8. Deleting topics with deleteTopics()

Use `deleteTopics()` to request Kafka to delete a topic.

~~~java
admin.deleteTopics(List.of("orders-test")).all().get();
~~~

Complete example:

~~~java
import org.apache.kafka.clients.admin.AdminClient;

import java.util.List;
import java.util.Properties;

public class DeleteTestTopic {

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put("bootstrap.servers", "localhost:9092");

        try (AdminClient admin = AdminClient.create(properties)) {
            admin.deleteTopics(List.of("orders-test"))
                .all()
                .get();

            System.out.println("Delete request completed");
        }
    }
}
~~~

Deleting a topic is an operation that can destroy all topic data and metadata. Before executing it, you must:

1. Verify the cluster and environment.
2. Verify the exact topic name.
3. Check whether the topic is a production topic or used by other services.
4. Confirm whether data needs to be archived or backed up.
5. Check the `Delete` ACL permission.
6. Check whether the brokers allow topic deletion.

### 8.1. Brokers must allow topic deletion

The broker config `delete.topic.enable` controls topic deletion in Kafka configurations that support this property. If deletion is disabled, the request may not complete as expected.

Check the cluster configuration for your Kafka version and environment. Do not assume a topic will be deleted simply because `AdminClient` sent the request.

### 8.2. Asynchronous deletion and deleting state

`deleteTopics()` returns a result object containing futures. When `all().get()` finishes, the operation has completed according to the broker's response. However, physical data and metadata cleanup across brokers can occur asynchronously.

During the transition period, the topic may still appear in some metadata observations or logs. Do not immediately recreate the same topic name and assume all old state has completely disappeared.

### 8.3. Deleting multiple topics

~~~java
admin.deleteTopics(
    List.of("orders-test", "payments-test", "shipments-test")
).all().get();
~~~

If one topic does not exist or lacks permissions, the aggregate operation may fail. For administrative tools that must report accurately per topic, handle the individual future for each name.

Do not delete and recreate a topic to change its partition count or fix configs. Deleting a topic destroys data and changes the identity of the data stream. To change partitions, use the API to add partitions; Kafka does not support reducing the partition count of an existing topic.

## 9. Handling KafkaFuture and administrative errors

Admin APIs typically return `KafkaFuture`. You can wait with `get()` or attach callbacks.

~~~java
import org.apache.kafka.clients.admin.CreateTopicsResult;
import org.apache.kafka.clients.admin.NewTopic;
CreateTopicsResult result =
    admin.createTopics(List.of(new NewTopic("audit", 3, (short) 3)));

result.all().whenComplete((ignored, error) -> {
    if (error != null) {
        System.err.println("Create topic failed: " + error.getMessage());
    } else {
        System.out.println("Topic created");
    }
});
~~~

Do not block HTTP handler threads or event loops with long `get()` calls if the architecture requires non-blocking behavior. You can adapt futures to `CompletableFuture` or process callbacks on an appropriate executor.

### 9.1. Common errors

| Exception / error | Possible cause | Handling approach |
|---|---|---|
| `TopicExistsException` | Topic already exists. | Describe the existing topic and compare with desired config. |
| `UnknownTopicOrPartitionException` | Topic or partition does not exist at request time. | Check the name and metadata; avoid assuming a prior operation completed. |
| `InvalidReplicationFactorException` | Replication factor does not fit available brokers. | Check broker count and rack/zone placement. |
| `InvalidPartitionsException` | Partition count is invalid. | Use a positive partition count and check cluster limits. |
| `TopicAuthorizationException` | Principal lacks permission on the topic. | Grant the minimum required ACL. |
| `ClusterAuthorizationException` | Principal lacks cluster administrative permission. | Check cluster-level permissions appropriate for the API. |
| `TimeoutException` | Broker or controller did not respond within the timeout. | Check cluster health, network, controller, and timeout settings. |
| `UnsupportedVersionException` | Broker does not support the API/version requested by the client. | Align client/broker versions and API options. |
| `InvalidConfigurationException` | Topic config is invalid or unsupported. | Check config name, value, and broker policy. |

Exceptions may be wrapped in `ExecutionException` when calling `KafkaFuture.get()`. Inspect `getCause()` to classify the underlying error.

### 9.2. A timeout does not mean the operation definitely failed

If the client times out, the broker may already have processed the request while the response failed to reach the client. This is an ambiguous outcome.

For example:

- Client sends create topic.
- Controller creates the topic successfully.
- Response is lost.
- Client receives a timeout.

If the application retries, it may receive `TopicExistsException`. This is not necessarily a fatal error; describe the topic and verify the desired state.

Similarly, after a timeout on delete, check whether the topic still exists or is in deleting state before deciding the next action.

## 10. Desired state and safe administrative operations

Provisioning tools should describe the desired state and compare it against the actual state.

Desired state example:

~~~text
Topic: orders
Partitions: 6
Replication factor: 3
retention.ms: 604800000
cleanup.policy: delete
min.insync.replicas: 2
~~~

Workflow:

1. Call `listTopics()` or `describeTopics()` to check the topic.
2. If it does not exist, create it with `NewTopic`.
3. If it already exists, describe its partitions, replicas, and configs.
4. Compare against the desired state.
5. If the partition count is lower than the target, you can increase it using `createPartitions()`.
6. If the partition count is higher than the target, it cannot be reduced directly.
7. If configs differ, evaluate and update them using `incrementalAlterConfigs()` when appropriate.
8. Do not delete/recreate a topic just to force it into the desired state.

This model makes administrative operations safer to retry after timeouts and prevents accidental data deletion.

### 10.1. Example checking a topic before creating

~~~java
import java.util.Set;
import org.apache.kafka.clients.admin.ListTopicsOptions;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.admin.TopicDescription;
Set<String> names = admin.listTopics(
    new ListTopicsOptions().listInternal(false)
).names().get();

if (names.contains("orders")) {
    TopicDescription existing = admin.describeTopics(
        Set.of("orders")
    ).allTopicNames().get().get("orders");

    System.out.println(
        "orders already exists with "
        + existing.partitions().size()
        + " partitions"
    );
} else {
    NewTopic topic = new NewTopic("orders", 6, (short) 3);
    admin.createTopics(List.of(topic)).all().get();
}
~~~

This is an application-level check, not an atomic compare-and-set operation. Another process can still create the topic between listing and creating. Therefore, you must still handle `TopicExistsException` and re-verify state after errors.

## 11. Adding partitions to an existing topic

Kafka allows increasing the partition count, but does not support decreasing it directly.

Use `createPartitions()`:

~~~java
import java.util.Map;
import org.apache.kafka.clients.admin.NewPartitions;

admin.createPartitions(
    Map.of("orders", NewPartitions.increaseTo(12))
).all().get();
~~~

Increasing partitions can change the key-to-partition mapping if producers use the default partitioner and the partition count increases. This can affect key-based ordering for future records. Evaluate this before increasing partitions on topics with business ordering requirements.

Increasing partitions also does not move existing data to the new partitions. Existing records remain in their original partitions.

## 12. ACL permissions for the Admin API

`AdminClient` uses the principal configured in the security protocol. Administrative operations require appropriate permissions.

Examples following the principle of least privilege:

| Operation | Permissions to check |
|---|---|
| List topics | Appropriate `Describe` permission on cluster/topics per ACL configuration. |
| Describe topic | `Describe` on the topic. |
| Describe topic configs | `DescribeConfigs` on the topic. |
| Create topic | `Create` on the topic or corresponding cluster-level permission. |
| Delete topic | `Delete` on the topic or corresponding cluster-level permission. |
| Create partitions | Appropriate administrative permission on the topic. |

Exact resource names and ACL scopes depend on the authorizer and cluster configuration. Do not grant broad cluster-level permissions just so a service can create one specific topic if you can scope it by topic prefix or resource pattern.

Separate principals for business applications and for provisioning. Applications that only produce/read records should not by default have permission to delete topics.

## 13. Integrating AdminClient with Spring

You can manage `AdminClient` as a Spring bean to reuse it across services.

~~~java
import org.apache.kafka.clients.admin.AdminClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaAdmin;

@Configuration
public class KafkaAdminConfiguration {

    @Bean
    public AdminClient adminClient(KafkaAdmin kafkaAdmin) {
        return AdminClient.create(kafkaAdmin.getConfigurationProperties());
    }
}
~~~

Service using the bean:

~~~java
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class TopicManagementService {

    private final AdminClient adminClient;

    public TopicManagementService(AdminClient adminClient) {
        this.adminClient = adminClient;
    }

    public void createOrdersTopic() throws Exception {
        NewTopic orders = new NewTopic(
            "orders",
            6,
            (short) 3
        );

        adminClient.createTopics(List.of(orders)).all().get();
    }
}
~~~

In Spring Boot applications, `KafkaAdmin` can automatically create topics from `NewTopic` beans declared in the context. That works well when topics are part of application configuration.

~~~java
@Bean
NewTopic ordersTopic() {
    return new NewTopic("orders", 6, (short) 3);
}
~~~

If you need to create topics dynamically upon administrative requests, use `AdminClient` in a service and enforce authentication, authorization, validation, and audit logging.

Ensure `AdminClient` is closed when the Spring context shuts down. If you create the bean manually, declare a destroy method or lifecycle callback matching your application's bean management approach.

## 14. When to use CLI scripts vs. AdminClient?

| Need | Suitable tool |
|---|---|
| Quick operations in a lab or terminal | Kafka CLI such as `kafka-topics.sh` |
| Simple deployment scripts | CLI or `AdminClient` depending on the system |
| Application managing topics via API | `AdminClient` |
| Admin dashboard displaying metadata | `AdminClient` |
| Automated topic provisioning per tenant/service | `AdminClient` or Spring Kafka `KafkaAdmin` |
| Manual cluster investigation | CLI combined with `AdminClient` |
| Creating fixed topics at application startup | Spring `NewTopic` bean or provisioning pipeline |

Whether using CLI or API, enforce the same policies for permissions, naming, replication, retention, and auditing.

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Creating topic throws `TopicExistsException` | Topic was created by another process or the previous request succeeded but the response was lost. | Describe the topic and verify the desired state. |
| Creating topic fails with `InvalidReplicationFactorException` | RF is higher than available brokers or placement cannot be satisfied. | Check brokers, rack awareness, and replication factor. |
| Creating topic times out | Controller is failing over, cluster is busy, or network errors occurred. | Check controller/broker health; re-describe before retrying. |
| Topic appears but is not yet usable | Metadata propagation or brokers are finishing the operation. | Wait for metadata to stabilize and check partition leaders. |
| `listTopics` does not show internal topics | `listInternal(false)` is filtering out internal topics. | Use `listInternal(true)` when investigating. |
| `describeTopics` reports topic does not exist | Wrong name, topic was just deleted, or metadata is not updated yet. | Re-check the topic list and controller status. |
| `deleteTopics` cannot delete | `delete.topic.enable` is disabled, ACL is missing, or topic does not exist. | Check broker config, ACLs, and the root exception. |
| Deleted topic still appears in metadata temporarily | Distributed deletion has not completed yet. | Wait and re-verify; do not recreate immediately. |
| Cannot read topic configs | Missing `DescribeConfigs` or sensitive/unreturned config values. | Check ACLs and `sensitive`/`default` flags. |
| `AdminClient` keeps connections after shutdown | Client was not closed or lifecycle was mismanaged. | Use `try-with-resources` or a Spring destroy callback. |

## 16. Pre-flight checklist for production topic administration

Before creating or deleting a topic, confirm:

1. Are you connected to the right cluster and environment?
2. Has the topic name been validated against naming conventions?
3. Does the topic already exist?
4. Does the partition count suit throughput and ordering?
5. Does the replication factor fit the broker count and failure domains?
6. Does `min.insync.replicas` align with producer `acks`?
7. Do retention and cleanup policies match storage requirements?
8. Are the minimum required ACLs in place for the operation?
9. Is there an audit log recording the requester and outcome?
10. If deleting, has it been confirmed that the data can be discarded?
11. On timeout, does the application check actual state before retrying?
12. Does `AdminClient` have clear timeouts and lifecycle management?
13. Are API errors, latency, and administrative operation counts monitored?

## 17. Hands-on exercises

### Exercise 1: Creating a topic with AdminClient

1. Start a lab Kafka cluster with at least three brokers.
2. Create topic `orders-lab` with 6 partitions and RF=3.
3. Set `retention.ms` and `min.insync.replicas`.
4. Wait for the future to complete.
5. Print a creation success message.
6. Re-run the program and handle `TopicExistsException`.

### Exercise 2: Listing topics

1. Call `listTopics().names()`.
2. Print all user topics.
3. Call `listTopics()` with `listInternal(false)`.
4. Call it again with `listInternal(true)`.
5. Compare the outputs and identify the internal topics.

### Exercise 3: Describing metadata

1. Call `describeTopics()` for `orders-lab`.
2. Print the partition count.
3. Print the leader, replicas, and ISR of each partition.
4. Stop one broker in the lab environment.
5. Re-describe the topic and observe ISR/leader changes.
6. Start the broker and watch ISR recovery.

### Exercise 4: Reading topic configs

1. Use `ConfigResource.Type.TOPIC`.
2. Call `describeConfigs()`.
3. Print `retention.ms`, `cleanup.policy`, and `min.insync.replicas`.
4. Distinguish default configs from overridden configs.
5. Verify the `DescribeConfigs` permission.

### Exercise 5: Deleting a test topic

1. Create topic `orders-delete-lab`.
2. List topics to confirm it exists.
3. Describe the topic and confirm the expected partitions.
4. Delete the topic using `deleteTopics()`.
5. Wait for the future result.
6. List topics and verify the topic is gone.
7. Try deleting a non-existent name and handle the exception.

Only perform deletion operations on lab topics. Do not run this exercise on production or shared topics.

### Exercise 6: Building TopicManagementService

Create a Java or Spring service with the following methods:

- `createTopic(name, partitions, replicationFactor)`.
- `listTopics(includeInternal)`.
- `describeTopic(name)`.
- `describeTopicConfigs(name)`.
- `deleteTopic(name)`.

Add topic name validation, timeouts, per-topic error handling, and audit logging. For `deleteTopic()`, require explicit confirmation from the caller layer and block protected topic names.

## 18. Self-check questions

1. What is the Kafka Admin API used for?
2. How does `AdminClient` differ from `KafkaProducer` and `KafkaConsumer`?
3. Why do Admin API methods typically return `KafkaFuture`?
4. What basic parameters does `NewTopic` accept?
5. Can the replication factor be greater than the number of available brokers?
6. Why does partition count affect key-based ordering?
7. How does `listTopics()` differ from `describeTopics()`?
8. How do you filter out internal topics?
9. What metadata does `TopicPartitionInfo` provide?
10. How does ISR differ from replica assignment?
11. How does `describeConfigs()` use `ConfigResource`?
12. How should `TopicExistsException` be handled?
13. Does a timeout during topic creation prove the topic was not created?
14. Why is `deleteTopics()` a risky operation?
15. What role does `delete.topic.enable` play?
16. Can you reduce the partition count of an existing topic using the Admin API?
17. Why shouldn't you delete and recreate a topic just to change its config?
18. Which ACLs does `AdminClient` need to create, describe, and delete topics?
19. When using Spring Kafka, what ways are there to declare topics?
20. After a timeout, why should you describe the actual state before retrying?

## Conclusion

The Kafka Admin API provides a way to administer topics directly from Java applications. `NewTopic` and `createTopics()` create topics with the desired partition count, replication factor, and configs. `listTopics()` lists topics; `describeTopics()` returns partition, leader, replica, and ISR metadata; `describeConfigs()` reads configurations; and `deleteTopics()` requests topic deletion.

Administrative APIs return results asynchronously, so you must handle `KafkaFuture`, timeouts, and exceptions. A timeout does not always mean the operation did not happen; inspect the actual state before retrying. Creating topics requires considering partitions, replication, and retention. Deleting topics can cause data loss, so verify the environment, topic name, and ACLs before execution.

In production, manage topics by desired state, separate provisioning permissions from business applications, and maintain audit logs for modification operations. `AdminClient` is the foundation for building controlled Kafka administration tools in Java and Spring Kafka.

## Glossary

| Term | Meaning |
|---|---|
| Admin API | API for administering Kafka clusters and metadata. |
| `AdminClient` | Java client that executes Kafka administrative operations. |
| `NewTopic` | Object describing a topic to be created. |
| `createTopics()` | Sends a request to create one or more topics. |
| `listTopics()` | Lists topics in a cluster. |
| `describeTopics()` | Retrieves detailed topic and partition metadata. |
| `TopicDescription` | Result of describing a topic. |
| `TopicPartitionInfo` | Metadata for a partition including leader, replicas, and ISR. |
| `describeConfigs()` | Reads broker or topic configurations. |
| `deleteTopics()` | Sends a request to delete topics. |
| `KafkaFuture` | Future representing an asynchronous Kafka client result. |
| Replication factor | Number of replicas assigned to each partition. |
| ISR | Set of replicas currently in sync with the leader under Kafka's criteria. |
| Internal topic | Kafka internal topic used to store metadata or service state. |
| ACL | Access control rule for principals on Kafka resources. |
| Desired state | Target topic state to compare against actual state. |
