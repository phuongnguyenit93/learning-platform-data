# Testing NAT Mapping Lifetime for UDP Flows

A voice application or QUIC connection works smoothly right after initialization, yet after a period of **no traffic**, the external side can no longer send data back. Once the application emits a new UDP packet, connectivity resumes. This symptom often leads operators to suspect **idle NAT mapping expiration**, though it could also be **UDP firewall state**, endpoint filtering policies, application timeouts, VPN path changes, packet loss, or a closed QUIC connection. To tell them apart, you must measure the timestamp of the last packet, the session/mapping on the NAT device, and packets on **both sides**.

This lesson belongs to the **UDP and QUIC** chapter of the `NETWORK_TROUBLESHOOTING` module. The focus is building a **repeatable test** for *UDP NAT mapping lifetime*, rather than taking a single ping or application timeout as proof of a broken NAT. Correlating IP/port addresses, routing, captures, conntrack, and application logs narrows the cause before proposing network policy changes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain UDP NAT mappings, flow identifiers, and the roles of internal vs. external addresses/ports.
- Distinguish **NAT mapping idle lifetime**, **firewall state**, **application timeout**, and **QUIC idle timeout**.
- Design a test that sends **one packet from the client**, lets the flow sit idle, and **has the server initiate a send back** from the exact same IP/port to probe when the mapping stops accepting inbound traffic.
- Read `conntrack`, NAT/firewall logs, and ingress/egress packet captures; recognize `UNREPLIED`, `ASSURED`, and remaining timeout counters without over-interpreting.
- Recognize NAT rebinding, external port changes, CGNAT, multi-layer NAT, and why QUIC may need path validation/keepalives.
- Write conclusions with explicit confidence levels and propose verification tests rather than raising timers or opening UDP broadly.

## 2. UDP Has No TCP Handshake, Yet NAT Must Still Remember the Return Path

UDP transmits **datagrams** without TCP's three-step SYN → SYN/ACK → ACK. A UDP socket can send and receive many datagrams without establishing a TCP connection. However, a stateful NAT/firewall router still needs a **temporary record** to know which internal host should receive reply packets arriving from the outside network.

Example (all public IPs below are from **documentation ranges**, not live Internet endpoints for real testing):

| Location | Address and Port | Meaning |
| --- | --- | --- |
| Client on LAN | `10.10.1.25:54000` | Internal socket sending UDP |
| External server | `198.51.100.20:41000` | Illustrative UDP target in documentation |
| NAT gateway – WAN side | `203.0.113.45:62000` | External source IP/port assigned by NAT in example |
| Internal ↔ external mapping | `10.10.1.25:54000 ↔ 203.0.113.45:62000` | Association used to forward replies to the right client; usage conditions still depend on endpoint/filter policies |

~~~mermaid
sequenceDiagram
    participant C as Client 10.10.1.25:54000
    participant N as NAT 203.0.113.45:62000
    participant S as Server 198.51.100.20:41000
    C->>N: UDP INIT to server:41000
    Note over N: Create/refresh mapping and state
    N->>S: UDP from 203.0.113.45:62000
    S-->>N: UDP READY to 203.0.113.45:62000
    N-->>C: UDP READY to 10.10.1.25:54000
    Note over C,N: No packets sent during interval Δt
    S-->>N: UDP PROBE from exact same server IP:port
    alt Mapping/filter state still valid
        N-->>C: Forward PROBE to 10.10.1.25:54000
    else Mapping expired or policy blocked
        Note over N: PROBE may be dropped / rejected
    end
~~~

**Core insight:** the first **outbound** UDP packet usually creates or refreshes NAT state. If no traffic qualifying to refresh it passes for long enough, the entry may be purged. Inbound packets **sent to the old external tuple** can then no longer be forwarded by NAT to the internal socket.

Yet if the client sends a new datagram, NAT may **create a new mapping** and the connection appears to recover. Consequently, merely running “send UDP after 60 seconds and see a reply” **does not measure** whether the old mapping survived for 60 seconds; the new datagram itself could have created fresh state.

## 3. Distinguishing Mapping, Filtering, and Multiple Timers

### 3.1. Mapping Does Not Equal Permitting Every Peer Inbound

NAT has two separate aspects to evaluate:

1. **Mapping:** translates an internal endpoint's IP/port to an external IP/port. The mapping rule may depend **only on the internal endpoint** or also on the **external destination IP/port**, depending on device and configuration.
2. **Filtering (inbound filtering):** decides which external sources may use the mapping to send inbound traffic back. A device may allow any source matching the mapping or only **peer IP/ports** the client previously contacted.

Do not test from **another server B** and conclude the mapping expired: server B might be blocked by **endpoint-dependent filtering** while the mapping for server A remains intact. A reliable lifetime test should have the server send `PROBE` **from the exact IP and UDP source port** the client contacted when establishing the mapping.

### 3.2. Four Clocks That Can Run Simultaneously

| Timer / State | Managed By | What Happens on Expiry | Appropriate Observation |
| --- | --- | --- | --- |
| **UDP NAT mapping idle timeout** | NAT gateway, router, firewall, ISP CGNAT | External packets to old public tuple fail to reach client; new outbound packet from client may create new mapping | NAT session/mapping logs, WAN/LAN captures, external tuple change |
| **Firewall UDP flow/state timeout** | Stateful firewall or policy engine | Mapping may still exist yet inbound UDP is dropped | Firewall session/counters/logs, pre/post-firewall captures |
| **Application-side timeout** | Game, voice, DNS client, RPC protocol, service | Client/server stops waiting or discards session even if NAT remains valid | Application logs, request IDs, config timers |
| **QUIC idle timeout** | Both QUIC endpoints per transport parameters | QUIC closes connection after no acknowledged activity within protocol limit | QUIC logs/qlog, handshake results, and idle timer |

**There is no single universal UDP timeout value** across all NATs. Many Linux conntrack setups have UDP timeout parameters ranging from tens of seconds to a few minutes, yet exact values **depend on kernel, configuration, flow state, and vendor**. CGNAT, enterprise appliances, firewalls, and carrier gateways may apply policies per port, direction, load level, or endpoint. You must **read actual configs and measure on the real path** rather than assuming a number found on the Internet.

### 3.3. What Does “Idle” Mean?

A NAT may refresh a mapping on **outbound packets** from the client; some devices also refresh on **valid inbound** packets, while others refresh only on one direction or specific traffic types. Additionally, some devices enforce an **absolute maximum lifetime**, not just an idle timeout. Therefore:

- Record the **last packet traversing NAT** for the exact 4/5-tuple under test.
- Distinguish when **the client sent a packet** from when **the server received it**, because clocks differ.
- Never secretly send “heartbeats” or monitoring packets from the client during the **silence window**: they can refresh the mapping and invalidate the test.
- Never assume an ICMP ping to the server refreshes a UDP mapping: ping is a different protocol/flow.
- If inbound traffic also refreshes mappings, an initial `ACK`/`READY` packet from the server can **reset the idle timer**; measure from after the final initialization packet.

## 4. Recognition Signals Before Concluding NAT Expiration

| Symptom | Consistent With NAT Idle Timeout? | Competing Causes |
| --- | --- | --- |
| Client-initiated UDP receives replies; after silence, server cannot initiate traffic back; new client packet restores traffic | **Yes**, especially when inbound depends on old mapping | Firewall inbound timeout, closed app socket, changed route/public IP |
| Server sends to old public IP:port, WAN NAT sees packet, LAN does not | **Plausible**, if state vanished | NAT filtering another peer, ACL, policy, another NAT handling it, wrong capture point |
| NAT/conntrack entry disappears just before server PROBE arrives | **Strong evidence** of state expiry on the measured device | Multi-layer NAT may exist; expiry at one layer doesn't prove all layers |
| External source port changes after client sends fresh UDP | Possible **NAT rebinding** | Multiple NATs, VPN path switch, CGNAT load balancing, or destination-dependent mapping |
| QUIC drops exactly when app closes idle session | Not necessarily | QUIC idle timeout or server app timeout shorter than NAT |
| Ping/HTTPS keep working while server-initiated UDP fails | Possible | ICMP/TCP are separate flows/policies; do not prove UDP state exists |
| Outbound UDP after 2 minutes still works | **Insufficient to prove** old mapping survived | New outbound packet re-created a mapping |

With UDP, sometimes the server does deliver packets yet **the client ignores them** because its socket no longer binds the old local port, or the app drops datagrams due to session/token mismatch. Therefore, verify **datagrams on the NIC**, **an open socket**, and **app logs confirming receipt**.

## 5. Measurement Topology and Capture Placement Principles

Suppose client `10.10.1.25` sits behind an organization-managed NAT, and the UDP test server sits on **a host with a real authorized public IP**. Here, `198.51.100.x` and `203.0.113.x` are **TEST-NET** placeholders—illustrative only, never use as live Internet targets.

~~~mermaid
flowchart LR
    C["(A) Client<br/>10.10.1.25:54000"] --> L["(B) NAT LAN side<br/>10.10.1.1"]
    L --> W["(C) NAT WAN side<br/>203.0.113.45:62000"]
    W --> S["(D) Test server<br/>198.51.100.20:41000"]
    S -. "Server-initiated PROBE after idle" .-> W
    W -. "Forwarded only if state/policy permits" .-> L
~~~

**Four observation points** (when authorized):

1. **Client socket/NIC (A):** did it actually send `INIT` and keep listening on the source port? Did it receive `PROBE` after silence?
2. **NAT LAN ingress (B):** did the client request reach NAT, and was the response forwarded back to LAN?
3. **NAT WAN egress/ingress (C):** what public IP/port was assigned, and did server `PROBE` reach NAT after the idle interval?
4. **Test server (D):** from which **public tuple** did the server receive `INIT`, and when did it emit `READY` and `PROBE` **from the same source IP:port**?

If there are **two NATs** (home router + ISP CGNAT, or VPC NAT + firewall), separate state at each hop. Reading conntrack only on the organization's router can miss shorter lifetimes on CGNAT or an upstream firewall beyond WAN.

### Fields to Record for Each Packet

| Field | Example | Why Needed |
| --- | --- | --- |
| Timestamp with timezone | `2026-12-08T09:00:00.250+07:00` | Correlate NAT, client, and server logs; spot clock skew |
| Source/destination IP:port | `10.10.1.25:54000 → server:41000` | Identify the flow; avoid mixing traffic from other sockets |
| UDP payload ID / nonce | `INIT-001`, `PROBE-001` | Match exact datagrams across captures since UDP lacks native sequence numbers |
| Public mapping | `203.0.113.45:62000` | Server must target the **observed external tuple** |
| Capture hop | client, NAT LAN/WAN, server | Separate packets entering NAT from packets exiting to LAN |
| Direction and event | INIT, READY, PROBE, DROP, EXPIRE | Identify which packet could refresh state |
| Idle window | 10, 30, 60, 120 seconds (example) | Measure how long before server-initiated packets fail |

Never rely on a single test at one interval. Background traffic, app keepalives, changing NAT policies, and packet loss can skew a single sample. **Repeat each interval** using independent test flows.

## 6. Inspecting NAT/Conntrack on Linux — Read-Only

If you manage a Linux gateway running **netfilter conntrack**, you can inspect UDP flow lifetimes and states. The commands below make no configuration changes; they require appropriate permissions and installed tools.

~~~bash
# Current UDP timeout parameters used by kernel, if kernel/module supports them
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream

# View current UDP conntrack entries
sudo conntrack -L -p udp -o extended

# Stream UDP flow events when device supports event delivery
sudo conntrack -E -p udp -o timestamp

# Global counters (read status, do not reset)
sudo conntrack -S
~~~

`nf_conntrack_udp_timeout` and `nf_conntrack_udp_timeout_stream` are common on many Linux systems. **Absence of those sysctls** does not automatically mean the device does not NAT: it may use another datapath, kernel, stateless firewall, or not load conntrack. Two sysctl values do not represent every NAT/CGNAT along the path.

An **illustrative, simplified** entry (actual formatting depends on conntrack version and NAT type):

~~~text
udp 17 25 src=10.10.1.25 dst=198.51.100.20 sport=54000 dport=41000 \
    src=198.51.100.20 dst=203.0.113.45 sport=41000 dport=62000 [ASSURED]
~~~

Reading left to right:

- `udp 17` is the UDP protocol (`IP protocol number 17`).
- `25` is typically **remaining timeout seconds** at snapshot time, not the fixed initial lifetime.
- The first tuple shows the **original direction** from internal client to destination.
- The second tuple shows the **reply direction** and may carry the NAT-translated external address/port.
- `[ASSURED]` in UDP conntrack typically indicates two-way traffic was seen and the flow may use a different timeout policy than `UNREPLIED`. **It does not mean** the NAT pinhole stays open forever or that UDP is “connected” like TCP.

### Reading UNREPLIED, ASSURED, and Remaining Lifetime Accurately

| Observation | What Can Be Stated | What Must Not Be Concluded |
| --- | --- | --- |
| `[UNREPLIED]` | This conntrack device has not observed a matching reply for the flow | Server sent nothing; reply may take another path or be filtered before conntrack |
| `[ASSURED]` | Device saw two-way traffic per conntrack logic | App socket still listens, other NATs still hold mappings, or QUIC session is alive |
| Remaining timeout counts down during idle | The entry on **that device** is approaching cleanup | The entire Internet path will fail at the exact instant it hits 0 |
| Timeout rises/refreshes | A refresh event matching conntrack occurred | Which exact packet refreshed it without capture/event correlation |
| Entry vanishes after silence | Evidence state was deleted on that device | Always “timer expired”; could be restart, flush, memory pressure, route/NAT policy change |

Note that `udp_timeout_stream` is just a **technical parameter name inside conntrack**; it does **not** turn UDP into a TCP stream. Effective timeouts may vary by state, timeout object/zone, offloading, or device policy.

**Tool limitations:** if NAT runs on a dedicated router, cloud NAT, ISP CGNAT, commercial appliance, eBPF/DPDK datapath, or another namespace, `conntrack` on the **client machine** will show none of its state. Collect evidence from the **actual NAT device** or provider telemetry/logs; never assume local Linux commands reflect the entire path.

### Inspecting Rules and Counters Without Changing Them

~~~bash
# Use only if the device actually manages NAT/firewall via nftables and inspection is authorized
sudo nft list ruleset

# Address/route chosen by kernel to server (run in exact namespace)
ip -4 route get 198.51.100.20
ip -br address
~~~

`198.51.100.20` is an **illustrative** address; replace it with the real test server IP for live `ip route get` checks. Rulesets can contain sensitive config details; extract only relevant parts and avoid pasting verbatim into public reports. Never run `conntrack -D`, flush tables, set `sysctl -w`, or restart NAT “to see if it clears the issue” on a live user-serving system.

## 7. Capturing Simultaneously on Both Sides of NAT

After confirming NIC/interface names and NAT placement, use narrow captures to separate **lost mapping** from **server not sending**.

~~~bash
# Client LAN: capture datagrams to/from server; adjust IP and interface for environment
sudo tcpdump -nni eth0 -tttt 'udp and host 198.51.100.20 and port 41000'

# NAT LAN ingress/egress: sees private tuple
sudo tcpdump -nni lan0 -tttt 'udp and host 10.10.1.25 and port 41000'

# NAT WAN: sees public tuple, client source already translated
sudo tcpdump -nni wan0 -tttt 'udp and host 198.51.100.20 and port 41000'
~~~

These IPs are only for **reading syntax**; do not capture the wrong device or out-of-scope traffic. Post-SNAT traffic may use a different source port than originally; for precision, capture the source/dest IPs and UDP port observed at the server, then narrow filters. Over IPv6/NAT64, VPN tunnels, or encapsulation, IPs at different hops may belong to different address families or be encrypted in intermediate segments.

| Server Sees | WAN NAT Sees | LAN NAT Sees | Client Sees | Hypothesis |
| --- | --- | --- | --- | --- |
| PROBE emitted | Nothing seen | Nothing seen | Nothing seen | Check server egress route, uplink, upstream NAT/ISP, and capture interface |
| PROBE emitted | UDP arrives at old public tuple | No UDP onto LAN | Nothing seen | Expired mapping or inbound filtering/ACL at NAT; need state/logs to separate |
| PROBE emitted | UDP on WAN | UDP on LAN to private tuple | Nothing at socket/app | Client firewall, bound port, namespace, or app dropped packet |
| PROBE emitted | UDP on WAN | UDP on LAN | PROBE at client socket | NAT forwarded properly; inspect how app handles session/token |
| No PROBE emitted | Nothing seen | Nothing seen | Nothing seen | Cannot blame NAT; server never sent it or log/capture is wrong |

**Methodology warning:** `tcpdump` on virtual interfaces, bridges, NAT hooks, or offloaded NICs may display different packet views; capturing at the wrong point/namespace creates false “gaps.” Timestamped NAT/firewall counters and logs raise confidence. A packet **missing on LAN** is strong evidence only once confirmed it **arrived on the right WAN** and LAN capture sat at the right hook.

## 8. Controlled Lab: Measuring When Server UDP Packets Stop Returning

This lab is designed to **run on test infrastructure you manage**:

- One **client behind NAT** to test.
- One **server with a real IPv4 address reachable from the client**, with UDP port `41000` permitted in the lab environment.
- Permission to read NAT state/logs or WAN/LAN captures when firmer conclusions are needed.
- Reasonably synchronized clocks on both hosts; no other app using the lab UDP port.

**Do not run on production systems** without approval: even light lab traffic can trip firewall policies or monitoring alerts. The code below uses only the **Python standard library** to simulate a single UDP exchange, generates no keepalives, and alters no NAT settings.

### 8.1. Server: Remember the External Tuple and Actively Send PROBE After Silence

On the **external test server**, save the following as `udp_nat_server.py` in a separate test directory (unrelated to lesson files):

~~~python
import socket
import sys
import time

if len(sys.argv) != 2:
    raise SystemExit("Usage: python3 udp_nat_server.py <idle_seconds>")

idle_seconds = float(sys.argv[1])
if idle_seconds <= 0 or idle_seconds > 600:
    raise SystemExit("Use 0 < idle_seconds <= 600 in this lab")

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("0.0.0.0", 41000))
    print("listening UDP/41000; wait for one INIT", flush=True)
    packet, external_tuple = sock.recvfrom(2048)
    if packet != b"INIT":
        raise SystemExit("unexpected INIT payload")
    print("INIT from NAT-facing tuple:", external_tuple, flush=True)

    # READY is the final initialization packet; afterwards the server neither
    # receives nor uses client traffic to refresh NAT during the idle window.
    sock.sendto(b"READY", external_tuple)
    print("READY sent; silence starts", time.time(), flush=True)
    time.sleep(idle_seconds)

    # Actively send to the old tuple FROM THE EXACT SAME UDP socket/IP/source port.
    sent = sock.sendto(b"PROBE", external_tuple)
    print("PROBE sent", time.time(), "bytes:", sent, flush=True)
~~~

The server accepts a single test run and exits; restart it for each new wait duration. A successful `sendto` **only means the server OS accepted the datagram to send**, not that the client received it; use captures/logs at observation points.

**If the server has multiple NICs/IPs or sits behind cloud NAT:** `bind(("0.0.0.0", 41000))` opens the socket on local IPv4 addresses yet **does not guarantee** the kernel selects the same source IP for every outbound packet. Confirm `READY` and `PROBE` actually exit from **the exact IP:41000** the client sent `INIT` to; if needed, bind to a specific local IP and verify post-NAT addresses with packet captures. If peer/source IP differs, the test can fail due to inbound filtering rather than mapping expiry.

### 8.2. Client: Keep Receive Socket Open, Stay Completely Silent After READY

On the **client behind NAT**, save as `udp_nat_client.py`:

~~~python
import socket
import sys
import time

if len(sys.argv) != 3:
    raise SystemExit("Usage: python3 udp_nat_client.py <server_ipv4> <idle_seconds>")

server_ip = sys.argv[1]
idle_seconds = float(sys.argv[2])
if idle_seconds <= 0 or idle_seconds > 600:
    raise SystemExit("Use 0 < idle_seconds <= 600 in this lab")

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("0.0.0.0", 0))  # Fresh source port for each run
    sock.settimeout(5)
    print("client local UDP tuple:", sock.getsockname(), flush=True)
    sock.sendto(b"INIT", (server_ip, 41000))

    ready, peer = sock.recvfrom(2048)
    if ready != b"READY" or peer != (server_ip, 41000):
        raise SystemExit("READY mismatch; abort experiment")
    print("READY received:", time.time(), flush=True)

    # Send NO MORE packets; keep the exact socket open, just wait.
    sock.settimeout(idle_seconds + 10)
    try:
        message, peer = sock.recvfrom(2048)
        print("received:", message, "from:", peer, "at:", time.time(), flush=True)
    except socket.timeout:
        print("PROBE not observed before timeout", flush=True)
~~~

Run commands (from two separate terminals/hosts), **replacing `<ACTUAL_SERVER_IP>` with the real public IPv4 of your managed test server**:

~~~bash
# Server terminal: each run awaits one INIT then sends PROBE after 30 seconds
python3 udp_nat_server.py 30

# Client terminal: start right after server is listening
python3 udp_nat_client.py <ACTUAL_SERVER_IP> 30
~~~

After the client receives `READY`, **the client sends no further packets**; the server uses **the same socket/port 41000** to send `PROBE` after the delay. The client keeps the old source-port socket open throughout the test; if it closes due to timeout or a network namespace change, you cannot isolate NAT mapping expiry.

**Important lab limitation:** if production QUIC/apps use UDP/443 or a dedicated port, NAT/firewall policy for port `41000` may **differ**. This lab measures **this specific lab flow**; do not extrapolate its lifetime to all organizational traffic. If no NAT sits in the path (client has a direct public IP), the lab measures firewall/routing rather than NAT mapping.

### 8.3. Repeat and Narrow the Expiration Range

For **each run**: restart the server, use a **fresh client socket/source port**, keep the same server IP/port, verify `INIT` and `READY` succeed, then measure `PROBE`. Example **simulated results**:

| Idle After READY | Server Actually Sent PROBE? | Client Received PROBE? | NAT Observation | Interpretation |
| ---: | --- | --- | --- | --- |
| 10 seconds | Yes | Yes | Entry present | Mapping/policy allowed the 10-second run |
| 20 seconds | Yes | Yes | Entry present | Passed the 20-second run |
| 40 seconds | Yes | No | Entry vanished before PROBE | Consistent with mapping purged within **20–40 seconds** at measured NAT |
| 60 seconds | Yes | No | Entry absent | Consistent, though check WAN packets and repeat |

These are **simulated numbers**, not universal NAT defaults. To narrow the threshold, test 25, 30, and 35 seconds and **repeat at least several trials** per step. If random packet loss happens at 20 seconds, a single failure at 40 seconds does not pin down the timeout. Evidence is stronger when NAT logs show expiry/deletion and `PROBE` **reaches WAN yet fails to exit to LAN**.

If `PROBE` always arrives after 120 seconds, conclude only that **mapping/filter state for this flow and conditions survived at least the tested interval**; you have no proof of maximum lifetime. If `PROBE` fails at 10 seconds yet passes at 60 seconds on repeats, suspect **packet loss, peer/source port mismatch, firewall policy, or shifting test conditions** rather than forcing a fixed timeout number.

### 8.4. Why “Resend From Client and Wait for Reply” Misses the Goal

~~~text
Wrong for measuring idle lifetime:
  Client INIT → silence 60s → Client sends DATA → Server replies DATA
                                      ^
                                      May create/refresh NAT mapping before reply.

Right direction to test the old mapping:
  Client INIT → Server READY → silence 60s → Server actively PROBEs old public tuple
                                          ^
                                          No client outbound packet refreshes the mapping.
~~~

Without TCP's ACK or SYN, you need **nonces/payload IDs**, captures, or app logs to verify receipt of the right packet. The lab uses fixed `READY`/`PROBE` for simplicity; in multi-client setups attach unique IDs while avoiding sensitive identifying data.

## 9. Analyzing NAT Rebinding and External Port Changes

**NAT rebinding** in practice means the external IP/port bound to an endpoint/flow changes (for instance, after an old mapping expires and is recreated, a network switch, or a route change). Suppose the client retains internal IP/port `10.10.1.25:54000`, yet after an idle period:

~~~text
Initial:
  10.10.1.25:54000 → 203.0.113.45:62000 → server:41000

After idle, client sends a new packet:
  10.10.1.25:54000 → 203.0.113.45:62118 → server:41000
~~~

The server might keep sending data to **`203.0.113.45:62000`**, so the client receives nothing even after actively sending from the new `:62118` tuple. To prove this, confirm the external tuple in the **server capture** alongside old/new NAT states; do not run `ip route get` on the client to check external ports—routing never displays NAT mappings.

Many devices tend to **reuse** the same external port when recreating a mapping if it remains free. Thus **mapping expiration does not guarantee the port changes**. Conversely, a port change is not always due to idle: destination-dependent NAT, port collisions, network handovers, or load balancers can also shift tuples.

### Multi-Layer NAT and CGNAT

A common topology:

~~~mermaid
flowchart LR
    C["Application<br/>10.10.1.25:54000"] --> H["LAN NAT Router<br/>192.168.1.1"]
    H --> W["WAN router / CGNAT pool<br/>100.64.0.0/10"]
    W --> P["Real public IP:port<br/>assigned by ISP NAT"]
    P --> S["Internet UDP Server"]
~~~

`100.64.0.0/10` is Shared Address Space commonly used in CGNAT, **not** a directly routable public IPv4 range. If the LAN NAT holds mappings for 120 seconds while upstream CGNAT purges after 30 seconds, inbound fails after 30 seconds. You need ISP device logs/captures or external tests to isolate which layer expires; never automatically blame the NAT nearest the client.

**Hairpin tests do not replace external tests:** when a LAN host reaches its own network's public IP, NAT hairpinning may follow different paths/rules than Internet traffic. To measure true inbound behavior, the test server must sit **outside** the NAT under test.

## 10. QUIC Over UDP: Mapping Timeouts, Keepalives, and Migration

QUIC uses UDP as its underlying transport yet adds **connection IDs, flow control, loss detection, and TLS 1.3 security**. Consequently, losing UDP return traffic after idle affects QUIC, yet **you cannot equate** conntrack timeout with QUIC state:

| Aspect | Plain UDP | QUIC Over UDP |
| --- | --- | --- |
| Application transaction identity | Custom app ID/session | Protocol QUIC connection IDs and packet numbers |
| What NAT sees | Source/dest IPs, UDP ports, and state; usually unaware of QUIC CIDs | Still primarily sees UDP tuples and traffic; does not automatically track CIDs |
| If NAT creates a new mapping | App server may keep sending to old tuple | QUIC may handle **NAT rebinding/connection migration** if both endpoints and policies allow |
| Staying alive | Custom app heartbeat/keepalive | QUIC PING or qualifying data can generate traffic, depending on implementation config |
| Protocol idle timer | App-specific | Negotiated `max_idle_timeout` between endpoints; distinct from NAT lifetime |

QUIC can recognize a connection across certain IP/port changes using **connection IDs**, paired with **path validation** when a new path appears (`PATH_CHALLENGE`/`PATH_RESPONSE`, depending on scenario and implementation). **Never assume** every QUIC app seamlessly recovers from NAT rebinding: migration may be disabled, CIDs may mismatch, network policy may block it, or the new path may fail validation.

### Determining Which Clock Expires First

Suppose **the following numbers are illustrative only**:

- NAT UDP idle timeout: 40 seconds.
- Effective QUIC idle timeout: 90 seconds.
- Application sends requests only every 120 seconds.

With no traffic between requests, the NAT mapping can expire around 40 seconds **before** the QUIC connection is considered idle-expired. Server-initiated pushes fail to traverse the old tuple. However, if **the client actively sends again**, NAT may create a new mapping; QUIC may try validating the new path and continue, or establish a new connection, depending on endpoints.

Flip the example:

- NAT idle timeout: 120 seconds.
- QUIC idle timeout: 30 seconds.
- Client sends again after 60 seconds.

Here QUIC may have already closed the connection at 30 seconds **even though the NAT mapping had not expired**. Raising NAT timeouts will not solve a protocol timeout; inspect QUIC/transport parameter logs, application state, and re-handshake results.

### Keepalives: Understanding Benefits and Risks

Some applications preserve UDP mappings using **keepalive/heartbeat packets** before NAT idles out. With QUIC, implementations may send PINGs or qualifying data to prevent idle expiry; however, **never assume QUIC automatically sends periodic keepalives**. Check the library/app in use, negotiated idle timeouts, and network policies.

Before proposing keepalives:

1. **Measure the actual lifetime** for the matching flow and path; never pick an interval from guessed timeouts.
2. Identify **which traffic direction refreshes the mapping**. Server-only heartbeats may fail to refresh state on some NATs.
3. Check **ISP/cloud NAT/firewall policies**, QUIC idle timers, and session state; keepalives cannot fix an app-closed connection.
4. Assess scale impact: hundreds of thousands of clients × frequent keepalives spike **packet rates, cloud/NAT costs, battery drain, and log volume**.
5. Apply settings under change approval, monitoring loss/timeouts and rollback criteria; never set infinite timeouts or open inbound UDP to all IPs merely to prevent idle expiry.

## 11. Evidence-Based Troubleshooting Matrix

### A. Voice/Call Stream Loses Receive Direction After 45 Seconds of Silence

**Symptom:** client sends initial UDP and hears audio; after a pause without voice packets, server transmits again yet client hears nothing. Sending a new client packet restores audio.

**Data to gather:** which external tuple the server knows, whether the NAT entry still exists or expired, whether WAN sees inbound packets after 45 seconds, whether LAN sees them, and whether the client socket still binds the same port.

**Provisional conclusion:** possible NAT/UDP state expiration, though firewall or client stopping receive isn't ruled out. **Test:** server-initiated `PROBE` after 10/20/40/60s idle from the same socket with two-sided captures; correlate conntrack expire/drop events.

### B. Ping and HTTPS Work, UDP/41000 Does Not

**Symptom:** gateway ping works and HTTPS to the same server succeeds, yet server UDP replies never reach the client.

**Interpretation:** ICMP and TCP follow different state/policies from UDP. **Test:** test UDP/41000 directly, check server source port and NAT inbound filtering; never cite ping to prove a UDP port works. If TCP/HTTPS traverses a proxy, they may not even share the same path.

### C. Conntrack Entry Exists, Yet Client Does Not Receive PROBE

**Symptom:** on Linux NAT, `conntrack -L -p udp` still lists the flow, server sent `PROBE`, and WAN sees the packet.

**Competing hypotheses:** NAT mapping exists yet firewall filter drops it, entry belongs to another zone/interface, return tuple mismatches IP/port, post-DNAT routing is wrong, or client firewall/socket closed. **Test:** check LAN packets post-NAT, rule/drop counters, exact NAT mapping tuple, and client capture. “Entry exists” **is insufficient** to confirm data was forwarded.

### D. Client's Public Source Port Changes After Idle

**Symptom:** server initially sees `:62000`, then sees `:62118` when the client sends actively after silence.

**Interpretation:** an external tuple change occurred, consistent with **NAT rebinding**. **Unproven:** whether the 30-second timer specifically caused it, or which NAT device swapped ports. **Test:** NAT state/event logs, timestamp of last packet, multi-NAT topology, and repeat runs without WAN/VPN changes.

### E. QUIC Closes Self After 30 Seconds While NAT Holds State 90 Seconds

**Symptom:** QUIC logs record idle timeout; NAT conntrack still shows the mapping up until the app closes.

**Interpretation:** closer to **QUIC/application idle policy**. **Test:** check negotiated `max_idle_timeout`, keepalive settings, and qlog; do not blame NAT mappings simply because transport runs on UDP.

### F. Some Flows Fail at 10 Seconds, Others Succeed After 90 Seconds

**Symptom:** lifetime tests yield no consistent threshold.

**Hypotheses:** per-destination/source port policies, packet loss, NAT session eviction under full tables, upstream NAT shifts, endpoint-dependent filtering, or tests not truly idle. **Test:** keep peer and port fixed, fresh socket per run, measure background traffic, NAT zone, CPU/session load, WAN/LAN captures, and sample distributions.

## 12. Investigation and Reporting Workflow

~~~mermaid
flowchart TD
    A["UDP/QUIC loses inbound direction after idle"] --> B["Lock down client/server IP:port, NAT path, timestamps"]
    B --> C["Initialize UDP flow, record external mapping"]
    C --> D["Wait in true silence, no client keepalives"]
    D --> E["Server PROBE from exact source IP:port to old external tuple"]
    E --> F{"Client receives PROBE?"}
    F -->|"Yes"| G["Mapping/filter state usable for tested interval"]
    F -->|"No"| H["Inspect WAN → LAN packets and NAT/firewall state"]
    H --> I{"Did PROBE reach WAN yet not exit LAN?"}
    I -->|"Yes"| J["Check mapping expired, endpoint filtering, and DROP policy"]
    I -->|"No"| K["Check server actually sent, routing/ISP/capture point"]
    G --> L["Repeat at other idle steps, log distribution"]
    J --> L
    K --> L
    L --> M["Correlate QUIC/app timeouts, propose remediation test"]
~~~

### Practical Checklist

1. **Isolate source and destination:** confirm source IP/port, server IP/port, UDP direction, network namespace/VRF, public IP, and number of NATs in path.
2. **Separate fault layers:** app UDP send/receive, NAT mapping, firewall state, QUIC/app idle timeout, server rate limits, and network changes.
3. **Save baseline:** IP/routes, socket state, external mapped tuple, and last traffic timestamp in each direction.
4. **Verify baseline exchange:** `INIT` and `READY` succeed, same peer, same port; log payload IDs and timestamps.
5. **Enforce controlled silence:** no outbound client/heartbeat/probe traffic; ensure socket stays open; server transmits to old external tuple after idle mark.
6. **Capture packets/logs at boundaries:** server egress, NAT WAN, NAT LAN, client ingress; read conntrack/counters at matching timestamps.
7. **Repeat to bracket range:** vary idle times, repeat with fresh flows, compare failure rates and state expiry rather than concluding from one sample.
8. **Cross-check QUIC if used:** negotiated idle timeout, qlog, NAT rebinding/path validation, actual keepalives, and server reachability.
9. **Record conclusion:** state last hop seeing the packet, first hop missing it, plausible causes, and verification plan; alter NAT/firewall only after impact assessment.

### Incident Report Template

~~~text
ISO 8601 timestamp + timezone; clock sync state:
Application / protocol: custom UDP / DNS / VoIP / QUIC:
Source: host/container, internal IP:port, interface/VRF/VPN:
External target: IP:port; actual app/server name:
NAT/firewall topology and egress public IP:
External mapping observed at server: IP:port:
NAT mapping/filter policy or conntrack state:
Last packet before idle: direction, timestamp, payload ID:
Tested idle intervals, trial count, and fresh source port per run:
Server PROBE: source IP:port, external destination, timestamp:
PROBE on WAN? on LAN? received at client socket?:
NAT timeout/state logs, firewall counters/drops, conntrack events:
QUIC/app timeouts or keepalives (if any):
Per-trial outcomes / pass-fail counts:
Last point seeing packet, first point missing it:
Hypotheses, competing causes, confirmation tests:
Proposed fix, impact on flow count, and rollback criteria:
~~~

### Example Evidence-Defensible Conclusion

> **Observation:** In the lab environment, 5/5 `PROBE` trials after 15 seconds forwarded from NAT WAN to LAN; 0/5 trials after 50 seconds reached LAN. On the 50-second runs, server captures confirm `PROBE` departed from the exact UDP/41000 to the old public tuple; NAT WAN received it, yet the corresponding conntrack entry was gone and LAN saw no packet. The client socket remained bound to the old source port and emitted no keepalives.
>
> **Provisional conclusion:** Data **strongly aligns with the NAT mapping/state on the measured gateway expiring before 50 seconds of idle**, while surviving at 15 seconds. The exact threshold is not yet pinned down. If upstream ISP CGNAT exists, investigate that layer separately and verify packets reached the right gateway.
>
> **Next steps:** repeat at 20, 30, and 40 seconds; cross-check conntrack expire logs, filtering rules, and background traffic. Once actual policy is confirmed, test controlled keepalives or suitable app fixes and monitor real UDP/QUIC outcomes.

## 13. Self-Check Exercises

**Question 1.** Client sends UDP at second 0, stays silent for 60 seconds, then sends UDP at second 60 and receives a reply. Can you conclude the NAT mapping survived a full 60 seconds?

*Answer:* No. Outbound UDP at second 60 may create or refresh a mapping. To measure the old mapping, keep the client silent and have the server send to the **old external tuple**.

**Question 2.** Server A previously received UDP from the client, yet Server B sending to the exact same public IP:port fails. Has the mapping expired?

*Answer:* Not necessarily. NAT inbound filtering may restrict peers by IP/port. Lifetime tests must use Server A with the **exact source tuple**.

**Question 3.** `conntrack` shows a UDP flow marked `[ASSURED]`. Can you treat it like an established TCP connection?

*Answer:* No. `[ASSURED]` is a status/flag in UDP flow tracking indicating valid two-way traffic was seen; UDP has no TCP handshake and the entry still times out.

**Question 4.** `PROBE` appears at NAT WAN yet not at LAN, and the conntrack state just vanished. What can you say for certain and what remains uncertain?

*Answer:* `PROBE` reached NAT on WAN, was not seen post-NAT on LAN, and the device's state disappeared during that window. You need timeout logs, filter/drop logs, and capture-point verification to state definitively why the packet didn't exit to LAN.

**Question 5.** A QUIC connection closes due to an effective `max_idle_timeout` of 20 seconds, while NAT keeps UDP state for 90 seconds. Does raising NAT timeout to 180 seconds fix QUIC idle drops?

*Answer:* No, if QUIC already closed first due to protocol idle timeout. Inspect transport parameters, the application, and keepalive/path policies instead of simply raising NAT timers.

**Question 6.** Does mapping expiration force the external source port to change when the client sends again?

*Answer:* No. NAT may reassign the same port. A port change is an observable sign of rebinding, **not a necessary condition** of expiration.

**Question 7.** Two identical flows exist, one traversing CGNAT and one not. Does the same `nf_conntrack_udp_timeout` on the LAN router prove end-to-end lifetimes match?

*Answer:* No. Upstream NATs have independent policies/states; whichever device has the **shorter timeout or stricter filter** can govern inbound behavior.

**Question 8.** Why must you keep the client's UDP socket open and have the server send from the exact same IP/port when testing timeout?

*Answer:* Closing the socket prevents the client from receiving packets even if NAT keeps the mapping; changing the server source can trigger endpoint-dependent filtering. Either change prevents isolating mapping lifetime.

**Question 9.** A post-idle server `PROBE` fails to reach the client, yet `tcpdump` on the server shows `sendto` was called. Is that enough proof of a NAT fault?

*Answer:* No. Confirm `PROBE` **actually left the server**, reached **NAT WAN**, passed/failed **NAT LAN**, and check mapping/filter state at the right hop; server app logs alone cannot pinpoint where packets dropped.

## Key Takeaways

**UDP NAT mapping lifetime must be tested with inbound traffic sent from outside after an idle period**, not by having the client transmit a new packet after waiting. Keep **the same server IP:port, the same observed public tuple**, keep the client socket **open without emitting keepalives**, and place captures on **NAT WAN/LAN** alongside conntrack/firewall logs. If inbound UDP stops returning, distinguish **mapping expired**, **filter state/peer policy**, **closed socket/app**, and **upstream path** before concluding.

For QUIC, also cross-check **transport idle timeouts, NAT rebinding, and path validation/keepalive mechanisms**. Sound diagnostic thinking: **identify flow → measure idle duration and packets per direction → correlate NAT state with captures → repeat under control → link app/QUIC logs → change config only after root cause is proven**.
