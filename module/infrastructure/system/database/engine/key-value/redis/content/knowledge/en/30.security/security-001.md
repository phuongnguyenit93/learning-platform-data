# Threat Modeling and Network Access Restrictions in Redis

A Redis server can respond to `PING` in a few milliseconds and still be completely insecure: its data port exposed to the Internet, applications sharing an administrative account, replicas transmitting data over untrusted networks, or the Redis Cluster bus accessible to unauthorized nodes. Security incidents at the security layer often do not initially manifest as high latency; an attacker can **read data, modify values, delete keys, exhaust resources, or move laterally to other systems** before any alert triggers.

In Redis, **network access security is a multi-layered control chain**: identifying which person or device is allowed to send traffic, restricting ports and paths, encrypting and authenticating connections, granting appropriate Redis command/key permissions, protecting data/replicas, and observing anomalies. No single `bind`, `protected-mode`, or `requirepass` option replaces this entire chain.

This lesson belongs to the **Security** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Redis is used as a cache, a store for String/Hash/Set/Sorted Set, Streams, TTL, transactions, replication, Sentinel, Cluster, and data serving Java clients. Therefore, the threat model must consider **both direct read/write paths and secondary paths** such as replication, backup, service discovery, client reconnect, and monitoring.

**Learning objectives**

1. Build a Redis threat model based on **assets, actors, entry points, data flows, and trust boundaries**.
2. Classify risks of information disclosure, spoofing, data tampering/deletion, administrative command abuse, denial of service, and lateral movement.
3. Design a **flow-based network allowlist** for the Redis data port, Sentinel, Redis Cluster bus, replicas, and operational tools.
4. Distinguish the roles of `bind`, `protected-mode`, firewall/security group, Kubernetes NetworkPolicy, TLS/mTLS, and Redis ACL.
5. Evaluate attack paths from the Internet, compromised pods, SSRF, cloud misconfigurations, leaked credentials, and compromised clients.
6. Set appropriate access restrictions for standalone, Sentinel, Cluster, and Java/Spring Data Redis.
7. Build tests, checklists, monitoring, and a runbook to handle exposed Redis ports or anomalous access traffic without corrupting production data.

## 1. Starting with the question: what must be protected?

Before configuring ports or ACLs, establish an **asset inventory**. Not every Redis key has the same level of criticality.

| Asset | Examples | Risk if leaked or lost |
| --- | --- | --- |
| Cache | `cache:product:42`, query results | Data leakage, increased DB load when cache is wiped |
| Authentication sessions | Session/token reference, login state | Session hijacking, user impersonation, denial of service |
| Rate limiter | Login/API quota counters | Bypassing safety limits if keys are deleted/modified |
| Lock/idempotency marker | Task locks, processed request IDs | Duplicate processing, race conditions, erroneous transactions |
| Business data | Inventory, shopping cart, coordination values | Data tampering, fraud, inconsistency |
| Redis Streams | Entries, consumer groups, pending | Event loss, erroneous replay, duplicate processing |
| Credentials/ACL | Passwords, ACL files, client secrets | Unauthorized access with corresponding privileges |
| Topology | Node addresses, Cluster node IDs, Sentinel master name | Internal diagram exposure, client redirection/deception |
| Persistence and backups | RDB/AOF, snapshots on volumes/cloud | Full dataset exposure even without Redis TCP access |
| Operational logs | SLOWLOG, command/error logs, traces | Exposure of key names, addresses, payloads, or secrets |

### 1.1. Security has at least three properties

- **Confidentiality:** unauthorized parties must not read keys, contents, or data replicas.
- **Integrity:** unauthorized parties must not modify/delete keys, reset counters, alter configurations, or change node roles.
- **Availability:** traffic, heavy commands, or abnormal connections must not overload Redis, cause OOM, trigger disconnects, or lose quorum.

For Redis holding **only rebuildable cache**, priorities may differ from Redis holding **inventory** or **sessions**. However, "cache only" does not mean it is safe to expose: cache can still contain personal information or unpublished data.

### 1.2. Redis does not automatically become a reliable transactional data source

ACL/TLS protects access, but does not turn asynchronous replication into strong-consensus commits. A valid write can still be lost after failover if it has not reached the promoted replica. For workloads requiring high guarantees, define the source of truth, transactions, idempotency, reconciliation, and retention separately.

## 2. Identifying actors in the threat model

A Redis system typically involves multiple distinct actor groups:

1. **External users:** access via web/mobile/API; must never have direct sockets to Redis.
2. **Legitimate applications:** Java Spring Boot, background workers, batch jobs, and consumers permitted to access a specific set of keys.
3. **Administrators/operators:** perform monitoring, backup, maintenance, or failover with elevated privileges.
4. **Redis peers:** primary, replicas, Redis Cluster nodes, and Redis Sentinel processes.
5. **Observability/backup systems:** exporters, collectors, and backup agents with their own privilege scopes.
6. **Compromised actors:** Java containers under RCE, leaked credentials, compromised workloads in the same VPC, or untrusted internal partners.
7. **Intermediate infrastructure:** load balancers, proxies, DNS, NAT, service meshes, and cloud networking.

**Never assume "being on the same internal network means trusted."** A pod or VM in the same subnet may belong to a service group that does not need Redis and could be abused as a pivot point.

### 2.1. Risk scope by access source

| Source | Desired privileges | Risks to prevent |
| --- | --- | --- |
| User browser | Call HTTPS API only | Must not open Redis TCP or Redis protocol |
| Java cache service | Read/write within assigned namespace | Must not run `FLUSHALL`, `CONFIG`, or read other tenants' keys |
| Stream worker | Assigned Streams/groups | Must not delete other system Streams |
| Redis replica | Replicate with designated primary | Must not connect/join nodes outside topology |
| Sentinel | Monitor/failover assigned group | Must not allow foreign processes to interfere with control plane |
| Observer | `PING`, `INFO`, and necessary view commands | No permission to alter configuration or delete dataset |
| Backup agent | Controlled snapshot/backup access | Must not expose data via buckets/volumes/logs |

## 3. Trust boundaries and data flows

A **trust boundary** is where traffic crosses between two zones with different privileges, control capabilities, or trust levels.

```mermaid
flowchart LR
    subgraph INTERNET["Untrusted zone"]
        U["Browser / mobile"]
        X["Internet attacker"]
    end
    subgraph EDGE["Edge/API zone"]
        G["HTTPS gateway"]
    end
    subgraph APP["Application zone"]
        J["Java Spring Boot"]
        W["Stream worker"]
    end
    subgraph DATA["Redis private network"]
        P["Redis primary"]
        R["Redis replica"]
        S1["Redis Sentinel A"]
        S2["Redis Sentinel B"]
    end
    subgraph OPS["Operations zone"]
        O["Observer / backup agent"]
    end

    U -->|"HTTPS/authz"| G
    G -->|"Validated requests"| J
    J -->|"Redis TLS + ACL + network allowlist"| P
    W -->|"Redis TLS + ACL"| P
    P -->|"Protected replication"| R
    S1 <-->|"Sentinel peers"| S2
    S1 -->|"Monitoring/HA"| P
    S2 -->|"Monitoring/HA"| R
    O -->|"Dedicated observability/backup privileges"| P
    X -.->|"Must not be exposed"| P
    X -.->|"Must not be exposed"| S1
```

The diagram illustrates **permitted access paths**. The two dashed arrows emphasize behaviors to block, not implying that a single firewall rule is sufficient.

### 3.1. Flows must be described bidirectionally

Do not merely write "Java connects to Redis"; specify:

- **Source:** which service, pod namespace, subnet, account, and failure domain?
- **Destination:** Redis primary, replica, Sentinel, or Cluster bus?
- **Port/protocol:** which TCP/TLS; is DNS or a proxy used?
- **Redis privileges:** which ACL user, command categories, and key patterns?
- **Responses:** does the client receive large replies, Pub/Sub streams, or Redis redirects to another node?
- **Environment:** production/staging/development and cross-zone access permissions.

For established TCP connections, stateful firewalls typically allow session return traffic without opening arbitrary inbound ports in the reverse direction. However, **Redis replication, Sentinel, and Cluster** initiate separate connections between processes that must be modeled accurately.

## 4. Using STRIDE to identify threat categories

A pragmatic approach is applying **STRIDE** to Redis flows:

| Category | Example in Redis | Primary controls |
| --- | --- | --- |
| **S — Spoofing** | Attacker uses leaked Redis credentials, impersonates client | TLS/mTLS where appropriate, ACL, secret rotation, network allowlist |
| **T — Tampering** | Overwriting sessions/inventory, deleting Streams, changing config | Least-privilege commands/keys, integrity checks, auditing |
| **R — Repudiation** | Unknown which service executed a dangerous change | Per-service identity, controlled logs/traces, change management |
| **I — Information disclosure** | Reading cache containing PII, `MONITOR`/backups exposing payloads | TLS, ACL key patterns, protecting backups and observability |
| **D — Denial of service** | Too many connections, heavy commands, long Lua scripts, large output buffers | Network limits, `maxclients`, timeouts, capacity/rate control |
| **E — Elevation of privilege** | Cache account granted `@all` or abusing `CONFIG`/`MODULE` | Account separation, command restrictions, admin via dedicated channel |

STRIDE is a framework for **asking questions**, not a certification that every vulnerability has been addressed.

### 4.1. Example of a verifiable threat statement

> If a Java application in a shared subnet is compromised and Redis opens its port to the entire subnet with an administrative ACL user, an attacker can use that legitimate connection to read or delete keys outside the application's scope.

This is a concrete risk because it identifies the **entry point, asset, impact, and enabling conditions**. The solution must reduce privileges at **both** the network layer and the Redis layer; merely changing the port from 6379 to another port does not fix the root cause.

## 5. Table of common Redis access paths

| Component | Common port | Who actually needs access? | Should not be open to |
| --- | --- | --- | --- |
| Redis client/data TCP | `6379` in common configs | Authorized Java/workers/observers and Redis peers | Internet, unrelated workloads |
| Redis TLS listener | Can be `6379` or dedicated `tls-port` | TLS-capable clients/peers | Plaintext clients if deployment requires TLS |
| Redis Sentinel API | `26379` commonly | Sentinel peers, Sentinel-aware clients, authorized admins | Public Internet or services not using HA |
| Redis Cluster bus | Default typically `data port + 10000`, e.g., `16379` | Redis Cluster nodes in the same topology | Java applications, Internet, unnecessary observers |
| Redis replica data connection | Primary's data port | Identified/authorized replicas | Unknown nodes attempting to copy dataset |
| Redis management/metrics | Depends on exporter/managed service | Authorized monitoring control plane | Unauthenticated public listeners |
| Backup volume/bucket | Not a Redis TCP port | Specific backup/restore principals | Service accounts that do not need to read backups |

**These are common values, not "immutable standard ports."** When changing Redis `port`, `tls-port`, `cluster-port`, or announced addresses, verify the actual configuration. Sentinel and Cluster may use TLS, NAT, or container networking mechanisms that require further verification. The Redis Cluster bus is a **node-to-node** path, not an API for Java to send `GET`.

### 5.1. Do not focus only on port 6379

A design that "blocks the Internet to 6379" while leaving `26379` or the Cluster bus exposed still lacks control. Establish an **inventory of all listeners and traffic flows** before putting Redis into production.

### 5.2. Renaming ports is not security

Moving Redis from `6379` to `46379` may reduce automated scan noise, but does not fix network policy, ACL, TLS, or client privileges. Never use "security through obscurity" as a substitute for real controls.

## 6. Redis is not a service meant to be exposed directly to the Internet

In typical application architectures, Redis receives requests from **authenticated backend services**, not from user browsers. Exposing a Redis port publicly creates a massive attack surface:

- The Redis protocol is designed for controlled clients, not as a substitute for HTTP API authorization.
- Key manipulation commands can alter data directly, bypassing Java business checks.
- Even with ACLs, a public endpoint suffers unnecessary scanning, brute-forcing, and DoS.
- If misconfiguration or credential leakage occurs, damage can affect the entire dataset accessible to that client.

**Prioritize connections over private networks, firewalls/security groups, service identity, and TLS/ACL.** For remote developers, use organization-approved access channels such as bastion/VPN/zero-trust access; never temporarily open ports to all IPs.

### 6.1. What to verify in the cloud

- Whether Redis has a public IP/public DNS.
- Whether security group/firewall inbound rules have overly broad CIDRs such as `0.0.0.0/0` or `::/0`.
- Whether an internet gateway/route, load balancer, or port forwarding opens an unintended path.
- Whether a managed Redis endpoint enforces private networking/auth/TLS in its deployment mode.
- Whether there is outbound traffic from services that do not need Redis to the Redis subnet.

Effective network policy must account for **routing paths, firewalls, DNS, and intermediate proxies**, not just a single YAML field.

## 7. bind: restricting listening interfaces

Redis can configure the addresses the process listens on via `bind`.

Example **allowing only local loopback**:

```conf
bind 127.0.0.1 ::1
protected-mode yes
port 6379
```

Not every machine has IPv6 `::1` enabled; check actual listeners and binding capability. For applications running on other machines, Redis must listen on an appropriate **private interface** with firewall/ACL/TLS, rather than automatically opening all interfaces.

### 7.1. What does bind 0.0.0.0 mean?

```conf
bind 0.0.0.0
```

It instructs the process to listen on available IPv4 interfaces in the network namespace. **It does not mean access is allowed through every firewall**, but if host/container/port mapping permits, Redis may become reachable from unintended locations.

**Do not use `bind 0.0.0.0` + disabling protection just to fix `Connection refused`** without verifying network boundaries, TLS, and ACLs. In Kubernetes, interface binding may involve pod IPs, sidecars, and service networking.

### 7.2. bind does not distinguish service identity

If Redis binds to a subnet's private IP, **any client with a network path to that address** can attempt to connect. `bind` does not specify which client is allowed to run `GET` or `FLUSHALL`. Authorization requires firewall/NetworkPolicy and Redis ACLs.

### 7.3. Verifying listeners

On a Linux host **with administrative privileges**:

```bash
ss -lnt
```

Cross-check ports/listening addresses against configuration and container port mappings. Do not assume a port absent from the host's `ss` output is safe if Redis runs in a different container/VM network namespace.

## 8. protected-mode: a safety net, not a complete security model

`protected-mode yes` is a safeguard for situations where Redis is started **without proper network/auth configuration**. Depending on the specific version and configuration, it can restrict access from non-loopback addresses when the server is in an insecure default state.

```conf
protected-mode yes
```

Important limitations:

1. Protected mode **does not replace** firewalls, ACLs, TLS, or a trust boundary model.
2. Do not assume it blocks all access from untrusted clients under every `bind`/auth configuration.
3. When Redis configuration explicitly permits access from a private network, specific controls must still be applied.
4. Do not mechanically disable protected mode upon seeing `DENIED Redis is running in protected mode`; fix binding/network/auth properly first.

### 8.1. Why is a password alone not enough?

If a Redis port remains public, passwords can be brute-forced or stolen via logs, shell history, or non-TLS connections. A legitimate application with overly broad privileges can also be exploited via RCE/SSRF. A password is **one layer**, not a license to open Redis to the Internet.

## 9. Network least privilege: building an allowlist by traffic path

The principle is **default-deny and only allowing flows proven necessary**. Scope must be described by source identity, destination, port, protocol, and purpose.

| Source | Destination | Required flow | Notes |
| --- | --- | --- | --- |
| Java application pods | Redis data nodes | TCP to Redis TLS/data listener | Only authorized apps |
| Redis primary/replicas | Redis peers | Data/replication ports | Per topology and reconnect mechanism |
| Redis Cluster nodes | Cluster peers | Cluster bus port | Only Cluster member nodes |
| Sentinel peers | Sentinel peers | Sentinel port | For discovery/voting per topology |
| Sentinel | Redis primary/replica | Redis data listener | To monitor and coordinate HA |
| Sentinel-aware Java clients | Sentinel | Sentinel listener | To look up primary by name |
| Monitoring agent | Redis / Sentinel | Corresponding observation endpoint/API | Read-only ACL, never borrow admin creds |
| Backup agent | Backup/persistence source | Approved backup path | Prefer private storage and encryption |

Flows not in the table require explicit justification before being granted. Do not allow **an entire application subnet** to access all of Redis when only one service actually needs it.

### 9.1. Egress is as important as ingress

Restricting **ingress to Redis** prevents connections from untrusted sources. Restricting **egress from compromised pods** limits lateral movement and data exfiltration to the Internet. However, misconfigured egress deny can block DNS, Sentinel discovery, replication, or cluster gossip.

**Do not apply default-deny to production without a complete flow inventory and canary testing.**

### 9.2. Partitioning by data function

If one Redis holds public cache and another holds sessions/tokens, each should have **separate service identities, ACLs, subnets/policies, and secrets**. Avoid a single credential or network rule that allows a cache service to read the session store just because both use Redis.

## 10. Firewall/security groups: safe design mindset

A firewall rule should express:

```text
ALLOW source=orders-api-private-subnet
      destination=redis-data-private-ip
      protocol=TCP
      port=6379 (or actual tls-port)

DENY  source=public-internet
      destination=redis-*
      protocol=TCP
      ports=data, sentinel, cluster-bus
```

This is a **pseudo-policy**, not a specific cloud provider's syntax. In real environments, prefer security groups referencing service identities or small source sets, avoiding broad CIDRs that are hard to control.

### 10.1. Private addresses do not guarantee privacy

A `10.0.0.0/8` address may be reachable from other VPCs/peering/VPNs depending on routing. Therefore, "Redis only uses a private IP" is still insufficient: check **who has a network path and permissions**.

### 10.2. Two layers: security groups and host firewalls

Cloud security groups can block traffic remotely before it reaches the VM, while host/container policies further restrict sources already reaching the subnet. A host-level "allow all internal" policy may be acceptable in a tightly managed architecture, but must not replace cloud/VPC ingress audits.

### 10.3. Be careful with IPv6

Blocking `0.0.0.0/0` does not automatically block IPv6 flows. Check `::` listeners, IPv6 routes, and `::/0` rules separately. Redis can be exposed over IPv6 even when IPv4 checks find nothing.

## 11. Kubernetes NetworkPolicy: example of restricting ingress

Suppose all pods in **namespace `redis-system`** have organization-controlled labels:

- Redis data nodes: `app.kubernetes.io/name: redis-data`.
- Sentinel: `app.kubernetes.io/name: redis-sentinel`.
- Permitted applications: `app.kubernetes.io/part-of: redis-client`.

Example **illustrating only ingress to Redis data pods**, not a complete production manifest:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: redis-data-ingress
  namespace: redis-system
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: redis-data
  policyTypes:
    - Ingress
  ingress:
    # Only designated pods may connect to the Redis data listener.
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/part-of: redis-client
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-sentinel
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-data
      ports:
        - protocol: TCP
          port: 6379

    # Cluster bus is strictly for Redis nodes.
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-data
      ports:
        - protocol: TCP
          port: 16379
```

### 11.1. Conditions for this example to be meaningful

1. NetworkPolicy is only enforced if the **CNI/network plugin supports it**.
2. This rule's `podSelector` matches Redis pods in namespace `redis-system`; `from.podSelector` without a `namespaceSelector` defaults to matching pods **in the same namespace**.
3. If Java runs in another namespace, add **both `namespaceSelector` and `podSelector`** with proper syntax; do not change it to allow all namespaces.
4. Port `16379` is only accurate if the Redis Cluster bus actually uses that port. Standalone does not necessarily need a bus.
5. This policy handles **ingress**; it does not automatically configure egress from Redis/Sentinel/clients.
6. If another NetworkPolicy allows broad ingress, effective ingress policies are typically the **union** of allowed flows; this rule does not "override" an existing broad allow.
7. Labels are Kubernetes attributes that need **RBAC/admission controls** for protection; an untrusted workload could forge labels if permitted to create/edit pods.

### 11.2. Sentinel requires its own policy

If deploying Sentinel, build an additional policy for the Sentinel port, for example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: redis-sentinel-ingress
  namespace: redis-system
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: redis-sentinel
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: redis-sentinel
        - podSelector:
            matchLabels:
              app.kubernetes.io/part-of: redis-client
      ports:
        - protocol: TCP
          port: 26379
```

This is also only **one part of the topology**. Sentinel must be allowed outbound connections to Redis nodes; app clients must be allowed egress to Sentinel/data listeners; Redis peers need replication and the bus. If the cluster uses TLS on another port or Java runs in a different namespace, adjust according to the verified diagram.

### 11.3. Do not use a single rule to "prove" cluster-wide segmentation

A NetworkPolicy can be syntactically valid yet ineffective if the CNI does not enforce it, pod labels differ, traffic uses `hostNetwork`, or another ingress path exists outside policy scope. Run **negative tests from unauthorized sources** and evaluate platform policy enforcement.

## 12. Combining network segmentation with Redis ACL

A defense-in-depth design:

```mermaid
flowchart TD
    U["Pod/VM initiates connection"] --> N{"Network allowlist"}
    N -->|"No"| D["TCP connection refused / timed out"]
    N -->|"Yes"| T{"TLS + peer verification"}
    T -->|"No"| E["Invalid handshake"]
    T -->|"Yes"| A{"Redis AUTH / ACL identity"}
    A -->|"No"| F["NOAUTH/WRONGPASS"]
    A -->|"Yes"| C{"ACL command + key patterns"}
    C -->|"No"| G["NOPERM"]
    C -->|"Yes"| H["Redis processes command per semantics and state"]
```

Each layer solves **different problems**:

- Firewall/NetworkPolicy: **who can open a network path**.
- TLS/mTLS: **traffic confidentiality, integrity, and/or peer authentication**.
- ACL: **which Redis user can call which command on which key/channel**.
- Java authorization: **whether the application user is allowed to request this business operation**.

A request passing both TLS and ACL can still be a business violation if Java lacks tenant authorization checks.

## 13. Redis ACL: avoiding one high-privilege account for every service

Redis ACL supports separating users and privileges by **commands, key patterns, and Pub/Sub channels**. The idea is granting least privilege for defined roles.

Example **illustrative ACL file configuration** (containing no real credentials):

```text
user default off
user cache_reader on >REPLACE_WITH_SECRET ~cache:* +ping +get +mget +ttl +pttl
user cache_writer on >REPLACE_WITH_SECRET ~cache:* +ping +get +set +del +expire
```

**Do not use `REPLACE_WITH_SECRET` as an actual password**, and never paste passwords into shell history. In production, generate sufficiently strong secrets through organizational processes, restrict ACL file permissions, and use a secret manager; configure a secure administrative account before disabling the `default` user to avoid locking yourself out of administration.

### 13.1. Both command and key permissions must be right

Granting `+GET` with pattern `~*` still allows reading **any key** if the client knows key names. Conversely, pattern `~cache:*` with `+@all` grants many unnecessary commands; administrative commands in particular can pose risks.

Principles:

1. Each application has its own ACL identity.
2. Allow **specific commands** before broadening to categories.
3. Restrict key names by namespace; check all keys in multi-key commands.
4. Restrict Pub/Sub channel patterns when using Pub/Sub.
5. Do not grant `CONFIG`, `MODULE`, `DEBUG`, `SHUTDOWN`, `FLUSHALL`, `FLUSHDB`, `ACL SETUSER`, or equivalent administrative privileges unless genuinely needed.
6. Restrict `EVAL`/`FUNCTION` for services not requiring arbitrary scripts; allowed scripts can access data according to server execution privileges and Redis version/policy support.

### 13.2. Key prefixes do not automatically isolate tenants safely

If a Java service uses ACL `~tenant:*` for all tenants and receives the tenant ID from an HTTP request without checking permissions, an attacker can still request another tenant's keys **through the legitimate application**. Redis ACL knows nothing about HTTP sessions. Enforce tenant/owner checks in Java and consider separate identities/key patterns if isolation requires it.

### 13.3. Redis ACL and protected-mode do not replace each other

Protected mode is a safety net for insecure configuration; ACL handles identity and Redis command privileges. With ACL, private networking and TLS are still required. With default-deny networking, ACL is still required because a permitted service can be compromised.

## 14. TLS/mTLS: protecting permitted connections

NetworkPolicy limits paths, but does not encrypt bytes between Java and Redis by default. If flows can be observed or cross trust domains, enable properly verified TLS.

A **schematic Redis TLS configuration**:

```conf
port 0
tls-port 6379
tls-cert-file /run/secrets/redis-server.crt
tls-key-file /run/secrets/redis-server.key
tls-ca-cert-file /run/secrets/redis-ca.crt
tls-auth-clients yes
```

In supported environments, `port 0` disables the corresponding plaintext listener; `tls-port` creates a TLS listener. `tls-auth-clients yes` requires a valid client certificate per the CA configuration, forming part of **mutual TLS** when client and server authenticate each other.

**This is not yet a complete deployment config**: verify Redis is built with TLS, key file permissions, certificate renewal, hostname verification, Redis ACLs, replica/Cluster/Sentinel TLS, and network limits.

### 14.1. TLS protects traffic, not key permissions

A client with a valid certificate may still only be permitted to read cache and must not run `FLUSHALL`. TLS/mTLS and ACL address two different layers.

### 14.2. TLS with replication and Cluster

Redis directives such as `tls-replication` and `tls-cluster` apply to replication/Cluster paths when TLS is configured and supported by the version:

```conf
tls-replication yes
tls-cluster yes
```

**Do not enable just these two lines and conclude every channel is encrypted.** Ensure primary, replicas, Cluster bus, and client endpoints are actually compatible with TLS, certificates, and traffic policies. Sentinel environments have dedicated configurations appropriate to the Redis version/provider.

### 14.3. Verification with Redis CLI

```bash
# Use only with authorized endpoints and real certificates.
redis-cli --tls --cacert /path/to/ca.pem \
  -h redis.internal.example -p 6379 \
  --user observer --askpass PING
```

If mTLS is required, provide client cert/key using the method supported by Redis CLI. Never use options that skip certificate verification or pass passwords on the command line just to make a health check pass.

## 15. Protecting secrets and Redis identity lifecycle

A leaked Redis password or ACL user can be used from anywhere with network reachability to Redis. Thus, secret hygiene directly impacts the network threat model.

### 15.1. Where credentials easily leak

- `application.yml` or `application.properties` files committed to Git.
- Environment variables dumped into diagnostic bundles/logs.
- Redis URIs containing passwords logged verbatim.
- Shell history and process lists when passing passwords as CLI arguments.
- Container images with baked-in secret files.
- Monitoring exporters or backup scripts using admin users.
- JVM heap dumps and crash reports containing runtime configs.

### 15.2. Secret provisioning and rotation process

1. Choose Redis accounts per service/role with least privilege.
2. Store secrets in an approved mechanism, restricting read access.
3. Design rotation with an **overlap phase** if deployment needs zero downtime.
4. Monitor Redis client reconnect/auth failures after rotation.
5. Revoke old credentials after verifying all clients have switched.
6. Check backups/logs/CI artifacts to ensure no leaked secrets remain.

Redis supports ACL rotation according to version mechanisms, but exact sequences must be tested with Lettuce/Jedis, Sentinel, and Cluster connection behavior. **Never abruptly change production credentials without a rollback plan and client inventory.**

### 15.3. Dedicated service accounts for replication/observability

Do not share a high-privilege `default` account across Java, replicas, Sentinel, exporters, and DBAs simultaneously. When privileges change or a service is compromised, blast radius must be **bounded by function**.

## 16. Redis Sentinel: the control plane also needs protection

Sentinel monitors primary/replicas, exchanges health state, coordinates failover, and provides client discovery. It is a **control plane**; it does not hold the full dataset like a Redis primary, yet still has major impact on availability and connection routing.

```mermaid
flowchart TD
    J["Java Sentinel-aware client"] -->|"Discovery to Sentinel"| S1["Sentinel A"]
    J --> S2["Sentinel B"]
    J --> S3["Sentinel C"]
    S1 <-->|"Coordination"| S2
    S2 <-->|"Coordination"| S3
    S3 <-->|"Coordination"| S1
    S1 -->|"Monitor/HA commands"| P["Redis primary"]
    S2 --> P
    S3 --> P
    P -->|"Replication"| R["Redis replica"]
    X["Source outside trust boundary"] -.->|"Access denied"| S1
```

### 16.1. Paths that must be intentionally allowed

- Sentinel peers need to communicate per the defined topology.
- Sentinel must connect to monitored Redis primary and replicas.
- Java clients may need to connect to **multiple Sentinel endpoints** to discover the new primary.
- After discovery, Java clients still need TCP/TLS paths to the **returned Redis primary**, not just to Sentinel.
- If Redis/Sentinel advertises an IP/port unreachable from clients, "quorum OK" still does not guarantee application access.

### 16.2. Threats through Sentinel

- A public Sentinel listener creates an unnecessary control-plane attack surface.
- Misconfigured auth/TLS breaks discovery/failover or allows tampering.
- Clients trusting only a single Sentinel and caching IPs too long may keep writing to an old node after failover.
- Firewalls allowing Sentinel-to-Sentinel while blocking Sentinel-to-Redis break monitoring.
- Placing a Sentinel group in the same failure domain risks simultaneous loss of observability.

Quorum and majority guard against certain failure perspectives, **not replacing authentication or private networking**. Never run `SENTINEL FAILOVER` or `REPLICAOF` as a "read-only" test.

## 17. Redis Cluster: protecting data ports and the cluster bus

Redis Cluster partitions 16,384 hash slots across multiple primaries, while nodes use the **cluster bus** to exchange topology information, failure detection, and inter-node coordination.

### 17.1. Two distinct paths

```text
Java / worker       -> Redis client port (e.g. 6379)
Redis Cluster node  -> Redis Cluster bus (commonly 16379)
Replica             -> Primary's Redis data/replication listener
```

The cluster bus is not an API for Java `GET`/`SET`. It must be restricted to **Redis Cluster members**, not opened to all application pods merely because they need the data port.

### 17.2. Cluster bus port is not always 16379

In common Redis Cluster setups, the default bus port is derived from data port plus 10000; custom port declarations, TLS, or managed services can change actual configuration.

When writing firewall rules:

1. Read `port`/`tls-port` and bus port/cluster announce settings.
2. Verify node-to-node connectivity across failure domains.
3. Ensure Redis peers are not inadvertently routed over the public Internet.
4. Block applications/bastions that have no need for bus access.
5. Test resharding, replica promotion, and node restarts in staging.

### 17.3. Topology redirects create additional connection paths

If a Java Cluster-aware client initiates a connection at node A, the server may reply:

```text
MOVED slot host:port
ASK slot host:port
```

The client then needs a network path to the **advertised owner/target**, not just seed node A. A policy allowing only Java→seed 6379 may work for some keys, then fail massively when accessing slots on node B.

### 17.4. Cluster topology is not unconditionally trusted data

Connect only to organization-controlled Cluster endpoints, validate TLS by domain, and apply an allowlist for redirectable hosts. Never allow an untrusted response to make Java actively connect to **arbitrary `host:port` on the Internet** without a network boundary.

Do not open egress to `0.0.0.0/0` just to fix redirect failures. Fix address announcements/node maps and actual required connections.

## 18. A compromised Java application: lateral movement risk

Consider a scenario where a Java cache service suffers remote command execution due to an application bug. The Redis network is configured as:

```text
Java service network -> all Redis instances in entire VPC
ACL application user -> +@all and ~*
TLS -> enabled, but valid credential sits inside Java process
```

TLS prevents eavesdropping in transit, but **does not stop an actor who compromised Java from using its valid secret**. If the ACL grants overly broad privileges, they can read or delete keys beyond the cache scope.

### 18.1. Measures to limit blast radius

- **Separate Redis by sensitivity:** cache, sessions, rate limits, and business state can use separate deployments.
- **Per-service egress allowlist:** only the Redis endpoints the service genuinely needs.
- **Per-service ACL:** minimal commands, key patterns, and Pub/Sub channels.
- **Restrict admin commands:** never grant role-changing, full-wipe, or ACL-modifying commands to app users.
- **Secret rotation and incident response:** ability to revoke individual credentials without disrupting the entire system.
- **Per-identity monitoring:** connections, errors, access-denied events, and rate anomalies by app role.
- **Input validation/authorization:** verify tenant and object ownership in Java before constructing Redis key names.

### 18.2. SSRF differs from Redis protocol privileges

SSRF lets an attacker partially control a backend's destination or request, but impact depends on whether they can emit **Redis protocol bytes** or only HTTP, through which proxy, and whether auth/TLS applies. Do not assume every SSRF automatically reads Redis; what matters is **preventing arbitrary application egress to Redis** and restricting selectable connection targets.

### 18.3. A private subnet can still be a weak trust boundary

If staging and production namespaces both have paths to production Redis, a staging compromise can expose production data. NetworkPolicies/security groups should separate environments and service roles, not merely "Internet" vs "internal."

## 19. Denial-of-service attacks and resource limits

You do not need `FLUSHALL` privilege to take down Redis availability. A legitimate client with overly broad command privileges or an unbounded workload can:

- Open massive numbers of connections causing `maxclients` or file-descriptor pressure.
- Send more commands or deeper pipelines than Redis can process in time.
- Run commands returning huge results, causing output buffer/network pressure.
- Execute long-running Lua/Functions, impacting other requests on the same Redis node.
- Create excessive keys/values, filling RAM and triggering eviction/OOM.
- Grow Pub/Sub slow-consumer buffers or replication backlogs.
- Cause traffic bursts where Java connection pools retry simultaneously, triggering a reconnect storm.

### 19.1. Multi-layer prevention

| Layer | Measures | Limitations |
| --- | --- | --- |
| Network | Allow only necessary services; restrict ingress/egress | Does not automatically stop an allowed service from overusing resources |
| Application | Rate limits, validation, timeouts, circuit breakers, bounded retries | Must handle idempotency and critical paths properly |
| Redis ACL | Do not grant unnecessary commands/scripts/admin rights | Not a per-user ops/s quota |
| Redis config | Appropriate `maxclients`, output buffer limits, maxmemory/eviction | No single config prevents all DoS types |
| Capacity | CPU/RAM/network headroom, proper scaling/sharding | Hot slots/keys can still bottleneck |
| Observability | Errors, memory, buffers, commandstats, p95/p99 | Alerts must pair with controlled actions |

### 19.2. maxmemory is not an absolute RAM limit

`maxmemory` governs Redis eviction/OOM per Redis memory accounting; RSS can still grow due to buffers, fragmentation, and fork copy-on-write during RDB/AOF. A workload generating large output buffers can trigger OS OOM even when the dataset is not huge.

### 19.3. noeviction and allkeys affect security differently

- `noeviction` prevents Redis from evicting state under memory pressure, though writes may fail with OOM.
- `allkeys-*` allows evicting keys without TTLs, potentially breaking idempotency markers, locks/sessions/rate-limit counters if mixed with cache.
- `volatile-*` selects only keys with TTLs and may OOM if no eligible keys remain.

Do not treat eviction policy as "just cache optimization." If Redis stores data tied to **authorization or business guarantees**, premature key loss can become a correctness/security vulnerability.

## 20. Lua, Redis Functions, and admin commands expand the attack surface

Redis supports Lua/Functions for atomic multi-operation execution on a single Redis node. This is useful for caches, rate limits, locks, or local transactions, but a heavy script or unvalidated input can severely spike latency.

### 20.1. Do not allow arbitrary script execution

If a service does not actually need `EVAL`/`EVALSHA`/`FCALL`, do not grant it just for "convenience." If scripts are needed:

1. Keep scripts short, with bounded iterations and bounded input sizes.
2. Pass key names via `KEYS`; do not take untrusted strings to construct Redis keys outside the contract.
3. Control script/function sources in code reviews and deployment pipelines.
4. Measure latency, CPU, and tail impact under realistic workloads.
5. Do not treat an atomic script as a transaction that rolls back all runtime errors.
6. In Redis Cluster, verify keys share the same hash slot; do not assume a script can call across nodes.

### 20.2. High-risk commands

Commands/privileges that alter topology, configuration, or datasets—such as `CONFIG`, `ACL SETUSER`, `MODULE`, `DEBUG`, `SHUTDOWN`, `FLUSHALL`, `FLUSHDB`, `REPLICAOF`, or `CLUSTER RESET`—should not be in a typical Java application's ACL.

Do not rely on an immutable hardcoded list as the sole policy: Redis versions/modules may add commands. Granting privileges must rely on `ACL CAT`/`COMMAND` and actual required features for the running version.

### 20.3. ACL allowing a command does not guarantee business validity

A service permitted `SET cache:*` can still write dangerous values if inputs are unvalidated, such as cache poisoning causing APIs to return wrong data. Enforce schema, TTL, integrity checks, and source-of-truth invalidation in the application.

## 21. Redis Streams, Pub/Sub, and coordination data

Event-processing paths have their own threat model:

| Asset/flow | Risk | Control |
| --- | --- | --- |
| `XADD` to Stream | Outsider injects fake events, causing wrong consumer actions | Producer ACL, schema validation, identity/authorization |
| `XREADGROUP` | Unauthorized consumer reads sensitive events | Consumer key/command permissions, private network |
| `XACK`/`XDEL`/`XTRIM` | Acknowledging/deleting unprocessed events | Least privilege, retention, and business reconciliation |
| Pub/Sub channels | Rogue subscriber eavesdrops or fake publisher injects | ACL channel patterns, TLS, peer restrictions |
| Consumer group metadata | Losing pending state when keys are deleted/evicted | Retention policy, data preservation, and recovery |

### 21.1. Pub/Sub is not an audit log

Pub/Sub messages are not persisted by Redis as a backlog for offline subscribers to replay. If an event is security- or business-critical, use a durable mechanism such as Streams with proper retention, transactional outbox, or a broker designed for that purpose.

### 21.2. Streams still require data protection

Redis Streams provide entry IDs and consumer groups, but if a Stream key is deleted, trimmed before consumers read it, or Redis loses unreplicated data, applications can still miss events. Network encryption/ACL only solves access control; it **does not automatically provide exactly-once delivery or absolute durability**.

## 22. Persistence, snapshots, and backups are another data leak path

Restricting Redis ports **does not protect files on disk**. RDB/AOF files typically hold application data in a format Redis can restore; if snapshot files/buckets are read without authorization, an attacker can extract data without connecting to a Redis port.

### 22.1. Protecting data at rest

- Restrict permissions on the Redis data directory, volumes, and backup objects.
- Encrypt volumes/buckets using organization-approved methods; manage keys separately.
- Never copy production RDB/AOF files onto laptops or uncontrolled test environments.
- Set separate retention, backup lifecycles, and delete/restore permissions.
- Control which KMS/IAM principals can decrypt snapshots.
- Perform restore drills with anonymized datasets whenever possible.

### 22.2. Network TLS does not automatically encrypt RDB/AOF

`tls-port` protects connection traffic, but **does not turn RDB/AOF files into ciphertext on volumes**. At-rest protection requires a separate layer aligned with compliance requirements.

### 22.3. Key names can also be sensitive

Keys like `user:email:alice@example.com` or `token:secret-value` can leak PII/credentials via Redis logs, snapshots, `CLIENT LIST`/`MONITOR`, or tools. Prefer non-sensitive IDs, clear naming conventions, log security, and never put secrets into key names.

## 23. Java/Spring Boot: secure connection configuration

A production Java client typically needs:

- A private endpoint permitted by network allowlist.
- TLS with CA and hostname verification (or mTLS if required).
- A dedicated Redis ACL user for the service, with secret from the environment's security mechanism.
- Finite command/read/connect timeouts and reconnect backoff.
- Redis Cluster/Sentinel-aware topology when using HA; never hardcode a primary IP.
- Metrics by endpoint/role/service without raw keys/secrets.
- Idempotency and reconciliation logic for writes with `UNKNOWN` outcomes.

### 23.1. Directional Spring Boot configuration example

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      username: cache_reader
      ssl:
        enabled: true
      timeout: 2s
      connect-timeout: 2s
      # Password provided via separate secret/config injection.
      # TLS trust material must be fully configured.
```

This is a **conceptual sketch** for Spring Boot versions supporting these keys, contains no real secrets, and is insufficient for direct deployment. Verify property names for your Spring Boot/Lettuce version. If Redis requires Sentinel or Cluster, replace endpoint declarations with the corresponding mode; never treat a fixed host as an HA solution.

### 23.2. Two critically different error types

```text
Redis returns NOPERM/WRONGPASS:
  -> Client reached a Redis process, but lacks authorization.

Client times out after sending INCR/LPUSH/XADD:
  -> Outcome may be UNKNOWN, even if the current socket reconnects.
```

Never blindly retry commands with side effects. Use operation IDs and proper reconciliation sources; a timeout never guarantees Redis "did not write."

### 23.3. What should a Redis health check verify?

`PING` can check liveness/connectivity, but readiness depends on the workload:

- Write clients must reach the **current primary** or the right Cluster slot owner.
- Replica-read workloads must tolerate defined lag bounds.
- The Redis ACL user must have permission for the **commands required** by the service, not just `PING`.
- TLS/secret rotation must not trap clients in infinite reconnects.
- Stream consumers must be able to read groups, recover pending items, and process idempotently.

A probe using admin credentials returning `PONG` does not prove the application's ACL user can `SET` keys in its namespace.

## 24. Threat model for key names and tenant boundaries

Suppose multiple tenants share a Redis Cluster, with keys named:

```text
cart:{tenant42:user7}:items
cart:{tenant42:user7}:total
session:{tenant42:user7}:state
```

Hash tags co-locate aggregate keys into one hash slot, but **hash tags are not an authorization mechanism**. If Java blindly takes `tenantId` from a JSON request without permission checks, a user can make Java read another tenant's keys even though Redis networking and ACL are "properly configured."

### 24.1. Constraints that must connect together

1. Tenant identity must come from a trusted authentication/authorization context.
2. Name keys per validated conventions and avoid arbitrary user-input concatenation.
3. Redis ACL restricts namespaces/commands at the service scope, or per tenant if separate identities truly exist.
4. Cache/TTL/eviction data must preserve access-permission semantics.
5. The source of truth must still verify ownership/tenant when returning data.

### 24.2. Do not use ACL key patterns like SQL row-level security

Redis ACL understands **Redis commands and key names**, not HTTP users, JWT claims, or database row ownership. A service granted `~tenant:*` must enforce proper tenant authorization in Java.

## 25. Security observability: signals from Redis and infrastructure

Redis metrics are one piece of evidence, not an immutable audit log. Combine network access logs, service identity, ACL/auth failures, server stats, and Java behavior.

| Source | Signal | Investigation question |
| --- | --- | --- |
| VPC/firewall/CNI | Denied flows, source/destination anomalies | Who is attempting to reach the Redis port? |
| TLS/ingress gateway | Handshake/certificate failures | Wrong certificate or abnormal traffic? |
| Redis ACL | `ACL LOG`/`NOPERM`/auth errors on supported versions | Which user was denied what privilege? |
| `INFO clients` | `connected_clients`, `blocked_clients` | Is connection count above baseline? |
| `INFO stats` | `rejected_connections`, errors, ops/s | Is there connection churn and command errors? |
| `CLIENT LIST` | `name`, `user`, `addr`, `omem` | Which service holds abnormal connections? |
| `INFO memory` | RSS, dataset, buffers, maxmemory | Is there memory pressure/DoS? |
| `INFO replication` | Link/lag/role | Unknown node or abnormal failover? |
| Java tracing/metrics | Connection failures, reconnect rate, command latency | API impact and error origin? |
| Change/IAM logs | Security group, NetworkPolicy, ACL edits | Who altered access paths or privileges? |

### 25.1. ACL LOG is only one signal

On supported Redis versions/editions, `ACL LOG` helps investigate operations denied by ACL. Never infer "empty ACL LOG = nobody accessed Redis without permission": permitted commands are not logged here, the log has bounded size, and external access paths like backups do not appear here.

### 25.2. CLIENT LIST must be protected

`CLIENT LIST` can expose internal IPs, ACL users, client names, and metadata. Do not dump the full list into public logs. Collect `INFO clients` more frequently; use `CLIENT LIST` for targeted investigations while avoiding high-cardinality raw labels.

### 25.3. Do not run MONITOR continuously as an IDS

`MONITOR` can generate heavy traffic and expose keys/command arguments; on heavily loaded servers it also adds overhead. Security monitoring should rely on **designed, authorized telemetry**, not indefinitely recording all plaintext Redis commands.

## 26. Allowlist test scenarios covering both negative and positive cases

A correct network policy must **allow required flows** and **deny unnecessary flows**.

| Scenario | Source | Destination | Expected result |
| --- | --- | --- | --- |
| Java cache read | Permitted app | Redis data listener | TCP/TLS + right ACL → command permitted |
| Java not using Redis | Other app | Redis data listener | Network denied |
| Internet client | Outside VPC | Redis data/Sentinel/Cluster bus | No public access path |
| Sentinel discovery | Sentinel-aware Java | Sentinel port | Permitted and authenticated |
| Sentinel monitoring | Sentinel | Redis data nodes | Permitted per topology |
| Cluster node gossip | Redis Cluster A | Redis Cluster B bus | Permitted on actual port |
| Normal app calling bus | Java app | Redis Cluster bus | Blocked |
| Redis replica sync | Replica | Primary replication/data listener | Permitted with proper auth/TLS |
| Read-only observer | Monitoring | Redis observation APIs | Permitted with least privilege |
| Observer altering ACL | Monitoring | Redis ACL admin command | Redis returns `NOPERM` |
| Client without trusted cert | Permitted test source | Redis TLS listener | TLS handshake rejected |
| Service with wrong password | Permitted test source | Redis listener | Auth fails, telemetry recorded |

### 26.1. Testing from the right network namespace

A test run on an admin's laptop does **not** represent a Java pod in another namespace. Test from a source with equivalent labels/identity, VPC routes, service mesh, and security groups.

### 26.2. Mistakes when interpreting negative results

- Connection timeout can be caused by firewall, routing, DNS, or server overload—not necessarily the intended policy.
- `NOPERM` proves the command was rejected by ACL, but TCP to Redis **is still open**.
- `NOAUTH` does not prove Redis is safe from leaked passwords.
- A successful `PING` does not prove other Redis nodes or Sentinel/Cluster bus are protected.

### 26.3. Every test must have a rollback

In staging, save configs, measure before/after, and be ready to revert NetworkPolicy changes if they accidentally block replication/failover or Java egress. Never "test security" by cutting a production Redis port without an impact-control plan.

## 27. Isolated lab: observing Redis with no host ports exposed

This lab uses a Redis container with network mode **none**, publishing no ports to the host; it lets learners inspect configuration and observe from **inside the container**, unrelated to production.

```bash
# Execute only on an authorized lab Docker host.
docker run -d --name redis-security-001 \
  --network none \
  redis:7.4 redis-server \
    --bind 127.0.0.1 \
    --protected-mode yes \
    --save "" \
    --appendonly no
```

The `redis:7.4` image is an example, not a claim of being the latest version. Persistence is disabled for the lab; the container is solely for learning **listeners and network controls** and holds no critical data.

### 27.1. Observing from inside the container

```bash
docker exec redis-security-001 redis-cli PING
docker exec redis-security-001 redis-cli ROLE
docker exec redis-security-001 redis-cli CONFIG GET bind
docker exec redis-security-001 redis-cli CONFIG GET protected-mode
docker exec redis-security-001 redis-cli INFO clients
```

Here Redis binds only to loopback **of the container's own network namespace**. A host client has no Docker-published Redis port to access. Do not expose ports to the host just to see `PONG`; use `docker exec` in the lab.

### 27.2. Checking network mode

```bash
docker inspect --format '{{.HostConfig.NetworkMode}}' redis-security-001
```

Expected: `none`. Also check the container's port mapping list with administrative Docker tools to confirm **no Redis data port is published**.

### 27.3. Model-level comparison

| Configuration | Access path | Notes |
| --- | --- | --- |
| `--network none` + bind loopback | Inside container | Suitable for lab verifying no network exposure |
| Publish `127.0.0.1:16379:6379` | Accessible via host loopback if Redis listens appropriately | Still needs ACL/TLS if untrusted sources exist on host |
| Publish on all host interfaces | May create external path depending on firewall | Not a recommended production default |
| Redis private VPC + SG/ACL/TLS | Authorized application services | Common direction for real deployments |

### 27.4. Cleaning up the lab

```bash
docker stop redis-security-001
docker rm redis-security-001
```

Remove only the exact lab container name you created. Never run `FLUSHALL`, `SHUTDOWN`, or modify `CONFIG SET` on shared Redis instances.

## 28. Practical scenario: Java reading cache over a private network

**Business requirement:** the catalog service needs `GET`/`MGET` on a few cache keys; it does not need to modify sessions or change Redis configuration.

### 28.1. Proposed design

1. Place Redis in a private subnet with no public endpoint.
2. Firewall allows only the catalog service to the Redis data/TLS port.
3. Redis ACL `catalog-reader` has only `GET`, `MGET`, `TTL`, and `PING` if needed; key pattern `~cache:catalog:*`.
4. TLS authenticates the server; use mTLS if infrastructure requires it.
5. Credentials read from secret manager, never hardcoded in repo.
6. Java cache misses fall back to authorized source DB/API.
7. Metrics record request success/errors, p95/p99, and connections without logging payloads.

### 28.2. Why not grant administrative commands?

A read-only catalog cache needs no `CONFIG`, `ACL`, `MODULE`, `EVAL`, or `FLUSHDB`. If RCE hits the catalog service, these limits reduce damage even if the attacker uses catalog's Redis identity.

### 28.3. Verification tests

- Catalog service receives `PONG`/`GET` for its proper namespace.
- Catalog service gets `NOPERM` when attempting out-of-scope operations in staging.
- An unrelated pod cannot establish a TCP connection to the Redis listener.
- Internet has no route to data/Sentinel/bus ports.
- Untrusted TLS clients are rejected at the proper boundary.

There is no need to run broad "attacks" or scan masses of IPs to prove results. Test only **approved endpoints** and record evidence by service identity.

## 29. Operational scenario: Redis port exposed to an unintended network

When a Redis endpoint is discovered accessible from an unauthorized zone, prioritize **reducing attack surface and preserving evidence**, rather than immediately wiping data or running destructive commands.

### 29.1. Response sequence

1. **Verify scope:** listener IP/port, public/private routes, security groups, NetworkPolicies, and container port maps.
2. **Reduce risk immediately:** restrict inbound at the network boundary per approved emergency procedure.
3. **Preserve observability:** collect logs/metrics per policy, timestamps, network configs, and ACL changes; do not log secrets.
4. **Assess credentials:** which accounts may have been used or exposed? In what order must they be rotated/revoked?
5. **Inspect Redis state:** role/topology, ACL users, persistence/backups, and signs of unexpected changes.
6. **Reconcile data sources:** sessions, idempotency, inventory/Streams, and sources of truth if applicable.
7. **Controlled recovery:** verify legitimate clients still have access and reconnect/HA/replication are intact.
8. **Post-incident:** identify who created the gap, expand policy drift detection, update CI/admission/monitoring.

### 29.2. What not to do

- Do not run `FLUSHALL` just to "clean up traces."
- Do not delete snapshots/logs before determining evidence retention requirements.
- Do not uncoordinatedly change all passwords causing all Java clients to disconnect at once.
- Do not assume "no Redis errors seen" means no unauthorized access occurred.
- Do not reopen the endpoint for ad-hoc testing without a protective process.

If intrusion or sensitive data exposure is suspected, escalate to the organization's **security incident response process** and evaluate notification obligations under relevant legal scopes.

## 30. Runbook: internal Redis still reachable by unrelated services

A Redis instance in a private subnet may be reachable from too many workloads.

**Step 1:** identify actual source IPs/service identities via VPC/CNI logs and app deployment lists.

**Step 2:** check security groups/NetworkPolicies and broad effective rules. Remember policies can union allowed flows.

**Step 3:** cross-reference `CLIENT LIST`/`INFO clients` with observation privileges to spot abnormal connection groups; avoid publishing raw metadata.

**Step 4:** inspect ACL users and key/command permissions. If all apps share `default`, prioritize an identity separation plan.

**Step 5:** narrow ingress/egress by service role, using canaries so replication/Sentinel/Cluster are not disrupted.

**Step 6:** rotate secrets as needed, verifying legitimate clients reconnect cleanly.

**Step 7:** run negative/positive connectivity tests from the exact namespaces/subnets.

**Step 8:** add rule drift checks to automated/IaC tests; consider admission policies blocking wildcard ingress.

Do not just change `bind` if the root cause is an overly broad security group or clients holding high-privilege credentials.

## 31. Runbook: Redis Cluster/Sentinel has HA but application times out

**Symptom:** Redis nodes are alive, Sentinel reports quorum or Cluster reports slots, yet Java requests fail.

1. Verify Java uses the appropriate **Cluster-aware/Sentinel-aware** client.
2. Identify addresses/ports announced by Redis/Sentinel; are they in the network allowlist?
3. Verify TLS certificates and authentication on data/peer links.
4. Check app→all relevant primaries, app→Sentinel endpoints, Redis peers→bus, and Sentinel→Redis data paths.
5. Inspect `ROLE`, `INFO replication`, `CLUSTER SHARDS`, or `SENTINEL GET-MASTER-ADDR-BY-NAME` depending on mode.
6. Correlate `MOVED`, `ASK`, `READONLY`, `NOAUTH`, `NOPERM` errors with Java logs.
7. Verify client topology refresh/reconnect and retry policies; idempotency for `UNKNOWN` outcomes.
8. Re-measure API readiness and failover recovery, not just per-node `PING`.

**Do not open the entire firewall/egress** to "make Redis Cluster work." Fix the exact flows belonging to the topology.

## 32. Pre-production checklist

| Control | Verification question | Required evidence |
| --- | --- | --- |
| Asset inventory | What data types does Redis store, sensitivity, and source of truth? | Data classification and owners |
| Endpoint inventory | Are there public Redis listeners/port forwardings? | Listener/route/SG audit |
| Network least privilege | Which apps actually need Redis? | Per-service/namespace allowlist |
| Ingress test | Are unauthorized sources blocked? | Timestamped negative tests |
| Egress test | Do clients reach only permitted nodes/ports? | Policy and topology tests |
| Redis Cluster | Is bus open only between nodes? | Flow map, peer connectivity |
| Sentinel | Are Sentinel peers/client discovery secure? | Quorum + auth/TLS/route tests |
| Replication | Do primary/replicas authenticate and connect securely? | Replication link and cert tests |
| Redis ACL | Do app users have least privilege? | ACL review, denied-command tests |
| TLS/mTLS | Is peer identity verified? | Valid/invalid cert tests |
| Secrets | No credentials in repo/logs/images? | Secret scan and rotation plan |
| Java authorization | Is tenant/operation ownership checked? | Authz tests |
| Scripts/functions | Is arbitrary execution disallowed? | Allowlist/code review |
| Memory/DoS | Are capacity/rate/buffer limits reasonable? | Load test and alerts |
| Persistence | Are RDB/AOF/backups protected? | At-rest/restore policy |
| Observability | Sufficient audit/metrics without PII exposure? | Alert/runbook and access review |
| HA/readiness | Does failover still work when policies apply? | Staging failover evidence |
| Incident response | Who isolates Redis, rotates keys, restores? | Escalation and rollback playbook |

### 32.1. PASS status must be conditional

A checklist full of checkmarks is meaningless without **negative tests** and timestamped/environment-tagged evidence. For example, a policy to "block unrelated apps" only PASSES when a genuinely unauthorized source attempts to connect and fails at the designed boundary while legitimate sources continue working.

## 33. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Redis is a cache so it doesn't need a threat model." | Cache can still hold PII, sessions, and impact availability |
| "Private IP means every internal service is trusted." | Trust domains and service identities must still be separated |
| "Just changing port 6379 makes it safe." | Another port does not replace firewall/ACL/TLS |
| "protected-mode replaces firewall and authentication." | Only a safety net for certain configuration states |
| "bind 0.0.0.0 is mandatory to run Redis." | Bind only the interfaces actually needed, with controls |
| "With a password, Redis can be opened publicly." | Brute-force, credential leak, DoS, and authz risks remain |
| "TLS guarantees clients cannot delete keys." | TLS protects transport; ACL restricts Redis commands |
| "mTLS automatically enforces per-tenant permissions." | TLS peer identity does not understand HTTP tenant authorization |
| "One shared +@all ACL user is easier to manage so it's good." | Increases blast radius if one service is compromised |
| "ACL ~cache:* is enough to protect all tenants." | App must still verify owner/tenant |
| "Ingress NetworkPolicy automatically protects all egress." | Egress and DNS/peer flows are separate concerns |
| "A new NetworkPolicy overrides all old allows." | Allow policies can have additive union effects |
| "Kubernetes NetworkPolicy is always enforced on every cluster." | Depends on CNI and deployment scope |
| "Blocking data port 6379 is enough." | Sentinel, Cluster bus, replication, and backups also exist |
| "Cluster bus is the port Java clients must access." | It is for Redis Cluster peers |
| "Java only needs the Redis Cluster seed node." | Redirects may require reaching other owners |
| "Sentinel leader is the Redis primary." | Sentinel is the control plane; a Redis replica is promoted |
| "Sentinel quorum proves Java's path to the new primary is fine." | Java still needs proper routing, TLS, ACL, and reconnect |
| "Redis network encryption encrypts RDB/AOF." | At-rest data must be protected separately |
| "A replica is an immutable backup." | Replication mirrors writes/deletes/evictions; not a backup substitute |
| "Empty ACL LOG proves no unauthorized access occurred." | Only a limited telemetry source |
| "MONITOR is always safe for production security audits." | Adds overhead and can expose payloads |
| "Successful PING proves the app has write permission." | PONG is only a connectivity signal |
| "Redis timeout means the write did not happen." | Write outcome may be UNKNOWN |
| "maxmemory blocks all DoS causing RSS growth." | Output buffers, fork/COW, and host RAM still have limits |
| "With TTL, rate-limit keys always last until TTL expires." | Eviction may remove them early under some policies |
| "Moving all keys to one hash tag helps both scale and security." | Creates hot slots, does not create authz |
| "Client name is a security identity." | CLIENT SETNAME does not replace ACL/TLS/identity |
| "If Redis exposure is suspected, FLUSHALL is the first step." | Isolate access paths, preserve evidence, and reconcile data |

## 34. Self-check questions and design scenarios

1. In Redis, what assets need protection besides String/Hash values?
2. Does a rebuildable cache need confidentiality and integrity controls? Why?
3. Distinguish network trust boundary, TLS peer authentication, Redis ACL, and Java authorization.
4. Using STRIDE, give one example each for Spoofing, Tampering, Information disclosure, and Denial of service in Redis.
5. Why should browsers or mobile apps never connect directly to the Redis data port?
6. What are the common ports for Redis data, Sentinel, and Redis Cluster bus? Why must they not be treated as constants?
7. What does `bind` do? Does it distinguish two Java services in the same subnet?
8. What is `protected-mode`, and why must it not be treated as a firewall?
9. Is a Redis instance with a private IP in a VPC completely safe from a compromised service?
10. Why is an allow rule for `0.0.0.0/0` or `::/0` risky when applied to Redis?
11. A system blocks public IPv4 yet binds IPv6 `::`: what else must be checked?
12. Why does changing the default Redis port not replace a network allowlist?
13. Specify the required allowlist for a read-only Java cache service.
14. With Redis Sentinel, which connection paths between Sentinel peers, Redis data nodes, and Java clients must be permitted?
15. Does Sentinel quorum/majority replace authentication?
16. In Redis Cluster, why does Java need to reach multiple primaries without needing access to the Cluster bus?
17. If Redis Cluster returns `MOVED` to node B and Java only has egress to seed A, why does the request fail?
18. Distinguish Redis data port, replication connection, and Cluster bus port.
19. Does an ingress-only Kubernetes NetworkPolicy block outbound traffic from a Java pod? Why?
20. Why is a same-namespace `podSelector` policy insufficient when the app runs in another namespace?
21. If the CNI does not support NetworkPolicy, does a valid YAML manifest protect Redis?
22. Why might adding a restrictive ingress policy fail to revoke a broad allow from another policy?
23. In Redis ACL, what distinct roles do `~cache:*` and `+GET` play?
24. Why should a cache reader and a Stream worker not share an admin ACL user?
25. List at least five commands/privilege groups that should not be granted to an ordinary Java service.
26. If Java has ACL pattern `~tenant:*`, does Redis automatically validate JWT tenant claims?
27. What does TLS protect? Does TLS automatically encrypt RDB/AOF files?
28. When is mTLS needed, and why is Redis ACL still needed?
29. List at least five ways a Redis password can leak in Java operations.
30. Propose a Redis credential rotation process that prevents thousands of clients from failing to reconnect simultaneously.
31. A Java pod suffers RCE, yet Redis has valid TLS; what can an attacker still do if the ACL grants `@all`?
32. How does SSRF relate to Redis, and how should network egress be restricted?
33. A service opens 50,000 Redis connections in a few minutes: which metrics should be measured before increasing `maxclients`?
34. What problem can Redis `allkeys-lru` cause for idempotency markers and rate limits?
35. Why does `maxmemory` not guarantee Redis RSS will never exceed container limits?
36. Why does Redis Pub/Sub not replace a replayable audit log?
37. How can an unintended `XTRIM` affect the correctness of Stream consumers?
38. Why can granting arbitrary `EVAL` widen the performance attack surface?
39. If an RDB snapshot sits in a public bucket, does a private Redis TCP port prevent data disclosure?
40. Does an empty Redis `ACL LOG` prove no dangerous behavior ever occurred?
41. Design a negative test from an unauthorized pod and a positive test from an authorized Java app for a Redis TLS listener.
42. Why does a `PING` via an admin account not prove the app service's ACL is right?
43. Design a runbook for when Redis has an exposed public listener without signs of data modification yet.
44. Design a runbook for when Kubernetes NetworkPolicy blocks replication/Cluster after a rollout.
45. A Redis Cluster has three primaries in different zones: how would you verify client, bus, replication, and TLS paths?
46. Design a threat model for Redis storing login sessions, product cache, and rate limiters together. Should deployments be separated?
47. Explain how to collect investigative evidence without logging secrets or the entire `CLIENT LIST`.
48. Why does a successful failover not mean all writes have strong durability?
49. Give principles to prevent command abuse without cutting all Redis connections.
50. Build a pre-production deployment checklist covering network controls, TLS, ACL, secret rotation, backups, and negative tests.

**Key takeaways:** Protecting Redis starts with a **threat model**: classify data/assets, identify actors and trust boundaries, then build allowlists for **exact Redis data, replication, Redis Cluster bus, Sentinel, and operational flows**. `bind` and `protected-mode` are only server configuration layers; they do not replace **firewalls/NetworkPolicy, TLS/mTLS, Redis ACL, and Java authorization**. Do not expose Redis directly to the Internet, do not share administrative ACLs across services, and do not assume private subnets are fully trusted. Protect backups, secrets, logs, and scripts as well; monitor access denials, connection churn, buffers, topology, and latency. Test both **permitted flows and denied flows**, ensuring failover/replication still work after tightening policies. During incidents, **isolate under control, preserve evidence, rotate secrets, and reconcile data** instead of destroying datasets. Secure Redis requires **defense in depth and continuous operational discipline**, not a single parameter.
