# EMR and Operating the Spark or Hadoop Ecosystem on Alibaba Cloud

An online store generates millions of clickstream, transaction, and operational event records every day. An RDS database serves real-time transactions very well, but it is not the optimal place to run aggregation queries scanning terabytes of history, combining data from OSS, and producing periodic reports. For this workload, an enterprise needs a **distributed data processing platform**: reading large datasets, scheduling jobs, orchestrating resources, managing metadata, detecting errors, and controlling costs.

**Alibaba Cloud E-MapReduce (EMR)** provides a platform to deploy and operate the **Apache Hadoop, Apache Spark, Hive, and YARN** ecosystem along with related tools. As of 2026, EMR offers **EMR on ECS**, **EMR on ACK**, and **EMR Serverless Spark**, each with different operational responsibility boundaries. Choosing the right deployment model is just as important as writing an efficient Spark transformation.

This lesson belongs to the **Data and Analytics Platforms** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, connecting with ECS, VPC, RAM, OSS, RDS, ACK, serverless, DataWorks, Data Lake Formation (DLF), and cost control. The focus is on **designing, deploying, running, and operating recoverable Spark/Hadoop jobs**, rather than merely running a SparkPi example successfully.

> **Scope as of 11/2026:** hands-on examples prioritize **EMR on ECS DataLake** clusters, with alternative tracks for EMR on ACK and EMR Serverless Spark. The example Region is **Singapore (ap-southeast-1)**; availability of each release, cluster type, and feature must be verified in the Console for your actual Region. Bucket names, hostnames, cluster IDs, keys, and prices are placeholders. Cluster creation/deletion, scaling, configuration edits, or permission grants must only be performed in authorized lab accounts with an approved budget.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the **Hadoop ecosystem**, the **Spark execution engine**, and the **EMR management platform**; understand that Spark is not synonymous with classic Hadoop MapReduce.
2. Choose **EMR on ECS, EMR on ACK, or EMR Serverless Spark** based on workload, operational capacity, SLOs, and cost.
3. Explain **Master, Core, and Task node groups**, HDFS NameNode/DataNode, YARN ResourceManager/NodeManager, and Spark Driver/Executors.
4. Select **HDFS, OSS, OSS-HDFS/JindoSDK**, and DLF/Hive metadata appropriate for raw data, shuffles, history, and lifecycle.
5. Create a **DataLake cluster** in a private VPC, determining versions/components, RAM permissions, networking, capacity, and HA.
6. Package and submit a **PySpark ETL job** or **Spark SQL job**, inspect the YARN Application ID, Spark UI/History Server, and verify outputs.
7. Understand **YARN client/cluster deploy modes**, job concurrency, scheduling with DataWorks/EMR Workflow, and idempotent replay.
8. Diagnose **Pending states, OutOfMemory, skew, shuffle spill, small files, AccessDenied, and metadata drift**; tune Spark and Task node auto scaling.
9. Design security, observability, backup, DR, and **TCO** formulas for EMR aligned with real operational responsibilities.

## 2. How Do EMR, Hadoop, and Spark Differ?

These three terms frequently appear together, yet they address different layers:

| Layer | Component | Responsibility |
|---|---|---|
| Cloud platform | Alibaba Cloud **EMR** | Provisions, manages, and monitors clusters/engines; integrates cloud services |
| Cluster resource manager | **YARN** or **Kubernetes** | Allocates CPU/memory, schedules containers/pods, shares resources |
| Distributed computation | **Spark**, Hadoop MapReduce, Hive/Tez | Executes DAGs/jobs across multiple nodes |
| Storage | **HDFS**, **OSS**, **OSS-HDFS** | Persists data and serves reads/writes |
| Metadata/catalog | Hive Metastore or **DLF** | Manages databases, tables, schemas, partitions, and discovery |
| Query/user interface | Spark SQL, Hive, Trino, Kyuubi, notebooks | Enables SQL/ETL development and data exploration |
| Orchestration | **DataWorks**, EMR Workflow | Schedules runs, dependencies, retries, alerts, and lineage when supported |

### 2.1 Hadoop Is Not Just MapReduce

The Hadoop ecosystem includes **HDFS** for distributed storage, **YARN** for resource management, and **MapReduce** as one compute framework. **Apache Spark** uses its own in-memory/dataflow engine and can run **on YARN**, Kubernetes, or other environments; Spark reads/writes HDFS and OSS without requiring every Spark job to use the MapReduce engine.

~~~mermaid
flowchart TB
  DEV["Data Engineer / DataWorks"] --> EMR["Alibaba Cloud EMR management"]
  EMR --> MASTER
  subgraph EMRCLUSTER["EMR on ECS DataLake cluster"]
    MASTER["Master: ResourceManager, NameNode, management"]
    CORE["Core: HDFS DataNodes + YARN NodeManagers"]
    TASK["Task: elastic NodeManagers + compute"]
    MASTER --> CORE
    MASTER --> TASK
  end
  DEV --> SPARK["Spark SQL / PySpark / Spark JAR"]
  SPARK --> YARN["YARN application manager"]
  YARN --> DRIVER["Driver"]
  DRIVER --> EXE["Executors"]
  EXE --> HDFS["HDFS if configured"]
  EXE --> OSS["OSS / OSS-HDFS via JindoSDK"]
  SPARK --> DLF["Hive Metastore / DLF"]
~~~

**Note:** which services run on which nodes depends on the EMR release, HA topology, and cluster choices; the diagram is logical. For instance, Spark runs via YARN here, whereas on EMR on ACK **Kubernetes** schedules Pods, and EMR Serverless Spark abstracts away most of this infrastructure.

### 2.2 Spark Execution Model

When submitting a Spark application:

1. **Driver** creates the SparkSession/SparkContext and builds a DAG from transformations.
2. An **action** such as write/count/collect triggers Spark to plan stages and tasks.
3. **Scheduler** allocates executors/containers based on resources and runs tasks across partitions.
4. A stage boundary may involve a **shuffle** (exchanging data across executors), causing substantial network and disk I/O.
5. Outputs are written to OSS/HDFS/databases, and the driver records success or failure status.

~~~text
PySpark job:
  read Parquet → filter → groupBy → aggregate → write Parquet
                   │            │
                   │            └── shuffle by group key
                   └── predicate pushdown can reduce bytes read

Driver: coordinates, builds DAG, receives status
Executors: compute over partitions using CPU/heap/shuffle disk
YARN: allocates containers for driver/executors depending on deploy mode
~~~

**A succeeded job does not guarantee accurate business results.** You must verify row counts, monetary totals, partitions/dates, schemas, late arrivals, and duplicate prevention across retries.

## 3. Choosing an EMR Deployment Model

Per Alibaba Cloud documentation updated September–October 2026, EMR offers three primary tracks for Spark/Hadoop:

| Criterion | **EMR on ECS** | **EMR on ACK** | **EMR Serverless Spark** |
|---|---|---|---|
| Compute | Dedicated ECS node groups for EMR | Shared ACK/Kubernetes cluster | Alibaba Cloud-orchestrated Spark compute |
| Spark/Hadoop runtime management | **Semi-managed**: ops team still tunes open-source services | **Semi-managed**: manages container/resource isolation + data components | **Fully managed** Spark compute/service |
| Ecosystem | Hadoop/YARN/HDFS/Spark/Hive/Trino/Flink per release | Supported Spark/Presto and services on Kubernetes | Spark SQL, PySpark, JAR, notebooks, Spark Submit |
| Lake storage | HDFS or OSS/OSS-HDFS | OSS + DLF and cloud-native storage | OSS + catalog/lakehouse integrations per workspace |
| Scheduling | EMR Workflow, DataWorks/YARN | EMR/ACK jobs, Kubernetes tooling | Workspace applications/SQL/workflows/resource queues |
| Resource optimization | Core/Task node groups, Task auto scaling | ACK node/Pod scaling, quotas/priorities | Service-managed elasticity, queue/resource settings |
| System customization flexibility | Greater SSH/node-level configuration | Container image/Pod configuration | Limited OS admin, focused on Spark jobs |
| Best suited for | Existing Hadoop estates, broad components, engine control | Existing ACK clusters pooling online/offline compute | Spark-only workloads with minimal cluster management |
| Key risks | Idle clusters, config drift, Node/HDFS ops | Resource contention with online apps | Quotas, startup time, compatibility, per-job compute cost |

**Do not call EMR on ECS "fully managed" in the sense of zero Hadoop operations.** EMR manages cluster lifecycles, while users remain responsible for capacity, tuning, data protection, incident handling, and runtime configuration. See [EMR overview](https://www.alibabacloud.com/help/en/emr/product-introduction-1) and [deployment model selection](https://www.alibabacloud.com/help/en/emr/product-form-selection).

### 3.1 Quick Selection Rule

~~~mermaid
flowchart TD
  A["Need Hadoop ecosystem / HDFS / many components?"] -->|Yes| ECS["EMR on ECS DataLake"]
  A -->|No, mainly Spark| B{"Already have ACK and want shared compute?"}
  B -->|Yes| ACK["EMR on ACK, isolate online/offline quotas"]
  B -->|No| SERV["EMR Serverless Spark"]
  ECS --> C["Evaluate Core/Task, VPC, OSS-HDFS, HA"]
  ACK --> D["Evaluate K8s scheduling, isolation, network"]
  SERV --> E["Evaluate workspace, resource queues, job compatibility"]
~~~

For greenfield daily OSS ETL using **Spark** only, evaluate **Serverless Spark first**. Where existing Spark, Hive, YARN, HDFS, and custom ecosystem tools are required, an **EMR on ECS DataLake cluster** remains suitable if your team has O&M capability.

### 3.2 Cluster Types in EMR on ECS

Available choices may include **DataLake**, **DataFlow**, **OLAP**, **DataServing**, and **Custom** depending on version. For historical data + Spark/Hive, **DataLake** is the recommended path for new projects; **classic Hadoop clusters** are classified by Alibaba Cloud as a legacy migration path and should not be chosen by default for greenfield builds. Exact component lists depend on version (EMR 3.x/5.x, patch releases); verify **Spark 3, Hive/Trino, OSS-HDFS, JindoCache, Ranger, and DLF** on your chosen release. See [EMR cluster scenarios](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/select-a-business-scenario) and [DataWorks EMR nodes](https://www.alibabacloud.com/help/en/dataworks/user-guide/development-process-of-an-emr-node-in-dataworks).

## 4. Node Group Structure of EMR on ECS

**Master**, **Core**, **Task**, and **Gateway** nodes serve distinct roles:

| Group | Typical Functions | Arbitrary Scaling? | Principles |
|---|---|---|---|
| **Master** | Management, NameNode, ResourceManager, Hive Metastore/control services | Not like Task | Prioritize HA, adequate RAM/CPU; do not run heavy ad-hoc jobs here |
| **Core** | HDFS DataNodes, YARN NodeManagers, and storage/compute | Scale-in requires data decommission | Never delete arbitrarily when HDFS holds data |
| **Task** | YARN NodeManagers and elastic compute | Usually the **primary auto-scaling target** | Ideal for batch bursts; avoid storing durable data |
| **Gateway** | Clients, `spark-submit`, tools, entrypoints | Per topology and EMR version | Do not overload gateway with all drivers when cluster mode is available |

**Some cluster modes lack all four groups or arrange components differently**, so inspect the deployment topology for your exact EMR release.

### 4.1 YARN and Spark Driver/Executor

~~~text
Hadoop/YARN:
  ResourceManager → ApplicationMaster → NodeManagers → containers

Spark on YARN, cluster mode:
  spark-submit from gateway
    → YARN application
    → Driver inside a YARN-managed container
    → Executors in YARN containers
    → Driver/executor logs in YARN/History Server

Spark on YARN, client mode:
  Driver runs on the node invoking spark-submit
    → Connects to executors on YARN
    → Submitting node must remain alive and reachable throughout the job
~~~

For **jobs submitted to YARN by the DataWorks scheduler**, Alibaba Cloud documentation emphasizes **cluster mode**, avoiding client mode for scheduled jobs so YARN manages the driver. See [Submit jobs through DataWorks](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/submit-jobs-through-alibaba-cloud-dataworks).

### 4.2 HDFS Replication, Decommission, and Data Responsibility

HDFS splits files into blocks across DataNodes with a replication policy, yet **replicas are not backups**. Scaling in Core nodes that store blocks requires **decommissioning**, sufficient free capacity, and time to relocate blocks; abrupt scale-ins can cause missing block replicas and job failures. When long-term data lives on OSS/OSS-HDFS, you can decouple Task compute nodes and reduce local HDFS dependencies, though **shuffles/local spills still require disks**.

## 5. Choosing Storage: HDFS, OSS, or OSS-HDFS?

| Criterion | **HDFS** | **OSS Object Storage** | **OSS-HDFS (JindoFS)** |
|---|---|---|---|
| Storage location | Local/data disks of HDFS DataNodes | OSS buckets/objects | OSS-backed data lake with HDFS-compatible API/metadata |
| Durability on cluster deletion | Depends on separate protection/backups; can be lost | Data independent of compute cluster | Data persists outside compute if bucket/lifecycle preserved |
| Interface | `hdfs://` NameNode, Hadoop FS | `oss://` via JindoSDK/connector | `oss://` with `oss-dls` OSS-HDFS endpoint |
| Semantics | Block filesystem/renames tailored for HDFS | Object semantics; renames can require copy/list | Provides HDFS-compatible operations within documented limits |
| Compute and storage scaling | Coupled with Core nodes | Decoupled | Decoupled while supporting HDFS applications |
| Best suited for | Legacy HDFS workloads, designed shuffles/checkpoints | Lake raw/curated, Parquet, Iceberg | Lakehouses needing near-HDFS semantics and Hadoop integration |

**JindoSDK** comes preinstalled in EMR clusters and accesses OSS or OSS-HDFS via the Hadoop FileSystem API. Differing endpoints/prefixes do not make all operations equal in performance and cost: **renaming/copying large directories** on object storage can trigger thousands of requests. Documentation advises caution when using JindoSDK on buckets with OSS versioning enabled in certain engine/version combinations. See [Hadoop Shell for OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/use-hadoop-shell-commands-to-access-oss-or-oss-hdfs) and [OSS/OSS-HDFS overview](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/oss-or-oss-hdfs/).

### 5.1 Path Examples and Permission Verification

~~~bash
# Run on an EMR lab gateway with JindoSDK and granted roles.
# Replace placeholders YOUR_BUCKET and region endpoint accurately.

hadoop fs -ls oss://YOUR_BUCKET/bronze/

# OSS-HDFS path using the region-matched oss-dls domain.
hadoop fs -ls oss://YOUR_BUCKET.ap-southeast-1.oss-dls.aliyuncs.com/

# Traditional HDFS, if HDFS is installed and defaultFS is configured.
hadoop fs -ls /user/
~~~

Never hardcode AccessKey IDs/Secrets in source code, shell scripts, or Hadoop XML files. Use **ECS/EMR RAM roles** with tightly scoped OSS policies; for multi-user environments, evaluate Ranger and RAM role mapping per product support.

### 5.2 Lake Zoning and Formats

~~~text
oss://lake-demo/
  bronze/orders_ingest_date=2026-11-29/   raw append-only
  silver/orders_business_date=2026-11-28/  cleaned/deduplicated
  gold/daily_revenue/dt=2026-11-28/        trusted aggregates
  checkpoints/orders_stream/              offsets/state (isolate permissions)
  logs/spark-history/                      driver/event logs
~~~

**Bronze/Silver/Gold** is an architectural convention; it does not automatically create ACLs, catalogs, or transaction semantics. To support ACID reads/writes, schema evolution, and incremental updates, evaluate **Iceberg, Hudi, or Paimon** per supported versions and catalogs. **Parquet** cuts bytes scanned for columnar queries, yet a directory of Parquet files alone lacks transaction metadata like a lakehouse table format.

### 5.3 Metadata: Hive Metastore and DLF

**Data Lake Formation (DLF)** or **Hive Metastore** manages schemas, partitions, and table locations. Data files sitting in OSS/HDFS **do not automatically form a complete catalog**. Spark SQL can read a path directly, but a data catalog enables discovery/governance and shared definitions across engines. Define **table ownership, schema versioning, partition repair/sync, and authorization**; never mistake DLF for a backup of underlying data files.

## 6. Designing an EMR DataLake Cluster Before Clicking Create

### 6.1 Resource Preflight

- Account has **EMR service activated** with service/cluster authorization roles granted per docs.
- Identified **Region, VPC, vSwitches (across AZs), security groups**, private OSS endpoints, DNS, and routes.
- Sufficient **ECS quotas, vCPUs, IPs, and disk quotas/inventory** per zone; select at least 2–3 fallback instance types for auto scaling.
- Private OSS buckets exist for input/output/logs with scoped IAM policies (Get/List bronze, Put silver/gold/logs).
- DLF or Hive Metastore selected; DataLake table formats and schema policies decided.
- **Budget alerts** configured across ECS nodes, EMR service, storage, log service, DLF, workflows, and outbound traffic.
- Selected a supported EMR release and checked the **Spark/Scala/Python/Hadoop/JindoSDK** version matrix.

### 6.2 Node Size Planning

Illustrative layout for an ETL job running 2 hours nightly:

| Group | Lab Example | Rationale |
|---|---|---|
| Master | HA depending on budget and SLO; avoid single master in production | Metadata, service coordination |
| Core | Sized for HDFS if local storage used; minimal per product if OSS-centric | Hadoop runtime, NodeManager |
| Task | Pay-as-you-go group scaling with workload | Spark executor capacity; scales down after batch |
| Gateway | Managed submission/maintenance entrypoint | Avoid running long ETL on personal workstations |

**Never prescribe a fixed node count/size as universal advice for every workload**; size based on Spark memory, CPU cores, source throughput, shuffle volume, storage retention, concurrency, and budget. For production, plan Master HA/multi-zone, disk/node failures, SLAs, and recovery.

### 6.3 Resource Control Mechanisms

YARN queue/capacity scheduling (when configured) separates **batch ETL** from **interactive SQL**, preventing one job from monopolizing the cluster. Set per-team quotas, max running applications, priorities, and timeouts. When Spark 3 uses dynamic allocation, ensure external shuffle services or shuffle tracking/remote shuffle are configured properly for your release; never flip a flag while ignoring shuffle resources and executor reclamation.

## 7. Creating an EMR on ECS DataLake Cluster

### 7.1 Console Workflow

1. Navigate to **Alibaba Cloud E-MapReduce → EMR on ECS → Create Cluster**, and choose your Region/resource group.
2. Select **DataLake** for Spark/Hive/Hadoop workloads. Do not default to legacy Hadoop cluster types for greenfield builds.
3. Choose a supported **EMR release** and a Spark version compatible with your code/JARs, Python, Hadoop connectors, and Iceberg/Hudi/Paimon.
4. Select **VPC/vSwitch** in the same Region as OSS and data sources; open only required security group rules. Prefer **private access** and gateway/bastion access over assigning public IPs to Master nodes.
5. Enable **high availability** for critical production workloads when budgets/requirements apply; size Master/Core/Task nodes, instance classes, disk types, and capacities to match workload.
6. Select only genuinely required services such as HDFS/OSS-HDFS, YARN, Spark 3, Hive, and DLF-Auth/Ranger per features and dependencies. Avoid installing every engine just to test one PySpark job.
7. Configure billing (subscription/pay-as-you-go), **resource tags**, log/audit settings, service-linked roles/permissions, and auto-scaling policies if applicable.
8. Review resources and pricing. Create the cluster, wait for **Running** status, and open **Services → Status** to check components.
9. Verify DataLake storage, metastore, private OSS networking, and IAM before loading data or submitting jobs.

**No step here automatically alters real account networking or RAM**; workflows require an authorized operator and change control. A cluster reaching Running status does not prove **Spark has permission to read buckets or write Gold tables**.

### 7.2 Preflight Before the First Job

~~~bash
# Run on a LAB gateway/master with Hadoop/Spark clients installed.
# Read-only configuration and dependency checks; do not alter configs arbitrarily.

whoami
java -version
python3 --version
spark-submit --version
hadoop version
hadoop getconf -confKey fs.defaultFS
yarn node -list
yarn application -list
hadoop fs -ls oss://YOUR_BUCKET/bronze/
~~~

If the cluster uses **OSS-HDFS**, replace the path with the appropriate OSS-HDFS endpoint. Commands may require logging into Master/Gateway with an authorized account via Cloud Shell/SSH depending on cluster type and granted permissions.

### 7.3 Inventory Record

~~~yaml
# Illustrative operational record, not an Alibaba Cloud OpenAPI request.
system: orders-analytics
environment: lab
region: ap-southeast-1
emr_type: on-ecs
cluster_scenario: DataLake
product_version: "<EMR_RELEASE_CHOSEN>"
spark_version: "<SPARK_VERSION>"
vpc: "<VPC_ID>"
owner: data-platform
storage:
  raw: "oss://YOUR_BUCKET/bronze/"
  curated: "oss://YOUR_BUCKET/silver/"
  reporting: "oss://YOUR_BUCKET/gold/"
metadata: "DLF_OR_HIVE_METASTORE"
job_logs: "oss://YOUR_BUCKET/logs/spark-history/"
compute:
  task_node_group: "<NODE_GROUP_ID>"
  scaling_policy: "REVIEWED"
security:
  ram_role: "<RAM_ROLE_NAME>"
  ranger_policy: "REVIEWED"
operations:
  incident_channel: "<INTERNAL_CHANNEL>"
  backup_restore_drill: "PENDING"
~~~

Store this metadata in an approved CMDB/IaC repository; **never store secret values**. This inventory enables fast root-cause tracking if an ETL suddenly slows from 20 minutes to 2 hours after a Spark upgrade.

## 8. Sample Spark ETL Lab: Daily Revenue Aggregation

**Problem:** the order system keeps authoritative transactions in RDS; an authorized pipeline exports **PII-free** data to OSS Bronze. Spark reads CSV (for lab simplicity), validates schemas/amounts/statuses, aggregates revenue by **`business_date`**, and writes Parquet for BI consumption.

### 8.1 Input Data

Create a small lab file in OSS:

~~~csv
order_id,business_date,status,amount,currency
o-1001,2026-11-28,PAID,150000.00,VND
o-1002,2026-11-28,PAID,225000.00,VND
o-1003,2026-11-28,CANCELLED,50000.00,VND
o-1004,2026-11-29,PAID,320000.00,VND
o-1005,2026-11-28,PAID,125000.00,VND
~~~

Expected revenue for **2026-11-28**: 150,000 + 225,000 + 125,000 = **500,000 VND**. CANCELLED orders are excluded. This example omits refunds, taxes, and currency conversions, so **do not use it as a real accounting report**.

### 8.2 Self-Contained PySpark Script

~~~python
# daily_orders.py
# Illustrative Python/PySpark script for Spark 3 on an EMR lab.
# Input: validated CSV directory; Output: a fresh path for each job run.
import sys
from pyspark.sql import SparkSession, functions as F, types as T

if len(sys.argv) != 3:
    raise SystemExit("Usage: daily_orders.py INPUT_PATH OUTPUT_PATH")

input_path = sys.argv[1]
output_path = sys.argv[2]

spark = (
    SparkSession.builder
    .appName("orders-daily-revenue-lab")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.adaptive.enabled", "true")
    .getOrCreate()
)

schema = T.StructType([
    T.StructField("order_id", T.StringType(), False),
    T.StructField("business_date", T.StringType(), False),
    T.StructField("status", T.StringType(), False),
    T.StructField("amount", T.DecimalType(18, 2), False),
    T.StructField("currency", T.StringType(), False),
])

raw = (
    spark.read
    .option("header", "true")
    .option("mode", "FAILFAST")
    .schema(schema)
    .csv(input_path)
)

typed = raw.withColumn("dt", F.to_date("business_date", "yyyy-MM-dd"))
invalid = typed.filter(
    F.col("order_id").isNull()
    | F.col("dt").isNull()
    | F.col("amount").isNull()
    | (F.col("amount") < F.lit(0))
    | (~F.col("status").isin("PAID", "CANCELLED", "PENDING"))
    | (F.col("currency") != F.lit("VND"))
)

# count() incurs a scan; suitable for small lab inputs.
invalid_count = invalid.count()
if invalid_count:
    raise ValueError("Input validation failed: invalid rows detected")

# Production needs controlled deduplication by order ID + state version
# plus refund/chargeback handling per business contract.
paid = typed.filter(F.col("status") == "PAID")
report = paid.groupBy("dt", "currency").agg(
    F.countDistinct("order_id").alias("paid_orders"),
    F.sum("amount").alias("revenue")
)

# Write only to a new LAB/RUN output prefix to avoid overwriting production.
report.write.mode("errorifexists").parquet(output_path)
spark.stop()
~~~

**Checkpoints:**

- **DecimalType** avoids floating-point representation errors for currency, though currency handling and business rounding rules are still required.
- **FAILFAST** catches malformed CSV rows; business validation must still check statuses, amounts, dates, duplicates, and late events.
- **`countDistinct(order_id)`** only avoids double-counting duplicate IDs; **`sum(amount)`** will still double-count revenue if the source contains duplicate PAID rows. Production must deduplicate cleanly **before aggregating**.
- **`mode(errorifexists)`** prevents accidental overwrites of the same output path; a mid-job failure can leave partial files requiring cleanup/recovery logic.
- **Never call `collect()`** on large datasets to pull all data to the driver; use bounded collects only in small tests when needed.

### 8.3 Submitting the Job to YARN

~~~bash
# On an EMR on ECS gateway/master with Spark/Hadoop configured.
# Place daily_orders.py in a user-owned LAB path.
# Replace YOUR_BUCKET and RUN_ID with real names; ensure output path does not exist yet.

spark-submit \
  --master yarn \
  --deploy-mode cluster \
  --name orders-daily-revenue-lab \
  --conf spark.sql.shuffle.partitions=16 \
  --conf spark.sql.adaptive.enabled=true \
  --executor-cores 2 \
  --executor-memory 2g \
  --num-executors 2 \
  /home/hadoop/jobs/daily_orders.py \
  oss://YOUR_BUCKET/bronze/orders_sample/ \
  oss://YOUR_BUCKET/gold/daily_revenue/run=RUN_ID/
~~~

These are **lab sizing values**, not a universal standard for every workload. Ensure adequate free YARN memory/vcores; YARN container memory includes Spark executor memory overhead beyond `--executor-memory`. In YARN cluster mode, monitor logs in YARN/containers/History Server rather than expecting all stdout on the submitting terminal.

### 8.4 Verifying the Job and Output

~~~bash
# Read-only commands executed on an authorized gateway/master.
yarn application -list -appStates ALL

# Use the actual Application ID returned from submission:
yarn application -status application_EXAMPLE_ID
yarn logs -applicationId application_EXAMPLE_ID

# Confirm Parquet output exists.
hadoop fs -ls oss://YOUR_BUCKET/gold/daily_revenue/run=RUN_ID/
~~~

In **Spark SQL** or an authorized lab notebook:

~~~sql
-- Only if daily_revenue_lab is registered in a catalog or read via Spark temporary view:
SELECT dt, currency, paid_orders, revenue
FROM daily_revenue_lab
WHERE dt = DATE '2026-11-28';
~~~

This SQL only works once `daily_revenue_lab` has been registered in the catalog or created as a **temporary view**. Writing Parquet files to OSS does not automatically create a view.

### 8.5 Expected Results

~~~text
dt          currency  paid_orders  revenue
2026-11-28  VND       3            500000.00
2026-11-29  VND       1            320000.00
~~~

**Production-grade ETL** must handle duplicate events, late arrivals, updates/deletes/cancellations/refunds, and partition publishing. Write to a **run-scoped staging path**, validate records/checksums, and commit via an atomic table format/catalog protocol. **OSS directory renames** are not inherently atomic like HDFS.

## 9. When to Use Spark SQL, Hive, or Hadoop MapReduce?

| Engine/Execution Mode | Strengths | Things to Remember |
|---|---|---|
| **Spark SQL / DataFrames** | ETL, transformations, joins, large aggregations, columnar data | DAG/stages/shuffles, AQE, partitioning |
| **PySpark** | Python teams, data prep/ML pipelines | Python UDF overhead, driver/executor version matching |
| **Spark JAR (Scala/Java)** | JVM logic, custom libraries/performance | Scala binary compatibility with Spark release |
| **Hive/Tez** | SQL warehouse ecosystem, legacy Hive queries | Metastore, Tez/YARN resources, file/table formats |
| **Hadoop MapReduce** | Legacy batch jobs or existing MapReduce code | Disk-intensive stages, slower for iterative patterns |
| **Trino/Presto** | Interactive federated SQL over lakes | Memory/connector tuning; does not replace transactional ETL |

### 9.1 MapReduce WordCount Is an Architectural Exercise, Not Default ETL

~~~bash
# Illustrates Hadoop examples JAR syntax on a cluster with the matching JAR.
# Exact JAR name varies by release; locate using admin-approved commands.
hadoop jar /path/to/hadoop-mapreduce-examples.jar wordcount \
  /user/hadoop/wordcount_input \
  /user/hadoop/wordcount_output_unique
~~~

Hadoop MapReduce executes **Mapper → Shuffle/Sort → Reducer** on YARN. Today, for Parquet/SQL lakehouses, **Spark SQL or Hive/Trino** are generally more flexible. Still, EMR retains HDFS/YARN/MapReduce for legacy ecosystems running alongside migrations.

### 9.2 Data Lake Table Formats

**Iceberg, Hudi, and Paimon** address table metadata, snapshots, incremental ingestion, deletes/updates, and streaming in different ways. Do not pick a format by buzzword alone; check compatibility across **EMR release, Spark version, DLF catalog, object storage semantics**, and other consumers. Keep layers distinct:

- **File format:** Parquet, ORC, CSV.
- **Table format:** Iceberg, Hudi, Paimon.
- **Metadata catalog:** Hive Metastore, DLF.
- **Compute engine:** Spark, Hive, Trino.

An Iceberg table can store data in **Parquet**, use **DLF** as its catalog, be written by Spark, and be queried by Trino when versions/connectors align. These layers complement rather than replace each other.

## 10. EMR on ACK: Spark on Kubernetes

If your enterprise already runs **ACK Managed** for microservices, EMR on ACK lets you run Spark workloads on Kubernetes resources, leveraging node pools, namespaces, quotas, and Elastic Container Instances where supported. **You must create the ACK cluster first** before creating an EMR on ACK cluster/service binding. See [EMR on ACK quick start](https://www.alibabacloud.com/help/en/emr/emr-on-ack/getting-started/quick-start-for-emr-on-ack).

### 10.1 Execution Flow

~~~mermaid
flowchart TD
  TEAM["Data team / EMR console"] --> MAN["EMR on ACK management"]
  MAN --> K8S["Existing ACK Managed cluster"]
  K8S --> DRIVER["Spark Driver Pod"]
  DRIVER --> EXEC["Executor Pods"]
  EXEC --> LAKE["OSS data lake / DLF"]
  K8S --> ONLINE["Online workloads in separate namespaces"]
  LIMIT["Quotas / priorities / node pools / taints"] -. "Isolation" .-> K8S
~~~

**Never run Spark jobs in the same namespace without quotas alongside production APIs.** Spark shuffle/memory spikes can push online Pods into OOM/Pending states if the cluster lacks isolation. Use namespace quotas, PriorityClasses, node affinity, taints/tolerations, dedicated node pools, or virtual nodes/ECI when appropriate.

### 10.2 Hands-On ACK Track (Optional If You Completed the ECS Lab)

1. Verify ACK cluster, CNI, vSwitches, RAM/RRSA, node pools, and namespace quotas.
2. In the EMR Console, choose **EMR on ACK** and bind the existing ACK cluster per the supported quick start.
3. Configure services and resources using tested container images/JARs (JARs may reside on OSS).
4. Submit an example Spark job, record the Job ID, and track **Submitted, Running, Finished, Failed** states plus the **Track URL** to Spark UI/History Server.
5. Verify Pod CPU/memory, networking, OSS access, and clean up lab Pods/outputs per lifecycle policy.

When using **container images**, verify registry pull credentials/ACR access and JDK/Spark/JindoSDK version alignment. Do not copy **`--master yarn`** commands verbatim from ECS to ACK; Kubernetes backends and EMR job submission use separate configurations.

## 11. EMR Serverless Spark: Reducing Cluster Operations

**EMR Serverless Spark** is a fully managed compute/lakehouse service for Spark SQL, PySpark, JARs, notebooks, and Spark Submit. Users still manage **workspaces, resource queues/quotas, code/dependencies, data policies, job failures, and costs**, without SSHing to manage YARN/HDFS nodes.

### 11.1 Development Flow

~~~text
Create Serverless Spark workspace
  → Grant workspace user/developer role
  → Create resource queue / execution settings
  → Upload JAR/PySpark resource to OSS or approved location
  → Develop Spark SQL / Application / Notebook / Spark Submit job
  → Run and inspect execution record / logs
  → Schedule / publish with resource quotas and alerts
~~~

Serverless Spark documentation provides a **Spark Submit quick start** from the Workspace Console with sample JARs targeting **Spark 3.5.2 for `esr-4.x`** or **Spark 4.0.1 for `esr-5.x`**. Never drop an arbitrary Scala/Spark JAR version into the engine; check the compatibility matrix. See [Spark Submit quick start](https://www.alibabacloud.com/help/en/emr/emr-serverless-spark/getting-started/getting-started-with-the-development-of-spark-submit).

### 11.2 Example Spark Submit Arguments in the Serverless UI

~~~text
--class org.apache.spark.examples.SparkPi
--conf spark.executor.memory=2g
oss://YOUR_BUCKET/artifacts/spark-examples-compatible.jar
~~~

**These are arguments entered in the Spark Submit application editor**, not a complete shell command run on a YARN gateway. Engine versions, queues, and JAR URIs must exist. Real-world Spark applications may require allowlisted dependency packages, network routes, and credentials to read OSS/DBs.

### 11.3 When to Prefer Serverless

- **Intermittent** batch workloads needing Spark only, without managing Hive/YARN/HDFS daemons.
- Data teams with limited Linux/open-source stack operations staff.
- Need for integrated notebooks + SQL + job management and elastic scaling on demand.
- Established quota/budget policies controlling concurrent jobs and resources.

Conversely, if you require **legacy Hadoop MapReduce, HDFS storage, custom YARN daemons, or a wide engine mix**, EMR on ECS gives tighter control. If you already have spare ACK capacity and a Kubernetes team, EMR on ACK can utilize shared compute at the cost of greater isolation responsibility.

## 12. Scheduling and Orchestrating ETL with DataWorks or EMR Workflow

Manually triggered Spark jobs are insufficient for daily reporting. Production workflows need dependency graphs, retries, parameters, SLAs, and alerts.

~~~mermaid
flowchart TD
  A["RDS export / OSS ingestion completed"] --> B["Validate Bronze schema"]
  B --> C["Spark Bronze → Silver"]
  C --> D["Spark Silver → Gold"]
  D --> E["Data quality reconciliation"]
  E --> F["Publish/refresh DLF metadata"]
  F --> G["BI / dashboards"]
  C --> FAIL["Failure route + alert + retry policy"]
  D --> FAIL
  E --> FAIL
~~~

### 12.1 DataWorks with EMR Nodes

**DataWorks** lets you define EMR Spark/Hive/Spark SQL nodes, dependencies, resource groups, scheduling parameters, and release-dependent auditing/lineage and hook configs. When running Spark jobs via **DataWorks on YARN**, use **cluster deploy mode** as documented; driver logs reside in **YARN container logs**, not solely job launcher stdout.

### 12.2 EMR Workflow

**EMR Workflow** provides orchestration/scheduling and may incur **scheduling resource group charges** separate from EMR/ECS. Review free tiers vs. paid plans by throughput/concurrency; never assume the scheduler is "free" in every architecture.

### 12.3 Idempotency and Backfills

In daily jobs, pass **business date = 2026-11-28** as an explicit parameter rather than inferring from the system clock when the job starts. Design:

1. Each job run carries a **`run_id`**, code revision, input snapshot/watermark, and `business_date`.
2. Process only the targeted partition or batch; avoid rescanning the entire data lake on retry.
3. Write to a dedicated staging path, then **validate and publish atomically per table format/catalog**.
4. If a job crashes mid-run, inspect partial outputs and ensure retries **do not duplicate revenue**.
5. Establish a **backfill** procedure for re-running specific dates/ranges with visibility into downstream caches and BI.
6. Track SLAs and `last_successful_partition`, alerting on missing data even when the scheduler marks the job FINISHED.

**A FINISHED job is not the same as accurate data.** Add reconciliation checks: input rows, output rows, null ratios, duplicate IDs, daily total amounts, and drift between canonical RDS and Gold.

## 13. Security: From RAM and VPC to Hadoop/Ranger/DLF

EMR processes centralized data from OSS, RDS, and other sources; a mispermissioned Spark job can read vast amounts of sensitive data. **Do not only protect the cluster management console**—control data access for users and applications across every engine and namespace.

### 13.1 Permission Matrix

| Subject | Necessary Permissions | Risk If Over-Granted |
|---|---|---|
| Cloud admin/CI | Create/edit EMR clusters, node groups, logs per resource group | Modifying clusters/roles across teams |
| EMR ECS instance role | Access required OSS/DLF/KMS at runtime | **One shared role** can read every bucket |
| Data engineer | Submit Spark jobs, read Bronze and write Silver within project | Overwriting Gold or reading other tenants' data |
| Reporting job | Read curated data and write report outputs | Reading raw PII or deleting the data lake |
| Data catalog admin | Manage DLF databases/tables/permissions | Breaking schemas for downstream consumers |
| Auditor | View configs, job events, access logs | Should not edit clusters or delete datasets |

EMR on ECS has a default role often named **`AliyunECSInstanceForEMRRole`** allowing components to call cloud APIs. If everyone shares that role without user-level data authorization, achieving **least privilege** is very hard. From **EMR-5.21.0+ / EMR-3.55.0+**, documentation describes **RAM mapping** to map users to individual RAM roles (requiring Ranger, Ranger-plugin, and AssumeRole trust setup). Apply only on matching versions and data models; never assume older releases support it.

### 13.2 VPC and Network Boundaries

~~~mermaid
flowchart TB
  USER["Engineer via VPN/DMS-like controlled access"] --> GATE["Bastion / approved gateway"]
  subgraph VPC["Private VPC"]
    GATE --> MASTER["EMR Master/Gateway"]
    MASTER --> TASK["Core/Task nodes"]
    TASK --> OSS["OSS internal endpoint / OSS-HDFS"]
    TASK --> DLF["DLF / Hive Metastore"]
    TASK --> RDS["RDS metadata/extract private endpoint"]
  end
  ADMIN["RAM / ActionTrail"] -. "Control-plane audit" .-> MASTER
  LOG["SLS / job logs"] -. "Observe" .-> TASK
~~~

**Required controls:**

1. Provision clusters inside managed VPCs and vSwitches; open **ECS security group inbound rules** strictly from approved Gateway/CI/DataWorks resource groups.
2. Never expose **YARN ResourceManager UI, Spark UI, HiveServer2, NameNode UI, or Jupyter notebooks** to the public Internet.
3. Use private OSS/OSS-HDFS endpoints and private database endpoints in the same Region; plan NAT/egress only for vetted package installs.
4. Avoid shared root SSH for data engineers; use bastions, scoped roles, OS authentication, and auditing.
5. When accessing OSS from JindoSDK, assign **narrow IAM/RAM policies** listing exact object prefixes needed. Certain Hadoop/Hive/Spark workflows require permissions on temporary/staging/version paths; consult docs instead of reflexively granting account-wide `oss:*`.
6. On ACK, add namespace RBAC, ServiceAccount/RRSA, NetworkPolicies (if CNI supports them), Pod security contexts, and quotas.
7. Encrypt in transit and at rest: OSS SSE/KMS, TLS to RDS/metastore/endpoints, and client certs/truststores per product.

### 13.3 Kerberos, Ranger, LDAP, and DLF-Auth

- **Kerberos** provides identity authentication in the Hadoop ecosystem; high-security clusters need principals/keytabs, ticket renewal, clock sync, and secure keytab storage policies.
- **Apache Ranger** centralizes authorization policies for HDFS, Hive, and integrated systems, including plugins for OSS/OSS-HDFS depending on release.
- **OpenLDAP** or an identity provider manages policy users/groups; verify sync with `RangerUserSync`.
- **DLF-Auth** integrates data catalog authentication/authorization per DLF settings, versions, and user systems.

For instance, Ranger OSS/OSS-HDFS requires **EMR-5.15.0+ or 3.49.0+** with Ranger/Ranger-plugin, enabling the feature, deploying client configs, and potentially restarting HiveServer2/Kyuubi/Trino for policies to take effect. After updating a policy, propagation can take around **one minute**; verify both access-denied and access-allowed cases with actual user accounts.

**Ranger does not replace RAM permissions:** a user with Ranger READ whose ECS role lacks OSS GetObject will still fail; conversely, granting OSS FullAccess is no reason to omit Ranger policies. Check **both cloud API IAM and data-engine authorization layers**.

### 13.4 Data Governance and Classification

| Zone | Data | Default Permissions | Lifecycle |
|---|---|---|---|
| **Bronze** | Raw feeds, may contain PII | Restricted read groups, never public | Clear retention for reprocessing |
| **Silver** | Validated, normalized, masked | ETL write; analysts read per scope | Versioned/schema governance |
| **Gold** | Aggregated business data | BI/dashboard read-only; ETL write | Data quality/reconciliation |
| **Checkpoints** | Offsets, state, query checkpoints | Strictly scoped to app identity | Never delete while streaming job runs |
| **Logs/history** | Job logs, Spark event logs, YARN logs | Operations/auditor, redacted | Retention and SLS/OSS costs |

Never store **OSS AccessKeys, RDS passwords, or RDS JDBC URLs containing secrets** in shared notebooks, environment dumps, or logs. In Spark, secrets can leak via **`--conf`, event logs, or the Spark UI** if misconfigured; use secure credential injection and masking mechanisms.

## 14. Spark Performance: Optimize Before Buying More Nodes

### 14.1 Breaking Down Job Time by Phase

| Phase | Symptom | Investigation |
|---|---|---|
| Source read | Slow input scan | OSS request rate, column pruning, predicate pushdown, file sizes |
| Parsing/transform | High CPU, long task times | UDFs, serialization, data types, vectorization |
| Join/groupBy | Heavy shuffle read/write and spill | Skew, broadcast join, partition size, AQE |
| Output | Many small files/slow commit | Partitioning strategy, file size, write path, OSS renames |
| Scheduler | Jobs queued despite fast execution | YARN queues, concurrency, available NodeManager resources |
| Driver | Driver OOM, GC, lost heartbeats | `collect`/`toPandas`, huge task metadata, too many small files |

### 14.2 Spark UI and Key Metrics to Inspect

**Spark UI/History Server** shows Jobs, Stages, SQL, Executors, Storage, and Environment. Crucial metrics:

- **Task duration min/median/max:** one task taking multiples longer than peers usually signals **data skew** or imbalanced I/O.
- **Shuffle read/write bytes:** data exchanged across partitions, often spiking on joins/groupBys.
- **Memory/disk spill:** tasks running out of execution memory during heavy shuffles; fix algorithms, partitioning, or resources.
- **Executor lost, GC time, peak execution memory:** diagnose OOMs and throttling.
- **Input records/files and output files/rows:** uncover small-file problems, duplicate records, and write amplification.
- **YARN pending containers, used vcores/memory per queue:** distinguish insufficient cluster capacity from queue caps.

### 14.3 High-Impact Optimization Techniques

1. **Column pruning:** read only required columns; Parquet/ORC reduce I/O bytes.
2. **Filter pushdown:** apply date/tenant filters early and prune partitions cleanly.
3. **AQE (Adaptive Query Execution):** enable and verify the optimizer actually mitigates skew and coalesces partitions.
4. **Join strategy:** broadcast small dimension tables within memory limits; avoid broadcasting huge tables causing driver/executor OOM.
5. **Partition cardinality:** too many tiny partitions add scheduler overhead; too few underutilize CPUs.
6. **File compaction:** merge thousands of small files produced by repeated runs using proper table format maintenance.
7. **Avoid unnecessary count/cache:** extra actions re-trigger DAG computation; cache/persist DataFrames only when reused within memory budgets.
8. **Prefer built-in SQL functions** over row-by-row Python UDFs, which bypass Catalyst optimizations.

### 14.4 Data Skew: One Tenant Accounts for 80% of Data

~~~text
Data distribution:
  tenant_hot: 80% rows
  99 tenant_cold: 20% rows

Spark groupBy(tenant_id):
  Most tasks finish quickly
  One hot partition runs forever and spills to disk

Candidate fixes to evaluate:
  - AQE skew handling, partitioning
  - pre-aggregation by source partition
  - salting the hot key with a hashed suffix, followed by final aggregation
  - avoid concentrating outputs into 1 partition
~~~

**Salting** is not magic: the final aggregation stage must merge salted buckets while preserving exact correctness. Never apply salting to global ordering or complex transaction semantics without proving mathematical equivalence.

### 14.5 Sizing CPU and Memory

~~~text
Requested application resources (conceptual):
  driver_cores + Σ executor_cores
  driver_memory + Σ (executor_memory + overhead)

Overheads:
  JVM GC + Python workers + shuffle buffers + off-heap/native memory
  YARN/Kubernetes reserved resources and node daemons
~~~

`--executor-memory=2g` does not mean a container only needs 2 GiB. YARN container memory includes memory overhead, Python worker processes, and storage. An undersized driver can OOM on complex schema planning or a `collect()`. Never fix OOM blindly by 10x-ing memory before inspecting stage/task memory, output cardinality, and data skew.

## 15. Auto Scaling and Resource Planning

EMR on ECS supports scaling **Core/Task/Gateway** groups within limits tied to cluster type/version and billing mode. Auto scaling **Task node groups** is the standard way to absorb fluctuating batch loads.

### 15.1 Task Node Auto Scaling

Per documentation **Configure auto scaling (Hadoop clusters only)** updated September 2026, you can create auto-scaling groups on the **Auto Scaling** tab with **time-based** or **load-based** rules. Load-based auto scaling ties into EMR-created **CloudMonitor alarms**; **do not accidentally delete, modify, or disable** those system alarms or scaling will break.

**Important:** that guide applies specifically to **legacy Hadoop clusters**. **DataLake clusters** may use **Custom/Managed Auto Scaling rules** and a different UI. Never copy conditions, versions, or API names verbatim from Hadoop cluster guides to DataLake clusters without checking the cluster-specific docs.

### 15.2 Batch Schedule Example

~~~text
00:30–03:30 window:
  Spark ETL + compaction + data quality jobs
  Scale out Task nodes once capacity is available

Remaining hours:
  Keep Core/Master running for metadata/services
  Scale Task nodes down to appropriate floor
  Logs/history and durable data remain on OSS
~~~

Trigger rules based on **pending YARN applications, allocated memory/vcores, workload backlog**, and actual ECS provisioning lag. If scale-up takes 5–15 minutes, scale capacity **ahead of the batch window** or accept queue wait time. Auto scaling will not reduce job p99 if the bottleneck is source OSS throttling, serialized UDFs, or partition skew.

### 15.3 Safe Scale-In

- **Task nodes** can scale in once jobs finish per policy; avoid killing active containers unless drain/retry mechanisms handle it.
- **Core nodes** hold HDFS blocks and require safe decommissioning; never apply aggressive Task scale-in rules to Core nodes.
- **Gateway nodes** may host active submission processes/configs; verify sessions and local resources before removing.
- **Spot/preemptible nodes** cut costs but can be reclaimed; jobs need checkpoints/retries and durable outputs on OSS.
- **ECS inventory** in a single AZ/instance family can run out; specify multiple suitable fallback instance types matching RAM/IO needs.

### 15.4 Dynamic Allocation Is Not ECS Auto Scaling

**Spark dynamic allocation** scales executors **within existing YARN/K8s capacity**; **EMR/ACK auto scaling** provisions or terminates compute nodes with its own delay and quotas. If Spark requests 200 executors while the cluster only fits 40 containers, 160 stay Pending. Coordinate **job queue policies + executor bounds + node auto scaling** instead of flipping both switches assuming infinite capacity.

## 16. Monitoring, Logs, Spark History, and Data Quality

### 16.1 Essential Dashboards

| Group | Metrics | Alerts |
|---|---|---|
| **Cluster health** | Master/Core/Task node counts, disk/CPU/network | Master unavailable, DataNode missing blocks, lost nodes |
| **YARN** | Pending/Running applications, queue vcores/memory used | Queue saturation, apps stuck in ACCEPTED |
| **Spark** | Failed jobs/stages/tasks, executor OOM, GC, shuffle spill | Error rate, p95 job duration, retry storms |
| **Storage** | OSS read/write errors, HDFS capacity/re-replication, small files | AccessDenied, 5xx, disk full, corrupt/missing blocks |
| **Catalog** | DLF/Hive metastore requests/errors, schema changes | Query failures, partition not found, stale metadata |
| **Pipeline** | Input/output row counts, null/dup ratios, data freshness | Missing `business_date`, broken invariants, late partitions |
| **Security** | RAM/ActionTrail role edits, Ranger denials, unusual submitters | Privilege escalation, sensitive path accessed |
| **Cost** | ECS node-hours, EMR service-hours, OSS read/write, SLS/Workflow | Daily budget/compute waste, log volume spikes |

### 16.2 Where Do Logs Live?

- **YARN Application UI/CLI:** container stdout/stderr for MapReduce/Spark on YARN.
- **Spark UI/History Server:** DAGs, SQL plans, executors, failed tasks, event logs.
- **EMR Services → Status/Configure/Logs:** daemon health, config history, component logs.
- **EMR Log Management + Simple Log Service (SLS):** centralized log shipping and search; incurs log ingest/index/storage fees.
- **Persistent OSS/JindoFS job logs:** prevents losing job history when **pay-as-you-go clusters terminate**.
- **DataWorks/EMR Workflow:** execution graphs, dependencies, scheduling history, and retries.

### 16.3 Preserving Spark/YARN Logs After Cluster Termination

Alibaba Cloud documentation updated June 2026 notes that **Hadoop job logs may reside on HDFS by default**. When a pay-as-you-go cluster is released, local logs vanish unless routed to durable storage. Configure **YARN remote application log directory**, **Spark event log directory**, and **History Server** per component configs/version.

~~~properties
# Conceptual configuration; set via EMR Services → Configure
# or the version-supported configuration template.

# Spark:
spark.eventLog.enabled=true
spark.eventLog.dir=oss://YOUR_BUCKET/logs/spark-history/

# YARN (corresponding yarn-site.xml):
yarn.nodemanager.remote-app-log-dir=oss://YOUR_BUCKET/logs/yarn-apps/
~~~

**Do not paste property names into the wrong screen or key format.** Some EMR releases map config keys differently in the Console (e.g., ConfigKey/ConfigValue), and the History Server must point to the exact same path. Configure OSS log retention, avoid logging secrets/PII, and restrict log read permissions.

### 16.4 SLS and EMR Doctor

**EMR Log Management** integrates **SLS** for supported components; verify actual log shipping status, retention, and access policies. Tools like **EMR Doctor** assist with job/cluster performance analysis, yet do not replace Spark UI, storage metrics, and application correctness checks. Tie every alert to an **owner and runbook** rather than multiplying passive dashboards.

## 17. High Availability, Backup, Disaster Recovery, and Upgrades

### 17.1 Multi-Layer HA

| Layer | Risk | Availability Protection |
|---|---|---|
| **EMR Master** | ResourceManager/NameNode/service endpoint unavailable | Choose HA topology per cluster type/version and supported AZs |
| **YARN** | ApplicationMaster/container lost | Application/job retries, ResourceManager HA, and queue controls |
| **Spark** | Executor dies or is preempted | Task/stage retries, durable checkpoints, bounded job retries |
| **HDFS** | DataNode disk fails, under-replicated blocks | Replication, block health monitoring, decommission before scale-in |
| **OSS/OSS-HDFS** | Bad permissions, accidental delete, network/endpoint outage | Private access, verified versioning/lifecycle, backup/cross-region policies |
| **DLF/Hive metadata** | Catalog/Metastore unavailable or schema broken | Metadata backup/export, controlled changes, HA service |
| **Scheduler** | DataWorks/Workflow outage misses ETL window | Job state tracking, deadline alerts, manual/automated backfill |
| **Business output** | Job succeeds with wrong data | Validation, reconciliation, and versioned publishing |

**HA is not backup.** HDFS replication or Spark task retries cannot undo a bad job overwriting an entire table. If data lives in OSS while metadata or key configs are lost, you must restore catalogs, IAM roles, and job code before applications can read it again.

### 17.2 RPO/RTO: From Input to Gold

Suppose an organization sets:

~~~text
Transaction source RPO: 15 minutes
Gold pipeline RPO:      1 hour
Dashboard rebuild RTO:  4 hours

Backup/restore must cover:
  Canonical RDS snapshots/binlogs per engine
  OSS raw/silver/gold, policy versioning, and retention
  DLF/Hive schema/partition definitions
  Spark code/JARs, dependency versions, and configs
  Ranger/RAM policies, job schedules, and data lineage
  Logs/checkpoints and runbooks stored outside transient clusters
~~~

These are **sample enterprise targets**, not Alibaba Cloud SLAs. Practice restores from backups in a **separate lab cluster/namespace**, verify **schemas and business totals**, and measure real elapsed times against RPO/RTO.

### 17.3 Streaming Checkpoints Differ from Batch Retries

If running **Spark Structured Streaming** (e.g., Kafka to OSS), jobs need a **durable checkpoint directory**, offsets/state, sink idempotency, and a failover recovery plan. Never delete checkpoints just to "clear an error": doing so can replay stale data, drop events, or emit duplicate outputs. For daily batch jobs, use **input watermarks, `run_id`, output partition versioning**, and controlled publish/retries.

### 17.4 Upgrading EMR/Spark Versions

Never upgrade EMR releases, Scala, JDK, Python, Spark, or JindoSDK by manually swapping JARs on production nodes. Instead:

1. Read **release notes and compatibility matrices** for the target release.
2. Check required components, Spark SQL functions, UDFs, Iceberg/Hudi/Paimon, catalogs, and connectors.
3. Build a **staging or cloned cluster** if supported, and replay a dataset with golden results.
4. Compare job duration, shuffle volume, output row counts/amounts, and physical SQL plans.
5. Verify metadata/config/authorization migrations, IAM, and OSS paths.
6. Schedule a change window with a rollback path and backups prior to cutover.
7. Monitor business SLAs post-cutover; retire the old cluster only after verifying job history, backups, and billing.

**Version upgrades** can alter optimizers, default settings, Python UDF behavior, and connectors; a "green job" still needs output reconciliation.

## 18. Optimizing EMR and Related Service Costs

### 18.1 What Are the Billable Items for EMR on ECS?

Alibaba Cloud EMR on ECS documentation (2026) distinguishes two major charges: **EMR service fees** and **ECS instance fees**. Architectures also incur **OSS, DLF, EMR Workflow, EBS/ESSD data disks, SLS, NAT/EIP, and network traffic** charges. Subscriptions pay upfront by term; pay-as-you-go is metered by usage duration and settled periodically per billing docs. **Having zero running jobs does not mean the cluster costs zero money.**

| Item | Cost Driver | Control |
|---|---|---|
| EMR service | Node/cluster management per billing model | Pick suitable deployment model; release unused clusters |
| ECS Master/Core | Always-on baseline nodes, disks/storage | Right-sizing, HA aligned to SLO, consider OSS decoupling |
| ECS Task | Executor capacity during batch windows | Time/load-based scaling, quotas, Spark tuning |
| OSS/OSS-HDFS | Capacity, requests, transfers, lifecycle | Parquet, partition pruning, compaction, retention |
| DLF/metastore | Catalog/metadata requests/storage per plan | Drop unused tables, optimize catalog operations |
| DataWorks/EMR Workflow | Resource groups, schedules, integrations | Choose plan and concurrency matching workload |
| Log Service (SLS) | Log writes/indexing/storage and retention | Tune log levels, redact PII, set SLO-aligned retention |
| Network | Cross-AZ/cross-region, Internet egress, NAT | Colocate compute with OSS/DB, use private endpoints |
| Backup/DR | OSS snapshots/copies/retention/restores | Align policy to RPO/RTO; never cut essential protection just to save |

**Be careful scaling in Core nodes:** if HDFS stores data, dropping a few nodes to save fees can create data-loss risks far outweighing the savings. **Task** nodes are the group designed for elastic adjustment.

### 18.2 Capacity Estimation Example

Suppose an ETL job runs **2 hours/day**, needing **4 Task ECS nodes** during execution, each with **8 vCPUs**:

~~~text
Task node-hours/day:
  4 nodes × 2 hours = 8 node-hours

Task vCPU-hours/day:
  4 nodes × 8 vCPUs × 2 hours = 64 vCPU-hours

Over 30 days:
  8 × 30 = 240 Task node-hours
  64 × 30 = 1,920 Task vCPU-hours

Not yet included:
  Always-on Master/Core, warmup/scale-down overhead,
  EMR service fees, data disks, OSS, DLF, logs, and network.
~~~

This is **not a USD bill**. You cannot multiply Spark executor vCPU-hours directly by a single ECS unit price when instance classes, idle baseline hours, and EMR service fees vary.

### 18.3 Comparing Three Options for a 2-Hour/Day Job

- **EMR on ECS:** pays for Master/Core outside the batch window if kept running 24/7; Task auto scaling trims batch compute without eliminating baseline charges.
- **EMR on ACK:** can utilize idle ACK node pools, yet must account for ACK management, nodes, scheduling contention, and log/OSS costs.
- **Serverless Spark:** avoids maintaining YARN/HDFS nodes, charging per compute resource/job/queue per product policy; evaluate startup delay, resource quotas, edition, and regional rates.

**Never claim serverless is always cheapest.** For steady 24/7 workloads, reserved capacity yields different unit economics. For sparse batches, always-on Master/Core nodes in EMR on ECS can dominate the bill. Compare using **identical data, compatible engines, SLOs, outputs, and observation windows**.

### 18.4 Unit Economics Metrics

~~~text
Cost_per_successful_TB =
  (Compute + EMR service + IO/storage + logs + scheduling + network)
  / Valid input TB processed and published accurately

Cost_per_quality_passed_partition =
  Total batch-window cost
  / Partitions reconciled and published successfully
~~~

Track **job retries, wasted scans, shuffle spills, and small files** as well—a pipeline failing three times before succeeding can multiply costs while the dashboard still only shows one day of output.

## 19. Comprehensive Lab: Building a Verifiable Data Lake ETL

**Context:** an e-commerce platform runs `orders-api` on ECS/ACK, transactions on RDS, raw/curated data on OSS, and EMR for revenue analytics. The goal is a pipeline producing verifiable evidence across **data, compute, security, metrics, and cost**.

### 19.1 Part A — Design

1. Document workload: **1 GB/day** input scaling toward 1 TB/day, running after 01:00 Vietnam time with a 03:00 publish SLO.
2. Select **EMR on ECS DataLake**, **on ACK**, or **Serverless Spark**, justifying why it fits the ops team.
3. Design **VPC/vSwitch/private OSS**, source/sink buckets, data zones, and metadata catalog.
4. If using EMR on ECS, size Master/Core/Task and clarify where **durable data** vs. transient compute live.
5. Create budget, retention, and monitoring checklists before provisioning resources.

### 19.2 Part B — Create Cluster and Verify Permissions

6. With an authorized lab account, create a **DataLake cluster** per Section 7, recording versions, services, VPC, and node groups.
7. Test **Hadoop FileSystem access** to OSS/HDFS; confirm permissions stop at approved prefixes.
8. Verify Spark/Hadoop clients and YARN nodes/queues; never use root or long-lived OSS AccessKeys.
9. Configure persistent Spark/YARN history logs on OSS or SLS using compatible keys.

### 19.3 Part C — PySpark ETL

10. Upload the sample CSV from Section 8.1 into your lab-scoped bucket.
11. Submit **`daily_orders.py`** using **spark-submit cluster mode** sized appropriately for the lab.
12. Save Application ID, Spark job/stage metrics, input/output row counts, and checksums/sums.
13. Read Parquet output and verify revenue for 2026-11-28 equals **500,000 VND**.
14. Inject a row with a negative amount or invalid status; observe **validation failure** and verify bad Gold output is blocked.
15. Simulate a rerun for the same `business_date`: verify whether overwrites are guarded and staging/retry strategies work.

### 19.4 Part D — Operations and Scaling

16. Generate a 5–10 GB simulated load (within budget) with more files/partitions; inspect Spark UI for input bytes, shuffles, spills, and task skew.
17. Compare job runtime with lower vs. higher **`spark.sql.shuffle.partitions`** and AQE enabled/disabled per version.
18. Inspect **YARN pending containers** and adjust Task node scaling policies carefully if supported in the lab.
19. Set alerts for job failures and data freshness SLA breaches—not ECS CPU alone.
20. Compute **node-hours, OSS read/write, and log bytes**, avoiding naive linear extrapolation from lab numbers to production bills.

### 19.5 Part E — Recovery and Cleanup

21. Retrieve/read Spark event logs or YARN logs from OSS after job completion.
22. Write a restore runbook from Bronze and schema/metastore, testing a single-partition reprocess.
23. Clean up staging paths, test datasets, resource groups, and snapshots per approval; **release pay-as-you-go clusters** when done to stop ongoing charges.
24. Submit a report covering **workload profile, architecture, commands/configs, Application IDs, metrics, policy reviews, costs, and runbooks**.

### 19.6 Verification Rubric

| Criterion | PASS When |
|---|---|
| Design | EMR deployment model chosen with operational/cost rationale |
| Data correctness | Accurate output; duplicates/invalid rows/late events checked |
| Security | No public endpoints or AccessKeys in code; tight OSS permissions |
| Operations | Durable logs, metrics, alerts, and job IDs captured |
| Recovery | Reruns/backfills do not duplicate outputs or destroy raw data |
| Cost | Baseline Master/Core/Task and related service costs accounted for |

## 20. Troubleshooting Runbook

| Symptom | Common Cause | Investigation Path |
|---|---|---|
| EMR cluster fails to provision | ECS inventory, quota, vSwitch IPs, RAM roles | Quotas, AZs, fallback instance types, deployment events |
| Spark/YARN component unhealthy | Daemon crash/config mismatch, low memory/disk | EMR Services status, daemon logs, configs |
| Job stuck **ACCEPTED/PENDING** | Exhausted YARN queue capacity or nodes | RM UI/queue metrics, NodeManager resources |
| Job **KILLED** or failed on scale-in | Task container reclaimed, preemption, resource pressure | Scaling history, YARN diagnostics, retry policy |
| Spark **ExecutorLostFailure** | OOM, node lost, network, disk I/O | Executor logs, GC/heap, ECS health |
| Spark driver OOM | Large `collect`/`toPandas`, metadata/task explosion | Driver logs, input sizes, partition counts |
| Heavy shuffle spill | Too many rows per partition, skew, memory | Spark stage metrics, skewed keys, AQE |
| Huge task count / small files | Too many tiny OSS objects/partitions | Input file sizes, compaction, partition pruning |
| OSS **AccessDenied** | Role lacks Get/List/Put or staging path permissions | RAM role, Ranger/OSS policies, bucket prefixes |
| DLF/Hive table not found | Missing catalog config/schema/partition | DLF/HMS endpoint, table definition, grants |
| Missing data after job FINISHED | Filters, late events, staged/partial output, wrong `business_date` | Data quality checks, job parameters, output path |
| Spark History missing past jobs | EventLog disabled or non-durable path | `spark.eventLog.dir`, History Server config, OSS permissions |
| HDFS blocks missing/under-replicated | DataNode/disk failure, Core nodes removed prematurely | NameNode metrics, replication, decommission history |
| Spark on ACK Pods Pending | Namespace quota, resource requests/taints, image pull | `kubectl describe`, scheduler events, node pools |
| Serverless Spark task rejected | Workspace permissions, resource queue, version mismatch | Workspace roles, run records, engine/JAR compatibility |
| SLS bill spikes | Excessive log verbosity/retention, debug spam | SLS ingest/index/retention, log filters |
| Data lake bill spikes | Repeated scans, retry storms, inefficient layouts | OSS requests, Spark jobs, small files, cost dashboard |

### 20.1 Read-Only Diagnostic Commands on ECS

~~~bash
# On an authorized EMR Gateway/Master.
yarn node -list
yarn application -list -appStates ALL
yarn queue -status default
hadoop dfsadmin -report
hadoop fs -du -h oss://YOUR_BUCKET/gold/

# Inspect a specific application (substitute real Application ID).
yarn application -status application_EXAMPLE_ID
yarn logs -applicationId application_EXAMPLE_ID
~~~

**`yarn queue -status default`** only works when a queue named `default` exists and the CLI is configured for your Hadoop release; substitute the real queue name in multi-tenant setups. **`hadoop dfsadmin -report`** inspects HDFS within clusters running the HDFS service; it does not report OSS object status.

### 20.2 Ordered Diagnostic Tree

~~~text
Account / Region / EMR cluster ID / Product version / Job ID
  ↓
Cluster service state + VPC/RAM/OSS access
  ↓
Scheduler queue: Pending or Running?
  ↓
Driver/executor logs + Spark stages + shuffle/disk/memory
  ↓
Source paths / schema / DLF metadata / partitions
  ↓
Data quality: row counts, duplicates, business totals
  ↓
Retry/idempotency / restore / publish / alerts
  ↓
Cost impact and incident report
~~~

**Never reflexively double the cluster size when a single task is skewed**, never grant `AdministratorAccess` to bypass OSS errors, and never wipe checkpoints or data prefixes without understanding job semantics. Isolate whether the fault is in **data, compute, IAM, storage, or scheduling** before changing configuration.

## 21. Case Scenarios and Guided Answers

### Scenario A — EMR on ECS vs. Serverless Spark?

A team runs only **two Spark SQL jobs nightly**, each taking ~45 minutes. They do not use HDFS, Hadoop MapReduce, or other Hadoop services; all inputs and outputs live on OSS.

1. Which candidate minimizes infrastructure operations overhead?
2. Which EMR on ECS benefits go unused here?
3. If each job uses a different Scala binary JAR, what must be checked in Serverless Spark?
4. Why are IAM, observability, output validation, and retry policies still necessary?
5. Compare bills by **compute duration + baseline nodes + logs + data storage**, not Spark CPU price alone.

**Guidance:** evaluate **EMR Serverless Spark** first due to intermittent compute and lack of Hadoop daemon needs. EMR on ECS only makes sense if a shared cluster already carries enough load or specific unsupported features are proven necessary.

### Scenario B — Spark Job Slows 10x After Onboarding a Large Customer

Spark runs `groupBy(customer_id)` on transactions; one new customer generates 70% of events. Cluster CPU remains underutilized, yet one stage stalls for ages spilling to disk.

1. Is this missing nodes, data skew, or an IAM error?
2. Which Spark UI views pinpoint it?
3. Explain AQE skew optimization, salting, and pre-aggregation.
4. Why won't adding more executors split one oversized partition?
5. How must monetary totals be verified after changing the aggregation strategy?

**Guidance:** inspect task duration distribution, shuffle spill, and partition sizes; resolve key distribution and reconcile totals before scaling resources.

### Scenario C — Pay-As-You-Go Cluster Terminated, Logs Lost

A weekend Spark ETL finishes and the team releases the cluster Monday morning to save money. Later Monday, a business bug surfaces, yet YARN logs are gone.

1. Why can job logs stored on HDFS vanish?
2. Which configurations persist **YARN remote app logs** and **Spark event logs** on OSS?
3. Where must the Spark History Server point when spinning up a new cluster?
4. How must secrets/PII in logs be handled?
5. What costs come with storing logs on OSS?

**Guidance:** persist logs durably in **OSS/SLS** decoupled from cluster lifetimes; configure History Server to read that same event path and verify IAM and retention.

### Scenario D — Improper Core Node Scale-In

A cluster uses HDFS to keep 30 days of raw data. To cut costs, the team shrinks Core nodes from 6 to 2 immediately after the batch window ends.

1. Why is removing Core nodes riskier than removing Task nodes?
2. How are NameNode/DataNodes and block replication affected?
3. What does proper decommissioning and free-capacity checking entail?
4. If raw data moves to OSS/OSS-HDFS, what can decouple from compute?
5. What do running nodes still require for shuffles/temp files?

**Guidance:** HDFS blocks may sit on Core disks; decommissioning and adequate replication capacity are mandatory. OSS decouples durable storage, though local shuffle disks remain necessary.

### Scenario E — DataWorks Task Succeeded Yet Dashboard Is Wrong

DataWorks triggers Spark daily to write Gold. On November 28, 2026, the job finishes FINISHED, yet revenue shows 550,000 VND instead of 500,000 VND due to a duplicate 50,000 PAID record.

1. Why doesn't `countDistinct(order_id)` protect `sum(amount)`?
2. Propose deduplication by source version/transaction ID prior to aggregation.
3. Should outputs directly overwrite the same OSS path?
4. How do you structure `run_id`-scoped staging/validation/publishing and lakehouse table formats?
5. Are alerts based solely on job status sufficient?

**Guidance:** enforce idempotent source ingestion, strict pre-sum deduplication, reconciliation with canonical RDS, and `last_successful_partition` checks.

### Scenario F — Spark on ACK Disrupts `orders-api`

An ACK cluster shares API microservices and Spark ETL. When Spark launches at 01:00, `orders-api` Pods go Pending and ALB throws 5xx errors due to missing available Pods.

1. Distinguish **Spark scheduler** issues from **Kubernetes scheduler** issues.
2. How should namespaces, quotas, priorities, affinity, and node pools be applied?
3. When are ECI/virtual nodes useful?
4. Why don't Kubernetes HPA and Spark dynamic allocation create capacity instantaneously?
5. Would isolated EMR on ACK or Serverless Spark reduce contention better?

**Guidance:** isolate online vs. offline resource budgets to protect API SLAs. Dedicated compute pools or Serverless Spark can eliminate contention, subject to real cost comparison.

### Scenario G — OSS AccessDenied Error

After enabling Ranger, an analyst cannot read OSS Gold in EMR even though the ECS RAM instance role has OSS Read access.

1. Trace in order: **Ranger policy**, user mapping, instance IAM role, OSS bucket policy, VPC, and path.
2. Why is granting broader OSS FullAccess the wrong fix?
3. If the cluster supports RAM mapping, what must AssumeRole trust and identity mappings include?
4. Why verify EMR/Ranger-plugin versions?
5. How do you run positive and negative permission tests?

**Guidance:** both cloud IAM and data-engine Ranger policies can deny access; apply least privilege and test with real end-user identities rather than root.

### Scenario H — 30-Day Cost Estimation

A team runs 4 Task nodes of 8 vCPUs for 2 hours/day over 30 days, while Master/Core nodes run continuously.

1. Calculate Task-only node-hours and vCPU-hours.
2. Explain why this is not the final monthly bill.
3. List at least 6 additional cost components to add.
4. If 5 job retries inflate total runtime by 10%, how does the cost model update?
5. Which unit-economics metric compares EMR on ECS against Serverless Spark fairly?

**Guidance:** **240 Task node-hours** and **1,920 Task vCPU-hours** in the ideal case, excluding idle/warmup overhead and other services. Compare **cost per successfully processed TB** after data quality PASS.

## 22. Misconceptions to Avoid

| Misconception | Accurate Explanation |
|---|---|
| "EMR is a database system." | EMR is a compute/ecosystem management platform; storage and catalogs are separate layers. |
| "Spark is Hadoop MapReduce." | Spark uses its own DAG engine and runs on YARN or Kubernetes. |
| "EMR on ECS requires zero operations." | Semi-managed; still requires tuning, capacity, monitoring, and security ops. |
| "EMR on ACK automatically spins up a new Kubernetes cluster." | Requires an existing or pre-prepared ACK cluster per documentation. |
| "Serverless Spark eliminates quotas and cost concerns." | Still involves workspace roles, queues, resources, dependencies, and billing. |
| "Core and Task nodes can be deleted interchangeably." | Core nodes may hold HDFS data; Task nodes are primarily stateless compute. |
| "Adding YARN nodes speeds up every job." | Bottlenecks may be skew, OSS, metadata, UDFs, or excessive small files. |
| "Spark dynamic allocation equals ECS auto scaling." | One scales executors inside existing pools; the other adds/removes VM nodes. |
| "Data sitting in OSS means apps automatically have read access." | Still requires RAM/OSS bucket policies, Ranger, and network paths. |
| "HDFS replication is a backup." | Accidental deletions propagate across replicas. |
| "Renaming a large OSS folder is atomic like HDFS." | Object storage has different semantics and request costs; use proper publish protocols. |
| "Any CSV or Parquet directory is already an Iceberg table." | Table formats maintain dedicated metadata, transactions, and snapshots. |
| "A FINISHED Spark job means revenue numbers are right." | Requires reconciliation, deduplication, checksums, and business quality gates. |
| "Rerunning a job to overwrite old output is always safe." | Can leave duplicates or partial outputs; needs idempotent publishing. |
| "With SLS enabled, Spark event logs are unnecessary." | Application text logs and Spark History/stage metrics serve distinct diagnostic needs. |
| "Giving Master a public IP for debugging carries no risk." | Exposes Hadoop/Spark web UIs and credential surfaces to the Internet. |
| "Enabling Ranger automatically gives every user a separate RAM role." | User-level mapping depends on EMR version, configuration, and AssumeRole. |
| "Using Spot nodes is always cheaper with identical behavior." | Spot nodes can be reclaimed; requires checkpoints, retries, and churn tracking. |
| "Stopping all jobs stops all cluster charges." | Always-on Master/Core and EMR/ECS resources continue accruing fees. |

## 23. Pre-Production Checklist

- [ ] Categorized workload (Spark-only batch, Hadoop ecosystem, interactive SQL, streaming) and picked the right **EMR on ECS/ACK/Serverless** model.
- [ ] Verified EMR release compatibility across Spark/Scala/Python/JDK, JindoSDK, Iceberg/Hudi/Paimon, and DLF.
- [ ] Defined **source of truth, OSS lake zones, formats, metadata catalog, retention, and data ownership**.
- [ ] Selected DataLake cluster (instead of legacy Hadoop) for new EMR on ECS builds unless justified otherwise.
- [ ] Validated VPC, vSwitches, private endpoints, security groups, IAM roles, and quotas.
- [ ] Designed Master HA, Core/HDFS replication, and Task scaling aligned to business SLAs.
- [ ] Ensured no durable data sits solely on Task/ephemeral local storage deleted on cluster release.
- [ ] Enforced **least privilege** across OSS/DLF/HMS/RDS; Ranger and RAM mapping verified for exact version and users.
- [ ] Spark jobs enforce input/schema validation, dedup, date parameters, reconciliation, and deterministic outputs.
- [ ] Avoided `collect`/`toPandas` on large datasets; established Spark UI performance baselines.
- [ ] Checked skew, shuffle spill, memory overhead, small files, partition pruning, and AQE.
- [ ] Configured DataWorks/EMR Workflow dependencies, retries, backfills, alerts, SLAs, and owners.
- [ ] Configured **cluster deploy mode** for scheduled Spark on YARN jobs as required.
- [ ] Persisted job logs and Spark event logs durably to OSS/SLS with defined retention.
- [ ] Established backup/rebuild plans for DLF/Hive schemas, code artifacts, configs, policies, and checkpoints.
- [ ] Tested failovers, lost executors, permission denials, partial outputs, and restores in a lab.
- [ ] Ensured EMR-managed auto-scaling rules and CloudMonitor alarms are protected from accidental edits/deletion.
- [ ] Separated lifecycle/scale-in policies for Core, Task, Gateway, and Spot nodes.
- [ ] Tracked unit economics: cost per successfully processed TB, ECS node-hours, EMR fees, OSS/DLF/SLS/Workflow.
- [ ] Alerting covers both job failures **and** data quality/freshness; infra health alone is insufficient.
- [ ] Applied resource tags/groups, cost budgets, and cleanup schedules so lab clusters are never left running forgotten over weekends.

## 24. Official Alibaba Cloud Documentation

References below match Alibaba Cloud documentation as of **November 2026**. Quotas, pricing, and workflows vary by account, Region, release, and edition; consult the specific product pages before production changes.

### Overview and Deployment Model Selection

- [What is E-MapReduce (EMR)](https://www.alibabacloud.com/help/en/emr/product-introduction-1) — three deployment models and semi-managed vs. fully managed boundaries.
- [Choose a deployment option](https://www.alibabacloud.com/help/en/emr/product-form-selection) — EMR on ECS, EMR on ACK, Serverless Spark.
- [What is EMR on ECS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/product-overview/what-is-e-mapreduce-on-ecs) — architecture, OSS-HDFS/JindoCache, and billing.
- [Get started with EMR](https://www.alibabacloud.com/help/en/emr/getting-started-emr) — guides for deployment forms.
- [Choose a business scenario](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/select-a-business-scenario) — DataLake, DataFlow, OLAP, DataServing, Custom.

### Clusters and Spark/Hadoop Jobs

- [Create an EMR on ECS cluster](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/create-a-cluster-on-the-emr-on-ecs-page) — nodes, HA, VPC, service selection, and auto scaling.
- [Manage EMR node groups](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/manage-node-groups) — Core/Task groups, disks, and instance types.
- [Submit jobs through DataWorks](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/submit-jobs-through-alibaba-cloud-dataworks) — EMR Spark nodes, YARN cluster mode, and lineage.
- [Edit and run EMR jobs](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/edit-jobs) — job launcher and resource calculations.
- [Create EMR on ACK and run jobs](https://www.alibabacloud.com/help/en/emr/emr-on-ack/getting-started/quick-start-for-emr-on-ack) — ACK prerequisites and Spark jobs.
- [View EMR on ACK jobs](https://www.alibabacloud.com/help/en/emr/emr-on-ack/user-guide/view-jobs) — job states/resources/UI links.
- [Serverless Spark Submit quick start](https://www.alibabacloud.com/help/en/emr/emr-serverless-spark/getting-started/getting-started-with-the-development-of-spark-submit) — workspaces, compatible JARs, and engines.
- [Serverless Spark CLI submission](https://www.alibabacloud.com/help/en/emr/emr-serverless-spark/use-cases/use-the-spark-submit-cli-to-submit-spark-tasks) — credentials/workspace roles and `spark-submit` tool.

### Storage, Metadata, and Security

- [OSS/OSS-HDFS overview](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/oss-or-oss-hdfs/) — HDFS-compatible OSS-HDFS, JindoSDK, and storage caveats.
- [Hadoop Shell with OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/use-hadoop-shell-commands-to-access-oss-or-oss-hdfs) — endpoint formats and commands.
- [OSS and OSS-HDFS authorization](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/grant-permissions-to-access-oss-or-oss-hdfs) — least-privilege RAM.
- [Ranger policy for OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/enable-oss-oss-hdfs-in-ranger-and-configure-related-permissions) — plugin/version support.
- [RAM mapping for OSS/OSS-HDFS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/enable-ram-mapping-when-configuring-oss-oss-hdfs-access) — users mapped to RAM roles.

### Scaling, Logs, and Costs

- [Configure Hadoop cluster auto scaling](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/configure-auto-scaling-only-for-hadoop-clusters) — **Hadoop-only scope**, Task groups, and CloudMonitor rules.
- [Scale in an EMR cluster](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/scale-in-a-cluster-1) — node-type/version constraints.
- [View auto scaling activities](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/view-auto-scaling-records) — scaling events/trends.
- [Store YARN and Spark logs in OSS](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/store-the-logs-of-yarn-mapreduce-and-spark-jobs) — durable log paths.
- [Manage logs and SLS integration](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/user-guide/manage-logs) — service log shipping/charges.
- [EMR on ECS billable items](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/product-overview/billable-items) — EMR service + ECS and related services.
- [EMR pay-as-you-go](https://www.alibabacloud.com/help/en/emr/emr-on-ecs/product-overview/pay-by-volume) — billing duration and release behavior.
