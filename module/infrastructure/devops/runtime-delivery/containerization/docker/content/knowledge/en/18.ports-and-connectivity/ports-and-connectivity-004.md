# Publishing TCP, UDP, and Inspecting with docker port

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **ports an application listens on inside the container**, **ports published on the host**, and ports only declared via `EXPOSE`.
- Use `docker run --publish`/`-p` for **TCP** and **UDP**; understand why omitting the protocol makes Docker default to **TCP**, and why TCP and UDP with the same port number are still two distinct endpoints.
- Read the exact output of `docker port CONTAINER`, `docker port CONTAINER PRIVATE_PORT/PROTO`, `docker ps`, and `docker container inspect`.
- Explain the difference between a **configured port mapping** and a **working service**; verify HTTP/TCP with real requests and UDP by sending/receiving datagrams.
- Choose host bind address `127.0.0.1` for local-only use, recognize the risk of publishing by default on all interfaces, and understand Docker Desktop, remote Docker context, and IPv6 limitations.
- Distinguish `-p` from `-P` and configure TCP/UDP in Compose.
- Complete a self-contained lab with an HTTP server on `8080/tcp` and a UDP echo server on `9090/udp`, then verify both host ports with `docker port`.
- Diagnose host port conflicts, protocol mismatches, wrong-interface listeners, firewalls, DNS, UDP timeouts, and container-vs-host network differences.

## 1. Big Picture: What Does Port Publishing Mean?

Applications running inside a Docker container can listen on TCP or UDP sockets. In the common bridge network model, Docker Engine can **publish** one or more ports on the host side so clients outside the container's network namespace can connect to the application.

~~~mermaid
flowchart LR
    A["HTTP client on host<br/>127.0.0.1:18080/TCP"] --> B["Docker host port mapping<br/>18080/tcp → 8080/tcp"]
    C["UDP client on host<br/>127.0.0.1:19090/UDP"] --> D["Docker host port mapping<br/>19090/udp → 9090/udp"]
    B --> E["Container<br/>HTTP server: 0.0.0.0:8080/TCP"]
    D --> F["Same container<br/>UDP echo: 0.0.0.0:9090/UDP"]
~~~

A single container can serve **multiple protocols/ports simultaneously**. The host port does not have to match the container port; in the diagram, the container serves HTTP on port 8080 while the host client calls port 18080.

**Key takeaway:** Docker sets up forwarding/routing for a port and protocol. Docker **does not create a TCP server or UDP server for you**. A process inside the container must still actually bind and handle data on the corresponding port.

### Three Questions to Answer Separately

| Question | What to inspect | Example |
| --- | --- | --- |
| Where is the app listening? | Sockets/processes inside the container's network namespace. | `0.0.0.0:8080/tcp` and `0.0.0.0:9090/udp`. |
| What has Docker published? | Port mapping configuration and state of the container. | `127.0.0.1:18080→8080/tcp`. |
| Can real clients exchange data? | Requests/responses and application logs. | HTTP 200; UDP echo returns the sent payload. |

**Never conclude success just because `docker port` prints a mapping.** That command reports the mapping, not whether the app is healthy, speaking the right protocol, or returning valid responses.

## 2. How Do TCP and UDP Differ in Docker Port Publishing?

Both TCP and UDP use **port numbers**, yet have different transport semantics:

| Characteristic | TCP | UDP |
| --- | --- | --- |
| Model | Connection-oriented, with session setup and state. | Datagram-based, no TCP-style connection handshake. |
| Reliability | Provides ordered delivery, retransmission, and flow control at the TCP layer. | Does not guarantee datagram arrival, ordering, or non-duplication. |
| Common applications | HTTP/1.1, HTTP/2 over TCP, SSH, PostgreSQL. | Common DNS queries, syslog depending on config, gaming, VoIP; QUIC/HTTP/3 runs over UDP. |
| Testing from host | HTTP client, `curl`, appropriate TCP connect/test tools. | UDP client that sends datagrams and checks responses/logs. |
| Docker publish | `-p HOST:CONTAINER/tcp`. | `-p HOST:CONTAINER/udp`. |

**Some ports use both TCP and UDP.** For example, a DNS service can use both `53/udp` and `53/tcp`. These are **two separate endpoints** even though the number 53 matches.

~~~text
53/tcp != 53/udp
8080/tcp != 8080/udp
~~~

You cannot troubleshoot a UDP error by running a TCP connect check against the same port number. Likewise, a TCP HTTP server does not become a UDP server simply because Docker was told to publish a UDP port.

### Example of a Mistaken Configuration

~~~bash
# Omitting /udp makes Docker assume TCP.
docker run -p 19090:9090 my-udp-image:1.0
~~~

This creates the mapping `19090/tcp → 9090/tcp`. If the app only listens on `9090/udp`, UDP clients sending to host `19090/udp` will **not reach the server through this mapping**.

Fix it to:

~~~bash
docker run -p 19090:9090/udp my-udp-image:1.0
~~~

The image name is illustrative; an actual image with a UDP server is required. **The protocol goes at the end of the container port**, not `/udp` on the host port.

## 3. `-p`/`--publish` Syntax: Host IP, Host Port, Container Port, Protocol

Standard form:

~~~text
docker run --publish [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE
~~~

Where:

- **`HOST_IP`**: host-side address receiving traffic. May be omitted, or set to `127.0.0.1` for local labs.
- **`HOST_PORT`**: port clients connect to on the **host running Docker Engine**.
- **`CONTAINER_PORT`**: target port inside the **container's network namespace**.
- **`PROTOCOL`**: usually `tcp` or `udp`; **defaults to `tcp`** if omitted.

### Quick-Reference Examples

| Flag | Intended mapping |
| --- | --- |
| `-p 8080:80` | All default host interfaces `8080/tcp` → container `80/tcp`. |
| `-p 127.0.0.1:18080:8080/tcp` | Host IPv4 loopback `18080/tcp` → container `8080/tcp`. |
| `-p 127.0.0.1:19090:9090/udp` | Host IPv4 loopback `19090/udp` → container `9090/udp`. |
| `-p 5353:5353/udp` | Publishes UDP with matching port numbers; verify the host port is free. |
| `-p 127.0.0.1:18080:8080/tcp -p 127.0.0.1:19090:9090/udp` | Same container with two independent TCP and UDP mappings. |

You can repeat `-p` multiple times for one container. Docker does not restrict a container to a single published port.

### Can the Same Host Port Number Be Used for Both TCP and UDP?

Both protocols have separate socket spaces, so under normal conditions you can publish the **same host port number** for TCP and UDP:

~~~bash
# Syntax example; the image must actually serve both protocols.
docker run \
  -p 127.0.0.1:15353:5353/tcp \
  -p 127.0.0.1:15353:5353/udp \
  my-dns-server:1.0
~~~

Verify both mappings individually using `docker port CONTAINER 5353/tcp` and `docker port CONTAINER 5353/udp`. When using IPv6, rootless/desktop proxies, or specialized runtimes, test publishing support in your actual environment.

## 4. `EXPOSE` in a Dockerfile Is Not Publishing

A Dockerfile can declare multiple ports and protocols:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py .
EXPOSE 8080/tcp
EXPOSE 9090/udp
CMD ["python", "-u", "server.py"]
~~~

`EXPOSE` documents the **ports the image is expected to use**. It does not:

- Start a process listening on those ports.
- Create host port mappings when running `docker run IMAGE` alone.
- Open the host firewall or grant access from external networks.
- Force the application to use those exact protocols or ports.

Inspect image metadata:

~~~bash
docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  IMAGE:TAG
~~~

Illustrative output:

~~~json
{"8080/tcp":{},"9090/udp":{}}
~~~

This is **image** metadata, not the `docker port` output of a created container.

### You Can Publish Without `EXPOSE`

If a server genuinely listens on `8080/tcp` while the Dockerfile omits `EXPOSE`, `docker run -p 18080:8080/tcp ...` can still publish that port. Conversely, declaring `EXPOSE 8080` without publishing creates no host port.

On the same Docker network, containers can reach a service via its container port if network policy allows, even with no host port mapping and no `EXPOSE`.

## 5. How Does `-p` Differ from `-P`?

Docker supports two easily confused flags:

| Option | Mechanism | When to use |
| --- | --- | --- |
| `-p` or `--publish` | Publishes **specific ports** as directed, allowing host IP, host port, container port, and protocol selection. | Development with fixed ports, reverse proxy integration, easily verifiable labs. |
| `-P` or `--publish-all` | Publishes **all ports declared with EXPOSE/--expose** to Docker-selected host ports. | Labs/tests where exact host ports do not matter and avoiding port collisions. |

Example with `-P`:

~~~bash
# Run only on an authorized lab Engine; may open ports on multiple host interfaces.
docker run -d --name ports004-auto -P ports004-dual:1.0
docker port ports004-auto
~~~

With a Dockerfile containing `EXPOSE 8080/tcp` and `EXPOSE 9090/udp`, Docker can automatically pick **two different host ports**. Illustrative output:

~~~text
8080/tcp -> 0.0.0.0:49160
9090/udp -> 0.0.0.0:49161
~~~

Numbers 49160/49161 are **examples**, not fixed values. With `-P`, the host bind address also depends on Docker Engine/network settings; **do not assume it automatically binds only to localhost**.

End this test:

~~~bash
docker stop ports004-auto
docker rm ports004-auto
~~~

**Security note:** If you only need access from your laptop, prefer explicit `-p 127.0.0.1:HOST:CONTAINER/PROTO`. Do not use `-P` on public servers merely for convenience.

## 6. What Question Does `docker port` Exactly Answer?

Official syntax:

~~~text
docker port CONTAINER [PRIVATE_PORT[/PROTO]]
docker container port CONTAINER [PRIVATE_PORT[/PROTO]]
~~~

This command **lists a container's mappings** from container port/protocol to the corresponding host IP/port.

Examples:

~~~bash
docker port ports004-app
docker port ports004-app 8080/tcp
docker port ports004-app 9090/udp
~~~

Once the container is created with the lab configuration, illustrative output:

~~~text
8080/tcp -> 127.0.0.1:18080
9090/udp -> 127.0.0.1:19090
~~~

The two protocol-filtered commands return, respectively:

~~~text
127.0.0.1:18080
~~~

and:

~~~text
127.0.0.1:19090
~~~

### Why Specify `/tcp` and `/udp` When Querying?

A container may publish both `53/tcp` and `53/udp`. Asking only `docker port CONTAINER 53` fails to specify which protocol you mean. Use `53/tcp` or `53/udp` to avoid misreading results.

For example, if only UDP is mapped:

~~~bash
# Returns data if 9090/udp is published.
docker port ports004-app 9090/udp

# Reports no matching TCP mapping; expected behavior.
docker port ports004-app 9090/tcp
~~~

**Having no published mapping** differs from **the service not listening**, which also differs from **Docker Engine not running**. Classify errors by layer.

### `docker port` Is Not a Health Check Command

| What `docker port` can confirm | What `docker port` does NOT confirm |
| --- | --- |
| Which host port mappings the container has. | Whether the process in the container bound the right address/port. |
| Whether the mapping uses TCP or UDP. | Whether a UDP server receives/replies to datagrams. |
| Configured host IP/host port. | Whether firewalls, proxies, VPNs, routes, and real clients work. |
| Whether one container port has multiple host mappings. | HTTP 200, database readiness, or valid app authentication. |

To prove a **TCP request works**, make a real HTTP/TCP client call. To prove **UDP works**, send a datagram and check **the response or logs** in the app.

## 7. Cross-Checking with `docker ps` and `docker inspect`

Three complementary tools:

~~~bash
docker ps --filter name=ports004-app
docker port ports004-app
docker container inspect ports004-app
~~~

Inspect specific fields only:

~~~bash
docker container inspect \
  --format 'Exposed={{json .Config.ExposedPorts}}' \
  ports004-app

docker container inspect \
  --format 'PortBindings={{json .HostConfig.PortBindings}}' \
  ports004-app

docker container inspect \
  --format 'Ports={{json .NetworkSettings.Ports}}' \
  ports004-app

docker container inspect \
  --format 'Status={{.State.Status}} Running={{.State.Running}}' \
  ports004-app
~~~

| Field | Interpretation |
| --- | --- |
| `Config.ExposedPorts` | Metadata of exposed ports/protocols in the container/image configuration. |
| `HostConfig.PortBindings` | Host IP/port binding requests for container ports/protocols at creation time. |
| `NetworkSettings.Ports` | Mappings reported by Docker Engine in networking state; useful when host ports are auto-assigned. |
| `State.Status` | Whether the container is running, exited, created, etc.; not an application healthcheck. |

**Caution:** A port can be declared via `EXPOSE` without being published; `NetworkSettings.Ports` may contain a key with an empty/`null` mapping depending on the case. Never treat **the mere presence of a key** as proof of a host endpoint.

`docker ps` presents a convenient `PORTS` column for quick glances, but when multiple TCP/UDP or IPv4/IPv6 mappings exist, **`docker port` with `PRIVATE_PORT/PROTO`** is much clearer.

## 8. Host Bind Address: `127.0.0.1` vs. `0.0.0.0`

Compare:

~~~bash
# Publish only on host IPv4 loopback for the lab.
docker run -p 127.0.0.1:18080:8080/tcp IMAGE

# Host IP omitted: typically publishes on all host interfaces.
docker run -p 18080:8080/tcp IMAGE
~~~

With standard bridge/NAT defaults, the second command may show:

~~~text
8080/tcp -> 0.0.0.0:18080
~~~

That can let other machines connect via the host's network IP if network layers and firewalls allow. **`0.0.0.0` is a wildcard bind address**, not a hostname a user types into a browser.

The first command limits publishing scope when only local access is needed. However, on Docker Engine **older than 28.0.0**, Docker documentation notes cases where hosts on the same L2 network could still reach loopback-published ports. Never rely solely on localhost binding in place of host firewalls, access controls, and Engine updates.

### Two Independent Bind Address Layers

~~~text
Client on host
   -> HOST_IP:HOST_PORT (configured by -p)
   -> CONTAINER_IP:CONTAINER_PORT (Docker forwarding)
   -> server socket (address bound by the application)
~~~

For example:

- Docker publishes `127.0.0.1:18080 → 8080/tcp` on the host.
- The HTTP server inside the container must listen on an address that receives traffic arriving at the container IP, usually `0.0.0.0:8080`.
- If the server binds only `127.0.0.1:8080` **inside the container**, normal host forwarding cannot reach that socket even though `docker port` lists the mapping.

Do not "fix" a loopback-bound server by changing the host port. Verify the server listener inside the **container's network namespace**.

## 9. Docker Desktop, Remote Docker Contexts, and Host Port Location

When Docker CLI drives Docker Desktop on the same laptop, Docker Desktop provides forwarding from host OS ports into the Engine/Linux VM. With native Linux Engine, port mapping occurs on the host running the daemon.

Check first:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
~~~

| Scenario | Where does `127.0.0.1:18080` point? |
| --- | --- |
| Local Docker Engine on Linux | Loopback of the host running the Engine. |
| Local Docker Desktop (Linux containers) | User machine's loopback via Desktop port forwarding. |
| Docker CLI on laptop, Engine on a remote server | Mapping belongs to the **remote daemon host**; laptop localhost does not route there automatically. |
| User's browser on another machine | **User machine's** loopback, not the Docker host. |

When using a remote context, do not pass `-p 127.0.0.1:...` expecting your laptop to reach `localhost`. Use an approved remote endpoint, reverse proxy, or managed tunnel; **never open a public port** just to work around a testing mistake.

### IPv4 and IPv6

In environments supporting IPv6, Docker may publish both IPv4/IPv6 addresses or only one family. An IPv6 syntax example looks like:

~~~bash
# Illustrative only; requires Engine/network with proper IPv6 support.
docker run -p '[::1]:18080:8080/tcp' IMAGE
~~~

If `docker port` prints `[::]:HOST_PORT` or `[::1]:HOST_PORT`, that is a **host-side IPv6 address**. Do not infer an IPv4 socket is also published; check Engine/network config, client tools, and firewalls. `routed` network modes may not use host ports the same way default NAT bridge mode does.

## 10. Container-to-Container Connectivity Works Without Publishing

Two containers on the same user-defined bridge can communicate over the **container port**:

~~~bash
# Model example; the application image must actually exist.
docker network create example-net
docker run -d --name backend --network example-net some-backend:1.0
docker run --rm --network example-net alpine:3.21 \
  wget -qO- http://backend:8080/
~~~

In this model, `-p` is unnecessary if only clients on the same network access `backend`. Docker's internal DNS resolves `backend` to the container's address.

Compose example:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:18
    # Traffic comes only from services on the internal network.
    # A real database needs credentials, volumes, healthcheck, and backups.
~~~

Inside `api`, the database client should use `db:5432`, **not `localhost:5432`** unless both processes intentionally share a network namespace.

**Port publishing is not service discovery.** It opens a path from the host/authorized external clients into the container. Service-name DNS and network rules are the standard mechanism for container-to-container connectivity.

## 11. Self-Contained Lab: One Container Serving TCP and UDP

This exercise builds a Python image using only the standard library: an HTTP server returning `tcp-ok` on `8080/tcp` and a UDP echo server returning strings prefixed with `udp-ok:` on `9090/udp`. This lets you verify **two genuinely independent protocols**, rather than just reading Docker metadata.

**Prerequisites:** Docker Engine running Linux containers on an authorized local/lab machine; network access to pull `python:3.12-alpine` if uncached; host ports `18080/tcp` and `19090/udp` free. Do not test on a production Docker context. Line-continuation `\` is for Bash/Zsh; PowerShell users can put the command on a single line.

### Step 1 — Create the Project

~~~text
ports004-lab/
├── Dockerfile
├── server.py
├── udp_client.py
└── .dockerignore
~~~

The two Python files serve separate roles: `server.py` runs **inside the container**; `udp_client.py` runs **on the host if Python 3 is installed**, and is not copied into the image. Create the files with your editor using the exact names.

### Step 2 — `server.py`: HTTP and UDP Echo

~~~python
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        body = b"tcp-ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve_udp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("0.0.0.0", 9090))
        print("udp-ready 0.0.0.0:9090", flush=True)
        while True:
            data, peer = sock.recvfrom(2048)
            print(f"udp-recv {len(data)} bytes", flush=True)
            sock.sendto(b"udp-ok:" + data, peer)


threading.Thread(target=serve_udp, daemon=True).start()
httpd = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
print("tcp-ready 0.0.0.0:8080", flush=True)
httpd.serve_forever()
~~~

**How it works:**

- The HTTP server uses **TCP** and returns `tcp-ok` for `/` or `/health`.
- The UDP server binds `0.0.0.0:9090`, receives a datagram, and replies with `udp-ok:` plus the client's payload.
- Both servers run in the same Python process; UDP runs in a daemon thread while HTTP serves on the main thread.
- Readiness/request logs go to stdout for inspection with `docker logs`.

This code is strictly for **local network labs**, with no authentication, rate limiting, or production error handling. An open UDP echo service can be abused for amplification attacks if exposed to the Internet; **publish only on host loopback in this exercise**.

### Step 3 — `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
COPY server.py ./server.py
USER 10001:10001
EXPOSE 8080/tcp
EXPOSE 9090/udp
CMD ["python", "-u", "server.py"]
~~~

Notes:

- `EXPOSE` declares **two protocols/ports**, without opening host ports.
- `USER` runs the process as non-root; ports 8080 and 9090 do not require privileged-port binding.
- `-u` flushes Python stdout/stderr logs immediately.
- `COPY server.py` omits `udp_client.py` from the image; only the server is packaged.

`.dockerignore` file:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

The lab uses no secrets. In real applications, avoid baking tokens/credentials into images or build contexts.

### Step 4 — `udp_client.py` for Host Testing

~~~python
import socket
import sys

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 19090

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.settimeout(3.0)
    payload = b"ping-from-host"
    client.sendto(payload, (host, port))
    try:
        data, peer = client.recvfrom(2048)
    except socket.timeout:
        raise SystemExit("UDP timeout: khong nhan duoc phan hoi")

    print(data.decode("utf-8"))
    print("response-from:", peer)
~~~

The client uses a UDP socket and **creates no TCP connection**. It sets a 3-second timeout so it does not wait indefinitely if a datagram is lost, blocked, or unanswered.

If Python 3 is not installed on the host, you can still complete the TCP checks and mapping inspections; the host UDP check will need an equivalent UDP send/receive tool. Section 15 includes PowerShell/.NET instructions for Windows without installing Python on the host.

## 12. Lab: Build Image, Inspect EXPOSE, Publish Both Protocols

### Step 1 — Check Docker Context and Resource Names

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker ps -a --filter name=ports004-app
docker image ls ports004-dual
~~~

If the container/image names are already used elsewhere, pick different names across the entire lab. Confirm host ports `18080/tcp` and `19090/udp` are not occupied by another app/container. Select your **local Docker Engine** rather than remote production.

### Step 2 — Build the Image

Run inside `ports004-lab`:

~~~bash
docker build --tag ports004-dual:1.0 .
docker image inspect --format 'Exposed={{json .Config.ExposedPorts}}' ports004-dual:1.0
~~~

`Exposed` should show both `8080/tcp` and `9090/udp`. **At this stage, no container or host mapping exists** simply because the build succeeded.

### Step 3 — Create Container and Publish

~~~bash
docker run -d --name ports004-app \
  --publish 127.0.0.1:18080:8080/tcp \
  --publish 127.0.0.1:19090:9090/udp \
  --restart no \
  ports004-dual:1.0
~~~

On PowerShell, use a single line:

~~~powershell
docker run -d --name ports004-app --publish 127.0.0.1:18080:8080/tcp --publish 127.0.0.1:19090:9090/udp --restart no ports004-dual:1.0
~~~

### Step 4 — Verify Container Status and Readiness Logs

~~~bash
docker ps --filter name=ports004-app
docker ps -a --filter name=ports004-app
docker logs --tail 30 ports004-app
~~~

Expected logs include:

~~~text
udp-ready 0.0.0.0:9090
tcp-ready 0.0.0.0:8080
~~~

Line order may vary because UDP runs in its own thread. If readiness lines do not appear, check whether the container is still running and whether Python hit an error or permission issue.

## 13. Core Lab: Using `docker port` to Verify Mappings

### Step 1 — List All Mappings

~~~bash
docker port ports004-app
~~~

Expected output looks like:

~~~text
8080/tcp -> 127.0.0.1:18080
9090/udp -> 127.0.0.1:19090
~~~

### Step 2 — Query Each Protocol Individually

~~~bash
docker port ports004-app 8080/tcp
docker port ports004-app 9090/udp
~~~

The two results respectively:

~~~text
127.0.0.1:18080
~~~

~~~text
127.0.0.1:19090
~~~

If you ask `docker port ports004-app 9090/tcp`, Docker reports no **TCP mapping** for container port 9090. That is expected: only `9090/udp` was published.

### Step 3 — Cross-Check with `inspect`

~~~bash
docker container inspect \
  --format '{{json .HostConfig.PortBindings}}' ports004-app

docker container inspect \
  --format '{{json .NetworkSettings.Ports}}' ports004-app
~~~

Illustrative output may contain:

~~~json
{
  "8080/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18080"}],
  "9090/udp": [{"HostIp": "127.0.0.1", "HostPort": "19090"}]
}
~~~

Do not depend on key ordering or whitespace formatting. **If either protocol is missing**, re-check your `docker run` command rather than assuming the server app is broken.

### Step 4 — Quick Glance with `docker ps`

~~~bash
docker ps --filter name=ports004-app
~~~

The `PORTS` column may display both mappings alongside other metadata. To inspect one specific application port cleanly, `docker port ports004-app 9090/udp` is easier to read than parsing the full column.

## 14. Lab: Verifying TCP with Real HTTP Requests

On Linux/macOS with `curl`:

~~~bash
curl -i --max-time 5 http://127.0.0.1:18080/
curl -i --max-time 5 http://127.0.0.1:18080/health
~~~

On Windows PowerShell, use `curl.exe` to avoid the `curl` alias in Windows PowerShell 5.1:

~~~powershell
curl.exe -i --max-time 5 http://127.0.0.1:18080/
~~~

Expected output has HTTP status `200` and body:

~~~text
tcp-ok
~~~

Check logs:

~~~bash
docker logs --tail 30 ports004-app
~~~

At this point you have verified **all three layers**: Docker has `8080/tcp→18080/tcp`, the process is running, and a real HTTP request received a response.

### A Common Misleading Test

~~~bash
# Still HTTP/TCP; does not test UDP.
curl http://127.0.0.1:19090/
~~~

`curl` with an ordinary HTTP URL attempts a TCP connection to host port 19090. Because this lab published only **UDP** on that port, failure of this command **does not prove the UDP server is broken**.

## 15. Lab: Verifying UDP with Datagrams and Responses

On a host with Python 3, inside the directory containing `udp_client.py`:

~~~bash
python udp_client.py 127.0.0.1 19090
~~~

On Windows if the Python Launcher is available:

~~~powershell
py -3 udp_client.py 127.0.0.1 19090
~~~

Expected output:

~~~text
udp-ok:ping-from-host
response-from: ('127.0.0.1', 19090)
~~~

The source-address line is an example; tuple/address formatting may vary by OS/proxy. The critical line is **`udp-ok:ping-from-host`**. It proves a UDP datagram traveled from host to container and the reply returned to the client.

### Testing UDP with PowerShell/.NET Without Host Python

In Windows PowerShell:

~~~powershell
$client = [System.Net.Sockets.UdpClient]::new()
try {
    $client.Client.ReceiveTimeout = 3000
    $payload = [System.Text.Encoding]::UTF8.GetBytes("ping-from-host")
    [void]$client.Send($payload, $payload.Length, "127.0.0.1", 19090)
    $remote = [System.Net.IPEndPoint]::new([System.Net.IPAddress]::Any, 0)
    $reply = $client.Receive([ref]$remote)
    [System.Text.Encoding]::UTF8.GetString($reply)
}
finally {
    $client.Dispose()
}
~~~

The output should also be:

~~~text
udp-ok:ping-from-host
~~~

If it times out, **do not automatically conclude Docker failed to publish UDP**: check `docker port`, datagram receive logs, server bind address, host firewall, Desktop port forwarding, and host IP. UDP has no TCP handshake to give quick connection confirmation.

### Testing Inside the Container's Network Namespace

When the host lacks a suitable UDP client tool, you can test the **application's UDP socket from inside the container itself**:

~~~bash
docker exec ports004-app python -c \
  'import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.settimeout(3); s.sendto(b"internal-test",("127.0.0.1",9090)); print(s.recvfrom(2048)[0].decode()); s.close()'
~~~

Expected:

~~~text
udp-ok:internal-test
~~~

**Limitation:** This test only verifies the UDP application inside the container. It **does not traverse host port 19090**; proving end-to-end port publishing still requires a UDP client running from the host or outside the container's network namespace targeting the proper host endpoint.

## 16. Lab: Reading Logs to Tell Whether UDP Packets Arrived

The lab's UDP server prints a line whenever it receives a datagram:

~~~bash
docker logs --timestamps --tail 50 ports004-app
~~~

Example:

~~~text
udp-ready 0.0.0.0:9090
tcp-ready 0.0.0.0:8080
udp-recv 14 bytes
~~~

A UDP request reached the application if you see `udp-recv ... bytes`. If the client times out while the server **logs receipt**, investigate the return path, firewall, source address, timeout, or client bug. If **nothing is logged**, re-check port mapping, daemon, host interface, and listener.

Not every real-world UDP app sends an echo: syslog, telemetry, or streaming may receive data silently or reply using a specific protocol. For such apps, use the **appropriate client/protocol** and verify via application logs/metrics rather than expecting an arbitrary reply.

## 17. Clean Up Only the Lab Container and Image

Once all checks are complete:

~~~bash
docker ps -a --filter name=ports004-app
docker stop ports004-app
docker rm ports004-app
docker image rm ports004-dual:1.0
~~~

Run removal commands only for resources genuinely created by **your lab**. If the container was not created or was renamed, inspect `docker ps -a` and adjust names accordingly. If Docker reports the image is still referenced by another container, **do not force removal with `-f`**.

The `ports004-lab` directory containing `Dockerfile` and the Python files remains on the host; Docker does not delete source code when you remove containers/images.

**Never run `docker system prune -a`** to clean up a practice exercise: it can wipe images, caches, or resources used by other work.

## 18. Equivalent Configuration in Docker Compose

From inside `ports004-lab`, you can create `compose.yaml`:

~~~yaml
services:
  dual:
    build:
      context: .
      dockerfile: Dockerfile
    image: ports004-dual:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 9090
        published: "19090"
        host_ip: 127.0.0.1
        protocol: udp
~~~

Long-syntax fields:

| Field | Meaning |
| --- | --- |
| `target` | Container port. |
| `published` | Host port; quoting as a string properly represents values including ranges. |
| `host_ip` | Host bind address. |
| `protocol` | `tcp` or `udp`; defaults to TCP if omitted. |

**Before running Compose**, stop/remove `ports004-app` if it is still holding `18080/tcp` or `19090/udp`. Otherwise Compose will report the host port is already in use.

~~~bash
docker compose -p ports004demo -f compose.yaml config
docker compose -p ports004demo -f compose.yaml up -d --build
docker compose -p ports004demo -f compose.yaml ps
docker compose -p ports004demo -f compose.yaml logs --tail 30 dual
~~~

Run the same HTTP/UDP checks as in the previous lab, noting the container has a **Compose-managed name**. View its name/ID with `docker compose ps` and run `docker port TEN_CONTAINER` against that container.

Clean up Compose:

~~~bash
docker compose -p ports004demo -f compose.yaml down
~~~

`down` does not remove built images by default; once no containers reference it, you can remove the lab image separately if desired.

### Compose Short Syntax and UDP Mistakes

~~~yaml
services:
  dual:
    image: ports004-dual:1.0
    ports:
      - "127.0.0.1:18080:8080/tcp"
      - "127.0.0.1:19090:9090/udp"
~~~

**Always include `/udp`** for UDP. Without it, Compose treats the mapping as TCP. Long syntax is clearer to review when mixing multiple protocols and host IPs.

### `expose` Does Not Replace `ports`

In Compose, `expose` documents container ports for configuration/internal networking; `ports` declares host publishing. Services on the same Compose network can call the target service via its hostname and container port without opening host ports.

## 19. Addresses and Protocols When Running in Host Network Mode

In Linux host networking:

~~~bash
# Illustrative example of network_mode=host; do not run on production.
docker run --network host IMAGE
~~~

The container shares the host's network namespace; there is no typical bridge port translation. If `-p`/`-P` flags are passed alongside it, Docker **ignores published ports** and may emit a warning.

Consequently:

- `docker port CONTAINER` is not where you look for bridge-style host→container mappings in host mode.
- Ports bound directly by the app occupy those host ports and can collide with host processes.
- Docker Desktop supports host networking in specific versions/settings with limitations, not identically to native Linux.

**Do not switch to `--network host` merely to work around a `-p` error.** First verify protocol, port, listen address, and Docker context.

## 20. Port Mapping in Remote, IPv6, and Special Network Environments

The labs above assume Docker Engine uses a **bridge network with standard NAT**. In practice, you will also encounter:

- **Rootless Docker:** user-space networking/port forwarding can behave differently, especially with privileged ports and interface binding.
- **Docker Desktop:** the Linux VM/WSL backend forwards ports to the host OS, so listener and firewall inspection differs from native Linux.
- **Remote context:** mappings live on the remote daemon's host, not the CLI machine.
- **IPv6:** requires checking IPv6 published addresses, ports, firewalls, and dual-stack settings.
- **Bridge routed gateway mode:** can publish via direct routing without NAT-style host ports; `docker port`/inspect may show an empty `HostPort` for routed address families.
- **Swarm/Kubernetes:** service ingress, NodePort, LoadBalancer, and endpoint abstractions have their own rules, distinct from `docker run -p`.

**Scope limitation:** This lesson focuses on standard bridge-mode Docker containers and Compose. Do not extrapolate `-p 127.0.0.1:...` examples identically to every network driver, orchestrator, and Engine version.

## 21. Symptom-Based Troubleshooting

| Symptom | Hypothesis to check | Action |
| --- | --- | --- |
| `docker port` empty despite `EXPOSE` in Dockerfile | Container launched without `-p`/`-P`; `EXPOSE` does not publish. | Check `docker ps`, recreate container with proper mapping. |
| `docker port CONTAINER 9090/udp` shows no public port | Only TCP published or wrong container port. | Check `docker port CONTAINER` and `-p .../udp` syntax. |
| `docker port` shows UDP, `curl http://host:port` fails | HTTP/curl uses TCP and does not test UDP. | Use a real UDP client/protocol; inspect logs/metrics. |
| Host HTTP `curl` refused while `docker port` shows mapping | Server not running, wrong port, or bound to container loopback only. | Check `docker logs`, inspect state, test inside container, fix listen address. |
| `bind: address already in use` | Host IP:port/protocol already claimed. | Check containers/host processes, pick another host port or stop owner appropriately. |
| Two containers with same host port fail to start | Duplicate host bind for same protocol/address. | Each container needs its own host port or a reverse proxy; distinguish TCP and UDP. |
| Container running, yet UDP client times out | Missing UDP mapping, firewall, server not replying, or dropped datagram. | Check `docker port .../udp`, `udp-recv` logs, bind IP/port, client timeout. |
| UDP client returns unclear error while process is `Up` | UDP has no TCP handshake; app unready or replies blocked. | Send datagram with valid echo/ack and inspect both ends. |
| Compose reports host port already in use | Manual lab container still holds the port. | `docker ps`, stop/remove the lab container or change `published`. |
| `docker port` shows IPv4, yet IPv6 client fails | IPv6 not published or different listener/firewall. | Check `[::1]`, `[::]`, Engine IPv6 settings, and client address family. |
| Laptop access fails to reach remote Engine | Port mapping resides on remote daemon host. | `docker context show`, use authorized remote endpoint/tunnel. |
| Host loopback works, other machines cannot reach it | Intentionally bound `127.0.0.1` or firewall restriction. | If remote access is genuinely required, design TLS/reverse proxy/firewall before opening host interfaces. |
| Omitted host IP (`-p 18080:8080`) exposed unexpectedly | Defaults to publishing on all/broad host interfaces per environment. | Bind specific IP, apply firewalls and network policies; check Engine version. |
| `docker run -P` picks unfamiliar host port | `-P` dynamically assigns ports for `EXPOSE`d ports. | Query with `docker port`, or use `-p` with a fixed port. |
| Container A → B fails via `localhost` | Loopback belongs to A's namespace. | Use container/service name on shared network + container port. |
| `docker port` shows no mapping with `--network host` | Host mode performs no bridge port mapping. | Inspect processes listening directly on host and remove `-p`. |
| `docker image inspect` shows `EXPOSE`, runtime uses UDP only | Metadata can diverge from actual runtime listeners. | Check Dockerfile, process/logs, and probe with matching protocol. |

### Step-by-Step Investigation Order

1. **Right Engine?** Run `docker context show` and `docker info`.
2. **Right container running?** Check `docker ps -a`, `docker logs`, and `State`.
3. **Right protocol?** `/tcp` or `/udp`? Answer this before testing with a client.
4. **Right mapping?** `docker port CONTAINER PRIVATE_PORT/PROTO`.
5. **Right listener?** Does the process listen on the proper container IP/interface and port?
6. **Right test origin?** Daemon host, Docker Desktop host, or another container/network?
7. **Right test protocol?** HTTP/TCP request or UDP datagram/response.
8. **Right network policies?** Firewalls, VPNs, proxies, host bind address, IPv6, and remote routing.

Avoid using `--privileged`, disabling firewalls, or opening `0.0.0.0` on the host just to silence an error without identifying the failing layer.

## 22. Case Study: DNS Service Accidentally Published as TCP

A team packages a custom DNS service running on `5353/udp`. The Dockerfile declares:

~~~dockerfile
EXPOSE 5353/udp
~~~

Yet the startup command is:

~~~bash
docker run -d --name dns-demo -p 15353:5353 my-dns:1.0
~~~

UDP clients sending queries to host port 15353 receive no reply. Seeing a mapping in `docker ps`, the operator assumes UDP is published.

**Analysis:** `-p 15353:5353` defaults to **TCP**. `EXPOSE 5353/udp` metadata in the image **does not change `-p`'s protocol**.

Verify:

~~~bash
docker port dns-demo
docker port dns-demo 5353/udp
~~~

The second command finds no UDP mapping as expected. The fix is to **recreate the container** with `-p 15353:5353/udp`. For an already-created container, you cannot fix port bindings in place simply by editing the Dockerfile or running `docker restart`; recreate it with the right settings.

**Completion evidence:** `docker port` reports `5353/udp→15353/udp`, a DNS/UDP client receives a valid response, and service logs confirm receipt—not merely seeing a published line.

## 23. Case Study: `docker port` Looks Right, Host HTTP Still Fails

An app framework listens only on `127.0.0.1:8080` **inside the container**. The user launches:

~~~bash
docker run -d --name app-demo -p 127.0.0.1:18080:8080/tcp app:1.0
~~~

`docker port app-demo` prints:

~~~text
8080/tcp -> 127.0.0.1:18080
~~~

Yet `curl http://127.0.0.1:18080/` fails.

**Cause:** Port publishing created a forwarding path, but the server socket bound **the container's internal loopback**. Standard forwarding targets the container IP, not loopback-only sockets.

**Fix:** Configure the app to bind `0.0.0.0:8080` inside the container if it needs traffic from outside the namespace, while keeping host publishing at `127.0.0.1:18080:8080/tcp` for local-only access. After updating process/image configuration, recreate the container and test with a real HTTP request.

Do not change the host IP to `0.0.0.0` to "fix" it; doing so **widens access exposure** without fixing the wrong socket bind inside the container.

## 24. Security When Publishing TCP/UDP

Port publishing alters a workload's **network exposure surface**. Principles:

- **Publish only ports needed from outside the host/network.** If only internal services communicate, prefer private networks and service names.
- **Specify host IP** such as `127.0.0.1` for local labs; for public endpoints, use a reviewed reverse proxy, TLS, and access controls.
- **Restrict both TCP and UDP.** Do not assume only HTTP/TCP needs a firewall; UDP echo, DNS, game servers, and telemetry can be scanned, flooded, or abused.
- **Prevent UDP amplification:** never expose large-amplification unauthenticated responders to the Internet; design rate limiting and validation.
- **Do not treat `EXPOSE` as a security boundary:** Docker networks, routing, and application listeners govern real reachability.
- **Do not trust `docker port` alone:** always perform health/protocol verification and monitor logs, metrics, and error rates.
- **Keep credentials out of app logs**, debug URIs, and images; use Docker/Compose secrets and least privilege as needed.
- **Check actual Docker Engine firewalls:** Docker can create its own forwarding rules, so do not assume a simple UFW rule blocks every published port.
- **Account for Engine/Desktop versions and network modes** before relying on host loopback or IPv6 bindings as a sole defense.

In production, keep an inventory of published ports/protocols, review changes whenever images/services update, and probe from the intended network vantage points per operational policy.

## 25. Self-Check Questions

**Q1.** Does `EXPOSE 53/udp` automatically publish UDP port 53 on the Docker host?

*Hint:* No. `EXPOSE` is metadata only; publish explicitly at container creation if host access is needed.

**Q2.** Which protocol does `-p 15353:53` publish by default?

*Hint:* TCP; use `-p 15353:53/udp` for UDP.

**Q3.** Why must `53/tcp` and `53/udp` be treated as two separate mappings?

*Hint:* They belong to two different transport protocols; a DNS server may require both.

**Q4.** `docker port myapp 9090/udp` prints `127.0.0.1:19090`. What does that prove?

*Hint:* The container has a UDP mapping from container port 9090 to host loopback port 19090; it does not prove the UDP server receives packets.

**Q5.** Why is `curl http://127.0.0.1:19090` not a UDP test?

*Hint:* HTTP at that URL uses TCP; an appropriate UDP socket client/protocol is needed.

**Q6.** Host publishes `127.0.0.1:18080:8080/tcp`, and the server inside the container binds `127.0.0.1:8080`. Will the host definitely reach it?

*Hint:* No. The server only listens on the container's loopback, whereas forwarding normally traverses the container's network interface.

**Q7.** How does `docker run -P` choose host ports?

*Hint:* Docker automatically allocates host ports for `EXPOSE`/`--expose` ports; inspect real assignments with `docker port`.

**Q8.** Do you need to publish database port 5432 for an API container on the same user-defined bridge to call it?

*Hint:* No. The API uses the service name / container address and container port if the network allows.

**Q9.** `docker port` shows a mapping, yet the UDP client times out. What should you check first?

*Hint:* Right protocol, UDP server listener, datagram-receive logs, firewalls, bind address, and return path.

**Q10.** Why can `-p 8080:80` be riskier than `-p 127.0.0.1:8080:80` in a lab?

*Hint:* Omitting host IP usually publishes on multiple/all host interfaces, potentially letting external clients connect.

**Q11.** You run Docker CLI on your laptop with a context pointing to a remote server. Which machine does `-p 127.0.0.1:18080:8080` open the port on?

*Hint:* On the remote Docker Engine host; it does not automatically open or tunnel to your laptop.

**Q12.** Is `--network host` suited for using `docker port` to inspect host→container NAT mappings?

*Hint:* No. Host mode has no such bridge port mapping; `-p` is ignored.

## 26. Checklist Before Confirming a Port Is Published Properly

- [ ] Correct Docker context/Engine and runtime mode?
- [ ] Correct container and image version running?
- [ ] Server actually listening on the configured container port?
- [ ] Listener binds an interface that can receive traffic from expected clients?
- [ ] `-p` specifies the **right protocol** (`/tcp` or `/udp`)?
- [ ] Host IP/host port accurate and unclaimed by another service?
- [ ] Cross-checked `docker port CONTAINER PRIVATE_PORT/PROTO` with `docker inspect`?
- [ ] If using `-P`, looked up dynamic host ports and evaluated host interface scope?
- [ ] For Compose, verified `ports.protocol`/`host_ip`/`published`/`target`?
- [ ] Checked where the client lives (host, browser, another container, remote machine) and used the right endpoint?
- [ ] Tested empirically with a TCP request or UDP datagram/response instead of only reading mappings?
- [ ] Assessed firewalls, IPv4/IPv6, Docker Desktop, remote context, and network driver?
- [ ] Avoided publishing database/management ports when used internally only?
- [ ] Logs, health/protocol checks, and a container-replacement plan ready when mapping config changes?

## 27. Summary

**Port publishing in Docker is a mapping with both a port number and a protocol.** TCP and UDP are not interchangeable; `docker run -p` defaults to TCP, while UDP must be explicitly specified with `/udp`. `docker port` is the proper command to verify **which ports/protocols Docker Engine has published and on which host IP/port**.

To confirm an application is truly reachable, walk the entire chain: **Dockerfile EXPOSE (metadata) → listening process → container created with mapping → `docker port`/`inspect` → real TCP or UDP client test → logs/health**. When troubleshooting, distinguish host bind addresses from server bind addresses, host ports from container ports, host localhost from container localhost, and local from remote Docker Engines.

Understanding these boundaries yields safer deployments, prevents accidental port exposure, improves TCP/UDP troubleshooting, and aligns Docker Engine, BuildKit, and Compose across development and operations.

## Official References

- [Docker Docs — docker container port](https://docs.docker.com/reference/cli/docker/container/port/): syntax and reading port mappings by `PRIVATE_PORT/PROTO`.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): NAT, host IP, IPv4/IPv6, bridge gateway modes, and localhost security notes.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): `-p`, `-P`, and auto-assigned host ports.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--publish`, `--expose`, and container networking.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `EXPOSE` for TCP/UDP.
- [Docker Docs — Docker networking overview](https://docs.docker.com/engine/network/): container connectivity, drivers, and published ports.
- [Docker Docs — Compose services/ports](https://docs.docker.com/reference/compose-file/services/): short/long `ports` syntax and protocol, `expose`, network mode.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service DNS and host port vs. container port differences.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): why `-p` does not apply.
