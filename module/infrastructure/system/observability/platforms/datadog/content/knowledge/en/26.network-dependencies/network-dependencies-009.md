# Correlating Network Data with APM, Logs, and Infrastructure

When a request is slow, network data can reveal abnormal RTT or connections, APM shows which processing segment stretched out, logs explain specific errors, and infrastructure metrics describe resource state. Each source sees only one part of the system. Proper correlation turns co-rising charts into a testable hypothesis instead of blaming every delay on either the network or the application.

This lesson belongs to the **Network and Dependencies** chapter, guiding how to combine Datadog Cloud Network Monitoring (CNM), APM, logs, and infrastructure by identity, scope, and time. Service names, IDs, timelines, and figures are constructed examples. No installations, application edits, or live load tests were performed while authoring this lesson.

## 1. Define what each source answers

| Source | Primary observation target | Typical question | Important limitation |
|---|---|---|---|
| CNM | Communication between endpoints/workloads | Which flows changed, which connections are abnormal? | Does not map one-to-one with business requests |
| APM | Instrumented/captured traces and spans | Which step or dependency slowed the request? | May lack spans or retain only sampled traces |
| Logs | Events emitted by apps/platforms | Which errors, attempts, and decisions occurred? | Contents depend on logging and pipelines |
| Host/container metrics | Resources by object and time | Are CPU, memory, I/O, or limits strained? | Aggregates do not pinpoint per-request causes |
| Device/cloud telemetry | Managed devices or resources | Which network paths, interfaces, quotas, or states changed? | Scope and latency differ from app data |

The goal is not finding one screen containing everything. You need a reliable path to pivot from a symptom to the next explanatory source while preserving the exact target across every pivot.

For example, a two-second HTTP span alone does not say whether those two seconds were DNS, connect, server wait, or body read. A high CPU chart at the same minute also does not prove CPU caused those two seconds. Correlation builds context for testing; it does not finish causal proof by itself.

## 2. Distinguish ID-based linking from contextual correlation

**Request-level linking** uses context such as trace ID/span ID generated and propagated accurately. A log emitted inside an active span can carry IDs pointing back to that exact trace.

**Contextual correlation** uses service, endpoint, pod/host, time, and other dimensions. An aggregated network flow may span multiple requests, connections, or replicas. One CPU data point in a minute can likewise encompass many jobs.

Never turn the second type into a precise claim of the first type. A sidepanel listing related traces does not mean every byte or retransmit maps uniquely to one span. Inspect data scope and how the product links signals.

In reports, state confidence precisely: "this log belongs to trace X," "the flow group for the same pod and window shows anomalies," or "CPU on the host running that pod rose." All three are useful, yet carry different precision.

## 3. Prepare shared identities

Datadog Unified Service Tagging uses `env`, `service`, and `version` to create consistent context across supported telemetry types. `version` should distinguish application builds so rollout impact can be read clearly. [Datadog: Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

A self-designed profile for a test app:

```text
env: staging
service: orders-api
version: 2026.11.29.1
cluster: staging-a
namespace: commerce
pod: orders-api-demo-1
host/node: node-demo-a
```

Field names across sources do not necessarily match this profile verbatim. Logs have reserved `service`, CNM has client/server dimensions, and host metrics have host identity and separate tags. Inspect sample data and build a mapping table.

Do not expect an environment variable on an app to automatically tag router metrics or cloud databases. Tags apply only where the collector and configuration support them. Keep real resource identifiers beside logical service names to avoid linking unrelated objects that share a name.

## 4. Lock client and server scope

An outbound request involves at least two sides: the calling service and the called service/endpoint. In CNM, filter the matching pair, for example:

```text
client_service:orders-api server_service:inventory-api
```

This syntax illustrates CNM search, not a universal query for Logs Explorer or metric monitors. When switching sources, translate filter intent into the target source's actual fields.

Include account/region/cluster when disambiguation is needed. An `inventory-api` in staging is not the production instance sharing that name. A pod's IP can change across its lifecycle; historical IPs must be matched against metadata from the incident timeframe.

For the destination side, a client span's host typically attaches to where the caller runs, not proof of the remote database or server host. Identify remote endpoints using appropriate attributes and collected metadata, avoiding assigning client resources to the server merely because both appear in the same panel.

## 5. Synchronize time before comparing charts

Choose an absolute window, noting timezone and incident timestamps. Verify log timestamps are parsed/remapped accurately. If displayed timestamps reflect intake time instead of event time, logs can appear later than the actual request. [Datadog: Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/).

Clock skew across hosts can also make event ordering look nonsensical. Never subtract client timestamp from server timestamp to compute one-way latency without verified clock synchronization. Prefer durations measured within a single scope.

CNM, APM, logs, and cloud metrics have differing granularities and ingestion latencies. A brief spike may smooth out in wide buckets, while cloud metrics may backfill retroactively. [Datadog: Cloud Metric Delay](https://docs.datadoghq.com/integrations/guide/cloud-metric-delay/).

When investigating alerts, save both what was visible during the alert and historical data that settled afterward. A chart looking normal when reopened later does not prove the monitor had complete data when it fired.

## 6. Validate log–trace correlation with a single request

Log correlation requires real trace/span context from an appropriate tracer or instrumentation. Logs must be emitted structured or parsed into attributes Datadog uses to link. Seeing an ID inside a plain message string is insufficient if pipelines do not extract the right fields. [Datadog: Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Small validation workflow:

1. Send one identifiable lab request containing no sensitive data.
2. Locate the trace and span for the service under test.
3. Locate logs emitted in that span; check parsed IDs and `env`/`service`/`version`.
4. Pivot `log→trace` and `trace→log` using available UI links.
5. Confirm you are viewing the exact same request, not merely the same service.

Injection options and logging frameworks vary by language/tracer. Pick instructions matching the real app instead of setting one env var and assuming every logger injects context.

Traces and logs may have different retention policies. A log carrying a trace ID without a matching trace does not automatically prove an injection bug; the trace may have been dropped before ingestion or retention. Check that before altering IDs.

## 7. Do not fabricate or mutate IDs arbitrarily

JSON example showing the **target shape**, where placeholders must be populated by the tracer with real values:

```json
{
  "timestamp": "2026-11-29T03:10:00.125Z",
  "message": "outbound_call_failed",
  "service": "orders-api",
  "env": "staging",
  "version": "2026.11.29.1",
  "dd.trace_id": "<TRACE_ID_INJECTED_BY_TRACER>",
  "dd.span_id": "<SPAN_ID_INJECTED_BY_TRACER>",
  "dependency": "inventory-api",
  "stage": "connect",
  "attempt": 1,
  "elapsed_ms": 850
}
```

ID field names, formatting, and mappings must follow the Datadog/OpenTelemetry integration in use; the JSON above is not a complete injection configuration. Keep IDs as strings per library rules to avoid precision loss or wrong representations.

Do not generate a random UUID into `dd.trace_id` expecting it to link to real traces. If the app has a business request ID, keep it in a separate field and document its scope. For async work, logs need the active task's context; avoid leaking a prior request's context across reused threads or loggers.

Never add trace IDs, span IDs, or request IDs as custom metric tags. Near-unique values create high cardinality; use them to look up individual events in appropriate sources.

## 8. Start from application impact when requests fail

Scope service, endpoint, version, and time window. Check error rate, latency, and request volume from fitting sources. Then open representative traces: normal healthy, slow successful, and failed.

One long sample trace does not represent the entire system. Inspect counts, distributions, and trace retention rules; avoid grabbing one outlier and generalizing it to all requests. Also do not inspect only successful traces if timeouts leave final spans missing or unexported.

Read critical paths and span boundaries: did the root stretch due to sequential calls, one slow dependency, retries, or uninstrumented gaps? With parallel calls, summed child durations can exceed request duration; do not add them up and claim the network spent that much time.

From there, pick one specific dependency and resource group to pivot into CNM, instead of opening the entire network map and visually hunting through thousands of edges.

## 9. Pivot from traces to network data by dependency

Keep calling service, target endpoint, related host/pod, and time window consistent. In CNM, locate the matching communication pair; if the target lacks a service tag, use verified metadata/IP/domain rather than inventing a name.

The CNM sidepanel provides Flows, Logs, Traces, and Processes views to pivot between network and app/infra context. Related traces must still be checked against actual scope and available data. [Datadog: Network Analytics sidepanel](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#sidepanel).

Inspect available volume, throughput, RTT, retransmits, and connection errors. Compare slow groups against healthy groups under the same workload if possible. A service-wide chart can hide a few bad pods; drill down to pod/host to check concentration.

Seeing no network anomaly does not rule out all network problems. Coverage gaps, lack of fresh connections, overly wide buckets, or issues outside watched metrics can all hide symptoms. State evidence conservatively: "not observed in this scope," never "network is completely normal."

## 10. Start from the network when a flow is anomalous

If the initial symptom is rising RTT/retransmits or connection failures on an endpoint pair, scope client/server, host/pod, and time. Check traffic volume to see whether the anomaly coincides with demand changes.

Then open related traces to see whether the app shows latency/errors in the same scope. Without APM, use collected logs and app metrics while noting the lack of per-request context.

A dependency showing connection errors might be a stale health check, background task, or lingering retry after business traffic shifted elsewhere. Confirm it lies on the active impact path before prioritizing it as a user-facing incident.

When multiple pairs fail together, group by host, zone, or shared destination to find the common scope. Do not treat multiple red edges as multiple root causes; nor force them into one root cause if timings and conditions differ.

## 11. Separate DNS, connect, TLS, and application time

| Stage | Appropriate evidence | Easily misused data |
|---|---|---|
| Name resolution | Resolver logs, DNS Monitoring, client timings | Looking only at generic HTTP timeouts |
| Connect | TCP failures, connect timing, listener/policy | Treating HTTP 500 as always a connect failure |
| TLS | Handshake timing, certificate/exceptions | Assuming low TCP RTT means TLS is healthy |
| App wait/response | Server spans, dependency spans, logs | Attributing all client span time to the network |
| Data read/transform | Client body processing, payload, CPU | Looking only at when the server built the response |

Connection pooling and keepalive can allow many requests without new DNS/connect/TLS steps. HTTP multiplexing can also run many requests over one connection. Never divide connection count by request count expecting a meaningful success ratio.

For timeouts, record which layer enforced the deadline and which step completed. An SDK exhausting its overall budget differs from an OS TCP timeout. A downstream write may also finish after the caller gave up, so verify downstream state and retry/idempotency where needed.

## 12. Do not convert RTT into request latency

TCP RTT measures round trips per TCP's mechanism; requests also involve queuing, scheduling, app processing, dependencies, and multi-round data transfer. An API can take one second while RTT sits at just a few milliseconds.

Hypothetical example: client span 900ms, server span 820ms, connection-group RTT around 2ms, and retransmits unchanged. Evidence prioritizes server/dependency time, yet has not distinguished CPU from database. Inspect span breakdowns and resource data.

Never compute `client duration - server duration` and label the entire difference "network latency." The two spans have different measurement boundaries and may involve missing context, clock skew, or proxies/queues.

If RTT and TCP errors climb clearly in the affected group, that strengthens network evidence. Still cross-check routing, host scope, traffic, and device/path data to pinpoint the specific cause.

## 13. Tie pods, containers, hosts, and processes to the exact time

From a notable endpoint, retrieve the actual pod/container/host during the incident window. One logical service can span many nodes; one node can run unrelated workloads. Clarify whether you are checking the client side or server side.

Identity diagram example:

```mermaid
flowchart TB
    A[orders-api version B] --> B[Pod orders-b1]
    B --> C[App container and sidecar]
    B --> D[Host node-7]
    D --> E[Zone-b]
    B -->|Observed communication| F[inventory endpoint]
```

This diagram shows contextual relationships, not packet hop paths. Sidecars, host networking, NAT, and managed endpoints alter how attribution displays. Verify metadata rather than matching by name alone.

When IPs are reused or pods recreated, current inventory may point to a new object. Record timestamps, container IDs, or UIDs where provided. PIDs are also host-scoped and ephemeral, not system-wide identifiers.

## 14. Read infrastructure metrics around hypotheses

Pick metrics capable of testing a concrete mechanism:

| Hypothesis | Data to cross-check | Limitation to retain |
|---|---|---|
| Server is CPU-constrained | CPU usage/throttling, processes, and server latency | Low host total can still hide a container hitting limits |
| Memory/GC causing pauses | Memory, GC/runtime, restarts, and logs | One memory peak does not prove a leak |
| Slow I/O | Disk latency/queue, DB/storage metrics | May stem from noisy neighbors on shared resources |
| Pool/thread queuing | Queue/pool metrics, traces, and stage logs | Not all wait time is network |
| Host/network under pressure | Interfaces, connections, resources, and host errors | Aggregate metrics do not map to single requests |

Infrastructure metrics do not always carry `service`. If a query by service returns empty, check via host/container identity rather than slapping broad tags onto every metric just to force a join.

Keep co-located workloads in view. A batch job on the same node can slow an API; correlating by a single service alone can miss that batch. Process views or matching metrics help spot resource-sharing jobs when collected and accessible.

## 15. Managed services, proxies, and load balancers create distinct segments

The application path may look like `client→proxy→load balancer→backend`. APM may hold one logical dependency span, while CNM sees concrete connections at observed points. Do not force edge count to match span count.

For a managed database, CPU on a nearby Agent host is not database CPU. Use the proper cloud/database integration or DBM to inspect target resources. Likewise, seeing a load balancer's zone tag does not prove backends process requests in the same zone.

If CNM has not resolved an endpoint, check supported cloud metadata/resolution paths and environment config. Never treat `unknown` as a service literally named "unknown" with an owner; keep it as a gap to address.

For physical network hops or devices, NDM/flow exports/Network Path can add evidence. A workload dependency map does not prove which switch port forwarded a request's packets.

## 16. Using logs to confirm what the application actually decided

Logs excel at recording attempts, remaining budgets, library errors, selected targets, and business outcomes. Log meaningful milestones rather than full payloads. A `stage` field must reflect runtime instrumentation, not post-incident guesswork.

Suppose one failed request made three attempts. APM might show retries as separate spans or one long span depending on instrumentation. Attempt logs clarify which time went to waits/backoff and which endpoint was chosen.

A log line "request sent" does not prove the server received it. "Response received" also needs status codes and valid results before declaring business success. If a timeout follows a write operation, reconcile downstream state before assuming safe retry.

Logs must never become a secret-leaking channel. Omit `Authorization` headers, URLs with credentials, sensitive query parameters, and hostnames embedding personal data. Correlation needs IDs and just enough metadata, not full request bodies.

## 17. A missing link differs from a fault in the observed system

| Situation | What to check |
|---|---|
| Log has trace ID yet no trace exists | Trace ingestion/retention, timestamps, and view permissions |
| Trace shows service yet expected flow missing | CNM coverage, endpoint/proxy, timing, and grouping |
| CNM has flow yet no APM | App instrumented, trace retained, supported protocol |
| Service metrics exist yet host query empty | Does metric carry real service tag or need host/container filter? |
| Logs appear delayed | Timestamp parsing, buffering, ingestion, and timezone |
| Data missing only for one pod group | Collector/tags/runtime and pod lifecycle |

Never alter ID formats or drop filters randomly just because a link disappears. Trace the pipeline: emission, collection, parsing/tagging, ingestion, retention, access permissions, and search criteria.

When one source is missing, you can still investigate with remaining sources while bounding conclusions. Never fill zeros or claim zero errors just to make a table look complete.

For data dropped prior to ingestion, changing queries later cannot recover the past. Prepare critical correlation paths ahead of incidents and re-validate whenever changing tracers, loggers, or pipelines.

## 18. Scenario: API slow due to server-side processing

Hypothetical data within the same window and dependency pair:

| Source | Observation |
|---|---|
| APM client | Calls to `inventory` rise from 100ms to nearly 900ms |
| APM server | `inventory` processing time rises for the same request slice |
| Logs | Same traces show extended compute steps, zero connect errors |
| CNM | RTT and retransmits stay flat within covered scope |
| Container metrics | CPU throttling rises on new `inventory` pods |

The stronger hypothesis is CPU throttling or heavier compute on the server group; there is no evidence the network drives the slowdown. Inspect version, workload, and compute section, then test an authorized change in lab/canary.

Do not merely bump CPU and declare root cause. The new build might run a costlier algorithm, larger dataset, or misconfigured limit. Re-measure per-step timings, request volume, and resources to confirm the mechanism.

Keep conclusions bounded: "no network anomaly observed in monitored slice" does not guarantee every other request or network path is healthy.

## 19. Scenario: failures concentrated by host/network path

Another hypothetical dataset: multiple services on `node-7` simultaneously experience rising connect timeouts to targets, CNM shows failures/retransmits on that connection group, while identical services on other nodes remain stable. Server APM on targets shows no corresponding slowdown for received requests.

Prioritize inspecting `node-7` scope and its path: policies/configs, host resources, routes, interfaces, or linked network components. Logs confirm the connect stage and endpoints. NDM/Network Path data can supplement if available and covering that segment.

Errors concentrated on one node do not immediately diagnose broken hardware. Workloads on that node may share a specific resolver, proxy, or address pool. Test falsifying controls across equivalent sources/destinations and workload distributions.

If draining traffic or testing config changes within granted authority, record hypothesis, scope, and stop conditions beforehand. Errors dropping after a node drain still require checking shifted load, caches, and paths before claiming absolute certainty.

## 20. Scenario: traffic spikes due to retries

After a deploy, network throughput and connection churn rise alongside destination CPU. Looking at volume alone might suggest rising user demand. APM/logs reveal each request fires more attempts and frequently hits deadlines.

Count business requests, attempt counts, and volume within the same scope. A retry loop can self-amplify load, slowing the dependency further and triggering more retries. Chart curves interact bidirectionally rather than following one simple linear cause.

Review retry policies, backoff, deadlines, and operation idempotency. Expanding connection pools or global timeouts may simply hold more queued work. Test targeted mechanism changes in controlled scope while watching completion rates, latency, attempts, target load, and network.

Never use retained span counts as total system request counts if sampling precludes it. Choose full-count metrics or state the count's limitations.

## 21. Building a timeline of evidence and counter-evidence

An investigation table can follow this structure:

| Time | Source/target | Observation | Link and confidence |
|---|---|---|---|
| 10:00 | Deploy `orders` B | B begins receiving traffic | Confirmed change marker |
| 10:02 | APM endpoint | Errors rise on B | Per collected metrics/version |
| 10:02–10:05 | CNM pod group `B→target` | Connection failures rise | Contextual correlation by group/time |
| 10:03 | Log in trace X | Connect timeout attempt | Request-linked via ID |
| 10:03–10:05 | Related host | One resource condition shifts | Correlated; mechanism needs checking |

Include evidence that weakens hypotheses too: another host with identical resources showed no errors, a target on the same path stayed healthy, or latency began rising prior to the deploy. Such checks keep you from latching onto a convenient narrative.

Separate measured facts, inferences, and verification steps. Never write "caused by network" just because a network panel sits next to an error chart. A strong conclusion may explicitly state you suspect network/client scope yet have not isolated the failing segment.

## 22. Preparing dashboards and intentional pivot paths

A lean investigation dashboard can place application impact at the top, dependency/network in the middle, and resources for both ends at the bottom. Deploy/config markers orient timelines, though record when changes actually took effect.

Keep shared filters comparable while allowing each widget to use its source's exact fields. If one widget covers the whole database instance while an APM widget scopes one app version, annotate clearly. Never force a version filter onto all sources and hide empty widgets from view.

Build pivot links from services/traces to matching logs, CNM, and hosts. Verify links preserve time ranges and identities; a link opening the right page without scope still misleads on-call responders.

Monitor telemetry quality separately: missing data, parse/tag errors, and collector coverage. Never leave a dashboard all green simply because sources stopped reporting or monitors hold stale states.

## 23. Lab practice for correlating signals

Prepare two test services with APM, structured logs, and authorized CNM/infrastructure collection. Use synthetic data, bounded request counts, and never notify live operational channels unless assigned.

### Step 1: Validate identity and timing

Send one normal request. Verify `env`/`service`/`version`, trace/log IDs, pod/host, and timestamps. Record which sources have exact ID correlation versus group-level contextual correlation.

### Step 2: Capture baseline

Save a healthy trace, matching log, dependency flow, and metrics from both sides in the same window. Inspect just enough representative data without turning on broad debug or payload captures.

### Step 3: Induce controlled application-layer slowness

In the lab, use a small simulated delay endpoint or bounded test work. Observe server/client spans, stage logs, and network signals. Record which metrics move, which lack data, and interpretation bounds.

### Step 4: Observe a lab connection failure

Use a test endpoint with a controlled connection state without blocking production traffic. Compare app exceptions/stages with CNM and host data. Never assume all tools share identical deadlines or error counts.

### Step 5: Place two hypotheses side by side

For example, slow server processing versus slow connect. Write supporting evidence, falsifying evidence, and the next test. The goal is testing reasoning chains, not slapping a root-cause label on as fast as possible.

### Step 6: Wrap up

Stop request generators, restore lab endpoints/configs, and disable extra debug. Save queries, timestamps, context links, and conclusions. If a source is missing, document it as unverified rather than trying to make every link appear complete.

## 24. Investigation handoff template

```text
Impact:
  Service/endpoint/version, time, and severity:

Shared scope:
  Client/server, account/region/cluster:
  Pod/container/host and related lifecycle:

Evidence per source:
  APM: traces/spans and duration boundaries:
  Logs: IDs, stage, attempts, and parsed errors:
  CNM: endpoint pair, metrics, direction, grouping, and coverage:
  Infrastructure: identity, resources, and measurement sources:

Correlation quality:
  Where linked precisely by ID:
  Where correlated only by context/time:
  Sampling, latency, clock skew, and missing data:

Conclusion:
  Confirmed findings, hypotheses, falsifying evidence:
  Next verification/change step, scope, and owner:
  Success criteria and rollback plan:
```

Data correlation meets requirements when targets and stages remain consistent across pivots without blurring each source's boundaries. APM narrows request impact, logs explain discrete events, CNM describes communications, and infrastructure tests resource mechanisms. Combine that evidence with falsifying checks and controlled probes to drive verifiable operational decisions.
