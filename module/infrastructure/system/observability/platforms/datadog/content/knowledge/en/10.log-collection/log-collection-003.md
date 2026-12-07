# Assigning Service, Source, Status, Host, and Tags to Logs

A log with complete content is still hard to investigate if assigned the wrong service, source technology, or host. Conversely, attaching many labels without distinguishing their roles creates confusing filters and breaks links across logs, metrics, and traces.

This lesson explains how to design log context, configure service/source/tags at collection time, normalize status, and verify host assignment. Examples use the `checkout-api` service in a lab environment; replace paths and names to match your real system.

## 1. Five types of information to distinguish

| Field | Question it answers | Example values |
|---|---|---|
| `service` | Which application or service generated the event? | `checkout-api` |
| `source` | Which technology or integration did the log come from? | `nginx`, `postgresql`, `checkout` |
| `status` | What is the log's severity level? | `info`, `warning`, `error` |
| `host` | Which origin host is associated with the event? | Hostname recognized by the Agent and infrastructure |
| Tags | Which environment, version, team, or region does the log belong to? | `env:lab`, `team:commerce` |

Datadog provides dedicated handling for reserved attributes such as service, source, status, and host. They are not merely arbitrary strings inside the message. These fields power search experience, signal correlation, and log processing. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/).

A useful categorization:

- **Service identity:** service, env, and version.
- **Collection context:** source, host, and container metadata.
- **Event payload:** message, status, error code, operation path.
- **Shared analytical dimensions:** team, region, component, and governed tags.

Do not cram every piece of information into one field. For instance, `checkout-api-prod-v2-host17` is a service name that makes comparing versions or environments difficult.

## 2. Service is application identity; source is origin technology

One service can emit multiple types of logs. For example:

| Log | service | source |
|---|---|---|
| Checkout application logs | `checkout-api` | `checkout` or a source matching the formatter/integration |
| NGINX access logs serving checkout | `checkout-edge` per team service model | `nginx` |
| PostgreSQL logs | Agreed database service name | `postgresql` |

`service` does not have to match `source`. `source` helps select built-in pipelines and appropriate parsers; when using an existing integration, pick that integration's exact source name.

Do not assign `source:nginx` to arbitrary business JSON logs just to trigger a built-in pipeline. That pipeline may not understand the format, or it may process attributes based on assumptions that do not fit your application.

For custom sources, choose a stable name like `checkout` and design a corresponding pipeline if needed. JSON can still be parsed automatically; a custom source name does not automatically create a domain-specific parser.

`service` must match APM when referring to the same application. Having `checkout-api` in traces but `checkout_api_prod` in logs makes jumping from symptoms to related logs difficult. Use the `env` tag to distinguish production rather than appending environment names inconsistently to `service`.

## 3. Assign ownership for setting each field

A log can receive context from multiple layers. Documenting which layer holds primary responsibility reduces conflicts.

| Information | Typical source | What to verify |
|---|---|---|
| service | Collection config, Unified Service Tagging, or remapped content | Does the final value match the real service? |
| source | Log config or corresponding metadata | Does it match the technology and intended pipeline? |
| status | Severity field in the log, parsing, and Status Remapper | Does the official field match source severity? |
| host | Agent, forwarder, or JSON preprocessing by design | Is an intermediary or target host accidentally assigned? |
| env/version | Deployment config or workload tags | Is there one consistent value per event? |
| team/region/component | Source config or extracted metadata | Is it scoped properly without conflicting with inherited tags? |

The Agent, preprocessing, and pipelines do not follow a naive "last value written always wins" rule. Each field type and processor has its own behavior.

Design one authoritative source for each identity field, then verify the official values after processing. When multiple declaration points must be maintained, keep them aligned through deployment config rather than relying on incidental ordering.

## 4. Host file collection example

Assume the application writes single-line JSON to `/var/log/checkout/app.log`, the Agent connects to the right Datadog site, and the service account has read access to the file.

In the main Agent configuration, enable log collection if not already enabled:

```yaml
logs_enabled: true
```

In a log source configuration, such as inside `conf.d/checkout.d/`, use a `conf.yaml` file with:

```yaml
logs:
  - type: file
    path: /var/log/checkout/app.log
    service: checkout-api
    source: checkout
    tags:
      - env:lab
      - version:1.4.0
      - team:commerce
      - component:api
```

After making changes, apply the configuration per your environment's Agent management workflow and check `datadog-agent status` to confirm the log source is being tailed. Each log line must end with a newline for the Agent to ship it. [Host Agent Log Collection](https://docs.datadoghq.com/agent/logs/).

This example sets `env` at the log source so its scope is explicit. If a host runs both lab and production workloads, setting `env:lab` globally on the host can mislabel unrelated data.

Do not add `status: error` to the entire source configuration simply because you want to capture errors. A single file may contain info, warning, and error logs; severity should be determined per event.

Likewise, do not use a plain `host:...` tag to manually override the official host identity. Check the host resolution mechanism used by the Agent or preprocessing.

## 5. Design JSON logs for unambiguous context

A test error event might look like:

```json
{"message":"Payment provider timed out","status":"error","event":"payment_timeout","lab_run":"log-context-01","http":{"method":"POST","route":"/checkout","status_code":504},"upstream":{"host":"payments.internal"}}
```

A normal event:

```json
{"message":"Checkout request accepted","status":"info","event":"checkout_accepted","lab_run":"log-context-01","http":{"method":"POST","route":"/checkout","status_code":202}}
```

This example omits `service` and `host` in the JSON because those two fields are owned by the collection configuration. Omitting them here avoids conflicts; if the application manages them instead, establish an explicit contract.

`upstream.host` represents the target host of the payment provider call. It is distinct from the origin host generating the log. This distinction matters when investigating network failures: the called host must not be assigned as the machine running checkout.

The `lab_run` attribute locates the right test batch. It is an event attribute and does not need to become a global tag.

Never hardcode a historical timestamp and forget to update it during tests. If the source emits a timestamp, ensure format, timezone, and date mapping are accurate; timing errors can make you search the wrong window even when all context fields are valid.

## 6. JSON preprocessing and pipelines have different roles

JSON logs are parsed automatically by Datadog. Before pipelines run, preprocessing handles reserved attributes as configured, including service, status, host, timestamp, and message.

Matching pipelines then apply processors to extract, normalize, or remap fields. The fact that an attribute was parsed does not guarantee it has become the official field used by reserved-attribute searches and UI views. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Suppose a legacy application emits:

```json
{"message":"Checkout queue is growing","app_name":"checkout-api","severity_text":"WARN","lab_run":"log-context-02"}
```

Both `app_name` and `severity_text` are searchable as custom attributes. To promote them to official service and status, appropriate mappings are needed:

| Source attribute | Value | Desired target field |
|---|---|---|
| `app_name` | `checkout-api` | official service |
| `severity_text` | `WARN` | official status `warning` |

For sources with custom formats, choosing between updating the application formatter and adding pipeline remapping depends on ownership. Fixing it in the application gives downstream destinations a stable schema too; pipelines help support sources that cannot yet be modified.

Intake pipeline changes primarily affect new logs passing through processing. Searching old logs does not prove a new mapping took effect. Emit a new batch with a different `lab_run` to verify.

## 7. Status means severity, not HTTP status code

Common values for official status include debug, info, notice, warning, error, critical, alert, and emerg; some flows also map an OK status accordingly.

`status:error` in Log Explorer indicates severity. `http.status_code:500` describes an HTTP outcome. Never put the number 500 directly into the severity field and expect every processor to interpret it as error.

The Log Status Remapper applies its own severity rules, including Syslog numeric codes 0 through 7 and certain strings. `WARN` can map to warning and `ERROR` to error. Arbitrary values outside that contract may be interpreted unexpectedly. [Log Status Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_status_remapper/).

For the `severity_text` field, an illustrative processor is:

```json
{
  "type": "status-remapper",
  "name": "Use application severity",
  "is_enabled": true,
  "sources": ["severity_text"]
}
```

This is a processor definition payload, not configuration to paste into the Agent's `logs:` section.

If you need to derive severity from HTTP codes, build an explicit mapping—such as creating a category by status-code group and applying a Status Remapper. That rule should reflect the log type's purpose; an expected client HTTP error and a system exception may warrant different severities. [Remap Custom Severity Values](https://docs.datadoghq.com/logs/guide/remap-custom-severity-to-official-log-status/).

A message containing the word ERROR whose official status remains info is a typical sign to inspect parsing and remapping. Text search is no substitute for severity normalization. [Logs Show Info Status for Warnings or Errors](https://docs.datadoghq.com/logs/guide/logs-show-info-status-for-warnings-or-errors/).

## 8. Service Remapper and processing order

If service sits in `app_name`, a Service Remapper can promote that attribute to official service:

```json
{
  "type": "service-remapper",
  "name": "Use application service name",
  "is_enabled": true,
  "sources": ["app_name"]
}
```

Before adding a processor, ensure the attribute already exists at that step. For text logs, parse it into an attribute first; for JSON, confirm the exact path and value type.

Service Remapper does not follow a "last processor wins" assumption. Its documentation notes that only the first matching remapper in execution order takes effect. [Service Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/service_remapper/).

Similarly, Status Remapper follows a first-applied-processor rule. A team's custom pipeline may fail to change the outcome if an earlier remapper already processed the same log.

To investigate, trace a sample log step by step:

1. Does the log match the pipeline filter?
2. Has the source attribute been parsed?
3. Did an earlier processor assign service or status?
4. What is the official value after processing?
5. Does a new batch of logs follow the current configuration?

Keep pipeline filters narrow enough to avoid remapping services for unrelated applications.

## 9. Host must reflect the true origin

The Agent normally sets the log's host automatically, and Datadog can attach corresponding host tags. Assigning the wrong host loses infrastructure context or associates logs with the wrong machine.

A risky example:

```json
{"message":"Upstream connection failed","host":"payments.internal","status":"error"}
```

If `host` here actually names the target machine of the request, JSON preprocessing may mistake it for the log's origin host. JSON keys such as `host`, `hostname`, or `syslog.hostname` can override the hostname detected by the Agent per preprocessing configuration. [Container Log Collection Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/log-collection/).

Make the schema unambiguous:

```json
{"message":"Upstream connection failed","upstream":{"host":"payments.internal"},"status":"error"}
```

Do not use Service Remapper or an arbitrary tag as a workaround for host preprocessing. For JSON, promoting an attribute to official host must be verified in the corresponding preprocessing configuration.

In Kubernetes, container, pod, and node names are distinct identities. Logs typically carry the official host assigned by the Agent alongside pod/container metadata tags; do not force container names into the host field.

With an intermediate collector, determine whether logs carry the original emitter's identity or only the collector machine's identity. This design must stay consistent with how host metrics are identified if accurate correlation is desired.

## 10. Tags for environment and shared analysis

A small, clear tag set is usually more useful than many ad-hoc labels:

| Tag | Role | Example |
|---|---|---|
| env | Distinguishes environments | `lab`, `staging`, `prod` |
| version | Application version | `1.4.0`, agreed commit or release ID |
| team | Owning team | `commerce` |
| region | Deployment region | `ap-southeast-1` |
| component | Component role | `api`, `worker` |

Unified Service Tagging uses env, service, and version to connect logs, metrics, and traces. Application version should be kept distinct from other versions such as Agent or runtime versions. Inspect actual values and tag sources rather than guessing from key names. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Never turn order IDs, request IDs, or free-form messages into shared tags on a log source. Per-event values belong in governed JSON attributes. You do not need to create a facet simply to search an attribute during basic investigation.

Tags and attributes can coexist, though their query syntax differs. For example, `env:lab` searches the `env` tag, whereas `@lab_run:log-context-01` searches the `lab_run` attribute.

If a log carries two `env` values due to conflicting global and workload tags, a production filter might pull in an event that does not belong to production. Fix value ownership in deployment configuration rather than hoping one value silently overrides another.

## 11. Container and Kubernetes examples

For Docker, log configuration can be supplied via application container labels. Example Compose snippet:

```yaml
services:
  checkout-api:
    image: registry.example.com/checkout-api:1.4.0
    labels:
      com.datadoghq.tags.env: "lab"
      com.datadoghq.tags.service: "checkout-api"
      com.datadoghq.tags.version: "1.4.0"
      com.datadoghq.ad.logs: '[{"source":"checkout","service":"checkout-api"}]'
```

This is application metadata, not a complete Agent setup. The Agent still needs log collection enabled, container discovery active, and access to stdout/stderr or files per the chosen model. [Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

For Kubernetes, place labels and annotations in the workload's Pod template. Metadata snippet example:

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: "lab"
        tags.datadoghq.com/service: "checkout-api"
        tags.datadoghq.com/version: "1.4.0"
      annotations:
        ad.datadoghq.com/checkout-api.logs: >-
          [{"source":"checkout","service":"checkout-api"}]
```

`checkout-api` in the annotation key must match the target container name. For full Unified Service Tagging, apply the corresponding labels to both the parent workload and Pod template per deployment docs.

If `collect_all` is enabled without explicit identity settings, service/source may default to the short image name. That is convenient to get started, though it might not match the service name in APM. Verify the final values after deployment. [Kubernetes Log Collection](https://docs.datadoghq.com/containers/kubernetes/log/).

Do not copy application labels onto the Agent's own metadata and expect them to represent individual applications. Metadata belongs on the workload itself or the source config read by the Agent.

## 12. Verify via search and a new log

After emitting two sample events, search the test batch by its unique attribute first:

```text
@lab_run:log-context-01
```

Then add conditions step by step:

```text
service:checkout-api env:lab @lab_run:log-context-01
```

```text
service:checkout-api source:checkout status:error @lab_run:log-context-01
```

With the HTTP code:

```text
service:checkout-api @http.status_code:504 @lab_run:log-context-01
```

Reserved attributes like service, source, status, and host do not need the `@` prefix; custom attributes use attribute search syntax. You do not need to create facets for every new attribute just to perform basic searches. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Open the log details and verify:

| What to prove | Evidence |
|---|---|
| Right service | Official service is `checkout-api` |
| Right source | Source matches configuration and format |
| Right status | Timeout event has severity `error` |
| Right host | Origin host matches expected machine/node |
| Right tags | `env`, `version`, and `team` have accurate, non-conflicting values |
| No target-host confusion | `upstream.host` is a separate attribute, not official host |
| Signal correlation possible | `env`/`service`/`version` match related telemetry |

If APM is present, also check that trace/span IDs are injected properly by the application and that trace data is accessible. Sharing a service name alone is not enough to link to a specific trace.

## 13. Troubleshooting when final fields are wrong

| Symptom | Cause to check |
|---|---|
| Log appears under image-name service | Missing UST or explicit Autodiscovery log config |
| JSON has `app_name` but service unchanged | Custom attribute has not been remapped |
| Message says ERROR but status is info | Severity not parsed/remapped, or an earlier remapper already ran |
| HTTP 500 does not become error | HTTP code not mapped to severity per design |
| Log attached to target host | JSON `host`/`hostname` used as official host by preprocessing |
| Expected host tags missing | Official host does not match real host, or metadata absent |
| Unexpected duplicate `env`/`version` values | Conflicting declarations across global, log source, and workload tags |
| Pipeline changed, old logs unchanged | Inspecting data processed before the change |
| File has logs, Agent has not shipped | Read permissions, source config, newline, and tail state |
| Reserved field query returns nothing while similar JSON is visible | Field is still a custom attribute, or wrong scope/time range |

The Agent sends source, service, and host separately from regular tag lists. Filtering out a tag with the same name does not necessarily remove the corresponding reserved value. Read the exact configuration type you intend to modify. [Log Agent Tags](https://docs.datadoghq.com/agent/logs/agent_tags/).

When fixing an issue, emit a new batch with a fresh `lab_run` identifier, keeping one before sample and one after sample for comparison. Do not modify multiple layers simultaneously if your goal is to isolate which layer caused the conflict.

## 14. Practice exercise and completion criteria

In the lab, configure a file or container source and emit one info log and one error log sharing the same `lab_run`. First, supply service/source/tags solely from collection config and status from JSON.

Next, test a source with `severity_text` and `app_name`. Use pipeline preview or lab config to normalize them, then emit new logs to confirm the official fields.

Finally, simulate a JSON field containing a target machine. Compare top-level `host` against `upstream.host` in the schema and explain the impact without altering hostnames across production systems.

The exercise is complete when:

- You can locate the test batch by its custom attribute.
- Official service, source, status, and host carry their intended meanings.
- `env`/`version` tags are not mixed across workloads.
- You understand which layer provides each field.
- You have evidence from a fresh sample after configuration changes.
- You can correlate log context with metrics or traces using unified identity.

Self-check questions:

- Why does `service` not need to equal `source`?
- Which pipeline might be chosen mistakenly if `source` is wrong?
- Why is status `500` not automatically equivalent to severity `error`?
- Does a parsed `app_name` attribute automatically become official `service`?
- Why is adding a `host` tag not the right fix for host preprocessing?
- How can an upstream `host` field strip expected host tags?
- When should `env` be set globally vs. per workload?
- How do you prove a pipeline change took effect on new logs?

Log context is trustworthy when every field has a clear meaning, an authoritative owner, and verification on actual post-processed events.