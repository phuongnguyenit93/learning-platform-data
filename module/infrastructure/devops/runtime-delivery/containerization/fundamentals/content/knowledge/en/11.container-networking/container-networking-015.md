# Basic IPv6 Configuration and Identifying IPv4-Only Environments

Containers can use IPv4, IPv6, or both depending on Docker Engine configuration, network drivers, and host infrastructure. Having an IPv6 address on a container is not enough to conclude it has IPv6 Internet access; the host also needs appropriate routes, firewall rules, and upstream connectivity. Conversely, the existence of a DNS AAAA record does not prove the environment has an IPv6 path.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers connect via network namespaces, bridges, routing, and port publishing. This lesson covers basic IPv6 configuration, dual-stack verification, and recognizing signs of IPv4-only environments to choose suitable deployment configurations.

## 1. IPv4, IPv6, and Dual-Stack

IPv4 uses 32-bit addresses, commonly written as four decimal octets, such as **192.0.2.10**. IPv6 uses 128-bit addresses, written as colon-separated hexadecimal groups, such as **2001:db8:1::10**.

| Mode | Characteristics | Use case |
|---|---|---|
| IPv4-only | Network allocates and routes only IPv4 | Infrastructure has not deployed IPv6 |
| IPv6-only | Workloads use IPv6; reaching IPv4 requires a gateway or translation mechanism | Infrastructure standardized on IPv6 |
| Dual-stack | An interface or network carries both IPv4 and IPv6 | Transition phase needing access to both IPv4 and IPv6 services |

During transition periods, dual-stack lets applications reach services on both address families. However, dual-stack increases the number of paths to verify: DNS may return both A and AAAA records, applications may prefer IPv6 first, while firewalls or upstream links may permit only IPv4.

Common IPv6 address types:

| Type | Range or example | Scope |
|---|---|---|
| Loopback | ::1/128 | The current network namespace itself |
| Link-local | fe80::/10 | Only on the local network link; not forwarded by routers like global addresses |
| Unique Local Address (ULA) | fd00::/8, e.g., fd42:1234:5678:1::10 | Private networks, not routed on the public Internet |
| Global Unicast | Typically within 2000::/3 | Globally routable when properly allocated and configured |
| Documentation | 2001:db8::/32 | Used in documentation and examples, not real deployments |

Do not invent arbitrary global addresses. For private container networks, ULAs suit examples and internal communication; IPv6 Internet access requires a prefix and routing supplied by the network infrastructure.

## 2. What Does IPv6 in Container Networking Depend On?

For a container to communicate over IPv6, multiple layers must be verified:

1. **Application:** Listens and connects over IPv6; does not bind only to a specific IPv4 address.
2. **Network namespace:** The container's interface has an IPv6 address and appropriate routes.
3. **Docker network:** Driver and network configuration enable IPv6; the bridge has an IPv6 subnet if needed.
4. **Docker Engine:** Daemon configuration and firewall rules support IPv6.
5. **Host:** Kernel enables IPv6 with required addresses and routes.
6. **External infrastructure:** Routers, firewalls, security groups, and upstream links allow IPv6 traffic.
7. **DNS:** Service names have AAAA records when IPv6 access is needed; resolvers return matching results.

~~~mermaid
flowchart LR
    A[Application in container] --> B[Container network namespace]
    B --> C[Docker IPv6 bridge]
    C --> D[Host IPv6 routing and firewall]
    D --> E[Router / IPv6 upstream]
    E --> F[External IPv6 service]
    G[DNS AAAA] --> A
~~~

If any layer is unconfigured, IPv6 connectivity can fail even when the remaining layers work. Therefore, inspect from inside the container outward, then compare against the host and Docker network.

## 3. Checking IPv6 on a Linux Host

Before enabling IPv6 for containers, determine whether the host has IPv6. On a Linux host, inspect addresses:

~~~bash
ip -6 address show
~~~

An interface may hold:

- Link-local addresses starting with fe80:.
- ULA addresses starting with fd.
- Global unicast addresses, typically starting with a prefix assigned by an ISP or organization network.

Inspect the routing table:

~~~bash
ip -6 route show
~~~

To reach external IPv6 destinations, the host normally needs a default route or specific routes to targets. If only link-local or internal routes appear, the host may have limited local IPv6 communication without an IPv6 Internet path.

Check kernel status:

~~~bash
sysctl net.ipv6.conf.all.disable_ipv6
sysctl net.ipv6.conf.default.disable_ipv6
~~~

A value of 1 means IPv6 is disabled for that sysctl scope; 0 means it is not disabled by that option. Check per-interface settings too, as states and configurations can vary.

Check the route to a public IPv6 address:

~~~bash
ip -6 route get 2606:4700:4700::1111
~~~

2606:4700:4700::1111 is an example IPv6 address of a public resolver. `ip -6 route get` checks whether the kernel can select a path; it does not prove firewalls or upstream links permit connections.

Test connectivity:

~~~bash
ping -6 -c 3 2606:4700:4700::1111
curl -6 --connect-timeout 5 https://example.com/
~~~

ICMP may be blocked even when TCP/HTTPS works, so do not rely solely on ping results. Add a TCP/HTTPS test to a service the environment is authorized to reach.

## 4. Enabling IPv6 for Docker Bridge Networks

On Docker Engine running directly on Linux, IPv6 can be enabled for the default bridge via daemon configuration. Example settings in /etc/docker/daemon.json:

~~~json
{
  "ipv6": true,
  "fixed-cidr-v6": "fd42:1234:5678:1::/64",
  "ip6tables": true
}
~~~

In this example:

- ipv6 enables IPv6 support for the default bridge.
- fixed-cidr-v6 specifies the IPv6 prefix allocated to containers on the default bridge.
- ip6tables instructs Docker to manage corresponding ip6tables rules if the firewall backend and Engine version support this option.

The ULA prefix above is only an example for a private network. Do not reuse the same prefix across disconnected networks that may later be joined; manage prefixes to avoid collisions.

After editing daemon configuration, validate JSON syntax and restart Docker Engine per host operational procedures. Restarting the daemon can disrupt running containers, so perform it within an appropriate maintenance window. If the daemon fails to start, check Docker service logs and restore a valid configuration.

Not all Docker Desktop or rootless Engine installations use the Linux host's daemon file directly. In those environments, configuration depends on the platform's backend, version, and networking mechanics.

## 5. Creating a User-Defined Bridge Network with IPv6

For applications, create a user-defined bridge network rather than relying on the default bridge. You can declare both IPv4 and IPv6 subnets to create a dual-stack network:

~~~bash
docker network create --driver bridge --subnet 172.28.0.0/16 --ipv6 --subnet fd42:1234:5678:2::/64 app-dual
~~~

In this example, both the IPv4 subnet and IPv6 ULA belong to an internal lab network. Choose ranges that do not collide with LANs, VPNs, other Docker subnets, or remote networks the host connects to.

Inspect configuration:

~~~bash
docker network inspect app-dual
~~~

Under IPAM.Config, confirm both IPv4 and IPv6 subnets are present. Create a container attached to the network:

~~~bash
docker run -d --name web-v6 --network app-dual nginx:alpine
~~~

View the addresses assigned by Docker:

~~~bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{.GlobalIPv6Address}}{{end}}' web-v6
~~~

The field name GlobalIPv6Address is how Docker represents an endpoint's IPv6 address on a network. With a ULA, the word "Global" in the API field name does not imply the address is routable on the global Internet.

A container on a user-defined bridge can typically resolve other container/service names on the same network via Docker's embedded DNS. Name resolution alone does not prove IPv6 transport works; inspect the returned addresses and verify actual connectivity.

## 6. Inspecting IPv6 from Inside a Container

Minimal application images may lack networking tools. To inspect, run a temporary diagnostic container on the same network. For example, using Alpine and installing utilities in a disposable container:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache iproute2 iputils bind-tools curl >/dev/null && ip -6 addr show && ip -6 route show'
~~~

Inspecting addresses and routes confirms the container received IPv6 configuration. If only ::1 and link-local addresses appear, the container lacks a suitable ULA/global address on its application interface.

You can check DNS AAAA records:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache bind-tools >/dev/null && dig AAAA example.com'
~~~

If DNS returns AAAA, that is only the IPv6 address published by the domain. Test an actual IPv6 connection:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache curl >/dev/null && curl -6 --connect-timeout 5 https://example.com/'
~~~

Compare against IPv4:

~~~bash
docker run --rm --network app-dual alpine sh -c 'apk add --no-cache curl >/dev/null && curl -4 --connect-timeout 5 https://example.com/'
~~~

If curl -4 succeeds while curl -6 reports Network is unreachable, the container or its path may lack an IPv6 route. If a route exists yet connections time out, check firewalls, routers, routing policies, and IPv6 upstream links.

## 7. Identifying IPv4-Only Environments

No single command is sufficient to declare an entire environment IPv4-only. Combine evidence from the host, Docker networks, containers, DNS, and connection tests.

### 7.1. Indicators on the Host

Common signs:

- IPv6 is disabled on the kernel or interfaces via sysctl.
- Interfaces have only IPv4 addresses and no usable IPv6 addresses beyond loopback/link-local.
- No IPv6 default route or routes to destination prefixes.
- IPv4 connections succeed while IPv6 connections to the same service fail.
- Firewalls or security groups drop IPv6.

Link-local addresses fe80::/10 can appear even when the host has no external IPv6 connectivity. Therefore, seeing an IPv6 address in ip -6 addr does not mean the host has IPv6 Internet access.

### 7.2. Indicators in Docker

Inspect networks:

~~~bash
docker network ls
docker network inspect bridge
docker network inspect app-dual
~~~

If a network has only an IPv4 subnet and container endpoints have no IPv6 addresses, that Docker network does not currently provide IPv6 to containers. If the network has an IPv6 subnet yet containers lack appropriate routes, inspect endpoint and host configuration.

Inspect container:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' web-v6
~~~

Do not conclude an environment is IPv4-only merely because the default bridge lacks IPv6. User-defined networks can have independent configs, and Docker Desktop or rootless Engines can use different backends.

### 7.3. Diagnostic Matrix

| Observation | Possible conclusion | Next step |
|---|---|---|
| No IPv6 address beyond loopback/link-local and no IPv6 route | Host may not have IPv6 provisioned or enabled | Check sysctl, NIC config, and upstream network |
| Host has IPv6, container lacks IPv6 subnet/address | Docker network lacks IPv6 or endpoint unconfigured | Check daemon and network IPAM |
| Container has ULA, no IPv6 default route | May have internal IPv6 only | Check routes and gateway if external access is needed |
| DNS returns AAAA, curl -6 fails | DNS supports IPv6, transport path is not working | Check routes, firewalls, upstream |
| curl -4 succeeds, curl -6 fails | IPv6 path or service issue; environment may only work over IPv4 | Inspect host, container, and network policy |
| Host and container have IPv6 routes, TCP times out | Firewall/security group blocking or service not listening on IPv6 | Check listener, firewall, and bidirectional path |
| IPv6 works inside container, cannot publish externally | Incorrect port publishing or host firewall | Check bind address, mapping, and firewall rules |

Label an environment IPv4-only only after verification shows IPv6 is unsupported or lacks a usable path in the deployment scope. If IPv6 is blocked only on one route or service, describe the exact fault scope instead of assuming the entire system lacks IPv6.

## 8. DNS A and AAAA Records During IPv6 Transition

DNS commonly uses:

- A records to map a hostname to an IPv4 address.
- AAAA records to map a hostname to an IPv6 address.

Inspect both record types:

~~~bash
dig A api.example.com
dig AAAA api.example.com
~~~

A hostname may have only A, only AAAA, or both. If an application receives an AAAA record while the container has no IPv6 path, connections may fail or stall until timeout before falling back to IPv4 depending on the library and address-selection algorithm.

Do not delete AAAA records merely to work around a single misconfigured container if other clients still need IPv6. First identify which endpoint lacks IPv6 support: application, container, Docker network, host, or upstream.

For internal service discovery on a user-defined bridge, Docker DNS can return container endpoint addresses. Inspect actual records and addresses in the network; do not assume every network driver behaves identically for DNS.

## 9. Publishing Ports Over IPv4 and IPv6

Applications inside containers must listen on appropriate addresses. If a server binds only 127.0.0.1, external clients generally cannot reach it via the container interface. For dual-stack, the application can bind an appropriate wildcard or configure separate IPv4 and IPv6 listeners.

Example publishing an IPv4 host port:

```bash
docker run -d --name web-v4 -p 0.0.0.0:8080:80 nginx:alpine
```

Example publishing a port on all host IPv6 addresses:

```bash
docker run -d --name web-v6-published -p '[::]:8081:80' nginx:alpine
```

IPv6 addresses in port mappings must be enclosed in square brackets. IPv6 publishing support depends on Engine, host, and firewall configuration. After creating the container, verify mappings:

```bash
docker port web-v6-published
docker inspect --format '{{json .NetworkSettings.Ports}}' web-v6-published
```

EXPOSE in a Dockerfile is only metadata about expected application ports; it does not open ports on the host. `-p` creates the actual port mapping. Opening a port on the host also does not guarantee external firewalls allow access.

If the host supports only IPv4, publishing an IPv6 address will not yield usable IPv6 connectivity. Publish IPv4 and check the host's ingress policy. When serving both address families, verify listeners, port mappings, and firewalls for both IPv4 and IPv6.

## 10. Internal IPv6 Does Not Equal IPv6 Internet

A bridge network can assign ULAs to containers and allow containers to communicate with one another via IPv6. That only proves IPv6 works within that network's scope.

To reach external IPv6 services, you also need:

- A host with an appropriate IPv6 prefix or address.
- Routes from the bridge to the host and from the host to upstream.
- Gateways/routers knowing the return path to the container prefix or using an appropriate translation mechanism.
- Firewalls allowing required traffic in both outbound and return directions.
- The destination service having an IPv6 address and listening on the corresponding port.
- DNS and applications selecting IPv6 addresses when appropriate.

ULAs are not routed on the public Internet. If a bridge uses ULAs, containers can communicate internally; reaching the IPv6 Internet requires dedicated routing or gateway design. Do not assume Docker automatically allocates a global prefix or establishes IPv6 Internet paths simply because a network has the `--ipv6` flag.

## 11. Differences Between Linux Docker Engine, Desktop, and Rootless

### 11.1. Docker Engine on Linux

With Engine running directly on Linux, bridge containers connect through network namespaces, veth pairs, and Linux bridges. Addresses, routes, and firewalls can be inspected from the host with Linux tools. Daemon configuration, iptables/nftables, and sysctl directly affect IPv6 behavior.

### 11.2. Docker Desktop

Docker Desktop runs Docker Engine inside a Linux backend/VM environment. Addresses and routes seen from inside containers belong to that backend environment; they do not necessarily match interface addresses on the Windows or macOS host. Desktop network configuration and product version can affect IPv6, DNS, and port forwarding.

When diagnosing Desktop, check all of:

- IPv6 on the host operating system.
- Docker Desktop's network backend and configuration.
- Addresses/routes inside the container.
- Connectivity from inside containers and from host applications.

Do not use `ip -6 route` output inside a container to directly conclude whether the Windows/macOS host has or lacks IPv6.

### 11.3. Rootless Docker

Rootless Engine uses networking mechanisms different from bridges managed directly as root. IPv6 support, port forwarding, and firewalls depend on the rootless networking driver and version. Inspect from both container and host according to the active backend; do not blindly apply rootful Engine daemon configurations.

## 12. Step-by-Step Transition from IPv4-Only to Dual-Stack

When infrastructure uses IPv4 and you want to add IPv6, roll it out incrementally:

1. Verify whether the application can bind and connect over IPv6.
2. Inventory external dependencies: databases, APIs, brokers, DNS, and health endpoints.
3. Confirm the host, routers, firewalls, and upstream have IPv6 routes.
4. Create a dual-stack user-defined bridge network in a test environment.
5. Verify addresses, routes, and DNS from inside containers.
6. Test connectivity to IPv6 and IPv4 services; record behavior when one address family is unavailable.
7. Verify port publishing and ingress firewalls.
8. Run smoke tests and observe logs/metrics per address family.
9. Expand to staging, then perform controlled rollout.
10. Keep an IPv4 fallback path for dependencies lacking IPv6 support if architecture permits.

Applications must handle DNS returning multiple addresses. Do not assume every returned address is reachable; use network libraries with sound address-selection/fallback strategies and sensible timeouts.

## 13. Common Errors and How to Resolve Them

| Symptom | Possible cause | What to check |
|---|---|---|
| Container lacks an IPv6 address | Network has IPv6 disabled or IPAM lacks IPv6 subnet | docker network inspect, docker inspect |
| Only fe80:: address present | Only link-local exists, no ULA/global address on network | Check network IPAM and endpoint configuration |
| Has ULA, cannot reach IPv6 Internet | Missing route/upstream or ULA not publicly routable | ip -6 route, firewall, and gateway |
| DNS returns AAAA, connection times out | IPv6 routing or firewall not working | Compare curl -4 and curl -6 |
| Reports Network is unreachable | No matching route in namespace | Inspect ip -6 route |
| Internal connectivity works, external access fails | Incorrect port publish, listener, or ingress firewall | docker port, listener, and firewall |
| Host IPv6 works, container does not | Docker bridge/backend lacks route or IPv6 assignment | Inspect network and daemon/backend |
| Works on Linux, fails on Desktop | Backend difference or Desktop network configuration | Check backend and addresses at each layer |
| IPv6 ping fails, HTTPS works | ICMP may be blocked | Test TCP/HTTPS instead of relying solely on ping |

When troubleshooting, change one layer at a time and repeat the same test. This isolates whether the fault stems from network IPAM, host routing, firewalls, DNS, or the application.

## 14. Checklist for Verifying IPv6 and IPv4-Only Environments

Before concluding an environment supports IPv6, verify:

- The host has IPv6 enabled on the relevant interface.
- The host has a route to the destination prefix or address.
- The Docker network has an IPv6 subnet if workloads need IPv6.
- The container has an IPv6 address and appropriate routes.
- DNS returns A/AAAA records as required.
- The application listens or connects over the intended address family.
- Port mappings and firewalls permit required traffic.
- Test connections succeed over IPv6, not just IPv4.
- Internal ULA IPv6 has been distinguished from globally routable IPv6.
- Backend differences have been verified if running Docker Desktop or rootless.

If only IPv4 works, document whether the limit sits at the host, Docker network, container, or upstream. This enables deployment teams to decide whether to stay on IPv4 temporarily, enable dual-stack, or request infrastructure changes.

## 15. Key Takeaways

- Docker can run IPv4-only, IPv6-only, or dual-stack depending on Engine, network drivers, and infrastructure.
- Enabling IPv6 on a Docker bridge does not automatically create IPv6 Internet connectivity.
- ULAs suit private networks; link-local is link-scoped; global unicast requires an allocated prefix and proper routing.
- Use ipv6 and fixed-cidr-v6 for the default bridge on Linux Engine when appropriate; user-defined bridges can be created with `docker network create --ipv6`.
- Check the host with `ip -6 address`, `ip -6 route`, `sysctl`, and connectivity tests.
- Inspect Docker networks with `docker network inspect`, endpoints with `docker inspect`, and routes inside the container.
- A DNS AAAA record only shows a domain publishes an IPv6 address; verify actual reachability with `curl -6` or an equivalent tool.
- Distinguish missing routes from blocked firewalls, non-listening services, and upstream limits.
- Verify port publishing separately for IPv4/IPv6; EXPOSE does not open ports.
- Docker Desktop and rootless use distinct networking backends; verify on the actual target environment.

By checking addresses, routes, DNS, firewalls, and connectivity from inside the container simultaneously, operators can determine the exact scope where IPv6 is supported and recognize environments that operate strictly over IPv4.
