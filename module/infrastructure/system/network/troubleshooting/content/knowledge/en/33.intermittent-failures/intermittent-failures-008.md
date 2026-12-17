# Using Rolling Packet Captures to Preserve Pre-Failure Evidence

An application occasionally logs **TCP connection resets**, **TLS handshake timeouts**, or **slow DNS resolution** for a few seconds and then recovers. By the time an alert fires and an engineer launches `tcpdump`, the event is already over; a PCAP started *after* the failure cannot tell whether the client sent a SYN, what the DNS resolver answered, or whether a proxy sent an RST earlier. Meanwhile, capturing every packet forever into **one unbounded file** fills disks, leaks sensitive data, and causes new outages.

The solution is **pre-failure packet capture using bounded rolling files** (*rolling packet capture*, *ring buffer*): multiple small files are written in sequence, and the **oldest file is overwritten/deleted cyclically** once the configured bound is reached. When a failure signal arrives, the operator must **stop or freeze rotation in time**, preserve the **before–during–after** window, and correlate it with app logs, TCP counters, proxy logs, and routes. This is an evidence-collection method—**not automatic proof of root cause**.

This lesson belongs to the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module, practicing diagnosis from symptoms and blast radius through DNS, IP, routing, TCP, TLS, and HTTP using packets, logs, and controlled measurements. Illustrative destination `api.example.test` and addresses `192.0.2.10`, `198.51.100.20`, `203.0.113.80` are examples only. Live packet captures require proper authorization, clear purpose, PII protection, and strict adherence to approved scope.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **captures must run before the incident**, and distinguish plain *rotation* from a **bounded ring buffer**.
2. Size file counts, file sizes/durations, **minimum pre-failure retention**, peak write rates, and disk reserves.
3. Use **`tcpdump -C` with `-W`** for size-based rings, and explain why **`tcpdump -G` with `-W`** behaves differently.
4. Use **`dumpcap -b filesize/duration` with `-b files`** to maintain size- or time-bounded ring buffers.
5. Select **capture interface, BPF filter, snaplen, and kernel buffer** to preserve essential metadata while minimizing unneeded data.
6. Read **packet capture drop counters** and NIC/kernel counters, stating limitations when packets are absent.
7. Preserve evidence safely: **freeze promptly after failure**, close open files cleanly, record metadata/checksums, and restrict access.
8. Correlate **SYN/SYN-ACK/RST, DNS query/response, TLS ClientHello, ICMP PTB, and QUIC UDP** events with logs and tests.
9. Analyze brief, rare failures under fluctuating traffic and NAT/proxies/service meshes.
10. Write confidence-calibrated conclusions targeting the true mechanism instead of tweaking firewalls, MTU, or DNS arbitrarily.

## 2. Why Do You Need Evidence *Before* the Failure Timestamp?

~~~mermaid
flowchart LR
    A["08:59:30 operating normally"] --> B["09:00:01 DNS/TCP starts failing"]
    B --> C["09:00:03 client timeout"]
    C --> D["09:00:25 alert arrives"]
    D --> E["09:00:40 engineer logs in"]
    E --> F["09:00:50 manual capture too late"]
    A -.-> G["Rolling PCAP already running pre-failure"]
    G -.-> B
    G -.-> C
    G -.-> H["Freeze and preserve 08:59:30–09:00:10"]
~~~

If an outage lasts only 2 seconds, **detection + alerting + human response time** can exceed the incident by tens of seconds. A capture started at 09:00:50 misses everything at 09:00:01. For random glitches, catching the exact moment manually has near-zero odds.

**The goal of a rolling ring** is preserving a sufficient "sliding history window" without unbounded disk growth. Hence **actual retention must exceed detection delay plus freeze time**, plus a pre-failure baseline. Raw disk capacity alone does not guarantee retention time if traffic bursts sharply.

## 3. How Do Rotation and Ring Buffers Differ?

| Mechanism | Behavior | When Appropriate |
| --- | --- | --- |
| **Single continuous file** | PCAP grows infinitely until stopped or disk fills | Short supervised labs, low traffic |
| **Unbounded time rotation** | New file every N seconds; old files remain | Dedicated retention daemon and ample disk |
| **Unbounded size rotation** | New file every N bytes; old files remain | Supervised captures with external cleanup |
| **Bounded file ring** | Keeps at most ~N files, overwriting/deleting oldest | Sudden intermittent failures needing pre-event history |
| **In-memory packet ring** | Holds packets briefly in RAM/driver | Ultra-low latency, specialized tooling |
| **Triggered capture** | Starts only when an event fires | Useful post-trigger; **loses pre-event** without prebuffer |

Not every option called **rotate** builds a **ring buffer**. Specifically in `tcpdump`:

- **`-C` + `-W`**: in common `tcpdump`/`libpcap` builds, caps file count and **wraps around to overwrite from the start** once full.
- **`-G` + `-W`**: for time-based rotation, **`-W` can cap total rotated files and then exit**, **not necessarily looping forever** like `-C` + `-W`.
- **`dumpcap -b files:N`** paired with **`-b filesize:...`** or **`-b duration:...`** implements a **file-count-bounded ring buffer** per `dumpcap` semantics.

**Never copy a command from a blog straight into production without testing file naming and overwrite behavior on your exact version.** Misunderstanding flags can halt capture before the incident or overwrite the very evidence you just caught.

## 4. Architecture: Capture Running, Trigger Arrives, Evidence Frozen

~~~mermaid
flowchart TD
    A["Select host/interface/filter/snaplen"] --> B["Run bounded ring buffer"]
    B --> C["Monitor disk, capture drops, process liveness"]
    C --> D{"Failure event detected?"}
    D -->|Not yet| B
    D -->|Yes| E["Log UTC t0, source, destination, request ID"]
    E --> F["Keep brief post-event window if permitted"]
    F --> G["Stop writer cleanly or freeze snapshot per runbook"]
    G --> H["Verify PCAP files closed cleanly and readable"]
    H --> I["Save metadata and checksums, enforce ACLs"]
    I --> J["Analyze PCAP, logs, counters, traces in same window"]
    J --> K["Conclude with evidence and stated limits"]
~~~

A **ring buffer does not detect failures by itself**. You need an alerting signal (HTTP timeout, connect failure, health check, synthetic probe, user report, anomaly metric) and an authorized responder/automation able to **stop/freeze** before pre-event files get overwritten. If estimated retention is 5 minutes yet alerts take 15 minutes, the rolling capture **no longer holds the incident** even though the process is happily running.

## 5. Choosing Observation Points from the Investigative Question

| Question | First Capture Point | Second Point If Needed |
| --- | --- | --- |
| Did the client send a DNS query? | Client NIC/namespace or DNS egress path | Resolver server |
| Did TCP SYN reach the backend? | Client or proxy upstream interface | Backend receive interface |
| Who sent the RST? | Both ends of the same TCP hop | Firewall/NAT/proxy logs |
| Was TLS ClientHello sent? | Client TCP leg, close to client | Proxy/LB TLS termination side |
| Is UDP/QUIC traffic flaky? | Client UDP leg | Server/LB UDP listener |
| MTU black hole? | Source/egress interface | Destination or tunnel exit, ICMP path |
| Kubernetes cross-node failure? | Pod veth / host CNI egress | Destination node/Pod |
| VPN/mesh packets lost? | Inner tunnel interface | Outer physical interface / gateway decrypted side |

**One vantage point sees only part of the path.** Whenever a proxy terminates TCP/TLS, client→proxy and proxy→backend are separate TCP connections, NAT can alter source IP:port, and TCP sequence numbers cannot be matched across the proxy. Join legs with request IDs, proxy `upstream_host`, and timestamps.

## 6. Documenting Scope Before Capturing

~~~text
Ticket / change approval: INC-EXAMPLE
Time (UTC): 2026-12-08T09:00:00Z start
Source: node-a / interface ens5 / namespace host
Target flow: client 192.0.2.10 ↔ backend 198.51.100.20:443
Protocol: TCP/443 + necessary ICMP
Capture tool/version: tcpdump ... (record real version)
Mode: bounded ring; max 12 files; ~50 MB/file
Snaplen: 192 B; payload may be truncated
Trigger: synthetic TCP timeout > 2 s across 3 checks
Pre-event wanted: ≥15 minutes
Expected alert-to-freeze delay: <2 minutes
Retention/storage access: restricted, encrypted per policy
Stop/rollback owner: Network on-call
~~~

Times and limits above are illustrative, **not organizational policy**. Record tool version, timezone, interface, BPF, snaplen, file naming, permissions, justification, and expiration before starting.

## 7. Picking the Right Interface: Host, Pod, Bridge, Tunnel

On Linux (read-only):

~~~bash
ip -br addr
ip route get 198.51.100.20
tcpdump -D
~~~

`tcpdump -D` lists interfaces visible to `libpcap` (OS/privilege dependent); appearing in the list does not guarantee traffic flows there. `ip route get` performs a route lookup in the shell's context, whereas proxies, containers, VRFs, policy routing, or NAT can send real app traffic elsewhere.

- **`ens5`/`eth0`:** typically sees host NIC packets, potentially post-NAT or encapsulated.
- **`veth`/Pod `eth0`:** sees traffic in the Pod's netns, often pre-CNI/host NAT.
- **`tun0`/`wg0`:** typically sees *inner IP packets*, while outer physical NIC packets are encrypted.
- **`any` on Linux:** convenient when interface is unknown, yet uses Linux cooked capture format, loses L2/direction details, and can duplicate frames across interfaces; less ideal for strict boundary proof.
- **`lo`:** sees local app→sidecar/proxy loopback traffic; does not reflect the wire.

On Windows, capture stacks like **Npcap/Wireshark `dumpcap`** must be installed and authorized; list interfaces with `dumpcap -D`, as interface names/indices can shift. On macOS, interfaces like `en0`, `utunN`, `lo0` vary per session. Never guess interface indices from example docs.

## 8. BPF Capture Filters ≠ Wireshark Display Filters

**Capture filters** (`libpcap`/BPF) decide which packets are written to disk. **Display filters** in Wireshark filter already-captured data using a different syntax.

| Goal | BPF Capture Filter (Example) | Wireshark Display Filter |
| --- | --- | --- |
| HTTPS TCP port | `tcp port 443` | `tcp.port == 443` |
| TCP to specific IP | `tcp and host 198.51.100.20` | `tcp && ip.addr == 198.51.100.20` |
| DNS UDP/TCP | `port 53` | `dns` (when decoded as DNS) |
| TCP SYN | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| IPv4 ICMP | `icmp` | `icmp` |
| ICMPv6 | `icmp6` | `icmpv6` |
| UDP/443 (QUIC candidate) | `udp port 443` | `udp.port == 443` |

**An overly narrow capture filter is unrecoverable during analysis**: packets excluded at capture time are gone forever. Capturing only `tcp port 443` drops DNS queries/replies, ICMPv4 *Fragmentation Needed*, ICMPv6 *Packet Too Big*, and UDP/443 QUIC.

A balanced filter for dual-stack HTTPS investigations against a known peer:

~~~bash
tcpdump -i ens5 -nn -s 192 -c 40 \
  '((host 198.51.100.20) and (tcp port 443 or udp port 443)) or icmp or icmp6'
~~~

This is a **brief `-c 40` test**, not a ring buffer. `icmp or icmp6` can match unrelated traffic on busy interfaces, requiring scoped approval. VLAN tags, overlays, and non-Ethernet link types can also break naive BPF expressions—**never assume zero traffic just because a filter matched nothing**.

## 9. Why Prefer IPs Over DNS Names in Capture Filters?

In many capture tools, `host api.example.test` **resolves once at capture startup**. If the service switches IPs via DNS TTL, backend failover, CDN, or Kubernetes rollout, the capture **misses the new IP entirely**.

Also separate:

- **Client→LB public IP** vs. **LB/proxy→backend private IP**.
- **Pre-NAT source/dest** vs. **post-NAT tuple** at each vantage point.
- **IPv4 A** vs. **IPv6 AAAA** for the same hostname.
- HTTP proxies: client TCP connects to the proxy, not the origin.

When target IPs fluctuate dynamically, filter cleanly by **protocol/port/bounded scope** over short windows or capture at proxies with stable endpoints, while logging DNS answers and routes over time. Never capture an entire busy node indefinitely hoping to sort it out later.

## 10. Choosing Snaplen: Sufficient Metadata, Minimal Payload

**Snaplen** caps how many bytes of **each packet** are saved. Common choices (`-s 96`, `-s 192`, `-s 256`, `-s 512`, `-s 0`) carry tradeoffs:

| Snaplen | Typically Visible | Limitations |
| --- | --- | --- |
| **96–128 B** | L2/L3/L4 headers on simple frames | VLANs/IPv6 extension headers/TCP options can push headers past cutoff |
| **192–256 B** | Most TCP flags/options and partial TLS/app metadata | Long TLS ClientHello/SNI or DNS answers may still truncate |
| **512–1024 B** | More DNS records / TLS handshake fields | Higher storage and sensitive-data exposure |
| **`-s 0` / full packet** | Full wire packet as captured | **High credential/PII exposure and disk consumption** |

No single snaplen fits every protocol. IPv6 extension headers, QinQ, VXLAN, HTTP/2, large TLS ClientHellos, and fragmentation shift header offsets. For SYN/RST/retransmissions/RTT, **192 B** is a solid starting point on many networks; if DNS answers or SNI are needed, test and clear privacy/governance rules first.

**TLS encryption does not make captures harmless**: IPs, ports, SNI, plaintext DNS, certificate metadata, and unencrypted HTTP hops still leak. Never capture full payloads by default just because traffic uses HTTPS.

## 11. `tcpdump`: Size-Based Ring Rotation with `-C` and `-W`

Example on an authorized Linux host writing into a **secured directory** for one peer's TCP/443 traffic:

~~~bash
umask 077
sudo tcpdump -i ens5 -nn -s 192 -B 4096 -U \
  -C 50 -W 12 \
  -w /secure/captures/incident/ring \
  'tcp and host 198.51.100.20 and port 443'
~~~

Flags explained:

- **`-i ens5`:** captures on the verified interface.
- **`-nn`:** disables host/port name resolution in display; avoids extra DNS lookups, **does not filter DNS packets out of the file**.
- **`-s 192`:** caps saved bytes per packet.
- **`-B 4096`:** requests kernel capture buffer size (typically KiB in `tcpdump`, OS-dependent); **kernel may clamp or adjust**.
- **`-U`:** packet-buffered flushing where supported by `libpcap`/tool; can raise disk I/O.
- **`-C 50`:** rotates file once size exceeds roughly **50 million bytes** (decimal MB per `tcpdump -C` semantics); individual files can slightly overshoot on packet boundaries.
- **`-W 12`:** paired with `-C`, caps the ring at **12 files** and **overwrites from slot 0** on wrap-around in supporting builds.
- **`-w PATH`:** writes **binary PCAP data**, not plaintext logs.
- Trailing expression: **BPF capture filter** applied to frames seen on this interface.

**Key takeaway:** **`-C 50 -W 12`** creates a **~600 MB size-bounded ring** (plus overhead), not a guaranteed 12 minutes or exact 600 MiB. Under heavy traffic, 12 files may span only a few minutes. Always test exact file naming and wrap-around on your target **`tcpdump` version**, and never assume the lowest-numbered suffix is the oldest file without inspecting packet timestamps.

Note that `umask 077` applies within your shell/sudo rules—`sudo` policies can override effective umask and file ownership. **Verify real directory and file permissions** afterward rather than assuming `umask` worked.

## 12. `tcpdump -C` + `-W`: Bounded by Bytes, Not Time

Once the active file crosses `-C`, `tcpdump` moves to the next slot; after `-W` slots, it wraps around and **overwrites the oldest history**. Consequences:

1. Each file's time span depends on **packets matching BPF and snaplen**; traffic surges rotate files rapidly.
2. Rotations rarely align to neat UTC minute boundaries.
3. If the failing flow goes **quiet with zero packets**, one file sits open indefinitely; file creation time doesn't represent silent periods.
4. A single packet pushes a file slightly past `-C`, requiring disk headroom.
5. Waiting too long to freeze overwrites **pre-incident history**.
6. An overly broad filter or burst shrinks retention precisely when needed most.

**Never treat a ring buffer as long-term archival logging.** It is a short-horizon diagnostic buffer with strict operational limits.

## 13. `tcpdump -G`: Time Rotation Where `-W` Can Exit Instead of Wrapping

Example **60-second time rotation**:

~~~bash
sudo tcpdump -i ens5 -nn -s 192 \
  -G 60 \
  -w '/secure/captures/incident/flow-%Y%m%d-%H%M%S.pcap' \
  'tcp and host 198.51.100.20 and port 443'
~~~

`-G 60` rotates every 60 seconds using `%Y%m%d-%H%M%S` timestamp formatting. **Without external retention cleanup**, files accumulate indefinitely until disk fills. Conversely, if the filename **lacks differentiating time tokens**, rotation can **overwrite filenames** unintentionally depending on platform/version.

Meanwhile, **`-G 60 -W 10`** in many `tcpdump` builds uses **`-W` as a maximum file-rotation count before exiting**, **not a continuous wrapping ring** like `-C` + `-W`:

~~~bash
# Illustrates time-based capture that STOPS after a fixed rotation count:
sudo tcpdump -i ens5 -nn -s 192 \
  -G 60 -W 10 \
  -w '/secure/captures/incident/timed-%Y%m%d-%H%M%S.pcap' \
  'tcp port 443'
~~~

**Never deploy `-G -W` to watch for a random failure all day assuming it keeps a rolling 10-file ring**: it can exit after 10 rotations and miss the incident completely. Combining `-C`, `-G`, and `-W` also varies sharply across `tcpdump` versions; **avoid complex flag combinations in critical captures without testing**.

When you need **time-based rotation with a capped file ring**, prefer **`dumpcap` ring buffers** or managed packet-capture tooling. Any custom cleanup script deleting old files must synchronize safely with the writer so live evidence is never deleted by mistake.

## 14. `dumpcap`: Time-Based Ring Rotation with `-b duration` and `files`

Wireshark ships **`dumpcap`** specifically for safe, low-overhead packet capture:

~~~bash
dumpcap -D

dumpcap -i ens5 \
  -f 'tcp and host 198.51.100.20 and port 443' \
  -s 192 \
  -b duration:60 \
  -b files:20 \
  -w /secure/captures/incident/rolling.pcapng
~~~

Flags:

- **`-f`**: takes a **BPF capture filter**, not a Wireshark display filter.
- **`-s 192`**: caps snaplen in bytes.
- **`-b duration:60`**: switches to a new file roughly every **60 seconds**.
- **`-b files:20`**: keeps a **20-file ring buffer**, deleting/recycling oldest files automatically.
- **`-w`**: sets output path/prefix; `dumpcap` appends sequence numbers and timestamps.

Under continuous operation with regular rotations, nominal retention is **roughly `20 × 60 = 1,200` seconds (20 minutes)**, bounded by startup/shutdown, current active file age, and disk flushing. **Never promise an exact 20-minute guarantee**: verify actual first/last packet timestamps across captured files.

Crucially: **a time-based ring does not tightly cap total bytes per file**. During a traffic burst, 60 seconds can consume huge disk space. Where **strict disk bounds** are required, use size-based rings or tested multi-condition limits.

## 15. `dumpcap`: Size-Based Ring Rotation with `-b filesize` and `files`

~~~bash
dumpcap -i ens5 \
  -f '(tcp port 443 or udp port 443) and host 198.51.100.20' \
  -s 192 \
  -b filesize:50000 \
  -b files:12 \
  -w /secure/captures/incident/network.pcapng
~~~

`filesize:50000` uses the **unit documented in your installed `dumpcap` help/manpage** (commonly KiB, roughly ~50 MB). **Never assume it uses the same decimal MB unit as `tcpdump -C`**; verify tool version and check actual resulting file sizes in a lab.

Some versions allow combining `-b duration:...`, `-b filesize:...`, and `-b files:...` so rotation triggers on **whichever threshold hits first**. Test combined rules on your exact `dumpcap` build—under high load, hitting filesize early **shortens minute retention**. Note **`-b files:N` alone will not capture or rotate** without `-w` and a rotation trigger (`duration` or `filesize`).

Lab test example:

~~~bash
dumpcap -i ens5 \
  -f 'tcp port 443' -s 192 \
  -b duration:120 -b filesize:50000 -b files:12 \
  -w /secure/captures/incident/hybrid.pcapng
~~~

Do not assume combined mode always yields **12 × 120 = 24 minutes**: if files fill before 120s, retention **shrinks**.

## 16. Wireshark GUI vs. `tshark`: Choosing the Right Tool

- **`dumpcap`:** lightweight dedicated capture binary, ideal for bounded captures and ring management.
- **`tshark`:** Wireshark CLI supporting capture and dissection, with version-dependent syntax and higher dissection cost.
- **Wireshark GUI:** great for offline PCAP analysis and interactive ring configuration, poorly suited for 24/7 headless server capture.
- **`tcpdump`:** ubiquitous on Unix/Linux with reliable BPF filtering and simple `-C`/`-W` size rings.

When using `tshark` live, account for dissector memory and CPU overhead. For sustained production rings, **`dumpcap` is generally safer than full GUI dissection** due to minimal footprint and explicit ring controls. Never install GUI packages onto production servers just to gather a PCAP.

### Checking Installed Tools

~~~bash
tcpdump --version
dumpcap --version
dumpcap -D
~~~

**Do not run capture/config commands without authorization.** Capture requires OS capabilities, `Npcap` privileges, or root; obtain security owner approval rather than granting broad root access.

## 17. Selecting Rotation Mode by Objective

| Constraint | Better Fit | Watch Out For |
| --- | --- | --- |
| Strict byte/disk cap is top priority | **`tcpdump -C/-W`** or `dumpcap filesize/files` | Pre-event retention shrinks under traffic spikes |
| Need one file per minute to align with logs | **`dumpcap duration/files`** | Disk usage can spike during bursts |
| Need both time and size caps | Tested multi-`-b` `dumpcap` conditions | Never assume time retention holds under bursts |
| Need only a brief targeted test | `tcpdump -c` or timeout wrapper | Misses rare errors outside the short window |
| Multi-interface / remote / overlay capture | Topology-matched `dumpcap`/agent | Link types, duplicate packets, and overhead |
| Alerts lag by hours | Larger approved disk or central capture archive | Small rings overwrite evidence before alert arrives |

Before starting long runs, execute a **safe dry-run in an authorized environment** to verify file order, sizes, retention, filter matching, drop counters, and stop behavior.

## 18. Retention Formula for Size-Based Rings

Let:

- **N**: number of file slots in the ring.
- **S**: average rotation size per file in **bytes** (allowing rounding/packet-boundary overshoot).
- **R**: actual disk write rate in **bytes/second after BPF filtering and snaplen**—not raw NIC bandwidth.
- **T**: theoretical history duration under steady traffic.

\[
T \approx \frac{N \times S}{R}
\]

For example, **`tcpdump -C 50 -W 12`** holds roughly **600 million bytes** total. At **1 MB/s** post-filter/snaplen write rate:

\[
T \approx \frac{600\,000\,000}{1\,000\,000}=600\ \text{s}=10\ \text{minutes}
\]

Yet if a burst pushes write rate to **5 MB/s**, retention drops to:

\[
T \approx \frac{600\,000\,000}{5\,000\,000}=120\ \text{s}
\]

**Never plug raw 8 Mbit/s app throughput into `R` when snaplen truncates packets or BPF filters traffic out.** Measure actual **disk bytes/s** in an authorized dry run. For fluctuating traffic, size using **peak/burst or high-percentile rates**, never daily averages.

In practice, `N×S` is an **approximation**: file headers, per-packet headers, rotation timing, timestamp suffixes, write buffers, and filesystem block overhead add margin. Always reserve extra disk space.

## 19. Sizing Retention from Detection and Response Latency

Let:

- **P**: pre-failure baseline history required.
- **D**: detection delay from failure onset to alert firing.
- **F**: freeze delay from alert firing until the ring stops/freezes.
- **M**: safety margin for bursts, clock skew, and operator delay.

Required retention is roughly:

\[
T_{\text{retention}} \geq P+D+F+M
\]

For example, needing **10 minutes pre-failure**, **3 minutes** to alert, **2 minutes** to freeze, and a **5-minute** margin:

\[
T_{\text{retention}} \geq 10+3+2+5=20\ \text{minutes}
\]

If write rate during failure hits **5 MB/s**, minimum data budget for 20 minutes is:

\[
5\ \text{MB/s}\times 1200\ \text{s}=6000\ \text{MB}\approx6\ \text{GB}
\]

Add reserve for rotation overshoot, OS/app logs, filesystem overhead, and unexpectedly higher bursts. **A 600 MB ring fails completely** in this scenario—it retains just ~2 minutes at peak rate.

For duration-based `dumpcap`, nominal time stays `N×duration` while storage can spike dramatically; pair with independent **disk-usage caps/alerts**. Combining size and time caps lets filesize trigger early, **shrinking time retention**.

## 20. Sizing by Units, File Count, and Disk Reservation

| Design | Nominal Cap | At R=1 MB/s | At R=5 MB/s |
| --- | --- | --- | --- |
| 12 files × 50 MB | ~600 MB | ~10 min | ~2 min |
| 16 files × 250 MB | ~4 GB | ~66 min | ~13 min |
| 16 files × 500 MB | ~8 GB | ~133 min | ~27 min |
| 20 files × 60s | ~20 min | ~1.2 GB | ~6 GB |

Columns assume **constant write rates for illustration**. Verify real file sizes, MB vs. KiB units in `dumpcap`, and overhead. Giant 500 MB files are also slower to open, parse, copy, and checksum during an active incident.

### Mandatory Operational Guardrails

1. Write to an **approved filesystem/volume**, never risking root disk exhaustion or colliding with app/DB storage.
2. Enforce a **free-space reserve** for OS, databases, container logs, and critical workloads.
3. Monitor **writer process liveness, file count, disk use, rotation rate, free bytes, CPU/I/O, and dropped packets**.
4. Set an **explicit stop deadline and retention/deletion policy**.
5. Verify whether **traffic spikes or failovers** can overwrite the ring faster than detection latency.
6. Never store packet captures on **unencrypted external storage or unmanaged network shares**.
7. Capture **on two hops** only when needed; paired captures double I/O and sensitive data handling.

## 21. Two Distinct Types of Data Loss

**Overwritten history:** the ring worked as designed, yet older files cycled out before freezing—leaving the failure window absent from the PCAP.

**Packet capture loss:** the capture stack, OS, or driver couldn't keep up with packet rates, dropping packets *inside* files covering the incident window. Tools/OSes report **packets dropped by kernel/interface** per `libpcap`/OS rules.

| Symptom | Candidate Cause | How to Distinguish |
| --- | --- | --- |
| No files before `t0` | Ring wrapped due to short retention | File first/last packet times, rotation count |
| Right hour covered yet packets missing | Capture buffer/CPU/I/O/driver/sampling | Capture drop counters, NIC counters, peer comparison |
| DNS missing while TCP present | BPF filter too narrow or DNS uses DoH | Inspect filter, resolver/proxy flow |
| TLS handshake cut short | Small snaplen, session resumption, wrong leg | Packet `caplen`/`origlen`, TLS provider, connection context |
| Capture has zero matching traffic | Wrong interface, wrong netns, NAT, silent flow | Verify route/Pod/5-tuple and control probe |
| Final file truncated | Writer un-flushed or copied while open | Clean stop, validate file integrity |

**An empty PCAP does not prove "no packets crossed the network"**; first prove the capture used the right interface, filter, window, and captured known control traffic.

## 22. BPF Filters and Packet Rate: Balancing Overhead vs. Evidence

Capture filters run inside the capture stack (depending on OS/kernel/offload). BPF reduces packets copied to the writer, yet doesn't remove NIC/driver interrupt costs for incoming frames. **Small snaplen** trims disk bytes written without reducing packet events or per-packet CPU proportionally.

Three illustrative scopes:

~~~text
Narrow:
  tcp and host 198.51.100.20 and port 443
  → Lightest, yet misses DNS, ICMP PMTU, and failover IP flows

Medium:
  (host 198.51.100.20 and (tcp port 443 or udp port 443)) or icmp or icmp6
  → Preserves key signals, though global ICMP can be noisy

Broad:
  (tcp port 443 or udp port 443 or port 53 or icmp or icmp6)
  → Fits brief windows, yet captures unrelated services
~~~

**No single filter fits every bug**: keep port 53 for DNS, ICMPv4/ICMPv6 for PMTUD, and avoid filtering **SYN-only** when hunting TCP resets. For multi-IP backends or proxies, map topology before writing BPF filters.

### Test Filters Before Long Runs

In an authorized lab, run a short `-c N` capture and verify:

- Does a **control TCP handshake** or authorized synthetic request appear?
- Is unrelated user traffic minimal?
- Are both IPv4/IPv6, VLAN tags, and needed ports/protocols matched?
- Are required header/extension fields untouched by snaplen truncation?
- Do captured PPS, bytes/s, and drop counters stay within budget?

Only then launch long-running ring captures per change plan.

## 23. Buffering and Flushing: Durability vs. Drop Risk

In `tcpdump`, `-B 4096` requests a kernel capture buffer (subject to `libpcap`/OS limits and privileges). `-U` requests packet-buffered flushing where supported, cutting lost tail packets on exit at the expense of extra disk I/O.

Tradeoffs:

- **Small buffer:** drops easily during bursts or CPU scheduling stalls.
- **Large buffer:** absorbs microbursts using more RAM, yet still drops if disk/CPU falls behind persistently.
- **Frequent flushing:** raises I/O and can hurt disk latency for co-located apps.
- **Large snaplen:** retains more protocol fields at higher byte/CPU/PII cost.
- **Multi-interface capture:** multiplies overhead and duplicates frames.

**Never treat a huge `-B` as a cure-all for capture drops** if disk throughput, decode overhead, NIC PPS, or host CPU is saturated. Benchmark capture overhead under realistic load rather than idle hours.

## 24. Interpreting `tcpdump` Exit Statistics

Upon clean shutdown, `tcpdump` prints something like:

~~~text
120000 packets captured
135000 packets received by filter
15000 packets dropped by kernel
~~~

This output is **illustrative**—**exact fields and counting semantics vary by version and OS**:

- **`captured`:** packets written/processed by the tool.
- **`received by filter`:** OS/`libpcap` dependent; may not align 1:1 with `captured` when buffered.
- **`dropped by kernel`:** capture-pipeline drops; **not** equal to NIC `rx_dropped`, and does not prove network hop loss.
- **`dropped by interface`:** reported separately on some platforms; not universally available.

**Capture drops degrade evidence quality.** If drops spiked during the incident, never claim "the server didn't send SYN-ACK because it's not in the PCAP." Narrow filters, fix capture capacity, or pair with peer-side captures instead of overclaiming.

## 25. `pcap`, `pcapng`, Timestamps, and Format Metadata

**PCAP** and **PCAPNG** are standard formats with differing metadata support. PCAPNG stores multiple interface descriptors, capture comments, and tool metadata; classic PCAP is simpler with tighter limits. Compatibility depends on reader/writer versions.

Preserve in metadata:

- **UTC start/end timestamps** of each file plus host timezone/local offset.
- **Link-layer type:** Ethernet, Linux cooked capture, raw IP, 802.11, etc.
- **Snaplen** and whether packets were truncated (`caplen` vs. `origlen`).
- **Capture interface and direction**, namespace/node, kernel/NIC offloads.
- **TCP/UDP 5-tuple**, IP family, and NAT mappings.
- **Timestamp precision** (microseconds/nanoseconds if supported) and clock sync status.
- **Tool name/version, BPF filter, and exit drop statistics**.

Captures using `-i any` often emit **Linux cooked link type**, hiding VLAN tags and MAC headers seen on physical NIC captures. **Never convert or merge raw master files** before hashing and archiving the originals.

## 26. Packet Timestamps Differ from Error Log Timestamps

A log line `HTTP timeout at 10:00:05.000` records **deadline expiration**, not when the first failing packet went out:

~~~text
10:00:00.000  Client starts request, start timeout=5s
10:00:00.010  TCP SYN sent
10:00:01.010  TCP SYN retransmission
10:00:03.010  Another SYN retransmission
10:00:05.000  Client logs timeout
~~~

Inspecting only `10:00:04–10:00:06` misses **the initial SYN and earlier retransmissions**. Always step backward from log `t0` by **request duration, connect timeout, retry windows**, and pre-event baseline. For TLS read timeouts, look further back to **TCP establishment, ClientHello, and server replies**.

Root conditions can even start **before the failing request**—pool exhaustion, DNS expiry, BGP convergence, or CPU/disk stalls. Retention must include enough baseline to compare before/after changes, not just the final timeout second.

## 27. Freezing in Time: Stop the Ring Before It Overwrites Evidence

Minimum alert response procedure:

1. **Record UTC event time**, hostname/service, client/proxy/backend, source `IP:port` if known, and request/trace ID.
2. Identify the **exact writer PID** and active ring filenames—never shotgun-kill by process name across the host.
3. If policy permits, wait a **few seconds post-event** to catch recovery/SYN retrans/FIN/RST—strictly **shorter than remaining time before ring wraps past `t0`**.
4. **Stop the writer gracefully** so it flushes buffers, closes the active file cleanly, and logs drop statistics.
5. Verify the **final file opens cleanly**, recording all filenames and actual packet timestamps.
6. Move **closed** capture files to restricted incident storage with checksums and metadata.
7. **Never restart the ring on the same filename set** until preserved files are safely moved; a new writer overwrites them.
8. Resume monitoring via alternate means per runbook if ongoing visibility is needed.

For an **explicitly verified PID** under owner approval:

~~~bash
# In foreground session: use Ctrl-C for clean stop.
# Under a process manager: use the service's official stop command.
# Only when runbook authorizes and PID is verified:
sudo kill -INT 12345
~~~

**`12345` is a placeholder PID—never copy literally.** `SIGINT` normally lets `tcpdump` flush/close cleanly (subject to tool/service-manager behavior); **never use `kill -9`/`SIGKILL`** by default, as the last file may end truncated without trailers or drop statistics.

While a writer still holds the last file open, **copying an active file** risks corrupting the copy. Prefer clean stop/freeze; if filesystem snapshots or hot-rotation agents are required, test consistency beforehand and note limits.

## 28. Automated Alerting and Freeze: Winning the Race Against Wrap-Around

An automated monitoring flow:

~~~text
10:00:00  Synthetic request times out > 3 s
10:00:03  Alert rule transitions to firing
10:00:08  Automation receives alert
10:00:11  Captures metadata and checks ring coverage
10:00:15  Approved writer stop/freeze executes
10:00:20  Copies closed PCAP files + writes manifest/checksums
~~~

**Never sync strictly to "alert received at 10:00:08"**: record **probe start, first packet, deadline, and alert evaluation**. Monitoring lag stacks scrape interval + evaluation interval + Alertmanager grouping + delivery + worker scheduling.

### Conceptual Pseudocode (Not a Production Script)

~~~text
on_alert(event):
    assert(event.source is authorized)
    save(event.start_time_utc, request_id, target, error)
    verify_capture_writer_and_current_retention()
    optionally_record_short_post_event_window()
    gracefully_stop_exact_writer_using_approved_control()
    verify_capture_files_closed_and_readable()
    preserve_all_files_covering_required_window()
    record_sha256_and_readonly_manifest()
    notify_security_and_incident_owner()
~~~

Automated freezes can misfire on transient alerts or untrusted triggers; enforce **least-privilege auth, rate limits, idempotency, and rollback testing**. Never kill arbitrary processes or delete rings based on unreliable timestamps.

## 29. Calculate Time-to-Overwrite at Alert Time, Not Only at Deployment

A 600 MB ring at 1 MB/s holds ~10 minutes. Yet if the outage triggers retries and packet floods pushing write rate to 5 MB/s, **the entire ring wraps in ~2 minutes**.

If detection takes 90 seconds, just 30 seconds remain to freeze—making **alert-to-freeze SLO** critical. Outages generating heavy retransmissions **eat away retention** right when it is needed most.

Guardrails:

- Alert when capture bytes/s push **estimated retention below `P+D+F+M`**, not just on low disk space.
- Monitor rotation frequency and **actual oldest packet timestamp**, not merely file count.
- Freeze **immediately** when margin is tight; with owner consent, sacrifice post-event seconds to save pre-event history.
- For multi-day intermittent bugs, do not rely on a tiny local ring alone—use **approved remote capture/metadata systems**.

## 30. Inspecting, Inventorying, and Validating Capture Files

Once the **writer has stopped and files are closed** (with read permission):

~~~bash
ls -lh /secure/captures/incident/
sha256sum /secure/captures/incident/*

# If Wireshark CLI tools are installed:
capinfos /secure/captures/incident/network-example.pcapng

# Read the first 20 packets of a chosen PCAP:
tcpdump -nn -tttt -c 20 \
  -r /secure/captures/incident/one-closed-file.pcap
~~~

**Never trust `ls`/`stat` `mtime` as packet start/end time**: copying/writing changes `mtime`; use **`capinfos` or packet readers** for actual packet timestamps and link types. Never open a giant file in a GUI, inspect only the first seconds displayed, and conclude "no errors."

Verify:

- Total files and **which file contains `t0`** via actual packet timestamps.
- **Truncation:** `origlen > caplen` or malformed dissections from small snaplen.
- **PCAP/PCAPNG integrity:** verify the last file wasn't corrupted by `SIGKILL` or I/O errors.
- **Rotation gaps:** brief sequence/time gaps between file switches depending on writer behavior.
- **Duplicates/overlaps** from multi-interface or mirror captures.
- Tool version, timezone, filter, snaplen, and drop statistics logged in manifest.

**Never rename or delete raw originals** until hashed and archived per policy. Any trimming, merging, or redaction for sharing must create **derived copies** linked by checksum back to the raw originals.

## 31. SHA-256 and Chain of Custody: Integrity Check, Not Origin Proof

PowerShell example (on an authorized Windows/Npcap capture folder):

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\SecureCaptures\one-closed-file.pcapng'
Get-Item -LiteralPath 'C:\SecureCaptures\one-closed-file.pcapng' |
  Select-Object FullName, Length, LastWriteTimeUtc
~~~

Log **SHA-256, file size, tool version, source host/interface, first/last packet timestamps, clock sync state, collector identity, and storage path**. SHA-256 proves **files did not change between two hashes**—**it does not prove** the capture came from the claimed host/time or wasn't altered pre-hash.

Compliance/legal workflows require dedicated **access logs, transfer logs, digital signatures, WORM storage, or formal evidence custody**. Never claim "forensic-grade evidence" purely from running `sha256sum`.

### Data Protection Checklist

- Restrict file permissions **strictly to the incident/security group** on encrypted storage.
- Never upload **plaintext HTTP payloads, cookies, API tokens, internal DNS, or customer IPs** to public tickets/chats.
- Redact/pseudonymize **derived copies** while retaining raw files under strict ACLs if policy requires.
- Enforce TTL deletion, delete permissions, and watch **filesystem snapshots/backups** that can retain deleted PCAPs.
- Remember PCAPs aren't harmless: apps still transmit **unencrypted HTTP, DNS, LDAP, MQTT, SMTP, FTP**, and sensitive metadata.

## 32. Reading Rolling Files in True Chronological Order

A directory may look like:

~~~text
ring0   first_packet=09:58:14  last_packet=09:58:43
ring1   first_packet=09:58:43  last_packet=09:59:15
ring2   first_packet=09:59:15  last_packet=09:59:44
ring3   first_packet=09:59:44  last_packet=10:00:11
...
ring11  first_packet=09:57:47  last_packet=09:58:14
~~~

**Hypothetical example after wrap-around.** **`ring11` holds older packets than `ring0`.** Never sort by numeric suffix to determine chronological order. Sort by **actual first/last packet timestamps** in each file while watching for clock jumps, writer restarts, and copy artifacts.

For an incident at **10:00:03** whose request started at **09:59:58**, inspect **`ring3`** and **`ring2`** to catch pre-failure DNS/proxy/connection setup—plus `ring4` post-event if retained.

### Reading Multi-File Captures

- **Work on copies**, leaving master evidence untouched.
- Use **`capinfos`** for packet time bounds and **`tshark`/`tcpdump -r`** to isolate a single flow.
- **`mergecap`** can combine derived working files when link types match; document every source file and checksum.
- Never rely on `mtime` or filenames alone for ordering.
- If **gaps** appear across rotations, inspect writer timing, disk I/O stalls, and capture drops rather than guessing around missing seconds.

## 33. Time Synchronization Across Two Capture Points

If client PCAP shows SYN at **10:00:00.100** while server PCAP shows SYN arriving at **09:59:59.800**, packets did not travel backward in time—there is likely **~300 ms of clock skew**.

~~~bash
timedatectl status
date -u
~~~

~~~powershell
w32tm /query /status
Get-Date -AsUTC
~~~

`Get-Date -AsUTC` requires newer PowerShell; in Windows PowerShell 5.1 use `(Get-Date).ToUniversalTime()`. Minimal containers often omit `timedatectl`. Record **clock source/sync status and estimated offset**, not just raw time output.

When clocks are skewed, correlate via **TCP sequence/ACK/5-tuple on the same hop, elapsed intervals, and request IDs** using carefully calibrated capture bounds. Never subtract timestamps across two hosts for one-way latency **without bounded clock error**.

## 34. Metadata to Collect Alongside Every PCAP

~~~text
Incident ID, UTC t0 and alert source:
Capture host, role (client/proxy/backend/gateway):
OS/kernel, libpcap/tcpdump/dumpcap version:
Interface name/index/link type, namespace/Pod/node:
VLAN/VXLAN/VPN overlay and NAT/forwarding path:
Capture BPF, snaplen, buffer/flush parameters:
Rotation mode -C/-W or -G, dumpcap -b settings:
Start/stop UTC, oldest/newest packet timestamps:
Per-file size, SHA-256, first/last packet, file count:
Dropped by capture/kernel/interface counts if reported:
Clock/NTP status, timezone, time synchronization caveats:
Actual source/destination IP:port and IP family:
DNS answers, hostname, route, proxy/LB upstream host:
TCP connection attempts/HTTP request IDs, retries:
App/proxy/backend logs and relevant counter deltas:
Who froze/transported files, storage ACL/retention:
Known gaps, truncated packets, filter exclusions:
~~~

A PCAP file **does not store most of this context**. Without companion metadata, future analysts can misidentify host, interface, timeout, or route—reaching the wrong root cause.

## 35. TCP Handshake: Tracking SYN, SYN-ACK, ACK Across Two Points

Example fresh HTTPS connection:

~~~text
09:59:59.980  Client 192.0.2.10:53120 → Server 198.51.100.20:443  SYN
10:00:00.005  Server 198.51.100.20:443 → Client 192.0.2.10:53120  SYN,ACK
10:00:00.006  Client 192.0.2.10:53120 → Server 198.51.100.20:443  ACK
10:00:00.015  Client → Server  TLS ClientHello
~~~

If pre-failure client PCAP shows **initial SYN and SYN retransmissions with no SYN-ACK**, candidates include **forward loss**, server didn't receive/reply, **return path** blocked SYN-ACK, wrong filter/interface, or capture drops. **Client PCAP alone cannot distinguish these.**

If server PCAP sees SYN and **sends SYN-ACK** yet client misses it, suspect return path, policy, or NAT. If server **never sees SYN** while client capture confirms wire-level emission at a valid hook, narrow down hops between them while accounting for capture limits.

Offline read command:

~~~bash
tcpdump -nn -tttt -r /secure/captures/incident/one-closed-file.pcap \
  'tcp and host 198.51.100.20 and port 443'
~~~

`-tttt` prints human-readable timestamps in the **reader's local timezone**—normalize to UTC. `-r` reads offline without capturing live traffic.

## 36. RST and FIN: Who Closed the Connection? Never Guess from One Flag

In PCAPs, **RST** indicates a TCP endpoint or middlebox abruptly reset the flow; **FIN** indicates orderly close. Always ask:

- Which **source IP** sent RST on that exact TCP hop? Is NAT/LB/proxy involved?
- Did RST occur **after ClientHello**, after timeout, or immediately on SYN?
- Do **ACK/seq numbers** match the stream, or is it an injected out-of-band packet?
- Do **TCP timestamps/TTL/window** differ from earlier packets? (Clues only—not definitive proof of source.)
- Do server app logs show an **intentional close/reject**?
- Do captures at both ends confirm the RST traversed the hop?

A proxy can send RST on the **client-facing connection** because a **separate upstream connection** timed out. Looking only at client-facing IPs/ports leads operators to blame the proxy for "random resets" while missing the upstream backend stall.

**Never assert the server emitted an RST solely because the IP source matches the server**: NAT/firewalls can spoof or translate it—confirm with vantage points and correlated logs.

## 37. Retransmissions, Duplicate ACKs, and SACKs: Signals That Need Joining

TCP retransmits when ACKs don't arrive in time. In Wireshark:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
~~~

These are **Wireshark version-dependent display filters/heuristics**, not capture filters or infallible forensic verdicts. Capture gaps, reordering, duplicate mirror frames, window scaling, offloads, and truncation trigger false positives.

To inspect a hop properly:

1. Isolate the exact **TCP stream / 5-tuple**.
2. Trace **sequence number ranges and ACK/SACK** over time.
3. Log **retransmission timestamps** and observed flow **RTT**.
4. Check host TCP stack counters / `ss -ti` (if permitted) for state corroboration.
5. Compare **sender and receiver** captures to separate data loss, ACK loss, and capture gaps.

**Never equate HTTP retries with TCP retransmissions**: HTTP/gRPC retries create **new request attempts or new connections**, amplifying load and worsening overload.

## 38. Intermittent DNS: Queries, Responses, Retries, and Caching

Occasional `UnknownHostException`, DNS timeouts, or wrong IPs can stem from:

- Resolver/forwarder stalls in specific time windows.
- **Lost DNS UDP responses** or UDP→TCP truncation fallbacks.
- Positive/negative TTL caches and record rotation.
- Split-horizon DNS, VPN changes, or resolver switching.
- Different TTLs/answers between IPv4 A and IPv6 AAAA.
- Encrypted DNS-over-HTTPS / DoT invisible on plaintext UDP/53.

~~~text
09:59:58.100  Client → DNS 10.20.0.53 UDP/53 query A api.example.test
09:59:59.100  Client → DNS 10.20.0.53 UDP/53 retry query
10:00:00.100  Client logs DNS timeout
10:00:00.120  Resolver logs forward timeout to upstream
~~~

This example does not prove an upstream failure until **resolver egress captures/logs** confirm it; client captures see only **absence of a reply**. When **DNS negative cache** serves `NXDOMAIN` locally, zero network DNS packets appear during the error window.

When suspecting DNS, include traffic **to the actual resolver** across both UDP and TCP port 53:

~~~bash
tcpdump -i ens5 -nn -s 512 -c 100 \
  'host 10.20.0.53 and port 53'
~~~

**`10.20.0.53` is illustrative.** Do not capture all users' DNS queries unnecessarily—DNS traffic reveals sensitive browsing/behavioral data.

## 39. Intermittent TLS: PCAP Does Not Replace Trust/Hostname Logs

Once TCP completes and `ClientHello` leaves, check:

- Did `ClientHello` hit the **right TLS leg**?
- Did the server reply with **`ServerHello`**, TLS alert, FIN, or RST?
- Was handshake **latency** spiked vs. baseline?
- Did the flow use **TLS 1.2/1.3** or **QUIC/HTTP3**?
- Is SNI visible per version/config? (ECH/proxies can alter or hide it.)

**TLS 1.3 encrypts most of the handshake after `ServerHello`**, hiding server certificates on the wire in standard flows. You often cannot read certificate chains, SANs, or PKIX errors from an un-decrypted PCAP. Pair with **JSSE/proxy/server TLS logs**, authorized cert inspection, and request IDs.

Example:

~~~text
Client PCAP: TCP established → ClientHello → server sends encrypted flight
Java log:    PKIX path building failed
Server log:  client closed/received certificate_unknown alert
~~~

Trust root cause lies in **JVM TrustManager/PKI**, never inferred from TCP timing alone. Never disable TLS security or export session secrets/keylog files to decrypt PCAPs outside policy—**capture security and trust materials are separate controls**.

## 40. QUIC/HTTP3: Don't Capture TCP/443 Alone

Modern browsers often try **QUIC over UDP/443** while TCP/443 sits healthy. When QUIC packets drop or hit blocks, apps fall back to TCP/TLS after stalling—looking like intermittent slowness.

Key points:

- Include **`udp port 443`** in BPF if QUIC/HTTP3 is possible.
- QUIC uses **Connection IDs**, packet numbers, and its own loss recovery—zero **TCP SYN/SYN-ACK** or `tcp.analysis.retransmission`.
- QUIC payloads are encrypted; full decoding requires authorized keys/context.
- **NAT rebinding/migration** can alter the 5-tuple within the same logical QUIC connection.
- Proxy/LB UDP policies and routes often differ from TCP/443.

**A `tcp port 443`-only PCAP cannot prove "the client never connected"** if the app used UDP/443. Join browser/client protocol telemetry with server UDP logs.

## 41. PMTUD and MTU: Small Packets Pass, Large Transfers Hang

VPNs, IPv6, VXLAN overlays, IPsec, and cloud paths can enforce a smaller **Path MTU** than the local LAN. Symptom:

~~~text
TCP handshake: OK
GET /health (small): HTTP 200
Large download / large TLS flight: timeout
TCP: retransmissions in the same byte range
ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big missing/blocked
~~~

If BPF filters only **`tcp port 443`**, the PCAP **excludes** PMTUD ICMP messages. With approval, add scoped **`icmp or icmp6`**, paired with sender/receiver captures and path MTU/MSS checks.

**ICMPv6 Packet Too Big** is essential for IPv6 PMTUD; never block all ICMPv6 "to clean up traffic." Also note ICMP error packets carry an embedded inner IP header/port and may not match naive outer-header host filters—test filters explicitly.

**Never clamp MTU/MSS blindly** just because large downloads fail; proxy body limits, server stalls, window scaling, congestion, and disk I/O produce similar symptoms. Confirm with ICMP/PMTU feedback, TCP MSS, and controlled tests.

## 42. NAT, SNAT, and Conntrack in Brief Failures

When clients traverse NAT/proxies:

~~~text
Client:   192.0.2.10:53120  → 198.51.100.20:443
After NAT source:
          203.0.113.80:62001 → 198.51.100.20:443
~~~

Captures on both sides see **different 5-tuples**. Collect:

- NAT mappings/state across the UTC window.
- Public egress IP pools and ephemeral port usage.
- TCP SYN/RST at client and NAT egress/return.
- Firewall/cloud flow logs matching translated addresses.
- Conntrack table pressure, port allocation failures, and idle timeouts/reuse where evidenced.

If a slice of clients/destinations fails randomly at peak, **SNAT port exhaustion** is a solid hypothesis—never proven solely by high `TIME_WAIT`. Confirm with **NAT allocation failures, mappings, port-pool utilization, and new-connection rates**.

Never modify ephemeral port ranges, NAT timeouts, or flush conntrack to test without owner approval—doing so breaks active sessions.

## 43. Proxies and Service Meshes: Capture the Right TLS/TCP Leg

A browser-to-backend call via ingress and sidecar:

~~~text
Leg #1  client → ingress :443       TLS/TCP or QUIC
Leg #2  ingress → service proxy     different TCP/TLS
Leg #3  sidecar → backend :8080     separate TCP or local socket
Leg #4  backend → DB               another connection
~~~

If clients log **HTTP 503**, leg #1 PCAP shows only **TLS app data** and the 503 record—not why the backend failed. Read **ingress access logs (`response_origin`, `upstream_host`, `upstream_cx_connect_fail`, retries)** and capture leg #2/#3 where needed.

If backend logs **show zero requests**, never assume packets dropped between proxy and backend: the proxy could emit a **local 503 reply for `no healthy upstream`**, policy deny, or pending overflow before opening any upstream socket.

**Never capture plaintext local hops** without authorization to inspect app data; metadata-only captures often suffice for TCP resets/retransmissions.

## 44. Kubernetes: Shifting Pod IPs, Node IPs, and CNI Paths

Intermittent errors frequently follow Pod rescheduling:

- New Pod IP while **NetworkPolicy/EndpointSlice** lags.
- Stale CNI routes or eBPF maps.
- Cross-node VXLAN MTU/fragmentation differs from same-node traffic.
- LB/sidecars retain sockets to deleted endpoints.
- Host NIC is clean while **Pod veth/CNI dataplane drops packets**.

Capture at the **exact Pod/netns and hosting node during the incident**, recording node, Pod UID, PodIP, Service VIP, backend endpoint, and CNI version from the owner. Capturing only host `ens5` on overlay networks misses `host PodIP` filters because packets carry outer encapsulation headers; account for tunnel encap and BPF offsets.

A clean ring on `node1` showing zero flows to `node3` does not prove "Kubernetes didn't send"—the Pod moved or the proxy picked another backend. Join with **request IDs, `upstream_host`, EndpointSlice events, and rollout timelines**.

## 45. Windows/macOS: Tools and Capture Permissions

On Windows, many teams use **Wireshark/Npcap + `dumpcap`**. Illustrative syntax:

~~~powershell
# List interfaces once tools are installed:
dumpcap -D

# Pick the exact index from -D; single line for copyability:
dumpcap -i 2 -f "tcp port 443" -s 192 -b duration:60 -b files:20 -w "C:\SecureCaptures\rolling.pcapng"
~~~

**Index `2` is hypothetical**—verify your live machine's adapter index. Npcap permissions, driver access, and Windows Defender/EDR policies can restrict capture. Never disable EDR to capture packets.

On macOS, `en0`, `utunN`, and `lo0` separate physical vs. VPN traffic; identify the active interface via authorized system commands. **macOS/BSD `tcpdump` flags differ from Linux**—especially timestamps, buffers, capture interfaces, and rotation. **Never blindly paste Linux flags onto BSD/macOS without checking `--help`/manpages and testing in a lab.**

### Never Create Broad Capture Privileges Automatically

Packet capture requires elevated privileges to sniff interfaces. Use **scoped capabilities, dedicated groups/ACLs, or approved delegated roles**—never shared root accounts, world-readable capture directories, or broad user-traffic snooping.

## 46. Six Questions When the PCAP Covers the Right Time Yet Shows No Flow

1. **Right host/namespace/interface?** Traffic may use another NIC, Pod, VPN tunnel, or rescheduled backend.
2. **Right post-NAT/proxy IP/port?** Wire 5-tuples often differ from client logs.
3. **Does BPF match IPv4/IPv6/encapsulation?** An old IPv4 host filter misses new or IPv6 endpoints.
4. **Did capture drop/overflow?** Interface saw packets that never reached disk.
5. **Did the flow actually happen?** App hit local cache, failed pre-DNS, got rate-limited pre-socket, or reused an open connection.
6. **Are clocks/timings aligned?** Request started pre-alert, timeout logged late, ring wrapped, or host clocks skewed.

Only after checking **control traffic, route/flow logs, request IDs, and capture diagnostics** does "no SYN seen" support the app never sending or packets not crossing that hook.

**Never fabricate packet loss at hop X just because PCAP X is empty.** State accurately: "packet not observed at point X given declared filter, time window, and capture drop limits" unless stronger proof exists.

## 47. Quick File-Quality Audit Before Content Analysis

| Check | PASS When | If FAIL |
| --- | --- | --- |
| Format/readability | Reader opens PCAP/PCAPNG cleanly | Inspect writer stop method, truncation, version |
| Pre-event coverage | Oldest packet precedes request start/baseline | Ring wrapped or started late |
| Incident coverage | File contains exact UTC `t0` | Check clocks, alert source, file naming |
| Control packets present | Known control flow captured cleanly | Check interface/BPF/namespace |
| Drop rate recorded | Capture counters recorded or marked unknown | Never equate missing packet with non-existence |
| Snaplen sufficient | Needed TCP headers/options/metadata intact | Re-capture if possible; truncated bytes cannot be recovered |
| NAT/leg mapping clear | Actual source/dest at hook understood | Join proxy/NAT/server logs |
| Permissions/retention | Raw files protected | Do not share until policy cleared |
| Closed-file checksums | SHA-256, size, and custodian logged | Freeze/validate before copying or analyzing |

Include a **quality summary** with every PCAP. If the event is **absent because capture started post-failure**, report **`UNOBSERVED`** honestly rather than inferring pre-failure root cause from a clean post-failure capture.

## 48. Short Sequence Diagram for Two-End Observation

~~~mermaid
sequenceDiagram
    participant C as Client PCAP
    participant N as Network/NAT/Firewall
    participant S as Server PCAP
    Note over C,S: Same TCP leg, UTC synced, post-NAT 5-tuple matched
    C->>N: TCP SYN t0
    N->>S: SYN t0+...
    S-->>N: SYN-ACK t1
    Note over C,N: If C misses SYN-ACK, inspect return hop
    N--xC: Return blocked or unobserved
    C->>N: SYN retransmission t2
    Note over C,S: Capture drops, clocks, and offload remain limits
~~~

This illustrates one scenario, not a universal assumption. With NAT, server-side source `IP:port` differs from client-side; with proxies, there are **two distinct TCP sessions**, so SYN sequence numbers cannot match directly. Pinpointing where packets vanish requires **captures on both sides of the same hop** with confirmed coverage, interfaces, filters, and clocks.

## 49. Scenario A — Alert Arrives Late, Ring Already Overwrote `t0`

**Context:** a **12×50 MB** ring averaging 1 MB/s holds ~10 minutes. Client times out at 10:00, yet alert grouping delays freeze until 10:17. Oldest retained packets start at 10:07.

**Correct conclusion:** remaining PCAPs **do not contain the 10:00 incident**; never write "no packet loss found so network is fine." Rotation worked **as configured**, while **retention/detection SLO fell short**.

**Action:** verify oldest/newest packet timestamps, alert evaluation/grouping delays, and actual bytes/s; expand capacity, cut alert lag, or add approved auto-freeze. Document **`Evidence unavailable: pre-event overwritten`**, using existing proxy/flow logs instead of guessing from post-10:07 packets.

## 50. Scenario B — Burst Shrinks Retention from 10 Minutes to 2 Minutes

**Context:** same 600 MB ring normally writing 1 MB/s; incident retries and PPS surge write rate to 5 MB/s. Alert-to-freeze takes 3 minutes. Post-freeze, the oldest file starts just 2 minutes before freeze.

**Mechanism:** in a **size-based** ring, retention equals bytes ÷ write rate and **contracts during traffic spikes**—often precisely when the outage hits.

**Verification:** check file sizes, rotation count, first-packet times, capture bytes/s, and TCP retrans/retry rates. Looking only at **`files=12`** falsely suggests 12 minutes.

**Fix:** size for **peak `R` and `P+D+F+M`**, alert on falling retention estimates, and trigger fast freeze on alert—never grow unbounded captures onto root volumes.

## 51. Scenario C — `tcpdump -G/-W` Exits Before Failure Occurs

**Context:** operator runs **`tcpdump -G 60 -W 10`** expecting a 10-file ring running 24 hours. After 10 rotations, the process exits cleanly; an incident hits 3 hours later with zero files covering it.

**Mechanism:** in common `tcpdump` builds, **`-W` with `-G` caps total rotated files and exits**, unlike perpetual `-C/-W` overwrite rings.

**Evidence:** exact command line, `tcpdump` version/help, process exit timestamp, final file count, and process-liveness monitoring. Never assume `tcpdump` "crashed."

**Fix:** use **`-C/-W` size rings** or **`dumpcap duration/files`**, test wrap-around, and monitor writer liveness. Any script pruning timed files must be reviewed so active evidence isn't deleted.

## 52. Scenario D — Reading Ring Files by Suffix Scrambles Chronology

**Context:** after multiple wraps, an operator opens `ring0`, `ring1`, ... `ring11` assuming `ring0` is oldest. In reality `t0` sits in `ring3`, and `ring11` holds older packets than `ring0`.

**Mechanism:** slot numbers **do not indicate chronological order** after wrap-around. File `mtime` can also shift on copy/restore.

**Verification:** run **`capinfos` or a reader** to extract first/last packet timestamps per file, checking for clock jumps, restarts, and link types. Sort by actual packet timestamps before tracing TCP timelines.

**Risk:** reading slots by name can create illusory "RST before SYN" sequences.

## 53. Scenario E — Snaplen 96 B Truncates TLS SNI

**Context:** ring uses **`-s 96`** for headers only. After a TLS hostname-mismatch alert, the engineer checks PCAP for SNI, only to find `ClientHello` truncated so Wireshark cannot parse extensions.

**Correct conclusion:** **SNI was unrecorded due to truncation**, not proof the client omitted SNI.

**Evidence:** `caplen` vs. `origlen`, snaplen metadata, BPF, TLS version/`ClientHello` size, and client JSSE/proxy TLS logs. For future SNI checks, seek approval for a minimal larger snaplen or gather TLS metadata from endpoint logs rather than defaulting production to `-s 0`.

**Safety:** larger snaplen captures more potentially sensitive data—update sizing, retention, and governance accordingly.

## 54. Scenario F — Right Hour Captured Yet High Capture Drops

**Context:** TCP flow times out at 10:00:12; server PCAP lacks the SYN. However, `tcpdump` reports spiking **packets dropped by kernel** in that minute alongside saturated NIC/softirqs.

**Explanation:** the missing SYN may reflect **capture-pipeline loss**, not proof the client didn't send or a firewall blocked it.

**Verification:** check actual BPF/filter, control traffic captured, kernel capture drops, per-core softirqs, NIC `rx_dropped`, client/gateway captures, and server TCP SYN counters. Add multi-point captures carefully to avoid adding incident overhead.

**Fix:** tighten BPF scope, trim snaplen, tune capture buffer/CPU/IO with approval—**never equate capture drops with on-wire packet loss**.

## 55. Scenario G — Hourly 3-Second DNS Timeout

**Context:** a Java API occasionally hits DNS timeouts. The rolling PCAP filters only **`tcp port 443`**; seeing zero DNS packets, the operator claims "no DNS query was sent."

**Evidence flaw:** BPF **excluded port 53**, plus DNS could hit local cache, DoH, DoT, or a proxy. The PCAP cannot prove DNS wasn't queried.

**Investigation:** run an authorized ring scoped to **client↔resolver UDP/TCP 53**, paired with cache hit/miss logs, resolver forward paths, and app name-service behavior. Join query ID, source port, response, and timestamp. If client retries twice with zero replies, capture at the resolver to separate request loss from reply loss.

**Do not:** switch everything to public resolvers or slash DNS TTLs by guesswork, risking breaking private/split-horizon DNS.

## 56. Scenario H — Backend IP Change Causes BPF to Miss Failing Flow

**Context:** `api.example.test` moves from IP A `198.51.100.20` to IP B `198.51.100.21` after failover. A morning ring pinned BPF **`host 198.51.100.20`**; errors happen only when DNS returns B.

**Observation issue:** the capture filtered for **the old IP**, not the dynamic service endpoint. Missing SYNs to B reflect filter mismatch even though the client sent them.

**Corroboration:** timestamped DNS A/AAAA answers and TTLs, proxy `upstream_host`, routes, connection logs, ring filter, and captures at backend B. Align failover/health events with failures.

**Design guidance:** scope filters to the full backend IP set/discovery or tight protocol/port windows when approved, balancing privacy/disk. Never pass a hostname to BPF expecting live updates when DNS changes.

## 57. Scenario I — TLS `ClientHello` Reaches Server Yet One Backend Emits Alert

**Context:** same FQDN, clients sometimes pass TLS and sometimes throw `SSLHandshakeException`. Client ring shows SYN/SYN-ACK/ACK and `ClientHello`; failing flows end in TLS alerts after routing to backend IP B.

**Hypothesis:** backend B's TLS policy/certificate/SNI/ALPN differs from A, while still checking proxy TLS termination or source-specific rules.

**Verification:** join client 5-tuple, LB selected backend, **server/JSSE/Envoy TLS logs**, negotiated TLS version/cipher/cert identity, and deploy/rotation events. Under TLS 1.3, do not try to read encrypted certificate chains from raw PCAP.

**Fix:** align TLS config/certs via PKI/ingress owners—**never disable hostname checks or enable weak ciphers** just to suppress intermittent alerts.

## 58. Scenario J — Proxy Sends RST After Upstream Timeout

**Context:** client PCAP shows an RST from the proxy IP after 2 seconds. Operator blames the proxy for "dropping TCP randomly." Yet the proxy access log for that exact request ID shows an **upstream timeout** to backend B right before closing downstream.

**Candidate mechanism:** downstream TCP RST is an **effect of the upstream timeout**; the true bottleneck sits in backend workers/DB or proxy→backend TCP.

**Verification:** proxy `upstream_host`, response code details/flags, upstream TCP leg ring, backend accepted/handler logs, and thread/DB metrics. Match timestamps, remembering proxies maintain **two separate TCP connections**.

**Do not:** tweak TCP keepalives or cluster MTU just from seeing RSTs without checking upstream logs.

## 59. Scenario K — Server Sends SYN-ACK Yet Client Still Times Out

**Context:** pre-failure client PCAP shows 3 SYNs with zero SYN-ACKs. Server PCAP **on the same TCP leg**, matching NAT-translated tuple and timestamp, sees SYN arrive and SYN-ACK leave; post-NAT cloud routing misroutes the return path.

**Candidate mechanism:** **return routing / firewall / NACL / NAT state** along server→client. Client PCAP alone couldn't locate it; server PCAP narrowed the boundary.

**Evidence:** pre/post-NAT source/dest, effective return route from server to translated source, bidirectional security policies, per-hop counters, capture drops, and clock skew. With stateless NACLs (e.g., AWS), check **return ephemeral destination ports**, not just server TCP/443.

**Do not:** open all TCP ports or restart the backend when the app never received HTTP. Apply least-privilege fixes through the policy owner.

## 60. Scenario L — Small Packets Pass, Large TLS/App Responses Hang

**Context:** VPN up; TCP handshakes and small `GET /health` succeed. During large downloads, pre-failure rings show retransmissions across the same TCP byte range before client deadlines expire.

**Hypotheses:** PMTU black hole from tunnel overhead / blocked ICMP PTB, **or** receiver ZeroWindow, proxy buffering, slow storage, or app backpressure.

**Capture flaw:** initial filter captured only TCP/443, excluding ICMP *Fragmentation Needed* / ICMPv6 *Packet Too Big*. Missing ICMP in that PCAP **does not prove a firewall blocked ICMP**.

**Verification:** add authorized scoped ICMP capture on reproduction; check MSS/PMTU, packet sizes/DF, TCP receive windows, endpoint app/IO logs, and two-point captures. Tune MTU/MSS only with clear proof and blast-radius review.

## 61. Scenario M — Browser Uses QUIC/UDP While Capture Sees TCP Only

**Context:** browsers intermittently hang loading pages then recover. A **`tcp port 443`** ring shows no SYNs during several failures, yet edge access logs show HTTP/3/QUIC attempts.

**Observation mechanism:** browsers try **UDP/443** first, encounter loss/blocks, then fall back to TCP/443. The old ring missed QUIC because BPF excluded UDP.

**Verification:** bounded authorized **`udp port 443`** capture, browser/edge protocol negotiation logs, LB UDP policies, NAT rebinding/Connection IDs, and shifting source IP/ports. Never claim QUIC is broken solely from an empty TCP capture.

**Action:** fix UDP paths/policies or HTTP/3 config with the owner if proven—never disable QUIC org-wide by guesswork.

## 62. Scenario N — SNAT Port Pressure During Peak Hours Only

**Context:** HTTPS clients traverse a NAT gateway; TCP connect errors spike at the top of the hour as thousands reconnect. Client rings show SYN retransmits; NAT metrics show **port allocation failures** in the exact window while server logs see fewer SYNs.

**Candidate mechanism:** **SNAT ephemeral port allocation pressure** or NAT mapping caps; client SYNs aren't translated/forwarded cleanly. Verify metrics/logs on the exact NAT resource and source/destination pool.

**Evidence:** `client:53120` tuple, NAT translated source ports, failed allocation counts, new connections/s, server ingress/egress captures, and NAT health. **High `TIME_WAIT` alone doesn't prove SNAT exhaustion**; NAT port reuse/timeout rules vary.

**Fix:** connection reuse, NAT capacity/source IP design, rate smoothing, or egress architecture via owner—**never flush conntrack** or scatter random public IPs.

## 63. Scenario O — Kubernetes Pod Moves Nodes, Ring Watches Only Old Node

**Context:** Service has three Pods; backend Pod B reschedules from `node1` to `node3`. Post-rollout errors hit only requests to B. The ring on `node1` keeps running and shows zero failing TCP flows.

**Issue:** the capture point **no longer hosts Pod B**. A clean `node1` NIC reports only about **`node1`**, not whether flows to B failed.

**Verification:** Pod UID/IP/node timeline, EndpointSlice/xDS `upstream_host`, ring files on `node3` or proxy upstream, CNI flow logs, and post-rollout ports/policies. If BPF pinned the **old PodIP**, captures miss B even on the right node.

**Observability fix:** align capture placement/rotation with workload identity and time-windowed metadata instead of blanket-capturing every Pod unnecessarily.

## 64. Scenario P — VPN Roaming and Brief Tunnel Path Disruption

**Context:** laptop switches Wi-Fi to mobile hotspot and VPN reconnects. For 15 seconds, internal apps time out then recover. Capture ran only on the **old physical Wi-Fi interface**, showing zero packets post-switch.

**Observation mechanism:** capture sat on the wrong interface after roaming, while routes/BGP/DNS/peer underlay may also have been converging. **Zero packets on the old Wi-Fi NIC** can be completely normal.

**Verification:** route/interface transitions, VPN virtual IP, tunnel Up/Child SA state, capture on the new physical NIC or bounded authorized `any`, DNS timing, and app retries. Compare **inner tunnel** vs. **outer VPN packets** to separate tunnel ingress routing from peer transport.

**Do not:** edit default routes, split tunneling, or VPN security policies simply because the old interface's ring went empty—verify actual egress first.

## 65. Scenario Q — IPv6 Failures Missed by an IPv4 Filter

**Context:** API hostname returns A and AAAA. IPv4 works; clients picking IPv6 time out. Ring filtering **`host 198.51.100.20`** (IPv4 A) captures only succeeding traffic.

**Issue:** IPv6 flows to **`2001:db8::20`** miss the IPv4 host filter. Proxies or LBs can have separate IPv6 listeners, routes, or firewalls.

**Verification:** actual A/AAAA answers, source/dest family and port, IPv6 routes, TCP SYN/SYN-ACK, ICMPv6 PTB, dual-stack server/LB logs, and snaplen/extension headers. **Never disable IPv6 or delete AAAA** just because the IPv4 capture looks clean.

**Handling:** investigate per family with valid BPF, snaplen, and permissions, fixing per dual-stack design.

## 66. Scenario R — App Timeouts With Zero Packet Loss in PCAP

**Context:** complete pre-failure PCAP ring; TCP handshakes cleanly, requests reach proxy/backend, and ACKs return normally. For 3 seconds, the server **sends no response bytes**; client times out. Proxy/backend traces show worker threads waiting on the DB pool.

**Candidate mechanism:** **backend application/dependency contention**, not TCP packet loss. A PCAP showing silence during the wait proves only **the server sent no response across that hook**, not why.

**Verification:** request ID, backend handler start/end, worker queues, DB pool wait, GC/logs, TCP receive windows, and upstream retries on the right HTTP/TLS leg and timestamps. Over TLS, PCAPs show **encrypted application data records** without HTTP plaintext—logs/traces explain content.

**Do not:** tune NIC ring sizes, MTU, DNS, or firewalls when evidence shows the backend hasn't finished computing the response. Have the app/DB owner fix connection holding/leaks.

## 67. Decision Tree: Do We Have Pre-Failure Evidence Yet?

~~~mermaid
flowchart TD
    A["Intermittent failure reported at t_alert"] --> B["Record real t_start/t_end and client cohort"]
    B --> C{"Was ring writer running before t_start?"}
    C -->|No| D["No pre-event PCAP; start capture earlier next time"]
    C -->|Yes| E{"Does oldest packet precede t_start - baseline?"}
    E -->|No| F["Ring wrapped / alert lag / high capture rate"]
    E -->|Yes| G["Freeze and validate PCAP + drop counters"]
    G --> H{"Right interface, BPF, snaplen, 5-tuple?"}
    H -->|No or incomplete| I["Capture coverage gap; do not blame network"]
    H -->|Yes| J{"Did client emit SYN/DNS/UDP/TLS packets?"}
    J -->|No| K["App/cache/route/other proxy or capture gap"]
    J -->|Yes| L{"Did peer receive and respond?"}
    L -->|Unclear| M["Collect peer logs/capture, NAT/proxy mappings"]
    L -->|Yes| N["Compare return path / RST / RTT / retrans"]
    L -->|No| O["Forward path, policy, peer listener / sender"]
    D --> P["Summarize confidence and gaps"]
    F --> P
    I --> P
    K --> P
    M --> P
    N --> P
    O --> P
    P --> Q["Approved remediation + validation"]
~~~

**If the PCAP missed the event, pivot to existing logs/telemetry while fixing capture sizing/triggers.** Never present missing data as a valid *negative test*. Paired lightweight rings on both ends can help, subject to overhead, retention, and privacy review.

## 68. 24-Step Practical Workflow for Random Failures

1. **Define the symptom:** DNS failure, TCP timeout/RST, TLS handshake, HTTP 5xx, gRPC deadline, or slow download.
2. **Record exact `t0`/`t_end` and request start** in UTC, with source client and endpoint/FQDN/`IP:port`.
3. **Classify frequency:** seconds per hour, load-tied, failover-tied, regional, per-protocol, or per-client cohort.
4. **Diagram the path:** client → DNS/proxy/LB/NAT/VPN/mesh → backend and return path.
5. **Choose capture points** at suspect hops, noting namespace/interface, IP family, and outer/inner tunnels.
6. **Confirm permissions and data classification:** owner, approval, encrypted storage, retention TTL, access controls.
7. **Pick BPF capture filter** wide enough for required DNS/TCP/TLS/ICMP/UDP while excluding unrelated traffic.
8. **Pick snaplen** capturing needed headers/fields without defaulting to full payloads.
9. **Measure capture bytes/s and PPS** on representative workloads, including bursts.
10. **Compute `N×S/R`** or pick `duration/files`, checking **`P+D+F+M`** and disk reserve.
11. **Pick tool/flags:** `tcpdump -C/-W` for size rings; `dumpcap -b duration/files` or `filesize/files` accordingly.
12. **Test rotation** with small lab files to confirm real wrap-around, naming, and process behavior.
13. **Monitor the writer:** free disk, file counts/sizes, oldest/newest packet times, drop counters, CPU/I/O.
14. **Define the trigger:** timeout threshold, alert source, debounce, source identity, clock, and freeze automation before wrap.
15. **Run captures strictly within approved windows/scope**—never sniff all interfaces or unlimited payloads.
16. **On failure:** log alert/request ID and capture brief post-event margin only within retention budget.
17. **Stop the writer cleanly** via tested controls/runbooks; avoid `kill -9`.
18. **Inspect closed files:** `capinfos`/`tcpdump -r`, verify first/last packet timestamps, completeness, and snaplen truncation.
19. **Save SHA-256 and manifest** once closed, check ACLs/copy integrity; analyze derived working copies only.
20. **Audit evidence quality:** wrong interface/filter/clocks, overwritten history, dropped packets, NAT mappings, session reuse.
21. **Trace flows hop by hop:** DNS, TCP SYN/SYN-ACK/RST/ACK, TLS, QUIC, ICMP PMTU, and app timelines.
22. **Correlate proxy/backend/cloud logs** by request ID/5-tuple/`t0`, falsifying competing hypotheses.
23. **Conclude with bounds:** separate symptom, immediate mechanism, root cause, and amplifiers (retries, pool saturation).
24. **Remediate with approval/rollback and validate** on the affected cohort, then delete/retain PCAPs per policy.

### Early-Stop Rule

Once you see the PCAP **missed the incident window**, stop combing through thousands of unrelated packets: record **`NOT CAPTURED`**, analyze remaining logs, and fix the ring. Likewise, if TCP completed cleanly and app traces prove a DB lock wait, never bump capture to full payloads just to "see HTTP" inside TLS.

## 69. Incident Report Template with Rolling Capture

~~~text
Incident ID, owner, ticket/changelog:
Symptoms, first affected request and UTC t0:
Client cohort, source IP/port, FQDN/actual A/AAAA:
Protocol TCP/UDP/QUIC, target/proxy/backend IP:port:
Baseline and incident windows, request IDs:
Point of capture: host, NIC, namespace, node, tunnel side:
Tool name/version/libpcap, command or effective options:
Filter BPF, snaplen, capture buffer, output format/link type:
Ring rotation mode/limits, files and expected retention:
Measured R bytes/s, peak R, N, S, P, D, F, M:
Writer start/stop/health and trigger implementation:
Capture counters: captured/received/dropped/unknown:
Oldest/newest packet time and event coverage verdict:
Per-file timestamps, sizes, SHA256, storage custody:
Clock/NTP state and estimated skew between endpoints:
NAT mappings, proxy upstream_host and source translation:
Per-flow SYN/SYN-ACK/RST/ACK/retrans/ZeroWindow timings:
DNS query/response/TTL/cache/proxy context:
TLS ClientHello/ServerHello/alert and JSSE/proxy logs:
ICMPv4/v6 PMTUD and MTU-related packet evidence:
QUIC UDP/443 path/connection IDs if relevant:
Relevant NIC/TCP/conntrack/HTTP application counters:
Hypotheses tested, supporting evidence and falsifiers:
Data gaps: overwrite, wrong filter, snaplen, capture loss:
Direct mechanism / root cause if proven / uncertainty:
Remediation scope, approval, rollback and owner:
Post-fix client cohort tests and SLO/error rate:
PCAP retention/deletion and access compliance:
~~~

### Example Conclusion Without Pre-Event Evidence

> "Service logged a connect timeout at `10:00:03 UTC`. Retained ring captures start at `10:07:10 UTC` because alerting took 17 minutes against actual retention under 10 minutes. **No PCAP evidence exists for the 10:00 event.** We cannot indict firewalls, routes, or servers from this capture. Rely on available proxy/flow logs and redesign ring capacity or auto-freeze to preserve pre-event history on recurrence."

### Example Conclusion Supporting Return-Path Failure

> "Client sent SYN at `10:00:00.010` and retransmitted at `10:00:01.020`. Server PCAP on the NAT-translated 5-tuple received SYN and sent SYN-ACK, yet client PCAP observed no SYN-ACK; both captures reported negligible drops and clocks were reconciled. This **isolates an anomaly along the return path between the two vantage points**, warranting server→client firewall/NAT/route inspection before modifying the application."

### Example Conclusion Pointing to Application Contention

> "Within the incident window, TCP handshakes completed and server PCAP received request-bearing TLS data with no abnormal upstream TCP retransmissions. Backend traces for the exact request ID show 2.8s waiting for a DB connection before generating a reply; client timed out at 3s. **Top candidate is backend DB pool wait**; PCAP shows no network loss. Investigate connection leaks/holding before raising DB pool limits."

## 70. Remediation Matrix That Preserves Evidence and Matches Mechanism

| Identified Issue | Direction | Risks to Avoid |
| --- | --- | --- |
| Alert arrives past retention | Cut detection lag, controlled auto-freeze, raise budget | Filling root filesystems |
| `-G/-W` stops instead of wrapping | Switch to `-C/-W` or `dumpcap -b files` | False confidence in ring coverage |
| BPF missing DNS/ICMP/UDP | Match filter scope to investigative question | Capturing excessive PII/payloads |
| Snaplen cuts `ClientHello` | Raise snaplen minimally or use TLS logs | Full payload capture across all users |
| High capture drops | Narrow BPF, move vantage point, benchmark buffer/CPU/IO | Treating capture loss as wire loss |
| Clock skew inverts order | Sync NTP/measure skew, match seq/request IDs | Computing invalid one-way latency |
| Final file unflushed | Graceful stop, validate, preserve raw | `SIGKILL` or copying open files |
| TCP SYN lost in transit | Bidirectional analysis, tuple-matched route/NAT/firewall | Opening `Any/Any` or bouncing gateways |
| TCP ZeroWindow | Inspect receiver/app reads and backpressure | Raising unrelated link bandwidth |
| DNS cache/TTL failures | Fix resolver/cache/forwarder/record policy | Arbitrary DNS edits |
| Per-backend TLS alerts | Fix SNI/certs/protocols/mTLS via PKI owner | Disabling validation or relaxing ciphers |
| QUIC UDP blocked | Fix UDP/HTTP3 policy if approved | Disabling QUIC org-wide |
| PMTUD black hole | Fix ICMP/MTU/MSS with evidence | Blocking all ICMPv6 |
| SNAT port exhaustion | Reuse, NAT pool/egress capacity | Flushing conntrack or blind public exposure |
| Pod rescheduling shifts routes | Align CNI/discovery/EndpointSlice/capture placement | Disabling NetworkPolicies |
| Backend DB/GC stall | Fix app/dependency rather than blaming network | Capturing full payloads or infinite retries |

**Never launch live Wireshark GUI decryption across production, disable TLS/EDR, open `Any/Any` firewall rules, run heavy `iperf3` floods, or blindly kill all `tcpdump`/`dumpcap` processes** as diagnostic steps. Those cause outages, destroy evidence, and breach access controls.

### Acceptance Criteria

1. **Ring keeps rotating** cleanly across its scheduled window without halting at file limits.
2. **Oldest packet timestamp** satisfies **`P+D+F+M`** under peak write rates.
3. **Disk/CPU/I/O/capture drops** stay within limits without degrading service SLOs.
4. Captures span **before, during, and after** an authorized lab test failure.
5. **Closed files open cleanly** with complete SHA-256, manifests, metadata, ACLs, and retention.
6. Post-fix, the **affected source cohort** recovers on request/TCP/TLS/HTTP outcomes and error rates.
7. Neighboring cohorts see zero weakened access controls or unintended network/PKI impact.
8. PCAPs are retained only through approved TTLs, with reports separating **observed evidence** from **unknowns**.

## 71. Self-Practice Exercises and Guided Hints

### Exercise 1 — Why isn't post-failure capture enough?

A timeout hit at 09:00:03, alert fired at 09:00:25, and the operator started `tcpdump` at 09:00:50 when traffic looked normal. Can that PCAP prove the server dropped SYN-ACK at 09:00:03?

**Hint:** no—**zero pre-event packet evidence**. A ring must run beforehand and freeze on trigger; post-event captures describe only the post-event window.

### Exercise 2 — How do rotation and rings differ?

A cron job launches `tcpdump` creating a new file every 60 seconds without deleting old ones. Is that a bounded ring buffer?

**Hint:** no. That is **unbounded time rotation** that fills disks. Rings bound file counts/space and wrap/delete oldest files under tested rules.

### Exercise 3 — `tcpdump -C/-W`

Under common `tcpdump` semantics, what does **`-C 50 -W 12 -w /secure/ring`** create?

**Hint:** a size-based ring of roughly **12 files × 50 million bytes** (~600 MB cap plus overhead) that recycles slots continuously. Never infer fixed time retention from file count alone.

### Exercise 4 — `tcpdump -G/-W`

An operator uses **`-G 60 -W 10`** expecting a continuous 10-file ring for days. What went wrong?

**Hint:** in standard `tcpdump`, **`-W` paired with `-G` caps total rotations and exits**. Use `dumpcap` time-based rings or another tested design.

### Exercise 5 — Calculating Size-Based Retention

16 files × 100 MB writing steadily at 2 MB/s. Roughly how long does history last?

**Hint:** ~1600 MB / 2 MB/s = **800 seconds ≈ 13 min 20 sec**, ignoring overhead.

### Exercise 6 — Retention Under Traffic Surges

A 600 MB ring holds 10 minutes at R=1 MB/s. During an incident, R jumps to 4 MB/s. Estimated history left?

**Hint:** 600 / 4 = **150 seconds = 2 min 30 sec**. Size for peak traffic and freeze promptly before wrap-around.

### Exercise 7 — Detection and Response Retention Formula

Need 8m pre-event, 4m detection lag, 3m freeze lag, and 5m safety margin. Target minimum retention?

**Hint:** **8 + 4 + 3 + 5 = 20 minutes**. Verify actual oldest packet timestamps and peak write rates rather than guessing from file counts.

### Exercise 8 — Peak Disk Sizing

Need 20 minutes retention at 3 MB/s write rate. Minimum data budget before overhead/reserve?

**Hint:** `20 × 60 × 3` = **3600 MB ≈ 3.6 GB** decimal, plus disk reserve. Never mix MB and MiB carelessly.

### Exercise 9 — `dumpcap` `duration`/`files`

What does **`-b duration:60 -b files:20`** do, and what is its main weakness?

**Hint:** a ring of roughly **20 files × 60 seconds** nominal duration. **No hard byte cap**, risking disk spikes under bursts.

### Exercise 10 — `dumpcap` `filesize`/`files`

Does **`-b filesize:50000 -b files:12`** guarantee 12 minutes of history?

**Hint:** no. Size-based ring retention depends on **bytes/s after filtering and snaplen**; verify `filesize` units and wrap behavior on your version.

### Exercise 11 — BPF vs. Display Filters

Someone passes **`tcp.port == 443`** to `dumpcap -f`. Valid filter syntax?

**Hint:** no. **`-f` takes a BPF capture filter** like `tcp port 443`; `tcp.port == 443` is a Wireshark display filter.

### Exercise 12 — Missing ICMP in Capture

Large download stalls; ring captures only **`tcp port 443`**, showing no ICMP Fragmentation Needed/PTB. Can you conclude a firewall is blocking ICMP?

**Hint:** not yet. **The capture filter excluded ICMP.** Run a bounded ICMPv4/v6 capture and compare bidirectional PMTU/TCP evidence.

### Exercise 13 — Snaplen

PCAP uses snaplen 96 B; a TLS `ClientHello` had 1200 B original length, and Wireshark shows no SNI extension. Why can't you claim the client omitted SNI?

**Hint:** **capture truncation** cut off most of the TLS payload. Check client/proxy TLS logs or approve a minimally larger snaplen next time—never default to `-s 0`.

### Exercise 14 — Dynamic Backend IP

BPF pinned **`host 198.51.100.20`**; after failover DNS points to `198.51.100.21`. PCAP sees zero traffic to the new IP. Proof the app didn't send?

**Hint:** no. **The new IP didn't match the old filter.** Check DNS/proxy selected targets and design filters/placement for dynamic endpoints.

### Exercise 15 — Missing Packets at Capture Point

Server PCAP lacks SYN while reporting high **`packets dropped by kernel`**. Can you conclude a firewall blocked SYN before the server?

**Hint:** not yet. Packets may have **dropped in the capture path**. Check NIC/capture counters, control traffic, BPF, and client/gateway captures.

### Exercise 16 — Post-SNAT Source Port

Client sends `192.0.2.10:53120` to `server:443`; after NAT, server sees `203.0.113.80:62001`. Can you filter server captures with **`host 192.0.2.10`** and conclude zero packets arrived?

**Hint:** no. The server sees **translated source `203.0.113.80:62001`**. Correlate NAT mappings/flow logs with timestamps and tuples.

### Exercise 17 — Slot Order

After multiple wraps, `ring11` holds `09:58` and `ring0` holds `09:59`. Should you read `ring0→ring11` as guaranteed chronological order?

**Hint:** no. Slot names **do not preserve chronology after overwrite**; sort by first/last packet timestamps via `capinfos`/reader.

### Exercise 18 — Freezing After Alert

Ring holds 3 minutes at peak; alert fires 2m40s post-failure, and the engineer wants to wait 90s more post-event. Primary risk?

**Hint:** **pre-event packets will be overwritten** before freeze. Prioritize preserving pre-event history with a brief controlled post-event wait, and improve sizing/detection.

### Exercise 19 — Stopping the Writer

Operator plans to run **`kill -9`** on the ring writer and copy the last file. Why avoid this first?

**Hint:** buffers may remain unflushed, leaving the last file truncated and missing drop stats. Stop cleanly with **`Ctrl-C`/service stop/`SIGINT` on the exact PID** per runbook.

### Exercise 20 — SHA-256

A closed file is hashed with SHA-256, copied to incident storage, and re-hashed with a match. What does that prove—and not prove?

**Hint:** proves **bytes did not change between the two hashes**. **Does not prove** the PCAP came from the stated host/time, wasn't tampered with pre-hash, or didn't drop packets; metadata/custody is still required.

### Exercise 21 — Bidirectional TCP SYN/SYN-ACK

Client capture shows SYN and SYN retransmits; server capture on the same hop shows SYN arriving and SYN-ACK leaving. Client never sees SYN-ACK. Where is the suspect boundary?

**Hint:** **server→client return path**, policy/NAT, or capture gap between the two points. Check return routes, SGs/NACLs, NAT, clocks, and drop counters.

### Exercise 22 — TCP RST and Proxies

Client sees RST from the proxy IP; proxy logs for that request ID show **upstream timeout**. Does that prove the proxy is root cause and the backend is healthy?

**Hint:** no. Downstream RST can be a consequence of **upstream backend/network timeouts**; check the second connection leg, backend logs, and proxy response origin.

### Exercise 23 — Unanswered DNS Queries

Client PCAP logs three UDP/53 queries to `10.20.0.53` with no replies and a timeout. Enough to conclude the resolver failed to process them?

**Hint:** not yet. Queries may drop forward or replies may drop returning. Check resolver captures/logs, filtering/capture drops, and cache/DoH.

### Exercise 24 — TLS 1.3 and Certificates

PCAP shows `ServerHello` and encrypted app records without decoding the server certificate. Can you conclude the server sent no certificate?

**Hint:** no. Under **TLS 1.3**, handshake messages post-`ServerHello` are encrypted, and session resumption skips certs too. Check authorized TLS client/server logs.

### Exercise 25 — QUIC Instead of TCP/443

Browsers hit intermittent HTTP/3 errors while a **`tcp port 443`** ring shows nothing. What should you expand first?

**Hint:** check actual protocol/edge logs and consider a bounded **`udp port 443`** filter rather than claiming the browser sent nothing.

### Exercise 26 — Clock Skew Across Two Captures

Client PCAP shows SYN at `10:00:00.100`, server PCAP at `09:59:59.900`. Can you report `-200 ms` one-way latency?

**Hint:** no. Check **clock skew/timezones/sampling**. Sync UTC, record uncertainty, and join by 5-tuple/TCP sequence and elapsed durations.

### Exercise 27 — Capture Fills Disk

A ring caps at 8 GB on a root volume with 6 GB free shared with a database's WAL. Should you enable it "just to be sure we get evidence"?

**Hint:** no. **Disk budget exceeds free space**, risking a storage outage. Use a dedicated approved volume, smaller caps/different vantage, free-space alerts, and capacity approval.

### Exercise 28 — Writing an Evidence-Bounded Conclusion

TCP timeout at `10:00:03`. Ring spans `09:59:00–10:00:10`. Client PCAP shows SYN retries and zero SYN-ACKs with `dropped by kernel = 0` reported; server PCAP, NAT logs, and effective return routes are missing. Write a calibrated conclusion.

**Hint:** "The PCAP ring covered the failure timestamp and confirmed the client sent SYNs/retransmits without observing a SYN-ACK at the client hook. This fits **no TCP reply received**, yet **cannot yet localize** forward drops, silent server, return path/NAT/firewall, or capture limits. Collect server/gateway captures, NAT mappings, TCP counters, and route/firewall logs before changing configuration."

## 72. Key Takeaways

**Intermittent failures often vanish before anyone can open `tcpdump`.** Capturing evidence requires **running pre-failure**, rotating **bounded small files**, and **freezing promptly** to save the **before–during–after** window. In `tcpdump`, **`-C` with `-W`** normally builds a size-based ring; **`-G` with `-W`** often exits after `W` rotations instead of looping indefinitely. `dumpcap` offers explicit **`-b duration/files`** and **`filesize/files`** ring buffers with its own unit semantics. Always verify tool versions and test rotation live.

**Actual retention depends on post-filter/snaplen write rate, not file count alone.** Size against **`P+D+F+M`** using peak/burst traffic, and monitor oldest packet timestamps, disk headroom, capture drop counters, and writer health. A PCAP missing a packet can reflect **wrapped history, wrong interface/namespace, tight BPF, wrong NAT IP, small snaplen, capture drops, clock skew, or zero traffic generated**—never equate "unobserved" with "proven absent."

Analyze PCAPs by **real packet timestamps** and exact TCP/UDP hops, joining with **DNS answers, TCP SYN/SYN-ACK/RST/ACK, retransmissions, TLS alerts, QUIC/UDP, ICMP Path MTU, proxy upstream logs, and backend traces**. Prefer **two-point captures on the same hop** while checking each sensor's blind spots. **Preserve closed originals, record metadata and SHA-256, and enforce RBAC, encryption, redaction, and retention.** Never collect secrets, disable TLS/EDR/firewalls, or edit routes by guesswork; all remediations require owner, approval, rollback, and verification on the affected cohort.
