# Application Listening on Loopback vs. All Interfaces Inside a Container

A very common Docker issue is: **the container is running, the application inside responds when accessed at `127.0.0.1`, `docker ps` shows the port mapping, yet calling the API from the host or another container returns `Connection refused`**. The root cause often lies not in the Dockerfile, firewall, or DNS, but in the IP address **the application chooses to listen on**.

On Linux, a TCP/UDP application can bind a socket to a specific address:

- `127.0.0.1`: the loopback interface **of the exact network namespace** running the app.
- `0.0.0.0`: **all local IPv4 addresses** inside that network namespace (wildcard bind).
- A specific address such as `172.x.x.x`: only a socket on that address, if it exists in the namespace.
- `::1` or `::`: IPv6 loopback or IPv6 wildcard respectively; dual-stack behavior must be tested separately.

**Containers on a bridge network normally have separate network namespaces.** Therefore, `127.0.0.1` inside a container is **not `127.0.0.1` on the host**, nor is it `127.0.0.1` of a neighboring container. In particular, declaring `EXPOSE` or `-p` **does not automatically change the address the application binds to**.

This lesson belongs to the **Ports and Connectivity** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Mastering listening addresses helps you write correct Dockerfiles and Compose configurations, test services prior to deployment, limit access scope, diagnose bridge networking failures, and avoid unintended port exposure when operating Docker Engine.

## 1. Three Easily Confused Addresses

Suppose container `web` has IP `172.18.0.2` on a user-defined bridge (illustrative IP) and the application uses TCP port `8000`.

| Application bind configuration | Meaning inside the container | Who can connect to that socket under normal network conditions? |
| --- | --- | --- |
| `127.0.0.1:8000` | Listens only on container IPv4 loopback | Processes in the **same network namespace** using `127.0.0.1:8000` |
| `0.0.0.0:8000` | Listens on all local IPv4 addresses of the container | Same namespace, plus hosts/containers with a route and permission to reach the container IP on port 8000 |
| `172.18.0.2:8000` | Listens on one specific IPv4 address of the container | Target `172.18.0.2:8000`; does not necessarily answer on loopback |
| `::1:8000` | IPv6 loopback (URL notation usually `[::1]:8000`) | Processes in the same namespace over IPv6 loopback |
| `[::]:8000` | IPv6 wildcard | Local IPv6 addresses; whether IPv4-mapped connections are accepted depends on socket and OS |

**`0.0.0.0` is not a destination IP for clients to call over the network.** It is a wildcard notation when the server **binds**. Clients must target a routable address such as service DNS, container IP, published host address, or `127.0.0.1` within the right namespace.

### 1.1. Which Network Namespace Does Loopback Belong To?

~~~mermaid
flowchart LR
    subgraph Host["Docker host"]
        H["Host loopback<br/>127.0.0.1"]
        subgraph NS1["Container web - network namespace A"]
            LA["lo: 127.0.0.1"]
            EA["eth0: 172.18.0.2"]
            APP["TCP server :8000"]
        end
        subgraph NS2["Container client - network namespace B"]
            LB["lo: 127.0.0.1"]
            EB["eth0: 172.18.0.3"]
        end
    end
    LB -.->|"localhost = client itself"| LB
    EB -->|"web:8000 → 172.18.0.2"| EA
    LA --> APP
    EA -.->|"Reachable only if server binds this address or wildcard"| APP
~~~

Each network namespace has its own interfaces, addresses, routes, and listening ports. Hence:

- Inside container `web`, calling `http://127.0.0.1:8000` calls **`web` itself**.
- Inside container `client`, the identical URL `http://127.0.0.1:8000` calls **`client` itself**, not `web`.
- From the host, `http://127.0.0.1:8000` reaches only port 8000 on the **host**, unless Docker has published/forwarded it to a container service per configuration.
- From container `client`, `http://web:8000` reaches service `web` via DNS on the **same user-defined Docker network**, provided the server listens on an address reachable from the network and policies permit it.

Network namespaces are a core container isolation mechanism; not every Docker mode isolates namespaces the same way. Section 10 covers `host` networking and shared namespaces.

### 1.2. Listening Configuration Is Not a Client Connection Target

On a server, `bind("0.0.0.0", 8000)` means accepting connections across suitable local IPv4 addresses. On a client, `http://0.0.0.0:8000` is **not a reliable service address** for real connections; pick loopback, DNS, or a concrete IP.

The same applies in framework configs:

~~~text
Server listen address = 0.0.0.0
Client destination    = http://web:8000 or http://127.0.0.1:18085
~~~

Keep these two configuration values separate: the server's **bind address** and the client's **endpoint address**.

## 2. Container Bind Address vs. Host Publish Address

Consider this command:

~~~bash
docker run -d \
  --name web-demo \
  -p 127.0.0.1:18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0 --directory /tmp
~~~

There are **two independent configuration levels**:

1. **Server inside the container:** `--bind 0.0.0.0` tells Python to listen on all IPv4 addresses of the **container** on port `8000`.
2. **Docker on the host:** `-p 127.0.0.1:18085:8000` publishes container port `8000` via **host loopback** on port `18085`.

~~~mermaid
flowchart LR
    HC["Client on Docker host<br/>127.0.0.1:18085"] --> HP["Published host port<br/>127.0.0.1:18085"]
    HP -->|"Docker forwards"| IP["Container eth0<br/>172.18.x.x:8000"]
    IP --> APP["Server bound to 0.0.0.0:8000"]
    OUT["Machine outside host"] -.->|"Not published on public host IP"| HP
~~~

In standard bridge environments, Docker handles port publishing via NAT/proxy or corresponding network rules. Traffic heading into the container is directed to the **container's network interface address**, rather than turning into a connection to `127.0.0.1` inside the container's namespace. Thus, an app bound only to `127.0.0.1` inside the container typically **does not receive connections** arriving via `-p`.

### 2.1. Comparing Four Configurations

| App bind | Docker publish | Host connection to published port | Connection from same-bridge container to IP/service name |
| --- | --- | --- | --- |
| `127.0.0.1:8000` | `-p 127.0.0.1:18085:8000` | **Typically fails** because app listens on container loopback only | **Typically fails** because destination is container bridge IP |
| `0.0.0.0:8000` | `-p 127.0.0.1:18085:8000` | Can succeed from host loopback | Can succeed via `web:8000` on same network |
| `0.0.0.0:8000` | `-p 18085:8000` | Can succeed via host addresses published by Docker | Can succeed via `web:8000` |
| `0.0.0.0:8000` | No `-p` | No host published port created; direct container-IP access still depends on topology | Can succeed on same bridge network if policy allows |

This table describes a **typical bridge network**. Firewalls, Docker network isolation, rootless networking, IP forwarding, Docker Desktop, IPv6, and daemon settings can alter packet paths. **Binding a server to `0.0.0.0` does not make a service reachable from the Internet by itself**; network routes, published ports, security policies, and firewalls are still involved.

### 2.2. Why Host-Side 127.0.0.1 and Container-Side 127.0.0.1 Differ

~~~text
-p 127.0.0.1:18085:8000       -> host bind address + host port + container port
python ... --bind 0.0.0.0      -> app bind address INSIDE the container
~~~

The two addresses sit in **two different network namespaces**. For a web app to serve containers on the same Docker network, it normally binds `0.0.0.0` **inside the container**, while publishing the port on **host loopback** if only users on the dev machine should reach it.

This pattern both works and limits public exposure during development:

~~~bash
docker run -p 127.0.0.1:18085:8000 IMAGE \
  SERVER_COMMAND --host 0.0.0.0 --port 8000
~~~

`IMAGE` and `SERVER_COMMAND` are placeholders. Server flag syntax depends on the framework; not every server uses `--host`.

### 2.3. `-p 18085:8000` Can Open on Multiple Host Interfaces

When host IP is omitted:

~~~bash
docker run -p 18085:8000 IMAGE
~~~

Docker Engine usually publishes on **all default-configured host interfaces** (typically `0.0.0.0`, and potentially IPv6). Consequently, others on the LAN or Internet may reach it if routes, firewalls, security groups, and network policies permit.

To restrict to the host during development, state explicitly:

~~~bash
docker run -p 127.0.0.1:18085:8000 IMAGE
~~~

This reduces access scope, yet **does not replace firewalls and authentication**. Depending on Docker version and network configuration, localhost publishing has edge cases; in high-security setups, test empirically both from another machine and at the firewall layer.

## 3. `EXPOSE` Does Not Make an Application Listen

In a Dockerfile:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "127.0.0.1"]
~~~

Even with `EXPOSE 8000`:

- `EXPOSE` is **metadata** indicating the expected port/protocol of the app.
- `EXPOSE` does not start a server, configure sockets, or change `127.0.0.1` to `0.0.0.0`.
- `EXPOSE` does not create a published port on the host.
- If the server binds only container loopback, `-p 18085:8000` will not make the service reachable from the host.

`docker run -P` can publish **ports declared with EXPOSE on the image** to automatically selected host ports, depending on backend and config. Even so, `-P` **does not change the bind address** inside the app.

### 3.1. TCP/UDP Ports and Matching Protocols

TCP and UDP are distinct protocols. By default `-p 18085:8000` uses TCP. If an app uses UDP, publish accordingly:

~~~bash
docker run -p 127.0.0.1:18123:8123/udp IMAGE
~~~

This line only shows syntax; **no specific UDP server** is included in this lesson. Changing the published protocol does not fix a wrong bind address; the app must also listen on the matching TCP/UDP protocol and IP version.

### 3.2. Do Not Confuse Bind Address with Client Target Address

An app may log:

~~~text
Listening on 0.0.0.0:8000
~~~

That means a wildcard socket is bound—**not that users should type `http://0.0.0.0:8000`**. A host client calls `http://127.0.0.1:18085` if published, while another container calls `http://web:8000` on the same Docker network.

## 4. Hands-On: Proving Loopback Accepts Only Internal Connections

This exercise uses the **built-in Python HTTP server inside the image**. No Dockerfile or extra files are required; the server simply serves the container's `/tmp` directory. It is for **learning**, not a production HTTP server.

Requirements: Docker Engine running Linux containers, Docker CLI access, `python:3.13-alpine` and `busybox:1.36` images, and host TCP port `18085` free. Commands follow Bash/Linux/macOS/WSL; on PowerShell you may need to adjust quoting in the `python -c` command.

### 4.1. Prepare a Dedicated Network for the Experiment

Verify no existing network or container from other work shares the names:

~~~bash
docker network inspect portbind-lab-005
docker ps -a --filter name=portbind-
~~~

If names collide with active work, **rename your lab resources consistently** instead of deleting someone else's resources.

Create a user-defined bridge:

~~~bash
docker network create portbind-lab-005
docker network inspect portbind-lab-005
~~~

A user-defined bridge enables Docker's internal DNS so containers on the same network can call each other by container/service name when configuration allows.

### 4.2. Phase A: Python Binds Only `127.0.0.1` Inside the Container

~~~bash
docker run -d \
  --name portbind-loopback-005 \
  --network portbind-lab-005 \
  -p 127.0.0.1:18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1 --directory /tmp
~~~

Test from **inside the container itself** using Python's standard library:

~~~bash
docker exec portbind-loopback-005 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3).status)'
~~~

Once the server is ready, output is:

~~~text
200
~~~

`200` confirms the server handles requests on **the container's loopback**. If the process just started and is not yet ready, check logs or retry once the server reports it has bound; an immediate startup race alone does not prove misconfiguration.

### 4.3. Same Request Called from the Host

On a machine able to reach the **host running the Docker daemon**:

~~~bash
docker ps --filter name=portbind-loopback-005
docker port portbind-loopback-005

curl -v --max-time 3 http://127.0.0.1:18085/
~~~

`docker port` may report the published port as:

~~~text
8000/tcp -> 127.0.0.1:18085
~~~

Yet `curl` from the host **typically fails**, because the server only listens on `127.0.0.1:8000` inside the container while Docker forwards to the **container's bridge IP**.

Some Docker Desktop setups, remote daemons, or specialized networks forward differently; this is the typical behavior to understand and verify on your actual platform. If the Docker daemon runs on a remote machine, `127.0.0.1` on your CLI laptop is **not** the daemon host's loopback, so host tests must run from the appropriate place or via an approved tunnel.

**Do not conclude a port works just because `docker ps` shows a mapping.** The mapping reflects publishing intent, not whether the application accepts requests at the target network address.

### 4.4. Test from Another Container on the Same Bridge

~~~bash
docker run --rm \
  --network portbind-lab-005 \
  busybox:1.36 \
  wget -qO- -T 3 http://portbind-loopback-005:8000/
~~~

On a user-defined bridge, `portbind-loopback-005` resolves to the server container's interface IP. Because the server did not bind that IP, the request **usually fails with connection refused or timeout** depending on network/firewalls.

Do not use `127.0.0.1:8000` inside the `busybox` container to call the web server: that URL points to the **`busybox` container itself**, never reaching the intended server.

### 4.5. Check Logs and Configuration

~~~bash
docker logs --tail 20 portbind-loopback-005

docker inspect portbind-loopback-005 \
  --format 'Ports={{json .NetworkSettings.Ports}}'

docker inspect portbind-loopback-005 \
  --format 'NetworkMode={{.HostConfig.NetworkMode}}'
~~~

Docker Engine info reveals port publishing and network mode, yet is **not the sole source showing which socket the server bound**. Combine per-address connectivity results with socket inspection inside the namespace if tools exist.

Clean up the Phase A container before reusing the host port:

~~~bash
docker rm -f portbind-loopback-005
~~~

## 5. Next Lab: Bind `0.0.0.0` and Verify from Three Vantage Points

Keep network `portbind-lab-005` and launch a new server differing only in its bind address:

~~~bash
docker run -d \
  --name portbind-all-005 \
  --network portbind-lab-005 \
  -p 127.0.0.1:18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0 --directory /tmp
~~~

### 5.1. From Inside the Container

~~~bash
docker exec portbind-all-005 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3).status)'
~~~

Expected output:

~~~text
200
~~~

Because the IPv4 wildcard includes the namespace's IPv4 loopback address, the internal check still works.

### 5.2. From the Host via Published Port

~~~bash
curl -fsS --max-time 5 http://127.0.0.1:18085/
~~~

Normally this receives an empty/directory-listing HTML page for `/tmp` with HTTP 200. Notice this is **host port 18085**, distinct from **container port 8000**. Binding `0.0.0.0` inside the container does not open port 8000 on the host by itself.

### 5.3. From Another Container on the Same Bridge

~~~bash
docker run --rm \
  --network portbind-lab-005 \
  busybox:1.36 \
  wget -qO- -T 5 http://portbind-all-005:8000/
~~~

The request typically succeeds because the server name resolves to the bridge IP of the container listening on `0.0.0.0:8000`.

**Key point:** The other container calls **container port 8000**, not published **host port 18085**. On a shared bridge network, container-to-container traffic normally needs no `-p`; port publishing mainly serves access from outside the Docker network via the host, subject to routing/policy exceptions.

### 5.4. Result Comparison

| Test | Server bound to `127.0.0.1` | Server bound to `0.0.0.0` |
| --- | --- | --- |
| `docker exec` calling `127.0.0.1:8000` | Succeeds | Succeeds |
| Host calling `127.0.0.1:18085` with publish | Typically fails | Typically succeeds |
| Other container calling `portbind-...:8000` | Typically fails | Typically succeeds |
| `docker port` shows mapping | Yes | Yes |
| Does the server gain auth/security automatically? | No; loopback bind limits reachability | No; add auth/policies as appropriate |

Wrap up the exercise:

~~~bash
docker rm -f portbind-all-005
docker network rm portbind-lab-005
~~~

Remove only resources created for this exercise. If Docker refuses to remove the network due to remaining endpoints, inspect and clean up only your lab containers; never run `docker network prune` on a shared host.

## 6. Docker Compose: Access by Service Name, Not Localhost

In Compose, services sharing the default network can typically call each other by **service name**. Example:

~~~yaml
services:
  web:
    image: python:3.13-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    ports:
      - "127.0.0.1:18086:8000"

  probe:
    image: busybox:1.36
    command:
      - wget
      - -qO-
      - http://web:8000/
~~~

**Distinguish three addresses:**

- `--bind 0.0.0.0`: Python opens the server across container `web`'s IPv4 addresses.
- `127.0.0.1:18086:8000`: Docker publishes host loopback port 18086 to container port 8000.
- `http://web:8000/`: service `probe` reaches `web` **via Docker DNS and the internal network**, not via host loopback/published port.

Run checks in sequence:

~~~bash
docker compose config
docker compose up -d web
docker compose ps
docker compose run --rm --no-deps probe
~~~

If `web` is not yet ready right after `up`, `probe` may fail on the first try. Inspect `docker compose logs web` and retry once `web` responds, or add controlled readiness/healthchecks. `depends_on` only orders startup per configured conditions and does not guarantee every service is ready.

From the Docker host, test:

~~~bash
curl -fsS http://127.0.0.1:18086/
~~~

Clean up the test project with `docker compose down`; run this only from **the exact Compose lab directory you created**.

### 6.1. What If You Change `--bind 127.0.0.1` in Compose?

If you change `web`'s command to:

~~~yaml
command: ["python", "-m", "http.server", "8000", "--bind", "127.0.0.1", "--directory", "/tmp"]
~~~

`probe` calling `web:8000` **usually fails**: DNS still resolves the name, TCP still reaches the container IP, yet the server listens only on loopback in `web`'s namespace. Host port `18086` can fail as well. This is a **bind address** error, not Compose DNS.

### 6.2. `expose` Does Not Mean Publish Port to Host

Compose has the attribute:

~~~yaml
services:
  web:
    image: python:3.13-alpine
    expose:
      - "8000"
~~~

`expose` documents intended ports for container/network communication, yet **does not publish a host port**. On a normal user-defined bridge, containers on the same network can reach listening app ports even without an `expose` entry; what determines connectivity is the server socket, routing, and access policy.

`expose` **does not start the server** and **does not convert loopback into wildcard**.

### 6.3. Published Host Port and Container Service Port Differ

Suppose Compose configures:

~~~yaml
ports:
  - "127.0.0.1:18086:8000"
~~~

Then:

| Where is the client? | Appropriate URL |
| --- | --- |
| On the Docker host | `http://127.0.0.1:18086` |
| In service `probe` on the same Docker network | `http://web:8000` |
| Inside container `web` itself | `http://127.0.0.1:8000` |
| From a device outside the host | Not reachable by default via this host-loopback port |

If Docker Engine runs remotely, loopback on the laptop differs from loopback on the daemon host. With Docker Desktop, VM forwarding can expose the host port to the desktop OS, though the actual IP/port must still be verified.

## 7. Frameworks Have Different Host/Bind Options

A common mistake is keeping a framework's **development default** inside a container, causing the app to listen only on loopback.

| Tool / runtime | Example for container networking | Note |
| --- | --- | --- |
| Python HTTP server | `python -m http.server 8000 --bind 0.0.0.0` | Demo only; Python `http.server` is not for production |
| Flask development server | `flask run --host=0.0.0.0 --port=5000` | Do not use the dev server in production |
| Uvicorn | `uvicorn main:app --host 0.0.0.0 --port 8000` | Requires Uvicorn installed and real ASGI module `main:app` |
| Node.js | `server.listen(3000, "0.0.0.0")` | In-app JS syntax, assuming `server` variable exists |
| Vite dev server | `vite --host 0.0.0.0` | Dev-only; be careful exposing dev tools on a network |
| Django development server | `python manage.py runserver 0.0.0.0:8000` | Not for production |
| Java/Spring Boot | `server.address=0.0.0.0` if required by config | Distinguish main HTTP port from management/actuator port |
| Go `net/http` | `http.ListenAndServe(":8080", handler)` | Empty host before `:` generally means wildcard per Go/OS |
| Nginx | `listen 80;` or explicit address | Depends on address/protocol in `listen` directive |

**Never copy flags blindly across frameworks.** Look up the **actual bind address** in your app config and inspect startup logs, listening sockets, or test connectivity from the right namespace.

If a server opens multiple listeners (API, metrics, admin, debug), **evaluate each listener individually**. For instance, public API binding `0.0.0.0` and management endpoint binding `127.0.0.1` is an intentional design; do not switch every endpoint to wildcard just because one port fails.

## 8. IPv4 Wildcard `0.0.0.0` Is Not IPv6 Wildcard `::`

These addresses fall into two different groups:

~~~text
127.0.0.1    IPv4 loopback
0.0.0.0      IPv4 wildcard
::1          IPv6 loopback
::           IPv6 wildcard
~~~

When an application binds `0.0.0.0:8000`, it listens on **IPv4**. That **does not prove** it accepts requests over IPv6.

For IPv6:

~~~text
http://[::1]:8000/
http://[2001:db8::10]:8000/
~~~

Square brackets are required in URLs to separate the IPv6 address from the port colon.

A socket bound to `::` supports IPv6 and, depending on kernel/socket `IPV6_V6ONLY` configuration, may or may not accept IPv4-mapped connections. **Do not rely on implicit dual-stack behavior** across environments.

### 8.1. Test IPv4 and IPv6 Separately

From a vantage point that can reach the target endpoint:

~~~bash
curl -4 -v http://127.0.0.1:18085/
curl -6 -v http://[::1]:18085/
~~~

These two commands are tests **only if the service is actually published/configured for IPv4 and IPv6 respectively**. Divergent results do not necessarily mean Docker is broken: the server may listen on IPv4 only, the host may publish IPv4 only, Docker IPv6 networking may be disabled, or firewalls may differ.

### 8.2. Do Not Misread DNS `localhost` Results

On some operating systems, `localhost` resolves to both `127.0.0.1` and `::1`. A client may try IPv6 first. If the server listens only on IPv4, connecting to `::1` fails while `127.0.0.1` succeeds.

During diagnosis, use **literal IPs and `curl -4/-6`** to separate IPv4/IPv6 issues before assuming the application failed.

## 9. A Healthcheck on `127.0.0.1` Can Be "Healthy" Yet Unreachable

A container may define a healthcheck like:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s \
  CMD wget -qO- http://127.0.0.1:8000/healthz || exit 1
~~~

If the image includes `wget` and the app provides `/healthz`, this healthcheck probes the **server from inside the same container**.

Strength: it verifies the process responds on loopback. Limitation: **a server bound only to `127.0.0.1` still passes this check**, even while the host or other containers cannot connect over the bridge network.

Therefore:

- **Internal liveness check:** is the server responding on loopback?
- **Readiness/connectivity check:** can clients on other networks actually call the intended endpoint?
- **External verification:** do published ports, ingress/load balancers, firewalls, TLS, and auth work?

These are **different questions**. Do not treat a single internal healthcheck as proof that the application is ready to serve external users.

### 9.1. Simulating a Real Client When Needed

In CI, you can spin up a helper container **on the same Docker network** to call `http://service:PORT/healthz`, or probe from the host via the published port. Sections 4–5 demonstrated this approach.

A reliable check determines:

1. Which network namespace does the client run in?
2. Which address does it use to connect (loopback, service DNS, host)?
3. Which actual IP address and port does the traffic reach?
4. Is the server bound to that address or a compatible wildcard?
5. Do firewalls, network policies, and authorization permit the traffic?

## 10. Special Network Modes Change What `localhost` Means

Earlier sections assumed containers use a **bridge network with separate namespaces**. Important exceptions exist.

### 10.1. `--network host`

On Linux Docker Engine using host networking:

~~~bash
docker run --rm --network host \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1 --directory /tmp
~~~

The container **shares the host's network namespace**, so `127.0.0.1` inside the container can be the host's loopback. Do not use `-p` as with bridge mode; published ports do not apply identically in host networking. This differs completely from the bridge networking table.

**Do not run the example command above on a production or shared host without authorization**, as it listens on a real host port and can collide with existing services. Docker Desktop supports host networking under specific versions/settings; never assume native Linux Engine behavior maps identically onto every Desktop install.

Host networking also reduces container network isolation, so assess privileges, ports, and firewalls according to the host model.

### 10.2. Sharing a Network Namespace Between Two Containers

Docker lets one container join another container's network namespace with a mode such as:

~~~bash
docker run --rm \
  --network container:TEN_CONTAINER_DICH \
  busybox:1.36 \
  wget -qO- http://127.0.0.1:8000/
~~~

If the target container runs a server bound only to `127.0.0.1:8000`, the helper shares the **same namespace** and can reach that loopback. This is a useful exception for debugging or intentional sidecar patterns; it does not prove two containers in **separate namespaces** can connect.

In Compose, `network_mode: "service:web"` shares a namespace where supported, though it is incompatible with certain port/network options. Never use a namespace-sharing helper container as your sole test when verifying reachability from **clients outside the namespace**.

### 10.3. Rootless Docker, Desktop, and Proxies

Rootless Docker or Docker Desktop may add port forwarding or virtualization layers beyond traditional bridge networking. The diagnostic questions stay the same: **where is the app bound, where does port forwarding route, and which namespace does the client originate from?**

When behavior diverges from examples, check Docker context, network driver, rootless mode, proxy/VM layers, and tool versions instead of assuming `127.0.0.1` has changed meaning for every container.

## 11. Security: How to Stay Reachable Without Over-Exposing

**Binding `0.0.0.0` inside a container** is usually required for services accepting traffic from other containers or via published ports, yet it does not require exposing the service to the Internet.

Layered controls serve distinct purposes:

| Layer | Example | Effect |
| --- | --- | --- |
| App bind address | `0.0.0.0:8000` inside container | Allows the server to accept packets arriving at container IPv4 interfaces |
| Host port binding | `-p 127.0.0.1:18085:8000` | Limits host-published endpoint to host loopback |
| Docker network isolation | Dedicated user-defined bridge for services | Narrows which containers have direct network access to the service |
| Firewall / security group | Rules on host, cloud, or router | Filters traffic reaching host/ports |
| Authentication / authorization | App tokens/sessions/mTLS | Controls who may invoke the API |
| TLS / proxy / ingress | Reverse proxy termination and routing | Protects transport, routing, and ingress policies |
| Runtime policy | Non-root user, cap drop, network policy, resource limits | Limits blast radius if the app is compromised |

### 11.1. Never Use `127.0.0.1` as a Substitute for Authentication

Binding loopback only **limits reachability by namespace**; it does not authenticate callers. Multiple processes can share a network namespace, and actors with sufficient host/container privileges can still connect.

An admin/debug service meant only for operators can bind loopback and be accessed via a controlled tunnel, yet should still enforce **authorization, auditing, and data protection** when risk warrants it.

### 11.2. Never Expose a Dev Server Publicly Just for Testing

Framework dev servers frequently enable debuggers, stack traces, auto-reload, or extra endpoints. Switching bind to `0.0.0.0` and publishing on all host interfaces **can expose non-production capabilities**.

During development, a pragmatic setup is:

~~~text
App inside container:  0.0.0.0:8000
Docker host publish:   127.0.0.1:18085 -> 8000
Client on host:        http://127.0.0.1:18085
Client on same bridge: http://web:8000
~~~

For production applications, use an appropriate server runtime, TLS/ingress, network restrictions, and required authentication; never run the exercise's Python `http.server` in production.

### 11.3. Verify Docker and Cloud Firewalls Empirically

Docker can manage packet filtering/NAT rules to implement published ports. On some systems, Docker rules interact with host firewall frontends in non-obvious ways. Therefore, **do not treat a firewall UI showing "closed" as sole proof that a published port is unreachable**.

If host-only access is required, bind host loopback, test from a separate machine/namespace, and apply firewalls/policies following the Docker documentation for that exact environment.

## 12. Common Troubleshooting Matrix

| Symptom | Possible cause | How to verify / fix |
| --- | --- | --- |
| Inside container `curl 127.0.0.1` works, on host fails | App binds container loopback only | Check app config/socket; bind `0.0.0.0` if bridge traffic is needed |
| `docker ps` shows `0.0.0.0:8080->8000/tcp`, requests fail | Docker published, but server not listening on right IP/port | Check logs, socket, internal `curl`, and container IP |
| Container B calls `localhost:8000` and misses A | `localhost` of B is B | Use service/container name on user-defined network |
| Container B calls `web:8000`, DNS not found | Not sharing user-defined network or wrong DNS/service name | `docker network inspect`, Compose service name |
| DNS `web` resolves, `Connection refused` | Socket not listening on bridge IP/port | Check bind address, running app, container port |
| `curl` from host to `127.0.0.1:18085` fails | Not published, container loopback bind, remote daemon, or app unready | `docker port`, `docker context show`, logs |
| Same-bridge container calls succeed without `-p` | Docker network allows direct container-to-container traffic | Normal; `-p` is primarily for host/external access |
| Used `EXPOSE`, no host port appears | `EXPOSE` is metadata only | Use `-p` or Compose `ports` when needed |
| Host port already taken | Another process/container bound same IP/port | Change host port, check listeners or `docker ps` |
| `localhost` fails while `127.0.0.1` succeeds | Client tried IPv6 `::1`, server listens IPv4 only | Test `curl -4/-6`, IPv6 sockets |
| `0.0.0.0` still unreachable from Internet | Not properly published, blocked by firewall/router/cloud, or NAT mismatch | Test layer by layer: host → LAN → external |
| Published `127.0.0.1`, LAN device cannot connect | Host port bound to loopback only | Expected for host-local only; consider authenticated ingress if LAN needed |
| Healthcheck healthy, host gets errors | Healthcheck calls internal loopback only | Add connectivity/readiness tests from same-network/host clients |
| `--network host` has unusual localhost behavior vs. bridge | Container shares host network namespace | Check `.HostConfig.NetworkMode`; do not apply bridge table |
| `--network container:...` reaches other container's loopback | Helper shares its network namespace | Normal; do not confuse with separate-namespace containers |
| Edited Compose `command --bind`, behavior unchanged | Old container not recreated/updated | `docker compose config`, run appropriate `up`, inspect real container |
| App listens on `::`, IPv4 fails | IPv6 socket has v6-only mode or different publishing | Check socket, `IPV6_V6ONLY`, IPv4/IPv6 networks |
| Remote Docker context, laptop `127.0.0.1` misses container | Published port lives on remote daemon host | Call right host or use controlled tunnel |

### 12.1. Step-by-Step Verification Workflow

~~~bash
# 1. Right Docker daemon?
docker context show
docker version

# 2. Container running? Which host ports published?
docker ps -a
docker port TEN_CONTAINER

# 3. Inspect container/image config and port bindings
docker inspect TEN_CONTAINER \
  --format 'NetworkMode={{.HostConfig.NetworkMode}}'

docker inspect TEN_CONTAINER \
  --format 'Ports={{json .NetworkSettings.Ports}}'

# 4. Inspect networks the container belongs to
docker inspect TEN_CONTAINER \
  --format 'Networks={{json .NetworkSettings.Networks}}'

# 5. Read startup logs, bind errors, and crashes
docker logs --tail 100 TEN_CONTAINER

# 6. On the daemon host (and right published IP/port)
curl -v --max-time 5 http://127.0.0.1:HOST_PORT/
~~~

`TEN_CONTAINER` and `HOST_PORT` are placeholders to replace with real values. If the image has `ss` or `netstat`, checking sockets inside the container helps:

~~~bash
docker exec TEN_CONTAINER ss -ltn
~~~

**Do not assume minimal images include `ss`, `netstat`, or a shell.** For `scratch`/distroless images, rely on app-provided endpoints, logs, and Docker Engine inspection; do not escalate privileges or alter production images just to run diagnostics.

### 12.2. Distinguishing Client-Side Error Types

| Error | What it suggests | What NOT to jump to immediately |
| --- | --- | --- |
| `Could not resolve host` | Wrong DNS / service name / network | Server is definitely down |
| `Connection refused` | Reached an endpoint that rejected connection, no matching listener, or reject rule | Always a firewall |
| `Connection timed out` | Packets dropped, routing/filtering, or silent endpoint | App definitely not started |
| HTTP `404` | TCP/HTTP succeeded; endpoint path missing | Docker port blocked |
| HTTP `502/503` from reverse proxy | Proxy received request, upstream unready or connection failed | App definitely bound to loopback |
| TLS handshake error | TCP may have connected; TLS/certificate/protocol mismatch | Changing to `0.0.0.0` will fix it |
| `Address already in use` in app logs | Another listener in the same namespace holds IP/port | Host published port is the only cause |

Stepping through **DNS → routing → TCP/UDP listener → protocol/application → auth** pinpoints the failing layer instead of changing many settings at once.

## 13. Real-World Application Scenarios

### 13.1. Backend API and Database in Compose

Backend calls database over service DNS such as `db:5432`, not `localhost:5432` unless they share a network namespace. The database **does not need a host-published port** for the backend to reach it on the same Docker network.

The database bind address must accept connections on the interface the backend uses, paired with DB authentication, minimal network membership, least privileges, and secure storage. Never switch a database bind to wildcard and expose a host port just to "fix connection refused."

### 13.2. Internal-Only Metrics/Admin Endpoints

An app might have:

~~~text
Public API:       0.0.0.0:8080
Admin endpoint:   127.0.0.1:9090
~~~

If the metrics collector runs in a **separate container** on the same bridge, it **cannot by default call** `app:9090` on a loopback-only socket. Choose a suitable design: bind metrics to an internal interface with network/auth controls, use an intentional namespace-sharing sidecar, or use a controlled proxy. Never publicly expose admin endpoints across the whole network.

### 13.3. Local Development with Hot Reload

A dev server bound to `127.0.0.1` inside a container works when a developer runs `docker exec curl localhost`, yet fails from the host browser. The typical fix is:

1. Bind the server to `0.0.0.0` inside the container.
2. Publish the host port on `127.0.0.1` to restrict scope.
3. Keep any debug/admin endpoints isolated and protected.
4. Test from the host using the right published port and inspect startup logs.

This fixes **reachability**; it does not automatically solve HMR/WebSocket, origin, CORS, or TLS issues, which require separate application-layer inspection.

## 14. Self-Check Questions

1. **Inside a bridge container, whose localhost is `127.0.0.1`?** That container's own network namespace.
2. **When a server binds `0.0.0.0`, which addresses does it listen on?** All suitable local IPv4 addresses within that namespace.
3. **Why can `docker ps` display a port mapping while the host fails to connect?** The app may bind container loopback only, listen on the wrong port, be unready, or be blocked at another layer.
4. **Does `-p 127.0.0.1:18085:8000` force the app in the container to bind loopback?** No; it selects the host address/port to publish and the target container port.
5. **Does binding `0.0.0.0` inside a container automatically expose a service to the Internet?** No; routing, publishing/ingress, firewalls, and policies are still involved.
6. **Does `EXPOSE 8000` start a server and publish a port?** No, it is metadata.
7. **If Container B wants to call Container A on the same Compose network, which URL does it normally use?** `http://TEN_SERVICE:PORT_NOI_BO`.
8. **Why does `http://localhost:8000` inside B fail to reach A?** Each bridge container has its own loopback.
9. **Does container-to-container communication on a user-defined bridge always require `ports:`?** No; it normally uses service name and container port directly.
10. **How do host publishes `-p 18085:8000` and `-p 127.0.0.1:18085:8000` differ?** They configure which host address accepts connections; the former typically opens on multiple host interfaces by default.
11. **Is a server bound to `127.0.0.1` guaranteed safe from every actor?** No; it only limits reachability by namespace and does not replace auth or host controls.
12. **Is `0.0.0.0` synonymous with `::`?** No; they belong to IPv4 and IPv6, and dual-stack behavior depends on sockets/kernel.
13. **Does a healthcheck passing on loopback prove peer containers can connect?** No.
14. **How does `--network host` differ from bridge mode regarding loopback?** The container shares the host's network namespace on supported platforms.
15. **Can a helper using `--network container:APP` reach `APP`'s loopback?** Yes, because it shares `APP`'s network namespace.
16. **When `web:8000` resolves in DNS yet TCP is refused, what should you check first?** Whether the server is running and bound to the right IP/port on the bridge interface.
17. **What does `curl -4` succeeding while `curl -6` fails indicate?** An IPv4/IPv6 discrepancy to investigate, not necessarily a broken Docker Engine.
18. **With a remote Docker daemon, is `127.0.0.1` on your laptop the remote host's loopback?** No.
19. **Why should you avoid casually opening a dev server via `-p 0.0.0.0:...`?** It can expose debuggers, stack traces, and non-production endpoints.
20. **What is a sound connectivity troubleshooting order?** Confirm the right Docker context, check process/socket binds, container networking, port publishing, DNS/routing/firewalls, and then HTTP/TLS/auth.

## References

- [Docker Docs – Networking overview](https://docs.docker.com/engine/network/): network namespaces, drivers, and container connectivity.
- [Docker Docs – Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): how Docker publishes host ports and security notes.
- [Docker Docs – Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): inter-container communication and user-defined bridge DNS.
- [Docker Docs – Host network driver](https://docs.docker.com/engine/network/drivers/host/): containers sharing the host network namespace.
- [Docker Docs – Dockerfile EXPOSE](https://docs.docker.com/reference/dockerfile/#expose): intended-port metadata and differences from runtime publishing.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--publish`, `--network`, and runtime options.
- [Docker Docs – Compose services ports](https://docs.docker.com/reference/compose-file/services/#ports): Compose port publishing syntax.
- [Docker Docs – Compose services expose](https://docs.docker.com/reference/compose-file/services/#expose): documenting internal ports without host publishing.
- [Docker Docs – IPv6 networking](https://docs.docker.com/engine/network/ipv6/): IPv6 capabilities and configuration.
- [Docker Docs – Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): interaction between Docker port publishing and firewalls.
- [Python Docs – http.server](https://docs.python.org/3/library/http.server.html): `--bind`, `--directory`, and warning against production use of the dev server.

**Mental model:** Inside a bridge container, **`127.0.0.1` is the container's own loopback**; **`0.0.0.0` is the container's IPv4 wildcard**. When the host or other containers need access, the application must listen on a traffic-receiving interface (usually `0.0.0.0`) **and** network/published-port configuration must match. **`-p 127.0.0.1:HOST:CONTAINER` restricts the host-side binding without altering the app bind inside the container**. Always distinguish `EXPOSE`, server sockets, Docker networks, host ports, service DNS, and IPv4/IPv6, and test from the **real client's vantage point** rather than only calling loopback inside the container.
