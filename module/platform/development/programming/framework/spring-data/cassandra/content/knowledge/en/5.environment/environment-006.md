# Contact Points, Port, and Local Datacenter in Spring Data Cassandra

## 1. Lesson Goals

To use **Spring Data Cassandra** to access Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, or CQL queries, the application must first connect to the cluster. The three most commonly confused settings are **contact points**, **native transport port**, and **local datacenter**. They are related but play distinct roles:

- **Contact points:** the Cassandra node addresses the Java driver can reach during initialization and cluster discovery.
- **Port:** the network port where the **CQL native protocol** service listens, typically **9042** by default.
- **Local datacenter:** the Cassandra datacenter name the driver uses as its preferred region for routing requests under its load-balancing policy.

This lesson guides you through finding these three values from the real environment, declaring them in a Spring Boot application, distinguishing addresses across host machines, containers, and remote servers, and troubleshooting common connection failures. After this lesson, you should be able to explain why an application can ping a node yet still fail to access Cassandra, or why changing the contact point address does not fix a misconfigured local datacenter.

## 2. How Does a CQL Request Travel from the Application to Cassandra?

A Spring Data Cassandra application uses the **Java driver** to create a session to the cluster. Upon initialization, the driver contacts one or more contact points, learns cluster metadata and other nodes, and then picks an appropriate node as the **coordinator** for each request.

~~~mermaid
flowchart LR
    A[Spring Boot: repository / CassandraTemplate] --> B[Java driver: CqlSession]
    B -->|Initial connection| C[Contact point: Node A, TCP 9042]
    C -.->|Cluster metadata| B
    B -->|Subsequent queries| D[Node B: coordinator]
    B -->|Subsequent queries| E[Node C: coordinator]
    D --> F[Data replicas by partition key]
    E --> F
~~~

The diagram is conceptual: an initial contact point can also serve as a coordinator, and the actual chosen node depends on the driver, topology, connection state, and configuration. The driver can send subsequent queries to nodes **not listed in contact points**, as long as those nodes were discovered and the application can reach their advertised addresses.

**Key takeaway:** contact points are used to **enter the cluster and discover topology**, not as an exclusive allowlist of the only nodes permitted to handle queries, nor as a setting that determines partition keys or replicas.

## 3. Contact Points: Which Addresses Should You Declare?

### 3.1. What Is a Contact Point?

A contact point is a **hostname or IP address** of a Cassandra node that the application process can actually reach over the CQL protocol. Examples:

| Where Spring Boot Runs | Suitable Address | Conditions |
| --- | --- | --- |
| App runs directly on the machine hosting local Cassandra | `127.0.0.1` | Cassandra listens for native transport on an interface/port accepting loopback connections |
| Spring Boot runs on host, Cassandra runs in a container | `127.0.0.1` with host-published port | Container must publish port 9042 (or the mapped host port) |
| Spring Boot and Cassandra run on the same Docker Compose network | Service name, e.g., `cassandra` | Both containers must resolve each other's names and have network connectivity to the container port |
| Spring Boot runs on another machine on an internal network | Routable DNS/IP, e.g., `cassandra-a.internal` | Firewall, DNS, advertised node addresses, and access policies must be valid |
| App runs in Kubernetes | Service/headless service address or endpoint per driver/operator config | Cassandra nodes discovered by the driver must also be reachable from the application Pod |

**`localhost` always refers to the machine or network namespace of the application process itself.** If Spring Boot runs in its own container, `127.0.0.1` points to the Spring Boot container, not the Cassandra container. This is a common cause of "CQL works on the host, but the application cannot connect."

### 3.2. Why Include Multiple Contact Points?

In a multi-node cluster, listing multiple contact points gives the driver a way to discover the cluster even if one initial node is down:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra-a.internal
      - cassandra-b.internal
      - cassandra-c.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: app_ks
~~~

This example uses the **`spring.cassandra`** property group in modern Spring Boot generations. Domain names, datacenter, and keyspace are illustrative examples, not mandatory defaults.

Three contact points do **not** mean every query is sent to all three nodes. The Java driver selects a coordinator according to routing policies and metadata. Nor do you need to list every node in a large cluster: provide enough reliable, reachable endpoints suited to how the driver discovers topology.

### 3.3. Contact Points vs. Seed Nodes and Coordinators

| Concept | Used By | Role |
| --- | --- | --- |
| **Contact points** | Application-side Java driver | Initial contact to discover the cluster |
| **Seeds** | Cassandra processes | Help nodes find each other via Gossip when joining the cluster |
| **Coordinator** | Cassandra handling each request | Receives and coordinates a read/write request across replicas |
| **Replica** | Cassandra storing data | Holds a partition copy according to the replication strategy |

A contact point is **not required to be a seed node**, nor is it necessarily the coordinator for every query. Changing the application's contact points does not alter Cassandra's topology or replication factor.

## 4. Port: Native Transport vs. Other Ports

Cassandra exposes the **CQL native transport** protocol for clients to send queries. The standard port is **9042/TCP**, though the actual value may be customized in server configuration or mapped to another port through containers, proxies, or infrastructure services.

| Common Port | Purpose | Does Spring Data Cassandra Use It as the CQL Port? |
| --- | --- | --- |
| **9042/TCP** | Native transport / CQL clients | **Yes**, if the server is listening here |
| **7000/TCP** | Internode communication between Cassandra nodes in common configs | **No** |
| **7001/TCP** | Encrypted internode communication in certain configs/versions | **No** |
| **7199/TCP** | JMX, commonly used by admin tools like `nodetool` | **No** |

Do not switch `spring.cassandra.port` to 7000 or 7199 when hitting connection errors; those ports serve different protocols. When using TLS for CQL connections, the actual port **depends on server or managed-service configuration**; there is no single universal TLS port across all environments.

### 4.1. Distinguishing External vs. Internal Container Ports

Suppose Cassandra runs with port mapping:

~~~bash
docker run --name cassandra-lab -p 19042:9042 -d cassandra
~~~

Once the container is up and Cassandra is ready:

- Applications running **on the host machine** can connect to `127.0.0.1:19042`.
- Applications running on the **same Docker network as Cassandra** typically use the container/service address and **container port 9042**; do not use `19042` when connecting directly over the internal network.
- Mapping `19042:9042` only forwards traffic at the host/container boundary; it does not change the native transport port listening inside Cassandra.

The illustrative command does not configure datacenter or keyspace names. Verify those values before placing them into the application.

### 4.2. Checking the Network Layer Before Investigating CQL

On a machine with access to the endpoint:

~~~bash
# If cqlsh is available and the server allows connections without special TLS:
cqlsh cassandra-a.internal 9042

# Linux/macOS: test only whether the TCP socket is reachable
nc -vz cassandra-a.internal 9042
~~~

On Windows PowerShell:

~~~powershell
Test-NetConnection cassandra-a.internal -Port 9042
~~~

**An open TCP port does not mean CQL queries will succeed.** Subsequent steps can still fail due to TLS, authentication, protocol compatibility, or choosing the wrong local datacenter. Conversely, `cqlsh` working from the host does not prove an application container has the same network reachability to all nodes.

## 5. Local Datacenter: What Is Its Name and Where Do You Get It?

### 5.1. Datacenter Is a Cassandra Logical Concept

A Cassandra cluster can span one or more **datacenters** (DCs). DC names are determined by the nodes' topology/snitch configuration; this is cluster metadata, **not an arbitrary string chosen by the application**. For example, one cluster may have two DCs named `dc1` and `dc2`; another may use `datacenter1` or `hcm-prod`. Always verify the actual name.

The Java driver's **local datacenter** is the DC the application prefers under a DC-aware routing policy. It is usually chosen to match the network zone/deployment region of the application to minimize cross-region hops and align with replica/consistency plans. The word "local" **does not automatically mean localhost**, and changing it **does not move data or change Cassandra's DC**.

### 5.2. How to Find the Actual Local Datacenter

If you have access to a Cassandra node:

~~~bash
nodetool status
~~~

Output may contain a section like:

~~~text
Datacenter: dc1
================
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address      Load       Tokens  Owns   Host ID  Rack
UN  10.0.0.11    ...        ...     ...    ...      rack1
UN  10.0.0.12    ...        ...     ...    ...      rack2
~~~

Or from a `cqlsh` session connected to a node:

~~~sql
SELECT data_center, rack FROM system.local;
~~~

Querying `system.local` returns the DC/rack of **the specific node serving that local info**, which does not by itself tell you the best datacenter for every application in a multi-DC cluster. Cross-check against full cluster topology and where the application is deployed.

**Example:** if `nodetool status` shows the node group the application needs belongs to `Datacenter: dc1`, configure the driver with `local-datacenter: dc1`. Do not guess from keyspace names, IP addresses, hostnames, or cloud region names; those values may not match the actual DC name.

### 5.3. Local DC, Replication, and Consistency Level

Suppose a cluster has two datacenters:

| DC | Node Count | Replication Factor of `app_ks` | Application |
| --- | ---: | ---: | --- |
| `dc1` | 3 | 3 | API running near nodes in `dc1` |
| `dc2` | 3 | 3 | Standby API running near nodes in `dc2` |

With a keyspace using `NetworkTopologyStrategy`:

~~~sql
CREATE KEYSPACE app_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};
~~~

If the application operates primarily in `dc1`, local datacenter is typically set to `dc1`. When using consistency level `LOCAL_QUORUM`, Cassandra evaluates quorum **within the local DC of the coordinator/operation per consistency rules**, rather than requiring quorum across total replicas in both datacenters. With RF = 3 in that DC, local quorum requires **2 replicas** to respond appropriately.

**Two configurations have separate responsibilities:** `spring.cassandra.local-datacenter` instructs the **client** which DC's nodes to prefer, whereas the keyspace's replication factor instructs **Cassandra** where to store data copies. Setting a local DC does not automatically raise/lower RF or guarantee strong consistency for all queries.

If you enter the wrong DC, depending on the driver and topology, the application may fail to initialize a session, find no eligible nodes, or hit metadata/routing errors. Verify the actual DC name and node reachability rather than immediately increasing timeouts.

## 6. Configuration in Spring Boot and the Java Driver

### 6.1. Spring Boot: Single Local Node for Learning

Example with local Cassandra having DC **`datacenter1`** and keyspace `lab_ks` already created:

~~~yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: lab_ks
~~~

The values here are **examples only**. Another Cassandra environment might use `dc1`; verify with `nodetool`/`system.local`. A keyspace is the storage namespace for CQL tables, distinct from the DC name, and does not determine network addresses.

A Spring Boot application typically adds the `spring-boot-starter-data-cassandra` dependency and lets auto-configuration create the connection from properties. Repositories and `CassandraTemplate` share this configured connection infrastructure; you do not create a separate connection per API.

### 6.2. Different Spring Boot Generations Use Different Property Prefixes

| Environment | Common Property Group | Notes |
| --- | --- | --- |
| **Spring Boot 3.x** | `spring.cassandra.*` | Examples in this article use this group |
| **Spring Boot 2.x, including many 2.7 apps** | `spring.data.cassandra.*` | Match the prefix to the running version; avoid mixing the two groups |
| **Java driver used directly** | `CqlSession.builder()` or driver config file | Must supply contact points and local DC per driver API/version |
| **Managed Cassandra services** | Depends on provider: bundle, endpoint, TLS/authentication | Provider guides may change how contact points are supplied |

Example using **Java driver 4.x** directly in an application not relying on auto-configuration:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public class ConnectionExample {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress("cassandra-a.internal", 9042))
                .addContactPoint(new InetSocketAddress("cassandra-b.internal", 9042))
                .withLocalDatacenter("dc1")
                .build()) {
            System.out.println(session.getMetadata().getNodes().size());
        }
    }
}
~~~

This is a **standalone Java driver example**, not meant to be configured simultaneously alongside the Spring Boot setup above. In Spring Boot, prefer letting auto-configuration manage `CqlSession` and resource lifecycles unless there is an explicit need to build the bean yourself. Specific driver APIs and libraries can vary by version combination.

### 6.3. Environment Variables and Deployment

In Spring Boot configurations supporting relaxed binding, values can be supplied via deployment environment variables, for example:

~~~text
SPRING_CASSANDRA_CONTACT_POINTS=cassandra-a.internal,cassandra-b.internal
SPRING_CASSANDRA_PORT=9042
SPRING_CASSANDRA_LOCAL_DATACENTER=dc1
SPRING_CASSANDRA_KEYSPACE_NAME=app_ks
~~~

These variables contain only **endpoint information** and keyspace. When a cluster enables authentication or TLS, additionally configure credentials, CA certificates/truststores, and cipher choices per driver/version; never commit passwords or private keys directly to Git. Do not disable certificate verification just to bypass hostname mismatches or untrusted CAs.

## 7. Connecting Across Docker, Kubernetes, and Remote Environments

### 7.1. Docker Compose: Using Service Names Inside the Network

Suppose both the application service and Cassandra sit on the same Docker Compose network. A usable configuration is:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra
    port: 9042
    local-datacenter: dc1
    keyspace-name: lab_ks
~~~

In this example, `cassandra` is a DNS-resolvable service name on the network. The DC name `dc1` must match the actual Cassandra instance: naming the service `cassandra` **does not set the DC name**. Also ensure a readiness strategy: container startup does not mean native transport is ready to accept CQL sessions.

### 7.2. Kubernetes: An Entry Service Alone Is Not Enough

With Cassandra running in Kubernetes, clients can connect via a Service DNS or headless Service appropriate to the operator/driver. However, the driver normally **discovers node endpoints from cluster metadata**, so the advertised addresses discovered later must also be reachable from the application Pod.

If the driver initializes a session against one endpoint yet loses connectivity when sending queries to other nodes, check:

1. Does the DNS name resolve from inside the application Pod?
2. Does the Service/port forward the CQL protocol properly?
3. Are the addresses Cassandra nodes advertise routable from that Pod?
4. Do NetworkPolicies, firewalls, TLS, and authentication allow connections to the discovered endpoints?
5. Does the configured local datacenter match the DC of nodes the driver can reach?

Do not assume a single TCP load balancer completely solves discovery or routing in a multi-node cluster; exact requirements depend on the driver and deployment model.

### 7.3. Remote Servers: Listening vs. Advertised Addresses

A Cassandra server can **listen** on one address/interface and **advertise** another address for clients to contact. Depending on the Cassandra version, native transport/broadcast client settings may involve `rpc_address`, `broadcast_rpc_address`, and `native_transport_port`. Distinguish these from **internode** communication addresses/ports.

For example, a node listens for CQL on an internal interface, while a driver on another network only learns an unreachable private address. Opening a port on one contact point alone may be insufficient: peer addresses discovered by the driver must also be valid. Server configuration adjustments must follow topology, networking, security, and version operations guides; do not change them arbitrarily on a live cluster.

## 8. Layer-by-Layer Diagnosis When the Application Cannot Connect

**Priority sequence:** DNS resolution → open TCP to native port → CQL/TLS negotiation → authentication → topology discovery → local DC selection → keyspace/table access → business query execution.

| Symptom | Common Cause | Priority Check |
| --- | --- | --- |
| `Connection refused` | No process listening on that address/port, or wrong published port | Check native transport and port mapping from where the app actually runs |
| Connection timed out | Firewall, routing, unreachable DNS/IP | Run `nc`/`Test-NetConnection` from the app's exact environment |
| Connects to contact point, but other nodes fail | Nodes advertise unreachable endpoints | Inspect driver metadata, broadcast addresses, and network policies |
| Driver reports invalid local DC / no suitable nodes | Wrong DC name or DC config incompatible with topology | Check `nodetool status`, `system.local`, and driver config |
| TLS handshake/SSL error | Server/client TLS mismatch, untrusted certificate, hostname mismatch | Check SSL config, truststore, and certificates per environment standards |
| Authentication error | Wrong username/password or auth mechanism | Check user/permissions, secret injection, and driver config |
| Connection succeeds, but CQL fails with `unconfigured keyspace` | Keyspace not created or misspelled name | Check keyspace name and permissions |
| Query is slow or times out despite connecting | Hot partition, slow replica, consistency, cluster load, network | Measure latency, inspect CQL query/partition key, and check replica health |

### 8.1. Practical Step-by-Step Procedure

1. **Read the effective configuration** of Spring Boot: contact points, port, local datacenter, keyspace, TLS/auth. Avoid looking solely at `application.yml` if deployment injects environment variables or higher-precedence config.
2. **Verify addresses from where the app runs.** Host machines and containers can yield different DNS/loopback behavior.
3. **Test the TCP port.** If the socket cannot open, focus on routing, services, firewalls, port publishing, and server state.
4. **Test the CQL protocol** using `cqlsh` or a compatible client from the same network zone, with matching TLS/auth settings.
5. **Check the DC from Cassandra** instead of guessing: `nodetool status` or `SELECT data_center FROM system.local;`.
6. **Confirm the driver discovers nodes.** Advertised endpoints must be reachable; when needed, inspect driver metadata/topology logs at an appropriate log level while avoiding logging sensitive data.
7. **Check keyspace and permissions** before running application partition-key CQL queries.
8. **Measure real outcomes** during node loss or streaming, because successful initial connection does not guarantee every query will always succeed.

Do not use `ALLOW FILTERING`, raise timeouts indefinitely, or arbitrarily tweak consistency levels to mask network/topology problems. If a request returns `WriteTimeout`, the write may already have reached a subset of replicas; the application needs an appropriate retry/idempotency policy rather than concluding no data was written.

## 9. Three Short Hands-On Exercises

### Exercise A — Connecting from the Host Machine

**Assumption:** local Cassandra listens for CQL at `127.0.0.1:9042`.

1. Run `cqlsh 127.0.0.1 9042`; if it fails to connect, check the server and port first.
2. Execute `SELECT data_center, rack FROM system.local;`, and note the **actual DC name**.
3. Configure `spring.cassandra.contact-points`, `port`, and `local-datacenter` in Spring Boot based on what you just observed.
4. Test connection initialization, then read a test table via repository or `CassandraTemplate`. If no keyspace exists yet, create one in the test environment or use a prepared keyspace.
5. Record the host, port, DC, and any error message if unsuccessful.

### Exercise B — Moving the Application from Host into a Container

**Assumption:** Spring Boot and Cassandra move onto the same Docker network.

1. Explain why `127.0.0.1` inside the application container no longer points to Cassandra.
2. Change the contact point to the Cassandra service hostname on the network, such as `cassandra`, with **internal port 9042**.
3. Keep the local DC identical to what the Cassandra node declares; do not change it to match the service name.
4. Verify DNS, TCP connectivity, and CQL from inside the application container.
5. If the cluster has multiple nodes, verify that addresses discovered by the driver are also reachable.

### Exercise C — Diagnosing a Misconfigured Local DC

**Assumption:** `nodetool status` displays `Datacenter: dc1`, but Spring Boot configuration specifies `local-datacenter: prod`.

1. Predict the impact on `CqlSession` initialization / node selection.
2. Re-verify with `nodetool status` or `system.local`.
3. Fix local DC to `dc1`, restart the application, and observe the result.
4. Explain why this change does not alter the node's datacenter, token ranges, or replication factor.

**Completion criteria:** learners can explain and verify each value—**contact point / native port / local DC**—against the real environment; distinguish basic connection failures from CQL/consistency errors; and explain why the application must also be able to reach nodes discovered by the driver.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "localhost is always the first Cassandra node." | `localhost` points to wherever the Spring Boot process itself is running |
| "9042 is the port for every service in Cassandra." | 9042 is typically for CQL clients; internode and JMX use other ports/protocols |
| "Specifying one contact point means every query runs on that node." | The driver discovers the cluster and picks coordinators based on routing policy |
| "Contact points must equal Cassandra seed nodes." | The two settings serve client discovery and internal cluster gossip respectively |
| "Setting local-datacenter to the cloud region name is enough." | Must use the **exact DC name** advertised by Cassandra |
| "Changing local DC automatically moves replicas to the DC near the app." | Cassandra's keyspace replication strategy determines replica placement |
| "Open TCP guarantees CQL works." | TLS, auth, driver compatibility, metadata, and keyspace permissions also matter |
| "One reachable contact point means the entire cluster is reachable." | Node addresses discovered by the driver must also be reachable |
| "Repositories or CassandraTemplate automatically fix network issues." | Both depend on `CqlSession` and the cluster; proper config, testing, and error monitoring are required |

## 11. Self-Check Questions

1. At which stage are contact points used? Why can the driver send queries to nodes not in the initial list?
2. What is the difference between a contact point, a seed node, a coordinator, and a replica?
3. Which port does Cassandra native transport typically use? Why aren't 7000 and 7199 default choices for CQL?
4. When Spring Boot moves into a container, does `127.0.0.1` still point to Cassandra on the host machine?
5. Where does the local datacenter name come from, and why shouldn't you guess it from geographical region names or application names?
6. With a keyspace having RF = 3 in `dc1` and `dc2`, how does `LOCAL_QUORUM` differ from counting replicas across the entire cluster?
7. Do Spring Boot 2.x and 3.x share the exact same Cassandra configuration prefix?
8. Why can an application complete a handshake with a contact point yet fail when the driver selects another node?
9. If a TCP check passes yet CQL fails to run, which layers should be checked next?
10. When a query times out, why shouldn't you immediately conclude the contact point is wrong or that data was definitely not written?

**Remember:** proper connection configuration starts with **node addresses the application can actually reach**, **the open CQL native port**, and **Cassandra's exact datacenter name**. Once connection and discovery succeed, partition key design, consistency, paging, and CQL queries continue to determine correctness and performance in a Spring Data Cassandra application.
