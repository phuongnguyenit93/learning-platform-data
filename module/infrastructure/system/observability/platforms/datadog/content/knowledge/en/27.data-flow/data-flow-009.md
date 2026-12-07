# Jobs Monitoring in Data Observability for Data Workloads

A report missing fresh data could mean the job never started, the job failed, one stage ran far too long, or output was written without meeting data requirements. Looking only at cluster CPU or final scheduler status makes it hard to tell those cases apart.

Data Observability: Jobs Monitoring in Datadog focuses on data-job execution: reliability, runtime duration, resources, and compute efficiency. This lesson explains how to choose the right collection path, identify jobs/runs, investigate a run, link with lineage, and verify using synthetic OpenLineage events.

## 1. Place Jobs Monitoring in the Right Observability Scope

| Perspective | Primary question | Example |
|---|---|---|
| Jobs Monitoring | Which jobs fail, run slow, or use compute inefficiently? | Daily orders aggregation took 45 minutes instead of 10 |
| Quality Monitoring | Does output data meet expected conditions? | Table updated, yet missing rows or elevated nulls |
| Data Streams Monitoring | How do events move across producers, queues, and consumers? | Kafka stream lag ahead of an aggregation step |
| Infrastructure Monitoring | What limits or faults exist on hosts/clusters? | Executor out of memory, CPU throttling, or disk pressure |
| Scheduler/orchestrator | Which tasks are scheduled, queued, or orchestrated? | DAG still waiting on a slot to launch |

Jobs Monitoring lets you inspect jobs/runs, execution errors, and associated resources, and compare across runs. Granularity depends on technology and integration path. [Data Observability: Jobs Monitoring](https://docs.datadoghq.com/data_observability/jobs_monitoring/).

A run reporting success does not prove data is valid or ready on time for every downstream consumer. Conversely, a freshness alert does not pinpoint which job stage caused slowness. Both perspectives should connect via data identifiers, lineage, and timelines.

Product naming also does not mean every Kubernetes Job automatically appears as a data job. If workloads run on Kubernetes, you must still choose a supported Jobs Monitoring path for the execution engine or emit events via a suitable integration.

## 2. Distinguish Jobs, Runs, and Internal Execution Levels

A job is a logical definition that can execute repeatedly. A run is one concrete execution of that definition. Depending on technology, execution may further break into workflow tasks, Spark jobs, stages, or Spark tasks.

```mermaid
flowchart TD
    J[Logical job: daily_orders] --> R1[Day 1 run]
    J --> R2[Day 2 run]
    R2 --> T1[Task ingest]
    R2 --> T2[Task aggregate]
    T2 --> S1[Spark stage read and filter]
    T2 --> S2[Spark stage shuffle and aggregate]
    S2 --> K1[Parallel task 1]
    S2 --> K2[Parallel task 2]
    S2 --> K3[Parallel task 3]
```

Do not call every box in the diagram the same "job." A scheduler task succeeding may only mean it submitted an application if code does not await final completion. A workflow with retries or multiple branches can also mask a failed attempt inside the final overall status.

Investigation records should keep identifier layers distinct:

```text
Platform / account / workspace / environment:
Job name and stable identifier:
Run ID and time window:
Logical date or data interval:
Attempt / retry / backfill if applicable:
Task/application/stage under investigation:
Release/code version and cluster configuration:
Inputs / outputs and involved data partitions:
```

These lines form an evidence template, not a field list provided identically by every integration. Use the actual attributes from your source and note which ones are application-supplied.

Keep job names stable across runs. Never append a UUID to a job name to distinguish runs, as that destroys historical comparison for the same job. Run IDs and logical dates serve distinct purposes: retries for the same data interval still need to identify each individual execution.

## 3. Pick the Collection Path by Technology and Deployment Model

Jobs Monitoring documentation provides separate guides for Databricks, Airflow, dbt, AWS Glue, Azure Data Factory, and Spark on Kubernetes, EMR, and Dataproc. Choose based on the actual workload rather than guessing from the cloud provider name. [Supported Jobs Monitoring setup paths](https://docs.datadoghq.com/data_observability/jobs_monitoring/#setup).

| Workload | What to confirm before configuring |
|---|---|
| Databricks | Workspace, compute type, how job metadata and resources are collected |
| Spark on managed platforms or Kubernetes | Driver/executors, versions, and integration installation method |
| Airflow or dbt | Matching integration/provider or event mechanism |
| In-house / custom ETL jobs | Which lifecycle/lineage event contract can be emitted |
| Multi-technology pipelines | Which source owns each run level and how they link |

Standard Spark metric collection and Jobs Monitoring are two separate capabilities to distinguish. Spark integration docs note that check serves metrics/logs; having a Spark dashboard does not prove Jobs Monitoring has run timelines. [Spark integration](https://docs.datadoghq.com/integrations/spark/).

### Example: Databricks Classic and Serverless

Databricks Jobs Monitoring starts with the workspace integration. For all-purpose/job clusters, the Agent is installed on clusters; serverless requires no Agent installation on compute. Global init script support also depends on access mode, so pick the matching setup branch rather than applying one setup to all clusters. [Jobs Monitoring for Databricks](https://docs.datadoghq.com/data_observability/jobs_monitoring/databricks/).

Verify job metadata and cluster telemetry as two separate layers of evidence. Seeing a workspace in integrations does not prove every cluster executed init scripts successfully. For serverless, also do not look for a classic-style host Agent as a mandatory prerequisite.

### Example: OpenLineage and Agent Proxy

Custom jobs can send OpenLineage events directly to Datadog. To centralize API keys and submission routing, the Datadog Agent can act as an OpenLineage proxy; applications then send to the configured proxy address. [OpenLineage Agent proxy](https://docs.datadoghq.com/data_observability/jobs_monitoring/openlineage/datadog_agent_for_openlineage/).

The proxy is only an event forwarder. It does not invent lifecycles for a script that emits no events, nor turn sparse metadata into Spark stage metrics. Avoid feeding two emitters for the same run without deduplication rules and unified identifiers.

## 4. Define Success and Timing Before Reading Charts

A job taking too long can stem from different intervals:

```text
Scheduled start time
  -> waiting on scheduler / dependencies
  -> compute provisioning or startup
  -> execution starts
  -> read / transform / write
  -> run ends
  -> data ready for consumers
```

Check which interval "duration" covers in the UI for that technology. Never assume every platform counts queue wait, compute startup, and data publishing time identically.

Example of a job whose data must be ready before 08:00:

| Illustrative run | Execution start | Finish | Duration | Data ready | Business assessment |
|---|---|---|---:|---|---|
| A | 07:00 | 07:20 | 20 min | 07:22 | On time |
| B | 07:45 | 08:05 | 20 min | 08:07 | Late despite unchanged runtime |
| C | 07:00 | 07:40 | 40 min | 07:42 | Runtime doubled yet still on time |

Duration alerts catch C deviating from baseline; catching B requires schedule, deadline, or data-freshness checks. A job that never started may not emit a run for failure/duration monitors to evaluate, so include expected-run or output-freshness checks.

Never emit `COMPLETE` as soon as code submits an asynchronous write statement. Success must match the milestone defined by the job contract, such as committed output and passed mandatory checks. Dedicated data-quality rules still require measurement at the data layer.

## 5. Navigate from Jobs List to an Anomalous Run

In Jobs Monitoring, select the account/workspace/environment scope and investigation window. Start with failing jobs, shifted durations, or heavy compute usage. Open a job to view run history, then inspect a specific run and its errors/configs. For Spark, run views can show job/stage breakdowns, resource metrics, and task metrics to investigate skew. [Explore Jobs Monitoring](https://docs.datadoghq.com/data_observability/jobs_monitoring/#explore-data-observability-jobs-monitoring).

A useful comparison holds conditions as constant as possible:

- Same logical job and run type: regular schedule, backfill, or retry.
- Comparable input volume/range, or explicit notes on differences.
- Same code version, or clear visibility into release changes.
- Recorded compute configuration, worker counts, and node types.
- Consistent duration boundaries and attempt counting.

Comparing a six-month backfill against a single-day run yields false conclusions about regression. Conversely, flat runtime while input drops sharply can mask performance degradation.

## 6. Investigate Failures and Slow Spark Stages

### From Failure to Fixable Cause

Capture run ID and failure timestamp before reading stack traces. Separate logic errors, schema/permission errors, missing inputs, dependency timeouts, lost executors, and compute startup failures.

| Evidence | Hypothesis to test | Next probe |
|---|---|---|
| Parse/cast errors in same transformation | Input schema or data shifted | Schema, partitions, and code version |
| Permission denied before processing | Source/target access grants | Runtime identity and permissions |
| Executor lost / OOM in one stage | Memory pressure or oversized partition | Task sizes, spill, GC, and executor logs |
| Burst of timeouts to one system | Dependency or network issue | Dependency metrics and network/runtime config |
| Retries succeed yet total duration climbs | Transient faults or unstable capacity | Attempts, retry timestamps, and resources |
| Scheduler reports success yet output is missing | Wrapper success milestone is too shallow | Internal execution results and output commits |

A stack trace shows where an error was caught, not necessarily where it originated. For instance, a write step may fail because an earlier join inflated row volume. Link traces/logs with inputs/outputs and execution timelines to avoid patching only the final symptom.

When sending errors as metadata, scrub credentials, SQL containing sensitive literals, and customer payloads. Keep error class, sanitized message, and run identifiers sufficient for investigation.

### From Duration to Skewed Stages and Tasks

For Spark, start with the stage consuming the most time or diverging most from baseline runs. Inspect input, shuffle, spill, task durations, and driver/executor resources in the same window. Low cluster-wide average CPU can coincide with one very slow tail task.

Illustrative example:

```text
Baseline run:
  read stage: 2 min
  join stage: 4 min
  write stage: 2 min

Anomalous run:
  read stage: 2 min
  join stage: 22 min
  write stage: 2 min
```

Do not start by scaling up all workers. Inspect the join stage first:

| Evidence pattern | Investigation direction |
|---|---|
| A few tasks read far more data and run much longer than most | Key or partition skew |
| Many tasks spill heavily | Memory/partition sizing and operation type |
| Shuffle grows after a release | Join strategy, execution plan, and intermediate data |
| Very many tiny tasks, high overhead | Input fragmentation or over-partitioning |
| Executors sit idle while one task runs | Effective parallelism or straggler node |
| Driver busy or out of memory | Driver-centralized processing |

Spark provides tuning mechanisms for partitions, join strategies, and Adaptive Query Execution; exact behavior depends on version and plan. Consult real runtime docs before changing configs, then validate against an equivalent workload. [Apache Spark performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

These patterns are operational hypotheses. A long task may result from a degraded node or I/O anomaly rather than skew alone. Corroborate multiple signals before altering key distribution or raising memory.

### Compare Efficiency Using Consistent Units

You can add internal calculations:

```text
Useful throughput = valid data/records processed / time
Cost per unit     = allocated cost / useful output
Retry rate        = extra attempts / logical runs per chosen definition
```

Define the denominator before computing. Never divide an entire shared cluster's cost by one job's output and treat it as that job's exact unit cost. Larger output is also not automatically better if it stems from duplicates caused by retries or bad joins.

## 7. Use Lineage to Assess Causes and Blast Radius

A failed job affects more than that single run. It can leave reporting tables stale, causing downstream models or dashboards to read outdated data.

```mermaid
flowchart LR
    I[raw_orders] --> J[Job daily_orders]
    J --> O[orders_daily]
    O --> F[Job finance_summary]
    F --> B[Finance dashboard]
```

In Lineage, anchor on a job or output asset to trace upstream and downstream. Relationships are inferred from collected metadata and activity; the time window affects which dependencies appear. [Data Observability Lineage](https://docs.datadoghq.com/data_observability/lineage/).

Questions to answer:

1. Is the failing job waiting on data from a delayed upstream job?
2. Which outputs failed to update for the period under investigation?
3. Which downstream jobs/dashboards consume those outputs?
4. Who are the owners and what are the tightest deadlines on affected branches?
5. If rerunning, which partitions or data intervals need remediation?

Lineage depicts relationships and potential blast radius. An edge on the graph does not prove every downstream run already read the bad output version. Cross-check runtimes, data intervals, and freshness/quality to determine actual impact.

A missing edge also does not prove zero dependency. Verify integration coverage, dataset names, and activity windows. Mismatched namespaces or naming changes can split one logical asset into multiple nodes.

During remediation, avoid blindly retrying an entire DAG if only one partition is missing or output writes are not idempotent. Rerun decisions must check side effects, committed data, and downstream runs that already executed.

## 8. Design Alerts for Failures and Duration

Job monitors require Jobs Monitoring data from a supported technology. Two core checks are failures across consecutive failed runs and duration via fixed thresholds or Anomalies; selecting both creates two monitors. Duration is in Preview, and Anomalies requires 24 hours of completed-run history before evaluating. dbt Cloud evaluates on run completion; most other technologies can be monitored while running. [Data Observability job monitors](https://docs.datadoghq.com/monitors/types/data_observability/#job-monitors).

In monitor creation, choose Technology, target jobs, and appropriate checks. Use actual integration filters to verify the right jobs match. Jobs with widely varying runtimes need tailored thresholds or baseline models rather than one fixed limit applied across all jobs.

Operational design examples:

| Situation | Alert design option |
|---|---|
| Finance job must never fail a period | Immediate failure alert per criticality policy |
| Job routinely self-heals via retries | Separate attempt failures from logical run outcome |
| Job has stable runtime and clear deadline | Duration threshold leaving time to investigate |
| Multiple jobs have diverse runtimes | Consider baseline-driven methods with sufficient history |
| Expected run never launched | Supplement with schedule/deadline or freshness checks |

Do not assume a duration alert covers cases where a job never started. An integration emitting only terminal events also cannot provide the same in-progress detection as one emitting progress updates.

An actionable alert template should contain:

```text
Job and environment:
Why the job matters / output deadline:
Run and affected data interval:
Links to job/run and investigation dashboard:
Owner and runbook:
First probes: input, errors, compute, or anomalous stage:
Conditions permitting retry/rerun:
```

After configuring, run a controlled test with a lab job. Verify notification routing, matched job set, and real recovery state. A monitor returning to OK does not replace reconciling outputs from a previously failed run.

## 9. Lifecycle Contract for Custom Jobs Using OpenLineage

OpenLineage models status updates of a run alongside its job and datasets. A single execution needs consistent identifiers across events; metadata can be enriched across the run lifecycle. [OpenLineage run cycle](https://openlineage.io/docs/spec/run-cycle/).

For Datadog's custom jobs path, the `jobType` job facet is required. Emit `START`, optionally `RUNNING` for in-progress updates, then `COMPLETE` or `FAIL` with the exact same run ID. Inputs/outputs drive lineage and must follow dataset naming recognized by Datadog. [Custom Jobs using OpenLineage](https://docs.datadoghq.com/data_observability/jobs_monitoring/openlineage/).

Design example:

```text
Stable job:
  namespace = lab://data-platform/jobs
  name = orders_daily_lab

Execution A:
  runId = UUID-A
  START -> RUNNING -> COMPLETE

Execution B:
  runId = UUID-B
  START -> RUNNING -> FAIL
```

Each new run uses a new UUID. Never generate a different UUID for `COMPLETE` of the same run, or the backend loses the key joining the lifecycle. When retrying telemetry submission, retain the original identifiers and payload rather than inventing a new run.

Never emit `COMPLETE` inside a `finally` block regardless of whether the work actually failed. Choose the terminal event from the task's true outcome. Also treat telemetry delivery failures and job failures separately: log both so telemetry drops neither hide a failed job as successful nor falsely mark a healthy business job failed simply because an intake endpoint was briefly unreachable.

## 10. Lab: Verify Lifecycle with Synthetic Custom Events

This lab verifies the ingest path and job/run display. It does not run Spark, read tables, or produce real ETL outputs. Therefore, results cannot confirm executor metrics, dataset lineage, or cluster costs are fully collected.

Prerequisites:

1. A Datadog organization/site with Jobs Monitoring available and appropriate lab scope.
2. An API key supplied via the environment's secret mechanism for direct HTTP intake.
3. Node.js 22 or newer, providing `fetch` and `AbortSignal.timeout` for deadline-bounded HTTP calls.
4. Outbound HTTPS to your site's exact intake endpoint and permissions to view jobs/runs.

Node provides the HTTP and timeout APIs used below. [Node.js global APIs](https://nodejs.org/api/globals.html#fetch).

Set environment variables via your shell or secret mechanism:

```text
DD_API_KEY=<LAB_ISSUED_API_KEY>
DD_DATA_OBS_LINEAGE_URL=<SITE_FULL_HTTPS_INTAKE_URL>
```

For the US1 site, Datadog docs use `https://data-obs-intake.datadoghq.com/api/v1/lineage` with Bearer API key auth. Other sites must use their exact site endpoint; never guess a hostname. This is a direct-intake example; authentication and URL when using the Agent proxy follow proxy configuration. [Custom jobs intake](https://docs.datadoghq.com/data_observability/jobs_monitoring/openlineage/#step-1-send-a-start-event).

Save the example below as `jobs-lab.mjs` in your lab environment:

```javascript
import { randomUUID } from "node:crypto";
import { setTimeout as pause } from "node:timers/promises";

function required(name) {
  const value = process.env[name];
  if (!value) throw new Error(`Missing configuration: ${name}`);
  return value;
}

async function main() {
  const mode = process.argv[2] ?? "success";
  if (!["success", "failure", "slow"].includes(mode)) {
    throw new Error("Use success, failure, or slow");
  }
  const endpoint = new URL(required("DD_DATA_OBS_LINEAGE_URL"));
  if (endpoint.protocol !== "https:" || endpoint.username || endpoint.password ||
      endpoint.search || endpoint.hash || endpoint.pathname !== "/api/v1/lineage") {
    throw new Error("Use the configured direct HTTPS lineage intake URL");
  }
  const apiKey = required("DD_API_KEY");
  const runId = randomUUID();
  const producer = "https://example.invalid/jobs-monitoring-lab/v1";
  const job = {
    namespace: "lab://data-platform/jobs",
    name: "orders_daily_lab",
    facets: {
      jobType: {
        _producer: producer,
        _schemaURL: "https://openlineage.io/spec/facets/2-0-3/JobTypeJobFacet.json",
        processingType: "BATCH",
        integration: "custom",
        jobType: "JOB"
      }
    }
  };

  async function emit(eventType) {
    const event = {
      eventType,
      eventTime: new Date().toISOString(),
      run: { runId },
      job,
      inputs: [],
      outputs: [],
      producer,
      schemaURL: "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent"
    };
    const response = await fetch(endpoint, {
      method: "POST",
      redirect: "error",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify(event),
      signal: AbortSignal.timeout(10000)
    });
    await response.body?.cancel();
    if (!response.ok) {
      throw new Error(`Lineage HTTP status: ${response.status}`);
    }
    console.log(JSON.stringify({
      stage: "event_accepted_http", runId, eventType, status: response.status
    }));
  }

  console.log(JSON.stringify({ stage: "lab_started", runId, mode }));
  await emit("START");
  const iterations = mode === "slow" ? 9 : 1;
  const delayMs = mode === "slow" ? 10000 : 1000;
  for (let i = 0; i < iterations; i++) {
    await pause(delayMs);
    await emit("RUNNING");
  }
  const terminal = mode === "failure" ? "FAIL" : "COMPLETE";
  await emit(terminal);
  console.log(JSON.stringify({ stage: "lab_finished", runId, terminal }));
  if (terminal === "FAIL") process.exitCode = 1;
}

main().catch(() => {
  console.error("Lab telemetry emission failed; inspect configuration and delivery evidence");
  process.exitCode = 2;
});
```

The example uses schema pointers to `RunEvent` and the dedicated facet schema. Keep them aligned with verified contracts/schemas when modifying an emitter. [OpenLineage RunEvent schema](https://openlineage.io/spec/2-0-2/OpenLineage.json).

Each invocation generates a new UUID, while all events in that invocation share the same UUID and job identity. `producer` is a URI identifying the emitter, not an address the script connects to. With no synthetic datasets in `inputs`/`outputs`, this lab does not test the lineage graph.

Run each mode one at a time in a configured lab terminal:

```sh
node jobs-lab.mjs success
node jobs-lab.mjs failure
node jobs-lab.mjs slow
```

Failure mode exits with code 1 per the synthetic scenario; telemetry submission failures exit with code 2. Slow mode waits roughly 90 seconds plus HTTP latency and emits bounded progress updates. These commands transmit metadata to Datadog, so keep the explicit lab namespace/job and never insert business data into payloads.

### Verify Results in Jobs Monitoring

Copy the run IDs from the console, then look up `orders_daily_lab` in the run's time window. Confirm one logical job holds the corresponding runs, terminal statuses, and durations matching the emitted timestamps.

| Lab case | Evidence to observe |
|---|---|
| Success | `START`/progress and terminal `COMPLETE` under the same run |
| Failure | A distinct run ending in `FAIL` |
| Slow | A run with longer duration and progress updates |
| Intake error | HTTP/configuration evidence; do not treat as a successful run |

HTTP 2xx only confirms the request was accepted at the HTTP intake layer. Verify that the job/run is processed and rendered properly; wait for environment ingest cycles before concluding data is missing.

If testing a duration monitor against the slow run, set a suitable lab threshold and verify Preview status and real evaluation/ingest timing. A single short test does not guarantee an alert fires before the terminal event. Anomalies also cannot build a baseline from just three synthetic runs.

The example includes no error facet or stack trace for the `FAIL` run. Add those per emitter schemas and data policies when detailed diagnostics are needed. Use real integrations when the goal is observing Spark stages, logs, or resources; synthetic scripts do not produce that evidence.

## 11. Diagnosing Missing Jobs/Runs or Mismatched Data

| Symptom | Check first | Next evidence |
|---|---|---|
| No jobs appear | Site/org, product, time window, and submission path | Intake status or integration diagnostics |
| Run appears stuck open | Terminal event, run ID, and emitter shutdown | Event delivery and real lifecycle |
| Every event creates a separate entity | Did job identity or run ID change improperly? | Diff namespace/name/runId across events |
| Job has status, no Spark resources | Integration path and workload type | Agent/listener/driver-executor telemetry |
| No lineage datasets | Inputs/outputs and naming conventions | Dataset identity recognized by integration |
| Same run displays inconsistently | Duplicate emitters or mismatched keys | Identify which integration/emitter owns lifecycle |
| Duration alert not evaluating | Job set, history, updates, and tech limits | Run evidence and monitor state |

For native integrations, use that platform's diagnostics. For example, init scripts run only at cluster startup; verify the script ran cleanly on the target cluster per Databricks guides. Never restart all production clusters just because a UI filter is misconfigured.

For custom emitters, keep non-sensitive local evidence including run ID, event type, timestamp, and submission status. A killed process may fail to emit a terminal event; combine scheduler/process evidence to distinguish a still-running job from a dead emitter.

Production emitters require reliable delivery design: timeouts, bounded retries, backoff, buffering unsent events, and clean shutdown handling. When retrying the same event, keep its original identifiers and event time intact. The lab script intentionally aborts on send errors, so it does not serve as a durable telemetry queue.

## 12. Manage Overhead, Metadata, and Cost

Jobs Monitoring has two notable collection families: Agents/listeners on compute and OpenLineage lifecycle events. On Spark, listeners react to scheduler events; Agents also collect metrics and optionally logs. Actual overhead depends on configuration and workload, so measure in your own environment. [Data Observability integration overhead](https://docs.datadoghq.com/data_observability/integration_overhead/#jobs-monitoring-overhead).

A deployment baseline should record:

```text
Runtime/client/integration versions:
CPU/memory footprint of observability components:
Job/run/stage counts and telemetry volume:
Collected driver/worker logs:
Sampling/filtering or temporary configs:
Compute cost and available billing data:
```

Disable or filter unnecessary logs after investigations, while retaining enough error evidence for owners. Never enable every source simultaneously and assume one universal overhead figure applies to the entire data platform.

In Databricks, Jobs Monitoring, Infrastructure Monitoring, Log Management, and Cloud Cost Management contribute distinct views. Having compute metrics does not prove DBU/cloud cost is fully integrated. [Databricks monitoring capabilities](https://docs.datadoghq.com/integrations/databricks/).

When reading cost efficiency, distinguish resource allocation, utilization, and allocated cost. Idle CPU is an investigation signal—not automatic proof you can remove workers without violating deadlines or memory limits.

Keep metadata stable: environment, team, logical job, and workspace. Run IDs are investigation identifiers and should never become new job names or unbounded custom metric dimensions. Dataset names, SQL, and error messages must also be treated as potentially sensitive metadata; emit only what observation requires.

## 13. Finish with Evidence of Both Runs and Outputs

An implementation meets its goal when it can answer:

- Which jobs and runs were collected within the right scope?
- How are status, duration, and success milestones defined?
- Can a failing or slow run be linked to matching logs, stages, or resource evidence?
- What coverage exists for inputs/outputs and downstream impact, and what is missing?
- Do alerts select the right jobs and provide concrete investigation actions?
- Is the real output ready and meeting data requirements beyond run status alone?

For the synthetic lab, record all three run IDs, timestamps, HTTP results, and rendered outcomes; explicitly note that Spark internals, costs, and dataset quality remain unverified. Remove unused lab configs and monitors within your owned scope, and revert any temporary log collection levels.

Jobs Monitoring turns "did today's data pipeline run?" into concrete evidence of runs, failing stages, resources, and downstream impact. Combining it with lineage and output quality checks separates execution success from data truly ready for users.