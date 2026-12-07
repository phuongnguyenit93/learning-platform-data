# Connecting Supported Sources, Processors, and Destinations

An Observability Pipeline can look very simple on a canvas: a data source, a few processing steps, and a receiver. However, connecting the blocks is not enough to prove data travels the right path and keeps the right meaning.

This lesson walks through selecting supported components, checking the data contract between components, and verifying a log flow from end to end. The main example uses **Datadog Agent → Edit Fields → Datadog Logs** in a lab environment.

The Observability Pipelines Worker runs in the organization's infrastructure to ingest, process, and route data. The Datadog UI is used to configure and manage the pipeline; data flows through the Worker according to the chosen deployment. [Observability Pipelines Documentation](https://docs.datadoghq.com/observability_pipelines/)

Hostnames, pipeline names, and events below are illustrative. This lesson does not install a Worker, modify an Agent, or send real data.

## 1. Understanding the contract across three component types

| Component | Role | What must be specified |
|---|---|---|
| Source | Receives data into the Worker | Signal type, protocol, address, authentication, format |
| Processor | Transforms or decides how to handle events | Input fields, filter, order, data types, and output |
| Destination | Sends data out of the Worker | Target system, schema, endpoint, write permissions, verification method |

Example:

```mermaid
flowchart LR
    A["Lab application"] --> B["Datadog Agent"]
    B --> C["Worker: Datadog Agent source"]
    C --> D["Edit Fields: add pipeline_lab"]
    D --> E["Datadog Logs destination"]
    E --> F["Datadog Log Management"]
```

An edge in the diagram represents data-transfer intent. For that edge to work, you need valid configuration as well as network reachability, authentication credentials, and compatible data.

Three distinct states must be kept separate:

```text
Configuration built
Configuration deployed to Worker
Expected data observed at destination
```

Do not merge them into a single statement like "the pipeline is running" when only the first step is done.

## 2. Choosing components from the current catalog

The source catalog includes options such as Datadog Agent, Kafka, Fluentd/Fluent Bit, HTTP, and OpenTelemetry. The destination catalog includes targets such as Datadog Logs, Kafka, cloud storage systems, and other analytics tools. You must match the right signal type and review each connector's documentation. [Sources Catalog](https://docs.datadoghq.com/observability_pipelines/sources/), [Destinations Catalog](https://docs.datadoghq.com/observability_pipelines/destinations/)

Evaluate a connection using these questions:

| Aspect | Verification question |
|---|---|
| Signal type | Does this component support logs, metrics, or another data type? |
| Version | Does the running Worker support the required option or setting? |
| Protocol | Does the sender use the exact protocol the source accepts? |
| Format | Does the payload match the structure the source can decode? |
| Authentication | Do the Worker and target system use a mechanism supported by the connector? |
| Permissions | Are permissions present to receive, read, or write the right resources? |
| Semantics | What will an input event become after processing? |
| Verification | Is there a way to identify that event in the output? |

Do not infer compatibility just because two products both mention HTTP or both mention JSON.

For example, an endpoint accepting the Agent's proprietary protocol is not an endpoint for arbitrary JSON sent by any HTTP client. If you use a generic source, you must configure it according to that source's own contract.

### Note on actual collection paths

If data is collected via an OpenTelemetry Collector bundled with the Datadog Agent, the documentation instructs using the OpenTelemetry source for that path. Do not select the Datadog Agent source simply because the Datadog Agent is also on the host. [Datadog Agent Source Documentation](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/)

In this lesson, assume the standard Agent log collection path is used and the corresponding source is supported by the current Worker.

## 3. Planning a minimal flow

Lab objective:

> A log from the Agent passes through the Worker, gets an identifying attribute added by a processor, and appears in Datadog Logs with its original message still readable.

Target configuration:

| Item | Illustrative value |
|---|---|
| Pipeline | `lab-agent-to-datadog` |
| Source | Datadog Agent for logs |
| Worker address accessed by Agent | `opw.lab.internal:8282` |
| Processor | Edit Fields, Add field operation |
| Processor filter | `*` in the minimal lab flow |
| Added attribute | `pipeline_lab` |
| Value | `connect-v1` |
| Destination | Datadog Logs |
| Identifying message | `OPWLABCONNECT42` |

Starting with a non-destructive processor lets you verify connectivity before adding parsing, filtering, or sampling.

Do not simultaneously:

- Change the collection source.
- Add multiple schema transformation steps.
- Drop a subset of data.
- Fan out to multiple destinations.
- Change all tags and reserved fields.

When multiple variables change at once, it is very hard to tell whether events disappeared due to connectivity, filter conditions, or data transformation.

### Record state before rerouting

Before pointing the Agent through the Worker, record:

```text
Where is the Agent currently sending?
Which log types are in the lab stream?
Which Datadog organization/site is the destination?
Which Worker will receive the configuration?
What are the Worker version and configuration version?
Is any direct send path still running in parallel?
```

This helps spot duplicate data when the same event travels two paths.

## 4. Distinguishing listen addresses from connection addresses

Two addresses are frequently confused:

| Type | Example | Who uses it |
|---|---|---|
| Bind address | `0.0.0.0:8282` | Used by the Worker to open a listener in its environment |
| Connection URL | `http://opw.lab.internal:8282` | Used by the Agent to reach the Worker |

`0.0.0.0` in a bind address is not a hostname for every Agent to put in its outbound URL.

If the Worker runs in a container or Kubernetes, also consider:

```text
Port inside the Worker
Published port or service port
DNS resolvable by the Agent
Network path from the Agent to the listener
Load balancer, if any
HTTP or HTTPS scheme matching TLS configuration
```

A Worker with an active internal listener that is not yet exposed by a service or firewall still will not receive logs from an Agent on another machine.

### Source-side endpoints differ from destination-side endpoints

In the example:

```text
Agent → Worker:
opw.lab.internal:8282

Worker → Datadog:
intake endpoint for the corresponding Datadog site and configuration
```

Do not put a Datadog intake URL into the source's bind address field. Similarly, do not set the Worker's address as the Datadog Logs destination and expect data to automatically forward to the cloud.

The HTTP URL example in this lesson is for an organization-defined lab path. When deploying with TLS, use the scheme, certificates, and hostname matching your configuration; check the connector documentation instead of just changing `http` to `https`.

## 5. Creating a Datadog Agent source on the Worker

The Datadog Agent source receives logs from the Agent. With default environment variables, `DD_OP_SOURCE_DATADOG_AGENT_ADDRESS` sets the socket on which the Worker listens. [Datadog Agent Source Documentation](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/#secret-defaults)

Lab configuration description:

```text
Source type: Datadog Agent
Signal: Logs
Address identifier: SOURCE_DATADOG_AGENT_ADDRESS
Runtime value on the Worker: 0.0.0.0:8282
```

When using secret identifiers in the UI, enter the identifier name per the instructions, and do not mistakenly enter the actual value in the identifier field. The real value is supplied to the Worker through the chosen deployment method.

After installing or updating the Worker, verify:

1. The Worker starts cleanly.
2. The listener opens on the expected address and port.
3. DNS and network reachability from the Agent to the listener work.
4. The Worker received the right pipeline.
5. There are no port bind errors or source configuration errors.

An open port only proves part of the network connection. You must send logs using the right protocol and confirm the source actually receives events.

## 6. Pointing the Agent to send logs through the Worker

Illustrative Agent configuration snippet per the documentation:

```yaml
observability_pipelines_worker:
  logs:
    enabled: true
    url: "http://opw.lab.internal:8282"
```

After updating the Agent configuration, apply it using the restart or deployment procedure appropriate for your environment. [Connect the Agent to the Worker Documentation](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/#connect-the-datadog-agent-to-the-observability-pipelines-worker)

This is an excerpt for the logs path, not a complete Agent configuration file. Keep other sections according to your actual lab configuration.

Check on the Agent side:

- Have test log lines been collected from the application source?
- Was the new configuration actually loaded?
- Does the URL point to the Worker rather than an old hostname?
- If there is a load balancer, do the port and protocol match?
- Are there any connection, TLS, or authentication errors?

### Avoid re-collecting the Worker's own telemetry

For Agents running in containers, the documentation requires excluding Observability Pipelines logs from the corresponding collection path to avoid duplication, because the Worker sends its own telemetry to Datadog. Use the appropriate exclude configuration for Docker or Helm as documented. [Datadog Agent Source Documentation](https://docs.datadoghq.com/observability_pipelines/sources/datadog_agent/)

During verification, use a distinct lab message so application logs are not confused with internal Worker logs.

## 7. Adding a processor and defining expected output

Edit Fields supports adding, removing, and renaming fields. The Add field operation stores values as strings; if the field already exists, the Worker logs an error and keeps the old value. [Edit Fields Processor Documentation](https://docs.datadoghq.com/observability_pipelines/processors/edit_fields/)

Configuration for the exercise:

```text
Processor: Edit Fields
Operation: Add field
Filter: *
Field: pipeline_lab
Value: connect-v1
```

Example partial event at the Worker before processing:

```json
{
  "message": "OPWLABCONNECT42 seq=1 kind=info",
  "service": "opw-lab",
  "ddsource": "lab",
  "ddtags": ["env:lab"]
}
```

This is an event model for comprehension, not a protocol payload to send directly to the source.

Expected output after the processor:

```json
{
  "message": "OPWLABCONNECT42 seq=1 kind=info",
  "service": "opw-lab",
  "ddsource": "lab",
  "ddtags": ["env:lab"],
  "pipeline_lab": "connect-v1"
}
```

The new attribute proves the event went through the intended processing step. Finding only the message without the attribute does not prove it took the right branch; the message could have come from another send path.

### A processor filter is usually not a log-drop command

For most processors, the filter specifies which events are transformed; unmatched events continue to the next step without being processed by that processor.

Filter Processor is the specific exception: only events matching the query are forwarded, while unmatched events are dropped. [Filter Processor Documentation](https://docs.datadoghq.com/observability_pipelines/processors/filter/)

Example:

| Configuration | Unmatched event |
|---|---|
| Add field applied only to service A | Continues without the field added by that step |
| Filter Processor keeping only service A | Does not proceed further down that processing path |

Confusing these two mechanisms can cause a branch to keep sending data that was not processed as intended.

## 8. Reading schemas and queries for the exact pipeline stage

An event inside the Worker does not necessarily have the same structure as when viewed in Log Explorer.

In particular, the Datadog Agent source uses the fields `ddsource` and `ddtags`; do not substitute `source` and `tags` in Worker filters. [Observability Pipelines Logs Search Syntax Documentation](https://docs.datadoghq.com/observability_pipelines/search_syntax/logs/#ddsource-and-ddtags)

Example Worker-side filter:

```text
service:opw-lab
```

If checking a newly added attribute:

```text
pipeline_lab:connect-v1
```

Observability Pipelines queries use the attribute syntax described in that product's documentation. Cross-check your Worker version, as filter syntax has changed across versions. [Logs Search Syntax Documentation](https://docs.datadoghq.com/observability_pipelines/search_syntax/logs/)

On the Log Explorer side, a custom attribute is typically searched with Log Management syntax, such as:

```text
service:opw-lab @pipeline_lab:"connect-v1" OPWLABCONNECT42
```

Do not treat the two query bars across two products as a single place where all syntax can be copy-pasted back and forth.

### When adding Parse JSON

Suppose the original message is a JSON string:

```json
{
  "message": "{\"event_name\":\"checkout_completed\",\"duration_ms\":120}"
}
```

Parse JSON on the `message` field turns that content into an object located at the `message` field itself, rather than automatically flattening all attributes to the root. [Parse JSON Processor Documentation](https://docs.datadoghq.com/observability_pipelines/processors/parse_json/)

Structural output:

```json
{
  "message": {
    "event_name": "checkout_completed",
    "duration_ms": 120
  }
}
```

A subsequent processor must reference the exact path, such as `message.event_name`, or have an explicitly designed field-moving step.

If you want the final message to be a readable string, design the subsequent step accordingly. Do not add a parser and assume every downstream destination and pipeline accepts the same usage of the `message` field.

## 9. Processor order is part of the contract

Processors execute in order; later steps receive the output of earlier steps. [Processors Documentation](https://docs.datadoghq.com/observability_pipelines/processors/)

Example:

```text
JSON string in message
    → Parse JSON
    → read message.event_name
    → rename or add needed fields
    → send to destination
```

If you filter on `message.event_name` before parsing, that field may not exist yet. If you delete a field first and later rely on it to select a branch, the downstream decision also changes.

When adding each processor, determine:

| Question | Example |
|---|---|
| Which fields does it need? | `message.event_name` |
| Do those fields already exist at this step? | Only after Parse JSON |
| Which data types does it change? | `message` from string to object |
| Can it reduce event count? | Filter, sampling, or reduce depending on configuration |
| Can it increase event count? | Depends on processor and design |
| Does the destination need old fields? | Needs `message` or metadata for reading and routing |

For the first lab flow, use only Add field to reduce the number of assumptions to test. After confirming connectivity, add steps one by one and update the expected output.

## 10. Choosing a destination by purpose, not just system name

The Datadog Logs destination sends processed logs into Datadog Log Management. Cross-check the organization, site, and Worker deployment configuration to know where data is going. [Datadog Logs Destination Documentation](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_logs/)

In the lab, pick one organization and one defined delivery path. There is no need to expand to multiple organizations yet.

Some options have similar names but different purposes:

| Goal | Connector to examine |
|---|---|
| Send logs into Log Management | Datadog Logs |
| Send data to a Kafka system | Kafka destination |
| Write files in standard formats to S3 | Amazon S3 destination |
| Create archives in reusable Datadog format | Datadog Archives destination |

The Datadog Archives destination provides an archive format that can be rehydrated; the Amazon S3 destination serves formats like JSON or Parquet. Do not assume any object in S3 automatically becomes a Datadog archive that can be searched or rehydrated. [Datadog Archives Destination Documentation](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_archives/)

### Check processing downstream of the destination

Logs arriving in Datadog can still undergo pipelines, index filters, exclusions, and query policies there.

Therefore:

```text
Worker sent it
≠
Everyone can find the log in every index
```

When the organization has tags or behaviors specific to Agent versus Observability Pipelines paths, review the destination documentation and Log Management configurations before rerouting. Do not check only the source and ignore post-intake steps.

## 11. Providing identifiers and configuration values in the right place

A pipeline typically has two configuration groups:

| Group | Examples | Where to check |
|---|---|---|
| Pipeline definition | Source, processor, destination, filter | Pipeline UI, API, or Terraform |
| Worker runtime configuration | Pipeline ID, site, credentials, endpoint values | Worker deployment environment and secrets mechanism |

The Worker needs the right pipeline identifier and site; installation instructions also require an API key meeting Remote Configuration requirements. [Install the Worker Documentation](https://docs.datadoghq.com/observability_pipelines/configuration/install_the_worker/)

Do not copy an install command from another pipeline and only change the display name. The Pipeline ID determines which configuration the Worker binds to.

### Secret identifier vs. actual value

Example:

```text
Identifier entered during configuration:
SOURCE_DATADOG_AGENT_ADDRESS

Corresponding default environment variable:
DD_OP_SOURCE_DATADOG_AGENT_ADDRESS

Lab value of the variable:
0.0.0.0:8282
```

Secrets management lets the Worker retrieve values from a supported solution. If you choose environment variables with custom identifiers, the documentation describes the corresponding naming rules for the Worker. [Secrets Management Documentation](https://docs.datadoghq.com/observability_pipelines/configuration/secrets_management/)

Some endpoints are not secrets yet are still supplied via the same reference mechanism. Read the meaning of each UI field rather than guessing from the words "address" or "secret".

If you have multiple sources or destinations of the same type needing different values, use distinct identifiers as documented. A single default variable cannot simultaneously represent two different endpoints.

Never put real API keys or passwords in exercise documents, log messages, or handover screenshots.

## 12. Building and deploying the lab flow in the UI

Datadog supports configuring pipelines via UI, API, or Terraform. This lab uses the UI to make the data path easy to observe. [Set Up Pipelines Documentation](https://docs.datadoghq.com/observability_pipelines/configuration/set_up_pipelines/)

Recommended sequence:

1. Create a logs pipeline in the lab environment.
2. Select the Datadog Agent source.
3. Define the listener and the mechanism providing the value at Worker runtime.
4. Add Edit Fields in the processors group.
5. Use filter `*` and add `pipeline_lab=connect-v1`.
6. Select the Datadog Logs destination.
7. Verify connections from source through processor to destination.
8. Complete the Worker installation suitable for your platform.
9. Verify the Worker is running the right pipeline and configuration.
10. Point one lab Agent to the Worker URL.
11. Generate test events and verify results.

The configuration shown on the canvas and the running configuration should be reconciled via deployment status or appropriate version info.

If using the API or Terraform later, start from the current schema or a configuration exported from the product. Do not assume an older version's YAML example is still a valid configuration format for the current flow.

### When changing endpoints or secrets

Changing source or destination environment values may require updating the Worker directly. Pipeline update documentation notes that changes to corresponding sources, destinations, or secrets require restarting the Worker to take effect. [Update Existing Pipelines Documentation](https://docs.datadoghq.com/observability_pipelines/configuration/update_existing_pipelines/)

Therefore, after changing an endpoint, check both the deployed value and the Worker's status after applying. Clicking save on a UI field does not prove the running process is already using the new endpoint.

## 13. Verifying with an identifiable set of events

Generate a few test log lines through the source the Agent is collecting from:

```text
OPWLABCONNECT42 seq=1 kind=info
OPWLABCONNECT42 seq=2 kind=warning
OPWLABCONNECT42 seq=3 kind=error
```

These are test contents, not data-sending commands. Use the application's lab log source to emit each line and confirm the Agent read it.

At the Datadog destination, search within a window close to the test time:

```text
service:opw-lab OPWLABCONNECT42
```

Then check the attribute:

```text
service:opw-lab @pipeline_lab:"connect-v1" OPWLABCONNECT42
```

Observation targets:

| Check | Meaning |
|---|---|
| Test message appears | Expected data reached the destination |
| `pipeline_lab` is accurate | Evidence the Add field step took effect |
| `service` remains accurate | Investigative metadata was preserved as intended |
| Expected `seq` values present | No obvious drops in the test set |
| No unexpected duplicate `seq` | No signs of duplication in the test scope |
| Reasonable timestamps and time range | Not confusing old data or another window |

If the source or processor group is receiving other data, total event counts on components may exceed three. Use markers to distinguish the test set rather than expecting every pipeline-wide counter to equal the number of lines just generated.

### Checking stops along the path

```text
Application wrote
    → Agent read
    → Worker source received event
    → Processor handled matching event
    → Destination sent event
    → Destination stored or made event searchable
```

Confirming a single point does not prove all subsequent points completed.

## 14. Using component telemetry to narrow down issues

Metrics such as `pipelines.component_received_events_total` and `pipelines.component_sent_events_total` show events entering and leaving components. They can be broken down by pipeline, Worker, and component as appropriate. [Pipelines Usage Metrics Documentation](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

The documentation notes that metrics ending in `_total` report interval counts rather than monotonically increasing raw counters. Check metadata and metric types before manually applying derivatives or rates. [Pipelines Usage Metrics Documentation](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

Narrowing-down examples:

| Observation | Next investigation direction |
|---|---|
| Source receives no events | Agent, DNS, listener, port, protocol |
| Source receives, but processor has no effect | Filter, field location, ordering, or undeployed configuration |
| Processor outputs, but destination reports errors | Target endpoint, permissions, authentication, quotas |
| Destination sends, but Explorer shows nothing | Site/organization, time range, schema, index, and query permissions |
| Receiving more than expected | Parallel send paths, replays, branches, or collection loops |
| Buffer growing, slow sends | Processing capacity, destination errors, or backpressure to inspect |

Event counts at each point do not have to be equal in every pipeline. Filters, sampling, reduce, fan-out, and other processors can change counts by design.

With a lab Add field flow that is not intended to drop or multiply events, significant discrepancies are a signal to investigate, not proof of a single cause by themselves.

## 15. Expanding into multiple branches while keeping clarity

Once the minimal flow works, additional destinations or processors can be added as needed.

Example design:

```mermaid
flowchart LR
    S["Lab source"] --> A["Operational branch: required processing"]
    S --> B["Storage branch: required processing"]
    A --> D["Datadog Logs"]
    B --> E["Selected storage destination"]
```

Before configuring, answer:

- Which events go to each branch?
- Is the same event allowed to go to both?
- Do processors in one branch affect the output of the other branch in actual topology?
- Which data must be processed before reaching each destination?
- When one destination slows down, where are buffer behavior and errors observed?
- Does verification counting account for deliveries across branches?

Do not use a fan-out diagram as proof that filters automatically form non-overlapping sets.

### Disabling processors does not stop a destination

Configuration documentation states that disabling related processors does not automatically disable a destination; the Worker can still continue sending to that destination. To stop a delivery path, you must adjust the destination or corresponding configuration path in a supported way. [Set Up Pipelines Documentation](https://docs.datadoghq.com/observability_pipelines/configuration/set_up_pipelines/)

This is especially important when a processing step is a mandatory precondition before data leaves a branch.

After each change, create a new test marker or test run to separate pre- and post-deployment data.

## 16. Exercises and handover record

### Exercise A — minimal flow

Design and verify:

```text
Datadog Agent source
→ Add field pipeline_lab=connect-v1
→ Datadog Logs destination
```

Items to submit:

1. Worker name and version in use.
2. Source, listener, and URL accessed by the Agent.
3. Processor, filter, and added field.
4. Destination and target organization/site.
5. Test event marker.
6. Evidence the event reached the destination with the processed attribute.
7. Any observed errors or remaining limitations.

Do not record real secret values in the handover record.

### Exercise B — unmatched filter

Change the Add field filter to a different service not in the test set. Is it reasonable for events to still arrive at the destination without the new field?

It can be reasonable given processor semantics: unmatched events skip the field-addition step and continue. Verify the exact processor type rather than assuming events were dropped just because they were not transformed.

### Exercise C — parser and paths

Add Parse JSON for a message containing `event_name`, then a later step looks for `event_name` at the root. Why might it fail to match?

The parsed result is placed inside the parsed field, so you need to inspect `message.event_name` or design an appropriate field-moving step.

### Exercise D — choosing the right storage destination

An S3 bucket contains JSON written by the pipeline. Can it be assumed usable as a Datadog archive for rehydration?

No. You must verify the appropriate format, connector, and archive configuration; the storage service name alone does not guarantee compatibility with Datadog Archives.

### Self-check questions

1. What do sources, processors, and destinations agree on regarding data?
2. Why is using HTTP on both sides not enough to prove two components are compatible?
3. How does a bind address differ from the URL an Agent connects to?
4. Why must the Worker be bound to the right pipeline ID?
5. How does a secret identifier differ from its actual value?
6. How does an Add field filter differ from Filter Processor?
7. Why must queries inside the Worker be based on the schema at that stage?
8. After Parse JSON, where do child fields live?
9. Why is successful destination delivery not enough for everyone to find logs in Explorer?
10. Does disabling processors stop outbound delivery to a destination?
11. How do test markers and component telemetry complement each other?
12. When adding branches, how must event-count reconciliation change?

You have mastered this topic when you can select the right supported connectors, explain each contract along the data path, and verify that an event was processed and delivered to the right destination.