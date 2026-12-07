# Unified Service Tagging with env, service, and version

A request can generate a trace in the application, a log in a file, and metrics at the container layer. If the three sources use three different service names, an investigator has to guess how to connect them. Unified Service Tagging creates a shared identity set so data from the same workload is described consistently.

This identity set consists of **env**, **service**, and **version**. They help answer three questions: which environment is the workload running in, which service does it belong to, and which version is it running? The value of this tag set lies in consistency across actual data, not merely in having a configuration file declare all three lines.

## 1. Meaning of the three tags

Unified Service Tagging uses three reserved tags to support telemetry correlation and viewing data by environment, service, or version. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

| Tag | Question | Example |
|---|---|---|
| env | Which deployment context is the workload running in? | production, staging |
| service | Which service or application component produces the signal? | learning-api, notification-worker |
| version | Which release is producing the signal? | 2026.11.29.1, git-a1b2c3d |

Example of a value set:

```text
env:production
service:learning-api
version:2026.11.29.1
```

That is the identity of a service version in an environment. Host, pod, container, and request ID can aid deeper investigation, but they do not replace the three meanings above.

### 1.1. env is not access control

The environment tag serves classification and querying. The existence of env:production does not automatically create a policy restricting who can view data.

If permission separation is needed, you must identify the actual control mechanism in the organization. A pre-set dashboard filter by environment does not replace access control.

### 1.2. service is not a machine name

A service can run across multiple hosts or pods. A host can also run multiple services.

For example, learning-api remains the same service when scaled from two pods to six pods. If pod names are used as service, operational history is split by resource lifecycle.

### 1.3. version is not a request ID

One version serves many requests. Do not use per-request timestamps, per-task UUIDs, or user IDs as version.

The version value needs to link back to an identifiable release or artifact. Two different code builds need a clear way to distinguish versions.

## 2. The problem this tag set solves

Suppose the same application is described as follows:

| Signal | env | service | version |
|---|---|---|---|
| Traces | prod | learning-api | 2.8.0 |
| Logs | production | course-backend | latest |
| Container metrics | production | learning | None |

Each source may send data successfully, yet when filtering by service:learning-api, the investigator cannot find all the expected data.

After unifying:

| Workload signal | env | service | version |
|---|---|---|---|
| Application traces | production | learning-api | 2.8.0 |
| Application logs | production | learning-api | 2.8.0 |
| Container metrics with matching context | production | learning-api | 2.8.0 |

The second table is a verification target for applicable signals, not a claim that every infrastructure metric or every dependency span will always carry all three tags.

A CPU metric on a host running multiple applications must be understood at host scope. Assigning it to a single application version can distort its semantics.

## 3. Choosing stable, governable values

### 3.1. env convention

Choose a consistent value set. For example, if production is already used, do not also invent prod, Production, and live for the same context.

Distinguish attributes that have separate meanings:

| Information | Semantically appropriate tag |
|---|---|
| Application environment | env |
| Deployment region | region or matching convention |
| Execution cluster | cluster or platform attribute |
| Owning team | team or ownership convention |

Do not stuff everything into a very long env string if it can be described by independent attributes. Environment queries become harder when each region uses an unstandardized name.

### 3.2. service convention

Name service along the boundaries the team wants to operate and investigate.

For example:

- learning-api handles learning requests.
- enrollment-worker processes enrollments asynchronously.
- notification-worker sends notifications.

Components may share a repository or artifact yet still have different operational responsibilities. Conversely, each replica having a different runtime name does not mean separate services should be created.

Do not include the environment in the service name when environment already has its own tag, unless there is a clear design reason. Using learning-api across production and staging is usually more convenient for comparisons than two unrelated names.

### 3.3. version convention

Some options you can use:

| Option | Point to ensure |
|---|---|
| Release version | Not unintentionally reused for two different artifacts |
| Build number | Traceable back to pipeline and artifact |
| Git revision | Identifies the released code |
| Combined format | Stable convention that does not increment per request |

The label latest cannot distinguish successive code builds if it is always reused. An identifier that looks detailed yet cannot be traced back to an artifact is also of little help during investigation.

Version should change with the deployed application build, supporting impact comparison across releases. [Tags: Set Once, Access Everywhere](https://www.datadoghq.com/blog/unified-service-tagging/)

## 4. Establishing a source of truth for identity

The same three values may need to appear in multiple configuration mechanisms, but they should not be entered manually and independently everywhere.

A recommended model:

```mermaid
flowchart TB
    RELEASE[Release and environment info] --> DEPLOY[Deployment configuration]
    DEPLOY --> SDK[Application SDK configuration]
    DEPLOY --> META[Workload or container metadata]
    DEPLOY --> LOGCFG[Logs configuration and context]
    SDK --> TR[Traces]
    META --> CM[Workload metrics]
    LOGCFG --> LG[Logs]
    TR --> DD[Datadog]
    CM --> DD
    LG --> DD
```

The pipeline can obtain version from the artifact and env from the deployment target. From there, the same values are passed into the SDK, metadata, and log pipeline via the appropriate mechanisms.

This is a way to organize configuration; it does not mean a pipeline variable automatically flows through every path without mapping or an ingestion mechanism.

## 5. Configuration in applications and containers

### 5.1. Datadog SDK configuration

With an SDK that supports the corresponding variables:

```bash
export DD_ENV="staging"
export DD_SERVICE="learning-api"
export DD_VERSION="2026.11.29.1"

# Start the application already instrumented per language instructions.
```

The variables must reach the right application process. Exporting in a terminal does not automatically modify the environment of an already-running service.

Installing the SDK and initializing instrumentation remain separate tasks. The three variables do not create traces if the application does not yet have a recording mechanism.

### 5.2. Docker metadata example

Illustrative Compose snippet:

```yaml
services:
  learning-api:
    image: registry.example/learning-api:2026.11.29.1
    environment:
      DD_ENV: staging
      DD_SERVICE: learning-api
      DD_VERSION: "2026.11.29.1"
    labels:
      com.datadoghq.tags.env: staging
      com.datadoghq.tags.service: learning-api
      com.datadoghq.tags.version: "2026.11.29.1"
```

In a complete setup, Docker uses the variables for the tracer and the corresponding labels for metadata. The Agent needs appropriate workload discovery capability. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

This is only the workload identity part; the image is an example. It does not yet configure the Agent, instrumentation, trace-receiving network, or log collection.

Place the application's tags on the actual application container. Tags on the Agent container do not automatically describe every service the Agent observes.

### 5.3. Kubernetes

The standard labels include:

```yaml
tags.datadoghq.com/env: staging
tags.datadoghq.com/service: learning-api
tags.datadoghq.com/version: "2026.11.29.1"
```

In a complete Kubernetes setup, apply the labels to the workload and pod template, and supply the corresponding variables to the tracer via an appropriate deployment mechanism. Verify the actual pod after deployment, rather than looking only at the source template.

Do not arbitrarily modify pod selector labels just to change version. Observability identity configuration must be placed in the right location without breaking workload control relationships.

## 6. Logs must preserve the same identity

A tracer having env, service, and version does not guarantee that every log has them.

Check how logs are emitted:

- Does the logger receive context from instrumentation?
- Does the file collection pipeline attach the right service and tags?
- Is container metadata discovered properly?
- Does the JSON payload record a different service?
- Does the pipeline alter or map attributes?

Datadog helps improve log-and-trace correlation by injecting trace IDs, span IDs, along with env, service, and version into log attributes. Data must be parsed into the appropriate attributes. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

### 6.1. Two different levels of correlation

| Correlation level | What is needed? | What can it do? |
|---|---|---|
| By service and deployment | Consistent env, service, version | Find logs for the same service and version |
| By a specific execution | Proper trace and span context | Find logs tied to a trace or span |

The three tags are not enough to distinguish thousands of requests from the same version. Do not put request IDs into version to compensate for missing correlation.

### 6.2. Do not fabricate trace IDs

If a log has no associated trace, do not generate a random trace ID and expect it to link with APM.

Correlation context must come from actual tracing. At the same time, a log with a trace ID may still point to a trace that is no longer available due to collection or retention behavior. Logs and traces have independent sampling policies. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

## 7. Metrics have different scopes

Distinguish between:

| Signal type | How to interpret identity |
|---|---|
| Application trace | Tied to the executing service and version per instrumentation |
| Application metric | Requires library or emission path to preserve proper context |
| Container metric | Can use workload metadata when supported by the collection path |
| Host metric | Describes the host, which may run multiple services |
| Integration metric | Must check the instance and resource being measured |

Tags can be configured at the Agent or per integration; the configuration scope affects which data receives the tags. [Assigning Tags](https://docs.datadoghq.com/getting_started/tagging/assigning_tags/)

Do not assign service:learning-api globally to a host that also runs workers and then treat all host CPU as CPU belonging solely to the API.

Similarly, an application's version may change many times while the host does not. A version tag at the host layer does not always accurately describe individual processes.

For custom metrics, confirm whether the library and actual emission mechanism preserve all three values. Do not assume every library reads all DD_ variables in the exact same way.

## 8. Avoiding conflicting context

### 8.1. One environment spelled multiple ways

If traces say production and logs say prod, filtering by one value misses the other. Normalize at the configuration source instead of forcing every query to remember two names forever.

### 8.2. Setting the same key at multiple layers

If the Agent has a global env while a workload belongs to another env, check the actual received data. Do not assume a later layer always overrides an earlier one.

Multiple tagging mechanisms can be additive. Conflicts must be eliminated by design, not handled through assumptions about precedence.

### 8.3. Differing version in variable and label

Example:

```text
SDK: version=2.8.0
Container label: version=2.7.9
```

In that case, traces and container metrics may be classified as two different releases even though they come from the same workload.

The fix is to synchronize from release metadata and then verify new data. Editing a widget to merge both does not fix wrong identity at the source.

### 8.4. One value mistakenly applied to all dependencies

An application calling a database does not mean the database runs the same application version. When reading dependency spans or metrics, preserve the exact scope each signal describes.

Do not demand that every component in a trace carry the same version just to make a table look uniform.

## 9. Using version to investigate deployments

Suppose production is running two versions of learning-api in parallel:

| Version | Illustrative traffic share | Symptom |
|---|---|---|
| 2.7.9 | Majority of traffic | Baseline behavior before change |
| 2.8.0 | Portion of traffic | Shows increased latency |

A query using only service and env can mix both groups. Filtering or grouping by version reveals the difference.

Investigation workflow:

1. Identify the affected environment and service.
2. Check which versions are emitting data in that window.
3. Compare errors and latency by version.
4. Open traces and logs for the anomalous group.
5. Cross-check code, configuration, and dependency changes.
6. Confirm the hypothesis before concluding the release is the cause.

You must also compare request types, traffic volume, and deployment locations. Two versions may be serving different groups of requests.

Do not average per-group percentiles as if that were the overall percentile for all requests. When evaluating overall distribution, use a calculation compatible with the source data.

### Version helps ask questions, not prove causation on its own

An error appearing at the same time as a new version is a lead. You still need evidence of the execution path and related conditions to confirm the cause.

If version is missing or reuses the latest label, this isolation step becomes much harder.

## 10. Verifying with queries and live data

### 10.1. Traces

In trace search, choose the appropriate time range and filter:

```text
env:staging service:learning-api version:2026.11.29.1
```

Open a result to inspect the service's own context. Do not conclude solely from a value appearing in autocomplete suggestions.

Trace search syntax has its own rules by attribute and search type. [Trace Explorer Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/)

### 10.2. Logs

Search logs for the same scope:

```text
env:staging service:learning-api version:2026.11.29.1
```

Open a new event and confirm the values after the pipeline. If logs lack version, investigate the context-attachment path instead of merely dropping the version filter and concluding everything is unified.

### 10.3. Metrics

Pick a metric whose collection path is designed to carry workload identity. Inspect the actual tags present, filter by env and service, and group by version when appropriate.

Do not use a host metric without version as evidence that the tracer is misconfigured. Verification must fit the data type.

### 10.4. Verification matrix

| Signal | env | service | version | New evidence |
|---|---|---|---|---|
| Application trace | Correct | Correct | Correct | A post-deployment request |
| Application log | Correct | Correct | Correct | A post-deployment event |
| Applicable workload metric | Correct | Correct | By design | New data points |
| Host metric | Host-scoped | By design | Do not force per-application | New data points |

Every cell must be confirmed or explained by design. Do not mark "correct" merely because the source file contains the desired value.

## 11. Changing conventions and historical data

Changing tags at the source primarily affects data emitted under the new configuration. Do not assume all history will be rewritten.

If renaming a service, review:

- Dashboards and monitors filtering the old name.
- Related catalogs or ownership records.
- Logs and traces from still-running versions.
- The transition period with two names.
- Documentation and automation tools.

A seemingly small rename can break how data is found. You need a transition plan within the assigned scope, along with evidence that new data already uses the new convention.

At the same time, do not reuse the same version for two different code contents just to reduce the number of values. Data governance must preserve investigative meaning.

## 12. Design and verification exercise

### Context

An API and a worker run in staging and production. The team is preparing to release a new version and needs to compare before and after deployment.

### Requirement 1: Build an identity table

Record env, service, and version for each workload. Explain why the API and worker use the same or different service names based on operational responsibility.

### Requirement 2: Choose configuration sources

Specify where the pipeline obtains version, where env is determined, and how the same values are delivered into the SDK, metadata, and logs.

Do not describe something as "automatic" without naming the component performing the mapping.

### Requirement 3: Implement in a practice environment

Apply the configuration appropriate for the assigned platform. If using containers, distinguish the application container from the Agent.

### Requirement 4: Emit new data

Generate an allowed synthetic request or job. Verify the trace, log, and applicable metric against the matrix above.

### Requirement 5: Compare two versions

Use two different versions in test data, filtering or grouping to distinguish them. Note what can be concluded and which traffic differences must be considered.

### Requirement 6: Diagnose an identity fault

Pick a hypothetical scenario such as service in logs differing from the SDK, or env set at two layers. Describe what evidence to collect and where to fix it.

Do not modify production to create faults for the exercise.

## 13. Knowledge self-check

1. What three questions do env, service, and version answer?
2. Why are pod names or request IDs unsuitable replacements for service or version?
3. What problem does a host running multiple services cause if service is set globally?
4. Why does exporting DD_ENV in a terminal not guarantee an already-running service receives it?
5. How might container metadata and tracer configuration require the same values through two different mechanisms?
6. The three tags help correlate by service, but what is still missing to link to a specific trace?
7. Why must data be verified after the pipeline?
8. When the SDK and label have different versions, where should the fix be made?
9. Does a new version coinciding with the time of an error prove causation?
10. What operational resources need to be reviewed when renaming a service?

Unified Service Tagging creates an identity contract across telemetry sources. When that contract is maintained from release through to live data, you can locate the right environment, service, and version without guessing how to stitch each signal together.