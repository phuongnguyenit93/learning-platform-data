# Ports and Access

## Distinguishing Application Binding to `127.0.0.1` vs. `0.0.0.0` Inside a Container

When running applications with Docker Compose, a very common error is **the container is running, internal healthchecks may pass, yet the host machine or another service still cannot reach the API**. Beginners often change ports under **ports** or try publishing the port to every host address without fixing the issue. The cause may lie directly in **which IP address the application process is listening on inside the container**.

The following two setups look similar yet behave very differently:

- Application binds **127.0.0.1:8000**: listens only on the **IPv4 loopback of the container's own network namespace**.
- Application binds **0.0.0.0:8000**: listens on **all local IPv4 addresses of the container**, including loopback and the Docker-attached network interface address.

In the **DEVOPS_DOCKER_COMPOSE** module, the goal is to declare and operate multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, and secrets, building reproducible development or integration-testing stacks. This lesson focuses on the **access and ports** layer, explaining the relationship between process bind address, internal Compose networking, and host port mappings. You will run a lab with two identical APIs differing only in **BIND_HOST**, observe states, run DNS/TCP checks, and fix the error at the right place.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **127.0.0.1**, **0.0.0.0**, a container's private IP, and a host address.
2. Explain why **localhost** inside a container is neither **localhost** on the host machine nor in another container.
3. Read **ports: "HOST_IP:HOST_PORT:CONTAINER_PORT"** and separate the host side from the container side.
4. Predict whether a service is reachable from the host and same-network containers when the application binds **127.0.0.1** or **0.0.0.0**.
5. Diagnose the case where a **container is healthy yet the published port does not work**.
6. Fix the application configuration properly instead of mistakenly widening host publishing to **0.0.0.0**.
7. Apply the principle of **publishing only genuinely required ports**, keeping data and secrets controlled across multi-service stacks.

### 2. Bind Address Belongs to the Process, Not Compose

When a server process starts, it calls the operating system to **bind** a socket to an address and a port. In a container using standard bridge networking, the process has its own network namespace, containing its loopback and one or more interfaces provisioned by Docker.

| Server inside container | IPv4 listening scope | Reachable from same container | Reachable from another container on same network |
|---|---|---|---|
| **127.0.0.1:8000** | Only that container's loopback | Yes, when calling **127.0.0.1:8000** | **No**, because packets arrive at the container's network IP, not loopback |
| **0.0.0.0:8000** | All local IPv4 addresses of the container | Yes | **Possible**, if sharing a network, routing is valid, and server is healthy |
| **Container's private IP:8000** | One specific container interface/IP | Depends on caller path | Possible from the network holding that interface, though IP can change on recreate |

**0.0.0.0 is a wildcard address for binding sockets**, not a target address clients should call. To connect, clients use the **service name**, **network alias**, a routable IP, or **host:published-port** depending on caller location. Never configure **http://0.0.0.0:8000** as the target hostname for a dependent service.

**127.0.0.1** is IPv4 loopback. In each separate network namespace, **127.0.0.1** points to that namespace itself:

- On the **host machine**, **127.0.0.1** points to the host.
- Inside container **api**, **127.0.0.1** points to container `api`.
- Inside container **worker**, **127.0.0.1** points to container `worker`, **not** container `api`.

Thus, when a worker calls the API via **api:8000**, Docker DNS resolves **api** to the endpoint address on the shared network. If the API process binds only **127.0.0.1:8000**, connections to that endpoint IP are normally refused, even while the API still serves requests sent to loopback from inside the API container itself.

### 3. Three Layers to Separate When Assessing Reachability

Consider three layers:

~~~mermaid
flowchart LR
    Host["Host machine<br/>127.0.0.1:8082"] --> Publish["Docker publish port<br/>8082 → 8000"]
    Publish --> Interface["Network IP of container api:8000"]
    Peer["Container worker<br/>api:8000"] --> Interface
    Interface --> Listener{"Is the app listening on that network IP?"}
    Listener -->|"BIND_HOST=0.0.0.0"| OK["Accepts connection"]
    Listener -->|"BIND_HOST=127.0.0.1"| FAIL["Does not accept connections on that interface"]
~~~

1. **Application bind:** where does the server inside the container open its socket? This is governed by **BIND_HOST** or the equivalent framework parameter.
2. **Container networking:** do the containers share a user-defined network, and does the service name resolve to the right address?
3. **Host port publishing:** does Docker publish **HOST_IP:HOST_PORT** to **CONTAINER_PORT** for host access?

Success at an upper layer does not guarantee lower layers are right. For example, **docker compose ps** may report port mapping **127.0.0.1:8082->8000/tcp**, while the process inside only listens on **127.0.0.1:8000**; Docker has port-forwarding rules in place, yet the process is not listening on the container interface's target IP.

**A published port does not create a new listener inside the container.** Docker only sets up forwarding to the container port. The server must still listen on an address reachable by that forwarding path.

### 4. Reading Compose `ports` Syntax Accurately

Suppose service **api** has:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8082:8000"
~~~

Three components of that string:

~~~text
127.0.0.1 : 8082 : 8000
│           │      │
│           │      └── target port INSIDE the container
│           └───────── published port on the host
└───────────────────── bind IP address on the host
~~~

**127.0.0.1 on the left is the host's address**, not a setting telling the in-container app to bind loopback. Changing it to **0.0.0.0** only alters the scope of the port published on the host:

~~~yaml
ports:
  - "0.0.0.0:8082:8000"
~~~

This configuration typically makes the host port listen on all applicable IPv4 interfaces, potentially allowing access from other devices via the host's network IP if firewalls, routes, and the environment permit. **It does not fix an app binding the wrong 127.0.0.1 inside the container**, and it can introduce unnecessary security risks.

If **HOST_IP** is omitted:

~~~yaml
ports:
  - "8082:8000"
~~~

Docker normally publishes the host port on the Engine/network's default addresses; in many configurations that means all applicable host addresses. For local labs, declaring **127.0.0.1:8082:8000** is clearer.

With long-form syntax, the equivalent is:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - target: 8000
        published: "8082"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

| Field | Meaning |
|---|---|
| **target** | Port of the process inside the container |
| **published** | Port on the host |
| **host_ip** | Host IP address used for publishing |
| **protocol** | **tcp** or **udp** per the service |

All examples in this lesson use **TCP**. For UDP, connectivity testing and application behavior differ from TCP; never use **curl HTTP/TCP** to verify a UDP service.

**Always quote port mapping strings** to avoid ambiguity when YAML parses colon-containing syntax.

### 5. Distinguishing `ports`, `expose`, and `EXPOSE`

Commonly confused mechanisms:

| Mechanism | Where written | Purpose | Changes the server's bind address? |
|---|---|---|---|
| **ports** | **compose.yaml** under service | Publishes container port through a host port | **No** |
| **expose** | **compose.yaml** under service | Documents container ports used internally; does not publish to host | **No** |
| **EXPOSE 8000** | **Dockerfile** | Metadata describing the port the image intends to use | **No** |
| **BIND_HOST=0.0.0.0** or server equivalent | **Application process** config | Tells the app to listen on all local IPv4 interfaces | **Yes** |
| **networks** | **compose.yaml** under service | Determines which networks the container joins | **No** |

On standard user-defined networks, containers can connect to ports a process listens on **even when neither `expose` nor `ports` is declared**. **expose** is not a firewall or security ACL. To isolate services, configure network membership, application permissions, authentication, firewalls, and secrets appropriately.

For instance, a **postgres** database can serve an API on the same network via **db:5432** without **publishing 5432 to the host**. Still, the database process must listen on an interface reachable by the API. That is the exact same principle as our lesson's API.

### 6. Full Lab: Two APIs, Same Dockerfile, Different Bind Addresses

We create a three-service stack:

- **loopback**: Python HTTP server binding **127.0.0.1:8000** inside the container, publishing **127.0.0.1:8081:8000** to the host.
- **reachable**: Python HTTP server binding **0.0.0.0:8000** inside the container, publishing **127.0.0.1:8082:8000** to the host.
- **client**: Python container on the same network to actively call **loopback:8000** and **reachable:8000**.

Both **loopback** and **reachable** use the **same Dockerfile** and the **same source code**. The only difference altering network reachability is **BIND_HOST**. The lab uses host ports 8081 and 8082 to observe both side by side without port conflicts.

#### 6.1. Prerequisites

Requires a running Docker Engine, Docker Compose v2, initial Internet connectivity to pull the base image, a terminal, and an editor. Host TCP ports **8081** and **8082** must be free.

Create directory:

~~~text
container-bind-lab/
├── compose.yaml
└── app/
    ├── Dockerfile
    ├── .dockerignore
    └── server.py
~~~

Run all **docker compose** commands in this lesson from **container-bind-lab**.

#### 6.2. Write an HTTP Server with a Configurable Bind Address

Create **app/server.py**:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND_HOST = os.environ.get("BIND_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        if self.path == "/health":
            payload = {"status": "ok"}
        else:
            payload = {
                "service": os.environ.get("SERVICE_LABEL", "unknown"),
                "bind_host": BIND_HOST,
                "port": PORT,
                "client_address": self.client_address[0],
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Starting server at {BIND_HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((BIND_HOST, PORT), Handler).serve_forever()
~~~

The decisive line is:

~~~python
ThreadingHTTPServer((BIND_HOST, PORT), Handler).serve_forever()
~~~

If **BIND_HOST=127.0.0.1**, Python opens a socket on the container's loopback. If **BIND_HOST=0.0.0.0**, Python opens an IPv4 wildcard socket, so requests arriving at the container's network interface IP can be handled.

The **client_address** field is for observation only; the address seen by the app may be affected by Docker NAT/proxying and is not guaranteed to be the user machine's original IP. Never use this field as proof of client identity.

Create **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY server.py .

EXPOSE 8000
CMD ["python", "-u", "server.py"]
~~~

Create **app/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

The lab uses the Python standard library, so no extra dependencies are needed. **EXPOSE 8000** only provides metadata; it neither publishes a port nor chooses the bind address.

#### 6.3. Declare `compose.yaml`

~~~yaml
name: container-bind-lab

services:
  loopback:
    build:
      context: ./app
    environment:
      BIND_HOST: "127.0.0.1"
      PORT: "8000"
      SERVICE_LABEL: "loopback-only"
    ports:
      - "127.0.0.1:8081:8000"
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  reachable:
    build:
      context: ./app
    environment:
      BIND_HOST: "0.0.0.0"
      PORT: "8000"
      SERVICE_LABEL: "all-ipv4-interfaces"
    ports:
      - "127.0.0.1:8082:8000"
    networks:
      - lab_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  client:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - lab_net

networks:
  lab_net:
~~~

**Read this table before running**:

| Setting | Service `loopback` | Service `reachable` |
|---|---|---|
| **BIND_HOST** inside container | **127.0.0.1** | **0.0.0.0** |
| **PORT** server listens on | **8000** | **8000** |
| Published host port | **127.0.0.1:8081** | **127.0.0.1:8082** |
| DNS name on shared network | **loopback** | **reachable** |
| Healthcheck endpoint inside own container | **127.0.0.1:8000/health** | **127.0.0.1:8000/health** |
| Expected from container `client` | **Cannot connect via loopback:8000** | **Connects via reachable:8000** |
| Expected from host via published port | **Cannot connect via 8081** | **Connects via 8082** |

Notably, **both healthchecks call localhost inside their own containers**, so both can report **healthy**, even though `loopback` cannot receive traffic from the network. This demonstrates that a **healthcheck proves only what the check actually tests**, not reachability from other clients.

**Why does `client` have no `ports`?** Container **client** only runs test commands from inside the Docker network. To call **reachable:8000**, it needs no port published to the host.

**Why is `depends_on` omitted?** The goal is to separate network and bind state cleanly; we will wait for the servers via **ps/logs** before testing. **depends_on** can help startup ordering, but does not alter which address a server listens on.

### 7. Start and Observe Results

From **container-bind-lab**:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps
docker compose logs --tail=30 loopback reachable
~~~

**Expectations:**

- **config --quiet** reports no schema errors.
- **config --services** lists **loopback**, **reachable**, and **client**.
- **up -d --build** builds the two service images from the same Dockerfile and creates the containers.
- **loopback** logs show **Starting server at 127.0.0.1:8000**.
- **reachable** logs show **Starting server at 0.0.0.0:8000**.
- Once healthchecks run, **loopback** and **reachable** can **both be healthy**.

If **client** has exited because sleep expired, start it again with **docker compose up -d client** before running **exec** commands.

### 8. Verify from the Host Machine

On the host with **curl** installed, test both published ports:

~~~bash
curl -i --max-time 4 http://127.0.0.1:8081/
curl -i --max-time 4 http://127.0.0.1:8082/
~~~

Expected results in a standard bridge network setup:

| Target on host | Expectation | Explanation |
|---|---|---|
| **127.0.0.1:8081** | **Fails**: connection reset/refused or timeout depending on forwarding | Docker publishes to `loopback` container's network IP, where the server is not listening |
| **127.0.0.1:8082** | **HTTP 200**, JSON with **"bind_host": "0.0.0.0"** | `reachable` server is listening on the container's network interface |

Example successful response:

~~~json
{
  "service": "all-ipv4-interfaces",
  "bind_host": "0.0.0.0",
  "port": 8000,
  "client_address": "172.x.x.x"
}
~~~

The address in **client_address** is illustrative and not fixed. On Windows PowerShell, use **curl.exe** if **curl** is not the standard curl binary.

**Do not conclude port 8081 was not published just because curl failed.** Compose may have created the host port mapping fine; the failure is that the listener is not accepting requests on the target interface. Read **docker compose ps** and server logs to confirm the two distinct layers.

If results differ from expectations, check your Docker Engine/OS, proxies/firewalls, and whether curl actually hit the right port. This lab assumes standard bridge networking, not **network_mode: host**.

### 9. Verify from Another Container

Container **client** shares network **lab_net** with both servers. First check DNS:

~~~bash
docker compose exec client python -c "import socket; print(socket.gethostbyname('loopback'))"
docker compose exec client python -c "import socket; print(socket.gethostbyname('reachable'))"
~~~

Both commands are expected to return valid internal IPs. That proves **service names resolved**, though it does not yet prove a process accepts connections on port 8000.

Check TCP using Python's **socket.create_connection**:

~~~bash
docker compose exec client python -c "import socket; s=socket.create_connection(('reachable',8000),timeout=3); print('TCP reachable OK'); s.close()"
~~~

Expected: **TCP reachable OK**.

Next:

~~~bash
docker compose exec client python -c "import socket; s=socket.create_connection(('loopback',8000),timeout=3); print('TCP loopback OK'); s.close()"
~~~

**This command is expected to fail** with a connection error such as **ConnectionRefusedError** or a timeout, because `client` sends TCP packets to the `loopback` container's network IP, while the `loopback` server listens only on its own **127.0.0.1**.

Send an HTTP request to `reachable`:

~~~bash
docker compose exec client python -c "import urllib.request; print(urllib.request.urlopen('http://reachable:8000/', timeout=3).read().decode())"
~~~

Expected is JSON with **"service": "all-ipv4-interfaces"**.

You can also try HTTP to **http://loopback:8000/** from `client` and observe the failure; nothing turns **loopback** into **container `loopback`'s own `127.0.0.1`** inside `client`. The name **loopback** resolves to the service endpoint IP, not the listening process's loopback address.

### 10. Why Can an In-Container Healthcheck Be Misleading?

Try an HTTP request from **inside container `loopback` itself**:

~~~bash
docker compose exec loopback python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3).read().decode())"
~~~

This is expected to **succeed**, returning JSON with **"bind_host": "127.0.0.1"**. Because the command runs in the same container as the server, the container's IPv4 loopback points to itself.

This explains why the healthcheck:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
~~~

can mark the container **healthy**, even though requests from outside the container cannot get in.

**Two different questions:**

- **Does the app serve local requests inside the container?** A localhost-style healthcheck confirms this.
- **Does the app serve requests from the network clients use?** This requires a probe from another container or an end-to-end test over the actual access path.

If a healthcheck needs to catch wrong interface binds, you can craft a probe targeting the container's network IP or run an end-to-end check from a probe service. However, no simple internal healthcheck automatically proves that every path from the host, load balancer, or external network works.

**Do not remove healthchecks upon discovering this limitation.** Understand what each probe measures and add integration tests at real access points when needed.

### 11. Fix the Issue by Changing the Bind Address Inside the Application

Lab scenario: you want service **loopback** to also accept requests from the host at **127.0.0.1:8081** and from container **client** at **loopback:8000**.

Change service **loopback** in **compose.yaml** from:

~~~yaml
environment:
  BIND_HOST: "127.0.0.1"
  PORT: "8000"
  SERVICE_LABEL: "loopback-only"
~~~

to:

~~~yaml
environment:
  BIND_HOST: "0.0.0.0"
  PORT: "8000"
  SERVICE_LABEL: "loopback-fixed"
~~~

Keep the port mapping unchanged:

~~~yaml
ports:
  - "127.0.0.1:8081:8000"
~~~

Validate and apply:

~~~bash
docker compose config --quiet
docker compose up -d loopback
docker compose ps
curl -i --max-time 4 http://127.0.0.1:8081/
docker compose exec client python -c "import urllib.request; print(urllib.request.urlopen('http://loopback:8000/', timeout=3).read().decode())"
~~~

**Expected:** both requests succeed and return **"bind_host": "0.0.0.0"**.

Why is **docker compose up -d loopback** right here? **BIND_HOST** is a runtime environment variable. Changing a value under **environment** alters container configuration; Compose detects this and recreates the matching container. **--build** is not needed when only changing environment variables without modifying source code or the Dockerfile. To explicitly force container recreation in the lab to ensure the new environment applies, run:

~~~bash
docker compose up -d --force-recreate loopback
~~~

**Do not run only `docker compose restart loopback`** and expect the new environment variable to appear: restarting an existing container does not refresh the environment set passed when the container was created.

If a service uses named volumes, recreating the container preserves the volumes per declared mounts; data stored only in the old container's writable layer can be lost. Never run **down -v** to fix a bind address error.

### 12. What Happens If You Only Change `HOST_IP` in `ports`?

Keep the `loopback` server bound to **127.0.0.1** inside the container and try changing Compose from:

~~~yaml
ports:
  - "127.0.0.1:8081:8000"
~~~

to:

~~~yaml
ports:
  - "0.0.0.0:8081:8000"
~~~

This change tells Docker that host port **8081** may be published on all applicable IPv4 host interfaces. It **does not change the application's `BIND_HOST`**. In standard bridge networking, the application still will not receive requests forwarded to the container's network IP.

This is a dangerous “fix”: it **can widen host port exposure without solving the root cause**. Moreover, if you later fix the app to bind **0.0.0.0**, the broadly published host port could immediately become reachable from other devices depending on firewalls and networks.

**Keep two decisions separate:**

1. **Where does the server inside the container listen?** For services that must be called by other containers or via published ports, typically use **0.0.0.0** for IPv4 in the bridge model.
2. **Who does the host allow through the published port?** For labs on a personal machine, prefer **127.0.0.1:HOST_PORT:CONTAINER_PORT**; publish to broader interfaces only after reviewing requirements and security.

**There is no contradiction in having the app bind `0.0.0.0` inside the container while Docker publishes only `127.0.0.1` on the host.** That is in fact the right combination for many local dev labs: the server accepts connections on the internal container network, while the host avoids unintentionally exposing the port to external networks.

### 13. Common Framework Configurations

Each framework passes its listen host differently, though the socket principle is identical.

| Technology | Loopback-only config (unsuitable when access from outside the container is needed) | Typical container service config |
|---|---|---|
| **Python http.server** | **python -m http.server 8000 --bind 127.0.0.1** | **python -m http.server 8000 --bind 0.0.0.0** |
| **Flask development server** | **app.run(host="127.0.0.1", port=5000)** | **app.run(host="0.0.0.0", port=5000)** |
| **Uvicorn/FastAPI** | **uvicorn app:app --host 127.0.0.1 --port 8000** | **uvicorn app:app --host 0.0.0.0 --port 8000** |
| **Gunicorn** | **gunicorn --bind 127.0.0.1:8000 app:app** | **gunicorn --bind 0.0.0.0:8000 app:app** |
| **Node.js HTTP server** | **server.listen(3000, "127.0.0.1")** | **server.listen(3000, "0.0.0.0")** |

These are examples of configuring listen addresses, **not guidance to run Flask's development server in production**. Real environments require an appropriate production server/runtime, graceful shutdown handling, resource limits, logging, monitoring, TLS/ingress, and authentication.

**Not every framework uses the same default.** Read startup logs and actual runtime configs; do not assume an app listens on **0.0.0.0** merely because the Dockerfile has **EXPOSE** or Compose has **ports**.

### 14. Without Publishing Ports, Can Other Services Still Connect?

Yes, when both sit on the same Docker network and the server listens on an appropriate target IP.

Example:

~~~yaml
services:
  api:
    build: ./app
    environment:
      BIND_HOST: "0.0.0.0"
      PORT: "8000"
    networks:
      - backend

  worker:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    networks:
      - backend

networks:
  backend:
~~~

Neither service has **ports**. Still, from **worker** you can call **http://api:8000/** if the API is running and shares the network, because internal communication **does not go through host-published ports**.

This reduces exposure: databases, caches, and internal APIs usually do not need to be published to the host. However, **sharing a network does not equal full security**; control network membership and protect applications with authentication/TLS/secrets where appropriate.

If the API binds only **127.0.0.1** in this example, `worker` still cannot reach **api:8000** despite sharing **backend**. Thus, lacking **ports** is not the cause of failure in that case either.

### 15. Debugging from the Right Place

When a request from the host fails, do not start by changing all the ports. Diagnose in order:

1. **Check Compose configuration:** does **docker compose config --quiet** pass? How are **ports**, **environment**, and networks declared?
2. **Check containers:** does **docker compose ps** report running/healthy or exited? How do published ports look?
3. **Read application logs:** does **docker compose logs --tail=80 api** show the app listening on **127.0.0.1** or **0.0.0.0**, and on which port?
4. **Test inside the container itself:** call **http://127.0.0.1:CONTAINER_PORT/**. If that fails, the app may not be running or is listening on the wrong port.
5. **Test from a container on the same network:** call **http://SERVICE:CONTAINER_PORT/** or TCP-connect to the service name. If local works yet the peer fails, check **bind address** and network membership.
6. **Test from the host machine:** call **http://HOST_IP:HOST_PORT/**. If the peer works yet the host fails, check **ports**, host firewall, proxy, Docker Engine, and port conflicts.
7. **Test from another machine** only when external publishing is actually required and appropriate security controls are in place.

Quick reference table:

| Symptom | Possible cause | Check and action |
|---|---|---|
| **curl localhost** inside API succeeds, yet **curl api:8000** from worker fails | API binds **127.0.0.1** only | Check logs/app bind host; switch to **0.0.0.0** to accept network traffic |
| **docker compose ps** reports **healthy** yet host cannot connect | Healthcheck only calls loopback inside container | Test from peer/host; check bind address and port mapping |
| **Connection refused** from peer while DNS returns IP | Right service name, no listener on network IP/port, or app not ready | Check socket bind, port, logs, and readiness |
| **Name or service not known** | Wrong service name/alias or not sharing a network | Check **services**, **networks**, DNS from client; no need to touch **ports** yet |
| **port is already allocated** on **up** | Host port already held by another process/container | Stop the right process or change **HOST_PORT**; do not arbitrarily change **CONTAINER_PORT** |
| Host **127.0.0.1:8082** works while other machines cannot connect | Port intentionally bound to host loopback | Usually intended for dev; if remote access is needed, design host bind/firewall intentionally |
| API binds **0.0.0.0** yet worker still cannot connect | Different networks, wrong name/port, process error, or blocked by another policy | Check membership, DNS, TCP, healthcheck, and logs |
| **docker compose restart** does not apply new `BIND_HOST` | Restart does not recreate container config | Run **docker compose up -d SERVICE** to apply changes or force recreate if needed |
| Host publishes **8082:8000** while app listens on 9000 | **CONTAINER_PORT** mismatches app port | Fix mapping to match the port actually listening, or adjust app port |
| Changed only **EXPOSE** in Dockerfile yet access still fails | **EXPOSE** controls neither listen sockets nor port publishing | Fix server bind/port and **ports** per topology |
| Docker Desktop/WSL access behaves differently than Linux host | Environment forwarding or specialized network layer | Check the exact host/VM/WSL address, Docker context, and firewall before concluding |

**Example of fixing the wrong layer:** If **loopback** binds **127.0.0.1:8000**, changing **8081:8000** to **8083:8000** only changes the host port; the listener problem remains. To fix it, change **BIND_HOST** inside the application first.

### 16. IPv4, IPv6, and Network Mode Scope to Understand

This lab intentionally uses IPv4. Some cases fall outside the standard setup:

- **0.0.0.0** is the **IPv4** wildcard. It does not guarantee the app also listens on IPv6. The IPv6 wildcard address is normally **::**, and dual-stack behavior depends on OS, socket flags, and framework.
- **127.0.0.1** is IPv4 loopback; **::1** is IPv6 loopback. If a client queries **localhost**, the resolver may choose IPv6 or IPv4 depending on the environment. When troubleshooting, test **127.0.0.1** explicitly, as in this lab.
- **network_mode: host** (where supported) makes the container share the host's network namespace rather than using an isolated bridge; loopback semantics and port publishing differ. Do not apply this bridge-lab expectation table to host networking configs.
- **Docker Desktop, WSL, rootless Docker, NAT environments, reverse proxies, or Docker proxies** can introduce additional forwarding layers. Verify from a client in the right position and inspect Engine settings; never treat illustrative IPs or exact TCP error strings as invariant.

These differences do not alter the core principle: **the address the process binds** and **the address Docker publishes on the host** are two independent settings that must be verified separately.

### 17. Security: `0.0.0.0` Inside a Container Does Not Mean Public on the Internet

An app binding **0.0.0.0** means it listens on the **container's** IPv4 interfaces. That **does not automatically create a published port on the host**. However:

- Containers sharing a network with the service can reach it if protocol and policy allow.
- With **ports: "0.0.0.0:8082:8000"** or a mapping without a host IP limit, the service can appear on applicable host interfaces; inspect firewalls, LAN, cloud security groups, and Engine version.
- **ports: "127.0.0.1:8082:8000"** is usually a sound choice for local labs because it restricts host access to loopback. Still, it is no substitute for authentication, authorization, firewalls, and network controls. Different versions/network modes can have exceptions; do not treat host-loopback binding as an absolute security guarantee.
- Attach services only to the networks they need. Do not publish databases/caches to the host when other services can use service names on internal networks.
- Never place passwords/tokens in URL query strings or diagnostic endpoint responses. Environment variables can appear in configs/logs/container metadata; sensitive data should use proper secrets mechanisms with protected source files.
- Fixing bind configs does not replace healthchecks, backup/restore for named volumes, or image upgrade plans when operating stateful stacks.

In a real example with an Nginx reverse proxy, internal APIs can bind **0.0.0.0** inside their containers so the proxy connects by service name, while **only the proxy** publishes a port to the host. This layout minimizes public entry points while still letting services communicate internally.

### 18. Practice Exercises

**Exercise 1 — Predict Reachability.** Suppose two containers **api** and **worker** share a Compose network; API has:

~~~yaml
environment:
  BIND_HOST: "127.0.0.1"
ports:
  - "127.0.0.1:8080:8000"
~~~

The server actually listens on **127.0.0.1:8000** inside the container. Predict outcomes from **api itself**, from **worker** calling **api:8000**, and from the host calling **127.0.0.1:8080**. Answer in standard bridge networking: **local `api` succeeds**; **`worker` fails**; **host via published port fails**.

**Exercise 2 — Fix Both Layers Properly.** To let the host access only on loopback while `worker` also calls the API by service name, what configuration works? Answer:

~~~yaml
environment:
  BIND_HOST: "0.0.0.0"
ports:
  - "127.0.0.1:8080:8000"
~~~

The app listens on the container's IPv4 interfaces, while Docker publishes the host port only via loopback for the lab.

**Exercise 3 — Is a Healthcheck Enough?** Both lab APIs can be **healthy**, yet only **reachable** works from the host. Explain what the healthcheck is measuring and design an additional integration test from **client** to verify the real network path.

**Exercise 4 — Diagnose Wrong Port.** An API inside its container binds **0.0.0.0:9000**, while Compose publishes **8080:8000**. State why it fails and two intentional fixes. Answer: change the mapping to **8080:9000** or configure the app to listen on port **8000**.

**Exercise 5 — No `ports` Needed.** Services **web** and **database** share a network; `web` needs **database:5432**, and `database` needs no host access. Must you declare **ports: "5432:5432"** on `database`? Answer: **no**; what matters is that `database` listens on an appropriate network interface and `web` has the right network/hostname.

**Exercise 6 — Self-Verify the Fix.** In the lab, change `BIND_HOST` of `loopback` to **0.0.0.0** and run **docker compose up -d loopback**. Capture/record evidence: startup logs, **curl 127.0.0.1:8081** output, **docker compose exec client** calling **loopback:8000**, and **docker compose ps** status.

**Exercise 7 — Distinguish Exposure Levels.** Compare host mappings **127.0.0.1:8080:8000** and **0.0.0.0:8080:8000** when the in-container server binds properly. State the risk of the second mapping and why choosing **0.0.0.0** inside the container does not automatically require the second mapping.

### 19. Pre-Completion Checklist

- [ ] I know **localhost inside a container** differs from **localhost on the host**.
- [ ] I can distinguish a server binding **127.0.0.1** vs. **0.0.0.0** inside a container's network namespace.
- [ ] I can read **HOST_IP:HOST_PORT:CONTAINER_PORT** and do not confuse `HOST_IP` with the app's `BIND_HOST`.
- [ ] I have proved an API bound to loopback is reachable from the container itself yet unreachable by service name over the network.
- [ ] I have proved an API bound to `0.0.0.0` is reachable from peers and from the appropriate published host port.
- [ ] I understand why a **localhost healthcheck** can report healthy even when real access paths fail.
- [ ] I know **ports**, **expose**, and Dockerfile **EXPOSE** do not change the server listener.
- [ ] I do not publish databases/caches unnecessarily and do not blindly widen host ports to all interfaces while troubleshooting.
- [ ] I know how to use **config**, **ps**, **logs**, DNS, and TCP tests in diagnostic order.
- [ ] I know changing **environment** may require recreating the container; **restart** does not apply updated configuration.
- [ ] I have accounted for IPv4/IPv6, network modes, and Docker Desktop/WSL specifics when results differ from the lab.
- [ ] I distinguish access errors from volume data, secret, or dependency errors.

Once finished with the experiment, tear down the project:

~~~bash
docker compose down
~~~

This lab uses no named volumes. In other projects holding persistent data, **docker compose down** preserves named volumes by default; **never run `down -v`** just to fix or test a bind address error, as it can erase data that must be kept.

**Expected outcome:** You can quickly determine where a service is listening, understand why a published port alone is not enough for clients to connect, and choose the right combination of **application binding `0.0.0.0` inside the container** with **restricted host port publishing**. This skill helps build multi-service Compose stacks that are easy to wire, testable, free of unnecessary port exposure, and faster to troubleshoot.
