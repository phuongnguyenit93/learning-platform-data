# Managing Compatible Spring Kafka and Kafka Client Versions

A stable Spring Kafka application requires multiple compatible component versions working together: Java runtime, Spring Boot, Spring Framework, Spring Kafka, Apache Kafka client, and Kafka broker. These components have separate release lifecycles. Therefore, you cannot simply look at the broker version or Spring Kafka version alone and conclude that the entire system is compatible.

The safe approach is to clearly identify each layer, use dependency management to lock a consistent set of libraries, verify the actual versions resolved by the build tool, and test against the target broker. When upgrading a major version, read the migration guide because APIs, test infrastructure, and runtime behavior may change.

This lesson covers how to read version relationships, use the Spring Boot BOM, verify Kafka client and broker compatibility, detect dependency conflicts, and follow a controlled upgrade process for Spring Kafka in Java/Spring projects.

## 1. Version Components to Manage

An application typically has the following layers:

| Component | Role | What to verify |
|---|---|---|
| Java JDK | Application runtime and compiler | Minimum version required by Spring Boot, Spring Framework, and Kafka client |
| Spring Boot | Application platform, auto-configuration, and dependency management | Which Spring Framework, Spring Kafka, and Kafka client versions the BOM manages |
| Spring Framework | Container, dependency injection, messaging, transaction, and retry infrastructure | Requirements of the Spring Kafka line in use |
| Spring Kafka | KafkaTemplate, @KafkaListener, listener container, error handler, and integration | Required Spring Framework and kafka-clients versions |
| kafka-clients | Java producer, consumer, admin, and protocol implementation | APIs needed by Spring Kafka and protocol versions supported by the broker |
| kafka-streams | Runtime for Kafka Streams | Must be aligned on the same release line as the Kafka client |
| kafka broker | Cluster storing and serving records | Client/broker compatibility, API versions, and cluster features |
| spring-kafka-test | Test utilities and embedded Kafka | Should match Spring Kafka version; Kafka test artifacts must be managed consistently |

These components are related, but they are not the same product. For example, Spring Kafka 4.2.0 does not mean the broker must run Kafka 4.2.0. Spring Kafka is the application-side integration library; kafka-clients is the library communicating with the broker; the broker is the server software running in the cluster.

## 2. Distinguishing Three Types of Compatibility

### 2.1. Spring Library Compatibility

Spring Kafka calls Spring Framework APIs and relies on framework abstractions. Using a newer Spring Kafka with an older Spring Framework can cause missing classes, missing methods, or failures when initializing listener containers.

For example, a major Spring Kafka version may move to Spring Framework 7. Applications still on Spring Framework 6 cannot blindly upgrade Spring Kafka alone to the new major version without checking compatibility requirements.

### 2.2. Compatibility Between Spring Kafka and kafka-clients

Spring Kafka builds convenient APIs on top of the Kafka Java client. Classes such as KafkaProducer, KafkaConsumer, ConsumerRecord, ProducerRecord, and AdminClient come from the kafka-clients library.

Spring Kafka may require a minimum client version because it invokes methods or uses data types introduced in that version. If dependency resolution picks an older client, the application can fail at compile time or runtime.

Do not declare a Spring Kafka version and attach an arbitrary kafka-clients version. If overriding is necessary, check the release notes and dependency management for that exact Spring Kafka branch.

### 2.3. Kafka Client and Broker Compatibility

The Kafka client and broker communicate over the Kafka protocol. The client and broker do not need to share the same version number. The client uses the ApiVersions mechanism to discover which API versions the broker supports and selects appropriate requests.

However, a newer client connecting to an older broker does not mean every new feature works. Certain APIs, configurations, or protocol features only exist on newer brokers. Conversely, a very old client may not understand newer protocols required by the broker.

Distinguish between:

- **Binary/API compatibility:** whether the application can load the required classes and invoke their methods.
- **Client/broker protocol compatibility:** whether the Kafka client and broker can exchange requests and responses.
- **Feature compatibility:** whether a specific feature is supported by both the client and broker.
- **Operational compatibility:** whether upgrades, rolling restarts, metadata, KRaft, and test infrastructure are compatible.

## 3. Reference Version Set and Reading the Matrix

Released versions change continuously. The table below is a reference snapshot based on official dependency management verified on 2026-11-20, not an immutable matrix for every project.

### 3.1. Spring Boot 4.2.0 Dependency Set

Spring Boot 4.2.0 currently manages the following dependencies:

| Component | Managed Version |
|---|---:|
| Spring Boot | 4.2.0 |
| Spring Framework | 7.1.0 |
| Spring Kafka | 4.2.0 |
| spring-kafka-test | 4.2.0 |
| kafka-clients | 4.4.0 |
| kafka-streams | 4.4.0 |
| Spring Boot minimum Java | 17 |

When using Spring Boot 4.2.0, let Boot's BOM manage these dependencies. There is no need to specify separate versions for individual artifacts without a clear reason.

Spring Kafka 4.2.0 Quick Tour documentation lists Kafka Clients 4.0.x, Spring Framework 7.0.0, and minimum Java 17 as baseline compatibility examples. Meanwhile, the Spring Boot 4.2.0 BOM currently manages kafka-clients 4.4.0 and Spring Framework 7.1.0. This is why you must distinguish a guide's baseline example from the exact versions selected by your application's BOM. When using Boot, inspect the actual dependency management for that specific Boot release.

### 3.2. Published Spring Kafka Branches

The Spring Kafka documentation currently lists stable branches such as 4.2.0, 4.1.3, 4.0.9, 3.3.16, 3.2.10, and 3.1.10. Patch numbers may change following security patches or bug fixes.

Do not assume two major branches are drop-in replacements for one another. Before choosing a version, open:

- Quick Tour/Compatibility for the Spring Kafka branch.
- Change History or migration guide.
- Dependency management for the Spring Boot version in use.
- Kafka client/broker compatibility for the target Apache Kafka version.

### 3.3. A Historical Example of Client Requirements

Spring Kafka Change History records:

| Spring Kafka Branch | Recorded Minimum Kafka Client or Upgrade Milestone |
|---|---|
| 3.0 | Requires kafka-clients 3.3.1 |
| 3.1 | Requires kafka-clients 3.6.0 |
| 3.2 | Requires kafka-clients 3.7.0 |
| 4.0 | Upgraded to Apache Kafka client 4.0.0 |

These are milestones in release history, not recommendations to override the client for every patch release of that branch. During implementation, consult the documentation for the exact Spring Kafka version and Boot's BOM if applicable.

## 4. Using Spring Boot Dependency Management

Spring Boot provides a BOM that manages versions of commonly used libraries. When a project uses Boot's parent or dependency management, declare dependencies without individual version tags.

### 4.1. Maven with Spring Boot

Example using Spring Boot 4.2.0:

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-kafka</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.kafka</groupId>
        <artifactId>spring-kafka-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The Kafka starter enables Boot to configure the corresponding dependencies and auto-configuration. Do not specify versions for the starter or spring-kafka-test when the BOM manages them.

If the application needs Kafka Streams, add the corresponding dependency while still letting the BOM manage the version:

~~~xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-streams</artifactId>
</dependency>
~~~

### 4.2. Gradle with Spring Boot

Example:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-kafka'
    testImplementation 'org.springframework.kafka:spring-kafka-test'
    implementation 'org.apache.kafka:kafka-streams'
}
~~~

If the project uses a Gradle platform or custom version catalog, confirm that the platform imports the proper Spring Boot BOM. Declaring only the Boot plugin without the corresponding dependency management can cause versions to resolve from another source.

### 4.3. Why Avoid Pinning Individual Dependency Versions?

Example configuration prone to drift:

~~~xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
    <version>4.2.0</version>
</dependency>

<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-clients</artifactId>
    <version>3.6.0</version>
</dependency>
~~~

Pairing Spring Kafka 4.2.0 with kafka-clients 3.6.0 can omit APIs required by Spring Kafka. The result can be compile errors, NoSuchMethodError, or NoClassDefFoundError.

When using Boot, let the BOM decide versions. Only override after verifying compatibility and running tests for the new version set.

## 5. Using Spring Kafka Without Spring Boot

Plain Spring Framework applications can declare Spring Kafka directly.

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
    <version>4.2.0</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.kafka:spring-kafka:4.2.0'
}
~~~

Without the Boot BOM, let Spring Kafka's POM provide the corresponding transitive dependencies, unless the project has its own verified dependency management. If adding kafka-clients directly, cross-check against the requirements of the Spring Kafka branch.

If using Kafka Streams, keep kafka-streams aligned with kafka-clients on the same release line. If using spring-kafka-test, keep the test artifact version aligned with spring-kafka.

## 6. When Should You Override the Kafka Client Version?

Overrides may be needed in cases such as:

- The cluster upgraded brokers and the application needs a client with newer APIs.
- A specific Kafka client patch is required for the application.
- The application uses a feature only available in a newer client.
- Kafka Streams and the Kafka client need to be synchronized.
- Embedded Kafka tests must run the exact Kafka version the application targets.

However, overriding the client does not mean picking the latest release is always safe. You must verify that Spring Kafka supports that client and the target broker supports the required protocol.

### 6.1. Maven Override in Spring Boot

Spring Kafka documentation shows using Boot's dependency management properties:

~~~xml
<properties>
    <kafka.version>4.4.0</kafka.version>
    <spring-kafka.version>4.2.0</spring-kafka.version>
</properties>
~~~

Then declare the dependencies without versions:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-kafka</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

The kafka.version property affects Kafka dependencies managed by Boot's dependency management, including client and Streams. spring-kafka.version is used when selecting a Spring Kafka release different from the one Boot manages.

Only use overrides when the selected Spring Kafka version supports the Spring Boot/Spring Framework versions in use. Do not treat these two properties as a way to bypass compatibility requirements.

### 6.2. Gradle Override

Example with the dependency management plugin:

~~~groovy
ext["kafka.version"] = "4.4.0"
ext["spring-kafka.version"] = "4.2.0"

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-kafka'
    implementation 'org.apache.kafka:kafka-streams'
    testImplementation 'org.springframework.kafka:spring-kafka-test'
}
~~~

After overriding, inspect the dependency graph to confirm all Kafka artifacts use the intended version. If another plugin or library brings in its own kafka-clients, Gradle may pick a different version via conflict resolution.

## 7. Kafka Client and Broker Do Not Need the Same Version

Suppose an application has:

- Spring Kafka 4.2.0.
- kafka-clients 4.4.0.
- Kafka broker 4.0.x.

These are three separate components. Having a client version higher than the broker version is not automatically an error, though you must check the compatibility matrix and the features the application uses.

The Kafka protocol has the ApiVersions mechanism. The client sends a request to learn which API versions the broker supports. A newer client can fall back to older request versions if the broker does not yet support newer requests.

### 7.1. Reading the Apache Kafka Compatibility Matrix

The Kafka 4.4 matrix describes major changes starting from Kafka 4.0. According to Kafka 4.0's client/broker forward compatibility table:

| Client Version | Compatibility with Kafka 4.0 |
|---|---|
| 0.x, 1.x, 2.0 | Incompatible |
| 2.1 to 2.8 | Partially compatible |
| 3.x | Fully compatible per matrix |

Kafka 4.0 removes protocols older than 0.10.x. Therefore, very old clients cannot continue connecting simply by keeping the broker on KRaft.

The table above is specifically for Kafka 4.0 brokers and should not be automatically applied to all subsequent broker releases. Open the compatibility page for the exact target broker version.

### 7.2. A Newer Client Does Not Mean Every New Feature Works

If a client supports a new API or consumer group protocol that the broker does not yet support, the application cannot use that feature. The client may fall back to an older protocol or the broker may return an unsupported request error, depending on the API and configuration.

Some configs are client-side while others are broker-managed. Check configuration documentation to determine which component needs upgrading.

### 7.3. Broker Upgrade and Application Upgrade Are Separate Plans

An upgrade plan may consist of:

1. Upgrading brokers following Apache Kafka's rolling upgrade plan.
2. Confirming cluster stability and protocol/feature compatibility.
3. Upgrading kafka-clients in each application.
4. Upgrading Spring Kafka and Spring Boot if needed.
5. Testing transactions, consumer groups, serialization, and error handling.
6. Shifting traffic gradually and monitoring.

Not everything has to be upgraded at once. However, never change the client version arbitrarily without identifying the broker version and the features in use.

## 8. Java Version Is Part of Compatibility

A library set may be API-compatible yet fail to run if the Java runtime is too old.

Spring Boot 4.2.0 requires at least Java 17 and Spring Framework 7.1.0 or higher. Spring Kafka 4.x is also tied to the Spring Framework 7 generation and Java 17.

Kafka 4.0 has per-module Java requirements:

| Kafka 4.0 Module | Java 11 | Java 17 | Java 23 |
|---|---:|---:|---:|
| Client | Supported | Supported | Supported |
| Streams | Supported | Supported | Supported |
| Connect | Unsupported | Supported | Supported |
| Server | Unsupported | Supported | Supported |

Java 8 has been dropped from Kafka 4.0. When running the Kafka client in an application, check requirements for both the client and the Spring stack. When running the broker or Kafka Connect, check the server/module's separate runtime requirements.

An UnsupportedClassVersionError usually indicates bytecode was built with a newer JDK than the runtime executing it. This is not a Kafka protocol error.

## 9. Changes to Watch When Upgrading Spring Kafka Major Versions

Major versions may remove deprecated APIs, upgrade the Kafka client, and alter test infrastructure. Before upgrading, read the Change History of the target branch.

### 9.1. Spring Kafka 3.0

Notable changes include:

- Kafka client requires 3.3.1 or newer.
- Futures from KafkaTemplate and ReplyingKafkaTemplate switched to CompletableFuture instead of ListenableFuture.
- Some older KafkaHeaders deprecated in 2.9 were removed.
- EOSMode.V1 is no longer supported.

If code uses ListenableFuture callbacks, migrate to the appropriate CompletableFuture API.

Example:

~~~java
CompletableFuture<SendResult<String, String>> future =
        kafkaTemplate.send("orders", "order-100", payload);

future.whenComplete((result, exception) -> {
    if (exception != null) {
        log.error("Send failed", exception);
        return;
    }

    RecordMetadata metadata = result.getRecordMetadata();
    log.info("Sent to partition={}, offset={}",
            metadata.partition(), metadata.offset());
});
~~~

### 9.2. Spring Kafka 4.0

Spring Kafka 4.0 upgrades the Apache Kafka client to 4.0.0 and introduces major changes:

- Removes ZooKeeper-based functionality; embedded test brokers only support KRaft.
- EmbeddedKafkaZKBroker is removed; use EmbeddedKafkaKraftBroker instead.
- JUnit 4's EmbeddedKafkaRule is removed.
- ZooKeeper attributes in @EmbeddedKafka are removed.
- The ConsumerRecords constructor requires an additional Map parameter; code instantiating ConsumerRecords directly must be updated.
- Deprecated sendOffsetsToTransaction overloads taking String consumerGroupId are removed.
- Spring Kafka drops the Spring Retry dependency to use Spring Framework 7's retry support.
- The @Backoff annotation changes to @BackOff; the backoff attribute in @RetryableTopic changes to backOff.
- Jackson 2 classes have Jackson 3 counterparts; Jackson 2 classes continue to work but are deprecated.
- Kafka 4.0 removes legacy protocols prior to 0.10.x.

Example retry annotation change:

~~~java
// Usage prior to major version 4
@RetryableTopic(
    backoff = @Backoff(
        delay = 2_000,
        maxDelay = 10_000,
        multiplier = 2
    )
)

// Usage in Spring Kafka 4
@RetryableTopic(
    backOff = @BackOff(
        delay = 2_000,
        maxDelay = 10_000,
        multiplier = 2
    )
)
~~~

Do not just rename the annotation. Review imports, the Spring Retry dependency, custom retry classes, and listener error handler tests.

### 9.3. Spring Kafka 4.1

A convenient change is that @KafkaListener supports the ackMode attribute, allowing a single listener to override the container factory's default AckMode.

Example:

~~~java
@KafkaListener(
    topics = "orders",
    groupId = "orders-service",
    ackMode = "MANUAL"
)
public void listen(
        OrderEvent event,
        Acknowledgment acknowledgment) {

    process(event);
    acknowledgment.acknowledge();
}
~~~

When upgrading from 4.0 to 4.1, read Change History for updates to share consumer acknowledgments and retry topic configuration if the application uses those features.

### 9.4. Spring Kafka 4.2

Spring Kafka 4.2 adds and adjusts features such as:

- Support for share consumer acknowledgment modes.
- Share consumer async commits.
- Share consumer error handling and lifecycle events.
- Support for Kafka Streams native DLQ.
- Group protocol configuration for Kafka Streams.
- Changed default sameIntervalTopicReuseStrategy in RetryTopicConfigurationBuilder to SINGLE_TOPIC.

If the application uses share consumers or Kafka Streams DLQ, verify the new behavior in Change History before rollout.

## 10. Checking the Actual Dependencies Running in the Application

Do not rely solely on the versions declared in build files. Dependency mediation may pick another version due to BOMs, transitive dependencies, or plugins.

### 10.1. Maven Dependency Tree

Run:

~~~bash
mvn dependency:tree
~~~

Filter relevant artifacts:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.kafka:*,org.apache.kafka:*
~~~

Verify in the output:

- Only a single Spring Kafka version is resolved.
- spring-kafka-test has the same version as spring-kafka.
- kafka-clients matches the version required by the BOM or compatibility matrix.
- kafka-streams and kafka-streams-test-utils share the same release line.
- No other dependency pulls an older Kafka client onto the runtime classpath.

You can use mvn help:effective-pom to inspect dependency management after parent/BOM inheritance is applied.

### 10.2. Gradle Dependency Insight

Run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Inspect a specific artifact:

~~~bash
./gradlew dependencyInsight \
  --dependency kafka-clients \
  --configuration runtimeClasspath
~~~

Inspect Spring Kafka:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-kafka \
  --configuration runtimeClasspath
~~~

Gradle displays the chosen version and the reason it was selected. If you see selected by rule, by conflict resolution, or constraint from platform, identify the deciding source before overriding.

### 10.3. Runtime Inspection

You can log package implementation versions on application startup:

~~~java
log.info(
    "Spring Kafka version: {}",
    org.springframework.kafka.core.KafkaTemplate.class
        .getPackage()
        .getImplementationVersion()
);

log.info(
    "Kafka client version: {}",
    org.apache.kafka.clients.consumer.KafkaConsumer.class
        .getPackage()
        .getImplementationVersion()
);
~~~

Manifest implementation versions may be empty depending on packaging. The build artifact's dependency tree remains the more reliable check.

## 11. Distinguishing Dependency Errors from Broker Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| NoSuchMethodError | Runtime loaded a different class version than compiled against | dependency tree, duplicate JARs, classpath |
| NoClassDefFoundError | Missing module or removed class | dependency tree, migration guide |
| UnsupportedClassVersionError | Java runtime is older than bytecode | java -version, Maven/Gradle toolchain |
| UnsupportedVersionException | Broker does not support the Kafka API request | Broker version, client/broker compatibility |
| ConfigException | Config does not exist or is invalid for the client version | Client config docs and config names |
| Consumer cannot use new group protocol | Client/broker lacks support or protocol not enabled | Kafka version, group.protocol, broker configs |
| Embedded Kafka test fails with ZooKeeper class error | Test code still uses ZooKeeper-based APIs after Kafka 4 upgrade | @EmbeddedKafka, broker classes, test dependencies |
| ClassCastException between Kafka classes | Multiple classloaders or multiple artifact versions | Dependency tree and packaged JAR |
| Spring Retry class missing | Spring Kafka 4.x moved retry infrastructure | Imports, dependencies, and @BackOff migration |
| Serialization test differs from production | Mismatched test broker/client or serializer versions | spring-kafka-test, kafka-clients, schema/serde |

Do not fix an UnsupportedVersionException by adding Spring dependencies. That is usually a protocol/API issue between client and broker. Similarly, do not upgrade the broker to cure a NoSuchMethodError caused by the application classpath.

## 12. Testing the Version Set Before Deployment

A dependency set that resolves cleanly does not prove the application behaves properly. You must test APIs, protocols, and runtime behavior.

### 12.1. Unit Tests

Test:

- Producer callbacks and exception handling.
- Consumer listener logic.
- Serializers/deserializers.
- Header mapping.
- Error handler, retry, and DLT routing.
- Transaction boundaries and acknowledgments.
- Custom classes implementing Kafka interfaces.

### 12.2. Embedded Kafka Tests

spring-kafka-test provides embedded Kafka for integration testing. Use it to verify:

- Producer sending records.
- Consumer receiving records.
- Offsets and acknowledgments.
- Topic/partition setup.
- Listener containers.
- Error handlers and DLT.
- Serialization/deserialization.

Starting with Spring Kafka 4.0, embedded Kafka only uses KRaft. If test code still depends on ZooKeeper brokers or JUnit 4 EmbeddedKafkaRule, migration is required.

Embedded Kafka is useful but does not replace testing against a real broker. It does not fully represent security, ACLs, replication, broker rolling upgrades, network partitions, or production load.

### 12.3. Integration Testing with the Target Broker

Use a broker matching the expected production version or a compatible staging cluster. Verify:

- Authentication and TLS/SASL.
- Topic metadata and ACLs.
- Producer acks, retries, and idempotence.
- Consumer group rebalances.
- Transactions and read_committed.
- KRaft metadata behavior.
- Kafka Streams if applicable.
- Retry/DLT and shutdown/restart.

If the application requires a newer client while production still runs an older broker, integration tests must run against that older broker to catch unsupported APIs.

## 13. Controlled Spring Kafka Upgrade Process

A practical workflow:

~~~mermaid
flowchart TD
    A["Inventory Java, Boot, Framework, Spring Kafka, client, and broker"] --> B["Read compatibility matrix and release notes"]
    B --> C["Choose target version set"]
    C --> D["Update BOM or dependency management"]
    D --> E["Inspect dependency tree"]
    E --> F{"Any version drift or duplicates?"}
    F -->|Yes| G["Fix constraints/exclusions/overrides"]
    G --> E
    F -->|No| H["Compile and run unit tests"]
    H --> I["Embedded Kafka and integration tests"]
    I --> J{"Tests pass?"}
    J -->|No| K["Fix migration/API/config issues"]
    K --> H
    J -->|Yes| L["Deploy to staging and test target broker"]
    L --> M["Production canary"]
    M --> N["Monitor errors, lag, rebalances, and transactions"]
    N --> O["Expand rollout or roll back"]
~~~

### 13.1. Pre-Upgrade Inventory

Record:

- Build and runtime JDK.
- Spring Boot version.
- Spring Framework version.
- Spring Kafka version.
- kafka-clients version.
- kafka-streams version.
- spring-kafka-test version.
- Kafka broker version and KRaft/ZooKeeper mode.
- Serializers, schema registry, security, and dependent connectors.

### 13.2. Reading Release Notes and Migration Guides

Look for items covering:

- Minimum Java version.
- Spring Framework requirement.
- Kafka client version changes.
- Removed deprecated APIs.
- Renamed configs or changed defaults.
- Embedded Kafka test changes.
- Transaction and consumer group protocol changes.
- Jackson/serialization changes.
- Spring Retry or error handling changes.

### 13.3. Upgrading Dependencies Deliberately

If using Spring Boot, prefer upgrading the Boot BOM on a dedicated change branch. Only override Spring Kafka or kafka-clients when there is a verified reason.

If not using Boot, follow Spring Kafka's compatibility requirements and the project's dependency management to lock versions.

### 13.4. Testing and Rollout

- Compile all modules.
- Run unit and integration tests.
- Run tests against the target broker.
- Test consumer restarts and rebalances.
- Test transaction abort/commit.
- Test DLT and retries.
- Canary a single instance or consumer group.
- Monitor producer errors, consumer lag, rebalances, and exceptions.
- Expand rollout only when metrics are stable.

Rolling back the application does not always mean rolling back the broker. If the broker was upgraded, the older application must remain compatible with the newer broker according to the matrix. Plan rollbacks separately for the application and the cluster.

## 14. Lab: Inspecting and Locking Versions in an Application

Objective: create a Spring Boot project, confirm dependencies are managed, and verify the application connects to the broker.

### Step 1: Declare Dependencies

Use the Spring Boot parent/BOM and Kafka starter without specifying separate Kafka client versions.

### Step 2: Resolve the Dependency Graph

With Maven:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.kafka:*,org.apache.kafka:*
~~~

With Gradle:

~~~bash
./gradlew dependencyInsight \
  --dependency kafka-clients \
  --configuration runtimeClasspath
~~~

Record the resolved versions of Spring Kafka and kafka-clients.

### Step 3: Verify JDK

~~~bash
java -version
~~~

Confirm the runtime satisfies the minimum Java requirement of the selected Boot and Spring Kafka versions.

### Step 4: Run the Application Against the Target Broker

Configure bootstrap servers, security, and topics. Start a simple producer/consumer, send a record, and confirm the consumer receives it.

### Step 5: Run Integration Tests

Use spring-kafka-test matching the Spring Kafka version. If using Spring Kafka 4.x, check that test infrastructure runs KRaft and no longer imports ZooKeeper-based test classes.

### Step 6: Test a Controlled Kafka Client Override

On an experimental branch, override kafka.version with a version verified in the compatibility matrix. Re-resolve the dependency tree, compile, and run tests. Compare the result with the version set managed by the Boot BOM.

### Step 7: Document the Version Set

Record in operational documentation or build metadata:

- Java version.
- Spring Boot/Spring Framework.
- Spring Kafka.
- kafka-clients/kafka-streams.
- Target broker.
- Compatibility verification date.
- Links to release notes and test results.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming Spring Kafka version must equal Kafka broker version | Unnecessary upgrades or mismatched versions | Separate Spring library, client, and broker |
| Overriding kafka-clients to the latest release | May exceed Spring Kafka or broker support/requirements | Read compatibility notes and release notes |
| Looking only at versions in build.gradle/pom.xml | Misses the actual resolved version | Run dependency tree/insight |
| Mixing a different version of spring-kafka-test | Test behavior diverges from runtime or class errors occur | Align test artifact with Spring Kafka |
| Using a Kafka Streams version different from Kafka client | API/runtime mismatch | Use the same release line via the BOM |
| Using embedded ZooKeeper tests after Spring Kafka 4.0 | Classes and test APIs have been removed | Switch to KRaft embedded broker |
| Upgrading to Spring Kafka 4 while keeping old Spring Framework | Missing framework APIs and startup failures | Upgrade as a compatible set |
| Skipping Java runtime verification | UnsupportedClassVersionError | Align build and runtime JDKs |
| Testing only with embedded broker | Misses security/replication/protocol mismatches | Test against the target broker |
| Upgrading broker and client simultaneously with no rollback plan | Hard to isolate root cause of failures | Separate broker and application upgrade plans |

## 16. Pre-Production Checklist

- [ ] Build/runtime JDK recorded.
- [ ] Spring Boot and Spring Framework versions identified.
- [ ] Spring Kafka version identified.
- [ ] Actual kafka-clients and kafka-streams versions checked.
- [ ] spring-kafka-test matches Spring Kafka version.
- [ ] Spring Kafka compatibility matrix reviewed.
- [ ] Target Apache Kafka client/broker compatibility reviewed.
- [ ] KRaft/ZooKeeper requirements checked.
- [ ] No duplicate Kafka client versions on the runtime classpath.
- [ ] Maven effective POM or Gradle dependency insight inspected.
- [ ] Migration guide reviewed when upgrading major versions.
- [ ] Producer, consumer, transaction, and error handler tested.
- [ ] Embedded Kafka tested with the matching test artifact version.
- [ ] Tested against the target broker with real security.
- [ ] Canary, monitoring, and separate rollback plans exist for app/broker.
- [ ] Version set and verification date documented.

## 17. References

- [Spring Kafka – Quick Tour and Compatibility](https://docs.spring.io/spring-kafka/reference/quick-tour.html)
- [Spring Kafka – Override Spring Boot Dependencies](https://docs.spring.io/spring-kafka/reference/appendix/override-boot-dependencies.html)
- [Spring Kafka – Change History](https://docs.spring.io/spring-kafka/reference/appendix/change-history.html)
- [Spring Boot – Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Boot – System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Apache Kafka 4.4 – Compatibility](https://kafka.apache.org/44/getting-started/compatibility/)
- [Apache Kafka 4.4 – Upgrade Guide](https://kafka.apache.org/44/getting-started/upgrade/)

Managing Spring Kafka versions means managing a compatible stack comprising Java, Spring Boot, Spring Framework, Spring Kafka, the Kafka client, and the broker. Let the BOM manage dependencies whenever possible, verify the actual resolved versions, and read migration guides before every major upgrade. Only deploy the new version set to production after testing against the target broker and confirming stable behavior.
