# Relationship Between Port Publishing, Host Firewalls, and Access Scope

In the **Container Networking, DNS, and Service Publishing** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. When an application inside a container needs to be reachable from the host or external networks, Docker can publish a container port to an address and port on the host.

Port publishing determines the entry point receiving connections on the host and how traffic is forwarded to the container. The host firewall determines which traffic is permitted across interfaces and processing chains. Final reachability also depends on the bound host address, routes, external firewalls, networking platform, and whether the application actually listens on the container port.

A `-p 8080:80` configuration typically allows host port 8080 to accept connections across applicable host addresses, whereas `-p 127.0.0.1:8080:80` limits publishing to host loopback. Understanding this distinction helps prevent accidentally exposing internal services to public networks.

## 1. What Is Port Publishing?

Port publishing maps a port on the host to a port inside a container. With Docker bridge networking on Linux, Docker typically configures DNAT rules and required forwarding rules; depending on configuration, a userland proxy may also participate.

General syntax:

```bash
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
```

Example:

```bash
docker run -d \
  --name web \
  -p 127.0.0.1:8080:80/tcp \
  nginx:alpine
```

This command tells Docker to publish container TCP port 80 on the host's IPv4 loopback address, port 8080. Clients on the host can access `http://127.0.0.1:8080`; other machines on the network cannot use the host's loopback address to reach the service.

If `HOST_IP` is omitted:

```bash
docker run -d --name web -p 8080:80 nginx:alpine
```

Docker publishes by default on applicable host addresses, typically `0.0.0.0` for IPv4 and potentially `::` when IPv6 is enabled/configured. That can make the service reachable across multiple host interfaces, including interfaces connected to a LAN or the Internet, depending on routing and firewalls.

### Components of a Port Mapping

| Component | Example | Meaning |
| --- | --- | --- |
| Host IP | `127.0.0.1` | Address on the host where the port is bound/published |
| Host port | `8080` | Port clients connect to on the host |
| Container port | `80` | Port the application listens on inside the container |
| Protocol | `tcp` or `udp` | Type of traffic published; default is usually TCP |
| Image/container | `nginx:alpine` | Image creating the container with the listening app |

Host port and container port can differ. Multiple containers can each listen on port 80 within their own network namespaces, yet they cannot simultaneously bind the same address/port/protocol tuple on the same host IP if mappings conflict.

## 2. Access Scope Starts with the Host Bind Address

The host address in `-p` is a key factor in restricting where clients can connect from. Common forms:

| Configuration | Expected bind scope | Use case |
| --- | --- | --- |
| `-p 127.0.0.1:8080:80` | Host IPv4 loopback | Host-only access, local reverse proxy, or lab |
| `-p 192.0.2.10:8080:80` | Specific host IPv4 address | Receive only on the interface carrying that address |
| `-p 0.0.0.0:8080:80` | All host IPv4 interfaces | Services needing multi-network access; needs proper firewall |
| `-p '[::1]:8080:80'` | Host IPv6 loopback | Local access only via IPv6 |
| `-p '[::]:8080:80'` | All host IPv6 interfaces | Broad IPv6 service; requires firewall control |
| `-p 8080:80` | Engine/platform default | Convenient, but actual scope must be verified |

The address `192.0.2.10` in the table is from a documentation range and is an example only. Replace it with a real host interface address when configuring.

### Host Loopback and Container Loopback Are Different

`127.0.0.1` inside the container is the loopback of the container's network namespace. `127.0.0.1` in the `-p` flag is the host's loopback. These two addresses belong to two different network namespaces.

The application inside the container usually must bind to `0.0.0.0:80` or the container interface IP to accept packets forwarded from the bridge. If the application binds only `127.0.0.1:80` inside the container, DNAT to the container IP will not enable the application to receive the connection.

### Why Specify the Host IP Explicitly?

If a service is intended only for a reverse proxy running on the same host, publishing on `127.0.0.1` limits the entry point. If a service must be accessed from a management network, bind to the specific management interface address and combine with firewall rules. Bind `0.0.0.0` only when truly needing to accept connections on all IPv4 interfaces with proper filtering policies in place.

Never infer access scope solely from `docker run` succeeding. Inspect actual port mappings, host interface addresses, routes, and firewalls at every layer.

## 3. Packet Flow When a Client Accesses a Published Port

Suppose a web container has IP `172.20.0.2` and the application listens on TCP port 80. The host publishes `127.0.0.1:8080` to container port 80:

```bash
docker run -d \
  --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

A client on the host sends a connection to `127.0.0.1:8080`. In Linux bridge networking, the flow typically proceeds as follows:

1. Client creates a socket and sends packets to host address `127.0.0.1`, port 8080.
2. The port-publishing mechanism receives the connection at the configured address/port.
3. A DNAT rule or userland proxy forwards the connection to container IP `172.20.0.2`, port 80.
4. Packets pass across the bridge and veth into the container's network namespace.
5. The application socket inside the container receives the connection if listening on the right address, port, and protocol.
6. Return packets travel back according to connection tracking state and the corresponding NAT/proxy mechanism.

```mermaid
flowchart LR
    A[Client] --> B[Host IP:8080]
    B --> C[Port publishing]
    C --> D[DNAT or userland proxy]
    D --> E[Host routing / firewall]
    E --> F[Bridge]
    F --> G[Veth]
    G --> H[Container IP:80]
    H --> I[Application socket]
```

Exact path details depend on Docker Engine, firewall backend, userland proxy, IPv4/IPv6, and platform. With Docker Desktop, packets may pass through a Linux VM; with rootless networking, a user-space network stack can alter the path.

## 4. Where Does the Host Firewall Participate?

A firewall filters traffic by interface, source/destination address, port, protocol, and connection state. Distinguish traffic destined for a service running directly on the host from traffic published to a container.

- Connections to a daemon or service running directly on the host are usually processed through the host firewall's input path.
- Connections DNATed/forwarded to a container typically pass through the kernel's forward/routing path rather than simply hitting a local host socket.
- Traffic between containers on the same bridge may traverse the bridge datapath and corresponding forwarding policies.

Because port publishing can send traffic onto the forward path before reaching a container, rules filtering only the INPUT chain may fail to govern every Docker-published port. Understand how firewall frontends and Docker backends integrate on the host.

### Docker and iptables

On Linux, Docker Engine can create iptables chains and rules for NAT, port publishing, and forwarding. With the iptables backend, the `DOCKER-USER` chain is provided as an extension point for administrators to add filtering policies for traffic forwarded to containers ahead of Docker-managed accept rules.

Inspect relevant chains:

```bash
sudo iptables -S
sudo iptables -t nat -S
sudo iptables -S DOCKER-USER
sudo iptables -S FORWARD
```

`DOCKER-USER` is the hook point for administrator policy when Docker uses the iptables backend. Do not delete or flush Docker-created chains to try fixing a single port; doing so can break port publishing or connectivity for many containers.

Note that at `DOCKER-USER`, packets have already undergone DNAT on the standard path. Thus, rules see the container's IP address and port rather than the original host port. If filtering by the original host port is required, use appropriate conntrack matches and verify processing order.

### Docker and nftables

Some Docker versions or configurations use an nftables backend. In that case, do not assume the `DOCKER-USER` chain exists. Inspect the actual ruleset:

```bash
sudo nft list ruleset
```

Additional policies should be placed in administrator-owned tables/chains with deliberately chosen hooks and priorities so rules execute at the right stage in the packet path. Avoid creating arbitrary rules on the same hook with unclear priorities; ordering among base chains affects filtering outcomes.

### UFW and Firewall Frontends

UFW is a popular firewall frontend on Ubuntu. However, with Docker on Linux, DNAT and forwarding rules can route traffic to published ports outside the INPUT path that UFW primarily manages. Consequently, merely adding `ufw deny 8080/tcp` is not always enough to block a published port.

Before relying on UFW, firewalld, or similar tools, inspect actual rules in iptables/nftables and test from another machine in the relevant network scope. Use integration methods supported by your Docker version and host firewall; do not assume frontends automatically understand all Docker-created rules.

## 5. Restricting Source Access with a Firewall

Suppose an API should only accept connections from management subnet `192.0.2.0/24`. Identify:

- The host interface receiving traffic from the management network.
- The bridge/interface connected to the container.
- The published host port and post-DNAT container port.
- Whether the active firewall backend is iptables or nftables.
- Whether other rules allow or drop packets before/after the intended rule.

With Docker using the iptables backend, policies can be added in `DOCKER-USER`. The example below illustrates the concept: allow sources from the management subnet to container port 8080, then drop other sources targeting the same service. Substitute real interfaces, bridges, subnets, and ports:

```bash
# Allow management subnet to reach application port inside container
sudo iptables -I DOCKER-USER 1 \
  -i <wan-or-admin-interface> -o <docker-bridge> \
  -p tcp -s 192.0.2.0/24 --dport 8080 -j ACCEPT

# Drop other sources targeting the same container port on this forward path
sudo iptables -I DOCKER-USER 2 \
  -i <wan-or-admin-interface> -o <docker-bridge> \
  -p tcp --dport 8080 -j DROP
```

This example illustrates the iptables backend and chain rule ordering only; confirm actual packets traverse the selected interface/bridge and that the post-DNAT destination port is indeed 8080. On a system with multiple services or network paths, also constrain container destination IP, interface, protocol, and connection state to avoid disrupting unrelated workloads. Rule design must account for established traffic, permitted internal networks, and ordering relative to existing rules.

If Docker uses the nftables backend, create nftables policies using proper hook/priority architecture rather than trying to use `DOCKER-USER`. Test rules in staging and persist firewall configuration using the host's management tooling.

### Firewalls Operate Across Multiple Layers

A service can be affected by multiple filtering layers:

1. Firewalls on routers or network gateways.
2. Cloud security groups or network ACLs if the host runs in the cloud.
3. The Linux host firewall.
4. Docker-created rules for bridges, NAT, and forwarding.
5. Firewalls or policies inside the network namespace (if configured).
6. Policies at reverse proxies, service meshes, or the application.

An allow rule at one layer cannot override a block at another layer. Conversely, configuring only the host firewall does not secure a service if a security group or router permits unexpected access via another path.

## 6. `EXPOSE`, `-p`, `-P`, and `ports` in Compose

Port-related settings serve different roles:

| Setting | Effect | Publishes host port? |
| --- | --- | --- |
| Dockerfile `EXPOSE 80` | Records metadata for the port the app intends to use | No |
| `docker run -p 8080:80` | Publishes host 8080 to container 80 | Yes |
| `docker run -P` | Publishes exposed ports onto automatically selected host ports | Yes |
| Compose `expose: ["80"]` | Documents internal port for services/networks | Does not publish to host |
| Compose `ports: ["8080:80"]` | Publishes host port to container port | Yes |

Compose example allowing only other services in the same project to reach the API:

```yaml
services:
  api:
    image: orders-api:1.0
    expose:
      - "8080"

  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

Here `api` does not publish a port to the host; `proxy` publishes port 8080 only on host loopback. Proxy can connect to `api:8080` over the Compose network. `expose` is not a firewall rule and does not block access among containers on the same network.

Example publishing the API port on all IPv4 interfaces:

```yaml
services:
  api:
    image: orders-api:1.0
    ports:
      - "0.0.0.0:8080:8080/tcp"
```

With this setup, apply appropriate firewall rules to restrict source access. If direct public exposure is not needed, bind to loopback or a private interface and let a reverse proxy/gateway enforce access controls.

## 7. Publishing Ports on IPv4 and IPv6

IPv4 and IPv6 have separate bind addresses and paths. A host can publish the same service on both address families, provided the Docker daemon, network, kernel, and firewall have IPv6 properly enabled.

Example binding IPv6 loopback:

```bash
docker run -d \
  --name web-v6-local \
  -p '[::1]:8080:80/tcp' \
  nginx:alpine
```

Example binding all IPv6 interfaces:

```bash
docker run -d \
  --name web-v6 \
  -p '[::]:8080:80/tcp' \
  nginx:alpine
```

IPv6 addresses in CLI syntax must be wrapped in square brackets to separate the address from the port colon. Binding to `::` can open the service across multiple IPv6 interfaces; separate IPv6 firewall rules are required, and IPv4 rules must not be assumed to protect IPv6.

In some setups, Docker can accept connections on an IPv6 host address and forward them to an IPv4 container through supported mechanisms. Exact behavior depends on daemon and network configuration. Inspect `docker port`, `docker inspect`, `ip -6 address`, `ip -6 route`, and IPv6 rulesets on the host.

## 8. Verifying Actual Published Scope

Do not rely solely on a Dockerfile or Compose file to conclude where a service is exposed. After creating the container, inspect the live state.

### View Port Mappings

```bash
docker port web
docker inspect web --format '{{json .NetworkSettings.Ports}}'
```

Outputs show the host IP, host port, and container port recorded by Docker. With Compose:

```bash
docker compose ps
docker compose port api 8080
docker compose config
```

`docker compose config` displays the configuration after variable interpolation and file merging. Still, inspect the actual running container to verify live mappings.

### View Bind Addresses on the Host

```bash
ss -lntup
ip -br address
```

With pure NAT configurations, a proxy process will not always appear in `ss` for every published port; NAT rules can perform forwarding in the kernel. Therefore, combine `docker port`, `iptables`/`nftables`, and connection tests from the actual client location.

### View Firewall and Forwarding Rules

```bash
sudo iptables -t nat -S
sudo iptables -S FORWARD
sudo iptables -S DOCKER-USER
sudo nft list ruleset
```

Some commands will report a missing chain if the host uses a different backend or Docker has not created that chain. That is why you should identify the active backend before following specific instructions.

### Test from Multiple Locations

Test from different vantage points to verify scope:

```bash
# On the host itself
curl -v http://127.0.0.1:8080/

# From another machine on the LAN, substitute the real host IP
curl -v http://<host-lan-ip>:8080/

# From an external machine, only perform when testing is authorized
curl -v --connect-timeout 5 http://<public-host-ip>:8080/
```

If only the host can reach it, the port may be bound to loopback or a firewall is blocking other networks. If the LAN can reach it while the Internet cannot, inspect routers, NAT gateways, cloud security groups, and upstream firewalls. If nowhere can reach it, check the application, container port, mapping, and host firewall.

## 9. Limiting Scope with a Reverse Proxy

In many systems, only the reverse proxy needs to be published to the host; backend services only need to join a user-defined bridge network. Example:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend
      - backend

  api:
    image: orders-api:1.0
    expose:
      - "8080"
    networks:
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  frontend:
  backend:
```

In this lab example, the proxy publishes only on host loopback. API and database do not publish host ports. The proxy reaches the API via DNS service `api` on network `backend`; the API reaches the database via service `db`.

In production, the reverse proxy can bind to the required public interface address while external load balancers or firewalls control source access. Databases normally do not need publishing to the host if only the backend needs access. Separating networks by role reduces exposure surface, though appropriate network policies remain necessary because services on the same network can still connect within their capabilities.

## 10. Differences by Network Mode and Platform

Port publishing and firewall integration are not identical across all network modes:

| Environment | Related behavior |
| --- | --- |
| Rootful Linux bridge | Docker usually creates NAT/forward rules and integrates with host firewall |
| Host network on Linux | Container shares host network namespace; standard bridge port mapping unnecessary and `-p` has no bridge-mode effect |
| None network | No default external network connectivity for bridge-style publishing |
| Rootless Docker | May use user-space networking; mappings and firewalls may bypass rootful Docker rule datapaths |
| Docker Desktop | Engine runs inside a Linux VM; both host firewall and Desktop forwarding layer affect connections |
| Overlay network | Traffic may traverse multi-host encapsulation and policies; published ports may be handled by ingress/routing mesh depending on system |

When using `--network host` on Linux, the application binds directly inside the host's network namespace. Ports can collide with other services, and the host firewall treats it as host traffic. Bridge-style `-p` port publishing does not create mappings in host mode.

On Docker Desktop, binding to `127.0.0.1` or `0.0.0.0` goes through Desktop's networking layer and Linux VM. Do not infer every iptables detail inside the VM from the Windows/macOS host firewall. Consult documentation and diagnostic tools for your specific platform.

## 11. Security Risks When Publishing Ports

Port publishing can make services reachable from broader networks than intended. Common risks include:

- Publishing on all interfaces when only internal access is required.
- Publishing databases or admin dashboards directly to the Internet.
- Configuring only UFW INPUT while leaving Docker's FORWARD/DNAT path uncontrolled.
- Filtering only IPv4 while overlooking IPv6.
- Allowing entire untrusted subnets to reach management ports.
- Using a reverse proxy while leaving backend ports published publicly alongside it.
- Failing to check firewalls, routers, or cloud security groups outside the host.

Risk mitigation measures:

1. Publish only necessary ports.
2. Bind to loopback or specific interface addresses when public exposure is not required.
3. Keep backends and databases on internal networks, publishing only the reverse proxy/gateway.
4. Apply firewalls at the proper hook/chain for the active Docker backend.
5. Check both IPv4 and IPv6.
6. Restrict source access to dashboards, admin APIs, and sensitive endpoints.
7. Verify from the host, LAN, and external networks within authorized scope.
8. Monitor firewall and application logs; periodically audit and remove unneeded published ports.

## 12. Hands-On Example: Allowing Access Only from the Host

Create a web container published only on host loopback:

```bash
docker run -d \
  --name web-local \
  -p 127.0.0.1:8088:80 \
  nginx:alpine
```

Test on the host:

```bash
curl -I http://127.0.0.1:8088/
docker port web-local
```

From another machine on the LAN, try accessing `http://<host-lan-ip>:8088`. Connections should not reach the service via the host loopback bind. If another access path succeeds, check whether a different container/service publishes the same service on another address, or whether a reverse proxy is forwarding it.

Remove the container:

```bash
docker rm -f web-local
```

## 13. Hands-On Example: Publishing for LAN with Source-Restricted Firewall

Suppose the host has a management interface and an API must accept connections from a management subnet. Safe workflow:

1. Identify the host IP of the management interface and the container's bridge.
2. Publish to the specific host address instead of all interfaces:

```bash
docker run -d \
  --name admin-api \
  -p 192.0.2.10:8443:8443 \
  admin-api:1.0
```

3. Configure the host firewall so only the management subnet can reach the published port, using a mechanism compatible with the Docker backend.
4. If the host runs in the cloud, check security groups/network ACLs to allow only required management sources.
5. Test from one machine inside the permitted subnet and one outside the subnet.
6. Check IPv6 rules if the host publishes IPv6 or has an IPv6 path to the service.

Replace `192.0.2.10` and the example management subnet with real addresses. If the host IP does not exist on the machine, Docker may refuse to create the mapping. Verify addresses before deploying.

## 14. Diagnosing Access Errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Host can reach it, other machines cannot | Bound to loopback or firewall blocks external sources | `docker port`, host IP, firewall rules |
| Unreachable from the host | App not listening, wrong container port, or wrong mapping | `ss` inside container, `docker inspect`, app logs |
| Port published, no listener shown in host `ss` | DNAT executes in kernel with no proxy socket | Check NAT rules and `docker port` |
| UFW reports deny, yet port remains reachable | Published packets go through FORWARD/DNAT instead of INPUT | Check iptables/nftables and Docker integration |
| IPv4 blocked, IPv6 still reachable | Firewall covers only IPv4 or IPv6 published separately | `ip6tables`/`nft`, `ip -6 address`, port mappings |
| LAN works, Internet cannot reach it | Router NAT, cloud security group, or upstream firewall | Check gateway and external firewall layers |
| Only some clients can connect | Source ACL, asymmetric routing, or upstream policy | Capture packets and compare source IPs |
| Port mapping fails at startup | Host port taken by another process/container or invalid host IP | `ss -lntup`, `docker ps`, `ip address` |

Minimum inspection steps:

```bash
docker port admin-api
docker inspect admin-api --format '{{json .NetworkSettings.Ports}}'
docker exec admin-api ss -lntup
sudo iptables -t nat -S
sudo iptables -S DOCKER-USER
sudo nft list ruleset
```

Run commands matching the actual backend. If the container image lacks `ss`, use a diagnostic container in the same network namespace or `nsenter`. Do not alter firewalls before mapping the packet path; record the existing ruleset prior to making changes.

## 15. Pre-Publishing Service Checklist

| Question | Confirmation |
| --- | --- |
| Does the service truly need access from the host/external network? | Publish only when needed |
| Which host IP should be bound? | Loopback, management interface, or all interfaces |
| Which address/port does the container app listen on? | Correct protocol, port, and bind address |
| Is there a host port conflict? | Check existing sockets and mappings |
| Which firewall backend is active? | iptables, nftables, or platform integration |
| Are filtering rules on the right path? | Distinguish INPUT from FORWARD/DNAT |
| Are source access restrictions defined? | Clear CIDR, interface, and protocol |
| Is IPv6 published? | Check IPv6 mappings and firewalls |
| Do router/cloud firewalls permit it? | Align off-host policies |
| Should a reverse proxy be used? | Prefer publishing only the required gateway |
| Tested from multiple locations? | Host, LAN, and external network within authorized scope |
| Can publishing be removed when no longer needed? | Review and cleanup process exists |

## Common Misconceptions

**“`-p 8080:80` opens the port only on localhost.”** When host IP is omitted, Docker typically publishes on broader host addresses, not just loopback. Explicitly specify `127.0.0.1` or a specific interface address when restriction is needed.

**“`EXPOSE` opens the firewall and publishes ports.”** `EXPOSE` is image metadata only. `-p` or Compose `ports` is required to publish a host port.

**“Blocking a port in UFW INPUT always blocks a Docker published port.”** Published traffic is typically DNATed and forwarded via the FORWARD path. Check the active firewall backend and actual Docker rules.

**“`DOCKER-USER` always exists.”** That chain belongs to the iptables backend. With an nftables backend or other network modes, integration and extension points differ.

**“Publishing a port means every client can connect.”** Bind addresses, routes, firewalls, security groups, and the application itself can all restrict or block connections.

**“An IPv4 firewall automatically protects IPv6.”** IPv6 has its own ruleset and packet path. Inspect both address families.

**“An app binding `127.0.0.1` inside a container still receives DNAT traffic to the container IP.”** Container loopback is not the `eth0` interface. Applications usually need to bind `0.0.0.0` or the container IP to accept forwarded traffic.

## Conclusion

Port publishing creates an entry point from the host to a container's port. The host IP in the mapping determines which interface/address accepts connections; omitting the host IP usually publishes the service more broadly than loopback. Firewalls must control the right packet path, especially because Docker published traffic on Linux typically traverses DNAT and FORWARD rather than only INPUT. The iptables backend provides `DOCKER-USER` for adding policy; nftables backends require equivalent integration.

Before publishing a service, identify exactly which clients need access, bind the port to an appropriate host address, verify the application listens on the right interface inside the container, restrict sources at the host firewall and external network layers, and verify from multiple vantage points. Publish only necessary gateways, keep backends internal, and inspect IPv4/IPv6 separately. This approach keeps access scope controlled rather than inadvertently turning every application port into a public service.
