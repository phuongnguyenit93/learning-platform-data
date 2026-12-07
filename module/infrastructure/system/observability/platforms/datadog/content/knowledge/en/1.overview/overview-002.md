# Datadog's Position in Application and Infrastructure Architecture

Datadog sits in the observability and operations layer of a system: it receives data from infrastructure, applications, and dependencies, then helps operators understand what the system is doing, where issues occur, and how users are affected. To use Datadog effectively, it is necessary to separate the architecture that executes business logic from the architecture that collects signals about that business logic.

This lesson focuses on Datadog's position in a real-world system, how metrics, logs, and traces travel from emission sources to analysis, and architectural decisions regarding reliability, tags, and collection cost.

## 1. Two flows to separate in a system diagram

Consider an ordering application:

- A user opens the interface, logs in, and submits an order request.
- The API validates the data, calls the inventory service, and writes the order to the database.
- A worker processes payment or sends notifications via a queue.

That is the **business flow**. The system must continue providing these functions even if the observability dashboard is temporarily inaccessible.

Running alongside the business flow is the **telemetry flow**, which is data describing system activity:

- Metrics indicate request counts, CPU usage, queue depth, or response time distributions.
- Logs record specific events such as a failed request or a failed database connection.
- Traces capture the execution steps of a request or job, along with relationships between those steps.

Datadog receives these signals to build an operational view. In a typical architecture, the application API does not need to call Datadog to decide whether an order should be created. Adding instrumentation does not turn Datadog into an order-processing service.

> Design principle: telemetry must support operations, but a failure in the telemetry export path should not become a condition that causes business operations to fail.

That does not mean instrumentation has zero impact. Tracing libraries, export queues, agents, and log processing all consume resources. Appropriate limits must be set, and the collection mechanism itself should be observed.

## 2. Overall placement diagram

```mermaid
flowchart LR
    U[User] --> FE[Frontend]
    FE --> API[Application API]
    API --> DB[(Database)]
    API --> Q[Queue]
    Q --> W[Worker]

    API -. logs, metrics, traces .-> COL[Agent or collector]
    W -. logs, metrics, traces .-> COL
    HOST[Host or node] -. metrics, logs .-> COL
    DB -. configured monitoring signals .-> COL
    COL -. export telemetry .-> DD[Datadog]
    CLOUD[Cloud platform] -. service integration .-> DD
    DD --> VIEW[Dashboards and investigation]
    DD --> ALERT[Alerting and incident response]
```

Solid arrows between business components represent the application's processing path. Dashed arrows represent the observability data export path. This is a conceptual diagram; concrete implementations may use the Datadog Agent, compatible collectors, service integrations, or direct ingestion paths.

Not every data source has to pass through a single Agent. For example, signals from a managed cloud service may be fetched via a cloud platform integration; application logs may go through a separate collection pipeline; browser data has its own collection mechanism. What must remain consistent is service identity and correlation context across signals.

## 3. Which architectural layer does Datadog belong to?

A system can be divided into four layers to clarify responsibilities:

| Layer | Example components | Role in observability |
|---|---|---|
| Business | API, frontend, worker, payment service | Executes functions and emits behavioral signals |
| Runtime platform | VMs, containers, Kubernetes, network, database | Provides resources and infrastructure state signals |
| Collection and forwarding | Instrumentation, Agent, collectors, cloud integrations | Receives signals, adds context, processes, and forwards as configured |
| Analysis and operations | Datadog, dashboards, monitors, investigation tools | Aggregates signals to detect, explain, and support incident response |

A single component may participate in multiple layers. An Agent running on a host is part of the observability mechanism, yet still consumes CPU, memory, and bandwidth on that platform. A tracing library resides inside the application process, so its configuration must be reviewed alongside application deployment.

This layering helps avoid two misconceptions:

1. Installing the Agent does not mean internal application code behavior is fully observed.
2. Having application traces does not mean every resource limit of the host, node, database, or network is visible.

Effective investigation usually requires combining signals from both the application and infrastructure.

## 4. Components that feed data into Datadog

### 4.1. Instrumentation inside or near the application

Instrumentation is adding mechanisms to record activity. It can come from tracing libraries, automatic framework integrations, business measurement code, or the application logger.

For example, when an API receives an order creation request, instrumentation can record:

- Processing start and end times.
- Calls to the database and inventory service.
- Success or error status of each step.
- Context that links steps within the same trace.

Automatic instrumentation can reveal many common operations, but important business boundaries sometimes still need to be described explicitly in code. For instance, a credit-limit check is not necessarily fully understood solely from the underlying HTTP and SQL calls.

Avoid putting secrets or unnecessary personal data into span names, logs, or exported attributes. Observability should be designed from the emission source, not only handled on the search screen.

### 4.2. Agent or collector

An Agent or collector usually sits close to data sources. Depending on the deployment, it can collect host metrics, receive telemetry from applications, read configured logs, and forward data outside the runtime environment.

The main roles of this layer are:

- Centralizing certain collection configurations at an appropriate location.
- Enriching data with host, container, or deployment environment metadata.
- Forwarding data to the observability destination along configured routes.
- Applying supported and configured processing, such as filtering or dropping unnecessary data.

A collector should not be treated as an infinite storage buffer. Buffering capacity, queue limits, retry duration, and behavior during connection loss depend on the component and deployment configuration. If log retention is required for specific compliance or operational needs, corresponding storage paths and recovery mechanisms must be designed.

### 4.3. Integration with cloud and managed services

For managed databases, load balancers, or queue services, an organization may not have access to the underlying hosts. In such cases, signals typically come from the provider's monitoring interface or an appropriate integration.

An integration should be treated as a connection with clear permission scope and data scope:

- Which accounts, projects, or resources is it allowed to read?
- Which types of signals does it collect?
- How does it attach resource context to the data?
- When data is missing, is the service down or is the collection connection failing?

Infrastructure integrations reveal the state of dependent services, but they do not replace instrumentation inside the application calling those services. For example, database metrics and query spans from the application answer different questions.

### 4.4. Additional sources

An observability architecture can also include browser experience data, synthetic checks, deployment events, and business metrics. These sources enable asking questions from the user's perspective or from a change marker, rather than starting solely with CPU and memory.

For instance, correlating a release with the time latency rose helps narrow the investigation. However, two events appearing close together are not enough to establish causality; processing paths and supporting signals must still be checked.

## 5. Deployment placement in common system architectures

### 5.1. Applications on virtual machines

A simple model is running the application and Agent together on a virtual machine. The application writes logs and emits metrics or traces using configured mechanisms; the Agent collects host data and forwards telemetry to Datadog.

Design considerations:

- The Agent can read the intended log sources without being granted overly broad permissions.
- The application process knows where to send telemetry when a local collector is required.
- Outbound connectivity exists to the appropriate ingestion endpoint.
- Resources allocated to the Agent are sufficient to run without causing significant contention with the application.

By combining host and application data, the operations team can verify whether increased latency is accompanied by CPU saturation, memory pressure, or downstream dependency issues.

### 5.2. Applications on Kubernetes

In Kubernetes, a common deployment uses an Agent on nodes along with components collecting cluster-level context depending on configuration. Applications still require appropriate instrumentation for traces and in-process signals.

Pod names frequently change across deployments. Therefore, observing solely by a specific pod easily loses continuity. Both perspectives must be preserved:

- **Service perspective:** how does the same service behave across multiple pods and versions?
- **Resource perspective:** which pod or node is anomalous at the time of investigation?

Tags and metadata connect these two perspectives. A troubled node can affect multiple services; a failing service can run across multiple healthy nodes. Datadog supports aggregating and correlating signals, but the collection architecture must supply sufficient context to do so.

### 5.3. Serverless and short-lived environments

Not every environment has long-lived servers where an Agent can be placed in the traditional model. For short-lived workloads, instrumentation and telemetry export mechanisms must align with startup, execution, and termination lifecycles.

Key architectural questions are: when is data exported, does anything remain buffered when the process exits, and how much resource overhead does the application incur for recording? Do not copy a VM configuration directly into this environment.

### 5.4. Hybrid systems or multiple cloud accounts

An application may run across multiple data centers, regions, or cloud accounts. Datadog provides a shared analysis plane for incoming signals, but it does not connect networks between systems on its own and does not replace each platform's identity management.

Naming conventions for environment, service, and owner must be standardized. If one side uses `prod` for the environment while another uses `production` without a shared convention, queries and comparisons will easily miss data.

## 6. How do the three signals view the same incident?

Suppose users report that checkout is slow after a deployment.

| Signal | Questions it can answer | Limits to keep in mind |
|---|---|---|
| Metrics | When did latency start rising? Did error rate and throughput change? | Aggregated data usually cannot fully explain an individual request |
| Traces | Which step did the request spend time on? Which service or query is on the slow path? | Requests not collected or retained may no longer be available for detail inspection |
| Logs | What error code, message, or context appeared at the failing step? | Unstructured logs or missing correlation context make investigation harder |

A reasonable investigation progression:

1. Identify the affected time window and service using metrics.
2. Compare across environments and deployment versions.
3. Find high-latency traces within that scope.
4. Determine whether the slow or failing step is inside the application, a database query, or a call to another service.
5. Search related logs to understand the message and context of that step.
6. Check resource metrics of related components to evaluate hypotheses.

For example, traces show most of the time is spent in a database query. Logs record rising wait times to acquire a connection. Database metrics do not show a corresponding load spike. This evidence suggests inspecting the application's connection pool, rather than immediately concluding the database server is out of CPU.

Conclusions at each step remain hypotheses until supported by appropriate evidence. Datadog shortens the path to connecting evidence; it does not turn time coincidence into causation.

## 7. Shared context is the prerequisite for correlating data

### 7.1. Service identity and environment

A useful context set typically describes:

| Attribute | Illustrative example | Purpose |
|---|---|---|
| Service | `order-api` | Group signals by application boundary |
| Environment | `production` | Separate real operational data from testing |
| Version | `2026.11.29.1` | Compare behavior across releases |
| Owner | `commerce` | Support investigation assignment and governance |
| Deployment region | `region-a` | Detect issues occurring in a single area |

In Datadog, `env`, `service`, and `version` are important tags for unifying service identity. Values must be applied consistently at the source and in collection configurations; setting tags properly in one place does not guarantee all other data types automatically receive the same tags.

### 7.2. Per-request context

To connect processing steps across services, tracing must propagate context between components. When service A calls service B, if context is not propagated or extracted properly, the two parts may appear as disconnected traces.

For queues, both producer and consumer sides must be considered. Having a producer trace does not automatically ensure the worker receives the corresponding context.

For logs, proper configuration is needed to include trace correlation info when the application is processing within that context. A background log unrelated to any request does not necessarily have a corresponding trace. Do not generate fake identifiers just to make every log line appear linked.

### 7.3. Tags do not replace event identifiers

A metric tag should serve stable grouping. Attaching individual order IDs or request IDs as tag values can cause the number of combinations to grow very rapidly.

For example, a metric with 4 environments, 20 services, and 3 outcomes can already produce many combinations. Adding an order ID with millions of values expands the combination space dramatically. Actual time series counts still depend on which combinations actually occur and how data is collected, but the direction of impact is clear: labels with too many values make data management harder.

Detailed information about a single event is usually better suited for logs or trace attributes, accompanied by appropriate data and security policies. This does not mean those attributes are free or unlimited; each signal type still has its own collection, processing, and retention characteristics.

## 8. Which components does Datadog NOT replace?

Setting clear boundaries helps make sound decisions during incidents:

| Component or responsibility | Relationship with Datadog |
|---|---|
| Business database | Datadog observes behavior and health; business data remains in the storage system designed for it |
| Load balancer and service discovery | Request routing paths remain the responsibility of the application platform |
| CI/CD | Datadog can receive deployment context; build and release pipelines still have their own execution systems |
| Backup and recovery | Having an alert about an incident does not mean backups or recovery procedures exist |
| Runbooks and owners | Monitors need to be tied to actions and owners; dashboards alone do not resolve incidents |
| Access control and secrets management | Observability mechanisms must follow organizational access controls and must not become a channel for leaking secrets |

An alert notification only has operational value when the recipient understands the impact, knows where to look, and has the ability to act.

## 9. Designing the telemetry path for failures

### 9.1. Collection paths must have limits

If the network to the ingestion destination is interrupted, you must know how the exporting component retries, buffers, or drops data. These choices trade off data retention against resource consumption.

A design must answer:

- Does the buffer use memory or disk, and what is its limit?
- When full, which signals are throttled or dropped?
- Does losing telemetry cause business requests to wait longer?
- When connectivity recovers, does catch-up traffic put pressure on the network or servers?

Do not assume all telemetry types are sent asynchronously or cannot be lost. Actual component behavior must be verified during deployment.

### 9.2. Missing data is different from zero

If an error chart drops to 0, the application may have stopped producing errors. However, the application or collection pipeline may also have stopped, leaving no data points.

Distinguish between:

- **Zero value:** measurement data exists indicating no errors occurred within the measured scope.
- **No data:** insufficient evidence to conclude the system is healthy.

An observability system should have a way to detect loss of critical signals, tailored to the emission cadence of the source. Scheduled workloads cannot use the same continuity assumptions as continuously serving APIs.

### 9.3. Observing the observability system itself

When the application is still running but Datadog is not receiving enough data, check stage by stage:

1. Is the source emitting signals?
2. Is instrumentation active in the right process?
3. Is the Agent or collector receiving the data?
4. Are there read permission errors, destination configuration issues, or network/authentication errors?
5. Is data being filtered, sampled, or tagged with the wrong context?
6. Is the query selecting the right time range, environment, and service?

Losing one signal type does not prove all other types are lost. Logs, traces, and metrics may travel along different routes.

## 10. Security boundaries and data ownership

Telemetry crosses a data boundary when it leaves an application or infrastructure environment. The architecture must define what data is allowed to be sent, who is allowed to view it, and who is responsible for configuration.

Basic decisions include:

- Stripping or masking sensitive information as early as appropriate, prioritizing avoiding emitting unnecessary data.
- Restricting cloud integration permissions to collection needs.
- Protecting credentials used to send and query data.
- Separating permissions for collection configuration, alert management, and data viewing according to actual roles.
- Defining ingestion regions, retention policies, and access scope per organizational requirements.

Do not place submission keys or query keys intended for trusted systems into public frontend code. For browser-side collection mechanisms, use the appropriate configuration type designed for that environment with suitable restrictions.

Tags such as service names or environments also need governance: if they contain personal data or secrets, they can appear across many screens and queries.

## 11. Collection cost is part of the architecture

A system generating large volumes of telemetry can incur costs at multiple stages: application CPU, collector resources, bandwidth, ingestion volume, processing, and retention. Specific billing factors depend on products and usage agreements; budgets should not be inferred solely from host counts.

Architectural decisions that commonly affect data volume directly:

| Decision | Value provided | What needs control |
|---|---|---|
| Verbose logging for every request | Rich context for investigation | High volume, sensitive data, and repetitive logs |
| Collecting traces with high coverage | Easier to find specific requests | Collection resources and volume of data to process |
| Adding tags or attributes | Better filtering and correlation | Value counts, consistency, and actual need |
| Retaining data longer | Retrospective investigation and trend comparison | Cost, access requirements, and retention policies |
| Collecting signals from all environments | Earlier defect detection | Noise from testing and unneeded resources |

Distinguish trace sampling, log filtering, and metric series reduction. These are different mechanisms affecting different investigative capabilities. Reducing one data type does not automatically reduce the others proportionately.

A sound workflow is to define operational questions first, choose sufficient signals to answer them, then tune granularity based on risk and actual need. Do not increase collection simply because you do not yet know which questions are missing.

## 12. Design exercise: ordering service

### Context

A system has a frontend, `order-api`, a database, a queue, and `payment-worker`. The API and worker run on Kubernetes. The database and queue are managed services. The operations team needs to know when order creation is slow and be able to investigate a failure case.

### Step 1: Draw the business path

Write out the processing path:

```text
User -> Frontend -> order-api -> Database
                              -> Queue -> payment-worker
```

Specify which steps are synchronous and which are processed asynchronously. If the payment worker runs asynchronously, API latency and payment completion time are two different measurements; one does not replace the other.

### Step 2: Attach signal sources

- API: request count, error rate, latency, traces of processing steps, and structured logs.
- Worker: completed jobs, processing errors, processing duration, and backlog signals where measurable.
- Kubernetes: pod and node status and resource usage within collection scope.
- Database and queue: signals via integrations suitable for the managed services.
- Deployments: version info to correlate behavioral changes.

### Step 3: Choose collection placement

Place appropriate collectors at the Kubernetes layer, configure instrumentation for the API and worker, and set up integrations for the managed services. Define a separate log path if logs do not share the trace path.

The diagram must show telemetry arrows going to Datadog without inserting Datadog into the order approval or payment path.

### Step 4: Standardize context

Choose consistent values for environment, service, version, and owner. Design trace context propagation over HTTP and queues where supported by the mechanisms used. Do not use order IDs as metric tags.

### Step 5: Describe a telemetry loss scenario

Suppose the Agent cannot send data for a period of time. Describe how the business system continues operating, what the collector's resource limits are, and how the operations team detects the signal loss.

Do not assume all buffered data will definitely be flushed completely later; the answer must tie back to the chosen buffering and export mechanisms.

### Expected outcome

A satisfactory design must demonstrate:

- The boundary between business processing and telemetry export.
- The emission source of each signal type along with collection placement.
- The context used to connect data between applications and infrastructure.
- How to find the cause of a slow request or a failed job.
- Behavior when the observability pipeline encounters an issue.
- Which data needs to be bounded to control resources, security, and cost.

## 13. Knowledge self-check

1. Why might installing the Agent on every node still fail to show processing steps inside an application?
2. If the API is operating normally but no new logs appear, which stages will you check?
3. Why is an empty chart insufficient to prove the error rate is 0?
4. When should you look by service, and when should you look by pod or node?
5. Which data type is an order ID better suited for than as a tag on an aggregated metric? Why?
6. If a trace breaks at a queue, what needs to be examined on the producer and consumer sides?
7. Through which resources or mechanisms can an issue in the telemetry export path affect an application?
8. For a new investigative requirement, how do you decide whether to add a metric, a log, or a span?

After this lesson, you should be able to place Datadog accurately in a system diagram: data sources live in applications and infrastructure, the collection layer moves signals outward, and Datadog provides the plane to correlate, analyze, and turn signals into operational action.
