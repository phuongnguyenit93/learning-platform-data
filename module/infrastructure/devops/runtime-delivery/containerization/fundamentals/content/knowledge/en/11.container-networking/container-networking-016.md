# Observing Connectivity with Network Inspect and Network Diagnostic Tools

In the **Container Networking, DNS, and Service Publishing** chapter, this lesson explains how to inspect the network configuration of Docker networks and containers, and then combine Linux utilities to pinpoint where connectivity fails. A failed ping or an HTTP timeout only tells you communication did not succeed; to find the root cause, determine which networks the container participates in, what IPs and routes were assigned, how DNS resolves, whether the service port is listening, and where packets stop.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. Being able to read network inspection output and use diagnostic tools enables evidence-based container operations, separating Docker configuration errors from DNS, routing, firewall, or application issues.

## Learning Objectives

After this lesson, learners will be able to:

- List and inspect networks using docker network ls and docker network inspect.
- Read driver, scope, subnet, gateway, IPAM, options, and endpoints in inspect output.
- Inspect a container's network attachments, IPs, MACs, routes, DNS, and port mappings.
- Distinguish bridge, host, none, and container network modes.
- Verify DNS, TCP/UDP reachability, and application socket states.
- Use ip, bridge, ss, curl, nc, and tcpdump to gather evidence on Linux.
- Diagnose layer by layer from network configuration up to the application.
- Recognize differences when the Docker daemon runs remotely, on Docker Desktop, or with rootless Podman.

## 1. Diagnostic Principle: Move from Configuration to the Packet Path

When a container cannot reach a service, do not start by changing firewall rules or restarting all of Docker. First describe the expected connection accurately:

- Which container is the source, and which network is it on?
- Is the destination another container, a host service, or an external address?
- Does the connection use a DNS name or a direct IP?
- Is the protocol TCP, UDP, or ICMP?
- Is the destination port an internal container port or a host-published port?
- Is the error a DNS resolution failure, connection refused, timeout, or an application HTTP error?

A practical inspection workflow:

1. Identify containers and networks using Docker inspect.
2. Read subnets, gateways, endpoints, and network modes.
3. Check IPs, routes, neighbors, and DNS inside the container.
4. Confirm the target process is listening on the right address and port.
5. Check the path across bridge, routing, firewall, and NAT if applicable.
6. Use packet captures when the layers above do not explain the fault.
7. Change one specific configuration item, then repeat the exact same test.

~~~mermaid
flowchart TD
    A["Identify source, target, protocol, and port"] --> B["docker network ls / inspect"]
    B --> C["docker inspect container"]
    C --> D["Check IP, route, DNS"]
    D --> E["Check target socket and app"]
    E --> F["Check bridge, route, firewall, NAT"]
    F --> G{"Fault point identified?"}
    G -->|No| H["tcpdump and compare both ends"]
    H --> G
    G -->|Yes| I["Fix one specific root cause"]
    I --> J["Repeat test and record"]
~~~

The goal is finding the first layer where traffic fails to pass as expected. If DNS returns the wrong address, there is no need to analyze NAT yet. If the TCP handshake succeeds while HTTP returns 500, basic networking is likely fine and application logs should be checked.

## 2. Listing Networks with docker network ls

Begin by viewing the networks managed by the Docker daemon:

~~~bash
docker network ls
~~~

Example output:

~~~text
NETWORK ID     NAME       DRIVER    SCOPE
a1b2c3d4e5f6   bridge     bridge    local
b2c3d4e5f6a1   host       host      local
c3d4e5f6a1b2   none       null      local
d4e5f6a1b2c3   app-net    bridge    local
~~~

Important columns:

- **NETWORK ID:** Network identifier within the daemon.
- **NAME:** Name used in run, connect, disconnect, and inspect commands.
- **DRIVER:** Network driver type, such as bridge, host, overlay, or macvlan.
- **SCOPE:** Management scope, typically local or swarm.

Filter by driver:

~~~bash
docker network ls --filter driver=bridge
~~~

Or filter by name:

~~~bash
docker network ls --filter name=app-net
~~~

Default networks usually include bridge, host, and none. User-defined networks are created per application needs. Do not infer the full configuration solely from name or driver; use inspect for details.

## 3. Reading docker network inspect

Core command:

~~~bash
docker network inspect app-net
~~~

This returns the network configuration as JSON. Common fields include:

| Field | Meaning |
|---|---|
| Name | Network name |
| Id | Network ID |
| Created | Creation timestamp |
| Scope | Management scope |
| Driver | Network driver |
| EnableIPv6 | Whether IPv6 is enabled |
| IPAM | IP Address Management configuration |
| IPAM.Config | Subnets, gateways, and IP ranges |
| Options | Driver-specific options |
| Internal | Whether the network is marked internal |
| Attachable | Whether workloads can attach per policy/driver |
| Containers | Endpoints/containers currently attached to the network |

Abbreviated example of a user-defined bridge:

~~~json
[
  {
    "Name": "app-net",
    "Driver": "bridge",
    "Scope": "local",
    "EnableIPv6": false,
    "IPAM": {
      "Config": [
        {
          "Subnet": "172.25.0.0/24",
          "Gateway": "172.25.0.1"
        }
      ]
    },
    "Containers": {
      "container-id": {
        "Name": "app-a",
        "IPv4Address": "172.25.0.2/24",
        "MacAddress": "02:42:ac:19:00:02"
      }
    }
  }
]
~~~

This is an illustrative structural example, not fixed output across all versions. A network may have multiple subnets, IPv6, empty endpoints, or other fields depending on driver and configuration.

### Inspecting Selected Fields with format

You do not always need to read the entire JSON output. Go templates can be used:

~~~bash
docker network inspect --format '{{.Name}} {{.Driver}} {{.Scope}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Options}}' app-net
~~~

List container endpoints on the network:

~~~bash
docker network inspect --format '{{range $id, $c := .Containers}}{{$c.Name}} {{$c.IPv4Address}} {{$c.MacAddress}}{{println}}{{end}}' app-net
~~~

If jq is available, processing JSON is even easier:

~~~bash
docker network inspect app-net | jq '.[0] | {Name, Driver, Scope, IPAM, Containers}'
~~~

Distinguish network existence from active endpoints. A network can exist even when zero containers are connected to it.

## 4. Inspecting a Container's Network Config with docker inspect

Network inspect shows configuration at the network level. Docker inspect on a container shows which networks the container actually participates in.

~~~bash
docker inspect app-a
~~~

To focus on network attachments:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' app-a
~~~

Details typically include:

- Network name and network ID.
- Endpoint ID.
- MAC address.
- IPv4Address and IPv6Address.
- Endpoint gateway.
- IPAMConfig if the endpoint has custom settings.

Check network mode:

~~~bash
docker inspect --format '{{.HostConfig.NetworkMode}}' app-a
~~~

Check port mappings recorded by Docker:

~~~bash
docker inspect --format '{{json .NetworkSettings.Ports}}' app-a
docker port app-a
~~~

Do not confuse the ExposedPorts field in image/container config with published ports. Merely declaring EXPOSE in a Dockerfile does not open ports on the host. To publish, `-p` or `--publish` must be configured at container creation.

### Comparing Two Containers' Networks

Inspect each container:

~~~bash
docker inspect --format '{{.Name}} {{json .NetworkSettings.Networks}}' app-a
docker inspect --format '{{.Name}} {{json .NetworkSettings.Networks}}' app-b
~~~

If two containers need to communicate directly by name on a user-defined bridge, confirm both are attached to the intended shared network. A single container can participate in multiple networks and hold multiple IP addresses.

Inspect results reflect state managed by the Docker daemon. If configuration was just changed, re-inspect after the operation finishes; running containers may not receive every change as expected if recreation is required.

## 5. Understand NetworkMode Before Searching for Veth and Bridge

Not every container uses a veth pair and Linux bridge. Check NetworkMode before diving into host interfaces.

| Network mode | Behavior | Inspection focus |
|---|---|---|
| bridge | Container has its own network namespace and connects to a bridge network | Network inspect, IP, veth, bridge, routes |
| host | Container shares the host's network namespace on Linux | Host sockets and interfaces; do not assume a separate veth exists |
| none | Not attached to external networks; usually only loopback | Verify intentional isolation config |
| container:<id/name> | Shares the network namespace of the specified container | Inspect the namespace-owning container and related processes |

Host mode differs by platform. On Linux Docker Engine, the container uses the host's network stack and has no dedicated bridge IP. Docker Desktop implements host networking depending on version and configuration.

With none, an application may run while having no network path to other services. That may be intentional for security, not an error.

## 6. Inspecting IPs, Interfaces, and Routes Inside a Container

If the image includes iproute2 tools, run:

~~~bash
docker exec app-a ip -br addr
docker exec app-a ip route
docker exec app-a ip neigh
~~~

These commands answer three questions:

- **ip addr:** Which interfaces and addresses does the container have?
- **ip route:** Which interface/gateway will packets to a subnet or destination IP use?
- **ip neigh:** Has the container resolved MAC addresses for neighboring IPv4/IPv6 addresses?

If a minimal image lacks the ip command, use a temporary diagnostic container attached to the same network, or use nsenter from the Linux host. Temporary diagnostic tools must have appropriate privileges and network attachment; avoid installing extra packages into production images for one-time checks.

On a Linux host, retrieve the container's PID:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' app-a)
sudo nsenter -t "$PID" -n ip -br addr
sudo nsenter -t "$PID" -n ip route
sudo nsenter -t "$PID" -n ip neigh
~~~

nsenter commands require appropriate privileges and should only be used when the PID belongs to a running container. They execute inside the specified process's network namespace.

## 7. Checking DNS and Container Name Resolution

On a Docker user-defined bridge network, embedded DNS normally lets containers look up container names or network aliases on the same network. Inside the container, DNS configuration usually points to Docker's internal resolver address, such as 127.0.0.11.

Inspect resolver config:

~~~bash
docker exec app-a cat /etc/resolv.conf
~~~

Test name resolution:

~~~bash
docker exec app-a getent hosts app-b
~~~

If nslookup or dig is available:

~~~bash
docker exec app-a nslookup app-b
docker exec app-a dig app-b
~~~

These utilities may not be present in the image. Choose available tools or use a diagnostic container on the same network.

When DNS fails to resolve, check in order:

1. Do both containers share a network or have a shared alias?
2. Does the queried name match the exact container name or network alias?
3. Does the container have a valid resolv.conf file and resolver?
4. Does the network have custom DNS settings or an option disabling embedded DNS?
5. Is a firewall or policy blocking DNS queries?
6. Does the application hold a stale DNS cache or use its own resolver?

The default bridge has different name-resolution behavior from a user-defined bridge. Do not assume container names always resolve via DNS on every network type.

If using Podman, name-resolution capabilities depend on the network backend and DNS plugin/Netavark configuration. Inspect the network and runtime config rather than mechanically applying Docker behavior.

## 8. Distinguishing DNS, TCP, HTTP, and Application Errors

A test should separate layers:

| Result | What it typically suggests | Next check |
|---|---|---|
| Cannot resolve name | DNS or network alias | resolv.conf, getent, nslookup, network attachment |
| Ping IP fails | ICMP blocked or network path issue | routes, neighbor, firewall, tcpdump |
| TCP connection refused | Reached host/target, but no matching listener or device actively rejected | socket listen, bind address, port |
| TCP timeout | Packets dropped, wrong route, firewall, or target unresponsive | routes, firewall, tcpdump on both ends |
| TCP connects, HTTP 404/500 | TCP path works; issue in HTTP routing or application | URL/path, reverse proxy, application logs |
| Fails only when using hostname | DNS, alias, or DNS cache | compare request by IP vs. hostname |
| Fails only from outside host | Port publishing, host firewall, or host ingress path | docker port, host listener, DNAT/firewall |

Ping is not a sufficient test for TCP or HTTP. A firewall may block ICMP while allowing TCP; conversely, successful ping does not prove the application is listening on the right port.

## 9. Checking Whether the Application Listens on the Right Address and Port

On the target container, inspect sockets:

~~~bash
docker exec app-b ss -lntup
~~~

If the image lacks ss, inspect from the host namespace or use diagnostic tools. Verify:

- Is the process listening?
- Does the port match what the client calls?
- Does the application bind 0.0.0.0, an interface address, or only 127.0.0.1?
- Is the application using TCP or UDP?
- Did the process start successfully or exit?

If the application binds only 127.0.0.1 inside the container, other containers cannot reach that listener via the container's IP address. Services receiving network connections usually must bind to an appropriate address, such as 0.0.0.0 or the interface IP.

Inspect logs:

~~~bash
docker logs --tail 100 app-b
docker logs --since 5m app-b
~~~

Logs often show which port the application bound to, initialization errors, or rejected requests.

## 10. Testing TCP and HTTP Connectivity from the Source Container

Once DNS resolves and the target port is known, test TCP:

~~~bash
docker exec app-a nc -vz -w 3 app-b 8080
~~~

Depending on the netcat version, syntax and output vary. If nc is unavailable, use curl for HTTP:

~~~bash
docker exec app-a curl -v --connect-timeout 3 http://app-b:8080/health
~~~

When testing HTTPS, observe the TLS handshake and certificate as well:

~~~bash
docker exec app-a curl -v --connect-timeout 5 https://api.internal.example/health
~~~

If the application uses UDP, use an appropriate tool such as netcat in UDP mode or an actual protocol client. A successful TCP check does not prove UDP works.

Testing directly by IP temporarily separates DNS from the network path:

~~~bash
docker exec app-a curl -v --connect-timeout 3 http://172.25.0.3:8080/health
~~~

If connecting by IP succeeds while connecting by name fails, focus on DNS/aliases. If both fail, keep checking sockets, routes, and the packet path.

## 11. Verifying Port Publishing from the Host

For a container with a published port:

~~~bash
docker run -d --name web \
  -p 8080:80 \
  nginx:alpine
~~~

View mappings:

~~~bash
docker port web
docker inspect --format '{{json .NetworkSettings.Ports}}' web
~~~

Test from the host itself:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

If external clients need access, test from another machine using the host's IP address or hostname. Check whether the port is bound to loopback or all interfaces. For example:

- `-p 8080:80` typically publishes on applicable host addresses by Docker default.
- `-p 127.0.0.1:8080:80` binds only to the host's IPv4 loopback.
- `-p 192.0.2.10:8080:80` binds to a specific host address if that address exists and is supported.

Port publishing is not the same as EXPOSE. EXPOSE is metadata describing the port an application expects to use; it does not create a host mapping.

If containers share a user-defined bridge, other containers normally call the container directly using its DNS name and internal port. Do not loop through a host-published port unless required by architecture.

## 12. Observing Linux Bridges, Veths, and FDB on the Host

On a Linux host, these commands help observe devices:

~~~bash
ip -br link
ip -br addr
ip route
bridge link
bridge fdb show
~~~

Meaning:

- ip -br link: compact link state and interface names.
- ip -br addr: addresses assigned to interfaces.
- ip route: host routes.
- bridge link: ports attached to bridges.
- bridge fdb show: MAC forwarding database table.

Bridges created by Docker for user-defined bridges normally have prefix br- followed by the network ID; the default bridge is usually docker0. Veth names can change when endpoints are recreated. Use network inspect to grab the ID and correlate with actual host interfaces.

Inspect bridge details:

~~~bash
ip -d link show type bridge
ip -d link show docker0
bridge vlan show
~~~

Not every bridge enables VLAN filtering or has VLAN configuration. Run bridge vlan show only when investigating VLANs.

## 13. Checking Firewalls, Forwarding, and NAT

If containers on the same bridge communicate yet cannot reach other subnets or the Internet, inspect host routing and firewalls.

IPv4 forwarding status:

~~~bash
sysctl net.ipv4.ip_forward
~~~

View nftables rules:

~~~bash
sudo nft list ruleset
~~~

On systems using iptables:

~~~bash
sudo iptables -S
sudo iptables -t nat -S
sudo iptables -L -n -v
~~~

Docker can create firewall rules for forwarding, isolation, and NAT. Exact rules depend on Docker version, firewall backend, and daemon settings. Podman/Netavark can likewise manage rules in its own way.

When packets reach a host interface without leaving the next interface, check:

- Is IP forwarding enabled?
- Does the host have a route to the target network?
- Is a firewall chain or nftables rule dropping packets?
- Does NAT/masquerade apply to the right subnet and interface?
- Did firewall policies change after the runtime created the network?

Never flush all firewall rules or clear the ruleset as a first troubleshooting step. Doing so can expose services or break connectivity for the host and other workloads. Identify the specific rule and adjust with care.

## 14. Using ss to Inspect Sockets on the Host

The ss command inspects listening or connected sockets:

~~~bash
sudo ss -lntup
sudo ss -tnp
sudo ss -uap
~~~

Common flags:

- -l: listening sockets only.
- -n: numeric ports and addresses.
- -t: TCP.
- -u: UDP.
- -p: show owning process when privileged.

If a port is published yet no docker-proxy process appears listening, that alone does not prove publishing is broken. Docker can implement port forwarding mainly via firewall/NAT without a userland proxy in many configurations. Combine docker port, inspect, and firewall rules.

## 15. Using tcpdump to Pinpoint Where Packets Stop

When inspect, routes, and sockets do not explain a fault, packet captures reveal actual traffic. On a Linux host, tcpdump can capture on a specific interface or across all interfaces:

~~~bash
sudo tcpdump -ni any host 172.25.0.3 and port 8080
~~~

Examples:

~~~bash
# Watch ARP on a bridge
sudo tcpdump -ni br-app arp

# Watch TCP to an application port
sudo tcpdump -ni any 'tcp port 8080'

# Watch UDP/TCP DNS
sudo tcpdump -ni any 'port 53'

# Watch traffic on a specific veth
sudo tcpdump -ni veth-a-host
~~~

If interfaces have different names, substitute actual names. Root privileges or appropriate capabilities may be required.

Interpret results along the path:

- No packets leaving source container: check source app, routes, and namespace.
- Packets seen on host-side veth, not reaching bridge/target: check bridge ports, FDB, VLANs, and firewall.
- SYN arrives at target container with no SYN-ACK or RST: check target listener, firewall, and namespace.
- SYN followed by RST: usually a target stack/device actively rejecting or no listener present.
- TCP handshake completes, HTTP fails: check TLS, reverse proxy, and application.
- Requests leave, replies never return: check reverse routes, NAT, firewalls, and upstream networks.

Capturing on any can display the same packet multiple times as it crosses multiple interfaces. Do not count lines as independent requests; match interfaces, source/destination tuples, and timestamps.

## 16. Checking Dynamic Network Attachments

Containers can be connected to or disconnected from user-defined networks while running:

~~~bash
docker network connect app-net app-a
docker network disconnect app-net app-a
~~~

After each change, inspect again:

~~~bash
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' app-a
~~~

If a container has multiple networks, inspect actual routes and gateways. A multi-network container can have multiple interfaces; default route and source address selection affect packet paths.

When disconnecting, confirm the container retains another network to preserve management connectivity if needed. Avoid disconnecting networks in use by production workloads without an alternate access plan.

## 17. Scenario-Based Troubleshooting

### Scenario A: Two Containers Cannot Resolve Each Other's Names

Check:

~~~bash
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' app-a
docker inspect --format '{{json .NetworkSettings.Networks}}' app-b
docker exec app-a cat /etc/resolv.conf
docker exec app-a getent hosts app-b
~~~

Confirm both containers share the network and names/aliases match. If using the default bridge, consider migrating to a user-defined bridge if container-name DNS is needed.

### Scenario B: Name Resolves, TCP Times Out

Check IPs and routes:

~~~bash
docker exec app-a ip addr
docker exec app-a ip route
docker exec app-a ip neigh
~~~

On the target container:

~~~bash
docker exec app-b ss -lntup
docker logs --tail 100 app-b
~~~

If the listener is valid, capture packets with tcpdump on the veth/bridge and check firewalls.

### Scenario C: TCP Connection Refused

Verify the application listens on the right port and bind address. If the process binds only 127.0.0.1, change bind settings to accept connections on the container interface. Check startup logs and which port the app actually opened.

### Scenario D: Containers Reach Each Other, Cannot Reach the Internet

Check the container's default route, bridge gateway, IP forwarding, host routes, NAT/masquerade, firewalls, and DNS. Try reaching an external IP first to separate DNS from routing; then test name resolution.

### Scenario E: Reachable from Host, Unreachable from External Machine

Check the published port's bind address, host firewall, infrastructure security groups/network ACLs, routes into the host, and whether the service listens on the right port. Use docker port and inspect to confirm mappings.

### Scenario F: Requests Reach Application, Wrong Response Returned

The network delivered the request to the application. Inspect application logs, HTTP paths, Host headers, TLS, reverse proxies, authentication, and downstream dependencies.

## 18. Differences with Docker Desktop, Remote Daemons, and Podman

### Remote Docker Daemon

The Docker CLI can control remote daemons via contexts:

~~~bash
docker context ls
docker context show
docker context inspect
~~~

When the daemon runs on another host, inspect commands reflect networks on the daemon's machine. localhost, filesystem bind mounts, and host interfaces are evaluated relative to the daemon environment, not necessarily the machine running the CLI.

For example, publishing `-p 8080:80` opens a port on the host running the daemon. If the CLI runs on a laptop while the daemon sits on a remote server, visiting localhost:8080 on the laptop does not automatically reach the server.

### Docker Desktop

On Windows and macOS, Docker Engine usually runs inside a Linux VM or backend layer managed by Docker Desktop. Bridge and veth interfaces inside the VM may not appear directly in the desktop OS interface list. Prefer docker network inspect, docker inspect, logs, and diagnostic tools inside the Linux environment managed by the daemon.

### Podman

Equivalent commands generally include:

~~~bash
podman network ls
podman network inspect app-net
podman inspect app-a
podman port app-a
~~~

Rootful Podman can use bridges managed by Netavark. Rootless Podman may use pasta or slirp4netns; packet paths do not necessarily have a veth pair directly attached to a host bridge. Determine the network backend and rootful/rootless mode before using Linux tools to draw conclusions.

## 19. Connectivity Diagnostic Checklist

- [ ] Identified exact source, destination, protocol, and destination port.
- [ ] Confirmed daemon/context targets the right host.
- [ ] Listed networks and checked driver, scope, subnet, and gateway.
- [ ] Verified containers are attached to the expected network.
- [ ] Checked network mode: bridge, host, none, or container.
- [ ] Verified IPs, MACs, interfaces, and routes inside the container.
- [ ] Checked DNS resolver, hostname, and network aliases.
- [ ] Confirmed target process listens on right protocol, port, and bind address.
- [ ] Tested connection by IP to separate DNS from network path.
- [ ] Checked port publishing if clients access through the host.
- [ ] Checked bridge, veth, FDB, forwarding, and firewalls on Linux host.
- [ ] Used tcpdump when needed to pinpoint where packets appear or vanish.
- [ ] Read application logs and checked protocol-level responses.
- [ ] Changed one root cause and repeated the same test.
- [ ] Documented before/after configuration and results so incidents are reproducible.

## Common Misconceptions

### docker network inspect Shows Complete Application State

Inspect provides network and endpoint configuration managed by the daemon. It does not prove a process is listening, DNS queries succeed, or firewalls allow packets.

### Having an IP Means the Container Can Connect

Having an IP is only one prerequisite. Routes, neighbor resolution, bridges, firewalls, listeners, and the application can still fail.

### Ping Failing Means TCP Will Fail Too

ICMP may be blocked while TCP works fine. Always test using the application's actual protocol and port.

### EXPOSE Means a Port Is Open on the Host

EXPOSE is image metadata. To publish a port to the host, configure publishing at container creation and verify actual mappings.

### Connection Refused and Timeout Are the Same Error

Refused usually indicates an active rejection or no matching listener. Timeout typically suggests dropped packets, wrong routes, or an unresponsive target.

### Localhost in a Container Is the Host or Another Container

127.0.0.1 is always loopback of the current network namespace. To call another container, use a DNS name/IP on a shared network; to call the host, use the platform-appropriate host-address mechanism.

### Every Container Has a Veth Pair on the Host

Host mode, none mode, container network mode, rootless networking, and other backends can have different structures. Check network mode and runtime before hunting for veths.

### You Can Flush the Firewall for a Quick Test

Flushing rules can expose services or break host connectivity. Gather rules and packet evidence first, then edit only relevant policies.

## Self-Check

1. What two levels of information do docker network ls and docker network inspect provide?
2. What questions do the IPAM.Config and Containers fields in inspect output help answer?
3. How do you view a container's network attachments and IPs using docker inspect?
4. Why should you check NetworkMode before looking for a veth pair?
5. How can you distinguish a DNS failure from a TCP failure by testing hostname vs. IP?
6. How does connection refused differ from timeout?
7. How does EXPOSE differ from publishing a port with `-p`?
8. Which Linux commands help inspect bridge ports, FDB, routes, and listening sockets?
9. How can tcpdump help determine which layer a packet stops at?
10. Why does localhost carry a different meaning when the Docker daemon runs remotely?
11. How might rootless Podman differ from rootful Docker bridge during diagnosis?
12. Design an investigation workflow when container A resolves container B yet cannot connect to TCP port 8080.

By combining network inspect with checks of IPs, routes, DNS, sockets, firewalls, and packet captures, learners can pinpoint connectivity root causes layer by layer and fix the exact component at fault.
