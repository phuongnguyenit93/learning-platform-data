# Designing a Lab Environment and Two-Endpoint Diagram

## Learning Objectives

After this lesson, you will be able to:

- Design an isolated TCP/UDP lab with two endpoints that have clear addresses and roles.
- Choose between loopback, network namespaces, virtual machines, and physical devices based on your testing goals.
- Map out the path, IP addresses, subnets, interfaces, ports, and capture points at both ends.
- Verify basic connectivity before measuring TCP throughput, UDP packet rate, loss, and latency.
- Collect simultaneous packet captures at the sender and receiver to correlate the same flow.
- Inject controlled delay, jitter, and packet loss in the lab using network emulation.
- Distinguish lab results from behavior on the Internet or production infrastructure.
- Record configurations, commands, timestamps, metrics, and conditions so experiments can be reproduced.

## 1. What Is a Two-Endpoint Lab Used to Test?

A basic transport lab has two endpoints:

- **Sender/client:** initiates a connection or transmits datagrams, sending data according to a defined scenario.
- **Receiver/server:** listens, receives data, and records bytes, packets, timestamps, or application results.

The two ends can be two processes on the same machine, two network namespaces, two virtual machines, or two physical machines. Choose the deployment model based on the question you need to answer. If you only need to test framing or socket APIs, loopback is usually sufficient. If you need to observe routing, interfaces, and two-ended captures, use namespaces or VMs. If you need to evaluate NICs, offloading, or hardware performance, you must use physical devices and control the actual transmission path.

The lab should be isolated from the production network. Test configurations such as packet loss, rate limits, or MTU changes can disrupt traffic if applied to the wrong interface. Use dedicated addresses, interfaces, and namespaces for the lab; double-check the target before running commands that modify networking.

~~~mermaid
flowchart LR
    A[Endpoint A<br/>Client / Sender] <-->|TCP or UDP<br/>Lab link| B[Endpoint B<br/>Server / Receiver]
    A --> CA[Capture A]
    B --> CB[Capture B]
    CA --> O[Correlate packets and metrics]
    CB --> O
~~~

The goal is not merely to make `connect()` or `ping` succeed. A good lab lets you determine which packets were sent, which packets were received, whether application data matches, and how changing network conditions affect TCP/UDP.

## 2. Choosing the Right Lab Model

| Model | Diagram | Suitable When | Limitations |
|---|---|---|---|
| Loopback | Client and server on `127.0.0.1` or `::1` | Testing socket APIs, framing, parsers, and application logic | Does not simulate physical NICs, routers, or links between two hosts. |
| Two network namespaces | Two logical network stacks on the same Linux host, connected via veth | Testing IP, routes, firewalls, TCP/UDP, and two-sided captures | Shares the host kernel and hardware; does not fully represent two independent machines. |
| Two VMs | Client VM ↔ virtual switch ↔ Server VM | Testing separate OSes, firewalls, routes, and service configurations | Virtualization, the hypervisor, and the host can affect performance. |
| Two physical machines | Machine A ↔ switch/router ↔ Machine B | Testing NICs, drivers, offloading, cabling, and real network hardware | Requires managing physical devices, switch ports, and carries risk of affecting existing networks. |
| Lab with router/middlebox | Client ↔ Router/NAT/Firewall ↔ Server | Testing routing, NAT, ACLs, MTU, and stateful inspection | Requires additional configuration, capture points, and device state management. |

Choose the smallest model that still reproduces the phenomenon. There is no need to set up a router if you are only testing `read()`/`write()`; however, loopback cannot prove that a firewall between two hosts permits traffic.

## 3. Logical Diagram and Addressing Plan

Before creating the lab, explicitly document all components:

| Component | Lab Example | Role |
|---|---|---|
| Client namespace | `ns-client` | Generates TCP/UDP traffic. |
| Server namespace | `ns-server` | Receives and responds to traffic. |
| Client interface | `veth-c` | Sender-side interface. |
| Server interface | `veth-s` | Receiver-side interface. |
| Client IP | `192.0.2.10/24` | Client source address. |
| Server IP | `192.0.2.20/24` | Client destination address. |
| TCP test port | `5201` | iperf3 TCP test port. |
| UDP test port | `5201` | iperf3 UDP test port. |

The `192.0.2.0/24` addresses belong to the range reserved for documentation and examples. In a private lab, you can use another RFC 1918 private range as long as it does not conflict with existing routes. Do not use this documentation address range as an Internet server address.

~~~mermaid
flowchart LR
    subgraph C[Network namespace: ns-client]
        C1[Client process]
        C2[veth-c<br/>192.0.2.10/24]
        C1 --> C2
    end
    subgraph S[Network namespace: ns-server]
        S2[veth-s<br/>192.0.2.20/24]
        S1[Server process]
        S2 --> S1
    end
    C2 <-->|Virtual Ethernet pair| S2
~~~

The two veth interfaces are directly connected, so the two addresses in the same subnet can communicate without a default gateway. If the goal is to test routing between two subnets, add a router namespace or a VM with interfaces on both networks; do not add a fake gateway to a direct-link diagram.

## 4. Creating a Two-Endpoint Lab Using Linux Network Namespaces

Network namespaces provide separate network stacks on the same Linux kernel. Each namespace has its own interfaces, addresses, routes, sockets, and firewall tables. A `veth` pair acts like a virtual Ethernet cable connecting two namespaces.

The following commands create a new lab with dedicated namespace and interface names. Run them in a Linux test environment with administrative privileges:

~~~bash
sudo ip netns add ns-client
sudo ip netns add ns-server

sudo ip link add veth-c type veth peer name veth-s
sudo ip link set veth-c netns ns-client
sudo ip link set veth-s netns ns-server

sudo ip -n ns-client link set lo up
sudo ip -n ns-server link set lo up

sudo ip -n ns-client addr add 192.0.2.10/24 dev veth-c
sudo ip -n ns-server addr add 192.0.2.20/24 dev veth-s

sudo ip -n ns-client link set veth-c up
sudo ip -n ns-server link set veth-s up
~~~

Verify the configuration:

~~~bash
sudo ip -n ns-client addr show
sudo ip -n ns-server addr show
sudo ip -n ns-client route show
sudo ip -n ns-server route show
sudo ip netns exec ns-client ip route get 192.0.2.20
~~~

From the client, verify IP reachability:

~~~bash
sudo ip netns exec ns-client ping -c 4 192.0.2.20
~~~

If ping fails, check interface state, addresses, prefix, firewall, and routes before running TCP/UDP benchmarks. ICMP may be blocked separately; a failed ping does not by itself prove that TCP/UDP will also fail. In this direct-link lab, the route to `192.0.2.20` must go through `veth-c`.

### Cleaning Up the Lab When Done

When processes and captures are no longer needed, delete both namespaces:

~~~bash
sudo ip netns del ns-client
sudo ip netns del ns-server
~~~

The veth interfaces inside the namespaces will be released along with the namespaces. Only run cleanup commands with the exact lab namespace names; do not delete namespaces or interfaces serving other workloads.

## 5. Testing TCP and UDP with iperf3

`iperf3` generates traffic to measure TCP or UDP throughput between two endpoints. It is useful for testing the transmission path independently of a specific application's logic.

Start the iperf3 server in the first terminal:

~~~bash
sudo ip netns exec ns-server iperf3 -s -B 192.0.2.20 -p 5201
~~~

In the second terminal, run TCP from the client:

~~~bash
sudo ip netns exec ns-client iperf3 -c 192.0.2.20 -p 5201 -t 10
~~~

Test multiple parallel TCP streams:

~~~bash
sudo ip netns exec ns-client iperf3 -c 192.0.2.20 -p 5201 -t 10 -P 4
~~~

Test UDP with a target bitrate and a 1,200-byte datagram payload:

~~~bash
sudo ip netns exec ns-client iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -l 1200 -t 10
~~~

For UDP, the iperf3 server and client must use the same port; the iperf3 server can accept UDP tests on the running listener. Check both client and server output to inspect bitrate, jitter, and datagram loss. `-b 5M` is an illustrative target bitrate, not a suitable value for every link. If the server only runs one test session at a time, run each test sequentially so outputs do not mix.

iperf3 measures the capacity of the path and sockets under lab conditions. It does not directly measure business-logic latency, framing correctness of a custom protocol, or internal application processing time. With UDP, setting a send bitrate higher than the receiver's capacity can cause loss; that is a measurement result to interpret, not necessarily an iperf3 error.

## 6. Testing with Socket Tools and Sample Applications

After confirming the basic link, use a simple tool to verify ports and data flow direction:

- `nc`/`ncat` can open a TCP listener or send data to a TCP endpoint.
- `socat` can connect a socket to a terminal, file, or process to observe bytes.
- A small client/server program can test framing, encoding, timeouts, and EOF handling.
- For UDP, the tool must send and receive individual datagrams; calling `connect()` on a UDP socket does not perform a TCP-style handshake.

Example of a simple TCP listener using netcat (syntax may vary across netcat implementations):

~~~bash
# Server namespace, first terminal
sudo ip netns exec ns-server nc -l 5202

# Client namespace, second terminal
sudo ip netns exec ns-client nc 192.0.2.20 5202
~~~

Type a line on the client to see the bytes appear on the server. Some netcat versions use `nc -l -p 5202` instead of `nc -l 5202`; check `nc -h` for your installed version. This example tests a simple TCP stream, not a complex application protocol.

For UDP, listener/sender syntax differs across netcat implementations. If using this tool, verify UDP mode and port binding behavior beforehand. iperf3 or a small UDP program can produce more clearly reproducible results.

## 7. Simultaneous Capture at Sender and Receiver

To know whether packets leave the client and arrive at the server, capture on both interfaces during the same test run.

Start capture on the client side:

~~~bash
sudo ip netns exec ns-client tcpdump -i veth-c -nn -s 0 \
  'host 192.0.2.20' -w client.pcap
~~~

Start capture on the server side in another terminal:

~~~bash
sudo ip netns exec ns-server tcpdump -i veth-s -nn -s 0 \
  'host 192.0.2.10' -w server.pcap
~~~

Then run a TCP or UDP test. Stop both captures with `Ctrl+C` and save tcpdump's final summary statistics, especially the number of packets dropped by the kernel. The capture filter `host` keeps both TCP and UDP between the two endpoints; if you only want one protocol, add `tcp` or `udp` to the filter.

Questions to answer:

1. Does the sender capture show packets leaving the interface?
2. Does the receiver capture show the same packets?
3. For TCP, do sequence/ACK numbers advance and are there retransmissions?
4. For UDP, is there a discrepancy between sent and received datagram counts?
5. Were any packets truncated due to snap length or capture drops?
6. Do both captures use the same timestamp basis and the correct interfaces?

In a namespace lab on the same host, both captures share the host clock, making timestamp correlation straightforward. When the two endpoints are on separate machines, synchronize time via NTP/PTP or measure RTT from one end; do not subtract wall-clock timestamps between two machines without knowing the clock offset.

## 8. Adding Controlled Delay, Jitter, and Packet Loss

Linux `tc netem` can emulate certain link characteristics on an egress interface. Because veth is only a lab link, you can attach a qdisc to a namespace interface to create test conditions without touching production NICs.

Example adding 50 ms delay with 10 ms variation and 1% random loss in the client → server direction:

~~~bash
sudo ip netns exec ns-client tc qdisc replace dev veth-c root netem \
  delay 50ms 10ms loss 1%
~~~

The qdisc on `veth-c` affects outbound traffic from the client. To emulate similar conditions in the server → client direction, add a qdisc on `veth-s`:

~~~bash
sudo ip netns exec ns-server tc qdisc replace dev veth-s root netem \
  delay 50ms 10ms loss 1%
~~~

Reordering tests can use a separate configuration, for example:

~~~bash
sudo ip netns exec ns-client tc qdisc replace dev veth-c root netem \
  delay 20ms reorder 10% 50%
~~~

Do not combine too many parameters on the first run. Add one factor at a time, run a baseline first, and then repeat with a single change so you know which factor caused the result to differ. `netem` simulates configured probabilities and queues; it does not fully replicate the behavior of the Internet, radio links, or hardware routers.

Remove the qdiscs after testing:

~~~bash
sudo ip netns exec ns-client tc qdisc del dev veth-c root
sudo ip netns exec ns-server tc qdisc del dev veth-s root
~~~

If a qdisc does not exist, the delete command may return an error. Check with `tc qdisc show dev veth-c` or `tc qdisc show dev veth-s`. Always remove impairments before running a final baseline.

## 9. Testing MTU and Packet Size

MTU is the maximum IP packet size an interface can transmit over a link without IP-layer fragmentation. Tunnels and encapsulation can reduce the effective MTU. TCP handshakes typically use small packets, so they may succeed even when large payloads fail due to MTU/PMTUD.

In the lab, you can reduce the MTU at both ends to observe the impact:

~~~bash
sudo ip -n ns-client link set dev veth-c mtu 1400
sudo ip -n ns-server link set dev veth-s mtu 1400
~~~

Verify MTU:

~~~bash
sudo ip -n ns-client link show veth-c
sudo ip -n ns-server link show veth-s
~~~

With IPv4, test unfragmented ping using an appropriate ICMP payload. For example, an MTU of 1400 requires a 1372-byte payload because a standard IPv4 header is 20 bytes and an ICMP header is 8 bytes when there are no IP options:

~~~bash
sudo ip netns exec ns-client ping -M do -s 1372 -c 3 192.0.2.20
~~~

This is a simple IPv4 lab test. IPv6 does not use the DF flag in this manner; tools and payload limits differ. A successful ping does not prove every TCP/UDP payload will work, but a failing ping with an MTU error can help identify packet size limits.

## 10. TCP and UDP Testing Matrix

A valuable lab needs a test matrix rather than a single ping or iperf run:

| Test | TCP | UDP | Metrics to Record |
|---|---|---|---|
| Baseline without impairment | Throughput and retransmissions | Received bitrate, jitter, and loss | Throughput, CPU, RTT, packet count |
| Increased RTT | Throughput at higher RTT | Application RTT and jitter | RTT, bytes in flight, bitrate |
| Added loss | Retransmissions and reduced congestion window | Datagram loss and application impact | Loss, retransmissions, throughput |
| Increased send bitrate | TCP self-regulates via congestion/flow control | Observe receiver drops when sender exceeds capacity | Send/receive rate, queue, drops |
| Increased payload | Framing, segmentation, and MSS | Datagram size, fragmentation/truncation | Payload size, packet count, errors |
| Multiple streams | Fairness and aggregate throughput | Competing senders/flows | Per-flow throughput, latency, CPU |
| One-end disconnect | FIN/RST and connection recovery | Socket/session timeout | Close reason, reconnect, timeout |

Each test should vary only one primary variable. For example, when testing loss, keep RTT, bitrate, payload size, and stream count constant so you can compare against the baseline.

## 11. Recording Results for Experiment Reproducibility

For each run, save a structured record:

| Field | What to Record |
|---|---|
| Test ID | Unique identifier for the run. |
| Date and time | UTC timestamp and time synchronization source. |
| Topology | Namespaces/VMs/hosts, interface diagram, and path. |
| Endpoints | Source/destination IPs, ports, and protocol. |
| Tool/version | Versions of iperf3, tcpdump, kernel, OS, or application. |
| Network condition | MTU, delay, jitter, loss, reorder, rate limit, and direction applied. |
| Workload | Duration, bitrate, payload size, stream count, and connection count. |
| Result | Throughput, packet loss, jitter, RTT, retransmissions, and CPU. |
| Capture | PCAP filenames, interfaces, filters, and packet drop counters. |
| Notes | Errors, configuration changes, and factors that may affect results. |

Keep the original capture files immutable. If you need to filter or adjust timestamps, create derived files and record the commands used. Do not save only screenshots of results, because screenshots make it hard to re-verify packets and calculations.

## 12. Interpreting Results Within the Right Scope

A directly connected veth namespace lab can show high throughput and very low RTT because both endpoints run on the same host. Those results are useful for testing TCP/UDP logic, but they do not represent WANs, Wi-Fi, physical NICs, or routed paths.

When comparing TCP and UDP:

- TCP iperf3 typically attempts to utilize link capacity and adjusts itself according to congestion control; results depend on RTT, loss, windows, CPU, and stream count.
- UDP iperf3 transmits at the configured target bitrate; if the target exceeds path/receiver capacity, loss may increase.
- UDP loss in a test does not by itself tell you whether packets were dropped at a router, NIC, or socket queue; correlate captures and counters at both ends.
- Throughput from a single synthetic test does not accurately predict performance of an application with TLS, framing, databases, or CPU processing.
- Results must clearly state payload size, duration, stream count, impairments, and measurement points.

Do not conclude that "UDP is faster than TCP" or "TCP is slower than UDP" from two tests with different bitrates, workloads, or criteria. Compare under identical conditions and state explicitly which metric is being measured.

## 13. Lab Safety and Hygiene

Before starting:

- Verify that namespace, interface, and IP names belong to the lab.
- Do not attach `tc netem`, change MTU, or alter firewall rules on production interfaces.
- Do not use source/destination IPs outside the authorized test scope.
- Limit duration and bitrate so you do not overload the host.
- Do not capture sensitive payloads; protect PCAP files because they may contain credentials or personal data.
- Stop listeners, clients, and captures after testing.
- Remove impairment qdiscs and lab namespaces when no longer needed.
- Record all configuration changes and confirm the environment returns to its initial state.

If using VMs or physical machines on a shared network, coordinate with administrators to select appropriate VLANs, ports, firewall rules, and maintenance windows. Only run controlled tests on authorized endpoints.

## 14. Common Misconceptions

- **"Ping succeeding means the TCP/UDP service works."** Ping only checks ICMP reachability; application ports and protocols must be tested separately.
- **"TCP connect succeeding means the application is ready."** The handshake can complete before the server accepts, reads, or processes a request.
- **"A single capture at the sender proves the receiver received the packets."** You need captures or telemetry at the receiver and must check capture drops.
- **"A namespace lab behaves identically to two physical machines."** Two namespaces share the host kernel and hardware; offloading, scheduling, and physical NICs differ.
- **"netem accurately simulates the entire Internet."** It injects impairment at a single egress qdisc; real-world topology, routing, radio links, queueing, and device behavior are far more complex.
- **"UDP loss in iperf3 is always network path loss."** Datagrams can be dropped at the NIC, kernel receive queue, socket, or receiving process.
- **"An MTU of 1400 only needs to be changed on one end."** The test link should configure consistent MTU on both interfaces and verify the path; real tunnels/routers may have their own MTUs.
- **"Highest throughput is always the best result."** Applications may prioritize latency, jitter, loss, fairness, or stability over peak throughput.
- **"Impairments can be left in place after testing."** Remaining qdiscs will continue affecting traffic passing through that interface; always verify and clean up.

## Key Takeaways

A reliable TCP/UDP lab requires two endpoints, an interface/IP/port diagram, a defined path, and predetermined capture points. Choose loopback for API testing, network namespaces or VMs for stack and routing tests, and physical machines when measuring real NICs/links. Verify addresses, routes, and reachability before running iperf3 or sample applications. Capture simultaneously at sender and receiver to correlate packets; with two separate hosts, synchronize clocks before comparing timestamps. Inject delay, jitter, loss, or MTU changes one factor at a time in an isolated environment, then clean up qdiscs and the lab. Record full topology, tool/versions, workload, impairments, metrics, and captures so others can reproduce the experiment. Interpret results within the exact scope of the tested environment.
