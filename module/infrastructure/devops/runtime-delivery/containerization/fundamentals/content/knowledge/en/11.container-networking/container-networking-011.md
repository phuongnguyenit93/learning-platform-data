# Using Host or None Networks and Evaluating Isolation Scope

Docker provides multiple network drivers that determine how containers communicate with the host and other networks. Two specialized modes are **host** and **none**. With host networking on Linux, a container shares the host's network namespace, so it has no separate network stack and does not need NAT or port publishing across a bridge. With none networking, a container gets its own network namespace containing only a loopback interface, with no external network attachment. These two choices produce vastly different levels of connectivity and must be selected based on operational requirements and desired isolation scope.

Network mode governs only the networking layer. It does not automatically alter all other container security boundaries such as user namespaces, mount namespaces, PID namespaces, capabilities, seccomp, or filesystem permissions. Therefore, evaluate host and none within the full container configuration rather than treating a network mode as a complete security control.

In the **Container Networking, DNS, and Service Publishing** chapter, learners explore how containers connect with each other, resolve names, and publish services. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging, running, and securing containers while managing networking, storage, resources, and deployment lifecycles.

## 1. Network Namespaces and Isolation Scope

On Linux, a network namespace provides an isolated network stack for a group of processes. Network objects that can be isolated per namespace include:

- Network interfaces and IP addresses.
- Routing tables.
- Sockets and listening ports.
- Firewall rules within the namespace, depending on kernel configuration and tools.
- Certain network parameters such as namespace-associated hostnames.

In standard bridge network mode, Docker creates a dedicated network namespace for the container and connects that namespace to the Docker network through a virtual Ethernet pair, a bridge, and appropriate routing/NAT rules.

The host and none modes change this setup:

~~~mermaid
flowchart TD
    subgraph HostMode["network host"]
        H[Host network namespace]
        HP[Host processes]
        CP[Container processes]
        HP --- H
        CP --- H
    end
    subgraph NoneMode["network none"]
        N[Container separate network namespace]
        LO[Loopback interface]
        NP[Container processes]
        NP --- N
        N --- LO
    end
~~~

In host mode, host processes and container processes share the host network namespace. In none mode, the container still has a dedicated network namespace, but has no external interface beyond loopback.

### 1.1. Network Isolation Differs from Process Isolation

Containers run with several distinct namespaces. Selecting network host changes only the network namespace; it does not automatically place container processes into the host's PID namespace, mount namespace, or user namespace. Other boundaries still depend on the runtime and options such as --pid, --ipc, --userns, --privileged, and capabilities.

Similarly, network none does not mean a container cannot access any host resources. If the container has a mounted Unix domain socket, shares an IPC namespace, is granted devices, or has broad filesystem permissions, it can still interact with those resources accordingly. None restricts only the IP network connectivity provided by a network namespace.

## 2. Using the Host Network

The host network driver lets a container use the host's network stack. On Linux, the container is not given a separate network namespace. It sees the host's interfaces and network addresses, shares the routing table, and binds sockets directly on those interfaces.

Run a container with the host network:

~~~bash
docker run --rm --network host --name host-metrics example/metrics-agent:1.0
~~~

If the application inside the container listens on TCP port 9100 on 0.0.0.0, that socket opens directly on the host's network stack. Clients can connect to the host address and port 9100 if firewalls, routing, and network policies allow.

### 2.1. No Port Publishing Needed

In bridge mode, operators normally use -p or --publish to map a host port to a container port:

~~~bash
docker run -d --name web-bridge -p 8080:80 nginx:alpine
~~~

With host mode, the container already uses ports directly on the host, so mapping is unnecessary:

~~~bash
docker run -d --name web-host --network host nginx:alpine
~~~

If -p is specified alongside host mode, Docker ignores port mappings and typically issues a warning that publishing is disabled. Do not use -p expecting to assign a distinct port for a container in this mode.

### 2.2. Port Conflicts Occur on the Host

Because the container binds directly onto the host network stack, its port must be free on the host. If another process is already listening on TCP 8080, the application inside the container cannot bind to the same address and port normally.

Example:

~~~bash
ss -lntup
~~~

This command displays TCP/UDP sockets listening on a Linux host. Before starting the container, check which ports the application needs. If multiple host-mode containers attempt to bind the same port, only the first valid bind claims the port; the others typically fail with address already in use.

Host mode also puts container processes in direct port competition with services running natively on the host. Port assignments must be managed centrally just like host-native services.

### 2.3. Bind Address Determines Reachability Scope

An application binding to:

- 127.0.0.1: Accepts connections only via the host's loopback.
- A specific host IP address: Accepts connections via the interface holding that address.
- 0.0.0.0: Listens on all applicable IPv4 interfaces.
- IPv6 wildcard double-colon address: Listens on IPv6; accepting IPv4 over this socket depends on system configuration.

When using host mode, binding 0.0.0.0 can expose the service on networks the host connects to, depending on firewalls and routing. Do not assume the application is only exposed inside a Docker network. Configure the narrowest bind address needed and check the host firewall.

### 2.4. Loopback Is Shared with the Host

In host mode on Linux, 127.0.0.1 inside the container is the host's loopback because both share the same network namespace. An application inside the container can connect to services bound to the host's loopback; conversely, host services can see sockets the container opens on loopback.

This is helpful for monitoring agents or services that must reach a local host endpoint, though it also reduces the network boundary between container and host. Do not leave sensitive administrative services on loopback assuming host-mode containers cannot reach them.

## 3. Benefits and Risks of Host Mode

Host mode can be useful in cases requiring:

- Lower overhead without bridge, NAT, or port-forwarding translation.
- Inspecting and observing the host's network interfaces.
- Using ports or multicast/broadcast in ways dependent on the host network stack.
- Running agents that need to reach local loopback endpoints on the host.
- Handling high connection volumes or latency requirements that the current bridge architecture cannot satisfy.

In return, host mode carries these consequences:

| Aspect | Consequence |
|---|---|
| IP address | Container lacks a separate bridge IP; uses host addresses |
| Ports | Ports bind directly on the host and can collide with other services |
| Publishing | -p/--publish has no effect |
| Loopback | Container and host share loopback in Linux host mode |
| Firewall | Must evaluate host firewall policies and host interfaces |
| DNS | Depends on host/runtime resolver config and environment; test inside container |
| Network isolation | Container lacks a separate network namespace boundary from the host |
| Portability | Behavior differs across Linux Engine, Docker Desktop, and other runtimes/platforms |

Host mode does not automatically grant root privileges on the host. However, sharing the network namespace allows container processes to observe and use the host network stack within whatever privileges the process holds. Combining host mode with --privileged, host PID namespace, or sensitive mounts increases the risk surface substantially.

### 3.1. Firewalls and Access Policies

In bridge mode, Docker normally manages bridges, NAT, and firewall rules to support port publishing. With host mode, there is no corresponding Docker port mapping; the application opens sockets directly on the host. Administrators must ensure the host firewall permits the right sources and ports while avoiding unintended exposure.

Do not rely solely on firewall rules inside the container. Because the network namespace is shared, rules and network tools must be viewed from the host perspective. Modifying iptables or nftables from inside a container also depends on capabilities, permissions, and kernel configuration; do not grant CAP_NET_ADMIN just to make a network configuration command run unless genuinely required.

### 3.2. DNS in Host Mode

Host mode does not create a dedicated network interface, yet applications still need name resolution configuration. Resolver files, DNS search domains, and DNS policies may be provided differently depending on Docker Engine, host OS, and runtime. Inspect /etc/resolv.conf and test hostname resolution from inside the container.

Do not assume service names from a Docker bridge network resolve automatically when switching a container to host mode. Service names provided by a Docker network's embedded DNS may no longer be within the same resolution scope. If the application must call other services, use DNS/IPs reachable from the host network and check corresponding firewall rules.

## 4. Using the None Network

The none network creates an isolated network namespace without connecting that namespace to any external network. Docker typically creates a loopback interface inside the namespace; the container can use localhost among processes sharing that network namespace, but has no IP connectivity to the host or external networks through Docker interfaces.

Run a container with none:

~~~bash
docker run --rm --network none --name offline-job example/batch-worker:1.0
~~~

In this mode:

- No container IP on a bridge network.
- No default route to external networks.
- Cannot reach host services via host IP addresses solely through the network mode.
- Cannot receive connections from other containers over a Docker network.
- Loopback remains available so processes inside the container can communicate over 127.0.0.1 or ::1 when configured.

### 4.1. Loopback Still Works

None does not remove every interface. Loopback is an internal interface of the network namespace. Two processes inside the same container can start a server on 127.0.0.1:9000 and connect to that endpoint. Another container with its own network namespace cannot reach this container's loopback.

Example:

~~~bash
docker run --rm --network none alpine:3.21 sh -c 'cat /proc/net/dev; cat /proc/net/route'
~~~

The output shows loopback in the interface list and no default route. Exact contents depend on the kernel, image, and available tools.

### 4.2. DNS Does Not Create Network Connectivity

A none container may still have an /etc/resolv.conf file or resolver settings, but that does not mean it has a network path to a DNS server. If nameservers lie outside loopback, DNS queries typically cannot reach the destination because there is no external interface or route.

Thus, configuring --dns does not turn a none network into a connected network. If a workload needs DNS or external endpoints, choose an appropriate network mode or offload network access to a separate component.

### 4.3. None Does Not Block All Forms of Communication

None restricts the container's IP network stack, yet processes can still communicate via explicitly provided channels:

- Unix domain sockets placed inside the container's filesystem.
- Unix sockets shared via bind mounts or volumes.
- Shared IPC namespaces if permitted by runtime configuration.
- Files or queues exchanged through volumes.
- Special devices or interfaces granted to the container.

For example, if a container mounts /var/run/service.sock from the host, the application can communicate with the service owning that socket even when using --network none. Therefore, isolation reviews must inspect mounts and IPC, not just docker inspect network fields.

## 5. Suitable Use Cases for None Mode

None mode fits when a workload needs no network at runtime or needs IP connectivity minimized:

- Batch processing on data mounted into the container.
- Running standalone file transformation or validation steps.
- Executing data-processing utilities that do not call external APIs.
- Running compute tasks on local inputs.
- Performing verification steps in environments requiring strict egress restriction.
- Running applications where all required communication stays on loopback inside the container.

For example, a container analyzing input files from a volume:

~~~bash
docker run --rm --network none --read-only --mount type=bind,src=/srv/input,dst=/input,readonly --mount type=bind,src=/srv/output,dst=/output example/file-analyzer:1.0
~~~

The container needs no IP network to read input data and write results. --read-only makes the root filesystem read-only; the output mount grants dedicated write access. Ensure the process UID/GID permissions match the mounted host directories.

None mode does not replace a full sandbox. If running untrusted code, add an unprivileged user, drop capabilities, apply seccomp, AppArmor/SELinux, resource limits, and strict mount controls. A container with no network can still read or write host data if mounted and permitted.

## 6. Comparing Host, None, and Bridge

| Criterion | bridge | host | none |
|---|---|---|---|
| Separate network namespace | Yes | No in Linux host mode | Yes |
| Network interface beyond loopback | Yes, via veth/bridge | Uses host interfaces | Not connected externally |
| Dedicated container IP | Typically yes | No | No |
| Port publishing | Supported | Ignored/unneeded | No network path to publish |
| Access host loopback | Not directly via localhost | Shared loopback on Linux | No |
| Access external networks | Yes per routes/NAT/firewall | Uses host network | Not over IP network |
| Docker network DNS service discovery | Yes on user-defined networks | Not automatically like bridge | No |
| Network isolation scope | Separate namespace, bridge connectivity | Lower due to shared host stack | Higher regarding IP connectivity |
| Typical use case | Web/API and service containers | Agents or workloads needing host stack | Batch/offline workloads |

Bridge is the sensible default for most applications needing network communication. Host should be used when there is a clear requirement and reduced network isolation is acceptable. None suits workloads needing no external IP connectivity.

## 7. Configuration with Docker Compose

Compose supports specifying the network mode at the service level using network_mode.

### 7.1. Host Mode

~~~yaml
services:
  node-exporter:
    image: example/node-exporter:1.0
    network_mode: host
    restart: unless-stopped
~~~

With host mode, do not declare ports for port mapping. The application binds directly on the host network stack. Ensure ports do not conflict and the host firewall allows only expected sources.

### 7.2. None Mode

~~~yaml
services:
  offline-worker:
    image: example/offline-worker:1.0
    network_mode: none
    read_only: true
    volumes:
      - ./input:/input:ro
      - ./output:/output
~~~

The service uses none mode and accesses data solely through declared mounts. You cannot simultaneously attach this service to a standard bridge network via the networks property in typical Compose configurations; network_mode selects the service's network mode directly. Verify the Compose schema and runtime in use for complex configurations.

## 8. Inspecting Actual Network Mode

Do not rely solely on the Compose file or the run command; inspect the created container configuration.

### 8.1. View Network Mode

~~~bash
docker inspect -f '{{.HostConfig.NetworkMode}}' container-name
~~~

Output is typically host, none, bridge, or a specific network name. For containers using host mode, network settings may not display a separate IP like bridge containers.

### 8.2. View Interfaces and Routes from Inside the Container

If the image includes iproute2:

~~~bash
docker exec container-name ip addr
docker exec container-name ip route
~~~

With host mode on Linux, interface and route lists reflect the host's network namespace. With none mode, typically only loopback is visible and there is no default route.

If the image lacks the ip command, inspect kernel information:

~~~bash
docker exec container-name cat /proc/net/dev
docker exec container-name cat /proc/net/route
~~~

### 8.3. Check Listening Sockets

On a Linux host:

~~~bash
ss -lntup
~~~

In host mode, sockets opened by the container application appear in the same network namespace and are visible from the host. In none mode, sockets are reachable only via loopback inside that namespace or through separately shared IPC/sockets.

### 8.4. Check DNS and Connectivity

Inside the container, inspect the resolver:

~~~bash
cat /etc/resolv.conf
~~~

If the image has appropriate tools, test resolving names and connecting to required endpoints. With none mode, queries to external DNS servers will fail because there is no network path. With host mode, results depend on host DNS and routing alongside container resolver settings.

Do not test only with ping. ICMP may be blocked while TCP works, or vice versa. Test the exact protocol and port the application requires.

## 9. Differences Between Linux Engine and Docker Desktop

The host networking model is most clearly defined on Linux, where containers can directly use the host's network namespace. On Docker Desktop, Linux containers run inside a Linux VM; host network support and integration with the desktop OS depend on version and configuration options.

Therefore:

- Do not assume --network host on Docker Desktop behaves identically in every respect to Linux Engine running directly on a host.
- Check Docker Desktop version and whether host networking is enabled.
- Verify binding, loopback access, and actual ports through testing.
- On Windows or macOS, check documentation for your platform before designing around host mode.
- None mode still requires verification on the actual runtime since tools and network stacks may vary.

If deployment requirements depend tightly on Linux network namespaces, test on a Linux Engine matching production.

## 10. Evaluating Security and Isolation Scope

Choosing a network mode requires answering these questions:

1. Does the container need to receive connections from external networks?
2. Does it need to call external APIs, DNS, or databases?
3. Does it need access to the host's loopback or interfaces?
4. Can a bridge network with clear port publishing and firewall rules be used instead?
5. Does egress need to be restricted with network policies or firewalls?
6. If using none, could input/output data pass through volumes or Unix sockets?
7. Does the container mount administrative sockets, devices, or sensitive directories?

### 10.1. When Using Host

- Use only when there is a specific technical reason.
- Select ports and bind addresses deliberately.
- Check for port conflicts before rollout.
- Apply host firewalls and restrict source access.
- Do not grant --privileged or CAP_NET_ADMIN unless required.
- Run the container as an unprivileged user whenever possible.
- Evaluate PID, mount, IPC, and user namespaces together.
- Monitor sockets created by the container like host-native sockets.

### 10.2. When Using None

- Keep the root filesystem read-only if the application permits.
- Mount only required input/output paths and limit write permissions.
- Use unprivileged UID/GID.
- Do not mount the Docker socket or sensitive host paths unnecessarily.
- Limit CPU, memory, PIDs, and capabilities.
- Check shared Unix sockets or IPC, as they remain communication channels.
- Verify the application does not silently depend on external DNS, telemetry, or license servers.

### 10.3. Network Mode Does Not Replace Firewalls or Network Policies

Host mode shares the network stack and therefore requires host firewall policies. Bridge mode can combine firewalls, port publishing, and network segmentation. None mode eliminates external IP paths but does not control file, device, IPC, or kernel interface access granted to the container.

When granular per-workload egress policies are needed, a network driver supporting segmentation or an orchestration platform with network policies is usually better than forcing none on every service. If a workload needs specific permitted connections, none is too restrictive; choose a network design that permits precisely the required endpoints.

## 11. Common Errors and How to Resolve Them

| Symptom | Possible cause | What to check |
|---|---|---|
| -p does not open port when using host | Host mode ignores port publishing | Remove -p; verify app binds directly on host |
| address already in use | Port already claimed by host or another container | Run ss -lntup, pick another port, or stop conflicting service |
| Host container cannot resolve Compose service name | Not using bridge network DNS service discovery | Use DNS/IPs reachable from host and inspect resolver |
| None container cannot reach API | No external interface/route | Expected behavior; move network-dependent task to suitable network mode |
| None container cannot resolve DNS | DNS server unreachable through network namespace | Confirm requirements; none does not support external DNS without a network path |
| Host container exposes service on unintended interface | App binds wildcard or host has multiple interfaces | Configure bind address and host firewall |
| Host mode behaves differently on Docker Desktop | Desktop implements host networking differently from Linux Engine | Check version, settings, and test on target production runtime |
| None app still communicates with host | Shared Unix socket, bind mount, or IPC exists | Inspect mounts, IPC namespace, and socket files |

## 12. Examples of Choosing Network Mode by Workload

### 12.1. Host Monitoring Agent

An agent needs to read host metrics and expose a metrics endpoint on port 9100. If the agent must use the host network to observe interfaces or receive connections on host addresses, host mode may fit:

~~~bash
docker run -d --name metrics-agent --network host --read-only --cap-drop ALL --user 65532:65532 example/metrics-agent:1.0
~~~

This is only an illustrative baseline configuration. An agent may need read permissions for certain host information, /proc mounts, or specific capabilities; grant only what is truly necessary and evaluate the risk of each mount. Host mode does not automatically grant access to all host data.

### 12.2. Offline File-Processing Worker

A worker only reads files from an input mount, processes them, and writes results to output:

~~~bash
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --mount type=bind,src=/srv/input,dst=/input,readonly --mount type=bind,src=/srv/output,dst=/output example/offline-worker:1.0
~~~

The worker needs no DNS or network connectivity. The output mount is an intentionally granted write path. Check directory permissions so the application's UID/GID can write to the target location without running as root.

### 12.3. Standard Web Service

A web service accessed by a reverse proxy or other services on a Docker network should normally use a user-defined bridge network:

~~~bash
docker network create app-net
docker run -d --name web --network app-net -p 8080:8080 example/web:1.0
~~~

A bridge network creates a separate network boundary, supports container/service-name DNS within the network, and allows controlled port publishing. Host mode is usually unnecessary here; none would block the connectivity the service requires.

## 13. Pre-Deployment Checklist

- Identified what network access the application needs and why.
- Host mode chosen only when the host network stack is required.
- For host mode, verified port conflicts, bind addresses, firewalls, and DNS.
- Not using -p expecting port mapping in host mode.
- Checked runtime differences between Linux Engine and Docker Desktop.
- For none mode, confirmed the application does not require external DNS or endpoints.
- Checked what communication channels loopback, Unix sockets, volumes, and IPC could create.
- Restricted user, capabilities, mounts, and resources according to need.
- Tested the network mode in a production-equivalent environment.
- Documented the rationale for mode choice and permitted ports/communication paths.

## 14. Conclusion Principles

Host mode allows a container to share the host's network stack, removing one layer of network isolation and tying ports, loopback, routes, and firewalls directly to the host. It fits workloads with clear requirements for host networking, but demands managing port conflicts, bind addresses, and firewall policies just like host-native processes.

None mode retains a dedicated network namespace with only loopback, fitting tasks that require no external IP connectivity. It still permits processes inside the container to communicate over loopback and does not block granted Unix socket, volume, or IPC channels.

Choose the network mode based on actual communication flows, verify configuration on the target runtime, and evaluate namespaces, mounts, users, capabilities, and firewalls together. Bridge remains the standard choice for services needing container-to-container communication; host and none are specialized modes when networking requirements and isolation scope are clearly defined.
