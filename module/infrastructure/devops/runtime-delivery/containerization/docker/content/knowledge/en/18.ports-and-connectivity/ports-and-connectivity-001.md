# Distinguishing Application Port, Container Port, and Host Port

## 1. The Problem: The Application Is Running but Unreachable

An HTTP application running in Docker may report "Listening on port 8080" and the container may show `running`, yet accessing `http://localhost:18080` from the development machine fails. In another project, two containers can call each other using `http://api:8080`, while accessing that port from the host does not work. Or a Dockerfile has `EXPOSE 8080`, yet external connections still fail.

To solve this properly, you must distinguish **three perspectives on ports**:

1. **Application port:** the TCP/UDP port that the actual process opens to receive connections/packets, along with its **bind address** and protocol; for example, an HTTP server listening on `0.0.0.0:8080/tcp`.
2. **Container port:** the port seen from the **container's network namespace**, where packets are delivered. In the typical model of a single application running directly in a container, this number is usually **the same as the application port**; Docker does not automatically create a third port layer with an independent number.
3. **Host port:** the port on the host running Docker Engine that Docker can **publish** to forward traffic to the container port; for example, `127.0.0.1:18080/tcp` on the host is mapped to `8080/tcp` inside the container.

This lesson belongs to the **Ports and Connectivity** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. Across the module covering Docker Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, Compose, build optimization, supply chain security, and operations, understanding traffic paths is foundational for deploying services, limiting the attack surface, and troubleshooting connectivity issues.

After this lesson, you will be able to:

- Explain the relationship between the **listening application**, **port inside the container**, **port on the host**, and **TCP/UDP protocols**.
- Distinguish `0.0.0.0`, `127.0.0.1`, container IP addresses, and host IP addresses.
- Read `docker run -p`/`--publish`, `-P`/`--publish-all`, Dockerfile `EXPOSE`, and Compose `ports`/`expose` syntax.
- Determine why container-to-container communication usually **does not require publishing ports**.
- Recognize the differences among bridge, host, none, and overlay/Swarm networks when considering port access.
- Inspect using `docker ps`, `docker port`, `docker inspect`, `docker network inspect`, and test HTTP from the right location.
- Practice valid/invalid port mapping scenarios without affecting containers outside the lab scope.
- Isolate connection refused, timeout, wrong port, host port conflict errors, and risks of exposing services externally.

## 2. The Three-Layer Model: Application, Container, and Host Ports

### 2.1 Running Example

Suppose an API inside a container named `api-demo` listens on `0.0.0.0:8080/tcp`. When creating the container, we use:

```bash
docker run -d \
  --name api-demo \
  -p 127.0.0.1:18080:8080/tcp \
  example-api:demo
```

`example-api:demo` is a hypothetical image; you cannot run this command verbatim unless you have built the image. The hands-on lab later in this lesson will build a real image for an equivalent example.

Breakdown:

| Component | Value | Meaning |
| --- | --- | --- |
| Application process | `0.0.0.0:8080/tcp` | HTTP server binds to appropriate IPv4 addresses **in the container namespace** |
| Container port | `8080/tcp` | Target of the Docker mapping; a process must be listening to serve requests |
| Published host address | `127.0.0.1` | Bind address on the Docker host, intended to accept connections only via host loopback in supported environments |
| Host port | `18080/tcp` | Port on the host that clients use to reach the API |
| Docker mapping | `127.0.0.1:18080 → container:8080/tcp` | Traffic forwarding rule configured by Docker Engine |

```mermaid
flowchart LR
    CLIENT["HTTP client on Docker host"] -->|"127.0.0.1:18080/TCP"| HP["Host published port :18080"]
    HP -->|"Docker forwarding / NAT per environment"| CP["Container endpoint :8080"]
    CP -->|"Application listening"| APP["HTTP server :8080"]
    OTHER["Other container on same network"] -->|"api-demo:8080 directly"| CP
```

**Very important point:** the two blocks "container endpoint :8080" and "HTTP server :8080" above represent **two perspectives on the same port** in the common case. Docker does not create an internal proxy process on a different application port just because a port is published. The `-p` mapping primarily forwards traffic from the host to the container's target address/port.

### 2.2 Port Numbers Can Be the Same or Different

You can publish `8080:8080` or `18080:8080`:

```text
Client -> Docker host :8080  -> container :8080 -> app :8080
Client -> Docker host :18080 -> container :8080 -> app :8080
```

Both configurations are valid if the **container port is 8080** and the application listens/receives traffic on that port. There is no requirement for the host port to match the container port.

However:

```text
Client -> host :18080 -> container :8080 -> app only listens on :9090
                                                   ^
                                            No listener on :8080
```

The mapping does not automatically change the application configuration from `9090` to `8080`. If the application actually listens on `9090`, the appropriate mapping would be `-p 18080:9090`, or the application configuration must be modified to listen on `8080`.

### 2.3 A Container Can Have Multiple Ports

An application can open:

- HTTP API `8080/tcp`.
- Metrics `9090/tcp`.
- A data protocol `5353/udp` or another UDP port.
- An internal administrative listener bound only to the container loopback.

You are not required to publish all of them. Only publish interfaces that need to be accessed by users outside the container network; administrative, database, or metrics listeners usually need to be restricted using separate networks, gateways, authentication, and policies.

Nor is it required that each container have only one process/port: Docker does not enforce such a rule. However, a container with too many responsibilities becomes difficult to monitor, authorize, and operate; service separation should be based on application architecture.

## 3. The Bind Address Matters Just as Much as the Port Number

### 3.1 Three Easily Confused Cases

| Address the app binds inside the container | Meaning for a standard bridge container | Access from another container / publish |
| --- | --- | --- |
| `127.0.0.1:8080` | Listens only on **the container's** loopback | Connections to the container's network IP on port 8080 are normally not received by the app |
| `0.0.0.0:8080` | Listens on the IPv4 addresses of the container namespace | Can receive traffic sent to container IP:8080 if network/policies allow |
| `172.x.x.x:8080` (specific container IP) | Binds only to that interface/IP | Receives only via the corresponding address; IP can change after recreate |

There is no fixed `172.x.x.x` address for every Docker network. The actual IP depends on IPAM, Docker Engine, the network driver, and when the container is created.

**Common error example:** a Node/Python/Java application only binds `127.0.0.1` inside the container. Running `docker exec` into the container and calling `http://127.0.0.1:8080` succeeds, yet a client from the host via `-p 18080:8080` fails. The reason is that the forwarding path points to the **container's network address**, not the loopback inside the container.

### 3.2 Does `0.0.0.0` Automatically Open the Port to the Internet?

No. `0.0.0.0` is the **bind address of the process in its current namespace**, not a Docker port publish command. In a typical user-defined bridge, if you do not use `-p`, external clients on the host normally cannot reach the container via a host port just because the application binds `0.0.0.0`.

However, "not published" should not be treated as an absolute isolation guarantee: networks with direct routing to the container subnet, special gateway configurations, networks such as macvlan/ipvlan, or host networking can provide other access paths. Always evaluate according to the actual topology and firewall.

### 3.3 Host Binding Is Also a Separate Decision

In the publish syntax:

```bash
-p 127.0.0.1:18080:8080/tcp
```

`127.0.0.1` is the **host IP**, not the address the server inside the container must bind to. The application can bind `0.0.0.0:8080` inside the container while Docker publishes that port only on the host's loopback.

If no host IP is specified:

```bash
-p 18080:8080/tcp
```

Docker usually publishes on host addresses according to network and Engine configuration, which can make the service reachable from outside the host. Check the output of `docker port`/`docker ps`, the firewall, and daemon/driver settings instead of assuming it can only be called via `localhost`.

**Security:** restricting to loopback reduces the access scope in many environments, but it does not replace a firewall. Some Engine versions/configurations have different routing, IPv6, or forwarding behaviors; keep updated and verify from another machine for sensitive services.

### 3.4 IPv4 and IPv6 Must Not Be Equated

`0.0.0.0` is IPv4 notation; IPv6 uses addresses like `::` and `::1`. A server listening on IPv4 does not prove it also accepts IPv6. Published ports may appear on IPv4, IPv6, or both depending on Docker configuration, bind address, and network support.

When debugging:

- Check whether the client is connecting over IPv4 or IPv6.
- Check whether the application has an IPv6 listener and whether Docker/network has IPv6 enabled.
- Avoid concluding a port is "open" just because `curl localhost` succeeds on one address family.
- With Compose, use the long `ports` syntax when you need to explicitly declare the host IP/protocol.

## 4. Dockerfile `EXPOSE` Is Metadata, Not a Publish Command

Example:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py ./
EXPOSE 8080/tcp
CMD ["python", "/app/app.py"]
```

`EXPOSE 8080/tcp` records in the **image configuration** that the application is intended to use TCP port 8080. It **does not**:

- Start a server listening on 8080.
- Modify `app.py` to change the port.
- Assign a public IP to the container.
- Automatically create a host port 8080 rule.
- Open a firewall or grant Internet access.
- Guarantee the application is healthy or returning HTTP 200.

Comparison table:

| Item | Who configures it? | Creates a listener? | Publishes a host port? |
| --- | --- | --- | --- |
| App config / code (e.g., `PORT=8080`) | Application or runtime environment | **Yes**, if the app binds successfully | No |
| `EXPOSE 8080/tcp` in Dockerfile | Image builder | No | No |
| `docker run -p 18080:8080` | Container creator / Docker Engine | Does not create a listener in the app | **Yes**, for supported network modes |
| Compose `ports:` | Deployment specification | No | **Yes**, per Engine/driver/mode |
| Compose `expose:` | Service specification | No | No |
| `docker run -P` | Container creator / Engine | No | Publishes exposed ports per configuration with chosen host ports |

You can publish a port **not declared with `EXPOSE`**:

```bash
docker run -p 18080:8080 image-khong-expose-port
```

If the application actually listens on `8080`, the mapping can still work. Conversely, an image with `EXPOSE 8080` whose app only listens on `9090` will not be "fixed" by metadata.

### 4.1 How Does `EXPOSE` Support `-P`?

`docker run -P` (or `--publish-all`) tells Docker to publish **the ports declared by the image with `EXPOSE`**, typically picking host ports automatically. For an image with no exposed ports, `-P` does not guess every port an application might open.

Example:

```dockerfile
EXPOSE 8080/tcp
EXPOSE 5353/udp
```

When using `-P`, Docker can publish both protocols with appropriate **separate host ports**. To find the actual host port numbers, use `docker port <container>`; do not infer them from the Dockerfile.

## 5. Port Publishing Syntax in Docker CLI

### 5.1 Reading from Right to Left

Common syntax:

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
```

Square brackets indicate optional parts in the syntax description, **not** literal characters to type. The default protocol is TCP when omitted.

Examples:

| Syntax | Primary effect |
| --- | --- |
| `-p 18080:8080` | Host port 18080 forwards to TCP port 8080 in container, default host IP |
| `-p 127.0.0.1:18080:8080` | Restricts host binding to IPv4 loopback in supported environments |
| `-p 192.0.2.10:18080:8080` | Binds a specific host IP **if the IP actually exists on the host**; this address is a documentation example |
| `-p 18080:8080/tcp` | Explicitly specifies TCP |
| `-p 18080:8080/udp` | Maps UDP, **does not automatically map TCP** |
| `-p 8080` | Lets Docker choose a host port and publish container port 8080, depending on configuration |
| `-P` | Publishes all `EXPOSE` ports of the image with Docker-selected host ports |

Do not use an example address like `192.0.2.10` in a real deployment if the host does not have that IP. For an IPv6 host IP, quoting/bracket syntax and binding support depend on the CLI/Engine; consult the help output of your version when precision is needed.

### 5.2 TCP and UDP Share Numbers but Are Two Different Streams

Suppose an application accepts both TCP and UDP on port number 5353. These are two independent sockets/protocols. If you need to publish both:

```bash
docker run -d \
  -p 127.0.0.1:15353:5353/tcp \
  -p 127.0.0.1:15353:5353/udp \
  example-dual-protocol:demo
```

This command only illustrates syntax: the image must exist and the app must actually listen on both TCP and UDP. Using port 15353 on the host for both protocols can be valid because TCP and UDP have separate port spaces, though conflicts must still be checked per protocol.

HTTP/1.1 typically runs over TCP; HTTP/3 typically uses QUIC over UDP, so do not conclude an HTTP/3 service works merely because a TCP port with the same number is published.

### 5.3 Can One Container Port Be Published to Multiple Host Endpoints?

In some configurations, multiple different mappings to the same container port are possible—such as for multiple host addresses/ports—when Docker and the host allow it. However, that does not mean every host port is reachable: firewalls, IP bindings, and network routes can still restrict access.

You do not need to create multiple host ports for **two containers on the same user-defined bridge** to communicate. They should use network DNS and the target port inside the network rather than looping through host published ports without reason.

### 5.4 Auto-Assigned Ports by Docker

A safe example for experimenting that avoids claiming fixed ports:

```bash
docker run -d --name auto-port-example -p 8080 example-api:demo
docker port auto-port-example
```

This command only works if `example-api:demo` exists and has an app on port 8080. `docker port` reads the host port assigned by Docker. That port can change across container recreations, making it unsuitable for hardcoding into bookmarks or production callback URLs.

With `-P`, the set of published ports depends on `EXPOSE`, whereas `-p 8080` can choose to publish port 8080 even if the image lacks `EXPOSE` metadata.

## 6. Names and Addresses: Where Should You Connect From?

### 6.1 Origin Matrix

Suppose a container `api` is connected to user-defined bridge `app-net`, the app listens on `0.0.0.0:8080`, and the mapping is `127.0.0.1:18080:8080/tcp`:

| Client origin | Address to call | Why |
| --- | --- | --- |
| Process inside container `api` itself | `127.0.0.1:8080` | Container's own loopback and listener port |
| Container `worker` on the same user-defined bridge | `api:8080` | Embedded DNS/container or service name on the shared network |
| Program running on the Docker host | `127.0.0.1:18080` | Host published port bound to loopback |
| Another machine over LAN/Internet | Not reachable by default via host's `127.0.0.1:18080` | Host loopback is not a public address; remote access requires appropriate binding and policies |
| User running Docker CLI against a remote Engine | Does not default to `localhost:18080` on the laptop | The port is published on the **remote Engine host**, not the CLI host |
| Container on a different Docker Engine | Not automatically reachable by bridge name `api` | A bridge is scoped to one Engine; requires appropriate cross-host networking/routing |

### 6.2 Two Containers on the Same Network Do Not Need `-p`

When `api` and `worker` services share a user-defined bridge, a client in `worker` can call `http://api:8080` if the app in `api` listens on the right IP/port. `-p 8080:8080` is not needed.

```mermaid
flowchart LR
    WORKER["worker container"] -->|"api:8080 (Docker DNS)"| API["api container :8080"]
    HOST["Docker host"] -->|"127.0.0.1:18080"| PUB["Published port :18080"]
    PUB --> API
    EXT["Other machine"] -.->|"Do not use host loopback as public endpoint"| PUB
```

If a service tries to access `http://localhost:18080` from the **worker container**, it is calling worker's own loopback, not the host's loopback. That is one of the most common causes of "connection refused" even when the host can reach it.

### 6.3 User-Defined Bridge and Internal DNS

Container names or network aliases enable service discovery on a user-defined bridge:

```bash
docker network create --driver bridge app-net-001
docker run -d --name api-001 --network app-net-001 example-api:demo
docker run --rm --network app-net-001 busybox:1.36 nslookup api-001
```

This example is illustrative; valid images/network names and a lab environment must be used. Do not treat a successful `nslookup` as proof that HTTP works: you still need to check the listener, port, protocol, and application.

On the default `bridge` network, container name resolution is not equivalent to a user-defined bridge; you should generally create your own network or use Compose's default network for multi-service applications.

### 6.4 Do Not Hardcode Container IPs

Container IPs can change on recreate, scaling, or connecting to a different network. Coupling application configuration to an IP like `172.18.0.5` makes deployments brittle. Prefer:

- Service names / network aliases in Compose or Swarm on an appropriate shared network.
- External DNS hostnames or service discovery when crossing hosts/clusters/networks.
- A load balancer / API gateway when a stable endpoint and request distribution are needed.
- Appropriate timeouts/retries, because resolving DNS does not mean the endpoint is healthy.

## 7. Docker Compose: `ports` Differs from `expose`

### 7.1 Two-Service Example

```yaml
services:
  api:
    build:
      context: .
    image: ports-lab-001:demo
    environment:
      APP_PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - backend

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  backend:
    driver: bridge
```

When both services share the Compose project network `backend`:

- From the host, access the API via `127.0.0.1:18080` when supported by Docker Engine and the port mapping.
- From `worker`, access the API via **`api:8080`**; there is no need and no reason to go through host port 18080.
- `APP_PORT` is an **environment variable for the application**. Docker does not natively know this variable or automatically configure the listener from it; the app must read and use it.
- `ports` creates the host publish path. If `worker` is the only service needing the API, you can **omit `ports` completely** and still communicate over the backend network.

Docker Compose normally creates a default user-defined bridge for the project if `networks` is unspecified. The actual network name may be prefixed by the project name; avoid hardcoding physical names unnecessarily.

### 7.2 `expose` in Compose

```yaml
services:
  db:
    image: postgres:17
    expose:
      - "5432"
    networks:
      - backend
```

`expose` describes ports intended for inter-container communication; it **does not publish ports to the host**. Nor is it a **firewall rule blocking other ports**: containers with appropriate network connectivity can normally reach other open listeners regardless of whether they are declared in `expose`.

**Do not confuse:**

- `ports`: publishes host port → container port.
- `expose`: declares internally meaningful ports in the Compose model, does not allocate a host port.
- `EXPOSE` in Dockerfile: image metadata.
- App `listen`: actual process behavior.

The database still needs credentials, least-privilege permissions, and network policies; omitting `ports` only removes one common publishing path and does not provide complete security.

### 7.3 Compose Long `ports` Syntax

When explicit protocol and host IP are needed:

```yaml
services:
  api:
    image: ports-lab-001:demo
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
```

Meaning: `target` is the **container port**, `published` is the **host port**, `host_ip` is the host bind IP, and `protocol` is TCP or UDP. The exact behavior is implemented by Compose via Docker Engine/driver capabilities, so verify in your actual environment.

When using the short syntax `"8080:8080"`, quote the string to avoid numeric/timestamp interpretation in YAML parsers and ensure port components are read accurately.

### 7.4 Reapplying the Model When Changing `ports`

Changing `ports:` in a Compose file does not immediately update a running container. You typically need `docker compose up -d` for Compose to apply changes and **recreate the container** when needed; a simple `docker compose restart` is not a general way to apply mapping changes declared at container creation time.

Before applying:

```bash
docker compose config
docker compose ps
```

Check whether the host port is already taken, the project name is right, and other services use the network. Run `docker compose up -d` in an authorized environment since it can recreate/replace containers.

## 8. Network Drivers Change the Meaning of Published Ports

### 8.1 Bridge: The Common Scenario

With standalone Docker Engine and bridge networking, `-p`/Compose `ports` creates an entry point on the host and forwards traffic to the container IP/port via the Engine's networking mechanism. The path may use NAT/firewall rules or a userland proxy depending on platform, version, and configuration.

```text
Client -> HOST_IP:HOST_PORT -> Docker forwarding -> CONTAINER_IP:PORT
```

This is the main model in this lesson. Meanwhile, containers on the same bridge can directly call `service-name:CONTAINER_PORT` via internal DNS.

### 8.2 Host Network: The Application Uses Host Ports Directly

On a supported Linux Engine:

```bash
docker run --network host example-api:demo
```

With host networking, the process shares the host's network namespace. If the application binds `0.0.0.0:8080`, it uses port 8080 on the host. `-p` flags are usually **ignored or do not publish as in bridge mode**.

Consequences:

- There is no separate host port / container port pair via bridge NAT.
- Two host-mode applications cannot normally bind the same occupied host IP/port/protocol.
- If the app binds `127.0.0.1`, its loopback is the host loopback in Linux host network mode.
- Network namespace isolation is reduced; consider security, Docker Desktop/Windows/rootless support, and platform limits.

Do not choose host networking just to bypass a `-p` error without understanding the cause. If the issue is the app binding the wrong address/port, host mode is not a controlled fix.

### 8.3 None Network: No Normal IP Path

When a container uses `--network none`, Docker provides no normal network endpoint for clients to reach over a bridge; the container typically has only loopback. `-p` cannot turn a container without that network path into a normally published service.

It can fit offline batch jobs that need no IP communication, though it does **not** replace filesystem permissions, controls over mounted Unix sockets, seccomp, or other protective layers.

### 8.4 Overlay and Swarm Publishing

In Docker Swarm, service tasks can communicate over an overlay network using service names and target ports. When external cluster access to a service is needed, Swarm provides **service published ports** with modes such as ingress/routing mesh or host.

Illustrative example for an **authorized Swarm manager in a lab cluster**:

```bash
docker service create \
  --name sample-api \
  --network app-overlay \
  --publish published=18080,target=8080,protocol=tcp,mode=ingress \
  example-api:demo
```

Here:

- `target=8080` is the service port **inside the task container**.
- `published=18080` is the port published for accessing the service according to the chosen mode.
- `mode=ingress` involves the Swarm routing mesh, **unlike** a standalone bridge container using `docker run -p`.
- With `mode=host` publishing in Swarm, the publish path is per node/task and placement rules differ from ingress; **do not equate** this mode with the Docker container `host` network driver.

This is not a command to test on production: it requires `app-overlay`, a real image, configured Swarm, manager permissions, and appropriate inter-node connectivity. Running replicas alone do not prove the app is listening on the target port.

## 9. Lab 1: Three Ports with a Small HTTP Application

**Goal:** build a simple HTTP server, confirm the actual port, publish `18080:8080`, observe the mapping, and test connectivity from the host.

**Prerequisites:** a test Docker Engine (Linux containers preferred), ability to pull a Python image, a separate writable working directory, and host port 18080 free. Sample shell commands use Docker CLI; do not run them directly inside the content learning repository. If the CLI connects to a remote Engine, adjust where you run HTTP tests to target the Engine host.

### 9.1 Create `app.py`

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.getenv("APP_PORT", "8080"))

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            data = b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)

if __name__ == "__main__":
    print(f"HTTP listening on 0.0.0.0:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
```

The application:

- Reads `APP_PORT`, defaulting to 8080.
- Binds **`0.0.0.0` inside the container**.
- Exposes `GET /health` returning HTTP 200.
- Uses no frameworks/dependencies outside the Python standard library.
- Is not a production server; it lacks TLS, graceful shutdown, access control, rate limiting, or production telemetry.

### 9.2 Create the Dockerfile

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py ./
USER 65532:65532
EXPOSE 8080/tcp
CMD ["python", "/app/app.py"]
```

`EXPOSE 8080/tcp` documents the default port. `USER` runs the server without root privileges on port 8080; `app.py` is copied with standard read permissions.

For real systems, review base image provenance/version, pin digests per policy, perform security scanning, and update regularly. Tags in this lesson are readable examples and not guaranteed immutable over time.

### 9.3 Build the Image and Run with an Explicit Mapping

```bash
docker context show
docker build --progress=plain -t ports-lab-001:demo .
docker run -d --name ports-http-001 \
  -p 127.0.0.1:18080:8080/tcp \
  ports-lab-001:demo
```

Before running `docker run`, confirm `ports-http-001` does not already exist and host port 18080 is free. If the name/port is in use, rename the lab container or pick another host port; **do not delete workloads outside the lab**.

### 9.4 Observe Both Sides

```bash
docker ps --filter name=ports-http-001
docker port ports-http-001
docker logs --tail 20 ports-http-001
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-http-001
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-http-001
```

You should see the host loopback mapping `18080/tcp` to container `8080/tcp`. Application logs print the actual listening port, which is separate evidence from `EXPOSE` metadata.

Test from the **Docker host**:

```bash
curl -fsS http://127.0.0.1:18080/health
```

Expected body is `ok` if the app and port mapping work. To view status/headers, use:

```bash
curl -i http://127.0.0.1:18080/health
```

Do not treat expected output as actual measured results without running in your own environment.

### 9.5 Test Inside the Container

```bash
docker exec ports-http-001 python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=2).status)'
```

This line uses Python already present in the image to call **the container's** loopback. Expected status is 200.

If `docker exec` returns 200 while `curl` from the host fails to connect, check the **published port, Docker context, host firewall, or forwarding path** rather than only modifying the application.

### 9.6 Clean Up Only the Lab Container

```bash
docker rm -f ports-http-001
```

You can keep the lab image for subsequent exercises. Do not run `docker system prune` just to clean up one container.

## 10. Lab 2: Changing APP_PORT Without Updating the Target Port

**Goal:** clearly see why a container that is `running` with an app properly listening on `9090` still fails to receive requests through a `host:18081 → container:8080` mapping.

### 10.1 Create a Container with an Intentional Misconfiguration

Use the `ports-lab-001:demo` image built in Lab 1:

```bash
docker run -d --name ports-mismatch-001 \
  -e APP_PORT=9090 \
  -p 127.0.0.1:18081:8080/tcp \
  ports-lab-001:demo
```

In this container:

- **Application port:** 9090/tcp, because the app reads `APP_PORT=9090`.
- **Target container port of the mapping:** 8080/tcp, because of `-p ...:8080`.
- **Host port:** 18081/tcp.

Docker can create a port mapping even when **no process is listening on 8080**. Logs may report the app listening on 9090 while `docker port` still shows `18081:8080`.

### 10.2 Verify the Cause Instead of Guessing

```bash
docker logs --tail 20 ports-mismatch-001
docker port ports-mismatch-001
docker inspect --format '{{json .Config.ExposedPorts}}' ports-mismatch-001
```

Test HTTP from the host:

```bash
curl -v --max-time 3 http://127.0.0.1:18081/health
```

You should **not receive an HTTP 200 response from the application** through the mismatched mapping. Depending on the platform/proxy/firewall, the surface error may be connection reset/refused or timeout; do not assume one identical error message across every Docker Engine.

To prove the application is still running, test the real port **inside the container**:

```bash
docker exec ports-mismatch-001 python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:9090/health", timeout=2).status)'
```

Expected result is 200. That points to a mapping error rather than a crashed application.

### 10.3 Fix the Mapping Properly

```bash
docker rm -f ports-mismatch-001

docker run -d --name ports-corrected-001 \
  -e APP_PORT=9090 \
  -p 127.0.0.1:18081:9090/tcp \
  ports-lab-001:demo

docker port ports-corrected-001
```

Retest from the host:

```bash
curl -fsS http://127.0.0.1:18081/health
```

**Expected:** HTTP 200 and `ok`, because host port 18081 now forwards to container port 9090, where the application is listening.

Lesson learned: to change the host port, change the number on the left; to change the application port, configure the application **and** ensure the target port on the right matches. `EXPOSE 8080` metadata cannot force an app listening on 9090 to switch ports.

Clean up the lab container:

```bash
docker rm -f ports-corrected-001
```

## 11. Lab 3: Proving Container Loopback Differs from Host Loopback

### 11.1 Create a Server Listening Only on Container Loopback

Using the built image, override `CMD` to run a Python HTTP server bound only to `127.0.0.1` inside the container:

```bash
docker run -d --name ports-internal-loopback-001 \
  -p 127.0.0.1:18082:8080/tcp \
  ports-lab-001:demo \
  python -m http.server 8080 --bind 127.0.0.1
```

Here:

- Host mapping is `127.0.0.1:18082 → container:8080/tcp`.
- The server process **inside the container** binds `127.0.0.1:8080`.
- Because the listener does not bind to the container's bridge IP, standard publishing paths cannot reach that listener.

### 11.2 Compare Both Test Locations

From the host:

```bash
curl -v --max-time 3 http://127.0.0.1:18082/
```

Inside the container:

```bash
docker exec ports-internal-loopback-001 python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/", timeout=2).status)'
```

The host is expected not to receive an HTTP 200 response via the published port, whereas the command inside the container returns 200. These are **two loopback addresses in different namespaces** even though both are written as `127.0.0.1`.

In certain backends/proxies that differ from pure Linux bridge networking, forwarding details can vary; this lesson applies to standard Docker bridge networking and should be observed in practice.

### 11.3 Clean Up the Lab

```bash
docker rm -f ports-internal-loopback-001
```

Do not "fix" this lab with `--network host`. The proper fix for a web application on a bridge network is to bind an appropriate address in the container namespace (e.g., `0.0.0.0`) and publish only the necessary host port within a safe scope.

## 12. Lab 4: Internal Access Without Publishing a Port

**Goal:** two containers on the same user-defined bridge connect over HTTP via **container name and port 8080**; the host does not need to open a port for this service.

### 12.1 Create the Network and an Unpublished API

```bash
docker network create --driver bridge ports-net-001

docker run -d --name ports-internal-api-001 \
  --network ports-net-001 \
  ports-lab-001:demo
```

The application still listens on `0.0.0.0:8080` inside the container, without `-p`.

### 12.2 Use Another Client on the Same Bridge

```bash
docker run --rm --network ports-net-001 \
  busybox:1.36 nslookup ports-internal-api-001

docker run --rm --network ports-net-001 \
  busybox:1.36 wget -qO- http://ports-internal-api-001:8080/health
```

Expected: name resolves and response body is `ok`. Check:

```bash
docker port ports-internal-api-001
docker network inspect ports-net-001
```

Because the container does not publish a port, `docker port` normally displays no mappings, yet access from a container on the same bridge works. `docker network inspect` shows the endpoints on the network.

### 12.3 Clean Up Only Lab Resources

```bash
docker rm -f ports-internal-api-001
docker network rm ports-net-001
```

If an object collides in name with an existing workload or the network still has endpoints outside the lab, **do not delete it**. Pick unique lab names from the start or confirm ownership first.

## 13. Commands for Inspecting Port State in Docker

### 13.1 Docker CLI on the Host

```bash
docker context show
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port ports-http-001
docker inspect --format '{{json .HostConfig.PortBindings}}' ports-http-001
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-http-001
docker inspect --format '{{json .Config.ExposedPorts}}' ports-http-001
docker inspect --format '{{json .HostConfig.NetworkMode}}' ports-http-001
```

These commands assume `ports-http-001` currently exists; if you already cleaned up the lab, substitute an existing container name.

| Command/field | What question does it answer? | What does it NOT prove? |
| --- | --- | --- |
| `docker ps` `PORTS` column | How is Docker representing exposed/published ports? | That the app is actually listening or returning HTTP success |
| `docker port` | Which host IP/port currently maps to which container port? | That a listener actually exists |
| `HostConfig.PortBindings` | Mapping requested at container creation | That external firewalls permit connections |
| `NetworkSettings.Ports` | Current mapping result per Engine configuration | App status or health |
| `Config.ExposedPorts` | Ports declared in image/container config | That ports are published or the app binds properly |
| `HostConfig.NetworkMode` | Which network mode/network the container uses | That the TCP path to the app works |
| `docker context show` | Which Docker Engine the CLI targets | That published ports exist on the laptop when the daemon is remote |

### 13.2 Observing Actual Listeners Inside the Container

If the image includes the tools:

```bash
docker exec my-container ss -lnt
docker exec my-container cat /etc/resolv.conf
```

`ss -lnt` lists TCP listeners (if the `ss` binary exists in the image). To view UDP, `ss` requires different flags and an appropriate command. Minimal runtime images may lack `ss`, `netstat`, or a shell; missing tools do not mean the application port is closed.

With the Python image in the lab, you can run a Python snippet to test sockets/HTTP without installing `curl` or granting admin privileges.

Command to read app logs:

```bash
docker logs --tail 100 my-container
```

Logs can reveal which port the app actually bound, "address already in use" errors, exceptions, or incomplete startup. Cross-check this output against mapping data from the Engine.

### 13.3 Testing from the Right Origin

To isolate which layer is failing, test sequentially:

1. **Inside the container itself** to `127.0.0.1:APP_PORT`.
2. **From another container on the same Docker network** to `service-name:CONTAINER_PORT`.
3. **On the Docker host** to `HOST_BIND_IP:HOST_PORT` if published.
4. **From an external machine** to the reachable host address and allowed port if policy requires it.

Each test from a different vantage point measures a different path. One successful test **does not guarantee all paths** work.

### 13.4 Ports and Healthchecks Are Independent Signals

An open TCP port is not enough to prove an API is healthy. A program can accept a socket yet return HTTP 500 or respond slowly. Dockerfile `HEALTHCHECK` and HTTP/application-level monitoring evaluate service health at a higher layer.

Conversely, an HTTP healthcheck calling `127.0.0.1:8080` **from inside the container** can report healthy even when the host port mapping is wrong. You therefore need health status, app logs, and an end-to-end test matching the actual access point.

## 14. Troubleshooting: Layer-by-Layer from Process to Client

### 14.1 Investigation Flowchart

```mermaid
flowchart TD
    FAIL["Client cannot reach API"] --> C{"Is the app listening on APP_PORT?"}
    C -->|"No"| APP["Check logs/config, process exit, bind IP and port"]
    C -->|"Yes"| N{"Reachable at CONTAINER_PORT from same-network container?"}
    N -->|"No"| NET["Check 127.0.0.1 bind, DNS, network endpoint, routing"]
    N -->|"Yes"| P{"Is host port mapping needed and configured?"}
    P -->|"No"| PUB["Fix -p/Compose ports or use internal path"]
    P -->|"Yes"| H{"Reachable at HOST_IP:HOST_PORT from Docker host?"}
    H -->|"No"| HOST["Check port binding, host firewall, network mode"]
    H -->|"Yes"| EXT["Check external client: route, DNS, firewall, proxy/TLS"]
```

Not every system has clients in another container; if the application only serves via the host, you can skip irrelevant steps. The key is **moving from closest to the app outward**, rather than changing multiple Docker flags at random.

### 14.2 Distinguishing Surface Symptoms

| Symptom | Possibilities to check | Priority verification step |
| --- | --- | --- |
| `Connection refused` | No listener on target IP/port, or active rejection | App logs, bind address, target port, and test from the right namespace |
| `Connection timed out` | Firewall drop, bad route, unreachable host, app/network overload | Network path, host firewall, NAT, container CPU, and packet loss |
| HTTP `404` | HTTP connected, but path or upstream is wrong | URL/path, router, app logs; not a port issue |
| HTTP `502/503` from reverse proxy | Proxy received request, but upstream is not ready or errored | Proxy upstream host/port, DNS, health, and logs |
| TLS handshake error | Wrong scheme, certificate, TLS listener, or SNI | Check HTTP/HTTPS, correct TLS port, certificate chain |
| `Address already in use` when publishing | Host IP/port/protocol already claimed or binding conflict | `docker ps`, host listeners, pick another port |
| Docker shows mapping, but app does not respond | App not listening, bound to container loopback, wrong protocol/port | `docker port` and test inside container |
| Container-to-container DNS fails to resolve | Different networks or using default bridge lacking expected DNS | `docker network inspect`, service/alias DNS |
| Fails only when accessed from another machine | Host bound to loopback, firewall/cloud SG, route, or DNS | Check bound host IP and test from external machine |
| Access from laptop fails when daemon is remote | Confusing Docker host with CLI host | `docker context show`, test on appropriate daemon host |
| TCP works, but UDP fails | UDP not published, app not listening on UDP, firewall blocking | Verify `/tcp` and `/udp` separately |
| App reads `APP_PORT=9090`, mapping targets `8080` | Wrong target port in `-p` | Check listener logs and recreate container targeting 9090 |
| Changed Compose `ports` and only ran `restart` | Mappings are set on container creation; restart did not apply new model | `docker compose config` and controlled recreate |
| `EXPOSE 8080`, but host has no port | `EXPOSE` is metadata | Add `-p`/Compose `ports` if publishing is truly needed |
| Host port unexpectedly shows `0.0.0.0:...` | Bound on all suitable IPv4 addresses | Narrow host IP, check firewall, verify IPv6 and exposure |
| Swarm service running, but unreachable via node | Ingress/host publish mode, routing mesh, underlay error | Check `--publish`, overlay network, node firewall/placement |
| Container lacks `curl`/`ss` | Minimal image lacks tools | Use app health endpoint, approved debug container, or host tools |

Never respond to a "timeout" message by blindly opening the port to the entire Internet. First determine where traffic **is supposed** to travel and which protective layers must remain intact.

### 14.3 Step-by-Step Diagnostic Example

Suppose:

```text
docker ps: 127.0.0.1:18080->8080/tcp
app logs: Listening on 127.0.0.1:8080
host client: curl 127.0.0.1:18080 -> error
```

Reasoning chain:

1. A mapping exists, but that does not prove the app listens on the bridge IP.
2. The app only binds loopback **inside the container**.
3. Bridge port publishing forwards to the container's IP, not the container's loopback.
4. Testing inside the container against `127.0.0.1:8080` succeeds.
5. Fix the app to bind `0.0.0.0:8080` (with appropriate network/publish controls), rebuild/redeploy if needed, then verify end-to-end.
6. There is no need to change host port 18080 if the right-hand number is already correctly 8080.

If the log instead reads `Listening on 0.0.0.0:9090`, the root cause is a **wrong target port 8080**, not loopback binding; update the mapping or the app port.

## 15. Security When Publishing Ports

### 15.1 Published Ports Can Expose an Attack Surface

The command:

```bash
docker run -p 5432:5432 postgres:17
```

can make PostgreSQL listen on host port 5432 per the default bind address and Engine configuration, potentially exposing the port outside the host if networking/firewalls allow. This is **not** the default approach to use so an API container on the same bridge can reach the database.

Typically appropriate practices:

- Do not publish DB ports if only internal APIs need to connect.
- Have the API use `db:5432` on a user-defined bridge/backend network.
- Require strong authentication, least privilege, and TLS on the database when policy mandates.
- If admin access from the host is required, bind loopback or use a controlled administrative path (VPN/SSH tunnel/gateway) instead of opening a wide public port.
- Verify firewalls and external exposure with tests from appropriate locations.

### 15.2 `127.0.0.1` Does Not Replace Network Assessment

Publishing `-p 127.0.0.1:18080:8080` generally helps limit direct access via the host loopback. However:

- The bind address must be interpreted on the **Docker host**, not the CLI laptop when using a remote context.
- Docker Desktop, rootless setups, or forwarding configurations have distinct paths.
- Engine versions, host routing/firewalls, and IPv6 behavior can affect reachability.
- A reverse proxy or tunnel installed on the host may intentionally forward a loopback service to another network.
- Applications still require authentication and application-layer protections for sensitive data.

Do not treat a `127.0.0.1` string in Compose as final proof that a service cannot be reached externally.

### 15.3 Docker Firewall and Cloud Firewall Are Separate Layers

On Linux, Docker can create NAT/filter rules to manage port forwarding. The ordering between Docker rules and host firewall policies can differ from expectations in certain configurations. In addition, cloud security groups, router ACLs, VPNs, load balancers, and reverse proxies add extra routing/authorization layers.

Evaluate the **actual path** rather than checking only one firewall table or Docker flag. Never disable the firewall, TLS verification, or enable `--privileged` to "fix" a port issue.

### 15.4 Uphold Minimal Exposure Principles

1. Only publish services that genuinely need access from outside the Docker network.
2. Only publish required protocols; TCP does not substitute for UDP.
3. Choose an explicit host IP when scope needs restricting.
4. Use a reverse proxy / API gateway for multiple web services when appropriate rather than scattering published ports.
5. Avoid host networking unless there is a clear requirement and risk assessment.
6. Run containers as non-root users, drop capabilities, and protect secrets and filesystem mounts.
7. Configure TLS, authentication, authorization, and rate limiting at the appropriate layer.
8. Monitor port binding changes, anomalous access, and logs.
9. Re-verify exposure after Compose redeploys, Engine updates, or environment changes.
10. Document owner, purpose, protocol, and allowed flows for every published port.

## 16. Designing Ports Across Environments

### 16.1 Development

A developer machine can run multiple APIs that all use container port 8080 while publishing **different host ports**:

```text
api-A: host 127.0.0.1:18081 -> container 8080
api-B: host 127.0.0.1:18082 -> container 8080
api-C: host 127.0.0.1:18083 -> container 8080
```

There is no conflict here: each container has its own network namespace, so many apps can reuse 8080. Only **host ports** risk collision if the same host IP/protocol and port are already taken.

### 16.2 CI and Integration Tests

In parallel CI runs, hardcoding the same host port (e.g., `18080:8080`) can cause collisions across jobs on the same runner. Consider:

- Running container-to-container tests on a user-defined network without publishing when unneeded.
- Using dynamically Engine-assigned host ports and querying them via `docker port` or test harness APIs.
- Giving each CI job distinct project/network/container names.
- Not assuming the runner's Docker Engine is local to the test runner process when using a remote builder/daemon.

A test can use Dockerfile `EXPOSE` as metadata, yet must still determine how to obtain the actual host port when calling from outside the container network.

### 16.3 Production Behind a Reverse Proxy

A common architecture:

```mermaid
flowchart LR
    USER["Internet users"] -->|"443/TCP HTTPS"| LB["Load balancer / reverse proxy"]
    LB -->|"API service:8080"| API["API container :8080"]
    API -->|"db:5432"| DB["Database container :5432"]
```

In this architecture:

- Users see only **port 443** at the gateway/load balancer.
- The API listens on `8080` inside the container and does not need to be widely published to the Internet.
- The database listens on `5432` and needs no host port published to all users.
- TLS can terminate at the gateway or continue to the backend depending on policy.
- Services still need network segmentation, auth, healthchecks, and resource limits.

Do not force every component to use port number 443 merely because the public endpoint is HTTPS. External and internal ports can differ by design.

### 16.4 Service Changing Ports in a New Release

If an application changes its listener from 8080 to 9090:

1. Update app config/healthchecks.
2. Update `EXPOSE` to match if used as metadata.
3. Update the Docker target port in `-p` or Compose `ports: target`.
4. Update reverse proxy/gateway upstreams or service discovery **if they reference the internal port**.
5. Update monitoring, liveness/readiness probes, documentation, and necessary firewall rules.
6. Recreate/redeploy containers following an authorized process.
7. Test at the container, network, host, and end-to-end levels before shifting live traffic.
8. Consider compatible rollouts/rollbacks if multiple versions run concurrently.

Changing only `EXPOSE` without updating the application or actual mapping usually fails to fix connectivity.

## 17. Pre-Deployment and Post-Deployment Checklists

### Before Creating the Container

- [ ] Identified the **TCP/UDP protocol**, port, and address the app actually listens on.
- [ ] Confirmed which network driver/mode the container uses.
- [ ] Identified whether clients are on the same network, same host, another host, or the external Internet.
- [ ] Publishing a port only if access from outside the Docker network is required.
- [ ] Selected host IP and host port matching security policy with no collisions.
- [ ] Target container port matches the application listener, not just `EXPOSE` metadata.
- [ ] For Compose, distinguished `ports` from `expose`; verified with `docker compose config`.
- [ ] For Swarm, understood target/published/ingress and cross-node constraints.
- [ ] Accounted for remote Docker contexts, Docker Desktop/rootless, and IPv6 if applicable.
- [ ] Configured appropriate authentication/TLS/firewall/healthchecks/logging.

### After Creating the Container

- [ ] `docker ps` and `docker port` reflect the expected mapping.
- [ ] App logs or listener checks confirm the actual port.
- [ ] Inside the container itself, the API/health endpoint responds.
- [ ] From another container on the same network, the service is reachable by name and port.
- [ ] From the host, only the published port works as designed.
- [ ] From outside, the service is reachable only over approved paths.
- [ ] TCP and UDP are verified separately when the application requires both.
- [ ] Proxies/load balancers/healthchecks point to the right upstream IP or DNS/port.
- [ ] Recreating, scaling, or restarting does not make clients depend on unmanaged dynamic IPs/ports.
- [ ] Recorded connectivity verification evidence and a mapping rollback plan for failed deployments.

## 18. Self-Check Questions

1. **What is an application port?** The port number/protocol on which a process actually opens a listening socket, along with its bind address.
2. **Must the container port always differ from the application port?** No. In a typical single-app container, they are the same number; "container port" is the network namespace / forwarding target perspective.
3. **In `-p 18080:8080`, which number is the host port?** `18080`.
4. **If an app only listens on 9090, will `-p 18080:8080` work?** No; target port 8080 has no listening socket.
5. **Does `EXPOSE 8080` create a listener or publish a port?** No; it is image metadata.
6. **Can you publish a port not declared with `EXPOSE` in the Dockerfile?** Yes, if the application actually listens and the network mode supports it.
7. **What information does `-P` rely on to pick container ports?** Ports declared with `EXPOSE` in the image/config.
8. **Why is `127.0.0.1` inside a container different from `127.0.0.1` on the Docker host?** Because each network namespace has its own loopback in bridge mode.
9. **Can an app bound to `127.0.0.1:8080` in a bridge container fail when published?** Yes; forwarding usually targets the container's network IP rather than the container's loopback.
10. **Does having the app bind `0.0.0.0` automatically open a public port?** No; it only configures the listener inside the namespace; external reachability depends on networking/publishing/routing.
11. **Why do two containers on the same user-defined bridge not need host ports for internal communication?** They can use DNS names and container ports on the shared network.
12. **Does calling `localhost:18080` from a container reach a published port on the host?** No. `localhost` inside a container refers to that container itself.
13. **If Docker Engine runs on a remote machine, where is the host port opened?** On the host running the Docker daemon, not by default on the machine running the Docker CLI.
14. **How do `ports` and `expose` differ in Compose?** `ports` publishes to the host; `expose` only declares internal ports and creates no host mapping.
15. **In Compose long syntax, what are `target` and `published`?** `target` is the container port; `published` is the host port.
16. **Are TCP and UDP on the same port number automatically published together?** No; each required protocol must be configured explicitly.
17. **Does a host-network container use `-p` like bridge mode?** No; the process uses the host network stack and bridge-style mappings do not apply.
18. **Does `--network none` allow normal host port access?** There is no standard IP network endpoint configured by Docker.
19. **How do Swarm ingress published ports differ from Docker bridge?** They involve a cluster-wide service-level routing mesh rather than a single container on one Engine.
20. **Does `docker port` returning the right mapping prove the HTTP server is healthy?** No; you must test the listener and HTTP/health endpoints.
21. **Why might `docker compose restart` fail to apply changes to `ports`?** Port mappings are typically established when the container is created; a recreate may be required.
22. **Is an HTTP 404 always a Docker port error?** No. It is normally a response from an HTTP server/router, meaning the request reached an HTTP component.
23. **Why can `-p 5432:5432` for a DB be risky?** It can publish the database on host interfaces beyond what was intended; open it only when needed and protected.
24. **Do two containers both running on port 8080 conflict with each other?** Usually not if they have separate network namespaces; conflicts happen when binding the same published host endpoint.
25. **What should you check when `curl` from the host succeeds but another machine cannot connect?** Host IP binding, firewalls/cloud security groups, routing, proxies, IPv4/IPv6, and access policies.
26. **If a Dockerfile adds `EXPOSE 9090` while the app still listens on 8080, does the mapping need updating?** The mapping must target the actual listener at 8080 unless the app configuration is changed.
27. **Why is resolving the service name via DNS not enough?** Ports, listeners, the application, and network policies can still be misconfigured.
28. **What is a good diagnostic sequence?** Check app listener → inside the container → from the shared network → from the Docker host → from external clients.

**Key takeaway:** The **application port** is where the process actually listens; the **container port** is the destination inside the container's network namespace (usually matching the application port); the **host port** exists as a published entry point only when Docker/Compose settings and the network mode support it. `EXPOSE` does not open ports, `-p HOST_PORT:CONTAINER_PORT` does not alter application config, and `localhost` always belongs to the caller's namespace. Choose bind addresses, port mappings, and access policies according to client location, and verify layer by layer for reliable and secure deployments.
