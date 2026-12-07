# Monitoring the Agent, integrations, and telemetry delivery pipeline

A server is still up, the Datadog Agent process is still running, yet the dashboard has no new data. On another system, host metrics keep arriving while logs stop sending or the SDK cannot connect to the traces intake path. Checking only the Agent process will not reliably detect these situations.

To trust metrics, logs, and APM when investigating errors or latency, operations teams need to monitor the entire telemetry generation and delivery system. This lesson is part of the **Operations and Troubleshooting** chapter and covers how to observe the Agent, integrations, and each data hop, design actionable alerts, and verify recovery after remediation.

The diagrams, scenarios, numbers, and thresholds in this lesson are learning models. The commands are diagnostic examples for authorized environments; the lesson does not require running them on your current machine or making production changes.

## 1. Separate four health states

"Agent is healthy" should be broken down into concrete questions:

| Layer | Question | Evidence to look for |
|---|---|---|
| Process and resources | Is the Agent started and provisioned with sufficient resources? | Service status, restarts, CPU, memory, and system limits |
| Collection | Is the integration or source producing the required data? | Loaded checks, execution results, inputs, and read errors |
| Delivery | Is data being sent along the right path? | Send errors, retries, queues, drops, and connection responses |
| End-to-end | Is new data arriving where operators use it? | Sample data points or events with a known identifier and timestamp |

A healthy state at an earlier layer does not prove the next layer is healthy. A check running without errors while producing zero data can be valid behavior or a misconfigured scope. Successfully sending a payload also does not prove that every query is selecting the right organization, tags, or time window.

Write requirements in terms of behavior:

> Among nodes expected to collect checkout telemetry, detect nodes that stop sending telemetry, essential integrations that stop working, and data latency that exceeds the on-call team's acceptable threshold.

This statement helps drive indicator and alert selection. It also requires a list of expected nodes; if you only look at Agents currently reporting, vanished Agents may never appear for comparison.

A telemetry pipeline monitoring dashboard should answer at least: where data is missing, which data type is missing, when it started, and who owns it.

## 2. Map the data path before choosing monitors

Each telemetry type has its own path. The following diagram is a conceptual model and does not depict every internal component:

```mermaid
flowchart LR
    A[Infrastructure and applications] --> B[Agent checks]
    A --> C[Log source]
    A --> D[SDK or client]
    B --> E[Collection and aggregation]
    C --> F[Logs Agent or collector]
    D --> G[Corresponding receiver]
    E --> H[Delivery path]
    F --> H
    G --> H
    H --> I[Endpoint by product and site]
    I --> J[Usable data in Datadog]
```

In a specific deployment, there may be proxies, intermediate collectors, cluster components, or cloud services ingesting data through other mechanisms. Draw the exact components actually in use.

Each arrow should include:

```text
Source and destination:
Protocol or mechanism:
Address configuration:
Required identity or permissions:
Send/receive signals:
Where to inspect errors:
Owner:
```

For example, host metrics arriving does not prove the Logs path can also reach its destination. Two data types may use different endpoints or components.

For a hop with an intermediate collector, observe both the input and output sides. Measuring only the ingested count at the collector input misses cases where the outbound queue is growing.

The map should also indicate where data can be intentionally filtered or sampled. Otherwise, the on-call team might mistake a policy change for a delivery failure, or mistake a delivery failure for successful collection reduction.

## 3. Track reporting Agents and restarts

Datadog provides `datadog.agent.running` with a value of 1 when the Agent is running and reporting to Datadog; `datadog.agent.started` reflects startup events. The `datadog.agent.up` service check and corresponding monitoring mechanisms support observing connectivity. Distinguish the signal received at the platform from the process state on the host. [Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/).

Operational questions to ask:

| Signal | Question to evaluate |
|---|---|
| No heartbeat from an expected node | Is the node down, did the Agent stop sending, or did metadata change? |
| Repeated restarts | Is there a rollout, process crash, or resource limit? |
| Only one group of nodes loses signal | Do they share a version, subnet, cluster, or configuration? |
| An entire environment loses signal | Was there a shared network path, permission, or monitoring source change? |

Do not infer "the process is dead" solely from no-data on the platform. Network loss can also prevent heartbeats from arriving.

Conversely, checking the service on the node and seeing `running` only proves the supervisor or operating system sees the process. You still need collection and delivery evidence.

In elastic environments, separate intentionally terminated nodes from nodes that are still expected. This rule should rely on an appropriate inventory or infrastructure lifecycle source, not solely on the list of Agents still visible in Datadog.

A missing-Agent alert should include a stable identity, environment, role, and runbook link. Grouping by too many ephemeral identifiers can create excessive noisy groups, so choose dimensions aligned with operational ownership.

## 4. Take a status snapshot before making changes

Example Linux commands when you already have authorized access on the target host:

```bash
sudo systemctl status datadog-agent
sudo datadog-agent status
sudo datadog-agent health
```

The service status command inspects the process layer; Agent subcommands provide status and health according to your version. Docker, Kubernetes, and Windows have environment-specific ways to invoke these commands, so follow the corresponding platform guide. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/), [Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/).

Do not run every command mechanically. Pick the question first, then gather enough evidence to answer it.

A snapshot should record:

- Capture timestamp, including timezone or UTC.
- Host, node, pod, or container being inspected.
- Agent version and start time.
- Loaded configuration and relevant data paths.
- Integration status, errors, and queues at that moment.
- Most recent potentially related changes.

The Agent Status Page provides sections such as Running Checks, configuration or check loading errors, Forwarder, and Logs Agent; exact presentation may vary across versions. Cumulative counters must be read alongside the Agent start time. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/).

Do not restart before capturing evidence just out of habit. A restart can reset queue state or counters, erasing part of the trace needed to explain what happened. If a restart is required for remediation, document the rationale and how you will verify afterward.

When comparing two snapshots, check whether the Agent restarted between them. A counter dropping to a lower value does not by itself prove the system finished draining work; it may have started a new cycle.

## 5. Monitor integrations per instance and by expected data

An integration can have multiple instances. One instance collecting successfully does not prove every target is succeeding.

Your evidence set should include:

| Question | Information to inspect |
|---|---|
| Is the configuration loaded? | Whether the instance or check actually exists in the running configuration |
| Is the check scheduled? | Signs of execution and associated timestamps |
| Are there connection or authentication errors? | Instance-specific error messages |
| Is appropriate data produced? | Sample counts and expected metrics or service checks |
| Is execution time abnormal? | Comparison against cadence and baseline |
| Has data reached the consumer? | Query with the right tags and time window |

Example check diagnostic command on Linux from Datadog documentation:

```bash
sudo -u dd-agent datadog-agent check <CHECK_NAME>
```

Replace the check name with the exact name confirmed in the integration documentation. A manual run may connect to the target system and produce diagnostic output; use it within authorized scope rather than treating it as merely reading a static file. [Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/).

Do not treat 0 samples as always being an error. An event-driven integration or an idle object with no pending work may emit no new data. You need to know whether "no data" is a valid state or a violation of that source's expectations.

For essential services, you can define an expected test data point or an appropriate stable metric. The key question is whether that check proves the actual function you need to monitor or merely proves the target answers a connection.

## 6. Classify collection failures before blaming the network

When an integration is missing data, inspect from the data source toward the most recent hop with evidence:

| Suspected failure category | Symptoms | Clarification step |
|---|---|---|
| No instance configured | Expected target missing from status | Check effective configuration and discovery mechanism |
| Configuration failed to load | Parse or loading errors | Inspect the specific error and check version |
| Invalid permissions or credentials | Target rejects required operations | Verify permissions of the active identity |
| Target has no matching data | Check runs without expected samples | Verify target object, query, and time range |
| Too slow or timing out | Execution duration increases | Check target load, connection path, and collection scope |
| Data exists with wrong tags | Visible under a different scope | Identify where metadata is attached and transformed |

One configuration check you can use:

```bash
sudo datadog-agent configcheck
```

Treat the output as configuration data: inspect the relevant instance and redact unnecessary sensitive details before sharing. Agent documentation describes `configcheck` as showing configurations loaded and resolved by the running Agent. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

If an administrator's manual test succeeds while the Agent fails, check differences in user, environment, network namespace, file mounts, and credential sources. A command succeeding outside a container does not prove the corresponding path inside the container works.

After fixing, confirm the instance runs again and new data carries the right tags. Error lines disappearing from logs is only part of the recovery criteria.

## 7. Use internal telemetry matching the integration version

The current **Datadog Agent** integration collects internal telemetry via OpenMetrics and replaces the legacy `go_expvar`-based Agent Metrics integration. Metric names, types, and tags differ; several new counters use the `.count` suffix. Check the version, available metric set, and mapping before reusing old dashboards. [Datadog Agent integration](https://docs.datadoghq.com/integrations/datadog-agent-openmetrics/).

Some current metrics to start evaluating:

| Metric | Meaning to read accurately |
|---|---|
| `datadog.agent.forwarder.transactions.success.count` | Successfully sent transactions |
| `datadog.agent.forwarder.transactions.errors.count` | Failed transactions, categorized by error type |
| `datadog.agent.forwarder.transactions.retry_queue_size` | Number of transactions waiting for retry |
| `datadog.agent.forwarder.transactions.dropped.count` | Dropped transactions |
| `datadog.agent.logs_agent.logs_sent.count` | Log entries sent |
| `datadog.agent.logs_agent.destination_errors.count` | Network errors on the Logs Agent path |

Source of metric names and semantics: [Datadog Agent integration](https://docs.datadoghq.com/integrations/datadog-agent-openmetrics/).

This table is not a list of every metric you must enable. Select only what serves the data paths you monitor, then verify they actually have points and tags in your system.

One transaction does not equal one log, one span, or one metric sample. A payload can batch many data units. Therefore, do not subtract logs sent from successful transactions and treat the difference as lost data.

Metric type also matters. A queue gauge represents state at a point in time; an error count represents an amount according to the metric's submission and query semantics. Choose an appropriate rate or sum display, and avoid turning a gauge into a "daily sum of queue" that has no operational meaning.

If you upgrade the Agent or switch integrations, re-verify critical queries before expanding the rollout. A monitor going no-data after a metric rename can look like a broken collection pipeline; distinguish the two cases with evidence at the source.

## 8. Read queue, retry, and drop alongside throughput

A growing queue signals a mismatch between incoming rate and processing rate, but does not by itself reveal the root cause. A brief load burst can build a queue that drains on its own; a blocked delivery path can cause sustained queue growth.

Simple model for reasoning:

```text
Q: number of queued units in the model
λ: arrival rate
μ: outbound processing rate

If λ > μ over an interval, the queue tends to grow.
If μ > λ and assumptions hold:
  time to drain the current queue is approximately Q / (μ - λ).
```

This is a mathematical model, not a formula for every individual queue inside the Datadog Agent. Units and measurement methods for λ and μ must be compatible.

Hypothetical example: Q = 1,200 units, arrival 80 units/minute, outbound 100 units/minute. Net excess processing capacity is 20 units/minute, so the model predicts roughly 60 minutes to drain the queue if rates remain constant.

From there, you can structure how to read signals:

| Observation | Hypothesis to examine |
|---|---|
| Queue rising, send errors rising | Destination or connection path has an issue |
| Queue rising, no errors seen, source surging | Processing capacity may not keep up with load |
| Queue falling, outbound throughput rising | Likely recovering and draining backlog |
| Queue falling, drops rising | Insufficient grounds to claim data was delivered |
| Queue has no data | Distinguish non-existent, not collecting, or self-monitoring path lost |

The Agent Forwarder status displays related counters and queues; distinguish retries, errors, and drops when reading a snapshot. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/#forwarder).

Do not increase buffers or timeouts automatically. You need to understand the bottleneck, resource limits, and latency impact. A larger queue can hold more pending work, but it cannot fix a wrong endpoint or invalid credentials.

After connectivity recovers, keep monitoring backlog and late-arriving data. Send errors stopping does not mean latency has returned to normal.

## 9. Check networking for the right destination and runtime location

The Agent initiates outbound connections to Datadog; destinations depend on product and Datadog site. Therefore, verify the endpoint of the failing data path rather than using a test to an arbitrary domain to represent all products. [Network Traffic](https://docs.datadoghq.com/agent/configuration/network/).

A conceptual verification sequence:

| Layer | Question |
|---|---|
| Target configuration | Do the effective site and endpoint match the organization? |
| DNS | Does the target name resolve from where the Agent runs? |
| Connection path | Are appropriate routes, firewalls, or policies in place? |
| Proxy | Is the Agent going through the right proxy and configuration? |
| TLS | Are the certificate chain, target hostname, and system clock valid? |
| Service response | What does the target respond, and which layer owns the error? |
| Payload | Does the delivery path accept the data being transported? |

An example diagnostic subcommand:

```bash
sudo datadog-agent diagnose
```

Read features and options via `--help` on the installed version. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Test from the same host or relevant network namespace. A laptop reaching Datadog does not prove an Agent inside a pod using a different proxy can reach it.

Do not use a successful ping as sole proof that the telemetry HTTPS path works. Likewise, a TLS error must be explained with configuration and evidence; disabling certificate verification is not an acceptable criterion for restoring a trustworthy delivery path.

If site or API key configuration is a hypothesis, verify the effective value through authorized mechanisms without copying secrets into investigation tickets. Datadog troubleshooting documentation also requires checking site, key, and proxy alongside Agent status. [Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/).

A shared network change can trigger many data-loss alerts simultaneously. Group by destination, site, subnet, or proxy to find shared dependencies before investigating individual hosts.

## 10. Monitor Logs from newly written source to searchable record

For Logs, the input path can fail even while the core Agent still reports host metrics.

Evidence to connect end-to-end:

```text
Application writes new log
  -> file/stdout or corresponding source
  -> collector discovers and reads it
  -> log is processed
  -> delivery path operates
  -> data appears in the designed usage scope
```

Datadog documentation notes that new logs must be generated to test collection; file read permissions and directory traversal permissions must also match the Agent user. Log rotation can change permissions or the target object the collection path reads. [Log Collection Troubleshooting Guide](https://docs.datadoghq.com/logs/guide/log-collection-troubleshooting-guide/).

A hypothetical scenario:

- Before rotation, new logs arrive normally.
- After rotation, the application keeps writing, but the collector reports inability to read the target.
- Host metrics and heartbeat still arrive.
- Errors are isolated to one file source.

In this scenario, inspect path, mount, and permissions after rotation before changing cloud endpoints.

If collector reading and sending have evidence yet queries remain empty, shift to post-delivery scope checks: organization, site, time range, tags, parser, retention policy, and view permissions. Do not conclude network loss from the search screen alone.

Using a lab log with a known identifier helps verify the end-to-end path. Keep its content minimal, free of customer data, and negligible in volume.

Also check for multi-line aggregation or transformation: the number of file lines does not always equal the number of output log events. When reconciling counts, state the unit and the processing step involved.

## 11. Monitor APM and application data on their separate paths

If an application uses an SDK sending to the Agent, there are at least two hops to distinguish:

1. Application or SDK to the local receiver in the environment.
2. Receiver component to Datadog.

Host metrics being present only helps partially understand the second hop; it does not prove the SDK connected to the trace receiver.

Datadog advises looking for SDK–Agent connection errors in tracer startup logs or application debug logs. This evidence helps distinguish an application failing to reach the Agent from an Agent receiving data but failing downstream. [APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/).

Questions to verify:

| Area | Question |
|---|---|
| Instrumentation | Is the SDK enabled and running inside the observed process? |
| Receiver address | Which host, socket, or URL is the SDK using in effective config? |
| Namespace | Which container or environment does `localhost` resolve to? |
| Receiver | Is the receiving component enabled with the right mechanism and reachable? |
| Data scope | Are there new requests or jobs generating signals? |
| Policy | Do sampling or retention rules explain missing data? |
| Search scope | Are service, env, and time range correct? |

This table does not ask you to open every port or enable every listener. Follow your actual deployment architecture.

If using OpenTelemetry or an intermediate collector, add each hop to the map and observe its corresponding input and output. Do not apply internal Agent metric names to a different collector without checking its semantics.

For DogStatsD or application metric intake paths, the same principle applies: verify the client actually emits data to the right address and format before checking the downstream forwarder. An open listening port does not prove every payload was parsed and used properly.

## 12. Measure data freshness and end-to-end availability

Liveness answers whether a component is still running. Freshness answers whether the newest data is recent enough to be usable.

You can define internal indicators for a source:

```text
Usable data age =
  check time
  - source timestamp of newest verified data

Test event latency =
  time observed at destination
  - time test event was emitted
```

Specify clearly which timestamp is used. Payload timestamp, read time, and processing time are not always identical.

Hypothetical example: a source emits once per minute. The Agent keeps sending, but a queue delays the newest event at the destination by 15 minutes. If on-call needs to investigate fluctuations within a few minutes, a green heartbeat does not meet their requirement.

An end-to-end check can use a periodic lab signal with:

| Team-designed attribute | Purpose |
|---|---|
| Test source identifier | Know which path is being tested |
| Sequence or event ID | Distinguish emissions |
| Emission timestamp | Calculate latency reliably |
| Env and service | Query the right scope |
| Observation timestamp at destination | Prove usability |

This is an internal test contract, not default Datadog fields.

Do not put a unique sequence ID into a metric tag that continuously creates new time series. Design signals with stable dimensions and keep detailed identifiers in a form suited to the telemetry type.

Clocks must also be checked. If source and observer clocks drift, subtraction can produce negative or huge latencies. Agent status includes clock information to aid comparison, though you still need to understand the application source's own clock. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/#clocks).

For sources that do not emit continuously, freshness must tie to business cadence. Do not alert simply because a scheduled source has not emitted data ahead of its expected schedule.

## 13. Design impact-based alerts and handle no-data

Do not create a separate alert for every counter. Pick the situations where operations lose the ability to use telemetry:

| Situation to detect | Possible basis | First action |
|---|---|---|
| Expected Agent stops reporting | Inventory paired with heartbeat or host monitor | Confirm whether node still exists and scope of signal loss |
| Essential integration fails persistently | Instance status and expected data | Inspect specific error, permissions, and target |
| Delivery path degraded | Send errors paired with queue or throughput | Identify affected endpoint and cohort |
| Drops occurring | Drop counter or drop signal of the right type | Record evidence-loss risk window and address bottleneck |
| Data arriving late | End-to-end freshness check | Distinguish backlog, clock skew, and source cadence |
| Self-monitoring lost | Internal signal missing while inventory shows active | Use an independent observation path |

Datadog Host Monitors can track whether a host is still reporting based on the Agent service check; choose scope and conditions appropriate to the platform. They complement integration and end-to-end data checks rather than replacing them. [Host Monitor](https://docs.datadoghq.com/monitors/types/host/).

For each alert, define:

```text
Expected target:
Data cadence:
Evaluation window:
Startup grace period:
No-data handling:
Recovery condition:
Receiving team:
Runbook and data to inspect:
```

No-data is not zero. If you stop seeing send errors because the Agent lost connectivity, turning missing values into 0 creates the illusion of an error-free delivery path. Keep an "unknown" state when evidence is insufficient.

For autoscaling hosts or short-lived jobs, alerts must understand lifecycle. A new group needs a reasonable initialization window; an intentionally terminated node should not fire prolonged alerts like a critical node losing telemetry.

When many hosts lose the same delivery path, grouping by shared dependency can reduce duplicate notifications. Still, preserve the list of affected scopes so you know which systems lack evidence.

Recovery conditions should require useful signals to return across an appropriate window. A single heartbeat data point does not prove backlog, drops, and freshness have stabilized.

## 14. Track resources, configuration changes, and self-monitoring cost

The Agent also consumes resources. When CPU, memory, file handles, or container limits become bottlenecks, collection can suffer.

Symptom-driven investigation table:

| Observation | Area to inspect |
|---|---|
| Restarts accompanied by rising memory | Resource limits, termination reason, and collection config |
| Checks slowing down after adding instances | Object count, query scope, and target load |
| Queue rising when traffic rises | Processing capacity, network, and payload size |
| Many new metric contexts | Generated tags or cardinality |
| Debug generating high internal log volume | Debug scope and expiration |
| Errors only on new version | Config, metric, and behavior differences across rollout |

This table guides investigation; do not infer a single cause from one symptom alone.

Record Agent version, check version, installation method, and configuration changes with timestamps. When data fluctuates after a rollout, grouping by version cohort helps isolate the affected subset.

Monitoring the Agent must also control the extra data it generates. Collecting every internal metric and grouping by every ephemeral identifier can raise cost without improving actionability. Pick a small indicator set tied to clear questions, adding detail only during scoped investigations.

A temporary debug configuration requires:

- Investigation objective.
- Target host group or component.
- Start time and expiration deadline.
- Owner.
- Storage location and access permissions.
- Method to revert to normal log level.

Do not tune multiple limits simultaneously just to make charts look cleaner. Every change needs a hypothesis, expected outcome, and verification evidence. Otherwise, the team may temporarily hide a symptom without understanding recurrence risk.

## 15. Runbook: find the broken hop using nearest evidence

When receiving a missing-data alert, follow a sequence prioritizing scope and evidence.

### Step 1: determine impact

Record the telemetry type, service, environment, timestamp of last seen data, and expected infrastructure. Ask whether data is missing everywhere or only in one cohort.

Do not use "Datadog is down" as an initial conclusion; that only describes where the symptom is being viewed.

### Step 2: identify the last proven hop

A short table you can use:

| Hop | Recent evidence present? | Evidence |
|---|---|---|
| Emitting source | Yes / No / Unknown | Sample event or data point |
| Collection | Yes / No / Unknown | Source and instance status |
| Processing | Yes / No / Unknown | Relevant data or errors |
| Delivery | Yes / No / Unknown | Status, counters, and responses |
| Consumption at destination | Yes / No / Unknown | Properly scoped query |

Go to the segment between "known present" and "not yet proven present" to choose your next check. This narrows the investigation faster than running every available command.

### Step 3: compare with an unaffected group

If the same service fails only in one subnet, compare network configuration and versions. If only logs fail on a single node, compare product pipelines instead of treating every Agent component as a single monolith.

A useful control group needs sufficiently similar conditions; do not compare an idle lab machine with production and conclude the difference is a bug.

### Step 4: test the hypothesis and change a single scope

Example hypothesis: after rotation, the Agent cannot read the new file. Check the user, path, and permissions of the new file itself. If the evidence matches, remediate according to authorization and process, then generate or wait for new data to confirm.

If the hypothesis is disproven, record the ruled-out result so others do not repeat the same step.

### Step 5: restore usability

Verify new data arrives, tags are right, queues drain, and latency returns to acceptable levels. Record any older gap that may remain missing; do not declare history restored simply because the live stream works.

A good runbook ends with provable outcomes, not merely a restart or configuration edit.

## 16. Three scenarios to practice isolating root causes

### Scenario A: host metrics arrive, database integration missing

Hypothetical data:

| Observation | Result |
|---|---|
| Agent heartbeat | New points present |
| Host metrics | New points present |
| One integration instance | Reports authentication error |
| Forwarder | No corresponding degradation |
| Other instance group | Still producing data |

The priority direction is the identity, permissions, or credentials of that instance. There is no basis to conclude the entire delivery path to Datadog is broken.

Verification criteria: the instance runs properly, new data has the expected scope, and working paths require no changes.

### Scenario B: queue grows after proxy change

Hypothetical data:

| Time | Send errors in window | End-of-window queue | End-to-end data |
|---|---:|---:|---|
| Before change | Low per baseline | Small per baseline | On cadence |
| After change | Increasing | Continuously rising | Increasingly delayed |
| After fixing connection path | Decreasing | Decreasing | Still arriving late |

This table avoids specific metric names or default thresholds; it illustrates the relationships to check.

After the fix, do not close the incident at the third row simply because errors dropped. Confirm the queue drains and usable data is sufficiently fresh. If drops occurred, document the affected evidence window.

### Scenario C: logs lost after rotation while core Agent stays healthy

Hypothetical data:

- The application keeps writing to the new file.
- Agent status shows a read error for the log source.
- Host metrics and heartbeat are still present.
- The issue started right at a rotation event.
- Old and new files have different permission settings.

The priority direction is path, mount, permissions, and the rotation mechanism. There is no need to change sites or raise cloud timeouts to solve a source read error backed by evidence.

After remediation, test with a new log carrying a known identifier, and confirm the next rotation preserves proper permissions. Being able to read the current file once does not prevent recurrence on the next file rollover.

All three scenarios follow the same principle: find the last hop with evidence, choose a hypothesis that explains the scope, and verify the result at the consumption path.

## 17. Lab exercise: design monitoring for a lab group

This exercise can be completed on paper. If you have an authorized test environment, verify only within that scope; do not attempt to break production pipelines.

### Hypothetical scope

Five lab nodes are expected to run the Agent. Every node has host metrics; one group has an application integration; one service emits logs and traces.

Build a table:

| Node | Expected active? | Role | Owner | Required telemetry paths |
|---|---|---|---|---|
| lab-1 | Yes | Checkout | App team | Host, logs, traces |
| lab-2 | Yes | Checkout | App team | Host, logs, traces |
| lab-3 | Yes | Database lab | Data team | Host, integration |
| lab-4 | Yes | Worker | App team | Host, application metrics |
| lab-5 | Yes | Worker | App team | Host, application metrics |

This is an exercise inventory, not discovery data from an account.

### Signal design

For each path, record:

```text
Source signal:
Collection signal:
Delivery signal:
End-to-end check:
Normal cadence:
Valid no-data state:
Alert condition:
Recovery condition:
```

For example, lab-3 needs an integration instance pointing to the right target, not just an Agent heartbeat. Checkout needs an indicator for the SDK-to-Agent hop and searchable evidence at the destination.

### Inventory scenario handling

Suppose only four of five nodes have fresh heartbeats. Do not conclude coverage is good just because the dashboard shows four green nodes.

Ask whether the fifth node is truly still expected. If yes, record 1/5 expected targets missing in the model. If the node was intentionally terminated, update the inventory per procedure and note the effective timestamp.

Do not remove a node from the denominator just to clear an alert without lifecycle evidence.

### Verify in lab if authorized

You can pick a scoped test, such as observing an integration with known data or sending a minimal lab event along an existing path. Record the timestamp, identifier, configuration, and outcome at each hop.

If the test makes changes, include a rollback plan to restore proper config and clear exit criteria. This lesson does not require running mutating commands or inducing real incidents.

Completed deliverables include a data-path map, expected inventory, proposed monitor set, and a runbook with end-to-end evidence. You do not need to create every monitor live to demonstrate understanding of the design.

## 18. Verify recovery and preserve operational evidence

Before closing a telemetry issue, answer:

| Item | Expected evidence |
|---|---|
| Component running | Process status and health are appropriate |
| Integration recovered | Instance and new data meet expectations |
| Delivery path recovered | Connectivity, throughput, and errors are explained |
| Backlog drained | Queue and freshness return to usable levels |
| No hidden loss | Drops or data gaps are recorded |
| Metadata accurate | Host, service, env, and source identifiers match |
| Alert recovered properly | Alert clearance is well-grounded |
| Recurrence prevention | Config, permission, or runbook changes tracked for follow-up |

If escalation to support is needed, the package should include scope, timeline, versions, simplified topology, redacted errors, and checks already run.

Agent Flare is the mechanism for bundling configuration and diagnostic logs for Datadog Support; the tool includes a review prompt before upload. Generating or sending a flare must follow your organization's authorized workflow, with contents properly reviewed prior to sharing. [Agent Flare](https://docs.datadoghq.com/agent/troubleshooting/send_a_flare/).

You do not need to put raw secrets or full application data into an incident ticket to explain a delivery path. Select evidence sufficient to identify the component, timestamp, and error.

A closing note can be written as:

```text
Verified root cause:
Affected scope:
Time range:
Remediation change:
Evidence of new stream:
Backlog and latency status:
Historical data still missing or unverified:
Next actions and owner:
```

Telemetry monitoring succeeds when the operations team knows which signals remain trustworthy, which segments lack evidence, and how to prove data has returned to a usable state.