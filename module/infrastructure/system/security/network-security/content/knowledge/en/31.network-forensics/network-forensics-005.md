# Detecting Beaconing and Periodic Connections in Network Forensics

## 1. What Are Beaconing and Periodic Connections?

**Beaconing** is the phenomenon where a device, application, or process repeatedly communicates with a destination at regular or near-regular intervals. In cybersecurity investigations, this behavior is often examined when a component is suspected of periodically checking in with a remote **command-and-control (C2)** infrastructure. However, **regular connection cadence does not automatically mean malware**: monitoring agents, health checks, software updaters, time synchronization, VPN keepalives, and application polling produce similar patterns.

Within the **Network Forensics** chapter of the **SECURITY_NETWORK_SECURITY** module, beaconing detection draws on data from network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networks, packet captures, proxies, and cloud infrastructure to answer:

- **Source:** which device, workload, process, and account generated the traffic?
- **Destination:** which IP, hostname, port, protocol, and service were contacted?
- **Timing:** when did activity begin, at what cadence does it repeat, and how long has it persisted?
- **Behavior:** opening new connections, sending requests, DNS queries, retries, or application heartbeats?
- **Context:** is there a scheduled task or legitimate function explaining this cadence?
- **Corroboration:** what do flows, DNS, proxies, firewalls, endpoints, and IDS show together?

The objective is to **identify candidates for investigation**, distinguish intentional C2 from legitimate background traffic, and conclude based on evidence. Periodicity alone never proves active C2, malware, or data exfiltration.

## 2. Phenomena to Distinguish

| Phenomenon | Typical Pattern | Meaning |
|---|---|---|
| **Periodic connection** | Opens multiple sessions to the same destination on a schedule | Could be legitimate or suspicious |
| **Suspected C2 beaconing** | Repeated communication paired with additional process/destination indicators | Must be verified via independent sources |
| **Health check** | Calls endpoint every minute/second | Check owner and monitoring configuration |
| **Scheduled job/updater** | Runs hourly/daily or per session | Check scheduler, jobs, and update logs |
| **Retry/backoff** | Reconnects after errors or timeouts | Can mimic periodicity in short windows |
| **Application polling** | Multiple requests over one connection | Requires request-level logs to see frequency |
| **Keepalive** | Small repeated messages within a long-lived connection | Does not necessarily create new TCP connections |
| **DNS refresh** | Repeated queries tied to cache/TTL/errors | Does not prove an application connection occurred |

**A connection is not the same as a request.** HTTP/2 multiplexes multiple streams, and WebSocket/gRPC/QUIC allow periodic traffic over long-lived connections. Conversely, a single request may trigger multiple TCP sessions due to retries or proxies. Always define the **event type** before measuring intervals.

## 3. Telemetry Sources for Finding Repeating Patterns

| Source | Useful Evidence | Limitations |
|---|---|---|
| **Firewall/NAT session logs** | 5-tuple, action, session start/end, bytes, NAT mapping | Some devices log only at session close |
| **NetFlow/IPFIX** | Flow start/end, packets, bytes, IP/port/protocol | Exporters have active timeouts splitting one connection into multiple records |
| **sFlow** | Sampled packets and counters | May miss short-lived connections |
| **DNS resolver logs** | Client, QNAME, QTYPE, RCODE, answer, TTL | Queries may not accompany every connection due to caching |
| **Proxy/CDN/API gateway** | Request time, route, host, status, request ID | TLS termination, caching, and connection reuse |
| **IDS/IPS/NDR/Zeek** | Alerts, session metadata, TLS/DNS/HTTP when parseable | Sensors may miss one direction; false positives |
| **PCAP/PCAPNG** | Packet timing, TCP flags, sizes, visible plaintext | Encryption, offloading, capture loss, large size |
| **Endpoint/EDR** | Process lineage, executable, signer, scheduled task, identity | Agents can be stopped or miss events |
| **VPN/NAC/DHCP** | Host mapping, tunnel, user, IP lease, access session | Mappings are valid only within historical windows |
| **Cloud/Kubernetes** | VPC flow, instance/pod UID, CNI policy, egress | Dynamic IPs, NAT/overlays, log aggregation |

A SIEM dashboard may aggregate multiple systems, yet **two charts sharing the same underlying feed do not constitute two independent pieces of evidence**. Record the sensor, exporter version/configuration, sampling rate, and observation point.

### 3.1. Which Sources Answer Which Questions?

**Flows/firewalls** answer which endpoint pairs exchanged traffic, how often, and how many bytes at the collection point. **DNS** identifies queried service names, though a DNS query does not confirm a TCP connection. **Proxy logs** supply HTTP-level requests when request inspection is available at the proxy. **EDR** identifies processes and task schedules. **PCAP** verifies packet order and TCP handshakes on an interface, but does not automatically decrypt TLS/QUIC or show whether payloads held sensitive data.

## 4. Defining an Observed Event

When analyzing an asset calling TCP/443, distinguish:

1. **Connection attempt:** the initial attempt to open a connection, without counting SYN retransmissions as new sessions.
2. **Established session:** an established TCP session or one confirmed established by a firewall.
3. **HTTP request:** a logical request; multiple requests can share one TCP/TLS connection.
4. **DNS query:** a single resolver lookup, which does not guarantee an HTTP connection.
5. **Application heartbeat:** a message within an existing connection; flow logs may not emit separate records.
6. **Flow export record:** a periodic record emitted by a collector/exporter; multiple records may belong to **one** long-lived connection.

A sensible candidate grouping key:

~~~text
asset_id + destination_identity + protocol + destination_port + event_type
~~~

Here, **asset_id** identifies the device/workload over time, **destination_identity** is the verified endpoint (IP:port or logical service), and **event_type** specifies what is being counted. Do not indiscriminately group all IPs of a CDN or all users behind a shared NAT public IP.

### 4.1. Normalizing Data Before Measurement

| Field | Meaning |
|---|---|
| event_time_utc | Actual event timestamp per source |
| ingest_time_utc | Timestamp when collector received the record |
| source_asset_id | Asset/workload ID at event time |
| src_ip, src_port, dst_ip, dst_port | 5-tuple with protocol, pre- or post-NAT depending on capture point |
| destination_domain | Domain with evidence linking it to the flow |
| protocol, event_type | Protocol and event category being counted |
| action, result | Allow/deny, success/fail, HTTP status if available |
| bytes_out, bytes_in, duration_ms | Size, direction, and duration per source semantics |
| sensor_id, source_system | Device/sensor and log generation method |
| connection_id, request_id | Reference keys if provided by source |

Before analysis: normalize timezones to UTC while keeping raw timestamps; check clock skew; separate event time from ingest time; deduplicate duplicate ingested records without merging real distinct connections; resolve NAT/DHCP/cloud mappings at event time; verify sampling, packet drops, exporter timeouts, timestamp resolution, and log gaps.

**Distortion example:** IPFIX exports a record every 60 seconds due to active timeout. A single 10-minute connection can emit ten records spaced 60 seconds apart. That is a **log export cadence**, not a client opening a new connection every minute.

## 5. Computing Inter-Arrival Times Between Events

Given a sequence of events with strictly increasing timestamps:

\[
t_1 < t_2 < \cdots < t_n
\]

The interval between two consecutive events is:

\[
\Delta_i=t_{i+1}-t_i,\qquad i=1,\ldots,n-1
\]

Common statistics:

| Metric | Meaning | Caution |
|---|---|---|
| Mean inter-arrival | Average interval | Easily skewed by missing records or outages |
| Median inter-arrival | Typical interval | Can mask multiple distinct cadences |
| Standard deviation | Absolute dispersion | Depends on units and period scale |
| Coefficient of variation (CV) | Relative dispersion | Low CV does not equal malicious |
| Median absolute deviation (MAD) | Median deviation robust to outliers | Needs sufficient sample size |
| Inter-arrival histogram | Identifies single or multi-modal interval clusters | Binning affects visual grouping |
| Time-of-day pattern | Repeats by hour, day, or active session | Cron/monitoring tasks are often very regular |
| Autocorrelation/periodogram | Finds repeating signals in long series | Peaks do not replace root-cause analysis |

When mean interval exceeds 0, the coefficient of variation is:

\[
CV=\frac{\sigma_\Delta}{\overline{\Delta}}
\]

where \(\sigma_\Delta\) is the standard deviation of the intervals. This metric **describes the data within the observed window**; it is not a malware probability and carries no universal threshold for all endpoints.

### 5.1. Quantitative Example

| Occurrence | UTC Time | Interval from Previous |
|---|---|---|
| 1 | 10:00:00 | — |
| 2 | 10:01:00 | 60 seconds |
| 3 | 10:02:01 | 61 seconds |
| 4 | 10:03:00 | 59 seconds |
| 5 | 10:04:00 | 60 seconds |
| 6 | 10:05:00 | 60 seconds |

For the sequence **[60, 61, 59, 60, 60]** seconds, mean = 60 seconds, median = 60 seconds, population standard deviation ≈ 0.63 seconds, and **CV ≈ 1.1%**. This demonstrates **near-regular cadence across five intervals**, yet the same pattern could come from an updater or monitoring agent. Classification requires identifying the destination, process, and approved schedule.

If one event is dropped, a 120-second gap appears. If a retry occurs, a 2-second interval appears. Avoid attributing these variations to software jitter before checking log-source health and network errors.

## 6. Looking Beyond Perfectly Uniform Intervals

Real schedules are affected by schedulers, network latency, timeouts, host sleep/wake cycles, and CPU load. Repeated traffic may:

- Hover around a typical period with a few seconds of jitter between runs.
- Consist of bursts of short requests followed by long quiet periods.
- Appear only during working hours, VPN sessions, or active service periods.
- Run hourly/daily rather than every minute.
- Contact multiple IPs of a service due to CDN/load balancing.
- Send messages over persistent HTTP/2, WebSocket, gRPC, or QUIC connections.

Compare interval distributions across multiple windows, shifts after deployments/config changes, baselines across peer hosts with the same role, and maintenance windows. Never classify solely using a fixed constant threshold.

## 7. Detection and Verification Flow

~~~mermaid
flowchart TD
    A[Select log sources and UTC window] --> B[Map assets, NAT, and endpoints]
    B --> C[Check event types, duplicates, sampling, clocks]
    C --> D[Group by asset + destination + protocol + event type]
    D --> E[Compute inter-arrival, duration, and volume]
    E --> F{Repeating pattern worth reviewing?}
    F -->|Unclear| G[Expand window or add data]
    G --> C
    F -->|Yes| H[Compare baseline and approved task schedules]
    H --> I[Correlate DNS, proxy, EDR, IDS, firewall]
    I --> J[Document bounded conclusions and preserve evidence]
~~~

These steps yield **investigative candidates**, not an automated verdict that a host is compromised. Prioritize candidates by asset sensitivity, deviation from baseline, evidence quality, and corroborating indicators.

## 8. SQL Example for Identifying Near-Periodic Connections

Assume a pipeline provides a **network_events** table with `event_time_utc` (timezone-aware timestamp), `asset_id`, `destination_id`, and `event_type`. Each row is normalized to represent a **new connection attempt**, after removing repeated flow-exporter records and SYN retransmissions. The following PostgreSQL query computes intervals per host–destination pair:

~~~sql
WITH ordered AS (
    SELECT
        asset_id,
        destination_id,
        event_time_utc,
        LAG(event_time_utc) OVER (
            PARTITION BY asset_id, destination_id
            ORDER BY event_time_utc
        ) AS previous_time
    FROM network_events
    WHERE event_type = 'connection_attempt'
      AND event_time_utc >= TIMESTAMPTZ '2026-11-28 00:00:00+00'
      AND event_time_utc <  TIMESTAMPTZ '2026-11-29 00:00:00+00'
),
intervals AS (
    SELECT
        asset_id,
        destination_id,
        EXTRACT(EPOCH FROM (event_time_utc - previous_time))
            AS interval_seconds
    FROM ordered
    WHERE previous_time IS NOT NULL
),
summary AS (
    SELECT
        asset_id,
        destination_id,
        COUNT(*) AS interval_count,
        AVG(interval_seconds) AS mean_interval_seconds,
        STDDEV_POP(interval_seconds) AS stddev_interval_seconds
    FROM intervals
    WHERE interval_seconds > 0
    GROUP BY asset_id, destination_id
)
SELECT
    asset_id,
    destination_id,
    interval_count,
    ROUND(mean_interval_seconds, 2) AS mean_seconds,
    ROUND(stddev_interval_seconds, 2) AS stddev_seconds,
    ROUND(
        stddev_interval_seconds / NULLIF(mean_interval_seconds, 0), 3
    ) AS coefficient_of_variation
FROM summary
WHERE interval_count >= 5
ORDER BY coefficient_of_variation ASC;
~~~

**How to interpret:** each result row represents a group with at least five intervals between connection attempts. Low CV ranks a candidate higher; it is **not a C2 confirmation rule**. Minimum interval count, time window, and grouping by service/destination must be tuned to the log source and environment. Grouping an entire day can mask a cadence lasting only one hour; sliding windows can be used when needed. If timestamps have only minute-level resolution, short-period analysis at second-level precision is impossible.

Sample analysis summary:

~~~json
{
  "asset_id": "WS-042",
  "destination": "203.0.113.70:443",
  "event_type": "connection_attempt",
  "event_count": 6,
  "interval_count": 5,
  "mean_interval_seconds": 60,
  "median_interval_seconds": 60,
  "cv": 0.011,
  "classification": "candidate_needs_review",
  "limitations": "Only five intervals; process identity unverified"
}
~~~

This is illustrative data. Real reports must preserve **raw event IDs**, filters, queries, detection versions, and timestamp sources so each event remains verifiable.

## 9. Supporting Signals to Check

### 9.1. Connection Size, Duration, and Outcome

Beyond intervals, examine session duration, `bytes_out`, `bytes_in`, packet counts, bidirectional ratio, TCP resets, connection success/failure, and HTTP status. A series of tiny exchanges may reflect a heartbeat or health check. Large outbound byte spikes immediately following a periodic sequence warrant investigation, yet **flow bytes alone do not prove sensitive data was taken**. File access audits, DLP, proxy, or application logs are required to verify content.

Some applications hold a TCP connection open and send periodic small requests; flow-level detection may miss that application cadence. Conversely, connection failures can generate repeated SYNs/retries mimicking a beacon if new sessions are not distinguished.

### 9.2. Destination Context

Evaluate whether the endpoint belongs to an approved software updater, monitoring service, SaaS platform, or partner. Cross-check DNS answers, visible TLS metadata, proxy hosts/routes, asset roles, and peer hosts. Threat intelligence helps prioritize, provided you check its **source, publication date, and reliability**.

Cloud/CDN IPs, uncommon domain names, or unfamiliar geolocation **do not automatically prove maliciousness**. An IP may serve multiple tenants or be reassigned over time.

### 9.3. Process and Identity Context

From EDR/host audits, examine process lineage, executable path, signer, scheduler/systemd timer/cron, account context, launch time, recent updates/deployments, and concurrent events. Managed task schedules and clearly owned processes explain many periodicities.

Higher priority belongs to sequences emerging after anomalous endpoint execution, lacking a valid owner, or accompanied by credential misuse and data-access anomalies. Conclusions still require **multiple independent sources**, not cadence alone.

## 10. False Positives and Normal Operational Baselines

| Legitimate Activity | Why It Can Repeat Regularly | Verification Sources |
|---|---|---|
| NTP/time sync | Clients sync clocks on schedule | Time service, authorized servers, policy |
| Monitoring/EDR agent | Heartbeat to management console | Agent inventory, config, logs |
| API health check | Polls endpoint health | Route, scheduler, monitoring owner |
| Backup/replication | Hourly/daily data transfers | Backup job logs, storage destination |
| Software updater | Polls versions or downloads on schedule | Signed binary, updater log, vendor endpoint |
| VPN keepalive | Maintains tunnel state | Peers, SA/tunnel logs, and protocol |
| Cloud/Kubernetes/mesh | Service probes and control-plane traffic | Pod/service identity, config, mesh logs |
| DNS cache refresh | Queries near TTL expiry or after errors | Resolver log, answer, TTL, client cache |
| Broker reconnect | Client reconnects when upstream fails | Broker log, timeout/retry policy |
| IoT/OT telemetry | Devices transmit metrics on schedule | Asset inventory, vendor protocol, owner |

Compare a host against its **historical baseline and peer group with the same role**. Laptop agents send different heartbeats than server agents; shift-based schedules differ from 24/7 services. When software versions or policies change, baselines must be updated.

Never create permanent allowlists using spoofable hostnames or User-Agents alone. Stronger exclusion evidence combines **asset + verified process + owned endpoint + managed schedule**, subject to re-verification when conditions change.

## 11. Factors That Distort Cadence and Cause Misclassification

| Issue | Effect | Verification Method |
|---|---|---|
| Flow exporter active timeout | Multiple regular records from one long connection | Connection/session ID and exporter config |
| NAT/shared public IP | Multiple hosts merged into one source | NAT mapping, DHCP, timestamps |
| Proxy connection pooling | Multiple requests inside one upstream session | Proxy request logs and traces |
| HTTP/2, WebSocket, gRPC, QUIC | Repeated messages without new TCP SYNs | Protocol-aware/app telemetry |
| Sampling or capture loss | Missing events, intervals jump to multiples | Counters, sampling rate, sensor logs |
| Error retry/backoff | Bursts of closely spaced attempts | App/TCP errors, upstream status |
| Clock skew / ingestion delay | Timestamps inverted or clumped | Event time, ingest time, NTP |
| Sleep/wake, login/session | Cadence exists only while host is active | Endpoint power/auth logs |
| Pod restarts/autoscaling | IP changes for the same logical workload | Pod UID, deployment/instance history |
| DNS cache/DoH/DoT | Missing plaintext domain queries | Authorized resolver/endpoint telemetry |
| TLS/SSH/IPsec encryption | Application payload unreadable | Metadata and logs from authorized decryption points |

Absence of connections in a PCAP at one sensor does not prove a host never communicated: wrong interface, filter, segment, traffic direction, packet drops, or routing changes may explain it. When logs are aggregated, restrict conclusions to **repeating patterns in observed data** rather than asserting exact process heartbeat timing.

## 12. Verifying Candidates with Packet Captures and Logs

### 12.1. Bounded Packet Capture

At an authorized observation point using illustrative addresses:

~~~bash
sudo tcpdump -i eth0 -nn -s 160 -c 3000 \
  -w beacon-candidate.pcap \
  'host 10.10.4.22 and host 203.0.113.70'
~~~

Choose the interface and filter based on **actual addresses at the capture point**: post-NAT sources may change; post-proxy destinations may show the proxy rather than the origin. `-s 160` caps captured bytes per packet and can truncate needed fields; `-c 3000` limits packet count and does not guarantee coverage of a long period. Record filter, timeframe, snaplen, counters, and packet drops.

### 12.2. Inspecting SYNs and Timestamps

~~~bash
tshark -r beacon-candidate.pcap \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0' \
  -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.stream
~~~

**Caution:** SYN retransmissions can be miscounted as new connections. Cross-check TCP sequence/ACK numbers, 5-tuples, and session state. **UDP/QUIC has no TCP SYN**; heartbeats inside persistent HTTP/2, gRPC, or WebSocket connections also produce no new SYNs. With TLS, ordinary PCAP cannot read URLs/paths or bodies; rely on managed proxy/access logs for HTTP details.

### 12.3. Building an Evidence Correlation Table

1. **DNS:** QNAME, answers, TTL, resolver, and timestamps if available.
2. **Firewall/NAT:** original/translated 5-tuple, action, session start/end.
3. **Proxy/LB:** request time, host/route, status, upstream, request ID, and connection pooling.
4. **EDR/host:** process identity, parent, signer, execution schedule, and generated events.
5. **IDS/NDR:** sensor location, alert, rule version, and packet/flow reference.

These sources supply only what they actually observe. For instance, a DNS query does not prove an HTTP request; WAF 403 does not prove the backend received a request; flow ACCEPT does not guarantee the application processed anything successfully.

## 13. Illustrative Scenario: Six Connections One Minute Apart

The NDR flags workstation **WS-042** for six TCP/443 connections to **203.0.113.70** within five minutes. This is a documentation-range address, not a real IOC.

~~~text
10:00:00  WS-042 -> 203.0.113.70:443  attempt #1
10:01:00  WS-042 -> 203.0.113.70:443  attempt #2
10:02:01  WS-042 -> 203.0.113.70:443  attempt #3
10:03:00  WS-042 -> 203.0.113.70:443  attempt #4
10:04:00  WS-042 -> 203.0.113.70:443  attempt #5
10:05:00  WS-042 -> 203.0.113.70:443  attempt #6
~~~

**Initial confirmation:** near-periodic activity at the sensor. **Unconfirmed:** malware, C2, underlying domain, or TLS payload content.

### 13.1. Corroboration Against Independent Sources

| Source | Hypothetical Result | Valid Conclusion |
|---|---|---|
| DHCP/inventory | IP belonged to WS-042 during that time | Source host mapping |
| Firewall/session | Six connections allowed | Firewall logged the sessions |
| DNS resolver | Queried updates.example.test prior to connections | Query observed; verify answer matches target |
| Egress PCAP | TCP/TLS handshakes observed | Packets traversed capture point |
| EDR | Enterprise software updater opened the sockets | Process context |
| Scheduler/update log | One-minute version-check schedule during test | Legitimate explanation present |
| Software inventory | Executable and owner verified | Supports benign classification |

Such cases can be deprioritized when the process, schedule, endpoint, and asset role **all align with verified configuration**. A digital signature or familiar domain alone is not enough to rule out every risk.

### 13.2. Example Requiring Higher Priority

If the repeating sequence follows an alert for executing an unverified file, paired with anomalous authentication and an unowned endpoint, there is grounds to **expand the investigation**: preserve logs/PCAP, inspect process lineage, account activity, accessed data, and peer hosts showing similar behavior. Even then, declaring "**confirmed C2**" requires matching behavioral/destination evidence, never cadence alone.

## 14. Prioritization and Detection Quality Framework

| Evaluation Area | Question |
|---|---|
| Cadence | Are there enough intervals and sufficient duration to identify regularity? |
| Baseline | Does it differ from peers in the same role or its own history? |
| Destination | Does the endpoint have an owner and explained purpose? |
| Process/identity | Are the process and schedule legitimate, and are there concurrent anomalies? |
| Network/security | Do firewall, IDS, DNS, WAF, VPN, and EDR provide supporting evidence? |
| Data quality | Were clock skew, NAT, sampling, and flow timeouts checked? |
| Impact | Does the asset hold high privileges, sit in a sensitive zone, or store critical data? |

A low-CV candidate belonging to a legitimate monitoring agent may receive low priority; a less uniform sequence backed by suspicious endpoint/identity evidence may require immediate review. Before deploying detection rules in a SOC, evaluate **coverage, false-positive rate, alert latency, minimum sample counts, and drift by asset class** using labeled data and analyst review. Changes to log sources or exporter versions can break detection logic.

## 15. Preserving Evidence and Stating Conclusion Limits

In the case file, store: raw event IDs, sources and sensors, UTC window, host/NAT mappings, queries and rule versions, sampling/dropped-packet notes, analyses performed, EDR findings, gaps, and confidence assessments. Always distinguish **raw events**, **analysis copies**, and **inferences**.

Sample manifest:

~~~yaml
case_id: INC-EXAMPLE-BEACON-042
asset_id: WS-042
window_utc:
  start: "2026-11-28T10:00:00Z"
  end: "2026-11-28T10:05:00Z"
candidate:
  destination: "203.0.113.70:443"
  event_type: connection_attempt
  event_count: 6
  mean_interval_seconds: 60
  classification: investigate
evidence:
  - firewall-session-export
  - endpoint-process-telemetry
  - pcap-egress
limitations:
  - "No HTTP payload due to TLS encryption"
  - "Need to verify DNS mapping and process identity"
~~~

Compute the hash after saving the original:

~~~bash
sha256sum beacon-candidate.pcap
~~~

Record the hash along with timestamp, collector, device, filter, storage path, and access/handoff history (**chain of custody**). A hash only verifies whether bytes match on comparison; **it does not prove raw data is accurate or complete**. PCAPs may contain tokens, payloads, and sensitive metadata; enforce scoped collection, access controls, and retention.

**Avoid overclaiming:** flow bytes do not prove confidential data was stolen; DNS queries do not prove application sessions; public IPs do not identify individuals; TLS handshakes do not guarantee request success; absence of packets at a sensor does not prove packets never existed; low CV does not equal malware.

## 16. Beaconing and Periodic Connection Investigation Checklist

- [ ] Defined investigative question, UTC window, and candidate detection source.
- [ ] Defined event type: connection attempt, session, request, DNS query, or heartbeat.
- [ ] Mapped assets accurately in time, including NAT/DHCP/pod UID/VPN where relevant.
- [ ] Grouped destinations, protocols, ports, and events consistently.
- [ ] Checked active flow timeouts, deduplication, missing events, sampling, and clock skew.
- [ ] Computed intervals, median/mean, dispersion, and volume over sufficient samples.
- [ ] Compared across multiple time windows, baselines, and same-role peer groups.
- [ ] Distinguished requests/heartbeats on long-lived connections from new connections.
- [ ] Correlated DNS, firewall, proxy, IDS/NDR, VPN, and EDR as appropriate.
- [ ] Checked job schedules, monitoring, updaters, backups, retries, and legitimate services.
- [ ] Assessed endpoints, process identities, and independent security signals.
- [ ] Documented facts, hypotheses, confidence levels, limitations, and next steps.
- [ ] Preserved raw logs/PCAPs, hashes, metadata, and access controls per policy.

Detecting **beaconing and periodic connections** begins with events over time, yet carries forensic value only when **event semantics** are understood, regularity is evaluated against operational schedules, and network telemetry is corroborated with endpoint/identity context. This approach surfaces noteworthy flows without turning every periodic task into a C2 alert, while preserving sufficient basis for independent verification.
