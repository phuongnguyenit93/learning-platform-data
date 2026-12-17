# Identifying Interfaces, Capture Direction, and Observation Points

Packet capture is only useful when it collects the right traffic at the right place. A machine can have multiple network interfaces: Ethernet cards, Wi-Fi, loopback, bridge, VLAN, VPN tunnel, virtual Ethernet in a container, or a virtual machine interface. Choosing the wrong interface can result in an empty capture, seeing only one direction, or missing the segment of the path where packets are modified or dropped.

In addition to the interface, the analyst must determine the **capture direction** and the **observation point**. The in/out direction is typically defined relative to the interface being captured, not as a synonym for client-to-server or server-to-client. The capture position also determines whether packets are observed before or after NAT, firewall, load balancer, proxy, or tunnel.

This lesson builds a workflow for selecting interfaces, filtering traffic direction, and placing capture points for TCP/UDP diagnostics. The content applies to tcpdump, Wireshark, and operating system tools, and explains common differences between host-based captures and on-the-wire captures.

## 1. Three Questions Before Capturing Packets

Before opening tcpdump or Wireshark, answer:

1. **Which interface do the packets traverse?** A physical interface, loopback, bridge, tunnel, or an interface inside a network namespace?
2. **Which direction needs to be seen?** Packets entering the interface, leaving the interface, or both directions?
3. **At which segment of the path do we need to observe?** Before NAT, after NAT, before firewall, after firewall, at the client, at the server, or on a mirror port?

These three questions map to three distinct concepts:

| Concept | Answers the question | Examples |
|---|---|---|
| Interface | Which network device to capture on? | eth0, wlan0, lo, tun0, veth |
| Direction | Are packets entering or leaving the interface? | in, out, inout |
| Observation point | Where in the topology to capture? | Client, server, firewall, switch SPAN, TAP |

A capture can have the right interface but the wrong location. For example, a capture at the client shows the outgoing request, but that does not prove the packet reached the server. Similarly, a capture at the server shows the incoming request, but does not prove the application read or processed it.

## 2. Understanding Interfaces on a Host

A host can have multiple active interfaces simultaneously. Names and roles depend on the operating system, drivers, and network configuration.

| Interface group | Example names | Role |
|---|---|---|
| Physical Ethernet | eth0, enp3s0, Ethernet | Wired network connection |
| Wi-Fi | wlan0, wlp2s0, Wi-Fi | Wireless network connection |
| Loopback | lo, Loopback Pseudo-Interface | Traffic looping back to the same host |
| VLAN | eth0.100, vlan100 | VLAN-tagged interface |
| Bridge | br0, docker0, virbr0 | Forwarding between virtual interfaces |
| Virtual Ethernet | vethXXXX | Connection between a network namespace/container and the host |
| Tunnel/VPN | tun0, tap0, wg0 | Traffic over a tunnel or VPN |
| Bond/team | bond0, team0 | Aggregation of multiple physical interfaces |
| Virtual machine | vEthernet, vmnet | Connection via hypervisor or virtual switch |

The interface name does not guarantee the actual path. For instance, a container may send packets through eth0 inside its namespace, after which the packets pass through a veth on the host, a bridge, and the physical interface. To inspect headers before NAT or after NAT, you must select the right point along this chain.

### Listing Interfaces on Linux

~~~bash
ip -br link
ip -br addr
tcpdump -D
~~~

- ip -br link displays interface names and link state.
- ip -br addr displays IP addresses assigned to interfaces.
- tcpdump -D lists interfaces that libpcap can use for capture.

Verify whether the interface is UP, has an appropriate address, and is the interface used by the route. An interface that exists but is DOWN or not on the path will not yield the expected results.

### Identifying the Interface by Route

On Linux, perform a route lookup for the destination address:

~~~bash
ip route get 198.51.100.20
~~~

The address 198.51.100.20 belongs to the documentation range; replace it with the destination IP in the environment being diagnosed. The output typically shows the route, the egress interface, and the source address the kernel intends to use.

Route lookup is useful for selecting the egress interface, but it does not answer every question:

- Return packets may follow a different path due to asymmetric routing.
- Policy routing, fwmark, VRF, or network namespaces can change the outcome.
- NAT or a proxy can alter endpoints at the next hop.
- A bridge or tunnel interface may sit between the socket and the physical NIC.

### On Windows

You can list adapters and addresses:

~~~powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-NetRoute
route print
~~~

In Wireshark, adapter names may differ from the names shown in the Windows Settings app. Npcap provides the capture interfaces; for loopback, there is typically an Npcap Loopback Adapter if installed and supported.

### On macOS

~~~bash
ifconfig -l
ifconfig
route -n get 198.51.100.20
tcpdump -D
~~~

Interface names and capture permissions depend on the macOS version. Use route lookup to find the interface selected for the destination address, then confirm with a short test capture.

## 3. Choosing a Physical or Virtual Interface

Suppose an application runs inside a container:

~~~text
Application in container
          |
       eth0
          |
        veth
          |
       bridge
          |
       NAT / routing
          |
     Host physical NIC
          |
        Network
~~~

Capturing at each position can provide a different view:

- **eth0 inside the container:** sees packets in the container's namespace, before or after certain host processing steps depending on the architecture.
- **Host-side veth:** sees traffic passing through the virtual Ethernet pair.
- **Bridge:** sees traffic forwarded by the bridge; packets may appear on multiple associated interfaces.
- **Physical NIC:** sees traffic at the host interface connected to the external network.
- **Tunnel interface:** sees traffic on the tunnel side; the payload may be encapsulated packets or post-decryption packets depending on the capture point.

If the application in the container does not see the connection, capturing on the physical NIC can prove packets arrived at the host, but does not show whether they were forwarded into the right namespace. Capture additionally at the veth or inside the namespace to isolate the issue.

### Network Namespaces on Linux

Each network namespace can have its own interfaces, addresses, routes, and firewall rules. Commands run in the default host namespace do not necessarily see all sockets or interfaces of another namespace.

List namespaces:

~~~bash
ip netns list
~~~

If you know the PID of a process in the namespace, you can run network commands inside that namespace using the appropriate tool:

~~~bash
sudo nsenter -t <PID> -n ip -br addr
sudo nsenter -t <PID> -n tcpdump -D
~~~

Replace `<PID>` with the PID of the process belonging to the namespace you want to observe. Appropriate privileges are required. Do not assume every container is registered by name in ip netns list; some runtimes manage namespaces via handles attached to processes.

## 4. The `any` Interface: Convenient, Not Always Best

On Linux, tcpdump commonly supports the special `any` interface:

~~~bash
sudo tcpdump -nn -i any
~~~

`any` lets you observe packets across multiple interfaces in the current network namespace. It is useful when you do not yet know exactly which interface packets traverse or when you need to monitor multiple interfaces at once.

However, `any` has limitations:

- It is not equivalent to capturing on a specific physical NIC.
- It may observe the same packet across multiple interfaces along a bridge/routing path.
- Link-layer headers may use the Linux cooked capture format instead of standard Ethernet headers.
- Not all interface-specific metadata is preserved the way it is when capturing on an individual NIC.
- It does not necessarily see traffic belonging to other network namespaces.

When you need to analyze Ethernet MAC addresses, VLAN tags, or direction on a specific interface, capturing directly on that interface is usually easier to interpret.

Do not sum packets from multiple interfaces in `any` as if they were all distinct packets. Compare the tuple, sequence numbers, timestamps, and interface metadata to recognize duplicates observed at multiple points.

## 5. Capture Direction: in, out, and inout

Some tools allow restricting packet direction relative to an interface:

- **In:** packets entering the interface from the network or connected device.
- **Out:** packets sent out by the host through the interface.
- **Inout:** both directions.

On supported platforms/libpcap versions, tcpdump can use:

~~~bash
sudo tcpdump -nn -i eth0 -Q in
sudo tcpdump -nn -i eth0 -Q out
sudo tcpdump -nn -i eth0 -Q inout
~~~

Depending on the tcpdump version, libpcap, driver, and operating system, the `-Q` option may not be supported or may not work on every interface type. If the command reports that it is unsupported, omit this option and filter by address/port or use a platform-specific capture tool.

### In/out Does Not Mean Client/Server

Suppose the server has IP 10.0.0.20 and the client has IP 10.0.0.10:

| Packet | At the server's interface | At the client's interface |
|---|---|---|
| Client sends request to server | In | Out |
| Server sends response to client | Out | In |

At the interface of a firewall sitting between the two machines, the in/out direction depends on the specific interface the packet traverses. The same packet can be `out` on the client-facing interface and `in` on the server-facing interface.

Therefore, when writing a report, state explicitly which interface the direction is relative to. Avoid simply writing “captured inbound traffic” without specifying inbound to which machine or interface.

### Filtering by Source and Destination

When capture direction is unavailable, you can filter by address:

~~~bash
sudo tcpdump -nn -i eth0 'src host 10.0.0.10'
sudo tcpdump -nn -i eth0 'dst host 10.0.0.10'
sudo tcpdump -nn -i eth0 'host 10.0.0.10'
~~~

These filters select packets with the corresponding source, destination, or either address. They do not replace interface direction: packets with the client's source IP can still be observed at multiple points, and after NAT the source IP may have changed.

## 6. Pinpointing the Capture Location Along the Path

A TCP/UDP flow can traverse multiple devices before reaching the destination application:

~~~text
Client
  |
  |  (A) client-side capture
  v
Switch / Router
  |
  v
Firewall / NAT
  |
  v
Load balancer / Proxy
  |
  v
Server NIC
  |
  |  (B) server-side capture
  v
Kernel socket
  |
  v
Application
~~~

Each point answers a different question:

| Location | Can verify | Cannot prove on its own |
|---|---|---|
| Client egress | The host transmitted the packet out of the captured interface | The packet reached the server |
| Router/firewall ingress | The packet arrived at the device's interface | The packet was forwarded successfully |
| Router/firewall egress | The packet left that interface | The packet reached the next interface |
| Load balancer frontend | Client-side connection or request reached the frontend | The backend received the request |
| Load balancer backend | Traffic was sent toward the backend | The backend application processed it |
| Server NIC ingress | The packet arrived at the server interface | The process read the payload |
| Server socket/application log | The socket or application received/processed according to log level | How the packet traversed every other hop |

If you suspect a firewall is dropping packets, capturing on both the ingress and egress sides of the firewall is more informative than capturing only at the client. If you suspect the server is not reading the socket, combine a server NIC capture with socket queues and application logs.

## 7. NAT and Proxies Change the View

NAT can modify IP addresses or ports. A packet observed before NAT has a different tuple than the packet after NAT:

~~~text
Before NAT:
10.1.0.15:51500 -> 203.0.113.20:443

After source NAT:
198.51.100.5:62001 -> 203.0.113.20:443
~~~

The addresses in this example belong to documentation ranges. When correlating captures on both sides of NAT, do not look for the exact same tuple at both points. Match by timing, protocol, destination, port mapping, and NAT state.

An application-layer proxy can terminate one TCP connection and open a separate connection to the backend. In that case:

- Client-to-proxy and proxy-to-server are two independent TCP connections.
- Sequence numbers, source ports, and congestion state differ.
- TLS may terminate at the proxy and establish a new TLS session to the backend, or encrypt only one leg.
- A request may be buffered or retried by the proxy before being forwarded to the backend.

If you capture only at the client and backend, it can be hard to see where the proxy rejects or delays a request. Capturing on both sides of the proxy together with request ID logs helps identify the slow leg.

## 8. Asymmetric Routing and One-Way Captures

Requests and responses do not always travel the same path. A network may use:

- Multiple default routes or policy routing.
- ECMP or flow-based load balancing.
- Two different edge routers for the two directions.
- A stateful firewall placed on one branch while the response takes another branch.
- A VPN applied only to certain prefixes or one direction.

With asymmetric routing, a capture at one router may see requests without seeing responses. This does not necessarily mean the response does not exist; it may be traversing another router or interface.

### Verification Workflow

1. Record the source/destination IP and port at both endpoints.
2. Check the forward route from client to server and the return route.
3. Capture simultaneously at both ends if possible.
4. Record synchronized timestamps to correlate packets.
5. Check firewall state, NAT mappings, and policy routing.
6. If needed, place captures at routers or switches along both branches.

Do not conclude packet loss merely because one capture point does not see the return direction. First prove that the packet is expected to pass through the observed interface.

## 9. Capture Filters and Display Filters

Two filter types are frequently confused:

- **Capture filter:** filters before packets are written to a file or passed to the analyzer. tcpdump uses BPF/libpcap syntax.
- **Display filter:** filters already-captured packets for display in Wireshark. Uses Wireshark's own syntax.

A narrow capture filter reduces data volume, CPU usage, and file size, but if chosen poorly, needed packets will never be saved. Display filters are more flexible because they can be changed after capturing.

### Capture Filter Examples for tcpdump

~~~bash
# Only TCP to or from a host
sudo tcpdump -nn -i eth0 'host 10.0.0.20 and tcp'

# Only UDP port 9000
sudo tcpdump -nn -i eth0 'udp port 9000'

# Only traffic between two subnets
sudo tcpdump -nn -i eth0 'net 10.0.0.0/24 and net 192.0.2.0/24'

# Exclude SSH from the capture
sudo tcpdump -nn -i eth0 'not tcp port 22'
~~~

### Display Filter Examples in Wireshark

~~~text
ip.addr == 10.0.0.20 && tcp
udp.port == 9000
ip.src == 10.0.0.10
ip.dst == 10.0.0.20
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Do not use Wireshark display filter syntax as a tcpdump capture filter. For example, `==` and Wireshark field names are not equivalent BPF syntax.

### Be Careful with VLANs

When capturing Ethernet traffic with VLAN tags, the header includes extra VLAN information. Capture filters must account for the VLAN structure; BPF provides the `vlan` keyword to shift offsets when needed. Hand-written filters relying on fixed byte offsets without accounting for VLANs may filter the wrong packets.

Example:

~~~bash
sudo tcpdump -nn -i eth0 'vlan 100 and tcp port 443'
~~~

Confirm whether the NIC or switch preserves VLAN tags at the capture point. Certain offload configurations or capture points may prevent tags from appearing as expected.

## 10. Choosing Promiscuous Mode and Monitor Mode

These two modes mean different things:

- **Promiscuous mode:** asks the Ethernet interface to pass frames delivered to the host by hardware even if the destination MAC is not the interface's MAC. On modern switched networks, this alone does not let you see unicast traffic between two other machines; a switch normally forwards unicast frames only to the destination port.
- **Wi-Fi monitor mode:** allows a Wi-Fi adapter to observe 802.11 frames on a radio channel according to chipset/driver capabilities, rather than only traffic delivered to the host as a normal station.

To observe traffic from other machines on a switched network, you usually need a SPAN/mirror port or an appropriate network TAP. Simply enabling promiscuous mode on a laptop does not make the switch send all VLAN traffic to that laptop.

Monitor mode may disconnect the interface from its normal Wi-Fi association or restrict channels/bandwidth. Not every adapter supports it fully. When diagnosing a Wi-Fi application, capturing on the station interface is usually sufficient; only consider monitor mode when you need to inspect 802.11 management/control/data frames.

## 11. Choosing the Capture Point: Host or TAP/SPAN?

Capturing on a host is convenient because it sees packets close to sockets and can be correlated with processes, though it can be affected by the kernel, drivers, and offloads. Capturing off-host via a TAP or SPAN generally gives a view closer to the frames on the wire, but requires switch/cabling access and does not directly show whether the application processed the data.

| Method | Advantages | Limitations |
|---|---|---|
| tcpdump on host | Easy to deploy, correlates with sockets and processes | Affected by offloads, namespaces, and OS hook points |
| Wireshark on endpoint | Visual protocol analysis, decodes many protocols | Must choose the right adapter; capture can consume CPU/memory |
| SPAN/mirror port | Observes traffic across one or more configured switch ports/VLANs | May drop packets when mirrored load exceeds destination port capacity; depends on switch config |
| Network TAP | Copies traffic on the link, minimally dependent on host endpoints | Requires physical hardware/placement and physical access |
| Capture on firewall/router | Sees packets before/after a routing or filtering point | Must understand interfaces, NAT, policies, and hardware acceleration |

If using SPAN, check the source port/VLAN configuration, rx/tx/both direction, and destination port speed. If the combined traffic of multiple source ports exceeds the mirror port's capacity, the switch can drop mirrored packets even while production traffic continues working normally.

## 12. Offloads Can Make Host Captures Differ from the Wire

NICs and kernels can optimize sending and receiving packets:

- **TSO/GSO:** allows the stack to handle a large chunk of data, with the NIC or lower layer splitting it into appropriate segments.
- **GRO/LRO:** coalesces multiple received packets into a larger chunk to reduce processing overhead.
- **Checksum offload:** the NIC computes or verifies checksums on behalf of the CPU.

Consequently, a capture on the sending host may show a TCP packet larger than MTU or report an invalid checksum before the NIC finishes computing it. A capture on the receiving host may show coalesced packets. These can be offload effects rather than malformed packets on the wire.

When you need to verify actual frame sizes or checksums on the link, capture at a TAP/SPAN or an appropriate observation point. Only disable offloads in controlled test environments, as turning them off can impact performance and alter the behavior under investigation.

## 13. Practical Capture Commands with tcpdump

### List Interfaces Then Run a Test Capture

~~~bash
sudo tcpdump -D
sudo tcpdump -nn -i eth0 -c 20
~~~

Replace `eth0` with the identified interface. The `-c 20` option stops after 20 packets, suitable for verifying the interface and filter before running a longer capture.

### Bidirectional Capture for a Service

~~~bash
sudo tcpdump -nn -i eth0 -s 0 -w service.pcap 'host 10.0.0.20 and tcp port 443'
~~~

- `-nn` keeps IPs and ports numeric, avoiding DNS/service lookups that slow down or alter display output.
- `-s 0` requests capturing the full packet as supported by the tool/libpcap.
- `-w` saves packets to a file for analysis in Wireshark.
- The filter narrows down the host and port under investigation.

### Restricting Direction If Supported

~~~bash
sudo tcpdump -nn -i eth0 -Q in 'tcp port 443'
sudo tcpdump -nn -i eth0 -Q out 'tcp port 443'
~~~

If `-Q` is not supported on the interface or OS, use source/destination filters and determine direction from the topology. Do not infer direction solely from output line ordering.

### Long Captures with File Rotation

~~~bash
sudo tcpdump -nn -i eth0 -s 0 -C 100 -W 5 -w trace.pcap 'tcp port 443'
~~~

This example limits each file to roughly 100 MB and keeps up to 5 files using tcpdump's file rotation mechanism. Verify parameters and units for your tcpdump version. Choose file sizes, counts, and retention durations carefully so you do not fill the disk.

When the capture finishes, check tcpdump's statistics for packets captured, received by filter, and dropped by kernel if provided by the tool. Kernel-dropped packets indicate the capture process could not keep up with all traffic at the observation point; an incomplete file cannot be used to draw definitive conclusions about network packet loss.

## 14. Timestamps and Time Synchronization

When comparing captures from client, firewall, and server, timestamps must be accurate enough to correlate packets:

- Synchronize clocks using NTP or PTP appropriate for the required precision.
- Record the timezone and clock source explicitly.
- Prefer matching sequence numbers, tuples, and header contents alongside timestamps.
- Note that host timestamps can be generated at different points in the network stack or NIC.
- Do not draw conclusions about exact one-way latency if clocks at the two points are not synchronized.

RTT measured at a single endpoint depends far less on cross-machine clock synchronization than one-way latency measurements. When one-way latency is needed, clocks must be synchronized with a known error margin.

## 15. Workflow for Selecting Capture Points by Symptom

| Symptom | Capture point to start with | Reference points |
|---|---|---|
| Client cannot connect to server | Client egress | Server ingress and firewall ingress/egress |
| Server does not see request | Server NIC ingress | Client egress, intermediate routers/firewalls |
| Request reaches server but app does not process it | Server interface | Socket queue, process logs, and application trace |
| Response does not reach client | Server egress | Firewall/load balancer and client ingress |
| Suspect NAT is changing ports | Both sides of NAT | NAT/conntrack table and gateway capture |
| Suspect proxy is adding latency | Proxy frontend and backend | Proxy access logs and request ID |
| Only one direction visible | Both endpoint interfaces | Asymmetric routing, policy routing, and firewall |
| Wireshark reports bad checksum | Sending host capture | TAP/SPAN or receiving-end capture |
| Missing mirrored packets | SPAN destination port | Switch drop counters and endpoint captures |

### Example: Request Leaves Client But Server Does Not Receive It

1. Capture on the client egress interface and verify the packet has the right destination IP/port.
2. Capture on the server ingress interface at the same time.
3. If the client sees the packet but the server does not, inspect routing, ACLs, firewalls, NAT, and switches between the two points.
4. If the server sees the packet, inspect the local firewall, socket bind, network namespace, and queues.
5. If the socket receives data but the application does not process it, move to logs, thread dumps, queues, and profiling.

Each capture point eliminates one portion of the path. Never jump straight from “the client sent it successfully” to “the server must have received it.”

## 16. Access Permissions, Security, and Sensitive Data

Packet captures can contain:

- Internal IP addresses, ports, and hostnames.
- Cookies, tokens, or application headers if the protocol is unencrypted.
- Payloads containing personal data or business secrets.
- Infrastructure, topology, and service discovery information.

Before capturing:

- Use a narrow filter by host, port, and required duration.
- Store files in a location with restricted access permissions.
- Do not share captures beyond the team investigating the issue.
- Set retention and deletion schedules according to organizational data policies.
- Prefer metadata or headers when payloads are not needed.
- Use TLS to protect data in transit, while remembering that IP/port metadata remains observable.

Capturing requires appropriate privileges. On Linux, root privileges or equivalent capabilities are typically needed to open packet sockets. On Windows, Npcap and adapter access permissions must also be configured. Do not run tools with higher privileges than needed, and do not capture networks outside authorized scope.

## 17. Pre-Start Checklist

- [ ] Identified source/destination IPs and ports.
- [ ] Identified the interface actually on the route.
- [ ] Verified the interface is UP and has the expected address.
- [ ] Determined whether to capture on host, container, VM, firewall, or switch.
- [ ] Documented in/out direction relative to the interface.
- [ ] Identified NAT, proxies, tunnels, or load balancers between points.
- [ ] Selected a capture filter narrow enough without dropping needed packets.
- [ ] Checked snap length, buffers, file rotation, and available disk space.
- [ ] Synchronized clocks if multiple capture points must be compared.
- [ ] Identified sensitive data risks and capture storage permissions.
- [ ] Ran a short test capture and checked packets and drop counters.

## 18. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Capturing on the interface that holds the machine's IP is enough. | Routes may use a different interface; containers, tunnels, and bridges add extra observation points. |
| Inbound always means client-to-server. | In/out is relative to the interface being captured. |
| Capturing at client egress proves the server received the packet. | It only proves the packet appeared at the client-side capture point. |
| Promiscuous mode lets you see all traffic across a switch. | Switches usually forward unicast only to the destination port; SPAN/TAP is needed to mirror other traffic. |
| The `any` interface always gives the clearest trace. | `any` is convenient but can produce duplicate observations and limited link-layer metadata. |
| Not seeing a response on a router means the response was lost. | Asymmetric routing can send the response through another interface or router. |
| Tuples before and after NAT must match. | NAT can rewrite source/destination addresses or ports. |
| A bad checksum in a host capture always means a corrupted packet on the network. | Checksum offload can cause captures taken before the NIC computes the checksum to show invalid values. |
| Wireshark display filters work in tcpdump. | BPF capture filters and Wireshark display filters are two distinct syntaxes. |
| SPAN captures are always complete. | Mirror ports can drop packets when aggregate source traffic exceeds destination port capacity. |

## 19. Key Takeaways

- Select the interface based on the actual path, not solely by name or host IP address.
- Distinguish interface, in/out direction, and observation point; they answer three different questions.
- In/out direction is always relative to the interface. State the interface explicitly when describing packet direction.
- The Linux `any` interface is helpful for initial exploration, but can duplicate packets and omit link-layer details available on individual NIC captures.
- Captures inside a container/network namespace can differ from host captures; check veth, bridge, tunnel, and physical NICs.
- Captures before and after NAT/proxies can show different tuples; correlate via timing, mappings, and request IDs.
- Asymmetric routing can cause a single capture point to see only one direction.
- Promiscuous mode does not replace SPAN/TAP on switched networks; Wi-Fi monitor mode is a separate mechanism.
- Offloads can make host captures show oversized packets or incomplete checksums compared to the wire.
- BPF capture filters differ from Wireshark display filters; overly narrow filters can discard needed evidence.
- Correlate multi-point captures, socket state, and application logs to pinpoint where packets stop.
- Limit capture duration, file size, access permissions, and exposure of sensitive data.

### Self-Check

1. Distinguish interface, capture direction, and observation point using a client-server example.
2. Why does `ip route get` help choose the egress interface without guaranteeing that responses return along the same path?
3. When should you use the `any` interface and when should you capture on an individual NIC?
4. On a server's interface, is a client-to-server packet `in` or `out`? Why does that direction change when capturing at a firewall?
5. A packet appears at client egress but not at server ingress. Which segments of the path should be inspected next?
6. Why can captures on opposite sides of NAT show different addresses or ports?
7. How does promiscuous mode differ from Wi-Fi monitor mode and a SPAN port?
8. How can TSO/GRO and checksum offload make a host capture differ from packets on the wire?
9. How do tcpdump capture filters differ from Wireshark display filters in timing and purpose?
10. During long captures, what factors must be monitored to avoid missing packets or filling the disk?
