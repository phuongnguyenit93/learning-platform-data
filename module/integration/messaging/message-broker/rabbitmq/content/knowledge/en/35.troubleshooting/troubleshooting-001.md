# Connection Refused: Distinguishing DNS, TCP, Port, and Broker Not Ready

> **Chapter:** Troubleshooting  
> **Scope:** RabbitMQ used with Java/Spring AMQP over AMQP 0-9-1 (typically on TCP port 5672/5671), running on VMs, containers, Kubernetes, or behind a load balancer. This lesson focuses on connection errors before and during the AMQP handshake, while distinguishing **a successful connection** from a cluster/queue **being ready to serve business traffic**.
>
> **Safety rules:** Run probing commands from **the exact environment experiencing the error**, prefer read-only checks, never print passwords/URIs containing secrets, and do not restart or reset an entire cluster just because of a "connection refused" message. Example commands and paths must be verified against your actual OS, RabbitMQ version, and client library.

## 1. Opening Scenario: Same Word "Refused," Three Different Incidents

A development team has three applications:

- `order-api` using Spring `RabbitTemplate` to send `orders.created`.
- `order-worker` using `@RabbitListener` to read `orders.created.q`.
- An administrative application accessing the Management UI.

The operations team receives three logs around the same time:

```text
A. java.net.ConnectException: Connection refused
   target = rabbitmq.internal:5672

B. java.net.UnknownHostException: rabbitmq.internal

C. ACCESS_REFUSED - Login was refused using authentication mechanism PLAIN
   target = rabbitmq.internal:5672
```

Although users might call all three "RabbitMQ refused the connection," these are **three different incident layers**:

| Symptom | First Layer to Check | Hypothesis |
| --- | --- | --- |
| `UnknownHostException` | DNS/name resolution | Wrong name, DNS not responding, search domain/split DNS |
| `ConnectException: Connection refused` | TCP connect | Reached an IP, but the port has no listener or is actively rejected |
| `ACCESS_REFUSED` on login | AMQP authentication/authorization | TCP is connected; broker rejected credentials/virtual host per message |
| `SocketTimeoutException: connect timed out` | TCP network path | SYN received no timely reply, dropped, or endpoint/path issue |
| `SSLHandshakeException` | TLS | Invalid CA/SAN/cipher/protocol/mTLS/certificate |
| `AMQP handshake timeout` | AMQP handshake, proxy, or stuck broker | TCP may be open, but the peer did not complete the protocol |
| `connection.close` after running | AMQP session, broker/client policy | Check close reason, heartbeat, channel/connection limits |

**First lesson:** do not change passwords to fix `ECONNREFUSED`, do not change ports to fix DNS `NXDOMAIN`, and do not treat a `TCP connect success` as proof that messages are being routed/committed.

### Learning Objectives

After this lesson, learners can:

1. Identify the failure point in the chain DNS → TCP → TLS → AMQP authentication → vhost/queue.
2. Distinguish `ECONNREFUSED`, DNS failure, timeout, TLS handshake error, and `ACCESS_REFUSED`.
3. Choose the right RabbitMQ port, plaintext/TLS protocol, and actual endpoint.
4. Inspect listeners, process readiness, startup logs, Erlang runtime, and cluster state.
5. Diagnose Kubernetes Service/Endpoints, Docker port publishing, LB/Ingress, firewall, and DNS TTL.
6. Use `nslookup`/`getent`/`nc`/`openssl`, PowerShell, and RabbitMQ diagnostics without mutating data.
7. Analyze causes in Java client and Spring AMQP while avoiding retry storms.
8. Distinguish a broker with an open AMQP listener from an available quorum queue/consumer.
9. Write a runbook with ordered steps, stop conditions, recovery criteria, and business SLO evidence.
10. Reproduce typical errors in a lab environment without injecting faults arbitrarily into production.

## 2. Multi-Layer Model: Find the Earliest Failure Point

```mermaid
flowchart TB
    APP[Java / Spring AMQP application] --> DNS{Resolve hostname}
    DNS -->|Failed| DERR[DNS: NXDOMAIN / SERVFAIL / timeout]
    DNS -->|A / AAAA addresses| TCP{TCP SYN to IP:port}
    TCP -->|RST / active reject| REF[Connection refused]
    TCP -->|No timely response| TIME[Connect timed out]
    TCP -->|Connected| TLS{TLS required?}
    TLS -->|Yes, handshake fails| SSL[TLS cert / protocol / SNI error]
    TLS -->|Complete or plaintext| AMQP{AMQP 0-9-1 handshake}
    AMQP -->|Auth / vhost fails| AUTH[ACCESS_REFUSED / NOT_ALLOWED]
    AMQP -->|Accepted| CONN[Connection/channel established]
    CONN --> QUEUE{Queue and business workflow healthy?}
    QUEUE -->|No| QERR[Quorum / routing / consumer / downstream issue]
    QUEUE -->|Yes| OK[Publish confirm + business commit/ACK]
```

The flow has multiple layers, and **a failure at an earlier layer must be resolved first**. When `newConnection()` fails because a DNS name does not exist, inspecting the DLQ or consumer prefetch only dilutes the investigation.

### First Five Triage Questions

1. **What is the verbatim error message / deepest cause?** `ConnectException` is different from AMQP `connection.close`.
2. **From where to where?** Pod/VM/container, hostname, resolved IP, port, TLS scheme, vhost, timestamp.
3. **Is it reproducible from the exact failing machine/pod?** Network namespace differences matter greatly.
4. **How many endpoints are affected?** One IP, one zone, the whole cluster, or just one service?
5. **What changed most recently?** DNS, Service selector, firewall, TLS rotation, secret, upgrade, storage, broker startup.

## 3. Reading the Term "Refused" by Protocol Layer

### TCP `ECONNREFUSED`

At the TCP layer, the client sends a SYN; a host, proxy, or intermediate device may return a RST/active reject. The OS reports "connection refused." This **usually** happens when the target has no listener on that port, but it does not prove RabbitMQ itself actively rejected it: port mapping, a local proxy, a firewall `REJECT`, or a load balancer can also generate that response.

```text
Client                    Target / Middlebox
  | ---- TCP SYN -------> |
  | <---- TCP RST --------|
  |  ECONNREFUSED         |
```

### TCP Timeout

```text
Client                    Network / Target
  | ---- TCP SYN -------> |
  |       (no timely reply)
  | ---- retransmit ----> |
  |       (timeout)
  |  connect timed out    |
```

Possible causes include firewall `DROP`, route/NetworkPolicy, wrong IP, target unavailable, or network congestion. **Do not conclude with certainty "the firewall is blocking it" from a timeout alone.** Compare DNS answers, routes, and multiple endpoints.

### AMQP `ACCESS_REFUSED`

TCP (and TLS if used) has completed its handshake; RabbitMQ receives AMQP 0-9-1 frames and may reject the username/password, auth mechanism, or vhost access. Errors may be wrapped in `ShutdownSignalException`, `AuthenticationFailureException`, or `AmqpAuthenticationException` depending on the client/framework.

```text
Client                          RabbitMQ
  | -------- TCP open --------> |
  | ===== TLS if enabled ====== |
  | ------ AMQP protocol -----> |
  | ------ start-ok/auth -----> |
  | <--- connection.close ----- |  ACCESS_REFUSED
```

**Do not use the generic phrase "the broker refused the connection" for both TCP RST and AMQP login close.** They belong to different teams and require different verification steps.

## 4. Quick Symptom Differentiation Table

| Application Symptom | Evidence to Collect | Initial Suspect | What Not to Do Hastily |
| --- | --- | --- | --- |
| `UnknownHostException` | DNS result, runtime hostname | Wrong name/DNS/search domain | Restart RabbitMQ |
| `Name or service not known` | `getent`, `nslookup` | Cannot resolve | Change password |
| `ECONNREFUSED` | Resolved IP, port, SYN/RST, listener | Wrong port/host, listener not up, active reject | Purge queue |
| `Connect timed out` | Route, security group, NetworkPolicy, LB targets | Packet drop/path failure | Increase connect timeout indefinitely |
| TLS `wrong version number` | TLS/plaintext port pairing | AMQPS client hitting 5672 or plaintext proxy | Disable TLS verification |
| `certificate_unknown`/`PKIX path building failed` | Certificate chain and truststore | Untrusted CA | Enable `trust-all` |
| `No subject alternative names matching` | SAN and hostname/SNI | DNS/cert mismatch | Disable hostname verification |
| AMQP `ACCESS_REFUSED` | Auth logs, username/vhost, secret version | Password/user/permissions | Enable remote `guest` account |
| `PRECONDITION_FAILED` on declare | Queue/exchange arguments | Topology mismatch | Delete queue containing messages |
| `NOT_FOUND` on consume | Vhost/queue/binding name | Missing resource | Delete PVC |
| Login OK but publisher confirm timeout | Queue quorum, alarms, channel state | Broker/queue unavailable, network, backpressure | Retry with a new event ID |
| Listener connect OK but no messages received | Binding, consumer state, prefetch, ACK | Application/topic/routing error | Reset cluster |
| `up=0` in exporter but AMQP OK | Metrics scrape plugin/network | Monitoring target failure | Declare the entire broker down |

**Rule:** record **timestamp, resolved IP, and port** along with the error message. "RabbitMQ failed at 10:02" lacks the data needed to isolate the issue.

## 5. Commonly Confused RabbitMQ Ports

| Common Default Port | Protocol / Function | When to Check |
| --- | --- | --- |
| **5672/TCP** | AMQP 0-9-1 plaintext | Java/Spring client without TLS |
| **5671/TCP** | AMQP over TLS (AMQPS) | Client with TLS enabled |
| **15672/TCP** | Management HTTP UI/API | Accessing UI or `/api/*` |
| **15671/TCP** | Management HTTPS when configured | Administration with TLS |
| **15692/TCP** | Prometheus plugin HTTP endpoint | Scraping metrics |
| **4369/TCP** | Erlang Port Mapper Daemon (EPMD) | Erlang distribution/cluster |
| **25672/TCP** | Common Erlang distribution port | Cluster/CLI nodes connecting |
| **5552/TCP** | Default RabbitMQ Stream protocol when enabled | Stream client, **not AMQP 0-9-1** |
| **1883/8883** | MQTT/TLS when plugin and listeners are enabled | MQTT clients, not RabbitTemplate |
| **61613/61614** | STOMP/TLS if plugin/config enabled | STOMP clients |

**These ports are defaults or common values, not universal truth for every deployment.** NetworkPolicy, operators, load balancers, and config can change them. Always check **effective listeners** and current service port mappings.

### Common Wrong Connections

- Spring `addresses=rmq:15672` → HTTP Management port, **not AMQP**.
- AMQPS client sending TLS ClientHello to plaintext 5672 → handshake error/disconnect.
- Plain AMQP client sending protocol header to TLS 5671 → TLS server cannot decode it.
- Opening only 5672 between RabbitMQ nodes while blocking EPMD/distribution → **clients can connect**, cluster node join fails.
- Checking only HTTP UI 15672 → does not prove AMQP listener 5672/5671 is working.
- Running `curl` against 5672 as HTTP → error/malformed protocol output; not a valid AMQP check.

### Distinguishing Actual Listener from Service Port

In Kubernetes, `service.port=5671` may map to `targetPort=5671`, or it may map to a different port due to a proxy/TLS terminator. Do not rely solely on the value displayed on the Service; check both the Pod listener and the port mapping.

## 6. Minimum Evidence Collection Procedure

Do not start by changing configuration. Collect all items on a single timeline:

```text
Incident ID: INC-...
First failure: 2026-11-28T09:14:12+07:00
Application: order-api / pod order-api-7c...
Source namespace/VM: orders-prod / ...
Configured host: rabbitmq.orders.svc.cluster.local
Configured port: 5671
TLS enabled: yes
Configured virtual host: orders
Resolved addresses: 10.80.15.24, ...
Exception deepest cause: java.net.ConnectException: Connection refused
TCP probe: failed immediately on 10.80.15.24:5671
RabbitMQ pod/node: starting, listener absent at 09:14:12
Change event: cert/config rollout at 09:13
```

This is an **illustration of how to record evidence**, not real data or a conclusion about a specific environment.

### Mandatory Redaction

Allowed to store: internal hostnames when permitted by policy, port, node/cluster alias, timestamp, error class, approved namespace/vhost.

Do not put in public tickets/logs:

- Passwords, Erlang cookies, TLS keys, bearer tokens.
- Full AMQP URIs containing `user:password@host`.
- Message payloads, customer emails, or payment data.
- Full secret manifests or definitions exports containing password hashes.
- Headers containing authentication or PII.

In logs, reduce repeated stack traces and correlation ID cardinality. **Never use `eventId`/`customerId` as a Prometheus metric label.**

## 7. Step 1 — Verify DNS at the Exact Origin of the Error

If the application runs inside a Pod, test DNS **from that exact pod or a debug pod in the same namespace/network policy**. Running `nslookup` on a laptop does not prove DNS works inside Kubernetes.

### Linux/Container

```bash
# Example hostname is a placeholder only; contains no credentials.
getent ahosts rabbitmq.orders.svc.cluster.local
getent hosts rabbitmq.orders.svc.cluster.local

# May not be preinstalled in minimal containers:
nslookup rabbitmq.orders.svc.cluster.local
dig +short A rabbitmq.orders.svc.cluster.local
dig +short AAAA rabbitmq.orders.svc.cluster.local
```

`getent` relies on the OS NSS and may reflect `/etc/hosts`, whereas `dig` queries DNS via the resolver. If results differ, check NSS order, stub resolver, and hosts file. In Kubernetes, `nslookup` and DNS search paths may differ from the JDK resolver result when the hostname is not a full FQDN.

### Windows/PowerShell

```powershell
Resolve-DnsName rabbitmq.internal
Resolve-DnsName rabbitmq.internal -Type A
Resolve-DnsName rabbitmq.internal -Type AAAA

# Use when investigating the local resolver cache:
Get-DnsClientCache | Where-Object Entry -Like "*rabbitmq*"
```

Do not flush the DNS cache as a first reflex before recording results, because that destroys evidence of the bad record.

### Interpreting DNS Results

| Result | Possible Meaning | Next Check |
| --- | --- | --- |
| `NXDOMAIN` | DNS reports the name does not exist | Typo, namespace, zone, record/Service |
| `SERVFAIL` | Resolver/server failed to process query | CoreDNS/forwarder/zone/loop |
| DNS timeout | Issue with resolver or network to DNS | `/etc/resolv.conf`, DNS service, policy |
| Right name, old IP | Stale cache/TTL or un-updated record | Pod IP/Service IP/rollout |
| Multiple IPs returned | LB or DNS round-robin | Test each IP/zone; one backend may be broken |
| AAAA only, app uses IPv4 | Address family mismatch | IPv6 route/bind, resolver/JVM policy |
| A+AAAA but IPv6 fails | IPv6 path or target listen mismatch | Test A/AAAA separately; avoid assuming DNS is wrong |
| `127.0.0.1` inside container | Usually points to **the container itself** | Check service hostname instead of localhost |

**If DNS already FAILS, there is no need to check RabbitMQ account permissions yet.** If DNS PASSES, save both the hostname and **every returned IP**, then move to TCP.

## 8. DNS Cache and Multi-Address Hostnames

One hostname can point to multiple A/AAAA records. The Java client or proxy picks one IP from them. When an old backend has been removed, only part of the traffic may encounter `Connection refused`.

Example:

```text
rabbitmq.internal:
  10.10.1.12  -> Node A, AMQPS healthy
  10.10.2.13  -> Node B, port 5671 closed
  10.10.3.14  -> Node C, AMQPS healthy

Result:
  ~some connection attempts fail, others succeed.
```

Do not test the hostname once and say "DNS and broker are OK." You must test **all resolved endpoints**. If using a load balancer VIP, DNS returns only the VIP; check backend target health on the LB.

### DNS TTL in Java

The JVM maintains its own DNS cache with a TTL depending on security properties and runtime/implementation. `networkaddress.cache.ttl` is a **Java security property**, not an arbitrary Spring Boot application property. The Java client also has its own connection/recovery address resolution behavior.

- Check effective JDK security settings and container resolver.
- Measure when the IP was resolved relative to when the backend changed.
- If the app keeps reconnecting to a dead address, inspect the connection factory/address resolver and DNS refresh strategy.
- Do not blindly force TTL to 0 or disable caching; it can increase DNS load and still will not fix a broken LB target.

## 9. Step 2 — Check TCP from the Exact Source to the Exact IP:Port

### Linux/macOS with Netcat

```bash
# Short timeout prevents the command from hanging.
nc -vz -w 3 rabbitmq.internal 5672
nc -vz -w 3 rabbitmq.internal 5671

# With a specific IP to separate DNS from backend:
nc -vz -w 3 10.10.2.13 5671
```

Netcat variants have different flags (`-w`, `-G`, `-z`); verify `nc -h` in the image. `nc -vz` proves only the **TCP handshake**, not the AMQP protocol, credentials, TLS chain, or quorum queue.

### PowerShell/Windows

```powershell
Test-NetConnection -ComputerName rabbitmq.internal -Port 5671
Test-NetConnection -ComputerName rabbitmq.internal -Port 5672

# Get the DNS answer and test each IP if needed.
Resolve-DnsName rabbitmq.internal
```

`TcpTestSucceeded=True` does not prove AMQP login or publish works. `False` requires checking the message/timeouts and routing—it does not automatically mean the broker process is dead.

### On TCP Refusal

Investigation sequence:

1. Is the resolved IP the intended endpoint receiving routed traffic?
2. Does the port match the protocol? `5671` differs from `5672`.
3. Is the RabbitMQ listener running on the **right IP/interface**?
4. Does the container/Kubernetes/LB map service port to the right `targetPort`?
5. Is a local host firewall/security group returning an active reject?
6. Is the listener still starting up or was it just restarted?
7. Are there multiple backends where only one lacks the listener?
8. Is a sidecar/proxy generating RST even though RabbitMQ behind it is still running?

**Never open ports to the Internet to "test quickly."** All ingress/security group changes must follow least-privilege and undergo review.

## 10. Step 3 — Check the Actual Listener on the RabbitMQ Node

Run on an **authorized** broker node/pod:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
```

These commands communicate via Erlang CLI/distribution and require the appropriate cookie/node name; a CLI error **does not automatically prove** the AMQP socket is broken. `ping` proves the Erlang node is reachable, **not that queue quorum or business flow works**.

### Linux OS Socket Listeners

```bash
# Run on the broker node/container if utilities are available.
ss -ltnp

# Focus on a specific port if needed:
ss -ltnp 'sport = :5672'
ss -ltnp 'sport = :5671'
```

If RabbitMQ runs in a container, the process listens on an IP/container network namespace separate from the host. `ss` run on the host may not see the container's listener even when Docker port publishing/NAT is active.

### Distinguishing Bound Interfaces

```text
127.0.0.1:5672  -> local loopback only within the broker namespace
0.0.0.0:5672    -> all available IPv4 interfaces
[::]:5672       -> IPv6 wildcard; dual-stack behavior depends on OS/config
10.0.2.5:5671   -> specific address only
```

**Do not assume `0.0.0.0` is safe.** Firewall/NetworkPolicy/TLS and source restrictions are still required. Conversely, a listener bound only to `127.0.0.1` can produce `Connection refused` from another Pod or VM.

### Configuration Example

```ini
# rabbitmq.conf — example AMQP plaintext for a lab network only:
listeners.tcp.default = 5672

# Production may disable plaintext and use TLS:
# listeners.tcp = none
# listeners.ssl.default = 5671
```

Commented lines must not be enabled simultaneously by accident. If production is configured with `listeners.tcp = none`, an app connecting to `rabbitmq:5672` **will naturally get TCP refused**; fixing the **app port + TLS setting** is usually the right choice rather than reopening the plaintext port.

## 11. Listener Not Found: Distinguish Config, Startup, and Process Crash

When `rabbitmq-diagnostics listeners` does not show the expected port, ask:

- Is the broker process running or in a restart loop?
- Is the **effective** config file in the right location? Are multiple files or env overrides conflicting?
- Was the TCP listener disabled with only SSL enabled?
- Are TLS cert/key paths readable, and is the certificate format valid?
- Is the port already occupied by another process?
- Is the broker unable to open the data directory/PVC or getting OS permission denied?
- Is the Erlang/OTP version compatible with RabbitMQ?
- Are there errors in Erlang cookie, node name, cluster formation, or peer discovery?
- During boot, is the node waiting for file sync/quorum reconciliation or experiencing memory/disk pressure?
- Is the container OOMKilled, CPU-starved, disk full, hit by an overly aggressive startup probe, or in a restart storm?

### Logs on systemd

```bash
# Only when RabbitMQ runs under the corresponding service.
systemctl status rabbitmq-server
journalctl -u rabbitmq-server -n 200 --no-pager
```

### Logs in Docker/Kubernetes

```bash
# If you own the lab deployment:
docker logs --tail 200 rabbitmq

# Kubernetes (namespace and selector are illustrative):
kubectl -n messaging get pods -l app.kubernetes.io/name=rabbitmq -o wide
kubectl -n messaging describe pod rabbitmq-server-0
kubectl -n messaging logs rabbitmq-server-0 --tail=200
kubectl -n messaging logs rabbitmq-server-0 --previous --tail=200
```

Pod names/labels depend on the actual operator and namespace. **Do not run `kubectl delete pod` as a first step**; it can cause replica churn, leader loss, or loss of quorum if the node is quorum-critical.

## 12. Having a Process Does Not Mean the Broker Is Ready

```mermaid
flowchart LR
    A[Container/VM started] --> B[Erlang VM started]
    B --> C[RabbitMQ application booted]
    C --> D[AMQP listener active]
    D --> E[Client authenticated]
    E --> F[Cluster quorum available]
    F --> G[Publisher confirm + consumer business ACK]
```

These milestones are not always strictly sequential across all queues: a listener may be open while **a specific quorum queue lacks majority**, or the cluster may be healthy while an app user lacks permissions. The diagram highlights **independent conditions that must be measured**.

### What Each Check Means

| Check | Valid Conclusion | Invalid Conclusion |
| --- | --- | --- |
| Pod `Running` | Container process is running | RabbitMQ application is accepting AMQP |
| Pod `Ready` | Configured readiness probe passed | All queues/quorums/SLOs are healthy |
| `rabbitmq-diagnostics ping` | CLI can contact the Erlang runtime | TCP 5671 is open from the app namespace |
| `check_running` | RabbitMQ application is running on the node | Cluster members and all queues are healthy |
| `listeners` | Listeners declared/active on the broker | Routing/auth on a vhost is correct |
| `nc` TCP succeeds | Endpoint accepted TCP | TLS/auth/quorum/business flow is OK |
| AMQP login succeeds | Credentials/vhost accepted | Queue has bindings and majority |
| Publisher confirm ACK | Broker confirmed publish per semantics | Consumer committed the business transaction |
| Consumer ACK | Broker received delivery ACK | No duplicate business effects occurred |

**Readiness**, **cluster health**, **queue availability**, and **end-to-end processing SLO** must be kept distinct.

## 13. Broker Startup: Failure Stages and Log Reading

A RabbitMQ startup may need to load configuration, TLS files, plugins, metadata, quorum replicas, network listeners, and cluster state. Errors that can prevent the listener from appearing:

| Log / Symptom | Priority Check |
| --- | --- |
| `could not start listener` / `eaddrinuse` | Port bind conflict, IP interface |
| `enoent` cert/key file | Secret volume/mount path or file not yet present |
| `permission denied` reading key | File owner/mode/Secret ACL |
| `unsupported Erlang` or boot failure | Compatibility matrix and exact image |
| `cannot access data dir` | PVC, permissions, storage driver, disk full |
| Cookie mismatch / distribution refused | Node name, Erlang cookie, peer network |
| Kubernetes `CrashLoopBackOff` | Exit code, `--previous` logs, probes |
| Pod `Pending` / MountVolume failure | Storage/PVC/scheduler/AZ |
| `resource alarm` | Memory/disk pressure, publisher flow control |
| Plugin boot failure | Enabled plugin and RabbitMQ/Erlang version |

If systemd says the service is active while the listener is absent, **check startup log timestamps and readiness**. If the listener disappears after a few minutes, consider process crash/OOM, rolling restart, certificate reload, or operator reconciliation.

### Do Not Fix Startup by Deleting Data

**Never arbitrarily:**

- Delete the Mnesia/quorum data directory or Kubernetes PVC.
- Run `rabbitmqctl reset` or `forget_cluster_node`.
- Disable TLS validation or enable remote `guest`.
- Restart all three nodes simultaneously in a quorum cluster.
- Purge queues to free space without the data owner/reconciliation.

These operations can cause message loss, identity loss, and inability to reach quorum. Only use them under an approved DR/runbook.

## 14. Step 4 — Distinguish TLS Handshake from AMQP Handshake

If TCP connects but Java reports `SSLHandshakeException` or `SocketException` when the protocol starts, check **client scheme ↔ server listener**.

| Client | Server Listener | Expected Behavior |
| --- | --- | --- |
| AMQP plaintext | `5672` plaintext | Can perform AMQP handshake |
| AMQPS/TLS | `5671` TLS | Can perform TLS then AMQP |
| AMQPS/TLS | `5672` plaintext | Usually TLS handshake error/reset |
| AMQP plaintext | `5671` TLS | Server does not understand protocol header |
| AMQPS/TLS | LB terminates TLS then forwards plaintext TCP | Only valid if architecture/port mapping intentionally does this |
| AMQPS/TLS | LB TCP passthrough to TLS broker | Broker certificate must match client hostname |

**Port numbers do not dictate protocol when a proxy remaps them**; verify end-to-end TLS termination/passthrough. However, in direct RabbitMQ deployments, 5671/TLS and 5672/plaintext are the common defaults.

### Checking with OpenSSL

```bash
# Checks TLS endpoint only; does not send AMQP user/password.
openssl s_client \
  -connect rabbitmq.internal:5671 \
  -servername rabbitmq.internal \
  -CAfile /etc/ssl/certs/rabbitmq-ca.pem \
  -verify_return_error </dev/null
```

Check the certificate chain, expiry, SAN/hostname, and verification result. `openssl s_client` checks the certificate chain per the specified flags; **it is not an AMQP login test**. For mTLS, an authorized client cert/key is required; never copy private keys onto shared debug machines.

### Common TLS Errors

- `PKIX path building failed`: Java does not trust the CA/chain.
- `No subject alternative names matching...`: DNS hostname is not in the SAN.
- `certificate expired`: server/client cert has expired.
- `handshake_failure`: no common cipher/protocol or mTLS missing cert; read server logs.
- `wrong version number`: often caused by a TLS client hitting a plaintext endpoint.
- `connection reset` during handshake: proxy, firewall, TLS incompatibility, or broker shutdown; requires packet/server logs to pinpoint.

**Do not choose `trust-all` / disabling hostname verification as a shortcut** in production. Fix the truststore, certificate, endpoint mapping, and rotation plan instead.

## 15. Step 5 — AMQP Authentication and Vhost Permissions

Once TLS succeeds and the broker returns a login error, the network has at least passed the earlier layers. Verify:

1. Username/password come from the **runtime secret reference**, not a sample file in Git.
2. Host/port/protocol point to the right cluster (**production** vs staging), avoiding sending credentials to the wrong cluster.
3. The user exists, is not disabled, and is allowed the authentication mechanism in use.
4. `virtual-host` is correct (for example `orders` vs `/`).
5. The user has access to the vhost and appropriate read/write/configure permissions.
6. External auth backends (LDAP/OAuth/x509) are healthy and tokens/certificates are still valid.
7. Has the application loaded the new secret version after rotation, or is it still using an old connection factory?
8. The default broker user `guest` is restricted to loopback by default; do not enable remote `guest` to fix errors.

### Admin Inspection Commands

```bash
# Read-only, using CLI identity on the broker.
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p orders

# Inspect user/vhost permissions per admin-approved process:
rabbitmqctl list_user_permissions orders_service
```

The CLI uses Erlang cookie/cluster permissions, **not** the Java app's AMQP login mechanism. If the CLI succeeds while the app's AMQP login fails, check the application's credentials/vhost/auth plugin.

### Three Permission Types to Distinguish

| Action | Permission Usually Required |
| --- | --- |
| Publish to exchange | `write` on exchange |
| Consume from queue | `read` on queue |
| Declare exchange/queue/binding | `configure` (and related object permissions) |
| Log in to vhost | User granted permissions in the vhost |

A Spring app using `RabbitAdmin` to auto-declare queues with a user that only has read/write permissions may **log in successfully** yet fail on declare (`ACCESS_REFUSED` or channel close). This is **not TCP connection refused**.

### Another Case: Wrong Vhost in URI

AMQP URIs encode vhosts specially; the default `/` must be represented appropriately per URI syntax. When using `ConnectionFactory.setUri` or Spring `addresses/virtual-host`, inspect the **effective vhost** and percent-encoding rather than guessing from a URI string containing slashes.


## 16. Step 6 — Broker Listens on AMQP, Yet the Queue Still Cannot Serve

After the client logs in, a failure may occur at the **message/queue layer** even though every DNS/TCP/TLS check PASSES:

- Quorum queue `orders.created.q` lacks majority.
- Exchange or binding is wrong, causing messages to hit `basic.return`.
- Consumer is not registered or was cancelled due to a missing queue.
- Message persistence is slow during disk/memory alarms or I/O saturation.
- Producer confirm timeouts produce `IN_DOUBT` state.
- Consumer has many unacked messages because DB/downstream is congested.
- A passive declare command closes the channel because the queue does not exist.

### Quorum Queue Is Not a TCP Listener

For a three-replica quorum queue:

```text
3/3 online -> majority 2 of 3 exists, normal operation possible
2/3 online -> majority still exists; redundancy reduced
1/3 online -> majority missing; queue cannot operate normally
```

Meanwhile, `rabbitmq.internal:5671` may still accept TCP and AMQP logins. A publisher may open a channel successfully yet fail to receive confirms within the deadline for a queue lacking quorum.

```bash
# Inspect cluster and quorum queue (read commands).
rabbitmqctl cluster_status
rabbitmq-diagnostics -q alarms

# Syntax and returned fields vary by RabbitMQ release.
rabbitmq-queues quorum_status -p orders orders.created.q

# Pre-maintenance check, NOT a health/liveness restart trigger.
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Do not reset, delete PVCs, or restart a surviving node just because the TCP endpoint had transient errors.** For quorum queues, prioritize restoring network/replicas/majority according to an approved runbook.

### Why Are Publisher Confirms and Mandatory Returns Needed?

A successful TCP connect/AMQP login only proves a session exists. To know the broker accepted a publish under publisher confirm semantics, the producer must wait for confirm ACK/NACK. To detect messages that cannot be routed to any queue, publish with `mandatory=true` and handle `basic.return`. A confirm ACK **does not prove the consumer COMMITTED the business transaction**.

## 17. Docker: `localhost` and Port Publishing Easily Cause Misdirection

In Docker Compose or container networks:

- `localhost` inside an app container is **the app container itself**, not the RabbitMQ container.
- Containers on the same Compose network typically reach the broker by **service name** and container port, e.g., `rabbitmq:5672`.
- The laptop host reaches it via the **published port**, e.g., `127.0.0.1:5672` if Compose maps a host port.
- A published host port may differ from the container port, e.g., `127.0.0.1:5673 → rabbitmq:5672`; another app container uses `rabbitmq:5672`, not `rabbitmq:5673`.
- The RabbitMQ container may be running while plugins/listeners are still booting.
- An image started with a TLS-only config may not listen on 5672.

### Lab Compose Example, Not a Production Template

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: lab_user
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_LAB_PASSWORD}
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq

  worker:
    build: ./worker
    environment:
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_USERNAME: lab_user
      SPRING_RABBITMQ_PASSWORD: ${RABBITMQ_LAB_PASSWORD}

volumes:
  rabbitmq_data:
```

**This is a learning example**, incomplete regarding TLS/HA/monitoring/secrets. Illustrative image tags should be pinned to an exact version/digest in production. Do not commit `.env` files containing passwords to the repository. When using RabbitMQ 4.x on a real image, verify the image tag exists and supports the required capabilities before deploying.

### Docker Diagnostics

```bash
docker compose ps
docker compose logs --tail=150 rabbitmq

# Inside the app container, if nc is available:
docker compose exec worker sh -c 'nc -vz -w 3 rabbitmq 5672'

# From the host:
nc -vz -w 3 127.0.0.1 5672
```

If the host connects OK while `worker` fails, inspect service discovery/internal network. If `worker` connects OK while the host fails, inspect host port publishing/firewall. **Do not delete the `rabbitmq_data` volume** to fix a name resolution error.

## 18. Kubernetes: Pod Running, Service Ready, and Actual Endpoint

Kubernetes has multiple layers where connection errors look alike despite different root causes:

```mermaid
flowchart TD
    A[Spring Boot pod] --> D[CoreDNS / Service DNS]
    D --> S[Kubernetes Service: ClusterIP + port]
    S --> EP[EndpointSlice: ready pod IPs + target port]
    EP --> R1[RabbitMQ pod A: listener]
    EP --> R2[RabbitMQ pod B: listener]
    EP --> R3[RabbitMQ pod C: listener]
    SEC[NetworkPolicy / CNI / firewall] -.-> A
    SEC -.-> EP
    R1 --> Q[Queue quorum and cluster health]
    R2 --> Q
    R3 --> Q
```

### Checking Service and EndpointSlice

```bash
# Namespace/Service names are illustrative.
kubectl -n messaging get svc
kubectl -n messaging get svc rabbitmq -o yaml
kubectl -n messaging get endpointslice \
  -l kubernetes.io/service-name=rabbitmq -o wide

# Inspect selector and pod states:
kubectl -n messaging get pods -o wide
kubectl -n messaging describe svc rabbitmq
```

Having no **ready** EndpointSlice backends can cause Service connections to fail/timeout depending on the dataplane implementation. Whether `Connection refused` comes from the Service VIP or a backend depends on kube-proxy, CNI, IPVS/eBPF, network policy, and the OS; **never infer a single cause from the exception alone**.

### Three Common Mistakes

1. **Wrong selector:** The Service selects the wrong pods, leaving EndpointSlices empty.
2. **Wrong targetPort:** Service is 5672, but the target pod only listens on TLS 5671 or the named port does not match.
3. **Wrong readiness probe:** The pod is starting/not Ready and thus excluded from the Service, even though the operator reports the process Running.

An example Service fragment:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rabbitmq-amqps
  namespace: messaging
spec:
  selector:
    app: rabbitmq
  ports:
    - name: amqps
      port: 5671
      targetPort: 5671
      protocol: TCP
```

This fragment is **incomplete** for the RabbitMQ Cluster Operator; the actual selector managed by the operator may differ. Do not use it to create a new Service overlapping an operator-managed Service without checking ownership.

### Which DNS Name to Use?

- `rabbitmq-amqps.messaging.svc.cluster.local`: illustrative Service FQDN.
- `rabbitmq-amqps`: may resolve when the app pod is in the same namespace, depending on DNS search path.
- `rabbitmq-amqps.messaging`: may resolve via search domain.
- **Headless service/pod FQDN** names: typically used for peer discovery/stable member identity, not as the default AMQP endpoint for applications.

Use the FQDN from another namespace to avoid shadowing or hitting a same-named Service.

## 19. Inspecting Directly in Kubernetes Without Breaking the Cluster

### Step A: Confirm App Config from Resource Metadata

```bash
kubectl -n orders get deployment order-worker -o yaml
kubectl -n orders describe pod order-worker-xxxxx

# Read events & endpoints; do not print secret values:
kubectl -n messaging get events --sort-by=.lastTimestamp
kubectl -n messaging get svc rabbitmq -o wide
```

**Do not paste full Deployment/Pod YAML into public tickets** if environment variables contain secrets. Record only host, port, TLS flag, namespace, and secret **key reference**, never resolved values.

### Step B: Probe from the Same Network Source

A minimal application container might lack `nslookup` or `nc`. You can use an ephemeral debug container/pod with approval and RBAC, in the **same namespace/NetworkPolicy** or attached to the target pod per security process:

```bash
# Illustrative example; image must be approved; do not deploy arbitrarily.
kubectl -n orders exec order-worker-xxxxx -- \
  getent hosts rabbitmq.messaging.svc.cluster.local

kubectl -n orders exec order-worker-xxxxx -- \
  sh -c 'nc -vz -w 3 rabbitmq.messaging.svc.cluster.local 5671'
```

If the app image lacks those binaries, **do not treat missing `nc` as a RabbitMQ error**. Use a debug pod with equivalent policy/identity; note that NetworkPolicy selects by Pod labels, so a debug pod with different labels may **fail to reproduce** the exact path.

### Step C: Inspect RabbitMQ from the Broker Pod Itself

```bash
# Pod name is a placeholder; use the actual pod created by the operator.
kubectl -n messaging exec rabbitmq-server-0 -- \
  rabbitmq-diagnostics -q listeners

kubectl -n messaging exec rabbitmq-server-0 -- \
  rabbitmq-diagnostics -q status
```

If a pod is not Ready, check logs, PVC/mounts, startup probes, Operator events, and Node conditions. **Do not enable a liveness probe that checks "quorum critical,"** because restarting pods to "fix" missing quorum can make the situation worse.

## 20. NetworkPolicy, Firewall, and Security Groups

A TCP error between a Pod and RabbitMQ can happen because:

- A NetworkPolicy blocks **egress** from the app namespace.
- A NetworkPolicy blocks **ingress** to RabbitMQ pods.
- CNI/host firewall blocks the path to the Pod/Node.
- Cloud security groups/NACLs block ports between node subnets/AZs.
- A proxy/service mesh sidecar intercepts connections and does not support raw AMQP/TLS as expected.
- LB backend health is wrong or target port is not open.
- Inter-node Erlang distribution is blocked, causing cluster boot/join failure.
- DNS to CoreDNS or upstream resolver is blocked, failing before TCP.

### Why Both `Connection refused` and Timeout Can Relate to Firewalls

A `REJECT` firewall rule can send back an active rejection, whereas `DROP` sends no reply. However, the observed behavior also depends on CNI/OS/proxy; do not draw absolute conclusions. Compare:

1. DNS answer.
2. `nc` to IP/port.
3. Listener status on the broker.
4. Security policies along the path.
5. Packets/logs at source/destination/LB (if authorized).
6. Any policy changes near the time of the error?

### When Packet Capture Is Needed

The network team can use `tcpdump` or flow logs in authorized environments, filtering SYN/SYN-ACK/RST metadata without capturing payloads containing messages/credentials unless necessary. This is a step **after** less-invasive checks have not explained the error.

**Never open `0.0.0.0/0` to AMQP, Management, or Erlang distribution** to fix a timeout in production.

## 21. Load Balancers and DNS Round-Robin: One Healthy Endpoint Is Not Enough

RabbitMQ clients typically support a list of multiple broker addresses or a single LB TCP endpoint. Options:

| Model | Advantage | Risks to Check |
| --- | --- | --- |
| App → each RabbitMQ node via address list | Client can try multiple nodes | DNS, retry policy, endpoint health/version |
| App → internal TCP LB → RabbitMQ | Stable endpoint | LB health check, target mapping, stickiness/idle timeout |
| DNS round-robin with multiple A records | No separate LB layer needed | Stale DNS, one bad record, JVM caching |
| Service mesh proxy | Routing/observability | ALPN/TLS/SNI/AMQP byte stream, connection draining |
| K8s Service ClusterIP | Simple service discovery | EndpointSlices, selectors, probes, kube-proxy/CNI |

### TCP Health Checks Can Give False Positives

A broker listening on `5671` while queue `orders.created.q` lacks majority can still accept TCP/TLS/AMQP. Conversely, an LB health check may mark a node down if a TLS handshake probe is incompatible, even though the broker is working.

A reliable health check for routing clients must understand its limits. Do not put deep queue health into **liveness**, which could cause the LB to pull all nodes out of service when one queue's quorum fails; use separate business SLO/synthetic alerts.

### Testing Each Backend

```text
Host=rmq.internal, port=5671
DNS returns VIP=10.0.10.5
LB target A=10.1.10.7:5671 -> healthy
LB target B=10.1.20.8:5671 -> refused
LB target C=10.1.30.9:5671 -> healthy

Observed:
  Intermittent Connection refused during new connection attempts.

Action:
  inspect target health, broker listener on B, recent rollout on B.
  do not reset RabbitMQ cluster or rotate app password.
```

If the LB terminates TLS and connects in plaintext to the broker, check TLS configuration across **both hops**, certificate SAN/SNI, port translation, and security policies. Do not assume `5671` is always terminated at the broker when a proxy sits in front.

## 22. Java: Read the Exception and Cause Chain to the Bottom

The Java RabbitMQ client usually creates a connection via `ConnectionFactory.newConnection()`, while Spring AMQP wraps the cause in `AmqpConnectException` or an appropriate exception.

```text
org.springframework.amqp.AmqpConnectException:
  java.net.ConnectException: Connection refused

java.net.UnknownHostException:
  rabbitmq.service.internal

javax.net.ssl.SSLHandshakeException:
  PKIX path building failed

com.rabbitmq.client.AuthenticationFailureException:
  ACCESS_REFUSED - Login was refused ...
```

**Framework exception names can vary by version**; what matters is the root cause and the message from AMQP `connection.close`.

### Table from Exception to Next Test

| Java Exception / Root Cause | Next Test |
| --- | --- |
| `UnknownHostException` | `getent`/`Resolve-DnsName` from app runtime |
| `ConnectException: refused` | IP/port, `nc`, listener, LB/Service mapping |
| `SocketTimeoutException: connect timed out` | Firewall/drop/route/LB/target availability |
| `SSLHandshakeException` | `openssl s_client`, CA, SAN, cipher, mTLS |
| `EOFException` / `SocketException: reset` | Protocol mismatch, proxy, broker logs, startup/close reason |
| `AuthenticationFailureException` | Auth backend, secret version, vhost permission |
| `ShutdownSignalException` | AMQP reply code + text; distinguish connection vs channel close |
| `TimeoutException` on publisher confirm | Queue/quorum/flow control; does not prove message loss |
| `AlreadyClosedException` | Prior channel/connection close reason, reconnection lifecycle |
| `AmqpIOException` | Inspect `getCause()` or nested exception, not just the wrapper |

**Do not enable DEBUG logging containing passwords or message headers** just to get the root cause. Enable only the necessary package/time window and sanitize logs.

## 23. Small Java Socket Probe: Separate DNS from TCP

A standalone Java program can test each resolved IP with a short timeout. It **needs no username/password** and does not validate TLS/AMQP, making it suitable for isolating the first layers.

```java
package com.example.rabbitmq.diagnostics;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;

public final class TcpProbe {

    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println("Usage: TcpProbe <host> <port>");
            System.exit(2);
        }

        String host = args[0];
        int port = Integer.parseInt(args[1]);
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid TCP port");
        }

        InetAddress[] ips;
        try {
            ips = InetAddress.getAllByName(host);
        } catch (UnknownHostException error) {
            System.err.println("DNS FAILED: " + error.getMessage());
            System.exit(1);
            return;
        }

        for (InetAddress ip : ips) {
            String ipText = ip.getHostAddress();
            long started = System.nanoTime();

            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(ip, port), 3_000);
                double ms = (System.nanoTime() - started) / 1_000_000.0;

                System.out.printf(
                    "TCP OK host=%s ip=%s port=%d connectMs=%.1f%n",
                    host, ipText, port, ms
                );
            } catch (IOException error) {
                System.err.printf(
                    "TCP FAILED host=%s ip=%s port=%d type=%s detail=%s%n",
                    host, ipText, port,
                    error.getClass().getSimpleName(),
                    error.getMessage()
                );
            }
        }
    }

    private TcpProbe() {
    }
}
```

### Limitations and Interpretation

- Tests **all IPs** for a hostname, useful when DNS returns multiple addresses.
- `Socket.connect` checks TCP only; `TCP OK` does not prove the server speaks AMQP.
- When connecting directly by IP, this test **does not check TLS SNI/hostname verification**.
- In an LB model returning only a VIP, this program cannot tell which backend received the connection.
- The program neither needs nor **logs** secrets; never pass credentials in argv.
- Running a TCP probe repeatedly in a tight loop can cause connection churn; run only at a controlled low frequency.
- Java exceptions can vary across OS/JDK: gather source/destination/network evidence too.

## 24. Java RabbitMQ Client: Properly Testing TLS and AMQP Login

After DNS/TCP PASS, use the RabbitMQ Java client to test the **AMQP 0-9-1 handshake**. The example reads secrets from environment/injection managed by your security system.

```java
package com.example.rabbitmq.diagnostics;

import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class AmqpLoginProbe {

    public static void main(String[] args) throws Exception {
        String host = required("RABBITMQ_HOST");
        String user = required("RABBITMQ_USER");
        String pass = required("RABBITMQ_PASSWORD");
        String vhost = required("RABBITMQ_VHOST");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(host);
        factory.setPort(5671);
        factory.setUsername(user);
        factory.setPassword(pass);
        factory.setVirtualHost(vhost);

        factory.useSslProtocol();
        factory.enableHostnameVerification();
        factory.setConnectionTimeout(5_000);
        factory.setHandshakeTimeout(5_000);
        factory.setRequestedHeartbeat(30);

        // One-shot diagnosis: don't retry indefinitely or hide root cause.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection = factory.newConnection("amqp-login-probe")) {
            System.out.println("AMQP LOGIN PASS; vhost authorized");
            // Do not infer that queues have leader/majority or business SLO is met.
        } catch (Exception failure) {
            // Log only exception class; sanitize message/cause chain
            // per policy before forwarding to central logging.
            System.err.println(
                "AMQP LOGIN FAILED: " + failure.getClass().getName());
            throw failure;
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing secret/config ref: " + name);
        }
        return value;
    }

    private AmqpLoginProbe() {
    }
}
```

### Key Security Notes

- `useSslProtocol()` enables TLS; configure the proper **CA/truststore** for your JDK/deployment. Enabling `enableHostnameVerification()` **does not replace** configuring a valid truststore.
- For mTLS, a properly provisioned client key/cert is needed; the sample illustrates TLS server authentication only.
- The vhost must exist and the user must have permissions.
- Never print passwords, AMQP URIs, or TLS private keys to logs.
- Disabling auto recovery is **for one-shot diagnostics only**, not a production recommendation.
- `setConnectionTimeout` bounds the TCP connect step, while `setHandshakeTimeout` bounds the AMQP handshake; they do not necessarily shorten DNS resolution or every TLS operation across all runtimes.
- Even if login succeeds, queue/binding/quorum and publisher confirms/consumer ACK must still be tested separately.

## 25. Spring Boot Configuration: Verify Effective Host/Port/TLS/Vhost

Example application config for AMQPS:

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5671,rmq-b.internal:5671,rmq-c.internal:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_ORDERS_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    requested-heartbeat: 60s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**This is an illustrative configuration; verify property keys and semantics for the Spring Boot version in use.** Passwords must come from Secret Manager/Kubernetes Secret/approved provider; never commit `application-prod.yml` with real credentials.

### Config Sources That Easily Overlap

- `application.yml` and `application-prod.yml`.
- Active Spring profiles.
- Environment variables `SPRING_RABBITMQ_HOST`, `SPRING_RABBITMQ_PORT`, `SPRING_RABBITMQ_ADDRESSES`.
- Config Server / Helm values / Kubernetes ConfigMap.
- URL/URI constructed directly in application code.
- Custom `CachingConnectionFactory` or `ConnectionFactoryCustomizer`.
- Custom address resolver or load balancer.
- Newly rotated secret not yet refreshed by the app process.

**`spring.rabbitmq.addresses` can override the single host/port pair.** If both are present in config, verify the effective runtime binding rather than guessing from a single line in Git.

### Common Misconfiguration Review

| Misconfiguration | Symptom | Remediation |
| --- | --- | --- |
| `localhost` inside container | TCP refused from app container | Use Service/Compose DNS name |
| `addresses` pointing to 15672 | EOF/protocol mismatch | AMQP 5672 or TLS 5671 |
| `ssl.enabled=true`, plaintext port 5672 | TLS handshake fail | Select the right TLS port |
| `ssl.enabled=false`, TLS port 5671 | Reset/handshake fail | Enable TLS or fix endpoint |
| Vhost `/` instead of `orders` | Auth/vhost denied | Fix vhost/permissions |
| Wrong secret key | Empty/wrong password | Fix secret reference, rotation |
| DNS pointing to staging cluster | Login failure or wrong queue | Check endpoint inventory |
| Client truststore missing CA | PKIX error | Install proper CA/chain |
| Unhealthy LB backend | Intermittent refused/timeout | Check target health and rollout |
| Listener `concurrency=0` / wrong queue | Login OK, no consumer | Check listener container |
| App retries continuously without limit | Logs/connection storm | Bounded backoff and alerts |

Do not treat a log line like "Attempting to connect to [hosts]" as proof the client actually connected; log connected/AMQP handshake outcomes instead.

## 26. Spring `@RabbitListener` May Not Be Started Even When App Is Ready

A Spring Boot application may open HTTP port 8080 successfully while the listener is not consuming because:

- Broker connection refused or timed out when the listener container started.
- Queue was not provisioned yet; passive declare/auto-declare failed.
- App lacks `configure` permission for `RabbitAdmin` to create topology.
- Consumer lacks `read` permission.
- Queue type mismatch `PRECONDITION_FAILED` closed the channel.
- Listener bean was not created due to profile/conditional config.
- App runs in another namespace and cannot resolve the Service.
- Consumer is stuck in an auto-recovery loop with backoff.
- Vhost is correct, but queue name has a typo.
- DB/downstream is not ready, causing the listener to fail immediately.

### Distinguishing Application States

```text
HTTP readiness of order-worker = 200
does NOT necessarily imply:
  AMQP connection established
  @RabbitListener consumer registered
  queue exists with expected type
  quorum majority available
  messages being ACKed after business COMMIT
```

Measure **consumer registration count**, `messages_ready`/`unacked`, ACK rate, processing success, and business pending age. Do not fail app liveness just because of a RabbitMQ outage and trigger a restart storm across all pods; design readiness/availability and monitoring according to the service's role.

### Logs to Correlate

- Bean/context startup exceptions.
- Spring `SimpleMessageListenerContainer`/`DirectMessageListenerContainer` lifecycle.
- `Cannot prepare queue for listener` and passive declaration errors.
- `AmqpConnectException` root cause.
- `AmqpAuthenticationException`.
- `ShutdownSignalException` channel vs connection.
- Recovery schedule and attempted endpoints.
- Exact Spring Boot / Spring AMQP / Java client versions in the dependency tree.

## 27. Do Not Trigger a Reconnect Storm While the Broker Is Starting

When RabbitMQ is still starting up, hundreds of Java apps may reconnect at once. If all of them retry every few milliseconds, the broker/proxy/DNS can suffer extra load right when it needs to recover.

### Connection-Layer Retry Principles

1. **Bounded backoff:** increase wait intervals in steps up to a cap.
2. **Jitter:** prevent all pods from retrying in lockstep.
3. **Reasonable timeouts:** separate TCP connect, TLS/AMQP handshake, and operation timeouts.
4. **Do not log full stack traces on every retry** for the same error; keep counts and summary samples.
5. **Do not restart processes en masse** just because a dependency is temporarily unreachable.
6. **Do not confuse connection retry with business event retry:** outbox and stable message IDs are still required.
7. **Reconnect across multiple broker endpoints** if configuration and cluster semantics allow.
8. **Avoid silent infinite retries without alerts:** backoff can continue long-term, but alerts/SLO must fire.

```mermaid
flowchart LR
    E[Connect failure] --> C{Classify}
    C -->|DNS/TCP transient| R[Backoff + jitter; retry]
    C -->|TLS/credential mismatch| F[Alert config/security owner]
    C -->|Queue/quorum unavailable| Q[Keep outbox + alert data plane]
    R --> S{Recovered?}
    S -->|Yes| V[Verify confirms and consumer ACK]
    S -->|No| R
```

**TLS/credential mismatches should not be "fixed" by increasing retry counts.** A single instance retrying infrequently with an alert is enough to prove a persistent misconfiguration while operators fix the secret/CA/endpoint.

## 28. Distinguishing Heartbeat Timeout from Connection Refused

AMQP heartbeat detects **an already established connection that has stalled/dropped**; it does not help a client **open a TCP socket** when a port is not listening.

| Phenomenon | Occurs When | What to Check |
| --- | --- | --- |
| `ConnectException: refused` | Before TCP establishment | Listener/port/IP/proxy |
| `connect timed out` | TCP establishment incomplete | Route/firewall/target |
| `AMQP handshake timeout` | TCP established, AMQP handshake unfinished | TLS/proxy/broker boot/auth |
| Heartbeat timeout | Connection previously existed | Network idle drop, process pause, blocked IO |
| Idle LB timeout | TCP connection closed by proxy after idle | LB settings vs heartbeat |
| Channel `PRECONDITION_FAILED` | AMQP connection/channel already open | Queue declaration arguments |

### Too-Low Heartbeat Can Cause False Positives

If the JVM experiences long GC pauses, the network is congested, or broker CPU is stressed, an overly short heartbeat timeout can cause a reconnect storm. Conversely, a very long heartbeat delays dead-connection detection. Pick a value suited to network/LB and docs; never treat `requested-heartbeat=0` as a fix for connection refused.

## 29. Most Recent Changes: Build a Timeline Instead of Guessing

| Change Near Failure Time | Common Symptom | Correlate With |
| --- | --- | --- |
| RabbitMQ config switched to TLS-only | TCP refused on 5672 | `listeners` and app TLS config |
| New Service/Helm chart | One namespace fails to resolve | DNS, selector, EndpointSlice |
| Cloud firewall/NetworkPolicy rollout | Timeouts by subnet/zone | Policy diff, flow logs |
| Certificate rotation | SSL handshake failure | SAN, CA overlap, secret propagation |
| Password rotation | AMQP `ACCESS_REFUSED` | Secret version, app refresh |
| Operator rolling restart | Refused for a few seconds on one node | Pod readiness, LB backends |
| Storage/PVC failure | Broker fails to boot/listen | Pod events, logs, mount |
| RabbitMQ/Erlang upgrade | Process crash or plugin fails to load | Version matrix/release notes |
| Queue type migration | AMQP channel `PRECONDITION_FAILED` | Actual queue args vs declaration |
| DNS record change | Intermittent refused from an old IP | Resolver cache/TTL/all A records |
| Erlang cookie mismatch | Node fails to join cluster; CLI errors | Cluster logs, distribution ports |
| Resource alarm | Publishing blocked, slow confirms | `alarms`, disk/memory metrics |
| New producer deployment | Wrong vhost/port/profile | Effective config, release manifest |

**A root cause is only a hypothesis until you have before/after change evidence.** A network fault is not always caused by the latest release, though timestamps and diffs narrow down the search quickly.


## 30. Runbook A — Hostname Resolution Fails for RabbitMQ

**Symptoms:** `UnknownHostException`, `Name or service not known`, `NXDOMAIN`, or DNS query timeout.

### Step 1: Isolate from the Right Source

```text
Application: order-worker
Runtime: Kubernetes namespace orders
Configured host: rabbitmq.messaging.svc.cluster.local
Port: 5671
Root cause: UnknownHostException
Timestamp: incident start
```

Use `getent`/`nslookup` from the app Pod or a debug Pod with equivalent DNS policy and network access.

### Step 2: Check the Control Plane

- Does the Service name exist in namespace `messaging`?
- Is CoreDNS running and configured with the right domain/search suffix?
- Is the cluster DNS suffix actually `cluster.local` (can vary by environment)?
- Is the app using an FQDN or a short service name shadowed by its namespace?
- Do A/AAAA DNS records return valid IPs?
- Do Pod `dnsPolicy` and `dnsConfig` have unexpected overrides?
- Is a NetworkPolicy blocking traffic to DNS pods/service?
- Is DNS caching in the JVM/sidecar holding stale records?

### Step 3: Safe Change

Fix the host/namespace/zone record or DNS service configuration through its owner. Do not permanently add `/etc/hosts` entries on every Pod to bypass Kubernetes service discovery; a fixed pod IP can change upon reschedule.

### Step 4: Recovery Criteria

- DNS query succeeds from the app runtime, returning the right Service/LB IP.
- TCP to the **right port** responds.
- TLS/AMQP login succeeds; producers/consumers resume operating.
- Business pending age/backlog decreases and events are reconciled.

**Do not close the incident merely because `nslookup` succeeds.**

## 31. Runbook B — Immediate TCP Connection Refused

**Symptom:** `java.net.ConnectException: Connection refused`.

### Step 1: Capture Evidence

- Host/port and protocol actually used by the app.
- Resolved IP and subnet/zone.
- Error occurring across multiple app instances or a single Pod?
- Result of `nc -vz -w 3` from the same source.
- Listener status and broker startup logs at the same timestamp.
- LB/Service target mapping and health.

### Step 2: Decision Tree

```mermaid
flowchart TD
    A[ECONNREFUSED] --> D{DNS answer correct?}
    D -->|No| DNS[Fix DNS / endpoint inventory]
    D -->|Yes| P{Expected port and protocol?}
    P -->|No| CFG[Fix host/port/TLS config]
    P -->|Yes| L{Broker listener present?}
    L -->|No| BOOT[Inspect startup, crash, bind, cert and storage]
    L -->|Yes| MAP{Same IP:port reachable within broker network?}
    MAP -->|No| NET[Interface bind, local firewall or namespace]
    MAP -->|Yes| PROXY[Inspect Service, LB, proxy or reject policy]
    BOOT --> V[Recover listener safely]
    PROXY --> V
    CFG --> V
    DNS --> V
    NET --> V
    V --> TEST[Retest TCP then TLS then AMQP and SLO]
```

### Step 3: Actions by Cause

| Evidence | Priority Action |
| --- | --- |
| App uses 5672, broker only enables TLS 5671 | Fix client endpoint/TLS; do not re-enable plaintext arbitrarily |
| Broker process crashes before listener starts | Fix boot cause; protect data directory |
| Port 5671 occupied by another process | Resolve listener conflict; do not kill processes arbitrarily |
| Service port maps to wrong `targetPort` | Fix manifest via owner/operator |
| 1/3 LB backend returns refused | Drain/remove bad backend per procedure, investigate that node separately |
| Listener bound to loopback | Fix interface binding on trusted network + firewall |
| Pod not Ready during rolling update | Fix readiness/endpoint reconciliation |
| Firewall REJECT on the path | Fix scoped policy; do not open Internet-wide |

### Step 4: Closure Criteria

TCP connect succeeds **consistently across intended endpoints**; AMQPS/AMQP auth succeeds; worker consumers register; publisher confirms and consumer business commits meet SLO. Any remaining in-doubt events must be reconciled in the outbox/ledger.

## 32. Runbook C — TCP Connect Timed Out

**Symptom:** `java.net.SocketTimeoutException: connect timed out` or Netcat receives no reply within timeout.

### Spotting Differences from Refused

- Refused is typically a fast/active rejection; timeout is a **lack of timely response**.
- Timeout proves neither that a service has a listener nor that it lacks one.
- If ping/ICMP fails, that does not prove TCP failed because many networks block ICMP.
- Only one region/AZ fails → inspect route, NACL, security group, or LB target.
- All endpoints fail from one app namespace → inspect egress/NetworkPolicy/CNI.
- A resource-exhausted node can accept very slowly; check CPU/load, TCP backlog, and alarms.

### Sequence

1. From the app runtime, record DNS A/AAAA and resolved IPs.
2. Test `nc`/`Test-NetConnection` on each IP:port with a timeout.
3. Compare against a **known-good source** under the same network policy if available.
4. Check OS/LB/security-group flow logs and deny events.
5. Check listeners on the target, network interfaces, and routes.
6. Check recent configuration changes or cloud maintenance.
7. Fix the exact hop dropping packets and retest.
8. Once TCP PASSES, proceed to TLS/AMQP/business tests.

### What Not to Do

- Increase `connection-timeout` from 5 seconds to 5 minutes just to mask a broken route.
- Create a reconnect loop running hundreds of times per second.
- Change username/password before TCP even connects.
- Disable NetworkPolicy or security groups cluster-wide because one Pod cannot reach the broker.

## 33. Runbook D — TCP Succeeds but TLS Prevents AMQP Entry

**Symptoms:** `SSLHandshakeException`, `PKIX path building failed`, `wrong version number`, handshake reset, cert hostname mismatch.

### Classification

```text
TCP OK, TLS fail:
  -> port/protocol mismatch
  -> untrusted CA/expired cert/SAN wrong
  -> mTLS client cert/key missing
  -> TLS version/cipher mismatch
  -> proxy termination/passthrough mismatch
  -> broker key/cert mount unreadable or reload not applied

TCP OK, TLS OK, AMQP fail:
  -> credential/mechanism/vhost denial
  -> broker handshake timeout
  -> non-AMQP endpoint behind proxy
  -> stale route/backend/application limits
```

### Safe Test

```bash
openssl s_client \
  -connect rmq.internal:5671 \
  -servername rmq.internal \
  -CAfile /etc/ssl/certs/rabbitmq-ca.pem \
  -verify_return_error </dev/null

# Check listeners declared by the broker:
rabbitmq-diagnostics -q listeners
```

Never put private keys in an issue tracker. For mTLS, run tests from an approved tool with appropriate client credentials while minimizing key copying. If Java reports `PKIX` while OpenSSL succeeds, the two may use **different truststores**; check the Java runtime truststore and configured CA path.

### Post-Fix Verification

1. TLS certificate hostname/CA verification PASSES.
2. AMQP 0-9-1 login PASSES.
3. Publisher confirms/mandatory returns and listener ACK work.
4. Certificate expiration alerts and rotation plan are updated.
5. No clients are left temporarily running insecure `trust-all`.

## 34. Runbook E — AMQP Authentication or Vhost Denied

**Symptom:** `ACCESS_REFUSED` during AMQP startup; login fails even though TCP and TLS are OK.

### Ordered Checks

1. Is the app connecting to the **right environment**, or did DNS point to staging by mistake?
2. Does the vhost exist, and does the user have permissions in that vhost?
3. Did the secret manager provide the right username/password key and version?
4. Has the app loaded the new secret after rotation?
5. Is the RabbitMQ authentication backend healthy?
6. Was the user disabled or its authentication mechanism changed?
7. If using OAuth/JWT, are token expiration/audience/scopes valid?
8. If using mTLS/x509 auth, do SAN/identity mappings match policy?
9. Do broker logs show auth failures at the same timestamp/client IP?
10. Did it pass AMQP connection stage and fail only on passive declare/channel permissions?

### Safe Recovery

- Fix secret reference/identity/vhost permissions within proper scope.
- When rotating passwords, use overlap/dual identities where appropriate to avoid mass disconnects.
- Roll out Java/Spring apps in stages and monitor login successes/denials.
- Do not disable remote `guest` restriction or grant `administrator` to applications.
- Do not set `.*` for all configure/write/read permissions just to bypass errors.
- Do not print passwords/URIs into logs for comparison.

### When Login PASSES but Declare FAILS

The error may be a **channel-level** `ACCESS_REFUSED`/`PRECONDITION_FAILED` due to topology or permissions, different from `connection.close` at login. Inspect `RabbitAdmin`, immutable queue arguments, and topology ownership; do not create a new queue with the same name and different type as a quick fix.

## 35. Runbook F — Broker Restarts, Cluster Risks Losing Quorum

**Symptom:** after a node restart, some clients encounter refused or timeout; other clients log in OK, but publish confirms lag or quorum queues are unavailable.

### Step 1: Check the Failure Scope

- Which nodes are booting, and which are online?
- Which AMQP listeners have opened?
- How many online members does the target quorum queue have, and which node holds the leader?
- Is the offline node holding a critical replica?
- Does the cluster have partitions or memory/disk alarms?
- Were PVC/data dir/node name preserved after pod rescheduling?
- Is a rolling upgrade/operator reconciliation underway?

### Step 2: Prevent Actions That Make Things Worse

- **Stop rolling restarts** if a critical queue has 2/3 members and it is unsafe to stop another node.
- Do not arbitrarily edit the Erlang cookie on a single node.
- Do not reset queue cluster membership or delete PVCs.
- Do not purge backlogged queues.
- Keep producer outbox and consumer idempotency active during reconnection.
- Do not use TCP listener status as the sole measure of quorum.

### Step 3: Recovery

Restore nodes/network/storage/quorum members per the version-specific runbook. Once a majority of members are online, test publisher confirms, consumer ACK-after-business-COMMIT, and backlog draining. Reconcile `IN_DOUBT` attempts using the stable logical event ID.

### Step 4: Completion Criteria

Cluster is stable, queue majority/leader is online; intended AMQP endpoints serve traffic; publisher returns/NACK/`IN_DOUBT` return to baseline; consumers commit successfully and the event ledger has no unexplained IDs.

## 36. Coordination Table Between Development and Operations Teams

| Failing Step | Primary Team | Evidence to Hand Off | Action Out of Scope for That Step |
| --- | --- | --- | --- |
| DNS | Platform/network/K8s owner | Source namespace, FQDN, DNS response, TTL | Do not assign queue migration |
| TCP refused | Broker platform + network/LB | Resolved IP, port, listener/Service mapping, RST | Do not ask DBA to fix transactions |
| TCP timeout | Network/security/CNI | Route, NetworkPolicy, flow logs, affected AZs | Do not reset node/data dir |
| TLS handshake | Platform/security/app | CA fingerprint, SAN, TLS version, redacted logs | Do not disable TLS globally |
| AMQP auth/vhost | IAM/platform/app owner | User alias, vhost, auth failure, secret version | Do not open `guest` remotely |
| Channel declare | Topology/platform/app | Queue type/args, vhost, permission, close reason | Do not delete queue holding data |
| Queue quorum | RabbitMQ/SRE | Per-queue leader/members, node status | Do not restart all nodes |
| Publisher return | Application/topology | Exchange/key/mandatory return, event ID | Do not treat as a TCP issue |
| Consumer processing | Application/DB/downstream | ACK rate, ready/unacked, errors, ledger | Do not purge backlog |

**Escalation may involve multiple teams**, but there must always be a single incident owner/timeline. Avoid repeating state-mutating commands while multiple people are troubleshooting simultaneously.

## 37. One-Page Decision Flowchart for On-Call

```mermaid
flowchart TD
    E[Java/Spring failed to connect] --> ER{Root exception}
    ER -->|UnknownHostException| A[DNS, records, search domains]
    ER -->|ConnectException refused| B[IP, TCP port, listeners, LB]
    ER -->|Connect timeout| C[Network path, DROP, security policy]
    ER -->|SSLHandshakeException| D[TLS CA/SAN/mTLS/protocol]
    ER -->|AMQP ACCESS_REFUSED| F[User, password, vhost, auth backend]
    ER -->|Channel error after login| G[Queue type, declarations, permissions]
    ER -->|Connect OK but publish fail| H[Quorum, alarms, routing, confirms]
    A --> RET[Retest from affected runtime]
    B --> RET
    C --> RET
    D --> RET
    F --> RET
    G --> RET
    H --> RET
    RET --> DONE[Check consumer ACK after business COMMIT + SLO]
```

If the on-call engineer does not know the root cause, do not label it "RabbitMQ refused" and restart. Record the exact error text and classify it into a branch based on evidence.

## 38. Monitoring to Detect Failures Before Users Report Them

Multi-layer monitoring:

| Metric / Observation | Source | Meaning |
| --- | --- | --- |
| DNS resolution time/error | App/client synthetic monitor | Hostname fails to resolve / slow |
| TCP connect failure by category | App-side telemetry | Refused vs timeout per endpoint |
| TLS handshake failures | Java/Proxy/Broker logs | CA/cert/protocol/mTLS |
| AMQP authentication failures | RabbitMQ logs/Management/API if available | Wrong user/vhost/token |
| Connections opened/closed rate | RabbitMQ + app | Connection churn/reconnect storm |
| Active AMQP listeners | RabbitMQ diagnostics/health | Configured ports are listening |
| Node restarts/crashes | Systemd/K8s/operator | Startup or rollout instability |
| Queue ready/unacked, consumers | RabbitMQ queue metrics | Downstream throughput/backlog |
| Per-queue quorum online members | RabbitMQ quorum health or controlled collector | Data-plane queue availability |
| Publisher confirm timeouts/returns | Producer metrics | Publish/routing reliability |
| Consumer commit/ACK latency | App + broker metrics | End-to-end processing |
| Prometheus `up` | Scrape target | **Metrics exporter reachable**, does not prove AMQP healthy |

### Sample Custom Application Counters

```text
app_rabbitmq_connection_attempts_total{
  service="orders-producer",
  environment="prod",
  stage="tcp|tls|amqp",
  result="success|refused|timeout|dns_error|tls_error|auth_error"
}

app_rabbitmq_publish_outcomes_total{
  outcome="confirmed_routed|nacked|returned|in_doubt"
}
```

These metric names are **illustrative application-instrumented examples**, not built-in RabbitMQ exporter series. Labels `stage`/`result` have small value sets; **never attach raw hostnames containing tenant IDs, event IDs, passwords, or exception messages** as labels.

### PromQL Example for Connection Failure Ratio

```promql
sum by (service, environment) (
  rate(app_rabbitmq_connection_attempts_total{
    result=~"refused|timeout|dns_error"
  }[5m])
)
/
clamp_min(
  sum by (service, environment) (
    rate(app_rabbitmq_connection_attempts_total[5m])
  ),
  0.001
)
> 0.05
```

This is an **illustrative 5% threshold**; add a minimum-traffic condition and appropriate `for` window per SLO to avoid noise on a single attempt. If scraping fails, series may vanish; configure a separate alert for telemetry targets.

### Do Not Alert on a "TCP Refused" Ratio While Ignoring Business Impact

During a controlled rolling restart, a few failed attempts may be acceptable if clients reconnect and the business SLO still holds. Conversely, a 1% error rate on a critical payment flow may still warrant paging. Combine latency/error budget, unpublished outbox age, and oldest pending event age to choose severity.

## 39. Commands and Tests That Commonly Mislead Results

| Command / Action | Appropriate Use | Misleading Conclusion to Avoid |
| --- | --- | --- |
| `ping rabbitmq.internal` | Check ICMP/resolution depending on env | "ICMP fail → TCP 5671 fail" |
| `nslookup` | Check DNS from the calling source | "DNS PASS → broker has booted" |
| `nc -z host 5671` | TCP connect handshake | "TCP PASS → auth/quorum OK" |
| `openssl s_client` | TLS certificate/handshake | "TLS PASS → AMQP accepted" |
| `curl http://host:15672` | HTTP Management endpoint | "HTTP PASS → AMQP 5672 OK" |
| `rabbitmq-diagnostics ping` | Erlang node reachable for CLI | "Java app from another namespace will connect OK" |
| `rabbitmq-diagnostics listeners` | Broker listener state | "LB mapping and network path are right" |
| `kubectl get pods` | Container/pod lifecycle | "Queue majority and consumer processing work" |
| `kubectl get svc` | Service mapping | "Service has ready endpoints" |
| `kubectl get endpointslice` | Backend discovery | "Client TLS/AMQP handshake is OK" |
| `rabbitmqctl cluster_status` | Node membership/status | "All queues have full quorum members" |
| `rabbitmq-queues quorum_status` | Queue quorum membership/leader | "No producer is in-doubt" |
| Java `factory.newConnection()` | AMQP login/session | "Messages reached the right queue" |
| Publisher confirm | Broker confirm per contract | "Consumer business effect committed" |

**Progress from cheap/read-only checks to deeper checks with side effects**, collecting evidence before altering configuration.

## 40. Controlled Hands-On Practice: Reproducing Each Error Type

**Mandatory environment:** A **dedicated RabbitMQ lab**, dedicated vhost/queues, and test applications without real data. Never use production accounts, modify DNS/firewall/pods on a shared cluster, or run unapproved chaos tests in production.

### Preparation

- A lab RabbitMQ broker with plaintext listener 5672 or TLS 5671 configured.
- A Java or Spring Boot producer and a test consumer.
- An exchange `diag.events`, queue `diag.q`, binding key `diag.test`.
- Two test hostnames: valid hostname and intentionally non-existent hostname.
- Tools `getent`/`nslookup`/`nc` or PowerShell, RabbitMQ diagnostics, and logs.
- Stable logical event message IDs, consumer dedup ledger, publisher confirms, and manual/Spring AUTO ACK.
- Redacted logging with no passwords/PII.

### Scenario 1 — DNS Failure

1. Configure a non-existent test hostname, e.g., `rmq-does-not-exist.invalid`.
2. Run the Java diagnostic once; record the root cause.
3. Verify `getent`/`nslookup` from the container.
4. Fix the endpoint with the real hostname; confirm transition from DNS FAIL to TCP test.

**Expected:** name resolution failure; no AMQP frames sent. No need to touch broker credentials.

### Scenario 2 — TCP Refused Because Port Has No Listener

1. In the lab only, pick a port **not listened on by the broker**, e.g., `rabbitmq.lab:5689`.
2. Run `nc` and Java `Socket.connect`.
3. Use `rabbitmq-diagnostics listeners` to prove 5689 is absent.
4. Fix the port and retest TCP and AMQP.

**Expected:** usually `Connection refused` (firewalls/infrastructure may turn it into a timeout); not `ACCESS_REFUSED`.

### Scenario 3 — TCP Timeout

1. In an authorized lab, configure a **scoped** NetworkPolicy/firewall blocking only the path to the broker in DROP mode.
2. Record time-to-failure and compare against refused.
3. Restore the policy; verify the route works.
4. Never disable NetworkPolicy cluster-wide.

**Expected:** client connect timeout per infra/OS; do not assume every network always returns the same exception.

### Scenario 4 — TLS/Plaintext Mismatch

1. Connect with a TLS client to lab plaintext port 5672.
2. Record the TLS error and server logs.
3. Switch to TLS listener 5671 with a valid certificate/truststore.
4. Verify with `openssl s_client` and then AMQP login.

**Expected:** TLS handshake error on the misconfigured port; never enable `trust-all` to hide a mismatch.

### Scenario 5 — AMQP Login Denied

1. Use a lab user with a wrong password or an unauthorized vhost.
2. Verify DNS/TCP/TLS still PASS.
3. Read AMQP auth failure logs without logging the password.
4. Fix user/permissions within proper scope; retest login and routing.

**Expected:** auth/vhost error **after** TCP is established; not connect refused.

### Scenario 6 — Broker Not Ready After Restart

1. Restart a **single-node lab broker** or an approved staging node.
2. Observe process/container status, `listeners`, logs, and TCP probes over time.
3. Record the duration from process start to first successful AMQP login.
4. Check producer recovery/backoff and consumer registration.
5. For a staging quorum cluster, stop a node only if proven safe; never proceed without a runbook.

**Expected:** temporary refusals/timeouts before listener startup, followed by recovery; do not expect business SLA solely from Pod Running.

### Scenario 7 — AMQP OK but Queue Unavailable

1. In a staging cluster only, stop enough quorum members of the test queue to lose majority **under an approved recovery plan**.
2. Verify TCP/AMQP login may still PASS on some nodes.
3. Observe publisher confirm outcomes, queue/quorum status, and consumer behavior.
4. Restore majority and reconcile messages/event IDs.
5. Never run reset/force recovery in this exercise.

**Expected:** clarifies the difference between broker listener availability and queue availability.

### Scenario 8 — Kubernetes Wrong Service targetPort

1. In a lab namespace, create a test Service with a `targetPort` that has no listener.
2. Inspect DNS/EndpointSlice and `nc`.
3. Fix `targetPort` to match the listener; verify the client.
4. Never modify an operator-managed production Service.

**Expected:** DNS may PASS while TCP FAILS due to mapping; the cause is not the Java password.

## 41. Acceptance Matrix for Each Test

| Test | DNS | TCP | TLS | AMQP | Queue/Business | Expected |
| --- | --- | --- | --- | --- | --- | --- |
| Healthy plaintext lab | PASS | PASS | N/A | PASS | PASS | Publish/consume test succeeds |
| Unknown hostname | FAIL | Not reached | Not reached | Not reached | Not reached | `UnknownHostException` |
| Wrong non-listening port | PASS | Refused or infra timeout | Not reached | Not reached | Not reached | `ConnectException`/timeout |
| Firewall DROP | PASS | Common timeout | Not reached | Not reached | Not reached | Network diagnosis |
| TLS to plaintext port | PASS | PASS | FAIL | Not reached | Not reached | Handshake fail |
| Untrusted server CA | PASS | PASS | FAIL | Not reached | Not reached | PKIX/verify fail |
| Bad password | PASS | PASS | PASS if used | FAIL | Not reached | `ACCESS_REFUSED` |
| Wrong vhost permission | PASS | PASS | PASS if used | FAIL | Not reached | Access denied |
| Queue declaration mismatch | PASS | PASS | PASS if used | Login PASS | FAIL at channel | `PRECONDITION_FAILED` |
| Missing quorum queue majority | PASS | PASS | PASS if used | Login may PASS | Queue unavailable | Confirms/processing failure |
| Wrong binding with mandatory | PASS | PASS | PASS if used | PASS | Unroutable | `basic.return` |
| Broker startup incomplete | PASS per DNS | May fail | Not reached | Not reached | Not reached | Startup evidence |
| Stale DNS one backend | PASS, wrong/stale IP | Intermittent fail | Variable | Variable | Variable | Per-IP diff |

Do not force every test to produce the exact same exception; network/CNI/runtime differences can cause different connection rejections when a port is not ready. Base conclusions on **which layer PASSES and which layer FAILS**, not solely on the exception name.

## 42. Trace-Based Troubleshooting Exercises

### Scenario A

```text
Application:
  java.net.ConnectException: Connection refused

DNS:
  rabbitmq.internal -> 10.10.0.21

TCP:
  nc -vz 10.10.0.21 5672 -> refused
  nc -vz 10.10.0.21 5671 -> succeeded

Broker:
  listeners -> AMQP TLS on 5671 only
```

**Analysis:** port/TLS scheme mismatch, not DNS or password. Fix the app to use AMQPS on port 5671 with proper CA trust/hostname verification. Then verify AMQP login and business flow.

### Scenario B

```text
Application:
  ACCESS_REFUSED - Login was refused ...

DNS:
  PASS
TCP 5671:
  PASS
TLS:
  PASS

Change:
  AMQP password rotated 8 minutes earlier
  App pod was not restarted/reloaded
```

**Analysis:** the app likely still holds old credentials on reconnect. Verify secret reference/version and auth logs, then roll out pods sequentially per the overlap plan. Do not open the Management port or alter the firewall.

### Scenario C

```text
Pods:
  RabbitMQ pod A Running but not Ready
  RabbitMQ pod B Running and Ready
  RabbitMQ pod C Pending due to PVC attach error

Cluster:
  orders.created.q quorum 3 members
  only B online

Spring:
  newConnection() may succeed on B
  publish confirm times out
```

**Analysis:** not a general TCP refusal, but a queue lacking majority where storage/node readiness needs restoration. Do not restart B or delete C's PVC. Restore members/majority and reconcile events.

### Scenario D

```text
Windows laptop:
  Test-NetConnection rabbitmq.local -Port 5672 -> True

Production pod:
  UnknownHostException: rabbitmq.local
```

**Analysis:** the laptop and pod have different DNS/networks. Inspect FQDN/namespace/resolver inside the Pod; succeeding from a laptop does not prove the application cluster environment is equivalent.

### Scenario E

```text
AMQP login: PASS
Passive queue declare: NOT_FOUND
Publisher confirm: ACK
Mandatory publish: RETURNED
```

**Analysis:** topology/routing issue, not DNS/TCP/TLS. A message that fails to route to a valid queue may still be publisher-confirmed ACK by the broker yet returned under the mandatory contract. Fix exchange/binding/queue and retain the outbox; do not mark the business transaction successful without proof.

## 43. Self-Check Questions

1. Why is TCP `ECONNREFUSED` different from AMQP `ACCESS_REFUSED`?
2. At which layer does `UnknownHostException` occur?
3. What do SYN, RST, and timeout signify in TCP?
4. Why can a middlebox/LB cause `Connection refused` even when RabbitMQ did not emit RST directly?
5. Why is testing DNS from a laptop insufficient for an application running in Kubernetes?
6. What is the difference between `getent` and `dig` when `/etc/hosts` has a mapping?
7. How can A/AAAA records cause intermittent failures?
8. Where does `localhost` point inside a Docker app container?
9. Why cannot `rabbitmq:15672` be used as an AMQP endpoint?
10. How do port 5671 and port 5672 differ?
11. Which port does the RabbitMQ Prometheus plugin typically use?
12. Why does `nc -vz` success not confirm AMQP user login?
13. Why does `openssl s_client` success not confirm a queue has majority?
14. How does `listeners.tcp = none` affect a client still using 5672?
15. Can a listener bound only to `127.0.0.1` accept connections from another VM?
16. If `rabbitmq-diagnostics ping` PASSES, is a Java app from another Pod guaranteed to connect?
17. What symptom appears in startup logs when a port is already occupied by another process?
18. How does Docker `ports` host:container mapping differ from service DNS?
19. What does a wrong Service selector in Kubernetes do to EndpointSlice?
20. How do Pod `Running` and `Ready` differ?
21. Why can a NetworkPolicy produce either a timeout or refused depending on implementation?
22. When an LB has three targets and one fails, how should you test?
23. Why cannot `SSLHandshakeException` be solved by changing the AMQP password?
24. How do you distinguish a trusted CA issue from a SAN hostname mismatch?
25. How does terminating TLS at the LB differ from TCP passthrough?
26. Why is default `guest` unsuitable for remote clients?
27. How do AMQP `connection.close` and `channel.close` differ in timing/error?
28. At which layer does `RabbitAdmin` auto-declare lacking `configure` fail?
29. Why can a quorum queue lose majority while the TCP listener remains open?
30. Does a publisher confirm ACK prove the consumer COMMITTED?
31. Why are `mandatory=true` and `basic.return` needed when verifying routing?
32. Can Spring Boot `addresses` cause `host/port` in another file to be ignored?
33. Can Spring `@RabbitListener` fail to run even when HTTP actuator health returns 200?
34. Does increasing retry frequency infinitely help a restarting broker recover?
35. What kind of failure is AMQP heartbeat designed to detect?
36. Why must connect timeout and AMQP handshake timeout be distinguished?
37. When certificate/credential rotation occurs, which artifacts should be compared?
38. Why must a PVC never be deleted to "reset connections" in RabbitMQ?
39. Should an incident be closed when TCP connect is OK or when business SLO and data reconciliation have recovered?
40. Which metric categories help classify DNS/TCP/TLS/AMQP failures?

## 44. Key Takeaways

**"RabbitMQ connection refused" is not a complete diagnosis.** Identify the **earliest failing layer** and use the appropriate probe:

- **DNS:** hostname does not resolve or returns wrong/stale IP → `UnknownHostException`, `NXDOMAIN`, `SERVFAIL`.
- **TCP:** IP exists but port has no listener/active reject → `ECONNREFUSED`; no timely reply → `connect timed out`.
- **Port/protocol:** 5672 is typically AMQP plaintext, 5671 is typically AMQP over TLS; 15672 is HTTP Management, not AMQP.
- **TLS:** TCP succeeds but handshake fails → check CA/SAN/hostname, certificate expiry, mTLS, cipher, and proxy termination.
- **AMQP:** TCP/TLS succeeds but broker rejects login/vhost or channel declaration → check user, permissions, credentials, queue type, and close reason.
- **Broker readiness:** container Running, TCP listener, and AMQP login **do not guarantee** quorum queue availability, routing, publisher confirms, or consumer business COMMIT.
- **Application:** Java/Spring AMQP needs controlled reconnect/backoff, `IN_DOUBT` handling, publisher confirms/mandatory returns, ACK after business COMMIT, and idempotency.

Run checks from **the same network source as the failing application**, record hostname, resolved IP, port, protocol, timestamp, and root exception, then compare against listeners, Pod/Service/EndpointSlice, LB/firewall, TLS, and RabbitMQ logs. **Never reset the cluster, purge queues, delete PVCs, open `guest` remotely, or disable TLS verification** just to make a check turn green. Recovery is complete only when **connectivity, message flow, and business SLO** are all verified.

## Official References

### RabbitMQ

- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Troubleshooting Network Connectivity](https://www.rabbitmq.com/docs/troubleshooting-networking)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)

### Java, Spring, and Kubernetes

- [Java SE — Socket API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/Socket.html)
- [Java SE — InetAddress API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Pod Lifecycle / Conditions](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
