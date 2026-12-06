# Selecting Compatible Broker, Java Client, and JDK Versions

A Kafka environment only operates reliably when three version layers align: the broker runs on a supported JDK, the application uses a Java client compatible with the broker, and frameworks such as Spring Kafka are managed as a matching dependency set. Looking only at the Kafka version number is not enough. You must check client–broker protocol compatibility, the Java runtime, and framework API compatibility.

In this module, learners build Java/Spring Kafka applications and practice against KRaft brokers. Therefore, choose a clear, fixed version set for the duration of the lab, document the choices, and upgrade only after checking the compatibility matrix.

## 1. Three Compatibility Layers

### Broker and Broker Runtime JDK

The broker is the Kafka Server process. The broker's JDK must satisfy the runtime requirements of the exact Kafka version running. This requirement can differ from the Java client's requirement: a Kafka release may allow client libraries to run on an older JDK than the minimum JDK required by the broker.

For example, the Kafka 4.4 documentation notes that Java 17, 21, and 25 are fully supported; Java 11 is supported only for certain modules such as clients and Streams. Kafka 4.0 dropped Java 8 and no longer supports running the server on Java 11. Therefore, if the same machine or container runs both the broker and the application, choose a JDK that satisfies the broker's requirements first. [Kafka Java Version Documentation](https://kafka.apache.org/44/operations/java-version/).

### Java Client and Broker

A Java application does not embed a broker. It uses the `org.apache.kafka:kafka-clients` library to send requests over the Kafka protocol to the broker. The client and broker exchange APIs such as Produce, Fetch, Metadata, FindCoordinator, and JoinGroup.

Kafka maintains bidirectional protocol compatibility across supported versions: newer clients can communicate with older brokers and older clients can communicate with newer brokers. However, that does not mean every new feature works with every older broker. A protocol API may not exist on the broker, may be capped at the maximum API version supported by both sides, or may have been removed in a major release.

Distinguish **protocol compatibility** from **Java API compatibility**. An application may connect to a broker yet still fail to compile or run if the code uses an API removed from a newer `kafka-clients` version. Likewise, upgrading the client can expose differences in configuration, serializers, callbacks, or default behavior.

### Spring Boot and Spring Kafka

`spring-kafka` provides abstractions such as `KafkaTemplate`, `@KafkaListener`, listener containers, and error handlers. Spring Boot adds auto-configuration and dependency management. Because Spring Kafka depends on the Kafka client, the versions of Spring Boot, Spring Kafka, and `kafka-clients` should be treated as one coordinated set.

When using Spring Boot, prefer Spring Boot's dependency management or the corresponding Kafka starter. Do not manually assign a different `kafka-clients` version merely to match the broker's version number. The Spring Kafka documentation confirms that Boot manages Kafka dependency versions; if you truly need to change the client or Streams version, you can configure the `kafka.version` property and must verify the supported version set. [Spring Kafka: Override Spring Boot Dependencies](https://docs.spring.io/spring-kafka/reference/appendix/override-boot-dependencies.html).

## 2. Selecting the Broker Version

### Prefer a Supported Release

For a new environment, choose a stable release from Apache Kafka's supported releases list, then pin the patch version. Do not pull the `latest` image for labs, CI, or production because that tag can point to a different release on the next pull.

At the time of writing (2026-11-20), the Apache Kafka downloads page lists Kafka 4.4.0 as a supported release, released on 2026-10-22. This is a concrete, suitable choice for new labs in this lesson; if studying at another time, recheck the supported releases list and release notes before locking in a version. [Apache Kafka Downloads](https://kafka.apache.org/downloads/).

Example of pinning an image for a lab environment:

```bash
docker pull apache/kafka:4.4.0
docker run --name kafka-lab -p 9092:9092 apache/kafka:4.4.0
```

In an environment requiring stricter reproducibility, record the image digest alongside the tag. A pinned tag prevents unintended patch changes; the digest further identifies the exact image bytes used.

### Considering KRaft and ZooKeeper

Kafka 4.x runs on KRaft; ZooKeeper-based functionality was removed starting in Kafka 4.0. If you are building a new lab, choosing Kafka 4.x helps you learn the current controller quorum model. If you are upgrading an existing Kafka 3.x cluster using ZooKeeper, you must plan a separate migration to KRaft and follow the upgrade guide for your exact version. Simply changing an image tag is not a cluster upgrade procedure.

Kafka 3.x may still be necessary when existing systems or an organization's connectors/frameworks are not yet ready for 4.x. In that case, choose a still-supported 3.x patch release, verify its JDK requirements and compatibility matrix, and then select the client.

### Do Not Confuse the Distribution Archive with the Java Library

Distribution filenames such as `kafka_2.13-4.4.0.tgz` represent the Kafka server package built with Scala 2.13. The `_2.13` part is the distribution's Scala version, not the Java client version, and does not mean Java applications must install Scala 2.13. Java applications use the Maven/Gradle dependency `org.apache.kafka:kafka-clients`.

## 3. Selecting the JDK for Broker and Application

The JDK is the Java toolkit and runtime; the JRE/JVM is the bytecode execution part. In modern deployments, images usually package the required runtime. Verify the JDK inside the exact environment where the process runs, because the JDK on a development machine is not guaranteed to match the JDK inside Docker or on a server.

For Kafka 4.4, the table below summarizes the selection guidance from Apache Kafka's Java Version documentation:

| JDK | Kafka broker 4.4 | Java client 4.4 | Notes |
| --- | --- | --- | --- |
| Java 8 | Not supported | Not recommended | Removed starting in Kafka 4.0. |
| Java 11 | Not supported for server | Supported for relevant client/Streams modules | Do not use as a shared JDK for the broker and lab applications. |
| Java 17 | Fully supported | Supported | Solid baseline for Kafka 4.x and modern Spring Framework. |
| Java 21 | Fully supported | Supported | Balanced LTS choice for Java/Spring labs. |
| Java 25 | Fully supported | Supported | Newer LTS; additionally verify all project plugins, agents, and third-party libraries. |

For the labs in this module, **JDK 21** can be used for both the broker and applications to keep configuration simple. JDK 17 is also suitable if your learning environment is standardized on it. If choosing Java 25, verify the entire application toolchain and dependencies, even though Kafka 4.4 fully supports it. [Official Java Matrix](https://kafka.apache.org/44/operations/java-version/).

### Checking the Actual JDK

Run the following commands in the terminal where you will build and run the application:

```bash
java -version
javac -version
```

With Maven Wrapper:

```bash
./mvnw -version
```

With Gradle Wrapper:

```bash
./gradlew -version
```

On Windows PowerShell, use the corresponding wrappers `.\mvnw.cmd -version` and `.\gradlew.bat -version`.

The wrapper commands show which JVM Maven or Gradle is using. If you build with JDK 21 but run the container with Java 17, the application can still fail if the bytecode or dependencies require Java 21. Explicitly verify both the compile-time Java version (`--release` or toolchain) and the runtime Java version.

## 4. Selecting the Java Client

### Using the Right Artifact

For plain Java producers, consumers, or `AdminClient`, the primary dependency is `org.apache.kafka:kafka-clients`. Example using Kafka 4.4.0 for a lab aligned with the broker version:

**Maven**

```xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-clients</artifactId>
    <version>4.4.0</version>
</dependency>
```

**Gradle**

```kotlin
dependencies {
    implementation("org.apache.kafka:kafka-clients:4.4.0")
}
```

Matching the broker and client versions is a straightforward starting point for labs: it reduces variables when checking protocol behavior, configurations, and features. In production systems, the client does not have to match the broker's version number; it can run a different version if the compatibility matrix and feature requirements permit.

If the application uses Kafka Streams, the `kafka-streams` dependency should be aligned with the same release line as `kafka-clients`, unless release documentation instructs otherwise. Avoid having two different Kafka client versions present on the runtime classpath at the same time.

### Choosing a Client Newer or Older Than the Broker

Before using a client version different from the broker, answer these questions:

1. Do the client and broker share support for the protocol APIs the application needs?
2. Does the client send requests or use features only available on a newer broker?
3. Does the broker still support the API versions used by an older client?
4. Does the client version change or remove Java APIs that your code calls?
5. If using Kafka Streams, are state stores, changelogs, EOS, and rebalance protocols compatible with the current broker runtime and Streams version?

Apache Kafka 4.x's compatibility matrix notes that 3.x clients/Streams have protocol compatibility with 4.0 brokers, whereas some 2.x clients are only partially compatible and older clients are incompatible. This illustrates why you should not assume all versions communicate simply because Kafka maintains bidirectional compatibility. When upgrading, read the matrix for the target major version and the migration guide. [Kafka Compatibility](https://kafka.apache.org/44/getting-started/compatibility/).

## 5. When the Application Uses Spring Boot

In a Spring Boot project, let Boot manage the Spring Kafka and Kafka client versions via its BOM. Use the starter provided by your Boot version:

With Spring Boot 4.x, the Kafka starter is named `spring-boot-starter-kafka`. With Spring Boot 3.x lines, a common declaration is the `org.springframework.kafka:spring-kafka` dependency while letting Boot's BOM manage the version. Cross-check the exact documentation for the Boot line you use; do not copy a starter name from a different major version.

Example for Spring Boot 3.x:

**Gradle**

```kotlin
dependencies {
    implementation("org.springframework.kafka:spring-kafka")
}
```

**Maven**

```xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
```

In both cases, omit the version if the project imports Spring Boot dependency management/BOM.

**Gradle**

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-kafka")
}
```

**Maven**

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-kafka</artifactId>
</dependency>
```

Do not declare an arbitrary version for the starter or `kafka-clients` when Boot already manages dependencies. If using Spring Kafka directly outside Boot, choose the Spring Kafka version according to its documentation, then use the `kafka-clients` version required by that release. For example, the Spring Kafka 4.1.2 documentation specifies client 4.0.x and Spring Framework 7.0.0 for the quick tour, with Java 17 minimum. [Spring Kafka Quick Tour](https://docs.spring.io/spring-kafka/reference/quick-tour.html).

If you truly must override the Kafka client in a Boot application, use the dependency management mechanism documented by Spring Kafka, such as the `kafka.version` property; then inspect the dependency tree, run integration tests, and verify compatibility with the Spring Kafka version in use. Do not override just to make version numbers look identical.

### Checking Resolved Versions

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.apache.kafka:kafka-clients,org.apache.kafka:kafka-streams,org.springframework.kafka:spring-kafka
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency kafka-clients --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-kafka --configuration runtimeClasspath
```

Do not only read the versions declared in `build.gradle` or `pom.xml`. Dependency management, transitive dependencies, or version conflicts can cause the runtime to resolve a different version. The resolved output is what the application actually uses.

## 6. Reference Version Set for Labs

For a new lab, you can start with the following configuration:

| Component | Lab Choice | Rationale |
| --- | --- | --- |
| Kafka broker | Apache Kafka 4.4.0, KRaft | Supported release at the time of writing; suitable for learning KRaft. |
| Broker JDK | JDK 21 | Fully supported by Kafka 4.4; LTS with strong ecosystem compatibility. |
| Plain Java client | `org.apache.kafka:kafka-clients:4.4.0` | Same release as the broker to simplify hands-on exercises. |
| Spring Boot application | Boot BOM + Boot-supported Kafka starter | Keeps Spring Kafka and Kafka client aligned to a tested dependency set. |
| Java compile target | Java 21 | Matches the lab runtime; explicitly declare toolchain/release in the build. |

This is an instructional baseline, not a mandatory requirement for every production cluster. An organization may need Kafka 3.9.x due to legacy dependencies, use JDK 17, or run clients on a different version from the broker. In those cases, decisions must be based on vendor support policies, compatibility matrices, and upgrade plans.

## 7. Declaring the Java Toolchain

To avoid the IDE, Gradle/Maven, and terminal using different JDKs, declare a toolchain in the build.

**Gradle Kotlin DSL**

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

**Maven compiler**

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

`toolchain` or `maven.compiler.release` defines the target language/API version at compile time. They do not install a JDK automatically and do not replace checking the actual JVM running the application. The build machine must have a suitable JDK; the runtime environment must have a runtime that supports the generated bytecode.

## 8. Verifying Broker and Client After Startup

After starting the broker, verify that the endpoint responds and the broker advertises an address the client can reach. Using the Kafka CLI, you can inspect the API versions supported by the broker:

```bash
bin/kafka-broker-api-versions.sh --bootstrap-server localhost:9092
```

This command is useful to confirm connectivity and view the API versions published by the broker. It does not replace integration tests for serializers, authentication, authorization, or transactions.

Next, run a producer/consumer smoke test:

1. Create a lab topic with at least one partition.
2. Send a record with a key and value from a Java producer.
3. Read the record with a Java consumer using a new group ID.
4. Restart the consumer with the same group ID to verify offset behavior.
5. Inspect logs and exceptions if the client cannot negotiate APIs or authenticate the connection.

With Spring Boot, run an integration test using the exact resolved dependencies. If tests use embedded Kafka, ensure the versions of `spring-kafka-test`, the Kafka client, and the embedded broker are managed consistently. The Spring Kafka documentation provides dedicated guidance for embedded KRaft brokers and dependency overrides.

## 9. Recognizing Version Mismatch Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Running JVM is lower than the compiled bytecode version or a dependency's requirement. | Check `java -version`, `javac -version`, build tool, and runtime image. |
| `NoSuchMethodError` or `ClassNotFoundException` in Kafka packages | Dependency conflict or multiple Kafka client versions on the classpath. | Use `dependency:tree` or `dependencyInsight`; inspect the runtime classpath. |
| `UnsupportedVersionException` or API version error | Client and broker do not share a protocol API for the request, or the feature is unsupported. | Verify broker/client versions, API versions, and compatibility matrix. |
| Spring application fails to start due to bean or method error | Incompatible Spring Boot, Spring Kafka, or Spring Framework versions. | Check the BOM, starter, and Spring Kafka compatibility documentation. |
| Client times out or cannot connect | Could be wrong `bootstrap.servers`, listener/advertised listener, DNS, firewall, or TLS; not necessarily a version mismatch. | Test the endpoint from the application's actual runtime environment and inspect broker logs. |

Do not treat every connection error by upgrading or downgrading the Kafka client. First distinguish Java runtime errors, dependency errors, protocol errors, and network/configuration errors.

## 10. Version Selection and Pinning Workflow

1. Identify a supported broker version and required features, especially KRaft versus ZooKeeper on older clusters.
2. Read the broker's JDK requirements; pick a supported LTS JDK for the broker and applications.
3. If using plain Java, select `kafka-clients` according to the compatibility matrix; matching the broker version is a simple lab baseline.
4. If using Spring Boot, let the BOM manage Spring Kafka and Kafka client; override only with good reason and thorough verification.
5. Pin versions/tags in build files, Docker Compose, or deployment manifests; avoid `latest`, `+`, and uncontrolled version ranges.
6. Print the dependency tree, verify the JDK at build/runtime, and run a producer-consumer integration test.
7. Record the broker, client, JDK, Spring Boot, and Spring Kafka versions in the project's operational README or release notes.

Before each upgrade, read the release notes and upgrade guides for both broker and client. With Kafka Streams, also check runtime compatibility, state stores, changelogs, and stateful application upgrade procedures. Upgrading brokers and upgrading clients are two changes that can be rolled out at different cadences; do not combine them into one uncontrolled operation.

## 11. Takeaways

- Broker, Java client, and JDK are three components with their own compatibility matrices.
- Kafka 4.x requires JDK 17 or higher for the broker; Kafka 4.4 fully supports Java 17, 21, and 25. Java 11 is only suitable for certain client/Streams modules, not the broker.
- Java producers/consumers use the `org.apache.kafka:kafka-clients` artifact; the Scala suffix in Kafka distribution filenames is not the Java version.
- Clients and brokers can run different versions if the protocol and features are supported; matching versions is a simple way to start a lab.
- Spring Boot applications should let the BOM manage `spring-kafka` and `kafka-clients`; version overrides must be intentional and tested.
- Verify the actual JVM, resolved dependencies, API versions, and a real send/receive flow before considering the environment ready.

## References

- [Apache Kafka Downloads](https://kafka.apache.org/downloads/) — list of supported releases and distribution packages.
- [Apache Kafka 4.4 Java Version](https://kafka.apache.org/44/operations/java-version/) — supported JDKs for server, client, and Streams.
- [Apache Kafka 4.4 Compatibility](https://kafka.apache.org/44/getting-started/compatibility/) — server, client, and protocol version compatibility.
- [Apache Kafka Quickstart](https://kafka.apache.org/quickstart/) — Java requirements and running a local lab.
- [Spring Kafka Quick Tour](https://docs.spring.io/spring-kafka/reference/quick-tour.html) — Spring Framework, Java, and Kafka client requirements.
- [Spring Kafka: Override Spring Boot Dependencies](https://docs.spring.io/spring-kafka/reference/appendix/override-boot-dependencies.html) — managing and overriding Kafka dependencies in Boot applications.
