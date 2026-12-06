# Understanding Why `expose` Does Not Replace a Firewall or Network Segmentation in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Ports and Access  
> **Lesson:** Understanding Why `expose` Does Not Replace a Firewall or Network Segmentation

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **application listening on a port**, `expose` in Compose, `EXPOSE` in a Dockerfile, and `ports` for publishing a port to the host.
2. Explain why **omitting `expose` does not block connections** between containers that already share a Docker network.
3. Analyze access paths from a **same-network container**, a **different-network container**, the **host**, and an **external machine**.
4. Use `networks`, `internal: true`, service isolation, and application permissions following the principle of least privilege.
5. Build a test stack with a web server, Adminer, PostgreSQL, and probe containers across two networks, observing differences via DNS/TCP/HTTP tests.
6. Identify limitations of `127.0.0.1`, `0.0.0.0`, Docker-managed firewalls/NAT, and special runtime configurations.
7. Troubleshoot connection issues without confusing application binding, port publishing, DNS, healthchecks, secrets, or network policy errors.

## 1. The Question: “I Only Exposed One Port, Why Can Other Containers Still Connect?”

When operating multiple containers with Docker Compose, you often see:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    expose:
      - "5432"
~~~

Someone might mistakenly believe:

- `expose: ["5432"]` only **allows** other containers to reach port 5432.
- Removing the `expose` lines **closes the database's ports**.
- Only ports listed under `expose` can traverse the Docker network.

**All three assumptions are wrong.** `expose` primarily declares/documents the ports a service intends to provide for internal communication; it **does not create a firewall rule allowing only those ports**, nor does it stop same-network containers from connecting to other ports the application is listening on.

Therefore, the right question is not “Is `expose` declared?”, but rather:

1. Is the application **listening** on the appropriate address and port?
2. Do the two containers **share a network** or have another network path allowing traffic?
3. Are there access restrictions at the network/host/firewall layer or inside the application itself?
4. Does the service publish a port to the **host** via `ports`?

### Typical Scenario

A stack consists of:

- `web`: HTTP server serving the application.
- `adminer`: database administration UI.
- `db`: PostgreSQL holding persistent data.
- `test`: container running integration tests.

If all of them are attached to one network, having no `ports` and no `expose` on `db` **does not mean** only the web application can reach the DB. The `test` container on the same network can still attempt connections to `db:5432`.

That is why **network segmentation and authentication** are required, rather than treating `expose` as a security boundary.

## 2. Four Concepts Commonly Mixed Up

| Component | Example | Actual effect |
| --- | --- | --- |
| **Listening process** | Web server binds `0.0.0.0:8000` | Determines which socket actually accepts connections |
| **Compose `expose`** | `expose: ["8000"]` | Declares intended internal port; does not publish to host, does not filter ports |
| **Dockerfile `EXPOSE`** | `EXPOSE 8000` | Image metadata about expected port; does not open/block firewalls |
| **Compose `ports`** | `"127.0.0.1:8088:8080"` | Instructs Docker to publish container port 8080 via host port 8088 on the specified host address |

### `expose` Is Not `ports`

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    expose:
      - "80"
~~~

On a user-defined network, other containers on the same network can call `http://web:80` if Nginx is listening. This snippet **does not** create a `HOST_PORT:80` mapping for a browser outside Docker to reach via a published port.

Conversely:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Here Docker publishes **host port 8088** to **container port 80** on the host loopback. On the same network, other containers still call `http://web:80`, **not** `http://web:8088` unless the application also listens on port 8088 inside the container.

### `EXPOSE` in a Dockerfile Does Not “Open a Port”

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
~~~

`EXPOSE 8000` records metadata so tools and readers know the app expects to use port 8000. It **does not make the app listen**, does not publish to the host, and grants no special permissions.

With the Docker CLI, operations such as `docker run -P` can use exposed port metadata to auto-publish ports. That is **different** from `EXPOSE` or `expose` creating host ports in a standard Compose stack.

### Connection Path Diagram

~~~mermaid
flowchart LR
    H["Browser on host"] -->|"localhost:8088"| P["Host port 8088"]
    P -->|"ports mapping"| W["Container web :80"]
    X["Same-network container"] -->|"web:80"| W
    Y["Different-network container"] -.->|"No direct connection path in diagram"| W
    E["expose: 80"] -.->|"Metadata, not a firewall"| W
~~~

The path from the host via `ports` and the container-to-container path on a user-defined network are **two different access models**.

## 3. What Does `expose` Do and What Does It Not Do?

### 3.1. `expose` Syntax

In Compose:

~~~yaml
services:
  api:
    image: example/api:tested
    expose:
      - "8080"
      - "9090"
~~~

This is a **syntax example**; `example/api:tested` is only an illustrative name. If the application is not actually listening on port 8080 or 9090, declaring `expose` will not make those ports active.

Some Compose implementations accept strings with protocol suffixes such as `"8080/tcp"`. To verify syntax and the normalized model on your Compose version, run:

~~~bash
docker compose config --quiet
docker compose config
~~~

### 3.2. What `expose` Does Not Do

- Does not create a listening socket on behalf of the application.
- Does not publish ports to the host.
- Does not block ports that are **not** listed.
- Does not restrict which containers on the same network may connect.
- Does not authenticate callers.
- Does not segment networks between API, database, and workers.
- Does not replace firewalls, network policies, passwords, or TLS.

### 3.3. Why Does Removing `expose` Still Allow Connections?

Imagine `web` is actually listening on `0.0.0.0:8000` and `test` is also on the `frontend` network.

- With `expose: ["8000"]`: `test` can call `http://web:8000`.
- Without `expose`: `test` **can still** call `http://web:8000` if all other network and application conditions stay the same.

Reason: **the Docker network allows attached containers to connect**, and `expose` is not an access control list.

An image may also already declare `EXPOSE` in its Dockerfile. So when testing the removal of `expose`, do not look only at the `PORTS` column of `docker ps` to infer reachability: **make an actual connection** from a container on the same network.

## 4. `ports` Creates Host Access and Requires Separate Risk Assessment

### 4.1. Short Syntax

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Explanation:

- `127.0.0.1`: address on the host where the published port is bound.
- `8088`: host port.
- `80`: container port.
- The default protocol for this mapping is TCP.

A browser running on the host can call `http://127.0.0.1:8088`. Another container on the same network normally uses `http://web:80`.

### 4.2. Long Syntax

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - target: 80
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Long syntax expresses the same meaning as the example above and is easier to extend when additional attributes are needed.

### 4.3. Omitting the Host Address Can Broaden Publishing Scope

~~~yaml
ports:
  - "8088:80"
~~~

Without restricting `host_ip`, Docker normally publishes on host addresses per the active daemon/network configuration, potentially including all relevant IPv4/IPv6 interfaces. This is **broader** than intending to bind only to loopback.

For admin tools like Adminer, test dashboards, or internal consoles, prefer:

~~~yaml
ports:
  - "127.0.0.1:8088:8080"
~~~

when access is only needed from the host machine itself. However, **loopback binding is not an authentication mechanism**: other processes on the host can still connect, and port forwarding, proxies, or special network configurations can open additional paths.

In particular, older Docker Engine versions have differences in whether loopback-published ports can be reached from hosts on the same Layer 2 network segment. For real security requirements, inspect the Engine version, actual connection paths, and firewall policies rather than reading a single YAML line.

### 4.4. Not Publishing Does Not Mean Nobody Can Connect

When a service declares no `ports`:

- **Containers on the same network** can still connect to listening application ports.
- On some Linux Docker Engines, the **host** may have a direct route to container/bridge IP addresses; Docker Desktop and other network configurations may behave differently.
- A service does not gain a **host published port** merely because `expose` is declared.

Never use “no `ports`” as the sole argument that data is protected against all actors on the host.

## 5. Role of the Application Interface: `127.0.0.1` Inside a Container vs. `0.0.0.0`

A critical check is **where the application binds inside the container**.

Python HTTP server example:

~~~bash
python -m http.server 8000 --bind 0.0.0.0
~~~

In a normal container, the server listens on all IPv4 interfaces of the **container**, including the interface attached to the Docker network. Therefore other containers on the same network can reach it by service name and port 8000, assuming nothing else blocks it.

If changed to:

~~~bash
python -m http.server 8000 --bind 127.0.0.1
~~~

the server listens only on loopback **inside the container**. Other containers normally cannot connect to the server via its Docker network IP, even if you declare:

~~~yaml
expose:
  - "8000"
~~~

and even if you publish a port, traffic forwarded to the container's network IP may not reach a socket bound only to loopback.

### Three “localhost” Contexts to Keep Separate

| Where the address is used | What `127.0.0.1` points to |
| --- | --- |
| Terminal on the host machine | Loopback of the host |
| Shell inside container `web` | Loopback of container `web` itself |
| Shell inside container `tester` | Loopback of container `tester`, **not `web`** |

For `tester` to call `web` over the Docker network, use the service hostname, such as `web:8000`. If both only communicate internally, do not publish host ports to work around this confusion.

## 6. Docker Networks Form Part of the Access Boundary

A default Compose project normally has its own network. If two services attach to that network, they can communicate using the appropriate address/port **regardless of `expose`**.

To keep every service from seeing the database, declare separate networks and attach **only the services that need them**.

### 6.1. Frontend and Backend Model

~~~mermaid
flowchart TB
    U["Host / Browser"] -->|"127.0.0.1:8088"| A["Adminer :8080"]
    F["frontend network"] --- A
    B["backend network (internal)"] --- A
    B --- D["PostgreSQL :5432"]
    F --- W["Web :8000"]
    F --- T1["frontend-probe"]
    B --- T2["backend-probe"]
    T1 -.->|"No shared network with db"| D
    T2 -.->|"No shared network with web"| W
~~~

In this model:

- `web` joins only `frontend`.
- `db` joins only `backend`.
- `adminer` joins **both**, so it has a UI reachable from the test environment while connecting to the DB.
- `frontend-probe` joins only `frontend`.
- `backend-probe` joins only `backend`.

Not sharing a network is a **mechanism to narrow connectivity scope**. It is not a granular per-port firewall rule, nor does it prevent a compromised app on a dual-homed service from making unauthorized connections using the access paths it already holds.

### 6.2. What Does `internal: true` Do?

~~~yaml
networks:
  frontend: {}
  backend:
    internal: true
~~~

On Docker networks supporting this option, `internal: true` requests a **network isolated from external networks** according to the Docker network driver. This is useful when a database does not need direct outbound connectivity.

However, **internal does not mean containers on `backend` are blocked from talking to each other**. `adminer` and `backend-probe` can still call `db:5432` over `backend`.

Do not call `internal: true` a complete firewall: actual scope depends on the Engine, network driver, multi-homed containers, host paths, and overall security posture.

### 6.3. A Service on Two Networks Opens an Application-Layer Path

`adminer` is attached to both `frontend` and `backend`, so clients on `frontend` can access the Adminer UI while Adminer can reach PostgreSQL on `backend`. **Adminer becomes an important point requiring access control.**

This does not mean Docker automatically turns Adminer into a router forwarding arbitrary packets between the two networks. However, if the app provides proxy/admin functionality or is compromised, it can use the network paths it is permitted to reach.

A sound security architecture adds authentication/authorization, restricts who can reach Adminer, and considers **not running Adminer** in production unless there is a clear administrative requirement.

## 7. Reproducible Lab: Comparing `expose` and Network Segmentation

This lab uses public images and requires no custom Dockerfile:

- `web`: Python HTTP server listening on port 8000 on `frontend`.
- `adminer`: database UI attached to both `frontend` and `backend`, with a loopback-bound host port.
- `db`: PostgreSQL on `backend`, data stored in a named volume, password supplied via secret.
- `frontend-probe` and `backend-probe`: small Python containers used to run DNS/HTTP/TCP tests from **two different network vantage points**.

The goal is to measure **actual connectivity**, not merely infer from the `PORTS` column.

### 7.1. Prepare the Directory

~~~text
expose-security-lab/
├── compose.yaml
├── .env
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Create `expose-security-lab`, `cd` into it, and create a demo password:

**Bash/Zsh:**

~~~bash
mkdir -p expose-security-lab/secrets
cd expose-security-lab
printf '%s' 'local-test-only-change-me' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force expose-security-lab\secrets | Out-Null
Set-Location expose-security-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-test-only-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

This example uses a test password only. Never commit it to Git. Contents of `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Contents of `.env`:

~~~dotenv
ADMINER_PORT=8088
~~~

In CI, `ADMINER_PORT` can be interpolated from the shell or an env file per Compose rules. If multiple jobs share a host, assign distinct ports or omit host publishing and run tests completely on the internal network.

### 7.2. Contents of `compose.yaml`

~~~yaml
name: expose_security_lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    expose:
      - "8000"
    networks:
      - frontend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5

  adminer:
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8088}:8080"
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    expose:
      - "5432"
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  frontend-probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - frontend

  backend-probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 7.3. Reading the Security Meaning of Each Declaration

| Configuration | Expected behavior | Limitation |
| --- | --- | --- |
| `web.expose: ["8000"]` | Records the port `web` is expected to use | Does not grant or block connection permissions |
| `web.networks: [frontend]` | `web` belongs only to `frontend` | Any other container on `frontend` can attempt connections to `web`'s ports |
| `db.expose: ["5432"]` | Records PostgreSQL's port | Does not prevent `backend-probe` from connecting; does not publish DB to host |
| `db.networks: [backend]` | DB is not attached to `frontend` | Does not replace PostgreSQL authentication |
| `backend.internal: true` | Requests isolating `backend` from external networks via the driver | Does not block traffic among containers on `backend` |
| `adminer.networks: [frontend, backend]` | Adminer connects to both UI network and DB network | Dual-homed service with broader network reach |
| `adminer.ports: ["127.0.0.1:8088:8080"]` | Publishes Adminer via host loopback | Host processes can still reach it; UI needs protection |
| `db.secrets` and `POSTGRES_PASSWORD_FILE` | DB reads password from secret file at runtime | Secret files do not replace network access controls |
| `dbdata` | Retains data when DB container is recreated | Named volumes are not backups |

Here **only Adminer has `ports`**. `web` has `expose`, and `db` also has `expose`, yet neither has a host published port. More importantly, the results of the following tests depend on **network membership**.

### 7.4. Start and Observe

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 web
docker compose logs --tail=30 db
~~~

If port 8088 on the host is already taken, set `ADMINER_PORT=8089` in `.env` and run `up -d` again. Adminer's container port stays 8080.

Once `web` and the database are ready, test each connection path. The commands use Python built into the probe images to avoid depending on `curl` or `nc`, which may not be installed.

### 7.5. Case 1 — Same `frontend`, Call `web` Over HTTP

~~~bash
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/',timeout=3).status)"
~~~

Expected output is **200**. `frontend-probe` resolves `web` via Docker DNS on `frontend` and connects to container port 8000.

Notice again: `web` has no `ports`, yet `frontend-probe` can still call `web`. `ports` only governs host publishing, not a prerequisite for two same-network containers to communicate.

### 7.6. Case 2 — Same `backend`, Call DB Over TCP

~~~bash
docker compose exec backend-probe python -c "import socket; s=socket.create_connection(('db',5432),3); print('DB TCP OK'); s.close()"
~~~

If the database is healthy, the expected output is `DB TCP OK`. This tests **opening a TCP socket**; it does not authenticate database credentials or prove you can read/write data.

`backend-probe` connects because it **shares the `backend` network** with `db` and PostgreSQL is listening; `expose` is just metadata.

### 7.7. Case 3 — `frontend` Does Not Have the DB Name on a Shared Network

~~~bash
docker compose exec frontend-probe python -c "import socket; print(socket.gethostbyname('db'))"
~~~

In this lab setup, the test is expected to **fail** because `frontend-probe` belongs only to `frontend` while `db` belongs only to `backend`. Docker DNS on a user-defined network does not expose service hostnames from another network to containers not attached to it.

If DNS fails to resolve, **there is no need to touch `expose`**: inspect network membership, aliases, or endpoints. Note that real-world systems might have custom DNS, extra routes, or other network setups; that is why security conclusions must always be verified in the actual target environment.

### 7.8. Case 4 — `backend` Does Not Resolve `web`

~~~bash
docker compose exec backend-probe python -c "import socket; print(socket.gethostbyname('web'))"
~~~

This is expected to fail for the same reason: `web` is only on `frontend`, while `backend-probe` is only on `backend`.

**This is the difference `expose` cannot create.** Separating networks prevents direct connectivity from containers outside that network; removing `expose` from a service that already shares a network creates no such boundary.

### 7.9. Case 5 — Adminer Sits on Both Networks

From `frontend`:

~~~bash
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://adminer:8080/',timeout=3).status)"
~~~

Once Adminer is ready, the HTTP request receives a status from the service. You can also open it from a browser **on the host**:

~~~text
http://127.0.0.1:8088
~~~

To log in to PostgreSQL in the Adminer UI, enter:

| Field | Value |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `app` |
| Password | Contents of `secrets/db_password.txt` |
| Database | `appdb` |

Adminer connects to `db:5432` over `backend`. If an application has access to two networks, evaluate the scope of services it can reach. **Do not run Adminer in production just because a lab demonstrated DB connectivity.**

### 7.10. Inspect Network Endpoints Instead of Guessing from `expose`

~~~bash
docker network ls --filter "label=com.docker.compose.project=expose_security_lab"
docker network inspect expose_security_lab_frontend
docker network inspect expose_security_lab_backend
~~~

The two network names above are what Compose **typically** creates when the project is `expose_security_lab`; if overridden with `-p`, actual names may differ. Always get the exact names from `docker network ls` instead of guessing.

Inspecting shows which containers are attached to each network. Each network has its own endpoint set, independent of whether services declare `expose`.

### 7.11. Experiment: Remove `expose` Without Changing Networks

This is the most direct test to disprove the misconception that “`expose` is an allowlist”.

1. Record the result of `frontend-probe` calling `http://web:8000/`.
2. Remove only the two `expose` lines under service `web` from `compose.yaml`:

~~~yaml
    expose:
      - "8000"
~~~

3. Run:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate web
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/',timeout=3).status)"
~~~

The result is still expected to be **200**. We only changed `expose` metadata, while `web` still listens on `0.0.0.0:8000` and both containers remain on `frontend`.

If you test too soon, the new container may not be ready yet; check `docker compose ps` and healthchecks before concluding. Afterward, you can add `expose` back if you want it for port documentation.

### 7.12. Experiment: Change the Bind Address

In service `web`, change the Python server's bind address from `0.0.0.0` to `127.0.0.1`, keep `expose` intact, and recreate `web`:

~~~bash
docker compose up -d --force-recreate web
~~~

Test from inside the `web` container:

~~~bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/',timeout=3).status)"
~~~

The command from **inside `web` itself** is expected to succeed.

Test from `frontend-probe`:

~~~bash
docker compose exec frontend-probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/',timeout=3).status)"
~~~

This command is expected to fail because the server is not listening on the network interface. `expose` is still present, yet it neither creates a listening socket nor widens the application's binding.

Restore `--bind 0.0.0.0` after the experiment if you want to keep the stack functioning as initially configured.

### 7.13. Clean Up Safely

~~~bash
docker compose down
~~~

This removes Compose-created containers and networks, while **keeping the named volume `dbdata` by default**. Do not run `down -v` if you still need PostgreSQL data. When resetting test data, delete volumes only after confirming it is a disposable environment.

## 8. Why Docker Networks Are Not Like an Application-Layer Firewall

Docker has network isolation mechanisms and Engine-level firewall/NAT rules, yet Compose `networks` are normally used to **group and separate connectivity zones**, not to write granular policies like “container A may call container B only on port 5432”.

### 8.1. Sharing a Network Usually Grants Broad Reachability

If a service listens on multiple ports inside its container, peers on the same user-defined bridge network can normally attempt connections to any of those ports. Declaring:

~~~yaml
expose:
  - "8080"
~~~

does not stop same-network peers from also reaching port `9000` if a process in the container is listening on `0.0.0.0:9000`.

If you need to restrict to a specific set of sources, targets, and ports, you need infrastructure-appropriate policy mechanisms: firewalls, platform-supported network policies, controlled sidecars/proxies, or having the application itself reject invalid connections.

### 8.2. Host Firewalls and Published Ports Must Be Evaluated Together with Docker

Docker Engine manages container network, NAT, and firewall rules depending on the backend and deployment environment. Therefore:

- Do not assume configuring a host firewall tool alone controls every Docker **published port**.
- On a Linux Engine, packet paths through Docker-managed chains/rules can differ from paths to a process bound directly on the host.
- With Engines using iptables/nftables and ingress policies, rules must be placed appropriately for real packet flow. In some setups, the `DOCKER-USER` chain is a dedicated control point provided by Docker for forwarding filter policies; details vary by backend/version.
- Docker Desktop uses a VM and dedicated networking integration; port reachability can differ from native Linux Engine.

This lesson does not instruct writing host firewall rules, as doing so must follow infrastructure policy and can disrupt other services. However, **omitting `expose` is no substitute for firewall design**.

### 8.3. Protection Layers Serve Different Functions

| Layer | What does it control? | Example |
| --- | --- | --- |
| Listener/interface | Which address/port the app accepts connections on | Bind `0.0.0.0:8000` vs. `127.0.0.1:8000` |
| Network attachment | Which containers share a network scope | `frontend`, `backend` |
| Docker port publishing | Whether the host forwards a port into the container | `ports: ["127.0.0.1:8088:8080"]` |
| Host/network firewall | Which traffic flows pass under infrastructure policy | Ingress rules, Docker-compatible host filtering |
| Authentication/authorization | Who may use application functions/data | Database users, API tokens, RBAC |
| TLS and secret management | Protects data in transit and credentials | TLS, Compose secrets, secret manager |
| Healthcheck/monitoring | Whether a service responds as expected | `pg_isready`, HTTP health endpoint |

No single `expose` line replaces all of the layers above.

## 9. Exceptions and Real-World Points to Verify

### 9.1. `network_mode: host` Changes the Access Model

On platforms/Engines supporting host networking:

~~~yaml
services:
  collector:
    image: example/collector:tested
    network_mode: host
~~~

The service shares the host's network namespace as supported by the runtime. In that case, publishing ports via `ports` does not apply as in standard bridge networking; declaring `ports` alongside host networking may be rejected or meaningless.

**This is an illustrative snippet, not a configuration to apply to ordinary applications.** `network_mode: host` widens network access scope and must be evaluated separately. `expose` does not turn host networking into an isolated network.

### 9.2. External Networks Can Broaden Sharing Scope

A service attached to a network declared as:

~~~yaml
networks:
  shared:
    external: true
    name: team_shared_bridge
~~~

can see and communicate with other services/projects on the actual `team_shared_bridge` network, depending on network policy. `external` simply means the network already exists and is not managed by the current project; **it does not mean secured or public**.

If a DB attaches to a shared external network, any other container authorized to join that network can attempt to connect to the DB, even if the DB publishes no port and `expose` is removed.

### 9.3. Successful DNS Does Not Prove Connectivity Works

A service name or network alias may resolve, yet:

- The application is not listening yet.
- The application mistakenly binds `127.0.0.1` inside the container.
- The wrong port is entered.
- The container was just recreated and a client cached an old IP.
- Additional host/network or application filtering blocks the connection.

Therefore check **DNS → TCP → protocol → authentication/authorization**, rather than stopping at `nslookup`.

### 9.4. Healthchecks Do Not Act as Firewalls

`healthcheck` reports a signal on service status. It **does not open or close ports** by default. Likewise, `depends_on: condition: service_healthy` assists startup ordering within a Compose project; it creates no access rules and does not guarantee a service stays ready after starting.

### 9.5. Running Docker in CI

A pipeline may run multiple Compose projects concurrently on the same Engine. In that situation:

- Distinct project names separate **default** networks and volumes.
- `ports` can still collide if two jobs publish the same host port.
- Shared external networks can let jobs see one another unintentionally.
- Duplicate aliases/service names can resolve to unexpected endpoints.

For integration tests, prefer **per-job isolated networks**, avoid publishing unnecessary ports, and run test containers on the same network instead of exposing every service to the host.

## 10. Analyzing Three Commonly Misunderstood Configurations

### 10.1. No `expose`, Yet Reachable on the Same Network

~~~yaml
services:
  a:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    networks: [shared]

  b:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks: [shared]

networks:
  shared: {}
~~~

`b` can still call `http://a:8000`. Neither `expose` nor `ports` is declared; the app listening and both services sharing a network are enough in a normal bridge environment.

### 10.2. `expose` Declared, Yet on Different Networks

~~~yaml
services:
  a:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    expose: ["8000"]
    networks: [net_a]

  b:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks: [net_b]

networks:
  net_a: {}
  net_b: {}
~~~

`b` will not automatically resolve or directly call `a` via service DNS across networks that the two services do not share. Adding `expose` does not bridge two networks.

### 10.3. `ports` Published, Yet Application Binds Only Loopback in Container

~~~yaml
services:
  a:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "127.0.0.1"]
    ports:
      - "127.0.0.1:8088:8000"
~~~

When the app listens only on loopback inside the container, publishing traffic forwarded to the container's network IP normally cannot reach that socket. `docker compose ps` may show the port mapping, yet the app still fails to respond from the host.

These three configurations illustrate three distinct causes: **port declarations**, **network topology**, and the **actual listener**.

## 11. Diagnosing Connection Errors Layer by Layer

| Symptom | What to check | Do not jump to this conclusion |
| --- | --- | --- |
| `Connection refused` to `web:8000` | Is `web` listening on 8000 on the network interface? Is the container ready? | Missing `expose` |
| `Name or service not known` for `db` | Do both containers share a network? Are service name/alias right? | Must publish DB to host |
| Cannot open `localhost:8088` from host | Is `ports` published? Is host port busy? Different Docker context? Is Adminer running? | `expose` will auto-open host port |
| Same network reaches port not listed in `expose` | App is listening on that port; network permits connections | Docker bypassed a “firewall” |
| `docker compose ps` displays `5432/tcp` | May just be an exposed port; not necessarily published to host | External machines can reach DB |
| `frontend-probe` fails to call `db` | Network membership, DNS scope, routing policy | Because DB lacks `expose` |
| DNS succeeds yet HTTP request times out | Listener, firewall/network, service not ready | DNS alone proves app reachability |
| Enabling `ports` lets host connect yet another container still fails | Other container uses wrong hostname/port or different network | Host ports fix every connection type |
| DB has no `ports` yet unfamiliar container connects | That container shares the network or has another route | Not publishing equals complete isolation |
| Set `internal: true` yet backend peer still reaches DB | Internal networks still allow traffic among members | `internal` blocks all connections |
| Host firewall rule does not block as expected | Packet/NAT/filter path managed by Docker | `expose` is where firewall rules go |
| Two CI jobs use same host port | Port binding conflict on Engine | Different project names isolate host ports |

### Practical Inspection Command Set

~~~bash
docker context show
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 web
docker compose logs --tail=100 db
docker network ls
~~~

When needing to inspect containers:

~~~bash
docker compose ps -q web
docker compose ps -q db
~~~

Copy the exact ID from the commands above, then:

~~~bash
docker container inspect CONTAINER_ID
~~~

Inspect:

- `Config.ExposedPorts`: exposed port metadata; **does not mean host-published**.
- `HostConfig.PortBindings`: host port publishing/binding requests.
- `NetworkSettings.Networks`: networks attached to the container.
- `State.Health` (if present): recent healthcheck results.

Do not paste `inspect` output containing passwords/tokens into logs, as container environment metadata can hold sensitive values.

### An Easy-to-Remember Investigation Flow

~~~text
Identify whether the client is on the host or inside which container
                         │
                         ▼
Check DNS/address and the right CONTAINER or HOST PORT
                         │
                         ▼
Check listener: 0.0.0.0 / 127.0.0.1 / protocol
                         │
                         ▼
Check shared networks and endpoints
                         │
                         ▼
Check ports publishing and host firewall/NAT where relevant
                         │
                         ▼
Check application health, authentication, and logs
~~~

If you suspect just one step, design a minimal test for that step. For example, `socket.create_connection(('db',5432),3)` tests TCP, while a successful SQL query also verifies credentials and database state.

## 12. Security Checklist Before Sharing a Stack

| Question | Recommended check |
| --- | --- |
| Which services truly need to call the DB? | Attach only those services to the `backend` network |
| Which services must be accessed from the host? | Declare `ports` only where clearly needed |
| Was DB/Adminer accidentally published on all interfaces? | Check `ports`, `host_ip`, and Docker Engine |
| Is `expose` being used as a “port allowlist”? | Remove the false assumption; review networks and firewalls |
| Does the app bind the right interface? | Check the actual listener and peer tests |
| Does a shared network have untrusted containers? | Review members; separate networks as needed |
| Does a dual-homed service have overly broad access? | Review API, reverse proxy, Adminer, and backend paths |
| Does the database have passwords, permissions, and TLS as needed? | Do not rely on network isolation alone |
| How are secrets supplied and protected? | Use Compose secrets/secret manager; avoid logging secrets |
| Does the healthcheck reflect real state? | Check results and recovery after connection drops |
| Does CI isolate networks/ports/volumes per job? | Avoid unnecessary shared resources |
| Is there a data cleanup procedure? | `down` keeps named volumes; delete data only after confirmation |

For the `DEVOPS_DOCKER_COMPOSE` module, this ties directly to building reproducible stacks: **explicit port configs, properly scoped networks, persistent volumes, safe environment variables/secrets, and meaningful healthchecks**.

## 13. Self-Check and Hands-on Exercises

**Exercise 1 — Concept.** Does `expose: ["5000"]` stop a container on the same network from attempting connections to port 6000 if the app is also listening on port 6000? Why?

**Exercise 2 — Host Port or Not?** With `expose: ["80"]` and no `ports`, compare reachability from a container on the same network, from the host, and from a machine outside the host. Explain why conclusions about the host require checking the actual Engine/network.

**Exercise 3 — Analyze Port Mapping.** A service declares `ports: ["127.0.0.1:8088:80"]`. When another container on the same network calls the HTTP server, should it use port 80 or 8088? Which URL does a browser on the host use?

**Exercise 4 — Listener.** A server binds `127.0.0.1:8000` inside a container, and Compose declares `expose: ["8000"]`. Why might another container on the same network fail to connect? At which layer must the fix be made?

**Exercise 5 — Connectivity Practice.** Stand up the lab in Section 7. Run the HTTP test `frontend-probe → web` and TCP test `backend-probe → db`; verify both succeed even though neither web nor DB publishes a host port.

**Exercise 6 — Remove `expose`.** Remove only `expose` from `web`, recreate the service, and call `http://web:8000` from `frontend-probe`. What changes? State what `expose` actually means.

**Exercise 7 — Network Segmentation.** Verify `frontend-probe` cannot resolve `db` and `backend-probe` cannot resolve `web`. What would change if both probes were attached to the same network? Would adding `expose` satisfy the security requirement?

**Exercise 8 — Internal Network.** With `backend: {internal: true}`, why can `backend-probe` still call `db:5432`? Why is `internal: true` not a per-port firewall rule?

**Exercise 9 — Audit Adminer.** Adminer is attached to both `frontend` and `backend`, publishing a host port on loopback. List at least three risks or controls needed before using that pattern outside a demo environment.

**Exercise 10 — Concurrent CI.** Two jobs use different project names yet both publish `127.0.0.1:8088:8080` on the same Engine. What error can happen? Propose how to run internal tests without publishing Adminer.

**Exercise 11 — Layered Investigation.** `docker compose ps` shows a service is healthy with port `8000/tcp`, yet requests from a laptop fail. In what order will you inspect `ports`, listener, host networking, and Docker context?

**Exercise 12 — Secure Design.** An API needs to reach PostgreSQL, while a web client only calls the API. Design `frontend`/`backend` networks so the web client cannot connect directly to the database; describe the roles of `ports`, `secrets`, and authentication.

**Completion criteria:** you can demonstrate that `expose` is not an allowlist/firewall, prove it with live connectivity tests, distinguish host ports from container ports, organize networks properly, and assess additional protective layers needed for sensitive services.

## Conclusion

In Docker Compose, **`expose` is a port declaration meant for documentation and tooling coordination, not a firewall**. Containers can connect to listening application ports whenever they have an appropriate network path, even if the port does not appear in `expose`. `ports` specifies host publishing and must be evaluated separately; `networks` helps narrow connectivity scope; `internal: true` adds external isolation without blocking peers on the same network. To truly protect a stack, combine **network segmentation, listener configuration, Docker-compatible firewalls, authentication/authorization, secret management, and real reachability tests**. This is the foundation for building multi-container development and integration-testing environments that are both reproducible and straightforward to diagnose when issues arise.
