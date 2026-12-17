# Identifying Duplicate Records When Capturing Across Multiple Interfaces or Virtualized Paths

## 1. Scenario: One TCP Segment, Three Capture Lines

An application calls `https://api.example.test/orders` across a Kubernetes CNI. On the node, an operator runs:

~~~bash
sudo tcpdump -ni any -tttt 'host 10.40.2.21 and tcp port 8443'
~~~

The same TCP segment (`seq=9001`, `len=1448`) appears three times within tens of microseconds. A dashboard built from the capture reports 30,000 packets/s, while NIC egress shows only ~10,000 packets/s. Wireshark even labels several records `TCP Retransmission`. The app team worries "the API processed it three times," while the network team plans to upgrade bandwidth.

**Nothing yet proves the sender transmitted three times.** The same packet may have been **captured on veth, bridge, and NIC** while traversing a virtualized datapath, generating one record per hook. Yet it is also possible the TCP sender genuinely retransmitted, SPAN mirrored twice, or the data plane duplicated frames. Distinguishing them requires verifying **observation point, interface, direction, timestamps, flow, TCP sequence, packet transformations, and wire-side evidence**.

This lesson belongs to the **Packet Capture** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains symptom/scope-driven troubleshooting across DNS, IP, routing, TCP, TLS, and HTTP using packet captures and logs instead of guessing at config edits. The direct topic here is **recognizing duplicate capture records across multiple interfaces or virtualized paths**, not solving every network failure with one tool.

### After This Lesson, You Will Be Able To

1. Distinguish **capture-record duplicates** from **TCP retransmissions**, **wire packet duplication**, **SPAN mirror duplicates**, and **application/proxy retries**.
2. Map paths through veth, bridge, VLAN, VPN, tunnels, Kubernetes CNI, service meshes, and NICs.
3. Explain the behavior of `tcpdump -i any`, Linux cooked SLL/SLL2, interface indices, and `pcapng` metadata.
4. Group records by **5-tuple, TCP seq/ack/len, timing, and interface/direction** without misusing hashes.
5. Analyze limits posed by NAT, full proxies, tunnel encapsulation, offload, SPAN/TAP, and capture drops.
6. Use `tcpdump`, `dumpcap`, `tshark`, and Wireshark to verify transmissions at a single wire-side point.
7. Compute packet rates, throughput, and retransmission metrics without double-counting, and produce evidence-backed reports.

> **Safety:** `api.example.test`, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`, and `10.40.0.0/16` IPs are examples only. Capture only on authorized resources. Pcaps may contain internal IPs, tokens, cookies, or private data; minimize scope, bound time/volume, restrict access, and preserve originals per policy.

## 2. Three Concepts to Separate Clearly: Packet, Transmission, and Observation

A **packet sent on a link** is the data unit traversing a specific network hop. A **transmission attempt** is a single act where an endpoint or forwarding device emits a packet/segment onto a hop. A **capture record** is an observation recorded by a capture tool, hook, driver, or monitor port.

One packet can **create multiple capture records** when observed at multiple points without creating multiple transmissions on any single link.

~~~mermaid
flowchart LR
    P["Pod sender<br/>TCP segment S"] --> V["Pod eth0/veth<br/>Observation 1"]
    V --> B["Node bridge/CNI<br/>Observation 2"]
    B --> T["Tunnel/overlay<br/>Observation 3"]
    T --> N["NIC egress<br/>Observation 4"]
    N --> D["Destination"]
~~~

Along that path, a single segment leaves four records if all layers are captured, while the wire-side NIC transmits **one** corresponding outer frame/packet—or a corresponding group of frames if encapsulation/segmentation transforms it. **Never calculate duplication rates by dividing file line counts by expected packet counts.**

### 2.1. Classifying Five Scenarios

| Phenomenon | What Repeats? | Distinguishing Observation | Network Fix Needed? |
| --- | --- | --- | --- |
| **Multiple points viewing same packet** | Records at veth, bridge, NIC, tunnel | Different interfaces/directions, tight timestamps, explained by topology | No, if forwarding is normal |
| **Duplicate SPAN/TAP mirror** | Monitoring copies on both ingress/egress or overlapping port/VLAN mirrors | Mirror config, physical port counters, packet metadata | Adjust monitoring design only if impacting |
| **Genuine TCP retransmission** | Sender re-emits bytes from TCP sequence space | Two TX events on same sender/wire-side, explained by ACK/SACK/timers | Investigate loss/reordering, or normal TCP recovery |
| **Genuine network duplication** | Packet/frame unexpectedly multiplied on data plane | Repeats at single wire-side ingress, switch counters, loop/STP/MAC flap | May require infrastructure intervention |
| **Proxy/app retry** | Higher-layer HTTP request / RPC attempt re-issued | Request ID, idempotency key, proxy logs, often new TCP stream | Check app/proxy retry policy |

Identical payload length or sequence number between two records **is not enough** to classify them. Two HTTP requests carrying identical bodies can be **two genuine transactions**, whereas a TCP retransmission resends previously unacknowledged bytes.

### 2.2. TCP Retransmissions Do Not Duplicate Application Requests

TCP uses sequence numbers to deduplicate bytes and deliver an ordered stream to the application. When a retransmission resends the same byte range, a normal receiver does not feed those bytes twice into the HTTP parser. Claiming "Wireshark showed retransmissions, so the transaction was billed twice" lacks basis.

Conversely, an HTTP client, gateway, or gRPC client **can retry a business request**, creating a new TCP stream or HTTP/2 stream. To prove duplicate execution, inspect **trace/request IDs, retry attempts, idempotency keys, and application logs**—never packet counts.

## 3. Why Do Veths, Bridges, and Network Namespaces Produce Duplicate Records?

### 3.1. Veth Pair

A Linux pod has `eth0` wired to a node-side `veth` peer. Packets exiting the pod via `eth0` appear next on the veth peer. Inside the host namespace, packets may traverse a Linux bridge or eBPF/CNI datapath to another interface.

~~~text
Pod network namespace:
  eth0        TX   packet S

Host network namespace:
  vethXYZ     RX   packet S
  cni0/br0    forwarding observation of S
  eth0        TX   packet S or outer encapsulated representation
~~~

A pod capture and a node capture measure different boundaries. Merging both without interface metadata makes it look like the pod "double-sent." Always record **capture host, network namespace, interface name, `ifindex`, and direction**.

### 3.2. Bridge, OVS, VLAN, and Bonding

A bridge receives a frame on port A and forwards it out port B. Capturing port A, the bridge master, and port B can record three entries. 802.1Q tags may be added/stripped or offloaded by the NIC between points, so **full-frame hashes do not necessarily match**.

With bonding/LACP, capturing on both the **bond master** and a **physical slave** can see the same packet twice across two hook layers. That **does not prove the bond transmitted twice on the wire**. To measure link packet counts, inspect the exact egress slave, switch port counters, and bonding config.

### 3.3. Tunnels: Outer Packet and Inner Packet

Example inner TCP packet wrapped in VXLAN:

~~~text
Inner:
  10.40.1.10:51024 -> 10.40.2.21:8443 TCP

Outer:
  192.0.2.10:ephemeral -> 192.0.2.11:4789 UDP
  VXLAN header + inner Ethernet/IP/TCP
~~~

Capturing on the logical tunnel interface shows inner TCP, while capturing the underlay NIC shows outer UDP. Wireshark can dissect inner layers inside an outer record. **One inner TCP packet and its matching outer UDP packet are not two application requests.**

Depending on overlay/offload, one point may see pre- or post-encapsulation forms; determine the **actual processing point** before comparing hashes, packet lengths, or 5-tuples.

### 3.4. Service Mesh and Loopback: Watch for Genuinely Separate Connections

A sidecar may terminate mTLS and open a fresh HTTP/TCP connection to the app on `127.0.0.1:8080`. The two legs:

~~~text
Inbound mTLS: client -> sidecar
Local HTTP:   sidecar -> app
~~~

are **two real connections**, usually with distinct 5-tuples and sequence spaces. Never treat them as duplicate packets and delete one stream. To link a request across them, use **trace IDs, method/path, proxy access logs, and app handler logs**. Within each leg, packets can still appear multiple times across `lo`, veths, or bridges.

## 4. `tcpdump -i any`: Useful for Discovery, Not a NIC Counter

On Linux, `-i any` captures across multiple interfaces within the **current network namespace**. It records the same packet across veth/bridge/tunnel/loopback hooks. Yet `any` **does not** capture across all Kubernetes network namespaces, VMs, hardware offloads, or ECMP paths.

### 4.1. A Three-Record Example

~~~text
14:00:00.100001  if=vethA  OUT  TCP seq=9001 len=1448
14:00:00.100016  if=br0    IN   TCP seq=9001 len=1448
14:00:00.100027  if=vethB  OUT  TCP seq=9001 len=1448
~~~

Interface/direction labels above are **illustrative**, not fixed `tcpdump` output across all versions. When hooks align with the datapath and a clean wire-side NIC capture shows just one transmission, evidence supports **multi-point observation duplicates**.

### 4.2. Linux Cooked Capture SLL / SLL2

Capturing on `any` typically uses **Linux cooked link-layer headers** rather than raw Ethernet headers:

- **SLL v1** carries packet type, hardware address type, and address metadata without a rich interface-ID model.
- **SLL2** adds metadata such as **interface index** and packet type, helping distinguish observation points in supported tools/versions.
- `ifindex` is scoped to a **specific network namespace**; creating/deleting interfaces changes or reuses indices.
- Packet type/direction reflects the **capture hook**, not separate physical transmissions.
- MAC/VLAN fields in cooked captures may differ from wire-side Ethernet frames.

Never assume a specific Wireshark field exists in every file. Inspect **link-layer type, libpcap/`tcpdump` version, interface metadata, and captured header bytes**.

### 4.3. Never Use `any` Record Totals as Packet Rates

If a file holds 30,000 records in 1 second because each segment was captured at three interfaces, **you cannot claim the NIC transmitted 30,000 packets/s**. For NIC egress rates, use **exact NIC counters, reliable wire-side SPAN/TAP, or a single-interface capture**, aligned in time and direction.

## 5. `pcapng`, `pcap`, `ifindex`, and Interface Metadata

### 5.1. Why Preserving Metadata Is Mandatory for Classification

If two captures are merged without tracking where each packet came from, you cannot tell **two observation hooks** apart from **two genuine transmissions**. Before analyzing, record:

| Field | Purpose | Risk If Missing |
| --- | --- | --- |
| Capture host / VM / node | Pinpoint capture device | Confusing traffic from two hosts |
| Network namespace / pod UID | Identify virtualized scope | Duplicate `eth0` names across namespaces |
| Interface name + `ifindex` | Link to topology | Unclear veth/bridge/tunnel role |
| File interface ID | Map records to interfaces in `pcapng` | Cannot separate by capture point |
| Direction RX/TX | Distinguish forwarding path | Mixing ingress and egress |
| Timestamp / timezone / clock offset | Align multiple captures | Misordering arrivals |
| Link type: Ethernet/SLL/SLL2/802.11 | Know which header fields dissect | Comparing incompatible bytes |
| Snaplen / captured length | Detect truncation | False hash collisions on truncated prefixes |
| Capture drop counters | Assess data completeness | Mistaking capture gaps for network loss |
| Capture filter | Know initial scope | Cannot recover excluded packets |

### 5.2. `pcapng` Interface ID Is Not Linux `ifindex`

**`pcapng`** stores Interface Description Blocks, and Enhanced Packet Blocks reference **file-local interface IDs**. IDs `0, 1, 2...` are sequential indices defined inside that file—not Linux kernel `ifindex` values.

**Classic `pcap`** supports only a single link-layer encapsulation and lacks `pcapng`'s multi-interface metadata blocks. Even if SLL2 cooked frames embed Linux `ifindex`, a classic pcap file lacks full interface names/descriptions.

Example:

~~~text
pcapng interface_id=0  -> Linux vethXYZ, ifindex=104
pcapng interface_id=1  -> Linux br0,     ifindex=7
pcapng interface_id=2  -> Linux eth0,    ifindex=2
~~~

Never equate `interface_id=1` with Linux `ifindex=1`. Maintain a mapping table tied to **exact host, namespace, and timestamp**, especially since pod restarts change veth names and `ifindex`.

### 5.3. Multi-Interface Captures When Authorized

With `dumpcap`/Wireshark when authorized:

~~~bash
# Lab: brief multi-interface capture to pcapng
dumpcap -i eth0 -i vethXYZ \
  -f 'tcp port 8443' \
  -s 160 -a duration:30 \
  -w /tmp/lab-multi-interface.pcapng
~~~

Normally `dumpcap` saves **`pcapng`** with interface tables, though you should **verify actual file format**. Note that the same capture filter on different interfaces may not match the same flow if one sees outer VXLAN UDP and the other sees inner TCP. Never report "missing" as a drop when the filter targeted the wrong layer.

### 5.4. Why Not Deduplicate Immediately?

Tools offer byte-exact or time-window deduplication, yet "identical-looking records" can mean:

- Two interface observations of one packet;
- **Two genuine transmissions** from a TCP retransmission;
- Two real frames from an L2 loop;
- Two legitimate requests with identical payloads;
- Two truncated snapshots sharing the same prefix.

**Keep originals read-only**, record hashes/checksums, and run any deduplication on **copies** with explicitly documented criteria and capture points. Deleting records before classifying destroys incident evidence.

## 6. Technical Signals: Matching TCP `seq` Does Not Prove One Packet

| Signal | How It Helps | Why It Is Not Absolute Proof |
| --- | --- | --- |
| TCP/UDP 5-tuple | Groups flows on one leg | NAT changes IP/port; source ports get reused |
| TCP sequence range | Matches corresponding TCP bytes | Retransmissions reuse same `seq`; may resegment |
| TCP ACK/flags/window | Reflects TCP state | Window/ACK/options can change on retransmit |
| TCP Timestamp `TSval`/`TSecr` | Hints send/hook timing | Retransmissions can carry updated `TSval` |
| IPv4 ID | Useful in some traces | Can change, wrap, or stay 0; IPv6 base header lacks IP ID |
| TTL / Hop Limit | Tracks forwarding hops | Decrements across routers, unchanged across bridges |
| MAC / VLAN | Shows L2 forwarding | Routers/bridges/offload alter them |
| TCP/IP checksum | Aids packet comparison | NAT and checksum offload change values |
| Packet hash | Exact byte match on identical layer | NAT/tunnel/snaplen alter bytes; two real TXs can match identically |
| Timestamp delta | Distinguishes tight hooks vs. retransmit timers | Batching, hardware timestamps, and mirror delays vary |
| Interface / direction | Ties records to topology | May be omitted or ambiguous |
| Capture drops | Measures completeness | Reflects **capture** drops, not network loss |

### 6.1. Two Records 15 µs Apart Across `veth` and `bridge`

~~~text
14:00:00.100001  veth0 OUT  seq=8001 len=1448
14:00:00.100016  br0   IN   seq=8001 len=1448
~~~

Strong **duplicate-observation candidate**, especially when topology goes `veth→bridge` and wire-side shows one transmission. Still, a 15 µs gap alone cannot rule out distinct packets during bursts.

### 6.2. Two Records on the Same TX NIC 210 ms Apart

~~~text
14:00:00.100001  eth0 OUT  seq=8001 len=1448
14:00:00.310401  eth0 OUT  seq=8001 len=1448
~~~

Candidate **genuine TCP retransmission**, especially if ACK/SACK show missing bytes and NIC/wire-side confirms two transmissions. Do not treat 210 ms as a universal TCP timer; check RTO, fast retransmit, reordering, and capture quality.

### 6.3. TCP Resegmentation

~~~text
Original: seq=8001..9449  len=1448
Retry A:  seq=8001..8725  len=724
Retry B:  seq=8725..9449  len=724
~~~

The same byte range can be retransmitted in **two differently sized segments**. Exact packet hashing misses the relationship completely. Analyze **sequence ranges and sender-side transmissions**.

### 6.4. Identical Hashes Do Not Prove One Transmission

Two frames on the exact same physical link can have identical headers/payloads and still be two separate transmissions. Conversely, one packet crossing NAT, routers, or tunnels changes bytes. **Hashing is only a secondary clue after normalizing representation and confirming capture points.**

## 7. Wireshark "TCP Retransmission" Is a Heuristic, Not a TCP Flag

Wireshark assigns `TCP Retransmission`, `Fast Retransmission`, `Out-Of-Order`, and `Duplicate ACK` by inferring from sequence/ACK numbers, timing, and file order. **There is no "Retransmission=1" bit in a TCP header.**

When a `-i any` file captures three records per segment, TCP analysis can mislabel extra hooks as retransmissions/out-of-order. Capture drops can also skew heuristics. Before concluding:

1. Are both records on the **same interface and direction**?
2. Are there two **genuine sender TXs on the wire side**?
3. Do TCP ACK/SACK/timers corroborate retransmission?
4. Did capture drops, truncation, or tool reordering occur?
5. Did NAT/proxies/tunnels alter representation?

**Duplicate ACK does not mean duplicate HTTP request.** A TCP receiver emits duplicate ACKs for out-of-order arrivals, window updates, or loss recovery. Proving duplicate app requests requires request IDs, handler logs, and retry attempts.

### 7.1. Never Count Retransmissions by Red Highlight Counts

A trace where 20% of frames carry retransmission tags **does not equal** 20% packet loss. Labels break under multi-interface capture, missing packets, or timing skew. Even genuine retransmissions do not map 1:1 to lost link packets: packets can reorder, ACKs can drop, or the receiver already got the data.

### 7.2. TCP Sequence Reuse Across Connections

Different connections can happen to share sequence numbers at a given instant, especially in long datasets. Track **5-tuple, SYN lifecycle, timing, TCP stream identity, and NAT mappings**—never group every `seq=8001` into one flow.

## 8. SPAN, TAP, and Overlapping Mirror Sources

### 8.1. Mirroring Both Ingress and Egress of the Same Flow

~~~mermaid
flowchart LR
    A["Client port A"] --> SW["Switch"]
    SW --> B["Server port B"]
    SW -. "SPAN ingress A" .-> M["Monitor"]
    SW -. "SPAN egress B" .-> M
~~~

A switch copying a frame entering **port A** and exiting **port B** produces two capture records on the monitor port. That **does not mean** port B transmitted/received two real frames. Inspect SPAN source configuration, direction, VLAN/port overlap, and per-port counters.

Depending on switch vendor/model, mirroring both a **VLAN and a physical port** can overlap into duplicates, or the platform may deduplicate automatically. Never assume one switch model's behavior applies universally.

### 8.2. Monitor Port Oversubscription

Mirroring multiple 10/25/100 Gb/s ports onto a slower monitor port **drops mirrored copies**. A single pcap can simultaneously have duplicate observations *and* missing packets. Never calculate packet loss from a SPAN file without knowing mirror load, analyzer capacity, and drop counters.

### 8.3. TAPs and Port Aggregation

TAPs may output separate ports per direction or aggregate them. Recording both outputs without direction labels makes merging and analysis error-prone. Document exact tap points and **traffic direction**. A TAP does not eliminate the need to verify capture health and clocks.

## 9. Offload: Packet Sizes, Checksums, and "Strange" Records

### 9.1. Host Captures Are Not Necessarily On-Wire Frames

NICs and the Linux TCP stack use:

- **TSO/GSO:** host observes a large segment/skb **before splitting** into wire packets.
- **GRO/LRO:** host receive path coalesces inbound packets into larger units.
- **Checksum offload:** captured packets can show unpopulated checksums before the NIC completes them, causing Wireshark bad-checksum flags.
- **Tunnel/VLAN offload:** encapsulation/tags appear differently between host hooks and wire-side NICs.

If a veth pcap shows huge TCP lengths while the physical NIC / switch SPAN shows ~MTU frames, never conclude the virtual switch sent giant frames onto the network.

### 9.2. A 16 KiB Payload in Two Forms

~~~text
Pod-side host capture:
  GSO skb TCP payload ~16 KiB, one record

Wire-side physical capture:
  Multiple TCP segments ~MSS, multiple records
~~~

This is a **segmentation transformation**, not one record "multiplying" or 16 KiB riding in one Ethernet frame. Never apply 1:1 record deduplication across two points separated by segmentation.

### 9.3. Do Not Disable Offload Arbitrarily

Turning off TSO/GSO/GRO just to "make pcaps match" increases CPU load, shifts throughput/latency, and **can make the investigated failure disappear**. In production, prefer wire-side observation or kernel/NIC telemetry; modify offload only in approved labs/canaries with rollback.

## 10. Genuine Network Duplicates Still Must Be Detected

### 10.1. L2 Loops / Broadcast Storms

If switch forwarding loops due to broken topology/STP, identical frames or copies return to a single wire-side ingress. Indicators:

- MAC address flapping in switch logs;
- Unexpected STP topology changes or port-state flips;
- Sudden spikes in broadcast/multicast packets/s;
- Rising interface drop/error counters and link utilization;
- Multiple hosts impacted simultaneously;
- Duplicates appearing **on a single physical capture point in the same direction**, not just across merged veth/bridge/mirror hooks.

This signals **real data-plane duplication** requiring network operations response—**do not dismiss it** as "`tcpdump -i any` artifact." Never disable STP blindly without verification and approval.

### 10.2. Intentional Replication

Multicast, broadcast, active-active redundancy, or certain HA designs intentionally emit multiple copies. Understand **recipient interfaces and design intent** rather than labeling every multi-link duplicate a fault.

### 10.3. Wi-Fi L2 Retries

802.11 retransmits **MAC frames** when link-layer ACKs are missed. Observing them fully requires AP radio counters or a monitor-mode capture on the exact channel with radiotap / 802.11 Retry bits; managed-mode Ethernet-like captures on laptops may **hide** MAC-level retries.

An 802.11 retry is a genuine L2 transmission, not automatically a **TCP retransmission** or duplicate HTTP request. Keep layers distinct.

### 10.4. Multiple Causes Can Coexist

A TCP flow can genuinely retransmit once, and **each transmission** gets recorded three times across veth, bridge, and NIC—yielding six records in the file. The accurate conclusion is **two transmissions, three observations each**, not six retransmissions or "only one packet, no fault."

## 11. Linux Practice: Observing Individual Interfaces Instead of Aggregating

### 11.1. Finding Interfaces, Namespaces, and Routes

~~~bash
# Read-only: interfaces, ifindex, IPs, and routes
ip -br link show
ip -br addr show
ip -o link show
ip route get 10.40.2.21
tcpdump -D
~~~

`vethXYZ@ifN` may show the peer `ifindex` in context, though the peer often lives in another namespace. Gather real-time pod/node/CNI mappings. Host-namespace `ip route get` does not reflect routes inside pods, socket marks, or proxies.

### 11.2. `-i any` to Spot Duplicate Candidates

~~~bash
sudo tcpdump -ni any -tttt -e -vv -c 180 \
  'host 10.40.2.21 and tcp port 8443'
~~~

`-e` prints link-layer metadata per capture link type; cooked captures **do not guarantee raw Ethernet MACs**. Output format varies across Linux/`tcpdump`/libpcap versions. Because `any` can capture packets multiple times, never use its record count as NIC pps.

### 11.3. Capturing a Single Specific Interface

~~~bash
# Example node-facing veth point
sudo tcpdump -ni vethXYZ -tttt -vv -c 180 \
  'tcp port 8443'

# Example wire-facing NIC; if outer VXLAN, use appropriate underlay filter
sudo tcpdump -ni eth0 -tttt -vv -c 180 \
  'tcp port 8443'
~~~

If node egress wraps traffic in VXLAN UDP/4789, `tcp port 8443` on the underlay NIC **will miss inner TCP**. Inspect tunnel endpoints/encapsulation and filter the right layer; never conclude packets never left the node from a layer-mismatched BPF.

### 11.4. Bounded Captures Saved for Correlation

~~~bash
# Authorized lab/infra only, bounded
sudo tcpdump -ni vethXYZ -s 160 -c 250 \
  -w /tmp/lab-veth.pcap 'tcp port 8443'

sudo tcpdump -ni eth0 -s 160 -c 250 \
  -w /tmp/lab-egress.pcap 'tcp port 8443'
~~~

Running two captures sequentially **does not capture the same packets** if requests fall between runs. For concurrency, use two terminals or an authorized multi-interface tool, recording start/stop times and clocks. `-w` writes binary files for reading with `tcpdump -r` or Wireshark.

### 11.5. Quality Gate

Upon stopping, check `packets captured`, `received by filter`, and `dropped by kernel` where reported. **Capture `dropped by kernel`** indicates losses in the capture pipeline, not data-plane packet loss. If drops are high, tighten scope or switch measurement sources before using "record absent" as evidence.

## 12. Wireshark and TShark: Inspect Interface, Not Just Frame Number

### 12.1. Read File Metadata Before Checking "TCP Retransmission"

Given a multi-interface `pcapng` file:

1. Open **Capture File Properties**: check `pcap` vs. `pcapng`, link-layer types, interface list, and capture window.
2. Check whether **interface names/IDs** were saved or only cooked link-layer metadata.
3. Inspect snaplen, captured length, and **capture drops** if recorded.
4. Isolate one real **TCP/UDP flow** rather than scanning mixed traffic.
5. Display interface ID/name, high-resolution timestamps, IPs/ports, TCP seq/ack/len, and link-layer direction if present.
6. Compare similar records along the **exact path and direction**.
7. Open a single-interface or wire-side capture; **only then** evaluate retransmission heuristics.

Example Wireshark display filters:

~~~text
frame.interface_id == 0
frame.interface_id == 1
tcp.stream == 3
ip.addr == 10.40.2.21
tcp.analysis.retransmission
tcp.analysis.out_of_order
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

These **filter display only** on saved packets. Anything discarded by the **BPF capture filter** during collection cannot be recovered.

### 12.2. Listing Fields with TShark

When a `pcapng` contains interface metadata:

~~~bash
tshark -r /tmp/lab-multi-interface.pcapng \
  -T fields \
  -e frame.number \
  -e frame.time_epoch \
  -e frame.interface_id \
  -e frame.interface_name \
  -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len \
  -e tcp.flags
~~~

Some columns may print **blank** if the file lacks metadata or the link-layer decoder omits them. `frame.interface_id` is `pcapng`-local, **not Linux `ifindex`**. To check available field definitions in your TShark build:

~~~bash
# Prints full field list; output is large, filter on authorized host
tshark -G fields
~~~

Field names and dissection support evolve across tool versions. Never turn an empty field into "packet never crossed that interface."

### 12.3. Frame Number Is Only a File Record Index

`frame.number=120` and `frame.number=121` are **file record indices**, not necessarily two wire packets. Merging or sorting renumbers frames. Never use frame numbers as packet identifiers across files.

### 12.4. Be Careful with TCP Stream Index

`tcp.stream` is an ID assigned by Wireshark when parsing **that specific file**, not a sender-generated connection ID. Across NAT, a file may contain two address variants of one flow that Wireshark splits or merges unexpectedly. Across a full proxy, two TCP streams are **two real connections**. Use `tcp.stream` for navigation alongside 5-tuples/handshakes/NAT maps—never as a global ID.

### 12.5. Do Not Rely Solely on Wireshark Colorization

Red `tcp.analysis.retransmission` highlighting is only an investigative prompt. After splitting by interface, verify whether **two transmissions occurred at one reliable capture point** corroborated by ACK/SACK/timers. If flags vanish when viewing a single interface, that strongly points toward a multi-interface artifact, though not absolute proof for every packet in the trace.

## 13. Ordered Fingerprinting: From Flow Down to One Packet

### 13.1. Six-Step Procedure

To group suspected duplicates:

1. **Define the layer** compared: inner IP packet, outer encapsulated packet, Ethernet frame, or TCP byte range. Never mix layers.
2. **Isolate one flow** on one leg by protocol, source/dest IP:port, timestamp, and connection lifecycle.
3. For TCP, record **seq start/end, ACK, flags, payload length, options**. For UDP, record 5-tuple, length, and authorized protocol metadata.
4. Collect **interface, direction, timestamp delta, link type, and captured/original length** per record.
5. Check topology and transformations: **NAT, VLAN, TTL changes, tunnels, GSO/GRO, full proxies**.
6. Use a **single-direction wire-side capture** and counters/logs to establish true transmission count.

Never rely solely on identical packet hashes: two genuine transmissions can share identical bytes, while two observations of one packet can differ due to header mutations.

### 13.2. Quick Deduction Matrix

| Observation | Primary Hypothesis | Distinguishing Test |
| --- | --- | --- |
| Same seq/len, `veth RX` and `bridge TX`, tight timestamps | Multi-point observation | Capture single wire-side interface and check topology |
| Same seq, NIC TX twice spaced per TCP recovery | Genuine TCP retransmission | ACK/SACK/timers, server RX, NIC counters |
| Same frames on SPAN ingress/egress, different switch ports | Mirror duplicate | SPAN config, egress port counters |
| Same seq, IP/port changed per NAT mapping | Single flow across NAT | Original/translated tuples, conntrack logs |
| Same HTTP request ID, different TCP seq/5-tuple across L7 proxy | New connection created by proxy | Proxy request/upstream logs |
| Same data frame returns to one physical port repeatedly, STP/MAC flap | Data-plane loop / replication | Switch topology/storm counters, directional TAP |
| `any` shows many records, wire-side shows one, low capture drop | Observation duplicates | Preserve raw file; use single interface for pps |
| `any` shows many records, wire-side also shows two TXs with missing ACK | Both observation duplicates and retransmission | Group by transmission; do not deduplicate blindly |
| Files A/B show ordering shifted by a few ms | Clock / buffer differences | NTP/PTP offset, timestamp source and resolution |

### 13.3. Manual Classification Algorithm

~~~text
input: candidate records with similar TCP sequence/data
group by flow identity at the relevant observation boundary
for each group:
    check capture source, interface, direction, link type, time
    map path through veth, bridge, tunnel, NAT, proxy
    if successive hooks + one credible wire-side TX:
        classify as "multiple observations of one transmission"
    else if two genuine sender-side/wire TX + TCP ACK/timer evidence:
        classify as "real TCP retransmission"
    else if same wire-side ingress receives repeated frames
            + independent switch/loop/replication evidence:
        classify as "possible real network duplication"
    else if proxy has created a new TCP connection or app retried:
        classify as "separate transport/application attempt"
    else:
        classify as "unresolved; collect targeted evidence"
retain raw records, interface metadata, scope and confidence
~~~

This is **not** an automated deduplication script. Without a healthy wire-side capture, any claim of "only one TX" remains **unverified**.

### 13.4. Never Use a Fixed Millisecond Threshold

One packet crossing two hooks can take from a few microseconds to several milliseconds if queuing or virtual-switch scheduling intervenes. Conversely, TCP fast retransmission can fire rapidly under duplicate ACKs. Thus "two packets with matching seq under 1 ms are always capture duplicates" is **unsafe**. Timing helps only alongside topology, ACK/SACK, and vantage point.

## 14. NAT, Proxy, and Tunnel: Three Different Transformations

### 14.1. NAT: Still One Transport Flow, Altered 5-Tuple

~~~text
Original:
  TCP 10.40.1.10:51024 -> 203.0.113.30:443
Translated:
  TCP 198.51.100.20:42011 -> 203.0.113.30:443
~~~

When NAT logs prove the mapping at matching timestamps, these two records represent **one packet viewed at two points**. Source IP, source port, checksum, and MAC change, breaking exact byte hashes.

**Never cite** "different 5-tuple" as proof of a new connection when translation is present. Conversely, never merge two unrelated flows merely by matching TCP seq: thousands of clients can hit `203.0.113.30:443`.

### 14.2. Full Proxy: Two Separate TCP Connections

~~~text
Client -> Proxy:
  198.51.100.25:53111 -> 203.0.113.30:443 TCP A

Proxy -> Backend:
  10.40.1.10:46000 -> 10.40.2.21:8443 TCP B
~~~

TCP A and TCP B have **independent** handshakes, sequence/ACK spaces, TLS sessions, buffering, and lifetimes. Never deduplicate packets across both streams by payload length or HTTP path. To link a **logical HTTP request** across the proxy, use request/trace IDs, proxy upstream logs, and app handler logs.

A proxy can also **retry upstream**, turning **one downstream request into two real upstream requests**. That is an application/retry/idempotency issue, distinct from multi-interface duplicates.

### 14.3. Tunnel: Inner/Outer, One Encapsulated Datagram

~~~text
Inner:
  10.40.1.10:51024 -> 10.40.2.21:8443 TCP seq=8001

Outer:
  192.0.2.10:53421 -> 192.0.2.11:4789 UDP VXLAN
  Inner frame/IP/TCP carried inside
~~~

An outer frame wrapping an inner frame **is not two app packets**. If the underlay uses offload or IP fragmentation, record counts may **not be 1:1**. Match via tunnel context, packet timing, and inner payloads where decoders/capture points allow.

### 14.4. TCP Over TLS and QUIC Complicate Fingerprinting

TLS encrypts HTTP content; client→proxy and proxy→backend ciphertexts differ completely after re-encryption. QUIC uses UDP with encrypted/rotated packet numbers and connection IDs unlike TCP; never group QUIC by TCP sequence. To verify **duplicate requests over HTTPS/gRPC/QUIC**, use authorized **endpoint logs, trace IDs, gRPC statuses, and QUIC qlog/connection metadata**.

## 15. Kubernetes CNI/eBPF: Choosing the Right Vantage Point

### 15.1. Same-Node Pod-to-Pod

Traffic between two pods on the same node can pass through veth/bridge/eBPF datapaths **without touching the physical NIC**. Seeing three records across pod A, pod B, and bridge while the NIC sees zero can be normal by design. Never claim "the NIC dropped packets."

### 15.2. Cross-Node Overlay

~~~mermaid
flowchart LR
    P1["Pod A eth0<br/>inner TCP"] --> V1["Node A veth/CNI"]
    V1 --> O1["Node A NIC<br/>outer VXLAN UDP"]
    O1 --> O2["Node B NIC<br/>outer VXLAN UDP"]
    O2 --> V2["Node B veth/CNI"]
    V2 --> P2["Pod B eth0<br/>inner TCP"]
~~~

Points record the same logical packet in different representations. `tcp port 8443` matches inner traffic at the pod, whereas the underlay NIC sees only outer `udp port 4789`. Avoid false negatives by tailoring filters to **outer/inner** per interface.

### 15.3. eBPF and Offload Can Omit or Duplicate Records

CNIs using eBPF/XDP/TC redirects or NIC hardware offload route packets through hooks differing from classic Linux bridges. `tcpdump` on one interface may miss offloaded traffic or show pre-/post-translation views. Cross-check **CNI flow telemetry, counters, pod ingress logs, and exact hook placement** per real cluster config.

Never assume "packet dropped" simply because it bypassed a hook. Equally, never assume a given CNI **always** emits duplicates—verify against the real topology.

### 15.4. Pod Restarts Change `ifindex` and `veth`

`eth0` in two namespaces is never the same interface. Veth names and `ifindex` change upon pod restarts or redeploys. Record **node, namespace, pod UID, authorized container ID, veth mapping, and capture timestamp**. Yesterday's capture is not guaranteed to be the same interface as today's just because the name matches.

### 15.5. Sidecars, Loopback, and Request-Level Retries

Service meshes terminate mTLS at the sidecar and connect to the app over loopback. Those two TCP streams are **two real connections**, and each stream can be observed multiple times across hooks. When an app reports "sent twice," **separate packet-record duplicates from upstream RPC retries**. Never use pcap deduplication to hide genuine retries that alter business state.

## 16. Windows, Hyper-V, WSL2, and Multi-Adapter Captures

Multi-vantage observation happens on Windows too:

- Hyper-V vSwitches and `vEthernet` adapters;
- VM virtual NICs and physical NICs;
- Windows NAT/host networking and WSL2 per networking mode;
- VPN virtual adapters (inner IP) and physical NICs (outer tunnel);
- Npcap/driver hooks surfacing the same traffic across multiple adapters;
- Real proxies or NAT altering IPs/ports between two points.

### 16.1. Inspect Adapters Before Capturing

Read-only PowerShell:

~~~powershell
Get-NetAdapter |
  Select-Object Name, InterfaceDescription, InterfaceIndex, Status

Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, InterfaceIndex

Get-NetRoute |
  Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric
~~~

These map adapters **within the current OS**, without automatically showing full VM or compartment paths. For Hyper-V/WSL2 topologies, inspect configuration and logs with proper administrative privileges.

### 16.2. A VPN Client Sees Two Representations

~~~text
VPN adapter:
  10.20.1.12:51024 -> 203.0.113.30:443 TCP inner

Physical Wi-Fi:
  198.51.100.25:61000 -> 192.0.2.100:51820 UDP tunnel outer
~~~

These are **inner TCP and outer UDP**, not two TCP requests or duplicate network packets. If Npcap captures both adapters into one `pcapng`, interface IDs and link types clarify the layers.

### 16.3. Verify Capture Correctness

Npcap/WinPcap, VPN drivers, and vSwitches differ in metadata, direction, offload, and dropped-packet counters. Never assume uniform record formatting across adapters; check Capture File Properties, adapter identity, and timestamp sources. Never capture all adapters unbounded on user endpoints.

## 17. Data Quality, Clocks, SPAN Bandwidth, and Snaplen

### 17.1. Close Timestamps Do Not Prove One Packet

A single TCP burst can emit multiple segments within microseconds. Conversely, a single packet mirrored over ERSPAN/remote analyzers can show timestamps milliseconds apart due to buffering/transport. Capture-host clocks and hardware clocks can use different sources.

When correlating across two hosts, log **timezones, NTP/PTP status, clock offsets, timestamp resolution, and start/stop times**. Never claim packets traveled backward in time just because clock A runs ahead of clock B.

### 17.2. Capture Loss Differs from Network Loss

At capture end you may see:

~~~text
15400 packets captured
15800 packets received by filter
400 packets dropped by kernel
~~~

Exact figures and meanings depend on OS/libpcap/kernel. **Dropped by kernel** reflects gaps in the **capture path**, not 400 packets lost on the production network. If capture drops are significant, never use "B missed the packet" to prove a firewall drop.

SPAN oversubscription, slow analyzer CPU/disk, overly broad filters, or driver drops all create artificial gaps.

### 17.3. Mismatched Snaplen

~~~text
Capture A: snaplen 96 B, captured 96 B, original packet 1514 B
Capture B: snaplen 256 B, captured 256 B, original packet 1514 B
Capture C: full-length capture
~~~

The same packet across points yields different hashes. Conversely, two different packets sharing identical first 96 bytes yield matching prefix hashes. Always check **captured length vs. original/on-wire length**, link-layer type, and padding.

### 17.4. Mirror/Capture Direction Shapes Conclusions

If SPAN mirrors **ingress** only, egress packets are missing; mirroring both directions creates duplicate records. On dual-output TAPs, know which output carries which direction. **Not seeing a packet on a monitor never proves the switch dropped it** if the mirror excludes that port/direction.

### 17.5. Packet Sizes Across Offload

One large GSO host record maps to multiple NIC wire frames. Comparing solely by packet counts sees more wire-side records than host records and falsely calls "duplication." Normalize by **TCP byte ranges and real wire packets** instead of expecting 1:1 counts across segmentation.

## 18. Eight Corroborated Analysis Scenarios

### Scenario A — `-i any` Triple-Counts

**Symptom:** Node shows 30,000 records/s on `any`, while NIC egress shows 10,000 packets/s.

**Evidence:** records sharing TCP seq ranges appear sequentially on `vethXYZ`, `br0`, and `eth0` tens of microseconds apart; wire-side NIC shows one frame/segment per group with zero TCP retry evidence.

**Conclusion:** **multi-interface observation duplicates**. Report NIC packet rates from `eth0`/port counters, never `any` totals. Do not upgrade bandwidth over miscounted boundaries.

### Scenario B — Wireshark Highlights Phantom Retransmissions

**Symptom:** Multi-interface `pcapng` flags hundreds of `TCP Retransmission` lines, yet RTT/throughput and sender retransmission telemetry look healthy.

**Evidence:** each matching-seq pair sits on `veth RX` and `bridge TX` ~20 µs apart; single-interface capture shows no second TX.

**Conclusion:** heuristics were misled by **multi-hook observations**. Never report loss rates from red-highlighted percentages. Keep raw files and re-analyze per interface.

### Scenario C — One Genuine Retransmission Recorded Three Times Each

**Symptom:** Six records share identical seq/len.

**Evidence:** three records appear across veth/bridge/NIC at `14:00:00.100`; three more at `14:00:00.350`; NIC TX confirms **two transmissions** and TCP ACK/SACK matches recovery.

**Conclusion:** one original + one genuine retransmission, **each traversing three capture hooks**. Do not report five retransmissions, and do not collapse the entire group into one packet.

### Scenario D — SPAN Mirrors Both Sides of a Switch

**Symptom:** Analyzer sees two identical Ethernet frames even though client/server report zero duplicate responses.

**Evidence:** SPAN mirrors **ingress port A** and **egress port B** on the same forwarding path; port B counter shows one egress frame.

**Conclusion:** **monitoring-copy duplicate**, not L2 duplication on port B. Fix capture labeling/config under change control without touching data-plane traffic.

### Scenario E — NAT Changes 5-Tuple, Mistaken for a New Connection

**Symptom:** Pod pcap shows `10.40.1.10:51024`; WAN pcap shows `198.51.100.20:42011` with matching destination/seq/time; report counts two TCP connections.

**Evidence:** NAT mapping logs tie both tuples to one flow.

**Conclusion:** one TCP connection **observed pre- and post-SNAT**. Do not double-count client connections, while noting clearly that bytes on each link represent real traffic on that link.

### Scenario F — Full Proxy Creates Two Genuine Connections

**Symptom:** One logical request has client→proxy TCP A and proxy→backend TCP B.

**Evidence:** distinct handshakes, sequence spaces, and TLS sessions; proxy logs link them by request ID.

**Conclusion:** never deduplicate TCP A and B as one packet. If the backend processed twice, investigate **proxy upstream retries or app retries** via request/idempotency IDs.

### Scenario G — Wi-Fi Retransmissions Missing from TCP Capture

**Symptom:** Wi-Fi RTT/latency fluctuates, TCP pcap shows few retransmissions, yet the AP reports high retries.

**Evidence:** monitor-mode capture on the exact radio channel shows `802.11 Retry` bits and repeated sequence control; the IP layer sees data only post-link retries.

**Conclusion:** **genuine L2 retransmissions**, distinct from duplicate HTTP requests or TCP retransmissions. Inspect RF/interference/AP metrics within scope.

### Scenario H — Genuine L2 Loop, Not a Benign Artifact

**Symptom:** multiple hosts fail concurrently, broadcast pps spikes, switch logs MAC flapping and STP changes.

**Evidence:** one wire-side ingress receives identical frames repeatedly from the same direction; duplicates persist even without merging multi-interface captures.

**Conclusion:** suspect **real network replication/loop**. Escalate per switch operations runbook; never shrug off all duplicates as harmless and never disable STP arbitrarily.

## 19. Eight Guided Practice Exercises

### Exercise 1 — One Transmission, Three Records?

~~~text
14:00:00.100001  veth0 OUT  seq=5001 len=1400
14:00:00.100012  br0   IN   seq=5001 len=1400
14:00:00.100024  eth0  OUT  seq=5001 len=1400
Wire-side eth0: one corresponding transmission
~~~

**Task:** classify and state limitations.

**Guide:** evidence fits **one transmission observed three times across interfaces**. If the wire-side capture suffered drops or targeted the wrong flow, confidence drops. Timestamps alone are insufficient; you need topology and capture health.

### Exercise 2 — Six Records, Two Transmissions

~~~text
t=0.100: veth0, br0, eth0, seq=9001 len=1460
t=0.380: veth0, br0, eth0, seq=9001 len=1460
NIC TX confirms two transmissions and ACK had not arrived
~~~

**Task:** determine transmission count and retry count.

**Guide:** **two real NIC TXs**; candidate **one original and one TCP retransmission** if ACK/timers align. Each emission hit three hooks. Never report "5 retransmissions."

### Exercise 3 — `pcapng` Interface ID Is Not `ifindex`

File lists `interface_id=0` for veth, `interface_id=1` for bridge. Linux currently reports `ifindex=102` for veth and `ifindex=7` for bridge.

**Question:** why don't they match? What must be recorded?

**Guide:** `pcapng` IDs are **file-local** indices, while `ifindex` is kernel-assigned **per namespace**. Record capture host, namespace/pod UID, interface name, `ifindex`, file interface ID, link type, and timestamp.

### Exercise 4 — Hash Differs Across NAT

~~~text
Inside:  10.40.1.10:51024 -> 203.0.113.30:443 TCP seq 8001
Outside: 198.51.100.20:42011 -> 203.0.113.30:443 TCP seq 8001
NAT logs map inside to outside
~~~

**Question:** do differing exact hashes rule out the same packet?

**Guide:** **no**: NAT alters IP/port/checksum. Use mappings, timing/flow, and sender evidence. Never rely solely on matching seq if NAT mappings are missing.

### Exercise 5 — Capturing the Wrong VXLAN Layer

Pod sends inner TCP to `10.40.2.21:8443` over VXLAN. Node physical NIC sees outer UDP/4789 to VTEP.

**Question:** what will `tcp port 8443` show on the NIC? Where should you capture?

**Guide:** likely zero matches because the NIC sees **outer UDP**. Capture inner at pod/veth/logical VXLAN interface and outer at NIC via tunnel endpoints/UDP port, linking via encapsulation context and timestamps.

### Exercise 6 — SPAN Double Bytes

Switch mirrors ingress A and egress B onto one monitor port while one ~1,500-byte frame crosses A→B once. Analyzer sees two copies.

**Question:** did egress B transmit 3,000 bytes or ~1,500 bytes?

**Guide:** **~1,500 bytes on B** for one frame; the monitor saw two observation copies totaling ~3,000 bytes. Pick the right unit/point and cross-check port counters and SPAN settings.

### Exercise 7 — Should You Filter Out All `tcp.analysis.retransmission`?

A multi-interface trace has 30% of frames tagged as retransmissions.

**Question:** name three risks and the right next step.

**Guide:** (1) deletes genuine retransmissions; (2) leaves untagged duplicate records behind; (3) labels may misfire from missing packets, offload, or reordering. First split by interface, check wire-side sender TX and TCP ACK/SACK, verify capture drops, then compute metrics.

### Exercise 8 — "App Sent Double Requests" After CNI Change

Ticket: Product team sees duplicate order IDs in several sessions; `-i any` capture shows 3 records/packet after a CNI change.

**Task:** design an 8+ step investigation plan without altering configs first.

**Suggested solution:**

1. Record timestamps, source, destination, request/order IDs, and blast radius.
2. Verify via authorized app/DB audits whether **two real business transactions** occurred or just three pcap records.
3. Read file metadata: `pcapng`, interface IDs, link type, snaplen, drops.
4. Map path pod→veth→CNI/bridge/eBPF→NIC→ingress/backend, including sidecars/proxies.
5. Isolate one flow and compare seq/ack/len and timing across interfaces.
6. Run a bounded capture at a **single wire-side egress** to count real transmissions.
7. Check NAT maps, proxy upstream retries, gRPC/HTTP retry attempts, and idempotency keys.
8. Separate H1 observation duplicates from H2 app/proxy retries or data-plane duplicates.
9. Verify capture completeness, offload, clocks, and switch counters.
10. Propose fixes only on the proven layer, with approval, rollback, and post-fix transaction verification.

## 20. Duplicate-Record Verification Report Template

~~~text
Incident ID, timestamp, timezone, blast radius:
URL/hostname, DNS A/AAAA, protocol, real destination:
Client source IP:port, network/VPN/proxy, request ID:
Capture host/node/VM/pod namespace and OS/kernel:
Capture tools/versions; pcap vs. pcapng, link-layer type:
Interface names, ifindex, pcapng interface_ids, directions:
Topology: veth/bridge/CNI/bond/VLAN/tunnel/NAT/SPAN:
Original 5-tuple, translated tuple, outer tunnel tuple:
Capture BPF/display filters, snaplen, duration, packet cap:
Capture received/dropped, mirror bandwidth, clock offset:
Suspect duplicate record numbers, timestamps, and seq ranges:
TCP ACK/SACK/flags, payload lengths, IP ID/TTL where useful:
Link-layer MAC/VLAN and expected transformations:
Any GSO/TSO/GRO/LRO/checksum offload impact?:
Per-interface record counts and directions:
How many real TX/RX did a single wire-side capture confirm?:
NIC/switch counters, STP/MAC logs, retry/loss telemetry:
Proxy/app logs, trace IDs, retry attempts:
Verified observations:
H1 multi-interface/mirror duplicate evidence:
H2 TCP retransmission / real packet duplication evidence:
H3 proxy/app retry evidence:
Missing fields and conclusion limits:
Packet/byte/request metrics before/after baseline selection:
Next test, owner, rollback:
Raw capture storage, retention, privacy/access controls:
~~~

Never write "50% duplicates" without defining **50% of what**: total `pcapng` frame records, single-interface packet records, real on-wire transmissions, TCP retransmitted segments, or application requests. Both denominator and vantage point belong in the conclusion.

## 21. Misconceptions That Lead to Bad Fixes

| Misconception | Why It Is Wrong | How to Verify |
| --- | --- | --- |
| "Matching TCP seq means packet sent twice." | Same packet crossing two hooks | Interface/direction, wire-side TX |
| "Two lines < 1 ms apart are always capture duplicates." | Packet bursts and mirror delays sit equally close | Topology, ACK/timers, capture health |
| "`-i any` equals everything leaving the NIC." | Aggregates multiple interfaces in one namespace | NIC egress counters/capture |
| "`pcapng` interface ID equals Linux `ifindex`." | Two separate ID spaces | File interface mapping + `ip link` |
| "Different exact hashes mean different packets." | NAT/TTL/VLAN/encapsulation change bytes | Translation maps and path |
| "Identical exact hashes mean same observation." | Two real transmissions can share bytes | Single wire-side direction, timestamps/ACK |
| "Wireshark red Retransmission means packet loss." | Heuristic distorted by multi-interface hooks | Single-interface analysis, TCP telemetry |
| "Three records mean three HTTP requests." | Hook packet counts ≠ request counts | Access logs, trace/attempt IDs |
| "Merging pcaps and auto-deduping is safe." | Can erase genuine retransmissions/loops | Keep originals; classify first |
| "SPAN gives two copies so switch sent twice." | Mirrors ingress + egress | SPAN config and port counters |
| "Promiscuous mode sees all switch traffic." | Switches forward per port/VLAN | Authorized SPAN/TAP |
| "Packet absent on NIC means CNI dropped it." | Same-node forwarding skips physical NIC | Pod/veth/bridge/eBPF topology |
| "Two TCP streams across full proxy are duplicated packets." | Proxy opens a genuine new connection | Upstream logs / request ID |
| "Outer UDP tunnel and inner TCP are two requests." | Encapsulation of the same data | Inner/outer decode, endpoints |
| "Bad checksum in host pcap is data corruption." | Checksum offload | Wire-side capture / NIC counters |
| "16 KiB GSO record means giant frame on wire." | NIC segments downstream of hook | SPAN/TAP and MTU |
| "`packets dropped by kernel` is network packet loss." | Drops in capture pipeline | Capture capacity vs. network counters |
| "Missing packet in one capture means firewall drop." | Wrong filter/interface/clock/mirror/namespace | Two points + drop counters + logs |
| "Enabling more interfaces always yields better data." | Adds duplicates, overhead, lost metadata | Pick points per hypothesis |
| "One dedup pass fixes retransmissions and app retries." | Three distinct protocol layers | TCP telemetry and app traces |

## 22. Summary and Operational Checklist

Before calling duplicate records a network fault, answer:

- Are you counting **capture records**, **on-wire transmissions**, **TCP retransmissions**, or **logical application requests**?
- Which interface/namespace/capture hook produced each record? Do you have reliable `pcapng` interface IDs, SLL2 `ifindex`, or mappings?
- Does the packet's real path cross **veth, bridge, VLAN, bond, tunnel, CNI, NAT, proxies**, or configured SPAN/TAP sources?
- Do transformations alter **5-tuple, MAC/VLAN, TTL, checksum, encapsulation, or packet size**?
- Do matching TCP sequence ranges occur across **two sequential interfaces** or **two real TXs on a single wire-side egress**?
- Do ACK/SACK/timers, switch counters/STP logs, or app retry metadata corroborate the cause?
- Is the capture trustworthy regarding filters, snaplen, clocks, capture drops, mirror bandwidth, and offload?
- Is the raw capture preserved intact for re-verification?
- Can you design a **single-interface + independent-corroboration** test before touching any configuration?

**Final rule:** *one packet can produce many records merely by being observed repeatedly*, while *one genuine TCP retransmission can itself produce many records across hooks*. Separate **observation count** from **transmission count** using exact capture points, metadata, TCP sequence/ACK, topology, and counters/logs before isolating root cause or proposing changes.
