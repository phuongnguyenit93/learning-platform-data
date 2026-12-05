# Spring Batch Integration Compatibility: Versions, APIs, and Distributed Protocols

When a Spring Batch Job runs on a single JVM, many compatibility issues can be caught right at compile time or application startup. With **Spring Batch Integration**, compatibility also extends to messaging components, brokers, workers running across multiple containers, `JobRepository` metadata tables, and in-flight messages persisting between two deployments. A manager starting up successfully after an upgrade yet failing to receive worker replies is a real-world scenario: the system can hang in the `STARTED` state, causing retries or duplicate processing if recovered improperly.

This article belongs to the **Version Compatibility** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. Within the scope of scaling Spring Batch for large data using multi-threaded steps, parallel steps, partitioning, and distributed models, the goal is to **choose the right Spring Batch – Spring Integration – Spring Boot – Java version combination**, understand API changes, preserve message/metadata contracts, and follow an upgrade testing process that protects thread safety, checkpoints, and retry/restart.

The version examples are cross-checked against official documentation as of **26/11/2026**; when using this article in the future, re-verify the BOM of the exact Spring Boot version planned for deployment.

## 1. What Is Spring Batch Integration?

**Spring Batch** manages Jobs, Steps, chunks, transactions, metadata, checkpoints, and restarts. **Spring Integration** provides message channels, gateways, adapters, and flows to connect internal components or external systems. **Spring Batch Integration** is the set of integration components coordinating these two frameworks, typically provided via the `org.springframework.batch:spring-batch-integration` artifact.

Main use-case groups:

| Need | Common Mechanism | Compatibility Notes |
|---|---|---|
| Receive messages to launch a Batch Job | `JobLaunchingGateway` or related message handlers | Verify payload types, `JobParameters`, reply types, and error handling |
| Emit Job status notifications | Event/listener routed to a Spring Integration flow | Distinguish framework status from business outcome; ensure safe redelivery |
| Dispatch chunks to workers | **Remote chunking**, manager sends chunks over channel/broker | Chunk request/reply contract, correlation, serialization, ack, and retry |
| Dispatch a Step/partition to workers | **Remote partitioning**, worker executes a Step on its own slice | Step name, `ExecutionContext`, partition identity, shared `JobRepository` |
| Execute a Step on another JVM | **Remote step execution** introduced in Spring Batch 6 | Distinct API and protocol; not identical to remote partitioning |
| Asynchronous processing in a single JVM | `AsyncItemProcessor`, `AsyncItemWriter`, local chunking | Check class placement per version; not every case requires `spring-batch-integration` |

Two kinds of compatibility must be evaluated separately:

1. **In-JVM library compatibility:** dependencies on the same release train, API/ABI, bean configuration, transaction manager, Java baseline.
2. **Cross-process compatibility:** message formats, headers, payload versions, data contracts, partition identity, metadata repository, retry protocols, and coexistence of old/new workers during rollout.

A build succeeding only tells you the first layer passed some checks. You cannot treat a build result as proof that manager and workers communicate properly when running in a distributed environment.

## 2. Version Matrix to Start Evaluation

Spring Batch, Spring Integration, and Spring Framework follow their own release cadences. **Do not choose versions by trying to match major numbers**; use Spring Boot dependency management or the official BOM, then cross-check the release notes of the relevant components.

| Reference Combination | Spring Batch / Batch Integration | Spring Integration | Spring Framework | Baseline Java | Notes |
|---|---|---|---|---|---|
| Spring Boot **3.5.x** | **5.2.x** | **6.5.x** | **6.2.x** | **17+** | The 5.x branch familiar to many systems using remote chunking/partitioning |
| Spring Boot **4.0.x** | **6.0.x** | **7.0.x** | **7.0.x** | **17+** | Major upgrade, many API and dependency changes |
| Spring Boot **4.2.0** (concrete example) | **6.1.0** | **7.2.0** | **7.1.0** | **17+** | Batch 6.1 moves several async/local chunking APIs into core |

**How to read the table:** Each row lists a **Boot-managed version train**; within a patch line, exact versions vary by Boot release. For example, the Spring Boot 3.5 BOM at lookup time managed Batch 5.2.6 and Integration 6.5.10 artifacts, which does not mean every Boot 3.5.x uses those exact two patches. Likewise, the table only shows typical combinations; it does not guarantee every third-party adapter/broker or plugin is compatible without testing.

**Milestones to remember:**

- Spring Batch **6.0** accompanies the Spring Framework **7** and Spring Integration **7** generation, requiring a minimum of **Java 17** per the project's migration guide.
- Spring Batch **6.1** accompanies Spring Framework **7.1** and Spring Integration **7.2**; read the release notes if using `spring-batch-integration`.
- The 6.1/7.2 milestones above were real released versions at the time of writing. Do not rely on `SNAPSHOT` branches when evaluating production; inspect stable releases and the BOM locked in the build.

### Do Not Mix JARs from Two Major Lines in the Same JVM

For instance, a project using Spring Boot 3.5 that explicitly declares `spring-batch-integration:6.1.0` while `spring-batch-core` stays at 5.2.x risks API/ABI mismatches. Similarly, pulling `spring-integration-core:7.2.0` into Spring Framework 6.x creates an unmanaged dependency combination.

Symptoms can include `NoClassDefFoundError`, `NoSuchMethodError`, bean initialization failures, method signature errors, or incorrect runtime behavior. The fix is to **re-align the entire dependency set** and inspect the dependency tree; forcing a single newer JAR usually only hides conflicts elsewhere.

## 3. Declaring Dependencies Correctly

For Spring Boot applications, prefer version management from `spring-boot-starter-parent`, the Spring Boot BOM, or the Gradle dependency management chosen by the team. A Spring Batch Integration module requires **adding its dedicated dependency** if integration APIs are actually used; adding only the Batch starter or Integration starter does not cover this requirement in all setups.

### Maven Example for Spring Boot 4.2.0 and Batch 6.1.0

The snippet below illustrates the **relevant sections** of `pom.xml` for a manager using a JDBC JobRepository and Spring Integration over JMS. This is not a complete immediately runnable configuration; you still need the DB driver, broker client/provider, credential settings, flows, and Job/Step beans.

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
  </parent>

  <groupId>example.batch</groupId>
  <artifactId>batch-manager</artifactId>
  <version>1.0.0</version>

  <properties>
    <java.version>21</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-batch-jdbc</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-integration</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.batch</groupId>
      <artifactId>spring-batch-integration</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.integration</groupId>
      <artifactId>spring-integration-jms</artifactId>
    </dependency>
  </dependencies>
</project>
```

`java.version=21` in the example is an **implementation choice**, not an implication that Spring Batch 6 requires Java 21; the minimum baseline for Spring Batch 6 remains Java 17. Organizations should standardize the JDK across manager, workers, builds, and containers to simplify verifying serialization and native libraries.

If the application does not use a JDBC repository, choose a starter/infrastructure matching a store supported by the Spring Boot and Spring Batch versions in use. Declaring a starter does not automatically produce the right dataset and schema for a database running from an older version.

### Checking Actual Versions in Artifacts

```bash
# Maven: view exact versions and dependency paths
./mvnw dependency:tree -Dincludes=org.springframework.batch,org.springframework.integration,org.springframework

# Gradle: filter to runtime classpath and explain an artifact
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-batch-integration --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-integration-core --configuration runtimeClasspath
```

The commands above depend on your build tool; there is no need to run both Maven and Gradle on the same project. Also check transport dependencies (JMS, AMQP, Kafka), Jackson/JSON, JDBC drivers, Micrometer, and project-overridden libraries. Do not draw conclusions solely from `pom.xml` or `build.gradle`, since transitive dependencies and other BOMs can alter final versions.

In systems where manager and worker are built independently, export the dependency list of **each container artifact** and compare; “using the same source repository” can still yield different classpaths due to profiles, modules, or CI caches.

## 4. Compatibility by Scaling Model

### 4.1. Remote Chunking

In remote chunking, the manager retains reading and chunk coordination; workers typically process/write items received over messages. Exchanges involve **requests, replies, correlation, and acks**.

```mermaid
flowchart LR
    A[Manager Job and reader] --> B[Chunk request]
    B --> C[Broker and Integration flow]
    C --> D[Worker A]
    C --> E[Worker B]
    D --> F[Reply, result or error]
    E --> F
    F --> G[Reply aggregator on manager]
    G --> H[Checkpoint and Job progress]
```

Elements that must remain compatible:

- Format of items in a chunk and serialization mechanism; can a newer worker still read messages placed on the broker by an older manager?
- Request/reply structure and correlation headers, especially when messages pass through JMS/AMQP/Kafka adapters.
- Reply wait timeouts, redelivery mechanisms, worker failures, and limits on pending in-flight chunks.
- Whether side effects on workers are idempotent; will redelivered messages create duplicate records?
- How completion and metadata recording behave when a worker finishes processing but the reply never reaches the manager.

**Never assume** the broker guarantees end-to-end exactly-once semantics. A message being delivered once does not mean side effects in a DB/external API occur only once, especially when a failure happens between commit and ack/reply.

### 4.2. Remote Partitioning

In remote partitioning, the manager splits data into **partitions with distinct identifiers**. Each worker executes a corresponding StepExecution, typically including a complete reader, processor, and writer.

```mermaid
flowchart LR
    M[Partition manager] -->|Range 0..999| Q[Broker request]
    M -->|Range 1000..1999| Q
    Q --> W1[Worker StepExecution 1]
    Q --> W2[Worker StepExecution 2]
    W1 --> R[StepExecution and ExecutionContext]
    W2 --> R
    R --> J[(JobRepository)]
    W1 --> M
    W2 --> M
```

Elements that must remain compatible:

- Step name, PartitionHandler, partition names, `ExecutionContext` version, and value types stored in the context.
- Ability of workers to read the right job/step metadata from the corresponding repository.
- DB schemas supported by Spring Batch and migrations when metadata structures change.
- Partition identifier formats must remain consistent across restarts; changing range-splitting logic mid-JobInstance can cause duplicates or omissions.
- Version and mapping of `StepExecutionRequest` messages, returned data, and how the manager detects worker completion.

**Remote chunking and remote partitioning do not share the same contract.** Remote chunking sends chunk item data over messages, whereas remote partitioning primarily sends directives to process a data range/`StepExecution`. Do not reuse serializers or queue schemas across the two models without explicitly defining schemas.

### 4.3. Remote Step Execution Since Spring Batch 6

Spring Batch 6 adds support for **remote step execution** (e.g., `RemoteStep`, `StepExecutionRequestHandler`). This is another option when you need to run a Step in an external process/cluster; it also uses Spring Integration messaging channels.

When upgrading from Spring Batch 5 to 6, do not blindly convert a remote partitioning design into a remote step, because the two models coordinate work differently. Clarify the load-splitting objective and checkpointing model before choosing an architecture.

### 4.4. Job Launching via Messages

`JobLaunchingGateway` can receive requests to launch Jobs; compatibility focuses on `JobLaunchRequest`/`JobParameters` payloads, converters, and how errors, timeouts, and replies are mapped.

If payloads contain custom Java objects or date/time types, changing serializers/converters can alter data types or formats. Test with **stored messages from the older version**, rather than only generating new messages with matching producer and consumer versions.

## 5. API Changes to Watch For During Upgrades

### From Spring Batch 5.x to 6.0

Spring Batch 6 upgrades Spring Framework to 7, Spring Integration to 7, and changes several APIs, dependencies, and infrastructure configurations. Areas affecting scaling applications:

| Area | What to Review |
|---|---|
| JobRepository infrastructure | Review new configuration guides, such as annotations for JDBC/Mongo repositories; do not mechanically carry over old `@EnableBatchProcessing` configurations |
| Chunk processing | Check builders, hooks/listeners, and reliance on deprecated or removed internal chunk APIs |
| Domain model | Some models move toward stronger immutability; code mutating IDs/state directly may no longer be valid |
| Messaging/Integration | Spring Integration 7 changes APIs/behaviors of many adapters, header mappers, serializers, and channels |
| Tests/tooling | Update tests for JUnit, build plugins, and AOT if used; read the migration guide instead of only fixing compile errors |
| Java and dependency management | Java 17+ and same-release-train dependencies; avoid forcing versions outside the BOM |

Do not replace every deprecated class with a single pass of find-and-replace and deploy immediately. A change can preserve **compile-time APIs** while altering runtime behavior, such as JMS header mapping or payload encoding.

### From Spring Batch 6.0 to 6.1

Spring Batch 6.1 introduces notable changes if the application uses `spring-batch-integration`:

1. `AsyncItemProcessor`, `AsyncItemWriter`, and `ChunkTaskExecutorItemWriter` (local chunking) moved to **`spring-batch-core`**, package `org.springframework.batch.core.step.item`.
2. Classes in the old `spring-batch-integration` packages remain as deprecated subclasses for transition support; update imports during upgrade to avoid relying on APIs scheduled for removal.
3. Remote chunking gains the new `RemoteChunkingManagerBuilder`, replacing the deprecated `RemoteChunkingManagerStepBuilder`/`RemoteChunkingManagerStepBuilderFactory` configuration path.
4. Individual chunk processing introduces `DefaultChunkProcessor` replacing `SimpleChunkProcessor` in applicable use cases. The two classes have different features/hooks; inspect listeners and metrics before switching.
5. The dependency stack updates to Spring Integration 7.2/Spring Framework 7.1; re-run transport and serialization tests even when Batch APIs appear unchanged.

Example import migration for async/local chunking:

```java
// Spring Batch 5.2 or 6.0: API in spring-batch-integration
// import org.springframework.batch.integration.async.AsyncItemProcessor;
// import org.springframework.batch.integration.async.AsyncItemWriter;
// import org.springframework.batch.integration.chunk.ChunkTaskExecutorItemWriter;

// Spring Batch 6.1: new API in spring-batch-core
import org.springframework.batch.core.step.item.AsyncItemProcessor;
import org.springframework.batch.core.step.item.AsyncItemWriter;
import org.springframework.batch.core.step.item.ChunkTaskExecutorItemWriter;
```

The snippet above is a **Spring Batch 6.1 example**; using the new imports while the project is still on Batch 5.2 will fail to compile. Do not add `spring-batch-integration` solely for async processing if the Batch version in use already provides the needed APIs in core and no messaging is required.

An illustrative snippet configuring the manager in Spring Batch 6.1:

```java
// Illustrating primary builder calls; requires matching imports, beans, channels,
// reader, and transactionManager in a real application.
Step manager = new RemoteChunkingManagerBuilder(
        "invoiceRemoteChunkStep", jobRepository)
        .outputChannel(chunkRequests)
        .inputChannel(chunkReplies)
        .chunk(250)
        .reader(invoiceReader)
        .transactionManager(transactionManager)
        .build();
```

With the new builder, **declare channels before calling `chunk(int)`**. In addition, the default transaction manager in the new configuration path is not necessarily the same as the legacy factory path: if the reader uses a transactional resource, pass the appropriate `transactionManager` and test commit/checkpoint behavior. This is a change that can introduce logic bugs even though the code builds cleanly.

### Beware of Examples from Older Versions

Many online articles still use `JobBuilderFactory`/`StepBuilderFactory`, legacy XML configuration, or the `SimpleChunkProcessor` class. They may be valid in older branches yet wrong or deprecated in the branch you run. When copying examples, check the **version selector** in the documentation and the specific API Javadoc.

## 6. JMS Header Compatibility Pitfall: Replies Lose Correlation

A particularly important change for **remote chunking** and **remote partitioning over JMS**: newer Spring Batch documentation warns that `DefaultJmsHeaderMapper` in Spring Integration **7.0.6+** defaults to mapping only a subset of properties (such as `content_type` on inbound). If correlation-related headers are not mapped from JMS properties back to Spring Message headers, the manager's aggregator cannot correlate replies.

Headers to watch closely:

- `correlationId`: identifies the request/chunk/reply group.
- `sequenceNumber`: message index within the group.
- `sequenceSize`: total number of messages in the group.

A typical symptom is the manager waiting forever for replies or throwing `IllegalStateException: Null correlation not allowed`. In that situation, workers may already have written data; restarting hastily can easily cause duplicate writes.

**Spring Integration DSL example (configuration excerpt):**

```java
@Bean
IntegrationFlow inboundReplies(ConnectionFactory jmsConnectionFactory) {
    return IntegrationFlow
            .from(Jms.messageDrivenChannelAdapter(jmsConnectionFactory)
                    .destination("batch-replies")
                    .headerMapper(new DefaultJmsHeaderMapper(
                            "correlationId", "sequenceNumber", "sequenceSize")))
            .channel("batchReplyChannel")
            .get();
}
```

In the example, import the JMS/Integration classes matching your version, and declare `batchReplyChannel` and the broker. Passing a selective property list to the mapper constructor is a sensible way to restrict headers when only the Batch-required headers are needed. Apply the configuration on the inbound **reply adapter where messages enter from JMS**, and verify no gateway/transformer in the flow strips these headers.

You may choose `new DefaultJmsHeaderMapper("*")` if mapping all JMS properties is acceptable, though for systems requiring header governance, an explicit allowlist is usually easier to manage. Tests must send messages **through a real broker**; tests using only `DirectChannel` within one JVM will miss JMS property mapping failures.

**Debugging:** Compare message headers before JMS send, JMS properties inside the broker, and Spring Message headers after the inbound adapter receives them. If only the inbound layer drops `correlationId`, focus on the mapper; if headers are present yet the aggregator still does not complete, inspect timeouts, sequence numbers, delivery order, error channels, and remaining replies in the queue.

## 7. Message Contracts Matter More Than Compilation

In a distributed manager/worker system, treat messages as a **versioned API**, not arbitrary internal details. On every version bump, know which worker can read which payload.

Example of an application-owned business message contract (illustrative, not Spring Batch's default wire format):

```json
{
  "schemaVersion": 2,
  "jobInstanceKey": "invoice-2026-11-26",
  "partitionKey": "region-04",
  "rangeStart": 100000,
  "rangeEndExclusive": 120000,
  "requestId": "invoice-2026-11-26-region-04-v2"
}
```

If the application defines its own wrapper DTOs for messages, attributes should have stable semantics. `rangeEndExclusive` must be defined unambiguously; never let an old worker treat it as “inclusive” while a new worker treats it as “exclusive”. `requestId` helps support idempotency, though by itself it does not guarantee exactly-once processing.

Principles:

- **Explicit schema version** for application-owned messages; readers should support at least all versions still sitting in queues during rollout.
- **Add fields backward-compatibly** when possible: new fields optional with safe defaults; avoid changing semantics or types of existing fields without versioning.
- **Do not treat Java serialization of framework objects as a cross-version contract**. Class/package/JDK changes can prevent workers from decoding payloads; for Spring Batch internal messages, test exact framework versions on both ends rather than assuming an application serializer suffices.
- **Verify payloads and headers in both directions**. Replies also need versions/identifiers and error contracts, not just requests.
- **Separate delivery semantics from business processing**: ack, broker transaction, and DB commit are distinct steps; retry/redelivery can replay the same item or partition.
- **Do not share mutable objects across threads** just because messaging is present. Within the same JVM, concurrency still requires evaluating thread safety of readers/writers and callbacks.

### JobRepository and `ExecutionContext` Compatibility

Beyond messages, `ExecutionContext` can store state needed for restart. If a new worker version cannot read state serialized by an older version, the Job may fail to resume even though metadata tables still exist. Therefore, verify:

1. The official metadata schema for the target version, migration scripts, and actual database type.
2. `ExecutionContext` serialization, especially if storing custom classes or date/time types.
3. Identifying `JobParameters`; upgrading converters must not silently create a new JobInstance or alter matching against old instances.
4. Partition boundaries, Step names, and input mapping rules so incomplete work is not misallocated.

Do not trigger schema migration by booting multiple new Pods concurrently if the database is not prepared. Back up metadata and rehearse recovery from snapshots in staging before updating production.

## 8. Upgrading Manager and Workers: Practical Deployment Plan

### 8.1. Classifying Changes

| Change Scope | Example | Default Deployment Approach |
|---|---|---|
| Patch updates within the same BOM branch | Batch 6.1.0 → 6.1.x patch, adapters unchanged | Regression and message-flow testing; still check changelog |
| Minor upgrade with API moves | Batch 6.0 → 6.1, Integration 7.0 → 7.2 | Rebuild, audit deprecated APIs, test serializers/headers and restart |
| Major upgrade | Boot 3.x/Batch 5.x → Boot 4.x/Batch 6.x | Dedicated schema/API migration plan, rehearsal with realistic data |
| Transport change | JMS → Kafka, or changing broker/client | Redesign ordering, ack, timeouts, retries, partitions, correlation |
| Partition or DTO change | Range/identifier field changes semantics | Version payloads, test old/new, preserve checkpoints and idempotency |

Do not run a rolling “new manager + old worker” deployment merely because two Spring Integration versions can connect to the same broker. Many messages and serialized framework objects are **internal protocols** with no long-term compatibility promise across major releases. Only permit mixed-version execution after contract tests prove requests, replies, serializers, and restarts truly interoperate.

### 8.2. Recommended Procedure for Major Upgrades

1. **Inventory:** Capture the BOM/dependency tree of manager and workers, Java runtime, broker/JDBC drivers, repository schema, and messages still in queues.
2. **Freeze protocol:** Confirm message schemas, headers, serializers, partition types, JobParameters, Step names, and idempotency keys.
3. **Create staging environment:** Use an anonymized database snapshot, a test broker, and representative data with partition skew.
4. **Upgrade on a dedicated branch:** Update the BOM, adapt APIs per the migration guide, and build all manager/worker artifacts.
5. **Test both ends:** Start/stop, request/reply, ack/redelivery, retry, restart, manager loss, worker loss, transaction rollback, and output record counts.
6. **Choose cutover:** For major wire-format or repository-schema changes, prefer draining old Jobs and old queues, then activating new manager/workers together; or isolate queues/consumer groups by version for blue-green.
7. **Controlled rollout:** Pause new schedules for the affected dataset, reconcile any in-progress JobInstances, and record the version cutover point.
8. **Post-release observation:** Monitor timeouts, orphan messages, prolonged `STOPPING`, anomalous JobExecutions, throughput, and duplicate written items.

**Rollback** must be prepared before altering schemas or formats: rolling back a container image cannot always roll back the database, `ExecutionContext`, or messages generated by the new version. If queue data and metadata were already upgraded, have a matching conversion/recovery procedure; never start an old manager against unverified new state.

## 9. Automatable Compatibility Testing

Testing must cover **two dimensions**: running new components together, and (if the rollout plan requires it) running different versions between manager and workers.

| Test | Input | What to Observe |
|---|---|---|
| Dependency convergence | POM/build and target BOM | One valid version of each Batch/Integration/Framework module |
| Context startup | Job/Step config and real infrastructure | No missing beans, class errors, or method errors |
| Manager → worker | A real chunk or partition via broker | Request carries full headers/payload, right type and range |
| Worker → manager | Success/failure reply | Valid correlation/sequence, aggregator completes |
| Pre-rollout queued messages | Queue containing payloads from the old version | New worker reads them or handles conversion cleanly |
| Failure between transaction and ack | Kill worker after side effect, before reply | Redelivery does not create unintended duplicate data |
| Restart an incomplete JobInstance | Metadata/ExecutionContext from prior version | Resumes from right checkpoint without losing data |
| Back-pressure | Many concurrent chunks/partitions | No queue overflow, timeouts, DB overload, or thread starvation |
| Graceful shutdown | Stop manager/worker mid-job | Clean drain and consistent metadata state |
| Performance regression | Fixed dataset, hardware, concurrency | Throughput, p95/p99, CPU, memory, broker lag within bounds |

You can use Testcontainers for broker and DB in integration tests. Tests with `DirectChannel` are useful for checking basic flow logic but **do not replace** transport tests, since they bypass serialization, queues, consumer retries, and header mapping.

### Pseudocode for a Contract Test

```text
Arrange:
  manager-version = V_m
  worker-version  = V_w
  repository-schema = S
  broker contains message fixtures from V_old
Act:
  send 10 independent partitions
  kill worker after committing 1 partition but before ack
  restart worker
Assert:
  10 partitions complete once from a business perspective
  all replies have valid correlation/sequence
  JobExecution/StepExecution and checkpoints are consistent
  no orphan messages or hung aggregator
```

This is a test skeleton, not a scenario proving exactly-once at the broker layer. “Once from a business perspective” requires unique keys or idempotency verified on the target data.

### Why Reconcile Input/Output?

Tests checking only `BatchStatus.COMPLETED` can miss duplicated data or misaligned partitions. Reconcile:

- Total input business keys against valid output keys, per partition/range.
- Total `readCount/writeCount/commitCount/rollbackCount` and skip/retry rates.
- Counts of request, reply, dead-letter, redelivered, and long-waiting messages.
- Calls to external APIs outside the DB by idempotency key; payment/reconciliation status after replay.

## 10. Compatibility Failure Symptoms and Investigation Paths

| Symptom | Possible Cause | Priority Check |
|---|---|---|
| `NoSuchMethodError`, `NoClassDefFoundError` | Mixed versions, moved/removed APIs, transitive dependency conflict | Dependency tree of manager and workers, BOM, JDK |
| `BeanCreationException` at startup | Builder/configuration APIs or auto-configuration changed | Version docs, JobRepository declaration, channels, beans |
| Unable to deserialize message | DTO/class/package/serializer/Jackson changed | Old message fixtures, codecs on both ends, classpath |
| `Null correlation not allowed` | JMS inbound mapper dropped `correlationId` | Headers before/after broker, `DefaultJmsHeaderMapper` |
| Manager stuck `STARTED`, worker wrote data | Lost reply, aggregator/timeout, or Step status out of sync | Replies queue, correlation, metadata, dead-letter, transactions |
| Worker retry causes duplicate writes | Ack/commit in separate transactions, missing idempotency | Business side effects, dedup keys, redelivery |
| Restart fails after upgrade | Metadata schema or `ExecutionContext` unreadable | Repository migration, serializer, JobParameters |
| Throughput drops after upgrade | Throttle, executor, DB locks, adapter/poller settings | CPU/GC, threads, queue lag, connection pool, baseline metrics |

Every error should be classified as **dependency compatibility**, **wire protocol**, **repository/state**, or **operational bottleneck**. Do not blame every slow post-upgrade Job on version differences; if the broker or database has hit saturation, changing versions will not resolve physical limits.

## 11. Illustrative Scenarios

### Scenario A: Upgrading Spring Integration Causes JMS Replies Not to Aggregate

Manager and workers stay connected to the broker, workers finish chunks, yet the Job never completes; aggregator logs show null correlation errors. When the JMS inbound adapter applies Spring Integration 7.0.6+ defaults, correlation headers may no longer be mapped onto Spring Messages.

**Solution:** Inspect messages before and after the inbound adapter, configure the `correlationId/sequenceNumber/sequenceSize` allowlist, and re-run integration tests through the broker. Before retrying chunks, reconcile already-committed side effects to avoid duplicate writes.

### Scenario B: Upgrading Boot 3.5 to Boot 4.2 While One Module Pins Batch 5.2

The manager uses Spring Batch 6.1, but a shared module pins `spring-batch-integration:5.2.x`. Class/method errors appear at startup or message dispatch.

**Solution:** Remove the conflicting override; select the entire Batch 6.1/Integration 7.2/Framework 7.1 line via the Boot 4.2 BOM, update changed APIs, and run startup plus contract tests. Do not fix it by forcing `spring-integration-core` alone while keeping Batch Integration 5.2.

### Scenario C: New Worker Cannot Read Old ExecutionContext

The system restarts an incomplete JobInstance after changing the ExecutionContext serializer or a custom object, and the new worker fails to decode it.

**Solution:** Identify the format written by the old version, keep a compatible migration/deserialization path, or rehearse state conversion; never wipe the repository to “clean up”, as that destroys checkpoints. Verify already-committed business keys and only restart once a duplicate-free strategy is in place.

### Scenario D: Upgrading While Simultaneously Increasing Partition Count

An old Job had 8 partitions and was partially completed. The new version switches to 24 partitions and changes range rules; the new manager picks up old metadata, but some workers reprocess already-committed regions.

**Solution:** Preserve partition identity and range-splitting logic for incomplete JobInstances, or finish and reconcile data before switching to the new layout. Increasing worker/partition count is only a performance improvement after restart correctness has been verified.

## 12. Checklist Before Declaring “Compatible”

1. Identify exact versions of Spring Boot, Spring Batch Core, Batch Integration, Spring Integration, Spring Framework, Java, and transport on **every** manager/worker.
2. Use the BOM or dependency management of the matching release train; do not pin JARs across major versions without verified support evidence.
3. Cross-check the version-specific migration guide, especially moved/deprecated APIs in Batch 6.1 and Spring Integration 7 adapter changes.
4. Test request **and reply** messages through a real broker, with full correlation/sequence headers.
5. Test pre-existing messages from the old version; identify schema versions, serializers, and framework-owned data that need handling.
6. Preserve JobRepository schema, `ExecutionContext`, identifying JobParameters, and partition identity for all restartable JobInstances.
7. Test kill/retry/redelivery and reconcile target data using idempotency/unique keys.
8. Size manager/worker/DB/broker concurrency and measure throughput, heap/CPU, queue lag, and lock waits on a representative workload.
9. Choose rolling or blue-green based on **old/new compatibility evidence**; without proof, drain and cut over together.
10. Confirm the rollback plan covers metadata, queued messages, and data contracts—not just container images.

**Conclusion:** Spring Batch Integration is “compatible” only when all three layers pass: **right dependencies/classpath**, **right message contracts and APIs**, and **right metadata/transactions/restarts**. A successful upgrade must be proven by manager and workers coordinating to process all data, surviving failures, and recovering without producing corrupt results; a passing compiler and `Running` Pod status cannot substitute for this verification.

## Official Reference Documentation

- Spring Batch 6.1 – What's new: https://docs.spring.io/spring-batch/reference/whatsnew.html
- Spring Batch Integration – Externalizing batch process execution: https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html
- Spring Batch – Scaling and parallel processing: https://docs.spring.io/spring-batch/reference/scalability.html
- Spring Batch 6 migration guide: https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide
- Spring Integration 6.x → 7.0 migration guide: https://github.com/spring-projects/spring-integration/wiki/Spring-Integration-6.x-to-7.0-Migration-Guide
- Spring Boot managed dependencies (check the exact deployed version): https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html
- Spring Boot 3.5 managed dependencies: https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html

Links contain version-specific or current-version documentation. Before each new upgrade, consult the documentation and BOM for the **exact target version** rather than extrapolating from the illustrative matrix in this article.
