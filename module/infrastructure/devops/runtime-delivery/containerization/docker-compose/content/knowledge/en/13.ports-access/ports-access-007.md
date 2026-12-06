# Checking Assigned Ports with `docker compose port`

## Learning Objectives

When running applications with Docker Compose, you often declare `ports` so users or test tools on the **host machine** can reach a service. However, the port number written in `compose.yaml` is not necessarily the actual port assigned after containers start: you might use environment variables, let Docker choose a **dynamic host port**, change the project name, or run multiple service replicas.

The `docker compose port` command answers one specific question:

> **To which address and port on the host machine has a container port of a service been published?**

This lesson belongs to the **Ports and Access** chapter, focusing on using this command while operating a multi-container Docker Compose stack. After this lesson, you will be able to:

- Use the exact syntax `docker compose port SERVICE PRIVATE_PORT` to look up the assigned host IP and host port.
- Distinguish the **container port (private/target port)** from the **host port (published port)** and **host IP**.
- Understand the difference between intended configuration via `docker compose config` and actual runtime port mapping via `docker compose port` or `ps`.
- Know what to expect with static ports, dynamic host ports, unstarted services, unpublished services, and service replicas.
- Distinguish **host → container** connections from **container → container** connections via service name and network.
- Combine `config`, `port`, `ps`, `logs`, and HTTP requests to diagnose access issues; understand the risks of publishing ports on all interfaces.

> Examples use Docker Compose v2 with the `docker compose` command. Check `docker compose version` and `docker compose port --help` on your machine, especially when dev environments, Docker Desktop, or CI runners use different versions.

## 1. Host Port, Container Port, and Three Different Perspectives

Suppose a web server listens on port **80 inside the container**, and you want to access it from the development machine via `http://127.0.0.1:8080`. Configuration:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

This can be read as:

~~~text
127.0.0.1 : 8080 : 80
   │         │     │
   │         │     └── target/container port: Nginx listens inside the container
   │         └──────── published/host port: applications on the host connect here
   └────────────────── host IP: binds only the IPv4 loopback address of the host
~~~

~~~mermaid
flowchart LR
    Browser["Application on host<br/>127.0.0.1:8080"] -->|"Published port"| Host["Docker Engine<br/>host IP + published port"]
    Host -->|"Port forwarding"| Web["Container web<br/>Nginx :80"]
    Web -.->|"Internal network"| Api["Container api<br/>:8000"]
~~~

With the container running and the port mapping created successfully:

~~~bash
docker compose port web 80
~~~

Expected output for the configuration above is:

~~~text
127.0.0.1:8080
~~~

This output is the **host address Docker published**, not a complete URL and not `container IP:80`. To test HTTP, prepend the `http://` scheme:

~~~bash
curl -i http://127.0.0.1:8080/
~~~

### Three Values Not to Confuse

| Concept | In the example | Who uses it? |
|---|---|---|
| Host IP | `127.0.0.1` | Docker binds this address on the host side. |
| Published/host port | `8080` | Browsers, `curl`, and host tools connect to it. |
| Target/private/container port | `80` | Nginx listens on it **inside** the container; the `80` argument in `docker compose port web 80`. |

Running `docker compose port web 8080` normally passes the **wrong argument** here: `8080` is the host port, whereas `port` expects the **port inside the container**. When checking assigned ports, start from the number on the **right side** of the `HOST:CONTAINER` mapping.

### When Will Output Differ from the Example?

If host IP is omitted, Docker typically publishes on a wildcard address such as `0.0.0.0` or an IPv4/IPv6 combination depending on the environment. If host port is omitted, Docker can assign an available port. For a service replica selected via `--index`, the output can also differ from other replicas.

Do not assume the output always has one fixed string format to slice by trailing characters; inspect the full **IP, protocol, and published port**.

## 2. Syntax and Meaning of `docker compose port`

Standard syntax:

~~~bash
docker compose port [OPTIONS] SERVICE PRIVATE_PORT
~~~

Example:

~~~bash
docker compose port web 80
~~~

Where:

- `SERVICE` is the **service name in the Compose model** (e.g., `web`), not the image name or an arbitrary DNS hostname.
- `PRIVATE_PORT` is the published **internal container port**, e.g., `80`. This is the transport protocol port number you want to look up.
- The returned value shows the **host IP:host port** of the mapping for the selected container/service.

Useful options (verify support with `--help`):

| Option | When to use? | Example |
|---|---|---|
| `--protocol tcp` | Look up a TCP mapping (usually the default). | `docker compose port --protocol tcp web 80` |
| `--protocol udp` | Service publishes UDP, such as DNS/telemetry, and you want the UDP host port. | `docker compose port --protocol udp dns 53` |
| `--index N` | Service has multiple containers/replicas; select the `N`th instance. | `docker compose port --index 2 web 80` |

The `port` command does **not**: create containers, publish additional ports, verify HTTP `200`, check firewall permissions, or measure application readiness. It reads port mapping state for containers managed by Compose.

If a service has no container created yet or the requested port is not published, the command may return no mapping and/or an error depending on version and state. **Do not assume empty output means the service is dead:** the service may be running fine and serving internal traffic only.

## 3. Lab: Look Up Nginx's Port and Compare with an Internal API

We use a small stack with two services:

- `web`: Nginx receiving requests from the host on a published port and reverse-proxying to the API.
- `api`: Python HTTP server serving port 8000 **only on the Compose network**.
- Both services share network `appnet`, with healthchecks to monitor readiness.
- `api` uses a named volume `api_data` so test files can be written and retained across container recreations.

Directory structure:

~~~text
port-check-lab/
├── compose.yaml
├── .env
└── nginx/
    └── default.conf
~~~

### 3.1. File `compose.yaml`

~~~yaml
name: port-check-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    expose:
      - "8000"
    networks:
      - appnet
    volumes:
      - api_data:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

networks:
  appnet:

volumes:
  api_data:
~~~

Create `.env`:

~~~dotenv
WEB_PORT=8080
~~~

This configuration has one port mapping from the host to `web`. Service `api` only has `expose: ["8000"]` to document the internal port, **with no `ports` declared**, so it has no host port published by Compose.

### 3.2. File `nginx/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    access_log /dev/stdout;
    error_log /dev/stderr warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

`web` calls `http://api:8000` over the internal network; it does not use `localhost:8000` and does not need to know which host port the user accesses. This is the benefit of separating **host-facing ports** from **service-to-service connections**.

`$host` in the Nginx file is an **Nginx variable**, not variable interpolation in `compose.yaml`. Compose only resolves the bind mount path pointing to this file; in the lab, Nginx reads the file's contents when the container starts.

### 3.3. Inspect Intended Configuration

Before creating containers:

~~~bash
docker compose config -q
docker compose config
docker compose config --services
~~~

`config` output typically shows `web`'s port normalized from:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

into an object with equivalent fields:

~~~yaml
ports:
  - mode: ingress
    target: 80
    published: "8080"
    host_ip: 127.0.0.1
    protocol: tcp
~~~

This is an **illustrative excerpt**; field ordering and default attributes may vary by version. `docker compose config` shows **interpolated intent**, not yet ports bound by running containers.

### 3.4. Start and Query the Actual Port

From the `port-check-lab/` directory:

~~~bash
docker compose up -d
docker compose ps -a
docker compose port web 80
docker compose port --protocol tcp web 80
~~~

Expected output for `docker compose port web 80`:

~~~text
127.0.0.1:8080
~~~

If `WEB_PORT` was set to something other than 8080 in the shell or via a different `--env-file`, output reflects the actual mapping of the container created by that invocation. Pass the **same project name, `-f` list, and env sources** across `config`, `up`, `ps`, and `port`.

**Note:** `docker compose port` is only meaningful once the mapping has been created; before `up`, `config` is the tool for checking expected values.

### 3.5. Verify with Live HTTP Requests

Create a test file inside `api`'s named volume:

~~~bash
docker compose exec -T api sh -c \
  'printf "%s\n" "hello-from-api-through-web" > /srv/index.html'
~~~

Test from the host machine:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

Expected results:

- `/healthz` returns HTTP `200` and body `ok` from Nginx.
- `/` returns HTTP `200`, with a body containing `hello-from-api-through-web` from the Python HTTP server through the reverse proxy.

If `docker compose port web 80` returned a different host port, substitute that **queried port** for `8080` in the URL. On Windows PowerShell, use `curl.exe -i` to ensure you invoke the curl binary instead of an alias.

Test from container `web`:

~~~bash
docker compose exec -T web wget -qO- http://api:8000/
~~~

The output will contain `hello-from-api-through-web`. This command uses **service DNS name + container port**, not a published host port.

### 3.6. Try `docker compose port` on an Unpublished Service

Run:

~~~bash
docker compose port api 8000
~~~

Because `api` only declares `expose` and has no `ports`, there is **no host port 8000 mapping** to report. Depending on Compose version, you may see empty output or an error stating no port mapping was found.

Meanwhile, the following command still works because both services share a network:

~~~bash
docker compose exec -T web wget -qO- http://api:8000/
~~~

**Lesson:** A service can be reachable from **another container on the same network** without having a host port for `docker compose port` to display.

## 4. Comparing `config`, `port`, `ps`, `logs`, and `curl`

These commands answer **different questions**:

| Tool | Question it answers | What does it NOT guarantee? |
|---|---|---|
| `docker compose config` | How does Compose parse `ports` and env vars into the model? | Does not confirm Docker created the mapping or the host port is free. |
| `docker compose port web 80` | To which host IP/port is container port 80 of `web` published? | Does not prove the service returns valid HTTP responses. |
| `docker compose ps -a` | Is the project container running, exited, healthy, or unhealthy? | Does not prove end-to-end business requests work. |
| `docker compose logs web api` | What do the processes and reverse proxy log on startup or requests? | A log line saying `OK` does not prove the host port is reachable. |
| `curl -i http://127.0.0.1:8080/` | Does the host receive an HTTP response through the mapping and proxy? | Does not automatically prove business DB/queue queries succeed. |
| `docker network inspect ...` | Which containers are attached to which network? | Does not check whether the app listens on the right port. |

Verification diagram:

~~~mermaid
flowchart TD
    A["docker compose config<br/>Intended port configuration"] --> B["docker compose up -d<br/>Create containers and mappings"]
    B --> C["docker compose port web 80<br/>Actual host IP + host port"]
    C --> D["docker compose ps -a<br/>Container status"]
    D --> E["curl to host IP:port<br/>Live HTTP response"]
    E --> F["If error: logs, exec,<br/>network, and app dependencies"]
~~~

Run `port` **before** hardcoding test URLs. When Compose assigns dynamic ports, query the actual port first before making requests. In CI pipelines, `port` succeeding is only the routing step; add HTTP/TCP tests and exit-code checks to confirm readiness.

## 5. Static Host Ports vs. Dynamic Host Ports

### 5.1. Fixed Host Port

Declaration:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

This **instructs** Docker to publish container port 80 on host `127.0.0.1:8080`. If that address/port is already held by another process or container, `docker compose up` may fail with an error like `port is already allocated` or `bind: address already in use`.

`docker compose config -q` still passes beforehand because the YAML is valid. This is a **runtime port-binding error**, not a Compose syntax error.

When running two test instances concurrently, set different `WEB_PORT` values, e.g.:

~~~bash
WEB_PORT=8081 docker compose -p port-check-alt up -d
WEB_PORT=8081 docker compose -p port-check-alt port web 80
~~~

Prefixing a command with a variable assignment is Bash syntax. In PowerShell, set `$env:WEB_PORT = "8081"` before running. `-p port-check-alt` isolates project resources, while `WEB_PORT=8081` avoids host port collisions on the same host.

**Note:** When two projects share the same directory, the bind-mounted Nginx config directory may be shared by design, whereas each project's named volume gets a separate name unless you explicitly fix it. Do not rely on a new project name to avoid **host port** conflicts if both still publish 8080.

### 5.2. Docker-Assigned Dynamic Host Port

In parallel tests or multi-replica runs, pinning a host port can cause conflicts. Compose lets you omit `published` so Docker picks an available host port. A standalone example (separate from the previous lab) in `compose.dynamic.yaml`:

~~~yaml
name: dynamic-port-lab

services:
  demo:
    image: nginx:1.27-alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

In long `ports` syntax:

- `target: 80` is the port inside the container.
- Omitting `published` lets Docker pick a dynamic host port.
- `host_ip: 127.0.0.1` restricts the mapping to IPv4 loopback when the driver/Engine supports this setting.
- `protocol: tcp` selects the protocol.

Test it (from the directory containing `compose.dynamic.yaml`):

~~~bash
docker compose -f compose.dynamic.yaml up -d
docker compose -f compose.dynamic.yaml port demo 80
docker compose -f compose.dynamic.yaml ps
~~~

**Illustrative** example output:

~~~text
127.0.0.1:49160
~~~

**Port 49160 is not a guaranteed value.** Docker may choose a different number on each container creation; Compose/Engine versions and host settings also affect behavior. Therefore read `docker compose port demo 80` instead of guessing the port number.

You can test the endpoint returned by the command:

~~~bash
curl -i http://127.0.0.1:49160/
~~~

However, **only use port 49160 if that is the exact port returned on your machine**.

Clean up the dynamic stack:

~~~bash
docker compose -f compose.dynamic.yaml down
~~~

> Short syntax `ports: ["80"]` also requests publishing container port 80 with an auto-selected host port, though it usually does not restrict the host IP to loopback. Use it only in environments where you understand and control access scope. If a driver does not support `host_ip` in long syntax, act on the Engine/Compose message rather than assuming the port is safely bound.

### Dynamic Ports and Reproducibility

Dynamic host ports do not make an application **non-reproducible** when test scripts discover the endpoint properly. A sound workflow is:

1. `docker compose up -d` creates the containers.
2. `docker compose port SERVICE TARGET_PORT` retrieves the real endpoint.
3. Tests target that discovered endpoint rather than a hardcoded URL.
4. `docker compose down` cleans up the project once tests finish.

Internal calls and container-to-container links should still use stable service names and target ports. Never pass a published host port into an API just so the API can call a database or worker.

## 6. Multiple Replicas of a Service: Using `--index`

A service can be scaled to multiple containers. Each container can then have its own port mapping, especially with **dynamic host ports**.

Continuing with `compose.dynamic.yaml`:

~~~bash
docker compose -f compose.dynamic.yaml up -d --scale demo=2
docker compose -f compose.dynamic.yaml ps
docker compose -f compose.dynamic.yaml port --index 1 demo 80
docker compose -f compose.dynamic.yaml port --index 2 demo 80
~~~

Depending on version, container names look like `dynamic-port-lab-demo-1` and `dynamic-port-lab-demo-2`. The two `port --index` commands look up the mapping of **each respective instance**; assigned host ports will differ.

Key points:

- `--index 1` or `--index 2` selects a service container by the replica index managed by Compose.
- **Do not scale two replicas with the same fixed host port mapping `127.0.0.1:8080:80`** on the same host: two containers cannot bind the exact same host endpoint.
- If you want to reach multiple replicas through a single stable URL, place a reverse proxy/load balancer in front; `port` listing two endpoints does not create load balancing.
- Certain fields such as `container_name` block scaling; avoid fixed container names when multiple replicas are needed.

Clean up when done:

~~~bash
docker compose -f compose.dynamic.yaml down
~~~

In a real stack, an `api` service can scale without publishing ports to the host; a proxy on the same network must be configured appropriately to distribute requests across replicas. `docker compose port api 8000` still returns no host mapping if `api` declares no `ports`.

## 7. TCP, UDP, and Multiple Mappings

### 7.1. `PRIVATE_PORT` Alone Is Not Enough When Multiple Protocols Exist

A Docker port mapping consists of **port number and protocol**, not port number alone. For standard HTTP, TCP is appropriate:

~~~yaml
ports:
  - "127.0.0.1:8080:80/tcp"
~~~

Look up:

~~~bash
docker compose port --protocol tcp web 80
~~~

If a DNS service genuinely publishes UDP on port 53, you can query:

~~~bash
docker compose port --protocol udp dns 53
~~~

This example is a **hypothetical scenario**: service `dns` exists only if you declare it with a UDP mapping. Do not use `curl http://...` to verify a UDP-only service; use a client matching the application protocol.

### 7.2. One Container Port Can Be Published on Multiple Addresses

In advanced configs, there may be multiple bindings for the same port/protocol on different host IPs or ports, or a multi-replica service. `docker compose port` display behavior depends on the Compose version and binding info provided by Docker.

If you need an inventory of **all** bindings rather than just one returned endpoint, combine:

~~~bash
docker compose ps -a
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

Or retrieve the real container ID and run:

~~~bash
docker port CONTAINER_ID 80/tcp
~~~

Replace `CONTAINER_ID` with the real ID from `docker compose ps -q web` or `docker ps`. `docker port` is the Docker Engine CLI for a **specific container**, whereas `docker compose port` queries by **Compose service and project**.

### 7.3. IPv4 and IPv6

With IPv6 bindings, output may use bracketed address notation, such as `[::]:8080`. You cannot conclude solely from `0.0.0.0` or `[::]` that every machine on the network can connect: actual reachability depends on Docker Engine, Docker Desktop, firewalls, routing, and OS policy.

When testing, use the right host IP, protocol, and network path for the test client. With `127.0.0.1`, you are testing from **the host itself**; another machine cannot use its own loopback address to reach your host.

## 8. `ports` vs. `expose` and Internal Service Connections

This is a frequent source of confusion when using `docker compose port`.

| Declaration | Allocates a host port? | Can services on the same network connect? |
|---|---|---|
| `ports: ["127.0.0.1:8080:80"]` | Yes: host `127.0.0.1:8080` → container `80`. | Yes, if app listens on an appropriate address and network allows it. |
| `ports: ["80"]` | Yes: Docker selects host port, usually not restricted to loopback. | Yes. |
| `expose: ["8000"]` | **No.** | Yes, if app listens on that port and containers share a network. |
| Neither `ports` nor `expose` declared | No. | Still possible, if app listens and containers share a network. |

`expose` only documents ports used inside the container environment; it is not a mandatory ACL allowlist. Even without `expose`, container A on the same network can call container B on the port B listens on. Conversely, declaring `expose: ["8000"]` does not start a server or open a port by itself.

In our lab:

~~~text
Host: 127.0.0.1:8080  --->  web:80
web (on appnet)       --->  api:8000
~~~

Therefore:

- Run `docker compose port web 80` to find the access endpoint from the **host**.
- Call `http://api:8000` from `web` to test **internal** connectivity.
- Do not call `http://localhost:8000` inside container `web` to reach `api`: `localhost` there is **container `web` itself**.
- Do not call `http://api:8000` directly from the host unless the host has special DNS/network support for that name.

### With Multiple Networks

Each service must join the networks required for its communication flows. If `web` is on `front`, `api` is on `front` and `back`, and `db` is only on `back`, `web` can call `api` but has no direct path to `db`. Publishing a port on `web` to the host does not join all services into one network.

**Important boundary:** `ports` is the mechanism enabling traffic to a container via the host; `networks` governs direct connectivity and name resolution among containers. They serve different roles even though both affect reachability.

## 9. Security When Publishing Ports

### 9.1. Bind to Loopback Instead of All Interfaces for Local Use

Compare:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

with:

~~~yaml
ports:
  - "8080:80"
~~~

The first requests binding on the host's IPv4 loopback. The second omits host IP, so Docker may publish on host interfaces per default configuration. `docker compose port web 80` shows the actual host binding; compare it against your project's security requirements.

**Warning:** `0.0.0.0:8080` means the socket is published across host IPv4 addresses—it is **not** a URL to type literally into a browser. To connect, use a specific address reachable by the client and governed by firewalls/routing.

Even a port bound to `127.0.0.1` requires assessing the network model, Docker Engine version, Docker Desktop platform, and host policies. Do not treat a host IP in output as an absolute security guarantee independent of system configuration.

### 9.2. Do Not Publish Databases If Unneeded

In apps with MariaDB, PostgreSQL, or Redis, an API/worker on the same network normally connects directly by service name and container port. There is no need to add `ports: ["3306:3306"]` just for an API to reach MariaDB.

If admin tools on the host need DB access in dev, publish in a controlled way (e.g., loopback bind, strong authentication, least-privilege accounts, limited duration). In CI, run test clients inside the Compose network so the DB never exposes a host port.

### 9.3. Port Mappings Do Not Replace Secrets and Healthchecks

- `ports` does not protect passwords or tokens. Use `secrets` or runtime credential mechanisms suited to the image.
- `docker compose port` returns the host endpoint; it does not indicate whether the container is `healthy`. Check `docker compose ps` and live requests.
- Successful port publishing says nothing about whether data persists in a named volume. Verify persistence by testing writes/reads across container recreations.

## 10. When `docker compose port` Does Not Give Expected Output

### 10.1. Targeting the Wrong Project or Different `-f` Files

Compose identifies a project by project name and CLI options. If you ran:

~~~bash
docker compose -p demo-a -f compose.yaml up -d
~~~

but queried:

~~~bash
docker compose port web 80
~~~

the second command may be targeting a **different project**. Always stay consistent:

~~~bash
docker compose -p demo-a -f compose.yaml port web 80
~~~

Similarly, `--env-file .env.test` affects interpolated values across Compose invocations. A running container does not change its port mapping just because you ran `config` with a new `WEB_PORT`; `up` is needed to apply the updated model and recreate containers as required.

### 10.2. Service Has No Running Container

If you have `compose.yaml` but have not run `up` yet, `port` has no runtime mapping. Check:

~~~bash
docker compose config -q
docker compose up -d
docker compose ps -a
docker compose port web 80
~~~

If container `web` reports `Exited`, read `docker compose logs web`. A wrong Nginx bind mount path, server config syntax error, or broken executable can keep the container from staying up long enough for HTTP access.

### 10.3. Passing the Host Port as the Argument by Mistake

With:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

the right command is:

~~~bash
docker compose port web 80
~~~

not:

~~~bash
docker compose port web 8080
~~~

`PRIVATE_PORT` is the port **inside the container**. The host-side number appears in the **output**.

### 10.4. Service Only Declares `expose`

`docker compose port api 8000` finds no host binding when `api` has no `ports`. However, that does not mean `api:8000` is unreachable from `web`; test:

~~~bash
docker compose exec -T web wget -qO- http://api:8000/
~~~

If that fails, distinguish among missing shared network, unresolved DNS, API process not listening, or the API returning an error itself. Do not add host `ports` just to work around an internal network/application error.

### 10.5. Port Is Published Yet `curl` Still Fails

`docker compose port web 80` may accurately return `127.0.0.1:8080`, yet:

- Nginx is not listening on port 80 or the container exited right after.
- The request was sent via `https://` to an HTTP-only port.
- Using `localhost`, the client/host picked IPv6 `::1` while the binding is IPv4 `127.0.0.1` only.
- Nginx returns `502 Bad Gateway` because the API is not ready or DNS/upstream failed.
- Firewalls, VPNs, or host/VM differences alter the path from what was assumed.
- The container passes a simple `healthy` check while another business endpoint fails.

Use the exact `127.0.0.1`, scheme, and port returned by `port`, then inspect logs and HTTP requests at both layers.

### 10.6. `port` Reports a Wildcard Address Yet Another Machine Cannot Connect

Output like `0.0.0.0:8080` describes the Docker-side binding; it **does not guarantee** another machine has a route to the host, passes firewalls, or finds the service ready. Inspect host networking, real interface IPs, firewalls, and the client on the permitted network. Never disable firewalls just to make a test pass; instead define the intended access policy.

## 11. Systematic Diagnostic Workflow

When a user reports “the web app is unreachable”, follow this order:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose port web 80
docker compose logs --tail=100 web api
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

Replace `8080` with the actual port returned by `port` if different.

| Observation | Possible conclusion | Next step |
|---|---|---|
| `config -q` fails | Invalid Compose config/variables/file. | Fix YAML, interpolation, and paths. |
| `config` passes yet `up` fails to bind | Fixed host port already in use or bind disallowed. | Change host port; check processes holding the port and host policy. |
| `port` finds no mapping for `web:80` | Wrong service/target port/project; no container yet; or service unpublished. | Check `ps -a`, `config`, and invocation flags. |
| `port` returns an endpoint yet `ps` shows `Exited` | Mapping was configured, process is no longer serving. | Read `logs`, command, mounts, and Nginx config. |
| `curl /healthz` returns 200 yet `curl /` returns 502 | Nginx is ready; upstream API failed. | Try `wget http://api:8000/` from `web`; check API logs and DNS. |
| `curl /` from host fails yet `wget api:8000` from `web` works | Internal connection is fine; issue is at web/proxy/host mapping. | Inspect Nginx config, host IP, protocol, and firewall. |
| `curl /` succeeds yet business action fails | Basic HTTP works; dependency/logic may be failing. | Test DB/queue queries and end-to-end checks. |
| Container `unhealthy` yet has port mapping | Published port does not equal readiness. | Read healthcheck, logs, live requests, and dependency states. |

~~~mermaid
flowchart TD
    Start["Cannot reach service from host"] --> Config["docker compose config<br/>Intended ports and right project"]
    Config --> PS["docker compose ps -a<br/>Is the container running?"]
    PS --> Port["docker compose port SERVICE TARGET<br/>Actual host endpoint"]
    Port --> HasPort{"Host binding present?"}
    HasPort -->|No| Scope["Check ports vs expose,<br/>wrong target, project, replica"]
    HasPort -->|Yes| Curl["curl to host IP:port"]
    Curl --> Response{"HTTP response received?"}
    Response -->|No| Host["Check app listen, port, firewall,<br/>IPv4/IPv6, and logs"]
    Response -->|Yes, 502| Upstream["Check DNS/network and API<br/>from inside web"]
    Response -->|Yes, valid| Done["Proceed to business tests,<br/>healthchecks, and data checks"]
~~~

**Tip:** `docker compose logs` can exit with 0 because reading logs succeeded even if log content contains `ERROR`. Rely on test response codes and runtime status rather than confusing an inspection command's exit code with business success.

## 12. Extending to Integration Testing and CI

A CI pipeline often needs to avoid port conflicts when multiple jobs share a host. There are two strategies:

| Strategy | Advantage | What must be managed |
|---|---|---|
| Static host ports distinct per job | Readable URLs; easy for tools outside Compose. | Must allocate non-colliding ports and scope host IP properly. |
| Dynamic host ports | Reduces conflicts when launching multiple instances. | Scripts must discover the endpoint via `docker compose port` before making HTTP calls. |

Whichever strategy you choose, still ensure:

1. Use a distinct project name per CI run (`-p` or equivalent variable) to prevent project resource collisions.
2. Keep the same `-f`, `--env-file`, and active variables across `up`, `port`, `ps`, and `down`.
3. Wait for readiness via healthcheck/`up --wait` when supported, rather than only waiting for `up -d` to exit 0.
4. Run real tests through the host endpoint and/or inside the Compose network; never treat a published port as a pass.
5. Capture logs on failure while preserving the test exit code before cleanup.
6. Run `docker compose down` on the right project afterward. Omit `-v` if data in named volumes should be kept.

If all tests run from a **test container on the same network**, you may **skip publishing API ports to the host**: the test container calls `http://api:8000` directly. In that case, `docker compose port api 8000` returning no mapping matches the design.

## 13. Hands-on Exercises

### Exercise A — Read the Assigned Port Properly

Using the lab `compose.yaml` from Section 3:

~~~bash
docker compose config -q
docker compose up -d
docker compose port web 80
docker compose ps -a
~~~

**Pass criteria:** Explain why the argument must be `80`, why output contains `127.0.0.1:8080` without overrides, and why reading `config` alone does not verify the runtime mapping.

### Exercise B — Distinguish `ports` and `expose`

Run:

~~~bash
docker compose port api 8000
docker compose exec -T web wget -qO- http://api:8000/
~~~

**Pass criteria:** `port` shows no host binding for `api`, yet `web` reaches `api` over the network. Explain why you should not add `ports: ["8000:8000"]` for the API without a direct host-access requirement.

### Exercise C — Change Host Port via Environment Variable

Set `WEB_PORT=8081` in `.env`, then run:

~~~bash
docker compose config
docker compose up -d
docker compose port web 80
curl -i http://127.0.0.1:8081/healthz
~~~

**Pass criteria:** Mapping updates to `127.0.0.1:8081`, Nginx's target port stays 80, and HTTP works on the new port. If the shell already exported a different `WEB_PORT`, address precedence before concluding `.env` has no effect.

### Exercise D — Use a Dynamic Port

Create `compose.dynamic.yaml` from Section 5, run `up -d`, fetch the endpoint with `port demo 80`, and send an HTTP request to the returned port. Recreate the container in another run and observe that the port may change. **Pass criteria:** Never write tests depending on a guessed dynamic port number.

### Exercise E — Scale and Use `--index`

With the dynamic project:

~~~bash
docker compose -f compose.dynamic.yaml up -d --scale demo=2
docker compose -f compose.dynamic.yaml port --index 1 demo 80
docker compose -f compose.dynamic.yaml port --index 2 demo 80
~~~

**Pass criteria:** Each instance can get its own host port. Explain why two replicas cannot bind concurrently to the same `127.0.0.1:8080` and when to place a reverse proxy in front.

### Exercise F — Methodical Connection Troubleshooting

Suppose `docker compose port web 80` returns `127.0.0.1:8080` while `curl /` returns `502` and `curl /healthz` returns `200`. Outline a check plan using `docker compose ps -a`, `logs web api`, and `docker compose exec -T web wget -qO- http://api:8000/` to isolate the fault. **Pass criteria:** Distinguish a valid host mapping from a failing upstream API.

## Self-Check Questions

1. In `"127.0.0.1:8080:80"`, why is the right command `docker compose port web 80` rather than `docker compose port web 8080`?
2. How do `docker compose config`, `docker compose port`, and `docker compose ps` differ in data source and timing?
3. Why does `api` with `expose: ["8000"]` still have no host port for `docker compose port api 8000`?
4. When publishing dynamic ports, why must tests query the endpoint after `up` rather than hardcoding?
5. When is `--index 2` used, and why do fixed host ports collide when scaling multiple replicas?
6. If output is `0.0.0.0:8080`, can you be sure every other machine on the network can connect? Why or why not?
7. Why is `curl /healthz` returning 200 insufficient to conclude reverse-proxied requests to the API always succeed?
8. Do an API and database on the same network need to publish the database port to the host in order to connect?
9. Does `docker compose port` replace TLS, authentication, secrets, readiness, or persistent data checks?
10. When using `-p` or `--env-file`, why must `up`, `port`, and `down` reference the exact same project?

**Key takeaway:** `docker compose port SERVICE PRIVATE_PORT` looks up the **actual published host-side endpoint** for a container port. The `PRIVATE_PORT` argument is always the port **inside** the container; the port users connect to appears in the **output**. Combine `config` to read intent, `ps` to inspect lifecycle, `port` to find the host mapping, and `curl`/`logs`/`exec` to verify real connectivity. Never publish internal services to the host unnecessarily, especially databases and services holding sensitive data.
