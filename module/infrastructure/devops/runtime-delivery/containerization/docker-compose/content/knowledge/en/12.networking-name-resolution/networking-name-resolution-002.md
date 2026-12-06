# Using Service Names Instead of Changing IP Addresses

In Docker Compose, a multi-container application typically has components such as `frontend`, `api`, `db`, and `worker`. An error-prone way to connect them is taking the IP address of the database container—for example `172.20.0.3`—and writing it directly into the API's `DATABASE_HOST` variable. That might work today, but it is brittle: **when Compose recreates a container, its IP address can change**.

The recommended approach in most Docker Compose stacks is **connecting by service name over a network that both containers join**. For instance, the API calls PostgreSQL using hostname `db` and internal port `5432`, rather than fixing a container IP. Docker provides name resolution inside Docker-managed networks, keeping the application independent of a specific point-in-time IP address.

This lesson belongs to the **Networking and Name Resolution** chapter of the **DEVOPS_DOCKER_COMPOSE** module. It focuses on how service discovery works, distinguishing internal DNS from host-published ports, understanding the impact of container recreation, network design, testing with a runnable stack, and troubleshooting connection errors. These concepts support building reproducible development/integration testing environments alongside volumes, environment variables, healthchecks, dependencies, and secrets.

## 1. What Will You Be Able to Do After This Lesson?

You will be able to:

1. Explain the difference between a **service name**, **container name**, **container IP**, and **host address**.
2. Use a **service name** as the hostname to call another service over a shared Compose network.
3. Choose the **port inside the container** rather than confusing it with the port published on the host.
4. Understand why recreating a container can change its IP and why clients must **reconnect and re-resolve names** when disconnected.
5. Know when two services **cannot** find each other by name because they are on different networks.
6. Distinguish DNS, TCP connectivity, and **healthy/readiness** state when diagnosing failures.
7. Run an Nginx + Python client example and observe DNS and HTTP before and after recreation.

**Prerequisites:** Docker Engine/Docker Desktop and the Docker Compose plugin installed, daemon running, and ability to pull `nginx:stable-alpine` and `python:3.12-alpine` if not already cached locally. Examples use `docker compose` syntax (modern Compose plugin).

## 2. A Service Has a Stable Name; a Container Has a Dynamic IP

Consider a service in `compose.yaml`:

```yaml
services:
  db:
    image: postgres:16-alpine
```

Here, `db` is the **service name defined by the author**. Compose manages one or more containers belonging to that service. When a container is created, Docker attaches it to a network and assigns an IP address based on the network configuration.

An IP address is a property of a **container's current network attachment**, not a permanent contract that applications should store long-term. When a container is recreated due to an image change, configuration change, or explicit `--force-recreate`:

- The old container can be stopped, detached from the network, and removed.
- A new container joins the network and may receive a **different IP**.
- The service name `db` continues to be used by Compose/Docker for name resolution on the appropriate network.
- Existing open TCP connections to the old container may drop; the application needs reconnect/retry logic.

**Note:** "IP can change" **does not mean every recreation is guaranteed to change the IP**. Docker may reassign the same IP depending on allocation state. Therefore, observing an unchanged IP once **does not invalidate** the rule against hardcoding IPs.

### 2.1. Four Identifiers to Distinguish

| Type | Example | Should other services use it to connect? |
| --- | --- | --- |
| **Service name** | `db`, `api`, `web` | **Yes**, when both services share a network and the name is unambiguous |
| **Container name** | e.g., `shop-db-1` | Should not be an application connection contract; depends on project/scale and Compose naming |
| **Container IP** | `172.20.0.3` | Should not be hardcoded because it changes across lifecycle/network events |
| **Host IP or DNS** | `localhost:8080` on host | Used when the client is **outside the Docker network** and the service publishes a port |

The service name is a **logical** identifier: we still call `db` even after the underlying instance changes. Container name, container ID, and IP are implementation details that can change when recreating or scaling.

## 3. How Does Docker Compose Resolve Service Names?

By default, when running a Compose project whose services do not declare custom networks, Compose sets up a **project-specific default network** and attaches the project's services to it. On this network, Docker provides DNS resolution for service names.

Example:

```yaml
name: store-demo

services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db

  db:
    image: postgres:16-alpine
```

This is a **structural example to illustrate DNS**, not a runnable stack because `example/api:1.0` is a placeholder image and PostgreSQL requires appropriate initialization configuration.

With both services on the default network:

1. A process inside the `api` container requests DNS resolution for hostname `db`.
2. Docker's DNS mechanism on the network returns the matching endpoint address(es) for the `db` service.
3. The client connects to the **current IP** on the **container port** that the database is listening on, such as `5432`.
4. When `db` is recreated and its IP changes, subsequent name lookups can return the new endpoint.

You can visualize this as:

```mermaid
flowchart LR
    A["api container"] -->|"DNS lookup: db"| D["Docker DNS on Compose network"]
    D -->|"current IP of db"| A
    A -->|"TCP db:5432"| B["db container"]
    B -.->|"recreate: IP may change"| N["new db container"]
    D -.->|"updates endpoint"| N
```

**Key condition:** the service must **share at least one network** with the caller. The name `db` does not become public Internet DNS and is not automatically reachable from the host's terminal.

### 3.1. Scope of Service Names

Docker DNS is **scoped per network**. This leads to important conclusions:

- Two services in the same project on the same default network can normally find each other by service name.
- Two services in the same project assigned to **two disjoint networks** have no direct DNS/service discovery across those networks.
- Two different Compose projects normally have **separate default networks**; service `db` in Project A does not automatically appear in Project B's network.
- If you intentionally attach multiple projects to the same **external network**, names/aliases can become visible across that shared network; in that case, avoid name collisions and control access permissions.

For Docker-managed bridge networks, Docker typically runs an embedded DNS server for name resolution. You may see a resolver address like `127.0.0.11` inside a container, but **do not hardcode this address** into your application: implementation details and Docker environments may vary.

## 4. Connect by Service Name and Container Port, Not Host Port

A very common mistake is confusing these three forms:

```text
http://localhost:8080    ← a client running on the host machine
http://web:80            ← another container on the same Compose network
http://172.20.0.3:80     ← current container IP, should not be hardcoded
```

Suppose Nginx is declared as:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

The `ports` line follows the form `HOST_IP:HOST_PORT:CONTAINER_PORT`:

| Component | Meaning |
| --- | --- |
| `127.0.0.1` | Publishes only on the **Docker host** loopback interface in this example config |
| `8080` | Port that a client **on the host** uses to reach Nginx |
| `80` | Port that Nginx **inside the container** listens on |

Therefore:

- From the **host machine**, open `http://localhost:8080`.
- From a **`client` container on the same network**, call `http://web:80/` (or `http://web/` since HTTP defaults to port 80).
- From **inside the `web` container itself**, `http://127.0.0.1:80/` can call that container's Nginx process.

Do not call `http://localhost:8080` from the `client` container expecting to reach `web`. **`localhost` inside a container is that container's own loopback**, not another service's loopback or the host machine by default.

### 4.1. Is `ports` Needed for Two Containers to Call Each Other?

**No.** If `web` listens on port `80` on the appropriate interface and `client` is on the same network, `client` can call `http://web:80/` **even when `web` does not declare `ports`**.

`ports` is used to **publish a container port outside the Docker network**, such as for a browser on the host or testing tools running outside the stack. It does not create service names, is not required for internal traffic, and does not substitute for two services sharing a network.

`expose:` is also not a prerequisite for other services to access a listening port on the same network. It documents provided ports at the configuration level; what actually matters at runtime is that **the process listens on the right port, right interface, and network connectivity permits it**.

### 4.2. What If an Application Binds Only to `127.0.0.1` Inside the Container?

Suppose an API uses port `3000` but the server starts with:

```text
Listening on 127.0.0.1:3000
```

Another container calling `http://api:3000` may receive `connection refused` even though DNS for `api` resolves properly. The reason is that the API process is listening only on **the `api` container's loopback**, not on the network interface reachable by other containers.

In containerized environments, web servers usually need to bind `0.0.0.0` (or the appropriate interface address), for example:

```text
Listening on 0.0.0.0:3000
```

**Binding `0.0.0.0` alone does not automatically publish the port to the host.** Whether clients outside the Docker network can connect still depends on `ports`, network policies, and firewalls. Serving traffic also requires authentication/authorization mechanisms where appropriate; service name DNS is not a security layer.

## 5. Hands-On Lab: Nginx and Python Client Connecting via `web`

This lab uses **two services**: an Nginx server serving HTTP and a Python client checking DNS/HTTP. The client does not need to know Nginx's specific IP; we will test before and after recreating the `web` container.

### 5.1. Create the Compose File

Create a directory `compose-dns-lab`, then create `compose.yaml`:

```yaml
name: compose-dns-lab

services:
  web:
    image: nginx:stable-alpine
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: python:3.12-alpine
    profiles:
      - tools
    networks:
      - backend
    depends_on:
      web:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import socket
        import urllib.request

        name = "web"
        addresses = sorted({
            item[4][0] for item in socket.getaddrinfo(
                name, 80, type=socket.SOCK_STREAM
            )
        })
        print("DNS web =", addresses)

        with urllib.request.urlopen("http://web:80/", timeout=5) as response:
            print("HTTP status =", response.status)

networks:
  backend:
```

Configuration explanation:

- `web` and `client` join the same `backend` network. Compose usually prefixes the actual Docker network name with the project name, e.g., `compose-dns-lab_backend`.
- `web` **does not declare `ports`**, because in this lab only an **internal** client needs to access Nginx.
- The `web` healthcheck calls `127.0.0.1` **inside the Nginx container itself**. It checks Nginx's HTTP server and is unrelated to the Python client's loopback.
- `client` uses `profiles: [tools]` so it does not run continuously as a long-lived background service; we invoke it explicitly with `docker compose run`.
- `client.depends_on.web.condition: service_healthy` tells Compose to prepare and wait for Nginx to become healthy **when starting the client per the dependency relationship**.
- Python's `socket.getaddrinfo("web", 80)` prints the DNS addresses returned at call time; `urllib.request.urlopen("http://web:80/")` tests the actual HTTP connection.
- There are no hardcoded IP addresses in the client configuration.

**Why doesn't the guide print a fixed IP in the answer?** The subnet and IP chosen by Docker depend on existing networks on your machine; any `172.x.y.z` example should be treated as illustrative only.

### 5.2. Validate and Start Nginx

Open a terminal in `compose-dns-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d web
docker compose ps
```

Wait for `web`'s status to become `healthy`. If the image is not cached locally, Docker may need to pull it from the registry. No host ports are published here, so **do not expect `http://localhost:8080` on the host to work** at this step.

Verify directly inside Nginx:

```bash
docker compose exec web wget -q -O - http://127.0.0.1/
```

The output is normally Nginx's default HTML because the command runs **inside the `web` container** and accesses Nginx over internal loopback.

### 5.3. Make an HTTP Call by Service Name Without an IP

Run the one-off client container:

```bash
docker compose run --rm client
```

Expected output looks similar to:

```text
DNS web = ['172.xx.xx.xx']
HTTP status = 200
```

The displayed IP is an **observed value on your machine**, not a value to copy into code. The important line is HTTP status 200 from URL `http://web:80/`.

`docker compose run --rm client` creates a one-off container from the `client` service and removes it after the command completes. Even though `client` belongs to the `tools` profile, invoking it **explicitly** is valid; Compose handles the `web` dependency as configured if needed.

If you want to inspect DNS only without sending HTTP, you can run a separate Python command:

```bash
docker compose run --rm client python -c "import socket; print(socket.gethostbyname('web'))"
```

This overrides the `client` service's `command` for the one-off container. It still uses the `backend` network and can resolve `web`. When a service has multiple endpoints/replicas, a single `gethostbyname` call may show only **one** result, so do not use it to infer complete traffic distribution behavior.

### 5.4. Recreate Nginx and Observe DNS Instead of Assuming an Immutable IP

Run:

```bash
docker compose up -d --force-recreate web
docker compose ps
docker compose run --rm client
```

The purpose of `--force-recreate` is to force creation of a new `web` container even when the image and configuration have not changed. The new Python client looks up hostname `web` again and connects over HTTP via the service name.

Compare the `DNS web = ...` line between the two runs:

- If the IP is **different**, you have directly observed the benefit of service names: the client code still calls `web` without any config changes.
- If the IP is **the same**, that is also valid because Docker can reassign the same address. What matters is verifying that connecting by service name still works after recreation.
- The `web` container will normally have a **new container ID**, even though the service name `web` is unchanged.

You can check the `web` container ID with:

```bash
docker compose ps -q web
```

You do not need to capture this ID and hardcode it in applications; the ID is only useful for lifecycle inspection/debugging.

**Consistency during recreation:** Connections to the old container may drop during the transition. A long-running client may still hold an open connection pool or stale DNS cache; it needs retry logic, closing broken connections, and re-resolving names as appropriate. DNS service discovery helps locate the new endpoint but **does not guarantee zero downtime by itself**.

### 5.5. Enable a Host Port If You Want to Test from a Browser

If you need to access Nginx from the host, add this under the `web` service:

```yaml
    ports:
      - "127.0.0.1:8080:80"
```

This is only a **snippet to insert**, not a standalone Compose file. Then run:

```bash
docker compose config --quiet
docker compose up -d web
```

- Browser **on the host**: `http://localhost:8080/`.
- Python **inside the `client` container**: still uses `http://web:80/`, **not** switching to `web:8080`.
- If port `8080` on the host is already in use, change the host port (for example `8081:80`), while container port `80` and URL `http://web:80/` stay unchanged.

### 5.6. Clean Up the Environment

```bash
docker compose down
```

This lab has no database or named volume. In a real stack containing PostgreSQL on a named volume, regular `docker compose down` preserves the named volume; **do not use `down -v` unless you deliberately accept deleting the data**.

## 6. Custom Networks and Name Resolution Scope

When you want to separate a public web tier from a private database tier, you can use two networks:

```yaml
name: layered-app

services:
  frontend:
    image: nginx:stable-alpine
    networks:
      - frontend_net

  api:
    image: alpine:3.20
    command: ["sleep", "infinity"]
    networks:
      - frontend_net
      - backend_net

  db:
    image: redis:7-alpine
    networks:
      - backend_net

networks:
  frontend_net:
  backend_net:
```

This example illustrates **network topology**; the `api` container simply runs sleep to make inspecting attachments easy and is not a full business API. It works as a diagram-reading lab, not as proof that Redis is authenticated or secured.

```mermaid
flowchart LR
    subgraph FN["frontend_net"]
      F["frontend"] --- A["api"]
    end
    subgraph BN["backend_net"]
      A2["api"] --- D["db"]
    end
    A --- A2
```

Meaning:

- `frontend` and `api` share `frontend_net`, so they can find each other by service name on that network.
- `api` and `db` share `backend_net`, so the API can reach Redis at `db:6379`.
- `frontend` **shares no network with `db`**, so there is no direct connectivity/service discovery over these declared Compose networks.
- `api` sits on **both networks**, acting as a bridge at the **application layer** if it handles requests from `frontend` and then queries the database. Attaching a container to two networks **does not automatically turn it into a packet-forwarding router**.

Segmenting networks reduces unnecessary connectivity surfaces, but **network segmentation does not replace authentication, authorization, and secrets**. A service permitted to reach Redis must still enforce appropriate data-access policies.

### 6.1. Can Service Names in Different Projects Reach Each Other Automatically?

Normally **no**, because two Compose projects use different default networks, such as `projectA_default` and `projectB_default`. Naming a service `db` in both projects does not make them automatically visible to one another.

If cross-project communication is needed, you can intentionally use an existing **external network** and attach the required services to that shared network. When doing so:

- Limit which services actually join the shared network.
- Choose clear names or aliases to avoid colliding with services from other projects.
- Do not treat service names on a shared network as a security identity; connection permissions must be controlled additionally.
- Do not assume Compose will create an external network for you if it does not exist yet; the resource generally needs to be provisioned beforehand via Docker/network provisioning.

## 7. Network Aliases, `hostname`, and `container_name`: When to Use Each?

Service names are usually sufficient. Compose also supports **per-network aliases**:

```yaml
services:
  web:
    image: nginx:stable-alpine
    networks:
      backend:
        aliases:
          - public-site

networks:
  backend:
```

Other containers on the `backend` network can use either the service name `web` or the alias `public-site`. Aliases are useful when an additional logical name is needed during application transitions or when multiple components expect a consistent name.

**Warning:** Aliases are network-scoped; if multiple containers/services share **the same alias**, which endpoint that name resolves to should not be treated as deterministic. Do not use duplicate aliases to implement guaranteed load distribution without understanding how the DNS platform and clients handle multiple results.

Distinctions:

| Declaration | What does it change? | Is it the best way to avoid changing IPs? |
| --- | --- | --- |
| **Service name** under `services:` | Logical identifier of the service on Compose networks | **Yes, the default choice** |
| `networks.<network>.aliases` | Adds resolution names per network | Use when extra naming is needed |
| `hostname:` | Sets the hostname the container sees for itself | Does not replace the principle of connecting via service name on a shared network |
| `container_name:` | Fixes the Docker container name | Usually **unnecessary**; can restrict scaling a service to multiple replicas |
| `extra_hosts:` | Adds static name → IP mappings in the container's hosts config | Unsuitable for Compose services with changing IPs; mappings easily go stale |
| `ipv4_address:` with matching IPAM | Requests a fixed IP on a specifically configured network | Use in special cases; trades off reproducibility/scaling and flexibility |

Do not use `extra_hosts` with an IP retrieved from `docker inspect` as a default solution for service resolution. That turns dynamic information into static configuration and will break when container lifecycles change.

### 7.1. What About Scaling a Service to Multiple Containers?

Example:

```bash
docker compose up -d --scale web=2 web
```

When a service has multiple replicas and is not blocked by settings such as `container_name` or an unshareable fixed host port, DNS/service discovery may involve **multiple endpoints**. **Do not assume** a service name always has a single IP or that DNS will provide load balancing, health-aware routing, and session stickiness matching application expectations.

Clients must handle multiple DNS results, re-establish connections when an endpoint disappears, and implement reasonable retries. For production traffic requiring strict load balancing, health checking, and zero-downtime rollouts, use a reverse proxy/load balancer or an appropriate orchestration platform.

**Do not directly run a scale-to-two-replicas command in a lab before reviewing the config** if the service publishes a fixed host port, because containers may collide on the binding.

## 8. `depends_on` and Healthchecks Are Not DNS

Three questions are often conflated:

1. **DNS:** does hostname `db` resolve on the client's network?
2. **TCP/HTTP:** is a process listening on the appropriate port and accepting connections?
3. **Readiness:** is the service ready to handle real application operations?

A hostname resolving properly **does not prove** the database accepts logins. Likewise, `depends_on` does not make a service name resolvable if two services are separated by network configuration.

Example:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
    networks:
      - backend

networks:
  backend:
```

This is a **dependency-illustration example**, not standalone runnable: the API image is a placeholder and PostgreSQL still needs proper initialization variables. In Compose, `$$` in the healthcheck string passes a literal `$` to the shell running **inside the container**, rather than interpolating it as a host variable.

Meaning:

- `networks: [backend]` establishes **connectivity and name resolution conditions** between the two services.
- `depends_on: db: condition: service_healthy` tells Compose to wait for `db` to report healthy before starting `api` during dependency orchestration.
- `healthcheck` is a health probe defined by the author.
- The API application still needs **timeouts, retries, reconnects, and error handling** if PostgreSQL stops later.

**Do not hardcode an IP to "work around" DNS when hitting a readiness error.** If `db` already resolves but connections are refused, inspect the process, port, healthcheck, credentials, and logs; replacing the hostname with an IP will not fix an unready database.

## 9. Diagnosing Issues Layer by Layer

| Symptom | Likely cause | Systematic verification |
| --- | --- | --- |
| `Name or service not known`, `no such host` | Wrong service name, containers not on a shared network, service/endpoint not ready | Check `services:`, `networks:`, container status, test resolution with Python |
| `db` works from `api` but not from the host | Docker service DNS belongs to container networks, not the host machine's DNS | From the host, use the published address/port; from containers, use the service name |
| `Connection refused` to `web:80` | DNS may be right, but the server isn't running or isn't listening on that interface/port | Check `ps`, `logs`, internal port, and bind address |
| HTTP from host at `localhost:8080` fails | Port not published, wrong host port, or port already occupied | Check `ports`, `docker compose ps`, and Docker host state |
| Client calls `web:8080` while container listens on `80` | Confused host published port with container port | From a client on the same network, use `web:80` |
| IP changed after recreate; old connections fail | Client holding stale socket/pool or cached DNS endpoint | Bounded retries, close broken connections, re-resolve name |
| `depends_on` is configured but API still fails on DB | Startup order is not readiness, or credential/schema error | Healthcheck, retries, DB logs, migrations, secrets |
| `web` works on network A but unreachable from B | No shared network | Attach both services to the required shared network; don't broaden access indiscriminately |
| Alias returns an unexpected endpoint | Duplicate alias across multiple services/containers | Use unique aliases per network and inspect topology |
| Service runs but returns `503` or `404` | DNS/network may already be working; error is in routing or application logic | Check logs, URL, routes, backend health, and proxy config |

### 9.1. Safe Verification Command Set for the Lab

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --tail=50 web
docker compose run --rm client
```

For internal DNS, prefer **testing from a container on the same network** rather than inferring from `ping web` on the host. In this lesson, Python uses the standard library's `socket.getaddrinfo` and `urllib.request`, so there is no need to install `dig`, `nslookup`, or `curl` in the client image.

To inspect which network services are attached to, you can inspect the Docker network when needed:

```bash
docker network ls
docker network inspect compose-dns-lab_backend
```

`compose-dns-lab_backend` is the expected project-prefixed name in this example, and may differ if you change the project name or configure `networks.*.name`. `network inspect` can print container infrastructure details, so **do not carelessly post raw output to public issue trackers**.

### 9.2. When to Suspect the Application Instead of DNS?

If a client successfully resolves `web` and opens a TCP connection but receives `401`, `404`, or `500`, the problem has largely shifted to **authentication, HTTP routing, or the application**. Likewise, connecting to PostgreSQL successfully but getting `password authentication failed` shows DNS/TCP got far enough for the database to process authentication; check credentials or permissions rather than replacing the service name with an IP.

For timeout errors, either the network or the application could be the cause. Combine DNS lookups, target port checks, service logs, healthchecks, and network policies instead of guessing from a single error message.

## 10. Extended Practice: Service Names, Data, and Secrets in a Multi-Container Stack

An application with `api` and `db` commonly needs declarations such as:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - backend

  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend

networks:
  backend:

volumes:
  pgdata:
```

This example illustrates **connectivity and mounts**, and is not standalone runnable because it lacks PostgreSQL initialization configuration and a real API image.

From this example, draw the distinct boundaries:

- `DB_HOST=db`: specifies only the **service name**, containing no container IP.
- `DB_PORT=5432`: specifies only the **port inside the database container** on the shared network; no need to publish the database to the host.
- `pgdata`: named volume persisting database data across container replacements; it **does not determine IP or DNS**.
- `networks: [backend]`: ensures both services are attached to the same network; does not replace DB authentication.
- Credentials/secrets: must be supplied through an appropriate secure mechanism; **never put passwords in hostnames, query strings, or logs**.
- `depends_on`/healthchecks: add startup coordination if needed, but the application must still retry on dropped connections.

If the development team wants the database unreachable from outside the Docker host, **you normally do not declare `ports` on `db`**. The API still accesses it internally via `db:5432`. If a test environment needs host access to the DB, publish the port intentionally and restrict the interface/permissions; that is a separate requirement from service discovery.

## 11. Self-Check Exercises

**Question 1.** Compose has two services `api` and `db` on the same network. `db` was just recreated and received a new IP. Should the API use `db:5432` or the old IP to connect?

**Answer:** Use `db:5432`. The service name is a more stable identifier than a container IP. The API still needs retry/reconnect logic if an old connection dropped during the transition.

**Question 2.** Service `web` has `ports: ["127.0.0.1:8080:80"]`. Client is another container on the same network. Which URL is correct: `http://web:8080/`, `http://localhost:8080/`, or `http://web:80/`?

**Answer:** `http://web:80/`. Port `8080` is the published host port; `localhost` inside the client is the client's own loopback.

**Question 3.** Remove `ports` completely from the Nginx service while keeping both services on the same network. Can the Python client still access `http://web:80/`?

**Answer:** Yes, provided Nginx is listening on the right port/interface and the network permits it. `ports` is only required when publishing to the host, not for container-to-container traffic.

**Question 4.** Two services belong to the same project, but one is only on `frontend_net` and the other is only on `backend_net`. Can they automatically use service names to connect directly?

**Answer:** No. Name resolution and connectivity are scoped per network; they must share at least one appropriate network. Being in the same project **does not** guarantee services share the same networks once explicit network segmentation is configured.

**Question 5.** You run `docker compose up -d --force-recreate web`, yet the new IP matches the old IP. Should you switch to using a fixed IP?

**Answer:** No. Docker can reassign the same IP, but makes no guarantee to preserve IPs across container replacements. Keep using the service name as the hostname.

**Question 6.** The API resolves `db`, but logs show `connection refused`. Should you use `extra_hosts` to map `db` to the IP you just found?

**Answer:** No. If the name already resolves, check whether the DB process is running, its bind address, internal port, healthcheck, and connection timing. Static IP mappings go stale easily and do not solve a server that is not listening.

**Question 7.** Does Compose `depends_on: db: condition: service_healthy` cause the API to reconnect automatically if the database restarts an hour later?

**Answer:** No. That condition assists startup orchestration; the application itself must implement timeouts, retries, and reconnection when the service later loses connectivity.

**Question 8.** Why can't you grab `db`'s IP address once with `docker inspect` and put it into `DATABASE_HOST` for every CI run?

**Answer:** Because each CI run/project may create different networks and containers, and IP addresses are dynamically allocated and can change on recreation. The service name on the proper network is the appropriate connection contract.

**Question 9.** When two Compose projects both have a service named `db`, does a service in Project A automatically reach Project B's DB using `db`?

**Answer:** Normally no, because they are on different default networks. Cross-project communication requires a shared network configuration or controlled external endpoint; name collisions on a shared network must be avoided.

**Question 10.** If a client receives HTTP 404 from `http://web:80/missing`, what does that say about DNS?

**Answer:** It shows the client got all the way to the HTTP server to receive a 404 response; do not blame DNS by default. Check the path, route, or application/proxy configuration.

## 12. Summary

- **Define service names under `services:` and use those names as hostnames** from other containers on a shared Compose network, e.g., `db:5432` or `http://web:80/`.
- **Do not hardcode container IPs**: IPs can change when recreating, scaling, or changing networks, whereas service names continue resolving to the current endpoint.
- **Distinguish host ports from container ports**: `127.0.0.1:8080:80` serves access from the host; between containers, use the service name and port **80**.
- **`localhost` must always be interpreted from the calling process's location**: inside each container, it points to that container itself.
- **DNS is scoped per network**: being in the same project is not enough if you attach services to separate networks; aliases are also network-scoped.
- **DNS is not readiness**: correct name resolution is not enough—the application must listen on the right interface/port, be healthy, and include retry logic.
- **Networks, volumes, environment variables, secrets, and dependencies are separate responsibilities**. Using service names makes connectivity flexible, but does not automatically replace authorization, persistent data, or credential protection.

### Official Documentation for Further Reading

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Networks top-level element](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — Services: networks and aliases](https://docs.docker.com/reference/compose-file/services/#networks)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)

In a reproducible stack, **service names describe where to connect, while Docker manages the current network endpoint**. Once you grasp that distinction, you can swap images, recreate containers, segment networks, and run integration tests without manually updating brittle IP addresses.
