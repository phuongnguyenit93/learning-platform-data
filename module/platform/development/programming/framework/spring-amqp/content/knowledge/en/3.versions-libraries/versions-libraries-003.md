# Managing Dependencies via Spring Boot and Avoiding Mixed RabbitMQ Client Versions

When integrating RabbitMQ with **Spring AMQP**, an application normally only needs to declare `spring-boot-starter-amqp`. Spring Boot selects a compatible group of libraries so that `RabbitTemplate`, `@RabbitListener`, connection factories, exchanges, queues, and bindings work together. Risk arises when a project explicitly pins versions of `spring-rabbit`, `spring-amqp`, or especially `com.rabbitmq:amqp-client` without verifying compatibility.

This lesson belongs to the **Versions and Libraries** chapter of the **SPRING_AMQP** module. The goal is to know which libraries are actually loaded, let Spring Boot manage dependencies properly, detect conflicts, and perform verified upgrades. This lays the foundation for hands-on lessons in routing, delivery confirmations, retries, dead-lettering, transactions, and reliable RabbitMQ observability.

## 1. First, Distinguish Three Version Layers

| Layer | Examples | Managed By | Meaning |
| --- | --- | --- | --- |
| **Spring Boot** | `spring-boot`, `spring-boot-autoconfigure`, `spring-boot-starter-amqp` | The Spring Boot version chosen by the project | Auto-configuration and a list of dependency versions tested together |
| **Spring AMQP and Java client** | `spring-rabbit`, `spring-amqp`, `com.rabbitmq:amqp-client` | Usually managed by the Spring Boot BOM | Spring APIs, listener containers, `RabbitTemplate`, and the Java library connecting to RabbitMQ |
| **RabbitMQ broker** | RabbitMQ server running locally, in containers, or in a cluster | Operations team | Server version, queue policies, exchanges, dead-lettering, plugins, and broker features |

**You neither need nor should force these three layers to share the same version number.** Spring Boot, Spring AMQP, the RabbitMQ Java client, and the RabbitMQ server each have independent release schedules. What needs verification is *a compatible version combination and available feature support*, not matching version numbers.

In Spring AMQP, the typical dependency flow looks like this:

```mermaid
flowchart TD
    P["Spring Boot Application"] --> S["spring-boot-starter-amqp"]
    S --> R["org.springframework.amqp:spring-rabbit"]
    R --> A["org.springframework.amqp:spring-amqp"]
    R --> C["com.rabbitmq:amqp-client"]
    R --> F["Spring Framework / Spring Messaging"]
    B["Spring Boot BOM: managed version set"] -.-> S
    B -.-> R
    B -.-> A
    B -.-> C
    C --> Q[("RabbitMQ broker over AMQP 0-9-1")]
```

The diagram only shows the core components; the real dependency tree also includes logging, retry, Spring Context, and other libraries. Inspect **your own project's** dependency tree to see the final artifacts and versions.

### Understanding Library Names Correctly

- **`org.springframework.boot:spring-boot-starter-amqp`**: the recommended dependency to declare in most Spring Boot applications using RabbitMQ via Spring AMQP. The starter pulls in the required libraries and activates auto-configuration when conditions are met.
- **`org.springframework.amqp:spring-rabbit`**: Spring's RabbitMQ integration, providing `RabbitTemplate`, `@RabbitListener`, `CachingConnectionFactory`, listener containers, and many other APIs.
- **`org.springframework.amqp:spring-amqp`**: Spring's AMQP abstractions, such as `Message`, `Queue`, `Exchange`, and `Binding`.
- **`com.rabbitmq:amqp-client`**: the low-level RabbitMQ Java client, in Java package `com.rabbitmq.client`; Spring Rabbit uses it to handle connections/channels and the AMQP 0-9-1 protocol.

A common misconception is that **`com.rabbitmq:amqp-client` is not the RabbitMQ broker version**. Changing the dependency in `pom.xml` or `build.gradle` does not upgrade the RabbitMQ server. Conversely, upgrading the RabbitMQ server does not automatically swap the JAR inside your application.

## 2. Recommended Approach: Let Spring Boot Manage Dependencies

Spring Boot publishes a **Bill of Materials (BOM)**, specifically `org.springframework.boot:spring-boot-dependencies`. The BOM holds the library versions selected for a Spring Boot release line. When using the BOM, projects normally **omit version numbers** for BOM-managed libraries.

### 2.1. Maven: Project with a Spring Boot Parent

If `pom.xml` already inherits from `spring-boot-starter-parent` at the Boot version your project chose, simply declare the dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

In this setup, the project **does not need** to declare additional versions for `spring-rabbit`, `spring-amqp`, or `amqp-client` just to run `RabbitTemplate`/`@RabbitListener`.

To see where the Boot version is selected, look at the `parent` section (replace the placeholder with **a real, supported Spring Boot version used by your project**):

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>YOUR_SUPPORTED_BOOT_VERSION</version>
    <relativePath/>
</parent>
```

`YOUR_SUPPORTED_BOOT_VERSION` is a placeholder to replace with a concrete version number, **not a literal value for building**. Once a Boot line is chosen, letting the parent/BOM resolve most transitive versions reduces the risk of version drift.

### 2.2. Maven: Project with a Custom Parent

If the project cannot inherit from `spring-boot-starter-parent`, you can **import the BOM** inside `dependencyManagement`:

```xml
<properties>
    <!-- Choose a real, supported Spring Boot version. -->
    <spring-boot.version>YOUR_SUPPORTED_BOOT_VERSION</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
</dependencies>
```

The BOM manages **dependency versions**; importing the BOM this way does not copy all plugin configurations, resource settings, and build defaults from the Spring Boot parent. Required plugins must still be versioned properly in the project.

If a dependency is declared with an explicit `<version>`, that version can override `dependencyManagement`. Thus, "the BOM is imported" is **not enough by itself to conclude** every dependency in the tree has the expected version.

### 2.3. Gradle: Project Using Spring Boot and Dependency Management

For a Groovy DSL (`build.gradle`) project that **already configures** the Spring Boot plugin together with `io.spring.dependency-management`, the dependencies block usually only needs:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

The dependency management plugin uses the BOM corresponding to the Spring Boot plugin version. Avoid specifying a direct version for `amqp-client` without a clear reason.

If the project chooses **Gradle's native BOM support** instead of the dependency management plugin, declare a `platform` explicitly; for example in Kotlin DSL (`build.gradle.kts`), assuming `springBootVersion` is already defined:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:$springBootVersion"))
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

When using a native `platform`, Gradle's version conflict resolution rules still apply. Another dependency might request a higher version; **always verify the outcome with `dependencyInsight`**. Do not assume adding the BOM locks every artifact to one exact version across every Gradle configuration.

> Choose **one consistent version-management strategy** for the project. In multi-module repositories, manage the Spring Boot version and BOM centrally rather than letting individual submodules override `spring-rabbit` or `amqp-client` independently.

## 3. Declaration Patterns That Cause Version Mismatches

### 3.1. Using the Starter While Arbitrarily Pinning the RabbitMQ Client

Risky Maven example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>

<!-- Risk: overrides the amqp-client version selected by the BOM. -->
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>UNREVIEWED_CLIENT_VERSION</version>
</dependency>
```

`UNREVIEWED_CLIENT_VERSION` is a **placeholder illustrating a misconfiguration**, not a real release. The anti-pattern to recognize is declaring a direct version for the RabbitMQ Java client without verifying compatibility with the Spring Rabbit version in use.

Similarly in Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    // Risk: requests an amqp-client version outside standard management.
    implementation 'com.rabbitmq:amqp-client:UNREVIEWED_CLIENT_VERSION'
}
```

**Possible consequences** include Spring Rabbit calling a method or class missing from the actual `amqp-client` at runtime, causing `NoSuchMethodError`, `NoClassDefFoundError`, `LinkageError`, or connection initialization failures. These can also be symptoms of other classpath conflicts: inspect the actually selected JAR rather than guessing the root cause from the exception name alone.

### 3.2. Mixing Spring AMQP Artifacts Manually

Another risky pattern is letting the BOM select `spring-rabbit` while manually pinning a different version of `spring-amqp`, or declaring `spring-rabbit` from a different Spring AMQP release line than the Boot version in use. The Spring AMQP, Spring Framework, and Spring Rabbit APIs must align.

If you need an API from a newer Spring AMQP release, merely adding:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit</artifactId>
    <version>ANOTHER_UNREVIEWED_VERSION</version>
</dependency>
```

is not enough to guarantee compatibility. Check the Spring Boot, Spring Framework, and Spring AMQP lines in release notes and the BOM; sometimes the safe path is upgrading Spring Boot itself to a newer supported maintenance release.

### 3.3. Confusing Artifacts When Integrating Other RabbitMQ Features

`com.rabbitmq:stream-client` (for RabbitMQ Streams) is a **different** artifact from `com.rabbitmq:amqp-client` (AMQP 0-9-1). When adding Kafka libraries, Spring Cloud Stream binders, or other clients to a project, inspect the dependency tree rather than assuming every RabbitMQ client uses the same artifact and versioning rules.

### 3.4. Assuming "It Compiles" Means Runtime Compatibility

An application may compile because the libraries present at compile time contain the expected APIs, yet fail when running as an executable JAR, in a container, under a plugin loader, or in another environment with a different classpath. Binary compatibility issues often surface only when connection, publish, consume, or acknowledgment code paths are actually executed.

## 4. Inspecting Which Versions Were Actually Selected

### 4.1. With Maven

Run inside the module containing the Spring Boot application:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.amqp:spring-rabbit,org.springframework.amqp:spring-amqp,com.rabbitmq:amqp-client
```

If you do not use the Maven Wrapper, replace `./mvnw` with `mvn`.

Inspect the full runtime tree and effective POM if you suspect the BOM/parent is being overridden:

```bash
./mvnw dependency:tree -Dscope=runtime
./mvnw help:effective-pom
```

In the dependency tree, find **the final resolved versions of** `spring-rabbit`, `spring-amqp`, and `amqp-client`; also trace where unintended dependencies or version overrides originate. Maven can display omitted branches due to *version conflict*, depending on plugin flags and version.

### 4.2. With Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency amqp-client --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-amqp --configuration runtimeClasspath
```

On Windows, you can use `gradlew.bat` instead of `./gradlew`. `dependencyInsight` shows which artifact requested the dependency, **which version was selected**, and why (such as conflict resolution or a dependency constraint).

Make sure to inspect **the right configuration**: a version on `testRuntimeClasspath` is not automatically the version on `runtimeClasspath`; the packaged application must also carry the right dependency set.

### 4.3. Anomaly Detection Checklist

| Observation | What It Signals to Check | Action |
| --- | --- | --- |
| `spring-boot-starter-amqp` is present, plus `amqp-client` declared with its own version | Possible BOM override | Verify why it exists, check compatibility, and remove the explicit version if unneeded |
| Multiple libraries pull in different versions of `amqp-client` | The resolver must pick one version for the classpath/configuration | Use `dependency:tree`/`dependencyInsight` to locate the conflicting branch and resolved version |
| `spring-amqp` and `spring-rabbit` come from different release lines | Risk of API/binary incompatibility | Align both to the BOM / matching Spring AMQP release line |
| Unit tests pass, but production fails with `NoSuchMethodError` | Runtime JAR, build artifact, or classloader differs | Inspect the `runtimeClasspath` tree, packaged artifact contents, and stack trace |
| Local uses a newer broker while production uses an older broker | Broker features or defaults may differ | Verify broker/client compatibility and test against the target server version |

In a standard `runtimeClasspath` resolved by Maven or Gradle, the build tool normally picks **one version** per artifact rather than packaging two versions into the JAR. Thus, "mixing versions" usually means **the final resolved version is incompatible with the remaining libraries**. With shading or multiple classloaders, different versions of classes can still coexist at runtime.

## 5. Upgrading or Responding to Security Advisories Properly

When a CVE appears or you need a new RabbitMQ client feature, **do not blindly bump the `amqp-client` version number** and call it done. Follow this process:

1. **Inventory the current stack**: record the versions of Spring Boot, `spring-rabbit`, `spring-amqp`, `amqp-client`, and the RabbitMQ server, along with the application's dependency tree/`runtimeClasspath`.
2. **Clarify the requirement**: does the CVE fix belong to the client, Spring AMQP, Spring Framework, another dependency, or the broker? Which versions are affected and which are fixed? Read the official advisory.
3. **Prefer updating Spring Boot within a supported line**: choose a maintenance release whose BOM ships the patched library if feasible; review release notes and support windows.
4. **If an override is unavoidable**, check the compatibility matrix, document the reason and expiration for the override, and avoid mixing `spring-amqp`/`spring-rabbit` across different release lines. Use the proper Maven or Gradle version-management mechanism.
5. **Verify the resolved versions**, build, and run integration tests against a RabbitMQ broker matching the target environment. Test both success and failure cases, not just `contextLoads`.
6. **Package and re-verify** the dependencies inside the deployment image/JAR, then monitor publish/consume metrics, connections/channels, queue depth, and dead-letter queues after rollout.

In particular, never use an `exclusion` to strip `com.rabbitmq:amqp-client` from `spring-rabbit` without supplying a compatible client: Spring Rabbit actually needs the Java client to talk to RabbitMQ. Also avoid using `force`, `strictly`, or global overrides merely to silence resolver warnings; those alter dependency selection and still require thorough testing.

### Example Scenario: A Third-Party Library Requires a Newer Client

Suppose a project uses the Spring Boot BOM but adds a library `example-event-bridge` that pulls in a different version of `amqp-client`:

```text
Application
├─ spring-boot-starter-amqp
│  └─ spring-rabbit
│     └─ com.rabbitmq:amqp-client (version managed by Boot BOM)
└─ example-event-bridge
   └─ com.rabbitmq:amqp-client (requests a different version)
```

`example-event-bridge` is a **hypothetical name** used to illustrate a dependency tree, not a recommendation to add such a library. Maven/Gradle will apply dependency management and conflict resolution rules to pick the final artifact.

The right response is to inspect the dependency tree, see whether the third-party library has a version compatible with your Boot line, or upgrade Boot/BOM appropriately. Consider an override only after identifying the root cause, because picking the "highest" or "newest" version does not prove full compatibility with the Spring Rabbit version in use.

## 6. Minimum Testing After Changing Dependencies

A dependency upgrade must verify the behaviors your Spring AMQP application actually relies on:

| Test Step | Action | Passing Signal |
| --- | --- | --- |
| **Startup and connection** | Start the app against a test broker with environment-appropriate `spring.rabbitmq.*` settings | `CachingConnectionFactory` opens connections/channels; listeners start |
| **Topology declaration** | Declare `DirectExchange`/`TopicExchange`, durable `Queue`, and `Binding` | Exchange/queue/binding exist properly on RabbitMQ with no inequivalent-argument errors |
| **Publish and route** | Use `RabbitTemplate.convertAndSend(...)` with valid and invalid routing keys | Messages reach expected queues; publisher confirms/returns reflect configured semantics |
| **Consume and ack** | Process successfully with `@RabbitListener`, then trigger a controlled error | Successful messages are acked properly; failed messages follow the ack/requeue policy |
| **Retry and dead-letter** | Test transient and permanent errors, bounded retries, and DLX/DLQ setup | No infinite requeue loops; messages exhausting retries land in the DLQ |
| **Transactions and duplicates** | Simulate DB write succeeding before consumer ack, followed by redelivery | Business logic is idempotent; DB state stays consistent with no unintended duplicate actions |
| **Observability** | Check RabbitMQ Management UI, logs, and metrics/traces if configured | Able to distinguish `ready`, `unacked`, retried, dead-lettered messages, and connection errors |

These test cases do not turn Spring AMQP into an "exactly-once" system. For example, a **publisher confirm** only marks broker acceptance of a publish; a **consumer ack** marks consumer delivery completion; neither automatically makes a database transaction execute once and only once. Compatible library versions are a prerequisite, while retry, DLQ, and idempotency designs are what make asynchronous processing safe.

## 7. Diagnostic Practice in a Sample Project

You can practice the following steps, preferably on a scratch branch:

1. Create a Spring Boot application whose **only** RabbitMQ dependency is `spring-boot-starter-amqp`, using the chosen Boot version via parent or BOM.
2. Run `dependency:tree` (Maven) or `dependencyInsight` (Gradle); record the actual versions of `spring-rabbit`, `spring-amqp`, and `amqp-client`.
3. Write a producer using `RabbitTemplate`, a consumer using `@RabbitListener`, and declare an exchange, queue, and binding; send one message successfully.
4. On the scratch branch, **simulate a misconfiguration** by adding a direct version declaration for a different `amqp-client` version. Re-run the dependency analysis tool and compare the **selected** version without trying to trigger a production outage.
5. Remove the override, verify the dependency tree returns to the BOM-managed set, and re-run the publish/consume and retry/DLQ error tests.
6. Document the cause and fix so you have a runbook ready when a real app hits `NoSuchMethodError`, connection failures, or listener failures after an upgrade.

## 8. Frequently Asked Questions

**Do I need to add `com.rabbitmq:amqp-client` when I already declared `spring-boot-starter-amqp`?** In most Spring Boot applications using `RabbitTemplate` and `@RabbitListener`, **no**. The client is already pulled in transitively via Spring Rabbit. Add it directly only when you need low-level APIs or have another verified reason, and still prefer letting the BOM manage its version.

**Should I pin versions for `spring-rabbit` or `spring-amqp` so I always get the newest release?** Usually **no**. The newest release of an individual library is not guaranteed to match your current Spring Boot/Spring Framework line. Planned Boot/BOM upgrades are a safer starting point.

**Is it safer if `amqp-client` and the RabbitMQ server share the same version number?** No. They are two projects with separate release cycles. Verify protocol and feature compatibility between the selected client and the actual broker.

**I added the BOM, so why does `dependencyInsight` still pick a different version?** There may be a directly declared version, another dependency constraint, a `resolutionStrategy`, or conflict resolution rules. Inspect `dependencyInsight` and your build scripts rather than reading only your declared dependencies list.

**How do I know the exact versions to use?** Lock in your project's Spring Boot version, inspect its BOM/managed dependencies, and read the compatibility docs for that Boot/Spring AMQP line. Also check release notes and support status for the RabbitMQ Java client and broker. Exact numbers change over time, so there is no single static version table valid for every project.

## 9. Key Takeaways

- **Declare the starter, manage versions centrally:** For Spring Boot and RabbitMQ, start with `spring-boot-starter-amqp` and let the Spring Boot parent/BOM manage `spring-rabbit`, `spring-amqp`, and `amqp-client`.
- **Inspect resolved artifacts:** `mvn dependency:tree` or `gradle dependencyInsight` reveals the final versions your application uses, even when transitive dependencies conflict.
- **Never mix release lines arbitrarily:** Spring AMQP, the RabbitMQ Java client, Spring Framework, and Spring Boot must be compatible; the RabbitMQ broker is versioned independently.
- **Upgrades require behavioral testing:** Connections, routing, confirms, acks, retries, DLQs, transaction boundaries, and observability can all be impacted by dependency or broker changes.

Good dependency management lets the team focus on building reliable RabbitMQ flows with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, while catching runtime issues caused by incompatible library combinations early.
