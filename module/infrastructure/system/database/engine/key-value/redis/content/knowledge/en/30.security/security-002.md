# Protected Mode, Bind, and Firewalls in Redis

Redis is widely used as a cache, key-value data store, counter, Redis Streams queue, and login session component in Java applications. Redis has low latency, yet that very characteristic makes a Redis instance with misconfigured network ports an easy target for unauthorized access: outsiders can try to read data, delete keys, or alter service state without proper control layers.

A common configuration mistake is seeing `protected-mode yes` and concluding Redis is "safe," while the actual process listens on all interfaces and is exposed more broadly than intended by Docker/Kubernetes or a firewall. The opposite mistake is enabling `bind 127.0.0.1` on a Redis instance serving an application on another machine, causing the Java client to get `Connection refused`; operators then rush to disable protected mode without solving the actual networking issue.

This lesson belongs to the **Security** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Across the learning path covering String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, Java clients, and performance diagnostics, we focus here on three foundational mechanisms:

- **Protected mode:** Redis's default defensive mechanism in certain uncontrolled configuration scenarios.
- **`bind`:** specifies which IP addresses/interfaces Redis listens on.
- **Firewalls and network policies:** decide which sources can reach the Redis port over actual network paths.

The goal is to explain precisely **what each layer protects and does not protect**, design configurations per topology, self-verify from the proper client perspective, distinguish connectivity errors from authentication/TLS errors, and practice on an isolated Docker network.

**Guiding principle:** never expose Redis directly to the Internet. Use **defense in depth**: private network + firewall/allowlist + appropriate bind + least-privilege Redis ACL + TLS when transit data protection is needed + controlled monitoring and operations.

## 1. Why must Redis be protected starting at the network layer?

A Redis instance used for a learning platform may hold:

- Course profile cache, configurations, or personal data.
- Sessions, login states, and token revocation keys.
- View counters, queue states, and incomplete job data.
- Lua scripts/Redis Functions permitted to perform multiple update operations.
- Replication, Sentinel, or Redis Cluster metadata tied to infrastructure.

If an unauthorized client can still **connect to the Redis port**, an attacker already has an interaction point with the service. If authentication/authorization is weak or missing, risk increases substantially.

A minimal analysis:

| Asset | What needs protection | Consequences of exposure/wrong privileges |
| --- | --- | --- |
| Key/value cache | Appropriate confidentiality and integrity | Data leakage, incorrect data modification |
| Session/token metadata | Access rights and lifecycle | Session hijacking, bypassing business controls |
| Streams/queues | Integrity and availability | Lost/duplicated work, processing disruption |
| Redis primary | Write serving capability | Data alteration, key deletion, downtime |
| Replica/Sentinel/Cluster | Topology and failover mechanism | Loss of availability, connecting to wrong node |
| ACL/TLS secrets | Authentication credentials | Persistent unauthorized access |

**Securing Redis is not just setting a password.** Unnecessary connection paths must be blocked *before* a client reaches the command or authentication step.

## 2. Three layers that do not replace one another

```mermaid
flowchart LR
    A["Java client / connection source"] --> B{"Firewall, security group, NetworkPolicy"}
    B -->|"Network path allowed"| C{"Does Redis listen on IP:port via bind?"}
    B -->|"Blocked"| X["Timeout / network denied"]
    C -->|"Yes"| D{"Protected mode / TLS / ACL"}
    C -->|"No"| Y["No matching listener"]
    D -->|"Valid"| E["Redis command"]
    D -->|"Rejected"| Z["DENIED / NOAUTH / WRONGPASS / TLS error"]
```

| Layer | Where applied | Question answered | Does not solve |
| --- | --- | --- | --- |
| **Firewall/SG/NetworkPolicy** | Host, cloud, container/orchestrator, router | Which sources may reach Redis? | Which commands Redis ACL permits |
| **`bind`** | Redis process | Which local addresses does Redis listen on? | Client authentication or data encryption |
| **Protected mode** | Redis server | Should insecure connections be rejected in certain default configs? | Replacing firewall, TLS, or full ACLs |
| **ACL** | Redis command/identity layer | Who may run which command on which key/channel? | Preventing packets from untrusted networks reaching listener |
| **TLS** | Transport channel | Encrypts and verifies channel per configuration | Choosing which subnets may connect |

Each layer has a boundary of responsibility. If the firewall blocks incoming paths, Redis does not have to process requests from that source; if the network allows connections, ACL and TLS become the next inspection layers.

## 3. How does protected mode work?

Redis provides the configuration option:

```conf
protected-mode yes
```

**Protected mode is not a general-purpose firewall.** On common Redis OSS versions, when protected mode is enabled and Redis runs in a state **without specific `bind` addresses declared** and the **default user requires no password**, Redis has a mechanism to reject connections from non-loopback addresses. This is a warning/safeguard layer for cases where an operator starts Redis without secure configuration.

**Exact activation details depend on the version and auth/ACL configuration.** Do not infer full behavior solely from a single `protected-mode yes` line; check Redis documentation for the deployed version, bound addresses, default user status, ACLs, and test from the actual client network.

### The most common misunderstanding

A configuration:

```conf
protected-mode yes
bind 0.0.0.0
```

**does not mean** Redis allows clients only from localhost. `bind 0.0.0.0` explicitly declares that Redis listens on all IPv4 addresses of the container/host; protected mode must not be treated as an IP access filter when the administrator explicitly specified listening that way. **Firewalls, ACLs, TLS, and network scoping** are needed to protect the listener.

Adding:

```conf
protected-mode no
```

actively disables a safeguard layer. **Do not do this just to fix a Java connection error**, especially when Redis may be reachable from untrusted networks.

### Why is protected mode insufficient?

- Does not replace an allowlist of permitted source IPs.
- Does not replace user/password/ACL for command control.
- Does not encrypt traffic or ensure the client connects to the right server.
- Is unaware of where Docker/Kubernetes/cloud publishes ports.
- Does not replace version monitoring, patching, logging, and backups.

**Proper operation:** keep `protected-mode yes` per appropriate policy, while **intentionally** declaring listeners and network/authentication controls.

## 4. bind: which IP/interface does Redis listen on?

`bind` controls the **local destination** addresses on which Redis opens a listening socket:

```conf
bind 127.0.0.1
```

This means Redis listens on the IPv4 loopback of the **same host/container running Redis**. A Java application on another machine cannot connect using the host's private IP if Redis only binds to loopback.

Configuration patterns:

| `bind` | Practical meaning | Assessment |
| --- | --- | --- |
| `bind 127.0.0.1` | Listen only on IPv4 loopback | Suitable when Redis and client share a network namespace |
| `bind 127.0.0.1 ::1` | Listen on IPv4 and IPv6 loopback if supported | Suitable for local-only; verify IPv6 |
| `bind 127.0.0.1 10.10.1.20` | Listen on loopback and one private IPv4 present on host | Suitable for controlled private-network servers |
| `bind 10.10.1.20` | Listen only on that private IP | Ensure address exists at startup |
| `bind 0.0.0.0` | Listen on all available **IPv4** addresses | Use only with proper network firewall/ACL/TLS |
| `bind ::` | Listen on IPv6 wildcard if configured/supported | Must also assess IPv6 reachability |

**`0.0.0.0` is not an address for a Java client to connect to.** It is a listener-side wildcard. Java must use a real, routable IP address or DNS name, such as `redis-cache.internal:6379`.

### You cannot arbitrarily bind an IP belonging to another host

If the Redis host does not own `10.10.1.20`, Redis may fail to open the listener under this configuration. Check actual addresses on the host/network namespace; Docker containers typically do **not** have the Docker host's IP inside the container.

### A note on configuration changes

`bind` is a listener configuration; plan restarts/redeploys as supported by Redis and your platform. **Do not assume running `CONFIG SET bind ...` in production will always be accepted or guaranteed to swap listeners immediately.** Check startup config, actual socket state, and verify from the client after changes.

## 5. Whose loopback is loopback?

This is the biggest source of confusion in Docker/Kubernetes:

```text
Host machine A:
  127.0.0.1 -> Host A

Redis container:
  127.0.0.1 -> the Redis container itself

Java container:
  127.0.0.1 -> the Java container itself

Kubernetes Pod:
  containers in the same Pod typically share a network namespace;
  127.0.0.1 inside the same Pod can reach each other.
```

If Redis and Java are in **two different containers** on a Docker bridge network, Java using `127.0.0.1:6379` points to the **Java container**, not the Redis container.

If Redis inside a container only sets `bind 127.0.0.1`, a peer container connecting to the Redis container's IP/hostname will be refused because Redis does not listen on that IP. **Publishing `-p 6379:6379` does not automatically change the address Redis binds to inside the container.**

### Self-check from two directions

1. **Inside the Redis container:** run `redis-cli -h 127.0.0.1 -p 6379 PING`.
2. **From Java's actual network namespace:** test DNS, TCP/TLS, and Redis AUTH per policy.

A successful `PING` from `docker exec` **does not prove** a Java container or another VM can connect.

## 6. Firewalls: filtering access sources to the right Redis port

Redis defaults commonly to TCP **6379**, though the port can be changed via config or TLS. For hosts/cloud, network policies should follow these principles:

1. **Default-deny inbound** to Redis from untrusted sources.
2. Allow only **subnets/hosts/service identities** that genuinely must communicate with Redis.
3. Open only the required **ports and protocols**.
4. Never open Redis to `0.0.0.0/0` or `::/0` just for a "quick test."
5. Check host firewalls, cloud security groups/firewalls, routing, Docker port publishing, IPv4/IPv6, and NetworkPolicies if applicable.
6. Maintain a process to record and review access exceptions.

### Policy example

| Source | Destination | Port | Decision |
| --- | --- | --- | --- |
| Java backend private subnet | Redis primary/private IP | TCP 6379 or TLS port | **Allow** conditionally |
| Registered Redis replica | Redis primary | Appropriate replication/Redis port | **Allow** |
| Deployed Sentinel | Redis data nodes and Sentinel peers | TCP 6379/26379 per topology | **Allow** conditionally |
| Internet users | Redis private endpoint | Any Redis port | **Deny** |
| Admin workstation via VPN/bastion | Redis management endpoint | Per operational procedure | **Allow** short-term/restricted |

**"Private IP" does not automatically mean safe.** A private subnet may contain workloads unauthorized to read/write Redis. Restrict by service identity, source security group, or smallest appropriate IP/subnet.

## 7. Linux firewall example: understand before applying

On a Linux host with UFW, to allow **only** an application subnet to the Redis port (illustrative example `10.20.10.0/24`):

```bash
sudo ufw status verbose
sudo ufw allow from 10.20.10.0/24 to any port 6379 proto tcp
sudo ufw status numbered
```

**These are firewall-modifying commands — do not run them on production just while reading this article.** They add an allow rule; **they do not automatically set default-deny or remove existing broad allow rules**. If the firewall previously allowed all sources to 6379, adding a narrow rule **does not fix** that exposure.

A production design must verify:

- Default inbound policy and rule precedence/overlaps.
- SSH/VPN/bastion: avoid locking out administrative access when enabling/changing the firewall.
- Required SSH, health check, replication, and monitoring ports.
- Corresponding IPv6 rules, not just IPv4.
- Cloud firewalls and packet traversal order through container bridges.
- Change windows, rollback plans, and verification via tests from both allowed and blocked sources.

Do not blindly run `ufw enable` or set deny-all on a remote host serving users without ensuring admin session recovery/rollback.

### Cloud firewall / security group

For example, Redis's security group allows inbound TCP on the Redis port only from the **Java backend's security group**, instead of a broad CIDR. For setups with replicas, Sentinel, or Cluster, add dedicated internal rules among the corresponding nodes. Cloud SGs do not replace Redis ACL/TLS.

## 8. Protecting IPv4 and IPv6 in parallel

Locking down TCP 6379 on IPv4 **is not enough** if the host has a global IPv6 address and Redis listens on the IPv6 wildcard.

Check on a Linux host in an authorized environment:

```bash
ss -ltnp
```

Look for:

```text
127.0.0.1:6379   -> IPv4 loopback
10.10.1.20:6379  -> IPv4 private interface
0.0.0.0:6379     -> IPv4 wildcard
[::1]:6379       -> IPv6 loopback
[::]:6379        -> IPv6 wildcard
```

This is an **illustrative output format**. On Linux, how IPv6 sockets interact with IPv4-mapped addresses depends on OS options/settings; verify actual connectivity rather than guessing solely from `[::]:6379`.

**Implication:** verify firewalls/SGs for both IPv4 and IPv6, DNS A/AAAA records, actual interfaces, and how Redis binds.

## 9. ACL: who may use Redis after connecting?

Even when the firewall allows only the Java backend, internal containers or services can still be compromised. Redis 6+ provides **ACL users** to restrict commands and keys/channels per application.

An **explanatory configuration example**:

```conf
# redis.conf, path values are examples only
protected-mode yes
bind 127.0.0.1 10.10.1.20
port 6379
aclfile /etc/redis/users.acl
```

Inside an ACL file managed by an appropriate secrets mechanism:

```text
user default off
user appcache on >REPLACE_WITH_LONG_RANDOM_SECRET ~edu:cache:* +ping +get +mget +set +del
```

**Do not deploy the literal password `REPLACE_WITH_LONG_RANDOM_SECRET`.** Generate a dedicated strong secret, store it outside the repository, restrict file read permissions, rotate periodically, and never log it to telemetry. The ACL syntax above illustrates a user restricted to the `edu:cache:*` prefix with specific commands. Actual permissions must be verified against the Redis version's commands, data types, and application command paths.

### Do not abuse the default user

If every service uses an account with full privileges, one compromised backend can impact every key and Redis admin function. Prefer **a dedicated user per service/role**, restricting:

- Command categories or the exact list of actually needed commands.
- Key patterns permitted for reading and writing (on Redis ACLs supporting read/write selectors/patterns).
- Pub/Sub channels if used by the application.
- Redis administration: separate admin privileges, never embedded in application credentials.

For a Java cache-reading app, never grant commands that alter config, wipe entire databases, or administer the cluster.

### ACL does not replace a firewall

ACL enforces protection after the socket/TLS handshake reaches Redis. It **does not reduce** total connections from untrusted sources like a true firewall. Nor does it encrypt payloads transmitted over the network.

## 10. TLS: securing the transport path

When data traverses networks between multiple machines, consider **TLS** to protect channel confidentiality and integrity. Redis OSS supports TLS on builds configured appropriately.

Reference example:

```conf
# Certificate paths are examples only, not pre-existing files.
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/redis.crt
tls-key-file /etc/redis/tls/redis.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
protected-mode yes
```

`port 0` disables the **non-TLS** TCP listener in this configuration; `tls-port` opens a TLS listener when Redis supports it and valid certificates/secrets are present. Depending on topology, replicas, Sentinel, Cluster clients, and the cluster bus may need corresponding TLS options.

**Do not use `tls-auth-clients yes` without a plan to issue client certificates**, as clients without certificates will fail to connect. Conversely, disabling client certificate authentication must be evaluated against security requirements and ACL strategy.

CLI example with TLS:

```bash
redis-cli --tls --cacert /path/to/ca.crt -h redis.internal -p 6379 PING
```

Depending on mTLS configuration, the client also needs `--cert` and `--key`. Never disable certificate verification just to connect. Alongside TLS, **Redis ACLs must still be properly scoped**.

## 11. Docker: bind inside a container vs. host port publishing

A Docker network containing Redis and Java typically has two layers:

```mermaid
flowchart LR
    I["Internet / external machine"] --> H{"Docker host published ports?"}
    H -->|"Yes -p"| D["Redis container IP:6379"]
    J["Java container on same network"] --> D
    D --> B{"Redis bind / TLS / ACL"}
    H -->|"Not published"| X["No host-published listener via that path"]
```

### Two commands with different meanings

```bash
# Host publishes TCP 6379 on all host interfaces: RISKY.
docker run -p 6379:6379 ...

# Host publishes only on host IPv4 loopback:
docker run -p 127.0.0.1:6379:6379 ...
```

This is **illustrative syntax, not complete Docker commands**; do not paste lines with `...` into a terminal. The first may expose access from networks reaching the Docker host if not blocked by a firewall. The second restricts host publishing to host loopback in typical deployments, though behavior must be checked **against the Docker version and networking configuration**: some older versions/configs had exceptions for loopback-published ports. **Do not treat `127.0.0.1:6379:6379` as an absolute substitute for a firewall.**

### An easy principle to follow

If Java and Redis run on the **same Docker network**, there is usually **no need to publish Redis to the Docker host**. Java can use the Redis service/container name and internal port, while Redis must bind an address capable of receiving connections on that network, and network/ACL must be controlled.

**Specifying `bind 0.0.0.0` inside a container does not create host port publishing**, though it allows Redis to listen on the container's interfaces. Other containers on the same network can act as connection sources; hence network membership, auth/TLS, and privileges must be restricted.

## 12. Docker Compose and network isolation

One defensive approach is placing Redis in a **private backend network** without declaring `ports` for the Redis service:

```yaml
services:
  redis:
    image: redis:7.4
    command: ["redis-server", "/usr/local/etc/redis/redis.conf"]
    volumes:
      - ./redis.conf:/usr/local/etc/redis/redis.conf:ro
    networks:
      - backend
    # No ports: 6379:6379

  application:
    image: your-java-app:example
    networks:
      - backend
      - frontend

networks:
  backend:
    internal: true
  frontend: {}
```

This is an **illustrative Compose blueprint**, not runnable verbatim without complete `redis.conf`, application, secrets, and network policies. `internal: true` restricts inbound/outbound connectivity per Docker network semantics, but **is not a per-container ACL mechanism within the same backend network**.

Therefore, ensure:

1. Untrusted containers are not allowed onto the backend network.
2. Redis ports are not published without an approved requirement.
3. Inside the Redis container, choose `bind` appropriate for the network namespace.
4. Protect Redis with ACL/TLS where needed, not solely by network name.
5. Verify from an **authorized** container and an **unauthorized** source.

## 13. Kubernetes: Service is not a firewall

In Kubernetes, Redis often sits behind a `ClusterIP` `Service`. An internal Service address **does not inherently** restrict all pods in the cluster; reachability depends on the CNI and **NetworkPolicy**.

Policy template **illustrating the principle only**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: redis-allow-backend
  namespace: learning
spec:
  podSelector:
    matchLabels:
      app: redis
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: backend
      ports:
        - protocol: TCP
          port: 6379
```

In a namespace with default-deny or interacting NetworkPolicies, evaluate the **union of allow rules**: NetworkPolicy generally adds permitted flows rather than acting as ordered deny rules like some traditional firewalls. Another policy might permit a broader source. The CNI must support enforcement for NetworkPolicy to take effect.

### Operational notes

- Choose namespace/podSelector matching the exact workload; an overly broad shared label can grant unintended access.
- If client and Redis are in different namespaces, configure `namespaceSelector`/`podSelector` carefully.
- Replicas, Sentinel, monitoring, and Cluster bus need separate policies per topology.
- Do not create `Service type: LoadBalancer` or `NodePort` for Redis without explicit need, security controls, and testing.
- Redis `bind 127.0.0.1` inside a Pod typically **will not serve** connections via a Service ClusterIP from another Pod.
- If Redis and Java are in the same Pod and actually share a network namespace, loopback may fit; assess the security boundary and lifecycle of that pattern.

## 14. Redis replication, Sentinel, and Cluster require more network paths

Not every Redis topology uses only one port:

| Component | Communication path | Common port | What must be restricted |
| --- | --- | --- | --- |
| Java client → Redis data node | GET/SET and commands | TCP 6379 or TLS port | Only authorized clients/roles |
| Replica → primary | Replication | Primary's Redis data port | Only relevant replicas |
| Sentinel ↔ Redis data | Monitoring, discovery/reconfiguration | Redis data port | Only authorized Sentinels |
| Sentinel ↔ Sentinel | Coordination/HELLO | TCP 26379 default for Sentinel | Only Sentinel peers and clients needing discovery |
| Redis Cluster node ↔ node | Cluster bus/gossip/failover | Usually data port + 10000, e.g., 16379 | Only Cluster nodes |
| Cluster client → primary/replica | Routing to the right node | Each node's Redis data port | Client must route to advertised endpoints |

**Do not expose the cluster bus or Sentinel port to the Internet.** For the cluster bus, the actual port can be configured via its corresponding parameter; **do not assume 16379 if the data port or `cluster-port` has changed**.

### Redis Cluster and advertised addresses

A Redis Cluster client may receive `MOVED`/`ASK` and node addresses from topology. Even if the client connects to an entry node initially, the IPs/ports advertised by the Cluster must be **reachable from Java** and permitted by firewalls. If an advertised IP is an unroutable container IP, errors may only surface when a key hashes to a slot owned by another node.

### Sentinel discovery

A Java client using Sentinel may query `SENTINEL GET-MASTER-ADDR-BY-NAME` and then connect to the returned primary. ACLs/firewalls must permit both **Java → Sentinel** and **Java → actual Redis primary**. Sentinel returning the right address does not guarantee firewalls pass sockets to the primary.

## 15. Java client: authentication is not just setting host and port

A standalone Redis application example using Jedis (demonstrating connectivity only, **excluding concrete secrets**):

```java
import redis.clients.jedis.Jedis;

public class RedisConnectivityProbe {
    public static void main(String[] args) {
        // This address must point to an authorized Redis endpoint.
        // Example only applies when Redis and JVM share the host/network namespace.
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            System.out.println(jedis.ping());
        }
    }
}
```

The example above suits only **loopback Redis in a lab or already-permitted environment**. Production must use appropriate SDK configuration providing **ACL username/password**, TLS/truststore/certificates, timeouts, connection pooling, and verified host DNS. Constructor syntax and TLS setup vary across Jedis, Lettuce, and Spring Data Redis versions.

### Conceptual configuration, containing no secrets

```text
redis.endpoint=redis-cache.internal
redis.port=6379
redis.username=appcache
redis.password=<LOAD_FROM_SECRET_MANAGER>
redis.tls.enabled=true
redis.connect-timeout=...
redis.command-timeout=...
```

These are **illustrative property names**, not standard keys across all Java frameworks. Never hardcode passwords in source code, command lines, Docker images, application logs, or repositories.

### Different outcomes to classify

| Outcome | Common problem layer | Investigation step |
| --- | --- | --- |
| `Connection refused` | Redis not listening on that IP/port, container/service down | `bind`, `ss`, service/pod status |
| `Connection timed out` | Network path, firewall drop, route, policy | SG, UFW, NetworkPolicy, route |
| `DENIED Redis is running in protected mode` | Protected mode rejects source | Configure bind/auth/network; do not blindly disable |
| `NOAUTH Authentication required` | Connected to Redis without authenticating | ACL user/password from secret manager |
| `WRONGPASS` | Invalid credentials or disabled user | ACL/config/rotation, do not log secret |
| `NOPERM` | User authenticated but lacks command/key permission | ACL rules, proper functional least privilege |
| TLS handshake/cert error | Wrong protocol, CA, cert/SNI/hostname | TLS config and trust chain |
| `READONLY` on write | Writing to a replica instead of primary | Sentinel/Cluster routing/role |

**Never implement "if error, retry as admin user"** in an application. Fix the role, route, or ACL following least privilege.

## 16. Inspecting running Redis configuration

On a Redis instance authorized for administration, read commands:

```redis
PING
CONFIG GET bind
CONFIG GET protected-mode
CONFIG GET port
CONFIG GET tls-port
ACL WHOAMI
INFO server
INFO clients
INFO replication
```

**Some CONFIG/ACL commands may be restricted by ACL**; that is a security feature, not a sign Redis is broken. Never grant admin permissions to an application user just so a dashboard can read config.

### CONFIG and the config file do not always match

`CONFIG GET` shows the runtime state reported by a supporting server; the `redis.conf` used at startup may differ if settings were changed at runtime or passed via command line/entrypoint. When diagnosing, determine:

1. Which config file did Redis actually read at startup?
2. Do command-line arguments or environment/config operators override it?
3. What does runtime `CONFIG GET` report?
4. Which interfaces are real sockets listening on?
5. Which paths do network/security groups/port publishing allow?
6. Was Redis restarted after file edits?

**Never read only `redis.conf` and assert the running system uses that exact configuration.**

## 17. Verifying from three perspectives: server, allowed client, blocked source

An evidence-based verification workflow:

```mermaid
flowchart TD
    A["Read redis.conf + runtime CONFIG GET"] --> B["Check real listeners on host/container"]
    B --> C["Test from client on proper source network"]
    C --> D{"Connection + AUTH/TLS OK?"}
    D -->|"Yes"| E["Test commands per least-privilege ACL"]
    D -->|"No"| F["Cross-check bind/route/firewall/DNS/TLS"]
    E --> G["Test from unauthorized source"]
    G --> H{"Source blocked?"}
    H -->|"Yes"| I["Record evidence/pass"]
    H -->|"No"| J["BLOCKER: network surface too broad"]
```

### At the server

On a Linux host, inspect listeners:

```bash
ss -ltnp
```

If running Docker, check publish settings **on the exact container**, and test Redis from its network namespace. In Kubernetes, check Service endpoints, Pod IPs, and NetworkPolicies.

### At an authorized Java client

Verify:

- DNS returns the appropriate endpoint.
- TCP/TLS handshake succeeds.
- ACL user authenticates successfully.
- `PING`/`GET` or permitted commands execute.
- **Disallowed** commands actually fail with `NOPERM` (only on lab/test accounts).

### From an unauthorized source

Verify connections are blocked/unroutable per policy. **Do not scan third-party networks**, and do not use attack tools or broad port scanners outside authorized scope. Test only lab IPs/ports or endpoints you manage with authorization.

## 18. Docker Lab: Redis listening only on loopback despite sharing a Docker network

This lab demonstrates precisely that **`bind` differs from firewall/network**. Use only **two lab container types** on an `--internal` Docker network, publishing no Redis ports to the host. Do not use Redis instances holding critical data.

### Step A — Create a dedicated internal network for the lab

```bash
docker pull redis:7.4
docker network create --internal redis-security-bind-lab-net
```

`--internal` restricts external inbound/outbound connectivity per Docker network semantics; it **does not grant ACLs** between containers on the same network. Use a dedicated Docker engine/network for the lab; do not attach unrelated workloads.

### Step B — Start Redis bound only to loopback

```bash
docker run --name redis-security-loopback-lab --rm \
  --network redis-security-bind-lab-net \
  -d redis:7.4 redis-server \
  --bind 127.0.0.1 --protected-mode yes \
  --appendonly no --save ""

docker exec redis-security-loopback-lab redis-cli -h 127.0.0.1 PING
```

**Expected:** Redis CLI running **inside the Redis container itself** returns `PONG`. This command **does not prove** another container can connect; it only reaches the listener via the Redis container's loopback.

### Step C — Try from another container on the same network

```bash
docker run --rm --network redis-security-bind-lab-net \
  redis:7.4 redis-cli -h redis-security-loopback-lab -p 6379 PING
```

**Expected result:** connection fails, typically because there is no listener on the Redis container's private IP. Different DNS/network setups may return different error messages. The goal is **testing from another client's perspective**, not inspecting secret contents.

**Explanation:** Redis has `bind 127.0.0.1` **inside the Redis container**, so another client container cannot reach the Redis container's loopback via Docker hostname alone.

### Step D — Read Redis runtime configuration

```bash
docker exec redis-security-loopback-lab redis-cli CONFIG GET bind
docker exec redis-security-loopback-lab redis-cli CONFIG GET protected-mode
docker exec redis-security-loopback-lab redis-cli CONFIG GET port
docker exec redis-security-loopback-lab redis-cli ACL WHOAMI
```

Expect `bind` showing the loopback address and `protected-mode` as `yes`. **Do not infer from protected mode that it was the sole reason the other client container was blocked**: in this lab, having no listener on the container IP already explains it.

### Step E — Do not "fix" by disabling protected mode

The following command **must not be executed** in this lab:

```text
CONFIG SET protected-mode no
```

Because Redis still binds only to loopback, disabling protected mode **does not turn 127.0.0.1 into a listener on the Docker interface**. This illustrates why changing the wrong security layer both fails to fix the root cause and builds dangerous operational habits.

### Step F — Clean up exact lab resources

```bash
docker stop redis-security-loopback-lab
docker network rm redis-security-bind-lab-net
```

The container was created with `--rm` and no mounted volumes, so lab data is discarded upon stop. **Stop/remove only the exact container and network you created.** Never run `FLUSHALL`/`FLUSHDB` or alter shared Redis configs.

## 19. What conditions must a secure remote Redis config meet?

If a Java backend on another machine **needs** to connect to Redis over a private network, configuration must change deliberately:

```conf
# redis.conf: illustrative dedicated config for a private network
bind 127.0.0.1 10.20.1.10
protected-mode yes
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/redis.crt
tls-key-file /etc/redis/tls/redis.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
aclfile /etc/redis/users.acl
```

**This is a conceptual template**, not a deployment-ready config: ensure `10.20.1.10` is an actual IP of the Redis host; TLS build/certificates/CA and client mTLS are prepared; the ACL file contains strong secrets; firewalls permit only necessary source services; and the application connects to the proper certificate hostname. **Never swap in IPs/ports and push to production** without checking admin paths, health checks, and failover.

### Proper reasoning workflow

```text
Requirement: Java from subnet 10.20.10.0/24 must connect to Redis.

Step 1: Does Redis actually have private IP 10.20.1.10?
Step 2: Are bind and TLS listener active on that IP?
Step 3: Does the firewall/SG ONLY allow approved sources to the port?
Step 4: Does Java's ACL user have only the commands/keys needed?
Step 5: Does Java have valid DNS, truststore/client certificate, and timeouts?
Step 6: Test both allowed and denied sources, then record results.
```

Never use `bind 0.0.0.0` + no ACL + open public port just because "it's a dev environment." To test from a personal machine, use a controlled VPN/bastion/tunnel with appropriate scope.

## 20. Common configuration errors

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| `redis-cli` inside container returns PONG but Java container is refused | Redis binds only loopback inside container | `CONFIG GET bind`, listener on container IP |
| Redis protected mode reports DENIED | Config fails Redis default protection criteria | Bind/auth/ACL and connection source |
| `protected-mode yes` yet outsiders still connect | Bind/network exposes listener; protected mode is not an IP firewall | SG/UFW/Docker publish, ACL/TLS |
| Narrow UFW rule added yet port stays public | Broad allow rule already exists, or Docker/cloud routing bypasses | Full effective policy and all firewall layers |
| Java times out, Redis logs no auth error | Packets do not reach Redis or are dropped | Route, security group, NetworkPolicy |
| `NOAUTH` or `WRONGPASS` | Wrong/missing credentials | Secret manager, ACL config/rotation |
| `NOPERM` for `GET` | User auth succeeded but lacks privileges | ACL key patterns and command permissions |
| TLS handshake fail | Plain TCP client hitting TLS port or CA/cert mismatch | TLS port, truststore, mTLS |
| Java connects to node A yet Redis Cluster redirects fail | Node advertises unroutable IP, missing port/data-node firewall | `CLUSTER SHARDS`, `MOVED`/`ASK`, network |
| Sentinel returns primary yet Java cannot write | Java cannot route to data endpoint or primary changed | Sentinel discovery, ACL/TLS, role |
| Binding to private IP prevents Redis from starting | Host/container does not own that IP | Interfaces/IPs in network namespace |
| Host has public IPv6, policy blocks only IPv4 | IPv6 listener and v6 firewall unchecked | `ss`, IPv6 SG/UFW, DNS AAAA |
| Docker `-p 127.0.0.1` yet external tool accesses it | Engine/networking/version or another route | Check Docker version, firewall, test externally |
| NetworkPolicy has no effect | CNI not enforcing or another policy allows broadly | CNI, effective policies, label selectors |
| Redis OOMs/disconnects despite proper ACL | Access permissions do not solve capacity/DoS | RAM, maxmemory, clients, rate limits |

**Do not lump every error under "Redis firewall."** TCP refusals, TLS failures, missing auth, missing ACL permissions, and `READONLY` errors occur at distinct layers.

## 21. Operational observability and detecting unintended network exposure

A Redis security dashboard should monitor **listener configuration and connectivity**, not just traffic metrics:

| Signal | Source | Action on anomaly |
| --- | --- | --- |
| Listener IP/port changed | OS `ss`, config management | Compare allowlist, change logs |
| New Docker published ports | Container/orchestration config | Identify who approved |
| Cloud SG broadened | Audit log/IaC drift | Review source CIDR/SG |
| Kubernetes Service/NetworkPolicy drift | IaC, K8s audit | Test from allow/deny pods |
| ACL auth failures | Appropriate Redis logs/metrics | Investigate credential misuse |
| `connected_clients` spikes | `INFO clients` | Inspect sources, pools, and abuse |
| Unusual network input/output | `INFO stats` and OS | Identify client and command mix |
| TLS errors/certs near expiry | Logs, cert monitor | Rotate certs per schedule |
| Sentinel/Cluster route errors | Client logs, topology | Verify advertised IPs and firewall |

Depending on Redis version, ACL observations like `ACL LOG` can investigate auth/authorization failures, but **this is a sensitive admin command**; permissions, retention, and log viewing must follow policy.

### Labeling evidence sources

Example:

```text
timestamp, environment, redis-node-id, role, listener-ip,
port, source-service, expected-policy, observed-result
```

Never log passwords, private keys, tokens, or raw Redis payloads into unprotected monitoring tools.

## 22. Runbook when unintended Redis accessibility is discovered

When an unexpected Redis listener or host port exposure is found:

1. **Confirm scope:** which endpoint, which IPv4/IPv6 IP, which port, and which environment.
2. **Do not run destructive write/delete queries on production.** Use authorized connectivity/read-only checks and network evidence.
3. **Restrict inbound paths at the network layer** per incident/change procedure, avoiding cutting legitimate admin/replication paths.
4. **Inspect ACL/TLS:** are there passwordless users, overly broad permissions, or invalid certificates?
5. **Review change history:** Docker publish, Compose, Kubernetes Service, Security Group, IaC diff, startup args.
6. **Investigate signs of unauthorized access** in logs/ACL logs/network telemetry, preserving evidence.
7. **Rotate credentials** and lock down privileges if secrets may have leaked, following a zero-surprise-outage procedure.
8. **Re-verify from allow and deny sources**, covering IPv4/IPv6 and real Java clients.
9. **Restore monitoring, backups, and verify data** if integrity compromise is evidenced.
10. **Write post-mortem:** root cause, responsibility boundaries, regression tests to prevent recurrence.

If Redis holds critical data, an exposure is not "fixed" merely by closing the port. Assess signs of unauthorized reads/writes, data integrity, credentials, and recovery options.

## 23. Pre-production security configuration checklist

1. **No public Redis ports** unless an extremely specific, securely designed and approved exception exists.
2. Verify `bind` matches **actual host/container addresses**, not a hostname in another namespace.
3. Keep `protected-mode yes` as baseline and understand its triggers, **never relying on it instead of a firewall**.
4. Firewall/SG permits only necessary sources; verify both IPv4, IPv6, and effective rules.
5. Dedicated Redis ACL user per service, **`default` user** appropriately restricted/disabled, least-privilege command/key rights.
6. Secrets generated randomly, stored in protected secret manager/files, rotated; never hardcoded in repos.
7. TLS and certificate/hostname verification enabled when threat model requires; mTLS per policy.
8. Docker Redis service omits `ports` unless host publishing is needed; separate networks.
9. Kubernetes uses proper Service/NetworkPolicy/IaC, verifying CNI and effective policies.
10. For replication, Sentinel, or Cluster, open **exactly** the internal paths needed by the topology.
11. Node addresses announced by Redis Cluster/Sentinel are **routable from Java**, not exposed beyond approved boundaries.
12. Test connectivity from both legitimate clients and blocked sources; a single internal PONG is insufficient.
13. Diagnose `NOAUTH`/`NOPERM`/TLS errors individually, never fixing them by disabling security controls.
14. Use Redis/OS logs, metrics, audits, and alerts to detect policy drift and anomalous access.
15. Maintain a firewall rollback plan so admin/replication paths are not accidentally severed.
16. Do not use Redis to store unnecessary secrets; apply data classification, TTL, and encryption properly.
17. Maintain backup/restore, patching, dependency testing, and incident response; firewalls do not replace these mechanisms.

## 24. Self-check questions

1. How does Redis protected mode differ from a network firewall?
2. Why is `protected-mode yes` insufficient once Redis is configured to listen on all IPv4 interfaces?
3. What does `bind 127.0.0.1` mean when Redis runs in a different Docker container from the Java container?
4. Why does Docker `-p 6379:6379` not make a loopback-bound Redis listen on the container interface?
5. Is `0.0.0.0` an IP address for a Java client to connect to?
6. When `bind 10.20.1.10` prevents Redis from starting, what condition should be checked?
7. Why can blocking only IPv4 6379 still leave Redis exposed on IPv6?
8. Does a narrow UFW allow rule protect Redis if a `0.0.0.0/0` allow rule still remains?
9. Does Redis in a private subnet still need ACLs? Why?
10. How does ACL restriction of commands/keys differ from firewall restriction of source IPs?
11. Does a Redis password encrypt command contents transmitted over the network?
12. What does having both `port 0` and `tls-port 6379` mean?
13. Why can enabling `tls-auth-clients yes` break a Java client not yet configured for mTLS?
14. In Docker, what is the difference between `networks` and `ports`?
15. Why does a Kubernetes `ClusterIP` Service not mean only one backend pod can connect to Redis?
16. Under what conditions can a NetworkPolicy be ineffective or broadened?
17. With Redis Sentinel, which types of endpoints must Java connect to in order to write after failover?
18. How does a Redis Cluster's cluster bus port typically differ from its data port?
19. Why can a Java Cluster client connect to the entry node yet fail on keys in another shard?
20. Distinguish `Connection refused`, `timeout`, `DENIED protected mode`, `NOAUTH`, `NOPERM`, and TLS certificate errors.
21. If `redis-cli PING` succeeds inside the Redis container, what must be done to prove the Java container can actually connect?
22. Why must `CONFIG SET protected-mode no` not be used as the first troubleshooting step?
23. When suspecting Redis was exposed to the Internet, what consequences must be assessed besides closing the port?
24. What allow/deny tests would you design for Redis in a private network?

**Key takeaways:** `protected-mode` is a **default safety guard for certain uncontrolled Redis configurations**, `bind` decides which local interfaces Redis listens on, and **firewalls/SGs/NetworkPolicies** decide which network sources can reach it. **No single layer replaces ACL or TLS.** A Redis instance with only `bind 127.0.0.1` in Docker cannot be reached by other client containers over the Docker network; conversely, Redis with `bind 0.0.0.0` and published ports can expose a wide attack surface if network rules are wrong. To deploy securely, configure per topology, apply least privilege, encrypt where needed, and **verify from the perspectives of server, permitted client, and blocked source**. Modify security settings only with a test and rollback plan.

### Official references

- [Redis security — protected mode, network security, ACL, and TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/).
- [Redis configuration — redis.conf and configuration options](https://redis.io/docs/latest/operate/oss_and_stack/management/config/).
- [Redis ACL — user authorization and command/key patterns](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).
- [Redis TLS — configuring secure channels](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/).
- [Redis replication — primary/replica connection paths](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [Redis Sentinel — discovery and failover](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis Cluster specification — node addressing and cluster bus](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- [Docker networking — bridge networks and published ports](https://docs.docker.com/engine/network/).
- [Kubernetes NetworkPolicy — filtering pod traffic](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
