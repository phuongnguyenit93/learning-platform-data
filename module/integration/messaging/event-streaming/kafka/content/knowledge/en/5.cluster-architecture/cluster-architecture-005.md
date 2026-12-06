# Data plane, control plane, and listener types

An Apache Kafka cluster must both transfer event data at high throughput and maintain metadata so brokers and clients know where data lives. These two groups of responsibilities are commonly described as the **data plane** and **control plane**. Understanding the boundary between them helps operators analyze produce/fetch flows, broker failures, leader changes, and network configuration.

Listeners are network endpoints that a broker or controller opens to accept connections. A cluster can provide endpoints for applications, endpoints for inter-broker communication, and dedicated endpoints for KRaft controllers. Proper listener configuration must simultaneously ensure the process can bind the address, clients receive reachable advertised addresses, and the security protocol matches each connection type.

This lesson explains how the data plane and control plane coordinate, the role of KRaft controllers, how clients discover metadata, common listener types, and how to organize endpoints for internal, external, or Docker environments.

## Learning objectives

After this lesson, learners can:

- Distinguish produce/fetch data flows from Kafka cluster metadata management flows.
- Describe the roles of brokers, the active controller, and the controller quorum in KRaft.
- Explain why the controller does not directly handle every produced or fetched record.
- Distinguish listeners from advertised.listeners and describe the metadata discovery process.
- Identify client listeners, inter-broker listeners, and controller listeners.
- Choose suitable endpoints and security protocols for internal networks, external networks, and container environments.
- Diagnose common connection errors caused by advertising unreachable hostnames or ports.

## 1. Two groups of responsibilities in a Kafka cluster

### Data plane: transferring and storing records

The data plane is Kafka's data-processing path. Typical activities include:

- Producers sending ProduceRequest to the broker acting as partition leader.
- Brokers appending record batches to partition logs.
- Follower replicas fetching data from the leader for replication.
- Consumers sending FetchRequest to a broker holding a suitable replica and reading records by offset.
- Clients exchanging data and metadata over established network connections.

For example, a producer sends an OrderCreated event to topic orders.events. After identifying the partition leader, the producer sends the request to that broker. The broker validates the request, appends the batch to its local log, and responds per the acknowledgment configuration. Follower replicas continue fetching data from the leader to maintain copies.

### Control plane: managing cluster state and metadata

The control plane manages information describing the Kafka cluster, such as:

- Which brokers and controllers are cluster members.
- Which topics exist and which partitions each topic has.
- Which partition has which leader, and which replicas belong to the ISR.
- Topic configurations and metadata changes.
- Electing or switching leaders when cluster state changes.
- Metadata state stored and synchronized within the KRaft quorum.

In the KRaft architecture, the controller quorum uses the Raft consensus mechanism to maintain the metadata log. One active controller processes metadata changes; the remaining controller voters participate in maintaining metadata copies and electing an active controller when needed. Brokers receive updated metadata to know how to serve data requests.

The relationship can be illustrated as follows:

~~~mermaid
flowchart TB
    subgraph CP["Control plane - KRaft"]
      A["Admin / broker request"] --> C["Active controller"]
      C <--> Q["Controller quorum<br/>metadata log"]
      C --> M["Updated metadata"]
    end
    subgraph DP["Data plane - Brokers"]
      P["Producer"] --> L["Partition leader"]
      L --> F["Follower replicas"]
      L --> U["Consumer"]
    end
    M --> L
    M --> F
    M --> P
    M --> U
~~~

Control plane and data plane are a classification of responsibilities, not necessarily two completely separate physical networks. They can use different endpoints and networks to restrict access, but network separation must be explicitly designed and configured.

## 2. Produce/fetch flows and the role of the broker

A broker is a Kafka process that serves client requests, stores partition replicas, and participates in internal cluster communication. Within a partition, the leader is the replica that receives writes and typically serves reads; followers fetch data from the leader to keep up with the log.

Typical produce flow:

1. Producer connects to a bootstrap broker.
2. Client fetches topic metadata and determines the broker holding the target partition's leader.
3. Producer sends ProduceRequest to the broker leader.
4. Leader appends record batches to the partition log.
5. Follower replicas fetch data from the leader via replication.
6. Leader responds to the producer based on acks configuration and ISR status.

Typical fetch flow:

1. Consumer connects to a bootstrap broker and fetches metadata.
2. Consumer determines the broker holding the leader of its assigned partitions.
3. Consumer sends FetchRequest to the appropriate broker.
4. Broker returns records matching the fetch offset position.
5. Consumer processes records and commits offsets per application policy.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Bootstrap broker
    participant L as Partition leader
    participant F as Follower
    participant C as Consumer

    P->>B: Connect to bootstrap and request metadata
    B-->>P: Metadata: partition leader
    P->>L: ProduceRequest
    L->>L: Append record batch
    F->>L: Fetch replication data
    L-->>P: ProduceResponse per acks
    C->>B: Connect to bootstrap and request metadata
    B-->>C: Metadata: partition leader
    C->>L: FetchRequest from offset
    L-->>C: Record batch
~~~

Producers and consumers do not need to send every record through a central broker. Once metadata is obtained, the client connects directly to the broker corresponding to the partition it needs to write or read. This is one reason Kafka can scale load across partitions and brokers.

### A broker is not synonymous with the controller

Brokers serve data and certain service-level coordination roles. For example, the consumer group coordinator manages membership, assignments, and committed offsets of a group; the transaction coordinator manages producer transaction state. These coordinators are broker-side roles, not the KRaft controller.

The KRaft controller manages cluster-level metadata. It does not receive every application record to write to partitions, nor does it handle heartbeats for every consumer group in place of the group coordinator.

This distinction helps isolate failures. For example:

- A producer unable to write to a partition leader may indicate a data path, leader, or client connection issue.
- A consumer group continuously rebalancing may relate to membership, heartbeats, polling, or the group coordinator.
- Inability to create topics or metadata failing to update may relate to the controller quorum or control path.
- A controller losing quorum can stall metadata changes, even though some active produce/fetch flows can still continue within the limits of existing metadata.

## 3. KRaft controller and metadata propagation

In KRaft, the controller quorum maintains cluster metadata using a metadata log. One controller acts as the active controller to process metadata changes; the remaining voters participate in consensus and replicate the log. When the active controller fails, the quorum elects a new controller if majority conditions remain satisfied.

Several changes managed by the controller:

- Creating or deleting topics.
- Adding partitions and updating related metadata.
- Changing replica assignments and leader states.
- Registering brokers and tracking disconnected brokers.
- Updating configurations and administrative metadata per supported APIs.

When metadata changes, brokers must receive the new state to serve clients accurately. For example, when a partition leader moves from broker 1 to broker 2, updated metadata lets clients refresh their state and send subsequent requests to broker 2.

The controller quorum is not on the per-record path of applications. However, the control plane remains critical for long-term operations: if the quorum cannot make progress, metadata changes, administrative operations, and certain recovery processes can be impacted.

### Controller listener

The controller listener is the endpoint dedicated to inter-controller communication and broker-to-controller connections in KRaft. It is declared using controller.listener.names. On controller nodes, the corresponding listener must be bound in listeners; broker-only nodes reference the controller listener name to connect to controllers without needing to bind that controller endpoint as a client listener.

The controller listener should reside on an administrative network or a trusted internal network. Do not advertise the controller endpoint to producer/consumer applications. Normal clients connect via client listeners.

In the separated-roles model:

- Controller nodes run process.roles=controller and open the controller listener.
- Broker nodes run process.roles=broker, open client and inter-broker listeners, and connect to controllers over the configured controller listener.
- Combined nodes run both broker and controller roles, so they must bind listeners corresponding to both roles.

Quorum configuration and how controllers bootstrap depend on the Kafka version and the quorum mode in use. Use configuration templates matching the exact cluster version rather than copying a quorum configuration verbatim from another environment.

## 4. Listeners are Kafka's network endpoints

A listener defines the address and port that a Kafka process binds to accept connections. Each listener has a name and is mapped to a security protocol.

Listener names are usually chosen by operators, for example:

- CLIENT: producer/consumer applications.
- INTERNAL: internal communication between brokers.
- EXTERNAL: clients outside the internal network or via a load balancer.
- CONTROLLER: KRaft controller communication.

The names above are deployment conventions, not a fixed mandatory list imposed by Kafka. What matters is that all involved nodes understand the same listener names and configure the proper protocols.

### How do listeners and advertised.listeners differ?

These two properties solve two separate problems:

| Property | Function | Example |
|---|---|---|
| listeners | IP/hostname and port the process binds to accept connections | INTERNAL://0.0.0.0:9092 |
| advertised.listeners | Address the broker publishes in metadata for clients to connect after bootstrapping | INTERNAL://kafka-1.kafka.svc:9092 |

0.0.0.0 can be used as a bind address to listen on suitable IPv4 interfaces, but it is not an address clients can use to connect. The advertised address must be a hostname or IP resolvable and reachable from the client's network.

If advertised.listeners is not configured, Kafka may use the listener address as the advertised address according to default rules. This can work in some simple environments, yet easily causes errors when brokers run inside containers, behind NAT, or across multiple access networks.

### Why can bootstrap succeed while the client still fails?

A bootstrap broker is only the initial entry point. The client connects to one or more addresses in bootstrap.servers, fetches metadata, and then connects directly to the broker designated by metadata as the partition leader or coordinator.

Therefore, reaching the bootstrap port is insufficient to prove the cluster is accessible from the client. If metadata advertises kafka-1.internal:9092 but the client machine cannot resolve that hostname, the client may bootstrap successfully and then fail when producing or fetching data.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Seed as Bootstrap broker
    participant Leader as Broker leader

    App->>Seed: Connect to bootstrap.servers
    Seed-->>App: Metadata + advertised endpoint
    App->>Leader: Connect to broker leader per metadata
    alt Endpoint reachable
      Leader-->>App: Produce / Fetch response
    else Endpoint unreachable
      App--xLeader: DNS / timeout / connection refused
    end
~~~

When diagnosing, test both bootstrap endpoints and broker endpoints returned in metadata from the exact network running the application.

## 5. Commonly used listener types

### Client listener

The client listener accepts connections from producers, consumers, AdminClient, and other Kafka applications. This is the endpoint declared in bootstrap.servers.

A cluster can have multiple client listeners to serve different network zones or security policies. For example, applications inside Kubernetes connect to an internal listener; administrative tools over VPN connect to an admin listener; external partners connect to an endpoint protected by TLS/SASL through an appropriate gateway or load balancer.

### Inter-broker listener

The inter-broker listener serves communication between brokers, such as replication fetches and related internal exchanges. Brokers select this listener via inter.broker.listener.name.

Brokers must be able to resolve and connect to the inter-broker endpoints advertised by one another. If the inter-broker listener advertises a hostname that only exists on a different network, replication can fail even though external clients can still connect.

Do not confuse the inter-broker listener with the controller listener. Inter-broker serves communication between brokers; the controller listener serves KRaft controller and broker/controller communication.

### Controller listener

The controller listener serves the controller quorum and broker-to-controller connections in KRaft. This endpoint should be restricted to an internal administrative network and opened only to nodes that need to communicate.

Normal applications do not use the controller listener as bootstrap.servers. If a client mistakenly connects to this endpoint, standard Kafka client requests will not be served as they are on a client listener.

### Internal and external listeners

Internal and external are ways to separate endpoints according to client network location. They are typically deployed as separately named listeners, each with its own advertised address and potentially its own security protocol.

For example:

- Internal listener advertises DNS resolvable only within the container or Kubernetes network.
- External listener advertises a public hostname or VPN hostname reachable from external client machines.
- The two listeners can use different ports and certificates, depending on security policy.

Do not advertise internal addresses to external clients or public addresses to internal brokers if routing paths are unsuitable.

## 6. Mapping listeners to security protocols

Kafka supports common security protocols:

| Protocol | Connection encryption | Authentication |
|---|---|---|
| PLAINTEXT | No | No |
| SSL | TLS | Can use TLS client authentication |
| SASL_PLAINTEXT | No | SASL |
| SASL_SSL | TLS | SASL |

Listener names are mapped to protocols using listener.security.protocol.map. Example:

~~~properties
listener.security.protocol.map=INTERNAL:PLAINTEXT,EXTERNAL:SASL_SSL,CONTROLLER:SSL
~~~

In this example, internal connections use PLAINTEXT, the external endpoint uses SASL over TLS, and the controller listener uses TLS. This only illustrates the mapping mechanism; real choices should be based on threat model, PKI, authentication mechanisms, and operational requirements.

For listeners using SASL or TLS, additional configurations are typically prefixed by listener name, such as listener.name.external. Ensure the TLS certificate has SANs matching the hostname clients actually connect to. If clients connect through a DNS alias or load balancer, certificates and trust configuration must be compatible with that endpoint.

In production environments, do not leave a PLAINTEXT listener accessible from untrusted networks. Nor should changing ports or renaming listeners be treated as a security measure; access must be protected via networking, TLS, authentication, and authorization as appropriate.

## 7. Example KRaft configuration separating broker and controller

The following example illustrates a broker node using an internal listener for inter-broker traffic, an external listener for off-network clients, and connecting to a controller listener. This is a conceptual configuration; quorum, TLS/SASL, and storage properties must be completed according to the actual Kafka version and topology.

### Broker node

~~~properties
process.roles=broker
node.id=101

listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:9094
advertised.listeners=INTERNAL://kafka-1.kafka.svc:9092,EXTERNAL://broker-1.example.net:19094

listener.security.protocol.map=INTERNAL:PLAINTEXT,EXTERNAL:SASL_SSL,CONTROLLER:SSL

inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER
~~~

On a broker-only node, CONTROLLER appears in the protocol map and is referenced by controller.listener.names, but is not bound in this broker's listeners. The broker connects to controller endpoints provided by the quorum configuration.

### Controller node

~~~properties
process.roles=controller
node.id=1

listeners=CONTROLLER://0.0.0.0:9093
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:SSL
~~~

The controller node binds the controller listener so controllers in the quorum and brokers can connect. Quorum address configurations, TLS security, and metadata storage directories must be added appropriately for the cluster version and initialization procedure.

### Using combined broker/controller for a lab

In a single-node hands-on environment, one process can run both roles. In that case, it must bind listeners for both client/broker and controller roles:

~~~properties
process.roles=broker,controller
node.id=1

listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:9094,CONTROLLER://0.0.0.0:9093
advertised.listeners=INTERNAL://localhost:9092,EXTERNAL://localhost:9094

listener.security.protocol.map=INTERNAL:PLAINTEXT,EXTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER
~~~

The lab example uses PLAINTEXT for easier observation. Do not use this configuration verbatim in production. Appropriate quorum, storage, and security settings must be added; the external listener is only valid if the advertised hostname/port is actually reachable from where the client runs.

## 8. Multi-network example: internal Docker and host machine

A common scenario is Kafka running in Docker Compose. Application containers can connect to the broker using the service DNS name and port inside the Docker network, while tools running on the host machine need to connect through a published port.

Example of two endpoints:

| Where the client runs | Endpoint to advertise | Why |
|---|---|---|
| Container on the same Docker network | kafka:9092 | Service name is resolved internally by Docker DNS |
| Host machine | localhost:19094 | Port 19094 is published to the host |

Broker configuration can express two listeners:

~~~properties
listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:9094
advertised.listeners=INTERNAL://kafka:9092,EXTERNAL://localhost:19094
listener.security.protocol.map=INTERNAL:PLAINTEXT,EXTERNAL:PLAINTEXT
inter.broker.listener.name=INTERNAL
~~~

Docker Compose must publish the external port, e.g., 19094:9094, and client containers must share the network with the kafka service. A complete configuration also requires KRaft roles, node ID, quorum, and storage. With multiple brokers, each broker must advertise its own endpoint reachable from clients and from other brokers.

If the application runs on a different machine, localhost will point to that application's machine rather than the machine running Kafka. In that case, the external listener must advertise a hostname or IP of the Kafka machine routable from the client machine. Do not copy localhost into the metadata of a cluster where clients reside on multiple machines.

## 9. How to choose listeners for each connection flow

| Connection flow | Typical listener | Notes |
|---|---|---|
| Producer/consumer inside application network | Client or INTERNAL | Advertise internal DNS reachable from applications |
| Producer/consumer from external network | EXTERNAL | Use a routable endpoint protected with TLS/SASL |
| Broker replication and internal broker communication | Inter-broker | Brokers must be able to reach each other's endpoints |
| Broker to KRaft controller | CONTROLLER | Restrict within administrative network |
| Controller to controller | CONTROLLER | Must satisfy quorum and security requirements |

Not every cluster needs four distinct listeners. A small lab can use one client/inter-broker listener and one controller listener. A production cluster spanning multiple network zones may need separate internal and external listeners. Start from actual connection flows before deciding the number of listeners.

One listener can serve multiple client types if network and security policies permit. However, separating endpoints makes it easier to apply tailored protocols, firewall rules, DNS, and access permissions to each group.

## 10. Common configuration errors and how to diagnose them

| Symptom | Possible cause | How to check |
|---|---|---|
| Bootstrap succeeds but produce/fetch times out | Broker advertises a hostname or port unreachable by the client | Fetch metadata and test DNS/port of each broker from the client machine |
| Containers can connect but host machine cannot | Only internal endpoint configured or external port not published | Check external listener, port mapping, and advertised endpoint |
| Host machine connects but containers fail | Broker advertises localhost to containers or missing internal DNS | Use service hostname in internal listener |
| Brokers cannot replicate partitions | Inter-broker listener advertises wrong address or firewall blocks it | Check DNS, port, and protocol between brokers |
| Broker cannot connect to controller | Wrong controller listener name, wrong protocol map, or quorum endpoint | Check controller.listener.names, quorum endpoints, and controller logs |
| TLS handshake fails | CA, truststore, keystore, or SAN hostname mismatch | Check certificates and the hostname the client uses to connect |
| SASL authentication failed | SASL mechanism or credentials mismatch listener | Check per-listener SASL configuration and authentication logs |
| Cannot create topics or metadata changes stall | Controller quorum unhealthy or lost quorum | Check controller quorum status and controller logs |
| Client connects to controller endpoint by mistake | Wrong bootstrap endpoint used | Check client listener in bootstrap.servers |

An effective diagnostic procedure:

1. Identify where the client runs: host, container, Kubernetes, VPN, or external network.
2. Check whether endpoints in bootstrap.servers resolve DNS and open TCP.
3. Fetch metadata to see which broker hostnames/ports the client receives.
4. Test each advertised endpoint from the exact environment running the client.
5. Determine whether requests are failing on the client listener, inter-broker path, or controller path.
6. Check protocol map, TLS/SASL, and corresponding access permissions.
7. Correlate broker/controller logs around the error timestamp to identify rejected requests or connections.

You can use kcat -b <bootstrap-host>:<port> -L to inspect broker metadata received by the client. This tool helps uncover cases where the bootstrap endpoint is reachable but metadata returns internal hostnames or unroutable addresses. Run the command from the exact machine or container experiencing the error.

## 11. Design principles for production

- Clearly identify each flow: client, inter-broker, and broker/controller.
- Advertise hostnames that the right group of clients can resolve and connect to.
- Do not advertise wildcard addresses such as 0.0.0.0.
- Use a dedicated internal listener for replication if topology requires it.
- Restrict the controller listener within an administrative network, never open to applications.
- Map protocols explicitly for each listener and use TLS/SASL according to policy.
- Ensure certificate SANs match advertised hostnames.
- Keep DNS, firewalls, load balancers, and port mappings synchronized with metadata Kafka publishes.
- Verify metadata from each type of client network after every listener change.
- Test broker restarts, leader movement, and controller failover in a test environment before applying to production.

When changing advertised.listeners, clients may need a metadata refresh or reconnect to pick up the new endpoint. Changing endpoints is not just editing a single line of configuration: DNS, certificates, firewalls, NAT, load balancers, and all running clients can be impacted. Plan transitions to avoid disrupting all connections simultaneously.

## 12. Checklist for verifying listeners and both planes

- [ ] Identified which brokers hold partition leaders and where produce/fetch flows travel.
- [ ] Distinguished controller quorum from group coordinator and transaction coordinator.
- [ ] Controller quorum has enough healthy members to maintain consensus.
- [ ] listeners bind the right interfaces and ports on each node.
- [ ] advertised.listeners return hostnames/IPs that clients can actually reach.
- [ ] bootstrap.servers points to client listeners, not the controller listener.
- [ ] inter.broker.listener.name is consistent across brokers and uses a suitable internal endpoint.
- [ ] controller.listener.names matches the controller quorum's listener.
- [ ] listener.security.protocol.map declares protocols for all listeners in use.
- [ ] TLS/SASL, certificates, DNS, and firewalls are verified from the exact client networks.
- [ ] Tested metadata discovery, produce, fetch, replication, and controller failover.

## Conclusion

The data plane transfers records between clients, partition leaders, and replicas; the control plane maintains metadata so the cluster knows the state of brokers, partitions, replicas, and leaders. In KRaft, the controller quorum manages the metadata log and coordinates cluster-level changes, while brokers continue serving data and coordinators such as the consumer group or transaction coordinator.

Listeners define the endpoints used by each connection flow. listeners are bind addresses; advertised.listeners are addresses brokers publish for clients to connect after bootstrapping. Proper configuration must ensure DNS, ports, routing, and security protocols align across every participating network. Understanding both planes and each listener allows operators to design manageable network topologies and diagnose Kafka issues more accurately.
