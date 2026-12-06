# Mapping TCP or UDP Ports and Choosing a Host Bind Address

> **Chapter:** Container Networking, DNS, and Service Publishing

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. When an application runs inside a container, its network namespace creates a dedicated network stack with its own IP addresses and ports. To let external clients access the service, operators can publish a container port through an address and port on the host machine.

Docker supports mapping TCP or UDP ports, choosing host ports, selecting IPv4/IPv6 bind addresses, and inspecting applied configurations. The choice of bind address directly affects the network scope from which the service is reachable. Binding to loopback is usually suited for host-only services or local reverse proxies; binding to all interfaces can expose the service to external networks if firewalls and routing permit.

## 1. Container Ports and Host Ports

A process inside a container listens on a port belonging to the container's network namespace. For example, a web server may listen on TCP port `8080` inside the container. The host machine has its own ports, such as `18080`. Docker can configure a forwarding path from `host:18080` to `container:8080`.

Components of a mapping:

- **Container port:** The port on which the application listens inside the container.
- **Host port:** The port published on the host machine.
- **Host IP / bind address:** The host network address to which the port is bound.
- **Protocol:** TCP or UDP; if omitted, Docker defaults to TCP.

Typical connection flow:

```mermaid
flowchart LR
    C["Client"] --> H["Host IP:18080/TCP"]
    H --> N["Docker port forwarding / NAT"]
    N --> P["Container IP:8080/TCP"]
    P --> A["Application listener"]
```

Example mapping `127.0.0.1:18080` on the host to `8080` inside the container:

```bash
docker run -d \
  --name web-demo \
  -p 127.0.0.1:18080:8080/tcp \
  web-image:1.0
```

Clients on the host itself can reach `http://127.0.0.1:18080`. Docker forwards connections to TCP port `8080` of container `web-demo`.

The host port and container port do not need to match. An application can consistently listen on `8080` inside the container, while each environment selects a different host port to avoid conflicts or follow network planning.

## 2. Docker Port-Publishing Syntax

Common syntax:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
```

The full flag `--publish` can be used instead of `-p`.

Examples:

```bash
# Host port 8080 forwards to container port 80, TCP by default
docker run -d --name web-a -p 8080:80 nginx:alpine

# Explicitly specify TCP
docker run -d --name web-b -p 8081:80/tcp nginx:alpine

# Bind only on the host's IPv4 loopback
docker run -d --name web-local -p 127.0.0.1:8082:80/tcp nginx:alpine

# Bind on a specific host IPv4 address
docker run -d --name web-private -p 192.0.2.10:8083:80/tcp nginx:alpine

# Publish a UDP port
docker run -d --name dns-demo -p 1053:53/udp dns-image:1.0
```

The address `192.0.2.10` in the example is an illustrative documentation address. In operation, substitute a real address assigned to the host. If the address does not belong to the host or cannot be bound by the runtime, container creation may fail.

In the syntax above, `HOST_IP` is optional. If omitted, Docker usually binds the published port on all host IPv4 addresses (`0.0.0.0`); when the host and daemon are configured for IPv6, IPv6 scope must also be verified separately. Therefore, omitting `HOST_IP` can make the service reachable from other network interfaces, depending on firewall and routing rules.

### 2.1. Specifying Host Port and Container Port

Example:

```bash
docker run -d --name api \
  -p 9000:8080 \
  api-image:1.0
```

Result:

- Clients connect to host port `9000`.
- Docker forwards to container port `8080`.
- The application inside the container must listen on port `8080`.

If the application listens on port `3000` while the publish config points to `8080`, connections will not reach the right listener. Docker does not automatically change the application's port configuration.

### 2.2. Specifying the Protocol

If `/PROTOCOL` is omitted, Docker maps TCP by default. For UDP services, specify `/udp` explicitly:

```bash
docker run -d --name metrics-udp \
  -p 8125:8125/udp \
  metrics-image:1.0
```

The same port number can be used simultaneously for TCP and UDP because they are two separate transport spaces. If an application provides both protocols, declare two mappings:

```bash
docker run -d --name service-both \
  -p 5353:5353/tcp \
  -p 5353:5353/udp \
  service-image:1.0
```

A TCP mapping does not automatically create a corresponding UDP mapping. Publish each protocol explicitly.

## 3. Choosing a Host Bind Address

The bind address determines which interface or group of interfaces Docker publishes the host port on. This is a critical decision regarding reachability and attack surface.

### 3.1. Binding to 127.0.0.1

Example:

```bash
docker run -d --name admin-ui \
  -p 127.0.0.1:8080:8080 \
  admin-image:1.0
```

The port is published only on the host's IPv4 loopback. Users on the host itself can access `127.0.0.1:8080`; other machines on the LAN cannot connect directly through the host's LAN address via this mapping.

Suitable use cases:

- Admin UIs meant only for operators logged into the host.
- Backend services accessed by a reverse proxy on the same host via loopback.
- Development tools that only need ports open on the local machine.
- Internal APIs with no external network access requirements.

Binding to loopback does not replace application authentication. Other users or processes on the same host can still reach the service if they have access on the host.

### 3.2. Binding to 0.0.0.0 or Omitting HOST_IP

`0.0.0.0` represents all local IPv4 addresses on the host. Example:

```bash
docker run -d --name public-web \
  -p 0.0.0.0:8080:80/tcp \
  nginx:alpine
```

Equivalent shorthand under IPv4 default behavior:

```bash
docker run -d --name public-web-short \
  -p 8081:80 \
  nginx:alpine
```

In this case, the service can be accessed through any applicable IPv4 address of the host, such as a LAN address or a public address if routing and firewalls allow it. Publishing does not automatically create Internet connectivity if the host sits behind NAT or a port-blocking firewall.

Do not default to `0.0.0.0` for databases, admin dashboards, or sensitive APIs if the service only needs local access. When network exposure is required, combine firewalls, authentication, TLS, and network segmentation rules.

### 3.3. Binding to a Specific Interface Address

A host can have multiple interfaces: LAN, management, VPN, public, or storage networks. You can bind to a specific address to restrict the access path:

```bash
docker run -d --name internal-api \
  -p 10.20.0.15:8443:8443/tcp \
  api-image:1.0
```

In this example, the host port is attached only to address `10.20.0.15`. Confirm that address is assigned to the host and client routes match. If the interface changes its address, the bind configuration may fail when starting the container.

Binding to an interface address does not replace a firewall by itself. Other hosts can still reach it if routing, policies, and firewalls allow.

### 3.4. Binding IPv6

If the host and Docker daemon support IPv6, you can specify an IPv6 address in the publish syntax. Literal IPv6 addresses generally need square brackets to separate them from the port colon:

```bash
# IPv6 loopback
docker run -d --name web-v6 \
  -p '[::1]:8080:80/tcp' \
  nginx:alpine

# A specific IPv6 address on the host
docker run -d --name web-v6-private \
  -p '[2001:db8::10]:8080:80/tcp' \
  nginx:alpine
```

`2001:db8::/32` is a documentation address range used only for illustration. In real deployments, use an assigned IPv6 address and configure Docker network/daemon IPv6 support. Check IPv6 firewalls separately; do not assume IPv4 firewalls also protect IPv6.

The host bind address and the listener address inside the container are two distinct settings. The application must listen on an appropriate container address so forwarded traffic can reach it.

## 4. Which Address Must the Application Listen On Inside the Container?

A common mistake is publishing the right port yet finding the application unreachable because it binds only to the container's loopback.

Suppose an application runs inside a container and binds:

```text
127.0.0.1:8080
```

This listener accepts only connections going to loopback inside the container's network namespace. Connections forwarded by Docker to the container's IP address do not go through that loopback, so clients from the host cannot reach it.

For services that need to accept connections from the container network, the application normally must bind to:

```text
0.0.0.0:8080
```

or the appropriate interface address inside the container. Example server configuration:

```javascript
server.listen(8080, "0.0.0.0");
```

For a Go server:

```go
http.ListenAndServe(":8080", handler)
```

Address `:8080` in the Go example typically listens on local unspecified addresses according to OS network configuration. Verify IPv4/IPv6 behavior if the application must support both.

Do not confuse `0.0.0.0` inside the container with `0.0.0.0` on the host. The first determines which container interfaces the application receives traffic on; the second determines which host interfaces the host port is published on.

## 5. `EXPOSE` Is Not Equivalent to Publishing a Port

A Dockerfile can declare:

```dockerfile
FROM nginx:alpine
EXPOSE 80/tcp
```

`EXPOSE` records metadata indicating which port the image expects to use. It does not create a host port mapping and does not open the host firewall.

To publish ports when running a container, use `-p` or `--publish`:

```bash
docker run -d --name web \
  -p 8080:80 \
  web-image:1.0
```

Multiple `EXPOSE` lines can be declared for multiple ports or protocols:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 5353/udp
```

This metadata helps users understand how to run the image and is used by the publish-all option. It does not force the application to listen on those ports, nor does it guarantee a listener exists.

### 5.1. Publishing All Exposed Ports with -P

The `-P` or `--publish-all` option instructs Docker to publish ports declared by the image's `EXPOSE` instructions onto automatically assigned host ports:

```bash
docker run -d --name web-auto -P web-image:1.0
```

Docker selects available host ports via the engine's port allocation mechanism. Use `docker port` to view the mappings:

```bash
docker port web-auto
```

`-P` is helpful in test environments or when a fixed host port is not needed. In deployments requiring stable endpoints, usually specify `-p HOST_PORT:CONTAINER_PORT` so clients know the exact port to use.

`-P` does not publish every port the application happens to listen on. It relies on ports declared in image metadata or container expose settings.

## 6. Mapping Multiple Ports and Avoiding Conflicts

A single container may need multiple ports, such as HTTP, HTTPS, metrics, or a UDP protocol:

```bash
docker run -d --name app \
  -p 127.0.0.1:8080:8080/tcp \
  -p 10.20.0.15:8443:8443/tcp \
  -p 10.20.0.15:8125:8125/udp \
  app-image:1.0
```

In this example:

- HTTP is published only on loopback.
- HTTPS is published on the interface with address `10.20.0.15`.
- UDP metrics are also published on that address.

A host port already in use by another process or mapping can cause errors when Docker creates the container. Conflicts must be evaluated by bind address, port, and protocol. TCP `8080` and UDP `8080` are separate mappings, whereas two containers cannot claim the same overlapping host endpoint on the same protocol.

If an application needs multiple instances, you can keep the container port unchanged and pick different host ports:

```bash
docker run -d --name api-1 -p 18081:8080 api-image:1.0
docker run -d --name api-2 -p 18082:8080 api-image:1.0
```

In production deployments, a reverse proxy or load balancer is usually the way to manage stable endpoints across multiple replicas. You do not need to publish every container port directly to the host if containers only communicate across a private Docker network.

## 7. Port Configuration in Docker Compose

In Compose, the `ports` field declares host-to-container mappings. Short syntax:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

Quote values as strings so YAML does not misinterpret syntax containing colons.

Long syntax can be used to express each field clearly:

```yaml
services:
  api:
    image: api-image:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp

      - target: 5353
        published: "15353"
        host_ip: 10.20.0.15
        protocol: udp
```

Meaning:

- `target`: Port inside the container.
- `published`: Port on the host.
- `host_ip`: Host address used for binding.
- `protocol`: `tcp` or `udp`.

If `host_ip` is omitted, the mapping is typically published on all host addresses according to the engine's default behavior. If `protocol` is omitted, it defaults to TCP.

Inspect the rendered Compose configuration:

```bash
docker compose config
```

Start services:

```bash
docker compose up -d
```

View container mappings:

```bash
docker compose ps
docker compose port api 8080
```

Compose only describes the publishing request. Actual reachability still depends on Docker Engine, firewalls, routes, listeners inside containers, and the runtime environment. When using multiple Compose files or environment variables, inspect `docker compose config` output to confirm the final values.

## 8. Port Publishing Across Docker Network Types

### 8.1. Bridge Network

Bridge is the common choice for standalone containers running on a single Docker host. Containers receive IP addresses on the bridge network. Port publishing creates an access path from the host to the container port using NAT or a proxy implemented by the Docker engine.

Example:

```bash
docker network create app-net
docker run -d --name api --network app-net api-image:1.0
docker run -d --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

Containers on the same user-defined bridge can communicate via internal names or network addresses per Docker's DNS config. Container-to-container communication on the same network generally does not require publishing ports to the host. Publish only services that clients outside the network need to reach.

### 8.2. Host Network

When a container uses `host` network mode on a supported platform, it shares the host's network namespace. The application binds directly to host ports; the `-p` option has no effect in this mode, and Docker may warn that mappings are ignored.

Example:

```bash
docker run --network host api-image:1.0
```

The application must choose its own port and bind address on the host. Two instances binding the same host port will conflict. Host networking also reduces network isolation compared to bridge mode, so evaluate carefully before using it.

Docker Desktop differs from Linux Docker Engine in how host networking is implemented, depending on version and configuration. Do not infer that native Linux behavior will be identical on every Desktop platform.

### 8.3. Overlay and Swarm

In Docker Swarm, services can publish ports in routing mesh mode or host mode. Routing mesh allows accessing a published port on any node in the swarm and forwards requests to an appropriate task; host mode binds the published port directly on the node running the task. This is a service-level model distinct from single-container mapping.

When operating Swarm, check `mode`, port availability on nodes, routing mesh, inter-node firewalls, and placement policies. Do not mechanically apply `docker run -p` examples to Swarm services without understanding service publishing modes.

## 9. How Docker Forwards Ports and the Role of Firewalls

On Linux, Docker typically uses firewall NAT rules to forward traffic from a host port to a container's IP address and port. Depending on engine configuration and platform, a userland proxy or another forwarding mechanism may also be involved.

Because of this, `ss -lntup` will not always display a user-space process listening on every published host port. When diagnosing, examine Docker port mappings, firewall/NAT rules, and the listener inside the container together.

Control layers to consider:

- Docker port publishing defines the host-to-container endpoint.
- The host firewall controls traffic allowed to enter or traverse the host.
- Routers, security groups, or network ACLs control paths from other networks.
- The application enforces authentication, authorization, and TLS at the service layer.

Do not treat publishing a port as a complete firewall configuration. A mapping bound on `0.0.0.0` can expose a service on multiple interfaces; firewalls must restrict source addresses as required. Check both IPv4 and IPv6 if the host supports both protocols.

## 10. Verifying Port Mappings and Reachability

### 10.1. View Published Ports

View a container's mappings:

```bash
docker port web
```

Output may look like:

```text
80/tcp -> 127.0.0.1:8080
```

View detailed configuration:

```bash
docker inspect --format '{{json .NetworkSettings.Ports}}' web
```

The `NetworkSettings.Ports` field shows the mappings recorded by Docker for the container. For stopped containers or unpublished ports, the value may be empty or lack corresponding bindings.

List containers and ports:

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

### 10.2. Test from the Host

For an HTTP service:

```bash
curl -v http://127.0.0.1:8080/
```

Testing a TCP port can use:

```bash
nc -vz 127.0.0.1 8080
```

On Linux, view sockets and processes:

```bash
ss -lntup
```

As noted, NAT mappings may not appear as sockets listened on by a user-space process. Combine `docker port`, `docker inspect`, firewall rules, and connectivity tests.

### 10.3. Test from Another Machine

If a mapping binds to a LAN address, test from another machine on the network:

```bash
curl -v http://10.20.0.15:8080/
```

If local access works but access from another machine fails, check:

- Whether the mapping binds to loopback instead of the LAN address or all interfaces.
- Whether the host firewall allows traffic to the host port.
- Whether a router, VLAN, or security group blocks the path.
- Whether the client has a route to the host address.
- Whether the application listens on the right container port and interface.

### 10.4. Test UDP

UDP has no handshake like TCP. `nc -u` can send datagrams, but seeing no error does not prove the application received or processed the datagram. Check protocol responses, application logs, or packet captures:

```bash
nc -vzu 127.0.0.1 1053
sudo tcpdump -ni any udp port 1053
```

When testing UDP, use a protocol-aware client if available, such as `dig` for DNS. Confirm packets arrive at the host, are forwarded into the container, and that the application returns an appropriate response.

## 11. Hands-On: Publishing TCP and UDP with Different Bind Addresses

This lab uses a sample web server and an illustrative UDP service. Run on Linux Docker Engine or a running Docker Desktop instance.

### Step 1: Run a Web Server Only on Host Loopback

```bash
docker run -d --name web-local-lab \
  -p 127.0.0.1:18080:80/tcp \
  nginx:alpine
```

Test from the host:

```bash
curl -I http://127.0.0.1:18080/
docker port web-local-lab
```

Expected result: host port `18080` forwards to container port `80/TCP`, bound only on IPv4 loopback.

### Step 2: Compare with Mapping on All IPv4 Interfaces

```bash
docker run -d --name web-all-lab \
  -p 18081:80/tcp \
  nginx:alpine
```

Inspect:

```bash
docker port web-all-lab
docker inspect --format '{{json .NetworkSettings.Ports}}' web-all-lab
```

Compare the bind addresses of the two containers. The second mapping uses Docker's default and can be reached through applicable host interfaces if firewalls/routing allow.

### Step 3: Try a UDP Port

Use an image with a UDP server suitable for the lab. For example, if you have a test DNS image listening on UDP port 53:

```bash
docker run -d --name dns-lab \
  -p 127.0.0.1:1053:53/udp \
  dns-lab-image:1.0
```

Test with a DNS client on the host if the tool supports specifying a port:

```bash
dig @127.0.0.1 -p 1053 example.test
```

Check server logs and packet captures if no response is received. Do not use a TCP test result to conclude a UDP mapping works.

### Step 4: Clean Up

```bash
docker rm -f web-local-lab web-all-lab dns-lab
```

Only run deletion commands for the exact lab containers created. If using different container names or wanting to keep data/logs, adjust the list before running.

## 12. Common Errors and How to Resolve Them

**Container is running, yet host cannot access it.** Check whether the port is published with `docker port` and `docker inspect`. `EXPOSE` in a Dockerfile does not publish automatically. Confirm the application listens on the right container port and does not bind only to `127.0.0.1` inside the container.

**Localhost works, but other machines cannot access it.** The mapping may bind only to `127.0.0.1`. If LAN access is needed, bind to an appropriate interface address or all interfaces, then restrict sources with a firewall.

**Port is already allocated.** Choose a different host port or identify the container/process holding the endpoint. Check both bind address and protocol; TCP and UDP are separate mappings.

**TCP publish works, yet UDP fails.** Check whether the mapping has `/udp`, whether the application listens on UDP, and whether the firewall permits UDP. A TCP mapping does not cover UDP.

**Correct port published, yet the application still does not respond.** Check the listener inside the container, bind address, logs, process status, and application configuration. Docker does not automatically change the port the server listens on.

**Mapping to a specific host IP fails to start.** Verify the IP address is actually assigned to the host at container creation time and that IPv6 syntax has proper brackets.

**Host port not visible in `ss`.** Docker may use NAT rather than a user-space listening process. Check Docker mappings and firewall/NAT rules; do not rely solely on `ss`.

**Docker Compose publishes unexpected ports.** Run `docker compose config`, check YAML quoting, environment variables, override files, and `host_ip` fields.

**Container uses host network and `-p` has no effect.** In host network mode, the container shares the host's network namespace and port publishing is ignored. Configure the listener directly on the host and check for port conflicts.

## 13. Choosing a Bind Address by Deployment Goal

| Need | Typically suitable bind address | Additional controls |
|---|---|---|
| Access only from host machine | 127.0.0.1 or ::1 | Application auth if multiple local users exist |
| Reverse proxy on same host | Loopback or dedicated internal interface | Allow only proxy to reach backend |
| Serve only one LAN/VLAN | IP of corresponding interface | Firewall restricting source subnets |
| Public service | Public address or all interfaces per design | Firewall, TLS, authentication, rate limiting |
| Service-to-service on same Docker network | Usually no need to publish host port | Use user-defined network and service discovery |
| Administrative service | Loopback or management interface | VPN, allowlist, authentication, and auditing |

These are guidelines, not rigid rules. Evaluate actual deployment layout, firewalls, reverse proxies, IPv6, Docker Desktop, and network modes.

A useful principle is to publish ports to the host only when clients outside the Docker network require access. Backend services can communicate across a private Docker network using service names and container ports, minimizing open endpoints on the host.

## 14. Pre-Publishing Checklist

Before deploying, confirm:

- [ ] Application listens on the right container port.
- [ ] Application binds to an appropriate container interface, typically `0.0.0.0` when receiving traffic from a Docker network.
- [ ] Correct protocol (TCP or UDP) is selected.
- [ ] Host port is not already in use.
- [ ] Host IP matches the scope of clients needing access.
- [ ] Not binding all interfaces if the service only needs local access.
- [ ] Both IPv4 and IPv6 firewalls are configured as required.
- [ ] Not confusing `EXPOSE` with `-p` or `-P`.
- [ ] Mapping confirmed with `docker port` or `docker inspect`.
- [ ] Tested connections from the actual client locations.
- [ ] Sensitive services enforce authentication, TLS, and source access restrictions.
- [ ] With Compose, final rendered configuration has been inspected.
- [ ] With host network or Swarm, the right publishing model has been verified.

## 15. Conclusion

Port publishing creates a forwarding path from a host IP/port to a container IP/port and must explicitly specify the protocol when using UDP. The syntax `-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]` lets you select ports and interface scope. Omitting the host IP usually publishes the port on all host IPv4 addresses; binding to `127.0.0.1` limits access to loopback, while binding to a specific interface IP restricts the endpoint to that address.

For a service to work, the application must listen on the right container port and interface inside the container. `EXPOSE` only documents metadata; `-p` performs publishing, and `-P` automatically assigns host ports for exposed ports. Verify mappings, firewalls, routing, and reachability from actual clients, then choose bind addresses based on the principle of opening only the network scope the service needs.
