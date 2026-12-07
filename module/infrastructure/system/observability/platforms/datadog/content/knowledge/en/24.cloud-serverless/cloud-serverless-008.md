# Observing ECS Fargate, Azure Functions, and Cloud Run by Support Matrix

ECS Fargate, Azure Functions, and Cloud Run all reduce server management overhead. However, they do not share the same execution model, system access capabilities, or ways to install observability components. An Agent configuration that works on a virtual machine cannot be copied verbatim across every serverless environment.

In Datadog, you must distinguish data provided by cloud integrations from data inside the application. You may see request counts and CPU without traces, have logs via cloud without request correlation, or instrument a runtime while an add-on feature remains unsupported.

This lesson belongs to the **Cloud and Serverless** section of the Datadog curriculum. The goal is to choose an observation path matching actual configuration, verify received data, and use metrics, logs, traces, and deployment context to investigate errors or latency.

Support examples are referenced against official documentation as of **2026-11-29**. Before deploying, verify the exact page for your platform, runtime, version, and Datadog site.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish ECS Fargate tasks, Azure Function Apps, and Cloud Run services/revisions.
- Separate cloud metrics, container metrics, logs, and traces into independently verifiable data paths.
- Select a Datadog deployment method matching platform support.
- Avoid misapplying EC2, Kubernetes, or VM instructions to a serverless workload.
- Verify data after rollouts, across multiple versions, during scaling, and during low traffic.
- Document observation limits rather than assuming every Datadog feature exists in every environment.

You do not need to stand up all three platforms. Practice on one available platform, then use the decision table to evaluate the other two.

## 2. “Supported” Must Be Tied to a Specific Configuration

Saying “Datadog supports Cloud Run” is not enough to choose an installation method. You also need to answer:

| Element to Confirm | Example Questions |
|---|---|
| Workload | Cloud Run service, job, or function? |
| Runtime | Java, Node.js, Python, or .NET? Which version? |
| Execution environment | Which OS, CPU architecture, execution generation, or hosting plan? |
| Installation method | Agent sidecar, in-container, extension, or compatibility layer? |
| Signals | Cloud metrics, enhanced metrics, logs, traces, or profiling? |
| Release stage | Is the feature generally available or in Preview? |
| Component version | Which Agent, SDK, image, or extension version was verified? |
| Datadog site | Are that feature and method supported on the target site? |

A language having tracing support does not mean every runtime version, library, or hosting plan is supported. Similarly, trace support does not imply profiling or a security feature is supported.

In the design document, write a testable statement:

> Service checkout-api runs Java on ECS Fargate Linux; this rollout selects container metrics, traces, and logs via defined paths. Additional features will be evaluated separately.

This statement is far more useful than writing “enable full observability.”

## 3. Understand the Operational Unit

| Platform | Units to Identify | Frequently Changing or Replaced Units | What to Retain for Investigation |
|---|---|---|---|
| ECS Fargate | Cluster, ECS service, task, and container | Task definition revision, new task | Task ARN, container, and application version |
| Azure Functions | Subscription, Function App, and function | New deployment or execution instance | Function App/resource ID, function, and environment |
| Cloud Run | Project, service, and revision | New revision, new instance | Service, revision, and application version |

Do not use an ephemeral instance as the sole object for long-term dashboards. When instances cycle, you still need to view service behavior across deployments.

Conversely, when investigating a specific error, grouping solely by service can mask differences between tasks or revisions. You need to drill down from service level to the relevant execution unit.

Example:

```text
Overview:
  checkout-api / production / version 2026.11.29

Investigation:
  which task or revision handled the failing request?
  which container or function emitted the log?
  did errors start before or after rollout?
```

## 4. Three Data Layers to Design Separately

### 4.1. Data from the Cloud Platform

Cloud integration retrieves metrics and resource metadata published by the cloud service. This is the first layer for checking traffic, status, and resources per each service's capabilities.

A cloud connection alone does not prove in-application spans or all logs exist.

### 4.2. Data from Inside the Workload

The Agent, Serverless Agent, extension, or compatibility layer paired with an SDK can add deeper data per supported method.

Conceptual diagram:

```mermaid
flowchart LR
    C[Cloud APIs] --> I[Cloud integration]
    I --> M[Metrics and resource metadata]

    A[Instrumented application] --> R[Platform-appropriate receiver]
    R --> T[Traces and application telemetry]

    A --> L[Log sources]
    L --> F[Selected log path]
    F --> D[Datadog Log Management]

    M --> O[Investigation by service and deployment]
    T --> O
    D --> O
```

The name and placement of the “receiver” differ across the three platforms. Do not turn this conceptual diagram into a requirement to run a full Agent on every platform.

### 4.3. Data for One Request or Task

Investigating a single request requires instrumentation creating spans and propagating context across supported boundaries. A cloud request counter cannot replace a trace.

For asynchronous workloads, check context across queues or event triggers. Two spans occurring close in time do not prove they belong to the same task.

## 5. ECS Fargate: Observe by Task

### 5.1. Agent Deployment Model

With the ECS Fargate Agent method, the Agent runs as an additional container in the same task definition as the application. The Agent reads from the task metadata endpoint, which is scoped to the task. Agent configuration uses `ECS_FARGATE=true`. [Amazon ECS on AWS Fargate](https://docs.datadoghq.com/integrations/ecs_fargate/).

```text
ECS task
├── application container
│   ├── handles requests
│   └── SDK generates traces if installed
├── Datadog Agent container
│   ├── collects container metrics from task metadata
│   └── receives telemetry per configuration
└── log router if choosing a method that requires one
```

An Agent in task A does not observe other tasks of the service. When the service scales, new tasks must launch from a configuration containing the corresponding observability components.

Do not take an EC2 Agent daemon guide and apply it unchanged to Fargate. The deployment unit here is the task and containers within that task.

### 5.2. Example Agent Configuration Snippet

The JSON snippet below illustrates only part of a container definition, not a complete deployable task definition:

```json
{
  "name": "datadog-agent",
  "environment": [
    { "name": "ECS_FARGATE", "value": "true" },
    { "name": "DD_APM_ENABLED", "value": "true" },
    { "name": "DD_SITE", "value": "<DATADOG_SITE>" }
  ]
}
```

You still must choose an appropriate image/version, provide the API key via the environment's secret mechanism, allocate CPU/memory, and complete task definitions per official guidance.

Enabling `DD_APM_ENABLED` only readies the receiver for traces. The application still requires the SDK and runtime-appropriate instrumentation initialization.

For the in-task APM path documented for Fargate, guidance recommends leaving `DD_AGENT_HOST` unset; default localhost suits that model. Do not copy EC2 IP-lookup logic from an ECS-on-EC2 guide. [Trace Collection on ECS Fargate](https://docs.datadoghq.com/integrations/ecs_fargate/#trace-collection).

### 5.3. Logs Need a Separate Path

One option is FireLens with Fluent Bit as a log router; another is sending logs through CloudWatch Logs and forwarding to Datadog.

AWS supports FireLens for Linux on Fargate; Windows containers do not support FireLens. Therefore, a Fargate Linux log router example is not universal across OSes. [FireLens in Amazon ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/using_firelens.html).

In the lab, build a table:

| Container | Log Source | Chosen Path | Owner |
|---|---|---|---|
| Application | stdout/stderr or designed source | FireLens or CloudWatch path | Application and platform teams |
| Agent | Agent operational logs | Per diagnostic configuration | Platform |
| Log router | Forwarding error logs | Retained location for pipeline investigation | Platform |

Do not assume the Agent collects logs just because container metrics appeared. Verify a known log from the application along the exact chosen path.

If two routes forward the same log set concurrently, document the purpose and splitting criteria. Otherwise, the same event may appear multiple times.

### 5.4. Limits and Resource Budgets

Task budgets must cover both the application and observability components. When inspecting memory usage, distinguish:

- Application memory.
- Agent or log router memory.
- Container limits.
- Overall task limits per configuration.

Never use total task utilization to conclude the entire increase is application heap.

Capabilities such as Live Processes or network monitoring must be evaluated separately by Agent, OS, and configuration. Do not conclude Fargate can never provide process data, nor assume full host privileges exist. Datadog provides dedicated network guidance for ECS Fargate with specific version and configuration requirements. [Cloud Network Monitoring Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Another boundary: ECS Fargate is not among environments supported by Single Step Instrumentation in current compatibility tables. That does not mean APM on Fargate is unsupported; you must pick a suitable instrumentation method. [Single Step Instrumentation Compatibility](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/compatibility/).

### 5.5. Fargate Acceptance

A test run can follow this order:

1. Confirm actual running tasks use the new task definition revision.
2. Confirm observability containers started and are not crash-looping.
3. Locate container metrics for the exact task.
4. Send a request with a marker ID.
5. Locate the request's trace and log within chosen scope.
6. Confirm newly spawned post-rollout tasks also report data.
7. Check CPU/memory consumption of added components.

Checking only old still-running tasks can miss errors in the newly deployed revision.

## 6. Azure Functions: Choose Path by Runtime, OS, and Plan

### 6.1. Do Not Equate a Function App with a Virtual Machine

A Function App is the management and deployment unit for functions. Having permission to configure a Function App does not mean you can install a host Agent like on a self-managed server.

Start with an inventory:

```text
Subscription:
Resource group:
Function App:
Runtime and version:
OS:
Hosting plan:
Worker model if applicable:
Trigger used:
Instrumentation method:
SDK or add-on component version:
```

Trigger type matters. An HTTP function, queue-triggered function, and timer function generate verification activity differently.

### 6.2. Current Installation Paths

Datadog's Azure Functions documentation lists .NET, Node.js, Python, Java; Windows/Linux; and Dedicated, Premium, Consumption, and Flex Consumption plans. Pick an actual combination supported by both the platform and runtime guide rather than assuming every combination is valid.

Recommended approaches include the .NET APM Extension for .NET Windows on Dedicated/App Service or Premium; other setups follow Serverless Compatibility Layer plus SDK guidance. Documentation also notes `DD_AZURE_RESOURCE_GROUP` for Flex Consumption and not setting `DD_AGENT_HOST` or `DD_TRACE_AGENT_URL` in this serverless approach. [Install Serverless Monitoring for Azure Functions](https://docs.datadoghq.com/serverless/azure_functions/).

A team decision table might look like:

| Confirmed Configuration | Action Required |
|---|---|
| .NET Windows, Dedicated or Premium | Follow the extension branch for that configuration |
| Node.js, Python, or Java | Follow the exact compatibility layer and SDK branch |
| .NET with other configurations | Check the installation branch matching the app model |
| Flex Consumption | Verify plan-specific parameters |
| Unconfirmed runtime/version | Keep status as “support unverified” for that feature |

Do not substitute similar-sounding plan names for evidence. Record exact environment names and IDs in the deployment record.

### 6.3. Separate Integration Metrics from Application Telemetry

The Azure Functions integration provides service-listed metrics such as `azure.functions.function_execution_count` and `azure.functions.requests`. They mean different things; never assume HTTP request count equals function execution count across all trigger types. [Azure Functions Integration](https://docs.datadoghq.com/integrations/azure-functions/).

You need two sets of evidence:

- Platform data: locate the right Function App and confirm metrics exist at the source.
- Application data: locate a trace for the verification invocation after deploying instrumentation.

If metrics exist while traces do not, hypotheses include the SDK not loading, incorrect startup, uninvoked app, failing egress, or querying the wrong scope. Do not immediately conclude the cloud integration is broken.

### 6.4. Check Initialization Timing

Instrumentation typically must initialize before the application code it monitors. Startup, worker, and packaging configurations vary by runtime.

In the verification record, note:

1. How the instrumentation component enters the deployment artifact.
2. Where it initializes during startup.
3. Which version was selected.
4. Where site and service settings are loaded from.
5. Whether the Function App actually received the new deployment.

Do not merely check that a package name sits in source code. A dependency in the repository missing from the deployed artifact does not prove instrumentation is running.

With .NET, do not assume every function uses the same startup model either. Documentation for isolated workers or other execution models must be checked before copying initialization snippets.

### 6.5. Logs and Asynchronous Invocations

Pick a log path suited to your Azure environment and verify it separately. Installing a tracing component does not prove all Function App log sources are forwarded to Datadog.

For a queue trigger, a test should include:

- A test message with a non-sensitive marker ID.
- Evidence the function received the message.
- Log of the execution.
- Trace or span as supported by instrumentation.
- Processing outcome and retry info, if any.

If a message is reprocessed, invocation count can exceed unique business messages. Do not call every such discrepancy duplicate collection; inspect retry mechanics and what is being counted.

## 7. Cloud Run: Distinguish Service, Job, and Function

### 7.1. Select the Exact Workload Type First

Datadog provides separate guides for Cloud Run containers, jobs, and functions. Serverless Monitoring for Cloud Run Jobs is in Preview as of the reference date; do not treat that as identical support to standard Cloud Run services. [Google Cloud Run in Datadog](https://docs.datadoghq.com/serverless/google_cloud_run/), [Cloud Run Jobs](https://docs.datadoghq.com/serverless/google_cloud_run/jobs/).

The primary lab here chooses a **container-based Cloud Run service**. If your environment uses jobs or functions, follow the matching documentation branch and record remaining verification items separately.

Operational differences matter:

| Workload | Activity Pattern to Check |
|---|---|
| HTTP Service | Requests, responses, concurrency, and traffic-receiving revisions |
| Job | Executions, tasks, completion status, and retries |
| Function | Triggers, invocations, and function dependencies |

A healthy job does not need to resemble an HTTP service receiving steady requests. Health checks or monitors must reflect the workload's activity pattern.

### 7.2. Two Instrumentation Methods for Containers

Two manual approaches are documented for Cloud Run containers:

- **In-container:** the Datadog component wraps the application process inside the same container.
- **Sidecar:** the Datadog component runs in a separate container within the service.

In-container offers a direct stdout/stderr path; sidecar carries additional requirements for logs and dedicated resources. Choose based on workload structure, isolation needs, and acceptable overhead. [Choosing an Instrumentation Method for Containers](https://docs.datadoghq.com/serverless/google_cloud_run/containers/).

The two methods differ beyond image placement. They affect startup, log reading, resource allocation, and how failures are diagnosed when one component fails to start.

Never install both methods concurrently on the same application just to “be sure data arrives.” Pick one architecture, verify it, and expand only with explicit justification.

### 7.3. Java Example with In-Container

Suppose the image already contains the Java app at `/app/app.jar` and the Datadog Java agent at `/app/dd-java-agent.jar`. A Dockerfile snippet illustrating process wrapping:

```dockerfile
COPY --from=datadog/serverless-init:<PINNED_TAG>      /datadog-init /app/datadog-init

ENV JAVA_TOOL_OPTIONS="-javaagent:/app/dd-java-agent.jar"

ENTRYPOINT ["/app/datadog-init"]
CMD ["java", "-jar", "/app/app.jar"]
```

This is a fragment to merge into a complete Dockerfile. Replace `<PINNED_TAG>`, supply artifacts, and configure base image, file permissions, and runtime settings appropriately.

The key is that `serverless-init` wraps the application command; the Java agent still must be loaded. For in-container logs, documentation uses `DD_LOGS_ENABLED=true` to read stdout/stderr. [Java Cloud Run In-Container Instrumentation](https://docs.datadoghq.com/serverless/google_cloud_run/containers/in_container/java/).

Never bake API keys into the Dockerfile or image. Supply credentials via appropriate runtime/secret mechanisms and verify the target site.

If the application already uses a custom entrypoint, review the full command chain before editing. Skipping a startup script can prevent the app from receiving arguments or handling lifecycle signals properly.

### 7.4. Java Example with Sidecar

With a sidecar, the application still needs instrumentation. Direct log collection uses a shared volume and a file written by the logging library; the sidecar reads that path via `DD_SERVERLESS_LOG_PATH`. Align `service`/`env`/`version` values and configure each container properly. [Java Cloud Run Sidecar Instrumentation](https://docs.datadoghq.com/serverless/google_cloud_run/containers/sidecar/java/).

Diagram:

```text
Cloud Run instance
├── application container
│   ├── Datadog Java agent
│   ├── handles HTTP requests
│   └── writes JSON logs to /shared-volume/logs/app.log
└── serverless-init sidecar
    ├── receives telemetry per configuration
    └── reads logs from shared volume
```

Verify each piece:

| Checkpoint | Expected Evidence |
|---|---|
| Volume | Both containers mount the same volume at chosen paths |
| Application | Logging library actually writes the file |
| Sidecar | Read path matches the file or file pattern |
| Startup | Observability component becomes ready per deployment config |
| Application port | Still matches service configuration |
| Egress | Data reaches the right site with valid credentials |

Mounting a volume alone does not automatically turn stdout into a log file. A log appearing in application console output does not prove the sidecar is reading it.

Do not assume uncaught errors not written by the logging library appear automatically in the shared file either. Exception handling and stderr paths must be checked against the log design.

### 7.5. Revisions and Traffic Splitting

When deploying a new revision, record:

- Which revision includes the new instrumentation.
- Which revision receives traffic.
- Traffic split percentage or request conditions used in testing.
- Application version tagged on telemetry.
- Rollout timing and verification window.

If test requests still hit an old revision, results do not reflect the new configuration. If dashboards aggregate both old and new revisions, averages can hide errors isolated to one revision.

Do not assign arbitrary differing `version` labels between the application and observability components. Version values must trace back to the artifact or release being evaluated.

## 8. Comparison Table for Choosing an Observation Path

| Item | ECS Fargate | Azure Functions | Cloud Run Container Service |
|---|---|---|---|
| Deployment unit to inspect | Task definition and running tasks | Function App and actual artifact/runtime | Service and running revisions |
| Starting point for cloud data | Scoped AWS integration | Scoped Azure integration | Scoped Google Cloud integration |
| An in-workload data method | In-task Agent container and SDK | Extension or compatibility layer with SDK per config | In-container or sidecar and instrumentation |
| Logs to verify | Log driver/router or selected cloud route | Environment-appropriate log route | Cloud route or direct logs per chosen method |
| Scale/rollout risk | New tasks missing observability config | New artifact/instance failing to load instrumentation | New revision or sidecar config mismatch |
| Entity kept for investigation | Task ARN/container/version | Resource ID/function/version | Service/revision/version |
| Additional features | Verify separately by Agent, OS, and version | Verify separately by runtime, OS, plan | Verify separately by workload and runtime |

This table is a selection tool, not a blanket guarantee of features. Before deployment, translate each chosen cell into concrete configuration and supporting evidence.

## 9. Standardize Identity While Keeping Source Identifiers

An application may deploy across multiple platforms, yet each deployment unit still needs meaningful service naming.

Example:

```text
DD_ENV=staging
DD_SERVICE=checkout-api
DD_VERSION=2026.11.29.1
```

These are illustrative values. Keep naming consistent across the application, observability components, and cloud labels/tags where applicable.

At the same time, preserve source identifiers:

- ECS task ARN and service/container metadata.
- Azure resource ID and Function App/function.
- Google Cloud project, Cloud Run service, and revision.

Never replace all source identifiers with a single `service:checkout` tag. When tracking down a failed execution, you still need to know which task, function, or revision was involved.

A mapping table prevents confusion:

| Meaning | Organization-Wide Value | Preserved Source Identifier |
|---|---|---|
| Environment | staging or production | Actual account/subscription/project |
| Application unit | checkout-api | ECS service, Function App, or Cloud Run service |
| Release | 2026.11.29.1 | Task revision, artifact, or Cloud Run revision |
| Owner | payments | Deployment-owning team details |

Do not infer that tags present on cloud metrics automatically appear on spans and logs with identical values. Verify each signal post-rollout.

## 10. Verify Using a Known Operational Flow

### 10.1. Prepare the Test

Select a lab environment and an endpoint or trigger causing no unintended business side effects.

Record:

```text
Test ID:
Platform:
Resource:
Deployed version:
Start time:
Trigger type:
Expected outcome:
Selected cloud metric:
Verification log:
Expected trace or span:
```

An identifier such as `serverlessprobe20261129a` can appear in the test request's logs. Never use credentials or user data as a test marker.

### 10.2. Check Each Path Separately

| Path | Acceptance Question |
|---|---|
| Cloud metrics | Are data points for the exact resource present in the matching window? |
| Container/enhanced metrics | Is the selected data type arriving from deployed components? |
| Traces | Is there a trace for the test run with right `service`/`env`/`version`? |
| Logs | Is the verification log present from the exact source and deployment? |
| Correlation | Can you pivot from log or trace to the same run and resource? |
| Component health | Are Agent/extension/sidecar reporting errors or resource exhaustion? |

Cloud metrics have their own latency and publishing cadence. Do not expect every path to appear simultaneously or with identical point counts.

### 10.3. Do Not Test Only One Warm Request

A single request after an instance settles tests only part of the behavior. Within what your environment permits, consider scenarios:

- First operation after deployment.
- Operation after instance stabilization.
- Spawning an additional task or instance.
- Shifting traffic to a new revision.
- One controlled error operation.
- Async task with retries.
- Low-activity workload or idle gap.

You do not need to force scale-to-zero or disrupt production workloads to generate samples. Pick tests appropriate for the environment and clearly document unverified scenarios.

### 10.4. Distinguish Measurements Across Layers

Caller-observed response time can include segments outside the handler or application spans. Sources can also aggregate differently.

If latency numbers disagree, check:

1. Are you comparing the exact same request or request set?
2. Same time window and time zone?
3. Same unit and statistic type?
4. Which segment does the platform metric measure?
5. Which spans does the trace contain, and are uninstrumented gaps present?
6. Did sampling or filters alter the dataset?

Never take a discrepancy between two charts as proof instrumentation is broken before understanding what each measures.

## 11. Investigating Cold Starts, Concurrency, and Resources

### 11.1. Cold Start Is a Hypothesis Needing Evidence

When the first request is slow, several possibilities exist:

- Runtime or application initialization.
- Loading dependencies.
- Establishing initial connections.
- Observability component not yet ready.
- External dependency slowness.
- Request landed on a different version or instance.

Comparing the first request against subsequent requests in the same scope can frame a hypothesis. However, do not label every slow initial request a cold start without supporting signals or evidence.

If your chosen platform or method provides initialization data, use the exact metrics/spans described in docs. Never invent a metric name assuming Datadog always emits it.

### 11.2. Concurrency Changes How CPU and Latency Are Read

An instance may handle multiple concurrent operations depending on platform and configuration. Rising CPU paired with rising latency does not automatically mean more CPU is needed; it could stem from concurrency, internal queuing, or dependencies.

In the lab, also record:

| Information | Purpose |
|---|---|
| Traffic or task count | Know actual load |
| Concurrency or equivalent setting | Understand parallel execution level |
| Task/instance count | Distinguish insufficient capacity from active scaling |
| Errors and retries | Spot added load from reprocessing |
| Observability CPU/memory | Separate overhead from application resources |

Do not multiply one task limit by every container to represent total system capacity.

### 11.3. Short Lifetimes Affect Telemetry Delivery

Workloads can terminate or be replaced before you open the investigation view. Thus, verify telemetry delivery during short runs and normal lifecycle shutdowns.

Do not assume buffers always flush in time when processes are abruptly killed. Choose components supported for the environment and test scenarios the actual workload encounters.

A custom background loop sending telemetry must also fit the platform's CPU allocation and lifecycle model. Never assume “process has not exited” means background tasks run just like on a VM.

## 12. Control Overhead and Cost

Every added component consumes CPU, memory, network, or startup time. Cost resides not only in Datadog, but also in cloud compute running Agents/sidecars, log pipelines, and generated data volumes.

Compare before and after under equivalent load:

| Group | What to Measure |
|---|---|
| Application | Latency, errors, throughput, and resources |
| Initialization | Readiness time and first-request timing |
| Observability | Send errors, dropped data, log/trace volumes |
| Scaling | Task/instance counts and behavior with added components |
| Cost | Cloud and Datadog usage based on real data |

Do not copy a sidecar CPU/memory limit from an example and assume it is optimal for every workload. Too low risks missing data or runtime instability; too high wastes resources.

Similarly, avoid leaving debug logs enabled indefinitely across all tasks or instances just to inspect one startup bug. Set test duration, scope, and revert criteria back to normal operating config.

For tracing, standardize on one primary instrumentation method per process. If an app already has another SDK, assess migration or supported integration before adding a second SDK.

## 13. Diagnosing When Data Does Not Appear

| Symptom | First Check |
|---|---|
| Cloud metrics exist, no traces | Is instrumentation in the artifact and loaded? |
| Traces exist, no logs | Are the log path, driver, file, or forwarder working? |
| Only old tasks have data | Does the new task definition revision include observability components? |
| Function App runs, no spans | Does method match actual runtime/OS/plan and startup? |
| Cloud Run sidecar has own logs, missing app logs | Is the app writing to the exact file on the shared volume? |
| Data belongs to another revision | Which revision is receiving test traffic? |
| Service split across multiple names | Are `service`/`env`/`version` values consistent? |
| Data lost on very short workloads | Check lifecycle, startup, delivery, and termination errors |
| Resource usage jumped after Agent/sidecar | Separate app limits/usage from added components |
| Same request shows duplicate data | Check multiple SDKs, multiple log paths, or redelivery |

Troubleshooting order should be:

1. Identify the exact running workload and deployment.
2. Check support evidence for the configuration.
3. Check installed components and startup status.
4. Confirm source activity occurred.
5. Check data paths and target site.
6. Check query filters, time range, and tags.
7. Cross-check against a concrete verification sample.

Do not spin up an alternative collection method before diagnosing the first path. Doing so risks duplicate data without revealing the root cause.

## 14. End-to-End Scenario: One Application, Three Deployment Models

Suppose the payments team operates three components:

- An API running on ECS Fargate.
- An Azure Function processing notifications.
- A Cloud Run service generating on-demand reports.

The team wants to detect errors and investigate interactions across them.

### 14.1. Select Observability Scope

| Component | Initial Decision |
|---|---|
| Fargate API | In-task Agent, application SDK, and one chosen log path |
| Azure Function | Confirm runtime/OS/plan, then choose extension or compatibility layer |
| Cloud Run service | Choose in-container or sidecar; check traffic-receiving revision |
| All three | Cloud integrations, consistent `service`/`env`/`version`, and preserved source IDs |

Do not share one task definition, extension, or Dockerfile as if all three platforms used the same model.

### 14.2. Execute One Verification Flow

The team sends a test request and checks data at each component:

1. Request entering the API has a trace and log.
2. Work handed off asynchronously carries appropriate correlation identifiers.
3. The Azure Function shows evidence of processing the same operation.
4. The Cloud Run request identifies the exact revision.
5. Dependency spans are inspected within instrumented scope.

If the trace breaks at the async boundary, check propagation, triggers, and library support. Seeing all three services listed in Datadog does not prove they connect into one trace.

### 14.3. Find Root Cause After a Rollout

After a Cloud Run rollout, latency rises while the Fargate API shows no CPU increase.

The team inspects revisions and finds only the new revision has dependency failures. Logs from that revision pinpoint a misconfiguration; traces show time spent waiting on the dependency.

The conclusion rests on revision identifiers and application evidence, rather than one aggregated chart spanning all three platforms.

## 15. Lab Exercise and Completion Criteria

### Task

Choose one platform and complete this profile:

```text
Platform and workload type:
Resource identifier:
Runtime/OS/plan or execution configuration:
Datadog site:
Instrumentation method:
Agent/SDK/image/extension versions:
Metrics path:
Logs path:
Traces path:
Service/env/version:
Features in Preview or unconfirmed:
Verification scenario:
Results and limitations:
Owner:
```

Execute:

1. Define an operational question.
2. Check support against your actual configuration.
3. Choose one primary instrumentation method.
4. Prepare credentials, egress, and adequate resources.
5. Deploy within authorized lab scope.
6. Confirm the actual running workload received the new config.
7. Generate an operation with a marker ID.
8. Verify metrics, logs, and traces across their respective paths.
9. Test an appropriate rollout or scaling scenario.
10. Document overhead, missing signals, and next steps.

If you lack an environment, complete the design profile and mark outcomes “unverified.” Never mark “supported in system” just from spotting the platform name in docs.

### Completion Criteria

The lab meets requirements when:

- Workload type, runtime, and hosting configuration are clearly documented.
- Chosen installation method has supporting docs for that exact scope.
- Evidence confirms configuration reached the running task, Function App, or revision.
- Each signal is verified independently.
- Data ties back to the exact version and execution unit.
- Cloud metrics are not confused with application instrumentation.
- Rollout behavior, short lifetimes, and observability resource usage are accounted for.
- Limitations, Preview status, and unverified items are recorded honestly.

The result is an operable observability design for the chosen platform: enough data to investigate, clear provenance, and support verified against real configuration.