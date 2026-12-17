# Simulating Delay, Packet Loss, Duplication, and Reordering with netem

Network applications often run fine on a stable LAN but fail when RTT increases, packets are lost in bursts, datagrams arrive duplicated, or packets arrive out of order. To test these scenarios reproducibly, Linux provides **netem** (Network Emulator), a traffic control (tc) queueing discipline. Netem can delay packets, introduce jitter, drop, duplicate, and reorder packets on an interface.

Netem operates on packets in the egress queue of the configured interface. It helps simulate link conditions to observe how applications and transport protocols react. TCP typically masks part of loss, duplication, and reordering through ACKs, retransmissions, and byte reordering; UDP exposes many of these phenomena directly to the application.

This lesson walks through configuring tc netem, building an isolated lab with network namespaces and veth pairs, applying each impairment type, measuring results with ping/iperf3/packet captures, and cleaning up after testing. The goal is to understand the practical impact of impairments and create reproducible tests.

## 1. Where Does Netem Sit in the Transmission Path?

Linux uses traffic control to manage packets before they are handed down to the driver and NIC. Netem is a qdisc that can delay or alter how packets are transmitted.

~~~text
Application
   |
   v
Socket / TCP or UDP
   |
   v
IP output
   |
   v
Traffic control (qdisc)
   |-- netem: delay, loss, duplicate, reorder
   v
Driver / NIC
   |
   v
Network
~~~

When netem is attached to interface veth-a, packets leaving veth-a experience the impairment. Packets entering that interface are not automatically affected by the same qdisc. To simulate bidirectional impairments, configure qdiscs on the egress of both ends or place impairments on the egress of the respective sending side.

Netem does not modify TCP or UDP logic. It alters how packets are queued and emitted, forcing the transport and application to react as they would under degraded network conditions.

## 2. Preparing Tools and Permissions

A Linux lab requires:

- iproute2, which provides ip and tc.
- A kernel with sch_netem support.
- Root privileges or appropriate capabilities to create network namespaces, veth pairs, and qdiscs.
- ping to verify reachability/RTT.
- iperf3 to generate TCP or UDP load.
- tcpdump or Wireshark to inspect packets if needed.

Check the tools:

~~~bash
ip -Version
tc -Version
tc qdisc help netem
~~~

If the kernel has not loaded the netem module yet, on modular systems you can try:

~~~bash
sudo modprobe sch_netem
~~~

Module names and loading capabilities depend on the kernel/distribution. Some systems build netem directly into the kernel.

The commands in this lesson are Linux examples executed in a dedicated lab environment. Do not apply commands that replace the root qdisc on a production interface or an interface carrying administrative connections without understanding the current traffic control configuration.

## 3. Why Use Network Namespaces and veth?

Testing directly on eth0 or a physical Wi-Fi interface can affect every connection traversing that interface. A safe and reproducible approach is to create two network namespaces connected by a virtual Ethernet (veth) pair:

~~~text
+---------------------+       veth pair       +---------------------+
| namespace ns-a      |=======================| namespace ns-b      |
| 192.0.2.1/24        |                       | 192.0.2.2/24        |
| veth-a              |                       | veth-b              |
+---------------------+                       +---------------------+
~~~

The two namespaces have separate network stacks. A netem qdisc attached to veth-a only delays or drops packets leaving namespace ns-a across the veth pair. This creates a lab without altering qdiscs on the host's physical network cards.

### Creating the Lab

Run the following commands as root:

~~~bash
ip netns add ns-a
ip netns add ns-b

ip link add veth-a type veth peer name veth-b
ip link set veth-a netns ns-a
ip link set veth-b netns ns-b

ip -n ns-a link set lo up
ip -n ns-b link set lo up

ip -n ns-a addr add 192.0.2.1/24 dev veth-a
ip -n ns-b addr add 192.0.2.2/24 dev veth-b

ip -n ns-a link set veth-a up
ip -n ns-b link set veth-b up
~~~

The 192.0.2.0/24 addresses belong to the range reserved for documentation and examples. If your lab already uses this range in another network, choose a dedicated test subnet.

Verify initial connectivity:

~~~bash
ip netns exec ns-a ping -c 3 192.0.2.2
~~~

Before adding netem, ping should succeed with low RTT in the lab environment. If it does not succeed yet, check interfaces, IP addresses, and namespace state before continuing.

## 4. Inspecting the Current qdisc

The `tc qdisc show` command displays the qdiscs on an interface:

~~~bash
ip netns exec ns-a tc qdisc show dev veth-a
ip netns exec ns-b tc qdisc show dev veth-b
~~~

An interface usually has a default qdisc such as noqueue or fq_codel, depending on the interface type and system. When using `tc qdisc replace ... root netem`, the existing root qdisc of that interface is replaced with netem.

In a newly created lab, replacing the root qdisc on veth is appropriate. On an actively used real interface, replacing the root qdisc may remove or alter existing shaping/QoS configurations. Save the current configuration and know how to restore it before experimenting.

## 5. Adding Fixed Delay

Delay is the amount of time a packet waits in the qdisc before being transmitted. Use `delay` to introduce latency:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms
~~~

This command adds roughly 100 ms to the ns-a → ns-b direction. If you run ping from ns-a to ns-b, echo requests experience the extra delay; echo replies in the reverse direction do not experience delay from this qdisc.

Observe:

~~~bash
ip netns exec ns-a ping -c 10 192.0.2.2
ip netns exec ns-a tc -s qdisc show dev veth-a
~~~

RTT will increase by approximately the added outbound delay, plus processing time and the return path. If you add delay to both veth-a and veth-b, both requests and replies experience delay, so RTT increases by nearly twice the one-way delay.

Fixed delay is useful for testing:

- Connection timeouts or request timeouts.
- TCP throughput when RTT increases.
- How an application holds in-flight requests.
- Retry or handshake completion times.
- Impact of RTT on application protocols.

## 6. Adding Jitter with Delay Variation

Real networks do not have constant delay. Consecutive packets can arrive at different times due to queueing, scheduling, Wi-Fi retransmissions, or route changes. **Jitter** is the variation in arrival time/delay between packets.

Netem accepts a base delay and a variation value:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms 20ms
~~~

This example produces an average delay of roughly 100 ms with a 20 ms variation using netem's default distribution. You can specify a distribution:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms 20ms distribution normal
~~~

Supported distributions include uniform, normal, pareto, and paretonormal, depending on kernel/iproute2 versions. `normal` models variation clustered around the mean; it does not guarantee every packet falls strictly within ±20 ms.

Jitter is useful for testing:

- Audio/video jitter buffers.
- Deadlines and late packet handling.
- Smoothing/estimator filters.
- Retry policies and timeouts.
- Applications synchronizing data from multiple sources.

Measure many samples and inspect p50/p95/p99 percentiles rather than drawing conclusions from a single ping.

## 7. Adding Packet Loss

Netem can drop a percentage of packets on egress:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem loss 1%
~~~

This example creates roughly a 1% drop probability using a random model. Packets dropped at the qdisc are not forwarded out of the interface.

To combine delay and loss:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 50ms loss 1%
~~~

### Random Loss vs. Burst Loss

Independent random loss is a simple model, but real networks can lose multiple consecutive packets during queue overflow, radio fade, or link interruptions. Netem supports advanced stateful/correlated loss models in supported versions. For example, a configuration with correlation:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem loss 1% 25%
~~~

The correlation parameter makes outcomes dependent on previous loss state; it is not an exact burst ratio that can be derived directly by multiplication. To model a specific link, read `tc qdisc help netem` on the target machine and measure the actual behavior.

### TCP and UDP React Differently

With TCP:

- Lost segments can be detected via duplicate ACKs or timeouts.
- TCP retransmits the missing bytes.
- Congestion control may reduce the sending rate.
- The application typically receives bytes in order, though it may experience head-of-line blocking while waiting for a missing segment.

With UDP:

- UDP does not automatically retransmit datagrams.
- The application may see sequence gaps if the protocol includes sequence numbers.
- The application must decide whether to discard, request retransmission, use FEC, or tolerate data loss.

## 8. Adding Packet Duplication

Netem can duplicate a percentage of packets:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem duplicate 1%
~~~

When a packet is duplicated, an extra copy is injected into the transmission path. This is a way to test whether the receiver handles duplicates properly.

Impact depends on the transport:

- A UDP receiver may receive the same datagram multiple times. If the application lacks message IDs/sequence numbers, business operations may be executed twice.
- TCP uses sequence numbers to identify already-received bytes. Duplicate segments are generally not delivered as duplicate bytes to the application; they may trigger duplicate ACKs or duplicate handling in the TCP stack.
- An application protocol over TCP can still receive duplicate requests if the client resends a new request after a timeout. That is an application-layer retry, distinct from a duplicate TCP segment.

Testing duplication is especially useful for UDP commands, telemetry, protocols with retries, and APIs requiring idempotency keys.

## 9. Adding Packet Reordering

Packet reordering occurs when a packet sent later arrives at the receiver before a packet sent earlier. Netem can create reordering:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 10ms reorder 25% 50%
~~~

This command combines delay with a reordering probability. The correlation parameter correlates outcomes with the previous packet; the observed reordering level may differ from the configured numbers due to load, queueing, and transmission pacing.

You can check qdisc syntax and statistics on the system:

~~~bash
ip netns exec ns-a tc qdisc help netem
ip netns exec ns-a tc -s qdisc show dev veth-a
~~~

### TCP When Packets Arrive Out of Order

A TCP receiver uses sequence numbers to order bytes. If a later segment arrives before a segment containing missing bytes:

- TCP can buffer the early segment in the receive queue.
- The receiver may send duplicate ACKs indicating the byte offset it is waiting for.
- The sender may retransmit the missing segment.
- The application only reads bytes in order after the gap is filled.

Therefore, a packet capture may show out-of-order packets while the TCP application still receives bytes in the correct order. In exchange, data behind the gap may have to wait.

### UDP When Packets Arrive Out of Order

UDP does not reorder datagrams. The application receives datagrams in the order the kernel delivers them to the socket. If ordering matters, the application protocol must add sequence numbers/timestamps and potentially use a reorder buffer with a deadline.

## 10. Combining Multiple Impairments

Netem allows combining multiple conditions in a single qdisc:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem \
    delay 80ms 15ms distribution normal \
    loss 0.5% \
    duplicate 0.1% \
    reorder 10% 50%
~~~

This configuration creates a test link with delay, jitter, loss, duplication, and reordering. It is suited for checking whether an application withstands combined conditions.

Do not start by enabling every impairment at once. A more diagnosable sequence is:

1. Measure the baseline without impairments.
2. Add delay.
3. Add jitter.
4. Add loss.
5. Add duplication.
6. Add reordering.
7. Combine factors after understanding each factor's individual impact.

When changing multiple variables at once, it is hard to identify the cause of a regression.

## 11. Netem Queue Limit

Netem needs a queue to hold packets during delay or variation. The `limit` parameter caps the number of packets that can be queued:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 100ms limit 1000
~~~

If packets arrive faster than the qdisc can emit them and the queue reaches its limit, new packets may be dropped. In that case, observed loss may come from the queue limit rather than the configured loss parameter.

A test run should record:

- Configured delay/jitter.
- Configured loss/duplication/reordering.
- Queue limit.
- Send rate and packet size.
- Qdisc sent/dropped/overlimit packet counts.

Do not set `limit` to an unbounded value just to eliminate all drops. An excessively large queue can introduce high latency and make results unrealistic.

## 12. Observing the qdisc via Statistics

The following command displays qdisc counters:

~~~bash
ip netns exec ns-a tc -s qdisc show dev veth-a
~~~

Common fields include sent packets/bytes, dropped packets, overlimits, and backlog. Names and details vary by qdisc and kernel version.

Compare statistics before and after a test:

1. Read the initial counters.
2. Run ping or iperf3 for a defined duration.
3. Read the counters again.
4. Compute packet/byte/drop deltas.
5. Reconcile against the packets sent by the sender and received by the receiver.

If qdisc counters do not increment as expected, check that you are inspecting the right interface, namespace, and egress direction. Also check whether traffic traverses that qdisc or is routed out a different interface.

## 13. Testing RTT and Packet Loss with ping

Ping is useful for observing RTT and ICMP responses:

~~~bash
ip netns exec ns-a ping -c 50 192.0.2.2
~~~

With 100 ms delay on only the outbound direction, RTT typically increases by roughly 100 ms. If delay is set on both veth ends, RTT can increase by roughly 200 ms.

Ping does not directly measure TCP/UDP application performance. ICMP may be handled differently from application traffic; results should be cross-checked with socket metrics and packet captures.

## 14. Testing TCP with iperf3

Start the server in namespace ns-b in the first terminal:

~~~bash
ip netns exec ns-b iperf3 -s
~~~

In the second terminal, run the client in namespace ns-a:

~~~bash
ip netns exec ns-a iperf3 -c 192.0.2.2 -t 20
~~~

Repeat after adding delay/loss. Observe:

- Throughput drops when RTT increases or loss occurs.
- Retransmissions increase when packet loss/reordering signals lost segments.
- TCP congestion control adjusts the sending rate.
- Results can differ between a single stream and multiple parallel streams.

iperf3 can use multiple parallel streams. When comparing runs, keep stream count, duration, CPU, and test conditions identical to avoid false conclusions.

## 15. Testing UDP with iperf3

Run the UDP server:

~~~bash
ip netns exec ns-b iperf3 -s
~~~

Run the UDP client at a target rate:

~~~bash
ip netns exec ns-a iperf3 -c 192.0.2.2 -u -b 5M -t 20
~~~

5M is an example rate. Choose a bitrate suited to the lab's capacity. A UDP sender can keep transmitting at the requested rate while the receiver loses packets; iperf3's report helps observe datagram loss and jitter as measured at the application layer.

If the bitrate exceeds receiver or interface capacity, loss can stem from queue overflow rather than just netem. Read qdisc counters and check CPU/network stack metrics to tell them apart.

## 16. Observing Packets with tcpdump and Wireshark

Inside a namespace, you can capture packets on veth:

~~~bash
ip netns exec ns-a tcpdump -ni veth-a -vv 'icmp or tcp or udp'
~~~

Or write a PCAP file for later analysis:

~~~bash
ip netns exec ns-a tcpdump -ni veth-a -s 0 -w /tmp/netem-test.pcap 'tcp or udp or icmp'
~~~

In Wireshark, you can observe:

- TCP retransmissions and duplicate ACKs.
- TCP out-of-order segments.
- Duplicate UDP datagrams by payload/sequence.
- Inter-packet timing gaps.
- ICMP responses and RTT.

A packet dropped by netem will not appear in a capture placed after the drop point. Capturing on the sender side before the qdisc and capturing at the receiver can reveal packets that were sent but never arrived. Capture placement matters greatly; NIC offloading and virtual interfaces can also change how packets appear.

## 17. Simulating Bidirectional Impairments

A netem qdisc only applies to the egress of the interface it is attached to. To introduce delay/loss in both directions in the lab:

~~~bash
ip netns exec ns-a tc qdisc replace dev veth-a root netem delay 50ms loss 0.5%
ip netns exec ns-b tc qdisc replace dev veth-b root netem delay 50ms loss 0.5%
~~~

Then packets from ns-a to ns-b pass through the qdisc on veth-a; packets from ns-b to ns-a pass through the qdisc on veth-b.

To simulate asymmetry, set different parameters on each end. For instance, 20 ms outbound delay and 100 ms return delay. Asymmetry can make RTT, timeouts, and ACK behavior differ from a symmetric model.

## 18. Ingress Impairment on a Single Machine

Netem attaches to egress. If you only control one host and want to slow incoming traffic, you can redirect ingress to a virtual IFB interface and attach netem to the IFB's egress. This requires configuring ifb, an ingress qdisc, and a mirred filter; specifics depend on the kernel and iproute2.

In a two-namespace lab, it is usually simpler and clearer to attach netem to the egress of the namespace acting as the sender. When testing real systems, clarify which direction you want to impair before choosing IFB versus configuring the peer.

Do not confuse a host's ingress with its peer's egress: for the same packet, those are two viewpoints of the same transmission direction.

## 19. Removing netem and Cleaning Up the Lab

In the lab, delete the netem qdisc:

~~~bash
ip netns exec ns-a tc qdisc del dev veth-a root
~~~

If netem was also set on veth-b, delete it similarly:

~~~bash
ip netns exec ns-b tc qdisc del dev veth-b root
~~~

After finishing, delete the namespaces:

~~~bash
ip netns del ns-a
ip netns del ns-b
~~~

Deleting a namespace also removes the veth interfaces inside it. If lab creation commands fail midway, check for remaining namespaces and delete any created resources.

On a real interface, the command:

~~~bash
sudo tc qdisc del dev eth0 root
~~~

can remove the current root qdisc, including pre-existing QoS/shaping configurations. Only run it if you know for certain which qdisc needs removal and have a rollback plan. In production environments, save the initial configuration and use an approved change window.

## 20. Different Impacts on TCP and UDP

| Impairment | TCP | UDP |
|---|---|---|
| Delay | RTT increases; handshakes, ACKs, and requests are slower | Datagrams arrive late; deadlines may be missed |
| Jitter | RTT/ACK timing fluctuates; can affect pacing and timeouts | Arrival intervals fluctuate; jitter buffer may need to grow |
| Loss | Retransmissions, duplicate ACKs, congestion response, lower throughput | Datagrams are lost; application handles or drops |
| Duplicate | TCP sequence logic removes duplicate bytes from the application stream | Application may receive duplicate datagrams |
| Reorder | TCP reorders bytes; can trigger duplicate ACKs and head-of-line delay | Datagrams may be delivered out of order |

When evaluating an application, measure both transport behavior and application experience. TCP can preserve data correctness while increasing latency; UDP can keep latency low while exposing loss or reordering to the application.

## 21. Designing a Test Matrix

A test matrix can start with single cases and gradually increase complexity:

| Test | Example Config | Question to Answer |
|---|---|---|
| Baseline | No netem | What are normal throughput, RTT, and loss? |
| Delay | delay 100ms | Are timeouts long enough? |
| Jitter | delay 100ms 20ms | How do buffers and deadlines react? |
| Loss | loss 1% | How does TCP retransmit? How many UDP datagrams are lost? |
| Duplicate | duplicate 1% | Are requests/commands processed twice? |
| Reorder | delay 10ms reorder 25% 50% | Are the parser and sequence handling correct? |
| Bidirectional | Delay/loss on both veths | How does the system react to RTT and ACK delays? |
| Combined | Delay + loss + reorder | Is behavior stable under combined conditions? |

For each test, record:

- Kernel and iproute2 versions.
- Configured interfaces/namespaces.
- Exact tc commands.
- Run duration and bitrate.
- Sent/received/dropped packet counts.
- RTT, jitter, throughput, and retransmissions.
- Application logs, timeouts, and errors.
- Results before and after removing netem.

Saving configurations and results makes subsequent runs comparable. Netem is a probabilistic and scheduling emulator, so packet-by-packet behavior is not necessarily identical across two runs.

## 22. Limitations When Using netem

- Netem does not fully simulate all characteristics of real networks such as dynamic routing, radio channels, multi-hop queues, firewalls, or NAT.
- Simple random loss does not match all real-world burst loss patterns.
- CPU scheduling, packet batching, offloading, and system load can make observed results differ from expectations.
- The qdisc operates on the egress of the attached interface; using the wrong direction produces an invalid test.
- Delay queues consume memory; the queue limit can cause additional drops.
- Some parameter combinations or distributions depend on kernel/iproute2 versions.
- Packet captures at different points can show different results because packets may be dropped before or after the capture point.
- Ping/ICMP does not fully represent TCP or UDP application traffic.

Netem is well suited for controlled testing and fault reproduction. It does not replace testing in staging environments or on real networks with telemetry.

## 23. Common Misconceptions

- **Netem slows down the entire machine:** incorrect. The qdisc only affects egress traffic of the configured interface.
- **Attaching netem to one interface slows both directions:** incorrect. For bidirectional impairments, configure egress on both ends or use an appropriate ingress mechanism.
- **loss 1% means exactly 1 out of every 100 packets is lost:** incorrect. It is a probabilistic model; actual counts can vary.
- **A TCP application will receive duplicate bytes when netem duplicates segments:** normally no. TCP uses sequence numbers to discard duplicate data in the stream.
- **UDP automatically reorders datagrams after reordering:** incorrect. UDP does not provide ordering.
- **Increasing delay always decreases throughput by a fixed ratio:** incorrect. Results depend on BDP, windows, congestion control, stream count, and the application.
- **A packet missing from a capture was definitely never sent:** the capture may be placed after the qdisc drop point; determine the capture location.
- **Deleting netem on a real interface is always safe:** incorrect. Deleting the root qdisc can wipe out an existing QoS configuration.
- **A single netem test fully simulates the Internet:** incorrect. Netem emulates specific impairments at one point along the path.

## 24. Key Takeaways

- Netem is a Linux traffic control qdisc configured via tc.
- Netem operates on the egress of the attached interface; confirm packet direction before testing.
- `delay` introduces latency; `delay` with variation/distribution creates jitter.
- `loss` induces packet loss; random loss and burst loss are different models.
- `duplicate` tests duplicate datagram handling and idempotency.
- `reorder` tests TCP sequence handling and UDP reorder buffers.
- Use network namespaces and veth pairs to isolate the lab and avoid modifying production interface qdiscs.
- `tc -s qdisc show` reports qdisc packets, bytes, drops, and backlog.
- `ping` measures basic RTT; `iperf3` generates TCP/UDP load; `tcpdump`/Wireshark help correlate packets.
- TCP retransmissions and congestion control can mask loss at the cost of higher latency; UDP leaves loss/reordering/duplication handling to the application.
- Netem requires a queue; a queue limit that is too small can cause drops beyond the configured loss parameter.
- Vary one impairment at a time before combining multiple factors; record configurations and results.
- Delete qdiscs in the lab and clean up namespaces after testing; on real interfaces, inspect the existing root qdisc before replacing or deleting it.

When testing a TCP/UDP application, start with a baseline, introduce each impairment via netem, and measure both packet-level and application-level behavior. Use namespaces/veth pairs to create a reproducible environment, confirm the correct egress direction, monitor qdisc counters, and clean up the lab when finished. This workflow reveals how much delay, jitter, loss, duplication, and reordering an application can tolerate before failures appear.
