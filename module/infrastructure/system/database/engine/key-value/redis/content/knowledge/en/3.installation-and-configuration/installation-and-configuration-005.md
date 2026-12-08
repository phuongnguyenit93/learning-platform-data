# Listening Address, Service Port, and Protected Mode in Redis

> **Chapter:** Installation and Configuration  
> **Scope:** Redis Open Source running on a personal machine, Linux server, container, or private network; `bind`, `port`, and `protected-mode` settings and their relationship with firewalls, authentication, TLS, and Redis clients. Redis Cloud / managed service deployments have different interfaces and configuration permissions.

Redis is a key–value data store commonly used by applications for caching, session storage, leaderboards, queues, and fast-access data. For a Java application or another service to reach Redis, Redis must first **listen on the right IP address and port**, the network path must be open, and the connection must pass protection mechanisms. Misconfigured networking can prevent applications from connecting; overly broad configuration can expose Redis data and administrative commands unexpectedly.

By the end of this lesson, you will be able to:

- Distinguish **Redis listening address**, **client connection address**, and **service port**.
- Configure Redis to accept connections only locally or from a selected private network.
- Explain when protected mode activates and why it does not replace firewalls and authentication.
- Interpret `CONFIG GET`, `PING`, socket state, and error messages to isolate connectivity issues.
- Recognize the impact of containers, IPv4/IPv6, Redis Cluster, and TLS on connection addresses and ports.

## 1. Three Layers to Distinguish

A Redis TCP connection involves three related but distinct aspects:

| Concept | What Does It Control? | Examples |
| --- | --- | --- |
| **Listening address** (`bind`) | Which IP address(es) on the **machine running Redis** Redis creates TCP sockets on | `127.0.0.1`, `10.20.0.15` |
| **Listening port** (`port`) | Which TCP port number Redis listens on for plain TCP client connections | `6379`, `6380` |
| **Protected mode** (`protected-mode`) | Default safeguard restricting external queries when Redis has an insecure configuration | `yes` or `no` |

For example, a Redis process running on a machine with private IP `10.20.0.15` and configuration:

```conf
bind 127.0.0.1 10.20.0.15
port 6379
protected-mode yes
```

can create sockets at **127.0.0.1:6379** and **10.20.0.15:6379** if those addresses exist and the port is free. Clients on the same machine can connect using `127.0.0.1:6379`; clients on an authorized private network can connect using `10.20.0.15:6379` if networking and downstream security layers permit.

**`bind` accepts addresses belonging to the server, not a list of allowed client IPs.** To permit only an application at `10.20.0.30` to connect, use a firewall, security group, network policy, or appropriate network access control. Do not write `bind 10.20.0.30` on Redis server `10.20.0.15`, because the server does not own that address.

### 1.1. Path of a Connection

```mermaid
flowchart TD
    A[Application / redis-cli] --> B{DNS and network route to server?}
    B -->|No| F1[Unroutable or timeout]
    B -->|Yes| C{Redis has a listening socket on IP:port?}
    C -->|No| F2[Connection refused or timeout if packet filtered]
    C -->|Yes| D{Firewall / security group permits?}
    D -->|No| F3[Connection timeout / blocked]
    D -->|Yes| E{TLS requirement properly configured?}
    E -->|No| F4[TLS handshake / protocol error]
    E -->|Yes| G{Protected mode allows the query?}
    G -->|No| F5[DENIED protected mode]
    G -->|Yes| H{Authentication and ACL valid?}
    H -->|No| F6[NOAUTH / WRONGPASS / NOPERM]
    H -->|Yes| I[Redis processes command]
```

This diagram is a **layered diagnostic model**, not an assertion of the exact internal execution order across Redis, TLS, and the OS. The key point is: seeing an open port does not mean Redis commands are permitted.

## 2. `bind`: Which Address Does Redis Listen On?

Addresses in `bind` determine which network interfaces Redis attempts to create sockets on. Common values:

| Address | Meaning | Scenario |
| --- | --- | --- |
| `127.0.0.1` | IPv4 loopback, reachable from the same network namespace as the Redis process | Local development, Redis and application on the same host |
| `::1` | IPv6 loopback | Client connects over IPv6 on the same host |
| `10.20.0.15` | A private IP belonging to a network interface of the server | Services needing to reach Redis over a private network |
| `0.0.0.0` | All IPv4 addresses available to the process | Only when truly needing to listen on all interfaces and access is restricted at the network layer |
| `::` | Corresponding all-IPv6 addresses | Must verify IPv6 access policy as well |

Example allowing access only over IPv4 loopback:

```conf
bind 127.0.0.1
port 6379
protected-mode yes
```

Example when applications on a private network need to reach Redis:

```conf
bind 127.0.0.1 10.20.0.15
port 6379
protected-mode yes
```

Use `10.20.0.15` only when **the machine running Redis actually owns that IP**. On a host with two interfaces, binding to one address limits the socket to that specific interface; if the host's IP changes, the configuration may need updating. In some Redis versions, sample configs use `bind 127.0.0.1 -::1`, where the `-` marks an optional IPv6 address: Redis can still start if the optional address is unavailable. Before using this syntax, verify the sample config of the exact version you are running.

**Do not assume removing the `bind` line means listening only locally.** Without a `bind` constraint, Redis may listen on multiple interfaces; protected mode may still block external queries under certain conditions. The actual set of sockets must be verified from the running process and OS tools.

### 2.1. Whose Local Is `localhost`?

`127.0.0.1` in a Java application points to **the machine or network namespace where Java is running**:

- If Redis and the application run directly on the same host, `127.0.0.1` is usually appropriate.
- If Java runs in its own container while Redis runs on the host or another container, Java's `127.0.0.1` does **not** point to Redis outside that container.
- If Java and Redis are different Pods in Kubernetes, clients typically connect via the Service DNS and Service port; Redis must listen on the appropriate interface inside the Pod.
- If Redis binds only to `127.0.0.1` **inside its own container**, publishing the port on the host does not necessarily allow other containers to reach that process.

Do not infer addresses from hostnames alone. Identify which container/host/Pod runs Redis, which interface has the IP, which address is routable from the client, and which network policies apply.

## 3. `port`: Redis's TCP Port

By default, Redis Open Source typically uses port **6379** for unencrypted TCP client connections (unless changed by configuration or deployment service). You can pick another port, for example:

```conf
bind 127.0.0.1
port 6380
protected-mode yes
```

A client connecting to `127.0.0.1:6379` will not automatically find a server moved to `6380`. When changing the port, update the endpoint in `redis-cli`, Java application settings, health checks, firewalls, and container port publishing.

In the Redis configuration file:

```conf
port 0
```

disables the **non-TLS** TCP port. This does not necessarily disable all Redis connections: Redis can still serve over a Unix socket or a TLS port if configured accordingly. Setting `port 0` is useful in TLS-only or Unix-socket-only deployments, but verify administrative access paths before applying it.

### 3.1. Distinguishing Redis, TLS, Sentinel, and Cluster Ports

| Connection Type | Typical Port | Notes |
| --- | --- | --- |
| Regular Redis client TCP | `6379` | Can be changed via `port` |
| Redis client TLS | Configured via `tls-port` | Not all Redis builds/configs have TLS enabled by default; TLS requires certificates and build support |
| Redis Sentinel | `26379` | Default port of the Sentinel process, not the client port of a Redis data node |
| Redis Cluster bus | Usually client port + `10000` (e.g., `16379`) | Used for internal cluster node communication; configurable depending on version |

When deploying Redis Cluster, opening only the client port may not suffice for nodes to exchange state. Conversely, **do not expose the cluster bus or Sentinel to the Internet** just because the application connects on port 6379. Design for each traffic type and network boundary.

### 3.2. Why Changing the Port Is Not a Security Mechanism

Moving from `6379` to another port can prevent service conflicts and satisfy operational conventions. It does not authenticate clients, encrypt data, or restrict source addresses. Network scanners can still find open ports. Protection must rely on listening scope, network policies, ACLs, and TLS where appropriate.

## 4. `protected-mode`: Purpose and Activation Conditions

Redis has included **protected mode** since Redis 3.2, with the common setting:

```conf
protected-mode yes
```

Its goal is to reduce the risk of a Redis server running with an unprotected default configuration being accessed from other machines. Per Redis documentation, the typical trigger for blocking mode is **no `bind` restricting interfaces**, **the `default` user having no password**, and **protected mode enabled**. Under those conditions, Redis only processes queries from loopback addresses (`127.0.0.1` or `::1`); clients from other machines receive `DENIED Redis is running in protected mode...` and are disconnected.

This is a **last-resort safeguard for default configurations**, not an allowlist of addresses, does not encrypt traffic, and does not replace authentication. If you explicitly configure Redis to bind to broad network interfaces or configure authentication, protected mode's restriction behavior changes. Therefore, **keeping `protected-mode yes` does not guarantee that a Redis instance bound to a public address is safe**.

### 4.1. Scenario Table to Remember

| Scenario | Typical Behavior | Operational Conclusion |
| --- | --- | --- |
| `bind 127.0.0.1`, `port 6379` | Socket accepts only IPv4 loopback connections | Suitable when accessed only on the same host |
| No bind restriction, protected mode on, `default` user passwordless | Redis may accept external TCP connections but return `DENIED` to queries | Tighten configuration; do not treat `DENIED` as a deployment strategy |
| `bind` to private/public IP and `protected-mode yes` | Redis may serve non-loopback clients depending on config and ACL | Must protect with firewall, authentication, and appropriate TLS |
| `protected-mode no` and broad listening without auth | High risk of unauthorized access and command execution | Dangerous configuration; never use where untrusted network paths exist |
| ACL/password enabled but client omits/sends wrong credentials | Receives `NOAUTH` or `WRONGPASS` | Verify identity and ACL permissions; do not relax network controls |

Easy point of confusion: **`DENIED`, `NOAUTH`, and `Connection refused` are three different errors.** They happen at different layers, so the fixes are different too.

### 4.2. Protected Mode Is Not an Authentication Mechanism

Before ACLs are configured, Redis defaults to having a `default` user that allows passwordless access. In Redis 6 and later, ACLs allow defining users, passwords, and read/write permissions over command groups or key patterns. `requirepass` still exists for compatibility as a way to set a password for the `default` user; with multiple services, per-user ACLs make applying least privilege easier.

Illustrative example in a **securely managed ACL file**:

```text
user default off
user app on >REPLACE_WITH_UNIQUE_RANDOM_PASSWORD ~app:* +@read +@write -@dangerous +ping
```

This sample rule is only a starting point: verify the exact command set used by the application, connection handshake commands, key/channel permissions, client behavior, and secret storage policy. Lines like `>...` in an ACL file contain plaintext passwords; never commit real passwords to a repository or print them in logs. ACLs also do **not** encrypt packets on the wire: over networks that are not fully trusted, use TLS.

### 4.3. Configuration Actions That Can Introduce Risk

Online guides sometimes suggest disabling protected mode to "fix" the `DENIED` error:

```conf
# Risky choice example, NOT recommended for network-accessible environments:
protected-mode no
```

That setting removes a safety check. If external clients cannot connect, trace the cause layer by layer: bind address, network path, firewall, TLS, and authentication. **Never automatically disable protected mode or bind `0.0.0.0` on machines reachable from public networks.**

## 5. Two Sample Configurations by Use Case

### 5.1. Local Development Environment

When both Redis and the application run on the same machine, you can create a dedicated `redis.conf` with:

```conf
# Redis accepts TCP only on IPv4 loopback.
bind 127.0.0.1
port 6379
protected-mode yes
```

Start Redis with that configuration file, e.g., on a system with `redis-server`:

```bash
redis-server /path-to/redis.conf
```

And test from the same host:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
```

When connection and authentication are permitted, Redis returns `PONG`. This setup is suitable for testing Strings, Hashes, Sets, Sorted Sets, Streams, TTL, or Java programs running on the same host.

If the system already has a Redis instance serving users, **do not launch a second process on the same port**. Use an isolated test instance on another port as practiced earlier.

### 5.2. Application Accessing Redis from Another Machine on a Private Network

Suppose:

```text
Redis server:  10.20.0.15
Java service:  10.20.0.30
Network:       private network / VLAN / VPC
TCP Port:      6379
```

Illustrative Redis configuration:

```conf
bind 127.0.0.1 10.20.0.15
port 6379
protected-mode yes

# Must create and manage an ACL file with appropriate users/passwords/permissions.
aclfile /etc/redis/users.acl
```

Conditions required for this configuration to be operationally sound:

1. The Redis server owns IP `10.20.0.15`; configuration files and any certificates belong to the right host/instance.
2. Firewall/security groups on Redis permit **only trusted application IPs or subnets** to reach TCP `6379`; block other sources.
3. The ACL file exists, has restricted read permissions, and defines an active user with the permissions the application needs. Only enable `aclfile` when ready to provide a valid file.
4. If traffic traverses an environment requiring encryption in transit, use Redis TLS or an appropriately managed encrypted channel rather than sending passwords or sensitive data over plain TCP.
5. Redis includes other operational safeguards such as memory limits, persistence, backups, monitoring, and operator access controls per system requirements.

On the Java machine, the client endpoint is `10.20.0.15:6379`, **not** `127.0.0.1:6379`. With ACLs enabled, the client must supply the exact user/password. Never hardcode real users/passwords in shared configuration examples; use a secret manager or properly controlled environment variables matching your infrastructure.

### 5.3. When TLS Is Required

Redis supports TLS in appropriately built/configured distributions. Related directives typically include `tls-port`, `tls-cert-file`, `tls-key-file`, `tls-ca-cert-file`, and `tls-auth-clients`. You can disable the unencrypted TCP port with `port 0` once a TLS endpoint is properly set up:

```conf
bind 10.20.0.15
port 0
tls-port 6380
tls-cert-file /etc/redis/tls/server.crt
tls-key-file /etc/redis/tls/server.key
tls-ca-cert-file /etc/redis/tls/ca.crt
protected-mode yes
```

This is a **parameter skeleton**, not a complete production configuration: you still need to decide between client-certificate authentication or ACLs, configure `tls-auth-clients`, provision/rotate certificates, protect private key permissions, verify certificate hostnames, set network policies, and verify Redis client TLS support. Notably, `port 0` prevents plain TCP clients from connecting on the old port.

## 6. Observing the Effective Configuration

Reading `redis.conf` tells you what the deployer **intended**. However, Redis may have been started with a different file, overridden on the command line, or modified at runtime. Always check the actual values on the process being diagnosed.

### 6.1. Checking with `redis-cli`

From an allowed host using an account with configuration-read privileges:

```redis
CONFIG GET bind
CONFIG GET port
CONFIG GET protected-mode
CONFIG GET tls-port
```

`CONFIG GET` commands read the values Redis is currently using; if ACLs restrict administrative commands, use an operator account with appropriate permissions. Avoid dumping sensitive information from full configs or ACLs into public logs or tickets. Do not use `CONFIG SET` to casually alter network settings: some parameters only take effect at startup or require a planned restart alongside updates to clients, firewalls, and health checks. Even a successful runtime change is not guaranteed to persist across restarts if configuration sources are not synchronized.

### 6.2. Checking Sockets from the OS

On Linux, you can use:

```bash
ss -lntp | grep 6379
```

Example output might be:

```text
LISTEN 0 511 127.0.0.1:6379 0.0.0.0:*
```

This indicates the process is listening on IPv4 loopback. If you see `0.0.0.0:6379` or `[::]:6379`, inspect further because the socket can accept connections across broader interfaces. **A LISTEN state alone does not prove firewalls, protected mode, or ACLs allow queries.**

On Windows PowerShell, one way to check listeners is:

```powershell
Get-NetTCPConnection -LocalPort 6379 -State Listen
```

With Docker or Kubernetes, inspect both the listener **inside the container/Pod** and external port forwarding or Service configuration. `docker ps` shows port mappings but does not replace checking the actual bind inside the Redis process.

### 6.3. Active Connectivity Checks

From the Redis host (local):

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
```

From an application host on the private network (if the server permits and TLS is not required):

```bash
redis-cli -h 10.20.0.15 -p 6379 PING
```

If Redis requires ACL/password authentication, specify the username and enter the password securely, e.g., with a `redis-cli` version supporting `--askpass`:

```bash
redis-cli -h 10.20.0.15 -p 6379 --user app --askpass PING
```

In a TLS environment, add the appropriate TLS flags and CA/certificates, and connect to the configured TLS port. Writing passwords directly on the command line with `--pass` or `-a` risks exposing them via shell history and process lists, so avoid that in routine operational procedures.

## 7. Diagnosing Issues by Received Error Message

| Symptom | Common Possibilities | Priority Checks |
| --- | --- | --- |
| `Connection refused` / `ECONNREFUSED` | No process listening on IP:port, Redis not running, wrong bind, or TCP actively rejected | Client address/port, `ss` or `Get-NetTCPConnection`, Redis process |
| `Connection timed out` | Server unreachable, firewall/security group dropping packets, wrong route, NAT, or network policy | Routing, DNS, IP, security group/firewall, port mapping |
| `DENIED Redis is running in protected mode` | Query blocked by protected mode when connecting from outside loopback | `bind`, `protected-mode`, `default` user status; design secure access controls |
| `NOAUTH Authentication required` | Server requires auth, client did not authenticate | User/password, ACL setup, and client config |
| `WRONGPASS` / `NOPERM` | Wrong credentials or authenticated but lacking permissions | ACL user, command/key permissions, secret in use |
| TLS handshake/protocol error | Client and server disagree on TLS mode or cert/CA mismatch | `port`, `tls-port`, TLS flags, CA, certificates, hostname |
| Local connection works, remote container/host fails | Misunderstanding `localhost`, loopback bind, NAT, port publish, network namespace | Endpoint from client's perspective and actual Redis sockets |
| Redis already running, `Address already in use` on second start | Another process already occupies that IP:port | Identify socket owner before changing ports or stopping a service |

Suppose a developer runs `redis-cli -h 10.20.0.15 -p 6379 PING` and receives `DENIED`. The TCP connection already reached Redis: focus on protected mode and proper access configuration. Conversely, if `Connection refused` is returned, do not change passwords or disable protected mode yet, because the problem lies at the listener or TCP layer.

### 7.1. When `redis-cli PING` Differs from Java Results

If `redis-cli` run on the server returns `PONG` while Jedis/Lettuce inside a container times out, the two clients **do not share the same network starting point**. A valid check must run from the exact environment where the application runs, using the same hostname, port, TLS, and auth identity.

Jedis example when Redis and the Java app run on the same host and Redis does not yet require ACLs:

```java
import redis.clients.jedis.JedisPooled;

public class RedisConnectivityCheck {
    public static void main(String[] args) {
        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            System.out.println(redis.ping()); // PONG if connection succeeds
        }
    }
}
```

This is a minimal example to illustrate `host`/`port`. In real systems, configure timeouts, TLS, ACLs, and pooling per environment via secure configuration/secrets instead of hardcoding sensitive info. For Redis Cluster, clients must be able to resolve and reach the node addresses advertised by the cluster, not just the first seed endpoint.

## 8. Impact of Docker, Kubernetes, and NAT

A common topology:

```text
Laptop/Host (127.0.0.1:6379)
        |
        | Host port mapping or port-forward
        v
Container/Pod (internal IP:6379)
        |
        v
Redis process bound inside the container/Pod network namespace
```

You must distinguish **three configuration places**:

1. Redis `bind`/`port`: the process's socket inside the container/Pod.
2. Port mapping or Service: traffic routing from the host/network to the container/Pod.
3. Firewall/network policy: which clients are allowed through that route.

If Redis binds only to `127.0.0.1` inside a container, it typically will not accept packets addressed to the container's internal IP from another network namespace. If Redis binds to `0.0.0.0` inside the container, the socket opens on multiple container interfaces; then **host port binding, Docker/Kubernetes network policies, and ACLs** decide who has an access path. Do not infer Redis is safe simply because a container "runs locally" on a laptop: default publish flags may expose the host port more broadly than intended.

In Kubernetes, a Service can use `ClusterIP`, `NodePort`, or `LoadBalancer`; changing Service type changes the access surface even without touching the Redis configuration file. For internal workloads, prefer internal endpoints and appropriate network policies. Redis Cluster or Sentinel also require separate consideration of inter-node ports.

## 9. Hands-On Lab: Inspecting Listeners on a Dedicated Redis Instance

Objective: confirm `bind 127.0.0.1` and `port 6380`, inspect runtime settings, and distinguish listener binding from query authorization. Practice on an **isolated** Redis instance dedicated to learning; never modify or restart production Redis.

Create `redis-network-lab.conf` in a test directory you manage:

```conf
bind 127.0.0.1
port 6380
protected-mode yes
daemonize no

# No need to write data to disk for this lab.
save ""
appendonly no
```

Open the first terminal:

```bash
redis-server ./redis-network-lab.conf
```

If `6380` is already in use, pick an unused port and update the file/commands below consistently. Open a second terminal on the same machine:

```bash
redis-cli -h 127.0.0.1 -p 6380 PING
redis-cli -h 127.0.0.1 -p 6380 CONFIG GET bind
redis-cli -h 127.0.0.1 -p 6380 CONFIG GET port
redis-cli -h 127.0.0.1 -p 6380 CONFIG GET protected-mode
```

Expected results include `PONG`, address `127.0.0.1`, port `6380`, and `protected-mode` = `yes`. Inspect the OS listener; on Linux:

```bash
ss -lntp | grep 6380
```

Answer these questions yourself:

1. Why can a client on another machine not reach `127.0.0.1:6380` on the Redis machine, even though the service is running?
2. If you change the port in `redis-network-lab.conf` to `6381` but forget to update `redis-cli`, which error is likely to appear?
3. Why is `protected-mode yes` still kept enabled when already bound to loopback? Does it replace a firewall/ACL if you later add a private interface?
4. If the Java application runs in another container, where does `127.0.0.1:6380` in Java point?
5. If `bind` is changed to a private IP and a client receives `NOAUTH`, which stage succeeded compared to `Connection refused`?

At the end of the lab, stop **only the test Redis process** from the first terminal using the normal interrupt shortcut (e.g., `Ctrl+C`). Never run `FLUSHALL` or `SHUTDOWN` against an unverified endpoint, nor stop a Redis instance serving a real application.

## 10. Deployment and Pre-Exposure Verification Checklist

A consistent rollout workflow prevents hastily opening ports after seeing a timeout:

| Step | Action | Verification Criteria |
| --- | --- | --- |
| 1. Identify clients | Document which apps need to connect, from which host/Pod/subnet | List of trusted sources exists |
| 2. Choose endpoint | Determine Redis host IP, `bind`, and `port` | Socket only on needed interfaces |
| 3. Restrict network | Configure firewall/security group/network policy | Untrusted sources cannot reach the port |
| 4. Authenticate | Configure least-privilege ACLs; store passwords in secret store | Valid clients can run only needed commands/keys |
| 5. Protect transit | Set up TLS/secure channel if traffic needs encryption | Client verifies server and completes handshake |
| 6. Apply config | Controlled startup/restart per environment | Redis runs with expected configuration and port |
| 7. Verify both sides | Test from a valid client and an unauthorized location | Allowed sources succeed, unauthorized blocked, auth enforced |
| 8. Monitor | Track connection errors, client counts, logs, and Redis metrics | Detect behavioral changes post-deployment |

Note: Redis can use a non-TLS port (`port`), a TLS port (`tls-port`), and a Unix socket with separate settings. When configuring persistence, replication, Sentinel, or clustering, account for endpoints and connection permissions between components too, while keeping the core principle: **open only genuinely necessary access paths and verify from the client's perspective**.

## 11. Self-Assessment Questions

**Question 1.** How do `bind 127.0.0.1` and `bind 0.0.0.0` differ? Which fits a Redis instance used solely by one Java process on the same host?

**Question 2.** A Redis server has IP `10.20.0.15`, and a Java application has IP `10.20.0.30`. For the two machines to communicate, whose address should `bind` use? What must be done so only trusted clients can access it?

**Question 3.** A client receives `DENIED Redis is running in protected mode`. How does this message differ from `Connection refused` and `NOAUTH`?

**Question 4.** Can you change Redis to port `6380` to protect data instead of using ACLs/TLS? Why or why not?

**Question 5.** In Docker, why does publishing `6379:6379` not automatically make a Redis instance bound to loopback inside the container reachable as an endpoint for other containers? Which configuration layers should you check?

**Question 6.** When configuring `port 0` alongside `tls-port 6380`, how do clients typically connect? What needs to be prepared before applying this?

**Answer hints:** (1) IPv4 loopback vs. all IPv4 interfaces; local uses `127.0.0.1`. (2) The **server's** IP, plus firewall/ACLs and appropriate TLS. (3) Protected mode refuses to process queries, TCP is not open/reachable, and client is unauthenticated. (4) No, changing the port neither authenticates nor encrypts. (5) Network namespace, Redis listener, port mapping/Service, and network policy are separate layers. (6) TLS connection on port 6380, requiring TLS-capable Redis, valid certificates, client verification, and a configuration rollout plan.

## References

- [Redis Security — network security, protected mode, authentication, and TLS](https://redis.io/docs/latest/management/security/)
- [Redis Configuration — `redis.conf` file, startup parameters, and runtime configuration](https://redis.io/docs/latest/management/config/)
- [Redis ACL — users and access permissions](https://redis.io/docs/latest/management/security/acl/)
- [Redis `CONFIG GET`](https://redis.io/docs/latest/commands/config-get/)
- [Redis `CONFIG SET`](https://redis.io/docs/latest/commands/config-set/)
- [Redis: `DENIED` error due to protected mode](https://redis.io/docs/latest/develop/reference/errors/common/denied/)

The configuration examples use Redis Open Source based on general principles; exact syntax, defaults, edit permissions, and supported protocols may vary by Redis version, distribution, and managed Redis service. When deploying, cross-check the actual version and verify connectivity from the real application environment.
