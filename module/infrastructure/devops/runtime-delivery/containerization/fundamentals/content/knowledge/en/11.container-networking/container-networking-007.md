# A Container's Localhost Differs from the Host's Localhost and Other Containers

In the **Container Networking, DNS, and Service Publishing** chapter, a very common connectivity error is using the **localhost** address in the wrong place. An application inside a container calls localhost expecting to reach a service on the host machine; or container A calls localhost looking for a server running inside container B. Both fail because localhost always points to the loopback of the current network namespace.

With **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, understanding network boundaries properly helps package and operate applications alongside databases, caches, message brokers, and supporting services. Containers may share the same physical machine while still having separate network namespaces, interfaces, routes, and loopback addresses. For components to communicate, choose the right mechanism: publish ports for the host to access a container, use DNS/service names between containers, or use a special gateway address for a container to reach the host.

## 1. What Does Localhost Mean?

**localhost** is the local hostname, typically resolved to a loopback address. For IPv4, the standard loopback address is **127.0.0.1**; for IPv6 it is **::1**. Packets sent to loopback are processed within the operating system network stack that the process is using.

When a process running on the host machine calls:

~~~bash
curl http://localhost:8080
~~~

it connects to port 8080 on the host's loopback. If a process running inside a container invokes the same command, it connects to port 8080 on the container's loopback.

Two commands with identical text can go to two completely different network stacks.

### 1.1. Each Network Namespace Has Its Own Loopback

On Linux, a container is normally assigned a separate **network namespace**. This namespace provides an independent network view, including:

- Network interfaces.
- IP addresses assigned to interfaces.
- Routing tables.
- ARP or neighbor tables.
- Associated firewall rules and network stack.
- Loopback device and localhost address.

When a container starts, the runtime configures its network interface, typically connected to a bridge or another virtual network. Loopback inside the container remains that namespace's loopback.

You can picture it as:

~~~text
Host machine
+--------------------------------------------------+
| Host network namespace                           |
|                                                  |
|  localhost / 127.0.0.1                           |
|       |                                          |
|       +----> Service running directly on host    |
+--------------------------------------------------+

Container A
+--------------------------------------------------+
| Network namespace A                              |
|                                                  |
|  localhost / 127.0.0.1                           |
|       |                                          |
|       +----> Process inside container A          |
+--------------------------------------------------+

Container B
+--------------------------------------------------+
| Network namespace B                              |
|                                                  |
|  localhost / 127.0.0.1                           |
|       |                                          |
|       +----> Process inside container B          |
+--------------------------------------------------+
~~~

All three zones have separate loopbacks. Container A cannot use 127.0.0.1 to connect to the host or container B under default network configurations.

### 1.2. Localhost Is Not a Shared Name for the Machine Running Docker

Do not think of localhost as "the current computer" in a physical sense. It is the loopback address of the network namespace the process is using.

This explains why:

- A browser on the host can access localhost:8080.
- An application inside a container calls localhost:8080 and does not see the service on the host.
- Container A calls localhost:8080 and does not see the server in container B.
- Two containers can both access a service when using the appropriate container network IP or DNS name.

## 2. Distinguishing the Host's Localhost from a Container's Localhost

Suppose the host runs an API on port 9000 and a container runs a web server on port 8080.

| Sending process | Address called | Where it connects |
|---|---|---|
| Process on host | localhost:9000 | Port 9000 of the host |
| Process inside container | localhost:9000 | Port 9000 inside that container |
| Process inside container | 127.0.0.1:8080 | Port 8080 inside that same container |
| Browser on host | localhost:8080 | Port 8080 of the host; may forward into container if port is published |
| Container A | localhost:8080 | Port 8080 of container A, not container B |

If a host service listens only on 127.0.0.1:9000, a typical container cannot reach that service through the host gateway address. The service accepts only connections arriving on the host's loopback. For containers to reach it, configure the service to listen on an appropriate interface while controlling firewall rules and access scope.

## 3. Host Accesses a Container by Publishing Ports

The standard way for the host to reach a service inside a container is to **publish a port** when creating the container.

Example running Nginx and mapping host port 8080 to container port 80:

~~~bash
docker run -d \
  --name web-demo \
  -p 8080:80 \
  nginx:alpine
~~~

General syntax:

~~~text
-p HOST_PORT:CONTAINER_PORT
~~~

When accessing:

~~~bash
curl http://localhost:8080
~~~

the host connects to port 8080 on the host. Docker forwards the connection to port 80 of container web-demo.

Conceptual path:

~~~text
Browser / curl on host
          |
          v
localhost:8080 on host
          |
          v
Docker port publishing / forwarding
          |
          v
Container IP :80
          |
          v
Nginx inside container
~~~

The host does not directly use the container's loopback. Docker sets up forwarding rules or a network proxy component to route connections from the host port to the container's address and port.

### 3.1. Distinguishing EXPOSE and Port Publishing

The **EXPOSE** instruction in a Dockerfile documents the port the application expects to listen on:

~~~dockerfile
EXPOSE 8080
~~~

EXPOSE does not automatically open ports on the host. To allow the host to connect through a mapped port, use `-p` or `-P` when creating the container.

Example:

~~~bash
docker run -d --name api-demo -p 127.0.0.1:8080:8080 example/api:1.0
~~~

Here:

- 127.0.0.1 is the host address used to bind the published port.
- The first 8080 is the port on the host.
- The second 8080 is the port inside the container.

If access is only needed from the host, binding to the host's loopback is usually safer and clearer in intent:

~~~bash
docker run -d --name api-local -p 127.0.0.1:8080:8080 example/api:1.0
~~~

When using `-p 8080:8080` without specifying a host address, Docker usually publishes on all applicable host interfaces, which can make the service reachable from external networks depending on firewall and environment configuration. Check the required scope before publishing.

### 3.2. The Application Inside the Container Must Bind the Right Interface

Suppose an API inside a container listens on 127.0.0.1:8080. Docker has published host port 8080 to container port 8080, yet access can still fail.

The reason is that the application accepts only connections arriving on loopback inside the container. Connections forwarded by Docker arrive at the container's network IP, not 127.0.0.1 of the container namespace.

For services that must receive connections over the container network, they usually must bind to:

~~~text
0.0.0.0:8080
~~~

0.0.0.0 means listening on all applicable IPv4 interfaces within the current namespace. It does not mean "every machine everywhere"; firewalls, routes, port publishing, and network policies still determine who can connect.

For IPv6, the application may need to bind to an appropriate IPv6 address such as ::, depending on the system's dual-stack configuration.

## 4. A Container Accessing a Service on the Host

An application inside a container sometimes needs to call a service running directly on the host machine, for example:

- A containerized backend calling a mock API on the host.
- A container needing to reach a development proxy running on the host.
- A containerized tool needing a local debugging service.
- An application connecting to a database running outside Docker on the development machine.

You cannot use the container's localhost or 127.0.0.1 to reach the host. You must use an address the container can route to the host.

### 4.1. host.docker.internal

Docker Desktop provides a special name:

~~~text
host.docker.internal
~~~

This name resolves to an address suitable for a container to access services on the host. For instance, if the host runs an API on port 9000 and the API listens on a reachable interface:

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -qO- http://host.docker.internal:9000'
~~~

In this example, the process inside the container calls host.docker.internal, not localhost.

This name is supported in Docker Desktop on Windows and macOS. With Docker Engine on Linux, resolution capability may depend on configuration; you can declare the host gateway manually.

### 4.2. Linux: Mapping host-gateway

On Docker Engine Linux, you can add a mapping:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  sh -c 'wget -qO- http://host.docker.internal:9000'
~~~

The add-host option adds an entry to the container's hosts file. The value host-gateway is replaced by Docker with the appropriate host gateway address for the container network.

You can use the same approach in Compose:

~~~yaml
services:
  app:
    image: example/app:1.0
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

Check that your Docker Engine version supports host-gateway and verify the environment's network configuration. If the host has multiple bridges or custom routes, the chosen gateway address might not be the interface the service is listening on.

### 4.3. Host Services Must Listen on an Appropriate Address

Even when a container resolves host.docker.internal, connections still fail if the host application binds only to the host's loopback.

For example, if the host service listens only on:

~~~text
127.0.0.1:9000
~~~

the container connects to the host's gateway address, not the host's 127.0.0.1. Thus the service does not receive the connection.

To accept connections via a network interface, the service can bind to the appropriate host address or 0.0.0.0, while restricting firewalls and access permissions. On a development machine, open access only for the Docker network or necessary private networks; avoid accidentally exposing debug services to the LAN or Internet.

### 4.4. Check Firewalls and Network Policies

On Windows, Docker Desktop and the host firewall can affect connections from containers back to the host. Verify:

- Whether the host application is running and listening on the right port.
- Whether the bind address accepts connections from the required network interface.
- Whether host.docker.internal resolves inside the container.
- Whether the firewall allows traffic from the Docker/VM network.
- Whether a proxy or VPN alters routes or DNS.

Do not disable the entire firewall to test connectivity. Inspect specific rules and open the minimum required scope.

## 5. Container A Accessing Container B via DNS or Network Address

If two containers need to communicate, the standard approach is placing them on the same user-defined bridge network or the same Compose network.

Example creating a network and starting a web server:

~~~bash
docker network create app-net

docker run -d \
  --name web \
  --network app-net \
  nginx:alpine
~~~

Start a client container on the same network:

~~~bash
docker run --rm \
  --network app-net \
  busybox:1.36 \
  wget -qO- http://web:80
~~~

On a user-defined bridge network, Docker provides internal DNS so containers can resolve container names or network aliases. The client calls **web:80**, not localhost:80.

Path:

~~~text
Client container
     |
     | DNS query: web
     v
Docker embedded DNS
     |
     v
Web container IP on app-net
     |
     v
Nginx port 80
~~~

### 5.1. Using Service Names in Docker Compose

Compose usually creates a default network for services in a project. Services on the same network can reach each other using service names.

Example:

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    depends_on:
      - database

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: dev-password
~~~

The API uses hostname **database** to connect to PostgreSQL:

~~~text
database:5432
~~~

Do not use localhost:5432 because localhost inside the API container is the API container itself. Compose DNS lets the service name point to the database container's IP address on the shared network.

In production examples, passwords should be supplied through an appropriate secret mechanism rather than written directly in a Compose file committed to a repository.

### 5.2. Use Container Ports, Not Host Ports, Between Services

Suppose Compose declares:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "8080:8080"

  database:
    image: postgres:17
    ports:
      - "15432:5432"
~~~

The API connects to the database via:

~~~text
database:5432
~~~

not localhost:15432 or database:15432. Port 15432 is the host port published for clients outside Docker. Containers on the same network communicate directly on container port 5432.

If the host does not need to access the database, you can omit publishing the database port. Not publishing reduces the exposure surface from the host and external networks.

### 5.3. Network Aliases

A container can have an alias on a network:

~~~bash
docker run -d \
  --name catalog-db \
  --network app-net \
  --network-alias database \
  postgres:17
~~~

Other containers on app-net can use the alias **database** to find the service. Aliases are useful when the specific container name changes while the application needs a stable service name.

DNS can return multiple addresses when one name is attached to multiple endpoints. Client applications should implement appropriate connection handling, timeouts, and retries rather than assuming every resolution returns a single fixed IP.

## 6. Why Does Container A's Localhost Not Reach Container B?

Suppose container A runs an API on port 8080 and container B runs a database on port 5432.

If A calls:

~~~text
localhost:5432
~~~

the connection is sent to A's own loopback. If A has no server on port 5432, the connection will be refused or time out. The database in B never receives this packet.

For A to reach B, one of these mechanisms is required:

- Place A and B on the same user-defined network and use B's name or alias.
- Use B's IP address on a shared network, though service names are generally more stable and easier to manage.
- Design appropriate network/routing if the two containers belong to different networks.
- Intentionally share a network namespace in cases where a sidecar needs to share loopback.

Do not hard-code container IPs into application configuration because IPs can change when containers are recreated or networks reconfigured.

### 6.1. Containers Can Share a Network Namespace in Special Cases

Docker supports running a container using another container's network namespace:

~~~bash
docker run -d --name app-main nginx:alpine

docker run --rm \
  --network container:app-main \
  busybox:1.36 \
  sh -c 'wget -qO- http://127.0.0.1:80'
~~~

The second container shares a network namespace with app-main. In that case, both processes' localhost point to the same loopback because they genuinely share the same network namespace.

This pattern can be useful for sidecars such as proxies or monitoring agents that need to reach an application's loopback port. However, the two containers also share interfaces, IPs, and the network stack; they no longer have independent network boundaries.

Do not use this mode merely to avoid configuring DNS or ports. Consider lifecycle, access permissions, port conflicts, and desired isolation levels.

## 7. Host Network Mode and Important Differences to Note

Docker provides host network mode:

~~~bash
docker run --rm --network host nginx:alpine
~~~

On Linux Docker Engine, the container uses the host's network namespace rather than a separate standard network namespace. Thus, loopback inside the container is tied to the host's loopback and ports bind directly on the host network stack. `-p` is not used in the normal bridge manner because the container has no separate bridge network namespace for Docker to forward ports into.

Host network mode reduces network isolation and can cause port conflicts with host services or other containers.

Docker Desktop runs Linux containers inside a Linux VM/WSL2 environment and a networking layer managed by Docker Desktop. Host networking on Docker Desktop has version- and configuration-dependent support and limitations; its behavior should not be assumed identical to a direct Linux Engine installation. For typical development applications, port publishing and host.docker.internal are usually more predictable.

Do not confuse host network mode with port publishing. Port publishing keeps the container's network namespace separate and creates a forwarding path; host mode shares the host's network namespace as supported by the platform.

## 8. Docker Desktop on Windows and WSL 2

On Windows, Docker Desktop typically runs Linux containers inside a Linux environment managed by Docker Desktop, with WSL 2 integration depending on configuration. Windows processes, a user's WSL distro, and containers do not necessarily share the same network namespace.

Therefore, localhost must be interpreted according to where the process runs:

| Process | Where localhost points |
|---|---|
| Windows application | Windows loopback |
| Shell in WSL distro | Loopback of the WSL network namespace |
| Process inside Linux container | Container's loopback |
| Another container | That container's loopback, unless sharing a network namespace |

WSL 2 has its own networking mechanisms and localhost forwarding behavior depending on networking mode and configuration. Do not rely on a blanket assumption that Windows, WSL, and container localhosts are always the same endpoint.

When a container needs to call a Windows host service, prefer the **host.docker.internal** name provided by Docker Desktop. When the Windows host needs to call a container, publishing ports and accessing via Windows localhost is the standard pattern:

~~~bash
docker run -d --name web -p 127.0.0.1:8080:80 nginx:alpine
~~~

Then on the Windows host:

~~~powershell
curl http://localhost:8080
~~~

When a container needs to call another container, place them in the same Docker network or Compose project and use service names.

### 8.1. Services Running Inside a WSL Distro

If a service runs inside a WSL distro, containers may need to reach it via a network address routable from the Docker Desktop environment. Depending on WSL networking and Docker Desktop configuration, the path may differ from a service running directly on the Windows host.

When connections fail:

1. Identify whether the server process runs on Windows, a WSL distro, or a container.
2. Check the address and port the server is binding to.
3. From the actual client environment, check DNS and routes.
4. Check firewalls, VPNs, and network policies.
5. Use a hostname or gateway address supported for that exact environment.
6. Avoid using a fixed WSL IP address in long-term configuration because it can change after WSL restarts.

If the application can be containerized, placing services on the same Compose network generally makes addressing and dependencies easier to manage.

## 9. Binding Addresses: 127.0.0.1, 0.0.0.0, and Container Addresses

The bind address determines which interfaces accept connections to the server.

| Bind address | Meaning within network namespace |
|---|---|
| 127.0.0.1 | Accepts connections only via that namespace's IPv4 loopback |
| ::1 | Accepts connections only via IPv6 loopback |
| 0.0.0.0 | Accepts connections on all applicable IPv4 interfaces |
| Specific container IP | Accepts connections to that interface/address |
| :: | IPv6 wildcard bind; dual-stack behavior depends on OS configuration |

Example Node.js application:

~~~javascript
server.listen(8080, "127.0.0.1");
~~~

Only processes in the same network namespace can connect to that loopback.

To accept connections from other containers or from published ports:

~~~javascript
server.listen(8080, "0.0.0.0");
~~~

The application now listens on the container's IPv4 interfaces. Combine this with firewalls and network policies to control connection sources.

### 9.1. IPv4 and IPv6 Mismatches

Some systems resolve localhost to both ::1 and 127.0.0.1. If an application binds only IPv4 while the client tries IPv6 first, connections can fail even though the server is running.

When investigating, check both:

~~~bash
getent hosts localhost
ss -lnt
~~~

Not every image includes getent or ss. Use equivalent tools available in the environment. To test a specific IPv4 endpoint, try 127.0.0.1 instead of localhost; to test IPv6, use ::1 if the server binds IPv6.

## 10. Commands to Inspect Network Paths

When encountering localhost errors, identify where processes run before modifying configuration.

### 10.1. Inspect Containers and Port Mappings

~~~bash
docker ps
docker port web-demo
docker inspect --format '{{json .NetworkSettings.Networks}}' web-demo
~~~

These commands show whether the container is running, which ports are published, and which networks the container is connected to.

### 10.2. Inspect Listening Processes Inside a Container

~~~bash
docker exec web-demo sh -c 'cat /proc/net/tcp'
~~~

If the image includes ss:

~~~bash
docker exec web-demo ss -lnt
~~~

Verify whether the server binds to 127.0.0.1, 0.0.0.0, or a specific address. Minimal images may lack diagnostic utilities; avoid adding piles of debugging tools to production images just for temporary checks.

### 10.3. Check DNS and Container-to-Container Connectivity

~~~bash
docker network inspect app-net
~~~

You can run a temporary client container on the same network:

~~~bash
docker run --rm --network app-net busybox:1.36 nslookup web
docker run --rm --network app-net busybox:1.36 wget -qO- http://web:80
~~~

If DNS fails to resolve, verify both containers share the same user-defined network and that the service/container/alias name is correct.

### 10.4. Check Container-to-Host Connectivity

Inside the container:

~~~bash
docker run --rm alpine:3.20 sh -c 'getent hosts host.docker.internal'
~~~

If the image lacks getent, use nslookup or an appropriate DNS utility. Then test connecting to the right host port.

On the host, verify the service is listening:

~~~powershell
netstat -ano | findstr :9000
~~~

On a Linux host:

~~~bash
ss -lntp
~~~

Check the bind address, firewall, and routes. If the server binds only to loopback, containers will not be able to reach it via the gateway.

## 11. Comprehensive Example: API, Database, and Host Service

Suppose a development environment has three components:

- An API running in a container.
- PostgreSQL running in another container.
- A mock payment service running directly on the host on port 9000.

Network design:

~~~text
Windows host
+------------------------------------------------------+
| localhost:8080                                       |
|       |                                              |
|       +-- Published port --> API container:8080      |
|                                                      |
| Mock payment service:9000                            |
|       ^                                              |
|       | host.docker.internal:9000                    |
+-------|----------------------------------------------+
        |
        v
Docker network: dev-net
+-----------------------------+
| API container               |
| localhost = API container   |
| DB_HOST=database            |
| PAYMENT_URL=host.docker...  |
+-------------+---------------+
              |
              | database:5432
              v
+-----------------------------+
| PostgreSQL container        |
| localhost = DB container    |
| Port 5432                   |
+-----------------------------+
~~~

Illustrative Compose file:

~~~yaml
services:
  api:
    image: example/catalog-api:dev
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      DB_HOST: database
      DB_PORT: "5432"
      PAYMENT_URL: http://host.docker.internal:9000
    extra_hosts:
      - "host.docker.internal:host-gateway"
    depends_on:
      - database

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: dev-password
~~~

On Docker Desktop, host.docker.internal is typically already provided; extra_hosts with host-gateway is helpful for Docker Engine Linux. Adjust configuration for the actual platform.

The API uses:

- localhost:8080 to test the API itself from inside the API container.
- database:5432 to connect to PostgreSQL.
- host.docker.internal:9000 to call the mock payment service on the host.

A Windows browser uses localhost:8080 to call the published API. The database does not need a published port if only the API accesses it on the private network.

The mock payment service on the host must bind to an address reachable from the Docker network, and the firewall must permit that connection path. If it binds only to 127.0.0.1 on the host, host.docker.internal may resolve properly while the connection is still refused.

## 12. Security When Publishing Ports and Accessing the Host

Opening ports changes a service's exposure surface. Determine who actually needs to connect.

Key principles:

- Only publish ports when clients outside the container network need access.
- Bind to host 127.0.0.1 if only local access is required.
- Do not publish database, cache, or admin ports to external networks unnecessarily.
- Use firewalls to restrict source access.
- Do not treat host.docker.internal as an authentication mechanism; host services still need appropriate authentication and authorization.
- Do not bind every debug service to 0.0.0.0 without reviewing firewall rules.
- Use dedicated networks to limit which containers can communicate.
- Do not hard-code container IPs that change across lifecycles.
- Check both IPv4 and IPv6 when configuring binds and firewalls.

Port mapping only creates a network path. It does not protect applications from unauthorized access and does not replace identity controls.

## 13. Common Misconceptions

**Using localhost inside a container to call the host.** Localhost points to the container's network namespace. On Docker Desktop, use host.docker.internal for host connections.

**Container A calling localhost to reach container B.** Each container has its own loopback. Use service names or network aliases on a shared network.

**Thinking EXPOSE automatically publishes ports.** EXPOSE is image metadata. Use -p or -P to publish ports.

**Publishing a port yet the application remains unreachable.** The application may bind only to 127.0.0.1 inside the container. Check and bind to an appropriate interface such as 0.0.0.0 when needed.

**Using host ports between two containers.** Containers on the same network typically connect directly to service names and container ports, e.g., database:5432.

**Host service binding only to 127.0.0.1 while containers call the host gateway.** The host gateway is not the host's loopback. The service must listen on an interface containers can reach.

**Assuming Windows, WSL 2, and containers share localhost.** They can reside in different network namespaces and network layers. Identify server and client locations before choosing an address.

**Treating host network mode as equivalent to port publishing.** Host mode shares the network namespace according to platform support; port publishing forwards traffic into containers that retain separate namespaces.

**Hard-coding container IPs.** IPs can change when containers are recreated. Use DNS service names on user-defined networks or Compose.

## 14. Workflow for Troubleshooting Localhost Connectivity Errors

When a request fails to reach a service, proceed step by step:

1. **Identify the client:** Is the command run from the Windows host, WSL, container A, or container B?
2. **Identify the server:** Does the target service run on the host, a specific container, or a WSL environment?
3. **Identify the namespace:** Which network namespace does the client's localhost belong to?
4. **Check the bind address:** Is the server listening on loopback or a network interface?
5. **Choose the right address:** Host published port, host.docker.internal, or service name/container port.
6. **Check DNS and routes:** Does the name resolve and is there a route to the destination address?
7. **Check port and firewall:** Is the server listening on the right port, and does the firewall permit it?
8. **Check logs:** Determine whether the error is connection refused, timeout, DNS failure, or an application error.
9. **Re-verify after container recreation:** Ensure configuration uses stable service names rather than ephemeral IPs.

Distinguishing common errors:

| Error | Likely cause |
|---|---|
| Connection refused | Address is reachable, but no server is listening or a firewall actively rejects |
| Timeout | Routing, firewall, overloaded server, or packets receive no reply |
| Name resolution failure | DNS or hostname does not exist in the current network |
| HTTP 404/500 | TCP connection reached the application; issue lies in routing or application handling |
| Only host can access | Container port not properly published/routed or server bound to wrong interface |
| Only one container can access | Containers are not on the same network or DNS/aliases differ |

## 15. Hands-On Lab: Determining Whose Localhost It Is

This lab uses two containers and a host service to observe network boundaries. Requires a running Docker Engine or Docker Desktop.

### 15.1. Run a Server in a Container

~~~bash
docker run -d --name web-one -p 127.0.0.1:8080:80 nginx:alpine
~~~

On the host, access:

~~~bash
curl http://127.0.0.1:8080
~~~

The expected result is the response page from Nginx. This connects to the host loopback, which Docker then forwards to the container.

### 15.2. Call Localhost from Another Container

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -T 2 -qO- http://127.0.0.1:8080'
~~~

This command does not reach web-one. It calls the temporary container's own loopback and typically fails because there is no server on that port.

### 15.3. Create a Network and Use Service DNS

~~~bash
docker network create lab-net

docker run -d \
  --name web-two \
  --network lab-net \
  nginx:alpine

docker run --rm \
  --network lab-net \
  busybox:1.36 \
  wget -qO- http://web-two:80
~~~

The client reaches Nginx via the name web-two because both containers share the user-defined network.

### 15.4. Call a Host Service

Start an HTTP server on the host on port 9000, ensuring the server binds to an interface accessible from Docker. Then run:

~~~bash
docker run --rm alpine:3.20 sh -c 'wget -T 3 -qO- http://host.docker.internal:9000'
~~~

If using Docker Engine Linux and the name does not resolve yet:

~~~bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.20 \
  sh -c 'wget -T 3 -qO- http://host.docker.internal:9000'
~~~

Observe the difference between localhost and host.docker.internal.

### 15.5. Clean Up Test Resources

~~~bash
docker rm -f web-one web-two
docker network rm lab-net
~~~

## 16. Address Selection Checklist

- [ ] Identified whether the client process runs on the host, WSL, or a container.
- [ ] Identified where the server process resides.
- [ ] Not using a container's localhost to call a host service.
- [ ] Not using container A's localhost to call container B.
- [ ] Host accesses containers via published ports.
- [ ] Containers access the host via host.docker.internal or the appropriate gateway.
- [ ] Container-to-container calls use service names or network aliases.
- [ ] Services that need to communicate share the same user-defined network or Compose network.
- [ ] Server binds to an appropriate interface, not solely loopback when expecting external-namespace connections.
- [ ] Ports are chosen correctly: host port for host clients, container port for same-network clients.
- [ ] Firewalls and port publishing scope have been checked.
- [ ] Configuration does not rely on ephemeral container IPs.
- [ ] Behavior on Windows, WSL 2, and Docker Desktop has been verified separately if those layers are used.

## 17. Conclusion

Localhost always points to the loopback of the current network namespace. The host, each container, and the WSL environment can each have separate loopbacks, so the same 127.0.0.1 address does not necessarily lead to the same service. This is the root cause of many connectivity errors during containerized application development.

Select addresses based on client and server locations: the host reaches containers via port publishing; containers reach the host via host.docker.internal or an appropriate gateway; containers communicate with each other via service names on a shared network. Also check bind addresses, ports, DNS, routes, and firewalls. Mastering these boundaries helps teams design clear container networks, reduce misconfiguration, and limit the exposure surface in both development and deployment environments.
