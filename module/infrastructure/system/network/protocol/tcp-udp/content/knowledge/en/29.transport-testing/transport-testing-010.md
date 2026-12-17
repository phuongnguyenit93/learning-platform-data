# Saving Configurations, PCAPs, Metrics, and Reproduction Steps

A TCP/UDP test result has lasting value only when others can understand the conditions that produced it and rerun the test in an equivalent environment. Saying "TCP reached 700 Mb/s" or "UDP lost 2% of packets" is insufficient for comparisons without addresses and direction, RTT, MTU, stream count, payload size, duration, endpoint configuration, tool versions, and collected evidence.

Save each run as an **identifiable test run**, containing a manifest describing the environment, execution commands/scripts, PCAPs if needed, metrics, logs, results, and artifact checksums. Keep originals immutable; if sensitive data must be redacted, create a separate sanitized copy and document what was changed. When reproducing, change one factor at a time and compare identical metrics over matching time windows.

The goal is preserving enough context to answer three questions: what exactly ran, where and how results were measured, and what someone else must do to verify those results.

## 1. What Should a Test Run Contain?

A minimal transport-testing evidence bundle should include:

| Component | What to Save | Questions Answered |
|---|---|---|
| Test manifest | ID, timestamps, goal, endpoints, direction, protocol, workload, config | Which test ran? |
| Environment snapshot | OS/kernel, NIC/driver, link speed, MTU, routes, CPU/memory, proxy/VPN | What were the environmental conditions? |
| Tool and command | Tool versions, command lines, scripts, exit codes | How was it executed? |
| PCAP/PCAPNG | Captures at client/server/gateway, interfaces, and filters | Which packets were seen at the capture point? |
| Metrics | Throughput/goodput, RTT, loss, jitter, retransmissions, CPU, queues | What were the quantitative results? |
| Logs | Tool stdout/stderr, service logs, relevant firewall/NAT logs | Did any errors or changes occur mid-run? |
| Analysis | Findings, limitations, unverified hypotheses | What do the results mean? |
| Checksums | SHA-256 of artifacts | Were files altered after collection? |

If a test only needs to verify a simple bug, a PCAP may not be required. When investigating packet loss, handshakes, retransmissions, or NAT, captures at relevant vantage points are usually vital evidence. Document why captures were omitted if skipped.

## 2. Naming and Directory Structure for Each Run

Every run should have a unique ID that is easy to reference in tickets, reports, and filenames. You can combine test name, UTC timestamp, and iteration number:

```text
tcp-throughput-20261211T091500Z-run03/
  manifest.yaml
  README.md
  commands/
    client.sh
    server.sh
  environment/
    client.txt
    server.txt
    route-client.txt
    route-server.txt
  captures/
    client.pcap
    server.pcap
    gateway-wan.pcap
    gateway-lan.pcap
  metrics/
    iperf3-tcp.json
    interface-before.txt
    interface-after.txt
    socket-state.txt
    application-metrics.csv
  logs/
    client.stdout.txt
    client.stderr.txt
    server.log
  analysis/
    findings.md
    checksums.sha256
```

This exact layout is not mandatory. What matters is giving each test run its own directory, meaningful filenames, and ensuring every artifact cited in the report points to the exact run ID.

Avoid generic filenames like `final.pcap` or `latest.json` if they could be overwritten. For a new run, create a new run ID or explicit revision name.

## 3. Writing a Test Manifest

A manifest is a structured record of execution conditions. Use YAML, JSON, TOML, or another machine-readable format so runs can be diffed programmatically.

Example manifest:

```yaml
test_run:
  id: tcp-throughput-20261211T091500Z-run03
  title: TCP single-stream throughput baseline
  started_at_utc: "2026-12-11T09:15:00Z"
  operator: network-test-team
  purpose: "Compare TCP throughput before and after route change"

endpoints:
  client:
    hostname: client-lab-01
    os: "Linux 6.x"
    interface: eth0
    address: "192.0.2.10"
  server:
    hostname: server-lab-01
    os: "Linux 6.x"
    interface: eth0
    address: "192.0.2.20"

transport:
  protocol: TCP
  destination_port: 5201
  direction: client-to-server
  streams: 1
  duration_seconds: 30
  warmup_seconds: 3
  payload_or_buffer: "iperf3 default"

path:
  client_mtu: 1500
  server_mtu: 1500
  vpn: false
  proxy: false
  nat_or_firewall: "lab gateway gw-01"

measurement:
  primary_metric: receiver_throughput
  additional_metrics:
    - rtt
    - retransmissions
    - cpu_utilization
  capture_points:
    - client:eth0
    - server:eth0

tools:
  iperf3: "version recorded in environment files"
  tcpdump: "version recorded in environment files"

artifacts:
  capture_files:
    - captures/client.pcap
    - captures/server.pcap
  result_files:
    - metrics/iperf3-tcp.json
```

Addresses in this example belong to documentation ranges for illustration; replace them with real lab endpoints. Never store passwords, private keys, tokens, or secrets in manifests. If credentials must be referenced, record the secret manager/key reference and handle permissions separately per policy.

The manifest must reflect what actually ran. If a field was not measured, record `not-collected` or omit it per agreed schema; never fill in guessed numbers.

## 4. Capturing Environment Configuration

TCP/UDP performance depends on both endpoints and the path between them. Snapshot configuration before running, especially for before/after comparisons.

### Endpoint Details

- Hostname/role and operating system.
- Kernel version or Windows build.
- CPU model, core count, RAM, and background load.
- NIC/interface, driver, firmware, and link speed/duplex.
- MTU, VLANs, bonding/teaming, and virtual interfaces.
- IP addresses, subnets, default gateways, and relevant routes.
- VPNs, tunnels, proxies, NAT, firewalls, or load balancers traversed.
- TCP congestion control, socket buffers/autotuning, and offloading where relevant.

### Linux: Read-Only Snapshot

```bash
date -u
uname -a
ip -br address
ip route
ip -s link
ethtool eth0
ethtool -i eth0
ss -s
nstat -az
```

Replace `eth0` with the actual interface. Some commands may require elevated privileges or corresponding packages. Save raw outputs along with collection timestamps; note any command that failed to run and why.

### Windows: Read-Only Snapshot

```powershell
(Get-Date).ToUniversalTime()
Get-ComputerInfo
Get-NetIPConfiguration
Get-NetRoute
Get-NetAdapter |
  Format-List Name, InterfaceDescription, Status, LinkSpeed
Get-NetAdapterStatistics
Get-NetTCPSetting
```

Available fields depend on Windows version and current permissions. If a cmdlet is unavailable or omits expected fields, document that rather than guessing.

### Recording Path State

Measure baseline RTT and capture routes on both ends. If multiple paths or policy routing exist, save the exact route selected for the target endpoint. Record MTU on interfaces and tunnels; matching MTUs on two endpoints do not guarantee the full Path MTU matches.

Capture state before and after the test to compute counter deltas. A cumulative counter total cannot isolate test traffic if cross-traffic shared the same window.

## 5. Saving Reproducible Command Lines and Scripts

Save the exact executed command line, working directory, tool versions, non-sensitive environment variables, exit code, and start/end timestamps. When running scripts, archive the exact script executed—not a command snippet reconstructed from memory after an incident.

Example TCP command with iperf3:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -J \
  > metrics/iperf3-tcp.json
```

Reverse direction:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -R -J \
  > metrics/iperf3-tcp-reverse.json
```

Four parallel streams:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -P 4 -J \
  > metrics/iperf3-tcp-p4.json
```

UDP example:

```bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -J \
  > metrics/iperf3-udp.json
```

Document clearly that `-b` is the sender's offered bitrate; compare it against receive rate, loss, and jitter reported at the receiver. For TCP, record stream count, duration, warm-up, direction, and receiver results. Never merge single-stream and four-stream outputs into a single figure.

### Saving stdout, stderr, and Exit Codes

When executing scripts, capture stdout and stderr separately if supported. Non-zero exit codes must be logged and explained; the mere presence of a JSON file does not mean the test succeeded cleanly.

A shell wrapper can log timestamps and exit code:

```bash
#!/usr/bin/env bash
set -u

date -u +"start=%Y-%m-%dT%H:%M:%SZ"
iperf3 -c 192.0.2.20 -t 30 -O 3 -J \
  > metrics/iperf3-tcp.json \
  2> logs/iperf3-tcp.stderr.txt
result=$?
printf 'exit_code=%s\n' "$result"
date -u +"end=%Y-%m-%dT%H:%M:%SZ"
exit "$result"
```

This script is a Bash example; PowerShell/Windows environments need an equivalent wrapper. Never pass secrets on command lines, as process lists, shell histories, or logs can expose them.

## 6. Collecting PCAP/PCAPNG at the Right Places and Times

PCAP/PCAPNG captures provide packet evidence at a capture point. `tcpdump` normally writes classic PCAP format; Wireshark/Npcap and some other tools can write PCAPNG. Always record:

- Host and interface.
- Capture start/end timestamps and timezone.
- Capture filter and snap length.
- Tool/version and capture drop counters.
- Whether the capture point sits before or after NAT, firewall, proxy, or tunnel.
- Any offloading or SPAN/mirror ports affecting observation.

### Capturing with tcpdump

Example capturing TCP, UDP, and ICMP on a lab interface:

```bash
sudo tcpdump -i eth0 -nn -s 0 -B 4096 \
  -w captures/endpoint.pcap \
  '(tcp or udp or icmp or icmp6)'
```

This filter is broad and can produce large files. In a lab, you can narrow by host/port to shrink size, but when investigating PMTUD or path errors, avoid filtering out ICMP errors sent from intermediate router addresses.

After stopping capture, record tcpdump's final session stats, especially packets dropped by the kernel. If the capture process is killed abruptly, the tail of the file may be truncated or unflushed.

### Capture Rotation

For long tests, rotate files by time or size to avoid a single massive file. For example, tcpdump supports time-based rotation:

```bash
sudo tcpdump -i eth0 -nn -s 0 \
  -G 300 -W 12 \
  -w 'captures/trace-%Y%m%d-%H%M%S.pcap' \
  '(tcp or udp or icmp or icmp6)'
```

In this example, files rotate every 5 minutes with file count capped by `-W`. Exact rotation behavior depends on tcpdump/libpcap versions; verify the actual generated files afterward. Ensure test duration does not exceed the ring retention if you need the entire trace.

### Where Should You Capture?

| Point | Purpose |
|---|---|
| Client NIC | Confirm packets observed on client send/receive side |
| Server NIC | Confirm packets reached endpoint and responses were emitted |
| Gateway WAN | Observe pre/post-NAT tuples depending on capture placement |
| Gateway LAN | Confirm packets forwarded past firewall/DNAT |
| Proxy ingress/egress | Distinguish client–proxy connection from proxy–backend connection |

Not every test requires capturing at every point. Pick capture points driven by your hypothesis and note explicitly which points lack data.

## 7. Saving Metrics Aligned with PCAP Timeframes

Metrics should span the same time window as captures. At minimum, record:

- Receiver TCP throughput and stream count.
- UDP offered bitrate, receive bitrate, datagram loss, and jitter.
- RTT p50/p95 or min/median/max depending on the tool.
- TCP retransmissions, RTO, `cwnd`, and `rwnd`/zero-window if observable.
- Interface RX/TX bytes, packets, errors, and drops.
- CPU, memory, disk I/O, and process/thread counts on both endpoints.
- Application goodput or completed operation counts.
- Queue depth, socket `Recv-Q`/`Send-Q`, and worker queues if relevant.

### Recording Before/After Counters

Read interface counters right before and right after the test to compute deltas. Example on Linux:

```bash
ip -s link show dev eth0 > metrics/interface-before.txt
# Run the transport test here
ip -s link show dev eth0 > metrics/interface-after.txt
```

Counter deltas can still include unrelated traffic sharing the interface. If you need to isolate the test flow, use flow telemetry, socket counters, or captures filtered by endpoint/port.

### Separating Throughput and Goodput

State clearly which layer each measurement reflects:

- Interface/link throughput: bytes/bits crossing the interface point per counter definition.
- IP/transport throughput: bytes at the IP/TCP/UDP layers.
- Application goodput: fresh, valid payload bytes actually accepted by the receiving application.

Do not label every Mb/s number as "goodput." If the application has message IDs, strip duplicates and invalid messages before computing useful payload.

## 8. Time Synchronization and Artifact Correlation

When correlating captures across multiple machines, timestamps must be comparable. Use NTP or PTP according to required precision and log clock sync status. NTP suffices for many general tests but may be too coarse for tiny one-way latencies; when high precision is needed, use appropriate hardware timestamping/PTP.

Record ISO 8601 UTC timestamps in the manifest while using monotonic durations inside scripts to measure elapsed time on a single host. Wall clocks can jump due to adjustments; monotonic clocks are safer for internal timeouts and durations.

To link logs with PCAPs:

- Use the same test run ID across all files and logs.
- Log application-layer request IDs or message IDs if supported by the protocol.
- Record start/end timestamps of each test iteration.
- Save actual ports and endpoints; ephemeral source ports change across runs.
- Record NAT/conntrack mappings or proxy request IDs when tuples are rewritten.

If clocks between two machines are skewed, document the estimated offset and uncertainty. Never compute one-way latency by subtracting timestamps from unsynchronized hosts.

## 9. Verifying Artifacts and Generating Checksums

After collection, generate checksums to detect file corruption or modification during copying, uploading, or archiving.

Linux:

```bash
sha256sum manifest.yaml captures/* metrics/* logs/* \
  > analysis/checksums.sha256
```

Windows PowerShell:

```powershell
Get-ChildItem manifest.yaml, captures, metrics, logs -File -Recurse |
  Get-FileHash -Algorithm SHA256 |
  Format-Table Path, Hash -AutoSize
```

Store checksum output inside `analysis/` or the manifest. If you later produce an anonymized version, compute separate checksums for the processed version and retain linkage to the original artifacts per policy. Checksums prove current files match recorded digests; they do not prove captures are complete or measurements are valid.

After finishing the test:

1. Verify every file listed in the manifest exists and has a sensible size.
2. Open PCAP/PCAPNG files briefly with Wireshark or `tshark`.
3. Confirm captures contain packets covering the test window.
4. Check capture drop counters and ensure files are not truncated.
5. Confirm JSON/CSV outputs parse cleanly and contain final summaries.
6. Generate checksums once all artifacts are finalized.
7. Document missing or corrupted artifacts; never silently omit them.

## 10. Protecting Sensitive Data in PCAPs and Logs

Packet captures can contain:

- Cookies, authorization headers, API tokens, or login credentials.
- Business payloads, personal data, and file contents.
- DNS queries, internal hostnames, IP addresses, and topology.
- TLS/QUIC metadata, timing, and traffic sizes.
- Unencrypted content from legacy protocols.

Before capturing, define purpose, scope, authorized viewers, storage location, and retention period. Capture only necessary interfaces, endpoints, and time windows. Restrict file permissions, encrypt storage/transit if policy requires, and delete according to approved retention schedules.

### Anonymizing While Preserving Analytical Value

Never modify the original PCAP. If sharing is required, generate a sanitized copy and document:

- Tool and version used for sanitization.
- Modified fields: IPs, ports, payloads, hostnames, or headers.
- Consistent mapping rules so the same endpoint maps to the same pseudonym within a trace set.
- Which fields were stripped or truncated.
- Potential impacts on checksums, protocol validation, and flow correlation.

Altering addresses, ports, or payloads can invalidate checksums, break NAT correlation, or prevent traces from replaying faithfully. Sanitized copies are suitable for permitted analysis sharing, not always as inputs for verbatim replay. Store mapping keys separately, restrict access, and keep secrets out of reports.

## 11. Writing Reproduction Steps

Another engineer must be able to rerun the test without guessing. A test run's `README.md` should cover:

1. Purpose and symptoms to reproduce.
2. Endpoint diagram and transmission direction.
3. Prerequisites: privileges, packages, services, routes, and firewall policies.
4. Tool and OS versions.
5. Required pre-run configuration.
6. Server and client commands in exact execution order.
7. Duration, warm-up, repetition count, and cooldown intervals.
8. Where artifacts are written.
9. Expected outcomes and acceptance thresholds.
10. Safe cleanup and environment restoration steps if the test altered settings.

Short example instructions:

```text
1. On server 192.0.2.20, run: iperf3 -s
2. On client 192.0.2.10, start packet capture on eth0.
3. Run single-stream TCP for 30 seconds, omitting 3 seconds warm-up.
4. Save JSON output to metrics/iperf3-tcp.json.
5. Save captures and capture-drop counters.
6. Repeat 5 times, assigning each run its own run ID.
7. Compute median receiver throughput and report p5/p95 if sample count suffices.
8. Compare RTT, retransmissions, CPU, and interface drops across runs.
```

Replace illustrative addresses with confirmed lab addresses. Never run tests on production systems or unauthorized networks if they generate substantial load.

## 12. Controlled Reproduction: Changing One Factor at a Time

When testing a hypothesis, hold other conditions fixed and vary one parameter:

| Hypothesis | Variable to Change | Metrics to Track |
|---|---|---|
| Single TCP flow is per-flow limited | Compare 1 stream vs. multiple streams | Receiver throughput, `cwnd`, RTT |
| RTT limits throughput | Compare two endpoints/routes with different RTTs but same known capacity | BDP, throughput, latency |
| Slow receiver read loop | Compare normal receiver workload vs. minimal consumer in lab | `rwnd`, zero window, `Recv-Q`, CPU |
| Packet loss hurts speed | Inject controlled loss in an authorized lab | Retransmissions, RTO, `cwnd`, throughput |
| MTU/PMTUD issue | Vary payload sizes/MTU in a lab environment | Packet sizes, ICMP, retransmissions, completion |
| UDP sender outpaces receiver | Step offered bitrate up gradually | Receive rate, loss, jitter, CPU |

Record baseline values, new values, and timestamps of changes. Do not change MTU, congestion control, socket buffers, and stream counts simultaneously and claim which factor drove an improvement.

If loss/delay emulation is required, run it only in labs or authorized environments with load caps and rollback procedures. Document exact emulation commands, target interface/queue, and post-test removal.

## 13. Repetitions and Reporting Results

Any single run can be skewed by cross-traffic, CPU scheduling, caching, warm-up, thermal throttling, or transient network state. For quantitative benchmarks, run multiple iterations under identical conditions.

Reports should include:

- Valid run count and reasons any failed runs were excluded.
- Median throughput/goodput.
- Min/max or percentiles suited to sample count.
- Accompanying RTT and loss/retransmission figures.
- Direction and stream count.
- Whether environmental conditions changed.
- Confidence intervals or spread if statistically appropriate.

Do not cherry-pick the single fastest run. If one run suffered capture drops, tool errors, or unexpected CPU saturation, flag it and explain how it was handled; never delete artifacts such that reviewers cannot inspect them.

## 14. Post-Run PCAP and Metrics Analysis

Keep original artifacts untouched and write analysis outputs to a separate directory.

Useful `tshark` commands:

```bash
# Packet statistics in 1-second buckets
tshark -r captures/client.pcap -q -z io,stat,1

# List TCP retransmissions flagged by Wireshark
tshark -r captures/client.pcap \
  -Y 'tcp.analysis.retransmission' \
  -T fields -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.seq -e tcp.ack

# Export conversation statistics
tshark -r captures/client.pcap -q -z conv,tcp
```

TCP analysis labels are heuristics derived from the capture at hand. If a capture dropped packets or covers only one side, interpret labels cautiously and cross-check against the peer's trace.

Record `tshark`/Wireshark versions and exact commands used. If filtering into a derived PCAP file, document the filter and preserve the original.

## 15. Writing Verifiable Findings

Findings should separate three levels:

- **Observed:** direct facts in artifacts—e.g., "client capture recorded three SYNs in 5 seconds; zero SYN-ACKs recorded."
- **Inferred:** plausible explanation not yet proven—e.g., "responses may be dropped on the return path or never reach the capture point."
- **Verified cause:** backed by boundary evidence—e.g., "WAN gateway received SYN, firewall counter incremented on the matching drop rule, zero packets appeared on LAN egress in the same test run."

Every key finding should cite:

- Run ID.
- Artifact filename.
- Timestamp or packet number/stream ID.
- Metric and time window.
- Command/tool version that produced the output.
- Observation limits and missing data.

Avoid writing vague claims like "the network is broken" when evidence only shows one client received no response. State the exact verified scope and location.

## 16. Checklist Before Closing a Test Run

### Before Running

- [ ] Unique run ID and clear objective defined.
- [ ] Manifest records endpoints, direction, protocol, workload, and measurement boundary.
- [ ] OS/kernel, NIC/driver, link speed, MTU, routes, and middleboxes recorded.
- [ ] Tool versions and commands/scripts saved.
- [ ] Primary metrics and time windows defined.
- [ ] Capture points, filters, snap length, and retention selected.
- [ ] Sensitive data handling and artifact permissions defined.

### During the Run

- [ ] UTC start/end timestamps recorded.
- [ ] stdout, stderr, and exit codes captured.
- [ ] Captures running on right interfaces with capture drops monitored.
- [ ] Metrics collected over the matching time window.
- [ ] Cross-traffic, CPU saturation, or environment shifts noted.
- [ ] No simultaneous multi-variable config changes made.

### After Running

- [ ] PCAPs verified readable and spanning the test window.
- [ ] Capture drops, interface drops, and file truncation checked.
- [ ] JSON/CSV/logs verified complete with valid tool exit codes.
- [ ] SHA-256 checksums generated for artifacts.
- [ ] Findings written distinguishing observed, inferred, and verified causes.
- [ ] Reproduction steps, expected results, and cleanup clearly documented.
- [ ] Originals archived immutably; sanitized copies created separately if sharing.

## 17. Sample README Template for a Test Run

Use a template like this inside the run directory:

```markdown
# Test run: <RUN_ID>

## Objective
<Question or symptom to test>

## Topology and Endpoints
- Client:
- Server:
- Gateway/NAT/proxy:
- Direction:
- Protocol/port:

## Environmental Conditions
- OS/kernel:
- NIC/driver/link speed:
- MTU/route:
- Baseline RTT:
- Cross-traffic:

## Execution Steps
1. <Server start command>
2. <Capture commands>
3. <Client run command>
4. <Repetition count and warm-up>

## Metrics
- Primary:
- Secondary:
- Measurement point:
- Time window:

## Artifacts
- Manifest:
- PCAP:
- Tool output:
- Environment snapshots:
- Checksums:

## Results
<Measurements, units, run count, median/percentiles>

## Findings
- Observed:
- Inferred:
- Verified:
- Limitations:

## Reproduction and Cleanup
<Steps to reproduce and restore the environment>
```

This template helps readers quickly locate objectives, conditions, artifacts, and reproduction steps. Add fields as needed without dropping details critical to comparability.

## 18. Misconceptions to Avoid

**"Saving only the PCAP is enough to reproduce."** False. A PCAP omits full endpoint configs, workloads, tool versions, routes, application state, and cross-traffic.

**"iperf3 JSON explains itself."** False. You still need direction, stream count, duration, warm-up, version, endpoints, and environmental conditions.

**"Checksums prove a capture is complete and accurate."** False. SHA-256 only verifies a file hasn't changed relative to the recorded digest; it does not prove zero capture drops or correct placement.

**"Two PCAPs can be aligned by timestamp alone."** False if clocks are skewed or NAT/proxies rewrite tuples. You need synchronized clocks, sequence/ACKs, mappings, and application IDs.

**"Anonymizing addresses never affects analysis."** Not always true. Rewriting IPs/ports can break flow correlation, checksums, or NAT mappings; document all transforms and keep originals per policy.

**"The single highest benchmark run is representative."** False. Repeat runs, report medians/spread, and explain any excluded runs.

**"No PCAP means no evidence."** False. Metrics, socket counters, application logs, and interface counters carry real weight; simply document the limitation when captures are missing.

## 19. Workflow for Reproducing an Issue from an Old Report

When handed a report with PCAPs and metrics, follow this sequence:

1. Read the manifest and confirm run ID, endpoints, direction, protocol, and measurement boundaries.
2. Verify checksums prior to analysis to confirm artifacts are intact.
3. Compare tool versions and environment settings against the current system.
4. Identify differences in routes, MTU, NICs, drivers, OS/kernel, NAT/proxies, and background traffic.
5. Rerun the exact commands/scripts in an equivalent environment.
6. Assign a new run ID; never overwrite artifacts from the prior run.
7. Compare identical metrics, units, and measurement windows.
8. If results diverge, vary one identified difference at a time and rerun.
9. Document differences that cannot be reproduced, such as altered ISP routes or background traffic.
10. Update findings with fresh evidence, preserving links to both old and new runs.

Not every network issue is perfectly reproducible: Internet routes, congestion, wireless interference, and middlebox states shift over time. In those cases, replicate observed conditions as closely as possible, state discrepancies clearly, and avoid claiming full reproduction if not yet achieved.

A trustworthy test run is a verifiable bundle of evidence: a manifest describing conditions, commands/scripts defining actions, PCAPs showing packets at vantage points, metrics quantifying results, logs capturing execution state, and checksums guarding file integrity. When stored together under a run ID with clear reproduction steps, teams can compare before/after changes, test hypotheses, and hand off incidents without relying on anyone's memory.
