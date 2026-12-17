# Distinguishing Container Loopback from Host Loopback

## Learning Objectives

In the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** module, a common issue is: “The service inside the container responds on `localhost`, but the host or another container cannot reach it.” One colleague might test `http://127.0.0.1:8080` on the host, while another colleague tests the same URL inside the container, yet **the two tests target two different network stacks** when the container uses its own network namespace.

This lesson guides you through **distinguishing container loopback from host loopback**, thereby isolating the root cause in sequence: symptom and access source → Docker network namespace → process bind address → published port → DNS/route/NAT/firewall → TCP → TLS/HTTP and logs. The goal is to gather evidence using measurement and observation tools, rather than modifying Docker or firewall rules by guesswork.

After this lesson, you will be able to:

1. Accurately explain `127.0.0.1`, `::1`, and `localhost` across the **host**, **container A**, **container B**, and shared network namespace modes.
2. Read diagrams of **loopback, eth0, veth, Linux bridge, gateway, DNAT/published port** and recognize how the path differs on Docker Desktop/rootless setups.
3. Distinguish between an application binding `127.0.0.1` versus binding `0.0.0.0` or `[::]` inside a container.
4. Understand the difference between a **container port**, a **host-published port** via `-p`, an `EXPOSE` declaration, and publishing all exposed ports via `-P`.
5. Connect between containers on a user-defined bridge using **container/service name + container port**, without defaulting to `localhost`.
6. Understand `host.docker.internal`, `host-gateway`, bridge gateway, `--network host`, and `--network container:...` along with their platform limitations.
7. Run **read-only, bounded** checks: `docker inspect`, `docker ps`, `docker network inspect`, `docker exec` for observation, `ss`, `ip`, `getent`, and `curl` when authorized.
8. Interpret `Connection refused`, `timeout`, `Name resolution failed`, HTTP 502/504, and TLS errors without blaming loopback for every failure.
9. Write an incident report capturing **request origin, actual destination, IP:port, namespace, network driver, bind, and published port**, correlating evidence from logs/captures.

> **Principle:** `localhost` means “the network namespace of the process initiating the connection,” not necessarily “the physical machine running Docker.” Do not open `0.0.0.0` or publish ports to the Internet just to test connectivity.

## 1. What Is Loopback and Why Does the Same 127.0.0.1 Reach Different Destinations?

The IPv4 address block `127.0.0.0/8` is reserved for loopback, commonly using `127.0.0.1`. IPv6 loopback is `::1`. Traffic to a loopback address **does not need to leave the network stack of the active namespace**. The name `localhost` may resolve to `127.0.0.1`, `::1`, or other addresses depending on the hosts file/resolver and application, so address family must be verified when errors occur only on IPv4 or IPv6.

A typical Linux Docker container using a bridge network has **its own network namespace** and its own `lo` loopback interface. Therefore:

~~~text
Host network namespace                  Container A network namespace
+-----------------------------+         +------------------------------+
| lo: 127.0.0.1, ::1          |         | lo: 127.0.0.1, ::1           |
| NIC: 192.0.2.10             |         | eth0: 172.18.0.2            |
|                             |         |                              |
| host curl 127.0.0.1:8080    |         | curl 127.0.0.1:8080          |
|    -> host loopback         |         |    -> container A loopback   |
+-----------------------------+         +------------------------------+
                            (not the same loopback)
~~~

Thus, if a server runs **inside container A** and binds `127.0.0.1:8080`, a request to `127.0.0.1:8080` **inside A** can succeed, whereas a connection from the host to `127.0.0.1:8080` tests the **host loopback**. The two IP:port strings are identical, yet **they do not point to the same socket**.

### 1.1. The Observation Point Determines Meaning

| Where the command is run | Where does `127.0.0.1:8080` point? |
| --- | --- |
| Terminal on Linux host | Socket on the **host** loopback |
| `docker exec` inside container A | Socket on **A**'s loopback |
| `docker exec` inside container B with its own netns | Socket on **B**'s loopback |
| Process using `--network host` on native Linux Docker Engine | Host network namespace, thus sharing host loopback |
| Process using `--network container:A` | **A**'s network namespace, sharing loopback with A |
| Process in a Kubernetes Pod sharing netns | Pod network namespace, sharing loopback within the Pod; this is a separate model |

**Do not apply the rule “every container has its own loopback” to containers intentionally sharing a network namespace.** Check `HostConfig.NetworkMode` and the runtime/platform first.

### 1.2. 127.0.0.1 Is Not the Container's eth0 IP

A bridge container typically has an IP such as `172.18.0.2` on `eth0`. That IP is the address used by peers on the container network or native Linux host to communicate given appropriate routing/firewall rules. It is **different from `127.0.0.1`**, which only goes to the loopback where the command is executed.

The addresses `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` in this lesson are documentation ranges. `172.18.0.0/16` is only a **Docker network example**, not a guaranteed default subnet on every machine.

## 2. Linux Docker Bridge: How Do Containers and the Host Communicate?

A user-defined bridge can have the following topology:

~~~text
              Linux host network namespace
   +-------------------------------------------------+
   | External NIC: 192.0.2.10                        |
   | lo: 127.0.0.1                                   |
   | bridge br-xxxx: 172.18.0.1                      |
   | vethA ---- bridge ---- vethB                    |
   +----|---------------------|----------------------+
        |                     |
  +-----|---------------+ +---|-------------------+
  | Container A netns   | | Container B netns     |
  | lo 127.0.0.1        | | lo 127.0.0.1          |
  | eth0 172.18.0.2     | | eth0 172.18.0.3       |
  | API :8080           | | Worker                |
  +---------------------+ +-----------------------+
~~~

On **native Linux Docker Engine with a bridge network**, there are typically veth pairs, a Linux bridge, IP addresses, and corresponding NAT/firewall rules. This is a conceptual model for reasoning about the **network path**, not a guarantee that every Docker installation uses `docker0` or subnet `172.17.0.0/16`.

On **Docker Desktop for Windows/macOS**, the Docker Engine and bridge typically reside inside a VM/network virtualization layer. The host OS cannot necessarily reach container IPs directly and may not see Linux bridges/veth interfaces from the host terminal. In **rootless Docker**, networking and port forwarding may also go through user-space networking. Therefore, **observations on Docker Desktop do not always reflect the Linux host namespace inside the VM**.

### 2.1. Components to Distinguish

- **lo inside the container:** local traffic within the container.
- **eth0 inside the container:** interface connected to the Docker network via an endpoint/virtual networking.
- **veth/bridge on Linux Engine:** supports forwarding between containers and the host per network driver/policy.
- **Bridge gateway:** an address like `172.18.0.1` may be the host's address on the bridge side on native Linux, yet **it is not the host loopback**.
- **Host published port:** a mechanism forwarding connections arriving at host IP:port to container IP:port (NAT/user-space forwarding depending on platform).
- **Remote client:** another machine connecting to host IP:port that must pass through firewalls, policies, and port bindings.

### 2.2. Container IPs Can Change

When a container is recreated or its network changes, an IP like `172.18.0.2` can change. For **multiple containers on the same user-defined bridge**, use **service/container-name DNS** where appropriate rather than hardcoding container IPs. If containers are on different networks, the service name may not resolve or be reachable, even when both run on the same Docker host.

## 3. Does the Application Bind 127.0.0.1, 0.0.0.0, or [::] Inside the Container?

An HTTP server must **bind its socket** to an address that incoming connections target. This difference determines whether a request from outside the network namespace can reach the listener.

~~~text
Container A netns:
  lo:   127.0.0.1
  eth0: 172.18.0.2

APP bind 127.0.0.1:8080:
  curl inside A to 127.0.0.1:8080  -> may succeed
  Container B to 172.18.0.2:8080    -> does not match that listener
  Host -p 8080:8080 forward to eth0 -> may be refused

APP bind 0.0.0.0:8080:
  curl inside A to 127.0.0.1:8080  -> usually OK via IPv4 wildcard
  Container B to 172.18.0.2:8080    -> may succeed if network/policy allows
  Host published port               -> may succeed if forwarding/firewall is right
~~~

### 3.1. Bind Address and Connection Reachability Table

| Address the application binds **inside container A** | Local from A | From B via A:8080 | Via host published port |
| --- | --- | --- | --- |
| `127.0.0.1:8080` | Reachable via A loopback | Usually no, because destination is A eth0 | Usually no, because forwarding targets A eth0 |
| `0.0.0.0:8080` | Reachable via IPv4 | Possible if both containers have route/network | Possible if publish/ACL/NAT are right |
| `172.18.0.2:8080` | Via that specific container IP, not A loopback | Possible if network/policy are right | Possible if forwarding targets that IP |
| `[::1]:8080` | A's IPv6 loopback | Not directly from another netns | Not via standard IPv4 publish |
| `[::]:8080` | IPv6 wildcard | Depends on IPv6 routing and socket options | Depends on IPv6 enable/publish and socket configuration |

**IPv6 caution:** `[::]` can accept IPv4-mapped connections if dual-stack is enabled, or IPv6-only if `IPV6_V6ONLY` is enabled. Do not assume `[::]:8080` is equivalent to an IPv4 `0.0.0.0:8080` listener.

### 3.2. “Binding 0.0.0.0” Changes Listen Scope, Not a Harmless Test

If a service binds `0.0.0.0`, it accepts connections on matching IPv4 addresses inside the **container namespace**, yet **that does not automatically expose it to the public Internet**. Actual exposure still depends on the Docker network, port publishing, host bind/firewall, upstream ACLs, and service auth. Even so, changing a bind from `127.0.0.1` to `0.0.0.0` **can open new access paths from peers on the container network**. Only propose changing it when you understand the security boundary and have approval.

### 3.3. A Service Healthy on 127.0.0.1 Is Not Enough

For example, processes like `python -m http.server`, Node.js, Spring Boot, ASP.NET Core, gRPC servers, or Redis can have **different bind defaults depending on framework/config/version**. An app returning HTTP 200 at `127.0.0.1` inside the container does not prove the app is listening on `eth0`. You must inspect the socket listener in the exact netns, app startup logs, and config.

## 4. Docker -p: Host Port Differs from Container Port

In a publish configuration like:

~~~text
Host 127.0.0.1:18080 --> Docker forwarding --> Container A 172.18.0.2:8080
       ^                                             ^
       |                                             |
     host port 18080                           container port 8080
~~~

The two port numbers **can be different**. The standard syntax is:

~~~text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

An **illustrative example—do not run directly on production**:

~~~bash
# LAB only with an authorized image/owner/port.
docker run --name lab-api -p 127.0.0.1:18080:8080 demo-api:local
~~~

Meaning: Docker is configured to forward TCP connections arriving at **host loopback port 18080** to **container TCP port 8080**. For a request to succeed, the container must have an appropriate listener **on the address targeted by forwarding**, typically the container eth0/IPv4 address, not just `127.0.0.1` inside the container.

### 4.1. Host Bind IP of -p Is Independent of the App Bind IP

These two pairs are distinct:

- **Host publish bind `127.0.0.1:18080`**: the host-side port targets host loopback to restrict external network access (still subject to engine version, firewall, and security policy).
- **Container app bind `0.0.0.0:8080`**: the app accepts IPv4 connections to matching addresses inside the container, including container eth0 when permitted by the network.

Combining **host loopback publish** + **container wildcard app bind** is commonly used for services intended to be accessed only from the host via a dedicated port, though Docker network peers and internal policies must still be accounted for.

### 4.2. Omitting HOST_IP in -p Can Expose the Port Broadly

~~~text
-p 18080:8080
~~~

If no host IP is specified, Docker typically publishes on host addresses per the default network binding and can make the port reachable from **other machines**, unless restricted by policy/firewall. On Linux, forwarding may occur via iptables/nftables or docker-proxy; on Desktop, a forwarding layer runs on the host/VM. **Do not assume `-p` is localhost-only by default.**

### 4.3. EXPOSE Differs from Published Port

`EXPOSE 8080` in a Dockerfile is **metadata/documentation about the application port**; it does not create a host listening port. `-P` (uppercase) tells Docker to publish exposed ports to host ports allocated by the system. `-p` (lowercase) specifies an explicit mapping.

| Declaration | Effect |
| --- | --- |
| `EXPOSE 8080` in image | Records metadata; does not automatically publish to the host |
| `docker run -p 127.0.0.1:18080:8080` | Publishes host loopback 18080 → container 8080 |
| `docker run -p 18080:8080` | Publishes host port 18080 on the configured host bind |
| `docker run -P` | Publishes exposed ports on host ports chosen by Docker |
| No port published | Containers on the same network can still communicate via container port if allowed |

**Container-to-container traffic does not need `-p`** when both peers can connect directly over a Docker network. Do not publish a port to the host just to work around a peer on the same user-defined bridge failing to resolve a service name.

### 4.4. Read Published Ports from Docker, Do Not Guess

~~~bash
# Read-only inventory; replace with an authorized container name.
docker ps --filter "name=lab-api" --format "table {{.Names}}\t{{.Ports}}\t{{.Status}}"

docker port lab-api

docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
docker inspect --format '{{.HostConfig.NetworkMode}}' lab-api
~~~

**Note:** `docker ps` may show `8080/tcp` without a publish arrow, meaning the container port **is not published**. Only an entry like `127.0.0.1:18080->8080/tcp` indicates a requested mapping. With host mode/rootless/Desktop or other network drivers, the display and actual datapath may differ.

## 5. Is “localhost” Right or Wrong? Matrix by Request Origin

Suppose container **api** runs an app on **container port 8080** and is attached to user-defined bridge **app-net**. Container **worker** is on the same `app-net`. The host publishes `127.0.0.1:18080:8080`. The API binds `0.0.0.0:8080`, and all connections are within authorized scope.

| Request origin | Destination address | Can it reach API? | Condition |
| --- | --- | --- | --- |
| Inside `api` | `127.0.0.1:8080` | Yes | API is listening and healthy |
| Inside `worker` | `127.0.0.1:8080` | **No**, if worker has its own netns | It is calling worker itself |
| Inside `worker` | `api:8080` | Possible | Same user-defined network, DNS and policy are right |
| Host shell | `127.0.0.1:18080` | Possible | Host publish/forward, app bind, and ACL are right |
| Host shell | `127.0.0.1:8080` | No due to the mapping above | Host only publishes 18080, unless another service uses 8080 |
| Another machine on LAN | `192.0.2.10:18080` | Usually **no** with loopback-only publish | Not bound externally on the host |
| Inside `api` | `host.docker.internal:18080` | Environment-dependent | That is a path to the host, not the default self-call path to API |
| Host shell | `172.18.0.2:8080` | Platform-dependent | Native Linux bridge may route directly; Desktop usually does not |

**Changing one fact** (for example, `api` binding only `127.0.0.1:8080`) can make both the host and worker rows **fail**, even though the row from `api` itself still works.

## 6. Container-to-Container: Call the Service Name, Not the Peer's localhost

On a **user-defined bridge network**, Docker typically provides DNS so containers can resolve container names and network aliases. Docker Compose typically creates a user-defined network for a project, allowing the **worker** service to call **api** by service name.

~~~text
User-defined bridge app-net

worker (172.18.0.3) ---- DNS resolve api ----> api (172.18.0.2)
worker sends TCP to 172.18.0.2:8080
api listens 0.0.0.0:8080
~~~

Example application address:

~~~text
Inside worker:
  http://api:8080/health

Avoid using:
  http://localhost:8080/health
  (because localhost inside worker is worker)
~~~

### 6.1. Does a Container Name Always Resolve?

No. Common conditions:

- Both containers must share a **common network**, and the name/alias must be advertised by Docker DNS in that scope.
- A **user-defined bridge** supports automatic DNS-based name resolution; the **default bridge** does not provide the same automatic name resolution behavior as a user-defined bridge.
- With Compose, the **service name** is usually more stable than a container IP, though actual connectivity still requires the right port and protocol.
- A container may have **multiple network interfaces**, so DNS/IP/path results must account for the shared network.
- Network policies/iptables/bridge isolation or a loopback-only service bind can still cause connections to fail even when DNS resolves properly.

### 6.2. Do Not Confuse Internal Port with Published Port

If Docker publishes `host:18080 → api:8080`, a worker container on the same network normally calls **`api:8080`**, **not `api:18080`**. Port 18080 is the host-side port in the mapping; it does not automatically open an additional 18080 listener inside `api`.

### 6.3. DNS Success Does Not Prove TCP/HTTP Success

Resolving `api` to a container IP only proves the DNS step. If TCP is refused, check the app bind/port/listener. If it times out, check network membership, ACLs/firewalls, and the datapath. If HTTP returns 503/504, inspect application/upstream logs instead of changing the network just because of a status code.

## 7. Container-to-Host: host.docker.internal and Bridge Gateway

Another problem: a process **inside a container** needs to call a service running **on the host**, such as a database or HTTP mock server.

**Common mistake:** setting `DATABASE_HOST=127.0.0.1` inside the container and expecting it to point to the database on the host. On a default Docker bridge, `127.0.0.1` is the container itself, so the host database will not automatically appear there.

### 7.1. Docker Desktop on Windows/macOS

Docker Desktop typically provides the name `host.docker.internal` so containers can reach the host via Desktop's networking integration:

~~~text
Container client -> host.docker.internal:5432 -> Host service
~~~

This name is **not `127.0.0.1` inside the container** and does not guarantee the host app is reachable unless the service bind, host firewall, forwarding, and permissions allow it. Docker Desktop networking via a VM is also not necessarily equivalent to the native Linux bridge gateway `172.17.0.1`.

### 7.2. Native Linux Docker Engine

The name `host.docker.internal` is **not necessarily created by default** inside containers. Docker Engine supports the special value `host-gateway` to map a name to an appropriate host gateway, for example via a container-creation option **when approved**:

~~~bash
# Illustrative container-creation config in LAB ONLY; do not apply directly to production.
docker run --add-host=host.docker.internal:host-gateway demo-client:local
~~~

A container on a user-defined bridge may see a gateway such as `172.18.0.1`, yet **do not assume the gateway is always 172.17.0.1**, and `host-gateway` mapping also depends on daemon/network configuration.

### 7.3. A Host Service Bound Only to 127.0.0.1 May Be Unreachable via Gateway

On native Linux, if the host database binds only `127.0.0.1:5432`, a container connecting to **bridge gateway IP:5432** will not match a listener restricted to host loopback. Changing DNS to the host gateway **does not automatically create reachability**. Consider a secure design solution such as a controlled proxy, binding the service to a protected interface, or a shared network namespace if approved.

On Docker Desktop, some forwarding mechanisms behave differently from native Linux; **do not generalize observations from one platform to all platforms**.

### 7.4. Why Not Immediately Recommend Binding 0.0.0.0?

Opening a host database on all interfaces can expose the service to the LAN/Internet, break segmentation, or bypass auth requirements. If the goal is for a container to call a service on the host, first identify the **platform, source container, host bind, firewall, and allowed access scope**, then choose a secure architecture rather than opening ports indiscriminately.

## 8. Network Modes Change Conclusions About localhost

Docker supports multiple network modes. Loopback semantics must be checked against the **actual network namespace**, not just the word “container.”

| Network mode | Loopback from a process inside the container | Characteristics |
| --- | --- | --- |
| `bridge` | Container's own netns | Common; uses eth0, bridge/NAT |
| User-defined `bridge` | Container's own netns | Has container/service-name DNS on shared network |
| `none` | Own netns with loopback only (verify `lo` state) | No default network egress |
| `host` (native Linux) | **Shares host netns and host loopback** | No separate `-p` mapping; ports may conflict with host |
| `container:other` | **Shares container `other`'s netns** | Both processes share loopback and addresses/ports |
| Some other container/pod runtimes | Depends on netns sharing | Cannot assume each process has its own localhost |

### 8.1. --network host on Linux

With native Linux host networking, the container process uses the host's network namespace. Thus, from that process, `127.0.0.1:8080` is the host loopback; if an authorized host listener exists on port 8080, the process can call it. However, this mode **reduces network isolation**, can conflict with host ports, and `-p` has no bridge-style publish meaning (often ignored or warned about).

**Do not switch to host networking just to fix a localhost error.** That is an architectural/security decision, not a diagnostic step.

### 8.2. Docker Desktop Host Network Requires Version/Feature Verification

Docker Desktop can support host networking in certain versions/configurations when an option is enabled, though host ↔ Linux VM semantics/limitations differ from native Linux Engine. Do not assert that `--network host` on every Desktop setup behaves identically to a physical Linux host netns. Record the actual version, OS, and feature configuration.

### 8.3. --network container:A and Shared netns

Two containers sharing **the same network namespace** share `127.0.0.1`, even though processes and filesystems may be separate. However, binding the same port will conflict, and Docker restricts certain network-related options when sharing a namespace. This is an important exception to “localhost is only the container itself.”

### 8.4. None Is Not a DNS Error

A container using `--network none` intentionally lacks a default external network interface. The application can still call its own loopback if the interface is up; you cannot expect routes to the Internet or bridge peers. If `curl localhost` works while HTTP calls from the host fail, verify the network mode first rather than editing DNS.

## 9. IPv4, IPv6, and the localhost Address

The name `localhost` is a **hostname**, not a single literal IP. The resolver inside a container may return `::1` before `127.0.0.1` or vice versa, depending on `/etc/hosts`, NSS, and the client.

If a server listens only on `127.0.0.1:8080` while a client attempts `::1:8080`, the connection may be refused even though the IPv4 listener is healthy. To distinguish:

~~~bash
# ONLY when the target container has curl and the endpoint is authorized.
curl -4 --connect-timeout 3 --max-time 8 -v http://localhost:8080/health
curl -6 --connect-timeout 3 --max-time 8 -v http://localhost:8080/health
~~~

`-4`/`-6` tests each address family; `curl` failing over IPv6 does not prove IPv4 is broken. If the container does not have IPv6 enabled or lacks a usable IPv6 route, note that explicitly. **Do not disable IPv6 or edit `/etc/hosts` just to hide symptoms before understanding the app.**

### 9.1. Host IPv4 and IPv6 Publishing Can Differ

Docker port publishing can bind host IPv4, IPv6, or both depending on options, Docker version, and network setup. `127.0.0.1:18080` applies only to IPv4 host loopback; `[::1]:18080` is IPv6 loopback. Do not infer from an IPv4 mapping that IPv6 host loopback is also published.

### 9.2. TLS Certificates and localhost

When testing `https://127.0.0.1:8443`, the TLS certificate may be valid for `api.example.test` rather than a loopback IP. TCP succeeding followed by TLS verification failure **is not a Docker network error**. Preserve the proper hostname/SNI and authorized endpoint; do not add `-k` or disable verification to “fix” the error.

## 10. Read-Only Docker Observation Commands Without Modifying Containers

Before running any `docker` command, verify the right Docker context/daemon, permissions, and container name. `docker inspect` output can return sensitive network details; extract only needed fields and never expose secrets or environment variables.

~~~bash
# Version and Docker context show which daemon you are inspecting.
docker version
docker context show

# View only the container and published ports.
docker ps --filter "name=lab-api" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# Network mode, port mappings, and container IP.
docker inspect --format '{{.HostConfig.NetworkMode}}' lab-api
docker inspect --format '{{json .NetworkSettings.Ports}}' lab-api
docker inspect --format '{{json .NetworkSettings.Networks}}' lab-api

# Bounded logs; do not follow indefinitely.
docker logs --since 10m --tail 100 lab-api
~~~

**Caution:** `docker inspect` should not dump full `Config.Env` if it contains passwords/tokens. `docker logs` may also contain credentials or request payloads and must be protected.

### 10.1. Reading Network Members and Gateways

~~~bash
# Inspect only networks authorized by the owner.
docker network inspect app-net

# If viewing the host bridge on native Linux is needed and authorized.
ip -br addr
ip route
~~~

Do not assume a network's subnet based on the default name `docker0`; user-defined bridges usually have names like `br-...`, and Docker Desktop bridges may reside inside a VM. In `network inspect` output, review **driver**, **IPAM subnet/gateway**, and **connected containers**, and avoid pasting raw output into public tickets if it contains internal data.

### 10.2. docker exec Spawns an Observation Process

`docker exec` **launches a new process inside the container**; the inner commands may be read-only, yet they still require Docker permissions and create brief CPU overhead. Use only on authorized containers, and avoid installing tools or editing production configs.

~~~bash
# Internal checks inside a container that has sh and corresponding tools.
docker exec lab-api sh -c 'hostname; ip -br addr; ip route'
docker exec lab-api sh -c 'ss -lnt'
docker exec lab-api sh -c 'getent hosts localhost'
~~~

Minimal images such as distroless may **lack a shell, ip, ss, getent, or curl**. The error `exec: "sh": executable file not found` indicates **missing tools**, not broken TCP/routing. Use app logs, health instrumentation, or an approved debug workflow; do not modify the image/deployment just to install tools.

## 11. Testing at the Exact Source and Destination Points

A solid investigation **measures from multiple points**:

1. **Inside the api container:** what does the listener bind to? Can it call `127.0.0.1:8080` locally?
2. **Inside the worker container:** what IP does DNS resolve `api` to? How does calling `api:8080` behave?
3. **Host shell:** what host IP:port does Docker publish? Does calling `127.0.0.1:18080` traverse the mapping?
4. **Remote machine if in scope:** is the host port bound to the LAN and allowed by ACLs/firewalls?
5. **Logs and packet captures:** does the request reach the service? If not, at which hop does it stop?

### 11.1. Bounded curl Commands When Authorized

~~~bash
# Host -> host-published localhost port, only when authorized.
curl -4 --connect-timeout 3 --max-time 8 -v http://127.0.0.1:18080/health

# Inside API container -> API's own loopback, if curl is present.
docker exec lab-api sh -c 'curl -4 --connect-timeout 3 --max-time 8 -v http://127.0.0.1:8080/health'

# Inside worker -> service name on shared network, if curl is present.
docker exec lab-worker sh -c 'curl -4 --connect-timeout 3 --max-time 8 -v http://api:8080/health'
~~~

Do not run an infinite `curl` loop or load test that saturates the link. `curl` creates real HTTP connections; choose an authorized health endpoint and avoid GET requests on endpoints with side effects.

### 11.2. Reading Listeners in the Right Namespace

On native Linux Docker Engine, to see what the app listener binds, `ss -lnt` **inside the container** might output:

~~~text
State  Recv-Q Send-Q  Local Address:Port
LISTEN 0      128     127.0.0.1:8080
~~~

This is evidence that the listener listens only on A's loopback. Checking `ss -lnt` on the **host** may or may not show a host-published listener depending on Docker NAT/user-space proxy; **the absence of a host `:18080` socket in `ss` alone does not prove Docker failed to publish**. You must inspect the Docker mapping and verify with a real connection test.

### 11.3. Failure at One Point Is Not Enough to Locate the Fault

If `docker exec api curl localhost` succeeds while `curl host:18080` fails, several hypotheses remain: API bound to loopback, wrong container port, Docker forwarding/ACL, Docker Desktop VM, different host bind, host firewall, or the two tests using **different protocols/addresses**. Reaching a conclusion requires correlating the listener, `docker port`, and DNS/routes in the proper namespaces.

## 12. Distinguishing DNS, Connect, TLS, and HTTP Errors

| Symptom | Suspect layer | Differentiating check |
| --- | --- | --- |
| `Could not resolve host: api` | Docker DNS/network membership | Shared network? Correct service name? |
| `Connection refused` to container IP:port | No matching listener or RST/policy | `ss -lnt` inside api, bind IP, container port |
| `Connection refused` at host loopback | Missing host mapping/listener, Docker forwarding, or target refusal | `docker port`, host IP/port, app listener |
| `Connection timed out` | Packet/filter/route/return path, unresponsive service | Route/ACL, bounded two-sided packet trace |
| TCP OK but `SSL certificate problem` | TLS hostname/trust | SNI, cert SAN/chain, DNS name |
| HTTP 404 | App/router/URL | Path/Host header, app logs |
| HTTP 502/504 from proxy | Upstream/proxy/application | Proxy→backend socket, request ID, upstream logs |
| Container DNS OK, TCP timeout | Transport or policy, not DNS itself | Listener, route, firewall/ACL, packet capture |
| Host curl OK, worker localhost fails | Worker localhost is not api | Use `api` service name on shared network |

### 12.1. Refused Differs from Timeout

`Connection refused` typically corresponds to a TCP RST or local error when no matching listener/forward exists. `Timeout` indicates no timely response—for instance due to firewall drops, route/return path issues, or a hung service—but does not identify which hop failed from the message alone. If a packet capture has gaps, check capture drop stats before blaming a router for packet loss.

### 12.2. TCP Connected Differs from Application Healthy

A published port can complete the TCP handshake while the app returns 500, the proxy returns 504, or the TLS handshake fails. Do not modify the Docker bridge/NAT when evidence shows TCP reached the right process; follow request IDs, HTTP status codes, upstream dependencies, and logs.

## 13. Distinguishing Five Addresses Commonly Called “Host”

The word “host” in operations discussions is often ambiguous. Ask the reporter for the **exact address, port, and request origin**, because these concepts differ significantly:

| Term | Example | Nature |
| --- | --- | --- |
| Host loopback | `127.0.0.1` in host terminal | Local endpoint of the host namespace |
| Container loopback | `127.0.0.1` inside `api` | Local endpoint of the API netns |
| Host bridge gateway | `172.18.0.1` | Gateway IP on a native Linux Docker bridge if configured on that network |
| Host LAN IP | `192.0.2.10` | Host NIC address reachable per route/firewall |
| Host published endpoint | `127.0.0.1:18080` | Host listener/forwarding endpoint published by Docker |
| Docker Desktop special hostname | `host.docker.internal` | Internal name supporting the container → host path in suitable environments |

**A bridge gateway IP is not loopback**, even though both belong to the Linux host. A host service bound only to `127.0.0.1` may **not** listen on the bridge gateway IP. A host published endpoint might map to **a different container or different port** than the label a colleague gave.

### 13.1. Minimum Questions When Receiving a Bug Report

Instead of asking “Can you ping localhost?”, ask:

1. **Where was the command run?** Host shell, API container, worker container, WSL2 guest, Docker Desktop VM, or another machine?
2. **Exact command?** Full URL/protocol, hostname/IP, port, IPv4/IPv6.
3. **Where is the target service expected to run?** Host process, container process, proxy, or sidecar?
4. **What does the listener bind?** `127.0.0.1`, `0.0.0.0`, container IP, or `[::]`?
5. **What path must it traverse?** Container DNS, bridge, host publish, NAT, firewall, proxy.
6. **Verbatim error and timestamp?** Refused, timed out, DNS, TLS, HTTP 502/504.

These details prevent two people from “both curling localhost” while testing **completely different network stacks**.

## 14. Docker Compose Example: API and Worker on the Same Network

Suppose an internal system has two services: **api** listening on TCP/8080 and **worker** calling the API. The example below is an **illustrative configuration for lab use only**, not a file learners should deploy to production. The images `demo-api:local` and `demo-worker:local` are hypothetical names; running it requires an actual authorized app/image.

~~~yaml
services:
  api:
    image: demo-api:local
    environment:
      APP_BIND: "0.0.0.0"
      APP_PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - app-net

  worker:
    image: demo-worker:local
    environment:
      API_BASE_URL: "http://api:8080"
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
~~~

The variables `APP_BIND`/`APP_PORT` only take effect **if the sample application itself actually reads them**. A Compose configuration does not automatically force an arbitrary binary to bind a specific IP.

### 14.1. Access from the Host

An authorized host can call **`http://127.0.0.1:18080/health`** because Compose publishes **host port 18080** to **API container port 8080**. Inside API, the app must listen on an appropriate address such as `0.0.0.0:8080`. If the app binds only `127.0.0.1:8080` inside the container, host publishing may fail to reach that listener.

### 14.2. Access from Worker

Worker uses **`http://api:8080/health`**, because `api` is the service name on the user-defined network. If worker uses `http://localhost:8080`, it targets **worker loopback**, where normally no API listener exists.

Worker **does not need to call host port 18080**, because it has a direct network path to API container port 8080. Host port publishing serves paths from the host/other sources per policy; it does not create a mandatory communication path between containers.

### 14.3. Does Having No `ports` Mean Containers Cannot Talk?

No. If you omit the `ports` section of `api`, `worker` and `api` can still communicate over the shared user-defined bridge network if routing/policy and the app bind allow it. **`ports` publishes to the host**; it does not declare every port reachable inside the Docker network.

### 14.4. Failure Appearing Only After Moving from Compose to docker run

An app may call `api` successfully in Compose due to user-defined bridge service discovery. When run standalone on the default bridge where service names are not auto-resolved by the same mechanism, it can hit a DNS error. Do not change the URL to `localhost`; verify **network membership and name resolution policy**.

## 15. Nine-Step Low-Impact Diagnostic Workflow

### Step 1 — Record Symptoms and Scope

Record the verbatim error, endpoint, protocol, source IP:port, destination URL/IP:port, UTC timestamp, app/container IDs, and affected users. Distinguish `Connection refused` from DNS lookup errors, TLS alerts, and HTTP status codes.

### Step 2 — Identify Docker Context and Platform

Verify whether this is native Linux Docker Engine, Docker Desktop for Windows/macOS, rootless Docker, or a VM/WSL environment. Record Docker version and context. **Do not assume the host shell is always the Docker daemon's host namespace.**

### Step 3 — Check NetworkMode and Network Membership

Read `docker inspect` for the exact container: `HostConfig.NetworkMode`, `NetworkSettings.Networks`, driver, container/network IP, and gateway. If mode is `host` or `container:other`, adjust your localhost hypothesis for the shared netns.

### Step 4 — Verify the Application Binds the Right Address

Inside the API container or from app startup logs, determine whether the socket listener is `127.0.0.1:8080`, `0.0.0.0:8080`, `[::]:8080`, or a specific address. Do not infer from `EXPOSE` or `docker ps` that the app is definitely listening.

### Step 5 — Check Container-to-Container DNS and Direct Path

If the request originates from `worker`, check whether both services share a **common network**, what `api` resolves to inside `worker`, and whether `worker` tries **`api:8080`** or **`localhost:8080`**. Run a small, authorized, protocol-accurate connection test.

### Step 6 — Check the Host-Published Endpoint If That Is the Intended Path

Read `docker port`/`NetworkSettings.Ports`: host IP, host port, container port, protocol. If the mapping is `127.0.0.1:18080:8080`, test host loopback **18080**, not host **8080** by mistake.

### Step 7 — Check Container-to-Host Direction When Required

If the service lives on the **host**, check how the container finds the host address: `host.docker.internal` on Desktop, `host-gateway` mapping, or bridge gateway on native Linux. Verify whether the host service binds an allowed interface and whether the firewall permits it; do not switch to `0.0.0.0` blindly.

### Step 8 — Correlate TCP/TLS/HTTP Layers and Logs

If connect succeeds but HTTP fails, follow request IDs, upstream dependencies, and TLS logs. If refused/timed out, collect route/bridge/NAT/firewall evidence and a bounded capture if needed. On Docker Desktop, account for the VM/forwarding layer before blaming veth/bridge on the host OS.

### Step 9 — Report Evidence and Propose Controlled Changes

Present **source namespace → destination IP:port → listener bind → Docker mapping → test results → limitations**, noting competing hypotheses. Only with an owner and approval should you modify bind addresses, published ports, network mode, firewall, or Compose config; establish a baseline, canary, and rollback.

## 16. Packet Capture: Proving the Path While Remembering Capture Limits

When socket and Docker metadata observation are insufficient, packet capture can help locate where **SYN/SYN-ACK/RST** appear. However, you must pick the right network namespace and interface.

### 16.1. Capture Point Changes What You See

~~~text
Client from LAN
   |
   v
Host NIC (192.0.2.10:18080)
   |
   v
Docker NAT/port forwarding
   |
   v
Bridge/veth (172.18.0.2:8080)
   |
   v
Container eth0 -> App listener
~~~

- Capturing on the **host NIC** may show destination host port 18080.
- Capturing on **bridge/veth** on native Linux may show destination container IP:8080 after NAT, depending on the forwarding path.
- Capturing **inside the container** shows packets entering container eth0, not necessarily the host pre-NAT IP/port.
- Traffic from **API calling API loopback** may exist only on **`lo` inside the container**, never traversing bridge/veth.
- On Docker Desktop, bridge/veth may **reside inside the VM**, invisible from a Windows/macOS host shell.

If a host NIC capture does not show a request where API calls `127.0.0.1` inside the container, that is **normal**: loopback packets do not need to leave the container namespace.

### 16.2. Bounded Capture Command for Native Linux

~~~bash
# ONLY on an authorized interface/flow; IP addresses are illustrative.
# Maximum 12 seconds or 200 packets, whichever comes first.
sudo timeout -s INT 12 tcpdump -ni eth0 \
  -c 200 -s 128 \
  'tcp and host 192.0.2.10 and port 18080'
~~~

This command observes the **host NIC** with the example filter; if traffic goes only over host loopback or container bridge, **not seeing packets on `eth0` does not prove the packets never existed**. Verify the real interface/namespace and Docker forwarding path first. When reviewing a pcap, check `packets dropped by kernel`, NIC/capture losses, and snaplen; missing records do not automatically prove router drops.

### 16.3. Avoid Relying on Packet Capture to Confirm localhost

If an application binds only loopback, `ss` inside the container and a small `curl` test at the right source are usually enough to distinguish. Do not enable host-wide promiscuous capture or record full TLS payloads just to determine a listener IP.

### 16.4. NAT Can Change Destination IP:Port

A pre-NAT packet may carry `192.0.2.10:18080`, whereas post-Docker-forwarding carries `172.18.0.2:8080`. When comparing two pcaps, correlate NAT mappings and timestamps rather than filtering only by a single fixed 5-tuple. With user-space proxies or a Desktop VM, there may be **two independent TCP connections** instead of a pure DNAT forwarding path.

## 17. Security, Reliability, and What Not to Do

Loopback is often used as a **soft security boundary**: a process intends to accept only local traffic. Changing bind or publish settings can accidentally expose a service to a broader network zone.

### 17.1. Common Risks

| Action | Risk |
| --- | --- |
| Changing app bind from `127.0.0.1` to `0.0.0.0` | Other peers on the container network can reach it |
| Changing `-p 127.0.0.1:18080:8080` to `-p 18080:8080` | Host port may become reachable from multiple interfaces/LAN |
| Using `--network host` | Reduces network isolation, causes port conflicts, widens exposure surface |
| Disabling iptables/nftables or firewall | Alters policy across many services, creating vulnerabilities |
| Using `--privileged` to debug | Excessively broad container privileges, unnecessary for routine checks |
| Running scripts to install curl/ss into production containers | Alters image/runtime, potentially violating immutability and policy |
| Enabling unbounded host-wide tcpdump | Causes load, capture drops, and captures sensitive data |
| Posting raw `docker inspect` or env | Can leak tokens/secrets/internal topology |

In all cases, use **read-only commands first**, verify the owner, and clarify the access goal. If real changes are needed for a durable fix (bind address, proxy, segmentation), test in an approved lab/canary with a rollback plan.

### 17.2. Docker API Access Is Also Sensitive

Anyone with control over the Docker daemon can wield significant control over the host and containers. Only use `docker exec`, `docker inspect`, and network commands within your authorized scope; never expose the Docker daemon TCP API or mount the Docker socket into a container solely for debugging convenience.

### 17.3. A “localhost OK” Health Check Is Limited Evidence

A Docker health check may run **inside the container** using `127.0.0.1:8080`; it can report `healthy` even when the host published port is wrong or container peers cannot connect. Conversely, a health check may fail due to a missing binary/path while the service still serves network traffic. Read the **Healthcheck command**, timing, and logs instead of equating `healthy` with externally reachable.

## 18. Tricky Variants: Rootless, Sidecar, and Reverse Proxy

### 18.1. Rootless Docker

Rootless Docker can use user-space networking/port forwarding and has different constraints compared to a rootful Linux bridge. Paths from host to container or container to host **do not necessarily match the `docker0`/veth model on a rootful host**. Record the mode explicitly and inspect the actual mapping/behavior; do not ask to edit host iptables if the datapath primarily uses rootless forwarding.

### 18.2. Sidecar Sharing a Namespace

If two processes/containers share a network namespace—for instance an intentional sidecar pattern—they can call each other on `127.0.0.1:PORT`. This is a **valid exception** to the rule that each bridge container has its own network. In a Kubernetes Pod, containers share a Pod-level network namespace so localhost between containers in the Pod can work; do not apply that reasoning to two independent Docker Compose services.

### 18.3. Where Does the Reverse Proxy Run?

Two models must be separated:

~~~text
Model 1:
Host Nginx -> published host port -> API container

Model 2:
Proxy container -> api:8080 on shared Docker network
~~~

In Model 1, the proxy on the host uses the **host-published port** if designed that way. In Model 2, the proxy container uses the **service name + container port**, not `localhost` by default. If the proxy and API share a netns, localhost can be valid, though that is a different configuration.

### 18.4. localhost in Environment Variables Can Be a Legacy Configuration Artifact

Before containerization, an app may have had `API_URL=http://localhost:8080` because all processes ran on the host. When split into two independent containers, that URL must be re-evaluated against the topology. Do not replace the URL with `0.0.0.0`: **`0.0.0.0` is a wildcard bind address, not a proper destination address for a client calling a service**. The target must be a **DNS service name, an appropriate container/host address, or a proxy endpoint**.

### 18.5. Docker DNS and Custom Networks Do Not Replace Firewalls

Two containers can resolve each other yet fail to connect if the application binds loopback, or due to network isolation, bridge filtering, host firewall, or an incorrect proxy path. DNS success proves name→IP resolution; **it does not prove TCP/HTTP success**.

## 19. Twelve Diagnostic Scenarios with Solutions

### Scenario A — Inside API `curl localhost` Is OK, Host Calling Published Port Is Refused

**Facts:** API inside the container returns HTTP 200 on `127.0.0.1:8080`. Docker mapping is `127.0.0.1:18080->8080/tcp`. Inside the container, `ss -lnt` shows a `127.0.0.1:8080` listener, with no listener on eth0/wildcard.

**Interpretation:** The app binds only container loopback, so host-forwarded traffic arriving at container eth0 does not match any listener. Review permissions/security before moving the app bind to an appropriate interface; do not add host ports or edit DNS to fix it.

### Scenario B — Worker Calls localhost and Hits Connection Refused

**Facts:** API and worker are on the same user-defined bridge; API listens on `0.0.0.0:8080`. Worker is configured with `API_URL=http://localhost:8080` and gets refused.

**Interpretation:** `localhost` inside worker is **worker loopback**. Use **`http://api:8080`** via service discovery if designed/allowed, and verify network membership and port. No host port publish is needed for peers on the same Docker network.

### Scenario C — EXPOSE 8080 Present, Yet `docker port` Has No Mapping

**Facts:** Dockerfile has `EXPOSE 8080`, `docker ps` shows `8080/tcp` without `HOST_PORT->8080`. Host calling `localhost:8080` is refused.

**Interpretation:** `EXPOSE` is metadata and **does not automatically publish to the host**. If architecture requires host access, define an authorized port mapping; do not conclude the app/container isn't running solely from host localhost refused.

### Scenario D — Host Publishes Port 18080, Yet User Calls 8080

**Facts:** `docker port api` reports `8080/tcp -> 127.0.0.1:18080`; app binds wildcard; host `127.0.0.1:18080` returns 200; host `127.0.0.1:8080` is refused.

**Interpretation:** The user confused the **host port** with the **container port**. Do not change the app to also listen on 18080; document the correct host-side endpoint.

### Scenario E — Container Calls Host Database via localhost

**Facts:** DB runs on the host; app container sets `DB_HOST=127.0.0.1` and gets refused. Docker bridge has its own netns.

**Interpretation:** The container is calling itself, not the host DB. On Desktop, `host.docker.internal` can be used when the host service is accessible; on native Linux, check gateway/`host-gateway` and host bind/firewall. **Do not expose the database on `0.0.0.0` blindly.**

### Scenario F — Using Bridge Gateway, Yet Host DB Still Refused

**Facts:** Host DB listens on `127.0.0.1:5432`; container calls bridge gateway `172.18.0.1:5432` and gets refused.

**Interpretation:** The gateway IP is not host loopback; a DB bound only to `127.0.0.1` will not match. Use an approved secure forwarding/binding solution rather than editing DNS or random iptables rules.

### Scenario G — localhost Works on Native Linux Host Network

**Facts:** With `--network host` on native Linux Docker Engine, the container process calls `127.0.0.1:5432` and reaches the host DB.

**Interpretation:** Host networking shares the host netns, so localhost is shared. **Do not use this result to claim bridge mode is broken**; the two network modes have different semantics. Switching to host mode requires evaluating permissions and ports.

### Scenario H — Two Containers Share a Network Namespace

**Facts:** Container B runs with `--network container:A`; B calls `localhost:8080` to A's listener and succeeds.

**Interpretation:** Both processes share a netns, so it is **the same loopback**. Check `HostConfig.NetworkMode` before asserting localhost is wrong.

### Scenario I — Docker Desktop Host Calling Container IP Fails, Published Port Succeeds

**Facts:** On a Windows/macOS machine with Docker Desktop, the host calling `172.18.0.2:8080` times out, whereas `127.0.0.1:18080` returns 200.

**Interpretation:** The container bridge IP may live inside a Linux VM, so the host OS has no direct route to that IP; the published port via Docker Desktop forwarding is the supported path. Do not apply the native Linux bridge model to a Windows/macOS host.

### Scenario J — localhost Resolves to IPv6 ::1, App Listens Only on IPv4

**Facts:** Inside the container, `curl -4 localhost:8080` is OK; `curl -6 localhost:8080` is refused; the app listens on `127.0.0.1:8080` without `[::1]:8080`.

**Interpretation:** This is an IPv4/IPv6 listener difference, **not a broken bridge network**. Verify the resolver and app socket family; do not disable IPv6 by guesswork.

### Scenario K — Proxy Container Returns 502 Even Though Host Publish Is Healthy

**Facts:** Host calling `127.0.0.1:18080` to API returns 200. Proxy container configures upstream `http://localhost:8080` and returns 502.

**Interpretation:** Proxy's localhost is the **proxy container**, not API. On a shared bridge, the proxy should use `api:8080` when permitted by architecture; check proxy upstream logs and DNS. Host publish success does not prove the proxy container knows the path to API.

### Scenario L — Container Healthcheck Is Healthy, Yet Another Machine Cannot Reach It

**Facts:** Healthcheck calls `127.0.0.1:8080` inside API and reports healthy. Docker publishes `127.0.0.1:18080:8080`, and another LAN machine accessing host IP:18080 fails.

**Interpretation:** Healthcheck verifies the local API path; host publish is restricted to loopback, so remote LAN hosts normally cannot reach it. This may be an **intended security policy**. Do not change the host bind to all interfaces just to make the healthcheck “remotely reachable.”

## 20. Evidence Collection Log Template

~~~text
Incident ID and observer:
Verbatim symptom/error, HTTP/TLS code, and UTC:
Target URL, hostname, protocol, port, and actual IP:
Request origin: host/remote/container A/container B:
Docker Engine context/version and OS/platform:
Docker Desktop/rootless/native Linux/VM/WSL:
Container name/ID, owner, and service:
NetworkMode/NetworkDriver:
HostConfig.NetworkMode and container network membership:
Network subnet/gateway, eth0, lo, and container IP:
API listener process, bind IP:port, IPv4/IPv6:
EXPOSE metadata (if any):
Published host IP:port -> container IP:port:
docker port / NetworkSettings.Ports snapshot:
Do containers share a network/netns?
DNS service name and resolution result at source:
Is host.docker.internal / host-gateway configured?
Host service bind address and relevant firewall rules:
Host NAT/port forwarding path, proxy path:
Test from inside API (URL and HTTP/TCP result):
Test from worker (URL and HTTP/TCP result):
Test from host shell (URL and HTTP/TCP result):
Test from remote client if authorized:
ss/ip/route/read-only commands and minimal output:
Application/proxy logs, request ID, UTC timestamps:
Packet capture points/filter/time/capture dropped stats:
Observations E1/E2/E3 with sources:
Competing hypotheses H1/H2:
Next low-impact check:
Proposed change, authorization, baseline, canary, rollback:
Scoped conclusion and what remains unproven:
~~~

### 20.1. Example of an Evidence-Based Conclusion

> During the 02:10–02:14 UTC window, container `api` was running on a user-defined bridge with IP `172.18.0.2`. `docker port api` showed mapping `127.0.0.1:18080->8080/tcp`. Inside API, the TCP listener socket bound only `127.0.0.1:8080`; a local call returned HTTP 200. From the host, connecting to `127.0.0.1:18080` was refused. These facts **support the hypothesis that published traffic cannot reach a listener bound solely to container loopback**. The next step is to verify the policy/intended app bind address and host access design, rather than changing the bridge subnet or firewall by guesswork.

A valuable report must distinguish **the target of each localhost**, **host vs. container ports**, and **the layer returning the error**.

## 21. Self-Assessment Exercises with Answers

### Exercise 1 — Are Two localhosts the Same?

Host runs `curl localhost:8080` and container A runs the same command. Do they necessarily call the same process?

**Answer:** No. If A has its own netns, host localhost is host loopback and A localhost is A loopback. Only modes sharing a netns can make them refer to the same stack.

### Exercise 2 — API Binds Only Container Loopback

App A binds `127.0.0.1:8080`; B on the same bridge calls `api:8080` and is refused. Analyze.

**Answer:** B calls A via A's eth0/container network IP, not A's loopback. A listener bound only to 127 does not match the eth0 address; check the bind design and policy.

### Exercise 3 — API Binds Wildcard

App A binds `0.0.0.0:8080`. Does that automatically expose it to the public Internet?

**Answer:** Not automatically. It opens listening on matching IPv4 addresses within A's netns; reachability depends on network membership, host port publishing, and firewalls.

### Exercise 4 — Host Port Differs from Container Port

Configured `-p 127.0.0.1:18080:8080`. Which port should the host call?

**Answer:** `127.0.0.1:18080`. The container port is 8080.

### Exercise 5 — Which API URL Should Worker Call?

Worker and API share a user-defined bridge, and API binds wildcard `:8080`. Worker calling `localhost:8080` fails. Preferred target?

**Answer:** `api:8080` or a valid service alias on the shared network, because worker's localhost is worker itself.

### Exercise 6 — Does EXPOSE Publish?

Dockerfile has `EXPOSE 8080` and no `-p`. Is host `localhost:8080` automatically published?

**Answer:** No. `EXPOSE` is metadata; `-p` or `-P` is required to request host publishing.

### Exercise 7 — Is the Gateway Host localhost?

Container calls `172.18.0.1:5432`, while host DB binds `127.0.0.1:5432`. Will it connect by default?

**Answer:** No. The bridge gateway IP differs from host loopback; a listener bound only to 127 does not automatically accept traffic on the gateway.

### Exercise 8 — Docker Desktop and host.docker.internal

Is `host.docker.internal` always automatically available on every Linux Docker Engine?

**Answer:** No. Docker Desktop usually supports it; native Linux requires checking the daemon or configuring `host-gateway`/hosts per policy.

### Exercise 9 — Host Mode

On native Linux Docker Engine, a container uses `--network host`. Whose loopback is inside?

**Answer:** It shares the host network namespace, so `127.0.0.1` is host loopback. Security and isolation trade-offs must be weighed; it is not an arbitrary fix.

### Exercise 10 — Shared Namespace

B runs `--network container:A`. Can B use localhost to call A?

**Answer:** Possibly, because both containers share a network namespace and loopback, provided A has a listener on that port.

### Exercise 11 — Docker Desktop Container IP

A macOS host cannot ping/curl the bridge container IP directly, yet the host-published port works. Does this prove the app/container is broken?

**Answer:** No. The bridge IP may live in a VM not directly routable from the host OS; published forwarding is the appropriate access path.

### Exercise 12 — 127 vs ::1

`curl -4 localhost:8080` is OK, `curl -6 localhost:8080` is refused. Does this prove bridge NAT is broken?

**Answer:** No. The app may listen only on IPv4 loopback without an IPv6 listener.

### Exercise 13 — TLS Error on Host localhost

TCP connects to the host-published HTTPS port, but cURL reports certificate name mismatch. Should you edit the Docker bridge?

**Answer:** No. TCP already reached the endpoint; check hostname/SNI and certificate SAN/chain, and do not disable TLS verification.

### Exercise 14 — Healthcheck Healthy, Yet Remote LAN Unreachable

Docker healthcheck inside A uses `127.0.0.1:8080`, and the host port is published only on `127.0.0.1`. Why can't another LAN machine reach it?

**Answer:** The healthcheck tests only local A. Host loopback publishing usually blocks direct remote LAN access; this may be intentional security design.

### Exercise 15 — A Single Host `ss` Command Doesn't Show the Port

`docker port A` shows a mapping, yet host `ss -lnt` does not show the published port. Does this prove Docker is not forwarding?

**Answer:** Not yet. Docker may use NAT rather than a host userspace listener; check inspect/mapping and run an authorized TCP probe.

### Exercise 16 — When Should You Change Network Mode?

Worker calling localhost fails, and a colleague immediately proposes `--network host`. Is this a low-impact diagnostic step?

**Answer:** No. Host mode changes network isolation, source/ports, and can cause conflicts. Check source namespace, service DNS, API bind, and network membership first; only change mode with design review and approval.

## 22. Checklist Before Concluding “Docker localhost Is Broken”

- [ ] Recorded URL/IP:port, protocol, verbatim error, and UTC timestamp.
- [ ] Identified **whether the failing call ran on the host or inside which container**.
- [ ] Identified native Linux Docker Engine, Desktop, or rootless/VM/WSL.
- [ ] Read `HostConfig.NetworkMode` and did not assume every container has its own netns.
- [ ] Distinguished host `127.0.0.1` from container `127.0.0.1`.
- [ ] Considered `::1` and IPv4/IPv6 resolver behavior.
- [ ] Verified the app listener bind IP and actual **container port**.
- [ ] Did not equate `EXPOSE` with a host-published port.
- [ ] Recorded host publish **HOST_IP:HOST_PORT → CONTAINER_PORT**.
- [ ] Did not confuse host port 18080 with container port 8080.
- [ ] Checked container-to-container **shared network and service name/DNS**.
- [ ] Did not use `localhost` inside worker to call an API in an independent netns.
- [ ] Distinguished container→host from host→container.
- [ ] Checked whether `host.docker.internal` is platform-supported or configured.
- [ ] Did not treat the bridge gateway as host loopback.
- [ ] Recognized a host service bound only to 127 may not accept traffic on the gateway.
- [ ] Accounted for host mode/shared netns altering localhost semantics.
- [ ] Did not apply the Linux `docker0`/veth model directly to Docker Desktop/VM/rootless.
- [ ] Used bounded inspect/port/log/ss/ip/getent/curl checks when authorized.
- [ ] Recognized a distroless image lacking shell/tools does not mean the network is broken.
- [ ] Distinguished DNS failure, TCP refused, timeout, TLS, and HTTP 502/504.
- [ ] Did not use a missing listener in host `ss` as sole proof that Docker publish is broken.
- [ ] If using pcaps, verified capture points/NAT mapping and capture dropped stats.
- [ ] Did not publish ports to `0.0.0.0`, use privileged/host mode, or disable firewalls to “test.”
- [ ] Confirmed owner, baseline, approval, canary, and rollback if proposing changes.
- [ ] Report states **source namespace, actual destination, listener bind, mapping, network driver, and bounded conclusion**.

**Lesson takeaway:** `localhost` does not mean “the machine running Docker” in a fixed sense, but rather **the loopback of the network namespace initiating the connection**. With a standard Docker bridge, the host, API container, and worker container each have their own loopback; an API binding only `127.0.0.1` can work internally while failing over container `eth0` or a host-published port. `-p` maps **host IP:port → container port** and differs from `EXPOSE`; containers on a user-defined bridge should use **service name and container port**. Containers calling the host need a path such as `host.docker.internal` on supported platforms, the bridge gateway, or a controlled proxy, rather than assuming container localhost reaches the host. Host networking and shared netns are exceptions to identify, not default fixes. By comparing the exact request origin, listener, Docker metadata, TCP/TLS/HTTP logs, and bounded packet captures, an investigator isolates the fault without modifying configurations by guesswork.
