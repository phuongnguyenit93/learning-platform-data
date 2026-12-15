# Collecting Packet Captures and Correlated Logs

**Packet capture (PCAP)** records packets observed at a network interface or monitoring point, whereas **logs** record events across different layers: endpoints, firewalls, DNS, VPNs, proxies, IDS/IPS, servers, and SIEMs. When a network outage or suspected intrusion occurs, a single data source is rarely enough to answer every question: *did the packet truly traverse the network, how did security controls handle it, did the application receive the request, and who initiated the connection?*

This lab belongs to the **Network Security Lab Project** chapter in the **SECURITY_NETWORK_SECURITY** module. Learners deploy a small lab to **generate simulated traffic, capture PCAP, save correlated logs, join events by time and flow identity, and write an evidence report**. These skills support verifying network segmentation, firewalls, VPNs, DNS, IDS/IPS, wireless networks, cloud infrastructure, and security incident response.

**Safety boundary:** capture traffic only on authorized devices, networks, and time windows. The core lab uses **127.0.0.1 (loopback)**, synthetic data, and a local web server; never monitor other users, never collect secrets, and never send traffic to the Internet. All production-network examples describe authorized investigative methodology, not instructions to scan or sniff live systems.

## 1. Learning Objectives and Deliverables

After this lesson, learners can:

1. Select the proper capture point and state the visibility limitations of each location.
2. Collect bounded packet captures with tcpdump or Wireshark, distinguishing capture filters from display filters.
3. Read TCP/IP metadata, identify TCP sessions, DNS queries, and TLS indicators without guessing encrypted payloads.
4. Synchronize timestamps between PCAP and logs, handling timezone differences, NAT, and session IDs.
5. Cross-check records across sender, receiver, and security devices to distinguish **sent**, **arrived**, **denied**, and **insufficient evidence**.
6. Ensure integrity, access control, and retention policies for PCAP/log files.
7. Complete an investigation report containing a timeline, evidence, conclusions, limitations, and recommendations.

**Expected lab deliverables:** one PCAP containing only simulated traffic, one server log file, a short timeline table, a field-correlation table, hashes of evidence files, and a conclusion report. Filenames in examples illustrate the learner's dedicated lab directory.

## 2. Why Are Both PCAPs and Logs Needed?

PCAPs and logs answer different sets of questions:

| Source | Typically Shows | Does Not Prove Alone |
| --- | --- | --- |
| PCAP at observation point | Observed packets, IPs/ports, TCP flags, timestamps, packet sizes, and payload if captured | Whether packets reached the final endpoint or were processed by the app |
| Firewall log | Rule, interface/zone, allow/deny verdict, session, NAT per platform | Full payload or application-level error root cause |
| DNS resolver log | Client, QNAME, QTYPE, answer or policy refusal | Client actually connected to the resolved IP |
| Proxy/WAF log | HTTP host/path/status, app rule, verdict per visibility capability | Flows bypassing the proxy or downstream backend activity |
| VPN log | User/tunnel, assigned IP, connection state, timestamps | Every user transaction inside applications |
| IDS/IPS alert | Signature/behavior match and associated flow | Attack definitely succeeded; alert may be false positive |
| Endpoint/EDR | Process, PID, account, socket, or connection event | Whether intermediate hops allowed packets through |
| Web/app server log | Request received, processed, and returned status | Individual packets dropped on the network path |
| NetFlow/IPFIX/cloud flow log | Flow tuple, bytes/packets, timestamps, action if source records it | Full payload or handshake details |

**Multi-source correlation** proves the full chain: process initiates connection → firewall allows → sensor observes packets → server receives request → server returns HTTP status. If any link in that chain is missing, state the limitation explicitly instead of filling gaps with assumptions.

For example, a firewall logging **ALLOW** does not guarantee application success: packets might drop at a later hop, DNS might be wrong, or the server might return 503. Conversely, seeing zero packets in one PCAP does not prove no connection occurred; you may have captured the wrong interface, used the wrong filter, traffic took an alternate route, or the sensor dropped packets.

## 3. Essential Terminology

- **Packet:** a unit of data transmitted over the network, containing headers and optionally payload.
- **Frame:** a link-layer unit carrying MAC/VLAN addresses depending on technology; not every capture includes Ethernet headers.
- **Flow / five-tuple:** commonly described by source IP, source port, destination IP, destination port, and protocol.
- **Session / connection:** communication context; TCP has a handshake and state, whereas UDP has no TCP handshake.
- **Capture point / vantage point:** actual location where a tool observes traffic; pre- or post-NAT, inside or outside VPN, before or after firewall.
- **Capture filter:** libpcap/BPF expression applied while capturing to minimize collected data.
- **Display filter:** post-capture view filter, e.g., in Wireshark; leaves underlying captured data unchanged.
- **Snap length (snaplen):** maximum bytes saved per packet; smaller than packet size truncates payloads.
- **Promiscuous mode:** NIC accepts frames not addressed to itself when infrastructure allows; does not mean seeing all switched traffic.
- **Dropped packet:** packet lost at the kernel/capture buffer, sensor, or link; reduces reliability of negative conclusions from PCAP.
- **Chain of custody:** process documenting who collected, handled, transferred, stored, and used evidence.

PCAP records data from the **sensor's perspective**, not a complete view of every connection on every device.

## 4. Defining the Investigative Question Before Capturing

Asking a concrete question guides capture placement and filtering:

| Question | Useful Vantage Point | Supporting Logs |
| --- | --- | --- |
| Did the client send SYN to the API? | Client interface or before firewall | Endpoint TCP logs, firewall flows |
| Did the firewall block the connection? | Before and after firewall if authorized | Firewall deny/allow logs with rule ID |
| Did DNS return a wrong answer or get policy-blocked? | Internal resolver or valid client | DNS query/response logs, DNS firewall |
| Did VPN carry traffic to the target subnet? | Gateway/tunnel endpoint per design | VPN session, route, and NAT logs |
| Did IPS generate an alert on time? | Inline sensor/TAP or packet broker | IDS/IPS alerts, signature ID, verdict |
| Did the server receive the HTTP request? | Server interface or reverse proxy | Web/app access logs and trace IDs |
| Can the cloud instance reach the service? | ENI/cloud traffic mirror if supported | Cloud flow logs, SG/NACL policies, app logs |

**Capture-point selection rule:** prefer the point that answers the question, minimizes sensitive data, and minimizes performance impact. Never capture all traffic on a production VLAN merely to investigate one host and one port.

## 5. Preparing Authority, Scope, and Data Safety

Before capturing PCAP on any network, confirm through written or accepted procedures:

1. **Scope:** asset, interface, subnet, IP, application, network zone, timeframe, protocol, and investigative question.
2. **Authority:** approver, system owner, data handler, and incident lead.
3. **Sensitivity:** PCAPs can hold cookies, tokens, sessions, internal secrets, user data, or unencrypted app payloads.
4. **Data volume limits:** filters, snaplen, disk quota, capture duration, and load limits.
5. **Stop triggers:** performance degradation, capture causing disk pressure, out-of-scope real data encountered, or application impact.
6. **Storage:** read permissions, encryption in transit/at rest, retention period, deletion method, and authorized evidence consumers.
7. **Integrity:** start/end timestamps, tool version, cryptographic hashes, and custodian handoff.
8. **Non-interference:** never alter firewalls, VPNs, DNS, or logging solely to generate evidence without an approved change.

In a personal lab, use only synthetic content. In real investigations, prefer metadata, keep capture windows short, filter out unrelated traffic **at capture time**, and follow organizational data protection policy. When redaction is needed for reports, preserve the protected original and produce a **redacted copy** with its own hash; never overwrite the original.

## 6. Loopback Lab Topology

This exercise uses one Linux host with **Python 3, curl, tcpdump**; **Wireshark/TShark** is optional. The machine runs both the web server and client over loopback:

~~~mermaid
flowchart LR
    C["Client curl"] -->|"HTTP GET, 127.0.0.1:8765"| L["Linux loopback (lo)"]
    L --> S["Python HTTP server"]
    L -.-> P["tcpdump → lab-011.pcap"]
    S -.-> A["http-server.log"]
    P --> T["Timeline / protocol analysis"]
    A --> T
~~~

**No Internet path exists.** Port 8765 binds strictly to 127.0.0.1, so other machines cannot access the web server via standard network interfaces. Unencrypted HTTP is acceptable here solely because data is completely synthetic and never leaves loopback.

On macOS, the interface is typically named **lo0**, not lo. On Windows, you can use Npcap/Wireshark with a supported loopback adapter or run the lab inside an isolated Linux VM. Packet capture requires appropriate OS privileges; use least privilege per lab policy.

### 6.1. Required Resources

| Component | Requirement |
| --- | --- |
| OS | Linux with loopback; terminal with authorized packet capture rights |
| Python 3 | Runs local web server; no external packages required |
| curl | Sends one HTTP request with a synthetic marker |
| tcpdump | Captures packets on interface `lo` |
| TShark/Wireshark (optional) | Inspects HTTP requests, streams, and timeline |
| Disk space | One empty lab folder and a few MB free |
| Data | Marker text file containing zero real info |

**Never begin by connecting to public services or downloading Internet files.** The lab's purpose is learning evidence collection and correlation, not probing external targets.

## 7. Step 1 — Create Synthetic Data and Lab Directory

In an authorized Linux environment, prepare a dedicated lab folder:

~~~bash
mkdir -p lab-pcap-011
cd lab-pcap-011

printf 'EXERCISE_ID=NET-PCAP-011\nDATA_CLASS=SYNTHETIC\n' > marker.txt

# Confirm only synthetic data exists before starting the server.
cat marker.txt
~~~

`marker.txt` contains only two learner-authored lines. Never copy customer documents, real logs, configs with secrets, or backups into this folder.

Record basic metadata:

~~~bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
hostname
~~~

Do **not** include real hostnames in publicly shared materials. In internal reports, use lab asset codes and specify the timezone, e.g., UTC.

## 8. Step 2 — Start the Loopback Web Server and Save Logs

In the first terminal, inside `lab-pcap-011`, run:

~~~bash
python3 -u -m http.server 8765 --bind 127.0.0.1 2>&1 | tee http-server.log
~~~

Properties:

- Service listens solely on **127.0.0.1:8765**.
- Python's `SimpleHTTPRequestHandler` serves files in the current working directory; therefore run only from a **dedicated lab folder holding exclusively non-sensitive data**.
- Output logs show timestamp, client IP 127.0.0.1, request line, and HTTP status.
- Paths and query strings print to logs, so markers must carry no secrets.
- `tee` saves logs to `http-server.log` for correlation while echoing to terminal.

If port 8765 is already used by another program, stop and identify that program first; you may choose another lab port, provided you **update it consistently** across server, capture, client, and analysis commands.

**Limitation:** this is a simple practice web server, not a production web server, reverse proxy, or security tool.

## 9. Step 3 — Capture Packets with tcpdump

In a second terminal, inside the same lab folder, start capture before issuing requests:

~~~bash
# On Linux; root/capture privileges must comply with OS policy.
sudo tcpdump -i lo -nn -s 256 -w lab-011.pcap 'tcp and port 8765'
~~~

Explanation:

| Flag | Meaning |
| --- | --- |
| `-i lo` | Captures only the loopback interface on Linux lab |
| `-nn` | Disables IP address and port-name resolution in tcpdump output |
| `-s 256` | Captures at most the first 256 bytes per packet, limiting storage; may clip payloads |
| `-w lab-011.pcap` | Writes packets in tcpdump's supported format (typically pcap) |
| `'tcp and port 8765'` | libpcap/BPF capture filter capturing only TCP for the lab port |

Wait until tcpdump reports it is listening before sending requests; once testing finishes, press **Ctrl+C** so tcpdump closes the file cleanly and prints received/kernel-dropped counts. If no packets appear because no request ran yet, never swap the filter for “capture everything”.

**Why choose snaplen 256?** Here we only need IP/TCP headers and the beginning of the HTTP request containing our short marker. When complex apps need fuller inspection, increase snaplen only under approved scope and data controls. If packets are truncated, never conclude the application sent a short payload.

### 9.1. Reference Capture Filters

Examples purely for understanding syntax, not instructions to capture addresses outside the lab:

~~~text
tcp port 8765

host 192.0.2.10 and tcp port 443

host 192.0.2.10 and (tcp port 443 or udp port 53)

src host 192.0.2.10 and dst host 198.51.100.20

(ip6 and tcp port 443) or (ip and tcp port 443)
~~~

**192.0.2.0/24 and 198.51.100.0/24** are documentation ranges, not real systems. Capture filters use BPF syntax; Wireshark display filters use a different syntax, such as **tcp.port == 8765**, **http.request**, or **ip.addr == 192.0.2.10**. Do not pass a display filter directly to tcpdump expecting it to work.

### 9.2. Selecting an Appropriate Capture Point

On Linux, `-i any` aggregates packets across interfaces, yet link-layer metadata differs and duplicate records may appear depending on infrastructure; it **does not solve** multi-node or VPN tunnel visibility. In the lab we know traffic uses **lo**, so target that interface instead of `any`.

On switched networks, capturing on one host port **misses unicast traffic between other hosts**. Sensors need TAPs, SPAN/mirror ports, packet brokers, or properly placed, authorized telemetry. SPANs can drop packets under heavy load; check drop counters before using a PCAP as negative proof.

## 10. Step 4 — Generate a Tagged Request

In a third terminal on the same host:

~~~bash
curl --noproxy '*' \
  --connect-timeout 3 --max-time 5 \
  -sS -o /dev/null \
  -w 'HTTP=%{http_code} bytes=%{size_download}\n' \
  'http://127.0.0.1:8765/marker.txt?exercise_id=NET-PCAP-011'
~~~

Expected output:

~~~text
HTTP=200 bytes=46
~~~

Byte counts vary if the marker file or line endings differ. **HTTP 200** shows the server received and served the file inside the lab. It is not proof that an external network firewall allowed traffic, as this flow stayed on loopback.

Marker **NET-PCAP-011** links requests across the PCAP and server logs. Markers must be synthetic, never replaced by real session tokens or user IDs.

In the first terminal, a log line similar to this should appear:

~~~text
127.0.0.1 - - [28/Nov/2026 14:00:00] "GET /marker.txt?exercise_id=NET-PCAP-011 HTTP/1.1" 200 -
~~~

This timestamp is **purely illustrative**; your machine prints current time per environment settings. Record host time and timezone in the report.

After the request, press **Ctrl+C** in the capture terminal to finalize the PCAP; once logs are verified, press Ctrl+C in the server terminal to finish the lab.

## 11. Step 5 — Re-Read the PCAP and Correlate Logs

First verify files are non-empty and inspect captured packets:

~~~bash
ls -lh lab-011.pcap http-server.log

# Read PCAP without DNS/service name resolution.
tcpdump -nn -tttt -r lab-011.pcap 'tcp port 8765'
~~~

Output should include:

- **SYN:** client initiating a TCP connection to 127.0.0.1:8765.
- **SYN, ACK:** server handshake reply if capture started early enough.
- **ACK:** completion of the three-way TCP handshake.
- Segments carrying the HTTP request, HTTP response, and ACKs, followed by connection teardown.
- On loopback, source and destination IPs are both 127.0.0.1; distinguish endpoints by **ports**, TCP flags, and sequence/acknowledgment numbers.
- If capture started late, SYN may be absent despite seeing the request. That is a **capture start-time limitation**, not proof the connection skipped a handshake.

With TShark if installed:

~~~bash
# Force dissector to treat TCP/8765 as HTTP for this lab.
tshark -r lab-011.pcap \
  -d tcp.port==8765,http \
  -Y 'http.request' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e http.request.method -e http.request.uri

# Find HTTP responses on the same lab port.
tshark -r lab-011.pcap \
  -d tcp.port==8765,http \
  -Y 'http.response' \
  -T fields \
  -e frame.time_epoch -e http.response.code
~~~

**Why `-d`?** HTTP on port 8765 is not always auto-dissected as HTTP by Wireshark. **Decode As** changes only post-capture parsing, not the packets themselves. If snaplen 256 truncated required headers, TShark may fail to parse the request; raise snaplen on a **fresh** lab capture if needed while keeping strictly synthetic traffic.

In Wireshark, open **lab-011.pcap**, apply display filter **tcp.port == 8765**, select a packet, inspect IP/TCP layers, find the TCP stream, and read the unencrypted **synthetic lab** HTTP exchange. Disable name resolution if hostname lookups obscure IP correlation. **Follow TCP Stream** reassembles payloads and can reveal sensitive data on real PCAPs; guard read permissions.

### 11.1. Correlating Events by Marker

| Evidence | What to Look For | Meaning |
| --- | --- | --- |
| curl command | HTTP status and byte count | Client sent request and received HTTP reply |
| Server log | `GET /marker.txt?...` and status 200 | HTTP server processed the synthetic request |
| PCAP | Port 8765, request URI, response code | Capture observed partial or full session packets |
| Timestamps | Ordering and offset across sources | Allows matching requests across time |
| Marker | NET-PCAP-011 | Prevents mixing with other lab requests |

If one side lacks the marker while others show it, check **capture point, filters, timestamps, truncation, decoders, and log buffering** before concluding a network outage occurred.

## 12. Timing Differences Between PCAPs and Logs

### 12.1. Timestamp Normalization

Most event records carry one or more timestamps:

- **Event time:** when activity happened per the log-producing host's clock.
- **Capture timestamp:** when the sensor stamped an observed packet.
- **Ingest time:** when SIEM or central log storage received the record.
- **Processing/alert time:** when an analytics rule generated an alert.

These timestamps need not match. SIEMs can ingest logs tens of seconds or minutes late, especially across network queues.

Illustrative example:

| Source | Original Timestamp | Normalized UTC | Notes |
| --- | --- | --- | --- |
| PCAP | Epoch 179585... (example) | Per `frame.time_epoch` | Convert from actual epoch value |
| Web server | 28/Nov/2026 14:00:00 +07:00 | 2026-11-28T07:00:00Z | Default Python log may omit offset |
| Firewall | 2026-11-28T07:00:00.130Z | Unchanged | May reflect policy evaluation time |
| SIEM ingest | 2026-11-28T07:00:03Z | Unchanged | Ingest lag ≈ 3 seconds |

Abbreviated epoch values in the table **must not be used for calculations**; real reports must preserve full precision and source formats.

**Important:** Python `http.server` logs typically display local time **without an explicit timezone**. When joining with PCAP, verify the host's configured timezone and clock drift. Never assume an offset-less timestamp is UTC.

### 12.2. Checking Clocks and Ordering

- Synchronize critical infrastructure via NTP or organization-managed time services.
- Record clock sync status and known drift at collection time, especially across firewalls, endpoints, and SIEMs in different timezones.
- Convert timestamps to UTC for sorting; local time may be shown alongside for operators.
- Never sort by **ingest time** to infer network event ordering when reliable event times show otherwise.
- If two records sit 50 ms apart while clock skew could be 2 seconds, conclude only that they occurred **close in time**, not a strict before–after sequence.

### 12.3. Using Markers and Flow IDs

In the lab, the URL marker provides a strong link between HTTP logs and PCAP. In production, use authorized system-generated identifiers such as request IDs, trace IDs, session IDs, DNS transaction IDs, 5-tuples, and timestamps.

Never embed secrets in markers just to “search easily” in logs. Markers must be non-sensitive random IDs or exercise tags with clear scope.

## 13. Correlating Flows Across Multiple Devices

In real network investigations, one flow can take different forms due to **NAT**, load balancers, proxies, and VPNs:

~~~mermaid
flowchart LR
    C["Client 10.20.0.15:51000"] --> F["Firewall / NAT"]
    F -->|"Public source 203.0.113.10:61000"| P["Proxy / edge"]
    P --> S["Server 198.51.100.20:443"]
    F -.-> FL["Firewall log: pre/post NAT"]
    P -.-> PL["Proxy log: request ID"]
    S -.-> SL["Server log"]
    FL --> COR["Correlation"]
    PL --> COR
    SL --> COR
~~~

Addresses in `203.0.113.0/24` and `198.51.100.0/24` are **documentation ranges**, not real servers. Port numbers are also hypothetical.

### 13.1. Which Keys Join Records?

| Field | Utility | Limitations |
| --- | --- | --- |
| Source/destination IP | Identifies endpoints at a single hop | NAT/proxies/IPv6 translation alter addresses |
| TCP/UDP ports | Separates connections sharing an IP | NAT may remap source ports; ports get reused |
| Protocol | TCP, UDP, ICMP, etc. | Insufficient to identify a session |
| Timestamp | Narrows correlation window | Clocks drift; ingest lags |
| NAT/session ID | Connects pre-NAT/post-NAT on a specific device | Not standardized across vendors |
| HTTP request/trace ID | Joins proxy and application logs | May not propagate across every hop |
| Zeek `uid` | Joins Zeek logs for one connection when recorded | Not a global cross-device ID |
| Suricata EVE `flow_id` | Joins events of one flow within a single sensor | Cannot replace IP/port/time across sensors |
| TCP stream index | Groups packets inside one Wireshark/TShark file | Meaningful only locally to that file/session |

**Never join events solely by a single IP or single timestamp** on busy networks. One public NAT IP can mask thousands of concurrent connections; require at least protocol, ports, time window, and NAT mappings if available.

### 13.2. Recommended Correlation Rules

1. Use a **time window narrow enough** for synchronized clocks, yet no narrower than observed skew/lag.
2. Match protocol and 5-tuple at each vantage point and confirm flow direction.
3. Read NAT translations or proxy request IDs to bridge hops.
4. Check TCP flags, byte/packet counts, durations, and response codes to distinguish similar sessions.
5. Check whether other sensors saw the same flow; mark branches lacking evidence.
6. Record correlation **confidence**: confirmed, high probability, or insufficient evidence.

## 14. Extending Investigations: DNS, HTTPS/TLS, and VPN

The loopback lab uses plain HTTP so request/response visibility is clear. Enterprise networks routinely involve DNS, HTTPS/TLS, VPNs, and QUIC.

### 14.1. DNS

In an authorized investigation, verify:

1. Which resolver did the client query, with what QNAME/QTYPE, and when?
2. Which IP did the resolver return, or was there NXDOMAIN/timeout/SERVFAIL or a DNS firewall block?
3. Did the client initiate a flow to the returned IP right afterward?
4. Does the domain resolve to multiple CDN IPs or did stale cache alter expectations?

A successful DNS query **does not prove** the server connection succeeded. DNS over HTTPS (DoH) or DNS over TLS (DoT) prevents queries from appearing as UDP/53 packets on ordinary network sensors; inspect telemetry at the relevant resolver, proxy, or endpoint.

### 14.2. HTTPS/TLS

PCAP typically reveals IPs/ports, TCP handshakes, partial TLS handshake metadata, packet sizes, and direction, yet **cannot read encrypted application content**. Hostnames from SNI may appear depending on protocol/config and ECH; never assume SNI is always present in PCAP.

Investigating HTTP status codes over TLS typically requires reverse proxy, load balancer, application, or authorized inspection logs. Extracting private keys, breaking TLS, or enabling live traffic decryption is not required for this exercise.

### 14.3. VPNs, Tunnels, and Overlays

- Sensors **outside a tunnel** may see only tunnel endpoints and encrypted outer packets.
- Sensors **inside a tunnel** or post-decryption at a gateway can see inner IPs/ports per visibility design.
- Inspect IPsec/IKE sessions, VPN user/session IDs, routes, NAT, policy selectors, and session timestamps.
- In cloud overlays and container networks, pull telemetry from hosts, CNIs, virtual switches, or cloud flow logs.

Never conclude two hosts did not communicate simply because an outer interface captured encrypted tunnel packets hiding inner destinations.

## 15. Connecting with Firewall, IDS/IPS, DNS, and Cloud Logs

An investigative workflow often follows **detection → path verification → policy reconciliation → impact confirmation**.

### 15.1. Firewalls

Fields to collect per device capability:

~~~text
timestamp_utc
device_id / virtual_context
src_zone, src_ip, src_port
dst_zone, dst_ip, dst_port
protocol
action: allow / deny / drop / reset / ...
policy_id / rule_name
pre_nat_src, pre_nat_dst
post_nat_src, post_nat_dst
session_id, bytes_sent, bytes_received
~~~

Not every firewall logs all of these. A DENY event only proves that firewall processed packets at its vantage point; explaining why a server missed a request still requires checking alternate paths and the exact policy enforcement point.

### 15.2. IDS/IPS

IDS/IPS alerts typically include signature ID, action, severity, sensor interface, source/destination, and timestamp. Reconcile alerts against PCAPs/flows before declaring traffic an active attack. Depending on operating mode, an IPS may drop, reject, or merely alert; never infer a block solely from a signature-name event.

In Zeek, related logs join via **`uid`** and connection fields; in Suricata EVE, events on one flow join via **`flow_id`** within the same source. Neither ID is a global cross-system application request ID.

### 15.3. Cloud Flow Logs

In cloud platforms, flow logs are typically interval-aggregated metadata carrying potential lag and service-specific scope limits. An ACCEPT/REJECT record does not reveal payload or necessarily pinpoint which security group rule matched. Combine with SGs/NACLs, route tables, NAT, endpoint policies, and application logs.

### 15.4. Wi-Fi and Remote Access

For Wi-Fi, you may need AP/controller logs, 802.1X/RADIUS, DHCP, roaming, VLAN assignment, and association events. Capturing Ethernet solely at a server misses clients dropping off Wi-Fi or failing 802.1X before emitting IP packets. Place captures and pull logs at the suspected layer.

## 16. Recognizing Phases of a TCP Session

To interpret PCAPs accurately, understand basic signals:

| Signal | Common Interpretation | Caution |
| --- | --- | --- |
| SYN from client | Client proposes opening a TCP connection | Does not prove target received it |
| SYN-ACK from server | Target replies to connection setup | Cross-check sensor placement and matching session |
| ACK completing handshake | Three-way handshake visible | Does not prove app processed a request |
| Retransmission | Segment resent or inferred as duplicate/missing by analyzer | Can stem from loss, capture drops, reordering, or offload |
| RST | One endpoint or middlebox resets flow | Needs context to identify which actor/hop sent it |
| FIN | Graceful TCP stream close | Does not by itself indicate app error |
| HTTP 4xx/5xx | App or proxy returned refusal/error status | May be app policy rather than firewall |
| TLS alert | TLS protocol message | Inspect alert level/description, direction, and protocol version |
| ICMP unreachable | Network/destination reachability message | May be filtered by firewalls or unrepresentative of whole path |

Never conclude “under attack”, “firewall bug”, or “packet loss” from a single TCP flag. Inspect the **entire session sequence**, app behavior, and capture location.

### 16.1. Real TCP Retransmission or Capture Artifact?

On hosts with NIC offloads like TSO/GSO/GRO, host-local captures can show unusual packet sizes or “bad” checksums compared to wire traffic. Wireshark may flag invalid checksums caused by offload rather than real corruption. On loopback, kernels also shortcut certain checks differently from physical Ethernet.

When suspecting packet loss, examine sequence/ACK numbers, TCP RTT, capture drop stats, NIC health, interface error counters, links, and app logs. Where authorized, compare PCAPs on **both ends of a link** to prove where packets disappeared.

## 17. Capturing Enough Without Over-Collecting

Oversized captures bloat storage, expose sensitive data, and slow analysis. Undersized captures or bad filters lose critical proof.

**Practical principles:**

- Capture only the **interface** carrying the target traffic.
- Filter tightly by approved host/subnet/port/protocol and time window.
- Document snaplen goals: metadata-only vs. exact payload slice needed and why.
- For bursts, use ring buffers/rotation within disk limits per tool docs so PCAPs never fill partitions.
- Track kernel/sensor dropped packets alongside captured counts.
- Capture a brief window **before, during, and after** the event where automated triggers permit rather than starting only after an alert fires.
- Never modify original captures; analyze read-only copies.
- Ensure app, firewall, and IDS/IPS logs have long enough retention to correlate with PCAPs.

**Lab limit:** `-s 256` and capturing a few requests suffices to practice the workflow; it is not a baseline for production traffic or IDS/IPS throughput benchmarking.

## 18. Verifying Integrity and Preserving Evidence

After stopping capture, compute SHA-256 hashes and metadata for PCAP and log files:

~~~bash
sha256sum lab-011.pcap http-server.log
ls -lh lab-011.pcap http-server.log
~~~

Sample manifest record (not output from a live run):

~~~text
exercise_id: NET-PCAP-011
capture_point: 127.0.0.1 / lo (Linux lab)
capture_filter: tcp and port 8765
snaplen: 256
capture_start_utc: <UTC start>
capture_end_utc: <UTC end>
pcap_file: lab-011.pcap
pcap_sha256: <hex SHA-256 from tool output>
server_log_file: http-server.log
server_log_sha256: <hex SHA-256 from tool output>
collector: <authorized lab operator>
storage_classification: internal-training
retention: <approved period>
notes: synthetic traffic only; no Internet destinations
~~~

Hashes detect post-collection tampering; **hashes alone do not prove trustworthy provenance or unbroken chain of custody**. Record who captured, on which device, clock status, filters, timestamps, transfer steps, storage permissions, and any redactions.

If extracting a PCAP subset to share, protect the original and compute a **separate hash for the extract**. Never upload real PCAPs/logs to public online analysis tools without proper authorization and data-security review.

## 19. Organizing an Investigative Timeline

Standardize on one timezone (preferably UTC) and separate **observations** from **inferences**.

Illustrative simulated sequence:

| UTC Time (Illustrative) | Source | Event | Confidence |
| --- | --- | --- | --- |
| 07:00:00.000 | Client curl | Sends GET marker | High with terminal log |
| 07:00:00.010 | PCAP lo | TCP SYN to 127.0.0.1:8765 | High at capture point |
| 07:00:00.018 | PCAP lo | HTTP request URI carries exercise_id | High if payload untruncated |
| 07:00:00.020 | Server log | GET marker, 200 | High for app handling |
| 07:00:00.024 | PCAP lo | HTTP response 200 | High if dissector matches |
| 07:00:00.030 | Client curl | Prints HTTP=200 | High for client outcome |

Timestamps are **hypothetical teaching numbers**. In real logs, keep original precision and convert carefully; never invent milliseconds when servers log only seconds.

### 19.1. Accurate Lab Conclusion

If curl receives 200, the server log records the request, and PCAP shows the HTTP request/response, you may conclude:

> In the loopback lab, the client sent a synthetic request, the web server processed it and returned HTTP 200, and capture on interface `lo` observed packets of the corresponding session.

You cannot conclude:

- The corporate Internet firewall permitted traffic.
- Organizational IDS/IPS detected an attack.
- Data exited the host.
- TLS is secure or the application properly authenticates users.
- Every packet was captured if drop statistics were not inspected.

**Write what the PCAP/logs actually prove, not what you wish they proved.**

## 20. Multi-Source Log Case Study Exercise

Assume an internal app has client **10.40.20.15** calling API **10.50.30.25:443** across a firewall. Client reports timeout. Evidence snippets (synthetic, not from a real system):

~~~text
A - Endpoint:
  10:12:01.100Z connect(10.50.30.25:443) started
  10:12:06.100Z connect timeout

B - Firewall:
  10:12:01.101Z src=10.40.20.15:50120 dst=10.50.30.25:443
  action=allow rule=APP_TO_API policy_version=42

C - Pre-firewall PCAP:
  10:12:01.100Z SYN 10.40.20.15:50120 -> 10.50.30.25:443
  10:12:02.200Z TCP SYN retransmission (per analyzer)

D - Post-firewall PCAP:
  no capture available

E - API server log:
  no request seen for this client in window 10:11-10:13Z
~~~

### 20.1. Questions to Answer

1. Is it proven the firewall dropped the packets?
2. Does firewall ALLOW prove the API received the request?
3. What could cause the API log to show no request?
4. Where should the next capture be placed and with what scope?
5. If NAT or a load balancer sits in between, what extra fields are needed?
6. When is this a confirmed network outage versus **INCONCLUSIVE**?

### 20.2. Analytical Approach

- A, B, and C show the client emitted SYN and the firewall logged a matching allow decision.
- Without D, there is **insufficient evidence** packets left the firewall or reached the API. Missing SYN-ACK pre-firewall could reflect return routing, destination failure, downstream filtering, routing, packet loss, or sensor limits.
- Missing API access logs makes sense if the TCP handshake never finished; the HTTP app never received a request.
- Next, add a capture **post-firewall or near the API**, check firewall session/NAT logs, routes, and interface counters under proper testing authority.
- If a load balancer sits in front, inspect target health, listener rules, and proxy/app logs. If traffic traverses a tunnel, confirm whether sensors sit inside or outside the tunnel.
- Interim conclusion: **the client failed to establish a TCP connection in the observation window; the fault lies in one or more segments lacking sufficient evidence**.

Never modify a firewall rule to “test letting it through” without approval; temporary changes can alter evidence and introduce security risk.

## 21. Common Mistakes in Collection and Analysis

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Capturing wrong interface | Sees no traffic and wrongly concludes host never sent | Check routing, tunnels/overlays, real interfaces, and sensor placement |
| Starting capture too late | Misses SYN, DNS query, or session setup | Note window; re-capture in lab with earlier trigger |
| Overly narrow or bad filter syntax | Loses critical packets | Validate capture filter first; distinguish BPF vs. display filters |
| Using `-s` too short | Loses payload needed for inspection | Document snaplen; re-capture synthetic traffic at permitted size |
| Capturing all traffic in production | Data leakage, high load, full disks | Narrow scope, cap time/size, require approval |
| Ignoring dropped packets | False negative conclusions from incomplete PCAP | Save drop stats, sensor health, and stated limitations |
| Assuming offload checksum errors are wire faults | Misdiagnoses physical link faults | Account for TSO/GSO/GRO offload and capture elsewhere |
| Joining events solely by post-NAT IP | Mixes up sessions of different clients | Correlate ports, timestamps, translation/session IDs |
| Equating SIEM ingest time with event time | Broken timeline ordering | Normalize to UTC and account for clock skew |
| Treating a DNS query as an HTTP connection | Misattributes behavior | Look for live flow to the IP/port and target logs |
| Assuming TLS makes monitoring impossible | Overlooks metadata and endpoint evidence | Combine flows, proxy, EDR, and authorized app logs |
| Treating firewall ALLOW as delivery | Misses downstream drops or app failures | Combine multi-point PCAPs and server logs |
| Treating IDS alert as successful exploit | Misjudges incident severity | Verify traffic, applicable payload, and impact |
| Editing the original PCAP | Destroys evidentiary integrity | Keep immutable original; work on read-only copies |
| Sharing PCAPs without access control | Exposes secrets/PII | Restrict access, encrypt, retain/transfer/purge per policy |

## 22. Assessing Evidence Quality

Evaluate dataset quality across these axes:

| Axis | Question | PASS When |
| --- | --- | --- |
| Authorization | Were capture point and traffic in scope? | Clear authorization and purpose |
| Coverage | Captured the right interface, window, and protocol? | Capture config log and stats exist |
| Integrity | Do files have hashes, manifest, collector, and timestamps? | Protected immutable original exists |
| Clock accuracy | Are device timezones/skews identified? | Timeline converts cleanly to UTC |
| Correlation | Do log sources share markers/flows? | Multi-field cross-check evidence exists |
| Fidelity | Duration adequate, low drops, suitable snaplen? | Sufficient to answer scoped question |
| Privacy | Only authorized data collected, sharing restricted? | Zero out-of-scope data leaked |
| Interpretation | Do conclusions reflect evidence vs. speculation? | Limitations and alternative hypotheses stated |
| Actionability | Are next steps or retests clear? | Owner knows what to check or fix |

Apply **PASS / FAIL / INCONCLUSIVE** per axis rather than forcing everything into binary pass/fail. For instance, a PCAP missing the initial handshake alongside an HTTP 200 server log may still answer “did the server handle the request?”, yet cannot measure TCP connect latency.

## 23. Complete Lab Report Template

~~~text
TITLE: Collecting PCAP and Correlating HTTP Server Logs
EXERCISE_ID: NET-PCAP-011

SCOPE:
  Host: Learner-managed Linux lab
  Interface: lo
  Network: 127.0.0.1 only
  Protocol/port: TCP/8765, HTTP synthetic
  Authorization: personal lab, zero production traffic

OBJECTIVE:
  Prove synthetic request appears in both PCAP and server logs,
  correlating timestamps and HTTP outcome.

TOOLS:
  tcpdump; curl; Python 3 http.server; TShark (optional)

COLLECTION:
  PCAP: lab-011.pcap
  Capture filter: tcp and port 8765
  Snaplen: 256
  Capture start/end UTC: <record actual times>
  Packets captured/kernel dropped: <record actual stats>
  Server log: http-server.log

INTEGRITY:
  SHA-256 PCAP: <computed from actual file>
  SHA-256 server log: <computed from actual file>
  Collector: <authorized operator>
  Storage location: <access-controlled path>

RESULT:
  Client HTTP status: <actual>
  Server request path: <actual>
  PCAP request/response: <present or absent and packet numbers>
  Correlation marker: NET-PCAP-011
  Clock offset / timezone: <recorded>

CONCLUSION:
  <interpretation grounded in both PCAP and logs>
LIMITATIONS:
  Loopback only; no Internet, firewall, or TLS inspection.
NEXT STEPS:
  <if any> improve filters, timestamps, logging, retest.
CLEANUP:
  Stopped server/capture; handled files per lab retention.
~~~

When adapting this report for real investigations, add incident/ticket ID, asset owner, chain of custody, approvals, data classification, evidence storage links, related config changes, and access controls.

## 24. Practice Checklist

### Before Capture

- [ ] Specific investigative question and observation goal defined.
- [ ] Confirmed owner, asset, interface, and collection scope.
- [ ] No real data or non-lab resources in loopback example.
- [ ] Filters, duration, snaplen, and disk caps defined.
- [ ] Timezones and clock status of log sources checked.
- [ ] Storage location, read permissions, retention, and handler defined.

### During Capture

- [ ] Started `tcpdump` before issuing synthetic request.
- [ ] Client sent marker `NET-PCAP-011` to `127.0.0.1:8765`.
- [ ] Server log recorded request and response code.
- [ ] Stopped capture with Ctrl+C and recorded packet/drop stats.
- [ ] Did not change filters or interface without logging a new capture session.

### After Capture

- [ ] Verified PCAP/logs exist, are readable, and stay within scope.
- [ ] Distinguished capture filters from display filters.
- [ ] Correlated timestamps, request marker, 5-tuple, and status.
- [ ] Recorded SHA-256 hashes and file custody/protection info.
- [ ] Documented what evidence can and cannot prove.
- [ ] Wrote clear timeline, conclusions, and limitations.
- [ ] Stopped lab processes and cleaned up data per policy.

## 25. Self-Check and Extension Questions

1. A firewall logs ALLOW yet the application has no access log: where should you investigate and why?
2. Why does a PCAP missing SYN not automatically prove the TCP session lacked a three-way handshake?
3. With `-s 256`, what truncation risks affect HTTP or TLS analysis?
4. What is the difference between a BPF capture filter and a Wireshark display filter?
5. Why can't you join a pre-NAT firewall log and post-NAT proxy log purely by source IP?
6. Name three helpful fields for correlating packets with DNS resolver logs.
7. How does encrypted TLS affect visibility into URLs, HTTP status codes, and payloads?
8. If a server log omits timezone, what must you do before joining it with `frame.time_epoch`?
9. Why is a SHA-256 hash necessary yet insufficient for chain of custody?
10. When `tcpdump` reports kernel dropped packets, which conclusions from the PCAP become weaker?
11. On an IPsec network, where should you capture to inspect inner traffic rather than only tunnel endpoints?
12. Why does an IDS alert not equal a confirmed successful intrusion?
13. State PASS/FAIL/INCONCLUSIVE criteria for the objective “server received the synthetic request”.
14. If a new firewall rule causes timeouts, how should you collect packets and logs before/after the enforcement point?
15. Post-investigation, which data must be access-restricted or purged per retention?

### Optional Advanced Exercises

- **Adjust snaplen in the lab:** compare two captures at `-s 96` and `-s 256` on synthetic traffic, noting which fields truncate and become inconclusive.
- **Test multiple requests:** send two distinct synthetic markers to the same loopback server, separating them by URI and TCP stream. Never use real accounts or tokens.
- **Simulate delayed logs:** build a timeline table where SIEM ingest lags server events; sort by event time instead of ingest time.
- **Missing-evidence analysis:** use Section 20's scenario to propose a second capture point, needed log fields, and an appropriate interim conclusion.

**Takeaway:** a PCAP reflects only **the packets observed by a sensor at a specific location and time**. Investigative value emerges when PCAPs are joined with source/destination, firewall, DNS, VPN, IDS/IPS, and application logs via timestamps, 5-tuples, NAT/session IDs, and markers. Safe collection, proven integrity, explicit limitations, and avoiding overreach turn raw network captures into reliable operational and security evidence.
