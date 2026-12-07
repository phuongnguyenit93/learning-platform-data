# Sending Metrics via DogStatsD Over UDP

An application can send counters, gauges, or latency observations to the Datadog Agent's DogStatsD using small datagrams. The Agent receives, aggregates, and forwards the data to Datadog. The application does not need to call the Datadog API for each metric in this model.

UDP has low communication overhead and does not require establishing a reliable connection for each send. In return, the application receives no confirmation that a metric reached the Agent or appeared in Datadog. Therefore, a successful socket-level send is only the first step of verification.

This lesson sets up a lab DogStatsD target, sends payloads using PowerShell, and verifies each hop. The focus is on valid syntax, the right address, finite tags, and understanding the limits of UDP.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the path from application to DogStatsD and from Agent to Datadog.
- Read the payload structure of counters, gauges, and histograms.
- Send one or more metrics using `UdpClient` in PowerShell.
- Choose host and port according to a host or container model.
- Explain why a successful UDP send does not prove ingestion.
- Identify protocol, parser, batching, and sampling errors.
- Verify metrics in the right organization, time range, and tags.

Prepare an isolated lab environment, Docker Compose if using the container example, a designated organization and site, a provisioned API key, and permissions to view metrics. The lab may incur custom metric or Agent usage within the organization's scope.

The values in the examples are test data. Do not use production keys, user information, or production load.

## 2. The Data Path Has Two Distinct Hops

```mermaid
flowchart LR
    A[Application or lab script] -->|DogStatsD UDP payload| B[DogStatsD in Agent]
    B --> C[Aggregation and metrics pipeline]
    C -->|Forwarded per Agent configuration| D[Datadog site / organization]
```

### Application-to-Agent Hop

The application needs to know the DogStatsD address and port and send properly formatted payloads. In this model, the application does not send an API key inside the datagram.

### Agent-to-Datadog Hop

The Agent uses the configured site, API key, and forwarding settings. Failures on this hop can still occur even after DogStatsD receives the UDP packet.

Do not send DogStatsD UDP packets directly to the Datadog API hostname expecting it to be the same endpoint. The API and the Agent's DogStatsD input use different protocols and serve different purposes.

## 3. What Does UDP Provide and What Does It Not Confirm?

With UDP, each send produces a datagram. There is no application-level acknowledgment of receipt in the basic DogStatsD UDP mechanism.

If `Send` returns the number of bytes sent, you know the data was handed off to the network stack for that operation. You do not yet know:

- Whether the Agent is listening at the destination.
- Whether the datagram was lost or blocked.
- Whether the payload can be parsed.
- Whether the receiver hit a limit or dropped data.
- Whether the data reached Datadog.

UDP also does not provide ordering or uniqueness like a reliable stream. Data can be lost, arrive out of order, or be duplicated under relevant network conditions.

### Choose an Appropriate Usage Scope

Operational metrics typically prioritize a lightweight submission path and accept the characteristics of the chosen collection mechanism. If a requirement demands a complete transaction ledger accurate to every single event, you need a recording system with suitable guarantees rather than assuming UDP telemetry provides them.

Placing the Agent close to the application and controlling the network path reduces operational risk, but it does not turn UDP into an acknowledged protocol.

## 4. DogStatsD Payload Syntax

Common format:

```text
<metric_name>:<value>|<type>|#<tag_1>,<tag_2>
```

Examples:

```text
lab.udp.requests:1|c|#env:lab,service:udp-demo,route:checkout
lab.udp.queue_depth:7|g|#env:lab,service:udp-demo
lab.udp.duration_ms:150|h|#env:lab,service:udp-demo,route:checkout
```

| Part | Meaning |
| --- | --- |
| `lab.udp.requests` | Metric name |
| `1` | Value, according to the semantics of the submission type |
| `c` | Counter: incremental count |
| `g` | Gauge: measured value |
| `h` | Histogram: a single observation to aggregate |
| `#env:lab,...` | Metric tags |

A histogram value of 150 is one observation, not 150 requests. A counter value of 1 means incrementing the event count by one under the data contract in use.

### Choose Tags That Serve Operational Questions

`env`, `service`, and normalized routes help filter or group. Avoid request IDs, user IDs, timestamps, or URLs containing transaction codes in tags across metrics.

The number of tag combinations affects the data series catalog and usage. Do not add tags simply because the information is available on the request object.

## 5. Set Up a DogStatsD Lab Accessible Only from Host Loopback

Create a dedicated lab directory containing `.env`, `.gitignore`, and `compose.yaml`.

`.gitignore`:

```gitignore
.env
.env.*
```

Sample `.env`:

```dotenv
DD_API_KEY=<api-key-cua-organization-lab>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=dogstatsd-udp-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
```

`DD_SITE` must match your actual organization. EU is only an example; for another site, use its confirmed value. Do not put the web UI URL into the site value.

The API key should be provisioned through an appropriate secret management mechanism. A local `.env` file holds sensitive data and is not a complete secret management solution; protect read permissions and do not share its contents.

`compose.yaml`:

```yaml
services:
  agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_chon_Agent_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key}'
      DD_SITE: '${DD_SITE:?Can_xac_nhan_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Can_dat_hostname_lab}'
      DD_ENV: lab
      DD_TAGS: "project:dogstatsd-udp-lab purpose:training"
      DD_DOGSTATSD_PORT: "8125"
      DD_DOGSTATSD_NON_LOCAL_TRAFFIC: "true"
      DD_APM_ENABLED: "false"
      DD_LOGS_ENABLED: "false"
    ports:
      - "127.0.0.1:18125:8125/udp"
```

Port 18125 on host loopback is mapped to UDP 8125 inside the container. Choosing a distinct host port makes the lab easy to identify and reduces the chance of colliding with an existing Agent.

`/udp` is a critical part of the port declaration. Publishing a TCP port with the same number does not create a UDP path.

`DD_DOGSTATSD_NON_LOCAL_TRAFFIC=true` allows DogStatsD to accept traffic entering the container over the corresponding network. Host publishing scope in this example is restricted to `127.0.0.1`.

No Docker socket, host filesystem mount, or `privileged` mode is needed for this lab metrics path. The image tag is an example; record the tested version or digest if reproducibility is required.

## 6. Start Up and Record Status Before Sending

From the lab directory:

```powershell
docker compose -p dogstatsd-udp-lab config --quiet
docker compose -p dogstatsd-udp-lab up -d
docker compose -p dogstatsd-udp-lab ps
docker compose -p dogstatsd-udp-lab exec agent agent status
```

Run the config validation in quiet mode without printing interpolated contents to avoid exposing the API key.

Confirm the container is not restarting repeatedly, DogStatsD input is enabled, and there are no ongoing forwarding errors. Exact section and field names in status depend on the version; focus on packet reception, parsing, and forwarding.

Do not treat the `running` container state as proof that the entire metrics path works. This is only the initial process and configuration check.

## 7. Send a Counter Using PowerShell

Example using .NET's built-in `UdpClient`:

```powershell
$dogstatsdHost = '127.0.0.1'
$dogstatsdPort = 18125
$metricLine = 'lab.udp.requests:1|c|#env:lab,service:udp-demo,route:checkout'
$metricBytes = [System.Text.Encoding]::UTF8.GetBytes($metricLine)
$udpClient = [System.Net.Sockets.UdpClient]::new()

try {
    $sentBytes = $udpClient.Send(
        $metricBytes,
        $metricBytes.Length,
        $dogstatsdHost,
        $dogstatsdPort
    )
    Write-Output ('Accepted by local UDP send: ' + $sentBytes + ' bytes')
}
finally {
    $udpClient.Dispose()
}
```

The message intentionally says "local UDP send" rather than claiming Datadog received it. Continue checking the Agent and the metric in Datadog.

The script contains no API key. The Agent gets the key from its own environment to send data onward.

### Why Not Use Test-NetConnection to Prove UDP Reception?

A TCP test to the same port number does not verify UDP input. Likewise, sending an HTTP request with `curl` does not test the DogStatsD UDP protocol.

With unacknowledged UDP, reliable verification requires combining receiver status with end-to-end data results.

## 8. Send a Small Multi-Line Batch

DogStatsD supports multiple metric lines in one datagram with proper syntax. For example:

```powershell
$metricLines = @(
    'lab.udp.requests:2|c|#env:lab,service:udp-demo,route:checkout'
    'lab.udp.queue_depth:7|g|#env:lab,service:udp-demo'
    'lab.udp.duration_ms:150|h|#env:lab,service:udp-demo,route:checkout'
)

$payload = $metricLines -join "`n"
$payloadBytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
$udpClient = [System.Net.Sockets.UdpClient]::new()

try {
    [void]$udpClient.Send(
        $payloadBytes,
        $payloadBytes.Length,
        '127.0.0.1',
        18125
    )
}
finally {
    $udpClient.Dispose()
}
```

In this example, each line has its own name, value, type, and tags. Use an actual newline character; do not concatenate literal `\n` characters assuming the parser will treat them as delimiters.

Batching can reduce datagram count and send-call overhead. However, a single lost packet can also drop multiple metrics contained in that packet.

### Keep Datagrams Small

Payload limits depend on the receiver, configuration, and network path. Overly large packets may be dropped or require fragmentation, making operations harder.

Do not pack tens of thousands of lines into one packet just because UDP has a large theoretical limit. Use bounded batching from a supported client and measure actual behavior.

## 9. Choose the Address Based on Topology

| Where the app sends from | Target matching the example model | What to understand |
| --- | --- | --- |
| Script on the lab host | `127.0.0.1:18125` | Goes through the published UDP port on the host |
| Container on the same Compose network as Agent | Agent service name and in-container port, such as `agent:8125` | Do not treat the host port as a mandatory internal port |
| App and Agent sharing a network namespace | Loopback address and configured port | Verify they genuinely share the same network scope |
| Agent on another node or machine | Address deployed for that setup | Requires appropriate network policy and path protection |

`agent` is a service name resolvable within the corresponding Compose network, not a hostname valid on every machine.

`localhost` inside an application's own container usually points to that container itself. If the Agent is in another container, use the address appropriate for the shared network or chosen deployment pattern.

Some client libraries read variables such as host or port from the environment; support depends on the library. The PowerShell script in this lesson uses values explicitly assigned in the script and does not automatically read another client's variables.

## 10. Confirm the Agent Receives and Parses Data

After sending, check again:

```powershell
docker compose -p dogstatsd-udp-lab exec agent agent status
```

Distinguish the following signals:

- Datagram reception activity is present.
- Payloads are parsed into metrics.
- No errors or limits affect the test batch.
- The forwarding pipeline has no ongoing errors.

If counters are shown, compare before and after within the same process. Field names and counter scopes depend on the version. A total since Agent startup does not by itself prove the specific lab metric just sent was received.

If Agent logs are needed:

```powershell
docker compose -p dogstatsd-udp-lab logs --tail=100 agent
```

Inspect and mask sensitive data before sharing. Do not print the full environment or rendered configuration because they contain secrets.

A datagram can arrive while its payload has the wrong type or invalid formatting. Separate the question of receiving packets from successfully creating metrics.

## 11. Confirm the Metric in Datadog

Open the right site and organization. Select a time range covering when you sent the data and search for:

```text
lab.udp.requests
lab.udp.queue_depth
```

For the histogram, look for metrics derived from:

```text
lab.udp.duration_ms
```

Actual names and suffix lists depend on histogram configuration. You may see results such as `.avg`, `.max`, or `.count`.

Filter by:

```text
env:lab
service:udp-demo
```

Verify the `project` tag if the pipeline attached it per Agent configuration. Do not assume every container metadata tag automatically appears on custom metrics; enrichment requires the right origin detection mechanism.

### Read Metric Types Correctly

DogStatsD counters can be normalized into rates in Datadog. A value below 1 on a chart does not necessarily mean lost events; it may be events per second in the window.

The `queue_depth` gauge represents the value collected under gauge semantics, not the number of new items over the entire interval.

The `duration` histogram receives observations. `.count` relates to observation count per the mapping, not total milliseconds.

If you need to reconcile the total counter for a test, account for the interval, rollup, representation, and which payloads were actually received. Do not expect packets to always fall into the same flush window.

## 12. Sampling Is Not an Arbitrary Value-Reduction Flag

A counter payload can declare a sample rate using supported syntax:

```text
lab.udp.requests:1|c|@0.1|#env:lab,service:udp-demo
```

In this counter flow, the sample rate indicates that sampling was already performed on the sender side at the corresponding rate, so the receiver interprets and scales the count using the supported mechanism.

If you still send every event while attaching `@0.1`, the data may be multiplied under the sampling assumption and become inaccurate.

### Key Points to Keep Clear

- Do the metric type and client support the sampling method being used?
- Who performs the sampling?
- Is the result an estimate or a complete count?
- Does variance at low traffic affect alerts?

Sampling can reduce send volume, but it does not automatically reduce tag combinations if you still emit unbounded tag values. Do not use a request ID and expect sample rate to solve overall cardinality.

For initial collection, using a small unsampled set is usually easier to verify.

## 13. Integrating into a Real Application

Raw UDP scripts help explain the protocol. For long-term integration, supported clients can provide batching, socket management, and appropriate operational options.

Design the telemetry path with a clear resource budget. Sending observations should not inadvertently stall business requests for too long due to DNS, internal queues, or error handling.

At the same time, do not silently discard all telemetry errors with no visibility. Monitor client or Agent health as suited to your model so you know when observability is degraded.

Keep stable:

```text
Metric names and units.
Submission type semantics.
Allowed tag list.
Agent target per environment.
Batching and sampling limits if used.
```

If multiple clients emit the same metric name with different semantics or types, the data becomes hard to interpret. Manage metric contracts alongside application code.

## 14. Troubleshooting Common Issues

| Symptom | Check next |
| --- | --- |
| Send reports no error but no metric appears | UDP input, address, port, parsing, and forwarding pipeline |
| Containerized Agent receives no packets | Was `/udp` published, is the host port right, and is non-local traffic enabled? |
| App container sends to localhost | Is it pointing to the app container itself instead of the Agent? |
| Packets received but parser errors occur | Are `:`, `|`, type, numbers, and newline characters valid? |
| Other metrics work but a histogram is missing | Search for derived metrics and check aggregation configuration |
| Counter differs from expected request count | Rate/count units, window, sampling, and UDP completeness |
| Changing host variable has no effect | Which configuration does the client or process actually read? |
| Agent receives data but Datadog is empty | Site, API key, forwarding, organization, time range, and tags |
| Usage grows rapidly | Dynamic tags, many derived metrics, or duplicate senders |

Do not send secrets to an unconfirmed hostname, do not open the DogStatsD port broadly just to test, and do not use a TCP check as end-to-end UDP evidence.

## 15. Completion Criteria and Lab Cleanup

Complete when you have:

- Sent a counter payload and a small batch to the right address.
- Evidence that the Agent received and processed them within the test window.
- Located the metrics in the target organization with lab tags.
- Explained counter/rate, gauge, and derived histogram metrics.
- Identified UDP's lack of ACK and data-loss risks.

Record the Agent image version, time window, and queries used to verify; do not record the API key.

Stop the project from the lab directory:

```powershell
docker compose -p dogstatsd-udp-lab down
```

Data already sent to Datadog remains subject to the organization's retention policy. Manage lab keys and secret files according to procedure when no longer in use.

## 16. Thought Exercise

An application in a container sends to `127.0.0.1:18125`. The Agent is in another container on the same network, with host port published as `127.0.0.1:18125:8125/udp`. The send command reports no errors, yet Datadog shows no metric.

Answer the following:

1. Why might the address used for a host script be wrong for an application container?
2. Which destination should be considered when two containers share a network?
3. What evidence is needed on the Agent to distinguish unreceived packets from malformed payloads?
4. Why does a TCP test on the same port not answer the question?
5. If the Agent received the data but Datadog has none, which hop needs to be checked?

Next, the application sends every request while adding `@0.1` to reduce load:

6. Which assumption of sample rate is being violated?
7. Why can a request ID tag still create high cardinality?
8. How would you revise the test to verify counts using a small set?

Your answer meets the standard when it separates topology, protocol, parsing, forwarding, and metric semantics—never treating a successful `Send` as complete verification.

## 17. Self-Check

1. What are the two main hops in the DogStatsD-via-Agent path?
2. Why does the application not need an API key in the UDP payload in this model?
3. What does the returned sent-byte count confirm, and what does it not confirm?
4. How do counter, gauge, and histogram interpret the value field differently?
5. Why must `/udp` be declared when publishing a Docker port?
6. What does batching help with, and what is its trade-off?
7. What sampling behavior must the sample rate match?
8. Why can a counter in the UI have per-second units?
9. What evidence confirms that a metric traveled all the way to Datadog?

Answer using a concrete payload and each hop of the data path. This approach helps you emit lightweight, verifiable custom metrics while keeping the limits of UDP transmission clear.