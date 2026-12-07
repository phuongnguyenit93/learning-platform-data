# Sending a Custom Metric with DogStatsD

Custom metrics help supplement quantities a system needs to track that are not available out of the box from integrations: pending jobs, completed transactions, batch processing size, or the duration of a business operation. DogStatsD is one way for an application to send these measurements to the Datadog Agent, which then processes and forwards them to Datadog.

In this lesson, learners send a synthetic metric named `learning.lab.queue_depth`, representing the number of pending jobs in a simulated queue. The metric uses the gauge type with stable tags. This choice allows direct observation of a value while teaching how to distinguish sent messages, data received by the Agent, and queryable data points.

## 1. Data Flow of the Exercise

```mermaid
flowchart LR
    S[PowerShell or test app] -->|DogStatsD datagram| A[Agent DogStatsD receiver]
    A --> G[Aggregate and process metric]
    G --> F[Agent forwarding path]
    F --> D[Selected Datadog organization and site]
    D --> Q[Query in Metrics]
```

In the basic example, PowerShell and the Agent are on the same machine. PowerShell sends a UDP datagram to `127.0.0.1:8125`. The Agent receives the DogStatsD message and sends the data out to Datadog over the configured connection.

The API key and site belong to the Agent configuration in this path. The sample DogStatsD message does not contain an API key. The application does not need to know the Datadog key just to send metrics to the designed local receiver.

Other deployment patterns exist, such as the Agent in a container, the Agent on another node, or DogStatsD over a Unix domain socket when supported. Those cases change the address and transport medium and need to be verified separately.

## 2. Preparation Before Sending

You need:

- An authorized learning or test environment.
- A running Datadog Agent configured for the correct organization/site.
- A working delivery path from the Agent to Datadog.
- DogStatsD enabled with the receiver listening on the right address, port, or socket.
- Permission to view metrics data in Datadog.
- A dedicated service and environment identifier for the lesson.

Values used in the lesson:

| Attribute | Value |
| --- | --- |
| Metric name | `learning.lab.queue_depth` |
| Type | Gauge |
| Meaning | Number of pending jobs, synthetic data |
| Business unit | Job |
| Environment | `lab` |
| Service | `learning-checkout-api` |
| Example local target | `127.0.0.1`, UDP 8125 |

Names and tags must stay consistent across attempts. Do not add a request identifier or a random value on each send as a tag, as it does not help this lesson and can create many metric series.

### 2.1. Confirming the Agent and DogStatsD

With common Linux Agent installations, you can start with:

```bash
sudo datadog-agent status
```

Read the DogStatsD section and corresponding delivery information in the status output. Command invocation may differ on Windows or for a containerized Agent.

If you need to configure the port in `datadog.yaml`, the relevant key looks like:

```yaml
dogstatsd_port: 8125
```

This snippet only illustrates the port, not the full Agent configuration. Confirm that DogStatsD is actually enabled, the listening address is appropriate, and changes have been applied according to the deployment method.

Do not launch another Agent just because you do not see the metric yet before checking the existing receiver. Two processes competing for the same port or two overlapping collection paths will make diagnosis harder.

### 2.2. Loopback Has a Specific Scope

`127.0.0.1` is the loopback of the network environment where the sending process runs. If the application is in one container and the Agent is in another, this address may point to the application container rather than the Agent.

If the lesson runs across multiple network environments, identify the correct Agent address and how the receiver is exposed. Receiving non-loopback traffic may require options such as `dogstatsd_non_local_traffic` along with appropriate network configuration in supported deployments.

A UDP port does not have authentication mechanisms like an HTTPS API. Open only the scope needed for authorized sources to reach the receiver, avoiding broad exposure just for quick testing.

## 3. Choosing the Right Metric Type

### 3.1. Why Is Queue Depth a Gauge?

A gauge represents a value at the time of observation. If the queue currently has 7 pending jobs, send 7. Next time 2 jobs remain, send 2. Do not send a delta `-5` to represent "2 remaining now" in the manner of a counter.

Some examples:

| Quantity | Semantically Appropriate Type |
| --- | --- |
| Current number of pending jobs | Gauge |
| Number of open connections | Gauge |
| Number of operations just completed in one recording | Counter or corresponding counting type |
| Request duration distribution | Distribution/timing type matching query goals |

Using the right type determines how the Agent aggregates and how data is read. Counters sent via DogStatsD may be represented as rates in Datadog; displaying counts over an interval must be chosen appropriately. This lesson uses a gauge to focus on a state value.

### 3.2. A Metric Name Should Have a Stable Contract

For `learning.lab.queue_depth`, the contract is:

```text
Meaning: number of pending jobs at measurement time
Type: gauge
Unit: job
Scope: synthetic queue of the lesson
```

Do not reuse the same name to send sometimes a gauge and sometimes a counter, or sometimes job counts and sometimes milliseconds. When changing meaning or units incompatibly, choose a new name or have a clear migration plan.

Structured names help convey purpose. You can use stable components with letters, numbers, dots, and underscores according to supported naming rules. Dynamic values belong in appropriate context, not concatenated into the metric name.

## 4. Reading a DogStatsD Message Format

The gauge message used in the lesson:

```text
learning.lab.queue_depth:7|g|#env:lab,service:learning-checkout-api
```

Breaking down each part:

| Part | Meaning |
| --- | --- |
| `learning.lab.queue_depth` | Metric name |
| `:7` | Numeric value sent |
| `|g` | Gauge type |
| `|#` | Start of tags section |
| `env:lab` | Environment tag |
| `service:learning-checkout-api` | Service tag |
| Comma | Separates tags in this message |

This is a text message following the DogStatsD protocol, not JSON and not an HTTP request. Sending this raw string to an HTTP endpoint does not replace sending it to a DogStatsD receiver.

### 4.1. Some Common Type Symbols

| Symbol | Meaning Group |
| --- | --- |
| `g` | Gauge |
| `c` | Counter |
| `ms` | Timing value according to the corresponding protocol |
| `h` | Histogram |
| `d` | Distribution |

Each type has its own semantics and processing. When learning distributions or sampling, read how the Agent and Datadog handle that type. Do not change the symbol just to make a chart look the way you want if it distorts the meaning of the quantity.

### 4.2. Tags and Data Origin

Tags in the message add direct context. The Agent may append tags or source information based on configuration and workload detection capabilities.

Check the final result. If the Agent is configured with `env:prod` while the test sends `env:lab`, conflicting context may appear depending on how the collection pipeline processes it. Learning environments should use a unified configuration.

The sample message has no separate timestamp. The time data is processed is tied to when the Agent receives it and the pipeline's flush interval. It is not a historical record with an arbitrary timestamp of an earlier event.

## 5. Sending a Gauge with PowerShell

In a terminal within an environment that can reach the Agent, run the following after confirming the address and port:

```powershell
$dogStatsdHost = '127.0.0.1'
$dogStatsdPort = 8125
$metricLine = 'learning.lab.queue_depth:7|g|#env:lab,service:learning-checkout-api'
$metricBytes = [System.Text.Encoding]::UTF8.GetBytes($metricLine)
$dogStatsdClient = [System.Net.Sockets.UdpClient]::new()

try {
    $sentBytes = $dogStatsdClient.Send(
        $metricBytes,
        $metricBytes.Length,
        $dogStatsdHost,
        $dogStatsdPort
    )
    Write-Output "UDP send returned $sentBytes bytes"
}
finally {
    $dogStatsdClient.Dispose()
}
```

This code snippet:

1. Creates a gauge message with value 7.
2. Encodes the message into bytes.
3. Sends a UDP datagram to the chosen receiver.
4. Closes the network resource after sending.

There are no real keys or personal data in the message. The tags describe only the service and learning environment.

### 5.1. What Does the Return Value of Send Prove?

A UDP send command has no acknowledgment confirming that Datadog ultimately stored the metric. The returned byte count shows that the send operation at the corresponding layer succeeded; it does not prove the Agent parsed it correctly or that data passed through every stage.

UDP can drop packets for many reasons such as an inactive receiver, wrong address, full buffers, or network issues. An error may not appear immediately on the sending side.

Therefore, the exercise must include a verification step at the Agent and a step to locate the metric in Datadog.

### 5.2. Can It Be Sent from Another Application?

Yes. Languages can use appropriate DogStatsD libraries that provide APIs for gauges, counters, tags, buffering, and closing/flushing resources. The raw datagram example helps show the protocol clearly, and is not yet a complete pattern for managing telemetry in a production application.

When using a library, understand whether it sends immediately or batches, how it handles errors, and what happens when the application exits. A short-lived application may exit before data in the library's buffer is sent if supported lifecycle handling is not followed.

## 6. Creating an Observable Sequence of Values

A single point can be hard to spot on a chart or fall into a wide aggregation bucket. You can send the same metric again with a few values while keeping the same name and tags:

```powershell
$dogStatsdHost = '127.0.0.1'
$dogStatsdPort = 8125
$queueDepthSamples = @(3, 7, 2)
$dogStatsdClient = [System.Net.Sockets.UdpClient]::new()

try {
    foreach ($queueDepth in $queueDepthSamples) {
        $metricLine = "learning.lab.queue_depth:${queueDepth}|g|#env:lab,service:learning-checkout-api"
        $metricBytes = [System.Text.Encoding]::UTF8.GetBytes($metricLine)
        [void]$dogStatsdClient.Send(
            $metricBytes,
            $metricBytes.Length,
            $dogStatsdHost,
            $dogStatsdPort
        )
        Write-Output "Sent synthetic queue depth: $queueDepth"
        Start-Sleep -Seconds 15
    }
}
finally {
    $dogStatsdClient.Dispose()
}
```

The loop is finite and sends only three datagrams. The 15-second sleep is an illustrative choice for the lesson, not a guarantee that every chart will display three distinct points.

The Agent has an aggregation and flush cycle, and queries perform time aggregation. For gauges, multiple values for the same context within a processing interval may be reduced according to gauge semantics rather than keeping every send as three separate event records.

If you see only a few points or values appear flattened, inspect the window, chart width, and rollup before sending more continuous data.

## 7. Verifying at the Agent

### 7.1. Checking the Receiver

Agent status can indicate whether DogStatsD is running, receiving packets, and encountering processing errors, according to what the deployed version provides.

When sending the test, observe corresponding changes over a short period. If the environment has multiple applications sending at once, an increase in the total packet counter alone does not prove your lesson's packet was parsed properly. Combine this with locating the exact metric name in Datadog.

You can use OS tools to check the UDP listener. For example on Windows:

```powershell
Get-NetUDPEndpoint -LocalPort 8125
```

Permissions, tools, and results depend on the environment. A listening socket does not prove the message is valid, the delivery path to Datadog is healthy, or that the Agent belongs to the right organization.

### 7.2. Distinguishing Input Errors from Output Errors

| Stage | Possible Errors |
| --- | --- |
| App/terminal to Agent | Wrong address, wrong port, confusing TCP with UDP, different network namespace |
| DogStatsD parsing | Invalid metric name/value/type or tag formatting |
| Processing at Agent | Limits or data dropped based on system state |
| Agent to Datadog | Site, API key, proxy, TLS, network, or intake errors |
| Datadog to query | Wrong timeframe, metric name, tags, permissions, or latency |

The Agent receiving packets is not enough to skip downstream stages. Conversely, the Agent sending infrastructure metrics cleanly does not prove the DogStatsD receiver got packets from the application.

### 7.3. Checking the Right Agent

If there are multiple Agents in the same environment, you need to know which process messages are reaching. Loopback, port mapping, or service addresses can send data elsewhere than intended.

Attach stable tags to identify the lesson and cross-check against host/container sources when that information is available. Avoid arbitrarily changing the hostname just to force results to look like the expected source.

## 8. Finding the Custom Metric in Datadog

After sending, wait for the collection and processing path to run. Open metrics exploration or querying in the right organization, select a timeframe containing the test, and search for:

```text
learning.lab.queue_depth
```

An illustrative query:

```text
avg:learning.lab.queue_depth{env:lab,service:learning-checkout-api}
```

The query filters by the lesson's environment and service, then averages across matching series at the corresponding aggregation level. With a single source, it shows that gauge value. If multiple sources share the same name and tags, the result is the average across the matching scope, not automatically representing a single queue.

### 8.1. What to Confirm?

- The metric name is exact, with no near-miss names from typos.
- The metric has data after the test timestamp.
- The `env` and `service` tags have the expected values.
- Values are on the expected scale, such as around 3, 7, or 2 depending on aggregation.
- Related sources match if the system provides host or workload context.
- Type and units are interpreted properly.

You can set appropriate unit metadata on the metric according to available capabilities. Changing the unit label does not automatically convert source values. If the source sends milliseconds and someone only changes the label to seconds, the numbers still need proper unit handling.

### 8.2. Choosing Aggregation Based on Queue Semantics

Suppose multiple workers all report the value of one shared queue. Summing them could double-count the same backlog. If each worker has its own queue, the sum might be the quantity you want to see.

You must determine what the metric measures before choosing `sum`, `avg`, or grouping. A syntactically valid chart can still answer the wrong business question.

When sources need to be separated, group by an appropriate existing attribute, such as host or a queue name with a managed set of values. Avoid using each job's identifier as a metric dimension.

### 8.3. Gaps and Interpolation

After the three test values, the script stops sending. The subsequent gap can be expected lab behavior. Interpolation or display options can make the line look continuous; read the query configuration before interpreting it as the source still measuring.

In a real application, a state metric like queue depth usually needs an appropriate measurement cadence. Having no new points differs from the source actively sending 0. If the queue is empty, send 0 when that is the accurate measurement and required by the collection policy.

## 9. Tags, Cardinality, and Custom Metric Costs

A metric can generate many series depending on combinations of tags and source context. For example, service, environment, region, and queue name create classification dimensions; the number of combinations that actually occur affects series count.

In this lesson, the tag set is small and stable:

```text
env:lab
service:learning-checkout-api
```

A poorly suited design for a state metric would be adding:

```text
request_id:<a new value for every request>
customer_email:<individual address>
full_url:<URL with changing parameters>
```

These values can create high cardinality and carry unnecessary data. An identifier useful in logs or traces does not automatically belong as a metric tag.

Datagram send volume and recorded custom metric usage are not the same quantity. Track how the account counts and reports actual usage while managing series count, tags, and collection policies. Sending few datagrams that create many unique contexts can still be difficult to operate.

## 10. Common Errors on First Send

| Symptom | Possibilities to Check | Resolution |
| --- | --- | --- |
| Send command returns bytes but no metric | UDP not received or downstream pipeline error | Check listener, Agent, and final receiver |
| Containerized Agent does not receive from another machine | Address, port mapping, non-local traffic, or network policy | Map out network namespaces and open only the needed path |
| Metric does not appear with expected tags | Tag format or tags applied across multiple layers | Check the message and final context |
| Average differs from the number just sent | Multiple sources or time aggregation | Split sources, narrow timeframe, and read aggregation |
| Sent three values quickly but see only one | Gauge aggregated by interval | Space out bounded test sends, understand flush interval and rollup |
| Not found in current organization | Agent sending to a different site/organization | Check destination config and corresponding key |
| Counter shows unexpected small numbers | Reading rate instead of count over interval | Use proper type and representation; do not switch metric to gauge to hide semantic mismatch |
| No points after script stops | Test stopped measuring | Distinguish missing data from value 0 |
| Series count surges | Tags with too many values or multiplied sources | Review tag dimensions and deployment |

If you change the metric name or type while testing, record the change so old data is not confused with new data. Avoid creating lots of random metric names when the goal is only to check a formatting error.

## 11. Bringing the Lesson into Real Applications

Once the path is proven, instrumenting an application requires additional decisions:

### 11.1. Placing Measurement Points in the Right Place

Queue depth needs to measure the state of the exact queue. A counter for successful transactions needs to be incremented at the agreed success milestone, avoiding increments on every retry if the quantity needed is unique business outcomes.

This definition matters more than the send statement itself. A metric that transmits cleanly but counts inaccurately still leads to wrong dashboards and alerts.

### 11.2. Managing Library Lifecycle

Libraries may batch or send asynchronously. Applications need to follow supported flush/close mechanisms on exit, especially for short-lived jobs. Monitor error or dropped-data information if the library exposes it.

Telemetry also consumes CPU, memory, and network. Choose an appropriate measurement cadence and batching method, avoiding overly frequent sends that add no observability value.

### 11.3. Having a Source of Truth When High Precision Is Needed

UDP and metrics pipelines serve observability purposes with limits on delivery, aggregation, and retention. Do not assume custom metrics are a complete ledger for reconstructing every transaction.

For critical business metrics, understand precision requirements and reconciliation mechanisms against appropriate transactional data. Metrics can help detect anomalies quickly; verifying individual outcomes may require another data source.

### 11.4. From Metric to Dashboard and Monitor

After this lesson, you can place the gauge on a dashboard with clear name, units, and scope. When designing a monitor, choose thresholds, evaluation window, missing-data handling, and appropriate notification targets.

Do not immediately set production thresholds from the synthetic values 3, 7, 2. Lab data helps verify mechanics, while operational thresholds must be based on capacity, baselines, and real system impact.

## 12. Hands-On Exercise and Completion Criteria

Perform in an authorized environment:

1. Identify where the Agent receives DogStatsD and which organization/site the delivery path points to.
2. Write the contract for `learning.lab.queue_depth`: meaning, type, unit, and source.
3. Send a gauge value of 7 using the PowerShell snippet.
4. Check the Agent receiver and related delivery health.
5. Locate the exact metric name and tags in Datadog.
6. Send the synthetic sequence 3, 7, 2 a finite number of times, then explain the chart.
7. Identify the spatial and temporal aggregations in use.
8. Explain why successful sent bytes do not prove data has been stored.
9. Name one suitable tag and one tag to avoid for this metric.
10. Stop the script, record the time, and explain the subsequent gap with no new data.

The results report should include the metric name, tags, sending environment, test window, evidence at the Agent, and a Datadog query showing fresh data. If unsuccessful, clearly state the verified boundary and the missing step. Once accomplished, the learner has completed a custom metric path from source through DogStatsD to queryability, while understanding the constraints to maintain when scaling to real applications.
