# Computer Networks, Network Nodes, Links, Interfaces, and Transmission Media

In the **Computer Science System Foundations** module, knowledge of computer networks helps learners understand how systems exchange data and coordinate across varying distances. This content connects hardware, operating system, and storage foundations with topics on protocols, network programming, virtualization, containers, and distributed systems. To explain how a data packet travels from a program on one machine to a service on another, it is first necessary to understand the physical and logical components that make up a network.

A computer network is not merely a collection of devices connected by cables. A network consists of **network nodes** capable of sending, receiving, or forwarding data; **network interfaces** that allow nodes to participate in the network; **links** connecting those interfaces; and **transmission media** carrying signals between them. These components coordinate according to shared rules so that data can traverse one or more hops to reach its destination.

## Learning Objectives

After this lesson, learners will be able to:

- Explain what a computer network is and how networks support resource exchange.
- Distinguish between end hosts and intermediary nodes in a network.
- Distinguish between network devices, network interfaces, links, and transmission media.
- Describe how data travels across multiple links and intermediary nodes to reach its destination.
- Identify types of wired and wireless transmission media and several characteristics that affect data transmission.
- Distinguish bandwidth, throughput, latency, jitter, and packet loss at a conceptual level.
- Read a simple network diagram and identify the components along the data path.

## 1. What Is a Computer Network?

A **computer network** is a collection of devices and systems connected to exchange data according to shared rules, commonly called **protocols**. Devices may reside in the same room, a single building, across multiple cities, or in different countries. Geographic scope varies, but the fundamental goal remains enabling components to communicate.

Networks support many familiar activities:

- Users accessing websites or using online applications.
- Computers sending documents to a shared printer.
- Servers reading data from storage systems over the network.
- Services exchanging information to fulfill a user request.
- Machines in a cluster coordinating job processing or replicating data.

A network requires a path for signals to travel, participants that send or receive signals, and rules so that parties understand the data. Simply having a cable connecting two machines is not enough to guarantee communication: both ends also need compatible interfaces, proper configuration, and shared protocols.

Computer networks are the foundation of distributed systems. In a distributed system, multiple independent computers coordinate to provide a service or process a workload. Those machines do not share a single main memory; they exchange messages over the network. Consequently, latency, disconnections, and individual node failures can all affect overall system operation.

## 2. Network Nodes: Devices Participating in Data Exchange

A **network node** is a device or connection point that plays a role in sending, receiving, or forwarding data on a network. Depending on the architecture, a node may be a personal computer, server, phone, printer, switch, router, wireless access point, or embedded device.

Network nodes can be divided into two main functional groups:

| Node group | Role | Examples |
|---|---|---|
| End host | Generates outgoing data or receives data intended for applications on the device | Laptop, phone, server, network printer |
| Intermediary node | Connects network segments and forwards data to the next hop | Switch, router, certain firewall or gateway devices |

A web server is an end host because it runs an application that generates responses to requests. A router is an intermediary node because it receives data packets on one interface and decides to forward them out another interface. A single device may perform multiple functions depending on its software and configuration.

A network node does not necessarily have only one connection. A computer may have an Ethernet port, a Wi-Fi interface, and virtual network interfaces. A router typically has multiple interfaces to connect different networks. Each interface is a separate network participation point, even though they belong to the same physical device.

This helps distinguish a **device** from a **node or logical connection point**. When reading a diagram, identify which devices are participating, what interfaces each device has, and which interfaces data is forwarded through.

## 3. Network Interfaces: A Node's Connection Point

A **network interface** is a hardware or logical component that enables a device to send and receive data over a network. On a computer, a network interface may be associated with an Ethernet controller, a Wi-Fi adapter, or a virtual network device created by the operating system or virtualization software.

A network interface typically performs the following functions:

- Connects the device to a transmission medium, such as copper cable, fiber-optic cable, or radio waves.
- Transfers data between the computer system and the network in the format used by the link technology.
- Provides identification or configuration information required to communicate on the network.
- Reports the operational state of the link, such as connected, signal lost, or unconfigured.

A physical Ethernet interface is typically associated with a network interface controller (NIC) and a physical port. A Wi-Fi interface uses a radio transceiver to exchange data with an access point or peer device. A virtual interface can connect a virtual machine or container to a logical network without needing a separate physical port for each virtual machine or container.

### Interface Addressing and Configuration

To ensure data is delivered to the right place, interfaces and devices need appropriate identification or routing information. In subsequent topics, learners will explore link-layer addresses, IP addresses, subnet masks, and default gateways in greater depth. At the foundational level, remember that a single device can have multiple interfaces, and each interface can have its own network configuration.

For example, a laptop may simultaneously have:

- An Ethernet interface connecting to a local network via cable.
- A Wi-Fi interface connecting to the same local network via radio waves.
- A loopback interface allowing programs on the machine to communicate with the machine itself.
- Virtual interfaces serving virtual machines, VPNs, or containers.

Interface names in an operating system are how the OS manages and configures connection points. Names such as `eth0`, `enp3s0`, `wlan0`, or `lo` depend on the operating system and naming conventions; do not assume all machines use the same names.

**A network interface is not synonymous with an application.** Applications produce or consume data; the operating system passes data through the network stack; the network interface is the point where data is sent to or received from the network.

## 4. Network Links: Connections Between Interfaces

A **network link** is a connection that allows two or more interfaces to exchange data across a network segment. A link may be formed by copper cable, fiber-optic cable, radio waves, or a logical connection mechanism. In many cases, a link connects two adjacent interfaces; in a shared environment, multiple devices can participate in the same transmission medium.

Distinguish three closely related concepts:

| Concept | Meaning | Example |
|---|---|---|
| Network interface | Point where a node sends and receives data | Ethernet port on a computer |
| Link | Connection relationship between interfaces or participants on a network segment | Ethernet connection from a computer to a switch |
| Transmission medium | Physical substance or space through which signals travel | Copper cable, optical fiber, air |

Links typically have important characteristics such as nominal speed, transmission mode, supported distance, error rate, and how devices share access to the medium. Two interfaces may be directly connected via a point-to-point link or participate together in a multipoint medium.

### Point-to-Point Links and Shared Media

With a **point-to-point** link, the transmission path directly connects two ends. An example is a dedicated fiber-optic line between two network devices.

With a **multipoint or shared medium**, multiple devices are capable of transmitting over the same medium. Wi-Fi is a familiar example: multiple devices within coverage share a radio channel and must coordinate transmission access. Legacy Ethernet using coaxial cable could also share a physical medium segment.

A link describes only a single connection hop. The path from a source machine to a remote destination machine may consist of multiple links chained together through intermediary nodes. Therefore, a single link is not necessarily the entire end-to-end path.

## 5. Transmission Paths and Transmission Media

The **transmission medium** is the physical environment through which signals carrying data propagate. Signals may be voltage variations on copper wire, light pulses inside an optical fiber, or electromagnetic waves propagating through space.

The two main categories of media are wired and wireless.

### Wired Media

**Twisted-pair copper** cable is commonly used in Ethernet networks in offices and homes. Pairs of conductors are twisted together to reduce the effects of electromagnetic interference. Copper cable is convenient, easy to deploy, and commonly used to connect computers to switches or routers.

**Coaxial cable** has a conductive core, an insulating layer, and a shielding layer. This type of cable was once common in certain local area networks and is still used in systems such as cable television.

**Fiber-optic cable** transmits data using light through glass strands or optical materials. Optical fiber supports long distances and high speeds, and is largely immune to electromagnetic interference. It is commonly used for backbones between server rooms, buildings, data centers, and geographic regions.

### Wireless Media

Wireless networks transmit signals using electromagnetic waves through space. Wi-Fi, cellular networks, and short-range radio technologies are common examples. Their advantage is that devices can move freely without pulling cables to each point of use. However, link quality can vary with distance, obstacles, interference from other devices, number of users, and radio conditions.

Wireless does not mean no wired infrastructure is needed. A Wi-Fi access point typically connects back to a switch or router via Ethernet or optical fiber; data may travel across many wired segments before reaching a wireless end device.

### Factors Affecting Signals

Signals degrade as they propagate through a medium. Common factors include:

- **Attenuation:** signal strength decreases with distance and medium characteristics.
- **Noise / Interference:** unwanted signals that make it harder to distinguish the actual data.
- **Distortion:** changes in signal shape during transmission, which can make data recovery difficult.
- **Obstacles and reflection:** particularly important in wireless transmission, where walls, metal, and terrain can alter propagation paths.
- **Bit errors:** one or more received bits differ from the transmitted bits; error-detection mechanisms can help identify corrupted data frames.

Network design must select appropriate cable types, transceivers, and distances for the deployment environment. There is no single optimal medium for every situation: cost, speed, stability, distance, mobility, and installation conditions all influence the choice.

## 6. How Data Travels Through a Network

When an application sends data, the data passes through several system components before reaching the transmission medium. At a high level, the process unfolds as follows:

1. The application generates the data to be sent, such as the content of a request to a server.
2. The operating system's network stack processes the data according to the corresponding protocols and encapsulates it into appropriate units.
3. The data is passed to the appropriate network interface.
4. The interface and network hardware transmit signals onto the link.
5. Intermediary nodes receive the data, process the necessary control information, and forward it over the next link.
6. The destination node receives the data and passes it up through its network stack to the destination application.

The diagram below illustrates a simple path through a switch and a router:

```mermaid
flowchart LR
    A[Source machine<br/>End host] --> AI[Network interface A]
    AI -->|Link 1| S[Switch<br/>Intermediary node]
    S -->|Link 2| R[Router<br/>Intermediary node]
    R -->|Link 3| BI[Network interface B]
    BI --> B[Destination machine<br/>End host]
```

In practice, a path may include many switches, routers, access points, and different transmission segments. The source and destination machines do not need a direct physical link between them. Intermediary nodes forward data according to control information and network rules.

### Frames, Packets, and Messages

Network layers can divide data into different units. At an introductory level, you may encounter the following terms:

- **Message:** data that the application wants to exchange.
- **Packet:** a data unit handled at the network layer, typically carrying addressing information to traverse networks.
- **Frame:** a data unit transmitted over a single link at the data link layer.
- **Bit:** a binary unit encoded into signals for transmission over the medium.

These terms belong to different layers or contexts. A network packet can be placed inside a frame when transmitted across a link. When passing through a router onto another link, the packet may be enclosed in a new frame suited to the next link. Thus, the wrapper information around the data can change hop by hop, while the end-to-end data continues toward its destination.

## 7. Switched Networks and Multi-Hop Paths

In modern networks, data is typically divided into packets and forwarded across network nodes. This model is called **packet switching**. Each packet carries the information needed for the network to process and forward it to the next hop. Packets belonging to the same exchange may travel along the same path or different paths, depending on network design and state.

Two common types of intermediary devices have distinct roles:

- **Switches** typically forward data frames within a local network based on link-layer information. They connect multiple devices or network segments within the same link domain.
- **Routers** forward data packets between networks based on addressing information and routing tables. They connect networks with different scopes or configurations.

A switch is not simply a passive signal splitter; it receives data and decides which port to forward it out of. Likewise, a router does not merely amplify signals; it processes network information to select the next hop. Details about Ethernet, IP, and routing protocols are covered in more advanced sections.

A **network path** is the sequence of links and intermediary nodes that data traverses from source to destination. A path can change when a link fails, a device goes down, or the network updates routing information. This explains why two accesses to the same server may traverse different routes.

## 8. Transmission Speed and Connection Quality

To evaluate a link or network path, it is necessary to distinguish several commonly cited metrics.

| Metric | Meaning | Common units |
|---|---|---|
| Bandwidth or link speed | Maximum data rate a link is designed or configured to transmit per unit of time | bit/s, Mbps, Gbps |
| Throughput | Actual amount of data successfully passing through per unit of time | bit/s or byte/s |
| Goodput | Rate of useful application data actually received, excluding headers, retransmissions, and protocol overhead | bit/s or byte/s |
| Latency | Time taken for data to travel from sender to receiver according to a defined measurement | ms, µs |
| Jitter | Variation in latency between consecutive transmissions or packets | ms, µs |
| Packet loss rate | Proportion of transmitted packets that fail to reach the destination within a measurement interval | percentage or packet count |

These metrics describe different aspects. A link with a high nominal speed can still yield low throughput if many devices share the resource, signals experience errors, or intermediary devices are overloaded. A real-time interactive application may be more sensitive to latency and jitter than to maximum speed alone.

### Components of Latency

End-to-end latency can consist of several components:

- **Processing delay:** time a device takes to inspect headers, make decisions, and process data.
- **Queuing delay:** time data waits to be transmitted or processed by an intermediary device.
- **Transmission delay:** time required to push all bits of the data onto the link. For a fixed data size, higher link speeds generally reduce this component.
- **Propagation delay:** time for the signal to travel through the medium. It depends on distance and the propagation speed of the signal in that medium.

For example, transmitting a 1 MB file over a 100 Mbps link has an ideal transmission time of approximately:

\[
\frac{1\ \text{MB} \times 8\ \text{Mbit/MB}}{100\ \text{Mbit/s}} = 0{,}08\ \text{s}
\]

This calculation assumes 1 MB equals 1,000,000 bytes and excludes protocol headers, setup time, congestion, retransmissions, or other limits. Actual download times are typically longer. Increasing link speed reduces the time to push bits onto the medium, but it does not eliminate propagation delay or processing time at nodes.

## 9. Network Structure and Scope

Networks can be classified by scope, purpose, and connectivity. Common names include:

- **PAN (Personal Area Network):** a personal network over a short range, such as connecting a phone to headphones.
- **LAN (Local Area Network):** a local network within a home, office, server room, or limited area.
- **WLAN (Wireless LAN):** a local area network using wireless connections, typically based on Wi-Fi.
- **WAN (Wide Area Network):** a wide-area network connecting networks or sites across large distances.
- **Internet:** the global internetwork connecting many independent networks using shared protocols.

The boundary between network types is not always defined by a fixed distance. Classification also depends on administrative control, technology, and deployment goals. For example, an enterprise may operate multiple LANs across branch offices and interconnect them over WAN infrastructure.

### Topology

**Topology** describes how nodes and links are arranged. Basic forms include:

| Topology | Characteristics | Notes |
|---|---|---|
| Point-to-point | Two nodes directly connected to each other | Easy to visualize and manage for a dedicated connection |
| Star | End nodes connect back to a central node | Common in switch-based LANs; the central node plays a critical role |
| Bus | Multiple nodes share a single main transmission line | Prone to contention on the shared medium; common in legacy technologies or specialized systems |
| Ring | Each node connects to adjacent nodes forming a loop | Forwarding and fault handling depend on the specific technology |
| Mesh | Many nodes have multiple redundant connection paths | Increases availability of alternate routes at higher link and management cost |

Physical topology describes how cables and devices are physically laid out. Logical topology describes how data actually flows or how devices perceive connectivity relationships. These two topologies can differ. For instance, a network may have a physical star topology while organizing multiple separate logical networks over the same switch infrastructure.

## 10. Example: Data From a Home Computer to a Server on the Internet

Suppose a user opens a browser on a laptop and visits a website. A high-level path may include:

1. The browser creates a request and passes the data to the operating system's network stack.
2. The operating system selects the Wi-Fi interface connected to the home network.
3. The Wi-Fi interface transmits signals to the wireless access point, often integrated into the home router.
4. The router forwards data from the home network to the Internet Service Provider (ISP) equipment.
5. The data traverses multiple routers and links belonging to the ISP or transit networks.
6. A router at the destination network forwards the data to the server's network.
7. The server's network interface receives the data and passes it up through the operating system to the web application.

The return path for the response also traverses interfaces and links. The return route may differ from the outbound route. In practice, DNS may be used to look up the server's address, while TCP or QUIC and IP participate in transporting the data; these mechanisms will be covered in detail in the lessons on network protocols.

This example shows multiple layers of components working together: the application creates data, the operating system handles protocols, the interface connects the machine to a link, the transmission medium carries signals, and intermediary nodes move data across multiple hops.

## 11. How to Read and Analyze a Network Diagram

When reading a network diagram, follow this sequence:

1. **Identify nodes:** locate end hosts, servers, switches, routers, access points, and other devices.
2. **Identify interfaces:** find the connection points on each device; note that one device can have multiple interfaces.
3. **Trace links:** connect interfaces across each network segment and identify the transmission medium if shown on the diagram.
4. **Trace the path:** follow the links and intermediary nodes from source to destination.
5. **Identify potential points of failure:** a broken link, disabled interface, or failed intermediary node can disrupt one or more paths.
6. **Evaluate characteristics:** consider speed, latency, shared media, interference, and availability of redundant paths.

When troubleshooting connectivity failures, determine the scope of the fault before changing configurations. For example, if a computer cannot reach a server, check the local interface status, connectivity to the access point or switch, reachability to the router, and the state of subsequent hops. An active link proves only one segment of the path; it does not guarantee that the entire end-to-end connection works.

## 12. Common Misconceptions

**Treating a device and an interface as the same thing.** A device is a physical or logical system; an interface is the point where the device participates in a network. One machine can have multiple interfaces.

**Treating a link as the entire path.** A link describes connectivity over a single hop. An end-to-end path typically consists of multiple links and intermediary nodes.

**Treating transmission media and links as identical concepts.** A transmission path or medium carries signals; a link describes the connection between participants and may include the operational rules of that connection.

**Assuming nominal speed equals the speed the application receives.** Throughput and goodput are also affected by protocol headers, resource contention, errors, retransmissions, and processing time.

**Assuming Wi-Fi connects every device directly to the Internet.** Wi-Fi is usually only the wireless hop between a device and an access point. Data may still pass through switches, routers, and many wired links before reaching a server.

**Assuming an active link guarantees the application is reachable.** A physical or link connection may be up while addressing, routing, name resolution, or application services still have errors.

## Key Takeaways

Computer networks allow devices to exchange data according to shared protocols. A network node is a component that participates in sending, receiving, or forwarding data; a network interface is a node's connection point; a link connects interfaces; and a transmission medium carries signals across each hop. An end-to-end path typically combines multiple links and intermediary nodes. When analyzing a network, consider both the connection structure, the transmission medium, and characteristics such as speed, throughput, latency, jitter, and packet loss. This forms the foundation for learning Ethernet, IP, TCP, UDP, and network programming.
