# Version-Dependent RemoteStep

## 1. Why Check the Version Before Using RemoteStep?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models. When offloading part of the work to another JVM or machine, a common mistake is seeing an example that uses the `RemoteStep` class and pasting that code directly into a project running Spring Batch 5.x. The typical outcome is an import error or missing class: **`RemoteStep` is a new API introduced in Spring Batch 6.0**, not an API available in every Spring Batch generation.

This difference affects how you write configuration, design manager/workers, monitor `JobRepository`, and choose scaling options when the project cannot upgrade yet.

After this lesson, you will be able to:

1. Identify accurately which Spring Batch version and module `RemoteStep` belongs to.
2. Distinguish between **remote step execution**, **remote partitioning**, and **remote chunking**.
3. Read `RemoteStep` configuration in Spring Batch 6.x without confusing it with 5.x APIs.
4. Choose valid alternatives when the system is still on 5.x.
5. Verify dependencies, messaging configuration, execution state, retry/restart, and cross-node compatibility.

> **First rule:** Check the **actual version on the runtime classpath** and the Javadoc for that exact branch before choosing an API. The word “remote” in a processing pattern does not guarantee the presence of a Java class by that name.

## 2. Version Matrix for RemoteStep

According to the official API reference documentation, the `org.springframework.batch.integration.remote.RemoteStep` class is annotated with **`Since: 6.0.0`**.

| Spring Batch Line | Dedicated `RemoteStep` | Available Distributed Processing Options |
| --- | --- | --- |
| **4.x** | Does not have the `RemoteStep` class introduced in 6.0 | Use remote chunking / remote partitioning capabilities matching the API and docs of the running branch |
| **5.0–5.2.x** | **Does not have the 6.0 `RemoteStep` API** | `RemotePartitioningManagerStepBuilderFactory`, `RemotePartitioningWorkerStepBuilderFactory`, `MessageChannelPartitionHandler`, or remote chunking, depending on architecture |
| **6.0.x** | **Yes**, in `spring-batch-integration` | Adds remote step execution; remote partitioning/chunking remain distinct models |
| **6.1.x** | **Yes**, in the API under `org.springframework.batch.integration.remote` | Check the exact Javadoc and reference guide for the 6.1.x version in use |

**Read the table carefully:** The table indicates **when the class exists**, not a guarantee that every builder API or configuration line in a minor version stays unchanged forever. Final compatibility also depends on Spring Framework, Spring Integration, messaging libraries, and Spring Boot configuration mechanisms.

In Spring Batch 6, the fully qualified class name is:

```java
import org.springframework.batch.integration.remote.RemoteStep;
```

This class belongs to the artifact:

```text
org.springframework.batch:spring-batch-integration
```

**You cannot simply add the 5.x `spring-batch-integration` artifact and import `RemoteStep`**: that line does not contain this class. Conversely, do not add `spring-batch-integration` 6.x alone to an application using `spring-batch-core` 5.x to “borrow” the class, as mixing major versions can cause API linkage errors at runtime.

Source confirming the introduction milestone: [Spring Batch 6 RemoteStep API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html) and [Scaling and Parallel Processing 6.0](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).

## 3. What Does RemoteStep Actually Do?

`RemoteStep` is a `Step` implementation that acts as a **proxy at the manager** for a worker step executed elsewhere. In this model:

- The manager running the `Job` creates/coordinates a `StepExecution` and sends an execution request over Spring Integration messaging.
- The request contains the identifiers needed for the worker to locate the step and execution to run.
- The worker receives the request, resolves the `Step` bean via `StepLocator`, executes the real logic, and updates status and context in the shared `JobRepository`.
- `RemoteStep` on the manager **polls `JobRepository`** to know when the remote execution has completed, failed, or reached its timeout.

```mermaid
sequenceDiagram
    participant J as Job at manager
    participant R as RemoteStep
    participant M as Message channel / broker
    participant W as Worker Step
    participant DB as JobRepository
    J->>R: execute(StepExecution)
    R->>DB: initial StepExecution status
    R->>M: send request to run workerStep
    M->>W: deliver request
    W->>DB: read execution / context
    W->>W: execute business logic
    W->>DB: update status, counts, context
    loop Poll results
        R->>DB: check progress
        DB-->>R: latest status
    end
    R-->>J: complete or report failure
```

**Strength:** You can offload a step's logic to another process while the manager's job continues using the familiar `Step` abstraction.

**Limitations:** `RemoteStep` **does not split a step into multiple partitions**, does not distribute individual chunks, does not create a broker, does not implement `JobRepository`, and does not handle business idempotency automatically.

The name `RemoteStep` also does not mean all `StepExecution`s run concurrently: one remote step is a single execution unit delegated to a remote worker; parallelizing multiple units of work must still be designed via flows, partitioning, or another strategy.

## 4. Distinguishing Three Models: RemoteStep, Remote Partitioning, and Remote Chunking

| Question | Remote step execution (`RemoteStep` 6.x) | Remote partitioning | Remote chunking |
| --- | --- | --- | --- |
| **Delegated unit** | One execution of the **entire step** | Multiple `StepExecution`s, each representing **one partition** | **Item chunks** read and sent by the manager |
| **Who reads the data?** | The worker executing the real step | Each worker/partition has a reader for its own slice | Usually the manager reads and splits into chunks |
| **Who processes and writes?** | Worker | Worker for each partition | Workers process/write the received chunks |
| **Has per-partition keys?** | Not auto-generated | Yes, if provided by `Partitioner` | Not an `ExecutionContext`-based partitioning mechanism |
| **State management** | StepExecution updated by the worker in shared repository | StepExecution/context metadata per partition | Follows chunking model and request/reply mechanism |
| **When suitable** | Want to offload an **entire step** to another process | Want to split a large dataset into independent regions, restarting each region | Centralized reader, heavy `process/write` chunks worth distributing |

In remote partitioning, the manager holds a `PartitionStep` and divides the data source using a `Partitioner`; workers run different slices. In remote chunking, the manager still coordinates reading and grouping items into chunks, then sends chunks across middleware.

If a Spring Batch 5.x project wants parallel processing across multiple machines, **you do not necessarily have to upgrade to 6.x just to get distributed capabilities**: remote partitioning and remote chunking already exist in earlier versions. Choose the solution based on how data can be split and restart requirements, rather than on a class name.

## 5. Core Configuration with Spring Batch 6.x

The following example shows the **core `RemoteStep` setup in Spring Batch 6.x**, separated from application-specific code. Assume the application already has a suitable `JobRepository`, a channel sending requests to a broker, and a worker able to receive requests from that broker.

### 5.1. Manager Side

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.remote.RemoteStep;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.core.MessagingTemplate;
import org.springframework.messaging.MessageChannel;

@Configuration
class RemoteStepManagerConfiguration {

    @Bean
    MessagingTemplate remoteStepMessagingTemplate(
            @Qualifier("outboundStepRequests") MessageChannel outbound) {
        MessagingTemplate template = new MessagingTemplate();
        template.setDefaultChannel(outbound);
        return template;
    }

    @Bean
    Step billingRemoteStep(
            JobRepository jobRepository,
            @Qualifier("remoteStepMessagingTemplate")
                MessagingTemplate messagingTemplate) {
        return new RemoteStep(
            "billingRemoteStep", // step name in the job at the manager
            "billingWorkerStep", // Step name that the worker must find
            jobRepository,
            messagingTemplate
        );
    }
}
```

Here:

1. `billingRemoteStep` is the step referenced by the `Job` on the manager.
2. `billingWorkerStep` is the **worker step** name that `StepLocator` on the remote side will resolve.
3. `remoteStepMessagingTemplate` sends messages to the outbound channel wired to middleware.
4. `JobRepository` must be set up so execution metadata is accessible from the worker.

**The `outboundStepRequests` bean and the IntegrationFlow wiring the channel to the broker are not declared in this snippet.** This is a core configuration example, not a standalone copy-and-paste runnable app. You must add the actual adapter, transport security, timeout settings, and policy for handling worker unavailability.

The `RemoteStep` API in 6.x also provides configuration methods such as `setPollInterval(...)`, `setTimeout(...)`, and `setMessageChannel(...)`. Before changing default values, read the Javadoc for your **exact patch version** to confirm time units and timeout semantics; **a manager timeout does not mean the worker has stopped or the transaction rolled back**.

### 5.2. Worker Side

On the worker, define a `Step` bean named `billingWorkerStep` containing the read, process, and write logic using the Spring Batch **6.x** API. A handler receives the remote request, looks up that step, and coordinates execution:

```java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.batch.integration.partition.StepLocator;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RemoteStepWorkerConfiguration {

    @Bean
    StepLocator stepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    StepExecutionRequestHandler stepExecutionRequestHandler(
            JobRepository jobRepository,
            StepLocator stepLocator) {
        StepExecutionRequestHandler handler =
            new StepExecutionRequestHandler();
        handler.setJobRepository(jobRepository);
        handler.setStepLocator(stepLocator);
        return handler;
    }
}
```

What remains is the **IntegrationFlow receiving messages** from middleware, passing valid payloads into `StepExecutionRequestHandler.handle(...)`, along with the actual bean named `billingWorkerStep`. Example deployment flow:

```text
JMS/AMQP inbound adapter
    -> inboundStepRequests channel
    -> StepExecutionRequestHandler.handle(...)
    -> BeanFactoryStepLocator("billingWorkerStep")
    -> run Step and write StepExecution into JobRepository
```

Spring Batch 6.0 documentation includes examples using Spring Integration `Jms.messageDrivenChannelAdapter(...)` and `IntegrationFlow.handle(handler, "handle")`. Specific configuration varies by broker and message adapter type, so do not mechanically apply a JMS snippet from a different version.

### 5.3. What Is the Minimum Set of Components to Implement?

| Component | Manager | Worker |
| --- | --- | --- |
| Compatible Spring Batch + Spring Integration | Yes | Yes |
| Shared `JobRepository` metadata store | Writes/reads status | Looks up/updates status |
| `RemoteStep` | Yes | Not required |
| Actual `Step` bean, name matching `remoteStepName` | May not contain real business logic | **Required** |
| Channel/adapter connected to broker | Outbound request | Inbound request |
| Handler receiving `StepExecutionRequest` | Not the main component | `StepExecutionRequestHandler` |
| Timeout, reconnect, tracing | Yes | Receipt/retry policy |

Do not use a local channel such as `DirectChannel` between two JVMs and expect them to communicate automatically. `DirectChannel` only delivers messages within the same application context; crossing processes requires an actual transport or adapter.

## 6. What If the System Is Using Spring Batch 5.x?

With Spring Batch 5.x, apply remote partitioning if the data can be split into independent sets. The manager side can use `RemotePartitioningManagerStepBuilderFactory` (an API from Spring Batch Integration 5.x) to declare a `Partitioner`, `gridSize`, and request/reply channels.

An **illustrative 5.x syntax example**, assuming the channels and `Partitioner` already exist:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilderFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;

@Bean
Step ordersManagerStep(
        RemotePartitioningManagerStepBuilderFactory factory,
        Partitioner ordersPartitioner,
        @Qualifier("partitionRequests") MessageChannel requests,
        @Qualifier("partitionReplies") MessageChannel replies) {

    return factory.get("ordersManagerStep")
        .partitioner("ordersWorkerStep", ordersPartitioner)
        .gridSize(4)
        .outputChannel(requests)
        .inputChannel(replies)
        .build();
}
```

The snippet above **is not `RemoteStep`**: the manager sends **multiple partition executions** to workers, rather than proxying a single step execution. Workers must be configured using the corresponding worker mechanism (e.g., `RemotePartitioningWorkerStepBuilderFactory`) with proper metadata access; the app must declare actual transport adapters. This is an architectural guidance excerpt, not a complete production configuration.

If the data source requires a centralized reader and `process/write` is the heavy part, you can use 5.x **remote chunking**. In that case the manager sends individual chunks over messaging; do not choose this design if centralized reading is already the bottleneck.

### Do Not Swap APIs Just Because Names Look Similar

```text
Spring Batch 5.x:
    RemotePartitioningManagerStepBuilderFactory
        + Partitioner + PartitionHandler
        -> multiple partition StepExecutions

Spring Batch 6.0+:
    RemoteStep
        + MessagingTemplate + StepExecutionRequestHandler
        -> delegates one step execution to a worker
```

The two APIs serve **two different needs**. Upgrading a 5.x project to 6.x does not force replacing all remote partitioning with `RemoteStep`; if you still need to split a dataset into multiple ID ranges and restart individual partitions, continuing with a compatible partitioning model is the right choice.

## 7. Check Dependencies Before Modifying Code

### 7.1. Identify the Actual Version

Inspect your application's build file to see which Spring Batch line is managed by Spring Boot/BOM. Then check the actually resolved dependency tree:

```bash
# Maven: list Spring Batch artifacts in the dependency tree.
mvn dependency:tree -Dincludes=org.springframework.batch

# Gradle: inspect the resolved version of spring-batch-core.
./gradlew dependencyInsight --dependency spring-batch-core --configuration runtimeClasspath

# Gradle: also check the integration artifact.
./gradlew dependencyInsight --dependency spring-batch-integration --configuration runtimeClasspath
```

**These are illustrative commands only**; on Windows projects you may use `gradlew.bat`. Inspect both `spring-batch-core` and `spring-batch-integration` together to catch cases where the two artifacts are forced onto different major versions.

### 7.2. Declare the Artifact Properly

For a project with a BOM managing Spring Batch **6.x**, add:

```xml
<dependency>
    <groupId>org.springframework.batch</groupId>
    <artifactId>spring-batch-integration</artifactId>
</dependency>
```

Keep version selection consistent through the project's BOM or dependency management. Do not manually pin a `version` from a different major release just to fix an import error. If not using a BOM, pin the Spring Batch and Spring Integration artifacts to a compatible combination confirmed by the version's documentation.

In Spring Boot systems, verify which **Spring Batch branch your current Spring Boot version manages**; do not assume any given Spring Boot version provides Spring Batch 6.

### 7.3. Common Symptoms

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `Cannot resolve symbol RemoteStep` | Using Batch 5.x or missing `spring-batch-integration` | Inspect version and compile classpath |
| `ClassNotFoundException` / `NoClassDefFoundError` | Compile/runtime classpaths differ, missing artifact | Inspect dependency tree of the **deployed artifact** |
| `NoSuchMethodError` | Spring Batch/Spring Integration artifacts have mismatched APIs | Check BOM, dependency overrides, and classpath |
| Worker `Step` bean not found | `remoteStepName` mismatches worker step name or `StepLocator` cannot see the bean | Cross-check bean/step name and application context |
| Manager waits indefinitely | Request never reaches worker, metadata not updated, polling/messaging issue | Check broker, worker logs, `JobRepository`, and timeout |
| Some nodes work, others fail serialization | Incompatible message versions or formats | Check dependencies and payload contracts across all nodes |

## 8. Compatibility When Operating Across Multiple Processes

A class existing in a JAR does not mean the remote architecture already operates safely. Components must be compatible across **multiple layers**:

### 8.1. Repository and Metadata

Manager and workers must coordinate against the **same logical metadata store**, with a schema matching the running version. Never use a separate in-memory repository in each process and expect the worker to update the `StepExecution` that the manager is polling.

Before upgrading, read the migration guide and check metadata schema changes, `ExecutionContext` serialization mechanisms, and how existing job/step executions are handled. Running a 6.x manager with a 5.x worker against the same metadata **should not be assumed to be a supported combination**.

### 8.2. Versions and Message Contracts

Transport configuration must ensure requests reach the right destination, execution identifiers are preserved, and messages carry enough data for the handler to resolve the step and context. If using JMS/AMQP:

- Verify serializers, headers, type mappings, and payloads across processes.
- For correlated reply/aggregation flows, preserve required headers per Spring Integration documentation.
- Check ack/requeue/dead-letter, redelivery, and behavior when the broker or worker disconnects.
- Avoid assuming broker **exactly-once** delivery implies business side effects are also once-only.

`RemoteStep` is a mechanism for delegating execution over messaging; it does not replace durable broker design and recovery policies when request delivery is interrupted.

### 8.3. State on Timeout and Restart

Suppose the manager sends a request, the worker receives it and writes partial results, but the manager times out because the connection dropped:

1. The manager may not know the worker's final outcome at timeout.
2. The worker may still be running or may have committed several chunks.
3. Resending requests or restarting must be based on actual metadata, not merely the exception at the manager.
4. Target data writes require business keys, transactions, and idempotency mechanisms if replay is possible.
5. On restart, inspect `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, and target data before deciding to re-run.

**A timeout is not equivalent to a successful cancellation.** Any mechanism for stopping workers must be verified against the API and signaling mechanism in that specific system.

### 8.4. Observing Real Bottlenecks

In large workloads, add dedicated metrics for:

| Measurement Point | Metric or Evidence |
| --- | --- |
| Request dispatch | Publish latency, failed/retried messages, broker backlog |
| Queuing at worker | Queue depth, time from send to receive |
| Step execution | `read/process/write` durations, throughput, CPU, memory |
| Metadata | `JobRepository` read/update latency, lock/connection waits |
| Completion | Status/exit code, polling latency, timeouts, errors |
| Correctness | Unique records, duplicates, lost records, retry/restart |

If only one very heavy remote step runs on one worker, adding dozens of idle workers will not automatically speed up the job. When the dataset can be divided into independent regions, consider partitioning to utilize multiple workers with separate `StepExecution`s.

## 9. Roadmap for Introducing RemoteStep into a Project

A safe process:

1. **Freeze baseline:** Record the running Spring Boot version (if any), Spring Batch Core/Integration, Spring Framework/Integration, JDK, and repository schema.
2. **Define the goal:** Do you need to move *one step* to a separate worker, split the dataset into *multiple partitions*, or send *chunks* for distributed processing?
3. **Select APIs by version:** 5.x uses appropriate remote partitioning/chunking; 6.x can use `RemoteStep` for whole-step remote execution.
4. **Design transport:** Request/reply channels, authentication, retry/redelivery, message durability, and queue limits.
5. **Design state:** Shared repository, stable worker step names, checkpoints, and restart rules.
6. **Measure on a representative dataset:** Compare throughput and latency; identify whether the bottleneck shifts from CPU/I/O to broker, network, or DB.
7. **Failure drills:** Kill a worker mid-chunk, disconnect the broker, trigger manager timeout, restart; compare output data by business key.

### Solution Selection Examples

A system has a job with `downloadStep`, `normalizeStep`, and `publishStep`. `normalizeStep` needs heavy libraries and can run on a dedicated machine; there is no need to split it into multiple partitions. If the platform already runs Spring Batch 6.x, `RemoteStep` is an option to delegate the entire `normalizeStep` to a worker.

Conversely, a job must process **50 million transactions** splittable by ID range, requiring 16 workers and per-range restartability. **Remote partitioning** fits the goal better; merely replacing it with one `RemoteStep` will not automatically create 16 partitions or provide per-region checkpoints.

## 10. Self-Check Questions

1. From which Spring Batch version was `RemoteStep` introduced, and in which artifact does it reside?
2. Why does adding `spring-batch-integration` 5.x not resolve `Cannot resolve symbol RemoteStep`?
3. When using `RemoteStep`, how does the manager determine the completion status of the remote execution?
4. Why is `RemoteStep` not equivalent to remote partitioning?
5. A system running Spring Batch 5.2 wants to process 100 million records across multiple machines: what distributed options are available?
6. When the manager times out while the worker may still be running, why should you not immediately resend the request without checking metadata and idempotency?
7. Before changing major versions, which dependencies and repository changes must be verified?

## 11. Version-Specific Reference Documentation

- [Spring Batch 6.0 — Scaling and Parallel Processing: Remote Step execution](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch 6 — RemoteStep Java API, `Since: 6.0.0`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html).
- [Spring Batch 6.0 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/6.0/spring-batch-integration/externalizing-execution.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 6.0 — What's New](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html).

**Remember:** `RemoteStep` is a specific API of **Spring Batch 6.0 and later**, located in `spring-batch-integration` and using messaging to delegate **an entire step execution** to a remote worker. In Spring Batch 5.x, use the remote partitioning/chunking mechanisms that actually exist in that version. Whichever approach you choose, keep dependencies consistent, partition data properly, protect `JobRepository`, drill retry/restart, and measure throughput against real resources.
