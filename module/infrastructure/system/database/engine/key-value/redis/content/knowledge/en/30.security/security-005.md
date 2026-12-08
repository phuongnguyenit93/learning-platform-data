# TLS for Clients, Replication, and Cluster Traffic

## 1. The problem: Redis has multiple transport paths to protect

Redis is used as a cache, session store, counter, queue/Stream, leaderboard, and fast key-value data store. A Java application may use **Lettuce** or **Jedis** to connect to standalone Redis, Sentinel, or Cluster. When Redis holds sessions, user data, or business keys, a packet sniffed on an internal network can expose key names, values, `AUTH` commands, and command payloads.

**Transport Layer Security (TLS)** adds encryption, transport integrity checks, and peer identity authentication via X.509 certificates. However, Redis does not have just one TCP connection:

1. **Client → Redis:** Java, `redis-cli`, jobs, health checkers, and monitoring tools sending RESP commands.
2. **Replica → primary:** nodes exchanging replication data, including snapshots and change streams.
3. **Redis Cluster node ↔ node:** the cluster bus exchanging gossip, node status, failover data, and cluster coordination.
4. **Sentinel ↔ Redis/Sentinel:** in Sentinel topologies, control/primary-discovery connections also require TLS consideration.

~~~mermaid
flowchart LR
    J["Java Lettuce/Jedis"] -->|"TLS client-to-server"| P["Redis primary"]
    CLI["redis-cli / metrics exporter"] -->|"TLS client-to-server"| P
    R["Redis replica"] -->|"TLS replication"| P
    subgraph CL["Redis Cluster"]
        A["Primary A"] <-->|"TLS cluster bus"| B["Primary B"]
        B <-->|"TLS cluster bus"| C["Primary C"]
    end
    P -.->|"Environment may use Cluster"| A
~~~

Enabling TLS solely for clients still leaves replication or the cluster bus transmitting unprotected data if misconfigured. Conversely, enabling TLS only on the cluster bus does not protect Java apps connecting over a plaintext Redis port.

### Learning objectives

After this lesson, you can:

- Distinguish **one-way TLS** (client verifies server) from **mutual TLS/mTLS** (both sides present certificates), as well as how both differ from **Redis ACL**.
- Understand **`port`**, **`tls-port`**, **`tls-cert-file`**, **`tls-key-file`**, **`tls-ca-cert-file`**, **`tls-auth-clients`**, **`tls-replication`**, and **`tls-cluster`**.
- Design encryption configurations for **Java clients**, replicas, Redis Cluster, and Sentinel appropriate to your version.
- Inspect certificates for **CA chain, SAN, validity, private key, and truststore** without disabling certificate verification to mask config errors.
- Practice `redis-cli`, OpenSSL, and Java Lettuce examples in an isolated lab.
- Analyze handshake errors, plaintext/TLS mismatches, certificate errors, cluster redirects, replication lag, and TLS CPU/latency costs.
- Establish procedures for **config changes, certificate renewal, rollback, observability, and failover testing**.

## 2. What does TLS protect and not protect?

### 2.1. Three core properties

| Property | How TLS helps | Limitations |
| --- | --- | --- |
| **Confidentiality** | Encrypts bytes exchanged between TLS endpoints | Does not encrypt data once decrypted in Redis RAM or written to RDB/AOF |
| **Integrity** | Detects unauthorized modification of transmitted data within the TLS session | Does not stop a valid app from sending wrong commands or accidental `DEL` |
| **Authentication** | Client verifies server; mTLS also authenticates client via certificate | Key read/write permissions require Redis ACL and business controls |

TLS does not replace firewalls, Kubernetes NetworkPolicy, IAM/ACL, backups, secret management, or Redis patches. It is **one layer** in a defense-in-depth model.

### 2.2. Distinguishing server-auth TLS and mTLS

**Server-auth TLS**:

~~~text
Client ---- ClientHello ----> Redis
Client <--- server cert ---- Redis
Client verifies CA, SAN/hostname, validity
Client <==== encrypted traffic ====> Redis
~~~

The client knows it is talking to a Redis endpoint holding a trusted certificate; Redis does not require the client to present its own certificate. Sending commands may still require **AUTH/ACL**.

**mTLS (mutual TLS)**:

~~~text
Client ---- ClientHello ----> Redis
Client <--- server cert ---- Redis
Client ---- client cert ----> Redis
Both sides verify chain/peer per policy
Client <==== encrypted traffic ====> Redis
~~~

Redis Open Source with TLS defaults to **requiring a valid client certificate** signed by the configured CA; in Redis, you see **`tls-auth-clients yes`** (enabled by default when supported). Consequently, a Java client configured with only the CA and **without a client certificate** may suffer handshake failure.

**`tls-auth-clients no`** allows TLS connections without requiring a client certificate. It **does not disable TLS encryption**, though it lowers TLS-layer authentication requirements. Use it only when your model has suitable ACL/auth/network policies; never copy it to production just because a Java client lacks a configured keystore.

### 2.3. Certificates are not identical to Redis ACL privileges

Separate:

- **TLS trust:** The client verifies the server holds a certificate trusted by a CA and matching the target name; Redis may require a client certificate.
- **Redis ACL:** Redis authorizes commands/command categories, key patterns, and channel patterns per user.
- **Application authorization:** The Java API determines which user may read which cart/tenant; even when Redis ACL permits a key prefix, the application must still enforce business logic.

A client holding a valid certificate is not automatically allowed **`CONFIG SET`**, **`FLUSHALL`**, or reading every key. A Redis user with a valid password does not mean `AUTH` bytes over a plaintext connection are encrypted.

### 2.4. How far TLS protects depends on termination points

If using a proxy/load balancer/sidecar:

~~~text
Java ---TLS---> Proxy ---plaintext---> Redis
~~~

Then **only the Java → Proxy hop is encrypted**. Unless the Proxy → Redis hop has separate TLS protection, you cannot claim "end-to-end TLS to Redis."

Another model:

~~~text
Java ---TLS---> Proxy ---TLS---> Redis
~~~

Both hops are encrypted, yet TLS is terminated and re-established at the proxy. You must inspect certificates/trust on both segments, where plaintext may appear, and who may access the proxy.

### 2.5. Which Redis version introduced TLS support?

**Redis Open Source supports TLS starting in Redis 6.0** when the binary is built with TLS enabled. On older Redis versions or minimal Redis images built without TLS, TLS directives will not work. Inspect the deployed binary/server rather than inferring from `redis-cli` having a `--tls` flag.

Example when building Redis Open Source per official procedures:

~~~bash
# Illustrative only for a dedicated BUILD environment with OpenSSL development libraries.
make BUILD_TLS=yes
~~~

Never rebuild directly on a production machine to "enable TLS" without an upgrade/new-image rollout plan.

## 3. TLS channels and corresponding Redis settings

### 3.1. Key mapping table

| Flow | Primary TLS setting | Meaning |
| --- | --- | --- |
| Java/`redis-cli` → Redis | **`tls-port`**, certificate/CA; client uses **`rediss://`** or **`--tls`** | Encrypts RESP sessions between client and endpoint |
| Redis replica → primary | **`tls-replication yes`** on replica plus primary's TLS endpoint | Replica initiates TLS connections to primary |
| Redis Cluster node ↔ node | **`tls-cluster yes`** on nodes | Protects cluster bus and corresponding node-to-node traffic |
| Sentinel ↔ Redis/Sentinel | TLS listener/certificates and **`tls-replication`** per Sentinel semantics | Encrypts Sentinel communication per topology |
| Dashboard/sidecar/proxy → Redis | TLS settings **of that client/proxy itself** | Do not overlook exporters, health checks, and cron jobs |

**Enabling `tls-port` does not automatically imply `tls-replication yes` or `tls-cluster yes`.** A service can serve clients over TLS while replicas still try connecting plaintext and fail once the primary is TLS-only.

### 3.2. TLS listener and plaintext port are two separate settings

Redis permits plaintext and TLS listeners to run simultaneously on **two distinct ports**:

~~~conf
# Internal migration phase example, not the recommended target configuration.
port 6379
tls-port 6380
~~~

To make a Redis endpoint **TLS-only**, configure:

~~~conf
port 0
tls-port 6379
~~~

**`port 0` disables the Redis plaintext listener**, not the Redis server. **`tls-port 6379`** is the TLS port in this example; `redis-cli` must include `--tls`. Do not assign both to the same port or expect a single listener to auto-detect plaintext vs. TLS in all scenarios.

### 3.3. Certificate and CA paths

~~~conf
tls-cert-file /etc/redis/tls/node.crt
tls-key-file /etc/redis/tls/node.key
tls-ca-cert-file /etc/redis/tls/ca-chain.crt
~~~

| Setting | Contents |
| --- | --- |
| **`tls-cert-file`** | X.509 certificate/chain Redis presents to peers |
| **`tls-key-file`** | Private key matching the certificate |
| **`tls-ca-cert-file`** | CA bundle used to verify peer certificates per role |
| **`tls-ca-cert-dir`** | Directory of CA certificates if used |
| **`tls-auth-clients`** | Whether TLS clients must present a valid certificate |
| **`tls-replication`** | Replica/Sentinel makes outbound TLS connections per config semantics |
| **`tls-cluster`** | TLS for cluster bus and required cross-node connections |

**Private keys must never be committed to Git, pasted into docs, or sent to logs.** Config files can reference paths to secrets, while actual secrets must be provisioned via a proper secrets manager, least-privilege permissions, and a rotation policy.

### 3.4. Minimal TLS-only client endpoint config

~~~conf
# REDIS STANDALONE example; files below must exist and be valid.
bind 127.0.0.1
protected-mode yes
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/server.crt
tls-key-file /etc/redis/tls/server.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
~~~

With **`tls-auth-clients yes`**, every client (including `redis-cli` and Java) must hold a trusted certificate/key. Combining ACL username/password authentication with mTLS operates across two separate layers.

Never treat **`bind 127.0.0.1`** as a cluster or multi-machine production configuration. In real deployments, Redis must bind/announce addresses reachable by authorized clients/nodes, with firewalls limiting access sources.

## 4. PKI for Redis: CA, SAN, certificates, and secret lifecycle

### 4.1. Which certificates are needed?

In production setups, you typically have:

1. **CA or CA bundle** trusted by clients and servers.
2. **Server certificate + private key** for each Redis endpoint, with matching DNS/IP in **Subject Alternative Name (SAN)**.
3. **Client certificate + private key** for Java/`redis-cli` when mTLS is enabled.
4. Certificates qualified for **node-to-node** verification when replicas or Cluster act as both TLS client and TLS server.

Depending on your PKI, a server certificate may carry **Extended Key Usage (EKU)** such as `serverAuth`; nodes also acting as TLS clients may need `clientAuth` as well. Verify your CA policy and Redis/OpenSSL behavior; never blindly reuse `serverAuth`-only certificates for every role if peer EKU checks require `clientAuth`.

### 4.2. SAN and endpoint names

A Java application connects to:

~~~text
rediss://redis-primary.internal.example:6379
~~~

The Redis certificate must match **`redis-primary.internal.example`** per the client's hostname verification rules. If the cert only lists `SAN=DNS:localhost` while the client connects via IP **`10.10.1.17`**, hostname verification can fail even though the certificate is properly CA-signed.

| Connection | Names to consider in SAN |
| --- | --- |
| Single localhost lab node | `DNS:localhost`, `IP:127.0.0.1` |
| Internal Redis via private DNS | Exact DNS endpoint Java uses |
| Redis Cluster | Names/IPs of **all nodes** advertised by `CLUSTER SHARDS`/`SLOTS` and redirects |
| Container/Kubernetes | DNS/Service/Pod identities matching endpoints and routing policy |

Never resolve hostname errors by disabling **`verifyPeer`** in Java production. Fix the SAN, connection hostname, or trust path instead.

### 4.3. CA chain and private keys

A client trusts the server only if the chain validates back to a trust anchor the client accepts. If an internal CA is absent from the **Java truststore**, connections may report **`PKIX path building failed`**, even while `redis-cli` on another machine works using a custom CA bundle.

Principles:

- Use a **dedicated CA per environment/cluster** when feasible to limit trust scope.
- Never share one node's private key as **every node's key** unless approved by policy; prefer per-node certs/keys for independent revocation/rotation.
- Mount private keys read-only where appropriate, readable only by the Redis/application user.
- Never bake private keys into public container images or source control.
- Verify **chain**, SAN, EKU, key match, and validity before rollout.

### 4.4. TLS does not replace ACL

Suppose a Java application uses ACL user **`app-reader`** permitted `GET` on an authorized prefix. TLS protects bytes on the wire; ACL decides which commands/keys that user can access.

Required model:

~~~text
Network/firewall -> TLS peer verification -> Redis AUTH/ACL -> business authorization
~~~

Never give every application a default Redis user with full admin rights merely because the endpoint uses TLS. Securing the transport channel and authorizing commands are **two independent security decisions**.

## 5. Clients: redis-cli, Java, and auxiliary services

### 5.1. redis-cli must speak TLS to a TLS listener

Against a TLS-only Redis at `localhost:6379` with mTLS enabled:

~~~bash
redis-cli -h localhost -p 6379 \
  --tls \
  --cacert /etc/redis/client-ca/ca.crt \
  --cert /etc/redis/client-ca/java-client.crt \
  --key /etc/redis/client-ca/java-client.key \
  PING
~~~

Expect **`PONG`** when the server is running, certificates are valid, network/ACL allow it, and `redis-cli` supports TLS. If Redis enforces ACL, supply authentication cleanly; never hardcode production passwords directly into shell commands saved in history.

If the server does not require client certificates, the CLI may only need **`--tls --cacert ...`**, though understand **`tls-auth-clients no`** is an intentional configuration choice, not a prerequisite for TLS to work.

### 5.2. Common connection mistakes

| Invocation | Endpoint | Typical outcome |
| --- | --- | --- |
| `redis-cli` without **`--tls`** | TLS-only | Handshake failure, connection reset, or timeout |
| `redis-cli` **`--tls`** | Plaintext-only | Handshake failure or protocol error |
| `redis-cli` **`--tls`**, missing proper CA | Server cert from internal CA | Verification failure |
| `redis-cli` **`--tls`**, wrong SAN | Connecting via IP/DNS absent from cert | Hostname/peer verification failure |
| `redis-cli` **`--tls`**, right CA but no client cert | Server requires mTLS | TLS alert `bad certificate`/handshake failure |
| TLS handshake succeeds, wrong ACL user | Redis AUTH/ACL rejects | `NOAUTH`/`WRONGPASS`/`NOPERM` as applicable |

**TLS errors and ACL errors occur at different layers.** Never fix **`certificate verify failed`** by changing a Redis password, and never fix **`NOPERM`** by disabling certificate checks.

### 5.3. Redis CLI Cluster mode needs --tls and -c

A Redis Cluster client must follow redirects:

~~~bash
redis-cli -c -h redis-node-a.internal -p 6379 \
  --tls \
  --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/client.crt \
  --key /etc/redis/tls/client.key \
  GET 'cart:{user42}:items'
~~~

The `GET` may route to a different Redis node. **That target node's certificate and the addresses advertised by `CLUSTER SHARDS`/`SLOTS` or `MOVED` must also be valid.** A lab with one working TLS endpoint does not prove the entire Cluster has TLS properly deployed.

### 5.4. Exporters/health checkers are also Redis clients

A list frequently overlooked during migration:

- Primary Java applications, workers, scheduled jobs, notification services.
- **`redis-cli`** in CI/CD and maintenance scripts.
- Prometheus exporters, monitoring agents, APM probes.
- Backup/restore tools interacting via Redis commands.
- Redis Sentinel clients or service discovery.
- Sidecars, queue consumers, and integration tests.

Just **one cron job** still connecting plaintext to the old port can silently lose key visibility or trigger false alerts once the plaintext port closes.

### 5.5. Java connection contract

A secure Redis connection should make these explicit:

~~~text
host               = redis.internal.example
port               = 6379, actual TLS listener
tls                = enabled
trusted CAs        = proper CA bundle/truststore
hostname verify    = enabled
client certificate = present if mTLS required
Redis ACL user     = workload's user, least privilege
timeouts           = connect/read/command, never infinite wait
~~~

Manage these via operational config/secrets, never embedded in code. Never screenshot or paste passwords/private keys into public internal guides.

## 6. Replication: securing the replica-to-primary link

### 6.1. The replication data path is an outbound client connection

A replica acts as a **TLS client** when connecting to the primary. The Redis primary listens on **`tls-port`**; the replica must be told to use TLS for outgoing connections via **`tls-replication yes`**.

~~~mermaid
sequenceDiagram
    participant R as Redis replica
    participant P as Redis primary
    R->>P: TCP connect to tls-port
    R->>P: TLS ClientHello
    P-->>R: Server certificate
    R->>R: Verify CA / policy
    R-->>P: Client certificate if primary requires mTLS
    P-->>R: TLS handshake established
    R->>P: REPLCONF / PSYNC over TLS
    P-->>R: Encrypted snapshot / replication stream
~~~

**`tls-replication yes` on the replica is critical.** If the primary sets **`port 0`** and listens only on TLS while the replica tries speaking plaintext RESP to the TLS port, the replication link will not form.

### 6.2. Illustrative primary and replica configuration

Primary:

~~~conf
# Primary accessible from designated network; cert/key belong to this node.
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/primary.crt
tls-key-file /etc/redis/tls/primary.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
appendonly yes
~~~

Replica:

~~~conf
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/replica.crt
tls-key-file /etc/redis/tls/replica.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
tls-replication yes
replicaof redis-primary.internal.example 6379
appendonly yes
~~~

This is a **topology pattern**, not a drop-in `redis.conf` for all infrastructure. Declare **`bind`**, authentication/ACL, volumes, `protected-mode`, announce addresses, and firewalls properly. Certificates must trust one another per PKI; replicas may need separate replication credentials/ACLs depending on auth config, and private key paths require strict permissions.

### 6.3. Enable tls-replication on every node capable of role changes

In Sentinel or Cluster, today's replica can become tomorrow's primary, and the old primary can become a replica upon recovery. Configuring TLS only on the current replica without consistent node-wide configuration causes failures **after failover**, even if everything ran fine beforehand.

Your rollout plan must ensure:

- Every node holds certificates/keys/CAs qualified for both server and client roles.
- Every node expected to become a replica can initiate **TLS replication**.
- TLS endpoints produced by **`replicaof`** or failover mechanisms are reachable with matching SANs/trust.
- ACL/replication authentication is not forgotten.
- Upon failover, the **new replica** and **new primary** continue serving TLS along the right paths.

### 6.4. Observing replication after enabling TLS

~~~bash
redis-cli --tls --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/operator.crt \
  --key /etc/redis/tls/operator.key \
  -h redis-primary.internal.example -p 6379 INFO replication
~~~

On the replica (using appropriate endpoint/certs), verify:

~~~text
role:slave
master_link_status:up
master_sync_in_progress:0
~~~

Role/field names may vary by version; **`master_link_status:up`** is a necessary signal, not full proof that the latest data has completed **AOF fsync**. TLS confirms the transport, replication offset/lag confirms copy progress, and persistence confirms durability: three distinct pieces of evidence.

### 6.5. TLS and full resynchronization

When a new replica joins or cannot partial-resync, Redis may transmit an **RDB snapshot and replication stream**. With TLS enabled, bytes on the replica/primary link are protected inside the TLS session, yet:

- TLS does not encrypt RDB/AOF files stored on disk.
- TLS does not reduce network bandwidth needed for full sync.
- TLS adds CPU overhead for encryption/decryption.
- Replicas can still lag due to disk, memory, network, or snapshot processing—not only handshake.

A dropped TLS replication link may auto-reconnect depending on topology; measure **reconnect counts, sync duration, and lag** instead of checking only `redis-cli PING`.

### 6.6. WAIT/WAITAOF do not replace TLS

**`WAIT`** waits for replicas to acknowledge receiving a replication offset per command semantics. **`WAITAOF`** (Redis 7.2+ with appropriate configuration) can wait for local/replica AOF fsync. Neither **encrypts** bytes on the wire.

A plaintext replication link stays plaintext even with `WAIT`/`WAITAOF`; a TLS replication link can still be asynchronous and risk losing updates after failover.

## 7. Redis Cluster: TLS for the cluster bus and inter-node traffic

### 7.1. Cluster uses a dedicated internal protocol

Redis Cluster uses the **client-facing RESP port** for `GET`/`SET` commands and the **cluster bus** for gossip, status, and failover coordination. The cluster bus does not merely carry application data; it governs topology correctness and ownership of the 16,384 hash slots.

Traditionally, the bus port is **client port + 10000**, or explicitly set via cluster bus configuration. Never assume in every topology/NAT setup that the real bus port equals `tls-port+10000`; inspect **`CLUSTER NODES`/`SHARDS` and announce parameters** on the running Redis instance.

### 7.2. TLS for Cluster uses tls-cluster yes

~~~conf
# Template for a Redis Cluster node with TLS on client endpoint.
cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 5000
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/node.crt
tls-key-file /etc/redis/tls/node.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
tls-replication yes
tls-cluster yes
~~~

**`tls-cluster yes`** instructs Redis to protect cluster bus and inter-node connections with TLS; consistent settings across **all nodes** in a cluster are essential. **`tls-replication yes`** is still needed for replica → primary links and cannot be omitted just because `tls-cluster` is enabled.

Never run such a Cluster config verbatim in production: you need per-node certificates, proper addresses/bind/announce, firewalls for client and bus ports, slot assignments, and backup/runbooks.

### 7.3. Why does the cluster bus need protection?

The cluster bus governs node discovery and failover. In deployments/versions with an unauthenticated cluster bus, an untrusted host sending cluster-protocol traffic poses severe risks. Recent Redis docs clarify **`tls-cluster`** as the mechanism authenticating cluster bus peers; newer versions introduce **`cluster-bus-port-protected-mode`** to refuse Cluster startup if the bus is unprotected unless the admin explicitly opts into an unauthenticated bus.

**Default details and parameter names vary across Redis branches/versions.** Never assume all Redis 6/7/8 versions share the exact same newer guards; check release notes and configuration when upgrading.

Never recommend **`cluster-bus-port-protected-mode no`** as a default fix when a Cluster refuses to start: that accepts reduced bus protection. In production, enable **`tls-cluster yes`** and fix certificates/CAs/networking.

### 7.4. Every node must trust and verify cluster peers

Each node acts as both a TLS server for incoming links and a TLS client when dialing other nodes. PKI planning must address:

- Valid certificates/CAs in both directions; appropriate EKU when nodes play both client/server roles.
- **Node IDs** and real DNS/IPs used in practice, not just test hostnames.
- CA bundles holding all required CAs during rotation to avoid splitting the cluster.
- Firewalls for the cluster bus, **never opening the bus to the Internet**.
- Endpoints advertised by `CLUSTER NODES`/`SHARDS` aligned with network zones, proxies/NAT, and TLS clients.

In some versions/node-to-node setups, **peer hostname verification** can differ from Java client policies. Never assume a CA-signed chain guarantees **the exact node's SAN** was checked; evaluate peer verification per version and consider a dedicated CA for the Cluster if needed.

### 7.5. Cluster-aware clients must verify TLS on every node

~~~mermaid
sequenceDiagram
    participant J as Java Cluster client
    participant A as Redis A / TLS
    participant B as Redis B / TLS
    J->>A: TLS handshake + GET key
    A-->>J: MOVED slot B
    J->>B: TLS handshake to B
    B-->>J: Verify B's cert and handle GET
~~~

If A has a valid certificate yet B lacks a matching SAN or only listens plaintext, Java can connect to the seed cleanly and then fail on **`MOVED`** to B. Do not conclude Redis Cluster lost keys when the real issue is peer verification on the target node.

### 7.6. Impact on resharding and failover

During resharding, clients receive **`MOVED`/`ASK`** and open TLS connections to new nodes. During failover, a promoted replica begins serving clients as primary. Therefore:

1. Before migration, verify TLS on **all** primaries and replicas.
2. After migration, test routing across all slot owners, not just one key.
3. During failover, test connection recovery, the new primary's certificate, and replication TLS on role-swapped nodes.
4. Never blindly retry non-idempotent operations when replies drop during TLS reconnects.

TLS secures traffic and peer identity; **it does not provide atomic cross-primary transactions or guarantee all ACKed writes survive failover**.

### 7.7. Redis Cluster and key/slot administration

Inspection commands:

~~~bash
redis-cli --tls --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/operator.crt \
  --key /etc/redis/tls/operator.key \
  -h redis-node-a.internal -p 6379 CLUSTER INFO

redis-cli --tls --cacert /etc/redis/tls/ca.crt \
  --cert /etc/redis/tls/operator.crt \
  --key /etc/redis/tls/operator.key \
  -h redis-node-a.internal -p 6379 CLUSTER SHARDS
~~~

In multi-node Redis Cluster, **`CLUSTER INFO`** from one node reflects only that node's point-in-time view. For TLS/cluster bus errors, compare logs and state across multiple nodes alongside network reachability, cert validity, and slot coverage.

## 8. Sentinel and proxies: channels easily overlooked

### 8.1. Sentinel has dedicated TLS behavior

Redis Sentinel reuses Redis networking, yet **`tls-replication`** also governs how Sentinel connects to Redis primaries and other Sentinels. Official documentation specifies that under Sentinel TLS, **`tls-replication`** controls whether Sentinel uses TLS for outgoing connections and how Sentinel listeners align accordingly.

Switching Redis primary/replica to TLS-only without updating Sentinel causes:

- Sentinel unable to reach Redis primary.
- Degraded or broken monitoring and automatic failover.
- Java Sentinel clients receiving new endpoints yet connecting with plaintext or wrong CA.

Run a **Sentinel failover drill** in staging with the exact TLS/ACL/bind/port/certificates, not just a single `PING`.

### 8.2. Service discovery and advertised endpoints

Java can fetch the master address from Sentinel or Cluster topology. If the new endpoint uses an IP/DNS absent from the server certificate SAN, TLS hostname verification fails. Design ahead:

~~~text
discovery endpoint -> actual Redis address -> matching SAN -> client trust
~~~

A certificate matching **`redis-service.internal`** may fail when Sentinel returns **`redis-node-b.internal`** or a pod IP.

### 8.3. Proxy/load balancer: know where termination happens

Options:

| Pattern | Advantages | Risks |
| --- | --- | --- |
| Java TLS directly to Redis | Fewer hops, clear peer | Java needs reachability and trust for all nodes |
| TLS to proxy, TLS to Redis | Centralized routing, both hops protected | Managing two sets of sessions/certs/trust |
| TLS to proxy, plaintext to Redis | Simpler downstream | Post-proxy hop lacks TLS protection |
| mTLS service mesh | Centralized identity/rotation when properly deployed | Must verify whether Redis and cluster bus are truly encrypted, not just app ports |

For Cluster, **a proxy unaware of the Redis Cluster protocol** can leave `MOVED`/`ASK` pointing to Redis addresses unreachable by clients. Never drop an arbitrary TCP load balancer in front of six nodes assuming Redis Cluster becomes a single endpoint with intact transactions/routing.

### 8.4. TLS and firewalls must work together

TLS does not justify opening Redis/cluster bus ports to the entire Internet. You must:

- Restrict source IPs/subnets/VPCs/security groups/NetworkPolicies.
- Permit only required ports among applications, nodes, and monitoring.
- Avoid default endpoints with broad ACLs and sample passwords.
- Audit firewall/allowlist changes and monitor unexpected connections.
- Keep secrets/certificates out of logs, diagnostic bundles, and container images.

## 9. Hands-on TLS-only and mTLS with an isolated standalone Redis

### 9.1. Safety scope

This lab is **strictly for a test machine** equipped with TLS-enabled Redis Server and `redis-cli`, OpenSSL, and a Bash/Linux/WSL shell. No Internet is needed, no production certs are used, and no Redis module files are modified outside this guide.

We will generate a **short-lived CA**, a server cert with **`SAN=localhost`**, a client cert, run TLS-only Redis on **`127.0.0.1:6387`**, and test mTLS with `redis-cli`.

**Important boundary:** lab private keys are generated unencrypted so Redis/`redis-cli` can read them non-interactively. Keep them in a test directory accessible only to the current user; **never** place them in repositories, container images, public backups, or reuse them in production. Real deployments require organizational PKI and secret management.

### 9.2. Create a private directory without touching running Redis

~~~bash
# Bash/Linux/WSL, run on a lab machine, never on production.
umask 077
LAB="$(mktemp -d /tmp/redis-security-005.XXXXXX)"
echo "Lab directory: $LAB"
cd "$LAB" || exit 1
~~~

Note the printed **`LAB`** path for a second terminal if needed. Never delete an arbitrary directory with a similar name without verifying ownership and contents.

### 9.3. Create a short-lived CA

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out ca.key

openssl req -x509 -new -sha256 \
  -key ca.key \
  -days 2 \
  -subj "/CN=redis-security-005-lab-ca" \
  -out ca.crt
~~~

In real PKI, **the CA private key must never reside on application/Redis servers**. It sits in a temp dir here solely to learn the workflow, with restricted permissions via `umask`. Never copy **`ca.key`** to production Redis nodes or Java clients.

### 9.4. Create a server certificate with proper SAN

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:2048 \
  -out server.key

openssl req -new \
  -key server.key \
  -subj "/CN=localhost" \
  -out server.csr

printf 'subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\nkeyUsage=digitalSignature,keyEncipherment\n' \
  > server.ext

openssl x509 -req -sha256 -days 2 \
  -in server.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -extfile server.ext \
  -out server.crt
~~~

Because `redis-cli` connects to **`localhost`**, `SAN DNS:localhost` enables server identity verification. `SAN IP:127.0.0.1` supports cases where clients connect by IP and validate IP SANs. **CN alone must not substitute for SAN** in modern PKI.

### 9.5. Create a client certificate for mTLS

~~~bash
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:2048 \
  -out client.key

openssl req -new \
  -key client.key \
  -subj "/CN=redis-security-005-lab-client" \
  -out client.csr

printf 'extendedKeyUsage=clientAuth\nkeyUsage=digitalSignature\n' \
  > client.ext

openssl x509 -req -sha256 -days 2 \
  -in client.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -extfile client.ext \
  -out client.crt
~~~

The client certificate is signed by the lab CA and carries `EKU clientAuth`. Redis verifies it when **`tls-auth-clients yes`**. A valid client certificate **does not grant** `CONFIG`/`FLUSHALL` if the corresponding ACL restricts them.

### 9.6. Inspect certificates before starting Redis

~~~bash
openssl verify -CAfile ca.crt server.crt
openssl verify -CAfile ca.crt client.crt

openssl x509 -in server.crt -noout -subject -issuer -dates
openssl x509 -in server.crt -noout -text

openssl x509 -in client.crt -noout -subject -issuer -dates
~~~

In the server output, look for **`X509v3 Subject Alternative Name`** listing `localhost` and `127.0.0.1`; check the two-day validity and matching lab CA. **`openssl verify`** checks the chain; it does not replace hostname verification performed by Java/`redis-cli` during connection.

### 9.7. Start TLS-only Redis in the lab

Before opening port 6387, confirm **no other service uses that port**. In the terminal with `LAB` exported:

~~~bash
# Run only on a Redis lab after confirming port 6387 is free.
redis-server \
  --bind 127.0.0.1 \
  --protected-mode yes \
  --port 0 \
  --tls-port 6387 \
  --tls-cert-file "$LAB/server.crt" \
  --tls-key-file "$LAB/server.key" \
  --tls-ca-cert-file "$LAB/ca.crt" \
  --tls-auth-clients yes \
  --save "" \
  --appendonly no \
  --dir "$LAB" \
  --pidfile "$LAB/redis.pid" \
  --logfile "$LAB/redis.log" \
  --daemonize yes
~~~

**`port 0`** disables the Redis plaintext listener, **`tls-port 6387`** opens TLS. Bound to localhost, the endpoint does not serve external hosts per lab setup. Snapshots/AOF are disabled so test data is non-persistent—**never** apply that pattern to business state.

If Redis fails to start, check whether your binary has TLS, cert/key read permissions, port conflicts, and **`redis.log` inside the exact lab directory**; never re-enable a plaintext port to blindly bypass handshake issues.

### 9.8. Test redis-cli with a client certificate

~~~bash
redis-cli -h localhost -p 6387 \
  --tls \
  --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" \
  --key "$LAB/client.key" \
  PING

redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" --key "$LAB/client.key" \
  SET lab:security:005:sample encrypted

redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" --key "$LAB/client.key" \
  GET lab:security:005:sample
~~~

Expect **`PONG`**, **`OK`**, and **`encrypted`**. Note this is a **String value transmitted over TLS**, not Redis storing encrypted values in RAM; `GET` returns plaintext to authorized clients.

### 9.9. Test missing client certificate

~~~bash
# Intentionally OMIT --cert/--key to observe the lab's mTLS requirement.
redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" PING
~~~

With **`tls-auth-clients yes`**, the handshake is typically rejected because the client presented no cert, before Redis even processes `PING`. This is the expected **`negative path`** test result. Never use **`--insecure`** or **`tls-auth-clients no`** to "fix" it without understanding the auth policy.

If the missing-cert test still succeeds, verify you hit the right server/port/config and check TLS logs. Never assume managed Redis enforces mTLS identically to self-managed Redis Open Source.

### 9.10. Use OpenSSL to observe handshake and server verification

~~~bash
openssl s_client \
  -connect localhost:6387 \
  -servername localhost \
  -verify_hostname localhost \
  -CAfile "$LAB/ca.crt" \
  -cert "$LAB/client.crt" \
  -key "$LAB/client.key"
~~~

Inspect the certificate chain, TLS version, cipher suite, and **`Verify return code`**; exit by closing the session. **`s_client` establishing TLS does not mean Redis AUTH was sent or Redis data can be read.**

In production, gather peer/certificate info via approved monitoring or tools. Never hammer endpoints with tight synthetic handshake loops that exhaust connection slots.

### 9.11. Stop and clean up the lab within scope

~~~bash
redis-cli -h localhost -p 6387 \
  --tls --cacert "$LAB/ca.crt" \
  --cert "$LAB/client.crt" --key "$LAB/client.key" \
  SHUTDOWN NOSAVE
~~~

Wait for the lab Redis process to exit; only once certain **`LAB`** is the exact path created by `mktemp` and holds nothing to preserve should you remove that directory with your file tool.

**Never** run `FLUSHALL`/`FLUSHDB`, delete production Redis certs/volumes, or reuse this two-day test CA as a trusted CA in real environments.

## 10. Verifying TLS for replication and Cluster without creating false confidence

### 10.1. Why one PING is not enough

Receiving `PONG` from a client proves one `Java`/`redis-cli` → Redis listener path works. It **does not** prove:

- Replicas use TLS toward the primary.
- The Cluster bus uses TLS.
- Sentinel has TLS.
- Every node post-failover has valid certs and trust.
- No plaintext listeners remain.

Design tests using a **transport matrix**.

### 10.2. Flow test matrix

| Flow | Positive test | Negative/boundary test |
| --- | --- | --- |
| Java → primary | `GET`/`SET` over TLS + peer verify + ACL | Wrong CA/SAN or missing client cert must fail |
| `redis-cli` → primary | `--tls` + cacert (+ cert/key) returns `PONG` | Plaintext to TLS-only fails |
| Replica → primary | **`master_link_status:up`**, replication offset advances on writes | Omitting `tls-replication` or wrong trust fails link |
| Cluster bus A ↔ B | Cluster converges, slot coverage and `cluster_state` stable with `tls-cluster yes` | Node with wrong trust cannot join properly |
| Cluster client redirect | Keys on node B remain readable over TLS after `MOVED`/`ASK` | Wrong SAN on cert B causes handshake failure |
| Sentinel → primary | Sentinel sees node/mode, failover drill succeeds | Missing `tls-replication` breaks detection/failover |
| Exporter/backup job → Redis | Metrics/jobs run with proper TLS/ACL | Legacy plaintext job cannot connect |

Never induce real failures in production to test negative cases; run those in staging using test certificates.

### 10.3. Two-node replication lab blueprint — schematic, do not run on production

~~~text
Primary TLS listener   : localhost:6387
Replica TLS listener   : localhost:6388
Replica outgoing       : tls-replication yes
Replica target         : localhost:6387
Certificates           : Dedicated lab CA
Security policy        : mTLS + appropriate Redis ACL
~~~

A replica needs its **own certificate and key** qualified to present when acting as a TLS client. In a single-machine lab, `SAN localhost` works for peers connecting over `localhost`; in production, every node needs certificates matching its actual names.

To observe the connected replica:

~~~bash
redis-cli --tls --cacert /path/ca.crt \
  --cert /path/operator.crt --key /path/operator.key \
  -h replica.internal -p 6379 INFO replication
~~~

**`master_link_status:up`** and advancing offset/lag are replication evidence; use **`tcpdump`/Wireshark only within authorized scope** if verifying bytes on the wire. Never store packet captures containing sensitive payloads in uncontrolled locations, especially during plaintext transition phases.

### 10.4. Proving Cluster bus uses TLS requires both config and observation

A Cluster reporting **`cluster_state:ok`** can still run a plaintext cluster bus in certain versions/configs. To prove bus protection:

1. Verify Redis version/TLS build.
2. Verify **`tls-cluster yes`** on every node via authorized admin methods.
3. Verify certs/CAs and actual peer TLS connectivity.
4. Check logs/telemetry during node join and staging failover/reshard.
5. Verify no plaintext cluster bus path is accidentally permitted.

Never treat successful `GET`/`SET` over TLS as proof the internal bus is secured; client port and bus port are separate transports.

## 11. Java Lettuce: rediss://, truststore, mTLS, and Redis Cluster

### 11.1. Enabling TLS does not mean trust is configured right

Lettuce is a Java client supporting Redis standalone, Sentinel, Cluster, pipelining, and async APIs. With Redis TLS, a `RedisURI` is commonly built via:

~~~java
RedisURI uri = RedisURI.Builder.redis("redis.internal.example", 6379)
        .withSsl(true)
        .withVerifyPeer(true)
        .build();
~~~

Or via URI scheme:

~~~text
rediss://redis.internal.example:6379
~~~

**`rediss://`** denotes Redis over TLS; **`redis://`** is ordinary plaintext. Simply adding **`s`** does not guarantee success if the client does not yet trust the internal CA, the hostname is missing from the SAN, or the server requires mTLS without Java having a client certificate/key.

### 11.2. Java mTLS demo using PEM and Lettuce SslOptions

Modern Lettuce provides **`SslOptions.Builder.trustManager(...)`** and **`keyManager(...)`**, accepting PEM CA and client cert/key files:

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SslOptions;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.io.File;
import java.time.Duration;

public final class RedisTlsLettuceDemo {
    private RedisTlsLettuceDemo() {}

    public static void main(String[] args) {
        // Point to the exact lab directory created by mktemp.
        String lab = System.getenv("REDIS_TLS_LAB_DIR");
        if (lab == null || lab.isBlank()) {
            throw new IllegalArgumentException(
                    "REDIS_TLS_LAB_DIR is required");
        }

        RedisURI uri = RedisURI.Builder
                .redis("localhost", 6387)
                .withSsl(true)
                .withVerifyPeer(true)
                .withTimeout(Duration.ofSeconds(5))
                .build();

        SslOptions sslOptions = SslOptions.builder()
                .jdkSslProvider()
                .trustManager(new File(lab, "ca.crt"))
                .keyManager(
                        new File(lab, "client.crt"),
                        new File(lab, "client.key"),
                        null)
                .build();

        RedisClient client = RedisClient.create(uri);
        client.setOptions(ClientOptions.builder()
                .sslOptions(sslOptions)
                .build());

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            System.out.println(commands.ping());
            commands.set("lab:security:005:java", "tls-ok");
            System.out.println(commands.get("lab:security:005:java"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

This example is strictly for the **standalone TLS lab in Section 9** with lab certs, targeting **Lettuce 6.x/7.x providing these APIs**. `client.key` created by **`openssl genpkey`** is typically PKCS#8 PEM matching **`keyManager`** per Javadoc; if your PKI uses another format or encrypted keys, convert or configure accordingly.

To run in a separate Java build environment, set **`REDIS_TLS_LAB_DIR`** to the directory created above, keeping certs/keys/trust protected. Never log key material or bundle private keys into JARs. Do not run Gradle or edit dependencies of this lesson module.

### 11.3. When using Java PKCS12 keystores/truststores

In production, many organizations issue certs/keys as PEM while Java platforms use **PKCS12/JKS**. Another pattern is:

~~~text
Redis server certificate -> Java truststore
Java client certificate + private key -> Java keystore
~~~

Convert formats in an authorized environment:

~~~bash
# Illustrative only: create client PKCS12 keystore.
# OpenSSL will prompt for a password protecting the output file.
openssl pkcs12 -export \
  -in /secure/client.crt \
  -inkey /secure/client.key \
  -out /secure/client-identity.p12 \
  -name redis-client
~~~

The truststore can be built with **`keytool -importcert`** and referenced in `SslOptions` or JVM trust settings per policy. Never hardcode truststore/keystore passwords in code or commit them to source control. Load secrets via a credential provider/secret store and rotate per procedure.

**Never confuse truststore and keystore:** the truststore holds trusted CAs to **verify peers**, while the keystore holds the client's identity private key/certificate to **present to the server**.

### 11.4. Example SslOptions configuration with keystore/truststore

~~~java
SslOptions options = SslOptions.builder()
        .jdkSslProvider()
        .keyStoreType("PKCS12")
        .keystore(
                new File("/secure/redis-client.p12"),
                secretProvider.clientStorePassword())
        .truststore(
                new File("/secure/redis-truststore.p12"),
                secretProvider.trustStorePassword())
        .build();
~~~

This snippet is a **configuration pattern**, where **`secretProvider`** is an app-defined object whose two methods return passwords matching your Lettuce version's API overloads. Do not copy it as a standalone Java class expecting compilation without implementing `secretProvider` and checking constructor/overload signatures.

When you need a standalone compilable example, use the **PEM `trustManager`/`keyManager`** example in Section 11.2. Avoid using **`.withVerifyPeer(false)`** to bypass PKIX/hostname failures; that drops server identity verification.

### 11.5. ACL credentials in Lettuce

If Redis has dedicated ACL users:

~~~java
// Fetch from Secret Manager; never hardcode production passwords.
char[] password = redisCredentialProvider.getPassword();

RedisURI uri = RedisURI.Builder
        .redis("redis.internal.example", 6379)
        .withSsl(true)
        .withVerifyPeer(true)
        .withAuthentication("app-user", password)
        .build();
~~~

**`redisCredentialProvider`** is a hypothetical system API, not a built-in Lettuce class. The example illustrates integration placement; verify overloads and secret lifecycle in your exact version. On a TLS server, `AUTH`/ACL commands travel protected inside TLS; Redis still checks command/key privileges once the connection is established.

### 11.6. Cluster-aware Java client with TLS

Redis Cluster must use **`RedisClusterClient`** for slot-based routing:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

RedisURI seed = RedisURI.Builder
        .redis("redis-node-a.internal.example", 6379)
        .withSsl(true)
        .withVerifyPeer(true)
        .build();

RedisClusterClient clusterClient = RedisClusterClient.create(seed);
try (StatefulRedisClusterConnection<String, String> conn =
             clusterClient.connect()) {
    System.out.println(conn.sync().get("lab:security:{user42}:key"));
} finally {
    clusterClient.shutdown();
}
~~~

In production code, configure **`SslOptions`/CA/mTLS/ACL** on `clusterClient` before connecting, following standalone principles. Every node in the topology may be dialed after redirects, so **every node's** server cert must match advertised hostnames/IPs.

This snippet only illustrates creating `RedisClusterClient` with TLS; do not expect the bare seed example without custom `SslOptions` to connect against an **internal CA/mTLS**. Apply the Section 11.2 configuration pattern for Cluster before calling `connect`.

### 11.7. Topology refresh and reconnect when certificates change

An open TLS connection can remain alive after certificate files change on disk depending on reload/connection lifecycle behavior. Never assume all Java connections update instantaneously.

During rotation, verify:

- New certificates are loaded by Redis/proxies per version-supported methods.
- Java TLS trust material updates and **new connections** use the new version.
- Newly discovered Cluster nodes present valid certificates.
- Connection pools/reconnect/backoff do not trigger storms when old certs expire.
- The client does not disable hostname verification if topology IPs shift.

Specifically, handshake failures during reconnect can degrade availability even while pre-established connections still appear healthy.

### 11.8. Spring Data Redis / Spring Boot

In Spring Boot, recent versions provide corresponding SSL properties such as:

~~~properties
# Conceptual template for Spring Boot supporting these Redis SSL properties.
spring.data.redis.host=redis.internal.example
spring.data.redis.port=6379
spring.data.redis.ssl.enabled=true
~~~

**Property names and truststore/keystore/SSL bundle configs vary by Spring Boot version.** Do not assume these three lines suffice for mTLS on every stack; configure CA/trust, client identity, ACL, Cluster/Sentinel topology, and test hostname verification.

Prefer your framework version's SSL bundle/secrets mechanism over global JVM flags that disable certificate validation.

## 12. Migrating from plaintext to TLS: rollout and rollback plan

### 12.1. Do not flip one config line and call migration done

Suppose applications use plaintext Redis on port 6379 with a primary, a replica, two Java apps, and an exporter. If you immediately set:

~~~conf
port 0
tls-port 6379
~~~

clients still using **`redis://`** or `redis-cli` without `--tls` will break. If the replica lacks **`tls-replication yes`**, replication drops. If Cluster lacks **`tls-cluster yes`**, the bus may remain unprotected or fail to form depending on version.

Migration is a **multi-component configuration change**, not just a Redis listener tweak.

### 12.2. Reference sequence for standalone

1. **Inventory:** identify all Java clients, workers, exporters, backup jobs, admin CLIs, and secrets.
2. **PKI:** issue CA/certs, matching SANs for endpoints, verify validity/file permissions.
3. **Staging:** deploy TLS-only, run positive and negative TLS tests with ACLs.
4. **Capacity:** benchmark handshake overhead, CPU, throughput, p95/p99, and connection pools.
5. **Controlled production dual-listener if needed:** open a new TLS port alongside the old plaintext port on a restricted network; never expose plaintext publicly.
6. **Switch clients:** configure `rediss`/CA/mTLS, canary a few instances, monitor errors.
7. **Confirm all clients moved:** measure traffic on the old plaintext listener and verify inventory.
8. **Disable plaintext:** set **`port 0`** once the TLS path is proven ready; re-verify.
9. **Runbook/rotation:** document procedures, cert expiry alerts, and reconnect tests.

Dual-listener is not mandatory everywhere. If policy forbids plaintext from day one, use **blue/green endpoints**, a maintenance window, or staged proxy migration matched to risk.

### 12.3. Rollout with replication

When replicas exist:

~~~text
Preflight replica cert/trust/ACL
    -> Primary has TLS listener ready
    -> Replica enables tls-replication yes (right endpoint)
    -> Verify master_link_status:up
    -> Test writes and replication lag
    -> Disable plaintext listener if no longer needed
~~~

When migrating both primary and replica together, avoid a state where **the replica speaks TLS while the primary is plaintext-only**, or vice versa. Use temporary dual listeners or endpoint rotation per runbook. Post-failover, confirm the new role remains TLS-compatible.

### 12.4. Rollout for Cluster

Redis Cluster adds **the cluster bus and multiple endpoints**:

~~~mermaid
flowchart TD
    A["Inventory 3 primaries + replicas + clients"] --> B["Dedicated CA/cert per node"]
    B --> C["Test TLS cluster bus / replica / client in staging"]
    C --> D["Verify network/announce/SAN on all nodes"]
    D --> E["Roll out per version-compatible runbook"]
    E --> F["Cluster client TLS, topology refresh, canary"]
    F --> G["Verify 16,384 slots, failover/reshard"]
    G --> H["Remove plaintext paths under control"]
~~~

Never leave half the cluster running TLS bus and half plaintext expecting gossip/failover to self-heal. In Cluster, protocol compatibility between nodes mid-migration depends on version; establish a **staging-verified procedure for your exact topology**.

### 12.5. Rollback must have conditions and security boundaries

Rollback is not simply "turn plaintext back on." Determine:

- Data/replication state before and after the change.
- Can apps roll back to an older TLS client version while keeping connectivity?
- Are other nodes already using the new certs/CAs?
- Would reopening plaintext violate security policy?
- When networking recovers, might apps retry non-idempotent writes causing duplicates?

If security policy prohibits plaintext, rollback may mean **restoring proper certificates/trust** rather than opening an unencrypted listener. Before fixing TLS issues, protect safe access and investigative logs rather than disabling verification layers.

### 12.6. Criteria to accept go-live

| Criterion | Evidence |
| --- | --- |
| Java clients connect over TLS | Connection inspection, positive tests, metrics |
| Hostname verification enabled | Negative tests with wrong SAN/CA rejected |
| mTLS active where required | Certless clients rejected; valid certs accepted |
| Redis ACL active | Users hold only privileges needed to serve |
| Replica TLS active | Link up, offset advancing, lag within bounds |
| Cluster bus TLS active | `tls-cluster` right on all nodes, staging coverage/failover PASS |
| Sentinel/health checkers TLS | Dependent services function after endpoint change |
| Plaintext port closed | Listener/firewall/remaining-traffic checks |
| Performance within SLO | Throughput, p95/p99, CPU/handshake, error budget |
| Cert rotation process ready | Controlled renewal/reconnect tested |
| Rollback plan ready | Runbook states triggers and approvers |

## 13. Renewing and rotating certificates: avoiding unintended outages

### 13.1. Certificate expiry is an operational dependency

A Redis system can run smoothly for months and suddenly lose connections en masse when a server/client cert or intermediate CA expires. Cert validity is checked **during TLS handshake**; pre-existing sessions may stay up briefly, yet upon reconnect/failover/rolling restart, handshakes fail.

Set alerts **ahead of expiration** with enough lead time to:

- Issue new certs and check SAN/EKU/chain.
- Distribute certs/trust safely to all nodes and Java clients.
- Test new connections, reconnects, and failover.
- Revoke/untrust old certs per policy.
- Handle long-lived systems without restarts or forgotten exporters.

### 13.2. Checking validity and issuer with OpenSSL

~~~bash
openssl x509 -in /secure/redis/server.crt \
  -noout -subject -issuer -dates

openssl x509 -in /secure/redis/server.crt \
  -noout -ext subjectAltName

openssl verify \
  -CAfile /secure/redis/ca-chain.crt \
  /secure/redis/server.crt
~~~

Reading certificates **does not** require private keys. Expiry monitoring should read public certificates or metadata, **never collecting private keys** just to check expiration dates.

### 13.3. CA rotation typically needs an overlap trusting both old and new

A two-phase strategy:

~~~text
T0: Redis/clients trust CA_OLD
T1: Distribute trust bundle containing CA_OLD + CA_NEW
T2: Confirm all peers can trust CA_NEW
T3: Swap node/client certs to certs signed by CA_NEW
T4: Verify reconnect, replication, cluster bus, failover
T5: Remove CA_OLD once no peer depends on it
~~~

Switching nodes to `CA_NEW` **before** clients/truststores know `CA_NEW` breaks service. Removing `CA_OLD` too early in Redis Cluster prevents un-rotated nodes from participating in the bus/replication.

A single CA shared across all services widens blast radius upon compromise. Consider dedicated CA/trust boundaries for Redis clusters and manage rotation across failure domains.

### 13.4. Key rotation and certificate reload

Never assume any arbitrary version of Redis, proxy, Java client, or Lettuce **automatically reloads cert files when modified on disk**. Runtime reload/reconfigure capabilities depend on version and termination layer.

Your runbook must specify:

1. **By what mechanism** each component loads new certs: supported TLS config reload, rolling restart, or reconnect.
2. Ordering across CA bundle, server cert, client cert, and replication/Cluster nodes.
3. Testing new handshakes to every node, not relying solely on existing connections.
4. Verifying key/cert match, SAN, EKU, and error logs.
5. Rolling back certs on error without inappropriately opening plaintext.

In Cluster, each rolling restart alters node/replication state; preserve quorum/failover capacity and recovery time within operational bounds.

### 13.5. Secret controls and auditing

| Data type | Where permitted to store? | What to avoid |
| --- | --- | --- |
| CA public certificate | Truststore, access-controlled config management | Mistaking test CA for trusted production CA |
| Server public certificate | Node TLS config/cert chain | SAN mismatched with advertised endpoint |
| Server private key | Least-privilege secret store/volume | Git commits, logs, copying across all nodes |
| Client private key | Workload secret store/cert manager | Baking into JARs/container images |
| Redis ACL password | Secret manager/credential provider | Exposing in URI logs, stack traces, shell history |
| Certificate rotation logs | Access-restricted audit logs | Storing plaintext private keys in logs |

A valid certificate whose private key leaked still requires revocation/rotation; TLS cannot protect against an attacker possessing a valid peer's identity key.

## 14. Performance: TLS has a cost, so measure the real cause

### 14.1. Cost per stage

TLS adds steps and CPU work:

~~~text
TCP connect
    -> TLS handshake: certificate/key exchange, validation
    -> Redis AUTH/ACL (if used)
    -> Redis commands over encrypted records
    -> Redis processing + replication/persistence
~~~

Costs include:

- **Handshake CPU/RTT** on new connections/reconnects.
- **Encryption/decryption and integrity checks** on exchanged bytes.
- **Certificate verification** (chain/SAN/EKU) at session setup.
- Buffering and TLS record sizing affecting traffic patterns.
- TLS on **replication** and **cluster bus** also adding CPU/network overhead, not just client traffic.

Trade-offs depend on TLS version, cipher, OpenSSL/JDK provider, hardware crypto acceleration, payload size, throughput, pipelining, connection reuse, and deployment environment.

### 14.2. Redis I/O threading and TLS vary by version

Older Redis versions had implementation limits around I/O threading with TLS. Current Redis Open Source documentation notes that starting in **Redis 8.0**, I/O threading with TLS is supported. Never repeat the outdated claim **"TLS never supports I/O threads"** as an immutable property of Redis.

When benchmarking, document:

~~~text
Redis server version/build + TLS library
CPU and crypto acceleration capabilities
TLS protocol/cipher
I/O threads config
Connection count / churn rate
Command distribution (GET/SET/HGET/XADD...)
Payload sizes / pipelining
Persistence + replication + Cluster topology
~~~

Never compare TLS Redis 8.x on modern CPUs against plaintext Redis 6.x on an old VM and blame TLS for the entire ops/s delta.

### 14.3. Connection reuse reduces handshake churn

With Java/Lettuce, reuse **`RedisClient`** and multiplexed connections per client semantics rather than creating a new `RedisClient`/TLS socket per HTTP request.

~~~text
Wrong direction:
HTTP request -> create RedisClient -> TLS handshake -> GET -> close

Better direction:
Service lifecycle -> create RedisClient/RedisClusterClient
                  -> open persistent/keep-alive connections appropriately
HTTP requests    -> reuse existing connection per policy
~~~

Connection reuse avoids repeated handshakes, yet never share a connection holding **`MULTI`/`EXEC`, blocking commands, or subscriptions** across unrelated requests without isolation.

### 14.4. Measuring latency at the right layer

| Metric | Why needed |
| --- | --- |
| TCP connect p95/p99 | Reveals slow networking/connection setup |
| TLS handshake p95/p99 | Separates handshake from command latency |
| Certificate verification failures | CA/SAN/expiry failures rarely appear in `SLOWLOG` |
| Redis command p50/p95/p99 | Measures app-visible latency post-connect |
| Connection pool wait/inflight | Heavy reconnects can exhaust pools |
| Redis CPU / system CPU | Crypto overhead and Redis work |
| Network bytes/s | TLS record overhead and replication traffic |
| Replica lag/full sync | Is TLS replication keeping up with throughput? |
| Cluster `MOVED`/`ASK`, reconnects | Do topology shifts trigger extra handshakes? |
| AOF/RDB/fsync latency | Never confuse disk bottlenecks with TLS |

Redis **`SLOWLOG`** primarily measures server-side command execution time, **excluding full TLS handshakes, network RTT, and pool waits**. If Java sees 300 ms while `SLOWLOG` shows no slow commands, inspect connection/cert verification, networking, queues, and retries.

### 14.5. Benchmark twice with identical workloads

A transparent test:

1. Use two lab instances with identical version/config/dataset—one TLS, one plaintext—**strictly inside a controlled test network**.
2. Match connection count, command mix, payload sizes, pipelining, and duration.
3. Measure cold connections and warm connections separately.
4. Test with/without mTLS, **never deploying unverified configs to production**.
5. Test replication and Cluster topology as well if production uses them.
6. Monitor throughput, p95/p99, CPU, memory, SSL handshake errors, and replication lag.
7. Ramp load gradually to find saturation; never run destructive benchmarks on live data nodes.

Never publish a universal "TLS slows Redis by exactly X%." Ratios vary dramatically with value sizes and connection reuse.

### 14.6. Do not downgrade security for speculative throughput gains

When latency climbs after enabling TLS:

- Verify proper **connection pooling/reuse** first.
- Profile whether handshakes or bulk encryption/decryption dominate CPU.
- Check buffers/replica full syncs, network MTU, and JVM GC.
- Use organization-approved TLS versions/ciphers and consider crypto hardware support.
- Evaluate scale-out, batching/pipelining, and Redis version upgrades.

Never treat **disabling hostname verification**, **`tls-auth-clients no`**, or **reopening plaintext ports** as default performance tuning.

## 15. Diagnosing TLS, replication, and Cluster failures

### 15.1. Common errors table

| Symptom | Possible cause | Check/remediation |
| --- | --- | --- |
| **`unknown configuration directive tls-port`** | Redis binary/version lacks TLS support | `INFO server`/build, image/tag, build flags |
| **`SSL routines: wrong version number`** | Plaintext client on TLS port or TLS client on plaintext | Check port and `redis://` vs `rediss://` |
| **`connection reset / EOF` during handshake** | Server closed socket due to TLS mismatch, missing mTLS cert, or proxy error | Redis logs, `openssl s_client`, client TLS settings |
| **`unable to get local issuer certificate`** | Incomplete CA/trust chain | Check CA bundle, intermediate chain |
| **`PKIX path building failed`** in Java | JVM does not trust server CA | Proper `SslOptions`/truststore and complete chain |
| **`No subject alternative names`** or hostname mismatch | Certificate SAN mismatches Java target name | Reissue cert or fix endpoint DNS |
| **`certificate has expired`** | Server/client/intermediate cert expired | Check dates, rotate in right order |
| **`bad certificate / certificate required`** | mTLS requires client cert or cert invalid | Check `tls-auth-clients`, client cert/key/EKU |
| **`key values mismatch / cannot load private key`** | Cert/key mismatch, wrong key format/permissions | Check key pair, file permissions, OpenSSL |
| TLS succeeds yet **`NOAUTH`/`WRONGPASS`** | Invalid ACL authentication | Confirm username/password/credential provider |
| TLS succeeds yet **`NOPERM`** | ACL lacks command/key privilege | Fix least-privilege policy; do not disable TLS |
| **`master_link_status:down`** after enabling TLS | Replica lacks `tls-replication` or wrong trust/ACL | Check replica config and logs on both ends |
| Cluster nodes fail to join/gossip | Inconsistent `tls-cluster`, peer trust error, bus firewall | Check bus port, node-to-node PKI, config |
| `redis-cli` seed `PING` works yet other-slot `GET` fails | Target node unreachable or wrong cert SAN | Check `CLUSTER SHARDS`/`SLOTS`, `MOVED`/`ASK` |
| Post-failover Java fails to reach new primary | Wrong topology/ACL/TLS identity on new node | Warm up/refresh topology, check SAN/trust |
| Sentinel cannot see primary | Sentinel lacks right TLS/ACL | Check `tls-replication`, listener, and failover drill |
| p99 spikes while `SLOWLOG` is empty | TLS handshake/churn, pool wait, or network | Measure handshakes, reconnects, GC, reuse |
| TLS port open yet plaintext still works | **`port`** not set to 0 or proxy retains plaintext endpoint | Audit listeners and network policies |

### 15.2. Layered diagnostic workflow

~~~mermaid
flowchart TD
    A["Java/redis-cli connection fails"] --> B{"TCP reaches right host/port?"}
    B -- "No" --> C["DNS, firewall, listener, advertised port"]
    B -- "Yes" --> D{"TLS handshake succeeds?"}
    D -- "No" --> E["TLS mode, CA, SAN, EKU, client cert, expiry"]
    D -- "Yes" --> F{"AUTH/ACL valid?"}
    F -- "No" --> G["User/secret/key/channel permissions"]
    F -- "Yes" --> H{"Routing/topology right?"}
    H -- "No" --> I["MOVED/ASK, Cluster/Sentinel, per-node certs"]
    H -- "Yes" --> J["Latency/replication/persistence, business logic"]
~~~

This ordering prevents fixing upper-layer bugs by disabling lower-layer protections. **A successful TLS handshake** does not substitute for Redis `AUTH`/ACL; **successful `AUTH`** does not guarantee routing to the right key slot.

### 15.3. Observing TLS without leaking secrets

Useful signals:

- Redis logs for TLS handshake failures **per node** and timestamp.
- JVM/Lettuce exception class and **cause**, never logging Redis passwords or private keys.
- Certificate expiry per node/issuer/SAN.
- Connection attempts, active connections, reconnects, handshake times.
- `INFO replication`, `CLUSTER INFO`/`SHARDS`, failover counts, replica lag.
- TCP/TLS errors from proxies/service meshes if used.
- Count of clients still hitting the plaintext listener during migration.

Never log raw RESP commands containing tokens/sessions in debug logs without data-protection policies. Even an encrypted `GET` over TLS leaks data in **application logs** if values are logged unchecked.

### 15.4. Diagnosing CA/SAN with two tools

~~~bash
# Certificate file: checks public metadata only.
openssl x509 -in /secure/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName

# TLS endpoint: run only against endpoints under your administration.
openssl s_client -connect redis.internal.example:6379 \
  -servername redis.internal.example \
  -verify_hostname redis.internal.example \
  -CAfile /secure/ca-chain.crt \
  -verify_return_error
~~~

If the server requires mTLS, add valid client **`-cert` and `-key`**. If `openssl s_client` hits a verify error, **never** "solve" it by dropping **`-verify_return_error`** and declaring the connection secure.

In Redis Cluster, repeat checks against every node corresponding to all addresses clients actually dial, not just the seed node.

### 15.5. Never treat GET nil as missing key on TLS failures

Some services write:

~~~java
try {
    return redis.get(key);
} catch (Exception error) {
    return null; // Wrong when null means "data does not exist"!
}
~~~

If the real error is a TLS handshake failure or unhandled `MOVED` redirect, that code turns a **connectivity failure** into a **cache miss** or "user does not exist." This can corrupt authorization, quotas, inventory, and idempotency.

Distinguish genuine Redis **`nil`** replies from **`UNAVAILABLE`/`TLS_ERROR`/`AUTH_ERROR`/`TIMEOUT`**. With cache-aside backed by another data source, fallbacks must obey a clear contract with rate limits/circuit breakers to prevent stampedes during widespread Redis disconnects.

## 16. Architecture checklist, pitfalls to avoid, and design exercises

### 16.1. Pre-operations security checklist

| Question | Required evidence |
| --- | --- |
| Does the Redis server binary support TLS? | Redis version/build, startup logs, valid config |
| Are all client endpoints using TLS? | `tls-port`, `rediss` config, connection observation |
| Are plaintext listeners disabled where required? | **`port 0`**, network/firewall/proxy tests |
| Does Redis hold valid server certs? | Issuer, CA chain, SAN, validity, EKU |
| Do clients verify CA/hostname? | Negative tests with wrong CA/SAN rejected |
| Where is mTLS required? | **`tls-auth-clients`**, missing-client-cert test |
| Are Java certs/keys proper? | PKCS#8 PEM or keystore, permissions, `SslOptions` |
| Are secrets safe? | Not committed/logged; rotated via Secret Manager |
| Do Redis ACLs enforce least privilege? | Command/key/channel permissions per workload |
| Do replicas use TLS? | **`tls-replication yes`**, master link up |
| Do role changes/failover keep TLS? | Staging drill, cert/trust on new nodes |
| Does Cluster bus use TLS? | **`tls-cluster yes`** on all nodes, bus test |
| Do Cluster advertised addresses match SANs? | `CLUSTER SHARDS`/`NODES` + TLS connect to all nodes |
| Is Sentinel upgraded? | Primary/Sentinel connections and failover drill |
| Any exporters, backup jobs, admin CLIs still plaintext? | Inventory and per-client tests |
| Is certificate rotation scheduled/timed? | Expiry alerts, runbook/rollback |
| Does TLS benchmark meet SLO? | p95/p99, CPU, handshakes/reconnects, replica lag |
| Any accidental plaintext endpoints left? | Authorized scanner/port inventory |
| Do persistence/backups meet RPO/RTO? | `BGSAVE`/AOF, separate restore tests, distinct from TLS |
| Are TLS errors separated from ACL and app errors? | Error taxonomy, logs/alerts, negative tests |

### 16.2. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Redis has only one TCP path." | Replication, cluster bus, Sentinel, and tooling also exist. |
| "Enabling `tls-port` makes every path TLS." | Replicas need **`tls-replication`**, Cluster needs **`tls-cluster`**. |
| "TLS means all Redis data is encrypted at rest." | TLS protects **in transit**; it does not encrypt RDB/AOF/RAM. |
| "Redis returning PONG over TLS proves replicas use TLS." | PONG verifies only the specific connection tested. |
| "mTLS and Redis ACL are the same thing." | mTLS authenticates TLS peers; ACL authorizes Redis commands/keys. |
| "Setting `tls-auth-clients no` disables TLS." | It skips client cert requirement; TLS encryption remains active on TLS listeners. |
| "Clients with strong passwords don't need TLS." | `AUTH` over plaintext can be sniffed; passwords do not encrypt traffic. |
| "If the cert is CA-signed, the server name must be right." | **SAN/hostname** must also match. |
| "Using `rediss://` means no truststore/CA needed." | Internal CAs still require explicit trust in Java. |
| "`verifyPeer=false` is just a speed optimization." | It removes server identity verification, opening MITM risk. |
| "Java TLS to proxy protects the whole backend." | If proxy→Redis is plaintext, that segment stays plaintext. |
| "`tls-cluster yes` replaces `tls-replication yes`." | Those two directives govern different traffic flows. |
| "Cluster bus is fully protected if firewall rules match." | Firewalls restrict sources; TLS/peer-auth protects traffic/identity. |
| "One Cluster node having a right cert means all do." | Redirects can reach nodes with wrong CA/SAN. |
| "Testing one Redis Cluster endpoint secures all slots." | Test all owners/replicas and failover/reshard. |
| "Enabling TLS never increases latency." | Handshakes and crypto have measurable costs. |
| "Empty SLOWLOG means zero TLS latency." | TLS/network/pool waits are not fully captured in `SLOWLOG`. |
| "Replacing cert files updates all live connections." | Reload/reconnect depends on implementation and version. |
| "On TLS failure, GET can return null as a cache miss." | Connectivity errors differ from Redis returning `nil`. |
| "`WAIT`/`WAITAOF` encrypt replication." | They confirm replication progress/durability, not wire encryption. |
| "Enabling TLS prevents accidental deletes or power loss." | Separate backups, persistence, idempotency, and DR are required. |

### 16.3. Scenario exercise: migrating an e-commerce Redis cluster

A Java platform runs:

~~~text
Redis Cluster:       3 primaries + 3 replicas
Clients:             Java Lettuce, redis-cli, metrics exporter
Current network:     application->Redis uses plaintext
Replication:         asynchronous, TLS unverified
Cluster bus:         internal network, encryption unverified
Keys stored:         shopping carts, sessions, product cache
New TLS policy:      encrypt all connections, mTLS for node-to-node
SLO:                 p99 GET < 10 ms; max failover 30 seconds (target)
~~~

Produce a design specifying:

1. Which **traffic flows** must be encrypted and the corresponding Redis settings.
2. Certificate/server identities and SANs per node, plus trusted CAs.
3. Client identities for Java and `redis-cli`, plus dedicated **ACLs**.
4. Migration plan using dual-listener or blue/green, ensuring exporters are not missed.
5. Ordering for **`tls-replication`** and **`tls-cluster`**, and how to test the cluster bus before production.
6. How Java Cluster clients handle **`rediss`, certificate verification, topology refresh, and `MOVED`/`ASK`**.
7. Failover scenario for primary A where replica A1 becomes the new primary.
8. Plan if node B's certificate expires mid-reshard without falling back to plaintext.
9. Metrics validating **security** and **performance SLOs**.
10. CA/cert rotation plan with rollback that never opens unauthorized plaintext endpoints.

**Completion criteria:** post-change, clients lacking CA trust or required identity are rejected; legitimate apps use TLS to all nodes; replication/cluster bus and failover work; no unapproved plaintext listeners remain; measured p99/CPU/reconnects stay within budget.

### 16.4. Troubleshooting exercise

Suppose Java reports:

~~~text
Redis seed node A: PING OK over TLS
GET user:42:session: SSLHandshakeException
Redis Cluster MOVED to node B
Node B certificate SAN lists only localhost
Java connects to node B via redis-node-b.internal
~~~

Answer:

- Why does `PING` to seed A not prove the whole Cluster is sound?
- Why did the failure occur after `MOVED` rather than on initial connect?
- Fix the **SAN** or disable **`verifyPeer`**? Why?
- How do you inspect `CLUSTER SHARDS`/`SLOTS` and announced endpoints?
- After issuing a new cert for B, what reconnect/CA rotation/ACL checks are needed?

**Sound resolution:** fix **SAN/identity on node B** and endpoint config while keeping peer verification; test TLS connectivity to every node the app can reach, including replicas post-failover. Never coerce TLS failures into cache misses.

## 17. Self-check questions, short answers, and references

### 17.1. Self-check questions

1. In which version did Redis Open Source introduce TLS support, and what build requirement applies?
2. How does **`port 0`** differ from **`tls-port 6379`**?
3. What are the three most critical transport paths to encrypt in standalone Redis with replicas and Redis Cluster?
4. Why does enabling `tls-port` alone not guarantee the replication link is encrypted?
5. Which directive tells a replica to initiate TLS connections to its primary?
6. Which directive enables TLS for the Redis Cluster bus?
7. How do TLS and Redis ACL solve different problems?
8. How does **mTLS** differ from **server-auth TLS**?
9. Does **`tls-auth-clients no`** turn a TLS listener into plaintext?
10. In Java, how do **`redis://`** and **`rediss://`** differ?
11. Why does Java need a CA/truststore when Redis uses an internal CA?
12. Why can a certificate with a valid issuer still be rejected by Java?
13. When Java follows `MOVED` from Redis node A to B, why must B's cert have a matching SAN?
14. Does Redis TLS automatically encrypt RDB and AOF files on disk?
15. Does a replica returning `master_link_status:up` prove data has been fsynced on the replica?
16. To test mTLS, what negative test scenario should be run in the lab?
17. Why should **`--insecure`/`verifyPeer=false`** never be a production solution?
18. During TLS rotation, why must **both old and new CAs** sometimes be trusted simultaneously?
19. Why can Redis Cluster fail when `tls-cluster` is deployed inconsistently?
20. When handshake failures spike while `SLOWLOG` is empty, what should you measure?
21. Why might Redis Cluster connect to the seed yet fail to read keys in other slots?
22. A Java connection uses TLS to a proxy, and the proxy uses plaintext to Redis: is that end-to-end encryption?
23. Why should you never swap certificates without testing reconnects?
24. Does an application using ACL passwords and mTLS still need a firewall?
25. Why can TLS, replication, persistence, and backups not replace one another?

### 17.2. Brief suggested answers

1. **Redis 6.0**; the Redis Open Source binary must be built with TLS support such as **`BUILD_TLS=yes`**.
2. **`port 0`** disables the plaintext listener; **`tls-port 6379`** opens a TLS listener on port 6379.
3. Client traffic, replication links, and the Cluster node-to-node bus.
4. Replicas must be configured to initiate TLS connections with the right port/CA/identity.
5. **`tls-replication yes`**.
6. **`tls-cluster yes`**.
7. TLS protects transport/peers; ACL governs command and key/channel permissions.
8. mTLS requires both sides to present/verify certificates per policy; server-auth only requires the client to verify the server.
9. No; it remains a TLS listener, just without mandating client certificates.
10. **`redis://`** is typically plaintext; **`rediss://`** enables TLS.
11. The default Java truststore may lack the internal CA.
12. Hostname/IP SAN mismatch, expired cert, wrong EKU, or incomplete chain.
13. Java opens a new TLS connection to B and verifies B's exact identity.
14. No; TLS is in-transit security, while at-rest encryption requires separate mechanisms.
15. No; it indicates replication link status, whereas fsync has different semantics.
16. A client lacking a certificate or using a wrong CA/SAN must fail the handshake.
17. Because skipping server verification opens risk of connecting to spoofed peers.
18. Nodes/clients do not swap certs simultaneously, requiring a trust-overlap phase.
19. Cluster peers may fail handshake/gossip, impacting slots and failover.
20. TLS handshake latency, connect/reconnects, pool wait, CPU, cert verify failures, networking.
21. Redirects to another node with invalid cert/port/firewall or client lacking Cluster routing.
22. No; the proxy→Redis hop is plaintext unless encrypted separately.
23. Live sessions may not use the new cert yet; new handshakes could fail.
24. Yes; network isolation is an additional defense layer.
25. TLS secures transit; replication copies state; persistence writes to disk; backups preserve independent recovery copies.

### 17.3. Official references

Read these pages matching the **exact Redis/Java client versions deployed**:

- [Redis TLS — client, replica, Cluster bus, and configuration parameters](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/)
- [Redis security — ACL, network security, and TLS](https://redis.io/docs/latest/management/security/)
- [Redis TLS implementation / server-to-server / cluster bus security](https://github.com/redis/redis/blob/unstable/TLS.md)
- [Redis connection URLs — redis:// and rediss://](https://redis.io/docs/latest/develop/clients/connection-urls/)
- [Redis Lettuce — TLS/Cluster connections](https://redis.io/docs/latest/develop/clients/lettuce/connect/)
- [Lettuce SslOptions — certificate, keystore, truststore](https://redis.github.io/lettuce/advanced-usage/client-options/)
- [Redis Jedis — TLS connections and Java certificates](https://redis.io/docs/latest/develop/clients/jedis/connect/)

### 17.4. Architecture decision summary

| Objective | Resolution |
| --- | --- |
| Protect Java client RESP commands | TLS listener **`tls-port`**, `rediss`, CA/hostname verify |
| Protect replica data sync from primary | **`tls-replication yes`**, matching certs/trust |
| Protect Redis Cluster gossip/failover | **`tls-cluster yes`** and node-to-node PKI |
| Allow only clients with certificates | **`tls-auth-clients yes`**, client identity and CA |
| Restrict Redis user to specific commands | **ACL**, never rely solely on mTLS |
| Protect data on disk | Separate at-rest encryption/RDB/AOF/backup controls |
| Zero disruption on cert expiry | Expiry alerts, rotation, overlapping CA trust, reconnect tests |
| Reduce TLS overhead | Connection reuse, benchmarks, capacity tuning; never disable verify |
| Recover from node failure/accidental deletes | Proper replication, persistence, backup/DR, and idempotency |

**Conclusion:** To protect Redis comprehensively in transit, treat **client TLS, replication TLS, and Redis Cluster bus TLS as three separate configuration scopes**. Clients use `rediss` or `--tls` with verified CA/SAN; replicas need `tls-replication`; Cluster nodes need `tls-cluster`. **mTLS authenticates peers but does not replace Redis ACL**, and TLS does not replace at-rest encryption, backups, or failover durability. Before production, test both valid and rejected connections, verify all nodes/redirects, measure handshakes and p99, test rotation/failover, and only then close plaintext listeners per an approved runbook.
