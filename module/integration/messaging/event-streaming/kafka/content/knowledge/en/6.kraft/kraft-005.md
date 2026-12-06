# Separating Broker and Controller Roles in Operational Environments

## Lesson Objectives

Kafka uses KRaft to manage cluster metadata through a controller quorum. In small environments, a single node can serve both broker and controller roles simultaneously. When a system needs to scale and operate more reliably, those two roles can be separated into dedicated nodes: controllers manage metadata and cluster control state, while brokers store data partitions and serve producers/consumers.

This lesson explains why roles are separated, how the controller quorum coordinates, how to configure a KRaft cluster with dedicated controllers, which network boundaries need protection, and how to deploy, monitor, and maintain the cluster during failures. Configuration examples use static controller quorum to clearly illustrate the voter list; for Kafka deployed with dynamic quorum, use the bootstrap configuration and initialization workflow corresponding to your exact Kafka version.

After this lesson, learners will be able to:

- Distinguish between broker, controller, and combined broker/controller nodes.
- Explain the control plane, data plane, and metadata log in KRaft.
- Understand quorum, controller leader, voters, and fault tolerance.
- Configure dedicated controller and dedicated broker nodes.
- Design listeners, hostnames, ports, and security boundaries between brokers and controllers.
- Plan startup, rolling restarts, scaling, and quorum recovery.
- Monitor metadata quorum status and distinguish controller failures from broker failures.

## 1. Why Separate Brokers and Controllers?

Kafka has two major categories of work. The first is processing event data: producers write records, consumers read records, and brokers store partitions and replicate data. The second is managing cluster state: broker registration, topic and partition management, configurations, ACLs, replica state, leader election, and metadata distribution.

In KRaft, cluster state management tasks are handled by controllers through a controller quorum. Brokers receive metadata from controllers and use that metadata to serve data operations.

If a node runs both roles (`broker,controller`), that node handles producer/consumer traffic while participating in the metadata quorum. This model is convenient for development, labs, or small clusters. In high-load production environments, separating nodes can provide several benefits:

- **Resource isolation:** broker read/write load, page cache, I/O, and storage compete less with metadata management processes.
- **Quorum stability:** controllers have dedicated resources and networking to maintain heartbeats, elect leaders, and write the metadata log.
- **Independent scaling:** you can add brokers to increase capacity and throughput without necessarily increasing controller count.
- **Clear security boundaries:** only cluster nodes are allowed to access the controller listener; business clients only access broker listeners.
- **Controlled maintenance:** broker and controller upgrades can be scheduled in separate sequences, provided the quorum remains operational.

Role separation also introduces additional nodes, infrastructure cost, and operational requirements. A controller is not a spare broker for absorbing producer/consumer traffic. Dedicated resources, monitoring, and recovery procedures must be allocated for the controller quorum.

## 2. Responsibilities of Each Node Type in KRaft

### 2.1. Broker

A broker is a node serving the data plane. It is responsible for:

- Storing topic partition logs on disk.
- Receiving produce and fetch requests from clients.
- Performing replication between partition leaders and followers.
- Serving read/write requests according to metadata and partition roles managed by the controller.
- Sending registration, heartbeats, and required status updates to the controller.

A broker can be the leader for some partitions and a follower for others. Partition leader/follower status is not the same as the controller leader role.

### 2.2. Controller

A controller is a node participating in Kafka's control plane. In KRaft, controllers maintain a metadata log replicated across the quorum. The controller leader coordinates metadata changes and cluster management activities.

Metadata managed by KRaft includes information such as:

- Topics and partition structures.
- Replica assignments, leader state, and ISR.
- Broker registrations and status.
- Topic configurations, broker configurations, and administrative updates.
- ACLs and cluster version-related metadata/features.

Controllers do not store topic data partitions to serve producers/consumers like brokers do. Dedicated controllers also do not need to expose endpoints to business applications.

### 2.3. Combined Broker/Controller Nodes

KRaft allows a single node to run both roles simultaneously:

```properties
process.roles=broker,controller
```

Combined mode reduces node count and fits small environments. However, as data plane load grows heavily, the controller must compete for CPU, memory, I/O, and network resources with the broker. This is a key reason to transition to dedicated controllers as clusters grow.

### 2.4. Comparing the Three Deployment Approaches

| Model | Role configuration | Suitable for | Key considerations |
|---|---|---|---|
| Combined | `broker,controller` | Local, lab, small clusters | Control plane and data plane share resources |
| Dedicated controller | Controller: `controller`; broker: `broker` | Production requiring role isolation | Requires extra nodes and separate quorum operations |
| Independent broker scaling | One dedicated controller quorum, many brokers | Clusters with growing data load | Brokers can scale without 1:1 controller scaling |

## 3. Control Plane and Data Plane

Role separation makes the two operational flows clear. Producers and consumers send data requests to brokers. Brokers receive metadata from controllers and exchange replica data with other brokers. Controllers exchange the metadata log with voters in the quorum.

```mermaid
flowchart TB
    subgraph DATA[Data plane]
        P[Producer]
        C[Consumer]
        B1[Broker 1]
        B2[Broker 2]
        B3[Broker 3]
        P -->|Produce| B1
        B1 -->|Fetch| C
        B1 <-->|Partition replication| B2
        B2 <-->|Partition replication| B3
    end

    subgraph CONTROL[Control plane - KRaft]
        K1[Active controller leader]
        K2[Controller 2 - voter]
        K3[Controller 3 - voter]
        K1 <-->|Metadata log replication| K2
        K2 <-->|Metadata log replication| K3
        K1 <-->|Metadata log replication| K3
    end

    B1 <-->|Registration and metadata updates| K1
    B2 <-->|Registration and metadata updates| K1
    B3 <-->|Registration and metadata updates| K1
```

The diagram illustrates two logically independent layers. In practice, brokers connect to controllers via the controller listener, and controllers send metadata updates to brokers. Brokers continue exchanging partition data over the inter-broker listener.

Crucially, never mix these endpoints:

- **Client listener:** producers and consumers connect to brokers.
- **Inter-broker listener:** brokers exchange replica data with other brokers.
- **Controller listener:** brokers and controllers communicate in the control plane; controllers use this endpoint to maintain the quorum.

The controller listener is not a bootstrap port for Spring Kafka applications. Business applications must connect to a broker client listener.

## 4. Controller Quorum and Fault Tolerance

### 4.1. Quorum Requires a Majority of Voters

The controller quorum uses consensus so voters agree on the metadata log. A metadata change is considered committed only when the quorum condition is met. With `N` voters, the quorum requires a majority:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Voter counts and tolerable failures:

| Controller voters | Minimum required | Voters that can be lost |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Three controllers are a common choice for medium-scale production because they tolerate one controller failure while keeping the quorum operational. Five controllers tolerate two voter failures at the cost of more nodes, connections, and coordination overhead. Four voters still require three for a majority, offering no extra failure tolerance compared to three voters; hence an odd count is normally preferred.

Controller voters should be placed across independent failure domains when infrastructure permits, such as different hosts or different racks/zones. If all three controllers depend on the same physical machine, power source, or zone, actual fault tolerance will be lower than the logical design.

### 4.2. Controller Leader and Followers

Within the quorum, one controller leader coordinates metadata operations. The remaining controllers keep up with the metadata log. If the leader fails, remaining voters can elect a new leader as long as quorum remains intact.

Do not confuse two distinct elections:

- **Controller leader election:** selects the controller leader to coordinate the metadata quorum.
- **Partition leader election:** selects a broker to serve as leader for a data partition.

The controller manages metadata changes for partition leadership; the newly chosen broker serves data requests for that partition.

### 4.3. What Happens When Quorum Is Lost?

If one out of three controllers stops, the remaining two voters can still maintain quorum. If two controllers stop together, only one voter remains and quorum is lost.

When quorum is lost, the cluster cannot commit new metadata changes or fully carry out control plane operations requiring quorum. Some partitions that already have leaders on brokers may continue serving current traffic for some time, depending on cluster state and Kafka version. However, this must not be regarded as a healthy state: new leader elections, broker registrations, topic/config changes, and administrative actions can be impacted. Restore the quorum before making further operational changes.

Losing controller quorum does not mean partition data on brokers is deleted. The metadata log and partition data are stored separately; controller recovery must preserve storage and cluster identity.

## 5. Designing a Dedicated Controller Topology

An example topology with three controllers and three brokers:

| Node | `node.id` | `process.roles` | Primary listener |
|---|---:|---|---|
| controller-1 | 1 | `controller` | `CONTROLLER://controller-1:9093` |
| controller-2 | 2 | `controller` | `CONTROLLER://controller-2:9093` |
| controller-3 | 3 | `controller` | `CONTROLLER://controller-3:9093` |
| broker-1 | 101 | `broker` | `INTERNAL://broker-1:9092` |
| broker-2 | 102 | `broker` | `INTERNAL://broker-2:9092` |
| broker-3 | 103 | `broker` | `INTERNAL://broker-3:9092` |

`node.id` must be unique across the entire cluster, including between controllers and brokers. Do not reuse the same ID for `controller-1` and `broker-1` just because they have different roles.

```mermaid
flowchart TB
    subgraph CLIENTS[Applications]
        APP[Spring Boot / Kafka clients]
    end
    subgraph BROKERS[Broker pool]
        B1[broker-1:9092]
        B2[broker-2:9092]
        B3[broker-3:9092]
    end
    subgraph CONTROLLERS[Controller quorum - private network]
        C1[controller-1:9093 - active leader]
        C2[controller-2:9093]
        C3[controller-3:9093]
    end
    APP -->|Client listener| B1
    APP -->|Client listener| B2
    APP -->|Client listener| B3
    B1 <-->|Controller listener| C1
    B2 <-->|Controller listener| C1
    B3 <-->|Controller listener| C1
    C1 <--> C2
    C2 <--> C3
    C1 <--> C3
```

In a real environment, brokers need access to controller voters, and controllers need access to other voters and brokers as required by protocol. Application clients only need access to broker listeners.

### 5.1. Resource Allocation

Controllers and brokers have different workload profiles, so monitor and size resources by role:

| Component | Resource priorities | Deployment notes |
|---|---|---|
| Controller | Stable CPU, sufficient RAM for metadata and caches, durable low-latency disk, low-latency network | Avoid placing multiple controllers on the same failure domain; do not let batch jobs or unrelated workloads starve quorum resources |
| Broker | Disk capacity and throughput, page cache/RAM, CPU for requests and compression, network bandwidth | Distribute partitions/replicas evenly; monitor disk utilization, request latency, and replication traffic |

Do not size controllers solely based on topic data volume, because controllers store the metadata log while partition data lives on brokers. Topic count, partition count, broker count, configurations, and metadata change frequency are the factors to evaluate for control plane load.

## 6. Configuring KRaft with Dedicated Controllers

The following examples illustrate a static quorum. Hostnames and ports are examples; replace them with internal DNS/IPs routable in your deployment environment. Use the same cluster ID for all nodes belonging to the same cluster and a unique `node.id` for each node.

### 6.1. Controller Node Configuration

Example `server.properties` for `controller-1`:

```properties
process.roles=controller
node.id=1

listeners=CONTROLLER://0.0.0.0:9093
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:PLAINTEXT

# Static quorum: same voter list across all nodes in the cluster.
controller.quorum.voters=1@controller-1:9093,2@controller-2:9093,3@controller-3:9093

# Metadata log stored on a durable controller volume.
metadata.log.dir=/var/lib/kafka/metadata
```

`controller-2` and `controller-3` use the same structure, changing `node.id` to `2` and `3` respectively. Hostnames and ports in the voter list must point to each node's controller endpoint.

A dedicated controller binds only the controller listener. Do not configure client listeners or advertise controller endpoints to producers/consumers. In production, replace `PLAINTEXT` with appropriate TLS/SASL settings and manage certificates/secrets securely.

### 6.2. Broker Node Configuration

Example `server.properties` for `broker-1`:

```properties
process.roles=broker
node.id=101

# Client and inter-broker traffic.
listeners=INTERNAL://0.0.0.0:9092
advertised.listeners=INTERNAL://broker-1:9092
inter.broker.listener.name=INTERNAL

# Broker connects to the controller quorum via a dedicated listener.
controller.listener.names=CONTROLLER
listener.security.protocol.map=INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT
controller.quorum.voters=1@controller-1:9093,2@controller-2:9093,3@controller-3:9093

log.dirs=/var/lib/kafka/data
```

`broker-2` and `broker-3` update `node.id`, `advertised.listeners`, and storage paths accordingly. `controller.listener.names` specifies the listener brokers use when communicating with controllers. A broker does not need to bind the controller quorum's `CONTROLLER` port; it only needs to know the protocol and voter addresses.

### 6.3. Do Not Mix Static and Dynamic Quorum Configurations

The examples above use `controller.quorum.voters` to declare a fixed voter list. Some Kafka versions support dynamic quorum, where nodes use `controller.quorum.bootstrap.servers` to discover the quorum and membership is managed dynamically. The two modes have different initialization, controller addition, and controller removal procedures.

Before deploying, determine which quorum mode your Kafka version uses, then follow the exact version's documentation for `kafka-storage.sh format`, bootstrap, and membership management. Never set properties from both modes simultaneously or copy static configs onto a dynamic cluster without converting via a supported procedure.

### 6.4. Cluster ID and Storage Formatting

Nodes in the same cluster must be formatted with the same cluster ID, while each node has its own `node.id`. With static quorum, exact initialization and storage formatting depend on Kafka version and deployment method; follow the official instructions for your running distribution.

Key principles to follow:

- Store the cluster ID in provisioning records so all nodes use the exact same value.
- Never reformat a volume containing existing metadata or partition data just to fix a startup error.
- Use durable volumes for the controller metadata log and broker data logs.
- Ensure directory permissions, disk capacity, and ownership match the user running Kafka.
- Back up and rehearse recovery according to organizational policy; do not manually copy metadata directories while the cluster is running without a consistent procedure.

## 7. Listeners and Network Boundaries

Role separation is only effective when endpoints are cleanly designed. Listeners represent distinct communication paths:

| Listener | Used by | Purpose | Expose to business apps? |
|---|---|---|---|
| Client/INTERNAL | Producers, consumers, admin clients | Send/read data via brokers | Yes, per access policy |
| Inter-broker | Broker to broker | Replication and internal requests | No |
| Controller | Broker to controller, controller to controller | Metadata quorum and control plane | No |

These purposes represent logical communication flows. A single broker listener can serve both client and inter-broker traffic if designated as `inter.broker.listener.name`, such as the `INTERNAL` listener in the sample configuration above. Production environments can also separate client and inter-broker listeners to apply distinct network policies, authentication, and encryption.

Do not include controller addresses in `advertised.listeners`. Kafka clients fetch broker metadata to connect to brokers serving partitions; controller endpoints are not client data endpoints.

Network protection measures:

- Allow only brokers and controllers to access the controller listener on its configured port.
- Restrict the inter-broker listener to the cluster's internal network.
- Publish the client listener only to authorized subnets or gateways.
- Use TLS to encrypt traffic in transit; use SASL or appropriate authentication for brokers, controllers, and clients.
- Manage ACLs, certificates, secrets, and credential lifecycles.
- Place controllers on appropriate private subnets/networks; never expose the controller listener to the Internet.
- Synchronize DNS, NTP/time, and firewall rules to prevent connection or certificate errors.

When using hostnames, they must resolve accurately from every node that uses those endpoints. Never use `localhost` in distributed cluster configs because `localhost` on each node resolves to itself.

## 8. New Cluster Deployment Procedure

A controlled deployment order prevents brokers from starting against an unready quorum:

1. **Choose topology:** decide controller voter count, brokers, failure domains, DNS addresses, ports, storage, and security policies.
2. **Prepare infrastructure:** provision hosts/VMs/containers, durable volumes, firewalls, certificates, and service accounts.
3. **Choose quorum mode:** static or dynamic per Kafka version; align configuration across nodes.
4. **Generate cluster ID and format storage:** use the same cluster ID, unique node IDs, and follow the version's format procedure.
5. **Start the controller quorum:** confirm a leader is elected and enough voters meet quorum.
6. **Start brokers:** brokers connect to controllers, register, and receive metadata.
7. **Create a test topic:** inspect partition assignments, replication factor, leaders, and ISR.
8. **Connect clients:** producers/consumers use broker client listeners; verify broker metadata returns reachable endpoints.
9. **Test failures:** rehearse stopping one controller or one broker in staging to confirm recovery behavior.

Do not deploy brokers before the controller quorum can operate reliably. Brokers rely on controllers to register and obtain metadata required for cluster operation.

## 9. Monitoring Controllers and Brokers

Separating roles also requires separating dashboards and alerts. Healthy broker metrics alone do not prove the metadata quorum is healthy, and healthy controllers do not prove the data plane is keeping up with load.

### 9.1. Monitoring the Controller Quorum

Key indicators to monitor:

- Whether a controller leader is elected.
- Number of active voters able to participate in quorum.
- Metadata log end offset, high watermark, and replication lag across voters.
- Leader election duration and unusual election counts.
- Connection errors, timeouts, disk latency, CPU, and controller heap.
- Metadata log/snapshot disk usage and volume health.

You can use Kafka's metadata quorum tool to inspect status via broker bootstrap:

```bash
kafka-metadata-quorum.sh --bootstrap-server broker-1:9092 describe --status
```

Some versions/configurations also allow bootstrapping directly against a controller via the corresponding option. Use the exact CLI syntax provided with your cluster's Kafka version.

### 9.2. Monitoring the Broker Data Plane

Key metrics to monitor:

- Request rate, request latency, and network throughput.
- Disk throughput, disk latency, and `log.dirs` free space.
- Partition leader/follower distribution and offline partition count.
- ISR shrinks/expands, under-replicated partitions, and replica lag.
- Consumer lag per group and topic-partition.
- Client connection count, authentication errors, and produce/fetch errors.

Inspect partitions:

```bash
kafka-topics.sh --bootstrap-server broker-1:9092 --describe --topic orders
```

When an alert fires, first identify whether the fault lies in the metadata quorum, broker process, network, storage, or client. For instance, the controller quorum losing its leader is a control plane incident; an unavailable partition leader or full broker disk is a data plane/broker issue. The two incident types can interact, yet their remediation steps differ.

## 10. Maintenance and Scaling

### 10.1. Controller Rolling Restarts

With three voters, stop only one controller at a time. After each restart, wait for the node to return, catch up on the metadata log, and return the quorum to a healthy state before proceeding to the next node.

General sequence:

1. Verify the quorum has all three voters healthy before maintenance.
2. Choose a follower controller to restart first if possible; avoid intentionally stopping multiple voters at once.
3. Wait for the node to start and synchronize its metadata log.
4. Check leader, voter availability, and replication lag.
5. Proceed to the next controller once the quorum is stable.
6. When restarting the controller leader, plan for a new leader election and monitor the transition.

Never restart two of three controllers simultaneously. Doing so drops the cluster below voter majority.

### 10.2. Broker Rolling Restarts

Brokers can be maintained independently of controllers, though partition replication must still be preserved. Before stopping a broker:

- Check under-replicated partitions and ISR.
- Confirm critical partitions have healthy replicas on other brokers.
- Monitor leader elections and replication lag after stopping the node.
- Restart the broker and wait for replicas to catch up before moving to the next broker.

Never stop more brokers than topic replication settings can tolerate. Maintenance plans must account for `replication.factor`, `min.insync.replicas`, and replica placement.

### 10.3. Adding Brokers

When additional capacity or throughput is needed, add a new broker with a unique `node.id`, controller quorum connection config, and storage. After the broker registers successfully, run partition reassignment if you want to distribute existing replicas onto the new broker. Simply adding a broker does not automatically rebalance all existing partitions.

### 10.4. Adding or Removing Controllers

Managing controller membership depends on quorum mode:

- With static quorum, the voter list is configured across nodes; membership changes require synchronized configuration updates and restarts following version-specific guidance.
- With dynamic quorum, membership is managed using Kafka's supported procedures and tools; add or remove voters according to quorum state and safety checks.

Never delete controller volumes or arbitrarily alter voter lists. Before changing membership, verify the current quorum is healthy, identify every voter node, and prepare a rollback plan.

## 11. Common Troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| Broker fails to start or register | Cannot reach controller listener, wrong hostname/port, protocol map error, or firewall | Check DNS, routing, ports, TLS/SASL, and `controller.quorum.voters`/bootstrap config |
| Controllers fail to elect a leader | Quorum not met, duplicate node ID, wrong voter endpoint, or metadata storage error | Inspect each voter, controller logs, cluster ID, node ID, and volume status |
| One controller stops but cluster keeps working | Remaining two voters still form 3-node quorum | Recover the failed node and wait for metadata log catch-up |
| Two controllers in a 3-node cluster stop | Lost voter majority | Recover at least one voter from valid storage/host; do not format volumes to retry startup |
| Producer/consumer clients fail to connect | Client using controller listener or wrong broker advertised listener | Use broker client listener and check advertised broker metadata |
| Controllers healthy but topic partition offline | Broker down, insufficient replicas, or partition leader unavailable | Check brokers, replicas, ISR, and partition logs |
| Metadata quorum lag rising | Network, disk, CPU, or one voter falling behind | Check controller resources and quorum connectivity; identify the slow voter |
| Controller restart causes prolonged outage | Restarting multiple voters, node failing to catch up, or repeated elections | Halt rollout, restore stable quorum, and inspect metadata log before resuming |

The most important recovery principle is preserving metadata storage and cluster identity. Never run a format command on a volume containing existing metadata, never generate a new cluster ID for a node rejoining an existing cluster, and never delete the metadata directory to troubleshoot quorum errors.

## 12. Hands-on Exercises and Self-Check Questions

### Exercise 1: Designing a Role-Separated Cluster

1. Draw a topology with three controller voters and three brokers.
2. Assign a unique `node.id` to all six nodes.
3. Define the controller listener, inter-broker listener, and client listener.
4. Write sample configurations for one controller and one broker.
5. List required firewall rules between clients, brokers, and controllers.

**Expected result:** clients only need access to broker listeners; brokers can connect to the controller quorum; controllers communicate via the controller listener and maintain quorum when one voter stops.

### Exercise 2: Quorum Failure Drill

1. Use a staging environment with three controllers.
2. Confirm healthy quorum status and record leader, voters, and metadata log offset.
3. Stop one controller and observe the quorum.
4. Restart the controller and wait for catch-up.
5. Only after the cluster stabilizes, rehearse stopping two controllers to observe quorum loss.
6. Restore the voters and verify the metadata quorum resumes normal operation.

**Expected result:** learners can explain why one voter failure is tolerated while two voter failures in a three-node cluster lose quorum. Never perform this drill on a production cluster.

### Exercise 3: Classifying Incidents

For each scenario below, determine whether the incident belongs to the control plane or data plane and identify which metrics to inspect:

- Producers time out sending records while the metadata quorum is healthy.
- A broker starts up but fails to register with the controller.
- The controller quorum has no leader after two nodes stop.
- A partition experiences an ISR shrink and has no available leader.
- A client reaches bootstrap, but metadata returns an unresolvable broker hostname.

### Self-Check Questions

1. What types of metadata does the controller manage in KRaft?
2. How do brokers and controllers differ in responsibilities and storage?
3. Why can a three-voter controller quorum tolerate one node failure but not two?
4. How does controller leader election differ from partition leader election?
5. Why should the controller listener not be included in `advertised.listeners` for business clients?
6. When quorum is lost, why might some existing data traffic continue running even though the cluster is no longer healthy?
7. When rolling-restarting three controllers, why must you restart one node at a time and wait for quorum stability?
8. After adding a new broker, why is reassignment needed to redistribute old partitions?

By distinguishing the control plane and data plane, operators can separate controllers and brokers appropriately, protect the metadata quorum, and scale Kafka without mixing control endpoints with data endpoints.
