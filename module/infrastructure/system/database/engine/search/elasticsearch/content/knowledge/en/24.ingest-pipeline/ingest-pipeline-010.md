# Roles of Elastic Agent, Beats, Logstash, and Applications in Data Ingestion

An Elasticsearch cluster can only search and analyze data that has been ingested properly. In real-world systems, data arrives from many sources: server logs, infrastructure metrics, network events, audit logs, and business events emitted by applications. Each source differs in format, velocity, and processing needs. Therefore, an ingestion flow usually involves several collaborating components rather than having every source write straight into Elasticsearch.

Elastic Agent, Beats, Logstash, and applications handle distinct responsibilities in that flow. Elastic Agent or Beats collect data at its origin; Logstash receives and processes data centrally; applications emit business events whose semantics they understand best; and Elasticsearch receives documents, executes configured ingest pipelines, and indexes them. Understanding these boundaries helps choose the right component, avoid duplicate processing, and pinpoint where to investigate when data goes missing.

## 1. Viewing the ingest flow as a chain of responsibility

A common flow can be depicted as follows:

```mermaid
flowchart LR
    S[Servers, containers, services, and applications] --> A[Elastic Agent or Beats]
    S --> APP[Application emitting business events]
    A -->|Send directly| ES[Elasticsearch]
    A -->|Send over network| L[Logstash]
    APP -->|Bulk API or client| ES
    APP -->|Send events| L
    L --> ES
    ES --> P[Ingest pipeline]
    P --> I[Data stream or index]
```

This diagram illustrates common choices; not every system requires every component. An Agent can send directly to Elasticsearch when collection and Elasticsearch-side processing meet requirements. Another system might place Logstash in the middle to normalize heterogeneous sources, route to multiple destinations, or buffer traffic before writes. Applications can also send events directly using an Elasticsearch client or through an intermediate tier.

Distinguish four responsibilities:

| Responsibility | Question to answer | Typical component |
|---|---|---|
| Collection | Where does the data live: files, journal, OS, or endpoints? | Elastic Agent, Beats, applications |
| Transport and buffering | How to deliver data reliably over the network and handle slow destinations? | Agent/Beats, Logstash, message brokers, or application queues |
| Transformation and routing | How should data be parsed, normalized, enriched, or routed? | Logstash and Elasticsearch ingest pipelines; some parts in Agent/Beats or applications |
| Indexing | Which data stream/index stores the document and which mapping applies? | Elasticsearch |

There is no mandatory rule that all data must pass through Logstash. Choose just enough layers to satisfy complexity, throughput, operational, and reliability requirements.

## 2. Elastic Agent: a unified agent for data collection

Elastic Agent is Elastic's unified agent process capable of collecting multiple telemetry types such as logs, metrics, and security data through integrations. Instead of installing and managing separate processes per data type, administrators can deploy one Agent per host and configure the needed integrations.

Elastic Agent is commonly managed centrally via Fleet in Kibana. Fleet distributes policies, integration configurations, and outputs to enrolled Agents. Fleet Server coordinates management and control communication with Agents; it is not Logstash and is not a default hub processing every event before reaching Elasticsearch.

There are two main deployment modes:

- **Fleet-managed:** Agents enroll into Fleet and receive policies from Kibana/Fleet Server. This is convenient when managing many hosts, needing centralized config changes, and monitoring Agent status.
- **Standalone:** Agents are configured directly via local configuration files on the host. This suits small environments, setups managed by custom deployment tools, or environments without Fleet.

The output determines where the Agent sends data. In common topologies, outputs can point to Elasticsearch or Logstash. For Fleet-managed Agents, outputs are configured in Fleet management; for standalone Agents, outputs are declared in the Agent's config file. Example minimal standalone configuration sending to Logstash:

```yaml
outputs:
  default:
    type: logstash
    hosts: ["logstash.internal:5044"]
```

This example illustrates the output section; real production configs also depend on integrations, authentication, TLS, and the Elastic Agent version in use.

Elastic Agent fits well when you need unified deployment across data types, centralized policies, and pre-packaged integrations. Inspect each integration to see whether data is parsed in the Agent, routed through Logstash, or relies on ingest pipelines installed in Elasticsearch.

## 3. Beats: lightweight specialized shippers

Beats is a family of lightweight shippers, each focused on a specific class of data. Beats are typically deployed close to data sources to tail files, collect metrics, or monitor events and ship them to Elasticsearch or Logstash.

Common Beats include:

| Beat | Primary data | Example usage |
|---|---|---|
| Filebeat | Logs from files and supported log sources | Reading Nginx logs, Java app logs, or container logs |
| Metricbeat | OS and service metrics | CPU, memory, filesystem, server or database metrics |
| Packetbeat | Supported network traffic and transactions | Observing communication between services |
| Winlogbeat | Windows Event Logs | Collecting Windows operating system events |
| Auditbeat | Audit data and system activity | Monitoring file changes or user activity per config |
| Heartbeat | Endpoint availability checks | Monitoring HTTP, TCP, or ICMP endpoints |

Example Filebeat reading logs from a directory and sending to Logstash:

```yaml
filebeat.inputs:
  - type: filestream
    id: orders-api-logs
    paths:
      - /var/log/orders/*.log

output.logstash:
  hosts: ["logstash.internal:5044"]
```

When sending directly to Elasticsearch, the output configuration uses `output.elasticsearch` instead of `output.logstash`. Filebeat also offers processors to transform certain fields right at the source. Some Beats modules provide collection configs and associated pipelines, reducing manual parsing work; deploy the corresponding setup assets so the pipelines exist in Elasticsearch.

Elastic Agent and Beats overlap in functionality. For new deployments requiring centralized management of multiple integrations, evaluate Elastic Agent first. Beats remains useful when existing systems run steadily on Beats configs, require a specialized shipper, or depend on existing modules and workflows. Avoid running two agents collecting from the same source unintentionally, as that creates duplicate events and increases storage costs.

## 4. Logstash: centralized processing and routing tier

Logstash is a server-side data processing pipeline. A Logstash pipeline has three main sections:

- **Input:** receives data from Beats, TCP, HTTP, Kafka, files, or other input plugins.
- **Filter:** parses, casts types, normalizes timestamps, enriches, and removes unnecessary fields.
- **Output:** sends data to Elasticsearch, message brokers, object storage, or other plugin-supported destinations.

The example below receives events from Beats, normalizes a timestamp field, and sends to Elasticsearch through an ingest pipeline named `orders-normalize`:

```ruby
input {
  beats {
    port => 5044
  }
}

filter {
  if [event][dataset] == "orders.api" {
    date {
      match => ["timestamp", "ISO8601"]
      target => "@timestamp"
    }
    mutate {
      add_field => { "service.environment" => "production" }
    }
  }
}

output {
  elasticsearch {
    hosts => ["https://elasticsearch.internal:9200"]
    index => "orders-%{+YYYY.MM.dd}"
    pipeline => "orders-normalize"
  }
}
```

This example only illustrates input/filter/output structure. Real environments must configure authentication, CA/TLS, index or data stream policies, and proper error handling. The pipeline name in the output must exist in Elasticsearch; otherwise, write operations can fail.

Logstash is helpful when you need one or more of the following capabilities:

- Combining data from multiple protocols or heterogeneous sources.
- Using rich filters to parse varied logs, enrich data, or normalize prior to writing.
- Routing events conditionally to multiple indices, data streams, or destination systems.
- Placing a middle tier to decouple producer emission rates from Elasticsearch ingestion rates.
- Managing pipelines centrally and scaling processing capacity independently of the Elasticsearch cluster.

Logstash carries its own operational overhead: JVM resource allocation, plugin management, configuration management, and queue monitoring. Persistent Queues can buffer events on disk to improve fault tolerance during brief Logstash or destination outages. Dead Letter Queues (DLQs) can retain certain unprocessable events under supported conditions, though they do not replace error monitoring and retry design.

## 5. Applications: emitting business events with domain semantics

Applications are usually the best data source for events only they fully understand, such as `order.created`, `payment.failed`, `shipment.dispatched`, or `user.signed_in`. An application knows when an event occurred, which entities are involved, and what business attributes mean. It can send events using an Elasticsearch client or the REST API.

For low volume, single-document index requests may suffice. For high volume, use the Bulk API to send multiple documents per request, reducing network overhead and improving efficiency. Example writing an event to a pre-created data stream:

```http
POST /logs-orders-prod/_bulk
{ "create": {} }
{ "@timestamp": "2026-11-29T10:00:00Z", "service": { "name": "orders-api" }, "event": { "dataset": "orders.api" }, "message": "Order accepted", "order": { "id": "ord-7842" } }
```

Data streams require a matching index template and a `date`-mapped `@timestamp` field. When writing to a data stream, the Bulk API uses the `create` action. For regular indices, use actions matching your document write and update requirements.

Applications must inspect Bulk results per item. A Bulk request can succeed at the HTTP level while individual items inside fail. For transient errors like overload or rejections, applications should perform bounded retries with backoff; mapping errors or invalid data must be captured to fix the data or schema rather than retried endlessly. If events must not be lost during Elasticsearch outages, consider a transactional outbox, message broker, or durable queue instead of holding events only in application process memory.

Avoid making every user-facing business request wait on an Elasticsearch write if search latency is not required to complete the business operation. An asynchronous model generally keeps applications more resilient to the instantaneous state of the search cluster.

## 6. Dividing processing across Agent/Beats, Logstash, and ingest pipelines

Elasticsearch ingest pipelines run while ingesting documents, before indexing. Pipelines consist of processors such as `set`, `rename`, `remove`, `date`, `grok`, `geoip`, and many others. Pipelines fit final normalization near storage, especially when multiple producers need to share a single rule set.

Responsibilities can be divided as follows:

| Processing tier | Place here | Avoid placing here when |
|---|---|---|
| Elastic Agent/Beats | Collection, simple filtering, source metadata tagging, and common format parsing | Complex transformation logic shared across many producers or managed centrally across systems |
| Logstash | Complex parsing, multi-source merging, enrichment, conditional routing, and protocol conversion | Only a few simple normalization steps are needed that ingest pipelines already handle |
| Elasticsearch ingest pipeline | Final normalization, shared field parsing, ingest metadata tagging, and pre-index rule enforcement | Orchestrating multi-destination flows or calling external services unsupported by processors |
| Application | Emitting business events, defining field semantics, and validating business rules | Trying to turn the application into a generic infrastructure log/metric collector |

Example creating an event normalization pipeline:

```http
PUT _ingest/pipeline/orders-normalize
{
  "description": "Normalize events from the orders service",
  "processors": [
    {
      "set": {
        "field": "event.ingested",
        "value": "{{{_ingest.timestamp}}}"
      }
    },
    {
      "date": {
        "field": "event.created",
        "target_field": "@timestamp",
        "formats": ["ISO8601"],
        "if": "ctx.event != null && ctx.event.created != null"
      }
    },
    {
      "set": {
        "field": "service.name",
        "value": "orders-api",
        "override": false
      }
    }
  ]
}
```

Before applying the pipeline to real data, simulate it using `_simulate`:

```http
POST _ingest/pipeline/orders-normalize/_simulate
{
  "docs": [
    {
      "_source": {
        "event": {
          "created": "2026-11-29T10:00:00Z"
        },
        "message": "Order accepted"
      }
    }
  ]
}
```

Pipelines can be selected per request via the `pipeline` parameter, set as `index.default_pipeline` in index settings, or configured in Logstash's output. `index.default_pipeline` runs when the request does not specify another pipeline. If the index defines `index.final_pipeline`, the final pipeline runs after the pipeline selected for the request. Therefore, when investigating how a document was transformed, check request-level pipelines, default pipelines, and final pipelines.

You can attach a default pipeline to a group of indices via an index template:

```http
PUT _index_template/orders-logs-template
{
  "index_patterns": ["logs-orders-*"] ,
  "data_stream": {},
  "template": {
    "settings": {
      "index.default_pipeline": "orders-normalize"
    },
    "mappings": {
      "properties": {
        "@timestamp": { "type": "date" }
      }
    }
  }
}
```

This template illustrates attaching a default pipeline to matching data streams. In real systems, add mappings for business fields, check template precedence across overlapping patterns, and ensure pipelines exist before producers send data.

Crucially, avoid parsing the same field across multiple tiers. For instance, if Filebeat has already turned a time string into `@timestamp`, Logstash and ingest pipelines should not reinterpret that field again unless explicitly required. Every transformation step should have a clear owner, defined inputs, and defined outputs for easy testing and tracing.

## 7. Choosing components by scenario

| Scenario | Deployment approach to consider | Reason |
|---|---|---|
| Collecting logs, metrics, and security data across many hosts with centralized policies | Elastic Agent + Fleet | Single agent and centralized management across integrations |
| Systems running steadily on Filebeat/Metricbeat | Keep Beats or plan a controlled migration | Avoid sweeping changes when current configs already meet requirements |
| Logs in diverse formats needing parsing and conditional routing | Beats/Agent → Logstash → Elasticsearch | Logstash provides flexible filters and outputs |
| Application emitting well-defined domain events at moderate volume | Application → Elasticsearch Bulk API → ingest pipeline | Fewer tiers, application controls event semantics |
| Events needing durable buffering, multiple consumers, or multiple destinations | Application/Agent → message broker → Logstash or consumer → Elasticsearch | Decouples producers and consumers, enabling replay and independent scaling |
| Only normalizing a few fields before indexing | Producer → Elasticsearch ingest pipeline | Keeps shared normalization logic right at indexing |

Example architectures:

**Host telemetry collection:** Elastic Agent managed by Fleet reads logs and metrics via integrations and ships directly to Elasticsearch. Integration ingest pipelines or custom pipelines normalize events before writing to data streams.

**Centralized log processing:** Filebeat or Elastic Agent reads logs on hosts and sends them to Logstash. Logstash parses custom formats, tags environment metadata, routes by service, and forwards to Elasticsearch. Ingest pipelines handle final shared normalization steps.

**Business events:** Applications emit schema-stable events. For simple needs, the application uses the Bulk API to write directly to a data stream. When buffering, replay, or fan-out to multiple systems is required, the application writes to a broker; a consumer or Logstash forwards events to Elasticsearch.

## 8. Reliability, security, and observability

An ingest pipeline architecture must be designed for both normal operation and periods when a component slows down or loses connectivity.

- **Bounded retries:** network errors and overload responses can be transient. Use backoff, cap retry attempts, and track dropped events. With the Bulk API, check item-level errors instead of looking only at the request HTTP status.
- **Appropriate buffering:** Agent/Beats, Logstash Persistent Queues, or message brokers can absorb outages depending on architecture and configuration. Never assume in-memory queues prevent data loss if a process or server crashes abruptly.
- **Duplicate control:** retries can send the same event multiple times. Define idempotency requirements, event keys, and deduplication behavior in producers or consumers. Never assume a bare `_id` deduplicates across every data stream rollover.
- **Schema governance:** standardize field types and names across producers. A field arriving sometimes as a number and sometimes as a string causes mapping conflicts and breaks portions of batches.
- **Transport security:** enable TLS, authenticate with API keys or appropriate credentials, and grant least-privilege permissions per agent, pipeline, and application. Never grant cluster-admin rights to a process that only needs to write to one data stream.
- **Per-tier monitoring:** track Agent/Fleet health, Logstash event rates and queues, output errors, ingest pipeline statistics, bulk rejections, and Elasticsearch shard/index health. Include `service.name`, `event.dataset`, `event.id`, or correlation IDs to trace events across tiers.

## 9. Pinpointing issues when data does not appear

When an event is missing from search results, trace downstream from source to destination:

1. **Is the source emitting data?** Confirm log files exist, file read permissions are intact, endpoints are active, or the application actually emitted the event.
2. **Is the Agent/Beat collecting it?** Inspect policies, integrations, input paths, process status, and agent logs. For Fleet-managed Agents, confirm the Agent received the latest policy.
3. **Can the output connect?** Check DNS, firewalls, TLS, certificates, credentials, and write privileges. Confirm whether output targets Elasticsearch directly or Logstash.
4. **If Logstash is present, did the event pass input and filter?** Check loaded pipelines, input ports, filter conditions, queues, DLQ, and plugin error logs.
5. **Did Elasticsearch receive the request?** Inspect Bulk item errors, mapping rejections, access permissions, and cluster health. A successful request does not mean every item succeeded.
6. **Did an ingest pipeline fail or alter the document?** Run `_simulate`, verify which pipeline was specified on the request or index, and check `index.default_pipeline` and `index.final_pipeline` if configured.
7. **Are you searching the right place?** Confirm data stream/index name, namespace, `@timestamp` value, query filters, and search time window.

When deploying a new flow, test with a single representative event first, verify the post-ingest document has the expected fields and types, and then ramp up traffic. Saving a sample event at the input and output of each tier helps compare quickly whenever configurations change.
