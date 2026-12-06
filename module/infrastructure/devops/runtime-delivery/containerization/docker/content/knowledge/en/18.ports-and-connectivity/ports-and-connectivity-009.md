# Diagnosing Port Conflicts, Connection Refused, and Connection Timeouts

A service running in Docker may fail with `port is already allocated` right at startup, while another client receives `Connection refused` or `Connection timed out` when calling an API. These three messages **do not describe the same problem**. They occur at different stages along the connection path, so each requires distinct checks and fixes.

- **Port conflict / bind failure:** Docker Engine or the application cannot claim the port/IP it wants to listen on.
- **Connection refused:** an attempt to open a TCP connection to the target address/port receives a prompt rejection signal, typically because nothing is listening or a firewall actively rejects it.
- **Connection timed out:** the client fails to complete a connection phase or receive a complete response within its deadline. You must determine whether **the timeout occurred during DNS, TCP connect, TLS, or HTTP response**.

Within the **Ports and Connectivity** chapter of the Docker module, this lesson provides an evidence-based diagnostic workflow for Docker Engine, Dockerfiles, user-defined bridges, Docker Compose, and CI/CD pipelines, linking to resource controls, logging, security, and operations. The goal is finding the **first failing layer** rather than guessing by changing ports, opening firewalls, or running privileged containers.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **host IP**, **host port**, **container IP**, **container port**, and `localhost` by network namespace.
2. Read `docker run -p` and Compose `ports:` syntax, and inspect published ports with `docker ps`, `docker port`, and `docker inspect`.
3. Separate **host port already in use** errors from **wrong bind address/port inside the container**.
4. Read `curl -v`, `--connect-timeout`, and `--max-time` outputs, and distinguish a TCP connect timeout from an HTTP response timeout.
5. Inspect networks, DNS, firewalls, port listeners, and application health in a non-destructive order.
6. Reproduce all three scenarios with isolated labs without altering firewalls or sending traffic to random external IPs.
7. Understand environment limits across Linux, Docker Desktop on Windows/macOS, remote Docker contexts, and proxies.
8. Propose safe fixes for Compose/production without accidentally exposing databases, admin APIs, or secrets.

## 1. Connection Model: What Does a Request Traverse?

Consider Nginx in a container listening on port `80` and published as `127.0.0.1:18090:80` on the host. This is **illustrative syntax—do not run it yet**; Lab A in Section 6 creates this exact container **once** so the port stays free prior to the exercise:

~~~bash
docker run -d --name ports-lab-first \
  -p 127.0.0.1:18090:80 \
  nginx:alpine
~~~

In Bash/zsh, `\` continues a command across lines; in PowerShell, enter the `docker run` command on **one line** or use PowerShell's own line-continuation syntax.

~~~mermaid
flowchart LR
    H["HTTP client on host\n127.0.0.1:18090"] --> P["Docker publish / NAT / proxy\nhost port 18090"]
    P --> B["Container IP on bridge\ncontainer port 80"]
    B --> L["Nginx listening\n0.0.0.0:80"]
    C["Other container on same bridge"] -->|"http://CONTAINER_IP:80\nif network policy allows"| B
~~~

In a real request, the path can also involve DNS, TCP handshake, TLS handshake, reverse proxies, HTTP routing, and the application. **Where it fails dictates how to check it.** Never jump to "Docker networking is broken" from an arbitrary HTTP error.

| Location | Example | Purpose |
| --- | --- | --- |
| Host address | `127.0.0.1` | Restricts host connections to loopback per publish config |
| Host port | `18090` | TCP port published by Docker on the host/backend |
| Container address | Bridge IP; can change | Forwarding target into the container |
| Container port | `80` | Port the application actually listens on |
| App bind address | `0.0.0.0:80` or `127.0.0.1:80` | Controls which interfaces inside the **container** accept connections |
| Internal DNS name | `web`/`api` on user-defined bridge | Lets other containers locate endpoints without hardcoding IPs |

### 1.1. The `EXPOSE` Instruction Does Not Open a Host Port

A Dockerfile may contain:

~~~dockerfile
EXPOSE 8080
~~~

`EXPOSE` records only **metadata** about the port the app expects to use. It creates no socket, forces no process to listen, and does not publish a host port. For the host to reach a service on a bridge, you usually need `docker run -p` or Compose `ports:`; **containers on the same user-defined bridge** can normally connect using service name and container port without publishing.

Conversely, an app can listen on port `8080` even if the Dockerfile omits `EXPOSE 8080`. To verify active ports, observe the running app and network behavior, not just the Dockerfile.

### 1.2. Host Localhost Differs from Container Localhost

Each container on a bridge has its own network namespace:

- `127.0.0.1:8080` **inside** container `api` is `api`'s loopback.
- `127.0.0.1:8080` **inside** container `frontend` is `frontend`'s loopback, not automatically forwarded to `api`.
- `127.0.0.1:18090` **on the host** is the published endpoint if Docker published that IP and port.
- From container `frontend` on the same user-defined bridge, call `http://api:8080` instead of the host-published port.

This matters especially when an app binds only `127.0.0.1` inside the container. Even though Docker published `18090:8080`, requests forwarded to **container IP:8080** fail because the listener accepts internal loopback only.

### 1.3. TCP Differs from HTTP, TLS, and DNS

An HTTP/TLS connection typically goes through:

~~~mermaid
flowchart TD
    A["Client has hostname URL"] --> B["DNS: look up IP"]
    B --> C["TCP: SYN / SYN-ACK / ACK"]
    C --> D{"Using HTTPS?"}
    D -->|Yes| E["TLS handshake, verify certificate"]
    D -->|No| F["Send HTTP request"]
    E --> F
    F --> G["Server processes and returns HTTP response"]
~~~

**DNS errors** like `Could not resolve host` or `getaddrinfo ENOTFOUND` happen before any TCP connection to the intended IP. **TCP connect errors** like `Connection refused` or `Connection timed out` are not HTTP `404`/`500`. **TLS errors** like `certificate verify failed` happen partway through connecting. **HTTP 503** proves you received an HTTP response from some component, even if the backend behind it is not ready.

## 2. When Docker Reports a Port Conflict: The Error Is in Host Binding

A common error during container creation:

~~~text
Bind for 0.0.0.0:8080 failed: port is already allocated
~~~

Or:

~~~text
driver failed programming external connectivity ... bind: address already in use
~~~

These are sample messages; exact phrasing varies by Docker version and network backend. The error usually occurs because **another process or container already holds that host IP:port**, or there is a host port allocation conflict. It does not normally mean the port **inside the container** is occupied.

### 2.1. One Host Port Cannot Normally Serve Two Identical Listeners

These two containers both ask for `127.0.0.1:18090` on the same Docker Engine:

~~~bash
docker run -d --name ports-lab-first -p 127.0.0.1:18090:80 nginx:alpine
docker run -d --name ports-lab-conflict -p 127.0.0.1:18090:80 nginx:alpine
~~~

Once the first container claims the port without special sharing mechanisms, the second command is expected to fail. **This is an intentional experiment**, not a prompt to forcefully stop the first container.

However, two containers can share the **same container port** with **different host ports**:

~~~bash
docker run -d --name ports-lab-second -p 127.0.0.1:18091:80 nginx:alpine
~~~

`ports-lab-first` and `ports-lab-second` both listen independently on **container port 80** because they sit in separate network namespaces. What differs is `18090` vs. `18091` on the host side.

On a standard Engine, the host IP also determines conflicts: binding `127.0.0.1:18090` and binding another host IP can coexist **depending on interfaces, publish rules, and Docker implementation**. By contrast, wildcard binding `0.0.0.0:18090` typically conflicts with a listener using the same port on a matching IPv4 interface. For IPv6 (`::`), dual-stack, and proxies, check actual Engine behavior instead of guessing from IP strings.

### 2.2. Distinguishing a Container Holding the Port vs. a Host Process

A host port may already be claimed by:

1. Another container publishing that port.
2. A web server or process running directly on the host.
3. A reverse proxy, dev service, IDE, VPN/proxy, or other application.
4. Network forwarding or a daemon backend listener not yet cleaned up or governed by its own policy.

First check Docker mappings:

~~~bash
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
docker ps -a --filter name=ports-lab
docker port ports-lab-first
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-lab-first
~~~

If the port does not appear in `docker ps`, that **does not prove** the host port is free; a non-Docker process on the host can still own it. Also distinguish Running containers from Created/Exited containers left behind when Docker failed during network setup.

### 2.3. Checking Processes Listening on the Host

On Linux, use corresponding socket tools:

~~~bash
sudo ss -lntp '( sport = :18090 )'
sudo lsof -nP -iTCP:18090 -sTCP:LISTEN
~~~

Not every host has `lsof`, and `ss` details depend on permissions. On Docker configurations using NAT/iptables/nftables, a published port may not correspond to a `docker-proxy` process visible in `ss`. Always combine **Docker inspect** with host socket/firewall checks rather than relying on one tool.

On Windows PowerShell (with appropriate privileges):

~~~powershell
Get-NetTCPConnection -LocalPort 18090 -State Listen -ErrorAction SilentlyContinue
Get-Process -Id 1234
~~~

`1234` is an **example PID**; replace it with the real `OwningProcess` returned by `Get-NetTCPConnection`. Windows also provides `netstat -ano` and Resource Monitor. When Docker Desktop runs a VM/backend, host results may not display all network forwarding the way Linux Engine does; cross-check with Docker CLI.

On macOS:

~~~bash
lsof -nP -iTCP:18090 -sTCP:LISTEN
~~~

**Never kill a process by PID before knowing what it is.** If another service serves live traffic, pick another host port, put a reverse proxy in front, or coordinate a maintenance window rather than killing processes blindly.

### 2.4. Resolving a Host Port Conflict

Three common paths:

- **Keep the existing service, change the new service's host port:** e.g., from `18090:80` to `18092:80` if the new port is free.
- **Use a reverse proxy:** have only the proxy publish `80`/`443` and route by hostname/path to backend containers using service names on an internal network.
- **Free the port properly:** identify the owner and stop/reconfigure the old service only with authorization and a plan, without breaking other services.

You do not need to change Nginx's container port `80` just because host port `18090` is occupied. Port mapping allows **the host port to differ from the container port**.

## 3. Connection Refused: Where Was It Rejected?

In TCP/IP, a client sends SYN to open a connection. If the destination **actively refuses**, the client can receive a TCP RST and immediately report `Connection refused`/`ECONNREFUSED`. This typically occurs when no process listens on **that destination address and port** or a firewall applies a reject rule.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as Target address/port
    C->>S: SYN
    S-->>C: RST (no listener / reject)
    Note over C: ECONNREFUSED / Connection refused
~~~

This is a simplified diagram for standard TCP connections. Port-forwarding/proxy implementations may surface errors differently if Docker accepts the connection on the host yet cannot reach a listener inside the container.

### 3.1. Common Causes

| Scenario | Observable symptom | How to verify |
| --- | --- | --- |
| App not started or crashed | Refused on target port | `docker ps -a`, `docker logs`, exit code |
| App bound the wrong port | Refused when calling old configured port | Startup logs, `PORT` env var, socket listener |
| App bound `127.0.0.1` instead of `0.0.0.0` | Calling container IP from another network fails | Check listen address config inside container |
| Host called an unpublished port | Refused or other network error | `docker port`/`inspect` |
| Container used `localhost` to call another container | Refused from inside the client container itself | Verify network namespace; call right service name |
| Container restarting / crash-looping | Intermittent connectivity, may be refused | `docker events`, restart count, health/logs |
| Firewall actively rejecting | Prompt refusal | Check policy and logs from authorized environment |
| Port forwarding to container port without listener | Refused, reset, or empty reply depending on backend | Check publish mapping **and** listener |

**Do not conclude a host port conflict exists just because a client receives refused.** Port conflicts prevent a **service from binding at startup**, whereas refused means **a client connected to an endpoint with no accepting listener**.

### 3.2. Application Bind Address Is Critical

For example, a Node.js or Python app inside a container can bind:

~~~text
127.0.0.1:3000    # accepts loopback inside this container only
0.0.0.0:3000      # accepts across IPv4 interfaces of the container
~~~

If Docker publishes `127.0.0.1:18093:3000` on the host, connections route to container IP:3000; an app bound only to container loopback may reject them. Configure the app to bind `0.0.0.0` when **other containers or published ports** need access, while restricting the **host publish address**, network membership, and authentication to avoid widening the attack surface.

**Two separate bind layers:** `0.0.0.0` inside the container lets the app accept bridge traffic; `127.0.0.1` in `-p 127.0.0.1:18093:3000` restricts how the host exposes the service. They do not contradict each other.

### 3.3. Inspect the Listener, Not Just `EXPOSE`

When tools exist inside the container:

~~~bash
docker exec APP_CONTAINER sh -c 'ss -lnt 2>/dev/null || netstat -lnt 2>/dev/null || echo "No listener tool available"'
docker logs --tail 100 APP_CONTAINER
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' APP_CONTAINER
~~~

Replace `APP_CONTAINER` with the real name. Not every image includes `sh`, `ss`, or `netstat`; for `scratch`/distroless images, use logs, metrics, health endpoints, or an approved debug container instead of installing tools into production images.

In Compose, also inspect `command`, `entrypoint`, the `PORT` env var, and app config. Many frameworks default to `127.0.0.1` in development, which breaks bridge accessibility inside containers.

## 4. Timeout: Identify Which Phase Ran Out of Time

"Timeout" is not one single error. A client may wait on DNS, TCP handshake, TLS handshake, first HTTP bytes, or the full response body. Application clients also enforce separate timeouts for connection pools, socket reads, database queries, request handling, or health checks.

~~~mermaid
flowchart TD
    A["Client starts request"] --> B["DNS lookup"]
    B --> C["TCP connect"]
    C --> D["TLS handshake if HTTPS"]
    D --> E["Send request"]
    E --> F["Wait for response headers"]
    F --> G["Read response body"]
    B -.-> T1["DNS timeout"]
    C -.-> T2["Connect timeout"]
    D -.-> T3["TLS handshake timeout"]
    F -.-> T4["Response / read timeout"]
    G -.-> T5["Transfer / total timeout"]
~~~

### 4.1. TCP Connection Timeout

At the TCP layer, the client sends SYN and **receives neither SYN-ACK nor a terminal error** before its deadline. Examples include a firewall **DROP** rule, a route to an unreachable IP range, a broken network path, a dropped VPN, or an unpermitted security group. Clients usually retransmit SYN per TCP policy, making connect timeouts take noticeably longer than active refusals.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Network path / firewall DROP
    participant S as TCP server
    C->>N: SYN
    Note over N: Packet dropped or lost
    C->>N: SYN retransmission
    Note over C: Connect deadline expires
    C--xS: TCP connect incomplete
~~~

A TCP connection timeout **is not enough to prove a firewall is dropping packets**. The host could have the wrong IP, broken routing, overlapping subnets, a powered-off server, stale DNS, or an overloaded service failing to complete handshakes. Check DNS/routes, TCP state, and logs on both sides if permitted.

### 4.2. HTTP Response Timeout

TCP may already be connected and the HTTP request sent, yet the app **takes too long to process** or a reverse proxy fails to forward enough data before the deadline. Here the fault is not "port closed," but **post-connect application processing**.

Examples:

- Backend waiting on a locked database query or slow downstream dependency.
- Requests queued due to CPU/RAM exhaustion or full thread/connection pools.
- Reverse proxy waiting on an upstream whose processing exceeds proxy timeout.
- Server sent headers, then streamed the body too slowly and hit the total request deadline.
- Client timeout set lower than the allowed work duration.

Before increasing timeouts, examine root causes and resource limits. Raising `--max-time` or proxy timeouts might let requests finish without **fixing** bottlenecks, deadlocks, or failing services.

### 4.3. DNS, TLS, and HTTP Have Distinct Errors Too

| Stage | Symptom | Investigation step |
| --- | --- | --- |
| DNS | `Could not resolve host`, `ENOTFOUND` | Hostname/service name, Docker network, resolver, DNS logs |
| TCP connect | `Connection refused` | Listener, right IP:port, bind address, reject policy |
| TCP connect | `Connection timed out` | Routes, firewall DROP, network reachability, proxy |
| TLS handshake | `SSL connection timeout` or handshake failure | Certificate/SNI, proxy, TLS termination, system clock |
| TLS verification | `certificate verify failed`, `x509` | CA trust, SANs, chain, clock; never disable verify |
| HTTP headers/read | `Operation timed out`, upstream timeout | App logs, CPU/RAM, dependencies, reverse proxy, request trace |
| HTTP response | `502 Bad Gateway` | Proxy responded; upstream errored or connection failed |
| HTTP response | `504 Gateway Timeout` | Gateway/proxy timed out waiting on upstream |
| HTTP response | `503 Service Unavailable` | Service unready or overloaded per server logic |

HTTP `502/503/504` proves **some HTTP component generated a response**, not necessarily that the final backend received the request. Determine whether the response came from ingress, reverse proxy, API gateway, or app, and read its logs/traces.

### 4.4. `curl --connect-timeout` and `--max-time`

Curl offers two handy flags to separate phases:

~~~bash
curl -v --connect-timeout 2 --max-time 8 http://127.0.0.1:18090/
~~~

`--connect-timeout 2` caps the **connection phase** (covering connection steps curl performs, such as DNS/TCP and TLS where applicable). `--max-time 8` caps the **entire transfer**. Do not describe `--connect-timeout` as "waiting solely for SYN for exactly two seconds" in every scenario.

When a timeout hits:

- If verbose output never prints `Connected to ...` and reports the connect deadline, check DNS/TCP/proxy first.
- If it already connected and sent the HTTP request while waiting on the response, inspect the app, reverse proxy, and backend.
- Curl's output reflects only **this curl client's** connection; if traffic passes through a service mesh, proxy, or load balancer, trace the full path.

You can print curl timing metrics:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 10 http://127.0.0.1:18090/
~~~

This is a Bash/zsh example; in PowerShell, enter it on **one line**, invoke `curl.exe`, and replace `/dev/null` with the Windows null device (typically `NUL`). For plain HTTP without TLS, `time_appconnect` is normally 0; each value is cumulative elapsed time from the start of the request as defined by curl, not independent intervals to sum. If the request fails early, later timings may be 0 or incomplete.

### 4.5. Do Not Ping/SYN Random "Blackhole" IPs to Simulate Timeouts

Some guides suggest sending SYN packets to an arbitrary Internet IP to force a timeout. That is non-deterministic, generates unwanted external traffic, and does not reflect Docker networking. In this lesson, we **do not** alter host firewalls and **do not** scan third-party IPs. The timeout lab uses an intentionally slow HTTP server on loopback: that demonstrates a **response timeout**, not a TCP connect timeout. For real connect timeouts, analyze in an authorized test environment with controlled DROP/ACL rules.

## 5. Layer-by-Layer Diagnostic Process, Not Guesswork

A practical sequence:

~~~mermaid
flowchart TD
    A["Request failed"] --> B{"Did docker run/Compose create the container?"}
    B -->|No, bind/port allocated| C["Check host IP:port already in use"]
    B -->|Yes| D["docker ps -a + logs + inspect"]
    D --> E{"Container running and app ready?"}
    E -->|No| F["Fix startup/crash/health/resources"]
    E -->|Yes| G["Check client calls right endpoint"]
    G --> H{"DNS resolves?"}
    H -->|No| I["Fix network membership/name/DNS"]
    H -->|Yes| J{"TCP connect completes?"}
    J -->|Refused| K["Check listener, bind, port, REJECT"]
    J -->|Timeout| L["Check route, DROP, firewall, proxy"]
    J -->|Yes| M{"TLS/HTTP succeeds?"}
    M -->|TLS error| N["Certificate/CA/SNI/handshake"]
    M -->|HTTP timeout/5xx| O["App, upstream, resources, deadlines"]
    M -->|Succeeds| P["Verify function and auth"]
~~~

**Ask first:** did the error happen **at container start** or **when a client sent a request**? If Docker cannot bind the host port, check port conflicts first. If the container is running and clients get refused, verify the listener and endpoint. If clients time out, identify the phase and network path.

### 5.1. Confirm Which Docker Context You Are Targeting

~~~bash
docker context ls
docker info --format '{{.Name}} {{.OSType}}/{{.Architecture}}'
docker ps -a
~~~

Running `docker ps` on a laptop might control a **remote Docker Engine**. In that case, host ports are published on the **daemon machine**, not automatically on the laptop's `localhost`. This is a classic pitfall when CI or developers use remote Docker contexts.

### 5.2. Check Container Status and Startup Errors

~~~bash
docker ps -a --filter name=ports-lab
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}' ports-lab-first
docker logs --tail 100 ports-lab-first
~~~

`docker inspect` and `docker logs` require the container to **still exist**. If `docker run --rm` deleted it upon exit, you cannot inspect that container ID afterward. For mysterious failures, keep exited containers around to gather evidence before cleaning up.

`docker inspect` reveals `State`, `HostConfig.PortBindings`, `NetworkSettings.Ports`, networks, and image config; also check **start time**, **restart policy**, and app messages. A `running` container is not guaranteed ready to serve requests.

### 5.3. Verify Port Publishing and Listeners Separately

~~~bash
docker port ports-lab-first
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-lab-first
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-lab-first
~~~

`HostConfig.PortBindings` reflects **requested configuration**; `NetworkSettings.Ports` shows port mappings once the container is set up. A container with no published ports can still receive requests from other containers **on the same network** if the app listens on the container port.

Check listening ports inside the container:

~~~bash
docker exec ports-lab-first sh -c 'netstat -lnt 2>/dev/null || echo "No netstat in this image"'
~~~

If the image lacks `sh`/`netstat`, inspect server logs, health endpoints, or run a debug container on the right user-defined bridge. Do not assume production containers include full network utility suites.

### 5.4. Check Hostnames and Routes from the Right Network Namespace

On a user-defined bridge such as `app-net`, `api` and `db` on the same network can call each other by name. On the default `bridge`, Docker does not provide equivalent automatic container name resolution. When troubleshooting:

~~~bash
docker network ls
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

`app-net` and `api` are **illustrative names**—replace them with real network/container names. If containers are not on the same network, update Compose/`networks` or use `docker network connect` where authorized rather than hardcoding container IPs.

For internal DNS, run a client container on the same network:

~~~bash
docker run --rm --network app-net alpine:3.21 nslookup api
~~~

Run this only after confirming `app-net` exists and test containers are allowed on it. In production, attaching a debug container to a backend network grants network access; follow policy and remove it immediately after verification.

### 5.5. Separate Host Diagnostics from Container Diagnostics

| Caller | Address to test when configured accordingly | Pitfall to avoid |
| --- | --- | --- |
| Host browser to Nginx published `127.0.0.1:18090:80` | `http://127.0.0.1:18090` | Do not assume container IP works directly on Docker Desktop |
| Container `frontend` to `api` on same user-defined bridge | `http://api:3000` | `localhost` is `frontend` |
| Container `api` to database `db` on same network | `db:5432` | Do not route internal traffic through host ports |
| Client on another machine to published service | **Docker host** IP/DNS and allowed host port | `127.0.0.1` is the client's loopback, not the Docker host |
| Host calling container on remote Engine | Reachable endpoint of **remote daemon host** | Docker context does not publish ports onto your laptop |
| Container calling service on host itself | Reachable host IP, or `host.docker.internal` where supported | Do not assume `localhost` is the host |

In some Docker Desktop setups, the host and VM use specialized forwarding paths. The reliable approach is testing **from the real client** against the configured endpoint, rather than inferring reachability from container IPs in `inspect`.

## 6. Lab A — Safely Reproducing a Host Port Conflict

**Goal:** prove two containers can both run Nginx on **container port 80**, yet cannot claim the same **host binding**. Use high host ports and loopback to avoid accidentally exposing Nginx on the LAN.

**Prerequisites:** working Docker Engine and host ports `18090`/`18091` free. If another service already uses one of these ports, **pick two other free high host ports** instead of stopping that service. The commands below are single-line and work in Bash, zsh, and PowerShell.

### 6.1. Run the First Container

~~~bash
docker pull nginx:alpine
docker run -d --name ports-lab-first -p 127.0.0.1:18090:80 nginx:alpine
docker ps --filter name=ports-lab-first
docker port ports-lab-first
~~~

`docker port` shows container `80/tcp` forwarded to the corresponding host binding. Test on the host:

~~~bash
curl -v --connect-timeout 2 --max-time 8 http://127.0.0.1:18090/
~~~

Once Nginx is ready, you should get `HTTP/1.1 200 OK` and default HTML. If the first request runs too quickly, check `docker logs ports-lab-first` and retry.

### 6.2. Trigger an Intentional Port Conflict

~~~bash
docker run -d --name ports-lab-conflict -p 127.0.0.1:18090:80 nginx:alpine
~~~

In standard setups, this command is **expected to fail** with `port is already allocated` or `address already in use`. Observe the output; **do not** assume both containers started cleanly.

Inspect results and any partially created container:

~~~bash
docker ps -a --filter name=ports-lab
docker port ports-lab-first
~~~

If `ports-lab-conflict` remains in Created/Exited state, remove it with `docker rm ports-lab-conflict` after confirming it is the lab container. Never run delete commands without checking names first.

### 6.3. Change Host Port, Keep Container Port Unchanged

~~~bash
docker run -d --name ports-lab-second -p 127.0.0.1:18091:80 nginx:alpine
curl -v http://127.0.0.1:18091/
docker port ports-lab-second
~~~

Both Nginx containers now run concurrently, each still listening on port `80` while receiving traffic from two different **host ports**. Fixing the conflict required changing neither the Dockerfile nor Nginx configuration.

### 6.4. Gather Evidence and Clean Up the Lab

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-lab-first
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-lab-second
~~~

Once certain you are done:

~~~bash
docker stop ports-lab-first ports-lab-second
docker rm ports-lab-first ports-lab-second
~~~

If `ports-lab-conflict` was left behind, remove **only** that exact name. Never delete unrelated Nginx containers or run `docker system prune` on a shared Docker Engine.

**Lab A takeaway:** port conflicts occur at **host port binding**. Two images sharing `EXPOSE 80` or two containers listening on `80` in separate namespaces **do not** collide unless they publish the same host endpoint.

## 7. Lab B — Reproducing Connection Refused on an Unlistened Container Port

**Goal:** use two containers on the same **user-defined bridge** to remove port-publishing variables. Nginx listens on `80` but not on `9999`; the client calls via internal DNS.

### 7.1. Create Network, Run Nginx, and Verify a Working Connection

~~~bash
docker network create --driver bridge ports-lab-net
docker run -d --name ports-lab-nginx --network ports-lab-net nginx:alpine
docker run --rm --network ports-lab-net alpine:3.21 nslookup ports-lab-nginx
docker run --rm --network ports-lab-net alpine:3.21 wget -qO- http://ports-lab-nginx:80/
~~~

Here Nginx **publishes no host port**, yet the Alpine container on the same network reaches `ports-lab-nginx:80`. When `nslookup` succeeds, DNS finds the Nginx endpoint; when `wget` returns HTML, both TCP and HTTP work.

### 7.2. Call Unlistened Port 9999

~~~bash
docker run --rm --network ports-lab-net alpine:3.21 sh -c 'wget -T 3 -O - http://ports-lab-nginx:9999/ || echo "Expected: no service listening on 9999"'
~~~

On standard setups, BusyBox `wget` reports `Connection refused` because nothing listens on container IP:9999. The `Expected...` message comes from the shell script after `wget` fails; it **does not** prove the exact errno is `ECONNREFUSED`. Read the raw `wget` stderr. Under unusual firewall DROP policies, you might see a timeout instead of refused.

**Distinguish clearly:** DNS for `ports-lab-nginx` works, and the network and container are healthy, yet **the target port is wrong**. Changing the port to `80` is the right fix; you do not need to touch DNS, add `-p`, or raise Docker privileges.

### 7.3. Application Bound Only to Loopback Inside Container

A second example uses the built-in Python HTTP server (lab only, never for production). The container runs the server bound solely to loopback:

~~~bash
docker run -d --name ports-lab-loopback --network ports-lab-net python:3.13-alpine python -m http.server 8000 --bind 127.0.0.1
docker exec ports-lab-loopback python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3).status)"
~~~

The `docker exec` call from **inside the server container** returns HTTP 200 because it uses **internal container** loopback. If the server just launched, wait until it listens and retry.

Yet from **another** Alpine container:

~~~bash
docker run --rm --network ports-lab-net alpine:3.21 sh -c 'wget -T 3 -O - http://ports-lab-loopback:8000/ || echo "Expected: loopback-only listener is not reachable over bridge"'
~~~

Connecting to `ports-lab-loopback:8000` uses the Python container's **bridge IP**, not its internal loopback, so it normally fails.

Switch the listener to all IPv4 interfaces inside the **container**:

~~~bash
docker stop ports-lab-loopback
docker rm ports-lab-loopback
docker run -d --name ports-lab-loopback --network ports-lab-net python:3.13-alpine python -m http.server 8000 --bind 0.0.0.0
docker run --rm --network ports-lab-net alpine:3.21 wget -qO- http://ports-lab-loopback:8000/
~~~

Once the server is ready, the same-bridge client receives the directory listing. Lesson: sometimes **DNS, networking, and port mappings are all right**, yet the app listens only on loopback so bridge requests are still refused.

**Security:** listening on `0.0.0.0` inside the container is no reason to publish on all host interfaces. Restrict `ports:`/`-p` and network membership as needed; Python `http.server` is an unauthenticated lab server.

### 7.4. Clean Up Lab B

~~~bash
docker stop ports-lab-loopback ports-lab-nginx
docker rm ports-lab-loopback ports-lab-nginx
docker network rm ports-lab-net
~~~

Delete only when no other containers remain attached to `ports-lab-net`. If Docker reports active endpoints, run `docker network inspect ports-lab-net` rather than forcing removal of resources outside the lab.

## 8. Lab C — HTTP Response Timeout After TCP Connects

**Goal:** build an intentionally slow HTTP service on **host loopback** to observe curl **completing TCP connect** yet **failing to wait long enough for the response**. This lab modifies no firewalls, drops no other users' packets, and **does not simulate a TCP connect timeout**.

Create a dedicated directory:

~~~text
ports-timeout-lab/
├── Dockerfile
└── delay_server.py
~~~

### 8.1. HTTP Server with Two Endpoints

Create `delay_server.py`:

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(5)
        elif self.path != "/healthz":
            self.send_error(404, "Not Found")
            return

        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Client already timed out and closed the socket.
            pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("Listening on 0.0.0.0:8080", flush=True)
    server.serve_forever()
~~~

`/healthz` replies immediately with `ok`; `/slow` sleeps **5 seconds before sending the HTTP response**. `ThreadingHTTPServer` handles connections on threads so one slow request does not necessarily block the whole server. This is instructional code without authentication, rate limiting, or full shutdown orchestration.

Create `Dockerfile`:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY delay_server.py /app/delay_server.py
EXPOSE 8080
CMD ["python", "-u", "/app/delay_server.py"]
~~~

No unusual root steps, secrets, or external dependencies beyond Python stdlib. For real apps, harden images, run non-root, configure proper timeouts, set resource limits, and centralize logs.

### 8.2. Build and Run on Host Loopback Only

Inside `ports-timeout-lab`:

~~~bash
docker build -t ports-lab-delay:1 .
docker run -d --name ports-lab-slow -p 127.0.0.1:18096:8080 ports-lab-delay:1
docker logs --tail 20 ports-lab-slow
curl -v --connect-timeout 2 --max-time 8 http://127.0.0.1:18096/healthz
~~~

Expect HTTP 200 with `ok` once ready. If port `18096` is occupied, change the **host port** to an available one; there is no need to alter `8080` in the Python server.

### 8.3. Trigger a Timeout While Waiting for the Response

~~~bash
curl -v --connect-timeout 2 --max-time 2 http://127.0.0.1:18096/slow
~~~

Normally curl reports an error like:

~~~text
curl: (28) Operation timed out after ... milliseconds with 0 bytes received
~~~

In verbose output, you can see curl **already connected and sent the request**; the timeout happened because `--max-time 2` is shorter than the 5-second processing delay. This is a **request/response timeout**, not a port conflict or firewall DROP of TCP SYN.

Retry with a wider deadline:

~~~bash
curl -v --connect-timeout 2 --max-time 10 http://127.0.0.1:18096/slow
~~~

The request should return HTTP 200 after roughly 5 seconds. Do not conclude "raising timeouts is always the right fix": in real apps, investigate why requests are slow, how many workers are tied up, overload risks, and timeouts across upstream proxies and dependencies.

### 8.4. Analyze Server Logs and Client Timings

~~~bash
docker logs --tail 50 ports-lab-slow
curl -sS -o /dev/null -w 'tcp=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' --max-time 10 http://127.0.0.1:18096/slow
~~~

`time_connect` is small while `time_starttransfer` is large because the server waits 5 seconds. Numbers vary by environment and are not performance guarantees. When a client closes the socket after timing out, the server may log writing the response afterward even though no client remains to read it.

### 8.5. Clean Up Lab C

~~~bash
docker stop ports-lab-slow
docker rm ports-lab-slow
~~~

The `ports-lab-delay:1` image still remains after removing the container; if you no longer need the lab, delete **just the test image** with `docker image rm ports-lab-delay:1` once no containers reference it. Avoid broad prune commands.

**Lab C takeaway:** curl's two timeout flags help **separate failing layers**. Once TCP connects yet the server is slow, focus on application/HTTP deadlines rather than opening new host ports.

## 9. Docker Compose: `ports`, `expose`, Networks, and Scaling Conflicts

In Docker Compose, each service joins one or more networks. When no custom network is declared, Compose normally creates a **project default user-defined network** where services call each other by **service name**. Host port rules remain identical to Docker CLI: two services on the same Docker host cannot normally publish the same host endpoint concurrently.

### 9.1. Self-Contained Compose Example with Nginx and Client

Create a dedicated lab directory with `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18097:80"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

Run:

~~~bash
docker compose -p ports-compose-lab config
docker compose -p ports-compose-lab up -d
docker compose -p ports-compose-lab ps
docker compose -p ports-compose-lab exec client nslookup web
docker compose -p ports-compose-lab exec client wget -qO- http://web:80/
docker compose -p ports-compose-lab port web 80
~~~

Expected result: from `client`, DNS resolves `web` and connects to `web:80` **without touching host port 18097**. `docker compose port web 80` prints the published host endpoint once the service starts.

From the host, test:

~~~bash
curl --connect-timeout 2 --max-time 8 http://127.0.0.1:18097/
~~~

Run only if port `18097` is free. If Compose fails to start due to a port conflict, inspect the owning service/process and change this lab's host port rather than stopping another app for a demo.

### 9.2. `expose` Is Not `ports`

If you write:

~~~yaml
services:
  web:
    image: nginx:alpine
    expose:
      - "80"
~~~

`expose` documents internal ports for inter-service communication; it **does not publish** ports to the host. On Compose's default user-defined bridge, same-network containers can reach any port an app listens on even if you **omit** `expose`. Thus `expose` is neither a firewall rule nor a prerequisite for DNS service discovery.

When clients outside Docker Engine need to reach `web`, configure `ports:` appropriately. When only `api` calls `db` on a backend network, do not publish the database port to the host.

### 9.3. Long `ports` Syntax for Clear IP, Protocol, and Target

Example:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18097"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

This is an **alternative variant** of `web` in Section 9.1—do not add both `ports` blocks to the same service. Long syntax clearly separates:

- `target`: container port.
- `published`: host port.
- `host_ip`: requested host bind interface address.
- `protocol`: `tcp` or `udp`.

Not all engines/drivers support every `host_ip` option identically; if a backend rejects it as unsupported, check version/capabilities instead of silently dropping the IP restriction and opening `0.0.0.0`.

### 9.4. Scaling Replicas with a Fixed Host Port

Suppose `web` declares:

~~~yaml
ports:
  - "127.0.0.1:18097:80"
~~~

If you request multiple replicas on the **same Docker Engine**, every replica tries to claim `127.0.0.1:18097`, causing conflicts. To scale, place a reverse proxy/load balancer in front with a single published endpoint while backend replicas connect only via the internal network, or let the runtime assign dynamic host ports when appropriate.

**Never** assume `docker compose up --scale web=3` works with a fixed host port on one Docker host. Also avoid fixed `container_name:` on services that scale to multiple replicas.

### 9.5. `depends_on` Does Not Guarantee App Readiness

Compose can order container creation/startup via `depends_on`, and in suitable configs pair **healthchecks** with `service_healthy`. Yet a started process has not necessarily finished binding ports, loading database schemas, or becoming ready for requests.

A readiness check should verify **actual function**:

~~~yaml
services:
  api:
    image: my-api:1
    healthcheck:
      test: ["CMD", "curl", "-f", "http://127.0.0.1:3000/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
~~~

This is an **illustrative** configuration: `my-api:1` must exist with `curl` and `/healthz`. For minimal images lacking curl, use another check mechanism; do not blindly add curl to production images just to copy a snippet.

A healthcheck can mark a container unhealthy even when the TCP port is open—for example, if the app cannot connect to its database. Distinguishing **liveness**, **readiness**, and dependency latency avoids endless restart loops without fixing the root cause.

### 9.6. Clean Up the Compose Lab

~~~bash
docker compose -p ports-compose-lab down
~~~

This removes containers/networks owned by the project. Do not add `--volumes` when only cleaning up a networking exercise: a real project may hold persistent named volumes, and `down -v` deletes them.

## 10. Environment Differences: Linux Engine, Docker Desktop, and Remote Daemons

An answer valid on a Linux host may require adjustments when Docker runs inside a VM or remotely.

| Environment | Location of networking/port forwarding | Common confusion |
| --- | --- | --- |
| Docker Engine directly on Linux | Network namespaces, bridges, and firewalls on the Linux host | Confusing host port with container port; forwarding/NAT firewall rules |
| Docker Desktop on Windows | Linux containers run inside a Linux/VM backend with Windows network integration | `ss` on Windows does not show all backend state; host `localhost` differs from bridge IPs |
| Docker Desktop on macOS | Linux containers inside a VM backend | No `docker0` directly on macOS; no direct routing to container IPs |
| Remote Docker Engine via context/SSH | Networking configured on the **remote host** | Calling `localhost:PORT` on the laptop when port is published on the remote host |
| Rootless Docker | Port forwarding/networking differs from rootful daemon | Certain low ports, bind rights, or forwarding paths have specific limits |
| Dedicated CI/Buildx builder | Build-time network may differ from runtime container network | Debugging `RUN curl` using runtime network config targets the wrong layer |

### 10.1. Using `host.docker.internal` in the Right Place

Docker Desktop normally provides `host.docker.internal` when a **container calls a host service**. On suitably configured Linux Docker Engines, you can add a `host-gateway` mapping. However, this is **not** an arbitrary replacement for service `api` on the same Compose network.

Examples:

- Container A calling Container B: prefer `http://service-b:8080` on a user-defined network.
- Container calling an app on the host: identify the real host endpoint and `host.docker.internal` where supported.
- Host browser calling a container: prefer the published host port, e.g., `http://127.0.0.1:18097`.

Never rewrite all URLs to `host.docker.internal` just because initial requests returned refused; doing so detours traffic through the host and can accidentally open different network boundaries.

### 10.2. Be Careful with `--network host`

In host network mode (where supported by the platform), the container shares the host's network namespace under the corresponding model. Consequently, `-p` has no bridge-style port mapping effect, and Docker may ignore publish flags with a warning.

Never switch a service from `bridge` to `host` just to dodge a port conflict. Host networking also makes app listeners contend directly with host sockets, potentially widening exposure and limiting network segmentation.

### 10.3. IPv4, IPv6, and Wildcard Binding

Listening on `127.0.0.1:PORT` is IPv4 loopback; `[::1]:PORT` is IPv6 loopback. Binding `0.0.0.0:PORT` is IPv4 wildcard, while `[::]:PORT` is normally IPv6 wildcard; dual-stack interactions depend on OS and socket options.

When `curl localhost` fails while `curl 127.0.0.1` works (or vice versa), check whether DNS/hosts resolves `localhost` to IPv4 or IPv6 and which interface the listener binds. Test with `curl -4` or `curl -6` to isolate address families, but **never** disable IPv6 host-wide just to work around an uninvestigated port binding.

### 10.4. Proxies and VPNs Can Masquerade as Container Timeouts

An HTTP client with `HTTP_PROXY`/`HTTPS_PROXY` set may send requests to the **proxy** instead of connecting directly to the service you expect. Configure `NO_PROXY` accurately for internal hostnames/IPs when policy permits. With VPNs, overlapping Docker subnets and corporate routes can misroute packets.

In `curl -v` logs, inspect the lines showing **which hostname/IP is actually connected** and whether a proxy is used. Testing `--noproxy` must respect network policies; never disable mandatory proxies or TLS checks casually.

## 11. Firewalls and NAT: Refusing vs. Dropping

A firewall can allow, immediately reject, or silently drop packets. From a TCP client's viewpoint:

| Network path action | Typical signal | Practical meaning |
| --- | --- | --- |
| No listener; kernel returns TCP RST | `Connection refused` | Reached target/return path, but no socket accepts connections |
| Firewall uses `REJECT` (with response) | Refused or quick network error | Policy actively rejects; app is not necessarily down |
| Firewall uses `DROP` | Connect timeout | Packets receive no reply before deadline |
| Bad network path / missing route | Timeout, unreachable, or other error | Never conclude from one single error |
| Proxy received request, upstream failed | `502`/`504`/reset | Inspect proxy and backend logs |

### 11.1. Docker Can Modify Firewall Forwarding Rules

On Linux, Docker Engine configures NAT/forwarding rules when publishing ports. Host firewall rules may inspect packets in chains/hooks different from what you expect. For Docker's iptables backend, Docker documentation points to the `DOCKER-USER` chain for admin-defined filtering rules ahead of Docker forwarding rules. On the nftables backend or other setups, mechanics differ.

**Do not modify iptables/nftables in this lab.** For production incidents, inspect rules via authorized admins and log any changes. Disabling the entire firewall or adding `--privileged` is dangerous, potentially exposing services to unintended networks without fixing the underlying configuration.

### 11.2. Hosts, Reverse Proxies, and Load Balancers Introduce Multiple Hops

Example:

~~~text
Internet client -> LB:443 -> reverse proxy:8443 -> container api:3000
~~~

Failures can arise at **any of the three hops**. If a browser gets `504 Gateway Timeout`, the LB may have connected to the proxy while the proxy got no response from the API, or the LB itself timed out. Correlate timestamps, request IDs, upstream addresses, and timeouts at each hop.

Never keep bumping ports or changing `-p` when the bottleneck is a backend worker, upstream DNS, or database query. Trace **the actual path clients use** rather than extrapolating from container IPs in `docker inspect`.

### 11.3. TCP and UDP Do Not Report Errors the Same Way

`docker run -p 18090:80` defaults to **TCP**. When an app uses UDP, specify the matching protocol, for example:

~~~bash
docker run -p 127.0.0.1:15353:53/udp SOME_DNS_IMAGE
~~~

This is illustrative syntax—**it cannot run** until `SOME_DNS_IMAGE` is replaced with a valid DNS server image. UDP has **no TCP three-way handshake**, so you cannot diagnose every UDP failure via `Connection refused`/`SYN timeout` the same way as TCP.

When analyzing a UDP service (DNS, metrics, game traffic), check the protocol in `docker ps`/`docker inspect`, use UDP test tools, and run authorized packet captures or inspect ICMP errors. A UDP host port can share a port number with TCP without conflicting, because protocol is part of the socket binding tuple.

## 12. Evidence to Collect Before Changing Configuration

In operations, an investigator should capture at least: **client origin**, **target endpoint**, **timestamp**, **verbatim error**, **Docker Engine/context**, **container image and state**, **port mappings**, **networks**, and **app/proxy logs**. With just those facts, most issues isolate cleanly to the right layer.

### 12.1. Quick Docker CLI Diagnostic Set

These commands use `APP_CONTAINER` and `APP_NETWORK` as placeholders; **replace them with real names** rather than running literally:

~~~bash
docker context ls
docker ps -a
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.Error}}' APP_CONTAINER
docker inspect --format '{{json .HostConfig.PortBindings}}' APP_CONTAINER
docker inspect --format '{{json .NetworkSettings.Ports}}' APP_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' APP_CONTAINER
docker port APP_CONTAINER
docker network inspect APP_NETWORK
docker logs --timestamps --tail 100 APP_CONTAINER
~~~

Each command answers a different question:

- `docker ps -a`: does the container exist and is it Running, Exited, or Restarting?
- `State.Error`/`ExitCode`: did container setup fail, or did the app exit immediately?
- `PortBindings`: which host IP:port bindings did the run command request?
- `NetworkSettings.Ports` and `docker port`: which mappings did Docker assign on the live container?
- `NetworkSettings.Networks`: which networks is the container on, and what DNS aliases exist?
- `docker network inspect`: do network, gateway, subnet, and members align?
- `docker logs`: are there startup, listener, dependency, or shutdown errors?

Once a container **no longer exists**, `inspect`/`logs` by old name fail; during investigations, avoid running `--rm` or `docker compose down` before collecting state.

### 12.2. Distinguishing `curl` Exit Codes from HTTP Status

`curl` commonly returns these exit codes (though exact codes can vary by invocation, TLS backend, proxy, and failure mode):

| Curl exit code | Common error group | Check next |
| --- | --- | --- |
| `6` | Could not resolve host | DNS/network/service name |
| `7` | Failed to connect to host | Refused or connect failure; read stderr |
| `28` | Operation timeout | Use verbose/timing to tell connect vs. response |
| `35` | SSL/TLS connect error | Handshake/protocol/proxy |
| `60` | Certificate verification failed | CA trust/SAN/chain |
| `0` | Curl succeeded by curl's criteria | **Does not guarantee** 2xx HTTP status unless `--fail` is passed |

An HTTP `404` **does not by default make curl exit non-zero**. When testing for HTTP success, pass `--fail` or inspect the printed `HTTP status`. Example:

~~~bash
curl -fsS --connect-timeout 2 --max-time 8 http://127.0.0.1:18090/
~~~

In CI, log both exit code and HTTP status, and avoid swallowing failures when piping stdout. In Bash, `set -o pipefail` helps in tested scripts; PowerShell uses its own exit-code checks.

### 12.3. Checking LISTEN Sockets in the Right Environment

On a Linux host:

~~~bash
ss -lnt
ss -lnu
~~~

`-t` filters TCP, `-u` filters UDP, `-l` shows listening/receiving sockets, and `-n` skips name resolution. Seeing process PIDs may require `-p` and higher privileges. Yet in many Docker Desktop/VM or NAT setups, host `ss` does not reflect all mappings inside the Docker daemon backend.

Inside containers, `ss`/`netstat` may be absent. Never treat "command not found" as proof the app has no listener; check app logs or probe directly from a client on the same network.

### 12.4. Resource Pressure Causes Timeouts Too

Open ports and valid DNS do not guarantee timely HTTP replies. A container may suffer CPU throttling, memory exhaustion, OOM kills, exhausted file descriptors, or full connection pools; dependent databases may be overloaded.

~~~bash
docker stats --no-stream
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' APP_CONTAINER
docker logs --timestamps --tail 200 APP_CONTAINER
~~~

These commands do not pinpoint every cause alone, yet help rule out hypotheses. With `OOMKilled=true`, the container may exit and clients subsequently see refused. Under heavy CPU throttling, TCP may connect while slow HTTP handling causes response timeouts.

Do not simply raise `--memory` or `--cpus` without understanding the workload, actual resource usage, and incident logs. Raising limits may be necessary, paired with measurement, load testing, and deliberate timeout tuning.

### 12.5. Packet Capture Is an Authorized Last Resort

When firewall DROP, RST, routing, and proxy behavior still cannot be separated, authorized administrators can capture/trace packets on the **right interface and node** to inspect SYN, SYN-ACK, RST, retransmissions, and TLS handshakes. Captures can record internal metadata, IPs, tokens, or unencrypted payloads; apply strict scope, filters, access controls, and retention rules.

Never ask developers to run `--privileged` containers, disable firewalls, or capture all production traffic for an exercise. Most issues resolve earlier via `docker inspect`, logs, DNS lookups, and properly timed requests.

## 13. Quick Diagnostic Matrix: Symptom → Failing Layer → Safe Fix

| Symptom | Suspected layer | First check | Safe remediation |
| --- | --- | --- | --- |
| `port is already allocated` during `docker run` | Host port binding | `docker ps --format`, `ss`/`lsof`, or PowerShell sockets | Pick another host port or coordinate the owning service |
| `bind: address already in use` in app logs | Listener **inside container** or host network | App listen config, processes in same namespace | Fix listener/port or conflicting process |
| `Connection refused` from host | Missing endpoint/listener on host:port, or reject | `docker port`, container status, host IP | Publish right port, start app cleanly |
| `Connection refused` from another container | App not listening on container port, wrong bind IP, or reject | DNS, container IP:port, app logs | Bind properly; use service name and internal port |
| `Connection timed out` | Routing / firewall DROP / network | Does DNS resolve, routes/proxies, logs | Fix network path/policy with authorization |
| `Operation timed out` after `Connected to` | TLS/HTTP response/transfer | Curl verbose/timing, app/proxy logs | Investigate upstream/resources/timeouts |
| `Could not resolve host` | DNS | `nslookup` on same network | Fix service name, aliases, network attachment |
| `SSL certificate problem` | TLS trust/hostname/chain | SANs, CA, hostname, SNI, proxy | Install valid CA, fix certificate; never use `-k` |
| `HTTP 404` | HTTP route or resource | URL path, reverse proxy, app logs | Fix route/resource; don't change host port if TCP works |
| `HTTP 401/403` | Authentication/authorization | Token, identity, ACLs, sanitized logs | Grant proper permissions; don't open entire network |
| `HTTP 502` | Gateway → upstream | Proxy/backend logs, upstream DNS:port | Fix backend/upstream connection |
| `HTTP 504` | Gateway waited too long on upstream | Timeout chain, app queries/resources | Identify slow hop and fix bottleneck |
| `port is already allocated` when scaling Compose | Fixed host port across multiple replicas | Compose `ports` and replica count | Use reverse proxy/routing or dynamic host ports |
| Host connects, another container fails | Namespace, DNS, or app bind | Network membership and container → container URL | Use service name/container port and right bind |
| Container connects, host fails | Not published or wrong host IP | `docker port`/`inspect` and firewall | Explicitly publish IP:host port when needed |
| Fails only on Docker Desktop/CI | VM backend / remote Engine / proxy | `docker context ls`, `docker info`, request path | Fix config on the right Engine/builder |
| IPv4 works, `localhost` fails unexpectedly | IPv4/IPv6 mismatch | `curl -4`/`curl -6`, socket listener | Align bind/DNS to the right address family |
| App restart loop, intermittent requests | Crash, OOM, health/restart policy | `docker ps -a`, `OOMKilled`, logs | Fix startup, dependencies, resources |

## 14. Operational Scenarios Requiring Sound Decisions

### 14.1. Two Development Services Both Want Port 3000 on the Host

**Situation:** a frontend publishes `127.0.0.1:3000:3000`, and a backend also uses container port `3000`.

**Solution:** keep each service's internal port unchanged and change one service's host port:

~~~yaml
services:
  frontend:
    image: frontend-image:dev
    ports:
      - "127.0.0.1:3000:3000"
  backend:
    image: backend-image:dev
    ports:
      - "127.0.0.1:3001:3000"
~~~

This is a **configuration** example: both images must already be built/supplied. Inside the container, `backend` still listens on `3000`, while the host accesses `3001`. If `frontend` calls `backend` over the shared Compose network, it uses `http://backend:3000`, never `localhost:3001`.

Do not force both host ports to match just to mirror dev docs; public ports only need to align at the reverse proxy or external environment config.

### 14.2. Database Container Is Healthy, Yet App Gets Refused

**Situation:** database `db` is running, `docker ps` shows Running, yet app `api` gets refused calling `localhost:5432`.

**Analysis:** `localhost` inside `api` points to `api`, not `db`. Check whether both services share a Docker network, verify DNS name `db`, and check the database port config. Update the connection string to `db:5432` in the proper environment, then confirm the database accepts connections with valid authentication.

Never add `-p 5432:5432` just so an API on the same network can reach the DB. Doing so can expose the database on host/LAN without fixing the wrong `localhost` reference.

### 14.3. Reverse Proxy Returns 504 After a Deployment

**Situation:** reverse proxy container listens on `443`, DNS is fine, TCP to proxy works, yet an API endpoint returns `504 Gateway Timeout`.

**Analysis:** check the proxy upstream address, request ID, backend logs, timeout settings, and query latency. If the proxy targets `api:3000` while the updated API moved to port `8080`, connection failures can yield 502/504 depending on the proxy. If the backend still listens on the right port yet takes 90 seconds while proxy timeout is 30 seconds, that is a processing or timeout-policy issue.

**Solution:** align upstream destination with service config, measure backend latency, set justified timeouts, and load test. Never conclude `443` is "blocked" when the browser receives 504—the proxy already returned an HTTP response.

### 14.4. Docker Desktop Works on Localhost, LAN Teammate Cannot Connect

**Situation:** container publishes `127.0.0.1:18090:80`; local browser succeeds, another LAN machine calling `HOST_IP:18090` fails.

**Analysis:** loopback-only binding is an **intentional access restriction**, not a bug if the service is local-only. If LAN access is truly required, design host binding, firewalls, TLS/authentication, allowlists, and proxy/VPN checks rather than simply deleting `127.0.0.1:` without assessing risk.

**Solution:** confirm actual network requirements, publish on an approved interface, test from the intended client, and document the policy. For admin APIs or databases, prefer a reverse proxy or secured VPN over exposing all interfaces directly.

### 14.5. Buildx `RUN curl` Times Out While `docker run` Connects Fine

**Situation:** a `RUN curl` step in the Dockerfile fails to reach a package registry, while a runtime container on a user-defined bridge reaches APIs fine.

**Analysis:** the BuildKit builder can use a **different** driver, network, proxy, or CA trust store than runtime containers. This is a **build-environment failure**, not fixed by attaching runtime containers to a new network.

**Solution:** check `docker buildx ls`, builder config, proxy/`no_proxy`, DNS, CAs, and CI egress policies. When credentials are needed, use BuildKit secret/SSH mounts instead of `ARG` tokens and keep secrets out of build logs.

### 14.6. Flaky Connectivity During Container Replacement

**Situation:** service name remains `api`, yet some requests fail right as `docker compose up -d` replaces the container.

**Analysis:** DNS updates to the new endpoint while existing connections close; clients may cache IPs longer than the container's lifetime, omit retries, or hit the new container before it is ready. Requests may see refused, reset, or timeout depending on timing.

**Solution:** use service names, readiness/healthchecks, graceful shutdown, drain windows, retries with backoff/jitter for idempotent operations, and connection pools that handle reconnects. Never hardcode container IPs and never treat restart policies as a substitute for readiness management.

## 15. Security When Fixing Connectivity Errors

A change that "makes it connect" can introduce new risks. Follow least privilege:

- **Never** change `127.0.0.1:HOSTPORT:CONTAINERPORT` to `HOSTPORT:CONTAINERPORT` in production without reviewing public exposure and firewalls.
- **Never** use `--network host` or `--privileged` to bypass an uninvestigated bind/DNS error.
- **Never** publish databases, Redis, admin APIs, or debug ports just so another container can reach them; prefer user-defined networks and service discovery.
- **Never** disable TLS verification, proxy security, or firewalls just to make `curl` pass.
- **Never** paste tokens, cookies, Authorization headers, or password-bearing URLs into diagnostic tickets/logs. Use request IDs and redacted logs.
- **Never** run privileged network sniffers or debug containers casually on production hosts. Require explicit authorization and scope.
- **Do** collect the original error, container state/logs, publish mappings, app bind settings, and request path before applying fixes.
- **Do** re-test from both inside the network and authorized external clients, as a passing localhost test does not validate LAN/Internet policies.

An app listening on `0.0.0.0` **inside** a container may be necessary, yet must be paired with network segmentation, host bindings, authentication, and TLS as appropriate. An unpublished service can still be reached by other containers on **the same bridge**; never treat `EXPOSE` or omitting `ports:` as a firewall.

## 16. Comprehensive Hands-On Exercises

### Exercise A — Analyzing a Host Port Conflict

1. Use `docker ps` and host socket tools to check whether port `18090` is free.
2. Create Nginx `ports-lab-first` publishing `127.0.0.1:18090:80`.
3. Attempt to create `ports-lab-conflict` with the same host binding. Record the **verbatim** error and confirm which container is actually Running.
4. Create another Nginx with host port `18091` while keeping container port `80`. Why is there no conflict this time?
5. Compare `HostConfig.PortBindings` and `NetworkSettings.Ports`.
6. Clean up only the lab containers you created; explain why not to run `docker system prune`.

**Question to answer:** why can a host process cause a conflict even when `docker ps` lists no container publishing that port? When can `127.0.0.1:18090` and `0.0.0.0:18090` conflict?

### Exercise B — Diagnosing Connection Refused

1. Create `ports-lab-net` and an Nginx container without publishing host ports as in Section 7.
2. Use `nslookup` from Alpine to prove `ports-lab-nginx` resolves.
3. Test `http://ports-lab-nginx:80/` and `http://ports-lab-nginx:9999/`. Record the differing errors.
4. Run Python HTTP server bound to `127.0.0.1:8000` inside a container. Compare requests from **that container itself** vs. **another container**.
5. Switch the server to bind `0.0.0.0:8000`; retest.
6. Explain why adding `-p` is not the root fix when two containers share a bridge yet the app binds only loopback.

**Question to answer:** does `Connection refused` prove the client reached the right application? If a firewall uses REJECT, why can you still see a refused error?

### Exercise C — Distinguishing Two Types of Timeouts

1. Create `delay_server.py` and `Dockerfile` as in Section 8.
2. Hit `/healthz` with `--connect-timeout 2 --max-time 8` to confirm both TCP and HTTP work.
3. Hit `/slow` with `--max-time 2`; record the message, exit code, and `Connected to` line in verbose curl output.
4. Retry `/slow` with `--max-time 10`; compare `time_connect`, `time_starttransfer`, and `time_total`.
5. Explain why this is **not** a TCP connect timeout despite curl using the word `timed out`.
6. Propose how to troubleshoot when an HTTP proxy returns `504` for this backend.

**Question to answer:** if a client sees a response timeout, when can raising the timeout to 60 seconds help, and what bugs might it mask?

### Exercise D — Docker Compose Service Discovery

1. Create `compose.yaml` from Section 9 with `web` and `client`.
2. Run `docker compose config` to verify published host ports and service names.
3. Use `docker compose exec client` to call `http://web:80/` without going through the host port.
4. Check `docker compose port web 80` and from the host call `http://127.0.0.1:18097/`.
5. Describe what happens if multiple replicas declare the fixed host port `18097`.
6. Explain why `expose: ["80"]` does not replace `ports:` for host browser access.

**Question to answer:** does the service name change when a container is recreated? Why do clients still need retry/reconnect logic even with accurate service-name DNS?

### Exercise E — Production Incident Response Flow

Suppose a Docker Compose service exhibits these symptoms:

~~~text
frontend: GET http://api:3000/orders -> Connection refused
api logs: Listening on 127.0.0.1:3000
docker compose ps: api = running
~~~

Present **in order**:

1. Verify `frontend` and `api` share a network and what endpoint `api` resolves to.
2. Inspect listen address config and prove why `127.0.0.1` blocks `frontend`.
3. Fix `api` to bind `0.0.0.0:3000` safely without publishing the API port to the host if unneeded.
4. Review readiness/healthchecks and retries during `api` recreation.
5. Propose three post-fix tests: DNS from `frontend`, internal TCP/HTTP, and authenticated endpoint functionality.

Next, analyze a **different** scenario:

~~~text
browser -> https://app.example.com/report -> 504 Gateway Timeout
proxy logs: upstream response timeout
api logs: report query took 75 seconds
proxy response deadline: 30 seconds
~~~

Explain why this is **not** a host port conflict, and plan how to isolate the API/database bottleneck, choose justified timeouts, and move long-running work to an async/job pattern if business logic permits.

### Exercise F — Security Review When Fixing Ports

For a PostgreSQL service accessed only by an internal API, critique these three snippets:

~~~yaml
# A: Publish on all host interfaces
ports:
  - "5432:5432"
~~~

~~~yaml
# B: Publish on host loopback
ports:
  - "127.0.0.1:5432:5432"
~~~

~~~yaml
# C: Do not publish; share backend network with API
networks:
  - backend
~~~

These are **three alternative snippets**, not complete Compose files to run directly. For the requirement "only the API on the same Docker network accesses the database," C is usually the best fit—while still requiring authentication, data privileges, and proper network policies. A can expose PostgreSQL across host interfaces; B limits to host-local yet is **still unnecessary** for an API on the same bridge.

### Completion Criteria

You have mastered this lab when you can:

- Distinguish **host port bind failures** from **client TCP connection failures**.
- Use `docker ps`, `docker port`, `docker inspect`, and logs to verify configs instead of guessing from `EXPOSE`.
- Demonstrate `Connection refused` on an unlistened port and on a loopback-only listener.
- Demonstrate an **HTTP response timeout** after TCP connects and explain why it differs from a TCP connect timeout.
- Pick the right URL for **host → container**, **container → container**, and **container → host**.
- Read Compose `ports`/`expose` and explain scaling constraints with fixed host ports.
- Fix issues without blindly opening database/admin ports to the LAN, disabling firewalls, or disabling TLS verification.

## 17. Quick Pre-Ticket Diagnostic Checklist

When escalating a ports/connectivity issue, record these **non-sensitive** details:

1. **Caller origin:** local host, which container/service, CI runner, remote host, browser, or proxy.
2. **Target:** hostname/IP, TCP/UDP protocol, HTTP/HTTPS scheme, host port or container port.
3. **Verbatim symptom:** bind failure, DNS error, refused, reset, which timeout stage, TLS error, or HTTP status.
4. **Timing and scope:** post-deploy, single node/architecture, intermittent or constant.
5. **Docker Engine/context:** local/Desktop/remote, network mode, Compose project.
6. **Container:** image tag/digest, state, exit code, restart/OOM status, app bind address.
7. **Ports and networks:** `PortBindings`, `NetworkSettings.Ports`, DNS aliases, network membership.
8. **Minimal test outputs:** DNS, TCP/HTTP, timed `curl -v` from the right client, redacted logs and request IDs.
9. **Actions already tried:** which ports changed, containers recreated, configs modified—never hide prior steps.
10. **Impact and security requirements:** who needs access, authorized callers, whether DB/admin endpoints or customer data are involved.

In production, start with **read-only, observable checks**. Unplanned `docker rm`, `docker compose down -v`, or iptables edits can destroy evidence and affect live data; never run them as step one for an HTTP timeout.

## 18. Summary Comparison of the Three Error Categories

| Question | Port conflict | Connection refused | Timeout |
| --- | --- | --- | --- |
| When does it occur? | Usually during **bind/listen/publish** | When **client attempts TCP connect** | When a phase exceeds its deadline |
| Typical signal | `port is already allocated` | `ECONNREFUSED` | `ETIMEDOUT`, curl 28, HTTP 504 |
| First place to inspect | Host IP:port, processes/Docker mappings | Target IP/port, listener, reject policy | DNS/route/firewall or app/proxy per phase |
| Quick check | `docker ps`, `ss`/PowerShell sockets | `docker inspect`, logs, TCP probe | `curl -v`, timings, proxy/app logs |
| Common fix | Change host port or coordinate listener | Fix bind, startup, port, network name | Fix route/policy or latency/deadlines/resources |
| What **NOT** to do | Kill unknown processes | Open all ports blindly | Set infinite timeouts or disable firewalls |

**Key takeaway:** Docker manages multiple network layers, yet a failed connection pinpoints **one broken link in the chain**. Effective troubleshooting finds that link with data: **is the container running → is publishing right → is DNS right → does TCP connect → do TLS/HTTP reply on time**. This keeps troubleshooting reliable across dev, testing, Docker Compose, and production deployments.

### Official References

- [Docker: Networking overview](https://docs.docker.com/engine/network/)
- [Docker: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Publishing container ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/)
- [Docker: Port publishing and firewall behavior](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker container port](https://docs.docker.com/reference/cli/docker/container/port/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker Compose: Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose file: services, ports, expose, healthcheck](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose CLI: docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Desktop: Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker: BuildKit configuration](https://docs.docker.com/build/buildkit/configure/)
- [curl: Connection timeout and transfer timeout](https://everything.curl.dev/usingcurl/timeouts.html)
- [curl: Exit codes](https://everything.curl.dev/cmdline/exitcode.html)
