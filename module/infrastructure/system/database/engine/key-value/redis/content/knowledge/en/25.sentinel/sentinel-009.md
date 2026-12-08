# Authentication, TLS, and Sentinel Access Configuration

Redis Sentinel monitors Redis primary/replica servers, assists in failure detection, and orchestrates failover when the primary stops functioning properly. Java applications can query Sentinel to learn the current primary address, then connect directly to Redis for reads and writes. Therefore, securing a Sentinel-backed system **is not just setting a password on port 6379**: there are also Sentinel-to-Redis connections, inter-Sentinel communication, clients querying Sentinel, replicas authenticating to the primary, and TLS transport channels.

This lesson focuses on **authentication, TLS, and Sentinel access configuration** in the **Sentinel** chapter of the Redis module, tied to replication, persistence, Java client practices, and operational diagnostics. The goal is designing a system where a permission or certificate issue **never silently breaks monitoring, node discovery, or failover**.

> **Version scope:** Redis ACLs on data nodes start in Redis 6; Sentinel supports ACLs for the Sentinel endpoint itself starting in Redis 6.2. TLS is available from Redis 6 when built with TLS support. Illustrative examples use modern Redis Open Source and are not verbatim production configs. Strings such as `<REDIS_MONITOR_SECRET>` are **placeholders that must be replaced with securely provisioned secrets**, not sample passwords for real use.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Diagram the authentication flows **Sentinel → Redis**, **Sentinel ↔ Sentinel**, **Replica → Primary**, and **Application → Sentinel → Redis**.
- Distinguish `sentinel auth-user`/`sentinel auth-pass` from `sentinel sentinel-user`/`sentinel sentinel-pass`, `requirepass`, `masteruser`/`masterauth`, and application accounts.
- Create Redis ACLs with **least privilege** for Sentinel to monitor and execute role transitions.
- Protect the internal `__sentinel__:hello` channel, preventing application users from overly broad Pub/Sub permissions.
- Configure ACLs on Sentinel endpoints for **inter-Sentinel** and **client discovery** accounts.
- Understand legacy password-only compatibility and how to avoid mixing authentication models on the same Sentinel group.
- Configure TLS for Redis data nodes, replica replication, Sentinel listeners, Sentinel-to-Redis links, and inter-Sentinel links.
- Verify CA certificates, SANs, mTLS, hostnames, addresses returned after failover, and NAT/container impacts.
- Connect Jedis using **two separate credential sets** for Sentinel and Redis.
- Diagnose `NOAUTH`, `WRONGPASS`, `NOPERM`, TLS handshake failures, hostname mismatches, and failover failures caused by missing permissions.
- Build deployment checklists, credential/certificate rotation procedures, and safe failover test suites.

## 2. Four Connection Groups Requiring Protection

A Sentinel topology typically has:

```mermaid
flowchart TB
    APP["Java Application"] -->|"1. ACL + TLS discovery"| S1["Sentinel S1 :26379"]
    APP -->|"2. ACL + TLS data"| P["Redis Primary :6379"]
    S1 <-->|"3. ACL + TLS mesh"| S2["Sentinel S2 :26379"]
    S1 <-->|"3. ACL + TLS mesh"| S3["Sentinel S3 :26379"]
    S1 -->|"4. ACL + TLS monitor/failover"| P
    S2 -->|"4. monitor"| R["Redis Replica :6379"]
    P -->|"5. replication auth + TLS"| R
    APP -.->|"Discover new primary address"| S2
```

| Flow | Who opens connection to whom? | Authentication credentials | Role |
| --- | --- | --- | --- |
| **Application → Sentinel** | Java client → Sentinel | **Discovery** account on Sentinel | Read primary address, permitted topology |
| **Application → Redis** | Java client → primary/replicas | **Application** account on Redis data node | Commands `GET`, `SET`, etc. per key ACL |
| **Sentinel → Redis** | Sentinel → primary and replicas | `sentinel auth-user` + `sentinel auth-pass` per master group | `PING`, `INFO`, `ROLE`, Pub/Sub hello, failover coordination |
| **Sentinel ↔ Sentinel** | Sentinel connecting to peer Sentinels | `sentinel sentinel-user` + `sentinel sentinel-pass` (ACL mode) | Cross-monitoring, consensus/failover authorization |
| **Replica → Primary** | Redis replica → Redis primary | `masteruser` + `masterauth` on replica | Replicate data per replication protocol |

**All of these are distinct identities and trust paths.** If you reuse one password like "redis123" for the application, Sentinel mesh, monitoring, and replication, leaking one secret can allow an attacker to execute admin commands across multiple planes.

### 2.1. Sentinel does not sit in the path of every GET/SET command

Typical workflow:

1. Client queries one of the Sentinels with `SENTINEL get-master-addr-by-name mymaster`.
2. Sentinel returns the primary host/port.
3. Client opens a **new connection to the Redis primary** using Redis data-node credentials and TLS.
4. On failover, Sentinel announces new topology; the client must refresh its pool/connections and authenticate appropriately on the new primary.

Thus **authenticating successfully to Sentinel does not mean the client has permission to Redis**, and vice versa. Default Sentinel port **26379** serves only control plane/discovery, not `SET` commands against the dataset.

### 2.2. Three special permission groups to separate

The following sections use illustrative account names:

- `redis-sentinel-monitor`: account **on Redis primary/replicas** for Sentinels to monitor and coordinate failover.
- `sentinel-mesh-admin`: account **on Sentinel instances themselves** for Sentinels to authenticate to one another.
- `sentinel-discovery`: account **on Sentinel instances** used by applications to query info.

Separately, `app-redis` is the account on Redis data nodes for applications to execute data operations. These four names do not need to match one another.

## 3. Preflight: Topology, Version, and Network Scope

Before editing authentication/TLS configs:

1. Identify Sentinel count, DNS/IP addresses, ports, and failure domains. A resilient deployment usually uses **at least three independent Sentinels**.
2. Check Redis version and TLS/ACL support on **every** Sentinel, primary, and replica.
3. Identify `master-name` in `sentinel monitor`, e.g., `mymaster`; this is the Redis group identifier, not a username.
4. Check how nodes **discover each other's addresses**, especially DNS, containers, Kubernetes Services, NAT, and firewalls.
5. Identify where secrets/certificates are managed and the re-issuance process.
6. Maintain valid fallback admin access to avoid locking out the entire system when turning `default off`.

Minimal Sentinel example (without auth/TLS enabled, solely to identify structure):

```conf
port 26379
sentinel monitor mymaster 10.20.0.10 6379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 180000
sentinel parallel-syncs mymaster 1
```

The trailing `2` in `sentinel monitor ... 2` is the **ODOWN detection quorum**, not two replicas or two authorized accounts. Quorum and the Sentinel majority needed to authorize failover also do not mean Redis synchronous replication mode.

### 3.1. Sentinel needs a writable configuration file

Sentinel stores discovered state and new primary info by **rewriting its config file**. The file must exist and be writable; running Sentinel with a read-only `sentinel.conf` can prevent Sentinel from starting or persisting state across failovers.

This creates a security trade-off:

- The file must be writable by the Sentinel service user.
- The file may contain `sentinel auth-pass` and `sentinel sentinel-pass`, so it **must not be world-readable**.
- Manage the file via appropriate volumes/permissions; never put private keys or passwords into Git.
- When using config automation, account for Sentinel modifying the file at runtime; avoid overwriting and reverting to stale state on deploy.

## 4. First Authentication Layer: Sentinel to Redis Data Nodes

This flow frequently causes "Sentinel cannot see replicas" or "detects down yet failover fails" when ACLs lack permissions.

### 4.1. Using ACLs on Redis 6+

On **every Redis primary and replica that can join group `mymaster`**, define the exact same monitor account with matching name, secret, and required permissions:

```text
ACL SETUSER redis-sentinel-monitor ON >REPLACE_WITH_SECRET resetchannels &__sentinel__:hello +multi +slaveof +ping +exec +subscribe +config|rewrite +role +publish +info +client|setname +client|kill +script|kill
```

This is an **official Redis permission reference pattern**; verify command renames, ACL rules, and your exact version. `REPLACE_WITH_SECRET` is not a production secret; the line is run inside an authorized admin Redis CLI session where `>password` is ACL syntax (if invoked from a shell, prevent `>` from being interpreted as redirection).

Role of key permissions:

| Permission | Why might Sentinel need it? |
| --- | --- |
| `+ping`, `+info`, `+role` | Check health and topology |
| `+subscribe`, `+publish` | Sentinel discovery via hello channel |
| `+multi`, `+exec` | Execute certain coordination tasks transactionally |
| `+slaveof` | Change replica/primary relationships during failover (legacy command name compatible with `REPLICAOF`) |
| `+config|rewrite` | Persist updated configuration during coordination |
| `+client|setname`, `+client|kill` | Manage connections per Sentinel mechanics |
| `+script|kill` | Handle blocking scripts |
| `resetchannels &__sentinel__:hello` | Restrict Pub/Sub solely to the internal Sentinel channel |

**Sentinel does not need `+@all`, `allkeys`, or `allchannels` on data nodes** just to monitor. This substantially reduces privilege compared to granting admin everywhere.

### 4.2. Configuring each Sentinel

In `sentinel.conf` of **every Sentinel** monitoring `mymaster`:

```conf
sentinel monitor mymaster 10.20.0.10 6379 2
sentinel auth-user mymaster redis-sentinel-monitor
sentinel auth-pass mymaster <REDIS_MONITOR_SECRET>
```

The name `mymaster` **must match** the group name declared in `sentinel monitor`. The `auth-user`/`auth-pass` pair lets Sentinel authenticate to both the primary **and replicas in that group**; provision this identity identically across all participating nodes.

If a Sentinel manages multiple master groups, each can have **its own credential set per group name**. Do not configure `sentinel auth-user` expecting it to be a Sentinel endpoint username: it is the account **logging into Redis data nodes**.

### 4.3. The __sentinel__:hello channel is a security boundary

Sentinel uses the `__sentinel__:hello` channel on **Redis data nodes** to discover peers and exchange topology metadata. Discovery HELLO messages **have no separate content authentication layer**, so Sentinels read and trust info from this channel.

If an application account has:

```text
allchannels
&*
```

or `PUBLISH` rights to `__sentinel__:hello`, that account can inject forged HELLO payloads to trick Sentinels about endpoints and disrupt monitoring/failover; in severe cases, Sentinels could connect to attacker-controlled addresses and leak administrative credentials.

**Enforce all of the following together**:

1. Monitor account receives only `&__sentinel__:hello` for Pub/Sub.
2. **All non-Sentinel accounts** on primary/replicas are denied publish/subscribe on this channel.
3. Audit the `default` account too—especially on deployments upgraded from older permissive configs.
4. Treat the `__sentinel__:` prefix as a **protected internal namespace**.

Starting in Redis 7.0, `acl-pubsub-default` defaults toward `resetchannels` for new users, yet that **does not automatically restrict existing legacy ACLs**. Never assume Redis 7+ makes the hello channel safe automatically.

### 4.4. Distinct from Replica → Primary authentication

A Redis replica uses its own **replication credentials** to authenticate to the primary. In ACL mode, create a dedicated user on the primary:

```text
ACL SETUSER redis-replica ON >REPLACE_WITH_REPL_SECRET +psync +replconf +ping
```

Then on each replica:

```conf
masteruser redis-replica
masterauth <REPLICA_SECRET>
```

These permissions differ completely from `redis-sentinel-monitor`. Replicas need permissions to join the replication stream, whereas Sentinel needs permissions to **monitor and reconfigure roles**. On failover, a former replica becomes primary; ensure **ACLs on all data nodes** are prepared for role swaps.

## 5. Legacy Password-Only: requirepass and masterauth

Before per-user ACLs, many Redis deployments used `requirepass` and `masterauth`.

Example across Redis nodes in the **same group** (primary and replicas that may swap roles):

```conf
requirepass <REDIS_DATA_PASSWORD>
masterauth <REDIS_DATA_PASSWORD>
```

And on **every Sentinel**:

```conf
sentinel auth-pass mymaster <REDIS_DATA_PASSWORD>
```

The key point is that Sentinel uses one `auth-pass` per master group to enter **primary and replicas**, so password-only secrets must match across monitored nodes. `masterauth` belongs to a data replica connecting to the primary; `sentinel auth-pass` belongs to Sentinel monitoring data nodes.

### 5.1. Prefer role-based ACLs when available

Password-only is inflexible because permissions cannot be split; clients sharing the password can wield broader rights than needed. ACLs let you create:

- A monitor user with config and hello channel rights, **without GET/SET access to arbitrary keys**.
- A replica user limited to `PSYNC`/`REPLCONF`.
- An application user scoped to `~pattern` keys and required commands.
- A discovery user on Sentinel scoped to reading topology.

When migrating from password-only to ACLs, plan phased rollouts and test failover afterward; never disable `default` until all clients, replicas, and Sentinels hold valid new credentials.

## 6. Second Authentication Layer: Securing the Sentinel Endpoint Itself

The Sentinel server itself listens for connections from apps and peer Sentinels, typically on port `26379`. Setting a password on the Redis primary **does not protect the Sentinel port**.

Redis documentation distinguishes:

- **ACL mode** for Sentinel starting in **Redis 6.2**.
- **Password-only mode** on Sentinel in older Redis versions.
- **Never mix ACL mode and password-only mode across the same Sentinel group** as if they were seamlessly compatible.

### 6.1. ACLs on Sentinel: admin for inter-Sentinel mesh

For Sentinels to authenticate with one another, Redis docs illustrate a **broad-privilege admin account on Sentinel**, because Sentinels execute coordination/admin commands rather than merely looking up the primary address.

On **each Sentinel instance**:

```text
ACL SETUSER sentinel-mesh-admin ON >REPLACE_WITH_MESH_SECRET allchannels +@all
```

Only after verifying the new admin account can log in and operate across the entire mesh should you consider:

```redis
ACL SETUSER default off
```

**Note:** `+@all` here is for the **inter-Sentinel admin account on the Sentinel endpoint**, not permissions granted to app accounts or to Sentinel's monitor user on Redis data nodes. Guard this secret tightly and restrict usage to authorized hosts/networks.

In the config of **each Sentinel**:

```conf
sentinel sentinel-user sentinel-mesh-admin
sentinel sentinel-pass <SENTINEL_MESH_SECRET>
```

The directives `sentinel sentinel-user` and `sentinel sentinel-pass` configure **credentials Sentinel uses to log into peer Sentinels**. They **do not replace** `sentinel auth-user mymaster ...`/`auth-pass` for logging into Redis data nodes.

### 6.2. Read-only account for application discovery

Applications do not need `+@all` on Sentinel merely to fetch the primary address. On each Sentinel, create a scoped discovery user matching your client library's API:

```text
ACL SETUSER sentinel-discovery ON >REPLACE_WITH_APP_SENTINEL_SECRET -@all +auth +client|getname +client|id +client|setname +command +hello +ping +role +sentinel|get-master-addr-by-name +sentinel|master +sentinel|myid +sentinel|replicas +sentinel|sentinels +sentinel|masters
```

This is a **topology-reading ACL sample** from official docs; check any extra commands your actual Jedis/Lettuce version runs. Some clients subscribe to event channels or call additional commands to refresh topology; if used, grant **exact** required commands/channels instead of blindly enabling `+@all` to "fix errors."

For the discovery user:

- Deny `SENTINEL FAILOVER`, `SENTINEL RESET`, `SENTINEL SET`, and topology-altering commands.
- Deny `ACL SETUSER` or `CONFIG SET` on Sentinel.
- Grant only commands needed for clients to discover primary/replicas and health.
- Test discovery **after** failover, not only at startup.

### 6.3. Why mesh ACL and client ACL differ

| User on Sentinel | Used by | Typical permissions |
| --- | --- | --- |
| `sentinel-mesh-admin` | Sentinels talking to peers | Admin/coordination, tightly guard secret and network |
| `sentinel-discovery` | Java/Go/Node clients | Query primary address, node list, heartbeat |
| `default` | Legacy or unauthenticated connections | Disable/restrict once migration completes |

**The inter-Sentinel account is not a "default" credential handed out to every client**. If an app token leaks, impact should remain limited to reading allowed discovery metadata, never commanding failovers.

## 7. Password-Only Mode for Sentinel Itself

When not using ACLs on Sentinel, instances can configure:

```conf
requirepass <SENTINEL_SHARED_PASSWORD>
```

Per Redis docs, this password serves **two purposes**:

1. Forces clients connecting to Sentinel to authenticate.
2. Used by Sentinel to **authenticate to peer Sentinels**.

Therefore Sentinels in password-only mode must share the **same password**. It is distinct from `sentinel auth-pass mymaster`, which targets Redis data nodes.

**Do not copy the Redis data-node password over to Sentinel for convenience.** Those accounts guard separate attack surfaces; when ACLs are available, separate users and secrets.

### 7.1. Migrating from requirepass to ACLs

A planned sequence:

1. Create mesh admin and discovery users on **all** Sentinels while access paths remain healthy.
2. Test both users with a dedicated client and confirm required permissions.
3. Configure `sentinel sentinel-user`/`sentinel-pass` across the entire mesh.
4. Watch discovery, `+sentinel`, `-sdown`/`+sdown`, `+odown`, and quorum health.
5. Switch Java clients to the discovery user's username/password.
6. Only once both inter-Sentinel and clients are stable should you remove legacy mode/disable `default` per runbook.

**Never change secrets, migrate ACLs, and enable TLS in one unrecoverable step**. Break changes into verified phases to avoid simultaneous lockouts.

## 8. Authentication Does Not Replace Network Isolation

Even with ACLs, Sentinel and Redis ports must never be exposed to the public Internet.

Minimum network access scope:

| Endpoint | Authorized clients | Should block |
| --- | --- | --- |
| Redis primary/replica `:6379` or TLS port | Authorized apps, replicas, Sentinels | Public Internet, unrelated services |
| Sentinel `:26379` or TLS port | Peer Sentinels in mesh, discovery apps, operators | Public Internet, apps not needing discovery |
| SSH/management | Bastions, controlled operators | Direct admin access from arbitrary pods |

Layer firewalls/security groups/Kubernetes NetworkPolicies, private networking, authentication, TLS, and auditing together. `bind`/protected-mode is only one defense layer; it does not replace network policies or ACLs.

### 8.1. ACLs on Redis and on Sentinel are two separate spaces

A common mistake:

```text
Redis primary: ACL SETUSER sentinel-discovery ...
```

does not create that user on the Sentinel port. Conversely, `ACL SETUSER redis-sentinel-monitor` on a Sentinel does not grant monitoring rights on the Redis primary. Always check **which port you are connected to** before reading or editing ACLs.

## 9. TLS: Encrypting Both Control Plane and Data Plane

Redis Open Source supports TLS since Redis 6 when built with TLS. TLS protects against eavesdropping and tampering on the wire when certificates are configured and verified properly.

With Sentinel, protect:

- Java → Sentinel: primary address, topology metadata, and discovery credentials.
- Sentinel → Sentinel: coordination info and inter-instance authentication.
- Sentinel → Redis data nodes: monitor credentials and failover orchestration commands.
- Redis replica → primary: replication traffic and replica credentials.
- Java → Redis primary: application data and data credentials.

**Enabling TLS only on Redis port 6379 does not encrypt Java → Sentinel or Sentinel ↔ Sentinel traffic.**

### 9.1. Certificates and CA

Redis TLS typically uses:

```conf
tls-cert-file /secure/redis/node.crt
tls-key-file /secure/redis/node.key
tls-ca-cert-file /secure/ca/root-ca.crt
```

- `tls-cert-file`: server certificate.
- `tls-key-file`: matching private key, needing strict permissions.
- `tls-ca-cert-file`: trusted CA used to verify peers.

Each endpoint needs a certificate matching the **DNS name or IP peers actually connect to**. Include proper DNS/IP SANs matching your architecture; avoid disabling hostname validation to bypass DNS/cert issues.

### 9.2. mTLS differs from Redis ACLs

Redis TLS by default can require a **client certificate** signed by a trusted CA. This is mutual TLS (**mTLS**), controlled by:

```conf
tls-auth-clients yes
```

If set to:

```conf
tls-auth-clients no
```

the server does not require clients to present certificates as mTLS demands; connections remain encrypted, yet **Redis AUTH/ACL** and proper network controls are mandatory. **Never treat `tls-auth-clients no` as skipping application authentication.**

ACLs and TLS verify different properties:

| Mechanism | What does it verify? |
| --- | --- |
| CA/certificate | Does the TLS peer hold a cert issued by a trusted authority? |
| Hostname/SAN | Does the cert match the endpoint the client intends to connect to? |
| mTLS | Does the client hold a valid client certificate? |
| Redis ACL | Once logged in, which commands, keys, and channels may the client access? |
| Network policy | Who may reach the port to initiate connections? |

Production should combine appropriate layers rather than treating any single layer as sufficient.

## 10. TLS Example for Redis Primary/Replica

Suppose Redis data nodes are accessed over TLS on port **6379**. A config skeleton on each Redis data node:

```conf
# redis.conf - illustrative, file paths must actually exist.
port 0
tls-port 6379
tls-cert-file /secure/tls/redis-node.crt
tls-key-file /secure/tls/redis-node.key
tls-ca-cert-file /secure/tls/ca-chain.crt
tls-auth-clients yes
```

Meaning:

- `port 0`: disables the plaintext TCP listener on the Redis node.
- `tls-port 6379`: opens the TLS listener.
- `tls-auth-clients yes`: requires client certificates per mTLS policy; applications, Sentinels, and replicas must all present **client certificates** trusted by the CA.
- ACL/`AUTH` still determines which commands each user may run.

### 10.1. Replicas must enable TLS for outbound replication

On replicas:

```conf
replicaof redis-primary.internal 6379
tls-replication yes
masteruser redis-replica
masterauth <REPLICA_SECRET>
```

With mTLS, replicas also need cert/key/CA files from the common TLS config. When a replica connects to `redis-primary.internal:6379`, the primary's cert must be valid for that DNS/IP; opening `tls-port 6379` on the primary without **enabling `tls-replication yes` on replicas** typically causes handshake/protocol failures.

**Note:** the example uses a hostname because TLS certificates normally carry DNS SANs. If your Redis version/topology lacks proper hostname support, fix DNS/announce/cert design incompatibles rather than disabling hostname verification.

### 10.2. Verify a Redis node with redis-cli

On a test machine holding valid client certificates and permissions:

```bash
redis-cli --tls \
  --cacert /secure/ca-chain.crt \
  --cert /secure/client.crt \
  --key /secure/client.key \
  --user app-redis --askpass \
  -h redis-primary.internal -p 6379 PING
```

`--askpass` avoids placing plaintext passwords directly in command-line arguments. Still protect terminal history, certificate/key files, and environment variables containing secrets.

**Never use `--insecure` or `tls-auth-clients no` to make a "test pass"** in production when the goal is verifying mTLS/hostnames. If a check fails, inspect CA, SANs, certificate expiry, and how client configs load.

## 11. TLS Example for Sentinel Instances

Sentinel inherits many Redis network/TLS options. A critical detail emphasized by Redis docs: **`tls-replication`** controls whether Sentinel uses TLS for outbound connections to Redis primaries/replicas and to peer Sentinels.

`sentinel.conf` skeleton for Sentinel S1:

```conf
# Sentinel TLS-only: default plaintext port disabled.
port 0
tls-port 26379
tls-cert-file /secure/tls/sentinel-s1.crt
tls-key-file /secure/tls/sentinel-s1.key
tls-ca-cert-file /secure/tls/ca-chain.crt
tls-auth-clients yes
tls-replication yes

# Master group, over TLS Redis port 6379.
sentinel monitor mymaster 10.20.0.10 6379 2

# S1 -> primary and replicas (accounts on Redis nodes).
sentinel auth-user mymaster redis-sentinel-monitor
sentinel auth-pass mymaster <REDIS_MONITOR_SECRET>

# S1 -> S2/S3 (account on Sentinel nodes).
sentinel sentinel-user sentinel-mesh-admin
sentinel sentinel-pass <SENTINEL_MESH_SECRET>
```

Sentinels S2/S3 use their own ports and certificates with matching logical auth configs, CA trust, `mymaster` name, and planned quorum. In practice `10.20.0.x` are **illustrative private-network addresses**; substitute verified endpoints.

### 11.1. Four common TLS mistakes

| Misconfiguration | Symptom |
| --- | --- |
| `tls-port` set yet Sentinel lacks `tls-replication yes` | Outbound links to Redis/peer Sentinels speak wrong protocol |
| Redis primary TLS-only, replica lacks `tls-replication yes` | Replica fails to sync |
| Sentinel listener TLS-only, app connects plaintext TCP | Handshake/protocol failure |
| Redis/Sentinel requires client cert yet client omits one | TLS handshake rejected before ACL AUTH |

**TLS handshake success does not mean the client is authorized**: after TLS, Redis can still return `WRONGPASS` or `NOPERM` for bad username/password/ACL.

### 11.2. Rules involving multiple certificates

A Sentinel acts as both:

- **TLS server** when Java clients or peer Sentinels connect to port 26379.
- **TLS client** when it connects to primary/replicas or other peers.

When both sides enforce mTLS, it needs certificates/keys valid as a **server certificate** and accepted as a **TLS client** under your PKI. Many setups can share one cert for both roles if EKU/CA/policy permits; where policy separates EKU or CAs, issue certs per policy and verify Redis's certificate usage.

### 11.3. TLS enabled while plaintext port remains open

If configured with:

```conf
port 26379
tls-port 26380
```

Sentinel exposes **both plaintext and TLS listeners**. Enabling TLS alone does not prove "every connection is encrypted." In TLS-only environments, set `port 0` and enforce inbound network policies as designed.

## 12. TLS Connections and Hostnames Returned After Failover

TLS certificate validation requires peer names to match SANs. However, Sentinel may discover Redis replicas by IP and return an IP address for the new primary after failover. Problem:

```text
Java asks Sentinel: where is mymaster?
Sentinel returns: 10.20.0.12:6379
Java opens TLS to 10.20.0.12
Server cert: DNS: redis-replica-2.internal
No IP SAN: 10.20.0.12
=> TLS hostname / identity mismatch
```

Never fix this by **disabling certificate validation** or using a trust-all SSL context in production. Fix DNS, SANs, or announce settings so client endpoints match issued certificates.

### 12.1. Sentinel hostname support

Since Redis 6.2, Sentinel offers:

```conf
sentinel resolve-hostnames yes
sentinel announce-hostnames yes
```

Meaning:

- `resolve-hostnames yes`: allows Sentinel to accept/resolve hostnames in `sentinel monitor` and certain discovered replica addresses.
- `announce-hostnames yes`: Sentinel uses hostnames when announcing instances, writing configs, and replying to clients instead of defaulting to IPs.

When using hostnames in `sentinel monitor`:

```conf
sentinel resolve-hostnames yes
sentinel announce-hostnames yes
sentinel monitor mymaster redis-primary.internal 6379 2
```

Ensure **every Sentinel** has reliable DNS resolution and clients support hostnames returned by Sentinel. Some older Sentinel clients expect IPs by default; test with your actual Jedis/Lettuce version.

### 12.2. Announcing addresses of replicas and Sentinels

Redis replicas can be configured to announce a hostname:

```conf
replica-announce-ip redis-replica-2.internal
```

Sentinels can announce the address/port other Sentinels use to contact them:

```conf
sentinel announce-ip sentinel-s1.internal
sentinel announce-port 26379
```

Both announce settings avoid advertising unreachable internal container IPs/ports. Still, an announced hostname must:

1. Resolve cleanly via DNS from **every authorized client**.
2. Route to an actually open TLS port.
3. Match a SAN issued for that TLS endpoint.
4. Align with network policies, NAT/LB/service mesh.

A name resolving only inside a pod network yet returned to Java clients outside that network breaks connectivity after failover, even though the Sentinel cluster itself works.

### 12.3. NAT/Docker and port mapping

Redis Sentinels discover each other via HELLO messages advertising each node's address/port. NAT and port mapping can break alignment with the true reachable endpoint.

Example:

```text
S1 inside container: 172.18.0.2:26379
S1 externally exposed: sentinel-s1.internal:31679
S2 can only reach sentinel-s1.internal:31679
```

If S1 advertises `172.18.0.2:26379` and S2 has no route to that IP, Sentinel auto-discovery or quorum fails. Similarly, a Redis replica announcing the wrong port prevents Sentinel from connecting to promote it.

Solutions include 1:1 host/port networking, proper announce addresses, or container topologies with stable DNS. Verify **bidirectional connectivity** and TLS identity, not just a single `PING` from an admin host.

## 13. Do Not Confuse Redis Replication Auth with Sentinel Authentication

A group with Redis primary P, replica R, and Sentinel S:

```text
Application --[sentinel-discovery]--> Sentinel S
Application --[app-redis]----------> Redis P
Sentinel S --[redis-sentinel-monitor]--> P and R
Sentinel S --[sentinel-mesh-admin]--> peer Sentinels
Replica R --[redis-replica]--------> P
```

If P requires `masterauth` from R while granting `redis-sentinel-monitor` to S, R **does not automatically reuse** S's credentials to replicate. Each connection uses credentials configured at its initiator.

### 13.1. Failover and preparing the new role

When a replica is promoted:

- It becomes the Redis primary accessed by applications.
- Sentinel may send `REPLICAOF NO ONE`/`SLAVEOF NO ONE` and other config commands.
- Remaining replicas need auth and TLS to follow the new primary.
- Applications need valid Redis data credentials on the **new primary**, not only on the initial primary.
- The new primary's certificate must match the hostname returned by Sentinel.

Therefore, testing only initial P is insufficient. **Consistent ACL/PKI across all nodes eligible to swap roles** is essential for failover to actually work.

### 13.2. ACLs do not automatically sync between Sentinel and Redis

Sentinel ACL users and Redis data-node ACL users live in separate processes. Never assume dataset replication creates **Sentinel endpoint ACL users**. Provision ACLs/certs properly on every instance using your management tooling.

Between Redis data primaries and replicas, verify how ACLs are distributed/persisted across nodes; do not assume a user created on the primary replicates to all replicas like keyspace data.

## 14. Java Jedis: Two Credential Sets and Two TLS Channels

Modern Jedis provides `RedisSentinelClient` to query Sentinel and manage switching to the new primary. Per Redis documentation, starting in **Jedis 7.2.0**, this new API was introduced to supersede `JedisSentinelPool`.

**Core point:** build separate configs for **data nodes** and **Sentinel nodes**.

```java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisClientConfig;
import redis.clients.jedis.RedisSentinelClient;

import java.util.Set;

public final class SecureSentinelClientExample {
    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing environment configuration: " + name);
        }
        return value;
    }

    public static void main(String[] args) {
        // Two credential sets; hostnames must match TLS certificate SANs.
        JedisClientConfig redisConfig =
                DefaultJedisClientConfig.builder()
                        .user("app-redis")
                        .password(required("REDIS_APP_PASSWORD"))
                        .ssl(true)
                        .build();

        JedisClientConfig sentinelConfig =
                DefaultJedisClientConfig.builder()
                        .user("sentinel-discovery")
                        .password(required("REDIS_SENTINEL_DISCOVERY_PASSWORD"))
                        .ssl(true)
                        .build();

        Set<HostAndPort> sentinels = Set.of(
                new HostAndPort("sentinel-s1.internal", 26379),
                new HostAndPort("sentinel-s2.internal", 26379),
                new HostAndPort("sentinel-s3.internal", 26379));

        try (RedisSentinelClient client =
                RedisSentinelClient.builder()
                        .masterName("mymaster")
                        .sentinels(sentinels)
                        .clientConfig(redisConfig)
                        .sentinelClientConfig(sentinelConfig)
                        .build()) {

            String value = client.get("demo:sentinel:health");
            System.out.println("Health key present: " + (value != null));
        }
    }
}
```

In this example:

- `clientConfig(redisConfig)` applies to **Redis primary/data** connections.
- `sentinelClientConfig(sentinelConfig)` applies to **Sentinel/discovery** connections.
- `ssl(true)` enables TLS in compatible Jedis APIs, and **does not** automatically configure custom organization PKI truststores/client certificates.
- The JVM must trust the proper CA, and if the server requires mTLS, the JVM/client config needs a **client certificate/private key**.
- Environment variables are only examples to avoid hardcoding; real deployments need a secret manager/rotation and never log secrets.

### 14.1. Jedis version notes and TLS APIs

Recent Jedis versions support `SslOptions` to configure truststores/keystores and TLS checks; legacy setters like `ssl(true)` may be deprecated depending on version. Therefore:

1. Pick a specific Jedis version and review its Javadocs.
2. Configure **CA trust**, client certificates for mTLS, and full hostname verification.
3. Keep Sentinel and data configs independent; they may share a CA truststore under the same PKI, yet **do not share credentials by default**.
4. Test after failover against the new primary and hostname returned by Sentinel.

**Never copy `ssl(true)` and claim production mTLS is deployed:** if a truststore or client certificate is missing, TLS failures are expected and must be fixed in PKI configuration.

### 14.2. Why use a Sentinel-aware client?

An application merely calling:

```java
// Not Sentinel-aware:
// new Jedis("redis-primary-old.internal", 6379)
```

retains the old endpoint on failover. A Sentinel-aware client queries the current primary address and re-establishes connections after topology changes per its library mechanics.

Even with the right client, failover does not turn every operation into exactly-once. Timeouts during `INCR`, `DECRBY`, or transactions can happen after a write executed; idempotency or reconciliation is still required.

## 15. Java Lettuce/Spring Data: Two Credential Layers

Some Spring applications use Lettuce instead of Jedis. The model is identical:

1. Sentinel addresses and group name `mymaster`.
2. **Sentinel username/password** for discovery.
3. **Redis username/password** for data nodes.
4. SSL/TLS options for **both Sentinel and Redis paths** per library API and version.
5. Read/write policies and post-failover reconnection.

Logical configuration example (pseudo-config, **not an `application.yml` guaranteed to work across every Spring Boot version**):

```text
sentinel:
  master-name: mymaster
  endpoints: sentinel-s1.internal:26379, sentinel-s2.internal:26379
  credentials: sentinel-discovery / <SENTINEL_DISCOVERY_SECRET>
redis:
  credentials: app-redis / <REDIS_APP_SECRET>
tls:
  sentinel: required, verify certificate + hostname
  redis: required, verify certificate + hostname
```

Do not guess Spring property names from pseudo-config and treat it as runnable code. With Spring Data Redis/Lettuce, use `RedisSentinelConfiguration`, supported sentinel username/password properties, and proper SSL client configurations.

### 15.1. How to evaluate readiness properly

An application readiness probe should verify separately:

- Can connect to at least one Sentinel over TLS and auth.
- Can retrieve the master address for `mymaster`.
- Can connect to the **current Redis primary** over TLS with data credentials.
- Succeeds with `PING` or `GET` on an ACL-permitted probe key.
- If SLA requires write readiness, executes a permitted/idempotent test write or designed health mechanism.

A probe running `PING` only on port 26379 does not prove the app can write data after failover.

## 16. Testing with redis-cli and Administrative Commands

Assuming valid CA and client cert/key exist, the following checks target a **test/private-network Redis**.

### 16.1. Log into Sentinel as the discovery user

```bash
redis-cli --tls \
  --cacert /secure/ca-chain.crt \
  --cert /secure/client.crt \
  --key /secure/client.key \
  --user sentinel-discovery --askpass \
  -h sentinel-s1.internal -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

Expectation: returns **two elements—host and port** of the current primary. With hostname announcement enabled, host may be a DNS name instead of an IP; verify real reachability.

### 16.2. Additional discovery commands

```redis
SENTINEL masters
SENTINEL master mymaster
SENTINEL replicas mymaster
SENTINEL sentinels mymaster
```

A scoped discovery user must be granted the commands the application actually uses. If a permission is missing, `NOPERM` is proper ACL behavior; resolve by reviewing actual needs rather than granting blanket admin.

### 16.3. Test denied permissions

In a test environment, the discovery user **must not be permitted** to run:

```redis
SENTINEL failover mymaster
```

The check's goal is seeing Redis deny it with `NOPERM`, **never triggering a failover**. Run negative tests only after confirming the user is restricted, to avoid accidental failovers.

### 16.4. Log into Redis with the data account

After obtaining primary host/port, open a **new Redis connection** using `app-redis` username/password and TLS settings. Never use `sentinel-discovery` to run `GET` on the primary, and never use `redis-sentinel-monitor` for normal app traffic.

### 16.5. Check Sentinel status with an admin account

With proper permissions:

```redis
SENTINEL ckquorum mymaster
SENTINEL master mymaster
SENTINEL replicas mymaster
SENTINEL sentinels mymaster
ROLE
INFO sentinel
```

`SENTINEL ckquorum` checks whether expected Sentinel counts and failover authorization exist; it is **not** a check proving all writes are synced/durable.

## 17. Common Errors and How to Distinguish Them

| Error / symptom | Where can it happen? | Common cause | Verification path |
| --- | --- | --- | --- |
| `NOAUTH Authentication required` | Redis or Sentinel | Client did not send `AUTH` | Username/password config, connection flow |
| `WRONGPASS invalid username-password pair` | Redis or Sentinel | Wrong user, password, or disabled user | Secret version, ACL user state, target endpoint |
| `NOPERM this user has no permissions...` | Redis or Sentinel | Authenticated yet lacks command/key/channel right | `ACL GETUSER`, `ACL LOG`, exact command |
| TLS `handshake_failure` | Both | Untrusted CA, missing client cert, cipher/protocol mismatch | Certificate chain, EKU, TLS version |
| Certificate expired/not yet valid | Both | Expired cert or clock skew | Validity window, clock/NTP |
| Hostname mismatch | Java → Redis/Sentinel, Sentinel → Redis | Announced IP/DNS differs from SAN | Returned hostname, SAN, `announce-hostnames` |
| TCP connect failed | Both | Port/bind/firewall/network policy/NAT | Endpoint, listener, firewall, routing |
| Sentinel cannot see primary | Sentinel → Redis | Wrong `auth-user/auth-pass` or TLS | Redis logs, Sentinel logs, ACL/auth |
| Sentinel sees primary yet cannot promote | Sentinel → Redis/mesh | Missing `+slaveof`/`+role`/`+config|rewrite` or lacking quorum | Failover logs, ACL LOG, `ckquorum` |
| `SENTINEL get-master-addr-by-name` returns `NOPERM` | Java → Sentinel | Discovery user lacks command | ACL on **Sentinel** |
| App finds primary yet `SET` errors | Java → Redis | Wrong Redis credential or data ACL | Redis node ACL, role, TLS |
| TLS mismatch only after failover | Java → promoted primary | Wrong SAN/announce on new replica | Certs on every promotable node |
| Sentinel mesh missing nodes | Sentinel ↔ Sentinel | Wrong mesh secret, port 26379, TLS, or announcement | `SENTINEL sentinels`, `ckquorum`, logs |
| Replica link down | Replica → Primary | Wrong `masteruser/masterauth` or replication TLS | `INFO replication` on both ends |

### 17.1. Why NOAUTH, WRONGPASS, and NOPERM require different fixes

`NOAUTH`: unauthenticated connection. `WRONGPASS`: invalid credentials or disabled user. `NOPERM`: authenticated yet **ACL denied the action**. Never "solve" any of the three by switching to `default` or granting `+@all`.

For instance, if a discovery client needs:

```redis
SENTINEL get-master-addr-by-name mymaster
```

and lacks `+sentinel|get-master-addr-by-name`, it gets `NOPERM`. The fix is adding the **reviewed permission** to Sentinel's ACL, not changing the Redis primary password.

### 17.2. ACL LOG and permission audits

With valid admin privileges:

```redis
ACL LOG 10
ACL GETUSER sentinel-discovery
```

`ACL LOG` helps pinpoint denied commands/keys/channels; `ACL GETUSER` displays user permissions. **Never dump full sensitive configs into public logs**, and do not audit using shared admin accounts across services.

`ACL LOG` only captures ACL issues on **the queried node**. If TLS handshake fails before AUTH/ACL, check TLS logs/networking rather than expecting `ACL LOG` to record it.

### 17.3. Do not infer from PING

A response to:

```redis
PING
```

returning `PONG` only indicates connection/responsiveness at that instant. It **does not prove**:

- The monitor user has `REPLICAOF` rights during failover.
- Sentinels discovered one another or hold quorum.
- Java's discovery user can call `SENTINEL get-master-addr-by-name`.
- The new primary has a valid certificate after promotion.
- Replica replication auth works.

Design **per-flow test suites** instead of one single `PING` test.

## 18. Rotating ACL Passwords Without Disrupting the Mesh

Credential rotation must account for Sentinel holding long-lived connections, auto-reconnecting, and multiple nodes being promotable. Rotation must never mean editing one file and restarting all nodes at once.

### 18.1. The "add — migrate — remove" principle

A safe plan:

1. **Prepare** new secrets, validity windows, permissions, and rollback plan; never store secrets in Git.
2. **Add** the new credential on all target nodes (Redis data nodes or Sentinel endpoints), keeping the old credential during transition.
3. **Switch connecting clients** to the new credential: all Sentinels when changing monitor/mesh users; all Java instances when changing discovery/data users; replicas when changing replication auth.
4. Monitor reconnects, ACL errors, HELLO discovery, and failover health.
5. Once no connection uses the old credential, **revoke** the old user/password and re-verify.

With Redis ACLs supporting multiple passwords per user, policies can use a temporary dual-password phase to avoid abrupt cutovers; follow actual ACL docs and limit overlap duration. An alternative is **versioned users** with a new username, migrating clients incrementally. Never leave old credentials active indefinitely after rotation.

### 18.2. Sentinel → Redis rotation

Targets to synchronize:

- New monitor user on **every data node**.
- `sentinel auth-user mymaster ...`/`auth-pass` on **every Sentinel**.
- Sentinel connections to primary and replicas, both commands and Pub/Sub.
- All nodes eligible to become primary after failover.

If you update the primary first and forget a replica, Sentinel can monitor the primary fine yet lose permission to manage the replica after promotion. **Test failover across role-swap cases**, not just steady state.

### 18.3. Inter-Sentinel rotation

Before removing the old mesh user/secret:

- Ensure every Sentinel received the new `sentinel sentinel-user`/`sentinel-pass` config.
- Verify auth from each Sentinel to peers per plan.
- Inspect peers via `SENTINEL sentinels mymaster` and `SENTINEL ckquorum mymaster`.
- Maintain enough live Sentinels throughout each phase.

Never hand out mesh admin credentials to apps as a temporary workaround, because elevated privilege risk would spread across the application tier.

### 18.4. Application rotation

For `sentinel-discovery` and `app-redis`:

- Both secrets can be rotated **independently**.
- Java libraries must reload credentials or cycle connection pools per design.
- Existing connections may retain prior auth state; testing only already-open connections is insufficient.
- Test post-failover reconnects to confirm **new connections** use the new secret.

A production rollout needs canaries, alerts, an overlap cutoff time, and a designated rollback owner.

## 19. Certificate and CA Trust Rotation

TLS certificates expire. If a promoted Redis replica carries an expired certificate, Java clients enforcing hostname verification will reject connections—the right security behavior, yet an outage operationally.

### 19.1. Certificate rotation plan

| Phase | Tasks |
| --- | --- |
| Prepare | Monitor expiry; issue new certs with accurate DNS/IP SANs and EKU |
| CA overlap | When rotating CAs, deploy trust bundles containing both old and new CAs per policy |
| Deploy | Place new cert/key onto nodes; reload/restart under control per version support |
| Verify | Test TLS to all Sentinel/data nodes using hostnames clients actually use |
| Failover test | Promote a test replica to confirm the new primary's certificate |
| Revoke | Remove old CA/cert once no peer depends on it, keeping a rollback plan |

### 19.2. Operational details

- Certs must carry SANs matching **announced addresses**, not merely the host name at issuance time.
- Java truststores need the proper CA and client keystores need cert/key for mTLS.
- Monitor system clocks/NTP since `notBefore`/`notAfter` depend on time.
- Restrict private key file permissions; never mount keys world-readable.
- When deploying via Kubernetes/secret volumes, verify Redis/JVMs **reload** certificate data per supported behavior; updating a file on disk does not always update active connections automatically.
- Never "fix" errors using trust-all, disabling hostname validation, or widening ACL permissions.

### 19.3. TLS and performance

TLS adds handshake, encryption/decryption, and certificate validation overhead affecting latency/CPU. Still, in systems requiring security, the solution is **proper sizing and connection reuse**, never removing TLS. In particular, opening a fresh Sentinel connection on every Java request wastes TLS handshakes and creates unnecessary discovery load.

## 20. Sentinel Security Test Suite in an Isolated Environment

The tests below assume a test setup with three Sentinels S1/S2/S3, one Redis primary P, and two replicas R1/R2 configured with matching ACL/TLS. Never test forced failovers, ACL edits, or network blocks in production without an approved change plan.

### 20.1. Test A — Valid discovery

**Condition:** `sentinel-discovery` has topology-read permissions only.

From Java or `redis-cli` over TLS:

```redis
SENTINEL get-master-addr-by-name mymaster
```

**Expected:** returns primary host/port; TLS/ACL both succeed; returned hostname connects using matching Redis certificate.

### 20.2. Test B — Discovery cannot orchestrate failover

Using the restricted discovery user **in test Redis**:

```redis
SENTINEL failover mymaster
```

**Expected:** `NOPERM` and zero topology change. Confirm the ACL denies the command before running; if unsure, **do not run it** because it could trigger a real failover.

### 20.3. Test C — Wrong Redis monitor credential

In isolated test Redis, simulate one Sentinel losing valid credentials to connect to P:

```text
S1 -> P: AUTH user/password incorrect
S1 -> P: unable to monitor
```

**Expected:** auth failure logs and degraded monitor status. Never treat S1 answering `PING` on port 26379 as proof Sentinel can coordinate failover.

Restore credentials per procedure and verify P/R1/R2 and peers.

### 20.4. Test D — Missing __sentinel__:hello channel

Remove Pub/Sub permissions for the hello channel on the monitor user **in a test environment**.

**Expected:** ACL error for publish/subscribe, incomplete Sentinel discovery, or peers/topology failing to update. After restoring `&__sentinel__:hello`, observe hello messages and peer discovery recover.

Do not publish or test forged HELLO payloads: the goal is checking permissions, not exploiting internal channels.

### 20.5. Test E — Prevent applications from publishing hello

Create user `app-redis` with GET/SET only on a test namespace, without hello channel access.

**Expected:** permitted data commands work; attempts to publish to `__sentinel__:hello` return **NOPERM**. No special payload needed; test ACL safely and verify results on test Redis.

### 20.6. Test F — TLS missing client certificate

When Redis/Sentinel requires mTLS:

1. Open TLS with trusted CA, **omitting the client cert** from a test client.
2. Reconnect with a valid client cert/key.

**Expected:** first attempt rejected at TLS handshake; second passes TLS and proceeds to ACL checks. These are two distinct authentication layers.

### 20.7. Test G — Hostname mismatch

Test a certificate carrying SAN `DNS:redis-primary.internal` while a client connects via `10.20.0.10` and the cert **lacks an IP SAN**.

**Expected:** a client with full hostname verification rejects the connection; connecting via the valid hostname works. Fix announce/DNS/certs instead of disabling verification.

### 20.8. Test H — Failover and new role

In an authorized test, run the managed failover procedure to promote R1.

Verify:

- S1/S2/S3 keep quorum and communicate over auth/TLS.
- Java discovery receives the new primary address R1.
- Java connects to R1 over TLS using `app-redis` credentials.
- Remaining replicas connect to R1 using `masteruser`/`masterauth` and `tls-replication yes`.
- Sentinels retain monitoring/orchestration rights across all nodes after role swap.

Stopping tests at "Sentinel reports R1 as primary" without testing Java and replication paths leaves post-failover access unverified.

### 20.9. Test I — Phased secret rotation

In test, create a new user/secret, deploy across all endpoints, switch clients, verify reconnects, then revoke the old secret. **Expected:** discovery and quorum remain uninterrupted within thresholds; old secret fails after overlap ends.

### 20.10. Test J — Sentinel loss with remaining quorum

Stop S3 in test. With S1/S2 still connected and meeting quorum/majority, clients discover the primary through remaining Sentinels. If S1/S2 cannot connect due to TLS/credentials, the test must **fail** rather than blaming S3's shutdown alone.

### 20.11. Test result matrix

| Case | ACL | TLS | Discovery | Failover | Expected result |
| --- | --- | --- | --- | --- | --- |
| A: valid discovery | Pass | Pass | Pass | Not triggered | Returns right primary |
| B: restricted user | Denies failover | Pass | Pass | Disallowed | NOPERM |
| C: wrong monitor secret | Fail | TLS may pass | Degraded | Unreliable | Auth alert |
| D: hello channel blocked | Channel fail | Pass | Degraded | At risk | ACL alert |
| E: app publishes hello | Deny | Pass | Unaffected | Unaffected | NOPERM |
| F: missing client cert | Reaches before ACL | Fail | Fail | — | Handshake reject |
| G: wrong SAN | Reaches before ACL | Identity fail | Fail | — | Hostname reject |
| H: failover to R1 | Pass | Pass | Pass | Pass | Java reaches R1 safely |
| I: rotation | Pass after migrate | Pass | Pass | Keeps quorum | Old secret revoked |
| J: lose S3 | Pass | Pass | Pass | Keeps quorum/majority | S1/S2 continue |

Statuses in the table are **expected test outcomes**, not measured live logs.

## 21. Per-Node ACL Checklist

Use this matrix when reviewing multi-instance deployments:

| Node | Redis monitor user | Redis replica user | App data user | Sentinel mesh user | Sentinel discovery user |
| --- | --- | --- | --- | --- | --- |
| Redis P | **Yes** | **Yes** (for replicas connecting in) | **Yes** | No | No |
| Redis R1 | **Yes** | **Yes** (if promoted) | **Yes** | No | No |
| Redis R2 | **Yes** | **Yes** (if promoted) | **Yes** | No | No |
| Sentinel S1 | No | No | No | **Yes** | **Yes** |
| Sentinel S2 | No | No | No | **Yes** | **Yes** |
| Sentinel S3 | No | No | No | **Yes** | **Yes** |

Goal is preventing "configured on primary, forgot replica" or "created discovery user on Redis data node, thought Sentinel has it too."

### 21.1. Inspect servers before rollout

On Redis data nodes:

```redis
ACL GETUSER redis-sentinel-monitor
ACL GETUSER redis-replica
ACL GETUSER app-redis
INFO replication
```

On Sentinel endpoints:

```redis
ACL GETUSER sentinel-mesh-admin
ACL GETUSER sentinel-discovery
SENTINEL master mymaster
SENTINEL ckquorum mymaster
```

Run these via a **dedicated admin account**, keeping sensitive details out of logs. Receiving `NOPERM` on read-only app accounts is expected.

### 21.2. ACL persistence

If ACLs are managed via an **ACL file**, after editing users via runtime `ACL SETUSER`, run the matching save/sync step, such as `ACL SAVE` when `aclfile` is configured. `CONFIG REWRITE` does not replace `ACL SAVE` for standalone ACL files.

Never assume users created via runtime commands automatically survive reboot. Sentinel config-state rewriting and ACL persistence are **two separate mechanisms to verify individually**.

## 22. Practice Exercises

### Exercise 1 — Distinguish two auth-pass settings

Where do `sentinel auth-pass mymaster SECRET_A` and `sentinel sentinel-pass SECRET_B` authenticate?

**Answer:** `SECRET_A` lets Sentinel authenticate to Redis primaries/replicas of `mymaster`; `SECRET_B` lets Sentinel authenticate to **peer Sentinels** in ACL mesh mode.

### Exercise 2 — Discovery user

An app only needs to look up the primary; should it use `sentinel-mesh-admin` with `+@all`?

**Answer:** No. Grant a discovery user scoped to `SENTINEL get-master-addr-by-name` and commands the client genuinely needs.

### Exercise 3 — Replica auth

Replica R fails to connect to primary with `WRONGPASS`. Does fixing `sentinel auth-pass` on Sentinel fix it directly?

**Answer:** No. Inspect `masteruser`/`masterauth` on the replica and the matching ACL user on the primary.

### Exercise 4 — Redis password works yet Java cannot find master

App has valid `app-redis` credentials yet fails connecting to Sentinel with `NOAUTH`. Where is the fault?

**Answer:** The Java → Sentinel path lacks Sentinel discovery credentials or failed to authenticate. Data credentials do not automatically authorize on the Sentinel port.

### Exercise 5 — mTLS

Redis enables `tls-auth-clients yes`; Java has the right password yet lacks a client certificate. Can it send `AUTH` first to bypass it?

**Answer:** No. The TLS handshake must succeed before Redis processes AUTH/ACL commands.

### Exercise 6 — Sentinel outbound TLS

Sentinel configures `tls-port 26379` without `tls-replication yes`. Can you conclude Sentinel already uses TLS to Redis and peers?

**Answer:** No. Redis docs require configuring `tls-replication` for Sentinel's outbound links.

### Exercise 7 — Failover and SAN

R1's certificate has SAN only for `redis-replica-1.internal`, yet Sentinel returns IP `10.20.0.11` when R1 is promoted. How will hostname-verifying Java behave?

**Answer:** Likely reject TLS because the certificate lacks that IP SAN; fix certificates/`announce-hostnames`/DNS.

### Exercise 8 — Hello channel ACL

Why must only the Sentinel monitor account be allowed to publish to `__sentinel__:hello`?

**Answer:** Sentinel reads HELLO payloads to discover topology without independent payload authentication. Broad publish rights allow spoofing discovery info.

### Exercise 9 — Where ACLs live

Does creating `sentinel-discovery` on primary P automatically create that user on S1/S2/S3?

**Answer:** No. Redis data nodes and Sentinel endpoints maintain separate ACLs.

### Exercise 10 — Two Jedis credential sets

In `RedisSentinelClient`, which endpoints use `clientConfig` and `sentinelClientConfig`?

**Answer:** `clientConfig` is for Redis data nodes; `sentinelClientConfig` is for Sentinels.

### Exercise 11 — Password-only Sentinel

Why must Sentinels using legacy `requirepass` usually share the same password?

**Answer:** `requirepass` protects incoming clients and is also used by Sentinel to authenticate to peer Sentinels.

### Exercise 12 — ACL migration

Should you run `ACL SETUSER default off` before peer Sentinels have switched to the new mesh user?

**Answer:** No. It can sever the mesh; create/test new users, switch connections, verify quorum, and only then disable legacy mode.

### Exercise 13 — TLS and networking

A Sentinel listener configures both `port 26379` and `tls-port 26380`. Are all connections guaranteed TLS?

**Answer:** No. `port 26379` still accepts plaintext TCP; TLS-only deployments need `port 0` and matching network policies.

### Exercise 14 — DNS after failover

Why must you inspect the host returned by `SENTINEL get-master-addr-by-name`, not just the initial app hostname?

**Answer:** Clients connect to the **primary returned by Sentinel**; that hostname/IP must resolve and match the new primary's certificate after failover.

### Exercise 15 — ACL LOG

Java authenticated to Sentinel, yet `SENTINEL replicas mymaster` returns `NOPERM`. Where should you check?

**Answer:** ACLs on Sentinel and `ACL LOG`/`ACL GETUSER` for the discovery user. Do not edit Redis primary ACLs to fix this.

### Exercise 16 — Availability

S1/S2/S3 all have proper certs/ACLs, yet Redis data nodes grant the Sentinel monitor user only on P, not on R. What can happen on failover?

**Answer:** Sentinel may fail to monitor/manage the replica fully or fail to coordinate once R becomes primary; provision the monitor user on every node eligible for role changes.

### Exercise 17 — Rotation

When rotating the Sentinel discovery secret, must you also change the Redis replication password?

**Answer:** No. They are separate identities/flows and can rotate independently, provided clients/reconnects receive updated configs.

### Exercise 18 — Source of truth

Sentinel failed over cleanly; are all prior writes guaranteed preserved?

**Answer:** No. Redis replication is primarily asynchronous; transport security, Sentinel quorum, and failover do not equal zero-loss transactions.

## 23. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Securing Redis port 6379 secures Sentinel." | Sentinel `26379` is a separate endpoint |
| "One password for every connection is simplest." | Expands blast radius, hinders least privilege and rotation |
| "`sentinel auth-user` is the client login user for Sentinel." | It is the user Sentinel uses to log into **Redis data nodes** |
| "`sentinel sentinel-user` is the Redis primary user." | It is the inter-Sentinel user |
| "Replicas use Sentinel monitor's password." | Replicas use their own `masteruser/masterauth` |
| "ACL users created on Redis automatically appear on Sentinel." | Separate processes maintain independent ACLs |
| "Granting `allchannels` to apps is harmless." | Opens `__sentinel__:hello` and breaks discovery trust |
| "TLS replaces ACLs." | TLS protects transport/peers; ACLs govern commands/keys/channels |
| "Enabling `tls-port` encrypts every link." | Must verify `port 0`, `tls-replication yes`, and client TLS |
| "Having the right CA removes the need for hostname verification." | A valid CA cert for the wrong endpoint is still dangerous |
| "Whatever IP Sentinel returns, TLS must accept it." | Certs need matching SANs or announcements must be fixed |
| "Checking PING proves failover works." | Must check roles, discovery, quorum, admin perms, and reconnects |
| "Rotate secrets by editing one node and deleting old user immediately." | Causes peer/discovery outages |
| "Updating cert files makes existing connections switch certs." | Depends on Redis/client reload/reconnect and version |
| "Sentinel quorum makes Redis writes synchronous and lossless." | Sentinel coordinates failover; replication stays asynchronous |

## 24. Pre-Deployment Checklist for Secure Sentinel

- [ ] Inventory all Redis data nodes, Sentinel instances, ports, DNS names, and failure domains.
- [ ] Verify Redis/Sentinel versions support required ACL/TLS features.
- [ ] Deploy at least three independent Sentinels for HA topologies where applicable.
- [ ] Separate identities for Sentinel monitor, Sentinel mesh, app discovery, app data, and replica replication.
- [ ] Create `redis-sentinel-monitor` with proper rights on every primary and replica, including promotable nodes.
- [ ] Configure `sentinel auth-user/auth-pass` per **master group** on all Sentinels.
- [ ] Restrict `__sentinel__:hello` solely to Sentinel monitor; audit every other user including `default`.
- [ ] Define and test inter-Sentinel `sentinel sentinel-user/pass` before disabling default user.
- [ ] Provision `sentinel-discovery` with read-only topology rights, denying FAILOVER/RESET/CONFIG/ACL admin.
- [ ] Ensure legacy `requirepass` and ACL mode are never mixed carelessly on the same mesh.
- [ ] If using replica ACLs, verify `masteruser/masterauth` and `+psync +replconf +ping` remain valid post-failover.
- [ ] Restrict network access to Redis/Sentinel ports with firewalls/NetworkPolicies; never expose publicly.
- [ ] Enable TLS on Redis data nodes, Sentinel listeners, and outbound links via `tls-replication yes`.
- [ ] For TLS-only, verify `port 0` and active TLS listeners.
- [ ] For mTLS, ensure every client/peer holds valid cert/key and trusted CA.
- [ ] Certs/SANs match DNS/IPs **actually announced** by Sentinel, including the new primary.
- [ ] Verify `resolve-hostnames`/`announce-hostnames` and client hostname support.
- [ ] Verify NAT/port mappings/`announce-ip`/`announce-port` and bidirectional peer connectivity.
- [ ] Java configures **two separate Jedis client configs** for Sentinel and Redis, with valid truststore/keystore.
- [ ] Test the application after failover, not just against the initial primary.
- [ ] Use a secret manager and phased user/password/cert rotation with rollback plans.
- [ ] Never place passwords/private keys in Git, command-line logs, metrics, or public artifacts.
- [ ] `sentinel.conf` is writable by Sentinel yet protected from unauthorized reads.
- [ ] ACL persistence across files/runtime verified after restarts and failovers.
- [ ] Monitor auth errors, ACL denials, TLS handshake failures, cert expiry, and peer count/quorum.
- [ ] Run negative tests on discovery privileges and hello channel access.
- [ ] Tested TLS/ACL across S1/S2/S3, Sentinel→P/R, and app→promoted primary.
- [ ] Understood TLS/ACL secures connections **without** guaranteeing all writes survive failover.

**Key takeaway:** Redis Sentinel spans **multiple trust boundaries**. `sentinel auth-user/auth-pass` lets Sentinel connect to Redis data nodes; `sentinel sentinel-user/sentinel-pass` lets Sentinels authenticate to each other; applications need **separate Sentinel discovery and Redis data credentials**; replicas need their own replication credentials. TLS must cover **every transport path**, notably `tls-replication yes`, and hostnames/SANs must stay valid **after switching primaries**. Publish access to `__sentinel__:hello` must be locked down strictly. Configuration passes not just when `PING` works, but when **discovery, failover, reconnects, ACLs, TLS, and rotation workflows are all tested**.

## References

- [Redis — High availability with Sentinel: authentication, ACLs, peers, Docker, and hostnames](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis — TLS: ports, certificates, replication, and Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/)
- [Redis — ACL: users, key/channel permissions, persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis — AUTH: username/password on connections](https://redis.io/docs/latest/commands/auth/)
- [Redis — ACL SETUSER: defining users and permissions](https://redis.io/docs/latest/commands/acl-setuser/)
- [Redis — ACL LOG: investigating denied commands/channels](https://redis.io/docs/latest/commands/acl-log/)
- [Redis — SENTINEL get-master-addr-by-name](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/)
- [Redis — SENTINEL ckquorum](https://redis.io/docs/latest/commands/sentinel-ckquorum/)
- [Redis — Jedis Connect: RedisSentinelClient and separate credential config](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Redis — Jedis TLS, truststore, and keystore](https://redis.io/docs/latest/develop/clients/jedis/connect/#connect-to-your-production-redis-with-tls)
- [Jedis — TLS hostname verification when upgrading to v8](https://redis.github.io/jedis/migration-guides/v7-to-v8/)
