# Distinguishing Agent-based, API-based, and Cloud Integrations

A system using Datadog can receive metrics from an Agent on a machine, data from an external service's API, and metadata from a cloud provider. These integration paths differ in collector location, access permissions, update cadence, and the types of evidence they can provide.

The three labels—Agent-based, API-based, and cloud integration—do not form three completely separate groups. Agent-based emphasizes where the collection component runs; API-based emphasizes the communication mechanism; cloud integration emphasizes the data source domain. An Agent check can call an API, and a cloud integration often uses a cloud API or forwarding mechanism.

Understanding these classification angles helps you choose the right collection path, avoid expecting a single integration to provide every signal on its own, and avoid missing a hop when diagnosing missing data.

## 1. Start with three questions

Before choosing an integration category name, ask:

1. **Where does the needed data reside?** Inside the host, inside the application, in a managed API, or in a platform event/log stream?
2. **Which component reads or receives the data?** The Agent, a separate collector, a Datadog integration component, or a forwarding service?
3. **Which direction does the data path follow?** Pulled on a schedule, pushed on occurrence, or through a multi-step combination?

Examples:

```text
CPU of a Java process
  → source resides in the process runtime environment
  → needs a component capable of measuring at that scope

Status of a cloud resource
  → source may be the provider's API/metrics
  → needs an appropriate cloud integration and permissions

A span of a checkout request
  → source is application execution
  → needs instrumentation or a corresponding tracing mechanism
```

Having an integration name in the UI does not by itself prove the source has emitted data, permissions have been granted, or all signal types have been enabled.

## 2. Agent-based integration

### 2.1. Core mechanism

In an Agent-based integration, the Datadog Agent or a component belonging to the Agent deployment performs collection/ingestion and sends data to Datadog.

```mermaid
flowchart LR
    S[Source: OS, application, database, log files] --> A[Datadog Agent and integration/check]
    A --> D[Datadog]
```

The source can be on the same machine or accessed by the Agent over the network. Agent-based does not mean every target must reside on the exact host where the Agent is installed.

Functional examples include:

- Measuring host or container data.
- Running checks against a supported database, cache, queue, or HTTP endpoint.
- Reading configured log files or log sources.
- Receiving custom metrics via DogStatsD.
- Receiving tracing data from instrumentation according to a supported deployment model.

### 2.2. What must be prepared

| Component | Must verify |
| --- | --- |
| Agent | Installed, running, and managed with the right version/configuration |
| Integration/check | Present in the environment or installed as required |
| Source | Required endpoint/feature to collect from is enabled |
| Local or remote permissions | Agent can read the required files, sockets, endpoints, or data |
| Network to source | Correct address and port from the Agent's location |
| Network to Datadog | Site, authentication, proxy/TLS, and corresponding endpoints work |
| Context | Appropriate host/container/service/env or tags |

A running Agent does not prove a database check has connected successfully. A working check also does not yet prove data has arrived in the right organization.

### 2.3. Strengths and limitations

The Agent can observe close to the workload, provide data that external managed APIs do not expose, and use environment metadata to enrich context. It fits sources that require local reads or communication from an internal network.

In return, the Agent is a component that must be operated: installation, permissions, resources, networking, configuration, and upgrades. In ephemeral resource environments, you need to design so the source can emit data before terminating.

The Agent also does not automatically generate all business data. To get an "order paid" metric or a span for a custom business step, the application source must emit the information or be appropriately instrumented.

## 3. API-based integration

### 3.1. API as a communication method

API-based can appear in multiple directions. Two important models are pulling data from a source API and pushing data to an intake API.

**Pulling from a source API:**

```text
Integration/collector component
  → calls the source service API
  → reads and transforms data
  → sends or ingests data into Datadog
```

**Pushing to an intake API:**

```text
External application or system
  → builds payload
  → calls a supported intake API
  → Datadog processes data
```

The collector component may run inside the Datadog platform, inside the Agent, or in the organization's infrastructure depending on the integration. Therefore, you must trace the actual data path rather than using the term API-based to conclude "there is no component to operate".

### 3.2. Permissions on two different sides

An API path may involve:

- Permission to read data from the source system.
- Permission to send or perform actions in Datadog.

A Datadog API key does not automatically grant permission to read cloud data or a SaaS service. A source token is also not automatically a valid credential for sending data to every Datadog endpoint.

You must identify the exact credential type for each API and operation. Manage them using an appropriate secrets mechanism, and do not place real values in examples, logs, or repositories.

### 3.3. Characteristics to understand

| Characteristic | Question to answer |
| --- | --- |
| Pull schedule | How often is the API called, and when is source data updated? |
| Pagination | Are all necessary pages being read? |
| Rate limits | When throttled, how are waiting, retrying, or dropping data handled? |
| Timestamp | Is the source event timestamp used or the API call timestamp? |
| Query window | Is there overlap or gap between fetches? |
| Retries | Can duplicates be created, and what is the handling mechanism? |
| Schema and units | Are values converted to the right type and meaning? |
| Permission scope | Which resources or data are actually permitted to be read? |

An API returning success may contain only part of the resources due to permissions or filters. Do not use HTTP success as proof that the entire desired scope was collected.

### 3.4. When is API-based useful?

Typical scenarios include externally managed services, systems with an official statistics API, or applications that need to send data via a supported API. It is also suitable when you cannot or do not need to install an Agent at the source.

The limitation lies in what the API provides. If the API only offers interval-aggregated numbers, the integration cannot reconstruct per-request details that the source never provided.

## 4. Cloud integration

### 4.1. Integration by cloud provider domain

A cloud integration connects Datadog with resources and data from a cloud platform. It can help receive metrics, events, metadata, or other data types according to the integration's capabilities and configuration.

```mermaid
flowchart LR
    C[Cloud platform] --> M[Metrics and metadata APIs]
    C --> L[Log or event streams]
    M --> I[Configured cloud integration/collector]
    L --> F[Appropriate forwarding mechanism]
    I --> D[Datadog]
    F --> D
```

Not all cloud data goes through a single API or is automatically collected as soon as an account is connected. Logs may require separate forwarding configuration; additional data types may require separate permissions, sources, or features.

### 4.2. Cloud integrations often use APIs, but not only APIs

Cloud permissions, metrics APIs, subscription mechanisms, streaming, or forwarders may participate together. Each provider and source type has a different implementation.

Therefore, the cloud integration label tells you the source belongs to the cloud, while the data map still needs to show who pulls/pushes, where it runs, and which hops it passes through.

### 4.3. Account and resource boundaries

You need to determine:

- Which cloud account, project, or subscription is connected.
- Which regions and resource types are in scope.
- Which role or credentials are used.
- Permissions to read the required metrics, metadata, logs, or events.
- Filters that include or exclude resources.
- The Datadog organization/site receiving the data.

An integration with permission to read one resource type does not necessarily have permission to read another. Having VM metadata also does not prove you have received every OS metric inside that VM.

### 4.4. Cloud data latency

Cloud data can have its own publication cadence and resolution. A metric aggregated by the provider over an interval should not be expected to have the same granularity as a local measurement at a different cadence.

When creating dashboards or monitors, verify units, statistic types, windows, and actual observed latency. An evaluation window set too close to the present may not yet have complete data even when the integration has no errors.

### 4.5. Agent on cloud and cloud integration complement each other

A cloud VM can be observed by both the Agent and a cloud integration:

```text
Cloud VM
├─ OS/process data → Agent
└─ Provider data/metadata → cloud integration
```

Both sources may describe CPU yet differ in scope, units, or aggregation method. Memory inside the guest OS should not be assumed available in all default cloud metric sets.

Understand the overlap and gaps to avoid treating one source as a complete replacement for the other.

## 5. Comparing the three perspectives

| Criterion | Agent-based | API-based | Cloud integration |
| --- | --- | --- | --- |
| What does it emphasize? | Agent component collecting/ingesting | Communication method via API | Cloud source and ecosystem |
| Where is the collector? | Within the Agent deployment scope | Depends on integration: Datadog, Agent, or separate collector | Depends on data type and provider |
| Typical permissions needed | Read local/remote sources and send data | Source API or intake API permissions | Cloud permissions per account/resource and data type |
| Data cadence | By check, source emission, or config | By poll/push and API limits | By cloud source cadence and collection path |
| Near-runtime data | Possible when supported by source and integration | Only if API provides it or source actively sends it | Does not automatically include all in-process details |
| Components to operate | Agent and related configuration | Depends on where the collector runs | Integration, permissions, and possibly forwarding components |
| Can they overlap? | Yes, a check can call an API | Yes, the API can belong to a cloud | Yes, often uses APIs and can combine with Agent |

The purpose of this table is to help ask the right questions, not to force every source into a single box.

## 6. Choosing an integration path by the signal needed

### 6.1. Wanting to know host or process health

If the question is CPU, process memory, filesystem, or runtime environment data, the Agent is usually an appropriate component when the platform allows and the integration supports it.

If you only need resource information published by the provider, a cloud integration may provide part of the answer. Check whether the source has the required metric and appropriate resolution.

### 6.2. Wanting to know application behavior

Where requests travel, which steps are slow, and which errors occur usually require instrumentation, application logs, or custom metrics. A cloud integration recognizing a VM does not automatically create spans for business processing inside the application.

The tracing path may use the Agent or another supported export path. Examine both the span-generating source and the receiver.

### 6.3. Wanting to observe managed services

For managed databases, load balancers, queues, or storage, cloud integration can provide provider-emitted data. If different depth is needed, you may need a specialized integration, additional permissions, or a corresponding observability product.

You do not install an Agent "inside" a managed service when the provider does not grant that scope. A remote check can connect to a supported service, but capabilities and permissions must be determined separately.

### 6.4. Wanting to observe a service outside your infrastructure

If the service provides an appropriate API or event mechanism, an API/webhook integration or corresponding collector may be the path to use. Data goes only as deep as what the source publishes and permissions allow.

If you need to check the experience of calling the service from a specific location, that is a different question from reading status reported by the service via API. You may need to add an appropriate testing method.

## 7. Typical deployment scenarios

### 7.1. Java application on a cloud VM

A design might include:

| Question | Suitable source to use |
| --- | --- |
| Does the VM exist and which region is it in? | Cloud metadata/integration |
| How much CPU and RAM is the OS using? | Agent on the VM with supported data |
| Does the JVM have heap or GC pressure? | Appropriate integration/runtime metrics |
| Which call is making the request slow? | APM instrumentation and tracing path |
| What is the specific business error? | Application logs |

These paths need enough shared identity to correlate the VM and the service. A custom hostname differing from the cloud identifier can make context stitching harder without appropriate metadata.

### 7.2. Managed database

Cloud integration can provide resource and status metrics supported by the provider. A remote database integration can provide additional data depending on specific permissions and capabilities.

List the quantities you need to observe before granting permissions. Permission to read cloud metrics does not mean permission to run observability queries inside the database.

Metrics with similar names may also measure different scopes. Do not sum or average data from two paths just because both say "connections" or "CPU".

### 7.3. Kubernetes on cloud

The following may coexist simultaneously:

- Agent at the node/workload scope depending on deployment.
- Cluster-level components when used.
- Cloud integration for infrastructure resources.
- In-application instrumentation for traces and runtime data.
- Platform log or event forwarding paths.

An incident may require data from multiple paths. A healthy cloud integration does not prove container logs are collected; a healthy node Agent does not prove cloud permissions are reading the right account.

### 7.4. Custom business metrics

These can be sent via DogStatsD to the Agent or via a supported intake API. When choosing a path, consider application lifecycle, Agent reachability, secrets management, buffering/retry behavior, and accuracy requirements.

Two paths can represent data differently if they do not share the same contract: name, type, unit, timestamp, and tags. Do not send duplicates of the same measurement via two paths without a verification purpose and an end-of-test plan.

## 8. Process for configuring a new integration

### Step 1: write the observability question

For example: "Need to know whether the queue is building up backlog and whether checkout requests are slow due to waiting on the queue."

This question may require queue metrics alongside application traces or logs. A queue integration tile alone is not necessarily enough to prove correlation with requests.

### Step 2: identify the signals and sources

List the metric/signal, unit, required frequency, detail level, and the source that actually provides it. Note which data is missing or cannot be obtained from the current source.

### Step 3: choose the path and components

Draw each hop: source → Agent/collector/API/forwarder → Datadog. Record who operates each component.

### Step 4: grant permissions and connect

Use permissions matching the type of data to read or send. Verify networking from the collector's location, not just from the configurator's laptop.

### Step 5: configure identity

Set or preserve `service`/`env`/`version` dimensions when meaningful; add resource, region, cluster, or owner identifiers according to the source.

A shared cloud resource metric should not be tagged with an unrelated application service just to make it appear on the same dashboard.

### Step 6: generate fresh data and verify

Check that configuration is loaded, the source has data, and fresh data appears in the right organization/site. Confirm units, timestamps, and tags.

### Step 7: transition to operations

Document the owner, how to check integration health, permission scope, data policy, and procedures when the source stops. Only create alerts once you understand the data cadence and missing-data behavior.

## 9. Verification by integration type

| Path type | Near-source evidence | Near-destination evidence |
| --- | --- | --- |
| Agent check | Check runs, reads source, no related errors | Fresh metric/check with correct tags and timestamp |
| Agent logs | Source has logs, collector can read them | Fresh records with appropriate service/timestamp/parsing |
| API pull | Call attempts, permission scope, pagination, and rate-limit handling | Data updates at expected cadence without dropping resource groups |
| API push | Valid payload, responses, and retry behavior | Corresponding data points queryable according to policy |
| Cloud metrics/metadata | Account connection and permissions per resource type | Resources/metrics match account, region, and scope |
| Cloud logs/events via forwarding | Source/subscription/forwarder active | Fresh records traverse full path with accurate timestamps |

Do not use evidence from one row to conclude all other paths are healthy. A cloud integration receiving metrics does not guarantee the log forwarder is also working.

## 10. Differences that easily cause mismatched numbers

### 10.1. Measurement source and denominator

Cloud-reported CPU and OS-reported CPU may use different scopes or normalization. Load balancer metrics and application metrics may count different sets of requests.

Before reconciling, determine what each number includes and excludes. Similar names are not enough to prove identical semantics.

### 10.2. Windows and latency

A less frequently updated source can make a chart look delayed or less volatile. Compare over the same time range and appropriate aggregation; do not use cadence differences to conclude one side is wrong.

### 10.3. Cumulative counters and interval counts

An API may return an increasing total since startup or a count within an interval. The Agent or collector may need to handle deltas, rates, and resets according to the supported metric type.

If the wrong type is used, a cumulative total can be interpreted as new volume on every fetch. The data contract must clarify value semantics before converting into a metric.

### 10.4. Duplicate collection

Two paths may read the same source. Sometimes this is intentional for comparison, but you must know whether metric names, tags, and aggregations cause double counting.

Do not sum all found data to "get the full total". Choose the appropriate source for each goal and keep comparison paths clearly separated if needed.

## 11. Permissions, secrets, and costs per path

### 11.1. Permissions must match actions

The Agent needs file read permissions different from cloud API call permissions. Permission to create integration configurations in Datadog also differs from permission to access source data.

Automation identities and secrets should have owners, appropriate scopes, and rotation procedures. When a source loses permission, telemetry may stop even while the resource keeps running normally.

### 11.2. Costs arise in multiple places

Beyond Datadog usage, a path may consume collector resources, source API quotas, forwarding services, network transfer, or intermediate storage. Exact billing depends on the platform and actual configuration.

Optimization must look at the whole path. Reducing indexing at the end does not automatically reduce data generated and transported at the start. Turning off an Agent also does not automatically reduce cloud integration data if that path remains active.

### 11.3. Data should be just enough to act

Choose metrics, logs, or traces according to the question. Too little data creates blind spots; collecting everything without purpose can increase noise, cardinality, and cost.

After an investigation, review which signals were useful and which were missing. This provides the basis for tuning integrations rather than simply increasing volume.

## 12. Common misconceptions

| Misconception | Appropriate understanding |
| --- | --- |
| Agent-based only collects same-host sources | The Agent can access remote sources when integration and network allow |
| API-based is always run by Datadog itself | The collector can live in many places and must be identified specifically |
| Cloud integration replaces every Agent | Cloud data and in-runtime data have different scopes |
| Connecting a cloud account brings all logs and traces | Separate paths usually require separate sources, permissions, and configs |
| API returning 200 means all resources were fetched | Pagination, permissions, and filters can limit data |
| Having an integration tile means data has arrived | Must configure, activate the source, and verify fresh data |
| Two similarly named metrics can be summed | Must check units, measured set, and aggregation method |
| One key works for all sides | Source auth and Datadog auth are separate relationships |
| All missing data is due to networking | Source, permissions, parsing, sampling, timing, and queries can also cause gaps |

## 13. Exercise on choosing an integration path

Pick three sources in a study or design system: an application on a machine/container, a managed service, and a service with an API.

For each source:

1. Write the question to answer and the signal types needed.
2. Identify where the data originates.
3. Classify across the Agent-based, API-based, and cloud angles; accept that one source can belong to multiple angles.
4. Draw the data path along with the component running at each hop.
5. List source permissions, destination permissions, and how secrets are supplied.
6. Record data cadence, possible latency, and error handling.
7. Define tags and identifiers to correlate with the service/resource.
8. Propose a non-sensitive test to verify end-to-end delivery.
9. State one blind spot the chosen path cannot answer.
10. Check for the risk of duplicate collection with another path.

The result meets requirements when you can explain how data reaches Datadog and the limits of each source. Choosing an integration is then grounded in the signals needed for observability and operational decisions, rather than just technology names or the presence of an item in the UI.