# Declaring `ports` with Short and Long Syntax in Docker Compose

In Docker Compose, a service can be running properly and connecting to its database over the internal network, yet a browser on the host still cannot open the web page. A very common cause is misdeclaring **port mapping** (*port publishing*). For example, the application listens on port `80` inside the container, while you want to access it from the host via `8080`: these two numbers play different roles and must be placed in the right positions in `ports`.

This lesson belongs to the **Ports and Access** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will master both ways to declare `services.<service>.ports`: string-based **short syntax** and mapping-based **long syntax**, learn how to choose host ports, container ports, protocols, and bind addresses, and then verify them with a multi-service stack. The material aligns with building reproducible development/integration-testing environments while avoiding accidentally exposing databases or admin tools to external networks.

## 1. Objectives and Connection Model

After this lesson, you will be able to:

1. Explain the meaning of `HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL` and write its abbreviated forms accurately.
2. Use the long syntax with `target`, `published`, `host_ip`, and `protocol`; understand the roles of `name`, `app_protocol`, and `mode`.
3. Convert a short declaration into its equivalent long syntax for port mapping.
4. Distinguish **publishing ports to the host** from **service-to-service connections** over a Docker network; understand the limited role of `EXPOSE` and `expose:`.
5. Choose to bind `127.0.0.1` instead of opening all interfaces when only local development is needed.
6. Use `docker compose config`, `ps`, `port`, `logs`, and HTTP requests to verify actual ports.
7. Isolate port conflict errors, port mix-ups, DNS issues, loopback-only listeners, and TCP/UDP differences.

Basic diagram:

```mermaid
flowchart LR
    H["Browser on host"] -->|"127.0.0.1:8080"| P["Docker: ports mapping"]
    P -->|"container:80"| W["Nginx service web"]
    A["Container api on same network"] -->|"web:80"| W
```

A browser **on the host** goes through the published port, whereas a container **on the same network** typically calls the service name and the **application port inside the container** directly. These two access paths are independent in purpose.

## 2. Three Parts of a Port Mapping

The shortest example worth memorizing:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Breakdown:

| Part | Value | Meaning |
| --- | --- | --- |
| `127.0.0.1` | **Host IP** | Docker publishes the port on the host machine's loopback address |
| `8080` | **Published/host port** | The port used by clients on the host side |
| `80` | **Target/container port** | The port Nginx is listening on inside the container |
| `tcp` (default) | **Protocol** | TCP mapping, appropriate for HTTP in this example |

When the service runs, a browser on the same host uses `http://127.0.0.1:8080/`. Another container on the same network can call `http://web:80/` **without using port `8080`**.

**Important:** declaring `ports` does not make the process inside the container switch to a different port. If the program actually listens on port `3000`, you must map **to `3000`**, such as `"8080:3000"`. If the application only listens on `127.0.0.1` **inside the container**, other containers or traffic forwarded to the container's network interface still may not connect; the application usually needs to listen on `0.0.0.0` or an appropriate interface.

## 3. Short Syntax: A String Describing the Mapping

In Compose, `ports` is a **list**. Short syntax uses string items:

```yaml
ports:
  - "HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL"
```

The `HOST_IP`, `HOST_PORT`, and `/PROTOCOL` parts can be omitted depending on your goal. **Always put quotes** around colon-containing strings to avoid unintended YAML interpretation, especially for values resembling time formats.

### 3.1. Common Forms

| Short syntax | Meaning | Use case |
| --- | --- | --- |
| `"8080:80"` | Publish host port `8080` to container port `80`; host IP unspecified | Demo needing access from outside the container |
| `"127.0.0.1:8080:80"` | Bind on host loopback, map `8080 → 80` | **Preferred for local labs** |
| `"80"` | Publish container port `80` to a **Docker-assigned host port** | Avoid fixing a host port; query the actual port |
| `"8080:8080"` | Host port and container port share the same number | Application listens on `8080` inside |
| `"5353:53/udp"` | Forward host UDP `5353` to container UDP `53` | Service actually handles UDP, e.g., DNS |
| `"127.0.0.1:5353:53/udp"` | Map UDP, restricting the host bind address | Testing UDP on the host |
| `"8000-8002:8000-8002"` | Host port range mapped 1-to-1 to the corresponding target range | When an application needs multiple consecutive ports |

In the UDP example, `ports` **only creates the mapping**; the container must still have a process listening on UDP port `53`. Adding `/udp` does not turn a TCP-only HTTP server into a UDP server.

Writing only `"80"` is useful when you do not want to pin a host port. However, since Docker selects the published port, **never guess the access address**; check `docker compose port SERVICE 80` or `docker compose ps` after the container starts.

### 3.2. Protocol: Default TCP, UDP Must Be Explicit

These two snippets are equivalent in protocol meaning:

```yaml
ports:
  - "127.0.0.1:8080:80"
```

```yaml
ports:
  - "127.0.0.1:8080:80/tcp"
```

If a service provides both TCP and UDP on the same port number, declare **two separate mappings**:

```yaml
ports:
  - "127.0.0.1:5353:53/tcp"
  - "127.0.0.1:5353:53/udp"
```

The pair above **only illustrates the syntax rule**; do not paste it into the Nginx lab, because Nginx in this lesson only serves HTTP/TCP. TCP and UDP are two separate protocols; using the same port number on both protocols does not mean they share one application endpoint.

### 3.3. Why Quotes Matter

Write safely:

```yaml
ports:
  - "8080:80"
  - "127.0.0.1:8081:80"
```

Avoid this habit:

```yaml
# NOT RECOMMENDED: prone to unintended YAML interpretation
ports:
  - 8080:80
```

Certain colon-separated port strings can be parsed by YAML parsers as special types in specific contexts. Even when an unquoted case happens to parse cleanly, **quoted strings are explicit, stable, and easier to review**.

## 4. Long Syntax: Mapping with Explicit Fields

When you want a clearly structured declaration, use **long syntax**:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

This declaration is equivalent **in port mapping** to:

```yaml
ports:
  - "127.0.0.1:8080:80/tcp"
```

### 4.1. Key Attributes

| Attribute | Example | Role | Required? |
| --- | --- | --- | --- |
| `target` | `80` | Port inside the container receiving connections | **Yes** for a long syntax entry |
| `published` | `"8080"` | Host port exposed externally; can be a supported port range | No, Docker can assign a dynamic host port |
| `host_ip` | `"127.0.0.1"` | Host-side address to bind the published port | No; if omitted, bind scope follows Docker/platform default |
| `protocol` | `tcp` or `udp` | Network protocol of the mapping | No; defaults to `tcp` |
| `name` | `web-http` | Descriptive name for the mapping in configuration | No |
| `app_protocol` | `http` | Application-layer protocol hint for Compose-aware tools | No |
| `mode` | `host` or `ingress` | Publishing mode on platforms supporting those deployment modes | No |

**Data type convention:** `target` is a **numeric** port; `published` in the Compose Specification is represented as a **string**, because it can be a single port or a range. Write `published: "8080"` and `host_ip: "127.0.0.1"`.

Long declaration with descriptive metadata:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - name: web-http
        target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
        app_protocol: http
```

`app_protocol: http` is **descriptive metadata** and does not automatically enable HTTP, TLS, a reverse proxy, or a healthcheck; the application must actually speak HTTP. `name` helps tools and readers identify the mapping; it does not replace the service name and is not a DNS hostname.

### 4.2. `mode` Is Not `network_mode`

The `mode` field is defined in the Compose Specification with values such as `ingress` or `host`, which are primarily meaningful in Swarm/ingress-style deployment mechanisms. It is **not synonymous** with:

```yaml
network_mode: host
```

`network_mode: host` selects the **container's** network mode, not a port mapping attribute. When using host networking, `ports` mappings become incompatible and Compose may report an error if both are declared. Therefore, **do not add `mode: host` or `network_mode: host` just because you want a browser to reach `localhost`**; the straightforward approach for a lab remains `ports` with `host_ip: "127.0.0.1"`.

Depending on the Compose version and deployment platform, extended fields may be supported or handled differently. Check with `docker compose version` and `docker compose config` before using them in production.

### 4.3. Dynamic or Ranged Published Ports

Long syntax also allows omitting `published`:

```yaml
ports:
  - target: 80
    protocol: tcp
```

On startup, Docker can pick an available host port. This matches the purpose of the short syntax `"80"`. Query the actual mapping with `docker compose port web 80`.

On Compose versions supporting published port ranges, you can specify:

```yaml
ports:
  - target: 80
    published: "8080-8085"
    protocol: tcp
```

This specifies a **host port selection range for a single target port**, not a requirement for one Nginx process to open six ports simultaneously inside. Before building tests that depend on a fixed port, you must determine the actual assigned host port.

## 5. When to Use Short Syntax vs. Long Syntax?

| Need | Suitable syntax | Why |
| --- | --- | --- |
| Demo one web service `8080 → 80` | Short: `"127.0.0.1:8080:80"` | Easy to read, fewer lines |
| Declare a few simple TCP/UDP ports | Short or long | Pick one consistent style across the project |
| Make `target`, `published`, and `host_ip` explicit for ops teams | **Long** | Reduces host/container port mix-ups |
| Include `name` and `app_protocol` metadata | **Long** | Short syntax cannot represent these descriptive fields |
| Let Docker pick the host port | Short `"80"` or long with `target: 80` | Always query the published port afterward |
| Run reproducible CI tests | Either, using intentional ports or dynamic port queries | Avoid hardcoding when the host port is not fixed |
| Restrict access to host only | Either, adding `127.0.0.1` | Avoid exposing on all host addresses unintentionally |

Neither syntax is “stronger” for security. **Risk comes from which addresses and ports you publish**, not from colons or YAML line count. Long syntax is especially helpful in complex configurations, while short syntax works cleanly for one or two simple ports.

## 6. `ports` vs. `expose`, `EXPOSE`, and Internal Traffic

Consider a three-service application:

```mermaid
flowchart LR
    B["Browser on host machine"] -->|"8080"| F["frontend:80"]
    F -->|"api:3000 on network"| A["api:3000"]
    A -->|"db:5432 on network"| D["db:5432"]
```

Only `frontend` needs to publish a port to the host. `api` and `db` can communicate strictly internally by service name on the shared Compose network.

| Mechanism | Example | Does it publish a port to the host? |
| --- | --- | --- |
| `ports:` on service | `"127.0.0.1:8080:80"` | **Yes** |
| `expose:` on service | `- "3000"` | **No** |
| `EXPOSE 3000` in Dockerfile | Image metadata | **No** |
| Program listening on port `3000` in container | Runtime process | **Does not auto-publish** |
| Shared network between `frontend` and `api` | Docker DNS + internal connection | **Does not require** port publishing |

**Conclusion:** For `frontend` to call the API, you usually just need both on the same network with the API listening on `0.0.0.0:3000` inside its container. Do not open `ports: "3000:3000"` solely so two Compose services can talk to each other.

For databases, publishing `5432` or `3306` on all interfaces can increase the risk of unintended access. If only the API or workers need the database, **normally do not declare `ports` on the DB service**; use hostname `db` and internal port `5432` over the network instead.

## 7. Hands-on: Same Web Service, Two `ports` Syntaxes

We will run two identical Nginx instances published to the host on **two different ports**:

- `web-short`: uses **short syntax**, host `127.0.0.1:8080` → container `80`.
- `web-long`: uses **long syntax**, host `127.0.0.1:8081` → container `80`.
- `probe`: a one-off Python client on the same network calling both services **by name and container port `80`**, without using host ports.

### 7.1. Create `compose.yaml`

Create a `ports-lab` directory and save a `compose.yaml` file:

```yaml
name: ports-lab

services:
  web-short:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - lab
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  web-long:
    image: nginx:stable-alpine
    ports:
      - name: web-long-http
        target: 80
        published: "8081"
        host_ip: "127.0.0.1"
        protocol: tcp
        app_protocol: http
    networks:
      - lab
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  probe:
    image: python:3.12-alpine
    profiles:
      - tools
    networks:
      - lab
    depends_on:
      web-short:
        condition: service_healthy
      web-long:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import urllib.request

        for service in ("web-short", "web-long"):
            url = f"http://{service}:80/"
            with urllib.request.urlopen(url, timeout=5) as response:
                print(f"{service}: HTTP {response.status} at {url}")

networks:
  lab:
```

**Why does this configuration fit the lesson?**

- Both Nginx services use the same image and both serve **port `80` inside the container**. They do not conflict because each container has its own network namespace.
- They are published on **different host ports** (`8080` and `8081`), so they can run simultaneously.
- Both mappings bind `127.0.0.1` on the host for local practice.
- `probe` has no `ports`. It only needs the `lab` network and calls `web-short:80`/`web-long:80`.
- `profiles: [tools]` keeps `probe` from starting during the default `up -d`; we invoke it directly via `docker compose run --rm probe`.
- Healthchecks provide `service_healthy` conditions so `probe` runs only after Nginx responds to HTTP.
- There are no passwords or persistent data in this lab. In real stacks needing secrets or database volumes, those remain separate from `ports` configuration.

**Compatibility:** If your Compose plugin version does not support the optional metadata fields `name`/`app_protocol`, check `docker compose version`; you can omit those two fields while keeping the `target/published/host_ip/protocol` mapping intact.

### 7.2. Validate the Configuration Before Running

From inside the `ports-lab` directory:

```bash
docker compose version
docker compose config --quiet
docker compose config
```

In the normalized output of `docker compose config`, each `ports` entry may be displayed as a mapping with `target`, `published`, `host_ip`, and `protocol`, even when written in short syntax. Compare the two services:

| Service | Host IP | Published port | Target port | Protocol |
| --- | --- | --- | --- | --- |
| `web-short` | `127.0.0.1` | `8080` | `80` | TCP |
| `web-long` | `127.0.0.1` | `8081` | `80` | TCP |

Output lines and normalization formatting may vary by Compose version. What to confirm is the **correct host port, correct container port, and correct bind address**.

**Security note:** `docker compose config` can print interpolated environment values in a real project. This lesson has no secrets, but when inspecting production YAML avoid sharing the full output; `config --quiet` is suited for syntax checks without printing the whole model.

### 7.3. Start the Two Web Services

```bash
docker compose up -d web-short web-long
docker compose ps
```

If host port `8080` or `8081` is already taken, Docker may report a bind error. In that case change the **host port** of the affected service, e.g., `"127.0.0.1:8082:80"` and `published: "8083"`, re-validate, and start again. **Do not change target `80`**, since Nginx still listens on that port inside the container.

To query the actual mapping rather than just reading the config:

```bash
docker compose port web-short 80
docker compose port web-long 80
```

Expected results correspond to `127.0.0.1:8080` and `127.0.0.1:8081`. Output addresses/formatting may vary in specialized Docker setups; capture the actual returned port if automating.

Test HTTP from the host:

```bash
curl -I http://127.0.0.1:8080/
curl -I http://127.0.0.1:8081/
```

If your PowerShell aliases `curl` instead of running the cURL binary, use `curl.exe -I http://127.0.0.1:8080/` and similarly for port 8081. Both URLs normally return HTTP `200` and Nginx headers.

### 7.4. Verify Container-to-Container Traffic

Run the one-off client:

```bash
docker compose run --rm probe
```

Expected output similar to:

```text
web-short: HTTP 200 at http://web-short:80/
web-long: HTTP 200 at http://web-long:80/
```

**Neither `8080` nor `8081` appears in `probe`'s URLs.** That is because the client is on the same Docker network and calls the container port directly. Which host ports Nginx publishes does not change how internal calls work.

You can check again while Nginx is running:

```bash
docker compose ps
docker compose logs --tail=20 web-short
docker compose logs --tail=20 web-long
```

The `logs` commands do not create new port mappings; they simply show whether the processes reported errors.

### 7.5. Try a Dynamic Host Port Scenario

Replace just `web-short`'s mapping with:

```yaml
ports:
  - "80"
```

This is a **replacement snippet** inside service `web-short`, not a standalone `compose.yaml`. Run:

```bash
docker compose config --quiet
docker compose up -d web-short
docker compose port web-short 80
```

Docker will pick an available published port on the host. That port is **not guaranteed to be `8080`** and may change after recreating the container. To write automated tests accessing from the host, read the actual port reported by Compose instead of hardcoding `8080`.

Meanwhile, `probe` can still call `http://web-short:80/` because Nginx's internal port has not changed. This clearly demonstrates the independence between the **published port** and the **target port**.

### 7.6. Clean Up the Environment

```bash
docker compose down
```

This lab only has containers and a network, with no named volumes declared. In other projects with PostgreSQL/Redis and named volumes holding data, **do not run `docker compose down -v` unless you intentionally want to delete the data**.

## 8. Security When Publishing Ports

A configuration that “works” does not necessarily have the right access scope.

### 8.1. Loopback Bind vs. All Interfaces

```yaml
# Bind host loopback only: usually suitable for local dev
ports:
  - "127.0.0.1:8080:80"
```

```yaml
# Host IP omitted: may publish on broader interfaces
ports:
  - "8080:80"
```

With the second configuration, Docker normally binds on the addresses configured for publishing by the daemon/platform; in common setups this may include `0.0.0.0`, meaning all applicable IPv4 interfaces. Do not assume that because you test with `localhost`, the service is only reachable from that machine.

**Do not** rely solely on `127.0.0.1` for a high-risk system; exact behavior is also affected by Engine version, Docker Desktop/VM environments, network mode, and forwarding rules. Combine firewalls, application authentication, host access permissions, and testing from the actual network vantage point.

### 8.2. Publish Only Services That Truly Need Host Access

A typical stack has:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"

  db:
    image: postgres:16-alpine
    # No ports: if only internal services need to connect.
```

This is an **example illustrating publishing decisions**, not a standalone runnable PostgreSQL setup since initialization variables are missing. If the API and DB share a Compose network, the API uses `db:5432`; there is no need to open `5432` on the host just for API access.

When using database admin tools, debug dashboards, or Adminer, consider loopback restriction, login mechanisms, and appropriate permissions; do not expose them broadly to the Internet out of habit.

### 8.3. Ports Do Not Replace Secrets, TLS, or Healthchecks

- `ports` defines the **entry point and target port**; it does not automatically encrypt traffic with TLS.
- `app_protocol: https` or `http` is only metadata; it does not create certificates or enable TLS.
- `healthcheck` checks responsiveness via a defined probe; it does not block unauthorized access.
- `depends_on` coordinates startup ordering/conditions; it does not replace port mappings.
- `secrets` supplies sensitive data through the proper channel; do not place tokens or passwords in URLs that get logged during port checks.

## 9. Common Errors and How to Handle Them

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Browser calls `localhost:8080` with no response | Service not running, wrong mapping, or app not listening on target port | `docker compose ps`, `port`, `logs`, verify internal port |
| `port is already allocated` / `address already in use` | Host port already in use by another program/container | Change published port or address the process holding the port |
| Used `"8080:80"` but tried `web:8080` from another container | Confused host port with target port | Inside the Compose network, use `web:80` |
| Used `localhost:8080` from another container | `localhost` points to the calling container, not the host or `web` | Use service name and target port on the shared network |
| `docker compose config` reports error in `ports` | Wrong YAML indentation, missing list dash, or invalid long-syntax field | Verify `services.<name>.ports` and run `config --quiet` |
| Wrote `published: 8080` and a version/tool reports a type error | `published` is defined as a string in the spec | Use `published: "8080"` |
| Set `target: 8080` while Nginx only listens on `80` | Wrong target port | Map to the port the process is actually listening on |
| TCP works, UDP does not | Only TCP declared or app does not serve UDP | Check `/udp` / `protocol: udp` and the UDP listener process |
| Same-network service connects, host cannot | `ports` not published or bound to a different interface | Check mapping and published address |
| Host connects, another machine cannot | Bound to `127.0.0.1`, firewall, or infrastructure blocks forwarding | Verify intent to allow external network access before changing bind |
| Random port changes after recreate | No fixed published host port set | Use `docker compose port SERVICE TARGET` to query |
| Browser reaches Nginx but gets HTTP 404/502 | Port may be fine; path/routing/upstream error | Check app/proxy logs, backend DNS, and healthcheck |
| Declared `network_mode: host` with `ports` | Two network mechanisms incompatible like bridge publish | Pick one network strategy; do not use host networking for port-mapping labs |
| `run` does not open `ports` like `up` does | `docker compose run` does not publish service ports by default | Use `up` for long-lived web services; `run --service-ports` when needed, minding conflicts |
| Two replicas bind the same fixed host port | Containers compete for the same port on one host | Revisit scaling, dynamic ports, or use a reverse proxy/load balancer |

### Layered Investigation Workflow

1. **Configuration:** does `docker compose config` show the expected `host_ip`, `published`, `target`, and `protocol`?
2. **Container:** does `docker compose ps` show the service running; what is the current host mapping?
3. **Actual port:** what address and port does `docker compose port web 80` return?
4. **Process:** is the program inside the container listening on the right target port and interface?
5. **Network:** is the client on the host or in another container? If in a container, do the two services share a network?
6. **Application:** if TCP connects but returns `4xx/5xx`, inspect routing, healthchecks, dependencies, secrets, and logs instead of blindly editing `ports`.

## 10. Self-Check Exercises

**Q1.** Explain `"127.0.0.1:8080:80"`: which number is the host port and which is the port inside the container?

**Answer:** Host IP is `127.0.0.1`; host/published port is `8080`; target/container port is `80`. No protocol is specified so TCP is used by default.

**Q2.** Convert `"127.0.0.1:8080:80/tcp"` to long syntax.

**Answer:**

```yaml
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
```

**Q3.** A service uses `ports: ["8080:3000"]`. The process inside the container still listens on `3000`. What hostname and port should another container on the same network call?

**Answer:** Use `service-name:3000`, e.g., `http://api:3000/`. `8080` is only the published port on the host.

**Q4.** With `ports: ["80"]`, is `http://localhost:80/` on the host guaranteed to be right?

**Answer:** No. Compose/Docker picks an available host port; check `docker compose port SERVICE 80` or `ps` and use the actual port.

**Q5.** Does setting `app_protocol: http` in long syntax automatically start an HTTP server?

**Answer:** No. It is metadata describing the application-layer protocol; the process inside the container must actually serve HTTP on the target port.

**Q6.** Why can two Nginx services both listen on container port `80` and still run concurrently on one Docker host?

**Answer:** Each container has its own network namespace. They only conflict if they try to publish the same non-shareable host IP/host port/protocol tuple; configuring `8080:80` and `8081:80` is valid.

**Q7.** You only want the API to access PostgreSQL inside Compose. Do you need `ports: ["5432:5432"]` on the database?

**Answer:** No. If the API and DB are on the same network, the API calls `db:5432` internally. Only publish the DB port when access from outside the Docker network is required and security has been considered.

**Q8.** Write the short syntax mapping UDP host port `5353` to UDP container port `53`, bound only to host loopback.

**Answer:**

```yaml
ports:
  - "127.0.0.1:5353:53/udp"
```

The mapping is only useful if the service actually serves UDP on port `53`.

**Q9.** A service has `ports: ["127.0.0.1:8080:80"]`, yet another container can still call `web:80`. Is the loopback setting being ignored?

**Answer:** No. `127.0.0.1` restricts the **host published address**; it does not block **internal connections between containers on the same network**. Those are two different connection paths.

**Q10.** After changing the host port from `8080` to `8081` in Compose, is running only `docker compose restart web` enough?

**Answer:** Do not rely on `restart`, because changing `ports` is a container configuration change requiring recreation. Run `docker compose up -d web` so Compose applies the new mapping, then verify with `docker compose port web 80`.

## 11. Summary

- `ports` is used to **publish container ports to the host**; it is not required for communication between services on the same Docker network.
- **Short syntax** like `"127.0.0.1:8080:80/tcp"` fits simple mappings; **always enclose it in quotes**.
- **Long syntax** uses `target`, `published`, `host_ip`, `protocol` and can include `name` and `app_protocol` metadata; `mode` has its own deployment semantics and is not `network_mode`.
- **Target port** must be the port the application actually listens on inside the container; **published port** is the port host-side clients use.
- **Publish only what is needed**, preferring loopback for local labs; do not expose databases or management UIs on all interfaces just for inter-container communication.
- Use `docker compose config`, `ps`, and `port SERVICE TARGET` to verify mappings; to apply port changes, use `up -d` rather than `restart`.
- `ports` does not replace networks, healthchecks, dependencies, TLS, secrets, or access controls; they must be designed together in development/integration-testing stacks.

### Official References

- [Docker Docs — Compose services: ports](https://docs.docker.com/reference/compose-file/services/#ports)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Docker Compose CLI: port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/)
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)

Once you identify **who is calling, from which network, to which port**, you will know whether to declare `ports` in short or long form—or publish no port at all. That is an essential step in making Compose both easy to test and free of unnecessary exposure.
