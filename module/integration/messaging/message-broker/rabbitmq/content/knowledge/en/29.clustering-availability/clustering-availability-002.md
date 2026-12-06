# Node Names, DNS, and Internal Networking in a RabbitMQ Cluster

## Lesson Objectives

In RabbitMQ, a **cluster** is a group of broker nodes cooperating to share routing and administrative metadata, forming the foundation for replicated queues/streams and fault-tolerance mechanisms. However, for nodes to work together, they must **be accurately identified**, **resolve hostnames bidirectionally**, and **connect over the appropriate internal network ports**. If a single node changes its hostname, has a wrong DNS record, or a firewall blocks the Erlang distribution port, the cluster may fail to form, fail to restart properly, or experience a network partition.

This lesson belongs to the **Clustering and Availability** chapter of the RabbitMQ module, supporting asynchronous messaging systems with exchanges, queues, bindings, and publishers/consumers via Java or Spring AMQP. After this lesson, you will be able to:

1. Understand the `<prefix>@<hostname>` node name structure and distinguish **short node names** from **long node names (FQDN)**.
2. Design stable hostnames/DNS across VMs, containers, and Kubernetes; verify name resolution **from all nodes**.
3. Distinguish **Erlang distribution**, `epmd`, AMQP client ports, management ports, and RabbitMQ Streams replication ports.
4. Configure node environments, Erlang cookies, and appropriate firewalls/network policies; use CLI tools to verify each layer.
5. Diagnose `nodedown` errors, cookie mismatches, disconnected nodes, DNS changes, network partitions, and their impacts on quorum queues.

> Examples use a hypothetical three-node cluster on an internal network. IP addresses, DNS entries, and environment variables are illustrative only; in real deployments, verify RabbitMQ/Erlang versions, network diagrams, and your organization's configuration management practices. Shell commands here primarily target Linux/Bash.

## 1. Node Name Is the Broker's Identity

RabbitMQ uses an **Erlang node name** to identify each cluster member:

```text
<node-prefix>@<hostname>

rabbit@rmq-a
rabbit@rmq-b
rabbit@rmq-c
```

Each of the two parts has a specific meaning:

- **Prefix:** the part before `@`, usually `rabbit`. If running multiple RabbitMQ nodes on the same physical machine, distinct prefixes are needed such as `rabbit1@lab-host`, `rabbit2@lab-host`.
- **Hostname:** the part after `@`, which must be resolvable by other nodes and CLI tools to the correct contact address. This participates directly in node identity, not merely as a decorative label.

Node names must be **unique** within a cluster. `rabbit@rmq-a` and `rabbit@rmq-b` are two distinct nodes, even if they run the same RabbitMQ software with identical logical configuration.

RabbitMQ typically auto-generates a node name with prefix `rabbit` and the machine's hostname if `RABBITMQ_NODENAME` is unset. In production, explicitly define the name and ensure its stability; avoid relying on random container hostnames that change on every restart.

### 1.1. Short Names and Long Names

| Form | Example | When appropriate | Must ensure |
| --- | --- | --- | --- |
| **Short name** | `rabbit@rmq-a` | Environments with stable short hostnames and consistent internal resolver | `rmq-a` must resolve from every peer and CLI host |
| **Long name** | `rabbit@rmq-a.messaging.example.internal` | Multiple subnets, domain-based DNS, VMs/Kubernetes needing explicit FQDN | All nodes and CLI tools must use **longnames** mode |
| **Unsuitable for clustering** | `rabbit@localhost` or ephemeral container names | Acceptable only for standalone/tiny lab brokers | `localhost` from another node points to itself; changing hostnames alters identity |

**Never mix** `rabbit@rmq-a` (short) and `rabbit@rmq-b.messaging.example.internal` (long) in the same cluster design. Choose one consistent naming policy across all members and management tools.

Short-name configuration example on node A in a test environment:

```bash
# Example launching RabbitMQ from a shell environment
export RABBITMQ_NODENAME=rabbit@rmq-a

# The server reads these environment variables on startup
rabbitmq-server
```

Long-name example on node A:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-a.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true

rabbitmq-server
```

In systemd/container/Helm deployments, place variables in **service configuration/manifests** rather than merely exporting them in an admin shell session. When renaming a node that already holds data, plan a dedicated migration/recovery procedure; never treat changing `RABBITMQ_NODENAME` as a no-impact edit.

With long names, the CLI must use the same mode. For example:

```bash
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal status

rabbitmqctl --longnames \
  -n rabbit@rmq-a.messaging.example.internal cluster_status
```

You can also set `RABBITMQ_USE_LONGNAME=true` in the CLI's environment. If a node runs with a short name, arbitrarily passing `--longnames` to the CLI causes it to look up the wrong name.

### 1.2. Why Must Hostnames Stay Stable?

RabbitMQ uses the node name in metadata and peer links. Typically, a node's database path is also tied to its node name. If the OS/container changes its hostname and the broker auto-generates a new node name, RabbitMQ may start up as a **different node** with a different data directory; operators may think data was lost or the old node "vanished" from the cluster.

Unsafe example:

```text
Run 1: rabbit@pod-8f41a  → data directory for node A
Run 2: rabbit@pod-bc932  → different node name, does not match A's data
```

Safe design:

```text
Stable node identity: rabbit@rmq-a.messaging.example.internal
DNS / IP can be managed in a controlled way
The node's PVC / storage remains attached to the designed identity
```

**Do not change a node name directly on a running cluster** just to "fix DNS." Identify the DNS root cause, then follow the host-identity/cluster-membership change procedure supported by your RabbitMQ version.

## 2. DNS: Prerequisite for Nodes to See Each Other

A cluster relies on node names to communicate. Therefore, nodes must resolve hostnames for:

1. **Themselves.**
2. **Every other member** in the cluster.
3. **Machines running CLI tools** when tools must contact/identify nodes externally.

Common resolution approaches:

- **Internal DNS:** A/AAAA records or a private DNS zone, suited for production.
- **`/etc/hosts`:** useful in small labs with static IPs; prone to configuration drift across machines when scaling.
- **Custom Erlang resolver:** used in environments with special constraints; verify how JVM/OS/Erlang resolve names consistently.
- **Kubernetes DNS:** stable Service and pod records in StatefulSets/headless Services; ensure DNS is ready before RabbitMQ starts.

### 2.1. DNS Example for Three Internal VMs

Suppose there are three nodes:

| Node name | DNS to resolve | Example IP |
| --- | --- | --- |
| `rabbit@rmq-a.messaging.example.internal` | `rmq-a.messaging.example.internal` | `10.10.20.11` |
| `rabbit@rmq-b.messaging.example.internal` | `rmq-b.messaging.example.internal` | `10.10.20.12` |
| `rabbit@rmq-c.messaging.example.internal` | `rmq-c.messaging.example.internal` | `10.10.20.13` |

On **all three machines**, test:

```bash
getent hosts rmq-a.messaging.example.internal
getent hosts rmq-b.messaging.example.internal
getent hosts rmq-c.messaging.example.internal

# If dig is available, query internal DNS records directly
dig +short A rmq-a.messaging.example.internal
dig +short A rmq-b.messaging.example.internal
dig +short A rmq-c.messaging.example.internal
```

Expected results must match each node's correct IP. If using IPv6, verify AAAA records and compatible Erlang distribution configuration; do not rely solely on `ping` or DNS A records.

**Note:** `getent` reflects the OS lookup mechanism, including `/etc/hosts`; `dig` primarily queries DNS. `getent` can succeed while `dig` finds no record if the hostname is in a hosts file. To see how the **Erlang runtime** resolves hostnames, use RabbitMQ's dedicated diagnostic tool.

### 2.2. Checking from the Erlang/RabbitMQ Perspective

RabbitMQ provides:

```bash
# Inspect active resolver configuration
rabbitmq-diagnostics resolver_info

# Resolve target name from the local CLI machine without contacting a node
rabbitmq-diagnostics resolve_hostname \
  rmq-b.messaging.example.internal \
  --address-family IPv4 --offline

# Ask node A's runtime to resolve node B's hostname
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal \
  resolve_hostname rmq-b.messaging.example.internal \
  --address-family IPv4
```

If node A's result differs from the CLI machine's result, compare resolver configs, `/etc/resolv.conf`, `/etc/hosts`, and DNS/container runtime policies. Specifically, a command succeeding on an admin workstation does not prove a RabbitMQ node inside a pod/VM resolves that name.

### 2.3. Common DNS Pitfalls

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| One node resolves name A, another does not | Inconsistent internal DNS, differing `/etc/hosts`, or search domains | Run the same commands on all nodes; check resolvers and actual DNS servers |
| CLI reports `nodedown` even though broker is running | CLI targeting wrong hostname, short/long mode, or changed name | Compare exact node name, `--longnames`, and resolver |
| Container starts early and fails to join | DNS/Service not ready when RabbitMQ boots | Verify DNS before startup and readiness/bootstrap ordering |
| Pod name returns after restart, but RabbitMQ misses old data | Pod got a new hostname while database holds old node name | Check StatefulSet/persistent identity/PVC; do not arbitrarily reset data |
| IP connection works, hostname fails | Wrong A/AAAA record, stale cache, or mismatched IPv4/IPv6 policy | Check resolver and address-family settings |
| DNS returns right private IP, yet traffic is blocked | NetworkPolicy, security group, firewall, routing | Check TCP ports and network rules between peers |

**DNS is not peer discovery.** DNS only translates hostnames to IPs. **Cluster formation/peer discovery** determines which nodes should form a cluster and how they discover members. The two are related, not interchangeable.

## 3. Network Ports to Distinguish

RabbitMQ uses several protocols and listeners. A cluster can accept messages normally on the AMQP port while still **failing to connect between nodes** if the Erlang distribution port is blocked.

| Default TCP port | Used for | Who needs access? | Notes |
| --- | --- | --- | --- |
| **4369** | Erlang Port Mapper Daemon (`epmd`) | Other nodes / authorized management CLIs | Helps look up a node's Erlang distribution port on a host |
| **25672** | **Erlang distribution** between RabbitMQ nodes and CLI comms | Cluster nodes, authorized CLI machines | Default is AMQP port + 20000; configurable |
| **35672–35682** | **CLI-side** distribution port range | CLI environment, depending on connection direction and firewall | Default is distribution port +10000 to +10010; not the broker AMQP client port |
| **6000–6500** | **RabbitMQ Streams** replication | Nodes participating in stream replication when used | Verify against stream version/configuration |
| **5672** | Plaintext AMQP client | Authorized app publishers/consumers | Insufficient for clustering without 4369 and 25672 |
| **5671** | AMQP client over TLS | Authorized app publishers/consumers when TLS enabled | Client TLS does not mean inter-node TLS is enabled |
| **5552 / 5551** | Stream protocol client, non-TLS / TLS | Stream client applications | Separate from stream replication ports |
| **15672 / 15671** | Management HTTP / HTTPS | Operators, authorized automation | Active only if Management plugin is enabled and listener configured |

### 3.1. How Do EPMD and Erlang Distribution Work?

`epmd` is a daemon running alongside a RabbitMQ node so peers or CLIs can ask **which port the Erlang node listens on**. Once the port is found, peers establish an **Erlang distribution** connection to exchange cluster information.

```text
node A: rabbit@rmq-a                   node B: rabbit@rmq-b
        |                                       |
        | (1) Resolve rmq-b -> IP B             |
        |-------------------------------------->|
        | (2) TCP to EPMD on B:4369             |
        |-------------------------------------->|
        | (3) EPMD returns Erlang dist port     |
        |<--------------------------------------|
        | (4) TCP to B:25672                    |
        |-------------------------------------->|
        | (5) Erlang cookie / distribution auth |
        |<------------------------------------->|
        | (6) Cluster communications            |
        |<=====================================>|
```

If 4369 is open while 25672 is firewalled, port lookup may succeed while the distribution connection fails. If both ports and DNS are fine yet cookies differ, Erlang authentication still fails.

**25672** is the default in most deployments when AMQP uses port 5672. If the distribution port is changed via `RABBITMQ_DIST_PORT` or equivalent config, firewall rules must allow the **actual effective port**, not blindly 25672.

### 3.2. Open the Right Scope, Never Expose Internal Ports Publicly

In production, 4369 and the Erlang distribution port should be reachable only between **cluster nodes** and **controlled admin hosts**. Never expose these ports to the public Internet. Prefer private subnets, firewalls/security groups, or Kubernetes NetworkPolicies blocking unauthorized sources.

A basic connectivity model:

```text
                    App A / Java publisher
                           |
                      5671/TLS
                           |
                 internal LB / Service
                       /   |   \
                     /     |     \
                 rmq-a   rmq-b   rmq-c
                   ↔       ↔       ↔
               4369 + distribution 25672
               (and 6000–6500 if Streams)
```

**Internal ports must be open bidirectionally node A ↔ B.** With stateful firewalls, return traffic for established connections is typically permitted automatically; with stateless firewalls, account fully for source/destination ports and return paths. Never add an "allow all" rule instead of specifying exact ports and sources.

### 3.3. Checking Ports from Each Node

Example checking node B from node A on Linux:

```bash
# Verify name resolution is correct
getent hosts rmq-b.messaging.example.internal

# Node B's EPMD
nc -vz rmq-b.messaging.example.internal 4369

# Node B's Erlang distribution
nc -vz rmq-b.messaging.example.internal 25672

# Client AMQP TLS port; does not replace the two commands above
nc -vz rmq-b.messaging.example.internal 5671
```

`nc -vz` only shows that the **TCP handshake** to the port succeeded. It does not verify the Erlang cookie, RabbitMQ readiness, quorum queue status, or TLS certificates. Follow up with RabbitMQ-layer checks.

In PowerShell on a Windows admin machine you can use `Resolve-DnsName` and `Test-NetConnection -ComputerName <DNS> -Port 25672`. Results may differ from the Linux/container environment, so always test from where RabbitMQ actually runs.

## 4. Erlang Cookie: Internal Node Authentication

Working DNS and TCP are still not enough: RabbitMQ/Erlang uses an **Erlang cookie** to authenticate nodes with each other and CLIs with nodes. Cluster nodes must share **the exact same cookie value**. A wrong cookie can log `Authentication failed` even when `nc` to 25672 succeeds.

Operational characteristics:

- RabbitMQ server usually reads the cookie from a file owned by the user running RabbitMQ, such as `/var/lib/rabbitmq/.erlang.cookie` on Linux (exact path depends on HOME/service/container).
- The cookie file must be strictly protected, e.g., owner-only permissions equivalent to `600` on Linux.
- A cluster needs the same cookie on all nodes; a CLI running under another user needs a matching cookie to execute admin commands.
- In production, distribute the cookie via secure secret/automation mechanisms **before nodes start for the first time**; never copy the value into public examples or print it in logs.
- The cookie is an authentication secret, **not a traffic encryption protocol**. Protecting inter-node traffic with TLS is a separate configuration.

Diagnostic command to check the CLI's cookie path (without printing cookie contents):

```bash
rabbitmq-diagnostics erlang_cookie_sources
```

If output shows the CLI reads a different cookie file than the RabbitMQ service, check the user running the CLI, environment variables, and file permissions. **Do not randomly generate a new cookie for a production node already in a cluster**; doing so breaks communication with remaining peers.

## 5. Three-Node Design Example on VMs

Suppose an order system uses three VMs on the same low-latency, reliable internal network. Choose long names consistently:

```text
rabbit@rmq-a.messaging.example.internal   10.10.20.11
rabbit@rmq-b.messaging.example.internal   10.10.20.12
rabbit@rmq-c.messaging.example.internal   10.10.20.13
```

### 5.1. Identity Configuration per Node

On node A:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-a.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true
```

On node B:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-b.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true
```

On node C:

```bash
export RABBITMQ_NODENAME=rabbit@rmq-c.messaging.example.internal
export RABBITMQ_USE_LONGNAME=true
```

These commands illustrate **the values to set in the startup environment**, not a complete production procedure. With systemd/containers, place variables in the proper service/container config so the RabbitMQ service reads them consistently across restarts. All three nodes must also share the same Erlang cookie from a managed secret.

### 5.2. Conditions to Complete Before Joining

Minimum checklist:

1. **Each node resolves itself and the other two nodes** via stable DNS.
2. **EPMD TCP 4369** and **Erlang distribution TCP 25672** (or custom port) are reachable between nodes in the required directions.
3. **Cookies** and cookie read permissions are correct and consistent across all three nodes.
4. **Compatible RabbitMQ/Erlang versions**, uniform short/long naming, and node names matching each node's data.
5. **Clocks, storage, CPU/RAM, and network infrastructure** meet cluster operating requirements; in production use automated cluster discovery/formation.

Once nodes have formed a cluster, run:

```bash
rabbitmqctl --longnames \
  -n rabbit@rmq-a.messaging.example.internal cluster_status

rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-b.messaging.example.internal status

rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-c.messaging.example.internal listeners
```

`cluster_status` must list the expected nodes, **running nodes** status, and network partition info. If a node is missing, diagnose instead of arbitrarily resetting.

**Version note:** RabbitMQ **4.1 and later** lets `rabbitmqctl join_cluster` prepare the node automatically when joining, eliminating the old `stop_app/reset/start_app` sequence. Earlier versions may differ. **Joining a node that already holds data into another cluster can discard local data**, so this lesson focuses only on DNS and networking prerequisites; production should prefer orchestration-managed peer discovery/cluster formation.

## 6. Kubernetes: StatefulSet, Headless Service, and DNS

Containers typically have dynamic IP addresses. To ensure RabbitMQ nodes preserve identity across restarts, use a deployment pattern with **stable hostnames and persistent storage**, such as a StatefulSet (or the RabbitMQ Cluster Operator built on equivalent mechanics).

Example three pods:

```text
rabbitmq-0.rabbitmq-headless.messaging.svc.cluster.local
rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local
rabbitmq-2.rabbitmq-headless.messaging.svc.cluster.local
```

With long names, the node names can be:

```text
rabbit@rabbitmq-0.rabbitmq-headless.messaging.svc.cluster.local
rabbit@rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local
rabbit@rabbitmq-2.rabbitmq-headless.messaging.svc.cluster.local
```

**Points to verify:**

- Headless Service and StatefulSet define matching **service name**, namespace, subdomain, and hostnames; each pod's DNS record must resolve accurately from peers.
- Node names must remain stable across pod recreation, mapped to **that node's PVC**; avoid attaching a volume to a different node name without a plan.
- DNS must be ready **before the RabbitMQ node starts**. New clusters may need pod addresses published before RabbitMQ passes readiness, otherwise creating a DNS/readiness deadlock; exact config depends on the chart/Operator.
- With CoreDNS, pay attention to DNS latency and caching when pods change IPs. RabbitMQ docs recommend a **cache TTL around 5–10 seconds** for Kubernetes environments, tuned to actual infrastructure.
- NetworkPolicy must allow **pod-to-pod** traffic on 4369 and the distribution port, plus replication ports if using Streams; do not open only Service port 5672/5671 for clients.
- If using IPv6/dual-stack, align resolvers, Erlang distribution, and CLI settings with the actual address family.

Example checks from inside a pod with diagnostic tools:

```bash
rabbitmq-diagnostics resolver_info

rabbitmq-diagnostics resolve_hostname \
  rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local \
  --address-family IPv4 --offline

rabbitmq-diagnostics cluster_status
```

In Kubernetes, do not treat `Running` pods or open TCP 5672 as proof the cluster is healthy. Monitor peer state, readiness, network partitions, quorum/stream replica health, and application publish confirms.

## 7. Identity and Networking Directly Affect Availability

A multi-node RabbitMQ cluster **does not automatically ensure every message is replicated**. Nodes share exchange/queue metadata, users, vhosts, and bindings; **message** availability depends on queue/stream type and replica placement.

For example:

- **Classic queues** do not automatically gain content copies just because a cluster has three nodes. A failure on the node hosting the queue can make it unavailable.
- **Quorum queues** store messages via replication and consensus. With three replicas, a **majority (two of three)** is generally required to stay active/reachable to continue operations needing consensus.
- **RabbitMQ Streams** have their own storage/replication mechanisms and use additional replication ports in multi-node deployments.

Hence, reliable DNS and Erlang distribution are prerequisites for replicas to communicate and achieve quorum. Losing connectivity between nodes can leave one side of the network without a majority even while every VM, pod, and AMQP port continues running normally.

```mermaid
flowchart LR
    P["Java / Spring publisher"] --> LB["Service / Load Balancer"]
    LB --> A["rabbit@rmq-a"]
    LB --> B["rabbit@rmq-b"]
    LB --> C["rabbit@rmq-c"]
    A <-->|"Erlang distribution"| B
    B <-->|"Erlang distribution"| C
    A <-->|"Erlang distribution"| C
    A --- QA["Quorum queue replica A"]
    B --- QB["Quorum queue replica B"]
    C --- QC["Quorum queue replica C"]
```

Every application must handle reconnects, publisher confirms, and consumer acknowledgements properly. An AMQP client connecting to node B **does not mean** a quorum queue is available if required replicas cannot reach each other. Java/Spring clients can use a broker address list or a health-checked load balancer, but neither replaces checking queue health.

RabbitMQ should run on an internal network with **low latency, sufficient bandwidth, and low packet loss**. Never stretch a single cluster directly across distant data centers or unstable WAN links merely because DNS resolves over the network; consider Federation or Shovel to bridge independent sites.

## 8. Layered Diagnosis: Node Name → DNS → TCP → Cookie → Cluster

When `rabbitmqctl` reports `nodedown`, `distribution failed`, or the cluster is missing a node, inspect in order to narrow down the cause.

### 8.1. Diagnostic Flow

```mermaid
flowchart TD
    A["Node A cannot see node B"] --> N{"Node name exact and same short/long mode?"}
    N -- "No" --> NFix["Fix identity, CLI, and startup config"]
    N -- "Yes" --> D{"B's hostname resolves properly from A?"}
    D -- "No" --> DFix["Check DNS, hosts, resolver, cache"]
    D -- "Yes" --> E{"TCP 4369 from A to B reachable?"}
    E -- "No" --> EFix["Check epmd, firewall, and routing"]
    E -- "Yes" --> F{"TCP distribution port reachable?"}
    F -- "No" --> FFix["Check 25672 or RABBITMQ_DIST_PORT"]
    F -- "Yes" --> C{"Cookie/version/handshake valid?"}
    C -- "No" --> CFix["Check cookie source, permissions, and logs"]
    C -- "Yes" --> S["Inspect cluster_status, partitions, and replica health"]
```

### 8.2. Common Read-Only Commands

```bash
# On the node/host: check local hostname
hostname
hostname -f

# Check OS-level name resolution
getent hosts rmq-b.messaging.example.internal

# Check CLI/Erlang resolver
rabbitmq-diagnostics resolver_info

# Test hostname resolution per Erlang on the local CLI
rabbitmq-diagnostics resolve_hostname \
  rmq-b.messaging.example.internal \
  --address-family IPv4 --offline

# Test TCP connectivity from A to B
nc -vz rmq-b.messaging.example.internal 4369
nc -vz rmq-b.messaging.example.internal 25672

# Check cookie source used by the CLI; does not reveal the secret
rabbitmq-diagnostics erlang_cookie_sources

# Status of node A and the entire cluster
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal status
rabbitmqctl --longnames \
  -n rabbit@rmq-a.messaging.example.internal cluster_status

# Listeners and ports used by the RabbitMQ node
rabbitmq-diagnostics --longnames \
  -n rabbit@rmq-a.messaging.example.internal listeners
```

If the broker runs in a container, run commands in the broker's **network namespace** or inside its pod, and test DNS and firewalls in reverse from node B back to A. When the CLI cannot reach a broker due to networking, `status`/`cluster_status` will fail; diagnose DNS/TCP first rather than assuming the broker stopped solely from a CLI failure.

### 8.3. Common Failure Table

| Symptom | Typical cause | Remediation |
| --- | --- | --- |
| `rabbitmqctl: nodedown` | Wrong node name, DNS error, node down, blocked port, or cookie mismatch | Verify exact name, resolver, EPMD, distribution port, cookie source, and logs |
| `epmd reports node ...` but distribution fails | Port 25672 blocked, handshake/cookie error, wrong node name | Test distribution port with `nc`; verify cookie, logs, and exact name |
| `Authentication failed (rejected by remote node)` | Erlang cookie mismatch | Inspect CLI/server cookie sources and shared secret; never print cookie to logs |
| Node name changes after restart | Container/VM hostname changed; name was not pinned | Use stable FQDN/StatefulSet and matching PVC; plan recovery |
| New Kubernetes pod fails to join | Pod DNS not yet published, cache, or NetworkPolicy | Verify headless Service, bootstrap/readiness, DNS, and pod-to-pod rules |
| Node uses `rabbit@localhost` | Remote peers resolve `localhost` to themselves | Set a routable hostname resolvable across all peers |
| Port 5672 open but cluster fails to form | AMQP client port is not Erlang distribution | Open and test 4369 + distribution port between nodes |
| One node "missing" in `cluster_status` | Lost DNS/TCP/cookie, network partition, or node actually crashed | Identify node and partition, fix infrastructure before altering membership |
| CLI fails on admin host but works inside pod | Admin host cannot resolve pod DNS or reach private network | Run CLI where DNS/network access is valid; never expose internal ports publicly |
| All nodes running yet quorum queue won't serve | Replicas lack majority or improper replica placement | Inspect quorum/replicas, network partitions, and leader; avoid blind resets |

### 8.4. When a Network Partition Is Detected

A **network partition** is a condition where a cluster splits into groups of nodes unable to communicate with each other. This affects metadata and replica consistency depending on metadata store, queue type, and partition-handling policy.

Safe operational steps:

1. Check `cluster_status` from all reachable sides of the network and collect node logs/time series.
2. Verify DNS, routing, ACLs/network policies, packet loss, and latency; compare bidirectionally, not just A to B.
3. Identify queue/stream types and quorum status; with three replicas, never force the minority side to keep accepting writes.
4. Restore stable network connectivity first; observe nodes/replicas rejoining.
5. Perform membership changes or data recovery strictly per an evaluated runbook. **Never run `reset` or `forget_cluster_node` just because you see `nodedown`.**

## 9. Deployment Checklist and Self-Check Exercises

### 9.1. Pre-Production Cluster Checklist

- [ ] Each node has a unique `RABBITMQ_NODENAME`, **stable** across restarts; short/long naming is uniform.
- [ ] Each node resolves itself and all peers; operational CLIs also use the exact right name.
- [ ] DNS is stable before startup; Kubernetes/StatefulSets bind identities and persistent volumes accurately.
- [ ] Every node shares the same Erlang cookie, managed as a secret with proper read permissions.
- [ ] Network/firewall permits node-to-node traffic on **4369** and the **distribution port**; plus stream replication ports if used.
- [ ] Internal ports are not exposed to the Internet; clients use only authorized AMQP/Stream listeners.
- [ ] Nodes run mutually supported RabbitMQ/Erlang versions and have network partition monitoring.
- [ ] Quorum/stream replica placement meets availability goals; publisher confirms/consumer acks and retries are tested under temporary single-node loss.
- [ ] DNS, TCP, and `cluster_status` checks pass from multiple nodes before marking deployment complete.

### 9.2. Self-Check Questions

**Q1.** A cluster uses long name `rabbit@rmq-a.messaging.example.internal`, while the CLI invokes `rabbit@rmq-a`. What error can occur?

> The CLI targets **a different identity** and may report `nodedown`. You must pass the exact full name with `--longnames` or configure `RABBITMQ_USE_LONGNAME=true` for the CLI.

**Q2.** Port 5672 on node B is open and a Java publisher can send messages, yet node A cannot join B. Why?

> Port 5672 is for **AMQP clients**. Cluster communication requires at least DNS, `epmd` 4369, Erlang distribution (default 25672), and the Erlang cookie.

**Q3.** `nc` to B:4369 and B:25672 both succeed, yet logs report `Authentication failed`. What is the next step?

> Check the **Erlang cookie and cookie sources** used by the server/CLI. Inspect file permissions, secret configuration, exact node names, and logs instead of resetting the cluster.

**Q4.** A RabbitMQ pod restarts, gets a new IP, and keeps node name `rabbit@rabbitmq-1.rabbitmq-headless.messaging.svc.cluster.local`. Is that an appropriate design?

> **It can be appropriate** when pod DNS updates properly, the corresponding PVC stays attached, networking is open, and cluster formation/Operator handles reconnection. Dynamic IPs do not require changing the node name.

**Q5.** Does a three-node cluster automatically protect all classic queue contents if one node fails?

> **No.** A cluster shares metadata and infrastructure, while queue content HA depends on queue type/replication. Quorum queues need an active majority of replicas to remain safe.

**Q6.** A node runs in another network with 80 ms RTT to the other two nodes. Should you join it to the same cluster just because ports can be opened?

> **Never decide based on ports alone.** A RabbitMQ cluster requires a reliable, low-latency internal network; revisit the architecture and consider Federation/Shovel between sites.

## References

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): node names, DNS, Erlang cookie, cluster requirements, membership, and version notes.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): resolvers, ports, Erlang distribution, IPv4/IPv6, and CLI connectivity.
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation): automated cluster formation mechanisms, including DNS and Kubernetes.
- [RabbitMQ — CLI Tools](https://www.rabbitmq.com/docs/cli): CLI node names, Erlang cookie, and diagnostic commands.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): network partitions, impact, and operational handling.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum, replicas, and message data availability.
- [RabbitMQ — Inter-node Traffic with TLS](https://www.rabbitmq.com/docs/clustering-ssl): protecting Erlang distribution, independent of AMQP client TLS.

**Remember:** a healthy cluster starts with **stable node names**, **hostnames resolvable across all peers**, **correct Erlang distribution ports**, and a **protected shared cookie**. Successful AMQP connections do not prove nodes can talk to each other; inspect DNS, TCP, Erlang authentication, `cluster_status`, and replica health to assess real availability.
