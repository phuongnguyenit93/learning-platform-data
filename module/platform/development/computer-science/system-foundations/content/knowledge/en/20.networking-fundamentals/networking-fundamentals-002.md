# Packet Switching, Circuit Switching, and Resource Sharing

When many users simultaneously make phone calls, browse the web, watch video, or transfer files over a network infrastructure, network devices must decide which path data takes and how link resources are divided. A physical link has finite capacity; multiple data streams may want to use that link at the same time. How a network organizes connections and shares capacity directly affects latency, throughput, responsiveness under load, and operating cost.

Two classic switching models are **circuit switching** and **packet switching**. Circuit switching establishes a dedicated logical channel for a communication session for the entire duration of the session. Packet switching divides data into small packets and forwards each packet through network nodes; multiple streams can share a link via statistical multiplexing. Real-world networks also combine multiple mechanisms, but distinguishing these two models helps explain the foundations of traditional telephone networks, the Internet, and modern communication services.

In computer system foundations, this topic connects networking principles with queuing, scheduling, buffer management, congestion control, and Quality of Service (QoS). Those same principles also appear in operating systems and distributed systems: multiple tasks contend for a finite resource, and the system must decide how to serve them.

## 1. Why Do Networks Need Switching?

Two devices at opposite ends of a network are rarely connected directly by a dedicated physical wire. Data passes through multiple links and intermediary devices such as switches, routers, or provider switching nodes. Intermediary devices receive data on one port, determine the next port or path, and forward the data to the next node.

**Switching** is the process of selecting and using paths across a network to transfer information from source to destination. A switched network can serve many source–destination pairs by sharing links and intermediary devices.

A network must solve at least four problems:

- **Path:** which nodes and links should data traverse to reach its destination?
- **Resource allocation:** when multiple sessions need a link at the same time, how much capacity is allocated to each session?
- **Coordination / scheduling:** when data arrives faster than it can be transmitted, which packets does the device queue, drop, or prioritize?
- **Quality:** what targets must the network meet regarding throughput, latency, delay variation, and data loss rate?

A link with a nominal speed of 100 Mbit/s cannot transmit unlimited data. If multiple streams send data concurrently, total arrival rate can exceed link capacity. At that point, the network must coordinate resource usage. Circuit switching and packet switching offer two different ways of organizing that coordination.

## 2. Circuit Switching

**Circuit switching** establishes a logical communication channel between two endpoints before data transmission begins. While the connection exists, resources along the path are reserved for that connection according to a defined rule. When finished, the channel is released to serve other connections.

The traditional landline telephone network is a classic example. When a caller dials a number, the system sets up a connection path through telephone exchanges. Once established, both parties can communicate continuously; the capacity reserved for the call remains allocated even when one party is silent.

### Three Phases of a Circuit Connection

~~~mermaid
flowchart LR
    A["Connection request"] --> B["Circuit setup"]
    B --> C["Reserve resources along path"]
    C --> D["Continuous data transfer"]
    D --> E["Session ends"]
    E --> F["Release resources"]
~~~

1. **Setup:** the network determines a path from source to destination, verifies availability, and configures switching nodes along that path.
2. **Data transfer:** after the circuit is established, data flows over the resources reserved for the connection. Intermediary nodes do not need to re-decide the entire path for every data unit.
3. **Teardown:** when the session ends, the network reclaims the reserved time slots, frequencies, or logical resources.

### What Does Reserving Resources Mean?

A dedicated channel is not necessarily a single physical cable directly connecting two users. A system can share a physical medium by dividing its resources into logical slices and dedicating one slice to each connection.

| Technique | How resources are divided | Conceptual example |
|---|---|---|
| Frequency-Division Multiplexing (FDM) | Divides bandwidth into distinct frequency bands. | Each channel uses its own frequency band. |
| Time-Division Multiplexing (TDM) | Divides time into recurring slots; each channel is assigned its slot. | Channel A uses slot 1, channel B uses slot 2 in each cycle. |
| Wavelength-Division Multiplexing (WDM) | Uses different light wavelengths over the same optical fiber. | Multiple optical channels transmit together on one fiber. |

With synchronous TDM, a channel's slot may remain reserved cyclically even when that channel temporarily has no data. This provides predictability in capacity and transmission timing, but can waste resources when traffic is intermittent.

### Advantages and Limitations

**Advantages:**

- Once setup succeeds, resources are dedicated to the connection, making capacity predictable.
- No contention with other traffic on the resource slice allocated to the circuit.
- Latency and delay variation can be more stable when the system is properly engineered and load stays within expected limits.
- Well suited for continuous communication models with relatively steady data rates.

**Limitations:**

- Incurs setup delay before data transmission can begin.
- Connections may be rejected if no resources remain to reserve, even if other active channels are temporarily underutilized.
- Allocated resources can be wasted when users are silent or not transmitting data.
- Reserving resources per connection can be inflexible when user counts and traffic patterns fluctuate sharply.

A call may be blocked during the setup phase if no free channels remain. This is **call blocking** in circuit-switched networks; the blocking rate depends on load and the number of available channels. Once a circuit is established, the call typically retains its allocated resources until completion, according to network policy.

## 3. Packet Switching

**Packet switching** splits messages into small units called **packets**. Each packet carries a portion of data along with control information in its header, such as source address, destination address, protocol type, sequence number, or forwarding metadata depending on the protocol.

A router or switch receives the corresponding data unit (a packet at the network layer or a frame at the link layer), reads the necessary information, selects an outgoing port, and forwards it. Multiple streams can share a single link. Devices typically store data units in an output buffer when the link is busy and transmit them according to order or scheduling policy.

~~~mermaid
flowchart LR
    A["Sender A"] --> R1["Router 1"]
    B["Sender B"] --> R1
    R1 --> Q["Output queue"]
    Q --> L["Shared link"]
    L --> R2["Router 2"]
    R2 --> D["Receiver"]
    R1 -.-> N["Packets from multiple streams are interleaved"]
    N -.-> Q
~~~

### How a Packet Traverses the Network

1. The application creates the data to send.
2. Protocol layers encapsulate the data; the network layer constructs a packet with necessary addresses.
3. The sending device transmits the packet to the next node.
4. The router reads the header, looks up the forwarding table, and chooses an outgoing port.
5. If the outgoing port is busy, the packet may have to wait in a queue.
6. Subsequent nodes repeat forwarding until the packet reaches the destination network.
7. Protocols at the receiver process the packet and may reorder, detect data loss, or request retransmission if the protocol provides those mechanisms.

In datagram-based packet-switched networks like IP, each packet is forwarded based on its destination address and routing state at the time of processing. Packets belonging to the same stream often follow the same route, but there is no absolute guarantee that every packet must take the same path. When routing changes or multiple paths are available, packets can traverse different routes and arrive out of send order.

### Store-and-Forward

A common model is **store-and-forward**. A network node receives the entire packet, inspects the necessary parts, stores it in a buffer, and only then forwards it out the next port. This allows the node to inspect the packet and coordinate the outgoing port, though it adds transmission delay and potentially queuing delay.

Some devices can use early or cut-through forwarding under specific conditions. However, the store-and-forward model is useful for basic analysis because it clarifies how a packet occupies time on each link and may wait at each node.

### Two Organizational Models of Packet Switching

| Model | How it works | Characteristics |
|---|---|---|
| Datagram | Each packet is routed independently according to destination address. | No need to establish a fixed logical path beforehand; packets may take different routes. IP is a classic example. |
| Virtual circuit | The network establishes state or labels for a logical path; packets follow the defined path. | Has a logical setup phase, but data is still transmitted as packets. Not synonymous with a dedicated physical channel. |

A virtual circuit in a packet network does not automatically imply reserved bandwidth. Some technologies can combine virtual circuits with resource control or QoS, but having a logical path identifier alone does not turn it into traditional circuit switching.

### Advantages and Limitations

**Advantages:**

- Link capacity is shared flexibly among multiple streams.
- Streams occupy the link only when they have packets to transmit; intermittent traffic can utilize spare capacity left by other streams.
- Scales easily across diverse applications and communication models.
- The network can reroute when a link or node fails if alternate paths exist and routing protocols converge appropriately.

**Limitations:**

- Packets may wait in queues when multiple streams use the same outgoing port.
- Latency, jitter, and packet loss rate can vary with load.
- Packets may arrive out of order or be lost; higher-layer protocols may need to detect and handle this.
- Per-packet headers create overhead; devices must process and forward large numbers of packets.
- When traffic exceeds capacity for a sustained period, queues grow, packets are dropped, and performance degrades.

## 4. Resource Sharing and Statistical Multiplexing

A network link has finite speed, such as 1 Gbit/s. If only one stream uses the link, that stream can use nearly the full capacity minus overhead. When multiple streams are active simultaneously, they must share this capacity.

In packet switching, networks commonly use **statistical multiplexing**. Packets from multiple streams are placed into the same queue or into scheduled queues on the same outgoing port. When one stream pauses, another stream can use the idle capacity.

The strength of this sharing model comes from the nature of data traffic: many applications do not transmit continuously at peak speed. A user reading a web page may generate a burst of requests and then wait for a response; another machine can download a file during that idle interval. The network takes advantage of idle intervals rather than locking in capacity slices per session.

### Example of Statistical Multiplexing

Suppose a link has 10 Mbit/s capacity and carries three streams. The average rate and burst rate of each stream are:

- Stream A: average 2 Mbit/s, bursting up to 6 Mbit/s.
- Stream B: average 1 Mbit/s, bursting up to 5 Mbit/s.
- Stream C: average 2 Mbit/s, bursting up to 4 Mbit/s.

The combined average rate of the three streams is 5 Mbit/s, below the 10 Mbit/s link capacity. If their bursts do not frequently overlap, total traffic remains within the limit most of the time. Statistical multiplexing allows the streams to share each other's unused capacity.

However, if all three streams burst simultaneously for an interval, total traffic can reach 15 Mbit/s. At that moment, data arrives at the queue faster than the link can serve it. The queue grows until traffic subsides or the buffer fills; once the buffer is full, some packets are dropped.

This demonstrates that **average traffic below capacity does not guarantee the absence of congestion**. Overlapping bursts, buffer sizes, and scheduling policies also shape the actual behavior.

### Capacity, Throughput, and Utilization

The following terms should not be used interchangeably:

| Term | Meaning |
|---|---|
| Bandwidth / link capacity | Maximum bit rate that a link can transmit according to technical specifications. |
| Offered load | Total data rate presented to the resource to be served. |
| Throughput | Actual rate of data successfully transferred past a point or across the entire path. |
| Goodput | Useful application data rate, excluding headers, retransmissions, and protocol overhead. |
| Utilization | Fraction of time or capacity of a resource currently in use. |

If offered load consistently exceeds link capacity, not all incoming data can be sustained. The network must drop, delay, or throttle traffic. Useful throughput cannot grow indefinitely simply by pushing more data into an already saturated link.

### Packet Overhead

Each packet typically carries headers across multiple layers. If an application sends a small amount of data, headers can represent a substantial proportion relative to the payload. For instance, an Ethernet frame carrying an IP packet and a TCP/UDP segment contains control fields across multiple layers. Headers are essential for forwarding and processing, but they consume bandwidth and processing resources.

Splitting data into small packets enables flexible link sharing and reduces the time a large packet monopolizes a link. Conversely, increasing the number of packets can raise header processing overhead, table lookups, and interrupt or event handling costs on devices.

## 5. Delay in Packet-Switched Networks

The time a packet takes to travel from source to destination typically comprises several components. The basic model divides delay at each hop into four parts:

1. **Processing delay:** time a device spends inspecting headers, looking up forwarding tables, and performing necessary operations.
2. **Queuing delay:** time a packet waits for earlier packets to be transmitted.
3. **Transmission delay:** time required to push all bits of the packet onto the link.
4. **Propagation delay:** time for the signal to travel through the physical medium from one end to the other.

Transmission delay is approximated as:

\[
d_{\text{trans}} = \frac{L}{R}
\]

Where:

- \(L\) is the packet length in bits.
- \(R\) is the link rate in bits per second.

Propagation delay is calculated as:

\[
d_{\text{prop}} = \frac{d}{v}
\]

Where \(d\) is the length of the transmission path and \(v\) is the signal propagation speed in that medium. Propagation speed depends on the physical medium; it is not the same as the link bit rate.

End-to-end delay can be modeled as the sum of delays across nodes and links:

\[
D_{\text{end-to-end}} \approx
\sum_i \left(d_{\text{proc},i} + d_{\text{queue},i}
+ d_{\text{trans},i} + d_{\text{prop},i}\right)
\]

This is a simplified model for analysis. Protocols, paths, forwarding mechanisms, network load, and retransmissions can make real-world timing more complex.

### Transmission Delay Calculation Example

A 1,500-byte packet is sent over a 10 Mbit/s link. Ignoring overhead beyond the given packet size:

\[
L = 1.500 \times 8 = 12.000\ \text{bit}
\]

\[
d_{\text{trans}} = \frac{12.000}{10.000.000}
= 0,0012\ \text{s} = 1,2\ \text{ms}
\]

This means roughly 1.2 ms is required to push the entire packet onto a 10 Mbit/s link. This figure is not the total time for the packet to reach the destination. The packet may also incur propagation, processing, and queuing delays at nodes.

### Jitter and Packet Loss

**Jitter** is the variation in delay between packets or between consecutive data receptions. One packet may arrive after 20 ms, the next after 35 ms, and the following after 22 ms. For file transfers, buffers and reordering mechanisms can mask arrival time variation; retransmission recovers lost data, though it may extend completion time. For real-time voice or video, high jitter can cause choppy audio or uneven video if playback buffers cannot compensate.

**Packet loss** occurs when a packet fails to reach its destination or is dropped along the way. Causes include full buffers, transmission errors, failed devices, filtering policies, or route changes. UDP does not automatically guarantee retransmission; TCP includes mechanisms to detect lost data and retransmit according to protocol rules.

### Why Can Packets Arrive Out of Order?

In a datagram network, packets can encounter different queue levels or take different routes. A packet sent later may arrive before a packet sent earlier. Transport protocols like TCP use sequence numbers to reassemble the byte stream in order and manage retransmissions. Applications using UDP that require ordering must implement their own mechanism or rely on a higher-level protocol providing that feature.

## 6. Congestion and Queue Scheduling

**Congestion** occurs when total demand for a resource exceeds the serving capacity of one or more nodes or links. Congestion can happen at a router's outgoing port, an access link, a packet processor, a state table, or another limited network component.

When packets arrive at a queue faster than the service rate, queue length grows. Long queues increase latency; if the buffer becomes full, incoming or queued packets may be dropped depending on policy. Packet loss can cause transport protocols to retransmit data, further increasing load if proper control mechanisms are absent.

### FIFO

FIFO (*First In, First Out*) serves packets in order of arrival: the packet that arrives first is sent first. It is simple, easy to implement, and suitable for many scenarios. However, a stream sending many packets or large packets can occupy most of the service time, forcing other streams to wait.

### Priority Queuing

Priority queuing classifies traffic into classes and serves higher-priority classes first. This helps latency-sensitive voice or control packets get processed sooner. If high-priority classes continuously consume resources without bounds, lower-priority classes can suffer **starvation**.

### Fair Scheduling

Scheduling algorithms such as Round Robin or Weighted Fair Queuing (WFQ) share transmission opportunities across queues or streams. With weighted scheduling, one class can be granted a larger share of capacity than another according to policy. The goal is to control sharing and prevent a single stream from monopolizing all resources.

### Buffer Management and Packet Dropping

If packets are dropped only when the buffer is completely full, multiple TCP streams may react to packet loss and reduce their sending rates nearly simultaneously. Active queue management techniques can mark or drop packets before the buffer reaches capacity to signal congestion earlier. A classic example is RED (*Random Early Detection*); modern systems implement various other queue management algorithms.

### Flow Control and Congestion Control

These two mechanisms solve two different problems:

- **Flow control:** prevents the sender from overwhelming the receiver. The mechanism is typically based on the receiver's capacity or receive buffer space.
- **Congestion control:** adjusts sending rate to reduce the risk of overloading the network along the transmission path.

TCP implements both flow control, typically via the receive window, and congestion control, adjusting the congestion window based on network signals. Plenty of available memory at the receiver does not mean the network between both endpoints has sufficient capacity.

## 7. Quality of Service and Resource Guarantees

**Quality of Service (QoS)** is a set of mechanisms to classify, prioritize, regulate, or reserve resources for different types of traffic according to requirements. Different applications care about different attributes:

| Application | Typically critical attributes |
|---|---|
| Real-time voice and video conferencing | Low latency, low jitter, low packet loss. |
| Large file transfer | High throughput, reliability, and retransmission capability. |
| Interactive queries | Consistent and short response time. |
| Background backup | Good throughput, while higher latency is acceptable. |
| Network control packets | Reliability and timely processing. |

QoS can use packet classification, service class marking, priority queuing, weighted scheduling, shaping, policing, and admission control.

### Shaping and Policing

- **Traffic shaping:** smooths traffic by buffering and releasing data at a defined rate or pattern. Shaping reduces bursts but typically introduces waiting time.
- **Traffic policing:** measures traffic against a policy; packets exceeding thresholds may be dropped or re-marked.

Both mechanisms enforce traffic policies, but their reactions differ. Shaping delays packets to regulate rate; policing generally does not hold packets for later transmission.

### Admission Control

Admission control decides whether to accept a new stream or session based on available resources and service commitments. If the system is already near capacity, rejecting a new session can protect the quality of already accepted sessions. This idea relates to rejecting calls when no channels remain in circuit switching.

### QoS Does Not Create Extra Capacity

Prioritization only decides which packet is served first when resources are contended. It does not increase the physical speed of a link. If all classes send more than capacity, at least one class will experience delay, packet loss, or throttling. Achieving quality guarantees requires combining QoS with load control, spare capacity, admission control, and consistent configuration across the entire path.

## 8. Comparing Circuit Switching and Packet Switching

| Criterion | Circuit switching | Packet switching |
|---|---|---|
| Setup | Typically requires establishing a circuit before transmission. | Datagram networks can send packets without setting up a dedicated path first. |
| Resources | Reserves a slice of resources for the connection during the session. | Shares links across streams based on demand and policy. |
| Transmission unit | Continuous bit stream over an established channel. | Packets containing headers and payloads. |
| Capacity utilization | Can waste capacity when a reserved channel has no data. | Exploits gaps between bursts from multiple streams. |
| Latency | Has setup time; afterward can be more predictable when resources are stably reserved. | No dedicated circuit setup in datagram mode, but queuing delays and jitter can occur. |
| Under high load | May reject new connections when channels are exhausted. | Queues grow, latency rises, and packets may drop under overload. |
| Routing | Logical path is typically kept for the session. | Datagram paths can change with routing and network state. |
| Typical example | Traditional circuit-switched telephone networks. | The IP-based Internet. |

This table should not be read as an absolute boundary across every technology. Modern networks can use packets at one layer and reserve resources at another. A packet network can provide QoS or virtual circuits; an optical system can use wavelength multiplexing to create logical channels. What matters is identifying **at which layer resources are reserved, at which layer packets compete to share a link, and what commitments are actually enforced**.

## 9. Practical Example: Voice Call and File Download

Consider two applications sharing an access link:

- A voice call needs to send audio samples at steady intervals. If a packet arrives too late, the application may miss playback even if the data eventually arrives.
- A file download needs to transfer all data accurately and can tolerate longer transfer times. A reliable protocol can retransmit lost segments.

### With Circuit Switching

The network sets up a circuit with dedicated resources for the call. When the speaker is silent, the allocated resources may remain held. If no channels are free, a new call may be rejected upfront. In return, an active call has predictable capacity according to channel configuration.

### With Packet Switching

Voice packets and file download packets can traverse the same link. When the file download sends many packets continuously, voice packets may wait in the queue. If the queue grows too long, voice experiences increased latency and jitter. The network can classify voice packets into a priority queue or assign appropriate weights while constraining background traffic to protect user experience.

This example shows that packet switching is flexible in sharing resources, yet the quality of time-sensitive applications depends on queue management, QoS, and congestion control. Simply marking packets as "high priority" at one router is insufficient if other nodes along the path do not apply compatible policies.

## 10. Capacity and Queuing Problem

Suppose a link has 10 Mbit/s capacity. Over a short interval, two streams send data at the following rates:

- Stream A: 8 Mbit/s.
- Stream B: 6 Mbit/s.

The total arrival rate is 14 Mbit/s, exceeding the 10 Mbit/s capacity. If this persists, the queue grows at approximately 4 Mbit/s before accounting for overhead and drop policies. A finite buffer will fill up unless traffic is throttled or load decreases.

If the average rates of A and B are 3 Mbit/s and 2 Mbit/s respectively, their combined average is only 5 Mbit/s. When the two streams do not frequently burst simultaneously, the link can serve them effectively. Even so, overlapping bursts can still create temporary queues.

A simple way to model queue behavior:

~~~text
Rate of queue change
    = incoming data rate - served data rate
~~~

If the arrival rate is lower than the service rate, the queue tends to shrink. If the arrival rate exceeds the service rate, the queue grows until traffic changes or the buffer fills. In practice, varying packet sizes, multiple queues, and scheduling policies make the dynamics more complex.

### A Transmission Time Calculation

Suppose an application needs to send 8 MB of data over a 10 Mbit/s link. Using the convention 1 MB = 1,000,000 bytes and ignoring all overhead, the ideal transmission time is:

\[
T = \frac{8 \times 8.000.000}{10.000.000}
= 6,4\ \text{s}
\]

Actual time is typically longer due to headers, acknowledgments, retransmissions, rate limits on other hops, queuing delays, and processing overhead. If 10 Mbit/s is the capacity of a shared link, the speed received by one application also depends on other streams and sharing policies.

## 11. Real-World Technologies Combine Multiple Mechanisms

The two switching models explain core principles, while real-world networks are typically layered and combine multiple techniques.

- **Ethernet:** Ethernet switches forward frames based on MAC addresses within a link-layer domain. Multiple streams can contend for capacity on an outgoing port or shared link; switches may implement queues and QoS policies.
- **IP:** routers forward packets based on IP addresses and routing tables. The IP datagram model does not require establishing a dedicated channel per stream before sending.
- **TCP and UDP:** transport protocols providing different communication semantics over packet networks. TCP provides a reliable, ordered byte stream with congestion control; UDP provides a simple datagram service, leaving applications to decide on additional mechanisms if needed.
- **MPLS:** uses labels to forward packets along label-switched paths. Label-switched paths can support traffic engineering and QoS; having a label path does not automatically mean bandwidth is reserved.
- **Optical networks:** can use WDM to carry multiple wavelength channels over one optical fiber while higher layers continue transmitting packetized data.
- **Cellular networks:** can use radio resources scheduled across time, frequency, and resource units; packet flows are dynamically allocated based on radio conditions and QoS policies.

Therefore, when analyzing a service, examine each layer: what data the application creates, what guarantees the transport layer provides, how the network layer routes packets, how the link layer shares the medium, and what capacity the physical layer offers.

## 12. Common Misconceptions

- **Assuming circuit switching always means a dedicated physical wire:** resources can be divided into time slots, frequency bands, or wavelengths; a circuit is the logical slice of resources reserved for a session.
- **Assuming packet switching never has setup:** IP datagram networks do not need per-flow path setup, but other protocols can establish state or logical paths.
- **Equating virtual circuits with circuit switching:** virtual circuits still transmit packets and do not inherently reserve physical capacity.
- **Assuming average throughput below capacity prevents congestion:** overlapping bursts can still fill queues over short intervals.
- **Confusing transmission delay with propagation delay:** transmission delay depends on packet size and bit rate; propagation delay depends on distance and medium.
- **Assuming QoS increases bandwidth:** QoS classifies and coordinates how available capacity is used; it does not increase physical capacity.
- **Confusing flow control with congestion control:** flow control protects the receiver; congestion control protects the network along the path.
- **Assuming TCP eliminates packet loss entirely:** TCP can detect and retransmit lost data, but doing so consumes time and resources; applications still experience latency impacts.

## 13. Self-Check Questions

Try explaining or calculating the following scenarios:

1. Why do circuit-switched networks require a setup phase before transmitting data?
2. If a TDM channel is reserved for a call while the user is silent, how can that resource be utilized?
3. Why does statistical multiplexing utilize capacity well when traffic from multiple applications is intermittent?
4. A router with a 20 Mbit/s outgoing port receives a combined traffic rate of 25 Mbit/s for several seconds. How does the queue tend to change?
5. A 2,000-byte packet traverses an 8 Mbit/s link. Approximately how long is the packet transmission delay if overhead is ignored?
6. Why might voice packets require queue priority over file download packets?
7. Distinguish flow control from congestion control using an example.
8. Does a virtual circuit in a packet network necessarily guarantee capacity? Why or why not?
9. Why is configuring QoS only on the first router unlikely to guarantee end-to-end quality?
10. In real-world networks, at which layers do Ethernet, IP, TCP/UDP, and optical networking operate?

If you can explain how resources are reserved or shared, predict what happens when load exceeds capacity, and distinguish the types of delay, you have grasped the core principles of both switching models.

## Conclusion

Circuit switching establishes a logical channel and reserves resources for a communication session for the duration of the connection. This makes capacity and quality predictable once a connection is admitted, but can waste resources when traffic is intermittent and reject new sessions when channels are exhausted.

Packet switching splits data into packets and allows multiple streams to share links. Statistical multiplexing exploits idle intervals, making networks flexible and efficient under fluctuating traffic. In return, packets may wait, be dropped, or arrive out of order; networks need queuing, scheduling, congestion control, and QoS to manage sharing.

By understanding the relationship between capacity, offered load, queues, latency, and service policies, learners can explain why a fast link can still exhibit high delay, why real-time calls require different scheduling from file transfers, and how network layers coordinate to serve many applications simultaneously.
