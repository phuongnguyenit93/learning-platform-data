# Setting Up DNS Logging and Flow Logging

## 1. Context of the Lab Project

In network security operations, **DNS logging** helps answer which domain a client queried, what answer it received, and through which resolver. **Flow logging** describes observed connections across addresses, ports, protocols, timestamps, and data volumes. Combining these two sources with asset inventory, firewalls, VPNs, or IDS/IPS gives security teams stronger evidence to investigate anomalous access, detect out-of-policy communication paths, and verify defensive layers.

However, the two log families **do not replace each other**: a DNS query does not guarantee a subsequent connection; a TCP flow does not prove the app used DNS; and a `conn_state` field in an analyzer is not always a firewall allow/deny verdict.

This lesson belongs to the **Network Security Lab Project** chapter in the `SECURITY_NETWORK_SECURITY` module. Related defense layers include DNS security, network segmentation, firewalls, VPN, IDS/IPS, wireless networks, and cloud. The exercise generates sample data in an **isolated environment on the lab host itself** to practice collecting, verifying, correlating, and protecting logs; it performs no discovery or scanning of unauthorized networks.

### Expected Outcomes

After completing the exercise, learners can:

1. Explain what data DNS query logs and flow logs provide, along with their limitations.
2. Stand up a lab-dedicated DNS resolver and enable query logging.
3. Capture bounded packets on loopback and convert them into connection/flow metadata for analysis.
4. Generate tagged test traffic and correlate timestamps, source hosts, destination IPs, ports, and protocols.
5. Distinguish missing events, packet drops, parser failures, DNS caching, NAT, DoH/DoT, and inconclusive outcomes.
6. Build an acceptance checklist, retention policy, alerting, and operational procedures for real logging.

## 2. Distinguishing DNS Logs, Flow Logs, and Packet Captures

| Source | Typical Data | Questions Answered | What It **Cannot** Prove Alone |
| --- | --- | --- | --- |
| **DNS query log** | Client/resolver IP, query name, record type, time, answer, rcode if logged | Was `app.lab.test` queried? What did the resolver reply? | Does not prove an application connection occurred |
| **Flow/connection log** | Source/destination IP and port, protocol, start time, duration, bytes, state | Which host communicated with or attempted which endpoint? | Does not automatically reveal the domain typed or HTTP URL |
| **Firewall decision log** | Rule ID, allow/deny action, source/destination, zone, timestamp | Which rule permitted or blocked traffic? | Cannot replace DNS resolution logs |
| **Packet capture (PCAP)** | Headers and, if unencrypted, potentially payload | Allows re-analyzing traffic observed at the capture point | Does not cover traffic taking other paths; risks storing sensitive data |
| **IDS/IPS log** | Signature/anomaly, alert, action, sensor ID | Was an anomalous signature or security event triggered? | Does not guarantee visibility of every connection or exact root cause |

A **Flow** is commonly modeled by the tuple `(src_ip, src_port, dst_ip, dst_port, protocol)`, plus timing and statistical counters. However, how exporters aggregate packets into flow records, timeouts, sampling, and directionality vary across NetFlow/IPFIX, sFlow, Zeek, VPC Flow Logs, and cloud products. Never assume formats are identical.

**DNS** is a name-resolution protocol; queries may be A, AAAA, CNAME, TXT, or other types, answered from cache, returned with errors, or forwarded. DNS logs on a resolver see only queries **that actually reach that resolver**. DoH/DoT uses encrypted transport, and clients using external resolvers may never appear in traditional internal resolver logs.

## 3. Scope, Lab Architecture, and Safety Conditions

### 3.1. Proposed Architecture

The lab uses **a single dedicated Linux host/VM**, with three processes running on loopback `127.0.0.1`:

- Test DNS resolver: `dnsmasq` listening on UDP/TCP port `1053`.
- Test HTTP server: Python standard library listening on TCP `8080`.
- Collectors: `tcpdump` on interface `lo`, capturing only ports `1053` and `8080`; then **Zeek offline** to generate `conn.log`.

```mermaid
flowchart TD
    A["dig: query app.lab.test"] -->|127.0.0.1:1053| B["dnsmasq on loopback"]
    B --> C["DNS query log"]
    D["curl: HTTP test"] -->|127.0.0.1:8080| E["Python HTTP server"]
    A -. "Packets on lo" .-> F["tcpdump: bounded PCAP"]
    D -. "Packets on lo" .-> F
    F --> G["Zeek -r: conn.log"]
    C --> H["Correlate events and timestamps"]
    G --> H
    H --> I["Report findings and visibility limits"]
```

**Architecture note:** `curl --resolve` in this lab **specifies the target IP directly** without sending DNS queries through dnsmasq. The `dig` queries are an independent step to generate DNS evidence. Therefore, the link between the two logs is **a designed test-scenario correlation**, not hard proof that the HTTP request used the DNS output.

### 3.2. Resources and Software

| Component | Purpose | Requirement |
| --- | --- | --- |
| Linux VM or test host | Isolates data and runs lab processes | Has loopback, shell, and policy-compliant package permissions |
| `dnsmasq` | Minimal resolver with query logging | Configured to bind only dedicated address/port |
| `dig` (`dnsutils` or `bind-utils` package by distro) | Generates controlled DNS queries | Supports specifying server and port |
| Python 3 | HTTP server and offline JSON correlation | No third-party Python packages needed for server |
| `curl` | Sends HTTP requests to lab service | Supports `--resolve` |
| `tcpdump` | Captures loopback packets and writes PCAP | Capture permissions per OS configuration |
| **Zeek** | Parses PCAP into connection metadata | Installed from OS-appropriate repository |
| Log/JSON viewer | Inspects and reconciles outputs | `less`, `grep`, `jq` (optional) |

Zeek does not need to run directly on production systems. PCAPs may be analyzed on an authorized separate analysis host. Package names and installation steps for Zeek vary across distributions; verify platform guidance rather than assuming one command fits every machine.

### 3.3. Constraints to Check Before Starting

1. Valid authorization on **your own lab host**; use only `127.0.0.1` and test-reserved domain `lab.test`.
2. Never overwrite or alter the system's default DNS resolver, `/etc/resolv.conf`, or corporate DNS policy.
3. Never capture physical interfaces or environments outside approved scope.
4. Never collect real payloads/secrets or production user logs; generate only sample requests and test files.
5. Stop processes when finished, bound PCAP duration/size, and restrict log read permissions.
6. If ports are busy or permissions lacking, stop to adjust the lab rather than shutting down important running services.

## 4. Step 1 — Prepare the Lab Workspace

On the approved Linux host/VM, create a dedicated directory:

```bash
mkdir -p "$HOME/netsec-lab-007/www"
printf 'Hello from isolated network-security lab\n' \
  > "$HOME/netsec-lab-007/www/index.html"
```

Choose a short test window, note the timezone, and record the start time. The lab uses high ports `1053` and `8080` to avoid altering the host's port-53 DNS service.

Check beforehand whether the ports are already in use:

```bash
ss -lntup | grep -E ':(1053|8080)\b' || true
```

If a process holds either port, do not try to kill it; switch to unused ports consistently across the entire exercise or use a clean VM.

## 5. Step 2 — Enable DNS Query Logging with dnsmasq

### 5.1. Loopback-Only DNS Configuration

Create `$HOME/netsec-lab-007/dnsmasq.conf`:

```ini
# Lab only: do not accept queries from external networks.
port=1053
listen-address=127.0.0.1
bind-interfaces

# Do not forward to upstream DNS and do not read /etc/hosts.
no-resolv
no-hosts

# Simulated DNS zone; never forward .lab.test names.
local=/lab.test/
address=/app.lab.test/127.0.0.1

# Log queries to stderr so the terminal can capture them.
log-queries=extra
log-facility=-
```

To create the file via terminal, use a heredoc on Linux:

```bash
cat > "$HOME/netsec-lab-007/dnsmasq.conf" <<'CONF'
port=1053
listen-address=127.0.0.1
bind-interfaces
no-resolv
no-hosts
local=/lab.test/
address=/app.lab.test/127.0.0.1
log-queries=extra
log-facility=-
CONF
```

**Explanation:** `app.lab.test` returns an A record pointing to `127.0.0.1`. `missing.lab.test` is absent from the local zone and expected to have no record; because of `no-resolv` and `local`, queries are not forwarded to the Internet. Depending on version and config, log formats and fields may vary. Never turn this example into a shared network resolver.

### 5.2. Run the Resolver and Save Logs

In **terminal A**:

```bash
dnsmasq --no-daemon \
  --conf-file="$HOME/netsec-lab-007/dnsmasq.conf" \
  2>&1 | tee "$HOME/netsec-lab-007/dns.log"
```

`--no-daemon` keeps dnsmasq in the foreground; `tee` saves log lines while displaying them. Depending on platform, the process may require an appropriate account/privilege; use a properly authorized lab machine rather than granting unnecessary broad privileges.

If startup fails due to a busy port, write permissions, or syntax errors, read the terminal message and fix before continuing. Never run a second DNS daemon with broad privileges just to work around an error.

### 5.3. Generate Controlled DNS Queries

In **terminal D**, once dnsmasq is running:

```bash
dig @127.0.0.1 -p 1053 app.lab.test A \
  +tries=1 +time=2 +noall +answer

dig @127.0.0.1 -p 1053 missing.lab.test A \
  +tries=1 +time=2 +noall +comments +answer

dig @127.0.0.1 -p 1053 app.lab.test AAAA \
  +tries=1 +time=2 +noall +comments +answer
```

Observe `dns.log` in terminal A or read it afterward. Events to distinguish:

- `A` query for `app.lab.test`: expected to return `127.0.0.1`.
- `A` query for `missing.lab.test`: expected to find no record in the lab zone.
- `AAAA` query for a name with only an A record: no IPv6 address exists; distinguish **NODATA** from **NXDOMAIN** based on the actual response.

**Do not conclude status from a single log string alone:** cross-check `dig` and the query log, since DNS replies include NOERROR with answer, NOERROR without answer, NXDOMAIN, SERVFAIL, or timeout. To verify the exact rcode, inspect `dig +noall +comments` or an equivalent DNS diagnostic tool.

## 6. Step 3 — Create the Test Service and HTTP Flow

In **terminal B**, start an HTTP server listening only on loopback:

```bash
python3 -m http.server 8080 \
  --bind 127.0.0.1 \
  --directory "$HOME/netsec-lab-007/www"
```

In terminal D, test connectivity:

```bash
curl --noproxy '*' --max-time 3 -I \
  http://127.0.0.1:8080/
```

Then use the simulated hostname while specifying the known IP:

```bash
curl --noproxy '*' --max-time 3 \
  --resolve app.lab.test:8080:127.0.0.1 \
  http://app.lab.test:8080/
```

`--resolve` sends a request with the matching Host header while **skipping curl's DNS resolution**. The goal here is generating a TCP flow to the specified endpoint, while DNS evidence comes from the independent `dig` commands.

In a single-host lab, both source and destination IPs may be `127.0.0.1`. This is a property of loopback, not a real multi-host architecture model. Only when scaling to two approved VMs do source and destination addresses differ; never expand captures onto real networks unapproved.

## 7. Step 4 — Capture Packets with Minimal Scope

### 7.1. Start Capture Before Generating Traffic

In **terminal C** on the lab host:

```bash
sudo tcpdump -i lo -n -s 0 -U \
  -w "$HOME/netsec-lab-007/lab.pcap" \
  '(port 1053 or port 8080)'
```

Execute only when the account holds capture authorization on the lab machine. `sudo` depends on OS policy; if unavailable, use an authorized capture capability/account or switch to an approved sample PCAP.

Flag meanings:

- `-i lo`: listen only on the loopback interface.
- `-n`: avoid IP/port name resolution in output, preventing extra DNS traffic.
- `-s 0`: unlimited snaplen in this example; **suitable only for synthetic-data labs**. Production requires evaluating metadata-only capture and payload limits.
- `-U`: packet-buffered PCAP writes for easier monitoring in lab.
- `-w`: write file for offline analysis.
- Filter: restricts strictly to ports `1053` and `8080`.

**Ordering matters:** if you already ran `dig` and `curl` before starting capture, repeat Steps 5 and 6 **after tcpdump starts**; otherwise `lab.pcap` will miss those flows.

After a few queries and HTTP requests, stop `tcpdump` with **Ctrl+C**. Never capture indefinitely; PCAPs contain HTTP and DNS test payloads even with synthetic data. Store only in a protected lab folder. Depending on the system, the PCAP file may be owned by root or the capture user; manage read permissions per policy and never expose it publicly.

### 7.2. Verify the PCAP Before Analysis

If authorized to read it:

```bash
tcpdump -nn -r "$HOME/netsec-lab-007/lab.pcap" -c 20
```

Output should show packets for `1053` and `8080`. If empty, check filter, capture timing, loopback interface, permissions, whether servers were running, and whether traffic was generated. `tcpdump` does not create flow logs automatically; it only saves packets.

## 8. Step 5 — Use Zeek to Generate Flow/Connection Logs from PCAP

Zeek is a network security monitor that can read offline PCAPs and emit connection logs. Here we use it as a **packet-to-connection-metadata converter**. Some versions or configs may also generate `dns.log` and `http.log`, yet **do not rely on those here**, because lab DNS uses non-standard port `1053` and protocol analyzers may need extra configuration. The canonical DNS query log source in this lesson is `dnsmasq`.

Create an analysis directory and run:

```bash
mkdir -p "$HOME/netsec-lab-007/zeek"
cd "$HOME/netsec-lab-007/zeek"
zeek -r "$HOME/netsec-lab-007/lab.pcap"
```

After Zeek finishes, inspect:

```bash
ls -l conn.log
head -n 15 conn.log
```

Normally `conn.log` defaults to **Zeek ASCII TSV** with `#fields` and `#types` headers rather than JSON. Use `zeek-cut` to extract key fields:

```bash
zeek-cut ts uid id.orig_h id.orig_p id.resp_h id.resp_p \
  proto service duration orig_bytes resp_bytes conn_state \
  < conn.log
```

Exact field names and presence depend on Zeek version, log format, and loaded scripts. If `zeek-cut` is missing, read the `#fields` header to locate columns or use another appropriate parser. If Zeek is not preinstalled, follow OS-appropriate installation instructions first, or analyze the PCAP with another approved tool. **Never claim a flow log was generated without an actual output file.**

### 8.1. Core Fields in Zeek conn.log

| Field | Meaning | Caveats |
| --- | --- | --- |
| `ts` | Connection start time per Zeek timestamp | Usually a fractional Unix timestamp |
| `uid` | Connection identifier within Zeek log context | Useful for joining across other Zeek logs |
| `id.orig_h / id.orig_p` | Initiator address and port | “Originator” does not equal real user behind NAT |
| `id.resp_h / id.resp_p` | Responder address and port | Does not prove the application was listening or succeeded |
| `proto` | TCP, UDP, or other protocol | Does not reliably identify application type |
| `service` | Recognized protocol analyzer, if any | An empty field does not mean traffic is benign |
| `duration` | Observed connection duration | May be missing or clipped due to incomplete PCAP |
| `orig_bytes / resp_bytes` | Payload byte counts per direction if computable | Not equivalent to total wire bytes by default |
| `conn_state` | State inferred from observed packets | Does not replace firewall allow/deny verdicts |

For example, a completed HTTP TCP connection creates a record with responder port `8080`. A UDP query to `1053` can create a UDP record in `conn.log` even if `dns.log` is absent due to the non-standard port. Actual outputs vary if capture missed packets, packets dropped, or service analyzers differ.

### 8.2. Flow Logs Differ from Firewall Block Evidence

In Zeek, a connection with `conn_state=S0` generally indicates a SYN was seen with **no SYN-ACK reply** in the observed data. This **is insufficient** to conclude a firewall blocked it: packets could have dropped, timed out, the target was down, or capture sat at the wrong vantage point. Confirming a deny requires policy decision logs or independent evidence.

Flow logs can also undergo **sampling, aggregation, or timeout splitting** in other products. Byte counts and flow counts across two different tools should never be compared strictly until semantics are normalized.

## 9. Step 6 — Normalize Logs for Correlation

dnsmasq DNS logs are custom-formatted text lines, whereas Zeek `conn.log` is typically TSV. A real pipeline needs a parser/normalizer converting them into a searchable schema while preserving raw events for verification.

### 9.1. Sample Normalized DNS Event

This is **illustrative post-parser JSON**, not raw output directly from dnsmasq:

```json
{
  "event_type": "dns.query",
  "event_id": "dns-test-001",
  "timestamp": "2026-11-28T09:00:02+07:00",
  "resolver_id": "dnsmasq-lab-01",
  "client_ip": "127.0.0.1",
  "query_name": "app.lab.test",
  "query_type": "A",
  "rcode": "NOERROR",
  "answers": ["127.0.0.1"],
  "test_run_id": "NETSEC-LAB-007"
}
```

### 9.2. Sample Normalized Flow Event

```json
{
  "event_type": "network.flow",
  "event_id": "flow-test-001",
  "timestamp": "2026-11-28T09:00:04+07:00",
  "observer_id": "zeek-offline-lab-01",
  "source_ip": "127.0.0.1",
  "source_port": 51324,
  "destination_ip": "127.0.0.1",
  "destination_port": 8080,
  "protocol": "tcp",
  "connection_state": "SF",
  "test_run_id": "NETSEC-LAB-007"
}
```

`connection_state=SF` is merely an example Zeek connection state when a TCP session closes cleanly. Not every run guarantees `SF`. `test_run_id` is illustrative metadata added in the lab pipeline; Zeek does not generate this field automatically.

### 9.3. Normalization Rules

- Convert timestamps to one standard (e.g., UTC) while keeping source timezone or offset; track clock precision and ingest time separately.
- Record observer/resolver IDs and raw log source; never assume all events come from the same vantage point.
- Normalize FQDNs consistently (e.g., case folding, trailing dots where appropriate) and DNS query types.
- Preserve IPv4/IPv6, ports, and protocols; never coerce IPv6 to IPv4 or guess IPs purely from hostnames.
- Store statuses such as NOERROR/NXDOMAIN/SERVFAIL when present; never fill empty fields with “NXDOMAIN”.
- Mark `missing/unknown` when data is absent; never invent user identities from loopback/NAT IPs.
- For cloud flow logs, retain account, region, VPC/VNet, interface/resource ID, and action if provided by the source.

## 10. Step 7 — Correlating DNS and Flows: Calibrated Inference

A DNS query and a flow may be related if:

1. The query returned an IP address appearing as the flow destination.
2. Query and flow belong to the identified client or workload (accounting for NAT and proxies).
3. Flow timing fits within the window following the DNS response, TTL, and caching.
4. Another source supports the link: process logs, HTTP host/SNI where authorized, session ID, or trace ID.

**This is only a plausible association**, not automatic proof that the DNS query caused the flow. With multi-IP DNS responses, CDNs, shared hosting, proxies, DNS caching, DoH/DoT, NAT, and load balancers, links may be one-to-many or absent.

### 10.1. Python Example Correlating Two Sample Datasets

For safe illustration, save two JSON arrays into `dns_events.json` and `flow_events.json` inside the lab folder. Sample data:

```json
{
  "dns_events": [
    {
      "timestamp": "2026-11-28T09:00:02+07:00",
      "client_ip": "127.0.0.1",
      "query_name": "app.lab.test",
      "query_type": "A",
      "answers": ["127.0.0.1"]
    }
  ],
  "flow_events": [
    {
      "timestamp": "2026-11-28T09:00:04+07:00",
      "source_ip": "127.0.0.1",
      "destination_ip": "127.0.0.1",
      "destination_port": 8080,
      "protocol": "tcp"
    }
  ]
}
```

To avoid vendor parser dependencies, save the entire JSON above into `normalized.json`, then run the following script. The program **reads only local files and generates no network traffic**:

```python
import json
from datetime import datetime, timedelta
from pathlib import Path

data = json.loads(
    Path("normalized.json").read_text(encoding="utf-8")
)
dns_events = data["dns_events"]
flow_events = data["flow_events"]
WINDOW = timedelta(seconds=60)

def moment(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("Timestamp must include UTC offset")
    return result

for flow in flow_events:
    flow_time = moment(flow["timestamp"])
    matches = []
    for query in dns_events:
        dns_time = moment(query["timestamp"])
        elapsed = flow_time - dns_time
        same_client = query["client_ip"] == flow["source_ip"]
        answer_matches = flow["destination_ip"] in query.get("answers", [])
        if same_client and answer_matches and timedelta(0) <= elapsed <= WINDOW:
            matches.append(query["query_name"])

    if matches:
        print("POSSIBLE_CANDIDATE:", sorted(set(matches)))
    else:
        print("NO_MATCH: insufficient correlation evidence")
```

With the sample data, the program prints one candidate `app.lab.test`. This output merely expresses matching IP and 60-second window conditions; **it does not prove causality** and is not a production investigation tool. Real environments must handle DNS TTLs, CNAME chains, multiple A/AAAA records, forward proxies, NAT, IPv6, clock skew, caching, and privacy.

In this lab `dig` and `curl --resolve` ran separately, so even though the data matches in time and address, you must not conclude `curl` used the `dig` result.

## 11. Required Acceptance Tests

| ID | Test | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| DNS-01 | `dig` queries A record of `app.lab.test` | Resolver returns `127.0.0.1` | `dig` output + query log with name/type |
| DNS-02 | `dig` queries non-existent name in lab zone | No valid answer; inspect actual rcode | `dig` response + query log |
| DNS-03 | `dig` queries AAAA of IPv4-only name | No AAAA answer | Output and log, distinguishing NODATA/NXDOMAIN |
| DNS-04 | Stop lab resolver | Client loses DNS service, heartbeat drop observable | Controlled connection error and health check |
| FLOW-01 | HTTP `curl` to `127.0.0.1:8080` | TCP flow appears in `conn.log` | PCAP, `conn.log`, and timestamp |
| FLOW-02 | Stop capture and analyze offline | Can read `conn.log`, generates no out-of-scope flows | `#fields` header and source/destination |
| FLOW-03 | Run test while `tcpdump` is stopped | No new data in old PCAP | Accurately detects gap, **never reports PASS** |
| CORR-01 | DNS query and flow in same scenario | Correlation candidate produced with limits noted | Normalized events + matching logic |
| SEC-01 | Inspect log directory read permissions | Data not exposed outside authorized users | File permissions, owner, retention |
| OPS-01 | Restart lab workflow | Can reproduce DNS and flow evidence | Runbook and tool versions |

**Minimum completion criteria:** DNS-01, DNS-02, DNS-03, FLOW-01, FLOW-02, CORR-01, and SEC-01 must have matching evidence. DNS-04 and FLOW-03 test the ability to detect telemetry loss, not to stress-test or disrupt services.

If a tool is unsupported on the OS in use, record **BLOCKED/NOT RUN** and substitute evidence approved by the instructor/lead; never fabricate sample logs and claim the machine produced them.

## 12. Checking Log Quality and Completeness

Having a log file does not mean the pipeline works properly. Each test must verify observable event counts, timing, and traceability:

- **Source health:** were dnsmasq/Zeek/tcpdump running and emitting data during the test window?
- **Collection gap:** are there periods with zero events despite tests running?
- **Capture loss:** how many packets received/captured/dropped did `tcpdump` report at exit (per OS and tool)?
- **Parser errors:** which events failed to parse, which fields are missing, was data truncated?
- **Ingest latency:** event generation time versus arrival time at the analysis platform.
- **Clock synchronization:** do resolver, sensor, and collector share a reliable time source?
- **Deduplication:** were identical packets/events double-counted due to collector or capture topology?
- **Evidence provenance:** can you trace from a normalized event back to the raw log/PCAP and test run?

In a single-host lab, timestamps come from the same OS reducing skew, yet timezone presentation must still be verified because dnsmasq and Zeek may format timestamps differently. A `missing` event cannot be inferred as `allow` or `deny`.

### Recommended Result Statuses

| Status | Definition | Handling |
| --- | --- | --- |
| **PASS** | Evidence of query/flow matches the test and contains required fields | Save test ID, timestamp, and source files |
| **FAIL** | Clear evidence contradicting criteria: e.g., query sent yet omitted from logs contrary to policy | Triage source, logging config, and pipeline |
| **UNKNOWN** | Insufficient data to conclude; e.g., late capture, missing test marker, partial logs | Re-collect data or adjust test |
| **ERROR** | Process, permissions, parser, file, or infrastructure failed | Fix environment and rerun |
| **NOT RUN** | Test not executed, with reason and owner | Document gap and execution plan |

When reporting, **never convert UNKNOWN into PASS** simply because a service appears to be running.

## 13. Using DNS Logs and Flow Logs in Threat Detection

Log sources can help detect notable behaviors; evaluate them in context and never conclude “malicious” from a single indicator:

| Signal | Data to Correlate | Careful Interpretation |
| --- | --- | --- |
| Many queries to never-before-seen names | DNS query history, client/device, owner, allowlist | New app, misconfiguration, or suspicious activity can all cause this |
| Spike in NXDOMAIN rate | Rcode, domain pattern, subnet, time | Could be search suffixes, retries, DGA, or DNS fault |
| DNS to out-of-policy resolver | DNS/flow logs, firewall, client config | Verify policy and potential DoH/DoT |
| DNS returns new IP followed by flow to that IP | Answer, timestamp, destination, session metadata | Plausible correlation, does not prove app used DNS |
| Connections to many endpoints in short window | Flow volume, source identity, service inventory | Could be approved monitoring, updates, or activity needing triage |
| Flow between forbidden zones | Flow record, routing, firewall rule ID, zone | Flow log alone does not prove firewall allowed it successfully |
| Flow to IP differing from DNS answer | NAT, proxy, CDN, cache, CNAME, IPv6 | Do not assume DNS bypass automatically; check architecture |
| DNS/flow events drop to zero | Heartbeat, expected test traffic, ingest counters | Could be pipeline failure or idle traffic; verify |

### A Simulated SOC Scenario

A lab machine queries `app.lab.test`, then opens a TCP flow to `127.0.0.1:8080`. The analysis team:

1. Verifies the DNS query came from the lab resolver with a valid timestamp.
2. Reads `conn.log` to identify flow, timing, protocol, port, and state.
3. Joins per the prepared scenario; labels it explicitly as a **correlation candidate**.
4. If verifying whether a flow was blocked, cross-checks firewall decision logs rather than guessing from `conn_state`.
5. Saves event IDs, test run ID, and dataset version for future regression testing.

The key lesson is **bounding conclusions**, not trying to trigger a security alert on every resolved domain name.

## 14. Scaling to Multi-Host and Cloud Environments

The loopback model is a first step to grasp mechanics. Moving to real systems requires changing design and permissions:

### 14.1. Multi-Segment Networks

- Resolvers may serve multiple VLANs/VRFs; identify pre-NAT/post-NAT client IPs and matching assets.
- Flow sensors must sit where target flows are visible; SPAN/TAP, firewall exporters, routers, or host agents yield different visibility scopes.
- Central resolver DNS logs miss devices using local caches or external resolvers.
- Combine firewall/IDS/IPS logs when the goal is verifying blocked access across trust zones.

### 14.2. Cloud/Hybrid

- Enable logging at account/project, VPC/VNet, subnet/interface, or service scope per requirements and provider mechanisms.
- Cloud flow logs may record `ACCEPT/REJECT` or other fields depending on service; **read the exact provider semantics** before matching against firewall rules.
- Cloud DNS query logs often cover only configured resolvers or zones; verify scope, region, and recorded query sources.
- Resource IDs, workload tags, accounts, and regions matter more than raw IPs when VMs/pods or serverless scale rapidly.
- Ingestion, storage, and cross-region transfer costs can accumulate; pilot at small scale before expanding.

Never copy the demo `dnsmasq` configuration directly to production. Operational systems require HA architecture, DNS protection, access control, SLAs, backups, change management, and policy-driven retention.

## 15. Common Issues and Troubleshooting

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| `dig` times out | dnsmasq not running, wrong port, not bound to loopback | Check terminal A, `ss`, IP, and port `1053` |
| Query works yet `dns.log` is empty | `log-queries` missing, wrong log-facility, or tee not writing | Inspect loaded config, stderr, file write permissions |
| `missing.lab.test` query behaves unexpectedly | Different local zone/upstream config, caching | Verify `local=/lab.test/` and rcode reply |
| HTTP `curl` fails | Server stopped, port `8080` busy, proxy interfering | Check terminal B and `--noproxy '*'` |
| `lab.pcap` empty | Capture started too late, wrong interface/filter, missing perms | Start capture first, regenerate traffic, check counters |
| PCAP exists yet `conn.log` missing | Zeek failed reading file, permissions, or empty input | Check stderr, PCAP path, `tcpdump -r` output |
| `conn.log` has flows yet Zeek produces no `dns.log` | DNS on port `1053` not auto-recognized by analyzer | Use dnsmasq logs for DNS evidence as designed |
| HTTP payload missing in flow logs | Flow logs do not store full payloads | Use app logs/authorized PCAP if truly needed |
| Multiple similar-looking flows | New TCP connection per request, loopback, exporter timeout | Distinguish 5-tuple, `uid`, timestamps, and capture topology |
| DNS returns IP yet no flow exists | No connection made, caching, different network path, or missed capture | Do not blame DNS automatically; verify test generated traffic |
| Flow exists yet DNS query missing | `--resolve`, cache, DoH, other resolver, or DNS unused | Confirm architecture and traffic generation method |
| Timestamps fail to match | Timezone mismatch, clock skew, source vs. ingest time | Normalize to UTC and preserve time source |
| Logs contain sensitive info | Scope too broad or unnecessary payloads retained | Narrow scope, redact secrets, shorten retention, restrict access |

## 16. Protecting Logs and Controlling Operational Costs

DNS queries can reveal internal services or individual activity; flow logs can reveal relationships between applications and assets. Therefore, data needs classification, an owner, and access policies.

### Mandatory Safeguards to Consider

- **Data minimization:** log only fields required for detection/investigation; omit payloads when flow metadata suffices.
- **Scope control:** ingest logs only from authorized assets and sources; avoid accidentally storing third-party data.
- **Access control:** restrict viewing, exporting, deleting, and configuring log sources; audit access to logs.
- **Transport security:** use authenticated, protected channels, especially when shipping logs off-host.
- **Integrity:** store raw logs/PCAPs under proper controls when needed, verify hashes/checksums, and audit changes.
- **Retention:** set storage lifetimes per investigative, legal, and privacy needs; purge automatically on expiry.
- **Health monitoring:** track source heartbeats, collector queues, dropped packets, ingest delay, and parser errors.
- **Cost awareness:** forecast events/second, bytes/event, growth rate, replication/indexing, and network egress.

For example, if a system receives an average of 20,000 flow records/minute at roughly 250 bytes per normalized record, estimated raw volume is:

\[
20\,000 \times 250 \times 60 \times 24
= 7\,200\,000\,000\ \text{bytes/day}
\]

This equals roughly **7.2 GB/day** in decimal units, before indexing, metadata, replicas, compression, retention, and query costs. This is a quantitative illustration, not a benchmark of Zeek or cloud products.

### Retention Guidance by Need, Not Fixed Defaults

| Data | Management Approach |
| --- | --- |
| Lab PCAPs | Keep briefly in lab area; delete on task completion if not needed as evidence |
| Normalized DNS and flow logs | Retain per security, privacy, investigative, and contractual requirements |
| Raw investigative logs | Strict access controls; consider tamper-resistance and timestamping |
| Practice reports | Keep sanitized data: timestamps, results, versions, log IDs |

No single retention day-count fits every organization. Owners must balance investigative needs, regulations, cost, and privacy; never extend retention indefinitely merely because storage seems cheap.

## 17. Real Deployment Design: Logging in the Right Place for the Right Purpose

When moving from lab to operations, follow this sequence:

1. **Define use cases:** investigating DNS abuse, detecting odd egress, or verifying network segmentation?
2. **Select observation sources:** resolver logs, firewall/NetFlow/IPFIX, Zeek sensors, or cloud-native flow logs; document coverage and blind spots.
3. **Design schema:** standardize asset IDs, resolver/sensor IDs, timestamps, tuples, DNS answers, actions, and event IDs where available.
4. **Design transport:** collectors, batching/queuing, encryption, authentication, retries, buffering.
5. **Set telemetry SLOs:** ingest latency, acceptable event loss, recovery when collectors fail.
6. **Run a pilot:** generate authorized traffic, reconcile source–destination logs, control volume.
7. **Tune detection:** reduce noisy alerts, write contextual rules; never treat every NXDOMAIN as an attack.
8. **Integrate with SOC/NOC:** owners, dashboards, runbooks, incident triage, escalation paths.
9. **Add regression tests:** re-verify visibility after DNS, firewall, routing, IDS/IPS, or log pipeline changes.
10. **Review periodically:** cost, coverage, parsers, missing fields, silent sources, and access permissions.

A logging change succeeds when **evidence shows the source emits events, the pipeline stores them, authorized personnel can query them, and downstream tools interpret semantics accurately**.

## 18. Lab Results Report Template

After the lab, fill in the report using actual observed evidence; never copy “PASS” from the example before observing it:

```text
LAB_ID: NETSEC-LAB-007
ENVIRONMENT: isolated Linux VM / loopback
APPROVED_SCOPE: 127.0.0.1, UDP/TCP 1053, TCP 8080
TIME_WINDOW: <record ISO-8601 with timezone>

DNS_SOURCE: dnsmasq
DNS_TEST_A: <PASS / FAIL / UNKNOWN / ERROR>
DNS_TEST_NXDOMAIN: <PASS / FAIL / UNKNOWN / ERROR>
DNS_LOG_FILE: <path, size, owner>

FLOW_SOURCE: Zeek offline from bounded tcpdump PCAP
FLOW_TEST_HTTP: <PASS / FAIL / UNKNOWN / ERROR>
PCAP_FILE: <path, size, capture window>
FLOW_LOG_FILE: <path, record count>

CORRELATION: <POSSIBLE_CANDIDATE / NO_MATCH>
LIMITATIONS: curl --resolve bypasses resolver DNS; loopback only
PRIVACY: synthetic domains and payload only
ISSUES: <errors, root cause, evidence>
CONCLUSION: <outcome and valid scope of conclusions>
```

### Artifacts to Deliver

| Artifact | Purpose |
| --- | --- |
| `dnsmasq.conf` | Proves loopback-only listening and logging config |
| `dns.log` | Actual DNS queries and timestamps |
| `dig` output | Proves answers/rcodes for each test |
| `lab.pcap` | Packet evidence within capture limits (when permitted to retain) |
| `zeek/conn.log` | Flow metadata generated from PCAP |
| Test results table | Distinguishes PASS/FAIL/UNKNOWN and observation scope |
| Limitations & risk report | Notes it does not prove firewall allow/deny or causal DNS → HTTP |

Never put PCAPs containing real data into repos or unauthorized sharing channels. Deliver only sanitized metadata and hashes of original evidence as required.

## 19. Extension Exercises

### Exercise A — Difference Between DNS A and AAAA

Generate A and AAAA queries for sample names, record rcode, answer, and DNS record counts; explain why missing an AAAA answer is not necessarily a DNS fault. In an approved dual-stack environment, design IPv6 flow visibility without expanding beyond lab scope.

### Exercise B — Distinguishing DNS Logs and Flow Logs in an Incident

Suppose DNS returns the right IP yet the client cannot connect over HTTP. Propose additional evidence needed from server health, routing, firewall deny logs, and captures. Explain why DNS logs alone cannot verify connectivity or blocking.

### Exercise C — Telemetry Loss

Simulate stopping dnsmasq or omitting capture during a short test window. Write monitoring logic distinguishing **zero traffic** from a **stopped collector**, using test markers and heartbeats. Never run stress tests or disrupt non-lab services.

### Exercise D — Correlation Behind NAT

Given synthetic data of two clients sharing one public IP behind NAT, propose required fields (NAT device, timestamp, translated source port, workload ID) before joining DNS to flows. State when `UNKNOWN` must be concluded due to insufficient evidence.

### Exercise E — Retention Decisions

For a network security investigation use case, build a retention table for DNS logs, flow logs, and PCAPs across hot/cold tiers, estimate volume, and explain how to protect sensitive data. Never choose retention solely from storage cost.

## 20. Self-Check Questions

**Question 1.** If the DNS query log shows `app.lab.test → 127.0.0.1`, can you confirm the user opened the application?

*Hint:* No. It could be an automated lookup, prefetch, or manual query; flow and application evidence are needed to confirm app-layer behavior.

**Question 2.** Why does Zeek `conn.log` not replace firewall deny logs?

*Hint:* `conn.log` reflects what the packet sensor observed and inferred state; it does not necessarily record policy/rule decisions or cover traffic taking other paths.

**Question 3.** In this lab, why does `curl --resolve` not prove DNS and HTTP followed the same resolution path?

*Hint:* Because that flag pins hostname–IP directly, skipping curl's DNS lookup. The `dig` query only provides independent DNS evidence.

**Question 4.** `dns.log` has entries yet `conn.log` has no record after the HTTP test. What are possible causes?

*Hint:* Capture started at the wrong time/interface/filter, missing packets, Zeek read the wrong PCAP, or the HTTP request did not run; inspect each stage.

**Question 5.** One sensor sees pre-NAT traffic while the DNS resolver sees only post-NAT client IPs. Can events be joined solely by IP and time?

*Hint:* Insufficient. You need NAT translation mappings, ports, timestamps, and device/workload IDs; otherwise conclude unknown.

**Question 6.** Why should you avoid storing unlimited full PCAPs on production networks?

*Hint:* They can capture payloads/secrets, explode storage, and create privacy risks; define clear scope, retention, data minimization, and access controls.

## 21. Acceptance and Cleanup Checklist

- [ ] Lab host and operator authorized to generate/collect traffic within scope.
- [ ] Resolver binds only `127.0.0.1:1053` and does not forward outside the simulated zone.
- [ ] DNS A, AAAA, and non-existent-name queries tested; results recorded with real rcodes.
- [ ] `dns.log` captures events and timestamps sufficient to trace each test.
- [ ] HTTP server binds only `127.0.0.1:8080`.
- [ ] `tcpdump` captures only `lo` and lab ports within a bounded window.
- [ ] `lab.pcap` contains test packets generated after capture started.
- [ ] Zeek parses the PCAP and creates `conn.log` with fields accurately explained.
- [ ] Correlation conclusion explicitly notes `curl --resolve` did not use the generated DNS query.
- [ ] PASS/FAIL/UNKNOWN/ERROR recorded from evidence, never inferred.
- [ ] Logs/PCAPs have appropriate read permissions and contain no out-of-scope real data.
- [ ] Report documents blind spots from DNS cache, DoH/DoT, NAT, IPv6, and routing.
- [ ] DNS, HTTP, and capture terminals stopped after collecting sufficient data.
- [ ] Lab files deleted or retained per policy; host default DNS untouched.

## Conclusion

Setting up **DNS logging and flow logging** is foundational to network security observability. DNS logs reveal name resolution queries and answers within the resolver's visibility; flow logs provide connection metadata recorded at the observation point. When log sources are configured purposefully, verified end-to-end, and correlated cautiously, operators can uncover monitoring blind spots, support investigations, and verify DNS security, segmentation, firewalls, VPNs, IDS/IPS, and cloud controls. The lab's value lies not just in producing `dns.log` and `conn.log`, but in **knowing precisely what each log proves, what remains unknown, and how to preserve trustworthy evidence**.
