# Relationship Between Agent, SDK, Integrations, and the SaaS Platform

When deploying Datadog, asking "is Datadog installed?" is usually not specific enough. A system may have the Agent installed without collecting application traces; have an SDK added but misconfigured where it sends data; or have a cloud account connected without business service logs.

To configure and troubleshoot accurately, four components must be distinguished: **the SDK creates or records signals inside the application**, **the Agent collects and forwards signals in the runtime environment**, **an integration connects to a specific technology or service**, and **the SaaS platform ingests, processes, and provides analytics**. These are interrelated roles, not four names for the same piece of software.

This lesson explains how these four components work together to observe infrastructure and applications using metrics, logs, and APM traces, while identifying where to configure tags, troubleshoot collection failures, and control data volume.

## 1. Four questions to identify the right component

For any data path, ask:

1. **Who generates or records the data?**
2. **Who reads, receives, and forwards the data?**
3. **Who knows how to extract data from the source technology?**
4. **Who processes, stores, and lets users analyze it?**

The corresponding answers are typically the application and SDK, the Agent or collector, an integration, and Datadog SaaS. However, not every data pipeline requires all four components.

| Component | Primary role | Typical placement | Examples of responsibilities |
|---|---|---|---|
| SDK or instrumentation library | Records application behavior and generates data per library mechanisms | Inside the application process | Creates spans, records business measurements, propagates trace context |
| Datadog Agent | Collects data in the runtime environment and receives telemetry per configuration | Host, node, or suitable deployment model | Collects host metrics, tails configured logs, receives traces from applications |
| Integration | Connects or adds understanding of a specific technology | May attach to the Agent, cloud service, or platform | Reads PostgreSQL signals, connects cloud accounts, provides related observability content |
| Datadog SaaS | Ingests and provides processing, analytics, and alerting | Datadog service outside the application environment | Searches logs, views traces, builds dashboards, evaluates monitors |

This table describes responsibilities; it does not assert that each component is always a separate process. For example, an integration running under the Agent can be configured and executed right inside the Agent's environment.

## 2. SDK: bringing application meaning into data

### 2.1. The SDK works close to application code

An SDK is a developer toolkit. In application observability, this term can refer to a tracing library, a metrics recording library, or a library dedicated to a specific data source.

Do not assume there is a single SDK that automatically provides every type of telemetry once installed. Capabilities and configuration depend on the language, runtime, and type of data to collect.

A tracing library can:

- Record an incoming request entering a framework.
- Create spans for supported HTTP calls or database queries.
- Allow creating manual spans around a business operation.
- Inject or extract trace context at boundaries between components.

A metrics library can record failed payment counts or job processing duration. An application logger can emit logs as text or JSON; reading and shipping those logs outward is usually a separate piece of configuration.

### 2.2. The SDK does not decide business meaning for the application

Automatic instrumentation can detect HTTP or SQL calls, yet does not necessarily know whether a transaction is "course enrollment" or "subscription renewal."

For example, an application has this flow:

```text
Receive enrollment request
  -> Check student eligibility
  -> Check seat availability
  -> Record enrollment
  -> Emit event
```

Automatic tracing may show the underlying database and HTTP calls. For operators to see the "check student eligibility" boundary, developers may need to add a business span with a stable name if that information is useful for investigations.

Span names should describe the operation type. Do not use individual student IDs or enrollment IDs as operation names, as that both makes data hard to group and may send unnecessary data into the observability system.

### 2.3. The SDK is part of the running application

An SDK consumes in-process resources, interacts with the application lifecycle, and must be deployed alongside matching code versions or configurations.

Therefore:

- Installing the library package is not enough; ensure the library is initialized at the right time and in the right process.
- Library settings on a developer machine do not automatically appear in production.
- Configuration changes may require restarting the application depending on the mechanism used.
- Know the export behavior when the application stops or when the export queue fills up.

An SDK is not "zero-resource-cost" software. Its overhead must be evaluated appropriately for the application and real workload.

## 3. Agent: the collection hub in the runtime environment

### 3.1. The Agent sees the environment that the SDK does not fully cover

The Agent operates close to the resources being observed. It can collect system data, run integration checks, read designated log sources, and receive telemetry from applications when configured.

The Agent helps answer questions such as:

- Is the host or node under CPU or memory pressure?
- Which containers are running within the observed scope?
- Are logs at configured sources being read?
- Is the collector receiving application data and shipping it out successfully?

An SDK lives inside a specific service and cannot replace this perspective on its own. Conversely, the Agent cannot infer full business logic solely from host resource metrics.

### 3.2. The Agent does not automatically understand every application

A host with a healthy Agent does not mean application APM is already working.

To get traces along the application-to-Agent path, at least the appropriate conditions are required:

1. The application has active instrumentation.
2. The tracing library can export data to the configured receiver address.
3. The Agent has the corresponding receiver active and reachable from the application.
4. The Agent forwards data to the correct Datadog ingestion endpoint.
5. Data is queried using the right context and time range.

If the application runs inside a container, "localhost" from inside the container does not by default refer to the node or the Agent container. The connection address must match the actual networking topology.

### 3.3. The Agent also needs boundaries and access permissions

The Agent needs just enough permissions to read authorized sources. For instance, collecting logs from files requires the right paths and read permissions. Collecting data from a local service may require separate credentials or query permissions.

Required permission levels depend on the collection type. Do not grant full administrative privileges just to troubleshoot a log-reading error.

The Agent also needs resources to parse and send data. When log volume spikes, the collector can become a bottleneck even while the application still has headroom. Therefore, monitor the health and limits of the collection pipeline itself.

## 4. Integration: connecting by technology, not a single fixed route

### 4.1. Agent-attached integrations

For some technologies, an integration instructs the Agent how to pull data from a source: hitting a metrics endpoint, querying status, or reading information via mechanisms provided by that technology.

Conceptual example:

```text
PostgreSQL
  -> authorized signal-reading mechanism
  -> integration running with the Agent
  -> observability data sent to Datadog
```

An integration may require:

- Source service address or name.
- Appropriately scoped credentials.
- Options specifying which data to collect.
- Tags tying signals to environment and owner.

This is configuration for observing the source service. It differs from instrumenting application code that calls PostgreSQL.

### 4.2. Cloud service integrations

Not every integration runs through an Agent on a user-managed host. A cloud integration may use read permissions granted to Datadog to fetch data from the provider's API, or use a forwarding path dictated by the deployment architecture.

Conceptual example:

```text
Managed service
  -> provider monitoring mechanism
  -> cloud integration
  -> Datadog SaaS
```

On this route, users do not necessarily install an Agent on the managed service's hosts. However, connectivity, access permissions, and resource scope still must be configured accurately.

### 4.3. Integrations can also provide observability content

An integration may ship with data mappings, dashboards, or other components to help utilize signals. Exact scope varies across integrations.

Do not infer that:

- Enabling an integration automatically collects all metrics, logs, and traces for that technology.
- Having a dashboard means data already exists.
- Seeing resource names means internal performance is adequately observed.
- Cloud integrations can replace application instrumentation.

Dashboards can only display data that actually travels through the established collection path.

## 5. SaaS platform: where data enters operational context

SaaS is the part of the Datadog service an organization uses to work with telemetry once ingested.

Functions at this layer include searching and analyzing data, linking signals with matching context, building dashboards, and evaluating alert conditions. Specific capabilities also depend on products licensed and organizational settings.

SaaS does not automatically see into private networks without an established ingestion path and appropriate access permissions. Nor can it recover a field of information the application never emitted.

For example:

- Detailed error messages cannot be found if the application did not log them and no other source holds equivalent info.
- A span that was never created or was dropped before sending cannot be analyzed.
- Grouping by deployment version is impossible if the relevant data lacks the required version context.

Therefore, dashboard quality begins at the emission source and collection pipeline, not just with how charts are arranged.

## 6. Four common data paths

```mermaid
flowchart LR
    APP[Application and tracing SDK] -->|traces| AGENT[Datadog Agent]
    HOST[Host or node] -->|system metrics| AGENT
    APPLOG[Application logs] -->|configured log sources| AGENT
    DB[Database] -->|signals via integration| AGENT
    AGENT -->|telemetry| SAAS[Datadog SaaS]
    CLOUD[Managed cloud service] -->|cloud integration| SAAS
    SAAS --> USE[Investigation, dashboards, and alerts]
```

This is an illustrative set of routes, not a mandatory diagram for every environment. Some sources use other collectors or submission mechanisms suited to their runtime platform.

### Route A: infrastructure metrics

```text
Host or node resources -> Agent -> Datadog SaaS
```

You do not need to add an SDK to every application just to collect basic host signals. However, business metrics like rejected enrollments require a source that understands business logic; the Agent cannot infer them from CPU.

### Route B: application APM traces

```text
Request -> instrumented application -> Agent -> Datadog SaaS
```

The SDK records operations and span relationships. The Agent receives and forwards them per configuration. SaaS provides the plane to analyze traces and correlate them with other signals.

This route requires verifying both in-application and out-of-application configuration. One side working does not prove the other side is ready.

### Route C: application logs

```text
Application writes logs -> log source -> Agent or forwarding path -> Datadog SaaS
```

Having a tracing SDK in the application does not automatically mean all logs are collected. Conversely, having logs in SaaS does not prove APM is working.

To link logs with traces, appropriate correlation information must be included in logs and preserved through the processing pipeline. That is an additional configuration, not merely placing two charts side by side.

### Route D: managed service metrics

```text
Managed service -> provider integration -> Datadog SaaS
```

Data from this route answers questions about dependent service state. Traces inside the application show how calls to that service behaved from the application's perspective. The two views complement each other.

## 7. Distinguishing components through a concrete scenario

An `enrollment-api` service receives course enrollment requests and queries a database. Users report increased response times.

### With only the Agent and host metrics

The operations team sees host CPU and memory. If both look normal, they cannot conclude the application has no issues.

The application could be waiting to acquire a database connection, calling a slow external service, or holding an in-process lock. These phenomena do not necessarily raise CPU noticeably.

### Adding the database integration

The operations team sees certain database states per the integration configuration. This helps assess whether the data service is under pressure.

However, database metrics alone do not identify which HTTP requests are affected, or whether waiting occurred before or after the query actually started.

### Adding the tracing SDK in the application

Traces show the path of a collected request and which step took time. If a business span or query span clearly highlights the slow part, the team can narrow down the investigation better.

Traces remain subject to instrumentation and collection limits. A gap in a trace could be an uninstrumented operation, not proof that no work occurred.

### Adding logs and correlation context

Logs record messages stating the application ran out of available connections in the pool. If logs carry proper context, investigators can pivot from a slow request to the relevant message.

SaaS is where the team aggregates this evidence. Yet each piece of evidence is still created and delivered by different components.

## 8. Where to configure identity and tags

A common problem is that each component knows only part of the context:

- The SDK knows the service name and application version.
- The Agent knows host, container, or node metadata within collection scope.
- Integrations know source resource identities.
- SaaS uses received context to support searching and correlation.

You must design how these pieces of information converge without conflicting.

| Context | Typically suitable configuration source | Purpose |
|---|---|---|
| Service name | Application and instrumentation config | Identify application boundaries |
| Environment | Consistent deployment config | Distinguish production, staging, and other environments |
| Version | Application release workflow | Compare before and after deployment |
| Host or node | Agent and infrastructure metadata | Investigate specific resources |
| Managed service resource | Integration and provider metadata | Tie signals to the right resource |
| Owner | Organizational convention and corresponding config | Assign operations and data governance |

In Datadog, `env`, `service`, and `version` are critical tags for unifying service identity. Declaring them in one source does not mean all other sources automatically receive the same values.

For example, the SDK tags the service as `enrollment-api` while the log configuration tags it as `course-registration`. Both may still ship data successfully, yet users struggle to find complete data when filtering by one service name.

Standardize conventions first, then verify against actual data across each signal.

## 9. Responsibility boundaries and collaboration

Within an organization, the four components may belong to different teams:

| Team | Typical responsibilities |
|---|---|
| Development team | Instrumentation, structured logs, business context, trace context propagation |
| Platform team | Agent deployment, network configuration, collector resources |
| Service or cloud admin team | Integration permissions, account and resource scope |
| Operations or service owner team | Dashboards, monitors, runbooks, response criteria |
| Observability data governance team | Tag conventions, collection limits, access permissions, retention policies |

This is an illustrative split; each row does not have to be a separate team. In a small team, one person may wear multiple hats.

What must be avoided is a responsibility gap. If "traces are missing," it must be clear who checks the SDK, who checks connectivity to the Agent, and who verifies data in SaaS. Successfully installing each component individually does not prove the end-to-end pipeline works.

A useful operational contract for a telemetry pipeline should specify the emission source, destination, mandatory context, owner, and how signal loss is detected.

## 10. Troubleshooting by boundary

### 10.1. Host metrics exist but traces are missing

What is known: at least part of the Agent-to-SaaS path is delivering host data into the system.

What is unknown: whether the application generates traces, whether they reach the Agent, and whether the data carries the right context.

Check sequence:

1. Verify the right application process has instrumentation loaded.
2. Check initialization settings and library status.
3. Check the destination address where the library sends traces.
4. Check network reachability from the application environment.
5. Check the Agent's trace receiver component and related error messages.
6. Check time filters, service name, and environment in the analysis UI.

You do not need to start by reinstalling the entire Agent before identifying which boundary failed.

### 10.2. Traces exist but related logs cannot be found

The log collection path may not be set up, log sources may not be readable, or logs may lack correlation details.

Separate two questions:

- Have the logs arrived in Datadog at all?
- If so, do they carry the right context to link with traces?

If no logs from the application appear, check the collection path first. If logs exist without linking, inspect log structure and correlation fields.

Not every log needs to or can be attached to a trace. Logs from background tasks outside a specific request context can stand alone.

### 10.3. Integration is enabled yet dashboards are empty

"Enabled" is a configuration state, not proof that data has been fetched.

Check in logical order:

- Do source resources actually lie within the selected scope?
- Does the integration mechanism have the required read permissions?
- Is the source emitting the expected data types?
- Are there authentication or access error messages?
- Do dashboard tags and filters match the data?
- Does the selected time range align with the emission source?

Do not blindly broaden permissions to the entire cloud account to troubleshoot without understanding which permission is missing.

### 10.4. Only one environment lacks data

Compare the actual configuration of that environment against a working environment, focusing on boundaries:

- Library packages and how the application is launched.
- Service name, environment, and version.
- Collector address.
- Network policies.
- Credentials and ingestion endpoint.
- Log sources and access permissions.

Differences across environments are an investigative lead, not a reason to copy all secrets or grant broader permissions.

## 11. Cost and data must be controlled across layers

Each component offers a different opportunity to tune data:

| Layer | Typical decisions | Impacts to weigh |
|---|---|---|
| Application and SDK | What to log, log levels, which spans to create, sampling per supported mechanisms | Application resources and investigative granularity |
| Agent or collector | Which sources to read, which data to filter per configuration | Collection resources, outbound bandwidth, and remaining data |
| Integration | Accounts, resources, types of data collected | Observability scope, access permissions, and volume |
| SaaS | Processing, indexing/search, retention per product and config | Investigative capability, access control, and usage cost |

Filtering data in SaaS does not undo work already performed in the application or bandwidth already spent sending that data. Conversely, dropping data at the source can eliminate future investigative opportunities.

Therefore, choose control points based on objectives:

- Avoid emitting unnecessary secrets in telemetry from the very start.
- Debug logs can be enabled strictly on a scoped basis for an investigation.
- Metrics should use labels suited for grouping rather than per-request identifiers.
- Traces need coverage suited to observability needs and sampling mechanisms.
- Integrations should collect the right operational resources, paired with a process to update them when architecture changes.

Do not treat trace sampling, log filtering, and metric tag limits as a single mechanism. They impact different data types and investigative capabilities.

## 12. Security at every connection

Every arrow on the collection diagram is a boundary requiring control.

### Application to Agent

If the Agent receives data over the network, restrict reachability per the deployment model. Do not expose a receiver broadly on the network unnecessarily just because the application hit a connection error.

If the application and Agent use a local communication mechanism, check corresponding access permissions. "On the same host" does not mean every process should be permitted to use every interface.

### Agent or integration to Datadog

Credentials must be managed via the environment's secret management mechanism, avoiding placing them in source code or diagnostic logs. Endpoints must match the configuration used by the organization.

Rotating credentials requires an update and pipeline-verification procedure to prevent observability gaps.

### Integration to data sources

Grant permissions strictly matching the data that must be read. Accounts used for observability should not hold business-modification permissions just to fetch metrics.

### Users to SaaS

Permission to view logs can mean permission to view sensitive data appearing inside logs. Assign permissions by responsibility while controlling data at the source. UI-level access controls alone cannot compensate for overly permissive logging practices.

## 13. Exercise: design a complete collection pipeline

### Context

A system has:

- `enrollment-api` running in containers.
- A PostgreSQL database managed by the platform team.
- Application logs written to the container environment's log source.
- Requirements to monitor API latency, investigate errors, and track infrastructure health.

### Task 1: Assign roles to each component

Write a four-row table for SDK, Agent, integration, and SaaS. For each row, state what data the component generates, receives, or processes.

A reasonable plan might look like:

| Role | Illustrative plan |
|---|---|
| SDK | Instrument the API to record requests and supported calls; add business spans when needed |
| Agent | Collect container environment metrics, receive traces, read logs per configuration |
| Integration | Collect PostgreSQL signals using appropriate mechanisms and permissions |
| SaaS | Correlate metrics, logs, and traces; build dashboards and monitors |

The plan must fit the real environment. Do not treat the illustrative table as a configuration to copy verbatim.

### Task 2: Draw separate data paths

Draw at least three routes: application traces, application logs, and database signals. Label sources, intermediaries, and destinations.

Explain which route does not need an SDK in the application and which route requires application instrumentation.

### Task 3: Choose shared context

Standardize service name, environment, version, and owner. Indicate where each value is configured and how to verify it on received data.

Explain why an individual student's enrollment ID is unsuitable as a tag on an aggregated request-count metric.

### Task 4: Describe verification

Generate a controlled test request and verify:

1. The application actually processes the request.
2. Expected signals are generated at the source.
3. The collector receives the data if the route uses a collector.
4. Data appears at the destination with the right service name and environment.
5. Signals are linked when full correlation context is present.

Seeing a single CPU data point does not substitute for verifying traces or logs.

### Task 5: Handle a hypothetical incident

Suppose node metrics exist but API traces are missing. List the boundaries to inspect and the evidence to gather at each boundary.

A good answer leverages what is already known without over-inferring: a working metrics pipeline only proves that pipeline works, not that the SDK successfully generates and sends traces.

## 14. Knowledge self-check

1. Why does installing the Agent not mean the application already has APM?
2. Must a cloud integration run through an Agent on your own hosts?
3. How do a tracing SDK and an application logger differ in responsibility?
4. If logs have reached SaaS but cannot link to traces, what must be checked?
5. Why can an out-of-the-box dashboard still show no data?
6. From which layers do application version info and node identity typically originate?
7. If logs are dropped in SaaS, are the resources already spent generating and shipping them automatically reclaimed?
8. For a "no data visible" issue, how do you identify the first boundary to investigate?

When reading a Datadog diagram, always identify the emission source, collector, integration mechanism, and analysis plane. Clarifying these four roles helps deploy the right components, troubleshoot with evidence, and control data from where it is created.
