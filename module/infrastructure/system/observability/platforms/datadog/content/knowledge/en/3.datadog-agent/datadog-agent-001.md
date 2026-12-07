# Architecture of Core Agent, Trace Agent, Process Agent, and system-probe

“Datadog Agent is installed” does not mean every type of data is already being collected. A machine may have CPU metrics without traces; a service may already have APM without detailed process data; an OS-level observability feature may require its own component and permissions.

The Datadog Agent should be understood as a set of collaborating components. In this lesson, we focus on the **core Agent**, **Trace Agent**, **Process Agent**, and **system-probe**: what data each component receives, where it processes it, and which stage to check when data does not appear.

The goal is to build a foundation for correlating metrics, logs, and APM traces, investigating errors or latency, managing tags, and controlling collection costs. Packaging, default enablement, and implementation details may vary by version, operating system, and environment. The diagrams in this lesson represent core responsibilities and do not replace the configuration of a specific version.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the roles of the four components and distinguish them from in-application instrumentation.
- Sketch the basic path of metrics, logs, traces, and process data.
- Explain the special role of `system-probe` and its permission requirements.
- Distinguish local collection errors from forwarding errors to Datadog.
- Choose which component to inspect first based on the missing data type.
- Evaluate the impact of enabling additional collection capabilities.

You should have a basic understanding of processes, network ports, and containers. This lesson does not require installing the Agent or enabling features that need elevated privileges.

## 2. Viewing the Agent as a Set of Components

A Datadog Agent deployment may consist of multiple processes or logical components. Not every component runs in every deployment.

```mermaid
flowchart LR
    H[Infrastructure and integrations] --> C[Core Agent]
    L[Configured log collection] --> C
    M[Application metrics via supported inputs] --> C
    A[Instrumented application] --> T[Trace Agent]
    O[Process / container information] --> P[Process Agent]
    K[OS-level telemetry] --> S[system-probe]
    S -->|Local data for supported features| P
    C --> D[Target Datadog site and organization]
    T --> D
    P --> D
```

The diagram illustrates a common model. Some collection paths and components consuming `system-probe` data depend on the feature, platform, and version. Do not read the diagram as a list of all processes or all internal connection paths.

The key point is **not to assume that all traces and process data always pass through the core Agent's metrics pipeline**. Components have separate processing and forwarding responsibilities. One working stream does not prove all remaining streams are working.

### Responsibility Table

| Component | Primary Responsibility in This Lesson | Typical Data Sources | When to Check? |
| --- | --- | --- | --- |
| Core Agent | Collect infrastructure and integration metrics, receive metrics via supported inputs, run the logs pipeline when configured | Operating system, integration checks, DogStatsD, log sources | Missing host metrics, integration metrics, or logs |
| Trace Agent | Receive and process tracing data from supported sources, forward according to APM configuration | Instrumentation libraries or supported tracing sources | Requests occur but expected traces or APM data do not appear |
| Process Agent | Collect process information and related data according to enabled features | Operating system, processes, containers, and supplementary sources | Missing process information or related data |
| system-probe | Collect OS-level telemetry for supported features | OS mechanisms, including eBPF on supported Linux flows | Probe-dependent features lack data or probe fails to start |

## 3. Core Agent: Metrics, Integrations, and the Foundational Collection Pipeline

The Core Agent is the central component in many infrastructure observability deployments. It runs collection tasks, receives data from several inputs, and organizes forwarding data to Datadog.

### Periodic Collection

An integration check can read information from the operating system, call a service endpoint, or query a configured source. The result is typically metrics and integration-related information.

```text
Collection schedule
→ execute check
→ read or receive data
→ attach appropriate context
→ process / aggregate in pipeline
→ forward to Datadog
```

Each stage can fail independently. A running Agent does not guarantee a check has connected to the database. A check connecting successfully also does not prove metrics were successfully sent out.

### Receiving Application Metrics via DogStatsD

DogStatsD is a common input for applications to send metrics to the Agent. For example, an application can emit the count of completed jobs or the duration of an operation through a compatible client.

UDP port 8125 is a common value in DogStatsD configuration; the actual input may be configured differently or use another supported mechanism. Do not use an illustrative port number as proof that a specific deployment is listening there.

An application sending a packet does not guarantee the metric made it all the way through the pipeline. You need to verify the metric name, format, connection path, tags, and forwarding.

### Log Collection Must Be Configured

Having a logs pipeline does not mean the Agent automatically reads every log file on the machine. You must specify the sources, read permissions, how data is identified, and the corresponding processing rules.

Some examples of failures:

- The file path does not match the file the application actually writes to.
- The account running the Agent lacks read permissions.
- Container logs are not emitted through the source that the collection mechanism is monitoring.
- Filters drop the records needed for investigation.

Therefore, having CPU metrics does not prove logs are enabled and properly configured.

## 4. Trace Agent: Receiving and Processing Tracing Data

The Trace Agent serves the APM tracing flow. In a common model, an instrumentation library in the application creates spans, batches the data, and sends it to the Trace Agent. The Trace Agent processes the data according to configuration and forwards it to Datadog.

```text
Actual request
→ instrumentation creates spans
→ library sends data
→ Trace Agent receives and processes
→ Datadog endpoint
→ query within available retained data
```

### Trace Agent Does Not Replace Instrumentation

If the application does not create spans for an operation, the Trace Agent cannot automatically know the full internal structure of that code just because it runs on the same machine.

A trace can consist of operations automatically captured by a supported library and manually added spans. The level of detail depends on instrumentation, context propagation, and collection policies.

Some automatic observability capabilities have their own models. Do not infer that all such features provide data equivalent to a fully instrumented application.

### Connection Path from Application to Trace Agent

TCP port 8126 is a common value for the tracing input. Deployments can also use a Unix domain socket or another supported configuration.

When traces are missing, check:

- Is the application generating and sending tracing data?
- Is the Agent address used by the application correct?
- Is the tracing input enabled and reachable from the application?
- Are there network, socket, or access permission restrictions?
- Can the Trace Agent forward data to Datadog?
- Is the data affected by sampling or retention conditions?

Do not try to fix the issue by arbitrarily exposing the tracing input to all networks. Choose the listening scope and connection method based on actual topology and environment security requirements.

### Receiving Data Does Not Mean Seeing Every Request

The Trace Agent receiving payloads does not prove every request will be searchable. Instrumentation, sampling, processing, and retention periods affect the observable dataset.

When a trace does not appear, distinguish between missing data at the source, sending path failures, and retention limits. Do not default to blaming every case on a network error.

## 5. Process Agent: Process View and Execution Context

The Process Agent collects process data and related data according to configuration and enabled features. This view helps answer questions such as which processes are running, what their resource usage looks like, or which container a process is associated with.

It complements the service view. A service can consist of multiple processes and instances; a process can handle many concurrent requests.

### Processes Differ from Requests

```text
Process:
An execution unit with its own lifecycle and resources.

Request:
A unit of work processing that may span multiple processes and services.
```

Consequently, process data alone does not fully describe the path of a request. To understand which operation inside a request is slow, you usually need traces and appropriate application data.

Conversely, a slow trace does not automatically show what resource pressure a process is under. Process data can add context to test hypotheses.

### Data Has Specific Collection Conditions

The mere existence of the Process Agent does not mean all process observability capabilities are enabled. You must verify the corresponding features, configuration, and OS data access permissions.

When deployed in containers, process visibility can be affected by namespaces, host information provided, and packaging. Verify the visibility scope rather than assuming a container has the full host view.

Process or command-line information can also contain sensitive data if an application passes secrets via arguments. Evaluate emitted data, apply supported scrubbing/redaction, and restrict viewing permissions appropriately.

## 6. system-probe: OS-Level Telemetry for Supported Features

`system-probe` is an OS-level collection component serving features that need deeper data than standard measurements. On supported Linux flows, it can use eBPF to observe activity based on OS capabilities and enabled features.

Do not equate `system-probe` with the entire Agent or treat it as required for every data type. Many infrastructure metrics, logs, and traces use collection paths that do not depend on enabling `system-probe`.

### Why Separate This Component?

OS-level collection may require different privileges or access capabilities than reading a log file or receiving tracing payloads. Separating responsibilities helps manage specialized collection separately from data consumption.

In some network observability flows, data collected by `system-probe` is provided locally to a consuming component, such as the Process Agent according to the feature's design. The exact communication mechanism and consuming component depend on the version and deployment.

Do not treat `system-probe` as a public endpoint for applications to send all telemetry to, nor assume it sends all system data directly to Datadog.

### Conditions to Check Before Enabling

- Are the OS and version supported by the feature?
- Do the kernel or OS mechanisms meet the requirements?
- Does the container environment provide the necessary resources and capabilities?
- Are the granted permissions scoped appropriately for the feature?
- Is the component consuming probe data enabled and properly connected?

Do not enable broad privileged mode just because the probe is not working. Identify the requirements of the exact feature and platform, then grant the necessary scope according to the deployment model.

### The Probe Does Not Automatically Explain Application Causes

OS-level data can reveal signs of connections, activity, or related limits. To know why a business operation is slow, you still need to correlate with services, requests, logs, and related changes.

A low-level observation is supporting evidence. It does not replace business context or prove causality on its own.

## 7. Three Connection Boundaries to Distinguish

### Boundary A: Source to Collection Component

Examples: an application sending tracing to the Trace Agent, an integration check reading database data, the logs pipeline reading a file.

Failures usually involve address, read permissions, source configuration, format, or reachability in the deployment environment.

### Boundary B: Local Inter-Component Communication

Example: a consuming component needing to read data from `system-probe` via a supported local mechanism.

Failures can involve sockets, permissions, component state, or mismatched configuration. Internet connectivity does not prove this local communication is working.

### Boundary C: Component Forwarding to Datadog

Failures can involve site, API key, DNS, proxy, TLS, firewall, or endpoint overrides. Each pipeline must be checked against its effective configuration.

```text
Did the source generate data?
        ↓
Did the collection component receive it?
        ↓
Did local processing succeed?
        ↓
Was it forwarded to the right site and organization?
        ↓
Can data be queried with the right permissions, time range, and filters?
```

This is the inspection chain. Do not skip intermediate steps just because the Agent process is running.

## 8. Host, Container, and the Meaning of localhost

On a standard host, the application and Agent can communicate over loopback if configured appropriately. In a container, `localhost` points to the network namespace that the process is using.

If the application and Agent are in two containers with different network namespaces, the application's `localhost` does not automatically point to the Agent. If containers share a network namespace, such as containers in the same Kubernetes pod, the interpretation may differ.

Identify the actual deployment model:

| Model | What Needs to Be Clarified |
| --- | --- |
| Application and Agent on the same host | Listening address, port or socket, access permissions |
| Application and Agent in different containers | Shared or separate network, connection name or address, input configuration |
| Node-based Agent deployment | By what mechanism does the application find the right Agent? |
| Using a Unix domain socket | Is the socket exposed to the right container with appropriate permissions? |

Do not solve every container issue by arbitrarily changing the address to `0.0.0.0` or exposing ports publicly. Listening address, connection address, and network policy are distinct decisions.

## 9. Checking Status by Component

Some common commands on Linux deployments can help view status and integration configuration:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

These are examples for suitable environments, not commands required to run in this lesson. Command invocation, required permissions, and where to view results vary by OS, container, or deployment tool. Output content may also vary by version.

When reading results, focus on meaning rather than looking for a fixed line:

| Component | What to Confirm | If Not Met, Check Next |
| --- | --- | --- |
| Core Agent | Required checks run and produce data; forwarding pipeline is active | Source, permissions, integration config, and outbound connectivity |
| Logs pipeline | Sources are recognized, readable, and processed as configured | Path, permissions, format, filters, and sending flow |
| Trace Agent | Enabled as needed, receiving data, and forwarding | Instrumentation, Agent address, input, sampling, and destination |
| Process Agent | Required features enabled and data within expected scope | OS permissions, namespaces, configuration, and destination |
| system-probe | Supported features initialize and data reaches the consuming component | Platform, permissions, required resources, and local communication |

Status output or diagnostic logs may contain infrastructure details, service names, and sensitive configuration. Review and redact unnecessary data before sharing; do not include API keys in bug reports.

## 10. Scenario: Host Metrics Present, Traces Missing

A service `checkout-api` runs in an environment with the Agent. CPU and memory appear in Datadog, but traces cannot be found.

Do not conclude “the Agent is completely fine, so it must be a Datadog issue.” Available data only confirms part of the metrics path.

A logical inspection sequence:

1. Confirm the organization, site, environment, service, and time range being searched.
2. Confirm the application has instrumentation and that real requests actually flow through the operations to measure.
3. Confirm the application sends to the correct tracing address or socket.
4. Verify the Trace Agent is enabled per configuration and is receiving data.
5. Check processing, sampling, and forwarding of the tracing stream.
6. Cross-check tags and conditions under which data becomes queryable.

Suppose the application is in its own container sending to its own `localhost`, while the Trace Agent is in a different network namespace. In that case, changing the API key or enabling `system-probe` will not fix the application-to-Trace-Agent leg.

After fixing the connection appropriately, confirm that data for an actual sample request or operation appears. Do not stop just because a port is open.

## 11. Scenario: Need Network Data, Probe Not Working

A network observability feature was selected for a supported environment. However, the OS-level collection component fails to initialize.

Check what the feature requires in terms of platform, permissions, and environment resources. In containers, lacking a host-provided resource can differ from lacking permissions or having an incompatible kernel.

Do not use existing CPU data as proof that `system-probe` works. Do not use data from a probe on a different version or another host to validate the failing host.

If the probe is running yet the screen remains blank, continue checking the consuming component, forwarding path, product permissions, and filters. Starting a process successfully is only one step in the entire data path.

## 12. Resources, Queues, and Cost

Agent components consume CPU, memory, I/O, and network to collect and forward data. Usage depends on traffic, check count, log source count, tracing verbosity, process count, and enabled features.

There is no single fixed overhead number suitable for every system. Measure under representative conditions, monitor the Agent's resources, and simultaneously check whether the application is impacted.

When outbound connectivity drops, some pipelines have their own buffering, retry, or limit mechanisms. Do not treat the Agent as long-term storage capable of holding all telemetry across any outage. Retention capacity depends on the pipeline, configuration, and resources; data may be dropped when limits are exceeded.

Enabling an additional component does not just mean adding a process. It can increase transmitted data volume and related product costs. Before enabling, identify the operational question to answer, the required data, and how to verify the value obtained.

High-cardinality tags, excessive logs, or overly verbose tracing can significantly increase volume. Filtering data must go hand in hand with understanding what evidence will be lost when filtering or sampling.

## 13. Exercise: Map the Data Path of a Service

Pick a backend service and fill in the template:

```text
Service and environment:
Execution model: host / container / other

Infrastructure metrics:
Source → collection component → destination

Application metrics (if any):
Source → input → processing component → destination

Logs:
Source → read permissions / ingestion mechanism → pipeline → destination

Traces:
Instrumentation → receiver address → Trace Agent or relevant stream → destination

Process and probe data (if needed):
Feature → source → platform / permission conditions → consuming component

Site and organization:
Tags to standardize:
Checkpoints when data is missing:
```

Then choose a hypothetical failure: traces do not reach the receiver, a log file cannot be read, or the probe fails to initialize. State which component to check first, what evidence you want to see, and what could disprove your hypothesis.

The exercise is complete when you distinguish data-generating sources from forwarding components, do not treat `localhost` as valid for every container, and do not enable `system-probe` just to fix an unisolated tracing error.

## 14. Self-Check

1. Why does having CPU metrics not prove the logs and tracing pipelines are working?
2. How do the Core Agent and Trace Agent differ in their input data?
3. Why does the Trace Agent not replace in-application instrumentation?
4. What does the process view add to the request view?
5. When should you inspect `system-probe`, and what platform conditions need clarification?
6. What are the three connection boundaries covered in this lesson?
7. What does `localhost` mean when the application and Agent are in different containers?
8. Why is a running process insufficient to confirm observability data is ready?
9. Why should you measure overhead and check buffer limits instead of relying on a single generic number?

When answering, describe each data stage and its corresponding evidence. This perspective helps fix the right component, avoid unnecessary changes, and control the impact of telemetry collection.