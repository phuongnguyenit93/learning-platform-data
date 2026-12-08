# SchedulerX and Distributed Scheduled Task Processing

## 1. Problem: Cron Runs Three Times When an Application Has Three Replicas

An e-commerce platform deploys **Spring Boot/Spring Cloud Alibaba** on **Alibaba Cloud Container Service for Kubernetes (ACK)**. Order data resides in **ApsaraDB RDS MySQL**, images and reports in **Object Storage Service (OSS)**; certain events go to **EventBridge/Function Compute**, while services register and discover via **Nacos** and are monitored through observability tools. Every night, it must:

- Compute revenue for the **prior business day** and reconcile against source records.
- Scan expired orders and transition states or emit events.
- Send payment reminder notifications with rate limiting to avoid overloading downstream systems.
- Split 2 million customers into parallel work units.
- Record execution history, retry when a Pod dies, and alert if report generation misses its window.

If you place `@Scheduled(cron = "0 0 2 * * ?")` inside every Pod while ACK runs **three replicas**, Spring initializes **three local schedulers**, executing the same business job three times. If the running Pod is reclaimed, a long batch stops halfway with no central control plane tracking what finished. Adding host-level cron on ECS VMs worsens the problem under auto scaling.

**SchedulerX 2.0** is a distributed task orchestration service inside Alibaba Cloud **Microservices Engine (MSE)**. SchedulerX uses a **server–agent** architecture: the server manages schedules, dispatch, and state; the **agent** runs inside application processes or workers to execute logic. Depending on **execution mode**, a job targets **one worker**, **all workers**, or **partitioned subtasks**. However, SchedulerX **does not guarantee exactly-once business effects** across retries and failovers—idempotency remains the application's responsibility.

Within **CLOUD_PROVIDERS_ALIBABA** and the **Microservices with Spring Cloud Alibaba** chapter, this lesson connects Spring Boot, Nacos, ECS/ACK, RDS, OSS, RAM, VPC, monitoring, security, and FinOps to operate **distributed scheduled tasks** safely.

### Learning Objectives

1. Explain **SchedulerX 2.0**'s role within MSE and contrast it with Spring `@Scheduled`, Kubernetes CronJobs, Quartz, and DataWorks.
2. Identify **Region, namespace, application/groupId, appKey, worker/agent, job definition, job instance, subtask, and execution mode**.
3. Create an application group, wire Spring Boot 2.x/3.x using `schedulerx2-spring-boot-starter`, configure secrets, and verify connected workers.
4. Implement `JavaProcessor` using `JobContext`, `ProcessResult`, cron/timezone schedules, and matching execution modes.
5. Migrate from Spring `@Scheduled`, avoiding accidentally running both **local timers and SchedulerX** or leaving Broadcast active for cluster-singleton jobs.
6. Choose **Standalone, Broadcast, Sharded Execution, Map/MapReduce, or Visual MapReduce** based on workload characteristics and edition limits.
7. Design verifiable **retries, timeouts, failovers, concurrency, idempotency, checkpoints, and backfills**.
8. Use **DAG workflows** to chain tasks across microservices while distinguishing workflows from multi-system ACID transactions.
9. Operate on **ACK/ECS**, managing service identity, VPC/endpoints, SLS logs, traces, and alerts.
10. Build labs, runbooks, test matrices, **task hosting/scheduling CU** cost estimates, and production checklists.

**Scope:** This lesson aligns with **SchedulerX 2.0 / SchedulerX Serverless** and MSE documentation updated through **November 2026**; features, editions, client versions, Regions, and UIs evolve. Endpoints, credentials, job IDs, schedules, SLAs, and data in examples are illustrative assumptions. Never run destructive jobs on production accounts, nor trigger real notifications or payment charges in labs. No additional content appears under `SPECIAL_NOTE`.

## 2. What SchedulerX Solves—and What It Does Not

| Mechanism | Who triggers execution? | Execution scope | Best suited for | Watch out for |
| --- | --- | --- | --- | --- |
| Default Spring `@Scheduled` | Each Spring application context | **Every individual replica/pod** | Lightweight local/in-memory tasks | N replicas produce N executions |
| OS `cron` | Host machine | Single host | Machine maintenance scripts | ECS/Pod crashes or host replacement; lacks distributed audit |
| **SchedulerX 2.0** | SchedulerX server service | Worker group, execution mode | Business tasks needing retries, sharding, history, DAGs | Must design idempotency and capacity limits |
| Kubernetes `CronJob` | Kubernetes control plane | Spawns Jobs/Pods on schedule | Standalone batch containers | Kubernetes does not provide business exactly-once |
| Clustered Quartz | DB-backed scheduler inside app infra | Cluster scheduler nodes | Self-managed scheduling stack | Must manage DB locks and HA yourself |
| DataWorks | DataWorks scheduler | ETL/warehouse nodes and data engines | Data analytics DAGs, Data Integration | Not the default runtime for Java business logic in ACK |
| EventBridge/MNS/Kafka | Event or message arrival | Consumer/subscriber | Event-driven async workflows | Not a cron scheduler with business-calendar semantics |

### 2.1. SchedulerX Manages *Schedules* and *Dispatch*, Not Transactions

Suppose job `expire-unpaid-orders` triggers at 02:00 to flip 1,000 orders from `PENDING` to `EXPIRED`. If the worker dies after committing 600 rows **before returning its ACK** to SchedulerX, the engine may retry the job or subtask. Without guards, simply writing "call API to flip status and send notification" sends **two reminders** to those first 600 customers. Enforce **conditional updates, idempotency keys, transactional outboxes**, and verified checkpoints.

### 2.2. Separating "Dispatched" from "Business Outcome Succeeded"

| Status | Meaning | Does NOT imply |
| --- | --- | --- |
| `Scheduled` | Job hit schedule or trigger time | Worker started executing immediately |
| `Running` | Job instance/subtask is executing | All records have been updated |
| `Success` | Processor returned success | Output data is valid without validation gates |
| `Failed` | Code/worker threw error or failed to finish | Zero side effects happened prior to failure |
| `Retrying` | Engine is re-attempting execution | Business logic never ran previously |
| `Timed out` | Exceeded configured timeout rule | Backend DB rolled back automatically |

Proving a revenue report is ready requires checking **row counts, totals, partition/date alignment, data quality, and publish time**—not merely `ProcessResult(true)`.

## 3. Server–Agent Architecture on Alibaba Cloud

~~~mermaid
flowchart TB
  CON["MSE SchedulerX Console: application, jobs, alerts"] --> SRV["SchedulerX server: scheduling / orchestration"]
  SRV --> AG1["ACK Pod A: schedulerx2 agent + Spring Boot"]
  SRV --> AG2["ACK Pod B: schedulerx2 agent + Spring Boot"]
  SRV --> AG3["ECS Worker C: schedulerx2 agent + Spring Boot"]
  AG1 --> RDS["RDS MySQL: business data / idempotency"]
  AG2 --> RDS
  AG3 --> RDS
  AG1 --> OSS["OSS reports / checkpoints"]
  AG2 --> FC["Function Compute / EventBridge"]
  SRV -. "task logs & alerts" .-> SLS["SLS / monitoring"]
  AG1 -. "observability" .-> APM["ARMS / traces"]
~~~

Arrows show logical connectivity and **do not mean SchedulerX automatically provisions VPC/SG/RDS permissions**. SchedulerX server retains orchestration decisions; the agent runs as a Java client/worker inside supported workloads without requiring open inbound Internet access.

### 3.1. Components

| Component | Function |
| --- | --- |
| **Region** | Location hosting SchedulerX endpoints and apps; clients and servers must match Regions |
| **Namespace** | Resource and environment isolation boundary within a Region |
| **Application** | Logical group of workers accepting jobs, identified by **Application ID (`groupId`)** |
| **AppKey** | Application connection credential; treat as a secret and never commit |
| **Worker/Agent** | SDK/agent registering and receiving jobs while the Java/Spring Boot process runs |
| **Job definition** | Job type, processor path, execution mode, schedule, retry/timeout, and owner |
| **Job instance** | One triggered run of a job, with instance ID, start/end timestamps, and result |
| **Subtask** | Child unit of work in MapReduce/sharded runs |
| **Workflow** | Dependency DAG linking jobs across one or multiple applications |
| **SLS/ARMS** | Logs, traces, and observability where edition/integrations support them |

Having **three workers in an application group** does not mean three runs always happen. In **Standalone** mode, SchedulerX picks one worker per trigger. In **Broadcast** mode, each trigger runs on all three. Under **sharding**, the engine distributes shards/subtasks across available workers, so one worker may process multiple shards.

### 3.2. Recommended Topology

~~~text
Region: cn-hangzhou / ap-southeast-1 (example supported Regions)
  Namespace: retail-dev
    Application ID / groupId: retail-orders-worker-dev
      ACK Pod retail-orders-0
      ACK Pod retail-orders-1
  Namespace: retail-prod
    Application ID / groupId: retail-orders-worker-prod
      ACK Pod retail-orders-a
      ACK Pod retail-orders-b
      ACK Pod retail-orders-c
~~~

Isolate `dev` and `prod` via **namespace, application group, and identity** controls; never allow a sandbox worker to connect to production `groupId` by sharing an appKey. **A job definition with zero connected workers never runs**, even on a valid cron.

## 4. Execution Modes: Standalone, Broadcast, Sharding, MapReduce

| Mode | Execution behavior | Right example | Risk if mischosen |
| --- | --- | --- | --- |
| **Standalone** | One worker chosen per job instance | Daily revenue aggregation | Retries/failovers still occur → not exactly-once |
| **Broadcast** | Same job sent to **every worker** | Refreshing each Pod's local cache/config | Sending duplicate emails/charges if misused |
| **Sharded execution** | Splits into shards with IDs and params | Scanning orders by `hash(orderId) % shardCount` | Dropped or overlapping shards on buggy logic |
| **Map / MapReduce** | Root distributes subtasks to workers; optional reduce | Exporting 10,000 store reports | Flooding master memory / OOM |
| **Visual MapReduce** | MapReduce with per-subtask inspection UI | Batches needing trace lookup per partition/bucket | Subtask caps and edition limits |

Per **Java jobs** docs updated August 27, 2026, **Standalone/Broadcast** use `JavaProcessor`, while **Map/MapReduce/Sharded** follow distributed processing with `MapJobProcessor`, differing in SDK semantics and execution models. Visual MapReduce enforces edition limits (billing docs cite up to 300 subtasks on Basic and 1,000 on Professional, alongside distinct history/search options). **Never switch a plain `JavaProcessor` class to MapReduce mode expecting SchedulerX to split DB tables automatically.**

### 4.1. Standalone Is Not a Permanent Distributed Lock

~~~mermaid
sequenceDiagram
  participant S as SchedulerX server
  participant A as Worker A
  participant B as Worker B
  participant DB as RDS
  S->>A: Run jobInstance=1001
  A->>DB: Commit 600 rows
  Note over A: Pod terminated before ack
  S->>B: Retry/failover same logical work
  B->>DB: Reprocess with idempotency keys
  DB-->>B: Already processed rows are skipped
  B-->>S: ProcessResult(success)
~~~

**At-least-once effects are possible**: when the server sees a delayed result or loses heartbeats, already-committed work can re-run on another worker. Rely on **immutable business keys** to prevent duplicate writes.

### 4.2. Intentional Broadcast Usage

With 3 Pods, `refresh-local-product-cache` must run on **every Pod**—Broadcast fits. By contrast, `generate-invoice-for-all-orders` must create each invoice once; Broadcast multiplies side effects and cost. Notably, **Spring jobs integration** docs specify **auto-synced Spring `@Scheduled` jobs default to Broadcast** to mirror multi-host local cron semantics; operators must switch them to **Standalone** for cluster-wide singleton jobs.

### 4.3. MapReduce Does Not Replace a Data Warehouse

SchedulerX MapReduce fans out Java tasks across workers rather than providing full Apache Hadoop/Spark shuffle, sort, and data locality. For multi-billion-row aggregations or large OSS joins, evaluate **MaxCompute/EMR/DataWorks**. Use SchedulerX MapReduce to distribute **Java/ACK/ECS business processing** across reasonably independent subtasks.

## 5. Run Semantics: Job Definition, Instance, and Subtask

~~~text
JobDefinition:
  name=expire-pending-orders
  jobId=4242
  schedule=0 0 2 * * ?
  executionMode=Standalone

2026-11-29 02:00:
  jobInstanceId=100001
  taskId=0  (root task in rooted models)
  attempt=0, after error attempt=1...

2026-11-30 02:00:
  jobInstanceId=100002  (distinct run)
~~~

IDs above are **fictional examples**, not console captures. Job ID identifies the **definition**, Job Instance ID identifies **one triggered execution**, and Task ID identifies a **subtask** in distributed modes. Across retries or backfills (which spawn new instance IDs for the same business date), enforce idempotency using **business date, entity ID, and operation**, never instance ID alone.

### 5.1. Sample Business Keys

~~~text
logical operation = "expire-order:" + orderId + ":v1"
report generation = "daily-sales:" + businessDate + ":v2"
notification = "reminder:" + invoiceId + ":" + reminderStage
~~~

Enforce matching unique constraints in RDS. `jobInstanceId` serves tracing and audit, not sole deduplication of business outcomes.

## 6. Prerequisites Before Connecting Spring Boot to SchedulerX

1. An Alibaba Cloud account/RAM role authorized for SchedulerX/MSE in the target **Region**.
2. **Spring Boot 2.x or 3.x** with an SDK-compatible Java version; if mixing with Spring Cloud Alibaba/Nacos/Sentinel, verify the **BOM/Spring Boot compatibility matrix** rather than mixing arbitrary versions.
3. Dedicated **namespaces** separating dev and prod where needed.
4. A **SchedulerX application** providing `Application ID`/`groupId` and `appKey` under **Access Configuration**.
5. Network paths from ACK/ECS workers to the **same-Region SchedulerX endpoint** plus downstream RDS/OSS/FC services.
6. Resource quotas, worker CPU/memory/disk capacity, and billing budgets.
7. An assigned owner, schedule, retry/failover policy, synthetic test data, and sandbox access.

**Never place a root AccessKey** in Spring properties or repositories. `appKey` is likewise a secret to protect, rotate, and isolate per environment.

### 6.1. Creating an Application in MSE SchedulerX Console

Per **Connect a Spring Boot application to SchedulerX** (updated September 24, 2026):

1. Open MSE/SchedulerX Console; select the **Region** and **namespace**.
2. Navigate to **Application Management → Create Application**.
3. Enter a unique **Application Name** and **Application ID (= groupId)** within that namespace.
4. Select **Regular App** for Java/Spring tasks, or **k8s App** for Kubernetes job workloads and matching capabilities.
5. Pick an edition matching needed features; Professional and Basic carry **different limits and pricing**.
6. Configure **worker busy thresholds**, max jobs, notification contacts, and SLS if supported by the edition.
7. Copy endpoint, namespace, `groupId`, and `appKey` from **Access Configuration** for the matching environment.

Do not confuse the display **Application Name** with the **Application ID / `groupId`** required by agents.

## 7. Maven Dependencies and Spring Boot Initialization

September 2026 docs reference `com.aliyun.schedulerx:schedulerx2-spring-boot-starter` (Spring Boot 2.x/3.x). Example:

~~~xml
<properties>
    <!-- Pin a verified agent version; never hardcode 'latest'. -->
    <schedulerx2.version>REPLACE_WITH_VERIFIED_SDK_VERSION</schedulerx2.version>
</properties>

<dependency>
    <groupId>com.aliyun.schedulerx</groupId>
    <artifactId>schedulerx2-spring-boot-starter</artifactId>
    <version>${schedulerx2.version}</version>
    <!-- Exclude Log4j in Logback-based apps to avoid logging conflicts. -->
    <exclusions>
        <exclusion>
            <groupId>org.apache.logging.log4j</groupId>
            <artifactId>log4j-api</artifactId>
        </exclusion>
        <exclusion>
            <groupId>org.apache.logging.log4j</groupId>
            <artifactId>log4j-core</artifactId>
        </exclusion>
        <exclusion>
            <groupId>log4j</groupId>
            <artifactId>log4j</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

**This is a dependency snippet, not a full `pom.xml`.** September 24, 2026 docs illustrate `1.11.5` while advising teams to pick the **latest compatible agent version** per release notes; replace the placeholder before building. Verify Spring Boot dependency management, Logback/Log4j conflicts, CVEs, and agent support. Avoid importing both `schedulerx2-worker` and the starter together unless explicitly required.

### 7.1. Environment-Injected `application.yml`

~~~yaml
spring:
  schedulerx2:
    enabled: true
    endpoint: ${SCHEDULERX_ENDPOINT}
    namespace: ${SCHEDULERX_NAMESPACE}
    groupId: ${SCHEDULERX_GROUP_ID}
    appKey: ${SCHEDULERX_APP_KEY}
~~~

Inject variables via approved ACK/ECS/CI secret mechanisms. **Never commit live `appKey`**, Alibaba AccessKeys, or tokens. Note that `namespace` is the **SchedulerX namespace ID**, which need not match your Kubernetes namespace string.

### 7.2. Decoupling Job Definitions from Connection Settings

`endpoint`/`groupId`/`appKey` are **agent connection properties**. Cron schedules, execution modes, retry/timeout policies, alerts, and processor class paths reside in **job definitions on SchedulerX Console/API**. Editing application YAML alone does not publish or update job definitions unless a supported sync/automation feature is enabled.

### 7.3. Key Starter Properties to Review

| Parameter | Purpose | Default / per docs |
| --- | --- | --- |
| `spring.schedulerx2.enabled` | Enables/disables starter | `true` |
| `spring.schedulerx2.blockAppStart` | Blocks Spring Boot startup if agent init fails | `true` |
| `spring.schedulerx2.label` | Worker label for routing/canary | Unset |
| `spring.schedulerx2.host` | Explicit IP on multi-NIC/VPN hosts | Auto-detected |
| `spring.schedulerx2.port` | Agent listening port | Random available port |
| `spring.schedulerx2.enableCgroupMetrics` | Cgroup metrics for Kubernetes | `false` (consider enabling) |
| `spring.schedulerx2.shareContainerPool` | Shared thread pool for jobs | `false` |
| `spring.schedulerx2.sharePoolSize` | Size when sharing pool | `64` per docs |

Setting `blockAppStart=false` lets HTTP APIs boot even if SchedulerX is unreachable, yet **scheduled business jobs will fail to run**. Treat this as an explicit availability-vs.-scheduled-workload trade-off requiring owner sign-off, rather than hiding setup bugs.

## 8. JavaProcessor: Centrally Orchestrated Tasks

For **Standalone/Broadcast** Java jobs, define a `@Component` extending `JavaProcessor` returning `ProcessResult`.

~~~java
package com.example.retail.jobs;

import com.alibaba.schedulerx.worker.domain.JobContext;
import com.alibaba.schedulerx.worker.processor.JavaProcessor;
import com.alibaba.schedulerx.worker.processor.ProcessResult;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class DailySalesCheckJob extends JavaProcessor {
    private static final Logger log =
            LoggerFactory.getLogger(DailySalesCheckJob.class);

    @Override
    public ProcessResult process(JobContext context) throws Exception {
        long jobId = context.getJobId();
        long instanceId = context.getJobInstanceId();
        String parameter = context.getJobParameters();

        // Do NOT calculate live revenue here; smoke-tests wiring and logging only.
        log.info("SchedulerX jobId={} instanceId={} paramPresent={}",
                jobId, instanceId, parameter != null);

        return new ProcessResult(true);
    }
}
~~~

**Note:** this class serves solely as a **safe smoke test**; returning `true` does not mean orders were processed. Create a **Java job** in the Console with processor path `com.example.retail.jobs.DailySalesCheckJob` (FQCN), Standalone mode, and cron schedule. Unless using a supported hot-reload JAR mechanism, code edits require redeploying the application image.

### 8.1. Reporting Failures Properly

~~~java
@Override
public ProcessResult process(JobContext context) throws Exception {
    try {
        validateInput(context.getJobParameters());
        performBusinessWork();
        return new ProcessResult(true);
    } catch (TransientDownstreamException e) {
        // Conceptual pattern: check side effects and retry policies in real code.
        return new ProcessResult(false, "TRANSIENT_DOWNSTREAM");
    }
}
~~~

`validateInput`, `performBusinessWork`, and `TransientDownstreamException` are **undeclared placeholder symbols** in this snippet. Per Java jobs docs, `new ProcessResult(true)` signals success, while `new ProcessResult(false, message)` or **throwing an exception** signals failure; returned `result` strings are capped at **1,000 bytes**. Never return success inside a `finally` block or embed large PII payloads in `result`.

### 8.2. Kill and Cancellation

`JavaProcessor` supports overriding `kill(JobContext)` along with `preProcess`/`postProcess` hooks depending on SDK version. Workers performing heavy DB batches should **poll cancellation between batches**, persist checkpoints, and stop cleanly. Console stop/kill **never automatically rolls back already-committed DB transactions**.

## 9. JobContext: Rely on Instance Metadata, Not the System Clock

Per **JobContext parameters** docs (updated August 7, 2026):

| Field/API | Meaning | Usage |
| --- | --- | --- |
| `getJobId()` | Job definition ID | Logging/debugging |
| `getJobInstanceId()` | Instance ID | Audit/tracing |
| `getTaskId()` | Task ID (distributed modes) | Distinguishing subtasks |
| `getTaskName()` | Subtask name | Metrics and chunk names |
| `getJobParameters()` | Static params from Console (10,000-byte limit) | Secret-free job config |
| `getInstanceParameters()` | Dynamic params from API triggers | Validated backfills/ad-hoc runs |
| `getScheduleTime()` | Scheduled trigger timestamp | Deriving business window + timezone |
| `getDataTime()` | Data/execution timestamp per agent semantics | Verify configured offset and instance |
| `getAttempt()/getMaxAttempt()` | Job retry progress | Logging and retry gates |
| `getTaskAttempt()/getTaskMaxAttempt()` | Subtask retry progress | Subtask retries |
| `getShardingId()/getShardingNum()` | Sharding metadata when mode supports it | Partition selection |
| `getShardingParameter()` | Assigned shard parameter | Determining target slice |
| Workflow fields | `workflowId`, `wfInstanceId`, `upstreamData` | DAG lineage |

Suppose a job scheduled for **02:00 on 2026-11-29** starts at 02:37 waiting for worker capacity: when aggregating **2026-11-28**, never call `LocalDate.now()` at execution time. Establish an explicit timezone/business-date policy derived from `scheduleTime` or SchedulerX-passed **business parameters**, tested across midnight boundaries and backfills.

### 9.1. `JobContext` Is Not a Secrets Vault

`jobParameters` may appear in logs and Console UIs under size limits; never store RDS passwords, `appKey`, signed OSS URLs, JWTs, or raw PII inside parameters. Reference managed secrets and look up data through authorized services.

## 10. Creating and Verifying a Java Job in the Console

Minimum steps:

1. Deploy Spring Boot with `schedulerx2-spring-boot-starter` and matching Region `groupId`/`appKey`/`endpoint`/`namespace`.
2. In **SchedulerX Console → Application Management**, select the application and confirm **Instances/Workers > 0** and connected/healthy status.
3. Open **Task Management → Create Task**.
4. Set `Job Type = Java`, `Class Full Path = com.example.retail.jobs.DailySalesCheckJob`.
5. Pick `Execution Mode = Standalone` (single worker), setting `Priority` and lab parameters as needed.
6. Set `Time Type = cron`, `Cron = 0 0 2 * * ?`, with explicit **timezone** matching sandbox safety.
7. Configure **sandbox-safe** retries, timeouts, concurrency, and alerts.
8. Save, invoke **Run Once** in sandbox, inspect **Job Instances/History**, and confirm logs print `jobId` and `instanceId`.
9. Verify Spring isn't also running a local timer; fix scheduling and takeover properties if found.
10. Enable automated production schedules only after owner approval, budget review, and side-effect checks.

Having **zero connected workers** blocks dispatch; never tweak Cron or increase retries to mask namespace, endpoint, or `appKey` errors.

## 11. Migrating Spring `@Scheduled` to SchedulerX

### 11.1. Adding the Starter Alone Does Not Take Over Scheduling

Per SchedulerX *Integrate Spring jobs* (updated September 21, 2026), adding the starter **does not automatically move Spring jobs to SchedulerX**—by default, Spring containers continue running them locally. To hand control to SchedulerX, keep `@EnableScheduling` and `@Scheduled` annotations and add:

~~~properties
spring.schedulerx2.endpoint=${SCHEDULERX_ENDPOINT}
spring.schedulerx2.namespace=${SCHEDULERX_NAMESPACE}
spring.schedulerx2.groupId=${SCHEDULERX_GROUP_ID}
spring.schedulerx2.appKey=${SCHEDULERX_APP_KEY}

# Enable SchedulerX takeover for Spring @Scheduled methods.
spring.schedulerx2.task.scheduling.scheduler=schedulerx

# Optional, only with reviewed IAM and auto-sync behavior:
# spring.schedulerx2.task.scheduling.sync=true
# spring.schedulerx2.regionId=REPLACE_WITH_REGION
~~~

Never hardcode Alibaba Cloud AccessKey/SecretKey; if enabling auto-sync, verify RAM role/STS support and job-management permissions for your client version. `${SCHEDULERX_...}` variables are environment injection placeholders.

~~~java
@SpringBootApplication
@EnableScheduling
public class RetailWorkerApplication {
    public static void main(String[] args) {
        SpringApplication.run(RetailWorkerApplication.class, args);
    }
}

@Service
class DailyInvoiceSchedule {
    @Scheduled(cron = "0 0 2 * * ?")
    public void execute() {
        // Lab: log only, never mutate production records.
    }
}
~~~

*This snippet merges two classes for clarity; real builds need imports, separate files, and public classes.*

### 11.2. Registering a `SpringSchedule` Job in the Console

| Property | Example |
| --- | --- |
| Job Type | `SpringSchedule` |
| Spring Schedule Configuration | `com.example.retail.jobs.DailyInvoiceSchedule.execute` |
| Execution Mode | **Standalone** for cluster-singleton tasks |
| Time Type | `cron` |
| Cron | `0 0 2 * * ?` |
| Time Zone | Approved business timezone |
| Job Parameters | Secret-free configuration |

Once takeover is active, **Console schedules override annotation cron expressions**, though annotations must remain in code. **Auto-synced Spring jobs default to Broadcast** to preserve local per-machine behavior. For cluster-singleton tasks such as generating invoices, **explicitly switch to Standalone** and verify in testing.

### 11.3. Preventing Two Schedulers from Running Simultaneously

The FAQ warns that a custom `SchedulingConfigurer` calling `ScheduledTaskRegistrar.setScheduler(...)` can overwrite SchedulerX's scheduler hook, silently leaving Spring's local timer running. Also audit Quartz, Kubernetes CronJobs, and legacy host crons to prevent duplicate triggers.

### 11.4. Migration Runbook

1. Inventory every `@Scheduled` method, its cron, owner, and mutated tables/APIs.
2. Classify each as **local/Broadcast** or **cluster-singleton/Standalone**.
3. Validate agent wiring and `SpringSchedule` class/method resolution in staging.
4. Enable takeover carefully and prove zero non-SchedulerX local ticks remain.
5. Scale 1 → 3 replicas: confirm 1 logical run for Standalone and 3 for Broadcast.
6. Test Pod crashes, retries, and business idempotency.
7. Reconcile Console schedules against code and document a rollback procedure.

## 12. Cron, `fixed_rate`, `second_delay`, `one_time`, `api`, and `none`

| Time Type | Semantics | Example | Things to remember |
| --- | --- | --- | --- |
| **cron** | Calendar expression | `0 0 2 * * ?` daily at 02:00 | Timezone, calendars, day boundaries |
| **fixed_rate** | Fixed interval | Every 200 seconds | Job creation docs enforce minimum **60 seconds** |
| **second_delay** | Sub-minute delay mode | 5 seconds | Valid range **1–60 seconds** |
| **one_time** | Single execution at chosen time | Ad-hoc cleanup | History/retention differs from recurring jobs |
| **api** | Triggered via API | Approved backfill | IAM and rate limiting |
| **none** | No standalone auto-schedule | Workflow-invoked job only | Does not mean the job cannot run |

Docs vary between `onetime` and `one_time`; check your UI/API version. SchedulerX cron typically uses **Quartz-style seconds-first syntax**, not 5-field Linux cron.

### 12.1. Cron Examples

~~~text
second minute hour day-of-month month day-of-week [year]

0 0 2 * * ?          → 02:00 daily
0 15 10 ? * MON-FRI   → 10:15 Monday through Friday
0 0 23 L * ?         → 23:00 on last day of month
0 0/30 9-17 * * ?    → every 30 minutes between 09:00 and 17:59
0 0/5 * * * ?        → every 5 minutes
~~~

Use **Validate Cron** to preview upcoming triggers, especially around month-ends and leap years. Although certain Server Release Notes mention second-level cron support, SchedulerX FAQs still recommend **`second_delay`** for sub-minute intervals. Check Region, server, and agent versions before assuming 1-second cron; prefer EventBridge/MNS/Kafka for high-frequency event streams instead of polling schedules.

### 12.2. One-Time Jobs Do Not Retain Long-Term Audit Logs Automatically

Per the Job FAQ (updated September 21, 2026), **`one_time` jobs may auto-delete their definitions after running** and **do not retain execution history like recurring jobs**. For auditable jobs, persist a separate business ledger and ship SLS logs per edition/retention rules.

## 13. Timezones, Business Dates, and Overlapping Runs

A schedule saying "02:00 daily" is incomplete without specifying **timezone, business window, calendar, and missed-run handling**.

~~~text
Schedule: 2026-11-29 02:00:00 Asia/Ho_Chi_Minh
Business window: 2026-11-28 00:00:00 .. 2026-11-29 00:00:00 local
Output: ds=20261128
Actual start: 2026-11-29 02:37:42 (waited for worker)
Correct result: still ds=20261128, NOT ds=20261129
~~~

Never read `LocalDate.now()` inside the processor to select partitions; derive dates from scheduling metadata or validated **explicit `businessDate`** parameters, tested across backfills.

### 13.1. Offsets and Business Calendars

SchedulerX provides **Time Offset** for data timestamps plus calendar options (such as **Workday/Financial Day**). For trading reports, "yesterday" may mean the **most recent business day**, not simply subtracting 24 hours. Verify `JobContext` timestamps against business calendars, store UTC instants, and apply business zones when formatting dates.

### 13.2. `Concurrency=1` Can Drop Overlapping Triggers

Per the Job FAQ, if a previous run has not finished when the next schedule fires, **instance concurrency=1** can cause SchedulerX to **discard the new trigger** rather than queuing every missed run. Concurrency=2 permits up to two concurrent instances.

| Runtime | Interval | Concurrency=1 | Design requirement |
| --- | --- | --- | --- |
| 5 min | 60 min | Normally non-overlapping | Monitor delayed starts |
| 75 min | 60 min | May discard new triggers | Missed-window alerts and backfills |
| 75 min | 60 min | Overlaps if concurrency=2 | Per-business-date isolation |

**Concurrency is not a business replay queue.** Record expected windows in a ledger and reconcile missing periods automatically.

### 13.3. DST and Month-End Boundaries

While `Asia/Ho_Chi_Minh` does not observe modern DST, global workloads in DST zones can see 02:30 skipped or fired twice. Check SchedulerX timezone rules, key business IDs by UTC + explicit zone, and avoid using ambiguous local timestamps as unique keys.

## 14. Sharded Execution: Partitioning Data with Stable Keys

Suppose you scan **1,200,000 orders** nightly. Broadcast across 3 workers scans **the same table three times**; sharding splits work into disjoint slices.

~~~mermaid
flowchart LR
  S["SchedulerX: shard run"] --> SH0["Shard 0: hash(orderId) mod 4 = 0"]
  S --> SH1["Shard 1: hash(orderId) mod 4 = 1"]
  S --> SH2["Shard 2: hash(orderId) mod 4 = 2"]
  S --> SH3["Shard 3: hash(orderId) mod 4 = 3"]
  SH0 --> WA["Worker A"]
  SH1 --> WB["Worker B"]
  SH2 --> WB
  SH3 --> WC["Worker C"]
  WA --> DB["RDS"]
  WB --> DB
  WC --> DB
~~~

### 14.1. Partitioning by Stable Hash

~~~text
for each candidate order:
  shardNo = floorMod(stableHash(orderId), totalShards)
  process only if shardNo == assignedShardingId
~~~

In SQL, maintain an **indexed `shard_no` column**, range table, or consistent precomputed mapping. Java `String.hashCode()` and MySQL `CRC32()` yield different numbers, and running unindexed `WHERE HASH(id) % N` forces full table scans. Prefer **keyset pagination** (`order_id > lastProcessedId ORDER BY order_id`) over `LIMIT/OFFSET` on mutating tables.

### 14.2. Changing Shard Counts

Growing from 4 to 8 shards remaps assignments. If an earlier run isn't finished, a new run with incompatible checkpoints risks duplicates or gaps. Lock `partitionVersion`/`shardCount` per **logical run**, use conditional writes, and consider MapReduce or queue-based partitioning when dynamic elasticity is needed.

### 14.3. Shard Metadata in `JobContext`

~~~java
Long shardId = context.getShardingId();
int total = context.getShardingNum();
String shardParam = context.getShardingParameter();
if (shardId == null || total <= 0) {
    throw new IllegalStateException("No sharding context");
}
// Fragment inside processor, not a standalone class.
~~~

These getters are documented in **JobContext parameters** and apply only in supporting modes. **Java jobs** docs guide using `JavaProcessor` for Standalone/Broadcast and `MapJobProcessor` for distributed modes; check SDK docs for exact model signatures.

## 15. Map / MapReduce: Dispatching Task Chunks Across Workers

SchedulerX's **Map model** lets a root task emit small subtasks distributed to workers. **MapReduce** adds a reduce step once subtasks finish.

~~~mermaid
flowchart TD
  ROOT["Root discovers 100 ID ranges"] --> SPLIT["Map 100 small PageTasks"]
  SPLIT --> A["Worker A: chunks 0..34"]
  SPLIT --> B["Worker B: chunks 35..69"]
  SPLIT --> C["Worker C: chunks 70..99"]
  A --> STORE["Durable checkpoints"]
  B --> STORE
  C --> STORE
  STORE --> RED["Optional Reduce: verify completeness"]
~~~

### 15.1. Critical Limits

Per **SchedulerX MapReduce** docs (updated August 26, 2026):

- Each **task payload** is capped at **64 KB**.
- `ProcessResult.result` is capped at **1,000 bytes**.
- During reduce, task results may be cached in **master memory**; huge subtask counts or payloads risk OOM.
- Failover can execute subtasks **more than once**.
- Push/pull dispatch, per-worker concurrency, and retry/failover strategies vary by client version.

Carry only **opaque batch IDs, partitions/dates, ID ranges, or OSS object keys** inside tasks—never 10,000 DB rows or PII. Persist outputs to RDS/OSS and let reduce read **aggregates/checkpoints** rather than funneling full data payloads through SchedulerX.

### 15.2. Pseudocode

~~~text
root process(jobContext):
  ranges = queryDeterministicRanges(businessDate, 5000)
  map(ranges.map(r -> {businessDate, beginId, endId}), "expire-orders")
  return success

subtask process(jobContext):
  range = validate(jobContext.task)
  resumeCheckpoint(range, businessDate)
  for order in range:
     conditionalExpireOrderAndWriteOutbox(order)
  markCheckpointFinished(range, businessDate)
  return success

optional reduce:
  readDurableCheckpointsAndVerifyCompleteness()
~~~

**Pseudocode**, not exact SDK signatures. Implement with `MapJobProcessor.map(...)`, `process(JobContext)`, and optional reduce per SDK docs; never do heavy business loops inside the root task while sibling workers sit idle.

### 15.3. When Not to Use MapReduce

Never spawn 1 million tiny subtasks running unbounded concurrency against one RDS MySQL instance. Size **chunk counts, per-worker parallelism, DB pools, and downstream API quotas** together. For analytical SQL joins or massive datasets, evaluate **DataWorks/MaxCompute/EMR**.

## 16. Visual MapReduce and Edition Limits

**Visual MapReduce** lets operators inspect subtasks, stack traces, and logs by business key on supporting editions. **Billing overview** (updated August 26, 2026) documents limits of **300 subtasks on Basic** and **1,000 subtasks on Professional**, along with enhanced search and tracing.

| Workload | Recommended option |
| --- | --- |
| 50 OSS files, needing per-file error visibility | Visual MapReduce if edition permits |
| 100 chunks, inspecting per `storeId` | Visual MapReduce |
| 500,000 subtasks | Standard MapReduce (verify limits) or coarser chunks |
| Each subtask produces a 1 MB JSON output | Do not return via `ProcessResult.result` |
| Searching failures by business keyword | Professional Visual MapReduce where supported |

**Never emit one subtask per individual record** when batching by ranges works—orchestration, memory, and logging overhead outpace parallelism gains.

## 17. Retries, Failover, Timeouts, and Unknown States

SchedulerX supports **job-level retries**, **subtask-level retries** in distributed modes, and failover strategies per edition/agent version. **Advanced parameters for job management** covers:

- Instance retry counts and retry intervals.
- Instance concurrency limits controlling overlapping triggers.
- **Subtask** retries and cross-worker failover.
- Per-worker concurrent subtasks and scheduling distribution policies.
- Execution history retention/cleanup per edition.

### 17.1. Why Exactly-Once Is Not Guaranteed

~~~mermaid
sequenceDiagram
  participant S as SchedulerX
  participant A as Worker A
  participant DB as RDS MySQL
  participant B as Worker B
  S->>A: Execute chunk-12
  A->>DB: COMMIT order-123 expired
  Note over A: Pod dies before result ack
  S->>B: Retry/failover chunk-12
  B->>DB: Conditional update order-123
  DB-->>B: 0 affected rows (already expired)
  B-->>S: Report subtask completed
~~~

A scheduler cannot always distinguish **never wrote** from **committed before losing the ACK**. Hence **effects can repeat**. Treat retries and failovers as **at-least-once** at the business boundary unless backed by explicit **idempotency and concurrency controls**; never advertise transactions as inherently exactly-once.

### 17.2. Retry Decision Matrix

| Failure | Retry? | Conditions |
| --- | --- | --- |
| RDS network timeout | Possible | Bounded retries, idempotent transaction, backoff |
| Downstream HTTP 503 | Possible | Jitter, retry budget, capacity check |
| Unique-key conflict on idempotency ledger | Read prior outcome, do not repeat effect | Key matches same logical request |
| Invalid data schema | No infinite retries | Fix upstream/code and alert |
| Auth `AccessDenied` / bad `appKey` | No | Fix permissions/secrets |
| Order already paid | Not as transient fault | Business no-op or conflict log |
| Worker crash mid-chunk | Yes | Durable checkpoint + safe reprocessing |
| Legal hold / retention lock | No | Review/approval, never bypass |

### 17.3. Retry Budgets

If SchedulerX retries a job 3 times, the app HTTP client retries 5 times, and a message consumer retries 10 times, downstream load grows as the **product of retry layers**. Enforce an **overall task deadline**, max attempts, exponential backoff with jitter on app calls, circuit breakers, and downstream concurrency caps. Load-test failure paths alongside happy paths.

### 17.4. Timeouts Differ from Rollbacks and Cancellation

Marking a job `Timed out` on the server does not roll back an in-flight RDS query or HTTP call. Pods blocked on network I/O can still commit side effects after monitoring alerts fire. Enforce DB/read/connect timeouts, check cancellation between batches, implement graceful shutdown, and use **conditional writes or fencing tokens** in case old and retry workers overlap.

## 18. Idempotency with RDS and Transactional Outbox

The **`expire-unpaid-orders`** job should use conditional updates paired with a **transactional outbox** in one transaction:

~~~sql
-- MySQL sandbox schema; do not execute against production data.
CREATE TABLE orders_demo (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    expires_at DATETIME(6) NOT NULL
);

CREATE TABLE outbox_demo (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload_json JSON NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    published_at DATETIME(6) NULL
);
~~~

Inside application services/DAOs, use **bound parameters** and transactions:

~~~sql
START TRANSACTION;

UPDATE orders_demo
SET status = 'EXPIRED'
WHERE order_id = :orderId
  AND status = 'PENDING'
  AND expires_at <= :businessCutoff;

-- PSEUDOCODE: run INSERT only when UPDATE returns affected rows = 1.
INSERT INTO outbox_demo (
    event_id, aggregate_id, event_type, payload_json
) VALUES (
    :eventId, :orderId, 'OrderExpired', :safeJsonPayload
);

COMMIT;
~~~

This is **SQL pseudocode with named parameters** and application-side branching, not a raw MySQL CLI script. `:eventId` might be `"order-expired:" + orderId + ":" + transitionVersion`. If two workers race, only one flips `PENDING → EXPIRED`; the second observes **affected rows = 0** and inserts no duplicate event. The outbox publisher pushes to EventBridge/MNS, while consumers still dedupe on `eventId` in case ACKs drop.

### 18.1. Why Never Emit Events Before COMMIT

~~~text
Job updates DB
  → Sends EventBridge OrderExpired (succeeds)
  → DB COMMIT fails
  → Consumer sees expired event while DB order remains PENDING
~~~

A transactional outbox eliminates DB-to-bus dual-write races without magically creating distributed exactly-once; **both publishers and consumers must stay idempotent**.

### 18.2. Daily Report Ledger

~~~sql
CREATE TABLE job_report_ledger (
    job_name VARCHAR(100) NOT NULL,
    business_date DATE NOT NULL,
    input_version VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    PRIMARY KEY (job_name, business_date, input_version)
);
~~~

A logical daily report may require **reprocessing** if late-arriving data updates source snapshots, so version the input. Drive a state machine (`NEW → RUNNING → VERIFIED → PUBLISHED`) with conditional transitions. Never use `jobInstanceId` as the report's unique key, since reruns/backfills generate fresh instance IDs for the **same `business_date`**.

### 18.3. Per-Chunk Checkpoints

| Field | Meaning |
| --- | --- |
| `jobName` | Business task identifier |
| `businessDate` | Target data window |
| `partitionVersion` | Sharding/batching scheme version |
| `chunkId` | Stable range/batch ID |
| `lastProcessedKey` | Indexed, deterministically ordered cursor |
| `status` | NEW/RUNNING/COMPLETED/FAILED |
| `attemptCount` | Execution tries (distinct from business writes) |
| `completedAt` | UTC timestamp |

Write checkpoints **atomically or consistently** with business effects. Marking a chunk complete before committing business rows causes skipped data on retries; committing business rows before saving the checkpoint requires idempotent retries.

## 19. Cross-Application Workflow DAGs

Per September 21, 2026 SchedulerX Workflows docs, DAGs link jobs across the **same or multiple application groups** with execution dependencies, requiring **Publish** before scheduled runs fire.

~~~mermaid
flowchart TD
  S["00:30 prepare_orders_snapshot"] --> A["01:00 aggregate_sales"]
  S --> B["01:00 validate_refunds"]
  A --> C["01:30 reconcile_ledger"]
  B --> C
  C --> D["02:00 export_report_oss"]
  D --> E["02:15 notify_dashboard"]
~~~

Node `C` requires both `A` **and** `B` to succeed. As a **DAG**, cycles such as `C → A` are invalid. SchedulerX **does not roll back** A or B if D fails; every node must be idempotent with explicit recovery steps.

### 19.1. Creating a Workflow in the Console

1. Choose the matching **Region and namespace**.
2. Open **Workflow Management → Create Workflow**, setting name, description, and owning application.
3. Per current docs, **workflows schedule via cron**, rather than supporting every standalone job time type.
4. **Create Job** or **Import Jobs** from sibling apps, drawing dependency edges.
5. For DAG-only jobs, set **Time Type = `none`** so they do not fire independently.
6. Use **Run Once** in sandbox to validate dependencies and actual outputs.
7. **Publish** the workflow to activate automatic cron execution.
8. Monitor **Instance History/Instance Diagram**, owners, and notifications.

### 19.2. States and Operator Actions

Workflow docs track **Waiting** (gray), **In Pool** (yellow), **Running** (blue), **Successful** (green), **Failed** (red), and **Skipped** (dark gray), supporting:

- **Rerun failed workflow instance:** re-runs failed nodes and downstream nodes per documented semantics without re-running already-succeeded upstream nodes by default.
- **Rerun node only:** runs only the selected node.
- **Rerun node and downstream:** runs the node and downstream chain—verify data effects carefully first.
- **Pause:** halts starting subsequent nodes once currently running nodes finish.
- **Resume/Stop:** resumes or terminates the workflow instance per permissions.

`Successful` reflects processor exit status, **not verified data readiness or publication safety** without quality gates.

### 19.3. Never Put One Job on Two Independent Schedules

If `aggregate_sales` has both its own 02:00 cron and a workflow trigger from upstream, it incurs **two logical runs**. Assign one trigger owner, set `none` for workflow-only jobs, or protect with idempotency + `businessDate`. When spanning multiple applications, audit namespace, `groupId`, and ownership.

## 20. SchedulerX Workflows vs. DataWorks Workflows

| Criterion | SchedulerX workflow | DataWorks workflow |
| --- | --- | --- |
| Focus | Java/Spring/HTTP/script business jobs | Data Integration, MaxCompute/Hologres/EMR ETL |
| Workers | ACK/ECS app agents and integrations | DataWorks resource groups and data engines |
| DAG | Cross-application business jobs | Data pipeline lineage and upstreams |
| Scheduling | Cron-based workflow schedules per docs | DataWorks cyclical scheduling |
| Backfill | App-designed job params and replays | Built-in historical partition mechanisms |
| Transactions | Not multi-service ACID | Not multi-engine ACID |
| Best used for | Order expiration, alerts, business reconciliation | Large-scale analytics / T+1 SQL ETL |

Both can coexist: SchedulerX orchestrates Spring Cloud Alibaba/ACK business workflows while DataWorks drives warehouse ETL. **Never** schedule identical work on both without clear ownership and deduplication.

## 21. Running SchedulerX Agents on ACK and ECS

**ACK** scales Spring Boot Pods dynamically; since SchedulerX worker agents embed inside apps registering `groupId/namespace`, active workers fluctuate during rollouts and HPA scaling. Orchestration must tolerate Pod churn without pinning state permanently to one Pod.

### 21.1. Worker Service Deployment

~~~mermaid
flowchart TD
  ACK["ACK Deployment: replicas 3"] --> P1["Pod 1: Spring Boot + agent"]
  ACK --> P2["Pod 2: Spring Boot + agent"]
  ACK --> P3["Pod 3: Spring Boot + agent"]
  P1 --> MSE["SchedulerX application group"]
  P2 --> MSE
  P3 --> MSE
  P1 --> DB["RDS business database"]
  P2 --> DB
  P3 --> DB
  HPA["HPA: scale 3 to 6 workers"] -. "capacity changes" .-> ACK
~~~

### 21.2. ACK Deployment Checklist

1. Build a tested image pairing **Spring Boot + SchedulerX starter** matching Java/agent compatibility.
2. Assign appropriate **Kubernetes namespace, service account, and network policies**; remember SchedulerX's namespace is a **separate concept**.
3. Inject `SCHEDULERX_APP_KEY` via ACK Secrets or KMS Secrets Manager integration—never inside ConfigMaps or images.
4. Permit Pod/VPC egress to the **same-Region SchedulerX endpoint** plus RDS/OSS/API backends.
5. Configure readiness/liveness probes and `terminationGracePeriodSeconds` for graceful cancellation; never assume hours-long batches fit inside a Pod grace window.
6. Size CPU/memory requests and limits for executor threads and MapReduce master heap, verified via load tests.
7. Tune `maxUnavailable` during rollouts so all workers do not go offline at once and delay schedules.
8. Check **SchedulerX → Application Management → Workers/Instances** post-deploy to confirm expected connected count.
9. Monitor **task fan-out and RDS load** as HPA scales replicas—more workers do not expand DB capacity.
10. Document an owner and clean way to pause/disable jobs ahead of maintenance.

### 21.3. Graceful Shutdown and Fencing

~~~text
ACK sends SIGTERM
  → Spring Boot begins graceful shutdown
  → agent/processor should honor cancellation or stop accepting tasks
  → finish current short transaction, persist durable checkpoint
  → terminate within Pod grace window if possible
  → scheduler may retry incomplete work on another worker
~~~

Never rely solely on SIGTERM to **guarantee** a job runs only once: abrupt node loss, OOMKilled events, network partitions, or `SIGKILL` still happen. Split multi-hour jobs into shorter chunks protected by checkpoints and fencing.

### 21.4. ECS Workers vs. ACK Workers

| Trait | ECS | ACK |
| --- | --- | --- |
| Lifecycle | Host/VM maintenance rolling restarts | Pod rescheduling, rollouts, HPA |
| Identity | Instance RAM role / secure secret injection | Pod service account / RAM mechanism + Secrets |
| Resource metrics | VM CPU/memory/load | Container cgroups + node load |
| Restarts | Service process / systemd | Pod restarts / evictions |
| Scaling | ECS Auto Scaling / manual | Kubernetes replicas / HPA |
| Risks | Configuration drift across hosts | Pod churn, fencing, concurrency spikes |

On ACK, enable and test `spring.schedulerx2.enableCgroupMetrics` (default `false`) per agent release rather than assuming host VM CPU reflects container limits.

## 22. Networking, Endpoints, and Secure Connectivity

SchedulerX servers and agents communicate over **Region-specific endpoints**, while workers also connect downstream. Failure symptoms point to different layers:

| Path | Verify | Symptom |
| --- | --- | --- |
| Worker → SchedulerX | Regional endpoint, DNS, VPC/Internet route, firewall/proxy | `no worker available` |
| Worker → RDS | VPC/VSwitch, SG/whitelist, credentials, DB port | SQL connection timeout |
| Worker → OSS | OSS endpoint/Region, RAM permissions, bucket/prefix | `AccessDenied`/timeout |
| Worker → FC/EventBridge | API endpoint/identity policy, quotas | Invocation failures |
| Worker → SLS/ARMS | Permissions/endpoints, agent sampling | Missing logs/traces |

**Connect a Spring Boot application** docs note agents must match the **same Region** as SchedulerX; off-cloud environments use supported **Internet region/endpoints** requiring outbound access. Never open public RDS access or bind `0.0.0.0/0` inbound to agent ports just to "test networking."

### 22.1. Security Groups and NetworkPolicies

- Restrict worker egress strictly to required endpoints and ports.
- Keep RDS whitelists private rather than open to the Internet; use private endpoints where supported.
- Ensure ACK NetworkPolicies do not block service discovery or agent heartbeats.
- Across multiple VPCs, configure **CEN, PrivateLink, peering, or VPN** and DNS routing explicitly rather than assuming same-account reachability.
- On DNS **`DomainNotFoundException`**, check resolver, endpoint, and Region before raising retries.

### 22.2. Worker Address on Multi-NIC Hosts

SDK option `spring.schedulerx2.host` binds a chosen interface when hosts have multiple NICs or VPNs, while `port` defaults to a random open port per docs. If workers appear registered yet dispatch times out, inspect the advertised IP/port, Pod/node reachability, and host firewalls rather than guessing public IPs.

## 23. IAM, `appKey`, Secrets, and Operational Permissions

**RAM** governs SchedulerX/MSE cloud resource access; **`appKey`** authenticates agents into an application group; **database/OSS credentials** control data access. Keep all three **separate**:

| Layer | Sensitive artifact | Least privilege |
| --- | --- | --- |
| RAM cloud control plane | STS token / role access | Create/edit jobs or view instances per owner |
| SchedulerX app identity | `groupId` + `appKey` | Register workers strictly within assigned app/namespace |
| RDS MySQL | DB account / STS if supported | Read/write only assigned business tables/rows |
| OSS | RAM role, bucket/prefix policy | Write only approved report prefixes |
| EventBridge/FC | Invoke/publish permissions | Target only approved event buses/functions |
| SLS/ARMS | Log/trace access | View-only restricted to authorized owners/readers |

### 23.1. Never Put Secrets in Job Parameters

`JobContext.getJobParameters()` and instance parameters surface in Consoles and logs readable by operators. Never pass `appKey`, `DB_PASSWORD`, Alibaba AccessKeys, customer email lists, webhook tokens, or PII inside parameters. Use **secret references** resolved at runtime via KMS/Secrets Manager.

### 23.2. Separation of Duties

Reference model:

- **Developers:** edit `JavaProcessor` code and run dev jobs.
- **Release managers:** deploy vetted images to ACK/ECS.
- **Scheduler operators:** monitor instances, schedules, and alerts, running **Run Once / Rerun** within approved scope.
- **Security/data owners:** approve data-sensitive jobs, secret rotations, and retention.
- **FinOps:** inspect task hosting/scheduling CUs without job-deletion privileges.

Clicking **Run Once** on a job that sends alerts or updates RDS is a **production write action**—enforce approvals and permissions accordingly.

### 23.3. Workflow Parameters and Injection Risks

An `executeSql` job executing raw SQL strings passed in `instanceParameters` against RDS turns into a destructive injection vector. Accept only **strongly typed parameters** (like `businessDate` or opaque range IDs) checked against allowlists, using prepared statements, tenant authorization, and audit logs.

## 24. Observability: Logs, Traces, Stacks, and Alerts

SchedulerX provides **Application Management, Task Management, Execution Records/History**, monitoring, and alerts. Professional Edition extends history and tracing; 2026 billing docs note Basic caps **30 recent records** per task while Professional retains **300 recent records plus ~60 days archived records** when enabled.

| Metric | Example | Goal |
| --- | --- | --- |
| Scheduled vs. actual start | Dispatch lag | Spot worker saturation or clock drift |
| Execution latency p95/p99 | 90% batches < 5 min | Capacity baseline |
| Success/failure/retry rates | Attempts per logical run | Alert and harden retry gates |
| Missed/skipped runs | `Concurrency=1` discards | Trigger missing-window backfills |
| Connected workers | Expected replicas vs. online | Catch offline worker groups |
| Worker saturation | CPU/memory/disk/load, thread pools | Prevent OOMs and throttling |
| Subtask progress | Completed/failed chunks | Identify stragglers |
| SLA completion | Report ready before 08:00 | Protect business timelines |
| DB/OSS side effects | Rows modified, unique conflicts, bytes | Verify data integrity |
| Billing CUs | Hosting vs. scheduling | Forecast spend |

### 24.1. Alerts and Contact Groups

MSE/SchedulerX supports alerts for **task failure, timeout, no worker available**, and optionally success over **DingTalk and email**, adding **SMS, phone, WeCom, and Lark** on Professional depending on Region/edition. Route alerts to on-call contact groups with primary/secondary owners rather than unmonitored mailboxes. Avoid **success alerts on every 5-second job**, which cause alert fatigue and extra cost.

### 24.2. SLS and Distributed Tracing

Where supported by edition and integrations, enable **Simple Log Service** for task logs and **Managed Service for OpenTelemetry / ARMS** to trace job → Spring service → RDS/OSS/FC. Log structured context:

~~~json
{
  "jobName": "expire-orders",
  "jobId": 4242,
  "instanceId": 100001,
  "businessDate": "2026-11-28",
  "chunkId": "range-004",
  "attempt": 1,
  "durationMs": 5218,
  "rowsUpdated": 500,
  "result": "SUCCESS"
}
~~~

This JSON is a **synthetic log template**, not an SDK response object. Propagate trace context without printing phone numbers, tokens, `appKey`, PII-laden SQL, or signed OSS URLs. Tune log retention and SLS/ARMS spend per policy and edition.

### 24.3. Job `Success` Despite Corrupt Output Data

Returning `new ProcessResult(true)` after `generate_daily_sales` uploads a file to OSS never guarantees the file has the **right date, complete rows, zero duplicates, and totals matching RDS**. Build data quality gates inside the job or as a downstream DAG node—fail loudly and **block publishing** if quality checks fail.

## 25. Troubleshooting: From "No Worker Available" to Failed Subtasks

| Symptom | Common cause | First check |
| --- | --- | --- |
| `no worker available` | Zero connected workers, wrong `groupId`/namespace/Region | Application Management / instance list |
| `DomainNotFoundException` | Wrong DNS/endpoint or blocked firewall | Regional endpoint, DNS, proxy |
| `can not find namespaceId` | Wrong Namespace ID | Access Configuration |
| `ClassNotFoundException` | Wrong processor FQCN or undeployed JAR | Classpath / container image version |
| Spring bean not found | Missing `@Component`, AOP proxy, devtools, classloader | Spring context and agent version |
| Local Spring timer still fires | Custom `SchedulingConfigurer` override or missing takeover flag | Scheduler registration |
| Job misses cron schedule | Timezone, calendar, disabled job, zero workers, busy host | Validate Cron, instance history |
| Worker flagged "busy" | CPU/memory/disk/load threshold exceeded | Worker metrics, Pod resource limits |
| `used space beyond 90%` | Worker filesystem full | ECS/Pod disk headroom |
| `submit jobInstanceId to worker timeout` | Worker disconnected or rollout churn | Connectivity, agent logs, version |
| `don't update progress more than 60s` | Worker crashed or lost heartbeats | Pod restarts, CPU starvation, network |
| Duplicate records written | Retries/failover or mistaken Broadcast mode | Business ledger, conditional writes |
| Missing records after schedule | `Concurrency=1` discard or sharding bug | Expected windows / chunk manifest |
| MapReduce OOM | Master caching oversized results/subtasks | Trim payloads and parallelism |
| Job times out yet DB keeps mutating | Missing cancellation checks + long I/O timeouts | Trace, DB transactions, locks |
| Missing logs | Unconfigured SLS integration/edition/index | Logstore and RAM permissions |
| Unexpected cost increase | Many workers + non-standalone jobs, `second_delay` | Hosting vs. scheduling CU breakdown |

### 25.1. Ordered Diagnostic Procedure

1. Lock down **Region, namespace, `groupId`, job ID, instance ID**, business date, UTC time, and owner.
2. Confirm **connected workers > 0** with expected image and agent versions.
3. Verify **cron/timezone/calendar**, time type, enabled flag, workflow Publish state, and concurrency setting.
4. Open **execution history** to see attempts/retries/subtasks, separating skipped schedules from failed runs.
5. Inspect **processor logs, stack traces, and SLS** (where supported) to isolate exact error codes and failing partitions.
6. Check **network and permissions** separately for SchedulerX endpoints vs. RDS/OSS/FC.
7. Audit **business ledgers, outboxes, and checkpoints** to see what committed vs. remained pending.
8. Retry at the **narrowest safe scope**, avoiding re-scanning millions of rows for one bad shard.
9. Validate idempotent reruns/backfills, row counts, quality gates, and event deduplication.
10. Document root cause, data impact, recovery steps, preventive fixes, and cost delta.

### 25.2. Never "Fix" Errors by Opening Wide Permissions or Infinite Retries

`AccessDenied` is never transient—grant least-privilege permissions on the **specific RDS table or OSS prefix**, never `AdministratorAccess`. When workers report busy, **lowering batch size and concurrency** is often safer than adding workers because RDS/OSS bottlenecks remain. Disabling alerts hides outages without fixing them.

## 26. Performance and Capacity: Worker Count Does Not Equal Database Capacity

**SchedulerX dispatches work in parallel**, yet backends enforce CPU, memory, network, IOPS, and connection limits. With 8 Pods running 10 concurrent subtasks each, **80 subtasks** hit RDS simultaneously alongside web traffic and microservice calls.

\[
\text{Peak RDS calls}\ \approx
\text{workers}\times\text{subtasks per worker}\times
\text{DB calls in-flight per subtask}.
\]

| Workload | Bottleneck | Mitigation strategy |
| --- | --- | --- |
| Many small RDS UPDATEs | Lock contention, connection pool saturation | Right-sized batches, conditional updates, concurrency cap |
| Scanning 2M orders | Full table scans / offset pagination | Indexes, keyset ranges, partition pruning |
| Generating OSS reports | Heap pressure, object size, request rate | Streaming, multipart uploads, bounded memory |
| Calling FC / partner APIs | Rate limits, cold starts, upstream 503s | Token buckets, bounded retries, request IDs |
| MapReduce with 100,000 subtasks | Master heap / dispatch overhead | Consolidate chunks, pull mode if supported |
| Broadcast cache refreshes | All workers pulling identical payloads at once | Stagger with jitter, versioned cache, egress budgets |
| 1-second scheduling | High dispatch frequency / worker load | Use `second_delay` or move to event-driven flows |

### 26.1. Uniform Worker Spread Is Not Enough

If one shard holds 90% of orders while three hold 10%, every worker looks active yet the **critical path** stalls on that giant shard. Track **data skew metrics**, split by key ranges or dynamic MapReduce, and use least-load strategies where supported instead of blindly adding replicas.

### 26.2. Backpressure

If RDS throws `Too many connections` or p95 climbs, **lower per-worker concurrency**, shrink batch sizes, defer non-critical jobs, and add indexes or read replicas. Faster **dispatch** from SchedulerX never accelerates slow RDS transactions. Monitor `lock wait` and open connections.

### 26.3. Worker Busy Thresholds

MSE SchedulerX application settings expose **CPU load, memory usage, disk usage**, `Trigger Busy Machine`, and global/auto-scale thresholds. When a worker enters busy state, SchedulerX throttles dispatch or flags availability errors; **never disable busy protections** merely to force on-time starts without sizing memory and headroom.

## 27. FinOps: Task Hosting CUs and Task Scheduling CUs

Per **SchedulerX Billing overview** (updated August 26, 2026), two editions exist:

| Edition | Billable metric | Key differences |
| --- | --- | --- |
| **Basic** | **Task hosting CU** | Core features; narrower history, visualization, and alert options |
| **Professional** | **Task hosting CU + task scheduling CU** | Expanded logs/traces, workflow graphs, and rich alerting |

Documentation notes daily free tiers (such as **5 hosting CUs and 30 scheduling CUs/day** at publication), though exact **pricing, tiers, Regions, and terms** must be verified in your Billing Console—never hardcode per-CU prices.

### 27.1. Hosting CUs

Per documented formula for **one application**:

\[
\text{Hosting CUs}=
\text{Enabled Standalone Jobs}+
\text{Enabled Non-standalone Jobs}\times\text{Connected Workers}.
\]

Example with **3 workers**, **5 Standalone jobs**, **3 Sharded jobs**, and **2 non-standalone `second_delay` jobs**:

\[
5+(3+2)\times3=20\ \text{Hosting CUs/day (estimated)}.
\]

Billing bases this on the **daily peak count of concurrently enabled tasks**, not total historical definitions. Disabling unused jobs and trimming idle test groups directly lowers hosting CUs.

### 27.2. Scheduling CUs

Following the docs' example calculation:

- 5 Standalone jobs running **once daily** → \(5\times1=5\) CUs/day.
- 3 Sharded jobs running **hourly** across 3 workers per dispatch → \(3\times24\times3=216\) CUs/day.
- 2 `second_delay` jobs running **every 10 seconds** → billed **1 scheduling CU/minute per job**, yielding \(2\times1{,}440=2{,}880\) CUs/day.
- Estimated total: \(5+216+2{,}880=3{,}101\) Scheduling CUs/day.

**Calculation assumptions:** Regional/edition billing rules match 2026 docs, jobs remain enabled 24 hours, and workers receive dispatches as illustrated. `second_delay` bills differently from `cron`/`fixed_rate`; do not assume every 10-second tick costs 6 CUs/minute under the documented `second_delay` rule.

### 27.3. Optimizing Budget

- With only 3 daily jobs, Basic may suffice—verify log/trace/alert/OpenAPI needs first.
- An app with 20 workers and 100 enabled non-standalone jobs incurs **high hosting CUs** even with infrequent triggers.
- Choosing Standalone for singleton tasks preserves correctness while curbing hosting CUs.
- Migrate tight `second_delay` polling loops to event-driven message consumers whenever work reacts to events.
- Keep only necessary active workers; shut down stale sandbox workers and orphan application groups.
- Eliminate wasteful retries, bloated subtask counts, and oversized map payloads; include ECS/ACK, RDS, OSS, and SLS costs in TCO.

**Never trade correctness or resilience for FinOps:** throttling concurrency below SLAs misses deadlines, muting alerts blinds incident response, and purging audit logs breaks compliance.

## 28. Release Management, Compatibility, and Ownership

When jobs live inside Spring Boot images, changing a `JavaProcessor` typically requires **rebuilding and redeploying the app**, unlike editing schedules in the Console. While SchedulerX documents **JAR upload + processor hot reload**, weigh classloader isolation, dependency conflicts, and supply-chain security carefully before using hot reload in production.

### 28.1. Release Pipeline

~~~mermaid
flowchart LR
  PR["PR: JavaProcessor + schema + job manifest"] --> TEST["Unit/integration/security tests"]
  TEST --> IMAGE["Build signed image"]
  IMAGE --> STAGE["Deploy ACK staging"]
  STAGE --> CONNECT["Verify workers registered"]
  CONNECT --> RUN["Run Once with sandbox parameters"]
  RUN --> REVIEW["Owner change approval"]
  REVIEW --> PROD["Deploy prod + job config release"]
  PROD --> OBS["Monitor SLO, data correctness, rollback"]
~~~

### 28.2. Configuration Change Risks

| Change | Potential failure | Verification |
| --- | --- | --- |
| Editing processor class path | `ClassNotFound` | Match image version and job definition |
| Changing Cron/timezone | Skipped or doubled business window | Preview upcoming triggers |
| Switching Standalone → Broadcast | Executes N times instead of once | Audit side effects and workload plan |
| Increasing shard count | Remaps partitions mid-run | Checkpoint/version migration |
| Raising task concurrency | Overloads RDS/OSS | Load test first |
| Enabling retries/failover | Duplicate side effects | Idempotency test |
| Disabling a job | Missing reports or payment reminders | Owner/deadline sign-off |
| Rotating `appKey`/`groupId` | Workers go offline | Coordinated rotation / dual-connect plan if supported |
| Updating Logback/agent SDK | Logging conflict or broken bean resolution | Staging startup test |

### 28.3. External API Triggers

If jobs fire via API rather than Cron, enforce SDK/OpenAPI auth and quotas while logging `triggerRequestId`, dynamic params, owner, and change ticket. API triggers for `expire-orders` carry **real mutations**—never expose unauthenticated endpoints simply because "the job is retry-safe."

### 28.4. Tracking Code Versions Separately from Schedule Versions

A job definition may hold `cron=02:00` while processor code ships as `1.3.4`; code deploys don't edit Console schedules, and Console schedule edits don't rebuild images. Audit trails must link **both change sources**: code commit/image digest, job ID, `groupId`, config revision, owner, and rollout timestamp.

## 29. Case Study: Revenue Reporting and Expired Orders

**Hypothetical scenario:** an online store holds 2 million orders in RDS, runs Spring Boot across 6 ACK Pods, stores reports in OSS, uses Nacos for discovery, and emits business events via EventBridge. Requirements:

- Expire overdue `PENDING` orders to `EXPIRED` every 10 minutes.
- Have T+1 revenue reports ready before **08:00**.
- Never send duplicate notifications if a worker crashes.
- Scaling 3 Pods → 6 Pods must not re-scan the entire table per Pod.

### 29.1. Job Breakdown

| Job | Mode | Schedule | Output |
| --- | --- | --- | --- |
| `expire-pending-orders` | Sharded (4/8 chunks per load test) | Every 10 minutes | Conditional RDS updates + outbox |
| `publish-expired-events` | Standalone or sharded by stable outbox range | Suitable steady cadence | EventBridge/MNS |
| `aggregate-sales-daily` | MapReduce/Standalone per volume | 02:00 T+1 | Daily aggregates |
| `validate-sales` | Standalone | Workflow-only | Data quality gate signal |
| `export-sales-to-oss` | Standalone | Workflow-only | OSS report object + manifest |
| `notify-dashboard` | Standalone | Workflow-only | Internal dashboard alert |
| `refresh-local-config` | Broadcast | As needed for config rollout | Local Pod caches updated |

### 29.2. Reporting DAG

~~~mermaid
flowchart TD
  SNAP["Prepare snapshot and cutoff"] --> AGG["Aggregate sales T-1"]
  SNAP --> REF["Reconcile refunds T-1"]
  AGG --> VAL["Validate totals/duplicates"]
  REF --> VAL
  VAL --> EXP["Export versioned OSS report"]
  EXP --> PUB["Publish current report pointer"]
  PUB --> NOTIFY["Notify dashboard before 08:00"]
~~~

### 29.3. Defining "Done" Rigorously

Business day `2026-11-28` completes only when:

1. Upstream sources cleared approved watermarks and cutoffs.
2. **T-1** window reflects zero timezone skew.
3. Zero duplicate order IDs or invalid negative amounts appear.
4. Revenue totals reconcile within tolerance.
5. OSS output lands under a **versioned key/staging prefix** with verified checksum/manifest.
6. The publish pointer advances only after **quality checks pass**; failures keep serving the prior version marked stale.
7. Logs record `jobInstanceId`, `businessDate`, report version, owner, and elapsed time.
8. Recovery skips duplicate emails/events and out-of-scope invoicing.

### 29.4. Worker Crash at 60% Progress

The workflow flags failure or retries; `expire-pending-orders` resumes from per-chunk checkpoints, conditional updates skip already-expired rows, and unique outbox `event_id`s block duplicate emits from committed transitions. Remaining chunks finish post-failover, followed by **count reconciliation**. Never truncate RDS logs or purge job history just to turn Console indicators green.

### 29.5. Valid Report Calculated, Yet Publishing Fails

Do not re-run the entire `aggregate-sales-daily` pipeline blindly. If earlier stages already persisted `report/20261128/version-17.csv` and passed validation, retry only the **publish pointer and notification** steps under idempotency keys. Use SchedulerX **Rerun node only** or node + downstream as scoped, reading external state so duplicate notifications never fire.

## 30. Lab 1: Choosing Execution Modes Without a Cloud Account

**Goal:** Distinguish cluster-singleton tasks from per-worker or partitioned tasks.

### 30.1. Exercise

Assume an application runs three replicas:

| Job | Business intent | Recommended mode | Workers executing per trigger |
| --- | --- | --- | --- |
| Clear local in-memory cache | Refresh every Pod's memory | **Broadcast** | 3 |
| Aggregate revenue for day D | Single logical report | **Standalone** or controlled distributed run | 1 logical instance |
| Expire 2 million overdue orders | Partitioned workload | **Sharded** | Depends on shards/workers |
| Process 60 independent OSS files | Dispatch independent chunks | **Map/MapReduce** | Multiple subtasks |
| High-risk DB migration script | Requires approval & audit | **Standalone** with ledger + change window | 1 logical instance (still retryable) |

### 30.2. Questions

1. Using Broadcast for `generate-invoice` across 3 workers yields how many invoice attempts?
2. Under Standalone, if a worker dies after committing, can business effects repeat?
3. Scaling 3 → 6 workers automatically increases executions per trigger in **which mode**?
4. When scanning 10M rows with tight worker RAM, should you split chunks or run one huge task?
5. Since auto-synced `@Scheduled` defaults to Broadcast, which configuration change is mandatory before running payments?

**Core answers:** Standalone picks **one executor**, not an exactly-once guarantee; Broadcast intentionally hits **all workers**; distributed jobs need **data partitioning** rather than repeating whole jobs N times.

## 31. Lab 2: Connecting a Spring Boot Worker to SchedulerX

**Prerequisites:** owner-approved **sandbox** account, supported Region, budget, Spring Boot 2.x/3.x Java app, and endpoint connectivity. Without provisioning access, study the configuration checklist **as a tabletop exercise**.

### 31.1. Preparation

1. Create or obtain a dedicated lab SchedulerX **namespace**.
2. In **Application Management**, create `retail-lab-worker` and note its **`groupId`/application ID**.
3. Copy `endpoint`, `namespace ID`, `groupId`, and `appKey` from **Access Configuration**.
4. Add a release-note-verified `schedulerx2-spring-boot-starter` version; exclude Log4j if using Logback (Section 7).
5. Inject credentials via environment variables; **never paste secrets into tickets, Git, or screenshots**.
6. Implement `DailySalesCheckJob extends JavaProcessor` (Section 8) returning `new ProcessResult(true)`.
7. Deploy to ACK/ECS sandbox and confirm startup logs show zero `namespaceId`, endpoint, or auth errors.

### 31.2. Register and Execute

1. Confirm **Application Management → Workers/Instances** shows at least one healthy connected worker.
2. Create **Java Task** `daily-sales-check-lab` using the exact processor FQCN.
3. Select **Standalone**, `Time Type=cron` on a safe sandbox cadence with explicit timezone.
4. Trigger **Run Once** and configure alerts strictly in the approved sandbox.
5. Verify execution history displays **Job ID, Job Instance ID, attempt, and Result**.
6. Scale 1 → 2 Pods if budget allows and confirm one logical Standalone execution per trigger.

### 31.3. Evidence Checklist

| Evidence | What it proves |
| --- | --- |
| Masked App/namespace/`groupId` | Wired to intended resource |
| Connected worker count | Agent active |
| Processor FQCN | Java job locates exact class |
| Run Once instance ID | Execution completed |
| Job log containing `instanceId` | Proper context & logging |
| Zero secrets in logs | Credential hygiene |
| Billing/cleanup plan | Prevents lingering sandbox spend |

**Do not provision real RDS or OSS instances** for this smoke test.

## 32. Lab 3: Migrating `@Scheduled` and Proving No Double Execution

**Goal:** Compare Spring local timers, SchedulerX takeover, and Broadcast auto-sync behavior.

### 32.1. Observation Processor

~~~java
@Service
public class LocalHeartbeatTask {
    private static final org.slf4j.Logger LOG =
            org.slf4j.LoggerFactory.getLogger(LocalHeartbeatTask.class);

    @Scheduled(cron = "0 0/5 * * * ?")
    public void execute() {
        LOG.info("Heartbeat from one Spring application instance");
    }
}
~~~

*Place this standalone class in its own source file with real imports; it logs safely without mutating data.*

### 32.2. Compare Three Configurations

| Configuration | Pods | Expected behavior |
| --- | ---: | --- |
| Starter present, **takeover disabled** | 3 | Spring local timer fires on **all three** |
| Takeover enabled, SchedulerX job **Broadcast** | 3 | SchedulerX dispatches to **all three** |
| Takeover enabled, SchedulerX job **Standalone** | 3 | One worker runs per logical trigger |

### 32.3. Procedure

1. Run local `@Scheduled` across three staging replicas and count log entries.
2. Set `spring.schedulerx2.task.scheduling.scheduler=schedulerx` and create a `SpringSchedule` job for the class/method.
3. Verify no custom `SchedulingConfigurer` overrides the scheduler; review if present.
4. Test **Broadcast** and observe all three workers executing.
5. Switch to **Standalone**, re-run, and confirm only one worker executes per trigger.
6. Kill the selected sandbox worker mid-run to observe retry/failover policy.
7. Only swap in real business processors with idempotency after team review.

### 32.4. Acceptance Criteria

Learners can explain why **auto-sync defaults to Broadcast per docs**, why Standalone still permits duplicate side effects across retries, and why **local timers must never coexist with SchedulerX-managed runs** unless duplicate-safe.

## 33. Lab 4: Designing an Idempotent Order-Expiration Job

**Goal:** Ensure crashes/retries never transition an order twice or emit duplicate events.

### 33.1. Sandbox Data

~~~sql
INSERT INTO orders_demo (order_id, status, expires_at) VALUES
  ('order-a', 'PENDING', '2026-11-29 01:00:00'),
  ('order-b', 'PAID',    '2026-11-29 01:00:00'),
  ('order-c', 'PENDING', '2026-11-30 01:00:00');
~~~

Run only **after initializing Section 18 sandbox tables**. Set `businessCutoff=2026-11-29 02:00:00` with a unique transition key per order.

### 33.2. Expected First-Pass Outcome

| Order | Before | After | New event |
| --- | --- | --- | --- |
| `order-a` | PENDING, expired | EXPIRED | `OrderExpired(order-a)` |
| `order-b` | PAID | PAID | None |
| `order-c` | PENDING, not expired | PENDING | None |

### 33.3. Simulating Retry

1. Worker A processes `order-a` and **commits** RDS + outbox.
2. Simulate Worker A crashing or losing ACK before returning `ProcessResult`.
3. Worker B retries the chunk containing `order-a` and `order-b`.
4. Conditional UPDATE on `order-a` returns **affected rows = 0**, inserting no duplicate outbox row.
5. If the outbox publisher re-sends the event, the consumer deduplicates on `eventId`.
6. Verify DB state and outbox row counts directly rather than relying solely on SchedulerX instance status.

### 33.4. Fault Analysis Exercise

If `UPDATE orders_demo ... WHERE status='PENDING'` became an unconditional `UPDATE`, how could duplicate outbox events occur? If replacing update with `DELETE + INSERT`, what transaction isolation would be required? For strictly once-per-recipient emails, maintain a **notification idempotency ledger** keyed by `invoiceId/reminderStage` rather than SchedulerX `jobInstanceId`.

## 34. Lab 5: Sharding, Checkpoints, and MapReduce

**Goal:** Partition 10,000 customer IDs into non-overlapping chunks and test retry resilience.

### 34.1. Shard Assignment

Assuming 4 shards with `customer_shard` populated via a stable, indexed partition function:

| Shard ID | Logical rule | Nominal worker | Chunk IDs |
| --- | --- | --- | --- |
| 0 | `stableHash(customerId) mod 4 = 0` | A | s0-c00... |
| 1 | `stableHash(customerId) mod 4 = 1` | B | s1-c00... |
| 2 | `stableHash(customerId) mod 4 = 2` | A | s2-c00... |
| 3 | `stableHash(customerId) mod 4 = 3` | C | s3-c00... |

**This mapping is logical only**—SchedulerX may reassign shards dynamically on worker churn or failover. Never persist "Worker A permanently owns shard 0" in the database.

### 34.2. Lab Tasks

1. Generate 100 synthetic customer IDs and apply one consistent stable hash function.
2. Partition into shard `Set`s and verify **union = 100** and **pairwise intersection = 0**.
3. Increase `shardCount` 4 → 8 and measure how many IDs migrate; explain why checkpoints need `partitionVersion`.
4. Under the Map model, divide 10,000 IDs into **20 PageTasks × 500**, passing only begin/end IDs in payloads.
5. Persist `chunkId/businessDate/status` checkpoints and re-run a finished chunk—verify **zero duplicate effects**.
6. Simulate a worker crash and watch failed subtasks move to surviving workers.
7. Measure peak RDS connections across per-worker concurrency=1/2/5 and explain pool impact.
8. If adding reduce, return only small **counts/checksums**, never a 10,000-element ID list.

### 34.3. Acceptance Criteria

| Assertion | Expected |
| --- | --- |
| Disjoint shards | Every one of 100 IDs lands in exactly one shard |
| Complete coverage | Union equals all IDs |
| Chunk retry | Business ledger adds zero duplicate rows |
| Accurate checkpoints | Never marked completed before TX commits |
| Worker scaling | Identical data correctness across worker counts |
| Rate/cost safety | Stays within RDS/OSS/SchedulerX limits |

## 35. Lab 6: Workflow DAG and Incident Drill

**Goal:** Design the revenue pipeline DAG on paper first, then verify in an authorized sandbox.

### 35.1. Design

~~~text
prepare_orders (A)
  ├─ aggregate_sales (B) ─┐
  └─ validate_refunds (C) ┤
                         └─ reconcile_totals (D)
                             └─ export_to_oss (E)
                                 └─ notify_dashboard (F)
~~~

**A–F** can span one or multiple application groups; edges express execution order without granting data permissions.

### 35.2. Run Once and Publish

1. Create the workflow in **Workflow Management**, configuring sandbox cron and timezone.
2. **Import/Create jobs** A–F without introducing directed cycles.
3. For DAG-only jobs B–F, set **Time Type = `none`**.
4. Trigger **Run Once**; confirm B and C run after A, and D waits for both B and C.
5. Inspect Instance Diagram; simulate D failing and confirm E and F remain unstarted.
6. Practice **Rerun node only** on D or **Rerun node and downstream**, proving export/notification idempotency.
7. **Publish** recurring schedules only with data owner/SRE approval.

### 35.3. SLAs and Critical Path

Assume durations:

| Node | Duration |
| --- | ---: |
| A | 20 min |
| B | 35 min |
| C | 50 min |
| D | 20 min |
| E | 15 min |
| F | 5 min |

After A, B and C run **in parallel**. Critical path:

\[
20+\max(35,50)+20+15+5=110\ \text{minutes}.
\]

Starting at **02:00** with zero queue or network overhead finishes earliest at **03:50**, leaving 4h 10m theoretical margin before an **08:00** SLA—still account for queueing, retries, source arrival lag, and data validation.

### 35.4. Incident Drills

| Incident | Expected handling |
| --- | --- |
| A fails | B–F wait cleanly; no bad data published |
| B succeeds, C fails | D does not launch; alerts fire |
| D fails mid-DB work | Idempotent rerun via business key |
| E uploads OSS object then loses ACK | Retry checks manifest/checksum; avoids unbounded duplicates |
| F sends notification then times out | Notification ledger blocks duplicates |
| Worker for E hits OOMKilled | Checkpoint/retry runs on healthy worker |
| E overruns next cron tick | Concurrency/missed-run policy handles overlap |
| New workflow unpublished | Run Once works manually; cron stays inactive |

### 35.5. Lab Report

Record `workflowId`, `wfInstanceId`, child `jobInstanceId`s, `businessDate`, per-node statuses, output manifests, and DAG diagrams/evidence—excluding `appKey`, tokens, and real user data.

## 36. SchedulerX and Microservices Test Matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| SX01 | Starter added without takeover config | Local Spring `@Scheduled` still runs |
| SX02 | `task.scheduling.scheduler=schedulerx` enabled | Managed scheduling runs without double-execution |
| SX03 | Missing `@EnableScheduling` in SpringSchedule integration | Caught per prerequisites |
| SX04 | Auto-sync 3 Spring Pods | Defaults to Broadcast per docs |
| SX05 | Switch job Broadcast → Standalone | Single logical execution on chosen worker |
| SX06 | Custom `SchedulingConfigurer` overrides scheduler | Caught unwanted local timer running |
| SX07 | Wrong `groupId` | Fails to join intended application |
| SX08 | Wrong Namespace ID | Registration error; refuses execution |
| SX09 | Wrong Region endpoint | Zero connected workers |
| SX10 | Bad or rotated `appKey` | Auth failure and alert |
| SX11 | Missing `JavaProcessor` FQCN on classpath | `ClassNotFoundException` |
| SX12 | `@Component` processor hit by bean/proxy bug | Caught via Spring bean/AOP checks |
| SX13 | `JavaProcessor` returns `ProcessResult(true)` | Job instance marks Success |
| SX14 | Returns `ProcessResult(false, reason)` | Job fails and applies retry policy |
| SX15 | Uncaught exception in processor | Not swallowed into Success |
| SX16 | `cron=0 0 2 * * ?` | Fires accurately in configured timezone |
| SX17 | T-1 `businessDate` when job delays to 03:00 | Does not shift partition to actual run date |
| SX18 | 5-second interval job | Uses `second_delay`/compatible version |
| SX19 | `one_time` job finishes | Does not rely on infinite auto-retained history |
| SX20 | `Concurrency=1`, 75-min job scheduled hourly | Missed/skipped run triggers alert and backfill |
| SX21 | Standalone worker crashes post-DB commit | Safe idempotent retry, zero duplicate writes |
| SX22 | Broadcast 3 workers refreshing cache | All three workers execute once |
| SX23 | Broadcast set on invoice generator | Caught producing duplicate business effects |
| SX24 | Sharding 4 shards over 100 records | Complete union, empty intersection |
| SX25 | Changing `shardCount` 4 → 8 between runs | Uses `partitionVersion`/checkpoint migration |
| SX26 | Java vs. MySQL using different hash algorithms | Caught via shard mismatch test |
| SX27 | SQL OFFSET scan over mutable table | Caught dropping/duplicating shifting rows |
| SX28 | MapReduce task payload > 64 KB | Split into chunk/batch references |
| SX29 | `ProcessResult.result` > 1,000 bytes | Return only metadata/checksum; persist payload externally |
| SX30 | Visual MapReduce exceeds edition subtask cap | Narrow scope or switch mode/edition |
| SX31 | Failover on already-committed MapReduce subtask | Business ledger stays duplicate-free |
| SX32 | RDS unique transition key conflict | Reuses prior result, skips duplicate event |
| SX33 | Worker reports Success yet source was empty | Caught by data quality gate |
| SX34 | MapReduce master heap pressure | Trim result payloads and parallelism |
| SX35 | Cyclic workflow DAG | Rejected before deployment/publish |
| SX36 | Workflow-only job retaining its own cron | Caught causing duplicate triggers; switch to `none` |
| SX37 | A succeeds, B fails, C depends on A and B | C blocked until all prerequisites succeed |
| SX38 | Unpublished workflow | Manual Run Once works; auto cron off |
| SX39 | Rerun node and downstream after error | Zero duplicate invoices/reports/alerts |
| SX40 | Worker Pod OOMKilled | Incident logged, exact chunk retried |
| SX41 | RAM user lacks log read access | Granted least-privilege read access, not admin |
| SX42 | SLS logs leak `appKey`/JWT | Fails security review |
| SX43 | Worker flagged busy (CPU/mem/disk) | Alerts fire, throttles batch rather than disabling guard |
| SX44 | 3 workers, 5 Standalone, 5 non-standalone enabled | Computes 20 Hosting CUs per example |
| SX45 | Professional tier running two `second_delay` jobs daily | Scheduling CUs billed per minute as documented |
| SX46 | App scales 3 → 6 workers with sharded job active | Audits Hosting CUs, RDS load, and correctness |
| SX47 | Dev `ApplicationGroup` pointed at prod creds | Blocked by namespace/IAM/secret boundaries |
| SX48 | Run Once on production mutating job | Requires explicit approval, never treated read-only |
| SX49 | Task fails after partial DB commit | Reconciles checkpoints/ledger before retrying |
| SX50 | Historical backfill requested | Uses explicit `businessDate`, replay controls, diff report |

**Acceptance evidence:** `jobId`, `jobInstanceId`, `taskId`/`chunkId`, `businessDate`, namespace/`groupId`/Region, worker count, execution mode, `scheduleTime`, actual start/end, attempts, final state, affected business rows, outbox events, quality gate output, logs/traces, and estimated hosting/scheduling CUs.

## 37. Operations and Incident Recovery Runbooks

### 37.1. Job Failed to Run on Schedule

1. Verify **timezone, calendar, time type, Validate Cron, and effective date**.
2. Confirm the job is enabled under the expected application group and namespace in Task Management.
3. Confirm **connected workers > 0**, not flagged busy, running compatible SDK versions.
4. Check if **`instance concurrency=1`** dropped the run due to an active prior instance.
5. Inspect history: distinguish "no instance created", "queued", "running", and "failed".
6. For workflow jobs, confirm the workflow is **Published** and upstream nodes succeeded.
7. For `@Scheduled`, audit takeover properties, `@EnableScheduling`, custom `SchedulingConfigurer`, and auto-sync mode.
8. Identify missing business windows and **backfill scoped dates** instead of altering Cron schedules globally.

### 37.2. Job Failed After Mutating RDS

1. Capture `jobId`, `jobInstanceId`, `businessDate`, `chunkId`, and attempt number.
2. Inspect RDS transaction ledgers/outbox tables to determine which rows committed.
3. Separate completed vs. incomplete chunks using **business keys**, not scheduler flags alone.
4. For transient infrastructure faults, restore network/health and run **bounded retries** on failed chunks.
5. For code/schema bugs, deploy the fix first and validate replay idempotency in staging.
6. Verify downstream event deduplication if any outbox messages shipped.
7. Run independent reconciliation before marking the logical run `VERIFIED`.

### 37.3. Workers Vanish During an ACK Rollout

1. Inspect Pod status (`Pending/CrashLoopBackOff/OOMKilled/Terminating`), K8s events, and image versions.
2. Check SchedulerX worker registration state, namespace/`groupId`, and DNS/endpoints.
3. Review CPU/memory/cgroup metrics, node evictions, termination grace, and agent logs.
4. If a worker died mid-subtask, check whether failover started and confirm old Pods are not continuing side effects.
5. Lower concurrency if RDS/OSS is overloaded; add workers only when downstream has capacity headroom.
6. Trigger approved catch-up retries preserving business idempotency.

### 37.4. MapReduce Stalled or Climbing Memory

- Check if the root emitted excessive subtasks simultaneously.
- Verify task payloads <= 64 KB and results <= 1,000 bytes.
- Inspect push/pull dispatch, per-worker concurrency, master JVM heap, and reduce caching.
- Look for data skew, uneven ID ranges, or overloaded worker nodes.
- Persist durable checkpoints and shrink batch chunks rather than merely adding RAM over broken design.

### 37.5. Workflow Missing SLA Deadline

1. Open the Instance DAG for the delayed workflow instance.
2. Identify the **critical path**, separating queue/wait time from execution duration.
3. Isolate source/DB bottlenecks instead of blindly adding SchedulerX retries.
4. Prioritize critical-path jobs and pause non-critical workloads per runbook.
5. When rerunning, pick **Rerun node only** or **node and downstream** according to data impact.
6. Run quality/publish verification and notify dashboard consumers if data is stale.
7. Log SLA breach metrics, root cause, billing delta, and automated prevention steps.

## 38. Production Readiness Checklist

### 38.1. Functionality and Scheduling

- [ ] Confirmed SchedulerX fits better than local Spring cron, Quartz, K8s CronJob, or DataWorks.
- [ ] Every job has an owner, business purpose, documented side effects, and data classification.
- [ ] Time type, cron, timezone, calendar, `businessDate` offset, and effective date are reviewed.
- [ ] Schedule passed Validate Cron across month-end and DST edge cases.
- [ ] `@Scheduled` methods have a verified takeover/auto-sync plan; no duplicate local + managed runs.
- [ ] Auto-synced Broadcast jobs audited individually; cluster-singleton jobs switched to Standalone.
- [ ] Workflow-only jobs use `none` so no standalone schedule causes double runs.
- [ ] Missed runs / `concurrency=1` skips are monitored with catch-up procedures.

### 38.2. Workers and Orchestration

- [ ] Region, namespace, `groupId`, `appKey`, and agent SDK versions match compatibility matrices.
- [ ] `JavaProcessor` / `MapJobProcessor` models align with execution modes.
- [ ] Connected worker counts and ACK/ECS health are monitored continuously.
- [ ] VPC/SG/DNS/ports support both SchedulerX endpoints and downstream traffic.
- [ ] Busy thresholds, Pod resource limits, and graceful shutdown windows are tuned.
- [ ] Retries, timeouts, failovers, and per-worker concurrency respect DB connection budgets.
- [ ] Shard keys/hashes, shard counts, chunk sizes, and `partitionVersion` stay stable per logical run.
- [ ] MapReduce payloads and results stay within limits and exclude PII.

### 38.3. Data Integrity and Security

- [ ] RDS conditional writes, unique constraints, and checkpoints are fault-injection tested.
- [ ] EventBridge/MNS/FC side effects carry unique `event_id`s with consumer deduplication.
- [ ] Rerunning/backfilling the same `businessDate` emits zero duplicate invoices or notifications.
- [ ] Secrets inject via KMS/Secrets Manager—never in properties, Job Parameters, or logs.
- [ ] Least-privilege RAM separates developers, operators, release managers, and data owners.
- [ ] RDS/OSS access uses private endpoints and scoped policies.
- [ ] No unauthenticated API triggers exist for mutating jobs.

### 38.4. Observability, SLAs, and FinOps

- [ ] Task/Workflow history, SLS logs, traces, and job metrics are enabled per edition needs.
- [ ] Alerts cover failures, timeouts, missing workers, skipped runs, SLA risks, and abnormal retries.
- [ ] Business quality gates and output manifests gate every publication.
- [ ] Runbooks cover worker OOMs, RDS timeouts, missing classes/beans, and stuck MapReduce jobs.
- [ ] Budgets include hosting/scheduling CUs, ACK/ECS compute, RDS/OSS/FC/SLS usage, and alerts.
- [ ] Release rollback plan accounts for separate business data replay when needed.
- [ ] Destructive test jobs run strictly under explicit authorization.

## 39. Common Misconceptions

| Misconception | Consequence | Sound principle |
| --- | --- | --- |
| "Each Pod has `@Scheduled`, so one cron fires once" | Duplicates upon scaling | Spring timers fire locally per instance |
| "Adding SchedulerX starter takes over all Spring jobs" | Local timers keep running | Set `task.scheduling.scheduler=schedulerx` |
| "Auto-synced Spring jobs run on one worker by default" | Broadcast runs across every replica | Audit modes and switch to Standalone |
| "Standalone guarantees an exactly-once DB transaction" | Duplicate effects on retries | Enforce idempotency and conditional writes |
| "Broadcast speeds up batches by auto-splitting rows" | N workers scan identical rows | Only Sharding/MapReduce partition data |
| "4 shards require exactly 4 workers" | Rigid sizing misconceptions | One worker can execute multiple shards |
| "Shard id=0 always lands on Pod A" | Broken worker-affinity assumptions | Shards reassign across worker churn/failover |
| "Java `hashCode` matches MySQL `CRC32`" | Skipped or duplicated records | Use one consistent partitioning algorithm |
| "Adding workers cuts RDS query latency" | Saturates database pools | Cap DB concurrency and connections |
| "`OFFSET` pagination on live tables is lossless" | Missed or double-read rows | Use keyset/range scans or consistent snapshots |
| "Every single row should be a MapReduce subtask" | Dispatch overhead and master OOM | Group into reasonable chunks |
| "MapReduce results can return full JSON reports" | Breaches payload caps | Persist payloads to RDS/OSS; return metadata |
| "Failover guarantees a subtask runs only once" | Duplicate charges or emails | Assume at-least-once; enforce outbox/dedupe |
| "`ProcessResult(true)` proves the output report is accurate" | Silent data corruption under green jobs | Add quality and reconciliation gates |
| "5-field Linux cron fits every SchedulerX job" | Invalid or misfired schedules | Validate against SchedulerX cron syntax |
| "Delayed runs should use `LocalDate.now()` as `businessDate`" | Corrupts target partitions | Derive from instance schedule or explicit inputs |
| "`Concurrency=1` queues every delayed schedule automatically" | Silently drops overlapped runs | Alert on missed runs and backfill explicitly |
| "A 10-second `second_delay` job bills 6 scheduling CUs/min" | Skewed cost estimates | Documented model bills 1 CU/min per job |
| "Jobs only cost money while running" | Overlooked Hosting CUs | Bills enabled jobs × connected workers |
| "Basic Edition includes full SLS tracing automatically" | Missing incident telemetry | Check edition feature matrices |
| "Creating a workflow activates recurring runs immediately" | Zero scheduled triggers | Publish after Run Once tests |
| "Workflows roll back earlier RDS commits on downstream failure" | Leftover inconsistent commits | Use Saga, outbox, and explicit compensation |
| "Scheduling both a standalone cron and a workflow node is harmless" | Duplicate runs | Assign a single trigger owner |
| "Console stop/kill rolls back database side effects" | Committed writes persist | Use checkpoints and compensating actions |
| "`appKey` is not sensitive since it isn't a RAM AccessKey" | Unauthorized worker impersonation | Store in Secrets Manager and rotate |
| "`no worker available` is fixed by adjusting cron time" | Ignores missing registration | Check Region, namespace, endpoint, and `appKey` |
| "Fix `Spring bean not found` by granting `AdministratorAccess`" | Over-privileged account for a code bug | Fix `@Component`, classpath, AOP, and SDK |
| "SLS logs keep forever at zero cost" | PII exposure and runaway spend | Configure retention, redaction, and billing caps |
| "Production `Run Once` is read-only" | Live emails and RDS writes fired | Require approvals and sandbox verification |
| "CI/CD image deploys update Console crons automatically" | Runtime config drift | Version both application code and Console schedules |

## 40. Self-Check Questions

**1. Which Alibaba Cloud service hosts SchedulerX?** **MSE (Microservices Engine)** provides SchedulerX as its distributed job scheduling service using a server–agent model.

**2. What is the key difference between plain `@Scheduled` and SchedulerX?** Plain `@Scheduled` runs locally inside each Spring context; SchedulerX centralizes scheduling, distribution, monitoring, and retry policies.

**3. With three Spring Pods carrying `@Scheduled`, how many times does each cron tick run by default?** Three times, unless coordinated externally or taken over.

**4. Does adding `schedulerx2-spring-boot-starter` immediately hand Spring jobs to SchedulerX?** No; set `spring.schedulerx2.task.scheduling.scheduler=schedulerx`.

**5. Should `@EnableScheduling` be removed during takeover?** No, per Spring jobs integration docs, keep it.

**6. Which mode do auto-synced Spring jobs default to?** **Broadcast**; switch to Standalone for cluster-singleton tasks.

**7. Does Standalone guarantee one physical execution over a job's run?** No; retries or failovers can re-execute work.

**8. What tasks fit Broadcast mode best?** Refreshing local in-memory caches or per-host configuration across every worker.

**9. How does Sharding differ from Broadcast?** Sharding partitions datasets across workers, whereas Broadcast dispatches the entire job to all workers.

**10. Can 10 shards run across only 3 workers?** Yes; workers receive multiple shards.

**11. Why must hash partitioning be deterministic and stable?** So every record maps uniquely to one shard across checkpoints and backfills.

**12. Why avoid `LIMIT/OFFSET` on actively mutating tables?** Inserts and deletes shift row offsets, causing skips or duplicates.

**13. How does `JavaProcessor` report success?** Return `new ProcessResult(true)` per SDK docs.

**14. What do `ProcessResult(false, ...)` or thrown exceptions signal?** Job failure, triggering configured retry and alert rules.

**15. How do `jobId` and `jobInstanceId` differ?** One identifies the job definition; the other identifies a specific execution instance.

**16. Should `getJobParameters()` carry DB passwords?** No, as parameters can appear in logs and Console UIs.

**17. What is the max MapReduce task payload per August 2026 docs?** **64 KB**.

**18. What is the max size of `ProcessResult.result`?** **1,000 bytes**.

**19. Why can the reduce master hit OOM?** Subtask results accumulate in master memory ahead of reduce.

**20. Does Visual MapReduce enforce edition-based subtask limits?** Yes—300 on Basic and 1,000 on Professional per 2026 docs.

**21. Which basic fields form SchedulerX cron expressions?** Seconds, minutes, hours, day-of-month, month, day-of-week, and optional year.

**22. Can a 02:00 T+1 job rely on `LocalDate.now()` at execution time?** No, because worker queuing or backfills shift wall-clock dates.

**23. When `instance concurrency=1` and a job overruns, are new triggers always queued?** No; docs warn overlapping runs may be discarded.

**24. Which time type handles 5-second intervals?** `second_delay` per docs (or consider event-driven messaging for continuous streams).

**25. Do `one_time` jobs retain history like recurring jobs by default?** No; per FAQs, definitions may auto-delete afterward.

**26. What risk occurs when a worker commits DB writes then loses its ACK before retrying?** Duplicate business side effects without idempotency.

**27. How does a conditional update guard order state transitions?** `UPDATE ... WHERE status='PENDING'` yields `affected rows = 1` for only the winning transition.

**28. What does a transactional outbox solve?** Atomicity between DB writes and recording outbound event intents; publishers and consumers must still deduplicate.

**29. Is `jobInstanceId` sufficient as a daily T+1 report idempotency key?** No, because reruns and backfills mint new instance IDs for the same `businessDate`.

**30. Can a SchedulerX workflow span jobs in different application groups?** Yes per docs, subject to namespace/permission checks and dependencies.

**31. What step activates recurring schedules after building a workflow DAG?** Clicking **Publish** after Run Once validation.

**32. Which time type should workflow-only child jobs use?** `none`, preventing duplicate standalone triggers.

**33. If workflow node A succeeds and node B fails, does SchedulerX roll back A's DB data?** No; handle recovery via Saga, outbox, or compensating tasks.

**34. How does Rerun node only differ from Rerun node + downstream?** One re-executes solely the chosen node; the other re-runs the node plus downstream descendants.

**35. Why check `groupId`/namespace/endpoint first on `no worker available`?** Without connected agents, cron tweaks and retries cannot dispatch work.

**36. What is the default for `blockAppStart` per docs?** `true`, halting startup if SchedulerX initialization fails.

**37. Does running a SchedulerX worker on ACK automatically grant RDS/OSS permissions?** No; configure VPC networking, IAM/RAM, and DB credentials explicitly.

**38. How are Hosting CUs calculated?** Enabled Standalone jobs + (Enabled non-standalone jobs × connected workers) per application per docs.

**39. Does Basic Edition bill Scheduling CUs?** Per August 2026 docs, Basic bills only Task Hosting CUs, whereas Professional bills both Hosting and Scheduling CUs.

**40. With 3 workers, 5 Standalone jobs, and 5 non-standalone jobs, how many Hosting CUs?** \(5 + 5\times3 = 20\).

**41. Why does a 10-second `second_delay` job bill differently from cron?** Professional tier docs specify each `second_delay` job incurs 1 Scheduling CU per minute.

**42. Should SchedulerX logs print raw `appKey` or AccessKeys?** No; enforce redaction and secret managers.

**43. Does `ProcessResult(true)` guarantee an OSS file's data integrity?** No; validate manifests, checksums, and data quality gates.

**44. When a Pod hits `OOMKilled` mid-job, what is the safest response?** Inspect DB commits/checkpoints, run bounded retries on incomplete chunks, and reconcile totals.

**45. Why version both processor code and Console schedules in CI/CD?** Code deploys don't update schedules and Console edits don't redeploy images, requiring drift audits.

## 41. Official Alibaba Cloud References

The links below reflect **Alibaba Cloud SchedulerX 2.0 / MSE** documentation published or updated through **2026**. **Regions, Basic/Professional Editions, worker/agent versions, endpoints, SDK APIs, and billing** may change by deployment time—always confirm current Console docs and release notes. Links support study and architecture review, **not permission for unapproved production changes**.

1. [SchedulerX – Connect a Spring Boot application](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/getting-started/connect-a-spring-boot-application-to-schedulerx) – MSE/SchedulerX server–agent, Application ID/`groupId`, namespace, `appKey`, starter, worker settings; updated 2026-09-24.
2. [SchedulerX – Integrate Spring jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/spring-jobs) – `@Scheduled` takeover, starter, `@EnableScheduling`, Broadcast auto-sync default, `SpringSchedule`; updated 2026-09-21.
3. [SchedulerX – FAQ about Spring jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/support/faq-about-spring-jobs) – custom `SchedulingConfigurer`, `JobContext`, Spring task results, and local timer conflicts.
4. [MSE – Spring scheduled jobs](https://www.alibabacloud.com/help/en/mse/user-guide/spring-tasks) – guide to integrating Spring Cloud apps with SchedulerX; updated 2026-06-20.
5. [MSE – Connect a Spring application to SchedulerX](https://www.alibabacloud.com/help/en/mse/developer-reference/connect-a-spring-application-to-schedulerx11-1) – Java/Spring agent setup.
6. [MSE – Connect a Spring Boot application to SchedulerX](https://www.alibabacloud.com/help/en/mse/getting-started/spring-boot-application-access-to-schedulerx) – starter, properties, `appKey`, endpoint.
7. [SchedulerX – Java jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/java-jobs) – Standalone, Broadcast, MapReduce/Shard modes, `JavaProcessor`, `ProcessResult`, kill; updated 2026-08-27.
8. [SchedulerX – Connect a Java application](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/getting-started/connect-a-java-application-to-schedulerx) – Java worker SDK, groups, credentials.
9. [SchedulerX – JobContext parameters](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/jobcontext-parameters) – IDs, timestamps, attempts, shard and workflow contexts; updated 2026-08-07.
10. [SchedulerX – Job management](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/job-management) – task creation, execution modes, scripts, retries, schedules, job parameters.
11. [SchedulerX – Cron](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/cron) – Quartz-like syntax, generator, Validate Cron, timezones; updated 2026-08-26.
12. [SchedulerX – Second-delay scheduling](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/second-delay) – 1–60 second delays and execution stats.
13. [SchedulerX – Advanced parameters for job management](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/advanced-parameters-for-job-management) – job/subtask retries, concurrency, failover, scheduling policies; updated 2026-03-11.
14. [SchedulerX – Job FAQ](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/support/faq-about-job-management) – `no worker`, concurrency drops, one-time history, bean/class errors; updated 2026-09-21.
15. [SchedulerX – MapReduce model](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/mapreduce-model) – `MapJobProcessor`, task/result limits, failover idempotency, master memory; updated 2026-08-26.
16. [SchedulerX – Java distributed computing](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/functions-and-features) – Standalone, Broadcast, Map, MapReduce, Sharding, and retries.
17. [SchedulerX – Workflows](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/workflow-management) – cross-app DAGs, Publish, Run Once, rerun node/downstream, instance graphs; updated 2026-09-21.
18. [SchedulerX – Execution records](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/execution-records) – Professional history and SLS integration.
19. [SchedulerX – Features](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/function) – K8s/XXL-JOB/HTTP/Spring/MapReduce/DataWorks integration.
20. [SchedulerX – Benefits and observability](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/benefits) – alerts, SLS, managed tracing, auditability.
21. [SchedulerX – Billing overview](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/billing-overview-of-schedulerx) – Basic/Professional, hosting/scheduling CUs, `second_delay` billing, free quotas; updated 2026-08-26.
22. [SchedulerX – Server release notes](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/product-overview/schedulerx-server-release-notes) – second-level cron enhancements and release notes.
23. [SchedulerX – HTTP jobs](https://www.alibabacloud.com/help/en/schedulerx/schedulerx-serverless/user-guide/http-jobs) – HTTP triggers without embedding Java processors.
24. [MSE – Connect to SchedulerX over the Internet](https://www.alibabacloud.com/help/en/mse/getting-started/connect-to-schedulerx-over-the-internet-from-an-on-premises-environment) – off-cloud workers and Internet Region settings.
25. [MSE – FAQ about Spring jobs](https://www.alibabacloud.com/help/en/mse/support/spring-task-issues) – troubleshooting local timers, SchedulerX context, and Spring scheduling.

### Summary

SchedulerX brings **centralized schedule governance, worker selection, sharded/MapReduce distribution, DAG workflows, retries, history, alerts, and observability** to Spring Cloud Alibaba systems on ACK and ECS. Pick **Standalone** for singleton logical jobs, **Broadcast** when every Pod must execute, and **Sharding/MapReduce** when datasets cleanly partition.

For every job producing side effects, the golden rule is that **retries and failovers can repeat work**: enforce **business idempotency keys, conditional DB updates, transactional outboxes, checkpoints, and reconciliation**. Production operations count as complete only when **business dates align, data quality passes, logs/alerts cover failures, recovery runbooks exist, and spend stays within budget**—not simply when the Console shows a green status indicator.
