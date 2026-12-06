# Accessing Host Services from a Container Across Environments

In the **Container Networking, DNS, and Service Publishing** chapter, an application inside a container sometimes needs to call a service running directly on the host machine—such as a development database, internal API, proxy, mock service, or observability tool. The **localhost** address inside a container does not automatically point to the host machine because containers normally have their own network namespaces.

With the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on identifying a host address reachable from inside a container on Linux Docker Engine, Docker Desktop, WSL2, and host networking mode, while distinguishing DNS, routing, bind addresses, and firewalls.

After this lesson, learners will be able to:

- Explain why localhost inside a container is not the host by default.
- Access host services via the bridge network gateway on Linux Docker Engine.
- Use host.docker.internal on Docker Desktop and configure the corresponding alias on Linux.
- Recognize differences when running Docker Engine inside WSL2.
- Explain the effects of --network host and its platform-specific limitations.
- Inspect listening addresses, DNS, routes, firewalls, and service ports.
- Diagnose connection refused, timeout, DNS failure, and HTTP errors.

## 1. Why Is Localhost in a Container Not the Host's Localhost?

In standard bridge networking, a container has its own network namespace. This namespace has its own network interfaces, IP addresses, routing table, and loopback.

Therefore:

- 127.0.0.1 inside a container is the container's own loopback.
- localhost inside a container normally resolves to the container's loopback.
- 127.0.0.1 on the host is the host's loopback.
- A container's gateway address is typically the host's address on the bridge network side.

~~~mermaid
flowchart LR
    subgraph HOST["Host machine"]
        HLO["127.0.0.1:8080"]
        HB["Host bridge address"]
        HS["Host service"]
        HLO --- HS
        HB --- HS
    end
    subgraph CONT["Container network namespace"]
        CLO["127.0.0.1:8080"]
        CIP["Container IP"]
        APP["Application"]
        APP --- CLO
        APP --- CIP
    end
    CIP --> HB
~~~

The diagram illustrates two independent loopbacks. For a container to call a host service over a bridge, the container must use an address routable to the host and the service must listen on that address. Using localhost:8080 inside the container calls back into the container itself, unless the container shares a network namespace with the host.

## 2. General Conditions for Accessing a Service on the Host

Before choosing environment-specific syntax, check four conditions:

1. **Destination address:** The container must know a name or IP it can route to.
2. **Bind address:** The host service must listen on an address capable of receiving connections from that network path.
3. **Port:** The application must listen on the right port and protocol, e.g., TCP 8080.
4. **Firewall/network policy:** The host and intermediate network layers must allow traffic from the container.

A service bound only to 127.0.0.1 normally receives connections only via the host's loopback. On Linux with bridge networking, packets from a container arrive at the host's bridge address, not the host loopback; therefore, a loopback-bound service will not receive that connection.

You can inspect on the host with:

~~~bash
ss -lntp
~~~

Or filter for a specific port:

~~~bash
ss -lntp | grep ':8080'
~~~

Examples of listening addresses:

| Bind address | Meaning |
|---|---|
| 127.0.0.1:8080 | Receives connections only via host loopback |
| 192.168.1.10:8080 | Receives connections via the interface holding that address |
| 0.0.0.0:8080 | Listens on all IPv4 interfaces |
| [::]:8080 | Listens on IPv6 wildcard; IPv4 mapping behavior depends on system |

Binding to 0.0.0.0 can cause a service to accept connections on more interfaces than intended. Whenever possible, bind to the required interface and restrict firewalls to the container's subnet or connection source.

## 3. Docker Engine on Linux with a Bridge Network

On Linux, Docker Engine typically creates bridge networks. For the default bridge, the host has an address on the bridge side, commonly 172.17.0.1, though this value should not be hard-coded because the subnet may have been changed or multiple networks may exist.

### Method 1: Use the Container's Gateway

Run a container and view its default route:

~~~bash
docker run --rm alpine:3.20 sh -c 'ip route'
~~~

If the image does not include ip, use a diagnostic image with iproute2 or inspect the network with the Docker CLI:

~~~bash
docker network inspect bridge
~~~

A route output typically looks like:

~~~text
default via 172.17.0.1 dev eth0
~~~

In this example, 172.17.0.1 is the gateway the container uses. On a Docker bridge network, this address usually belongs to the host-side bridge interface. You can use it as the destination address if the host service is listening on it.

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -qO- http://172.17.0.1:8080/health'
~~~

Replace the IP with the container's actual gateway and adjust the URL for the service. Do not treat 172.17.0.1 as a constant across every machine.

### Method 2: Use host.docker.internal on Linux

Docker Engine on Linux does not always create host.docker.internal automatically like Docker Desktop. You can add a mapping using the special value host-gateway:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/health
~~~

host-gateway instructs Docker to map that name to the host gateway address configured by the daemon. By default, this is usually the gateway address of the default bridge. The daemon can be configured with a different host gateway value.

With user-defined bridges or multiple networks, verify the actual path and address. Do not assume host-gateway always matches the gateway of every custom bridge.

### Configuration in Docker Compose

You can declare the host mapping in Compose:

~~~yaml
services:
  app:
    image: myapp:1.0
    extra_hosts:
      - "host.docker.internal:host-gateway"
    environment:
      HOST_API_URL: "http://host.docker.internal:8080"
~~~

extra_hosts adds a mapping entry to the container's /etc/hosts. The application uses hostname host.docker.internal in its URL without hard-coding a gateway IP in application config.

If an older Docker Engine or Compose version does not support host-gateway, upgrade or use the gateway IP determined from the network. Avoid writing a guessed IP into configuration files.

## 4. Docker Desktop on macOS and Windows

Docker Desktop runs Linux containers inside a Linux VM or backend managed by Desktop. A container's network namespace is not directly the macOS or Windows network namespace.

Docker Desktop provides a special hostname:

~~~text
host.docker.internal
~~~

From a container, use this hostname to access services running on the host machine:

~~~bash
docker run --rm curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/health
~~~

Normally, you do not need to look up a VM gateway IP or add `--add-host` when using Docker Desktop. This alias is provided by Desktop so containers can locate the host.

### macOS

On macOS, when Docker Desktop manages Linux containers, use hostname host.docker.internal from inside a container:

~~~bash
curl http://host.docker.internal:8080/health
~~~

The command above must run inside the container, such as via docker run or docker exec. Running `curl http://localhost:8080` directly in the macOS terminal tests from the host, not from inside the container.

If connection fails:

- Check whether the host service is running on the right port.
- Check whether the service binds to an address reachable from Docker Desktop.
- Check the macOS firewall and endpoint security software.
- Check whether the application requires TLS, authentication, or a different path.

### Windows

On Windows with Docker Desktop, containers can use:

~~~powershell
docker run --rm curlimages/curl:8.12.1 http://host.docker.internal:8080/health
~~~

If the service runs on the Windows host, inspect listeners with PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
~~~

Also check Windows Defender Firewall and endpoint security policies. A service bound only to loopback may not receive connections from Docker Desktop's networking backend in some configurations; in that case, configure the listener on a reachable interface and restrict firewall rules appropriately.

Do not treat Docker Desktop's internal gateway IP as a constant. Backend addresses can change across Desktop versions and configurations; the hostname host.docker.internal is a more stable interface for applications.

## 5. WSL2 Environments

WSL2 can appear in two different deployment styles:

1. Docker Desktop provides Docker Engine, while the user runs commands from a WSL terminal.
2. Docker Engine is installed and running directly inside a WSL Linux distribution.

These two setups have different network paths, so identify where the Docker daemon is running before choosing a host address.

### Using Docker Desktop from WSL2

When the Docker CLI in WSL connects to the Docker Desktop Engine, containers still run inside the environment managed by Docker Desktop. To call a service on the Windows host, typically use:

~~~bash
docker run --rm curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/health
~~~

This is the same approach as Docker Desktop on Windows. If the service runs inside the WSL distribution itself rather than Windows, determine the interface address reachable from the container and inspect the corresponding listener.

### Running Docker Engine Directly Inside WSL2

When the Docker daemon runs inside a WSL distribution, the immediate host is that WSL Linux environment. Containers can access WSL services through the bridge network gateway similarly to standard Linux Docker Engine.

If you want to reach a service running on the Windows host from a container managed by Docker Engine inside WSL, the path depends on WSL's networking mode:

- In NAT mode, the Windows host normally has a gateway address on the WSL side; determine the current address from WSL's configuration rather than using a fixed IP.
- In mirrored networking mode, reachability via localhost and other interfaces can differ from NAT; check the WSL version and active configuration.
- Windows Firewall may still block connections to the host service.

Do not assume localhost inside a container points to the Windows host just because Windows and WSL support localhost forwarding. Forwarding from Windows into a WSL service and connections initiated from a container to the Windows host are different traffic directions.

If using Docker Desktop, prefer the host.docker.internal alias. If running the daemon directly in WSL, determine the Windows host address exposed by the active WSL network mode and test from inside the container.

## 6. Host Networking Mode

Docker on Linux supports --network host, allowing a container to share the host's network namespace:

~~~bash
docker run --rm --network host myapp:1.0
~~~

In this mode:

- The container does not have a standard separate bridge network namespace.
- localhost inside the container is the host's loopback.
- Applications in the container bind ports directly in the host's network namespace.
- Other containers or processes can collide if they bind the same port.
- Port publishing such as -p has no meaning in the bridge-network sense.

Host networking can be useful for workloads that need the host's network stack, though it reduces network isolation. Evaluate listening ports, firewalls, and access privileges before using it.

### Host Networking on Docker Desktop

Host networking on Docker Desktop depends on version, configuration, and enabled features. Its behavior should not be assumed identical to Linux Docker Engine. For the typical need of calling a service on the host, host.docker.internal is usually a clearer choice requiring fewer architectural changes.

## 7. Host Services Must Bind to an Appropriate Address

A common mistake is the host application listening only on:

~~~text
127.0.0.1:8080
~~~

A bridge container sends packets to the host gateway address, e.g., 172.17.0.1:8080. The kernel does not deliver those packets to the host's loopback socket; thus connections are usually refused or time out.

You can configure the service to bind to the specific bridge address:

~~~text
172.17.0.1:8080
~~~

Or bind to all IPv4 interfaces:

~~~text
0.0.0.0:8080
~~~

Binding to the bridge IP restricts listening scope more tightly if the address is stable and fits the network setup. Binding 0.0.0.0 is easy to deploy but can expose the service on the LAN or other interfaces. When using it, restrict the firewall to allow only the necessary subnet or interface.

If an application framework has a host/interface option, configure it explicitly. For instance, a dev server may default to binding only localhost; change the bind address when expecting connections from containers.

## 8. Host Firewalls and Security Policies

Even when DNS and routing are right, a firewall can still block connections from containers.

On Linux, check:

- The host firewall, such as nftables, iptables, or firewalld.
- The bridge interface and the container source subnet.
- The INPUT policy for connections targeting a host address.
- Rules created by Docker and how they interact with the existing firewall.

Do not disable the entire firewall just to test. Identify the traffic source and allow only the required port from the appropriate bridge subnet or interface.

On Windows, check Windows Defender Firewall and endpoint security policies. On macOS, check the system firewall or network protection software. Docker Desktop uses its own networking backend, so the path may not appear as a direct bridge interface on the host.

A host service should only be opened to containers when genuinely needed. Do not bind databases or admin APIs to all interfaces simply to make a connection work. Use authentication, TLS, and firewall rules commensurate with service sensitivity.

## 9. Distinguishing Host Access from Accessing Another Container

Different names and addresses serve different targets:

| Target | Common access method |
|---|---|
| Container calls itself | localhost or 127.0.0.1 |
| Container calls host on Docker Desktop | host.docker.internal |
| Container calls host on Linux Engine | Routable host gateway, or alias host.docker.internal:host-gateway |
| Container calls another container on user-defined bridge | Container/service name or network alias |
| Host calls service inside container | Port publishing or appropriate network mechanism |

Do not use another container's IP or a Compose service name in place of the host gateway. Service names on a user-defined bridge are resolved by Docker DNS to the corresponding container, not to a service running directly on the host.

If the host application can be packaged as another container, placing both containers on the same user-defined bridge usually makes discovery clearer:

~~~yaml
services:
  api:
    image: my-api:1.0
  worker:
    image: my-worker:1.0
    environment:
      API_URL: "http://api:8080"
~~~

In this example, worker calls api via DNS service name. This is container-to-container communication; host.docker.internal is unnecessary.

## 10. Diagnosing Container-to-Host Connectivity

When connections fail, classify the error rather than randomly trying different addresses.

### Step 1: Verify Hostname Resolution

~~~bash
getent hosts host.docker.internal
~~~

If the image lacks getent, use a suitable DNS utility or inspect /etc/hosts:

~~~bash
cat /etc/hosts
~~~

If the hostname does not resolve, check the Docker Desktop alias or extra_hosts/--add-host on Linux Docker Engine.

### Step 2: Check Routes and Gateway

~~~bash
ip route
~~~

Identify the container's default gateway and interface. When using a custom bridge, inspect the network attached to the container rather than assuming the default bridge's gateway.

### Step 3: Check Whether the Port Is Open

~~~bash
nc -vz host.docker.internal 8080
~~~

If the image lacks nc, use curl -v, wget, or an appropriate diagnostic image.

### Step 4: Check the Listener on the Host

Linux:

~~~bash
ss -lntp | grep ':8080'
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
~~~

Verify the service listens on an address reachable by the container, not only on the host loopback.

### Step 5: Distinguish Error Types

| Result | Common cause | What to check |
|---|---|---|
| DNS lookup failure | Alias not configured or DNS fails to resolve | host.docker.internal, extra_hosts, /etc/hosts |
| Connection refused | Reached host, but no matching listener or wrong port | Bind address, port, service status |
| Timeout | Firewall, routing, or unresponsive service | Gateway, firewall, interface, network policy |
| HTTP 401/403 | Network connection succeeded, but authorization failed | Authentication, token, policy |
| HTTP 404 | Reached HTTP server, but path does not exist | URL path, virtual host, route |
| HTTP 5xx | Service received request, but failed processing | Application logs and host service dependencies |

Connection refused differs from timeout: refused indicates the target actively rejected the connection; timeout usually indicates packets or replies were dropped, lost, or the service did not answer within the wait window.

## 11. Hands-On: Calling a Host API from Linux Docker Engine

Suppose a Linux host runs an HTTP service on port 8080. The service needs to accept connections from the Docker bridge.

### Step 1: Start the Host Service

Example using Python to run a test HTTP server:

~~~bash
python3 -m http.server 8080 --bind 0.0.0.0
~~~

This command binds all IPv4 interfaces for demonstration. Use only in a controlled lab environment; in production, select a specific interface and restrict firewall rules.

### Step 2: Inspect the Listener

~~~bash
ss -lntp | grep ':8080'
~~~

### Step 3: Run a Container with a Host Alias

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  curlimages/curl:8.12.1 \
  http://host.docker.internal:8080/
~~~

The container calls the host service via the alias. There is no need to publish a port from the host service into the container; the container is initiating an outbound connection.

### Step 4: Contrast with Localhost

~~~bash
docker run --rm curlimages/curl:8.12.1 http://127.0.0.1:8080/
~~~

This command calls the container's loopback. If no service inside the container listens on port 8080, the connection fails even though the Python server on the host is running.

## 12. Hands-On: Docker Compose Configuration

A Compose application needs to call a development API running on the host:

~~~yaml
services:
  frontend:
    image: frontend:1.0
    extra_hosts:
      - "host.docker.internal:host-gateway"
    environment:
      BACKEND_URL: "http://host.docker.internal:8080"
~~~

On Docker Desktop, hostname host.docker.internal is usually already provided. On Linux Docker Engine, extra_hosts with host-gateway creates the mapping explicitly.

Start the service:

~~~bash
docker compose up -d
docker compose exec frontend sh
~~~

Inside the container, check the hostname and call the API:

~~~sh
getent hosts host.docker.internal
curl -v "$BACKEND_URL"
~~~

If the production image lacks a shell or curl, run checks from a temporary diagnostic container on the same network. Avoid installing debug tools into production images just for one-time verification.

## 13. Common Misconceptions

**"localhost inside a container is the host machine."** With bridge networking, localhost belongs to the container's network namespace. Only in an appropriate shared network namespace mode is localhost the host loopback.

**"host.docker.internal is always available on every Docker Engine."** Docker Desktop provides this alias. On Linux Docker Engine, `--add-host=host.docker.internal:host-gateway` or equivalent configuration is usually needed.

**"Knowing the gateway IP is enough to connect."** The host service must also listen on a reachable address and the firewall must permit traffic.

**"A service bound to 127.0.0.1 on the host can receive all connections from containers."** With bridge networks, packets arrive at the host bridge IP rather than host loopback. Loopback-only services usually do not receive bridge connections.

**"You need to publish the host service's port with -p."** The `-p` flag publishes a container's port to the host. A container calling a service already running on the host is an outbound connection; no `-p` publishing is needed for that.

**"host.docker.internal is the name of a containerized host service."** It is an alias to reach the host environment. Container/service names on a user-defined bridge are used to find other containers.

**"--network host is identical to bridge, just faster."** Host networking shares the host's network namespace and reduces isolation. Port publishing does not work in the usual bridge manner, and ports can conflict.

**"Windows and WSL2 always use the same gateway IP."** Addresses depend on Docker Desktop, WSL networking mode, and where the Docker daemon runs. Identify the exact environment before configuring.

## 14. Check Your Understanding

Explain or perform the following scenarios:

1. A container calls http://localhost:8080, while the service runs only on the Linux host. Why does the connection fail, and what should replace the address?
2. On Linux Docker Engine, use ip route to identify the container's gateway and explain that gateway's role.
3. Why does host.docker.internal work out of the box on Docker Desktop yet may fail to resolve on Linux Docker Engine?
4. A host service binds only 127.0.0.1:5432. Why can't a container on a bridge connect to the bridge gateway address on port 5432?
5. Docker Desktop runs on Windows, while an API application runs directly on the Windows host. Which hostname should the container use to call the API?
6. Docker Engine runs directly inside WSL2. Why is it necessary to distinguish a service inside the WSL distro from a service on the Windows host?
7. A connection returns Connection refused. What should you inspect before changing firewall rules?
8. When might --network host be suitable, and what network isolation risks must be considered?

## 15. Key Takeaways

- Bridge containers have separate network namespaces; localhost inside a container is not automatically the host's localhost.
- On Linux Docker Engine, use a routable host gateway or map host.docker.internal using host-gateway.
- On Docker Desktop macOS/Windows, host.docker.internal is the standard hostname for containers to reach the host.
- With WSL2, verify whether the Docker daemon runs in Docker Desktop or directly inside WSL, and whether the service resides on Windows or Linux.
- The host service must bind to an address reachable by containers; firewalls must allow the proper source and port.
- --network host shares the host's network namespace on Linux, reducing isolation and making bridge-style port publishing inapplicable.
- Distinguish DNS, routing, listener, firewall, and HTTP errors to diagnose the right layer of an issue.
- Containers calling the host is outbound traffic; -p is not needed to publish a service already running on the host.
