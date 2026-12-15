# Correlating Time Across Multiple Log Sources

In *network forensics*, a single action can leave traces across VPNs, DNS, firewalls, IDS/IPS, packet captures (PCAP), operating systems, EDR, and cloud platforms. These systems do not necessarily log in the same timezone, share identical clock accuracy, or stamp the same point in an event's lifecycle. Consequently, sorting raw timestamps in ascending order can produce a false conclusion about the attack sequence.

This lesson focuses on how to **normalize, adjust, correlate, and assess the reliability of timestamps** across network evidence sources, enabling an explainable and verifiable timeline reconstruction.

## 1. Learning Outcomes

After completing this lesson, learners will be able to:

1. Distinguish event time, observation time, log receipt time, and record export time.
2. Normalize timestamps from diverse formats and timezones to UTC without losing original information.
3. Identify the effects of **clock offset**, **clock drift**, timestamp precision, and log transmission/write latency.
4. Use common reference events (*anchor events*) to estimate clock skew while quantifying uncertainty bounds.
5. Merge VPN, DNS, firewall, IDS, PCAP, and endpoint records into an event sequence for intrusion investigation.
6. Preserve evidence and document the justification for every time adjustment.

## 2. Why Do Logs of the Same Event Have Different Timestamps?

A TCP flow can be observed from multiple perspectives:

- **PCAP:** when the network card or capture process stamped a packet.
- **Firewall:** when a rule was evaluated, a session was created, or a session closed; these record types are not synonymous.
- **IDS/IPS:** when the detection engine decided to emit an alert, potentially after processing multiple packets.
- **DNS:** when the resolver recorded a query or response.
- **VPN:** when authentication succeeded, a session was assigned, or a tunnel disconnected.
- **Endpoint/EDR:** when a process, socket connection, or host action was recorded.
- **SIEM:** when the record reached a collector or was indexed, sometimes seconds or minutes later.

Distinguish at least four time concepts:

| Timestamp Type | Meaning | Value in Investigation |
|---|---|---|
| **Event time** | When the event occurred per the source's clock | Used to reconstruct sequence after adjustment |
| **Observation/capture time** | When a sensor actually observed the packet or action | Observation point at a specific network location |
| **Receive/ingest time** | When a log collector/SIEM received the record | Helps spot log delivery delays; not automatically event time |
| **Export/processing time** | When a record was queried, transformed, or reported | Supports chain of custody; never replaces event time |

**Example:** A firewall logs at the close of a 10-minute connection, while PCAP stamps the SYN at the start. The 10-minute difference here does not mean the firewall clock is off by 10 minutes. Before estimating clock skew, verify the **semantics of the timestamp field**.

## 3. Three Layers of Discrepancy to Handle Separately

### 3.1. Formats and Timezones

The same instant can be represented in multiple ways:

| Source Timestamp | Interpretation | UTC |
|---|---|---|
| `2026-11-28T16:15:00.500+07:00` | Vietnam time (UTC+07:00) | `2026-11-28T09:15:00.500Z` |
| `2026-11-28T09:15:00.500Z` | ISO 8601 already in UTC | `2026-11-28T09:15:00.500Z` |
| `2026-11-28 09:15:00.500` | No timezone attached | **Insufficient data to convert** |
| Unix epoch (seconds or milliseconds) | Seconds/ms since 1970-01-01 UTC per system convention | Must confirm exact unit before converting |

`Z` denotes UTC; `+07:00` denotes 7 hours east of UTC. Never assume a timestamp without timezone info is UTC. Before converting, check machine configuration, application version, field documentation, and settings **at the time of the incident**.

For timezones observing *daylight saving time* (DST), one local hour can occur twice or not exist at all on transition days. Record the **IANA region timezone** (e.g., `America/New_York`), the actual offset on the incident date, and if applicable, indicators distinguishing repeated hours. Never apply today's offset blindly to historical logs.

### 3.2. Clock Skew: Offset and Drift

Let true UTC time be `t` and the timezone-normalized timestamp observed from source `i` be `C_i(t)`. An approximate model is:

\[
C_i(t) = t + \delta_i(t)
\]

where `δ_i(t)` is the clock error. Sign convention:

- `δ > 0`: the source clock **runs fast** relative to reference time.
- `δ < 0`: the source clock **runs slow**.
- Corrected timestamp: `t_corrected = t_observed_UTC − δ`.

If a firewall clock runs **120.6 seconds fast** and its normalized timestamp is `09:17:00.700Z`, the corrected time is `09:15:00.100Z`. Subtract offset **after** timezone conversion; never subtract the same offset twice.

Skew may change over time (*clock drift*):

\[
\delta_i(t) \approx \delta_{0,i} + d_i(t-t_0)
\]

Here `δ₀` is the offset near a reference time `t₀`, and `d` is the drift rate (e.g., in ppm). For short investigation windows with stable clocks, a constant offset suffices. Over multi-day events, NTP sync loss, reboots, or manual clock edits, estimate offsets per segment.

### 3.3. Resolution, Latency, and Uncertainty

Having three millisecond digits does not mean a timestamp is accurate to the millisecond:

- Logs rounded to whole **seconds** introduce quantization error around ±0.5 seconds if rounded to nearest; truncation produces asymmetric bounds.
- PCAP timestamps may carry micro/nanosecond precision while actual accuracy depends on the capture host's clock and stamping mechanism.
- Batch-shipped logs have an **ingest time** noticeably later than event time.
- Events traversing multiple points experience differing network, processing, queuing, and disk-write latencies.

For each corrected timestamp, record a **plausible time interval**:

\[
t_{\mathrm{event}} \in [t_{\mathrm{corrected}}-\epsilon,\;t_{\mathrm{corrected}}+\epsilon]
\]

where `ε` combines offset uncertainty, resolution, and uneliminated latency components. This is a documented estimate, **not** absolute accuracy. Whenever two uncertainty intervals overlap, you cannot definitively assert which event occurred first from timestamps alone.

## 4. Verifiable Correlation Workflow

```mermaid
flowchart TD
    A["Collect logs and PCAP; record hash, source, scope"] --> B["Confirm timestamp semantics and timezone per source"]
    B --> C["Normalize raw timestamps to observed UTC"]
    C --> D["Select shared anchors; estimate offset/drift"]
    D --> E["Adjust timestamps and assign uncertainty bounds"]
    E --> F["Join events via IP, port, user, session, flow ID..."]
    F --> G["Check causal order and inspect conflicts"]
    G --> H["Build timeline, document assumptions and confidence"]
    G -->|"Missing data or anchors mismatch"| D
```

### Step 1. Collect and Preserve Original Data

Record at minimum: source/hostname, log type, sensor version and placement, path and collection time, collector identity, query range, configured timezone, and checksum (e.g., SHA-256). Keep originals read-only per evidence procedures; analyze on working copies.

For PCAPs, record capture interface, sensor placement, timestamping mechanism, and whether hardware time sync is used. For virtual/cloud resources, record region, displayed timezone, event type, and service time metadata.

Time configuration itself is evidence: NTP/PTP sources, sync status, clock config changes, anomalous time steps, reboots, and VM resumes. Checking a clock **after an incident** reflects only current status; it does not prove historical offset.

### Step 2. Build a Per-Source Time Profile Table

Your input table should contain:

| Field | Question to Answer |
|---|---|
| `source_id` | Which device/service generated the log? |
| `event_field` | Which field represents actual event time? |
| `raw_timestamp` | What is the exact raw timestamp string from the log? |
| `timestamp_semantics` | Session start, detection, session close, or ingest? |
| `timezone` | Which offset/timezone applied at incident time? |
| `precision` | Time unit and rounding/truncation behavior? |
| `clock_reference` | Which NTP/PTP server, and is sync history available? |
| `estimated_offset` | How fast/slow is the clock relative to reference? |
| `uncertainty` | Estimated uncertainty bound and justification? |
| `evidence_ref` | Original file, record ID, log line, or packet number? |

Never overwrite raw timestamps with adjusted timestamps inside original evidence files. Place normalized values in a **new field**, keeping both original values and conversion rules.

### Step 3. Choose Suitable Anchor Events

An anchor is an event identifiable as the **same occurrence** in at least two sources, with clear identifiers and observation times. Examples:

- The same TCP SYN packet at two capture points, matched by IP, ports, TCP sequence number, direction, and NAT context.
- The same DNS transaction matched by query name, transaction ID, client/server, ports, and response content.
- The same VPN session matched by session ID, username, assigned IP, and auth details.
- The same HTTP request matched by request ID/trace ID (if preserved across systems).

Never join solely on IP or username, as NAT, DHCP, reused addresses, and concurrent sessions make distinct events look alike. Where processing latency exists, know whether the anchor reflects the same **measurement point** or the same **processing chain**.

If an event is stamped `09:15:00.000Z` at a reference sensor and `09:15:00.250Z` at sensor B, the 250 ms gap may combine clock skew, network propagation delay, and capture delay. Do not attribute all 250 ms to sensor B's clock without estimating those components.

Prefer **multiple independent anchors** across the timeframe, verify consistent offsets, and discard mismatched pairs with justification. If offset grows linearly over time, model drift; if differences jump abruptly, split the timeline into intervals and look for clock-change, reboot, or sync-loss evidence.

### Step 4. Normalize and Adjust

Execute in order:

1. Parse the format and confirm the raw timestamp's timezone/offset.
2. Convert to UTC, preserving original precision and logging the parsing rule.
3. Estimate `δ` for each source over the relevant interval.
4. Compute `corrected_utc = observed_utc − δ`.
5. Attach uncertainty bounds alongside the estimation basis.
6. Join events using identity keys: `src_ip`, `dst_ip`, `src_port`, `dst_port`, protocol, NAT mapping, `session_id`, `event_id`, `trace_id`, and DNS/DHCP context.

Reports must distinguish **log-displayed time**, **converted UTC time**, and **clock-adjusted UTC estimate**. Any offset lacking corroboration must be flagged as an assumption.

### Step 5. Check Causal Ordering

Sorting by adjusted time reveals patterns, yet semantics must still be checked. For example, a SYN must precede data packets of the same connection; a DNS query often precedes connecting to the returned IP, though DNS caching makes that **not strictly mandatory**. An IDS log generated after packet inspection may reach the SIEM before a firewall log due to different transport paths.

When sources conflict, check sequentially: wrong timezone, timestamp truncation/rounding, event-type semantics, clock offset/drift, log shipping/write lag, mis-joined identifiers, lost events, or log tampering. If evidence cannot resolve a conflict, preserve both hypotheses and state confidence levels.

## 5. Practical Scenario: Suspicious Access Over VPN

Suppose responders investigate a VPN session and immediately following connections. The data below is a **simulated example** illustrating time adjustment, not a real incident. Offsets were estimated from separate anchors and sync records; the table uses **offset = source clock − reference clock**.

| Source / Event | Raw Timestamp | Estimated Offset | Corrected UTC | Uncertainty (±) |
|---|---|---:|---|---:|
| VPN: auth succeeded | `2026-11-28T16:14:58.200+07:00` | 0 ms | **09:14:58.200Z** | 100 ms |
| DNS: domain query | `2026-11-28T09:14:59.050Z` | 0 ms | **09:14:59.050Z** | 50 ms |
| Firewall: TCP flow allowed | `2026-11-28T09:17:00.700Z` | +120.600 ms | **09:15:00.100Z** | 500 ms |
| PCAP: SYN packet observed | `2026-11-28T09:15:00.000Z` | −250 ms | **09:15:00.250Z** | 10 ms |
| IDS: alert on flow | `2026-11-28T09:15:00.300+00:00` | 0 ms | **09:15:00.300Z** | 100 ms |
| EDR: process opened connection | `2026-11-28T09:15:06.000Z` | +4.000 ms | **09:15:02.000Z** | 200 ms |

Note that in the table above, periods in the offset column follow Vietnamese numeric formatting: `+120.600 ms` means **+120,600 milliseconds = +120.6 seconds**, and `+4.000 ms` means **+4 seconds**. To avoid ambiguity when exchanging machine-readable data internationally, store integers `120600` and `4000` in a field named `offset_ms`.

**Deriving the timeline:**

1. VPN authenticated at 09:14:58.200Z; DNS query occurred roughly 850 ms later.
2. Firewall logged 09:17:00.700Z but its clock ran 120.6 seconds fast, yielding corrected time 09:15:00.100Z.
3. The PCAP sensor ran 250 ms slow; the packet stamped 09:15:00.000Z corrects to 09:15:00.250Z.
4. IDS alerted around 09:15:00.300Z, and EDR recorded the connection around 09:15:02.000Z.

We can **more reliably conclude** that the VPN login and DNS query preceded the cluster of TCP activity. However, the firewall's uncertainty interval is [09:14:59.600Z, 09:15:00.600Z], which overlaps the PCAP interval [09:15:00.240Z, 09:15:00.260Z]. Therefore, from those two timestamps alone **we cannot strictly prove** the firewall log preceded the SYN packet. You must verify firewall log semantics (decision time, session creation, or session close) and flow IDs.

Nor should you assume the DNS query, TCP connection, and IDS alert belong to the same activity merely because they occurred close together. Linking evidence requires DNS answers, destination IP, NAT mappings, 5-tuples, session IDs, or matching payloads.

### Adjusted Timestamp Diagram

```text
UTC (simulated)
09:14:58.200   VPN login
      |
09:14:59.050   DNS query
      |
09:15:00.100   Firewall allow   (±500 ms)
09:15:00.250   PCAP TCP SYN     (±10 ms)
09:15:00.300   IDS alert        (±100 ms)
      |
09:15:02.000   EDR connection
```

This diagram displays the order of corrected **midpoints**. It does not automatically prove strict chronological order for every pair of events.

## 6. Investigative Tools

### 6.1. Linux: Checking Timezone, Sync, and Querying Journal

```bash
# Inspect current timezone and synchronization configuration
timedatectl

# On hosts using chrony: current synchronization status
chronyc tracking
chronyc sources -v

# Query a time window, printing UTC timestamps
journalctl --utc \
  --since "2026-11-28 09:10:00 UTC" \
  --until "2026-11-28 09:20:00 UTC" \
  --output=short-iso-precise

# Compute SHA-256 on collected evidence
sha256sum firewall.log
```

`chronyc tracking` provides offset and sync status **at runtime**. Investigating past incidents requires preserving sync/clock-step logs from the incident window, config, monitoring history, or independent reference marks; never apply current offset blindly to historical logs.

### 6.2. Windows: Correlating Event Times

```powershell
# Current time synchronization status and peers
w32tm /query /status
w32tm /query /peers

# Example reading Security log and outputting UTC timestamps
Get-WinEvent -FilterHashtable @{
    LogName = 'Security'
    StartTime = [datetime]'2026-11-28T16:10:00'
    EndTime = [datetime]'2026-11-28T16:20:00'
} | Select-Object Id, RecordId, @{
    Name = 'TimeCreatedUtc'
    Expression = { $_.TimeCreated.ToUniversalTime().ToString('o') }
}, Message

# Hash evidence to record in manifest
Get-FileHash -Algorithm SHA256 -LiteralPath '.\security.evtx'
```

This filter assumes the querying host's local timezone matches the input timestamps. In Windows Event Log XML, `System/TimeCreated/@SystemTime` normally stores UTC; verify behavior for your export tool. PowerShell's `TimeCreated` property may reflect the viewer machine's local timezone, so document the export method explicitly.

### 6.3. PCAP: Extracting Machine-Readable Packet Timestamps

```bash
tshark -r capture.pcapng \
  -Y "tcp.flags.syn == 1" \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ip.dst -e tcp.srcport -e tcp.dstport
```

`frame.time_epoch` outputs frame time in Unix epoch seconds to avoid display-timezone confusion on the analyst machine. **Do not** assume the capture host's clock was accurate. Verify timestamp source, sync quality, and collection point. If packets traversed NAT, correlate with NAT tables or invariant fields.

### 6.4. SIEM and Cloud Service Logs

When using SIEM, often export `event.timestamp` (source-generated), `ingested_at`/`@timestamp` (per schema definition), and `collector_received_at` together. Never guess field meaning from names alone; check mappings and actual pipelines. For cloud audit logs, compare **service event time**, delivery time, indexing time, and UI display timezone.

Specifically, cloud logs can arrive late or be omitted in short live queries; an event **seen late** did not necessarily **happen late**.

## 7. Automating Normalization with Python

The code below demonstrates the simulated scenario above. The script processes only timestamps carrying explicit timezone/offset; timestamps lacking timezone metadata must be investigated before entering the pipeline. `offset_ms` values are **assumptions investigated and confirmed from other sources**, never guessed by the script from sorting.

```python
import csv
from datetime import datetime, timedelta, timezone
from io import StringIO

data = """source,raw_timestamp,offset_ms,uncertainty_ms,event
vpn,2026-11-28T16:14:58.200+07:00,0,100,login_success
dns,2026-11-28T09:14:59.050Z,0,50,dns_query
firewall,2026-11-28T09:17:00.700Z,120600,500,tcp_allow
pcap,2026-11-28T09:15:00.000Z,-250,10,tcp_syn
ids,2026-11-28T09:15:00.300+00:00,0,100,ids_alert
edr,2026-11-28T09:15:06.000Z,4000,200,connection
"""

def parse_aware_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"Timestamp missing timezone: {value}")
    return parsed.astimezone(timezone.utc)

def iso_utc(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")

records = []
for row in csv.DictReader(StringIO(data)):
    observed_utc = parse_aware_timestamp(row["raw_timestamp"])
    offset = timedelta(milliseconds=int(row["offset_ms"]))
    uncertainty = timedelta(milliseconds=int(row["uncertainty_ms"]))

    # positive offset: clock runs fast, subtract to align with reference
    corrected_utc = observed_utc - offset
    records.append({
        **row,
        "observed_utc": observed_utc,
        "corrected_utc": corrected_utc,
        "earliest_utc": corrected_utc - uncertainty,
        "latest_utc": corrected_utc + uncertainty,
    })

records.sort(key=lambda item: item["corrected_utc"])

for item in records:
    print(
        item["source"],
        item["event"],
        iso_utc(item["corrected_utc"]),
        f"[{iso_utc(item['earliest_utc'])}, "
        f"{iso_utc(item['latest_utc'])}]",
    )
```

Expected output, abbreviated:

```text
vpn      login_success 2026-11-28T09:14:58.200Z
dns      dns_query     2026-11-28T09:14:59.050Z
firewall tcp_allow     2026-11-28T09:15:00.100Z
pcap     tcp_syn       2026-11-28T09:15:00.250Z
ids      ids_alert     2026-11-28T09:15:00.300Z
edr      connection    2026-11-28T09:15:02.000Z
```

Production scripts should additionally preserve `evidence_ref`, original timezone, precision, offset estimation method, offset validity window, collection time, and pipeline version. For hosts with abrupt clock changes, map offsets across **multiple intervals** rather than one constant. When joining millions of records, normalize at ETL while keeping raw logs and manifests separate for backward traceability.

## 8. Common Investigative Errors and How to Spot Them

| Scenario | Symptom | Handling |
|---|---|---|
| Confusing local time with UTC | Off by exact 7 hours or whole hours | Check actual source timezone and parser/SIEM conversion |
| Confusing epoch seconds vs. ms | Year 1970 or far future dates | Check schema, digit length, and timestamp unit |
| Unadjusted skewed clock | PCAP and firewall appear inverted | Correlate multiple anchors, historical NTP, and shared packet pairs |
| Clock drift over hours/days | Offset differs between start and end of window | Estimate drift or split into time segments |
| Mixing event time and ingest time | Batch of logs appears delayed together | Export both fields; check pipeline and queues |
| Treating session-close time as start | Firewall appears after all traffic | Check event type, flow start/end, duration, and counters |
| Joining solely by IP address | Unrelated sessions merged together | Use NAT/DHCP leases, 5-tuples, session/trace IDs |
| Many decimal digits displayed | Nanoseconds shown despite seconds of clock error | Distinguish precision from accuracy; record uncertainty |
| DST or timezone change | Repeated hour or missing hour | Use historical date timezone rules and explicit offset |
| Leap seconds and *clock smear* | Second-level skew around special events | Check each system's time policy; do not assume identical handling |
| NTP tampering or manual clock edit | Sudden offset jumps, repeated inversions | Cross-check system logs, external anchors, and time-source trust |

**Security note:** Attackers can modify timestamps, alter clocks, or delete/forge logs. Therefore, a timeline must never depend exclusively on the suspected compromised host's clock. Prioritize independent sources (network sensors, centralized logging, cloud audits), hash evidence, and explain unresolved conflicts.

## 9. Reporting Timelines for Incident Response

A minimal output record should include:

```text
event_id
source_id
event_type
raw_timestamp
raw_timezone
observed_utc
corrected_utc
uncertainty_before_ms
uncertainty_after_ms
clock_offset_ms
offset_valid_from_utc
offset_valid_to_utc
correction_evidence
entity_keys
evidence_ref
confidence
analyst_note
```

**Asymmetric** uncertainty bounds can be used when processing lag is known to be one-directional or when a source truncates milliseconds instead of rounding. The `confidence` field must rest on concrete criteria (number of anchors, consistency, sync status, log quality), not intuition.

Sample conclusion note:

> Within 09:14:58–09:15:02 UTC, the VPN session and DNS query appear prior to the cluster of TCP connections and IDS alert based on corrected timestamps. The firewall clock was estimated 120.6 seconds fast and the PCAP sensor clock 250 ms slow during the relevant period. Because the firewall record's uncertainty interval overlaps the TCP SYN packet, strict ordering between these two entries cannot be established by time alone. Linking them to the same session must be verified using flow/NAT records and firewall log semantics.

**Presentation principle:** every conclusion must distinguish **direct observations**, **calculated/adjusted values**, and **inferences**. Document the basis for every adjustment and remaining assumptions so another investigator can reproduce the work.

## 10. Practical Exercises and Self-Check Questions

**Exercise 1 — Time Normalization.** Device A logs `2026-11-28T16:20:12.000+07:00`; device B logs `2026-11-28T09:20:13.200Z`. Both are described as observing the same packet, with B downstream of A. State A's UTC timestamp, the difference between timestamps, and why we cannot yet conclude B's clock is 1.2 seconds fast.

*Answer hint:* A equals `09:20:12.000Z`; B logged 1.2 seconds later. The difference also includes network/device transit time, capture delay, and clock errors on both devices. Confirm it is the exact same packet and check additional anchors.

**Exercise 2 — Offset Adjustment.** Log C records `09:18:01.750Z`; anchors show clock C ran `+90.000 ms` (+90,000 ms) fast during this window. Compute the corrected UTC time.

*Answer:* `09:16:31.750Z` (subtract 90 seconds).

**Exercise 3 — Uncertainty Bounds.** Event X is estimated at `10:00:00.300Z ± 400 ms`; Y is at `10:00:00.500Z ± 50 ms`. Can we assert X occurred before Y?

*Answer:* No. X's interval is [09:59:59.900Z, 10:00:00.700Z], Y's is [10:00:00.450Z, 10:00:00.550Z]; the two intervals overlap.

**Self-Check Questions:**

1. When can `event_time` and `ingest_time` differ substantially?
2. Why preserve the raw timestamp even after computing `corrected_utc`?
3. How do you distinguish a timezone error from a clock offset?
4. Why can't a single anchor serve as proof of clock offset across all timestamps?
5. Which keys help confirm a firewall log and a PCAP packet belong to the same connection?

To answer accurately, learners must explain **source timestamp semantics, justification for adjustments, uncertainty bounds, and event-linking evidence**. An effective network forensics timeline allows auditing both sources and confidence levels, rather than merely presenting a time-sorted table.
