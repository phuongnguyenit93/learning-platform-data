# Reading Version-Matched Documentation and Tracking Deprecated Features

When learning **SPRING_AMQP**, a `RabbitTemplate` or `@RabbitListener` example may run on one project yet fail to compile, lack the same configuration properties, or behave differently on another. The culprit is not always the Java snippet: Spring Boot, Spring AMQP, the RabbitMQ Java client, the RabbitMQ broker, and the Java runtime may differ. Nor does the latest branch's documentation automatically describe an application running an older version accurately.

This lesson belongs to the **Versions and Libraries** chapter and shows how to match documentation to your actual versions, spot APIs/settings marked deprecated, evaluate changes before upgrading, and record evidence so your team can maintain systems built on exchanges, queues, bindings, `RabbitTemplate`, `@RabbitListener`, retries, dead-lettering, delivery confirmations, and reliable asynchronous flows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. List the versions that affect a Spring AMQP application and distinguish declared versions from the actual versions resolved at build/runtime.
2. Locate the right **Reference Guide**, **API Javadoc**, **release notes**, **migration guide**, and RabbitMQ docs for the version in use.
3. Distinguish **deprecated**, **scheduled for removal**, **removed**, **changed behavior**, **unsupported/EOL**, and security vulnerabilities.
4. Read deprecation warnings in your IDE/compiler, compare replacement APIs, and plan evidence-based changes.
5. Design regression checks to protect message paths, listener configuration, acknowledgments, retries/DLQs, and producer–consumer compatibility after upgrades.

## 2. "Spring AMQP Version" Is Not a Single Number

A messaging application typically spans multiple dependency layers:

~~~mermaid
flowchart TD
    APP["Java Application"]
    BOOT["Spring Boot<br/>starters, auto-configuration, dependency management"]
    AMQP["Spring AMQP<br/>spring-rabbit / spring-amqp"]
    CLIENT["RabbitMQ Java Client<br/>com.rabbitmq:amqp-client"]
    BROKER["RabbitMQ Server<br/>exchanges, queues, DLX, policies"]
    ERLANG["Broker's Erlang/OTP runtime"]
    JVM["Application's JDK/JRE"]
    APP --> BOOT
    BOOT --> AMQP
    AMQP --> CLIENT
    CLIENT <-->|"AMQP 0-9-1, network"| BROKER
    BROKER --> ERLANG
    JVM -.-> APP
~~~

| Layer | Where to Find Info | Why You Must Check It |
|---|---|---|
| **Java/JDK** | Java runtime running the app; toolchain/build config | Minimum version, Java syntax, libraries, and runtime support |
| **Spring Boot** | Plugin, parent/BOM, dependency tree | AMQP starters, auto-configuration, property names, and managed dependency set |
| **Spring Framework** | Dependency tree/BOM | Compatibility foundation for Spring modules |
| **Spring AMQP** | `spring-rabbit`, `spring-amqp` in dependency tree | `RabbitTemplate`, listener containers, annotations, converters, retries, and APIs |
| **RabbitMQ Java client** | `com.rabbitmq:amqp-client` in dependency tree | Connections/channels, recovery, and client-side APIs |
| **RabbitMQ broker** | Running cluster/node info | Queue types, policies, dead-lettering, plugins, and server-side behavior |
| **Erlang/OTP** | Broker installation info and RabbitMQ support matrix | Runtime compatibility with the broker version; separate from your app's JVM |

**AMQP 0-9-1** is the protocol version traditionally used by the RabbitMQ Java client in standard Spring AMQP setups. It is a protocol specification, **not** the `spring-amqp` artifact version. Some RabbitMQ deployments also use other protocols and workload types; confirm which stack your application actually runs before pulling documentation.

### Common Mismatch Example

Suppose an application uses Spring Boot branch A with BOM-managed Spring AMQP artifacts, while a developer opens the "current" docs page for a newer Spring AMQP branch B. That page may introduce a class, property, method signature, or behavior that only exists in B. The snippet looking logically sound does not prove it works with artifact A.

Similarly, a RabbitMQ doc page describing a newer broker feature or option does not guarantee your running RabbitMQ cluster supports it. For quorum queues, dead-lettering, policies, or plugins, the **server** version matters; for `Channel`/`Connection` calls, the **Java client** version matters too.

## 3. Determine Actual Versions Before Searching Documentation

Run this step against **the exact branch, commit, profile, environment, and artifact** you are modifying. A project can behave differently across local, staging, and production.

### 3.1. If the Application Uses Gradle

With Spring Boot, you typically have a dependency like:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
~~~

The versions of `spring-boot-starter-amqp` and its transitive libraries are normally determined by the Spring Boot BOM or build dependency management. Omitting a version number **does not mean** the application uses the newest release on the Internet.

To inspect the actually resolved versions (e.g., on PowerShell/Windows):

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-amqp --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency amqp-client --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-boot-starter-amqp --configuration runtimeClasspath
~~~

On Linux/macOS, replace `.\gradlew.bat` with `./gradlew`. For multi-project builds, prefix the module task path (e.g., `:app:dependencyInsight`). If the runtime uses a differently named classpath, inspect the exact configuration deployed by the application.

When reading the output, note:

- **Requested version:** the initial request, which may come from a version range, version catalog, plugin, or another dependency.
- **Selected/resolved version:** the version Gradle ultimately chose.
- **Selection reason:** e.g., enforced by dependency constraints, a BOM, or conflict resolution.
- **Dependency origin:** which library pulled the artifact in; whether the version was overridden directly or managed by the starter.

If `compileClasspath` and `runtimeClasspath` resolve differently, understand why before concluding which version runs. `gradlew --version` reports the Gradle tool version and the JVM running Gradle—it does **not** report the RabbitMQ client version packaged into your app.

### 3.2. If the Application Uses Maven

Inspect resolved dependencies:

~~~bash
./mvnw dependency:tree
./mvnw dependency:tree -Dincludes=org.springframework.amqp:*,com.rabbitmq:amqp-client
./mvnw help:effective-pom
~~~

On Windows/PowerShell, use `mvnw.cmd` instead of `./mvnw`, quoting/escaping arguments containing `*` as required by your shell. `dependency:tree` shows the actual versions and origins; `effective-pom` shows merged dependency management/parent settings and Maven configurations. Distinguish parent/BOM-defined versions from per-module overrides.

### 3.3. Determine Java Runtime and RabbitMQ Server Versions

~~~bash
java -version
rabbitmqctl status
~~~

Check `java -version` in the environment **running the application** (container or server), since your local dev JDK may differ. Run `rabbitmqctl status` where you have access to the RabbitMQ node; depending on deployment, version details may also appear in the RabbitMQ Management UI/API or corresponding admin tools. In clusters, inspect all relevant nodes and keep in mind that rolling upgrades can temporarily mix versions.

You do not need to run commands against production just to learn; what matters is recording **clearly sourced results**, including timestamp, environment, and collection method.

### 3.4. Create a "Version Snapshot"

A small table prevents assumption-based debates:

| Component | Verified Version | Evidence Source | Environment |
|---|---|---|---|
| JDK | `<java-runtime-version>` | `java -version` from process/container | staging |
| Spring Boot | `<boot-version>` | parent/BOM + dependency tree | staging build |
| spring-rabbit | `<resolved-version>` | Gradle `dependencyInsight` / Maven `dependency:tree` | staging build |
| spring-amqp | `<resolved-version>` | Dependency tree | staging build |
| amqp-client | `<resolved-version>` | Dependency tree | staging build |
| RabbitMQ Server | `<broker-version>` | Node/management information | staging cluster |

Values inside `<...>` are placeholders, not recommended versions. Even when using the Spring Boot BOM, check the dependency tree for overrides or conflict-resolved versions.

## 4. Finding the Right Docs: Right Product, Right Branch, Right Time

The best source for a technical question depends on the question type:

| What Needs Answering? | Best Source |
|---|---|
| How do `RabbitTemplate`, `@RabbitListener`, converters, or listener containers work? | **Spring AMQP Reference Guide** for the matching branch/version and corresponding API Javadoc |
| From which version was an API added, deprecated, or removed? | **Javadoc/class source** of the version in use; release notes/migration guide of the target version |
| How is `spring.rabbitmq.*` configured? | **Spring Boot Reference** and configuration metadata for the exact Spring Boot version |
| Which versions does the BOM manage? | **Spring Boot dependency versions** or the application's effective dependency graph |
| How does the broker handle DLX, queue TTL, quorum queues, or exchanges/bindings? | **RabbitMQ server documentation** for the matching version/capabilities, plus actual configuration |
| What breaking changes occur during an upgrade? | **Release notes, migration/upgrade guides, and changelogs** across every intermediate version |
| Does a branch still receive security patches? | Official **support policy and security advisories** for that branch |

Official starting points:

- Spring AMQP Reference: <https://docs.spring.io/spring-amqp/reference/>
- Spring AMQP project/releases: <https://spring.io/projects/spring-amqp> and <https://github.com/spring-projects/spring-amqp/releases>
- Spring Boot Reference: <https://docs.spring.io/spring-boot/reference/>
- Spring Boot AMQP messaging: <https://docs.spring.io/spring-boot/reference/messaging/amqp.html>
- RabbitMQ documentation: <https://www.rabbitmq.com/docs>
- RabbitMQ upgrade guide: <https://www.rabbitmq.com/docs/upgrade>
- RabbitMQ Java client repository/releases: <https://github.com/rabbitmq/rabbitmq-java-client/releases>
- RabbitMQ ↔ Erlang/OTP compatibility: <https://www.rabbitmq.com/docs/which-erlang>

**Note:** Unversioned "reference" URLs usually point to current documentation. Before citing a page as evidence for an older version, pick the version in the doc switcher or open the archived branch docs, verify the version number on the page, and record the exact URL. Never assume a "current", "stable", or "latest" URL matches your project's artifacts. Some projects reorganize URL paths between branches; using the version selector and official project links is safer than guessing URLs.

### Workflow for Researching a Specific Issue

Example question: *"How do I configure a listener for manual acknowledgment?"*

1. Identify the exact `spring-rabbit`, Spring Boot, and RabbitMQ Java client versions in use.
2. Open the **listener containers/acknowledgement** section of the Spring AMQP Reference for **that exact version**.
3. If configuring via `spring.rabbitmq.listener.simple.*` or `spring.rabbitmq.listener.direct.*`, check the **Spring Boot Reference** for the same version for property names and container types.
4. Check Javadoc for the classes/methods you call, such as `AcknowledgeMode`, `SimpleRabbitListenerContainerFactory`, or listener parameters.
5. Check release notes for intermediate versions if upgrading; valid usage today may have changed defaults or acquired deprecation warnings.
6. Test with successful messages, failed messages, consumer restarts, and redeliveries to verify **actual runtime behavior**.

Stack Overflow, blogs, and GitHub examples can help clarify concepts, but always check publication dates, source versions, and real configuration. Copying code without version context is a common cause of compile or behavioral bugs.

## 5. Reading Deprecation and End-of-Support Notices Properly

Frequently confused terms:

| Status | Accurate Interpretation | Action |
|---|---|---|
| **Deprecated** | The API may still exist, but the authors advise against using it in new code | Read Javadoc for the replacement API; plan to migrate |
| **Deprecated for removal** | Signals intent to remove the API in a future release; does not specify which version removes it | Prioritize replacing before upgrading to the target line; check release notes |
| **Removed** | The API or property no longer exists or is no longer recognized in a specific release | Must migrate to build/run on that release |
| **Changed behavior** | The API keeps its name, but defaults, semantics, error handling, or preconditions changed | Test runtime behavior, not just compilation |
| **Unsupported / EOL** | The branch or product is outside the vendor's support window | Evaluate upgrade options and operational/security risks |
| **Vulnerable** | A specific version has a disclosed security advisory | Verify impact scope, patched version, and mitigations |

You cannot assume an API was removed just because your IDE crosses it out. Conversely, clean compilation does not prove legacy settings remain active or error behavior stayed the same.

### 5.1. Reading Java's `@Deprecated`

Example **illustrating Java syntax**, not real Spring AMQP API names:

~~~java
public class ExampleApi {
    /**
     * @deprecated Prefer publish(Message) for new code.
     */
    @Deprecated(since = "2.0", forRemoval = true)
    public void sendOldStyle(String payload) {
        // ...
    }

    public void publish(byte[] messageBody) {
        // ...
    }
}
~~~

Here:

- `@Deprecated` is a signal from the library author; compilers and IDEs can warn when code uses that API.
- `since` states when it was marked deprecated **according to the API author**, not when it will be removed.
- `forRemoval = true` indicates plans for removal, without specifying an exact date or release.
- The Javadoc `@deprecated` tag often explains why the API is being retired and what replaces it. When Javadoc omits the replacement, consult release notes, migration guides, or the corresponding source commits.

When checking Spring AMQP, read Javadoc **for the exact class/method on the exact version**. Method names may stay the same while overloads, return types, or exception handling differ.

### 5.2. Changes That Do Not Emit `@Deprecated` Warnings

For example, a new release may change:

- Default values for listener, converter, or recovery settings.
- Spring Boot configuration properties that were renamed, re-scoped, or stopped binding.
- Formats/types of message headers produced by converters or the framework.
- Minimum Java requirements or compatibility across Spring Framework generations.
- RabbitMQ broker/policy behaviors causing the same message to queue, expire by TTL, or dead-letter differently.

In particular, jumping Spring Boot/Spring Framework generations can entail foundational shifts like Java baselines and the `javax.*`/`jakarta.*` transition. These are **items to check in the specific branch's migration guide**; do not assume every project or release hits the exact same changes.

## 6. Turning Deprecation Tracking into Actionable Work

A warning is only useful when the team knows **where it appears, what it affects, and by which milestone it must be replaced**. Maintain a tracking list with these fields:

| Field | What to Record |
|---|---|
| Component | `spring-rabbit`, `spring-amqp`, Spring Boot, `amqp-client`, RabbitMQ broker, etc. |
| Current → target | Current actual version and chosen target version |
| API/property/feature | Full name, call site, file and line in code or configuration |
| Change type | Deprecated, removal, behavior change, EOL, security advisory |
| Official source | Versioned URL to docs/Javadoc/release notes |
| Resolution | Replacement API/property, topology change, or operational change |
| Impact | Compile, runtime, routing, data, compatibility, downtime |
| Verification | Planned/observed tests, owner, rollout schedule |

Example **hypothetical** tracking entry (not asserting that any real Spring AMQP API is currently deprecated):

~~~text
Component: <artifact-and-version>
API: <fully-qualified-class-or-method>
Status: DEPRECATED (verified in version <x>)
Replacement: <replacement-from-that-version's-Javadoc>
Target: <chosen-version>
Risk: listener requeue or message conversion behavior
Evidence: <link-to-versioned-javadoc-and-release-note>
Validation: compile + integration tests with real RabbitMQ
Owner / Due date: <team> / <date>
~~~

Avoid generating a "system-wide deprecation list" purely by grepping source strings. An item may belong to Java, Spring Framework, Spring Boot, Spring AMQP, the RabbitMQ Java client, or an internal plugin; upgrade policies and evidence sources differ for each.

### Periodic Review Process

1. When an upgrade request or security patch arrives, snapshot the dependency graph and broker version.
2. Read **all release notes/migration guides across every intermediate branch**, not just the final target release notes.
3. Audit compiler/IDE warnings and the official documentation for every API called.
4. Check for changed defaults or retired properties even when no compiler warning fires.
5. Turn findings into tracked tasks with owners, priorities, and test criteria.
6. After upgrading, record the final resolved versions, test outcomes, and follow-up monitoring notes.

## 7. Managing Libraries to Avoid Reading the Wrong Docs

### 7.1. Prefer the Managed Version Ecosystem

In Spring Boot apps, the standard pattern is declaring `spring-boot-starter-amqp` and letting **the matching BOM** manage a compatible dependency set. Never override `spring-rabbit` or `amqp-client` arbitrarily just to make an online snippet compile. An override can break alignment among the starter, Spring Framework, converters, clients, and auto-configuration.

**Illustrative** build snippet—replace placeholders with real, project-appropriate versions:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

This snippet illustrates the dependency-management mechanism; it is **not** a copy-paste template ready to run before filling placeholders and configuring repositories/toolchains. If you use Gradle native platforms/BOM or version catalogs, check your active setup instead of adding plugins out of habit.

Whenever a dependency override is unavoidable:

- Document a concrete reason (e.g., security patch, confirmed bug, product requirement).
- Verify compatibility constraints published by Spring Boot/Spring AMQP.
- Back it with integration tests covering publishing, consuming, reconnection, retries, and active queue types.
- Record the dependency-graph diff and rollback plan.

### 7.2. Pin Versions or Always Track "Latest"?

Reproducible builds require knowing the exact resolved version set. BOMs, lockfiles, artifact repository policies, and container image digests support reproducibility (depending on your setup). Tracking "latest" continuously without pinning or verification can make today's build differ from next week's.

Conversely, staying pinned indefinitely on unsupported versions leaves applications missing patches and fixes. The sound process is **controlled updates**: pick a specific candidate version, review release notes, build and test, roll out stage by stage, and monitor before broad adoption.

## 8. Distinguishing Documentation Sources During a Spring AMQP Upgrade

Read documentation **by question**, rather than expecting one page to answer everything.

### 8.1. Spring Boot and Spring AMQP Play Different Roles

Suppose you see:

~~~properties
spring.rabbitmq.host=localhost
spring.rabbitmq.port=5672
spring.rabbitmq.listener.simple.acknowledge-mode=auto
~~~

`spring.rabbitmq.*` properties are bound by Spring Boot according to that Boot version's features and auto-configuration. Yet the details of `RabbitTemplate`, `MessageConverter`, `AcknowledgeMode`, and how listener containers process deliveries live in Spring AMQP. Read **both documentation sets for their matching versions**, especially when changing ack modes, requeue behavior, concurrency, or retries.

Note: `auto` here is **Spring AMQP's `AUTO` acknowledgment mode**, not simply "broker auto-acks immediately on delivery"; how the container acks/nacks depends on processing outcome and configuration. Never guess semantics from property names alone.

### 8.2. RabbitMQ Server Has Its Own Lifecycle

A queue configuration with arguments:

~~~java
Queue queue = QueueBuilder.durable("orders.created.q")
        .deadLetterExchange("orders.dlx")
        .build();
~~~

The code uses Spring AMQP's API to declare the queue. However, how dead-lettering executes, which policies apply, whether the target queue exists, and per-queue-type limits are RabbitMQ broker behaviors. Read the server documentation separately when upgrading the broker.

In production operations, RabbitMQ recommends considering policies for operational parameters that may evolve, rather than hard-coding every `x-argument` in application code. Still, the right choice depends on the parameter and architecture; some arguments can only be set at queue declaration time. Check docs for your exact broker version and test interactions between policies and client-declared arguments.

### 8.3. An API Existing Does Not Mean End-to-End Support

When adopting a new queue or delivery feature, check step by step:

~~~mermaid
flowchart TD
    A["Feature to adopt"] --> B{"Broker version and plugins support it?"}
    B -->|No| R["Choose another solution / plan broker upgrade"]
    B -->|Yes| C{"Java client and Spring AMQP have matching APIs/methods?"}
    C -->|No| S["Check library upgrade or alternative integration"]
    C -->|Yes| D{"App config and topology compatible?"}
    D -->|No| T["Fix config, policy, binding, deployment"]
    D -->|Yes| E["Integration test against target broker characteristics"]
~~~

This matters for quorum queues, stream workloads, dead-lettering, publisher confirms, and consumer recovery: each feature has its own prerequisites. Never build an "everything is compatible" matrix by guessing from major version numbers.

## 9. Evidence-Based Upgrade Workflow

Suppose the goal is upgrading a system using `RabbitTemplate` to send `OrderCreated` to a direct exchange, `@RabbitListener` consuming from a queue, with retries and dead-lettering on errors.

### Step 1 — Capture the Baseline

Record branch/commit, Java version, Spring Boot BOM, `spring-amqp`/`spring-rabbit`, `amqp-client`, and RabbitMQ server versions. Preserve relevant configuration: exchanges, routing keys, queues, bindings, queue types, durability, TTL, DLX, listener containers, retry/requeue settings, concurrency, ack mode, and publisher confirms/returns.

### Step 2 — Pick Explicit Upgrade Candidates

State the **source version** and **target version** of every component. Check published support policies and compatibility matrices. If you only need a client bugfix, consider the smallest supported change; if doing a major upgrade, plan deeper verification.

### Step 3 — Read Every Change Between the Two Versions

Review release notes, migration guides, deprecated APIs, removals, behavior/default changes, and Java/Framework requirements. Separate changes required merely to compile from changes needing runtime tests. Never skip intermediate versions when crossing multiple releases.

### Step 4 — Update Code and Config for the Target Version

Locate call sites of deprecated/removed APIs and update methods/classes/configuration properties using the project's **actual replacement guidance**. After editing, compile and inspect any remaining deprecation warnings in code you own.

Do not blindly replace every symbol containing "old" or every property that sounds dated: an API may remain supported for compatibility, while another silent change carries no compiler warning yet alters runtime semantics.

### Step 5 — Test Message-Level Behavior

| Scenario | What Must Be Proven |
|---|---|
| Normal publish | Message lands in the expected queue via exchange, routing key, and binding |
| Unroutable publish | Application handles mandatory/returns policy and logs properly if configured |
| Payload/headers | Production JSON or wire format, converters, `contentType`, and schema versions are compatible |
| Successful ack | Listener processes message and acknowledges per the configured ack mode |
| Transient exception | Retry/backoff/requeue stay bounded, avoiding infinite loops |
| Permanent exception | Reject/dead-letter runs per policy/config, and DLQ receives the expected message |
| Consumer disconnect | Recovery, redelivery, and idempotency work as designed |
| Broker restart/failover | Durability, confirms, reconnection, and queue-type guarantees hold |
| Mixed producer/consumer versions | Both sides exchange messages cleanly during rolling deployments |

Integration tests must use a RabbitMQ instance matching **the target environment's version and configuration**; unit tests mocking `RabbitTemplate` cannot prove broker dead-lettering, confirms, or redelivery. Use a managed test environment or pinned container version.

### Step 6 — Phased Rollout and Monitoring

For asynchronous systems, track at least: queue depth, listener error rate, DLQ message count, retry count, processing latency, connection recovery rate, and publisher confirm/return failures (when configured). Verify both **processing time** and **duplicate-handling behavior** after rolling deployments.

A successful upgrade is more than a green build; it protects in-flight message state and compatibility with producers/consumers running staggered versions during transition.

## 10. Diagnostic Scenarios: Newer Docs Breaking Old Code Examples

### Scenario A — Missing Class or Method in Example

**Symptom:** IDE reports `Cannot resolve symbol`, or runtime throws `NoSuchMethodError`.

**Checks:**

1. Inspect the dependency tree: which version is actually present at build/runtime?
2. Open Javadoc/class source for that exact artifact version and inspect signatures and overloads.
3. Compare the doc page's date/branch with the version you run.
4. Check for conflicts or an older JAR sneaking onto runtime classpath even when compile uses a newer JAR.
5. Either use the API available in your current version or upgrade via the migration guide.

`NoSuchMethodError` can result from **binary incompatibility** or inconsistent runtime classpaths. Do not jump to blaming an old RabbitMQ server when the actual issue sits in Java JARs.

### Scenario B — Configuration Does Not Produce Expected Behavior

**Symptom:** Listener still auto-acks, retries never happen, or queues do not dead-letter as shown in a guide.

**Checks:**

- Does this Spring Boot version support the property and bind it to the active listener container?
- Does a custom `RabbitListenerContainerFactory` override auto-configuration?
- Are retries in-memory inside the listener or broker/message-delayed?
- Does the queue have a DLX, DLQ, and matching binding? Does the broker have permission to publish to the DLX and matching policy config?
- What are the requeue/ack defaults in the running Spring AMQP version?

Sometimes the code is completely valid, yet properties target the `simple` container while the app builds a `direct` container, causing different behavior. Read both Boot and AMQP docs for the exact versions and inspect the active bean configuration.

### Scenario C — Upgrade Emits Deprecation Warnings Yet Still Runs

**Symptom:** Application starts cleanly, while the IDE warns on a class or setter.

**Action:** look up the warning in Javadoc for your current version, read the rationale and replacement name, and check the target version's release notes. If it is only a deprecation, immediate rewriting is not always required to run on the current version. Still, log it on your tracking list because a future target version may remove the API or alter semantics.

### Scenario D — "Current" RabbitMQ Docs Differ from the Cluster

**Symptom:** Server returns errors when declaring queues, policies, or unsupported arguments.

**Checks:** actual server/node version, queue type, plugins, and server capabilities; read matching docs; audit nodes undergoing rolling upgrades. Never infer broker feature support from the Spring AMQP version.

## 11. Quick Decision Table When Reading Any Doc Page

For any page covering Spring AMQP or RabbitMQ, answer six questions:

| Question | If Unknown, What to Do? |
|---|---|
| **Which product is this doc for?** | Distinguish Spring Boot, Spring AMQP, Java client, and RabbitMQ broker |
| **Which version does this page describe?** | Check the version selector, banner, and release source |
| **Which version is the app actually running?** | Inspect resolved dependencies and actual broker/runtime |
| **Is the content about API, config, or broker?** | Pick Javadoc, Boot Reference, or RabbitMQ docs accordingly |
| **Are there deprecation/removal/behavior-change warnings?** | Check Javadoc, migration guides, and intermediate release notes |
| **Has this been tested on the target stack?** | Add real tests with the matching versions and configuration |

Until you confirm **both the page you are reading and the version you are running**, do not apply a change just because the snippet looks familiar.

## 12. Hands-On Practice Exercises

### Exercise 1 — Catching a "Wrong Version Read" Error

You spot a `RabbitTemplate` example using a new overload in current docs, yet your project IDE says the method does not exist.

Describe the steps to take **before changing code**. Expected answer: confirm the resolved `spring-rabbit` version; open Javadoc for that exact version; check overloads/`since` and release notes; decide whether an equivalent API exists on the current branch or if a BOM-aligned upgrade is needed.

### Exercise 2 — Classifying Notices

Classify each case as deprecated, removal, behavior change, or unsupported:

1. Javadoc has `@Deprecated(since="X")` and the method still compiles.
2. After bumping to version Y, the method no longer exists in the JAR.
3. The method keeps its signature, but default requeue no longer matches earlier configuration.
4. A library branch is no longer supported by the vendor.

Answers: respectively **deprecated**, **removed**, **changed behavior**, and **unsupported/EOL**. Case 3 must be verified against actual release notes/tests; here it serves as a hypothetical scenario.

### Exercise 3 — Building an Environment Version Table

Collect the actual versions of JDK, Spring Boot, `spring-rabbit`, `spring-amqp`, `amqp-client`, and RabbitMQ server in your practice environment. Record the source, collection date, and environment. Then open documentation for the exact branch to look up ack/retry configuration.

### Exercise 4 — Designing Pre-Upgrade Regression Tests

A system uses a direct exchange, durable queue, publisher confirms, and a listener with a DLQ. Propose at least five tests covering routing, publish confirmation, error handling, dead-lettering, and redelivery after broker/consumer restarts. For each test, state expected results and observable evidence (queued messages, callbacks, DLQ, logs, metrics).

### Exercise 5 — Handling a Dependency Override

A team overrides `com.rabbitmq:amqp-client` to a different version from the BOM simply because they saw a newer example. Before accepting the change, what evidence do they need? Answer: rationale for the override, official compatibility matrix/notes, resolved dependency graph, release notes, and integration tests exercising the actual message flows. Never declare compatibility merely because Maven/Gradle builds cleanly.

## 13. Key Takeaways

- **Always verify actual versions:** the BOM/parent is only the starting point; the resolved dependency tree and runtime/broker reflect your real stack.
- **"Current/latest" docs do not automatically match your project:** select Reference docs, Javadoc, release notes, and migration guides for your exact artifact or server branch.
- **Deprecated differs from removed, and compiling differs from behaving identically:** examine API, default, configuration, schema, and operational changes together.
- **Spring Boot, Spring AMQP, the RabbitMQ Java client, and RabbitMQ server have separate docs and lifecycles:** read at the layer where the issue lives.
- **Track changes with evidence:** record APIs/properties, source–target versions, official doc URLs, impact, and verification tests.
- **Upgrades require end-to-end message testing:** routing, converters, acks, retries, DLQ, recovery, confirms, idempotency, and interoperability across services running staggered versions.

Reading version-matched documentation lets you use `RabbitTemplate` and `@RabbitListener` on solid footing—avoiding solutions built on changed APIs or unsupported broker features while reducing risk across long-lived asynchronous systems.
