# Container Networking, DNS, and Service Publishing

## Distinguishing Application Ports, Container Ports, and Host Published Ports

When running applications in containers, a service may be referred to by multiple different port numbers. The **application port** is the port that the process inside the container actually opens to accept connections. The **container port** is the destination port within the container's network namespace that Docker's network configuration forwards traffic to; it normally matches the application port. The **host published port** is the port that Docker opens or maps on a host machine address so external clients can access the service.

These three concepts are related, though they do not have to use the same number. For example, an application listens on port `8080` inside the container; Docker publishes port `18080` on the host to container port `8080`. External clients connect to `host.example:18080`, while the application still receives connections on its own port `8080`.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. Properly distinguishing port types helps configure Dockerfiles, `docker run`, Compose, and firewalls accurately, while preventing situations where an application is running yet unreachable from the host or external networks.

### 1. Three Port Types in a Connection Flow

Suppose an HTTP application inside a container opens TCP port `8080`. The container joins a bridge network and has IP address `172.22.0.10`. Docker publishes host port `18080` to container port `8080`:

```bash
docker run -d \
  --name orders-api \
  -p 18080:8080 \
  my-company/orders-api:1.0
```

When a client calls `http://host-address:18080`, Docker forwards the connection to `172.22.0.10:8080`. The application process does not need to switch to port `18080`; it continues listening on `8080` inside the container's network namespace.

| Concept | Example | Where is it? | Who uses it? |
|---|---|---|---|
| Application port | TCP `8080` | Process socket inside container | The application and clients with a network path to the container |
| Container port | TCP `8080` | IP/interface in container's network namespace | Docker port mapping and containers on the same network |
| Host published port | TCP `18080` | Host IP address and published port | Clients accessing through the host, load balancers, or firewalls |

In simple setups, the application port and container port are normally identical. The host port can differ. If the application listens on `3000`, the container target is `3000`, and the host publishes `8088`, clients connect to host port `8088` and Docker forwards to container port `3000`.

```mermaid
flowchart LR
    U[Client\nHost-IP:18080] --> P[Host published port\nTCP 18080]
    P --> N[Docker forwarding / NAT]
    N --> C[Container IP\n172.22.0.10:8080]
    C --> A[Application socket\nTCP 8080]
```

### 2. Application Port: Where the Process Actually Listens

The application port is the port the application's server socket binds to and listens on. This value comes from application configuration, command-line arguments, environment variables, or framework defaults.

Example Node.js application:

```javascript
const http = require("node:http");

const port = Number(process.env.PORT || 3000);
const host = process.env.HOST || "0.0.0.0";

const server = http.createServer((req, res) => {
  res.writeHead(200, { "content-type": "text/plain" });
  res.end("orders api is ready\n");
});

server.listen(port, host, () => {
  console.log(`Listening on ${host}:${port}`);
});
```

In this example, the application opens port `3000` if no `PORT` variable is set. You can change the application port via runtime configuration:

```bash
docker run -d \
  --name orders-api \
  -e PORT=3000 \
  my-company/orders-api:1.0
```

Docker does not automatically alter the port an application opens simply because a Dockerfile has `EXPOSE` or a `docker run` command has `-p`. If the application is configured to listen on `3000`, the mapping must forward to container port `3000`. Publishing host port `8088:80` while the application listens only on `3000` will not make the application move to port `80`.

#### 2.1. The Bind Address Matters as Much as the Port

In addition to the port, an application binds to a specific IP address. This is a frequent source of confusion when containerizing applications.

| Bind address inside container | Typical meaning |
|---|---|
| `127.0.0.1` or `localhost` | Accepts connections only via loopback inside that network namespace |
| `0.0.0.0` | Accepts IPv4 connections on all interfaces of the container |
| A specific container IP | Accepts only on that interface/IP; requires the IP to exist and remain stable per config |
| `::` | IPv6 wildcard bind; accepting IPv4-mapped connections depends on socket options and OS |

If the application listens only on `127.0.0.1:8080` inside the container, a Docker port mapping to `container-IP:8080` usually cannot connect to that socket. Configure the server to listen on `0.0.0.0` or an appropriate container interface address. Binding `0.0.0.0` inside a container does not automatically expose the service to the Internet; external reachability still depends on networking and port publishing.

Example with Spring Boot:

```properties
server.port=${SERVER_PORT:8080}
server.address=0.0.0.0
```

With ASP.NET Core you can configure `ASPNETCORE_URLS=http://+:8080`; with Go, Node.js, or Python, select the corresponding bind host in code/config. Exact configuration syntax depends on the framework.

### 3. Container Port: Destination Port in the Network Namespace

A container has its own network namespace. Within that namespace, a process opens a socket on the container's IP address and port, such as `172.22.0.10:8080`. When Docker publishes a port, the container-side port in the mapping must match the port on which the application actually accepts connections.

The term "container port" is commonly used in the Docker CLI, Docker Compose, and management UIs to refer to the container's target port. It does not create a separate port layer independent of the application port, nor is it a physical port on the host. If the application listens on TCP `8080`, then `8080` is both the application socket port and the container target port Docker must forward to.

Containers on the same user-defined bridge can access each other directly via IP or DNS name without publishing ports to the host:

```bash
docker network create app-net

docker run -d \
  --name api \
  --network app-net \
  my-company/api:1.0

docker run --rm \
  --network app-net \
  curlimages/curl:latest \
  http://api:8080/health
```

In this example, the client container connects to `api:8080`. Adding `-p` is unnecessary just for containers on the same network to communicate. Docker DNS resolves the name `api` to its IP address on the user-defined network; the server still must listen on the right port, and firewalls/policies must allow the traffic.

### 4. Host Published Port: Entry Point from Outside

A host published port is the port Docker maps on a host IP address to a port inside the container. Common syntax:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
```

Examples:

```bash
# Host 8080 -> container 8080, TCP by default
docker run -d -p 8080:8080 my-api:1.0

# Host 18080 -> container 8080
docker run -d -p 18080:8080 my-api:1.0

# Bind only to host loopback
docker run -d -p 127.0.0.1:18080:8080 my-api:1.0

# Explicitly specify UDP
docker run -d -p 5353:5353/udp my-dns:1.0
```

In `18080:8080`, the left number is the host port; the right number is the container port. This order is critical. Writing `8080:18080` by mistake makes Docker forward to container port `18080`, even though the application may be listening on `8080`.

If `HOST_IP` is omitted, Docker typically publishes on applicable host addresses (usually IPv4 wildcard and potentially IPv6 depending on configuration). That can make the service reachable from external networks if firewalls and routing permit. When access is needed only from the host itself, bind to `127.0.0.1` to restrict scope.

### 5. Port Publishing Is Network Forwarding, Not Changing the Application Port

With a bridge network, Docker sets up forwarding/NAT mechanisms or a proxy to pass traffic from the host endpoint to the container IP and port. For IPv4, rules usually involve DNAT; return traffic is handled by conntrack so that from the client's perspective the connection remains associated with the called host endpoint.

Example connection flow:

1. Client opens a connection to `192.0.2.10:18080` (host IP and published port).
2. Host receives the packet and Docker networking applies forwarding rules.
3. Destination is translated to `172.22.0.10:8080` (container IP and target port).
4. The application socket listening on container port `8080` accepts the connection.
5. Return packets travel back through conntrack and the host's network path.

Docker does not need to change the application's `server.port` configuration in this flow. If you want the application to switch from `8080` to `9090`, change the application configuration and update the container target port in the mapping accordingly.

### 6. `EXPOSE` Is Not the Same as `-p`

The `EXPOSE` instruction in a Dockerfile describes the port an application expects to listen on. It is stored as image metadata and helps readers understand how to use the image. `EXPOSE` does not automatically open ports on the host and does not create port forwarding.

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

# Metadata indicating the application uses TCP 8080
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

To access from the host, publishing is still required:

```bash
docker run -d \
  --name java-api \
  -p 18080:8080 \
  java-api:1.0
```

`EXPOSE 8080` does not guarantee the application actually listens on `8080`. If the code binds `9090` instead, metadata and actual behavior diverge; align the Dockerfile or application configuration.

You can inspect an image's port metadata:

```bash
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  java-api:1.0
```

### 7. `-p`, `-P`, and Random Port Mapping

`-p` or `--publish` declares an explicit mapping. `-P` or `--publish-all` tells Docker to publish all ports declared via `EXPOSE` onto automatically assigned host ports.

```bash
# Publish host 18080 -> container 8080
docker run -d -p 18080:8080 java-api:1.0

# Publish EXPOSEd ports using dynamic host ports
docker run -d -P java-api:1.0
```

When using `-P`, host ports are usually allocated from an ephemeral port range managed by Docker/the host. Do not assume it will always be a fixed number. View actual mappings:

```bash
docker port java-api
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

`-P` relies solely on `EXPOSE` metadata; if the Dockerfile declares no ports, there are no ports to publish automatically. When stable endpoints are needed for clients or load balancers, prefer `-p` with planned host ports or an explicitly configured reverse proxy/load balancer.

### 8. TCP and UDP Are Two Separate Mappings

Ports are always paired with a transport protocol. TCP port `8080` and UDP port `8080` are two distinct endpoints. Docker defaults to TCP when protocol is omitted in `-p`.

Example when an application needs both TCP and UDP port `9000`:

```bash
docker run -d \
  --name media-service \
  -p 9000:9000/tcp \
  -p 9000:9000/udp \
  media-service:1.0
```

A single host port/protocol/address mapping cannot be claimed by two containers simultaneously on the same host address and protocol if they conflict. However, TCP `9000` and UDP `9000` can coexist because they are different protocols. Similarly, the same port can be bound on two different host IPs if supported by the OS and Docker mapping.

Some applications use multiple ports or port ranges (such as control and data channels). Publish the right protocol and the entire required range while controlling firewall rules. Do not open wide port ranges carelessly, as doing so widens the exposure surface.

### 9. Host Port Does Not Have to Equal Container Port

A common reason to use two different numbers is to avoid port conflicts on the host while keeping the application port consistent inside the image.

| Application listens | Container target | Host published | Client connects to |
|---:|---:|---:|---|
| `8080` | `8080` | `8080` | `host:8080` |
| `8080` | `8080` | `18080` | `host:18080` |
| `3000` | `3000` | `8088` | `host:8088` |
| `5432` | `5432` | Not published | Same-network containers call `db:5432` |
| `9090` | `9090` | `127.0.0.1:19090` | Local host only calls `127.0.0.1:19090` |

In multi-container environments on one host, each container has its own network namespace and can therefore listen on port `8080`. Host published ports belong to the host address scope; two containers cannot both claim the same `0.0.0.0:8080/tcp` mapping on the same host in standard configurations. Choose distinct host ports or place a reverse proxy in front to route by hostname/path.

### 10. Port Configuration in Docker Compose

Compose has two fields that are frequently confused:

- `expose`: Declares container ports for internal communication and metadata; does not publish ports to the host.
- `ports`: Creates port mappings from the host to the container.

Example:

```yaml
services:
  api:
    image: my-company/api:1.0
    expose:
      - "8080"

  web:
    image: my-company/web:1.0
    ports:
      - "18080:8080"
```

In this example, service `api` declares `expose` to document its internal port without creating a host published port. Service `web` publishes host port `18080` to container port `8080`.

Compose short syntax can include host IP, host port, container port, and protocol:

```yaml
services:
  api:
    image: my-company/api:1.0
    ports:
      - "127.0.0.1:18080:8080/tcp"
      - "5353:5353/udp"
```

Quote values as strings in YAML so the parser does not misinterpret colons as other data types. You can use long syntax to make each field explicit:

```yaml
services:
  api:
    image: my-company/api:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
        app_protocol: http
```

`target` is the container port; `published` is the host port; `host_ip` restricts the host bind address; `protocol` specifies TCP/UDP. `app_protocol` is metadata depending on Compose version and does not change the port the application listens on.

### 11. Reverse Proxies and Load Balancers

In multi-service deployments, it is not necessary to publish every container port directly to the host. You can publish only the HTTP/HTTPS port of a reverse proxy or load balancer while backends communicate internally on a user-defined bridge.

```mermaid
flowchart TD
    U[Browser / Client\nHost:443] --> RP[Reverse proxy container\ncontainer:443]
    RP --> A[API container\napi:8080]
    RP --> W[Web container\nweb:3000]
    A --> DB[Database container\ndb:5432]
```

Compose example:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "443:443"
    networks:
      - frontend
      - backend

  api:
    image: my-company/api:1.0
    expose:
      - "8080"
    networks:
      - backend

  db:
    image: postgres:16
    expose:
      - "5432"
    networks:
      - backend

networks:
  frontend: {}
  backend: {}
```

External clients only connect to host port `443`. The reverse proxy forwards requests to `api:8080` or the corresponding backend. The database does not need a published port if only the API on the same backend network needs access. This reduces the number of open host ports and centralizes entry-point control.

### 12. Binding a Host IP and Access Scope

Published ports can bind to a specific host IP:

```bash
# Accessible only from the host itself
docker run -d -p 127.0.0.1:8080:80 nginx:alpine

# Bind to a specific LAN address
docker run -d -p 192.0.2.10:8080:80 nginx:alpine

# Omit host IP: typically binds wildcard by default
docker run -d -p 8080:80 nginx:alpine
```

Binding `127.0.0.1` suits services accessed only by a reverse proxy running on the host. Binding a specific LAN address helps restrict interfaces, though firewalls and routing must still be right. Never conclude a service is public or private solely from "the port is published"; check bind addresses, host firewalls, cloud security groups, and network paths.

For IPv6, Docker may publish on an IPv6 address or IPv6 wildcard depending on daemon and network configuration. Verify actual mappings using `docker port`, `ss -lntup`, IPv6 firewalls, and testing from the appropriate source network.

### 13. Host Network Mode Is a Different Case

When using `--network host` on Linux, the container shares the host's network namespace rather than having a standard separate bridge network. Applications bind ports directly inside the host's network namespace; thus `-p`/`--publish` has no meaning as a bridge mapping and Docker warns or ignores port publishing depending on version.

```bash
docker run --network host my-api:1.0
```

If the application listens on `8080`, it directly occupies host port `8080`. There is no forwarding step from a different host port to a container port like `18080:8080`. This also means port collisions with other host processes occur directly.

Host networking alters network isolation boundaries and reachability; use it only for specific reasons. On Docker Desktop, host networking behavior depends on version and platform and does not necessarily match native Linux Engine.

### 14. Reading Port Mappings and Verifying Configuration

Common commands:

```bash
# View port mappings of a container
docker port orders-api

# View the PORTS column in container list
docker ps --format 'table {{.Names}}\t{{.Ports}}'

# View image port metadata
docker image inspect --format '{{json .Config.ExposedPorts}}' my-api:1.0

# View container port binding config
docker inspect --format '{{json .HostConfig.PortBindings}}' orders-api

# View container addresses and ports in network settings
docker inspect --format '{{json .NetworkSettings.Ports}}' orders-api
```

On a Linux host, you can use `ss` to view listening sockets:

```bash
sudo ss -lntup
```

However, not every Docker port-publishing mechanism creates a visible listener socket in `ss`; some paths are implemented via firewall/NAT rules. Therefore, combine `docker port`, `docker inspect`, firewall rules, and actual connectivity tests.

Inside the container, inspect application sockets:

```bash
docker exec orders-api sh -c 'ss -lntp || netstat -lntp'
```

Minimal images may not contain `ss` or `netstat`. In that case, use temporary diagnostic utilities or the application's health endpoint.

### 15. Diagnosing Unreachable Published Ports

If clients cannot reach the service, check in order:

1. **Is the application running?** Check processes, logs, and container status.
2. **Which port does the application listen on?** Confirm `server.port`, `PORT` variable, or corresponding config.
3. **Which address does the application bind to?** If bound only to `127.0.0.1` inside the container, port mappings to the container IP may fail.
4. **Is the container target port right?** Check the right-hand side of `-p HOST:CONTAINER`.
5. **Does the host mapping exist?** Use `docker port` and `docker inspect`.
6. **Is the host bind IP right?** Check whether the mapping binds only to loopback or another interface.
7. **Do firewalls/routing allow it?** Check host firewalls, cloud security groups, routers, and NAT.
8. **Is the protocol right?** A TCP mapping does not serve UDP and vice versa.
9. **Is there a host port conflict?** Check whether another container or host process already holds the port.

Supporting commands:

```bash
docker ps -a
docker logs --tail 100 orders-api
docker port orders-api
docker inspect orders-api
docker exec orders-api ip addr
docker exec orders-api ip route
sudo ss -lntup
```

Test connections from multiple locations to isolate the issue:

```bash
# From the host itself
curl -v http://127.0.0.1:18080/health

# From a container on the same network (using service name and container port)
docker run --rm --network app-net curlimages/curl:latest \
  -v http://orders-api:8080/health

# From another client machine: use host IP and host published port
curl -v http://192.0.2.10:18080/health
```

If internal access to `orders-api:8080` succeeds while `host:18080` fails, the problem usually lies in port publishing, host binding, firewall rules, or external network paths. If internal access also fails, inspect the application, container port, network membership, and DNS first.

### 16. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Container running, host cannot reach it | Port not published or wrong host port published | Check `docker port`, `ports`, and `-p` |
| Connection to host port refused | App not listening or wrong container target port | Verify socket inside container and container-port side of mapping |
| Published `18080:8080` but app listens on `3000` | Container port mismatches application port | Change mapping to `18080:3000` or configure app to listen on `8080` |
| App listens only on `127.0.0.1` | Socket accepts only loopback inside container | Bind `0.0.0.0` or appropriate interface |
| `EXPOSE` set, host cannot reach it | EXPOSE is metadata only | Use `-p`/Compose `ports` to publish |
| Two containers cannot use same host port | Conflict on host IP/port/protocol | Pick distinct host ports or use a reverse proxy |
| `-P` returns unexpected port | Docker dynamically assigns host port for EXPOSE | Use `docker port` to view actual port |
| TCP works, UDP fails | Only TCP published | Declare `/udp` separately and check UDP listener |
| Only host can access | Port bound to loopback or firewall blocks external traffic | Check host IP binding and firewall |
| Host network mode ignores `-p` | Container shares host network namespace | Configure app to bind host port directly; do not expect NAT mapping |

### 17. Safe Port-Publishing Principles

- Identify the exact port and protocol the application actually listens on.
- Configure the application to bind to an interface capable of receiving traffic from the intended network path.
- Match the container target port to the application port.
- Publish host ports only when clients outside the container network need access.
- Bind to `127.0.0.1` if the service is intended only for the host or a local reverse proxy.
- Do not treat `EXPOSE` or Compose `expose` as opening a host port.
- Avoid publishing database, cache, or admin ports on all interfaces unless necessary.
- Manage TCP/UDP separately and avoid host port conflicts.
- Combine firewalls, security groups, reverse proxies, and authentication to restrict access.
- Verify actual mappings with `docker port`, `docker inspect`, and connection tests from the right client locations.

The application port is where the process actually listens; the container port is the target inside the network namespace to which Docker forwards traffic; the published port is the entry point on the host for external clients. When all three values are configured deliberately, operators can keep internal ports stable, choose appropriate host ports, restrict bind addresses, and clearly diagnose faults across the application, Docker network, and firewall.
