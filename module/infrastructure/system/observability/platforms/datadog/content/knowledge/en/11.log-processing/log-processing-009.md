# Distinguishing Processing at the Agent, Observability Pipelines, and Datadog Side

The same parsing, filtering, or masking operation produces different operational outcomes depending on which layer executes it. Dropping a log at the Agent prevents the event from continuing along that path. Excluding a log from an index on the Datadog side happens after the data has already been sent to the platform. The two actions do not share the same scope, recoverability, or traffic impact.

This lesson explains the roles of the Agent, Observability Pipelines Worker, and Datadog-side Log Management. The goal is to place each rule at the right layer, know who operates that layer, and have evidence of data before and after processing.

## 1. Viewing the End-to-End Data Path

Two common topologies:

```text
Application → Agent → Datadog Log Management
```

and:

```text
Application → Agent or other source → Observability Pipelines Worker
                                         ├→ Datadog Log Management
                                         └→ Other storage or analytics destination
```

Observability Pipelines is not a mandatory step in every Agent-based setup. When a Worker is present, it is a processing and routing component that must be deployed in infrastructure.

```mermaid
flowchart LR
    A["Application and log source"] --> B["Datadog Agent"]
    B -->|"Direct path"| D["Datadog Log Management"]
    B -->|"Path via Worker"| W["Observability Pipelines Worker"]
    W --> D
    W --> R["Other storage or analytics destination"]
    D --> P["Datadog-side preprocessing and pipelines"]
    P --> I["Index, archive, metrics, or configured destination"]
```

The two edges leaving the Agent illustrate topology choices. Do not enable both paths to the same Datadog intake simultaneously and assume the platform will deduplicate them into a single copy.

## 2. Comparison Table of the Three Processing Layers

| Criterion | Agent | Observability Pipelines Worker | Datadog-Side Log Management |
|---|---|---|---|
| Execution location | Host, node, or environment running the Agent | Infrastructure where the organization deploys the Worker | Datadog-side service |
| Primary role in this lesson | Near-source collection and appropriate local processing | Centralized transformation, control, and routing | In-platform log normalization for search and assets |
| Input data | Files, containers, journal, sockets, and supported inputs | Supported source connectors | Logs already sent to the intake path |
| Configuration form | Agent config, log sources, workload metadata | Pipelines with sources, processors, destinations | JSON preprocessing, pipelines, processors, and related config |
| Impact scope | Source or all Agent logs depending on rule placement | Sources, processor groups, or destination branches per design | Logs matching pipeline or index filters |
| Resource ownership | Agent and host operations team | Worker, network, and destination operations team | Platform configuration and processing scope admins |
| Proving changes | Agent status/logs and test batch | Health, deployments, per-component in/out counts | Previews, new logs, official fields, and indexing |

Do not assume two identically named processors in two products share the same configuration schema, function set, or precedence rules. Read documentation for the exact layer and version.

## 3. Agent: Processing Close to Where Logs Are Created

The Agent reads sources, attaches collection context, and forwards data. Common operations placed here:

- Selecting files or containers to collect.
- Attaching `service`, `source`, and `tags` per source.
- Merging multiline output to preserve event boundaries.
- Choosing file encoding.
- Filtering by content using supported rules.
- Masking specific strings before sending.

Example rule scoped to a lab source:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: checkout
    tags:
      - env:lab
    log_processing_rules:
      - type: mask_sequences
        name: mask_synthetic_lab_token
        pattern: 'lab_token=TOKEN[0-9]+'
        replace_placeholder: 'lab_token=[masked]'
      - type: exclude_at_match
        name: exclude_successful_lab_healthcheck
        pattern: 'event=healthcheck result=ok'
```

The token pattern in the example is synthetic data for a lab. These patterns are content-based rules, not parsers that understand the full business schema.

The Agent supports rule types such as `include_at_match`, `exclude_at_match`, and `mask_sequences`. Source-level rules go inside `log_processing_rules`, while global rules belong under `logs_config.processing_rules`. [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/).

If a rule applies only to checkout, placing it on that source is usually easier to control than running a regex across all Agent logs. Always test events that must be kept to ensure patterns do not over-match.

## 4. What Does Agent Local Scope Mean?

Suppose a log is excluded at the Agent before sending:

```text
Application wrote to file
Agent reads and drops the event
Worker does not receive the event
Datadog does not receive the event along that path
```

A Datadog-side parser cannot recover an event that was never sent. If the original still exists elsewhere, replay is a separate operation with explicit data and time boundaries.

The Agent also consumes host resources. A complex rule running on every message or poorly tuned multiline handling can hurt read throughput. When sources emit rapidly, backpressure can involve both processing and sending, affecting the ability to keep up with file rotation.

Thus, "process as early as possible" must be understood by goal. Clear local decisions can sit near the source; shared classification logic across hundreds of applications may fit a centralized management layer better.

Do not push a task down to the Agent merely because it can partially do it. Weigh consistent change rollout and who owns fixing a broken rule.

## 5. Observability Pipelines: Execution Lives in the Worker

Observability Pipelines processes and routes data within the organization's infrastructure. The Worker performs the execution. The Datadog UI provides the control plane to build, manage, and deploy configurations.

Creating a pipeline in the UI does not prove data is flowing through it. A Worker must be installed, configuration deployed, and real sources sending to the corresponding endpoint. [Observability Pipelines](https://docs.datadoghq.com/observability_pipelines/).

Three component types:

| Component | Role |
|---|---|
| Source | Receives data from Agents or supported sources |
| Processor | Parses, transforms, enriches, filters, or processes per capability |
| Destination | Sends processed data to targets |

Branches can have different rules—for example, archiving broadly to object storage while sending only a valuable subset of logs to Datadog.

Pipeline documentation describes the `sources → processors → destinations` model and configuration methods such as UI, API, or Terraform. Choose a management method that supports version tracking and consistent deployment. [Set Up Pipelines](https://docs.datadoghq.com/observability_pipelines/configuration/set_up_pipelines/).

Do not mix legacy Worker configuration formats with the current schema. Capabilities and processors have specific version requirements or release statuses.

## 6. When to Place Processing in the Worker

Several needs warrant evaluating a Worker:

| Need | Reason to consider |
|---|---|
| Apply shared rules across many collectors | Provides a centralized logic control point |
| Parse or enrich before multiple destinations | Prevents each destination from receiving unexpected schema differences |
| Send the same stream to two systems | Clear routing model |
| Send only a subset of logs to one destination | Separates branch scopes |
| Shape traffic per product capability | Uses supported processors and measures impact |
| Transform before data leaves an infrastructure boundary | Align Worker placement and network paths with that boundary |

"Within the organization's infrastructure" does not mean data never left the source host. When Agents send to a central Worker, raw logs have already traversed internal networks. If the requirement is masking before leaving the host, masking only at the Worker may miss that goal.

A Worker located in another region does not automatically satisfy a "do not leave region" requirement either. Deployment location, network paths, and every destination must be in the architecture description.

Observability Pipelines processors offer parsing, field editing, filtering, sampling, enrichment, and other functions depending on version. Use the official catalog rather than assuming every cloud processor runs identically on the Worker. [Observability Pipelines Processors](https://docs.datadoghq.com/observability_pipelines/processors/).

## 7. Worker Schemas Do Not Necessarily Match Log Explorer

The same source or tags info can appear under different field names at different stages.

For the Observability Pipelines Datadog Agent source, documentation notes that Agent fields arrive as `ddsource` and `ddtags` rather than `source` and `tags`. Processor filters must use the right input schema. [Datadog Agent Source](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/).

A Log Explorer query such as:

```text
source:checkout env:prod
```

is not proof that it can be pasted verbatim into every pre-intake filter. Read the component's sample schema and that product's own filter syntax.

When transforming fields at the Worker, document the output contract:

```text
Which fields stay unchanged?
Which fields are renamed?
Is trace ID still a string?
Is timestamp still in the right unit and timezone?
Are service/env/version sent in a form the destination understands?
```

A pipeline with the right output event count that drops trace ID or changes numeric types can still break downstream dashboards and correlation.

## 8. Datadog Side: Parse, Normalize, and Enrich After Receipt

Datadog-side Log Management provides JSON preprocessing, pipelines, and processors to parse or normalize matching logs.

Common tasks:

- Extract attributes from text using Grok.
- Select the official timestamp.
- Remap `service`, `status`, `message`, and `trace ID`.
- Normalize attribute names or enrich with platform context.
- Prepare data for queries, dashboards, log metrics, and monitors.

Datadog automatically parses valid JSON; preprocessing handles reserved attributes before custom pipelines. Pipelines apply processors sequentially to matching logs. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Processing here is convenient when the goal is a unified experience inside Datadog. However, it occurs after logs have crossed the transmission boundary into the platform.

If the requirement is "a string must never be sent to Datadog," masking it with a post-intake processor does not achieve the same result as masking in the application, Agent, or Worker before that send boundary.

Pipeline changes do not rewrite all historical logs either. Use new logs to verify ingest behavior and a separate approach if historical data needs re-analysis.

## 9. Index Exclusion Differs from Pre-Intake Drop

An index exclusion filter determines which logs are not retained in the corresponding index. It is not synonymous with the event never having been ingested.

Depending on configuration, logs excluded from an index can still pass through Live Tail, generate metrics, or be archived. Those paths must be configured; do not assume every excluded log has a retrievable copy. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Comparison:

| Action | Did the log reach Datadog? | Primary effect |
|---|---|---|
| Exclude at Agent | No, on the excluded path | Event is not forwarded from the Agent |
| Filter Datadog branch at Worker | Did not reach Datadog via that branch | Other branches may retain it if designed |
| Exclude from index | Entered platform stream | Not indexed per policy |
| Delete an attribute in cloud pipeline | Original data already reached that processing layer | Alters event structure going forward |

For example, the Datadog-side Exclude Attribute Processor removes unwanted fields yet does not reduce ingestion metering, because metering happens before this processor's pipeline step. Do not treat deleting a field here as proof those bytes were never transmitted. [Exclude Attribute Processor](https://docs.datadoghq.com/logs/log_configuration/processors/exclude_attribute_processor/).

When evaluating data volume, separate bytes read on host, bytes sent over network, events ingested, and events indexed. One change can reduce one metric without reducing another.

## 10. End-to-End Example: One Stream, Multiple Destinations

Suppose a test batch has 1,000 events:

- Agent drops 100 successful health checks identified as unnecessary.
- Worker receives 900 events.
- Worker's archive branch receives all 900.
- Worker's Datadog branch filters out 200 debug events, sending 700 to Datadog.
- Datadog index exclusion drops 300 of those from the index, leaving 400 indexed.

Cross-check table:

| Observation point | Expected event count |
|---|---:|
| Emitted by application | 1,000 |
| After Agent | 900 |
| Received by Worker source | 900 |
| Worker archive destination | 900 |
| Worker Datadog destination | 700 |
| Datadog ingest for this batch | 700 |
| Selected index | 400 |

Total Worker output is 900 + 700 = 1,600 deliveries. Being higher than the 900 input is due to fan-out, not proof that 700 events were duplicated inside one destination.

Conversely, if the Agent simultaneously sends 700 events directly to Datadog while the Worker also sends those 700 events to the same destination, unintended duplicates can occur. Use `record_id` to tell them apart.

In this design, the 100 events dropped by the Agent will not appear in the Worker's archive because the Worker never received them. To archive all 1,000, the filtering location must change or a separate storage path must be designed.

## 11. Processing Order Determines Where Data Remains Visible

Suppose the application emits:

```text
event=checkout_failed result=error lab_token=TOKEN12345 record_id=lab-001
```

Agent masks the token string before sending:

```text
event=checkout_failed result=error lab_token=[masked] record_id=lab-001
```

Worker parses and enriches, then routes branches. Datadog side remaps severity or message per output schema.

If the Worker needs to classify by `result`, masking the token does not remove that field. However, an overly broad rule deleting the entire tail of the message could deprive the Worker parser of `record_id` or `result`.

Order must make explicit:

1. What must be dropped or masked at the source?
2. What structure do downstream parsers still require?
3. Do rules apply before or after branching?
4. Which destination receives which version of the data?
5. What additional processing runs in cloud pipelines?

Do not enable the same non-idempotent transformation twice. For instance, scaling duration from milliseconds to another unit at the Worker and doing it again in the cloud can skew values by a large factor.

## 12. Assigning Rule Ownership

A simple ownership table helps prevent overlapping processing:

| Rule | Chosen execution layer | Owner team | Output contract |
|---|---|---|---|
| Encoding and multiline | Agent | App/infrastructure team | One complete event |
| Mask local patterns | Agent or source | Data-owning team | No raw pattern on outbound path |
| Common schema normalization across destinations | Worker | Telemetry team | Unified fields and types |
| Destination routing | Worker | Telemetry team | Clear event set per branch |
| Official service/status/trace in Datadog | Chosen and verified layer | Observability team | Accurate reserved fields |
| Retention/indexing selection | Datadog | Log admin team | Index scope per goals |

Execution layer is an architectural decision, not merely wherever one person happens to have edit rights. A globally scoped rule needs an accountable owner when it hits unexpected sources.

Operational docs should record both rule placement and version/deployment identifiers. Seeing new config in a UI does not prove every Agent or Worker is already running that config.

## 13. Observing the Processing Pipeline Itself

Adding a Worker introduces another service to operate. Monitor health across sources, processors, destinations, and Worker resources.

Evidence groups:

| Layer | What to observe |
|---|---|
| Agent | Tailed sources, permission errors, bytes read, send errors, and related backlogs |
| Worker source | Receiving expected sources and volumes? |
| Worker processor | Matches, processing errors, intentional vs. unexpected drops |
| Worker destination | Sent events, request errors, latency, and destination availability |
| Datadog | Intake, pipelines, fields, indexing, and consuming assets |
| Application | Emitted event volume and reference IDs |

Observability Pipelines provides health graphs and Worker/component metrics to monitor CPU, memory, errors, and dropped data by type. [Monitoring Pipelines](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/monitoring_pipelines/).

Do not conclude noise reduction succeeded just because destination logs decreased. Distinguish intentional rule drops from send failures, parse errors, or branches lacking a matching destination.

Buffer capacity and retry mechanisms are finite, depending on connector and configuration. Do not treat adding a Worker as a guarantee of zero data loss during all destination outages.

## 14. Isolating Missing Logs

Start with a `record_id` known to have been emitted by the application:

1. Is it in the original file or stream?
2. Did the Agent pick up the source and does any rule drop it?
3. Is the Agent sending directly to Datadog or to a Worker?
4. Did the Worker source receive it?
5. Which processor modified, dropped, or routed it?
6. Did the destination send to the right organization/site?
7. Did Datadog receive the event yet alter its timestamp/service?
8. Was the event excluded from the searched scope by an index filter or exclusion?

Observed scenarios:

| Symptom | Layer to inspect first |
|---|---|
| Logs from only one file missing | Agent path, permissions, framing, and source rules |
| All sources through Worker slow together | Worker, network, or destination |
| Worker receives, yet one branch has no output | Branch filter/routing/processors |
| Present in Live Tail but missing from Log Explorer in scope | Indexes, exclusions, time range, and filters |
| Arrives twice in Datadog | Direct path alongside Worker path, or duplicate fan-out config |
| Event arrives yet fields/trace missing | Per-layer schema and normalization pipelines |
| Missing after deploying a new rule | Match scope, active deployment, and before/after sample records |

Logs appearing in Live Tail but missing from indexed results point toward index filters/exclusions, not automatically reinstalling the Agent. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

## 15. Testing Changes Layer by Layer

Use a synthetic log batch with unique `lab_run` and `record_id` values. Include events to keep, events to drop, and events close to drop criteria that must still be kept.

Example:

| record_id | Content | Expectation |
|---|---|---|
| lab-001 | Successful health check | Dropped at chosen layer |
| lab-002 | Failed health check | Still kept |
| lab-003 | Checkout error with fake token | Token masked, event retained |
| lab-004 | Debug intended for archive | Present in archive, absent from Datadog branch per design |
| lab-005 | Error with real lab trace ID | Preserves correlation across layers |

Procedure:

1. Document the active topology and sending path.
2. Snapshot the effective config of the layer being changed.
3. Test the rule using samples or appropriate simulation.
4. Apply within the chosen lab/scope.
5. Emit a new batch and cross-check every destination.
6. Measure both event count and bytes when traffic volume is a goal.
7. Verify critical fields remain intact.
8. Keep rollback steps ready if outcomes deviate from the contract.

Do not change Agent rules, Worker routing, and index filters simultaneously in an initial test. Changing one layer at a time makes root cause clear.

## 16. How to Decide Where to Place a Rule

Answer in sequence:

| Question | Decision direction |
|---|---|
| Must data be processed before leaving the host? | Look at application or Agent |
| Need the same transformation before multiple destinations? | Look at Worker before appropriate branching point |
| Only serving Datadog experience and reserved fields? | Look at Log Management pipelines |
| Want to reduce indexed logs while keeping other streams? | Look at indexes/exclusions and configured archives |
| Want to reduce events sent to Datadog? | Filter pre-intake, understanding what gets dropped |
| Complex rule set could overload hosts? | Evaluate processing placement and Worker capacity |
| Required field does not exist yet at that layer? | Parse/enrich earlier or choose a layer with sufficient data |
| Which team handles broken rules? | Pick where ownership and operational evidence are clear |

The answer is not always a single layer. A good design can combine layers, provided each rule has a clear purpose and non-conflicting output contracts.

## 17. Self-Check Questions

- Where does the Agent process logs, where does the Worker process them, and what role does the UI play?
- Why does creating a pipeline in the UI not prove data is flowing through a Worker?
- Does masking data in the cloud satisfy a requirement not to send raw strings to Datadog?
- How does dropping at the Agent differ from index exclusion?
- Why do logs dropped by the Agent not appear in a Worker-side archive?
- Does total Worker output exceeding input necessarily indicate duplicates?
- Why should Log Explorer queries not be pasted verbatim into every Worker filter?
- When only one destination is missing logs, which layer should be checked first?
- Why does a drop in searchable log count not prove fewer ingested events?
- What evidence separates intentional drops from delivery failures?
- Which rules must execute before branching so all destinations receive the processed version?
- How do you prevent trace IDs and timestamps from corrupting across multi-layer schema transformations?

Properly distinguishing layers lets you place processing according to data boundaries, routing needs, and operational ownership. Outcomes must be verified with concrete events traveling the right path, with accurate counts and schemas at each destination.
