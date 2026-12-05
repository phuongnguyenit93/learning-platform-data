# Deploying Independent Manager and Worker for Remote Step in Spring Batch

## 1. Why Separate Into Two Applications?

Suppose an end-of-day job has three steps: validating data, rendering a large PDF report bundle, and publishing results. Report rendering needs high RAM, font packs, and specialized rendering libraries; the coordinator machine should not have to carry those heavy dependencies. In that case, you can run a **manager** to orchestrate the job and a **worker** to execute the report-rendering step on a dedicated container or machine.

This is the **Remote Step** model: the manager owns the job flow and sends **a step execution command**; the worker receives the command, looks up the exact `StepExecution` in metadata, and runs the `Step` logic. Unlike **remote partitioning**, one `RemoteStep` does not automatically split a dataset into N partitions when we increase worker pod replicas.

This lesson **"Deploying Independent Manager and Worker"** belongs to the **Remote Step** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module's goal is scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed patterns while identifying bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures based on actual resources.

After this lesson, you will be able to:

- Describe **process boundaries**, data, and responsibilities across manager, broker, worker, and `JobRepository`.
- Design two Spring Boot applications (or two profiles) that deploy, receive permissions, and scale independently.
- Configure `RemoteStep` on the manager and `StepExecutionRequestHandler` on the worker per **Spring Batch 6.x**.
- Distinguish **sending a request** from **monitoring completion via metadata polling**, avoiding unnecessary reply channel configurations.
- Design queues, DB connections, readiness, shutdown, versioning, retry/restart, and idempotency for container environments.
- Test worker, manager, and broker failures while measuring concurrency limits against real resources.

**Version:** The `RemoteStep` API was introduced in **Spring Batch 6.0**. The Java examples below use **6.x** configuration. If your system runs Spring Batch 5.x, simply changing imports will not make `RemoteStep` work; consider remote partitioning and the APIs for that version.

## 2. Topology: Who Owns What?

~~~mermaid
flowchart LR
    O[Scheduler / CLI / Job Operator] --> M[Manager service<br/>Job + RemoteStep]
    M -->|StepExecutionRequest| Q[(Durable request queue)]
    Q -->|Consumer / adapter| H[Worker service<br/>StepExecutionRequestHandler]
    H --> S[Worker Step<br/>reader / tasklet / writer]
    S --> D[(Business DB / object storage)]
    M <-->|Create execution, polling| R[(Shared JobRepository)]
    H <-->|Look up execution| R
    S <-->|Status + checkpoint| R
    M --> N[Next step in Job flow]
~~~

| Component | Primary Responsibility | What Not to Do |
|---|---|---|
| **Manager service** | Runs `Job`, builds job flow, creates metadata, sends remote requests, waits, and decides next steps | Do not render reports itself or store worker execution state in RAM variables |
| **Broker/transport** | Delivers `StepExecutionRequest` to the right worker group; supports durability, ACK/redelivery, and observability | Never treat a message ACK as proof of business success |
| **Worker service** | Receives requests, looks up `StepExecution`, locates `Step` bean, executes business logic | Never launch an entire new job for each message |
| **`JobRepository`** | Stores `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, and checkpoint state | Not a complete distributed lock/idempotency mechanism for external systems |
| **Business storage** | Stores input snapshots, report files, business status, outbox | Do not rely on ephemeral filesystems inside manager/worker pods |
| **Observability** | Logs/metrics/traces per execution and worker instance | Never log secrets or sensitive `ExecutionContext` contents |

**A mandatory rule:** manager and worker must access **the same Spring Batch metadata store** with compatible schemas and configurations. Two applications with the same `Job` name but each pointing to a separate `JobRepository` do **not** form a working remote step.

## 3. Execution Lifecycle When Manager and Worker Run in Separate Processes

~~~mermaid
sequenceDiagram
    participant S as Scheduler
    participant M as Manager / RemoteStep
    participant R as Shared JobRepository
    participant Q as Request queue
    participant W as Worker / Handler
    participant D as Business storage
    S->>M: Launch Job with identifying JobParameters
    M->>R: Create JobExecution / StepExecution
    M->>Q: Send StepExecutionRequest(stepName, stepExecutionId)
    Q->>W: Deliver request
    W->>R: Load StepExecution + ExecutionContext
    W->>W: StepLocator locates worker Step
    W->>D: Execute business logic
    W->>R: Commit checkpoint, update StepExecution
    loop Per polling interval
        M->>R: Read StepExecution status
        R-->>M: STARTED / COMPLETED / FAILED ...
    end
    M->>M: Advance to next step or fail
~~~

In **Spring Batch 6.x**, `StepExecutionRequest` uses `stepName` and `stepExecutionId` to identify the work. The manager creates `StepExecution` and sends the identifier; the worker does not need all input data shipped in the message. The worker retrieves metadata and fetches business data from sources it has permission to access.

`StepExecutionRequestHandler` invokes the worker `Step` registered via `StepLocator`, while `RemoteStep` on the manager **polls `JobRepository`** to know when the step finishes. The handler can return `StepExecution` to the Spring Integration flow, but **`RemoteStep` does not require a dedicated reply queue** unlike remote partitioning setups that use reply aggregation.

Clear naming:

~~~text
Job:              dailyReportJob
Logical step:     renderReportRemotely    (manager)
Remote step name: renderReportWorker      (worker)
Request queue:    batch.remote.render.requests
Business key:     reportKey = reports/2026-11-26/v1
~~~

The name `renderReportWorker` in the request must match the exact `Step` bean resolvable by the worker's `StepLocator`. Broker queue names and business keys are application configuration contracts, not defaults generated by Spring Batch.

## 4. Two Packaging Approaches for Independent Deployment

### Option A: Two Applications and Two Images

~~~text
manager-application
  ManagerMain
  Job flow / RemoteStep / JobOperator or launch adapter
  Spring Integration outbound adapter
  JobRepository / observability

worker-application
  WorkerMain
  StepExecutionRequestHandler + StepLocator
  Worker Step + reader / processor / writer
  Spring Integration inbound adapter
  JobRepository / business datasource / observability

shared-contract
  Step names, queue names, event/request schemas, version compatibility
  Shared business models only when genuinely needed
~~~

**Pros:** isolated permissions, lean worker images tailored to specialized resources, independent releases/scaling. **Trade-off:** requires tight version and protocol compatibility management across both apps; never copy all manager code into the worker just to reuse a few classes.

### Option B: Same Image, Two Profiles/Roles

~~~text
batch-app.jar
  --spring.profiles.active=manager
  --spring.profiles.active=worker
~~~

This simplifies dependency synchronization and config reuse. However, each role must **enable only its own beans**: the manager must not consume requests; the worker must not run job orchestration. Sharing an image also forces the worker to carry manager dependencies (or vice versa), potentially bloating image size and permission scope.

| Criterion | Two images | One image, two roles |
|---|---|---|
| Build and release | Decoupled; requires compatibility matrix | Simpler, though both roles often deploy together |
| IAM/DB permissions | Easy isolation per application | Still requires per-runtime service account/secret isolation |
| Native/renderer dependencies | Present only on worker | Shared image may bloat |
| Version drift | Requires strict management | Lower if running same image digest |
| Worker scaling | Scale separate deployment | Still scale worker-profile deployment separately |

This lesson uses **two distinct deployment roles**; depending on your organization, you can build two images or use one image with profiles.

## 5. Dependencies, Metadata, and Integration Contract

Both applications should use **the same compatible Spring Batch/Spring Integration set**, managed through Spring Boot's BOM/dependency management. The manager needs `RemoteStep` and outbound messaging; the worker needs `StepExecutionRequestHandler`, `Step` beans, and inbound messaging. Both need matching `JobRepository` and transaction configurations.

Components to plan for:

- Version-matched Spring Batch core + Spring Batch Integration.
- Spring Integration core and broker adapters (e.g., JMS/AMQP) plus message converters.
- JDBC drivers and Spring Batch metadata schemas managed via migrations.
- Transaction manager for the worker step and bounded connection pools.
- Logging/Micrometer/tracing and role-specific health checks.
- Secrets/identities, TLS, network policies, and broker/database read/write permissions.

### Shared `JobRepository` Must Be Consistent

Suppose the metadata DB has the logical endpoint `batch-meta-db`. Both applications may maintain **separate connection pools**, yet both must point to **the same database/schema** and configure the same table prefix when using a JDBC repository.

~~~text
Manager Hikari pool ---\
                        +--> batch-meta-db / Spring Batch metadata tables
Worker Hikari pool  ----/

Worker business pool ----> business-db / report data
~~~

You can separate the metadata DB and business DB to isolate load, provided you understand transaction boundaries: committing business side effects and updating metadata may not happen atomically across every integration.

Do not let workers auto-recreate metadata schemas on startup. Schema migrations should run via a controlled operational process before deployment, and workers must be compatible with the new schema. Avoid running two major versions concurrently when metadata/requests are incompatible.

### Contract to Lock Down Between Teams

| Contract | Example | Mandatory Check |
|---|---|---|
| Worker step name | `renderReportWorker` | Bean name/Step name matches request |
| Request DTO/version | Spring Batch 6.x `StepExecutionRequest` | Serializer/deserializer share contract |
| Broker destination | `batch.remote.render.requests` | Publisher and consumer use same address/tenant |
| Metadata DB | `batch-meta-db` | Same schema, permissions, and version |
| Identifying parameters | `reportKey`, `businessDate` | Pins `JobInstance` on restart |
| Business input | URI or snapshot key | Worker has access and input is immutable |
| Output semantics | Upsert/outbox/object version | Retries cause no duplicate effects |
| Timeout policy | Send timeout, poll interval, step deadline | Long enough for step, with progress alerts |

## 6. Manager: Defining `RemoteStep` in Spring Batch 6.x

The example below focuses on **manager wiring**; it does not auto-run jobs without a scheduler/launcher invoking them. It uses `RemoteStep`, `MessagingTemplate`, and an outbound `MessageChannel`. Illustrative timeout numbers must be tuned to SLA; verify exact units and defaults for your patch version.

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.remote.RemoteStep;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.core.MessagingTemplate;
import org.springframework.messaging.MessageChannel;

@Configuration
public class ManagerRemoteJobConfiguration {

    @Bean("managerOutboundRequests")
    public MessageChannel managerOutboundRequests() {
        return new DirectChannel();
    }

    @Bean
    public Step renderReportRemotely(
            JobRepository jobRepository,
            MessagingTemplate messagingTemplate,
            @Qualifier("managerOutboundRequests")
            MessageChannel outboundRequests) {

        RemoteStep remote = new RemoteStep(
                "renderReportRemotely",
                "renderReportWorker",
                jobRepository,
                messagingTemplate
        );
        remote.setMessageChannel(outboundRequests);
        remote.setPollInterval(5_000L);
        remote.setTimeout(1_800_000L);
        return remote;
    }

    @Bean
    public Job dailyReportJob(
            JobRepository jobRepository,
            @Qualifier("renderReportRemotely") Step remoteStep) {
        return new JobBuilder("dailyReportJob", jobRepository)
                .start(remoteStep)
                .build();
    }
}
~~~

**Easily missed detail:** `DirectChannel` is only a channel inside **the manager JVM**. An **outbound adapter** must subscribe to the channel and publish to the broker. Without it, messages never leave for the worker. `MessagingTemplate` must also be configured to send to the right channel; `RemoteStep` does not open a TCP connection to the broker just from declaring the beans above.

A minimal outbound flow configuration with JMS (a **building block** paired with the beans above):

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
import org.springframework.messaging.MessageChannel;

@Bean
public IntegrationFlow publishRemoteRequests(
        ConnectionFactory jmsConnectionFactory,
        @Qualifier("managerOutboundRequests")
        MessageChannel requests) {
    return IntegrationFlow.from(requests)
            .handle(Jms.outboundAdapter(jmsConnectionFactory)
                    .destination("batch.remote.render.requests"))
            .get();
}
~~~

In a real application, configure broker URLs, credentials/TLS, message converters/serializers, delivery modes, send timeouts, error channels, and queue lifecycle. The example's `ConnectionFactory` is **JMS**; if using RabbitMQ AMQP, replace the adapter with the corresponding AMQP adapter rather than just renaming classes.

### Who Actually Launches the Job?

`@Bean Job` only **defines the job**, not a launch invocation. The manager deployment needs an active trigger:

~~~text
Scheduler/CronJob/API
  -> passes businessDate, reportKey, and identifying JobParameters
  -> JobOperator / launch service (depending on version)
  -> executes dailyReportJob
  -> records jobExecutionId and final outcome
~~~

If using Spring Boot auto-launch, understand how job parameters map from arguments, which job is selected, and container exit codes. When using an explicit `ApplicationRunner`/launcher service, usually **disable auto-launch** to avoid running the same job twice. Never assume a command-line property like `--app.report-key=...` automatically becomes a Spring Batch `JobParameter`; the application must map it explicitly.

## 7. Worker: Handler, `StepLocator`, and Execution `Step`

The worker does not need to define the manager's `dailyReportJob`. It needs a properly named **`Step` bean** and a **message endpoint** to invoke that step upon receiving requests.

### 7.1. Registering the Handler via the 6.x API

~~~java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkerRequestHandlerConfiguration {

    @Bean
    public StepLocator workerStepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    public StepExecutionRequestHandler workerRequestHandler(
            JobRepository jobRepository, StepLocator workerStepLocator) {

        StepExecutionRequestHandler handler =
                new StepExecutionRequestHandler();
        handler.setJobRepository(jobRepository);
        handler.setStepLocator(workerStepLocator);
        return handler;
    }
}
~~~

`StepLocator` looks up a `Step` bean registered on the worker. The name in the request must be `renderReportWorker`. Never allow arbitrary messages to target and invoke arbitrary beans: restrict the step registry, broker ACLs, and which callers can publish to the queue.

**Important difference:** `StepExecutionRequestHandler` in Spring Batch **5.x** is typically configured with `setJobExplorer(...)` and requests carry more IDs; in **6.x**, it uses `setJobRepository(...)`. Never mix classes/serialized requests across the two major versions. Worker and manager need a compatible protocol + metadata schema.

### 7.2. Wiring the Inbound Adapter to the Handler

JMS inbound flow example placed on the worker (does not run on the manager):

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;

@Bean
public IntegrationFlow remoteStepInboundFlow(
        ConnectionFactory jmsConnectionFactory,
        StepExecutionRequestHandler workerRequestHandler) {

    return IntegrationFlow
            .from(Jms.messageDrivenChannelAdapter(jmsConnectionFactory)
                    .destination("batch.remote.render.requests"))
            .handle(workerRequestHandler, "handle")
            .get();
}
~~~

This flow illustrates **the handler invocation path**. The listener adapter/container needs converters configured to decode `StepExecutionRequest` payloads properly, along with appropriate ACK/redelivery policies and concurrency. Do not send arbitrary Java objects across a broker without aligning security, serialization, and compatibility. Undeserializable messages must route to observable error handling/DLQ rather than looping infinitely and clogging the queue.

**`RemoteStep` uses repository polling:** the result returned from `handle(...)` does not necessarily need to be sent as a reply message. If you accidentally adopt a remote partitioning sample with reply aggregation, verify the manager contract before creating an unconsumed reply queue.

### 7.3. Real Worker Step: Business Logic and Idempotency

Tasklet example invoking a report-rendering service. `ReportRenderer` is an application interface to implement; file/object storage output side effects **do not** become atomic merely because the tasklet runs inside a Spring transaction:

~~~java
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.infrastructure.repeat.RepeatStatus;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

interface ReportRenderer {
    // Must use reportKey as idempotency key / stable output name.
    void render(String reportKey) throws Exception;
}

@Configuration
public class WorkerReportBusinessConfiguration {

    @Bean("renderReportWorker")
    public Step renderReportWorker(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ReportRenderer renderer) {

        return new StepBuilder("renderReportWorker", jobRepository)
                .tasklet((contribution, chunkContext) -> {
                    Object key = chunkContext.getStepContext()
                            .getJobParameters().get("reportKey");

                    if (!(key instanceof String reportKey)
                            || reportKey.isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing job parameter: reportKey");
                    }

                    renderer.render(reportKey);
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }
}
~~~

`ReportRenderer` is an illustrative application interface that **must have an implementation registered as a Spring bean**; it is not a built-in Spring Batch class. In production, `render` should write outputs using an **immutable key** (such as a report-versioned object key), use status records or an outbox, reconcile after crashes, and never emit the same report twice unintentionally.

If the worker processes many rows/chunks instead of a tasklet, use a chunk-oriented `Step`. Cursor-based readers need `ItemStream` lifecycle, immutable snapshots, and checkpoints; for per-execution state, consider `@StepScope`. Never store a mutable `currentReportKey` field on a singleton service and overwrite it per message.

## 8. Input/Output Data Contract Between Both Applications

Remote step **does not ship all input data** from manager to worker. Requests should remain lightweight coordination info, while business inputs come from `JobParameters`, `ExecutionContext`, or snapshots/manifests accessible to the worker.

Example:

~~~text
JobParameters:
  reportKey      = "reports/2026-11-26/v1"
  businessDate   = "2026-11-26"

Business storage:
  snapshot: "orders/2026-11-26/v1"
  output:   "reports/2026-11-26/v1.pdf"

Transport:
  stepName        = "renderReportWorker"
  stepExecutionId = <ID assigned by JobRepository>
~~~

If the worker runs in another container, `/tmp/report.csv` on the manager **will not** appear on the worker. Use a shared volume with consistent mounts or versioned/keyed object storage. Never store long-lived token URLs or raw sensitive data inside metadata/logs.

### Using Contexts by Source

| Source | Purpose | Example |
|---|---|---|
| `JobParameters` | Inputs provided by scheduler, with identifying values to pin job instance | `reportKey`, `businessDate` |
| `JobExecutionContext` | Info prepared by an earlier step for subsequent steps in one job execution | `snapshotVersion`, `manifestKey` |
| `StepExecutionContext` | Checkpoints/state private to the worker step | Read position, file offset, progress |
| Business DB/object store | Large datasets and durable outputs | Input snapshots, summary tables, PDFs |

An earlier step writing a key into **its own step context** does not automatically make it visible to a different worker step. To pass results between steps, promote keys to the job context or use a durable manifest with clear ordering. In distributed environments, never use an in-memory singleton/`ThreadLocal` on the manager to "pass" data to workers.

## 9. Separated Runtime Configurations

Both applications require **role-specific property groups**, even though values such as the metadata DB and queue destination must align logically:

~~~yaml
# application-manager.yml — illustrative, does not auto-create broker adapters
spring:
  batch:
    job:
      enabled: false

app:
  batch:
    role: manager
    requestDestination: batch.remote.render.requests
    remoteStep:
      pollIntervalMs: 5000
      timeoutMs: 1800000
~~~

~~~yaml
# application-worker.yml — illustrative, does not auto-create listeners
spring:
  batch:
    job:
      enabled: false

app:
  batch:
    role: worker
    requestDestination: batch.remote.render.requests
    consumerConcurrency: 1
    shutdownDrainSeconds: 120
~~~

`app.batch.*` keys are **custom application properties**: they must be bound to configuration beans implemented by the application. They do not automatically configure `RemoteStep`, JMS listeners, or Kubernetes resources. `spring.batch.job.enabled=false` is used when the app launches jobs explicitly and must not auto-run at startup; for a message-driven worker service, this is usually appropriate.

Keep the manager timeout long enough for valid steps to finish, yet bounded so stuck executions are detected. Polling too often adds load to the metadata DB; polling too rarely delays completion detection. Broker send timeouts and job/worker execution deadlines should be designed **separately** rather than applying one number to every layer.

## 10. Kubernetes Deployment Example

On Kubernetes, the **manager** is typically a `Job` created by a scheduler/orchestrator, while the **worker** is an always-ready `Deployment` waiting for requests. The manifests below illustrate only topology and resource limits; organizations must add real images, secrets, config maps, service accounts, network policies, and job launch mechanics.

### 10.1. Manager as a Kubernetes Job

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: report-manager-20261126
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      serviceAccountName: batch-manager
      containers:
        - name: manager
          image: registry.example.invalid/batch-manager:6x-example
          args:
            - "--spring.profiles.active=manager"
            - "--app.batch.report-key=reports/2026-11-26/v1"
          envFrom:
            - secretRef:
                name: batch-manager-runtime
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

**Important:** A Kubernetes `Job` does not automatically know which `JobOperator`/launcher to call; the Java manager application must have an **intentional job-launch path**, mapping `app.batch.report-key` to proper `JobParameters` and returning meaningful exit codes. Setting `backoffLimit: 0` in the sample prevents Kubernetes from blindly restarting the manager before reconciling old workers; this is a **sample choice**, not a universal rule for every SLA.

### 10.2. Worker as a Kubernetes Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      serviceAccountName: batch-worker
      terminationGracePeriodSeconds: 150
      containers:
        - name: worker
          image: registry.example.invalid/batch-worker:6x-example
          args:
            - "--spring.profiles.active=worker"
          envFrom:
            - secretRef:
                name: batch-worker-runtime
          resources:
            requests:
              cpu: "1"
              memory: "2Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
~~~

A `Deployment` with 2 replicas runs 2 worker processes; it does **not** run a single `RemoteStep` twice in parallel. One request is normally consumed by one consumer; the other replica adds capacity for other requests/jobs or aids recovery if the first consumer stops. The broker needs proper single-consumer delivery and safe redelivery handling.

**Never increase `replicas` and assume throughput of a single step rises.** If the goal is distributing one large dataset across multiple concurrent workers, use **remote partitioning** or another data-splitting pattern, not a single remote step with extra idle pods.

### 10.3. Startup, Readiness, Liveness, and Graceful Shutdown

A worker should only report **ready** when it can safely accept work (broker connected, metadata DB reachable, essential dependencies initialized). Overly aggressive liveness checks can kill a process mid-tasklet during heavy work. Configure:

1. Startup probes or warmup if initializing rendering libraries is slow.
2. Readiness reflecting ability to **accept new requests**, not "finished a job".
3. Liveness only detecting genuinely wedged processes, avoiding killing workers over transient slow queries.
4. On `SIGTERM`: stop consumers from taking new work, wait for current executions up to a deadline, close transactions/adapters.
5. If unable to finish within `terminationGracePeriodSeconds`, rely on checkpoints, metadata status, and idempotency to recover.

A worker killed between writing a file and updating metadata can still leave output behind while the broker redelivers the request. No readiness/liveness probe replaces idempotency design.

## 11. Security: Role-Based Permissions

Separating manager and worker pays off when infrastructure permissions are separated too:

| Resource | Manager | Worker |
|---|---|---|
| `JobRepository` metadata | Access via repository API to create jobs/steps, poll, and update lifecycle | Access repository to look up executions and write status/checkpoints |
| Request queue | Publish | Consume; no publish permission unless required by contract |
| Business DB | Only permissions for steps the manager genuinely owns | Read/write access only to tables needed by the worker step |
| Object storage | Possibly read-only for manifests/metadata | Read input snapshots, write outputs under allowed prefixes |
| Secrets/credentials | Manager-specific secrets | Worker-specific secrets |
| Logs/metrics | Observe job flow, sends, polling | Observe handler, step, and business processing |

Use TLS and authentication for DB/broker, separate service accounts, Kubernetes `NetworkPolicy`, and **least privilege**. Never hardcode passwords or tokenized connection strings in images, checked-in YAML, `JobParameters`, or `ExecutionContext`. Guard queue publishing: an actor able to inject arbitrary `StepExecutionRequest`s can trigger unintended steps on workers.

When multiple job groups share queues, enforce routing/tenant isolation, ACLs, versioned destinations, and correlation tracking. Never allow staging requests to be consumed by production workers.

## 12. Retry, Redelivery, Restart, and Transaction Boundaries

Manager, broker, worker, metadata DB, and business storage typically **do not participate in one distributed transaction**. Thus, "message ACKed once" never equals "business operation executed exactly once".

| Failure | Possible State | Safe Mitigation |
|---|---|---|
| Manager sends request but broker has transient error | Execution exists in metadata, worker never received it | Inspect send errors, queue, and status before retrying |
| Worker dies before running step | Request may be pending or awaiting redelivery | Another consumer picks it up per broker config; never create new job instances carelessly |
| Worker dies after committing several chunks | Metadata holds per-chunk checkpoints | Restart exact execution/job instance, keeping input immutable |
| Worker writes output successfully but loses ACK | Broker may redeliver request | Idempotent output and metadata check before re-executing |
| Manager times out while worker still runs | Manager missed completion, worker still writing | Never manually re-dispatch same execution until old worker is confirmed stopped |
| Broker reply does not exist | `RemoteStep` can still finish via repository polling | Do not add a reply queue just because a remote partitioning example had one |
| Metadata DB temporarily unreachable | Worker cannot write checkpoints/status, manager polling errors | Bounded retries; prevent duplicate writes in business store |
| Rolling worker upgrade mid-job | Incompatible serializers/APIs/step behavior | Pin images, drain requests, and verify schema contracts |

### Restarting the Exact `JobInstance`

`JobInstance` is identified by job name and identifying `JobParameters`. When a job fails, restart with the **same identifying parameters** if you want Spring Batch to reuse prior metadata. Adding a fresh `run.id` creates a new job instance, causing workers to reprocess from scratch.

For a PDF-generating tasklet, the tasklet itself does not necessarily have chunk checkpoints; design the workflow like:

~~~text
immutable reportKey
  -> check existing output by reportKey/version
  -> write temporary (staging) file or uniquely keyed object
  -> confirm durable result
  -> publish status/metadata idempotently
~~~

If valid output with matching checksum/version already exists, the worker can return success per business rules instead of generating a second report. If events must be emitted, consider a **transactional outbox** and idempotency keys on downstream consumers.

### Duplicate Delivery Does Not Mean Two Workers Can Run Safely in Parallel

A broker may deliver a message to one consumer at a time, yet when ACKs are delayed or connections drop, the old worker **may still be running** while the broker redelivers the message to another worker. `StepExecution` metadata helps track status, but cannot by itself guarantee external side effects happen once. Never rely on in-JVM `synchronized` locks to coordinate pods.

Use a synchronization strategy matched to business needs: idempotent writers, unique keys, leases/fencing tokens where needed, transactions/outboxes, and runbooks that re-dispatch only after verifying actual state.

## 13. Thread Safety and Sizing When Deploying Multiple Workers

A worker application may receive multiple messages, but **do not default to executing multiple `StepExecution`s concurrently on the same `Step` bean**. Stateful `Step`s and readers/writers have lifecycles; mutable singletons can cause executions to corrupt one another. Initially, **one active execution per worker process** is an easier ceiling to verify; raise concurrency only after isolation and testing prove it safe.

| Pattern | Active Ceiling | What to Watch |
|---|---|---|
| One `RemoteStep`, two idle worker pods | Usually one execution per remote step invocation | Two pods do not split one step automatically |
| Ten concurrent jobs, five worker pods with one consumer each | Up to roughly five worker requests running | Queue wait, worker memory, and metadata polling |
| Remote partitioning with 30 partitions, five pods with two safe concurrent executions each | Scheduling ceiling up to 10 partitions | Partition skew, resource pools, and thread safety |
| Running one worker with stronger CPU | A step may speed up if CPU-bound | Do not expect speedups if DB/I/O-bound |

If `N` worker pods each have `C` consumers running safely concurrently, theoretical capacity is `N × C` requests; actual throughput remains bounded by active jobs/partitions and resource pools.

A rough estimate of cluster-wide JDBC connection capacity:

\[
\mathrm{ConnectionBudget} \approx
N_{\mathrm{workerPods}}\times P_{\mathrm{workerPool}}
+P_{\mathrm{managerPool}}+P_{\mathrm{otherServices}}
\]

This is **possible open connections**, not a claim that all are active. Measure active/pending/idle counts, query latency, lock wait, and the DB's `max_connections` limit. Too-frequent `RemoteStep` manager metadata polling can also inflate query load, especially with hundreds of concurrent jobs.

### When Should You Not Split Processes?

If a step is small and takes a few seconds, broker/network/startup/polling overhead can exceed any benefit. If the DB is already saturated, moving a step to another worker adds zero IOPS. If a large dataset splits independently, **remote partitioning** may fit better than spinning up multiple workers for a single `RemoteStep`.

## 14. Logging, Metrics, and Alerts

The hardest aspect of a remote step is logs split across at least two processes. Attach correlation fields on both manager and worker:

~~~text
jobName
jobExecutionId
stepExecutionId
logicalStepName
workerStepName
workerInstanceId
requestMessageId / correlationId
businessKeyHash or sanitized reportKey
~~~

| Layer | Required Metrics | Warning Signs |
|---|---|---|
| Manager | Job/step duration, request send failures, poll count/latency, timeouts | Step never finishes despite healthy workers |
| Broker | Queue depth, oldest message age, unacked/redelivered, DLQ, consumer count | Stuck requests, dropped consumers, or poison messages |
| Worker handler | Request count, conversion errors, `StepLocator` misses, handler duration | Mismatched step names/DTO schemas |
| Worker business step | `BatchStatus`, `ExitStatus`, checkpoint age, read/write/rollback, output bytes | Business errors, OOM, or unreconciled side effects |
| Metadata DB | Query latency, pool pending, lock wait, connection usage | Polling/commits becoming a bottleneck |
| Kubernetes | Pod restarts/`OOMKilled`, CPU throttling, heap/GC, terminations | Workers killed by resource limits or health checks |

For steps lasting tens of minutes, maintain **business-layer progress heartbeats or appropriate metrics**, rather than manually updating Spring Batch metadata via raw SQL just for heartbeats. Use controlled listeners/metrics and avoid hammering `JobRepository` with overly frequent writes.

### Read-Only Diagnostic Query

When using the default JDBC schema (adjust if using a custom table prefix), a query like this correlates executions:

~~~sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

Match table/column names to your actual schema version. Queries are for **read-only diagnosis**; never manually edit `STATUS` or `EXIT_CODE` via SQL to "rescue" a job, as that can desynchronize metadata from a running worker.

## 15. Deployment and Recovery Runbook

### Deploying a New Version

1. **Lock version contract:** Spring Batch, Spring Integration, serializers, queues, worker step names, and metadata schema.
2. **Controlled migrations:** back up and apply compatible schema migrations before booting new versions.
3. **Verify infrastructure:** broker destinations/ACLs, TLS, DB pools, storage permissions, and per-role secrets.
4. **Start workers first:** workers must be ready to consume messages with `StepLocator` registering `renderReportWorker`.
5. **Smoke test:** launch a test job with an immutable `reportKey` and small output; verify request reaches worker, metadata transitions, and output is accurate.
6. **Enable production scheduler:** record `jobExecutionId` and manager/worker image versions.
7. **Monitor during rollout:** queue age, handler errors, metadata polling, memory, and outputs.
8. **Drain before upgrades:** stop publishing new jobs if needed, pause request intake, wait for executions to finish or follow restart plans.

### When the Manager Times Out

1. Identify `jobExecutionId`/`stepExecutionId` and worker step name.
2. Check metadata in `JobRepository`: `STARTED`, `COMPLETED`, `FAILED`, or another status? When was it last updated?
3. Inspect the queue: pending requests, unacked messages, redeliveries, or DLQ; check adapter send/receive health.
4. Check worker logs by `stepExecutionId`. Is the worker still running or was it killed?
5. If the worker is **still running**, do not manually re-dispatch the same execution. If the worker died, inspect side effects and checkpoints before restarting.
6. Use the same identifying `JobParameters` and immutable inputs for a lifecycle-compliant restart.
7. Once finished, reconcile output/`reportKey`, database/outbox, and downstream notifications.

### When the Worker Cannot Find the Step

Verify the request has `stepName=renderReportWorker`, the worker registers the `Step` bean in `StepLocator`, and the worker profile is active. If APIs/versions/serializers mismatch, do not requeue infinitely; route to an alerted DLQ and fix deployment/config.

### When Increasing Replicas Does Not Speed Up the Job

Ask first: "How many **independent remote step executions** actually need to run?" If only one, extra replicas cannot split the work. If many parallel jobs run, inspect queue pending depth, consumer count, CPU, JDBC pool pending, and business I/O. If the workload splits by ID/file/tenant, evaluate remote partitioning instead of cranking consumer concurrency on one stateful step.

## 16. Pre-Production Test Matrix

| Test | Action | Pass Criteria |
|---|---|---|
| Happy path | Manager launches, worker receives request and produces output | `StepExecution` completes successfully, exactly one valid report version exists |
| Worker unavailable | Launch while worker scaled to 0 | Message sits in queue per policy; clear timeout/alerting |
| Wrong `stepName` | Send request to worker lacking matching bean | Error recorded clearly, no fallback wrong step runs |
| Different metadata DBs | Point worker to wrong schema | Test fails explicitly, no spurious execution created |
| Duplicate request | Resend same request after commit | No duplicate side effects; metadata and output stay consistent |
| Worker crash | Kill process mid-render | Recoverable per runbook, staging output never published prematurely |
| Manager crash | Stop manager while worker executes | Two managers never coordinate same execution upon restart |
| Broker disconnect | Briefly drop connection, allow adapter reconnect | Bounded retry/redelivery, no lost trace |
| Rolling upgrade | Run worker with different version/serializer | Pin/compatibility strategy works; no mis-deserialization |
| Resource exhaustion | Shrink DB pool, CPU, or RAM in test | Clear alerts and failure modes, no silent data corruption |
| Restart | Restart with same identifying params and immutable snapshot | No duplicate report created, metadata matches job instance |

Test these scenarios using **two real JVMs/containers**, a real message broker, and a real metadata database in a test environment. A unit test invoking `handler.handle(request)` directly cannot reproduce ACKs, redeliveries, worker `SIGTERM`, or manager polling timeouts.

## 17. Operations Checklist

- [ ] Manager and worker can deploy/scale independently and enable only role-appropriate beans.
- [ ] `RemoteStep` uses Spring Batch 6.x; manager targets the exact worker step name.
- [ ] `StepExecutionRequestHandler` has valid `JobRepository` and `StepLocator`.
- [ ] Outbound/inbound adapters connect to the matching request queue; converters and serializers are compatible.
- [ ] Both roles share **the same metadata DB/schema** with matching migrations/versions.
- [ ] Worker reads snapshots/files and writes outputs without relying on manager ephemeral filesystems.
- [ ] Job launch trigger is explicit; jobs do not accidentally double-launch on startup.
- [ ] Manager uses appropriate polling/timeouts and alerts on stalled jobs.
- [ ] Worker drains requests before shutdown; pod restarts preserve correctness.
- [ ] Outputs carry idempotency keys/versions with reconciliation plans for broker redelivery.
- [ ] Concurrency and connection pools are capped to cluster-wide resource budgets.
- [ ] Service accounts, broker ACLs, TLS, secrets, and network policies are separated by role.
- [ ] Logs/metrics track job/step executions and worker instances without leaking sensitive data.
- [ ] Tested worker crashes, manager crashes, broker loss, and mid-job restarts.

## 18. Hands-On Exercises

### Exercise 1 — Splitting the Application by Role

Sketch two applications: `report-manager` and `report-worker`. Specify which beans live on the manager (`Job`, `RemoteStep`, outbound adapter) and which live on the worker (`StepExecutionRequestHandler`, `StepLocator`, `renderReportWorker`, inbound adapter). Highlight configuration info both sides must share.

### Exercise 2 — Wiring Broker and Metadata

Use one request destination `batch.remote.render.requests` and one metadata database. Verify the manager emits requests, the worker finds `StepExecution` and updates status, and the manager detects completion via polling. Try pointing the worker to a separate metadata DB and explain the failure.

### Exercise 3 — Separating Deployments on Kubernetes

Starting from the two illustrative manifests, add service accounts, secrets, TLS, resource quotas, and appropriate readiness/liveness probes. Deploy 1 manager + 2 worker pods. Explain why two worker pods do not mean one report gets rendered twice in parallel.

### Exercise 4 — Lost ACK After Report Export

Let the worker finish exporting a file, then kill the process before ACKing. Observe message redelivery and design `ReportRenderer` using `reportKey` as an idempotency key. Explain how to handle staging outputs, already-existing outputs, and downstream report publication.

### Exercise 5 — Measuring Resource Limits

Run the same snapshot across three topologies: local step, `RemoteStep` with one worker pod, and `RemoteStep` with multiple replicas serving multiple concurrent jobs. Measure manager duration, worker duration, queue wait, metadata polling, CPU/RAM, and DB pool pending counts. Identify distribution overhead and when to switch to remote partitioning.

**Self-check:** Why do manager and worker need the same `JobRepository`? Why is an outbound `DirectChannel` insufficient to send requests to another service? By what mechanism does `RemoteStep` know the worker finished? When the manager times out, why must you not resend blindly? What risk arises if a worker is killed after writing output but before ACKing? When does scaling worker replicas help, and when must you switch to partitioning?

## 19. References

- [Spring Batch 6.0 — Scaling and Parallel Processing: Remote Step execution](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch API — RemoteStep](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/remote/RemoteStep.html).
- [Spring Batch API — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html).
- [Spring Batch API — StepExecutionRequest](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/partition/StepExecutionRequest.html).
- [Spring Batch — TaskletStep](https://docs.spring.io/spring-batch/reference/6.0/step/tasklet.html).

## 20. Conclusion

Deploying **independent manager and worker** processes with Remote Step lets Spring Batch orchestrate a job in one process while executing heavy steps in another. A sound design requires **explicit request transport, accurately named worker `Step`s, a shared `JobRepository`, controlled startup/shutdown, and consistent version contracts**. `RemoteStep` in Spring Batch 6.x tracks results via metadata polling; it does not split one step into multiple partitions just because the worker `Deployment` has multiple replicas.

In production, success is not merely getting requests to workers. Ensure **restarts never cause duplicate side effects, inputs/outputs carry immutable identifiers, security is role-isolated, the system survives worker/manager crashes, and bottlenecks are measured across CPU, DB, broker, and real resources**. When a dataset must be split into slices for parallel processing, treat remote partitioning as a distinct architectural choice rather than a replica-count setting on Remote Step.
