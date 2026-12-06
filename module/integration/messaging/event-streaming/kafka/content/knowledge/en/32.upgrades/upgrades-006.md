# Independent Client Upgrades and Protocol Negotiation Testing

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, tune, and recover clusters. This lesson explains how to upgrade Kafka clients independently of brokers, verify compatibility, and validate protocol version negotiation between clients and each broker.

Kafka clients and Kafka brokers do not have to run the same version. Clients use the Kafka wire protocol to send requests to brokers; during connection setup, both sides exchange API version information, and the client selects request versions within the range supported by the broker. This mechanism lets multiple client generations operate against one cluster during migrations, though it does not guarantee every new feature works against older brokers. Upgrading clients requires checking protocol compatibility, producer/consumer behavior, serializers, security, framework dependencies, and defaults that may change across library releases.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why clients can be upgraded independently of brokers.
- Distinguish between Kafka client version, broker version, API version, and cluster feature level.
- Describe the role of `ApiVersions` requests/responses in the Kafka wire protocol.
- Explain how a client selects a common API version for each request type.
- Read broker-advertised API version ranges using `kafka-broker-api-versions.sh`.
- Distinguish a broker's API capability inventory from the actual API version selected on a connection.
- Build a compatibility matrix across old/new clients and old/new brokers.
- Distinguish protocol compatibility from record format, compression, schema, and application semantics.
- Upgrade the Kafka Java client alongside Spring Kafka/Spring Boot dependencies in a controlled manner.
- Test producer, consumer, `AdminClient`, Kafka Streams, and Connect integrations.
- Test TLS/SASL, idempotence, transactions, rebalances, and offset behavior.
- Deploy a canary, monitor metrics, and roll back clients.
- Determine when a new feature requires a broker upgrade or cluster feature activation.
- Write a repeatable checklist for independent client upgrades.

## 2. Clients and Brokers Can Upgrade Independently

A Kafka client is a library or application communicating with brokers via the Kafka protocol. Examples:

- Java producers/consumers using the `org.apache.kafka:kafka-clients` dependency.
- Spring Kafka using the Kafka client via framework dependencies.
- Kafka Streams using the Kafka client alongside the Streams library.
- Kafka Connect workers and connector plugins using the Kafka client inside the Connect runtime.
- Clients written in .NET, Go, Python, Node.js, or other languages using their own Kafka protocol implementations.

Brokers are servers storing partitions, handling produce/fetch requests, and managing consumer groups, metadata, and replication. Both sides have independent release cycles.

An organization can upgrade the Java client in one service first, observe a small cohort, and then upgrade remaining services. The broker cluster stays on its existing version during this period as long as the new client remains compatible with the current brokers.

### 2.1. Benefits of Independent Client Upgrades

- Smaller blast radius compared to upgrading the entire broker cluster.
- Enables early security library updates or client bug fixes.
- Validates producer/consumer changes on a canary workload.
- Isolates application issues from rolling broker upgrade issues.
- Makes dependency rollback straightforward if the new client introduces regressions.
- Provides a compatibility window so multiple services can upgrade on their own schedules.

Independent client upgrades still carry risk. A new version can change defaults, timeouts, retries, partitioners, group protocols, or serialization behavior. A client that connects successfully does not prove all business flows behave identically.

### 2.2. No Need to Synchronize Every Client on the Same Day

In a single cluster, different services can run different Kafka client versions as long as all fall within the supported compatibility range. Maintain a tested version matrix rather than forcing every service to upgrade simultaneously.

Illustrative example:

| Workload | Current Client | Target Client | Rollout Strategy |
|---|---|---|---|
| `orders-api` | Old Java client | New Java client | Canary one instance |
| `payments-worker` | Old Java client | New Java client | After producer tests pass |
| `audit-consumer` | Python client | Unchanged | Unrelated to Java changes |
| `streams-app` | Old Kafka Streams | New compatible Streams | Test state restore and internal topics |
| `connect-worker` | Current Connect runtime | Unchanged in this wave | Upgrade separately per Connect policy |

Do not treat a Java client upgrade as a reason to upgrade Connect workers, brokers, or every other application.

## 3. Distinguishing Version Layers

Several concepts share similar names but represent different things.

| Concept | Scope | Meaning |
|---|---|---|
| Kafka client version | Library/application | Version of the Kafka client package |
| Kafka broker version | Server | Binary version running on the broker |
| API version | Single Kafka request type | Version of the request/response schema for that API |
| Protocol version | Wire protocol | Set of APIs, requests/responses, and encodings supported by client/broker |
| Record batch format | Record data | How record batches are encoded in logs/requests |
| Compression codec | Payload/batch | Compression algorithm such as gzip, snappy, lz4, or zstd depending on support |
| Schema version | Event payload | Avro, Protobuf, JSON Schema, or custom contract version |
| `inter.broker.protocol.version` | Broker-to-broker in releases with this config | Protocol compatibility milestone between brokers |
| `metadata.version` | Kafka cluster feature level in KRaft | Metadata/feature level activated by the cluster |

### 3.1. Client Version Is Not API Version

Suppose an application uses Kafka client version X. That library can support multiple versions of the Produce API, Fetch API, Metadata API, and consumer group APIs.

When connecting to a broker, the client does not simply send a library version string and demand the broker match it exactly. Instead, it determines which API version can be used for each request type based on capabilities advertised by the broker.

### 3.2. API Version Is Not Record Schema Version

Kafka protocol API versions describe requests/responses between client and broker. Schema versions describe the event payload written by producers and decoded by consumers.

Upgrading a client may leave payload schemas unchanged. Conversely, an application may evolve schemas without upgrading the Kafka client. Both changes require separate testing.

### 3.3. API Version Is Not Cluster Feature Level

A broker may support an API request version while the associated business capability still depends on configuration or a cluster-activated feature.

In KRaft, `metadata.version` is a cluster feature level managed via the metadata quorum. Kafka clients never automatically upgrade `metadata.version` upon connecting. Never alter cluster feature levels just for a client library upgrade.

`inter.broker.protocol.version` governs broker-to-broker communication in versions that use this property; it is not a switch controlling client API versions. Follow the documentation of your running Kafka release when upgrading brokers.

## 4. `ApiVersions` Negotiation Mechanism

The Kafka wire protocol defines the `ApiVersions` API. Clients use this request to ask a broker which API keys and version ranges the broker supports.

A response typically describes for each API:

- API key or API name.
- Minimum version supported by the broker.
- Maximum version supported by the broker.
- Additional fields depending on the `ApiVersions` response version.

Illustrative example:

~~~text
Broker API capabilities:
  Produce: min=3, max=11
  Fetch: min=4, max=16
  Metadata: min=0, max=12
  FindCoordinator: min=0, max=6
  ApiVersions: min=0, max=3
~~~

The numbers above only illustrate how to read version ranges; they are not output or guarantees for a specific Kafka release.

### 4.1. Client Selects a Common Version

Suppose a client supports an API from 4 to 12, and a broker supports 3 to 10. The overlapping range is 4 to 10. The client typically chooses the highest version within that common range supported by its implementation.

\[
V_{common} = [\max(V_{client,min}, V_{broker,min}),\ \min(V_{client,max}, V_{broker,max})]
\]

If:

\[
\max(V_{client,min}, V_{broker,min}) >
\min(V_{client,max}, V_{broker,max})
\]

then there is no common version for that API. The corresponding request may fail due to incompatibility.

Version selection happens per API key. A client can use different versions for Produce, Fetch, Metadata, and other requests over the same broker connection.

### 4.2. Negotiation Per Broker Connection

A client typically connects to multiple brokers based on metadata and leader placement. Broker API capabilities may differ during a rolling broker upgrade or when nodes are heterogeneous.

Clients must negotiate with each broker they connect to, rather than assuming a response from the bootstrap broker universally represents all brokers. When debugging, inspect the specific broker receiving the failing request.

### 4.3. Connection Initialization Order

Opening a connection also involves TCP, TLS, SASL, and authentication. Exact ordering depends on security protocol, client, and version. `ApiVersions` is the Kafka API negotiation mechanism; TLS handshakes and SASL authentication are separate layers.

Do not conclude a SASL error means an incompatible API version, or vice versa. Classify errors by transport, authentication, authorization, and protocol layers.

### 4.4. Flexible Versions and Tagged Fields

Newer Kafka API versions use flexible version encoding and tagged fields to add fields without breaking compatible parsers. This is a wire-protocol detail handled by the client library.

Never craft raw requests or modify byte payloads to "force" an API version. Use a compatible Kafka client library and verify with real integration tests.

## 5. Compatibility Between New Clients and Old Brokers

Kafka is designed to let multiple client/broker versions coexist within published compatibility ranges. However, being able to connect and being able to use new features are two different questions.

### 5.1. Old Client Connecting to New Broker

Typically, an old client uses the API versions it supports. New brokers continue serving older versions within the compatibility range.

Remaining risks:
- Future broker releases may drop support for very old API versions.
- Broker-side defaults or semantics may change.
- Old clients may lack support for handling new behaviors.
- Some features require newer clients even when brokers already support them.

### 5.2. New Client Connecting to Old Broker

A new client can fall back to common API versions, but features available only on newer brokers will not work.

Examples:
- The new client exposes an API for an administrative operation not yet supported by the old broker.
- The client attempts to use a new group protocol not yet provided by the broker.
- The client configures a compression codec or record feature the old broker does not understand.
- The application calls a new API and receives an unsupported/invalid request error.

Do not test bootstrap connectivity alone. Call the actual APIs your application uses.

### 5.3. Minimum Compatibility Matrix

| Client | Broker | Expectation | Testing |
|---|---|---|---|
| Old | Old | Current baseline | Regression |
| Old | New | Client keeps old APIs | Ensure legacy services keep running during broker rollout |
| New | Old | Uses common API versions | Verify no new features outside broker support are called |
| New | New | Can use new APIs/features | Test separately before enabling features |

For an independent client upgrade, the most critical pair is the target client connecting to current brokers. The old-client/new-broker pair remains useful to ensure later broker upgrades will not break un-upgraded services.

## 6. What `ApiVersions` Does Not Guarantee

`ApiVersions` negotiation does not prove everything in the application is compatible.

| Scope | Resolved by `ApiVersions`? | Additional Verification Needed |
|---|---|---|
| Request/response schema | Yes | Common API versions and request behavior |
| Producer payload schema | No | Schema Registry and contract tests |
| Compression codec | Partially | Broker/client codec support and record batches |
| TLS certificate | No | Trust chain, hostname, protocol, and ciphers |
| SASL mechanism | No | Broker/client mechanisms and callbacks |
| ACLs | No | Principal mapping and authorization |
| Transaction semantics | Partially | Transaction coordinator, fencing, and `read_committed` |
| Consumer group behavior | Partially | Group protocol, assignors, rebalances, and commits |
| Kafka Streams state | No | Internal topics, changelogs, and state restoration |
| Connect plugins | No | Worker/plugin compatibility and connector behavior |
| Business idempotency | No | `eventId`, database constraints, and side effects |

A client can negotiate `ApiVersions` successfully and still hit `TopicAuthorizationException`, schema deserialization errors, unsupported compression, transaction timeouts, or business duplicates.

## 7. Record Format, Compression, and Feature Boundaries

Upgrading a client can change how producers encode record batches or choose compression codecs. This is a separate data layer from API request versions.

### 7.1. Record Batch

Producers send records in batches. Brokers validate and store batches in a Kafka-supported format. When upgrading clients, check:
- Does the producer generate a record batch format understood by current brokers?
- Do brokers need an upgrade before using a new encoding feature?
- Can old consumers decode the new records?
- Is interoperability required with connectors or tools outside the Kafka client?

Do not assume a common API version implies all record formats are compatible.

### 7.2. Compression

Check which codec the new client is configured to use. Brokers, consumers, and connectors must support that codec. If a new codec is supported by only part of the client fleet, records may be written successfully while old consumers fail to read them.

During canary testing, produce records with the target codec and verify all critical consumers. Do not enable a new codec across all topics before verifying compatibility.

### 7.3. Features Requiring Broker Support

Some features may require:
- New API versions.
- New broker configurations.
- Activated cluster feature levels.
- Metadata or protocol capabilities on all involved brokers.
- Consumer group coordinator support.
- Transaction coordinator support.
- New ACL/resource types.

Catalog features by API and broker release. Never use "new client connected" as the sole criterion for enabling a feature.

## 8. Preparing to Upgrade the Kafka Java Client

For Java applications, the Kafka client is usually a direct dependency or a transitive dependency pulled in by Spring Kafka, Kafka Streams, or the Connect runtime.

### 8.1. Inspecting the Dependency Graph

Gradle:

~~~bash
./gradlew dependencyInsight --dependency kafka-clients --configuration runtimeClasspath
~~~

Maven:

~~~bash
mvn dependency:tree -Dincludes=org.apache.kafka:kafka-clients
~~~

Record:
- The actual resolved `kafka-clients` version.
- Which library brings in the dependency.
- Whether dependency constraints or version overrides exist.
- Whether runtime artifacts contain duplicate or mismatched versions.
- Whether other connector/client libraries bring their own Kafka APIs.

Do not read only the version declared in the build file. The actual version resolved by dependency management is what runs in production.

### 8.2. Spring Boot and Spring Kafka

Spring Boot dependency management can govern Spring Kafka and related dependencies. Before overriding `kafka-clients`, check compatibility across:
- Spring Boot release.
- Spring Kafka release.
- Kafka client release.
- Kafka Streams release if used.
- Java runtime version.

Example Gradle using Spring Boot dependency management:

~~~groovy
dependencies {
    implementation("org.springframework.kafka:spring-kafka")
}
~~~

If the project manages versions manually, pin dependencies according to a verified compatibility matrix. Do not drop an arbitrary `kafka-clients` version into the build file just because it is newer.

### 8.3. Kafka Streams

The Kafka Streams library is tightly coupled to the Kafka client version. When upgrading Streams, check:
- Transitive Kafka client version.
- State store compatibility.
- Internal topic configurations.
- Changelog and repartition topics.
- Application reset/recovery behavior.
- Rolling upgrade policy for the Streams version in use.

Do not upgrade `kafka-clients` independently of Kafka Streams if the version pair falls outside that release's compatibility guidance.

### 8.4. Kafka Connect

The Kafka Connect worker runtime and plugins have separate dependencies and lifecycles. Connector plugins may package or require specific client/library versions.

Upgrading a producer application's client does not require upgrading Connect workers. If upgrading the Connect runtime, verify worker protocol compatibility, plugin isolation, converters, SMTs, connector versions, and internal topic behavior per release docs.

### 8.5. Pinning and Recording Versions

In the build pipeline, record:
- Declared version.
- Resolved version.
- Java runtime.
- Spring Boot/Spring Kafka.
- Kafka Streams/Connect if applicable.
- Serializers and Schema Registry client.
- Behavior-related client configurations.

Use dependency locking or constraints if the project requires exact artifact reproducibility between CI and production.

## 9. Inventorying Broker API Capabilities

Before upgrading clients, record the broker version and API ranges advertised by each broker.

### 9.1. Using `kafka-broker-api-versions.sh`

Example:

~~~bash
kafka-broker-api-versions.sh --bootstrap-server broker-1.internal:9092
~~~

If the cluster requires security configs:

~~~bash
kafka-broker-api-versions.sh --bootstrap-server broker-1.internal:9092 --command-config client.properties
~~~

The command queries brokers discovered by the client and displays the API version ranges each broker supports. Output format may vary by Kafka release.

### 9.2. How to Read the Output

Inspect:
- Broker endpoint/ID.
- API key or API name.
- Minimum API version.
- Maximum API version.
- Connection errors or unresponsive brokers.

Use the output to spot any brokers with differing capabilities. If brokers are mid-rolling-upgrade, save output at multiple timestamps to observe API ranges shifting.

### 9.3. Limitations of the Inventory Command

`kafka-broker-api-versions.sh` shows which version ranges brokers advertise. It does not prove which version a specific application client selected for each request during a session.

To verify actual negotiated versions:
- Use protocol/request tracing or logging appropriate for the client and broker release.
- Capture request API keys/versions on the connection in a test environment.
- Verify unsupported version errors and fallback behavior.
- If TLS encrypts traffic, standard packet captures cannot read Kafka payloads; use endpoint-level logging/instrumentation instead of assuming network traces can be decrypted.

Protocol debug logging can generate high log volume or expose metadata. Enable it only briefly in lab/canary, protect logs, and disable it after testing.

## 10. Designing a Compatibility Test Matrix

Before rollout, identify the version pairs to test.

### 10.1. Broker/Client Matrix

| Case | Client | Broker | Purpose |
|---|---|---|---|
| A | Current production version | Current broker | Baseline |
| B | Target version | Current broker | Goal of the independent upgrade |
| C | Current version | Planned broker version | Preparing for future broker upgrade |
| D | Target version | Planned broker version | Future compatibility |
| E | Minimum still-supported version | Current broker | Compatibility floor if fleet still has old clients |

Not every environment must run all cases. However, clearly identify which client versions remain in the fleet and what broker version range must be supported.

### 10.2. Matrix by Security

Test every listener/security path used by real services:
- `PLAINTEXT` only in lab if allowed.
- TLS with production-like certificates/trust chains.
- SASL/SCRAM.
- SASL/OAUTHBEARER if deployed.
- mTLS/principal mapping if deployed.

A new client may alter TLS provider, JDK, or SASL callback requirements. Never test only against a local plaintext cluster and assume production security is compatible.

### 10.3. Matrix by Workload

- Producer: sync/async send, retries, idempotence, transactions, compression.
- Consumer: subscribe, assign, rebalance, commit, pause/resume, seek.
- `AdminClient`: create/describe topic, ACL/config APIs if used by apps.
- Streams: state restoration, repartition, changelog, and processing guarantees.
- Connect: source/sink tasks, converters, SMTs, DLQ, and plugins.
- Observability: client metrics, logs, tracing, and alerts.

## 11. Testing Producers After Client Upgrade

Producer tests must verify both protocol and semantics.

### 11.1. Sending and Receiving Acknowledgements

Send records to a test topic, await acknowledgement, and inspect:
- Topic.
- Partition.
- Offset.
- Timestamp.
- Key and headers.
- Serialization/deserialization.
- Error callbacks and retries.

Java example:

~~~java
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

// producer is a KafkaProducer instantiated with the test configuration.
ProducerRecord<String, String> record =
    new ProducerRecord<>("client-upgrade-test", "order-42", "{\"id\":\"order-42\"}");

RecordMetadata metadata = producer.send(record).get();

System.out.printf(
    "topic=%s partition=%d offset=%d%n",
    metadata.topic(),
    metadata.partition(),
    metadata.offset()
);
~~~

This is a synchronous test example for easy observation. In production, prefer async sends and callbacks to avoid blocking request threads.

### 11.2. Idempotence and Retries

Check:
- `enable.idempotence`.
- `acks`.
- `retries`.
- `max.in.flight.requests.per.connection`.
- Request timeout and delivery timeout.
- Duplicate behavior during brief broker/network interruptions.

Some defaults may change between client releases. Explicitly set critical configs instead of relying implicitly on new defaults.

### 11.3. Transactional Producer

If the application uses transactions:
1. Initialize the producer with `transactional.id`.
2. Call `initTransactions`.
3. Begin transaction.
4. Send records.
5. Commit or abort.
6. Read with a consumer using `isolation.level=read_committed`.
7. Confirm aborted records are not exposed to `read_committed` consumers.
8. Verify producer fencing and transaction timeouts.

Test coordinator failover or network timeouts in a test environment. Do not check send success alone.

### 11.4. Partitioning Behavior

A client release may alter partitioners or batching defaults. Check:
- Does the same key still route to the expected partition?
- Are custom partitioners still compatible?
- Do null keys distribute differently?
- Is per-key ordering preserved?
- Have batch size and compression ratio changed?

Do not increase partition counts in the same change to "optimize" the new client; that makes it hard to isolate why ordering changed.

## 12. Testing Consumers After Client Upgrade

Consumer tests must verify group membership and offset semantics.

### 12.1. Subscribe and Assignment

Verify:
- Group ID.
- Topic subscription.
- Partition assignment.
- Rebalance callbacks.
- Assignment strategy.
- Cooperative/eager behavior if configured.
- Consumer group protocol in use.

Do not enable a new group protocol or assignor simultaneously with a client upgrade without separate compatibility testing.

### 12.2. Offset Commit

Check:
- Auto commit or manual commit.
- Sync/async commits.
- Retries on commit failure.
- Duplicates when processing succeeds but commit fails.
- Offset reset policy when the group has no committed offset.
- Rebalances mid-record-processing.

An upgraded consumer may connect cleanly yet alter timing/rebalances enough to change duplicate rates or lag. Measure business processing and committed offsets separately.

### 12.3. Ordering

Kafka preserves ordering within a single partition. After upgrading clients, verify:
- Key serialization is unchanged.
- Partitioner did not change unexpectedly.
- Consumers do not process the same partition concurrently in a way that breaks ordering.
- Retry/DLT flows do not produce wrong business ordering.
- Rebalances do not cause duplicate side effects.

### 12.4. Consumer Group Protocol

Some releases add or enhance consumer group protocols/assignors. Using a new protocol depends on both client and broker coordinator support.

During an independent client upgrade:
- Keep the current group protocol if the goal is solely a library upgrade.
- Enable the new protocol only after broker support and migration policy are verified.
- Test mixed-version consumer members if rolling out incrementally.
- Monitor rebalance rate, assignment churn, and group coordinator errors.

## 13. Testing `AdminClient` and Administrative APIs

`AdminClient` may call APIs that older brokers do not yet support. Test the exact operations the application invokes.

Example:

~~~java
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.DescribeClusterResult;

// properties contains bootstrap.servers and appropriate security settings.
try (AdminClient admin = AdminClient.create(properties)) {
    DescribeClusterResult cluster = admin.describeCluster();

    System.out.println("clusterId=" + cluster.clusterId().get());
    System.out.println("nodes=" + cluster.nodes().get());
}
~~~

Operations to test if used by the application:
- `DescribeCluster`.
- `DescribeTopics`.
- `CreateTopics`.
- `DescribeConfigs`.
- `IncrementalAlterConfigs`.
- ACL describe/create/delete.
- Consumer group describe/delete.
- Partition reassignment or preferred leader election APIs.

Do not conclude `AdminClient` is compatible simply because `describeCluster` succeeds. Newer admin APIs may require higher minimum broker versions.

## 14. Testing Spring Kafka

Spring Kafka adds abstractions such as `KafkaTemplate`, listener containers, error handlers, transaction managers, and retry mechanisms. Upgrading the Kafka client can affect them via transitive dependencies or underlying behavior changes.

Check:
- `KafkaTemplate` send future/callback APIs.
- `ProducerFactory` and `ConsumerFactory`.
- Listener container startup/shutdown.
- `AckMode` and manual acknowledgement.
- `CommonErrorHandler` and retry behavior.
- `DeadLetterPublishingRecoverer`.
- Transaction manager and transaction synchronization.
- Batch listeners.
- `RecordInterceptor`.
- Micrometer metrics and observation/tracing.
- Serializers/deserializers and type mapping.

Slice/integration tests should run against a real target-compatible broker. Mock producers/consumers test application logic only, not wire protocol negotiation.

## 15. Testing Actual Protocol Negotiation

Protocol negotiation should be tested using the exact client artifact and broker version used in production.

### 15.1. Inventory Broker API Ranges

Run `kafka-broker-api-versions.sh` against each bootstrap endpoint or one endpoint capable of discovering the entire cluster. Save outputs before and after broker changes if doing a rolling upgrade.

### 15.2. Run the Target Client

Use an integration test application built with the exact target `kafka-clients` version. Connect to current brokers over production-like listeners/security.

Verify:
- Client connects to all required brokers.
- `ApiVersions` handshake does not fail.
- Metadata refresh works.
- Produce/fetch requests succeed.
- Coordinator discovery and group requests succeed.
- Admin APIs used by the application work.
- No `UnsupportedVersionException` or protocol parse errors occur.

### 15.3. Verify Selected API Versions

If you need to know the exact API version used by each request:
- Enable appropriate protocol/request tracing in a test environment.
- Capture API keys and request versions at the client/broker endpoint.
- Cross-check selected versions against the common range.
- Save evidence for key APIs such as Produce, Fetch, Metadata, FindCoordinator, and OffsetCommit.

`kafka-broker-api-versions.sh` only inventories ranges advertised by brokers; it is not a log of versions selected by clients. Do not report that specific negotiation was verified if you only ran the inventory command.

### 15.4. Testing During a Broker Rolling Upgrade

If the cluster has mixed old and new brokers:
- Retrieve API ranges from each broker.
- Connect the client to a broker hosting a test topic leader.
- Test metadata refresh when leadership changes.
- Test coordinator movement.
- Test client reconnect after a broker restart.
- Test request retries and timeouts.
- Ensure the client does not rely on an API present only on new brokers during the mixed-version window.

## 16. Common Errors During Client Upgrades

| Error | Possible Cause | Resolution |
|---|---|---|
| `UnsupportedVersionException` | No common API version or calling an API unsupported by broker | Check client/broker API ranges and feature requirements |
| `UnsupportedVersion` on Admin API | Client calls a newer admin API | Use an older compatible API or upgrade brokers per plan |
| `AuthenticationException` | Different SASL/TLS config or callback | Inspect security layer, JDK, and client config |
| `TopicAuthorizationException` | Principal mapping/ACLs | Verify identity and resource permissions |
| `SerializationException` | Serializer/schema dependency changed | Check schema ID, registry, and serializer version |
| `RecordTooLargeException` | Record/batch size or broker limit | Check `max.request.size`, message limits, and batching |
| Codec/compression error | Consumer or intermediary does not support codec | Use a shared codec or upgrade required components |
| Transaction timeout | Timeout/retry/coordinator behavior changed | Check transaction config and coordinator health |
| Increased consumer rebalances | Group protocol, assignor, or timing | Keep old protocol and compare metrics |
| Increased consumer lag | Processing, fetch, or commit behavior changed | Measure poll/process/commit and downstream |
| Reduced producer throughput | Batch/linger/compression default changed | Compare batch sizes, request rates, and compression |
| TLS handshake failure | JDK/provider/cipher/certificate mismatch | Check trust chain, SANs, protocols, and ciphers |
| Connect plugin `NoSuchMethodError` | Plugin uses different Kafka dependency | Check classloader and plugin compatibility |
| Client compiles but fails at runtime | Dependency resolution differs between compile and runtime | Inspect dependency tree and runtime artifacts |

## 17. Post-Upgrade Monitoring

Establish a baseline before rollout and compare under equivalent workloads.

| Group | Metrics |
|---|---|
| Connection | Connection count, creation rate, close rate |
| Protocol | Unsupported versions, request errors, reconnects |
| Producer | Send rate, error rate, retries, batch size, compression |
| Consumer | Lag, poll rate, processing duration, commit latency |
| Group | Rebalance rate, assignment changes, coordinator errors |
| Request | Request latency p50/p95/p99, request size |
| Security | Authentication success/failure, TLS handshake errors |
| Runtime | CPU, heap, GC, threads, file descriptors |
| Business | Event throughput, duplicates, missing events, processing SLO |

Exact metric names vary by client release, exporter, and framework. Identify existing JMX/Micrometer metrics rather than assuming every client version exposes identical sensors.

### 17.1. Baseline Comparison

Compare at minimum:
- Same topics and partitions.
- Same payload distribution.
- Same compression.
- Same producer rate.
- Same consumer concurrency.
- Same security listener.
- Same downstream dependencies.
- Same time window with comparable traffic.

Changing client version, partition count, broker configs, and schemas at the same time makes it hard to identify which change caused a regression.

### 17.2. Canary

Start with a small slice of traffic:
1. Upgrade one producer or consumer instance.
2. Keep other instances on the old version.
3. Monitor API errors, request latency, retries, and business outcomes.
4. Check for duplicate/missing events.
5. Expand percentage if SLOs hold.
6. Halt rollout if any regression appears.

For consumer groups, mixed-version members must be tested because group protocols and assignor behavior may differ. If compatibility cannot be proven, deploy as a separate group or pause/stop the group per a cutover plan.

## 18. Client Rollback

Rollback typically means redeploying the previous client artifact/version, but you must account for changes that occurred while the new client was active.

### 18.1. Rollback Conditions

- `UnsupportedVersion` or protocol errors increase.
- Authentication/TLS is unstable.
- Producer errors/retries exceed thresholds.
- Consumer rebalances or lag increase abnormally.
- Duplicate/missing events exceed acceptable bounds.
- Transaction or offset behavior is wrong.
- Business SLOs are violated.

### 18.2. Rollback Steps

1. Stop further rollout.
2. Record client version, config, and timestamp when errors started.
3. Keep broker and cluster feature state unchanged.
4. Redeploy the previous client artifact.
5. Verify runtime dependencies match the old version.
6. Check producer/consumer connections and group assignments.
7. Verify offsets, duplicates, and downstream state.
8. Compare metrics with baseline.
9. Document the incident and root cause.
10. Retry only after the compatibility issue is resolved.

Do not assume every written schema or record rolls back automatically. The new client may have emitted a new event schema or used a new compression codec. Ensure the old client can read data written during the canary window before rolling back.

### 18.3. Keep Changes Isolated

During a client-only upgrade:
- Do not change broker version.
- Do not change `metadata.version`.
- Do not change `inter.broker.protocol.version`.
- Do not change partition counts.
- Do not change retention or RF.
- Do not enable a new consumer group protocol simultaneously.
- Do not change schema contracts unless part of the change goal.

Isolating changes keeps rollback clean and reduces variables during investigation.

## 19. Sample Independent Client Upgrade Workflow

### Phase A — Inventory

- List services and client implementations.
- Identify actual runtime versions.
- Identify broker versions and API ranges.
- List security protocols and listeners.
- List producer, consumer, `AdminClient`, Streams, and Connect usage.
- Record enabled features.

### Phase B — Compatibility

- Read client/framework compatibility guidance.
- Check Java runtime and dependency graphs.
- Build a client/broker compatibility matrix.
- Check API version ranges.
- Check record formats, compression, and schemas.
- Identify new features requiring broker support.

### Phase C — Test

- Run protocol handshakes against current brokers.
- Test producer send/retry/idempotence/transactions.
- Test consumer group/commit/rebalance.
- Test `AdminClient` APIs in use.
- Test TLS/SASL and ACLs.
- Test schemas and downstream side effects.
- Measure baseline latency/throughput.

### Phase D — Canary Rollout

- Build artifacts with pinned dependencies.
- Deploy one instance or small workload.
- Monitor connection and protocol errors.
- Compare producer/consumer metrics.
- Verify business events.
- Expand rollout in waves.

### Phase E — Completion

- Confirm all instances run the target version.
- Confirm no unintended legacy clients remain.
- Save dependency trees and test evidence.
- Update inventory/compatibility matrix.
- Record rollback artifacts and owners.
- Close the change once SLOs remain stable across the defined observation period.

## 20. Production Checklist

Before upgrading:

1. Identify the exact actual Kafka client version at runtime.
2. Identify broker versions and API ranges of each broker.
3. Read compatibility guidance for the Kafka client and framework.
4. Check Spring Boot/Spring Kafka/Kafka Streams dependency alignment.
5. Check Java runtime and TLS providers.
6. Distinguish API version, record format, schema, and cluster feature level.
7. List APIs and features used by applications.
8. Identify minimum broker features for any new functionality.
9. Capture baseline producer/consumer/connection metrics.
10. Stage the previous artifact for rollback.

During testing:

11. Use a broker version matching production.
12. Use listeners/security matching production.
13. Verify `ApiVersions` handshake.
14. Check API ranges from all brokers.
15. Distinguish broker API ranges from negotiated request versions.
16. Test producer send, retries, idempotence, and transactions.
17. Test consumer groups, rebalances, and commits.
18. Test actual `AdminClient` APIs.
19. Test serializers, compression, and schemas.
20. Test Connect/Streams if used by the application.
21. Test mixed-version members if rolling out incrementally.
22. Check for `UnsupportedVersion` and authentication errors.

After rollout:

23. Monitor request latency, retries, and error rates.
24. Monitor consumer lag and rebalances.
25. Check for duplicate/missing events.
26. Compare throughput and batch/compression behavior.
27. Verify business SLOs.
28. Save dependency trees, version matrix, and test evidence.
29. Retain rollback artifacts and runbooks.
30. Close the change only after canary and rollout stabilize.

## 21. Hands-On Exercises

### Exercise 1: Inventory Broker API Versions

1. Connect the lab to a running Kafka broker.
2. Run `kafka-broker-api-versions.sh`.
3. Save output per broker.
4. Locate Produce, Fetch, Metadata, and FindCoordinator.
5. Record min/max versions.
6. Explain why the output does not tell you which version a specific client chose.

### Exercise 2: Test New Client Against Old Broker

1. Run a lab broker at an older supported version.
2. Build a client app using the target `kafka-clients` version.
3. Connect over production-like listeners/security.
4. Produce and consume records.
5. Test `AdminClient` APIs.
6. Check for `UnsupportedVersion` errors if calling unsupported features.
7. Document capabilities and limitations.

### Exercise 3: Compare Producer Behavior

1. Run a workload with the old client.
2. Record throughput, latency, batch size, and compression.
3. Upgrade the client version.
4. Keep broker, topic, and payload unchanged.
5. Re-run the exact same workload.
6. Compare retries, idempotence, and partitioning.
7. Explain changes caused by defaults or implementation differences.

### Exercise 4: Test Consumer Groups

1. Run a consumer group with the old client.
2. Record assignments and rebalance rates.
3. Upgrade one member in the lab.
4. Observe mixed-version group behavior.
5. Restart a member.
6. Check commits, duplicates, and lag.
7. Test a new group protocol/assignor separately if supported by brokers.

### Exercise 5: Canary and Rollback

1. Deploy the new client to one instance.
2. Monitor request errors and business outcomes.
3. Trigger an error scenario in the test environment.
4. Halt rollout.
5. Roll back to the old artifact.
6. Confirm the old client can read records written by the new client.
7. Write a report and criteria for retrying.

### Exercise 6: Build a Compatibility Matrix

1. Pick two client versions and two broker versions within the supported range.
2. Run the required client/broker pairs.
3. Test security, producer, consumer, and `AdminClient`.
4. Record API ranges and feature support.
5. Flag unsupported combinations.
6. Propose the client and broker upgrade order for the next release.

## 22. Self-Check Questions

1. Why do Kafka clients and brokers not need to run the same version?
2. How does Kafka client version differ from API version?
3. What is an `ApiVersions` request used for?
4. By what rule does a client choose a common API version?
5. Why must negotiation be evaluated per API key?
6. Why might one client negotiate differently with different brokers?
7. What does `kafka-broker-api-versions.sh` prove, and what does it not prove?
8. How does API version differ from record batch format?
9. Why does protocol compatibility not guarantee schema compatibility?
10. What should be checked when an old client connects to a new broker?
11. What capabilities might a new client lose when connecting to an old broker?
12. How does `metadata.version` in KRaft differ from API version?
13. Which communication does `inter.broker.protocol.version` apply to?
14. Why must you inspect the runtime dependency tree?
15. How do Spring Boot and Spring Kafka affect the Kafka client version?
16. Why should Kafka Streams and the client not be upgraded independently at random?
17. Which producer semantics should be tested after an upgrade?
18. Which consumer group behaviors should be tested?
19. Why must TLS/SASL tests use a production-like environment?
20. When is a broker upgrade required to use a new feature?
21. Why must mixed-version consumer groups be tested?
22. Which metrics help detect client regressions?
23. When rolling back a client, why must you check records written by the new client?
24. How do you prove actual protocol negotiation instead of merely inventorying broker capabilities?

## Conclusion

Kafka clients can be upgraded independently of brokers if the new client and current brokers share common API versions and application-used features remain supported. `ApiVersions` informs clients which API versions brokers support; clients pick compatible versions per API and per connection. Broker API inventory verifies capabilities, but is not direct proof of which version was negotiated for a specific request.

Client upgrades require testing both wire protocol and real behavior: producer retries/idempotence/transactions, consumer groups/offsets/rebalances, `AdminClient`, security, compression, schemas, Streams, and Connect. Distinguish API versions from record formats, schema versions, `metadata.version`, and broker-to-broker protocols so you do not enable features accidentally or modify the wrong layer.

Rollouts should start with inventory and a compatibility matrix, followed by integration testing with production-like brokers/security, canary deployment, SLO monitoring, and staged rollback artifacts. Keeping client upgrades separate from broker upgrades or feature activations minimizes blast radius and simplifies test evaluation.

## Key Terms

| Term | Meaning |
|---|---|
| Kafka client | Library/application for producers, consumers, or admin communicating with brokers. |
| Kafka broker | Server storing and serving partitions, requests, and metadata. |
| Kafka wire protocol | Request/response protocol between clients and brokers. |
| `ApiVersions` | Kafka API used to exchange supported API version ranges. |
| API key | Identifier for a request type such as Produce, Fetch, or Metadata. |
| API version range | Minimum/maximum versions supported by an implementation for an API. |
| Negotiated version | API version selected to send requests on a specific connection. |
| Compatibility matrix | Test table combining client versions, broker versions, and features. |
| Record batch | Unit of records encoded and stored in the Kafka log. |
| Compression codec | Compression algorithm for record batches. |
| Schema Registry | Service managing event payload schemas and compatibility. |
| `metadata.version` | Cluster feature level managing metadata in KRaft. |
| `inter.broker.protocol.version` | Broker-to-broker protocol compatibility setting in releases that use it. |
| `UnsupportedVersionException` | Error when a request/API version or feature is unsupported by the broker. |
| Canary rollout | Deploying first to a small slice of workload to observe risk. |
| Dependency graph | Dependency tree showing which library pulls which version into runtime. |
| Client churn | Creating/destroying clients or connections too frequently. |
| Consumer rebalance | Process of redistributing partitions across consumer members. |
| Fallback | How a client continues using older API versions or behaviors when new features are absent. |
| Rollback artifact | Previous build/client dependency used to revert if an upgrade fails. |
