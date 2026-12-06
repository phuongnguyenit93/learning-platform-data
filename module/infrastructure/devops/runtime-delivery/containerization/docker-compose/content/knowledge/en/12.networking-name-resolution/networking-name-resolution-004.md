# Declaring Multiple Networks to Segment Service Groups in Docker Compose

## Learning Objectives

A multi-container application often has distinct communication groups: a reverse proxy receives requests from users; an API communicates with both the proxy and the database; the database serves only data-processing components. If all services share a single Compose network, the configuration may still run, but communication boundaries are not clearly expressed in the model.

In the **Networking and Name Resolution** chapter, this lesson focuses on declaring **multiple networks** and attaching each service to the right network group. After completing it, you will be able to:

- Explain why a Compose network defines **the scope of connectivity and name resolution**, not just an arbitrary label in YAML.
- Declare two networks, `front` and `back`, with one service attached to **both** to act as an application-layer bridge.
- Understand how to reach services by **service name** such as `api` or `db`, rather than hardcoding container IPs.
- Distinguish `ports` (publishing to the host), `expose` (documenting internal ports), and direct connectivity between containers on the same network.
- Use `internal: true` for its intended purpose, understanding the limits of network segmentation and why networks are not the sole security mechanism.
- Inspect the model with `docker compose config`, observe membership with `docker network inspect`, and run DNS/TCP/HTTP tests to verify actual connectivity.
- Troubleshoot DNS errors, missing shared networks, wrong internal ports, and IP changes when containers are recreated.

> Scope: Docker Compose v2 with a running Docker Engine, illustrated on Docker Engine's common `bridge` network driver. Detailed behavior may differ with Docker Desktop, operating systems, or other network drivers. Examples are designed for development/integration testing environments; production deployments require appropriate security and observability policies.

## 1. Why Does a Compose Project Need Multiple Networks?

When no custom networks are specified for services, Compose typically connects them to a project-managed **default network**. On that shared network, services can locate each other via DNS by service name and communicate on the ports their processes listen on.

This is a convenient starting point, but in a stack with a reverse proxy, API, database, and worker, we often want to make boundaries explicit:

- **Front-facing network (`front`):** for the reverse proxy and API; only the proxy publishes ports to the host.
- **Back-end network (`back`):** for the API and database; the database does not need to appear on the proxy's network.
- **Boundary-spanning service (`api`):** joins both `front` and `back` because the API must accept requests from the proxy while connecting to the DB.
- **Back-end-only service (`db`):** shares no network with the proxy.

~~~mermaid
flowchart LR
    User["Host machine / browser<br/>127.0.0.1:8080"]
    subgraph Front["Network front"]
      Gateway["gateway: Nginx<br/>port 80"]
      ApiFront["api: Python HTTP<br/>port 8000"]
    end
    subgraph Back["Network back<br/>internal: true"]
      ApiBack["api: same container<br/>second network interface"]
      DB["db: MariaDB<br/>port 3306"]
    end
    User -->|"HTTP via port mapping"| Gateway
    Gateway -->|"http://api:8000"| ApiFront
    ApiFront --- ApiBack
    ApiBack -.->|"db:3306"| DB
~~~

The two `api` boxes in the diagram represent **one service/container with two network interfaces**, not two copies of the API.

### What This Model Allows and Disallows

| Service pair | Shared network? | Expected communication capability |
|---|---|---|
| `gateway` → `api` | Yes, `front` | Proxy uses `api:8000` on the `front` network. |
| `api` → `db` | Yes, `back` | API uses `db:3306` on the `back` network. |
| `gateway` → `db` | No | Gateway has no direct DNS/connectivity path across these Compose networks. |
| Host machine → `gateway` | Via `ports` | Accessing `127.0.0.1:8080` forwards to `gateway:80`. |
| Host machine → `db` | No published port | No `localhost:3306` mapping created by Compose for the DB. |

**Do not misunderstand:** Network segmentation limits **default direct connectivity** between container groups. It is not a full application firewall, SQL authorization mechanism, anti-SSRF policy, or absolute guarantee against other forwarding paths. Because `api` participates in both networks, the software inside the API (or a proxy running on it) can still relay data across sides; this is why you must combine authentication, least privilege, and input validation.

## 2. Syntax for Declaring Multiple Networks

In Compose, define networks at the top level:

~~~yaml
networks:
  front:
  back:
    internal: true
~~~

Then each service lists the networks it will join:

~~~yaml
services:
  gateway:
    networks:
      - front

  api:
    networks:
      - front
      - back

  db:
    networks:
      - back
~~~

This is a **membership illustration skeleton**; to be runnable, each service also needs `image` or `build` and other application settings.

Principles:

1. Top-level `networks` **defines network resources**; `services.<service>.networks` **selects networks** for a service.
2. A service can join multiple networks; Compose/Docker attaches additional network endpoints to that container.
3. When a service declares its own `networks:`, it is not automatically attached to the default network just because a default network exists. Explicitly list all networks it needs.
4. `front` and `back` are **logical names within the project**. When Compose manages networks itself, actual names on Docker Engine typically carry a project prefix, such as `split-network-lab_front`.
5. Services must share at least one common network to connect directly by service name within that network's scope. Otherwise, a name like `db` normally will not resolve from a container attached only to `front`.

An `internal: true` network instructs Docker to create a network isolated from external connectivity as supported by the driver. It is especially useful when a DB or cache only needs internal communication, though it does not replace DB permissions and does not stop a service **simultaneously attached to another network** from accessing resources it is permitted to reach.

## 3. Buildable Lab: Gateway + API + MariaDB

We use three services:

- `gateway`: Nginx accepting HTTP from the host and reverse-proxying to the API.
- `api`: Python HTTP server using a public image, also attached to the database network to test connectivity.
- `db`: MariaDB using a named volume, passwords from secret files, and a healthcheck.

To keep the exercise reproducible, use these files:

~~~text
split-network-lab/
├── compose.yaml
├── .env
├── .gitignore
├── nginx/
│   └── default.conf
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

### 3.1. Prepare Local Secret Files

On Linux, macOS, or WSL with OpenSSL:

~~~bash
mkdir -p nginx secrets
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Each file holds a separate password value for the lab. If OpenSSL is unavailable, generate two strong values using a reliable tool rather than reusing a short password for both root and the application user.

In `.gitignore`:

~~~gitignore
secrets/
.env.local
~~~

In `.env` (non-sensitive configuration only):

~~~dotenv
WEB_PORT=8080
~~~

Do not commit secret files or print password contents to logs. Local Compose secrets use files on the host; their file permissions must be protected, and they do not automatically provide the features of a vault system.

### 3.2. Full `compose.yaml` File

~~~yaml
name: split-network-lab

services:
  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - front
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

  api:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      DB_HOST: db
      DB_PORT: "3306"
    volumes:
      - api_data:/srv
    networks:
      front:
        aliases:
          - api-edge
      back: {}
    depends_on:
      db:
        condition: service_healthy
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

  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: lab
      MARIADB_USER: lab
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    networks:
      - back
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true

volumes:
  api_data:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is the configuration for a small development project. Images use release-line tags, which can be updated on the registry; for stricter reproducible testing, pin digests and control image sources according to organizational policy.

### 3.3. `nginx/default.conf` File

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

Nginx uses `api:8000` because `gateway` and `api` are both on `front`. It **does not** need container IPs or port 8000 published to the host. `/healthz` is Nginx's own endpoint; `/` proxies to the Python HTTP server.

Do not mount this Nginx file to a non-existent path or accidentally mount a directory instead of a file. In Compose, `./nginx/default.conf` is resolved relative to the config/project context; create the file before running.

### 3.4. Read the Effective Config Before `up`

~~~bash
docker compose config -q
docker compose config --networks
docker compose config --services
docker compose config
~~~

Check in `config`:

| Component | What you should see |
|---|---|
| `gateway.networks` | Only `front`. |
| `api.networks` | Both `front` and `back`; alias `api-edge` declared only on `front`. |
| `db.networks` | Only `back`. |
| `networks.back.internal` | `true`. |
| `gateway.ports` | Host port interpolated from `WEB_PORT`, default 8080; target 80 in container. |
| `db.secrets` | Two secret files granted to `db`; **not** granted to `gateway`. |
| `db.volumes` | Named volume `db_data` mounted at `/var/lib/mysql`. |

`docker compose config` validates the interpolated and normalized configuration model; it does not create networks or containers and does not guarantee that images, secrets, host ports, or actual network links are valid. If the output contains sensitive environment or build-arg values from another project, do not share the raw output.

## 4. Start Up and Verify the HTTP Path

From the `split-network-lab/` directory:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db api gateway
~~~

Dependency order in the example:

1. `db` initializes data and must reach `healthy`.
2. `api` starts once `db` is healthy; the Python server passes its healthcheck at `127.0.0.1:8000`.
3. `gateway` starts once `api` is healthy and begins accepting requests.

`depends_on: condition: service_healthy` waits for readiness at **startup time**, without making Compose continuously repair future dependency failures. If the DB/HTTP server later dies, a real application still needs timeouts, reconnects, and retries.

### 4.1. Create Content to Confirm Requests Truly Reach the API

Write an HTML file into `api`'s named volume:

~~~bash
docker compose exec -T api sh -c \
  'printf "%s\n" "response-from-api-network" > /srv/index.html'
~~~

Then test from the host:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

Expected output:

- `/healthz` returns HTTP `200` and body `ok` from **Nginx**.
- `/` returns HTTP `200` and body containing `response-from-api-network` served by **Python HTTP server**.
- Gateway logs record the request; Python logs may record the GET request from the Compose network.

If `WEB_PORT` is not 8080, use the resolved port from `docker compose config` or check with `docker compose port gateway 80`. In PowerShell, you can use `curl.exe -i` instead of `curl` to avoid the alias present in some versions.

**What this test proves:** the host can reach `gateway` via the port mapping, and `gateway` can reach `api` on the `front` network. This test **does not yet** verify database credentials or SQL queries. We will test DB connectivity from the API separately.

### 4.2. Verify Gateway Sees the API Over `front`

Inside the Nginx Alpine image, use `wget`:

~~~bash
docker compose exec -T gateway wget -qO- http://api:8000/
docker compose exec -T gateway wget -qO- http://api-edge:8000/
~~~

Both `api` (service name) and `api-edge` (alias declared on `front`) refer to the API service on the network shared with `gateway`. Expected output includes the content of `index.html`.

Alias `api-edge` is not a system-wide global name; it is a name **scoped to the `front` network**. When a service joins multiple networks, aliases can differ per network.

## 5. Test Name Resolution and Connectivity on the `back` Network

Service `api` joins both `front` and `back`; therefore it can find `db` by service name on `back`.

### 5.1. Test DNS and TCP from the API Container

The Python image includes the standard `socket` module. Run:

~~~bash
docker compose exec -T api python -c "import socket; print('db resolves to', socket.gethostbyname('db'))"
~~~

Expected: prints the DB container's current internal IP address. The exact IP depends on the project, network, and run; **do not hardcode the printed address** into config or code.

Test a TCP connection to MariaDB:

~~~bash
docker compose exec -T api python -c "import socket; s = socket.create_connection(('db', 3306), timeout=5); print('db TCP reachable'); s.close()"
~~~

If the DB is listening on port 3306 and the network is healthy, this prints `db TCP reachable`.

**Limitation:** TCP reachability proves only that a network path exists to MariaDB's socket; it does not prove valid username/password, existing schema, or successful SQL queries. When building a real API, execute an authenticated query to validate the business layer.

### 5.2. Test the DB Name from Gateway

From `gateway`, which joins only `front`, run a DNS check using the tool available in the image:

~~~bash
docker compose exec -T gateway sh -c 'nslookup db'
~~~

The Nginx Alpine image includes BusyBox `nslookup`, so this test normally fails with a not-found error for `db` because the DB is only on `back`. **A non-zero exit code is the expected result of an isolation test**, not a broken `gateway` service.

If your image lacks `nslookup`, run an equivalent DNS tool inside a diagnostic container attached to the same network; do not treat `command not found` as evidence of network isolation.

Conversely:

~~~bash
docker compose exec -T gateway sh -c 'nslookup api'
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"
~~~

These tests distinguish two questions: **does the DNS name exist within the network scope?** and **is the target service listening on the required port?**

Do not rely on `ping` as sole evidence: many images lack `ping`, ICMP policies can differ from TCP, and a container can answer ICMP while the port 3306 application is broken.

## 6. Observe Actual Networks via Docker CLI

Compose assigns logical network names; Docker Engine creates network objects with actual names. In the lab with `name: split-network-lab`, the names are typically:

~~~text
split-network-lab_front
split-network-lab_back
~~~

Inspect:

~~~bash
docker network ls
docker network inspect split-network-lab_front
docker network inspect split-network-lab_back
~~~

Read the fields:

- `Driver`: usually `bridge` in the lab.
- `Internal`: `false` for `front` and `true` for `back` in this model.
- `Containers`: containers/endpoints currently attached to the network.
- `IPAM.Config`: address pool selected by Docker for the network.

**Expected membership:**

| Network | Attached containers |
|---|---|
| `split-network-lab_front` | `gateway` and `api`. |
| `split-network-lab_back` | `api` and `db`. |

If the actual names differ (due to `-p`, `COMPOSE_PROJECT_NAME`, or custom `networks.*.name`), obtain them from `docker network ls` or `docker compose config` and inspect the actual objects rather than guessing prefixes.

You can inspect individual containers with `docker inspect`, choosing real names/IDs from `docker compose ps -a`. If the environment contains sensitive variables/secrets, do not post raw `docker inspect` output publicly because it can contain configuration details, including environment variables.

### Why Use Both `config` and `network inspect`?

`config` shows how Compose **intends to create** networks and membership. `docker network inspect` shows which networks Docker Engine **actually created** and which containers are attached. If `config` is right while runtime is wrong, investigate the `up` step, pre-existing networks, container status, and Engine errors rather than editing YAML blindly.

## 7. Distinguishing `ports`, `expose`, and Internal Networks

Example:

~~~yaml
services:
  gateway:
    ports:
      - "127.0.0.1:8080:80"

  api:
    expose:
      - "8000"

  db:
    # Neither ports nor expose declared
    image: mariadb:11.4
~~~

This snippet illustrates **port-related fields**, not a complete standalone stack.

| Declaration | Meaning |
|---|---|
| `ports: ["127.0.0.1:8080:80"]` | Publishes container port 80 to port 8080 on host loopback. |
| `expose: ["8000"]` | Declares an internal port to document/share config intent; does **not** publish to the host. |
| Neither `ports` nor `expose` | Containers on the same network can still connect to ports the application listens on. |

**Important:** `expose` is not "opening ports for services on the same network" in the sense of an enforced ACL allowlist. Containers sharing a network can connect to listening ports even without `expose`; Dockerfile `EXPOSE` is likewise primarily descriptive metadata. Having a network path is also not enough for an app to serve properly: the process must bind an appropriate address (e.g., `0.0.0.0:8000`, not just the container's own `127.0.0.1:8000`).

### Why Not Publish the Database Port in the Lab?

`db` has only `networks: [back]` and no `ports`. The API still reaches it via `db:3306` because they share `back`. Without publishing `3306`, Compose does not create a `127.0.0.1:3306` mapping on the host for the DB, reducing unnecessary exposure surface.

If an admin tool on the host needs to connect to the DB in development, consider controlled publishing (such as binding loopback only), using port forwarding/tunnels, or running the admin tool on the same Compose network. Do not alter the design just for convenience by publishing the DB on all interfaces (`0.0.0.0`) without evaluating authentication and access policies.

## 8. `internal: true`: Purpose and Limits

In the lab, `back` is declared as:

~~~yaml
networks:
  back:
    driver: bridge
    internal: true
~~~

Depending on the Docker driver's capabilities, an internal network is created to isolate attached containers from external connectivity over that network. This fits services that only communicate internally such as DBs, caches, or data-processing workers.

However, keep these distinctions clear:

- `db` is **only** on `back`, so it has no normal outbound path via another Compose network in this lab.
- `api` is on **both `front` and `back`**. Even though `back` is internal, the API may still have outbound access via `front` if the environment and driver allow it. You cannot infer "the API has zero internet access."
- `gateway` does not share `back`, so it cannot directly find `db` via that network's DNS; however, `gateway` can send requests to `api`, and `api` can query `db` per application logic.
- An internal network does not replace DB authentication, strong passwords, SQL user privilege limits, host firewalls, additional network policies, privileged-container controls, or application security rules.

**Design rule:** Attach a service only to the networks it truly needs. A service bridging two network groups is an **intentional communication point**; review its permissions and the traffic it is allowed to forward.

## 9. Service Names, Aliases, and DNS with Multiple Networks

### 9.1. Using Service Names Instead of IPs

In the lab:

~~~text
gateway -> http://api:8000
api     -> db:3306
~~~

Compose sets up name resolution scoped to Docker-managed networks. Service names are much more stable addresses than container IPs. When containers are replaced, IPs can change; applications should **re-resolve names and handle retries** instead of caching an IP indefinitely.

Calling `localhost:3306` from the `api` container normally **does not** reach the database—it looks for port 3306 on the **`api` container itself**. Similarly, from the host you cannot automatically use hostname `db` unless the host has separate DNS configured for that name.

### 9.2. Per-Network Aliases

On `api` in the lab:

~~~yaml
networks:
  front:
    aliases:
      - api-edge
  back: {}
~~~

`api-edge` is declared as an alias only on `front`. Both `gateway` and `api` share `front`, so `gateway` can call `http://api-edge:8000`.

If you want a different name on `back`, you must declare an alias **on `back`** accordingly. Do not assign the same alias to multiple services on one network if you need deterministic targeting; when an alias is shared, which container a hostname points to may not match your intent.

### 9.3. Scaling or Recreating Containers

If you scale a service to multiple replicas, DNS for the service name may return multiple addresses depending on the driver/implementation. Do not rely on result order or fixed IPs. Use appropriate load balancing, retries, and application design.

A practical reverse-proxy gotcha: some Nginx configurations resolve upstream hostnames **at startup** and may cache the old IP. If `api` is recreated while `gateway` keeps running, the proxy may fail connecting to the old IP even after Compose DNS has updated. In the lab, you can restart `gateway` after `api` changes to diagnose; in long-running systems, configure DNS resolver/re-resolution mechanisms appropriate for your proxy version and test failover realistically.

Do not use `container_name` or static IPs merely to avoid handling DNS/reconnection. `container_name` also restricts how some services scale; service discovery and retries are usually the better choice.

## 10. When to Use an External Network Outside the Project

By default, Compose creates and manages networks declared by the project; `docker compose down` can delete project-managed networks after containers leave them, whereas it does not delete networks marked external.

When two projects genuinely need to share a network managed by an infrastructure team, you can use an **external network**. For example, one project might have:

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    networks:
      - shared_edge

networks:
  shared_edge:
    external: true
    name: organization-dev-edge
~~~

The `organization-dev-edge` network **must already exist** before `docker compose up`:

~~~bash
docker network create organization-dev-edge
~~~

This example is a separate scenario from the `front/back` lab; do not run that create command unless you actually intend cross-project sharing. With `external: true`, Compose neither creates that network nor removes it on `down`.

**Architecture warning:** Sharing a network across multiple projects widens connectivity scope and risks alias/name collisions; it can erode natural project isolation boundaries. Choose it only when there is a real requirement, clear ownership, and clear naming conventions.

Top-level `networks.<key>.name` also lets you specify a fixed network name instead of a project-prefixed one; weigh the risk of name collisions and parallel CI runs. For independent test stacks, letting Compose prefix networks by project name is usually safer against collisions.

## 11. Diagnosing Failures with Multiple Networks

| Symptom | Possible cause | Verification / Fix |
|---|---|---|
| `gateway` reports hostname `api` not found | The two services don't share `front`; API isn't attached; or proxy started before name became ready. | Inspect `docker compose config`, `ps -a`, `docker network inspect ..._front`, `logs gateway`, and dependency order. |
| `api` cannot resolve `db` | API lacks `back` or DB isn't attached. | Check membership of both on `back`; run `socket.gethostbyname('db')` from API. |
| `db` resolves, but TCP 3306 is refused | DB isn't listening/finished initializing, container failed, or wrong port used. | Check `docker compose ps -a`, `logs db`, healthcheck, and run `socket.create_connection` after DB is ready. |
| `gateway` cannot resolve `db` | By design `gateway` is only on `front` and `db` is only on `back`. | Confirm this is expected; do not add `gateway` to `back` just to make a test pass. |
| Host cannot call `localhost:8000` | API does not publish port 8000 to the host. | Call published `gateway:8080` or use `docker compose exec` for internal checks. |
| Host cannot call `localhost:8080` | Host port interpolated differently, `gateway` not running/healthy, or Nginx not listening. | Check `docker compose port gateway 80`, `ps`, `logs gateway`, `curl /healthz`. |
| `/healthz` returns 200 but `/` returns 502 | Nginx is running, but upstream API is unreachable, old IP cached, or API not ready. | Test `wget http://api:8000/` from `gateway`, check `logs api gateway` and recent recreations. |
| DB cannot reach the Internet to download packages | `back` is internal and DB only connects to `back`; isolation may be intentional. | Do not add external networks needlessly; bake dependencies into the image beforehand or review operational requirements. |
| A service doesn't see the `default` network | The service declared custom `networks`, so it isn't auto-attached to `default`. | Explicitly list every network the service needs in YAML. |
| `docker network inspect` reports no such network | Not yet `up`, different project name, or resource deleted. | Run `config`, identify actual project and network names via `docker network ls`. |
| API's IP changed and old connections broke | Container recreation changed IP; client/proxy cached old IP or connection. | Use hostname, re-resolve, retry, and check proxy config; don't hardcode IPs. |
| `config -q` passes yet app fails | Valid YAML does not guarantee DNS, ports, secrets, or live DB readiness. | Combine `ps`, `logs`, `network inspect`, and real requests/TCP/SQL checks. |

### Recommended Investigation Sequence

~~~mermaid
flowchart TD
    Start["Service A cannot call Service B"] --> Config["Check docker compose config"]
    Config --> Common{"Do A and B share a network?"}
    Common -->|No| Fix["Fix service.networks<br/>per desired boundaries"]
    Common -->|Yes| Runtime["ps -a and network inspect"]
    Runtime --> Attached{"Are both containers actually attached?"}
    Attached -->|No| Check["Read logs, status,<br/>and docker compose up errors"]
    Attached -->|Yes| DNS["Test service name DNS<br/>from inside A"]
    DNS --> Resolve{"Does it resolve?"}
    Resolve -->|No| Name["Check names, aliases,<br/>and network scope"]
    Resolve -->|Yes| TCP["Check internal port,<br/>listening process, healthcheck"]
    TCP --> App["Check HTTP/SQL<br/>and business auth"]
~~~

During investigation, avoid treating a `docker compose logs` command exiting 0 as proof that a service has no errors. `logs` only reads log output; request outcomes or business checks must be verified separately.

## 12. Combining Networks with Dependencies, Variables, Secrets, and Volumes

Network segmentation is only part of a multi-service Compose setup:

| Component | Role in three-tier model | What to check |
|---|---|---|
| `services.*.networks` | Controls which services can connect directly on `front`/`back`. | Membership via `config` and `network inspect`. |
| `depends_on` + `healthcheck` | Helps ensure proper startup order when DB/API need initialization time. | `ps`, `logs`, and test requests after becoming healthy. |
| `environment.DB_HOST=db` | Passes the logical hostname to the API app. | Value inside container and `db` DNS from API; never `localhost`. |
| `db` `secrets` | Provides password file paths to the MariaDB image. | Host files exist/are protected; MariaDB initializes successfully; passwords never logged. |
| `volumes.db_data` | Preserves DB data across container recreations. | Write test → `down`/`up` → read back; avoid `down -v` if data must be kept. |
| `gateway` `ports` | Defines the path from host into the reverse proxy. | `docker compose port gateway 80` and real HTTP requests. |

If a real application needs to query MariaDB, include an appropriate DB driver in the API image and test SQL using a least-privilege account. The Python HTTP server in this lab **proves only HTTP and TCP connectivity**, not SQL authentication. For full integration testing, add data read/write checks through the API to verify the entire **gateway → API → DB** path.

In CI, you can run steps in order: `docker compose config -q` → `docker compose up -d --wait` (if supported by your version) → run required DNS/TCP/HTTP/SQL checks → save `ps -a`/`logs` on failure → `docker compose down`. Keep project names, environment variable sources, and networks isolated per CI job so parallel runs do not collide on resources.

## 13. Hands-On Exercises

### Exercise A — Map the Network Boundaries

For the deployed lab, tabulate the three services and two networks, showing which pairs share a network. Answer:

1. Why does `gateway` not need to be on `back`?
2. Why must `api` be on both `front` and `back`?
3. Why does `db` not need to publish `3306` to the host for the API to use it?
4. Why does `internal: true` on `back` not prove `api` cannot reach the Internet through another network?

**Completion criteria:** Answer accurately based on membership and request flows, not on assuming "same project means they can definitely see each other."

### Exercise B — Prove DNS Depends on Network Scope

Run:

~~~bash
docker compose exec -T gateway sh -c 'nslookup api'
docker compose exec -T gateway sh -c 'nslookup db'
docker compose exec -T api python -c "import socket; print(socket.gethostbyname('db'))"
~~~

**Completion criteria:** `gateway` resolves `api` but cannot resolve `db` on `front`, while `api` resolves `db` on `back`. Record the technical reason the expected failure occurred; do not edit the config just to make every command succeed.

### Exercise C — Verify Host → Proxy → API HTTP Flow

From the host:

~~~bash
docker compose port gateway 80
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/
~~~

**Completion criteria:** `/healthz` from Nginx returns `ok`; `/` returns the API's `index.html` content; explain why host port 8080 differs from `gateway` port 80 and `api` port 8000.

### Exercise D — Intentionally Introduce a Network Error

In a test copy of the lab, temporarily remove `back` from `api.networks` while keeping `depends_on: db`. Run:

~~~bash
docker compose config
docker compose up -d
docker compose ps -a
~~~

Then test `socket.gethostbyname('db')` from `api`. With the new network membership, `api` no longer shares a network with `db`, so `db` DNS from `api` fails as expected. This demonstrates that `depends_on` **does not automatically create a network connection** between services; it primarily orchestrates startup order/conditions.

Restore `back` for `api` and re-run `docker compose up -d`. Whenever edits cause containers to be recreated, verify the actual network via `network inspect` rather than reading only the config file.

### Exercise E — Add a New Network Group for Monitoring

Suppose you add a `metrics` service that needs to scrape metrics from `api` without needing database access. Propose an `observability` network: attach `metrics` and `api` to it, excluding `db` and `gateway` unless justified. Describe how the metrics endpoint and healthchecks will be verified. Do not use `ports` to expose every endpoint to the host unless external access is required.

### Exercise F — Persistent Data Independent of IP

In an app with real DB connectivity, write sample data into `db_data`, then run `docker compose down` and `up -d` to confirm data persists. Compare the DB container IP before and after. **Completion criteria:** Explain why the app uses hostname `db` instead of a dynamic IP, and why the named volume—not the network—is the data-persistence mechanism.

## Self-Check Questions

1. When a service does not declare a network, which network does Compose normally use? When it explicitly declares `networks: [front]`, is it still auto-attached to the default network?
2. In the three-tier model, which service bridges `front` and `back`, and why is that necessary?
3. Why can `gateway` call `api:8000` without `ports: ["8000:8000"]` on the `api` service?
4. Does `expose` publish a port on the host or act as a firewall ACL between containers on the same network?
5. What does `internal: true` mean for the `back` network? Why does it not automatically protect the entire system?
6. What is the scope of `aliases`? What happens if multiple services share the same alias?
7. To prove `api` can actually use MariaDB, why is checking DNS alone insufficient? What business-level check is still missing from a TCP check?
8. Why should you not put a container IP into `DB_HOST`? When a container is recreated, what must the application/proxy do?
9. When should `external: true` be used for a network, and what are the risks of sharing a network across projects?
10. If `docker compose config -q` passes yet `gateway` returns `502`, which commands would you use to isolate the issue?

**Key Takeaway:** Declaring multiple networks in Compose expresses **which service groups need to communicate with each other**. Place `gateway` on the front network, `db` on the back network, and `api` bridging both; connect by service name and internal port, publishing only necessary ports to the host. Use `docker compose config` to read intent, `docker network inspect` to verify membership, and then run real DNS/TCP/HTTP/SQL checks to confirm your multi-container stack works properly.
