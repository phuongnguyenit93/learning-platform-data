# Troubleshooting Packet Loss, Full Queues, and Cardinality Cost

An application reports it sent metrics, yet charts show gaps. Increasing the queue size helps briefly, then errors return. At the same time, custom metric counts jump after adding a request ID tag. These may be related issues, but they should not all be lumped together as "Datadog lost packets."

The custom metrics path spans multiple hops: emitting code, client buffer, socket, OS, DogStatsD, aggregation, and forwarding. Each hop can have different limits. High cardinality also multiplies the number of contexts to process and increases usage even when business request volume stays flat.

This lesson guides evidence-based fault isolation, unit-accurate reconciliation, and choosing the right remediation. Numbers for rates, queues, and series are illustrative models, not default Datadog limits or billing formulas.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish client-side drops, UDP path loss, parse errors, and forwarding failures.
- Identify which queue is filling up instead of enlarging every buffer.
- Read cumulative counters over time windows and recognize resets.
- Reconcile event counts, metric lines, datagrams, and data series in the right scope.
- Explain why cardinality can simultaneously impact CPU, memory, queues, and cost.
- Run a small test with a finite tag set.
- Choose remediation aligned with the confirmed bottleneck.

You should understand that DogStatsD UDP does not provide per-metric ACKs and that counters can be normalized into rates in Datadog.

## 2. Diagram the Entire Data Path Before Measuring

```mermaid
flowchart LR
    A[Application event] --> B[Instrumentation creates metric]
    B --> C[Client buffer or queue]
    C --> D[Sending socket]
    D --> E[UDP and OS receive queue]
    E --> F[DogStatsD receives and parses]
    F --> G[Aggregation by tag context]
    G --> H[Queue and forwarder]
    H --> I[Datadog and queries]
```

Not every client or version has the same number of queues or identical counter names. The diagram serves as a responsibility map to locate where evidence should be gathered.

### Points Where Data Can Fail to Reach Results

| Hop | Examples to check |
| --- | --- |
| Instrumentation | Emission branch never reached, error before recording, sampling |
| Client | Full queue, batch limits, drop policy, or payload formatting error |
| Socket and network | Wrong destination, UDP blocked, oversized datagram, or path loss |
| OS receive layer | Receive buffer cannot keep up with arrival rate |
| DogStatsD | Parse error, processing limit, or dropped data |
| Aggregation | Too many contexts, resource pressure, or misconfiguration |
| Forwarding | Backlog, retries, authentication, site, or outbound connectivity |
| Querying | Wrong organization, time range, tags, unit, or aggregation |

A gap on a chart does not identify which row in the table failed. Evidence is needed per hop.

## 3. "Sent" Can Mean Different Milestones

In application code, a metric call might only push a record into a queue. The client may not have touched the socket yet. A socket reporting success also does not confirm the Agent received it.

Use precise terminology:

```text
Metric was created in code.
Metric was accepted by the client.
Datagram was handed to a local send operation.
Agent received the datagram.
Payload was parsed into a metric.
Data was forwarded.
Metric appeared in a properly scoped query.
```

Do not cite a counter from an early milestone to claim all downstream milestones succeeded.

### Without ACKs, Blind Retries Can Cause Duplicates

With basic UDP, the sender typically does not know whether a specific datagram arrived. Resending simply because a chart looks empty can create duplicates when the earlier packet arrived and is still being processed.

Duplicated counter sends can inflate counts through the pipeline. If guaranteed per-event processing with deduplication is required, choose a mechanism suited to that requirement rather than adding blind retries to UDP telemetry.

## 4. Reconcile Using Matching Units

The following quantities do not share the same unit:

| Quantity | Example |
| --- | --- |
| Business events | 100 completed requests |
| Client calls | 100 increments, or fewer if quantity is pre-batched |
| Metric lines | One datagram can hold multiple lines |
| Datagrams | UDP send unit |
| Aggregation contexts | Combination of metric name and relevant dimensions |
| Output metrics | A histogram can emit multiple results |
| Query value | May be rate, windowed count, or gauge |

If 100 lines are packed into 10 datagrams, the Agent receiving 9 datagrams does not mean only one metric was lost. You must inspect packet contents and parsing.

If each test packet held exactly 10 `counter increment 1` lines with the same tags, and assuming one packet was lost while all other lines were valid, the received total would be 90 increments. Yet packet counting in an environment with background traffic does not by itself prove that assumption.

Received packets equaling sent packets also does not prove every packet was unique and none was missed. UDP can exhibit duplication or reordering; aggregate packet counts are only one form of evidence.

### Do Not Compare Rate Directly Against Increment Count

DogStatsD counters can be normalized per second. If you send 10 increments in an interval and see `1 request/second`, check the window and query before concluding 9 events were lost.

Use appropriate count/rate representations, choose a window spanning flushing and forwarding, and check sampling.

## 5. Identify Which Queue Is Under Discussion

| Queue or buffer | What does it hold in its model? | What can happen when full? |
| --- | --- | --- |
| Client metrics | Records or batches awaiting send | Drop, block, or other client-specific behavior |
| Socket / OS | Datagrams or data awaiting receive | Errors or packet drops per OS |
| Agent intake processing | Data awaiting parse or processing | Increased latency or drops at limits |
| Aggregation | State of metric contexts | Higher memory usage and processing time |
| Forwarder | Payloads awaiting outbound send | Retries, backlog, storage limits, and potential data loss |

Queue capacity can be measured in records, bytes, packets, or payloads. Never compare a number directly across layers without checking units.

Option names and telemetry vary by client, Agent, OS, and version. Before changing settings, document the component, limit, full-queue policy, and current evidence.

## 6. Queue Modeling Separates Bursts from Sustained Overload

Notation:

```text
λ: arrival rate into the queue.
μ: processing rate out of the queue.
B: queue capacity.
Q0: initial items present when observation starts.
```

If `λ > μ` persists, the queue grows at their difference in a simple model. Approximate time until full:

```text
(B - Q0) / (λ - μ)
```

Example of a client queue measured in metric records:

```text
Arrival: 20,000 records/second.
Processing: 18,000 records/second.
Queue empty, capacity: 10,000 records.

Time to full ≈ 10,000 / 2,000 = 5 seconds.
```

Doubling the queue to 20,000 only extends buffering time in the same model. It does not solve a processing rate lower than the arrival rate.

### When Increasing a Buffer Can Help

A brief burst exceeding processing capacity followed by drain time can fit a larger buffer within your resource budget.

### When Capacity or Data Volume Must Change

Under sustained overload, reduce unnecessary work, cut cardinality, tune batching, or fix the confirmed bottleneck. Continuously enlarging buffers may only shift failures into memory exhaustion or delay data further.

Formulas do not capture every drop policy, backpressure rule, variance, or priority mechanism. Use them to form hypotheses, then measure in reality.

## 7. Gather Evidence at the Client and OS

### Client

Depending on the library, look for telemetry on:

- Records accepted or dropped.
- Batches or packets sent.
- Queue hitting limits.
- Socket errors and payload sizes.
- Sampling and overload policies.

Do not assume every client emits the same internal metrics or enables telemetry by default. Check your client's capabilities.

### Operating System

Use platform-appropriate UDP statistics tools to check for receive errors, missing listeners, or buffer shortages. For example, some Linux environments offer `ss` or `nstat`; Windows exposes UDP statistics through corresponding system tools.

Understand metric scope. Host-wide UDP counters include other applications besides DogStatsD. Correlate timestamps, sockets, and traffic before assigning root cause.

Do not use a TCP check on the same port as proof that UDP input works.

### Read Counters Over Intervals

Cumulative drop or error counters remain high after an incident ends. Check whether they are still rising during the investigation window.

If a process or host restarts, counters may reset. Never interpret a negative delta as packets "returned"; handle counter lifecycles properly.

## 8. Gather Evidence at the Agent

On applicable deployments, Agent status is the starting point:

```bash
sudo datadog-agent status
```

In containers, invoke the corresponding executable through your deployment tooling. Target the specific Agent receiving data from the investigated source.

Look for meaningful indicators:

- Datagram or metric reception.
- Parse errors or malformed payloads.
- Reported drops or rate/resource limits.
- CPU, memory pressure, and context count.
- Forwarding errors, retries, or pending payloads.

Do not demand fixed field names across all versions. Read counter meanings and scopes from your version's output and actual telemetry capabilities.

### Receiving Packets Differs from Parsing Successfully

A payload with a bad type or delimiter can reach the Agent without creating the expected metric. That is a data formatting error, not UDP network loss.

### Collecting Successfully Differs from Delivering to Datadog

The Agent may receive and aggregate normally yet fail to deliver due to DNS, proxy, TLS, API key, or site issues. In that case, enlarging UDP receive buffers will not fix the forwarding hop.

Buffering and retries in the pipeline are bounded. Never treat the Agent as infinite storage across an arbitrary prolonged outage.

## 9. Cardinality Increases Work Along Another Dimension

Compare two scenarios with the same 10,000 increments in one window:

```text
A:
Same metric name and same tag set.

B:
Each increment carries a unique request_id.
```

In A, many events can aggregate into a single context in a simple model. In B, there can be 10,000 distinct contexts for the same metric.

Packet counts might not scale linearly if batching differs, yet the aggregator must track far more combinations. Payloads can also grow longer due to ID tags.

Effects can include:

- Increased state memory.
- Higher CPU for parsing and aggregation.
- Larger outbound payloads or forwarding work.
- Harder-to-use grouped queries and monitors.
- Higher metric usage under the product model.

This is why cardinality can simultaneously be a cost problem and contribute to queue pressure. Still, do not blame cardinality solely from rising CPU; correlate timestamps and tag sources.

## 10. Estimate Combinations and Cost in the Right Scope

Suppose a metric has 5 routes, 3 outcome classes, and 4 host sources in one environment and service. If every combination occurs, there are at most 60 combinations across those dimensions.

If each request adds a unique ID, actual combinations depend on the requests that occurred. Do not multiply 60 by total requests if each request belongs to just one specific route, outcome, and host.

Measure:

```text
Metric name and type.
Tags actually present.
Distinct combinations in the usage window.
Which source emits dynamic tags.
Additional derived metrics or percentiles created.
```

Histograms can generate multiple aggregated metrics. Distributions and tag management features have their own models. Do not treat simple context counts as an exact billing invoice.

### Approaches That Do Not Solve the Root Cause

- Removing group-by from a dashboard while still sending the ID.
- Hashing `request_id` when every ID still produces a unique hash.
- Limiting top displayed groups in UI charts.
- Increasing sample rate or buffer size without inspecting dimensionality.

To reduce dimensions, fix the emitting source or apply effective processing config, then verify via actual usage data. Cardinality settings for automatic metadata do not automatically strip every ID tag sent explicitly by an application.

## 11. Small Test to Verify a Counter Path

Assume a lab Agent has DogStatsD enabled with a confirmed host and port. Update the first two variables to match your verified environment; never point at an unauthorized production endpoint.

```powershell
$dogstatsdHost = '127.0.0.1'
$dogstatsdPort = 18125
$line = 'lab.pipeline_probe:1|c|#env:lab,service:metric-probe,phase:baseline'
$bytes = [System.Text.Encoding]::UTF8.GetBytes($line)
$udpClient = [System.Net.Sockets.UdpClient]::new()

try {
    1..10 | ForEach-Object {
        [void]$udpClient.Send(
            $bytes,
            $bytes.Length,
            $dogstatsdHost,
            $dogstatsdPort
        )
    }
}
finally {
    $udpClient.Dispose()
}
```

This is ten small sends, not a stress test. The `phase` tag uses a finite set of values; do not generate a new ID per payload.

Record timestamps, Agent status before and after, client errors if any, and results in Datadog. Agent-wide receive counters may include background traffic, so do not assume the counter delta equals only your test traffic.

A count query shape usable for a matching metric:

```text
sum:lab.pipeline_probe{env:lab,service:metric-probe,phase:baseline}.as_count()
```

Choose a window covering flushing and forwarding. If the result differs from ten, check type, sampling, timing, tags, parsing, and pipeline before calling it packet loss.

Do not ramp up test speed simply because data has not appeared yet. Identify the last hop with confirmed evidence first.

## 12. Choose Action Based on Confirmed Bottleneck

| Evidence | Action to consider | What to verify afterward |
| --- | --- | --- |
| Client drops due to full queue | Cut unnecessary emissions, tune batching, or adjust client limits | New drops, resources, and app impact |
| UDP receive buffer under pressure | Check arrival rate, reader capacity, and buffer config at the right layer | Receive errors, CPU, and end-to-end data |
| Parser errors | Fix payload, type, encoding, or batching | Payloads parse cleanly and metric semantics match |
| Context explosion from dynamic tags | Remove unnecessary dimensions at source or via supported config | Combination count, required queries, and usage |
| Forwarder network or auth errors | Fix egress, site, or credentials based on evidence | Backlog, new errors, and fresh data |
| Sustained overload | Identify processing limits, optimize, or distribute appropriately | Are target throughput and freshness met? |

Adding resources helps when the exact bottleneck is confirmed. If the root cause is an unbounded tag, adding memory merely delays the next failure.

Switching to a transport like Unix domain sockets when appropriate changes transmission characteristics. It does not automatically fix every queue, bad payload, or cardinality issue; re-verify the data path and the new transport's limits.

## 13. Monitor Recovery and Potentially Lost Data

After fixing, verify:

- Error or drop counters stop climbing beyond expected bounds.
- Queues drain under normal load and do not repeatedly hit limits.
- Fresh data arrives in the right place with acceptable freshness.
- CPU, memory, and application load remain stable within representative bounds.
- Tag sets and combination counts match the design.

Healthy new data does not prove missing historical data was backfilled. Datagrams dropped before reception typically cannot be reconstructed by the Agent from information it never saw.

A backlog draining successfully also does not prove items dropped when limits were exceeded still exist. Document intervals with possible gaps instead of treating a continuous line after recovery as complete history.

### Lower Cost Alone Does Not Prove Health

If a pipeline is dropping heavily, backend volume may fall. A lower usage number is not automatically a successful optimization.

Evaluate cost alongside coverage, accuracy, and whether operational questions are still answered.

## 14. Design Monitoring for the Metrics Pipeline Itself

Signals to consider depending on support:

- New errors or drops per window.
- Queues, backlogs, and age of pending data.
- Receive, parse, and forward rates.
- Client or Agent CPU and memory.
- Context count and usage by metric or owning team.
- Freshness signals or periodic small probes if a clear operational need exists.

Thresholds should reflect baselines, source characteristics, and impact. Never apply one generic queue threshold across every unit or component.

If pipeline-health telemetry travels through the failing pipeline itself, understand that it can be lost together. An independent check perspective helps distinguish an idle app from a degraded observation path.

## 15. Investigation Report Template

```text
Application source / client / version:
Agent and topology:
Organization / site:
Time range and timezone:

Reconciliation units: events / lines / datagrams / contexts / query values
Sampling and batching:
Observed tags and cardinality:

Client: accepted / dropped / errors
OS: explicitly scoped evidence
Agent: received / parsed / contexts / resources
Forwarder: errors / backlog / limits
Datadog: metric name, tags, type, and query

Last confirmed hop:
Supported hypothesis:
Actions and outcomes:
Intervals with potential data gaps:
Before and after usage in identical scope:
```

Never put API keys, tokens, or full configs containing secrets into the report. Use references and redacted error snippets.

## 16. Thought Exercise

An application jumps from 5,000 to 20,000 metric records per second. The client processes roughly 18,000 records per second under observed conditions. Its queue holds 10,000 records and starts empty. At the same time, every request is given a unique ID tag.

Answer the following:

1. Under the simple model, roughly how long until the queue fills?
2. Does doubling the queue solve sustained overload?
3. What evidence distinguishes drops at the client, kernel, or Agent?
4. Why can `request_id` raise processing resource usage even if packet count does not rise proportionally?
5. Which units must never be compared directly against each other?
6. How do you preserve per-request lookup while removing the ID from aggregated metrics?
7. After fixing, what must be verified to confirm both data quality and usage?
8. Can you conclude lost data will automatically be backfilled?

Your answer meets the standard when it separates queues by layer, rejects blind retries as a fix, and evaluates cardinality using real combinations.

## 17. Self-Check

1. Why does a metric call returning without error not prove the Agent received it?
2. How does UDP loss differ from parse errors and forwarder backlogs?
3. Why can datagrams, metric lines, and increments not always be compared one-to-one?
4. How should cumulative error counters be read alongside time windows and resets?
5. When does increasing a buffer help, and when does it only delay failure?
6. At which hops can cardinality impact the pipeline?
7. Does removing group-by or hashing an ID automatically reduce emitted combinations?
8. What evidence confirms recovery, and what might still remain unrecoverable?
9. Why is lower cost insufficient on its own to prove successful optimization?

Answer by hop and measurement unit. This structured approach helps improve custom metrics with evidence, keeps collection paths operable, and avoids trading away coverage just to make charts or usage numbers look clean.