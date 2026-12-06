# Configuring Controller Listeners and Inter-Node Connectivity

In Kafka running in KRaft mode, nodes must communicate over listeners with clear responsibilities. Clients connect to brokers to write and read records; brokers connect to other brokers for replication; brokers and controllers exchange metadata via the controller listener; and controllers maintain the metadata quorum with one another.

If listeners are misconfigured, the cluster might start up while clients cannot reach advertised brokers, brokers cannot contact controllers, or the quorum fails to form. This lesson explains the listener types, how to configure KRaft nodes, how to advertise addresses properly in Docker and multi-network environments, and how to verify connectivity.

## 1. Distinguishing Connection Paths in KRaft

A KRaft cluster has two primary role groups:

- **Broker:** receives produce/fetch requests from clients, stores partition logs, and replicates topic data.
- **Controller:** manages cluster metadata, broker status, topics, partitions, and leader election.

A single node can run the broker role, controller role, or both. When brokers and controllers are separated, they still need network connectivity so brokers receive metadata and controllers manage the cluster.

Listeners are typically distinguished as follows:

| Listener | Who connects? | Used for? | Advertised to clients? |
|---|---|---|---|
| Client listener | Producer/consumer apps, admin tools | Produce, fetch, metadata API, and other broker APIs | Yes, via **advertised.listeners** |
| Inter-broker listener | Broker to broker | Partition replication and broker-to-broker traffic | Can be advertised per broker configuration |
| Controller listener | Broker to controller and controller to controller | Metadata requests, controller quorum management, and cluster coordination | Not advertised as a regular client listener |

One listener can be shared by clients and inter-broker traffic if architecture permits, though separating them generally makes network and security controls easier. The controller listener should remain separate to prevent regular clients from accessing the cluster's control plane.

Connectivity diagram:

~~~mermaid
flowchart TB
    P["Producer / Consumer"] -->|"Client listener"| B1["Broker 1"]
    P -->|"Client listener"| B2["Broker 2"]
    B1 <-->|"Inter-broker listener<br/>replication"| B2
    B1 <-->|"Controller listener"| C1["Controller 1"]
    B2 <-->|"Controller listener"| C2["Controller 2"]
    C1 <-->|"Controller quorum traffic"| C2
    C1 <-->|"Controller quorum traffic"| C3["Controller 3"]
    C2 <-->|"Controller quorum traffic"| C3
~~~

In combined mode, the same process acts as both broker and controller. Even then, the node must still distinguish which listener handles client traffic, which handles controller traffic, and which handles inter-broker traffic.

## 2. Listeners, advertised.listeners, and Connection Addresses

Kafka has two easily confused concepts:

- **listeners**: the addresses and ports the process binds to listen for incoming connections.
- **advertised.listeners**: the addresses the broker returns to clients in metadata so clients can connect further to that broker.

For example:

~~~properties
listeners=INTERNAL://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093
advertised.listeners=INTERNAL://kafka-1:9092
~~~

**0.0.0.0** is appropriate as a bind address so the process accepts connections across interfaces. It is not an address clients should use to connect. Advertised addresses must be hostnames or IPs that connecting peers can actually resolve and reach.

When a client bootstraps against one broker, the broker returns metadata listing the addresses of all brokers. The client can then open direct connections to each partition's leader. Consequently, bootstrapping can succeed while produce/fetch operations fail if advertised addresses are wrong.

Example of a three-broker cluster in a Docker network:

| Broker | Advertised internal listener |
|---|---|
| kafka-1 | **kafka-1:9092** |
| kafka-2 | **kafka-2:9092** |
| kafka-3 | **kafka-3:9092** |

Containers on the same Docker network can resolve each other's service names. An application running on a Windows host cannot necessarily resolve **kafka-2**; it needs an external listener advertised with a host address and matching port mapping.

**Do not put the controller listener into advertised.listeners for regular clients.** advertised.listeners publishes broker endpoints for clients. The controller listener is declared separately via **controller.listener.names** and the corresponding quorum addresses.

## 3. Key KRaft Properties

A KRaft node typically requires the following properties:

| Property | Role |
|---|---|
| **process.roles** | Specifies whether the node is broker, controller, or both |
| **node.id** | Unique ID of the node in the cluster |
| **listeners** | Listeners the process binds |
| **advertised.listeners** | Broker endpoints published to clients |
| **listener.security.protocol.map** | Maps listener names to PLAINTEXT, SSL, SASL_PLAINTEXT, or SASL_SSL |
| **controller.listener.names** | Listener name(s) used for controller communication |
| **inter.broker.listener.name** | Listener brokers use to communicate with other brokers |
| **controller.quorum.voters** | Static controller list in static quorum |
| **controller.quorum.bootstrap.servers** | Controller bootstrap endpoints in dynamic quorum on supported versions |
| **log.dirs** | Directory storing partition logs and, if not set separately, KRaft metadata log |
| **metadata.log.dir** | Separate directory for the metadata log if configured |

Listener names are operator-defined labels, such as **INTERNAL**, **EXTERNAL**, **CONTROLLER**. Those names must be declared consistently across related properties and in **listener.security.protocol.map**.

For example:

~~~properties
listener.security.protocol.map=INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT,EXTERNAL:PLAINTEXT
~~~

In production environments, PLAINTEXT should generally not be used over untrusted networks. Section 8 covers security configuration considerations.

## 4. Configuring a Static Controller Quorum for a KRaft Cluster

This example section uses **static quorum**, suitable for Kafka versions supporting **controller.quorum.voters**. Consult documentation for your exact deployed Kafka version. Versions supporting dynamic quorum use a different bootstrap configuration, explained in Section 5; do not configure both quorum mechanisms at the same time.

Suppose there are three combined broker/controller KRaft nodes:

| Node | node.id | Internal broker listener | Controller listener |
|---|---:|---|---|
| kafka-1 | 1 | **kafka-1:9092** | **kafka-1:9093** |
| kafka-2 | 2 | **kafka-2:9092** | **kafka-2:9093** |
| kafka-3 | 3 | **kafka-3:9092** | **kafka-3:9093** |

All three nodes share common quorum settings:

~~~properties
process.roles=broker,controller
controller.listener.names=CONTROLLER
inter.broker.listener.name=INTERNAL

listener.security.protocol.map=INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT

controller.quorum.voters=1@kafka-1:9093,2@kafka-2:9093,3@kafka-3:9093
~~~

Each node has its own **node.id** and listener addresses. Example configuration for `kafka-1`:

~~~properties
process.roles=broker,controller
node.id=1

listeners=INTERNAL://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093
advertised.listeners=INTERNAL://kafka-1:9092

listener.security.protocol.map=INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER

controller.quorum.voters=1@kafka-1:9093,2@kafka-2:9093,3@kafka-3:9093

log.dirs=/var/lib/kafka/data
~~~

On `kafka-2`, change to **node.id=2** and **advertised.listeners=INTERNAL://kafka-2:9092**; on `kafka-3`, use **node.id=3** and **INTERNAL://kafka-3:9092**. The **controller.quorum.voters** list is identical across nodes and includes all controller members with their node IDs and controller listener addresses.

In a static quorum:

- Each controller voter must have a unique node ID.
- Node IDs in **controller.quorum.voters** must match each controller's **node.id**.
- Controller hostnames and ports must resolve and be reachable from every quorum member.
- Nodes must recognize the same cluster and have storage formatted with the same cluster ID.
- Never arbitrarily change a node ID or controller address after the cluster holds metadata without a proper migration plan.

With three voters, the quorum requires a majority—at least two active, reachable controllers. If only one controller remains, the quorum cannot continue accepting metadata changes under normal operation.

## 5. Static vs. Dynamic Controller Quorum

Kafka has two ways to configure controller quorum membership, depending on version and cluster initialization:

| Mechanism | Primary property | Characteristics |
|---|---|---|
| Static quorum | **controller.quorum.voters** | Controller voter list declared statically in configuration |
| Dynamic quorum | **controller.quorum.bootstrap.servers** | Uses bootstrap addresses to locate the quorum; membership is managed dynamically per supported version mechanics |

With dynamic quorum, example bootstrap configuration:

~~~properties
controller.quorum.bootstrap.servers=kafka-1:9093,kafka-2:9093,kafka-3:9093
controller.listener.names=CONTROLLER
~~~

Nodes still require **node.id**, controller listeners, and corresponding security settings. The bootstrap list helps nodes discover the controller quorum; it does not imply every address listed is currently a voter. Actual quorum membership is managed via dynamic quorum workflows.

Do not convert a running cluster from static to dynamic merely by changing property names. Storage initialization, cluster ID, metadata quorum, and membership depend on Kafka version and cluster state. Follow official upgrade/migration documentation for your exact version, with backups and a recovery plan before proceeding.

Never configure both **controller.quorum.voters** and **controller.quorum.bootstrap.servers** on the same node. Choose the mechanism supported by your Kafka version and cluster initialization.

## 6. Separating Brokers and Controllers

For large production clusters, dedicated controllers and dedicated brokers can be deployed. Role separation lets controllers focus on metadata processing and reduces resource contention with produce/fetch traffic. It also increases the number of components to deploy, monitor, and operate.

Illustrative example for static quorum with three controllers and broker-only nodes.

**Controller-only node** (e.g., `controller-1`):

~~~properties
process.roles=controller
node.id=101

listeners=CONTROLLER://0.0.0.0:9093
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:PLAINTEXT

controller.quorum.voters=101@controller-1:9093,102@controller-2:9093,103@controller-3:9093

log.dirs=/var/lib/kafka/controller
~~~

**Broker-only node** (e.g., `broker-1`):

~~~properties
process.roles=broker
node.id=1

listeners=INTERNAL://0.0.0.0:9092
advertised.listeners=INTERNAL://broker-1:9092

inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER

listener.security.protocol.map=INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT
controller.quorum.voters=101@controller-1:9093,102@controller-2:9093,103@controller-3:9093

log.dirs=/var/lib/kafka/broker-data
~~~

In a broker-only config, the controller listener name still defines the endpoint/protocol brokers use to reach controllers, but a broker-only node does not need to bind a controller listener as a controller member. Brokers must be able to reach controller voters listed in the quorum configuration. Controller-only nodes do not need client or inter-broker listeners for topic data traffic.

In a role-separated architecture:

- Controller nodes should use an odd count, typically 3 or 5, for quorum majority.
- Broker nodes have unique node IDs that do not overlap with controller nodes.
- The controller listener must be protected and accessible only to required nodes.
- The inter-broker listener must be reachable between brokers for replication.
- The client listener should only be opened to authorized applications and tools.

Do not separate controllers and brokers just to have more containers in a lab. For small exercises, combined **broker,controller** nodes are easier to set up; production decisions should be based on workload, fault tolerance, and operational capacity.

## 7. Node Connectivity in Docker Compose

In Docker Compose, services on the same network can use service names as hostnames. Never use **localhost** for one container to call another container, because **localhost** inside a container points to that container itself.

Abbreviated network and service example:

~~~yaml
services:
  kafka-1:
    hostname: kafka-1
    networks: [kafka-net]
    ports:
      - "29092:29092"

  kafka-2:
    hostname: kafka-2
    networks: [kafka-net]
    ports:
      - "39092:29092"

  kafka-3:
    hostname: kafka-3
    networks: [kafka-net]
    ports:
      - "49092:29092"

networks:
  kafka-net:
    driver: bridge
~~~

This illustrates only the network and port mapping portion; each service still requires appropriate image, volumes, environment variables, node ID, listeners, and quorum config. Clients inside the network use addresses like **kafka-1:9092**, **kafka-2:9092**, **kafka-3:9092**.

If clients run on the host, each broker needs its own external endpoint. For example:

| Broker | Host port | Advertised external endpoint |
|---|---:|---|
| kafka-1 | 29092 | **localhost:29092** |
| kafka-2 | 39092 | **localhost:39092** |
| kafka-3 | 49092 | **localhost:49092** |

On each broker, declare an external listener bound to the container port (e.g., 29092) and advertise the corresponding host port. Example specifically for `kafka-1`:

~~~properties
listeners=INTERNAL://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093,EXTERNAL://0.0.0.0:29092
advertised.listeners=INTERNAL://kafka-1:9092,EXTERNAL://localhost:29092
listener.security.protocol.map=INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT,EXTERNAL:PLAINTEXT
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER
~~~

For `kafka-2`, the external endpoint must be **localhost:39092**; for `kafka-3`, **localhost:49092**. Advertised external addresses must match the port mappings and be reachable from where the application runs.

If the application runs on a different machine, do not use **localhost** in advertised endpoints. Use a DNS name or IP reachable from that machine. A cluster serving multiple client groups across multiple networks may need dedicated listeners per network zone and appropriate DNS.

## 8. Securing Listener Connections

In a local lab, PLAINTEXT can help learners focus on connection flows. In real environments, security must be configured specifically for client, inter-broker, and controller listeners.

### 8.1. TLS

TLS encrypts data in transit and authenticates endpoint certificates. With mutual TLS, both sides verify each other's certificates. You must prepare truststores/keystores, CAs, certificate SANs matching connection hostnames, and certificate expiration management.

If a client connects to **kafka-1.internal.example** while the certificate only lists **localhost** in SAN, hostname verification can fail even though the TCP port is open.

### 8.2. SASL

SASL authenticates clients or nodes using configured mechanisms such as SCRAM or GSSAPI/Kerberos. When using SASL, declare the right protocol map, mechanisms, and credentials for each listener type.

Never commit plaintext passwords or secrets into Git-tracked config files. Use a secret manager, Docker secrets, or environment-appropriate secret injection.

### 8.3. Separating Permissions by Listener

You can use the same TLS/SASL mechanism with different ACLs and firewall policies:

- Client listener: allow only authorized applications and tools.
- Inter-broker listener: allow only broker nodes exchanging data and replication.
- Controller listener: allow only broker/controller nodes performing quorum administration.

The controller listener should never be exposed publicly on the Internet. Beyond authentication, restrict network paths and access rights to reduce the attack surface.

## 9. Verifying the Controller Quorum and Broker Connectivity

Verification should progress from network layer up to Kafka protocol layer. An open TCP port only proves a network connection can be established; it does not prove node IDs, quorum, or metadata are valid.

### 9.1. Checking DNS and TCP

From a node or container that needs to reach controllers:

~~~bash
getent hosts kafka-1
nc -vz kafka-1 9093
nc -vz kafka-2 9093
nc -vz kafka-3 9093
~~~

On a Windows host you can use:

~~~powershell
Test-NetConnection localhost -Port 29092
Test-NetConnection localhost -Port 39092
Test-NetConnection localhost -Port 49092
~~~

Run checks from the exact network namespace in use. Testing from the host does not prove a broker container can resolve and reach that hostname.

### 9.2. Checking Metadata and Broker Listeners

Use a Kafka client tool to request metadata:

~~~bash
kafka-broker-api-versions.sh --bootstrap-server kafka-1:9092
~~~

If **kcat** is available, inspect broker metadata and advertised addresses:

~~~bash
kcat -b kafka-1:9092 -L
~~~

Verify whether the output lists the exact hostnames, ports, broker IDs, and partition leaders clients need to reach. If metadata returns addresses unresolvable by clients, fix **advertised.listeners**, DNS, or port mappings.

### 9.3. Checking the Metadata Quorum

On Kafka versions supporting controller bootstrapping, inspect quorum status using:

~~~bash
kafka-metadata-quorum.sh --bootstrap-controller kafka-1:9093 describe --status
~~~

This command shows leader status, epoch, high watermark, and quorum info per version. Some versions or packaged tools use different flags; check **--help** on your binary.

To inspect metadata quorum replication, run **describe --replication** if supported:

~~~bash
kafka-metadata-quorum.sh --bootstrap-controller kafka-1:9093 describe --replication
~~~

### 9.4. Inspecting Logs on Every Node

Look for these signs:

- Node unable to connect to the controller listener.
- No quorum leader found or quorum failing to achieve majority.
- Duplicate node IDs or mismatch with voter configuration.
- Broker failing to register with the controller.
- TLS handshake, SASL authentication, or hostname verification errors.
- Port bind failures or unresolvable hostnames.
- Incompatible cluster ID or metadata storage.

Never inspect only one node's logs. A controller might log a connection error from a broker while the broker logs an inability to locate the controller; correlating logs and timestamps across nodes pinpoints the root cause.

## 10. Common Misconfiguration Errors

### 10.1. Bootstrap Succeeds but Clients Cannot Fetch/Produce

A common cause is **advertised.listeners** returning a hostname or port unreachable by clients. Check metadata with **kcat -L**, then test DNS and TCP to every advertised broker endpoint.

### 10.2. Broker Cannot Connect to Controller

Verify:

- Does **controller.listener.names** match the listener name and protocol map?
- Are controller hostnames and ports in quorum config accurate?
- Is the controller listener bound to the right interface?
- Do firewalls, Docker networks, and DNS allow brokers to connect to controllers?
- Do TLS/SASL settings share compatible trust, certificates, and authentication mechanisms?

### 10.3. Controller Quorum Has No Leader

Check whether a majority of voters are running and reachable. With three voters, at least two members are needed to form a quorum. Check node IDs, voter addresses, storage metadata, and logs across all controllers. Never reformat storage just to test starting the quorum; doing so can destroy existing metadata.

### 10.4. Port Is Open Yet Kafka Reports Errors

A TCP port can be open while the listener uses an incompatible protocol or TLS/SASL config. Check **listener.security.protocol.map**, client security settings, certificates, credentials, and whether the right listener type is being targeted.

### 10.5. Containers Use localhost to Reach Other Brokers

Inside a container, **localhost** points to that container. Use service DNS names on the shared Docker network, such as **kafka-2:9092**. Only use **localhost** when client and broker truly share a network namespace or when targeting published host ports.

### 10.6. Controller Listener Appears in advertised.listeners

The controller listener is not a normal client endpoint. Remove the controller listener from **advertised.listeners**; keep it in controller **listeners** and **controller.listener.names**. Broker-only nodes configure paths to reach controllers without advertising controller endpoints to producers/consumers.

### 10.7. Two Nodes Share the Same node.id or Storage Directory

Every node must have its own node ID. Never let two brokers write to the same log directory or volume. With static quorum, voter IDs must match controller node IDs. Once storage is formatted, do not arbitrarily change `node.id` or reuse volumes for another node.

## 11. Configuration and Cluster Onboarding Workflow

Deploy in the following order:

1. **Choose topology:** decide between combined broker/controller nodes for labs or dedicated controllers for larger environments.
2. **Choose quorum mode:** determine static vs. dynamic based on Kafka version and cluster initialization.
3. **Allocate node IDs:** assign a unique ID per node and record each node's role.
4. **Design addressing:** choose hostnames, ports, DNS, and network paths for client, inter-broker, and controller traffic.
5. **Declare listeners:** configure **listeners**, **advertised.listeners**, **listener.security.protocol.map**, **inter.broker.listener.name**, and **controller.listener.names**.
6. **Declare quorum:** use static voter lists or dynamic bootstrap servers matching your version—never mix both.
7. **Prepare storage:** give each node its own data directory; format storage per cluster initialization and cluster ID.
8. **Start controllers/quorum:** verify quorum has a leader and majority before proceeding.
9. **Start brokers:** confirm brokers register with controllers and cluster metadata stabilizes.
10. **Verify clients:** use the appropriate network listener, fetch metadata, and test produce/fetch on a test topic.
11. **Enable security:** configure TLS/SASL, ACLs, and firewalls per listener before opening to shared environments.
12. **Monitor:** track quorum state, controller logs, broker registrations, request errors, and replication health.

Storage formatting is only for initial provisioning or planned recovery workflows. Never re-run format on every container or broker restart.

## 12. Pre-Production KRaft Cluster Checklist

- [ ] Broker, controller, or combined roles are clearly assigned per node.
- [ ] Every node has a unique and stable **node.id**.
- [ ] Controller listener names and ports are consistent.
- [ ] Controller quorum addresses resolve and are reachable by required members.
- [ ] Quorum mode matches Kafka version; static and dynamic settings are not mixed.
- [ ] **inter.broker.listener.name** points to a valid broker-to-broker listener.
- [ ] **advertised.listeners** publishes only broker endpoints reachable by clients.
- [ ] Controller listener is not advertised as a regular client endpoint.
- [ ] Hostnames and port mappings are accurate for Docker networks, hosts, and external clients.
- [ ] TLS/SASL and ACLs are configured appropriately per listener.
- [ ] Storage per node is isolated and initialized with the exact cluster ID.
- [ ] Quorum achieves majority and maintains a stable leader.
- [ ] Brokers register successfully and clients can fetch metadata.
- [ ] Produce/fetch verified through each client group's intended listener.
- [ ] Logs, DNS, TCP, TLS, and quorum state have been verified.

KRaft separates the metadata control plane from the broker data plane. Proper listener configuration ensures controllers, brokers, and clients communicate over the right paths, addresses, and security policies. When troubleshooting, verify advertised metadata, DNS/ports, node roles, quorum membership, and per-listener protocols hop by hop rather than relying solely on whether a TCP port is open.
