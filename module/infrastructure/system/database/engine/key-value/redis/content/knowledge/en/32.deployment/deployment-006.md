# NAT, Announced Addresses, and Cluster Bus Connectivity in Redis Cluster

## 1. Why Is Deploying Redis Cluster Behind NAT Prone to Failure?

Redis is a key-value database supporting multiple structures such as String, Hash, Set, Sorted Set, and Streams. When running **Redis Cluster**, data is partitioned into **16,384 hash slots** distributed across masters. Applications must know which node owns a key's slot; nodes must communicate to exchange cluster state, detect failures, and handle configuration changes.

This makes connecting to Redis Cluster different from a standalone Redis instance. Connecting successfully to **one** node does not prove the cluster works: applications must also reach the node addresses advertised in the topology, while nodes must reach **both the Redis command port and the cluster bus port** of every peer.

In Docker bridge networks, Kubernetes, VMs behind NAT, or systems with load balancers/port forwarding, the address and port Redis **listens on internally** often differ from the address and port clients or other nodes **actually connect to**. If Redis advertises an unroutable internal address, cluster creation may fail, nodes may get marked `fail`, or applications may receive `MOVED` redirects to unreachable addresses.

After this lesson, you will be able to:

- Distinguish the client port from the cluster bus port; describe connection flows between nodes and from Java applications.
- Set `cluster-announce-ip`, `cluster-announce-port`, and `cluster-announce-bus-port` to match the real network.
- Analyze single-layer NAT, Docker port mapping, internal networks, and clients across multiple network zones.
- Verify using Redis CLI commands, TCP checks, and topology inspection; isolate connectivity failures before modifying data or re-initializing the cluster.

## 2. Two TCP Ports and Two Groups of Connecting Peers

A standard Redis Cluster node exposes two distinct TCP endpoints:

| Component | Purpose | Default if `port 6379` |
| --- | --- | --- |
| **Redis/client port** | Serves Redis commands, data reads/writes, and `CLUSTER` commands; used by apps, replicas, and certain node-to-node operations | `6379` |
| **Cluster bus port** | **Node-to-node** communication via Redis Cluster's binary protocol: gossip, failure detection, elections, and topology updates | `16379` (= Redis port + 10,000 by default) |

The cluster bus is **not** a port for applications to send `GET`, `SET`, or regular `redis-cli` connections. Conversely, an open bus does not mean data connections, replication, or key migration between nodes will succeed: those operations also require the Redis client port.

Example with two nodes A and B running Redis on port 6379:

~~~text
Java App / redis-cli -c                       Redis Cluster
      |                                          |
      | Redis commands, topology queries, MOVED  v
      +------------------------------------> Node A :6379
                                                |  ^
                      TCP cluster bus :16379    |  |
                                                v  |
                                            Node B :16379

Node A <-------- Redis/client TCP :6379 -------> Node B
          (connections for replication, MIGRATE, ...)
~~~

A Redis Cluster-capable application can start at `Node A:6379`, then read `CLUSTER SLOTS`/`CLUSTER SHARDS` or receive `MOVED <slot> <host>:<port>` to locate the node holding a key. Therefore, **every endpoint returned to the client must actually be reachable from the client**. At the same time, every node must be able to reach every other node's bus endpoint under the deployed network and firewall policies.

### Listening Address Differs from Announced Address

Separate these three concepts:

1. **Listening address/port:** the network address and port on the Redis process or container; e.g., the container listens on `0.0.0.0:6379` and bus `:16379`. `bind`, `port`, `tls-port`, and OS settings govern listening behavior.
2. **Published/NAT address/port:** the endpoint routable from outside the container; e.g., `10.40.0.11:7001` forwards to `container-A:6379`.
3. **Announced address/port:** the details Redis **advertises** to other nodes and supplies in client topology; must match the endpoint receivers actually connect to.

Setting `cluster-announce-port 7001` **does not automatically change** the port the Redis process listens on to 7001, nor does it **create** NAT rules. Likewise, setting `cluster-announce-ip` does not open firewalls or create network routes.

## 3. Endpoint Announcement Parameters

Three key parameters when Redis Cluster sits behind NAT:

| Redis config | What does it announce? | Example for node A |
| --- | --- | --- |
| `cluster-announce-ip` | IP that peers/clients should use to identify/connect to the node instead of Redis's auto-detected IP under NAT | `10.40.0.11` |
| `cluster-announce-port` | **Announced** Redis/client port when port forwarding or remapping differs from the listening port | `7001` |
| `cluster-announce-bus-port` | **Announced cluster bus** port for other nodes to connect to | `17001` |

In a flat network where nodes have directly routable IPs and no port remapping, Redis can usually auto-detect and announce valid endpoints. Behind NAT, configure them explicitly and inspect live topology output. Values must match the actual network; **never let ephemeral container IPs be advertised as endpoints to clients outside containers**.

Redis versions supporting hostname announcements also provide `cluster-announce-hostname` and `cluster-preferred-endpoint-type`. When using hostnames, verify that all Redis clients in use (such as Lettuce/Jedis) parse the topology, resolve DNS, and reach the returned endpoints. Do not assume switching to hostnames automatically solves cases where internal and external networks have different reachability.

**For TLS deployments:** distinguish `port` from `tls-port`, and verify corresponding announcement settings such as `cluster-announce-tls-port` plus TLS config for cluster communication (`tls-cluster`). The example below uses plain TCP to focus on NAT; real environments require authentication, TLS, and network restrictions per security policy.

## 4. Hands-On Example: Three Redis Nodes Across Three Hosts, NAT from Host to Container

Suppose three machines can reach one another over TCP on a private network, each running **one** Redis container. Each container listens on Redis port `6379` and cluster bus `16379`; each host publishes ports `7001` / `17001`.

| Node | Routable host IP | Redis inside container | Redis via host | Cluster bus inside container | Bus via host |
| --- | --- | --- | --- | --- | --- |
| A | `10.40.0.11` | `6379` | `10.40.0.11:7001` | `16379` | `10.40.0.11:17001` |
| B | `10.40.0.12` | `6379` | `10.40.0.12:7001` | `16379` | `10.40.0.12:17001` |
| C | `10.40.0.13` | `6379` | `10.40.0.13:7001` | `16379` | `10.40.0.13:17001` |

IPs are illustrative only. In a lab or private infrastructure, substitute IPs routable from **all nodes and clients**. Suppose container service A has the equivalent Docker port mapping:

~~~yaml
services:
  redis-a:
    image: redis:7
    ports:
      - "10.40.0.11:7001:6379"
      - "10.40.0.11:17001:16379"
    volumes:
      - redis-a-data:/data

volumes:
  redis-a-data:
~~~

This is strictly an **illustration of port mapping** for host A; a runnable deployment also needs startup commands with `redis.conf`, volume write permissions, networking, access protection, and matching setups on hosts B/C. The line `10.40.0.11:7001:6379` forwards TCP traffic arriving at `10.40.0.11:7001` to container port `6379`. The bus line does the same for `17001 → 16379`.

Cluster-related Redis config for **node A**:

~~~ini
# redis-a.conf - illustrative, still needs bind/ACL/TLS/network restrictions
port 6379
cluster-enabled yes
cluster-config-file /data/nodes.conf
cluster-node-timeout 5000
appendonly yes

# Endpoints reachable by peer nodes and cluster-aware clients
cluster-announce-ip 10.40.0.11
cluster-announce-port 7001
cluster-announce-bus-port 17001
~~~

For B, change `cluster-announce-ip` to `10.40.0.12`; for C, use `10.40.0.13`. Both announced ports stay 7001 and 17001 because each node runs on a **separate host**. If multiple containers run on the same host, assign each container **non-overlapping host port pairs** and announce those exact pairs.

Redis manages `nodes.conf` automatically to store cluster state/identity; never author or edit it manually as routine deployment config. Use a persistent volume so node identity issues do not occur when containers are recreated. `appendonly yes` configures AOF data durability and does not replace topology or replication.

### Notes on Docker NAT and Bidirectional Routing

Announced metadata only tells receivers **which address to call**. For connections to actually work, full routing, firewalls, and port mappings must exist on every host:

- A can reach `10.40.0.12:17001`, `10.40.0.13:17001`, and the corresponding Redis/client endpoints; likewise for B and C in all directions.
- Clients from application hosts can reach `10.40.0.11:7001`, `10.40.0.12:7001`, and `10.40.0.13:7001`.
- If hairpin NAT is involved (a container reaching its own host's IP), the network must support it; never assume NAT loopback always works.
- Never expose these ports directly to the Internet. Use private networks, source restrictions, auth/ACLs, and TLS where appropriate.

Docker `--network host` on Linux or overlay/VPC networks with directly routable addresses can simplify deployment diagrams. That is a network design choice, not a substitute for verifying announced endpoints.

## 5. Initializing the Cluster and Verifying Connectivity

In the fresh three-node example, once all three Redis instances are running and ports are mutually reachable, initialize three masters:

~~~bash
redis-cli --cluster create \
  10.40.0.11:7001 \
  10.40.0.12:7001 \
  10.40.0.13:7001
~~~

This command is strictly a lab example with **three masters and no replicas**; it does not meet fault-tolerance requirements when a master fails. Production deployments typically need replicas in separate failure domains according to HA and capacity policies. Never re-initialize a cluster or delete `nodes.conf` to fix NAT errors on a cluster holding data.

### Step 1: Test TCP From the Right Locations

From the application host, test published Redis ports; from **each Redis host/container**, test both Redis and bus ports of the other nodes. For example, from A to B:

~~~bash
nc -vz 10.40.0.12 7001
nc -vz 10.40.0.12 17001
~~~

If 7001 succeeds while 17001 fails, bus mapping, firewall rules, or routing is likely missing. If the bus connects while 7001 is blocked, data paths or redirects can still fail. `nc` tests only TCP reachability to the endpoint; it does not prove Redis handles protocol commands and cluster state properly.

### Step 2: Inspect Status and the Endpoints Redis Actually Announces

~~~bash
redis-cli -h 10.40.0.11 -p 7001 CLUSTER INFO
redis-cli -h 10.40.0.11 -p 7001 CLUSTER NODES
redis-cli -h 10.40.0.11 -p 7001 CLUSTER SLOTS
~~~

What to verify:

1. `CLUSTER INFO` shows `cluster_state:ok`; for a full cluster, `cluster_slots_assigned:16384` and `cluster_slots_ok:16384`. These metrics indicate state, **not proof** that every client can connect.
2. `CLUSTER NODES` lists endpoints formatted like `10.40.0.12:7001@17001` with the bus port after `@`; no container IPs like `172.17.x.x` or nonexistent host ports remain. No nodes should be stuck in `handshake` or marked `fail`.
3. `CLUSTER SLOTS` (or `CLUSTER SHARDS` on supported versions) returns addresses/ports reachable by the application. With hostnames/TLS, check endpoint types and details required by the actual driver.

**Error example:** the app connects to seed `10.40.0.11:7001`, yet querying a key returns:

~~~text
MOVED 12182 172.17.0.3:6379
~~~

This indicates the target endpoint is advertised using its container network IP. Applications outside the container network can rarely reach `172.17.0.3:6379`. Fix the target node's announce config and connectivity path, then verify the updated topology; adding more seed nodes will not fix bad addresses returned in `MOVED`.

### Step 3: Verify Redirects and Actual Values

~~~bash
redis-cli -c -h 10.40.0.11 -p 7001 SET nat:demo:1 ok
redis-cli -c -h 10.40.0.12 -p 7001 GET nat:demo:1
~~~

Depending on which slot the key hashes to, cluster-mode CLI (`-c`) automatically follows `MOVED` redirects. If the first command on the seed works yet querying a key on another node fails, check the returned address, client port, firewall, and application routing. When testing, verify the returned value is `ok`; do not rely solely on TCP connectivity to the seed.

Java applications using Lettuce/Jedis in **cluster-aware** mode must also reach every Redis node returned by topology. Configuring a seed address only handles initial discovery; it cannot turn unroutable advertised endpoints into reachable addresses. If a driver offers topology refresh or custom address mapping, verify its behavior on your exact driver version and network architecture rather than treating it as a default fix for broken infrastructure.

## 6. Diagnosing by Symptom

| Symptom | Common cause | Check and remediation |
| --- | --- | --- |
| `redis-cli PING` to seed succeeds, yet app fails after `MOVED` | Cluster advertises container IP, private IP in another network, or old port | Read `CLUSTER SLOTS`/`CLUSTER SHARDS`; fix announced endpoints and client routes to **every** node |
| `CLUSTER NODES` stays in `handshake` or `fail`, cluster unstable | Bus port closed between nodes; wrong bus port announced | Test bidirectional TCP to bus port; compare `@bus-port` in topology against real mapping |
| Client port reachable, bus port unreachable | Published only `6379`, forgot `16379`, or firewall blocks announced bus port | Open/map bus port and verify `cluster-announce-bus-port` |
| Bus reachable, yet replication/migration or data commands fail | Node-to-node client port unreachable | Check connectivity to every node's Redis port, not just the bus |
| Container restart brings node back with stale endpoint | Changed IP/port mapping; auto-detected changed IP; lost or overwritten cluster config | Stabilize network, volume, and announce config; inspect status before recovery |
| Only clients outside VPC fail; in-VPC clients work | Announced address is routable from only one network zone | Design a unified endpoint set reachable by all clients, VPN/private links, or an appropriate proxy architecture |
| TLS client reaches seed yet fails on redirect | Wrong announced TCP/TLS port or endpoint name mismatches DNS/certificate | Check `tls-port`, TLS announce settings, DNS/SNI, and inter-node security policies |

When suspecting NAT issues, trace in order: **listening → NAT/port mapping → firewall/routes → announced endpoints → Redis topology → Redis client**. You do not need to delete data, reset the cluster, or disable security to verify network paths.

## 7. Three Common Design Scenarios

### Scenario A: All Nodes and Clients on One Private Network

Each host has a directly routable private IP; Redis uses `6379` and bus `16379` on each host with no port remapping. Redis can advertise the host's private IP while keeping both ports open among nodes and the client port open from apps. This topology is straightforward because listening and announced endpoints match.

### Scenario B: Docker Bridge, One Node Per Host

Containers listen on `6379/16379`; hosts publish `7001/17001`. Use the three announce parameters so Redis advertises `hostIP:7001@17001`; publish and firewall both ports. Test host DNS/IPs and paths **from inside containers**, as NAT loopback and forwarding vary across platforms.

### Scenario C: Application on Internet, Redis in Private Network

Internet clients cannot reach `10.x.x.x` addresses advertised in the cluster. Putting a single TCP load balancer in front of Redis Cluster usually fails on `MOVED`: clients still receive direct node endpoints and must reach them. Options include private networking/VPN to all nodes, unified DNS/routing, or a **Redis Cluster-aware proxy** designed, operated, and verified for this use case. Evaluate security carefully before exposing Redis endpoints across public networks.

Redis Cluster assumes by default that nodes and cluster-aware clients can reach the endpoints the cluster advertises. Setups where **two network zones see two different addresses for the same node** rarely solve cleanly with a single set of `cluster-announce-*` values. Map out every component's path first, then set announced addresses.

## 8. Pre-Deployment Checklist for Redis Cluster Behind NAT

- [ ] Built a per-node table listing: listening IP/port, NAT IP/port, announced client port, announced bus port.
- [ ] All nodes reach every peer's announced bus port bidirectionally over TCP.
- [ ] Nodes reach each other's Redis/client ports as required for replication, migration, and cluster commands.
- [ ] All cluster-aware apps reach **every client endpoint** returned via `CLUSTER SLOTS`/`CLUSTER SHARDS`/`MOVED`.
- [ ] `cluster-announce-ip`, `cluster-announce-port`, and `cluster-announce-bus-port` match the actual address table.
- [ ] `CLUSTER INFO`, `CLUSTER NODES`, and `SET/GET` tests via `redis-cli -c` match expected output.
- [ ] `nodes.conf` and persistent data reside on appropriate volumes; post-deployment port/IP changes are managed under a plan.
- [ ] ACL/TLS, network restrictions, replication, and master/replica counts meet operational requirements; never treat a lab three-master cluster as complete HA.

## 9. Practice Exercises

**Exercise 1.** A Redis container listens on `6379` and bus `16379`. Docker publishes `127.0.0.1:7002:6379` and `127.0.0.1:17002:16379` on host B. Node A on another host needs to connect to B. If you configure `cluster-announce-ip <host-B-IP>`, `cluster-announce-port 7002`, and `cluster-announce-bus-port 17002`, will it work? Why?

**Hint:** Not enough. The publish rule binds strictly to host B's loopback `127.0.0.1`, so connections from host A to `host-B-IP:7002/17002` will be refused. You must configure binding/forwarding, routing, and firewalls so advertised endpoints are genuinely reachable while keeping the network protected.

**Exercise 2.** A Java app connects to seed `redis-a.internal:7001` and fetches topology successfully. When querying a key on node B, the client receives `MOVED 9001 172.18.0.4:6379` and times out. What should you inspect first?

**Hint:** Check B's announce settings, endpoints in `CLUSTER SLOTS`/`CLUSTER SHARDS`, B's NAT mapping (client and bus ports), and DNS/routing from the app to B. A seed node cannot fix reachability to the target node.

**Exercise 3.** Why is a successful `nc -vz host-b 17001` insufficient to prove Redis Cluster is ready to serve requests?

**Hint:** That tests only the TCP bus port. You still must verify client TCP paths, Redis protocol, topology/slots, cluster state, authentication, and redirects from cluster-aware clients.

### Key Takeaway

In Redis Cluster, **announced addresses are part of the topology discovery protocol**, while the cluster bus is the **inter-node communication channel**. Behind NAT, configure **announced IP + announced Redis port + announced bus port** accurately, ensure those endpoints have real network paths from every caller, and verify both inter-node communication and client redirects.
